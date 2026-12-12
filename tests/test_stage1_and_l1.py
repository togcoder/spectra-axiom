"""Unit tests for Stage 1 OPUS/JCAMP conditioning and Stage 2 local-peak mask-aware Level 1 rules."""

from __future__ import annotations

from pathlib import Path
import numpy as np

from spectra_axiom.cli import make_synthetic_spectrum
from spectra_axiom.opus_io import condition_spectrum, load_opus_file, transmittance_to_absorbance
from spectra_axiom.rules_l1 import evaluate_level1_rules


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
    # Weak paraffin wax (ymax ~ 0.025) should still trigger aliphatic_ch via relative height
    wn, y_wax = make_synthetic_spectrum(
        peaks=[(2918.0, 0.025, 20.0), (2850.0, 0.017, 14.0), (1464.0, 0.006, 20.0)],
        noise_sigma=0.0001,
        seed=16,
    )
    rep_wax = evaluate_level1_rules(condition_spectrum(wn, y_wax, modality="transmission"))
    by_id_wax = {f.group_id: f for f in rep_wax.findings}
    assert by_id_wax["aliphatic_ch"].status == "PRESENT"
    assert by_id_wax["siloxane_pdms"].status == "ABSENT"

    # Inorganic silica (strong 1090 cm^-1, no 1260 cm^-1 Si-CH3) -> silicate_inorganic, NOT siloxane_pdms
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


def test_stage3_unmixing_mixture_and_posthoc_bom_and_basis_json(tmp_path: Path) -> None:
    from spectra_axiom.unmix import (
        analyze_spectrum_full,
        build_default_physics_basis,
        load_basis_json,
        save_basis_json,
    )

    # Synthetic 2-component composite: PP + Silicate filler
    wn, y = make_synthetic_spectrum(
        peaks=[
            (2954.0, 0.55, 45.0),
            (2918.0, 0.48, 28.0),
            (2838.0, 0.25, 20.0),
            (1456.0, 0.20, 22.0),
            (1376.0, 0.22, 14.0),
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

    _, dec_match = analyze_spectrum_full(
        spec, basis=reloaded, bom_expected_slots=["polyolefin", "silicate_mineral"]
    )
    found_slots = {c.slot_id for c in dec_match.components}
    assert "polyolefin" in found_slots
    assert "silicate_mineral" in found_slots
    assert dec_match.residual.explained_r2 >= 0.90
    assert not dec_match.residual.open_set_flag
    assert dec_match.bom_status == "BOM_CONSISTENT"

    _, dec_mismatch = analyze_spectrum_full(
        spec, basis=reloaded, bom_expected_slots=["polycarbonate"]
    )
    assert dec_mismatch.bom_status == "BOM_UNEXPECTED_MATERIAL"


def test_stage4_open_set_aqueous_contaminant_flagged() -> None:
    from spectra_axiom.unmix import analyze_spectrum_full

    # Aqueous moisture spectrum (broad O-H 3360 + H-O-H 1640 cm^-1, absent from polymer basis)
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


def test_gui_app_offline_http_endpoints() -> None:
    import json
    import threading
    import urllib.request

    from spectra_axiom.gui_app import create_server

    server = create_server(port=0)
    port = server.server_address[1]
    t = threading.Thread(target=server.serve_forever, daemon=True)
    t.start()
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/", timeout=5) as r:
            assert r.status == 200
            assert b"Spectra-Axiom" in r.read()
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/demo", timeout=10) as r:
            assert r.status == 200
            items = json.loads(r.read().decode("utf-8"))
            assert len(items) == 2
            assert items[0]["decision"]["residual"]["explained_r2"] >= 0.85
            assert len(items[0]["plot"]["wn"]) > 50
    finally:
        server.shutdown()
        server.server_close()
