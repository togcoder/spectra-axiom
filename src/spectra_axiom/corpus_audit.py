"""Automated Corpus Label-Hygiene, Duplicate & Contamination Auditor (Stage 5.3).

Audits any directory or collection of FTIR reference spectra against first-principles
vibrational physics (Stage 5 / 5.2 Epistemic Engine) to catch six classes of silent
library-poisoning errors before a corpus is used for QC reference matching or NNLS training:

  1. LABEL_CONFLICT          — High-confidence T3/T4 physics verdict contradicts folder label
  2. OOD_IN_PURE_FOLDER      — Unlisted/novel chemistry (e.g. PPS, PEEK) inside a labeled folder
  3. COMPOSITE_IN_PURE_FOLDER — Verified 2-component blend/filled composite inside a pure folder
  4. DUPLICATE_SPECTRUM      — Near-identical duplicate acquisitions (cosine >= 0.9995)
  5. DETECTOR_CUTOFF_RISK    — MCT >= 635 cm^-1 cutoff masking diagnostic far-IR bands (e.g. PVC C-Cl)
  6. QUALITY_REJECT          — IR-inactive, low-SNR (< 10), KK-distorted, or self-contradictory file
"""

from __future__ import annotations

from collections import Counter
from dataclasses import asdict, dataclass, field
from pathlib import Path
import re
from typing import Any, Sequence

import numpy as np

from spectra_axiom.opus_io import Spectrum, load_opus_file
from spectra_axiom.unmix import analyze_spectrum_full


# Standard ISO / IUPAC polymer & mineral folder-name tokens -> canonical ontology family_id
_FOLDER_FAMILY_PATTERNS: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("polycarbonate", (r"\bpc\b", r"polycarbonate", r"bisphenol[\s_-]*a[\s_-]*pc", r"makrolon", r"lexan")),
    ("polyimide", (r"\bpi\b", r"\bpei\b", r"polyimide", r"polyetherimide", r"kapton", r"ultem")),
    ("polyester", (r"\bpet\b", r"\bpbt\b", r"\bpen\b", r"\blcp\b", r"\btpee\b", r"polyester", r"\bpla\b", r"\bpcl\b")),
    ("acrylic", (r"\bpmma\b", r"acrylic", r"acrylate", r"methacrylate", r"\bsga\b")),
    ("polyurethane", (r"\bpu\b", r"\btpu\b", r"polyurethane", r"urethane")),
    ("polyamide", (r"\bpa\d*\b", r"polyamide", r"nylon")),
    ("epoxy_phenolic", (r"epoxy", r"phenolic", r"\bppo\b", r"\bppe\b")),
    ("polysulfone", (r"\bpsu\b", r"\bpes\b", r"\bppsu\b", r"polysulfone", r"polyethersulfone")),
    ("polyolefin", (r"\bpe\b", r"\bhdpe\b", r"\bldpe\b", r"\bpp\b", r"polyethylene", r"polypropylene", r"polyolefin", r"paraffin", r"wax")),
    ("styrenic", (r"\bps\b", r"\bhips\b", r"\babs\b", r"\bsan\b", r"polystyrene", r"styrenic")),
    ("elastomer_diene", (r"\bsbs\b", r"\bsbr\b", r"\bsis\b", r"\bnbr\b", r"\bhnbr\b", r"\bpib\b", r"\biir\b", r"butyl", r"nitrile", r"elastomer", r"rubber")),
    ("pvc_vinyl", (r"\bpvc\b", r"polyvinyl[\s_-]*chloride")),
    ("pva_pvoh", (r"\bpva\b", r"\bpvoh\b", r"polyvinyl[\s_-]*alcohol")),
    ("pvac_eva", (r"\bpvac\b", r"\beva\b", r"vinyl[\s_-]*acetate")),
    ("fluoropolymer", (r"\bptfe\b", r"\bfep\b", r"\bpfa\b", r"\bpvdf\b", r"teflon", r"fluoro")),
    ("silicone_pdms", (r"\bpdms\b", r"silicone", r"siloxane", r"\brtv\b")),
    ("inorganic_bicarbonate", (r"nahco3", r"khco3", r"bicarbonate", r"baking[\s_-]*soda")),
    ("carbonate_caco3", (r"caco3", r"calcium[\s_-]*carbonate", r"calcite", r"dolomite", r"hydromagnesite", r"aragonite", r"carbonate")),
    ("inorganic_sulfate", (r"baso4", r"barite", r"caso4", r"gypsum", r"anhydrite", r"sulfate", r"sulphate")),
    ("inorganic_phosphate", (r"ca3\(po4\)2", r"apatite", r"hydroxyapatite", r"phosphate")),
    ("inorganic_nitrate", (r"nano3", r"kno3", r"nitrate")),
    ("silicate_mineral", (r"talc", r"silica", r"sio2", r"quartz", r"silicate", r"mica", r"kaolin", r"glass[\s_-]*fiber")),
    ("alumina_hydroxide", (r"al\(oh\)3", r"aloh3", r"\bath\b", r"mg\(oh\)2", r"\bmdh\b", r"brucite", r"hydroxide")),
    ("alumina_oxide", (r"al2o3", r"alumina", r"corundum")),
    ("inorganic_oxide", (r"tio2", r"rutile", r"anatase", r"fe2o3", r"fe3o4", r"hematite", r"ferrite", r"iron[\s_-]*oxide", r"titanium[\s_-]*dioxide")),
    ("cellulose_fiber", (r"cellulose", r"paper", r"cotton", r"starch")),
    ("lipid_oil", (r"triglyceride", r"lipid", r"sebum", r"fatty[\s_-]*ester")),
    ("metal_carboxylate", (r"stearate", r"carboxylate")),
    ("biological_protein", (r"protein", r"keratin", r"collagen", r"gelatin")),
    ("phthalate_plasticizer", (r"phthalate", r"\bdop\b", r"\bdehp\b", r"\bdinp\b", r"\bdbp\b", r"plasticizer")),
)

