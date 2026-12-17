"""Comprehensive adversarial & scientific breakthrough tests for Spectra Axiom (I1-III2 + newly discovered failure modes)."""

from __future__ import annotations

from pathlib import Path
import numpy as np
import pytest

from spectra_axiom.denovo_physics import infer_denovo_structure
from spectra_axiom.frontier_physics import blind_mcr_als_unmix
from spectra_axiom.lab_tools import (
    compare_spectra,
    subtract_multiple_references,
    subtract_reference_spectrum,
)
from spectra_axiom.local_adaptation import calibrate_reliability_offline
from spectra_axiom.maxwell_tomography import (
    invert_atr_optical_constants,
    invert_dual_crystal_optical_constants,
    make_lorentz_optical_constants,
    run_virtual_microtome_from_spectra,
)
from spectra_axiom.native_bridge import c_fresnel_2layer_forward, c_fresnel_atr_forward
from spectra_axiom.opus_io import (
    Spectrum,
    condition_spectrum,
    load_opus_file,
)
from spectra_axiom.spectroscopic_ontology import build_spectroscopic_ontology
from spectra_axiom.unmix import analyze_spectrum_full


def _make_synth(
    peaks: list[tuple[float, float, float]],
    *,
    wn_min: float = 400.0,
    wn_max: float = 4000.0,
    step: float = 2.0,
    noise_sigma: float = 0.001,
    seed: int = 42,
    modality: str = "diamond_atr",
    modality_provenance: str | None = None,
    modality_verified: bool | None = None,
    filename: str = "synth.dpt",
) -> Spectrum:
    wn = np.arange(wn_min, wn_max + 0.01, step, dtype=float)
    y = np.zeros_like(wn)
    for pos, h, fwhm in peaks:
        g = max(fwhm / 2.0, 1.0)
        y += h / (1.0 + ((wn - pos) / g) ** 2)
    if noise_sigma > 0:
        rng = np.random.default_rng(seed)
        y = np.maximum(y + rng.normal(0.0, noise_sigma, size=wn.size), 0.0)
    sp = condition_spectrum(
        wn,
        y,
        modality=modality,
        metadata={"file": filename},
    )
    if modality_provenance is not None:
        sp.modality_provenance = modality_provenance
    if modality_verified is not None:
        sp.modality_verified = modality_verified
    return sp


# ---------------------------------------------------------------------------
# I1: Faithful JCAMP-DX non-uniform parsing & modality provenance / guards
# ---------------------------------------------------------------------------

def test_i1_jcamp_nonuniform_xypoints_preserves_exact_wavenumbers(tmp_path: Path) -> None:
    # Non-uniform grid: 1 cm^-1 step around 1720 cm^-1, 10 cm^-1 step elsewhere
    wn_parts = [
        np.arange(600.0, 1680.0, 10.0),
        np.arange(1680.0, 1760.0, 1.0),
        np.arange(1760.0, 3800.0, 10.0),
    ]
    wn = np.unique(np.concatenate(wn_parts))
    y = 0.90 / (1.0 + ((wn - 1723.0) / 8.0) ** 2) + 0.50 / (1.0 + ((wn - 1245.0) / 14.0) ** 2)

    jdx = tmp_path / "nonuniform_xypoints.jdx"
    lines = [
        "##TITLE=NonUniformTest",
        "##JCAMP-DX=5.00",
        "##DATA TYPE=INFRARED SPECTRUM",
        "##XUNITS=1/CM",
        "##YUNITS=ABSORBANCE",
        f"##FIRSTX={wn[0]:.2f}",
        f"##LASTX={wn[-1]:.2f}",
        "##XFACTOR=1.0",
        "##YFACTOR=1.0",
        f"##NPOINTS={wn.size}",
        "##XYPOINTS=(XY..XY)",
    ]
    for xv, yv in zip(wn, y):
        lines.append(f"{xv:.2f}, {yv:.6f}")
    lines.append("##END=")
    jdx.write_text("\n".join(lines), encoding="utf-8")

    sp = load_opus_file(jdx, auto_denoise=False, suppress_water_vapor=False)
    pk_wn = float(sp.raw_wavenumbers[int(np.argmax(sp.raw_absorbance))])
    assert abs(pk_wn - 1723.0) <= 0.05, f"Non-uniform JCAMP grid warped peak to {pk_wn}"
    # Verify non-uniform step preserved in raw_wavenumbers
    diffs = np.diff(np.sort(sp.raw_wavenumbers))
    assert float(np.min(diffs)) <= 1.05 and float(np.max(diffs)) >= 9.5


