"""Unit tests for side/lot first-principles Mid-IR & chemometric improvements in golden_lot.py and lab_tools.py."""

from __future__ import annotations

from dataclasses import asdict

import numpy as np

from spectra_axiom.agent_protocol import MCP_TOOLS
from spectra_axiom.cli import _format_comparison, _format_subtraction
from spectra_axiom.golden_lot import (
    GoldenLotEnvelope,
    _clue_for_peak,
    _detect_replicate_clusters,
    build_golden_lot_envelope,
)
from spectra_axiom.lab_tools import (
    _explain_wavenumber_vi,
    compare_spectra,
    subtract_reference_spectrum,
)
from spectra_axiom.opus_io import condition_spectrum
from spectra_axiom.report_8d import generate_8d_report_html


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
# Exp 1: Multi-Band Spectroscopic Confirmation, PTFE CH/OH Guard & Abstention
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

    # Fluoropolymer / PTFE: true perfluorinated CF2 doublet (1140-1170 + 1195-1235) + wag (615-650) with NO C-H/O-H
    assert _clue_for_peak(1152.0, [1152.0, 1210.0, 638.0])[0] == "fluoropolymer_ptfe"
    assert _clue_for_peak(1210.0, [1152.0, 1210.0, 638.0])[0] == "fluoropolymer_ptfe"
    # Hydrocarbon/alkyd/acrylic coatings with aliphatic C-H (2842-2970) or broad O-H (3180-3580) MUST NOT trigger PTFE
    assert _clue_for_peak(1152.0, [1152.0, 1210.0, 638.0, 2925.0])[0] != "fluoropolymer_ptfe"
    assert _clue_for_peak(1152.0, [1152.0, 1210.0, 638.0, 3380.0])[0] != "fluoropolymer_ptfe"
    # Single C-O band + far-IR ripple without CF2 doublet MUST NOT trigger PTFE
    assert _clue_for_peak(1165.0, [1165.0, 625.0])[0] != "fluoropolymer_ptfe"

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
# Exp 2: Clean Cross-Validated PCA T² + Q (Strong-Replicate LOCO & IID LOO)
# ---------------------------------------------------------------------------


def test_exp2_unsupervised_loco_cluster_detection_and_iid_fallback() -> None:
    rng = np.random.default_rng(2026)
    base_wn = np.linspace(600.0, 3800.0, 400)
    # Construct 4 well-separated brand clusters with 4 tight technical replicates each (silhouette >= 0.70)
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
    assert sil_c >= 0.70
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


