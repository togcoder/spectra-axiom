"""Plant custom FTIR reference library manager & CLI wrapper for Spectra-Axiom.

Provides persistent, upgrade-safe storage for plant-measured reference spectra
under ``~/.spectra_axiom/user_references`` (overrideable via
``SPECTRA_AXIOM_USER_DIR``), spectral quality control and normalization onto
the standard 600-point mid-IR grid (402..3996 cm^-1, step 6 cm^-1), same-
instrument preference metadata, and a zero-SciPy ``cli_entry()`` wrapper that
handles ``--add-reference``, ``--list-references``, and ``--remove-reference``
directly while delegating all other CLI invocations to ``spectra_axiom.cli:main``.
"""
from __future__ import annotations

from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import sys
from typing import Any

import numpy as np

ENV_USER_DIR = "SPECTRA_AXIOM_USER_DIR"
ENV_INSTRUMENT = "SPECTRA_AXIOM_INSTRUMENT"

STANDARD_WN = np.arange(402.0, 4000.0, 6.0, dtype=np.float32)  # 600 points: 402..3996 cm^-1
assert STANDARD_WN.size == 600

# Canonical shop-floor alias -> (arena_group, default_material_class)
_NAME_ALIASES: dict[str, tuple[str, str]] = {
    "pc": ("pc", "polycarbonate"),
    "polycarbonate": ("pc", "polycarbonate"),
    "pom": ("pom", "polyoxymethylene"),
    "acetal": ("pom", "polyoxymethylene"),
    "delrin": ("pom", "polyoxymethylene"),
    "polyoxymethylene": ("pom", "polyoxymethylene"),
    "pu": ("pu", "polyurethane"),
    "pur": ("pu", "polyurethane"),
    "tpu": ("pu", "thermoplastic_polyurethane"),
    "polyurethane": ("pu", "polyurethane"),
    "ptfe": ("fluoro", "polytetrafluoroethylene"),
    "teflon": ("fluoro", "polytetrafluoroethylene"),
    "pvdf": ("fluoro", "polyvinylidene_fluoride"),
    "fep": ("fluoro", "fluorinated_ethylene_propylene"),
    "fluoro": ("fluoro", "fluoropolymer"),
    "fluoropolymer": ("fluoro", "fluoropolymer"),
    "eva": ("vinylester", "ethylene_vinyl_acetate"),
    "pvac": ("vinylester", "polyvinyl_acetate"),
    "vinylester": ("vinylester", "polyvinyl_acetate"),
    "pvoh": ("pvoh", "polyvinyl_alcohol"),
    "pva": ("pvoh", "polyvinyl_alcohol"),
    "polyvinyl_alcohol": ("pvoh", "polyvinyl_alcohol"),
    "pe": ("olefin", "polyethylene"),
    "hdpe": ("olefin", "polyethylene"),
    "ldpe": ("olefin", "polyethylene"),
    "lldpe": ("olefin", "polyethylene"),
    "pp": ("olefin", "polypropylene"),
    "olefin": ("olefin", "polyolefin"),
    "polyolefin": ("olefin", "polyolefin"),
    "pet": ("polyester", "polyethylene_terephthalate"),
    "pbt": ("polyester", "polybutylene_terephthalate"),
    "pla": ("polyester", "polylactic_acid"),
    "polyester": ("polyester", "polyester"),
    "pa": ("polyamide", "polyamide"),
    "pa6": ("polyamide", "polyamide_6"),
    "pa66": ("polyamide", "polyamide_66"),
    "nylon": ("polyamide", "polyamide"),
    "polyamide": ("polyamide", "polyamide"),
    "ps": ("styrenic", "polystyrene"),
    "abs": ("styrenic", "acrylonitrile_butadiene_styrene"),
    "san": ("styrenic", "styrene_acrylonitrile"),
    "styrenic": ("styrenic", "polystyrene"),
    "pmma": ("acrylic", "polymethyl_methacrylate"),
    "acrylic": ("acrylic", "polymethyl_methacrylate"),
    "pvc": ("pvc", "polyvinyl_chloride"),
    "epoxy": ("epoxy", "epoxy_resin"),
    "silicone": ("silicone", "polydimethylsiloxane"),
    "pdms": ("silicone", "polydimethylsiloxane"),
    "rubber": ("diene", "diene_rubber"),
    "nbr": ("diene", "nitrile_butadiene_rubber"),
    "sbr": ("diene", "styrene_butadiene_rubber"),
    "epdm": ("diene", "epdm_rubber"),
    "nr": ("diene", "natural_rubber"),
    "cr": ("diene", "chloroprene_rubber"),
    "diene": ("diene", "diene_rubber"),
    "cellulose": ("cellulose", "cellulose"),
    "cotton": ("cellulose", "cotton_cellulose"),
    "protein": ("protein", "protein"),
    "carbonate": ("carbonate", "calcium_carbonate"),
    "caco3": ("carbonate", "calcium_carbonate"),
    "silicate": ("silicate", "silicate"),
    "talc": ("silicate", "talc"),
    "quartz": ("silicate", "quartz"),
    "sulfate": ("sulfate", "sulfate"),
    "oxide": ("oxide", "oxide"),
    "pan": ("pan", "polyacrylonitrile"),
    "peek": ("peek", "polyether_ether_ketone"),
    "peg": ("peg", "polyethylene_glycol"),
    "peo": ("peg", "polyethylene_oxide"),
    "pi": ("polyimide", "polyimide"),
    "kapton": ("polyimide", "polyimide"),
    "polyimide": ("polyimide", "polyimide"),
    "psu": ("sulfone", "polysulfone"),
    "pes": ("sulfone", "polyethersulfone"),
    "sulfone": ("sulfone", "polysulfone"),
    "ood": ("OOD", "OOD"),
}


