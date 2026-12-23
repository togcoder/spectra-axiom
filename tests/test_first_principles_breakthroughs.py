"""Unit tests for v1.2.1 First-Principles A/B Tournament Champions (T1, T2, T3, T4A, T4B).

Verifies all 4 integrated champions end-to-end without network or GPU:
  - Tournament 1 (golden_lot.py): OptC_ExactShift_EMSC_SignedGLRT — exact sub-pixel
    wavenumber registration, shift-dipole immunity, 1-2% trace detection, and automatic
    Training-Lot Purity Audit.
  - Tournament 2 (denovo_physics.py): OptB_Beam_Coupled_FactorGraph — FWHM-aware
    fragment vocabulary, continuous NNLS beam search, zero heteroatom hallucination
    on C-H/C-O hydrocarbons, exact OOD fragment recovery (melamine, alkoxysilane,
    silicate glass, carboxylic acid dimer), and strict DE_NOVO_HYPOTHESIS_ONLY quarantine.
  - Tournament 3 (spectroscopic_ontology.py + epistemic_engine.py): OptD_HardenedJointTopK
    — preserved 50-archetype / 31-family ontology, Kaolin vs Soda-Lime Glass separation,
    Stage 5.2C Joint Top-K Beer-Lambert composite peeling, zero pure false-composites,
    and zero OOD leakage into T3/T4.
  - Tournament 4A & 4B (quant_assay.py): OptB_PhysicsMatrixAware process gauges (no
    substring collision on PI/PES/PEI, Zerbi raw shared-baseline PE crystallinity,
    hydrocarbon/native-OH/fatty-acid gating) + OptB_PhysicsRational_AutoLOO non-linear
    binary/stray-light rational calibration vs parsimonious linear selection.
"""

from __future__ import annotations

import numpy as np
import pytest

from spectra_axiom.denovo_physics import infer_denovo_structure
from spectra_axiom.golden_lot import build_golden_lot_envelope
from spectra_axiom.opus_io import Spectrum, condition_spectrum
from spectra_axiom.unmix import analyze_spectrum_full
from spectra_axiom.quant_assay import (
    QuantitativeAssayModel,
    calibrate_quantitative_assay,
    compute_industrial_process_gauges,
)
from spectra_axiom.spectroscopic_ontology import build_spectroscopic_ontology


def _lorentz_curve(
    wn: np.ndarray,
    peaks: list[tuple[float, float, float]],
    baseline: float = 0.0,
) -> np.ndarray:
    y = np.full_like(wn, float(baseline), dtype=np.float64)
    for c, h, fwhm in peaks:
        g = 0.5 * float(fwhm)
        y += float(h) / (1.0 + ((wn - float(c)) / g) ** 2)
    return y


def _gauss_curve(
    wn: np.ndarray,
    peaks: list[tuple[float, float, float]],
) -> np.ndarray:
    y = np.zeros_like(wn, dtype=np.float64)
    for c, h, fwhm in peaks:
        sig = float(fwhm) / 2.35482
        y += float(h) * np.exp(-0.5 * ((wn - float(c)) / sig) ** 2)
    return y


