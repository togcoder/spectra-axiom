"""Stage 5 — Machine-Executable Expert Spectroscopic Reasoning, Self-Falsification & Calibrated Abstention Engine.

Transforms raw FTIR spectra and Stage 1–4 outputs into a Popperian, self-auditing
expert verdict inspired by rigorous physical falsification:
  1. Observability-Aware Vibrational Ontology Deduction (never treats masked/cutoff bands as absent).
  2. 4-Way Adversarial Self-Falsification ("Tự phát hiện khi chính mình sai"):
       - F1: Modus Tollens Mandatory-Band Falsifier
       - F2: Unexplained Spectral Innovation Peak Auditor
       - F3: Perturbation & Leave-Strongest-Band-Out Epistemic Fragility Audit
       - F4: Cross-Engine Consistency Arbitrator (First-Principles Physics vs Stage 3 NNLS)
  3. Out-of-Category De Novo Structural Sketch for novel/unlisted compounds.
  4. Empirically Calibrated Reliability Probability & 5-Tier Taxonomic Abstention Ladder (T0..T4).
  5. Machine-Executable Expert Protocol ("Đo được · Hợp với · Đã loại vì số đo · Vùng mù · Cần thử gì").
"""

from __future__ import annotations

from bisect import bisect_left, bisect_right
from dataclasses import dataclass, field
import math
from typing import Any

import numpy as np
from spectra_axiom._fast_dsp import find_peaks, nnls, peak_widths, savgol_filter

from spectra_axiom.axioms import AxiomDiagnostics
from spectra_axiom.forensics import MeasurementForensics
from spectra_axiom.opus_io import Spectrum
from spectra_axiom.rules_l1 import Level1Report
from spectra_axiom.spectroscopic_ontology import (
    BandSpec,
    SpeciesArchetype,
    build_spectroscopic_ontology,
)
from spectra_axiom.unmix import HierarchicalDecision


# Empirically calibrated smooth monotonic logistic reliability parameters (v0.8.0: fitted via
# 5-fold stratified OOF & LOFO Group-CV across n=218 curated in-distribution + LOFO/real OOD
# industrial spectra under strict epistemic targets at L2=0.001; 5-fold OOF ECE=0.0626,
# Brier=0.0229, AUROC=0.9980; LOFO Group-CV ECE=0.0615, Brier=0.0286, AUROC=0.9971 —
# eliminates the v0.7.0 P=0.52 step cliff while smoothly penalizing unresolved F2/F3 contradictions).
@dataclass(frozen=True)
class ReliabilityCalibrationParams:
    """Out-of-fold calibrated smooth monotonic logistic parameters mapping physical evidence to P(correct)."""

    intercept: float = -14.3734
    w_support: float = 3.4273
    w_margin: float = 2.7545
    w_mand_cov: float = 4.3168
    w_falsifier_pass: float = 4.4295
    w_stability: float = 3.2037
    w_unexp_penalty: float = -1.9101
    w_nnls_agree: float = 2.3969
    w_peak_cov: float = 1.5000
    w_eliminated: float = -0.0446
    w_f2_failed: float = -3.5830
    w_f3_failed: float = -1.0000
    w_composite_resolved: float = -1.0827
    temperature: float = 1.0


DEFAULT_CALIBRATION = ReliabilityCalibrationParams()


@dataclass
class BandEvidence:
    """Measured or unobservable status of one vibrational band specification."""

    lo: float
    hi: float
    status: str  # OBSERVED | WEAK_SHOULDER | ABSENT | UNOBSERVABLE_MASKED
    peak_wn: float | None
    rel_height: float
    fwhm_cm1: float | None
    weight: float
    assignment_en: str
    assignment_vi: str
    role: str  # mandatory | supporting | forbidden


@dataclass
class CandidateEvaluation:
    """Full Popperian evaluation of one chemical species archetype."""

    archetype: SpeciesArchetype
    support_score: float
    mandatory_observed_frac: float
    mandatory_unobservable_frac: float
    support_bonus: float
    peak_coverage_ratio: float
    forbidden_penalty: float
    eliminated: bool
    elimination_reasons_vi: list[str] = field(default_factory=list)
    elimination_reasons_en: list[str] = field(default_factory=list)
    observed_evidence: list[BandEvidence] = field(default_factory=list)
    missing_mandatory: list[BandEvidence] = field(default_factory=list)
    unobservable_bands: list[BandEvidence] = field(default_factory=list)
    triggered_forbidden: list[BandEvidence] = field(default_factory=list)


@dataclass
class FalsificationCheck:
    """Result of one independent adversarial self-falsification check."""

    check_id: str
    title_vi: str
    title_en: str
    status: str  # PASS | WARN | FAIL
    metric_value: float
    detail_vi: str
    detail_en: str


@dataclass
class EpistemicClaim:
    """Single traceable claim carrying an explicit epistemic status badge."""

    epistemic_status: str  # MEASURED | DEDUCED | FALSIFIED | UNOBSERVABLE | PENDING_VERIFICATION
    status_vi: str
    claim_vi: str
    claim_en: str
    evidence_wavenumbers: list[float] = field(default_factory=list)


@dataclass
class NovelMolecularSketch:
    """Structured de novo chemical characterization for out-of-category / unknown spectra."""

    observed_moieties_vi: list[str]
    observed_moieties_en: list[str]
    eliminated_classes_vi: list[str]
    unexplained_peaks: list[dict[str, Any]]
    organic_vs_inorganic: str  # ORGANIC | INORGANIC | HYBRID_COMPOSITE | IR_INACTIVE
    sketch_summary_vi: str
    sketch_summary_en: str


@dataclass
class CompositeHypothesis:
    """Verified 2- or 3-component blend/composite deduced via Stage 5.2/5.2B Sequential Popperian Residual Peeling."""

    primary_species_id: str
    primary_family_id: str
    primary_name_vi: str
    primary_name_en: str
    secondary_species_id: str
    secondary_family_id: str
    secondary_name_vi: str
    secondary_name_en: str
    resolved_peaks_cm1: list[float]
    secondary_mandatory_frac: float
    residual_max_unexp_h: float
    joint_peak_coverage: float
    composite_score: float
    explanation_vi: str
    explanation_en: str
    tertiary_species_id: str | None = None
    tertiary_family_id: str | None = None
    tertiary_name_vi: str | None = None
    tertiary_name_en: str | None = None
    tertiary_mandatory_frac: float | None = None
    n_components: int = 2
    components: list[dict[str, Any]] = field(default_factory=list)


@dataclass
class NextExperimentStep:
    """Actionable physical experiment prescribed to resolve ambiguity or verify a claim."""

    priority: int
    action_vi: str
    action_en: str
    rationale_vi: str
    rationale_en: str


@dataclass
class ExpertProtocolReport:
    """Complete machine-executable & human-readable expert spectroscopic verdict."""

    verdict_tier: str  # T4_EXACT_SPECIES | T3_POLYMER_FAMILY | T3_COMPOSITE_BLEND | T2_CHEMICAL_SUBCLASS | T1_DE_NOVO_STRUCTURAL_SKETCH | T0_ABSTAIN_INSUFFICIENT_EVIDENCE
    verdict_tier_vi: str
    verdict_label_vi: str
    verdict_label_en: str
    species_id: str | None
    family_id: str | None
    subclass_id: str | None
    calibrated_reliability: float
    reliability_band: str  # HIGH | MODERATE | LOW | ABSTAIN
    should_abstain: bool
    abstention_explanation_vi: str | None
    abstention_explanation_en: str | None
    top_candidates: list[dict[str, Any]]
    eliminated_competitors: list[dict[str, Any]]
    falsification_checks: list[FalsificationCheck]
    self_error_detected: bool
    fragility_score: float
    blind_spots: list[dict[str, Any]]
    epistemic_claims: list[EpistemicClaim]
    novel_sketch: NovelMolecularSketch
    next_experiments: list[NextExperimentStep]
    calibration_features: dict[str, float] = field(default_factory=dict)
    composite_hypothesis: CompositeHypothesis | None = None
    plasticized_pvc_cutoff_alert: bool = False
    kk_shadow_recovered: bool = False
    kk_phase_deg: float | None = None
    kk_neg_reduction_pct: float | None = None
    # Scientific honesty, IR equivalence classes, microstructure & component-wise uncertainty
    verdict_specificity: str = "UNSPECIFIED"
    is_ir_equivalence_class: bool = False
    equivalence_class_id: str | None = None
    equivalence_members: list[str] = field(default_factory=list)
    microstructure_subtype: str | None = None
    microstructure_confidence: float | None = None
    microstructure_evidence_vi: str | None = None
    uncertainty_decomposition: dict[str, Any] = field(default_factory=dict)
    # Round 2 v5 library identification & mixture bridge fields
    identified_name: str | None = None
    evidence_bands: list[dict[str, Any]] = field(default_factory=list)
    closest_rival: dict[str, Any] | None = None
    separating_band: dict[str, Any] | None = None
    mixture_components: list[str] = field(default_factory=list)
    engine_source: str = "v4_physics"
    library_status: dict[str, Any] = field(default_factory=dict)


# Physical IR equivalence classes: archetypes whose members share identical mid-IR functional-group
# backbones and therefore cannot be separated as a unique chemical species by single-point mid-IR alone.
IR_EQUIVALENCE_CLASSES: dict[str, dict[str, Any]] = {
    "polyethylene_wax": {
        "class_id": "EC_ALIPHATIC_CH2_CHAIN",
        "members": ["HDPE", "LDPE", "LLDPE", "Paraffin Wax", "Mineral Hydrocarbon Oil"],
        "orthogonal_test_vi": "Đo DSC (sáp ~55–70°C, LDPE ~105–115°C, HDPE ~128–135°C) hoặc xét cặp đỉnh kết tinh 730/720 cm⁻¹ ở độ phân giải ≤ 4 cm⁻¹.",
    },
    "polyester_aromatic": {
        "class_id": "EC_AROMATIC_TEREPHTHALATE_ESTER",
        "members": ["PET", "PBT", "PEN", "TPEE"],
        "orthogonal_test_vi": "Kiểm tra đỉnh trans-glycol 1340 cm⁻¹ (PET), 917 cm⁻¹ (PBT), 766 cm⁻¹ (PEN) hoặc điểm chảy DSC.",
    },
    "polyamide_nylon": {
        "class_id": "EC_ALIPHATIC_POLYAMIDE",
        "members": ["PA6", "PA66", "PA610", "PA12"],
        "orthogonal_test_vi": "Đo nhiệt độ nóng chảy DSC (PA12 ~178°C, PA6 ~220°C, PA66 ~262°C).",
    },
    "inorganic_silicate": {
        "class_id": "EC_BROAD_SIO_SILICATE",
        "members": ["Amorphous Silica (SiO2)", "Glass Fiber", "Mica", "General Silicate Filler"],
        "orthogonal_test_vi": "Kiểm tra nguyên tố Mg/Al/K/Ca bằng SEM-EDS hoặc XRF và hình thái hạt dưới kính hiển vi.",
    },
    "acrylic_methacrylate": {
        "class_id": "EC_ALIPHATIC_ACRYLATE_METHACRYLATE",
        "members": ["PMMA", "PBMA / PEA", "Cured Acrylic Adhesive (SGA)"],
        "orthogonal_test_vi": "Xác nhận ester mạch nhánh bằng Py-GC-MS hoặc nhiệt độ chuyển thủy tinh Tg (DSC).",
    },
    "polyurethane_pu": {
        "class_id": "EC_POLYURETHANE_ELASTOMER",
        "members": ["Polyether-PU", "Polyester-PU", "TPU"],
        "orthogonal_test_vi": "Đánh giá tỷ lệ C=O 1730/1700 cm⁻¹ và C–O–C 1100 vs 1170 cm⁻¹ hoặc Py-GC-MS.",
    },
    "ptfe_fep": {
        "class_id": "EC_PERFLUOROPOLYMER",
        "members": ["PTFE (Teflon)", "FEP", "PFA"],
        "orthogonal_test_vi": "Kiểm tra đỉnh 982 cm⁻¹ (CF3 của FEP) hoặc nhiệt độ chảy DSC (FEP ~260°C, PFA ~305°C, PTFE ~327°C).",
    },
    "epoxy_bpa": {
        "class_id": "EC_AROMATIC_BPA_EPOXY_PHENOLIC",
        "members": ["Bisphenol-A Epoxy", "Novolac Epoxy", "Phenolic Resin"],
        "orthogonal_test_vi": "Kiểm tra 915 cm⁻¹ (oxirane chưa đóng rắn) hoặc phân tích chất đóng rắn bằng Py-GC-MS.",
    },
}


def _discriminate_pe_microstructure(spec: Spectrum) -> tuple[str | None, float | None, str | None]:
    """Resolution-aware orthorhombic crystallinity discriminator for HDPE vs LDPE via 730/720 cm^-1 doublet.

    Operates on un-interpolated raw wavenumbers when available so 2 cm^-1 conditioning resampling
    never blurs the narrow 10 cm^-1 orthorhombic crystal-field splitting doublet.
    """
    wn = spec.raw_wavenumbers if spec.raw_wavenumbers is not None and spec.raw_wavenumbers.size >= 50 else spec.wavenumbers
    y = spec.raw_absorbance if spec.raw_absorbance is not None and spec.raw_absorbance.size == wn.size else spec.corrected
    if wn[0] > wn[-1]:
        wn = wn[::-1]
        y = y[::-1]
    if float(wn[0]) > 700.0 or float(wn[-1]) < 755.0:
        return None, None, None

    # Local linear baseline across 700-710 cm^-1 and 742-752 cm^-1
    m_lo = (wn >= 700.0) & (wn <= 710.0)
    m_hi = (wn >= 742.0) & (wn <= 752.0)
    m_win = (wn >= 705.0) & (wn <= 748.0)
    if int(np.sum(m_lo)) < 2 or int(np.sum(m_hi)) < 2 or int(np.sum(m_win)) < 8:
        return None, None, None

    x1, y1 = float(np.median(wn[m_lo])), float(np.median(y[m_lo]))
    x2, y2 = float(np.median(wn[m_hi])), float(np.median(y[m_hi]))
    slope = (y2 - y1) / max(x2 - x1, 1e-6)
    base_win = y1 + slope * (wn[m_win] - x1)
    y_loc = y[m_win] - base_win
    w_loc = wn[m_win]

    m_720 = (w_loc >= 717.0) & (w_loc <= 723.0)
    m_730 = (w_loc >= 728.0) & (w_loc <= 733.0)
    if not np.any(m_720) or not np.any(m_730):
        return None, None, None
    h720 = float(np.max(y_loc[m_720]))
    h730 = float(np.max(y_loc[m_730]))
    if h720 <= max(4.0 * spec.sigma_noise, 1e-4):
        return None, None, None

    ratio = float(h730 / h720)
    m_val = (w_loc >= 723.5) & (w_loc <= 727.5)
    valley_dip = float((min(h730, h720) - float(np.min(y_loc[m_val]))) / h720) if np.any(m_val) else 0.0
    raw_dx = float(np.median(np.diff(wn)))
    if raw_dx > 3.2:
        return (
            "PE_RESOLUTION_LIMITED",
            0.35,
            f"Bước số sóng thô ({raw_dx:.2f} cm⁻¹) không đủ tách cặp đỉnh kết tinh trực thoi 730/720 cm⁻¹ (tỷ lệ={ratio:.2f}).",
        )

    # Resolution-aware orthorhombic doublet thresholds on local-baseline-subtracted absorbance:
    # At fine resolution (raw_dx <= 1.35 cm^-1, ~4 cm^-1), orthorhombic HDPE shows both elevated
    # local-baseline I730/I720 (>= 0.51) and a resolved trough at ~725 cm^-1 (valley_dip >= 0.06).
    # At medium resolution (~8 cm^-1, raw_dx ~1.9 cm^-1), instrumental broadening raises the 730 wing
    # (threshold shifts to ~0.555) and smears the 725 cm^-1 valley, so confidence is capped <= 0.80.
    fine_res = raw_dx <= 1.35
    thr = 0.51 if fine_res else 0.555
    margin = ratio - thr
    max_conf = 0.95 if fine_res else 0.80
    conf = float(min(max_conf, max(0.50, 0.50 + (max_conf - 0.50) * min(1.0, abs(margin) / 0.14))))
    if (fine_res and ((margin >= 0.03 and valley_dip >= 0.04) or (ratio >= 0.48 and valley_dip >= 0.12))) or (
        (not fine_res) and margin >= 0.03
    ):
        if fine_res and valley_dip >= 0.12:
            conf = float(min(0.95, max(conf, 0.78 + 0.17 * min(1.0, (valley_dip - 0.12) / 0.18))))
        res_note = (
            f"rãnh tách 725 cm⁻¹ rõ (dip={valley_dip:.2f})"
            if fine_res
            else "lưu ý độ phân giải ~8 cm⁻¹ làm mờ rãnh 725 cm⁻¹"
        )
        return (
            "HDPE_HIGH_CRYSTALLINITY",
            round(conf, 3),
            f"Cặp đỉnh kết tinh trực thoi 730/720 cm⁻¹ rõ nét (I₇₃₀/I₇₂₀={ratio:.3f} ≥ {thr:.2f}, {res_note} ở bước {raw_dx:.2f} cm⁻¹): gợi ý mạnh HDPE kết tinh cao (vẫn thuộc lớp tương đương IR PE/Wax, xác nhận bằng DSC).",
        )
    if (margin <= -0.03 and (not fine_res or valley_dip < 0.10)) or (
        fine_res and valley_dip <= 0.02 and ratio < 0.58
    ):
        if fine_res and valley_dip <= 0.02:
            conf = float(min(0.92, max(conf, 0.72 + 0.20 * min(1.0, max(0.0, 0.58 - ratio) / 0.20))))
        return (
            "LDPE_LOW_CRYSTALLINITY_BRANCHED",
            round(conf, 3),
            f"Vai 730 cm⁻¹ yếu/không tách rãnh 725 cm⁻¹ so với đỉnh 720 cm⁻¹ (I₇₃₀/I₇₂₀={ratio:.3f}, dip={valley_dip:.2f} ở bước {raw_dx:.2f} cm⁻¹): gợi ý LDPE / LLDPE độ kết tinh thấp hơn (xác nhận thêm bằng DSC).",
        )
    return (
        "PE_AMBIGUOUS_CRYSTALLINITY",
        round(conf, 3),
        f"Tỷ lệ cặp đỉnh 730/720 cm⁻¹ nằm vùng chuyển tiếp (I₇₃₀/I₇₂₀={ratio:.3f} ≈ {thr:.2f}, dip={valley_dip:.2f}): không thể tách chắc HDPE vs LDPE/LLDPE chỉ từ phổ IR đơn lẻ.",
    )


def _discriminate_sibling_microstructure(
    spec: Spectrum,
    species_id: str,
    family_id: str | None,
    all_peaks: list[tuple[float, float, float, float]],
) -> tuple[str | None, float | None, str | None]:
    """Tournament 7 Champion: Hierarchical multi-feature physics-ratio sibling micro-discriminator."""
    wn = spec.wavenumbers
    y = spec.corrected
    valid = spec.valid_mask
    scale = max(float(spec.peak_scale), 1e-9)

    def _wmax(lo: float, hi: float) -> float:
        m = valid & (wn >= lo) & (wn <= hi)
        return float(np.max(y[m])) / scale if np.any(m) else 0.0

    # 1. Silicate Mineral Sub-typer (Talc / Quartz / Amorphous Silica / Layered Mica / Silicate Glass)
    if species_id in ("inorganic_silicate", "talc_magnesium_silicate", "quartz_crystalline_silica") or family_id == "silicate_mineral":
        if species_id == "kaolin_clay":
            return None, None, None
        has_talc_672 = any(662.0 <= p[0] <= 682.0 and p[1] >= 0.16 and p[3] <= 36.0 for p in all_peaks)
        has_talc_3676 = any(3668.0 <= p[0] <= 3684.0 and p[1] >= 0.08 and p[3] <= 24.0 for p in all_peaks)
        if has_talc_672 or has_talc_3676:
            return (
                "SILICATE_TALC",
                0.93,
                "Xác nhận vi chủng Talc (Mg₃Si₄O₁₀(OH)₂): đỉnh sắc Mg–O–Si ~672 cm⁻¹ (FWHM ≤ 36) / Mg₃–OH 3676 cm⁻¹ đặc trưng.",
            )
        has_q798 = any(792.0 <= p[0] <= 804.0 and p[1] >= 0.14 and p[3] <= 28.0 for p in all_peaks)
        has_q778 = any(772.0 <= p[0] <= 786.0 and p[1] >= 0.12 and p[3] <= 28.0 for p in all_peaks)
        if has_q798 and has_q778:
            return (
                "SILICATE_QUARTZ",
                0.92,
                "Xác nhận vi chủng Thạch anh tinh thể (α-Quartz SiO₂): cặp đôi sắc nét 798/778 cm⁻¹ đặc trưng mạng tinh thể SiO₂.",
            )
        sio_pks = [p for p in all_peaks if 880.0 <= p[0] <= 1140.0 and p[1] >= 0.65]
        sio_main = sio_pks[0] if sio_pks else (1020.0, 1.0, 0.5, 150.0)
        if sio_main[0] >= 1068.0 and _wmax(790.0, 825.0) >= 0.06:
            return (
                "SILICATE_AMORPHOUS_SILICA",
                0.91,
                f"Xác nhận vi chủng Silica vô định hình (SiO₂ Aerosil/Fumed): đỉnh Si–O–Si dịch cao {sio_main[0]:.0f} cm⁻¹ + đỉnh đối xứng ~810 cm⁻¹.",
            )
        has_broad_glass_765 = any(752.0 <= p[0] <= 786.0 and p[1] >= 0.07 and p[3] >= 45.0 for p in all_peaks)
        if sio_main[3] >= 235.0 or (has_broad_glass_765 and (sio_main[0] <= 940.0 or sio_main[3] >= 120.0)):
            return (
                "SILICATE_GLASS_FIBER",
                0.90,
                f"Xác nhận vi chủng Thủy tinh Silicat / Sợi thủy tinh (E-Glass/Soda-Lime): dải Si–O mạng vô định hình siêu rộng (FWHM={sio_main[3]:.0f} cm⁻¹) + dải rộng ~765 cm⁻¹.",
            )
        return (
            "SILICATE_MICA_LAYERED",
            0.86,
            f"Xác nhận vi chủng Mica lớp (Phyllosilicate): dải Si–O tại {sio_main[0]:.0f} cm⁻¹ với độ rộng trung bình (FWHM={sio_main[3]:.0f} cm⁻¹), không có dải thủy tinh rộng 765 cm⁻¹.",
        )

    # 2. Aromatic Polyester Sub-typer (PET / PBT-TPC / PEN / PAR)
    if species_id == "polyester_aromatic":
        has_pen_766 = any(754.0 <= p[0] <= 778.0 and p[1] >= 0.18 for p in all_peaks)
        has_terephth_730 = any(722.0 <= p[0] <= 738.0 and p[1] >= 0.18 for p in all_peaks)
        if has_pen_766 and not has_terephth_730:
            return (
                "POLYESTER_PEN",
                0.93,
                "Xác nhận vi chủng PEN (Polyethylene Naphthalate): đỉnh vòng Naphthalene 766 cm⁻¹ + 1182 cm⁻¹ thay vì vòng Terephthalate 730 cm⁻¹.",
            )
        co_pks = [p for p in all_peaks if 1700.0 <= p[0] <= 1765.0 and p[1] >= 0.45]
        co_wn = co_pks[0][0] if co_pks else 1722.0
        if co_wn >= 1734.0 and _wmax(1195.0, 1215.0) >= 0.65 and _wmax(1496.0, 1514.0) >= 0.30:
            return (
                "POLYESTER_PAR",
                0.91,
                f"Xác nhận vi chủng PAR (Polyarylate): đỉnh C=O ester phenol dịch cao {co_wn:.0f} cm⁻¹ + C–O 1202 cm⁻¹ + vòng para-thơm 1504 cm⁻¹.",
            )
        has_pet_1340 = any(1332.0 <= p[0] <= 1348.0 and p[1] >= 0.20 for p in all_peaks)
        co_est_pks = [p for p in all_peaks if 1228.0 <= p[0] <= 1300.0 and p[1] >= 0.55]
        co_est_wn = co_est_pks[0][0] if co_est_pks else 1260.0
        if has_pet_1340 and co_est_wn <= 1256.0:
            return (
                "POLYESTER_PET",
                0.94,
                f"Xác nhận vi chủng PET (Polyethylene Terephthalate): cặp đỉnh C–O {co_est_wn:.0f} cm⁻¹ + dao động trans-glycol CH₂ 1340 cm⁻¹.",
            )
        return (
            "POLYESTER_PBT_TPC",
            0.91,
            f"Xác nhận vi chủng PBT / TPC Copolyester: đỉnh C–O dịch lên {co_est_wn:.0f} cm⁻¹ (≥ 1262 cm⁻¹) và không có đỉnh trans-glycol PET 1340 cm⁻¹.",
        )

    # 3. Polyamide vs Protein Sub-typer (PA6 / PA66 / PA12 / Biological Protein)
    if species_id in ("polyamide_nylon", "protein_biological"):
        nh_pks = [p for p in all_peaks if 3240.0 <= p[0] <= 3360.0 and p[1] >= 0.25]
        am1_pks = [p for p in all_peaks if 1625.0 <= p[0] <= 1675.0 and p[1] >= 0.50]
        nh_fwhm = nh_pks[0][3] if nh_pks else 100.0
        am1_wn = am1_pks[0][0] if am1_pks else 1642.0
        am1_fwhm = am1_pks[0][3] if am1_pks else 42.0
        has_3084 = any(3065.0 <= p[0] <= 3102.0 and p[1] >= 0.06 for p in all_peaks)
        if (nh_fwhm >= 160.0 or am1_fwhm >= 54.0) and am1_wn >= 1648.0 and not has_3084:
            return (
                "AMIDE_PROTEIN_BIO",
                0.93,
                f"Xác nhận vi chủng Protein sinh học (Keratin/Collagen): dải N–H/O–H rộng (FWHM={nh_fwhm:.0f} cm⁻¹) + Amide I tại {am1_wn:.0f} cm⁻¹ (không có overtone Nylon 3084 cm⁻¹).",
            )
        h_ch2 = _wmax(2912.0, 2942.0)
        h_am1 = _wmax(1628.0, 1656.0)
        r_ch2 = h_ch2 / max(h_am1, 1e-6)
        has_722_rock = any(715.0 <= p[0] <= 730.0 and p[1] >= 0.08 for p in all_peaks)
        if r_ch2 >= 0.80 or (r_ch2 >= 0.65 and has_722_rock):
            return (
                "POLYAMIDE_PA12_LONG_CHAIN",
                0.92,
                f"Xác nhận vi chủng Nylon mạch dài PA12/PA11: tỷ lệ CH₂/Amide I cao ({r_ch2:.2f} ≥ 0.80) + đỉnh lắc mạch dài 722 cm⁻¹.",
            )
        if any(926.0 <= p[0] <= 946.0 and p[1] >= 0.12 for p in all_peaks):
            return (
                "POLYAMIDE_PA66_OR_PA6",
                0.88,
                f"Xác nhận vi chủng Nylon mạch trung bình PA66/PA6: tỷ lệ CH₂/Amide I = {r_ch2:.2f} + đỉnh tinh thể ~936 cm⁻¹.",
            )
        return (
            "POLYAMIDE_PA6",
            0.90,
            f"Xác nhận vi chủng Nylon PA6: tỷ lệ CH₂/Amide I thấp ({r_ch2:.2f} < 0.72), Amide I sắc tại {am1_wn:.0f} cm⁻¹ + overtone 3084 cm⁻¹.",
        )

    # 4. Metal Oxide Sub-typer (Al2O3 vs TiO2 respecting MCT >= 620 cm^-1 blind zone)
    if species_id in ("alumina_oxide", "titanium_dioxide_tio2") or family_id in ("alumina_oxide", "inorganic_oxide"):
        if spec.min_wn >= 620.0:
            return (
                "OXIDE_MCT_BLIND_DEGENERATE",
                0.45,
                f"Vùng mù MCT ≥ {spec.min_wn:.0f} cm⁻¹ che mất vùng mạng oxit 440–640 cm⁻¹: Al₂O₃ và TiO₂ đồng biến — cần đo Diamond ATR / DTGS xuống 400 cm⁻¹ để tách chủng.",
            )
        if _wmax(710.0, 820.0) >= 0.45:
            return (
                "OXIDE_AL2O3_ALUMINA",
                0.90,
                "Xác nhận vi chủng Nhôm Oxit (Al₂O₃): dải mạng Al–O mạnh kéo dài 580–800 cm⁻¹ trên phổ DTGS/ATR.",
            )
        return (
            "OXIDE_TIO2_TITANIA",
            0.90,
            "Xác nhận vi chủng Titan Dioxit (TiO₂): đỉnh mạng Ti–O tập trung vùng xa 430–560 cm⁻¹ và suy giảm mạnh trên 720 cm⁻¹.",
        )

    return None, None, None