def get_user_references_dir() -> Path:
    """Return the persistent directory storing plant user references."""
    env_dir = os.environ.get(ENV_USER_DIR, "").strip()
    if env_dir:
        return Path(env_dir).expanduser()
    return Path.home() / ".spectra_axiom" / "user_references"


def _store_paths(user_dir: Path | None = None) -> tuple[Path, Path, Path]:
    base = Path(user_dir) if user_dir is not None else get_user_references_dir()
    return base, base / "references.npz", base / "manifest.json"


def canonicalize_material_name(name: str, material_class: str | None = None) -> tuple[str, str]:
    """Map a shop-floor or polymer name to `(group, material_class)`."""
    raw = name.strip()
    if not raw:
        raise ValueError("Reference material --name must be non-empty.")
    slug = re.sub(r"[^a-z0-9]+", "_", raw.lower()).strip("_")
    if not slug:
        raise ValueError(f"Reference material --name '{name}' contains no alphanumeric characters.")
    if slug in _NAME_ALIASES:
        grp, default_mc = _NAME_ALIASES[slug]
        return grp, (material_class.strip() if material_class and material_class.strip() else default_mc)
    mc = material_class.strip() if material_class and material_class.strip() else slug
    return slug, mc


def normalize_instrument(instrument: str | None) -> str:
    """Normalize an instrument label for case-insensitive matching."""
    if not instrument:
        return ""
    return " ".join(instrument.strip().split())


def _parse_text_spectrum(path: Path) -> tuple[np.ndarray, np.ndarray]:
    """Zero-SciPy parser for 2-column ASCII/CSV/TSV/DPT FTIR files."""
    wns: list[float] = []
    ys: list[float] = []
    text = path.read_text(encoding="utf-8-sig", errors="replace")
    for line in text.splitlines():
        s = line.strip()
        if not s or s.startswith("#") or s.startswith(";"):
            continue
        if "," in s:
            parts = [p.strip() for p in s.split(",")]
        elif "\t" in s:
            parts = [p.strip() for p in s.split("\t")]
        elif ";" in s:
            parts = [p.strip() for p in s.split(";")]
        else:
            parts = s.split()
        if len(parts) < 2:
            continue
        try:
            x = float(parts[0])
            y = float(parts[1])
        except ValueError:
            continue
        if np.isfinite(x) and np.isfinite(y):
            wns.append(x)
            ys.append(y)
    if len(wns) < 2:
        raise ValueError(f"Could not parse 2-column numeric spectrum from '{path}'.")
    return np.asarray(wns, dtype=np.float64), np.asarray(ys, dtype=np.float64)


