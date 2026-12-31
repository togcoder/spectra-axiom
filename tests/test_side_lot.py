"""Unit tests for side/lot first-principles Mid-IR & chemometric improvements in golden_lot.py and lab_tools.py."""

from __future__ import annotations

import numpy as np

from spectra_axiom.golden_lot import (
    GoldenLotEnvelope,
    _clue_for_peak,
    _detect_replicate_clusters,
    _is_aqueous_matrix,
    build_golden_lot_envelope,
)
from spectra_axiom.lab_tools import (
    _explain_wavenumber_vi,
    compare_spectra,
    subtract_reference_spectrum,
)
from spectra_axiom.opus_io import condition_spectrum


def _make_spectrum(
    peaks: list[tuple[float, float, float]],
    *,
    wn_min: float = 550.0,
    wn_max: float = 3950.0,
    n_pts: int = 1701,
    noise_sigma: float = 0.001,
    baseline_offset: float = 0.0,
    baseline_slope: float = 0.0,
    shift_cm1: float = 0.0,
    scale: float = 1.0,
    seed: int = 0,
    modality: str = "diamond_atr",
    name: str = "synth.0",
):
    rng = np.random.default_rng(seed)
    wn = np.linspace(wn_min, wn_max, n_pts)
    y = np.zeros_like(wn)
    for pos, height, fwhm in peaks:
        y += height / (1.0 + ((wn - (pos + shift_cm1)) / (fwhm / 2.0)) ** 2)
    y = scale * y + baseline_offset + baseline_slope * (wn - wn_min) / (wn_max - wn_min)
    if noise_sigma > 0.0:
        y = y + rng.normal(0.0, noise_sigma, size=wn.size)
    return condition_spectrum(wn, y, modality=modality, metadata={"file": name})


# ---------------------------------------------------------------------------
# Exp 1: Multi-Band Spectroscopic Confirmation & Honest Abstention
# ---------------------------------------------------------------------------


def test_exp1_golden_lot_clue_multiband_confirmation_and_abstention() -> None:
    # Confirmed multi-band signatures
    assert _clue_for_peak(1260.0, [1260.0, 1085.0, 798.0])[0] == "silicone_pdms"
    assert _clue_for_peak(1738.0, [1738.0, 1165.0])[0] == "ester_plasticizer"
    assert _clue_for_peak(1692.0, [1692.0])[0] == "oxidation_carbonyl"
    assert _clue_for_peak(1650.0, [1650.0, 1545.0])[0] == "amide_slip_agent"
    assert _clue_for_peak(875.0, [1425.0, 875.0])[0] == "carbonate_filler"
    assert _clue_for_peak(1015.0, [1015.0, 3676.0])[0] == "silicate_talc_silica"
    assert _clue_for_peak(700.0, [1602.0, 1495.0, 700.0])[0] == "aromatic_contaminant"
    assert _clue_for_peak(1030.0, [1030.0, 1698.0])[0] == "sulfoxide_aging"
    assert _clue_for_peak(1015.0, [1015.0, 1080.0, 3340.0])[0] == "carbohydrate_polysaccharide"
    assert _clue_for_peak(3008.0, [3008.0])[0] == "alkene_unsaturation"

    # Ambiguous lone peaks MUST honestly abstain as unassigned_trace_band
    assert _clue_for_peak(1050.0, [1050.0])[0] == "unassigned_trace_band"
    assert _clue_for_peak(700.0, [700.0])[0] == "unassigned_trace_band"
    assert _clue_for_peak(1165.0, [1165.0])[0] == "unassigned_trace_band"
    assert _clue_for_peak(1640.0, [1640.0])[0] == "unassigned_trace_band"
    assert _clue_for_peak(1430.0, [1430.0])[0] == "unassigned_trace_band"
    assert _clue_for_peak(1030.0, [1030.0])[0] == "unassigned_trace_band"
    assert _clue_for_peak(3012.0, [3012.0, 3350.0])[0] == "unassigned_trace_band"
    assert _clue_for_peak(2240.0, [2240.0, 2050.0])[0] == "unassigned_trace_band"


# ---------------------------------------------------------------------------
# Exp 2: Unsupervised Ward LOCO vs IID LOO Fallback & Matched IRLS-EMSC
# ---------------------------------------------------------------------------


