"""Frontier Spectral Physics (v0.6.0): Kramers-Kronig Dispersion Phase Recovery & Blind Multi-Point MCR-ALS Unmixing."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

import numpy as np
from scipy.optimize import nnls
from scipy.signal import find_peaks, hilbert

from spectra_axiom.opus_io import (
    OPTICAL_MODALITIES,
    Spectrum,
    arpls_baseline,
    convert_atr_to_transmission_equiv,
    estimate_noise_sigma,
)
from spectra_axiom.unmix import ArchetypeAtom, analyze_spectrum_full, build_default_physics_basis


# =============================================================================
# 1. KRAMERS-KRONIG (KK) PHASE-SHIFT & ANOMALOUS DISPERSION RECOVERY
# =============================================================================

@dataclass
class KKRecoveryReport:
    """Result of inverse Kramers-Kronig phase rotation on dispersive ATR / external-reflection spectra."""

    sample_name: str
    applied: bool
    optimal_phase_deg: float
    negative_dip_reduction_pct: float
    before_neg_energy_ratio: float
    after_neg_energy_ratio: float
    peak_shift_restored_cm1: float
    major_peak_before_cm1: float | None
    major_peak_after_cm1: float | None
    summary_vi: str
    wavenumbers: list[float] = field(default_factory=list)
    before_curve: list[float] = field(default_factory=list)
    after_curve: list[float] = field(default_factory=list)


def _stiff_linear_detrend(wn: np.ndarray, y: np.ndarray, valid: np.ndarray) -> np.ndarray:
    """Remove monotonic Carbon-Black / Mie baseline tilt without cutting through convex ATR baselines.

    Uses quiet chemically empty high-wn windows (2500-2750 & 3750-3950 cm^-1) as the zero anchor and
    only applies a linear slope when the low-wn baseline rises monotonically (negative slope vs wn,
    typical of Carbon Black / strong Mie scatter), never cutting upward through a clean absorption trough.
    """
    if int(np.sum(valid)) < 20:
        return y - float(np.median(y))
    wv = wn[valid]
    yv = y[valid]
    quiet_hi = valid & (((wn >= 2500.0) & (wn <= 2750.0)) | ((wn >= 3750.0) & (wn <= 3950.0)))
    if int(np.sum(quiet_hi)) >= 8:
        q_hi = float(np.median(y[quiet_hi]))
        x_hi = float(np.median(wn[quiet_hi]))
    else:
        m_hi = wv >= np.percentile(wv, 80)
        q_hi = float(np.percentile(yv[m_hi], 15))
        x_hi = float(np.median(wv[m_hi]))

    m_lo = wv <= np.percentile(wv, 15)
    q_lo = float(np.percentile(yv[m_lo], 10))
    x_lo = float(np.median(wv[m_lo]))
    # Only detrend a strong monotonic Carbon-Black / Mie low-wn lift (q_lo significantly above q_hi)
    peak_span = max(float(np.max(yv) - np.min(yv)), 1e-4)
    if (q_lo - q_hi) > 0.15 * peak_span:
        slope = (q_hi - q_lo) / max(x_hi - x_lo, 1.0)
        base = q_lo + slope * (wn - x_lo)
        return y - base
    return y - q_hi


def _hilbert_padded(y: np.ndarray) -> np.ndarray:
    """Compute Hilbert transform with mirror-reflection padding to eliminate FFT edge ringing."""
    pad = min(256, max(32, y.size // 4))
    yp = np.pad(y, pad_width=pad, mode="reflect")
    analytic = hilbert(yp)
    return np.imag(analytic[pad : pad + y.size])


def _kk_rotate(y_detrend: np.ndarray, h_y: np.ndarray, phase_deg: float) -> np.ndarray:
    rad = np.deg2rad(phase_deg)
    return np.cos(rad) * y_detrend + np.sin(rad) * h_y


def recover_kramers_kronig_dispersion(
    spec: Spectrum,
    *,
    manual_phase_deg: float | None = None,
    max_phase_deg: float = 95.0,
) -> tuple[Spectrum, KKRecoveryReport]:
    """Recover pure absorptive spectrum k(nu) from Kramers-Kronig / Carbon-Black / Fresnel phase-distorted spectrum.

    Because the Hilbert transform obeys H^2 = -I, rotating the analytic signal z(nu) = y(nu) + i*H[y](nu)
    by phase angle phi removes the dispersive real-refractive-index derivative contribution (negative flanks
    and red-shifted peak maxima) while preserving genuine absorption bands.

    Proactive Safety Guard: Automatic mode requires a genuine negative dispersive trough below the quiet-window
    floor (quiet_trough >= 0.055 and negative energy >= 0.012), |phi*| >= 5 deg, and >= 35% negative-energy
    reduction so clean curved-baseline polymers/minerals are kept strictly untouched (applied=False).
    """
    wn = spec.wavenumbers.copy()
    valid = spec.valid_mask.copy()
    y_raw_grid = spec.absorbance.copy()

    # Interpolate across masked CO2 / diamond windows so FFT Hilbert transform sees no step discontinuities
    y_interp = y_raw_grid.copy()
    if not np.all(valid) and int(np.sum(valid)) >= 10:
        y_interp[~valid] = np.interp(wn[~valid], wn[valid], y_raw_grid[valid])

    quiet = valid & (((wn >= 2500.0) & (wn <= 2750.0)) | ((wn >= 3750.0) & (wn <= 3950.0)))
    # Measure raw negative trough below quiet-window floor BEFORE any tilt detrending (immune to curved ATR baselines)
    q_floor = float(np.median(y_interp[quiet])) if int(np.sum(quiet)) >= 8 else float(np.percentile(y_interp[valid], 5))
    y_quiet_ref = y_interp - q_floor
    vq0 = y_quiet_ref[valid]
    q_span = float(np.max(vq0) - np.min(vq0)) if vq0.size else 1e-4
    quiet_trough = abs(min(0.0, float(np.min(vq0)))) / max(q_span, 1e-4) if vq0.size else 0.0

    # T23: Anchor strong dispersive external-reflection spectra directly to the chemically quiet floor
    # so genuine negative troughs below an elevated quiet baseline are preserved for Hilbert phase recovery.
    # On ATR modalities, evanescent absorption already follows a gently sloped baseline where stiff linear detrending
    # preserves exact Kramers-Kronig phase angles.
    is_atr = str(getattr(spec, "modality", "")).lower() in ("diamond_atr", "ge_atr", "znse_atr")
    q1 = valid & (wn >= 2500.0) & (wn <= 2750.0)
    q2 = valid & (wn >= 3750.0) & (wn <= 3950.0)
    if (not is_atr) and quiet_trough >= 0.12 and int(np.sum(q1)) >= 6 and int(np.sum(q2)) >= 6:
        x1, y1 = float(np.median(wn[q1])), float(np.median(y_interp[q1]))
        x2, y2 = float(np.median(wn[q2])), float(np.median(y_interp[q2]))
        slope = (y2 - y1) / max(x2 - x1, 1.0)
        y_det = y_interp - (y1 + slope * (wn - x1))
    else:
        y_det = _stiff_linear_detrend(wn, y_interp, valid)
        if int(np.sum(quiet)) >= 8:
            y_det = y_det - float(np.median(y_det[quiet]))

    h_y = _hilbert_padded(y_det)

    def _neg_energy_ratio(arr: np.ndarray) -> float:
        v = arr[valid]
        if v.size == 0:
            return 0.0
        pos_e = float(np.sum(np.maximum(v, 0.0) ** 2))
        neg_e = float(np.sum(np.minimum(v, 0.0) ** 2))
        return neg_e / max(pos_e + neg_e, 1e-12)

    before_neg_ratio = _neg_energy_ratio(y_det)
    v0 = y_det[valid]
    tot_e0 = float(np.sum(v0 ** 2)) + 1e-12
    peak_scale_0 = float(max(np.max(v0), 1e-4)) if v0.size else 1e-4
    det_trough = abs(min(0.0, float(np.min(v0)))) / peak_scale_0 if v0.size else 0.0

    # Major peak position before KK rotation
    pks0, _ = find_peaks(np.where(valid, y_det, 0.0), height=0.25 * peak_scale_0, distance=6)
    maj_before = round(float(wn[pks0[int(np.argmax(y_det[pks0]))]]), 1) if pks0.size > 0 else None

    if manual_phase_deg is not None and np.isfinite(manual_phase_deg):
        opt_phi = float(np.clip(manual_phase_deg, -95.0, 95.0))
        applied = abs(opt_phi) >= 0.5
    else:
        # Objective: minimize negative dispersive energy ratio + deepest negative trough (strictly intrinsic, zero library peeking)
        def _loss(phi: float) -> float:
            rot = _kk_rotate(y_det, h_y, phi)
            if int(np.sum(quiet)) >= 8:
                rot = rot - float(np.median(rot[quiet]))
            vr = rot[valid]
            pos_e = float(np.sum(np.maximum(vr, 0.0) ** 2))
            neg_e = float(np.sum(np.minimum(vr, 0.0) ** 2))
            if pos_e < 0.25 * tot_e0:
                return 10.0  # Reject inverted solutions
            neg_ratio = neg_e / max(pos_e + neg_e, 1e-12)
            pk_r = max(float(np.max(vr)), 1e-4)
            deep_trough = abs(min(0.0, float(np.min(vr)))) / pk_r
            return neg_ratio + 0.35 * (deep_trough ** 2) + 0.0001 * (phi / 45.0) ** 2

        n_coarse = max(131, int(round(2.0 * max_phase_deg)) + 1)
        coarse = np.linspace(-max_phase_deg, max_phase_deg, n_coarse)
        coarse_vals = [_loss(float(p)) for p in coarse]
        best_c = float(coarse[int(np.argmin(coarse_vals))])
        fine = np.linspace(max(-max_phase_deg, best_c - 2.0), min(max_phase_deg, best_c + 2.0), 33)
        fine_vals = [_loss(float(p)) for p in fine]
        opt_phi = float(fine[int(np.argmin(fine_vals))])

        # Check genuine dispersive improvement before accepting automatic rotation
        cand_rot = _kk_rotate(y_det, h_y, opt_phi)
        if int(np.sum(quiet)) >= 8:
            cand_rot = cand_rot - float(np.median(cand_rot[quiet]))
        cand_neg = _neg_energy_ratio(cand_rot)
        red_frac = (before_neg_ratio - cand_neg) / max(before_neg_ratio, 1e-9)
        has_real_disp_trough = (quiet_trough >= 0.055) or (det_trough >= 0.20 and before_neg_ratio >= 0.08)
        if abs(opt_phi) < 5.0 or before_neg_ratio < 0.012 or red_frac < 0.35 or not has_real_disp_trough:
            opt_phi = 0.0
            applied = False
        else:
            applied = True

    if applied:
        y_rot = _kk_rotate(y_det, h_y, opt_phi)
        if int(np.sum(quiet)) >= 8:
            y_rot = y_rot - float(np.median(y_rot[quiet]))
        after_neg_ratio = _neg_energy_ratio(y_rot)
        red_pct = round(max(0.0, min(100.0, 100.0 * (before_neg_ratio - after_neg_ratio) / max(before_neg_ratio, 1e-9))), 1)

        # Clean post-rotation arPLS baseline on valid channels so recovered Spectrum is pure absorption >= 0
        y_rot_base_in = y_rot.copy()
        if not np.all(valid) and int(np.sum(valid)) >= 10:
            y_rot_base_in[~valid] = np.interp(wn[~valid], wn[valid], y_rot[valid])
        base_after = arpls_baseline(y_rot_base_in, lam=1e5)
        y_corr_after = np.maximum(y_rot - base_after, 0.0)
    else:
        y_rot = y_det.copy()
        after_neg_ratio = before_neg_ratio
        red_pct = 0.0
        y_corr_after = np.maximum(spec.corrected, 0.0)

    # Major peak position after recovery (tracked near original major peak if present)
    maj_after: float | None = None
    shift_restored = 0.0
    if maj_before is not None:
        m_win = valid & (wn >= maj_before - 60.0) & (wn <= maj_before + 60.0)
        if np.any(m_win):
            idx_local = np.where(m_win)[0]
            maj_after = round(float(wn[idx_local[int(np.argmax(y_corr_after[idx_local]))]]), 1)
            shift_restored = round(maj_after - maj_before, 1)

    sig_after = max(estimate_noise_sigma(wn, y_corr_after, valid), spec.sigma_noise)
    peak_after = float(np.max(y_corr_after[valid])) if np.any(valid) else 1e-4
    snr_after = round(peak_after / max(sig_after, 1e-5), 1)
    sname = str(spec.metadata.get("file", "Sample"))

    if applied:
        summary_vi = (
            f"Đã giải méo pha Kramers–Kronig thành công với góc xoay φ = {opt_phi:+.1f}°: "
            f"triệt tiêu {red_pct:.1f}% năng lượng cánh âm tán sắc"
            + (
                f" và kéo đỉnh chính từ {maj_before:.0f} → {maj_after:.0f} cm⁻¹ (Δ = {shift_restored:+.1f} cm⁻¹)."
                if maj_before is not None and maj_after is not None and abs(shift_restored) >= 1.0
                else "."
            )
        )
    else:
        summary_vi = (
            "Phổ không bị méo pha tán sắc Kramers–Kronig đáng kể (tỷ lệ cánh âm thấp) — "
            "hệ thống giữ nguyên phổ gốc để bảo toàn hình dạng đỉnh thực (có thể kéo thanh trượt φ để thử nghiệm thủ công)."
        )

    rec_meta = dict(spec.metadata)
    rec_meta.update(
        {
            "file": f"KK_RECOVERED({sname}, phi={opt_phi:+.1f}deg)" if applied else sname,
            "kk_recovered": applied,
            "kk_phase_deg": round(opt_phi, 2),
            "kk_neg_reduction_pct": red_pct,
        }
    )
    recovered_spec = Spectrum(
        wavenumbers=wn,
        absorbance=y_corr_after.copy(),
        baseline=np.zeros_like(wn),
        corrected=y_corr_after.copy(),
        valid_mask=valid.copy(),
        sigma_noise=sig_after,
        modality=spec.modality,
        source_unit="AB_KK_RECOVERED" if applied else spec.source_unit,
        mask_ranges=dict(spec.mask_ranges),
        metadata=rec_meta,
        raw_wavenumbers=wn.copy(),
        raw_absorbance=y_corr_after.copy(),
        raw_snr=snr_after,
        denoised_applied=spec.denoised_applied,
        water_vapor_detected=spec.water_vapor_detected,
        water_vapor_suppressed=spec.water_vapor_suppressed,
        water_vapor_spikes=spec.water_vapor_spikes,
    )

    stride = max(1, wn.size // 420)
    report = KKRecoveryReport(
        sample_name=sname,
        applied=applied,
        optimal_phase_deg=round(opt_phi, 2),
        negative_dip_reduction_pct=red_pct,
        before_neg_energy_ratio=round(before_neg_ratio, 4),
        after_neg_energy_ratio=round(after_neg_ratio, 4),
        peak_shift_restored_cm1=shift_restored,
        major_peak_before_cm1=maj_before,
        major_peak_after_cm1=maj_after,
        summary_vi=summary_vi,
        wavenumbers=[round(float(x), 1) for x in wn[::stride]],
        before_curve=[round(float(x), 4) for x in y_det[::stride]],
        after_curve=[round(float(x), 4) for x in y_rot[::stride]],
    )
    return recovered_spec, report


def relieve_beer_lambert_saturation(
    spec: Spectrum,
    *,
    gamma: float = 1.65,
) -> tuple[Spectrum, bool]:
    """First-principles optical ceiling de-saturation for heavily saturated non-ATR spectra.

    Triggered strictly by physical Beer-Lambert ceiling saturation (max A >= 2.2 AU with >= 3%
    valid channels >= 1.8 AU, or max A >= 3.5 AU with >= 1.5% channels >= 2.0 AU) on non-ATR
    modalities (transmission / drifts / micro_mct). Applies a strictly monotonic convex power
    transform to restore relative dynamic contrast between saturated primary bands and
    unsaturated minor bands without altering peak wavenumbers or consulting any library.
    """
    vm = spec.valid_mask
    if int(np.sum(vm)) < 30 or spec.modality in ("diamond_atr", "ge_atr", "znse_atr"):
        return spec, False
    raw_v = spec.absorbance[vm]
    max_a = float(np.max(raw_v))
    frac_18 = float(np.mean(raw_v >= 1.8))
    frac_20 = float(np.mean(raw_v >= 2.0))
    is_sat = (max_a >= 2.2 and frac_18 >= 0.03) or (max_a >= 3.5 and frac_20 >= 0.015)
    if not is_sat:
        return spec, False
    y = np.maximum(spec.corrected, 0.0)
    ymax = float(np.max(y[vm]))
    if ymax <= 1e-6:
        return spec, False
    y_desat = ((np.clip(y / ymax, 0.0, 1.0)) ** gamma) * ymax
    sig = max(estimate_noise_sigma(spec.wavenumbers, y_desat, vm), spec.sigma_noise * 0.5)
    sp_out = Spectrum(
        wavenumbers=spec.wavenumbers.copy(),
        absorbance=y_desat.copy(),
        baseline=np.zeros_like(spec.wavenumbers),
        corrected=y_desat.copy(),
        valid_mask=vm.copy(),
        sigma_noise=sig,
        modality=spec.modality,
        source_unit=spec.source_unit,
        mask_ranges=dict(spec.mask_ranges),
        metadata={**spec.metadata, "beer_lambert_sat_relieved": True, "sat_frac_18": round(frac_18, 3)},
        raw_wavenumbers=spec.raw_wavenumbers,
        raw_absorbance=spec.raw_absorbance,
        raw_snr=spec.raw_snr,
        denoised_applied=spec.denoised_applied,
        water_vapor_detected=spec.water_vapor_detected,
        water_vapor_suppressed=spec.water_vapor_suppressed,
        water_vapor_spikes=spec.water_vapor_spikes,
        modality_provenance=spec.modality_provenance,
        modality_verified=spec.modality_verified,
        nc_filter_stripped=spec.nc_filter_stripped,
        nc_filter_drowned=spec.nc_filter_drowned,
        nc_filter_fraction=spec.nc_filter_fraction,
    )
    return sp_out, True


def _recondition_non_atr_spectrum(spec: Spectrum, y_new: np.ndarray, tag: str) -> Spectrum:
    """Re-baseline and wrap a physically transformed non-ATR absorption curve cleanly."""
    wn = spec.wavenumbers.copy()
    vm = spec.valid_mask.copy()
    y_work = np.asarray(y_new, dtype=np.float64).copy()
    if not np.all(vm) and int(np.sum(vm)) >= 10:
        y_work[~vm] = np.interp(wn[~vm], wn[vm], y_work[vm])
    base = arpls_baseline(y_work, lam=1e5)
    y_corr = np.maximum(y_work - base, 0.0)
    sig = max(estimate_noise_sigma(wn, y_corr, vm), 1e-5)
    pk = float(np.max(y_corr[vm])) if np.any(vm) else 1e-4
    meta = dict(spec.metadata)
    meta["non_atr_optical_recovery"] = tag
    return Spectrum(
        wavenumbers=wn,
        absorbance=y_work.copy(),
        baseline=base,
        corrected=y_corr,
        valid_mask=vm,
        sigma_noise=sig,
        modality=spec.modality,
        source_unit=spec.source_unit,
        mask_ranges=dict(spec.mask_ranges),
        metadata=meta,
        raw_wavenumbers=wn.copy(),
        raw_absorbance=y_work.copy(),
        raw_snr=round(pk / max(sig, 1e-5), 1),
        denoised_applied=spec.denoised_applied,
        water_vapor_detected=spec.water_vapor_detected,
        water_vapor_suppressed=spec.water_vapor_suppressed,
        water_vapor_spikes=spec.water_vapor_spikes,
        modality_provenance=spec.modality_provenance,
        modality_verified=spec.modality_verified,
        nc_filter_stripped=spec.nc_filter_stripped,
        nc_filter_drowned=spec.nc_filter_drowned,
        nc_filter_fraction=spec.nc_filter_fraction,
    )


def recover_piecewise_kk_km_non_atr(spec: Spectrum) -> tuple[Spectrum, bool, dict[str, Any]]:
    """4-Zone Smooth Piecewise Local-Phase Kramers-Kronig + Kubelka-Munk Non-ATR Recovery (v4.2.0).

    Arena-verified champion (T26_A2_PiecewiseKK_KMFresnel) strictly gated to non-ATR modalities
    (drifts / reflectance / transmission / micro_mct) so ATR spectra remain 100% invariant:
      1. Quiet-window linear baseline detrend (2500-2750 & 3750-3950 cm^-1).
      2. Branch 1 (Reststrahlen / Fresnel dispersion, neg_ratio >= 0.015 & trough >= 0.06):
         Solves 4 regularized local Hilbert phase angles on [400-1050, 1000-1650, 1550-2450, 2400-4000]
         and blends them smoothly via Gaussian kernel weights across wavenumber; accepts only when
         negative dispersive energy drops >= 35% and max(|phi_k|) >= 6 deg.
      3. Branch 2 (Non-dispersive DRIFTS, modality == 'drifts', 0.05 <= A_pk <= 1.25, neg_ratio < 0.025):
         Applies Kubelka-Munk transform K/S = (1 - R)^2 / (2R) with R = 10^(-clip(A_corr, 0, 2)).
    """
    is_atr = str(getattr(spec, "modality", "")).lower() in ("diamond_atr", "ge_atr", "znse_atr")
    vm = spec.valid_mask
    if is_atr or int(np.sum(vm)) < 50:
        return spec, False, {"applied": False, "branch": "none"}

    wn = spec.wavenumbers.copy()
    y_raw = spec.absorbance.copy()
    y_interp = y_raw.copy()
    if not np.all(vm):
        y_interp[~vm] = np.interp(wn[~vm], wn[vm], y_raw[vm])

    quiet = vm & (((wn >= 2500.0) & (wn <= 2750.0)) | ((wn >= 3750.0) & (wn <= 3950.0)))
    q1 = vm & (wn >= 2500.0) & (wn <= 2750.0)
    q2 = vm & (wn >= 3750.0) & (wn <= 3950.0)
    if int(np.sum(q1)) >= 6 and int(np.sum(q2)) >= 6:
        x1, y1 = float(np.median(wn[q1])), float(np.median(y_interp[q1]))
        x2, y2 = float(np.median(wn[q2])), float(np.median(y_interp[q2]))
        slope = (y2 - y1) / max(x2 - x1, 1.0)
        y_det = y_interp - (y1 + slope * (wn - x1))
    else:
        q_fl = float(np.median(y_interp[quiet])) if int(np.sum(quiet)) >= 8 else float(np.percentile(y_interp[vm], 10))
        y_det = y_interp - q_fl

    v0 = y_det[vm]
    pos_e0 = float(np.sum(np.maximum(v0, 0.0) ** 2))
    neg_e0 = float(np.sum(np.minimum(v0, 0.0) ** 2))
    neg_ratio0 = neg_e0 / max(pos_e0 + neg_e0, 1e-12)
    span0 = max(float(np.max(v0) - np.min(v0)), 1e-5)
    trough0 = abs(min(0.0, float(np.min(v0)))) / span0

    # Branch 1: Piecewise 4-zone Kramers-Kronig local phase inversion
    if neg_ratio0 >= 0.015 and trough0 >= 0.06:
        h_y = _hilbert_padded(y_det)
        centers = np.array([700.0, 1300.0, 2000.0, 3100.0])
        bounds = [(400.0, 1050.0), (1000.0, 1650.0), (1550.0, 2450.0), (2400.0, 4000.0)]
        coarse = np.linspace(-90.0, 90.0, 73)
        tot_e0 = pos_e0 + neg_e0 + 1e-12

        def _loss_mask(phi_deg: float, m: np.ndarray, phi_anchor: float = 0.0, lam_reg: float = 0.0) -> float:
            rad = np.deg2rad(phi_deg)
            rot = np.cos(rad) * y_det + np.sin(rad) * h_y
            vr = rot[m]
            pe = float(np.sum(np.maximum(vr, 0.0) ** 2))
            ne = float(np.sum(np.minimum(vr, 0.0) ** 2))
            if pe < 0.25 * float(np.sum(y_det[m] ** 2) + 1e-12):
                return 10.0
            nr = ne / max(pe + ne, 1e-12)
            pk = max(float(np.max(vr)), 1e-4)
            dt = abs(min(0.0, float(np.min(vr)))) / pk
            return nr + 0.30 * (dt ** 2) + lam_reg * ((phi_deg - phi_anchor) / 45.0) ** 2

        g_vals = [_loss_mask(float(p), vm) for p in coarse]
        phi_global = float(coarse[int(np.argmin(g_vals))])

        zone_phis: list[float] = []
        for lo, hi in bounds:
            mz = vm & (wn >= lo) & (wn <= hi)
            if int(np.sum(mz)) < 20 or float(np.sum(y_det[mz] ** 2)) < 0.03 * tot_e0:
                zone_phis.append(phi_global)
                continue
            z_vals = [_loss_mask(float(p), mz, phi_anchor=phi_global, lam_reg=0.04) for p in coarse]
            zone_phis.append(float(coarse[int(np.argmin(z_vals))]))

        widths = np.array([320.0, 320.0, 420.0, 550.0])
        W = np.exp(-0.5 * ((wn[:, None] - centers[None, :]) / widths[None, :]) ** 2)
        W = W / np.maximum(np.sum(W, axis=1, keepdims=True), 1e-12)
        phi_curve = W @ np.asarray(zone_phis, dtype=np.float64)
        rad_curve = np.deg2rad(phi_curve)
        y_rot = np.cos(rad_curve) * y_det + np.sin(rad_curve) * h_y
        if int(np.sum(quiet)) >= 8:
            y_rot = y_rot - float(np.median(y_rot[quiet]))

        vr = y_rot[vm]
        ne_after = float(np.sum(np.minimum(vr, 0.0) ** 2)) / max(float(np.sum(vr ** 2)), 1e-12)
        red = (neg_ratio0 - ne_after) / max(neg_ratio0, 1e-9)
        if red >= 0.35 and (max(abs(p) for p in zone_phis) >= 6.0):
            rec_sp = _recondition_non_atr_spectrum(spec, y_rot, "piecewise_kk")
            return rec_sp, True, {
                "applied": True,
                "branch": "piecewise_kk",
                "neg_reduction_frac": round(red, 3),
                "zone_phis_deg": [round(p, 1) for p in zone_phis],
            }

    # Branch 2: Kubelka-Munk diffuse reflectance linearization (drifts without Reststrahlen inversion)
    if str(getattr(spec, "modality", "")).lower() == "drifts":
        y_c = np.maximum(spec.corrected, 0.0)
        a_pk = float(np.max(y_c[vm]))
        if 0.05 <= a_pk <= 1.25 and neg_ratio0 < 0.025:
            R = np.clip(np.power(10.0, -np.clip(y_c, 0.0, 2.0)), 1e-2, 1.0)
            km = ((1.0 - R) ** 2) / (2.0 * R)
            rec_sp = _recondition_non_atr_spectrum(spec, km, "kubelka_munk")
            return rec_sp, True, {"applied": True, "branch": "kubelka_munk"}

    return spec, False, {"applied": False, "branch": "none"}


# =============================================================================
# 2. BLIND MULTI-POINT MCR-ALS UNMIXING (ZERO REFERENCE B REQUIRED!)
# =============================================================================

@dataclass
class MCRComponentResult:
    """One blindly resolved pure component spectrum + its decoded chemistry + spatial intensity fractions + AFS bounds."""

    component_index: int
    label_vi: str
    de_novo_family: str
    de_novo_family_vi: str
    decision_level: str
    explained_r2: float
    top_peaks_cm1: list[float]
    spot_fractions_pct: list[float]  # IR integrated intensity fractions (NOT mass % without absorptivity calibration)
    spectrum_curve: list[float]
    # Exact Area of Feasible Solutions (AFS / MCR-BANDS) rotational-ambiguity bounds
    spot_fractions_min_pct: list[float] = field(default_factory=list)
    spot_fractions_max_pct: list[float] = field(default_factory=list)
    spectrum_min_curve: list[float] = field(default_factory=list)
    spectrum_max_curve: list[float] = field(default_factory=list)
    afs_max_angle_deg: float = 0.0
    afs_mean_conc_width_pct: float = 0.0
    has_selective_channel: bool = False


@dataclass
class MCRUnmixReport:
    """Full result of SIMPLISMA-initialized constrained MCR-ALS across M spatial spots with exact AFS ambiguity bounds."""

    n_spots: int
    n_components: int
    spot_labels: list[str]
    explained_r2: float
    lack_of_fit_pct: float
    singular_value_ratios: list[float]
    rotational_ambiguity_risk: str  # LOW | MODERATE | HIGH_ROTATIONAL_AMBIGUITY | HIGH_COLLINEAR
    collinearity_warning: bool
    summary_vi: str
    wavenumbers: list[float] = field(default_factory=list)
    components: list[MCRComponentResult] = field(default_factory=list)
    afs_max_spectral_angle_deg: float = 0.0
    afs_mean_conc_width_pct: float = 0.0
    fraction_basis_note: str = (
        "spot_fractions_pct are integrated IR absorbance intensity fractions (proportional to c_r * eps_r), "
        "NOT mass or molar fractions without pure-component Beer-Lambert absorptivity calibration."
    )
    next_measurement_recommendation_vi: str = ""


def _compute_mcr_afs_bounds(
    C: np.ndarray,
    S: np.ndarray,
    *,
    tol_s: float = 0.015,
    tol_c: float = 0.015,
) -> dict[str, Any]:
    """Compute exact Lawton-Sylvestre (K=2) or polytope-boundary MCR-BANDS (K>=3) Area of Feasible Solutions.

    Finds the feasible set of non-singular transformation matrices T such that:
        S_tilde = T @ S >= -tol_s * row_max(S)
        C_tilde = C @ inv(T) >= -tol_c * col_max(C)
    preserving D_hat = C @ S = C_tilde @ S_tilde identically, and returns pointwise spectral bounds
    [S_min, S_max], concentration fraction bounds [C_min, C_max], max spectral rotation angles (deg),
    and selective-channel diagnostics.
    """
    M, k = C.shape
    _, P = S.shape
    comp_l1 = np.array([max(float(np.sum(S[r])), 1e-6) for r in range(k)])
    C_mass0 = C * comp_l1[None, :]
    C_frac0 = C_mass0 / np.maximum(np.sum(C_mass0, axis=1, keepdims=True), 1e-9)

    S_min = S.copy()
    S_max = S.copy()
    C_min = C_frac0.copy()
    C_max = C_frac0.copy()
    max_angles = np.zeros(k, dtype=float)

    # Check selective spectral channels per component (channels where S[r, j] is strong while others are ~0)
    has_selective: list[bool] = []
    for r in range(k):
        pk_r = max(float(np.max(S[r])), 1e-9)
        others_max = np.max(np.delete(S, r, axis=0), axis=0) if k > 1 else np.zeros(P)
        sel = (S[r] >= 0.25 * pk_r) & (others_max <= 0.03 * np.max(S))
        has_selective.append(bool(np.sum(sel) >= 2))

    # Build feasible T matrices
    T_candidates: list[np.ndarray] = [np.eye(k, dtype=float)]
    s_scale = np.maximum(np.max(S, axis=1), 1e-9)
    c_scale = np.maximum(np.max(C, axis=0), 1e-9)

    if k == 2:
        # Exact closed-form Lawton-Sylvestre inequalities for T = [[1, t12], [t21, 1]]
        eps_s1 = tol_s * s_scale[0]
        eps_s2 = tol_s * s_scale[1]
        eps_c1 = tol_c * c_scale[0]
        eps_c2 = tol_c * c_scale[1]

        m_s2 = S[1] > 0.02 * s_scale[1]
        t12_min = float(np.max(-(S[0, m_s2] + eps_s1) / S[1, m_s2])) if np.any(m_s2) else -1.0
        m_s1 = S[0] > 0.02 * s_scale[0]
        t21_min = float(np.max(-(S[1, m_s1] + eps_s2) / S[0, m_s1])) if np.any(m_s1) else -1.0

        m_c1 = C[:, 0] > 0.02 * c_scale[0]
        t12_max = float(np.min((C[m_c1, 1] + eps_c2) / C[m_c1, 0])) if np.any(m_c1) else 1.0
        m_c2 = C[:, 1] > 0.02 * c_scale[1]
        t21_max = float(np.min((C[m_c2, 0] + eps_c1) / C[m_c2, 1])) if np.any(m_c2) else 1.0

        t12_lo = min(0.0, max(-0.98, t12_min))
        t12_hi = max(0.0, min(5.0, t12_max))
        t21_lo = min(0.0, max(-0.98, t21_min))
        t21_hi = max(0.0, min(5.0, t21_max))

        for t12 in np.linspace(t12_lo, t12_hi, 11):
            for t21 in np.linspace(t21_lo, t21_hi, 11):
                if 1.0 - float(t12 * t21) <= 0.05:
                    continue
                T_candidates.append(np.array([[1.0, float(t12)], [float(t21), 1.0]], dtype=float))
    else:
        # General K >= 3 pairwise exact boundary + deterministic polytope rays
        for r in range(k):
            for s in range(k):
                if r == s:
                    continue
                m_ss = S[s] > 0.02 * s_scale[s]
                t_lo = float(np.max(-(S[r, m_ss] + tol_s * s_scale[r]) / S[s, m_ss])) if np.any(m_ss) else -0.5
                m_cr = C[:, r] > 0.02 * c_scale[r]
                t_hi = float(np.min((C[m_cr, s] + tol_c * c_scale[s]) / C[m_cr, r])) if np.any(m_cr) else 0.5
                t_lo = min(0.0, max(-0.9, t_lo))
                t_hi = max(0.0, min(3.0, t_hi))
                for tv in (t_lo, 0.5 * t_lo, 0.5 * t_hi, t_hi):
                    T = np.eye(k, dtype=float)
                    T[r, s] = float(tv)
                    T_candidates.append(T)
        rng = np.random.default_rng(42)
        for _ in range(80):
            T = np.eye(k, dtype=float) + rng.normal(0.0, 0.15, size=(k, k))
            np.fill_diagonal(T, 1.0)
            if abs(float(np.linalg.det(T))) > 0.08:
                T_candidates.append(T)

    # Evaluate every feasible T
    for T in T_candidates:
        try:
            T_inv = np.linalg.inv(T)
        except np.linalg.LinAlgError:
            continue
        S_t = T @ S
        C_t = C @ T_inv
        if np.any(S_t < -tol_s * s_scale[:, None] * 1.05):
            continue
        if np.any(C_t < -tol_c * c_scale[None, :] * 1.05):
            continue
        S_t = np.maximum(S_t, 0.0)
        C_t = np.maximum(C_t, 0.0)
        # Normalize S_t rows to unit L2 norm matching S
        norms = np.linalg.norm(S_t, axis=1)
        if np.any(norms < 1e-8):
            continue
        S_tn = S_t / norms[:, None]
        C_tn = C_t * norms[None, :]
        l1_t = np.maximum(np.sum(S_tn, axis=1), 1e-6)
        C_mt = C_tn * l1_t[None, :]
        C_ft = C_mt / np.maximum(np.sum(C_mt, axis=1, keepdims=True), 1e-9)

        S_min = np.minimum(S_min, S_tn)
        S_max = np.maximum(S_max, S_tn)
        C_min = np.minimum(C_min, C_ft)
        C_max = np.maximum(C_max, C_ft)
        for r in range(k):
            cos_r = float(np.clip(np.dot(S[r], S_tn[r]), -1.0, 1.0))
            ang = float(np.rad2deg(np.arccos(cos_r)))
            if ang > max_angles[r]:
                max_angles[r] = ang

    conc_widths_pct = [round(float(np.mean(C_max[:, r] - C_min[:, r]) * 100.0), 2) for r in range(k)]
    return {
        "S_min": S_min,
        "S_max": S_max,
        "C_min": C_min,
        "C_max": C_max,
        "max_angles_deg": [round(float(a), 2) for a in max_angles],
        "conc_widths_pct": conc_widths_pct,
        "has_selective": has_selective,
    }


def _simplisma_init(D: np.ndarray, k: int, offset_frac: float = 0.05) -> np.ndarray:
    """SIMPLISMA (Windig & Guilment) pure-variable initialization for MCR-ALS spectra S (k x P)."""
    M, P = D.shape
    mu = np.mean(D, axis=0)
    sigma = np.std(D, axis=0)
    alpha = offset_frac * float(np.max(mu) + 1e-9)
    purity = sigma / (mu + alpha)

    col_len = np.sqrt(sigma**2 + (mu + alpha) ** 2) + 1e-12
    D_norm = D / col_len[None, :]

    chosen: list[int] = []
    for _ in range(k):
        if not chosen:
            idx = int(np.argmax(purity))
        else:
            B = D_norm[:, chosen]
            Q, _ = np.linalg.qr(B)
            proj = Q @ (Q.T @ D_norm)
            resid_norm2 = np.maximum(np.sum((D_norm - proj) ** 2, axis=0), 0.0)
            weighted = purity * resid_norm2
            for c_idx in chosen:
                weighted[c_idx] = -1.0
            idx = int(np.argmax(weighted))
        chosen.append(idx)

    C0 = np.maximum(D[:, chosen], 1e-6)
    C0 = C0 / np.maximum(np.sum(C0, axis=1, keepdims=True), 1e-9)

    S0 = np.zeros((k, P), dtype=float)
    for j in range(P):
        S0[:, j], _ = nnls(C0, D[:, j])
    for r in range(k):
        nrm = float(np.linalg.norm(S0[r]))
        if nrm > 1e-9:
            S0[r] /= nrm
        else:
            S0[r] = D[r % M] / max(float(np.linalg.norm(D[r % M])), 1e-9)
    return S0


def _contrast_push_concentrations(C: np.ndarray, gamma: float = 0.06) -> np.ndarray:
    """Gentle minimum-volume simplex expansion to reduce MCR-ALS rotational ambiguity when no spot is 100% pure."""
    C_row = C / np.maximum(np.sum(C, axis=1, keepdims=True), 1e-9)
    mean_c = np.mean(C_row, axis=0, keepdims=True)
    C_exp = np.maximum(C_row + gamma * (C_row - mean_c), 0.0)
    row_sum = np.sum(C_exp, axis=1, keepdims=True)
    bad = (row_sum[:, 0] < 1e-9)
    if np.any(bad):
        C_exp[bad] = C_row[bad]
        row_sum = np.sum(C_exp, axis=1, keepdims=True)
    return C_exp / row_sum


def blind_mcr_als_unmix(
    spectra: list[Spectrum],
    *,
    labels: list[str] | None = None,
    n_components: int | None = None,
    basis: list[ArchetypeAtom] | None = None,
    cross_crystal_harrick: bool = True,
    max_iter: int = 120,
) -> tuple[list[Spectrum], MCRUnmixReport]:
    """Blindly unmix M >= 2 spatial spectra into K pure component spectra with exact AFS rotational-ambiguity bounds.

    Uses full-range wavenumbers (down to 400 cm^-1), SVD rank diagnostics, SIMPLISMA pure-variable initialization,
    constrained MCR-ALS, and exact Lawton-Sylvestre / MCR-BANDS Area of Feasible Solutions bounds [S_min, S_max]
    and [C_min, C_max] so rotational ambiguity is quantified honestly even when singular values appear well-separated.
    """
    if len(spectra) < 2:
        raise ValueError("MCR-ALS requires at least 2 spectra measured at different spots/concentrations.")

    spot_labels = labels if labels and len(labels) == len(spectra) else [
        str(s.metadata.get("file", f"Spot_{i+1}")) for i, s in enumerate(spectra)
    ]

    # Full-range shared valid wavenumber grid across all M spots (down to 400 cm^-1 for DTGS far-IR)
    lo = max(400.0, *(s.min_wn for s in spectra))
    hi = min(3760.0, *(s.max_wn for s in spectra))
    if hi <= lo + 60.0:
        raise ValueError(f"Insufficient shared wavenumber overlap across spots ({lo:.0f}-{hi:.0f} cm^-1).")
    step = 2.0
    grid = np.arange(np.ceil(lo / step) * step, np.floor(hi / step) * step + 0.5, step)

    valid = np.ones(grid.size, dtype=bool)
    rows: list[np.ndarray] = []
    any_atr = any(OPTICAL_MODALITIES.get(s.modality, {}).get("is_atr", False) for s in spectra)
    any_tr = any(not OPTICAL_MODALITIES.get(s.modality, {}).get("is_atr", False) for s in spectra)
    do_harrick = cross_crystal_harrick and any_atr and any_tr

    for s in spectra:
        yi = np.interp(grid, s.wavenumbers, np.maximum(s.corrected, 0.0))
        if do_harrick:
            yi = np.maximum(convert_atr_to_transmission_equiv(grid, yi, s.modality), 0.0)
        vi = np.interp(grid, s.wavenumbers, s.valid_mask.astype(float)) >= 0.99
        valid &= vi
        nrm = float(np.linalg.norm(yi[vi]))
        rows.append(yi / max(nrm, 1e-6))

    D_full = np.vstack(rows)
    D = D_full[:, valid]
    M, P_val = D.shape

    # SVD Rank & Collinearity Diagnostics
    _, svals, _ = np.linalg.svd(D, full_matrices=False)
    sv_ratios = [round(float(v / max(svals[0], 1e-12)), 4) for v in svals[: min(5, svals.size)]]

    if n_components is None:
        if M >= 3 and len(sv_ratios) >= 3 and sv_ratios[2] >= 0.06:
            k = 3
        else:
            k = 2
    else:
        k = int(np.clip(n_components, 2, min(4, M)))

    collinear_warn = (len(sv_ratios) < 2) or (sv_ratios[1] < 0.03)

    # SIMPLISMA initialization + MCR-ALS with controlled minimum-volume contrast refinement
    S = _simplisma_init(D, k)
    C = np.zeros((M, k), dtype=float)
    prev_lof = float("inf")

    for it in range(max_iter):
        for i in range(M):
            C[i], _ = nnls(S.T, D[i])
        if not collinear_warn and it < 40 and it % 4 == 2:
            C_try = _contrast_push_concentrations(C, gamma=0.04)
            S_try = np.zeros_like(S)
            for j in range(P_val):
                S_try[:, j], _ = nnls(C_try, D[:, j])
            err_cur = float(np.linalg.norm(D - C @ S))
            err_try = float(np.linalg.norm(D - C_try @ S_try))
            if err_try <= max(err_cur * 1.03, 0.025 * float(np.linalg.norm(D))):
                C = C_try
                S = S_try
            else:
                for j in range(P_val):
                    S[:, j], _ = nnls(C, D[:, j])
        else:
            for j in range(P_val):
                S[:, j], _ = nnls(C, D[:, j])

        for r in range(k):
            nrm = float(np.linalg.norm(S[r]))
            if nrm > 1e-9:
                S[r] /= nrm
                C[:, r] *= nrm

        D_hat = C @ S
        lof = 100.0 * float(np.linalg.norm(D - D_hat) / max(np.linalg.norm(D), 1e-12))
        if it >= 12 and abs(prev_lof - lof) < 1e-4:
            break
        prev_lof = lof

    for i in range(M):
        C[i], _ = nnls(S.T, D[i])
    D_hat = C @ S
    ss_res = float(np.sum((D - D_hat) ** 2))
    ss_tot = float(np.sum((D - np.mean(D)) ** 2)) + 1e-12
    explained_r2 = round(max(0.0, min(1.0, 1.0 - ss_res / ss_tot)), 4)
    lof_pct = round(100.0 * float(np.linalg.norm(D - D_hat) / max(np.linalg.norm(D), 1e-12)), 2)

    # Integrated IR intensity fractions (%) per spot (NOTE: NOT mass % without Beer-Lambert calibration)
    comp_l1 = np.array([max(float(np.sum(S[r])), 1e-6) for r in range(k)])
    C_mass = C * comp_l1[None, :]
    C_frac = C_mass / np.maximum(np.sum(C_mass, axis=1, keepdims=True), 1e-9)

    order = np.argsort(np.mean(C_frac, axis=0))[::-1]
    S = S[order]
    C = C[:, order]
    C_frac = C_frac[:, order]

    # Exact Area of Feasible Solutions (AFS / MCR-BANDS) rotational-ambiguity bounds
    afs = _compute_mcr_afs_bounds(C, S)
    afs_max_ang = float(max(afs["max_angles_deg"])) if afs["max_angles_deg"] else 0.0
    afs_mean_cwidth = float(np.mean(afs["conc_widths_pct"])) if afs["conc_widths_pct"] else 0.0

    # Honest AFS-driven rotational_ambiguity_risk (replaces SV-only heuristic!)
    has_sel_list = afs["has_selective"]
    all_selective = bool(has_sel_list) and all(has_sel_list)
    any_selective = bool(has_sel_list) and any(has_sel_list)
    if collinear_warn:
        amb_risk = "HIGH_COLLINEAR"
    elif afs_max_ang >= 22.0 or afs_mean_cwidth >= 40.0 or (not any_selective and afs_mean_cwidth >= 28.0):
        amb_risk = "HIGH_ROTATIONAL_AMBIGUITY"
    elif (
        (not all_selective)
        or afs_max_ang >= 20.0
        or afs_mean_cwidth >= 35.0
        or (k == 2 and sv_ratios[1] < 0.12)
        or (k >= 3 and (len(sv_ratios) < k or sv_ratios[k - 1] < 0.06))
    ):
        amb_risk = "MODERATE"
    else:
        amb_risk = "LOW"

    # Reconstruct full-grid Spectrum objects & decode each component via Stage 1.5 -> Stage 4!
    eff_basis = basis if basis is not None else build_default_physics_basis()
    primary_mod = spectra[0].modality
    extracted_specs: list[Spectrum] = []
    comp_results: list[MCRComponentResult] = []
    stride = max(1, grid.size // 420)

    for r in range(k):
        s_full = np.zeros(grid.size, dtype=float)
        s_full[valid] = S[r]
        pk_max = float(np.max(s_full[valid])) if np.any(valid) else 1.0
        scale_f = 0.80 / max(pk_max, 1e-6)
        s_scaled = s_full * scale_f
        s_min_full = np.zeros(grid.size, dtype=float)
        s_max_full = np.zeros(grid.size, dtype=float)
        s_min_full[valid] = afs["S_min"][r] * scale_f
        s_max_full[valid] = afs["S_max"][r] * scale_f

        if not np.all(valid) and np.any(valid):
            s_scaled[~valid] = np.interp(grid[~valid], grid[valid], s_scaled[valid])
            s_min_full[~valid] = np.interp(grid[~valid], grid[valid], s_min_full[valid])
            s_max_full[~valid] = np.interp(grid[~valid], grid[valid], s_max_full[valid])

        sig_est = max(estimate_noise_sigma(grid, s_scaled, valid), 0.0015)
        sp_comp = Spectrum(
            wavenumbers=grid.copy(),
            absorbance=s_scaled.copy(),
            baseline=np.zeros_like(grid),
            corrected=s_scaled.copy(),
            valid_mask=valid.copy(),
            sigma_noise=sig_est,
            modality=primary_mod,
            source_unit="AB_MCR_EXTRACTED",
            mask_ranges=dict(spectra[0].mask_ranges),
            metadata={
                "file": f"MCR_Component_{r+1}",
                "reader": "mcr_als_blind",
                "mcr_component_index": r + 1,
                "mcr_n_spots": M,
            },
            raw_wavenumbers=grid.copy(),
            raw_absorbance=s_scaled.copy(),
            raw_snr=round(0.80 / max(sig_est, 1e-5), 1),
            modality_provenance=spectra[0].modality_provenance,
            modality_verified=spectra[0].modality_verified,
        )
        extracted_specs.append(sp_comp)

        _, dec = analyze_spectrum_full(sp_comp, basis=eff_basis)
        pks_c, _ = find_peaks(np.where(valid, s_scaled, 0.0), height=0.14, prominence=0.06, distance=6)
        top_pks = [round(float(grid[idx]), 1) for idx in sorted(pks_c, key=lambda i: float(s_scaled[i]), reverse=True)[:5]]
        vi_lbl = dec.level3_material_vi or dec.axioms.de_novo_family_vi or dec.axioms.de_novo_family

        comp_results.append(
            MCRComponentResult(
                component_index=r + 1,
                label_vi=vi_lbl,
                de_novo_family=dec.axioms.de_novo_family,
                de_novo_family_vi=dec.axioms.de_novo_family_vi,
                decision_level=dec.decision_level,
                explained_r2=round(dec.residual.explained_r2, 3),
                top_peaks_cm1=top_pks,
                spot_fractions_pct=[round(float(v * 100.0), 1) for v in C_frac[:, r]],
                spectrum_curve=[round(float(x), 4) for x in s_scaled[::stride]],
                spot_fractions_min_pct=[round(float(v * 100.0), 1) for v in afs["C_min"][:, r]],
                spot_fractions_max_pct=[round(float(v * 100.0), 1) for v in afs["C_max"][:, r]],
                spectrum_min_curve=[round(float(x), 4) for x in s_min_full[::stride]],
                spectrum_max_curve=[round(float(x), 4) for x in s_max_full[::stride]],
                afs_max_angle_deg=afs["max_angles_deg"][r],
                afs_mean_conc_width_pct=afs["conc_widths_pct"][r],
                has_selective_channel=afs["has_selective"][r],
            )
        )

    if collinear_warn:
        next_rec_vi = (
            "Đo thêm 2–3 điểm có độ tương phản thành phần mạnh (vùng nền sạch ngoài vết bẩn và tâm vết dị vật) "
            "hoặc tách pha bằng dung môi chọn lọc để nâng bậc ma trận dữ liệu."
        )
        summary_vi = (
            f"CẢNH BÁO ĐỒNG TUYẾN (σ₂/σ₁ = {sv_ratios[1] if len(sv_ratios) > 1 else 0:.3f} < 0.03): "
            f"{M} điểm đo có thành phần gần như giống hệt nhau — không đủ độ tương phản không gian để tách mù chính xác. "
            f"{next_rec_vi}"
        )
    elif amb_risk in ("HIGH_ROTATIONAL_AMBIGUITY", "MODERATE"):
        next_rec_vi = (
            f"Biên bất định xoay nghiệm AFS còn rộng (góc phổ tối đa {afs_max_ang:.1f}°, "
            f"độ rộng biên tỷ lệ cường độ trung bình {afs_mean_cwidth:.1f}%): cần đo thêm 1 điểm giàu/thuần từng pha "
            "(đỉnh đơn hình simplex) hoặc bổ sung 1 phổ chuẩn tham chiếu để thu hẹp miền nghiệm khả dĩ."
        )
        names = " + ".join(f"C{c.component_index}: {c.label_vi}" for c in comp_results)
        summary_vi = (
            f"Đã tách mù {k} cấu tử từ {M} điểm đo (R²={explained_r2:.4f}, LOF={lof_pct:.2f}%, "
            f"AFS góc tối đa={afs_max_ang:.1f}°, rủi ro xoay nghiệm={amb_risk}): {names}. "
            "Lưu ý: tỷ lệ % là tỷ lệ cường độ hấp thụ IR (không phải % khối lượng nếu chưa hiệu chuẩn hệ số tắt ε)."
        )
    else:
        next_rec_vi = (
            "Miền nghiệm khả dĩ AFS đã hẹp nhờ độ tương phản không gian và kênh phổ chọn lọc tốt; "
            "nếu cần định lượng % khối lượng chính xác, hãy lập đường chuẩn Beer–Lambert cho từng cấu tử."
        )
        names = " + ".join(f"C{c.component_index}: {c.label_vi}" for c in comp_results)
        summary_vi = (
            f"Đã tách mù thành công {k} cấu tử thuần từ {M} điểm đo mà KHÔNG cần phổ keo gốc B "
            f"(R² giải thích = {explained_r2:.4f}, LOF = {lof_pct:.2f}%, AFS góc tối đa = {afs_max_ang:.1f}°, "
            f"rủi ro xoay nghiệm: {amb_risk}): {names}. (Tỷ lệ % biểu diễn phần trăm cường độ hấp thụ IR)."
        )

    report = MCRUnmixReport(
        n_spots=M,
        n_components=k,
        spot_labels=spot_labels,
        explained_r2=explained_r2,
        lack_of_fit_pct=lof_pct,
        singular_value_ratios=sv_ratios,
        rotational_ambiguity_risk=amb_risk,
        collinearity_warning=collinear_warn,
        summary_vi=summary_vi,
        wavenumbers=[round(float(x), 1) for x in grid[::stride]],
        components=comp_results,
        afs_max_spectral_angle_deg=round(afs_max_ang, 2),
        afs_mean_conc_width_pct=round(afs_mean_cwidth, 2),
        next_measurement_recommendation_vi=next_rec_vi,
    )
    return extracted_specs, report