def test_exp2_cv_pca_t2q_loco_irls_and_roundtrip_serialization() -> None:
    # Build 4 brands x 4 tight technical replicates with natural brand-to-brand ratio drift
    train_specs = []
    seed = 100
    for b_idx, (h1740, h1160, h1460) in enumerate(
        [(0.82, 0.62, 0.42), (0.94, 0.50, 0.48), (0.72, 0.72, 0.36), (0.88, 0.58, 0.52)]
    ):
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
                    noise_sigma=0.0010,
                    baseline_offset=0.003 * r_idx,
                    baseline_slope=0.004 * (b_idx - 1.5),
                    shift_cm1=0.25 * (r_idx - 1.5),
                    scale=0.94 + 0.04 * r_idx,
                    seed=seed,
                    name=f"brand{b_idx}_rep{r_idx}.0",
                )
            )

    env = build_golden_lot_envelope(train_specs, envelope_id="test_cv_pca_loco", material_name="Ester Matrix")
    assert env.metadata.get("detector") == "CV_PCA_T2_Q"
    assert env.metadata.get("cross_validation", {}).get("mode") == "LOCO"
    assert "dual_domain" not in env.metadata  # Redundant stacked dual-domain layer deleted

    # Unseen 5th normal brand (interpolated ratios + shift) MUST NOT be rejected under OLS or IRLS
    unseen_good = _make_spectrum(
        [
            (2920.0, 0.95, 28.0),
            (2852.0, 0.72, 24.0),
            (1740.0, 0.84, 24.0),
            (1460.0, 0.44, 20.0),
            (1160.0, 0.60, 32.0),
            (722.0, 0.30, 18.0),
        ],
        noise_sigma=0.0010,
        baseline_offset=0.005,
        baseline_slope=-0.004,
        shift_cm1=0.4,
        scale=1.08,
        seed=501,
        name="unseen_good.0",
    )
    dec_ols = env.evaluate(unseen_good, use_irls_emsc=False)
    dec_irls = env.evaluate(unseen_good, use_irls_emsc=True)
    assert dec_ols.verdict != "FAIL_OUT_OF_SPEC"
    assert dec_irls.verdict != "FAIL_OUT_OF_SPEC"
    assert dec_ols.hotelling_t2 == dec_irls.hotelling_t2
    assert dec_ols.q_residual == dec_irls.q_residual

    # Silicone-contaminated unseen lot MUST be FAIL_OUT_OF_SPEC under both OLS and IRLS, with PDMS named
    contam = _make_spectrum(
        [
            (2920.0, 0.95, 28.0),
            (2852.0, 0.72, 24.0),
            (1740.0, 0.84, 24.0),
            (1460.0, 0.44, 20.0),
            (1160.0, 0.60, 32.0),
            (722.0, 0.30, 18.0),
            (1260.0, 0.16, 14.0),
            (1080.0, 0.20, 38.0),
            (798.0, 0.18, 22.0),
        ],
        noise_sigma=0.0010,
        seed=502,
        name="contam_pdms.0",
    )
    dec_c_ols = env.evaluate(contam, use_irls_emsc=False)
    dec_c_irls = env.evaluate(contam, use_irls_emsc=True)
    assert dec_c_ols.verdict == "FAIL_OUT_OF_SPEC"
    assert dec_c_irls.verdict == "FAIL_OUT_OF_SPEC"
    assert any(a.chemical_clue_id == "silicone_pdms" for a in dec_c_ols.localized_anomalies)
    assert any(a.chemical_clue_id == "silicone_pdms" for a in dec_c_irls.localized_anomalies)

    # Full JSON dict round-trip preserves detector & CV metadata and yields identical decisions
    payload = env.to_dict()
    env_rt = GoldenLotEnvelope.from_dict(payload)
    assert env_rt.metadata.get("detector") == "CV_PCA_T2_Q"
    assert env_rt.metadata.get("cross_validation") == env.metadata.get("cross_validation")
    assert env_rt.evaluate(contam, use_irls_emsc=True).verdict == "FAIL_OUT_OF_SPEC"

    # Backward compatibility with legacy v1.2.0 envelope dict
    legacy_payload = env.to_dict()
    legacy_payload["metadata"] = {"algorithm": "OptC_ExactShift_EMSC_SignedGLRT"}
    env_legacy = GoldenLotEnvelope.from_dict(legacy_payload)
    assert env_legacy.evaluate(unseen_good, use_irls_emsc=False).verdict in ("PASS", "WARNING", "FAIL_OUT_OF_SPEC")
    assert env_legacy.evaluate(contam, use_irls_emsc=True).verdict == "FAIL_OUT_OF_SPEC"


# ---------------------------------------------------------------------------
# R6 Phase 2: Removal of Hardcoded 0.80 Correlation Floor
# ---------------------------------------------------------------------------


