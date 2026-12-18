"""Physics-Grounded Semi-Synthetic ATR-FTIR Dataset Generator for Destination III Benchmark.

Supports TWO modes:
    1. Real-Base Semi-Synthetic Mode (recommended once real/public spectra are mounted):
       Loads real clean ATR-FTIR spectra (CSV/OPUS-exported arrays) as base matrices and injects
       controlled physical lot-to-lot drift + real/reference contaminant spectra.
    2. Self-Contained Public/Parametric Oscillator Mode (zero private data required):
       Synthesizes physically realistic mid-IR ATR spectra (450–3760 cm^-1, 2 cm^-1 step) using
       Voigt-like Lorentzian-Gaussian mixtures for 5 representative polymer matrices and 5 trace
       contaminants, plus multi-source lot-level drift and 4 adversarial stress suites.

All random generation uses explicit numpy.random.Generator seeds for 100% reproducibility.
NOTE: This module is staged ready-to-run and NOT executed during the methodology/design phase.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import numpy as np

from three_stage_detector import (
    CO2_MASK_RANGE,
    DIAMOND_CORE_MASK_RANGE,
    SpectrumInput,
    shift_spectrum_linear,
)


# ---------------------------------------------------------------------------
# Physically Grounded Band Dictionaries: (center_cm1, amplitude, fwhm_cm1, lorentz_frac, role)
# role: "backbone" | "crystalline" | "amorphous" | "filler_host"
# ---------------------------------------------------------------------------

MATRIX_BAND_TEMPLATES: dict[str, list[tuple[float, float, float, float, str]]] = {
    "PP": [
        (2952.0, 0.78, 22.0, 0.35, "backbone"),
        (2918.0, 0.95, 24.0, 0.35, "backbone"),
        (2870.0, 0.55, 20.0, 0.35, "backbone"),
        (2838.0, 0.62, 18.0, 0.35, "backbone"),
        (1456.0, 0.68, 18.0, 0.40, "backbone"),
        (1376.0, 0.88, 14.0, 0.45, "backbone"),
        (1167.0, 0.32, 14.0, 0.50, "crystalline"),
        (998.0, 0.28, 11.0, 0.55, "crystalline"),   # Isotactic helix band
        (973.0, 0.34, 13.0, 0.45, "amorphous"),     # Reference/mixed band
        (841.0, 0.24, 12.0, 0.55, "crystalline"),
        (808.0, 0.14, 14.0, 0.45, "amorphous"),
    ],
    "ABS": [
        (3060.0, 0.18, 24.0, 0.40, "backbone"),
        (3026.0, 0.26, 20.0, 0.40, "backbone"),
        (2922.0, 0.64, 28.0, 0.35, "backbone"),
        (2850.0, 0.38, 24.0, 0.35, "backbone"),
        (2237.0, 0.22, 12.0, 0.50, "backbone"),     # Acrylonitrile C#N (near diamond wing!)
        (1601.0, 0.28, 14.0, 0.50, "backbone"),
        (1493.0, 0.58, 14.0, 0.50, "backbone"),
        (1452.0, 0.62, 18.0, 0.45, "backbone"),
        (966.0, 0.44, 16.0, 0.50, "amorphous"),     # trans-1,4-butadiene
        (911.0, 0.24, 14.0, 0.50, "amorphous"),     # vinyl-1,2-butadiene
        (758.0, 0.66, 18.0, 0.55, "backbone"),
        (698.0, 0.98, 16.0, 0.55, "backbone"),      # Monosubstituted phenyl
    ],
    "PET": [
        (2968.0, 0.22, 26.0, 0.35, "backbone"),
        (1716.0, 0.96, 22.0, 0.45, "backbone"),     # Conjugated ester C=O (hard for ester/phthalate!)
        (1505.0, 0.18, 14.0, 0.50, "backbone"),
        (1408.0, 0.34, 14.0, 0.50, "backbone"),
        (1340.0, 0.30, 14.0, 0.55, "crystalline"),  # trans-ethylene glycol
        (1244.0, 0.94, 34.0, 0.45, "backbone"),     # C-O terephthalate
        (1096.0, 0.84, 30.0, 0.45, "backbone"),
        (1018.0, 0.52, 16.0, 0.50, "backbone"),
        (972.0, 0.22, 14.0, 0.55, "crystalline"),
        (898.0, 0.16, 16.0, 0.40, "amorphous"),     # gauche-ethylene glycol
        (872.0, 0.36, 14.0, 0.50, "backbone"),
        (724.0, 0.90, 16.0, 0.55, "backbone"),
    ],
    "PA6": [
        (3296.0, 0.62, 68.0, 0.35, "backbone"),     # H-bonded N-H stretch
        (3080.0, 0.18, 36.0, 0.35, "backbone"),
        (2932.0, 0.66, 26.0, 0.35, "backbone"),
        (2860.0, 0.44, 24.0, 0.35, "backbone"),
        (1636.0, 0.96, 24.0, 0.45, "backbone"),     # Amide I (overlaps H2O bend & amide slip!)
        (1538.0, 0.88, 28.0, 0.45, "backbone"),     # Amide II
        (1462.0, 0.40, 18.0, 0.40, "backbone"),
        (1370.0, 0.26, 18.0, 0.40, "backbone"),
        (1262.0, 0.30, 18.0, 0.45, "crystalline"),  # Alpha-form (near PDMS Si-CH3!)
        (1200.0, 0.24, 16.0, 0.50, "crystalline"),
        (974.0, 0.16, 16.0, 0.45, "amorphous"),
        (688.0, 0.48, 52.0, 0.40, "backbone"),
    ],
    "PP_TALC20": [
        # PP base + 20% nominal Talc mineral filler (handled dynamically via filler_spec)
        (2952.0, 0.64, 22.0, 0.35, "backbone"),
        (2918.0, 0.78, 24.0, 0.35, "backbone"),
        (2870.0, 0.44, 20.0, 0.35, "backbone"),
        (2838.0, 0.50, 18.0, 0.35, "backbone"),
        (1456.0, 0.56, 18.0, 0.40, "backbone"),
        (1376.0, 0.72, 14.0, 0.45, "backbone"),
        (1167.0, 0.26, 14.0, 0.50, "crystalline"),
        (998.0, 0.23, 11.0, 0.55, "crystalline"),
        (973.0, 0.28, 13.0, 0.45, "amorphous"),
        (841.0, 0.20, 12.0, 0.55, "crystalline"),
    ],
}

FILLER_TEMPLATES: dict[str, list[tuple[float, float, float, float]]] = {
    "talc": [
        (3676.0, 0.28, 10.0, 0.60),   # Sharp Mg-OH
        (1012.0, 1.00, 42.0, 0.55),   # Strong Si-O stretching (overlaps PDMS Si-O!)
        (668.0, 0.58, 22.0, 0.55),    # Mg-OH libration
        (465.0, 0.42, 26.0, 0.50),
    ],
    "caco3": [
        (1420.0, 1.00, 72.0, 0.50),   # Broad CO3 2- asym stretch
        (875.0, 0.52, 12.0, 0.65),    # Sharp out-of-plane bend
        (712.0, 0.22, 10.0, 0.65),    # Calcite in-plane bend
    ],
}

MOISTURE_BANDS: list[tuple[float, float, float, float]] = [
    (3410.0, 1.00, 260.0, 0.30),      # Broad H-bonded O-H stretch
    (3250.0, 0.45, 190.0, 0.30),
    (1642.0, 0.34, 48.0, 0.45),       # H-O-H bend
]

# 5 Target Trace Contaminants (normalized to unit peak height = 1.0; anchor_peaks for localization check)
CONTAMINANT_TEMPLATES: dict[str, dict[str, Any]] = {
    "silicone_pdms": {
        "bands": [
            (2962.0, 0.22, 18.0, 0.35),
            (1260.0, 0.72, 12.0, 0.60),   # Sharp diagnostic Si-CH3
            (1082.0, 0.92, 34.0, 0.50),   # Si-O-Si doublet
            (1016.0, 1.00, 32.0, 0.50),
            (796.0, 0.85, 22.0, 0.55),    # Si-C rock
        ],
        "anchor_peaks_cm1": [1260.0, 1082.0, 1016.0, 796.0],
        "rel_absorptivity_vs_pe": 3.2,    # Stronger dipole per wt% than aliphatic C-H
    },
    "paraffin_wax": {
        "bands": [
            (2916.0, 1.00, 18.0, 0.35),
            (2848.0, 0.74, 15.0, 0.35),
            (1464.0, 0.42, 14.0, 0.45),
            (730.0, 0.24, 9.0, 0.60),     # Orthorhombic CH2 rocking doublet
            (720.0, 0.30, 9.0, 0.60),
        ],
        "anchor_peaks_cm1": [2916.0, 2848.0, 1464.0, 730.0, 720.0],
        "rel_absorptivity_vs_pe": 1.0,
    },
    "phthalate_dop": {
        "bands": [
            (2958.0, 0.42, 24.0, 0.35),
            (2928.0, 0.46, 22.0, 0.35),
            (1726.0, 1.00, 18.0, 0.50),   # Aromatic ester C=O
            (1580.0, 0.16, 12.0, 0.55),
            (1274.0, 0.88, 22.0, 0.50),   # C-O-C asym
            (1124.0, 0.48, 16.0, 0.50),
            (1072.0, 0.42, 14.0, 0.50),
            (742.0, 0.38, 14.0, 0.55),    # ortho-disubstituted phenyl
        ],
        "anchor_peaks_cm1": [1726.0, 1274.0, 1124.0, 1072.0, 742.0],
        "rel_absorptivity_vs_pe": 2.4,
    },
    "aliphatic_ester": {
        "bands": [
            (2924.0, 0.58, 22.0, 0.35),
            (2854.0, 0.40, 18.0, 0.35),
            (1742.0, 1.00, 17.0, 0.50),   # Saturated ester C=O
            (1168.0, 0.62, 24.0, 0.45),   # C-O ester
            (722.0, 0.16, 14.0, 0.45),
        ],
        "anchor_peaks_cm1": [1742.0, 1168.0],
        "rel_absorptivity_vs_pe": 2.1,
    },
    "mold_release_stearate": {
        "bands": [
            (2918.0, 0.65, 18.0, 0.35),
            (2850.0, 0.48, 15.0, 0.35),
            (1576.0, 1.00, 16.0, 0.55),   # Ca-stearate COO- doublet
            (1540.0, 0.82, 16.0, 0.55),
            (1468.0, 0.38, 14.0, 0.45),
            (722.0, 0.18, 12.0, 0.50),
        ],
        "anchor_peaks_cm1": [1576.0, 1540.0],
        "rel_absorptivity_vs_pe": 2.6,
    },
    "blind_zone_nitrile": {
        # Adversarial T2.4 test: single diagnostic peak inside Diamond core/wing region
        "bands": [
            (2160.0, 1.00, 16.0, 0.55),   # Deep inside Diamond two-phonon blind zone (1900-2235)
        ],
        "anchor_peaks_cm1": [2160.0],
        "rel_absorptivity_vs_pe": 1.5,
    },
}


@dataclass
class LotDriftParams:
    """Controlled physical lot-to-lot drift ranges matching industrial ATR-FTIR production."""

    crystallinity_rel_range: tuple[float, float] = (-0.10, 0.10)   # +/- 10% crystal/amorph ratio
    fwhm_jitter_cm1: float = 1.5                                   # +/- 1.5 cm^-1 local width jitter
    local_band_shift_cm1: float = 1.0                              # +/- 1.0 cm^-1 micro-shift
    moisture_amp_range: tuple[float, float] = (0.0, 0.045)         # 0–1.5% spectral area
    filler_nominal_frac: float = 0.20                              # Used on filled matrices (e.g. PP_TALC20)
    filler_delta_wt_range: tuple[float, float] = (-0.03, 0.03)     # +/- 3% wt filler variation
    atr_scale_range: tuple[float, float] = (0.65, 1.45)            # Contact pressure multiplier
    atr_tilt_range: tuple[float, float] = (-0.08, 0.08)            # 1/nu penetration depth tilt
    baseline_offset_range: tuple[float, float] = (0.005, 0.045)
    baseline_slope_range: tuple[float, float] = (-0.025, 0.025)
    baseline_quad_range: tuple[float, float] = (-0.012, 0.012)
    global_shift_cm1: float = 1.5                                  # +/- 1.5 cm^-1 instrument drift
    noise_sigma_range: tuple[float, float] = (0.0004, 0.0012)      # Realistic benchtop ATR RMS noise


def _pseudo_voigt(wn: np.ndarray, center: float, amp: float, fwhm: float, eta: float) -> np.ndarray:
    """Pseudo-Voigt peak profile (Lorentzian fraction eta, Gaussian fraction 1 - eta)."""
    gamma = max(0.5 * fwhm, 1.0)
    sig = max(fwhm / 2.35482, 0.8)
    d = wn - center
    lor = 1.0 / (1.0 + (d / gamma) ** 2)
    gau = np.exp(-0.5 * (d / sig) ** 2)
    return amp * (eta * lor + (1.0 - eta) * gau)


def render_contaminant_template(wn: np.ndarray, contaminant_name: str) -> np.ndarray:
    """Render unit-peak (max = 1.0) pure contaminant absorbance spectrum on wn grid."""
    spec = CONTAMINANT_TEMPLATES[contaminant_name]
    y = np.zeros_like(wn, dtype=np.float64)
    for center, amp, fwhm, eta in spec["bands"]:
        y += _pseudo_voigt(wn, center, amp, fwhm, eta)
    peak = float(np.max(y))
    return y / max(peak, 1e-9)


def render_clean_lot_spectrum(
    wn: np.ndarray,
    matrix_name: str,
    rng: np.random.Generator,
    drift: LotDriftParams | None = None,
    *,
    modality: str = "diamond_atr",
    lot_id: str = "lot_1",
    sample_name: str = "clean_lot",
    corner_case: bool = False,
    base_real_curve: np.ndarray | None = None,
) -> tuple[SpectrumInput, dict[str, Any]]:
    """Generate one physically drifted OK lot spectrum with full ground-truth metadata.

    If `base_real_curve` is supplied (from a real ATR-FTIR dataset), physical drift
    (moisture, filler, ATR scale/tilt, baseline, shift, noise) is applied onto that real base.
    """
    drift = drift or LotDriftParams()
    step = float(np.median(np.diff(wn)))

    if corner_case:
        cryst_delta = drift.crystallinity_rel_range[1]
        moisture_amp = drift.moisture_amp_range[1] * (1.8 if matrix_name == "PA6" else 1.0)
        filler_delta = drift.filler_delta_wt_range[1]
        atr_b = drift.atr_scale_range[0]
        atr_c = drift.atr_tilt_range[1]
        g_shift = drift.global_shift_cm1
    else:
        cryst_delta = float(rng.uniform(*drift.crystallinity_rel_range))
        m_hi = drift.moisture_amp_range[1] * (1.8 if matrix_name == "PA6" else 1.0)
        moisture_amp = float(rng.uniform(drift.moisture_amp_range[0], m_hi))
        filler_delta = float(rng.uniform(*drift.filler_delta_wt_range))
        atr_b = float(rng.uniform(*drift.atr_scale_range))
        atr_c = float(rng.uniform(*drift.atr_tilt_range))
        g_shift = float(rng.uniform(-drift.global_shift_cm1, drift.global_shift_cm1))

    if base_real_curve is not None:
        y_chem = base_real_curve.astype(np.float64).copy()
        # Mild spectral warping for crystallinity/broadening on real base curves
        if abs(cryst_delta) > 1e-4:
            y_chem = y_chem + 0.04 * cryst_delta * np.gradient(np.gradient(y_chem, wn), wn) * 40.0
            y_chem = np.maximum(y_chem, 0.0)
    else:
        bands = MATRIX_BAND_TEMPLATES[matrix_name]
        y_chem = np.zeros_like(wn, dtype=np.float64)
        for center, amp, fwhm, eta, role in bands:
            amp_j = amp
            fwhm_j = fwhm
            c_j = center
            if role == "crystalline":
                amp_j *= 1.0 + cryst_delta
                fwhm_j = max(5.0, fwhm - 0.5 * drift.fwhm_jitter_cm1 * np.sign(cryst_delta))
                c_j += float(rng.uniform(-drift.local_band_shift_cm1, drift.local_band_shift_cm1))
            elif role == "amorphous":
                amp_j *= 1.0 - 0.8 * cryst_delta
                fwhm_j = max(5.0, fwhm + float(rng.uniform(-drift.fwhm_jitter_cm1, drift.fwhm_jitter_cm1)))
                c_j += float(rng.uniform(-0.5 * drift.local_band_shift_cm1, 0.5 * drift.local_band_shift_cm1))
            else:
                amp_j *= 1.0 + float(rng.normal(0.0, 0.012))
                fwhm_j = max(5.0, fwhm + float(rng.normal(0.0, 0.35)))
            y_chem += _pseudo_voigt(wn, c_j, amp_j, fwhm_j, eta)

        # Dynamic mineral filler (+/- 3% wt around nominal) for filled matrices or mild trace filler
        if matrix_name == "PP_TALC20":
            filler_scale = 0.65 * (drift.filler_nominal_frac + filler_delta) / drift.filler_nominal_frac
            for center, amp, fwhm, eta in FILLER_TEMPLATES["talc"]:
                y_chem += _pseudo_voigt(wn, center, amp * filler_scale, fwhm, eta)
        elif matrix_name == "PP":
            # Mild CaCO3 masterbatch fluctuation (2% +/- 0.5%) in industrial PP grades
            caco3_scale = max(0.0, 0.04 + 0.4 * filler_delta)
            for center, amp, fwhm, eta in FILLER_TEMPLATES["caco3"]:
                y_chem += _pseudo_voigt(wn, center, amp * caco3_scale, fwhm, eta)

    # Adsorbed lot moisture
    for center, amp, fwhm, eta in MOISTURE_BANDS:
        y_chem += _pseudo_voigt(wn, center, amp * moisture_amp, fwhm, eta)

    # Apply physical optical layer: global shift + ATR scale/tilt + low-order baseline + noise
    y_shifted = shift_spectrum_linear(y_chem, g_shift, step)
    tilt_factor = 1.0 + atr_c * (1000.0 / np.maximum(wn, 200.0) - 1.0)
    u = 2.0 * (wn - 0.5 * (wn[0] + wn[-1])) / max(float(wn[-1] - wn[0]), 1.0)
    a0 = float(rng.uniform(*drift.baseline_offset_range))
    a1 = float(rng.uniform(*drift.baseline_slope_range))
    a2 = float(rng.uniform(*drift.baseline_quad_range))
    baseline = a0 + a1 * u + a2 * (u * u)

    noise_sig = float(rng.uniform(*drift.noise_sigma_range))
    noise = rng.normal(0.0, noise_sig, size=wn.size)

    y_obs = atr_b * tilt_factor * y_shifted + baseline + noise

    # Simulate realistic diamond two-phonon noise/dip in blind zone if diamond_atr
    if modality == "diamond_atr":
        d_lo, d_hi = DIAMOND_CORE_MASK_RANGE
        d_mask = (wn >= d_lo) & (wn <= d_hi)
        y_obs[d_mask] += rng.normal(0.0, 6.0 * noise_sig, size=int(np.sum(d_mask)))
    c_lo, c_hi = CO2_MASK_RANGE
    c_mask = (wn >= c_lo) & (wn <= c_hi)
    y_obs[c_mask] += rng.normal(0.0, 4.0 * noise_sig, size=int(np.sum(c_mask)))

    truth = {
        "matrix_name": matrix_name,
        "contaminated": False,
        "contaminant_name": None,
        "concentration_abs_pct": 0.0,
        "concentration_est_wt_pct": 0.0,
        "crystallinity_delta": round(cryst_delta, 4),
        "moisture_amp": round(moisture_amp, 4),
        "filler_delta_wt": round(filler_delta, 4),
        "atr_scale_b": round(atr_b, 4),
        "atr_tilt_c": round(atr_c, 4),
        "global_shift_cm1": round(g_shift, 4),
        "noise_sigma": round(noise_sig, 6),
        "corner_case": corner_case,
    }
    spec = SpectrumInput(
        wavenumbers=wn.copy(),
        absorbance=y_obs,
        modality=modality,
        sample_name=sample_name,
        lot_id=lot_id,
        metadata=truth,
    )
    return spec, truth


def inject_trace_contaminant(
    clean_spec: SpectrumInput,
    contaminant_name: str,
    concentration_abs_pct: float,
    rng: np.random.Generator,
    *,
    sample_name: str | None = None,
) -> tuple[SpectrumInput, dict[str, Any]]:
    """Inject a trace contaminant at specified absorbance-equivalent % onto a drifted clean lot.

    Note: concentration_abs_pct = 1.0 means contaminant max absorbance equals 1.0% of the matrix's
    strongest peak absorbance (scaled by the lot's own ATR contact multiplier b and optical tilt),
    preserving Beer-Lambert additivity under ATR optics. Equivalent wt% is also logged using
    approximate relative absorptivity (must be replaced by gravimetric calibration on real data).
    """
    wn = clean_spec.wavenumbers
    truth = dict(clean_spec.metadata)
    atr_b = float(truth.get("atr_scale_b", 1.0))
    atr_c = float(truth.get("atr_tilt_c", 0.0))
    g_shift = float(truth.get("global_shift_cm1", 0.0))
    step = float(np.median(np.diff(wn)))

    y_cont = render_contaminant_template(wn, contaminant_name)
    # Apply the same instrument calibration shift and ATR optical depth factor as the host lot
    y_cont_sh = shift_spectrum_linear(y_cont, g_shift + float(rng.normal(0.0, 0.2)), step)
    tilt_factor = 1.0 + atr_c * (1000.0 / np.maximum(wn, 200.0) - 1.0)

    # Reference matrix peak scale before ATR scaling (~1.0 for parametric templates)
    valid_rough = (wn >= 450.0) & ~((wn >= 1900.0) & (wn <= 2395.0))
    obs_span = float(np.percentile(clean_spec.absorbance[valid_rough], 99.5) - np.percentile(clean_spec.absorbance[valid_rough], 5.0))
    matrix_peak_ref = max(obs_span / max(atr_b, 0.2), 0.1)

    frac = concentration_abs_pct / 100.0
    delta_y = atr_b * tilt_factor * (frac * matrix_peak_ref) * y_cont_sh
    y_mixed = clean_spec.absorbance + delta_y

    rel_eps = float(CONTAMINANT_TEMPLATES[contaminant_name]["rel_absorptivity_vs_pe"])
    truth.update(
        {
            "contaminated": True,
            "contaminant_name": contaminant_name,
            "concentration_abs_pct": float(concentration_abs_pct),
            "concentration_est_wt_pct": round(float(concentration_abs_pct) / rel_eps, 4),
            "anchor_peaks_cm1": list(CONTAMINANT_TEMPLATES[contaminant_name]["anchor_peaks_cm1"]),
        }
    )
    out = SpectrumInput(
        wavenumbers=wn.copy(),
        absorbance=y_mixed,
        modality=clean_spec.modality,
        sample_name=sample_name or f"{clean_spec.sample_name}+{contaminant_name}_{concentration_abs_pct}pct",
        lot_id=f"{clean_spec.lot_id}_spiked",
        metadata=truth,
    )
    return out, truth


def generate_corrupted_measurement(
    clean_spec: SpectrumInput,
    mode: str,
    rng: np.random.Generator,
) -> SpectrumInput:
    """Create Stage-0 adversarial bad-measurement spectra (low_contact, saturated, low_snr)."""
    y = clean_spec.absorbance.copy()
    if mode == "low_contact":
        y = 0.08 * y + rng.normal(0.0, 0.001, size=y.size)
    elif mode == "saturated":
        y = 5.5 * y
    elif mode == "low_snr":
        y = y + rng.normal(0.0, 0.08, size=y.size)
    else:
        raise ValueError(f"Unknown corruption mode: {mode}")
    meta = dict(clean_spec.metadata)
    meta["corruption_mode"] = mode
    return SpectrumInput(
        wavenumbers=clean_spec.wavenumbers.copy(),
        absorbance=y,
        modality=clean_spec.modality,
        sample_name=f"{clean_spec.sample_name}_corrupt_{mode}",
        lot_id=f"{clean_spec.lot_id}_corrupt",
        metadata=meta,
    )


def load_real_csv_base_spectra(csv_path: str | Path) -> dict[str, list[np.ndarray]]:
    """Optional loader stub for mounting public/real ATR-FTIR CSV libraries (e.g. FTIR-Plastics).

    Expects a CSV where column 0 is polymer family label and remaining numeric headers are
    wavenumbers (or a paired metadata+spectra schema). Customize column mapping when real factory
    OPUS/CSV datasets are supplied.
    """
    path = Path(csv_path)
    if not path.exists():
        raise FileNotFoundError(f"Real base spectrum file not found: {path}")
    raise NotImplementedError(
        "Hook ready for real dataset schema mapping once factory/public base spectra are chosen."
    )
