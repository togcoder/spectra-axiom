"""Spectra-Axiom — North Star Destination III (Reference Implementation, Pure NumPy).

Physics-First 3-Stage Trace Contaminant Detector (0.5–2.0% on Drifting Matrix Lots)
===================================================================================
Architecture:
    Stage 0: Measurement Quality & Optical Blind-Zone Gate (SNR, saturation, ATR contact, masks)
    Stage 1: Weighted Shift-Aware IRLS-EMSC (bounded polynomial + 1/nu ATR tilt + nonlinear shift)
    Stage 2: Bounded Ridge-EPO / Shrinkage Subspace (spatial median, PCV rank selection,
             box-clipped ridge projection, out-of-fold Empirical Bayes local variance sigma_loc,
             signal retention map rho(nu), and local LOD map)
    Stage 3: Bipolar-Aware Multi-Scale Matched-Filter GLRT (unipolar Beer-Lambert peak scanner
             with signed-residual Bipolar Derivative Veto against crystallinity/shift artifacts)
    Calibration: Training-Pool Contamination Gate + True Nested/Group-LOO + 2-Channel FWER
             (alpha_1 = 0.005 DD-SIMCA F-adjusted global f; alpha_2 = 0.015 Studentized-Gumbel
             local Z_max; total Bonferroni bound <= 0.020) + 3 Sample-Size Regimes & Abstention.

Constraints:
    - 100% offline, pure NumPy + Python stdlib (no SciPy, no PyTorch, no GPU).
    - Designed for < 50 ms median inference per spectrum on an office CPU and clean C11/WASM port.
    - Preserves Popperian self-falsification and explicit abstention when evidence is insufficient.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
import json
import math
import time
from typing import Any, Sequence

import numpy as np


# ---------------------------------------------------------------------------
# Optical Modality & Blind-Zone Definitions (aligned with opus_io.py ADR-0001)
# ---------------------------------------------------------------------------

CO2_MASK_RANGE: tuple[float, float] = (2295.0, 2395.0)
DIAMOND_CORE_MASK_RANGE: tuple[float, float] = (1900.0, 2235.0)
DIAMOND_WING_RANGE: tuple[float, float] = (2235.0, 2295.0)

MODALITY_SPECS: dict[str, dict[str, Any]] = {
    "diamond_atr": {"is_atr": True, "has_diamond_blind": True, "far_ir_cutoff": 450.0},
    "ge_atr": {"is_atr": True, "has_diamond_blind": False, "far_ir_cutoff": 600.0},
    "znse_atr": {"is_atr": True, "has_diamond_blind": False, "far_ir_cutoff": 650.0},
    "micro_mct": {"is_atr": False, "has_diamond_blind": False, "far_ir_cutoff": 650.0},
    "transmission": {"is_atr": False, "has_diamond_blind": False, "far_ir_cutoff": 450.0},
    "drifts": {"is_atr": False, "has_diamond_blind": False, "far_ir_cutoff": 500.0},
}

# Lightweight spectroscopic functional-group clue windows for localized trace peaks
TRACE_CLUE_BANDS: list[tuple[str, str, list[tuple[float, float]]]] = [
    ("silicone_pdms", "Silicone / PDMS (Si-CH3 / Si-O-Si)", [(1250.0, 1272.0), (1000.0, 1110.0), (780.0, 820.0)]),
    ("phthalate_ester", "Phthalate / Aromatic Ester (C=O / C-O / ring)", [(1715.0, 1738.0), (1260.0, 1295.0), (1110.0, 1140.0), (1060.0, 1085.0), (732.0, 755.0)]),
    ("aliphatic_ester", "Aliphatic Ester / Oil / Plasticizer (C=O / C-O)", [(1730.0, 1756.0), (1150.0, 1195.0)]),
    ("paraffin_wax", "Paraffin / PE Wax ((CH2)n rock & stretch)", [(2908.0, 2935.0), (2842.0, 2862.0), (1455.0, 1478.0), (715.0, 736.0)]),
    ("metal_stearate", "Metal Stearate Mold Release (COO- asym/sym)", [(1565.0, 1590.0), (1530.0, 1555.0), (1455.0, 1478.0)]),
    ("amide_slip", "Amide / Erucamide Slip Agent (Amide I/II, N-H)", [(1628.0, 1665.0), (1535.0, 1570.0), (3280.0, 3400.0)]),
    ("oxidation_carbonyl", "Thermal/UV Oxidation Carbonyl", [(1695.0, 1730.0)]),
    ("moisture_oh", "Adsorbed Moisture / Hydroxyl (-OH)", [(3200.0, 3580.0), (1625.0, 1655.0)]),
    ("carbonate_filler", "Carbonate Mineral / CaCO3", [(1390.0, 1480.0), (866.0, 886.0), (705.0, 720.0)]),
    ("silicate_talc", "Silicate / Talc / Silica Dust (Si-O)", [(980.0, 1120.0), (655.0, 680.0)]),
    ("nitrile_isocyanate", "Nitrile (-CN) / Unreacted Isocyanate (-NCO)", [(2220.0, 2290.0)]),
]


# ---------------------------------------------------------------------------
# Pure-Python/NumPy Exact Statistical Special Functions (Zero SciPy Dependency)
# ---------------------------------------------------------------------------

def _gammainc_lower(a: float, x: float, eps: float = 1e-12, max_iter: int = 300) -> float:
    """Regularized lower incomplete gamma P(a, x) via series expansion (x < a + 1)."""
    if x <= 0.0:
        return 0.0
    gln = math.lgamma(a)
    ap = a
    term = 1.0 / a
    total = term
    for _ in range(max_iter):
        ap += 1.0
        term *= x / ap
        total += term
        if abs(term) < abs(total) * eps:
            break
    val = total * math.exp(-x + a * math.log(x) - gln)
    return min(max(val, 0.0), 1.0)


def _gammainc_upper_cf(a: float, x: float, eps: float = 1e-12, max_iter: int = 300) -> float:
    """Regularized upper incomplete gamma Q(a, x) via modified Lentz continued fraction."""
    gln = math.lgamma(a)
    fpmin = 1e-300
    b = x + 1.0 - a
    c = 1.0 / fpmin
    d = 1.0 / max(b, fpmin)
    h = d
    for i in range(1, max_iter + 1):
        an = -i * (i - a)
        b += 2.0
        d = an * d + b
        if abs(d) < fpmin:
            d = fpmin
        c = b + an / c
        if abs(c) < fpmin:
            c = fpmin
        d = 1.0 / d
        delta = d * c
        h *= delta
        if abs(delta - 1.0) < eps:
            break
    val = math.exp(-x + a * math.log(x) - gln) * h
    return min(max(val, 0.0), 1.0)


def chi2_sf(x: float, df: float) -> float:
    """Upper-tail survival probability P(Chi2_df > x)."""
    if x <= 0.0:
        return 1.0
    a = 0.5 * max(df, 1e-6)
    z = 0.5 * x
    if z < a + 1.0:
        return max(0.0, 1.0 - _gammainc_lower(a, z))
    return _gammainc_upper_cf(a, z)


def chi2_ppf(p: float, df: float) -> float:
    """Exact inverse CDF (quantile) of Chi-squared(df) via monotone bisection."""
    p = min(max(float(p), 1e-12), 1.0 - 1e-12)
    df = max(float(df), 1e-3)
    target_sf = 1.0 - p
    lo = 0.0
    hi = max(df + 10.0 * math.sqrt(2.0 * df), 20.0)
    while chi2_sf(hi, df) > target_sf:
        hi *= 2.0
        if hi > 1e9:
            break
    for _ in range(70):
        mid = 0.5 * (lo + hi)
        if chi2_sf(mid, df) > target_sf:
            lo = mid
        else:
            hi = mid
    return 0.5 * (lo + hi)


def _betacf(a: float, b: float, x: float, eps: float = 1e-12, max_iter: int = 300) -> float:
    """Continued fraction for regularized incomplete beta I_x(a, b)."""
    fpmin = 1e-300
    qab = a + b
    qap = a + 1.0
    qam = a - 1.0
    c = 1.0
    d = 1.0 - qab * x / qap
    if abs(d) < fpmin:
        d = fpmin
    d = 1.0 / d
    h = d
    for m in range(1, max_iter + 1):
        m2 = 2 * m
        aa = m * (b - m) * x / ((qam + m2) * (a + m2))
        d = 1.0 + aa * d
        if abs(d) < fpmin:
            d = fpmin
        c = 1.0 + aa / c
        if abs(c) < fpmin:
            c = fpmin
        d = 1.0 / d
        h *= d * c
        aa = -(a + m) * (qab + m) * x / ((a + m2) * (qap + m2))
        d = 1.0 + aa * d
        if abs(d) < fpmin:
            d = fpmin
        c = 1.0 + aa / c
        if abs(c) < fpmin:
            c = fpmin
        d = 1.0 / d
        delta = d * c
        h *= delta
        if abs(delta - 1.0) < eps:
            break
    return h


def betainc(a: float, b: float, x: float) -> float:
    """Regularized incomplete beta function I_x(a, b)."""
    if x <= 0.0:
        return 0.0
    if x >= 1.0:
        return 1.0
    bt = math.exp(
        math.lgamma(a + b) - math.lgamma(a) - math.lgamma(b)
        + a * math.log(x) + b * math.log(1.0 - x)
    )
    if x < (a + 1.0) / (a + b + 2.0):
        return min(max(bt * _betacf(a, b, x) / a, 0.0), 1.0)
    return min(max(1.0 - bt * _betacf(b, a, 1.0 - x) / b, 0.0), 1.0)


def f_sf(x: float, d1: float, d2: float) -> float:
    """Upper-tail survival probability P(F_{d1, d2} > x)."""
    if x <= 0.0:
        return 1.0
    d1 = max(float(d1), 1e-3)
    d2 = max(float(d2), 1e-3)
    z = d2 / (d2 + d1 * x)
    return betainc(0.5 * d2, 0.5 * d1, z)


def f_ppf(p: float, d1: float, d2: float) -> float:
    """Exact quantile of F(d1, d2) via monotone bisection."""
    p = min(max(float(p), 1e-12), 1.0 - 1e-12)
    target_sf = 1.0 - p
    lo = 0.0
    hi = 4.0
    while f_sf(hi, d1, d2) > target_sf:
        hi *= 2.0
        if hi > 1e9:
            break
    for _ in range(70):
        mid = 0.5 * (lo + hi)
        if f_sf(mid, d1, d2) > target_sf:
            lo = mid
        else:
            hi = mid
    return 0.5 * (lo + hi)


def student_t_sf(t_val: float, df: float) -> float:
    """Upper-tail survival probability P(T_df > t_val) for t_val >= 0."""
    if t_val <= 0.0:
        return 0.5
    df = max(float(df), 1.0)
    x = df / (df + t_val * t_val)
    return 0.5 * betainc(0.5 * df, 0.5, x)


def student_t_ppf_upper(alpha_tail: float, df: float) -> float:
    """Solve P(T_df > z) = alpha_tail for z > 0 (one-sided upper quantile)."""
    alpha_tail = min(max(float(alpha_tail), 1e-12), 0.499999)
    lo = 0.0
    hi = 4.0
    while student_t_sf(hi, df) > alpha_tail:
        hi *= 2.0
        if hi > 1e6:
            break
    for _ in range(70):
        mid = 0.5 * (lo + hi)
        if student_t_sf(mid, df) > alpha_tail:
            lo = mid
        else:
            hi = mid
    return 0.5 * (lo + hi)


# ---------------------------------------------------------------------------
# Data Structures & Configuration
# ---------------------------------------------------------------------------

@dataclass
class DetectorConfig:
    """Physically and statistically justified default parameters for Destination III."""

    # Common grid
    grid_min_cm1: float = 450.0
    grid_max_cm1: float = 3760.0
    grid_step_cm1: float = 2.0

    # Stage 0: Measurement quality gates
    min_raw_snr: float = 25.0
    max_saturation_abs: float = 3.2
    max_saturation_frac: float = 0.02
    min_valid_fraction: float = 0.65
    min_atr_scale_b: float = 0.30
    max_atr_scale_b: float = 3.00

    # Stage 1: Weighted Shift-Aware IRLS-EMSC
    emsc_poly_degree_full: int = 2         # Solheim et al. (2022): <= 2 on 4000-500 cm^-1
    emsc_poly_degree_fingerprint: int = 1  # Solheim et al. (2022): <= 1 on 1800-500 cm^-1
    emsc_fingerprint_span_cm1: float = 1500.0
    emsc_max_shift_cm1: float = 2.0
    emsc_coarse_shift_step: float = 1.0
    emsc_fine_shift_step: float = 0.2
    emsc_max_atr_tilt_ratio: float = 0.15  # |c| / b <= 0.15
    emsc_irls_iters: int = 3
    emsc_huber_c: float = 2.5
    emsc_inactive_upweight: float = 1.5    # Mild up-weighting of absorption-inactive regions
    emsc_wing_downweight: float = 0.25     # Diamond attenuated wing 2235-2295 cm^-1

    # Stage 2: Bounded Ridge-EPO / Shrinkage Subspace
    min_ok_lots: int = 5
    provisional_max_lots: int = 11         # 5..11 -> PROVISIONAL_LOW_N; >=12 -> CALIBRATED
    max_components_hard: int = 3           # Kucheryavskiy (2024), Qiu (2023): <= 3 for small n
    ridge_eig_ratio: float = 0.08          # lambda_0 = ridge_eig_ratio * mean(eigvals)
    score_box_sigma_mult: float = 3.2      # Soft box clip |t_j| <= tau_j
    eb_prior_df: float = 4.0               # Empirical Bayes prior pseudo-DoF toward noise floor
    sigma_smooth_kernel: tuple[float, ...] = (0.15, 0.20, 0.30, 0.20, 0.15)
    retention_probe_fwhm_cm1: float = 16.0
    retention_mask_threshold: float = 0.35 # rho(nu) < 0.35 -> LOT_VARIANCE_MASKED
    lod_mask_threshold_pct: float = 2.0    # Local LOD > 2.0% -> cannot rule out <=2% trace

    # Stage 3: Bipolar-Aware Multi-Scale Matched-Filter GLRT
    glrt_fwhms_cm1: tuple[float, ...] = (10.0, 20.0, 38.0)
    glrt_min_peak_sep_cm1: float = 28.0
    bipolar_veto_ratio: float = 0.55       # |min_adj_r| / peak_r > 0.55
    bipolar_slope_quantile: float = 0.70   # Matrix |dmu/dnu| must be on steep shoulder (>= Q70)
    bipolar_window_mult: float = 1.5       # Search negative trough within +/- 1.5 * FWHM

    # Calibration & FWER Control (alpha_1 + alpha_2 = 0.020)
    alpha_global_ddsimca: float = 0.005    # 25% of FWER budget for global DD-SIMCA f
    alpha_local_glrt: float = 0.015        # 75% of FWER budget for localized GLRT Z_max
    training_outlier_gamma: float = 0.01   # DD-SIMCA outlier gate on training OK pool
    warning_fraction: float = 0.85         # 0.85..1.00 of threshold -> WARNING / INCONCLUSIVE
    rice_corr_factor: float = 1.8          # Effective independent windows M_eff = sum L / (c0 * FWHM)


@dataclass
class SpectrumInput:
    """Minimal pure-NumPy spectrum container (compatible with spectra_axiom.opus_io.Spectrum)."""

    wavenumbers: np.ndarray
    absorbance: np.ndarray
    modality: str = "diamond_atr"
    sample_name: str = "unknown"
    lot_id: str | None = None
    valid_mask: np.ndarray | None = None
    sigma_noise: float | None = None
    metadata: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def from_spectra_axiom(cls, spec: Any, lot_id: str | None = None) -> "SpectrumInput":
        """Adapter from spectra_axiom.opus_io.Spectrum without importing spectra_axiom."""
        meta = dict(getattr(spec, "metadata", {}) or {})
        name = str(meta.get("sample_name") or meta.get("file") or meta.get("filename") or "spectrum")
        # Prefer raw/absorbance before aggressive baseline warping so Stage 1 EMSC models physics cleanly
        y = np.asarray(getattr(spec, "absorbance", getattr(spec, "corrected")), dtype=np.float64)
        w = np.asarray(spec.wavenumbers, dtype=np.float64)
        vm = getattr(spec, "valid_mask", None)
        sn = getattr(spec, "sigma_noise", None)
        return cls(
            wavenumbers=w,
            absorbance=y,
            modality=str(getattr(spec, "modality", "diamond_atr")),
            sample_name=name,
            lot_id=lot_id or str(meta.get("lot_id") or name),
            valid_mask=np.asarray(vm, dtype=bool) if vm is not None else None,
            sigma_noise=float(sn) if sn is not None and np.isfinite(sn) and sn > 0 else None,
            metadata=meta,
        )


@dataclass
class QualityReport:
    passed: bool
    raw_snr: float
    sigma_noise_est: float
    saturation_fraction: float
    valid_fraction: float
    diagnostic_codes: list[str] = field(default_factory=list)


@dataclass
class EMSCResult:
    corrected: np.ndarray
    scale_b: float
    tilt_c: float
    shift_cm1: float
    poly_coeffs: np.ndarray
    emsc_weights: np.ndarray


@dataclass
class TracePeakFinding:
    wavenumber_cm1: float
    residual_height: float
    glrt_z: float
    matched_fwhm_cm1: float
    bipolar_ratio: float
    vetoed_as_bipolar: bool
    signal_retention_rho: float
    est_area_pct: float
    chemical_clue_id: str
    chemical_clue_label: str


@dataclass
class GoldenLotEnvelopeV3:
    """Calibrated 3-Stage Golden-Lot envelope (pure-NumPy, JSON-serializable for LocalLabPack)."""

    envelope_id: str
    material_name: str
    modality: str
    regime: str  # "ABSTAIN_INSUFFICIENT_LOTS" | "ABSTAIN_POISONED_ENVELOPE" | "PROVISIONAL_LOW_N" | "CALIBRATED_TARGET_FPR_2PCT"
    n_spectra: int
    n_unique_lots: int
    created_at_utc: str
    config: DetectorConfig

    wn_grid: np.ndarray
    valid_mask: np.ndarray
    wing_mask: np.ndarray
    blind_zones_cm1: list[tuple[float, float]]

    # Stage 1 & 2 model parameters
    mu_raw_ref: np.ndarray
    mu_emsc: np.ndarray
    P_sub: np.ndarray          # shape (k, p)
    eigvals: np.ndarray        # shape (k,)
    ridge_shrink: np.ndarray   # shape (k,)
    ridge_lambda0: float
    score_box_tau: np.ndarray  # shape (k,)
    sigma_loc: np.ndarray      # shape (p,)
    sigma_instr_med: float
    nu_loc_eff: float
    signal_retention_rho: np.ndarray  # shape (p,)
    local_lod_pct: np.ndarray         # shape (p,)
    masked_windows_cm1: list[tuple[float, float, float]]  # (lo, hi, max_lod_pct)

    # Calibration thresholds (2-channel FWER <= 0.02)
    q0: float
    h0: float
    nq: float
    nh: float
    f_limit: float
    f_crit_scale: float
    glrt_limit: float
    glrt_theory_limit: float
    glrt_oof_scale: float
    m_eff_windows: float

    # Provenance & diagnostics
    flagged_training_outliers: list[dict[str, Any]] = field(default_factory=list)
    oof_f_values: list[float] = field(default_factory=list)
    oof_z_values: list[float] = field(default_factory=list)
    lot_ids: list[str] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": "destination3_v3.0",
            "envelope_id": self.envelope_id,
            "material_name": self.material_name,
            "modality": self.modality,
            "regime": self.regime,
            "n_spectra": self.n_spectra,
            "n_unique_lots": self.n_unique_lots,
            "created_at_utc": self.created_at_utc,
            "wn_grid": np.round(self.wn_grid, 3).tolist(),
            "valid_mask": [bool(v) for v in self.valid_mask],
            "wing_mask": [bool(v) for v in self.wing_mask],
            "blind_zones_cm1": [[float(a), float(b)] for a, b in self.blind_zones_cm1],
            "mu_raw_ref": np.round(self.mu_raw_ref, 7).tolist(),
            "mu_emsc": np.round(self.mu_emsc, 7).tolist(),
            "P_sub": np.round(self.P_sub, 7).tolist(),
            "eigvals": [float(v) for v in self.eigvals],
            "ridge_shrink": [float(v) for v in self.ridge_shrink],
            "ridge_lambda0": float(self.ridge_lambda0),
            "score_box_tau": [float(v) for v in self.score_box_tau],
            "sigma_loc": np.round(self.sigma_loc, 7).tolist(),
            "sigma_instr_med": float(self.sigma_instr_med),
            "nu_loc_eff": float(self.nu_loc_eff),
            "signal_retention_rho": np.round(self.signal_retention_rho, 4).tolist(),
            "local_lod_pct": np.round(self.local_lod_pct, 3).tolist(),
            "masked_windows_cm1": [[float(a), float(b), float(c)] for a, b, c in self.masked_windows_cm1],
            "q0": float(self.q0),
            "h0": float(self.h0),
            "nq": float(self.nq),
            "nh": float(self.nh),
            "f_limit": float(self.f_limit),
            "f_crit_scale": float(self.f_crit_scale),
            "glrt_limit": float(self.glrt_limit),
            "glrt_theory_limit": float(self.glrt_theory_limit),
            "glrt_oof_scale": float(self.glrt_oof_scale),
            "m_eff_windows": float(self.m_eff_windows),
            "flagged_training_outliers": list(self.flagged_training_outliers),
            "oof_f_values": [round(float(v), 4) for v in self.oof_f_values],
            "oof_z_values": [round(float(v), 4) for v in self.oof_z_values],
            "lot_ids": list(self.lot_ids),
            "notes": list(self.notes),
        }

    def to_json(self) -> str:
        return json.dumps(self.to_dict(), ensure_ascii=False)


@dataclass
class EvaluationDecisionV3:
    """Output verdict and full audit trail for one incoming lot spectrum."""

    sample_name: str
    envelope_id: str
    material_name: str
    regime: str
    verdict: str
    # Verdicts:
    #   "PASS" | "PASS_WITH_MASKED_ZONES" | "WARNING" |
    #   "INCONCLUSIVE_REVIEW_REQUIRED" | "FAIL_OUT_OF_SPEC" |
    #   "ABSTAIN_INSUFFICIENT_LOTS" | "ABSTAIN_BAD_MEASUREMENT" | "ABSTAIN_POISONED_ENVELOPE"

    ddsimca_f: float
    f_limit: float
    q_spe: float
    h_t2: float
    max_glrt_z: float
    glrt_limit: float
    emsc_scale_b: float
    emsc_tilt_c: float
    emsc_shift_cm1: float
    raw_snr: float
    estimated_contaminant_pct: float
    runtime_ms: float

    peaks: list[TracePeakFinding] = field(default_factory=list)
    vetoed_bipolar_peaks: list[TracePeakFinding] = field(default_factory=list)
    masked_windows_cm1: list[tuple[float, float, float]] = field(default_factory=list)
    diagnostic_codes: list[str] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)


# ---------------------------------------------------------------------------
# Low-Level Pure-NumPy Helpers
# ---------------------------------------------------------------------------

def build_optical_masks(
    wn: np.ndarray,
    modality: str,
    user_valid_mask: np.ndarray | None = None,
) -> tuple[np.ndarray, np.ndarray, list[tuple[float, float]]]:
    """Construct valid optical mask, diamond wing mask, and explicit blind-zone intervals."""
    spec = MODALITY_SPECS.get(modality, MODALITY_SPECS["diamond_atr"])
    valid = np.ones(wn.size, dtype=bool)
    blind_zones: list[tuple[float, float]] = []

    cutoff = float(spec["far_ir_cutoff"])
    if np.min(wn) < cutoff:
        valid &= wn >= cutoff
        blind_zones.append((float(np.min(wn)), cutoff))

    co2_lo, co2_hi = CO2_MASK_RANGE
    valid &= ~((wn >= co2_lo) & (wn <= co2_hi))
    blind_zones.append((co2_lo, co2_hi))

    wing = np.zeros(wn.size, dtype=bool)
    if spec["has_diamond_blind"]:
        d_lo, d_hi = DIAMOND_CORE_MASK_RANGE
        valid &= ~((wn >= d_lo) & (wn <= d_hi))
        blind_zones.append((d_lo, d_hi))
        w_lo, w_hi = DIAMOND_WING_RANGE
        wing = (wn >= w_lo) & (wn <= w_hi) & valid

    if user_valid_mask is not None and user_valid_mask.size == wn.size:
        valid &= user_valid_mask.astype(bool)
    return valid, wing, blind_zones


def resample_to_grid(
    spec: SpectrumInput,
    wn_grid: np.ndarray,
) -> tuple[np.ndarray, np.ndarray]:
    """Interpolate raw spectrum & optional valid mask onto common ascending wavenumber grid."""
    w = np.asarray(spec.wavenumbers, dtype=np.float64)
    y = np.asarray(spec.absorbance, dtype=np.float64)
    vm = spec.valid_mask
    if w[0] > w[-1]:
        w = w[::-1]
        y = y[::-1]
        if vm is not None:
            vm = vm[::-1]
    y_g = np.interp(wn_grid, w, y)
    if vm is not None:
        vm_g = np.interp(wn_grid, w, vm.astype(np.float64)) >= 0.99
    else:
        vm_g = np.ones(wn_grid.size, dtype=bool)
    # Exclude out-of-range extrapolations
    vm_g &= (wn_grid >= w[0] - 1e-6) & (wn_grid <= w[-1] + 1e-6)
    return y_g, vm_g


def estimate_noise_sigma_mad(y: np.ndarray, valid_mask: np.ndarray) -> float:
    """Robust high-frequency additive noise sigma via MAD of 2nd finite differences.

    For white noise e_i ~ N(0, sigma^2), Var(e_{i+1} - 2 e_i + e_{i-1}) = 6 * sigma^2.
    """
    # Compute 2nd differences strictly inside contiguous valid segments to avoid mask-edge jumps
    v = valid_mask
    d2_vals: list[np.ndarray] = []
    idx = np.where(v)[0]
    if idx.size < 12:
        return 1e-3
    # Split into contiguous valid runs
    breaks = np.where(np.diff(idx) > 1)[0] + 1
    for run in np.split(idx, breaks):
        if run.size >= 8:
            d2 = np.diff(y[run], n=2)
            d2_vals.append(d2)
    if not d2_vals:
        return 1e-3
    all_d2 = np.concatenate(d2_vals)
    # Use lower 60% of |d2| to avoid sharp genuine peaks inflating noise sigma
    abs_d2 = np.abs(all_d2 - np.median(all_d2))
    quiet = abs_d2[abs_d2 <= np.percentile(abs_d2, 75.0)]
    mad = float(np.median(quiet)) if quiet.size >= 8 else float(np.median(abs_d2))
    sigma = (mad * 1.4826) / math.sqrt(6.0)
    return max(sigma, 1e-6)


def spatial_median(X: np.ndarray, max_iter: int = 40, tol: float = 1e-7) -> np.ndarray:
    """Weiszfeld geometric (L1 spatial) median across rows of X (pure NumPy)."""
    if X.shape[0] == 1:
        return X[0].copy()
    if X.shape[0] == 2:
        return 0.5 * (X[0] + X[1])
    mu = np.median(X, axis=0)
    for _ in range(max_iter):
        diff = X - mu[None, :]
        dist = np.linalg.norm(diff, axis=1)
        if np.any(dist < 1e-12):
            return mu
        inv_d = 1.0 / np.maximum(dist, 1e-12)
        mu_new = np.sum(X * inv_d[:, None], axis=0) / np.sum(inv_d)
        if float(np.linalg.norm(mu_new - mu)) <= tol * max(float(np.linalg.norm(mu)), 1e-9):
            return mu_new
        mu = mu_new
    return mu


def shift_spectrum_linear(y: np.ndarray, shift_cm1: float, step_cm1: float) -> np.ndarray:
    """Sub-grid wavenumber shift y(nu + shift_cm1) via linear interpolation."""
    if abs(shift_cm1) < 1e-9:
        return y.copy()
    n = y.size
    idx = np.arange(n, dtype=np.float64)
    # y_shifted[i] = y(wn[i] + shift_cm1) -> sample at idx + shift_cm1 / step_cm1
    return np.interp(idx + (shift_cm1 / step_cm1), idx, y)


def _find_local_peaks_1d(
    y: np.ndarray,
    valid_mask: np.ndarray,
    height: float,
    min_distance_pts: int,
) -> np.ndarray:
    """Pure-NumPy local peak finder with minimum height and greedy non-maximum suppression."""
    n = y.size
    if n < 3:
        return np.zeros(0, dtype=np.int64)
    is_pk = np.zeros(n, dtype=bool)
    is_pk[1:-1] = (
        valid_mask[1:-1]
        & (y[1:-1] >= height)
        & (y[1:-1] >= y[:-2])
        & (y[1:-1] > y[2:])
    )
    cand = np.where(is_pk)[0]
    if cand.size == 0:
        return cand
    order = cand[np.argsort(y[cand])[::-1]]
    kept: list[int] = []
    for idx in order:
        if all(abs(int(idx) - k) >= min_distance_pts for k in kept):
            kept.append(int(idx))
    kept.sort(key=lambda k: float(y[k]), reverse=True)
    return np.asarray(kept, dtype=np.int64)


def _clue_for_peak(wn_cm1: float, all_peak_wns: list[float]) -> tuple[str, str]:
    best_id = "unassigned_trace_band"
    best_lbl = f"Unknown Trace Band (~{wn_cm1:.0f} cm^-1)"
    best_hits = 0
    for cid, label, windows in TRACE_CLUE_BANDS:
        if any(lo <= wn_cm1 <= hi for lo, hi in windows):
            hits = sum(1 for lo, hi in windows if any(lo <= p <= hi for p in all_peak_wns))
            if hits > best_hits:
                best_hits = hits
                best_id = cid
                best_lbl = label
    return best_id, best_lbl


# ---------------------------------------------------------------------------
# Stage 0: Measurement Quality Gate
# ---------------------------------------------------------------------------

def check_measurement_quality(
    y: np.ndarray,
    valid_mask: np.ndarray,
    cfg: DetectorConfig,
    provided_sigma: float | None = None,
) -> QualityReport:
    """Reject corrupted, saturated, empty, or low-SNR spectra before inference."""
    codes: list[str] = []
    if not np.all(np.isfinite(y[valid_mask])):
        codes.append("QC_NONFINITE_VALUES")
        return QualityReport(False, 0.0, 1.0, 1.0, 0.0, codes)

    valid_frac = float(np.mean(valid_mask))
    if valid_frac < cfg.min_valid_fraction:
        codes.append("QC_INSUFFICIENT_VALID_CHANNELS")

    yv = y[valid_mask]
    if yv.size < 32:
        codes.append("QC_TOO_FEW_VALID_POINTS")
        return QualityReport(False, 0.0, 1.0, 0.0, valid_frac, codes)

    sat_frac = float(np.mean(yv > cfg.max_saturation_abs))
    if sat_frac > cfg.max_saturation_frac:
        codes.append("QC_ABSORBANCE_SATURATION")

    sigma_est = float(provided_sigma) if provided_sigma is not None else estimate_noise_sigma_mad(y, valid_mask)
    peak_span = float(np.percentile(yv, 99.5) - np.percentile(yv, 5.0))
    snr = peak_span / max(sigma_est, 1e-7)
    if peak_span < 1e-3:
        codes.append("QC_EMPTY_OR_NO_CONTACT")
    elif snr < cfg.min_raw_snr:
        codes.append("QC_LOW_RAW_SNR")

    return QualityReport(
        passed=(len(codes) == 0),
        raw_snr=snr,
        sigma_noise_est=sigma_est,
        saturation_fraction=sat_frac,
        valid_fraction=valid_frac,
        diagnostic_codes=codes,
    )


# ---------------------------------------------------------------------------
# Stage 1: Weighted Shift-Aware IRLS-EMSC
# ---------------------------------------------------------------------------

def _emsc_design_matrix(
    wn: np.ndarray,
    mu_shifted: np.ndarray,
    poly_degree: int,
    include_atr_tilt: bool,
) -> np.ndarray:
    """Build EMSC basis columns: [mu_shifted, (nu_ref/nu - 1)*mu_shifted, 1, u, u^2]."""
    u = 2.0 * (wn - 0.5 * (wn[0] + wn[-1])) / max(float(wn[-1] - wn[0]), 1.0)
    cols: list[np.ndarray] = [mu_shifted]
    if include_atr_tilt:
        nu_ref = 1000.0
        atr_tilt = (nu_ref / np.maximum(wn, 200.0) - 1.0) * mu_shifted
        cols.append(atr_tilt)
    cols.append(np.ones_like(wn))
    if poly_degree >= 1:
        cols.append(u)
    if poly_degree >= 2:
        cols.append(u * u)
    return np.column_stack(cols)


def fit_weighted_emsc(
    y: np.ndarray,
    mu_ref: np.ndarray,
    wn: np.ndarray,
    valid_mask: np.ndarray,
    wing_mask: np.ndarray,
    modality: str,
    cfg: DetectorConfig,
) -> EMSCResult:
    """Fit bounded shift-aware IRLS-EMSC separating optical physics from chemistry.

    Model:
        y(nu) = b * mu(nu + delta) + c * (1000/nu - 1) * mu(nu + delta)
                + a_0 + a_1 * u + [a_2 * u^2] + e(nu)
    Subject to:
        - Solheim et al. (2022) polynomial cap (<=2 full MIR, <=1 fingerprint only)
        - |delta| <= emsc_max_shift_cm1 (exact sub-grid interpolation)
        - |c| / b <= emsc_max_atr_tilt_ratio (physical Harrick penetration bound)
        - Huber IRLS reweighting so a 0.5-2% localized contaminant never biases b or baseline.
    """
    spec = MODALITY_SPECS.get(modality, MODALITY_SPECS["diamond_atr"])
    include_tilt = bool(spec["is_atr"])
    span = float(wn[valid_mask][-1] - wn[valid_mask][0]) if np.any(valid_mask) else 3000.0
    poly_deg = cfg.emsc_poly_degree_fingerprint if span <= cfg.emsc_fingerprint_span_cm1 else cfg.emsc_poly_degree_full
    step = float(np.median(np.diff(wn)))

    # Base physical weights: 0 on blind zones, down-weight diamond wing, up-weight inactive regions
    base_w = np.where(valid_mask, 1.0, 0.0)
    if np.any(wing_mask):
        base_w = np.where(wing_mask, cfg.emsc_wing_downweight, base_w)
    mu_valid = mu_ref[valid_mask]
    inactive_thresh = float(np.percentile(np.maximum(mu_valid, 0.0), 30.0)) if mu_valid.size else 0.0
    inactive_mask = valid_mask & (mu_ref <= inactive_thresh) & (~wing_mask)
    base_w = np.where(inactive_mask, cfg.emsc_inactive_upweight, base_w)

    def _solve_wls(shift_cm1: float, weights: np.ndarray) -> tuple[np.ndarray, np.ndarray, float]:
        mu_sh = shift_spectrum_linear(mu_ref, shift_cm1, step)
        A = _emsc_design_matrix(wn, mu_sh, poly_deg, include_tilt)
        sw = np.sqrt(np.maximum(weights, 0.0))
        Aw = A * sw[:, None]
        yw = y * sw
        # Ridge-stabilized normal equations (tiny 4x4 or 5x5 system)
        AtA = Aw.T @ Aw + 1e-10 * np.eye(A.shape[1])
        Aty = Aw.T @ yw
        theta = np.linalg.solve(AtA, Aty)
        # Enforce physical bounds on scale b > 0 and ATR tilt |c|/b <= max_ratio
        b_val = max(float(theta[0]), 1e-4)
        theta[0] = b_val
        if include_tilt:
            c_lim = cfg.emsc_max_atr_tilt_ratio * b_val
            theta[1] = float(np.clip(theta[1], -c_lim, c_lim))
        pred = A @ theta
        res = y - pred
        loss = float(np.sum(weights * res * res))
        return theta, res, loss

    # Coarse-to-fine nonlinear wavenumber shift search
    max_sh = cfg.emsc_max_shift_cm1
    coarse_grid = np.arange(-max_sh, max_sh + 1e-9, cfg.emsc_coarse_shift_step)
    best_sh = 0.0
    best_loss = float("inf")
    for sh in coarse_grid:
        _, _, loss = _solve_wls(float(sh), base_w)
        if loss < best_loss:
            best_loss = loss
            best_sh = float(sh)

    fine_lo = max(-max_sh, best_sh - cfg.emsc_coarse_shift_step)
    fine_hi = min(max_sh, best_sh + cfg.emsc_coarse_shift_step)
    fine_grid = np.arange(fine_lo, fine_hi + 1e-9, cfg.emsc_fine_shift_step)
    for sh in fine_grid:
        _, _, loss = _solve_wls(float(sh), base_w)
        if loss < best_loss:
            best_loss = loss
            best_sh = float(sh)

    # Huber IRLS refinement (prevents 0.5-2% trace bands from pulling baseline/scale)
    w_irls = base_w.copy()
    theta, res, _ = _solve_wls(best_sh, w_irls)
    for _ in range(cfg.emsc_irls_iters):
        rv = np.abs(res[valid_mask])
        mad = float(np.median(rv)) * 1.4826 if rv.size else 1e-4
        scale = max(mad, 1e-5)
        u_res = np.abs(res) / (cfg.emsc_huber_c * scale)
        huber_w = np.where(u_res <= 1.0, 1.0, 1.0 / np.maximum(u_res, 1e-9))
        # Extra protection against positive localized contaminant spikes biasing baseline
        pos_spike = (res > 3.0 * scale) & valid_mask
        huber_w = np.where(pos_spike, huber_w * 0.25, huber_w)
        w_irls = base_w * huber_w
        theta, res, _ = _solve_wls(best_sh, w_irls)

    b_hat = float(theta[0])
    c_hat = float(theta[1]) if include_tilt else 0.0
    poly_coeffs = theta[2:].copy() if include_tilt else theta[1:].copy()

    # Reconstruct corrected spectrum in the aligned reference coordinate frame
    mu_sh = shift_spectrum_linear(mu_ref, best_sh, step)
    A = _emsc_design_matrix(wn, mu_sh, poly_deg, include_tilt)
    baseline_part = A[:, 2:] @ poly_coeffs if include_tilt else A[:, 1:] @ poly_coeffs
    tilt_part = c_hat * A[:, 1] if include_tilt else np.zeros_like(y)
    y_corr_shifted = (y - baseline_part - tilt_part) / max(b_hat, 1e-4)
    # Shift back to mu_ref grid: if y(nu) matched mu(nu + best_sh), then aligned y is y(nu - best_sh)
    y_aligned = shift_spectrum_linear(y_corr_shifted, -best_sh, step)
    y_aligned = np.where(valid_mask, y_aligned, 0.0)

    return EMSCResult(
        corrected=y_aligned,
        scale_b=b_hat,
        tilt_c=c_hat,
        shift_cm1=best_sh,
        poly_coeffs=poly_coeffs,
        emsc_weights=w_irls,
    )


# ---------------------------------------------------------------------------
# Stage 2: Bounded Ridge-EPO / Shrinkage Subspace & Sensitivity Map
# ---------------------------------------------------------------------------

def _rank_cap_for_n(n_unique_lots: int, cfg: DetectorConfig) -> int:
    if n_unique_lots < cfg.min_ok_lots:
        return 0
    if n_unique_lots <= 7:
        return min(1, cfg.max_components_hard)
    if n_unique_lots <= cfg.provisional_max_lots:
        return min(2, cfg.max_components_hard)
    return min(3, cfg.max_components_hard)


def _fit_raw_subspace(
    X_emsc: np.ndarray,
    valid_mask: np.ndarray,
    k: int,
    cfg: DetectorConfig,
) -> dict[str, Any]:
    """Fit spatial median center, top-k SVD modes, ridge shrinkage weights, and box bounds."""
    n, p = X_emsc.shape
    mu = spatial_median(X_emsc)
    mu = np.where(valid_mask, mu, 0.0)
    Xc = X_emsc - mu[None, :]
    Xc[:, ~valid_mask] = 0.0

    if k <= 0 or n <= 2:
        return {
            "mu": mu,
            "P_sub": np.zeros((0, p), dtype=np.float64),
            "eigvals": np.zeros(0, dtype=np.float64),
            "ridge_shrink": np.zeros(0, dtype=np.float64),
            "ridge_lambda0": 1e-6,
            "score_box_tau": np.zeros(0, dtype=np.float64),
        }

    _, s, Vt = np.linalg.svd(Xc, full_matrices=False)
    eigvals_all = (s * s) / max(n - 1, 1)
    k_eff = min(k, eigvals_all.size, max(n - 2, 1))
    P_sub = Vt[:k_eff].copy()
    eigvals = eigvals_all[:k_eff].copy()

    # Ridge regularization lambda_0 prevents small-eigenvalue explosion and softens rank cutoff
    mean_eig = float(np.mean(eigvals_all)) if eigvals_all.size else 1e-8
    lambda0 = max(cfg.ridge_eig_ratio * mean_eig, 1e-7)
    ridge_shrink = eigvals / (eigvals + lambda0)

    # Physical score box bounds |t_j| <= tau_j
    train_scores = (Xc @ P_sub.T) * ridge_shrink[None, :]
    max_abs_score = np.max(np.abs(train_scores), axis=0)
    tau = np.maximum(
        cfg.score_box_sigma_mult * np.sqrt(eigvals + lambda0) * ridge_shrink,
        1.35 * max_abs_score,
    )
    return {
        "mu": mu,
        "P_sub": P_sub,
        "eigvals": eigvals,
        "ridge_shrink": ridge_shrink,
        "ridge_lambda0": lambda0,
        "score_box_tau": tau,
    }


def project_bounded_subspace(
    x_emsc: np.ndarray,
    sub: dict[str, Any],
    valid_mask: np.ndarray,
) -> dict[str, Any]:
    """Project EMSC-corrected spectrum onto bounded ridge subspace; return signed residual, h, q."""
    mu = sub["mu"]
    P_sub = sub["P_sub"]
    eigvals = sub["eigvals"]
    shrink = sub["ridge_shrink"]
    lambda0 = float(sub["ridge_lambda0"])
    tau = sub["score_box_tau"]

    dx = np.where(valid_mask, x_emsc - mu, 0.0)
    if P_sub.shape[0] == 0:
        res = dx
        return {
            "scores": np.zeros(0, dtype=np.float64),
            "clipped": False,
            "h_t2": 0.0,
            "q_spe": float(np.dot(res, res)),
            "residual": res,
            "recon": mu.copy(),
        }

    raw_t = P_sub @ dx
    t_ridge = shrink * raw_t
    t_clipped = np.clip(t_ridge, -tau, tau)
    clipped = bool(np.any(np.abs(t_ridge) > tau + 1e-12))

    # Score distance h (Hotelling T^2 in regularized coordinates)
    h_t2 = float(np.sum((raw_t * raw_t) / np.maximum(eigvals + lambda0, 1e-10)))
    recon = mu + P_sub.T @ t_clipped
    res = np.where(valid_mask, x_emsc - recon, 0.0)
    q_spe = float(np.dot(res, res))
    return {
        "scores": t_clipped,
        "clipped": clipped,
        "h_t2": h_t2,
        "q_spe": q_spe,
        "residual": res,
        "recon": recon,
    }


def _ddsimca_robust_params(d_vals: np.ndarray) -> tuple[float, float]:
    """Robust DD-SIMCA scale u0 and DoF Nu = floor(2*(u0/su)^2) (Kucheryavskiy et al., 2024)."""
    d = np.asarray(d_vals, dtype=np.float64)
    d = d[np.isfinite(d) & (d >= 0.0)]
    if d.size < 3:
        return max(float(np.mean(d)) if d.size else 1e-4, 1e-8), 2.0
    q25, q50, q75 = np.percentile(d, [25.0, 50.0, 75.0])
    iqr = float(q75 - q25)
    # Robust moment estimators blended with classic moments for very small n
    u0 = max(float(q50), 1e-9)
    su = max(iqr / 1.349, float(np.std(d, ddof=1)) * 0.5, 0.15 * u0)
    nu = float(max(1, min(60, int(math.floor(2.0 * (u0 / su) ** 2)))))
    return u0, nu


def select_rank_pcv_grouped(
    X_emsc: np.ndarray,
    lot_groups: list[np.ndarray],
    valid_mask: np.ndarray,
    cfg: DetectorConfig,
) -> int:
    """Select parsimonious subspace rank k using Group-LOO / Procrustes CV & Nq-jump check."""
    n_lots = len(lot_groups)
    k_max = _rank_cap_for_n(n_lots, cfg)
    if k_max <= 1:
        return k_max

    best_k = 1
    best_med_q = float("inf")
    prev_nq: float | None = None

    for k in range(1, k_max + 1):
        oof_q: list[float] = []
        for g_idx, hold_rows in enumerate(lot_groups):
            train_rows = np.concatenate([lot_groups[j] for j in range(n_lots) if j != g_idx])
            sub = _fit_raw_subspace(X_emsc[train_rows], valid_mask, k, cfg)
            for r in hold_rows:
                proj = project_bounded_subspace(X_emsc[r], sub, valid_mask)
                oof_q.append(proj["q_spe"])
        q_arr = np.asarray(oof_q, dtype=np.float64)
        med_q = float(np.median(q_arr))
        _, nq = _ddsimca_robust_params(q_arr)

        # Kucheryavskiy et al. (2024): sharp jump in Nq signals noise overfitting
        nq_jump = prev_nq is not None and nq >= max(2.2 * prev_nq, prev_nq + 6.0)
        # Require meaningful >= 12% OOF Q reduction to justify spending a precious DoF
        if k == 1 or (med_q < 0.88 * best_med_q and not nq_jump):
            best_med_q = med_q
            best_k = k
        prev_nq = nq
    return best_k


def compute_local_sigma_eb(
    oof_residuals: np.ndarray,
    sigma_instr_med: float,
    valid_mask: np.ndarray,
    cfg: DetectorConfig,
) -> tuple[np.ndarray, float]:
    """Empirical Bayes local variance sigma_loc(nu) shrinking OOF std toward instrument floor."""
    n_oof = oof_residuals.shape[0]
    ddof = 1 if n_oof > 1 else 0
    emp_var = np.var(oof_residuals, axis=0, ddof=ddof)
    emp_var = np.where(valid_mask, emp_var, 0.0)

    # Smooth variance mildly across adjacent channels (5-point kernel)
    kern = np.asarray(cfg.sigma_smooth_kernel, dtype=np.float64)
    kern = kern / np.sum(kern)
    var_sm = np.convolve(emp_var, kern, mode="same")

    # Broadband floor from instrument noise and median OOF variance
    med_var = float(np.median(var_sm[valid_mask])) if np.any(valid_mask) else 1e-8
    floor_var = max(sigma_instr_med * sigma_instr_med, 0.40 * med_var, 1e-8)

    # Empirical Bayes posterior variance: (df_oof * s^2 + nu0 * floor_var) / (df_oof + nu0)
    df_oof = max(float(n_oof - 1), 1.0)
    nu0 = cfg.eb_prior_df
    post_var = (df_oof * var_sm + nu0 * floor_var) / (df_oof + nu0)
    sigma_loc = np.sqrt(np.maximum(post_var, floor_var * 0.5))
    nu_eff = df_oof + nu0
    return sigma_loc, nu_eff


def compute_signal_retention_and_lod(
    wn: np.ndarray,
    mu_emsc: np.ndarray,
    P_sub: np.ndarray,
    ridge_shrink: np.ndarray,
    sigma_loc: np.ndarray,
    glrt_limit: float,
    valid_mask: np.ndarray,
    cfg: DetectorConfig,
) -> tuple[np.ndarray, np.ndarray, list[tuple[float, float, float]]]:
    """Compute per-wavenumber Signal Retention Ratio rho(nu) and local absorbance-equivalent LOD%.

    Measures how much of a standard unit Gaussian contaminant peak (FWHM=16 cm^-1) survives
    the bounded ridge projection without being absorbed by lot-variation modes.
    """
    p = wn.size
    step = float(np.median(np.diff(wn)))
    sig_pts = max(1.0, (cfg.retention_probe_fwhm_cm1 / 2.35482) / step)
    half = min(p // 4, max(3, int(round(3.0 * sig_pts))))
    kx = np.arange(-half, half + 1, dtype=np.float64)
    g = np.exp(-0.5 * (kx / sig_pts) ** 2)
    g_norm2 = float(np.dot(g, g))

    rho = np.ones(p, dtype=np.float64)
    if P_sub.shape[0] > 0:
        # Vectorized projection of shifted Gaussian probes onto each subspace mode
        # (P_sub @ g_i) for all i is simply 1D convolution of P_sub rows with g!
        proj_energy = np.zeros(p, dtype=np.float64)
        for j in range(P_sub.shape[0]):
            conv_j = np.convolve(P_sub[j], g, mode="same")
            # Effective absorption factor accounts for ridge shrinkage w_j:
            # residual = (I - sum w_j p_j p_j^T) g -> energy loss = sum (2 w_j - w_j^2) (p_j^T g)^2
            wj = float(ridge_shrink[j])
            proj_energy += (2.0 * wj - wj * wj) * (conv_j * conv_j)
        rho = np.clip(1.0 - proj_energy / max(g_norm2, 1e-12), 0.05, 1.0)
    rho = np.where(valid_mask, rho, 0.0)

    # Local absorbance-equivalent peak height needed to reach Z = glrt_limit
    inv_var = np.where(valid_mask, 1.0 / np.maximum(sigma_loc * sigma_loc, 1e-12), 0.0)
    matched_den = np.sqrt(np.maximum(np.convolve(inv_var, g * g, mode="same"), 1e-12))
    # Matched-filter Z for peak height h_0 with retention sqrt(rho):
    # Z ~ h_0 * sqrt(rho) * matched_den  =>  h_LOD = glrt_limit / (sqrt(rho) * matched_den)
    mu_peak = float(np.max(np.maximum(mu_emsc[valid_mask], 0.0))) if np.any(valid_mask) else 1.0
    h_lod = glrt_limit / np.maximum(np.sqrt(np.maximum(rho, 0.05)) * matched_den, 1e-9)
    lod_pct = np.where(valid_mask, np.clip(100.0 * h_lod / max(mu_peak, 1e-6), 0.0, 100.0), 100.0)

    # Group contiguous masked windows where rho < threshold OR local LOD > threshold
    masked = valid_mask & ((rho < cfg.retention_mask_threshold) | (lod_pct > cfg.lod_mask_threshold_pct))
    windows: list[tuple[float, float, float]] = []
    idx = np.where(masked)[0]
    if idx.size > 0:
        breaks = np.where(np.diff(idx) > 2)[0] + 1
        for run in np.split(idx, breaks):
            if run.size >= 3:
                windows.append((
                    round(float(wn[run[0]]), 1),
                    round(float(wn[run[-1]]), 1),
                    round(float(np.max(lod_pct[run])), 2),
                ))
    return rho, lod_pct, windows


# ---------------------------------------------------------------------------
# Stage 3: Bipolar-Aware Multi-Scale Matched-Filter GLRT
# ---------------------------------------------------------------------------

def bipolar_aware_glrt_scan(
    wn: np.ndarray,
    residual_signed: np.ndarray,
    mu_emsc: np.ndarray,
    sigma_loc: np.ndarray,
    signal_retention_rho: np.ndarray,
    valid_mask: np.ndarray,
    glrt_limit: float,
    cfg: DetectorConfig,
) -> dict[str, Any]:
    """Multi-scale Gaussian matched-filter GLRT with signed-residual Bipolar Derivative Veto."""
    n = wn.size
    step = float(np.median(np.diff(wn)))
    r_signed = np.where(valid_mask, residual_signed, 0.0)
    r_pos = np.maximum(r_signed, 0.0)
    inv_var = np.where(valid_mask, 1.0 / np.maximum(sigma_loc * sigma_loc, 1e-12), 0.0)

    z_best = np.zeros(n, dtype=np.float64)
    w_best = np.full(n, cfg.glrt_fwhms_cm1[0], dtype=np.float64)

    for fwhm in cfg.glrt_fwhms_cm1:
        sig_pts = max(1.0, (fwhm / 2.35482) / step)
        half = min(n // 4, max(3, int(round(3.0 * sig_pts))))
        kx = np.arange(-half, half + 1, dtype=np.float64)
        g = np.exp(-0.5 * (kx / sig_pts) ** 2)
        num = np.convolve(r_pos * inv_var, g, mode="same")
        den = np.sqrt(np.maximum(np.convolve(inv_var, g * g, mode="same"), 1e-12))
        z = np.where(valid_mask, num / den, 0.0)
        better = z > z_best
        z_best = np.where(better, z, z_best)
        w_best = np.where(better, fwhm, w_best)

    # Matrix slope magnitude |d(mu)/d(wn)| for identifying band-shoulder artifacts
    dmu_abs = np.abs(np.gradient(mu_emsc, wn))
    slope_thresh = float(np.quantile(dmu_abs[valid_mask], cfg.bipolar_slope_quantile)) if np.any(valid_mask) else 0.0

    min_dist_pts = max(3, int(round(cfg.glrt_min_peak_sep_cm1 / step)))
    extract_floor = max(cfg.warning_fraction * glrt_limit, 3.5)
    pk_indices = _find_local_peaks_1d(z_best, valid_mask, height=extract_floor, min_distance_pts=min_dist_pts)

    total_area = max(float(np.sum(np.maximum(mu_emsc[valid_mask], 0.0))), 1e-9)
    raw_peak_wns = [float(wn[i]) for i in pk_indices]

    accepted_peaks: list[TracePeakFinding] = []
    vetoed_peaks: list[TracePeakFinding] = []

    for idx in pk_indices:
        wn_c = float(wn[idx])
        bw = float(w_best[idx])
        z_val = float(z_best[idx])
        h_pos = float(r_pos[idx])

        # Bipolar Derivative Veto: check adjacent negative trough on SIGNED residual + steep matrix slope
        adj_win = valid_mask & (np.abs(wn - wn_c) <= cfg.bipolar_window_mult * bw)
        min_neg = float(np.min(r_signed[adj_win])) if np.any(adj_win) else 0.0
        bipolar_ratio = abs(min(0.0, min_neg)) / max(h_pos, 1e-9)
        on_steep_shoulder = bool(np.max(dmu_abs[adj_win]) >= slope_thresh) if np.any(adj_win) else False
        is_bipolar_artifact = bool(bipolar_ratio > cfg.bipolar_veto_ratio and on_steep_shoulder)

        area_win = valid_mask & (np.abs(wn - wn_c) <= bw)
        est_area_pct = min(100.0, 100.0 * float(np.sum(r_pos[area_win])) / total_area)
        cid, clbl = _clue_for_peak(wn_c, raw_peak_wns)
        finding = TracePeakFinding(
            wavenumber_cm1=wn_c,
            residual_height=h_pos,
            glrt_z=z_val,
            matched_fwhm_cm1=bw,
            bipolar_ratio=bipolar_ratio,
            vetoed_as_bipolar=is_bipolar_artifact,
            signal_retention_rho=float(signal_retention_rho[idx]),
            est_area_pct=est_area_pct,
            chemical_clue_id=cid,
            chemical_clue_label=clbl,
        )
        if is_bipolar_artifact:
            vetoed_peaks.append(finding)
        else:
            accepted_peaks.append(finding)

    # Compute unipolar max_Z (excluding positions vetoed as bipolar shoulder artifacts)
    z_unipolar_curve = z_best.copy()
    for vp in vetoed_peaks:
        mask_v = np.abs(wn - vp.wavenumber_cm1) <= 0.75 * vp.matched_fwhm_cm1
        z_unipolar_curve[mask_v] = 0.0
    max_z_unipolar = float(np.max(z_unipolar_curve)) if z_unipolar_curve.size else 0.0

    # Estimated total trace fraction from significant positive non-vetoed residual
    sig_pos = valid_mask & (r_pos > 2.5 * sigma_loc)
    for vp in vetoed_peaks:
        sig_pos &= np.abs(wn - vp.wavenumber_cm1) > vp.matched_fwhm_cm1
    est_total_pct = min(100.0, 100.0 * float(np.sum(r_pos[sig_pos])) / total_area)

    return {
        "z_curve": z_best,
        "z_unipolar_curve": z_unipolar_curve,
        "max_z_unipolar": max_z_unipolar,
        "max_z_raw": float(np.max(z_best)) if z_best.size else 0.0,
        "accepted_peaks": accepted_peaks[:8],
        "vetoed_peaks": vetoed_peaks[:8],
        "est_total_pct": est_total_pct,
    }


# ---------------------------------------------------------------------------
# Calibration Pipeline (Group/Nested-LOO + 2-Channel FWER + Outlier Gate)
# ---------------------------------------------------------------------------

def _group_indices_by_lot(spectra: Sequence[SpectrumInput]) -> tuple[list[np.ndarray], list[str]]:
    """Group spectrum indices by lot_id so replicates of the same lot never leak across LOO folds."""
    groups: dict[str, list[int]] = {}
    order: list[str] = []
    for i, s in enumerate(spectra):
        lid = str(s.lot_id or s.sample_name or f"lot_{i+1}")
        if lid not in groups:
            groups[lid] = []
            order.append(lid)
        groups[lid].append(i)
    return [np.asarray(groups[lid], dtype=np.int64) for lid in order], order


def _theoretical_glrt_threshold(
    valid_mask: np.ndarray,
    wn: np.ndarray,
    nu_loc_eff: float,
    alpha_local: float,
    cfg: DetectorConfig,
) -> tuple[float, float, float]:
    """Studentized extreme-value upper threshold over M_eff independent multi-scale windows."""
    step = float(np.median(np.diff(wn)))
    valid_len_cm1 = float(np.sum(valid_mask)) * step
    m_eff = sum(max(1.0, valid_len_cm1 / (cfg.rice_corr_factor * fw)) for fw in cfg.glrt_fwhms_cm1)
    # Per-window upper tail probability via union bound on Student-t(nu_loc_eff)
    p_single = min(max(alpha_local / max(m_eff, 1.0), 1e-11), 0.1)
    z_crit = student_t_ppf_upper(p_single, nu_loc_eff)
    # Theoretical median of the maximum of m_eff independent |T_nu| draws (for robust OOF scaling)
    p_med = min(max(math.log(2.0) / max(m_eff, 1.0), 1e-11), 0.45)
    z_med_theory = student_t_ppf_upper(p_med, nu_loc_eff)
    return z_crit, z_med_theory, m_eff


def calibrate_golden_lot_envelope(
    ok_spectra: Sequence[SpectrumInput],
    *,
    envelope_id: str,
    material_name: str,
    cfg: DetectorConfig | None = None,
    allow_poisoned_override: bool = False,
) -> GoldenLotEnvelopeV3:
    """Calibrate a 3-Stage Golden-Lot Envelope from n = 5–20 OK spectra.

    Implements:
      - Sample-size gating (n < 5 -> ABSTAIN_INSUFFICIENT_LOTS; 5..11 -> PROVISIONAL_LOW_N; >=12 -> CALIBRATED)
      - Stage 0 quality filtering on training spectra
      - Stage 1 Weighted Shift-Aware IRLS-EMSC alignment to robust reference
      - Stage 2 PCV/Group-LOO rank selection + bounded ridge subspace
      - True Nested Group-LOO for sigma_loc^{(-g)} (zero data leakage!)
      - Training-Pool Contamination Gate (DD-SIMCA outlier limit gamma=0.01)
      - 2-Channel FWER calibration (alpha_1 = 0.005 DD-SIMCA F-adjusted f; alpha_2 = 0.015 Studentized-Gumbel Z_max)
    """
    cfg = cfg or DetectorConfig()
    now_utc = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    modality = ok_spectra[0].modality if ok_spectra else "diamond_atr"

    lot_groups_raw, lot_names_raw = _group_indices_by_lot(ok_spectra)
    n_spec = len(ok_spectra)
    n_lots = len(lot_groups_raw)

    # Common grid covering intersection of OK spectra clipped to config bounds
    if n_spec > 0:
        lo = max(cfg.grid_min_cm1, max(float(np.min(s.wavenumbers)) for s in ok_spectra))
        hi = min(cfg.grid_max_cm1, min(float(np.max(s.wavenumbers)) for s in ok_spectra))
    else:
        lo, hi = cfg.grid_min_cm1, cfg.grid_max_cm1
    if hi <= lo + 200.0:
        lo, hi = cfg.grid_min_cm1, cfg.grid_max_cm1
    wn_grid = np.arange(
        math.ceil(lo / cfg.grid_step_cm1) * cfg.grid_step_cm1,
        math.floor(hi / cfg.grid_step_cm1) * cfg.grid_step_cm1 + 0.5 * cfg.grid_step_cm1,
        cfg.grid_step_cm1,
        dtype=np.float64,
    )
    p = wn_grid.size
    valid_mask, wing_mask, blind_zones = build_optical_masks(wn_grid, modality)

    # Helper to construct an ABSTAIN envelope cleanly
    def _abstain_envelope(regime_code: str, notes_list: list[str], outliers: list[dict[str, Any]] | None = None) -> GoldenLotEnvelopeV3:
        return GoldenLotEnvelopeV3(
            envelope_id=envelope_id,
            material_name=material_name,
            modality=modality,
            regime=regime_code,
            n_spectra=n_spec,
            n_unique_lots=n_lots,
            created_at_utc=now_utc,
            config=cfg,
            wn_grid=wn_grid,
            valid_mask=valid_mask,
            wing_mask=wing_mask,
            blind_zones_cm1=blind_zones,
            mu_raw_ref=np.zeros(p),
            mu_emsc=np.zeros(p),
            P_sub=np.zeros((0, p)),
            eigvals=np.zeros(0),
            ridge_shrink=np.zeros(0),
            ridge_lambda0=1e-6,
            score_box_tau=np.zeros(0),
            sigma_loc=np.ones(p),
            sigma_instr_med=1e-3,
            nu_loc_eff=1.0,
            signal_retention_rho=np.zeros(p),
            local_lod_pct=np.full(p, 100.0),
            masked_windows_cm1=[],
            q0=1.0,
            h0=1.0,
            nq=1.0,
            nh=1.0,
            f_limit=float("inf"),
            f_crit_scale=1.0,
            glrt_limit=float("inf"),
            glrt_theory_limit=float("inf"),
            glrt_oof_scale=1.0,
            m_eff_windows=1.0,
            flagged_training_outliers=outliers or [],
            lot_ids=lot_names_raw,
            notes=notes_list,
        )

    if n_lots < cfg.min_ok_lots:
        return _abstain_envelope(
            "ABSTAIN_INSUFFICIENT_LOTS",
            [
                f"Chỉ có {n_lots} lô OK độc lập (yêu cầu tối thiểu {cfg.min_ok_lots} lô để dựng bao tạm thời, "
                f">= {cfg.provisional_max_lots + 1} lô để hiệu chuẩn đầy đủ FPR <= 2%). "
                "Từ chối dựng bao thống kê theo nguyên tắc tự từ chối Popperian."
            ],
        )

    # Stage 0: Resample & quality-check each OK spectrum
    Y_raw_list: list[np.ndarray] = []
    sigma_instr_list: list[float] = []
    kept_spectra: list[SpectrumInput] = []
    notes: list[str] = []

    for s in ok_spectra:
        yg, vm_s = resample_to_grid(s, wn_grid)
        vm_eff = valid_mask & vm_s
        qr = check_measurement_quality(yg, vm_eff, cfg, provided_sigma=s.sigma_noise)
        if not qr.passed:
            notes.append(f"Loại phổ huấn luyện '{s.sample_name}' ở Cổng Chất lượng (Stage 0): {qr.diagnostic_codes}.")
            continue
        valid_mask &= vm_s
        Y_raw_list.append(yg)
        sigma_instr_list.append(qr.sigma_noise_est)
        kept_spectra.append(s)

    lot_groups, lot_names = _group_indices_by_lot(kept_spectra)
    n_spec = len(kept_spectra)
    n_lots = len(lot_groups)
    if n_lots < cfg.min_ok_lots:
        return _abstain_envelope(
            "ABSTAIN_INSUFFICIENT_LOTS",
            notes + [f"Sau Cổng Chất lượng Stage 0 chỉ còn {n_lots} lô OK đạt chuẩn (< {cfg.min_ok_lots})."],
        )

    Y_raw = np.vstack(Y_raw_list)
    sigma_instr_med = float(np.median(sigma_instr_list))

    # Stage 1: Initial robust reference + 2-pass Weighted Shift-Aware IRLS-EMSC alignment
    # Scale each spectrum roughly by its 95th percentile before taking initial median reference
    scales0 = np.maximum(np.percentile(Y_raw[:, valid_mask], 95.0, axis=1), 1e-4)
    mu_raw_ref = spatial_median(Y_raw / scales0[:, None])
    mu_raw_ref = np.where(valid_mask, mu_raw_ref, 0.0)

    X_emsc = np.zeros_like(Y_raw)
    b_scales = np.ones(n_spec, dtype=np.float64)
    for i in range(n_spec):
        res1 = fit_weighted_emsc(Y_raw[i], mu_raw_ref, wn_grid, valid_mask, wing_mask, modality, cfg)
        X_emsc[i] = res1.corrected
        b_scales[i] = res1.scale_b
    # Second pass with refined EMSC reference center for tighter alignment
    mu_raw_ref = spatial_median(X_emsc)
    mu_raw_ref = np.where(valid_mask, mu_raw_ref, 0.0)
    for i in range(n_spec):
        res2 = fit_weighted_emsc(Y_raw[i], mu_raw_ref, wn_grid, valid_mask, wing_mask, modality, cfg)
        X_emsc[i] = res2.corrected
        b_scales[i] = res2.scale_b
    # Adjust effective instrument noise sigma into EMSC-normalized absorbance units
    sigma_instr_emsc = float(np.median(np.asarray(sigma_instr_list) / np.maximum(b_scales, 1e-4)))

    # Stage 2: Select subspace rank k via PCV / Group-LOO
    k_opt = select_rank_pcv_grouped(X_emsc, lot_groups, valid_mask, cfg)
    full_sub = _fit_raw_subspace(X_emsc, valid_mask, k_opt, cfg)

    # Outer Group-LOO: compute out-of-fold q, h, and signed residuals for every lot
    oof_q = np.zeros(n_spec, dtype=np.float64)
    oof_h = np.zeros(n_spec, dtype=np.float64)
    oof_res = np.zeros_like(X_emsc)
    outer_subs: list[dict[str, Any]] = []

    for g_idx, hold_rows in enumerate(lot_groups):
        train_rows = np.concatenate([lot_groups[j] for j in range(n_lots) if j != g_idx])
        sub_g = _fit_raw_subspace(X_emsc[train_rows], valid_mask, k_opt, cfg)
        outer_subs.append(sub_g)
        for r in hold_rows:
            pr = project_bounded_subspace(X_emsc[r], sub_g, valid_mask)
            oof_q[r] = pr["q_spe"]
            oof_h[r] = pr["h_t2"]
            oof_res[r] = pr["residual"]

    # Full out-of-fold local variance map sigma_loc (for inference on future lots)
    sigma_loc_full, nu_loc_eff = compute_local_sigma_eb(oof_res, sigma_instr_emsc, valid_mask, cfg)

    # True Nested Group-LOO for Z_max calibration (ZERO data leakage into sigma_loc^{(-g)}!)
    z_theory_limit, z_med_theory, m_eff = _theoretical_glrt_threshold(
        valid_mask, wn_grid, nu_loc_eff, cfg.alpha_local_glrt, cfg
    )
    oof_z = np.zeros(n_spec, dtype=np.float64)
    dummy_rho = np.ones(p, dtype=np.float64)

    for g_idx, hold_rows in enumerate(lot_groups):
        # Strictly exclude held-out lot g_idx when estimating sigma_loc^{(-g)}!
        other_rows = np.concatenate([lot_groups[j] for j in range(n_lots) if j != g_idx])
        sigma_loc_minus_g, _ = compute_local_sigma_eb(
            oof_res[other_rows], sigma_instr_emsc, valid_mask, cfg
        )
        mu_minus_g = outer_subs[g_idx]["mu"]
        for r in hold_rows:
            scan_r = bipolar_aware_glrt_scan(
                wn_grid,
                oof_res[r],
                mu_minus_g,
                sigma_loc_minus_g,
                dummy_rho,
                valid_mask,
                z_theory_limit,
                cfg,
            )
            oof_z[r] = scan_r["max_z_unipolar"]

    # Channel 1 (Global DD-SIMCA f): robust moments + finite-sample F-predictive correction
    q0, nq = _ddsimca_robust_params(oof_q)
    h0, nh = _ddsimca_robust_params(oof_h) if k_opt > 0 else (1.0, 0.0)
    nf = max(nq + nh, 1.0)
    oof_f = (oof_q / max(q0, 1e-12)) * nq + ((oof_h / max(h0, 1e-12)) * nh if k_opt > 0 else 0.0)

    # Finite-sample predictive adjustment: when denominator q0,h0 are estimated from n_lots,
    # Nf * F_{Nf, nu_f} has heavier tail than Chi2(Nf); converges smoothly to Chi2 as n_lots -> inf.
    nu_f = max(float(n_lots - k_opt - 1), 2.0)
    f_crit_chi2 = chi2_ppf(1.0 - cfg.alpha_global_ddsimca, nf)
    f_crit_fpred = nf * f_ppf(1.0 - cfg.alpha_global_ddsimca, nf, nu_f)
    # Blend conservative F-prediction gently (damp extreme df=2 blowup at n=5 while preserving tail safety)
    f_scale = min(max(f_crit_fpred / max(f_crit_chi2, 1e-6), 1.0), 2.2)
    f_limit = f_crit_chi2 * f_scale

    # Channel 2 (Local GLRT Z_max): Studentized-Gumbel theory x robust empirical OOF scale
    med_oof_z = float(np.median(oof_z)) if oof_z.size else z_med_theory
    glrt_oof_scale = max(1.0, med_oof_z / max(z_med_theory, 1e-6))
    glrt_limit = max(z_theory_limit * glrt_oof_scale, 4.8)

    # Training-Pool Contamination Gate (DD-SIMCA outlier rule: (1 - gamma)^(1/n_lots))
    p_out = (1.0 - cfg.training_outlier_gamma) ** (1.0 / max(n_lots, 1))
    f_outlier_limit = chi2_ppf(p_out, nf) * f_scale
    z_outlier_limit = glrt_limit * 1.45
    flagged_outliers: list[dict[str, Any]] = []
    for i, s in enumerate(kept_spectra):
        if oof_f[i] > f_outlier_limit or oof_z[i] > z_outlier_limit:
            flagged_outliers.append(
                {
                    "sample_name": s.sample_name,
                    "lot_id": s.lot_id or s.sample_name,
                    "oof_f": round(float(oof_f[i]), 3),
                    "f_outlier_limit": round(float(f_outlier_limit), 3),
                    "oof_z": round(float(oof_z[i]), 2),
                    "z_outlier_limit": round(float(z_outlier_limit), 2),
                }
            )

    if flagged_outliers and not allow_poisoned_override:
        return _abstain_envelope(
            "ABSTAIN_POISONED_ENVELOPE",
            notes
            + [
                f"Phát hiện {len(flagged_outliers)} phổ ngoại lai/nghi nhiễm bẩn ngay trong tập huấn luyện OK "
                f"(vượt ngưỡng ngoại lai DD-SIMCA gamma={cfg.training_outlier_gamma} hoặc Z_max > {z_outlier_limit:.2f}). "
                "Từ chối dựng bao chuẩn bẩn; cần kỹ sư QC kiểm tra và loại phổ nghi ngờ."
            ],
            outliers=flagged_outliers,
        )

    # Signal Retention Ratio rho(nu) and local LOD% map
    rho, local_lod_pct, masked_windows = compute_signal_retention_and_lod(
        wn_grid,
        full_sub["mu"],
        full_sub["P_sub"],
        full_sub["ridge_shrink"],
        sigma_loc_full,
        glrt_limit,
        valid_mask,
        cfg,
    )

    if n_lots <= cfg.provisional_max_lots:
        regime = "PROVISIONAL_LOW_N"
        notes.append(
            f"Chế độ BAO TẠM THỜI (n={n_lots} lô OK độc lập, k={k_opt}): "
            "chưa đủ cỡ mẫu để tự kiểm chứng phi tham số đuôi 2%; khuyến nghị thu thập >= 12–15 lô OK."
        )
    else:
        regime = "CALIBRATED_TARGET_FPR_2PCT"
        notes.append(
            f"Bao chuẩn đã hiệu chuẩn đầy đủ (n={n_lots} lô OK độc lập, k={k_opt}, "
            f"FWER <= {cfg.alpha_global_ddsimca + cfg.alpha_local_glrt:.3f})."
        )

    return GoldenLotEnvelopeV3(
        envelope_id=envelope_id,
        material_name=material_name,
        modality=modality,
        regime=regime,
        n_spectra=n_spec,
        n_unique_lots=n_lots,
        created_at_utc=now_utc,
        config=cfg,
        wn_grid=wn_grid,
        valid_mask=valid_mask,
        wing_mask=wing_mask,
        blind_zones_cm1=blind_zones,
        mu_raw_ref=mu_raw_ref,
        mu_emsc=full_sub["mu"],
        P_sub=full_sub["P_sub"],
        eigvals=full_sub["eigvals"],
        ridge_shrink=full_sub["ridge_shrink"],
        ridge_lambda0=float(full_sub["ridge_lambda0"]),
        score_box_tau=full_sub["score_box_tau"],
        sigma_loc=sigma_loc_full,
        sigma_instr_med=sigma_instr_emsc,
        nu_loc_eff=nu_loc_eff,
        signal_retention_rho=rho,
        local_lod_pct=local_lod_pct,
        masked_windows_cm1=masked_windows,
        q0=q0,
        h0=h0,
        nq=nq,
        nh=nh,
        f_limit=f_limit,
        f_crit_scale=f_scale,
        glrt_limit=glrt_limit,
        glrt_theory_limit=z_theory_limit,
        glrt_oof_scale=glrt_oof_scale,
        m_eff_windows=m_eff,
        flagged_training_outliers=flagged_outliers,
        oof_f_values=[float(v) for v in oof_f],
        oof_z_values=[float(v) for v in oof_z],
        lot_ids=lot_names,
        notes=notes,
    )


# ---------------------------------------------------------------------------
# Inference Pipeline (Target < 50 ms on Office CPU)
# ---------------------------------------------------------------------------

def evaluate_spectrum(
    spec: SpectrumInput,
    env: GoldenLotEnvelopeV3,
) -> EvaluationDecisionV3:
    """Evaluate one incoming production lot spectrum against a calibrated GoldenLotEnvelopeV3."""
    t0 = time.perf_counter()
    cfg = env.config
    codes: list[str] = []
    notes: list[str] = []

    # Envelope-level Popperian abstention gates
    if env.regime in ("ABSTAIN_INSUFFICIENT_LOTS", "ABSTAIN_POISONED_ENVELOPE"):
        dt_ms = (time.perf_counter() - t0) * 1000.0
        return EvaluationDecisionV3(
            sample_name=spec.sample_name,
            envelope_id=env.envelope_id,
            material_name=env.material_name,
            regime=env.regime,
            verdict=env.regime,
            ddsimca_f=0.0,
            f_limit=env.f_limit,
            q_spe=0.0,
            h_t2=0.0,
            max_glrt_z=0.0,
            glrt_limit=env.glrt_limit,
            emsc_scale_b=0.0,
            emsc_tilt_c=0.0,
            emsc_shift_cm1=0.0,
            raw_snr=0.0,
            estimated_contaminant_pct=0.0,
            runtime_ms=dt_ms,
            diagnostic_codes=[env.regime],
            notes=list(env.notes),
        )

    # Stage 0: Resample & Measurement Quality Gate
    yg, vm_s = resample_to_grid(spec, env.wn_grid)
    valid_eff = env.valid_mask & vm_s
    qr = check_measurement_quality(yg, valid_eff, cfg, provided_sigma=spec.sigma_noise)
    if not qr.passed:
        dt_ms = (time.perf_counter() - t0) * 1000.0
        return EvaluationDecisionV3(
            sample_name=spec.sample_name,
            envelope_id=env.envelope_id,
            material_name=env.material_name,
            regime=env.regime,
            verdict="ABSTAIN_BAD_MEASUREMENT",
            ddsimca_f=0.0,
            f_limit=env.f_limit,
            q_spe=0.0,
            h_t2=0.0,
            max_glrt_z=0.0,
            glrt_limit=env.glrt_limit,
            emsc_scale_b=0.0,
            emsc_tilt_c=0.0,
            emsc_shift_cm1=0.0,
            raw_snr=qr.raw_snr,
            estimated_contaminant_pct=0.0,
            runtime_ms=dt_ms,
            diagnostic_codes=["ABSTAIN_BAD_MEASUREMENT"] + qr.diagnostic_codes,
            notes=["Từ chối kết luận do phổ đo đầu vào không đạt cổng chất lượng Stage 0."],
        )

    # Stage 1: Weighted Shift-Aware IRLS-EMSC
    emsc = fit_weighted_emsc(yg, env.mu_raw_ref, env.wn_grid, valid_eff, env.wing_mask, env.modality, cfg)
    if emsc.scale_b < cfg.min_atr_scale_b or emsc.scale_b > cfg.max_atr_scale_b:
        dt_ms = (time.perf_counter() - t0) * 1000.0
        return EvaluationDecisionV3(
            sample_name=spec.sample_name,
            envelope_id=env.envelope_id,
            material_name=env.material_name,
            regime=env.regime,
            verdict="ABSTAIN_BAD_MEASUREMENT",
            ddsimca_f=0.0,
            f_limit=env.f_limit,
            q_spe=0.0,
            h_t2=0.0,
            max_glrt_z=0.0,
            glrt_limit=env.glrt_limit,
            emsc_scale_b=emsc.scale_b,
            emsc_tilt_c=emsc.tilt_c,
            emsc_shift_cm1=emsc.shift_cm1,
            raw_snr=qr.raw_snr,
            estimated_contaminant_pct=0.0,
            runtime_ms=dt_ms,
            diagnostic_codes=["ABSTAIN_BAD_MEASUREMENT", "QC_ATR_CONTACT_OUT_OF_RANGE"],
            notes=[
                f"Hệ số tiếp xúc/bề dày EMSC b={emsc.scale_b:.2f} nằm ngoài miền hợp lệ "
                f"[{cfg.min_atr_scale_b:.2f}, {cfg.max_atr_scale_b:.2f}]; cần ép lại mẫu ATR."
            ],
        )

    # Stage 2: Bounded Ridge-EPO Projection
    sub_dict = {
        "mu": env.mu_emsc,
        "P_sub": env.P_sub,
        "eigvals": env.eigvals,
        "ridge_shrink": env.ridge_shrink,
        "ridge_lambda0": env.ridge_lambda0,
        "score_box_tau": env.score_box_tau,
    }
    proj = project_bounded_subspace(emsc.corrected, sub_dict, valid_eff)
    q_spe = float(proj["q_spe"])
    h_t2 = float(proj["h_t2"])
    ddsimca_f = (q_spe / max(env.q0, 1e-12)) * env.nq + ((h_t2 / max(env.h0, 1e-12)) * env.nh if env.nh > 0 else 0.0)
    if proj["clipped"]:
        codes.append("QC_LOT_SCORE_BOX_CLIPPED")

    # Stage 3: Bipolar-Aware Multi-Scale Matched-Filter GLRT
    scan = bipolar_aware_glrt_scan(
        env.wn_grid,
        proj["residual"],
        env.mu_emsc,
        env.sigma_loc,
        env.signal_retention_rho,
        valid_eff,
        env.glrt_limit,
        cfg,
    )
    max_z = float(scan["max_z_unipolar"])
    peaks: list[TracePeakFinding] = scan["accepted_peaks"]
    vetoed: list[TracePeakFinding] = scan["vetoed_peaks"]
    if vetoed:
        codes.append("CRYSTALLINITY_OR_BANDSHIFT_DRIFT")

    # 2-Channel FWER Decision Rule + Provisional/Abstention Handling
    fail_global = ddsimca_f > env.f_limit
    fail_local = max_z > env.glrt_limit and any(p.glrt_z > env.glrt_limit for p in peaks)
    warn_global = (not fail_global) and (ddsimca_f > cfg.warning_fraction * env.f_limit)
    warn_local = (not fail_local) and (max_z > cfg.warning_fraction * env.glrt_limit)

    if fail_global:
        codes.append("QC_DDSIMCA_GLOBAL_FAIL")
        notes.append(f"Khoảng cách tổng hợp DD-SIMCA f={ddsimca_f:.2f} vượt ngưỡng {env.f_limit:.2f}.")
    if fail_local:
        codes.append("QC_TRACE_CONTAMINANT_DETECTED")
        top = peaks[0]
        notes.append(
            f"Phát hiện đỉnh dị vật đơn cực tại {top.wavenumber_cm1:.1f} cm^-1 "
            f"(Z={top.glrt_z:.2f} > {env.glrt_limit:.2f}; gợi ý: {top.chemical_clue_label})."
        )

    if env.regime == "PROVISIONAL_LOW_N":
        codes.append("PROVISIONAL_LOW_N")

    if fail_global or fail_local:
        verdict = "FAIL_OUT_OF_SPEC"
    elif warn_global or warn_local:
        if env.regime == "PROVISIONAL_LOW_N":
            verdict = "INCONCLUSIVE_REVIEW_REQUIRED"
            codes.append("QC_GRAY_ZONE_LOW_N")
            notes.append("Tín hiệu nằm vùng xám sát ngưỡng trên bao tạm thời (n < 12); cần kỹ sư QC rà soát.")
        else:
            verdict = "WARNING"
            codes.append("QC_APPROACHING_LIMIT")
    else:
        if env.masked_windows_cm1:
            verdict = "PASS_WITH_MASKED_ZONES"
            codes.append("LOT_VARIANCE_MASKED")
            win_txt = ", ".join(f"{a:.0f}-{b:.0f} cm^-1 (LOD~{c:.1f}%)" for a, b, c in env.masked_windows_cm1[:4])
            notes.append(f"Đạt trong vùng quan sát được; KHÔNG đủ khả năng loại trừ dị vật <=2% tại: {win_txt}.")
        else:
            verdict = "PASS"
            codes.append("QC_GOLDEN_LOT_PASS")

    if env.blind_zones_cm1:
        codes.append("BLIND_ZONE_PRESENT")

    dt_ms = (time.perf_counter() - t0) * 1000.0
    return EvaluationDecisionV3(
        sample_name=spec.sample_name,
        envelope_id=env.envelope_id,
        material_name=env.material_name,
        regime=env.regime,
        verdict=verdict,
        ddsimca_f=ddsimca_f,
        f_limit=env.f_limit,
        q_spe=q_spe,
        h_t2=h_t2,
        max_glrt_z=max_z,
        glrt_limit=env.glrt_limit,
        emsc_scale_b=emsc.scale_b,
        emsc_tilt_c=emsc.tilt_c,
        emsc_shift_cm1=emsc.shift_cm1,
        raw_snr=qr.raw_snr,
        estimated_contaminant_pct=float(scan["est_total_pct"]),
        runtime_ms=dt_ms,
        peaks=peaks,
        vetoed_bipolar_peaks=vetoed,
        masked_windows_cm1=list(env.masked_windows_cm1),
        diagnostic_codes=codes,
        notes=notes,
    )
