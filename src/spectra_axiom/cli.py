"""Command-line & Green App entry point for Spectra-Axiom v0.10 (50-Archetype Organic/Inorganic Ontology, Unified Stage-5 Epistemic Authority, 3-Component Orthogonal Peeling, Auto-KK Shadow Recovery, Local Adaptation Packs & MCP/REST Agent Protocol)."""

from __future__ import annotations

import argparse
from dataclasses import asdict
import json
import os
from pathlib import Path
import sys

import numpy as np


def _configure_utf8_stdio() -> None:
    """Ensure Windows cp1252 consoles never crash with UnicodeEncodeError on Vietnamese/symbol output."""
    for stream in (sys.stdout, sys.stderr):
        if stream is not None and hasattr(stream, "reconfigure"):
            try:
                stream.reconfigure(encoding="utf-8", errors="replace")
            except Exception:
                pass

from typing import TYPE_CHECKING

from spectra_axiom.i18n import SUPPORTED_LANGUAGES, normalize_lang, t
def _analyze_maybe_pack(spec, lab_pack, **kwargs):
    if lab_pack is None:
        return analyze_spectrum_full(spec, **kwargs)
    from spectra_axiom.local_adaptation import analyze_with_lab_pack
    return analyze_with_lab_pack(spec, lab_pack, **kwargs)

from spectra_axiom.nomenclature import resolve_disposition, resolve_localized_label
from spectra_axiom.opus_io import (
    OPTICAL_MODALITIES,
    Spectrum,
    condition_spectrum,
    get_modality_label,
    load_opus_file,
)
from spectra_axiom.rules_l1 import Level1Report
from spectra_axiom.unmix import (
    HierarchicalDecision,
    analyze_spectrum_full,
    extract_unified_verdict,
    build_default_physics_basis,
    load_basis_json,
)

if TYPE_CHECKING:
    from spectra_axiom.frontier_physics import KKRecoveryReport, MCRUnmixReport
    from spectra_axiom.lab_tools import ComparisonReport, FolderMatchHit, SubtractionReport

MODALITY_CHOICES = ("auto", "diamond_atr", "ge_atr", "znse_atr", "micro_mct", "transmission")


def make_synthetic_spectrum(
    peaks: list[tuple[float, float, float]],
    *,
    wn_min: float = 400.0,
    wn_max: float = 4000.0,
    step: float = 2.0,
    noise_sigma: float = 0.002,
    baseline_slope: float = 0.04,
    seed: int = 42,
) -> tuple[np.ndarray, np.ndarray]:
    """Synthesize a realistic FTIR absorbance spectrum (Gaussian bands + curved baseline + noise)."""
    rng = np.random.default_rng(seed)
    wn = np.arange(wn_max, wn_min - 0.5 * step, -step)  # Bruker descending order
    y = np.zeros_like(wn)
    for center, height, fwhm in peaks:
        sigma = fwhm / 2.35482
        y += height * np.exp(-0.5 * ((wn - center) / sigma) ** 2)
    x_norm = (wn - wn_min) / max(wn_max - wn_min, 1.0)
    baseline = 0.03 + baseline_slope * (1.0 - x_norm) ** 2
    y += baseline + rng.normal(0.0, noise_sigma, size=wn.size)
    return wn, y


def _format_concise_report(
    title: str,
    report: Level1Report,
    decision: HierarchicalDecision,
    *,
    lang: str = "vi",
) -> str:
    """Default concise report (<= 12 lines) reading strictly from the single unified verdict."""
    from spectra_axiom.nomenclature import (
        assign_vibrational_band_vi,
        format_separating_band_vi,
        resolve_plain_material_name,
    )

    l = normalize_lang(lang)
    uv = extract_unified_verdict(decision)
    is_named = bool(uv.get("is_named"))
    conf_pct = int(round(float(uv.get("confidence", 0.0)) * 100.0))
    ev_bands = list(uv.get("evidence_bands") or [])[:3]
    rival = uv.get("closest_rival")
    sep = uv.get("separating_band")
    ep = getattr(decision, "expert_protocol", None)
    lib_st = (getattr(ep, "library_status", None) or {}) if ep is not None else {}

    if l != "vi":
        verdict_name = str(uv.get("display_name_en") or ("insufficient evidence" if not is_named else "-"))
        conf_band = "High" if (is_named and conf_pct >= 85) else ("Moderate" if (is_named and conf_pct >= 65) else ("Low" if is_named else "Insufficient evidence"))
        lines = [
            f"Sample         : {title} | {t('cli.modality', l)}: {get_modality_label(report.modality, l)}",
            f"Verdict        : {verdict_name}",
            f"Confidence     : {conf_pct}% ({conf_band})",
            "Evidence (3)   :",
        ]
        if ev_bands:
            for idx, b in enumerate(ev_bands[:3], 1):
                wn_v = float(b.get("wavenumber_cm1", 0.0))
                asgn = str(b.get("assignment") or f"band near {wn_v:.0f} cm^-1")
                lines.append(f"  {idx}. {wn_v:.0f} cm⁻¹ — {asgn}")
        else:
            lines.append("  (no prominent mid-IR bands above noise threshold)")
        if isinstance(rival, dict) and rival.get("name"):
            riv_en = str(rival.get("display_name_en") or resolve_plain_material_name(str(rival["name"]), lang="en"))
            lines.append(f"Closest rival  : {riv_en}")
        else:
            lines.append("Closest rival  : none within library scope")
        if isinstance(sep, dict) and sep.get("wavenumber_cm1") is not None:
            s_wn = float(sep["wavenumber_cm1"])
            s_asgn = str(sep.get("assignment") or "")
            lines.append(f"Separating band: {s_wn:.0f} cm⁻¹ ({s_asgn})")
        else:
            lines.append("Separating band: none resolved")
        next_en = str(uv.get("next_step_en") or "Re-measure with clean ATR contact or verify against an in-house standard.")
        lines.append(f"Next step      : {next_en}")
        if lib_st.get("missing"):
            lines.append("Notice         : Reference library missing; running in physics-only mode.")
        return "\n".join(lines[:12])

    # Default plain Vietnamese output (<= 12 lines, zero internal identifiers)
    verdict_vi = str(uv.get("display_name_vi") or "chưa đủ căn cứ")
    if not is_named:
        verdict_vi = "chưa đủ căn cứ"
    conf_band_vi = str(uv.get("confidence_band_vi") or ("Chưa đủ căn cứ" if not is_named else "Trung bình"))
    lines = [
        f"Mẫu           : {title} | {t('cli.modality', l)}: {get_modality_label(report.modality, l)}",
        f"Kết luận      : {verdict_vi}",
        f"Độ tin cậy    : {conf_pct}% ({conf_band_vi})",
        "Bằng chứng    :",
    ]
    if ev_bands:
        for idx, b in enumerate(ev_bands[:3], 1):
            wn_v = float(b.get("wavenumber_cm1", 0.0))
            asgn_vi = str(b.get("assignment_vi") or assign_vibrational_band_vi(wn_v, str(b.get("assignment") or "")))
            lines.append(f"  {idx}. {wn_v:.0f} cm⁻¹ — {asgn_vi}")
    else:
        lines.append("  Chưa ghi nhận đủ 3 dải hấp thụ rõ trên nền nhiễu.")

    if isinstance(rival, dict) and rival.get("name"):
        riv_vi = str(rival.get("display_name_vi") or resolve_plain_material_name(str(rival["name"]), lang="vi"))
        lines.append(f"Dễ nhầm nhất  : {riv_vi}")
    else:
        riv_vi = "chất đối chứng"
        lines.append("Dễ nhầm nhất  : Chưa có chất đối chứng gần trong thư viện")

    if isinstance(sep, dict) and sep.get("wavenumber_cm1") is not None:
        sep_vi = str(sep.get("description_vi") or format_separating_band_vi(sep, verdict_vi if is_named else "mẫu đo", riv_vi))
        lines.append(f"Dải phân tách : {sep_vi}")
    else:
        lines.append("Dải phân tách : Chưa xác định dải phân tách rõ")

    next_vi = str(
        uv.get("next_step_vi")
        or "Lau sạch bề mặt/tinh thể ATR, đo lại dải 400-4000 cm⁻¹ và đối chiếu mẫu chuẩn nội bộ."
    )
    lines.append(f"Bước tiếp theo: {next_vi}")
    if lib_st.get("missing"):
        lines.append("Lưu ý thư viện: Chưa có tệp thư viện chuẩn; đang chạy chế độ vật lý ngoại tuyến.")
    return "\n".join(lines[:12])