_COMPATIBLE_FAMILY_PAIRS: frozenset[tuple[str, str]] = frozenset({
    ("ppo_phenolic", "epoxy_phenolic"),
    ("epoxy_phenolic", "ppo_phenolic"),
    ("pvac_eva", "pvac_vinyl_acetate"),
    ("pvac_vinyl_acetate", "pvac_eva"),
    ("pvc_vinyl", "pvc_plasticized"),
    ("pvc_plasticized", "pvc_vinyl"),
    ("alumina_oxide", "inorganic_oxide"),
    ("inorganic_oxide", "alumina_oxide"),
})

_SUPPORTED_EXTENSIONS: frozenset[str] = frozenset({
    ".0", ".1", ".2", ".3", ".4", ".5", ".6", ".7", ".8", ".9",
    ".csv", ".tsv", ".txt", ".dpt", ".jdx", ".dx", ".spa",
})


@dataclass
class CorpusAuditFinding:
    """Single detected label-hygiene, duplicate, composite, cutoff, or quality anomaly."""

    index: int
    sample_name: str
    folder_label: str
    expected_family: str | None
    predicted_tier: str
    predicted_family: str | None
    predicted_species: str | None
    calibrated_reliability: float
    issue_type: str  # LABEL_CONFLICT | OOD_IN_PURE_FOLDER | COMPOSITE_IN_PURE_FOLDER | DUPLICATE_SPECTRUM | DETECTOR_CUTOFF_RISK | QUALITY_REJECT
    severity: str  # HIGH | MEDIUM | LOW
    duplicate_of: str | None = None
    cosine_similarity: float | None = None
    explanation_vi: str = ""
    explanation_en: str = ""
    recommended_action_vi: str = ""
    recommended_action_en: str = ""


