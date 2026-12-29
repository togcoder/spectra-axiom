"""Swappable FTIR reference library manager for Spectra-Axiom.

Holds the active reference library for the identification (`v5_identify`) and
mixture (`v5_mix`) engines, supports swapping via `use(lib)` (used by
`bench/arena.py` to inject the lab-removed reference library), loads the
bundled commercially redistributable library (`CC-BY-4.0`, documented in
`docs/LIBRARY.md`) by default, degrades gracefully offline when the library
file is absent, and provides an explicit user-triggered downloader for
non-shippable optional libraries.
"""
from __future__ import annotations

from dataclasses import dataclass
import hashlib
import os
from pathlib import Path
import sys
import urllib.request
import zlib
from typing import Any

import numpy as np

DEFAULT_LIBRARY_FILENAME = "shippable_library.npz"
ENV_LIBRARY_PATH = "SPECTRA_AXIOM_LIBRARY_PATH"
ENV_FEATURE_OFF = "SPECTRA_AXIOM_OFF"


@dataclass
class ReferenceLibrary:
    """In-memory reference library matching the `bench/arena.py` Library contract."""

    wn: np.ndarray
    spectra: np.ndarray
    group: np.ndarray
    material_class: np.ndarray
    key: int
    source_id: np.ndarray | None = None
    spectrum_name: np.ndarray | None = None
    origin: str = "shipped_commercial"
    path: str | None = None


OPTIONAL_CATALOG_FILENAME = "optional_libraries.json"


def _load_optional_catalog() -> dict[str, dict[str, Any]]:
    import json

    p = Path(__file__).resolve().parent / "data" / OPTIONAL_CATALOG_FILENAME
    if not p.is_file():
        return {}
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


_ACTIVE_OVERRIDE: Any = None
_EXPLICIT_OVERRIDE: bool = False
_DEFAULT_CACHE_SIG: tuple[str, int, int] | None = None
_DEFAULT_CACHE_LIB: ReferenceLibrary | None = None
_LAST_MISSING_REASON: str | None = None
_LAST_CHECKED_PATH: str | None = None
_KEY_ARRAY_SIG: dict[int, tuple[int, tuple[int, ...]]] = {}


def disabled_features() -> frozenset[str]:
    """Return the set of lowercased feature tokens disabled via `SPECTRA_AXIOM_OFF`."""
    raw = os.environ.get(ENV_FEATURE_OFF, "")
    if not raw.strip():
        return frozenset()
    tokens: set[str] = set()
    for part in raw.replace(";", ",").split(","):
        tok = part.strip().lower()
        if tok:
            tokens.add(tok)
    return frozenset(tokens)


def is_feature_off(name: str) -> bool:
    """Check whether a named feature flag is disabled via `SPECTRA_AXIOM_OFF`."""
    offs = disabled_features()
    if not offs:
        return False
    low = name.strip().lower()
    if "all" in offs or low in offs:
        return True
    if low in ("v5_identify", "v5_mix") and "v5" in offs:
        return True
    return False


def default_library_path() -> Path:
    """Resolve the active on-disk path for the reference library."""
    env_p = os.environ.get(ENV_LIBRARY_PATH, "").strip()
    if env_p:
        return Path(env_p)
    return Path(__file__).resolve().parent / "data" / DEFAULT_LIBRARY_FILENAME


def _guard_v5_caches(lib: Any) -> None:
    """Evict stale v5_identify / v5_mix cache entries if a reused `lib.key` points to a different matrix."""
    if lib is None:
        return
    key = getattr(lib, "key", None)
    spectra = getattr(lib, "spectra", None)
    if key is None or spectra is None:
        return
    sig = (id(spectra), tuple(getattr(spectra, "shape", ())))
    prev = _KEY_ARRAY_SIG.get(int(key))
    if prev is not None and prev != sig:
        for mod_name in ("spectra_axiom.v5_identify", "spectra_axiom.v5_mix"):
            mod = sys.modules.get(mod_name)
            if mod is not None:
                cache = getattr(mod, "_LIB_CACHE", None)
                if isinstance(cache, dict):
                    cache.pop(int(key), None)
    _KEY_ARRAY_SIG[int(key)] = sig


def _clear_all_v5_caches() -> None:
    for mod_name in ("spectra_axiom.v5_identify", "spectra_axiom.v5_mix"):
        mod = sys.modules.get(mod_name)
        if mod is not None:
            cache = getattr(mod, "_LIB_CACHE", None)
            if isinstance(cache, dict):
                cache.clear()
    _KEY_ARRAY_SIG.clear()


def use(lib: Any) -> Any:
    """Swap the active reference library (called by `bench/arena.py` and user scripts).

    Pass `None` to clear an explicit override and fall back to the default shipped library.
    """
    global _ACTIVE_OVERRIDE, _EXPLICIT_OVERRIDE
    if lib is None:
        _ACTIVE_OVERRIDE = None
        _EXPLICIT_OVERRIDE = False
        return None
    _guard_v5_caches(lib)
    _ACTIVE_OVERRIDE = lib
    _EXPLICIT_OVERRIDE = True
    return lib