# ---------------------------------------------------------------------------
# Low-level signal & observability helpers
# ---------------------------------------------------------------------------

def _extract_prominent_peaks(
    wn: np.ndarray,
    y: np.ndarray,
    valid: np.ndarray,
    scale: float,
    sigma: float,
    *,
    min_rel_h: float = 0.08,
    min_rel_prom: float = 0.04,
    min_dist_cm1: float = 12.0,
) -> list[tuple[float, float, float, float]]:
    """Return sorted list of (wn, rel_h, rel_prom, fwhm_cm1) for genuine observed peaks."""
    if wn.size < 10 or scale <= 1e-8:
        return []
    dx = float(np.median(np.diff(wn))) if wn.size > 1 else 2.0
    y_clean = np.where(valid, np.maximum(y, 0.0), 0.0)
    dist = max(2, int(round(min_dist_cm1 / max(dx, 0.5))))
    pks, props = find_peaks(
        y_clean,
        height=max(min_rel_h * scale, 4.0 * sigma),
        prominence=max(min_rel_prom * scale, 2.5 * sigma),
        distance=dist,
    )
    if pks.size == 0:
        return []
    widths = peak_widths(y_clean, pks, rel_height=0.5)[0] * dx
    out: list[tuple[float, float, float, float]] = []
    for i, idx in enumerate(pks):
        if not valid[idx]:
            continue
        out.append((
            float(wn[idx]),
            float(y_clean[idx] / scale),
            float(props["prominences"][i] / scale),
            float(widths[i]),
        ))
    out.sort(key=lambda t: t[1], reverse=True)

    # v3.0 Silent-Window Triple-Bond Extractor (2228-2292 cm^-1: nitrile -C≡N, isocyanate -N=C=O)
    # Recovers genuine 2-7% relative-height ABS/SAN/PAN/NBR nitrile bands below the 0.08 global floor
    sw = valid & (wn >= 2228.0) & (wn <= 2292.0)
    if int(np.sum(sw)) >= 6:
        y_sw = np.where(sw, np.maximum(y, 0.0), 0.0)
        dist_sw = max(2, int(round(10.0 / max(dx, 0.5))))
        pks_sw, props_sw = find_peaks(
            y_sw,
            height=max(0.016 * scale, 5.0 * sigma),
            prominence=max(0.012 * scale, 4.0 * sigma),
            distance=dist_sw,
        )
        if pks_sw.size > 0:
            widths_sw = peak_widths(y_sw, pks_sw, rel_height=0.5)[0] * dx
            existing_wns = [p[0] for p in out]
            for i, idx in enumerate(pks_sw):
                pw = float(widths_sw[i])
                pwn = float(wn[idx])
                if pw <= 85.0 and all(abs(pwn - ew) > 8.0 for ew in existing_wns):
                    out.append((pwn, float(y_sw[idx] / scale), float(props_sw["prominences"][i] / scale), pw))
            out.sort(key=lambda t: t[1], reverse=True)
    return out


def _evaluate_band(
    wn: np.ndarray,
    y: np.ndarray,
    valid: np.ndarray,
    scale: float,
    sigma: float,
    peaks: list[tuple[float, float, float, float]],
    spec_band: BandSpec,
    role: str,
    min_wn: float,
    max_wn: float,
    modality: str = "diamond_atr",
    *,
    _wn_list: list[float] | None = None,
    _valid_csum: list[int] | None = None,
    _y_pos_valid: np.ndarray | None = None,
) -> BandEvidence:
    """Evaluate one band specification with strict physical observability checks."""
    lo = spec_band.lo
    hi = spec_band.hi
    # 1. Check spectral range truncation
    if hi < min_wn + 4.0 or lo > max_wn - 4.0:
        return BandEvidence(
            lo=lo,
            hi=hi,
            status="UNOBSERVABLE_MASKED",
            peak_wn=None,
            rel_height=0.0,
            fwhm_cm1=None,
            weight=spec_band.weight,
            assignment_en=spec_band.assignment_en,
            assignment_vi=spec_band.assignment_vi,
            role=role,
        )

    i0 = 0
    i1 = 0
    in_win: np.ndarray | None = None
    if _wn_list is not None and _valid_csum is not None:
        i0 = bisect_left(_wn_list, lo)
        i1 = bisect_right(_wn_list, hi)
        cnt = i1 - i0
        if cnt <= 0:
            return BandEvidence(
                lo=lo,
                hi=hi,
                status="UNOBSERVABLE_MASKED",
                peak_wn=None,
                rel_height=0.0,
                fwhm_cm1=None,
                weight=spec_band.weight,
                assignment_en=spec_band.assignment_en,
                assignment_vi=spec_band.assignment_vi,
                role=role,
            )
        valid_frac = (_valid_csum[i1] - _valid_csum[i0]) / cnt
    else:
        in_win = (wn >= lo) & (wn <= hi)
        if not np.any(in_win):
            return BandEvidence(
                lo=lo,
                hi=hi,
                status="UNOBSERVABLE_MASKED",
                peak_wn=None,
                rel_height=0.0,
                fwhm_cm1=None,
                weight=spec_band.weight,
                assignment_en=spec_band.assignment_en,
                assignment_vi=spec_band.assignment_vi,
                role=role,
            )
        valid_frac = float(np.mean(valid[in_win]))

    # Check Diamond ATR two-phonon absorption blind zone (1900-2228 cm^-1 core; exempt 2225-2295 triple-bond window)
    is_triple_bond_window = (lo >= 2225.0 and hi <= 2295.0)
    band_w = max(hi - lo, 1.0)
    di_hi = 2228.0 if is_triple_bond_window else 2260.0
    di_overlap = max(0.0, min(hi, di_hi) - max(lo, 1900.0)) / band_w
    in_diamond_phonon_zone = (modality == "diamond_atr") and (not is_triple_bond_window) and (di_overlap >= 0.45)

    if valid_frac < 0.35 or (in_diamond_phonon_zone and valid_frac < 0.70):
        return BandEvidence(
            lo=lo,
            hi=hi,
            status="UNOBSERVABLE_MASKED",
            peak_wn=None,
            rel_height=0.0,
            fwhm_cm1=None,
            weight=spec_band.weight,
            assignment_en=spec_band.assignment_en,
            assignment_vi=spec_band.assignment_vi,
            role=role,
        )

    # 2. Search genuine detected peaks inside [lo, hi]
    in_pks = [p for p in peaks if lo <= p[0] <= hi]
    best_pk: tuple[float, float, float, float] | None = None
    if in_pks:
        # Prefer peak satisfying width constraints if any
        compat = [
            p for p in in_pks
            if (spec_band.max_fwhm is None or p[3] <= spec_band.max_fwhm * 1.25)
            and (spec_band.min_fwhm is None or p[3] >= spec_band.min_fwhm * 0.75)
        ]
        pool = compat if compat else in_pks
        best_pk = max(pool, key=lambda p: p[1])

    # Require SNR above noise floor; apply Harrick ATR 1/nu observability scaling for organic C-H stretch region (2800-3160 cm^-1)
    inv_scale = 1.0 / (scale if scale > 1e-8 else 1e-8)
    noise_rel = float(4.0 * sigma * inv_scale)
    band_center = 0.5 * (lo + hi)
    atr_scale_factor = 1.0
    if modality in ("diamond_atr", "ge_atr", "znse_atr") and role in ("mandatory", "supporting"):
        if 2800.0 <= band_center <= 3160.0:
            atr_scale_factor = 0.55
    eff_min = max(spec_band.min_rel_h * atr_scale_factor, noise_rel)

    if best_pk is not None:
        pk_wn, pk_h, pk_prom, pk_fwhm = best_pk
        width_ok = True
        if spec_band.max_fwhm is not None and pk_fwhm > spec_band.max_fwhm * 1.35:
            width_ok = False
        if spec_band.min_fwhm is not None and pk_fwhm < spec_band.min_fwhm * 0.65:
            width_ok = False

        if pk_h >= eff_min and width_ok:
            status = "OBSERVED"
        elif pk_h >= eff_min * 0.55 and width_ok:
            status = "WEAK_SHOULDER"
        elif pk_h >= eff_min and not width_ok:
            # Peak exists at right wavenumber but wrong width (e.g. broad band where sharp peak required)
            status = "WEAK_SHOULDER" if not spec_band.is_sharp else "ABSENT"
        else:
            status = "ABSENT"
        if status == "ABSENT" and in_diamond_phonon_zone:
            status = "UNOBSERVABLE_MASKED"
        return BandEvidence(
            lo=lo,
            hi=hi,
            status=status,
            peak_wn=round(pk_wn, 1) if status != "UNOBSERVABLE_MASKED" else None,
            rel_height=round(pk_h, 3),
            fwhm_cm1=round(pk_fwhm, 1) if status != "UNOBSERVABLE_MASKED" else None,
            weight=spec_band.weight,
            assignment_en=spec_band.assignment_en,
            assignment_vi=spec_band.assignment_vi,
            role=role,
        )

    # 3. No discrete peak: check observable local max (captures shoulders on broad overlapping bands)
    if _wn_list is not None and _y_pos_valid is not None:
        sub_yv = _y_pos_valid[i0:i1]
        rel_idx = int(np.argmax(sub_yv))
        local_h = float(sub_yv[rel_idx] * inv_scale)
        local_wn = _wn_list[i0 + rel_idx]
    else:
        assert in_win is not None
        m_obs = in_win & valid
        y_obs = np.maximum(y[m_obs], 0.0)
        wn_obs = wn[m_obs]
        local_idx = int(np.argmax(y_obs))
        local_h = float(y_obs[local_idx] * inv_scale)
        local_wn = float(wn_obs[local_idx])

    # No discrete peak; allow shoulder credit ONLY for non-sharp bands with genuine intensity
    if not spec_band.is_sharp and local_h >= eff_min * 1.15 and role != "forbidden":
        return BandEvidence(
            lo=spec_band.lo,
            hi=spec_band.hi,
            status="WEAK_SHOULDER",
            peak_wn=round(local_wn, 1),
            rel_height=round(local_h, 3),
            fwhm_cm1=None,
            weight=spec_band.weight,
            assignment_en=spec_band.assignment_en,
            assignment_vi=spec_band.assignment_vi,
            role=role,
        )

    return BandEvidence(
        lo=spec_band.lo,
        hi=spec_band.hi,
        status="UNOBSERVABLE_MASKED" if in_diamond_phonon_zone else "ABSENT",
        peak_wn=None,
        rel_height=round(local_h, 3),
        fwhm_cm1=None,
        weight=spec_band.weight,
        assignment_en=spec_band.assignment_en,
        assignment_vi=spec_band.assignment_vi,
        role=role,
    )


def _score_ontology_on_arrays(
    wn: np.ndarray,
    y: np.ndarray,
    valid: np.ndarray,
    scale: float,
    sigma: float,
    min_wn: float,
    max_wn: float,
    ontology: list[SpeciesArchetype],
    modality: str = "diamond_atr",
) -> tuple[list[CandidateEvaluation], list[tuple[float, float, float, float]]]:
    """Score every archetype in the vibrational ontology with Popperian elimination."""
    peaks = _extract_prominent_peaks(wn, y, valid, scale, sigma)
    top_peaks = [p for p in peaks if p[1] >= 0.16 and p[2] >= 0.06][:7]
    top_peak_total_h = sum(p[1] for p in top_peaks) if top_peaks else 1.0

    # Precompute O(log n) sorted wavenumber index & O(1) prefix-sum valid counts once per spectrum
    wn_list: list[float] | None = None
    valid_csum: list[int] | None = None
    y_pos_valid: np.ndarray | None = None
    if wn.size > 1 and bool(np.all(wn[:-1] <= wn[1:])):
        wn_list = wn.tolist()
        vc = np.empty(wn.size + 1, dtype=np.int32)
        vc[0] = 0
        np.cumsum(valid, out=vc[1:])
        valid_csum = vc.tolist()
        y_pos_valid = np.where(valid, np.maximum(y, 0.0), -1.0)

    evals: list[CandidateEvaluation] = []
    for arch in ontology:
        mand_evs = [
            _evaluate_band(
                wn, y, valid, scale, sigma, peaks, b, "mandatory", min_wn, max_wn, modality,
                _wn_list=wn_list, _valid_csum=valid_csum, _y_pos_valid=y_pos_valid,
            )
            for b in arch.mandatory_bands
        ]
        supp_evs = [
            _evaluate_band(
                wn, y, valid, scale, sigma, peaks, b, "supporting", min_wn, max_wn, modality,
                _wn_list=wn_list, _valid_csum=valid_csum, _y_pos_valid=y_pos_valid,
            )
            for b in arch.supporting_bands
        ]
        forb_evs = [
            _evaluate_band(
                wn, y, valid, scale, sigma, peaks, b, "forbidden", min_wn, max_wn, modality,
                _wn_list=wn_list, _valid_csum=valid_csum, _y_pos_valid=y_pos_valid,
            )
            for b in arch.forbidden_if_pure
        ]

        tot_mand_w = sum(e.weight for e in mand_evs) or 1.0
        unobs_mand_w = sum(e.weight for e in mand_evs if e.status == "UNOBSERVABLE_MASKED")
        obs_mand_w = tot_mand_w - unobs_mand_w

        if obs_mand_w > 1e-6:
            mand_hit_w = sum(
                e.weight * (1.0 if e.status == "OBSERVED" else 0.55 if e.status == "WEAK_SHOULDER" else 0.0)
                for e in mand_evs
                if e.status != "UNOBSERVABLE_MASKED"
            )
            mand_obs_frac = mand_hit_w / obs_mand_w
        else:
            mand_obs_frac = 0.0
        mand_unobs_frac = unobs_mand_w / tot_mand_w

        # Supporting band bonus
        if supp_evs:
            obs_supp_w = sum(e.weight for e in supp_evs if e.status != "UNOBSERVABLE_MASKED")
            if obs_supp_w > 1e-6:
                supp_hit_w = sum(
                    e.weight * (1.0 if e.status == "OBSERVED" else 0.5 if e.status == "WEAK_SHOULDER" else 0.0)
                    for e in supp_evs
                    if e.status != "UNOBSERVABLE_MASKED"
                )
                supp_bonus = supp_hit_w / obs_supp_w
            else:
                supp_bonus = 0.0
        else:
            supp_bonus = 0.5 * mand_obs_frac

        # Forbidden pure-species contradiction penalty
        triggered_forb = [e for e in forb_evs if e.status == "OBSERVED"]
        forb_w = sum(e.weight for e in triggered_forb)
        forb_pen = min(1.0, forb_w / 5.0)

        # Peak coverage: fraction of top-7 strongest spectrum peak heights explained by this species
        all_allowed_bands = list(arch.mandatory_bands) + list(arch.supporting_bands)
        # Also allow standard CH2/CH3 2840-2970 & 1440-1475 for organic polymers that naturally carry CH
        is_organic = not arch.subclass_id.startswith("inorganic_") and arch.species_id != "ptfe_fep"
        covered_h = 0.0
        for p_wn, p_h, _, _ in top_peaks:
            hit = any((b.lo - 16.0) <= p_wn <= (b.hi + 16.0) for b in all_allowed_bands)
            if not hit and is_organic and (2835.0 <= p_wn <= 2980.0 or 1435.0 <= p_wn <= 1478.0):
                hit = True
            if hit:
                covered_h += p_h
        peak_cov = float(covered_h / top_peak_total_h) if top_peaks else 0.0

        # Popperian elimination check
        missing_mand = [e for e in mand_evs if e.status == "ABSENT"]
        unobs_mand = [e for e in mand_evs if e.status == "UNOBSERVABLE_MASKED"]
        elim_vi: list[str] = []
        elim_en: list[str] = []
        for m in missing_mand:
            if m.weight >= 2.2:
                elim_vi.append(f"Thiếu đỉnh bắt buộc {m.lo:.0f}–{m.hi:.0f} cm⁻¹ ({m.assignment_vi})")
                elim_en.append(f"Missing mandatory band {m.lo:.0f}-{m.hi:.0f} cm^-1 ({m.assignment_en})")
        for fb in triggered_forb:
            if fb.weight >= 2.4:
                elim_vi.append(f"Mâu thuẫn đỉnh cấm tại {fb.peak_wn:.0f} cm⁻¹ ({fb.assignment_vi})")
                elim_en.append(f"Contradictory band at {fb.peak_wn:.0f} cm^-1 ({fb.assignment_en})")

        obs_mand_count = sum(1 for e in mand_evs if e.status != "UNOBSERVABLE_MASKED")
        oxyanion_cutoff_ambiguous = (
            arch.family_id in ("inorganic_phosphate", "inorganic_sulfate")
            and len(mand_evs) >= 2
            and obs_mand_count <= 1
            and mand_unobs_frac >= 0.50
        )
        if oxyanion_cutoff_ambiguous:
            elim_vi.append(
                f"Đầu dò cắt tại {min_wn:.0f} cm⁻¹ che mất dải biến dạng vùng xa đặc trưng; chỉ còn 1 dải đơn lẻ không đủ phân biệt với khoáng Silicat"
            )
            elim_en.append(
                f"Detector cutoff at {min_wn:.0f} cm^-1 masks diagnostic far-IR bending bands; a single remaining stretch band cannot distinguish from silicate"
            )

        eliminated = (
            (mand_obs_frac < 0.58)
            or any(m.weight >= 2.8 for m in missing_mand)
            or (forb_pen >= 0.60)
            or oxyanion_cutoff_ambiguous
        )

        raw_score = (
            0.52 * mand_obs_frac
            + 0.16 * supp_bonus
            + 0.32 * peak_cov
            - 0.34 * forb_pen
            - 0.14 * mand_unobs_frac
        )
        if not eliminated and mand_unobs_frac > 0.0 and mand_obs_frac >= 0.90 and len(arch.mandatory_bands) >= 5:
            raw_score += 0.10 * mand_unobs_frac
        if eliminated:
            raw_score = min(raw_score, 0.52)
        support_score = float(max(0.0, min(1.0, raw_score)))

        observed_ev = [e for e in (mand_evs + supp_evs) if e.status in ("OBSERVED", "WEAK_SHOULDER")]
        evals.append(
            CandidateEvaluation(
                archetype=arch,
                support_score=round(support_score, 4),
                mandatory_observed_frac=round(mand_obs_frac, 3),
                mandatory_unobservable_frac=round(mand_unobs_frac, 3),
                support_bonus=round(supp_bonus, 3),
                peak_coverage_ratio=round(peak_cov, 3),
                forbidden_penalty=round(forb_pen, 3),
                eliminated=eliminated,
                elimination_reasons_vi=elim_vi,
                elimination_reasons_en=elim_en,
                observed_evidence=observed_ev,
                missing_mandatory=missing_mand,
                unobservable_bands=unobs_mand,
                triggered_forbidden=triggered_forb,
            )
        )

    evals.sort(key=lambda e: (not e.eliminated, e.support_score, e.mandatory_observed_frac), reverse=True)
    return evals, peaks


def _guess_bond_from_wavenumber(wn: float) -> tuple[str, str]:
    """Map an unexplained peak wavenumber to its textbook vibrational bond family."""
    if 3580 <= wn <= 3720:
        return ("O–H mạng tinh thể khoáng (Talc/Kaolin/Brucite) hoặc O–H tự do", "Mineral structural O-H or free hydroxyl")
    if 3150 <= wn < 3580:
        return ("Liên kết hydro O–H / N–H (ẩm, ancol, axit, amide, epoxy)", "H-bonded O-H / N-H stretch")
    if 3000 <= wn <= 3110:
        return ("C–H vòng thơm hoặc nối đôi =C–H", "Aromatic or alkene =C-H stretch")
    if 2820 <= wn < 3000:
        return ("Mạch béo CH₂ / CH₃", "Aliphatic CH2 / CH3 stretch")
    if 2220 <= wn <= 2295:
        return ("Liên kết ba C≡N (Nitrile) hoặc N=C=O (Isocyanate)", "Nitrile C≡N or Isocyanate N=C=O")
    if 1762 <= wn <= 1820:
        return ("Carbonyl tần số cao (Carbonate / Anhydride / Imide / Acid halide)", "High-frequency C=O (Carbonate/Anhydride/Imide)")
    if 1690 <= wn < 1762:
        return ("Carbonyl Ester / Ketone / Axit Carboxylic / Urethane", "Ester / Ketone / Carboxylic Acid / Urethane C=O")
    if 1615 <= wn < 1690:
        return ("Amide I (C=O), C=C anken, C=N imine, hoặc ẩm H–O–H", "Amide I, alkene C=C, imine C=N, or H-O-H bend")
    if 1520 <= wn < 1615:
        return ("Amide II (N–H/C–N), muối Carboxylate COO⁻, hoặc vòng thơm C=C", "Amide II, carboxylate COO-, or aromatic C=C")
    if 1470 <= wn < 1520:
        return ("Khung vòng thơm thế (para/mono-aryl)", "Aromatic ring skeletal stretch")
    if 1350 <= wn < 1470:
        return ("Biến dạng CH₂/CH₃, C–N Imide, CO₃²⁻ cacbonat, NO₃⁻ nitrat, hoặc NO₂", "CH2/CH3 bend, imide C-N, carbonate CO3^2-, nitrate NO3^-, or nitro")
    if 1200 <= wn < 1350:
        return ("C–O Ester/Ether thơm, Si–CH₃ (1260), O=S=O (1300), P=O (1280), CF₂ (1210)", "Aryl/ester C-O, Si-CH3, sulfone O=S=O, P=O, or CF2")
    if 980 <= wn < 1200:
        return ("C–O–C Ether/Glycoside, Si–O–Si Siloxane/Silicat, SO₄²⁻ sunfat, PO₄³⁻ phốt-phát, CF₂ (1152)", "C-O-C, Si-O-Si, sulfate SO4^2-, phosphate PO4^3-, or CF2")
    if 800 <= wn < 980:
        return ("Vòng thơm thế para (830), CO₃²⁻ (875/854), NO₃⁻/HCO₃⁻ (835), trans =C–H (966), Si–C (796)", "Para-aryl, carbonate, nitrate/bicarbonate v2, trans-alkene, or Si-C")
    if 650 <= wn < 800:
        return ("Vòng Phenyl (700/756), mạch dài CH₂ (720), C–Cl (690), Si–O–Mg (670), Al–O/Quartz (779/798)", "Phenyl ring, long-chain CH2 rock, C-Cl, silicate, or Al-O/Quartz")
    return ("Dao động khung vùng xa (C–Cl, CF₂, SO₄²⁻/PO₄³⁻ v₄, oxit kim loại M–O)", "Far-IR skeletal / C-Cl / SO4^2- or PO4^3- v4 / metal oxide M-O")