# =============================================================================
# Tournament 1 — ExactShift-EMSC-SignedGLRT & Training-Lot Purity Audit
# =============================================================================
def test_t1_exact_shift_immunity_trace_detection_and_purity_audit() -> None:
    rng = np.random.default_rng(2026)
    wn = np.linspace(500.0, 4000.0, 1751)
    pp_peaks = [
        (2952, 0.90, 24),
        (2918, 0.85, 22),
        (2870, 0.50, 22),
        (2838, 0.42, 20),
        (1456, 0.72, 20),
        (1376, 0.82, 14),
        (1167, 0.28, 14),
        (998, 0.24, 14),
        (973, 0.30, 14),
        (841, 0.20, 14),
    ]

    def _pp_at_shift(dx: float, scale: float = 1.0) -> np.ndarray:
        shifted = [(c + dx, h, w) for c, h, w in pp_peaks]
        return scale * _lorentz_curve(wn, shifted)

    # 1. Clean training lots with small random spectrometer drift (+/- 0.25 cm^-1) and realistic linear/quadratic baseline
    train_specs = []
    for i in range(10):
        dx = float(rng.uniform(-0.25, 0.25))
        scale = float(1.0 + rng.normal(0.0, 0.04))
        u = (wn - 2250.0) / 1750.0
        bl = 0.02 + float(rng.normal(0.0, 0.008)) * u + float(rng.normal(0.0, 0.005)) * (u**2)
        y = np.maximum(_pp_at_shift(dx, scale) + bl + rng.normal(0.0, 0.0015, wn.size), 0.0)
        train_specs.append(
            condition_spectrum(wn, y, modality="diamond_atr", metadata={"sample_name": f"PP_CLEAN_{i}"})
        )

    env = build_golden_lot_envelope(train_specs, envelope_id="t1_pp_clean", material_name="PP_Homopolymer")
    assert env.use_exact_shift_emsc is True
    assert env.metadata.get("algorithm") == "OptC_ExactShift_EMSC_SignedGLRT"
    assert env.metadata["training_lot_purity_audit"]["status"] == "CLEAN"

    # 2. Sub-pixel spectrometer shift (+/- 0.55 cm^-1) on CLEAN lots must NOT trigger false alarms
    n_false_alarms = 0
    for dx in (-0.55, -0.35, 0.35, 0.55):
        u = (wn - 2250.0) / 1750.0
        bl = 0.02 + 0.005 * u - 0.003 * (u**2)
        y_clean_shift = np.maximum(_pp_at_shift(dx, 1.03) + bl + rng.normal(0.0, 0.0015, wn.size), 0.0)
        sp_shift = condition_spectrum(wn, y_clean_shift, modality="diamond_atr")
        dec = env.evaluate(sp_shift, sample_name=f"PP_SHIFT_{dx:+.2f}")
        if dec.verdict == "FAIL_OUT_OF_SPEC":
            n_false_alarms += 1
        # Exact sub-pixel registration recovers true shift within 0.15 cm^-1
        assert abs(dec.shift_drift_cm1 - dx) < 0.15
    assert n_false_alarms == 0

    # 3. 1.5% Ester / Phthalate trace spike (1728 cm^-1) MUST be caught even with +0.40 cm^-1 shift
    ester_spike = _lorentz_curve(wn, [(1728, 0.95, 22), (1278, 0.85, 28)])
    y_contam = np.maximum(_pp_at_shift(0.40, 0.98) + 0.02 + 0.015 * ester_spike + rng.normal(0.0, 0.0015, wn.size), 0.0)
    sp_contam = condition_spectrum(wn, y_contam, modality="diamond_atr")
    dec_bad = env.evaluate(sp_contam, sample_name="PP_ESTER_1P5PCT")
    assert dec_bad.verdict == "FAIL_OUT_OF_SPEC"
    assert dec_bad.max_glrt_z > dec_bad.glrt_limit
    assert any(a.chemical_clue_id == "ester_plasticizer" for a in dec_bad.localized_anomalies)

    # 4. Training-Lot Purity Audit detects a poisoned reference lot hidden in training set
    poisoned_specs = list(train_specs)
    y_poison = np.maximum(_pp_at_shift(0.0, 1.0) + 0.02 + 0.08 * ester_spike, 0.0)
    poisoned_specs.append(
        condition_spectrum(wn, y_poison, modality="diamond_atr", metadata={"sample_name": "PP_POISON_LOT"})
    )
    env_poison = build_golden_lot_envelope(poisoned_specs, envelope_id="t1_pp_poison", material_name="PP_Poisoned")
    audit = env_poison.metadata["training_lot_purity_audit"]
    assert audit["status"] == "WARNING_SUSPECT_REFERENCE_LOT"
    assert audit["n_suspect_lots"] >= 1