def is_explicit_override() -> bool:
    """Return True when a caller (such as `bench/arena.py`) explicitly installed a library via `use(lib)`."""
    return bool(_EXPLICIT_OVERRIDE and _ACTIVE_OVERRIDE is not None)


def reset() -> None:
    """Clear any explicit override, reload cache, and flush v5 per-library caches."""
    global _ACTIVE_OVERRIDE, _EXPLICIT_OVERRIDE, _DEFAULT_CACHE_SIG, _DEFAULT_CACHE_LIB, _LAST_MISSING_REASON, _LAST_CHECKED_PATH
    _ACTIVE_OVERRIDE = None
    _EXPLICIT_OVERRIDE = False
    _DEFAULT_CACHE_SIG = None
    _DEFAULT_CACHE_LIB = None
    _LAST_MISSING_REASON = None
    _LAST_CHECKED_PATH = None
    _clear_all_v5_caches()


def load_library_npz(path: str | Path, *, origin: str = "shipped_commercial") -> ReferenceLibrary:
    """Load a compact `.npz` reference library from disk."""
    p = Path(path)
    if not p.is_file():
        raise FileNotFoundError(f"Reference library file not found: {p}")
    st = p.stat()
    with np.load(p, allow_pickle=False) as d:
        required = ("wn", "spectra", "group", "material_class")
        missing_keys = [k for k in required if k not in d]
        if missing_keys:
            raise ValueError(f"Reference library {p} is missing required arrays: {missing_keys}")
        wn = np.asarray(d["wn"], dtype=np.float32)
        spectra = np.asarray(d["spectra"], dtype=np.float32)
        group = np.asarray(d["group"], dtype=str)
        material_class = np.asarray(d["material_class"], dtype=str)
        source_id = np.asarray(d["source_id"], dtype=str) if "source_id" in d else None
        spectrum_name = np.asarray(d["spectrum_name"], dtype=str) if "spectrum_name" in d else None

    if spectra.ndim != 2 or spectra.shape[0] != wn.size or spectra.shape[1] != group.size:
        raise ValueError(
            f"Reference library {p} shape mismatch: wn={wn.shape}, spectra={spectra.shape}, group={group.shape}"
        )
    key = int(zlib.crc32(f"{p.resolve()}:{st.st_size}:{st.st_mtime_ns}".encode("utf-8")) & 0x7FFFFFFF)
    if key == 0:
        key = 1
    lib = ReferenceLibrary(
        wn=wn,
        spectra=spectra,
        group=group,
        material_class=material_class,
        key=key,
        source_id=source_id,
        spectrum_name=spectrum_name,
        origin=origin,
        path=str(p),
    )
    _guard_v5_caches(lib)
    return lib


def get_active_library() -> Any:
    """Return the active reference library, or `None` if missing/disabled (never crashes offline)."""
    global _DEFAULT_CACHE_SIG, _DEFAULT_CACHE_LIB, _LAST_MISSING_REASON, _LAST_CHECKED_PATH

    if _EXPLICIT_OVERRIDE and _ACTIVE_OVERRIDE is not None:
        _guard_v5_caches(_ACTIVE_OVERRIDE)
        return _ACTIVE_OVERRIDE

    if is_feature_off("shipped_library"):
        _LAST_MISSING_REASON = "Shipped reference library disabled via SPECTRA_AXIOM_OFF=shipped_library."
        _LAST_CHECKED_PATH = str(default_library_path())
        return None

    p = default_library_path()
    _LAST_CHECKED_PATH = str(p)
    if not p.is_file():
        _DEFAULT_CACHE_SIG = None
        _DEFAULT_CACHE_LIB = None
        _LAST_MISSING_REASON = (
            f"Reference library file is missing at '{p}'. "
            "Spectra-Axiom started cleanly offline in first-principles physics mode; "
            "restore the bundled library or point SPECTRA_AXIOM_LIBRARY_PATH to a valid .npz library."
        )
        return None

    st = p.stat()
    sig = (str(p.resolve()), int(st.st_size), int(st.st_mtime_ns))
    if _DEFAULT_CACHE_SIG == sig and _DEFAULT_CACHE_LIB is not None:
        _guard_v5_caches(_DEFAULT_CACHE_LIB)
        _LAST_MISSING_REASON = None
        return _DEFAULT_CACHE_LIB

    try:
        origin = "custom_path" if os.environ.get(ENV_LIBRARY_PATH, "").strip() else "shipped_commercial"
        lib = load_library_npz(p, origin=origin)
        _DEFAULT_CACHE_SIG = sig
        _DEFAULT_CACHE_LIB = lib
        _LAST_MISSING_REASON = None
        return lib
    except Exception as exc:
        _DEFAULT_CACHE_SIG = None
        _DEFAULT_CACHE_LIB = None
        _LAST_MISSING_REASON = f"Reference library at '{p}' could not be loaded ({type(exc).__name__}: {exc})."
        return None