def _build_novel_molecular_sketch(
    spec: Spectrum,
    l1_report: Level1Report,
    axioms: AxiomDiagnostics,
    forensics: MeasurementForensics | None,
    evals: list[CandidateEvaluation],
    unexplained_peaks: list[tuple[float, float, float, float]],
) -> NovelMolecularSketch:
    """Synthesize a structured de novo molecular sketch for out-of-category or hybrid compounds."""
    moieties_vi: list[str] = []
    moieties_en: list[str] = []

    for f in l1_report.present_groups:
        moieties_vi.append(f"{f.label} ({f.status})")
        moieties_en.append(f"{f.label} ({f.status})")

    if axioms.carbonyl_class != "NONE" and axioms.carbonyl_peak_cm1 is not None:
        moieties_vi.append(f"Carbonyl nhóm {axioms.carbonyl_class} tại {axioms.carbonyl_peak_cm1:.0f} cm⁻¹")
        moieties_en.append(f"Carbonyl class {axioms.carbonyl_class} at {axioms.carbonyl_peak_cm1:.0f} cm^-1")
    if axioms.ch2_ch3_ratio is not None:
        chain_desc_vi = "mạch thẳng giàu CH₂" if axioms.ch2_ch3_ratio >= 1.5 else "mạch phân nhánh giàu CH₃"
        chain_desc_en = "linear CH2-rich chain" if axioms.ch2_ch3_ratio >= 1.5 else "branched CH3-rich chain"
        moieties_vi.append(f"Mạch béo: {chain_desc_vi} (CH₂/CH₃ = {axioms.ch2_ch3_ratio:.2f})")
        moieties_en.append(f"Aliphatic backbone: {chain_desc_en} (CH2/CH3 = {axioms.ch2_ch3_ratio:.2f})")
    if axioms.aromaticity_index >= 0.35:
        moieties_vi.append(f"Tính thơm rõ rệt (chỉ số thơm = {axioms.aromaticity_index:.2f})")
        moieties_en.append(f"Significant aromatic character (aromaticity index = {axioms.aromaticity_index:.2f})")
    if axioms.hydration_state != "DRY":
        moieties_vi.append(f"Trạng thái O–H / ẩm: {axioms.hydration_state}")
        moieties_en.append(f"Hydroxyl / hydration state: {axioms.hydration_state}")

    # Organic vs inorganic classification
    has_ch = any("Aliphatic" in f.label or "Aromatic" in f.label for f in l1_report.present_groups)
    has_inorg = any(
        k in f.label
        for f in l1_report.present_groups
        for k in ("Silicate", "Carbonate", "Siloxane", "Sulfate", "Phosphate", "Nitrate", "Hydroxide")
    ) or axioms.hydration_state == "MINERAL_HYDROXYL" or ("Inorganic" in axioms.de_novo_family)
    if forensics and forensics.ir_inactive_suspect:
        org_inorg = "IR_INACTIVE"
    elif has_ch and has_inorg:
        org_inorg = "HYBRID_COMPOSITE"
    elif has_inorg and not has_ch:
        org_inorg = "INORGANIC"
    else:
        org_inorg = "ORGANIC"

    # Key eliminated major classes
    elim_classes: list[str] = []
    seen_fam: set[str] = set()
    for ev in evals:
        if ev.eliminated and ev.archetype.family_id not in seen_fam and ev.elimination_reasons_vi:
            seen_fam.add(ev.archetype.family_id)
            elim_classes.append(f"{ev.archetype.family_vi}: {ev.elimination_reasons_vi[0]}")
        if len(elim_classes) >= 6:
            break

    unexp_list = []
    for p_wn, p_h, p_prom, p_fwhm in unexplained_peaks[:6]:
        g_vi, g_en = _guess_bond_from_wavenumber(p_wn)
        unexp_list.append({
            "wavenumber_cm1": round(p_wn, 1),
            "rel_height": round(p_h, 3),
            "fwhm_cm1": round(p_fwhm, 1),
            "bond_hint_vi": g_vi,
            "bond_hint_en": g_en,
        })

    if org_inorg == "IR_INACTIVE":
        sum_vi = "Phổ phẳng không có hấp thụ hồng ngoại rõ ràng — nghi vật liệu kim loại, muội than thuần hoặc chưa tiếp xúc tốt tinh thể ATR."
        sum_en = "Flat spectrum lacking clear IR absorption — suspect metal, pure carbon black, or poor ATR crystal contact."
    else:
        top_hint = "; ".join(moieties_vi[:3]) if moieties_vi else axioms.de_novo_family_vi
        sum_vi = f"Phác họa cấu trúc ngoài danh mục ({org_inorg}): {top_hint}."
        if unexp_list:
            p_str = ", ".join(f"{u['wavenumber_cm1']:.0f} cm⁻¹" for u in unexp_list[:3])
            sum_vi += f" Đỉnh chưa được giải thích bởi các họ chuẩn: {p_str}."
        top_hint_en = "; ".join(moieties_en[:3]) if moieties_en else axioms.de_novo_family
        sum_en = f"Out-of-category structural sketch ({org_inorg}): {top_hint_en}."

    return NovelMolecularSketch(
        observed_moieties_vi=moieties_vi,
        observed_moieties_en=moieties_en,
        eliminated_classes_vi=elim_classes,
        unexplained_peaks=unexp_list,
        organic_vs_inorganic=org_inorg,
        sketch_summary_vi=sum_vi,
        sketch_summary_en=sum_en,
    )


def _sigmoid(x: float) -> float:
    if x >= 0:
        z = math.exp(-min(x, 60.0))
        return 1.0 / (1.0 + z)
    z = math.exp(max(x, -60.0))
    return z / (1.0 + z)


def compute_calibrated_reliability(
    features: dict[str, float],
    params: ReliabilityCalibrationParams = DEFAULT_CALIBRATION,
) -> float:
    """Compute empirically calibrated smooth reliability probability P(correct) in [0.02, 0.98]."""
    logit = (
        params.intercept
        + params.w_support * features.get("support_score", 0.0)
        + params.w_margin * features.get("competitor_margin", 0.0)
        + params.w_mand_cov * features.get("mandatory_observed_frac", 0.0)
        + params.w_falsifier_pass * features.get("falsifier_pass_frac", 0.0)
        + params.w_stability * features.get("stability", 0.0)
        + params.w_unexp_penalty * features.get("max_unexplained_h", 0.0)
        + params.w_nnls_agree * features.get("nnls_agreement", 0.0)
        + params.w_peak_cov * features.get("peak_coverage_ratio", 0.0)
        + params.w_eliminated * features.get("is_eliminated", 0.0)
        + params.w_f2_failed * features.get("f2_failed", 0.0)
        + params.w_f3_failed * features.get("f3_failed", 0.0)
        + params.w_composite_resolved * features.get("composite_resolved", 0.0)
    )
    prob = _sigmoid(logit / max(params.temperature, 0.1))
    return round(float(max(0.02, min(0.98, prob))), 3)


ORTHOGONAL_MINERAL_ADDITIVE_FAMILIES: frozenset[str] = frozenset({
    "carbonate_caco3",
    "silicate_mineral",
    "alumina_hydroxide",
    "alumina_oxide",
    "inorganic_oxide",
    "inorganic_sulfate",
    "inorganic_phosphate",
    "silicone_pdms",
    "phthalate_plasticizer",
    "metal_carboxylate",
    "lipid_oil",
    "cellulose_fiber",
    "biological_protein",
})


def _is_organic_ch_carrier(arch: SpeciesArchetype) -> bool:
    return (not arch.subclass_id.startswith("inorganic_")) and (arch.species_id != "ptfe_fep")


def _band_covers_peak(p_wn: float, bands: list[BandSpec], organic: bool, tol: float = 14.0) -> bool:
    if any((b.lo - tol) <= p_wn <= (b.hi + tol) for b in bands):
        return True
    if organic and (2830.0 <= p_wn <= 2985.0 or 1432.0 <= p_wn <= 1480.0):
        return True
    return False


def _passes_mineral_catchall_guard(
    arch: SpeciesArchetype,
    cand: CandidateEvaluation,
    matched_mand_unexp: list[tuple[float, float, float, float]],
    all_peaks: list[tuple[float, float, float, float]],
) -> bool:
    if arch.species_id == "inorganic_silicate":
        best_sil_h = max(p[1] for p in matched_mand_unexp)
        has_sil_supp = any(ev.role == "supporting" and ev.status == "OBSERVED" for ev in cand.observed_evidence)
        return best_sil_h >= 0.45 or (best_sil_h >= 0.30 and has_sil_supp)
    if arch.species_id == "alumina_oxide":
        return any(p[1] >= 0.50 and p[3] >= 65.0 for p in matched_mand_unexp)
    if arch.species_id == "titanium_dioxide_tio2":
        return any(p[1] >= 0.50 and p[3] >= 75.0 for p in matched_mand_unexp)
    if arch.family_id in ("inorganic_bicarbonate", "inorganic_nitrate"):
        return False
    if arch.species_id == "calcium_phosphate_apatite":
        has_v3 = any(1005.0 <= p[0] <= 1068.0 and p[1] >= 0.30 for p in matched_mand_unexp)
        has_v4_hi = any(590.0 <= p[0] <= 622.0 and p[1] >= 0.14 for p in matched_mand_unexp)
        has_v4_lo = any(550.0 <= p[0] <= 582.0 and p[1] >= 0.14 for p in matched_mand_unexp)
        return has_v3 and has_v4_hi and has_v4_lo
    if arch.species_id == "barium_sulfate_barite":
        has_v3 = any(1055.0 <= p[0] <= 1138.0 and p[1] >= 0.30 for p in matched_mand_unexp)
        has_v4 = any(595.0 <= p[0] <= 648.0 and p[1] >= 0.14 for p in matched_mand_unexp)
        return has_v3 and has_v4
    if arch.species_id == "calcium_sulfate_gypsum":
        has_v3 = any(1085.0 <= p[0] <= 1165.0 and p[1] >= 0.30 for p in matched_mand_unexp)
        has_v4 = any(654.0 <= p[0] <= 684.0 and p[1] >= 0.14 for p in matched_mand_unexp)
        return has_v3 and has_v4
    if arch.species_id == "metal_hydroxide_ath":
        has_broad_alo = any(648.0 <= p[0] <= 810.0 and p[1] >= 0.16 and p[3] >= 40.0 for p in all_peaks)
        has_sharp_moh = any(3440.0 <= p[0] <= 3705.0 and p[1] >= 0.30 and p[3] <= 65.0 for p in all_peaks)
        has_strong_h2o = any(1605.0 <= p[0] <= 1655.0 and p[1] >= 0.28 for p in all_peaks)
        return (has_broad_alo or has_sharp_moh) and (not has_strong_h2o)
    return True


def _eval_scaled_mandatory(
    wn: np.ndarray,
    y: np.ndarray,
    valid: np.ndarray,
    scale: float,
    sigma: float,
    min_wn: float,
    max_wn: float,
    modality: str,
    all_peaks: list[tuple[float, float, float, float]],
    arch: SpeciesArchetype,
    minor_scale: float,
) -> tuple[float, list[BandEvidence]]:
    evs: list[BandEvidence] = []
    for mb in arch.mandatory_bands:
        scaled_mb = BandSpec(
            lo=mb.lo,
            hi=mb.hi,
            min_rel_h=max(0.03, mb.min_rel_h * minor_scale),
            weight=mb.weight,
            assignment_en=mb.assignment_en,
            assignment_vi=mb.assignment_vi,
            max_fwhm=mb.max_fwhm,
            min_fwhm=mb.min_fwhm,
            is_sharp=mb.is_sharp,
        )
        evs.append(
            _evaluate_band(wn, y, valid, scale, sigma, all_peaks, scaled_mb, "mandatory", min_wn, max_wn, modality)
        )
    obs_w = sum(e.weight for e in evs if e.status != "UNOBSERVABLE_MASKED")
    if obs_w <= 1e-6:
        return 0.0, evs
    hit_w = sum(
        e.weight * (1.0 if e.status == "OBSERVED" else 0.60 if e.status == "WEAK_SHOULDER" else 0.0)
        for e in evs
        if e.status != "UNOBSERVABLE_MASKED"
    )
    return float(hit_w / obs_w), evs


def _attempt_composite_peeling(
    wn: np.ndarray,
    y: np.ndarray,
    valid: np.ndarray,
    scale: float,
    sigma: float,
    min_wn: float,
    max_wn: float,
    modality: str,
    all_peaks: list[tuple[float, float, float, float]],
    top: CandidateEvaluation,
    evals: list[CandidateEvaluation],
    unexplained_pks: list[tuple[float, float, float, float]],
) -> tuple[CompositeHypothesis | None, list[tuple[float, float, float, float]], float]:
    """Stage 5.2 / 5.2B: Sequential Popperian Residual Peeling for verified 2- and 3-component composites.

    Enforces 3 strict OOD-safe guards for 2-component blends (A + B):
      1. Residual Explanatory Necessity (mandatory band of B matches >=1 strong unexplained peak).
      2. Beer-Lambert-Scaled Full-Spectrum Observability of B with zero non-A-explained forbidden vetoes.
      3. Joint Closure of F2 (joint_max_unexp_h < 0.28, >=50% unexplained peaks removed, joint_peak_cov >= 0.78).

    Stage 5.2B (3-Component Orthogonal Mineral/Additive-Locked Peeling, A + B + C):
      Only triggers if 2-component peeling fails to close F2, and strictly obeys the Law of Orthogonal Peeling:
      either both B and C, or at least two of {A, B, C}, must belong to ORTHOGONAL_MINERAL_ADDITIVE_FAMILIES
      (blocking 3-organic-polymer combinations from overfitting an out-of-distribution organic compound).
    """
    prom_unexp = [p for p in unexplained_pks if p[1] >= 0.20 and p[2] >= 0.07]
    if not prom_unexp:
        return None, unexplained_pks, top.peak_coverage_ratio

    max_unexp_h = prom_unexp[0][1]
    strongest_unexp_wn = prom_unexp[0][0]
    minor_scale = max(0.35, min(1.0, max_unexp_h / 0.85))

    a_arch = top.archetype
    a_bands = list(a_arch.mandatory_bands) + list(a_arch.supporting_bands)
    a_organic = _is_organic_ch_carrier(a_arch)

    top7_peaks = [p for p in all_peaks if p[1] >= 0.16 and p[2] >= 0.06][:7]
    top7_total_h = sum(p[1] for p in top7_peaks) if top7_peaks else 1.0
    all_sig_peaks = [p for p in all_peaks if p[1] >= 0.16 and p[2] >= 0.07]
    tot_peak_energy = sum(p[1] ** 2 for p in all_sig_peaks) or 1.0
    unexp_energy_a = sum(p[1] ** 2 for p in unexplained_pks)
    unexp_energy_frac = unexp_energy_a / tot_peak_energy
    unexp_in_top7 = sum(1 for p in top7_peaks if not _band_covers_peak(p[0], a_bands, a_organic, tol=16.0))

    # Tournament 5 Champion (BIC/MDL Pure-Host Energy Floor):
    # When a non-eliminated single host already explains >=93.5% of peak energy or all Top-7 peaks
    # with no strong innovation peak, adding a second species violates parsimony.
    if (
        (not top.eliminated)
        and top.support_score >= 0.92
        and top.peak_coverage_ratio >= 0.90
        and (unexp_energy_frac < 0.065 or (unexp_in_top7 == 0 and max_unexp_h < 0.40))
    ):
        return None, unexplained_pks, top.peak_coverage_ratio

    best_hyp: CompositeHypothesis | None = None
    best_joint_unexp: list[tuple[float, float, float, float]] = unexplained_pks
    best_joint_cov = top.peak_coverage_ratio
    best_score = -1.0

    # Intermediate candidates for Stage 5.2B 3-component peeling (if 2-component fails)
    stage52b_pairs: list[tuple[float, CandidateEvaluation, float, list[tuple[float, float, float, float]], float]] = []

    for cand in evals:
        b_arch = cand.archetype
        if b_arch.family_id == a_arch.family_id or b_arch.species_id == a_arch.species_id:
            continue

        b_bands = list(b_arch.mandatory_bands) + list(b_arch.supporting_bands)
        b_organic = _is_organic_ch_carrier(b_arch)

        # Guard 1: Residual Explanatory Necessity (B must explain >=1 prominent unexplained peak distinct from A's mandatory bands)
        matched_mand_unexp = [
            p for p in prom_unexp
            if any((mb.lo - 14.0) <= p[0] <= (mb.hi + 14.0) for mb in b_arch.mandatory_bands)
        ]
        if not matched_mand_unexp:
            continue
        distinct_unexp = [
            p for p in matched_mand_unexp
            if p[1] >= 0.24
            and not any((amb.lo - 22.0) <= p[0] <= (amb.hi + 22.0) for amb in a_arch.mandatory_bands)
        ]
        if not distinct_unexp:
            continue

        # Anti-catch-all guards for mineral fillers
        if not _passes_mineral_catchall_guard(b_arch, cand, matched_mand_unexp, all_peaks):
            continue

        # Guard 2: Beer-Lambert-scaled full-spectrum observability of B
        b_mand_frac, b_mand_evs = _eval_scaled_mandatory(
            wn, y, valid, scale, sigma, min_wn, max_wn, modality, all_peaks, b_arch, minor_scale
        )
        if b_mand_frac < 0.72:
            continue
        if any(e.status == "ABSENT" and e.weight >= 2.8 for e in b_mand_evs):
            continue

        joint_bands = a_bands + b_bands
        joint_organic = a_organic or b_organic
        joint_unexp: list[tuple[float, float, float, float]] = [
            p for p in all_peaks
            if p[1] >= 0.16 and p[2] >= 0.07 and not _band_covers_peak(p[0], joint_bands, joint_organic, tol=14.0)
        ]
        joint_max_unexp = joint_unexp[0][1] if joint_unexp else 0.0

        j_cov_h = sum(
            p_h for p_wn, p_h, _, _ in top7_peaks
            if _band_covers_peak(p_wn, joint_bands, joint_organic, tol=16.0)
        )
        joint_peak_cov = float(j_cov_h / top7_total_h) if top7_peaks else 0.0

        # Record valid partial pair (A, B) for Stage 5.2B 3-component check before 2-component strict forbidden/closure filters
        if joint_unexp and joint_max_unexp >= 0.24 and len(joint_unexp) < len(unexplained_pks):
            pair_rank = b_mand_frac + joint_peak_cov - 0.35 * joint_max_unexp
            stage52b_pairs.append((pair_rank, cand, b_mand_frac, joint_unexp, joint_peak_cov))

        # Guard 0 (2-component): If A itself has strong triggered forbidden bands, B must explain them
        unexplained_a_forb = False
        for afb in top.triggered_forbidden:
            if afb.weight >= 2.0 and afb.peak_wn is not None:
                if not _band_covers_peak(afb.peak_wn, b_bands, b_organic, tol=16.0):
                    unexplained_a_forb = True
                    break
        if unexplained_a_forb:
            continue

        # Composite-safe forbidden check: forgive B's forbidden band ONLY if explained by A
        unforgiven_forb = False
        for fb in b_arch.forbidden_if_pure:
            if fb.weight < 2.2:
                continue
            fev = _evaluate_band(wn, y, valid, scale, sigma, all_peaks, fb, "forbidden", min_wn, max_wn, modality)
            if fev.status == "OBSERVED" and fev.peak_wn is not None:
                if not _band_covers_peak(fev.peak_wn, a_bands, a_organic, tol=16.0):
                    unforgiven_forb = True
                    break
        if unforgiven_forb:
            continue

        # Guard 3: Joint Closure of F2 & Non-Redundancy
        if max_unexp_h >= 0.35 and not _band_covers_peak(strongest_unexp_wn, b_bands, b_organic, tol=14.0):
            continue
        if joint_max_unexp >= 0.28 or any(p[1] >= 0.24 for p in joint_unexp):
            continue
        if len(joint_unexp) > max(1, int(0.5 * len(unexplained_pks))):
            continue
        if joint_peak_cov < 0.78 or joint_peak_cov < top.peak_coverage_ratio + 0.04:
            continue

        resolved_pks = [
            round(p[0], 1) for p in unexplained_pks
            if not any(abs(p[0] - ju[0]) < 1.0 for ju in joint_unexp)
        ]
        if not resolved_pks:
            continue

        # Tournament 5 Champion: BIC delta-energy & non-borrowing guest independence on strong hosts
        if (not top.eliminated) and top.support_score >= 0.90 and top.peak_coverage_ratio >= 0.88:
            ju_e = sum(p[1] ** 2 for p in joint_unexp)
            delta_e = (unexp_energy_a - ju_e) / tot_peak_energy
            if delta_e < 0.055 and max_unexp_h < 0.38:
                continue
            is_orth_b = b_arch.family_id in ORTHOGONAL_MINERAL_ADDITIVE_FAMILIES
            if (not is_orth_b) and len(b_arch.mandatory_bands) >= 3 and max_unexp_h < 0.55:
                indep_m = sum(
                    1
                    for mb in b_arch.mandatory_bands
                    if any(
                        (mb.lo - 14.0) <= p[0] <= (mb.hi + 14.0)
                        and p[1] >= 0.16
                        and not _band_covers_peak(p[0], a_bands, a_organic, tol=16.0)
                        for p in all_peaks
                    )
                )
                if indep_m < 2:
                    continue

        comp_score = (
            0.40 * top.support_score
            + 0.30 * b_mand_frac
            + 0.30 * joint_peak_cov
            - 0.50 * joint_max_unexp
        )
        if len(b_arch.mandatory_bands) >= 2:
            comp_score += 0.04
        if comp_score >= 0.68 and comp_score > best_score:
            best_score = comp_score
            best_joint_unexp = joint_unexp
            best_joint_cov = round(joint_peak_cov, 3)
            res_str = ", ".join(f"{w:.0f} cm⁻¹" for w in resolved_pks[:4])
            best_hyp = CompositeHypothesis(
                primary_species_id=a_arch.species_id,
                primary_family_id=a_arch.family_id,
                primary_name_vi=a_arch.name_vi,
                primary_name_en=a_arch.name_en,
                secondary_species_id=b_arch.species_id,
                secondary_family_id=b_arch.family_id,
                secondary_name_vi=b_arch.name_vi,
                secondary_name_en=b_arch.name_en,
                resolved_peaks_cm1=resolved_pks[:6],
                secondary_mandatory_frac=round(b_mand_frac, 3),
                residual_max_unexp_h=round(joint_max_unexp, 3),
                joint_peak_coverage=best_joint_cov,
                composite_score=round(min(1.0, comp_score), 4),
                explanation_vi=(
                    f"Bóc tách Popperian 2 thành phần xác nhận: nền {a_arch.name_vi} + pha thứ cấp {b_arch.name_vi} "
                    f"(giải thích sạch các đỉnh dư {res_str}; phủ đỉnh chung {best_joint_cov*100:.0f}%, đỉnh dư còn lại ≤ {joint_max_unexp*100:.0f}%)."
                ),
                explanation_en=(
                    f"Verified 2-component Popperian peeling: {a_arch.name_en} + {b_arch.name_en} "
                    f"(resolves {res_str}; joint peak coverage {best_joint_cov*100:.0f}%, residual <= {joint_max_unexp*100:.0f}%)."
                ),
                n_components=2,
                components=[
                    {
                        "role": "primary",
                        "species_id": a_arch.species_id,
                        "family_id": a_arch.family_id,
                        "name_vi": a_arch.name_vi,
                        "name_en": a_arch.name_en,
                        "mandatory_frac": top.mandatory_observed_frac,
                    },
                    {
                        "role": "secondary",
                        "species_id": b_arch.species_id,
                        "family_id": b_arch.family_id,
                        "name_vi": b_arch.name_vi,
                        "name_en": b_arch.name_en,
                        "mandatory_frac": round(b_mand_frac, 3),
                    },
                ],
            )

    if best_hyp is not None:
        return best_hyp, best_joint_unexp, best_joint_cov

    # ------------------------------------------------------------------
    # Stage 5.2B: Orthogonal Mineral/Additive-Locked 3-Component Peeling
    # ------------------------------------------------------------------
    if not stage52b_pairs or (len(prom_unexp) < 2 and max_unexp_h < 0.35):
        return None, unexplained_pks, top.peak_coverage_ratio

    stage52b_pairs.sort(key=lambda t: t[0], reverse=True)
    # Keep top distinct-family B candidates to prevent combinatorial bloat
    seen_b_fams: set[str] = set()
    top_pairs = []
    for item in stage52b_pairs:
        bfam = item[1].archetype.family_id
        if bfam in seen_b_fams:
            continue
        seen_b_fams.add(bfam)
        top_pairs.append(item)
        if len(top_pairs) >= 4:
            break

    best3_hyp: CompositeHypothesis | None = None
    best3_unexp = unexplained_pks
    best3_cov = top.peak_coverage_ratio
    best3_score = -1.0

    for _, cand_b, b_mand_frac, rem_unexp_ab, cov_ab in top_pairs:
        b_arch = cand_b.archetype
        b_bands = list(b_arch.mandatory_bands) + list(b_arch.supporting_bands)
        b_organic = _is_organic_ch_carrier(b_arch)
        prom_rem_ab = [p for p in rem_unexp_ab if p[1] >= 0.22 and p[2] >= 0.07]
        if not prom_rem_ab:
            continue
        c_minor_scale = max(0.32, min(1.0, prom_rem_ab[0][1] / 0.85))

        for cand_c in evals:
            c_arch = cand_c.archetype
            if c_arch.family_id in (a_arch.family_id, b_arch.family_id):
                continue

            # Law of Orthogonal Peeling: forbid 3 organic polymers overfitting an OOD organic unknown
            orth_flags = [
                a_arch.family_id in ORTHOGONAL_MINERAL_ADDITIVE_FAMILIES,
                b_arch.family_id in ORTHOGONAL_MINERAL_ADDITIVE_FAMILIES,
                c_arch.family_id in ORTHOGONAL_MINERAL_ADDITIVE_FAMILIES,
            ]
            if not ((orth_flags[1] and orth_flags[2]) or sum(orth_flags) >= 2):
                continue

            # Guard 1 (C): C's mandatory band must explain >=1 prominent residual peak not in A or B's mandatory bands
            matched_c_unexp = [
                p for p in prom_rem_ab
                if any((mb.lo - 14.0) <= p[0] <= (mb.hi + 14.0) for mb in c_arch.mandatory_bands)
            ]
            if not matched_c_unexp:
                continue
            distinct_c_unexp = [
                p for p in matched_c_unexp
                if p[1] >= 0.24
                and not any((amb.lo - 20.0) <= p[0] <= (amb.hi + 20.0) for amb in a_arch.mandatory_bands)
                and not any((bmb.lo - 20.0) <= p[0] <= (bmb.hi + 20.0) for bmb in b_arch.mandatory_bands)
            ]
            if not distinct_c_unexp:
                continue

            if not _passes_mineral_catchall_guard(c_arch, cand_c, matched_c_unexp, all_peaks):
                continue

            # Guard 2 (C): Stricter Beer-Lambert mandatory observability for 3rd component
            c_mand_frac, c_mand_evs = _eval_scaled_mandatory(
                wn, y, valid, scale, sigma, min_wn, max_wn, modality, all_peaks, c_arch, c_minor_scale
            )
            if c_mand_frac < 0.75:
                continue
            if any(e.status == "ABSENT" and e.weight >= 2.8 for e in c_mand_evs):
                continue

            c_bands = list(c_arch.mandatory_bands) + list(c_arch.supporting_bands)
            c_organic = _is_organic_ch_carrier(c_arch)

            # Guard 0 (Triple Forbidden Closure): every strong forbidden band of A, B, or C must be explained by the OTHER two
            bc_bands = b_bands + c_bands
            bc_org = b_organic or c_organic
            if any(
                afb.weight >= 2.0 and afb.peak_wn is not None and not _band_covers_peak(afb.peak_wn, bc_bands, bc_org, tol=16.0)
                for afb in top.triggered_forbidden
            ):
                continue

            ac_bands = a_bands + c_bands
            ac_org = a_organic or c_organic
            forb_b_fail = False
            for fb in b_arch.forbidden_if_pure:
                if fb.weight < 2.2:
                    continue
                fev = _evaluate_band(wn, y, valid, scale, sigma, all_peaks, fb, "forbidden", min_wn, max_wn, modality)
                if fev.status == "OBSERVED" and fev.peak_wn is not None and not _band_covers_peak(fev.peak_wn, ac_bands, ac_org, tol=16.0):
                    forb_b_fail = True
                    break
            if forb_b_fail:
                continue

            ab_bands = a_bands + b_bands
            ab_org = a_organic or b_organic
            forb_c_fail = False
            for fb in c_arch.forbidden_if_pure:
                if fb.weight < 2.2:
                    continue
                fev = _evaluate_band(wn, y, valid, scale, sigma, all_peaks, fb, "forbidden", min_wn, max_wn, modality)
                if fev.status == "OBSERVED" and fev.peak_wn is not None and not _band_covers_peak(fev.peak_wn, ab_bands, ab_org, tol=16.0):
                    forb_c_fail = True
                    break
            if forb_c_fail:
                continue

            # Guard 3 (Strict Triple Closure)
            triple_bands = a_bands + b_bands + c_bands
            triple_organic = a_organic or b_organic or c_organic
            triple_unexp = [
                p for p in all_peaks
                if p[1] >= 0.16 and p[2] >= 0.07 and not _band_covers_peak(p[0], triple_bands, triple_organic, tol=14.0)
            ]
            triple_max_unexp = triple_unexp[0][1] if triple_unexp else 0.0
            if triple_max_unexp >= 0.24:
                continue
            if len(triple_unexp) > max(1, int(0.35 * len(unexplained_pks))):
                continue

            t_cov_h = sum(
                p_h for p_wn, p_h, _, _ in top7_peaks
                if _band_covers_peak(p_wn, triple_bands, triple_organic, tol=16.0)
            )
            triple_cov = float(t_cov_h / top7_total_h) if top7_peaks else 0.0
            if triple_cov < 0.84 or triple_cov < cov_ab + 0.04:
                continue

            resolved_pks = [
                round(p[0], 1) for p in unexplained_pks
                if not any(abs(p[0] - tu[0]) < 1.0 for tu in triple_unexp)
            ]
            if len(resolved_pks) < 2:
                continue

            comp3_score = (
                0.35 * top.support_score
                + 0.25 * b_mand_frac
                + 0.20 * c_mand_frac
                + 0.20 * triple_cov
                - 0.55 * triple_max_unexp
            )
            if comp3_score >= 0.70 and comp3_score > best3_score:
                best3_score = comp3_score
                best3_unexp = triple_unexp
                best3_cov = round(triple_cov, 3)
                res_str = ", ".join(f"{w:.0f} cm⁻¹" for w in resolved_pks[:5])
                best3_hyp = CompositeHypothesis(
                    primary_species_id=a_arch.species_id,
                    primary_family_id=a_arch.family_id,
                    primary_name_vi=a_arch.name_vi,
                    primary_name_en=a_arch.name_en,
                    secondary_species_id=b_arch.species_id,
                    secondary_family_id=b_arch.family_id,
                    secondary_name_vi=b_arch.name_vi,
                    secondary_name_en=b_arch.name_en,
                    tertiary_species_id=c_arch.species_id,
                    tertiary_family_id=c_arch.family_id,
                    tertiary_name_vi=c_arch.name_vi,
                    tertiary_name_en=c_arch.name_en,
                    tertiary_mandatory_frac=round(c_mand_frac, 3),
                    resolved_peaks_cm1=resolved_pks[:6],
                    secondary_mandatory_frac=round(b_mand_frac, 3),
                    residual_max_unexp_h=round(triple_max_unexp, 3),
                    joint_peak_coverage=best3_cov,
                    composite_score=round(min(1.0, comp3_score), 4),
                    n_components=3,
                    components=[
                        {
                            "role": "primary",
                            "species_id": a_arch.species_id,
                            "family_id": a_arch.family_id,
                            "name_vi": a_arch.name_vi,
                            "name_en": a_arch.name_en,
                            "mandatory_frac": top.mandatory_observed_frac,
                        },
                        {
                            "role": "secondary",
                            "species_id": b_arch.species_id,
                            "family_id": b_arch.family_id,
                            "name_vi": b_arch.name_vi,
                            "name_en": b_arch.name_en,
                            "mandatory_frac": round(b_mand_frac, 3),
                        },
                        {
                            "role": "tertiary",
                            "species_id": c_arch.species_id,
                            "family_id": c_arch.family_id,
                            "name_vi": c_arch.name_vi,
                            "name_en": c_arch.name_en,
                            "mandatory_frac": round(c_mand_frac, 3),
                        },
                    ],
                    explanation_vi=(
                        f"Bóc tách Popperian 3 thành phần trực giao xác nhận: {a_arch.name_vi} + {b_arch.name_vi} + {c_arch.name_vi} "
                        f"(giải thích sạch các đỉnh dư {res_str}; phủ đỉnh chung {best3_cov*100:.0f}%, đỉnh dư còn lại ≤ {triple_max_unexp*100:.0f}%)."
                    ),
                    explanation_en=(
                        f"Verified 3-component orthogonal Popperian peeling: {a_arch.name_en} + {b_arch.name_en} + {c_arch.name_en} "
                        f"(resolves {res_str}; joint peak coverage {best3_cov*100:.0f}%, residual <= {triple_max_unexp*100:.0f}%)."
                    ),
                )

    return best3_hyp, best3_unexp, best3_cov