def _format_detailed_report(title: str, report: Level1Report, decision: HierarchicalDecision, *, lang: str = "vi") -> str:
    l = normalize_lang(lang)
    ax = decision.axioms
    fr = decision.forensics
    mi = decision.microstructure
    mod_lbl = get_modality_label(report.modality, l)
    disp_str = resolve_disposition(decision.residual.disposition, l) if l != "vi" else decision.residual.disposition
    lines = [
        f"--- Chi tiết kỹ thuật (--details): {title} ---",
        f"{t('cli.modality', l)}: {report.modality} ({mod_lbl}) | {t('cli.range', l)}: {report.wavenumber_range_cm1[0]}-{report.wavenumber_range_cm1[1]} cm^-1 | sigma_noise: {report.sigma_noise:.5f}",
        f"{t('cli.decision', l)}: [{decision.decision_level}] conf={decision.confidence:.2f} | R^2={decision.residual.explained_r2:.3f} | Nonconformity s={decision.nonconformity_score:.3f} | {t('cli.residual', l)}: {disp_str}",
    ]
    if decision.level3_material:
        lines.append(f"  Level 3 Material: {decision.level3_material}")
    if decision.level3_material_vi:
        plain_mat = (
            decision.level3_material_vi
            if l == "vi"
            else resolve_localized_label(decision.level3_material or decision.level3_material_vi, lang=l)["name"]
        )
        lines.append(f"  {t('cli.plain_label', l)}: {plain_mat}")
    if decision.level2_families:
        lines.append(f"  {t('cli.families', l)}: {' + '.join(decision.level2_families)}")
    if decision.components:
        comp_strs = []
        for c in decision.components:
            c_plain = c.plain_label_vi if l == "vi" else resolve_localized_label(c.material_label, slot_id=c.slot_id, lang=l)["name"]
            comp_strs.append(
                f"{c.material_label} [{c_plain}] {c.weight_fraction*100:.0f}% (d={c.shift_cm1:+.0f} cm^-1"
                + (f"; {c.peak_pursuit_reason}" if "residual" in c.peak_pursuit_reason else "")
                + ")"
            )
        lines.append(f"  {t('cli.components', l)}: {', '.join(comp_strs)}")
    if decision.abstention_reason:
        lines.append(f"  {t('cli.abstention', l)}: {decision.abstention_reason}")
    if decision.far_ir_cutoff_warning:
        lines.append(f"  {t('cli.far_ir_warn', l)}")
    if decision.bom_status != "NOT_PROVIDED":
        lines.append(f"  Post-Hoc BOM: [{decision.bom_status}] {decision.bom_notes}")

    if fr is not None:
        his_txt = ", ".join(fr.his_operations) if fr.his_operations else "None"
        lines.append(
            f"  Stage 1.5 Measurement Forensics: [{fr.quality_grade}] RawSNR={fr.raw_snr:.1f} | MaxA={fr.max_raw_absorbance:.2f} | MinA={fr.min_raw_absorbance:.3f} | "
            f"Denoised={fr.denoised_applied} | WV={fr.water_vapor_interference}({fr.water_vapor_suppressed}) | Disp={fr.dispersive_distortion} | "
            f"Ghosts={fr.negative_ghost_peaks_cm1} | RES={fr.resolution_cm1 or '-'} cm^-1 | CO2-flat={fr.straight_line_co2_edited} | FarIR={fr.far_ir_available} | HIS=[{his_txt}]"
        )
        if fr.recommended_crystal:
            lines.append(f"    -> Crystal/Lab Guidance: {fr.recommended_crystal}")
        for w in fr.warnings:
            lines.append(f"    ! {w}")

    lines.append(f"  Stage 2.5 First-Principles {t('cli.axioms_lbl', l)}:")
    lines.append(f"    Physical Basis:    {ax.de_novo_explanation}")
    lines.append(
        f"    Invariants:        C=O={ax.carbonyl_class} ({ax.carbonyl_peak_cm1 or '-'} cm^-1) | "
        f"CH2/CH3={ax.ch2_ch3_ratio if ax.ch2_ch3_ratio is not None else '-'} | "
        f"720-rock={ax.methylene_rock_720:.2f} | Arom={ax.aromaticity_index:.2f} | Hydr={ax.hydration_state}"
    )
    from spectra_axiom.quant_assay import format_unvalidated_gauge_warning, is_gauge_validated

    if ax.methacrylate_cure_state != "NOT_APPLICABLE":
        if is_gauge_validated("uv_acrylate_conversion"):
            lines.append(
                f"    SGA Cure State:    {ax.methacrylate_cure_state} (est. conversion {ax.estimated_cure_conversion_pct}%)"
            )
        else:
            cure_warn = getattr(ax, "cure_warning", "") or format_unvalidated_gauge_warning(
                "uv_acrylate_conversion",
                f"tỷ lệ quy đổi C=C acrylate/methacrylate tham khảo = {ax.estimated_cure_conversion_pct}%",
            )
            lines.append(f"    SGA Cure State:    [NOT_VALIDATED] {cure_warn}")
    alerts = []
    if ax.surface_wax_bloom:
        alerts.append("SURFACE_PARAFFIN_WAX_BLOOM")
    if ax.oxidation_alert:
        if is_gauge_validated("carbonyl_oxidation_index"):
            alerts.append("HYDROCARBON_OXIDATION_ALERT")
        else:
            alerts.append("HYDROCARBON_OXIDATION_INDICATOR [NOT_VALIDATED]")
    if ax.free_isocyanate_alert:
        if is_gauge_validated("pu_residual_nco"):
            alerts.append("FREE_ISOCYANATE_NCO")
        else:
            alerts.append("FREE_ISOCYANATE_NCO_INDICATOR [NOT_VALIDATED]")
    if alerts:
        lines.append(f"    Process Alerts:    {', '.join(alerts)}")
    if ax.oxidation_alert and not is_gauge_validated("carbonyl_oxidation_index"):
        ox_warn = getattr(ax, "oxidation_warning", "") or format_unvalidated_gauge_warning(
            "carbonyl_oxidation_index",
            "dải C=O và O-H rộng trên nền hydrocarbon",
        )
        lines.append(f"      ! {ox_warn}")
    if ax.free_isocyanate_alert and not is_gauge_validated("pu_residual_nco"):
        nco_warn = getattr(ax, "free_isocyanate_warning", "") or format_unvalidated_gauge_warning(
            "pu_residual_nco",
            "tín hiệu dải -N=C=O quanh 2270 cm^-1",
        )
        lines.append(f"      ! {nco_warn}")
    if decision.gated_out_slots:
        lines.append(f"    Physics Gates:     Blocked slots [{', '.join(decision.gated_out_slots)}]")

    if mi is not None:
        extra = mi.far_ir_signatures + mi.mineral_oh_signatures + mi.notes
        if extra or mi.second_deriv_shoulders_cm1:
            lines.append("  Full-Spectrum Microstructure & 2nd-Deriv (500-3800 cm^-1):")
            for item in extra:
                lines.append(f"    * {item}")
            if mi.second_deriv_shoulders_cm1:
                lines.append(f"    * 2nd-Deriv Shoulders (cm^-1): {', '.join(f'{v:.0f}' for v in mi.second_deriv_shoulders_cm1)}")

    ep = getattr(decision, "expert_protocol", None)
    if ep is not None:
        lines.append("  Stage 5 Expert Epistemic Protocol:")
        lines.append(
            f"    Verdict Tier:      [{ep.verdict_tier}] P(calibrated)={ep.calibrated_reliability*100:.1f}% ({ep.reliability_band}) | Fragility={ep.fragility_score:.2f}"
            + (" | SELF-ERROR INTERCEPTED!" if ep.self_error_detected else "")
            + (" | MCT-650 PVC CUTOFF ALERT!" if getattr(ep, "plasticized_pvc_cutoff_alert", False) else "")
            + (f" | AUTO-KK SHADOW (phi={ep.kk_phase_deg:+.1f} deg, neg_red={ep.kk_neg_reduction_pct:.1f}%)" if getattr(ep, "kk_shadow_recovered", False) else "")
        )
        lines.append(f"    Expert Conclusion: {ep.verdict_label_vi}")
        lib_st = getattr(ep, "library_status", None) or {}
        if lib_st.get("missing"):
            lines.append(f"    [LIBRARY MISSING]  {lib_st.get('message', 'Reference library is missing.')}")
        if getattr(ep, "evidence_bands", None):
            ev_s = ", ".join(f"{b['wavenumber_cm1']:.0f} cm^-1 ({b['assignment']})" for b in ep.evidence_bands[:3])
            lines.append(f"    Evidence Bands:    {ev_s}")
        if getattr(ep, "closest_rival", None):
            rv = ep.closest_rival
            lines.append(f"    Closest Rival:     {rv.get('name')} (score={rv.get('score')}, margin={rv.get('margin')})")
        if getattr(ep, "separating_band", None):
            sb = ep.separating_band
            lines.append(f"    Separating Band:   {sb.get('description')}")
        if getattr(ep, "mixture_components", None) and len(ep.mixture_components) >= 2:
            lines.append(f"    Mixture Engine:    {' + '.join(ep.mixture_components)}")
        ch = getattr(ep, "composite_hypothesis", None)
        if ch is not None:
            if getattr(ch, "components", None):
                comp_label = " + ".join(str(c.get("name_vi") or c.get("species_id")) for c in ch.components)
            else:
                comp_label = f"{ch.primary_name_vi} + {ch.secondary_name_vi}"
                if getattr(ch, "tertiary_name_vi", None):
                    comp_label += f" + {ch.tertiary_name_vi}"
            lines.append(
                f"    Composite Blend ({getattr(ch, 'n_components', 2)}-comp): {comp_label} "
                f"(joint peak coverage={ch.joint_peak_coverage*100:.0f}%, peeled peaks={len(ch.resolved_peaks_cm1)})"
            )
        if ep.abstention_explanation_vi:
            lines.append(f"    Scope / Abstain:   {ep.abstention_explanation_vi}")
        lines.append("    4-Way Self-Falsification:")
        for chk in ep.falsification_checks:
            lines.append(f"      - [{chk.status:4s}] {chk.check_id}: {chk.detail_vi}")
        if ep.eliminated_competitors:
            elim_txt = "; ".join(f"{e['name_vi']} ({e['reasons_vi'][0]})" for e in ep.eliminated_competitors[:3])
            lines.append(f"    Eliminated (Falsified): {elim_txt}")
        if ep.blind_spots:
            bs_txt = "; ".join(f"{b['band_cm1']} cm^-1 ({b['assignment_vi']})" for b in ep.blind_spots[:3])
            lines.append(f"    Optical Blind Spots:    {bs_txt}")
        if ep.next_experiments:
            lines.append(f"    Next Lab Experiment:    {ep.next_experiments[0].action_vi}")

    active = [f for f in report.findings if f.status != "ABSENT"]
    lines.append("  Level 1 Functional Groups:")
    if not active:
        lines.append("    (none above threshold)")
    for f in active:
        peaks_str = ", ".join(f"{p:.1f}" for p in f.supporting_peaks_cm1) or "-"
        trunc_tag = " [TRUNCATED]" if f.truncated_verification else ""
        lines.append(
            f"    - [{f.status}{trunc_tag}] {f.label} | conf={f.confidence:.2f} | peaks(cm^-1): {peaks_str}"
        )
        if f.unobservable_bands:
            lines.append(f"        unobservable: {', '.join(f.unobservable_bands)}")
    return "\n".join(lines)