# =============================================================================
# Tournament 2 — Beam-Coupled Factor Graph De Novo (Zero Hallucinations + OOD)
# =============================================================================
def test_t2_denovo_beam_factor_graph_zero_hallucinations_and_ood_fragments() -> None:
    wn = np.linspace(450.0, 4000.0, 1776)

    # 1. Pure Hydrocarbon (Polyethylene-like): must NOT hallucinate heteroatoms (N, F, Si, S, Cl)
    y_pe = _lorentz_curve(
        wn,
        [(2918, 0.95, 22), (2850, 0.78, 18), (1472, 0.45, 14), (1463, 0.42, 14), (730, 0.25, 10), (720, 0.28, 10)],
    )
    rep_pe = infer_denovo_structure(wn, y_pe)
    asm_pe = rep_pe.compositional_assembly
    assert asm_pe is not None
    assert asm_pe.epistemic_quarantine_tag == "DE_NOVO_HYPOTHESIS_ONLY"
    hallucinated_hetero = set(asm_pe.inferred_elements) - {"C", "H"}
    assert hallucinated_hetero == set(), f"Unexpected heteroatom hallucination on PE: {hallucinated_hetero}"

    # 2. Melamine / Triazine OOD (sharp NH2 3468/3418 + triazine 1650/1545 + sharp ring sextant 814)
    y_mel = _lorentz_curve(
        wn,
        [(3468, 0.65, 24), (3418, 0.60, 26), (3328, 0.55, 40), (3125, 0.50, 55), (1648, 0.90, 28), (1546, 0.85, 32), (1435, 0.72, 30), (1022, 0.38, 22), (814, 0.68, 14)],
    )
    rep_mel = infer_denovo_structure(wn, y_mel)
    asm_mel = rep_mel.compositional_assembly
    assert asm_mel is not None
    assert asm_mel.epistemic_quarantine_tag == "DE_NOVO_HYPOTHESIS_ONLY"
    assert "N" in asm_mel.inferred_elements
    mel_frags = {f.fragment_id for f in asm_mel.selected_fragments}
    assert any("melamine" in fid or "triazine" in fid for fid in mel_frags)

    # 3. Soda-Lime Silicate Glass OOD (very broad 935 cm^-1 non-bridging Si-O + 770 + 470, NO C-H)
    y_glass = _gauss_curve(wn, [(935, 0.95, 165), (770, 0.28, 80), (470, 0.45, 75)])
    rep_glass = infer_denovo_structure(wn, y_glass)
    asm_glass = rep_glass.compositional_assembly
    assert asm_glass is not None
    assert "Si" in asm_glass.inferred_elements
    assert "O" in asm_glass.inferred_elements
    assert "silicate_glass_nbo" in {f.fragment_id for f in asm_glass.selected_fragments}
    assert asm_glass.explained_energy_fraction >= 0.65

    # 4. Carboxylic Acid Dimer (broad 2900/2650 OH + 1705 C=O + 1285 C-O + 938 OH oop bend)
    y_acid = _lorentz_curve(
        wn,
        [(3000, 0.40, 280), (2660, 0.25, 140), (1704, 0.98, 24), (1425, 0.35, 22), (1285, 0.58, 30), (938, 0.35, 45)],
    )
    rep_acid = infer_denovo_structure(wn, y_acid)
    asm_acid = rep_acid.compositional_assembly
    assert asm_acid is not None
    acid_frags = {f.fragment_id for f in asm_acid.selected_fragments}
    assert any("acid" in fid or "carboxyl" in fid or "carbonyl" in fid for fid in acid_frags)


