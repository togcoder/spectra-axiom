"""Unit tests for Spectra-Axiom v0.3 (Stage 1 -> Stage 2 -> Stage 2.5 Axioms -> Stage 3 Shift-Elastic NNLS -> Stage 4 Conformal & GUI)."""

from __future__ import annotations

import base64
import json
from pathlib import Path
import threading
import urllib.request

import numpy as np

from spectra_axiom.axioms import evaluate_spectroscopic_axioms
from spectra_axiom.cli import make_synthetic_spectrum
from spectra_axiom.opus_io import condition_spectrum, load_opus_file, transmittance_to_absorbance
from spectra_axiom.rules_l1 import evaluate_level1_rules
from spectra_axiom.unmix import (
    ConformalCalibrator,
    analyze_spectrum_full,
    build_default_physics_basis,
    load_basis_json,
    save_basis_json,
)


def test_transmittance_percent_and_fraction_match() -> None:
    t_frac = np.array([0.95, 0.50, 0.10, 0.85, 0.99])
    t_pct = t_frac * 100.0
    ab_frac, unit_frac = transmittance_to_absorbance(t_frac)
    ab_pct, unit_pct = transmittance_to_absorbance(t_pct)

    assert unit_frac == "TR_FRACTION"
    assert unit_pct == "TR_PERCENT"
    assert np.allclose(ab_frac, ab_pct, atol=1e-12)


def test_descending_wavenumbers_sorted_and_co2_mask_preserves_isocyanate() -> None:
    wn, y = make_synthetic_spectrum(
        peaks=[
            (2350.0, 0.50, 25.0),  # CO2 artifact
            (2270.0, 0.22, 20.0),  # Free isocyanate
        ],
        wn_min=500.0,
        wn_max=4000.0,
        seed=11,
    )
    assert wn[0] > wn[-1]

    spec = condition_spectrum(wn, y, modality="transmission")
    assert np.all(np.diff(spec.wavenumbers) > 0)
    co2_idx = int(np.argmin(np.abs(spec.wavenumbers - 2350.0)))
    nco_idx = int(np.argmin(np.abs(spec.wavenumbers - 2270.0)))
    assert not spec.valid_mask[co2_idx]
    assert spec.valid_mask[nco_idx]

    report = evaluate_level1_rules(spec)
    by_id = {f.group_id: f for f in report.findings}
    assert by_id["isocyanate_nco"].status == "PRESENT"
    assert not by_id["isocyanate_nco"].truncated_verification


def test_diamond_atr_masks_nitrile_as_unobservable() -> None:
    wn, y = make_synthetic_spectrum(peaks=[(2230.0, 0.20, 18.0)], seed=12)
    spec_atr = condition_spectrum(wn, y, modality="diamond_atr")
    report_atr = evaluate_level1_rules(spec_atr)
    by_id = {f.group_id: f for f in report_atr.findings}
    assert by_id["nitrile_cn"].status == "MASKED_UNOBSERVABLE"
    assert by_id["nitrile_cn"].truncated_verification


def test_mct_detector_cutoff_triggers_truncated_verification_on_caco3() -> None:
    wn, y = make_synthetic_spectrum(
        peaks=[
            (1435.0, 0.28, 70.0),
            (1260.0, 0.22, 14.0),
            (1080.0, 0.32, 50.0),
            (875.0, 0.15, 14.0),
            (800.0, 0.25, 25.0),
        ],
        wn_min=750.0,
        seed=13,
    )
    spec = condition_spectrum(wn, y, modality="micro_mct")
    report = evaluate_level1_rules(spec)
    by_id = {f.group_id: f for f in report.findings}

    assert by_id["siloxane_pdms"].status == "PRESENT"
    assert by_id["silicate_inorganic"].status == "ABSENT"  # Vetoed by sharp 1260 cm^-1 Si-CH3
    assert by_id["carbonate_caco3"].status == "PROBABLE_TRUNCATED"
    assert by_id["carbonate_caco3"].truncated_verification
    assert by_id["carbonate_caco3"].confidence <= 0.65


def test_cured_epoxy_detected_and_flat_noise_has_no_false_positives() -> None:
    wn, y_epoxy = make_synthetic_spectrum(
        peaks=[
            (3380.0, 0.14, 200.0),
            (2925.0, 0.16, 40.0),
            (1608.0, 0.12, 18.0),
            (1509.0, 0.24, 18.0),
            (1455.0, 0.09, 24.0),
            (1245.0, 0.22, 30.0),
            (1035.0, 0.15, 22.0),
        ],
        seed=14,
    )
    rep_epoxy = evaluate_level1_rules(condition_spectrum(wn, y_epoxy, modality="diamond_atr"))
    by_id = {f.group_id: f for f in rep_epoxy.findings}
    assert by_id["cured_epoxy_ether"].status == "PRESENT"
    assert by_id["aromatic_ring"].status == "PRESENT"
    assert by_id["aliphatic_ch"].status == "PRESENT"
    assert by_id["siloxane_pdms"].status == "ABSENT"

    wn_n, y_noise = make_synthetic_spectrum(peaks=[], noise_sigma=0.002, seed=15)
    rep_noise = evaluate_level1_rules(condition_spectrum(wn_n, y_noise, modality="transmission"))
    assert len(rep_noise.present_groups) == 0


def test_weak_paraffin_detected_and_silicate_separated_from_silicone() -> None:
    wn, y_wax = make_synthetic_spectrum(
        peaks=[(2918.0, 0.025, 20.0), (2850.0, 0.017, 14.0), (1464.0, 0.006, 20.0)],
        noise_sigma=0.0001,
        seed=16,
    )
    rep_wax = evaluate_level1_rules(condition_spectrum(wn, y_wax, modality="transmission"))
    by_id_wax = {f.group_id: f for f in rep_wax.findings}
    assert by_id_wax["aliphatic_ch"].status == "PRESENT"
    assert by_id_wax["siloxane_pdms"].status == "ABSENT"

    wn_s, y_si = make_synthetic_spectrum(
        peaks=[(1095.0, 0.40, 95.0), (805.0, 0.05, 50.0)],
        noise_sigma=0.0005,
        seed=17,
    )
    rep_si = evaluate_level1_rules(condition_spectrum(wn_s, y_si, modality="transmission"))
    by_id_si = {f.group_id: f for f in rep_si.findings}
    assert by_id_si["silicate_inorganic"].status == "PRESENT"
    assert by_id_si["siloxane_pdms"].status == "ABSENT"


def test_jcamp_dx_saved_with_dot0_extension(tmp_path: Path) -> None:
    jdx = tmp_path / "sample_pbt.0"
    wn = np.linspace(650.0, 4000.0, 100)
    y = 0.01 + 0.5 * np.exp(-0.5 * ((wn - 1720.0) / 18.0) ** 2) + 0.4 * np.exp(-0.5 * ((wn - 1260.0) / 22.0) ** 2)
    lines = [
        "##TITLE=Synthetic PBT",
        "##JCAMP-DX=5.01",
        "##YUNITS=ABSORBANCE",
        "##FIRSTX=650.0",
        "##LASTX=4000.0",
        "##XFACTOR=1.0",
        "##YFACTOR=1.0",
        "##XYDATA=(X++(Y..Y))",
    ]
    for i in range(0, len(wn), 5):
        vals = " ".join(f"{v:.6f}" for v in y[i : i + 5])
        lines.append(f"{wn[i]:.3f} {vals}")
    lines.append("##END=")
    jdx.write_text("\n".join(lines), encoding="latin-1")

    spec = load_opus_file(jdx, modality="auto")
    assert spec.metadata["reader"] == "jcamp_dx"
    assert spec.min_wn >= 650.0
    rep = evaluate_level1_rules(spec)
    by_id = {f.group_id: f for f in rep.findings}
    assert by_id["ester_carbonyl"].status == "PRESENT"


def test_stage25_axioms_sga_cure_wax_oxidation_and_metal_stearate() -> None:
    # 1. Uncured SGA Methacrylate Monomer (1638 + 1298 + 814 + 1720 C=O)
    wn_u, y_u = make_synthetic_spectrum(
        peaks=[
            (2954.0, 0.30, 34.0), (2922.0, 0.25, 24.0), (1720.0, 0.95, 24.0),
            (1638.0, 0.26, 15.0), (1450.0, 0.22, 22.0), (1298.0, 0.52, 18.0),
            (1160.0, 0.78, 36.0), (814.0, 0.14, 12.0),
        ],
        wn_min=650.0,
        seed=31,
    )
    sp_u = condition_spectrum(wn_u, y_u, modality="micro_mct")
    ax_u = evaluate_spectroscopic_axioms(sp_u, evaluate_level1_rules(sp_u))
    assert ax_u.methacrylate_cure_state == "UNCURED_MONOMER"
    assert ax_u.estimated_cure_conversion_pct is not None and ax_u.estimated_cure_conversion_pct < 35.0
    assert not ax_u.surface_wax_bloom

    # 2. Cured Urethane-Modified SGA (amide 1640 persists, but 1298 & 814 vanish and C=O blue-shifts to 1730)
    wn_c, y_c = make_synthetic_spectrum(
        peaks=[
            (2954.0, 0.32, 34.0), (2922.0, 0.28, 24.0), (1730.0, 0.95, 24.0),
            (1640.0, 0.20, 12.0), (1450.0, 0.22, 22.0), (1158.0, 0.80, 38.0),
        ],
        wn_min=650.0,
        seed=32,
    )
    sp_c = condition_spectrum(wn_c, y_c, modality="micro_mct")
    ax_c = evaluate_spectroscopic_axioms(sp_c, evaluate_level1_rules(sp_c))
    assert ax_c.methacrylate_cure_state == "CURED_ACRYLATE"
    assert ax_c.estimated_cure_conversion_pct is not None and ax_c.estimated_cure_conversion_pct >= 95.0

    # 3. Surface Paraffin Wax Bloom (sharp 2850 cm^-1 sym-CH2 + strong 2918 cm^-1 on cured ester)
    wn_w, y_w = make_synthetic_spectrum(
        peaks=[
            (2954.0, 0.30, 34.0), (2918.0, 0.65, 24.0), (2850.0, 0.36, 10.0),
            (1730.0, 0.90, 24.0), (1462.0, 0.25, 18.0), (1158.0, 0.65, 36.0),
        ],
        wn_min=650.0,
        seed=33,
    )
    sp_w = condition_spectrum(wn_w, y_w, modality="micro_mct")
    ax_w = evaluate_spectroscopic_axioms(sp_w, evaluate_level1_rules(sp_w))
    assert ax_w.surface_wax_bloom

    # 4. Hydrocarbon Oxidation Alert (broad 1714 cm^-1 FWHM=75 + broad 3420 O-H + C-H)
    wn_o, y_o = make_synthetic_spectrum(
        peaks=[(3420.0, 0.55, 260.0), (2924.0, 0.80, 36.0), (2854.0, 0.45, 26.0), (1714.0, 0.65, 78.0), (1450.0, 0.30, 28.0)],
        wn_min=650.0,
        seed=34,
    )
    sp_o = condition_spectrum(wn_o, y_o, modality="micro_mct")
    ax_o = evaluate_spectroscopic_axioms(sp_o, evaluate_level1_rules(sp_o))
    assert ax_o.oxidation_alert
    assert "Oxidized" in ax_o.de_novo_family

    # 5. Metal Carboxylate Salt (Copper Stearate: sharp 1584 cm^-1 COO- + crystalline CH2/720 rock, no C=O)
    wn_m, y_m = make_synthetic_spectrum(
        peaks=[(2918.0, 0.85, 22.0), (2850.0, 0.60, 14.0), (1584.0, 0.95, 16.0), (1464.0, 0.30, 18.0), (722.0, 0.24, 14.0)],
        wn_min=650.0,
        seed=35,
    )
    sp_m = condition_spectrum(wn_m, y_m, modality="micro_mct")
    ax_m = evaluate_spectroscopic_axioms(sp_m, evaluate_level1_rules(sp_m))
    assert ax_m.carbonyl_class == "METAL_CARBOXYLATE_SALT"
    assert "Metallic Fatty-Acid Salt" in ax_m.de_novo_family


def test_stage3_shift_elastic_peak_pursuit_and_conformal_calibrator(tmp_path: Path) -> None:
    # Synthetic 2-component shifted composite: PP (shifted +4 cm^-1) + Silicate filler
    wn, y = make_synthetic_spectrum(
        peaks=[
            (2958.0, 0.55, 45.0),
            (2922.0, 0.48, 28.0),
            (2842.0, 0.25, 20.0),
            (1460.0, 0.20, 22.0),
            (1380.0, 0.22, 14.0),
            (1020.0, 0.60, 82.0),
            (672.0, 0.16, 20.0),
        ],
        wn_min=650.0,
        seed=21,
    )
    spec = condition_spectrum(wn, y, modality="micro_mct")
    basis = build_default_physics_basis()
    basis_path = tmp_path / "qc_basis.json"
    save_basis_json(basis, basis_path)
    reloaded = load_basis_json(basis_path)
    assert len(reloaded) == len(basis)

    cal = ConformalCalibrator(calibration_scores=[0.04, 0.08, 0.12, 0.18, 0.25], alpha=0.10)
    assert cal.quantile_threshold == 0.25
    assert cal.p_value(0.05) > cal.p_value(0.50)

    _, dec_match = analyze_spectrum_full(
        spec, basis=reloaded, calibrator=cal, bom_expected_slots=["polyolefin", "silicate_mineral"]
    )
    found_slots = {c.slot_id for c in dec_match.components}
    assert "polyolefin" in found_slots
    assert "silicate_mineral" in found_slots
    assert dec_match.residual.explained_r2 >= 0.90
    assert not dec_match.residual.open_set_flag
    assert dec_match.bom_status == "BOM_CONSISTENT"
    assert dec_match.conformal_p_value is not None

    _, dec_mismatch = analyze_spectrum_full(
        spec, basis=reloaded, bom_expected_slots=["polycarbonate"]
    )
    assert dec_mismatch.bom_status == "BOM_UNEXPECTED_MATERIAL"


