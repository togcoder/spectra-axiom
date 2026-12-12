"""Spectra-Axiom: Library-free, law-driven FTIR spectral analysis & adversarial failure-analysis lab for Bruker OPUS (.0)."""

from spectra_axiom.axioms import AxiomDiagnostics, evaluate_spectroscopic_axioms
from spectra_axiom.forensics import (
    BasisPurityAudit,
    MaterialMicrostructure,
    MeasurementForensics,
    audit_basis_candidate,
    evaluate_measurement_forensics,
    evaluate_microstructure,
)
from spectra_axiom.lab_tools import (
    ComparisonReport,
    FolderMatchHit,
    SubtractionReport,
    compare_spectra,
    search_local_folder,
    subtract_reference_spectrum,
)
from spectra_axiom.nomenclature import resolve_disposition_vi, resolve_plain_label
from spectra_axiom.opus_io import (
    OPTICAL_MODALITIES,
    Spectrum,
    condition_spectrum,
    convert_atr_to_transmission_equiv,
    load_opus_file,
)
from spectra_axiom.rules_l1 import Level1Finding, Level1Report, evaluate_level1_rules
from spectra_axiom.unmix import (
    ArchetypeAtom,
    ConformalCalibrator,
    HierarchicalDecision,
    ResidualTriage,
    UnmixedComponent,
    analyze_spectrum_full,
    build_basis_from_opus_files,
    build_default_physics_basis,
    load_basis_json,
    save_basis_json,
)

__all__ = [
    "OPTICAL_MODALITIES",
    "Spectrum",
    "condition_spectrum",
    "convert_atr_to_transmission_equiv",
    "load_opus_file",
    "Level1Finding",
    "Level1Report",
    "evaluate_level1_rules",
    "AxiomDiagnostics",
    "evaluate_spectroscopic_axioms",
    "MeasurementForensics",
    "MaterialMicrostructure",
    "BasisPurityAudit",
    "evaluate_measurement_forensics",
    "evaluate_microstructure",
    "audit_basis_candidate",
    "SubtractionReport",
    "ComparisonReport",
    "FolderMatchHit",
    "subtract_reference_spectrum",
    "compare_spectra",
    "search_local_folder",
    "resolve_plain_label",
    "resolve_disposition_vi",
    "ArchetypeAtom",
    "ConformalCalibrator",
    "HierarchicalDecision",
    "ResidualTriage",
    "UnmixedComponent",
    "analyze_spectrum_full",
    "build_basis_from_opus_files",
    "build_default_physics_basis",
    "load_basis_json",
    "save_basis_json",
]
__version__ = "0.5.0"