def _format_report(
    title: str,
    report: Level1Report,
    decision: HierarchicalDecision,
    *,
    lang: str = "vi",
    details: bool = False,
) -> str:
    concise = _format_concise_report(title, report, decision, lang=lang)
    if not details:
        return concise
    return concise + "\n\n" + _format_detailed_report(title, report, decision, lang=lang)


def _format_subtraction(sub: SubtractionReport) -> str:
    lines = [
        f"=== Manual 1-vs-1 Spectral Subtraction: {sub.sample_name} - alpha * {sub.reference_name} ===",
        f"Scope: [MANUAL TWO-SPECTRUM INSPECTION ONLY — NOT A LOT QC VERDICT] {sub.scope_notice_en}",
        f"Optimal alpha={sub.optimal_alpha:.3f} | Shift delta={sub.optimal_shift_cm1:+.1f} cm^-1 | Removed variance={sub.removed_variance_pct:.1f}% | Residual SNR={sub.residual_snr:.1f} | Over-sub={sub.over_subtraction_warning} ({sub.over_subtraction_ratio:.3f}) | Harrick={sub.cross_crystal_harrick_applied}",
        f"Summary: {sub.summary_vi}",
    ]
    if sub.top_residual_peaks_cm1:
        lines.append("  Top Residual Contaminant Peaks:")
        for p in sub.top_residual_peaks_cm1:
            lines.append(f"    - {p['wavenumber_cm1']:.1f} cm^-1 (A={p['absorbance']:.4f}): {p['hint_vi']}")
    return "\n".join(lines)


def _format_golden_lot_cli(
    gl: dict[str, Any],
    *,
    ref_dir: str,
    use_irls: bool = False,
    lang: str = "vi",
) -> str:
    mode_lbl = "IRLS-EMSC" if use_irls else "OLS-EMSC"
    n_train = int(gl.get("n_train", 0))
    min_ref = int(gl.get("min_reference_spectra", 15))
    need_more = int(gl.get("additional_spectra_needed", max(0, min_ref - n_train)))
    warn_txt = (
        str(gl.get("validation_warning_vi") or "")
        if lang == "vi"
        else str(gl.get("validation_warning_en") or gl.get("validation_warning_vi") or "")
    )
    lines = [
        f"[North Star III Golden-Lot QC | {mode_lbl} | NOT_VALIDATED · Chưa kiểm chứng] ref={ref_dir} (n_train={n_train}/{min_ref})",
        f"  [NOT_VALIDATED · Chưa kiểm chứng] {warn_txt}",
    ]
    for dec in (gl.get("decisions") or []):
        sname = dec.get("sample_name") or dec.get("file") or "sample"
        verdict = str(dec.get("verdict", "INSUFFICIENT_REFERENCE_SPECTRA"))
        summary = dec.get("summary_vi") if lang == "vi" else (dec.get("summary_en") or dec.get("summary_vi") or "")
        if verdict == "INSUFFICIENT_REFERENCE_SPECTRA" or not dec.get("lot_verdict_issued", True):
            dec_need = int(dec.get("additional_spectra_needed", need_more))
            lines.append(
                f"  Sample: {sname} | Verdict: INSUFFICIENT_REFERENCE_SPECTRA "
                f"(Chưa đủ phổ chuẩn — KHÔNG kết luận ĐẠT/KHÔNG ĐẠT; cần đo thêm {dec_need} phổ chuẩn, hiện có {n_train}/{min_ref})"
            )
            if summary:
                lines.append(f"  Summary: {summary}")
        else:
            lines.append(
                f"  Sample: {sname} | Verdict: {verdict} [NOT_VALIDATED · Chưa kiểm chứng] | "
                f"T2={float(dec.get('hotelling_t2', 0.0)):.2f}/{float(dec.get('t2_limit', 0.0)):.2f} | "
                f"Q={float(dec.get('q_residual', 0.0)):.4f}/{float(dec.get('q_limit', 0.0)):.4f} | "
                f"MaxGLRT-Z={float(dec.get('max_glrt_z', 0.0)):.2f}"
            )
            if summary:
                lines.append(f"  Summary: {summary}")
    return "\n".join(lines)


def _format_comparison(comp: ComparisonReport) -> str:
    disp = comp.display_label_vi or comp.display_label_en or comp.verdict_vi
    lines = [
        f"=== Manual 1-vs-1 Spectral Comparison: {comp.label_a} ({comp.modality_a}) vs {comp.label_b} ({comp.modality_b}) ===",
        f"Scope: [MANUAL TWO-SPECTRUM COMPARISON ONLY — NOT A LOT QC VERDICT] {comp.scope_notice_en}",
        f"Comparison: {disp}",
        f"Summary: {comp.summary_vi or comp.verdict_vi}",
        f"Scores: Hybrid={comp.hybrid_score:.4f} | Cosine={comp.global_cosine:.4f} | 1st-Deriv={comp.first_deriv_corr:.4f} | Fingerprint={comp.fingerprint_cosine:.4f} | Shift={comp.optimal_shift_cm1:+.1f} cm^-1 | Harrick={comp.cross_crystal_harrick_applied}",
    ]
    if comp.process_drift_notes:
        lines.append("  Process & Microstructure Drift Audit:")
        for note in comp.process_drift_notes:
            lines.append(f"    ! {note}")
    if comp.excess_in_a:
        lines.append("  Excess Peaks in A (+A):")
        for p in comp.excess_in_a:
            lines.append(f"    + {p['wavenumber_cm1']:.1f} cm^-1 (dA={p['delta_norm']:+.3f}): {p['hint_vi']}")
    if comp.excess_in_b:
        lines.append("  Excess Peaks in B (+B):")
        for p in comp.excess_in_b:
            lines.append(f"    - {p['wavenumber_cm1']:.1f} cm^-1 (dA={p['delta_norm']:+.3f}): {p['hint_vi']}")
    return "\n".join(lines)


