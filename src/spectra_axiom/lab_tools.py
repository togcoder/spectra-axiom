"""v0.5 Failure-Analysis Lab Workbench: Shift-Aware Non-Negative Subtraction, A-vs-B / Dual-Crystal Comparator & Offline Company Folder Matcher."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
import threading
from typing import Any

import numpy as np
from spectra_axiom._fast_dsp import find_peaks, savgol_filter

from spectra_axiom.axioms import evaluate_spectroscopic_axioms
from spectra_axiom.forensics import evaluate_measurement_forensics, evaluate_microstructure
from spectra_axiom.quant_assay import format_unvalidated_gauge_warning, is_gauge_validated
from spectra_axiom.nomenclature import resolve_plain_label
from spectra_axiom.opus_io import (
    OPTICAL_MODALITIES,
    Spectrum,
    convert_atr_to_transmission_equiv,
    estimate_noise_sigma,
    load_opus_file,
)
from spectra_axiom.rules_l1 import evaluate_level1_rules

LAB_GRID_MIN = 400.0
LAB_GRID_MAX = 3760.0
LAB_GRID_STEP = 2.0


def _common_grid(spec_a: Spectrum, spec_b: Spectrum) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Align two spectra onto their shared valid wavenumber grid (full range down to 400 cm^-1)."""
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


def _explain_wavenumber_vi(wn: float, context_wns: list[float] | None = None) -> str:
    """Concise plain-Vietnamese chemical hint with multi-band confirmation and honest abstention."""
    abstain = "Vùng dấu vân tay đặc thù (cần đối chiếu cấu tử)"
    if context_wns is not None:
        pks = list(context_wns)

        def _has(lo: float, hi: float) -> bool:
            return any(lo <= p <= hi for p in pks)

        has_broad_oh = _has(3180.0, 3580.0)
        has_sio = _has(980.0, 1120.0)
        has_ester_co = _has(1100.0, 1295.0)
        has_ester_carbonyl = _has(1726.0, 1758.0)
        has_ox_carbonyl = _has(1675.0, 1732.0)
        # Phyllosilicate M-OH stretches MUST be confirmed by Si-O (980-1120); guards against atmospheric H2O spikes
        if 3665.0 <= wn <= 3685.0 and has_sio:
            return "Mg–OH sắc (Bột tan Talc)"
        if 3685.0 < wn <= 3705.0 and has_sio:
            return "Al–OH / Mg(OH)₂ (Kaolin / MgO hút ẩm)"
        if 3615.0 <= wn <= 3635.0 and has_sio:
            return "Al–OH lớp (Bột khoáng Mica / Upilex)"
        # O-H / N-H broad stretch
        if 3200.0 <= wn <= 3580.0:
            return "Nhóm O–H / N–H (Ẩm, cồn, cellulose, polyamide, epoxy)"
        # =C-H / aromatic C-H (3000-3090): cis-alkene 3000-3020 requires aliphatic/ester lipid companion and no broad OH wing;
        # aromatic C-H 3020-3090 requires ring stretch partner
        if 3000.0 <= wn <= 3020.0 and not has_broad_oh and (_has(2842.0, 2970.0) or has_ester_carbonyl or _has(1450.0, 1475.0)):
            return "C–H vòng thơm / nối đôi (Styrene, ABS, dầu không no)"
        if 3020.0 < wn <= 3090.0 and (_has(1585.0, 1620.0) or _has(1485.0, 1520.0)):
            return "C–H vòng thơm / nối đôi (Styrene, ABS, dầu không no)"
        # Aliphatic C-H (2842-2970): require complete hydrocarbon quartet (>=2 C-H + 1450-1475 + 715-735)
        ch_pks = [p for p in pks if 2842.0 <= p <= 2970.0]
        has_full_aliphatic = (
            len(ch_pks) >= 2
            and (max(ch_pks) - min(ch_pks) >= 25.0)
            and _has(1450.0, 1475.0)
            and _has(715.0, 735.0)
        )
        if 2842.0 <= wn <= 2970.0 and has_full_aliphatic:
            return "C–H mạch no CH₂/CH₃ (Sáp Paraffin, dầu khoáng, PE/PP)"
        # Nitrile / Isocyanate (2225-2285): reject when broad silent-region baseline ripples appear
        if 2225.0 <= wn <= 2285.0 and not (_has(1810.0, 2200.0) or _has(2400.0, 2790.0)):
            return "C≡N Nitrile (ABS/NBR) hoặc N=C=O Isocyanate tự do (Keo PU)"
        # Carbonyls: ester C=O (1732-1758) requires C-O partner (1100-1295); ketone/acid oxidation C=O (1675-1732) is diagnostic
        if 1760.0 <= wn <= 1795.0:
            return "C=O Carbonate / Anhydride / Imide (PC, Polyimide)"
        if 1732.0 <= wn <= 1758.0 and has_ester_co:
            return "C=O Ester / Acrylic / Lão hóa Carbonyl (Keo SGA, PMMA, PET, dầu mỡ)"
        if 1705.0 <= wn < 1732.0:
            return "C=O Ester / Acrylic / Lão hóa Carbonyl (Keo SGA, PMMA, PET, dầu mỡ)"
        if 1675.0 <= wn < 1705.0:
            return "C=O Axit cacboxylic / Nhựa thông (Rosin, axit béo)"
        # Amide I / C=C / Water bend (1620-1668): require Amide II, O-H, or methacrylate =CH2 partner
        if 1620.0 <= wn <= 1668.0 and (_has(1515.0, 1575.0) or has_broad_oh or _has(805.0, 825.0)):
            return "C=C chưa đóng rắn (1638 cm⁻¹) hoặc Amide I / Nước (1640–1655 cm⁻¹)"
        # Aromatic C=C (1585-1618) / Amide II (1485-1555): require partner
        has_arom_pair = (_has(1585.0, 1620.0) or _has(1485.0, 1520.0)) and (
            sum(1 for lo, hi in [(1585.0, 1620.0), (1485.0, 1520.0), (690.0, 712.0), (735.0, 770.0), (815.0, 845.0), (3025.0, 3090.0)] if _has(lo, hi)) >= 2
        )
        if 1585.0 <= wn <= 1618.0 and has_arom_pair:
            return "Vòng thơm C=C (1600) hoặc Muối kim loại COO⁻ (1580)"
        if 1485.0 <= wn <= 1555.0 and (has_arom_pair or _has(1620.0, 1675.0)):
            return "Vòng thơm (1495/1510) hoặc Amide II (1540)"
        # Carbonate (1395-1475 & 865-885): require full carbonate pair or full aliphatic quartet
        has_carb = _has(1395.0, 1480.0) and _has(865.0, 885.0)
        if 1395.0 <= wn <= 1475.0 and (has_carb or has_full_aliphatic):
            return "CaCO₃ (1420 rộng) hoặc Biến dạng CH₂/CH₃ (1455–1465)"
        if 865.0 <= wn <= 885.0 and has_carb:
            return "CaCO₃ đá vôi (đỉnh kim 875 cm⁻¹)"
        # Silicone Si-CH3 (1245-1272): require Si-C (780-820), Si-O-Si without sulfoxide oxidation, or aromatic partner
        if 1245.0 <= wn <= 1272.0 and (
            _has(780.0, 820.0)
            or (_has(1000.0, 1110.0) and not has_ox_carbonyl)
            or has_arom_pair
        ):
            return "Si–CH₃ sắc (Dầu/Cao su Silicone PDMS) hoặc C–O Aryl"
        # Ester C-O / PTFE C-F (1140-1245): require ester C=O (1726-1758) or perfluorinated PTFE CF2 doublet + 615-650 (no CH/OH)
        has_ptfe = (
            _has(1140.0, 1170.0)
            and _has(1195.0, 1235.0)
            and _has(615.0, 650.0)
            and not has_broad_oh
            and not _has(2842.0, 2970.0)
        )
        if 1140.0 <= wn <= 1245.0 and (has_ester_carbonyl or has_ptfe):
            return "C–O Ester / C–F Teflon / S=O Sulfone"
        # Carbohydrate C-O-C (980-1120) / Phyllosilicate Si-O (980-1140):
        # Require mineral M-OH/665 OR core pyranose C-O-C (980-1055) + second C-O / O-H / glycosidic (without sulfoxide/ester confusion)
        coc_pks = [p for p in pks if 980.0 <= p <= 1160.0]
        has_core_coc = _has(980.0, 1055.0)
        has_two_coc = has_core_coc and len(coc_pks) >= 2 and (max(coc_pks) - min(coc_pks) >= 30.0)
        has_mineral_si = _has(3615.0, 3705.0) or _has(655.0, 680.0)
        is_sulfoxide_ox = has_ox_carbonyl and not has_broad_oh
        if 980.0 <= wn <= 1140.0:
            if has_mineral_si:
                return "Si–O Khoáng Silicat/Thủy tinh/Silicone hoặc C–O–C Cellulose/Giấy"
            if wn > 1095.0 and has_ester_carbonyl and not has_broad_oh:
                return "C–O Ester / C–F Teflon / S=O Sulfone"
            if wn <= 1120.0 and has_core_coc and not is_sulfoxide_ox and (
                has_two_coc or has_broad_oh or (_has(840.0, 950.0) and not has_ester_carbonyl)
            ):
                return "Si–O Khoáng Silicat/Thủy tinh/Silicone hoặc C–O–C Cellulose/Giấy"
        # Phenyl ring out-of-plane (690-712): require aromatic ring stretch
        if 690.0 <= wn <= 712.0 and has_arom_pair:
            return "Vòng Phenyl đơn thế (Styrene / PS / ABS / SBR tại 700 cm⁻¹)"
        # C-Cl PVC (600-645): require CH-Cl wagging (1245-1265) and no broad water/OH libration
        if 600.0 <= wn <= 645.0 and _has(1245.0, 1265.0) and not has_broad_oh:
            return "Liên kết C–Cl (Nhựa PVC / phụ gia chống cháy Clo)"
        return abstain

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
        (400.0, 595.0, "Vùng xa hồng ngoại: mạng oxit kim loại (TiO₂/Al₂O₃/Fe₂O₃), CF₂ (508) hoặc biến dạng khung"),
    ]
    for lo, hi, desc in ranges:
        if lo <= wn <= hi:
            return desc
    return abstain