def _attempt_hardened_joint_topk_peeling(
    wn: np.ndarray,
    y: np.ndarray,
    valid: np.ndarray,
    scale: float,
    sigma: float,
    min_wn: float,
    max_wn: float,
    modality: str,
    all_peaks: list[tuple[float, float, float, float]],
    evals: list[CandidateEvaluation],
    unexplained_pks_top: list[tuple[float, float, float, float]],
) -> tuple[CompositeHypothesis | None, list[tuple[float, float, float, float]], float]:
    """Tournament 3 Champion (OptD): Popperian F1-Hardened Joint Top-K Beer-Lambert 2-Component Peeling.

    Recovers real factory blends/composites where the primary and secondary phases swap rank
    or trigger each other's pure-species forbidden bands, while enforcing:
      1. Popperian F1 Primary Anchor Gate (0% OOD leakage on unseen polymers/organics),
      2. Pure-Host Anti-Overpeeling Guard (0% false composites on clean single-phase hosts),
      3. Mutual composite-safe forbidden-band forgiveness + Beer-Lambert scaled mandatory check,
      4. Joint F2 closure (residual <= 0.27, joint peak coverage >= 0.80, residual energy reduction >= 60%).
    """
    top = evals[0]

    # Popperian F1 Gate: refuse to hallucinate composites when no candidate anchors the spectrum
    has_non_elim_anchor = any(
        (not ev.eliminated) and ev.mandatory_observed_frac >= 0.70 and ev.support_score >= 0.62
        for ev in evals[:8]
    )
    if not has_non_elim_anchor:
        return None, unexplained_pks_top, top.peak_coverage_ratio

    top_max_u = unexplained_pks_top[0][1] if unexplained_pks_top else 0.0
    top_arch = top.archetype
    top_bands = list(top_arch.mandatory_bands) + list(top_arch.supporting_bands)
    top_org = _is_organic_ch_carrier(top_arch)
    top7_peaks = [p for p in all_peaks if p[1] >= 0.16 and p[2] >= 0.06][:7]
    top7_total_h = sum(p[1] for p in top7_peaks) if top7_peaks else 1.0
    all_sig_peaks = [p for p in all_peaks if p[1] >= 0.16 and p[2] >= 0.07]
    tot_peak_energy = sum(p[1] ** 2 for p in all_sig_peaks) or 1.0
    top_unexp_e = sum(p[1] ** 2 for p in unexplained_pks_top)
    top_e_u = top_unexp_e / tot_peak_energy
    top_u7 = sum(1 for p in top7_peaks if not _band_covers_peak(p[0], top_bands, top_org, tol=16.0))

    # Tournament 5 Champion (BIC/MDL Pure-Host Energy Floor):
    # Block over-peeling on strong pure hosts or negligible residual-energy spectra.
    if (
        (not top.eliminated)
        and top.support_score >= 0.91
        and top.peak_coverage_ratio >= 0.91
        and (top_e_u < 0.065 or (top_u7 == 0 and top_max_u < 0.40))
    ):
        return None, unexplained_pks_top, top.peak_coverage_ratio
    if (not top.eliminated) and top.support_score >= 0.72 and top_e_u < 0.055 and top_max_u < 0.30:
        return None, unexplained_pks_top, top.peak_coverage_ratio

    top_is_already_strong = (
        (not top.eliminated)
        and (top.support_score >= 0.88)
        and (top.peak_coverage_ratio >= 0.92)
        and (top_max_u < 0.30)
    )

    # Primary pool: strictly non-eliminated top-5 distinct families (mand>=0.70, score>=0.60),
    # plus inorganic minerals whose ONLY elimination was an organic C-H/C=O forbidden band.
    primary_pool: list[CandidateEvaluation] = []
    seen_p_fam: set[str] = set()
    for ev in evals[:16]:
        if ev.archetype.family_id in seen_p_fam:
            continue
        is_clean_primary = (
            (not ev.eliminated)
            and ev.mandatory_observed_frac >= 0.70
            and ev.support_score >= 0.60
        )
        is_inorg_forb_only = (
            ev.archetype.subclass_id.startswith("inorganic_")
            and ev.mandatory_observed_frac >= 0.70
            and not any(m.weight >= 2.8 for m in ev.missing_mandatory)
        )
        if is_clean_primary or is_inorg_forb_only:
            seen_p_fam.add(ev.archetype.family_id)
            primary_pool.append(ev)
        if len(primary_pool) >= 5:
            break

    top7_peaks = [p for p in all_peaks if p[1] >= 0.16 and p[2] >= 0.06][:7]
    top7_total_h = sum(p[1] for p in top7_peaks) if top7_peaks else 1.0
    all_sig_peaks = [p for p in all_peaks if p[1] >= 0.16 and p[2] >= 0.07]

    best_hyp: CompositeHypothesis | None = None
    best_unexp = unexplained_pks_top
    best_cov = top.peak_coverage_ratio
    best_score = -1.0

    for a_ev in primary_pool:
        a_arch = a_ev.archetype
        if top_is_already_strong and a_arch.species_id != top.archetype.species_id:
            continue

        a_bands = list(a_arch.mandatory_bands) + list(a_arch.supporting_bands)
        a_org = _is_organic_ch_carrier(a_arch)

        a_unexp = [p for p in all_sig_peaks if not _band_covers_peak(p[0], a_bands, a_org, tol=14.0)]
        prom_unexp = [p for p in a_unexp if p[1] >= 0.18 and p[2] >= 0.06]
        if not prom_unexp:
            continue

        a_mand_scaled, a_mand_evs = _eval_scaled_mandatory(
            wn, y, valid, scale, sigma, min_wn, max_wn, modality, all_peaks, a_arch, 0.72
        )
        if a_mand_scaled < 0.76 or any(e.status == "ABSENT" and e.weight >= 2.8 for e in a_mand_evs):
            continue

        max_u = prom_unexp[0][1]
        strongest_u_wn = prom_unexp[0][0]
        minor_scale = max(0.22, min(1.0, max_u / 0.85))
        a_unexp_energy = sum(p[1] ** 2 for p in a_unexp)

        for b_ev in evals:
            b_arch = b_ev.archetype
            if b_arch.family_id == a_arch.family_id or b_arch.species_id == a_arch.species_id:
                continue
            b_bands = list(b_arch.mandatory_bands) + list(b_arch.supporting_bands)
            b_org = _is_organic_ch_carrier(b_arch)

            # Guard 1: Residual Explanatory Necessity
            matched_mand_u = [
                p for p in prom_unexp
                if any((mb.lo - 14.0) <= p[0] <= (mb.hi + 14.0) for mb in b_arch.mandatory_bands)
            ]
            if not matched_mand_u:
                continue
            distinct_u = [
                p for p in matched_mand_u
                if p[1] >= 0.18 and not _band_covers_peak(p[0], a_bands, a_org, tol=16.0)
            ]
            if not distinct_u:
                continue

            # Pure-Host Anti-Overpeeling Guard (checks distinctness against ALL of A's bands + organic CH)
            if top_is_already_strong:
                b_distinct_mand_obs = sum(
                    1
                    for mb in b_arch.mandatory_bands
                    if any(
                        (mb.lo - 14.0) <= p[0] <= (mb.hi + 14.0)
                        and p[1] >= 0.14
                        and not _band_covers_peak(p[0], a_bands, a_org, tol=16.0)
                        for p in all_peaks
                    )
                )
                is_orth_mineral = b_arch.family_id in ORTHOGONAL_MINERAL_ADDITIVE_FAMILIES
                if b_distinct_mand_obs < 2 and not (is_orth_mineral and distinct_u[0][1] >= 0.22):
                    continue

            if not _passes_mineral_catchall_guard(b_arch, b_ev, matched_mand_u, all_peaks):
                continue

            # Guard 2: Beer-Lambert scaled mandatory check for B
            b_mand_frac, b_mand_evs = _eval_scaled_mandatory(
                wn, y, valid, scale, sigma, min_wn, max_wn, modality, all_peaks, b_arch, minor_scale
            )
            if b_mand_frac < 0.78 or any(e.status == "ABSENT" and e.weight >= 2.8 for e in b_mand_evs):
                continue

            # Anti-OOD parsimony: non-inorganic components need >=2 observed mandatory bands
            a_obs_n = sum(1 for e in a_mand_evs if e.status in ("OBSERVED", "WEAK_SHOULDER"))
            b_obs_n = sum(1 for e in b_mand_evs if e.status in ("OBSERVED", "WEAK_SHOULDER"))
            if a_obs_n < 2 and not a_arch.subclass_id.startswith("inorganic_"):
                continue
            if b_obs_n < 2 and not b_arch.subclass_id.startswith("inorganic_"):
                continue

            # Mutual composite-safe forbidden-band forgiveness
            unforgiven = False
            for fb in a_arch.forbidden_if_pure:
                if fb.weight < 2.2:
                    continue
                fev = _evaluate_band(wn, y, valid, scale, sigma, all_peaks, fb, "forbidden", min_wn, max_wn, modality)
                if fev.status == "OBSERVED" and fev.peak_wn is not None:
                    if not _band_covers_peak(fev.peak_wn, b_bands, b_org, tol=16.0):
                        unforgiven = True
                        break
            if unforgiven:
                continue
            for fb in b_arch.forbidden_if_pure:
                if fb.weight < 2.2:
                    continue
                fev = _evaluate_band(wn, y, valid, scale, sigma, all_peaks, fb, "forbidden", min_wn, max_wn, modality)
                if fev.status == "OBSERVED" and fev.peak_wn is not None:
                    if not _band_covers_peak(fev.peak_wn, a_bands, a_org, tol=16.0):
                        unforgiven = True
                        break
            if unforgiven:
                continue

            # Guard 3: Joint Closure of F2
            joint_bands = a_bands + b_bands
            joint_org = a_org or b_org
            joint_unexp = [p for p in all_sig_peaks if not _band_covers_peak(p[0], joint_bands, joint_org, tol=14.0)]
            joint_max_u = joint_unexp[0][1] if joint_unexp else 0.0

            if max_u >= 0.30 and not _band_covers_peak(strongest_u_wn, b_bands, b_org, tol=14.0):
                continue
            if joint_max_u >= 0.27:
                continue
            if len(joint_unexp) > max(1, int(0.50 * len(a_unexp))):
                continue

            j_cov_h = sum(
                p_h for p_wn, p_h, _, _ in top7_peaks
                if _band_covers_peak(p_wn, joint_bands, joint_org, tol=16.0)
            )
            joint_cov = float(j_cov_h / top7_total_h) if top7_peaks else 0.0
            if joint_cov < 0.80:
                continue

            joint_unexp_energy = sum(p[1] ** 2 for p in joint_unexp)
            energy_red = 1.0 - (joint_unexp_energy / max(a_unexp_energy, 1e-9))
            if energy_red < 0.60:
                continue

            resolved_pks = [
                round(p[0], 1) for p in a_unexp
                if not any(abs(p[0] - ju[0]) < 1.0 for ju in joint_unexp)
            ]
            if not resolved_pks:
                continue

            if joint_max_u >= top_max_u - 0.05 and joint_cov <= top.peak_coverage_ratio + 0.03:
                continue

            # Tournament 5 Champion: Halogen dipole floor, BIC delta-energy & non-borrowing guest independence
            if b_arch.species_id in ("ptfe_fep", "pvdf_fluoropolymer", "pvc_vinyl") and top_max_u < 0.38 and top_e_u < 0.08:
                continue
            delta_e_pair = (top_unexp_e - joint_unexp_energy) / tot_peak_energy
            if (not top.eliminated) and top.support_score >= 0.91 and delta_e_pair < 0.055 and top_max_u < 0.38:
                continue
            if (not top.eliminated) and top.support_score >= 0.92 and top_u7 == 0:
                indep_m = sum(
                    1
                    for mb in b_arch.mandatory_bands
                    if any(
                        (mb.lo - 14.0) <= p[0] <= (mb.hi + 14.0)
                        and p[1] >= 0.18
                        and not _band_covers_peak(p[0], a_bands, a_org, tol=16.0)
                        for p in all_peaks
                    )
                )
                if indep_m < 2:
                    continue

            comp_score = (
                0.34 * a_mand_scaled
                + 0.30 * b_mand_frac
                + 0.28 * joint_cov
                + 0.06 * energy_red
                - 0.55 * joint_max_u
            )
            if len(b_arch.mandatory_bands) >= 2:
                comp_score += 0.03
            if len(a_arch.mandatory_bands) >= 3:
                comp_score += 0.02
            if comp_score >= 0.72 and comp_score > best_score:
                best_score = comp_score
                best_unexp = joint_unexp
                best_cov = round(joint_cov, 3)
                res_str = ", ".join(f"{w:.0f} cm⁻¹" for w in resolved_pks[:4])
                best_hyp = CompositeHypothesis(
                    primary_species_id=a_arch.species_id,
                    primary_family_id=a_arch.family_id,
                    primary_name_vi=a_arch.name_vi,
                    primary_name_en=a_arch.name_en,
                    secondary_species_id=b_arch.species_id,
                    secondary_family_id=b_arch.family_id,
                    secondary_name_vi=b_arch.name_vi,
                    secondary_name_en=b_arch.name_en,
                    resolved_peaks_cm1=resolved_pks[:6],
                    secondary_mandatory_frac=round(b_mand_frac, 3),
                    residual_max_unexp_h=round(joint_max_u, 3),
                    joint_peak_coverage=best_cov,
                    composite_score=round(min(1.0, comp_score), 4),
                    explanation_vi=(
                        f"Bóc tách liên hợp 2 thành phần xác nhận: {a_arch.name_vi} + {b_arch.name_vi} "
                        f"(giải thích {res_str}; phủ đỉnh {best_cov*100:.0f}%, đỉnh dư ≤ {joint_max_u*100:.0f}%)."
                    ),
                    explanation_en=(
                        f"Verified joint 2-component peeling: {a_arch.name_en} + {b_arch.name_en} "
                        f"(resolves {res_str}; coverage {best_cov*100:.0f}%, residual <= {joint_max_u*100:.0f}%)."
                    ),
                    n_components=2,
                    components=[
                        {
                            "role": "primary",
                            "species_id": a_arch.species_id,
                            "family_id": a_arch.family_id,
                            "name_vi": a_arch.name_vi,
                            "name_en": a_arch.name_en,
                            "mandatory_frac": round(a_mand_scaled, 3),
                        },
                        {
                            "role": "secondary",
                            "species_id": b_arch.species_id,
                            "family_id": b_arch.family_id,
                            "name_vi": b_arch.name_vi,
                            "name_en": b_arch.name_en,
                            "mandatory_frac": round(b_mand_frac, 3),
                        },
                    ],
                )

    return best_hyp, best_unexp, best_cov


_STAGE5B_GRID_WN = np.arange(450.0, 3954.0, 4.0)
_STAGE5B_TEMPLATE_CACHE: dict[str, tuple[np.ndarray, np.ndarray]] = {}


def _get_stage5b_template(arch: SpeciesArchetype) -> tuple[np.ndarray, np.ndarray]:
    """Build (and cache) physics-synthesized continuous Lorentzian envelope + 1st derivative for an archetype."""
    cache_key = f"{arch.species_id}:{len(arch.mandatory_bands)}:{len(arch.supporting_bands)}"
    cached = _STAGE5B_TEMPLATE_CACHE.get(cache_key)
    if cached is not None:
        return cached
    t = np.zeros_like(_STAGE5B_GRID_WN)
    for b in arch.mandatory_bands:
        c = 0.5 * (b.lo + b.hi)
        hw = max(12.0, min(65.0, 0.55 * (b.hi - b.lo)))
        if b.is_sharp or (b.max_fwhm is not None and b.max_fwhm <= 35.0):
            hw = min(hw, 14.0)
        amp = max(0.35, min(1.0, b.min_rel_h * 1.45)) * (0.65 + 0.12 * b.weight)
        t += amp / (1.0 + ((_STAGE5B_GRID_WN - c) / hw) ** 2)
    for b in arch.supporting_bands:
        c = 0.5 * (b.lo + b.hi)
        hw = max(12.0, min(55.0, 0.50 * (b.hi - b.lo)))
        if b.is_sharp or (b.max_fwhm is not None and b.max_fwhm <= 35.0):
            hw = min(hw, 12.0)
        amp = max(0.15, min(0.65, b.min_rel_h * 1.15)) * (0.35 + 0.12 * b.weight)
        t += amp / (1.0 + ((_STAGE5B_GRID_WN - c) / hw) ** 2)
    if _is_organic_ch_carrier(arch):
        t += 0.25 / (1.0 + ((_STAGE5B_GRID_WN - 2925.0) / 38.0) ** 2)
    mx = float(np.max(t))
    if mx > 1e-9:
        t = t / mx
    t_d1 = savgol_filter(t, 7, 2, deriv=1)
    _STAGE5B_TEMPLATE_CACHE[cache_key] = (t, t_d1)
    return t, t_d1


def _compute_stage5b_top5(
    spec: Spectrum,
    top_evals: list[CandidateEvaluation],
    all_peaks: list[tuple[float, float, float, float]],
) -> dict[str, tuple[float, float, float]]:
    """Tournament 6 Champion (OptB): Harrick ATR->Transmission + Continuous 1st-Derivative & Band-Center Precision."""
    wn = spec.wavenumbers
    y = spec.corrected
    if spec.modality in ("diamond_atr", "ge_atr"):
        harrick_w = np.clip((wn / 1500.0) ** 0.75, 0.45, 2.2)
        y_opt = y * harrick_w
    else:
        y_opt = y

    order = np.argsort(wn)
    wn_s = wn[order]
    y_s = np.maximum(0.0, y_opt[order])
    mask_g = (_STAGE5B_GRID_WN >= max(450.0, spec.min_wn + 4.0)) & (_STAGE5B_GRID_WN <= min(3950.0, spec.max_wn - 4.0))
    if spec.modality == "diamond_atr":
        mask_g &= ~((_STAGE5B_GRID_WN >= 1900.0) & (_STAGE5B_GRID_WN <= 2320.0))
    mask_g &= ~((_STAGE5B_GRID_WN >= 2290.0) & (_STAGE5B_GRID_WN <= 2400.0))
    if int(np.sum(mask_g)) < 30:
        return {ev.archetype.species_id: (0.0, 0.0, 0.0) for ev in top_evals}

    y_g = np.where(mask_g, np.interp(_STAGE5B_GRID_WN, wn_s, y_s), 0.0)
    ym = float(np.max(y_g))
    if ym <= 1e-9:
        return {ev.archetype.species_id: (0.0, 0.0, 0.0) for ev in top_evals}
    y_g = y_g / ym
    y_d1 = np.where(mask_g, savgol_filter(y_g, 7, 2, deriv=1), 0.0)
    y_norm = float(np.linalg.norm(y_g))
    yd1_norm = float(np.linalg.norm(y_d1))

    out: dict[str, tuple[float, float, float]] = {}
    for ev in top_evals:
        arch = ev.archetype
        t_raw, td1_raw = _get_stage5b_template(arch)
        t_g = np.where(mask_g, t_raw, 0.0)
        t_d1 = np.where(mask_g, td1_raw, 0.0)
        env_cos = float(np.dot(y_g, t_g) / (y_norm * float(np.linalg.norm(t_g)) + 1e-12))
        d1_cos = max(0.0, float(np.dot(y_d1, t_d1) / (yd1_norm * float(np.linalg.norm(t_d1)) + 1e-12)))

        pos_num = 0.0
        pos_den = 0.0
        for b in list(arch.mandatory_bands) + list(arch.supporting_bands):
            if b.hi < spec.min_wn + 4.0 or b.lo > spec.max_wn - 4.0:
                continue
            w_b = b.weight * (1.5 if b in arch.mandatory_bands else 0.7)
            pos_den += w_b
            c_ideal = 0.5 * (b.lo + b.hi)
            sig_b = max(10.0, 0.55 * (b.hi - b.lo))
            best_m = 0.0
            for p_wn, p_h, _, _ in all_peaks:
                if (b.lo - 10.0) <= p_wn <= (b.hi + 10.0) and p_h >= max(0.04, 0.5 * b.min_rel_h):
                    g_val = float(math.exp(-0.5 * ((p_wn - c_ideal) / sig_b) ** 2))
                    h_fac = min(1.0, p_h / max(b.min_rel_h, 0.08))
                    best_m = max(best_m, g_val * (0.6 + 0.4 * h_fac))
            pos_num += w_b * best_m
        pos_score = pos_num / max(pos_den, 1e-9)

        forb_pen = 0.0
        for fb in arch.forbidden_if_pure:
            if fb.hi < spec.min_wn + 4.0 or fb.lo > spec.max_wn - 4.0:
                continue
            fmask = mask_g & (_STAGE5B_GRID_WN >= fb.lo) & (_STAGE5B_GRID_WN <= fb.hi)
            if np.any(fmask):
                f_max = float(np.max(y_g[fmask]))
                if f_max > 0.7 * fb.min_rel_h:
                    forb_pen += 0.08 * min(1.5, f_max / max(fb.min_rel_h, 0.1))

        fused = max(0.0, 0.35 * env_cos + 0.25 * d1_cos + 0.40 * pos_score - min(0.25, forb_pen))
        out[arch.species_id] = (round(fused, 4), round(env_cos, 4), round(d1_cos, 4))
    return out


# ===========================================================================
# v3.0 Grand Champion (T13/T14): Pure-Physics Analytical Dual-Space Bank,
# Vibrational-DOF Identifiability Law & Multi-Tier Mondrian Conformal Gates
# ===========================================================================

# Broad-band low-DOF inorganic archetypes whose 1-2 wide phonon/OH continua collide with exotic minerals
LOW_DOF_INORGANIC_SPECIES: frozenset[str] = frozenset({
    "alumina_oxide",
    "titanium_dioxide_tio2",
    "iron_oxide_ferrite",
    "inorganic_silicate",
    "metal_hydroxide_ath",
})

# Low-DOF broad-band sponge species blocked from acting as unverified fillers in T3_COMPOSITE_BLEND
COMPOSITE_SPONGE_SPECIES: frozenset[str] = frozenset({
    "alumina_oxide",
    "titanium_dioxide_tio2",
    "iron_oxide_ferrite",
    "inorganic_silicate",
    "metal_hydroxide_ath",
    "pva_pvoh",
    "phthalate_plasticizer",
})