@dataclass
class CorpusAuditReport:
    """Aggregate corpus label-hygiene audit report across a folder or spectrum collection."""

    total_scanned: int
    clean_count: int
    flagged_sample_count: int
    finding_count: int
    issue_counts: dict[str, int] = field(default_factory=dict)
    tier_counts: dict[str, int] = field(default_factory=dict)
    findings: list[CorpusAuditFinding] = field(default_factory=list)
    summary_vi: str = ""
    summary_en: str = ""


def infer_expected_family_from_folder(folder_name: str) -> str | None:
    """Map a standard polymer/mineral folder label to its canonical ontology family_id."""
    if not folder_name:
        return None
    norm = re.sub(r"[/\\]+", " ", folder_name).strip().lower()
    # Clean underscores/hyphens to spaces for token matching while preserving chemical formulas
    spaced = re.sub(r"[_-]+", " ", norm)
    for fam_id, patterns in _FOLDER_FAMILY_PATTERNS:
        for pat in patterns:
            if re.search(pat, norm) or re.search(pat, spaced):
                return fam_id
    return None


def _families_compatible(pred_fam: str | None, expected_fam: str | None) -> bool:
    if not pred_fam or not expected_fam:
        return False
    if pred_fam == expected_fam or (pred_fam, expected_fam) in _COMPATIBLE_FAMILY_PAIRS:
        return True
    return False


def _vectorize_for_duplicate_check(spec: Spectrum, grid: np.ndarray) -> np.ndarray | None:
    """Interpolate corrected absorbance onto a common fingerprint+CH grid and L2-normalize."""
    if spec.wavenumbers.size < 30 or spec.peak_scale <= 1e-6:
        return None
    y = np.interp(grid, spec.wavenumbers, np.maximum(spec.corrected, 0.0), left=0.0, right=0.0)
    m = (grid >= max(float(grid[0]), spec.min_wn)) & (grid <= min(float(grid[-1]), spec.max_wn))
    y = np.where(m, y, 0.0)
    norm = float(np.linalg.norm(y))
    if norm < 1e-8:
        return None
    return y / norm