def test_exp2_unsupervised_loco_cluster_detection_and_iid_fallback() -> None:
    rng = np.random.default_rng(2026)
    base_wn = np.linspace(600.0, 3800.0, 400)
    # Construct 4 well-separated brand clusters with 4 tight replicates each
    X_clustered = []
    for g in range(4):
        center = (
            0.8 * np.exp(-0.5 * ((base_wn - 2920.0) / 30.0) ** 2)
            + (0.45 + 0.14 * g) * np.exp(-0.5 * ((base_wn - 1740.0) / 25.0) ** 2)
            + (0.50 - 0.10 * g) * np.exp(-0.5 * ((base_wn - 1160.0) / 30.0) ** 2)
            + (0.20 + 0.08 * (g % 2)) * np.exp(-0.5 * ((base_wn - 1465.0) / 20.0) ** 2)
        )
        for _ in range(4):
            vec = center + rng.normal(0.0, 0.002, size=base_wn.size)
            vec /= np.linalg.norm(vec)
            X_clustered.append(vec)
    valid_m = np.ones(base_wn.size, dtype=bool)
    labels_c, n_grp_c, sil_c = _detect_replicate_clusters(np.vstack(X_clustered), valid_m)
    assert labels_c is not None
    assert n_grp_c == 4
    assert sil_c >= 0.38
    assert len(set(labels_c.tolist())) == 4

    # Construct 8 IID isotropic noisy lots -> should NOT fabricate clusters (returns None -> LOO fallback)
    base_vec = np.exp(-0.5 * ((base_wn - 1740.0) / 35.0) ** 2) + np.exp(-0.5 * ((base_wn - 2920.0) / 35.0) ** 2)
    X_iid = []
    for _ in range(8):
        vec = base_vec + rng.normal(0.0, 0.02, size=base_wn.size)
        vec /= np.linalg.norm(vec)
        X_iid.append(vec)
    labels_i, n_grp_i, _ = _detect_replicate_clusters(np.vstack(X_iid), valid_m)
    assert labels_i is None
    assert n_grp_i == 8


def test_exp2_loco_matched_irls_and_roundtrip_serialization() -> None:
    # Build 4 brands x 4 replicates of a polymer-like ester matrix with natural brand-to-brand ratio drift
    train_specs = []
    seed = 100
    for b_idx, (h1740, h1160, h1460) in enumerate([(0.82, 0.62, 0.42), (0.90, 0.56, 0.45), (0.76, 0.68, 0.39), (0.86, 0.60, 0.48)]):
        for r_idx in range(4):
            seed += 1
            train_specs.append(
                _make_spectrum(
                    [
                        (2920.0, 0.95, 28.0),
                        (2852.0, 0.72, 24.0),
                        (1740.0, h1740, 24.0),
                        (1460.0, h1460, 20.0),
                        (1160.0, h1160, 32.0),
                        (722.0, 0.30, 18.0),
                    ],
                    noise_sigma=0.0012,
                    baseline_offset=0.004 * r_idx,
                    baseline_slope=0.006 * (b_idx - 1.5),
                    shift_cm1=0.3 * (r_idx - 1.5),
                    scale=0.92 + 0.05 * r_idx,
                    seed=seed,
                    name=f"brand{b_idx}_rep{r_idx}.0",
                )
            )

    env = build_golden_lot_envelope(train_specs, envelope_id="test_loco_irls", material_name="Ester Matrix")
    assert env.metadata.get("cross_validation", {}).get("mode") == "LOCO"
    assert isinstance(env.metadata.get("irls_calibration"), dict)
    assert isinstance(env.metadata.get("dual_domain"), dict)
    assert env.metadata["dual_domain"]["mode"] == "d2_fingerprint"

    # Unseen 5th normal brand (interpolated ratios + shift + baseline) MUST NOT be rejected under OLS or IRLS
    unseen_good = _make_spectrum(
        [
            (2920.0, 0.95, 28.0),
            (2852.0, 0.72, 24.0),
            (1740.0, 0.84, 24.0),
            (1460.0, 0.43, 20.0),
            (1160.0, 0.61, 32.0),
            (722.0, 0.30, 18.0),
        ],
        noise_sigma=0.0012,
        baseline_offset=0.008,
        baseline_slope=-0.005,
        shift_cm1=0.4,
        scale=1.08,
        seed=501,
        name="unseen_good.0",
    )
    dec_ols = env.evaluate(unseen_good, use_irls_emsc=False)
    dec_irls = env.evaluate(unseen_good, use_irls_emsc=True)
    assert dec_ols.verdict != "FAIL_OUT_OF_SPEC"
    assert dec_irls.verdict != "FAIL_OUT_OF_SPEC"

    # Silicone-contaminated unseen lot MUST be FAIL_OUT_OF_SPEC under both OLS and IRLS, with PDMS named
    contam = _make_spectrum(
        [
            (2920.0, 0.95, 28.0),
            (2852.0, 0.72, 24.0),
            (1740.0, 0.84, 24.0),
            (1460.0, 0.43, 20.0),
            (1160.0, 0.61, 32.0),
            (722.0, 0.30, 18.0),
            (1260.0, 0.16, 14.0),
            (1080.0, 0.20, 38.0),
            (798.0, 0.18, 22.0),
        ],
        noise_sigma=0.0012,
        seed=502,
        name="contam_pdms.0",
    )
    dec_c_ols = env.evaluate(contam, use_irls_emsc=False)
    dec_c_irls = env.evaluate(contam, use_irls_emsc=True)
    assert dec_c_ols.verdict == "FAIL_OUT_OF_SPEC"
    assert dec_c_irls.verdict == "FAIL_OUT_OF_SPEC"
    assert any(a.chemical_clue_id == "silicone_pdms" for a in dec_c_ols.localized_anomalies)

    # Full JSON dict round-trip preserves irls_calibration & dual_domain
    payload = env.to_dict()
    env_rt = GoldenLotEnvelope.from_dict(payload)
    assert env_rt.metadata.get("irls_calibration") == env.metadata.get("irls_calibration")
    assert env_rt.metadata.get("dual_domain") == env.metadata.get("dual_domain")
    assert env_rt.evaluate(contam, use_irls_emsc=True).verdict == "FAIL_OUT_OF_SPEC"

    # Backward compatibility with legacy v1.2.0 envelope dict lacking irls_calibration and dual_domain
    legacy_payload = env.to_dict()
    legacy_payload["metadata"] = {"algorithm": "OptC_ExactShift_EMSC_SignedGLRT"}
    env_legacy = GoldenLotEnvelope.from_dict(legacy_payload)
    assert env_legacy.evaluate(unseen_good, use_irls_emsc=False).verdict in ("PASS", "WARNING", "FAIL_OUT_OF_SPEC")
    assert env_legacy.evaluate(contam, use_irls_emsc=True).verdict == "FAIL_OUT_OF_SPEC"


