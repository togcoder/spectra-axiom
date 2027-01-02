"""Full-Spectrum Forensics, Basis Purity Auditing, Second-Derivative Shoulder Finder & Microstructure Diagnostics (v0.4)."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

import numpy as np
from spectra_axiom._fast_dsp import find_peaks, median_filter_1d, peak_widths, savgol_filter

from spectra_axiom.axioms import AxiomDiagnostics
from spectra_axiom.opus_io import Spectrum
from spectra_axiom.quant_assay import format_unvalidated_gauge_warning
from spectra_axiom.rules_l1 import Level1Report


@dataclass
class MeasurementForensics:
    """Audit of raw OPUS binary metadata, optical quality, adversarial artifacts, and crystal guidance."""

    quality_grade: str  # PASS | CAUTION | SATURATED_OR_CORRUPTED | LOW_SNR_UNRELIABLE | IR_INACTIVE_SUSPECT
    max_raw_absorbance: float
    min_raw_absorbance: float
    optical_saturation: bool
    saturated_wavenumbers_cm1: list[float] = field(default_factory=list)
    negative_artifact: bool = False
    straight_line_co2_edited: bool = False
    baseline_tilt_mie: float = 0.0
    mie_scattering_warning: bool = False
    far_ir_available: bool = False
    high_res_available: bool = False
    resolution_cm1: float | None = None
    raw_grid_step_cm1: float | None = None
    spectral_range_cm1: tuple[float, float] = (650.0, 4000.0)
    his_operations: list[str] = field(default_factory=list)
    decoded_sample_name: str = ""
    decoded_origin: str = ""
    warnings: list[str] = field(default_factory=list)
    # v0.5 Proactive Adversarial Interceptors
    raw_snr: float = 0.0
    low_snr_unreliable: bool = False
    denoised_applied: bool = False
    water_vapor_interference: bool = False
    water_vapor_suppressed: bool = False
    negative_ghost_peaks_cm1: list[float] = field(default_factory=list)
    negative_ghost_diagnosis_vi: str = ""
    dispersive_distortion: bool = False
    ir_inactive_suspect: bool = False
    recommended_crystal: str = ""


@dataclass
class MaterialMicrostructure:
    """Deep physical-chemistry signals extracted across the full 500-3800 cm^-1 window."""

    far_ir_signatures: list[str] = field(default_factory=list)
    mineral_oh_signatures: list[str] = field(default_factory=list)
    pp_isotacticity_index: float | None = None  # A998 / A973
    pet_crystallinity_index: float | None = None  # A1340 / A1410
    pe_hdpe_doublet_730: bool = False
    carbonyl_aging_index: float | None = None  # A1715 / A1460 on hydrocarbon/polyolefin
    abs_butadiene_retention: float | None = None  # A966 / A700 on styrenic/ABS
    atr_depth_ratio_hi_lo: float | None = None  # I(2800-3050) / I(950-1500)
    surface_layer_hint: str = ""
    second_deriv_shoulders_cm1: list[float] = field(default_factory=list)
    thin_film_thickness_um: float | None = None
    thin_film_fringe_period_cm1: float | None = None
    notes: list[str] = field(default_factory=list)


@dataclass
class BasisPurityAudit:
    """Automated purity & optical integrity audit for a candidate reference .0 file during Basis Building."""

    filename: str
    slot_id: str
    status: str  # CLEAN | WARNING | REJECT_RECOMMENDED
    issues: list[str] = field(default_factory=list)


def _raw_arrays(spec: Spectrum) -> tuple[np.ndarray, np.ndarray]:
    if spec.raw_wavenumbers is not None and spec.raw_absorbance is not None and spec.raw_wavenumbers.size >= 10:
        return spec.raw_wavenumbers, spec.raw_absorbance
    return spec.wavenumbers, spec.absorbance


def _band_max(wn: np.ndarray, y: np.ndarray, lo: float, hi: float) -> float:
    m = (wn >= lo) & (wn <= hi)
    if not np.any(m):
        return 0.0
    return float(max(0.0, float(np.max(y[m]))))


def _band_peak(
    wn: np.ndarray,
    y: np.ndarray,
    scale: float,
    sigma: float,
    lo: float,
    hi: float,
    *,
    min_rel_h: float = 0.06,
    min_rel_p: float = 0.03,
) -> tuple[float, float, float] | None:
    m = (wn >= max(lo - 40.0, float(wn[0]))) & (wn <= min(hi + 40.0, float(wn[-1])))
    if int(np.sum(m)) < 7:
        return None
    w_seg = wn[m]
    y_seg = y[m]
    dx = float(np.median(np.diff(w_seg))) if w_seg.size > 1 else 2.0
    pks, props = find_peaks(
        y_seg,
        height=max(min_rel_h * scale, 4.0 * sigma),
        prominence=max(min_rel_p * scale, 2.5 * sigma),
        distance=max(2, int(round(5.0 / max(dx, 0.4)))),
    )
    if pks.size == 0:
        return None
    widths = peak_widths(y_seg, pks, rel_height=0.5)[0] * dx
    best: tuple[float, float, float, float] | None = None
    for i, idx in enumerate(pks):
        pos = float(w_seg[idx])
        if lo <= pos <= hi:
            rel_h = float(y_seg[idx] / scale)
            prom = float(props["prominences"][i] / scale)
            if best is None or prom > best[0]:
                best = (prom, pos, rel_h, float(widths[i]))
    return (best[1], best[2], best[3]) if best is not None else None


def _diagnose_ghost_peak_vi(pos_cm1: float) -> str:
    if 2800.0 <= pos_cm1 <= 2980.0:
        return f"dầu/mỡ hydrocarbon ({pos_cm1:.0f} cm⁻¹)"
    if 1245.0 <= pos_cm1 <= 1275.0 or 980.0 <= pos_cm1 <= 1120.0:
        return f"dầu Silicone / bụi Silicat ({pos_cm1:.0f} cm⁻¹)"
    if 1690.0 <= pos_cm1 <= 1765.0:
        return f"cặn keo Ester/Acrylic ({pos_cm1:.0f} cm⁻¹)"
    if 3150.0 <= pos_cm1 <= 3600.0:
        return f"ẩm/nước đọng ({pos_cm1:.0f} cm⁻¹)"
    return f"tạp chất nền ({pos_cm1:.0f} cm⁻¹)"


def evaluate_measurement_forensics(spec: Spectrum) -> MeasurementForensics:
    """Inspect binary OPUS history flags, optical saturation, SNR, water vapor, ghost peaks, KK dispersion, and IR-inactivity."""
    raw_wn, raw_y = _raw_arrays(spec)
    meta = spec.metadata or {}

    max_a = round(float(np.max(raw_y)), 4)
    min_a = round(float(np.min(raw_y)), 4)
    opt_sat = max_a > 1.80

    sat_wns: list[float] = []
    if opt_sat:
        sat_mask = raw_y > 1.80
        if np.any(sat_mask):
            pks, _ = find_peaks(raw_y, height=1.80, distance=max(3, int(round(20.0 / max(float(np.median(np.diff(raw_wn))), 0.5)))))
            sat_wns = [round(float(raw_wn[i]), 1) for i in pks[:6]]
            if not sat_wns:
                sat_wns = [round(float(raw_wn[int(np.argmax(raw_y))]), 1)]

    # Straight-line CO2 editing detector on raw data (2305-2375 cm^-1)
    m_co2 = (raw_wn >= 2305.0) & (raw_wn <= 2375.0)
    co2_flat = False
    if int(np.sum(m_co2)) >= 15:
        d2_co2 = np.abs(np.diff(raw_y[m_co2], n=2))
        if float(np.max(d2_co2)) < 1e-5:
            co2_flat = True

    # Baseline tilt (Rayleigh / Mie scattering or Carbon-Black low-wn rising absorption)
    wn = spec.wavenumbers
    y = spec.corrected
    vm = spec.valid_mask
    scale = spec.peak_scale
    b_lo = float(np.median(spec.baseline[(wn >= 700.0) & (wn <= 820.0)])) if np.any((wn >= 700.0) & (wn <= 820.0)) else 0.0
    b_hi = float(np.median(spec.baseline[(wn >= 3650.0) & (wn <= 3900.0)])) if np.any((wn >= 3650.0) & (wn <= 3900.0)) else 0.0
    tilt = round(b_hi - b_lo, 4)
    mie_warn = abs(tilt) > 0.20

    # Parse HIS operations
    his_str = str(meta.get("HIS", "") or "")
    his_ops: list[str] = []
    for label, kw in [
        ("%T → Absorbance", "%transmittance->absorbance"),
        ("Ratio vs Background", "ratio against background"),
        ("Baseline Corrected", "baseline"),
        ("Subtraction / Addition", "subtraction or addition"),
        ("Straight-Line Edit", "straight line"),
        ("ATR Corrected", "atr"),
        ("Smoothed", "smooth"),
        ("Atmospheric Comp.", "atmospheric"),
    ]:
        if kw in his_str.lower():
            his_ops.append(label)

    res_val: float | None = None
    if meta.get("RES") is not None:
        try:
            res_val = round(float(meta["RES"]), 2)
        except (TypeError, ValueError):
            res_val = None

    raw_step = round(float(np.median(np.diff(raw_wn))), 3) if raw_wn.size > 1 else None
    far_ir = float(raw_wn[0]) <= 560.0
    high_res = (res_val is not None and res_val <= 2.5) or (raw_step is not None and raw_step <= 1.2)

    # v0.5 Proactive Adversarial Interceptors
    raw_snr = round(float(spec.raw_snr if spec.raw_snr > 0 else scale / max(spec.sigma_noise, 1e-6)), 1)
    raw_sig = scale / max(raw_snr, 1e-3)
    low_snr_unreliable = raw_snr < 10.0

    # Noise-scaled sustained negative dip artifact (5-pt rolling median prevents single Gaussian noise spikes at SNR~20 from tripping SATURATED)
    if raw_y.size >= 5:
        raw_med5 = median_filter_1d(raw_y, size=5, mode="nearest")
        min_a_sustained = float(np.min(raw_med5))
    else:
        min_a_sustained = min_a
    neg_art = min_a_sustained < min(-0.05, -4.5 * raw_sig)

    # Quiet reference floor from chemically empty windows (2500-2750 & 3750-3950 cm^-1) + 5th-percentile stiff linear baseline
    if np.sum(vm) >= 20:
        w_v = wn[vm]
        y_v = spec.absorbance[vm]
        q_lo = float(np.percentile(y_v[w_v <= np.percentile(w_v, 25)], 5))
        q_hi = float(np.percentile(y_v[w_v >= np.percentile(w_v, 75)], 5))
        x_lo = float(np.median(w_v[w_v <= np.percentile(w_v, 25)]))
        x_hi = float(np.median(w_v[w_v >= np.percentile(w_v, 75)]))
        slope_lin = (q_hi - q_lo) / max(x_hi - x_lo, 1.0)
        stiff_base = q_lo + slope_lin * (wn - x_lo)
        y_stiff = spec.absorbance - stiff_base
        quiet_mask = vm & (((wn >= 2500.0) & (wn <= 2750.0)) | ((wn >= 3750.0) & (wn <= 3950.0)))
        quiet_floor = float(np.median(spec.absorbance[quiet_mask])) if int(np.sum(quiet_mask)) >= 8 else float(np.percentile(y_v, 5))
    else:
        y_stiff = y.copy()
        quiet_floor = 0.0

    # Interceptor A: Dirty ATR Crystal Background / Negative Ghost Peaks (must genuinely dip below quiet zero floor!)
    neg_ghost_wns: list[float] = []
    neg_ghost_diag = ""
    if np.any(vm):
        y_neg = np.where(vm, quiet_floor - spec.absorbance, 0.0)
        gpks, _ = find_peaks(
            y_neg,
            height=max(0.14 * scale, 0.04, 5.5 * raw_sig),
            prominence=max(0.10 * scale, 0.03, 4.5 * raw_sig),
            distance=8,
            width=(2, 45),
        )
        # Keep only dips that are ALSO genuinely negative relative to the 5th-percentile stiff baseline
        true_gpks = [idx for idx in gpks if float(y_stiff[idx]) < -max(0.035, 4.5 * raw_sig)]
        if true_gpks:
            ranked_g = sorted(true_gpks, key=lambda idx: float(y_neg[idx]), reverse=True)[:4]
            neg_ghost_wns = [round(float(wn[idx]), 1) for idx in ranked_g]
            neg_ghost_diag = "Nghi tinh thể ATR dính cặn khi quét nền (bóng âm ngược): " + ", ".join(
                _diagnose_ghost_peak_vi(w) for w in neg_ghost_wns[:3]
            )

    # Interceptor B: Kramers-Kronig / Carbon-Black Anomalous Dispersion on Diamond ATR
    disp_dist = False
    pks_main, _ = find_peaks(
        np.where(vm, y, 0.0),
        height=max(0.20 * scale, 5.0 * spec.sigma_noise),
        prominence=max(0.10 * scale, 4.0 * spec.sigma_noise),
        distance=6,
    )
    if pks_main.size > 0 and spec.modality in ("diamond_atr", "znse_atr"):
        for idx in pks_main[np.argsort(y[pks_main])[::-1][:3]]:
            pk_wn = float(wn[idx])
            pk_h = float(y[idx])
            flank = vm & (wn >= pk_wn + 8.0) & (wn <= pk_wn + 90.0)
            if np.any(flank):
                flank_min = float(np.min(y_stiff[flank]))
                flank_raw = float(np.min(spec.absorbance[flank]))
                if (
                    flank_min < -0.08 * pk_h
                    and flank_min < min(-0.025, -4.5 * raw_sig)
                    and flank_raw < quiet_floor - 0.02
                ):
                    disp_dist = True
                    break
    # Also flag heavy carbon-black low-wn rising absorption (tilt < -0.13 with weak organic peaks)
    if not disp_dist and tilt < -0.13 and scale < 0.35 and pks_main.size <= 10:
        disp_dist = True

    # T23 First-Principles Modality-Agnostic Dispersive Detection (External/Specular Reflection, DRIFTS, Micro-MCT, ATR):
    # Checks genuine dispersive troughs dipping below the chemically quiet floor (2500-2750 / 3750-3950 cm^-1)
    # on either flank (+-8..95 cm^-1) of top prominent peaks.
    if not disp_dist and not low_snr_unreliable and int(np.sum(vm)) >= 30:
        q_mask_kk = vm & (((wn >= 2500.0) & (wn <= 2750.0)) | ((wn >= 3750.0) & (wn <= 3950.0)))
        if int(np.sum(q_mask_kk)) >= 8:
            qf_kk = float(np.median(spec.absorbance[q_mask_kk]))
            yq_kk = spec.absorbance - qf_kk
            vq_kk = yq_kk[vm]
            q_span_kk = float(np.max(vq_kk) - np.min(vq_kk))
            if q_span_kk >= 0.04:
                dip_frac_kk = abs(min(0.0, float(np.min(vq_kk)))) / max(q_span_kk, 1e-4)
                if dip_frac_kk >= 0.14:
                    pks_kk, _ = find_peaks(
                        np.where(vm, np.maximum(yq_kk, 0.0), 0.0),
                        height=max(0.16 * q_span_kk, 5.0 * raw_sig),
                        prominence=max(0.08 * q_span_kk, 4.0 * raw_sig),
                        distance=6,
                    )
                    if pks_kk.size > 0:
                        for idx in pks_kk[np.argsort(yq_kk[pks_kk])[::-1][:4]]:
                            pk_wn = float(wn[idx])
                            pk_h = float(yq_kk[idx])
                            for lo_f, hi_f in ((pk_wn + 8.0, pk_wn + 95.0), (pk_wn - 95.0, pk_wn - 8.0)):
                                flank = vm & (wn >= lo_f) & (wn <= hi_f)
                                if np.any(flank):
                                    f_min = float(np.min(yq_kk[flank]))
                                    if f_min < -0.14 * pk_h and f_min < -max(0.035, 5.0 * raw_sig):
                                        disp_dist = True
                                        break
                            if disp_dist:
                                break

    # Interceptor C: IR-Inactive / Pure Metal / Pure Carbon-Black / No-Contact Flat Spectrum Gate
    raw_dyn = float(np.percentile(y_stiff[vm], 99) - np.percentile(y_stiff[vm], 1)) if np.sum(vm) >= 20 else scale
    ir_inactive = (scale < 0.012 and raw_dyn < 0.018) or (scale < 0.008)

    # Proactive Hardware / Crystal Recommendation
    rec_crystal = ""
    if ir_inactive:
        rec_crystal = "Nghi vật liệu không hoạt động IR (kim loại / muội than thuần / tiếp xúc hở) → Kiểm tra tiếp xúc ATR hoặc chuyển SEM-EDS / XRF."
    elif disp_dist:
        rec_crystal = "Khuyến nghị chuyển sang đầu đo Germanium (Ge ATR, n=4.0) để triệt tiêu méo đỉnh tán sắc mẫu đen / chiết suất cao."
    elif low_snr_unreliable:
        rec_crystal = "SNR < 10 quá nhiễu → Tăng số lần quét lên 64–128 scans, vệ sinh tinh thể và tăng lực ép ATR."
    elif scale < 0.05:
        rec_crystal = "Tín hiệu vi mẫu yếu (A < 0.05) → Khuyến nghị dùng Cell nén kim cương (truyền qua) hoặc Micro-ATR Ge, tăng 64–128 scans."
    elif spec.modality == "diamond_atr" and not far_ir:
        rec_crystal = "Đang dùng Diamond ATR: nếu cần đọc rõ C≡N (ABS/NBR) hoặc N=C=O (keo PU) bị che vùng 1900–2235 cm⁻¹, hãy đo bổ sung bằng đầu Ge ATR."

    warnings: list[str] = []
    if ir_inactive:
        warnings.append(
            f"Phổ phẳng/không có đỉnh hấp thụ lưỡng cực rõ (peak = {scale:.4f}, SNR = {raw_snr:.1f}): nghi kim loại, muội than thuần hoặc đầu đo chưa chạm mẫu."
        )
    if low_snr_unreliable:
        warnings.append(
            f"Tín hiệu quá nhiễu (Raw SNR = {raw_snr:.1f} < 10): hệ thống tự động khóa suy luận sâu (LEVEL_3) để chống đoán bừa."
        )
    elif spec.denoised_applied:
        warnings.append(
            f"Tín hiệu nhiễu trung bình (Raw SNR = {raw_snr:.1f} < 28): đã tự bật bộ lọc Savitzky–Golay bảo toàn hình dạng đỉnh."
        )
    if spec.water_vapor_detected:
        wv_msg = (
            f"Phát hiện răng cưa hơi nước khí quyển ({spec.water_vapor_spikes} gai nhọn vùng 1380–1880 / 3550–3920 cm⁻¹)"
            + (" → đã tự động khử nhiễu hơi nước." if spec.water_vapor_suppressed else ".")
        )
        warnings.append(wv_msg)
    if neg_ghost_wns:
        warnings.append(neg_ghost_diag)
    if disp_dist:
        warnings.append(
            "Phát hiện méo đỉnh tán sắc Kramers–Kronig / nền tăng thấp đặc trưng của mẫu đen pha muội than (Carbon Black) trên đầu Diamond ATR."
        )
    if opt_sat:
        warnings.append(
            f"Bão hòa quang học (Max A = {max_a:.2f} > 1.80 tại {sat_wns} cm⁻¹): đỉnh bị cắt đầu, định luật Beer-Lambert suy giảm (đã tự giảm trọng số khi tách hỗn hợp)."
        )
    if neg_art:
        warnings.append(
            f"Hố âm sâu (Min A = {min_a:.3f} < -0.05): dấu hiệu trừ nền quá tay hoặc tinh thể ATR bẩn khi quét nền."
        )
    if co2_flat:
        warnings.append("Phát hiện đoạn CO₂ (2305–2375 cm⁻¹) đã bị vẽ đường thẳng xóa tay trước khi lưu tệp.")
    if mie_warn:
        warnings.append(
            f"Độ nghiêng nền tán xạ lớn (Δbase = {tilt:+.2f}): bề mặt mẫu gồ ghề (tán xạ Mie) hoặc lực ép đầu dò ATR chưa đủ."
        )
    if "Subtraction / Addition" in his_ops:
        warnings.append("Tệp từng qua phép trừ/cộng phổ (HIS: Subtraction/Addition) trước khi xuất.")

    if ir_inactive:
        grade = "IR_INACTIVE_SUSPECT"
    elif low_snr_unreliable:
        grade = "LOW_SNR_UNRELIABLE"
    elif opt_sat or neg_art or bool(neg_ghost_wns):
        grade = "SATURATED_OR_CORRUPTED"
    elif mie_warn or co2_flat or disp_dist or spec.water_vapor_detected or spec.denoised_applied or "Subtraction / Addition" in his_ops:
        grade = "CAUTION"
    else:
        grade = "PASS"

    return MeasurementForensics(
        quality_grade=grade,
        max_raw_absorbance=max_a,
        min_raw_absorbance=min_a,
        optical_saturation=opt_sat,
        saturated_wavenumbers_cm1=sat_wns,
        negative_artifact=neg_art,
        straight_line_co2_edited=co2_flat,
        baseline_tilt_mie=tilt,
        mie_scattering_warning=mie_warn,
        far_ir_available=far_ir,
        high_res_available=high_res,
        resolution_cm1=res_val,
        raw_grid_step_cm1=raw_step,
        spectral_range_cm1=(round(float(raw_wn[0]), 1), round(float(raw_wn[-1]), 1)),
        his_operations=his_ops,
        decoded_sample_name=str(meta.get("SNM_DECODED", meta.get("SNM", "")) or ""),
        decoded_origin=str(meta.get("CNM_DECODED", "") or ""),
        warnings=warnings,
        raw_snr=raw_snr,
        low_snr_unreliable=low_snr_unreliable,
        denoised_applied=spec.denoised_applied,
        water_vapor_interference=spec.water_vapor_detected,
        water_vapor_suppressed=spec.water_vapor_suppressed,
        negative_ghost_peaks_cm1=neg_ghost_wns,
        negative_ghost_diagnosis_vi=neg_ghost_diag,
        dispersive_distortion=disp_dist,
        ir_inactive_suspect=ir_inactive,
        recommended_crystal=rec_crystal,
    )


def _detect_strict_thin_film_fringes(raw_wn: np.ndarray, raw_y: np.ndarray, peak_scale: float) -> tuple[float | None, float | None]:
    """Strict Fabry-Perot fringe estimator requiring >= 5 regular sinusoidal cycles (period 12-55 cm^-1)."""
    for lo, hi in ((1950.0, 2280.0), (2420.0, 2780.0)):
        m = (raw_wn >= lo) & (raw_wn <= hi)
        if int(np.sum(m)) < 120:
            continue
        q_wn = raw_wn[m]
        q_y = raw_y[m]
        span = float(q_wn[-1] - q_wn[0])
        step = float(np.median(np.diff(q_wn)))
        if step <= 0 or span < 260.0:
            continue
        det = q_y - np.polyval(np.polyfit(q_wn, q_y, 2), q_wn)
        amp_pp = float(np.percentile(det, 95) - np.percentile(det, 5))
        if amp_pp < max(0.015 * peak_scale, 0.008):
            continue
        fft_mag = np.abs(np.fft.rfft(det * np.hanning(det.size)))
        freqs = np.fft.rfftfreq(det.size, d=step)
        # Strictly require >= 6 regular cycles inside the window -> period <= span / 6.0 (<= ~52 cm^-1)
        f_min = 6.0 / span
        f_max = 1.0 / 12.0
        band = (freqs >= f_min) & (freqs <= f_max)
        if not np.any(band):
            continue
        bmag = fft_mag[band]
        bfreq = freqs[band]
        pk_i = int(np.argmax(bmag))
        snr = float(bmag[pk_i] / (np.median(bmag) + 1e-12))
        if snr >= 22.0:
            period_cm1 = float(1.0 / bfreq[pk_i])
            # Assume typical polymer film refractive index n ≈ 1.55
            thickness_um = 1e4 / (2.0 * 1.55 * period_cm1)
            if 8.0 <= thickness_um <= 180.0:
                return round(thickness_um, 1), round(period_cm1, 1)
    return None, None


def _find_second_derivative_shoulders(raw_wn: np.ndarray, raw_y: np.ndarray, peak_scale: float) -> list[float]:
    """Use Savitzky-Golay 2nd derivative minima on native grid to reveal overlapping shoulder peaks."""
    if raw_wn.size < 45:
        return []
    step = float(np.median(np.diff(raw_wn)))
    # Choose odd window ~ 13-17 cm^-1 wide
    win = int(round(15.0 / max(step, 0.4)))
    if win % 2 == 0:
        win += 1
    win = max(7, min(25, win))
    if raw_y.size <= win + 4:
        return []
    d2 = savgol_filter(raw_y, window_length=win, polyorder=3, deriv=2, delta=step)
    neg_d2 = -d2  # Positive peaks in -d2 correspond to true absorption bands & hidden shoulders
    shoulders: list[float] = []
    for lo, hi in ((1500.0, 1800.0), (950.0, 1360.0)):
        m = (raw_wn >= lo) & (raw_wn <= hi)
        if int(np.sum(m)) < 15:
            continue
        seg_wn = raw_wn[m]
        seg_nd2 = neg_d2[m]
        seg_y = raw_y[m]
        thresh = max(float(np.percentile(seg_nd2, 88)), 2.5e-4 * peak_scale)
        pks, _ = find_peaks(seg_nd2, height=thresh, prominence=0.35 * thresh, distance=max(2, int(round(8.0 / max(step, 0.4)))))
        ranked = sorted(pks, key=lambda idx: float(seg_nd2[idx]), reverse=True)[:4]
        for idx in ranked:
            if float(seg_y[idx]) >= 0.08 * peak_scale:
                shoulders.append(round(float(seg_wn[idx]), 1))
    return sorted(set(shoulders))


def evaluate_microstructure(
    spec: Spectrum,
    l1_report: Level1Report,
    axioms: AxiomDiagnostics,
) -> MaterialMicrostructure:
    """Extract Far-IR bands (<645 cm^-1), mineral O-H (3600-3760 cm^-1), polymer crystallinity/aging, ATR depth & d2 shoulders."""
    wn = spec.wavenumbers
    y = spec.corrected
    scale = spec.peak_scale
    sigma = spec.sigma_noise
    raw_wn, raw_y = _raw_arrays(spec)

    far_ir_sigs: list[str] = []
    mineral_oh_sigs: list[str] = []
    notes: list[str] = []
    l1_ids = {f.group_id for f in l1_report.present_groups}
    si_o_band = _band_max(wn, y, 950.0, 1140.0) / scale

    # 1. Far-IR (< 645 cm^-1) inorganic / halogen diagnostics
    if float(wn[0]) < 600.0:
        pk_ccl = _band_peak(wn, y, scale, sigma, 610.0, 642.0, min_rel_h=0.22, min_rel_p=0.10)
        pk_cf2 = _band_peak(wn, y, scale, sigma, 502.0, 520.0, min_rel_h=0.25, min_rel_p=0.12)
        pk_kaol = _band_peak(wn, y, scale, sigma, 522.0, 542.0, min_rel_h=0.30, min_rel_p=0.12)
        pk_cell_phth = _band_peak(wn, y, scale, sigma, 548.0, 588.0, min_rel_h=0.24, min_rel_p=0.10)
        if pk_ccl is not None:
            far_ir_sigs.append(f"Vùng Far-IR {pk_ccl[0]:.0f} cm⁻¹ (liên kết C–Cl của nhựa PVC / phụ gia chống cháy Clo)")
        if pk_cf2 is not None and "fluorocarbon_cf" in l1_ids:
            far_ir_sigs.append(f"Xác nhận Teflon PTFE tại {pk_cf2[0]:.0f} cm⁻¹ (biến dạng CF₂ wagging)")
        elif pk_kaol is not None:
            far_ir_sigs.append(f"Đỉnh vô cơ mạnh {pk_kaol[0]:.0f} cm⁻¹ (mạng Si–O–Al đất sét Kaolin / khoáng oxit)")
        if pk_cell_phth is not None:
            if "polysaccharide_cellulose" in l1_ids:
                far_ir_sigs.append(f"Dải mạng tinh thể Cellulose I tại {pk_cell_phth[0]:.0f} cm⁻¹ (giấy / sợi bông tự nhiên)")
            elif "ester_carbonyl" in l1_ids and "aromatic_ring" in l1_ids:
                far_ir_sigs.append(f"Đỉnh vòng thơm Phthalate đặc trưng tại {pk_cell_phth[0]:.0f} cm⁻¹ (phân biệt BBP/DIBP/DOP)")

    # 2. Sharp Mineral / Oxide / Imide O-H (3600-3765 cm^-1) — strictly physics-gated by Si-O / imide co-occurrence & water-vapor guard
    is_imide_like = "imide_carbonyl" in l1_ids or (
        _band_max(wn, y, 1365.0, 1388.0) / scale >= 0.45 and _band_max(wn, y, 1705.0, 1735.0) / scale >= 0.55
    )
    wv_guard_ok = (not spec.water_vapor_detected) or (scale >= 0.08 and si_o_band >= 0.40)
    if float(wn[-1]) >= 3720.0 and wv_guard_ok:
        pk_talc = _band_peak(wn, y, scale, sigma, 3670.0, 3682.0, min_rel_h=0.05, min_rel_p=0.03)
        pk_kaol_oh = _band_peak(wn, y, scale, sigma, 3685.0, 3696.0, min_rel_h=0.05, min_rel_p=0.03)
        pk_brucite = _band_peak(wn, y, scale, sigma, 3696.5, 3706.0, min_rel_h=0.08, min_rel_p=0.05)
        pk_mica_oh = _band_peak(wn, y, scale, sigma, 3618.0, 3632.0, min_rel_h=0.06, min_rel_p=0.03)
        pk_tioh = _band_peak(wn, y, scale, sigma, 3735.0, 3760.0, min_rel_h=0.05, min_rel_p=0.03)
        pk_kapton = _band_peak(wn, y, scale, sigma, 3644.0, 3654.0, min_rel_h=0.05, min_rel_p=0.03)

        if pk_talc is not None and pk_talc[2] <= 35.0 and si_o_band >= 0.25:
            mineral_oh_sigs.append(f"Đỉnh kim Mg–OH sắc tại {pk_talc[0]:.1f} cm⁻¹ + Si–O → Bột tan Talc")
        if pk_kaol_oh is not None and pk_kaol_oh[2] <= 40.0 and si_o_band >= 0.25:
            mineral_oh_sigs.append(f"Đỉnh Al–OH bề mặt tại {pk_kaol_oh[0]:.1f} cm⁻¹ + Si–O → Đất sét trắng Kaolin")
        if pk_brucite is not None and pk_brucite[2] <= 45.0 and axioms.carbonyl_class == "NONE":
            mineral_oh_sigs.append(f"Đỉnh brucite Mg(OH)₂ tại {pk_brucite[0]:.1f} cm⁻¹ → Bột MgO đã hút ẩm bề mặt")
        if pk_mica_oh is not None and pk_mica_oh[2] <= 45.0:
            if is_imide_like:
                mineral_oh_sigs.append(f"Vân tay imide vùng cao {pk_mica_oh[0]:.1f} cm⁻¹ → Nhóm màng Polyimide Upilex")
            elif si_o_band >= 0.25:
                mineral_oh_sigs.append(f"Đỉnh Al–OH mạng lớp tại {pk_mica_oh[0]:.1f} cm⁻¹ + Si–O → Bột khoáng Mica / Muscovite")
        if pk_kapton is not None and pk_kapton[2] <= 45.0 and is_imide_like:
            mineral_oh_sigs.append(f"Vân tay imide vùng cao {pk_kapton[0]:.1f} cm⁻¹ → Nhóm màng Polyimide Kapton")
        if pk_tioh is not None and pk_tioh[2] <= 35.0 and len(l1_ids) == 0:
            mineral_oh_sigs.append(f"Đỉnh O–H tự do bề mặt tại {pk_tioh[0]:.1f} cm⁻¹ (Ti–OH / Si–OH vô cơ)")

    # 3. Polymer Crystallinity & Aging Forensics
    pp_iso: float | None = None
    pet_cryst: float | None = None
    pe_hdpe = False
    ci_index: float | None = None
    abs_but: float | None = None

    a_1376 = _band_max(wn, y, 1370.0, 1384.0)
    a_1460 = _band_max(wn, y, 1450.0, 1472.0)
    a_998 = _band_max(wn, y, 992.0, 1004.0)
    a_973 = _band_max(wn, y, 967.0, 980.0)
    a_2954 = _band_max(wn, y, 2946.0, 2964.0)
    a_2918 = _band_max(wn, y, 2912.0, 2926.0)

    # PP isotacticity index (A998 / A973) when strong methyl 1376 + 973 + dominant CH3 2954 present
    if (
        a_1376 / scale >= 0.22
        and a_973 / scale >= 0.05
        and a_2954 / scale >= 0.30
        and a_2954 >= 0.75 * a_2918
        and axioms.carbonyl_class == "NONE"
    ):
        pp_iso = round(a_998 / max(a_973, 1e-5), 2)
        notes.append(
            format_unvalidated_gauge_warning(
                "crystallinity_pp",
                f"tỷ số dải PP A998/A973 = {pp_iso:.2f}",
            )
        )

    # PE HDPE doublet check (720 + 730 cm^-1)
    pk_720 = _band_peak(wn, y, scale, sigma, 715.0, 724.0, min_rel_h=0.08, min_rel_p=0.03)
    pk_730 = _band_peak(wn, y, scale, sigma, 726.0, 735.0, min_rel_h=0.06, min_rel_p=0.02)
    if pk_720 is not None and pk_730 is not None and axioms.carbonyl_class == "NONE" and (axioms.ch2_ch3_ratio or 0.0) >= 1.8:
        pe_hdpe = True
        notes.append(
            format_unvalidated_gauge_warning(
                "crystallinity_pe",
                f"đỉnh đôi CH₂ ({pk_720[0]:.0f}/{pk_730[0]:.0f} cm⁻¹)",
            )
        )

    # PET crystallinity index (A1340 / A1410) when aromatic polyester C=O 1708-1726 + 1410 ring present (exclude Polyimide)
    a_1410 = _band_max(wn, y, 1404.0, 1416.0)
    a_1340 = _band_max(wn, y, 1334.0, 1348.0)
    if (
        not is_imide_like
        and axioms.carbonyl_peak_cm1 is not None
        and 1708.0 <= axioms.carbonyl_peak_cm1 <= 1726.0
        and a_1410 / scale >= 0.12
        and a_1340 / scale >= 0.06
    ):
        pet_cryst = round(a_1340 / max(a_1410, 1e-5), 2)
        notes.append(
            format_unvalidated_gauge_warning(
                "crystallinity_pet",
                f"tỷ số dải PET A1340/A1410 = {pet_cryst:.2f}",
            )
        )

    # Carbonyl Aging Index (A1715 / A1460) strictly for hydrocarbon / polyolefin backbones (not TPU/imide/ester)
    if (
        a_1460 / scale >= 0.15
        and max(a_2954, a_2918) / scale >= 0.35
        and axioms.aromaticity_index < 0.20
        and (axioms.carbonyl_class == "NONE" or axioms.oxidation_alert)
    ):
        a_1715 = _band_max(wn, y, 1705.0, 1728.0)
        ci_index = round(a_1715 / max(a_1460, 1e-5), 3)
        if ci_index >= 0.12:
            notes.append(
                format_unvalidated_gauge_warning(
                    "carbonyl_oxidation_index",
                    f"tỷ số dải carbonyl A1715/A1460 = {ci_index:.2f}",
                )
            )

    # ABS Butadiene retention index (A966 / A700)
    a_700 = _band_max(wn, y, 694.0, 706.0)
    a_966 = _band_max(wn, y, 960.0, 974.0)
    if a_700 / scale >= 0.25 and a_966 / scale >= 0.05 and axioms.aromaticity_index >= 0.25:
        abs_but = round(a_966 / max(a_700, 1e-5), 2)
        notes.append(f"Tỷ số Butadiene / Styrene (A966/A700) = {abs_but:.2f} (chỉ báo độ dai chống va đập ABS)")

    # 4. ATR Depth-Profiling Ratio (high-freq ~0.6 um vs low-freq ~1.6 um)
    m_hi = (wn >= 2800.0) & (wn <= 3050.0) & spec.valid_mask
    m_lo = (wn >= 950.0) & (wn <= 1500.0) & spec.valid_mask
    depth_ratio: float | None = None
    surface_hint = ""
    if np.any(m_hi) and np.any(m_lo):
        area_hi = float(np.trapezoid(np.maximum(y[m_hi], 0.0), wn[m_hi]))
        area_lo = float(np.trapezoid(np.maximum(y[m_lo], 0.0), wn[m_lo]))
        if area_lo > 1e-4:
            depth_ratio = round(area_hi / area_lo, 2)
            if axioms.surface_wax_bloom:
                surface_hint = f"Tín hiệu sáp tập trung lớp mặt <1 µm (tỷ lệ xuyên sâu ATR cao/thấp = {depth_ratio:.2f})"
            elif depth_ratio >= 1.80:
                surface_hint = f"Tỷ lệ vùng C–H mặt trên rất cao ({depth_ratio:.2f}): nghi lớp phủ dầu/hydrocarbon mỏng <1 µm hoặc mẫu polyolefin thuần"

    # 5. Second-Derivative Shoulder Finder (native resolution)
    d2_shoulders = _find_second_derivative_shoulders(raw_wn, raw_y, scale)

    # 6. Strict Thin-Film Fabry-Perot Fringe Thickness Estimator
    film_um, fringe_per = _detect_strict_thin_film_fringes(raw_wn, raw_y, scale)
    if film_um is not None and fringe_per is not None:
        notes.append(f"Phát hiện vân giao thoa màng mỏng đều (Δν = {fringe_per:.1f} cm⁻¹) → Độ dày ước tính ≈ {film_um:.1f} µm (giả định n ≈ 1.55)")

    return MaterialMicrostructure(
        far_ir_signatures=far_ir_sigs,
        mineral_oh_signatures=mineral_oh_sigs,
        pp_isotacticity_index=pp_iso,
        pet_crystallinity_index=pet_cryst,
        pe_hdpe_doublet_730=pe_hdpe,
        carbonyl_aging_index=ci_index,
        abs_butadiene_retention=abs_but,
        atr_depth_ratio_hi_lo=depth_ratio,
        surface_layer_hint=surface_hint,
        second_deriv_shoulders_cm1=d2_shoulders,
        thin_film_thickness_um=film_um,
        thin_film_fringe_period_cm1=fringe_per,
        notes=notes,
    )


def audit_basis_candidate(
    filename: str,
    slot_id: str,
    spec: Spectrum,
    l1_report: Level1Report,
    axioms: AxiomDiagnostics,
    forensics: MeasurementForensics,
) -> BasisPurityAudit:
    """Automated Basis Purity Auditor: catch optical saturation, negative artifacts, or doped/mislabeled standards (e.g., styrenic-modified PMMA)."""
    issues: list[str] = []
    status = "CLEAN"
    sid = slot_id.strip().lower()
    wn, y, scale = spec.wavenumbers, spec.corrected, spec.peak_scale

    if forensics.optical_saturation:
        issues.append(f"Bão hòa quang học (Max A={forensics.max_raw_absorbance:.2f} > 1.80) — không nên dùng làm chuẩn gốc nếu có bản đo ATR sạch hơn.")
        status = "WARNING"
    if forensics.negative_artifact:
        issues.append(f"Có hố âm sâu (Min A={forensics.min_raw_absorbance:.2f}) — nghi trừ nền sai.")
        status = "WARNING"

    # Cross-check declared slot against first-principles physics
    a_700 = _band_max(wn, y, 694.0, 706.0) / scale
    a_1495 = _band_max(wn, y, 1488.0, 1502.0) / scale
    a_1730 = _band_max(wn, y, 1705.0, 1765.0) / scale

    if sid == "acrylic" and (a_700 >= 0.20 or (a_1495 >= 0.25 and axioms.aromaticity_index >= 0.25)):
        issues.append(
            f"Nghi nhiễm cấu tử vòng thơm Styrene/ABS trong mẫu chuẩn Acrylic/PMMA (đỉnh 700 cm⁻¹ = {a_700:.2f}, 1495 cm⁻¹ = {a_1495:.2f}) — giống PMMA biến tính chống va đập."
        )
        status = "REJECT_RECOMMENDED"
    elif sid == "polyolefin" and a_1730 >= 0.20:
        issues.append(f"Mẫu chuẩn Polyolefin (PE/PP) có đỉnh Carbonyl lạ ({a_1730:.2f}) — nghi đã lão hóa hoặc có phụ gia ester.")
        status = "WARNING"
    elif sid == "polycarbonate" and a_700 >= 0.14:
        issues.append(f"Mẫu chuẩn PC có đỉnh 700 cm⁻¹ bất thường ({a_700:.2f}) — nghi bão hòa truyền qua hoặc pha styrene/ABS.")
        status = "WARNING"
    elif sid == "silicate_mineral" and "siloxane_pdms" in {f.group_id for f in l1_report.present_groups}:
        issues.append("Mẫu chuẩn Silicat vô cơ lại chứa đỉnh Si–CH₃ sắc (1260 cm⁻¹) của dầu Silicone.")
        status = "REJECT_RECOMMENDED"

    return BasisPurityAudit(filename=filename, slot_id=slot_id, status=status, issues=issues)
