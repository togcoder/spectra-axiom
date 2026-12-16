"""v0.5 Failure-Analysis Lab Workbench: Shift-Aware Non-Negative Subtraction, A-vs-B / Dual-Crystal Comparator & Offline Company Folder Matcher."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
import threading
from typing import Any

import numpy as np
from scipy.signal import find_peaks, savgol_filter

from spectra_axiom.axioms import evaluate_spectroscopic_axioms
from spectra_axiom.forensics import evaluate_measurement_forensics, evaluate_microstructure
from spectra_axiom.nomenclature import resolve_plain_label
from spectra_axiom.opus_io import (
    OPTICAL_MODALITIES,
    Spectrum,
    convert_atr_to_transmission_equiv,
    estimate_noise_sigma,
    load_opus_file,
)
from spectra_axiom.rules_l1 import evaluate_level1_rules

LAB_GRID_MIN = 650.0
LAB_GRID_MAX = 3760.0
LAB_GRID_STEP = 2.0


def _common_grid(spec_a: Spectrum, spec_b: Spectrum) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Align two spectra onto their shared valid wavenumber grid."""
    lo = max(LAB_GRID_MIN, spec_a.min_wn, spec_b.min_wn)
    hi = min(LAB_GRID_MAX, spec_a.max_wn, spec_b.max_wn)
    if hi <= lo + 40.0:
        raise ValueError(f"Insufficient wavenumber overlap between spectra ({lo:.0f}-{hi:.0f} cm^-1).")
    grid = np.arange(np.ceil(lo / LAB_GRID_STEP) * LAB_GRID_STEP, np.floor(hi / LAB_GRID_STEP) * LAB_GRID_STEP + 0.5, LAB_GRID_STEP)
    ya = np.interp(grid, spec_a.wavenumbers, spec_a.corrected)
    yb = np.interp(grid, spec_b.wavenumbers, spec_b.corrected)
    va = np.interp(grid, spec_a.wavenumbers, spec_a.valid_mask.astype(float)) >= 0.99
    vb = np.interp(grid, spec_b.wavenumbers, spec_b.valid_mask.astype(float)) >= 0.99
    valid = va & vb
    return grid, ya, yb, valid


def _shift_array(y: np.ndarray, shift_cm1: float, step: float = LAB_GRID_STEP) -> np.ndarray:
    if abs(shift_cm1) < 1e-6:
        return y.copy()
    idx = np.arange(y.size, dtype=float)
    return np.interp(idx - shift_cm1 / step, idx, y, left=0.0, right=0.0)


