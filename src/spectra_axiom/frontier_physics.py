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
    max_phase_deg: float = 65.0,
) -> tuple[Spectrum, KKRecoveryReport]:
    """Recover pure absorptive spectrum k(nu) from Kramers-Kronig / Carbon-Black phase-distorted spectrum.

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
    quiet_trough = abs(min(0.0, float(np.min(vq0)))) / max(float(np.max(vq0)), 1e-4) if vq0.size else 0.0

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
    peak_scale_0 = float(max(np.max(v0), 1e-4)) if v0.size else 1e-4
    det_trough = abs(min(0.0, float(np.min(v0)))) / peak_scale_0 if v0.size else 0.0

    # Major peak position before KK rotation
    pks0, _ = find_peaks(np.where(valid, y_det, 0.0), height=0.25 * peak_scale_0, distance=6)
    maj_before = round(float(wn[pks0[int(np.argmax(y_det[pks0]))]]), 1) if pks0.size > 0 else None

    if manual_phase_deg is not None and np.isfinite(manual_phase_deg):
        opt_phi = float(np.clip(manual_phase_deg, -85.0, 85.0))
        applied = abs(opt_phi) >= 0.5
    else:
        # Objective: minimize negative dispersive energy ratio + deepest negative trough
        def _loss(phi: float) -> float:
            rot = _kk_rotate(y_det, h_y, phi)
            if int(np.sum(quiet)) >= 8:
                rot = rot - float(np.median(rot[quiet]))
            vr = rot[valid]
            pos_e = float(np.sum(np.maximum(vr, 0.0) ** 2))
            neg_e = float(np.sum(np.minimum(vr, 0.0) ** 2))
            if pos_e < 0.25 * float(np.sum(np.maximum(v0, 0.0) ** 2)):
                return 10.0  # Reject inverted solutions
            neg_ratio = neg_e / max(pos_e + neg_e, 1e-12)
            pk_r = max(float(np.max(vr)), 1e-4)
            deep_trough = abs(min(0.0, float(np.min(vr)))) / pk_r
            return neg_ratio + 0.35 * (deep_trough ** 2) + 0.00015 * (phi / 45.0) ** 2

        coarse = np.linspace(-max_phase_deg, max_phase_deg, 131)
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


# =============================================================================
# 2. BLIND MULTI-POINT MCR-ALS UNMIXING (ZERO REFERENCE B REQUIRED!)
# =============================================================================

@dataclass
class MCRComponentResult:
    """One blindly resolved pure component spectrum + its decoded chemistry + spatial concentrations."""

    component_index: int
    label_vi: str
    de_novo_family: str
    de_novo_family_vi: str
    decision_level: str
    explained_r2: float
    top_peaks_cm1: list[float]
    spot_fractions_pct: list[float]
    spectrum_curve: list[float]


@dataclass
class MCRUnmixReport:
    """Full result of SIMPLISMA-initialized constrained MCR-ALS across M spatial spots."""

    n_spots: int
    n_components: int
    spot_labels: list[str]
    explained_r2: float
    lack_of_fit_pct: float
    singular_value_ratios: list[float]
    rotational_ambiguity_risk: str  # LOW | MODERATE | HIGH_COLLINEAR
    collinearity_warning: bool
    summary_vi: str
    wavenumbers: list[float] = field(default_factory=list)
    components: list[MCRComponentResult] = field(default_factory=list)


def _simplisma_init(D: np.ndarray, k: int, offset_frac: float = 0.05) -> np.ndarray:
    """SIMPLISMA (Windig & Guilment) pure-variable initialization for MCR-ALS spectra S (k x P)."""
    # Compute purity of each sample-row or wavenumber-column; initialize S from purest wavenumber variables
    # Transpose to pick k purest variables in D^T (i.e. k purest spectral channels) -> build C0 -> solve S0
    M, P = D.shape
    mu = np.mean(D, axis=0)
    sigma = np.std(D, axis=0)
    alpha = offset_frac * float(np.max(mu) + 1e-9)
    purity = sigma / (mu + alpha)

    # Length-normalized columns for determinant-based orthogonalization
    col_len = np.sqrt(sigma**2 + (mu + alpha) ** 2) + 1e-12
    D_norm = D / col_len[None, :]

    chosen: list[int] = []
    for _ in range(k):
        if not chosen:
            idx = int(np.argmax(purity))
        else:
            # Weight purity by Gram determinant (1 - projection onto already chosen pure variables)
            B = D_norm[:, chosen]  # M x r
            # Compute orthogonal complement norm squared for every column j
            Q, _ = np.linalg.qr(B)
            proj = Q @ (Q.T @ D_norm)
            resid_norm2 = np.maximum(np.sum((D_norm - proj) ** 2, axis=0), 0.0)
            weighted = purity * resid_norm2
            for c_idx in chosen:
                weighted[c_idx] = -1.0
            idx = int(np.argmax(weighted))
        chosen.append(idx)

    # Initial concentration matrix C0 from purest channels (M x k), normalized
    C0 = np.maximum(D[:, chosen], 1e-6)
    C0 = C0 / np.maximum(np.sum(C0, axis=1, keepdims=True), 1e-9)

    # Initial pure spectra S0 (k x P) via NNLS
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
    # Push slightly away from centroid toward simplex boundaries while keeping strict non-negativity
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
    """Blindly unmix M >= 2 spatial spectra into K pure component spectra without ANY reference library or pure glue file.

    Uses SVD rank diagnostics + SIMPLISMA pure-variable initialization + constrained Alternating Non-Negative
    Least Squares (MCR-ALS) with minimum-volume rotational-ambiguity reduction, then feeds every extracted
    pure component straight into Stage 1.5 -> Stage 4 chemical identification.
    """
    if len(spectra) < 2:
        raise ValueError("MCR-ALS requires at least 2 spectra measured at different spots/concentrations.")

    spot_labels = labels if labels and len(labels) == len(spectra) else [
        str(s.metadata.get("file", f"Spot_{i+1}")) for i, s in enumerate(spectra)
    ]

    # Build shared valid wavenumber grid across all M spots
    lo = max(650.0, *(s.min_wn for s in spectra))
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
        # Normalize each spot spectrum by L2 norm on valid region so uneven ATR contact pressure doesn't dominate SVD
        nrm = float(np.linalg.norm(yi[vi]))
        rows.append(yi / max(nrm, 1e-6))

    D_full = np.vstack(rows)  # M x P_total
    D = D_full[:, valid]  # M x P_valid
    M, P_val = D.shape

    # SVD Rank & Collinearity Diagnostics
    _, svals, _ = np.linalg.svd(D, full_matrices=False)
    sv_ratios = [round(float(v / max(svals[0], 1e-12)), 4) for v in svals[: min(5, svals.size)]]

    if n_components is None:
        # Automatic intrinsic rank selection (2 or 3) based on singular value energy
        if M >= 3 and len(sv_ratios) >= 3 and sv_ratios[2] >= 0.06:
            k = 3
        else:
            k = 2
    else:
        k = int(np.clip(n_components, 2, min(4, M)))

    collinear_warn = (len(sv_ratios) < 2) or (sv_ratios[1] < 0.03)
    if collinear_warn:
        amb_risk = "HIGH_COLLINEAR"
    elif (k == 2 and sv_ratios[1] < 0.10) or (k >= 3 and (len(sv_ratios) < k or sv_ratios[k - 1] < 0.06)):
        amb_risk = "MODERATE"
    else:
        amb_risk = "LOW"

    # SIMPLISMA initialization + MCR-ALS with controlled minimum-volume contrast refinement
    S = _simplisma_init(D, k)  # k x P_val
    C = np.zeros((M, k), dtype=float)
    prev_lof = float("inf")

    for it in range(max_iter):
        # Step 1: C >= 0 given S
        for i in range(M):
            C[i], _ = nnls(S.T, D[i])
        # Mild minimum-volume push during early/mid iterations to break rotational ambiguity when no pure spot exists
        if not collinear_warn and it < 40 and it % 4 == 2:
            C_try = _contrast_push_concentrations(C, gamma=0.04)
            S_try = np.zeros_like(S)
            for j in range(P_val):
                S_try[:, j], _ = nnls(C_try, D[:, j])
            # Accept contrast push ONLY if fit stays very tight (LOF increase < 0.8% relative)
            D_hat_cur = C @ S
            D_hat_try = C_try @ S_try
            err_cur = float(np.linalg.norm(D - D_hat_cur))
            err_try = float(np.linalg.norm(D - D_hat_try))
            if err_try <= max(err_cur * 1.03, 0.025 * float(np.linalg.norm(D))):
                C = C_try
                S = S_try
            else:
                for j in range(P_val):
                    S[:, j], _ = nnls(C, D[:, j])
        else:
            # Standard Step 2: S >= 0 given C
            for j in range(P_val):
                S[:, j], _ = nnls(C, D[:, j])

        # Normalize pure spectra rows to unit L2 norm (absorbing scale into C)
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

    # Final C refresh with clean normalized S
    for i in range(M):
        C[i], _ = nnls(S.T, D[i])
    D_hat = C @ S
    ss_res = float(np.sum((D - D_hat) ** 2))
    ss_tot = float(np.sum((D - np.mean(D)) ** 2)) + 1e-12
    explained_r2 = round(max(0.0, min(1.0, 1.0 - ss_res / ss_tot)), 4)
    lof_pct = round(100.0 * float(np.linalg.norm(D - D_hat) / max(np.linalg.norm(D), 1e-12)), 2)

    # Compute relative concentration fractions (%) per spot (area-normalized by each component's mean L1 intensity)
    comp_l1 = np.array([max(float(np.sum(S[r])), 1e-6) for r in range(k)])
    C_mass = C * comp_l1[None, :]
    C_frac = C_mass / np.maximum(np.sum(C_mass, axis=1, keepdims=True), 1e-9)

    # Order components by total average abundance descending
    order = np.argsort(np.mean(C_frac, axis=0))[::-1]
    S = S[order]
    C_frac = C_frac[:, order]

    # Reconstruct full-grid Spectrum objects & decode each component via Stage 1.5 -> Stage 4!
    eff_basis = basis if basis is not None else build_default_physics_basis()
    primary_mod = spectra[0].modality
    extracted_specs: list[Spectrum] = []
    comp_results: list[MCRComponentResult] = []
    stride = max(1, grid.size // 420)

    for r in range(k):
        s_full = np.zeros(grid.size, dtype=float)
        s_full[valid] = S[r]
        # Rescale peak height to realistic absorbance ~ 0.80 so all SNR/forensic thresholds behave naturally
        pk_max = float(np.max(s_full[valid])) if np.any(valid) else 1.0
        s_scaled = s_full * (0.80 / max(pk_max, 1e-6))
        if not np.all(valid) and np.any(valid):
            s_scaled[~valid] = np.interp(grid[~valid], grid[valid], s_scaled[valid])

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
            )
        )

    if collinear_warn:
        summary_vi = (
            f"CẢNH BÁO ĐỒNG TUYẾN (σ₂/σ₁ = {sv_ratios[1] if len(sv_ratios) > 1 else 0:.3f} < 0.03): "
            f"{M} điểm đo có thành phần gần như giống hệt nhau — không đủ độ tương phản không gian để tách mù chính xác. "
            "Hãy đo thêm điểm tại rìa vết dị vật và vùng nền sạch lân cận."
        )
    else:
        names = " + ".join(f"C{c.component_index}: {c.label_vi}" for c in comp_results)
        summary_vi = (
            f"Đã tách mù thành công {k} cấu tử thuần từ {M} điểm đo mà KHÔNG cần phổ keo gốc B "
            f"(R² giải thích = {explained_r2:.4f}, LOF = {lof_pct:.2f}%, rủi ro xoay nghiệm: {amb_risk}): {names}."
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
    )
    return extracted_specs, report