def audit_corpus_spectra(
    items: Sequence[tuple[str, str, Spectrum]],
    *,
    expected_families: Sequence[str | None] | None = None,
    duplicate_cosine_threshold: float = 0.9995,
    enable_perturbation_audit: bool = True,
) -> CorpusAuditReport:
    """Audit a sequence of (sample_name, folder_label, Spectrum) tuples for label & data hygiene.

    Parameters
    ----------
    items:
        Sequence of ``(sample_name, folder_label, spec)`` triples.
    expected_families:
        Optional explicit expected ontology ``family_id`` per item (overrides folder-name inference).
    duplicate_cosine_threshold:
        Cosine similarity threshold on 700–3600 cm^-1 above which two spectra are flagged as duplicates.
    enable_perturbation_audit:
        Whether to run full F3 perturbation fragility checks (default True).
    """
    n = len(items)
    findings: list[CorpusAuditFinding] = []
    tier_counts: Counter[str] = Counter()
    issue_counts: Counter[str] = Counter()
    flagged_indices: set[int] = set()

    dup_grid = np.linspace(700.0, 3600.0, 726)
    vecs: list[np.ndarray | None] = []
    reports: list[tuple[str | None, Any]] = []

    for idx, (sample_name, folder_label, spec) in enumerate(items):
        exp_fam = (
            expected_families[idx]
            if expected_families is not None and idx < len(expected_families)
            else infer_expected_family_from_folder(folder_label)
        )
        _, decision = analyze_spectrum_full(
            spec,
            enable_expert_protocol=True,
            enable_perturbation_audit=enable_perturbation_audit,
        )
        rep = decision.expert_protocol
        assert rep is not None
        tier_counts[rep.verdict_tier] += 1
        reports.append((exp_fam, rep))
        vecs.append(_vectorize_for_duplicate_check(spec, dup_grid))

        # 1. Quality / Physical Integrity Reject (T0)
        if rep.verdict_tier == "T0_ABSTAIN_INSUFFICIENT_EVIDENCE":
            findings.append(
                CorpusAuditFinding(
                    index=idx,
                    sample_name=sample_name,
                    folder_label=folder_label,
                    expected_family=exp_fam,
                    predicted_tier=rep.verdict_tier,
                    predicted_family=rep.family_id,
                    predicted_species=rep.species_id,
                    calibrated_reliability=rep.calibrated_reliability,
                    issue_type="QUALITY_REJECT",
                    severity="HIGH",
                    explanation_vi=rep.abstention_explanation_vi or "Phổ không đạt chuẩn vật lý (phẳng, SNR < 10 hoặc méo KK).",
                    explanation_en=rep.abstention_explanation_en or "Spectrum failed physical quality gate (flat, SNR < 10, or KK distortion).",
                    recommended_action_vi="Loại khỏi tập chuẩn hoặc đo lại với lực ép ATR / số scan cao hơn.",
                    recommended_action_en="Exclude from reference library or re-acquire with improved ATR contact / scan count.",
                )
            )
            issue_counts["QUALITY_REJECT"] += 1
            flagged_indices.add(idx)
            continue

        # 2. MCT >= 635 cm^-1 Plasticized-PVC / Far-IR Detector Cutoff Risk
        if rep.plasticized_pvc_cutoff_alert or (
            exp_fam == "pvc_vinyl"
            and spec.min_wn >= 635.0
            and rep.family_id in (None, "pvc_vinyl", "phthalate_plasticizer")
        ):
            findings.append(
                CorpusAuditFinding(
                    index=idx,
                    sample_name=sample_name,
                    folder_label=folder_label,
                    expected_family=exp_fam,
                    predicted_tier=rep.verdict_tier,
                    predicted_family=rep.family_id,
                    predicted_species=rep.species_id,
                    calibrated_reliability=rep.calibrated_reliability,
                    issue_type="DETECTOR_CUTOFF_RISK",
                    severity="MEDIUM",
                    explanation_vi=(
                        f"Phổ cắt vùng thấp tại {spec.min_wn:.0f} cm⁻¹ (MCT) che mất đỉnh C–Cl 616 cm⁻¹ "
                        "của PVC / PVC hóa dẻo đậm."
                    ),
                    explanation_en=(
                        f"Low-wavenumber cutoff at {spec.min_wn:.0f} cm^-1 (MCT) clips the 616 cm^-1 C-Cl band "
                        "required to verify PVC / heavily plasticized PVC."
                    ),
                    recommended_action_vi="Đo bổ sung trên detector DTGS xuống 400 cm⁻¹ hoặc lau bề mặt bằng hexane/methanol để lộ lõi PVC.",
                    recommended_action_en="Re-measure on DTGS down to 400 cm^-1 or wipe surface with hexane/methanol to expose PVC core.",
                )
            )
            issue_counts["DETECTOR_CUTOFF_RISK"] += 1
            flagged_indices.add(idx)

        # 3. High-Confidence Label Conflict in Labeled Folder
        composite_mismatch = (
            rep.verdict_tier == "T3_COMPOSITE_BLEND"
            and rep.composite_hypothesis is not None
            and not _families_compatible(rep.composite_hypothesis.primary_family_id, exp_fam)
            and not _families_compatible(rep.composite_hypothesis.secondary_family_id, exp_fam)
        )
        if (
            exp_fam is not None
            and (
                (rep.verdict_tier in ("T4_EXACT_SPECIES", "T3_POLYMER_FAMILY") and not _families_compatible(rep.family_id, exp_fam))
                or composite_mismatch
            )
            and rep.calibrated_reliability >= 0.70
            and not (exp_fam == "pvc_vinyl" and rep.family_id == "phthalate_plasticizer" and spec.min_wn >= 635.0)
        ):
            findings.append(
                CorpusAuditFinding(
                    index=idx,
                    sample_name=sample_name,
                    folder_label=folder_label,
                    expected_family=exp_fam,
                    predicted_tier=rep.verdict_tier,
                    predicted_family=rep.family_id,
                    predicted_species=rep.species_id,
                    calibrated_reliability=rep.calibrated_reliability,
                    issue_type="LABEL_CONFLICT",
                    severity="HIGH",
                    explanation_vi=(
                        f"Nhãn thư mục '{folder_label}' (kỳ vọng: {exp_fam}) mâu thuẫn mạnh với phổ đo thực tế: "
                        f"Vật lý xác nhận {rep.verdict_label_vi} [{rep.verdict_tier}, P={rep.calibrated_reliability*100:.0f}%]."
                    ),
                    explanation_en=(
                        f"Folder label '{folder_label}' (expected: {exp_fam}) strongly contradicts measured spectrum: "
                        f"Physics confirms {rep.verdict_label_en} [{rep.verdict_tier}, P={rep.calibrated_reliability*100:.0f}%]."
                    ),
                    recommended_action_vi=f"Chuyển mẫu sang thư mục họ '{rep.family_id}' hoặc xác minh lại mẫu gốc trước khi đưa vào thư viện chuẩn.",
                    recommended_action_en=f"Re-file sample under '{rep.family_id}' or verify physical specimen before library ingestion.",
                )
            )
            issue_counts["LABEL_CONFLICT"] += 1
            flagged_indices.add(idx)

        # 4. Out-of-Distribution / Unlisted Polymer inside a Pure Labeled Folder (e.g. PPS/PEEK in PET)
        elif (
            exp_fam is not None
            and rep.verdict_tier in ("T1_DE_NOVO_STRUCTURAL_SKETCH", "T2_CHEMICAL_SUBCLASS")
            and rep.calibrated_reliability < 0.25
        ):
            top_cand = rep.top_candidates[0] if rep.top_candidates else None
            exp_missing = True
            if top_cand and _families_compatible(top_cand.get("family_id"), exp_fam) and not top_cand.get("eliminated", True):
                exp_missing = False
            if exp_missing:
                findings.append(
                    CorpusAuditFinding(
                        index=idx,
                        sample_name=sample_name,
                        folder_label=folder_label,
                        expected_family=exp_fam,
                        predicted_tier=rep.verdict_tier,
                        predicted_family=rep.family_id,
                        predicted_species=rep.species_id,
                        calibrated_reliability=rep.calibrated_reliability,
                        issue_type="OOD_IN_PURE_FOLDER",
                        severity="HIGH",
                        explanation_vi=(
                            f"Mẫu nằm trong thư mục '{folder_label}' (kỳ vọng: {exp_fam}) nhưng không khớp vật lý "
                            f"(P={rep.calibrated_reliability*100:.0f}%, bậc {rep.verdict_tier}) — nghi vật liệu ngoài danh mục "
                            "hoặc nhựa kỹ thuật đặc biệt (như PPS/PEEK/POM) bị xếp nhầm thư mục."
                        ),
                        explanation_en=(
                            f"Sample in folder '{folder_label}' (expected: {exp_fam}) fails physical verification "
                            f"(P={rep.calibrated_reliability*100:.0f}%, {rep.verdict_tier}) — suspect out-of-category or misfiled specialty polymer."
                        ),
                        recommended_action_vi="Tách ra thư mục 'OOD / Unverified' và xác nhận lại bằng DSC / Py-GC-MS hoặc phổ chuẩn chuyên dụng.",
                        recommended_action_en="Quarantine into 'OOD / Unverified' folder and verify via DSC / Py-GC-MS or dedicated reference.",
                    )
                )
                issue_counts["OOD_IN_PURE_FOLDER"] += 1
                flagged_indices.add(idx)

        # 5. Verified 2-Component Blend/Composite inside a Pure Labeled Folder
        if exp_fam is not None and rep.verdict_tier == "T3_COMPOSITE_BLEND" and rep.composite_hypothesis is not None:
            ch = rep.composite_hypothesis
            findings.append(
                CorpusAuditFinding(
                    index=idx,
                    sample_name=sample_name,
                    folder_label=folder_label,
                    expected_family=exp_fam,
                    predicted_tier=rep.verdict_tier,
                    predicted_family=rep.family_id,
                    predicted_species=rep.species_id,
                    calibrated_reliability=rep.calibrated_reliability,
                    issue_type="COMPOSITE_IN_PURE_FOLDER",
                    severity="MEDIUM",
                    explanation_vi=(
                        f"Phát hiện hỗn hợp / composite 2 thành phần ({ch.primary_name_vi} + {ch.secondary_name_vi}) "
                        f"nằm trong thư mục nhựa đơn '{folder_label}'."
                    ),
                    explanation_en=(
                        f"Verified 2-component blend/composite ({ch.primary_name_en} + {ch.secondary_name_en}) "
                        f"found inside single-polymer folder '{folder_label}'."
                    ),
                    recommended_action_vi="Gắn nhãn rõ là mẫu hỗn hợp/độn phụ gia và không dùng làm phổ đơn chất (pure endmember) cho NNLS.",
                    recommended_action_en="Tag as composite/blend and exclude from pure-endmember NNLS basis sets.",
                )
            )
            issue_counts["COMPOSITE_IN_PURE_FOLDER"] += 1
            flagged_indices.add(idx)

    # 6. Exact / Near-Exact Duplicate Acquisition Detection (pairwise cosine >= threshold)
    valid_vec_indices = [i for i, v in enumerate(vecs) if v is not None]
    if len(valid_vec_indices) >= 2:
        mat = np.vstack([vecs[i] for i in valid_vec_indices])  # type: ignore[arg-type]
        sim_mat = mat @ mat.T
        seen_dup_target: set[int] = set()
        for a_pos in range(len(valid_vec_indices)):
            i = valid_vec_indices[a_pos]
            if i in seen_dup_target:
                continue
            for b_pos in range(a_pos + 1, len(valid_vec_indices)):
                j = valid_vec_indices[b_pos]
                if j in seen_dup_target:
                    continue
                cos_val = float(sim_mat[a_pos, b_pos])
                if cos_val >= duplicate_cosine_threshold:
                    seen_dup_target.add(j)
                    exp_j, rep_j = reports[j]
                    name_i = items[i][0]
                    name_j, fold_j, _ = items[j]
                    findings.append(
                        CorpusAuditFinding(
                            index=j,
                            sample_name=name_j,
                            folder_label=fold_j,
                            expected_family=exp_j,
                            predicted_tier=rep_j.verdict_tier,
                            predicted_family=rep_j.family_id,
                            predicted_species=rep_j.species_id,
                            calibrated_reliability=rep_j.calibrated_reliability,
                            issue_type="DUPLICATE_SPECTRUM",
                            severity="LOW",
                            duplicate_of=name_i,
                            cosine_similarity=round(cos_val, 6),
                            explanation_vi=(
                                f"Phổ trùng lặp gần như tuyệt đối với '{name_i}' "
                                f"(cosine = {cos_val:.6f} ≥ {duplicate_cosine_threshold:.4f}) — nguy cơ rò rỉ dữ liệu khi đánh giá CV."
                            ),
                            explanation_en=(
                                f"Near-identical duplicate of '{name_i}' "
                                f"(cosine = {cos_val:.6f} >= {duplicate_cosine_threshold:.4f}) — risks cross-validation leakage."
                            ),
                            recommended_action_vi="Gộp/loại trùng trước khi huấn luyện hoặc tính độ chính xác thống kê.",
                            recommended_action_en="Deduplicate prior to calibration or cross-validation benchmarking.",
                        )
                    )
                    issue_counts["DUPLICATE_SPECTRUM"] += 1
                    flagged_indices.add(j)

    clean_count = n - len(flagged_indices)
    parts_vi = [f"{k}: {v}" for k, v in sorted(issue_counts.items())]
    summary_vi = (
        f"Kiểm toán vệ sinh kho phổ hoàn tất trên {n} mẫu: {clean_count} mẫu sạch, "
        f"{len(flagged_indices)} mẫu cần rà soát ({len(findings)} cảnh báo: "
        + (", ".join(parts_vi) if parts_vi else "không có")
        + ")."
    )
    summary_en = (
        f"Corpus hygiene audit completed on {n} spectra: {clean_count} clean, "
        f"{len(flagged_indices)} flagged ({len(findings)} findings: "
        + (", ".join(parts_vi) if parts_vi else "none")
        + ")."
    )
    return CorpusAuditReport(
        total_scanned=n,
        clean_count=clean_count,
        flagged_sample_count=len(flagged_indices),
        finding_count=len(findings),
        issue_counts=dict(sorted(issue_counts.items())),
        tier_counts=dict(sorted(tier_counts.items())),
        findings=findings,
        summary_vi=summary_vi,
        summary_en=summary_en,
    )