def test_r6_no_080_correlation_floor_on_broad_authentic_lot_dispersion() -> None:
    """Authentic multi-lot material spanning legitimate 2-component filler/matrix variance (r ~ 0.65-0.78)
    MUST NOT trigger QC_CORRELATION_FAIL under the removed 0.80 floor, while true foreign chemistry fails."""
    train_specs = []
    # 15 IID authentic lots (>= MIN_REFERENCE_SPECTRA=15) spanning a broad legitimate plasticizer/filler ratio along 1 PC
    for i, frac in enumerate(np.linspace(0.02, 0.98, 15)):
        train_specs.append(
            _make_spectrum(
                [
                    (2920.0, 0.05 + 0.95 * frac, 30.0),
                    (1735.0, 0.04 + 0.96 * frac, 26.0),
                    (1425.0, 1.00 - 0.95 * frac, 55.0),
                    (875.0, 0.65 - 0.60 * frac, 18.0),
                    (615.0, 0.12, 22.0),
                ],
                noise_sigma=0.002,
                seed=1100 + i,
                name=f"authentic_lot_{i}.0",
            )
        )

    env = build_golden_lot_envelope(train_specs, envelope_id="test_wide_lots", material_name="Filled Polymer")
    assert env.metadata.get("cross_validation", {}).get("mode") == "LOO"
    assert env.min_pearson_r < 0.80  # No hardcoded 0.80 floor

    # Extreme authentic endpoint inside the legitimate 1-PC manifold with r well below 0.80 against mean
    unseen_authentic = _make_spectrum(
        [
            (2920.0, 0.05 + 0.95 * 0.96, 30.0),
            (1735.0, 0.04 + 0.96 * 0.96, 26.0),
            (1425.0, 1.00 - 0.95 * 0.96, 55.0),
            (875.0, 0.65 - 0.60 * 0.96, 18.0),
            (615.0, 0.12, 22.0),
        ],
        noise_sigma=0.002,
        seed=1199,
        name="unseen_authentic_high_plasticizer.0",
    )
    dec_ok = env.evaluate(unseen_authentic)
    assert dec_ok.pearson_r < 0.80
    assert "QC_CORRELATION_FAIL" not in dec_ok.diagnostic_codes
    assert dec_ok.verdict != "FAIL_OUT_OF_SPEC"

    # Foreign nitrile / silicone contaminant off the training subspace MUST still be caught via Q
    foreign = _make_spectrum(
        [
            (2920.0, 0.65, 30.0),
            (1735.0, 0.58, 26.0),
            (1425.0, 0.55, 55.0),
            (875.0, 0.33, 18.0),
            (615.0, 0.40, 22.0),
            (1260.0, 0.35, 16.0),
            (1085.0, 0.45, 36.0),
            (800.0, 0.35, 22.0),
        ],
        noise_sigma=0.002,
        seed=1200,
        name="foreign_contam.0",
    )
    dec_bad = env.evaluate(foreign)
    assert dec_bad.verdict == "FAIL_OUT_OF_SPEC"
    assert "QC_Q_RESIDUAL_FAIL" in dec_bad.diagnostic_codes


# ---------------------------------------------------------------------------
# R6 Phase 2: Manual-Only Two-Spectrum Compare & Subtract (NO Lot Verdicts)
# ---------------------------------------------------------------------------


def test_r6_compare_subtract_manual_only_no_lot_verdict_contract() -> None:
    base = [(2922.0, 0.85, 28.0), (2852.0, 0.60, 24.0), (1740.0, 0.75, 24.0), (1462.0, 0.35, 20.0), (1165.0, 0.55, 32.0)]
    sp_a = _make_spectrum(base + [(1260.0, 0.22, 16.0), (1085.0, 0.25, 34.0)], noise_sigma=0.001, seed=1301, name="sample_a.0")
    sp_b = _make_spectrum(base, noise_sigma=0.001, seed=1302, name="sample_b.0")

    cmp_rep = compare_spectra(sp_a, sp_b, label_a="sample_a.0", label_b="sample_b.0")
    _, sub_rep = subtract_reference_spectrum(sp_a, sp_b)

    # Explicit non-lot metadata flags and scope notices on both dataclasses
    for rep in (cmp_rep, sub_rep):
        assert rep.manual_comparison_only is True
        assert rep.lot_qc_applicable is False
        assert "KHÔNG dùng để kết luận lô" in rep.scope_notice_vi
        assert "NOT a lot pass/fail verdict" in rep.scope_notice_en

    # Forbidden lot-verdict phrasing MUST NOT appear in summary_vi or verdict_vi
    forbidden_lot_phrases = ("trôi lô", "lệch lô", "đạt lô", "lô đạt", "lô lỗi", "biến thiên lô")
    for text in (cmp_rep.summary_vi, cmp_rep.verdict_vi, sub_rep.summary_vi):
        low = text.lower()
        for phrase in forbidden_lot_phrases:
            assert phrase not in low, f"Unexpected lot-verdict phrase '{phrase}' in: {text}"
        assert "không dùng để kết luận lô" in low

    # Display labels replace raw BATCH_DRIFT_WARNING in human-facing CLI & 8D HTML reports
    assert cmp_rep.display_label_vi and "không kết luận lô" in cmp_rep.display_label_vi.lower()
    assert cmp_rep.display_label_en and "not a lot verdict" in cmp_rep.display_label_en.lower()

    cli_cmp = _format_comparison(cmp_rep)
    assert "MANUAL TWO-SPECTRUM COMPARISON ONLY" in cli_cmp
    assert "NOT A LOT QC VERDICT" in cli_cmp
    assert "[BATCH_DRIFT_WARNING]" not in cli_cmp

    cli_sub = _format_subtraction(sub_rep)
    assert "MANUAL TWO-SPECTRUM INSPECTION ONLY" in cli_sub
    assert "NOT A LOT QC VERDICT" in cli_sub

    # 8D HTML report renders manual-only banner and avoids raw [BATCH_DRIFT_WARNING]
    html_cmp = generate_8d_report_html(mode="compare", payload=asdict(cmp_rep), lang="vi")
    assert "KHÔNG dùng để kết luận lô" in html_cmp
    assert "[BATCH_DRIFT_WARNING]" not in html_cmp

    # Agent protocol tool descriptions explicitly state manual-only non-lot scope
    tool_desc = {t["name"]: t["description"] for t in MCP_TOOLS}
    assert "NOT a lot pass/fail verdict" in tool_desc["compare_spectra"]
    assert "NOT a lot pass/fail verdict" in tool_desc["subtract_reference"]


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