def _read_raw_spectrum(path: Path) -> tuple[np.ndarray, np.ndarray, str]:
    """Read raw `(wn, y, y_unit)` from CSV/TXT/DPT/JDX/SPA/OPUS without importing SciPy."""
    ext = path.suffix.lower()
    if ext in (".csv", ".txt", ".tsv", ".dpt", ".asc", ".dat", ".xy"):
        wn, y = _parse_text_spectrum(path)
        return wn, y, "auto"
    # Use opus_io for vendor binary/JCAMP formats (.0, .spa, .jdx, .dx, etc.) — zero SciPy!
    from spectra_axiom.opus_io import load_opus_file

    spec = load_opus_file(str(path))
    wn = np.asarray(spec.wavenumbers, dtype=np.float64)
    y = np.asarray(spec.raw_intensity if spec.raw_intensity is not None else spec.absorbance, dtype=np.float64)
    return wn, y, str(getattr(spec, "source_y_unit", "auto") or "auto")


def qc_and_normalize_spectrum(
    wn: np.ndarray,
    y: np.ndarray,
    *,
    y_unit: str = "auto",
) -> tuple[np.ndarray, dict[str, Any]]:
    """Run basic spectral QC and normalize onto `STANDARD_WN` (600 pts, 402..3996 cm^-1).

    Raises `ValueError` on invalid wavenumber axes, non-finite inputs, too few
    points, or flat/zero-signal spectra.
    """
    wn_arr = np.asarray(wn, dtype=np.float64).ravel()
    y_arr = np.asarray(y, dtype=np.float64).ravel()
    if wn_arr.size != y_arr.size or wn_arr.size < 40:
        raise ValueError(
            f"Spectral QC failed: need at least 40 paired (wavenumber, intensity) points, got {wn_arr.size}."
        )
    finite = np.isfinite(wn_arr) & np.isfinite(y_arr)
    if int(np.sum(finite)) < 40:
        raise ValueError(
            f"Spectral QC failed: only {int(np.sum(finite))} finite points (minimum 40 required)."
        )
    wn_f = wn_arr[finite]
    y_f = y_arr[finite]

    # Sort ascending by wavenumber and deduplicate identical wavenumbers
    order = np.argsort(wn_f)
    wn_f = wn_f[order]
    y_f = y_f[order]
    uniq_wn, uniq_idx = np.unique(wn_f, return_index=True)
    if uniq_wn.size < 40:
        raise ValueError(
            f"Spectral QC failed: only {uniq_wn.size} distinct wavenumber points (minimum 40 required)."
        )
    wn_f = uniq_wn
    y_f = y_f[uniq_idx]

    wn_min = float(wn_f[0])
    wn_max = float(wn_f[-1])
    if wn_min < 50.0 or wn_max > 15000.0:
        raise ValueError(
            f"Spectral QC failed: wavenumber range [{wn_min:.1f}, {wn_max:.1f}] cm^-1 is outside valid IR bounds [50, 15000]."
        )
    overlap_min = max(wn_min, float(STANDARD_WN[0]))
    overlap_max = min(wn_max, float(STANDARD_WN[-1]))
    if (overlap_max - overlap_min) < 400.0:
        raise ValueError(
            f"Spectral QC failed: wavenumber span [{wn_min:.1f}, {wn_max:.1f}] cm^-1 overlaps less than 400 cm^-1 with [402, 3996]."
        )

    ptp = float(np.ptp(y_f))
    std = float(np.std(y_f))
    if ptp < 1e-4 or std < 1e-5:
        raise ValueError(
            f"Spectral QC failed: flat or near-zero signal (peak-to-peak={ptp:.2e}, std={std:.2e})."
        )

    # Detect %T or fractional transmittance and convert to absorbance
    detected_unit = y_unit.lower()
    if detected_unit == "auto":
        med = float(np.median(y_f))
        p95 = float(np.percentile(y_f, 95))
        p05 = float(np.percentile(y_f, 5))
        if med > 1.5 and p95 <= 120.0 and p05 >= -5.0:
            detected_unit = "percent_transmittance"
        elif p95 <= 1.15 and p05 >= -0.05 and med > 0.65 and (p95 - med) < 0.25 * (med - p05 + 1e-9):
            detected_unit = "fractional_transmittance"
        else:
            detected_unit = "absorbance"

    if detected_unit in ("percent_transmittance", "%t", "transmittance_pct"):
        t_frac = np.clip(y_f / 100.0, 1e-4, 1.0)
        y_abs = -np.log10(t_frac)
    elif detected_unit in ("fractional_transmittance", "transmittance"):
        t_frac = np.clip(y_f, 1e-4, 1.0)
        y_abs = -np.log10(t_frac)
    else:
        y_abs = y_f.copy()

    # Interpolate onto STANDARD_WN (NaN outside measured bounds)
    grid = np.full(STANDARD_WN.size, np.nan, dtype=np.float32)
    in_bounds = (STANDARD_WN >= wn_min) & (STANDARD_WN <= wn_max)
    if int(np.sum(in_bounds)) < 60:
        raise ValueError(
            f"Spectral QC failed: fewer than 60 standard grid bins covered ({int(np.sum(in_bounds))})."
        )
    interp_vals = np.interp(STANDARD_WN[in_bounds], wn_f, y_abs)
    # Shift baseline to 0 and scale peak max to 1.0 on finite region
    v_min = float(np.min(interp_vals))
    shifted = interp_vals - v_min
    v_max = float(np.max(shifted))
    if not np.isfinite(v_max) or v_max < 1e-6:
        raise ValueError("Spectral QC failed: normalized absorbance collapsed to zero.")
    grid[in_bounds] = (shifted / v_max).astype(np.float32)

    qc_meta = {
        "n_raw_points": int(wn_f.size),
        "n_grid_valid": int(np.sum(in_bounds)),
        "wn_min": round(wn_min, 2),
        "wn_max": round(wn_max, 2),
        "raw_ptp": round(ptp, 6),
        "detected_y_unit": detected_unit,
        "qc_status": "pass",
    }
    return grid, qc_meta