def audit_corpus_directory(
    root_dir: str | Path,
    *,
    duplicate_cosine_threshold: float = 0.9995,
    enable_perturbation_audit: bool = True,
) -> CorpusAuditReport:
    """Recursively load spectra from a directory tree and run the corpus hygiene auditor."""
    root = Path(root_dir)
    if not root.exists() or not root.is_dir():
        raise FileNotFoundError(f"Corpus directory not found: {root}")
    root_resolved = root.resolve()

    items: list[tuple[str, str, Spectrum]] = []
    for path in sorted(root.rglob("*")):
        if not path.is_file():
            continue
        if path.suffix.lower() not in _SUPPORTED_EXTENSIONS:
            continue
        if not path.resolve().is_relative_to(root_resolved):
            continue
        try:
            spec = load_opus_file(path)
        except Exception:
            continue
        rel = path.relative_to(root)
        folder_label = rel.parent.as_posix() if rel.parent != Path(".") else root.name
        items.append((rel.as_posix(), folder_label, spec))

    return audit_corpus_spectra(
        items,
        duplicate_cosine_threshold=duplicate_cosine_threshold,
        enable_perturbation_audit=enable_perturbation_audit,
    )


def corpus_audit_to_dict(report: CorpusAuditReport) -> dict[str, Any]:
    """Serialize a CorpusAuditReport to a JSON-compatible dictionary."""
    return asdict(report)