# ---------------------------------------------------------------------------
# Round 7: Minimum Reference Count (N_min = 15), Unverified Caveat Everywhere,
# MultiSubtractionReport Manual-Only Fields, and 4-Lang UI Label Cleanup
# ---------------------------------------------------------------------------


def test_r7_min_reference_spectra_refusal_and_exact_shortfall(tmp_path) -> None:
    """Below MIN_REFERENCE_SPECTRA=15, golden_lot and folder helper MUST NOT emit PASS/WARNING/FAIL,
    and MUST state exact additional_spectra_needed plus NOT_VALIDATED / Chưa kiểm chứng."""
    from spectra_axiom.golden_lot import (
        LOT_QC_UNVERIFIED_PREFIX,
        LOT_QC_VALIDATION_STATUS,
        MIN_REFERENCE_SPECTRA,
        build_golden_lot_envelope,
    )
    from spectra_axiom.lab_tools import evaluate_folder_golden_lot

    assert MIN_REFERENCE_SPECTRA == 15
    base = [(2920.0, 0.90, 26.0), (2850.0, 0.65, 22.0), (1465.0, 0.45, 18.0), (720.0, 0.28, 14.0)]
    specs_16 = [
        _make_spectrum(base, noise_sigma=0.002, scale=0.96 + 0.005 * i, seed=2000 + i, name=f"ref_{i}.0")
        for i in range(16)
    ]
    probe_ok = _make_spectrum(base, noise_sigma=0.002, seed=2100, name="probe_ok.0")
    probe_bad = _make_spectrum(
        base + [(1260.0, 0.30, 14.0), (1085.0, 0.35, 32.0), (800.0, 0.25, 20.0)],
        noise_sigma=0.002,
        seed=2101,
        name="probe_bad.0",
    )

    # Check direct envelope refusal for n = 3, 5, 10, 14
    for n_ref in (3, 5, 10, 14):
        env = build_golden_lot_envelope(specs_16[:n_ref], envelope_id=f"pe_{n_ref}", material_name="PE_Ref")
        assert env.min_reference_spectra == 15
        assert env.has_sufficient_references is False
        assert env.additional_spectra_needed == 15 - n_ref
        assert env.validation_status == LOT_QC_VALIDATION_STATUS == "NOT_VALIDATED"

        for sp in (probe_ok, probe_bad):
            dec = env.evaluate(sp, sample_name=sp.metadata["file"])
            assert dec.verdict == "INSUFFICIENT_REFERENCE_SPECTRA"
            assert dec.verdict not in ("PASS", "WARNING", "FAIL_OUT_OF_SPEC")
            assert dec.lot_verdict_issued is False
            assert dec.n_reference_spectra == n_ref
            assert dec.min_reference_spectra == 15
            assert dec.additional_spectra_needed == 15 - n_ref
            assert dec.validation_status == "NOT_VALIDATED"
            assert "QC_INSUFFICIENT_REFERENCE_SPECTRA" in dec.diagnostic_codes
            assert "LOT_QC_NOT_VALIDATED" in dec.diagnostic_codes
            assert f"thêm ít nhất {15 - n_ref}" in dec.summary_vi
            assert LOT_QC_UNVERIFIED_PREFIX in dec.summary_vi
            assert f"{15 - n_ref} more" in dec.summary_en
            assert "NOT VALIDATED" in dec.summary_en

    # Check folder helper for n = 1, 2, 5 (below 3 must NOT crash; all < 15 must refuse)
    def _write_csv(path, sp):
        path.write_text(
            "wn,abs\n" + "\n".join(f"{w:.1f},{v:.5f}" for w, v in zip(sp.wavenumbers, sp.corrected)),
            encoding="utf-8",
        )

    probe_csv = tmp_path / "probe_bad.csv"
    _write_csv(probe_csv, probe_bad)

    for n_ref in (1, 2, 5):
        ref_dir = tmp_path / f"refs_{n_ref}"
        ref_dir.mkdir()
        for i in range(n_ref):
            _write_csv(ref_dir / f"r_{i}.csv", specs_16[i])
        res = evaluate_folder_golden_lot(ref_dir, material_name="PE_Lot", test_files=[probe_csv], lang="vi")
        assert res["n_train"] == n_ref
        assert res["min_reference_spectra"] == 15
        assert res["additional_spectra_needed"] == 15 - n_ref
        assert res["has_sufficient_references"] is False
        assert res["validation_status"] == "NOT_VALIDATED"
        assert LOT_QC_UNVERIFIED_PREFIX in res["validation_warning_vi"]
        d0 = res["decisions"][0]
        assert d0["verdict"] == "INSUFFICIENT_REFERENCE_SPECTRA"
        assert d0["lot_verdict_issued"] is False
        assert d0["additional_spectra_needed"] == 15 - n_ref
        assert f"thêm ít nhất {15 - n_ref}" in d0["summary_vi"]

    # At n = 15: verdict is issued AND carries NOT_VALIDATED / Chưa kiểm chứng
    env15 = build_golden_lot_envelope(specs_16[:15], envelope_id="pe_15", material_name="PE_Ref")
    assert env15.has_sufficient_references is True
    assert env15.additional_spectra_needed == 0
    dec_ok = env15.evaluate(probe_ok, sample_name="probe_ok.0")
    dec_bad = env15.evaluate(probe_bad, sample_name="probe_bad.0")
    assert dec_ok.lot_verdict_issued is True
    assert dec_ok.verdict in ("PASS", "WARNING")
    assert dec_bad.lot_verdict_issued is True
    assert dec_bad.verdict == "FAIL_OUT_OF_SPEC"
    for d in (dec_ok, dec_bad):
        assert d.validation_status == "NOT_VALIDATED"
        assert "LOT_QC_NOT_VALIDATED" in d.diagnostic_codes
        assert LOT_QC_UNVERIFIED_PREFIX in d.summary_vi
        assert "NOT VALIDATED" in d.summary_en


