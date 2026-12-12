"""Spectra-Axiom: Library-free, law-driven FTIR spectral analysis for Bruker OPUS (.0)."""

from spectra_axiom.opus_io import Spectrum, condition_spectrum, load_opus_file
from spectra_axiom.rules_l1 import Level1Finding, Level1Report, evaluate_level1_rules

__all__ = [
    "Spectrum",
    "condition_spectrum",
    "load_opus_file",
    "Level1Finding",
    "Level1Report",
    "evaluate_level1_rules",
]
__version__ = "0.1.0"
