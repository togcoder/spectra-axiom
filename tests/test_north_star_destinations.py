"""Comprehensive test suite for Spectra-Axiom North Star Destinations I–VII (Issues #3–#9)."""

from __future__ import annotations

import json
import os
from pathlib import Path
import struct
import sys

import numpy as np
import pytest

from spectra_axiom import (
    LAB_PACK_VERSION,
    SUPPORTED_LANGUAGES,
    LocalLabPack,
    analyze_drifts_kubelka_munk,
    analyze_irras_berreman,
    analyze_multi_angle_atr,
    auto_condition_field_optics,
    build_default_plant_provenance_taxonomy,
    build_golden_lot_envelope,
    build_spectroscopic_ontology,
    calibrate_quantitative_assay,
    compute_industrial_process_gauges,
    condition_spectrum,
    correct_rmies_emsc,
    defringe_fabry_perot,
    detect_sibling_collisions,
    evaluate_folder_golden_lot,
    evaluate_plant_provenance,
    generate_8d_report_html,
    infer_denovo_structure,
    lab_pack_from_dict,
    lab_pack_to_dict,
    load_multi_vendor_bytes,
    load_opus_file,
    render_diagnostic,
    simulate_fabry_perot_film,
    simulate_irras_berreman,
    simulate_rmies_sphere,
    train_custom_material_60s,
    verify_4lang_completeness,
)
from spectra_axiom.cli import make_synthetic_spectrum
from spectra_axiom.native_bridge import c_stage5_score_archetypes
from spectra_axiom.report_8d import Report8DMetadata
from spectra_axiom.vendor_io import (
    encode_grams_spc_bytes,
    encode_perkinelmer_sp_bytes,
    encode_thermo_spa_bytes,
)


def _lorentz_curve(wn: np.ndarray, peaks: list[tuple[float, float, float]]) -> np.ndarray:
    y = np.zeros_like(wn, dtype=np.float64)
    for c, h, fw in peaks:
        y += h / (1.0 + ((wn - c) / (0.5 * fw)) ** 2)
    return y


# =============================================================================
# Destination I — Universal Multi-Vendor Ingestion
# =============================================================================
def test_destination1_multi_vendor_decoders_and_fidelity(tmp_path: Path) -> None:
    wn = np.linspace(4000.0, 400.0, 901)
    y_true = _lorentz_curve(wn, [(1718.0, 0.85, 24.0), (1244.0, 0.72, 34.0), (724.0, 0.65, 18.0)])

    spa_bytes = encode_thermo_spa_bytes(wn, y_true, title="TestSPA", y_unit_code=0x10)
    raw_spa = load_multi_vendor_bytes(spa_bytes, "pet.spa")[0]
    assert raw_spa.vendor_format == "thermo_spa"
    assert raw_spa.y_scale == "AB"
    assert float(np.max(np.abs(raw_spa.intensity - y_true))) < 1e-5

    spc_f32 = encode_grams_spc_bytes(wn, y_true, fytype=2, use_fixed_point=False, title="TestSPC_f32")
    raw_spc = load_multi_vendor_bytes(spc_f32, "pet.spc")[0]
    assert raw_spc.vendor_format == "grams_spc"
    assert float(np.max(np.abs(raw_spc.intensity - y_true))) < 1e-5

    spc_i32 = encode_grams_spc_bytes(wn, y_true, fytype=2, use_fixed_point=True, title="TestSPC_i32")
    raw_spc_i = load_multi_vendor_bytes(spc_i32, "pet_int.spc")[0]
    assert float(np.max(np.abs(raw_spc_i.intensity - y_true))) < 1e-4

    pe_bytes = encode_perkinelmer_sp_bytes(wn, y_true, alias="TestPE", y_unit="A")
    raw_pe = load_multi_vendor_bytes(pe_bytes, "pet.sp")[0]
    assert raw_pe.vendor_format == "perkinelmer_sp_binary"
    assert float(np.max(np.abs(raw_pe.intensity - y_true))) < 1e-12

    t_pct = 100.0 * (10.0 ** (-y_true))
    csv_file = tmp_path / "pet_trans.csv"
    lines = ["Wavenumber,%T"] + [f"{w:.2f},{v:.5f}" for w, v in zip(wn, t_pct)]
    csv_file.write_text("\n".join(lines), encoding="utf-8")
    sp_csv = load_opus_file(csv_file)
    assert sp_csv.source_unit == "TR_PERCENT"
    assert sp_csv.raw_wavenumbers.size == 901
    y_ref_interp = np.interp(sp_csv.wavenumbers, wn[::-1], y_true[::-1])
    assert float(np.max(np.abs(sp_csv.absorbance - y_ref_interp))) < 2e-3

    for fname, raw_b in [("a.spa", spa_bytes), ("b.spc", spc_f32), ("c.sp", pe_bytes)]:
        p = tmp_path / fname
        p.write_bytes(raw_b)
        sp = load_opus_file(p)
        assert sp.raw_wavenumbers.size == 901
        assert float(sp.wavenumbers[0]) < float(sp.wavenumbers[-1])


