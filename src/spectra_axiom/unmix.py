"""Stage 3 & Stage 4: Amplitude-invariant class-capped NNLS unmixing, open-set residual gate, 4-way triage, and post-hoc BOM."""

from __future__ import annotations

from dataclasses import dataclass, field
import json
from pathlib import Path
from typing import Any

import numpy as np
from scipy.optimize import nnls
from scipy.signal import find_peaks

from spectra_axiom.opus_io import Spectrum, load_opus_file
from spectra_axiom.rules_l1 import Level1Report, evaluate_level1_rules

# Standard unmixing wavenumber grid covering common MCT/ZnSe (650 cm^-1) to O-H/N-H (3700 cm^-1).
UNMIX_GRID_MIN = 650.0
UNMIX_GRID_MAX = 3700.0
UNMIX_GRID_STEP = 2.0


@dataclass(frozen=True)
class ArchetypeAtom:
    """Single canonical spectral basis atom belonging to a chemical family slot."""

    atom_id: str
    slot_id: str
    family_label: str
    material_label: str
    wavenumbers: np.ndarray
    profile: np.ndarray  # Baseline-corrected non-negative profile on wavenumbers


@dataclass
class UnmixedComponent:
    """One active chemical component identified by Stage 3 sparse NNLS."""

    atom_id: str
    slot_id: str
    family_label: str
    material_label: str
    weight: float
    weight_fraction: float
    marginal_r2: float
    swap_margin: float


@dataclass
class ResidualTriage:
    """Stage 4 four-way residual disposition on confident-only refit residual r_C."""

    open_set_flag: bool
    disposition: str  # EXPLAINED | AQUEOUS_MOISTURE | BIOLOGICAL_PROTEIN_LIPID | OXIDATION_CARBONYL | UNKNOWN_CONTAMINANT
    explained_r2: float
    unexplained_peak_ratio: float
    unexplained_peaks_cm1: list[float] = field(default_factory=list)
    notes: str = ""


@dataclass
class HierarchicalDecision:
    """Complete Stage 1 -> Stage 4 hierarchical identification + strictly post-hoc BOM report."""

    level1_summary: list[str]
    level2_families: list[str]
    level3_material: str | None
    decision_level: str  # LEVEL_3_SPECIFIC | LEVEL_2_FAMILY | LEVEL_1_GROUPS_ONLY | OPEN_SET_ALERT
    confidence: float
    abstention_reason: str | None
    components: list[UnmixedComponent]
    residual: ResidualTriage
    harrick_tilt_c: float
    far_ir_cutoff_warning: bool
    bom_status: str  # NOT_PROVIDED | BOM_CONSISTENT | BOM_UNEXPECTED_MATERIAL | OPEN_SET_CONTAMINANT
    bom_notes: str = ""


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
    entries: list[tuple[Path, str, str, str]],
    *,
    modality: str = "auto",
) -> list[ArchetypeAtom]:
    """Build a compact local QC basis from pure reference .0 files: (path, slot_id, family_label, material_label)."""
    grid = _standard_grid()
    atoms: list[ArchetypeAtom] = []
    for path, slot_id, family_label, material_label in entries:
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
        "version": "0.2",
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
    """Flag pure inorganic metal-oxide-like cutoff behavior when absorbance rises near low-wn cutoff without organic L1 hits."""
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


def _solve_slot_capped_nnls(
    y_norm: np.ndarray,
    D_norm: np.ndarray,
    slot_ids: list[str],
    *,
    max_slots: int = 3,
    min_delta_r2: float = 0.04,
) -> tuple[list[int], np.ndarray, float]:
    """Forward-stepwise class-capped NNLS enforcing <=1 active column per slot and <= max_slots total."""
    n_atoms = D_norm.shape[1]
    selected: list[int] = []
    used_slots: set[str] = set()
    best_r2 = 0.0
    best_w = np.array([], dtype=float)

    for _ in range(max_slots):
        cand_best_idx = -1
        cand_best_r2 = best_r2
        cand_best_w = best_w

        for j in range(n_atoms):
            if j in selected or slot_ids[j] in used_slots:
                continue
            cols = selected + [j]
            w, _ = nnls(D_norm[:, cols], y_norm)
            if w[-1] <= 1e-6:
                continue
            fit = D_norm[:, cols] @ w
            r2 = float(1.0 - np.sum((y_norm - fit) ** 2))
            if r2 > cand_best_r2:
                cand_best_r2 = r2
                cand_best_idx = j
                cand_best_w = w

        if cand_best_idx < 0 or (cand_best_r2 - best_r2) < min_delta_r2:
            break
        selected.append(cand_best_idx)
        used_slots.add(slot_ids[cand_best_idx])
        best_r2 = cand_best_r2
        best_w = cand_best_w

    # Pruning pass: drop any component whose non-refitted removal drops R^2 by < min_delta_r2 or weight frac < 0.08
    while len(selected) > 1:
        w_sum = float(np.sum(best_w))
        weakest_pos = -1
        weakest_drop = 1e9
        for pos in range(len(selected)):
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

    return selected, best_w, best_r2