# ---------------------------------------------------------------------------
# Exp 3: Dual-Domain Mid-IR Monitoring (d2_fingerprint & aqueous_window)
# ---------------------------------------------------------------------------


def test_exp3_dual_domain_aqueous_detection_and_solute_sensitivity() -> None:
    # Build an aqueous matrix (dominant H2O O-H ~3350 & H-O-H ~1640 + weak solute bands in 1000-1420)
    aq_train = []
    for i in range(6):
        w_scale = 0.85 + 0.06 * i
        aq_train.append(
            _make_spectrum(
                [
                    (3340.0, 0.95 * w_scale, 360.0),
                    (1640.0, 0.42 * w_scale, 95.0),
                    (1055.0, 0.065, 45.0),
                    (1105.0, 0.040, 40.0),
                    (1415.0, 0.025, 35.0),
                ],
                noise_sigma=0.0005,
                seed=700 + i,
                name=f"aq_good_{i}.0",
            )
        )
    env_aq = build_golden_lot_envelope(aq_train, envelope_id="test_aq", material_name="Aqueous Solution")
    assert _is_aqueous_matrix(env_aq.wn_grid, env_aq.mu, env_aq.valid_mask) is True
    assert env_aq.metadata["dual_domain"]["mode"] == "aqueous_window"

    # Unseen good with water-band amplitude drift stays non-rejected
    aq_good = _make_spectrum(
        [
            (3340.0, 0.92, 360.0),
            (1640.0, 0.41, 95.0),
            (1055.0, 0.064, 45.0),
            (1105.0, 0.040, 40.0),
            (1415.0, 0.025, 35.0),
        ],
        noise_sigma=0.0005,
        seed=799,
        name="aq_unseen_good.0",
    )
    assert env_aq.evaluate(aq_good).verdict != "FAIL_OUT_OF_SPEC"

    # Solute-profile adulteration inside 950-1500 cm^-1 MUST be caught
    aq_adul = _make_spectrum(
        [
            (3340.0, 0.92, 360.0),
            (1640.0, 0.41, 95.0),
            (1055.0, 0.045, 45.0),
            (1030.0, 0.055, 38.0),
            (1105.0, 0.040, 40.0),
            (1415.0, 0.025, 35.0),
        ],
        noise_sigma=0.0005,
        seed=800,
        name="aq_solute_shift.0",
    )
    assert env_aq.evaluate(aq_adul).verdict == "FAIL_OUT_OF_SPEC"

    # Outside-window change (e.g. added amide/ester band at 1740 + 1545) MUST ALSO still be caught
    aq_out = _make_spectrum(
        [
            (3340.0, 0.92, 360.0),
            (1640.0, 0.41, 95.0),
            (1740.0, 0.12, 26.0),
            (1545.0, 0.10, 32.0),
            (1055.0, 0.064, 45.0),
            (1105.0, 0.040, 40.0),
            (1415.0, 0.025, 35.0),
        ],
        noise_sigma=0.0005,
        seed=801,
        name="aq_outside_band.0",
    )
    assert env_aq.evaluate(aq_out).verdict == "FAIL_OUT_OF_SPEC"