def test_stage4_open_set_aqueous_contaminant_and_physics_gates() -> None:
    # Aqueous moisture spectrum (broad O-H 3360 + H-O-H 1640 cm^-1) must gate out Al(OH)3 & PA6
    wn, y = make_synthetic_spectrum(
        peaks=[(3360.0, 0.80, 320.0), (1640.0, 0.35, 75.0)],
        wn_min=650.0,
        seed=22,
    )
    spec = condition_spectrum(wn, y, modality="micro_mct")
    _, dec = analyze_spectrum_full(spec)
    assert dec.residual.open_set_flag
    assert dec.residual.disposition == "AQUEOUS_MOISTURE"
    assert dec.decision_level == "OPEN_SET_ALERT"
    assert "alumina_hydroxide" in dec.gated_out_slots
    assert "polyamide" in dec.gated_out_slots


def test_gui_app_v04_endpoints_and_local_basis_purity_auditor() -> None:
    from spectra_axiom.gui_app import create_server

    server = create_server(port=0)
    port = server.server_address[1]
    t = threading.Thread(target=server.serve_forever, daemon=True)
    t.start()
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/", timeout=5) as r:
            assert r.status == 200
            body = r.read()
            assert b"Spectra-Axiom" in body
            assert b"v1.0" in body
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/demo", timeout=10) as r:
            assert r.status == 200
            items = json.loads(r.read().decode("utf-8"))
            assert len(items) == 3
            assert items[0]["decision"]["residual"]["explained_r2"] >= 0.85
            assert items[0]["decision"]["forensics"]["quality_grade"] == "PASS"
            assert items[0]["decision"]["expert_protocol"] is not None
            assert items[0]["decision"]["expert_protocol"]["verdict_tier"].startswith("T")
            assert any("Talc" in s for s in items[0]["decision"]["microstructure"]["mineral_oh_signatures"])
            assert any("617" in s or "PVC" in s for s in items[1]["decision"]["microstructure"]["far_ir_signatures"])
            assert items[2]["decision"]["axioms"]["methacrylate_cure_state"] == "UNCURED_MONOMER"
            assert items[2]["decision"]["axioms"]["de_novo_family_vi"]
            assert len(items[0]["plot"]["wn"]) > 50

        # Test 1-click Local Basis Builder with Purity Audit
        jdx_text = "\n".join([
            "##TITLE=Ref_PMMA",
            "##JCAMP-DX=5.01",
            "##YUNITS=ABSORBANCE",
            "##FIRSTX=650.0",
            "##LASTX=3700.0",
            "##XFACTOR=1.0",
            "##YFACTOR=1.0",
            "##XYDATA=(X++(Y..Y))",
            "650.0 0.01 0.02 0.05 0.02 0.01",
            "1730.0 0.95 0.50 0.10 0.02 0.01",
            "3700.0 0.01",
            "##END=",
        ])
        req_body = json.dumps({
            "files": [{"filename": "A1-26_PMMA.0", "content_b64": base64.b64encode(jdx_text.encode("latin-1")).decode("ascii")}]
        }).encode("utf-8")
        req = urllib.request.Request(
            f"http://127.0.0.1:{port}/api/build_basis",
            data=req_body,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=10) as r:
            assert r.status == 200
            built = json.loads(r.read().decode("utf-8"))
            assert built["ok"] is True
            assert built["count"] == 1
            assert built["basis_json"]["version"] in ("1.0.0", "1.1.0", "4.0.0", "4.1.0", "4.2.0")
            assert built["basis_json"]["atoms"][0]["slot_id"] == "acrylic"
            assert len(built["purity_audit"]) == 1
            assert built["purity_audit"][0]["status"] == "CLEAN"
    finally:
        server.shutdown()
        server.server_close()


def test_v04_forensics_saturation_co2_flatline_and_basis_purity_audit() -> None:
    from spectra_axiom.forensics import audit_basis_candidate, evaluate_measurement_forensics

    # Synthetic doped PMMA (contains aromatic styrene 700 + 1495 cm^-1) + optical saturation + straight-line CO2
    wn, y = make_synthetic_spectrum(
        peaks=[
            (2952.0, 0.45, 36.0),
            (1730.0, 2.15, 28.0),  # Saturated > 1.80
            (1495.0, 0.72, 16.0),  # Unexpected styrene ring
            (1148.0, 1.40, 38.0),
            (700.0, 0.85, 16.0),   # Unexpected monosubstituted phenyl
        ],
        wn_min=650.0,
        seed=41,
    )
    # Draw exact straight line across CO2 window 2300-2380 cm^-1
    m_co2 = (wn >= 2300.0) & (wn <= 2380.0)
    idx_co2 = np.where(m_co2)[0]
    y[idx_co2] = np.linspace(y[idx_co2[0]], y[idx_co2[-1]], idx_co2.size)

    spec = condition_spectrum(wn, y, modality="micro_mct")
    fr = evaluate_measurement_forensics(spec)
    assert fr.optical_saturation is True
    assert fr.straight_line_co2_edited is True
    assert fr.quality_grade == "SATURATED_OR_CORRUPTED"

    l1 = evaluate_level1_rules(spec)
    ax = evaluate_spectroscopic_axioms(spec, l1)
    audit = audit_basis_candidate("A1-25_PMMA_doped.0", "acrylic", spec, l1, ax, fr)
    assert audit.status == "REJECT_RECOMMENDED"
    assert len(audit.issues) >= 2


def test_v04_full_spectrum_far_ir_mineral_oh_microstructure_and_bilingual_labels() -> None:
    from spectra_axiom.nomenclature import resolve_plain_label

    # Synthetic Far-IR PVC (617 cm^-1 C-Cl) + Talc (3676 cm^-1 Mg-OH) + PP isotacticity peaks
    wn_pvc, y_pvc = make_synthetic_spectrum(
        peaks=[
            (3676.0, 0.16, 14.0),  # Talc Mg-OH
            (2914.0, 0.42, 30.0),
            (1428.0, 0.65, 24.0),
            (1254.0, 0.80, 26.0),
            (1020.0, 0.55, 65.0),
            (690.0, 0.40, 24.0),
            (617.0, 0.62, 22.0),   # Far-IR C-Cl
        ],
        wn_min=500.0,
        seed=42,
    )
    spec_pvc = condition_spectrum(wn_pvc, y_pvc, modality="diamond_atr")
    _, dec = analyze_spectrum_full(spec_pvc)
    assert dec.forensics is not None and dec.forensics.far_ir_available is True
    assert dec.microstructure is not None
    assert any("C–Cl" in s or "PVC" in s for s in dec.microstructure.far_ir_signatures)
    assert any("Talc" in s for s in dec.microstructure.mineral_oh_signatures)
    assert len(dec.microstructure.second_deriv_shoulders_cm1) >= 1

    # Bilingual nomenclature check
    p_caco3 = resolve_plain_label("Calcium Carbonate (CaCO3)", "carbonate_caco3")
    assert "Bột đá vôi" in p_caco3["vi_name"]
    p_flux = resolve_plain_label("Resin Carboxylic Acid / Rosin Flux")
    assert "Nhựa thông" in p_flux["vi_name"]
    p_soap = resolve_plain_label("Metallic Fatty-Acid Salt (Metal Stearate / Soap)")
    assert "Xà phòng kim loại" in p_soap["vi_name"]


def test_v05_ge_atr_unlocks_nitrile_and_harrick_conversion() -> None:
    from spectra_axiom.opus_io import convert_atr_to_transmission_equiv

    wn, y = make_synthetic_spectrum(
        peaks=[(2237.0, 0.24, 14.0), (1494.0, 0.30, 16.0), (966.0, 0.25, 18.0), (700.0, 0.60, 16.0)],
        wn_min=600.0,
        seed=51,
    )
    rep_di = evaluate_level1_rules(condition_spectrum(wn, y, modality="diamond_atr"))
    rep_ge = evaluate_level1_rules(condition_spectrum(wn, y, modality="ge_atr"))
    assert {f.group_id: f.status for f in rep_di.findings}["nitrile_cn"] == "MASKED_UNOBSERVABLE"
    assert {f.group_id: f.status for f in rep_ge.findings}["nitrile_cn"] == "PRESENT"

    # Harrick ATR -> Transmission multiplies by nu/1000 (boosting high-wn relative to low-wn)
    grid = np.array([1000.0, 2000.0, 3000.0])
    y_flat = np.array([1.0, 1.0, 1.0])
    y_tr = convert_atr_to_transmission_equiv(grid, y_flat, "diamond_atr")
    assert y_tr[2] > y_tr[1] > y_tr[0]


def test_v05_adversarial_interceptors_noise_wv_ghost_kk_and_ir_inactive() -> None:
    # 1. Moderate noise (SNR ~ 20): auto-denoised, no false negative-artifact corruption
    wn, y_pp = make_synthetic_spectrum(
        peaks=[(2954.0, 0.65, 40.0), (2918.0, 0.58, 28.0), (1456.0, 0.24, 22.0), (1376.0, 0.28, 14.0)],
        wn_min=650.0,
        noise_sigma=0.032,
        baseline_slope=0.01,
        seed=52,
    )
    sp_n20 = condition_spectrum(wn, y_pp, modality="diamond_atr")
    _, dec_n20 = analyze_spectrum_full(sp_n20)
    assert sp_n20.denoised_applied is True
    assert dec_n20.forensics is not None
    assert dec_n20.forensics.negative_artifact is False
    assert dec_n20.forensics.low_snr_unreliable is False

    # 2. Extreme noise (SNR < 10): hard abstention gate with zero hallucinated components
    wn_lo, y_lo = make_synthetic_spectrum(
        peaks=[(2954.0, 0.40, 40.0), (1456.0, 0.15, 22.0)],
        wn_min=650.0,
        noise_sigma=0.075,
        baseline_slope=0.0,
        seed=53,
    )
    sp_n6 = condition_spectrum(wn_lo, y_lo, modality="diamond_atr")
    _, dec_n6 = analyze_spectrum_full(sp_n6)
    assert dec_n6.forensics is not None and dec_n6.forensics.low_snr_unreliable is True
    assert dec_n6.level3_material is None
    assert len(dec_n6.components) == 0

    # 3. Flat IR-inactive metal / no-contact spectrum
    wn_f, y_f = make_synthetic_spectrum(peaks=[], wn_min=650.0, noise_sigma=0.001, baseline_slope=0.0, seed=54)
    sp_f = condition_spectrum(wn_f, y_f - np.mean(y_f), modality="diamond_atr")
    _, dec_f = analyze_spectrum_full(sp_f)
    assert dec_f.forensics is not None and dec_f.forensics.ir_inactive_suspect is True
    assert dec_f.forensics.quality_grade == "IR_INACTIVE_SUSPECT"
    assert len(dec_f.components) == 0
    assert "SEM-EDS" in dec_f.forensics.recommended_crystal

    # 4. Dirty ATR background negative silicone ghost peak at 1020 cm^-1
    wn_g, y_g = make_synthetic_spectrum(
        peaks=[(2918.0, 0.60, 26.0), (2850.0, 0.45, 16.0), (1464.0, 0.25, 18.0)],
        wn_min=650.0,
        noise_sigma=0.001,
        baseline_slope=0.0,
        seed=55,
    )
    y_g = y_g - 0.03 - 0.24 * np.exp(-0.5 * ((wn_g - 1020.0) / 16.0) ** 2)
    sp_g = condition_spectrum(wn_g, y_g, modality="diamond_atr")
    _, dec_g = analyze_spectrum_full(sp_g)
    assert dec_g.forensics is not None and len(dec_g.forensics.negative_ghost_peaks_cm1) >= 1
    assert dec_g.forensics.quality_grade == "SATURATED_OR_CORRUPTED"

    # 5. Kramers-Kronig derivative-like dispersion on Diamond ATR recommends Ge ATR
    wn_k, y_k = make_synthetic_spectrum(
        peaks=[(1720.0, 0.60, 28.0), (1150.0, 0.45, 34.0)],
        wn_min=650.0,
        noise_sigma=0.001,
        baseline_slope=0.0,
        seed=56,
    )
    y_k = y_k - 0.03 - 0.16 * np.exp(-0.5 * ((wn_k - 1765.0) / 14.0) ** 2)
    sp_k = condition_spectrum(wn_k, y_k, modality="diamond_atr")
    _, dec_k = analyze_spectrum_full(sp_k)
    assert dec_k.forensics is not None and dec_k.forensics.dispersive_distortion is True
    assert "Germanium" in dec_k.forensics.recommended_crystal

    # 6. Atmospheric water-vapor rovibrational comb detection & suppression
    wn_w, y_w = make_synthetic_spectrum(
        peaks=[(2918.0, 0.45, 28.0), (2850.0, 0.30, 18.0), (1464.0, 0.18, 20.0)],
        wn_min=650.0,
        noise_sigma=0.0005,
        baseline_slope=0.0,
        seed=57,
    )
    for w_spike in np.linspace(1420.0, 1840.0, 18):
        y_w += 0.018 * np.exp(-0.5 * ((wn_w - w_spike) / 2.2) ** 2)
    sp_w = condition_spectrum(wn_w, y_w, modality="diamond_atr")
    assert sp_w.water_vapor_detected is True
    assert sp_w.water_vapor_suppressed is True