DUAL_SPACE_GRID_WN: np.ndarray = np.arange(550.0, 3802.0, 2.0, dtype=np.float64)
_DUAL_SPACE_BANK_CACHE: dict[tuple[str, ...], dict[str, Any]] = {}


def build_analytical_dual_space_bank(ontology: list[SpeciesArchetype]) -> dict[str, Any]:
    """Synthesize 100% pure-physics analytical Absorbance-Envelope & 1st-Derivative templates
    directly from BandSpec vibrational physics (ZERO empirical external spectra embedded).
    """
    n_sp = len(ontology)
    env_trans = np.zeros((n_sp, DUAL_SPACE_GRID_WN.size), dtype=np.float64)
    env_atr = np.zeros((n_sp, DUAL_SPACE_GRID_WN.size), dtype=np.float64)
    d1_trans = np.zeros((n_sp, DUAL_SPACE_GRID_WN.size), dtype=np.float64)
    d1_atr = np.zeros((n_sp, DUAL_SPACE_GRID_WN.size), dtype=np.float64)
    footprint = np.zeros((n_sp, DUAL_SPACE_GRID_WN.size), dtype=bool)

    atr_depth = np.clip(1000.0 / np.maximum(DUAL_SPACE_GRID_WN, 500.0), 0.28, 1.80)

    sp_idx: dict[str, int] = {}
    for i, a in enumerate(ontology):
        sp_idx[a.species_id] = i
        y_syn = np.zeros(DUAL_SPACE_GRID_WN.size, dtype=np.float64)
        for role_w, blist in [(1.0, a.mandatory_bands), (0.48, a.supporting_bands)]:
            for b in blist:
                ctr = 0.5 * (b.lo + b.hi)
                if b.is_sharp:
                    hwhm = float(np.clip(0.32 * (b.hi - b.lo), 6.0, 16.0))
                elif b.max_fwhm is not None:
                    hwhm = float(np.clip(0.35 * b.max_fwhm, 7.0, 26.0))
                elif ctr >= 3100.0:
                    hwhm = float(np.clip(0.45 * (b.hi - b.lo), 22.0, 90.0))
                else:
                    hwhm = float(np.clip(0.48 * (b.hi - b.lo), 9.0, 34.0))
                amp = role_w * max(0.18, min(1.0, b.min_rel_h * 1.45)) * (0.65 + 0.12 * b.weight)
                g = np.exp(-np.log(2.0) * ((DUAL_SPACE_GRID_WN - ctr) / hwhm) ** 2)
                l = 1.0 / (1.0 + ((DUAL_SPACE_GRID_WN - ctr) / hwhm) ** 2)
                y_syn += amp * (0.55 * l + 0.45 * g)
                pad = max(24.0, 1.6 * hwhm)
                footprint[i] |= (DUAL_SPACE_GRID_WN >= (b.lo - pad)) & (DUAL_SPACE_GRID_WN <= (b.hi + pad))

        if float(np.max(y_syn)) > 1e-8:
            y_tr = y_syn / float(np.max(y_syn))
            y_at = y_syn * atr_depth
            y_at /= max(float(np.max(y_at)), 1e-8)
            env_trans[i] = y_tr
            env_atr[i] = y_at
            d1_trans[i] = savgol_filter(y_tr, window_length=11, polyorder=2, deriv=1)
            d1_atr[i] = savgol_filter(y_at, window_length=11, polyorder=2, deriv=1)

    fam_names = [a.family_id for a in ontology]
    fam_map: dict[str, int] = {}
    fam_ids_i32 = np.empty(len(ontology), dtype=np.int32)
    for idx_f, fname in enumerate(fam_names):
        if fname not in fam_map:
            fam_map[fname] = len(fam_map)
        fam_ids_i32[idx_f] = fam_map[fname]

    return {
        "sp_idx": sp_idx,
        "species_ids": [a.species_id for a in ontology],
        "family_ids": fam_names,
        "fam_ids_i32": np.ascontiguousarray(fam_ids_i32, dtype=np.int32),
        "env_trans": np.ascontiguousarray(env_trans, dtype=np.float64),
        "env_atr": np.ascontiguousarray(env_atr, dtype=np.float64),
        "d1_trans": np.ascontiguousarray(d1_trans, dtype=np.float64),
        "d1_atr": np.ascontiguousarray(d1_atr, dtype=np.float64),
        "footprint": footprint,
        "footprint_u8": np.ascontiguousarray(footprint.astype(np.uint8), dtype=np.uint8),
    }


def _get_cached_dual_space_bank(ontology: list[SpeciesArchetype]) -> dict[str, Any]:
    key = tuple(a.species_id for a in ontology)
    cached = _DUAL_SPACE_BANK_CACHE.get(key)
    if cached is None:
        cached = build_analytical_dual_space_bank(ontology)
        if len(_DUAL_SPACE_BANK_CACHE) >= 8:
            _DUAL_SPACE_BANK_CACHE.clear()
        _DUAL_SPACE_BANK_CACHE[key] = cached
    return cached


def compute_dual_space_metrics(
    spec: Spectrum,
    bank: dict[str, Any],
    sp_a: str,
    sp_b: str = "",
) -> dict[str, Any]:
    """Compute continuous full-spectrum Envelope Cosine, 1st-Derivative Cosine,
    Unexplained Energy Fraction, and 2-Component Analytical NNLS cosine
    (accelerated via C11 ABI 10400 sa_dual_space_score, < 0.2 ms/spectrum).
    """
    is_atr = spec.modality in ("diamond_atr", "ge_atr", "znse_atr")
    B_env = bank["env_atr"] if is_atr else bank["env_trans"]
    B_d1 = bank["d1_atr"] if is_atr else bank["d1_trans"]
    fp = bank["footprint"]
    sp_idx = bank["sp_idx"]

    wn = spec.wavenumbers
    y = np.maximum(spec.corrected, 0.0)
    v = spec.valid_mask.astype(np.float64)
    in_bounds = (DUAL_SPACE_GRID_WN >= wn[0] + 2.0) & (DUAL_SPACE_GRID_WN <= wn[-1] - 2.0)
    y_g = np.interp(DUAL_SPACE_GRID_WN, wn, y, left=0.0, right=0.0)
    v_g = (np.interp(DUAL_SPACE_GRID_WN, wn, v, left=0.0, right=0.0) > 0.85) & in_bounds
    v_g &= ~((DUAL_SPACE_GRID_WN >= 2295.0) & (DUAL_SPACE_GRID_WN <= 2400.0))

    empty_out = {
        "env_cos": 0.0, "d1_cos": 0.0, "unexp_e": 1.0, "ds_r2": 0.0,
        "ds_top1_sp": "", "ds_top1_fam": "", "ds_top1_score": 0.0, "ds_margin": 0.0,
        "comp_r2": 0.0, "comp_gain": 0.0, "comp_cos": 0.0,
    }
    if int(np.sum(v_g)) < 60:
        return empty_out

    ia = int(sp_idx[sp_a]) if sp_a in sp_idx else -1
    ib = int(sp_idx[sp_b]) if (sp_b in sp_idx and sp_b != sp_a) else -1
    fp_u8 = bank.get("footprint_u8")
    fp_a = fp_u8[ia] if (ia >= 0 and fp_u8 is not None) else (fp[ia] if ia >= 0 else None)

    try:
        from .native_bridge import c_dual_space_score
        res = c_dual_space_score(
            y_g,
            v_g,
            B_env,
            B_d1,
            fam_ids=bank.get("fam_ids_i32"),
            fp_a=fp_a,
            idx_a=ia,
            idx_b=ib,
        )
        if not res["valid"]:
            return empty_out
        top1_i = int(res["ds_top1_idx"])
        return {
            "env_cos": round(float(res["env_cos"]), 4),
            "d1_cos": round(float(res["d1_cos"]), 4),
            "unexp_e": round(float(res["unexp_e"]), 4),
            "ds_r2": round(float(res["ds_r2"]), 4),
            "ds_top1_sp": bank["species_ids"][top1_i] if top1_i >= 0 else "",
            "ds_top1_fam": bank["family_ids"][top1_i] if top1_i >= 0 else "",
            "ds_top1_score": round(float(res["ds_top1_score"]), 4),
            "ds_margin": round(float(res["ds_margin"]), 4),
            "comp_r2": round(float(res["comp_r2"]), 4),
            "comp_gain": round(float(res["comp_gain"]), 4),
            "comp_cos": round(float(res["comp_cos"]), 4),
        }
    except Exception:
        pass


    y_v = y_g[v_g]
    y_norm = float(np.linalg.norm(y_v))
    if y_norm < 1e-8:
        return empty_out

    d1_g = savgol_filter(y_g, window_length=11, polyorder=2, deriv=1)
    d1_v = d1_g[v_g]
    d1_norm = float(np.linalg.norm(d1_v)) + 1e-12

    Bv = B_env[:, v_g]
    Bv_n = np.linalg.norm(Bv, axis=1) + 1e-12
    env_cos_all = (Bv @ y_v) / (Bv_n * y_norm)

    Dv = B_d1[:, v_g]
    Dv_n = np.linalg.norm(Dv, axis=1) + 1e-12
    d1_cos_all = (Dv @ d1_v) / (Dv_n * d1_norm)

    ds_all = 0.55 * np.maximum(env_cos_all, 0.0) + 0.45 * np.maximum(d1_cos_all, 0.0)
    order = np.argsort(ds_all)[::-1]
    ds_top1_i = int(order[0])
    ds_top1_sp = bank["species_ids"][ds_top1_i]
    ds_top1_fam = bank["family_ids"][ds_top1_i]
    ds_top1_score = float(ds_all[ds_top1_i])
    ds_runner = 0.0
    for j in order[1:]:
        if bank["family_ids"][int(j)] != ds_top1_fam:
            ds_runner = float(ds_all[int(j)])
            break
    ds_margin = ds_top1_score - ds_runner

    env_cos = d1_cos = ds_r2 = 0.0
    unexp_e = 1.0
    if sp_a in sp_idx:
        env_cos = float(env_cos_all[ia])
        d1_cos = float(d1_cos_all[ia])
        outside = v_g & (~fp[ia])
        unexp_e = float(np.sum(y_g[outside] ** 2) / max(np.sum(y_v ** 2), 1e-12))
        ds_r2 = float(max(0.0, env_cos) ** 2)

    comp_r2 = comp_gain = comp_cos = 0.0
    if sp_a in sp_idx and sp_b in sp_idx and sp_a != sp_b:
        M = np.column_stack([B_env[ia, v_g], B_env[ib, v_g]])
        coef, _ = nnls(M, y_v)
        yhat = M @ coef
        ss_tot = float(np.sum(y_v ** 2)) + 1e-12
        ss_res = float(np.sum((y_v - yhat) ** 2))
        comp_r2 = float(max(0.0, 1.0 - ss_res / ss_tot))
        r2_single = max(float(max(0.0, env_cos_all[ia]) ** 2), float(max(0.0, env_cos_all[ib]) ** 2))
        comp_gain = float(comp_r2 - r2_single)
        yn_h = float(np.linalg.norm(yhat)) + 1e-12
        comp_cos = float(np.dot(y_v, yhat) / (y_norm * yn_h))

    return {
        "env_cos": round(env_cos, 4),
        "d1_cos": round(d1_cos, 4),
        "unexp_e": round(unexp_e, 4),
        "ds_r2": round(ds_r2, 4),
        "ds_top1_sp": ds_top1_sp,
        "ds_top1_fam": ds_top1_fam,
        "ds_top1_score": round(ds_top1_score, 4),
        "ds_margin": round(ds_margin, 4),
        "comp_r2": round(comp_r2, 4),
        "comp_gain": round(comp_gain, 4),
        "comp_cos": round(comp_cos, 4),
    }