# ---------------------------------------------------------------------------
# Exp 4: lab_tools Multi-Band Abstention, Projection Differencing & Dilution Guard
# ---------------------------------------------------------------------------


def test_exp4_lab_tools_multiband_abstention_and_dilution_guard() -> None:
    abstain = "Vùng dấu vân tay đặc thù (cần đối chiếu cấu tử)"

    # Multi-band confirmation vs abstention
    assert _explain_wavenumber_vi(1168.0, [1168.0, 606.0]) == abstain  # No false PTFE from far-IR ripple
    assert "Teflon" in _explain_wavenumber_vi(1152.0, [1152.0, 1210.0, 638.0])  # True PTFE doublet + wag
    assert _explain_wavenumber_vi(1744.0, [1744.0, 2924.0, 1028.0]) == abstain  # No lone ester without C-O
    assert "Ester" in _explain_wavenumber_vi(1740.0, [1740.0, 1165.0])  # True ester C=O + C-O
    assert _explain_wavenumber_vi(3016.0, [3016.0]) == abstain  # No water-wing false alkene
    assert _explain_wavenumber_vi(620.0, [620.0, 690.0, 3350.0]) == abstain  # No aqueous false PVC
    assert "C–Cl" in _explain_wavenumber_vi(620.0, [620.0, 1255.0])  # True PVC C-Cl + CH-Cl wag
    assert "Cellulose" in _explain_wavenumber_vi(1015.0, [1015.0, 1080.0])  # True pyranose C-O-C doublet
    assert _explain_wavenumber_vi(1134.0, [1134.0, 1102.0]) == abstain  # Non-pyranose >1100 doublet abstains

    # Beer-Lambert dilution guard in compare_spectra:
    # Matrix B has lipid ester (1744 + 1165) + C-H; Mixture A = 0.75 * B + 0.25 * carbohydrate (1015 + 1080 + 3350)
    base_b = [(2922.0, 0.85, 28.0), (2852.0, 0.60, 24.0), (1744.0, 0.75, 24.0), (1462.0, 0.35, 20.0), (1165.0, 0.55, 32.0)]
    starch = [(3350.0, 0.38, 220.0), (1080.0, 0.32, 34.0), (1015.0, 0.70, 36.0)]
    sp_b = _make_spectrum(base_b, noise_sigma=0.001, seed=901, name="pure_matrix.0")
    sp_a = _make_spectrum(
        [(p, 0.75 * h, w) for p, h, w in base_b] + starch,
        noise_sigma=0.001,
        seed=902,
        name="starch_adulterated.0",
    )
    cmp_rep = compare_spectra(sp_a, sp_b)
    assert cmp_rep.verdict in ("BATCH_DRIFT_WARNING", "SIMILAR_FAMILY_DIFFERENT_FORMULA", "DIFFERENT_MATERIAL")
    # Added carbohydrate MUST appear in excess_in_a with carbohydrate hint
    assert any("Cellulose" in p["hint_vi"] or "O–H" in p["hint_vi"] for p in cmp_rep.excess_in_a)
    # Diluted native ester peaks of B in excess_in_b MUST abstain (not hallucinate foreign ester contaminant)
    for p in cmp_rep.excess_in_b:
        assert "Ester" not in p["hint_vi"]

    # Subtraction also recovers carbohydrate cleanly without false ester naming
    _, sub_rep = subtract_reference_spectrum(sp_a, sp_b)
    assert sub_rep.residual_detected is True
    assert any("Cellulose" in p["hint_vi"] or "O–H" in p["hint_vi"] for p in sub_rep.top_residual_peaks_cm1)