MANUAL_COMPARISON_NOTICE_VI = (
    "CÔNG CỤ SO SÁNH THỦ CÔNG 2 PHỔ (1-với-1): KHÔNG dùng để kết luận lô hàng đạt hay không đạt "
    "(độ báo nhầm đa lô 63–96%). Nếu cần kiểm lô tham khảo, dùng Golden-Lot với tối thiểu 15 phổ chuẩn "
    "(hiện ở trạng thái Chưa kiểm chứng)."
)
MANUAL_COMPARISON_NOTICE_EN = (
    "MANUAL TWO-SPECTRUM COMPARISON ONLY (1-vs-1): NOT a lot pass/fail verdict "
    "(uncalibrated cross-lot FPR is 63–96%). For reference lot screening, use Golden-Lot with >=15 "
    "reference spectra (currently NOT VALIDATED / Chưa kiểm chứng)."
)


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
    # Noise-calibrated GLRT residual detection & Limit-of-Detection (LOD)
    glrt_max_z: float = 0.0
    residual_detected: bool = False
    estimated_lod_pct: float = 0.0
    effective_noise_sigma: float = 0.0
    manual_comparison_only: bool = True
    lot_qc_applicable: bool = False
    scope_notice_vi: str = MANUAL_COMPARISON_NOTICE_VI
    scope_notice_en: str = MANUAL_COMPARISON_NOTICE_EN


