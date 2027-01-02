"""North Star IV (v1.2.1 — Tournament 4A & 4B Champions) — Quantitative Composition (wt%) & Matrix-Aware Industrial Process Gauges.

Addresses the fundamental industrial spectroscopy need beyond qualitative ID:
  1. Small-N (3-10 standards) Quantitative wt% Calibration Engine (Tournament 4B Champion: OptB_PhysicsRational_AutoLOO):
     - Internal-standard band-ratio Beer-Lambert calibration competing via strict LOO-CV across:
       (a) Linear Beer-Lambert: ``w = c0 + c1 * R``
       (b) Exact Binary Dilution / Optical Stray-Light Rational Law: ``w = c0 + c1 * R / (1 + k * R)``
           (exact analytical solution for binary weight-fraction ratio ``R = (eps_a/eps_r)*w/(1-w)``
           and concave/convex stray-light saturation with monotone slope constraint)
       (c) Monotone Quadratic Polynomial: ``w = c0 + c1 * R + c2 * R^2``
     - Full-spectrum / ROI Ridge regression with LOO-CV regularization selection
     - Exact Leave-One-Out RMSEP, R^2, and hybrid small-N 95% Student-t / LOO-residual prediction CI
     - Hard Safety Interlock: refuses certified wt% output on QC-FAIL, high-residual
       spectral OOD, or extrapolation outside the calibrated concentration range
     - JSON serialization for zero-code LocalLabPack storage (backward compatible with v1.2.0).
  2. Standardized Matrix-Aware Industrial Process Gauges (Tournament 4A Champion: OptB_PhysicsMatrixAware):
     - Token-boundary material gating (eliminates substring collisions such as ``pe`` in ``polyimide_pi_pei``
       or ``pp`` in ``ppo_phenolic``) paired with spectral self-verification dual-gates
     - Epoxy cure (oxirane 915 / phenyl 1509 or 1608 cm^-1 with full BPA-triad auto-gate)
     - Polyurethane residual -NCO (2270 cm^-1) & urethane C=O H-bonding index
     - Silicone cure (Si-H 2160 / Si-CH3 1260 cm^-1)
     - UV-Acrylate / Methacrylate cure (C=C 810 & 1635 / C=O 1725 cm^-1)
     - Polyolefin Carbonyl Oxidation Index (CI) with native-carbonyl / fatty-acid / ester veto
     - Hydroxyl / Hydrolysis Index (HI) with native-OH/NH matrix exclusion & real aliphatic C-H floor
     - Semi-crystalline Polymer Crystallinity (PP 998/973, PE Zerbi 730/720 on raw un-interpolated
       spectrum with single shared linear baseline 700-750 cm^-1, PET 1340/1370, PA 1201/1124, PTFE 638/778).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
import re
from typing import Any, Sequence

import numpy as np
from scipy.signal import savgol_filter
from scipy.stats import t as student_t

from spectra_axiom.opus_io import Spectrum


# =============================================================================
# Helpers: token-boundary parsing, local baseline integration, shared doublet baseline
# =============================================================================

def _tokenize_family(fam: str | None) -> set[str]:
    """Split a material family/species hint into exact lowercase alphanumeric tokens."""
    if not fam:
        return set()
    return {t for t in re.split(r"[^a-z0-9]+", str(fam).strip().lower()) if t}


def _band_area(
    wn: np.ndarray,
    y: np.ndarray,
    valid: np.ndarray,
    lo: float,
    hi: float,
    *,
    local_linear_baseline: bool = True,
) -> tuple[float, float]:
    """Return (integrated_area, peak_height) on [lo, hi] cm^-1 with optional local tangent baseline."""
    mask = valid & (wn >= lo) & (wn <= hi)
    if int(np.sum(mask)) < 3:
        return 0.0, 0.0
    wx = wn[mask]
    yx = y[mask]
    if wx[0] > wx[-1]:
        wx = wx[::-1]
        yx = yx[::-1]
    if local_linear_baseline and wx.size >= 4:
        y0, y1 = float(yx[0]), float(yx[-1])
        chord = y0 + (y1 - y0) * (wx - wx[0]) / max(float(wx[-1] - wx[0]), 1e-9)
        y_net = np.maximum(yx - chord, 0.0)
    else:
        y_net = np.maximum(yx, 0.0)
    area = float(np.trapezoid(y_net, wx)) if hasattr(np, "trapezoid") else float(np.trapz(y_net, wx))
    height = float(np.max(y_net)) if y_net.size else 0.0
    return area, height


def _saub_chord_area(
    wn: np.ndarray,
    y: np.ndarray,
    valid: np.ndarray,
    lo: float,
    hi: float,
) -> float:
    """Standard SAUB (Almond et al. 2020) area on [lo, hi] cm^-1 above straight endpoint-to-endpoint chord."""
    m = valid & (wn >= lo) & (wn <= hi)
    if int(np.sum(m)) < 3:
        return 0.0
    wx = wn[m].astype(np.float64, copy=False)
    yx = y[m].astype(np.float64, copy=False)
    if wx[0] > wx[-1]:
        wx = wx[::-1]
        yx = yx[::-1]
    y0, y1 = float(yx[0]), float(yx[-1])
    dwx = np.diff(wx)
    med_step = float(np.median(dwx)) if dwx.size else 1.0
    if dwx.size and med_step > 0.0 and float(np.ptp(dwx)) <= 0.01 * med_step:
        chord = np.linspace(y0, y1, wx.size)
    else:
        chord = y0 + (y1 - y0) * (wx - wx[0]) / max(float(wx[-1] - wx[0]), 1e-9)
    y_net = np.maximum(yx - chord, 0.0)
    trap = np.trapezoid if hasattr(np, "trapezoid") else np.trapz
    return float(trap(y_net, wx))


def _shared_baseline_doublet_areas(
    wn: np.ndarray,
    y: np.ndarray,
    valid: np.ndarray,
    base_lo: tuple[float, float],
    base_hi: tuple[float, float],
    win1: tuple[float, float],
    win2: tuple[float, float],
) -> tuple[float, float, float]:
    """Integrate two closely spaced doublet peaks (e.g. PE 730/720 cm^-1) over ONE shared linear baseline."""
    m = valid & (wn >= base_lo[0]) & (wn <= base_hi[1])
    if int(np.sum(m)) < 8:
        return 0.0, 0.0, 0.0
    wx = wn[m].astype(np.float64)
    yx = np.maximum(y[m].astype(np.float64), 0.0)
    if wx[0] > wx[-1]:
        wx, yx = wx[::-1], yx[::-1]
    mlo = (wx >= base_lo[0]) & (wx <= base_lo[1])
    mhi = (wx >= base_hi[0]) & (wx <= base_hi[1])
    if not np.any(mlo) or not np.any(mhi):
        return 0.0, 0.0, 0.0
    x0, y0 = float(np.median(wx[mlo])), float(np.percentile(yx[mlo], 25))
    x1, y1 = float(np.median(wx[mhi])), float(np.percentile(yx[mhi], 25))
    bl = y0 + (y1 - y0) * (wx - x0) / max(x1 - x0, 1e-9)
    ynet = np.maximum(yx - bl, 0.0)
    m1 = (wx >= win1[0]) & (wx <= win1[1])
    m2 = (wx >= win2[0]) & (wx <= win2[1])
    trap = np.trapezoid if hasattr(np, "trapezoid") else np.trapz
    a1 = float(trap(ynet[m1], wx[m1])) if int(np.sum(m1)) >= 2 else 0.0
    a2 = float(trap(ynet[m2], wx[m2])) if int(np.sum(m2)) >= 2 else 0.0
    hmax = float(np.max(ynet[m1 | m2])) if np.any(m1 | m2) else 0.0
    return a1, a2, hmax


def _resample_roi(
    spec: Spectrum,
    wn_grid: np.ndarray,
) -> np.ndarray:
    """Interpolate baseline-corrected spectrum onto wn_grid and area-normalize."""
    ws = spec.wavenumbers.astype(np.float64, copy=False)
    ys = np.maximum(spec.corrected.astype(np.float64, copy=False), 0.0)
    if ws[0] > ws[-1]:
        ws = ws[::-1]
        ys = ys[::-1]
    yi = np.interp(wn_grid, ws, ys)
    nrm = float(np.linalg.norm(yi))
    return yi / nrm if nrm > 1e-9 else np.zeros_like(wn_grid)


def _extract_spectral_features(
    spec: Spectrum,
    wn_grid: np.ndarray,
    preprocess: str = "corrected_l2",
) -> np.ndarray:
    """Extract chemometric feature vector onto wn_grid under the specified preprocessing mode."""
    if preprocess == "corrected_l2":
        return _resample_roi(spec, wn_grid)
    ws = spec.wavenumbers.astype(np.float64, copy=False)
    ys = spec.absorbance.astype(np.float64, copy=False)
    if ws[0] > ws[-1]:
        ws = ws[::-1]
        ys = ys[::-1]
    yi = np.interp(wn_grid, ws, ys)
    if preprocess == "raw_abs":
        return yi
    if preprocess == "sg1_abs":
        p_len = yi.size
        if p_len >= 7:
            win = min(11, p_len if (p_len % 2 == 1) else (p_len - 1))
            return np.asarray(savgol_filter(yi, window_length=win, polyorder=2, deriv=1), dtype=np.float64)
        return np.gradient(yi)
    if preprocess == "snv_abs":
        mu = float(np.mean(yi))
        sd = float(np.std(yi))
        return (yi - mu) / sd if sd > 1e-9 else np.zeros_like(yi)
    return yi


def _fit_ridge_svd_loo(
    X_mat: np.ndarray,
    y_vec: np.ndarray,
    lam_rel_grid: np.ndarray | None = None,
) -> tuple[float, float, float, np.ndarray, np.ndarray, np.ndarray]:
    """Exact cancellation-free analytical LOO-CV Ridge via centered SVD over scale-invariant lambdas.

    Returns (best_rmsep, best_alpha, intercept, weights, x_mean, loo_predictions).
    """
    n_s = X_mat.shape[0]
    xm = np.mean(X_mat, axis=0)
    ym = float(np.mean(y_vec))
    Xc = X_mat - xm[None, :]
    yc = y_vec - ym
    U_full, s_full, Vt_full = np.linalg.svd(Xc, full_matrices=False)
    max_rank = min(n_s - 1, X_mat.shape[1])
    if s_full.size > 0 and s_full[0] > 0.0:
        keep = (np.arange(s_full.size) < max_rank) & (s_full > 1e-14 * s_full[0])
    else:
        keep = np.zeros(s_full.size, dtype=bool)
    U = U_full[:, keep]
    s = s_full[keep]
    Vt = Vt_full[keep, :]
    s2 = s * s
    scale = float(s2[0]) if s2.size > 0 else 1.0
    uty = U.T @ yc
    orth_res = yc - U @ uty
    u_row_sq = np.sum(U * U, axis=1)
    orth_h = np.maximum(1.0 - (1.0 / n_s) - u_row_sq, 0.0)

    if lam_rel_grid is None:
        lam_rel_grid = np.logspace(-11, 1, 49)

    best_rmsep = 1e30
    best_alpha = float(1e-2 * scale)
    best_loo = np.full(n_s, ym, dtype=np.float64)

    for lam_rel in lam_rel_grid:
        alp = float(lam_rel * scale)
        denom = s2 + alp
        ratio_a = alp / np.maximum(denom, 1e-300)
        # Exact cancellation-free residual (y - y_hat) and (1 - H_ii)
        res = orth_res + U @ (ratio_a * uty)
        one_minus_h = orth_h + np.sum((U * U) * ratio_a[None, :], axis=1)
        if np.any(one_minus_h < 1e-12):
            continue
        loo_err = res / one_minus_h
        r_a = float(np.sqrt(np.mean(loo_err * loo_err)))
        if np.isfinite(r_a) and r_a < best_rmsep:
            best_rmsep = r_a
            best_alpha = alp
            best_loo = y_vec - loo_err

    coeff = (s / np.maximum(s2 + best_alpha, 1e-300)) * uty
    w_f = Vt.T @ coeff
    return best_rmsep, best_alpha, ym, w_f, xm, best_loo


def _band_ratio_design(
    xv: np.ndarray,
    mode: str,
    rational_k: float = 0.0,
) -> np.ndarray:
    """Construct band-ratio design matrix for linear, poly2, or exact binary/stray-light rational law."""
    if mode == "poly2":
        return np.column_stack([np.ones_like(xv), xv, xv * xv])
    if mode == "rational":
        denom = np.maximum(1.0 + rational_k * xv, 0.12)
        u = xv / denom
        return np.column_stack([np.ones_like(xv), u])
    return np.column_stack([np.ones_like(xv), xv])


# =============================================================================
# 1. SMALL-N (3-10 STANDARDS) QUANTITATIVE wt% CALIBRATION ENGINE
# =============================================================================

@dataclass
class QuantitativePrediction:
    """Result of predicting wt% from a calibrated QuantitativeAssayModel."""

    sample_name: str
    model_id: str
    analyte_name: str
    matrix_name: str
    status: str  # "CERTIFIED_IN_RANGE" | "WARNING_NEAR_BOUNDARY" | "REFUSED_OOD_EXTRAPOLATION" | "REFUSED_QC_FAIL"
    certified_wt_pct: float | None
    ci95_low_wt_pct: float | None
    ci95_high_wt_pct: float | None
    half_width_95_wt_pct: float | None
    raw_unverified_estimate_wt_pct: float
    calibration_range_wt_pct: tuple[float, float]
    leverage_h0: float
    leverage_limit: float
    spectral_residual_ratio: float
    residual_limit: float
    feature_ratio: float | None = None
    diagnostic_codes: list[str] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "sample_name": self.sample_name,
            "model_id": self.model_id,
            "analyte_name": self.analyte_name,
            "matrix_name": self.matrix_name,
            "status": self.status,
            "certified_wt_pct": round(self.certified_wt_pct, 3) if self.certified_wt_pct is not None else None,
            "ci95_low_wt_pct": round(self.ci95_low_wt_pct, 3) if self.ci95_low_wt_pct is not None else None,
            "ci95_high_wt_pct": round(self.ci95_high_wt_pct, 3) if self.ci95_high_wt_pct is not None else None,
            "half_width_95_wt_pct": round(self.half_width_95_wt_pct, 3) if self.half_width_95_wt_pct is not None else None,
            "raw_unverified_estimate_wt_pct": round(self.raw_unverified_estimate_wt_pct, 3),
            "calibration_range_wt_pct": [round(self.calibration_range_wt_pct[0], 3), round(self.calibration_range_wt_pct[1], 3)],
            "leverage_h0": round(self.leverage_h0, 4),
            "leverage_limit": round(self.leverage_limit, 4),
            "spectral_residual_ratio": round(self.spectral_residual_ratio, 5),
            "residual_limit": round(self.residual_limit, 5),
            "feature_ratio": round(self.feature_ratio, 5) if self.feature_ratio is not None else None,
            "diagnostic_codes": list(self.diagnostic_codes),
            "notes": list(self.notes),
        }


@dataclass
class QuantitativeAssayModel:
    """Calibrated Small-N (3-10 standards) FTIR wt% assay model (LocalLabPack serializable)."""

    model_id: str
    analyte_name: str
    matrix_name: str
    method: str  # "band_ratio" | "spectral_ridge"
    n_standards: int
    created_at_utc: str
    y_min_wt_pct: float
    y_max_wt_pct: float
    loo_rmsep_wt_pct: float
    loo_r2: float
    df_residual: int
    # Spectral OOD guard subspace (mean + top SVD modes of training standards)
    wn_grid: np.ndarray
    spec_mean: np.ndarray
    spec_basis: np.ndarray
    residual_limit: float
    leverage_limit: float
    # Band-ratio specific fields
    analyte_window_cm1: tuple[float, float] | None = None
    reference_window_cm1: tuple[float, float] | None = None
    poly_degree: int = 1
    coef: np.ndarray = field(default_factory=lambda: np.zeros(2, dtype=np.float64))
    xtx_inv: np.ndarray = field(default_factory=lambda: np.eye(2, dtype=np.float64))
    x_min_feat: float = 0.0
    x_max_feat: float = 1.0
    # Spectral-ridge specific fields
    ridge_alpha: float = 0.01
    ridge_intercept: float = 0.0
    ridge_weights: np.ndarray = field(default_factory=lambda: np.zeros(0, dtype=np.float64))
    ridge_x_mean: np.ndarray = field(default_factory=lambda: np.zeros(0, dtype=np.float64))
    ridge_design_cov_inv: np.ndarray = field(default_factory=lambda: np.eye(1, dtype=np.float64))
    # Empirical ε_analyte / ε_matrix ratio diagnostic (when estimable)
    apparent_eps_ratio: float | None = None
    standard_y_values: list[float] = field(default_factory=list)
    loo_predictions: list[float] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)
    # Tournament 4B Champion fields (exact binary/stray-light rational law + hybrid small-N PI)
    band_ratio_mode: str = "linear"  # "linear" | "poly2" | "rational"
    rational_k: float = 0.0
    loo_abs_p95: float = 0.0
    spectral_preprocess: str = "corrected_l2"  # "corrected_l2" | "raw_abs" | "sg1_abs" | "snv_abs"

    def predict(
        self,
        spec: Spectrum,
        *,
        sample_name: str | None = None,
        upstream_qc_verdict: str | None = None,
        allow_extrapolation_margin_frac: float = 0.05,
    ) -> QuantitativePrediction:
        """Predict wt% with calibrated 95% CI and hard OOD / QC-FAIL safety interlock."""
        sname = sample_name or str(spec.metadata.get("sample_name") or spec.metadata.get("filename") or "sample")
        if self.method == "band_ratio":
            x_spec = _resample_roi(spec, self.wn_grid)
        else:
            x_spec = _extract_spectral_features(spec, self.wn_grid, self.spectral_preprocess)

        # Spectral OOD check: orthogonal distance from the calibration standards manifold
        dx = x_spec - self.spec_mean
        if self.spec_basis.size > 0:
            proj = self.spec_basis.T @ (self.spec_basis @ dx)
            rem = dx - proj
        else:
            rem = dx
        spec_res_ratio = float(np.linalg.norm(rem)) / max(float(np.linalg.norm(x_spec)), 1e-9)

        feat_ratio: float | None = None
        if self.method == "band_ratio":
            assert self.analyte_window_cm1 is not None and self.reference_window_cm1 is not None
            a_area, _ = _band_area(spec.wavenumbers, spec.corrected, spec.valid_mask, *self.analyte_window_cm1)
            r_area, _ = _band_area(spec.wavenumbers, spec.corrected, spec.valid_mask, *self.reference_window_cm1)
            feat_ratio = a_area / max(r_area, 1e-9)
            eff_mode = self.band_ratio_mode
            if eff_mode == "linear" and self.poly_degree >= 2 and self.coef.size == 3:
                eff_mode = "poly2"
            phi = _band_ratio_design(np.array([feat_ratio], dtype=np.float64), eff_mode, self.rational_k)[0]
            y_hat = float(phi @ self.coef)
            h0 = float(phi @ self.xtx_inv @ phi)
        else:
            xc = x_spec - self.ridge_x_mean
            y_hat = float(self.ridge_intercept + np.dot(xc, self.ridge_weights))
            if self.spec_basis.size > 0:
                sc = self.spec_basis @ dx
                h0 = float(sc @ self.ridge_design_cov_inv @ sc) + (1.0 / max(self.n_standards, 1))
            else:
                h0 = 1.0 / max(self.n_standards, 1)

        # Hybrid small-N 95% prediction interval: max(Student-t LOO-RMSEP, finite-sample LOO 95th-pct floor)
        df = max(int(self.df_residual), 1)
        t_crit = float(student_t.ppf(0.975, df=df))
        se_pred = max(self.loo_rmsep_wt_pct, 1e-4) * float(np.sqrt(1.0 + max(h0, 0.0)))
        half_w = t_crit * se_pred
        if self.loo_abs_p95 > 0.0:
            half_w = max(half_w, 1.15 * self.loo_abs_p95)

        cal_span = max(self.y_max_wt_pct - self.y_min_wt_pct, 1.0)
        extrap_pad = cal_span * float(allow_extrapolation_margin_frac)
        lo_bound = self.y_min_wt_pct - extrap_pad
        hi_bound = self.y_max_wt_pct + extrap_pad

        codes: list[str] = []
        notes: list[str] = []
        refused = False

        if upstream_qc_verdict == "FAIL_OUT_OF_SPEC":
            refused = True
            status = "REFUSED_QC_FAIL"
            codes.append("QUANT_REFUSED_QC_FAIL")
            notes.append("Quantitative wt% interlocked & refused: upstream Golden-Lot QC returned FAIL_OUT_OF_SPEC.")
        elif spec_res_ratio > self.residual_limit:
            refused = True
            status = "REFUSED_OOD_EXTRAPOLATION"
            codes.append("QUANT_REFUSED_SPECTRAL_OOD")
            notes.append(
                f"Quantitative wt% refused: spectrum is Out-of-Distribution for '{self.matrix_name}' calibration "
                f"(orthogonal residual={spec_res_ratio:.4f} > limit {self.residual_limit:.4f})."
            )
        elif y_hat < lo_bound or y_hat > hi_bound or h0 > self.leverage_limit:
            refused = True
            status = "REFUSED_OOD_EXTRAPOLATION"
            if y_hat < lo_bound or y_hat > hi_bound:
                codes.append("QUANT_REFUSED_EXTRAPOLATION")
                notes.append(
                    f"Quantitative wt% refused: raw estimate ({y_hat:.2f} wt%) lies outside calibrated range "
                    f"[{self.y_min_wt_pct:.2f}, {self.y_max_wt_pct:.2f}] wt%."
                )
            if h0 > self.leverage_limit:
                codes.append("QUANT_REFUSED_HIGH_LEVERAGE")
                notes.append(f"Leverage h0={h0:.3f} exceeds safe calibration limit ({self.leverage_limit:.3f}).")
        else:
            near_edge = (y_hat < self.y_min_wt_pct) or (y_hat > self.y_max_wt_pct) or (spec_res_ratio > 0.85 * self.residual_limit)
            status = "WARNING_NEAR_BOUNDARY" if near_edge else "CERTIFIED_IN_RANGE"
            codes.append("QUANT_WARNING_NEAR_BOUNDARY" if near_edge else "QUANT_CERTIFIED_OK")
            mode_tag = f"{self.band_ratio_mode}(k={self.rational_k:.3f})" if self.band_ratio_mode == "rational" else self.band_ratio_mode
            notes.append(
                f"Calibrated {self.analyte_name} in {self.matrix_name} [{mode_tag}]: {y_hat:.2f} +/- {half_w:.2f} wt% "
                f"(95% CI, LOO-RMSEP={self.loo_rmsep_wt_pct:.2f} wt%, n={self.n_standards} stds)."
            )

        if refused:
            return QuantitativePrediction(
                sample_name=sname,
                model_id=self.model_id,
                analyte_name=self.analyte_name,
                matrix_name=self.matrix_name,
                status=status,
                certified_wt_pct=None,
                ci95_low_wt_pct=None,
                ci95_high_wt_pct=None,
                half_width_95_wt_pct=None,
                raw_unverified_estimate_wt_pct=y_hat,
                calibration_range_wt_pct=(self.y_min_wt_pct, self.y_max_wt_pct),
                leverage_h0=h0,
                leverage_limit=self.leverage_limit,
                spectral_residual_ratio=spec_res_ratio,
                residual_limit=self.residual_limit,
                feature_ratio=feat_ratio,
                diagnostic_codes=codes,
                notes=notes,
            )

        y_clip = float(np.clip(y_hat, 0.0, 100.0))
        ci_lo = float(max(0.0, y_clip - half_w))
        ci_hi = float(min(100.0, y_clip + half_w))
        return QuantitativePrediction(
            sample_name=sname,
            model_id=self.model_id,
            analyte_name=self.analyte_name,
            matrix_name=self.matrix_name,
            status=status,
            certified_wt_pct=y_clip,
            ci95_low_wt_pct=ci_lo,
            ci95_high_wt_pct=ci_hi,
            half_width_95_wt_pct=half_w,
            raw_unverified_estimate_wt_pct=y_hat,
            calibration_range_wt_pct=(self.y_min_wt_pct, self.y_max_wt_pct),
            leverage_h0=h0,
            leverage_limit=self.leverage_limit,
            spectral_residual_ratio=spec_res_ratio,
            residual_limit=self.residual_limit,
            feature_ratio=feat_ratio,
            diagnostic_codes=codes,
            notes=notes,
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "model_id": self.model_id,
            "analyte_name": self.analyte_name,
            "matrix_name": self.matrix_name,
            "method": self.method,
            "n_standards": int(self.n_standards),
            "created_at_utc": self.created_at_utc,
            "y_min_wt_pct": float(self.y_min_wt_pct),
            "y_max_wt_pct": float(self.y_max_wt_pct),
            "loo_rmsep_wt_pct": float(self.loo_rmsep_wt_pct),
            "loo_r2": float(self.loo_r2),
            "df_residual": int(self.df_residual),
            "wn_grid": [round(float(v), 3) for v in self.wn_grid],
            "spec_mean": [round(float(v), 7) for v in self.spec_mean],
            "spec_basis": [[round(float(x), 7) for x in row] for row in self.spec_basis],
            "residual_limit": float(self.residual_limit),
            "leverage_limit": float(self.leverage_limit),
            "analyte_window_cm1": list(self.analyte_window_cm1) if self.analyte_window_cm1 else None,
            "reference_window_cm1": list(self.reference_window_cm1) if self.reference_window_cm1 else None,
            "poly_degree": int(self.poly_degree),
            "band_ratio_mode": self.band_ratio_mode,
            "rational_k": float(self.rational_k),
            "loo_abs_p95": float(self.loo_abs_p95),
            "coef": [float(v) for v in self.coef],
            "xtx_inv": [[float(x) for x in row] for row in self.xtx_inv],
            "x_min_feat": float(self.x_min_feat),
            "x_max_feat": float(self.x_max_feat),
            "ridge_alpha": float(self.ridge_alpha),
            "ridge_intercept": float(self.ridge_intercept),
            "ridge_weights": [float(v) for v in self.ridge_weights],
            "ridge_x_mean": [float(v) for v in self.ridge_x_mean],
            "ridge_design_cov_inv": [[float(x) for x in row] for row in self.ridge_design_cov_inv],
            "spectral_preprocess": self.spectral_preprocess,
            "apparent_eps_ratio": float(self.apparent_eps_ratio) if self.apparent_eps_ratio is not None else None,
            "standard_y_values": [float(v) for v in self.standard_y_values],
            "loo_predictions": [round(float(v), 4) for v in self.loo_predictions],
            "metadata": dict(self.metadata),
        }

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "QuantitativeAssayModel":
        aw = d.get("analyte_window_cm1")
        rw = d.get("reference_window_cm1")
        deg = int(d.get("poly_degree", 1))
        default_mode = "poly2" if deg >= 2 else "linear"
        return cls(
            model_id=str(d["model_id"]),
            analyte_name=str(d["analyte_name"]),
            matrix_name=str(d["matrix_name"]),
            method=str(d["method"]),
            n_standards=int(d["n_standards"]),
            created_at_utc=str(d.get("created_at_utc", "")),
            y_min_wt_pct=float(d["y_min_wt_pct"]),
            y_max_wt_pct=float(d["y_max_wt_pct"]),
            loo_rmsep_wt_pct=float(d["loo_rmsep_wt_pct"]),
            loo_r2=float(d["loo_r2"]),
            df_residual=int(d.get("df_residual", 2)),
            wn_grid=np.asarray(d["wn_grid"], dtype=np.float64),
            spec_mean=np.asarray(d["spec_mean"], dtype=np.float64),
            spec_basis=np.asarray(d["spec_basis"], dtype=np.float64) if d.get("spec_basis") else np.zeros((0, len(d["wn_grid"]))),
            residual_limit=float(d["residual_limit"]),
            leverage_limit=float(d["leverage_limit"]),
            analyte_window_cm1=(float(aw[0]), float(aw[1])) if aw else None,
            reference_window_cm1=(float(rw[0]), float(rw[1])) if rw else None,
            poly_degree=deg,
            band_ratio_mode=str(d.get("band_ratio_mode", default_mode)),
            rational_k=float(d.get("rational_k", 0.0)),
            loo_abs_p95=float(d.get("loo_abs_p95", 0.0)),
            coef=np.asarray(d.get("coef", [0.0, 1.0]), dtype=np.float64),
            xtx_inv=np.asarray(d.get("xtx_inv", [[1.0, 0.0], [0.0, 1.0]]), dtype=np.float64),
            x_min_feat=float(d.get("x_min_feat", 0.0)),
            x_max_feat=float(d.get("x_max_feat", 1.0)),
            ridge_alpha=float(d.get("ridge_alpha", 0.01)),
            ridge_intercept=float(d.get("ridge_intercept", 0.0)),
            ridge_weights=np.asarray(d.get("ridge_weights", []), dtype=np.float64),
            ridge_x_mean=np.asarray(d.get("ridge_x_mean", []), dtype=np.float64),
            ridge_design_cov_inv=np.asarray(d.get("ridge_design_cov_inv", [[1.0]]), dtype=np.float64),
            spectral_preprocess=str(d.get("spectral_preprocess", "corrected_l2")),
            apparent_eps_ratio=float(d["apparent_eps_ratio"]) if d.get("apparent_eps_ratio") is not None else None,
            standard_y_values=[float(v) for v in d.get("standard_y_values", [])],
            loo_predictions=[float(v) for v in d.get("loo_predictions", [])],
            metadata=dict(d.get("metadata", {})),
        )


def calibrate_quantitative_assay(
    standards: Sequence[Spectrum],
    concentrations_wt_pct: Sequence[float],
    *,
    model_id: str,
    analyte_name: str,
    matrix_name: str,
    analyte_window_cm1: tuple[float, float] | None = None,
    reference_window_cm1: tuple[float, float] | None = None,
    method: str = "auto",
    poly_degree: int = 1,
    allow_nonlinear_auto_loo: bool = True,
    roi_window_cm1: tuple[float, float] = (650.0, 3600.0),
    grid_points: int = 600,
    metadata: dict[str, Any] | None = None,
) -> QuantitativeAssayModel:
    """Calibrate a Small-N (3-10 standards) wt% assay model with Physics-Rational Auto-LOO & OOD guard."""
    n = len(standards)
    if n < 3 or n != len(concentrations_wt_pct):
        raise ValueError(f"Need >= 3 standards with matching concentration labels; got {n} vs {len(concentrations_wt_pct)}.")
    y = np.asarray(concentrations_wt_pct, dtype=np.float64)
    if float(np.std(y)) < 1e-6:
        raise ValueError("Calibration standards must span at least two distinct wt% concentrations.")

    lo_w = max(roi_window_cm1[0], max(float(np.min(s.wavenumbers)) for s in standards))
    hi_w = min(roi_window_cm1[1], min(float(np.max(s.wavenumbers)) for s in standards))
    wn_grid = np.linspace(lo_w, hi_w, int(grid_points), dtype=np.float64)
    X_spec = np.vstack([_resample_roi(s, wn_grid) for s in standards])

    # Build spectral OOD manifold (mean + top k<=min(3, n-1) SVD modes) & LOO residual limit
    spec_mean = np.mean(X_spec, axis=0)
    Xc = X_spec - spec_mean[None, :]
    _, _, Vt = np.linalg.svd(Xc, full_matrices=False)
    k_ood = min(3, max(1, n - 1), Vt.shape[0])
    spec_basis = Vt[:k_ood].copy()

    loo_ood_res: list[float] = []
    for i in range(n):
        tr = np.ones(n, dtype=bool)
        tr[i] = False
        mu_i = np.mean(X_spec[tr], axis=0)
        _, _, Vt_i = np.linalg.svd(X_spec[tr] - mu_i[None, :], full_matrices=False)
        bi = Vt_i[: min(k_ood, Vt_i.shape[0])]
        dxi = X_spec[i] - mu_i
        rem_i = dxi - bi.T @ (bi @ dxi)
        loo_ood_res.append(float(np.linalg.norm(rem_i)) / max(float(np.linalg.norm(X_spec[i])), 1e-9))
    res_limit = float(max(max(loo_ood_res) * 2.5, 0.14))

    use_method = method
    if use_method == "auto":
        use_method = "band_ratio" if (analyte_window_cm1 is not None and reference_window_cm1 is not None) else "spectral_ridge"

    apparent_eps: float | None = None

    if use_method == "band_ratio":
        if analyte_window_cm1 is None or reference_window_cm1 is None:
            raise ValueError("band_ratio calibration requires analyte_window_cm1 and reference_window_cm1.")
        feats = np.array([
            _band_area(s.wavenumbers, s.corrected, s.valid_mask, *analyte_window_cm1)[0]
            / max(_band_area(s.wavenumbers, s.corrected, s.valid_mask, *reference_window_cm1)[0], 1e-9)
            for s in standards
        ], dtype=np.float64)

        def _fit_candidate(kind: str, k_param: float = 0.0) -> tuple[float, np.ndarray, np.ndarray, int, np.ndarray]:
            Phi = _band_ratio_design(feats, kind, k_param)
            p_dim = Phi.shape[1]
            reg = np.diag([1e-9] * p_dim)
            loo_p = np.zeros(n, dtype=np.float64)
            for i in range(n):
                tr = np.ones(n, dtype=bool)
                tr[i] = False
                P_tr = Phi[tr]
                c_tr = np.linalg.solve(P_tr.T @ P_tr + reg, P_tr.T @ y[tr])
                loo_p[i] = float(Phi[i] @ c_tr)
            xtx_inv = np.linalg.inv(Phi.T @ Phi + reg)
            coef = xtx_inv @ (Phi.T @ y)
            rmsep_v = float(np.sqrt(np.mean((y - loo_p) ** 2)))
            df_v = max(n - p_dim - (1 if kind == "rational" else 0), 1)
            return rmsep_v, coef, xtx_inv, df_v, loo_p

        if not allow_nonlinear_auto_loo:
            init_kind = "poly2" if (poly_degree >= 2 and n >= 5) else "linear"
            rmsep, coef, xtx_inv, df_res, loo_arr = _fit_candidate(init_kind, 0.0)
            chosen_mode, chosen_k = init_kind, 0.0
        else:
            # Tournament 4B Champion (OptB_PhysicsRational_AutoLOO):
            # Start with linear Beer-Lambert; upgrade to exact binary/stray-light rational law
            # w = c0 + c1 * R / (1 + k*R) or monotone poly2 ONLY if LOO-RMSEP drops by >= 15%!
            r_lin, c_lin, inv_lin, df_lin, loo_lin = _fit_candidate("linear", 0.0)
            best = ("linear", 0.0, r_lin, c_lin, inv_lin, df_lin, loo_lin)

            if n >= 4:
                x_max = max(float(np.max(feats)), 1e-6)
                # k > 0 models exact binary dilution (1-w) in reference denominator;
                # k < 0 (safe bound 1 + k*x_max >= 0.22) models convex stray-light saturation inversion.
                k_grid = np.linspace(-0.78 / x_max, 2.50 / x_max, 45)
                best_rat = None
                for kv in k_grid:
                    rr, cr, invr, dfr, loor = _fit_candidate("rational", float(kv))
                    if cr[1] <= 0.0:
                        continue
                    if best_rat is None or rr < best_rat[2]:
                        best_rat = ("rational", float(kv), rr, cr, invr, dfr, loor)
                if best_rat is not None and best_rat[2] < best[2] * 0.85:
                    best = best_rat

            if n >= 5 and (poly_degree >= 2 or allow_nonlinear_auto_loo):
                r_p2, c_p2, inv_p2, df_p2, loo_p2 = _fit_candidate("poly2", 0.0)
                if r_p2 < best[2] * 0.85:
                    g_chk = np.linspace(float(np.min(feats)), float(np.max(feats)), 25)
                    deriv = c_p2[1] + 2.0 * c_p2[2] * g_chk
                    if np.all(deriv >= -1e-6):
                        best = ("poly2", 0.0, r_p2, c_p2, inv_p2, df_p2, loo_p2)

            chosen_mode, chosen_k, rmsep, coef, xtx_inv, df_res, loo_arr = best

        pos_m = (y > 1.0) & (y < 99.0) & (feats > 1e-5)
        if int(np.sum(pos_m)) >= 2:
            apparent_eps = float(np.median(feats[pos_m] * (100.0 - y[pos_m]) / y[pos_m]))

        p_eff = coef.size
        lev_limit = float(max(3.0 * p_eff / max(n, 1), 1.35))
        ss_tot = float(np.sum((y - np.mean(y)) ** 2))
        loo_r2 = float(1.0 - np.sum((y - loo_arr) ** 2) / max(ss_tot, 1e-12))
        loo_abs_p95 = float(np.percentile(np.abs(y - loo_arr), 95))

        meta_out = dict(metadata or {})
        meta_out["calibration_selector"] = "OptB_PhysicsRational_AutoLOO" if allow_nonlinear_auto_loo else "fixed"
        meta_out["selected_band_ratio_mode"] = chosen_mode

        return QuantitativeAssayModel(
            model_id=model_id,
            analyte_name=analyte_name,
            matrix_name=matrix_name,
            method="band_ratio",
            n_standards=n,
            created_at_utc=datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            y_min_wt_pct=float(np.min(y)),
            y_max_wt_pct=float(np.max(y)),
            loo_rmsep_wt_pct=rmsep,
            loo_r2=loo_r2,
            df_residual=df_res,
            wn_grid=wn_grid,
            spec_mean=spec_mean,
            spec_basis=spec_basis,
            residual_limit=res_limit,
            leverage_limit=lev_limit,
            analyte_window_cm1=analyte_window_cm1,
            reference_window_cm1=reference_window_cm1,
            poly_degree=2 if chosen_mode == "poly2" else 1,
            band_ratio_mode=chosen_mode,
            rational_k=chosen_k,
            loo_abs_p95=loo_abs_p95,
            coef=coef,
            xtx_inv=xtx_inv,
            x_min_feat=float(np.min(feats)),
            x_max_feat=float(np.max(feats)),
            apparent_eps_ratio=apparent_eps,
            standard_y_values=[float(v) for v in y],
            loo_predictions=[float(v) for v in loo_arr],
            metadata=meta_out,
        )

    # Full-spectrum / ROI Ridge regression with native ROI grid preservation and exact SVD LOO-CV
    wn0 = standards[0].wavenumbers.astype(np.float64, copy=False)
    if wn0[0] > wn0[-1]:
        wn0 = wn0[::-1]
    wn_native_roi = wn0[(wn0 >= lo_w) & (wn0 <= hi_w)]
    if 10 <= wn_native_roi.size <= max(int(grid_points), 1200):
        ridge_grid = wn_native_roi.copy()
    else:
        ridge_grid = wn_grid

    candidate_modes = ("raw_abs", "sg1_abs", "snv_abs", "corrected_l2")
    best_pack = None
    for prep_mode in candidate_modes:
        X_cand = np.vstack([_extract_spectral_features(s, ridge_grid, prep_mode) for s in standards])
        r_m, alp_m, ym_m, w_m, xm_m, loo_m = _fit_ridge_svd_loo(X_cand, y)
        if best_pack is None or r_m < best_pack[0]:
            best_pack = (r_m, alp_m, ym_m, w_m, xm_m, loo_m, prep_mode, X_cand)

    assert best_pack is not None
    best_rmsep, best_alpha, ym_f, w_f, xm_f, loo_arr, chosen_prep, X_best = best_pack

    # Build OOD subspace in the selected feature representation
    spec_mean_r = np.mean(X_best, axis=0)
    Xc_r = X_best - spec_mean_r[None, :]
    _, _, Vt_r = np.linalg.svd(Xc_r, full_matrices=False)
    k_ood_r = min(3, max(1, n - 1), Vt_r.shape[0])
    spec_basis_r = Vt_r[:k_ood_r].copy()
    loo_ood_r: list[float] = []
    for i in range(n):
        tr = np.ones(n, dtype=bool)
        tr[i] = False
        mu_i = np.mean(X_best[tr], axis=0)
        _, _, Vt_i = np.linalg.svd(X_best[tr] - mu_i[None, :], full_matrices=False)
        bi = Vt_i[: min(k_ood_r, Vt_i.shape[0])]
        dxi = X_best[i] - mu_i
        rem_i = dxi - bi.T @ (bi @ dxi)
        loo_ood_r.append(float(np.linalg.norm(rem_i)) / max(float(np.linalg.norm(X_best[i])), 1e-9))
    res_limit_r = float(max(max(loo_ood_r) * 2.5, 0.14))

    scores_all = Xc_r @ spec_basis_r.T
    gram_s = scores_all.T @ scores_all
    reg_s = max(1e-4, 1e-3 * float(np.trace(gram_s)) / max(spec_basis_r.shape[0], 1))
    cov_s = gram_s + reg_s * np.eye(spec_basis_r.shape[0])
    cov_s_inv = np.linalg.inv(cov_s)
    df_res = max(n - min(2, n - 1), 1)
    lev_limit = float(max(3.0 * (spec_basis_r.shape[0] + 1) / max(n, 1), 1.6))
    ss_tot = float(np.sum((y - np.mean(y)) ** 2))
    loo_r2 = float(1.0 - np.sum((y - loo_arr) ** 2) / max(ss_tot, 1e-12))
    loo_abs_p95 = float(np.percentile(np.abs(y - loo_arr), 95))
    meta_out_r = dict(metadata or {})
    meta_out_r["spectral_preprocess"] = chosen_prep

    return QuantitativeAssayModel(
        model_id=model_id,
        analyte_name=analyte_name,
        matrix_name=matrix_name,
        method="spectral_ridge",
        n_standards=n,
        created_at_utc=datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        y_min_wt_pct=float(np.min(y)),
        y_max_wt_pct=float(np.max(y)),
        loo_rmsep_wt_pct=best_rmsep,
        loo_r2=loo_r2,
        df_residual=df_res,
        wn_grid=ridge_grid,
        spec_mean=spec_mean_r,
        spec_basis=spec_basis_r,
        residual_limit=res_limit_r,
        leverage_limit=lev_limit,
        ridge_alpha=best_alpha,
        ridge_intercept=ym_f,
        ridge_weights=w_f,
        ridge_x_mean=xm_f,
        ridge_design_cov_inv=cov_s_inv,
        loo_abs_p95=loo_abs_p95,
        spectral_preprocess=chosen_prep,
        standard_y_values=[float(v) for v in y],
        loo_predictions=[float(v) for v in loo_arr],
        metadata=meta_out_r,
    )


# =============================================================================
# 2. STANDARDIZED MATRIX-AWARE INDUSTRIAL PROCESS GAUGES (TOURNAMENT 4A CHAMPION)
# =============================================================================

@dataclass
class ProcessGaugeReading:
    """One dimensionless, physically defined industrial process gauge reading."""

    gauge_id: str
    category: str  # "cure" | "aging" | "crystallinity"
    name: str
    applicable: bool
    value: float | None
    unit: str
    target_band_cm1: str
    reference_band_cm1: str
    status: str  # "NOT_VALIDATED" | "NOMINAL" | "UNDER_CURED" | "CURED" | "AGED_OXIDIZED" | "HYDROLYZED" | "HIGH_CRYSTALLINITY" | "LOW_CRYSTALLINITY" | "NOT_APPLICABLE"
    calibrated: bool
    diagnostic_code: str
    interpretation: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "gauge_id": self.gauge_id,
            "category": self.category,
            "name": self.name,
            "applicable": self.applicable,
            "value": round(self.value, 4) if self.value is not None else None,
            "unit": self.unit,
            "target_band_cm1": self.target_band_cm1,
            "reference_band_cm1": self.reference_band_cm1,
            "status": self.status,
            "calibrated": self.calibrated,
            "diagnostic_code": self.diagnostic_code,
            "interpretation": self.interpretation,
        }


@dataclass
class ProcessGaugeSuiteReport:
    """Collection of material-relevant industrial process gauges for one spectrum."""

    sample_name: str
    material_hint: str
    applicable_gauges: list[ProcessGaugeReading]
    all_gauges: list[ProcessGaugeReading]

    def to_dict(self) -> dict[str, Any]:
        return {
            "sample_name": self.sample_name,
            "material_hint": self.material_hint,
            "applicable_gauges": [g.to_dict() for g in self.applicable_gauges],
            "all_gauges": [g.to_dict() for g in self.all_gauges],
        }


@dataclass(frozen=True)
class GaugeValidationRecord(dict):
    """Authoritative empirical validation record for one industrial process gauge.

    Subclasses ``dict`` (read-only) so callers can inspect either dataclass attributes
    (``rec.validated``, ``rec.data_sources``, ``rec.measured_metrics``, ``rec.limitation_note``)
    or dictionary keys (``rec["validated"]``, ``rec.get("data_sources")``).
    """

    gauge_id: str
    validated: bool
    data_sources: tuple[str, ...]
    measured_metrics: str
    limitation_note: str

    def __post_init__(self) -> None:
        dict.__init__(
            self,
            gauge_id=self.gauge_id,
            validated=self.validated,
            data_sources=self.data_sources,
            measured_metrics=self.measured_metrics,
            limitation_note=self.limitation_note,
        )

    def __hash__(self) -> int:
        return hash((self.gauge_id, self.validated, self.data_sources, self.measured_metrics, self.limitation_note))

    def _immutable(self, *args: Any, **kwargs: Any) -> Any:
        raise TypeError("GaugeValidationRecord is immutable")

    __setitem__ = _immutable
    __delitem__ = _immutable
    pop = _immutable
    popitem = _immutable
    clear = _immutable
    update = _immutable
    setdefault = _immutable


# Single authoritative validation registry for all industrial process gauges emitted by
# compute_industrial_process_gauges(). A gauge MUST remain validated=False until independent
# multi-lab held-out verification certifies all accuracy and non-applicable leak gates.
GAUGE_VALIDATION_REGISTRY: dict[str, GaugeValidationRecord] = {
    "carbonyl_oxidation_index": GaugeValidationRecord(
        gauge_id="carbonyl_oxidation_index",
        validated=False,
        data_sources=(
            "z14591484 (Latvia UV PE+PP)",
            "z18946029 (Poznan Thermal LDPE)",
            "z7920327 (NIVA PE+PP UV-B)",
            "z14417456 (Augsburg PE UV/abr)",
        ),
        measured_metrics=(
            "DEV plain SAUB (1550–1850 / 1400–1500 cm^-1): Latvia |rho|=0.9600 (ErrRatio=1.000), "
            "Poznan |rho|=0.9418 (ErrRatio=1.065 vs Anisko 1600–1850), NIVA PE |rho|=1.0000 (ErrRatio=1.000), "
            "NIVA PP |rho|=0.8571 (ErrRatio=1.000), Augsburg UV |rho|=0.4273 (ErrRatio=1.000), "
            "Augsburg Author CI |rho|=0.8235 (ErrRatio=0.996); "
            "R2 held-out: Nanjing WPC |rho|=0.6250–0.6798 (ErrRatio=1.000), Budhiraja PE |rho|=0.3941 (ErrRatio=1.000), "
            "HO2-LEAK 6-lab 0/1816 (0.00%)."
        ),
        limitation_note=(
            "Chỉ áp dụng cho polyolefin không chứa carbonyl tự nhiên; "
            "giá trị CI phụ thuộc độ sâu xuyên bề mặt ATR và mức nền vùng 1550–1850 cm^-1."
        ),
    ),
    "uv_acrylate_cc_ratio": GaugeValidationRecord(
        gauge_id="uv_acrylate_cc_ratio",
        validated=False,
        data_sources=(
            "z5800056 (Torino/ICGM Cardanol Methacrylate UV)",
            "z14723415 (UMCS Lublin 6 formulations binary)",
        ),
        measured_metrics=(
            "DEV z5800056 |rho|=1.0000, ErrRatio=0.975 (n=107, 10 chuỗi); "
            "DEV z14723415 định hướng nhị phân 6/6; thiếu dữ liệu held-out liên tục do tệp DSC .ngb-sd7 độc quyền."
        ),
        limitation_note=(
            "Thiếu dữ liệu held-out liên tục độc lập (DSC .ngb-sd7 độc quyền); "
            "cần đối chiếu trực tiếp với mẫu chuẩn chưa phản ứng của cùng hệ nhựa."
        ),
    ),
    "uv_acrylate_conversion": GaugeValidationRecord(
        gauge_id="uv_acrylate_conversion",
        validated=False,
        data_sources=(
            "z5800056 (Torino/ICGM Cardanol Methacrylate UV)",
            "z14723415 (UMCS Lublin 6 formulations binary)",
        ),
        measured_metrics=(
            "DEV z5800056 |rho|=1.0000, ErrRatio=0.975 (n=107, 10 chuỗi); "
            "DEV z14723415 định hướng nhị phân 6/6; thiếu dữ liệu held-out liên tục do tệp DSC .ngb-sd7 độc quyền."
        ),
        limitation_note=(
            "Thiếu dữ liệu held-out liên tục độc lập (DSC .ngb-sd7 độc quyền); "
            "độ chuyển hóa phụ thuộc trực tiếp vào mẫu chuẩn R0 của chính công thức."
        ),
    ),
    "epoxy_oxirane_ratio": GaugeValidationRecord(
        gauge_id="epoxy_oxirane_ratio",
        validated=False,
        data_sources=(),
        measured_metrics="Chưa kiểm chứng trên dữ liệu thật (chưa có bộ chuẩn định lượng epoxy ATR-FTIR đa điểm công khai).",
        limitation_note="Chưa kiểm chứng trên dữ liệu thật; tỷ số A915/A_phenyl chịu ảnh hưởng nền phụ gia và hệ nhựa.",
    ),
    "epoxy_cure_conversion": GaugeValidationRecord(
        gauge_id="epoxy_cure_conversion",
        validated=False,
        data_sources=(),
        measured_metrics="Chưa kiểm chứng trên dữ liệu thật (chưa có bộ chuẩn định lượng epoxy ATR-FTIR đa điểm công khai).",
        limitation_note="Chưa kiểm chứng trên dữ liệu thật; cần mẫu chuẩn R0 cùng công thức và đối chứng DSC/chuẩn độ.",
    ),
    "pu_residual_nco": GaugeValidationRecord(
        gauge_id="pu_residual_nco",
        validated=False,
        data_sources=(),
        measured_metrics="Chưa kiểm chứng trên dữ liệu thật (chưa có chuỗi định lượng -NCO công khai đa điểm).",
        limitation_note="Chưa kiểm chứng trên dữ liệu thật; vùng 2270 cm^-1 có thể bị suy giảm tín hiệu trên ATR kim cương hoặc nhiễu CO2.",
    ),
    "pu_hbond_index": GaugeValidationRecord(
        gauge_id="pu_hbond_index",
        validated=False,
        data_sources=(),
        measured_metrics="Chưa kiểm chứng trên dữ liệu thật (chưa có đối chứng tách pha vi mô độc lập).",
        limitation_note="Chưa kiểm chứng trên dữ liệu thật; tỷ số C=O liên kết hydro/tự do nhạy với nhiệt độ và lịch sử nhiệt.",
    ),
    "silicone_sih_cure": GaugeValidationRecord(
        gauge_id="silicone_sih_cure",
        validated=False,
        data_sources=("z12667603 (UCSB/Dow Silicone N=3 preliminary)",),
        measured_metrics=(
            "Chỉ có 3 phổ sơ bộ z12667603 (transmission: 0.0017 / 0.0965 / 0.0014), "
            "chưa kiểm chứng trên chuỗi đa điểm hoặc held-out."
        ),
        limitation_note=(
            "Chỉ có 3 phổ sơ bộ, chưa kiểm chứng trên chuỗi đa điểm/held-out; "
            "tự động từ chối vùng mù ATR kim cương 1900–2235 cm^-1 (cần ATR Ge/ZnSe hoặc truyền qua)."
        ),
    ),
    "hydroxyl_hydrolysis_index": GaugeValidationRecord(
        gauge_id="hydroxyl_hydrolysis_index",
        validated=False,
        data_sources=(),
        measured_metrics="Chưa kiểm chứng định lượng trên dữ liệu thật (chưa có chuỗi thủy phân công khai kèm chuẩn độ -OH/GPC).",
        limitation_note="Chưa kiểm chứng định lượng trên dữ liệu thật; dải 3150–3600 cm^-1 nhạy mạnh với ẩm bề mặt và nhóm -OH/-NH ngoại lai.",
    ),
    "crystallinity_pe": GaugeValidationRecord(
        gauge_id="crystallinity_pe",
        validated=False,
        data_sources=(
            "z14591484 (Latvia PE vs DSC)",
            "z18946029 (Poznan LDPE vs DSC)",
            "mds2-3035 (NIST PE vs DSC)",
            "z25221613 (Pamukkale LDPE vs DSC)",
        ),
        measured_metrics=(
            "Cả Zerbi I730/I720 lẫn Axiom đều không đạt |rho| >= 0.90 so với DSC ở cả 4 phòng lab: "
            "Latvia rho=-0.1469 (BL -0.4056), Poznan rho=-0.4912 (BL -0.4597), "
            "NIST rho=+0.2330 (BL +0.1490), Pamukkale rho=+0.1515 (BL +0.3212)."
        ),
        limitation_note=(
            "Giới hạn vật lý: ATR chỉ đo lớp bề mặt ~1–2 µm so với nhiệt chảy khối DSC; "
            "kết tinh hóa học khi lão hóa, phụ gia và deuter hóa chọn lọc làm tỷ số 730/720 cm^-1 không theo sát DSC khối."
        ),
    ),
    "crystallinity_pp": GaugeValidationRecord(
        gauge_id="crystallinity_pp",
        validated=False,
        data_sources=(
            "z14591484 (Latvia PP vs DSC)",
            "z17533338 (FTPO PP/CF vs DSC)",
        ),
        measured_metrics=(
            "Cả Luongo A998/A973 lẫn Axiom đều không đạt |rho| >= 0.90 so với DSC ở cả 2 phòng lab: "
            "Latvia rho=-0.8333 (BL -0.8571), FTPO rho=+0.0857 (BL +0.0857)."
        ),
        limitation_note=(
            "Giới hạn vật lý: ATR chỉ đo bề mặt ~1–2 µm so với nhiệt chảy khối DSC "
            "và biên độ kết tinh hẹp làm A998/A973 không tương quan tin cậy với DSC khối."
        ),
    ),
    "crystallinity_pet": GaugeValidationRecord(
        gauge_id="crystallinity_pet",
        validated=False,
        data_sources=(),
        measured_metrics="Chưa kiểm chứng trên dữ liệu thật (chưa có bộ dữ liệu PET ATR-FTIR + DSC đa điểm công khai).",
        limitation_note="Chưa kiểm chứng trên dữ liệu thật; tỷ số đồng phân 1340/1370 cm^-1 phụ thuộc định hướng kéo dãn và lớp bề mặt ATR.",
    ),
    "crystallinity_pa": GaugeValidationRecord(
        gauge_id="crystallinity_pa",
        validated=False,
        data_sources=(),
        measured_metrics="Chưa kiểm chứng trên dữ liệu thật (chưa có bộ dữ liệu polyamide ATR-FTIR + DSC đa điểm công khai).",
        limitation_note="Chưa kiểm chứng trên dữ liệu thật; tỷ số pha alpha 1201/1540 cm^-1 nhạy với ẩm hấp phụ và pha gamma.",
    ),
    "crystallinity_ptfe": GaugeValidationRecord(
        gauge_id="crystallinity_ptfe",
        validated=False,
        data_sources=(),
        measured_metrics="Chưa kiểm chứng trên dữ liệu thật (chưa có bộ dữ liệu PTFE ATR-FTIR + DSC đa điểm công khai).",
        limitation_note="Chưa kiểm chứng trên dữ liệu thật; tỷ số dải 778/1150 cm^-1 phụ thuộc độ dày lớp đo và độ sâu xuyên ATR.",
    ),
}


UNVALIDATED_GAUGE_PREFIX = "Chưa kiểm chứng"
UNVALIDATED_GAUGE_REFERENCE_NOTE = (
    "trị số chỉ để tham khảo khi so với mẫu chuẩn của chính xưởng, không dùng để kết luận phân loại."
)


def is_gauge_validated(gauge_id: str) -> bool:
    """Return True iff gauge_id is certified validated=True in GAUGE_VALIDATION_REGISTRY."""
    entry = GAUGE_VALIDATION_REGISTRY.get(gauge_id)
    return bool(entry is not None and entry.validated)


def format_unvalidated_gauge_warning(
    gauge_id: str,
    measurement_text: str,
    *,
    include_limitation: bool = False,
) -> str:
    """Format any cure/aging/crystallinity message through the single GAUGE_VALIDATION_REGISTRY contract.

    Used uniformly across quant_assay, axioms, forensics, cli, lab_tools, report_8d, and UI payloads
    so no surface can emit an unvalidated pass/fail conclusion without the 'Chưa kiểm chứng' warning.
    """
    if is_gauge_validated(gauge_id):
        return measurement_text
    entry = GAUGE_VALIDATION_REGISTRY.get(gauge_id)
    base = f"{UNVALIDATED_GAUGE_PREFIX} — {measurement_text}; {UNVALIDATED_GAUGE_REFERENCE_NOTE}"
    if include_limitation:
        limitation = (
            entry.limitation_note
            if entry is not None
            else "Chỉ số chưa có hồ sơ kiểm chứng trong GAUGE_VALIDATION_REGISTRY."
        )
        return f"{base} {limitation}"
    return base


def _apply_validation_guard(
    reading: ProcessGaugeReading,
    *,
    raw_measurement: str | None = None,
) -> ProcessGaugeReading:
    """Enforce GAUGE_VALIDATION_REGISTRY safety contract on every emitted gauge reading.

    - Non-applicable readings keep their existing NOT_APPLICABLE / GAUGE_SILICONE_SIH_MASKED status.
    - Applicable readings whose registry entry has validated=False (or missing) are downgraded to
      status='NOT_VALIDATED', diagnostic_code='GAUGE_NOT_VALIDATED', with a strictly raw-measurement
      reference-only interpretation starting with 'Chưa kiểm chứng — ' and ZERO pass/fail verdicts.
    """
    if not reading.applicable:
        return reading

    if is_gauge_validated(reading.gauge_id):
        return reading

    if raw_measurement:
        meas = raw_measurement
    elif reading.value is not None:
        if reading.unit == "%":
            meas = f"{reading.name}: {reading.value:.1f}% ({reading.target_band_cm1} / {reading.reference_band_cm1})"
        else:
            meas = f"{reading.name}: {reading.value:.4f} {reading.unit} ({reading.target_band_cm1} / {reading.reference_band_cm1})"
    else:
        meas = f"{reading.name} ({reading.target_band_cm1} / {reading.reference_band_cm1})"

    interp = format_unvalidated_gauge_warning(
        reading.gauge_id,
        meas,
        include_limitation=True,
    )
    return ProcessGaugeReading(
        gauge_id=reading.gauge_id,
        category=reading.category,
        name=reading.name,
        applicable=reading.applicable,
        value=reading.value,
        unit=reading.unit,
        target_band_cm1=reading.target_band_cm1,
        reference_band_cm1=reading.reference_band_cm1,
        status="NOT_VALIDATED",
        calibrated=reading.calibrated,
        diagnostic_code="GAUGE_NOT_VALIDATED",
        interpretation=interp,
    )


_CI_ALLOWED_TOKS = frozenset({
    "pe", "hdpe", "ldpe", "lldpe", "polyethylene", "pp", "polypropylene", "polyolefin",
    "ps", "polystyrene", "styrenic", "epdm", "sbr", "sbs", "nbr", "abs", "san",
    "elastomer", "diene", "pvc", "rigid", "rubber", "pib", "butyl",
})

_CI_BLOCKED_TOKS = frozenset({
    "pet", "pbt", "pen", "par", "lcp", "pmma", "pc", "polycarbonate", "polyester", "acrylate", "acrylic",
    "methacrylate", "pu", "polyurethane", "urethane", "tpu", "pa", "pa6", "pa66", "pa12", "nylon", "polyamide",
    "eva", "pvac", "pla", "pva", "pvoh", "alkyd", "polyimide", "pi", "pei", "phthalate", "plasticizer",
    "plasticized", "phenolic", "ppo", "epoxy", "carboxylate", "stearate", "soap", "lipid", "oil", "wax", "fat", "resin",
    "cellulose", "starch", "sugar", "protein", "melamine", "urea", "silicone", "pdms", "inorganic", "silicate", "carbonate",
    "caco3", "alumina", "hydroxide", "ptfe", "pvdf", "fkm", "fluoropolymer", "polysulfone", "psu", "pes", "peek",
})

_HI_ALLOWED_TOKS = frozenset({
    "pe", "hdpe", "ldpe", "lldpe", "polyethylene", "pp", "polypropylene", "ipp", "polyolefin",
    "pet", "pbt", "pen", "polyester", "pla", "pcl", "pga",
    "pc", "polycarbonate", "pmma", "acrylic", "acrylate", "methacrylate",
    "ps", "polystyrene", "styrenic", "abs", "san",
    "pvc", "vinyl", "eva", "pvac", "vinylester", "pom", "acetal",
    "epdm", "sbr", "sbs", "nbr", "rubber", "diene", "elastomer", "pib", "butyl",
    "pan", "polyacrylonitrile",
})

_HI_NATIVE_OH_NH_BLOCKED = frozenset({
    "pa", "pa6", "pa66", "pa12", "nylon", "polyamide", "pu", "polyurethane", "urethane", "tpu",
    "pva", "pvoh", "pvb", "peg", "peo", "glycol", "polyether",
    "cellulose", "paper", "fiber", "starch", "sugar", "carbohydrate", "cotton", "linen", "wood", "lignin",
    "wax", "fat", "resin", "lipid", "oil",
    "phenolic", "ppo", "epoxy", "dgeba", "protein", "biological", "silk", "wool", "keratin", "chitin", "melamine", "urea",
    "hydroxide", "ath", "alumina", "inorganic", "mineral", "oxide", "silicate", "silica", "quartz", "talc", "kaolinite", "clay",
    "mica", "feldspar", "opal", "corundum", "hematite", "goethite", "rutile", "glass", "ceramic",
    "carbonate", "caco3", "calcite", "aragonite", "dolomite", "magnesite",
    "sulfate", "gypsum", "barite", "anhydrite", "phosphate", "fluorite", "sulfur", "salt", "metal",
    "unknown", "nonpolymer", "ood",
    "ptfe", "fep", "pvdf", "fkm", "fluoro", "fluoropolymer", "polyimide", "pi", "pei", "lcp", "polysulfone", "psu", "pes", "peek",
    "silicone", "pdms", "siloxane",
})


def _has_positive_polyolefin_fingerprint(
    wn: np.ndarray,
    y: np.ndarray,
    valid: np.ndarray,
    y_max: float,
    *,
    max_oh_ratio: float = 0.25,
) -> tuple[bool, str]:
    """Positive vibrational-spectroscopy detector for polyethylene (PE) or isotactic polypropylene (iPP).

    Built strictly from group-frequency vibrational physics (zero material-name rules) so auto-mode
    aging gauges (CI and HI) fire ONLY when positive polyolefin backbone bands are present and
    ester-wax / triglyceride / terpene-resin / aromatic / mineral interfering modes are absent.

    Returns ``(is_polyolefin, matched_class)`` where ``matched_class`` is ``"PE"``, ``"iPP"``, or ``""``.
    """
    if y_max <= 1e-6:
        return False, ""
    yn = y / y_max

    def _mx(lo: float, hi: float) -> float:
        m = valid & (wn >= lo) & (wn <= hi)
        return float(np.max(yn[m])) if np.any(m) else 0.0

    def _bh(lo: float, hi: float) -> float:
        _, h = _band_area(wn, yn, valid, lo, hi)
        return float(h)

    def _pk(lo: float, hi: float) -> float:
        m = valid & (wn >= lo) & (wn <= hi)
        return float(wn[m][int(np.argmax(yn[m]))]) if np.any(m) else 0.0

    # Aliphatic C-H stretching (CH3 asym 2955, CH2 asym 2918, CH3 sym 2870, CH2 sym 2850) & bending (1465, 1376)
    y2955 = _mx(2945.0, 2970.0)
    y2918 = _mx(2905.0, 2932.0)
    y2850 = _mx(2838.0, 2862.0)
    y2870 = _mx(2862.0, 2882.0)
    y1465 = _mx(1445.0, 1482.0)
    h1465 = _bh(1435.0, 1485.0)
    y1376 = _mx(1365.0, 1388.0)
    h1376 = _bh(1355.0, 1398.0)

    # Shared non-polyolefin functional-group vetoes:
    # - Inorganic carbonate matrix (broad 1415 cm^-1 CO3^2- dominating CH2 1465 cm^-1; preserves minor CaCO3 filler)
    # - Amide II (1515-1565 cm^-1), carboxylate/soap (1525-1595 cm^-1)
    # - Localized aromatic/olefinic/terpene C=C stretch (1580-1665 cm^-1)
    # - Native -OH/-NH stretch (3150-3600 cm^-1), carboxylic acid dimer O-H oop (915-965 cm^-1)
    # - Native carbonyl matrix (h_co >= 0.45 * y_max)
    h_oh = _bh(3150.0, 3600.0)
    h_am2 = _bh(1515.0, 1565.0)
    h_ar_cc = _bh(1580.0, 1665.0)
    h_carb875 = _bh(855.0, 892.0)
    y1415 = _mx(1390.0, 1435.0)
    is_inorganic_carbonate = (y1415 > 1.15 * max(y1465, 1e-6) and y1415 >= 0.15) or (
        h_carb875 >= 0.25 and y1415 >= 0.70 * max(y1465, 1e-6)
    )
    h_co = _bh(1685.0, 1765.0)
    pk_co = _pk(1685.0, 1765.0)
    y1735 = _mx(1728.0, 1758.0)
    y1715 = _mx(1700.0, 1726.0)
    h1165_est = _bh(1145.0, 1195.0)
    h1240_est = _bh(1205.0, 1280.0)
    h1000_1135 = _bh(1000.0, 1135.0)
    h_acid940 = _bh(915.0, 965.0)
    h_coo_soap = _bh(1525.0, 1595.0)

    if (
        is_inorganic_carbonate
        or h_am2 >= 0.10
        or h_ar_cc >= 0.065
        or h_oh >= max_oh_ratio
        or h_coo_soap >= 0.15
        or h_acid940 >= 0.12
        or h_co >= 0.45
    ):
        return False, ""

    # --- Positive Detector A: Polyethylene (PE: HDPE / LDPE / LLDPE) ---
    # Requires CH2 stretching doublet (2918 & 2850) dominating CH3 (2955), CH2 scissor (1462-1473),
    # weak CH3 umbrella bend (1376), mandatory long-chain (CH2)_n rocking (710-740 when covered),
    # and absence of aliphatic ester-wax / triglyceride / acetate C=O (1726-1760) + C-O-C (1145-1280).
    has_720_coverage = bool(np.any(valid & (wn <= 705.0)))
    y720 = _mx(710.0, 740.0)
    h720 = _bh(700.0, 750.0)
    looks_ester_wax_or_triglyceride = (
        (h_co >= 0.06 or y1735 >= 0.10)
        and pk_co >= 1726.0
        and y1735 >= 1.08 * max(y1715, 1e-6)
        and (h1165_est >= 0.035 or h1240_est >= 0.045)
    )
    looks_non_pe_fingerprint = (
        looks_ester_wax_or_triglyceride
        or h1240_est >= 0.08
        or h1165_est >= 0.14
        or h1000_1135 >= 0.35
    )
    is_pe_pos = (
        y2918 >= 0.35
        and y2850 >= 0.25
        and y2955 <= 0.42 * y2918
        and y1465 >= 0.18
        and h1465 >= 0.12
        and y1376 <= 0.32
        and (not has_720_coverage or (y720 >= 0.16 and h720 >= 0.10))
        and (not looks_non_pe_fingerprint)
    )
    if is_pe_pos:
        return True, "PE"

    # --- Positive Detector A2: Optically saturated thick-film transmission PE ---
    # In thick transmission PE films (e.g., 100-200 um UHMWPE/XLPE), intense C-H stretches
    # (2810-2990 cm^-1) can black out while CH2 scissoring (1445-1482) and long-chain
    # (CH2)_n rocking (710-740) saturate flat at the high-absorbance ceiling (y_max >= 2.5),
    # leaving clean flanks on 1400-1500 and 700-750 cm^-1 and unsaturated 1550-1850 carbonyls.
    h1465_wide = _bh(1400.0, 1500.0)
    y1400_fl = _mx(1395.0, 1405.0)
    y1500_fl = _mx(1500.0, 1515.0)
    y695_fl = _mx(690.0, 700.0)
    y755_fl = _mx(750.0, 765.0)
    is_pe_saturated_trans = (
        y_max >= 2.5
        and has_720_coverage
        and y1465 >= 0.85
        and h1465_wide >= 0.50
        and y1400_fl <= 0.30
        and y1500_fl <= 0.35
        and y720 >= 0.85
        and h720 >= 0.50
        and y695_fl <= 0.30
        and y755_fl <= 0.30
        and y1376 <= 0.45
        and (not looks_non_pe_fingerprint)
    )
    if is_pe_saturated_trans:
        return True, "PE_SATURATED_TRANS"

    # --- Positive Detector B: Isotactic Polypropylene (iPP) ---
    # Requires CH3 (2952) + CH2 (2918) + CH3 sym (2870), strong 1456 & dominant 1376 cm^-1 CH3 umbrella,
    # mandatory isotactic helical triad (973, 998, 1167 cm^-1), and clean non-iPP fingerprint.
    h973 = _bh(960.0, 985.0)
    h998 = _bh(987.0, 1009.0)
    h1167 = _bh(1152.0, 1182.0)
    looks_ester_on_pp = (
        (h_co >= 0.10 or y1735 >= 0.15)
        and pk_co >= 1732.0
        and y1735 >= 1.25 * max(y1715, 1e-6)
        and h1240_est >= 0.08
    )
    is_ipp_pos = (
        y2955 >= 0.22
        and y2918 >= 0.40
        and y2870 >= 0.15
        and y1465 >= 0.20
        and h1465 >= 0.12
        and y1376 >= 0.22
        and h1376 >= 0.12
        and h973 >= 0.035
        and h998 >= 0.025
        and h1167 >= 0.018
        and h1000_1135 < 0.20
        and h1240_est < 0.15
        and (not looks_ester_on_pp)
    )
    if is_ipp_pos:
        return True, "iPP"

    return False, ""


def compute_industrial_process_gauges(
    spec: Spectrum,
    *,
    material_family: str = "",
    uncured_reference_ratios: dict[str, float] | None = None,
) -> ProcessGaugeSuiteReport:
    """Compute standardized matrix-aware industrial cure, aging, and crystallinity gauges.

    Upgraded with Tournament 4A Champion (OptB_PhysicsMatrixAware):
      - Exact token-boundary material gating (eliminates substring collisions like 'pe' in 'polyimide_pi_pei')
      - Dual-gate spectral self-verification for Epoxy, Carbonyl Index (CI), and Hydrolysis Index (HI)
      - Raw un-interpolated single shared-baseline Zerbi PE 730/720 cm^-1 orthorhombic crystallinity.
    """
    wn = spec.wavenumbers.astype(np.float64, copy=False)
    y = np.maximum(spec.corrected.astype(np.float64, copy=False), 0.0)
    valid = spec.valid_mask
    toks = _tokenize_family(material_family)
    has_hint = bool(toks)
    refs = uncured_reference_ratios or {}
    y_max = max(float(np.max(y[valid])) if np.any(valid) else 0.0, 1e-6)
    sname = str(spec.metadata.get("sample_name") or spec.metadata.get("filename") or "spectrum")

    gauges: list[ProcessGaugeReading] = []

    # Shared spectral diagnostic band heights for dual-gate matrix verification
    a_915, h_915 = _band_area(wn, y, valid, 895.0, 935.0)
    a_1608, h_1608 = _band_area(wn, y, valid, 1585.0, 1628.0)
    a_1509, h_1509 = _band_area(wn, y, valid, 1485.0, 1532.0)
    _, h_1245 = _band_area(wn, y, valid, 1215.0, 1275.0)
    _, h_830 = _band_area(wn, y, valid, 812.0, 848.0)
    _, h_co_all = _band_area(wn, y, valid, 1685.0, 1785.0)
    _, h_am2 = _band_area(wn, y, valid, 1515.0, 1565.0)
    _, h_ester_co = _band_area(wn, y, valid, 1140.0, 1295.0)
    _, h_ar1600 = _band_area(wn, y, valid, 1585.0, 1620.0)
    _, h_acid_940 = _band_area(wn, y, valid, 915.0, 965.0)
    a_ch, h_ch = _band_area(wn, y, valid, 2810.0, 2990.0)
    a_oh, h_oh = _band_area(wn, y, valid, 3150.0, 3600.0)

    # --- 1. EPOXY CURE (Oxirane 915 / Phenyl 1509 or 1608 cm^-1) ---
    ref_ep_area = a_1509 if a_1509 > a_1608 * 0.8 else a_1608
    ref_ep_lbl = "1509 cm^-1 (phenyl)" if a_1509 > a_1608 * 0.8 else "1608 cm^-1 (phenyl)"
    is_epoxy_hint = bool(toks & {"epoxy", "dgeba", "bpa"}) and not bool(toks & {"polycarbonate", "pc", "phenolic", "ppo"})
    is_epoxy_auto = (
        (not has_hint)
        and h_1509 > 0.22 * y_max
        and h_1608 > 0.08 * y_max
        and h_1245 > 0.25 * y_max
        and h_830 > 0.15 * y_max
        and h_915 > 0.04 * y_max
        and h_co_all < 0.12 * y_max
    )
    if (is_epoxy_hint or is_epoxy_auto) and ref_ep_area > 1e-6:
        r_ep = a_915 / ref_ep_area
        if "epoxy_915_ref" in refs and refs["epoxy_915_ref"] > 1e-6:
            conv = float(np.clip((1.0 - r_ep / refs["epoxy_915_ref"]) * 100.0, 0.0, 100.0))
            st = "CURED" if conv >= 85.0 else "UNDER_CURED"
            gauges.append(_apply_validation_guard(
                ProcessGaugeReading(
                    gauge_id="epoxy_cure_conversion", category="cure", name="Epoxy Cure Conversion (Oxirane 915 cm^-1)",
                    applicable=True, value=conv, unit="%", target_band_cm1="895-935 cm^-1", reference_band_cm1=ref_ep_lbl,
                    status=st, calibrated=True, diagnostic_code="GAUGE_EPOXY_CURED" if st == "CURED" else "GAUGE_EPOXY_UNDERCURED",
                    interpretation=f"Calibrated oxirane conversion = {conv:.1f}% (A915/Aref = {r_ep:.4f} vs uncured R0={refs['epoxy_915_ref']:.4f}).",
                ),
                raw_measurement=f"tỷ lệ quy đổi oxirane = {conv:.1f}% (A915/A_phenyl = {r_ep:.4f}, R0 = {refs['epoxy_915_ref']:.4f})",
            ))
        else:
            st = "CURED" if r_ep < 0.06 else "UNDER_CURED"
            gauges.append(_apply_validation_guard(
                ProcessGaugeReading(
                    gauge_id="epoxy_oxirane_ratio", category="cure", name="Epoxy Residual Oxirane Ratio (A915 / A_phenyl)",
                    applicable=True, value=r_ep, unit="ratio", target_band_cm1="895-935 cm^-1", reference_band_cm1=ref_ep_lbl,
                    status=st, calibrated=False, diagnostic_code="GAUGE_EPOXY_CURED" if st == "CURED" else "GAUGE_EPOXY_UNDERCURED",
                    interpretation=f"Residual oxirane ratio A915/A_phenyl = {r_ep:.4f} ({'low residual oxirane / high cure' if st == 'CURED' else 'unreacted epoxide ring present'}; supply uncured R0 for exact %).",
                ),
                raw_measurement=f"tỷ số dải A915/A_phenyl = {r_ep:.4f} (895–935 cm^-1 / {ref_ep_lbl})",
            ))
    else:
        gauges.append(ProcessGaugeReading(
            gauge_id="epoxy_oxirane_ratio", category="cure", name="Epoxy Cure (Oxirane 915 cm^-1)",
            applicable=False, value=None, unit="ratio", target_band_cm1="895-935 cm^-1", reference_band_cm1="1509/1608 cm^-1",
            status="NOT_APPLICABLE", calibrated=False, diagnostic_code="GAUGE_NOT_APPLICABLE",
            interpretation="Not applicable: sample is not an aromatic/DGEBA epoxy system.",
        ))

    # --- 2. POLYURETHANE RESIDUAL -NCO (2270 cm^-1) & URETHANE H-BONDING INDEX ---
    a_nco, h_nco = _band_area(wn, y, valid, 2240.0, 2298.0)
    a_co_hb, _ = _band_area(wn, y, valid, 1685.0, 1715.0)
    a_co_free, _ = _band_area(wn, y, valid, 1718.0, 1752.0)
    a_pu_ar, h_pu_ar = _band_area(wn, y, valid, 1580.0, 1620.0)
    pu_ref_area = a_ch if a_ch > 1e-6 else a_pu_ar
    pu_ref_lbl = "2810-2990 cm^-1" if a_ch > 1e-6 else "1580-1620 cm^-1 (aromatic)"
    sigma_n = max(float(getattr(spec, "sigma_noise", 0.0) or 0.0), 1e-6)
    m_nco = valid & (wn >= 2240.0) & (wn <= 2298.0)
    pk_nco = float(wn[m_nco][int(np.argmax(y[m_nco]))]) if np.any(m_nco) else 0.0
    m_ur_co = valid & (wn >= 1690.0) & (wn <= 1755.0)
    y_ur_co = float(np.max(y[m_ur_co])) if np.any(m_ur_co) else 0.0
    m_am1_ar = valid & (wn >= 1640.0) & (wn <= 1672.0)
    y_am1_ar = float(np.max(y[m_am1_ar])) if np.any(m_am1_ar) else 0.0
    has_urethane_co = (
        h_co_all >= 0.08 * y_max
        and y_ur_co >= 0.12 * y_max
        and y_ur_co >= y_am1_ar  # Reject aromatic amide I (1645-1668 cm^-1) dominating urethane C=O
    )
    is_pu_auto = (
        (not has_hint)
        and h_nco > 0.06 * y_max
        and h_nco >= 8.0 * sigma_n
        and (2256.0 <= pk_nco <= 2285.0)  # Reject PAN nitrile (2242-2246) & CO2 shoulder (>2290)
        and has_urethane_co
    )
    is_pu = bool(toks & {"pu", "polyurethane", "urethane", "tpu"}) or is_pu_auto
    if is_pu and pu_ref_area > 1e-6:
        nco_ratio = a_nco / pu_ref_area
        st_nco = "UNDER_CURED" if (h_nco > 0.025 * y_max or nco_ratio > 0.02) else "CURED"
        gauges.append(_apply_validation_guard(
            ProcessGaugeReading(
                gauge_id="pu_residual_nco", category="cure", name="PU Residual Isocyanate (-N=C=O 2270 cm^-1 / Ref)",
                applicable=True, value=nco_ratio, unit="ratio", target_band_cm1="2240-2298 cm^-1", reference_band_cm1=pu_ref_lbl,
                status=st_nco, calibrated=("pu_nco_ref" in refs), diagnostic_code="GAUGE_PU_NCO_RESIDUAL" if st_nco == "UNDER_CURED" else "GAUGE_PU_CURED",
                interpretation=f"Residual -NCO/ref ratio = {nco_ratio:.4f} ({'unreacted isocyanate detected — incomplete cure or off-ratio mix' if st_nco == 'UNDER_CURED' else 'free -NCO depleted'}).",
            ),
            raw_measurement=f"tỷ số dải A(2240–2298)/A_ref = {nco_ratio:.4f} (chuẩn {pu_ref_lbl})",
        ))
        if (a_co_hb + a_co_free) > 1e-6:
            hbi = a_co_hb / max(a_co_free, 1e-6)
            gauges.append(_apply_validation_guard(
                ProcessGaugeReading(
                    gauge_id="pu_hbond_index", category="crystallinity", name="PU Carbonyl H-Bonding Index (A1700 / A1732)",
                    applicable=True, value=hbi, unit="ratio", target_band_cm1="1685-1715 cm^-1", reference_band_cm1="1718-1752 cm^-1",
                    status="HIGH_CRYSTALLINITY" if hbi >= 1.2 else "NOMINAL", calibrated=False, diagnostic_code="GAUGE_PU_HBI",
                    interpretation=f"H-bonded/free urethane C=O ratio = {hbi:.3f} (higher values indicate stronger hard-segment phase separation).",
                ),
                raw_measurement=f"tỷ số dải A(1685–1715)/A(1718–1752) = {hbi:.3f}",
            ))
    else:
        gauges.append(ProcessGaugeReading(
            gauge_id="pu_residual_nco", category="cure", name="PU Residual Isocyanate (-N=C=O 2270 cm^-1)",
            applicable=False, value=None, unit="ratio", target_band_cm1="2240-2298 cm^-1", reference_band_cm1="2810-2990 cm^-1",
            status="NOT_APPLICABLE", calibrated=False, diagnostic_code="GAUGE_NOT_APPLICABLE",
            interpretation="Not applicable: sample is not a polyurethane / isocyanate system.",
        ))

    # --- 3. SILICONE HYDROSILYLATION CURE (Si-H 2160 / Si-CH3 1260 cm^-1) ---
    n_sih_valid = int(np.sum(valid & (wn >= 2115.0) & (wn <= 2210.0)))
    a_sih, h_sih = _band_area(wn, y, valid, 2115.0, 2210.0)
    a_sich3, h_sich3 = _band_area(wn, y, valid, 1242.0, 1278.0)
    is_sil_hint = bool(toks & {"silicone", "pdms", "siloxane"})
    is_sil = is_sil_hint or ((not has_hint) and n_sih_valid >= 5 and h_sich3 > 0.15 * y_max and h_sih > 0.02 * y_max)
    if is_sil and n_sih_valid < 5:
        gauges.append(ProcessGaugeReading(
            gauge_id="silicone_sih_cure", category="cure", name="Silicone Residual Si-H (2160 cm^-1)",
            applicable=False, value=None, unit="ratio", target_band_cm1="2115-2210 cm^-1", reference_band_cm1="1242-1278 cm^-1",
            status="NOT_APPLICABLE", calibrated=False, diagnostic_code="GAUGE_SILICONE_SIH_MASKED",
            interpretation=(
                f"Not applicable: only {n_sih_valid} valid spectral channels in the 2115-2210 cm^-1 Si-H window "
                "(masked by diamond ATR two-phonon blind zone or missing spectral coverage); "
                "use Ge/ZnSe ATR or transmission mode to quantify residual Si-H."
            ),
        ))
    elif is_sil and a_sich3 > 1e-6:
        sih_ratio = a_sih / a_sich3
        st_sil = "UNDER_CURED" if (h_sih > 0.02 * y_max or sih_ratio > 0.05) else "CURED"
        gauges.append(_apply_validation_guard(
            ProcessGaugeReading(
                gauge_id="silicone_sih_cure", category="cure", name="Silicone Residual Si-H Ratio (A2160 / A1260)",
                applicable=True, value=sih_ratio, unit="ratio", target_band_cm1="2115-2210 cm^-1", reference_band_cm1="1242-1278 cm^-1",
                status=st_sil, calibrated=("silicone_sih_ref" in refs), diagnostic_code="GAUGE_SILICONE_UNDERCURED" if st_sil == "UNDER_CURED" else "GAUGE_SILICONE_CURED",
                interpretation=f"Residual Si-H / Si-CH3 ratio = {sih_ratio:.4f} ({'unreacted Si-H hydrosilylation crosslinker detected' if st_sil == 'UNDER_CURED' else 'Si-H consumed / cured'}).",
            ),
            raw_measurement=f"tỷ số dải A2160/A1260 = {sih_ratio:.4f} (2115–2210 / 1242–1278 cm^-1)",
        ))
    else:
        gauges.append(ProcessGaugeReading(
            gauge_id="silicone_sih_cure", category="cure", name="Silicone Residual Si-H (2160 cm^-1)",
            applicable=False, value=None, unit="ratio", target_band_cm1="2115-2210 cm^-1", reference_band_cm1="1242-1278 cm^-1",
            status="NOT_APPLICABLE", calibrated=False, diagnostic_code="GAUGE_NOT_APPLICABLE",
            interpretation="Not applicable: sample is not a silicone / PDMS elastomer.",
        ))

    # --- 4. UV-ACRYLATE / METHACRYLATE CURE (C=C 1635 / C=O 1725 cm^-1 primary; 810 cm^-1 secondary) ---
    # Use raw un-interpolated absorbance with local linear tangent baseline to avoid arPLS baseline erosion
    # of weak late-cure vinyl peaks; 1625-1655 cm^-1 avoids the 1605-1610 cm^-1 aromatic ring shoulder and
    # 1685-1765 cm^-1 captures both uncured conjugated and cured saturated ester C=O wings.
    r_wn_raw = spec.raw_wavenumbers if (spec.raw_wavenumbers is not None and spec.raw_wavenumbers.size >= 50) else wn
    r_y_raw = spec.raw_absorbance if (spec.raw_absorbance is not None and spec.raw_absorbance.size == r_wn_raw.size) else y
    r_val_raw = np.ones_like(r_wn_raw, dtype=bool)
    a_810, _ = _band_area(r_wn_raw, r_y_raw, r_val_raw, 795.0, 825.0)
    a_1635, _ = _band_area(r_wn_raw, r_y_raw, r_val_raw, 1625.0, 1655.0)
    a_co_ac, _ = _band_area(r_wn_raw, r_y_raw, r_val_raw, 1685.0, 1765.0)
    is_acr = bool(toks & {"acrylate", "acrylic", "pmma", "methacrylate", "uv"}) and not bool(toks & {"polyethylene", "polypropylene"})
    if is_acr and a_co_ac > 1e-6:
        r_810 = a_810 / a_co_ac
        r_1635 = a_1635 / a_co_ac
        if "acrylate_1635_ref" in refs and refs["acrylate_1635_ref"] > 1e-6:
            conv = float(np.clip((1.0 - r_1635 / refs["acrylate_1635_ref"]) * 100.0, 0.0, 100.0))
            st_ac = "CURED" if conv >= 85.0 else "UNDER_CURED"
            gauges.append(_apply_validation_guard(
                ProcessGaugeReading(
                    gauge_id="uv_acrylate_conversion", category="cure", name="UV-Acrylate Conversion (C=C 1635 / C=O 1725 cm^-1)",
                    applicable=True, value=conv, unit="%", target_band_cm1="1625-1655 cm^-1", reference_band_cm1="1685-1765 cm^-1",
                    status=st_ac, calibrated=True, diagnostic_code="GAUGE_ACRYLATE_CURED" if st_ac == "CURED" else "GAUGE_ACRYLATE_UNDERCURED",
                    interpretation=f"UV-acrylate conversion = {conv:.1f}% (A1635/A1725={r_1635:.4f}, A810/A1725={r_810:.4f}).",
                ),
                raw_measurement=f"quy đổi C=C tương đối = {conv:.1f}% (A1635/A1725 = {r_1635:.4f}, A810/A1725 = {r_810:.4f})",
            ))
        elif "acrylate_810_ref" in refs and refs["acrylate_810_ref"] > 1e-6:
            conv = float(np.clip((1.0 - r_810 / refs["acrylate_810_ref"]) * 100.0, 0.0, 100.0))
            st_ac = "CURED" if conv >= 85.0 else "UNDER_CURED"
            gauges.append(_apply_validation_guard(
                ProcessGaugeReading(
                    gauge_id="uv_acrylate_conversion", category="cure", name="UV-Acrylate Conversion (C=C 810 / C=O 1725 cm^-1)",
                    applicable=True, value=conv, unit="%", target_band_cm1="795-825 cm^-1", reference_band_cm1="1685-1765 cm^-1",
                    status=st_ac, calibrated=True, diagnostic_code="GAUGE_ACRYLATE_CURED" if st_ac == "CURED" else "GAUGE_ACRYLATE_UNDERCURED",
                    interpretation=f"UV-acrylate conversion = {conv:.1f}% (A810/A1725={r_810:.4f}, A1635/A1725={r_1635:.4f}).",
                ),
                raw_measurement=f"quy đổi C=C tương đối = {conv:.1f}% (A810/A1725 = {r_810:.4f}, A1635/A1725 = {r_1635:.4f})",
            ))
        else:
            st_ac = "UNDER_CURED" if (r_1635 > 0.04 or r_810 > 0.04) else "CURED"
            gauges.append(_apply_validation_guard(
                ProcessGaugeReading(
                    gauge_id="uv_acrylate_cc_ratio", category="cure", name="UV-Acrylate Residual C=C Ratio (A1635 / A1725)",
                    applicable=True, value=r_1635, unit="ratio", target_band_cm1="1625-1655 cm^-1", reference_band_cm1="1685-1765 cm^-1",
                    status=st_ac, calibrated=False, diagnostic_code="GAUGE_ACRYLATE_CURED" if st_ac == "CURED" else "GAUGE_ACRYLATE_UNDERCURED",
                    interpretation=f"Residual acrylate C=C ratio A1635/A1725 = {r_1635:.4f}, A810/A1725 = {r_810:.4f}.",
                ),
                raw_measurement=f"tỷ số dải A1635/A1725 = {r_1635:.4f}, A810/A1725 = {r_810:.4f}",
            ))
    else:
        gauges.append(ProcessGaugeReading(
            gauge_id="uv_acrylate_cc_ratio", category="cure", name="UV-Acrylate Residual C=C (1635/810 cm^-1)",
            applicable=False, value=None, unit="ratio", target_band_cm1="1625-1655 cm^-1", reference_band_cm1="1685-1765 cm^-1",
            status="NOT_APPLICABLE", calibrated=False, diagnostic_code="GAUGE_NOT_APPLICABLE",
            interpretation="Not applicable: sample is not an acrylate/methacrylate resin.",
        ))

    # --- 5. THERMAL/UV CARBONYL OXIDATION INDEX (CI) & HYDROLYSIS INDEX (HI) ---
    a_co_ox, h_co_ox = _band_area(wn, y, valid, 1685.0, 1765.0)
    a_ch2_sc, h_ch2_sc = _band_area(wn, y, valid, 1435.0, 1485.0)
    a_ch2_wide, h_ch2_wide = _band_area(wn, y, valid, 1400.0, 1500.0)
    m_1465_sat = valid & (wn >= 1445.0) & (wn <= 1482.0)
    y_1465_sat = float(np.max(y[m_1465_sat])) if np.any(m_1465_sat) else 0.0
    m_1400_fl = valid & (wn >= 1395.0) & (wn <= 1405.0)
    y_1400_fl = float(np.max(y[m_1400_fl])) if np.any(m_1400_fl) else 0.0
    m_1500_fl = valid & (wn >= 1500.0) & (wn <= 1515.0)
    y_1500_fl = float(np.max(y[m_1500_fl])) if np.any(m_1500_fl) else 0.0
    has_saturated_ch2_ref = (
        y_max >= 2.5
        and y_1465_sat >= 0.85 * y_max
        and h_ch2_wide >= 0.50 * y_max
        and a_ch2_wide > 1.0
        and y_1400_fl <= 0.30 * y_max
        and y_1500_fl <= 0.35 * y_max
    )
    a_ch2_eff = max(a_ch2_sc, a_ch2_wide if has_saturated_ch2_ref else 0.0)
    is_non_co_hint = bool(toks & _CI_ALLOWED_TOKS) and not bool(toks & _CI_BLOCKED_TOKS)
    # Acetate/ester veto (e.g. EVA): sharp ester C=O apex >= 1735 cm^-1 dominating ketone 1715 cm^-1 + localized 1235 cm^-1 C-O
    m_co_win = valid & (wn >= 1685.0) & (wn <= 1765.0)
    pk_co_ox = float(wn[m_co_win][int(np.argmax(y[m_co_win]))]) if np.any(m_co_win) else 0.0
    m_1735 = valid & (wn >= 1728.0) & (wn <= 1752.0)
    y_1735 = float(np.max(y[m_1735])) if np.any(m_1735) else 0.0
    m_1715 = valid & (wn >= 1700.0) & (wn <= 1726.0)
    y_1715 = float(np.max(y[m_1715])) if np.any(m_1715) else 0.0
    _, h_1235_ac = _band_area(wn, y, valid, 1205.0, 1265.0)
    looks_acetate_ester = (
        pk_co_ox >= 1735.0
        and h_co_ox >= 0.15 * y_max
        and y_1735 >= 1.15 * max(y_1715, 1e-6)
        and h_1235_ac >= 0.05 * y_max
    )
    # Spectral veto for native carbonyl polymers / fatty acids / esters / phenolics
    looks_native_carbonyl = (
        (
            h_co_ox >= 0.35 * y_max
            and (
                h_ester_co >= 0.30 * y_max
                or h_am2 >= 0.14 * y_max
                or h_ar1600 >= 0.20 * y_max
                or h_acid_940 >= 0.12 * y_max
            )
        )
        or looks_acetate_ester
    )
    if has_hint:
        has_ci_ch_ref = (
            (h_ch2_sc >= 0.12 * y_max and h_ch >= 0.15 * y_max)
            or has_saturated_ch2_ref
        )
        is_ci_ok = is_non_co_hint and (not looks_native_carbonyl) and has_ci_ch_ref
    else:
        is_polyolefin_ci, poly_kind_ci = _has_positive_polyolefin_fingerprint(wn, y, valid, y_max, max_oh_ratio=0.25)
        is_ci_ok = (
            is_polyolefin_ci
            and (not looks_native_carbonyl)
            and (
                (poly_kind_ci != "PE_SATURATED_TRANS" and h_ch >= 0.30 * y_max and h_ch2_sc >= 0.12 * y_max)
                or (poly_kind_ci == "PE_SATURATED_TRANS" and has_saturated_ch2_ref)
            )
        )

    if is_ci_ok and a_ch2_eff > 1e-6:
        # Plain textbook SAUB (Specified Area Under Band, Almond et al. 2020) on raw un-baselined
        # absorbance: 1550-1850 cm^-1 / 1400-1500 cm^-1 above straight endpoint-to-endpoint chords.
        # Shift left bound to 1660 cm^-1 ONLY on explicit styrenic hints (never on PE/PP water/oxidation
        # bands near 1580-1600 cm^-1, which otherwise tilt the chord and truncate carbonyl area).
        is_styrenic_hint = bool(toks & {"ps", "polystyrene", "styrenic", "abs", "san", "sbr", "sbs"})
        ci_co_lo, ci_co_hi = (1660.0, 1850.0) if is_styrenic_hint else (1550.0, 1850.0)
        a_co_saub = _saub_chord_area(r_wn_raw, r_y_raw, r_val_raw, ci_co_lo, ci_co_hi)
        a_ref_saub = _saub_chord_area(r_wn_raw, r_y_raw, r_val_raw, 1400.0, 1500.0)
        ci = (a_co_saub / a_ref_saub) if a_ref_saub > 1e-6 else (a_co_ox / a_ch2_eff)
        st_ci = "AGED_OXIDIZED" if ci >= 0.15 else "NOMINAL"
        co_lbl = f"{int(ci_co_lo)}-{int(ci_co_hi)} cm^-1"
        gauges.append(_apply_validation_guard(
            ProcessGaugeReading(
                gauge_id="carbonyl_oxidation_index", category="aging", name="Carbonyl Oxidation Index (SAUB CI = A_CO / A1462)",
                applicable=True, value=ci, unit="ratio", target_band_cm1=co_lbl, reference_band_cm1="1400-1500 cm^-1",
                status=st_ci, calibrated=False, diagnostic_code="GAUGE_OXIDATION_AGED" if st_ci == "AGED_OXIDIZED" else "GAUGE_OXIDATION_NOMINAL",
                interpretation=f"Carbonyl Index CI = {ci:.3f} (SAUB {co_lbl} / 1400-1500 cm^-1; {'thermal/UV oxidative degradation detected (CI >= 0.15)' if st_ci == 'AGED_OXIDIZED' else 'low oxidative aging'}).",
            ),
            raw_measurement=f"tỷ số diện tích SAUB CI = {ci:.4f} ({co_lbl} / 1400-1500 cm^-1)",
        ))
    else:
        gauges.append(ProcessGaugeReading(
            gauge_id="carbonyl_oxidation_index", category="aging", name="Carbonyl Oxidation Index (CI)",
            applicable=False, value=None, unit="ratio", target_band_cm1="1550-1850 cm^-1", reference_band_cm1="1400-1500 cm^-1",
            status="NOT_APPLICABLE", calibrated=False, diagnostic_code="GAUGE_NOT_APPLICABLE",
            interpretation="Not applicable: native carbonyl-bearing polymer, fatty acid/ester, or non-polyolefin matrix.",
        ))

    # Hydroxyl / Hydrolysis Index:
    # - Hinted mode: require explicit non-OH organic polymer family allowlist (excluding native-OH/NH, PEG, minerals/OOD)
    #   plus real aliphatic C-H reference band (>=15% y_max).
    # - Auto mode: require genuine localized aliphatic C-H stretch (2840-2970 cm^-1, SNR >= 8) + C-H bending (1445-1480 cm^-1),
    #   and veto inorganic carbonates (855-892 / 1390-1435 cm^-1), silicates/ethers/PEG (980-1150 cm^-1), amides, and native-OH.
    has_real_ch_ref = (h_ch >= 0.15 * y_max) and (a_ch > 1e-3)
    if has_hint:
        is_hi_allowed_hint = bool(toks & _HI_ALLOWED_TOKS) and not bool(toks & _HI_NATIVE_OH_NH_BLOCKED)
        hi_ok = has_real_ch_ref and is_hi_allowed_hint
    else:
        a_ch_n, h_ch_n = _band_area(wn, y, valid, 2840.0, 2970.0)
        is_polyolefin_hi, poly_kind_hi = _has_positive_polyolefin_fingerprint(wn, y, valid, y_max, max_oh_ratio=0.35)
        hi_ok = (
            is_polyolefin_hi
            and poly_kind_hi != "PE_SATURATED_TRANS"
            and (not looks_native_carbonyl)
            and h_ch_n >= 0.30 * y_max
            and a_ch_n > 1e-3
            and h_ch_n >= 8.0 * sigma_n
        )
    if hi_ok:
        hi = a_oh / a_ch
        st_hi = "HYDROLYZED" if hi >= 0.25 else "NOMINAL"
        gauges.append(_apply_validation_guard(
            ProcessGaugeReading(
                gauge_id="hydroxyl_hydrolysis_index", category="aging", name="Hydroxyl / Hydrolysis Index (HI = A3350 / A_CH)",
                applicable=True, value=hi, unit="ratio", target_band_cm1="3150-3600 cm^-1", reference_band_cm1="2810-2990 cm^-1",
                status=st_hi, calibrated=False, diagnostic_code="GAUGE_HYDROLYSIS_ELEVATED" if st_hi == "HYDROLYZED" else "GAUGE_HYDROLYSIS_NOMINAL",
                interpretation=f"Hydroxyl/CH ratio HI = {hi:.3f} ({'elevated -OH / moisture uptake or hydrolytic chain scission' if st_hi == 'HYDROLYZED' else 'nominal low -OH'}).",
            ),
            raw_measurement=f"tỷ số dải A(3150–3600)/A(2810–2990) = {hi:.4f}",
        ))
    else:
        gauges.append(ProcessGaugeReading(
            gauge_id="hydroxyl_hydrolysis_index", category="aging", name="Hydroxyl / Hydrolysis Index (HI)",
            applicable=False, value=None, unit="ratio", target_band_cm1="3150-3600 cm^-1", reference_band_cm1="2810-2990 cm^-1",
            status="NOT_APPLICABLE", calibrated=False, diagnostic_code="GAUGE_NOT_APPLICABLE",
            interpretation="Not applicable: matrix contains native -OH/-NH groups or lacks an aliphatic C-H reference band.",
        ))

    # --- 6. SEMI-CRYSTALLINE POLYMER CRYSTALLINITY GAUGES (STRICT TOKEN BOUNDARIES) ---
    # 6a. Polypropylene (iPP): A998 / A973 helical regularity index
    if bool(toks & {"pp", "polypropylene", "ipp"}) and not bool(toks & {"ppo", "ppe", "pps", "phenolic"}):
        a_998, _ = _band_area(wn, y, valid, 987.0, 1009.0)
        a_973, _ = _band_area(wn, y, valid, 960.0, 985.0)
        if a_973 > 1e-6:
            r_pp = a_998 / a_973
            st_pp = "HIGH_CRYSTALLINITY" if r_pp >= 0.80 else ("LOW_CRYSTALLINITY" if r_pp < 0.55 else "NOMINAL")
            gauges.append(_apply_validation_guard(
                ProcessGaugeReading(
                    gauge_id="crystallinity_pp", category="crystallinity", name="PP Isotactic Crystallinity Index (A998 / A973)",
                    applicable=True, value=r_pp, unit="ratio", target_band_cm1="987-1009 cm^-1", reference_band_cm1="960-985 cm^-1",
                    status=st_pp, calibrated=False, diagnostic_code="GAUGE_CRYST_PP",
                    interpretation=f"iPP helical regularity ratio A998/A973 = {r_pp:.3f} (typical isotactic PP: 0.70-0.98; quenched/amorphous < 0.55).",
                ),
                raw_measurement=f"tỷ số dải A998/A973 = {r_pp:.3f} (987–1009 / 960–985 cm^-1)",
            ))

    # 6b. Polyethylene (PE): Zerbi orthorhombic crystalline splitting 730 / (730 + 720)
    # Uses exact token boundary (NEVER Kapton polyimide_pi_pei or PES!) and single shared linear baseline on raw spectrum
    is_pe = bool(toks & {"pe", "hdpe", "ldpe", "lldpe", "polyethylene"}) and not bool(
        toks & {"pet", "pbt", "pen", "pei", "pes", "peek", "ppe", "tpe", "polyimide", "polysulfone", "polyester"}
    )
    if is_pe:
        r_wn = spec.raw_wavenumbers if (spec.raw_wavenumbers is not None and spec.raw_wavenumbers.size >= 50) else wn
        r_y = spec.raw_absorbance if (spec.raw_absorbance is not None and spec.raw_absorbance.size == r_wn.size) else y
        r_val = np.ones_like(r_wn, dtype=bool)
        a_730, a_720, h_doublet = _shared_baseline_doublet_areas(
            r_wn, r_y, r_val, (698.0, 709.0), (741.0, 752.0), (725.5, 738.0), (710.0, 725.5)
        )
        if (a_730 + a_720) > 1e-6 and h_doublet > 0.02 * y_max:
            ratio_ab = a_730 / max(a_720, 1e-9)
            x_c = float(np.clip((1.0 - (1.0 - ratio_ab / 1.233) / (1.0 + ratio_ab)) * 100.0, 0.0, 100.0))
            st_pe = "HIGH_CRYSTALLINITY" if x_c >= 62.0 else ("LOW_CRYSTALLINITY" if x_c < 42.0 else "NOMINAL")
            gauges.append(_apply_validation_guard(
                ProcessGaugeReading(
                    gauge_id="crystallinity_pe", category="crystallinity", name="PE Orthorhombic Crystallinity (Zerbi 730/720 cm^-1)",
                    applicable=True, value=x_c, unit="%", target_band_cm1="725.5-738 cm^-1", reference_band_cm1="710-725.5 cm^-1",
                    status=st_pe, calibrated=False, diagnostic_code="GAUGE_CRYST_PE",
                    interpretation=f"Zerbi PE crystallinity proxy X_c = {x_c:.1f}% (shared-baseline raw A730/A720 = {ratio_ab:.3f}; HDPE typically >60%, LDPE 35-50%).",
                ),
                raw_measurement=f"chỉ số Zerbi X_c = {x_c:.1f}% (tỷ số A730/A720 = {ratio_ab:.3f})",
            ))

    # 6c. PET: trans-glycol crystalline 1340 vs gauche amorphous 1370 cm^-1 (T17 dual-gate: exclude PAR/PEN/PBT/TPC)
    is_pet_candidate = bool(toks & {"pet", "polyester"}) and not bool(
        toks & {"lcp", "pla", "pbt", "pen", "par", "polyarylate", "tpc", "hytrel", "pelprene", "pga", "pcl"}
    )
    if is_pet_candidate:
        a_1340, h_1340 = _band_area(wn, y, valid, 1326.0, 1354.0)
        a_1370, h_1370 = _band_area(wn, y, valid, 1356.0, 1384.0)
        # Dual-gate: genuine PET has an observable ethylene-glycol CH2 wagging doublet at 1340/1370 cm^-1
        if (a_1340 + a_1370) > 1e-6 and max(h_1340, h_1370) >= 0.04 * y_max and (a_1340 > 1e-5 or "pet" in toks):
            trans_frac = (a_1340 / (a_1340 + a_1370)) * 100.0
            st_pet = "HIGH_CRYSTALLINITY" if trans_frac >= 65.0 else ("LOW_CRYSTALLINITY" if trans_frac < 35.0 else "NOMINAL")
            gauges.append(_apply_validation_guard(
                ProcessGaugeReading(
                    gauge_id="crystallinity_pet", category="crystallinity", name="PET Trans-Crystalline Fraction (1340 / [1340+1370])",
                    applicable=True, value=trans_frac, unit="%", target_band_cm1="1326-1354 cm^-1", reference_band_cm1="1356-1384 cm^-1",
                    status=st_pet, calibrated=False, diagnostic_code="GAUGE_CRYST_PET",
                    interpretation=f"PET trans-conformer crystalline proxy = {trans_frac:.1f}% (annealed/biaxial PET >65%; amorphous bottle preform <35%).",
                ),
                raw_measurement=f"tỷ lệ dải A1340/(A1340+A1370) = {trans_frac:.1f}%",
            ))

    # 6d. Polyamide (PA6 / PA66): alpha-crystalline 1201 / Amide II 1540 cm^-1
    if bool(toks & {"pa", "pa6", "pa66", "pa12", "nylon", "polyamide"}):
        a_1201, _ = _band_area(wn, y, valid, 1188.0, 1214.0)
        a_1540, _ = _band_area(wn, y, valid, 1510.0, 1575.0)
        if a_1540 > 1e-6:
            r_pa = a_1201 / a_1540
            st_pa = "HIGH_CRYSTALLINITY" if r_pa >= 0.14 else "NOMINAL"
            gauges.append(_apply_validation_guard(
                ProcessGaugeReading(
                    gauge_id="crystallinity_pa", category="crystallinity", name="Polyamide alpha-Crystalline Index (A1201 / A1540)",
                    applicable=True, value=r_pa, unit="ratio", target_band_cm1="1188-1214 cm^-1", reference_band_cm1="1510-1575 cm^-1",
                    status=st_pa, calibrated=False, diagnostic_code="GAUGE_CRYST_PA",
                    interpretation=f"PA alpha-phase crystallinity ratio A1201/A1540 = {r_pa:.3f}.",
                ),
                raw_measurement=f"tỷ số dải A1201/A1540 = {r_pa:.3f} (1188–1214 / 1510–1575 cm^-1)",
            ))

    # 6e. PTFE: crystalline helix 638 vs 625 cm^-1 & amorphous 778 cm^-1
    if bool(toks & {"ptfe", "teflon"}):
        a_638, _ = _band_area(wn, y, valid, 631.0, 648.0)
        a_778, _ = _band_area(wn, y, valid, 765.0, 792.0)
        a_1150, _ = _band_area(wn, y, valid, 1120.0, 1180.0)
        if a_1150 > 1e-6:
            am_ratio = a_778 / a_1150
            st_ptfe = "LOW_CRYSTALLINITY" if am_ratio >= 0.04 else "HIGH_CRYSTALLINITY"
            gauges.append(_apply_validation_guard(
                ProcessGaugeReading(
                    gauge_id="crystallinity_ptfe", category="crystallinity", name="PTFE Amorphous Band Ratio (A778 / A1150)",
                    applicable=True, value=am_ratio, unit="ratio", target_band_cm1="765-792 cm^-1", reference_band_cm1="1120-1180 cm^-1",
                    status=st_ptfe, calibrated=False, diagnostic_code="GAUGE_CRYST_PTFE",
                    interpretation=f"PTFE amorphous index A778/A1150 = {am_ratio:.4f} (lower = higher crystallinity; A638={a_638:.3f}).",
                ),
                raw_measurement=f"tỷ số dải A778/A1150 = {am_ratio:.4f} (A638 = {a_638:.3f})",
            ))

    app = [g for g in gauges if g.applicable]
    return ProcessGaugeSuiteReport(
        sample_name=sname,
        material_hint=material_family or "auto_detected",
        applicable_gauges=app,
        all_gauges=gauges,
    )
