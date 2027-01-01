"""Swappable FTIR reference library manager for Spectra-Axiom.

Holds the active reference library for the identification (`v5_identify`) and
mixture (`v5_mix`) engines, supports swapping via `use(lib)` (used by
`bench/arena.py` to inject the lab-removed reference library), loads the
bundled commercially redistributable library (`CC0`/`CC-BY-4.0`/`MIT`/Public
Domain, documented in `docs/LIBRARY.md`) by default, merges persistent plant
user references (`spectra_axiom.user_references`, preferring same-instrument
references when an active instrument is set), degrades gracefully offline when
the library file is absent, and provides an explicit user-triggered downloader
for non-shippable optional libraries.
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
ENV_INSTRUMENT = "SPECTRA_AXIOM_INSTRUMENT"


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
    instrument: np.ndarray | None = None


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
_ACTIVE_INSTRUMENT: str | None = None
_DEFAULT_CACHE_SIG: tuple[Any, ...] | None = None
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


def set_active_instrument(instrument: str | None) -> None:
    """Set (or clear with `None`) the active instrument name for user-reference preference."""
    global _ACTIVE_INSTRUMENT, _DEFAULT_CACHE_SIG, _DEFAULT_CACHE_LIB
    cleaned = " ".join(instrument.strip().split()) if instrument and instrument.strip() else None
    if cleaned != _ACTIVE_INSTRUMENT:
        _ACTIVE_INSTRUMENT = cleaned
        _DEFAULT_CACHE_SIG = None
        _DEFAULT_CACHE_LIB = None


def get_active_instrument(instrument: str | None = None) -> str:
    """Resolve active instrument from explicit argument, `set_active_instrument`, or env."""
    if instrument is not None and instrument.strip():
        return " ".join(instrument.strip().split())
    if _ACTIVE_INSTRUMENT:
        return _ACTIVE_INSTRUMENT
    env_i = os.environ.get(ENV_INSTRUMENT, "").strip()
    return " ".join(env_i.split()) if env_i else ""


def _invalidate_user_cache() -> None:
    """Invalidate cached merged default library after user references are modified."""
    global _DEFAULT_CACHE_SIG, _DEFAULT_CACHE_LIB
    _DEFAULT_CACHE_SIG = None
    _DEFAULT_CACHE_LIB = None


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
    """Clear any explicit override, active instrument, reload cache, and flush v5 per-library caches."""
    global _ACTIVE_OVERRIDE, _EXPLICIT_OVERRIDE, _ACTIVE_INSTRUMENT, _DEFAULT_CACHE_SIG, _DEFAULT_CACHE_LIB, _LAST_MISSING_REASON, _LAST_CHECKED_PATH
    _ACTIVE_OVERRIDE = None
    _EXPLICIT_OVERRIDE = False
    _ACTIVE_INSTRUMENT = None
    _DEFAULT_CACHE_SIG = None
    _DEFAULT_CACHE_LIB = None
    _LAST_MISSING_REASON = None
    _LAST_CHECKED_PATH = None
    _clear_all_v5_caches()



def _r5_data_dir(base_npz_path: Path) -> Path:
    return base_npz_path.parent / "r5_data"


def _active_r5_data_files(base_npz_path: Path) -> list[tuple[str, Path, int, int]]:
    """Return active toggleable Round 5 data overlay files: (short_id, path, size, mtime_ns)."""
    if base_npz_path.name != DEFAULT_LIBRARY_FILENAME or is_feature_off("r5_data"):
        return []
    d = _r5_data_dir(base_npz_path)
    if not d.is_dir():
        return []
    out: list[tuple[str, Path, int, int]] = []
    for f in sorted(d.glob("*.npz")):
        sid = f.stem.lower()
        if is_feature_off(f"r5_data_{sid}"):
            continue
        try:
            st = f.stat()
            out.append((sid, f, int(st.st_size), int(st.st_mtime_ns)))
        except OSError:
            continue
    return out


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
        batch_tag = np.asarray(d["batch_tag"], dtype=str) if "batch_tag" in d else None
        coreset_keep = np.asarray(d["coreset_keep"], dtype=bool) if "coreset_keep" in d else None
        coreset_keep_r5 = np.asarray(d["coreset_keep_r5"], dtype=bool) if "coreset_keep_r5" in d else None

    if spectra.ndim != 2 or spectra.shape[0] != wn.size or spectra.shape[1] != group.size:
        raise ValueError(
            f"Reference library {p} shape mismatch: wn={wn.shape}, spectra={spectra.shape}, group={group.shape}"
        )

    keep = np.ones(group.size, dtype=bool)
    off_exp = is_feature_off("r3_factory_expansion")
    off_cs = is_feature_off("r3_factory_coreset")
    off_r5_exp = is_feature_off("r5_sources_expansion")
    off_r5_cs = is_feature_off("r5_sources_coreset")
    use_r5_data = False
    if batch_tag is not None and off_exp:
        keep &= batch_tag == "r2_base"
    elif off_r5_cs:
        if batch_tag is not None and off_r5_exp:
            keep &= batch_tag != "r5_new"
    elif off_cs:
        if batch_tag is not None:
            keep &= batch_tag != "r5_new"
    elif coreset_keep_r5 is not None and not off_r5_exp:
        keep &= coreset_keep_r5
        use_r5_data = True
    elif coreset_keep is not None:
        keep &= coreset_keep

    ov_files = _active_r5_data_files(p) if use_r5_data else []
    ov_specs: list[np.ndarray] = []
    ov_groups: list[np.ndarray] = []
    ov_mcls: list[np.ndarray] = []
    ov_sids: list[np.ndarray] = []
    ov_names: list[np.ndarray] = []
    ov_tag_parts: list[str] = []
    for ov_sid, ov_path, ov_sz, ov_mt in ov_files:
        with np.load(ov_path, allow_pickle=False) as od:
            ov_s = np.asarray(od["spectra"], dtype=np.float32)
            ov_g = np.asarray(od["group"], dtype=str)
            ov_m = np.asarray(od["material_class"], dtype=str)
            ov_src = np.asarray(od["source_id"], dtype=str)
            ov_nm = np.asarray(od["spectrum_name"], dtype=str)
            ov_rep = np.asarray(od["replaces_indices"], dtype=np.int64)
        if ov_s.ndim != 2 or ov_s.shape[0] != wn.size or ov_s.shape[1] != ov_g.size:
            raise ValueError(f"Overlay {ov_path} shape mismatch: {ov_s.shape} vs wn={wn.shape}")
        if ov_rep.size:
            keep[ov_rep] = False
        ov_specs.append(ov_s)
        ov_groups.append(ov_g)
        ov_mcls.append(ov_m)
        ov_sids.append(ov_src)
        ov_names.append(ov_nm)
        ov_tag_parts.append(f"{ov_sid}:{ov_sz}:{ov_mt}")

    if not np.all(keep):
        spectra = np.ascontiguousarray(spectra[:, keep])
        group = group[keep]
        material_class = material_class[keep]
        if source_id is not None:
            source_id = source_id[keep]
        if spectrum_name is not None:
            spectrum_name = spectrum_name[keep]

    if ov_specs:
        spectra = np.ascontiguousarray(np.concatenate([spectra, *ov_specs], axis=1), dtype=np.float32)
        group = np.concatenate([group, *ov_groups]).astype(str)
        material_class = np.concatenate([material_class, *ov_mcls]).astype(str)
        if source_id is not None:
            source_id = np.concatenate([source_id, *ov_sids]).astype(str)
        if spectrum_name is not None:
            spectrum_name = np.concatenate([spectrum_name, *ov_names]).astype(str)

    ov_sig = ",".join(ov_tag_parts)
    flag_tag = f"exp={int(not off_exp)}:cs={int(not off_cs)}:r5exp={int(not off_r5_exp)}:r5cs={int(not off_r5_cs)}:r5data={ov_sig}"
    key = int(zlib.crc32(f"{p.resolve()}:{st.st_size}:{st.st_mtime_ns}:{flag_tag}".encode("utf-8")) & 0x7FFFFFFF)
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
        instrument=np.full(group.size, "", dtype=str),
    )
    _guard_v5_caches(lib)
    return lib


def _merge_with_user_references(
    base_lib: ReferenceLibrary | None,
    user_data: dict[str, Any] | None,
    *,
    active_instrument: str = "",
) -> ReferenceLibrary | None:
    """Merge plant user references with the bundled library, preferring same-instrument refs."""
    if user_data is None:
        return base_lib

    u_wn = user_data["wn"]
    u_spec = user_data["spectra"]
    u_grp = user_data["group"]
    u_mc = user_data["material_class"]
    u_src = user_data["source_id"]
    u_nam = user_data["spectrum_name"]
    u_inst = user_data["instrument"]

    if base_lib is None:
        key_seed = f"user_only:{user_data['path']}:{u_spec.shape}:{active_instrument.lower()}:{u_src.tolist()}"
        key = int(zlib.crc32(key_seed.encode("utf-8")) & 0x7FFFFFFF) or 1
        lib = ReferenceLibrary(
            wn=u_wn,
            spectra=u_spec,
            group=u_grp,
            material_class=u_mc,
            key=key,
            source_id=u_src,
            spectrum_name=u_nam,
            origin="user_references",
            path=user_data["path"],
            instrument=u_inst,
        )
        _guard_v5_caches(lib)
        return lib

    # Align user spectra onto base_lib.wn if grid differs (normally both are 600-pt 402..3996)
    if u_wn.size == base_lib.wn.size and np.allclose(u_wn, base_lib.wn, atol=1e-3):
        u_spec_aligned = u_spec
    else:
        cols = []
        for j in range(u_spec.shape[1]):
            v = u_spec[:, j]
            ok = np.isfinite(v)
            col = np.full(base_lib.wn.size, np.nan, dtype=np.float32)
            if int(np.sum(ok)) >= 2:
                w_ok = u_wn[ok]
                in_b = (base_lib.wn >= float(w_ok[0])) & (base_lib.wn <= float(w_ok[-1]))
                col[in_b] = np.interp(base_lib.wn[in_b], w_ok, v[ok]).astype(np.float32)
            cols.append(col)
        u_spec_aligned = np.column_stack(cols).astype(np.float32)

    b_n = base_lib.group.size
    b_src = base_lib.source_id if base_lib.source_id is not None else np.full(b_n, base_lib.origin, dtype=str)
    b_nam = base_lib.spectrum_name if base_lib.spectrum_name is not None else np.array([f"ref_{i}" for i in range(b_n)], dtype=str)
    b_inst = base_lib.instrument if base_lib.instrument is not None else np.full(b_n, "", dtype=str)

    # Place user references FIRST so same-instrument user references take priority on ties/matches
    spectra = np.ascontiguousarray(np.concatenate([u_spec_aligned, base_lib.spectra], axis=1))
    group = np.concatenate([u_grp, base_lib.group])
    material_class = np.concatenate([u_mc, base_lib.material_class])
    source_id = np.concatenate([u_src, b_src])
    spectrum_name = np.concatenate([u_nam, b_nam])
    instrument = np.concatenate([u_inst, b_inst])

    key_seed = f"merged:{base_lib.key}:{user_data['path']}:{u_spec.shape}:{active_instrument.lower()}:{u_src.tolist()}"
    key = int(zlib.crc32(key_seed.encode("utf-8")) & 0x7FFFFFFF) or 1
    lib = ReferenceLibrary(
        wn=base_lib.wn,
        spectra=spectra,
        group=group,
        material_class=material_class,
        key=key,
        source_id=source_id,
        spectrum_name=spectrum_name,
        origin=f"{base_lib.origin}+user_references",
        path=base_lib.path,
        instrument=instrument,
    )
    _guard_v5_caches(lib)
    return lib


def get_active_library(instrument: str | None = None) -> Any:
    """Return the active reference library, or `None` if missing/disabled (never crashes offline).

    Explicit `library.use(lib)` overrides (such as `bench/arena.py`) are always
    returned untouched without merging plant user references.
    """
    global _DEFAULT_CACHE_SIG, _DEFAULT_CACHE_LIB, _LAST_MISSING_REASON, _LAST_CHECKED_PATH

    if _EXPLICIT_OVERRIDE and _ACTIVE_OVERRIDE is not None:
        _guard_v5_caches(_ACTIVE_OVERRIDE)
        return _ACTIVE_OVERRIDE

    off_shipped = is_feature_off("shipped_library")
    off_exp = is_feature_off("r3_factory_expansion")
    off_cs = is_feature_off("r3_factory_coreset")
    off_r5_exp = is_feature_off("r5_sources_expansion")
    off_r5_cs = is_feature_off("r5_sources_coreset")
    off_user = is_feature_off("user_references")
    active_inst = get_active_instrument(instrument)

    from spectra_axiom import user_references as _uref

    u_sig = ("off",) if off_user else _uref.store_signature()

    p = default_library_path()
    _LAST_CHECKED_PATH = str(p)
    if off_shipped:
        p_sig: tuple[Any, ...] = ("disabled",)
    elif not p.is_file():
        p_sig = ("missing", str(p))
    else:
        st = p.stat()
        p_sig = (str(p.resolve()), int(st.st_size), int(st.st_mtime_ns))

    r5_data_sig = tuple(
        (sid, sz, mt)
        for sid, _, sz, mt in (
            _active_r5_data_files(p)
            if (not off_shipped and p.is_file() and not off_exp and not off_cs and not off_r5_exp and not off_r5_cs)
            else []
        )
    )
    sig = (
        p_sig,
        int(off_exp),
        int(off_cs),
        int(off_r5_exp),
        int(off_r5_cs),
        r5_data_sig,
        int(off_user),
        u_sig,
        active_inst.lower(),
    )
    if _DEFAULT_CACHE_SIG == sig and _DEFAULT_CACHE_LIB is not None:
        _guard_v5_caches(_DEFAULT_CACHE_LIB)
        _LAST_MISSING_REASON = None
        return _DEFAULT_CACHE_LIB

    base_lib: ReferenceLibrary | None = None
    if off_shipped:
        _LAST_MISSING_REASON = "Shipped reference library disabled via SPECTRA_AXIOM_OFF=shipped_library."
    elif not p.is_file():
        _LAST_MISSING_REASON = (
            f"Reference library file is missing at '{p}'. "
            "Spectra-Axiom started cleanly offline in first-principles physics mode; "
            "restore the bundled library or point SPECTRA_AXIOM_LIBRARY_PATH to a valid .npz library."
        )
    else:
        try:
            origin = "custom_path" if os.environ.get(ENV_LIBRARY_PATH, "").strip() else "shipped_commercial"
            base_lib = load_library_npz(p, origin=origin)
            _LAST_MISSING_REASON = None
        except Exception as exc:
            _LAST_MISSING_REASON = f"Reference library at '{p}' could not be loaded ({type(exc).__name__}: {exc})."
            base_lib = None

    user_data = None
    if not off_user:
        try:
            user_data = _uref.load_user_reference_arrays(active_instrument=active_inst)
        except Exception:
            user_data = None

    merged = _merge_with_user_references(base_lib, user_data, active_instrument=active_inst)
    if merged is None:
        _DEFAULT_CACHE_SIG = None
        _DEFAULT_CACHE_LIB = None
        return None

    _DEFAULT_CACHE_SIG = sig
    _DEFAULT_CACHE_LIB = merged
    if base_lib is not None or user_data is not None:
        _LAST_MISSING_REASON = None
    return merged


def library_status() -> dict[str, Any]:
    """Return structured status metadata about the active reference library (safe when missing)."""
    from spectra_axiom import user_references as _uref

    lib = get_active_library()
    active_inst = get_active_instrument()
    user_dir = str(_uref.get_user_references_dir())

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
            "n_user_references": 0,
            "user_references_dir": user_dir,
            "active_instrument": active_inst,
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
    n_user_refs = 0
    src_arr = getattr(lib, "source_id", None)
    if src_arr is not None:
        s_str = np.asarray(src_arr, dtype=str)
        u_s, c_s = np.unique(s_str, return_counts=True)
        sources = {str(s): int(c) for s, c in zip(u_s, c_s)}
        n_user_refs = int(np.sum(np.char.startswith(s_str, "user_ref:")))

    if _EXPLICIT_OVERRIDE:
        mode = "explicit_override"
        licence = "caller-supplied (swapped via spectra_axiom.library.use)"
        path = getattr(lib, "path", None)
        msg = f"Active reference library swapped via library.use() ({grp_arr.size} spectra, {len(non_ood_groups)} material groups)."
    else:
        mode = str(getattr(lib, "origin", "shipped_commercial"))
        path = getattr(lib, "path", str(default_library_path()))
        if mode.startswith("shipped_commercial"):
            licence = "CC0 / CC-BY-4.0 / CC BY 3.0 AU / MIT / US Govt Public Domain (commercial redistribution permitted; see docs/LIBRARY.md)"
            extra = f" + {n_user_refs} plant user reference(s)" if n_user_refs else ""
            msg = f"Loaded bundled commercially redistributable reference library ({grp_arr.size} spectra across {len(non_ood_groups)} material groups + OOD{extra})."
        elif mode == "user_references":
            licence = "plant-local user references"
            msg = f"Loaded {n_user_refs} plant user reference(s) from {path}."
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
        "n_user_references": n_user_refs,
        "user_references_dir": user_dir,
        "active_instrument": active_inst,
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