def _explain_wavenumber_vi(wn: float) -> str:
    """Concise plain-Vietnamese chemical hint for a diverging wavenumber peak."""
    ranges = [
        (3665.0, 3685.0, "Mg–OH sắc (Bột tan Talc)"),
        (3685.0, 3705.0, "Al–OH / Mg(OH)₂ (Kaolin / MgO hút ẩm)"),
        (3615.0, 3635.0, "Al–OH lớp (Bột khoáng Mica / Upilex)"),
        (3200.0, 3580.0, "Nhóm O–H / N–H (Ẩm, cồn, cellulose, polyamide, epoxy)"),
        (3000.0, 3090.0, "C–H vòng thơm / nối đôi (Styrene, ABS, dầu không no)"),
        (2842.0, 2970.0, "C–H mạch no CH₂/CH₃ (Sáp Paraffin, dầu khoáng, PE/PP)"),
        (2225.0, 2285.0, "C≡N Nitrile (ABS/NBR) hoặc N=C=O Isocyanate tự do (Keo PU)"),
        (1760.0, 1795.0, "C=O Carbonate / Anhydride / Imide (PC, Polyimide)"),
        (1705.0, 1758.0, "C=O Ester / Acrylic / Lão hóa Carbonyl (Keo SGA, PMMA, PET, dầu mỡ)"),
        (1670.0, 1705.0, "C=O Axit cacboxylic / Nhựa thông (Rosin, axit béo)"),
        (1620.0, 1668.0, "C=C chưa đóng rắn (1638 cm⁻¹) hoặc Amide I / Nước (1640–1655 cm⁻¹)"),
        (1560.0, 1618.0, "Vòng thơm C=C (1600) hoặc Muối kim loại COO⁻ (1580)"),
        (1485.0, 1555.0, "Vòng thơm (1495/1510) hoặc Amide II (1540)"),
        (1395.0, 1475.0, "CaCO₃ (1420 rộng) hoặc Biến dạng CH₂/CH₃ (1455–1465)"),
        (1360.0, 1388.0, "Nhóm Methyl CH₃ (PP 1376) hoặc C–N Imide"),
        (1245.0, 1272.0, "Si–CH₃ sắc (Dầu/Cao su Silicone PDMS) hoặc C–O Aryl"),
        (1140.0, 1245.0, "C–O Ester / C–F Teflon / S=O Sulfone"),
        (980.0, 1140.0, "Si–O Khoáng Silicat/Thủy tinh/Silicone hoặc C–O–C Cellulose/Giấy"),
        (955.0, 978.0, "Trans-Butadiene C=C (966 cm⁻¹, cao su SBR/ABS) hoặc PP (973)"),
        (865.0, 885.0, "CaCO₃ đá vôi (đỉnh kim 875 cm⁻¹)"),
        (800.0, 840.0, "=CH₂ keo chưa đóng rắn (814 cm⁻¹) hoặc vòng para-thơm (830)"),
        (715.0, 738.0, "Mạch dài (CH₂)ₙ > 4 (Sáp Paraffin / nhựa PE)"),
        (690.0, 712.0, "Vòng Phenyl đơn thế (Styrene / PS / ABS / SBR tại 700 cm⁻¹)"),
        (600.0, 645.0, "Liên kết C–Cl (Nhựa PVC / phụ gia chống cháy Clo)"),
    ]
    for lo, hi, desc in ranges:
        if lo <= wn <= hi:
            return desc
    return "Vùng dấu vân tay đặc thù (cần đối chiếu cấu tử)"


@dataclass
class SubtractionReport:
    """Result of shift-aware non-negative spectral subtraction: R(nu) = A(nu) - alpha * B(nu + delta)."""

    sample_name: str
    reference_name: str
    optimal_alpha: float
    optimal_shift_cm1: float
    removed_variance_pct: float
    over_subtraction_ratio: float
    over_subtraction_warning: bool
    residual_snr: float
    residual_peak_scale: float
    cross_crystal_harrick_applied: bool
    top_residual_peaks_cm1: list[dict[str, Any]] = field(default_factory=list)
    summary_vi: str = ""
    # Curves for interactive plotting (downsampled to ~350-600 pts for fast SVG)
    wavenumbers: list[float] = field(default_factory=list)
    sample_curve: list[float] = field(default_factory=list)
    scaled_ref_curve: list[float] = field(default_factory=list)
    residual_curve: list[float] = field(default_factory=list)