def test_v05_lab_tools_subtraction_comparison_ge_di_and_folder_matcher(tmp_path: Path) -> None:
    from spectra_axiom.gui_app import create_server
    from spectra_axiom.lab_tools import compare_spectra, search_local_folder, subtract_reference_spectrum

    # 1. Glue subtraction: 85% Methacrylate glue + 15% trace Silicone PDMS -> subtracting glue recovers Silicone
    glue_peaks = [(2954.0, 0.40, 34.0), (1730.0, 0.90, 26.0), (1450.0, 0.25, 22.0), (1158.0, 0.75, 38.0)]
    sil_peaks = [(2962.0, 0.08, 22.0), (1260.0, 0.26, 12.0), (1080.0, 0.34, 44.0), (1020.0, 0.36, 40.0), (800.0, 0.28, 22.0)]
    wn, y_glue = make_synthetic_spectrum(glue_peaks, wn_min=650.0, noise_sigma=0.001, baseline_slope=0.01, seed=61)
    _, y_mix = make_synthetic_spectrum(glue_peaks + sil_peaks, wn_min=650.0, noise_sigma=0.001, baseline_slope=0.01, seed=62)

    sp_glue = condition_spectrum(wn, y_glue, modality="diamond_atr")
    sp_mix = condition_spectrum(wn, y_mix, modality="diamond_atr")
    res_spec, sub_rep = subtract_reference_spectrum(sp_mix, sp_glue)
    assert sub_rep.optimal_alpha > 0.5
    assert sub_rep.removed_variance_pct > 50.0
    assert not sub_rep.over_subtraction_warning
    res_l1, _ = analyze_spectrum_full(res_spec)
    assert {f.group_id: f.status for f in res_l1.findings}["siloxane_pdms"] == "PRESENT"

    # 2. A vs B Batch Drift + Dual-Crystal Ge vs Di Depth Profiling
    wn_u, y_uncured = make_synthetic_spectrum(
        glue_peaks + [(1638.0, 0.26, 14.0), (1298.0, 0.48, 18.0), (814.0, 0.14, 12.0)],
        wn_min=650.0,
        noise_sigma=0.001,
        seed=63,
    )
    sp_uncured = condition_spectrum(wn_u, y_uncured, modality="diamond_atr")
    cmp_drift = compare_spectra(sp_glue, sp_uncured, label_a="Cured_SGA", label_b="Uncured_SGA")
    assert len(cmp_drift.process_drift_notes) >= 1
    assert cmp_drift.verdict in ("BATCH_DRIFT_WARNING", "SIMILAR_FAMILY_DIFFERENT_FORMULA")

    sp_ge = condition_spectrum(wn, y_mix, modality="ge_atr")
    cmp_depth = compare_spectra(sp_ge, sp_glue, label_a="Surface_Ge", label_b="Bulk_Di")
    assert cmp_depth.dual_crystal_mode is True
    assert cmp_depth.verdict == "DUAL_CRYSTAL_DEPTH_PROFILE"

    # 3. Offline Company Folder Matcher + GUI /api/subtract, /api/compare, /api/search_folder
    def write_jdx(path: Path, title: str, wn_arr: np.ndarray, y_arr: np.ndarray) -> str:
        # Sort ascending and subsample for compact JCAMP-DX test files
        idx = np.argsort(wn_arr)[::10]
        w_sub, y_sub = wn_arr[idx], y_arr[idx]
        lines = [
            f"##TITLE={title}",
            "##JCAMP-DX=5.01",
            "##YUNITS=ABSORBANCE",
            f"##FIRSTX={w_sub[0]:.2f}",
            f"##LASTX={w_sub[-1]:.2f}",
            "##XFACTOR=1.0",
            "##YFACTOR=1.0",
            "##XYDATA=(X++(Y..Y))",
        ]
        for i in range(0, len(w_sub), 5):
            vals = " ".join(f"{v:.5f}" for v in y_sub[i : i + 5])
            lines.append(f"{w_sub[i]:.2f} {vals}")
        lines.append("##END=")
        txt = "\n".join(lines)
        path.write_text(txt, encoding="latin-1")
        return txt

    std_dir = tmp_path / "company_stds"
    std_dir.mkdir()
    txt_glue = write_jdx(std_dir / "F04-01_Glue_Std.0", "Glue_Std", wn, y_glue)
    txt_mix = write_jdx(tmp_path / "Query_Mix.0", "Query_Mix", wn, y_mix)
    _, y_pp = make_synthetic_spectrum([(2954.0, 0.7, 40.0), (2918.0, 0.6, 26.0), (1456.0, 0.3, 22.0), (1376.0, 0.3, 14.0)], wn_min=650.0, seed=64)
    write_jdx(std_dir / "A1-02_PP_Std.0", "PP_Std", wn, y_pp)

    hits = search_local_folder(load_opus_file(std_dir / "F04-01_Glue_Std.0"), std_dir, top_k=2)
    assert len(hits) == 2
    assert hits[0].filename == "F04-01_Glue_Std.0"
    assert hits[0].hybrid_score >= 0.98

    # Test new v0.5 GUI endpoints live
    server = create_server(port=0)
    port = server.server_address[1]
    t = threading.Thread(target=server.serve_forever, daemon=True)
    t.start()
    try:
        b64_mix = base64.b64encode(txt_mix.encode("latin-1")).decode("ascii")
        b64_glue = base64.b64encode(txt_glue.encode("latin-1")).decode("ascii")

        # /api/subtract
        req_sub = urllib.request.Request(
            f"http://127.0.0.1:{port}/api/subtract",
            data=json.dumps({
                "sample": {"filename": "Query_Mix.0", "content_b64": b64_mix},
                "reference": {"filename": "F04-01_Glue_Std.0", "content_b64": b64_glue},
            }).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req_sub, timeout=10) as r:
            assert r.status == 200
            out_sub = json.loads(r.read().decode("utf-8"))
            assert out_sub["subtraction"]["optimal_alpha"] > 0.3
            assert "decision" in out_sub["residual_analysis"]

        # /api/compare
        req_cmp = urllib.request.Request(
            f"http://127.0.0.1:{port}/api/compare",
            data=json.dumps({
                "sample_a": {"filename": "Query_Mix.0", "content_b64": b64_mix},
                "sample_b": {"filename": "F04-01_Glue_Std.0", "content_b64": b64_glue},
                "modality_a": "ge_atr",
                "modality_b": "diamond_atr",
            }).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req_cmp, timeout=10) as r:
            assert r.status == 200
            out_cmp = json.loads(r.read().decode("utf-8"))
            assert out_cmp["dual_crystal_mode"] is True
            assert out_cmp["verdict"] == "DUAL_CRYSTAL_DEPTH_PROFILE"

        # /api/search_folder
        req_fld = urllib.request.Request(
            f"http://127.0.0.1:{port}/api/search_folder",
            data=json.dumps({
                "query": {"filename": "F04-01_Glue_Std.0", "content_b64": b64_glue},
                "folder_path": str(std_dir),
                "top_k": 5,
            }).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req_fld, timeout=10) as r:
            assert r.status == 200
            out_fld = json.loads(r.read().decode("utf-8"))
            assert out_fld["ok"] is True
            assert out_fld["hits"][0]["filename"] == "F04-01_Glue_Std.0"
    finally:
        server.shutdown()
        server.server_close()


