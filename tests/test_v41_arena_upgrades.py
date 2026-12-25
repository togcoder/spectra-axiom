"""Unit tests for Spectra-Axiom v4.1 First-Principles Arena Upgrades (T21-T25)."""

from __future__ import annotations

import numpy as np
import pytest

from spectra_axiom.denovo_physics import infer_denovo_structure
from spectra_axiom.diagnostic_codes import verify_4lang_completeness
from spectra_axiom.forensics import evaluate_measurement_forensics
from spectra_axiom.frontier_physics import (
    recover_kramers_kronig_dispersion,
    relieve_beer_lambert_saturation,
)
from spectra_axiom.opus_io import condition_spectrum
from spectra_axiom.spectroscopic_ontology import build_spectroscopic_ontology
from spectra_axiom.unmix import analyze_spectrum_full


def _gauss(wn: np.ndarray, mu: float, amp: float, fwhm: float) -> np.ndarray:
    sig = fwhm / (2.0 * np.sqrt(2.0 * np.log(2.0)))
    return amp * np.exp(-0.5 * ((wn - mu) / sig) ** 2)


def test_t21_midir_window_isolation_strips_nir_and_preserves_midir():
    wn_broad = np.linspace(50.0, 7500.0, 3726)
    y_broad = (
        _gauss(wn_broad, 1080.0, 1.0, 60.0)
        + _gauss(wn_broad, 798.0, 0.35, 22.0)
        + _gauss(wn_broad, 779.0, 0.30, 20.0)
        + _gauss(wn_broad, 6200.0, 4.5, 250.0)  # huge NIR artifact outside Mid-IR
    )
    sp = condition_spectrum(wn_broad, y_broad, modality="diamond_atr")
    assert sp.metadata.get("midir_window_isolated") is True
    assert sp.min_wn >= 395.0
    assert sp.max_wn <= 4005.0
    assert float(np.max(sp.corrected[sp.valid_mask])) <= 1.25

    # Native Mid-IR scan must remain untouched
    wn_mid = np.linspace(400.0, 4000.0, 1801)
    y_mid = _gauss(wn_mid, 1720.0, 0.8, 30.0)
    sp_mid = condition_spectrum(wn_mid, y_mid, modality="diamond_atr")
    assert sp_mid.metadata.get("midir_window_isolated") is False


def test_t22_anhydrite_and_silicate_mineral_specificity():
    ont = build_spectroscopic_ontology()
    ids = {a.species_id for a in ont}
    assert len(ont) == 69
    assert "calcium_sulfate_anhydrite" in ids

    # Pure synthetic Anhydrite (CaSO4): v3 ~1130, sharp v4 triplet 674/612/594, zero hydrate O-H
    wn = np.linspace(400.0, 4000.0, 1801)
    y = (
        _gauss(wn, 1130.0, 1.0, 58.0)
        + _gauss(wn, 674.0, 0.42, 22.0)
        + _gauss(wn, 612.0, 0.38, 22.0)
        + _gauss(wn, 594.0, 0.36, 20.0)
        + _gauss(wn, 1013.0, 0.08, 18.0)
    )
    sp = condition_spectrum(wn, y, modality="diamond_atr")
    _, dec = analyze_spectrum_full(sp, precision_profile="strict_99")
    top1 = dec.expert_protocol.top_candidates[0]["species_id"]
    assert top1 == "calcium_sulfate_anhydrite"


def test_t23_modality_agnostic_kk_and_beer_lambert_sat_relief():
    # Synthetic dispersive reflectance spectrum (Hilbert phase-rotated Lorentzian on elevated quiet floor)
    wn = np.linspace(600.0, 4000.0, 1701)
    pure = _gauss(wn, 1720.0, 0.9, 32.0) + _gauss(wn, 1245.0, 0.85, 36.0) + _gauss(wn, 1100.0, 0.65, 36.0)
    from scipy.signal import hilbert
    h_pure = np.imag(hilbert(pure))
    rad = np.deg2rad(55.0)
    disp = 0.65 + np.cos(rad) * pure - np.sin(rad) * h_pure  # elevated floor + dispersive dips
    sp_refl = condition_spectrum(wn, disp, modality="drifts")
    fx = evaluate_measurement_forensics(sp_refl)
    assert fx.dispersive_distortion is True
    rec, rep = recover_kramers_kronig_dispersion(sp_refl)
    assert rep.applied is True
    assert rep.negative_dip_reduction_pct >= 50.0

    # Beer-Lambert ceiling saturation relief: triggers on saturated transmission, untouched on ATR
    y_sat = np.clip(6.0 * _gauss(wn, 2920.0, 1.0, 80.0) + 6.0 * _gauss(wn, 1465.0, 0.9, 60.0) + 0.45 * _gauss(wn, 720.0, 1.0, 24.0), 0.0, 4.5)
    sp_trans = condition_spectrum(wn, y_sat, modality="transmission", auto_relief_thick_transmission=False)
    sp_rel, flag_t = relieve_beer_lambert_saturation(sp_trans)
    assert flag_t is True
    assert sp_rel.metadata.get("beer_lambert_sat_relieved") is True
    sp_atr = condition_spectrum(wn, y_sat, modality="diamond_atr")
    _, flag_a = relieve_beer_lambert_saturation(sp_atr)
    assert flag_a is False


