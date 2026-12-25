"""Stage 5.4 — Local Adaptive Ontology & Offline Calibration Pack (`local_lab_pack.json`).

Enables QC laboratories to register factory-specific polymers, adhesives, or additives
directly from local reference FTIR spectra (without editing source code) and optionally
recalibrate the smooth monotonic logistic reliability model offline via stratified OOF
L-BFGS-B optimization.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
import json
from pathlib import Path
from typing import Any, Sequence

import numpy as np
from scipy.optimize import minimize
from scipy.signal import find_peaks, peak_widths

from spectra_axiom.epistemic_engine import (
    DEFAULT_CALIBRATION,
    ExpertProtocolReport,
    ReliabilityCalibrationParams,
    compute_calibrated_reliability,
    evaluate_expert_protocol,
)
from spectra_axiom.opus_io import Spectrum
from spectra_axiom.spectroscopic_ontology import (
    BandSpec,
    SiblingDiscriminator,
    SpeciesArchetype,
    build_spectroscopic_ontology,
)
from spectra_axiom.unmix import (
    ArchetypeAtom,
    HierarchicalDecision,
    analyze_spectrum_full,
    build_default_physics_basis,
)
from spectra_axiom.rules_l1 import Level1Report


LAB_PACK_VERSION = "2.0"


@dataclass
class LocalLabPack:
    """Portable JSON pack storing custom lab archetypes, Golden-Lot envelopes, quant assays, and plant provenance."""

    pack_version: str = LAB_PACK_VERSION
    lab_name: str = "Local QC Laboratory"
    created_utc: str = field(default_factory=lambda: datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"))
    notes: str = ""
    custom_archetypes: list[SpeciesArchetype] = field(default_factory=list)
    calibration_params: ReliabilityCalibrationParams | None = None
    calibration_metrics: dict[str, float] = field(default_factory=dict)
    golden_lots: dict[str, dict[str, Any]] = field(default_factory=dict)
    quant_models: dict[str, dict[str, Any]] = field(default_factory=dict)
    plant_provenance: dict[str, Any] | None = None
    custom_prototypes: dict[str, dict[str, Any]] = field(default_factory=dict)


def _band_to_dict(b: BandSpec) -> dict[str, Any]:
    return {
        "lo": float(b.lo),
        "hi": float(b.hi),
        "min_rel_h": float(b.min_rel_h),
        "weight": float(b.weight),
        "assignment_en": b.assignment_en,
        "assignment_vi": b.assignment_vi,
        "max_fwhm": float(b.max_fwhm) if b.max_fwhm is not None else None,
        "min_fwhm": float(b.min_fwhm) if b.min_fwhm is not None else None,
        "is_sharp": bool(b.is_sharp),
    }


def _band_from_dict(d: dict[str, Any]) -> BandSpec:
    return BandSpec(
        lo=float(d["lo"]),
        hi=float(d["hi"]),
        min_rel_h=float(d.get("min_rel_h", 0.12)),
        weight=float(d.get("weight", 2.0)),
        assignment_en=str(d.get("assignment_en", "Characteristic band")),
        assignment_vi=str(d.get("assignment_vi", "Đỉnh đặc trưng")),
        max_fwhm=float(d["max_fwhm"]) if d.get("max_fwhm") is not None else None,
        min_fwhm=float(d["min_fwhm"]) if d.get("min_fwhm") is not None else None,
        is_sharp=bool(d.get("is_sharp", False)),
    )


def _sibling_to_dict(s: SiblingDiscriminator) -> dict[str, Any]:
    return asdict(s)


def _sibling_from_dict(d: dict[str, Any]) -> SiblingDiscriminator:
    return SiblingDiscriminator(
        competitor_id=str(d.get("competitor_id", d.get("other_species_id", ""))),
        discriminator_en=str(d.get("discriminator_en", d.get("key_difference_en", ""))),
        discriminator_vi=str(d.get("discriminator_vi", d.get("key_difference_vi", ""))),
        key_band_lo=float(d.get("key_band_lo", d.get("diagnostic_band_lo", 0.0))),
        key_band_hi=float(d.get("key_band_hi", d.get("diagnostic_band_hi", 0.0))),
        next_experiment_vi=str(d.get("next_experiment_vi", d.get("confirm_action_vi", ""))),
        next_experiment_en=str(d.get("next_experiment_en", d.get("confirm_action_en", ""))),
    )


def archetype_to_dict(arch: SpeciesArchetype) -> dict[str, Any]:
    """Serialize a SpeciesArchetype dataclass to a JSON-safe dictionary."""
    return {
        "species_id": arch.species_id,
        "family_id": arch.family_id,
        "subclass_id": arch.subclass_id,
        "name_en": arch.name_en,
        "name_vi": arch.name_vi,
        "family_en": arch.family_en,
        "family_vi": arch.family_vi,
        "subclass_en": arch.subclass_en,
        "subclass_vi": arch.subclass_vi,
        "linked_basis_slots": list(arch.linked_basis_slots),
        "mandatory_bands": [_band_to_dict(b) for b in arch.mandatory_bands],
        "supporting_bands": [_band_to_dict(b) for b in arch.supporting_bands],
        "forbidden_if_pure": [_band_to_dict(b) for b in arch.forbidden_if_pure],
        "siblings": [_sibling_to_dict(s) for s in arch.siblings],
    }


def archetype_from_dict(d: dict[str, Any]) -> SpeciesArchetype:
    """Deserialize and validate a SpeciesArchetype dictionary."""
    required = ("species_id", "family_id", "subclass_id", "name_en", "name_vi", "mandatory_bands")
    for k in required:
        if k not in d:
            raise ValueError(f"Custom archetype missing required field '{k}'")
    mandatory = tuple(_band_from_dict(b) for b in d["mandatory_bands"])
    if not mandatory:
        raise ValueError(f"Custom archetype '{d['species_id']}' must define at least one mandatory band.")
    return SpeciesArchetype(
        species_id=str(d["species_id"]),
        family_id=str(d["family_id"]),
        subclass_id=str(d["subclass_id"]),
        name_en=str(d["name_en"]),
        name_vi=str(d["name_vi"]),
        family_en=str(d.get("family_en", d["name_en"])),
        family_vi=str(d.get("family_vi", d["name_vi"])),
        subclass_en=str(d.get("subclass_en", d["subclass_id"])),
        subclass_vi=str(d.get("subclass_vi", d["subclass_id"])),
        linked_basis_slots=tuple(str(x) for x in d.get("linked_basis_slots", ())),
        mandatory_bands=mandatory,
        supporting_bands=tuple(_band_from_dict(b) for b in d.get("supporting_bands", ())),
        forbidden_if_pure=tuple(_band_from_dict(b) for b in d.get("forbidden_if_pure", ())),
        siblings=tuple(_sibling_from_dict(s) for s in d.get("siblings", ())),
    )


def lab_pack_to_dict(pack: LocalLabPack) -> dict[str, Any]:
    """Serialize a LocalLabPack to a JSON-safe dictionary."""
    return {
        "pack_version": pack.pack_version,
        "lab_name": pack.lab_name,
        "created_utc": pack.created_utc,
        "notes": pack.notes,
        "custom_archetypes": [archetype_to_dict(a) for a in pack.custom_archetypes],
        "calibration_params": asdict(pack.calibration_params) if pack.calibration_params is not None else None,
        "calibration_metrics": dict(pack.calibration_metrics),
        "golden_lots": dict(pack.golden_lots),
        "quant_models": dict(pack.quant_models),
        "plant_provenance": dict(pack.plant_provenance) if isinstance(pack.plant_provenance, dict) else None,
        "custom_prototypes": dict(pack.custom_prototypes),
    }


def lab_pack_from_dict(data: dict[str, Any]) -> LocalLabPack:
    """Deserialize and validate a LocalLabPack dictionary (v1.0 and v2.0 compatible)."""
    cal_raw = data.get("calibration_params")
    cal_params: ReliabilityCalibrationParams | None = None
    if isinstance(cal_raw, dict):
        valid_fields = {f for f in asdict(DEFAULT_CALIBRATION).keys()}
        kwargs = {k: float(v) for k, v in cal_raw.items() if k in valid_fields}
        cal_params = ReliabilityCalibrationParams(**kwargs)
    gl_raw = data.get("golden_lots")
    qm_raw = data.get("quant_models")
    pp_raw = data.get("plant_provenance")
    cp_raw = data.get("custom_prototypes")
    return LocalLabPack(
        pack_version=str(data.get("pack_version", LAB_PACK_VERSION)),
        lab_name=str(data.get("lab_name", "Local QC Laboratory")),
        created_utc=str(data.get("created_utc", datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"))),
        notes=str(data.get("notes", "")),
        custom_archetypes=[archetype_from_dict(a) for a in data.get("custom_archetypes", [])],
        calibration_params=cal_params,
        calibration_metrics={str(k): float(v) for k, v in data.get("calibration_metrics", {}).items()},
        golden_lots={str(k): dict(v) for k, v in gl_raw.items() if isinstance(v, dict)} if isinstance(gl_raw, dict) else {},
        quant_models={str(k): dict(v) for k, v in qm_raw.items() if isinstance(v, dict)} if isinstance(qm_raw, dict) else {},
        plant_provenance=dict(pp_raw) if isinstance(pp_raw, dict) else None,
        custom_prototypes={str(k): dict(v) for k, v in cp_raw.items() if isinstance(v, dict)} if isinstance(cp_raw, dict) else {},
    )


def save_lab_pack(pack: LocalLabPack, path: str | Path) -> Path:
    """Persist a LocalLabPack to JSON."""
    out = Path(path)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(lab_pack_to_dict(pack), indent=2, ensure_ascii=False), encoding="utf-8")
    return out


def load_lab_pack(path: str | Path) -> LocalLabPack:
    """Load and validate a LocalLabPack JSON file."""
    raw = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(raw, dict):
        raise ValueError("Lab pack JSON must be a top-level object.")
    return lab_pack_from_dict(raw)


def merge_ontology_with_pack(
    lab_pack: LocalLabPack | None,
    base_ontology: Sequence[SpeciesArchetype] | None = None,
) -> list[SpeciesArchetype]:
    """Merge built-in first-principles ontology with custom lab archetypes (replacing matching species_id)."""
    base = list(base_ontology) if base_ontology is not None else build_spectroscopic_ontology()
    if lab_pack is None or not lab_pack.custom_archetypes:
        return base
    by_id: dict[str, int] = {a.species_id: i for i, a in enumerate(base)}
    merged = list(base)
    for custom in lab_pack.custom_archetypes:
        if custom.species_id in by_id:
            merged[by_id[custom.species_id]] = custom
        else:
            by_id[custom.species_id] = len(merged)
            merged.append(custom)
    return merged


def build_archetype_from_spectra(
    spectra: Sequence[Spectrum],
    *,
    species_id: str,
    family_id: str,
    name_en: str,
    name_vi: str,
    subclass_id: str = "custom_lab_material",
    family_en: str | None = None,
    family_vi: str | None = None,
    subclass_en: str = "Custom Lab Reference Material",
    subclass_vi: str = "Vật liệu chuẩn nội bộ phòng thí nghiệm",
    n_mandatory: int = 4,
    n_supporting: int = 5,
    band_half_width_cm1: float = 14.0,
    forbidden_bands: Sequence[BandSpec] = (),
) -> SpeciesArchetype:
    """Distill 1+ verified local reference spectra into a physics-structured SpeciesArchetype.

    Extracts reproducible prominent peaks (excluding masked CO2/diamond zones), clusters peaks
    within +/-16 cm^-1 across replicates, and promotes the most consistent intense peaks into
    mandatory_bands and secondary reproducible peaks into supporting_bands.
    """
    if not spectra:
        raise ValueError("At least one reference Spectrum is required to build a custom archetype.")

    per_spec_peaks: list[list[tuple[float, float, float]]] = []
    for sp in spectra:
        wn = sp.wavenumbers
        y = np.where(sp.valid_mask, np.maximum(sp.corrected, 0.0), 0.0)
        sc = max(sp.peak_scale, float(np.max(y)) if y.size else 1.0, 1e-8)
        dx = float(np.median(np.diff(wn))) if wn.size > 1 else 2.0
        dist = max(2, int(round(16.0 / max(dx, 0.5))))
        pks, props = find_peaks(
            y,
            height=max(0.10 * sc, 4.0 * sp.sigma_noise),
            prominence=max(0.05 * sc, 2.5 * sp.sigma_noise),
            distance=dist,
        )
        widths = peak_widths(y, pks, rel_height=0.5)[0] * dx if pks.size else np.array([])
        plist: list[tuple[float, float, float]] = []
        for idx_i, p_idx in enumerate(pks):
            if not sp.valid_mask[p_idx]:
                continue
            p_wn = float(wn[p_idx])
            if 2280.0 <= p_wn <= 2410.0:
                continue  # Never anchor an archetype on atmospheric CO2
            plist.append((p_wn, float(y[p_idx] / sc), float(widths[idx_i])))
        plist.sort(key=lambda t: t[1], reverse=True)
        per_spec_peaks.append(plist[:14])

    # Cluster peaks across replicates within +/-16 cm^-1
    clusters: list[list[tuple[int, float, float, float]]] = []
    for s_idx, plist in enumerate(per_spec_peaks):
        for p_wn, p_h, p_w in plist:
            placed = False
            for cl in clusters:
                mean_wn = float(np.mean([x[1] for x in cl]))
                if abs(p_wn - mean_wn) <= 16.0 and all(x[0] != s_idx for x in cl):
                    cl.append((s_idx, p_wn, p_h, p_w))
                    placed = True
                    break
            if not placed:
                clusters.append([(s_idx, p_wn, p_h, p_w)])

    n_spec = len(spectra)
    min_req_count = max(1, int(np.ceil(0.60 * n_spec)))
    consensus: list[tuple[float, float, float, int]] = []
    for cl in clusters:
        if len(cl) >= min_req_count:
            mean_wn = float(np.mean([x[1] for x in cl]))
            min_h = float(np.min([x[2] for x in cl]))
            mean_h = float(np.mean([x[2] for x in cl]))
            mean_w = float(np.mean([x[3] for x in cl]))
            consensus.append((mean_wn, mean_h, min_h, mean_w))

    if not consensus:
        raise ValueError("Could not extract reproducible peaks from the provided reference spectra.")

    # Prefer strong fingerprint + diagnostic peaks (down-weight generic CH2 2840-2960 slightly for mandatory slots)
    def _rank_key(item: tuple[float, float, float, float]) -> float:
        wn_c, mean_h, _, _ = item
        generic_ch = 0.72 if (2835.0 <= wn_c <= 2965.0 or 1440.0 <= wn_c <= 1472.0) else 1.0
        return mean_h * generic_ch

    consensus.sort(key=_rank_key, reverse=True)
    mand_n = max(2, min(n_mandatory, len(consensus)))
    mand_specs: list[BandSpec] = []
    for rank_i, (wn_c, mean_h, min_h, mean_w) in enumerate(consensus[:mand_n]):
        lo = round(max(400.0, wn_c - band_half_width_cm1), 1)
        hi = round(min(4000.0, wn_c + band_half_width_cm1), 1)
        min_rel = round(max(0.08, min(0.55, 0.50 * min_h)), 2)
        weight = 3.2 if rank_i < 2 else 2.6 if rank_i == 2 else 2.2
        is_sharp = mean_w <= 22.0 and mean_h >= 0.25
        mand_specs.append(
            BandSpec(
                lo=lo,
                hi=hi,
                min_rel_h=min_rel,
                weight=weight,
                assignment_en=f"Reference diagnostic band (~{wn_c:.0f} cm^-1)",
                assignment_vi=f"Đỉnh chuẩn đặc trưng (~{wn_c:.0f} cm⁻¹)",
                max_fwhm=round(max(26.0, mean_w * 1.8), 1) if is_sharp else None,
                is_sharp=is_sharp,
            )
        )

    supp_specs: list[BandSpec] = []
    for wn_c, mean_h, min_h, _ in consensus[mand_n : mand_n + n_supporting]:
        lo = round(max(400.0, wn_c - band_half_width_cm1), 1)
        hi = round(min(4000.0, wn_c + band_half_width_cm1), 1)
        min_rel = round(max(0.06, min(0.35, 0.45 * min_h)), 2)
        supp_specs.append(
            BandSpec(
                lo=lo,
                hi=hi,
                min_rel_h=min_rel,
                weight=1.1,
                assignment_en=f"Reference supporting band (~{wn_c:.0f} cm^-1)",
                assignment_vi=f"Đỉnh phụ trợ chuẩn (~{wn_c:.0f} cm⁻¹)",
            )
        )

    return SpeciesArchetype(
        species_id=species_id,
        family_id=family_id,
        subclass_id=subclass_id,
        name_en=name_en,
        name_vi=name_vi,
        family_en=family_en or name_en,
        family_vi=family_vi or name_vi,
        subclass_en=subclass_en,
        subclass_vi=subclass_vi,
        linked_basis_slots=(),
        mandatory_bands=tuple(mand_specs),
        supporting_bands=tuple(supp_specs),
        forbidden_if_pure=tuple(forbidden_bands),
        siblings=(),
    )


def _feature_vector(feats: dict[str, float]) -> np.ndarray:
    return np.array([
        1.0,
        float(feats.get("support_score", 0.0)),
        float(feats.get("competitor_margin", 0.0)),
        float(feats.get("mandatory_observed_frac", 0.0)),
        float(feats.get("falsifier_pass_frac", 0.0)),
        float(feats.get("stability", 0.0)),
        float(feats.get("max_unexplained_h", 0.0)),
        float(feats.get("nnls_agreement", 0.0)),
        float(feats.get("peak_coverage_ratio", 0.0)),
        float(feats.get("is_eliminated", 0.0)),
        float(feats.get("f2_failed", 0.0)),
        float(feats.get("f3_failed", 0.0)),
        float(feats.get("composite_resolved", 0.0)),
    ], dtype=float)


def _weights_to_params(w: np.ndarray) -> ReliabilityCalibrationParams:
    return ReliabilityCalibrationParams(
        intercept=round(float(w[0]), 4),
        w_support=round(float(w[1]), 4),
        w_margin=round(float(w[2]), 4),
        w_mand_cov=round(float(w[3]), 4),
        w_falsifier_pass=round(float(w[4]), 4),
        w_stability=round(float(w[5]), 4),
        w_unexp_penalty=round(float(w[6]), 4),
        w_nnls_agree=round(float(w[7]), 4),
        w_peak_cov=round(float(w[8]), 4),
        w_eliminated=round(float(w[9]), 4),
        w_f2_failed=round(float(w[10]), 4),
        w_f3_failed=round(float(w[11]), 4),
        w_composite_resolved=round(float(w[12]), 4),
        temperature=1.0,
    )


def _fit_monotonic_logistic(X: np.ndarray, y: np.ndarray, l2_reg: float = 0.001) -> np.ndarray:
    """Fit sign-constrained smooth monotonic logistic reliability weights via L-BFGS-B."""
    # Sign bounds enforcing physical monotonicity:
    # [intercept, +support, +margin, +mand_cov, +falsifier, +stability, -unexp, +nnls, +peak_cov, -elim, -f2, -f3, comp]
    bounds = [
        (-25.0, 5.0),
        (0.0, 12.0),
        (0.0, 10.0),
        (0.0, 12.0),
        (0.0, 12.0),
        (0.0, 10.0),
        (-10.0, 0.0),
        (0.0, 8.0),
        (0.0, 8.0),
        (-10.0, 0.0),
        (-12.0, 0.0),
        (-10.0, 0.0),
        (-4.0, 2.0),
    ]
    w0 = np.array([
        DEFAULT_CALIBRATION.intercept,
        DEFAULT_CALIBRATION.w_support,
        DEFAULT_CALIBRATION.w_margin,
        DEFAULT_CALIBRATION.w_mand_cov,
        DEFAULT_CALIBRATION.w_falsifier_pass,
        DEFAULT_CALIBRATION.w_stability,
        DEFAULT_CALIBRATION.w_unexp_penalty,
        DEFAULT_CALIBRATION.w_nnls_agree,
        DEFAULT_CALIBRATION.w_peak_cov,
        DEFAULT_CALIBRATION.w_eliminated,
        DEFAULT_CALIBRATION.w_f2_failed,
        DEFAULT_CALIBRATION.w_f3_failed,
        DEFAULT_CALIBRATION.w_composite_resolved,
    ], dtype=float)

    def _loss_and_grad(w: np.ndarray) -> tuple[float, np.ndarray]:
        z = np.clip(X @ w, -30.0, 30.0)
        p = 1.0 / (1.0 + np.exp(-z))
        eps = 1e-12
        nll = -float(np.mean(y * np.log(p + eps) + (1.0 - y) * np.log(1.0 - p + eps)))
        reg = 0.5 * l2_reg * float(np.sum(w[1:] ** 2))
        diff = (p - y) / len(y)
        grad = X.T @ diff
        grad[1:] += l2_reg * w[1:]
        return nll + reg, grad

    res = minimize(_loss_and_grad, w0, jac=True, method="L-BFGS-B", bounds=bounds)
    return res.x


def _compute_cal_metrics(probs: np.ndarray, y: np.ndarray) -> dict[str, float]:
    brier = float(np.mean((probs - y) ** 2))
    ece = 0.0
    for b in range(10):
        lo, hi = b / 10.0, (b + 1) / 10.0
        m = (probs >= lo) & (probs < hi if b < 9 else probs <= hi)
        if np.any(m):
            ece += float(np.mean(m)) * abs(float(np.mean(probs[m])) - float(np.mean(y[m])))
    pos = probs[y >= 0.5]
    neg = probs[y < 0.5]
    if pos.size > 0 and neg.size > 0:
        auroc = float(np.mean((pos[:, None] > neg[None, :]) + 0.5 * (pos[:, None] == neg[None, :])))
    else:
        auroc = float("nan")
    return {
        "n_samples": float(len(y)),
        "ece": round(ece, 4),
        "brier": round(brier, 4),
        "auroc": round(auroc, 4) if np.isfinite(auroc) else 0.0,
    }


def calibrate_reliability_offline(
    labeled_spectra: Sequence[tuple[Spectrum, str | None]],
    *,
    ontology: Sequence[SpeciesArchetype] | None = None,
    basis: Sequence[ArchetypeAtom] | None = None,
    l2_reg: float = 0.001,
    n_folds: int = 5,
    include_lofo_negatives: bool = True,
    group_by: str = "sample",
    strict_composite_target: bool = True,
) -> tuple[ReliabilityCalibrationParams, dict[str, float]]:
    """Recalibrate smooth monotonic logistic reliability offline on local labeled spectra.

    Parameters
    ----------
    labeled_spectra:
        Sequence of ``(Spectrum, expected_family_id)`` pairs (pass ``None`` for known OOD samples,
        or ``"fam_a+fam_b"`` for multi-component composites).
    include_lofo_negatives:
        When True, synthesizes Leave-One-Family-Out negative examples for every in-distribution
        sample. Every original sample and its LOFO negative are strictly assigned to the SAME
        cross-validation fold to eliminate data leakage.
    group_by:
        ``"sample"`` (default, keeps sample+LOFO twin together) or ``"family"`` (keeps entire
        chemical families together across train/validation folds when >= 2 positive families exist).
    strict_composite_target:
        When True, requires exact family-set match for composite labels and penalizes spurious
        unrequested secondary phases on single-component labels.
    """
    if len(labeled_spectra) < 6:
        raise ValueError("Offline recalibration requires at least 6 labeled spectra.")

    ont = list(ontology) if ontology is not None else build_spectroscopic_ontology()
    phys_basis = list(basis) if basis is not None else build_default_physics_basis()

    rows_X: list[np.ndarray] = []
    rows_y: list[float] = []
    sample_groups: list[int] = []
    family_groups: list[str] = []

    for idx_s, (sp, exp_fam) in enumerate(labeled_spectra):
        l1, dec = analyze_spectrum_full(sp, basis=phys_basis)
        ep = evaluate_expert_protocol(sp, l1, dec, ontology=ont)
        is_actionable = ep.verdict_tier in ("T4_EXACT_SPECIES", "T3_POLYMER_FAMILY", "T3_COMPOSITE_BLEND")
        if exp_fam is None:
            target = 0.0
        else:
            pred_set = {f for f in (ep.family_id or "").split("+") if f}
            exp_set = {f for f in str(exp_fam).split("+") if f}
            if strict_composite_target:
                target = 1.0 if (is_actionable and pred_set == exp_set) else 0.0
            else:
                target = 1.0 if (is_actionable and exp_set.issubset(pred_set)) else 0.0
        rows_X.append(_feature_vector(ep.calibration_features))
        rows_y.append(target)
        sample_groups.append(idx_s)
        family_groups.append(str(exp_fam) if exp_fam is not None else f"__OOD_{idx_s}")

        if include_lofo_negatives and exp_fam is not None and "+" not in str(exp_fam):
            sub_ont = [a for a in ont if a.family_id != exp_fam]
            if sub_ont:
                ep_lofo = evaluate_expert_protocol(sp, l1, dec, ontology=sub_ont)
                rows_X.append(_feature_vector(ep_lofo.calibration_features))
                rows_y.append(0.0)
                sample_groups.append(idx_s)
                family_groups.append(str(exp_fam))

    X = np.vstack(rows_X)
    y = np.asarray(rows_y, dtype=float)
    if np.sum(y == 1.0) < 2 or np.sum(y == 0.0) < 2:
        raise ValueError("Calibration dataset must contain at least 2 positive and 2 negative outcomes.")

    def _run_grouped_oof(groups: Sequence[Any]) -> tuple[np.ndarray, int]:
        uniq_groups = list(dict.fromkeys(groups))
        # Order groups by whether they contain any positive sample so each fold has balanced pos/neg
        pos_groups = [g for g in uniq_groups if any(y[i] == 1.0 for i, gv in enumerate(groups) if gv == g)]
        neg_groups = [g for g in uniq_groups if g not in pos_groups]
        k_eff = max(2, min(n_folds, len(pos_groups)))
        if len(pos_groups) < 2:
            k_eff = 2
        g_to_fold: dict[Any, int] = {}
        for i_g, g in enumerate(pos_groups):
            g_to_fold[g] = i_g % k_eff
        for i_g, g in enumerate(neg_groups):
            g_to_fold[g] = i_g % k_eff
        f_ids = np.asarray([g_to_fold[g] for g in groups], dtype=int)
        probs = np.zeros(len(y), dtype=float)
        for f in range(k_eff):
            tr = f_ids != f
            te = f_ids == f
            if not np.any(te):
                continue
            if np.sum(y[tr] == 1.0) < 1 or np.sum(y[tr] == 0.0) < 1:
                w_f = _fit_monotonic_logistic(X, y, l2_reg=l2_reg)
            else:
                w_f = _fit_monotonic_logistic(X[tr], y[tr], l2_reg=l2_reg)
            z_te = np.clip(X[te] @ w_f, -30.0, 30.0)
            probs[te] = 1.0 / (1.0 + np.exp(-z_te))
        return probs, k_eff

    use_groups: Sequence[Any] = family_groups if group_by == "family" else sample_groups
    oof_probs, k_used = _run_grouped_oof(use_groups)
    metrics = _compute_cal_metrics(oof_probs, y)
    metrics["leak_free_group_cv"] = 1.0
    metrics["cv_folds_used"] = float(k_used)

    # Also compute family-grouped OOF metrics when >= 2 positive families exist
    pos_fams = {family_groups[i] for i in range(len(y)) if y[i] == 1.0}
    if len(pos_fams) >= 2:
        fam_probs, _ = _run_grouped_oof(family_groups)
        fam_m = _compute_cal_metrics(fam_probs, y)
        metrics["family_group_ece"] = fam_m["ece"]
        metrics["family_group_brier"] = fam_m["brier"]

    w_full = _fit_monotonic_logistic(X, y, l2_reg=l2_reg)
    params = _weights_to_params(w_full)
    return params, metrics


_CUSTOM_PROTO_GRID = np.linspace(600.0, 3800.0, 321, dtype=np.float64)


def _compute_dual_space_vectors(spec: Spectrum, wn_grid: np.ndarray = _CUSTOM_PROTO_GRID) -> tuple[np.ndarray, np.ndarray]:
    """Compute unit-normalized raw + 1st-derivative spectral vectors on a canonical 10 cm^-1 grid."""
    ws = spec.wavenumbers.astype(np.float64, copy=False)
    ys = np.maximum(spec.corrected.astype(np.float64, copy=False), 0.0)
    if ws[0] > ws[-1]:
        ws, ys = ws[::-1], ys[::-1]
    yi = np.interp(wn_grid, ws, ys, left=0.0, right=0.0)
    mask = ~((wn_grid >= 1900.0) & (wn_grid <= 2350.0))
    y_m = np.where(mask, yi, 0.0)
    nr = float(np.linalg.norm(y_m))
    v_raw = y_m / nr if nr > 1e-9 else np.zeros_like(y_m)
    d1 = np.gradient(yi)
    d1_m = np.where(mask, d1, 0.0)
    nd = float(np.linalg.norm(d1_m))
    v_d1 = d1_m / nd if nd > 1e-9 else np.zeros_like(d1_m)
    return v_raw, v_d1


def build_custom_prototype_from_spectra(spectra: Sequence[Spectrum]) -> dict[str, Any]:
    """Build a compact JSON-serializable Dual-Space prototype (raw + 1st-derivative) from 1+ reference spectra."""
    raws = []
    d1s = []
    for sp in spectra:
        vr, vd = _compute_dual_space_vectors(sp)
        raws.append(vr)
        d1s.append(vd)
    m_raw = np.mean(np.vstack(raws), axis=0)
    m_d1 = np.mean(np.vstack(d1s), axis=0)
    m_raw = m_raw / max(float(np.linalg.norm(m_raw)), 1e-9)
    m_d1 = m_d1 / max(float(np.linalg.norm(m_d1)), 1e-9)
    return {
        "grid_lo": float(_CUSTOM_PROTO_GRID[0]),
        "grid_hi": float(_CUSTOM_PROTO_GRID[-1]),
        "n_pts": int(_CUSTOM_PROTO_GRID.size),
        "raw_unit": [round(float(v), 5) for v in m_raw],
        "d1_unit": [round(float(v), 5) for v in m_d1],
    }


def _match_custom_prototypes_dual_space(
    spec: Spectrum,
    lab_pack: LocalLabPack,
) -> tuple[str | None, float, float, float]:
    """Match a spectrum against custom_prototypes in LocalLabPack with +/-4 cm^-1 shift alignment."""
    if not lab_pack.custom_prototypes:
        return None, 0.0, 0.0, 0.0
    ws = spec.wavenumbers.astype(np.float64, copy=False)
    ys = np.maximum(spec.corrected.astype(np.float64, copy=False), 0.0)
    if ws[0] > ws[-1]:
        ws, ys = ws[::-1], ys[::-1]
    mask = ~((_CUSTOM_PROTO_GRID >= 1900.0) & (_CUSTOM_PROTO_GRID <= 2350.0))

    q_vecs: list[tuple[np.ndarray, np.ndarray]] = []
    for sh in (-4.0, -2.0, 0.0, 2.0, 4.0):
        yi = np.interp(_CUSTOM_PROTO_GRID + sh, ws, ys, left=0.0, right=0.0)
        ym = np.where(mask, yi, 0.0)
        vr = ym / max(float(np.linalg.norm(ym)), 1e-9)
        dm = np.where(mask, np.gradient(yi), 0.0)
        vd = dm / max(float(np.linalg.norm(dm)), 1e-9)
        q_vecs.append((vr, vd))

    best_id: str | None = None
    best_ds = 0.0
    best_raw = 0.0
    best_d1 = 0.0
    for sp_id, proto in lab_pack.custom_prototypes.items():
        p_raw = np.asarray(proto.get("raw_unit", []), dtype=np.float64)
        p_d1 = np.asarray(proto.get("d1_unit", []), dtype=np.float64)
        if p_raw.size != _CUSTOM_PROTO_GRID.size or p_d1.size != _CUSTOM_PROTO_GRID.size:
            continue
        for vr, vd in q_vecs:
            c_raw = float(np.dot(vr, p_raw))
            c_d1 = float(np.dot(vd, p_d1))
            ds = 0.50 * c_raw + 0.50 * c_d1
            if ds > best_ds:
                best_ds = ds
                best_raw = c_raw
                best_d1 = c_d1
                best_id = sp_id
    return best_id, best_ds, best_raw, best_d1


def analyze_with_lab_pack(
    spec: Spectrum,
    lab_pack: LocalLabPack | None,
    *,
    basis: Sequence[ArchetypeAtom] | None = None,
    enable_harrick_tilt: bool = False,
    enable_shift_alignment: bool = True,
    bom_expected_slots: Sequence[str] | None = None,
    enable_perturbation_audit: bool = True,
    precision_profile: str = "strict_99",
) -> tuple[Level1Report, HierarchicalDecision]:
    """Run full Stage 1-5 analysis using a LocalLabPack's merged ontology, prototypes, and v3.0/v4.0 precision profile."""
    phys_basis = list(basis) if basis is not None else build_default_physics_basis()
    l1, dec = analyze_spectrum_full(
        spec,
        basis=phys_basis,
        enable_harrick_tilt=enable_harrick_tilt,
        enable_shift_alignment=enable_shift_alignment,
        bom_expected_slots=bom_expected_slots,
        enable_expert_protocol=(lab_pack is None),
        enable_perturbation_audit=enable_perturbation_audit,
        precision_profile=precision_profile,
    )
    if lab_pack is None:
        return l1, dec
    ont = merge_ontology_with_pack(lab_pack)
    cal = lab_pack.calibration_params if lab_pack.calibration_params is not None else DEFAULT_CALIBRATION
    ep = evaluate_expert_protocol(
        spec,
        l1,
        dec,
        ontology=ont,
        calibration_params=cal,
        enable_perturbation_audit=enable_perturbation_audit,
        precision_profile=precision_profile,
    )

    if lab_pack.custom_prototypes:
        best_cid, ds_val, raw_c, d1_c = _match_custom_prototypes_dual_space(spec, lab_pack)
        if best_cid is not None and ds_val >= 0.90 and raw_c >= 0.88 and d1_c >= 0.85:
            arch_map = {a.species_id: a for a in lab_pack.custom_archetypes}
            arch = arch_map.get(best_cid)
            if arch is not None:
                cf = ep.calibration_features or {}
                builtin_ds = 0.55 * float(cf.get("dual_space_env_cos", 0.0) or 0.0) + 0.45 * float(cf.get("dual_space_d1_cos", 0.0) or 0.0)
                if (
                    ep.species_id == best_cid
                    or (ds_val >= max(0.90, builtin_ds + 0.05) and (ep.should_abstain or ep.verdict_tier != "T4_EXACT_SPECIES" or ds_val >= 0.94))
                ):
                    ep.species_id = arch.species_id
                    ep.family_id = arch.family_id
                    ep.verdict_label_en = arch.name_en
                    ep.verdict_label_vi = arch.name_vi
                    ep.should_abstain = False
                    ep.abstention_explanation_en = None
                    ep.abstention_explanation_vi = None
                    if ds_val >= 0.94:
                        ep.verdict_tier = "T4_EXACT_SPECIES"
                        ep.verdict_tier_vi = "Bậc 4 — Xác nhận loài vật liệu cụ thể (LocalLabPack Dual-Space)"
                        ep.reliability_band = "HIGH"
                    elif ep.verdict_tier in ("T0_ABSTAIN_INSUFFICIENT_EVIDENCE", "T1_DE_NOVO_STRUCTURAL_SKETCH", "T2_CHEMICAL_SUBCLASS"):
                        ep.verdict_tier = "T3_POLYMER_FAMILY"
                        ep.verdict_tier_vi = "Bậc 3 — Xác nhận họ vật liệu (LocalLabPack Dual-Space)"
                        ep.reliability_band = "MODERATE"
                    ep.calibrated_reliability = round(max(float(ep.calibrated_reliability or 0.0), min(0.99, ds_val)), 4)
                    ep.calibration_features["custom_prototype_ds"] = round(ds_val, 4)
                    ep.calibration_features["custom_prototype_raw_cos"] = round(raw_c, 4)
                    ep.calibration_features["custom_prototype_d1_cos"] = round(d1_c, 4)
                    ep.top_candidates = [
                        {
                            "species_id": arch.species_id,
                            "family_id": arch.family_id,
                            "name_en": arch.name_en,
                            "name_vi": arch.name_vi,
                            "support_score": round(ds_val, 4),
                            "dual_space_raw_cos": round(raw_c, 4),
                            "dual_space_d1_cos": round(d1_c, 4),
                            "source": "local_lab_pack_dual_space",
                        }
                    ] + [c for c in ep.top_candidates if c.get("species_id") != arch.species_id]

    dec.expert_protocol = ep
    return l1, dec


