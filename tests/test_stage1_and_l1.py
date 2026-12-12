"""Unit tests for Stage 1 OPUS conditioning and Stage 2 mask-aware Level 1 rules."""

from __future__ import annotations

import numpy as np

from spectra_axiom.cli import make_synthetic_spectrum
from spectra_axiom.opus_io import condition_spectrum, transmittance_to_absorbance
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
    assert wn[0] > wn[-1]  # Descending input (Bruker order)

    spec = condition_spectrum(wn, y, modality="transmission")
    assert np.all(np.diff(spec.wavenumbers) > 0)
    # CO2 center is masked; isocyanate at 2270 cm^-1 stays valid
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
            (1260.0, 0.22, 16.0),
            (1080.0, 0.32, 50.0),
            (875.0, 0.15, 14.0),
            (800.0, 0.25, 25.0),
        ],
        wn_min=750.0,  # Cuts off 712 cm^-1 CaCO3 v4 band
        seed=13,
    )
    spec = condition_spectrum(wn, y, modality="micro_mct")
    report = evaluate_level1_rules(spec)
    by_id = {f.group_id: f for f in report.findings}

    assert by_id["siloxane_pdms"].status == "PRESENT"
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