def format_corpus_audit_report(report: CorpusAuditReport) -> str:
    """Format a CorpusAuditReport as a concise bilingual terminal report."""
    lines = [
        "=" * 74,
        "SPECTRA-AXIOM v0.10.0 — KIỂM TOÁN VỆ SINH KHO PHỔ (CORPUS HYGIENE AUDITOR)",
        "=" * 74,
        report.summary_vi,
        "",
        "Phân bố bậc nhận thức (Epistemic Tiers):",
    ]
    for tier, cnt in sorted(report.tier_counts.items()):
        lines.append(f"  - {tier}: {cnt}")
    if report.issue_counts:
        lines.append("")
        lines.append("Phân bố cảnh báo (Audit Findings):")
        for itype, cnt in sorted(report.issue_counts.items()):
            lines.append(f"  - {itype}: {cnt}")
    if report.findings:
        lines.append("")
        lines.append("Chi tiết các mẫu cần xử lý:")
        for f in report.findings:
            lines.append(
                f"  [{f.severity}] {f.issue_type} | {f.sample_name} (thư mục='{f.folder_label}', kỳ vọng={f.expected_family or 'N/A'})"
            )
            lines.append(f"      -> {f.explanation_vi}")
            lines.append(f"      -> Đề xuất: {f.recommended_action_vi}")
    lines.append("=" * 74)
    return "\n".join(lines)