# =============================================================================
# Tournament 3 — Calibrated 50-Archetype Ontology + Stage 5.2C Joint Top-K Peeling
# =============================================================================
def test_t3_stage5_hardened_joint_topk_peeling_and_ontology_invariants() -> None:
    ont = build_spectroscopic_ontology()
    assert len(ont) == 69
    assert len({a.family_id for a in ont}) == 43

    wn = np.linspace(450.0, 4000.0, 1776)

    # 1. Soda-Lime Glass (broad 935 cm^-1 Si-O, FWHM > 100 cm^-1) -> top-1 inorganic_silicate,
    #    safely capped at T2_CHEMICAL_SUBCLASS by v3.0 Vibrational-DOF Identifiability Law.
    y_glass = _gauss_curve(wn, [(935, 0.95, 150), (770, 0.26, 70), (475, 0.42, 65)])
    sp_glass = condition_spectrum(wn, y_glass, modality="diamond_atr")
    _, dec_glass = analyze_spectrum_full(sp_glass)
    ep_glass = dec_glass.expert_protocol
    assert ep_glass is not None
    assert ep_glass.verdict_tier == "T2_CHEMICAL_SUBCLASS"
    assert ep_glass.top_candidates and ep_glass.top_candidates[0]["species_id"] == "inorganic_silicate"
    assert ep_glass.uncertainty_decomposition.get("v30_low_dof_inorganic_capped") is True

    # 2. Real-factory PE + CaCO3 composite (Stage 5.2C Joint Top-K Peeling)
    y_pe = _lorentz_curve(
        wn,
        [(2918, 0.90, 20), (2850, 0.72, 18), (1470, 0.45, 14), (1462, 0.42, 14), (730, 0.24, 10), (720, 0.28, 10)],
    )
    y_caco3 = _lorentz_curve(wn, [(1415, 0.95, 78), (874, 0.48, 14), (712, 0.22, 10)])
    y_comp = 0.65 * y_pe + 0.55 * y_caco3
    sp_comp = condition_spectrum(wn, y_comp, modality="diamond_atr")
    _, dec_comp = analyze_spectrum_full(sp_comp)
    ep_comp = dec_comp.expert_protocol
    assert ep_comp is not None
    assert ep_comp.composite_hypothesis is not None
    comp_ids = {
        ep_comp.composite_hypothesis.primary_species_id,
        ep_comp.composite_hypothesis.secondary_species_id,
    }
    comp_fams = {
        ep_comp.composite_hypothesis.primary_family_id,
        ep_comp.composite_hypothesis.secondary_family_id,
    }
    assert "calcium_carbonate_caco3" in comp_ids
    assert "polyolefin" in comp_fams

    # 3. Pure Polystyrene must NOT trigger false composite peeling
    y_ps = _lorentz_curve(
        wn,
        [
            (3060, 0.22, 18),
            (3026, 0.30, 18),
            (2922, 0.50, 24),
            (2850, 0.24, 20),
            (1601, 0.32, 14),
            (1493, 0.62, 14),
            (1452, 0.58, 16),
            (1028, 0.22, 14),
            (756, 0.68, 18),
            (698, 0.98, 16),
        ],
    )
    sp_ps = condition_spectrum(wn, y_ps, modality="diamond_atr")
    _, dec_ps = analyze_spectrum_full(sp_ps)
    ep_ps = dec_ps.expert_protocol
    assert ep_ps is not None
    assert ep_ps.composite_hypothesis is None
    assert ep_ps.family_id in ("polystyrene_styrenic", "polystyrene") or (
        ep_ps.species_id is not None and "ps" in ep_ps.species_id
    )

    # 4. Pure OOD Melamine must NOT leak into T3/T4
    y_mel = _lorentz_curve(
        wn,
        [(3468, 0.65, 24), (3418, 0.60, 26), (3328, 0.55, 40), (1648, 0.90, 28), (1546, 0.85, 32), (1435, 0.72, 30), (814, 0.68, 14)],
    )
    sp_mel = condition_spectrum(wn, y_mel, modality="diamond_atr")
    _, dec_mel = analyze_spectrum_full(sp_mel)
    ep_mel = dec_mel.expert_protocol
    assert ep_mel is not None
    assert ep_mel.verdict_tier not in ("T3_POLYMER_FAMILY", "T4_EXACT_SPECIES")


# =============================================================================
# Tournament 4A & 4B — Matrix-Aware Process Gauges & Physics-Rational Auto-LOO
# =============================================================================
def test_t4a_matrix_aware_process_gauges_zero_substring_collisions() -> None:
    wn = np.linspace(500.0, 4000.0, 1751)

    # 1. Polyimide (PI / PEI) MUST NOT trigger PE crystallinity (substring "pe" collision fixed)
    y_pi = _lorentz_curve(
        wn,
        [(1776, 0.35, 16), (1718, 0.98, 22), (1500, 0.75, 18), (1376, 0.85, 24), (1240, 0.65, 26), (724, 0.45, 16)],
    )
    sp_pi = condition_spectrum(wn, y_pi, modality="diamond_atr")
    pg_pi = compute_industrial_process_gauges(sp_pi, material_family="polyimide_pi_pei")
    g_pi = {g.gauge_id: g for g in pg_pi.all_gauges}
    assert all(not g.applicable for gid, g in g_pi.items() if "crystallinity" in gid)
    assert g_pi["carbonyl_oxidation_index"].applicable is False

    # 2. Crystalline Polyethylene MUST yield valid Zerbi PE crystallinity > 15% via raw shared baseline
    y_pe_cryst = _lorentz_curve(
        wn,
        [(2916, 0.95, 20), (2848, 0.78, 18), (1472, 0.48, 12), (1462, 0.44, 12), (730, 0.32, 8), (720, 0.36, 8)],
    )
    sp_pe = condition_spectrum(wn, y_pe_cryst, modality="diamond_atr")
    pg_pe = compute_industrial_process_gauges(sp_pe, material_family="pe_polyethylene")
    g_pe = {g.gauge_id: g for g in pg_pe.all_gauges}
    assert g_pe["crystallinity_pe"].applicable is True
    assert g_pe["crystallinity_pe"].value is not None
    assert g_pe["crystallinity_pe"].value > 15.0

    # 3. Inorganic silica with adsorbed water (NO C-H) MUST NOT trigger Hydroxyl Index
    y_sio2_wet = _gauss_curve(wn, [(3400, 0.35, 260), (1635, 0.12, 50), (1080, 0.98, 110), (800, 0.25, 40)])
    sp_sio2 = condition_spectrum(wn, y_sio2_wet, modality="diamond_atr")
    pg_sio2 = compute_industrial_process_gauges(sp_sio2, material_family="inorganic_silicate")
    g_sio2 = {g.gauge_id: g for g in pg_sio2.all_gauges}
    assert g_sio2["hydroxyl_hydrolysis_index"].applicable is False
    assert g_sio2["epoxy_oxirane_ratio"].applicable is False

    # 4. Aged/oxidized PP MUST trigger valid Carbonyl Oxidation Index
    y_pp_aged = _lorentz_curve(
        wn,
        [(2952, 0.90, 24), (2918, 0.85, 22), (2870, 0.50, 22), (1716, 0.22, 26), (1456, 0.72, 20), (1376, 0.80, 14), (998, 0.24, 14), (973, 0.30, 14)],
    )
    sp_pp_aged = condition_spectrum(wn, y_pp_aged, modality="diamond_atr")
    pg_aged = compute_industrial_process_gauges(sp_pp_aged, material_family="pp_polypropylene")
    g_aged = {g.gauge_id: g for g in pg_aged.all_gauges}
    assert g_aged["carbonyl_oxidation_index"].applicable is True
    assert g_aged["carbonyl_oxidation_index"].value is not None
    assert g_aged["carbonyl_oxidation_index"].value > 0.05