def test_i1_modality_word_boundary_atrix_and_unverified_diamond_guard() -> None:
    wn_mct = np.arange(650.0, 4000.1, 2.0)
    y_mct = 0.8 / (1.0 + ((wn_mct - 2918.0) / 15.0) ** 2) + 0.6 / (1.0 + ((wn_mct - 1465.0) / 12.0) ** 2)

    # Real-world failure mode discovered on FF DATA: "H3-09_Atrix Hand Cream" contains "ATR"
    sp_atrix = condition_spectrum(wn_mct, y_mct, modality="auto", metadata={"file": "H3-09_Atrix_Hand_Cream.0"})
    assert sp_atrix.modality != "ge_atr", "Word-boundary guard failed: 'Atrix' triggered Ge ATR modality!"
    assert sp_atrix.modality_provenance == "range_fallback" and sp_atrix.modality_verified is False

    # Explicit word-boundary Ge ATR IS recognized (but marked unverified filename_heuristic!)
    sp_ge_fn = condition_spectrum(wn_mct, y_mct, modality="auto", metadata={"file": "sample_Ge_ATR_spot1.0"})
    assert sp_ge_fn.modality == "ge_atr" and sp_ge_fn.modality_provenance == "filename_heuristic" and sp_ge_fn.modality_verified is False

    # Unverified range_fallback transmission nitrile spectrum (400-4000 cm^-1) must NOT mask sharp 2237 cm^-1 C≡N!
    sp_unver = _make_synth(
        [(2924.0, 0.55, 28.0), (2237.0, 0.42, 14.0), (1450.0, 0.48, 22.0), (968.0, 0.44, 18.0)],
        wn_min=400.0,
        modality="auto",
        modality_provenance="range_fallback",
        modality_verified=False,
        filename="unknown_nitrile_400_4000.dpt",
    )
    in_cn = (sp_unver.wavenumbers >= 2225.0) & (sp_unver.wavenumbers <= 2250.0)
    assert bool(np.all(sp_unver.valid_mask[in_cn])), "Unverified range_fallback wrongly masked sharp nitrile C≡N!"

    # Verified diamond_atr MUST still mask 1900-2235 cm^-1
    sp_ver = _make_synth(
        [(2924.0, 0.55, 28.0), (2237.0, 0.42, 14.0), (1450.0, 0.48, 22.0), (968.0, 0.44, 18.0)],
        wn_min=400.0,
        modality="diamond_atr",
        modality_provenance="explicit",
        modality_verified=True,
    )
    in_di = (sp_ver.wavenumbers >= 1950.0) & (sp_ver.wavenumbers <= 2220.0)
    assert not bool(np.any(sp_ver.valid_mask[in_di])), "Verified diamond_atr must mask two-phonon blind zone!"


def test_i1_unverified_heuristic_never_auto_triggers_dual_crystal_compare() -> None:
    peaks = [(2918.0, 0.90, 24.0), (2850.0, 0.72, 22.0), (1465.0, 0.62, 18.0), (720.0, 0.42, 16.0)]
    sp_a = _make_synth(peaks, modality="ge_atr", modality_provenance="filename_heuristic", modality_verified=False, filename="ge_guess.0")
    sp_b = _make_synth(peaks, modality="diamond_atr", modality_provenance="range_fallback", modality_verified=False, filename="di_guess.0")
    rep = compare_spectra(sp_a, sp_b)
    assert rep.dual_crystal_mode is False
    assert rep.verdict != "DUAL_CRYSTAL_DEPTH_PROFILE"