def library_status() -> dict[str, Any]:
    """Return structured status metadata about the active reference library (safe when missing)."""
    lib = get_active_library()
    if lib is None:
        disabled = is_feature_off("shipped_library")
        return {
            "available": False,
            "missing": not disabled,
            "mode": "disabled" if disabled else "missing",
            "path": _LAST_CHECKED_PATH,
            "n_spectra": 0,
            "n_groups": 0,
            "groups": {},
            "sources": {},
            "licence": "none",
            "message": _LAST_MISSING_REASON
            or "Reference library is missing. Running offline without reference library search.",
            "docs_reference": "docs/LIBRARY.md",
        }

    grp_arr = np.asarray(lib.group, dtype=str)
    u_g, c_g = np.unique(grp_arr, return_counts=True)
    groups = {str(g): int(c) for g, c in zip(u_g, c_g)}
    non_ood_groups = [g for g in groups if g not in ("", "OOD")]

    sources: dict[str, int] = {}
    src_arr = getattr(lib, "source_id", None)
    if src_arr is not None:
        u_s, c_s = np.unique(np.asarray(src_arr, dtype=str), return_counts=True)
        sources = {str(s): int(c) for s, c in zip(u_s, c_s)}

    if _EXPLICIT_OVERRIDE:
        mode = "explicit_override"
        licence = "caller-supplied (swapped via spectra_axiom.library.use)"
        path = getattr(lib, "path", None)
        msg = f"Active reference library swapped via library.use() ({grp_arr.size} spectra, {len(non_ood_groups)} material groups)."
    else:
        mode = str(getattr(lib, "origin", "shipped_commercial"))
        path = getattr(lib, "path", str(default_library_path()))
        if mode == "shipped_commercial":
            licence = "CC-BY-4.0 (commercial redistribution permitted; see docs/LIBRARY.md)"
            msg = f"Loaded bundled commercially redistributable reference library ({grp_arr.size} spectra across {len(non_ood_groups)} material groups + OOD)."
        else:
            licence = "user-supplied"
            msg = f"Loaded custom reference library from {path} ({grp_arr.size} spectra, {len(non_ood_groups)} material groups)."

    return {
        "available": True,
        "missing": False,
        "mode": mode,
        "path": path,
        "n_spectra": int(grp_arr.size),
        "n_groups": int(len(non_ood_groups)),
        "groups": groups,
        "sources": sources,
        "licence": licence,
        "message": msg,
        "docs_reference": "docs/LIBRARY.md",
    }


def list_optional_libraries() -> list[dict[str, Any]]:
    """Return metadata for optional external libraries that are NOT shipped due to licence terms."""
    out: list[dict[str, Any]] = []
    for lib_id, meta in _load_optional_catalog().items():
        row = {"id": lib_id}
        row.update(meta)
        out.append(row)
    return out


def download_optional_library(
    lib_id: str,
    dest_dir: str | Path | None = None,
    *,
    confirm: bool = False,
    timeout: int = 30,
) -> dict[str, Any]:
    """User-triggered downloader for optional non-shippable libraries (never runs automatically)."""
    catalog = _load_optional_catalog()
    if lib_id not in catalog:
        raise ValueError(f"Unknown optional library '{lib_id}'. Available: {sorted(catalog)}")
    meta = catalog[lib_id]
    if not confirm:
        return {
            "downloaded": False,
            "id": lib_id,
            "requires_confirmation": True,
            "licence": meta["licence"],
            "url": meta["url"],
            "message": (
                f"Optional library '{lib_id}' is not bundled because of its licence ({meta['licence']}). "
                "Re-run with confirm=True (or --confirm) to start the download."
            ),
        }
    if not meta.get("filename"):
        return {
            "downloaded": False,
            "id": lib_id,
            "manual_download_required": True,
            "licence": meta["licence"],
            "url": meta["url"],
            "message": f"Manual download required from {meta['url']}. {meta['notes']}",
        }

    out_dir = Path(dest_dir) if dest_dir is not None else (Path.home() / ".spectra_axiom" / "optional_libraries")
    out_dir.mkdir(parents=True, exist_ok=True)
    dest = out_dir / str(meta["filename"])
    tmp = dest.with_suffix(dest.suffix + ".part")

    req = urllib.request.Request(meta["url"], headers={"User-Agent": "spectra-axiom/4.2"})
    h = hashlib.sha256()
    with urllib.request.urlopen(req, timeout=timeout) as resp, open(tmp, "wb") as fh:
        while True:
            chunk = resp.read(1 << 16)
            if not chunk:
                break
            fh.write(chunk)
            h.update(chunk)
    digest = h.hexdigest()
    expected = meta.get("sha256")
    if expected and digest != expected:
        tmp.unlink(missing_ok=True)
        raise RuntimeError(f"SHA-256 mismatch for {lib_id}: expected {expected}, got {digest}")
    tmp.replace(dest)
    return {
        "downloaded": True,
        "id": lib_id,
        "path": str(dest),
        "sha256": digest,
        "licence": meta["licence"],
        "url": meta["url"],
    }