def _triage_residual(
    wn: np.ndarray,
    y_norm: np.ndarray,
    fit_norm: np.ndarray,
    explained_r2: float,
    *,
    open_set_r2_thresh: float = 0.80,
    open_set_peak_thresh: float = 0.25,
) -> ResidualTriage:
    """Confident-only residual triage with +-6 cm^-1 ATR shift-ripple guard and 4-way disposition."""
    resid = y_norm - fit_norm
    resid_pos = np.maximum(resid, 0.0)
    y_max = float(max(np.max(y_norm), 1e-6))

    pks, props = find_peaks(resid_pos, height=0.10 * y_max, prominence=0.08 * y_max, distance=4)
    true_pks: list[tuple[float, float]] = []
    for i, idx in enumerate(pks):
        # +-6 cm^-1 shift-ripple guard (rejects minor ATR dispersion shift derivatives adjacent to strong modeled bands)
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
        )

    def _has_band(lo: float, hi: float, min_ratio: float = 0.12) -> bool:
        m = (wn >= lo) & (wn <= hi)
        if not np.any(m):
            return False
        return float(np.max(resid_pos[m])) / y_max >= min_ratio

    if _has_band(3150.0, 3580.0, 0.18) and _has_band(1615.0, 1665.0, 0.14) and not _has_band(1515.0, 1570.0, 0.12):
        disp = "AQUEOUS_MOISTURE"
        note = "Broad unexplained O-H (~3350 cm^-1) + H-O-H bend (~1640 cm^-1) indicates aqueous/moisture residue."
    elif (_has_band(1620.0, 1680.0, 0.15) and _has_band(1515.0, 1570.0, 0.12)) or (
        _has_band(1735.0, 1758.0, 0.15) and _has_band(2845.0, 2935.0, 0.15)
    ):
        disp = "BIOLOGICAL_PROTEIN_LIPID"
        note = "Unexplained Amide I/II or triglyceride lipid bands indicate biological/food/skin contaminant."
    elif _has_band(1695.0, 1765.0, 0.15):
        disp = "OXIDATION_CARBONYL"
        note = "Unexplained carbonyl band (1700-1765 cm^-1) indicates surface oxidation, ester additive, or adhesive contaminant."
    else:
        disp = "UNKNOWN_CONTAMINANT"
        note = "Unexplained residual bands outside modeled material basis (possible foreign substance or unlisted additive)."

    return ResidualTriage(
        open_set_flag=True,
        disposition=disp,
        explained_r2=round(explained_r2, 4),
        unexplained_peak_ratio=round(max_unexp_ratio, 3),
        unexplained_peaks_cm1=pk_wns,
        notes=note,
    )