# ---------------------------------------------------------------------------
# I2: Maxwell-Fresnel parity, tail anchor, non-tautological diagnostics & dual-crystal n_inf
# ---------------------------------------------------------------------------

def test_i2_maxwell_fresnel_parity_tail_anchor_and_dual_crystal_n_inf_identifiability() -> None:
    wn = np.linspace(400.0, 2000.0, 512)
    n_inf_true = 1.466
    n_true, k_true = make_lorentz_optical_constants(wn, n_inf_true, [(1090.0, 45.0, 0.35)])
    _, abs_di, _ = c_fresnel_atr_forward(n_true, k_true, n_crystal=2.417, theta_deg=45.0)
    _, abs_ge, _ = c_fresnel_atr_forward(n_true, k_true, n_crystal=4.000, theta_deg=45.0)

    inv_c = invert_atr_optical_constants(wn, abs_di, crystal="diamond", n_inf=n_inf_true, force_python=False)
    inv_p = invert_atr_optical_constants(wn, abs_di, crystal="diamond", n_inf=n_inf_true, force_python=True)
    assert float(np.max(np.abs(inv_c.k - inv_p.k))) < 1e-4
    assert float(np.max(np.abs(inv_c.n - inv_p.n))) < 1e-4

    # Single-angle inversion must explicitly disclose n_inf underdetermination and non-tautological metrics
    assert inv_c.identifiability_status == "UNDERDETERMINED_SINGLE_ANGLE"
    assert inv_c.k_max_ci[1] > inv_c.k_max_ci[0]
    assert inv_c.kk_consistency_rmse > 0.0 and inv_c.kk_consistency_rmse < 0.05
    assert inv_c.lorentz_fit_mae < 0.03

    # Tail anchor improves n_MAE and KK consistency over unanchored finite-band KK
    inv_no_tail = invert_atr_optical_constants(wn, abs_di, crystal="diamond", n_inf=n_inf_true, tail_anchor_correction=False)
    n_mae_on = float(np.mean(np.abs(inv_c.n - n_true)))
    n_mae_off = float(np.mean(np.abs(inv_no_tail.n - n_true)))
    assert n_mae_on < n_mae_off
    assert inv_c.kk_consistency_rmse < inv_no_tail.kk_consistency_rmse

    # Joint dual-crystal inversion breaks n_inf degeneracy without knowing n_inf_true!
    inv_dual = invert_dual_crystal_optical_constants(wn, abs_ge, abs_di)
    assert inv_dual.identifiability_status == "IDENTIFIED_DUAL_CRYSTAL"
    assert abs(inv_dual.n_inf - n_inf_true) <= 0.025, f"Recovered n_inf={inv_dual.n_inf} vs true {n_inf_true}"


# ---------------------------------------------------------------------------
# I3: Honest equivalence classes, PE 730/720 microstructure, MCT-650 Al2O3/TiO2 & COP guards
# ---------------------------------------------------------------------------