# =============================================================================
# Destination II — Field-Ready Optical Physics
# =============================================================================
def test_destination2_field_optics_physics_and_clean_lock() -> None:
    from spectra_axiom.optical_field import optical_constants_from_absorbance

    wn = np.linspace(600.0, 4000.0, 1701)
    y_pet = _lorentz_curve(wn, [(1718.0, 0.85, 24.0), (1244.0, 0.72, 34.0), (1095.0, 0.55, 30.0), (724.0, 0.65, 18.0)])

    # 1. Clean self-lock: zero distortion on clean spectrum
    sp_clean = condition_spectrum(wn, y_pet, modality="transmission")
    sp_out, rep = auto_condition_field_optics(sp_clean, n_film=1.575)
    assert rep.clean_locked is True
    assert rep.applied_transforms == []
    assert np.allclose(sp_out.corrected, sp_clean.corrected)

    # 2. Fabry-Perot 25 um film thickness recovery & fringe suppression (C11 == Python)
    d_true = 25.0
    n_film = 1.575
    y_fp = simulate_fabry_perot_film(wn, y_pet, thickness_um=d_true, n_film=n_film)
    sp_fp = condition_spectrum(wn, y_fp, modality="transmission")
    _, r_c = defringe_fabry_perot(sp_fp, n_film=n_film, force_python=False)
    _, r_p = defringe_fabry_perot(sp_fp, n_film=n_film, force_python=True)
    assert r_c.applied is True
    assert abs(r_c.thickness_um - d_true) < 0.3
    assert r_c.reduction_pct > 80.0
    assert abs(r_c.thickness_um - r_p.thickness_um) < 0.1

    # 3. RMieS-EMSC scatter + dispersive baseline correction
    y_mie = simulate_rmies_sphere(wn, y_pet, diameter_um=14.0, n0=1.46)
    sp_mie = condition_spectrum(wn, y_mie, modality="transmission")
    _, rm = correct_rmies_emsc(sp_mie)
    assert rm.applied is True
    assert rm.disp_asym_after < 0.25 * rm.disp_asym_before

    # 4. Multi-angle ATR critical-angle risk alert
    sp_atr = condition_spectrum(wn, y_pet, modality="diamond_atr")
    _, ma_bad = analyze_multi_angle_atr(sp_atr, crystal="diamond", theta_deg=35.0, n_sample_inf=1.50)
    assert ma_bad.subcritical_grazing_risk is True
    _, ma_ge = analyze_multi_angle_atr(sp_atr, crystal="ge", theta_deg=60.0, n_sample_inf=1.50)
    assert ma_ge.subcritical_grazing_risk is False
    assert ma_ge.dp_at_1000_cm1_um < 0.7

    # 5. DRIFTS Kubelka-Munk + Reststrahlen diagnostic
    r_dil = 0.85 * np.exp(-0.9 * y_pet)
    sp_dil = condition_spectrum(wn, r_dil, modality="drifts")
    _, km_ok = analyze_drifts_kubelka_munk(sp_dil, input_is_reflectance=True, is_percent=False)
    assert km_ok.reststrahlen_detected is False
    r_spec = np.clip(0.55 + 0.45 * np.exp(-((wn - 1088.0) / 35.0) ** 2), 0.01, 1.0)
    sp_spec = condition_spectrum(wn, r_spec, modality="drifts")
    _, km_rest = analyze_drifts_kubelka_munk(sp_spec, input_is_reflectance=True, is_percent=False)
    assert km_rest.reststrahlen_detected is True

    # 6. IRRAS / Berreman 20 nm oxide on gold
    y_sio2 = _lorentz_curve(wn, [(1080.0, 0.55, 55.0)])
    nf, kf = optical_constants_from_absorbance(wn, y_sio2, n_inf=1.46, peak_k_max=0.85)
    sim_irras = simulate_irras_berreman(wn, nf, kf, d_nm=20.0, theta_deg=80.0, metal="gold")
    sp_irras = condition_spectrum(wn, sim_irras["irras_absorbance"], modality="irras")
    sp_bulk = condition_spectrum(wn, y_sio2, modality="transmission")
    irras_res = analyze_irras_berreman(sp_irras, reference_bulk=sp_bulk, theta_deg=80.0, n_inf=1.46, peak_k_max=0.85)
    assert abs(irras_res.estimated_thickness_nm - 20.0) < 2.5
    assert irras_res.best_irras_r2 > 0.98
    assert irras_res.max_to_lo_shift_cm1 > 15.0