def analyze_spectrum_full(
    spec: Spectrum,
    *,
    basis: list[ArchetypeAtom] | None = None,
    max_slots: int = 3,
    min_delta_r2: float = 0.04,
    enable_harrick_tilt: bool = False,
    open_set_r2_thresh: float = 0.80,
    open_set_peak_thresh: float = 0.25,
    bom_expected_slots: list[str] | None = None,
) -> tuple[Level1Report, HierarchicalDecision]:
    """Run complete Stage 2 -> Stage 3 -> Stage 4 pipeline with strictly post-hoc BOM tagging."""
    l1_report = evaluate_level1_rules(spec)
    far_ir_warn = _detect_far_ir_cutoff_warning(spec, l1_report)
    atoms = basis if basis is not None else build_default_physics_basis()

    # Align spectrum & basis onto common observable channels inside [max(650, min_wn), min(3700, max_wn)].
    grid = atoms[0].wavenumbers
    obs_lo = max(UNMIX_GRID_MIN, spec.min_wn)
    obs_hi = min(UNMIX_GRID_MAX, spec.max_wn)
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
            harrick_tilt_c=0.0,
            far_ir_cutoff_warning=far_ir_warn,
            bom_status="NOT_PROVIDED" if bom_expected_slots is None else "OPEN_SET_CONTAMINANT",
        )
        return l1_report, decision

    y_norm = y_act / y_norm_val
    D_raw = np.column_stack([a.profile[active_ch] for a in atoms])
    slot_ids = [a.slot_id for a in atoms]

    tilt_grid = (0.0,) if not enable_harrick_tilt else (-0.25, -0.12, 0.0, 0.12, 0.25)
    best_overall: tuple[float, float, list[int], np.ndarray, np.ndarray] | None = None

    for c_tilt in tilt_grid:
        if c_tilt == 0.0:
            D_tilted = D_raw
        else:
            factor = np.exp(-c_tilt * (wn_act / 1000.0))[:, None]
            D_tilted = D_raw * factor
        col_norms = np.linalg.norm(D_tilted, axis=0)
        valid_cols = col_norms > 1e-8
        D_norm = np.zeros_like(D_tilted)
        D_norm[:, valid_cols] = D_tilted[:, valid_cols] / col_norms[valid_cols]

        sel, w, r2 = _solve_slot_capped_nnls(
            y_norm,
            D_norm,
            slot_ids,
            max_slots=max_slots,
            min_delta_r2=min_delta_r2,
        )
        # Mild penalty on non-zero Harrick tilt so c=0 wins unless tilt clearly improves R^2
        penalized_r2 = r2 - 0.015 * abs(c_tilt)
        if best_overall is None or penalized_r2 > best_overall[0]:
            best_overall = (penalized_r2, c_tilt, sel, w, D_norm)

    assert best_overall is not None
    _, best_tilt, selected, weights, D_norm = best_overall

    if len(selected) == 0:
        fit_norm = np.zeros_like(y_norm)
        explained_r2 = 0.0
    else:
        fit_norm = D_norm[:, selected] @ weights
        explained_r2 = float(1.0 - np.sum((y_norm - fit_norm) ** 2))

    # Compute exact marginal R^2 (y_{-r} non-refitted drop) and swap test margin for each selected component.
    components: list[UnmixedComponent] = []
    w_total = float(np.sum(weights)) if weights.size > 0 else 1.0
    for pos, atom_idx in enumerate(selected):
        atom = atoms[atom_idx]
        w_minus = weights.copy()
        w_minus[pos] = 0.0
        fit_minus = D_norm[:, selected] @ w_minus
        r2_minus = float(1.0 - np.sum((y_norm - fit_minus) ** 2))
        marg_r2 = max(0.0, explained_r2 - r2_minus)

        # Swap test: best R^2 if we replace atom_idx with any atom from a DIFFERENT slot
        best_alt_r2 = r2_minus
        for alt_idx, alt_atom in enumerate(atoms):
            if alt_atom.slot_id == atom.slot_id or alt_idx in selected:
                continue
            alt_cols = selected.copy()
            alt_cols[pos] = alt_idx
            w_alt, _ = nnls(D_norm[:, alt_cols], y_norm)
            fit_alt = D_norm[:, alt_cols] @ w_alt
            r2_alt = float(1.0 - np.sum((y_norm - fit_alt) ** 2))
            if r2_alt > best_alt_r2:
                best_alt_r2 = r2_alt
        swap_margin = explained_r2 - best_alt_r2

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
            )
        )

    components.sort(key=lambda c: c.weight_fraction, reverse=True)

    # Stage 4A: Open-Set Residual Triage strictly on confident components
    triage = _triage_residual(
        wn_act,
        y_norm,
        fit_norm,
        explained_r2,
        open_set_r2_thresh=open_set_r2_thresh,
        open_set_peak_thresh=open_set_peak_thresh,
    )

    # Stage 4B: Hierarchical Abstention Policy (Level 3 -> Level 2 -> Level 1 / Open-Set)
    l1_summary = [f"{f.label} ({f.status})" for f in l1_report.present_groups]
    l2_families = [f"{c.family_label} ({c.weight_fraction*100:.0f}%)" for c in components]
    top_swap = components[0].swap_margin if components else 0.0
    any_trunc = any(f.truncated_verification for f in l1_report.present_groups)

    if triage.open_set_flag:
        dec_level = "OPEN_SET_ALERT"
        l3_mat = None
        conf = round(max(0.0, min(0.55, explained_r2 * 0.6)), 3)
        abst_reason = f"Open-set residual triggered ({triage.disposition}; R^2={explained_r2:.3f}, max_unexp={triage.unexplained_peak_ratio:.2f})."
    elif explained_r2 >= 0.88 and top_swap >= 0.025 and not any_trunc:
        dec_level = "LEVEL_3_SPECIFIC"
        l3_mat = " + ".join(f"{c.material_label} ({c.weight_fraction*100:.0f}%)" for c in components)
        conf = round(min(0.97, 0.65 + 0.30 * min(1.0, explained_r2) + 0.15 * min(0.2, top_swap)), 3)
        abst_reason = None
    elif explained_r2 >= 0.80 and len(components) > 0:
        dec_level = "LEVEL_2_FAMILY"
        l3_mat = None
        conf = round(min(0.84, 0.50 + 0.35 * explained_r2), 3)
        reasons = []
        if explained_r2 < 0.88:
            reasons.append(f"R^2={explained_r2:.3f} < 0.88")
        if top_swap < 0.025:
            reasons.append(f"swap_margin={top_swap:.3f} < 0.025 (similar family overlap)")
        if any_trunc:
            reasons.append("Level 1 band verification truncated by detector cutoff/mask")
        abst_reason = "Abstained from Level 3: " + "; ".join(reasons)
    else:
        dec_level = "LEVEL_1_GROUPS_ONLY"
        l3_mat = None
        conf = round(max(0.0, min(0.50, explained_r2 * 0.5)), 3)
        abst_reason = "Insufficient Stage 3 fit; report grounded Level 1 functional groups only."

    # Strictly Post-Hoc BOM Tagging (never constrains Stage 3 solver)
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
        harrick_tilt_c=round(best_tilt, 3),
        far_ir_cutoff_warning=far_ir_warn,
        bom_status=bom_status,
        bom_notes=bom_notes,
    )
    return l1_report, decision