def test_t24_cutoff_pvc_vs_pet_vibrational_separation():
    # Plasticized DOTP-PVC under 650 cm^-1 detector cutoff (616 cm^-1 C-Cl masked!)
    wn = np.linspace(650.0, 4000.0, 1676)
    y_pvc = (
        _gauss(wn, 1726.0, 0.72, 28.0)   # DOTP ester C=O
        + _gauss(wn, 1426.0, 0.55, 22.0)  # PVC alpha-Cl CH2
        + _gauss(wn, 1264.0, 0.95, 34.0)  # CH-Cl / DOTP C-O
        + _gauss(wn, 1018.0, 0.22, 18.0)  # DOTP ring
        + _gauss(wn, 964.0, 0.28, 22.0)   # PVC trans rock
        + _gauss(wn, 728.0, 0.30, 20.0)   # DOTP oop
        + _gauss(wn, 690.0, 0.32, 24.0)   # PVC upper C-Cl
        + _gauss(wn, 2926.0, 0.48, 40.0)
    )
    sp = condition_spectrum(wn, y_pvc, modality="micro_mct")
    _, dec = analyze_spectrum_full(sp, precision_profile="strict_99")
    ep = dec.expert_protocol
    assert ep.species_id != "polyester_aromatic"
    assert ep.family_id != "polyester"
    assert ep.top_candidates[0]["species_id"] == "pvc_plasticized"


def test_t25_denovo_stratified_xh_and_acid_dimer_with_zero_neg_fp():
    wn = np.linspace(450.0, 4000.0, 1776)
    # 1. Crystalline amide/phenol with many strong fingerprint bands + moderate 3325 cm^-1 X-H
    y_ace = sum(
        _gauss(wn, c, a, 24.0)
        for c, a in [
            (1652, 0.92), (1609, 0.75), (1564, 0.88), (1506, 0.82),
            (1438, 0.65), (1370, 0.60), (1326, 0.58), (1258, 0.85),
            (1226, 0.95), (1172, 0.55), (1108, 0.45), (968, 0.50),
            (836, 0.80), (808, 0.62), (684, 0.72), (3325, 0.28),
        ]
    )
    rep_ace = infer_denovo_structure(wn, y_ace, max_oscillators=12)
    assert rep_ace.hbond_type is not None
    assert rep_ace.hbond_enthalpy_kj_mol > 10.0
    assert rep_ace.carbonyl_k_nm is not None

    # 2. Carboxylic acid dimer (strong 1708 C=O + broad 2500-3100 O-H continuum, no sharp >3150 peak)
    y_acid = (
        _gauss(wn, 1708.0, 1.0, 32.0)
        + _gauss(wn, 1420.0, 0.55, 28.0)
        + _gauss(wn, 1232.0, 0.80, 35.0)
        + _gauss(wn, 2950.0, 0.35, 380.0)
        + _gauss(wn, 2660.0, 0.18, 280.0)
    )
    rep_acid = infer_denovo_structure(wn, y_acid, max_oscillators=12)
    assert rep_acid.hbond_type == "O-H (carboxylic dimer)"
    assert 15.0 <= rep_acid.hbond_enthalpy_kj_mol <= 45.0

    # 3. Pure polyethylene (strict non-H-bonded negative control -> zero false H-bond)
    y_pe = _gauss(wn, 2916.0, 1.0, 26.0) + _gauss(wn, 2848.0, 0.72, 22.0) + _gauss(wn, 1464.0, 0.48, 20.0) + _gauss(wn, 720.0, 0.35, 18.0)
    rep_pe = infer_denovo_structure(wn, y_pe, max_oscillators=12)
    assert rep_pe.hbond_type is None
    assert rep_pe.hbond_enthalpy_kj_mol == 0.0


def test_v41_4lang_i18n_completeness():
    assert verify_4lang_completeness() == {}