def test_t4b_physics_rational_auto_loo_beats_linear_under_saturation() -> None:
    wn = np.linspace(500.0, 4000.0, 1401)
    pe = _lorentz_curve(wn, [(2918, 0.90, 22), (2850, 0.72, 20), (1465, 0.50, 18), (720, 0.30, 14)])
    caco3 = _lorentz_curve(wn, [(1415, 0.25, 50), (874, 1.00, 16), (712, 0.25, 10)])

    # True binary dilution: y(w) = (1 - w/100)*pe + (w/100)*caco3 with optical stray-light saturation
    def _make_binary_sat(w_pct: float) -> Spectrum:
        f = w_pct / 100.0
        y_lin = (1.0 - f) * pe + f * 2.2 * caco3
        # Realistic 3% stray-light saturation: A_obs = -log10(0.97*10^-A + 0.03)
        y_sat = -np.log10(0.97 * np.power(10.0, -y_lin) + 0.03)
        return condition_spectrum(wn, np.maximum(y_sat, 0.0), modality="diamond_atr")

    train_w = [2.0, 8.0, 16.0, 26.0, 38.0, 50.0]
    train_specs = [_make_binary_sat(w) for w in train_w]
    model = calibrate_quantitative_assay(
        train_specs,
        train_w,
        model_id="pe_caco3_binary_sat",
        analyte_name="CaCO3",
        matrix_name="PE",
        method="band_ratio",
        analyte_window_cm1=(855.0, 895.0),
        reference_window_cm1=(2820.0, 2960.0),
    )
    assert model.band_ratio_mode in ("rational", "poly2")
    assert model.loo_rmsep_wt_pct < 0.8

    # Evaluate on unseen interpolated test concentrations
    test_w = [5.0, 12.0, 21.0, 32.0, 44.0]
    errs = []
    for wt in test_w:
        pred = model.predict(_make_binary_sat(wt))
        assert pred.status == "CERTIFIED_IN_RANGE"
        assert pred.certified_wt_pct is not None
        errs.append(pred.certified_wt_pct - wt)
    test_rmsep = float(np.sqrt(np.mean(np.square(errs))))
    assert test_rmsep < 0.8, f"Expected rational test RMSEP < 0.8 wt%, got {test_rmsep:.3f}"

    # Serialization round-trip preserves band_ratio_mode & rational_k
    d = model.to_dict()
    from spectra_axiom.quant_assay import QuantitativeAssayModel

    reloaded = QuantitativeAssayModel.from_dict(d)
    assert reloaded.band_ratio_mode == model.band_ratio_mode
    assert pytest.approx(reloaded.rational_k, rel=1e-6) == model.rational_k