# =============================================================================
# Destination III — Golden-Lot Control Envelopes & Trace Contaminant GLRT
# =============================================================================
def test_destination3_golden_lot_envelope_and_trace_glrt(tmp_path: Path) -> None:
    rng = np.random.default_rng(42)
    wn = np.linspace(500.0, 4000.0, 1401)
    pp_peaks = [(2952, 0.90, 26), (2918, 0.85, 24), (2870, 0.50, 24), (1456, 0.72, 22), (1376, 0.82, 16), (1167, 0.28, 16), (973, 0.30, 16)]
    base = _lorentz_curve(wn, pp_peaks)

    train_specs = []
    for i in range(15):
        scale = 1.0 + rng.normal(0.0, 0.03)
        y = scale * base + rng.normal(0.0, 0.002, size=wn.size)
        train_specs.append(condition_spectrum(wn, np.maximum(y, 0.0), modality="diamond_atr", metadata={"sample_name": f"PP_OK_{i}"}))

    env = build_golden_lot_envelope(train_specs, envelope_id="pp_lot_01", material_name="PP_Homopolymer_Lot")
    # Holdout OK check (low FPR)
    n_fail_ok = 0
    for j in range(25):
        y_ok = (1.0 + rng.normal(0.0, 0.03)) * base + rng.normal(0.0, 0.002, size=wn.size)
        sp_ok = condition_spectrum(wn, np.maximum(y_ok, 0.0), modality="diamond_atr")
        dec = env.evaluate(sp_ok, sample_name=f"PP_HO_{j}")
        if dec.verdict == "FAIL_OUT_OF_SPEC":
            n_fail_ok += 1
    assert n_fail_ok <= 1

    # 1.5% Silicone spike detection
    sil = _lorentz_curve(wn, [(1260, 0.85, 16), (1085, 0.90, 38), (1018, 0.95, 42), (798, 0.90, 26)])
    y_bad = base + 0.015 * sil + rng.normal(0.0, 0.002, size=wn.size)
    sp_bad = condition_spectrum(wn, np.maximum(y_bad, 0.0), modality="diamond_atr")
    dec_bad = env.evaluate(sp_bad, sample_name="PP_SIL_SPIKE")
    assert dec_bad.verdict == "FAIL_OUT_OF_SPEC"
    assert dec_bad.max_glrt_z > dec_bad.glrt_limit
    assert len(dec_bad.localized_anomalies) >= 1

    # Folder Golden-Lot helper check
    lot_dir = tmp_path / "lot_ok"
    lot_dir.mkdir()
    for i in range(15):
        p = lot_dir / f"ok_{i}.csv"
        y_i = (1.0 + 0.003 * i) * base + rng.normal(0.0, 0.001, size=wn.size)
        p.write_text("wn,abs\n" + "\n".join(f"{w:.1f},{v:.5f}" for w, v in zip(wn, np.maximum(y_i, 0.0))), encoding="utf-8")
    bad_p = tmp_path / "bad.csv"
    bad_p.write_text("wn,abs\n" + "\n".join(f"{w:.1f},{v:.5f}" for w, v in zip(wn, np.maximum(y_bad, 0.0))), encoding="utf-8")
    folder_res = evaluate_folder_golden_lot(lot_dir, material_name="PP_Folder", test_files=[bad_p], lang="vi")
    assert folder_res["n_train"] == 15
    assert folder_res["decisions"][0]["verdict"] == "FAIL_OUT_OF_SPEC"