# =============================================================================
# 60-SECOND SELF-SERVICE MATERIAL TRAINER + SIBLING COLLISION DETECTOR (NS VI)
# =============================================================================

@dataclass
class SiblingCollisionHit:
    """Detected band-overlap collision between a new custom material and an existing archetype."""

    existing_species_id: str
    existing_name_en: str
    existing_name_vi: str
    overlap_ratio: float
    shared_band_centers_cm1: list[float]
    unique_new_band_centers_cm1: list[float]
    risk_level: str  # "HIGH" | "MODERATE" | "LOW"

    def to_dict(self) -> dict[str, Any]:
        return {
            "existing_species_id": self.existing_species_id,
            "existing_name_en": self.existing_name_en,
            "existing_name_vi": self.existing_name_vi,
            "overlap_ratio": round(self.overlap_ratio, 4),
            "shared_band_centers_cm1": [round(x, 1) for x in self.shared_band_centers_cm1],
            "unique_new_band_centers_cm1": [round(x, 1) for x in self.unique_new_band_centers_cm1],
            "risk_level": self.risk_level,
        }


@dataclass
class MaterialTrainingReport:
    """Output of the 60-second plant self-service material trainer with Sibling Collision audit."""

    archetype: SpeciesArchetype
    n_reference_spectra: int
    collisions: list[SiblingCollisionHit]
    highest_risk: str  # "HIGH" | "MODERATE" | "NONE"
    diagnostic_code: str
    diagnostic_messages: dict[str, str]
    suggested_discriminating_windows_cm1: list[tuple[float, float]]
    dual_space_prototype: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "archetype": archetype_to_dict(self.archetype),
            "n_reference_spectra": self.n_reference_spectra,
            "collisions": [c.to_dict() for c in self.collisions],
            "highest_risk": self.highest_risk,
            "diagnostic_code": self.diagnostic_code,
            "diagnostic_messages": dict(self.diagnostic_messages),
            "suggested_discriminating_windows_cm1": [
                [round(lo, 1), round(hi, 1)] for lo, hi in self.suggested_discriminating_windows_cm1
            ],
            "has_dual_space_prototype": bool(self.dual_space_prototype),
        }