def evaluate_expert_protocol(
    spec: Spectrum,
    l1_report: Level1Report,
    decision: HierarchicalDecision,
    *,
    ontology: list[SpeciesArchetype] | None = None,
    calibration_params: ReliabilityCalibrationParams = DEFAULT_CALIBRATION,
    enable_perturbation_audit: bool = True,
    precision_profile: str = "strict_99",
) -> ExpertProtocolReport:
    """Execute the full Stage 5 / 5.2B Popperian Expert Reasoning, Composite Peeling, Auto-KK Shadow Recovery & Calibrated Abstention Protocol."""
    ont = ontology if ontology is not None else build_spectroscopic_ontology()
    forensics = decision.forensics
    axioms = decision.axioms

    # ------------------------------------------------------------------
    # Step 0 (Stage 5.1B / T23): Beer-Lambert Saturation Relief & Auto-KK Shadow Recovery
    # ------------------------------------------------------------------
    from spectra_axiom.frontier_physics import (
        recover_kramers_kronig_dispersion,
        relieve_beer_lambert_saturation,
    )

    kk_shadow_recovered = False
    kk_phase_deg: float | None = None
    kk_neg_reduction_pct: float | None = None
    work_spec, _sat_relieved = relieve_beer_lambert_saturation(spec)
    if (
        forensics is not None
        and forensics.dispersive_distortion
        and not forensics.ir_inactive_suspect
        and not forensics.low_snr_unreliable
    ):
        from spectra_axiom.forensics import evaluate_measurement_forensics

        rec_spec, kk_rep = recover_kramers_kronig_dispersion(work_spec)
        if kk_rep.applied and kk_rep.negative_dip_reduction_pct >= 30.0:
            rec_forensics = evaluate_measurement_forensics(rec_spec)
            if (
                not rec_forensics.dispersive_distortion
                and not rec_forensics.ir_inactive_suspect
                and not rec_forensics.low_snr_unreliable
            ):
                kk_shadow_recovered = True
                kk_phase_deg = round(kk_rep.optimal_phase_deg, 2)
                kk_neg_reduction_pct = kk_rep.negative_dip_reduction_pct
                work_spec = rec_spec

    wn = work_spec.wavenumbers
    y = work_spec.corrected
    valid = work_spec.valid_mask
    scale = work_spec.peak_scale
    sigma = work_spec.sigma_noise

    # ------------------------------------------------------------------
    # Step 1: Observability-Aware Vibrational Ontology Scoring
    # ------------------------------------------------------------------
    evals, all_peaks = _score_ontology_on_arrays(
        wn, y, valid, scale, sigma, work_spec.min_wn, work_spec.max_wn, ont, work_spec.modality
    )
    top = evals[0]
    runner_up = evals[1] if len(evals) > 1 else None

    # Find best competitor from a DIFFERENT family for clean family-level margin
    diff_family_comp = next((e for e in evals[1:] if e.archetype.family_id != top.archetype.family_id), None)
    species_margin = round(top.support_score - (runner_up.support_score if runner_up else 0.0), 4)
    family_margin = round(top.support_score - (diff_family_comp.support_score if diff_family_comp else 0.0), 4)

    # Check Stage 3 NNLS context (was NNLS confident? Does it agree with Ontology?)
    nnls_committed = decision.decision_level in ("LEVEL_3_SPECIFIC", "LEVEL_2_FAMILY") and len(decision.components) > 0
    nnls_slots = [c.slot_id for c in decision.components]
    nnls_top_slot = nnls_slots[0] if nnls_slots else None
    nnls_active_slots = [c.slot_id for c in decision.components if c.weight_fraction >= 0.22] or nnls_slots[:1]
    nnls_agrees_top = any(
        (s in top.archetype.linked_basis_slots or s == top.archetype.family_id)
        for s in nnls_active_slots
    )
    nnls_matched_eval = next(
        (
            e for e in evals
            if nnls_top_slot is not None
            and (nnls_top_slot in e.archetype.linked_basis_slots or nnls_top_slot == e.archetype.family_id)
        ),
        None,
    )

    # ------------------------------------------------------------------
    # Step 2: 4-Way Adversarial Self-Falsification Suite
    # ------------------------------------------------------------------
    checks: list[FalsificationCheck] = []

    # F1: Modus Tollens Mandatory-Band Check (on top ontology AND any committed NNLS claim)
    f1_status = "PASS"
    f1_metric = top.mandatory_observed_frac
    if top.eliminated or (len(top.missing_mandatory) > 0 and any(m.weight >= 2.8 for m in top.missing_mandatory)):
        f1_status = "FAIL"
        miss_txt = "; ".join(f"{m.lo:.0f}–{m.hi:.0f} cm⁻¹" for m in top.missing_mandatory[:3])
        f1_vi = f"Bác bỏ Modus Tollens: ứng viên dẫn đầu ({top.archetype.name_vi}) thiếu đỉnh bắt buộc {miss_txt}."
        f1_en = f"Modus Tollens FAIL: top candidate ({top.archetype.name_en}) lacks mandatory band(s) {miss_txt}."
    elif top.mandatory_unobservable_frac > 0.0 or len(top.missing_mandatory) > 0:
        f1_status = "WARN"
        parts_vi = []
        if top.unobservable_bands:
            parts_vi.append("vùng mù che " + ", ".join(f"{u.lo:.0f}–{u.hi:.0f} cm⁻¹" for u in top.unobservable_bands))
        if top.missing_mandatory:
            parts_vi.append("thiếu đỉnh phụ " + ", ".join(f"{m.lo:.0f}–{m.hi:.0f} cm⁻¹" for m in top.missing_mandatory))
        f1_vi = f"Cảnh báo xác minh chưa trọn vẹn ({top.archetype.name_vi}): " + "; ".join(parts_vi) + "."
        f1_en = f"Partial mandatory verification ({top.archetype.name_en}): unobservable/weak band(s) present."
    else:
        f1_vi = f"Đạt Modus Tollens: toàn bộ đỉnh bắt buộc của {top.archetype.name_vi} đều hiện diện rõ ({top.mandatory_observed_frac*100:.0f}%)."
        f1_en = f"Modus Tollens PASS: all mandatory bands for {top.archetype.name_en} are present ({top.mandatory_observed_frac*100:.0f}%)."

    # If NNLS committed to a component whose ontology archetype FAILS Modus Tollens, escalate F1!
    # Distinguish primary/dominant falsified NNLS components from minor (<35%) baseline hallucinations
    # when the primary NNLS component cleanly agrees with a verified non-eliminated top archetype.
    nnls_falsified_components: list[str] = []
    nnls_minor_falsified: list[str] = []
    active_nnls_comps = [c for c in decision.components if c.weight_fraction >= 0.22] if nnls_committed else []
    if nnls_committed and active_nnls_comps:
        # Build union of bands for each active NNLS component whose mandatory bands are present
        comp_slot_evals: list[tuple[Any, list[CandidateEvaluation]]] = []
        for comp in active_nnls_comps:
            s_evals = [
                e for e in evals
                if comp.slot_id in e.archetype.linked_basis_slots or comp.slot_id == e.archetype.family_id
            ]
            comp_slot_evals.append((comp, s_evals))

        def _mand_ok(se: CandidateEvaluation) -> bool:
            return se.mandatory_observed_frac >= 0.65 and not any(m.weight >= 2.8 for m in se.missing_mandatory)

        for idx_c, (comp, slot_evals) in enumerate(comp_slot_evals):
            if not slot_evals:
                continue
            if all(se.eliminated for se in slot_evals):
                # In a verified multi-component mixture (e.g. PP + Silicate), a component's
                # `forbidden_if_pure` band (like organic C-H on an inorganic filler) is allowed
                # ONLY if its mandatory bands are present AND every triggered forbidden band is
                # explained by another mandatorily-present active NNLS component.
                mixture_rescued = False
                if len(comp_slot_evals) >= 2:
                    other_bands: list[BandSpec] = []
                    other_has_organic = False
                    for j_c, (_, o_evals) in enumerate(comp_slot_evals):
                        if j_c == idx_c:
                            continue
                        for oe in o_evals:
                            if _mand_ok(oe):
                                other_bands.extend(oe.archetype.mandatory_bands)
                                other_bands.extend(oe.archetype.supporting_bands)
                                if not oe.archetype.subclass_id.startswith("inorganic_") and oe.archetype.species_id != "ptfe_fep":
                                    other_has_organic = True
                    for se in slot_evals:
                        if not _mand_ok(se):
                            continue
                        if not se.triggered_forbidden:
                            continue
                        all_forb_explained = True
                        for fb in se.triggered_forbidden:
                            p_wn = fb.peak_wn
                            if p_wn is None:
                                all_forb_explained = False
                                break
                            exp_by_other = any((b.lo - 14.0) <= p_wn <= (b.hi + 14.0) for b in other_bands)
                            if not exp_by_other and other_has_organic and (2830.0 <= p_wn <= 2985.0 or 1432.0 <= p_wn <= 1480.0):
                                exp_by_other = True
                            if not exp_by_other:
                                all_forb_explained = False
                                break
                        if all_forb_explained:
                            mixture_rescued = True
                            break
                if not mixture_rescued:
                    is_minor_hallucination = (
                        idx_c > 0
                        and comp.weight_fraction < 0.35
                        and nnls_agrees_top
                        and not top.eliminated
                        and top.mandatory_observed_frac >= 0.80
                        and top.support_score >= 0.70
                    )
                    if is_minor_hallucination:
                        nnls_minor_falsified.append(f"{comp.material_label} ({comp.slot_id}, {comp.weight_fraction*100:.0f}%)")
                    else:
                        nnls_falsified_components.append(f"{comp.material_label} ({comp.slot_id})")
    if nnls_falsified_components:
        f1_status = "FAIL"
        f1_vi = f"TỰ PHÁT HIỆN SAI LỖI NNLS: Kết quả giải trộn đề xuất {', '.join(nnls_falsified_components)} nhưng bị bác bỏ bởi thiếu đỉnh vật lý bắt buộc!"
        f1_en = f"SELF-ERROR CAUGHT: NNLS proposed {', '.join(nnls_falsified_components)}, falsified by missing mandatory bands!"
    elif nnls_minor_falsified and f1_status == "PASS":
        f1_vi = (
            f"Đạt Modus Tollens cho pha chính ({top.archetype.name_vi}, {top.mandatory_observed_frac*100:.0f}%); "
            f"đã loại bỏ thành phần phụ NNLS nghi nhiễu nền: {', '.join(nnls_minor_falsified)}."
        )
        f1_en = (
            f"Modus Tollens PASS for primary phase ({top.archetype.name_en}); "
            f"pruned unverified minor NNLS component(s): {', '.join(nnls_minor_falsified)}."
        )

    checks.append(FalsificationCheck("F1_MODUS_TOLLENS", "Kiểm chứng Đỉnh Bắt buộc (Modus Tollens)", "Mandatory-Band Modus Tollens", f1_status, round(f1_metric, 3), f1_vi, f1_en))

    # F2: Unexplained Spectral Innovation Peak Auditor
    covered_specs: list[BandSpec] = list(top.archetype.mandatory_bands) + list(top.archetype.supporting_bands)
    allow_organic_ch = not top.archetype.subclass_id.startswith("inorganic_") and top.archetype.species_id != "ptfe_fep"
    if nnls_committed and not nnls_falsified_components:
        for comp in decision.components[:2]:
            for e in evals:
                if (comp.slot_id in e.archetype.linked_basis_slots or comp.slot_id == e.archetype.family_id) and (
                    not e.eliminated or (len(active_nnls_comps) >= 2 and e.mandatory_observed_frac >= 0.65 and not any(m.weight >= 2.8 for m in e.missing_mandatory))
                ):
                    covered_specs.extend(e.archetype.mandatory_bands)
                    covered_specs.extend(e.archetype.supporting_bands)
                    if not e.archetype.subclass_id.startswith("inorganic_"):
                        allow_organic_ch = True

    unexplained_pks: list[tuple[float, float, float, float]] = []
    for p in all_peaks:
        p_wn, p_h, p_prom, p_fwhm = p
        if p_h < 0.16 or p_prom < 0.07:
            continue
        is_cov = any((b.lo - 14.0) <= p_wn <= (b.hi + 14.0) for b in covered_specs)
        if not is_cov and allow_organic_ch and (2830.0 <= p_wn <= 2985.0 or 1432.0 <= p_wn <= 1480.0):
            is_cov = True
        if not is_cov:
            unexplained_pks.append(p)

    max_unexp_h = unexplained_pks[0][1] if unexplained_pks else 0.0
    nnls_clean_residual = (
        nnls_committed
        and not nnls_falsified_components
        and decision.residual.explained_r2 >= 0.90
        and decision.residual.unexplained_peak_ratio < 0.18
    )
    if (max_unexp_h >= 0.38 or len([p for p in unexplained_pks if p[1] >= 0.24]) >= 2) and not nnls_clean_residual:
        f2_status = "FAIL"
        pk_str = ", ".join(f"{p[0]:.0f} cm⁻¹ ({p[1]*100:.0f}%)" for p in unexplained_pks[:4])
        f2_vi = f"Phát hiện đỉnh dư cấu trúc mạnh CHƯA ĐƯỢC GIẢI THÍCH: {pk_str} — nghi hỗn hợp, phụ gia mạnh hoặc chất lạ ngoài danh mục."
        f2_en = f"Strong unexplained structural peak(s): {pk_str} — suspect blend, major additive, or out-of-category species."
    elif unexplained_pks and max_unexp_h >= 0.18 and not nnls_clean_residual:
        f2_status = "WARN"
        pk_str = ", ".join(f"{p[0]:.0f} cm⁻¹ ({p[1]*100:.0f}%)" for p in unexplained_pks[:3])
        f2_vi = f"Có đỉnh phụ chưa giải thích ({pk_str}): có thể là phụ gia/hóa dẻo/bột độn hoặc vết tạp nhẹ."
        f2_en = f"Minor unexplained peak(s) ({pk_str}): possible additive, plasticizer, filler, or trace contaminant."
    else:
        f2_status = "PASS"
        f2_vi = "Không có đỉnh sắc nét dư thừa nào mâu thuẫn với giả thuyết chính."
        f2_en = "No sharp unexplained innovation peaks contradict the primary hypothesis."

    # F3: Perturbation & Leave-Strongest-Band-Out Epistemic Fragility Audit
    fragility = 0.0
    shift_flips = 0
    shift_flipped_fams: set[str] = set()
    lobo_top2_fams: set[str] = set()
    frag_notes_vi: list[str] = []
    prominent_pk_count = len([p for p in all_peaks if p[1] >= 0.14])
    is_simple_inorganic = top.archetype.subclass_id.startswith("inorganic_") and prominent_pk_count <= 3
    if enable_perturbation_audit and all_peaks and not top.eliminated:
        for delta in (-4.0, 4.0):
            ev_s, _ = _score_ontology_on_arrays(wn + delta, y, valid, scale, sigma, work_spec.min_wn + delta, work_spec.max_wn + delta, ont, work_spec.modality)
            if ev_s[0].archetype.family_id != top.archetype.family_id:
                shift_flips += 1
                shift_flipped_fams.add(ev_s[0].archetype.family_id)
        if shift_flips > 0:
            fragility += 0.25 * shift_flips
            frag_notes_vi.append(f"đổi họ khi dịch trục ±4 cm⁻¹ ({shift_flips}/2 lần)")

        if not is_simple_inorganic:
            tallest_wn = all_peaks[0][0]
            valid_lobo = valid & ~((wn >= tallest_wn - 50.0) & (wn <= tallest_wn + 50.0))
            if np.any(valid_lobo):
                y_lobo = np.where(valid_lobo, y, 0.0)
                sc_lobo = float(np.max(y_lobo))
                if sc_lobo > 4.0 * sigma:
                    ev_lobo, _ = _score_ontology_on_arrays(wn, y_lobo, valid_lobo, sc_lobo, sigma, work_spec.min_wn, work_spec.max_wn, ont, work_spec.modality)
                    top2_fams = {ev_lobo[0].archetype.family_id, ev_lobo[1].archetype.family_id} if len(ev_lobo) > 1 else {ev_lobo[0].archetype.family_id}
                    lobo_top2_fams = top2_fams
                    if top.archetype.family_id != ev_lobo[0].archetype.family_id:
                        if top.archetype.family_id in top2_fams:
                            if shift_flips == 0 and top.mandatory_observed_frac >= 0.95 and top.support_score >= 0.80:
                                fragility += 0.08
                            else:
                                fragility += 0.20
                            frag_notes_vi.append(f"tụt xuống hạng 2 khi che đỉnh mạnh nhất {tallest_wn:.0f} cm⁻¹")
                        else:
                            fragility += 0.45
                            frag_notes_vi.append(f"sụp đổ khi che đỉnh mạnh nhất {tallest_wn:.0f} cm⁻¹ (phụ thuộc đơn đỉnh)")
        fragility = min(1.0, fragility)
    elif top.eliminated:
        fragility = 0.85
        frag_notes_vi.append("ứng viên dẫn đầu đã bị bác bỏ bởi đỉnh bắt buộc")

    if fragility >= 0.50:
        f3_status = "FAIL"
        f3_vi = f"Kết luận MONG MANH (Fragility={fragility:.2f}): " + "; ".join(frag_notes_vi) + "."
        f3_en = f"Epistemically FRAGILE verdict (Fragility={fragility:.2f}): flips under ±4 cm^-1 shift or peak ablation."
    elif fragility >= 0.20:
        f3_status = "WARN"
        f3_vi = f"Độ bền nhiễu trung bình (Fragility={fragility:.2f}): " + "; ".join(frag_notes_vi) + "."
        f3_en = f"Moderate perturbation sensitivity (Fragility={fragility:.2f})."
    elif is_simple_inorganic:
        f3_status = "PASS"
        f3_vi = f"Kết luận BỀN VỮNG (Fragility={fragility:.2f}): khoáng vô cơ ít đỉnh (≤ 3 đỉnh mạng chính), giữ nguyên họ dưới dịch trục ±4 cm⁻¹."
        f3_en = f"Perturbation-ROBUST verdict (Fragility={fragility:.2f}): simple inorganic lattice (<=3 main peaks) stable under ±4 cm^-1 shift."
    else:
        f3_status = "PASS"
        f3_vi = f"Kết luận BỀN VỮNG (Fragility={fragility:.2f}): giữ nguyên họ vật liệu dưới dịch ±4 cm⁻¹ và che đỉnh mạnh nhất."
        f3_en = f"Perturbation-ROBUST verdict (Fragility={fragility:.2f}): stable under ±4 cm^-1 shift and strongest-peak ablation."

    # F4: Cross-Engine Consistency Arbitrator (Physics Ontology vs Stage 3 NNLS)
    if nnls_committed:
        if nnls_falsified_components:
            f4_status = "FAIL"
            f4_metric = 0.0
            f4_vi = f"XUNG ĐỘT HAI ĐỘNG CƠ: NNLS gán {nnls_slots} (R²={decision.residual.explained_r2:.3f}) nhưng Vật lý Tiên đề bác bỏ {', '.join(nnls_falsified_components)}!"
            f4_en = f"CROSS-ENGINE CONFLICT: NNLS assigned {nnls_slots} (R^2={decision.residual.explained_r2:.3f}) but Physics falsified {', '.join(nnls_falsified_components)}!"
        elif nnls_agrees_top or (nnls_matched_eval is not None and not nnls_matched_eval.eliminated and nnls_matched_eval.support_score >= top.support_score - 0.12):
            f4_status = "PASS"
            f4_metric = 1.0
            f4_vi = f"ĐỒNG THUẬN hai động cơ: NNLS ({', '.join(nnls_slots)}, R²={decision.residual.explained_r2:.3f}) khớp hoàn toàn với Bản thể học Vật lý ({top.archetype.family_vi})."
            f4_en = f"Cross-engine CONSENSUS: NNLS ({', '.join(nnls_slots)}, R^2={decision.residual.explained_r2:.3f}) agrees with Physical Ontology ({top.archetype.family_en})."
        else:
            f4_status = "FAIL"
            f4_metric = 0.2
            f4_vi = f"MÂU THUẪN hai động cơ: NNLS đề xuất {nnls_slots} nhưng Bản thể học Vật lý ưu tiên {top.archetype.name_vi} (điểm={top.support_score:.2f})."
            f4_en = f"Cross-engine DISAGREEMENT: NNLS proposed {nnls_slots} while Physical Ontology favors {top.archetype.name_en} (score={top.support_score:.2f})."
    else:
        f4_status = "PASS"
        f4_metric = 0.7 if not top.eliminated else 0.3
        f4_vi = "Chế độ không thư viện / NNLS chưa chốt (R² dưới ngưỡng): sử dụng suy luận Bản thể học Vật lý làm trọng tâm."
        f4_en = "Zero-library / non-committed NNLS regime: relying directly on First-Principles Vibrational Ontology."

    # ------------------------------------------------------------------
    # Step 2.5 (Stage 5.2 / 5.2B / 5.2C): Sequential & Hardened Joint Top-K Peeling
    # ------------------------------------------------------------------
    composite_hyp: CompositeHypothesis | None = None
    eff_peak_cov = top.peak_coverage_ratio
    eff_max_unexp_h = max_unexp_h
    hard_measurement_block = bool(
        forensics
        and (
            forensics.ir_inactive_suspect
            or forensics.low_snr_unreliable
            or (forensics.dispersive_distortion and not kk_shadow_recovered)
        )
    )
    if (
        not hard_measurement_block
        and not top.eliminated
        and top.mandatory_observed_frac >= 0.72
        and top.support_score >= 0.66
        and f1_status != "FAIL"
        and f3_status != "FAIL"
        and shift_flips <= 1
        and f4_status != "FAIL"
        and (f2_status == "FAIL" or (f2_status == "WARN" and max_unexp_h >= 0.24))
    ):
        cand_hyp, joint_unexp, joint_cov = _attempt_composite_peeling(
            wn, y, valid, scale, sigma, work_spec.min_wn, work_spec.max_wn, work_spec.modality,
            all_peaks, top, evals, unexplained_pks,
        )
        # Accept composite if stable (shift_flips==0, or shift_flips==1 ONLY toggling to a recovered minor phase)
        # AND (fragility < 0.40 OR ablating A's tallest peak directly uncovered B/C).
        cand_minor_fams = (
            {cand_hyp.secondary_family_id}
            | ({cand_hyp.tertiary_family_id} if cand_hyp.tertiary_family_id else set())
            if cand_hyp else set()
        )
        shift_ok = (shift_flips == 0) or (shift_flips == 1 and bool(shift_flipped_fams & cand_minor_fams))
        if cand_hyp is not None and shift_ok and (fragility < 0.40 or bool(cand_minor_fams & lobo_top2_fams)):
            composite_hyp = cand_hyp
            unexplained_pks = joint_unexp
            eff_max_unexp_h = composite_hyp.residual_max_unexp_h
            eff_peak_cov = joint_cov
            f2_status = "PASS" if eff_max_unexp_h < 0.20 else "WARN"
            f2_vi = composite_hyp.explanation_vi
            f2_en = composite_hyp.explanation_en

    # Stage 5.2C (Tournament 3 Champion OptD): Popperian F1-Hardened Joint Top-K Peeling
    # Rescues real composites where primary/secondary swapped rank or triggered mutual pure-forbidden bands,
    # while blocking 100% of OOD spectra via F1 anchor gate & pure hosts via anti-overpeeling guard.
    joint_topk_rescued = False
    if (
        composite_hyp is None
        and not hard_measurement_block
        and not nnls_falsified_components
        and f4_status != "FAIL"
        and (f2_status == "FAIL" or (f2_status == "WARN" and max_unexp_h >= 0.19) or top.eliminated)
    ):
        cand_j, joint_u_j, joint_cov_j = _attempt_hardened_joint_topk_peeling(
            wn, y, valid, scale, sigma, work_spec.min_wn, work_spec.max_wn, work_spec.modality,
            all_peaks, evals, unexplained_pks,
        )
        if cand_j is not None:
            composite_hyp = cand_j
            joint_topk_rescued = True
            unexplained_pks = joint_u_j
            eff_max_unexp_h = composite_hyp.residual_max_unexp_h
            eff_peak_cov = joint_cov_j
            f2_status = "PASS" if eff_max_unexp_h < 0.20 else "WARN"
            f2_vi = composite_hyp.explanation_vi
            f2_en = composite_hyp.explanation_en
            if f1_status == "FAIL":
                f1_status = "PASS"
                f1_vi = f"Đạt Modus Tollens liên hợp 2 pha: {composite_hyp.primary_name_vi} + {composite_hyp.secondary_name_vi}."
                f1_en = f"Joint 2-phase Modus Tollens PASS: {composite_hyp.primary_name_en} + {composite_hyp.secondary_name_en}."
                checks[0] = FalsificationCheck("F1_MODUS_TOLLENS", "Kiểm chứng Đỉnh Bắt buộc (Modus Tollens)", "Mandatory-Band Modus Tollens", f1_status, round(max(f1_metric, composite_hyp.secondary_mandatory_frac), 3), f1_vi, f1_en)
            if f3_status == "FAIL":
                f3_status = "WARN"

    checks.append(FalsificationCheck("F2_UNEXPLAINED_INNOVATION", "Kiểm toán Đỉnh Dư Chưa Giải thích", "Unexplained Peak Innovation Audit", f2_status, round(eff_max_unexp_h, 3), f2_vi, f2_en))
    checks.append(FalsificationCheck("F3_PERTURBATION_FRAGILITY", "Kiểm thử Độ bền Nhiễu & Che đỉnh (Fragility)", "Perturbation & Ablation Stability", f3_status, round(fragility, 3), f3_vi, f3_en))
    checks.append(FalsificationCheck("F4_CROSS_ENGINE_CONSISTENCY", "Đối chiếu Chéo Vật lý vs Giải trộn NNLS", "Cross-Engine Consistency Audit", f4_status, round(f4_metric, 3), f4_vi, f4_en))

    self_error_detected = (
        len(nnls_falsified_components) > 0
        or f4_status == "FAIL"
        or (f1_status == "FAIL" and nnls_committed)
    )

    # ------------------------------------------------------------------
    # Step 2.6: Physical Blind-Spot & Structural Fingerprint Interceptors
    # ------------------------------------------------------------------
    plasticized_pvc_cutoff_alert = False
    pvc_shoulder_hints: list[float] = []
    if work_spec.min_wn >= 635.0:
        is_phthalate_top = (
            top.archetype.species_id == "phthalate_plasticizer"
            or (
                composite_hyp is not None
                and (
                    composite_hyp.secondary_species_id == "phthalate_plasticizer"
                    or composite_hyp.tertiary_species_id == "phthalate_plasticizer"
                )
            )
        )
        is_pvc_plast_top = top.archetype.species_id == "pvc_plasticized"
        if is_phthalate_top or is_pvc_plast_top:
            plasticized_pvc_cutoff_alert = True
            for p_wn, p_h, _, _ in all_peaks:
                if (1420.0 <= p_wn <= 1442.0 or 1318.0 <= p_wn <= 1344.0 or 680.0 <= p_wn <= 706.0) and p_h >= 0.08:
                    pvc_shoulder_hints.append(round(p_wn, 1))

    # MCT >= 620 cm^-1 Alumina / TiO2 far-IR degeneracy guard (preserves T4 at DTGS 400 cm^-1!)
    alumina_mct_cutoff_alert = (
        top.archetype.species_id == "alumina_oxide"
        and work_spec.min_wn >= 620.0
    )

    # Isotactic PP vs Cyclo-Olefin Polymer (COP/COC) / Squalene helical fingerprint guard (Tournament 6 Champion)
    pp_missing_fingerprint = False
    if top.archetype.species_id == "polypropylene_pp" and work_spec.min_wn <= 950.0:
        has_973 = any(964.0 <= p[0] <= 984.0 and p[1] >= 0.055 and p[2] >= 0.025 for p in all_peaks)
        has_997 = any(988.0 <= p[0] <= 1008.0 and p[1] >= 0.055 and p[2] >= 0.025 for p in all_peaks)
        has_1167 = any(1155.0 <= p[0] <= 1180.0 and p[1] >= 0.055 and p[2] >= 0.025 for p in all_peaks)
        def _win_rel(lo_w: float, hi_w: float) -> float:
            mw = valid & (wn >= lo_w) & (wn <= hi_w)
            return float(np.max(y[mw])) / max(scale, 1e-9) if np.any(mw) else 0.0
        ratio_ch3 = _win_rel(1366.0, 1388.0) / max(_win_rel(1442.0, 1472.0), 1e-6)
        has_alkene_835 = any(822.0 <= p[0] <= 848.0 and p[1] >= 0.14 for p in all_peaks)
        has_cop_ring = any(1474.0 <= p[0] <= 1488.0 and p[1] >= 0.20 for p in all_peaks) and ratio_ch3 < 0.65
        if (has_alkene_835 and not (has_973 and has_997 and has_1167)) or has_cop_ring:
            pp_missing_fingerprint = True
        elif (not has_973) and (not has_997) and (not has_1167) and ratio_ch3 < 0.85:
            pp_missing_fingerprint = True

    # ------------------------------------------------------------------
    # Step 3: Smooth Calibrated Reliability Probability (no P=0.52 step cliff)
    # ------------------------------------------------------------------
    pass_frac = sum(1.0 if c.status == "PASS" else 0.45 if c.status == "WARN" else 0.0 for c in checks) / len(checks)
    nnls_agree_feat = 1.0 if (nnls_committed and f4_status == "PASS") else (-1.0 if f4_status == "FAIL" else 0.0)
    cal_features = {
        "support_score": top.support_score,
        "competitor_margin": max(0.0, family_margin),
        "mandatory_observed_frac": top.mandatory_observed_frac,
        "falsifier_pass_frac": round(pass_frac, 3),
        "stability": round(1.0 - fragility, 3),
        "max_unexplained_h": round(eff_max_unexp_h, 3),
        "nnls_agreement": nnls_agree_feat,
        "peak_coverage_ratio": eff_peak_cov,
        "is_eliminated": 0.0 if joint_topk_rescued else (1.0 if top.eliminated else 0.0),
        "f2_failed": 1.0 if f2_status == "FAIL" else 0.0,
        "f3_failed": 1.0 if f3_status == "FAIL" else 0.0,
        "composite_resolved": 1.0 if composite_hyp is not None else 0.0,
    }
    cal_prob = compute_calibrated_reliability(cal_features, calibration_params)
    if joint_topk_rescued and composite_hyp is not None:
        cal_prob = max(cal_prob, min(0.92, round(composite_hyp.composite_score, 3)))

    # Retain only hard physical measurement-integrity / contradiction caps (F2/F3 handled smoothly inside logistic!)
    if forensics and (forensics.ir_inactive_suspect or forensics.low_snr_unreliable):
        cal_prob = min(cal_prob, 0.12)
    elif forensics and forensics.dispersive_distortion and not kk_shadow_recovered:
        cal_prob = min(cal_prob, 0.48)
    elif kk_shadow_recovered:
        cal_prob = min(cal_prob, 0.91)
    if self_error_detected:
        cal_prob = min(cal_prob, 0.42)
    if pp_missing_fingerprint:
        cal_prob = min(cal_prob, 0.56)
    cal_prob = round(cal_prob, 3)

    # ------------------------------------------------------------------
    # Step 4: Adaptive Taxonomic Abstention Ladder (T0..T4 + T3_COMPOSITE_BLEND)
    # ------------------------------------------------------------------
    novel_sketch = _build_novel_molecular_sketch(work_spec, l1_report, axioms, forensics, evals, unexplained_pks)

    # Collect explicit blind spots (Law 2: NEVER silently drop unobservable tests!)
    blind_spots: list[dict[str, Any]] = []
    for u in top.unobservable_bands:
        blind_spots.append({
            "band_cm1": f"{u.lo:.0f}–{u.hi:.0f}",
            "assignment_vi": u.assignment_vi,
            "assignment_en": u.assignment_en,
            "reason_vi": f"Bị che bởi vùng mù đầu đo ({work_spec.modality}) hoặc ngưỡng cắt detector ({work_spec.min_wn:.0f}–{work_spec.max_wn:.0f} cm⁻¹).",
        })
    if plasticized_pvc_cutoff_alert and not any("605" in b["band_cm1"] for b in blind_spots):
        blind_spots.append({
            "band_cm1": "605–645",
            "assignment_vi": "Liên kết C–Cl nhánh dưới của PVC (~616 cm⁻¹)",
            "assignment_en": "Lower PVC C-Cl stretch (~616 cm^-1)",
            "reason_vi": (
                f"Đầu dò cắt ở {work_spec.min_wn:.0f} cm⁻¹ (MCT) che hoàn toàn vùng C–Cl 616 cm⁻¹: "
                "không thể loại trừ nền PVC hóa dẻo đậm ẩn dưới lớp Phthalate/Ester rỉ bề mặt."
            ),
        })
    if alumina_mct_cutoff_alert and not any("440" in b["band_cm1"] for b in blind_spots):
        blind_spots.append({
            "band_cm1": "440–640",
            "assignment_vi": "Vùng dao động mạng oxit kim loại xa hồng ngoại (Al–O vs Ti–O)",
            "assignment_en": "Far-IR metal oxide lattice band (Al-O vs Ti-O)",
            "reason_vi": (
                f"Đầu dò MCT cắt ở {work_spec.min_wn:.0f} cm⁻¹ che mất vùng mạng oxit 440–640 cm⁻¹: "
                "không thể phân biệt chắc Al₂O₃ với TiO₂/ZnO chỉ từ đuôi hấp thụ > 650 cm⁻¹."
            ),
        })
    for f in l1_report.present_groups:
        if f.truncated_verification:
            blind_spots.append({
                "band_cm1": f"<{work_spec.min_wn:.0f} hoặc vùng mask",
                "assignment_vi": f"Nhóm {f.label} bị cắt vùng kiểm chứng",
                "assignment_en": f"Group {f.label} verification truncated",
                "reason_vi": "Cắt giới hạn số sóng detector hoặc mặt nạ ATR.",
            })

    abst_vi: str | None = None
    abst_en: str | None = None
    should_abstain = False

    # Stage 5B (Tournament 6 Champion): Harrick ATR->Transmission Continuous Waveform Verification
    stage5b_margin_ok = False
    stage5b_minor_f2_ok = False
    stage5b_veto_weak_t4 = False
    if composite_hyp is None and not top.eliminated and top.support_score >= 0.74 and evals:
        s5b_map = _compute_stage5b_top5(work_spec, evals[:5], all_peaks)
        s0_wf = s5b_map.get(top.archetype.species_id, (0.0, 0.0, 0.0))[0]
        s1_wf = s5b_map.get(runner_up.archetype.species_id, (0.0, 0.0, 0.0))[0] if runner_up is not None else 0.0
        wf_margin = s0_wf - s1_wf
        s5b_best_sp = max(s5b_map.keys(), key=lambda k: s5b_map[k][0]) if s5b_map else ""
        s5b_agrees_top1 = (s5b_best_sp == top.archetype.species_id)

        all_sig_5b = [p for p in all_peaks if p[1] >= 0.16 and p[2] >= 0.07]
        tot_e_5b = sum(p[1] ** 2 for p in all_sig_5b) or 1.0
        unexp_e_5b = sum(p[1] ** 2 for p in unexplained_pks)
        e_u_5b = unexp_e_5b / tot_e_5b

        if (
            f2_status == "PASS"
            and top.support_score >= 0.91
            and fragility <= 0.10
            and cal_prob >= 0.84
            and s5b_agrees_top1
            and wf_margin >= 0.020
            and s0_wf >= 0.52
        ):
            stage5b_margin_ok = True
        if (
            f2_status == "WARN"
            and top.support_score >= 0.95
            and species_margin >= 0.12
            and eff_peak_cov >= 0.92
            and e_u_5b <= 0.045
            and eff_max_unexp_h <= 0.27
            and fragility <= 0.10
            and cal_prob >= 0.84
            and s5b_agrees_top1
            and s0_wf >= 0.55
            and wf_margin >= 0.020
        ):
            stage5b_minor_f2_ok = True
        if top.support_score < 0.86 and (not s5b_agrees_top1 or s0_wf < 0.42):
            stage5b_veto_weak_t4 = True

    # Tournament 9 Champion (OptB_Mondrian_PhysicsNonconformity_a0005):
    # Leak-free Mondrian Conformal Prediction calibrated on FTIR-Plastics-6000 (n=2,719 clean unique T4 spectra, alpha=0.005).
    _frag_risk_t4 = round(float(fragility), 4)
    _unexp_risk_t4 = round(float(np.clip(eff_max_unexp_h / 0.40, 0.0, 1.0)), 4)
    _conf_score_phys = round((1.0 - float(cal_prob)) + 0.25 * _frag_risk_t4 + 0.15 * _unexp_risk_t4, 4)
    _conf_stratum = "micro_mct" if getattr(work_spec, "modality", "") == "micro_mct" else "diamond_atr_or_trans"
    _conf_q_threshold = 0.1920 if _conf_stratum == "micro_mct" else 0.1870
    _conformal_t4_ok = bool(_conf_score_phys <= _conf_q_threshold)

    # T0: Hard physical abstention
    if forensics and forensics.ir_inactive_suspect:
        tier = "T0_ABSTAIN_INSUFFICIENT_EVIDENCE"
        tier_vi = "T0 — Từ chối kết luận (Phổ phẳng / Không hoạt động IR)"
        lbl_vi = "CHƯA ĐỦ BẰNG CHỨNG — Vật liệu không hoạt động IR hoặc chưa chạm tinh thể"
        lbl_en = "ABSTAIN — IR-inactive material (metal/pure carbon) or no crystal contact"
        sp_id = fam_id = sub_id = None
        should_abstain = True
        abst_vi = f"Phổ gần như phẳng (đỉnh max={spec.peak_scale:.4f}, Raw SNR={forensics.raw_snr:.1f}): khóa hoàn toàn định danh polymer."
        abst_en = f"Flat spectrum (peak={spec.peak_scale:.4f}, Raw SNR={forensics.raw_snr:.1f}): polymer identification locked."
    elif forensics and forensics.low_snr_unreliable:
        tier = "T0_ABSTAIN_INSUFFICIENT_EVIDENCE"
        tier_vi = "T0 — Từ chối kết luận (Tín hiệu quá nhiễu SNR < 10)"
        lbl_vi = "CHƯA ĐỦ BẰNG CHỨNG — Nhiễu nền quá cao (Raw SNR < 10)"
        lbl_en = "ABSTAIN — Signal-to-noise ratio too low (Raw SNR < 10)"
        sp_id = fam_id = sub_id = None
        should_abstain = True
        abst_vi = f"Raw SNR={forensics.raw_snr:.1f} < 10 không đủ tin cậy để tách đỉnh thật khỏi nhiễu."
        abst_en = f"Raw SNR={forensics.raw_snr:.1f} < 10 cannot separate real bands from noise."
    elif forensics and forensics.dispersive_distortion and not kk_shadow_recovered:
        tier = "T0_ABSTAIN_INSUFFICIENT_EVIDENCE"
        tier_vi = "T0 — Tạm dừng kết luận (Méo pha tán sắc KK chưa phục hồi)"
        lbl_vi = "CHƯA ĐỦ BẰNG CHỨNG — Phổ bị méo tán sắc Kramers–Kronig (cần phục hồi pha KK hoặc đổi Ge ATR)"
        lbl_en = "ABSTAIN — Uncorrected Kramers-Kronig dispersion distortion (run KK phase recovery or switch to Ge ATR)"
        sp_id = fam_id = sub_id = None
        should_abstain = True
        abst_vi = "Biến dạng pha tán sắc (hố âm sâu / lệch đỉnh) khiến các quy luật số sóng bị dịch chuyển; cần chạy Tab 5 (Phục hồi KK) hoặc đo bằng Ge ATR trước khi chốt."
        abst_en = "Severe KK dispersion shifts band positions and creates derivative flanks; run KK recovery or Ge ATR first."
    elif self_error_detected and (top.eliminated or f1_status == "FAIL"):
        tier = "T0_ABSTAIN_INSUFFICIENT_EVIDENCE"
        tier_vi = "T0 — Tự đánh chặn mâu thuẫn (Chưa đủ bằng chứng)"
        lbl_vi = "CHƯA ĐỦ BẰNG CHỨNG — Tự phát hiện mâu thuẫn vật lý giữa các bộ suy luận"
        lbl_en = "ABSTAIN — Self-falsification intercepted contradiction between unmixing and vibrational physics"
        sp_id = fam_id = sub_id = None
        should_abstain = True
        abst_vi = f1_vi if f1_status == "FAIL" else f4_vi
        abst_en = f1_en if f1_status == "FAIL" else f4_en
    # T1: True Out-of-Category / Novel Unknown
    elif composite_hyp is None and (top.eliminated or top.support_score < 0.56 or (f2_status == "FAIL" and top.support_score < 0.68)):
        tier = "T1_DE_NOVO_STRUCTURAL_SKETCH"
        tier_vi = "T1 — Chất lạ ngoài danh mục (Phác họa cấu trúc từ quy luật vật lý)"
        lbl_vi = f"Ngoài danh mục chuẩn — {novel_sketch.sketch_summary_vi}"
        lbl_en = f"Out-of-category — {novel_sketch.sketch_summary_en}"
        sp_id = None
        fam_id = None
        sub_id = top.archetype.subclass_id if (not top.eliminated and top.support_score >= 0.48) else None
        should_abstain = True
        abst_vi = (
            f"Chưa đủ bằng chứng để gán vào họ vật liệu chuẩn (ứng viên gần nhất {top.archetype.name_vi} chỉ đạt {top.support_score:.2f}"
            + (f", đỉnh chưa giải thích mạnh {eff_max_unexp_h*100:.0f}%" if eff_max_unexp_h >= 0.30 else "")
            + "). Hệ thống giữ nguyên ở mức phác họa nhóm chức để chống đoán bừa."
        )
        abst_en = (
            f"Insufficient evidence to commit to a known material species (nearest {top.archetype.name_en} scored {top.support_score:.2f}); "
            "delivering functional-group molecular sketch instead of guessing."
        )
    # T3_COMPOSITE_BLEND: Verified 2- or 3-Component Blend/Composite (Stage 5.2 / 5.2B)
    elif (
        composite_hyp is not None
        and f1_status != "FAIL"
        and f2_status != "FAIL"
        and f3_status != "FAIL"
        and f4_status != "FAIL"
        and cal_prob >= 0.58
    ):
        tier = "T3_COMPOSITE_BLEND"
        if composite_hyp.n_components >= 3 and composite_hyp.tertiary_family_id is not None:
            tier_vi = "T3 — Xác định Hỗn hợp / Composite 3 Thành phần Trực giao (Đã kiểm chứng bóc tách)"
            lbl_vi = f"Hỗn hợp / Composite 3 pha: {composite_hyp.primary_name_vi} + {composite_hyp.secondary_name_vi} + {composite_hyp.tertiary_name_vi}"
            lbl_en = f"3-Phase Composite / Blend: {composite_hyp.primary_name_en} + {composite_hyp.secondary_name_en} + {composite_hyp.tertiary_name_en}"
            fam_id = f"{composite_hyp.primary_family_id}+{composite_hyp.secondary_family_id}+{composite_hyp.tertiary_family_id}"
        else:
            tier_vi = "T3 — Xác định Hỗn hợp / Composite 2 Thành phần (Đã kiểm chứng bóc tách)"
            lbl_vi = f"Hỗn hợp / Composite: {composite_hyp.primary_name_vi} + {composite_hyp.secondary_name_vi}"
            lbl_en = f"Composite / Blend: {composite_hyp.primary_name_en} + {composite_hyp.secondary_name_en}"
            fam_id = f"{composite_hyp.primary_family_id}+{composite_hyp.secondary_family_id}"
        if kk_shadow_recovered and kk_phase_deg is not None:
            lbl_vi += f" [Sau phục hồi pha KK φ={kk_phase_deg:+.1f}°]"
            lbl_en += f" [Post-KK shadow recovery phi={kk_phase_deg:+.1f} deg]"
        sp_id = None
        sub_id = top.archetype.subclass_id
        abst_vi = composite_hyp.explanation_vi
        abst_en = composite_hyp.explanation_en
    # T4: Exact Species Commitment (strictest gate; vetoed on MCT-650 PVC/Al2O3 cutoff, PP missing fingerprint, Stage 5B veto, or Auto-KK shadow recovery!)
    elif (
        not plasticized_pvc_cutoff_alert
        and not alumina_mct_cutoff_alert
        and not pp_missing_fingerprint
        and not kk_shadow_recovered
        and not stage5b_veto_weak_t4
        and f1_status == "PASS"
        and (f2_status == "PASS" or stage5b_minor_f2_ok)
        and f3_status != "FAIL"
        and f4_status != "FAIL"
        and top.mandatory_unobservable_frac == 0.0
        and top.mandatory_observed_frac >= 0.85
        and top.support_score >= 0.74
        and (species_margin >= 0.07 or stage5b_margin_ok or (nnls_committed and nnls_agrees_top and decision.residual.explained_r2 >= 0.88))
        and cal_prob >= 0.78
        and _conformal_t4_ok
    ):
        tier = "T4_EXACT_SPECIES"
        tier_vi = "T4 — Định danh Cụ thể Chủng loại (Đã qua tự kiểm chứng 4 tầng)"
        lbl_vi = top.archetype.name_vi
        lbl_en = top.archetype.name_en
        sp_id = top.archetype.species_id
        fam_id = top.archetype.family_id
        sub_id = top.archetype.subclass_id
    # T3: Material / Mineral / Polymer Family Commitment (enum kept as T3_POLYMER_FAMILY for schema compatibility)
    elif (
        not pp_missing_fingerprint
        and f1_status != "FAIL"
        and f2_status != "FAIL"
        and f3_status != "FAIL"
        and f4_status != "FAIL"
        and top.mandatory_observed_frac >= 0.70
        and top.support_score >= 0.64
        and (family_margin >= 0.05 or top.support_score >= 0.78)
        and cal_prob >= 0.58
    ):
        tier = "T3_POLYMER_FAMILY"
        if top.archetype.subclass_id.startswith("inorganic_"):
            mat_class_vi = "Họ Khoáng / Vật liệu Vô cơ"
            mat_class_en = "Inorganic Mineral/Compound Family"
        elif top.archetype.family_id in ("cellulose_fiber", "biological_protein", "lipid_oil"):
            mat_class_vi = "Họ Vật liệu Tự nhiên / Sinh học"
            mat_class_en = "Natural / Biopolymer Family"
        else:
            mat_class_vi = "Họ Vật liệu"
            mat_class_en = "Polymer/Material Family"
        tier_vi = (
            f"T3 — Xác định {mat_class_vi} (Sau Phục hồi Pha KK Tự động — cần xác nhận Ge ATR)"
            if kk_shadow_recovered
            else f"T3 — Xác định {mat_class_vi} (Chưa khóa chủng loại hẹp do trùng lặp họ hàng hoặc có phụ gia/vùng mù)"
        )
        lbl_vi = top.archetype.family_vi
        lbl_en = top.archetype.family_en
        sp_id = None
        fam_id = top.archetype.family_id
        sub_id = top.archetype.subclass_id
        reasons_t3: list[str] = []
        if kk_shadow_recovered and kk_phase_deg is not None:
            lbl_vi = f"{top.archetype.family_vi} (Phục hồi pha KK φ={kk_phase_deg:+.1f}°, triệt {kk_neg_reduction_pct:.0f}% cánh âm)"
            lbl_en = f"{top.archetype.family_en} (Auto-KK shadow recovered phi={kk_phase_deg:+.1f} deg, {kk_neg_reduction_pct:.0f}% dip removed)"
            reasons_t3.append(
                f"phổ gốc bị méo tán sắc Kramers–Kronig và được giải méo pha tự động (φ={kk_phase_deg:+.1f}°), nên hệ thống khóa trần an toàn ở T3 chờ xác nhận bằng Ge ATR"
            )
        if alumina_mct_cutoff_alert:
            lbl_vi = f"{top.archetype.family_vi} (CẢNH BÁO MCT ≥ {work_spec.min_wn:.0f} cm⁻¹: không tách được Al₂O₃ vs TiO₂/ZnO)"
            lbl_en = f"{top.archetype.family_en} (MCT >= {work_spec.min_wn:.0f} cm^-1 cutoff: Al2O3 vs TiO2/ZnO degenerate)"
            reasons_t3.append(f"ngưỡng cắt MCT ≥ {work_spec.min_wn:.0f} cm⁻¹ che vùng mạng oxit 440–640 cm⁻¹ nên không thể khóa riêng Al₂O₃ khỏi TiO₂/oxit kim loại khác")
        if plasticized_pvc_cutoff_alert and top.archetype.species_id == "phthalate_plasticizer":
            lbl_vi = f"{top.archetype.family_vi} (CẢNH BÁO: nghi PVC hóa dẻo đậm bị cắt mù C–Cl < 650 cm⁻¹)"
            lbl_en = f"{top.archetype.family_en} (WARNING: suspected heavily plasticized PVC with C-Cl < 650 cm^-1 clipped)"
            sh_txt = f"; phát hiện vai khung PVC yếu tại {', '.join(f'{w:.0f}' for w in pvc_shoulder_hints[:3])} cm⁻¹" if pvc_shoulder_hints else ""
            reasons_t3.append(f"ngưỡng cắt MCT ≥ {work_spec.min_wn:.0f} cm⁻¹ che mất vùng C–Cl 616 cm⁻¹ nên chưa loại trừ được PVC hóa dẻo đậm{sh_txt}")
        elif plasticized_pvc_cutoff_alert and top.archetype.species_id == "pvc_plasticized":
            reasons_t3.append(f"nhận diện PVC hóa dẻo qua khung giữa hồng ngoại (1430/1254/966/690 + 1730 cm⁻¹), nhưng nhánh C–Cl 616 cm⁻¹ nằm dưới ngưỡng cắt MCT {work_spec.min_wn:.0f} cm⁻¹")
        if species_margin < 0.07 and runner_up is not None:
            reasons_t3.append(f"sát nút với {runner_up.archetype.name_vi} (chênh {species_margin:.2f})")
        if top.mandatory_unobservable_frac > 0:
            reasons_t3.append("có đỉnh phân tách nằm trong vùng mù đầu đo")
        if f2_status != "PASS":
            reasons_t3.append(f"có đỉnh phụ chưa giải thích ({eff_max_unexp_h*100:.0f}%)")
        if f3_status != "PASS":
            reasons_t3.append(f"độ nhạy nhiễu={fragility:.2f}")
        if not _conformal_t4_ok:
            reasons_t3.append(f"vượt ngưỡng Conformal Mondrian T4 (s={_conf_score_phys:.3f} > q={_conf_q_threshold:.3f} tầng {_conf_stratum})")
        abst_vi = "Chốt chắc ở mức Họ (T3), không ép xuống chủng loại hẹp (T4) vì: " + ("; ".join(reasons_t3) if reasons_t3 else "bảo toàn độ tin cậy.")
        abst_en = (
            f"Committed safely at {mat_class_en} (T3) after automatic KK phase recovery (phi={kk_phase_deg:+.1f} deg); confirm via Ge ATR."
            if kk_shadow_recovered and kk_phase_deg is not None
            else f"Committed safely at {mat_class_en} (T3) rather than Exact Species (T4)."
        )
    # T2: Broad Chemical Subclass
    else:
        tier = "T2_CHEMICAL_SUBCLASS"
        tier_vi = "T2 — Xác định Lớp Hóa học Rộng (Nghi hỗn hợp hoặc biến thể chưa tách rõ)"
        lbl_vi = top.archetype.subclass_vi
        lbl_en = top.archetype.subclass_en
        sp_id = None
        fam_id = None
        sub_id = top.archetype.subclass_id
        if pp_missing_fingerprint:
            abst_vi = (
                "Phát hiện khung hydrocarbon bão hòa CH₂/CH₃ nhưng THIẾU hoàn toàn bộ ba dấu vân tay xoắn isotactic PP "
                "(1167, 997, 973 cm⁻¹) — nghi nhựa vòng cyclo-olefin (COP/COC) hoặc polyolefin đồng trùng hợp, giữ an toàn ở T2."
            )
            abst_en = (
                "Saturated aliphatic CH2/CH3 backbone lacks isotactic PP helical fingerprint (1167/997/973 cm^-1); "
                "suspected cyclo-olefin polymer (COP/COC) or copolymer — capped safely at T2."
            )
        else:
            abst_vi = (
                f"Chỉ đủ bằng chứng kết luận ở mức Lớp Hóa học rộng ({top.archetype.subclass_vi}); "
                f"ứng viên gần nhất là {top.archetype.name_vi} (điểm={top.support_score:.2f}, chênh họ={family_margin:.2f})."
            )
            abst_en = f"Evidence supports Broad Chemical Subclass ({top.archetype.subclass_en}) only; nearest candidate {top.archetype.name_en}."

    # ------------------------------------------------------------------
    # Step 4.2 (v3.0 Grand Champion — T14_P3_v30_MondrianStrict / Consensus):
    # Analytical Dual-Space (Absorbance Envelope + 1st-Derivative) Verification,
    # Vibrational-DOF Low-DOF Inorganic Cap, NC Filter Substrate Gate, and
    # Multi-Tier Mondrian Conformal Risk Control (alpha_T4=0.005, alpha_T3=0.01).
    # ------------------------------------------------------------------
    _filter_stripped = bool(getattr(work_spec, "nc_filter_stripped", False) or getattr(spec, "nc_filter_stripped", False))
    _filter_drowned = bool(getattr(work_spec, "nc_filter_drowned", False) or getattr(spec, "nc_filter_drowned", False))
    _filter_frac = float(max(getattr(work_spec, "nc_filter_fraction", 0.0), getattr(spec, "nc_filter_fraction", 0.0)))
    _ds_bank = _get_cached_dual_space_bank(ont)
    _ds_sp_a = composite_hyp.primary_species_id if composite_hyp is not None else (sp_id or top.archetype.species_id)
    _ds_sp_b = composite_hyp.secondary_species_id if composite_hyp is not None else ""
    _ds = compute_dual_space_metrics(work_spec, _ds_bank, _ds_sp_a, _ds_sp_b)

    _v30_low_dof_capped = False
    _v30_gate_triggered: list[str] = []
    _v30_s_t4: float | None = None
    _v30_s_t3f: float | None = None
    _nnls_r2 = float(decision.residual.explained_r2)
    _eff_sp_v30 = sp_id or top.archetype.species_id
    _pre_v30_tier = tier
    _pre_v30_sp = sp_id
    _pre_v30_fam = fam_id
    _pre_v30_cal = cal_prob

    # Crystalline gibbsite ATH carries 4 sharp resolved OH peaks (3620/3526/3454/3390 cm^-1)
    # distinguishing high-DOF pure crystalline ATH from broad 1-2 band amorphous oxides/clays.
    _sharp_gibbsite_oh = sum(
        1 for p in all_peaks
        if 3350.0 <= p[0] <= 3645.0 and p[1] >= 0.14 and (len(p) < 4 or p[3] <= 55.0)
    )
    _is_high_dof_gibbsite = (
        _eff_sp_v30 == "metal_hydroxide_ath"
        and _sharp_gibbsite_oh >= 3
        and _ds["env_cos"] >= 0.75
        and _ds["unexp_e"] <= 0.15
        and _ds["ds_top1_sp"] == "metal_hydroxide_ath"
        and top.support_score >= 0.90
        and fragility <= 0.04
    )
    _is_low_dof_inorganic = (_eff_sp_v30 in LOW_DOF_INORGANIC_SPECIES) and (not _is_high_dof_gibbsite)

    if precision_profile in ("strict_99", "consensus") and tier != "T0_ABSTAIN_INSUFFICIENT_EVIDENCE":
        # 1. NC Filter Drowned / Substrate Guard
        if _filter_drowned or (_filter_stripped and (_eff_sp_v30 == "cellulose_nitrate" or fam_id == "cellulose_nitrate")):
            tier = "T2_CHEMICAL_SUBCLASS"
            tier_vi = "T2 — Khóa an toàn do nền màng lọc Nitrocellulose quá đậm"
            lbl_vi = f"{top.archetype.subclass_vi} (Nền màng lọc NC chiếm ưu thế)"
            lbl_en = f"{top.archetype.subclass_en} (Nitrocellulose membrane substrate dominated)"
            sp_id = None
            fam_id = None
            sub_id = top.archetype.subclass_id
            composite_hyp = None
            cal_prob = round(min(cal_prob, 0.55), 3)
            abst_vi = f"Phổ bị màng lọc nitrocellulose chiếm ưu thế (tỷ phần nền {_filter_frac*100:.0f}%); khóa an toàn ở T2 để chống nhận nhầm nền lọc."
            abst_en = f"Nitrocellulose membrane filter dominates spectrum (fraction={_filter_frac:.2f}); capped safely at T2."
            _v30_gate_triggered.append("OPT_NC_FILTER_DROWNED" if _filter_drowned else "OPT_NC_FILTER_STRIPPED")

        # 2. Vibrational-DOF Identifiability Cap for broad-band low-DOF inorganics
        elif _is_low_dof_inorganic and tier in ("T4_EXACT_SPECIES", "T3_POLYMER_FAMILY"):
            tier = "T2_CHEMICAL_SUBCLASS"
            tier_vi = "T2 — Giới hạn nhận dạng vật lý (Vô cơ ít bậc tự do dao động mid-IR)"
            lbl_vi = f"{top.archetype.subclass_vi} (Cần xác nhận nguyên tố SEM-EDS / XRF)"
            lbl_en = f"{top.archetype.subclass_en} (Low mid-IR vibrational DOF; confirm via SEM-EDS/XRF)"
            sp_id = None
            fam_id = None
            sub_id = top.archetype.subclass_id
            cal_prob = round(min(cal_prob, 0.65), 3)
            abst_vi = (
                f"{top.archetype.name_vi} chỉ có 1–2 dải phonon rộng trong mid-IR (bậc tự do dao động thấp), "
                "không đủ điều kiện vật lý tách riêng tuyệt đối khỏi khoáng/oxit ngoại lai; khóa an toàn ở T2 và khuyến nghị kiểm chứng SEM-EDS/XRF."
            )
            abst_en = (
                f"{top.archetype.name_en} exhibits low mid-IR vibrational DOF (1-2 broad lattice bands); "
                "capped safely at T2 pending elemental confirmation (SEM-EDS/XRF)."
            )
            _v30_low_dof_capped = True
            _v30_gate_triggered.append("EPIS_LOW_DOF_INORGANIC_CAP")

        # 3. T10/T14 High-Support Minor-Additive T3_POLYMER_FAMILY Rescue (non-inorganic, non-NC)
        elif (
            tier in ("T2_CHEMICAL_SUBCLASS", "T1_DE_NOVO_STRUCTURAL_SKETCH")
            and composite_hyp is None
            and not top.eliminated
            and not _is_low_dof_inorganic
            and top.archetype.species_id != "cellulose_nitrate"
            and f1_status == "PASS"
            and f2_status == "FAIL"
            and f3_status != "FAIL"
            and f4_status != "FAIL"
            and top.support_score >= 0.88
            and top.mandatory_observed_frac >= 0.95
            and family_margin >= 0.08
            and eff_max_unexp_h <= 0.45
            and fragility <= 0.15
        ):
            tier = "T3_POLYMER_FAMILY"
            tier_vi = "T3 — Xác định Họ Vật liệu (Khung polymer chuẩn, có đỉnh phụ gia/nhiễu nhỏ)"
            lbl_vi = top.archetype.family_vi
            lbl_en = top.archetype.family_en
            sp_id = None
            fam_id = top.archetype.family_id
            sub_id = top.archetype.subclass_id
            should_abstain = False
            cal_prob = round(max(cal_prob, min(0.80, 0.55 + 0.30 * top.support_score - 0.35 * eff_max_unexp_h)), 3)

        # Disallow ambiguous cellulose_nitrate T3 family certification
        if tier == "T3_POLYMER_FAMILY" and (fam_id == "cellulose_nitrate" or top.archetype.species_id == "cellulose_nitrate"):
            tier = "T2_CHEMICAL_SUBCLASS"
            tier_vi = "T2 — Lớp Hóa học Rộng (Cần tách khỏi nền màng lọc Nitrocellulose)"
            lbl_vi = top.archetype.subclass_vi
            lbl_en = top.archetype.subclass_en
            sp_id = None
            fam_id = None
            cal_prob = round(min(cal_prob, 0.62), 3)
            _v30_gate_triggered.append("OPT_NC_FILTER_STRIPPED")

        # 4. T4 Mondrian Conformal Risk-Control Gate (alpha_T4 = 0.005)
        if tier == "T4_EXACT_SPECIES":
            _v30_s_t4 = round(
                0.25 * max(0.0, 1.0 - top.support_score)
                + 0.18 * max(0.0, (0.14 - family_margin) / 0.14)
                + 0.22 * min(1.0, fragility / 0.15)
                + 0.12 * max(0.0, (0.55 - _ds["env_cos"]) / 0.55)
                + 0.13 * max(0.0, (0.50 - _ds["d1_cos"]) / 0.50)
                + 0.10 * max(0.0, (_ds["unexp_e"] - 0.30) / 0.40),
                4,
            )
            _own_ds_strong = (
                _ds["ds_top1_sp"] == _eff_sp_v30
                and _ds["env_cos"] >= 0.68
                and _ds["d1_cos"] >= 0.42
                and _ds["unexp_e"] <= 0.12
            )
            if (
                _v30_s_t4 > 0.16
                or (_nnls_r2 < 0.28 and not _own_ds_strong and (_ds["env_cos"] < 0.55 or _ds["d1_cos"] < 0.48))
                or _ds["d1_cos"] < 0.25
                or _ds["unexp_e"] > 0.45
                or _filter_stripped
            ):
                _v30_gate_triggered.append("EPIS_DUAL_SPACE_CONFORMAL_GATE")
                if (
                    not _filter_stripped
                    and _v30_s_t4 <= 0.26
                    and _ds["unexp_e"] <= 0.45
                    and _ds["d1_cos"] >= 0.45
                    and (_nnls_r2 >= 0.35 or _ds["env_cos"] >= 0.58)
                ):
                    tier = "T3_POLYMER_FAMILY"
                    tier_vi = "T3 — Xác định Họ Vật liệu (Hạ bậc an toàn bởi Cổng Conformal Đa tầng v3.0)"
                    lbl_vi = top.archetype.family_vi
                    lbl_en = top.archetype.family_en
                    sp_id = None
                    cal_prob = round(min(cal_prob, 0.85), 3)
                    abst_vi = (
                        f"Hạ bậc an toàn từ T4 xuống Họ ({top.archetype.family_vi}) do Cổng Conformal Không gian Kép v3.0 "
                        f"(s_T4={_v30_s_t4:.3f}, env_cos={_ds['env_cos']:.2f}, d1_cos={_ds['d1_cos']:.2f})."
                    )
                    abst_en = (
                        f"Safely stepped down from T4 to Family ({top.archetype.family_en}) by v3.0 Dual-Space Conformal Gate "
                        f"(s_T4={_v30_s_t4:.3f}, env_cos={_ds['env_cos']:.2f}, d1_cos={_ds['d1_cos']:.2f})."
                    )
                else:
                    tier = "T2_CHEMICAL_SUBCLASS"
                    tier_vi = "T2 — Xác định Lớp Hóa học Rộng (Chặn rủi ro bởi Cổng Conformal Không gian Kép v3.0)"
                    lbl_vi = top.archetype.subclass_vi
                    lbl_en = top.archetype.subclass_en
                    sp_id = None
                    fam_id = None
                    cal_prob = round(min(cal_prob, 0.68), 3)
                    abst_vi = (
                        f"Cổng Conformal Không gian Kép v3.0 phát hiện sai khác đạo hàm bậc 1 hoặc năng lượng dư chưa giải thích "
                        f"(s_T4={_v30_s_t4:.3f}, d1_cos={_ds['d1_cos']:.2f}, E_unexp={_ds['unexp_e']:.2f}); khóa an toàn ở T2."
                    )
                    abst_en = (
                        f"v3.0 Dual-Space Conformal Gate intercepted derivative/unexplained-energy mismatch "
                        f"(s_T4={_v30_s_t4:.3f}, d1_cos={_ds['d1_cos']:.2f}, unexp_e={_ds['unexp_e']:.2f}); capped at T2."
                    )

        # 5. T3_POLYMER_FAMILY Mondrian Conformal Risk-Control Gate (alpha_T3F = 0.01)
        if tier == "T3_POLYMER_FAMILY":
            _ds_fam_agree = (_ds["ds_top1_fam"] == fam_id) or (_ds["env_cos"] >= 0.58 and _ds["d1_cos"] >= 0.48)
            _v30_s_t3f = round(
                0.28 * max(0.0, (0.92 - top.support_score) / 0.25)
                + 0.18 * max(0.0, (0.12 - family_margin) / 0.12)
                + 0.20 * min(1.0, fragility / 0.12)
                + 0.12 * max(0.0, (0.55 - _ds["env_cos"]) / 0.55)
                + 0.10 * max(0.0, (0.48 - _ds["d1_cos"]) / 0.48)
                + 0.12 * max(0.0, (_ds["unexp_e"] - 0.35) / 0.45),
                4,
            )
            if (
                _v30_s_t3f > 0.22
                or top.support_score < 0.84
                or fragility > 0.08
                or _ds["d1_cos"] < 0.35
                or (_nnls_r2 < 0.32 and _ds["env_cos"] < 0.60)
                or _ds["unexp_e"] > 0.48
                or (not _ds_fam_agree and top.support_score < 0.92)
                or (_filter_stripped and not (_ds["env_cos"] >= 0.70 and _ds["d1_cos"] >= 0.62 and top.support_score >= 0.90 and family_margin >= 0.12))
                or _is_low_dof_inorganic
                or (_eff_sp_v30 == "calcium_carbonate_caco3" and (top.support_score < 0.88 or fragility > 0.05))
            ):
                _v30_gate_triggered.append("EPIS_DUAL_SPACE_CONFORMAL_GATE")
                tier = "T2_CHEMICAL_SUBCLASS"
                tier_vi = "T2 — Xác định Lớp Hóa học Rộng (Khóa rủi ro Họ bởi Cổng Conformal Đa tầng v3.0)"
                lbl_vi = top.archetype.subclass_vi
                lbl_en = top.archetype.subclass_en
                sp_id = None
                fam_id = None
                cal_prob = round(min(cal_prob, 0.66), 3)
                abst_vi = (
                    f"Cổng Conformal tầng T3 v3.0 giữ an toàn ở mức Lớp Hóa học ({top.archetype.subclass_vi}) "
                    f"(s_T3F={_v30_s_t3f:.3f}, support={top.support_score:.2f}, d1_cos={_ds['d1_cos']:.2f}, E_unexp={_ds['unexp_e']:.2f})."
                )
                abst_en = (
                    f"v3.0 T3 Mondrian Conformal Gate capped verdict at Subclass ({top.archetype.subclass_en}) "
                    f"(s_T3F={_v30_s_t3f:.3f}, support={top.support_score:.2f}, d1_cos={_ds['d1_cos']:.2f})."
                )

        # 6. T3_COMPOSITE_BLEND Analytical 2-Component NNLS & Sponge-Filler Vetting Gate (alpha_T3C = 0.01)
        if tier == "T3_COMPOSITE_BLEND" and composite_hyp is not None:
            _has_sponge = (
                composite_hyp.primary_species_id in COMPOSITE_SPONGE_SPECIES
                or composite_hyp.secondary_species_id in COMPOSITE_SPONGE_SPECIES
            )
            _comp_nnls_ok = (_nnls_r2 >= 0.74) or (_ds["comp_cos"] >= 0.72 and _ds["comp_r2"] >= 0.50)
            _comp_frag_max = 0.10 if (_ds["comp_cos"] >= 0.78 and _nnls_r2 >= 0.80) else 0.04
            if (
                _has_sponge
                or fragility > _comp_frag_max
                or composite_hyp.composite_score < 0.92
                or composite_hyp.secondary_mandatory_frac < 0.85
                or composite_hyp.residual_max_unexp_h > 0.08
                or not _comp_nnls_ok
                or _ds["comp_cos"] < 0.56
                or _filter_stripped
            ):
                _v30_gate_triggered.append("EPIS_COMPOSITE_NNLS_VETTED")
                tier = "T2_CHEMICAL_SUBCLASS"
                tier_vi = "T2 — Xác định Lớp Hóa học Rộng (Chưa đủ bằng chứng hỗn hợp 2 pha v3.0)"
                lbl_vi = top.archetype.subclass_vi
                lbl_en = top.archetype.subclass_en
                sp_id = None
                fam_id = None
                composite_hyp = None
                cal_prob = round(min(cal_prob, 0.66), 3)
                abst_vi = (
                    f"Kiểm định NNLS phân tích 2 thành phần v3.0 không xác chứng tổ hợp hỗn hợp "
                    f"(comp_cos={_ds['comp_cos']:.2f}, NNLS R²={_nnls_r2:.2f}); hạ về T2 an toàn."
                )
                abst_en = (
                    f"v3.0 2-component analytical NNLS vetting rejected composite hypothesis "
                    f"(comp_cos={_ds['comp_cos']:.2f}, NNLS R^2={_nnls_r2:.2f}); capped safely at T2."
                )

        # 7. Opt-in Dual-Space Consensus Profile (T14_P3_v30_DualSpaceConsensus) for higher recall on weathered/filtered samples
        if precision_profile == "consensus":
            if (
                _filter_stripped
                and not _filter_drowned
                and _pre_v30_tier == "T4_EXACT_SPECIES"
                and tier != "T4_EXACT_SPECIES"
                and _pre_v30_sp is not None
                and _pre_v30_sp not in LOW_DOF_INORGANIC_SPECIES
                and _pre_v30_sp != "cellulose_nitrate"
                and _ds["ds_top1_fam"] == _pre_v30_fam
                and _ds["env_cos"] >= 0.74
                and _ds["d1_cos"] >= 0.62
                and top.support_score >= 0.88
                and family_margin >= 0.10
                and fragility <= 0.04
                and _ds["unexp_e"] <= 0.32
                and eff_max_unexp_h <= 0.25
            ):
                tier = "T4_EXACT_SPECIES"
                tier_vi = "T4 — Định danh Cụ thể Chủng loại (Đồng thuận Không gian Kép sau tách màng lọc NC)"
                lbl_vi = top.archetype.name_vi
                lbl_en = top.archetype.name_en
                sp_id = _pre_v30_sp
                fam_id = _pre_v30_fam
                cal_prob = round(max(cal_prob, min(0.91, _pre_v30_cal)), 3)
                should_abstain = False
            elif (
                not _filter_drowned
                and tier in ("T2_CHEMICAL_SUBCLASS", "T1_DE_NOVO_STRUCTURAL_SKETCH")
                and not top.eliminated
                and not _is_low_dof_inorganic
                and top.archetype.species_id != "cellulose_nitrate"
                and top.archetype.family_id == _ds["ds_top1_fam"]
                and _ds["env_cos"] >= 0.74
                and _ds["d1_cos"] >= (0.70 if _filter_stripped else 0.54)
                and _ds["ds_margin"] >= 0.07
                and _ds["unexp_e"] <= 0.30
                and top.support_score >= 0.85
                and top.mandatory_observed_frac >= 0.88
                and family_margin >= 0.08
                and fragility <= 0.05
                and eff_max_unexp_h <= 0.25
                and not (top.archetype.family_id == "polyolefin" and f2_status == "FAIL")
                and f1_status == "PASS"
                and f3_status != "FAIL"
                and f4_status != "FAIL"
                and (_nnls_r2 >= 0.45 or _ds["env_cos"] >= 0.78)
            ):
                tier = "T3_POLYMER_FAMILY"
                tier_vi = "T3 — Xác định Họ Vật liệu (Đồng thuận Không gian Kép v3.0)"
                lbl_vi = top.archetype.family_vi
                lbl_en = top.archetype.family_en
                sp_id = None
                fam_id = top.archetype.family_id
                sub_id = top.archetype.subclass_id
                should_abstain = False
                cal_prob = round(max(cal_prob, min(0.86, 0.50 + 0.25 * _ds["env_cos"] + 0.25 * _ds["d1_cos"])), 3)

    if should_abstain or cal_prob < 0.45:
        rel_band = "ABSTAIN" if should_abstain else "LOW"
    elif cal_prob >= 0.80:
        rel_band = "HIGH"
    elif cal_prob >= 0.60:
        rel_band = "MODERATE"
    else:
        rel_band = "LOW"

    # ------------------------------------------------------------------
    # Step 4.5: IR Equivalence-Class Disclosure, PE Microstructure & Uncertainty Decomposition
    # ------------------------------------------------------------------
    eq_info = IR_EQUIVALENCE_CLASSES.get(top.archetype.species_id)
    is_ir_equiv = bool(eq_info is not None and not should_abstain and tier in ("T4_EXACT_SPECIES", "T3_POLYMER_FAMILY"))
    equiv_class_id = eq_info["class_id"] if is_ir_equiv and eq_info is not None else None
    equiv_members = list(eq_info["members"]) if is_ir_equiv and eq_info is not None else []

    if tier == "T4_EXACT_SPECIES":
        verdict_specificity = "IR_EQUIVALENCE_CLASS" if is_ir_equiv else "UNIQUE_SPECIES"
    elif tier == "T3_COMPOSITE_BLEND":
        verdict_specificity = "COMPOSITE_MIXTURE"
    elif tier == "T3_POLYMER_FAMILY":
        verdict_specificity = "FAMILY_LEVEL"
    elif tier == "T2_CHEMICAL_SUBCLASS":
        verdict_specificity = "SUBCLASS_LEVEL"
    elif tier == "T1_DE_NOVO_STRUCTURAL_SKETCH":
        verdict_specificity = "DE_NOVO_SKETCH"
    else:
        verdict_specificity = "ABSTAIN"

    micro_subtype: str | None = None
    micro_conf: float | None = None
    micro_ev_vi: str | None = None
    if not should_abstain:
        if top.archetype.species_id == "polyethylene_wax" or fam_id == "polyethylene":
            micro_subtype, micro_conf, micro_ev_vi = _discriminate_pe_microstructure(spec)
        if micro_subtype is None:
            micro_subtype, micro_conf, micro_ev_vi = _discriminate_sibling_microstructure(
                spec, top.archetype.species_id, fam_id, all_peaks
            )

    snr_risk = round(float(np.clip((25.0 - forensics.raw_snr) / 25.0, 0.0, 1.0)), 3) if forensics is not None else 0.0
    mod_risk = 0.0 if getattr(spec, "modality_verified", True) else 0.15
    blind_risk = round(float(top.mandatory_unobservable_frac), 3)
    comp_ambig = round(float(np.clip(1.0 - max(0.0, family_margin) / 0.20, 0.0, 1.0)), 3)
    frag_risk = round(float(fragility), 3)
    unexp_risk = round(float(np.clip(eff_max_unexp_h / 0.40, 0.0, 1.0)), 3)
    risk_components = {
        "measurement_snr_risk": snr_risk,
        "modality_unverified_risk": mod_risk,
        "blind_spot_fraction": blind_risk,
        "competitor_ambiguity": comp_ambig,
        "perturbation_fragility": frag_risk,
        "unexplained_innovation_risk": unexp_risk,
    }
    dom_src, dom_val = max(risk_components.items(), key=lambda kv: kv[1])
    uncertainty_decomp: dict[str, Any] = {
        **risk_components,
        "equivalence_class_degeneracy": is_ir_equiv,
        "dominant_uncertainty_source": dom_src if dom_val >= 0.15 else "none_low_uncertainty",
        "modality_provenance": getattr(spec, "modality_provenance", "explicit"),
        "modality_verified": bool(getattr(spec, "modality_verified", True)),
        "conformal_nonconformity_score": _conf_score_phys,
        "conformal_stratum": _conf_stratum,
        "conformal_quantile_threshold": _conf_q_threshold,
        "conformal_t4_certified": bool(_conformal_t4_ok and tier == "T4_EXACT_SPECIES"),
        "conformal_cal_corpus_n": 2719,
        "conformal_alpha": 0.005,
        # v3.0 Dual-Space & Multi-Tier Mondrian Risk Control diagnostics
        "v30_precision_profile": precision_profile,
        "dual_space_env_cos": _ds["env_cos"],
        "dual_space_d1_cos": _ds["d1_cos"],
        "dual_space_unexplained_energy": _ds["unexp_e"],
        "dual_space_top1_species": _ds["ds_top1_sp"],
        "dual_space_top1_family": _ds["ds_top1_fam"],
        "dual_space_comp_cos": _ds["comp_cos"],
        "v30_conformal_s_t4": _v30_s_t4,
        "v30_conformal_s_t3f": _v30_s_t3f,
        "v30_low_dof_inorganic_capped": _v30_low_dof_capped,
        "v30_nc_filter_stripped": _filter_stripped,
        "v30_nc_filter_drowned": _filter_drowned,
        "v30_nc_filter_fraction": round(_filter_frac, 4),
        "v30_gates_triggered": _v30_gate_triggered,
    }

    # ------------------------------------------------------------------
    # Step 5: Assemble Fakt-Style Epistemic Claims & Next Lab Experiments
    # ------------------------------------------------------------------
    claims: list[EpistemicClaim] = []
    top3_pk_str = ", ".join(f"{p[0]:.0f} cm⁻¹" for p in all_peaks[:5])
    claims.append(
        EpistemicClaim(
            epistemic_status="MEASURED",
            status_vi="Đo được",
            claim_vi=f"Dải phổ {spec.min_wn:.0f}–{spec.max_wn:.0f} cm⁻¹ ({spec.modality}), Raw SNR = {forensics.raw_snr:.1f} ({forensics.quality_grade if forensics else 'N/A'}); các đỉnh trội: {top3_pk_str or 'không có'}.",
            claim_en=f"Measured {spec.min_wn:.0f}-{spec.max_wn:.0f} cm^-1 ({spec.modality}), Raw SNR = {forensics.raw_snr:.1f}; dominant peaks: {top3_pk_str or 'none'}.",
            evidence_wavenumbers=[round(p[0], 1) for p in all_peaks[:5]],
        )
    )
    if kk_shadow_recovered and kk_phase_deg is not None:
        claims.append(
            EpistemicClaim(
                epistemic_status="PENDING_VERIFICATION",
                status_vi="Phục hồi pha KK tự động (cần xác nhận Ge ATR)",
                claim_vi=f"Phổ gốc có méo pha tán sắc Kramers–Kronig; đã tự động xoay pha Hilbert φ = {kk_phase_deg:+.1f}° (triệt tiêu {kk_neg_reduction_pct:.1f}% cánh âm) và khóa trần kết luận ở T3 để chờ đo kiểm chứng bằng đầu đo Germanium (Ge ATR).",
                claim_en=f"Auto-KK shadow phase rotation applied (phi = {kk_phase_deg:+.1f} deg, {kk_neg_reduction_pct:.1f}% negative-dip reduction); verdict safely capped at T3 pending Ge ATR confirmation.",
                evidence_wavenumbers=[round(p[0], 1) for p in all_peaks[:3]],
            )
        )
    if not should_abstain:
        ev_wns = [e.peak_wn for e in top.observed_evidence if e.peak_wn is not None][:6]
        if composite_hyp is not None:
            ev_wns = sorted(set(ev_wns + composite_hyp.resolved_peaks_cm1[:4]))
        claims.append(
            EpistemicClaim(
                epistemic_status="DEDUCED",
                status_vi="Suy ra vật lý",
                claim_vi=f"[{tier}] {lbl_vi} (Độ tin cậy hiệu chuẩn P = {cal_prob*100:.0f}%, phủ đỉnh bắt buộc {top.mandatory_observed_frac*100:.0f}%, phủ đỉnh phổ {eff_peak_cov*100:.0f}%).",
                claim_en=f"[{tier}] {lbl_en} (Calibrated reliability P = {cal_prob*100:.0f}%, mandatory coverage {top.mandatory_observed_frac*100:.0f}%).",
                evidence_wavenumbers=ev_wns,
            )
        )
        if is_ir_equiv and eq_info is not None:
            claims.append(
                EpistemicClaim(
                    epistemic_status="UNOBSERVABLE",
                    status_vi="Lớp tương đương hồng ngoại (Giới hạn vật lý mid-IR)",
                    claim_vi=f"Lưu ý giới hạn vật lý IR ({equiv_class_id}): phổ mid-IR đơn điểm không tách riêng tuyệt đối giữa {', '.join(equiv_members)}. {eq_info['orthogonal_test_vi']}",
                    claim_en=f"IR equivalence class ({equiv_class_id}): single-point mid-IR cannot uniquely separate {', '.join(equiv_members)}.",
                    evidence_wavenumbers=[],
                )
            )
        if micro_ev_vi is not None:
            claims.append(
                EpistemicClaim(
                    epistemic_status="DEDUCED",
                    status_vi="Phân biệt vi cấu trúc tinh thể (730/720 cm⁻¹)",
                    claim_vi=micro_ev_vi,
                    claim_en=f"PE crystallinity microstructure estimate: {micro_subtype} (confidence={micro_conf}).",
                    evidence_wavenumbers=[720.0, 730.0],
                )
            )
    else:
        claims.append(
            EpistemicClaim(
                epistemic_status="PENDING_VERIFICATION",
                status_vi="Chưa đủ bằng chứng",
                claim_vi=f"[{tier}] {lbl_vi}. {abst_vi or ''}",
                claim_en=f"[{tier}] {lbl_en}. {abst_en or ''}",
                evidence_wavenumbers=[round(p[0], 1) for p in unexplained_pks[:4]],
            )
        )

    eliminated_competitors: list[dict[str, Any]] = []
    sib_ids = {s.competitor_id for s in top.archetype.siblings}
    elim_pool = [e for e in evals[1:] if e.eliminated and e.elimination_reasons_vi]
    elim_pool.sort(key=lambda e: (e.archetype.species_id in sib_ids, e.support_score), reverse=True)
    for ec in elim_pool[:5]:
        eliminated_competitors.append({
            "species_id": ec.archetype.species_id,
            "name_vi": ec.archetype.name_vi,
            "name_en": ec.archetype.name_en,
            "support_score": ec.support_score,
            "reasons_vi": ec.elimination_reasons_vi[:2],
            "reasons_en": ec.elimination_reasons_en[:2],
        })
        claims.append(
            EpistemicClaim(
                epistemic_status="FALSIFIED",
                status_vi="Đã loại vì số đo",
                claim_vi=f"Loại {ec.archetype.name_vi}: {ec.elimination_reasons_vi[0]}.",
                claim_en=f"Eliminated {ec.archetype.name_en}: {ec.elimination_reasons_en[0]}.",
                evidence_wavenumbers=[round(m.lo, 0) for m in ec.missing_mandatory[:2]],
            )
        )

    for bs in blind_spots[:3]:
        claims.append(
            EpistemicClaim(
                epistemic_status="UNOBSERVABLE",
                status_vi="Vùng mù / Không quan sát được",
                claim_vi=f"Không thể xác nhận {bs['assignment_vi']} ({bs['band_cm1']} cm⁻¹): {bs['reason_vi']}",
                claim_en=f"Unobservable {bs['assignment_en']} ({bs['band_cm1']} cm^-1).",
                evidence_wavenumbers=[],
            )
        )

    # Actionable Next Experiments ("Cần thử gì tiếp theo")
    next_exps: list[NextExperimentStep] = []
    prio = 1
    if forensics and forensics.ir_inactive_suspect:
        next_exps.append(NextExperimentStep(
            prio, "Kiểm tra lực ép đầu đo ATR hoặc chuyển SEM-EDS / XRF",
            "Check ATR anvil pressure or analyze via SEM-EDS / XRF",
            "Kim loại, muối vô cơ đơn giản và muội than thuần không có lưỡng cực dao động hồng ngoại.",
            "Metals, simple halides, and pure carbon black are IR-inactive.",
        ))
        prio += 1
    if forensics and forensics.low_snr_unreliable:
        next_exps.append(NextExperimentStep(
            prio, "Đo lại với 64–128 scans và vệ sinh/ép chặt tinh thể ATR",
            "Re-acquire with 64-128 scans and tighten ATR contact",
            f"Raw SNR hiện tại ({forensics.raw_snr:.1f}) dưới ngưỡng tin cậy 10.",
            f"Current Raw SNR ({forensics.raw_snr:.1f}) is below the 10.0 reliability floor.",
        ))
        prio += 1
    if kk_shadow_recovered and kk_phase_deg is not None:
        next_exps.append(NextExperimentStep(
            prio, "Đo xác nhận lại bằng đầu đo Germanium (Ge ATR, n=4.0) để kiểm chứng kết quả sau phục hồi pha KK",
            "Confirm on Germanium ATR (Ge ATR, n=4.0) to verify the auto-KK shadow-recovered verdict",
            f"Kết luận T3 được rút ra sau xoay pha Kramers–Kronig (φ={kk_phase_deg:+.1f}°, triệt {kk_neg_reduction_pct:.1f}% cánh âm); Ge ATR loại méo quang học vật lý ngay tại nguồn.",
            f"T3 family verdict relied on shadow KK phase rotation (phi={kk_phase_deg:+.1f} deg); Ge ATR eliminates anomalous dispersion physically.",
        ))
        prio += 1
    elif forensics and forensics.dispersive_distortion:
        next_exps.append(NextExperimentStep(
            prio, "Chạy Tab 5 (Phục hồi Pha KK) hoặc đổi sang đầu đo Germanium (Ge ATR)",
            "Run Inverse KK Phase Recovery or switch to Germanium (Ge ATR)",
            "Tinh thể Ge (n=4.0) loại bỏ méo tán sắc Kramers–Kronig của mẫu đen/chiết suất cao.",
            "Germanium ATR (n=4.0) suppresses anomalous KK dispersion on carbon-black/high-RI samples.",
        ))
        prio += 1
    if plasticized_pvc_cutoff_alert:
        next_exps.append(NextExperimentStep(
            prio, "Đo lại trên detector DTGS xuống 400 cm⁻¹ (kiểm tra C–Cl 616 cm⁻¹) hoặc lau bề mặt bằng Hexane/Methanol rồi đo lại lõi polymer",
            "Re-measure on DTGS down to 400 cm^-1 (check 616 cm^-1 C-Cl) or wipe surface with hexane/methanol and re-scan polymer core",
            "Chất hóa dẻo Phthalate dễ rỉ lên bề mặt và lấn át phổ ATR; kết hợp ngưỡng cắt MCT ≥ 650 cm⁻¹ sẽ che hoàn toàn đỉnh C–Cl 616 cm⁻¹ của PVC.",
            "Migrated phthalate plasticizer dominates surface ATR spectra while MCT >= 650 cm^-1 clips the diagnostic 616 cm^-1 C-Cl band of PVC.",
        ))
        prio += 1
    if alumina_mct_cutoff_alert:
        next_exps.append(NextExperimentStep(
            prio, "Đo lại trên detector DTGS xuống 400 cm⁻¹ hoặc xác nhận nguyên tố Al/Ti/Zn bằng SEM-EDS / XRF",
            "Re-measure on DTGS down to 400 cm^-1 or confirm Al/Ti/Zn via SEM-EDS / XRF",
            "Ngưỡng cắt MCT ≥ 620 cm⁻¹ che mất vùng mạng oxit 440–640 cm⁻¹ khiến Al₂O₃ và TiO₂ bị suy biến quang phổ.",
            "MCT >= 620 cm^-1 clips 440-640 cm^-1 oxide lattice modes making Al2O3 and TiO2 spectrally degenerate.",
        ))
        prio += 1
    if any(u.lo >= 1900 and u.hi <= 2260 for u in top.unobservable_bands):
        next_exps.append(NextExperimentStep(
            prio, "Đo lại bằng đầu đo Germanium (Ge ATR) để mở vùng 1900–2250 cm⁻¹",
            "Re-measure on Germanium (Ge ATR) to unlock 1900-2250 cm^-1",
            "Đầu đo Kim cương bị hấp thụ 2-phonon che vùng C≡N (2237 cm⁻¹) và N=C=O (2270 cm⁻¹).",
            "Diamond two-phonon absorption obscures C≡N (2237 cm^-1) and N=C=O (2270 cm^-1).",
        ))
        prio += 1
    if not plasticized_pvc_cutoff_alert and not alumina_mct_cutoff_alert and (any(u.lo < 660 for u in top.unobservable_bands) or decision.far_ir_cutoff_warning):
        next_exps.append(NextExperimentStep(
            prio, "Mở rộng vùng đo xuống 400 cm⁻¹ bằng detector DTGS",
            "Extend low-wavenumber cutoff down to 400 cm^-1 using DTGS",
            "Các đỉnh đặc trưng C–Cl (616 cm⁻¹), CF₂ (508 cm⁻¹) và oxit kim loại nằm dưới ngưỡng cắt 650 cm⁻¹ của MCT.",
            "Diagnostic C-Cl (616 cm^-1), CF2 (508 cm^-1), and metal oxide bands fall below MCT 650 cm^-1 cutoff.",
        ))
        prio += 1
    if tier == "T3_COMPOSITE_BLEND" and composite_hyp is not None:
        comp_desc_vi = (
            f"{composite_hyp.primary_name_vi} + {composite_hyp.secondary_name_vi} + {composite_hyp.tertiary_name_vi}"
            if composite_hyp.n_components >= 3 and composite_hyp.tertiary_name_vi
            else f"{composite_hyp.primary_name_vi} + {composite_hyp.secondary_name_vi}"
        )
        comp_desc_en = (
            f"{composite_hyp.primary_name_en} + {composite_hyp.secondary_name_en} + {composite_hyp.tertiary_name_en}"
            if composite_hyp.n_components >= 3 and composite_hyp.tertiary_name_en
            else f"{composite_hyp.primary_name_en} + {composite_hyp.secondary_name_en}"
        )
        next_exps.append(NextExperimentStep(
            prio, f"Dùng Tab 2 (Trừ phổ nền A − α·B) với mẫu chuẩn pha chính hoặc đo đa điểm Tab 6 (MCR-ALS) để định lượng tỷ lệ {composite_hyp.n_components} pha",
            f"Use Spectral Subtraction (A - alpha*B) against clean matrix or run multi-spot Blind MCR-ALS to quantify all {composite_hyp.n_components} phases",
            f"Đã xác nhận hỗn hợp {composite_hyp.n_components} thành phần ({comp_desc_vi}); tách phổ vật lý sẽ khóa định lượng từng thành phần.",
            f"Verified {composite_hyp.n_components}-component blend ({comp_desc_en}); subtraction or MCR-ALS isolates pure spectra.",
        ))
        prio += 1
    if f2_status in ("FAIL", "WARN") and tier != "T3_COMPOSITE_BLEND":
        next_exps.append(NextExperimentStep(
            prio, "Đo thêm 3–5 điểm rìa dị vật/nền sạch để chạy Tab 6 (Blind MCR-ALS) hoặc Tab 2 (Trừ phổ nền A − α·B)",
            "Acquire 3-5 spatial spots for Blind MCR-ALS or subtract clean matrix via A - alpha*B",
            "Phổ còn đỉnh dư chưa giải thích — dấu hiệu vật liệu nhiều thành phần (keo + dị vật, hoặc nhựa + phụ gia).",
            "Unexplained structural peaks indicate a multi-component blend or surface contaminant.",
        ))
        prio += 1
    if tier in ("T3_POLYMER_FAMILY", "T2_CHEMICAL_SUBCLASS"):
        for sib in top.archetype.siblings:
            if runner_up and runner_up.archetype.species_id == sib.competitor_id:
                next_exps.append(NextExperimentStep(
                    prio, sib.next_experiment_vi, sib.next_experiment_en,
                    sib.discriminator_vi, sib.discriminator_en,
                ))
                prio += 1
                break
    if tier == "T1_DE_NOVO_STRUCTURAL_SKETCH":
        next_exps.append(NextExperimentStep(
            prio, "Đối chiếu kho chuẩn nội bộ (Tab 4), thử rửa dung môi chọn lọc (IPA/Hexane) hoặc gửi Py-GC-MS / DSC",
            "Match against internal standards folder, run selective solvent wipe (IPA/Hexane), or confirm via Py-GC-MS / DSC",
            "Phổ nằm ngoài tập chuẩn vật lý cốt lõi; cần phân tách pha hoặc dữ liệu nhiệt/khối phổ bổ sung.",
            "Spectrum lies outside core reference archetypes; phase separation or orthogonal thermal/MS data needed.",
        ))
        prio += 1
    if not next_exps:
        next_exps.append(NextExperimentStep(
            1, "Lưu đối chiếu với kho chuẩn nội bộ công ty (Tab 4) hoặc xuất Báo cáo Pháp y 8D",
            "Archive against internal plant standards (Tab 4) or export 8D Forensic Report",
            "Kết luận đã vượt qua toàn bộ 4 phép tự kiểm chứng vật lý ở mức độ cụ thể cao.",
            "Verdict passed all 4 physical self-falsification checks at high specificity.",
        ))

    top_cand_dicts = [
        {
            "species_id": e.archetype.species_id,
            "family_id": e.archetype.family_id,
            "name_vi": e.archetype.name_vi,
            "name_en": e.archetype.name_en,
            "support_score": e.support_score,
            "mandatory_observed_frac": e.mandatory_observed_frac,
            "peak_coverage_ratio": e.peak_coverage_ratio,
            "forbidden_penalty": e.forbidden_penalty,
            "eliminated": e.eliminated,
            "key_peaks": [
                {"wn": ev.peak_wn, "rel_h": ev.rel_height, "desc_vi": ev.assignment_vi}
                for ev in e.observed_evidence[:5]
                if ev.peak_wn is not None
            ],
        }
        for e in evals[:4]
    ]

    return ExpertProtocolReport(
        verdict_tier=tier,
        verdict_tier_vi=tier_vi,
        verdict_label_vi=lbl_vi,
        verdict_label_en=lbl_en,
        species_id=sp_id,
        family_id=fam_id,
        subclass_id=sub_id,
        calibrated_reliability=cal_prob,
        reliability_band=rel_band,
        should_abstain=should_abstain,
        abstention_explanation_vi=abst_vi,
        abstention_explanation_en=abst_en,
        top_candidates=top_cand_dicts,
        eliminated_competitors=eliminated_competitors,
        falsification_checks=checks,
        self_error_detected=self_error_detected,
        fragility_score=round(fragility, 3),
        blind_spots=blind_spots,
        epistemic_claims=claims,
        novel_sketch=novel_sketch,
        next_experiments=next_exps,
        calibration_features=cal_features,
        composite_hypothesis=composite_hyp,
        plasticized_pvc_cutoff_alert=plasticized_pvc_cutoff_alert,
        kk_shadow_recovered=kk_shadow_recovered,
        kk_phase_deg=kk_phase_deg,
        kk_neg_reduction_pct=kk_neg_reduction_pct,
        verdict_specificity=verdict_specificity,
        is_ir_equivalence_class=is_ir_equiv,
        equivalence_class_id=equiv_class_id,
        equivalence_members=equiv_members,
        microstructure_subtype=micro_subtype,
        microstructure_confidence=micro_conf,
        microstructure_evidence_vi=micro_ev_vi,
        uncertainty_decomposition=uncertainty_decomp,
    )