def test_i3_equivalence_classes_pe_microstructure_and_mct_alumina_guard() -> None:
    # 1. Exact ontology counts invariant
    ont = build_spectroscopic_ontology()
    assert len(ont) == 50
    assert len({a.family_id for a in ont}) == 31

    # 2. HDPE (sharp 730/720 cm^-1 orthorhombic doublet) vs LDPE (single broad 720 cm^-1)
    sp_hdpe = _make_synth(
        [(2916.0, 0.96, 20.0), (2848.0, 0.80, 18.0), (1472.0, 0.56, 10.0), (1462.0, 0.52, 10.0), (730.0, 0.36, 7.0), (720.0, 0.44, 8.0)],
        wn_min=400.0, step=1.0, seed=11,
    )
    sp_ldpe = _make_synth(
        [(2918.0, 0.94, 24.0), (2850.0, 0.78, 22.0), (1464.0, 0.54, 18.0), (1377.0, 0.08, 16.0), (720.0, 0.42, 18.0)],
        wn_min=400.0, step=1.0, seed=12,
    )
    _, dec_hdpe = analyze_spectrum_full(sp_hdpe)
    _, dec_ldpe = analyze_spectrum_full(sp_ldpe)
    ep_h, ep_l = dec_hdpe.expert_protocol, dec_ldpe.expert_protocol
    assert ep_h is not None and ep_l is not None
    assert ep_h.is_ir_equivalence_class is True
    assert ep_h.verdict_specificity == "IR_EQUIVALENCE_CLASS"
    assert ep_h.equivalence_class_id == "EC_ALIPHATIC_CH2_CHAIN"
    assert ep_h.microstructure_subtype is not None and "HDPE" in ep_h.microstructure_subtype
    assert ep_l.microstructure_subtype is not None and "LDPE" in ep_l.microstructure_subtype
    assert isinstance(ep_h.uncertainty_decomposition, dict) and len(ep_h.uncertainty_decomposition) >= 3

    # 3. Alumina (Al2O3) under MCT >= 650 cm^-1 cutoff cannot claim T4 due to TiO2/Al2O3 far-IR degeneracy
    sp_al_mct = _make_synth([(680.0, 0.92, 120.0)], wn_min=650.0, modality="micro_mct", seed=13)
    _, dec_al = analyze_spectrum_full(sp_al_mct)
    ep_al = dec_al.expert_protocol
    assert ep_al is not None
    assert ep_al.verdict_tier != "T4_EXACT_SPECIES"

    # 4. Cyclo-olefin polymer (COP) with C-H/1454/1376 but NO isotactic PP 973/998/1167 must NOT get T4 PP
    sp_cop = _make_synth(
        [(2948.0, 0.85, 32.0), (2918.0, 0.88, 30.0), (2862.0, 0.54, 28.0), (1454.0, 0.72, 24.0), (1376.0, 0.34, 20.0)],
        wn_min=400.0, seed=14,
    )
    _, dec_cop = analyze_spectrum_full(sp_cop)
    ep_cop = dec_cop.expert_protocol
    assert ep_cop is not None
    assert ep_cop.verdict_tier != "T4_EXACT_SPECIES"


# ---------------------------------------------------------------------------
# I4: Leak-free grouped OOF calibration & exact composite targets
# ---------------------------------------------------------------------------

def test_i4_leak_free_grouped_calibration_and_composite_targets() -> None:
    pc = [(2968, 0.26, 34), (1774, 0.92, 22), (1505, 0.72, 18), (1226, 0.90, 34), (1190, 0.74, 24), (1162, 0.68, 22), (1014, 0.50, 18), (830, 0.44, 18)]
    pet = [(2966, 0.16, 36), (1716, 0.94, 22), (1505, 0.24, 16), (1408, 0.36, 16), (1244, 0.92, 34), (1096, 0.84, 30), (1018, 0.48, 16), (872, 0.34, 16), (724, 0.86, 18)]
    pdms = [(2962, 0.42, 22), (1260, 0.88, 16), (1082, 0.92, 52), (1016, 0.96, 52), (796, 0.90, 26)]
    ood = [(3065, 0.14, 22), (1572, 0.44, 16), (1472, 0.88, 18), (1386, 0.48, 16), (1092, 0.92, 20), (1074, 0.76, 18), (1008, 0.62, 16), (814, 0.96, 18)]

    labeled = [
        (_make_synth(pc, seed=201), "polycarbonate"),
        (_make_synth(pc, seed=202), "polycarbonate"),
        (_make_synth(pet, seed=203), "polyester"),
        (_make_synth(pet, seed=204), "polyester"),
        (_make_synth(pdms, seed=205), "silicone_pdms"),
        (_make_synth(pdms, seed=206), "silicone_pdms"),
        (_make_synth(ood, seed=207), None),
        (_make_synth(ood, seed=208), None),
    ]
    params_s, metrics_s = calibrate_reliability_offline(labeled, group_by="sample", n_folds=4)
    params_f, metrics_f = calibrate_reliability_offline(labeled, group_by="family", n_folds=3)
    assert params_s.w_support >= 0.0 and params_f.w_support >= 0.0
    assert metrics_s["leak_free_group_cv"] == 1.0
    assert "brier" in metrics_s and "ece" in metrics_s and "family_group_brier" in metrics_s
    assert "brier" in metrics_f and metrics_f["brier"] >= 0.0
    assert metrics_s["n_samples"] == 14  # 8 samples + 6 LOFO negatives


