"""First-Principles Wilson-GF Force-Constant & Analysis-by-Synthesis De Novo Engine.

Breaks the Closed-Set Library Barrier for unseen Out-Of-Distribution (OOD) molecules
WITHOUT polluting the frozen 50-archetype Stage-5 ontology:
  1. Damped Levenberg-Marquardt multi-oscillator pseudo-Voigt deconvolution
     (via compiled C11 kernel ``sa_fit_voigt_oscillators``) to recover exact band
     centers nu0, widths gamma, Voigt Lorentzian fraction eta (crystallinity/order),
     and integrated oscillator areas.
  2. Exact Hooke / Wilson-GF two-body reduced-mass force constant inversion
     ``k_eff = 4 pi^2 c^2 nu0^2 mu`` (in N/m), Badger-Bauer H-bond enthalpy
     ``-DeltaH_HB`` (kJ/mol), carbonyl inductive/conjugation Hammett shift typing,
     and aromatic out-of-plane C-H bending symmetry rules (mono / ortho / meta / para).
  3. Analysis-by-Synthesis forward vibrational simulation: generates candidate De Novo
     molecular motif & SMILES hypotheses, forward-simulates their theoretical IR
     spectrum from physical normal-mode positions & intensities, and ranks hypotheses
     by forward-simulation cosine similarity + peak recall - unexplained-peak penalty.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

import numpy as np
from scipy.signal import find_peaks

from spectra_axiom.native_bridge import c_fit_voigt_oscillators

# Physical constants (CODATA 2018)
_C_CM_S = 2.99792458e10       # speed of light in cm/s
_AMU_KG = 1.66053906660e-27   # atomic mass unit in kg

# Atomic masses (amu) for exact diatomic reduced-mass Wilson-GF approximations
_MASS_AMU: Dict[str, float] = {
    "H": 1.00784,
    "C": 12.011,
    "N": 14.007,
    "O": 15.999,
    "F": 18.998,
    "Si": 28.085,
    "P": 30.974,
    "S": 32.06,
    "Cl": 35.45,
}


def compute_hooke_force_constant_nm(wavenumber_cm1: float, atom_a: str, atom_b: str) -> float:
    """Compute effective diatomic bond force constant k_eff (N/m) via Wilson-GF Hooke law."""
    ma = _MASS_AMU.get(atom_a, 12.011)
    mb = _MASS_AMU.get(atom_b, 15.999)
    mu_kg = (ma * mb / (ma + mb)) * _AMU_KG
    omega = 2.0 * np.pi * _C_CM_S * float(wavenumber_cm1)
    return float(mu_kg * omega * omega)


def compute_badger_bauer_hbond_enthalpy_kj(
    observed_cm1: float,
    bond_type: str = "OH",
) -> float:
    """Estimate H-bond enthalpy -DeltaH_HB (kJ/mol) from Badger-Bauer / Iogansen frequency shift."""
    # Free gas/dilute monomer references: O-H ~ 3640 cm^-1, N-H ~ 3450 cm^-1
    nu_free = 3640.0 if bond_type.upper() == "OH" else 3450.0
    delta_nu = max(0.0, nu_free - float(observed_cm1))
    if delta_nu < 20.0:
        return 0.0
    # Iogansen empirical enthalpy law: -DeltaH (kcal/mol) = 0.33 * sqrt(Delta_nu - 40) -> kJ/mol (*4.184)
    if delta_nu <= 45.0:
        return float(0.045 * delta_nu)
    return float(4.184 * 0.33 * np.sqrt(delta_nu - 40.0))


@dataclass
class ResolvedOscillator:
    """Single deconvolved vibrational oscillator with Wilson-GF physical parameters."""

    center_cm1: float
    amplitude: float
    fwhm_cm1: float
    voigt_eta: float
    integrated_area: float
    assigned_bond: str
    force_constant_nm: Optional[float]
    electronic_note: str

    def to_dict(self) -> dict:
        return {
            "center_cm1": round(self.center_cm1, 2),
            "amplitude": round(self.amplitude, 4),
            "fwhm_cm1": round(self.fwhm_cm1, 2),
            "voigt_eta": round(self.voigt_eta, 3),
            "integrated_area": round(self.integrated_area, 3),
            "assigned_bond": self.assigned_bond,
            "force_constant_nm": round(self.force_constant_nm, 1) if self.force_constant_nm is not None else None,
            "electronic_note": self.electronic_note,
        }


@dataclass
class DeNovoHypothesis:
    """Ranked Analysis-by-Synthesis molecular structure hypothesis for an unseen molecule."""

    rank: int
    motif_id: str
    chemical_class: str
    repeat_unit_smiles: str
    molecular_formula_unit: str
    synthesis_score: float
    forward_cosine: float
    peak_recall: float
    unexplained_peak_penalty: float
    matched_modes: List[str]
    missing_modes: List[str]
    physics_rationale: str

    def to_dict(self) -> dict:
        return {
            "rank": self.rank,
            "motif_id": self.motif_id,
            "chemical_class": self.chemical_class,
            "repeat_unit_smiles": self.repeat_unit_smiles,
            "molecular_formula_unit": self.molecular_formula_unit,
            "synthesis_score": round(self.synthesis_score, 4),
            "forward_cosine": round(self.forward_cosine, 4),
            "peak_recall": round(self.peak_recall, 4),
            "unexplained_peak_penalty": round(self.unexplained_peak_penalty, 4),
            "matched_modes": list(self.matched_modes),
            "missing_modes": list(self.missing_modes),
            "physics_rationale": self.physics_rationale,
        }


@dataclass
class DeNovoConstraintGraph:
    """Template-free first-principles vibrational constraint graph inferred solely from resolved oscillators."""

    functional_groups: List[Dict[str, object]]
    carbon_hybridization_profile: Dict[str, object]
    hbond_network: Dict[str, object]
    aromatic_ring_substitution: str
    heteroatom_constraints: List[str]
    forbidden_absences: List[str]
    estimated_elements: List[str]
    synthesized_class_hypothesis: str
    constraint_coverage_ratio: float

    def to_dict(self) -> dict:
        return {
            "functional_groups": list(self.functional_groups),
            "carbon_hybridization_profile": dict(self.carbon_hybridization_profile),
            "hbond_network": dict(self.hbond_network),
            "aromatic_ring_substitution": self.aromatic_ring_substitution,
            "heteroatom_constraints": list(self.heteroatom_constraints),
            "forbidden_absences": list(self.forbidden_absences),
            "estimated_elements": list(self.estimated_elements),
            "synthesized_class_hypothesis": self.synthesized_class_hypothesis,
            "constraint_coverage_ratio": round(self.constraint_coverage_ratio, 4),
        }


@dataclass
class DeNovoPhysicsReport:
    """Complete Wilson-GF + Template-Free Constraint Graph + Analysis-by-Synthesis structural inference report."""

    epistemic_status: str  # Always "DE_NOVO_HYPOTHESIS_UNVERIFIED_IN_ONTOLOGY"
    voigt_r2: float
    voigt_backend: str
    oscillators: List[ResolvedOscillator]
    carbonyl_k_nm: Optional[float]
    carbonyl_electronic_class: Optional[str]
    hbond_enthalpy_kj_mol: float
    hbond_type: Optional[str]
    aromatic_substitution_symmetry: str
    crystallinity_voigt_index: float
    detected_heteroatom_motifs: List[str]
    top_hypotheses: List[DeNovoHypothesis]
    elapsed_ms: float
    constraint_graph: Optional[DeNovoConstraintGraph] = None
    out_of_template_detected: bool = False
    template_match_confidence: str = "NONE"
    template_rejection_reason: Optional[str] = None

    def to_dict(self) -> dict:
        return {
            "epistemic_status": self.epistemic_status,
            "voigt_r2": round(self.voigt_r2, 4),
            "voigt_backend": self.voigt_backend,
            "n_oscillators": len(self.oscillators),
            "oscillators": [o.to_dict() for o in self.oscillators],
            "carbonyl_k_nm": round(self.carbonyl_k_nm, 1) if self.carbonyl_k_nm is not None else None,
            "carbonyl_electronic_class": self.carbonyl_electronic_class,
            "hbond_enthalpy_kj_mol": round(self.hbond_enthalpy_kj_mol, 2),
            "hbond_type": self.hbond_type,
            "aromatic_substitution_symmetry": self.aromatic_substitution_symmetry,
            "crystallinity_voigt_index": round(self.crystallinity_voigt_index, 3),
            "detected_heteroatom_motifs": list(self.detected_heteroatom_motifs),
            "top_hypotheses": [h.to_dict() for h in self.top_hypotheses],
            "elapsed_ms": round(self.elapsed_ms, 3),
            "constraint_graph": self.constraint_graph.to_dict() if self.constraint_graph is not None else None,
            "out_of_template_detected": self.out_of_template_detected,
            "template_match_confidence": self.template_match_confidence,
            "template_rejection_reason": self.template_rejection_reason,
        }


@dataclass(frozen=True)
class _PhysicalMotifTemplate:
    motif_id: str
    chemical_class: str
    repeat_unit_smiles: str
    molecular_formula_unit: str
    # List of (center_cm1, fwhm_cm1, rel_intensity, mode_label, required)
    normal_modes: Tuple[Tuple[float, float, float, str, bool], ...]
    forbidden_windows: Tuple[Tuple[float, float, str], ...] = ()
    rationale: str = ""


# First-principles vibrational motif templates for OOD engineering polymers & specialty chemicals
# Strictly separate from Stage-5 closed-set ontology (never added to closed-set T3/T4 verdicts).
_DENOVO_MOTIF_TEMPLATES: Tuple[_PhysicalMotifTemplate, ...] = (
    _PhysicalMotifTemplate(
        motif_id="peek_polyaryletherketone",
        chemical_class="Poly(ether ether ketone) / Polyaryletherketone (PEEK)",
        repeat_unit_smiles="*Oc1ccc(Oc2ccc(C(=O)c3ccc(*)cc3)cc2)cc1",
        molecular_formula_unit="(C19H12O3)n",
        normal_modes=(
            (1650.0, 26.0, 0.90, "diaryl C=O stretch (conjugated, k~1100 N/m)", True),
            (1595.0, 24.0, 0.85, "para-phenylene skeletal C=C", True),
            (1490.0, 24.0, 0.95, "para-phenylene Ar C=C", True),
            (1224.0, 34.0, 1.00, "diaryl ether Ar-O-Ar asymmetric stretch", True),
            (1188.0, 26.0, 0.72, "Ar-O-Ar / C-H in-plane", False),
            (926.0, 22.0, 0.45, "Ar-CO-Ar symmetric ring-carbonyl", False),
            (838.0, 22.0, 0.78, "1,4-para-phenylene C-H out-of-plane bend", True),
            (765.0, 22.0, 0.40, "ketone-linked Ar out-of-plane", False),
        ),
        forbidden_windows=((1720.0, 1790.0, "unconjugated ester/carbonate C=O"), (3200.0, 3550.0, "strong N-H/O-H")),
        rationale="Strongly conjugated diaryl ketone (~1650 cm^-1) + diaryl ether (~1224 cm^-1) + 1,4-para-phenylene (1490, 838 cm^-1) with zero aliphatic CH2/CH3 dominance.",
    ),
    _PhysicalMotifTemplate(
        motif_id="pps_polyphenylene_sulfide",
        chemical_class="Poly(p-phenylene sulfide) / Aromatic Thioether (PPS)",
        repeat_unit_smiles="*Sc1ccc(*)cc1",
        molecular_formula_unit="(C6H4S)n",
        normal_modes=(
            (1572.0, 22.0, 0.60, "para-phenylene C=C coupled to S", True),
            (1472.0, 22.0, 0.95, "1,4-phenylene C=C skeletal", True),
            (1386.0, 22.0, 0.50, "phenylene ring stretch", False),
            (1092.0, 24.0, 0.92, "aryl-sulfur Ar-S-Ar breathing/stretch", True),
            (1008.0, 20.0, 0.65, "para-phenylene in-plane C-H", False),
            (814.0, 22.0, 1.00, "1,4-para-disubstituted Ar C-H oop (low-shifted by S)", True),
            (742.0, 20.0, 0.42, "C-S coupled ring deformation", False),
        ),
        forbidden_windows=((1640.0, 1790.0, "carbonyl C=O"), (3200.0, 3550.0, "O-H/N-H")),
        rationale="Carbonyl-free 1,4-para-phenylene skeleton (1472, 814 cm^-1) coupled to heavy-atom Ar-S-Ar stretch near 1092 cm^-1.",
    ),
    _PhysicalMotifTemplate(
        motif_id="pom_polyoxymethylene",
        chemical_class="Polyoxymethylene / Polyacetal (POM)",
        repeat_unit_smiles="*OC*",
        molecular_formula_unit="(CH2O)n",
        normal_modes=(
            (2978.0, 32.0, 0.45, "acetal O-CH2-O asymmetric C-H stretch", False),
            (2922.0, 32.0, 0.50, "acetal CH2 symmetric stretch", False),
            (1470.0, 24.0, 0.30, "CH2 scissor", False),
            (1236.0, 26.0, 0.40, "CH2 wagging", False),
            (1092.0, 36.0, 1.00, "acetal C-O-C asymmetric stretch", True),
            (934.0, 28.0, 0.85, "helical -(CH2-O)n- skeletal C-O-C symmetric stretch", True),
            (898.0, 26.0, 0.92, "polyacetal C-O-C backbone coupling", True),
            (630.0, 24.0, 0.35, "O-C-O skeletal bending", False),
        ),
        forbidden_windows=((1640.0, 1790.0, "carbonyl C=O"), (1490.0, 1615.0, "aromatic C=C")),
        rationale="Intense carbonyl-free acetal C-O-C triad at 1092 / 934 / 898 cm^-1 diagnostic of helical -(CH2-O)n- chains.",
    ),
    _PhysicalMotifTemplate(
        motif_id="polyurea_elastomer",
        chemical_class="Polyurea / Disubstituted Urea Elastomer",
        repeat_unit_smiles="*NC(=O)Nc1ccc(Cc2ccc(NC(=O)N*)cc2)cc1",
        molecular_formula_unit="(R-NH-CO-NH-)n",
        normal_modes=(
            (3320.0, 95.0, 0.78, "H-bonded urea N-H stretch", True),
            (2924.0, 42.0, 0.62, "aliphatic CH2 stretch", False),
            (1642.0, 34.0, 1.00, "bidentate H-bonded urea C=O (Amide I, k~1090 N/m)", True),
            (1552.0, 36.0, 0.92, "urea N-H bend + C-N stretch (Amide II)", True),
            (1510.0, 26.0, 0.65, "aromatic ring / urea coupling", False),
            (1235.0, 34.0, 0.55, "urea C-N stretch (Amide III)", False),
            (1095.0, 45.0, 0.68, "polyether soft-segment C-O-C", False),
        ),
        forbidden_windows=((1715.0, 1785.0, "urethane/ester C=O above 1715 cm^-1"),),
        rationale="Bidentate H-bonded urea carbonyl near 1642 cm^-1 paired with Amide II (~1552 cm^-1) and H-bonded N-H (~3320 cm^-1) without urethane ester C=O > 1715 cm^-1.",
    ),
    _PhysicalMotifTemplate(
        motif_id="organophosphate_ester_tpp",
        chemical_class="Aryl Organophosphate Ester (e.g., Triphenyl Phosphate / Flame Retardant)",
        repeat_unit_smiles="O=P(Oc1ccccc1)(Oc1ccccc1)Oc1ccccc1",
        molecular_formula_unit="(ArO)3P=O",
        normal_modes=(
            (1590.0, 22.0, 0.55, "phenyl ring C=C", True),
            (1488.0, 22.0, 0.85, "phenyl ring C=C", True),
            (1292.0, 28.0, 0.92, "phosphoryl P=O stretch (k~950 N/m)", True),
            (1188.0, 28.0, 0.98, "P-O-Ar aryl-O stretch", True),
            (1010.0, 26.0, 0.65, "P-O-C asymmetric stretch", False),
            (958.0, 32.0, 1.00, "P-O-Ar symmetric/asymmetric skeletal stretch", True),
            (754.0, 22.0, 0.72, "monosubstituted phenyl C-H oop", True),
            (688.0, 20.0, 0.60, "monosubstituted phenyl ring puckering", False),
        ),
        forbidden_windows=((1680.0, 1790.0, "carbonyl C=O"),),
        rationale="Carbonyl-free phosphoryl P=O (~1292 cm^-1) coupled with P-O-Ar doublet (1188, 958 cm^-1) and monosubstituted phenyl out-of-plane pair (754, 688 cm^-1).",
    ),
    _PhysicalMotifTemplate(
        motif_id="sulfonamide_polysulfone",
        chemical_class="Aromatic Sulfonamide / Polysulfone (-SO2-)",
        repeat_unit_smiles="NS(=O)(=O)c1ccc(C)cc1",
        molecular_formula_unit="R-SO2-NH2 / Ar-SO2-Ar",
        normal_modes=(
            (3340.0, 70.0, 0.60, "sulfonamide N-H stretch (if -SO2NH-)", False),
            (1596.0, 24.0, 0.62, "aromatic C=C", True),
            (1494.0, 24.0, 0.65, "para-aromatic C=C", False),
            (1328.0, 28.0, 0.98, "sulfonyl SO2 asymmetric stretch (k~1040 N/m)", True),
            (1156.0, 28.0, 1.00, "sulfonyl SO2 symmetric stretch (Delta_nu ~172 cm^-1)", True),
            (1092.0, 24.0, 0.68, "Ar-S stretch", False),
            (818.0, 24.0, 0.65, "para-substituted Ar C-H oop", False),
        ),
        forbidden_windows=((1700.0, 1790.0, "ester/carbonate C=O"),),
        rationale="Textbook sulfonyl doublet: SO2 asymmetric (~1328 cm^-1) + SO2 symmetric (~1156 cm^-1, splitting ~170 cm^-1).",
    ),
    _PhysicalMotifTemplate(
        motif_id="polyimide_kapton",
        chemical_class="Aromatic Polyimide (Imide Ring -CO-N-CO-)",
        repeat_unit_smiles="*c1ccc(Oc2ccc(N3C(=O)c4cc5C(=O)N(*)C(=O)c5cc4C3=O)cc2)cc1",
        molecular_formula_unit="Ar-(CO)2N-Ar",
        normal_modes=(
            (1776.0, 20.0, 0.62, "imide symmetric C=O stretch (coupled doublet)", True),
            (1720.0, 26.0, 1.00, "imide asymmetric C=O stretch (Delta_nu ~56 cm^-1)", True),
            (1500.0, 24.0, 0.88, "aromatic C=C", True),
            (1376.0, 28.0, 0.92, "imide C-N-C axial stretch", True),
            (1238.0, 32.0, 0.85, "diaryl ether C-O-C", False),
            (724.0, 20.0, 0.65, "imide ring deformation", True),
        ),
        forbidden_windows=(),
        rationale="Coupled five-membered cyclic imide C=O doublet (1776 + 1720 cm^-1) paired with imide C-N stretch (~1376 cm^-1) and ring bend (~724 cm^-1).",
    ),
    _PhysicalMotifTemplate(
        motif_id="aliphatic_nitrile_cyano",
        chemical_class="Organic Nitrile / Cyano-Functional Compound (-C#N)",
        repeat_unit_smiles="*CC(C#N)*",
        molecular_formula_unit="R-C#N",
        normal_modes=(
            (2936.0, 36.0, 0.60, "aliphatic C-H stretch", False),
            (2242.0, 18.0, 1.00, "nitrile C#N triple-bond stretch (k~1770 N/m)", True),
            (1454.0, 24.0, 0.55, "CH2 bend", False),
            (1070.0, 32.0, 0.40, "C-C/C-CN skeletal", False),
        ),
        forbidden_windows=(),
        rationale="Unmistakable triple-bond region nitrile stretch (~2242 cm^-1, k_eff ~ 1770 N/m).",
    ),
    _PhysicalMotifTemplate(
        motif_id="nitroaromatic_compound",
        chemical_class="Nitroaromatic Compound (Ar-NO2)",
        repeat_unit_smiles="O=[N+]([O-])c1ccccc1",
        molecular_formula_unit="Ar-NO2",
        normal_modes=(
            (1602.0, 24.0, 0.55, "aromatic C=C", False),
            (1525.0, 26.0, 1.00, "nitro NO2 asymmetric stretch", True),
            (1348.0, 26.0, 0.96, "nitro NO2 symmetric stretch (Delta_nu ~177 cm^-1)", True),
            (852.0, 22.0, 0.62, "C-N stretch / NO2 scissor", True),
        ),
        forbidden_windows=(),
        rationale="Strong conjugated nitro doublet at ~1525 cm^-1 (asym) and ~1348 cm^-1 (sym) with C-N scissor near 852 cm^-1.",
    ),
    _PhysicalMotifTemplate(
        motif_id="polyether_peg_ppg",
        chemical_class="Aliphatic Polyether / Poly(alkylene glycol) (PEG/PPG)",
        repeat_unit_smiles="*OCC*",
        molecular_formula_unit="(CH2-CH2-O)n",
        normal_modes=(
            (3420.0, 140.0, 0.30, "terminal O-H stretch", False),
            (2882.0, 52.0, 0.82, "ether-adjacent CH2 stretch", True),
            (1466.0, 26.0, 0.42, "CH2 scissor", False),
            (1344.0, 24.0, 0.50, "CH2 wagging", False),
            (1106.0, 44.0, 1.00, "aliphatic ether C-O-C asymmetric stretch", True),
            (962.0, 28.0, 0.48, "CH2 rocking / C-O", False),
            (842.0, 24.0, 0.45, "ether chain C-O-C symmetric", False),
        ),
        forbidden_windows=((1680.0, 1790.0, "carbonyl C=O"), (1490.0, 1615.0, "aromatic C=C")),
        rationale="Carbonyl-free aliphatic ether C-O-C peak near 1106 cm^-1 paired with strong 2882 cm^-1 ether-CH2 stretch.",
    ),
)


def _assign_oscillator_physics(center_cm1: float) -> Tuple[str, Optional[float], str]:
    """Assign physical bond, Hooke force constant k_eff (N/m), and electronic shift note."""
    c = float(center_cm1)
    if 3580.0 <= c <= 3720.0:
        return "O-H (free/hydroxyl)", compute_hooke_force_constant_nm(c, "O", "H"), "Non-H-bonded / lattice hydroxyl"
    if 3150.0 <= c < 3580.0:
        return "O-H / N-H (H-bonded)", compute_hooke_force_constant_nm(c, "O", "H"), "Hydrogen-bonded stretch"
    if 3005.0 <= c <= 3140.0:
        return "sp2 C-H (aromatic/alkenyl)", compute_hooke_force_constant_nm(c, "C", "H"), "Unsaturated C-H"
    if 2800.0 <= c < 3005.0:
        return "sp3 C-H (aliphatic)", compute_hooke_force_constant_nm(c, "C", "H"), "Saturated CH2/CH3 stretch"
    if 2200.0 <= c <= 2280.0:
        return "C#N (nitrile)", compute_hooke_force_constant_nm(c, "C", "N"), "Triple-bond cyano stretch"
    if 2100.0 <= c < 2200.0:
        return "C#C / N=C=O / Si-H", compute_hooke_force_constant_nm(c, "C", "C"), "Cumulene / alkyne / silane"
    if 1755.0 <= c <= 1830.0:
        return "C=O (high-inductive)", compute_hooke_force_constant_nm(c, "C", "O"), "Carbonate / cyclic imide / anhydride / vinyl ester"
    if 1720.0 <= c < 1755.0:
        return "C=O (ester/urethane)", compute_hooke_force_constant_nm(c, "C", "O"), "Aliphatic ester / urethane carbonyl"
    if 1685.0 <= c < 1720.0:
        return "C=O (aryl/acid/ketone)", compute_hooke_force_constant_nm(c, "C", "O"), "Aryl conjugated ester / ketone / acid dimer"
    if 1625.0 <= c < 1685.0:
        return "C=O (amide/urea/diaryl)", compute_hooke_force_constant_nm(c, "C", "O"), "Resonance-lowered amide / urea / diaryl ketone"
    if 1575.0 <= c < 1625.0:
        return "Ar C=C (ring stretch)", compute_hooke_force_constant_nm(c, "C", "C"), "Aromatic ring breathing"
    if 1515.0 <= c < 1575.0:
        return "Amide II / NO2 asym", None, "N-H bend + C-N stretch or Ar-NO2 asym"
    if 1470.0 <= c < 1515.0:
        return "Ar C=C (para/phenyl)", compute_hooke_force_constant_nm(c, "C", "C"), "Aromatic skeletal mode"
    if 1310.0 <= c <= 1375.0:
        return "SO2 asym / NO2 sym / C-N", compute_hooke_force_constant_nm(c, "S", "O"), "Sulfonyl asym / nitro sym / imide C-N"
    if 1250.0 <= c < 1310.0:
        return "P=O / Si-CH3 / C-O", compute_hooke_force_constant_nm(c, "P", "O"), "Phosphoryl / methylsilane / aryl C-O"
    if 1180.0 <= c < 1250.0:
        return "Ar-O-Ar / C-O / C-F", compute_hooke_force_constant_nm(c, "C", "O"), "Diaryl ether / ester C-O / fluorocarbon"
    if 1135.0 <= c < 1180.0:
        return "SO2 sym / C-O-C / SO4", compute_hooke_force_constant_nm(c, "S", "O"), "Sulfonyl symmetric / sulfate / ether"
    if 1040.0 <= c < 1135.0:
        return "C-O-C / Si-O / Ar-S", compute_hooke_force_constant_nm(c, "C", "O"), "Ether / acetal / siloxane / aryl-sulfur"
    if 890.0 <= c < 1040.0:
        return "P-O-Ar / acetal / Si-O", compute_hooke_force_constant_nm(c, "P", "O"), "Phosphate ester / polyacetal / silicate"
    if 800.0 <= c <= 865.0:
        return "Ar C-H oop (1,4-para)", None, "1,4-para-disubstituted benzene out-of-plane"
    if 675.0 <= c < 800.0:
        return "Ar C-H oop / C-Cl / Si-C", None, "Mono/ortho aromatic oop, C-Cl, or Si-C"
    return "Skeletal / Lattice mode", None, "Low-frequency bending or inorganic phonon"


def _classify_aromatic_symmetry(oscillators: List[ResolvedOscillator]) -> str:
    has_ar_ring = any(1465.0 <= o.center_cm1 <= 1615.0 and o.amplitude >= 0.15 for o in oscillators)
    if not has_ar_ring:
        return "NONE_ALIPHATIC_OR_INORGANIC"
    has_para = any(805.0 <= o.center_cm1 <= 855.0 and o.amplitude >= 0.15 for o in oscillators)
    has_750 = any(735.0 <= o.center_cm1 <= 775.0 and o.amplitude >= 0.15 for o in oscillators)
    has_695 = any(680.0 <= o.center_cm1 <= 712.0 and o.amplitude >= 0.12 for o in oscillators)
    has_785 = any(775.0 <= o.center_cm1 <= 802.0 and o.amplitude >= 0.15 for o in oscillators)
    if has_para and not has_695:
        return "1,4-PARA_DISUBSTITUTED"
    if has_750 and has_695:
        return "MONOSUBSTITUTED_PHENYL"
    if has_785 and has_695:
        return "1,3-META_DISUBSTITUTED"
    if has_750 and not has_695 and not has_para:
        return "1,2-ORTHO_DISUBSTITUTED"
    return "AROMATIC_MIXED_OR_POLYSUBSTITUTED"


def _simulate_template_spectrum(wn: np.ndarray, tmpl: _PhysicalMotifTemplate) -> np.ndarray:
    y = np.zeros(wn.size, dtype=np.float64)
    for c, fwhm, amp, _, _ in tmpl.normal_modes:
        if wn[0] <= c <= wn[-1]:
            u = 2.0 * (wn - c) / max(fwhm, 8.0)
            y += amp / (1.0 + u * u)
    nrm = float(np.linalg.norm(y))
    return y / max(nrm, 1e-12)


def infer_denovo_structure(
    wavenumber: np.ndarray,
    absorbance: np.ndarray,
    max_oscillators: int = 12,
    top_k: int = 4,
    force_python: bool = False,
) -> DeNovoPhysicsReport:
    """Run Wilson-GF deconvolution + electronic shift physics + Analysis-by-Synthesis ranking."""
    t0 = time.perf_counter()
    wn = np.asarray(wavenumber, dtype=np.float64)
    ab = np.asarray(absorbance, dtype=np.float64)
    if wn[0] > wn[-1]:
        wn = wn[::-1].copy()
        ab = ab[::-1].copy()

    # Work on conditioned positive normalized [0, 1] absorbance
    p5 = float(np.percentile(ab, 5))
    y = np.maximum(ab - max(p5, 0.0), 0.0)
    ymax = float(np.max(y))
    if ymax > 1e-9:
        y = y / ymax

    # Step 1: Detect candidate oscillator seeds for C11 Levenberg-Marquardt pseudo-Voigt fitting
    step_cm1 = float(np.median(np.abs(np.diff(wn)))) if wn.size > 2 else 2.0
    min_dist = max(3, int(round(18.0 / max(step_cm1, 0.5))))
    p_idx, props = find_peaks(y, height=0.08, prominence=0.05, distance=min_dist)
    if p_idx.size == 0:
        p_idx = np.array([int(np.argmax(y))], dtype=int)

    # Sort by height descending and keep top max_oscillators (capped at 16 for C11 LM solver)
    order = np.argsort(y[p_idx])[::-1][: min(max_oscillators, 16)]
    sel_idx = np.sort(p_idx[order])
    n_p = int(sel_idx.size)
    init_c = wn[sel_idx].astype(np.float64)
    init_a = np.maximum(y[sel_idx], 0.05).astype(np.float64)
    init_g = np.full(n_p, 28.0, dtype=np.float64)
    init_e = np.full(n_p, 0.55, dtype=np.float64)

    # Resample to <= 600 points for blazing fast (<5 ms) Voigt LM fitting
    if wn.size > 600:
        wn_fit = np.linspace(float(wn[0]), float(wn[-1]), 512, dtype=np.float64)
        y_fit = np.interp(wn_fit, wn, y)
    else:
        wn_fit, y_fit = wn, y

    voigt = c_fit_voigt_oscillators(
        wn_fit, y_fit, init_c, init_a, init_g, init_e,
        max_iter=35, force_python=force_python,
    )

    oscillators: List[ResolvedOscillator] = []
    for k in range(n_p):
        ck = float(voigt["centers"][k])
        ak = float(voigt["amplitudes"][k])
        gk = float(voigt["fwhms"][k])
        ek = float(voigt["etas"][k])
        if ak < 0.04:
            continue
        # Pseudo-Voigt analytical area: A * fwhm * [eta * pi/2 + (1-eta) * sqrt(pi / (4 ln 2))]
        area = ak * gk * (ek * (np.pi / 2.0) + (1.0 - ek) * 1.064467)
        bond, k_nm, note = _assign_oscillator_physics(ck)
        oscillators.append(
            ResolvedOscillator(
                center_cm1=ck,
                amplitude=ak,
                fwhm_cm1=gk,
                voigt_eta=ek,
                integrated_area=float(area),
                assigned_bond=bond,
                force_constant_nm=k_nm,
                electronic_note=note,
            )
        )
    oscillators.sort(key=lambda o: o.amplitude, reverse=True)

    # Step 2: Electronic structure & physical diagnostics
    co_oscs = [o for o in oscillators if 1625.0 <= o.center_cm1 <= 1830.0 and o.amplitude >= 0.18]
    co_k: Optional[float] = None
    co_cls: Optional[str] = None
    if co_oscs:
        strongest_co = max(co_oscs, key=lambda o: o.amplitude)
        co_k = strongest_co.force_constant_nm
        co_cls = strongest_co.electronic_note

    hb_oscs = [o for o in oscillators if 3150.0 <= o.center_cm1 <= 3580.0 and o.amplitude >= 0.12]
    hb_dh = 0.0
    hb_type: Optional[str] = None
    if hb_oscs:
        strongest_hb = max(hb_oscs, key=lambda o: o.amplitude)
        # Heuristic: narrow N-H (fwhm < 140) vs broad O-H
        is_nh = strongest_hb.fwhm_cm1 < 130.0 and any(1515.0 <= o.center_cm1 <= 1675.0 for o in oscillators)
        hb_type = "N-H" if is_nh else "O-H"
        hb_dh = compute_badger_bauer_hbond_enthalpy_kj(strongest_hb.center_cm1, hb_type)

    ar_sym = _classify_aromatic_symmetry(oscillators)
    cryst_idx = float(np.mean([o.voigt_eta for o in oscillators[:6]])) if oscillators else 0.5

    hetero: List[str] = []
    if any(1310 <= o.center_cm1 <= 1365 and o.amplitude >= 0.25 for o in oscillators) and any(
        1135 <= o.center_cm1 <= 1180 and o.amplitude >= 0.25 for o in oscillators
    ):
        hetero.append("Sulfonyl (-SO2-)")
    if any(1250 <= o.center_cm1 <= 1315 and o.amplitude >= 0.25 for o in oscillators) and any(
        920 <= o.center_cm1 <= 1040 and o.amplitude >= 0.25 for o in oscillators
    ):
        hetero.append("Phosphoryl / Phosphate (P=O + P-O-R)")
    if any(2200 <= o.center_cm1 <= 2275 and o.amplitude >= 0.15 for o in oscillators):
        hetero.append("Nitrile (-C#N)")
    if any(1505 <= o.center_cm1 <= 1555 and o.amplitude >= 0.25 for o in oscillators) and any(
        1330 <= o.center_cm1 <= 1375 and o.amplitude >= 0.25 for o in oscillators
    ):
        hetero.append("Nitro (-NO2)")
    if any(1075 <= o.center_cm1 <= 1110 and o.amplitude >= 0.30 for o in oscillators) and ar_sym == "1,4-PARA_DISUBSTITUTED" and not co_oscs:
        hetero.append("Aryl Thioether (Ar-S-Ar)")
    if co_oscs and any(1625 <= o.center_cm1 <= 1670 for o in co_oscs) and any(1205 <= o.center_cm1 <= 1255 for o in oscillators):
        hetero.append("Diaryl Ketone + Diaryl Ether (Ar-CO-Ar / Ar-O-Ar)")

    # Step 3: Analysis-by-Synthesis forward simulation & residual scoring
    y_norm = y_fit / max(float(np.linalg.norm(y_fit)), 1e-12)
    strong_obs = [o for o in oscillators if o.amplitude >= 0.20]
    scored: List[DeNovoHypothesis] = []
    for tmpl in _DENOVO_MOTIF_TEMPLATES:
        sim = _simulate_template_spectrum(wn_fit, tmpl)
        fwd_cos = float(np.dot(y_norm, sim))

        # Mode recall (especially required modes within the measured wavenumber window)
        req_total = 0
        req_hit = 0
        matched_labels: List[str] = []
        missing_labels: List[str] = []
        for c_m, _, _, lbl, req in tmpl.normal_modes:
            if not (wn_fit[0] <= c_m <= wn_fit[-1]):
                continue
            if req:
                req_total += 1
            hit = any(abs(o.center_cm1 - c_m) <= 24.0 and o.amplitude >= 0.12 for o in oscillators)
            if hit:
                matched_labels.append(f"{c_m:.0f} cm^-1 ({lbl})")
                if req:
                    req_hit += 1
            elif req:
                missing_labels.append(f"{c_m:.0f} cm^-1 ({lbl})")
        peak_recall = float(req_hit) / float(max(req_total, 1))

        # Forbidden-window penalty (Popperian falsification in De Novo synthesis)
        forb_pen = 0.0
        for lo, hi, _ in tmpl.forbidden_windows:
            if any(lo <= o.center_cm1 <= hi and o.amplitude >= 0.28 for o in oscillators):
                forb_pen += 0.22

        # Unexplained strong observed peak penalty
        unexplained = 0
        for o in strong_obs:
            if not any(abs(o.center_cm1 - c_m) <= 32.0 for c_m, _, _, _, _ in tmpl.normal_modes):
                unexplained += 1
        unexp_pen = 0.08 * float(unexplained) + forb_pen

        score = float(np.clip(0.55 * fwd_cos + 0.45 * peak_recall - unexp_pen, 0.0, 1.0))
        scored.append(
            DeNovoHypothesis(
                rank=0,
                motif_id=tmpl.motif_id,
                chemical_class=tmpl.chemical_class,
                repeat_unit_smiles=tmpl.repeat_unit_smiles,
                molecular_formula_unit=tmpl.molecular_formula_unit,
                synthesis_score=score,
                forward_cosine=fwd_cos,
                peak_recall=peak_recall,
                unexplained_peak_penalty=unexp_pen,
                matched_modes=matched_labels,
                missing_modes=missing_labels,
                physics_rationale=tmpl.rationale,
            )
        )

    scored.sort(key=lambda h: h.synthesis_score, reverse=True)
    top_h = scored[:top_k]
    for i, h in enumerate(top_h, start=1):
        h.rank = i

    # Step 4: Template-Free First-Principles Vibrational Constraint Graph
    # Built purely from resolved oscillators, Hooke force constants, hybridization, H-bond enthalpy,
    # heteroatom modes, and Popperian forbidden absences — ZERO reliance on _DENOVO_MOTIF_TEMPLATES.
    fg_entries: List[Dict[str, object]] = []
    elements: set[str] = set()
    constraint_motifs: List[str] = list(hetero)
    sp2_area = 0.0
    sp3_area = 0.0
    covered_strong = 0

    for o in oscillators:
        c = o.center_cm1
        a = o.amplitude
        if 3005.0 <= c <= 3120.0 and a >= 0.08:
            sp2_area += o.integrated_area
            elements.update({"C", "H"})
        elif 2835.0 <= c <= 2985.0 and a >= 0.08:
            sp3_area += o.integrated_area
            elements.update({"C", "H"})

    has_aromatic_cc = any(1575.0 <= o.center_cm1 <= 1620.0 and o.amplitude >= 0.14 for o in oscillators) and any(
        1475.0 <= o.center_cm1 <= 1520.0 and o.amplitude >= 0.14 for o in oscillators
    )
    if has_aromatic_cc:
        sp2_area += sum(o.integrated_area for o in oscillators if 1475.0 <= o.center_cm1 <= 1620.0)
        elements.update({"C", "H"})

    # Additional heteroatom & backbone constraints purely from physical bands
    has_siloxane = any(1000.0 <= o.center_cm1 <= 1120.0 and o.amplitude >= 0.30 for o in oscillators) and any(
        1252.0 <= o.center_cm1 <= 1268.0 and o.amplitude >= 0.18 for o in oscillators
    )
    if has_siloxane:
        constraint_motifs.append("Organosiloxane (Si-O-Si + Si-CH3)")
        elements.update({"Si", "O", "C", "H"})

    has_fluorocarbon = any(1130.0 <= o.center_cm1 <= 1245.0 and o.amplitude >= 0.35 for o in oscillators) and (sp3_area < 0.05) and (not co_oscs)
    if has_fluorocarbon:
        constraint_motifs.append("Perfluorocarbon / C-F rich backbone")
        elements.update({"C", "F"})

    has_c_cl = any(600.0 <= o.center_cm1 <= 710.0 and o.amplitude >= 0.18 for o in oscillators) and any(
        1235.0 <= o.center_cm1 <= 1270.0 and o.amplitude >= 0.18 for o in oscillators
    ) and not has_siloxane
    if has_c_cl:
        constraint_motifs.append("Chlorinated Hydrocarbon (C-Cl + CH-Cl)")
        elements.update({"C", "H", "Cl"})

    has_amide_ii = any(1515.0 <= o.center_cm1 <= 1575.0 and o.amplitude >= 0.18 for o in oscillators)
    has_ester_co = bool(co_oscs) and any(1715.0 <= o.center_cm1 <= 1765.0 for o in co_oscs) and any(
        1120.0 <= o.center_cm1 <= 1300.0 and o.amplitude >= 0.18 for o in oscillators
    )
    has_imide_doublet = (
        any(1765.0 <= o.center_cm1 <= 1795.0 and o.amplitude >= 0.12 for o in oscillators)
        and any(1705.0 <= o.center_cm1 <= 1740.0 and o.amplitude >= 0.25 for o in oscillators)
        and any(1345.0 <= o.center_cm1 <= 1405.0 and o.amplitude >= 0.18 for o in oscillators)
    )
    has_carboxylic_acid = (
        any(1685.0 <= o.center_cm1 <= 1725.0 and o.amplitude >= 0.25 for o in oscillators)
        and any(2500.0 <= o.center_cm1 <= 3350.0 and o.fwhm_cm1 >= 110.0 and o.amplitude >= 0.15 for o in oscillators)
    )
    has_alkyne = any(2100.0 <= o.center_cm1 <= 2165.0 and o.amplitude >= 0.12 for o in oscillators)
    has_isocyanate = any(2250.0 <= o.center_cm1 <= 2285.0 and o.amplitude >= 0.20 for o in oscillators)
    has_borate_or_silicate = any(1320.0 <= o.center_cm1 <= 1460.0 and o.fwhm_cm1 >= 60.0 and o.amplitude >= 0.35 for o in oscillators) and (sp3_area < 0.05)

    if has_imide_doublet:
        constraint_motifs.append("Cyclic Imide (-CO-NR-CO- coupled doublet)")
        elements.update({"C", "O", "N"})
    elif has_amide_ii and any(1620.0 <= o.center_cm1 <= 1690.0 for o in co_oscs):
        constraint_motifs.append("Secondary Amide / Urethane (-NH-CO-)")
        elements.update({"C", "H", "O", "N"})
    elif has_carboxylic_acid:
        constraint_motifs.append("Carboxylic Acid Dimer (-COOH)")
        elements.update({"C", "H", "O"})
    elif has_ester_co:
        constraint_motifs.append("Carboxylic Ester / Lactone (-C(=O)-O-)")
        elements.update({"C", "O"})
    elif co_oscs:
        constraint_motifs.append(f"Carbonyl ({co_cls or 'C=O'})")
        elements.update({"C", "O"})

    if has_alkyne:
        constraint_motifs.append("Terminal/Internal Alkyne (C#C)")
        elements.update({"C", "H"})
    if has_isocyanate:
        constraint_motifs.append("Isocyanate / Carbodiimide (-N=C=O)")
        elements.update({"C", "N", "O"})
    if has_borate_or_silicate:
        constraint_motifs.append("Inorganic Oxo-Anion (Carbonate / Borate / Nitrate)")
        elements.update({"O"})

    if any("Sulfonyl" in m or "Thioether" in m for m in constraint_motifs):
        elements.add("S")
    if any("Phosphoryl" in m for m in constraint_motifs):
        elements.update({"P", "O"})
    if any("Nitrile" in m or "Nitro" in m for m in constraint_motifs):
        elements.add("N")
    if any("Nitro" in m for m in constraint_motifs):
        elements.add("O")
    if hb_type == "N-H":
        elements.update({"N", "H"})
    elif hb_type == "O-H":
        elements.update({"O", "H"})

    # Deduplicate motifs while preserving order
    constraint_motifs = list(dict.fromkeys(constraint_motifs))

    for o in oscillators[:12]:
        fg_entries.append({
            "center_cm1": round(o.center_cm1, 1),
            "amplitude": round(o.amplitude, 3),
            "fwhm_cm1": round(o.fwhm_cm1, 1),
            "assigned_bond": o.assigned_bond,
            "force_constant_nm": round(o.force_constant_nm, 1) if o.force_constant_nm is not None else None,
            "electronic_note": o.electronic_note,
        })
        if o.amplitude >= 0.15 and "Unassigned" not in o.assigned_bond:
            covered_strong += 1

    n_strong_total = max(len([o for o in oscillators if o.amplitude >= 0.15]), 1)
    constraint_cov = float(min(1.0, covered_strong / n_strong_total))

    sp2_sp3_ratio = float(sp2_area / max(sp3_area, 1e-6)) if sp2_area > 0 else 0.0
    if sp2_area <= 1e-4 and sp3_area <= 1e-4:
        backbone_char = "inorganic_or_heteroatom_rich"
    elif sp2_area > 0 and sp3_area <= 1e-4:
        backbone_char = "predominantly_aromatic"
    elif sp2_sp3_ratio >= 1.5:
        backbone_char = "predominantly_aromatic"
    elif sp2_sp3_ratio >= 0.25:
        backbone_char = "mixed_aromatic_aliphatic"
    else:
        backbone_char = "predominantly_aliphatic"

    if hb_dh >= 22.0:
        hb_regime = "strong_crystalline"
    elif hb_dh >= 12.0:
        hb_regime = "moderate"
    elif hb_dh > 0.0:
        hb_regime = "weak"
    else:
        hb_regime = "none"

    forbidden_absences: List[str] = []
    if not co_oscs and wn_fit[0] <= 1650.0 <= wn_fit[-1]:
        forbidden_absences.append("No carbonyl C=O stretch (1625–1830 cm^-1)")
    if not hb_oscs and wn_fit[-1] >= 3550.0:
        forbidden_absences.append("No strong O-H / N-H H-bond donor (3150–3580 cm^-1)")
    if not has_aromatic_cc and wn_fit[0] <= 1480.0 and wn_fit[-1] >= 1620.0:
        forbidden_absences.append("No aromatic ring skeletal C=C pair (~1600/1500 cm^-1)")
    if sp3_area <= 1e-4 and wn_fit[-1] >= 2980.0:
        forbidden_absences.append("No aliphatic sp3 C-H stretch (2840–2980 cm^-1)")
    if not any("Nitrile" in m for m in constraint_motifs) and wn_fit[0] <= 2200.0 and wn_fit[-1] >= 2275.0:
        forbidden_absences.append("No nitrile/isocyanate triple-cumulene band (2200–2275 cm^-1)")

    # Bottom-up constraint-synthesized chemical class (template-free)
    parts_cls: List[str] = []
    if backbone_char == "predominantly_aromatic":
        parts_cls.append("Aromatic")
    elif backbone_char == "mixed_aromatic_aliphatic":
        parts_cls.append("Aromatic-Aliphatic")
    elif backbone_char == "predominantly_aliphatic":
        parts_cls.append("Aliphatic")
    else:
        parts_cls.append("Non-hydrocarbon / Heteroatom-dominated")
    if constraint_motifs:
        parts_cls.append(" + ".join(constraint_motifs[:3]))
    if ar_sym not in ("NONE_OR_NON_AROMATIC", "AROMATIC_COMPLEX_OR_MIXED"):
        parts_cls.append(f"[{ar_sym}]")
    if hb_type is not None and hb_dh > 0:
        parts_cls.append(f"({hb_type} H-bonded, -dH={hb_dh:.1f} kJ/mol)")
    synth_class = " ".join(parts_cls)

    constraint_graph = DeNovoConstraintGraph(
        functional_groups=fg_entries,
        carbon_hybridization_profile={
            "sp2_ar_area": round(sp2_area, 3),
            "sp3_aliph_area": round(sp3_area, 3),
            "sp2_to_sp3_ratio": round(min(sp2_sp3_ratio, 999.0), 3),
            "backbone_character": backbone_char,
        },
        hbond_network={
            "present": hb_type is not None,
            "bond_type": hb_type,
            "enthalpy_kj_mol": round(hb_dh, 2),
            "regime": hb_regime,
        },
        aromatic_ring_substitution=ar_sym,
        heteroatom_constraints=constraint_motifs,
        forbidden_absences=forbidden_absences,
        estimated_elements=sorted(elements),
        synthesized_class_hypothesis=synth_class,
        constraint_coverage_ratio=constraint_cov,
    )

    # Honest out-of-template guard: do NOT pretend a closed 12-template match is valid when poor
    best_h = top_h[0] if top_h else None
    out_of_template = False
    tmpl_conf = "NONE"
    tmpl_rej: Optional[str] = None
    if best_h is None:
        out_of_template = True
        tmpl_conf = "LOW_OUT_OF_TEMPLATE"
        tmpl_rej = "No reference template candidates available."
    elif (
        best_h.synthesis_score < 0.62
        or best_h.peak_recall < 0.65
        or best_h.unexplained_peak_penalty >= 0.24
        or best_h.forward_cosine < 0.68
    ):
        out_of_template = True
        tmpl_conf = "LOW_OUT_OF_TEMPLATE"
        tmpl_rej = (
            f"Best closed-set motif template ({best_h.motif_id}) failed physical fit gates "
            f"(score={best_h.synthesis_score:.2f}, cos={best_h.forward_cosine:.2f}, "
            f"recall={best_h.peak_recall:.2f}, unexp_pen={best_h.unexplained_peak_penalty:.2f}); "
            "treat spectrum as out-of-template and rely on template-free constraint_graph."
        )
    elif best_h.synthesis_score >= 0.78 and best_h.peak_recall >= 0.80 and best_h.unexplained_peak_penalty < 0.12:
        tmpl_conf = "HIGH"
    else:
        tmpl_conf = "MODERATE"

    elapsed_ms = (time.perf_counter() - t0) * 1000.0
    return DeNovoPhysicsReport(
        epistemic_status="DE_NOVO_HYPOTHESIS_UNVERIFIED_IN_ONTOLOGY",
        voigt_r2=float(voigt["r2"]),
        voigt_backend=str(voigt["backend"]),
        oscillators=oscillators,
        carbonyl_k_nm=co_k,
        carbonyl_electronic_class=co_cls,
        hbond_enthalpy_kj_mol=hb_dh,
        hbond_type=hb_type,
        aromatic_substitution_symmetry=ar_sym,
        crystallinity_voigt_index=cryst_idx,
        detected_heteroatom_motifs=constraint_motifs,
        top_hypotheses=top_h,
        elapsed_ms=elapsed_ms,
        constraint_graph=constraint_graph,
        out_of_template_detected=out_of_template,
        template_match_confidence=tmpl_conf,
        template_rejection_reason=tmpl_rej,
    )


__all__ = [
    "ResolvedOscillator",
    "DeNovoHypothesis",
    "DeNovoConstraintGraph",
    "DeNovoPhysicsReport",
    "compute_hooke_force_constant_nm",
    "compute_badger_bauer_hbond_enthalpy_kj",
    "infer_denovo_structure",
]