# =============================================================================
# Destination IV — Small-N Quantitative Assay & 6 Industrial Process Gauges
# =============================================================================
def test_destination4_quant_assay_interlocks_and_process_gauges() -> None:
    wn = np.linspace(500.0, 4000.0, 1401)
    pe = _lorentz_curve(wn, [(2918, 0.90, 22), (2850, 0.72, 20), (1465, 0.50, 18), (720, 0.30, 14)])
    va = _lorentz_curve(wn, [(1738, 1.00, 22), (1240, 0.80, 26), (1022, 0.40, 22)])

    concs = [5.0, 12.0, 20.0, 30.0, 40.0]
    specs = [condition_spectrum(wn, pe + (c / 100.0) * va, modality="diamond_atr") for c in concs]
    model = calibrate_quantitative_assay(
        specs,
        concs,
        model_id="eva_va_01",
        analyte_name="Vinyl Acetate",
        matrix_name="EVA",
        method="band_ratio",
        analyte_window_cm1=(1715.0, 1765.0),
        reference_window_cm1=(1440.0, 1490.0),
    )
    assert model.loo_r2 > 0.995
    assert model.loo_rmsep_wt_pct < 0.5

    # In-range prediction
    sp_22 = condition_spectrum(wn, pe + 0.22 * va, modality="diamond_atr")
    pred_ok = model.predict(sp_22)
    assert pred_ok.status == "CERTIFIED_IN_RANGE"
    assert pred_ok.certified_wt_pct is not None
    assert abs(pred_ok.certified_wt_pct - 22.0) < 0.8

    # Extrapolation refusal
    sp_70 = condition_spectrum(wn, pe + 0.70 * va, modality="diamond_atr")
    pred_ext = model.predict(sp_70)
    assert "REFUSED" in pred_ext.status
    assert pred_ext.certified_wt_pct is None

    # OOD material refusal (PDMS)
    sp_pdms = condition_spectrum(wn, _lorentz_curve(wn, [(1260, 0.8, 16), (1020, 0.9, 42), (798, 0.85, 26)]), modality="diamond_atr")
    pred_ood = model.predict(sp_pdms)
    assert pred_ood.certified_wt_pct is None

    # Industrial Process Gauges + material gating
    sp_epoxy = condition_spectrum(wn, _lorentz_curve(wn, [(1608, 0.60, 18), (1509, 0.95, 16), (1248, 0.75, 28), (1182, 0.60, 20), (915, 0.05, 14), (828, 0.65, 20)]), modality="diamond_atr")
    pg_ep = compute_industrial_process_gauges(sp_epoxy, material_family="Epoxy")
    ep_g = {g.gauge_id: g for g in pg_ep.all_gauges}["epoxy_oxirane_ratio"]
    assert ep_g.applicable is True
    assert ep_g.value is not None

    # Epoxy gauge must NOT fire on Polypropylene
    sp_pp = condition_spectrum(wn, pe, modality="diamond_atr")
    pg_pp = compute_industrial_process_gauges(sp_pp, material_family="Polypropylene")
    assert {g.gauge_id: g for g in pg_pp.all_gauges}["epoxy_oxirane_ratio"].applicable is False