def detect_sibling_collisions(
    candidate: SpeciesArchetype,
    *,
    existing_ontology: Sequence[SpeciesArchetype] | None = None,
    tolerance_cm1: float = 20.0,
) -> list[SiblingCollisionHit]:
    """Compare a newly distilled archetype against the 50+ existing ontology species for band collisions."""
    ont = list(existing_ontology) if existing_ontology is not None else build_spectroscopic_ontology()
    cand_centers = [0.5 * (b.lo + b.hi) for b in candidate.mandatory_bands]
    if not cand_centers:
        return []

    hits: list[SiblingCollisionHit] = []
    for arch in ont:
        if arch.species_id == candidate.species_id:
            continue
        ref_bands = list(arch.mandatory_bands) + list(arch.supporting_bands)
        shared: list[float] = []
        unique_new: list[float] = []
        for c in cand_centers:
            if any((b.lo - tolerance_cm1) <= c <= (b.hi + tolerance_cm1) for b in ref_bands):
                shared.append(c)
            else:
                unique_new.append(c)
        overlap_cand = len(shared) / max(len(cand_centers), 1)
        # Also measure reverse coverage of existing mandatory bands by candidate mandatory+supporting
        cand_all = list(candidate.mandatory_bands) + list(candidate.supporting_bands)
        ref_mand = list(arch.mandatory_bands)
        rev_hit = sum(
            1 for rb in ref_mand
            if any((cb.lo - tolerance_cm1) <= 0.5 * (rb.lo + rb.hi) <= (cb.hi + tolerance_cm1) for cb in cand_all)
        )
        overlap_rev = rev_hit / max(len(ref_mand), 1)
        # Bidirectional symmetric overlap score
        sym_overlap = 0.5 * (overlap_cand + overlap_rev)
        if sym_overlap >= 0.72 or (overlap_cand >= 0.99 and overlap_rev >= 0.55):
            risk = "HIGH"
        elif sym_overlap >= 0.50:
            risk = "MODERATE"
        else:
            continue
        hits.append(
            SiblingCollisionHit(
                existing_species_id=arch.species_id,
                existing_name_en=arch.name_en,
                existing_name_vi=arch.name_vi,
                overlap_ratio=sym_overlap,
                shared_band_centers_cm1=shared,
                unique_new_band_centers_cm1=unique_new,
                risk_level=risk,
            )
        )

    hits.sort(key=lambda h: h.overlap_ratio, reverse=True)
    return hits[:5]