def subtract_reference_spectrum(
    sample_spec: Spectrum,
    ref_spec: Spectrum,
    *,
    alpha: float | None = None,
    max_shift_cm1: float = 6.0,
    cross_crystal_harrick: bool = True,
) -> tuple[Spectrum, SubtractionReport]:
    """Subtract a known matrix/adhesive reference B from a mixed sample A without over-subtraction artifacts.

    Solves min_{alpha >= 0, delta in [-max_shift, +max_shift]} of residual energy on reference-active peaks
    with an asymmetric 12x penalty on negative dips below -2*sigma so the extracted contaminant spectrum R
    stays physically non-negative and ready for full Stage 1.5 -> Stage 4 re-analysis.
    """
    grid, ya_raw, yb_raw, valid = _common_grid(sample_spec, ref_spec)

    # Apply Harrick optical normalization if crossing ATR <-> Transmission or Ge <-> Di
    mod_a = OPTICAL_MODALITIES.get(sample_spec.modality, {})
    mod_b = OPTICAL_MODALITIES.get(ref_spec.modality, {})
    harrick_applied = False
    ya = ya_raw.copy()
    yb = yb_raw.copy()
    if cross_crystal_harrick and (mod_a.get("is_atr") != mod_b.get("is_atr")):
        ya = convert_atr_to_transmission_equiv(grid, ya, sample_spec.modality)
        yb = convert_atr_to_transmission_equiv(grid, yb, ref_spec.modality)
        harrick_applied = True

    ya_pos = np.maximum(ya, 0.0)
    yb_pos = np.maximum(yb, 0.0)
    scale_a = float(max(np.max(ya_pos[valid]), 1e-4))
    scale_b = float(max(np.max(yb_pos[valid]), 1e-4))
    sig_eff = max(sample_spec.sigma_noise, 0.002 * scale_a)

    # Reference-active mask (regions where reference B actually has signal >= 8% of its peak)
    ref_active = valid & (yb_pos >= 0.08 * scale_b)
    if int(np.sum(ref_active)) < 15:
        ref_active = valid

    shifts = np.arange(-max_shift_cm1, max_shift_cm1 + 0.1, LAB_GRID_STEP) if max_shift_cm1 > 0 else np.array([0.0])

    if alpha is not None and np.isfinite(alpha) and alpha >= 0.0:
        # User manually set alpha via slider: still optimize micro-shift delta for cleanest subtraction
        best_shift = 0.0
        best_obj = float("inf")
        for sh in shifts:
            b_sh = _shift_array(yb_pos, float(sh))
            r = ya_pos - float(alpha) * b_sh
            neg = np.minimum(r[valid] + 2.0 * sig_eff, 0.0)
            obj = float(np.mean(r[ref_active] ** 2) + 12.0 * np.mean(neg**2))
            if obj < best_obj:
                best_obj = obj
                best_shift = float(sh)
        opt_alpha = float(alpha)
        opt_shift = best_shift
    else:
        # Automatic shift-aware non-negative optimization
        best_obj = float("inf")
        opt_alpha = 0.0
        opt_shift = 0.0
        # Safe upper bound: percentile of ratio A/B on strong reference peaks prevents crushing contaminant
        strong_b = valid & (yb_pos >= 0.25 * scale_b)
        if int(np.sum(strong_b)) >= 5:
            ratios = ya_pos[strong_b] / np.maximum(yb_pos[strong_b], 1e-6)
            alpha_hi = float(min(np.percentile(ratios, 75) * 1.25, 2.5 * (scale_a / scale_b)))
        else:
            alpha_hi = float(1.5 * (scale_a / scale_b))
        alpha_grid = np.linspace(0.0, max(alpha_hi, 0.05), 45)

        for sh in shifts:
            b_sh = _shift_array(yb_pos, float(sh))
            b_act = b_sh[ref_active]
            a_act = ya_pos[ref_active]
            b_val = b_sh[valid]
            a_val = ya_pos[valid]
            for cand_a in alpha_grid:
                r_act = a_act - cand_a * b_act
                r_val = a_val - cand_a * b_val
                neg = np.minimum(r_val + 2.0 * sig_eff, 0.0)
                # Penalize negative dips strongly (16x) so reference never over-subtracts
                obj = float(np.mean(r_act**2) + 16.0 * np.mean(neg**2))
                if obj < best_obj:
                    best_obj = obj
                    opt_alpha = float(cand_a)
                    opt_shift = float(sh)

    b_shifted = _shift_array(yb_pos, opt_shift)
    scaled_ref = opt_alpha * b_shifted
    res_signed = ya_pos - scaled_ref
    res_pos = np.maximum(res_signed, 0.0)

    # Diagnostics
    var_before = float(np.sum(ya_pos[valid] ** 2)) + 1e-12
    var_after = float(np.sum(res_pos[valid] ** 2))
    removed_pct = round(max(0.0, min(100.0, 100.0 * (1.0 - var_after / var_before))), 1)

    min_neg = float(np.min(res_signed[valid])) if np.any(valid) else 0.0
    over_sub_ratio = round(abs(min(0.0, min_neg)) / scale_a, 3)
    over_sub_warn = over_sub_ratio > 0.12

    res_peak = float(np.max(res_pos[valid])) if np.any(valid) else 1e-4
    res_sig = max(estimate_noise_sigma(grid, res_pos, valid), sample_spec.sigma_noise)
    res_snr = round(float(res_peak / max(res_sig, 1e-5)), 1)

    # Extract top residual peaks with plain Vietnamese chemical hints
    pks, _ = find_peaks(
        np.where(valid, res_pos, 0.0),
        height=max(0.14 * res_peak, 4.0 * res_sig),
        prominence=max(0.07 * res_peak, 2.5 * res_sig),
        distance=6,
    )
    top_res_peaks: list[dict[str, Any]] = []
    for idx in sorted(pks, key=lambda i: float(res_pos[i]), reverse=True)[:6]:
        w_val = round(float(grid[idx]), 1)
        top_res_peaks.append(
            {
                "wavenumber_cm1": w_val,
                "absorbance": round(float(res_pos[idx]), 4),
                "hint_vi": _explain_wavenumber_vi(w_val),
            }
        )

    sname = str(sample_spec.metadata.get("file", "Mẫu hỗn hợp A"))
    rname = str(ref_spec.metadata.get("file", "Keo/Nền gốc B"))
    if res_peak < 0.06 * scale_a:
        sum_vi = (
            f"Sau khi trừ {rname} (α={opt_alpha:.2f}, dịch δ={opt_shift:+.0f} cm⁻¹), "
            f"đã loại {removed_pct:.1f}% năng lượng phổ — phần dư còn lại rất nhỏ ({res_peak/scale_a*100:.1f}%), "
            "nhiều khả năng mẫu A gần như thuần chất B (không có dị vật đáng kể)."
        )
    else:
        pk_str = ", ".join(f"{p['wavenumber_cm1']:.0f} cm⁻¹" for p in top_res_peaks[:4]) or "không rõ"
        sum_vi = (
            f"Đã tách trừ nền {rname} (α={opt_alpha:.2f}, dịch δ={opt_shift:+.0f} cm⁻¹, loại {removed_pct:.1f}% năng lượng). "
            f"Phổ dị vật còn lại nổi rõ tại {pk_str} (SNR phần dư ≈ {res_snr:.0f})"
            + (" — CẢNH BÁO: có dấu hiệu trừ hơi quá tay (hố âm >12%), nên kéo nhẹ thanh trượt α xuống." if over_sub_warn else ".")
        )

    # Build a full, first-class Spectrum object for the extracted contaminant R so it flows straight into analyze_spectrum_full!
    res_meta = {
        "file": f"RESIDUAL({sname} - {opt_alpha:.2f}*{rname})",
        "reader": "spectral_subtraction",
        "subtracted_reference": rname,
        "subtraction_alpha": round(opt_alpha, 4),
        "subtraction_shift_cm1": round(opt_shift, 1),
        "modality": sample_spec.modality,
        "SNM_DECODED": f"Phần dư tách từ {sname} (đã trừ {rname})",
    }
    residual_spec = Spectrum(
        wavenumbers=grid,
        absorbance=res_pos.copy(),
        baseline=np.zeros_like(grid),
        corrected=res_pos.copy(),
        valid_mask=valid.copy(),
        sigma_noise=res_sig,
        modality=sample_spec.modality,
        source_unit="AB_SUBTRACTED",
        mask_ranges=dict(sample_spec.mask_ranges),
        metadata=res_meta,
        raw_wavenumbers=grid.copy(),
        raw_absorbance=res_pos.copy(),
        raw_snr=res_snr,
    )

    step_plot = max(1, grid.size // 420)
    report = SubtractionReport(
        sample_name=sname,
        reference_name=rname,
        optimal_alpha=round(opt_alpha, 3),
        optimal_shift_cm1=round(opt_shift, 1),
        removed_variance_pct=removed_pct,
        over_subtraction_ratio=over_sub_ratio,
        over_subtraction_warning=over_sub_warn,
        residual_snr=res_snr,
        residual_peak_scale=round(res_peak, 4),
        cross_crystal_harrick_applied=harrick_applied,
        top_residual_peaks_cm1=top_res_peaks,
        summary_vi=sum_vi,
        wavenumbers=[round(float(x), 1) for x in grid[::step_plot]],
        sample_curve=[round(float(x), 4) for x in ya_pos[::step_plot]],
        scaled_ref_curve=[round(float(x), 4) for x in scaled_ref[::step_plot]],
        residual_curve=[round(float(x), 4) for x in res_signed[::step_plot]],
    )
    return residual_spec, report


@dataclass
class ComparisonReport:
    """Deep A vs B formula/batch/dual-crystal comparison with drift audit & chemical peak divergence."""

    label_a: str
    label_b: str
    modality_a: str
    modality_b: str
    verdict: str  # IDENTICAL_MATCH | BATCH_DRIFT_WARNING | SIMILAR_FAMILY_DIFFERENT_FORMULA | DIFFERENT_MATERIAL | DUAL_CRYSTAL_DEPTH_PROFILE
    verdict_vi: str
    global_cosine: float
    first_deriv_corr: float
    fingerprint_cosine: float
    hybrid_score: float
    optimal_shift_cm1: float
    cross_crystal_harrick_applied: bool
    dual_crystal_mode: bool
    excess_in_a: list[dict[str, Any]] = field(default_factory=list)
    excess_in_b: list[dict[str, Any]] = field(default_factory=list)
    process_drift_notes: list[str] = field(default_factory=list)
    wavenumbers: list[float] = field(default_factory=list)
    curve_a_norm: list[float] = field(default_factory=list)
    curve_b_norm: list[float] = field(default_factory=list)
    diff_curve: list[float] = field(default_factory=list)


def _cosine_sim(a: np.ndarray, b: np.ndarray) -> float:
    na = float(np.linalg.norm(a))
    nb = float(np.linalg.norm(b))
    if na < 1e-9 or nb < 1e-9:
        return 0.0
    return float(np.dot(a, b) / (na * nb))


def _first_deriv_corr(a: np.ndarray, b: np.ndarray, valid: np.ndarray) -> float:
    if a.size < 15:
        return 0.0
    da = savgol_filter(a, window_length=9, polyorder=2, deriv=1)
    db = savgol_filter(b, window_length=9, polyorder=2, deriv=1)
    va = da[valid]
    vb = db[valid]
    if va.size < 10:
        return 0.0
    va = va - np.mean(va)
    vb = vb - np.mean(vb)
    return _cosine_sim(va, vb)


def compare_spectra(
    spec_a: Spectrum,
    spec_b: Spectrum,
    *,
    label_a: str | None = None,
    label_b: str | None = None,
    max_shift_cm1: float = 6.0,
    cross_crystal_harrick: bool = True,
) -> ComparisonReport:
    """Compare two company spectra (batch QC, glue formula comparison, or Ge vs Di depth profiling)."""
    la = label_a or str(spec_a.metadata.get("file", "Mẫu A"))
    lb = label_b or str(spec_b.metadata.get("file", "Mẫu B"))
    grid, ya_raw, yb_raw, valid = _common_grid(spec_a, spec_b)

    mod_a = OPTICAL_MODALITIES.get(spec_a.modality, {})
    mod_b = OPTICAL_MODALITIES.get(spec_b.modality, {})
    harrick_applied = False
    ya = np.maximum(ya_raw, 0.0)
    yb = np.maximum(yb_raw, 0.0)
    if cross_crystal_harrick and (mod_a.get("is_atr") != mod_b.get("is_atr")):
        ya = np.maximum(convert_atr_to_transmission_equiv(grid, ya, spec_a.modality), 0.0)
        yb = np.maximum(convert_atr_to_transmission_equiv(grid, yb, spec_b.modality), 0.0)
        harrick_applied = True

    dual_crystal = {spec_a.modality, spec_b.modality} == {"ge_atr", "diamond_atr"}

    # Optimize micro-shift delta in [-max_shift, +max_shift]
    shifts = np.arange(-max_shift_cm1, max_shift_cm1 + 0.1, LAB_GRID_STEP) if max_shift_cm1 > 0 else np.array([0.0])
    best_cos = -1.0
    best_shift = 0.0
    best_yb = yb
    for sh in shifts:
        yb_sh = _shift_array(yb, float(sh))
        c = _cosine_sim(ya[valid], yb_sh[valid])
        if c > best_cos:
            best_cos = c
            best_shift = float(sh)
            best_yb = yb_sh

    d1_corr = max(0.0, _first_deriv_corr(ya, best_yb, valid))
    fp_mask = valid & (grid >= 650.0) & (grid <= 1800.0)
    fp_cos = _cosine_sim(ya[fp_mask], best_yb[fp_mask]) if int(np.sum(fp_mask)) > 20 else best_cos
    hybrid = round(0.45 * best_cos + 0.40 * d1_corr + 0.15 * fp_cos, 4)

    # Unit-peak normalized difference curve (A - B)
    na = ya / max(float(np.max(ya[valid])), 1e-4)
    nb = best_yb / max(float(np.max(best_yb[valid])), 1e-4)
    diff = np.where(valid, na - nb, 0.0)

    def _top_diff_peaks(sig: np.ndarray, direction_tag: str) -> list[dict[str, Any]]:
        pks, _ = find_peaks(sig, height=0.07, prominence=0.04, distance=6)
        out: list[dict[str, Any]] = []
        for idx in sorted(pks, key=lambda i: float(sig[i]), reverse=True)[:5]:
            w_val = round(float(grid[idx]), 1)
            out.append(
                {
                    "wavenumber_cm1": w_val,
                    "delta_norm": round(float(sig[idx]), 3),
                    "hint_vi": _explain_wavenumber_vi(w_val),
                    "direction": direction_tag,
                }
            )
        return out

    excess_a = _top_diff_peaks(np.maximum(diff, 0.0), "+A")
    excess_b = _top_diff_peaks(np.maximum(-diff, 0.0), "+B")

    # Delta Process & Microstructure Audit (intercepts 0.99 Cosine "Batch Drift" trap!)
    l1_a = evaluate_level1_rules(spec_a)
    l1_b = evaluate_level1_rules(spec_b)
    ax_a = evaluate_spectroscopic_axioms(spec_a, l1_a)
    ax_b = evaluate_spectroscopic_axioms(spec_b, l1_b)
    ms_a = evaluate_microstructure(spec_a, l1_a, ax_a)
    ms_b = evaluate_microstructure(spec_b, l1_b, ax_b)

    drift_notes: list[str] = []
    if ax_a.methacrylate_cure_state != ax_b.methacrylate_cure_state:
        drift_notes.append(
            f"Lệch trạng thái đóng rắn keo SGA: A={ax_a.methacrylate_cure_state} vs B={ax_b.methacrylate_cure_state}."
        )
    elif ax_a.estimated_cure_conversion_pct is not None and ax_b.estimated_cure_conversion_pct is not None:
        dc = abs(ax_a.estimated_cure_conversion_pct - ax_b.estimated_cure_conversion_pct)
        if dc >= 8.0:
            drift_notes.append(
                f"Chênh lệch độ đóng rắn keo SGA: A={ax_a.estimated_cure_conversion_pct:.0f}% vs B={ax_b.estimated_cure_conversion_pct:.0f}% (Δ={dc:.0f}%)."
            )
    if ax_a.surface_wax_bloom != ax_b.surface_wax_bloom:
        drift_notes.append(
            f"Khác biệt lớp sáp nổi bề mặt (WAX+): A={'CÓ' if ax_a.surface_wax_bloom else 'KHÔNG'} vs B={'CÓ' if ax_b.surface_wax_bloom else 'KHÔNG'}."
        )
    if ms_a.carbonyl_aging_index is not None and ms_b.carbonyl_aging_index is not None:
        dci = abs(ms_a.carbonyl_aging_index - ms_b.carbonyl_aging_index)
        if dci >= 0.05:
            drift_notes.append(
                f"Lệch mức độ lão hóa nhiệt (Carbonyl Aging Index): A={ms_a.carbonyl_aging_index:.3f} vs B={ms_b.carbonyl_aging_index:.3f}."
            )
    if ms_a.pet_crystallinity_index is not None and ms_b.pet_crystallinity_index is not None:
        dpet = abs(ms_a.pet_crystallinity_index - ms_b.pet_crystallinity_index)
        if dpet >= 0.25:
            drift_notes.append(
                f"Lệch độ kết tinh PET (A1340/A1410): A={ms_a.pet_crystallinity_index:.2f} vs B={ms_b.pet_crystallinity_index:.2f}."
            )
    if dual_crystal:
        shallow_lbl = la if spec_a.modality == "ge_atr" else lb
        deep_lbl = lb if spec_a.modality == "ge_atr" else la
        drift_notes.append(
            f"Chế độ Phân tầng Chiều sâu (Ge ~0.65 µm vs Di ~2.0 µm): đỉnh vượt trội trên '{shallow_lbl}' là lớp phủ/tạp chất mặt ngoài (<0.6 µm), còn đỉnh mạnh hơn trên '{deep_lbl}' là nền vật liệu bên trong."
        )

    max_diff = float(np.max(np.abs(diff))) if diff.size else 0.0
    if dual_crystal:
        verdict = "DUAL_CRYSTAL_DEPTH_PROFILE"
        verdict_vi = f"Phân tích phân tầng lớp mặt (Ge) vs lõi (Di) — độ tương đồng tổng thể {hybrid*100:.1f}%"
    elif hybrid >= 0.94 and max_diff < 0.14 and not drift_notes:
        verdict = "IDENTICAL_MATCH"
        verdict_vi = f"TRÙNG KHỚP CÔNG THỨC ({hybrid*100:.1f}%) — hai mẫu đồng nhất cả toàn phổ, đạo hàm bậc 1 và chỉ số vi cấu trúc."
    elif hybrid >= 0.88 and (drift_notes or max_diff >= 0.14):
        verdict = "BATCH_DRIFT_WARNING"
        verdict_vi = f"CẢNH BÁO TRÔI LÔ / LỆCH PHỤ GIA ({hybrid*100:.1f}%) — cùng nền polymer nhưng phát hiện khác biệt rõ ở đỉnh cục bộ hoặc trạng thái lão hóa/đóng rắn/sáp!"
    elif hybrid >= 0.72:
        verdict = "SIMILAR_FAMILY_DIFFERENT_FORMULA"
        verdict_vi = f"CÙNG HỌ VẬT LIỆU NHƯNG KHÁC CÔNG THỨC ({hybrid*100:.1f}%) — có thể khác tỷ lệ chất độn, chất hóa dẻo hoặc polymer đồng trùng hợp."
    else:
        verdict = "DIFFERENT_MATERIAL"
        verdict_vi = f"KHÁC BẢN CHẤT VẬT LIỆU ({hybrid*100:.1f}%) — hai mẫu thuộc nhóm hóa học khác nhau."

    step_plot = max(1, grid.size // 420)
    return ComparisonReport(
        label_a=la,
        label_b=lb,
        modality_a=spec_a.modality,
        modality_b=spec_b.modality,
        verdict=verdict,
        verdict_vi=verdict_vi,
        global_cosine=round(best_cos, 4),
        first_deriv_corr=round(d1_corr, 4),
        fingerprint_cosine=round(fp_cos, 4),
        hybrid_score=hybrid,
        optimal_shift_cm1=round(best_shift, 1),
        cross_crystal_harrick_applied=harrick_applied,
        dual_crystal_mode=dual_crystal,
        excess_in_a=excess_a,
        excess_in_b=excess_b,
        process_drift_notes=drift_notes,
        wavenumbers=[round(float(x), 1) for x in grid[::step_plot]],
        curve_a_norm=[round(float(x), 4) for x in na[::step_plot]],
        curve_b_norm=[round(float(x), 4) for x in nb[::step_plot]],
        diff_curve=[round(float(x), 4) for x in diff[::step_plot]],
    )


@dataclass
class FolderMatchHit:
    """Single ranked hit from offline local company folder matching."""

    rank: int
    filename: str
    filepath: str
    decoded_name: str
    plain_label_vi: str
    hybrid_score: float
    global_cosine: float
    first_deriv_corr: float
    fingerprint_cosine: float
    optimal_shift_cm1: float
    modality: str


_FOLDER_SPECTRUM_CACHE: dict[tuple[str, float], Spectrum] = {}
_FOLDER_CACHE_LOCK = threading.Lock()


def search_local_folder(
    query_spec: Spectrum,
    folder_path: str | Path,
    *,
    top_k: int = 8,
    cross_crystal_harrick: bool = True,
    max_shift_cm1: float = 4.0,
) -> list[FolderMatchHit]:
    """100% offline local company folder matcher ranking .0/.1/.2/.jdx files via hybrid Cosine + 1st-Deriv + Fingerprint score."""
    root = Path(folder_path)
    if not root.exists() or not root.is_dir():
        raise FileNotFoundError(f"Company reference folder not found: {root}")
    root_resolved = root.resolve()

    candidates = sorted(
        p for p in root.rglob("*")
        if p.is_file()
        and (p.suffix.lower() in (".0", ".1", ".2", ".jdx", ".dx"))
        and p.resolve().is_relative_to(root_resolved)
    )
    if not candidates:
        return []

    hits: list[FolderMatchHit] = []
    q_file = str(query_spec.metadata.get("file", ""))

    for p in candidates:
        try:
            key = (str(p.resolve()), p.stat().st_mtime)
            with _FOLDER_CACHE_LOCK:
                sp = _FOLDER_SPECTRUM_CACHE.get(key)
            if sp is None:
                sp = load_opus_file(p, auto_denoise=False, suppress_water_vapor=False)
                with _FOLDER_CACHE_LOCK:
                    if len(_FOLDER_SPECTRUM_CACHE) > 600:
                        _FOLDER_SPECTRUM_CACHE.clear()
                    _FOLDER_SPECTRUM_CACHE[key] = sp

            grid, ya_raw, yb_raw, valid = _common_grid(query_spec, sp)
            mod_a = OPTICAL_MODALITIES.get(query_spec.modality, {})
            mod_b = OPTICAL_MODALITIES.get(sp.modality, {})
            ya = np.maximum(ya_raw, 0.0)
            yb = np.maximum(yb_raw, 0.0)
            if cross_crystal_harrick and (mod_a.get("is_atr") != mod_b.get("is_atr")):
                ya = np.maximum(convert_atr_to_transmission_equiv(grid, ya, query_spec.modality), 0.0)
                yb = np.maximum(convert_atr_to_transmission_equiv(grid, yb, sp.modality), 0.0)

            shifts = np.arange(-max_shift_cm1, max_shift_cm1 + 0.1, LAB_GRID_STEP) if max_shift_cm1 > 0 else np.array([0.0])
            best_cos = -1.0
            best_shift = 0.0
            best_yb = yb
            for sh in shifts:
                yb_sh = _shift_array(yb, float(sh))
                c = _cosine_sim(ya[valid], yb_sh[valid])
                if c > best_cos:
                    best_cos = c
                    best_shift = float(sh)
                    best_yb = yb_sh

            d1 = max(0.0, _first_deriv_corr(ya, best_yb, valid))
            fp_mask = valid & (grid >= 650.0) & (grid <= 1800.0)
            fp_cos = _cosine_sim(ya[fp_mask], best_yb[fp_mask]) if int(np.sum(fp_mask)) > 20 else best_cos
            hybrid = 0.45 * best_cos + 0.40 * d1 + 0.15 * fp_cos

            decoded = str(sp.metadata.get("SNM_DECODED", "") or p.stem)
            nom = resolve_plain_label(f"{p.stem} {decoded}")
            # Slight tie-break penalty only if exact same filename
            hits.append(
                FolderMatchHit(
                    rank=0,
                    filename=p.name,
                    filepath=str(p),
                    decoded_name=decoded,
                    plain_label_vi=nom["vi_name"],
                    hybrid_score=round(hybrid, 4),
                    global_cosine=round(best_cos, 4),
                    first_deriv_corr=round(d1, 4),
                    fingerprint_cosine=round(fp_cos, 4),
                    optimal_shift_cm1=round(best_shift, 1),
                    modality=sp.modality,
                )
            )
        except Exception:
            continue

    hits.sort(key=lambda h: (h.hybrid_score, h.filename != q_file), reverse=True)
    top = hits[: max(1, int(top_k))]
    for i, h in enumerate(top, start=1):
        h.rank = i
    return top