def _format_folder_hits(query_name: str, folder: str, hits: list[FolderMatchHit]) -> str:
    lines = [f"=== Offline Company Folder Search: {query_name} in {folder} (Top {len(hits)}) ==="]
    if not hits:
        lines.append("  (No readable .0/.1/.2/.jdx spectra found in folder)")
        return "\n".join(lines)
    for h in hits:
        lines.append(
            f"  #{h.rank} [{h.hybrid_score*100:5.1f}%] {h.filename} | {h.plain_label_vi} "
            f"(cos={h.global_cosine:.3f}, d1={h.first_deriv_corr:.3f}, fp={h.fingerprint_cosine:.3f}, shift={h.optimal_shift_cm1:+.0f}, {h.modality})"
        )
    return "\n".join(lines)


def _format_kk_recovery(kk: KKRecoveryReport) -> str:
    lines = [
        f"=== Kramers-Kronig Dispersion Phase Recovery: {kk.sample_name} ===",
        f"Applied={kk.applied} | Optimal phi={kk.optimal_phase_deg:+.2f} deg | Neg-flank reduction={kk.negative_dip_reduction_pct:.1f}% "
        f"({kk.before_neg_energy_ratio:.4f} -> {kk.after_neg_energy_ratio:.4f}) | Peak shift restored={kk.peak_shift_restored_cm1:+.1f} cm^-1",
        f"Summary: {kk.summary_vi}",
    ]
    return "\n".join(lines)


def _format_mcr_als(mcr: MCRUnmixReport) -> str:
    lines = [
        f"=== Blind Multi-Point MCR-ALS Unmixing ({mcr.n_spots} spots -> {mcr.n_components} pure components) ===",
        f"Explained R^2={mcr.explained_r2:.4f} | Lack-of-Fit={mcr.lack_of_fit_pct:.2f}% | Ambiguity Risk={mcr.rotational_ambiguity_risk} | SVD ratios={mcr.singular_value_ratios}",
        f"Summary: {mcr.summary_vi}",
    ]
    for c in mcr.components:
        pks = ", ".join(f"{v:.0f}" for v in c.top_peaks_cm1) or "-"
        fracs = ", ".join(f"{lbl}:{pct:.0f}%" for lbl, pct in zip(mcr.spot_labels, c.spot_fractions_pct))
        lines.append(f"  C{c.component_index}: {c.label_vi} [{c.decision_level}, R^2={c.explained_r2:.3f}] | peaks: {pks}")
        lines.append(f"      Spot fractions: {fracs}")
    return "\n".join(lines)


def _write_8d_if_requested(
    args: argparse.Namespace,
    *,
    mode: str,
    payload: dict,
    source_path: Path | None = None,
) -> None:
    if not args.report_8d:
        return
    from spectra_axiom.report_8d import Report8DMetadata, compute_sha256, generate_8d_report_html
    lang = normalize_lang(getattr(args, "lang", "vi"))
    sha = ""
    fname = ""
    if source_path is not None and source_path.exists():
        fname = source_path.name
        sha = compute_sha256(source_path.read_bytes())
    meta = Report8DMetadata(
        case_id=args.case_id or "8D-FTIR-AUTO",
        part_name=args.part_no or fname,
        lot_number=args.lot_no or "",
        customer=args.customer or "",
        analyst=args.analyst or "QC Failure-Analysis Lab",
        source_filename=fname,
        source_sha256=sha,
        notes=args.notes or "",
        lang=lang,
    )
    html_text = generate_8d_report_html(mode=mode, payload=payload, meta=meta, lang=lang)
    out_path = Path(args.report_8d)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(html_text, encoding="utf-8")
    if not args.json:
        print(f"\n[8D Report] Saved offline A4 forensic HTML report to: {out_path}")


def _single_8d_payload(spec: Spectrum, fname: str, report: Level1Report, decision: HierarchicalDecision, basis) -> dict:
    from spectra_axiom.gui_app import _build_plot_payload

    eff_basis = basis if basis is not None else build_default_physics_basis()
    return {
        "filename": fname,
        "level1": asdict(report),
        "decision": asdict(decision),
        "plot": _build_plot_payload(spec, decision.components, eff_basis),
    }


def run_demo(as_json: bool = False, lang: str = "vi", details: bool = False) -> None:
    """Run three loudspeaker-QC synthetic scenarios illustrating Stage 1 -> Stage 2.5 Axioms -> Stage 4 + Ge ATR."""
    scenarios = [
        (
            "Demo 1: Cured Bisphenol-A Epoxy Adhesive (Diamond ATR)",
            dict(
                peaks=[
                    (3380.0, 0.14, 220.0),
                    (2925.0, 0.16, 45.0),
                    (1608.0, 0.12, 20.0),
                    (1509.0, 0.24, 18.0),
                    (1455.0, 0.09, 25.0),
                    (1245.0, 0.22, 32.0),
                    (1035.0, 0.15, 24.0),
                ],
                wn_min=400.0,
                modality="diamond_atr",
                seed=101,
            ),
        ),
        (
            "Demo 2: ABS / Nitrile Rubber on Germanium ATR (Ge unlocks 2237 cm^-1 C#N blind zone)",
            dict(
                peaks=[
                    (3026.0, 0.12, 24.0),
                    (2922.0, 0.34, 34.0),
                    (2237.0, 0.18, 12.0),
                    (1602.0, 0.14, 18.0),
                    (1494.0, 0.30, 16.0),
                    (1452.0, 0.28, 22.0),
                    (966.0, 0.26, 18.0),
                    (758.0, 0.32, 18.0),
                    (700.0, 0.65, 16.0),
                ],
                wn_min=600.0,
                modality="ge_atr",
                seed=202,
            ),
        ),
        (
            "Demo 3: Uncured SGA Methacrylate Monomer (1638/1298/814 cm^-1 Cure Triad) + CO2 Mask",
            dict(
                peaks=[
                    (2954.0, 0.32, 34.0),
                    (2924.0, 0.28, 26.0),
                    (2350.0, 0.40, 26.0),
                    (1720.0, 0.95, 24.0),
                    (1638.0, 0.24, 15.0),
                    (1450.0, 0.24, 22.0),
                    (1298.0, 0.52, 18.0),
                    (1160.0, 0.80, 38.0),
                    (814.0, 0.14, 12.0),
                ],
                wn_min=650.0,
                modality="micro_mct",
                seed=303,
            ),
        ),
    ]

    payload = []
    for title, cfg in scenarios:
        wn, y = make_synthetic_spectrum(cfg["peaks"], wn_min=cfg["wn_min"], seed=cfg["seed"])
        spec = condition_spectrum(wn, y, modality=cfg["modality"])
        report, decision = analyze_spectrum_full(spec)
        if as_json:
            payload.append({"scenario": title, "level1": asdict(report), "decision": asdict(decision)})
        else:
            print(_format_report(title, report, decision, lang=lang, details=details))
            print()

    if as_json:
        print(json.dumps(payload, indent=2, ensure_ascii=False))