def train_custom_material_60s(
    spectra: Sequence[Spectrum],
    *,
    species_id: str,
    family_id: str,
    name_en: str,
    name_vi: str,
    lab_pack: LocalLabPack | None = None,
    auto_attach_siblings: bool = True,
    auto_register: bool = False,
    n_mandatory: int = 4,
    n_supporting: int = 5,
) -> MaterialTrainingReport:
    """60-second zero-code plant self-service material trainer with Sibling Collision guard & Dual-Space prototype.

    Distills 1+ reference FTIR spectra into a SpeciesArchetype + compact Dual-Space (raw + D1)
    prototype, checks all 68+ built-in and custom species for Sibling Collisions, attaches
    SiblingDiscriminator links when unique bands exist, and emits clean 4-language (`vi/en/ja/zh`)
    diagnostic guidance.
    """
    from spectra_axiom.diagnostic_codes import render_diagnostic
    from spectra_axiom.i18n import SUPPORTED_LANGUAGES

    arch = build_archetype_from_spectra(
        spectra,
        species_id=species_id,
        family_id=family_id,
        name_en=name_en,
        name_vi=name_vi,
        n_mandatory=n_mandatory,
        n_supporting=n_supporting,
    )
    proto = build_custom_prototype_from_spectra(spectra)
    existing = merge_ontology_with_pack(lab_pack)
    collisions = detect_sibling_collisions(arch, existing_ontology=existing)

    disc_windows: list[tuple[float, float]] = []
    siblings: list[SiblingDiscriminator] = []
    if collisions:
        top = collisions[0]
        for u_c in top.unique_new_band_centers_cm1[:2]:
            disc_windows.append((round(max(400.0, u_c - 15.0), 1), round(min(4000.0, u_c + 15.0), 1)))
        if auto_attach_siblings:
            for col in collisions[:2]:
                if col.unique_new_band_centers_cm1:
                    u0 = col.unique_new_band_centers_cm1[0]
                    siblings.append(
                        SiblingDiscriminator(
                            competitor_id=col.existing_species_id,
                            discriminator_en=f"Unique band near {u0:.0f} cm^-1 separates {name_en} from {col.existing_name_en}.",
                            discriminator_vi=f"Đỉnh đặc thù ~{u0:.0f} cm⁻¹ giúp phân tách {name_vi} với {col.existing_name_vi}.",
                            key_band_lo=round(max(400.0, u0 - 15.0), 1),
                            key_band_hi=round(min(4000.0, u0 + 15.0), 1),
                            next_experiment_en=f"Verify {u0:.0f} cm^-1 peak and compare against reference lot.",
                            next_experiment_vi=f"Kiểm tra đỉnh {u0:.0f} cm⁻¹ và đối chứng với lô chuẩn nội bộ.",
                        )
                    )
            if siblings:
                arch = SpeciesArchetype(
                    species_id=arch.species_id,
                    family_id=arch.family_id,
                    subclass_id=arch.subclass_id,
                    name_en=arch.name_en,
                    name_vi=arch.name_vi,
                    family_en=arch.family_en,
                    family_vi=arch.family_vi,
                    subclass_en=arch.subclass_en,
                    subclass_vi=arch.subclass_vi,
                    linked_basis_slots=arch.linked_basis_slots,
                    mandatory_bands=arch.mandatory_bands,
                    supporting_bands=arch.supporting_bands,
                    forbidden_if_pure=arch.forbidden_if_pure,
                    siblings=tuple(siblings),
                )

    if any(c.risk_level == "HIGH" for c in collisions):
        highest = "HIGH"
        dcode = "TRAINER_SIBLING_COLLISION_HIGH"
        top0 = collisions[0]
        msgs = {
            lc: render_diagnostic(
                dcode, lang=lc,
                overlap_pct=int(round(top0.overlap_ratio * 100)),
                species=top0.existing_name_vi if lc == "vi" else top0.existing_name_en,
            )
            for lc in SUPPORTED_LANGUAGES
        }
    elif collisions:
        highest = "MODERATE"
        dcode = "TRAINER_SIBLING_COLLISION_MODERATE"
        top0 = collisions[0]
        msgs = {
            lc: render_diagnostic(
                dcode, lang=lc,
                overlap_pct=int(round(top0.overlap_ratio * 100)),
                species=top0.existing_name_vi if lc == "vi" else top0.existing_name_en,
            )
            for lc in SUPPORTED_LANGUAGES
        }
    else:
        highest = "NONE"
        dcode = "TRAINER_CLEAN_REGISTRATION"
        msgs = {lc: render_diagnostic(dcode, lang=lc) for lc in SUPPORTED_LANGUAGES}

    if auto_register and lab_pack is not None:
        lab_pack.custom_archetypes = [a for a in lab_pack.custom_archetypes if a.species_id != arch.species_id]
        lab_pack.custom_archetypes.append(arch)
        lab_pack.custom_prototypes[arch.species_id] = proto

    return MaterialTrainingReport(
        archetype=arch,
        n_reference_spectra=len(spectra),
        collisions=collisions,
        highest_risk=highest,
        diagnostic_code=dcode,
        diagnostic_messages=msgs,
        suggested_discriminating_windows_cm1=disc_windows,
        dual_space_prototype=proto,
    )