# ---------------------------------------------------------------------------
# II1: Template-free De Novo constraint graph & out-of-template holdout detection
# ---------------------------------------------------------------------------

def test_ii1_denovo_template_free_constraint_graph_on_out_of_template_molecule() -> None:
    # Out-of-template molecule: aromatic terminal alkyne + nitrile + nitro (NOT among the 12 templates!)
    # 3300 cm^-1 (≡C-H), 2235 cm^-1 (C≡N), 2115 cm^-1 (C≡C), 1602/1500 cm^-1 (aromatic), 1525/1348 cm^-1 (NO2), 835 cm^-1 (para)
    peaks = [
        (3300.0, 0.45, 24.0),
        (3065.0, 0.22, 22.0),
        (2235.0, 0.55, 14.0),
        (2115.0, 0.35, 16.0),
        (1602.0, 0.48, 18.0),
        (1525.0, 0.85, 24.0),
        (1348.0, 0.82, 22.0),
        (835.0, 0.62, 18.0),
    ]
    sp = _make_synth(peaks, wn_min=400.0, modality="ge_atr", seed=301)
    rep = infer_denovo_structure(sp.wavenumbers, sp.corrected)
    assert rep.constraint_graph is not None
    assert len(rep.constraint_graph.functional_groups) >= 2
    assert len(rep.constraint_graph.estimated_elements) >= 2
    assert rep.out_of_template_detected is True
    assert rep.template_match_confidence in ("LOW_OUT_OF_TEMPLATE", "LOW", "NONE")


# ---------------------------------------------------------------------------
# II2: Compare/Subtract unification, GLRT trace detection, LOD, far-IR & multi-ref subtraction
# ---------------------------------------------------------------------------