def main(argv: list[str] | None = None) -> int:
    _configure_utf8_stdio()
    parser = argparse.ArgumentParser(
        prog="spectra-axiom",
        description="Spectra-Axiom v4.2.0 Unified Industrial FTIR Workbench & Epistemic Physics Lab (69-Archetype / 43-Family Ontology, C11 ABI 10400 Dual-Space Conformal strict_99, Piecewise 4-Zone KK/KM Fresnel Recovery, Dual-Pass Stratified Wilson-GF De Novo, OPUS sm/rf & NC Filter Strip, Field Optics, Golden-Lot IRLS, 6 Process Gauges, 60s Trainer, Blind MCR-ALS, 15 MCP Tools & /api/v1).",
    )
    parser.add_argument("opus_file", nargs="?", help="Path to Bruker OPUS (.0), JCAMP-DX, Thermo .spa/.spg, GRAMS .spc, PerkinElmer .sp, or CSV/TSV/DPT file.")
    parser.add_argument(
        "--modality",
        default="auto",
        choices=MODALITY_CHOICES,
        help="Measurement crystal/modality (auto, diamond_atr, ge_atr, znse_atr, micro_mct, transmission).",
    )
    parser.add_argument(
        "--precision-profile",
        default="strict_99",
        choices=("strict_99", "consensus"),
        help="v3.0/v4.0 Dual-Space Mondrian Conformal operating profile (default: strict_99).",
    )
    parser.add_argument("--no-strip-nc-filter", action="store_true", help="Disable automatic Nitrocellulose (NC) membrane filter stripping.")
    parser.add_argument("--ref-modality", default="auto", choices=MODALITY_CHOICES, help="Modality for --subtract or --compare reference file.")
    parser.add_argument("--micro-mode", action="store_true", help="Enable micro-particle mode (adaptive Mie baseline + water-vapor suppression).")
    parser.add_argument("--no-denoise", action="store_true", help="Disable SNR-adaptive Savitzky-Golay denoising.")
    parser.add_argument("--no-wv-suppress", action="store_true", help="Disable automatic atmospheric water-vapor comb suppression.")
    parser.add_argument("--subtract", metavar="REF_FILE", help="Subtract known glue/matrix spectrum B from sample A and analyze residual R.")
    parser.add_argument("--alpha", type=float, default=None, help="Manual subtraction factor alpha for --subtract (omit for auto).")
    parser.add_argument("--compare", metavar="REF_FILE", help="Manual two-spectrum (1-vs-1) A-vs-B / Ge-vs-Di inspection against REF_FILE (NOT a lot pass/fail verdict).")
    parser.add_argument("--search-dir", metavar="FOLDER", help="100%% offline local company folder search across multi-vendor FTIR files.")
    parser.add_argument("--audit-dir", metavar="FOLDER", help="Stage 5.3 automated corpus label-hygiene, OOD, composite, duplicate & MCT-650 cutoff audit across a directory tree.")
    parser.add_argument("--audit-json", metavar="OUT_JSON", help="Optional JSON output path for --audit-dir.")
    parser.add_argument("--batch-dir", metavar="FOLDER", help="Stage 6 headless folder batch analysis emitting fixed spectra-axiom.v1 JSON envelopes.")
    parser.add_argument("--output-json", metavar="OUT_JSON", help="Output JSON path for --batch-dir or single-file --agent-json.")
    parser.add_argument("--report-8d-dir", metavar="OUT_DIR", help="Optional directory to emit standalone A4 8D HTML reports during --batch-dir.")
    parser.add_argument("--lab-pack", metavar="PACK_JSON", help="Stage 5.4 LocalLabPack JSON path (custom lab archetypes, Dual-Space prototypes & offline calibration weights).")
    parser.add_argument("--train-60s", nargs="+", metavar="SPEC_FILE", help="v4.0 60s Dual-Space Plant Trainer: build a LocalLabPack custom material prototype from 3+ spectra.")
    parser.add_argument("--pack-out", metavar="PACK_JSON", help="Output LocalLabPack JSON path for --train-60s.")
    parser.add_argument("--material-name", default="Custom_Plant_Material", help="Material name for --train-60s.")
    parser.add_argument("--agent-json", action="store_true", help="Output fixed versioned spectra-axiom.v1 JSON envelope for single-file analysis.")
    parser.add_argument("--serve-api", action="store_true", help="Stage 6 headless local HTTP REST server (/api/v1/*) without opening a browser window.")
    parser.add_argument("--port", type=int, default=None, help="TCP port for --serve-api (default: 8765) or --gui (default: auto).")
    parser.add_argument("--mcp-stdio", action="store_true", help="Stage 6 zero-dependency MCP JSON-RPC 2.0 stdio server (15 tools) for external AI agents.")
    parser.add_argument("--top-k", type=int, default=8, help="Number of top hits for --search-dir (default: 8).")
    parser.add_argument("--kk-recover", action="store_true", help="Run inverse Kramers-Kronig dispersion phase recovery before identification.")
    parser.add_argument("--phase-deg", type=float, default=None, help="Manual KK phase angle in degrees (-85..+85) for --kk-recover.")
    parser.add_argument("--mcr-als", nargs="+", metavar="SPOT_FILE", help="Blind multi-point MCR-ALS unmixing across 2+ spatial spot files (no reference B needed).")
    parser.add_argument("--blind-mcr-v4", action="store_true", help="Use v4.0 T19 Champion SIMPLISMA+NNLS Blind MCR-ALS solver with --mcr-als.")
    parser.add_argument("--n-components", type=int, default=None, help="Target component count K (2-4) for --mcr-als (omit for SVD auto-rank).")
    parser.add_argument("--report-8d", metavar="OUT_HTML", help="Export 100%% offline printable A4 8D Forensic QC Report HTML.")
    parser.add_argument("--case-id", default="8D-FTIR-AUTO", help="8D case ID for --report-8d.")
    parser.add_argument("--part-no", default="", help="Part name/number for --report-8d.")
    parser.add_argument("--lot-no", default="", help="Production lot number for --report-8d.")
    parser.add_argument("--customer", default="", help="Customer / line name for --report-8d.")
    parser.add_argument("--analyst", default="QC Failure-Analysis Lab", help="Analyst name for --report-8d.")
    parser.add_argument("--notes", default="", help="Field QC notes for --report-8d.")
    parser.add_argument("--basis", help="Optional local qc_basis.json path.")
    parser.add_argument("--bom", help="Optional comma-separated post-hoc BOM slot IDs (e.g. polyolefin,silicate_mineral).")
    parser.add_argument("--harrick-tilt", action="store_true", help="Enable 1-parameter Harrick ATR layered-film tilt.")
    parser.add_argument("--no-shift", action="store_true", help="Disable +-6 cm^-1 shift-elastic component alignment.")
    parser.add_argument("--no-perturbation-audit", action="store_true", help="Skip Stage 5 F3 perturbation/ablation fragility check for faster batch runs.")
    parser.add_argument("--optical-invert", action="store_true", help="v1.0.0 Exact Bertie-Eysel Maxwell-Fresnel optical constant inversion (n, k, LO/TO).")
    parser.add_argument("--field-optics", action="store_true", help="v4.0 North Star II Field-Ready Optical Physics (Silent-Window FP de-fringer, ATR-Locked RMieS-EMSC, DRIFTS K-M).")
    parser.add_argument("--process-gauges", action="store_true", help="v4.0 North Star IV 6 Industrial Process Gauges (Epoxy/PU/Silicone/UV-Acrylate cure, Carbonyl Index, PET Crystallinity).")
    parser.add_argument("--provenance", action="store_true", help="v4.0 North Star VII Split Section A (Verified FTIR) / Section B (Advisory Plant Provenance & Checklist).")
    parser.add_argument("--golden-lot-dir", metavar="REF_DIR", help="v4.0 North Star III Golden-Lot incoming QC envelope (NOT_VALIDATED / Chưa kiểm chứng; requires >=15 reference spectra in REF_DIR before issuing PASS/FAIL).")
    parser.add_argument("--golden-lot-irls", action="store_true", help="Use opt-in Huber-IRLS EMSC for multi-supplier cross-lab Golden-Lot screening.")
    parser.add_argument("--crystal", default="diamond", help="ATR crystal for --optical-invert (diamond, ge, znse, si).")
    parser.add_argument("--n-inf", type=float, default=1.50, help="High-frequency refractive index n_inf for --optical-invert (default: 1.50).")
    parser.add_argument("--denovo", action="store_true", help="v4.0 Wilson-GF Voigt deconvolution & Expanded Heteroatom De Novo structure inference.")
    parser.add_argument("--microtome-demo", action="store_true", help="v1.0.0 Run 2x2 Abeles 3D Virtual Microtome depth tomography demonstration.")
    parser.add_argument("--fpa-demo", action="store_true", help="v1.0.0 Run 64x64 (4,096-pixel) OpenMP FPA hyperspectral chemical imaging benchmark.")
    parser.add_argument("--demo", action="store_true", help="Run built-in synthetic QC scenarios.")
    parser.add_argument("--gui", action="store_true", help="Launch offline Green App desktop window.")
    parser.add_argument(
        "--lang",
        choices=SUPPORTED_LANGUAGES,
        default=normalize_lang(os.environ.get("SPECTRA_AXIOM_LANG"), "vi"),
        help="Display/report language (vi, en, ja, zh).",
    )
    parser.add_argument("--library-status", action="store_true", help="Print active reference library status (works offline even if library is missing).")
    parser.add_argument("--list-optional-libraries", action="store_true", help="List optional non-bundled external libraries and their licences.")
    parser.add_argument("--download-library", type=str, default=None, help="Explicitly download an optional non-bundled library by ID (requires --confirm).")
    parser.add_argument("--confirm", action="store_true", help="Confirm explicit user-triggered download of a non-bundled library.")
    parser.add_argument("--dest", type=str, default=None, help="Destination directory for --download-library.")
    parser.add_argument("--details", action="store_true", help="Show full multi-stage diagnostic breakdown behind the concise summary.")
    parser.add_argument("--json", action="store_true", help="Output structured JSON.")
    args = parser.parse_args(argv)

    from spectra_axiom.library import (
        download_optional_library,
        library_status,
        list_optional_libraries,
    )

    if args.library_status:
        st = library_status()
        if args.json or args.agent_json:
            print(json.dumps(st, indent=2, ensure_ascii=False))
        else:
            state = "AVAILABLE" if st["available"] else "MISSING"
            print(f"[Reference Library: {state}] mode={st['mode']} | spectra={st['n_spectra']} | groups={st['n_groups']}")
            print(f"  Path:    {st['path']}")
            print(f"  Licence: {st['licence']}")
            print(f"  Detail:  {st['message']}")
        return 0

    if args.list_optional_libraries:
        opts = list_optional_libraries()
        if args.json or args.agent_json:
            print(json.dumps({"optional_libraries": opts}, indent=2, ensure_ascii=False))
        else:
            print("Optional non-shippable libraries (user-triggered download only; see docs/LIBRARY.md):")
            for item in opts:
                print(f"  - {item['id']}: {item['name']} | Licence: {item['licence']} | URL: {item['url']}")
        return 0

    if args.download_library:
        res = download_optional_library(args.download_library, dest_dir=args.dest, confirm=args.confirm)
        if args.json or args.agent_json:
            print(json.dumps(res, indent=2, ensure_ascii=False))
        else:
            print(res.get("message") or f"Downloaded {res['id']} -> {res.get('path')}")
        return 0

    if args.lab_pack:
        from spectra_axiom.local_adaptation import load_lab_pack
        lab_pack = load_lab_pack(args.lab_pack)
    else:
        lab_pack = None

    if args.mcp_stdio:
        from spectra_axiom.agent_protocol import run_mcp_stdio_server
        return run_mcp_stdio_server(default_lab_pack=lab_pack)

    if args.serve_api:
        from spectra_axiom.gui_app import serve_api_only

        serve_api_only(
            port=args.port if args.port is not None else 8765,
            basis_path=args.basis,
            lab_pack_path=args.lab_pack,
        )
        return 0

    if args.train_60s:
        from spectra_axiom.local_adaptation import (
            LocalLabPack,
            lab_pack_to_dict,
            save_lab_pack,
            train_custom_material_60s,
        )

        train_specs = [
            load_opus_file(
                Path(p),
                modality=args.modality,
                auto_denoise=not args.no_denoise,
                suppress_water_vapor=not args.no_wv_suppress,
                micro_mode=args.micro_mode,
                auto_strip_nc_filter=not args.no_strip_nc_filter,
            )
            for p in args.train_60s
        ]
        mat_slug = args.material_name.lower().replace(" ", "_")
        pack = lab_pack if lab_pack is not None else LocalLabPack(lab_name="plant_local_pack")
        tr_rep = train_custom_material_60s(
            train_specs,
            species_id=f"custom_{mat_slug}",
            family_id=f"custom_{mat_slug}",
            name_en=args.material_name,
            name_vi=args.material_name,
            lab_pack=pack,
            auto_register=True,
        )
        if args.pack_out:
            save_lab_pack(pack, args.pack_out)
        out_obj = {
            "trained_species_id": tr_rep.archetype.species_id,
            "n_train_spectra": len(train_specs),
            "highest_collision_risk": tr_rep.highest_risk,
            "training_report": tr_rep.to_dict(),
            "pack_out": args.pack_out or "",
            "lab_pack": lab_pack_to_dict(pack),
        }
        if args.json or args.agent_json:
            print(json.dumps(out_obj, indent=2, ensure_ascii=False))
        else:
            print(
                f"[60s Dual-Space Trainer] Trained '{args.material_name}' ({tr_rep.archetype.species_id}) "
                f"from {len(train_specs)} spectra | collision_risk={tr_rep.highest_risk}"
                + (f" -> saved to {args.pack_out}" if args.pack_out else "")
            )
        return 0

    if args.microtome_demo:
        from spectra_axiom.maxwell_tomography import make_lorentz_optical_constants, run_virtual_microtome_dual_crystal
        from spectra_axiom.native_bridge import c_fresnel_2layer_forward, native_backend_info
        wn_m = np.linspace(400.0, 4000.0, 512)
        na, ka = make_lorentz_optical_constants(wn_m, 1.41, [(1260.0, 18.0, 0.03), (1022.0, 46.0, 0.12), (798.0, 26.0, 0.08)])
        nb, kb = make_lorentz_optical_constants(wn_m, 1.58, [(1774.0, 24.0, 0.06), (1505.0, 20.0, 0.04), (1226.0, 38.0, 0.11)])
        og, _ = c_fresnel_2layer_forward(wn_m, na, ka, nb, kb, 0.35, 4.00, 45.0)
        od, _ = c_fresnel_2layer_forward(wn_m, na, ka, nb, kb, 0.35, 2.417, 45.0)
        tomo = run_virtual_microtome_dual_crystal(wn_m, og, od, (na, ka), (nb, kb), "Silicone (PDMS)", "Polycarbonate (PC)")
        if args.json:
            print(json.dumps({"native_backend": native_backend_info(), "tomography": tomo.to_dict()}, indent=2, ensure_ascii=False))
        else:
            print(f"[3D Virtual Microtome | {tomo.backend}] {tomo.stratigraphy_class} | d={tomo.overlayer_thickness_um:.3f} um | R2_Ge={tomo.r2_ge:.4f}, R2_Di={tomo.r2_di:.4f} | {tomo.elapsed_ms:.2f} ms")
            print(tomo.physical_interpretation)
        return 0

    if args.fpa_demo:
        from spectra_axiom.maxwell_tomography import analyze_hyperspectral_fpa, generate_synthetic_fpa_cube
        cube, wn_f, bas_f, sp_f = generate_synthetic_fpa_cube(side=64, n_wn=512)
        fpa = analyze_hyperspectral_fpa(cube, wn_f, bas_f, sp_f)
        if args.json:
            print(json.dumps(fpa.to_summary_dict(), indent=2, ensure_ascii=False))
        else:
            print(f"[FPA 64x64 Hyperspectral | {fpa.backend}] 4,096 pixels solved in {fpa.elapsed_ms:.2f} ms ({fpa.throughput_pixels_per_sec:,.0f} px/s) | mean_R2={fpa.mean_r2:.4f} | OOD_hotspots={fpa.ood_hotspot_count}")
        return 0

    # Double-clicking the portable .exe with no arguments launches the Green App GUI automatically.
    if args.gui or (
        not args.demo
        and not args.opus_file
        and not args.mcr_als
        and not args.audit_dir
        and not args.batch_dir
        and not args.train_60s
    ):
        from spectra_axiom.gui_app import launch_gui

        launch_gui(basis_path=args.basis, port=args.port or 0, lab_pack_path=args.lab_pack, lang=args.lang)
        return 0

    if args.demo:
        run_demo(as_json=args.json, lang=args.lang, details=args.details)
        return 0

    if args.batch_dir:
        from spectra_axiom.agent_protocol import batch_analyze_directory
        basis_obj = load_basis_json(args.basis) if args.basis else None
        batch_payload = batch_analyze_directory(
            Path(args.batch_dir),
            output_json=args.output_json,
            report_8d_dir=args.report_8d_dir,
            lab_pack=lab_pack,
            basis=basis_obj,
            modality=args.modality,
            enable_perturbation_audit=not args.no_perturbation_audit,
            precision_profile=args.precision_profile,
            auto_strip_nc_filter=not args.no_strip_nc_filter,
        )
        if args.json or args.agent_json or not args.output_json:
            print(json.dumps(batch_payload, indent=2, ensure_ascii=False))
        else:
            sm = batch_payload["summary"]
            print(
                f"[Batch Complete] {sm['succeeded']}/{sm['total_files']} succeeded | "
                f"Actionable={sm['actionable_count']} ({sm['actionable_pct']}%) | "
                f"Composites={sm['composite_blend_count']} | Auto-KK={sm['kk_shadow_recovered_count']} | "
                f"Saved: {args.output_json}"
            )
        return 0

    if args.audit_dir:
        from spectra_axiom.corpus_audit import audit_corpus_directory, corpus_audit_to_dict, format_corpus_audit_report
        audit_rep = audit_corpus_directory(
            Path(args.audit_dir),
            enable_perturbation_audit=not args.no_perturbation_audit,
        )
        audit_dict = corpus_audit_to_dict(audit_rep)
        if args.audit_json:
            out_json = Path(args.audit_json)
            out_json.parent.mkdir(parents=True, exist_ok=True)
            out_json.write_text(json.dumps(audit_dict, indent=2, ensure_ascii=False), encoding="utf-8")
        if args.json:
            print(json.dumps(audit_dict, indent=2, ensure_ascii=False))
        else:
            print(format_corpus_audit_report(audit_rep))
            if args.audit_json:
                print(f"\n[Corpus Audit] Saved structured JSON report to: {args.audit_json}")
        return 0

    basis = load_basis_json(args.basis) if args.basis else None
    bom_slots = [s.strip() for s in args.bom.split(",") if s.strip()] if args.bom else None

    if args.mcr_als:
        spot_paths = [Path(p) for p in args.mcr_als]
        if args.opus_file:
            spot_paths = [Path(args.opus_file), *spot_paths]
        spots = [
            load_opus_file(
                p,
                modality=args.modality,
                auto_denoise=not args.no_denoise,
                suppress_water_vapor=not args.no_wv_suppress,
                micro_mode=args.micro_mode,
                auto_strip_nc_filter=not args.no_strip_nc_filter,
            )
            for p in spot_paths
        ]
        if args.blind_mcr_v4:
            from spectra_axiom.lab_tools import unmix_multispot_blind_mcr_als

            _, mcr_rep_v4 = unmix_multispot_blind_mcr_als(
                spots,
                n_components=args.n_components or 2,
            )
            mcr_v4 = mcr_rep_v4.to_dict()
            mcr_dict = {
                "solver": "v4.0_simplisma_nnls",
                "n_spots": len(spots),
                "spot_labels": [p.name for p in spot_paths],
                **mcr_v4,
            }
            if args.json or args.agent_json:
                print(json.dumps(mcr_dict, indent=2, ensure_ascii=False))
            else:
                print(
                    f"[v4.0 Blind MCR-ALS SIMPLISMA+NNLS] n_spots={len(spots)} | K={mcr_v4['n_components']} | "
                    f"ExplVar={mcr_v4['explained_variance_pct']:.2f}% | iters={mcr_v4['iterations']}"
                )
            return 0
        from spectra_axiom.frontier_physics import blind_mcr_als_unmix
        _, mcr_rep = blind_mcr_als_unmix(
            spots,
            labels=[p.name for p in spot_paths],
            n_components=args.n_components,
            basis=basis,
        )
        mcr_dict = asdict(mcr_rep)
        if args.json:
            print(json.dumps(mcr_dict, indent=2, ensure_ascii=False))
        else:
            print(_format_mcr_als(mcr_rep))
        _write_8d_if_requested(args, mode="mcr", payload=mcr_dict, source_path=spot_paths[0])
        return 0

    src_path = Path(args.opus_file)
    spec = load_opus_file(
        src_path,
        modality=args.modality,
        auto_denoise=not args.no_denoise,
        suppress_water_vapor=not args.no_wv_suppress,
        micro_mode=args.micro_mode,
        auto_strip_nc_filter=not args.no_strip_nc_filter,
    )

    if args.kk_recover:
        from spectra_axiom.frontier_physics import recover_kramers_kronig_dispersion
        rec_spec, kk_rep = recover_kramers_kronig_dispersion(spec, manual_phase_deg=args.phase_deg)
        rec_l1, rec_dec = _analyze_maybe_pack(
            rec_spec,
            lab_pack,
            basis=basis,
            enable_harrick_tilt=args.harrick_tilt,
            enable_shift_alignment=not args.no_shift,
            bom_expected_slots=bom_slots,
            enable_perturbation_audit=not args.no_perturbation_audit,
            precision_profile=args.precision_profile,
        )
        kk_payload = {
            "kk": asdict(kk_rep),
            "recovered_analysis": _single_8d_payload(rec_spec, src_path.name, rec_l1, rec_dec, basis),
        }
        if args.json:
            print(json.dumps(kk_payload, indent=2, ensure_ascii=False))
        else:
            print(_format_kk_recovery(kk_rep))
            print()
            print(_format_report(f"KK-Recovered Analysis ({args.opus_file})", rec_l1, rec_dec, lang=args.lang, details=args.details))
        _write_8d_if_requested(args, mode="kk", payload=kk_payload, source_path=src_path)
        return 0

    if args.subtract:
        from spectra_axiom.lab_tools import subtract_reference_spectrum
        ref_spec = load_opus_file(
            Path(args.subtract),
            modality=args.ref_modality,
            auto_denoise=not args.no_denoise,
            suppress_water_vapor=not args.no_wv_suppress,
            auto_strip_nc_filter=not args.no_strip_nc_filter,
        )
        res_spec, sub_rep = subtract_reference_spectrum(spec, ref_spec, alpha=args.alpha)
        res_l1, res_dec = _analyze_maybe_pack(
            res_spec,
            lab_pack,
            basis=basis,
            enable_harrick_tilt=args.harrick_tilt,
            enable_shift_alignment=not args.no_shift,
            bom_expected_slots=bom_slots,
            enable_perturbation_audit=not args.no_perturbation_audit,
            precision_profile=args.precision_profile,
        )
        sub_payload = {
            "subtraction": asdict(sub_rep),
            "residual_analysis": _single_8d_payload(res_spec, f"RESIDUAL({src_path.name})", res_l1, res_dec, basis),
        }
        if args.json:
            print(
                json.dumps(
                    {
                        "subtraction": asdict(sub_rep),
                        "residual_level1": asdict(res_l1),
                        "residual_decision": asdict(res_dec),
                    },
                    indent=2,
                    ensure_ascii=False,
                )
            )
        else:
            print(_format_subtraction(sub_rep))
            print()
            print(_format_report(f"Extracted Residual Contaminant R ({args.opus_file} - alpha*{args.subtract})", res_l1, res_dec, lang=args.lang, details=args.details))
        _write_8d_if_requested(args, mode="subtract", payload=sub_payload, source_path=src_path)
        return 0

    if args.compare:
        from spectra_axiom.lab_tools import compare_spectra
        ref_spec = load_opus_file(
            Path(args.compare),
            modality=args.ref_modality,
            auto_denoise=not args.no_denoise,
            suppress_water_vapor=not args.no_wv_suppress,
            auto_strip_nc_filter=not args.no_strip_nc_filter,
        )
        comp_rep = compare_spectra(spec, ref_spec, label_a=src_path.name, label_b=Path(args.compare).name)
        comp_dict = asdict(comp_rep)
        if args.json:
            print(json.dumps(comp_dict, indent=2, ensure_ascii=False))
        else:
            print(_format_comparison(comp_rep))
        _write_8d_if_requested(args, mode="compare", payload=comp_dict, source_path=src_path)
        return 0

    if args.search_dir:
        from spectra_axiom.lab_tools import search_local_folder
        hits = search_local_folder(spec, Path(args.search_dir), top_k=args.top_k)
        if args.json:
            print(json.dumps([asdict(h) for h in hits], indent=2, ensure_ascii=False))
        else:
            print(_format_folder_hits(args.opus_file, args.search_dir, hits))
        return 0

    if args.optical_invert:
        from spectra_axiom.maxwell_tomography import invert_atr_optical_constants
        raw_y = (
            spec.raw_absorbance
            if (spec.raw_absorbance is not None and spec.raw_absorbance.shape == spec.wavenumbers.shape)
            else spec.absorbance
        )
        opt = invert_atr_optical_constants(
            spec.wavenumbers,
            raw_y,
            crystal=args.crystal,
            n_inf=args.n_inf,
        )
        if args.json or args.agent_json:
            print(json.dumps({"sample": src_path.name, "optical_constants": opt.to_summary_dict()}, indent=2, ensure_ascii=False))
        else:
            print(
                f"[Maxwell-Fresnel Optical Inversion | {opt.backend}] {src_path.name} ({opt.crystal_name}, n_inf={opt.n_inf:.2f})\n"
                f"  ATR peak={opt.atr_peak_cm1:.1f} cm^-1 -> True TO k(nu)={opt.true_to_peak_cm1:.1f} cm^-1 (dispersion shift {opt.dispersion_shift_cm1:+.1f} cm^-1)\n"
                f"  LO phonon Im(-1/eps)={opt.lo_phonon_peak_cm1:.1f} cm^-1 (LO-TO split={opt.lo_to_splitting_cm1:.1f} cm^-1) | Reststrahlen={opt.reststrahlen_detected}\n"
                f"  n in [{opt.n_min:.3f}, {opt.n_max:.3f}], k_max={opt.k_max:.3f}, recon_MAE={opt.recon_mae:.5f}, {opt.iterations} iters in {opt.elapsed_ms:.2f} ms"
            )
        return 0

    if args.field_optics:
        from spectra_axiom.optical_field import auto_condition_field_optics

        _, f_rep = auto_condition_field_optics(spec, n_film=args.n_inf)
        if args.json or args.agent_json:
            print(json.dumps({"sample": src_path.name, "field_optics": f_rep.to_dict()}, indent=2, ensure_ascii=False))
        else:
            print(
                f"[North Star II Field Optics] {src_path.name} | clean_locked={f_rep.clean_locked} | transforms={f_rep.applied_transforms}"
            )
        return 0

    if args.golden_lot_dir:
        from spectra_axiom.lab_tools import evaluate_folder_golden_lot

        gl = evaluate_folder_golden_lot(
            Path(args.golden_lot_dir),
            material_name=Path(args.golden_lot_dir).name,
            test_files=[src_path],
            lang=args.lang,
            use_irls_emsc=args.golden_lot_irls,
        )
        if args.json or args.agent_json:
            print(json.dumps(gl, indent=2, ensure_ascii=False))
        else:
            print(
                _format_golden_lot_cli(
                    gl,
                    ref_dir=str(args.golden_lot_dir),
                    use_irls=bool(args.golden_lot_irls),
                    lang=args.lang,
                )
            )
        _write_8d_if_requested(args, mode="golden_lot", payload=gl, source_path=src_path)
        return 0

    if args.process_gauges:
        from spectra_axiom.quant_assay import compute_industrial_process_gauges

        _, dec_tmp = _analyze_maybe_pack(
            spec,
            lab_pack,
            basis=basis,
            enable_perturbation_audit=False,
            precision_profile=args.precision_profile,
        )
        pg = compute_industrial_process_gauges(spec, material_family=dec_tmp.level3_material or "")
        if args.json or args.agent_json:
            print(json.dumps({"sample": src_path.name, "process_gauges": pg.to_dict()}, indent=2, ensure_ascii=False))
        else:
            print(f"[North Star IV Industrial Process Gauges] {src_path.name} (material={dec_tmp.level3_material})")
            for g in pg.all_gauges:
                if g.applicable:
                    print(f"  - {g.gauge_id}: {g.value:.3f} {g.unit} [{g.status}]")
                    if g.interpretation:
                        print(f"      {g.interpretation}")
        return 0

    if args.denovo:
        from spectra_axiom.denovo_physics import infer_denovo_structure
        dn = infer_denovo_structure(spec.wavenumbers, spec.absorbance)
        if args.json or args.agent_json:
            print(json.dumps({"sample": src_path.name, "denovo_physics": dn.to_dict()}, indent=2, ensure_ascii=False))
        else:
            print(f"[Wilson-GF De Novo Structure Inference | {dn.voigt_backend}] {src_path.name} | Voigt R2={dn.voigt_r2:.4f} ({dn.elapsed_ms:.2f} ms)")
            print(f"  Status: {dn.epistemic_status}")
            print(f"  Aromatic symmetry: {dn.aromatic_substitution_symmetry} | k_CO={dn.carbonyl_k_nm} N/m | -dH_HB={dn.hbond_enthalpy_kj_mol:.1f} kJ/mol | Heteroatoms={dn.detected_heteroatom_motifs}")
            for h in dn.top_hypotheses:
                print(f"  #{h.rank} {h.chemical_class} | score={h.synthesis_score:.3f} (cos={h.forward_cosine:.3f}, recall={h.peak_recall:.2f}) | SMILES={h.repeat_unit_smiles}")
        return 0

    report, decision = _analyze_maybe_pack(
        spec,
        lab_pack,
        basis=basis,
        enable_harrick_tilt=args.harrick_tilt,
        enable_shift_alignment=not args.no_shift,
        bom_expected_slots=bom_slots,
        enable_perturbation_audit=not args.no_perturbation_audit,
        precision_profile=args.precision_profile,
    )
    prov_dict = None
    if args.provenance:
        from spectra_axiom.plant_provenance import evaluate_plant_provenance

        tax = lab_pack.plant_provenance if (lab_pack is not None and lab_pack.plant_provenance is not None) else None
        prov_rep = evaluate_plant_provenance(
            verified_species_or_family=decision.level3_material or "",
            taxonomy=tax,
            lang=args.lang,
        )
        prov_dict = prov_rep.to_dict()

    if args.agent_json:
        from spectra_axiom.agent_protocol import build_agent_envelope
        env = build_agent_envelope(
            spec,
            report,
            decision,
            sample_name=src_path.name,
            file_path=src_path,
            lab_pack_name=lab_pack.lab_name if lab_pack is not None else None,
            precision_profile=args.precision_profile,
        )
        uv_env = extract_unified_verdict(decision)
        env["name"] = uv_env["canonical_name"]
        env["display_name_vi"] = uv_env["display_name_vi"]
        env["display_name_en"] = uv_env["display_name_en"]
        env["next_step_vi"] = uv_env["next_step_vi"]
        env["unified_verdict"] = uv_env
        if isinstance(env.get("summary"), dict):
            env["summary"]["decision_level"] = uv_env["decision_level"]
        if prov_dict is not None:
            env["plant_provenance_advisory"] = prov_dict
        if args.output_json:
            out_p = Path(args.output_json)
            out_p.parent.mkdir(parents=True, exist_ok=True)
            out_p.write_text(json.dumps(env, indent=2, ensure_ascii=False), encoding="utf-8")
        print(json.dumps(env, indent=2, ensure_ascii=False))
    elif args.json:
        ep = decision.expert_protocol
        uv = extract_unified_verdict(decision)
        out_obj = {
            "name": uv["canonical_name"],
            "display_name_vi": uv["display_name_vi"],
            "display_name_en": uv["display_name_en"],
            "verdict_status": uv["status"],
            "decision_level": uv["decision_level"],
            "confidence": uv["confidence"],
            "confidence_band_vi": uv["confidence_band_vi"],
            "evidence_bands": list(uv["evidence_bands"]),
            "closest_rival": uv["closest_rival"],
            "separating_band": uv["separating_band"],
            "next_step_vi": uv["next_step_vi"],
            "next_step_en": uv["next_step_en"],
            "unified_verdict": uv,
            "mixture_components": list(ep.mixture_components) if ep is not None else [],
            "library_status": ep.library_status if (ep is not None and ep.library_status) else library_status(),
            "level1": asdict(report),
            "decision": asdict(decision),
        }
        if prov_dict is not None:
            out_obj["plant_provenance_advisory"] = prov_dict
        print(json.dumps(out_obj, indent=2, ensure_ascii=False))
    else:
        print(_format_report(src_path.name, report, decision, lang=args.lang, details=args.details))
        if prov_dict is not None:
            print(f"\n[SECTION B — ADVISORY PLANT PROVENANCE ({args.lang})]")
            print(f"  Disclaimer: {prov_dict['section_b_advisory_disclaimer']}")
            for h in prov_dict["section_b_hypotheses"]:
                print(f"  - {h['title']} | {h['likely_sources']}")
    if getattr(args, "report_8d", None):
        payload_8d = _single_8d_payload(spec, src_path.name, report, decision, basis)
        payload_8d["precision_profile"] = args.precision_profile
        payload_8d["sample_meta"] = {
            "nc_filter_stripped": bool(spec.metadata.get("nc_filter_stripped", False)),
            "nc_filter_fraction": round(float(spec.metadata.get("nc_filter_fraction", 0.0)), 4),
        }
        if prov_dict is not None:
            payload_8d["plant_provenance"] = prov_dict
        _write_8d_if_requested(
            args,
            mode="single",
            payload=payload_8d,
            source_path=src_path,
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