def _write_store(
    user_dir: Path,
    entries: list[dict[str, Any]],
    spectra_cols: list[np.ndarray],
) -> None:
    user_dir.mkdir(parents=True, exist_ok=True)
    _, npz_path, manifest_path = _store_paths(user_dir)
    if entries:
        spectra = np.column_stack([np.asarray(c, dtype=np.float32) for c in spectra_cols]).astype(np.float32)
        group = np.array([str(e["group"]) for e in entries], dtype=str)
        material_class = np.array([str(e["material_class"]) for e in entries], dtype=str)
        source_id = np.array([str(e["source_id"]) for e in entries], dtype=str)
        spectrum_name = np.array([str(e["spectrum_name"]) for e in entries], dtype=str)
        instrument = np.array([str(e.get("instrument", "")) for e in entries], dtype=str)
        ref_id = np.array([str(e["ref_id"]) for e in entries], dtype=str)
    else:
        spectra = np.zeros((STANDARD_WN.size, 0), dtype=np.float32)
        group = np.array([], dtype=str)
        material_class = np.array([], dtype=str)
        source_id = np.array([], dtype=str)
        spectrum_name = np.array([], dtype=str)
        instrument = np.array([], dtype=str)
        ref_id = np.array([], dtype=str)

    # Atomic write via temporary files so interrupted writes never corrupt the store
    tmp_npz = user_dir / ".references.tmp.npz"
    np.savez_compressed(
        tmp_npz,
        wn=STANDARD_WN,
        spectra=spectra,
        group=group,
        material_class=material_class,
        source_id=source_id,
        spectrum_name=spectrum_name,
        instrument=instrument,
        ref_id=ref_id,
    )
    tmp_npz.replace(npz_path)

    tmp_json = user_dir / ".manifest.tmp.json"
    tmp_json.write_text(
        json.dumps({"version": 1, "entries": entries}, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    tmp_json.replace(manifest_path)


def _load_store_raw(user_dir: Path | None = None) -> tuple[list[dict[str, Any]], list[np.ndarray]]:
    base, npz_path, manifest_path = _store_paths(user_dir)
    if not npz_path.is_file() or not manifest_path.is_file():
        return [], []
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    entries = list(manifest.get("entries", []))
    with np.load(npz_path, allow_pickle=False) as d:
        spectra = np.asarray(d["spectra"], dtype=np.float32)
    if spectra.ndim != 2 or spectra.shape[0] != STANDARD_WN.size or spectra.shape[1] != len(entries):
        raise ValueError(
            f"Corrupt user reference store in '{base}': manifest has {len(entries)} entries vs spectra shape {spectra.shape}."
        )
    cols = [spectra[:, i].copy() for i in range(spectra.shape[1])]
    return entries, cols


def store_signature(user_dir: Path | None = None) -> tuple[Any, ...]:
    """Cheap filesystem stat signature used by `library.py` to invalidate caches on edits."""
    base, npz_path, manifest_path = _store_paths(user_dir)
    if not npz_path.is_file() or not manifest_path.is_file():
        return (str(base), 0, 0, 0, 0)
    st_n = npz_path.stat()
    st_m = manifest_path.stat()
    return (str(base), int(st_n.st_size), int(st_n.st_mtime_ns), int(st_m.st_size), int(st_m.st_mtime_ns))


def add_reference(
    file_path: str | Path,
    name: str,
    *,
    instrument: str | None = None,
    material_class: str | None = None,
    user_dir: str | Path | None = None,
) -> dict[str, Any]:
    """Validate, normalize, and persistently store a plant FTIR reference spectrum."""
    fp = Path(file_path)
    if not fp.is_file():
        raise FileNotFoundError(f"Reference spectrum file not found: {fp}")

    grp, mclass = canonicalize_material_name(name, material_class=material_class)
    inst = normalize_instrument(instrument)
    wn, y, y_unit = _read_raw_spectrum(fp)
    norm_vec, qc_meta = qc_and_normalize_spectrum(wn, y, y_unit=y_unit)

    base = Path(user_dir) if user_dir is not None else get_user_references_dir()
    entries, cols = _load_store_raw(base)

    # Generate deterministic-prefix unique ref_id
    digest = hashlib.sha1(
        f"{fp.name}|{grp}|{inst}|{datetime.now(timezone.utc).isoformat()}|{len(entries)}".encode("utf-8")
    ).hexdigest()[:8]
    ref_id = f"uref_{grp}_{digest}"
    inst_slug = re.sub(r"[^a-z0-9]+", "_", inst.lower()).strip("_") if inst else "unspecified"
    source_id = f"user_ref:{inst_slug}:{ref_id}"
    spec_name = f"user:{name.strip()}:{fp.stem}" + (f" [{inst}]" if inst else "")

    entry = {
        "ref_id": ref_id,
        "name": name.strip(),
        "group": grp,
        "material_class": mclass,
        "instrument": inst,
        "source_id": source_id,
        "spectrum_name": spec_name,
        "source_file": str(fp.resolve()),
        "added_at": datetime.now(timezone.utc).isoformat(),
        **qc_meta,
    }
    entries.append(entry)
    cols.append(norm_vec)
    _write_store(base, entries, cols)

    # Invalidate in-process library cache if library module is already loaded
    lib_mod = sys.modules.get("spectra_axiom.library")
    if lib_mod is not None and hasattr(lib_mod, "_invalidate_user_cache"):
        lib_mod._invalidate_user_cache()

    return entry


def list_references(*, user_dir: str | Path | None = None) -> list[dict[str, Any]]:
    """Return metadata records for all stored plant user references."""
    entries, _ = _load_store_raw(Path(user_dir) if user_dir is not None else None)
    return entries


def remove_reference(
    identifier: str,
    *,
    user_dir: str | Path | None = None,
) -> list[dict[str, Any]]:
    """Remove stored user reference(s) matching `ref_id`, exact `name`, canonical `group`, or `'all'`.

    Returns the list of removed entry dicts (empty list if nothing matched).
    """
    target = identifier.strip()
    if not target:
        return []
    base = Path(user_dir) if user_dir is not None else get_user_references_dir()
    entries, cols = _load_store_raw(base)
    if not entries:
        return []

    target_low = target.lower()
    if target_low == "all":
        removed = list(entries)
        _write_store(base, [], [])
        lib_mod = sys.modules.get("spectra_axiom.library")
        if lib_mod is not None and hasattr(lib_mod, "_invalidate_user_cache"):
            lib_mod._invalidate_user_cache()
        return removed
    target_grp: str | None = None
    try:
        target_grp, _ = canonicalize_material_name(target)
    except ValueError:
        target_grp = None

    kept_entries: list[dict[str, Any]] = []
    kept_cols: list[np.ndarray] = []
    removed: list[dict[str, Any]] = []
    for e, c in zip(entries, cols):
        matched = (
            str(e.get("ref_id", "")).lower() == target_low
            or str(e.get("name", "")).lower() == target_low
            or (target_grp is not None and str(e.get("group", "")).lower() == target_grp.lower())
        )
        if matched:
            removed.append(e)
        else:
            kept_entries.append(e)
            kept_cols.append(c)

    if removed:
        _write_store(base, kept_entries, kept_cols)
        lib_mod = sys.modules.get("spectra_axiom.library")
        if lib_mod is not None and hasattr(lib_mod, "_invalidate_user_cache"):
            lib_mod._invalidate_user_cache()
    return removed


def _max_shift_spectral_similarity(
    u: np.ndarray,
    v: np.ndarray,
    *,
    max_shift: int = 1,
) -> tuple[float, float]:
    """Return `(max_abs_pearson, max_d1_pearson)` over `±max_shift` grid bins (zero SciPy)."""
    best_abs = -1.0
    best_d1 = -1.0
    for shift in range(-max_shift, max_shift + 1):
        if shift == 0:
            a, b = u, v
        elif shift > 0:
            a, b = u[shift:], v[:-shift]
        else:
            a, b = u[:shift], v[-shift:]
        m = np.isfinite(a) & np.isfinite(b)
        if int(np.sum(m)) < 60:
            continue
        aa = a[m].astype(np.float64, copy=False)
        bb = b[m].astype(np.float64, copy=False)
        da0 = aa - float(np.mean(aa))
        db0 = bb - float(np.mean(bb))
        den0 = float(np.linalg.norm(da0) * np.linalg.norm(db0))
        if den0 > 1e-12:
            r0 = float(np.dot(da0, db0) / den0)
            if r0 > best_abs:
                best_abs = r0
        m2 = m[:-1] & m[1:]
        if int(np.sum(m2)) >= 50:
            da1 = np.diff(a.astype(np.float64, copy=False))[m2]
            db1 = np.diff(b.astype(np.float64, copy=False))[m2]
            da1 = da1 - float(np.mean(da1))
            db1 = db1 - float(np.mean(db1))
            den1 = float(np.linalg.norm(da1) * np.linalg.norm(db1))
            if den1 > 1e-12:
                r1 = float(np.dot(da1, db1) / den1)
                if r1 > best_d1:
                    best_d1 = r1
    return best_abs, best_d1


def _conflicts_spectrally_with_same_instrument(
    same_cols: np.ndarray,
    cand_col: np.ndarray,
    *,
    d1_thresh: float = 0.88,
    abs_thresh: float = 0.92,
    abs_d1_floor: float = 0.80,
) -> bool:
    """Return True if `cand_col` is spectrally equivalent to any same-instrument reference.

    Catches the real-world shop-floor case where the exact same polymer is enrolled
    under two different plant names on two different spectrometers (e.g. `resin_alpha`
    on Bruker Alpha II and `resin_beta` on Thermo Nicolet iS50), preventing zero-margin
    ties (`None`) while preserving genuinely distinct materials stored on other instruments.
    """
    for k in range(same_cols.shape[1]):
        r_abs, r_d1 = _max_shift_spectral_similarity(same_cols[:, k], cand_col, max_shift=1)
        if r_d1 >= d1_thresh or (r_abs >= abs_thresh and r_d1 >= abs_d1_floor):
            return True
    return False


def load_user_reference_arrays(
    *,
    user_dir: str | Path | None = None,
    active_instrument: str | None = None,
) -> dict[str, Any] | None:
    """Load user reference arrays ready for merging into `ReferenceLibrary`.

    Same-instrument preference is applied **per material group** with spectral-alias
    conflict resolution: when `active_instrument` is provided,
    1. Any material group that has at least one reference measured on `active_instrument`
       (case-insensitive) keeps ONLY its same-instrument references (placed first).
    2. Any non-same-instrument reference group whose spectrum is spectrally equivalent
       to a same-instrument reference (same polymer enrolled under a different name on
       another spectrometer) is superseded so the active instrument's label wins cleanly
       without causing zero-margin abstention (`None`).
    3. Distinct material groups that have no reference on `active_instrument` preserve
       their stored references (instrument-agnostic first, then other-instrument refs).
    """
    base, npz_path, manifest_path = _store_paths(Path(user_dir) if user_dir is not None else None)
    if not npz_path.is_file() or not manifest_path.is_file():
        return None
    with np.load(npz_path, allow_pickle=False) as d:
        wn = np.asarray(d["wn"], dtype=np.float32)
        spectra = np.asarray(d["spectra"], dtype=np.float32)
        group = np.asarray(d["group"], dtype=str)
        material_class = np.asarray(d["material_class"], dtype=str)
        source_id = np.asarray(d["source_id"], dtype=str)
        spectrum_name = np.asarray(d["spectrum_name"], dtype=str)
        instrument = np.asarray(d["instrument"], dtype=str) if "instrument" in d else np.full(group.size, "", dtype=str)

    if spectra.ndim != 2 or spectra.shape[1] == 0:
        return None

    n = spectra.shape[1]
    act = normalize_instrument(active_instrument).lower()
    inst_low = np.array([normalize_instrument(x).lower() for x in instrument], dtype=str)

    same_mask = (inst_low == act) if act else np.zeros(n, dtype=bool)
    preferred_groups: set[str] = set()
    suppressed_alias_groups: set[str] = set()
    if act and bool(np.any(same_mask)):
        same_idx = np.where(same_mask)[0]
        preferred_groups = set(group[same_idx].tolist())
        same_cols = spectra[:, same_idx]

        # Identify non-same-instrument (group, instrument) pairs that spectrally duplicate
        # a same-instrument reference under a different label (e.g. two plant names for the same resin).
        suppressed_pairs: set[tuple[str, str]] = set()
        for j in range(n):
            if same_mask[j]:
                continue
            g_j = str(group[j])
            if g_j in preferred_groups:
                continue
            pair_j = (g_j, str(inst_low[j]))
            if pair_j in suppressed_pairs:
                continue
            if _conflicts_spectrally_with_same_instrument(same_cols, spectra[:, j]):
                suppressed_pairs.add(pair_j)
                suppressed_alias_groups.add(g_j)

        keep_other_mask = np.zeros(n, dtype=bool)
        for j in range(n):
            if same_mask[j]:
                continue
            g_j = str(group[j])
            if g_j in preferred_groups:
                continue
            if (g_j, str(inst_low[j])) in suppressed_pairs:
                continue
            keep_other_mask[j] = True

        agnostic_other_idx = np.where(keep_other_mask & (inst_low == ""))[0]
        other_inst_other_idx = np.where(keep_other_mask & (inst_low != ""))[0]
        order = np.concatenate([same_idx, agnostic_other_idx, other_inst_other_idx])
    else:
        order = np.arange(n, dtype=np.int64)

    return {
        "wn": wn,
        "spectra": np.ascontiguousarray(spectra[:, order]),
        "group": group[order],
        "material_class": material_class[order],
        "source_id": source_id[order],
        "spectrum_name": spectrum_name[order],
        "instrument": instrument[order],
        "n_same_instrument": int(np.sum(same_mask)),
        "preferred_groups": sorted(preferred_groups),
        "suppressed_alias_groups": sorted(suppressed_alias_groups),
        "path": str(npz_path),
    }


def _extract_flag_value(args: list[str], flag: str) -> tuple[str | None, list[str]]:
    """Extract `--flag VALUE` or `--flag=VALUE` from `args`, returning `(val, rest)`."""
    rest: list[str] = []
    val: str | None = None
    i = 0
    while i < len(args):
        tok = args[i]
        if tok == flag:
            if i + 1 >= len(args):
                raise ValueError(f"Missing value after {flag}")
            val = args[i + 1]
            i += 2
            continue
        if tok.startswith(flag + "="):
            val = tok.split("=", 1)[1]
            i += 1
            continue
        rest.append(tok)
        i += 1
    return val, rest


def _handle_user_ref_cli(argv: list[str]) -> int:
    """Zero-SciPy handler for `--add-reference`, `--list-references`, `--remove-reference`."""
    as_json = "--json" in argv
    args = [a for a in argv if a != "--json"]

    try:
        add_file, args = _extract_flag_value(args, "--add-reference")
        rem_id, args = _extract_flag_value(args, "--remove-reference")
        name_val, args = _extract_flag_value(args, "--name")
        inst_val, args = _extract_flag_value(args, "--instrument")
        mc_val, args = _extract_flag_value(args, "--material-class")
        list_flag = "--list-references" in args
        args = [a for a in args if a != "--list-references"]

        if add_file is not None:
            if not name_val:
                raise ValueError("--add-reference requires --name <material> (e.g. --name pc).")
            entry = add_reference(
                add_file,
                name_val,
                instrument=inst_val,
                material_class=mc_val,
            )
            if as_json:
                print(json.dumps({"status": "added", "entry": entry}, indent=2, ensure_ascii=False))
            else:
                inst_note = f" | instrument={entry['instrument']}" if entry["instrument"] else ""
                print(
                    f"Added plant reference '{entry['ref_id']}': group={entry['group']} "
                    f"({entry['material_class']}){inst_note} | "
                    f"range={entry['wn_min']:.0f}-{entry['wn_max']:.0f} cm^-1 "
                    f"({entry['n_grid_valid']}/600 bins, {entry['detected_y_unit']})"
                )
            return 0

        if rem_id is not None:
            removed = remove_reference(rem_id)
            if as_json:
                print(json.dumps({"status": "removed" if removed else "not_found", "removed": removed}, indent=2))
            else:
                if removed:
                    print(f"Removed {len(removed)} plant reference(s) matching '{rem_id}'.")
                else:
                    print(f"No plant references matched '{rem_id}'.")
            return 0 if removed else 1

        if list_flag:
            entries = list_references()
            if as_json:
                print(json.dumps({"store_dir": str(get_user_references_dir()), "count": len(entries), "entries": entries}, indent=2))
            else:
                if not entries:
                    print(f"No plant references stored in {get_user_references_dir()}.")
                else:
                    print(f"Plant references in {get_user_references_dir()} ({len(entries)} total):")
                    for e in entries:
                        inst_s = e.get("instrument") or "any"
                        print(f"  {e['ref_id']}  group={e['group']:12s}  name={e['name']:16s}  instrument={inst_s}")
            return 0
    except Exception as exc:
        if as_json:
            print(json.dumps({"status": "error", "error": str(exc)}, indent=2))
        else:
            print(f"Error: {exc}", file=sys.stderr)
        return 2

    return 0


def cli_entry(argv: list[str] | None = None) -> int:
    """Package entry point (`spectra-axiom`).

    Handles `--add-reference`, `--list-references`, and `--remove-reference`
    directly with zero SciPy imports (< 1 s), and forwards all other CLI calls
    straight to `spectra_axiom.cli:main` (preserving optional `--instrument`
    preference via `SPECTRA_AXIOM_INSTRUMENT`).
    """
    args = list(sys.argv[1:] if argv is None else argv)
    ref_flags = ("--add-reference", "--list-references", "--remove-reference")
    if any(a == f or a.startswith(f + "=") for a in args for f in ref_flags):
        rc = _handle_user_ref_cli(args)
        if argv is None:
            raise SystemExit(rc)
        return rc

    # Support optional `--instrument <name>` on normal identification commands without editing cli.py
    prev_inst = os.environ.get(ENV_INSTRUMENT)
    inst_val = None
    fwd_args = args
    if any(a == "--instrument" or a.startswith("--instrument=") for a in args):
        try:
            inst_val, fwd_args = _extract_flag_value(args, "--instrument")
        except ValueError as exc:
            print(f"Error: {exc}", file=sys.stderr)
            if argv is None:
                raise SystemExit(2)
            return 2

    from spectra_axiom.cli import main as _cli_main

    if inst_val is not None:
        os.environ[ENV_INSTRUMENT] = normalize_instrument(inst_val)
    try:
        return _cli_main(fwd_args)
    finally:
        if inst_val is not None:
            if prev_inst is None:
                os.environ.pop(ENV_INSTRUMENT, None)
            else:
                os.environ[ENV_INSTRUMENT] = prev_inst