def test_r7_unverified_caveat_across_cli_api_mcp_provenance_8d_and_ui(tmp_path) -> None:
    """Every lot surface (CLI, REST API, MCP, Plant Provenance, 8D HTML, Web UI) must carry
    NOT_VALIDATED / Chưa kiểm chứng and surface exact shortfall below 15 reference spectra."""
    import base64
    import json
    import threading
    import urllib.request
    from pathlib import Path

    from spectra_axiom.agent_protocol import handle_mcp_message
    from spectra_axiom.cli import _format_golden_lot_cli
    from spectra_axiom.diagnostic_codes import render_diagnostic, verify_4lang_completeness
    from spectra_axiom.gui_app import create_server
    from spectra_axiom.lab_tools import evaluate_folder_golden_lot
    from spectra_axiom.plant_provenance import evaluate_plant_provenance

    assert verify_4lang_completeness() == {}
    assert "Chưa kiểm chứng" in render_diagnostic("LOT_QC_NOT_VALIDATED", "vi")
    assert "NOT VALIDATED" in render_diagnostic("LOT_QC_NOT_VALIDATED", "en")

    base = [(2920.0, 0.90, 26.0), (2850.0, 0.65, 22.0), (1465.0, 0.45, 18.0), (720.0, 0.28, 14.0)]

    def _write_csv(path, sp):
        path.write_text(
            "wn,abs\n" + "\n".join(f"{w:.1f},{v:.5f}" for w, v in zip(sp.wavenumbers, sp.corrected)),
            encoding="utf-8",
        )

    ref_dir_small = tmp_path / "refs_6"
    ref_dir_small.mkdir()
    for i in range(6):
        _write_csv(ref_dir_small / f"r_{i}.csv", _make_spectrum(base, noise_sigma=0.002, seed=3000 + i))

    ref_dir_full = tmp_path / "refs_15"
    ref_dir_full.mkdir()
    for i in range(15):
        _write_csv(ref_dir_full / f"r_{i}.csv", _make_spectrum(base, noise_sigma=0.002, seed=3100 + i))

    test_csv = tmp_path / "test_lot.csv"
    _write_csv(test_csv, _make_spectrum(base, noise_sigma=0.002, seed=3200))

    # 1. CLI formatter (small < 15 and full >= 15)
    gl_small = evaluate_folder_golden_lot(ref_dir_small, material_name="PE", test_files=[test_csv])
    cli_small = _format_golden_lot_cli(gl_small, ref_dir=str(ref_dir_small), lang="vi")
    assert "NOT_VALIDATED" in cli_small and "Chưa kiểm chứng" in cli_small
    assert "INSUFFICIENT_REFERENCE_SPECTRA" in cli_small
    assert "thêm 9" in cli_small

    gl_full = evaluate_folder_golden_lot(ref_dir_full, material_name="PE", test_files=[test_csv])
    cli_full = _format_golden_lot_cli(gl_full, ref_dir=str(ref_dir_full), lang="vi")
    assert "NOT_VALIDATED" in cli_full and "Chưa kiểm chứng" in cli_full
    assert gl_full["decisions"][0]["verdict"] in cli_full

    # 2. MCP evaluate_golden_lot_qc
    mcp_resp = handle_mcp_message(
        {
            "jsonrpc": "2.0",
            "id": 7,
            "method": "tools/call",
            "params": {
                "name": "evaluate_golden_lot_qc",
                "arguments": {"reference_dir": str(ref_dir_small), "test_file_path": str(test_csv)},
            },
        }
    )
    mcp_data = json.loads(mcp_resp["result"]["content"][0]["text"])
    assert mcp_data["validation_status"] == "NOT_VALIDATED"
    assert "Chưa kiểm chứng" in mcp_data["validation_warning_vi"]
    assert mcp_data["additional_spectra_needed"] == 9
    assert mcp_data["golden_lot"]["decisions"][0]["verdict"] == "INSUFFICIENT_REFERENCE_SPECTRA"

    # 3. REST API POST /api/v1/golden_lot (both test_file_paths and browser test_sample)
    server = create_server(host="127.0.0.1", port=0, allowed_root=tmp_path)
    t = threading.Thread(target=server.serve_forever, daemon=True)
    t.start()
    try:
        port = server.server_address[1]
        b64 = base64.b64encode(test_csv.read_bytes()).decode("ascii")
        req = urllib.request.Request(
            f"http://127.0.0.1:{port}/api/v1/golden_lot",
            data=json.dumps(
                {
                    "reference_dir": str(ref_dir_small),
                    "test_sample": {"filename": "test_lot.csv", "content_b64": b64},
                }
            ).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=15) as r:
            api_data = json.loads(r.read().decode("utf-8"))
        assert api_data["validation_status"] == "NOT_VALIDATED"
        assert "Chưa kiểm chứng" in api_data["validation_warning_vi"]
        assert api_data["additional_spectra_needed"] == 9
        assert api_data["golden_lot"]["decisions"][0]["verdict"] == "INSUFFICIENT_REFERENCE_SPECTRA"
    finally:
        server.shutdown()
        server.server_close()

    # 4. Plant Provenance Section A tags Golden-Lot as NOT_VALIDATED · Chưa kiểm chứng
    prov_small = evaluate_plant_provenance(
        verified_species_or_family="PE_HDPE",
        golden_lot_result=gl_small["decisions"][0],
        lang="vi",
    )
    assert any("NOT_VALIDATED" in str(s) and "Chưa kiểm chứng" in str(s) and "9" in str(s) for s in prov_small.section_a_verified_evidence)

    prov_full = evaluate_plant_provenance(
        verified_species_or_family="PE_HDPE",
        golden_lot_result=gl_full["decisions"][0],
        lang="vi",
    )
    assert any("NOT_VALIDATED" in str(s) and "Chưa kiểm chứng" in str(s) for s in prov_full.section_a_verified_evidence)

    # 5. 8D HTML Report (both mode="golden_lot" and embedded in mode="single")
    html_gl_small = generate_8d_report_html(mode="golden_lot", payload=gl_small, lang="vi")
    assert "NOT_VALIDATED" in html_gl_small and "Chưa kiểm chứng" in html_gl_small
    assert "INSUFFICIENT_REFERENCE_SPECTRA" in html_gl_small and "9" in html_gl_small

    html_gl_full = generate_8d_report_html(mode="golden_lot", payload=gl_full, lang="vi")
    assert "NOT_VALIDATED" in html_gl_full and "Chưa kiểm chứng" in html_gl_full

    # 6. Web UI static contract (i18n.js 4-lang cleanup + app.js / index.html)
    repo_root = Path(__file__).resolve().parents[1]
    ui_i18n = (repo_root / "src" / "spectra_axiom" / "ui" / "i18n.js").read_text(encoding="utf-8")
    for forbidden_ui in (
        "So sánh Lô A vs B",
        "Kiểm toán Trôi lô",
        "Lô kiểm tra",
        "trước khi chốt lô",
        "Lot Comparison A vs B",
        "Batch-Drift Audit",
        "Test Lot / Ge Surface",
        "Golden Ref / Diamond Bulk",
        "before releasing lot",
        "ロット比較 A vs B",
        "検査ロット / Ge 表面",
        "ロット判定してください",
        "批次对比 A vs B",
        "待检批次 / Ge 表层",
        "黄金标准 / Diamond 深层",
    ):
        assert forbidden_ui not in ui_i18n, f"Stale lot label remained in ui/i18n.js: {forbidden_ui}"

    ui_app = (repo_root / "src" / "spectra_axiom" / "ui" / "app.js").read_text(encoding="utf-8")
    assert "INSUFFICIENT_REFERENCE_SPECTRA" in ui_app
    assert "NOT_VALIDATED · Chưa kiểm chứng" in ui_app
    assert "renderGoldenLotCard" in ui_app
    assert "runFolderGoldenLot" in ui_app