def test_ii2_compare_subtract_glrt_lod_zero_contradiction_and_multi_ref() -> None:
    pp = [(2950, 0.85, 28), (2917, 0.92, 30), (2868, 0.55, 26), (2838, 0.52, 24), (1456, 0.72, 22), (1376, 0.78, 18), (1167, 0.34, 16), (998, 0.28, 16), (973, 0.32, 16)]
    caco3 = [(1424, 0.85, 65), (875, 0.56, 14), (712, 0.24, 12)]
    pdms_trace = [(1260, 0.12, 14), (796, 0.14, 20)]

    sp_ref = _make_synth(pp, wn_min=400.0, noise_sigma=0.002, seed=401, filename="ref_pp.0")
    sp_same = _make_synth(pp, wn_min=400.0, noise_sigma=0.002, seed=402, filename="same_pp.0")
    sp_contam = _make_synth(pp + pdms_trace, wn_min=400.0, noise_sigma=0.002, seed=403, filename="contam_pp.0")

    cmp_same = compare_spectra(sp_same, sp_ref)
    assert cmp_same.verdict == "IDENTICAL_MATCH"
    assert cmp_same.estimated_lod_pct > 0.0 and cmp_same.consistent_with_subtraction is True

    # Trace 12% silicone contaminant: high cosine, small max_diff, MUST trigger GLRT & BATCH_DRIFT_WARNING!
    cmp_tr = compare_spectra(sp_contam, sp_ref)
    _, sub_tr = subtract_reference_spectrum(sp_contam, sp_ref)
    assert cmp_tr.glrt_max_z >= 4.5
    assert sub_tr.residual_detected is True
    assert cmp_tr.verdict in ("BATCH_DRIFT_WARNING", "SIMILAR_FAMILY_DIFFERENT_FORMULA")
    assert cmp_tr.consistent_with_subtraction is True

    # Multi-reference subtraction: peel PP + CaCO3 simultaneously to reveal hidden PDMS peak at 1260/796 cm^-1
    sp_caco3 = _make_synth(caco3, wn_min=400.0, noise_sigma=0.001, seed=404, filename="ref_caco3.0")
    sp_triple = _make_synth(pp + [(p, h * 0.6, w) for p, h, w in caco3] + [(1260, 0.35, 14), (1018, 0.38, 42), (796, 0.36, 22)], wn_min=400.0, noise_sigma=0.002, seed=405, filename="triple.0")
    _, mrep = subtract_multiple_references(sp_triple, [sp_ref, sp_caco3])
    assert len(mrep.optimal_alphas) == 2 and all(a > 0.1 for a in mrep.optimal_alphas)
    assert mrep.residual_detected is True
    res_wns = [float(pk["wavenumber_cm1"]) if isinstance(pk, dict) else float(pk) for pk in mrep.top_residual_peaks_cm1]
    assert any(abs(w - 1260.0) <= 10.0 or abs(w - 796.0) <= 10.0 or abs(w - 1018.0) <= 15.0 for w in res_wns)


# ---------------------------------------------------------------------------
# II3: MCR-ALS exact AFS bounds on interior simplex & non-selective overlap
# ---------------------------------------------------------------------------

def test_ii3_mcr_als_afs_catches_narrow_simplex_and_overlap_ambiguity() -> None:
    wn = np.linspace(400.0, 4000.0, 1801)

    def _s(pks):
        y = np.zeros_like(wn)
        for pos, h, fwhm in pks:
            y += h / (1.0 + ((wn - pos) / (fwhm / 2.0)) ** 2)
        return y

    y_pp = _s([(2950, 0.85, 28), (2917, 0.92, 30), (1456, 0.72, 22), (1376, 0.78, 18), (973, 0.32, 16)])
    y_pdms = _s([(2962, 0.55, 22), (1260, 0.88, 18), (1085, 0.92, 58), (1018, 0.95, 55), (796, 0.90, 28)])

    # Narrow interior simplex (0.65..0.35): SV2/SV1 ~ 0.18 > 0.08, yet true rotational ambiguity is HIGH!
    spots_narrow = [
        condition_spectrum(wn, w1 * y_pp + w2 * y_pdms, modality="diamond_atr")
        for w1, w2 in [(0.65, 0.35), (0.55, 0.45), (0.45, 0.55), (0.35, 0.65)]
    ]
    _, rep_n = blind_mcr_als_unmix(spots_narrow, n_components=2)
    assert rep_n.singular_value_ratios[1] >= 0.10  # Old SV-only heuristic falsely said LOW!
    assert rep_n.rotational_ambiguity_risk in ("MODERATE", "HIGH_ROTATIONAL_AMBIGUITY")
    assert rep_n.afs_mean_conc_width_pct >= 30.0
    assert "intensity" in rep_n.fraction_basis_note.lower()
    assert len(rep_n.next_measurement_recommendation_vi) > 20

    # Overlapping non-selective spectra
    y_a = _s([(1456, 0.8, 40), (1376, 0.6, 35), (1050, 0.7, 50)])
    y_b = _s([(1456, 0.4, 40), (1376, 0.9, 35), (1050, 0.5, 50)])
    spots_ov = [
        condition_spectrum(wn, w1 * y_a + w2 * y_b, modality="diamond_atr")
        for w1, w2 in [(0.85, 0.15), (0.65, 0.35), (0.45, 0.55), (0.25, 0.75)]
    ]
    _, rep_ov = blind_mcr_als_unmix(spots_ov, n_components=2)
    assert rep_ov.rotational_ambiguity_risk == "HIGH_ROTATIONAL_AMBIGUITY"
    assert all(not c.has_selective_channel for c in rep_ov.components)