# =============================================================================
# Destination V — Compositional Vibrational Fragment Elucidation (Quarantined)
# =============================================================================
def test_destination5_compositional_fragments_and_quarantine() -> None:
    wn = np.linspace(500.0, 4000.0, 1751)
    # Unseen Poly-Ester-Sulfone hybrid
    y_hyb = _lorentz_curve(
        wn,
        [(1724, 0.88, 22), (1592, 0.45, 18), (1492, 0.55, 18), (1316, 0.78, 24), (1245, 0.70, 28), (1152, 0.85, 24), (832, 0.52, 18)],
    )
    rep = infer_denovo_structure(wn, y_hyb)
    asm = rep.compositional_assembly
    assert asm is not None
    assert asm.epistemic_quarantine_tag == "DE_NOVO_HYPOTHESIS_ONLY"
    assert asm.explained_energy_fraction >= 0.85
    frag_ids = {f.fragment_id for f in asm.selected_fragments}
    assert any("sulfon" in fid for fid in frag_ids)
    assert "S" in asm.inferred_elements
    assert len(asm.peak_ledger) >= 5


# =============================================================================
# Destination VI — Unified C11/WASM Stage 5 + 60s Trainer + 4-Lang Codes
# =============================================================================
def test_destination6_stage5_c11_parity_60s_trainer_and_4lang_codes() -> None:
    # 1. Verify 4-language diagnostic codes completeness (empty dict == zero missing translations)
    missing = verify_4lang_completeness()
    assert missing == {}
    for lang in SUPPORTED_LANGUAGES:
        msg = render_diagnostic("OPT_FP_DEFRINGED", lang=lang, thickness_um=25.0, reduction_pct=91.5)
        assert isinstance(msg, str)
        assert "25.0" in msg

    # 2. Verify C11 == Python Stage 5 scoring across all 50 canonical archetypes
    repo_root = Path(__file__).resolve().parent.parent
    sys.path.insert(0, str(repo_root / "native"))
    import sync_stage5_to_wasm as sync_mod

    packed = sync_mod.pack_ontology_for_c11()
    assert packed["n_arch"] == len(build_spectroscopic_ontology()) == 69
    w, y = make_synthetic_spectrum([(2962, 0.25, 22), (1260, 0.65, 16), (1085, 0.85, 40), (1018, 0.95, 45), (798, 0.85, 28)])
    vm = ~((w >= 1900.0) & (w <= 2300.0))
    rc = c_stage5_score_archetypes(w, y, packed["arch_meta"], packed["band_lo"], packed["band_hi"], packed["band_min_h"], packed["band_weight"], valid_mask=vm, force_python=False)
    rp = c_stage5_score_archetypes(w, y, packed["arch_meta"], packed["band_lo"], packed["band_hi"], packed["band_min_h"], packed["band_weight"], valid_mask=vm, force_python=True)
    assert float(np.max(np.abs(rc["scores"] - rp["scores"]))) < 1e-12
    assert packed["species_ids"][rc["best_index"]] == "silicone_pdms"

    # 3. Verify 60s Plant Trainer + Sibling Collision + LocalLabPack v2.0 round-trip + v1.0 backward compat
    assert LAB_PACK_VERSION == "2.0"
    wn = np.linspace(500.0, 4000.0, 1401)
    y_mat = _lorentz_curve(wn, [(2242, 0.70, 18), (1735, 0.95, 22), (1250, 0.65, 28), (1035, 0.45, 24)])
    train_sp = [condition_spectrum(wn, y_mat * (1.0 + 0.02 * i), modality="diamond_atr") for i in range(3)]
    pack = LocalLabPack(lab_name="PlantA")
    tr = train_custom_material_60s(
        train_sp,
        species_id="plant_loctite_401",
        family_id="cyanoacrylate",
        name_en="Loctite 401 Plant Adhesive",
        name_vi="Keo Loctite 401 Nhà máy",
        lab_pack=pack,
    )
    assert tr.archetype.species_id == "plant_loctite_401"
    assert set(tr.diagnostic_messages.keys()) == set(SUPPORTED_LANGUAGES)
    pack.custom_archetypes.append(tr.archetype)
    assert len(pack.custom_archetypes) == 1

    # Sibling collision check on a PDMS-like custom material must flag silicone_pdms
    y_sil = _lorentz_curve(wn, [(2962, 0.25, 22), (1260, 0.70, 16), (1085, 0.85, 40), (1018, 0.95, 45), (798, 0.85, 28)])
    sp_sil = condition_spectrum(wn, y_sil, modality="diamond_atr")
    tr_sil = train_custom_material_60s(
        [sp_sil],
        species_id="plant_mystery_grease",
        family_id="silicone",
        name_en="Mystery Grease",
        name_vi="Mỡ bôi trơn chưa rõ",
    )
    cols = detect_sibling_collisions(tr_sil.archetype)
    assert any("silicone" in c.existing_species_id for c in cols)

    # LocalLabPack v2.0 round-trip & v1.0 legacy load
    d2 = lab_pack_to_dict(pack)
    p2 = lab_pack_from_dict(d2)
    assert len(p2.custom_archetypes) == 1
    legacy_v1 = {"pack_version": "1.0", "lab_name": "LegacySite", "custom_archetypes": []}
    p1 = lab_pack_from_dict(legacy_v1)
    assert p1.lab_name == "LegacySite"
    assert p1.golden_lots == {}

    # Studio HTML sync verification
    studio_txt = (repo_root / "web" / "spectra-axiom-studio.html").read_text(encoding="utf-8")
    assert '"archetype_count":69' in studio_txt
    assert '"family_count":43' in studio_txt
    assert "sa_stage5_score_archetypes" in studio_txt