def test_v06_kramers_kronig_dispersion_recovery_and_clean_guard() -> None:
    from scipy.signal import hilbert
    from spectra_axiom.frontier_physics import recover_kramers_kronig_dispersion

    # Clean polycarbonate-like spectrum with sharp C=O at 1776 cm^-1
    wn, y = make_synthetic_spectrum(
        peaks=[
            (2968.0, 0.25, 36.0),
            (1776.0, 0.92, 22.0),
            (1505.0, 0.70, 18.0),
            (1230.0, 0.85, 36.0),
            (1162.0, 0.65, 24.0),
            (1014.0, 0.45, 22.0),
            (830.0, 0.40, 18.0),
        ],
        wn_min=650.0,
        noise_sigma=0.001,
        baseline_slope=0.02,
        seed=601,
    )
    clean_spec = condition_spectrum(wn, y, modality="diamond_atr")

    # Safety guard: clean spectrum must NOT be rotated automatically
    _, clean_rep = recover_kramers_kronig_dispersion(clean_spec)
    assert clean_rep.applied is False
    assert clean_rep.optimal_phase_deg == 0.0

    # Apply forward Kramers-Kronig dispersion mixing (+35 deg and -30 deg)
    y0 = clean_spec.corrected.copy()
    pad = min(256, max(32, y0.size // 4))
    h_y = np.imag(hilbert(np.pad(y0, pad, mode="reflect"))[pad : pad + y0.size])

    for phi_true in (35.0, -30.0):
        rad = np.deg2rad(phi_true)
        y_disp = np.cos(rad) * y0 - np.sin(rad) * h_y
        disp_spec = condition_spectrum(clean_spec.wavenumbers, y_disp, modality="diamond_atr")
        rec_spec, rep = recover_kramers_kronig_dispersion(disp_spec)
        assert rep.applied is True
        assert abs(rep.optimal_phase_deg - phi_true) <= 2.5
        assert rep.negative_dip_reduction_pct >= 90.0

        m = clean_spec.valid_mask
        a = np.maximum(clean_spec.corrected[m], 0.0)
        b = np.maximum(rec_spec.corrected[m], 0.0)
        cos_after = float(np.dot(a, b) / (np.linalg.norm(a) * np.linalg.norm(b) + 1e-12))
        assert cos_after >= 0.99


def test_v06_blind_mcr_als_unmixing_and_collinear_guard() -> None:
    from spectra_axiom.frontier_physics import blind_mcr_als_unmix

    # Pure Component A: Polypropylene-like + Pure Component B: Silicone PDMS-like
    wn, y_a = make_synthetic_spectrum(
        peaks=[(2954.0, 0.85, 34.0), (2918.0, 0.72, 24.0), (1456.0, 0.42, 22.0), (1376.0, 0.48, 16.0), (998.0, 0.16, 14.0), (973.0, 0.18, 14.0)],
        wn_min=650.0, noise_sigma=0.0005, baseline_slope=0.01, seed=611,
    )
    _, y_b = make_synthetic_spectrum(
        peaks=[(2962.0, 0.22, 22.0), (1260.0, 0.65, 16.0), (1090.0, 0.95, 42.0), (1020.0, 0.92, 44.0), (800.0, 0.88, 26.0)],
        wn_min=650.0, noise_sigma=0.0005, baseline_slope=0.01, seed=612,
    )
    sp_a = condition_spectrum(wn, y_a, modality="diamond_atr")
    sp_b = condition_spectrum(wn, y_b, modality="diamond_atr")

    # 4 spatial mixtures with NO pure spot (85/15, 68/32, 48/52, 28/72)
    weights = [(0.85, 0.15), (0.68, 0.32), (0.48, 0.52), (0.28, 0.72)]
    spots = []
    for idx, (wa, wb) in enumerate(weights):
        ym = wa * sp_a.corrected + wb * sp_b.corrected
        spots.append(condition_spectrum(sp_a.wavenumbers, ym, modality="diamond_atr", metadata={"file": f"spot_{idx+1}.0"}))

    ext_specs, rep = blind_mcr_als_unmix(spots, n_components=2)
    assert rep.n_spots == 4
    assert rep.n_components == 2
    assert rep.explained_r2 >= 0.995
    assert rep.lack_of_fit_pct <= 2.5
    assert rep.collinearity_warning is False
    assert rep.rotational_ambiguity_risk == "LOW"

    # Both true components must be recovered with high cosine similarity (> 0.96)
    def best_cos(ref_sp: Spectrum) -> float:
        scores = []
        for ex in ext_specs:
            yr = np.interp(ex.wavenumbers, ref_sp.wavenumbers, np.maximum(ref_sp.corrected, 0.0))
            m = ex.valid_mask
            scores.append(float(np.dot(ex.corrected[m], yr[m]) / (np.linalg.norm(ex.corrected[m]) * np.linalg.norm(yr[m]) + 1e-12)))
        return max(scores)

    assert best_cos(sp_a) >= 0.96
    assert best_cos(sp_b) >= 0.96

    # Rank-1 Collinear Negative Control (same material at slightly scaled intensities)
    rng = np.random.default_rng(77)
    col_spots = [
        condition_spectrum(sp_a.wavenumbers, np.maximum(sc * sp_a.corrected + rng.normal(0.0, 0.001, sp_a.wavenumbers.size), 0.0), modality="diamond_atr")
        for sc in (0.95, 1.00, 1.06)
    ]
    _, col_rep = blind_mcr_als_unmix(col_spots, n_components=2)
    assert col_rep.collinearity_warning is True
    assert col_rep.rotational_ambiguity_risk == "HIGH_COLLINEAR"


def test_v06_8d_report_cli_and_gui_endpoints(tmp_path: Path) -> None:
    from scipy.signal import hilbert
    from spectra_axiom.cli import main as cli_main
    from spectra_axiom.gui_app import create_server

    def write_jdx(path: Path, title: str, wn_arr: np.ndarray, y_arr: np.ndarray) -> str:
        idx = np.argsort(wn_arr)
        w_s, y_s = wn_arr[idx], y_arr[idx]
        lines = [
            f"##TITLE={title}",
            "##JCAMP-DX=5.01",
            "##YUNITS=ABSORBANCE",
            f"##FIRSTX={w_s[0]:.2f}",
            f"##LASTX={w_s[-1]:.2f}",
            "##XFACTOR=1.0",
            "##YFACTOR=1.0",
            "##XYDATA=(X++(Y..Y))",
        ]
        for i in range(0, w_s.size, 6):
            vals = " ".join(f"{v:.5f}" for v in y_s[i : i + 6])
            lines.append(f"{w_s[i]:.2f} {vals}")
        lines.append("##END=")
        txt = "\n".join(lines)
        path.write_text(txt, encoding="latin-1")
        return txt

    wn, y_a = make_synthetic_spectrum([(2954.0, 0.8, 34.0), (1776.0, 0.9, 22.0), (1505.0, 0.65, 18.0), (1230.0, 0.8, 34.0)], wn_min=650.0, seed=621)
    _, y_b = make_synthetic_spectrum([(1260.0, 0.65, 16.0), (1090.0, 0.95, 40.0), (1020.0, 0.90, 42.0), (800.0, 0.85, 24.0)], wn_min=650.0, seed=622)

    # Create dispersive file for KK + 3 mixed spot files for MCR-ALS
    sp_a = condition_spectrum(wn, y_a, modality="diamond_atr")
    y0 = sp_a.corrected.copy()
    pad = min(256, max(32, y0.size // 4))
    h_y = np.imag(hilbert(np.pad(y0, pad, mode="reflect"))[pad : pad + y0.size])
    y_disp = np.cos(np.deg2rad(35.0)) * y0 - np.sin(np.deg2rad(35.0)) * h_y

    f_disp = tmp_path / "Black_Dispersive.0"
    txt_disp = write_jdx(f_disp, "Black_Dispersive", sp_a.wavenumbers, y_disp)

    spot_paths = []
    spot_txts = []
    for i, (wa, wb) in enumerate([(0.80, 0.20), (0.50, 0.50), (0.25, 0.75)]):
        fp = tmp_path / f"MCR_Spot_{i+1}.0"
        spot_paths.append(fp)
        spot_txts.append(write_jdx(fp, f"Spot_{i+1}", wn, wa * y_a + wb * y_b))

    # Test CLI --kk-recover --report-8d and --mcr-als --report-8d
    out_kk_html = tmp_path / "report_kk_8d.html"
    assert cli_main([str(f_disp), "--kk-recover", "--report-8d", str(out_kk_html), "--case-id", "8D-KK-01"]) == 0
    html_kk = out_kk_html.read_text(encoding="utf-8")
    assert "<svg" in html_kk and "@media print" in html_kk and "8D-KK-01" in html_kk

    out_mcr_html = tmp_path / "report_mcr_8d.html"
    assert cli_main(["--mcr-als", *(str(p) for p in spot_paths), "--n-components", "2", "--report-8d", str(out_mcr_html), "--case-id", "8D-MCR-01"]) == 0
    html_mcr = out_mcr_html.read_text(encoding="utf-8")
    assert "<svg" in html_mcr and "@media print" in html_mcr and "8D-MCR-01" in html_mcr

    # Test live HTTP endpoints: /api/kk_recover, /api/mcr_als, /api/report_8d
    server = create_server(port=0)
    port = server.server_address[1]
    t = threading.Thread(target=server.serve_forever, daemon=True)
    t.start()
    try:
        b64_disp = base64.b64encode(txt_disp.encode("latin-1")).decode("ascii")
        req_kk = urllib.request.Request(
            f"http://127.0.0.1:{port}/api/kk_recover",
            data=json.dumps({"sample": {"filename": "Black_Dispersive.0", "content_b64": b64_disp}}).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req_kk, timeout=10) as r:
            assert r.status == 200
            out_kk = json.loads(r.read().decode("utf-8"))
            assert out_kk["kk"]["applied"] is True
            assert len(out_kk["source_sha256"]) == 64

        mcr_items = [
            {"filename": f"MCR_Spot_{i+1}.0", "content_b64": base64.b64encode(txt.encode("latin-1")).decode("ascii")}
            for i, txt in enumerate(spot_txts)
        ]
        req_mcr = urllib.request.Request(
            f"http://127.0.0.1:{port}/api/mcr_als",
            data=json.dumps({"files": mcr_items, "n_components": 2}).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req_mcr, timeout=15) as r:
            assert r.status == 200
            out_mcr = json.loads(r.read().decode("utf-8"))
            assert out_mcr["n_components"] == 2
            assert out_mcr["explained_r2"] >= 0.99
            assert len(out_mcr["source_sha256"]) == 64

        req_8d = urllib.request.Request(
            f"http://127.0.0.1:{port}/api/report_8d",
            data=json.dumps({
                "mode": "mcr",
                "payload": out_mcr,
                "meta": {"case_id": "8D-API-99", "part_name": "VC Adhesive", "source_sha256": out_mcr["source_sha256"]},
            }).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req_8d, timeout=10) as r:
            assert r.status == 200
            assert "text/html" in r.headers.get("Content-Type", "")
            body_8d = r.read().decode("utf-8")
            assert "<svg" in body_8d and "8D-API-99" in body_8d and out_mcr["source_sha256"][:16] in body_8d
    finally:
        server.shutdown()
        server.server_close()


def test_v07_epistemic_t4_exact_and_diamond_vs_ge_blindspot() -> None:
    # 1. Clean Polycarbonate reaches T4_EXACT_SPECIES with all 4 falsification checks passing
    wn_pc, y_pc = make_synthetic_spectrum(
        peaks=[
            (2968.0, 0.26, 36.0),
            (1774.0, 0.92, 22.0),
            (1505.0, 0.72, 18.0),
            (1226.0, 0.90, 34.0),
            (1190.0, 0.74, 24.0),
            (1162.0, 0.68, 22.0),
            (1080.0, 0.42, 20.0),
            (1014.0, 0.50, 18.0),
            (830.0, 0.44, 18.0),
        ],
        wn_min=600.0,
        noise_sigma=0.001,
        seed=701,
    )
    sp_pc = condition_spectrum(wn_pc, y_pc, modality="diamond_atr")
    _, dec_pc = analyze_spectrum_full(sp_pc)
    ep_pc = dec_pc.expert_protocol
    assert ep_pc is not None
    assert ep_pc.verdict_tier == "T4_EXACT_SPECIES"
    assert ep_pc.species_id == "polycarbonate_bpa"
    assert ep_pc.calibrated_reliability >= 0.80
    assert ep_pc.should_abstain is False
    assert all(c.status == "PASS" for c in ep_pc.falsification_checks)
    assert len(ep_pc.eliminated_competitors) >= 1

    # 2. ABS measured on Diamond ATR vs Germanium ATR:
    #    In v3.0, sharp 2237 cm^-1 C≡N lies just above the 1900-2235 cm^-1 diamond two-phonon core
    #    and is resolved by the silent-window peak extractor; Ge ATR has zero diamond phonon wing.
    abs_peaks = [
        (3026.0, 0.24, 26.0),
        (2924.0, 0.48, 36.0),
        (2237.0, 0.28, 12.0),
        (1601.0, 0.20, 14.0),
        (1494.0, 0.52, 16.0),
        (1452.0, 0.46, 20.0),
        (966.0, 0.42, 16.0),
        (911.0, 0.26, 14.0),
        (758.0, 0.62, 18.0),
        (700.0, 0.90, 16.0),
    ]
    wn_abs, y_abs = make_synthetic_spectrum(peaks=abs_peaks, wn_min=600.0, noise_sigma=0.001, seed=702)
    _, dec_di = analyze_spectrum_full(condition_spectrum(wn_abs, y_abs, modality="diamond_atr"))
    _, dec_ge = analyze_spectrum_full(condition_spectrum(wn_abs, y_abs, modality="ge_atr"))

    ep_di = dec_di.expert_protocol
    ep_ge = dec_ge.expert_protocol
    assert ep_di is not None and ep_ge is not None
    assert ep_di.verdict_tier in ("T4_EXACT_SPECIES", "T3_POLYMER_FAMILY")
    assert ep_di.family_id == "styrenic"
    assert ep_ge.verdict_tier == "T4_EXACT_SPECIES"
    assert ep_ge.species_id == "abs_copolymer"
    assert len(ep_ge.blind_spots) == 0


def test_v07_self_falsification_poisoned_nnls_and_hidden_silicone() -> None:
    from copy import deepcopy
    from spectra_axiom.epistemic_engine import evaluate_expert_protocol
    from spectra_axiom.unmix import UnmixedComponent

    # 1. Hidden 35% Silicone PDMS contaminant inside Polycarbonate:
    #    F2 innovation-peak auditor must catch sharp 796 / 1260 cm^-1 bands and block T3/T4.
    pc_sil_peaks = [
        (2968.0, 0.28, 36.0),
        (1774.0, 0.92, 22.0),
        (1505.0, 0.72, 18.0),
        (1260.0, 0.45, 11.0),  # Hidden Silicone Si-CH3
        (1226.0, 0.88, 34.0),
        (1190.0, 0.70, 24.0),
        (1162.0, 0.64, 22.0),
        (1014.0, 0.56, 20.0),
        (830.0, 0.44, 18.0),
        (796.0, 0.48, 16.0),   # Hidden Silicone Si-C / Si-O-Si
    ]
    wn_m, y_m = make_synthetic_spectrum(peaks=pc_sil_peaks, wn_min=600.0, noise_sigma=0.001, seed=703)
    _, dec_m = analyze_spectrum_full(condition_spectrum(wn_m, y_m, modality="diamond_atr"))
    ep_m = dec_m.expert_protocol
    assert ep_m is not None
    # Single-species PC verdict must NEVER be allowed when 35% silicone PDMS is hidden inside:
    # either F2 blocks it into T2, or Stage 5.2B resolves it as a verified T3_COMPOSITE_BLEND naming silicone_pdms.
    assert ep_m.verdict_tier not in ("T4_EXACT_SPECIES", "T3_POLYMER_FAMILY")
    if ep_m.verdict_tier == "T3_COMPOSITE_BLEND":
        assert ep_m.composite_hypothesis is not None
        fams = {c["family_id"] for c in ep_m.composite_hypothesis.components}
        assert "polycarbonate" in fams and "silicone_pdms" in fams
    else:
        by_chk = {c.check_id: c for c in ep_m.falsification_checks}
        assert by_chk["F2_UNEXPLAINED_INNOVATION"].status == "FAIL"
        assert ep_m.calibrated_reliability <= 0.55

    # 2. Poisoned wrong high-confidence Stage 3 NNLS verdict (fake PTFE on a real Polycarbonate spectrum):
    #    F4 cross-engine arbitrator must catch the internal self-error and refuse to ratify it.
    wn_pc, y_pc = make_synthetic_spectrum(
        peaks=[
            (2968.0, 0.26, 36.0),
            (1774.0, 0.92, 22.0),
            (1505.0, 0.72, 18.0),
            (1226.0, 0.90, 34.0),
            (1190.0, 0.74, 24.0),
            (1162.0, 0.68, 22.0),
            (1014.0, 0.50, 18.0),
            (830.0, 0.44, 18.0),
        ],
        wn_min=600.0,
        noise_sigma=0.001,
        seed=704,
    )
    sp_pc = condition_spectrum(wn_pc, y_pc, modality="diamond_atr")
    l1_pc, dec_pc = analyze_spectrum_full(sp_pc, enable_expert_protocol=False)
    poisoned = deepcopy(dec_pc)
    poisoned.decision_level = "LEVEL_3_SPECIFIC"
    poisoned.confidence = 0.94
    poisoned.level3_material = "PTFE (Polytetrafluoroethylene)"
    poisoned.residual.explained_r2 = 0.91
    poisoned.components = [
        UnmixedComponent(
            atom_id="poison_ptfe",
            slot_id="fluoropolymer",
            family_label="Fluoropolymer",
            material_label="PTFE",
            weight=1.0,
            weight_fraction=0.95,
            marginal_r2=0.91,
            swap_margin=0.40,
            shift_cm1=0.0,
        )
    ]
    ep_poison = evaluate_expert_protocol(sp_pc, l1_pc, poisoned)
    chk_p = {c.check_id: c for c in ep_poison.falsification_checks}
    assert ep_poison.self_error_detected is True
    assert chk_p["F4_CROSS_ENGINE_CONSISTENCY"].status == "FAIL"


def test_v07_out_of_category_novel_sketch_and_abstention_t0() -> None:
    # 1. Unseen out-of-ontology chemicals (Triphenyl Phosphate FR, Polyphosphazene, h-BN) must never leak into T3/T4
    unseen_cases = [
        ("Triphenyl_Phosphate", [(3068.0, 0.14, 24.0), (1590.0, 0.52, 16.0), (1488.0, 0.78, 18.0), (1294.0, 0.72, 22.0), (1186.0, 0.90, 24.0), (960.0, 0.95, 28.0), (754.0, 0.56, 18.0), (688.0, 0.62, 16.0)]),
        ("Polyphosphazene", [(1242.0, 1.00, 35.0), (1165.0, 0.82, 26.0), (956.0, 0.65, 24.0), (748.0, 0.58, 22.0), (590.0, 0.45, 25.0)]),
        ("Boron_Nitride_hBN", [(1372.0, 1.00, 68.0), (816.0, 0.52, 22.0)]),
    ]
    for idx, (_, peaks) in enumerate(unseen_cases):
        wn, y = make_synthetic_spectrum(peaks=peaks, wn_min=600.0, noise_sigma=0.001, seed=710 + idx)
        _, dec = analyze_spectrum_full(condition_spectrum(wn, y, modality="diamond_atr"))
        ep = dec.expert_protocol
        assert ep is not None
        assert ep.verdict_tier in ("T1_DE_NOVO_STRUCTURAL_SKETCH", "T2_CHEMICAL_SUBCLASS", "T0_ABSTAIN_INSUFFICIENT_EVIDENCE")
        assert ep.verdict_tier not in ("T3_POLYMER_FAMILY", "T4_EXACT_SPECIES")
        assert ep.calibrated_reliability <= 0.52
        assert ep.novel_sketch is not None and len(ep.novel_sketch.sketch_summary_vi) > 10

    # 2. Flat IR-inactive metal and extreme low-SNR spectrum must hard-abstain at T0
    wn_f, y_f = make_synthetic_spectrum(peaks=[], wn_min=650.0, noise_sigma=0.001, baseline_slope=0.0, seed=720)
    _, dec_f = analyze_spectrum_full(condition_spectrum(wn_f, y_f - np.mean(y_f), modality="diamond_atr"))
    assert dec_f.expert_protocol is not None
    assert dec_f.expert_protocol.verdict_tier == "T0_ABSTAIN_INSUFFICIENT_EVIDENCE"
    assert dec_f.expert_protocol.should_abstain is True

    wn_lo, y_lo = make_synthetic_spectrum(peaks=[(2954.0, 0.35, 40.0), (1456.0, 0.12, 22.0)], wn_min=650.0, noise_sigma=0.080, baseline_slope=0.0, seed=721)
    _, dec_lo = analyze_spectrum_full(condition_spectrum(wn_lo, y_lo, modality="diamond_atr"))
    assert dec_lo.expert_protocol is not None
    assert dec_lo.expert_protocol.verdict_tier == "T0_ABSTAIN_INSUFFICIENT_EVIDENCE"
    assert dec_lo.expert_protocol.calibrated_reliability <= 0.15


def test_v07_monotonic_calibration_and_8d_stage5_report(tmp_path: Path) -> None:
    from dataclasses import asdict
    from spectra_axiom.epistemic_engine import DEFAULT_CALIBRATION, compute_calibrated_reliability
    from spectra_axiom.report_8d import Report8DMetadata, generate_8d_report_html

    # Calibration monotonicity check: stronger evidence increases P(correct), unexplained penalty decreases P(correct)
    assert DEFAULT_CALIBRATION.w_support >= 0.0
    assert DEFAULT_CALIBRATION.w_margin >= 0.0
    assert DEFAULT_CALIBRATION.w_mand_cov >= 0.0
    assert DEFAULT_CALIBRATION.w_unexp_penalty <= 0.0

    p_high = compute_calibrated_reliability(
        {
            "support_score": 0.90,
            "competitor_margin": 0.35,
            "mandatory_observed_frac": 1.0,
            "falsifier_pass_frac": 1.0,
            "stability": 0.95,
            "max_unexplained_h": 0.0,
            "nnls_agreement": 1.0,
            "peak_coverage_ratio": 0.90,
            "is_eliminated": 0.0,
        }
    )
    p_low = compute_calibrated_reliability(
        {
            "support_score": 0.40,
            "competitor_margin": 0.02,
            "mandatory_observed_frac": 0.5,
            "falsifier_pass_frac": 0.5,
            "stability": 0.40,
            "max_unexplained_h": 0.8,
            "nnls_agreement": 0.0,
            "peak_coverage_ratio": 0.35,
            "is_eliminated": 0.0,
        }
    )
    assert p_high > 0.85 and p_low < 0.25

    # Single-mode 8D HTML report must include Section 4 Stage 5 Epistemic Protocol
    wn, y = make_synthetic_spectrum(
        peaks=[(2968.0, 0.26, 36.0), (1774.0, 0.92, 22.0), (1505.0, 0.72, 18.0), (1226.0, 0.90, 34.0), (1162.0, 0.68, 22.0), (1014.0, 0.50, 18.0), (830.0, 0.44, 18.0)],
        wn_min=600.0,
        seed=730,
    )
    sp = condition_spectrum(wn, y, modality="diamond_atr")
    l1, dec = analyze_spectrum_full(sp)
    payload = {
        "filename": "Synthetic_PC_Check.0",
        "level1": asdict(l1),
        "decision": asdict(dec),
        "plot": {"wn": sp.wavenumbers[::10].tolist(), "y": sp.corrected[::10].tolist(), "masks": []},
    }
    html = generate_8d_report_html(
        mode="single",
        payload=payload,
        meta=Report8DMetadata(case_id="8D-V07-TEST", source_sha256="0" * 64),
    )
    assert "Stage 5" in html
    assert "F1_MODUS_TOLLENS" in html
    assert "T4_EXACT_SPECIES" in html


def test_v08_stage52_composite_peeling_and_ood_safety() -> None:
    # 1. Verified 2-component composite blend (Polycarbonate + PET):
    #    Single-species PC leaves strong 1716 + 724 + 1096 cm^-1 aromatic ester peaks unexplained;
    #    Stage 5.2 residual peeling resolves the verified blend into T3_COMPOSITE_BLEND.
    pc_pet_peaks = [
        (2968.0, 0.24, 36.0),
        (1774.0, 0.88, 22.0),
        (1716.0, 0.72, 22.0),
        (1505.0, 0.68, 18.0),
        (1408.0, 0.28, 16.0),
        (1226.0, 0.92, 34.0),
        (1190.0, 0.68, 24.0),
        (1162.0, 0.62, 22.0),
        (1096.0, 0.54, 26.0),
        (1016.0, 0.54, 18.0),
        (872.0, 0.24, 16.0),
        (830.0, 0.44, 18.0),
        (724.0, 0.66, 18.0),
    ]
    wn, y = make_synthetic_spectrum(peaks=pc_pet_peaks, wn_min=600.0, noise_sigma=0.001, seed=801)
    _, dec = analyze_spectrum_full(condition_spectrum(wn, y, modality="diamond_atr"))
    ep = dec.expert_protocol
    assert ep is not None
    assert ep.verdict_tier == "T3_COMPOSITE_BLEND"
    assert ep.composite_hypothesis is not None
    fams = {ep.composite_hypothesis.primary_family_id, ep.composite_hypothesis.secondary_family_id}
    assert fams == {"polycarbonate", "polyester"}
    assert ep.calibrated_reliability >= 0.58

    # 2. Unseen OOD chemistries (Polyphosphazene, h-BN, Polyurea, Sulfonamide, Phosphate_ester, Benzotriazole)
    #    must NEVER leak into T3_COMPOSITE_BLEND, T3_POLYMER_FAMILY, or T4_EXACT_SPECIES.
    ood_cases = [
        ("Polyphosphazene", [(1242.0, 1.00, 35.0), (1165.0, 0.82, 26.0), (956.0, 0.65, 24.0), (748.0, 0.58, 22.0), (590.0, 0.45, 25.0)]),
        ("Boron_Nitride_hBN", [(1372.0, 1.00, 68.0), (816.0, 0.52, 22.0)]),
        ("Aromatic_Polyurea", [(3315.0, 0.40, 90.0), (2925.0, 0.32, 34.0), (2868.0, 0.28, 30.0), (1642.0, 0.84, 24.0), (1598.0, 0.56, 18.0), (1548.0, 0.76, 26.0), (1510.0, 0.62, 18.0), (1225.0, 0.50, 24.0), (1102.0, 0.88, 36.0), (816.0, 0.38, 18.0)]),
        ("Sulfonamide", [(3280.0, 0.34, 65.0), (1596.0, 0.36, 18.0), (1332.0, 0.92, 22.0), (1160.0, 0.96, 24.0), (1094.0, 0.54, 18.0), (818.0, 0.48, 18.0)]),
        ("Phosphate_ester", [(3068.0, 0.14, 24.0), (1590.0, 0.52, 16.0), (1488.0, 0.78, 18.0), (1294.0, 0.72, 22.0), (1186.0, 0.90, 24.0), (960.0, 0.95, 28.0), (754.0, 0.56, 18.0), (688.0, 0.62, 16.0)]),
        ("Benzotriazole_UV", [(3060.0, 0.30, 35.0), (1622.0, 0.65, 18.0), (1592.0, 0.72, 16.0), (1358.0, 0.90, 18.0), (1212.0, 0.85, 20.0), (746.0, 1.00, 15.0)]),
    ]
    for i, (_, peaks) in enumerate(ood_cases):
        wn_o, y_o = make_synthetic_spectrum(peaks=peaks, wn_min=600.0, noise_sigma=0.001, seed=810 + i)
        _, dec_o = analyze_spectrum_full(condition_spectrum(wn_o, y_o, modality="diamond_atr"))
        ep_o = dec_o.expert_protocol
        assert ep_o is not None
        assert ep_o.verdict_tier not in ("T4_EXACT_SPECIES", "T3_POLYMER_FAMILY", "T3_COMPOSITE_BLEND")


def test_v08_plasticized_pvc_full_vs_mct650_cutoff() -> None:
    # Regime 1: Moderately plasticized PVC (both 616 & 690 cm^-1 C-Cl + 1254 CH-Cl + 1724/1274/1122 ester)
    pvc_mod_peaks = [
        (2958.0, 0.36, 36.0),
        (2926.0, 0.42, 34.0),
        (2858.0, 0.24, 30.0),
        (1724.0, 0.82, 24.0),
        (1580.0, 0.14, 16.0),
        (1427.0, 0.48, 22.0),
        (1332.0, 0.26, 22.0),
        (1274.0, 0.68, 24.0),
        (1254.0, 0.58, 22.0),
        (1122.0, 0.46, 15.0),
        (1074.0, 0.38, 15.0),
        (962.0, 0.32, 24.0),
        (744.0, 0.30, 16.0),
        (690.0, 0.44, 24.0),
        (616.0, 0.62, 26.0),
    ]
    # Full DTGS range (400-4000 cm^-1): 616 cm^-1 observable -> no cutoff alert
    wn_full, y_full = make_synthetic_spectrum(peaks=pvc_mod_peaks, wn_min=400.0, noise_sigma=0.001, seed=820)
    _, dec_full = analyze_spectrum_full(condition_spectrum(wn_full, y_full, modality="diamond_atr"))
    ep_full = dec_full.expert_protocol
    assert ep_full is not None
    assert ep_full.family_id == "pvc_vinyl"
    assert ep_full.plasticized_pvc_cutoff_alert is False

    # Simulated MCT >= 650 cm^-1 cutoff on Regime 1: 616 cm^-1 clipped -> cutoff alert + DTGS prescription
    wn_mct, y_mct = make_synthetic_spectrum(peaks=pvc_mod_peaks, wn_min=650.0, noise_sigma=0.001, seed=821)
    _, dec_mct = analyze_spectrum_full(condition_spectrum(wn_mct, y_mct, modality="micro_mct"))
    ep_mct = dec_mct.expert_protocol
    assert ep_mct is not None
    assert ep_mct.family_id == "pvc_vinyl"
    assert ep_mct.plasticized_pvc_cutoff_alert is True
    assert any("605" in b["band_cm1"] for b in ep_mct.blind_spots)
    assert any("DTGS" in s.action_en for s in ep_mct.next_experiments)

    # Regime 2: Heavily phthalate-plasticized PVC on MCT >= 650 cm^-1 (C-Cl buried / clipped)
    pvc_heavy_peaks = [
        (2958.0, 0.42, 38.0),
        (2928.0, 0.38, 34.0),
        (2862.0, 0.24, 30.0),
        (1724.0, 0.96, 22.0),
        (1600.0, 0.16, 16.0),
        (1580.0, 0.18, 16.0),
        (1462.0, 0.30, 24.0),
        (1380.0, 0.20, 18.0),
        (1274.0, 0.92, 24.0),
        (1122.0, 0.62, 14.0),
        (1074.0, 0.56, 14.0),
        (744.0, 0.42, 16.0),
    ]
    wn_h, y_h = make_synthetic_spectrum(peaks=pvc_heavy_peaks, wn_min=650.0, noise_sigma=0.001, seed=822)
    _, dec_h = analyze_spectrum_full(condition_spectrum(wn_h, y_h, modality="micro_mct"))
    ep_h = dec_h.expert_protocol
    assert ep_h is not None
    assert ep_h.verdict_tier == "T3_POLYMER_FAMILY"  # T4 vetoed due to MCT-650 C-Cl blind spot
    assert ep_h.family_id == "phthalate_plasticizer"
    assert ep_h.plasticized_pvc_cutoff_alert is True
    assert any("605" in b["band_cm1"] for b in ep_h.blind_spots)
    assert any("DTGS" in s.action_en for s in ep_h.next_experiments)


def test_v08_smooth_calibration_weights_and_no_cliff() -> None:
    from spectra_axiom.epistemic_engine import DEFAULT_CALIBRATION, compute_calibrated_reliability

    # Verify all v0.8 smooth penalty weights obey physical sign constraints
    assert DEFAULT_CALIBRATION.w_eliminated <= 0.0
    assert DEFAULT_CALIBRATION.w_f2_failed <= 0.0
    assert DEFAULT_CALIBRATION.w_f3_failed <= 0.0
    assert DEFAULT_CALIBRATION.w_composite_resolved <= 0.0

    base_feats = {
        "support_score": 0.85,
        "competitor_margin": 0.25,
        "mandatory_observed_frac": 1.0,
        "falsifier_pass_frac": 1.0,
        "stability": 0.90,
        "max_unexplained_h": 0.0,
        "nnls_agreement": 1.0,
        "peak_coverage_ratio": 0.85,
        "is_eliminated": 0.0,
        "f2_failed": 0.0,
        "f3_failed": 0.0,
        "composite_resolved": 0.0,
    }
    p_clean = compute_calibrated_reliability(base_feats)
    p_f2 = compute_calibrated_reliability({**base_feats, "f2_failed": 1.0, "falsifier_pass_frac": 0.75, "max_unexplained_h": 0.45})
    p_f3 = compute_calibrated_reliability({**base_feats, "f3_failed": 1.0, "falsifier_pass_frac": 0.75, "stability": 0.45})
    assert p_clean > p_f2 > 0.02
    assert p_clean > p_f3 > 0.02


def test_v08_corpus_hygiene_auditor_cli_and_gui(tmp_path: Path) -> None:
    from spectra_axiom.cli import main as cli_main
    from spectra_axiom.corpus_audit import audit_corpus_directory
    from spectra_axiom.gui_app import create_server

    def write_jdx(path: Path, title: str, wn_arr: np.ndarray, y_arr: np.ndarray) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        idx = np.argsort(wn_arr)
        w_s, y_s = wn_arr[idx], y_arr[idx]
        lines = [
            f"##TITLE={title}",
            "##JCAMP-DX=5.01",
            "##YUNITS=ABSORBANCE",
            f"##FIRSTX={w_s[0]:.2f}",
            f"##LASTX={w_s[-1]:.2f}",
            "##XFACTOR=1.0",
            "##YFACTOR=1.0",
            "##XYDATA=(X++(Y..Y))",
        ]
        for i in range(0, w_s.size, 6):
            vals = " ".join(f"{v:.5f}" for v in y_s[i : i + 6])
            lines.append(f"{w_s[i]:.2f} {vals}")
        lines.append("##END=")
        path.write_text("\n".join(lines), encoding="latin-1")

    # 1. Clean PET + exact duplicate PET
    wn_pet, y_pet = make_synthetic_spectrum(
        peaks=[(2966.0, 0.16, 36.0), (1716.0, 0.94, 22.0), (1505.0, 0.24, 16.0), (1408.0, 0.36, 16.0), (1244.0, 0.92, 34.0), (1096.0, 0.84, 30.0), (1018.0, 0.48, 16.0), (872.0, 0.34, 16.0), (724.0, 0.86, 18.0)],
        wn_min=600.0, noise_sigma=0.001, seed=830,
    )
    write_jdx(tmp_path / "PET" / "clean_pet.0", "clean_pet", wn_pet, y_pet)
    write_jdx(tmp_path / "PET" / "dup_pet.0", "dup_pet", wn_pet, y_pet)

    # 2. Pure PS misfiled inside PET folder -> LABEL_CONFLICT
    wn_ps, y_ps = make_synthetic_spectrum(
        peaks=[(3026.0, 0.28, 22.0), (2924.0, 0.34, 30.0), (1601.0, 0.26, 14.0), (1493.0, 0.58, 16.0), (1452.0, 0.52, 18.0), (1028.0, 0.22, 16.0), (756.0, 0.72, 18.0), (698.0, 0.95, 16.0)],
        wn_min=600.0, noise_sigma=0.001, seed=831,
    )
    write_jdx(tmp_path / "PET" / "misfiled_ps.0", "misfiled_ps", wn_ps, y_ps)

    # 3. OOD Polyphosphazene misfiled inside PET folder -> OOD_IN_PURE_FOLDER
    wn_pps, y_pps = make_synthetic_spectrum(
        peaks=[(1242.0, 1.00, 35.0), (1165.0, 0.82, 26.0), (956.0, 0.65, 24.0), (748.0, 0.58, 22.0), (590.0, 0.45, 25.0)],
        wn_min=500.0, noise_sigma=0.001, seed=832,
    )
    write_jdx(tmp_path / "PET" / "misfiled_ood.0", "misfiled_ood", wn_pps, y_pps)

    # 4. PC+PET composite inside PC folder -> COMPOSITE_IN_PURE_FOLDER
    wn_bl, y_bl = make_synthetic_spectrum(
        peaks=[(2968.0, 0.24, 36.0), (1774.0, 0.88, 22.0), (1716.0, 0.72, 22.0), (1505.0, 0.68, 18.0), (1408.0, 0.28, 16.0), (1226.0, 0.92, 34.0), (1190.0, 0.68, 24.0), (1162.0, 0.62, 22.0), (1096.0, 0.54, 26.0), (1016.0, 0.54, 18.0), (872.0, 0.24, 16.0), (830.0, 0.44, 18.0), (724.0, 0.66, 18.0)],
        wn_min=600.0, noise_sigma=0.001, seed=833,
    )
    write_jdx(tmp_path / "PC" / "blend_pc_pet.0", "blend_pc_pet", wn_bl, y_bl)

    # 5. Heavily plasticized PVC on MCT >= 650 cm^-1 -> DETECTOR_CUTOFF_RISK
    wn_pvc, y_pvc = make_synthetic_spectrum(
        peaks=[(2958.0, 0.42, 38.0), (2928.0, 0.38, 34.0), (1724.0, 0.96, 22.0), (1600.0, 0.16, 16.0), (1580.0, 0.18, 16.0), (1462.0, 0.30, 24.0), (1274.0, 0.92, 24.0), (1122.0, 0.62, 14.0), (1074.0, 0.56, 14.0), (744.0, 0.42, 16.0)],
        wn_min=650.0, noise_sigma=0.001, seed=834,
    )
    write_jdx(tmp_path / "PVC" / "mct_plasticized.0", "mct_plasticized", wn_pvc, y_pvc)

    # 6. Flat IR-inactive corrupt spectrum -> QUALITY_REJECT
    wn_fl, y_fl = make_synthetic_spectrum(peaks=[], wn_min=650.0, noise_sigma=0.001, baseline_slope=0.0, seed=835)
    write_jdx(tmp_path / "PP" / "flat_corrupt.0", "flat_corrupt", wn_fl, y_fl - np.mean(y_fl))

    rep = audit_corpus_directory(tmp_path)
    assert rep.total_scanned == 7
    found_types = set(rep.issue_counts.keys())
    assert {
        "LABEL_CONFLICT",
        "OOD_IN_PURE_FOLDER",
        "COMPOSITE_IN_PURE_FOLDER",
        "DUPLICATE_SPECTRUM",
        "DETECTOR_CUTOFF_RISK",
        "QUALITY_REJECT",
    }.issubset(found_types)

    # Test CLI --audit-dir and --audit-json
    out_json = tmp_path / "audit_out.json"
    assert cli_main(["--audit-dir", str(tmp_path), "--audit-json", str(out_json)]) == 0
    saved = json.loads(out_json.read_text(encoding="utf-8"))
    assert saved["total_scanned"] == 7
    assert "LABEL_CONFLICT" in saved["issue_counts"]

    # Test live GUI /api/audit_folder endpoint
    server = create_server(port=0)
    port = server.server_address[1]
    t = threading.Thread(target=server.serve_forever, daemon=True)
    t.start()
    try:
        req = urllib.request.Request(
            f"http://127.0.0.1:{port}/api/audit_folder",
            data=json.dumps({"folder_path": str(tmp_path)}).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=20) as r:
            assert r.status == 200
            api_out = json.loads(r.read().decode("utf-8"))
            assert api_out["total_scanned"] == 7
            assert "LABEL_CONFLICT" in api_out["issue_counts"]
    finally:
        server.shutdown()
        server.server_close()


def test_v09_expanded_ontology_38_archetypes_and_new_species() -> None:
    from spectra_axiom.spectroscopic_ontology import build_spectroscopic_ontology

    ont = build_spectroscopic_ontology()
    assert len(ont) == 69
    assert len({a.family_id for a in ont}) == 43

    # 1. Uncured UV Acrylate Oligomer (vinyl =CH2 at 1636/1408/810 + ester 1724/1188)
    wn_uv, y_uv = make_synthetic_spectrum(
        peaks=[
            (2954.0, 0.32, 34.0),
            (2924.0, 0.28, 30.0),
            (1724.0, 0.95, 24.0),
            (1636.0, 0.34, 14.0),
            (1408.0, 0.42, 16.0),
            (1296.0, 0.38, 18.0),
            (1188.0, 0.86, 32.0),
            (984.0, 0.28, 18.0),
            (810.0, 0.48, 14.0),
        ],
        wn_min=600.0,
        noise_sigma=0.001,
        seed=901,
    )
    _, dec_uv = analyze_spectrum_full(condition_spectrum(wn_uv, y_uv, modality="diamond_atr"))
    ep_uv = dec_uv.expert_protocol
    assert ep_uv is not None
    assert ep_uv.family_id == "acrylic"
    assert ep_uv.species_id == "acrylate_uncured_oligomer"
    assert ep_uv.verdict_tier in ("T4_EXACT_SPECIES", "T3_POLYMER_FAMILY")

    # 2. Kaolin Clay (3694/3620 Al-OH + 1030/1006 Si-O + 914 Al-OH bend + 536 Si-O-Al)
    wn_k, y_k = make_synthetic_spectrum(
        peaks=[
            (3694.0, 0.54, 14.0),
            (3652.0, 0.18, 14.0),
            (3620.0, 0.48, 14.0),
            (1114.0, 0.40, 26.0),
            (1030.0, 0.92, 32.0),
            (1006.0, 0.88, 28.0),
            (914.0, 0.62, 18.0),
            (790.0, 0.20, 18.0),
            (536.0, 0.56, 26.0),
        ],
        wn_min=450.0,
        noise_sigma=0.001,
        seed=902,
    )
    _, dec_k = analyze_spectrum_full(condition_spectrum(wn_k, y_k, modality="diamond_atr"))
    ep_k = dec_k.expert_protocol
    assert ep_k is not None
    assert ep_k.family_id == "silicate_mineral"
    assert ep_k.species_id == "kaolin_clay"
    assert ep_k.verdict_tier in ("T4_EXACT_SPECIES", "T3_POLYMER_FAMILY")

    # 3. Organic Carboxylate Salt (1596 COO- asym + 1412 COO- sym + 1348 skeletal)
    wn_c, y_c = make_synthetic_spectrum(
        peaks=[
            (2924.0, 0.22, 30.0),
            (1596.0, 0.96, 28.0),
            (1412.0, 0.72, 26.0),
            (1348.0, 0.38, 22.0),
            (1082.0, 0.26, 26.0),
            (845.0, 0.18, 18.0),
        ],
        wn_min=600.0,
        noise_sigma=0.001,
        seed=903,
    )
    _, dec_c = analyze_spectrum_full(condition_spectrum(wn_c, y_c, modality="diamond_atr"))
    ep_c = dec_c.expert_protocol
    assert ep_c is not None
    assert ep_c.family_id == "metal_carboxylate"
    assert ep_c.verdict_tier in ("T4_EXACT_SPECIES", "T3_POLYMER_FAMILY")


def test_v09_auto_kk_shadow_recovery_capped_at_t3() -> None:
    from scipy.signal import hilbert

    # Clean PMMA/Acrylic spectrum rotated by +48 deg Kramers-Kronig dispersion (simulating Carbon-Black specular ATR)
    wn, y_clean = make_synthetic_spectrum(
        peaks=[
            (2994.0, 0.20, 28.0),
            (2952.0, 0.36, 30.0),
            (1728.0, 0.96, 22.0),
            (1450.0, 0.34, 24.0),
            (1388.0, 0.18, 16.0),
            (1240.0, 0.44, 28.0),
            (1192.0, 0.52, 26.0),
            (1148.0, 0.88, 32.0),
            (988.0, 0.22, 18.0),
            (842.0, 0.14, 16.0),
            (750.0, 0.08, 16.0),
        ],
        wn_min=600.0,
        noise_sigma=0.001,
        baseline_slope=0.01,
        seed=910,
    )
    clean_sp = condition_spectrum(wn, y_clean, modality="diamond_atr")
    y0 = clean_sp.corrected.copy()
    pad = min(256, max(32, y0.size // 4))
    h_y = np.imag(hilbert(np.pad(y0, pad, mode="reflect"))[pad : pad + y0.size])
    rad = np.deg2rad(48.0)
    y_disp = np.cos(rad) * y0 - np.sin(rad) * h_y
    disp_sp = condition_spectrum(clean_sp.wavenumbers, y_disp, modality="diamond_atr")

    _, dec = analyze_spectrum_full(disp_sp)
    ep = dec.expert_protocol
    assert ep is not None
    assert ep.kk_shadow_recovered is True
    assert ep.verdict_tier == "T3_POLYMER_FAMILY"  # Strictly capped below T4_EXACT_SPECIES
    assert ep.family_id == "acrylic"
    assert ep.calibrated_reliability <= 0.91
    assert any("Ge" in s.action_vi or "Germanium" in s.action_en for s in ep.next_experiments)


def test_v09_three_component_orthogonal_peeling_and_ood_guard() -> None:
    # 3-component mineral-filled polymer: Polypropylene + CaCO3 + Kaolin Clay
    triple_peaks = [
        (3695.0, 0.34, 14.0),  # Kaolin inner-surface Al-OH
        (3620.0, 0.28, 14.0),  # Kaolin inner Al-OH
        (2954.0, 0.72, 34.0),  # PP CH3
        (2918.0, 0.66, 26.0),  # PP CH2
        (2838.0, 0.36, 22.0),  # PP CH2
        (1456.0, 0.44, 22.0),  # PP CH2/CH3
        (1424.0, 0.88, 72.0),  # CaCO3 broad CO3
        (1376.0, 0.48, 16.0),  # PP CH3 sym
        (1030.0, 0.92, 42.0),  # Kaolin Si-O
        (998.0, 0.22, 14.0),   # PP iso
        (973.0, 0.26, 14.0),   # PP iso
        (914.0, 0.46, 16.0),   # Kaolin Al-OH bend
        (875.0, 0.56, 12.0),   # CaCO3 sharp CO3 bend
        (712.0, 0.24, 10.0),   # CaCO3 sharp in-plane bend
    ]
    wn, y = make_synthetic_spectrum(peaks=triple_peaks, wn_min=600.0, noise_sigma=0.001, seed=920)
    _, dec = analyze_spectrum_full(condition_spectrum(wn, y, modality="diamond_atr"))
    ep = dec.expert_protocol
    assert ep is not None
    assert ep.verdict_tier == "T3_COMPOSITE_BLEND"
    assert ep.composite_hypothesis is not None
    assert ep.composite_hypothesis.n_components == 3
    fams = {c["family_id"] for c in ep.composite_hypothesis.components}
    assert fams == {"polyolefin", "carbonate_caco3", "silicate_mineral"}


def test_v09_local_adaptation_pack_custom_archetype_and_offline_calibration(tmp_path: Path) -> None:
    from spectra_axiom.local_adaptation import (
        LocalLabPack,
        analyze_with_lab_pack,
        build_archetype_from_spectra,
        calibrate_reliability_offline,
        load_lab_pack,
        merge_ontology_with_pack,
        save_lab_pack,
    )

    # 1. Polyphosphazene is strictly OOD in the default 60-archetype v2.0 ontology
    ood_peaks = [
        (1242.0, 1.00, 35.0),
        (1165.0, 0.82, 26.0),
        (956.0, 0.65, 24.0),
        (748.0, 0.58, 22.0),
        (590.0, 0.45, 25.0),
    ]
    pps_specs = [
        condition_spectrum(*make_synthetic_spectrum(peaks=ood_peaks, wn_min=500.0, noise_sigma=0.001, seed=930 + i), modality="diamond_atr")
        for i in range(3)
    ]
    _, dec_before = analyze_spectrum_full(pps_specs[0])
    assert dec_before.expert_protocol is not None
    assert dec_before.expert_protocol.verdict_tier not in ("T4_EXACT_SPECIES", "T3_POLYMER_FAMILY", "T3_COMPOSITE_BLEND")

    # 2. Register Polyphosphazene locally into a portable LocalLabPack JSON and verify recognition after reload
    arch = build_archetype_from_spectra(
        pps_specs,
        species_id="phosphazene_factory_custom",
        family_id="phosphazene_custom",
        name_vi="Nhựa kỹ thuật Polyphosphazene (Nội bộ)",
        name_en="Polyphosphazene (Custom Lab)",
    )
    assert len(arch.mandatory_bands) >= 2
    pack = LocalLabPack(lab_name="Unit Test Factory Lab", custom_archetypes=[arch])
    pack_path = tmp_path / "local_lab_pack.json"
    save_lab_pack(pack, pack_path)
    reloaded = load_lab_pack(pack_path)
    assert len(merge_ontology_with_pack(reloaded)) == 70

    _, dec_after = analyze_with_lab_pack(pps_specs[0], reloaded)
    ep_after = dec_after.expert_protocol
    assert ep_after is not None
    assert ep_after.family_id == "phosphazene_custom"
    assert ep_after.verdict_tier in ("T4_EXACT_SPECIES", "T3_POLYMER_FAMILY")

    # 3. Offline sign-constrained OOF recalibration on 6 labeled spectra (with LOFO negatives)
    pc_sp = condition_spectrum(
        *make_synthetic_spectrum(
            [(2968.0, 0.26, 36.0), (1774.0, 0.92, 22.0), (1505.0, 0.72, 18.0), (1226.0, 0.90, 34.0), (1162.0, 0.68, 22.0), (1014.0, 0.50, 18.0), (830.0, 0.44, 18.0)],
            wn_min=600.0, seed=935,
        ),
        modality="diamond_atr",
    )
    pet_sp = condition_spectrum(
        *make_synthetic_spectrum(
            [(2966.0, 0.16, 36.0), (1716.0, 0.94, 22.0), (1505.0, 0.24, 16.0), (1408.0, 0.36, 16.0), (1244.0, 0.92, 34.0), (1096.0, 0.84, 30.0), (1018.0, 0.48, 16.0), (872.0, 0.34, 16.0), (724.0, 0.86, 18.0)],
            wn_min=600.0, seed=936,
        ),
        modality="diamond_atr",
    )
    ps_sp = condition_spectrum(
        *make_synthetic_spectrum(
            [(3026.0, 0.28, 22.0), (2924.0, 0.34, 30.0), (1601.0, 0.26, 14.0), (1493.0, 0.58, 16.0), (1452.0, 0.52, 18.0), (756.0, 0.72, 18.0), (698.0, 0.95, 16.0)],
            wn_min=600.0, seed=937,
        ),
        modality="diamond_atr",
    )
    labeled = [
        (pc_sp, "polycarbonate"),
        (pet_sp, "polyester"),
        (ps_sp, "styrenic"),
        (pps_specs[0], None),
        (pps_specs[1], None),
        (pps_specs[2], None),
    ]
    cal_params, cal_metrics = calibrate_reliability_offline(labeled, n_folds=3, include_lofo_negatives=True)
    assert cal_params.w_support >= 0.0
    assert cal_params.w_unexp_penalty <= 0.0
    assert cal_params.w_eliminated <= 0.0
    assert 0.0 <= cal_metrics["ece"] <= 1.0
    assert 0.0 <= cal_metrics["brier"] <= 1.0


def test_v09_stage6_agent_envelope_batch_mcp_stdio_and_rest_v1(tmp_path: Path) -> None:
    import io
    from spectra_axiom.agent_protocol import SCHEMA_VERSION, run_mcp_stdio_server
    from spectra_axiom.cli import main as cli_main
    from spectra_axiom.gui_app import create_server

    def write_jdx(path: Path, title: str, wn_arr: np.ndarray, y_arr: np.ndarray) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        idx = np.argsort(wn_arr)
        w_s, y_s = wn_arr[idx], y_arr[idx]
        lines = [
            f"##TITLE={title}",
            "##JCAMP-DX=5.01",
            "##YUNITS=ABSORBANCE",
            f"##FIRSTX={w_s[0]:.2f}",
            f"##LASTX={w_s[-1]:.2f}",
            "##XFACTOR=1.0",
            "##YFACTOR=1.0",
            "##XYDATA=(X++(Y..Y))",
        ]
        for i in range(0, w_s.size, 6):
            vals = " ".join(f"{v:.5f}" for v in y_s[i : i + 6])
            lines.append(f"{w_s[i]:.2f} {vals}")
        lines.append("##END=")
        path.write_text("\n".join(lines), encoding="latin-1")

    samples_dir = tmp_path / "samples"
    wn_pc, y_pc = make_synthetic_spectrum(
        [(2968.0, 0.26, 36.0), (1774.0, 0.92, 22.0), (1505.0, 0.72, 18.0), (1226.0, 0.90, 34.0), (1162.0, 0.68, 22.0), (1014.0, 0.50, 18.0), (830.0, 0.44, 18.0)],
        wn_min=600.0, seed=941,
    )
    wn_pet, y_pet = make_synthetic_spectrum(
        [(2966.0, 0.16, 36.0), (1716.0, 0.94, 22.0), (1505.0, 0.24, 16.0), (1408.0, 0.36, 16.0), (1244.0, 0.92, 34.0), (1096.0, 0.84, 30.0), (1018.0, 0.48, 16.0), (872.0, 0.34, 16.0), (724.0, 0.86, 18.0)],
        wn_min=600.0, seed=942,
    )
    f_pc = samples_dir / "PC" / "sample_pc.0"
    f_pet = samples_dir / "PET" / "sample_pet.0"
    write_jdx(f_pc, "sample_pc", wn_pc, y_pc)
    write_jdx(f_pet, "sample_pet", wn_pet, y_pet)

    # 1. Headless CLI --batch-dir + --output-json + --report-8d-dir
    batch_json = tmp_path / "batch_out.json"
    html_dir = tmp_path / "reports_8d"
    assert cli_main([
        "--batch-dir", str(samples_dir),
        "--output-json", str(batch_json),
        "--report-8d-dir", str(html_dir),
    ]) == 0
    batch_data = json.loads(batch_json.read_text(encoding="utf-8"))
    assert batch_data["schema_version"] == SCHEMA_VERSION
    assert batch_data["summary"]["succeeded"] == 2
    assert len(list(html_dir.glob("*.html"))) == 2

    # 2. Single-file CLI --agent-json
    single_json = tmp_path / "single_agent.json"
    assert cli_main([str(f_pc), "--agent-json", "--output-json", str(single_json)]) == 0
    single_env = json.loads(single_json.read_text(encoding="utf-8"))
    assert single_env["schema_version"] == SCHEMA_VERSION
    assert single_env["verdict"]["family_id"] == "polycarbonate"
    assert single_env["forensics"]["quality_grade"] == "PASS"

    # 3. Pure-stdlib MCP JSON-RPC 2.0 stdio server (both newline-JSON and Content-Length framing)
    mcp_reqs = [
        {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}},
        {"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}},
        {"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {"name": "analyze_spectrum", "arguments": {"file_path": str(f_pc)}}},
        {"jsonrpc": "2.0", "id": 4, "method": "tools/call", "params": {"name": "compare_spectra", "arguments": {"path_a": str(f_pc), "path_b": str(f_pet)}}},
        {"jsonrpc": "2.0", "id": 5, "method": "tools/call", "params": {"name": "subtract_reference", "arguments": {"mixture_path": str(f_pc), "reference_path": str(f_pet)}}},
        {"jsonrpc": "2.0", "id": 6, "method": "tools/call", "params": {"name": "kk_recover_spectrum", "arguments": {"file_path": str(f_pc)}}},
        {"jsonrpc": "2.0", "id": 7, "method": "tools/call", "params": {"name": "audit_corpus_folder", "arguments": {"folder_path": str(samples_dir)}}},
    ]
    in_buf = io.BytesIO(b"\n".join(json.dumps(r).encode("utf-8") for r in mcp_reqs) + b"\n")
    out_buf = io.BytesIO()
    assert run_mcp_stdio_server(in_stream=in_buf, out_stream=out_buf) == 0
    mcp_resps = [json.loads(line) for line in out_buf.getvalue().decode("utf-8").splitlines() if line.strip()]
    assert len(mcp_resps) == 7
    assert mcp_resps[0]["result"]["serverInfo"]["schemaVersion"] == SCHEMA_VERSION
    assert len(mcp_resps[1]["result"]["tools"]) >= 9
    assert mcp_resps[2]["result"]["isError"] is False
    assert mcp_resps[2]["result"]["structuredContent"]["verdict"]["family_id"] == "polycarbonate"
    assert mcp_resps[3]["result"]["isError"] is False
    assert "hybrid_score" in mcp_resps[3]["result"]["structuredContent"]["comparison"]
    assert mcp_resps[4]["result"]["isError"] is False
    assert "optimal_alpha" in mcp_resps[4]["result"]["structuredContent"]["subtraction"]
    assert mcp_resps[5]["result"]["isError"] is False
    assert mcp_resps[6]["result"]["isError"] is False

    # 4. Live Local Agent REST API (/api/v1/health, /analyze, /batch, /audit, /subtract, /kk_recover, /custom_archetype)
    server = create_server(port=0)
    port = server.server_address[1]
    t = threading.Thread(target=server.serve_forever, daemon=True)
    t.start()
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/v1/health", timeout=10) as r:
            health = json.loads(r.read().decode("utf-8"))
            assert health["status"] == "ok"
            assert health["schema_version"] == SCHEMA_VERSION
            assert health["archetype_count"] == 69

        def post_v1(path: str, body: dict) -> dict:
            req = urllib.request.Request(
                f"http://127.0.0.1:{port}{path}",
                data=json.dumps(body).encode("utf-8"),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=20) as resp:
                assert resp.status == 200
                return json.loads(resp.read().decode("utf-8"))

        an = post_v1("/api/v1/analyze", {"file_path": str(f_pc)})
        assert an["schema_version"] == SCHEMA_VERSION and an["verdict"]["family_id"] == "polycarbonate"

        ba = post_v1("/api/v1/batch", {"folder_path": str(samples_dir)})
        assert ba["summary"]["succeeded"] == 2

        au = post_v1("/api/v1/audit", {"folder_path": str(samples_dir)})
        assert au["audit"]["total_scanned"] == 2

        su = post_v1("/api/v1/subtract", {"mixture_path": str(f_pc), "reference_path": str(f_pet)})
        assert "optimal_alpha" in su["subtraction"]

        kk = post_v1("/api/v1/kk_recover", {"file_path": str(f_pc)})
        assert kk["kk_recovery"]["applied"] is False

        # Register custom Polyphosphazene archetype via REST /api/v1/custom_archetype
        f_pps = tmp_path / "custom_phosphazene.0"
        wn_pps, y_pps = make_synthetic_spectrum(
            [(1242.0, 1.00, 35.0), (1165.0, 0.82, 26.0), (956.0, 0.65, 24.0), (748.0, 0.58, 22.0), (590.0, 0.45, 25.0)],
            wn_min=500.0, seed=943,
        )
        write_jdx(f_pps, "custom_phosphazene", wn_pps, y_pps)
        pack_save = tmp_path / "rest_pack.json"
        cu = post_v1("/api/v1/custom_archetype", {
            "species_id": "phosphazene_rest_custom",
            "family_id": "phosphazene_rest",
            "name_vi": "Polyphosphazene Nội bộ",
            "name_en": "Custom Polyphosphazene",
            "file_paths": [str(f_pps)],
            "save_to_pack": str(pack_save),
        })
        assert cu["ok"] is True and cu["total_archetypes"] == 70 and pack_save.is_file()

        an_pps = post_v1("/api/v1/analyze", {"file_path": str(f_pps)})
        assert an_pps["verdict"]["family_id"] == "phosphazene_rest"
    finally:
        server.shutdown()
        server.server_close()


def test_v010_unified_epistemic_authority_zero_split_brain_cellulose_and_inorganic() -> None:
    from dataclasses import asdict
    from spectra_axiom.report_8d import Report8DMetadata, generate_8d_report_html

    # 1. Cellulose spectrum (field report bug: Stage 5 = 95%+ Cellulose must NEVER emit a plastic L2 family)
    cell_peaks = [
        (3340.0, 0.68, 190.0),
        (2900.0, 0.32, 65.0),
        (1642.0, 0.16, 48.0),
        (1430.0, 0.24, 36.0),
        (1372.0, 0.26, 28.0),
        (1316.0, 0.24, 24.0),
        (1162.0, 0.46, 36.0),
        (1110.0, 0.62, 34.0),
        (1056.0, 0.92, 46.0),
        (1032.0, 0.96, 44.0),
        (898.0, 0.22, 20.0),
    ]
    for wn_min, mod, seed in ((400.0, "diamond_atr", 1001), (650.0, "micro_mct", 1002)):
        wn_c, y_c = make_synthetic_spectrum(peaks=cell_peaks, wn_min=wn_min, noise_sigma=0.001, seed=seed)
        sp_c = condition_spectrum(wn_c, y_c, modality=mod)
        l1_c, dec_c = analyze_spectrum_full(sp_c)
        ep_c = dec_c.expert_protocol
        assert ep_c is not None
        assert ep_c.family_id == "cellulose_fiber"
        assert ep_c.verdict_tier in ("T4_EXACT_SPECIES", "T3_POLYMER_FAMILY")
        assert len(dec_c.level2_families) >= 1
        l2_low = " ".join(dec_c.level2_families).lower()
        assert "cellulose" in l2_low
        assert not any(tok in l2_low for tok in ("polyolefin", "polyester", "acrylic", "polycarbonate", "nhựa"))
        assert "Nhựa" not in ep_c.verdict_label_vi
        html_8d = generate_8d_report_html(
            mode="single",
            payload={
                "filename": "cellulose_probe.0",
                "level1": asdict(l1_c),
                "decision": asdict(dec_c),
                "plot": {"wn": sp_c.wavenumbers[::10].tolist(), "y": sp_c.corrected[::10].tolist(), "masks": []},
            },
            meta=Report8DMetadata(case_id="8D-V010-CELL", source_sha256="0" * 64),
        )
        assert "Cellulose" in html_8d

    # 2. Anhydrous Al2O3 ranks alumina_oxide #1 and is safely capped at T2_CHEMICAL_SUBCLASS
    #    under the v3.0 Vibrational-DOF Identifiability Law (no plastic leakage).
    wn_al, y_al = make_synthetic_spectrum(peaks=[(745.0, 0.95, 145.0), (595.0, 0.84, 130.0)], wn_min=400.0, noise_sigma=0.001, seed=1003)
    _, dec_al = analyze_spectrum_full(condition_spectrum(wn_al, y_al, modality="diamond_atr"))
    assert dec_al.expert_protocol is not None
    assert dec_al.expert_protocol.verdict_tier == "T2_CHEMICAL_SUBCLASS"
    assert dec_al.expert_protocol.top_candidates[0]["species_id"] == "alumina_oxide"
    assert dec_al.expert_protocol.uncertainty_decomposition.get("v30_low_dof_inorganic_capped") is True
    assert not any(tok in " ".join(dec_al.level2_families).lower() for tok in ("polyolefin", "polyester", "acrylic", "polycarbonate"))

    # 3. Unlisted OOD spectrum (Polyphosphazene) abstains -> L2 must be empty (zero split-brain plastic guess)
    wn_ood, y_ood = make_synthetic_spectrum(
        peaks=[(1242.0, 1.00, 35.0), (1165.0, 0.82, 26.0), (956.0, 0.65, 24.0), (748.0, 0.58, 22.0), (590.0, 0.45, 25.0)],
        wn_min=500.0, noise_sigma=0.001, seed=1004,
    )
    _, dec_ood = analyze_spectrum_full(condition_spectrum(wn_ood, y_ood, modality="diamond_atr"))
    assert dec_ood.expert_protocol is not None
    assert dec_ood.expert_protocol.verdict_tier in ("T1_DE_NOVO_STRUCTURAL_SKETCH", "T2_CHEMICAL_SUBCLASS")
    assert dec_ood.level2_families == []


def test_v010_50_archetype_inorganic_spectroscopy_and_mct_oxyanion_guard() -> None:
    from spectra_axiom.epistemic_engine import LOW_DOF_INORGANIC_SPECIES
    from spectra_axiom.spectroscopic_ontology import build_spectroscopic_ontology

    ont = build_spectroscopic_ontology()
    assert len(ont) == 69
    assert len({a.family_id for a in ont}) == 43

    inorganic_cases = [
        ("barium_sulfate_barite", "inorganic_sulfate", [(1184, 0.68, 36), (1116, 0.92, 34), (1076, 0.96, 34), (982, 0.24, 16), (636, 0.52, 18), (608, 0.64, 18)], 400.0),
        ("calcium_sulfate_gypsum", "inorganic_sulfate", [(3545, 0.62, 42), (3405, 0.78, 52), (1684, 0.26, 18), (1621, 0.54, 22), (1116, 0.98, 64), (669, 0.46, 20), (602, 0.52, 20)], 400.0),
        ("calcium_phosphate_apatite", "inorganic_phosphate", [(1090, 0.46, 36), (1036, 0.98, 56), (962, 0.16, 14), (602, 0.54, 22), (564, 0.62, 22)], 400.0),
        ("talc_magnesium_silicate", "silicate_mineral", [(3676, 0.22, 12), (1016, 0.98, 52), (669, 0.58, 22), (465, 0.44, 24)], 400.0),
        ("quartz_crystalline_silica", "silicate_mineral", [(1082, 0.98, 72), (798, 0.36, 18), (778, 0.32, 16), (694, 0.18, 14), (460, 0.55, 34)], 400.0),
        ("dolomite_magnesium_carbonate", "carbonate_caco3", [(1436, 0.96, 78), (881, 0.54, 14), (728, 0.32, 12)], 400.0),
        ("basic_magnesium_carbonate_aragonite", "carbonate_caco3", [(3648, 0.46, 18), (3514, 0.44, 48), (1480, 0.94, 42), (1422, 0.92, 46), (854, 0.36, 14), (704, 0.34, 16)], 400.0),
        ("sodium_bicarbonate", "inorganic_bicarbonate", [(1658, 0.58, 36), (1614, 0.78, 36), (1455, 0.62, 40), (1395, 0.72, 44), (1302, 0.64, 34), (996, 0.68, 26), (836, 0.66, 18), (696, 0.62, 20)], 400.0),
        ("metal_hydroxide_ath", "alumina_hydroxide", [(3620, 0.48, 22), (3526, 0.72, 28), (3454, 0.86, 36), (3390, 0.52, 34), (1022, 0.94, 52), (970, 0.46, 36), (745, 0.60, 68), (555, 0.52, 55)], 400.0),
        ("magnesium_hydroxide_mdh", "alumina_hydroxide", [(3698, 0.95, 16), (445, 0.88, 65)], 400.0),
        ("titanium_dioxide_tio2", "inorganic_oxide", [(540, 0.96, 155)], 400.0),
        ("iron_oxide_ferrite", "inorganic_oxide", [(548, 0.96, 48), (468, 0.84, 42)], 400.0),
        ("inorganic_nitrate", "inorganic_nitrate", [(1382, 0.98, 56), (836, 0.42, 12)], 400.0),
    ]
    for i, (exp_sp, exp_fam, pks, wn_min) in enumerate(inorganic_cases):
        wn, y = make_synthetic_spectrum(peaks=pks, wn_min=wn_min, noise_sigma=0.001, seed=1010 + i)
        _, dec = analyze_spectrum_full(condition_spectrum(wn, y, modality="diamond_atr"))
        ep = dec.expert_protocol
        assert ep is not None
        assert ep.top_candidates[0]["species_id"] == exp_sp, f"{exp_sp} ranked behind {ep.top_candidates[0]['species_id']}"
        if exp_sp in LOW_DOF_INORGANIC_SPECIES and exp_sp != "metal_hydroxide_ath":
            assert ep.verdict_tier == "T2_CHEMICAL_SUBCLASS", f"{exp_sp} should be T2-capped, got {ep.verdict_tier}"
            assert ep.uncertainty_decomposition.get("v30_low_dof_inorganic_capped") is True
        else:
            assert ep.verdict_tier in ("T4_EXACT_SPECIES", "T3_POLYMER_FAMILY"), f"{exp_sp} got {ep.verdict_tier}"
            assert ep.family_id == exp_fam, f"{exp_sp} got family {ep.family_id}"

    # MCT 650 cm^-1 guard: single 1020 cm^-1 peak must NOT falsely classify as calcium_phosphate_apatite
    wn_mct, y_mct = make_synthetic_spectrum(peaks=[(1018.0, 0.96, 55.0)], wn_min=650.0, noise_sigma=0.001, seed=1030)
    _, dec_mct = analyze_spectrum_full(condition_spectrum(wn_mct, y_mct, modality="micro_mct"))
    assert dec_mct.expert_protocol is not None
    assert dec_mct.expert_protocol.family_id != "inorganic_phosphate"


def test_v010_inorganic_composite_peeling_pp_baso4_and_pp_talc() -> None:
    # 1. Polypropylene + BaSO4 Barite filler
    pp_baso4 = [
        (2954.0, 0.78, 34.0), (2918.0, 0.72, 28.0), (2838.0, 0.40, 22.0),
        (1456.0, 0.48, 22.0), (1376.0, 0.54, 16.0), (998.0, 0.24, 14.0), (973.0, 0.28, 14.0),
        (1184.0, 0.62, 36.0), (1116.0, 0.86, 34.0), (1076.0, 0.90, 34.0),
        (982.0, 0.22, 16.0), (636.0, 0.48, 18.0), (608.0, 0.58, 18.0),
    ]
    wn1, y1 = make_synthetic_spectrum(peaks=pp_baso4, wn_min=400.0, noise_sigma=0.001, seed=1040)
    _, dec1 = analyze_spectrum_full(condition_spectrum(wn1, y1, modality="diamond_atr"))
    ep1 = dec1.expert_protocol
    assert ep1 is not None and ep1.verdict_tier == "T3_COMPOSITE_BLEND" and ep1.composite_hypothesis is not None
    assert {c["family_id"] for c in ep1.composite_hypothesis.components} == {"polyolefin", "inorganic_sulfate"}

    # 2. Polypropylene + Talc filler
    pp_talc = [
        (3676.0, 0.22, 12.0), (2954.0, 0.78, 34.0), (2918.0, 0.72, 28.0), (2838.0, 0.40, 22.0),
        (1456.0, 0.48, 22.0), (1376.0, 0.54, 16.0),
        (1016.0, 0.94, 48.0), (669.0, 0.56, 20.0), (465.0, 0.40, 22.0),
    ]
    wn2, y2 = make_synthetic_spectrum(peaks=pp_talc, wn_min=400.0, noise_sigma=0.001, seed=1041)
    _, dec2 = analyze_spectrum_full(condition_spectrum(wn2, y2, modality="diamond_atr"))
    ep2 = dec2.expert_protocol
    assert ep2 is not None and ep2.verdict_tier == "T3_COMPOSITE_BLEND" and ep2.composite_hypothesis is not None
    assert {c["family_id"] for c in ep2.composite_hypothesis.components} == {"polyolefin", "silicate_mineral"}