def subtract_reference_spectrum(
    sample_spec: Spectrum,
    ref_spec: Spectrum,
    *,
    alpha: float | None = None,
    max_shift_cm1: float = 6.0,
    cross_crystal_harrick: bool = True,
) -> tuple[Spectrum, SubtractionReport]:
    """Subtract a known matrix/adhesive reference B from a mixed sample A without over-subtraction artifacts.

    Solves min_{alpha >= 0, delta in [-max_shift, +max_shift]} (with 0.25 cm^-1 sub-grid refinement)
    of residual energy on reference-active peaks with an asymmetric negative-dip penalty, then runs
    a noise-calibrated GLRT significance test and reports Limit-of-Detection (LOD).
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

    coarse_shifts = np.arange(-max_shift_cm1, max_shift_cm1 + 0.1, LAB_GRID_STEP) if max_shift_cm1 > 0 else np.array([0.0])

    if alpha is not None and np.isfinite(alpha) and alpha >= 0.0:
        # User manually set alpha via slider: coarse + sub-grid (0.25 cm^-1) shift optimization
        best_shift = 0.0
        best_obj = float("inf")
        for sh in coarse_shifts:
            b_sh = _shift_array(yb_pos, float(sh))
            r = ya_pos - float(alpha) * b_sh
            neg = np.minimum(r[valid] + 2.0 * sig_eff, 0.0)
            obj = float(np.mean(r[ref_active] ** 2) + 12.0 * np.mean(neg**2))
            if obj < best_obj:
                best_obj = obj
                best_shift = float(sh)
        if max_shift_cm1 > 0:
            fine_shifts = np.arange(
                max(-max_shift_cm1, best_shift - LAB_GRID_STEP),
                min(max_shift_cm1, best_shift + LAB_GRID_STEP) + 0.05,
                0.25,
            )
            for sh in fine_shifts:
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
        # Automatic shift-aware non-negative optimization (coarse + 0.25 cm^-1 sub-grid refinement)
        best_obj = float("inf")
        opt_alpha = 0.0
        opt_shift = 0.0
        strong_b = valid & (yb_pos >= 0.25 * scale_b)
        if int(np.sum(strong_b)) >= 5:
            ratios = ya_pos[strong_b] / np.maximum(yb_pos[strong_b], 1e-6)
            alpha_hi = float(min(np.percentile(ratios, 75) * 1.25, 2.5 * (scale_a / scale_b)))
        else:
            alpha_hi = float(1.5 * (scale_a / scale_b))
        alpha_grid = np.linspace(0.0, max(alpha_hi, 0.05), 45)
        a_act = ya_pos[ref_active]
        a_val = ya_pos[valid]

        for sh in coarse_shifts:
            b_sh = _shift_array(yb_pos, float(sh))
            b_act = b_sh[ref_active]
            b_val = b_sh[valid]
            for cand_a in alpha_grid:
                r_act = a_act - cand_a * b_act
                r_val = a_val - cand_a * b_val
                neg = np.minimum(r_val + 2.0 * sig_eff, 0.0)
                obj = float(np.mean(r_act**2) + 16.0 * np.mean(neg**2))
                if obj < best_obj:
                    best_obj = obj
                    opt_alpha = float(cand_a)
                    opt_shift = float(sh)

        # Sub-grid (0.25 cm^-1) shift + fine alpha refinement around coarse optimum
        if max_shift_cm1 > 0:
            fine_shifts = np.arange(
                max(-max_shift_cm1, opt_shift - LAB_GRID_STEP),
                min(max_shift_cm1, opt_shift + LAB_GRID_STEP) + 0.05,
                0.25,
            )
            a_step = max(alpha_hi / 44.0, 0.01)
            fine_alphas = np.linspace(max(0.0, opt_alpha - a_step), min(max(alpha_hi, 0.05), opt_alpha + a_step), 17)
            for sh in fine_shifts:
                b_sh = _shift_array(yb_pos, float(sh))
                b_act = b_sh[ref_active]
                b_val = b_sh[valid]
                for cand_a in fine_alphas:
                    r_act = a_act - cand_a * b_act
                    r_val = a_val - cand_a * b_val
                    neg = np.minimum(r_val + 2.0 * sig_eff, 0.0)
                    obj = float(np.mean(r_act**2) + 16.0 * np.mean(neg**2))
                    if obj < best_obj:
                        best_obj = obj
                        opt_alpha = float(cand_a)
                        opt_shift = float(sh)

    b_shifted = _shift_array(yb_pos, opt_shift)
    scaled_ref = opt_alpha * b_shifted
    res_signed = ya_pos - scaled_ref
    res_pos = np.maximum(res_signed, 0.0)

    # Diagnostics + Noise-Calibrated GLRT & LOD
    var_before = float(np.sum(ya_pos[valid] ** 2)) + 1e-12
    var_after = float(np.sum(res_pos[valid] ** 2))
    removed_pct = round(max(0.0, min(100.0, 100.0 * (1.0 - var_after / var_before))), 1)

    min_neg = float(np.min(res_signed[valid])) if np.any(valid) else 0.0
    over_sub_ratio = round(abs(min(0.0, min_neg)) / scale_a, 3)
    over_sub_warn = over_sub_ratio > 0.12

    res_peak = float(np.max(res_pos[valid])) if np.any(valid) else 1e-4
    # Combined propagated measurement noise: sigma_comb = sqrt(sigma_A^2 + (alpha * sigma_B)^2)
    sig_comb = float(np.hypot(sample_spec.sigma_noise, opt_alpha * ref_spec.sigma_noise))
    res_sig = max(estimate_noise_sigma(grid, res_pos, valid), sig_comb, 1e-5)
    res_snr = round(float(res_peak / max(res_sig, 1e-5)), 1)
    glrt_max_z = round(float(res_peak / max(res_sig, 1e-5)), 2)
    lod_pct = round(float(100.0 * (5.0 * res_sig / scale_a)), 2)

    # Extract top residual peaks with GLRT z-score significance (detects trace bands above 5*sigma_eff)
    pk_height_floor = max(0.02 * scale_a, 5.0 * res_sig, 0.12 * res_peak)
    pk_prom_floor = max(0.012 * scale_a, 3.0 * res_sig, 0.06 * res_peak)
    pks, _ = find_peaks(
        np.where(valid, res_pos, 0.0),
        height=pk_height_floor,
        prominence=pk_prom_floor,
        distance=6,
    )
    top_res_peaks: list[dict[str, Any]] = []
    all_res_wns = [round(float(grid[i]), 1) for i in pks]
    for idx in sorted(pks, key=lambda i: float(res_pos[i]), reverse=True)[:6]:
        w_val = round(float(grid[idx]), 1)
        z_pk = round(float(res_pos[idx] / max(res_sig, 1e-5)), 2)
        top_res_peaks.append(
            {
                "wavenumber_cm1": w_val,
                "absorbance": round(float(res_pos[idx]), 4),
                "z_score": z_pk,
                "glrt_significant": bool(z_pk >= 5.0),
                "hint_vi": _explain_wavenumber_vi(w_val, context_wns=all_res_wns),
            }
        )

    residual_detected = bool(
        glrt_max_z >= 5.0
        and any(p["glrt_significant"] for p in top_res_peaks)
        and res_peak >= max(0.02 * scale_a, 5.0 * res_sig)
    )

    sname = str(sample_spec.metadata.get("file", "Mẫu hỗn hợp A"))
    rname = str(ref_spec.metadata.get("file", "Keo/Nền gốc B"))
    if not residual_detected:
        sum_vi = (
            f"So sánh tách trừ thủ công 2 phổ (1-với-1): sau khi trừ {rname} (α={opt_alpha:.2f}, dịch δ={opt_shift:+.2f} cm⁻¹), "
            f"đã loại {removed_pct:.1f}% năng lượng phổ — phần dư dưới ngưỡng GLRT 5σ "
            f"(Z_max={glrt_max_z:.1f}, LOD≈{lod_pct:.1f}% đỉnh nền). "
            f"Chỉ dùng đối chiếu thủ công 2 phổ, KHÔNG dùng để kết luận lô hàng đạt hay không đạt."
        )
    else:
        pk_str = ", ".join(f"{p['wavenumber_cm1']:.0f} cm⁻¹ (Z={p['z_score']:.1f})" for p in top_res_peaks[:4]) or "không rõ"
        sum_vi = (
            f"So sánh tách trừ thủ công 2 phổ (1-với-1): đã trừ nền {rname} (α={opt_alpha:.2f}, dịch δ={opt_shift:+.2f} cm⁻¹, loại {removed_pct:.1f}% năng lượng). "
            f"Phần dư nổi bật tại {pk_str} (SNR phần dư ≈ {res_snr:.0f}, LOD≈{lod_pct:.1f}%)"
            + (" — CẢNH BÁO: có dấu hiệu trừ quá tay (hố âm >12%), nên kéo nhẹ thanh trượt α xuống." if over_sub_warn else ".")
            + " Chỉ dùng phân tích dị vật/đối chiếu thủ công 2 phổ, KHÔNG dùng để kết luận lô hàng đạt hay không đạt."
        )

    # Build a full, first-class Spectrum object for the extracted contaminant R so it flows straight into analyze_spectrum_full!
    res_meta = {
        "file": f"RESIDUAL({sname} - {opt_alpha:.2f}*{rname})",
        "reader": "spectral_subtraction",
        "subtracted_reference": rname,
        "subtraction_alpha": round(opt_alpha, 4),
        "subtraction_shift_cm1": round(opt_shift, 2),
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
        modality_provenance=sample_spec.modality_provenance,
        modality_verified=sample_spec.modality_verified,
    )

    step_plot = max(1, grid.size // 420)
    report = SubtractionReport(
        sample_name=sname,
        reference_name=rname,
        optimal_alpha=round(opt_alpha, 3),
        optimal_shift_cm1=round(opt_shift, 2),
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
        glrt_max_z=glrt_max_z,
        residual_detected=residual_detected,
        estimated_lod_pct=lod_pct,
        effective_noise_sigma=round(res_sig, 6),
    )
    return residual_spec, report


@dataclass
class MultiSubtractionReport:
    """Result of joint multi-reference non-negative spectral subtraction: R = A - sum_m alpha_m * B_m(nu + delta_m)."""

    sample_name: str
    reference_names: list[str]
    optimal_alphas: list[float]
    optimal_shifts_cm1: list[float]
    removed_variance_pct: float
    over_subtraction_ratio: float
    glrt_max_z: float
    residual_detected: bool
    estimated_lod_pct: float
    top_residual_peaks_cm1: list[dict[str, Any]] = field(default_factory=list)
    summary_vi: str = ""
    manual_comparison_only: bool = True
    lot_qc_applicable: bool = False
    scope_notice_vi: str = MANUAL_COMPARISON_NOTICE_VI
    scope_notice_en: str = MANUAL_COMPARISON_NOTICE_EN


def subtract_multiple_references(
    sample_spec: Spectrum,
    ref_specs: list[Spectrum],
    *,
    max_shift_cm1: float = 4.0,
    cross_crystal_harrick: bool = True,
) -> tuple[Spectrum, MultiSubtractionReport]:
    """Simultaneously subtract M >= 1 known matrix/additive references using shift-aligned non-negative least squares."""
    if not ref_specs:
        raise ValueError("subtract_multiple_references requires at least one reference spectrum.")
    if len(ref_specs) == 1:
        res_sp, rep = subtract_reference_spectrum(
            sample_spec, ref_specs[0], max_shift_cm1=max_shift_cm1, cross_crystal_harrick=cross_crystal_harrick
        )
        return res_sp, MultiSubtractionReport(
            sample_name=rep.sample_name,
            reference_names=[rep.reference_name],
            optimal_alphas=[rep.optimal_alpha],
            optimal_shifts_cm1=[rep.optimal_shift_cm1],
            removed_variance_pct=rep.removed_variance_pct,
            over_subtraction_ratio=rep.over_subtraction_ratio,
            glrt_max_z=rep.glrt_max_z,
            residual_detected=rep.residual_detected,
            estimated_lod_pct=rep.estimated_lod_pct,
            top_residual_peaks_cm1=rep.top_residual_peaks_cm1,
            summary_vi=rep.summary_vi,
            manual_comparison_only=True,
            lot_qc_applicable=False,
            scope_notice_vi=MANUAL_COMPARISON_NOTICE_VI,
            scope_notice_en=MANUAL_COMPARISON_NOTICE_EN,
        )

    from scipy.optimize import minimize

    lo = max(LAB_GRID_MIN, sample_spec.min_wn, *(r.min_wn for r in ref_specs))
    hi = min(LAB_GRID_MAX, sample_spec.max_wn, *(r.max_wn for r in ref_specs))
    if hi <= lo + 40.0:
        raise ValueError(f"Insufficient shared overlap for multi-reference subtraction ({lo:.0f}-{hi:.0f} cm^-1).")
    grid = np.arange(np.ceil(lo / LAB_GRID_STEP) * LAB_GRID_STEP, np.floor(hi / LAB_GRID_STEP) * LAB_GRID_STEP + 0.5, LAB_GRID_STEP)
    valid = np.interp(grid, sample_spec.wavenumbers, sample_spec.valid_mask.astype(float)) >= 0.99

    mod_a = OPTICAL_MODALITIES.get(sample_spec.modality, {})
    ya = np.maximum(np.interp(grid, sample_spec.wavenumbers, sample_spec.corrected), 0.0)
    if cross_crystal_harrick and any(
        OPTICAL_MODALITIES.get(r.modality, {}).get("is_atr") != mod_a.get("is_atr") for r in ref_specs
    ):
        ya = np.maximum(convert_atr_to_transmission_equiv(grid, ya, sample_spec.modality), 0.0)
        do_harrick = True
    else:
        do_harrick = False

    B_list: list[np.ndarray] = []
    shifts_opt: list[float] = []
    for r in ref_specs:
        vr = np.interp(grid, r.wavenumbers, r.valid_mask.astype(float)) >= 0.99
        valid &= vr
        yr = np.maximum(np.interp(grid, r.wavenumbers, r.corrected), 0.0)
        if do_harrick:
            yr = np.maximum(convert_atr_to_transmission_equiv(grid, yr, r.modality), 0.0)
        # Align each reference individually via sub-grid correlation shift
        best_sh = 0.0
        if max_shift_cm1 > 0:
            best_c = -1.0
            for sh in np.arange(-max_shift_cm1, max_shift_cm1 + 0.1, LAB_GRID_STEP):
                y_sh = _shift_array(yr, float(sh))
                c = _cosine_sim(ya[valid], y_sh[valid])
                if c > best_c:
                    best_c = c
                    best_sh = float(sh)
            for sh in np.arange(max(-max_shift_cm1, best_sh - 2.0), min(max_shift_cm1, best_sh + 2.0) + 0.05, 0.5):
                y_sh = _shift_array(yr, float(sh))
                c = _cosine_sim(ya[valid], y_sh[valid])
                if c > best_c:
                    best_c = c
                    best_sh = float(sh)
            yr = _shift_array(yr, best_sh)
        shifts_opt.append(round(best_sh, 2))
        B_list.append(yr)

    B_mat = np.column_stack(B_list)  # P x M
    scale_a = float(max(np.max(ya[valid]), 1e-4))
    sig_eff = max(sample_spec.sigma_noise, 0.002 * scale_a)
    B_val = B_mat[valid]
    ya_val = ya[valid]
    ref_active = np.any(B_val >= 0.08 * np.max(B_val, axis=0, keepdims=True), axis=1)
    if int(np.sum(ref_active)) < 15:
        ref_active = np.ones(ya_val.size, dtype=bool)

    def _obj(alphas: np.ndarray) -> float:
        r_val = ya_val - B_val @ alphas
        neg = np.minimum(r_val + 2.0 * sig_eff, 0.0)
        return float(np.mean(r_val[ref_active] ** 2) + 16.0 * np.mean(neg**2))

    # NNLS warm start
    from spectra_axiom._fast_dsp import nnls as _nnls
    a0, _ = _nnls(B_val, ya_val)
    res_opt = minimize(_obj, a0, method="L-BFGS-B", bounds=[(0.0, None)] * len(ref_specs))
    alphas = np.maximum(res_opt.x, 0.0)

    recon = B_mat @ alphas
    res_signed = ya - recon
    res_pos = np.maximum(res_signed, 0.0)

    var_before = float(np.sum(ya[valid] ** 2)) + 1e-12
    var_after = float(np.sum(res_pos[valid] ** 2))
    removed_pct = round(max(0.0, min(100.0, 100.0 * (1.0 - var_after / var_before))), 1)
    over_sub_ratio = round(abs(min(0.0, float(np.min(res_signed[valid])))) / scale_a, 3)

    sig_comb = float(np.sqrt(sample_spec.sigma_noise**2 + sum((float(a) * r.sigma_noise) ** 2 for a, r in zip(alphas, ref_specs))))
    res_sig = max(estimate_noise_sigma(grid, res_pos, valid), sig_comb, 1e-5)
    res_peak = float(np.max(res_pos[valid])) if np.any(valid) else 1e-4
    glrt_z = round(float(res_peak / max(res_sig, 1e-5)), 2)
    lod_pct = round(float(100.0 * (5.0 * res_sig / scale_a)), 2)

    pks, _ = find_peaks(
        np.where(valid, res_pos, 0.0),
        height=max(0.04 * scale_a, 5.0 * res_sig, 0.12 * res_peak),
        prominence=max(0.025 * scale_a, 3.0 * res_sig, 0.06 * res_peak),
        distance=6,
    )
    top_res_peaks: list[dict[str, Any]] = []
    all_res_wns = [round(float(grid[i]), 1) for i in pks]
    for idx in sorted(pks, key=lambda i: float(res_pos[i]), reverse=True)[:6]:
        w_val = round(float(grid[idx]), 1)
        z_pk = round(float(res_pos[idx] / max(res_sig, 1e-5)), 2)
        top_res_peaks.append({
            "wavenumber_cm1": w_val,
            "absorbance": round(float(res_pos[idx]), 4),
            "z_score": z_pk,
            "glrt_significant": bool(z_pk >= 5.0),
            "hint_vi": _explain_wavenumber_vi(w_val, context_wns=all_res_wns),
        })
    res_det = bool(glrt_z >= 5.0 and any(p["glrt_significant"] for p in top_res_peaks) and res_peak >= max(0.03 * scale_a, 5.0 * res_sig))

    sname = str(sample_spec.metadata.get("file", "Sample"))
    rnames = [str(r.metadata.get("file", f"Ref_{i+1}")) for i, r in enumerate(ref_specs)]
    sum_vi = (
        f"So sánh tách trừ thủ công đa nền: đã trừ đồng thời {len(ref_specs)} phổ nền "
        f"({', '.join(f'{n}: α={a:.2f}' for n, a in zip(rnames, alphas))}), "
        f"loại {removed_pct:.1f}% năng lượng (GLRT Z_max={glrt_z:.1f}, LOD≈{lod_pct:.1f}%). "
        f"Chỉ dùng phân tích dị vật/đối chiếu thủ công, KHÔNG dùng để kết luận lô hàng đạt hay không đạt."
    )
    res_spec = Spectrum(
        wavenumbers=grid,
        absorbance=res_pos.copy(),
        baseline=np.zeros_like(grid),
        corrected=res_pos.copy(),
        valid_mask=valid.copy(),
        sigma_noise=res_sig,
        modality=sample_spec.modality,
        source_unit="AB_MULTI_SUBTRACTED",
        mask_ranges=dict(sample_spec.mask_ranges),
        metadata={"file": f"MULTI_RESIDUAL({sname})", "reader": "multi_spectral_subtraction"},
        raw_wavenumbers=grid.copy(),
        raw_absorbance=res_pos.copy(),
        raw_snr=round(float(res_peak / max(res_sig, 1e-5)), 1),
        modality_provenance=sample_spec.modality_provenance,
        modality_verified=sample_spec.modality_verified,
    )
    return res_spec, MultiSubtractionReport(
        sample_name=sname,
        reference_names=rnames,
        optimal_alphas=[round(float(a), 3) for a in alphas],
        optimal_shifts_cm1=shifts_opt,
        removed_variance_pct=removed_pct,
        over_subtraction_ratio=over_sub_ratio,
        glrt_max_z=glrt_z,
        residual_detected=res_det,
        estimated_lod_pct=lod_pct,
        top_residual_peaks_cm1=top_res_peaks,
        summary_vi=sum_vi,
        manual_comparison_only=True,
        lot_qc_applicable=False,
        scope_notice_vi=MANUAL_COMPARISON_NOTICE_VI,
        scope_notice_en=MANUAL_COMPARISON_NOTICE_EN,
    )


@dataclass
class ComparisonReport:
    """Manual 1-vs-1 A-vs-B spectral comparison & verified Ge-vs-Di depth profiling (NOT a lot QC verdict)."""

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
    glrt_max_z: float = 0.0
    subtraction_residual_energy_pct: float = 0.0
    estimated_lod_pct: float = 0.0
    consistent_with_subtraction: bool = True
    display_label_vi: str = ""
    display_label_en: str = ""
    summary_vi: str = ""
    manual_comparison_only: bool = True
    lot_qc_applicable: bool = False
    scope_notice_vi: str = MANUAL_COMPARISON_NOTICE_VI
    scope_notice_en: str = MANUAL_COMPARISON_NOTICE_EN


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
    """Manual 1-vs-1 comparison of two spectra (formula/contaminant inspection or verified Ge vs Di depth profiling; NOT a lot pass/fail verdict)."""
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

    # Guard dual-crystal mode: require BOTH modalities to be verified (explicit or hardware metadata),
    # never auto-triggering dual-crystal depth profiling from unverified filename/range heuristics.
    raw_pair_ge_di = {spec_a.modality, spec_b.modality} == {"ge_atr", "diamond_atr"}
    both_verified = bool(getattr(spec_a, "modality_verified", True)) and bool(getattr(spec_b, "modality_verified", True))
    dual_crystal = raw_pair_ge_di and both_verified

    # Optimize micro-shift delta in [-max_shift, +max_shift] with coarse + 0.25 cm^-1 sub-grid refinement
    coarse_shifts = np.arange(-max_shift_cm1, max_shift_cm1 + 0.1, LAB_GRID_STEP) if max_shift_cm1 > 0 else np.array([0.0])
    best_cos = -1.0
    best_shift = 0.0
    best_yb = yb
    for sh in coarse_shifts:
        yb_sh = _shift_array(yb, float(sh))
        c = _cosine_sim(ya[valid], yb_sh[valid])
        if c > best_cos:
            best_cos = c
            best_shift = float(sh)
            best_yb = yb_sh
    if max_shift_cm1 > 0:
        fine_shifts = np.arange(
            max(-max_shift_cm1, best_shift - LAB_GRID_STEP),
            min(max_shift_cm1, best_shift + LAB_GRID_STEP) + 0.05,
            0.25,
        )
        for sh in fine_shifts:
            yb_sh = _shift_array(yb, float(sh))
            c = _cosine_sim(ya[valid], yb_sh[valid])
            if c > best_cos:
                best_cos = c
                best_shift = float(sh)
                best_yb = yb_sh

    d1_corr = max(0.0, _first_deriv_corr(ya, best_yb, valid))
    fp_lo = max(LAB_GRID_MIN, float(grid[0]))
    fp_mask = valid & (grid >= fp_lo) & (grid <= 1800.0)
    fp_cos = _cosine_sim(ya[fp_mask], best_yb[fp_mask]) if int(np.sum(fp_mask)) > 20 else best_cos
    hybrid = round(0.45 * best_cos + 0.40 * d1_corr + 0.15 * fp_cos, 4)

    # Projection-aligned difference curve (A - alpha_proj * B) + noise-calibrated GLRT scale
    # Avoids unit-max normalization artifacts when a newly added component raises max(A) and artificially depresses native B bands.
    scale_a = max(float(np.max(ya[valid])), 1e-4)
    scale_b = max(float(np.max(best_yb[valid])), 1e-4)
    na = ya / scale_a
    nb = best_yb / scale_b
    alpha_proj = float(np.dot(na[valid], nb[valid]) / max(float(np.dot(nb[valid], nb[valid])), 1e-12))
    nb_scaled = alpha_proj * nb
    diff = np.where(valid, na - nb_scaled, 0.0)

    sig_norm_a = max(spec_a.sigma_noise / scale_a, 1e-4)
    sig_norm_b = max(spec_b.sigma_noise / scale_b, 1e-4)
    sig_diff = float(np.hypot(sig_norm_a, alpha_proj * sig_norm_b))
    emp_diff_sig = estimate_noise_sigma(grid, np.abs(diff), valid)
    sig_eff_norm = max(sig_diff, emp_diff_sig, 1e-4)

    # Projection-based non-negative residual energy (unified with Subtract!)
    res_ab = na[valid] - nb_scaled[valid]
    sub_res_energy_pct = round(float(100.0 * np.sum(res_ab**2) / max(float(np.sum(na[valid] ** 2)), 1e-12)), 2)
    glrt_max_z = round(float(np.max(np.abs(diff[valid])) / max(sig_eff_norm, 1e-5)), 2) if np.any(valid) else 0.0
    lod_pct = round(float(100.0 * 5.0 * sig_eff_norm), 2)

    abstain_hint = "Vùng dấu vân tay đặc thù (cần đối chiếu cấu tử)"

    def _top_diff_peaks(sig: np.ndarray, direction_tag: str) -> list[dict[str, Any]]:
        h_thr = max(0.02, 5.0 * sig_eff_norm)
        p_thr = max(0.012, 3.0 * sig_eff_norm)
        pks, _ = find_peaks(sig, height=h_thr, prominence=p_thr, distance=6)
        ctx_wns = [round(float(grid[i]), 1) for i in pks]
        out: list[dict[str, Any]] = []
        for idx in sorted(pks, key=lambda i: float(sig[i]), reverse=True)[:5]:
            w_val = round(float(grid[idx]), 1)
            z_pk = round(float(sig[idx] / max(sig_eff_norm, 1e-5)), 2)
            # Beer-Lambert dilution guard on +B: when A still retains >25% of scaled B at this band,
            # the negative residual reflects partial matrix dilution rather than a unique chemical species of B.
            if direction_tag == "+B" and (float(sig[idx]) / max(float(nb_scaled[idx]), 1e-6) < 0.75):
                hint_vi = abstain_hint
            else:
                hint_vi = _explain_wavenumber_vi(w_val, context_wns=ctx_wns)
            out.append(
                {
                    "wavenumber_cm1": w_val,
                    "delta_norm": round(float(sig[idx]), 3),
                    "z_score": z_pk,
                    "hint_vi": hint_vi,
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

    # Guard polymer-specific aging/wax indicators against water-dominated (aqueous) matrices
    oh_band = valid & (grid >= 3100.0) & (grid <= 3600.0)
    hoh_band = valid & (grid >= 1590.0) & (grid <= 1690.0)
    is_aqueous_pair = bool(
        np.any(oh_band)
        and np.any(hoh_band)
        and float(np.max(na[oh_band])) >= 0.45
        and float(np.max(nb[oh_band])) >= 0.45
        and float(np.max(na[hoh_band])) >= 0.25
        and float(np.max(nb[hoh_band])) >= 0.25
    )

    drift_notes: list[str] = []
    if raw_pair_ge_di and not both_verified:
        drift_notes.append(
            f"Cảnh báo đầu đo chưa xác minh: A={spec_a.modality} ({getattr(spec_a, 'modality_provenance', 'unknown')}) "
            f"vs B={spec_b.modality} ({getattr(spec_b, 'modality_provenance', 'unknown')}) — đã tắt tự động phân tầng Ge/Di để tránh diễn giải sai."
        )
    if ax_a.methacrylate_cure_state != ax_b.methacrylate_cure_state:
        if is_gauge_validated("uv_acrylate_conversion"):
            drift_notes.append(
                f"Lệch trạng thái đóng rắn keo SGA: A={ax_a.methacrylate_cure_state} vs B={ax_b.methacrylate_cure_state}."
            )
        else:
            pa = f"{ax_a.estimated_cure_conversion_pct:.0f}%" if ax_a.estimated_cure_conversion_pct is not None else "N/A"
            pb = f"{ax_b.estimated_cure_conversion_pct:.0f}%" if ax_b.estimated_cure_conversion_pct is not None else "N/A"
            drift_notes.append(
                format_unvalidated_gauge_warning(
                    "uv_acrylate_conversion",
                    f"sai khác tín hiệu dải acrylate/methacrylate giữa hai phổ (tỷ lệ quy đổi tham khảo A={pa} vs B={pb})",
                )
            )
    elif ax_a.estimated_cure_conversion_pct is not None and ax_b.estimated_cure_conversion_pct is not None:
        dc = abs(ax_a.estimated_cure_conversion_pct - ax_b.estimated_cure_conversion_pct)
        if dc >= 8.0:
            if is_gauge_validated("uv_acrylate_conversion"):
                drift_notes.append(
                    f"Chênh lệch độ đóng rắn keo SGA: A={ax_a.estimated_cure_conversion_pct:.0f}% vs B={ax_b.estimated_cure_conversion_pct:.0f}% (Δ={dc:.0f}%)."
                )
            else:
                drift_notes.append(
                    format_unvalidated_gauge_warning(
                        "uv_acrylate_conversion",
                        f"chênh lệch tỷ lệ quy đổi C=C acrylate/methacrylate tham khảo A={ax_a.estimated_cure_conversion_pct:.0f}% vs B={ax_b.estimated_cure_conversion_pct:.0f}% (Δ={dc:.0f}%)",
                    )
                )
    if not is_aqueous_pair and ax_a.surface_wax_bloom != ax_b.surface_wax_bloom:
        drift_notes.append(
            f"Khác biệt lớp sáp nổi bề mặt (WAX+): A={'CÓ' if ax_a.surface_wax_bloom else 'KHÔNG'} vs B={'CÓ' if ax_b.surface_wax_bloom else 'KHÔNG'}."
        )
    if not is_aqueous_pair and ms_a.carbonyl_aging_index is not None and ms_b.carbonyl_aging_index is not None:
        dci = abs(ms_a.carbonyl_aging_index - ms_b.carbonyl_aging_index)
        if dci >= 0.05:
            if is_gauge_validated("carbonyl_oxidation_index"):
                drift_notes.append(
                    f"Lệch mức độ lão hóa nhiệt (Carbonyl Aging Index): A={ms_a.carbonyl_aging_index:.3f} vs B={ms_b.carbonyl_aging_index:.3f}."
                )
            else:
                drift_notes.append(
                    format_unvalidated_gauge_warning(
                        "carbonyl_oxidation_index",
                        f"chênh lệch tỷ số dải carbonyl tham khảo (A1715/A1460): A={ms_a.carbonyl_aging_index:.3f} vs B={ms_b.carbonyl_aging_index:.3f}",
                    )
                )
    if not is_aqueous_pair and ms_a.pet_crystallinity_index is not None and ms_b.pet_crystallinity_index is not None:
        dpet = abs(ms_a.pet_crystallinity_index - ms_b.pet_crystallinity_index)
        if dpet >= 0.25:
            if is_gauge_validated("crystallinity_pet"):
                drift_notes.append(
                    f"Lệch độ kết tinh PET (A1340/A1410): A={ms_a.pet_crystallinity_index:.2f} vs B={ms_b.pet_crystallinity_index:.2f}."
                )
            else:
                drift_notes.append(
                    format_unvalidated_gauge_warning(
                        "crystallinity_pet",
                        f"chênh lệch tỷ số dải PET tham khảo (A1340/A1410): A={ms_a.pet_crystallinity_index:.2f} vs B={ms_b.pet_crystallinity_index:.2f}",
                    )
                )
    if dual_crystal:
        shallow_lbl = la if spec_a.modality == "ge_atr" else lb
        deep_lbl = lb if spec_a.modality == "ge_atr" else la
        drift_notes.append(
            f"Chế độ Phân tầng Chiều sâu (Ge ~0.65 µm vs Di ~2.0 µm): đỉnh vượt trội trên '{shallow_lbl}' là lớp phủ/tạp chất mặt ngoài (<0.6 µm), còn đỉnh mạnh hơn trên '{deep_lbl}' là nền vật liệu bên trong."
        )

    # Check statistically significant localized trace band (prevents Compare=IDENTICAL vs Subtract=DETECTED contradiction!)
    # Guard far-IR (<450 cm^-1) detector cutoff and atmospheric H2O (>3650 cm^-1) edges on the low-delta trace clause.
    _is_interior = lambda p: 450.0 <= float(p["wavenumber_cm1"]) <= 3650.0
    sig_trace_peak = (
        glrt_max_z >= 8.0
        and any(p["delta_norm"] >= 0.08 and p["z_score"] >= 8.0 for p in (excess_a + excess_b))
        and (sub_res_energy_pct >= 0.25 or glrt_max_z >= 15.0)
    ) or (
        glrt_max_z >= 12.0
        and any(p["delta_norm"] >= 0.025 and p["z_score"] >= 12.0 and _is_interior(p) for p in (excess_a + excess_b))
    )
    if sig_trace_peak and not drift_notes and not dual_crystal:
        top_tr = sorted(excess_a + excess_b, key=lambda p: p["delta_norm"], reverse=True)[0]
        drift_notes.append(
            f"Phát hiện đỉnh phụ dư vượt ngưỡng GLRT tại {top_tr['wavenumber_cm1']:.0f} cm⁻¹ "
            f"(Δ={top_tr['delta_norm']*100:.1f}%, Z={top_tr['z_score']:.1f}, {top_tr['direction']}: {top_tr['hint_vi']})."
        )

    max_diff = float(np.max(np.abs(diff))) if diff.size else 0.0
    if dual_crystal:
        verdict = "DUAL_CRYSTAL_DEPTH_PROFILE"
        display_label_vi = "Phân tầng chiều sâu giữa 2 phổ (Ge vs Di — so sánh thủ công, không kết luận lô)"
        display_label_en = "Two-spectrum depth profile (Ge vs Di — manual 1-vs-1 inspection, not a lot verdict)"
        verdict_vi = (
            f"So sánh phân tầng thủ công 2 phổ lớp mặt (Ge) vs lõi (Di) — độ tương đồng tổng thể {hybrid*100:.1f}%. "
            f"Chỉ dùng đối chiếu thủ công 2 phổ (1-với-1), KHÔNG dùng để kết luận lô hàng."
        )
    elif hybrid >= 0.94 and max_diff < 0.14 and not drift_notes and not sig_trace_peak:
        verdict = "IDENTICAL_MATCH"
        display_label_vi = "Hai phổ rất tương đồng (so sánh thủ công 1-với-1 — không kết luận lô)"
        display_label_en = "Two spectra closely match (manual 1-vs-1 comparison — not a lot verdict)"
        verdict_vi = (
            f"Hai phổ rất tương đồng ({hybrid*100:.1f}%) trên toàn phổ, đạo hàm bậc 1 và không có đỉnh dư GLRT nổi bật (LOD≈{lod_pct:.1f}%). "
            f"Chỉ là so sánh thủ công 2 phổ (1-với-1), KHÔNG dùng để kết luận lô hàng đạt hay không đạt."
        )
    elif hybrid >= 0.88 and (drift_notes or max_diff >= 0.14 or sig_trace_peak):
        verdict = "BATCH_DRIFT_WARNING"
        display_label_vi = "Khác biệt cục bộ giữa 2 phổ (so sánh thủ công 1-với-1 — không kết luận lô)"
        display_label_en = "Localized spectral difference between 2 spectra (manual 1-vs-1 comparison — not a lot verdict)"
        verdict_vi = (
            f"Khác biệt cục bộ giữa 2 phổ ({hybrid*100:.1f}%) — cùng nền phổ chính nhưng có chênh lệch đỉnh cục bộ "
            f"(Z_max={glrt_max_z:.1f}) hoặc trạng thái bề mặt/đóng rắn/sáp. "
            f"Chỉ là so sánh thủ công 2 phổ (1-với-1), KHÔNG dùng để kết luận lô hàng đạt hay không đạt."
        )
    elif hybrid >= 0.72:
        verdict = "SIMILAR_FAMILY_DIFFERENT_FORMULA"
        display_label_vi = "Cùng họ vật liệu nhưng khác đỉnh giữa 2 phổ (so sánh thủ công — không kết luận lô)"
        display_label_en = "Similar material family with spectral divergence (manual 1-vs-1 comparison — not a lot verdict)"
        verdict_vi = (
            f"Cùng họ vật liệu nhưng khác cấu trúc đỉnh giữa 2 phổ ({hybrid*100:.1f}%) — có thể khác tỷ lệ chất độn, "
            f"chất hóa dẻo hoặc đồng trùng hợp. Chỉ là so sánh thủ công 2 phổ (1-với-1), KHÔNG dùng để kết luận lô hàng."
        )
    else:
        verdict = "DIFFERENT_MATERIAL"
        display_label_vi = "Hai phổ khác bản chất vật liệu (so sánh thủ công 1-với-1 — không kết luận lô)"
        display_label_en = "Spectrally distinct materials (manual 1-vs-1 comparison — not a lot verdict)"
        verdict_vi = (
            f"Hai phổ khác bản chất hóa học ({hybrid*100:.1f}%). "
            f"Chỉ là so sánh thủ công 2 phổ (1-với-1), KHÔNG dùng để kết luận lô hàng."
        )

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
        optimal_shift_cm1=round(best_shift, 2),
        cross_crystal_harrick_applied=harrick_applied,
        dual_crystal_mode=dual_crystal,
        excess_in_a=excess_a,
        excess_in_b=excess_b,
        process_drift_notes=drift_notes,
        wavenumbers=[round(float(x), 1) for x in grid[::step_plot]],
        curve_a_norm=[round(float(x), 4) for x in na[::step_plot]],
        curve_b_norm=[round(float(x), 4) for x in nb[::step_plot]],
        diff_curve=[round(float(x), 4) for x in diff[::step_plot]],
        glrt_max_z=glrt_max_z,
        subtraction_residual_energy_pct=sub_res_energy_pct,
        estimated_lod_pct=lod_pct,
        consistent_with_subtraction=True,
        display_label_vi=display_label_vi,
        display_label_en=display_label_en,
        summary_vi=verdict_vi,
        manual_comparison_only=True,
        lot_qc_applicable=False,
        scope_notice_vi=MANUAL_COMPARISON_NOTICE_VI,
        scope_notice_en=MANUAL_COMPARISON_NOTICE_EN,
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
    """100% offline local company folder matcher ranking spectrum files via hybrid Cosine + 1st-Deriv + Fingerprint score."""
    root = Path(folder_path)
    if not root.exists() or not root.is_dir():
        raise FileNotFoundError(f"Company reference folder not found: {root}")
    root_resolved = root.resolve()

    candidates = sorted(
        p for p in root.rglob("*")
        if p.is_file()
        and (p.suffix.lower() in (".0", ".1", ".2", ".jdx", ".dx", ".spa", ".spg", ".spc", ".sp", ".csv", ".tsv", ".txt", ".asc", ".dpt"))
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
            fp_mask = valid & (grid >= max(LAB_GRID_MIN, float(grid[0]))) & (grid <= 1800.0)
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


def evaluate_folder_golden_lot(
    folder: str | Path,
    *,
    material_name: str,
    test_files: list[str | Path] | None = None,
    test_spectra: list[tuple[str, Spectrum]] | None = None,
    lang: str = "vi",
    use_irls_emsc: bool = False,
    min_reference_spectra: int | None = None,
) -> dict[str, Any]:
    """Train a Golden-Lot control envelope from all spectra in `folder` and optionally score `test_files`.

    Below `min_reference_spectra` (default 15, empirically derived from the Round 7 DEV curve),
    NO PASS/FAIL verdict is emitted: decisions return `INSUFFICIENT_REFERENCE_SPECTRA` with
    exact `additional_spectra_needed`. All outputs carry `NOT_VALIDATED` / `Chưa kiểm chứng`.
    """
    from spectra_axiom.golden_lot import (
        LOT_QC_UNVERIFIED_WARNING_EN,
        LOT_QC_UNVERIFIED_WARNING_VI,
        LOT_QC_VALIDATION_STATUS,
        MIN_REFERENCE_SPECTRA,
        LotReleaseDecision,
        build_golden_lot_envelope,
        format_insufficient_reference_summary,
    )

    root = Path(folder)
    exts = {".0", ".1", ".2", ".jdx", ".dx", ".spa", ".spg", ".spc", ".sp", ".csv", ".tsv", ".txt", ".asc", ".dpt"}
    train_paths = sorted(p for p in root.iterdir() if p.is_file() and p.suffix.lower() in exts)
    train_specs = [load_opus_file(p) for p in train_paths]
    min_ref = MIN_REFERENCE_SPECTRA if min_reference_spectra is None else max(3, int(min_reference_spectra))
    n_train = len(train_specs)
    if n_train == 0:
        raise ValueError(
            f"No readable spectra found in {root} (minimum {min_ref} reference spectra required; "
            f"need {min_ref} more reference spectra)."
        )
    need_more = max(0, min_ref - n_train)
    env_id = f"lot_{material_name.lower().replace(' ', '_')}"

    if n_train < 3:
        sum_vi = format_insufficient_reference_summary(n_train, min_ref, lang="vi")
        sum_en = format_insufficient_reference_summary(n_train, min_ref, lang="en")
        decisions = []
        test_entries: list[tuple[str, str]] = [(str(tf), Path(tf).name) for tf in (test_files or [])]
        for sname, _ in (test_spectra or []):
            test_entries.append((sname, sname))
        for file_ref, sname in test_entries:
            dec = LotReleaseDecision(
                sample_name=sname,
                envelope_id=env_id,
                material_name=material_name,
                verdict="INSUFFICIENT_REFERENCE_SPECTRA",
                hotelling_t2=0.0,
                t2_limit=0.0,
                q_residual=0.0,
                q_limit=0.0,
                max_glrt_z=0.0,
                glrt_limit=0.0,
                pearson_r=0.0,
                min_pearson_r=0.0,
                estimated_contaminant_pct=0.0,
                shift_drift_cm1=0.0,
                intensity_ratio=0.0,
                diagnostic_codes=["QC_INSUFFICIENT_REFERENCE_SPECTRA", "LOT_QC_NOT_VALIDATED"],
                notes=[sum_vi, LOT_QC_UNVERIFIED_WARNING_VI],
                lot_verdict_issued=False,
                n_reference_spectra=n_train,
                min_reference_spectra=min_ref,
                additional_spectra_needed=need_more,
                validation_status=LOT_QC_VALIDATION_STATUS,
                validation_warning_vi=LOT_QC_UNVERIFIED_WARNING_VI,
                validation_warning_en=LOT_QC_UNVERIFIED_WARNING_EN,
                summary_vi=sum_vi,
                summary_en=sum_en,
            )
            decisions.append({"file": file_ref, **dec.to_dict()})
        return {
            "envelope": None,
            "n_train": n_train,
            "min_reference_spectra": min_ref,
            "additional_spectra_needed": need_more,
            "has_sufficient_references": False,
            "validation_status": LOT_QC_VALIDATION_STATUS,
            "validation_warning_vi": LOT_QC_UNVERIFIED_WARNING_VI,
            "validation_warning_en": LOT_QC_UNVERIFIED_WARNING_EN,
            "use_irls_emsc": bool(use_irls_emsc),
            "decisions": decisions,
        }

    env = build_golden_lot_envelope(
        train_specs,
        envelope_id=env_id,
        material_name=material_name,
        min_reference_spectra=min_ref,
    )
    decisions = []
    for tf in (test_files or []):
        sp = load_opus_file(Path(tf))
        dec = env.evaluate(sp, sample_name=Path(tf).name, use_irls_emsc=use_irls_emsc)
        decisions.append({"file": str(tf), **dec.to_dict()})
    for sname, sp in (test_spectra or []):
        dec = env.evaluate(sp, sample_name=sname, use_irls_emsc=use_irls_emsc)
        decisions.append({"file": sname, **dec.to_dict()})
    return {
        "envelope": env.to_dict(),
        "n_train": n_train,
        "min_reference_spectra": min_ref,
        "additional_spectra_needed": need_more,
        "has_sufficient_references": need_more == 0,
        "validation_status": LOT_QC_VALIDATION_STATUS,
        "validation_warning_vi": LOT_QC_UNVERIFIED_WARNING_VI,
        "validation_warning_en": LOT_QC_UNVERIFIED_WARNING_EN,
        "use_irls_emsc": bool(use_irls_emsc),
        "decisions": decisions,
    }


@dataclass
class BlindMCRReport:
    """Library-free Multi-Spot Blind MCR-ALS component recovery report (Tournament T19 Champion)."""

    n_spots: int
    n_components: int
    iterations: int
    explained_variance_pct: float
    wavenumbers: list[float]
    component_spectra: list[list[float]]
    concentration_profiles: list[list[float]]
    top_component_peaks_cm1: list[list[float]]
    diagnostic_code: str = "MCR_BLIND_UNMIX_OK"

    def to_dict(self) -> dict[str, Any]:
        return {
            "n_spots": self.n_spots,
            "n_components": self.n_components,
            "iterations": self.iterations,
            "explained_variance_pct": round(self.explained_variance_pct, 2),
            "wavenumbers": list(self.wavenumbers),
            "component_spectra": list(self.component_spectra),
            "concentration_profiles": list(self.concentration_profiles),
            "top_component_peaks_cm1": list(self.top_component_peaks_cm1),
            "diagnostic_code": self.diagnostic_code,
        }


def unmix_multispot_blind_mcr_als(
    spectra: list[Spectrum],
    *,
    n_components: int = 2,
    max_iter: int = 80,
    tol: float = 1e-5,
) -> tuple[list[Spectrum], BlindMCRReport]:
    """Library-free Multi-Spot Blind MCR-ALS (SIMPLISMA-initialized non-negative ALS).

    Recovers pure component spectra S (>=0) and spatial concentration profiles C (>=0, sum-to-1)
    from >= 3 spatial/time-series FTIR spectra with varying component ratios without requiring
    any reference library (Tournament T19 Champion: 97.90% mean correlation, 0% negative overshoot).
    """
    from spectra_axiom._fast_dsp import nnls
    from spectra_axiom.opus_io import condition_spectrum

    k_comp = max(2, min(int(n_components), 4))
    if len(spectra) < k_comp:
        raise ValueError(f"Blind MCR-ALS requires at least {k_comp} spectra; got {len(spectra)}.")

    lo_wn = max(float(np.min(s.wavenumbers)) for s in spectra)
    hi_wn = min(float(np.max(s.wavenumbers)) for s in spectra)
    if hi_wn - lo_wn < 200.0:
        raise ValueError("Spectra do not share sufficient wavenumber overlap for blind MCR-ALS.")
    grid = np.arange(lo_wn, hi_wn + 0.1, LAB_GRID_STEP, dtype=np.float64)

    rows = []
    for sp in spectra:
        ws = sp.wavenumbers.astype(np.float64, copy=False)
        ys = np.maximum(sp.corrected.astype(np.float64, copy=False), 0.0)
        if ws[0] > ws[-1]:
            ws, ys = ws[::-1], ys[::-1]
        yi = np.interp(grid, ws, ys, left=0.0, right=0.0)
        ymax = max(float(np.max(yi)), 1e-9)
        rows.append(yi / ymax)
    D_pos = np.vstack(rows)  # (n_spots, n_wn)
    n_spots, n_wn = D_pos.shape

    # SIMPLISMA-style purest-variable initialization (maximally orthogonal spots)
    norms = np.linalg.norm(D_pos, axis=1, keepdims=True) + 1e-12
    Dn = D_pos / norms
    chosen = [int(np.argmax(np.std(Dn, axis=1)))]
    while len(chosen) < k_comp:
        # Pick spot with smallest maximum cosine similarity to already chosen spots
        max_sim = np.max(Dn @ Dn[chosen].T, axis=1)
        max_sim[chosen] = 2.0
        chosen.append(int(np.argmin(max_sim)))

    S = D_pos[chosen].copy()
    S /= (np.max(S, axis=1, keepdims=True) + 1e-12)
    C = np.zeros((n_spots, k_comp), dtype=np.float64)

    iters_done = 0
    for it in range(1, int(max_iter) + 1):
        iters_done = it
        for p in range(n_spots):
            C[p], _ = nnls(S.T, D_pos[p])
        csum = np.sum(C, axis=1, keepdims=True)
        C = C / np.maximum(csum, 1e-12)

        CtC_inv = np.linalg.pinv(C.T @ C + 1e-8 * np.eye(k_comp))
        S_new = np.maximum(CtC_inv @ (C.T @ D_pos), 0.0)
        S_new /= (np.max(S_new, axis=1, keepdims=True) + 1e-12)
        if float(np.max(np.abs(S_new - S))) < tol:
            S = S_new
            break
        S = S_new

    recon = C @ S
    denom_var = max(float(np.sum(D_pos * D_pos)), 1e-12)
    expl_var = max(0.0, min(100.0, (1.0 - float(np.sum((D_pos - recon) ** 2)) / denom_var) * 100.0))

    comp_specs: list[Spectrum] = []
    top_peaks: list[list[float]] = []
    for c_idx in range(k_comp):
        sc = S[c_idx]
        sp_c = condition_spectrum(
            grid,
            sc,
            modality=spectra[0].modality,
            metadata={"sample_name": f"MCR_Component_{c_idx + 1}", "mcr_component_index": c_idx + 1},
        )
        comp_specs.append(sp_c)
        # Extract top 5 local maxima per recovered component
        pk_idx = [j for j in range(2, n_wn - 2) if sc[j] > 0.20 and sc[j] >= sc[j - 1] and sc[j] >= sc[j + 1]]
        pk_idx.sort(key=lambda j: float(sc[j]), reverse=True)
        sel_pks: list[float] = []
        for j in pk_idx:
            w_j = float(grid[j])
            if all(abs(w_j - p0) >= 25.0 for p0 in sel_pks):
                sel_pks.append(round(w_j, 1))
            if len(sel_pks) >= 5:
                break
        top_peaks.append(sel_pks)

    step_plot = max(1, n_wn // 450)
    rep = BlindMCRReport(
        n_spots=n_spots,
        n_components=k_comp,
        iterations=iters_done,
        explained_variance_pct=expl_var,
        wavenumbers=[round(float(x), 1) for x in grid[::step_plot]],
        component_spectra=[[round(float(v), 4) for v in S[c, ::step_plot]] for c in range(k_comp)],
        concentration_profiles=[[round(float(v), 4) for v in C[p]] for p in range(n_spots)],
        top_component_peaks_cm1=top_peaks,
    )
    return comp_specs, rep


