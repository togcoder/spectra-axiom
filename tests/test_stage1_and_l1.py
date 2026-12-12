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


def test_gui_app_v03_endpoints_and_local_basis_builder() -> None:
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
            assert b"v0.3 Frontier Lab" in body
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/demo", timeout=10) as r:
            assert r.status == 200
            items = json.loads(r.read().decode("utf-8"))
            assert len(items) == 3
            assert items[0]["decision"]["residual"]["explained_r2"] >= 0.85
            assert items[2]["decision"]["axioms"]["methacrylate_cure_state"] == "UNCURED_MONOMER"
            assert len(items[0]["plot"]["wn"]) > 50

        # Test 1-click Local Basis Builder with synthetic JCAMP .0 file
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
            assert built["basis_json"]["atoms"][0]["slot_id"] == "acrylic"
    finally:
        server.shutdown()
        server.server_close()
