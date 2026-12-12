"""Stage 1: Offline Bruker OPUS (.0) ingestion, unit normalization, masking, arPLS baseline, and noise estimation."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import numpy as np
from scipy import sparse
from scipy.sparse.linalg import spsolve

# Narrow CO2 mask preserving the 2245-2295 cm^-1 isocyanate (-N=C=O) window (ADR-0001).
CO2_MASK_RANGE: tuple[float, float] = (2295.0, 2395.0)
# Diamond ATR two-phonon absorption core window; 2235-2295 cm^-1 is flagged as attenuated wing.
DIAMOND_ATR_MASK_RANGE: tuple[float, float] = (1900.0, 2235.0)
DIAMOND_WING_RANGE: tuple[float, float] = (2235.0, 2295.0)


@dataclass
class Spectrum:
    """Conditioned FTIR absorbance spectrum with explicit masks and noise floor."""

    wavenumbers: np.ndarray
    absorbance: np.ndarray
    baseline: np.ndarray
    corrected: np.ndarray
    valid_mask: np.ndarray
    sigma_noise: float
    modality: str = "diamond_atr"
    source_unit: str = "AB"
    mask_ranges: dict[str, list[tuple[float, float]]] = field(default_factory=dict)
    metadata: dict[str, Any] = field(default_factory=dict)

    @property
    def min_wn(self) -> float:
        return float(self.wavenumbers[0])

    @property
    def max_wn(self) -> float:
        return float(self.wavenumbers[-1])


def transmittance_to_absorbance(values: np.ndarray) -> tuple[np.ndarray, str]:
    """Convert transmittance (either 0-100 %T or 0-1 fraction) to absorbance."""
    arr = np.asarray(values, dtype=float)
    finite = arr[np.isfinite(arr)]
    if finite.size == 0:
        raise ValueError("Transmittance array contains no finite values.")
    p95 = float(np.percentile(finite, 95))
    if p95 > 1.5:
        frac = arr / 100.0
        unit = "TR_PERCENT"
    else:
        frac = arr.copy()
        unit = "TR_FRACTION"
    clipped = np.clip(frac, 1e-6, None)
    return -np.log10(clipped), unit


def arpls_baseline(
    y: np.ndarray,
    lam: float = 1e5,
    ratio: float = 1e-3,
    max_iter: int = 30,
) -> np.ndarray:
    """Asymmetrically reweighted penalized least squares baseline (Baek et al., 2015)."""
    y = np.asarray(y, dtype=float)
    n = y.size
    if n < 5:
        return np.zeros_like(y)

    diags = np.array([1.0, -2.0, 1.0])
    d_mat = sparse.diags(diags, [0, 1, 2], shape=(n - 2, n), format="csc")
    h_mat = lam * (d_mat.T @ d_mat)

    w = np.ones(n, dtype=float)
    z = y.copy()
    for _ in range(max_iter):
        w_mat = sparse.diags(w, 0, shape=(n, n), format="csc")
        z = spsolve(w_mat + h_mat, w * y)
        d = y - z
        dn = d[d < 0]
        if dn.size < 3:
            break
        m = float(np.mean(dn))
        s = float(np.std(dn))
        if s < 1e-12:
            break
        arg = np.clip(2.0 * (d - (2.0 * s - m)) / s, -60.0, 60.0)
        w_new = 1.0 / (1.0 + np.exp(arg))
        if np.linalg.norm(w - w_new) / max(np.linalg.norm(w), 1e-12) < ratio:
            w = w_new
            break
        w = w_new
    return np.asarray(z, dtype=float)


def estimate_noise_sigma(
    wavenumbers: np.ndarray,
    corrected: np.ndarray,
    valid_mask: np.ndarray,
) -> float:
    """Estimate additive noise standard deviation via robust MAD of 2nd differences."""
    def _mad_sigma(arr: np.ndarray) -> float | None:
        if arr.size < 10:
            return None
        d2 = np.diff(arr, n=2)
        mad = float(np.median(np.abs(d2 - np.median(d2))))
        return mad / (0.67448975 * np.sqrt(6.0))

    quiet = valid_mask & (wavenumbers >= 2500.0) & (wavenumbers <= 2700.0)
    sig_quiet = _mad_sigma(corrected[quiet]) if int(np.sum(quiet)) >= 25 else None
    sig_global = _mad_sigma(corrected[valid_mask])

    candidates = [s for s in (sig_quiet, sig_global) if s is not None and np.isfinite(s)]
    if not candidates:
        return 1e-4
    return float(max(min(candidates), 1e-5))


def condition_spectrum(
    wavenumbers: np.ndarray,
    intensity: np.ndarray,
    *,
    is_transmittance: bool = False,
    modality: str = "diamond_atr",
    grid_step_cm1: float | None = 2.0,
    mask_co2: bool = True,
    arpls_lam: float = 1e5,
    metadata: dict[str, Any] | None = None,
) -> Spectrum:
    """Normalize units, sort ascending, apply hardware/CO2 masks, subtract arPLS baseline, and estimate noise."""
    wn = np.asarray(wavenumbers, dtype=float)
    y_raw = np.asarray(intensity, dtype=float)
    if wn.ndim != 1 or y_raw.ndim != 1 or wn.size != y_raw.size:
        raise ValueError("wavenumbers and intensity must be 1D arrays of equal length.")

    finite = np.isfinite(wn) & np.isfinite(y_raw)
    wn = wn[finite]
    y_raw = y_raw[finite]
    if wn.size < 10:
        raise ValueError("Spectrum has fewer than 10 finite data points.")

    order = np.argsort(wn)
    wn = wn[order]
    y_raw = y_raw[order]

    # Deduplicate identical wavenumbers if present.
    wn_unique, idx_unique = np.unique(wn, return_index=True)
    if wn_unique.size != wn.size:
        wn = wn_unique
        y_raw = y_raw[idx_unique]

    if is_transmittance:
        absorbance, source_unit = transmittance_to_absorbance(y_raw)
    else:
        absorbance = y_raw.copy()
        source_unit = "AB"

    if grid_step_cm1 is not None and grid_step_cm1 > 0:
        start = np.ceil(wn[0] / grid_step_cm1) * grid_step_cm1
        stop = np.floor(wn[-1] / grid_step_cm1) * grid_step_cm1
        if stop > start + 5.0 * grid_step_cm1:
            new_wn = np.arange(start, stop + 0.5 * grid_step_cm1, grid_step_cm1)
            absorbance = np.interp(new_wn, wn, absorbance)
            wn = new_wn

    valid_mask = np.ones(wn.size, dtype=bool)
    mask_ranges: dict[str, list[tuple[float, float]]] = {}
    meta = dict(metadata or {})
    meta.setdefault("modality", modality)
    meta["grid_step_cm1"] = float(np.median(np.diff(wn)))

    if mask_co2:
        lo, hi = CO2_MASK_RANGE
        valid_mask &= ~((wn >= lo) & (wn <= hi))
        mask_ranges["co2_narrow"] = [(lo, hi)]

    if modality == "diamond_atr":
        lo, hi = DIAMOND_ATR_MASK_RANGE
        valid_mask &= ~((wn >= lo) & (wn <= hi))
        mask_ranges["diamond_atr_phonon"] = [(lo, hi)]
        meta["attenuated_wing_cm1"] = DIAMOND_WING_RANGE

    # Interpolate across masked intervals before baseline fitting so strong CO2 bands do not distort the baseline.
    y_for_baseline = absorbance.copy()
    if not np.all(valid_mask) and np.sum(valid_mask) >= 5:
        y_for_baseline[~valid_mask] = np.interp(wn[~valid_mask], wn[valid_mask], absorbance[valid_mask])

    baseline = arpls_baseline(y_for_baseline, lam=arpls_lam)
    corrected = absorbance - baseline
    sigma_noise = estimate_noise_sigma(wn, corrected, valid_mask)

    return Spectrum(
        wavenumbers=wn,
        absorbance=absorbance,
        baseline=baseline,
        corrected=corrected,
        valid_mask=valid_mask,
        sigma_noise=sigma_noise,
        modality=modality,
        source_unit=source_unit,
        mask_ranges=mask_ranges,
        metadata=meta,
    )


def load_opus_file(
    path: str | Path,
    *,
    modality: str = "diamond_atr",
    grid_step_cm1: float | None = 2.0,
) -> Spectrum:
    """Load a Bruker OPUS binary file (.0, .1, ...) offline via brukeropus or opusFC."""
    file_path = Path(path)
    if not file_path.exists():
        raise FileNotFoundError(f"OPUS file not found: {file_path}")

    # Primary backend: brukeropus
    try:
        from brukeropus import read_opus  # type: ignore

        opus = read_opus(str(file_path))
        block = None
        is_tr = False
        if hasattr(opus, "ab") and opus.ab is not None:
            block = opus.ab
            is_tr = False
        elif hasattr(opus, "tr") and opus.tr is not None:
            block = opus.tr
            is_tr = True
        else:
            raise ValueError(f"No AB or TR data block found in {file_path}")

        wn = np.asarray(block.x, dtype=float)
        y = np.asarray(block.y, dtype=float)
        meta: dict[str, Any] = {"file": file_path.name, "reader": "brukeropus"}
        for attr in ("res", "zff", "fxv", "lxv", "npt"):
            val = getattr(opus.params, attr, None) if hasattr(opus, "params") else None
            if val is not None:
                meta[attr.upper()] = val
        return condition_spectrum(
            wn,
            y,
            is_transmittance=is_tr,
            modality=modality,
            grid_step_cm1=grid_step_cm1,
            metadata=meta,
        )
    except ImportError:
        pass

    # Fallback backend: opusFC
    try:
        import opusFC  # type: ignore

        dbs = opusFC.listContents(str(file_path))
        ab_keys = [k for k in dbs if k[0] == "AB"]
        tr_keys = [k for k in dbs if k[0] == "TR"]
        if ab_keys:
            data = opusFC.getOpusData(str(file_path), ab_keys[0])
            is_tr = False
        elif tr_keys:
            data = opusFC.getOpusData(str(file_path), tr_keys[0])
            is_tr = True
        else:
            raise ValueError(f"No AB or TR data block found in {file_path}")

        meta = {"file": file_path.name, "reader": "opusFC"}
        params = getattr(data, "parameters", {}) or {}
        for key in ("RES", "ZFF", "FXV", "LXV", "NPT"):
            if key in params:
                meta[key] = params[key]
        return condition_spectrum(
            np.asarray(data.x, dtype=float),
            np.asarray(data.y, dtype=float),
            is_transmittance=is_tr,
            modality=modality,
            grid_step_cm1=grid_step_cm1,
            metadata=meta,
        )
    except ImportError as exc:
        raise RuntimeError(
            "Reading Bruker OPUS (.0) files requires 'brukeropus' or 'opusFC'. "
            "Install with: pip install brukeropus"
        ) from exc