# ---------------------------------------------------------------------------
# III1-III2: Non-circular real-spectrum 3D Abeles tomography & noise-sensitive profile-likelihood CI
# ---------------------------------------------------------------------------

def test_iii_non_circular_real_spectrum_tomography_and_profile_likelihood_ci() -> None:
    wn = np.linspace(600.0, 2000.0, 280)
    n_ov, k_ov = make_lorentz_optical_constants(wn, 1.48, [(1260.0, 28.0, 0.08), (1020.0, 48.0, 0.16), (796.0, 32.0, 0.12)])
    n_sub, k_sub = make_lorentz_optical_constants(wn, 1.54, [(1720.0, 26.0, 0.15), (1450.0, 30.0, 0.10), (1150.0, 40.0, 0.11)])

    # Generate pure-component ATR spectra (NO oracle n,k passed to tomography!)
    _, pure_ov_di, _ = c_fresnel_atr_forward(n_ov, k_ov, n_crystal=2.417, theta_deg=45.0)
    _, pure_sub_di, _ = c_fresnel_atr_forward(n_sub, k_sub, n_crystal=2.417, theta_deg=45.0)

    d_true = 0.45
    obs_ge_clean, _ = c_fresnel_2layer_forward(wn, n_ov, k_ov, n_sub, k_sub, d_um=d_true, n_crystal=4.000, theta_deg=45.0)
    obs_di_clean, _ = c_fresnel_2layer_forward(wn, n_ov, k_ov, n_sub, k_sub, d_um=d_true, n_crystal=2.417, theta_deg=45.0)

    rng = np.random.default_rng(77)
    obs_ge_lo = np.maximum(obs_ge_clean + rng.normal(0.0, 0.001, size=wn.size), 0.0)
    obs_di_lo = np.maximum(obs_di_clean + rng.normal(0.0, 0.001, size=wn.size), 0.0)
    obs_ge_hi = np.maximum(obs_ge_clean + rng.normal(0.0, 0.015, size=wn.size), 0.0)
    obs_di_hi = np.maximum(obs_di_clean + rng.normal(0.0, 0.015, size=wn.size), 0.0)

    rep_lo = run_virtual_microtome_from_spectra(
        wn, obs_ge_lo, obs_di_lo, pure_ov_di, pure_sub_di,
        overlayer_name="Silicone", substrate_name="Polyester",
        n_inf_overlayer=1.48, n_inf_substrate=1.54,
    )
    rep_hi = run_virtual_microtome_from_spectra(
        wn, obs_ge_hi, obs_di_hi, pure_ov_di, pure_sub_di,
        overlayer_name="Silicone", substrate_name="Polyester",
        n_inf_overlayer=1.48, n_inf_substrate=1.54,
    )
    assert rep_lo.stratigraphy_class == "OVERLAYER_SURFACE"
    assert abs(rep_lo.overlayer_thickness_um - d_true) <= 0.15
    assert rep_lo.ci_method == "profile_likelihood_f_test"
    width_lo = rep_lo.thickness_ci_um[1] - rep_lo.thickness_ci_um[0]
    width_hi = rep_hi.thickness_ci_um[1] - rep_hi.thickness_ci_um[0]
    assert width_hi > width_lo, f"Profile-likelihood CI must widen with noise: hi={width_hi} vs lo={width_lo}"