def test_r7_multi_subtraction_report_manual_only_and_no_duplicate_fields() -> None:
    """MultiSubtractionReport must carry all 4 manual-only fields and SubtractionReport must have no duplicate declarations."""
    import ast
    from pathlib import Path

    from spectra_axiom.lab_tools import subtract_multiple_references

    base = [(2920.0, 0.85, 26.0), (2850.0, 0.60, 22.0), (1465.0, 0.40, 18.0)]
    ref1 = _make_spectrum(base, noise_sigma=0.001, seed=4001, name="ref1.0")
    ref2 = _make_spectrum([(1738.0, 0.75, 24.0), (1165.0, 0.55, 28.0)], noise_sigma=0.001, seed=4002, name="ref2.0")
    mix = _make_spectrum(base + [(1738.0, 0.55, 24.0), (1165.0, 0.40, 28.0), (1260.0, 0.25, 16.0)], noise_sigma=0.001, seed=4003, name="mix.0")

    for refs in ([ref1], [ref1, ref2]):
        _, mrep = subtract_multiple_references(mix, refs)
        assert mrep.manual_comparison_only is True
        assert mrep.lot_qc_applicable is False
        assert "KHÔNG dùng để kết luận lô" in mrep.scope_notice_vi
        assert "NOT a lot pass/fail verdict" in mrep.scope_notice_en
        assert "không dùng để kết luận lô" in mrep.summary_vi.lower()

    # AST check: zero duplicate dataclass field annotations in SubtractionReport or MultiSubtractionReport
    lt_path = Path(__file__).resolve().parents[1] / "src" / "spectra_axiom" / "lab_tools.py"
    tree = ast.parse(lt_path.read_text(encoding="utf-8"))
    for node in tree.body:
        if isinstance(node, ast.ClassDef) and node.name in ("SubtractionReport", "MultiSubtractionReport"):
            fields = [
                stmt.target.id
                for stmt in node.body
                if isinstance(stmt, ast.AnnAssign) and isinstance(stmt.target, ast.Name)
            ]
            assert len(fields) == len(set(fields)), f"Duplicate field declarations in {node.name}: {fields}"