# =============================================================================
# Destination VII — Plant Provenance & Split Section A / Section B 8D Report
# =============================================================================
def test_destination7_plant_provenance_and_split_8d_report() -> None:
    tax = build_default_plant_provenance_taxonomy()
    assert len(tax.rules) >= 8

    wn = np.linspace(500.0, 4000.0, 701)
    y = _lorentz_curve(wn, [(1260, 0.75, 16), (1020, 0.95, 40), (798, 0.85, 26)])
    xss = '<script>alert("xss")</script>'

    for lang in SUPPORTED_LANGUAGES:
        prov = evaluate_plant_provenance(
            verified_species_or_family="silicone_pdms",
            verified_tier="T4",
            tomography_class="OVERLAYER_SURFACE",
            taxonomy=tax,
            lang=lang,
        )
        assert prov.section_b_advisory_disclaimer
        assert len(prov.section_b_hypotheses) >= 1
        assert len(prov.section_b_hypotheses[0].verification_checklist) >= 1
        step0 = prov.section_b_hypotheses[0].verification_checklist[0]
        assert all(k in step0 for k in ("station", "action", "confirm_criterion", "falsify_criterion"))

        payload = {
            "filename": f"part_{xss}.0",
            "level1": {"modality": "diamond_atr", "wavenumber_range_cm1": [500.0, 4000.0], "sigma_noise": 0.002},
            "decision": {
                "decision_level": "LEVEL_3_SPECIES",
                "level3_material": "PDMS Silicone",
                "level3_material_vi": "Silicone PDMS",
                "components": [],
                "residual": {"explained_r2": 0.98, "disposition": "UNKNOWN_CONTAMINANT"},
                "forensics": {"quality_grade": "EXCELLENT", "raw_snr": 60.0, "warnings": []},
                "axioms": {"de_novo_family": "silicone_pdms", "de_novo_family_vi": "Silicone", "de_novo_explanation": "OK"},
            },
            "plot": {"wn": wn.tolist(), "obs": y.tolist(), "fit": y.tolist(), "residual": [0.0] * wn.size},
            "plant_provenance": prov.to_dict(),
        }
        meta = Report8DMetadata(case_id="NS7-01", part_name="LensHousing", lot_number="L2026", lang=lang)
        html = generate_8d_report_html(mode="single", payload=payload, meta=meta, lang=lang)
        assert f'<html lang="{lang}">' in html
        assert "Content-Security-Policy" in html
        assert "<script>alert" not in html
        assert prov.section_b_hypotheses[0].title in html
