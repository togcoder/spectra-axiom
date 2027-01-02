"""Stage 3 & Stage 4 (v0.4): Physics-gated shift-elastic peak-pursuit NNLS, full-spectrum forensics, bilingual labels, and conformal calibration."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
import json
from pathlib import Path
from typing import Any

import numpy as np
from spectra_axiom._fast_dsp import find_peaks, nnls

from spectra_axiom.axioms import AxiomDiagnostics, evaluate_spectroscopic_axioms
from spectra_axiom.forensics import (
    MaterialMicrostructure,
    MeasurementForensics,
    evaluate_measurement_forensics,
    evaluate_microstructure,
)
from spectra_axiom.nomenclature import resolve_disposition_vi, resolve_plain_label
from spectra_axiom.opus_io import Spectrum, load_opus_file
from spectra_axiom.rules_l1 import Level1Report, evaluate_level1_rules

UNMIX_GRID_MIN = 650.0
UNMIX_GRID_MAX = 3760.0
UNMIX_GRID_STEP = 2.0


@dataclass(frozen=True)
class ArchetypeAtom:
    """Single canonical spectral basis atom belonging to a chemical family slot."""

    atom_id: str
    slot_id: str
    family_label: str
    material_label: str
    wavenumbers: np.ndarray
    profile: np.ndarray


@dataclass
class UnmixedComponent:
    """One active chemical component identified by Stage 3 physics-gated shift-elastic NNLS."""

    atom_id: str
    slot_id: str
    family_label: str
    material_label: str
    weight: float
    weight_fraction: float
    marginal_r2: float
    swap_margin: float
    shift_cm1: float = 0.0
    peak_pursuit_reason: str = ""
    plain_label_vi: str = ""
    role_hint_vi: str = ""


@dataclass
class ResidualTriage:
    """Stage 4 five-way residual disposition on confident-only refit residual r_C."""

    open_set_flag: bool
    disposition: str  # EXPLAINED | AQUEOUS_MOISTURE | BIOLOGICAL_PROTEIN_LIPID | CELLULOSE_POLYSACCHARIDE | OXIDATION_CARBONYL | UNKNOWN_CONTAMINANT
    explained_r2: float
    unexplained_peak_ratio: float
    unexplained_peaks_cm1: list[float] = field(default_factory=list)
    notes: str = ""
    disposition_vi: str = ""


@dataclass
class ConformalCalibrator:
    """Distribution-free Split-Conformal Risk Control calibrator over nonconformity scores."""

    calibration_scores: list[float]
    alpha: float = 0.05

    @property
    def quantile_threshold(self) -> float:
        n = len(self.calibration_scores)
        if n == 0:
            return 0.35
        arr = np.sort(np.asarray(self.calibration_scores, dtype=float))
        idx = int(np.ceil((n + 1) * (1.0 - self.alpha))) - 1
        idx = max(0, min(n - 1, idx))
        return float(arr[idx])

    def p_value(self, nonconformity_score: float) -> float:
        n = len(self.calibration_scores)
        if n == 0:
            return 0.5
        arr = np.asarray(self.calibration_scores, dtype=float)
        return float((1 + int(np.sum(arr >= nonconformity_score))) / (n + 1))


@dataclass
class UnifiedVerdict:
    """Single canonical verdict read by decision_level, expert_protocol, CLI, JSON, GUI, and 8D reports."""

    is_named: bool
    status: str  # "IDENTIFIED" | "ABSTAIN"
    decision_level: str  # LEVEL_3_SPECIFIC | LEVEL_2_FAMILY | LEVEL_1_GROUPS_ONLY | OPEN_SET_ALERT
    verdict_tier: str
    canonical_name: str | None
    display_name_vi: str
    display_name_en: str
    confidence: float
    confidence_band_vi: str
    evidence_bands: list[dict[str, Any]] = field(default_factory=list)
    closest_rival: dict[str, Any] | None = None
    separating_band: dict[str, Any] | None = None
    next_step_vi: str = ""
    next_step_en: str = ""
    engine_source: str = ""


@dataclass
class HierarchicalDecision:
    """Complete Stage 1 -> Stage 4 hierarchical identification, axioms, forensics, microstructure, conformal score, and post-hoc BOM."""

    level1_summary: list[str]
    level2_families: list[str]
    level3_material: str | None
    decision_level: str  # LEVEL_3_SPECIFIC | LEVEL_2_FAMILY | LEVEL_1_GROUPS_ONLY | OPEN_SET_ALERT
    confidence: float
    abstention_reason: str | None
    components: list[UnmixedComponent]
    residual: ResidualTriage
    axioms: AxiomDiagnostics
    nonconformity_score: float
    conformal_p_value: float | None
    harrick_tilt_c: float
    far_ir_cutoff_warning: bool
    gated_out_slots: list[str] = field(default_factory=list)
    bom_status: str = "NOT_PROVIDED"
    bom_notes: str = ""
    level3_material_vi: str | None = None
    forensics: MeasurementForensics | None = None
    microstructure: MaterialMicrostructure | None = None
    expert_protocol: Any = None
    unified_verdict: UnifiedVerdict | None = None


def _standard_grid() -> np.ndarray:
    return np.arange(UNMIX_GRID_MIN, UNMIX_GRID_MAX + 0.5 * UNMIX_GRID_STEP, UNMIX_GRID_STEP)


def _synth_profile(wn: np.ndarray, bands: list[tuple[float, float, float]]) -> np.ndarray:
    y = np.zeros_like(wn, dtype=float)
    for center, height, fwhm in bands:
        sigma = fwhm / 2.35482
        y += height * np.exp(-0.5 * ((wn - center) / sigma) ** 2)
    return y


def build_default_physics_basis() -> list[ArchetypeAtom]:
    """Open, library-free canonical chemical-family archetypes synthesized purely from textbook IR frequencies."""
    wn = _standard_grid()
    specs: list[tuple[str, str, str, str, list[tuple[float, float, float]]]] = [
        ("phys_pe", "polyolefin", "Polyolefin (PE/PP)", "Polyethylene (PE)", [(2918, 1.0, 32), (2850, 0.72, 18), (1466, 0.28, 22), (720, 0.18, 16)]),
        ("phys_pp", "polyolefin", "Polyolefin (PE/PP)", "Polypropylene (PP)", [(2954, 1.0, 45), (2918, 0.88, 28), (2838, 0.48, 20), (1456, 0.34, 24), (1376, 0.40, 14), (1168, 0.10, 18), (974, 0.11, 14)]),
        ("phys_ps", "styrenic", "Styrenic (PS/ABS)", "Polystyrene (PS)", [(3026, 0.30, 22), (2922, 0.55, 42), (1601, 0.25, 16), (1493, 0.50, 16), (1452, 0.55, 18), (756, 0.65, 22), (698, 1.0, 16)]),
        ("phys_abs", "styrenic", "Styrenic (PS/ABS)", "ABS Copolymer", [(3026, 0.24, 22), (2922, 0.75, 45), (2237, 0.14, 16), (1602, 0.20, 16), (1494, 0.32, 14), (1452, 0.48, 18), (966, 0.28, 18), (760, 0.45, 20), (700, 1.0, 16)]),
        ("phys_pc", "polycarbonate", "Polycarbonate (PC)", "Polycarbonate (PC)", [(2968, 0.14, 30), (1772, 0.78, 26), (1504, 0.55, 18), (1222, 0.95, 55), (1190, 0.88, 35), (1162, 0.82, 30), (1080, 0.30, 22), (1014, 0.38, 18), (830, 0.42, 22)]),
        ("phys_pet", "polyester", "Polyester (PET/PBT)", "Polyester (PET/PBT)", [(2960, 0.12, 45), (1716, 1.0, 32), (1410, 0.22, 20), (1245, 0.95, 48), (1098, 0.75, 40), (1018, 0.35, 18), (872, 0.22, 18), (724, 0.78, 22)]),
        ("phys_pmma", "acrylic", "Acrylic / Methacrylate (PMMA/SGA)", "Acrylic (PMMA / Methacrylate)", [(2952, 0.32, 45), (1726, 1.0, 30), (1446, 0.35, 34), (1240, 0.48, 42), (1190, 0.52, 32), (1146, 0.88, 42), (988, 0.22, 24), (842, 0.14, 22), (750, 0.18, 20)]),
        ("phys_pa", "polyamide", "Polyamide (Nylon)", "Polyamide (PA6/PA12)", [(3298, 0.55, 110), (2928, 0.58, 42), (2856, 0.38, 26), (1638, 1.0, 36), (1540, 0.82, 38), (1462, 0.24, 24), (1264, 0.22, 26), (690, 0.28, 45)]),
        ("phys_pi", "polyimide", "Polyimide (PI/PEI)", "Polyimide (Kapton/PEI)", [(1778, 0.26, 18), (1722, 1.0, 34), (1500, 0.86, 22), (1376, 0.70, 32), (1244, 0.82, 34), (1170, 0.36, 18), (1118, 0.32, 22), (824, 0.22, 24)]),
        ("phys_tpu", "polyurethane", "Polyurethane (TPU/PU)", "Polyurethane (TPU)", [(3325, 0.32, 120), (2940, 0.45, 55), (1728, 0.88, 34), (1702, 0.65, 28), (1598, 0.32, 20), (1530, 0.68, 34), (1414, 0.28, 24), (1222, 0.72, 45), (1076, 0.65, 55)]),
        ("phys_epoxy", "epoxy_phenolic", "Epoxy / Phenolic Resin", "Cured Bisphenol-A Epoxy", [(3380, 0.30, 220), (2928, 0.38, 52), (1608, 0.35, 20), (1509, 0.92, 20), (1456, 0.32, 26), (1244, 0.95, 36), (1182, 0.52, 22), (1035, 0.55, 28), (828, 0.60, 24)]),
        ("phys_ptfe", "fluoropolymer", "Fluoropolymer (PTFE)", "PTFE (Teflon)", [(1210, 0.96, 46), (1152, 1.0, 36)]),
        ("phys_silicone", "silicone_pdms", "Silicone / Siloxane (PDMS)", "Silicone (PDMS)", [(2962, 0.16, 24), (1260, 0.38, 14), (1082, 0.74, 34), (1016, 0.82, 56), (796, 1.0, 28)]),
        ("phys_pvc", "pvc_vinyl", "PVC (Polyvinyl Chloride)", "PVC (Polyvinyl Chloride)", [(2914, 0.50, 34), (1428, 0.82, 26), (1332, 0.40, 22), (1254, 1.0, 28), (1098, 0.38, 30), (966, 0.48, 24), (690, 0.55, 26)]),
        ("phys_caco3", "carbonate_caco3", "Carbonate Filler (CaCO3)", "Calcium Carbonate (CaCO3)", [(1422, 1.0, 140), (875, 0.46, 15), (712, 0.16, 12)]),
        ("phys_silicate", "silicate_mineral", "Inorganic Silicate (Talc/Mica/SiO2/GF)", "Inorganic Silicate Filler", [(1020, 1.0, 88), (672, 0.25, 22)]),
        ("phys_silica", "silicate_mineral", "Inorganic Silicate (Talc/Mica/SiO2/GF)", "Amorphous Silica (SiO2)", [(1095, 1.0, 95), (806, 0.12, 58)]),
        ("phys_aloh3", "alumina_hydroxide", "Aluminum Hydroxide (Al(OH)3)", "Aluminum Hydroxide FR", [(3460, 1.0, 280), (1120, 0.70, 110), (735, 0.32, 110)]),
    ]
    return [
        ArchetypeAtom(atom_id=aid, slot_id=sid, family_label=flab, material_label=mlab, wavenumbers=wn, profile=_synth_profile(wn, bands))
        for aid, sid, flab, mlab, bands in specs
    ]


def build_basis_from_opus_files(
    entries: list[tuple[str | Path, str, str, str]],
    *,
    modality: str = "auto",
) -> list[ArchetypeAtom]:
    """Build a compact local QC basis from pure reference .0 files: (path, slot_id, family_label, material_label)."""
    grid = _standard_grid()
    atoms: list[ArchetypeAtom] = []
    for raw_path, slot_id, family_label, material_label in entries:
        path = Path(raw_path)
        spec = load_opus_file(path, modality=modality, grid_step_cm1=UNMIX_GRID_STEP)
        prof = np.interp(grid, spec.wavenumbers, np.maximum(spec.corrected, 0.0), left=0.0, right=0.0)
        atoms.append(
            ArchetypeAtom(
                atom_id=f"qc_{path.stem}",
                slot_id=slot_id,
                family_label=family_label,
                material_label=material_label,
                wavenumbers=grid,
                profile=prof,
            )
        )
    return atoms


def save_basis_json(atoms: list[ArchetypeAtom], out_path: str | Path) -> None:
    """Serialize a local QC basis to JSON for offline use in the portable Windows 11 Green App."""
    payload = {
        "version": "0.4",
        "grid_min": UNMIX_GRID_MIN,
        "grid_max": UNMIX_GRID_MAX,
        "grid_step": UNMIX_GRID_STEP,
        "atoms": [
            {
                "atom_id": a.atom_id,
                "slot_id": a.slot_id,
                "family_label": a.family_label,
                "material_label": a.material_label,
                "profile": [round(float(v), 5) for v in a.profile],
            }
            for a in atoms
        ],
    }
    Path(out_path).write_text(json.dumps(payload), encoding="utf-8")


def load_basis_json(path: str | Path) -> list[ArchetypeAtom]:
    """Load a serialized local QC basis JSON."""
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    wn = np.arange(
        float(data["grid_min"]),
        float(data["grid_max"]) + 0.5 * float(data["grid_step"]),
        float(data["grid_step"]),
    )
    atoms: list[ArchetypeAtom] = []
    for item in data["atoms"]:
        prof = np.asarray(item["profile"], dtype=float)
        if prof.size != wn.size:
            raise ValueError(f"Basis atom {item['atom_id']} length {prof.size} != grid {wn.size}")
        atoms.append(
            ArchetypeAtom(
                atom_id=item["atom_id"],
                slot_id=item["slot_id"],
                family_label=item["family_label"],
                material_label=item["material_label"],
                wavenumbers=wn,
                profile=prof,
            )
        )
    return atoms


def _detect_far_ir_cutoff_warning(spec: Spectrum, l1_report: Level1Report) -> bool:
    if len(l1_report.present_groups) > 0:
        return False
    wn = spec.wavenumbers
    edge_mask = spec.valid_mask & (wn <= spec.min_wn + 120.0)
    mid_mask = spec.valid_mask & (wn >= 1200.0) & (wn <= 3000.0)
    if int(np.sum(edge_mask)) < 5 or int(np.sum(mid_mask)) < 20:
        return False
    edge_max = float(np.max(spec.corrected[edge_mask]))
    mid_max = float(np.max(spec.corrected[mid_mask]))
    return edge_max >= 0.05 and edge_max > 2.5 * max(mid_max, 1e-4)


def _compute_physics_slot_gates(
    spec: Spectrum,
    l1_report: Level1Report,
    axioms: AxiomDiagnostics,
) -> set[str]:
    """Cross-Stage Physics Gate (Stage 2 + Axioms -> Stage 3): veto physically contradicted slots before NNLS."""
    blocked: set[str] = set()
    l1_by_id = {f.group_id: f.status for f in l1_report.findings}
    wn, y, valid, scale = spec.wavenumbers, spec.corrected, spec.valid_mask, spec.peak_scale

    def bmax(lo: float, hi: float) -> float:
        m = valid & (wn >= lo) & (wn <= hi)
        return float(np.max(y[m]) / scale) if np.any(m) else 0.0

    # 1. Al(OH)3 cannot absorb free aqueous water, cellulose, or cosmetic/lipid ester emulsions
    if axioms.hydration_state != "MINERAL_HYDROXYL":
        if axioms.hydration_state == "AQUEOUS_LIQUID" or l1_by_id.get("polysaccharide_cellulose") == "PRESENT":
            blocked.add("alumina_hydroxide")
        if bmax(1625.0, 1660.0) >= 0.22 and bmax(3520.0, 3640.0) < 0.25:
            blocked.add("alumina_hydroxide")
        if l1_by_id.get("ester_carbonyl") == "PRESENT" and bmax(3520.0, 3640.0) < 0.25:
            blocked.add("alumina_hydroxide")
        if bmax(3380.0, 3630.0) < 0.14:
            blocked.add("alumina_hydroxide")

    # 2. PTFE requires genuine CF2 doublet support and cannot hijack aromatic polycarbonate, sulfone, or silicate glass
    if l1_by_id.get("fluorocarbon_cf") == "ABSENT":
        if (
            axioms.carbonyl_class == "CARBONATE_ANHYDRIDE_IMIDE"
            or l1_by_id.get("aromatic_ring") == "PRESENT"
            or l1_by_id.get("silicate_inorganic") == "PRESENT"
            or bmax(1195.0, 1225.0) < 0.12
            or bmax(1140.0, 1165.0) < 0.12
        ):
            blocked.add("fluoropolymer")

    # 3. Silicone (PDMS) requires a real local peak near 1260 cm^-1 Si-CH3 (unless masked)
    if l1_by_id.get("siloxane_pdms") == "ABSENT" and bmax(1252.0, 1268.0) < 0.08:
        blocked.add("silicone_pdms")

    # 4. CaCO3 requires a real 875 cm^-1 v2 signal (unless masked/out of range)
    if l1_by_id.get("carbonate_caco3") == "ABSENT" and bmax(868.0, 882.0) < 0.07:
        blocked.add("carbonate_caco3")

    # 5. Cellulose/Paper must not be hallucinated as inorganic silicate filler when broad O-H + 1160 glycosidic dominate
    if l1_by_id.get("polysaccharide_cellulose") == "PRESENT" and bmax(1150.0, 1170.0) >= 0.15 and bmax(885.0, 908.0) >= 0.08:
        blocked.add("silicate_mineral")

    # 6. Polyolefin (PE/PP) must not absorb lipid/sebum/ester spectra with strong ester C=O (1735-1755) + cis=C-H 3004
    if axioms.carbonyl_class == "ALIPHATIC_ESTER_TRIGLYCERIDE" and axioms.cis_unsaturation_3004:
        blocked.add("polyolefin")

    # 7. Polyamide (PA6) requires Amide II (1515-1575) alongside Amide I — blocks free water 1640 from matching PA6
    if axioms.hydration_state == "AQUEOUS_LIQUID" or bmax(1515.0, 1575.0) < 0.06:
        blocked.add("polyamide")

    # 8. Carbonyl-requiring polymers (PC, PET/PBT, PMMA, PI, PU, PVAc/EVA) cannot match carbonyl-free spectra
    if bmax(1685.0, 1795.0) < 0.09:
        blocked.update({"polycarbonate", "polyester", "acrylic", "polyimide", "polyurethane", "pvac_eva"})

    # 9. Pure inorganic spectra (no C-H stretch and no C=O stretch) cannot match C-H-bearing organic polymers
    if bmax(2830.0, 3095.0) < 0.12 and bmax(1685.0, 1795.0) < 0.10:
        blocked.update({
            "polyolefin", "styrenic", "polyamide", "epoxy_phenolic", "pvc_vinyl",
            "polycarbonate", "polyester", "acrylic", "polyimide", "polyurethane", "pvac_eva",
        })

    # 10. Cellulose / polysaccharide cannot be hijacked by aromatic epoxy/styrenic when aromatic 1509/698 bands are absent
    if l1_by_id.get("polysaccharide_cellulose") == "PRESENT":
        if bmax(1495.0, 1520.0) < 0.12:
            blocked.add("epoxy_phenolic")
        if bmax(690.0, 708.0) < 0.12:
            blocked.add("styrenic")

    return blocked


def _shift_column(col: np.ndarray, shift_steps: int) -> np.ndarray:
    """Apply a bounded integer wavenumber shift (in grid steps) with zero-padding at boundaries."""
    if shift_steps == 0:
        return col
    out = np.zeros_like(col)
    if shift_steps > 0:
        out[shift_steps:] = col[:-shift_steps]
    else:
        out[:shift_steps] = col[-shift_steps:]
    nrm = float(np.linalg.norm(out))
    return out / nrm if nrm > 1e-8 else col


def _solve_physics_peak_pursuit_nnls(
    wn_act: np.ndarray,
    y_norm: np.ndarray,
    D_norm: np.ndarray,
    slot_ids: list[str],
    allowed_mask: np.ndarray,
    *,
    max_slots: int = 3,
    min_delta_r2: float = 0.035,
    peak_pursuit_min_delta_r2: float = 0.003,
    peak_pursuit_min_height_ratio: float = 0.16,
    peak_pursuit_min_drop: float = 0.38,
) -> tuple[list[int], np.ndarray, float, dict[int, str]]:
    """Dual-criterion class-capped NNLS: admits components by global dR^2 OR diagnostic residual peak elimination."""
    n_atoms = D_norm.shape[1]
    y_max = float(max(np.max(y_norm), 1e-6))
    selected: list[int] = []
    used_slots: set[str] = set()
    reasons: dict[int, str] = {}
    best_r2 = 0.0
    best_w = np.array([], dtype=float)

    for _ in range(max_slots):
        fit_cur = D_norm[:, selected] @ best_w if selected else np.zeros_like(y_norm)
        resid_pos = np.maximum(y_norm - fit_cur, 0.0)
        raw_rpks, _ = find_peaks(
            resid_pos,
            height=peak_pursuit_min_height_ratio * y_max,
            prominence=0.08 * y_max,
            distance=4,
        )
        # Filter out ATR shift-ripples sitting directly beside already-modeled large peaks
        rpks: list[int] = []
        for idx in raw_rpks:
            lo = max(0, int(idx) - 3)
            hi = min(fit_cur.size, int(idx) + 4)
            local_model = float(np.max(fit_cur[lo:hi]))
            if local_model > 0 and float(resid_pos[idx]) < 0.32 * local_model:
                continue
            rpks.append(int(idx))

        # Evaluate every physically allowed candidate atom
        best_global = (-1, best_r2, best_w)
        best_peak_cand = (-1, 0.0, best_r2, best_w, "")  # (idx, score, r2, w, reason)

        for j in range(n_atoms):
            if not allowed_mask[j] or j in selected or slot_ids[j] in used_slots:
                continue
            cols = selected + [j]
            w, _ = nnls(D_norm[:, cols], y_norm)
            if w[-1] <= 1e-6:
                continue
            fit_new = D_norm[:, cols] @ w
            r2_new = float(1.0 - np.sum((y_norm - fit_new) ** 2))
            dr2 = r2_new - best_r2

            if r2_new > best_global[1]:
                best_global = (j, r2_new, w)

            # Check diagnostic residual peak elimination across +-4 cm^-1 window (rescues sharp minor bands like PS 700 cm^-1)
            if rpks and dr2 >= peak_pursuit_min_delta_r2:
                resid_new = np.maximum(y_norm - fit_new, 0.0)
                for pk_idx in rpks:
                    lo = max(0, pk_idx - 2)
                    hi = min(resid_new.size, pk_idx + 3)
                    old_h = float(np.max(resid_pos[lo:hi]))
                    new_h = float(np.max(resid_new[lo:hi]))
                    drop_frac = (old_h - new_h) / max(old_h, 1e-8)
                    if drop_frac >= peak_pursuit_min_drop:
                        score = drop_frac * (old_h / y_max) + 0.5 * dr2
                        if score > best_peak_cand[1]:
                            reason = f"Eliminated {drop_frac*100:.0f}% of residual peak at {wn_act[pk_idx]:.0f} cm^-1"
                            best_peak_cand = (j, score, r2_new, w, reason)

        if best_global[0] >= 0 and (best_global[1] - best_r2) >= min_delta_r2:
            chosen = best_global[0]
            selected.append(chosen)
            used_slots.add(slot_ids[chosen])
            best_r2 = best_global[1]
            best_w = best_global[2]
            reasons[chosen] = "Global variance reduction"
        elif best_peak_cand[0] >= 0:
            chosen = best_peak_cand[0]
            selected.append(chosen)
            used_slots.add(slot_ids[chosen])
            best_r2 = best_peak_cand[2]
            best_w = best_peak_cand[3]
            reasons[chosen] = best_peak_cand[4]
        else:
            break

    # Pruning pass: keep component if EITHER global dR^2 >= min_delta_r2 & frac >= 0.08 OR peak-pursuit verified
    while len(selected) > 1:
        w_sum = float(np.sum(best_w))
        weakest_pos = -1
        weakest_drop = 1e9
        for pos, atom_idx in enumerate(selected):
            if "residual peak" in reasons.get(atom_idx, ""):
                # Verify peak-pursuit component still holds >= 0.04 weight fraction
                if float(best_w[pos]) / max(w_sum, 1e-12) >= 0.04:
                    continue
            w_other = best_w.copy()
            w_other[pos] = 0.0
            fit_other = D_norm[:, selected] @ w_other
            r2_other = float(1.0 - np.sum((y_norm - fit_other) ** 2))
            drop = best_r2 - r2_other
            frac = float(best_w[pos]) / max(w_sum, 1e-12)
            if (drop < min_delta_r2 or frac < 0.08) and drop < weakest_drop:
                weakest_drop = drop
                weakest_pos = pos
        if weakest_pos < 0:
            break
        selected.pop(weakest_pos)
        best_w, _ = nnls(D_norm[:, selected], y_norm)
        fit = D_norm[:, selected] @ best_w
        best_r2 = float(1.0 - np.sum((y_norm - fit) ** 2))

    return selected, best_w, best_r2, reasons


def _optimize_micro_shifts(
    y_norm: np.ndarray,
    D_norm: np.ndarray,
    selected: list[int],
    *,
    max_shift_steps: int = 3,
    grid_step_cm1: float = UNMIX_GRID_STEP,
) -> tuple[np.ndarray, np.ndarray, float, list[float]]:
    """Coordinate-wise bounded micro-shift alignment (+-6 cm^-1) modeling blend H-bonding & ATR dispersion."""
    if not selected:
        return np.zeros((y_norm.size, 0)), np.array([], dtype=float), 0.0, []

    shifts = [0 for _ in selected]
    D_sel = D_norm[:, selected].copy()
    w, _ = nnls(D_sel, y_norm)
    best_r2 = float(1.0 - np.sum((y_norm - D_sel @ w) ** 2))

    for pos, atom_idx in enumerate(selected):
        base_col = D_norm[:, atom_idx]
        best_step = 0
        best_col = base_col
        best_pos_score = best_r2
        for st in range(-max_shift_steps, max_shift_steps + 1):
            if st == 0:
                continue
            cand_col = _shift_column(base_col, st)
            D_try = D_sel.copy()
            D_try[:, pos] = cand_col
            w_try, _ = nnls(D_try, y_norm)
            r2_try = float(1.0 - np.sum((y_norm - D_try @ w_try) ** 2))
            # Mild shift regularizer: require >= 0.004 R^2 gain per 2 cm^-1 shift step
            penalized = r2_try - 0.004 * abs(st)
            if penalized > best_pos_score:
                best_pos_score = penalized
                best_step = st
                best_col = cand_col
        if best_step != 0:
            shifts[pos] = best_step
            D_sel[:, pos] = best_col
            w, _ = nnls(D_sel, y_norm)
            best_r2 = float(1.0 - np.sum((y_norm - D_sel @ w) ** 2))

    shift_cm1 = [round(s * grid_step_cm1, 1) for s in shifts]
    return D_sel, w, best_r2, shift_cm1


def _triage_residual(
    wn: np.ndarray,
    y_norm: np.ndarray,
    fit_norm: np.ndarray,
    explained_r2: float,
    axioms: AxiomDiagnostics,
    *,
    open_set_r2_thresh: float = 0.82,
    open_set_peak_thresh: float = 0.24,
) -> ResidualTriage:
    """Confident-only residual triage with +-6 cm^-1 ATR shift-ripple guard and 5-way disposition."""
    resid = y_norm - fit_norm
    resid_pos = np.maximum(resid, 0.0)
    y_max = float(max(np.max(y_norm), 1e-6))

    pks, _ = find_peaks(resid_pos, height=0.10 * y_max, prominence=0.08 * y_max, distance=4)
    true_pks: list[tuple[float, float]] = []
    for idx in pks:
        lo = max(0, idx - 3)
        hi = min(fit_norm.size, idx + 4)
        local_model = float(np.max(fit_norm[lo:hi]))
        pk_h = float(resid_pos[idx])
        if local_model > 0 and pk_h < 0.28 * local_model:
            continue
        true_pks.append((float(wn[idx]), pk_h / y_max))

    max_unexp_ratio = max((ratio for _, ratio in true_pks), default=0.0)
    pk_wns = [round(w, 1) for w, _ in sorted(true_pks, key=lambda t: t[1], reverse=True)[:8]]
    open_set = (explained_r2 < open_set_r2_thresh) or (max_unexp_ratio >= open_set_peak_thresh)

    if not open_set:
        return ResidualTriage(
            open_set_flag=False,
            disposition="EXPLAINED",
            explained_r2=round(explained_r2, 4),
            unexplained_peak_ratio=round(max_unexp_ratio, 3),
            unexplained_peaks_cm1=pk_wns,
            notes="Confident components explain spectrum within open-set residual bounds.",
            disposition_vi=resolve_disposition_vi("EXPLAINED"),
        )

    def _has_band(lo: float, hi: float, min_ratio: float = 0.12) -> bool:
        m = (wn >= lo) & (wn <= hi)
        if not np.any(m):
            return False
        return float(np.max(resid_pos[m])) / y_max >= min_ratio

    if axioms.hydration_state == "AQUEOUS_LIQUID" or (
        _has_band(3150.0, 3580.0, 0.18) and _has_band(1615.0, 1665.0, 0.14) and not _has_band(1515.0, 1570.0, 0.12)
    ):
        disp = "AQUEOUS_MOISTURE"
        note = "Broad unexplained O-H (~3350-3420 cm^-1) + H-O-H bend (~1640 cm^-1) indicates aqueous/moisture residue."
    elif _has_band(990.0, 1170.0, 0.22) and _has_band(3200.0, 3550.0, 0.15) and not _has_band(1700.0, 1765.0, 0.18):
        disp = "CELLULOSE_POLYSACCHARIDE"
        note = "Unexplained glycosidic C-O-C (~1030 cm^-1) + broad O-H (~3330 cm^-1) indicates cellulose/paper/starch/sugar."
    elif (_has_band(1620.0, 1680.0, 0.15) and _has_band(1515.0, 1570.0, 0.12)) or (
        _has_band(1735.0, 1758.0, 0.15) and _has_band(2845.0, 2935.0, 0.15)
    ):
        disp = "BIOLOGICAL_PROTEIN_LIPID"
        note = "Unexplained Amide I/II or triglyceride lipid bands indicate biological/food/skin contaminant."
    elif _has_band(1690.0, 1765.0, 0.15):
        disp = "OXIDATION_CARBONYL"
        note = "Unexplained carbonyl band (1690-1765 cm^-1) indicates surface oxidation, carboxylic acid/flux, or ester contaminant."
    else:
        disp = "UNKNOWN_CONTAMINANT"
        note = f"Unexplained residual bands outside modeled material basis (De novo hint: {axioms.de_novo_family})."

    return ResidualTriage(
        open_set_flag=True,
        disposition=disp,
        explained_r2=round(explained_r2, 4),
        unexplained_peak_ratio=round(max_unexp_ratio, 3),
        unexplained_peaks_cm1=pk_wns,
        notes=note,
        disposition_vi=resolve_disposition_vi(disp),
    )


def analyze_spectrum_full(
    spec: Spectrum,
    *,
    basis: list[ArchetypeAtom] | None = None,
    max_slots: int = 3,
    min_delta_r2: float = 0.035,
    enable_harrick_tilt: bool = False,
    enable_shift_alignment: bool = True,
    open_set_r2_thresh: float = 0.82,
    open_set_peak_thresh: float = 0.24,
    calibrator: ConformalCalibrator | None = None,
    bom_expected_slots: list[str] | None = None,
    enable_expert_protocol: bool = True,
    enable_perturbation_audit: bool = True,
    precision_profile: str = "strict_99",
    _allow_piecewise_kk_rescue: bool = True,
) -> tuple[Level1Report, HierarchicalDecision]:
    """Run complete Stage 1.5 (Forensics) -> Stage 2 -> Stage 2.5 (Axioms + Microstructure) -> Stage 3 -> Stage 4 -> Stage 5 (Epistemic Protocol)."""
    forensics = evaluate_measurement_forensics(spec)
    l1_report = evaluate_level1_rules(spec)
    axioms = evaluate_spectroscopic_axioms(spec, l1_report)
    micro = evaluate_microstructure(spec, l1_report, axioms)
    far_ir_warn = _detect_far_ir_cutoff_warning(spec, l1_report)
    blocked_slots = _compute_physics_slot_gates(spec, l1_report, axioms)
    atoms = basis if basis is not None else build_default_physics_basis()

    grid = atoms[0].wavenumbers
    obs_lo = max(float(grid[0]), spec.min_wn)
    obs_hi = min(float(grid[-1]), spec.max_wn)
    in_range = (grid >= obs_lo) & (grid <= obs_hi)

    y_grid = np.interp(grid, spec.wavenumbers, np.maximum(spec.corrected, 0.0), left=0.0, right=0.0)
    mask_grid = np.interp(grid, spec.wavenumbers, spec.valid_mask.astype(float), left=0.0, right=0.0) > 0.9
    active_ch = in_range & mask_grid

    wn_act = grid[active_ch]
    y_act = y_grid[active_ch]
    y_norm_val = float(np.linalg.norm(y_act))
    if y_norm_val < 1e-6 or wn_act.size < 20:
        triage = ResidualTriage(
            open_set_flag=True,
            disposition="UNKNOWN_CONTAMINANT",
            explained_r2=0.0,
            unexplained_peak_ratio=0.0,
            notes="Insufficient signal energy above baseline on observable channels.",
            disposition_vi=resolve_disposition_vi("UNKNOWN_CONTAMINANT"),
        )
        decision = HierarchicalDecision(
            level1_summary=[f.label for f in l1_report.present_groups],
            level2_families=[],
            level3_material=None,
            decision_level="LEVEL_1_GROUPS_ONLY",
            confidence=0.0,
            abstention_reason="Signal amplitude too weak for Stage 3 unmixing.",
            components=[],
            residual=triage,
            axioms=axioms,
            nonconformity_score=1.0,
            conformal_p_value=calibrator.p_value(1.0) if calibrator else None,
            harrick_tilt_c=0.0,
            far_ir_cutoff_warning=far_ir_warn,
            gated_out_slots=sorted(blocked_slots),
            bom_status="NOT_PROVIDED" if bom_expected_slots is None else "OPEN_SET_CONTAMINANT",
            level3_material_vi=None,
            forensics=forensics,
            microstructure=micro,
        )
        if enable_expert_protocol:
            from spectra_axiom.epistemic_engine import evaluate_expert_protocol

            decision.expert_protocol = evaluate_expert_protocol(
                spec,
                l1_report,
                decision,
                enable_perturbation_audit=enable_perturbation_audit,
                precision_profile=precision_profile,
            )
            _apply_v5_engines(spec, decision, has_custom_basis=(basis is not None))
        if _allow_piecewise_kk_rescue:
            resolve_unified_verdict(decision, spec=spec)
        return l1_report, decision

    # Optical desaturation weights: downweight Beer-Lambert clipped peaks (raw A > 1.80) during NNLS fitting
    sat_weights: np.ndarray | None = None
    if forensics.optical_saturation:
        abs_grid = np.interp(grid, spec.wavenumbers, spec.absorbance, left=0.0, right=0.0)
        sat_mask = abs_grid[active_ch] > 1.80
        if np.any(sat_mask):
            sat_weights = np.where(sat_mask, 0.35, 1.0)

    y_norm = y_act / y_norm_val
    y_fit_target = y_norm * sat_weights if sat_weights is not None else y_norm
    y_fit_norm_val = float(np.linalg.norm(y_fit_target))
    y_fit_unit = y_fit_target / max(y_fit_norm_val, 1e-12)

    D_raw = np.column_stack([a.profile[active_ch] for a in atoms])
    slot_ids = [a.slot_id for a in atoms]
    allowed_mask = np.array([sid not in blocked_slots for sid in slot_ids], dtype=bool)

    tilt_grid = (0.0,) if not enable_harrick_tilt else (-0.25, -0.12, 0.0, 0.12, 0.25)
    best_overall: tuple[float, float, list[int], np.ndarray, np.ndarray, dict[int, str]] | None = None

    for c_tilt in tilt_grid:
        D_tilted = D_raw if c_tilt == 0.0 else D_raw * np.exp(-c_tilt * (wn_act / 1000.0))[:, None]
        D_weighted = D_tilted * sat_weights[:, None] if sat_weights is not None else D_tilted
        col_norms = np.linalg.norm(D_weighted, axis=0)
        valid_cols = col_norms > 1e-8
        D_norm_fit = np.zeros_like(D_weighted)
        D_norm_fit[:, valid_cols] = D_weighted[:, valid_cols] / col_norms[valid_cols]

        sel, w, r2, reasons = _solve_physics_peak_pursuit_nnls(
            wn_act,
            y_fit_unit,
            D_norm_fit,
            slot_ids,
            allowed_mask & valid_cols,
            max_slots=max_slots,
            min_delta_r2=min_delta_r2,
        )
        penalized_r2 = r2 - 0.015 * abs(c_tilt)
        if best_overall is None or penalized_r2 > best_overall[0]:
            # Also store unweighted unit-norm columns for transparent residual/display reporting
            raw_norms = np.linalg.norm(D_tilted, axis=0)
            D_norm_disp = np.zeros_like(D_tilted)
            v_disp = raw_norms > 1e-8
            D_norm_disp[:, v_disp] = D_tilted[:, v_disp] / raw_norms[v_disp]
            best_overall = (penalized_r2, c_tilt, sel, w, D_norm_disp, reasons)

    assert best_overall is not None
    _, best_tilt, selected, weights, D_norm, reasons = best_overall

    if len(selected) == 0:
        D_sel = np.zeros((y_norm.size, 0))
        fit_norm = np.zeros_like(y_norm)
        explained_r2 = 0.0
        shift_cm1: list[float] = []
    elif enable_shift_alignment:
        D_sel, weights, explained_r2, shift_cm1 = _optimize_micro_shifts(y_norm, D_norm, selected)
        fit_norm = D_sel @ weights
    else:
        D_sel = D_norm[:, selected]
        weights, _ = nnls(D_sel, y_norm)
        fit_norm = D_sel @ weights
        explained_r2 = float(1.0 - np.sum((y_norm - fit_norm) ** 2))
        shift_cm1 = [0.0 for _ in selected]

    # Compute exact marginal R^2 (y_{-r} non-refitted drop) and swap test margin
    components: list[UnmixedComponent] = []
    w_total = float(np.sum(weights)) if weights.size > 0 else 1.0
    for pos, atom_idx in enumerate(selected):
        atom = atoms[atom_idx]
        w_minus = weights.copy()
        w_minus[pos] = 0.0
        fit_minus = D_sel @ w_minus
        r2_minus = float(1.0 - np.sum((y_norm - fit_minus) ** 2))
        marg_r2 = max(0.0, explained_r2 - r2_minus)

        best_alt_r2 = r2_minus
        for alt_idx, alt_atom in enumerate(atoms):
            if not allowed_mask[alt_idx] or alt_atom.slot_id == atom.slot_id or alt_idx in selected:
                continue
            D_alt = D_sel.copy()
            D_alt[:, pos] = D_norm[:, alt_idx]
            w_alt, _ = nnls(D_alt, y_norm)
            r2_alt = float(1.0 - np.sum((y_norm - D_alt @ w_alt) ** 2))
            if r2_alt > best_alt_r2:
                best_alt_r2 = r2_alt
        swap_margin = explained_r2 - best_alt_r2

        plain = resolve_plain_label(atom.material_label, atom.slot_id)
        components.append(
            UnmixedComponent(
                atom_id=atom.atom_id,
                slot_id=atom.slot_id,
                family_label=atom.family_label,
                material_label=atom.material_label,
                weight=round(float(weights[pos]), 4),
                weight_fraction=round(float(weights[pos]) / max(w_total, 1e-12), 3),
                marginal_r2=round(marg_r2, 4),
                swap_margin=round(swap_margin, 4),
                shift_cm1=shift_cm1[pos],
                peak_pursuit_reason=reasons.get(atom_idx, ""),
                plain_label_vi=plain["vi_name"],
                role_hint_vi=plain["role_hint"],
            )
        )

    components.sort(key=lambda c: c.weight_fraction, reverse=True)

    # Stage 4A: Open-Set Residual Triage
    triage = _triage_residual(
        wn_act,
        y_norm,
        fit_norm,
        explained_r2,
        axioms,
        open_set_r2_thresh=open_set_r2_thresh,
        open_set_peak_thresh=open_set_peak_thresh,
    )

    nonconf = round(float((1.0 - explained_r2) + 0.5 * triage.unexplained_peak_ratio), 4)
    conf_p = round(calibrator.p_value(nonconf), 4) if calibrator is not None else None

    # Stage 4B: Hierarchical Abstention Policy
    l1_summary = [f"{f.label} ({f.status})" for f in l1_report.present_groups]
    l2_families = [f"{c.family_label} ({c.weight_fraction*100:.0f}%)" for c in components]
    top_swap = components[0].swap_margin if components else 0.0
    any_trunc = any(f.truncated_verification for f in l1_report.present_groups)

    l3_mat_vi: str | None = None
    if forensics.ir_inactive_suspect:
        dec_level = "OPEN_SET_ALERT"
        l3_mat = None
        components = []
        l2_families = []
        conf = 0.05
        abst_reason = (
            f"Cảnh báo vật liệu KHÔNG HOẠT ĐỘNG IR / Phổ phẳng (peak={spec.peak_scale:.4f}, SNR={forensics.raw_snr:.1f}): "
            "nghi kim loại, muội than thuần hoặc đầu đo chưa chạm mẫu — khóa suy luận polymer, khuyến nghị SEM-EDS / XRF."
        )
    elif forensics.low_snr_unreliable:
        dec_level = "LEVEL_1_GROUPS_ONLY" if l1_summary else "OPEN_SET_ALERT"
        l3_mat = None
        components = []
        l2_families = []
        conf = round(max(0.05, min(0.35, explained_r2 * 0.35)), 3)
        abst_reason = (
            f"Tín hiệu quá nhiễu (Raw SNR={forensics.raw_snr:.1f} < 10): hệ thống tự khóa LEVEL_3 để chống đoán sai. "
            "Khuyến nghị đo lại với 64–128 scans và kiểm tra lực ép đầu đo ATR."
        )
    elif triage.open_set_flag:
        dec_level = "OPEN_SET_ALERT"
        l3_mat = None
        l2_families = []
        conf = round(max(0.0, min(0.55, explained_r2 * 0.6)), 3)
        abst_reason = (
            f"Open-set residual triggered ({triage.disposition}; R^2={explained_r2:.3f}, "
            f"max_unexp={triage.unexplained_peak_ratio:.2f}). De novo axiom: {axioms.de_novo_family}."
        )
    elif explained_r2 >= 0.88 and top_swap >= 0.025 and not any_trunc:
        dec_level = "LEVEL_3_SPECIFIC"
        l3_mat = " + ".join(f"{c.material_label} ({c.weight_fraction*100:.0f}%)" for c in components)
        l3_mat_vi = " + ".join(f"{c.plain_label_vi} ({c.weight_fraction*100:.0f}%)" for c in components)
        conf = round(min(0.97, 0.65 + 0.30 * min(1.0, explained_r2) + 0.15 * min(0.2, top_swap)), 3)
        abst_reason = None
    elif explained_r2 >= 0.82 and len(components) > 0:
        dec_level = "LEVEL_2_FAMILY"
        l3_mat = None
        l3_mat_vi = " + ".join(f"{c.plain_label_vi} ({c.weight_fraction*100:.0f}%)" for c in components)
        conf = round(min(0.84, 0.50 + 0.35 * explained_r2), 3)
        reasons_list = []
        if explained_r2 < 0.88:
            reasons_list.append(f"R^2={explained_r2:.3f} < 0.88")
        if top_swap < 0.025:
            reasons_list.append(f"swap_margin={top_swap:.3f} < 0.025")
        if any_trunc:
            reasons_list.append("Level 1 band verification truncated by detector cutoff/mask")
        abst_reason = "Abstained from Level 3: " + "; ".join(reasons_list)
    else:
        dec_level = "LEVEL_1_GROUPS_ONLY"
        l3_mat = None
        l2_families = []
        conf = round(max(0.0, min(0.50, explained_r2 * 0.5)), 3)
        abst_reason = f"Insufficient Stage 3 fit; rely on Level 1 & de novo axiom ({axioms.de_novo_family})."

    # Strictly Post-Hoc BOM Tagging
    if bom_expected_slots is None:
        bom_status = "NOT_PROVIDED"
        bom_notes = ""
    elif triage.open_set_flag:
        bom_status = "OPEN_SET_CONTAMINANT"
        bom_notes = f"Unexplained residual ({triage.disposition}) flagged independently of BOM."
    else:
        expected_set = {s.strip().lower() for s in bom_expected_slots if s.strip()}
        found_slots = {c.slot_id.lower() for c in components}
        unexpected = sorted(found_slots - expected_set)
        if not unexpected and len(found_slots) > 0:
            bom_status = "BOM_CONSISTENT"
            bom_notes = f"Detected slots {sorted(found_slots)} match post-hoc BOM."
        else:
            bom_status = "BOM_UNEXPECTED_MATERIAL"
            bom_notes = f"Detected slot(s) {unexpected} not in expected BOM {sorted(expected_set)}."

    decision = HierarchicalDecision(
        level1_summary=l1_summary,
        level2_families=l2_families,
        level3_material=l3_mat,
        decision_level=dec_level,
        confidence=conf,
        abstention_reason=abst_reason,
        components=components,
        residual=triage,
        axioms=axioms,
        nonconformity_score=nonconf,
        conformal_p_value=conf_p,
        harrick_tilt_c=round(best_tilt, 3),
        far_ir_cutoff_warning=far_ir_warn,
        gated_out_slots=sorted(blocked_slots),
        bom_status=bom_status,
        bom_notes=bom_notes,
        level3_material_vi=l3_mat_vi,
        forensics=forensics,
        microstructure=micro,
    )
    if enable_expert_protocol:
        from spectra_axiom.epistemic_engine import evaluate_expert_protocol
        from spectra_axiom.library import is_explicit_override as _is_exp_ov

        ep = evaluate_expert_protocol(
            spec,
            l1_report,
            decision,
            enable_perturbation_audit=(enable_perturbation_audit and not _is_exp_ov()),
            precision_profile=precision_profile,
        )
        decision.expert_protocol = ep

        # Unified Stage-5 Authority Reconciliation (v0.10): eliminate split-brain contradictions
        # between unverified/falsified Stage 3 NNLS polymer fits and verified Stage 5 verdicts.
        if ep.self_error_detected:
            decision.components = []
            decision.level2_families = []
            decision.level3_material = None
            decision.level3_material_vi = None
            decision.decision_level = "OPEN_SET_ALERT"
            decision.abstention_reason = (
                f"Stage 5 tự kiểm chứng bác bỏ kết quả giải trộn NNLS: {ep.abstention_explanation_vi or ep.verdict_label_vi}"
            )
        elif decision.decision_level in ("OPEN_SET_ALERT", "LEVEL_1_GROUPS_ONLY"):
            # Determine Stage-5 committed family set to keep agreeing NNLS components and drop contradictory ones
            s5_fams: set[str] = set()
            if ep.verdict_tier == "T3_COMPOSITE_BLEND" and ep.composite_hypothesis is not None:
                s5_fams = {
                    str(c.get("family_id") or "")
                    for c in (ep.composite_hypothesis.components or [])
                    if c.get("family_id")
                }
            elif ep.verdict_tier in ("T4_EXACT_SPECIES", "T3_POLYMER_FAMILY") and not ep.should_abstain and ep.family_id:
                s5_fams = {ep.family_id}

            if s5_fams:
                # Retain only NNLS components whose slot aligns with Stage 5; drop plastic hallucinations
                decision.components = [
                    c for c in decision.components
                    if c.slot_id in s5_fams or (c.slot_id == "epoxy_phenolic" and "ppo_phenolic" in s5_fams)
                ]
            elif decision.residual.explained_r2 < 0.70:
                decision.components = []

            # Reconcile level2_families with verified Stage 5 commitment so UI/CLI/8D never contradict Stage 5
            if ep.verdict_tier == "T3_COMPOSITE_BLEND" and ep.composite_hypothesis is not None:
                ch = ep.composite_hypothesis
                decision.level2_families = [
                    f"{c.get('name_vi') or c.get('species_id')} (Stage 5.2B)"
                    for c in (ch.components or [])
                ]
            elif ep.verdict_tier in ("T4_EXACT_SPECIES", "T3_POLYMER_FAMILY") and not ep.should_abstain:
                fam_lbl = ep.verdict_label_vi
                decision.level2_families = [
                    f"{fam_lbl} (Stage 5 — {ep.calibrated_reliability*100:.0f}%)"
                ]

        # v4.2.0 Arena Champion (T26_A2_PiecewiseKK_KMFresnel): strictly gated to non-ATR
        # modalities when baseline Stage-5 tier < T3, preserving 100% ATR invariance & strict_99 OOD guards.
        _tier_rank = {
            "T0_ABSTAIN_INSUFFICIENT_EVIDENCE": 0,
            "T1_DE_NOVO_STRUCTURAL_SKETCH": 1,
            "T2_CHEMICAL_SUBCLASS": 2,
            "T3_POLYMER_FAMILY": 3,
            "T3_COMPOSITE_BLEND": 3,
            "T4_EXACT_SPECIES": 4,
        }
        from spectra_axiom.library import is_explicit_override as _is_explicit_lib_override

        is_atr_mod = str(getattr(spec, "modality", "")).lower() in ("diamond_atr", "ge_atr", "znse_atr")
        if (
            _allow_piecewise_kk_rescue
            and (not _is_explicit_lib_override())
            and (not is_atr_mod)
            and _tier_rank.get(str(ep.verdict_tier), 0) < 3
        ):
            from spectra_axiom.frontier_physics import recover_piecewise_kk_km_non_atr

            sp_kk, kk_applied, kk_info = recover_piecewise_kk_km_non_atr(spec)
            if kk_applied:
                f_after = evaluate_measurement_forensics(sp_kk)
                if not (f_after.ir_inactive_suspect or f_after.low_snr_unreliable or f_after.dispersive_distortion):
                    l1_kk, dec_kk = analyze_spectrum_full(
                        sp_kk,
                        basis=basis,
                        max_slots=max_slots,
                        min_delta_r2=min_delta_r2,
                        enable_harrick_tilt=enable_harrick_tilt,
                        enable_shift_alignment=enable_shift_alignment,
                        open_set_r2_thresh=open_set_r2_thresh,
                        open_set_peak_thresh=open_set_peak_thresh,
                        calibrator=calibrator,
                        bom_expected_slots=bom_expected_slots,
                        enable_expert_protocol=True,
                        enable_perturbation_audit=enable_perturbation_audit,
                        precision_profile=precision_profile,
                        _allow_piecewise_kk_rescue=False,
                    )
                    ep_kk = dec_kk.expert_protocol
                    if ep_kk is not None:
                        if kk_info.get("branch") == "piecewise_kk":
                            ep_kk.kk_shadow_recovered = True
                            if ep_kk.verdict_tier == "T4_EXACT_SPECIES":
                                ep_kk.verdict_tier = "T3_POLYMER_FAMILY"
                                ep_kk.species_id = None
                                ep_kk.calibrated_reliability = round(min(float(ep_kk.calibrated_reliability), 0.89), 4)
                        r_base = _tier_rank.get(str(ep.verdict_tier), 0)
                        r_kk = _tier_rank.get(str(ep_kk.verdict_tier), 0)
                        top1_base = float(ep.top_candidates[0]["support_score"]) if ep.top_candidates else 0.0
                        top1_kk = float(ep_kk.top_candidates[0]["support_score"]) if ep_kk.top_candidates else 0.0
                        f1_kk = next(
                            (c.status for c in ep_kk.falsification_checks if c.check_id == "F1_MODUS_TOLLENS"),
                            "",
                        )
                        if r_kk > r_base or (top1_kk > top1_base + 0.06 and f1_kk == "PASS"):
                            _apply_v5_engines(spec, dec_kk, has_custom_basis=(basis is not None))
                            resolve_unified_verdict(dec_kk, spec=spec)
                            return l1_kk, dec_kk
        if _allow_piecewise_kk_rescue:
            _apply_v5_engines(spec, decision, has_custom_basis=(basis is not None))
    if _allow_piecewise_kk_rescue:
        resolve_unified_verdict(decision, spec=spec)
    return l1_report, decision


def _apply_v5_engines(
    spec: Spectrum,
    decision: HierarchicalDecision,
    *,
    has_custom_basis: bool = False,
    promote_mix_to_verdict: bool = False,
) -> None:
    """Wire `v5_identify` and `v5_mix` via `spectra_axiom.library` into `decision.expert_protocol`."""
    import os
    from spectra_axiom.epistemic_engine import CompositeHypothesis
    from spectra_axiom.library import (
        get_active_library,
        is_explicit_override,
        is_feature_off,
        library_status,
    )
    from spectra_axiom.v5_bridge import (
        GROUP_DISPLAY_NAMES,
        canonicalize_family,
        families_agree,
        extract_physics_fallback_summary,
        run_v5_engines,
    )

    ep = decision.expert_protocol
    if ep is None:
        return

    lib_stat = library_status()
    ep.library_status = lib_stat

    def _ep_current_name() -> str | None:
        if ep.verdict_tier[:2] not in ("T3", "T4"):
            return None
        if ep.verdict_tier.startswith("T4") and ep.family_id and ep.species_id:
            return f"{ep.family_id}/{ep.species_id}"
        return ep.family_id

    explicit_lib = is_explicit_override()
    lib = get_active_library()

    if lib is None or is_feature_off("v5_identify") or (not explicit_lib and str(getattr(ep, "species_id", "") or "").startswith("custom_")):
        ev, rival, sep = extract_physics_fallback_summary(spec, ep)
        ep.identified_name = _ep_current_name()
        ep.evidence_bands = ev
        ep.closest_rival = rival
        ep.separating_band = sep
        ep.engine_source = "v4_physics_no_library" if lib is None else "v4_physics"
        if lib is None and lib_stat.get("missing"):
            msg = str(lib_stat.get("message", "Reference library is missing."))
            if ep.abstention_explanation_en:
                if msg not in ep.abstention_explanation_en:
                    ep.abstention_explanation_en = f"{ep.abstention_explanation_en} | {msg}"
            else:
                ep.abstention_explanation_en = msg
        return

    # Use raw unconditioned wavenumbers/absorbance when available so native range (--cut) and baselines match v5_identify/v5_mix
    if (
        spec.raw_wavenumbers is not None
        and spec.raw_absorbance is not None
        and spec.raw_wavenumbers.size >= 20
        and spec.raw_wavenumbers.size == spec.raw_absorbance.size
    ):
        raw_wn = spec.raw_wavenumbers
        raw_y = spec.raw_absorbance
    else:
        raw_wn = spec.wavenumbers
        raw_y = spec.absorbance

    v5_res = run_v5_engines(
        raw_wn,
        raw_y,
        lib,
        run_mix=not is_feature_off("v5_mix"),
        extract_evidence=True,
    )

    ep.evidence_bands = v5_res.evidence_bands
    ep.closest_rival = v5_res.closest_rival
    ep.separating_band = v5_res.separating_band
    ep.mixture_components = list(v5_res.mixture_components)

    # Populate composite hypothesis from v5_mix whenever a 2+ component blend is detected
    if len(v5_res.mixture_components) >= 2 and v5_res.name is not None:
        m_parts = v5_res.mixture_components
        p1, p2 = m_parts[0], m_parts[1]
        n1_en, n1_vi = GROUP_DISPLAY_NAMES.get(p1, (p1, p1))
        n2_en, n2_vi = GROUP_DISPLAY_NAMES.get(p2, (p2, p2))
        if ep.composite_hypothesis is None:
            comps_list = [
                {"family_id": p, "species_id": p, "name_en": GROUP_DISPLAY_NAMES.get(p, (p, p))[0], "name_vi": GROUP_DISPLAY_NAMES.get(p, (p, p))[1], "source": "v5_mix"}
                for p in m_parts
            ]
            ep.composite_hypothesis = CompositeHypothesis(
                primary_species_id=p1,
                primary_family_id=p1,
                primary_name_vi=n1_vi,
                primary_name_en=n1_en,
                secondary_species_id=p2,
                secondary_family_id=p2,
                secondary_name_vi=n2_vi,
                secondary_name_en=n2_en,
                resolved_peaks_cm1=[float(b["wavenumber_cm1"]) for b in v5_res.evidence_bands],
                secondary_mandatory_frac=1.0,
                residual_max_unexp_h=0.0,
                joint_peak_coverage=1.0,
                composite_score=round(float(v5_res.confidence), 4),
                explanation_vi=f"Động cơ giải trộn v5_mix phát hiện hỗn hợp {len(m_parts)} thành phần: {' + '.join(m_parts)}.",
                explanation_en=f"v5_mix detected a {len(m_parts)}-component blend: {' + '.join(m_parts)}.",
                tertiary_species_id=m_parts[2] if len(m_parts) >= 3 else None,
                tertiary_family_id=m_parts[2] if len(m_parts) >= 3 else None,
                tertiary_name_vi=GROUP_DISPLAY_NAMES.get(m_parts[2], (m_parts[2], m_parts[2]))[1] if len(m_parts) >= 3 else None,
                tertiary_name_en=GROUP_DISPLAY_NAMES.get(m_parts[2], (m_parts[2], m_parts[2]))[0] if len(m_parts) >= 3 else None,
                n_components=len(m_parts),
                components=comps_list,
            )

    def _rel_band(val: float) -> str:
        return "HIGH" if val >= 0.85 else ("MODERATE" if val >= 0.65 else "LOW")

    def _commit_named_verdict(
        fam_id: str,
        sp_id: str | None,
        disp_en: str,
        disp_vi: str,
        tier_vi: str,
        *,
        conf: float | None = None,
        identified_name: str | None = None,
        engine_source: str | None = None,
        clear_composite: bool = False,
    ) -> None:
        ep.family_id = fam_id
        ep.species_id = sp_id
        ep.verdict_tier = "T4_EXACT_SPECIES" if sp_id is not None else "T3_POLYMER_FAMILY"
        ep.verdict_tier_vi = tier_vi
        ep.verdict_label_en = disp_en
        ep.verdict_label_vi = disp_vi
        ep.should_abstain = False
        ep.self_error_detected = False
        ep.abstention_explanation_en = None
        ep.abstention_explanation_vi = None
        if clear_composite:
            ep.composite_hypothesis = None
        if conf is not None:
            ep.calibrated_reliability = round(float(conf), 4)
            decision.confidence = ep.calibrated_reliability
        ep.reliability_band = _rel_band(float(ep.calibrated_reliability))
        if identified_name is not None:
            ep.identified_name = identified_name
        if engine_source is not None:
            ep.engine_source = engine_source
        decision.level3_material = disp_en
        decision.level3_material_vi = disp_vi
        decision.decision_level = "LEVEL_3_SPECIFIC" if sp_id else "LEVEL_2_FAMILY"
        decision.abstention_reason = None

    env_promote = os.environ.get("SPECTRA_AXIOM_PROMOTE_MIX", "").strip()
    mix_promote_off = is_feature_off("mix_promote")
    mix_promote_allowed = (not mix_promote_off) and (env_promote != "0")

    def _apply_v5_verdict(res_name: str | None, res_fam: str | None, res_sp: str | None, res_conf: float) -> None:
        if not mix_promote_allowed:
            promote_mix = False
        elif promote_mix_to_verdict or env_promote == "1":
            promote_mix = True
        else:
            promote_mix = bool(v5_res.blend_promoted)
        if promote_mix and len(v5_res.mixture_components) >= 2 and res_name is not None:
            blend_id = "+".join(v5_res.mixture_components)
            ep.family_id = blend_id
            ep.species_id = None
            ep.verdict_tier = "T3_COMPOSITE_BLEND"
            ep.verdict_tier_vi = "T3 — Hỗn hợp đa thành phần (v5_mix)"
            ep.verdict_label_en = " + ".join(GROUP_DISPLAY_NAMES.get(p, (p, p))[0] for p in v5_res.mixture_components)
            ep.verdict_label_vi = " + ".join(GROUP_DISPLAY_NAMES.get(p, (p, p))[1] for p in v5_res.mixture_components)
            ep.should_abstain = False
            ep.self_error_detected = False
            ep.calibrated_reliability = round(float(res_conf), 4)
            ep.reliability_band = _rel_band(res_conf)
            ep.identified_name = blend_id
            ep.engine_source = "v5_identify+v5_mix"
            return

        if res_name is not None and res_fam is not None:
            disp_en, disp_vi = GROUP_DISPLAY_NAMES.get(res_name, GROUP_DISPLAY_NAMES.get(res_fam, (res_name, res_name)))
            tier_vi = "T4 — Xác định loài vật liệu (v5)" if res_sp is not None else "T3 — Xác định họ vật liệu (v5)"
            _commit_named_verdict(
                res_fam, res_sp, disp_en, disp_vi, tier_vi,
                conf=res_conf, identified_name=res_name, engine_source="v5_identify",
            )
        else:
            ep.family_id = None
            ep.species_id = None
            if ep.verdict_tier[:2] in ("T3", "T4"):
                ep.verdict_tier = "T0_ABSTAIN_INSUFFICIENT_EVIDENCE"
                ep.verdict_tier_vi = "T0 — Dừng phán đoán (v5 Abstain)"
                ep.verdict_label_en = "Abstained — outside reference library or insufficient spectral evidence"
                ep.verdict_label_vi = "Tạm dừng kết luận — phổ ngoài thư viện chuẩn hoặc thiếu bằng chứng"
            ep.should_abstain = True
            ep.calibrated_reliability = round(float(res_conf), 4)
            ep.reliability_band = "ABSTAIN"
            ep.identified_name = None
            ep.engine_source = "v5_identify"

    if explicit_lib:
        # Arena or explicit library.use(lib) swap: v5_identify is 100% authoritative
        _apply_v5_verdict(v5_res.name, v5_res.family_id, v5_res.species_id, v5_res.confidence)
        return

    # Default shipped-library mode: combine v5_identify with v4.2.0 backwards-compatible ontology & custom classes
    use_r4_decision = not is_feature_off("r4_factory_decision_fix")
    ep_named = ep.verdict_tier[:2] in ("T3", "T4") and not ep.should_abstain
    v4_canon = canonicalize_family(ep.family_id) if ep.family_id else None
    v4_top_fam = (
        canonicalize_family(ep.top_candidates[0].get("family_id"))
        if ep.top_candidates and ep.top_candidates[0].get("family_id")
        else v4_canon
    )
    lib_groups = set(str(g) for g in np.unique(lib.group)) - {"", "OOD"}
    ud = ep.uncertainty_decomposition or {}
    forensics_blocked = bool(
        decision.forensics is not None
        and (decision.forensics.ir_inactive_suspect or decision.forensics.low_snr_unreliable)
    )

    use_r7_disagree = not is_feature_off("r7_v4_v5_disagreement_abstain")
    use_r7_fb_phys = not is_feature_off("r7_v4_fallback_physics_vet")
    _q_phys_cache: list[Any] = []
    _R7_PHYS_GROUPS = frozenset({"olefin", "polyester", "pvc", "pu", "styrenic", "chloroprene"})

    def _v4_fid_passes_v5_physics(raw_fid: str | None, *, is_composite: bool = False) -> tuple[bool, str]:
        if not use_r7_fb_phys or not raw_fid:
            return True, "skip"
        from spectra_axiom.v5_bridge import V4_FAMILY_TO_CANONICAL
        low = str(raw_fid).strip().lower().split("/", 1)[0]
        canon = V4_FAMILY_TO_CANONICAL.get(low, canonicalize_family(raw_fid) or low)
        if canon not in _R7_PHYS_GROUPS:
            return True, "ext_group"
        from spectra_axiom.v5_identify import _check_group_physics, _get_cache, _prepare_query
        if not _q_phys_cache:
            _q_phys_cache.append(_prepare_query(spec.wavenumbers, spec.absorbance, _get_cache(lib)))
        if _q_phys_cache[0] is None:
            return True, "skip"
        ok_p, rsn_p = _check_group_physics(canon, _q_phys_cache[0])
        if is_composite and (not ok_p) and ("_veto_" in rsn_p) and rsn_p not in {
            "pvc_veto_ester_no_ch", "pvc_veto_monosub_aromatic"
        }:
            return True, "composite_purity_veto_exempt"
        return ok_p, rsn_p

    def _abstain_verdict(
        reason_en: str, reason_vi: str, engine_src: str | None = None, *,
        tier_vi: str = "T2 — Nhóm hóa học (tạm dừng định danh)",
        label_en: str = "Chemical Subclass — requires verification",
        label_vi: str = "Nhóm hóa học — cần kiểm chứng thêm",
        rival_name: str | None = None,
    ) -> None:
        ep.family_id = ep.species_id = ep.composite_hypothesis = ep.identified_name = None
        ep.verdict_tier, ep.verdict_tier_vi = "T2_CHEMICAL_SUBCLASS", tier_vi
        ep.verdict_label_en, ep.verdict_label_vi = label_en, label_vi
        ep.should_abstain, ep.reliability_band = True, "ABSTAIN"
        if engine_src is not None:
            ep.engine_source = engine_src
        ep.abstention_explanation_en, ep.abstention_explanation_vi = reason_en, reason_vi
        if rival_name:
            ep.closest_rival = rival_name
        decision.level3_material = decision.level3_material_vi = None
        decision.decision_level = "LEVEL_1_FUNCTIONAL_ONLY"
        decision.abstention_reason = reason_en

    if v5_res.name is not None:
        if use_r4_decision:
            d1_cos = ud.get("dual_space_d1_cos")
            is_phys_t2_cap = bool(ud.get("v30_nc_filter_drowned", False)) or (
                bool(ud.get("v30_low_dof_inorganic_capped", False))
                and (d1_cos is None or float(d1_cos) < 0.25)
            )
            v4_comp_substantiated = (
                ep.verdict_tier == "T3_COMPOSITE_BLEND"
                and v5_res.unexplained_d1_energy is not None
                and float(v5_res.unexplained_d1_energy) >= 0.40
            )
        else:
            is_phys_t2_cap = True
            v4_comp_substantiated = (ep.verdict_tier == "T3_COMPOSITE_BLEND")

        ch_v = ep.composite_hypothesis if ep.verdict_tier == "T3_COMPOSITE_BLEND" else None
        comp_ok = True
        if ch_v is not None and use_r7_fb_phys:
            p_ok, _ = _v4_fid_passes_v5_physics(getattr(ch_v, "primary_family_id", None), is_composite=True)
            s_ok, _ = _v4_fid_passes_v5_physics(getattr(ch_v, "secondary_family_id", None), is_composite=True)
            comp_ok = p_ok and s_ok
            if not comp_ok:
                v4_comp_substantiated = False

        comp_fams = (
            [canonicalize_family(getattr(ch_v, k, None)) for k in ("primary_family_id", "secondary_family_id")]
            if ch_v is not None else []
        )
        comp_contains_v5 = any(f and families_agree(f, v5_res.family_id) for f in comp_fams)
        v4_comp_disagrees = (
            use_r7_disagree and ep_named and ch_v is not None and comp_ok
            and any(f in lib_groups for f in comp_fams if f) and not comp_contains_v5
        )
        v4_single_disagrees = (
            use_r7_disagree and ep_named and ch_v is None
            and v4_canon in lib_groups and not families_agree(v4_canon, v5_res.family_id)
            and _v4_fid_passes_v5_physics(ep.family_id)[0]
        )

        if ep.verdict_tier == "T2_CHEMICAL_SUBCLASS" and is_phys_t2_cap and families_agree(v4_top_fam, v5_res.family_id):
            ep.identified_name = _ep_current_name()
            ep.engine_source = "v5_identify+v4_t2_cap"
        elif v4_comp_disagrees or v4_single_disagrees:
            v5_disp = GROUP_DISPLAY_NAMES.get(v5_res.family_id, (v5_res.family_id, v5_res.family_id))[0]
            v4_tag = "+".join(f for f in comp_fams if f) if v4_comp_disagrees else str(v4_canon)
            v4_disp = (
                " + ".join(GROUP_DISPLAY_NAMES.get(f, (f, f))[0] for f in comp_fams if f)
                if v4_comp_disagrees
                else GROUP_DISPLAY_NAMES.get(v4_canon, (v4_canon, v4_canon))[0]
            )
            _abstain_verdict(
                f"Engine disagreement between library match ({v5_disp}) and "
                f"functional-group physics ({v4_disp}); both candidates retained for verification.",
                f"Xung đột giữa đối sánh thư viện ({v5_disp}) và "
                f"kiểm tra vật lý nhóm chức ({v4_disp}); giữ cả hai ứng viên để kiểm chứng.",
                "v4_v5_disagreement_abstain",
                rival_name=f"{v5_res.family_id} vs {v4_tag}",
            )
            tc_list = list(ep.top_candidates or [])
            has_v5_tc = any(
                families_agree(canonicalize_family(c.get("family_id")), v5_res.family_id)
                for c in tc_list if c.get("family_id")
            )
            if not has_v5_tc:
                tc_list.insert(0, {
                    "family_id": v5_res.family_id,
                    "support_score": round(float(v5_res.confidence), 4),
                    "source": "v5_identify",
                })
            ep.top_candidates = tc_list
        elif v4_comp_substantiated:
            ep.identified_name = _ep_current_name() or v5_res.name
            ep.engine_source = "v5_identify+v4_composite"
        elif v5_res.blend_promoted and mix_promote_allowed:
            _apply_v5_verdict(v5_res.name, v5_res.family_id, v5_res.species_id, v5_res.confidence)
        elif ep_named and ep.verdict_tier != "T3_COMPOSITE_BLEND" and families_agree(v4_canon, v5_res.family_id):
            if use_r4_decision and v5_res.species_id is not None and not ep.species_id:
                ep.species_id = v5_res.species_id
                ep.verdict_tier = "T4_EXACT_SPECIES"
                ep.verdict_tier_vi = "T4 — Xác định loài vật liệu (v5+v4)"
                disp_en, disp_vi = GROUP_DISPLAY_NAMES.get(
                    v5_res.name, GROUP_DISPLAY_NAMES.get(v5_res.family_id, (v5_res.name, v5_res.name))
                )
                ep.verdict_label_en = disp_en
                ep.verdict_label_vi = disp_vi
                ep.calibrated_reliability = round(max(float(ep.calibrated_reliability), float(v5_res.confidence)), 4)
            ep.identified_name = v5_res.name
            ep.engine_source = "v5_identify+v4_physics"
        elif ep_named and ep.verdict_tier != "T3_COMPOSITE_BLEND" and v4_canon not in lib_groups:
            ep.identified_name = _ep_current_name()
            ep.engine_source = "v4_physics_extended"
        elif (not forensics_blocked) and (use_r4_decision or not ep.self_error_detected):
            _apply_v5_verdict(v5_res.name, v5_res.family_id, v5_res.species_id, v5_res.confidence)
        else:
            ep.identified_name = _ep_current_name()
            ep.engine_source = "v4_physics_guarded"
    else:
        # v5_identify abstained on the compact shipped library; keep v4.2.0 physics verdict if valid
        if not is_feature_off("r4_factory_fallback_vetting"):
            from spectra_axiom.v5_bridge import V4_FAMILY_TO_CANONICAL

            tc = ep.top_candidates or []
            tc0_sup = float(tc[0].get("support_score", 0.0)) if len(tc) >= 1 else 0.0
            tc1_sup = float(tc[1].get("support_score", 0.0)) if len(tc) >= 2 else 0.0
            tc_margin = (tc0_sup - tc1_sup) if len(tc) >= 2 else tc0_sup
            env_cos = ud.get("dual_space_env_cos")
            d1_cos = ud.get("dual_space_d1_cos")
            unexp_en = ud.get("dual_space_unexplained_energy")
            has_falsif_fail = any(
                getattr(f, "status", "") == "FAIL" for f in (ep.falsification_checks or [])
            )

            ch = ep.composite_hypothesis
            if ep.verdict_tier == "T3_COMPOSITE_BLEND" and ch is not None and int(getattr(ch, "n_components", 0) or 0) == 2:
                sec_mand = float(getattr(ch, "secondary_mandatory_frac", 0.0) or 0.0)
                weak_secondary = (sec_mand < 0.90) and (tc1_sup < 0.55)
                poor_blend_fit = (
                    sec_mand < 0.95 and env_cos is not None and float(env_cos) < 0.58
                    and unexp_en is not None and float(unexp_en) > 0.25
                )
                if weak_secondary:
                    prim_fid = getattr(ch, "primary_family_id", None)
                    strong_primary = (
                        bool(prim_fid) and tc0_sup >= 0.82 and tc_margin >= 0.30
                        and env_cos is not None and float(env_cos) >= 0.75
                        and not has_falsif_fail and not forensics_blocked
                    )
                    if strong_primary:
                        prim_low = str(prim_fid).strip().lower()
                        prim_canon = V4_FAMILY_TO_CANONICAL.get(prim_low, canonicalize_family(prim_fid) or prim_low)
                        disp_en, disp_vi = GROUP_DISPLAY_NAMES.get(
                            prim_canon,
                            (getattr(ch, "primary_name_en", None) or prim_fid, getattr(ch, "primary_name_vi", None) or prim_fid),
                        )
                        _commit_named_verdict(
                            prim_fid, None, disp_en, disp_vi,
                            "T3 — Xác định họ vật liệu (v4 vetted)", clear_composite=True,
                        )
                    else:
                        _abstain_verdict(
                            "Secondary composite component lacked mandatory peak confirmation and primary fit was insufficient.",
                            "Thành phần phụ của hỗn hợp thiếu đỉnh xác nhận bắt buộc và độ khớp đơn thành phần chưa đủ mạnh.",
                            tier_vi="T2 — Nhóm hóa học (chưa đủ căn cứ định danh hỗn hợp)",
                            label_en="Chemical Subclass — unverified composite fallback",
                            label_vi="Nhóm hóa học — chưa đủ căn cứ xác nhận hỗn hợp",
                        )
                elif poor_blend_fit:
                    _abstain_verdict(
                        "Composite fallback fit had low dual-space envelope cosine and high unexplained spectral energy.",
                        "Độ khớp phổ hỗn hợp thấp với năng lượng phổ chưa giải thích cao.",
                        tier_vi="T2 — Nhóm hóa học (chưa đủ căn cứ định danh hỗn hợp)",
                        label_en="Chemical Subclass — unverified composite fallback",
                        label_vi="Nhóm hóa học — chưa đủ căn cứ xác nhận hỗn hợp",
                    )
            elif (
                ep.verdict_tier == "T2_CHEMICAL_SUBCLASS"
                and not bool(ud.get("v30_low_dof_inorganic_capped", False))
                and not bool(ud.get("v30_nc_filter_drowned", False))
                and not forensics_blocked
                and len(tc) >= 1 and tc[0].get("family_id")
            ):
                top_raw_fid = str(tc[0]["family_id"])
                top_low = top_raw_fid.strip().lower().split("/", 1)[0]
                top_canon = V4_FAMILY_TO_CANONICAL.get(top_low, canonicalize_family(top_raw_fid) or top_low)
                if (
                    top_canon and top_canon not in lib_groups
                    and (not has_falsif_fail) and float(ep.calibrated_reliability) >= 0.60
                    and tc0_sup >= 0.85 and tc_margin >= 0.30
                    and env_cos is not None and float(env_cos) >= 0.78
                    and d1_cos is not None and float(d1_cos) >= 0.48
                ):
                    disp_en, disp_vi = GROUP_DISPLAY_NAMES.get(top_canon, (top_raw_fid, top_raw_fid))
                    _commit_named_verdict(
                        top_raw_fid, None, disp_en, disp_vi, "T3 — Xác định họ vật liệu (v4 physics)",
                    )

        if use_r7_fb_phys and ep.verdict_tier[:2] in ("T3", "T4") and not ep.should_abstain:
            if ep.verdict_tier == "T3_COMPOSITE_BLEND" and ep.composite_hypothesis is not None:
                ch_fb = ep.composite_hypothesis
                p_fid = getattr(ch_fb, "primary_family_id", None)
                s_fid = getattr(ch_fb, "secondary_family_id", None)
                p_ok, p_rsn = _v4_fid_passes_v5_physics(p_fid, is_composite=True)
                s_ok, s_rsn = _v4_fid_passes_v5_physics(s_fid, is_composite=True)
                if not (p_ok and s_ok):
                    bad_rsn = p_rsn if not p_ok else s_rsn
                    _abstain_verdict(
                        f"Composite fallback component failed vibrational physics ({bad_rsn}).",
                        f"Thành phần hỗn hợp dự phòng không đạt kiểm tra vật lý ({bad_rsn}).",
                        "v4_physics_fallback",
                    )
            else:
                f_ok, f_rsn = _v4_fid_passes_v5_physics(ep.family_id)
                if not f_ok:
                    _abstain_verdict(
                        f"Fallback material candidate failed vibrational physics verification ({f_rsn}).",
                        f"Ứng viên vật liệu dự phòng không đạt kiểm tra vật lý dao động ({f_rsn}).",
                        "v4_physics_fallback",
                    )
        ep.identified_name = _ep_current_name()
        ep.engine_source = "v4_physics_fallback"
        if not ep.evidence_bands:
            ev, rival, sep = extract_physics_fallback_summary(spec, ep)
            ep.evidence_bands = ev
            if ep.closest_rival is None:
                ep.closest_rival = rival
            if ep.separating_band is None:
                ep.separating_band = sep


def _confidence_band_vi(conf: float, is_named: bool) -> str:
    if not is_named:
        return "Chưa đủ căn cứ"
    if conf >= 0.85:
        return "Cao"
    if conf >= 0.65:
        return "Trung bình"
    return "Thấp"


def _default_next_step(is_named: bool, ep: Any, decision: HierarchicalDecision) -> tuple[str, str]:
    if ep is not None and getattr(ep, "next_experiments", None):
        first = ep.next_experiments[0]
        vi = str(getattr(first, "action_vi", "") or "").strip()
        en = str(getattr(first, "action_en", "") or "").strip()
        if vi or en:
            return (vi or en, en or vi)
    fr = getattr(decision, "forensics", None)
    if fr is not None and getattr(fr, "recommended_crystal", None):
        rec = str(fr.recommended_crystal).strip()
        if rec:
            return (rec, rec)
    if is_named:
        return (
            "Đối chiếu nhanh với mẫu chuẩn nội bộ của lô cùng chế độ đo để xác nhận.",
            "Cross-check against the lot's in-house reference standard under the same measurement mode.",
        )
    return (
        "Lau sạch bề mặt/tinh thể ATR, tăng lực ép và đo lại dải 400-4000 cm⁻¹; nếu là vật liệu mới hãy đo mẫu chuẩn đối chứng.",
        "Clean the ATR crystal/sample, increase contact pressure, and re-measure across 400-4000 cm^-1; measure a reference standard if new.",
    )


def _resolve_plain_names_for_verdict(
    canonical_name: str | None,
    ep: Any,
    decision: HierarchicalDecision,
) -> tuple[str, str]:
    from spectra_axiom.v5_bridge import resolve_group_display_names

    # Prefer nomenclature.resolve_plain_material_name if available (added/enriched in Commit 2)
    try:
        from spectra_axiom.nomenclature import resolve_plain_material_name

        vi_name = resolve_plain_material_name(
            canonical_name=canonical_name,
            ep=ep,
            lang="vi",
        )
        en_name = resolve_plain_material_name(
            canonical_name=canonical_name,
            ep=ep,
            lang="en",
        )
        if vi_name and en_name:
            return vi_name, en_name
    except ImportError:
        pass

    if ep is not None and getattr(ep, "verdict_tier", "") == "T3_COMPOSITE_BLEND":
        ch = getattr(ep, "composite_hypothesis", None)
        if ch is not None and getattr(ch, "components", None):
            vi_parts = [str(c.get("name_vi") or resolve_group_display_names(c.get("family_id"))[1]) for c in ch.components]
            en_parts = [str(c.get("name_en") or resolve_group_display_names(c.get("family_id"))[0]) for c in ch.components]
            return (" + ".join(vi_parts), " + ".join(en_parts))

    if ep is not None:
        v_vi = str(getattr(ep, "verdict_label_vi", "") or "").strip()
        v_en = str(getattr(ep, "verdict_label_en", "") or "").strip()
        if v_vi and "/" not in v_vi and "_" not in v_vi:
            return (v_vi, v_en or v_vi)

    en_n, vi_n = resolve_group_display_names(canonical_name)
    return (vi_n, en_n)


def resolve_unified_verdict(
    decision: HierarchicalDecision,
    spec: Spectrum | None = None,
) -> UnifiedVerdict | None:
    """Single source of truth deciding the final verdict and reconciling `decision_level` with `expert_protocol`.

    Toggleable via `SPECTRA_AXIOM_OFF=unified_verdict` for direct ON/OFF ablation on `bench/arena.py report`.
    """
    from spectra_axiom.library import is_feature_off
    from spectra_axiom.v5_bridge import extract_physics_fallback_summary, resolve_group_display_names

    if is_feature_off("unified_verdict"):
        return None

    ep = getattr(decision, "expert_protocol", None)

    if ep is not None:
        raw_tier = str(getattr(ep, "verdict_tier", "") or "T0_ABSTAIN_INSUFFICIENT_EVIDENCE")
        should_abstain = bool(getattr(ep, "should_abstain", False))
        self_err = bool(getattr(ep, "self_error_detected", False))
        tier_is_named = raw_tier[:2] in ("T3", "T4")

        # Enforce zero internal contradiction inside expert_protocol itself
        if tier_is_named and (should_abstain or self_err):
            ep.verdict_tier = "T0_ABSTAIN_INSUFFICIENT_EVIDENCE"
            raw_tier = ep.verdict_tier
            tier_is_named = False

        is_named = tier_is_named
        conf = round(float(getattr(ep, "calibrated_reliability", decision.confidence) or 0.0), 4)
        engine_source = str(getattr(ep, "engine_source", "") or "v4_physics")

        if is_named:
            canonical_level = "LEVEL_3_SPECIFIC" if raw_tier == "T4_EXACT_SPECIES" else "LEVEL_2_FAMILY"
            canon_name = getattr(ep, "identified_name", None)
            if not canon_name:
                if raw_tier.startswith("T4") and ep.family_id and ep.species_id:
                    canon_name = f"{ep.family_id}/{ep.species_id}"
                else:
                    canon_name = ep.family_id or ep.species_id
            disp_vi, disp_en = _resolve_plain_names_for_verdict(canon_name, ep, decision)

            decision.decision_level = canonical_level
            decision.confidence = conf
            decision.abstention_reason = None
            decision.level3_material = disp_en
            decision.level3_material_vi = disp_vi
            ep.identified_name = canon_name
            if not decision.level2_families:
                decision.level2_families = [disp_vi]
        else:
            is_open_set = bool(
                decision.residual.open_set_flag
                or self_err
                or raw_tier in ("T0_ABSTAIN_INSUFFICIENT_EVIDENCE", "T1_DE_NOVO_STRUCTURAL_SKETCH")
            )
            canonical_level = "OPEN_SET_ALERT" if is_open_set else "LEVEL_1_GROUPS_ONLY"
            canon_name = None
            disp_vi = "chưa đủ căn cứ"
            disp_en = "insufficient evidence"

            decision.decision_level = canonical_level
            decision.confidence = conf
            decision.level3_material = None
            decision.level3_material_vi = None
            ep.identified_name = None
            if not decision.abstention_reason:
                decision.abstention_reason = str(
                    getattr(ep, "abstention_explanation_vi", None)
                    or "Chưa đủ căn cứ quang phổ để kết luận vật liệu cụ thể."
                )

        # Ensure evidence bands, closest rival, and separating band are populated
        ev_bands = list(getattr(ep, "evidence_bands", None) or [])
        rival = getattr(ep, "closest_rival", None)
        sep_band = getattr(ep, "separating_band", None)
        if spec is not None and (not ev_bands or rival is None or sep_band is None):
            fb_ev, fb_riv, fb_sep = extract_physics_fallback_summary(spec, ep)
            if not ev_bands:
                ev_bands = fb_ev
                ep.evidence_bands = ev_bands
            if rival is None:
                rival = fb_riv
                ep.closest_rival = rival
            if sep_band is None:
                sep_band = fb_sep
                ep.separating_band = sep_band

        from spectra_axiom.nomenclature import (
            assign_vibrational_band_vi,
            format_separating_band_vi,
            resolve_plain_material_name,
        )

        ev_enriched: list[dict[str, Any]] = []
        for b in ev_bands[:3]:
            bc = dict(b)
            if "wavenumber_cm1" in bc:
                bc["assignment_vi"] = assign_vibrational_band_vi(
                    float(bc["wavenumber_cm1"]), str(bc.get("assignment") or "")
                )
            ev_enriched.append(bc)
        ev_bands = ev_enriched

        if isinstance(rival, dict):
            riv_copy = dict(rival)
            riv_raw = riv_copy.get("name")
            r_vi = resolve_plain_material_name(str(riv_raw) if riv_raw else None, lang="vi")
            r_en = resolve_plain_material_name(str(riv_raw) if riv_raw else None, lang="en")
            riv_copy["display_name_vi"] = r_vi
            riv_copy["display_name_en"] = r_en
        else:
            riv_copy = None

        if isinstance(sep_band, dict):
            sep_copy = dict(sep_band)
            if "wavenumber_cm1" in sep_copy:
                sep_copy["assignment_vi"] = assign_vibrational_band_vi(
                    float(sep_copy["wavenumber_cm1"]), str(sep_copy.get("assignment") or "")
                )
            riv_vi_lbl = (riv_copy or {}).get("display_name_vi") or "chất đối chứng"
            win_vi_lbl = disp_vi if is_named else "mẫu đo"
            sep_copy["description_vi"] = format_separating_band_vi(sep_copy, win_vi_lbl, riv_vi_lbl)
        else:
            sep_copy = None
        next_vi, next_en = _default_next_step(is_named, ep, decision)

        uv = UnifiedVerdict(
            is_named=is_named,
            status="IDENTIFIED" if is_named else "ABSTAIN",
            decision_level=canonical_level,
            verdict_tier=raw_tier,
            canonical_name=canon_name,
            display_name_vi=disp_vi,
            display_name_en=disp_en,
            confidence=conf,
            confidence_band_vi=_confidence_band_vi(conf, is_named),
            evidence_bands=ev_bands[:3],
            closest_rival=riv_copy,
            separating_band=sep_copy,
            next_step_vi=next_vi,
            next_step_en=next_en,
            engine_source=engine_source,
        )
        decision.unified_verdict = uv
        return uv

    # Fallback when enable_expert_protocol=False
    is_named = decision.decision_level in ("LEVEL_3_SPECIFIC", "LEVEL_2_FAMILY")
    conf = round(float(decision.confidence or 0.0), 4)
    disp_vi = (decision.level3_material_vi or decision.level3_material or "chưa đủ căn cứ") if is_named else "chưa đủ căn cứ"
    disp_en = (decision.level3_material or decision.level3_material_vi or "insufficient evidence") if is_named else "insufficient evidence"
    next_vi, next_en = _default_next_step(is_named, None, decision)
    uv = UnifiedVerdict(
        is_named=is_named,
        status="IDENTIFIED" if is_named else "ABSTAIN",
        decision_level=decision.decision_level,
        verdict_tier="T4_EXACT_SPECIES" if decision.decision_level == "LEVEL_3_SPECIFIC" else (
            "T3_POLYMER_FAMILY" if decision.decision_level == "LEVEL_2_FAMILY" else "T0_ABSTAIN_INSUFFICIENT_EVIDENCE"
        ),
        canonical_name=decision.level3_material if is_named else None,
        display_name_vi=disp_vi,
        display_name_en=disp_en,
        confidence=conf,
        confidence_band_vi=_confidence_band_vi(conf, is_named),
        evidence_bands=[],
        closest_rival=None,
        separating_band=None,
        next_step_vi=next_vi,
        next_step_en=next_en,
        engine_source="stage3_only",
    )
    decision.unified_verdict = uv
    return uv


def extract_unified_verdict(decision_or_dict: HierarchicalDecision | dict[str, Any]) -> dict[str, Any]:
    """Read the canonical unified verdict dict from either a `HierarchicalDecision` or a serialized decision dict."""
    if isinstance(decision_or_dict, HierarchicalDecision):
        uv = decision_or_dict.unified_verdict or resolve_unified_verdict(decision_or_dict)
        if uv is not None:
            return asdict(uv)
        ep = decision_or_dict.expert_protocol
        is_named = bool(ep is not None and str(ep.verdict_tier)[:2] in ("T3", "T4") and not ep.should_abstain)
        conf_raw = float(ep.calibrated_reliability if ep is not None else decision_or_dict.confidence)
        return {
            "is_named": is_named,
            "status": "IDENTIFIED" if is_named else "ABSTAIN",
            "decision_level": decision_or_dict.decision_level,
            "verdict_tier": str(ep.verdict_tier) if ep is not None else "T0_ABSTAIN_INSUFFICIENT_EVIDENCE",
            "canonical_name": ep.identified_name if (ep is not None and is_named) else None,
            "display_name_vi": ep.verdict_label_vi if (ep is not None and is_named) else "chưa đủ căn cứ",
            "display_name_en": ep.verdict_label_en if (ep is not None and is_named) else "insufficient evidence",
            "confidence": round(conf_raw, 4),
            "confidence_band_vi": _confidence_band_vi(conf_raw, is_named),
            "evidence_bands": list(ep.evidence_bands[:3]) if (ep is not None and getattr(ep, "evidence_bands", None)) else [],
            "closest_rival": getattr(ep, "closest_rival", None) if ep is not None else None,
            "separating_band": getattr(ep, "separating_band", None) if ep is not None else None,
            "next_step_vi": "",
            "next_step_en": "",
            "engine_source": str(getattr(ep, "engine_source", "") or "") if ep is not None else "",
        }

    existing = decision_or_dict.get("unified_verdict")
    if isinstance(existing, dict) and "is_named" in existing:
        return dict(existing)

    ep = decision_or_dict.get("expert_protocol") or {}
    ep_tier = str(ep.get("verdict_tier") or "")
    dec_level = str(decision_or_dict.get("decision_level") or "")
    if ep and ep_tier:
        is_named = (ep_tier[:2] in ("T3", "T4")) and (not bool(ep.get("should_abstain", False))) and (not bool(ep.get("self_error_detected", False)))
        conf = round(float(ep.get("calibrated_reliability", decision_or_dict.get("confidence", 0.0)) or 0.0), 4)
        disp_vi = str(ep.get("verdict_label_vi") or decision_or_dict.get("level3_material_vi") or ep.get("verdict_label_en") or "chưa đủ căn cứ") if is_named else "chưa đủ căn cứ"
        disp_en = str(ep.get("verdict_label_en") or decision_or_dict.get("level3_material") or ep.get("verdict_label_vi") or "insufficient evidence") if is_named else "insufficient evidence"
        canon = ep.get("identified_name") or ep.get("family_id") if is_named else None
        out_level = ("LEVEL_3_SPECIFIC" if ep_tier == "T4_EXACT_SPECIES" else "LEVEL_2_FAMILY") if is_named else (
            "OPEN_SET_ALERT" if (ep_tier in ("T0_ABSTAIN_INSUFFICIENT_EVIDENCE", "T1_DE_NOVO_STRUCTURAL_SKETCH") or dec_level == "OPEN_SET_ALERT") else "LEVEL_1_GROUPS_ONLY"
        )
    else:
        is_named = dec_level.startswith("LEVEL_3") or dec_level.startswith("LEVEL_2")
        conf = round(float(decision_or_dict.get("confidence", 0.0) or 0.0), 4)
        disp_vi = str(decision_or_dict.get("level3_material_vi") or decision_or_dict.get("level3_material") or "chưa đủ căn cứ") if is_named else "chưa đủ căn cứ"
        disp_en = str(decision_or_dict.get("level3_material") or decision_or_dict.get("level3_material_vi") or "insufficient evidence") if is_named else "insufficient evidence"
        canon = decision_or_dict.get("level3_material") if is_named else None
        out_level = dec_level or ("LEVEL_3_SPECIFIC" if is_named else "OPEN_SET_ALERT")
    return {
        "is_named": is_named,
        "status": "IDENTIFIED" if is_named else "ABSTAIN",
        "decision_level": out_level,
        "verdict_tier": ep_tier or ("T4_EXACT_SPECIES" if is_named else "T0_ABSTAIN_INSUFFICIENT_EVIDENCE"),
        "canonical_name": canon,
        "display_name_vi": disp_vi,
        "display_name_en": disp_en,
        "confidence": conf,
        "confidence_band_vi": _confidence_band_vi(conf, is_named),
        "evidence_bands": list((ep.get("evidence_bands") or [])[:3]),
        "closest_rival": ep.get("closest_rival"),
        "separating_band": ep.get("separating_band"),
        "next_step_vi": "",
        "next_step_en": "",
        "engine_source": str(ep.get("engine_source") or ""),
    }
