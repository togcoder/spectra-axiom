"""Physics-grounded unit tests for side/gauges Phase 2 fixes in quant_assay.py."""

from __future__ import annotations

import numpy as np

from spectra_axiom.opus_io import condition_spectrum
from spectra_axiom.quant_assay import compute_industrial_process_gauges


def _lorentz(wn: np.ndarray, center: float, height: float, hwhm: float) -> np.ndarray:
    return height / (1.0 + ((wn - center) / hwhm) ** 2)


def _gauss(wn: np.ndarray, center: float, height: float, sigma: float) -> np.ndarray:
    return height * np.exp(-0.5 * ((wn - center) / sigma) ** 2)


def _gauge_map(report) -> dict:
    return {g.gauge_id: g for g in report.all_gauges}


def test_silicone_sih_refuses_diamond_atr_blind_zone() -> None:
    """Diamond ATR masks 1900-2235 cm^-1; silicone_sih_cure must refuse instead of silent 0.0/CURED."""
    wn = np.linspace(450.0, 4000.0, 1776)
    # Uncured silicone with strong Si-CH3 (1260), Si-O-Si (1020/1080), and Si-H (2160)
    y = (
        _lorentz(wn, 1020.0, 0.90, 28.0)
        + _lorentz(wn, 1085.0, 0.85, 28.0)
        + _lorentz(wn, 1260.0, 0.55, 8.0)
        + _lorentz(wn, 795.0, 0.70, 18.0)
        + _lorentz(wn, 2962.0, 0.18, 12.0)
        + _lorentz(wn, 2160.0, 0.14, 14.0)
    )
    spec_tr = condition_spectrum(wn, y, modality="transmission")
    rep_tr = _gauge_map(compute_industrial_process_gauges(spec_tr, material_family="silicone"))
    assert rep_tr["silicone_sih_cure"].applicable is True
    assert rep_tr["silicone_sih_cure"].value is not None
    assert rep_tr["silicone_sih_cure"].value > 0.10
    assert rep_tr["silicone_sih_cure"].status == "NOT_VALIDATED"
    assert rep_tr["silicone_sih_cure"].diagnostic_code == "GAUGE_NOT_VALIDATED"
    assert rep_tr["silicone_sih_cure"].interpretation.startswith("Chưa kiểm chứng")

    spec_atr = condition_spectrum(wn, y, modality="diamond_atr")
    rep_atr = _gauge_map(compute_industrial_process_gauges(spec_atr, material_family="silicone"))
    g_atr = rep_atr["silicone_sih_cure"]
    assert g_atr.applicable is False
    assert g_atr.value is None
    assert g_atr.status == "NOT_APPLICABLE"
    assert g_atr.diagnostic_code == "GAUGE_SILICONE_SIH_MASKED"


def test_pu_nco_auto_rejects_pan_nitrile_and_detects_isocyanate() -> None:
    """Auto mode must reject PAN -C#N (2244 cm^-1) while detecting PU -N=C=O (2270 cm^-1)."""
    wn = np.linspace(450.0, 4000.0, 1776)
    # PAN spectrum: sharp nitrile at 2244 cm^-1, CH2 at 2940 & 1453 cm^-1, minor ester impurity
    y_pan = (
        _lorentz(wn, 2940.0, 0.35, 16.0)
        + _lorentz(wn, 2244.0, 0.55, 6.0)
        + _lorentz(wn, 1453.0, 0.40, 10.0)
        + _lorentz(wn, 1735.0, 0.08, 12.0)
    )
    spec_pan = condition_spectrum(wn, y_pan, modality="transmission")
    rep_pan = _gauge_map(compute_industrial_process_gauges(spec_pan, material_family=""))
    assert rep_pan["pu_residual_nco"].applicable is False
    assert rep_pan["pu_residual_nco"].value is None

    # Uncured PU spectrum: -N=C=O at 2270 cm^-1 + urethane C=O (1715) + Amide II (1535) + CH (2925)
    y_pu = (
        _lorentz(wn, 2925.0, 0.40, 18.0)
        + _lorentz(wn, 2270.0, 0.25, 10.0)
        + _lorentz(wn, 1715.0, 0.65, 18.0)
        + _lorentz(wn, 1535.0, 0.45, 16.0)
    )
    spec_pu = condition_spectrum(wn, y_pu, modality="transmission")
    rep_pu = _gauge_map(compute_industrial_process_gauges(spec_pu, material_family=""))
    assert rep_pu["pu_residual_nco"].applicable is True
    assert rep_pu["pu_residual_nco"].value is not None
    assert rep_pu["pu_residual_nco"].value > 0.05
    assert rep_pu["pu_residual_nco"].status == "NOT_VALIDATED"
    assert rep_pu["pu_residual_nco"].diagnostic_code == "GAUGE_NOT_VALIDATED"
    assert rep_pu["pu_residual_nco"].interpretation.startswith("Chưa kiểm chứng")


def test_hydroxyl_index_rejects_inorganics_and_peg_in_both_modes() -> None:
    """HI must refuse calcite/carbonate, PEG/polyether, and flat noisy OOD in both hinted and auto modes."""
    wn = np.linspace(450.0, 4000.0, 1776)
    # Calcite (CaCO3): broad 1415 cm^-1, sharp 875 cm^-1, weak overtone at 2875/2980 cm^-1
    y_calcite = (
        _lorentz(wn, 1415.0, 1.00, 45.0)
        + _lorentz(wn, 875.0, 0.45, 8.0)
        + _lorentz(wn, 712.0, 0.22, 6.0)
        + _lorentz(wn, 2875.0, 0.08, 18.0)
        + _lorentz(wn, 2980.0, 0.06, 18.0)
    )
    spec_cal = condition_spectrum(wn, y_calcite, modality="diamond_atr")
    for hint in ("", "carbonate", "calcite", "mineral"):
        rep = _gauge_map(compute_industrial_process_gauges(spec_cal, material_family=hint))
        assert rep["hydroxyl_hydrolysis_index"].applicable is False

    # PEG / PEO: dominant C-O-C ether at 1105 cm^-1 + CH2 at 2885 & 1466 cm^-1
    y_peg = (
        _lorentz(wn, 1105.0, 1.00, 22.0)
        + _lorentz(wn, 2885.0, 0.45, 18.0)
        + _lorentz(wn, 1466.0, 0.20, 10.0)
        + _gauss(wn, 3420.0, 0.12, 85.0)
    )
    spec_peg = condition_spectrum(wn, y_peg, modality="diamond_atr")
    for hint in ("", "peg", "polyether"):
        rep = _gauge_map(compute_industrial_process_gauges(spec_peg, material_family=hint))
        assert rep["hydroxyl_hydrolysis_index"].applicable is False

    # Pure PE must stay applicable in both auto and hinted modes
    y_pe = (
        _lorentz(wn, 2918.0, 0.90, 12.0)
        + _lorentz(wn, 2850.0, 0.65, 10.0)
        + _lorentz(wn, 1465.0, 0.40, 8.0)
        + _lorentz(wn, 720.0, 0.25, 6.0)
    )
    spec_pe = condition_spectrum(wn, y_pe, modality="diamond_atr")
    for hint in ("", "pe"):
        rep = _gauge_map(compute_industrial_process_gauges(spec_pe, material_family=hint))
        assert rep["hydroxyl_hydrolysis_index"].applicable is True


def test_carbonyl_index_rejects_eva_and_tracks_broad_saub_oxidation() -> None:
    """Auto CI must reject EVA acetate ester, while SAUB CI increases monotonically on broad PE oxidation."""
    wn = np.linspace(450.0, 4000.0, 1776)
    # Low-VA EVA: aliphatic PE backbone + sharp ester C=O at 1740 + acetate C-O at 1238 & 1022 cm^-1
    y_eva = (
        _lorentz(wn, 2918.0, 0.95, 12.0)
        + _lorentz(wn, 2850.0, 0.70, 10.0)
        + _lorentz(wn, 1465.0, 0.35, 8.0)
        + _lorentz(wn, 1740.0, 0.30, 8.0)
        + _lorentz(wn, 1238.0, 0.22, 12.0)
        + _lorentz(wn, 1022.0, 0.14, 12.0)
    )
    spec_eva = condition_spectrum(wn, y_eva, modality="diamond_atr")
    rep_eva = _gauge_map(compute_industrial_process_gauges(spec_eva, material_family=""))
    assert rep_eva["carbonyl_oxidation_index"].applicable is False

    # Broad thermal/UV PE oxidation series: must increase strictly monotonically even at heavy oxidation
    ci_vals = []
    for ox_amp in (0.0, 0.08, 0.25, 0.60):
        y_ox = (
            _lorentz(wn, 2918.0, 0.95, 12.0)
            + _lorentz(wn, 2850.0, 0.70, 10.0)
            + _lorentz(wn, 1465.0, 0.35, 8.0)
            + _lorentz(wn, 720.0, 0.22, 6.0)
            + _gauss(wn, 1715.0, ox_amp, 22.0)
            + _gauss(wn, 1775.0, 0.30 * ox_amp, 18.0)
            + _gauss(wn, 1635.0, 0.20 * ox_amp, 20.0)
        )
        sp = condition_spectrum(wn, y_ox, modality="diamond_atr")
        g = _gauge_map(compute_industrial_process_gauges(sp, material_family="pe"))["carbonyl_oxidation_index"]
        assert g.applicable is True and g.value is not None
        ci_vals.append(g.value)
    assert ci_vals[0] < ci_vals[1] < ci_vals[2] < ci_vals[3]
    assert ci_vals[0] < 0.05 and ci_vals[-1] > 0.50


def test_uv_acrylate_uses_1635_primary_and_keeps_810_compat() -> None:
    """UV acrylate tracks 1635/1725 monotonically even when 810 cm^-1 saturates, and keeps both ref keys."""
    wn = np.linspace(450.0, 4000.0, 1776)
    ratios = []
    for cc_1635, cc_810 in ((0.22, 0.12), (0.10, 0.02), (0.04, 0.0), (0.015, 0.0)):
        y = (
            _lorentz(wn, 2930.0, 0.50, 18.0)
            + _lorentz(wn, 1725.0, 0.90, 14.0)
            + _lorentz(wn, 1638.0, cc_1635, 7.0)
            + _lorentz(wn, 1605.0, 0.30, 8.0)  # aromatic wing must not swamp 1625-1655
            + _lorentz(wn, 810.0, cc_810, 6.0)
        )
        sp = condition_spectrum(wn, y, modality="transmission")
        g = _gauge_map(compute_industrial_process_gauges(sp, material_family="acrylate"))["uv_acrylate_cc_ratio"]
        assert g.applicable is True and g.value is not None
        assert "A810/A1725" in g.interpretation
        ratios.append(g.value)
    assert ratios[0] > ratios[1] > ratios[2] > ratios[3] > 0.0

    # Check both acrylate_1635_ref and backward-compatible acrylate_810_ref
    y_mid = (
        _lorentz(wn, 1725.0, 0.90, 14.0)
        + _lorentz(wn, 1638.0, 0.04, 7.0)
        + _lorentz(wn, 810.0, 0.02, 6.0)
    )
    sp_mid = condition_spectrum(wn, y_mid, modality="transmission")
    g1635 = _gauge_map(
        compute_industrial_process_gauges(sp_mid, material_family="acrylate", uncured_reference_ratios={"acrylate_1635_ref": ratios[0]})
    )["uv_acrylate_conversion"]
    assert g1635.calibrated is True and g1635.value is not None and 50.0 < g1635.value < 95.0

    g810 = _gauge_map(
        compute_industrial_process_gauges(sp_mid, material_family="acrylate", uncured_reference_ratios={"acrylate_810_ref": 0.10})
    )["uv_acrylate_conversion"]
    assert g810.calibrated is True and g810.value is not None and 50.0 < g810.value <= 100.0


def test_validation_registry_and_not_validated_safety_guard() -> None:
    """Single authoritative GAUGE_VALIDATION_REGISTRY enforces NOT_VALIDATED and reference-only copy."""
    from spectra_axiom.quant_assay import GAUGE_VALIDATION_REGISTRY, GaugeValidationRecord

    expected_ids = {
        "carbonyl_oxidation_index",
        "uv_acrylate_cc_ratio",
        "uv_acrylate_conversion",
        "epoxy_oxirane_ratio",
        "epoxy_cure_conversion",
        "pu_residual_nco",
        "pu_hbond_index",
        "silicone_sih_cure",
        "hydroxyl_hydrolysis_index",
        "crystallinity_pe",
        "crystallinity_pp",
        "crystallinity_pet",
        "crystallinity_pa",
        "crystallinity_ptfe",
    }
    assert expected_ids.issubset(set(GAUGE_VALIDATION_REGISTRY.keys()))
    for gid in expected_ids:
        rec = GAUGE_VALIDATION_REGISTRY[gid]
        assert isinstance(rec, GaugeValidationRecord)
        assert isinstance(rec, dict)
        assert rec.gauge_id == gid
        assert rec.validated is False and rec["validated"] is False
        assert isinstance(rec.data_sources, tuple)
        if gid in {"carbonyl_oxidation_index", "uv_acrylate_cc_ratio", "uv_acrylate_conversion", "silicone_sih_cure", "crystallinity_pe", "crystallinity_pp"}:
            assert len(rec.data_sources) >= 1
        assert len(rec.measured_metrics) > 0 and len(rec.limitation_note) > 0

    # PE and PP crystallinity limitation notes must document ATR-surface vs bulk-DSC failure
    assert "DSC" in GAUGE_VALIDATION_REGISTRY["crystallinity_pe"].limitation_note
    assert "ATR" in GAUGE_VALIDATION_REGISTRY["crystallinity_pe"].limitation_note
    assert "DSC" in GAUGE_VALIDATION_REGISTRY["crystallinity_pp"].limitation_note
    assert "ATR" in GAUGE_VALIDATION_REGISTRY["crystallinity_pp"].limitation_note

    forbidden = (
        "CURED", "UNDER_CURED", "AGED_OXIDIZED", "HYDROLYZED", "HIGH_CRYSTALLINITY",
        "LOW_CRYSTALLINITY", "NOMINAL", "incomplete cure", "high cure",
        "oxidative degradation detected", "hydrolytic chain scission",
        "low residual oxirane", "free -NCO depleted", "Si-H consumed",
    )
    wn = np.linspace(450.0, 4000.0, 1776)
    y_pe = (
        _lorentz(wn, 2918.0, 0.95, 12.0)
        + _lorentz(wn, 2850.0, 0.75, 10.0)
        + _lorentz(wn, 1465.0, 0.40, 8.0)
        + _lorentz(wn, 730.0, 0.22, 4.0)
        + _lorentz(wn, 720.0, 0.30, 4.0)
        + _gauss(wn, 1715.0, 0.30, 20.0)
    )
    rep_pe = compute_industrial_process_gauges(condition_spectrum(wn, y_pe, modality="diamond_atr"), material_family="pe")
    for g in rep_pe.all_gauges:
        if g.applicable:
            assert g.status == "NOT_VALIDATED"
            assert g.diagnostic_code == "GAUGE_NOT_VALIDATED"
            assert g.interpretation.startswith("Chưa kiểm chứng — ")
            assert "trị số chỉ để tham khảo" in g.interpretation
            for tok in forbidden:
                assert tok not in g.interpretation


def test_plain_saub_ci_immune_to_1600_shoulder_and_shifts_only_for_styrenic() -> None:
    """Plain SAUB (1550-1850 / 1400-1500) must not be clipped by a strong 1600 cm^-1 water/oxidation band."""
    wn = np.linspace(450.0, 4000.0, 1776)
    ci_vals = []
    for co_amp in (0.02, 0.10, 0.25):
        y = (
            _lorentz(wn, 2918.0, 0.95, 12.0)
            + _lorentz(wn, 2850.0, 0.75, 10.0)
            + _lorentz(wn, 1465.0, 0.35, 8.0)
            + _lorentz(wn, 720.0, 0.28, 6.0)
            + _gauss(wn, 1595.0, 0.22, 18.0)  # Strong broad 1600 cm^-1 band (water / carboxylate)
            + _gauss(wn, 1715.0, co_amp, 18.0)
        )
        sp = condition_spectrum(wn, y, modality="diamond_atr")
        g = _gauge_map(compute_industrial_process_gauges(sp, material_family="pe"))["carbonyl_oxidation_index"]
        assert g.applicable is True and g.value is not None
        assert g.target_band_cm1 == "1550-1850 cm^-1"
        ci_vals.append(g.value)
    assert ci_vals[0] < ci_vals[1] < ci_vals[2]

    # Explicit styrenic hint must shift left bound to 1660 cm^-1 to avoid 1601 cm^-1 aromatic ring stretch
    y_ps = (
        _lorentz(wn, 3026.0, 0.35, 10.0)
        + _lorentz(wn, 2922.0, 0.60, 14.0)
        + _lorentz(wn, 1601.0, 0.55, 6.0)
        + _lorentz(wn, 1493.0, 0.80, 6.0)
        + _lorentz(wn, 1452.0, 0.65, 8.0)
        + _lorentz(wn, 698.0, 1.00, 8.0)
        + _gauss(wn, 1715.0, 0.12, 16.0)
    )
    g_ps = _gauge_map(
        compute_industrial_process_gauges(condition_spectrum(wn, y_ps, modality="diamond_atr"), material_family="polystyrene")
    )["carbonyl_oxidation_index"]
    assert g_ps.applicable is True
    assert g_ps.target_band_cm1 == "1660-1850 cm^-1"


def test_positive_polyolefin_auto_gating_rejects_ester_wax_triglyceride_terpene_resin() -> None:
    """Auto CI & HI must require positive PE/iPP vibrational fingerprints and reject waxes, triglycerides, and resins."""
    wn = np.linspace(450.0, 4000.0, 1776)

    # 1. Aliphatic ester wax (R-COO-R'): long alkyl chain + sharp ester C=O (1738) + C-O-C (1170)
    y_wax = (
        _lorentz(wn, 2918.0, 1.00, 12.0)
        + _lorentz(wn, 2850.0, 0.78, 10.0)
        + _lorentz(wn, 1738.0, 0.36, 9.0)
        + _lorentz(wn, 1465.0, 0.34, 8.0)
        + _lorentz(wn, 1170.0, 0.12, 10.0)
        + _lorentz(wn, 720.0, 0.22, 6.0)
    )
    sp_wax = condition_spectrum(wn, y_wax, modality="diamond_atr")
    for hint in ("", "wax"):
        rep = _gauge_map(compute_industrial_process_gauges(sp_wax, material_family=hint))
        assert rep["carbonyl_oxidation_index"].applicable is False
        assert rep["hydroxyl_hydrolysis_index"].applicable is False

    # 2. Triglyceride oil/fat: 1746 cm^-1 sharp ester C=O + 1162 & 1098 cm^-1 C-O-C
    y_tag = (
        _lorentz(wn, 2922.0, 1.00, 14.0)
        + _lorentz(wn, 2854.0, 0.70, 11.0)
        + _lorentz(wn, 1746.0, 0.72, 10.0)
        + _lorentz(wn, 1465.0, 0.32, 9.0)
        + _lorentz(wn, 1162.0, 0.30, 14.0)
        + _lorentz(wn, 1098.0, 0.22, 14.0)
        + _lorentz(wn, 722.0, 0.20, 7.0)
    )
    sp_tag = condition_spectrum(wn, y_tag, modality="diamond_atr")
    for hint in ("", "fat"):
        rep = _gauge_map(compute_industrial_process_gauges(sp_tag, material_family=hint))
        assert rep["carbonyl_oxidation_index"].applicable is False
        assert rep["hydroxyl_hydrolysis_index"].applicable is False

    # 3. Terpene tree resin: branched CH3 (2955) + 1698 resin acid + 1610 C=C, lacks 720 & iPP 998
    y_resin = (
        _lorentz(wn, 2955.0, 0.68, 16.0)
        + _lorentz(wn, 2925.0, 0.90, 16.0)
        + _lorentz(wn, 2865.0, 0.52, 14.0)
        + _lorentz(wn, 1698.0, 0.58, 16.0)
        + _lorentz(wn, 1610.0, 0.24, 14.0)
        + _lorentz(wn, 1455.0, 0.48, 12.0)
        + _lorentz(wn, 1380.0, 0.42, 10.0)
    )
    sp_resin = condition_spectrum(wn, y_resin, modality="diamond_atr")
    for hint in ("", "resin"):
        rep = _gauge_map(compute_industrial_process_gauges(sp_resin, material_family=hint))
        assert rep["carbonyl_oxidation_index"].applicable is False
        assert rep["hydroxyl_hydrolysis_index"].applicable is False

    # 4. Genuine oxidized PE (with minor CaCO3 filler 875 cm^-1) and genuine iPP must be ACCEPTED in auto mode
    y_pe_aged = (
        _lorentz(wn, 2918.0, 1.00, 12.0)
        + _lorentz(wn, 2850.0, 0.85, 10.0)
        + _lorentz(wn, 1714.0, 0.28, 16.0)
        + _lorentz(wn, 1465.0, 0.36, 8.0)
        + _lorentz(wn, 875.0, 0.10, 6.0)
        + _lorentz(wn, 720.0, 0.28, 6.0)
    )
    rep_pe = _gauge_map(compute_industrial_process_gauges(condition_spectrum(wn, y_pe_aged, modality="diamond_atr"), material_family=""))
    assert rep_pe["carbonyl_oxidation_index"].applicable is True
    assert rep_pe["hydroxyl_hydrolysis_index"].applicable is True

    y_ipp = (
        _lorentz(wn, 2952.0, 0.72, 12.0)
        + _lorentz(wn, 2918.0, 1.00, 12.0)
        + _lorentz(wn, 2870.0, 0.45, 10.0)
        + _lorentz(wn, 1456.0, 0.52, 9.0)
        + _lorentz(wn, 1376.0, 0.78, 8.0)
        + _lorentz(wn, 1167.0, 0.12, 7.0)
        + _lorentz(wn, 998.0, 0.14, 6.0)
        + _lorentz(wn, 973.0, 0.18, 6.0)
    )
    rep_ipp = _gauge_map(compute_industrial_process_gauges(condition_spectrum(wn, y_ipp, modality="diamond_atr"), material_family=""))
    assert rep_ipp["carbonyl_oxidation_index"].applicable is True
    assert rep_ipp["hydroxyl_hydrolysis_index"].applicable is True


def test_pu_nco_auto_rejects_aromatic_amide_overtone_without_urethane_co() -> None:
    """Auto PU -NCO must reject aromatic amide (dominant 1652 cm^-1 amide I) even with a 2278 cm^-1 overtone."""
    wn = np.linspace(450.0, 4000.0, 1776)
    y_amide = (
        _lorentz(wn, 2918.0, 0.55, 14.0)
        + _lorentz(wn, 2278.0, 0.11, 8.0)   # Crystal overtone near 2270 cm^-1
        + _lorentz(wn, 1652.0, 0.95, 12.0)  # Dominant aromatic amide I
        + _lorentz(wn, 1698.0, 0.40, 10.0)  # Secondary shoulder, weaker than 1652
        + _lorentz(wn, 1560.0, 0.50, 12.0)  # Amide II
        + _lorentz(wn, 1506.0, 0.65, 10.0)  # Aromatic ring
    )
    rep_am = _gauge_map(compute_industrial_process_gauges(condition_spectrum(wn, y_amide, modality="diamond_atr"), material_family=""))
    assert rep_am["pu_residual_nco"].applicable is False
    assert rep_am["pu_residual_nco"].value is None


def test_round6_unified_unvalidated_warning_across_axioms_cli_lab_tools_report_and_ui() -> None:
    """Round 6 safety contract: every cure/aging/crystallinity surface uses GAUGE_VALIDATION_REGISTRY warning."""
    from dataclasses import asdict
    from pathlib import Path

    from spectra_axiom.axioms import evaluate_spectroscopic_axioms
    from spectra_axiom.cli import _format_detailed_report
    from spectra_axiom.forensics import evaluate_microstructure
    from spectra_axiom.lab_tools import compare_spectra
    from spectra_axiom.quant_assay import (
        UNVALIDATED_GAUGE_PREFIX,
        format_unvalidated_gauge_warning,
        is_gauge_validated,
    )
    from spectra_axiom.report_8d import generate_8d_report_html
    from spectra_axiom.rules_l1 import evaluate_level1_rules
    from spectra_axiom.unmix import analyze_spectrum_full

    wn = np.linspace(450.0, 4000.0, 1776)

    # 1. Central helper contract
    assert is_gauge_validated("uv_acrylate_conversion") is False
    w = format_unvalidated_gauge_warning("uv_acrylate_conversion", "tỷ lệ tham khảo 85%")
    assert w.startswith(UNVALIDATED_GAUGE_PREFIX)
    assert "tham khảo" in w

    # 2. Uncured vs cured methacrylate/acrylate spectra -> axioms, CLI, lab_tools, 8D report
    y_uncured = (
        _lorentz(wn, 2952.0, 0.45, 14.0)
        + _lorentz(wn, 1720.0, 1.00, 14.0)
        + _lorentz(wn, 1638.0, 0.32, 10.0)
        + _lorentz(wn, 1450.0, 0.35, 12.0)
        + _lorentz(wn, 1298.0, 0.38, 12.0)
        + _lorentz(wn, 1165.0, 0.85, 18.0)
        + _lorentz(wn, 814.0, 0.25, 8.0)
    )
    y_cured = (
        _lorentz(wn, 2952.0, 0.45, 14.0)
        + _lorentz(wn, 1730.0, 1.00, 14.0)
        + _lorentz(wn, 1450.0, 0.35, 12.0)
        + _lorentz(wn, 1150.0, 0.85, 18.0)
    )
    sp_unc = condition_spectrum(wn, y_uncured, modality="diamond_atr")
    sp_cur = condition_spectrum(wn, y_cured, modality="diamond_atr")

    l1_unc = evaluate_level1_rules(sp_unc)
    l1_cur = evaluate_level1_rules(sp_cur)
    ax_unc = evaluate_spectroscopic_axioms(sp_unc, l1_unc)
    ax_cur = evaluate_spectroscopic_axioms(sp_cur, l1_cur)

    assert ax_unc.methacrylate_cure_state == "UNCURED_MONOMER"
    assert ax_cur.methacrylate_cure_state == "CURED_ACRYLATE"
    for ax in (ax_unc, ax_cur):
        assert ax.cure_validation_status == "NOT_VALIDATED"
        assert ax.cure_warning.startswith(UNVALIDATED_GAUGE_PREFIX)
        assert any(s.startswith(UNVALIDATED_GAUGE_PREFIX) for s in ax.diagnostic_signals)
    assert UNVALIDATED_GAUGE_PREFIX in ax_unc.de_novo_explanation

    # CLI detailed report must never print bare unwarned SGA Cure State verdict
    _, dec_cur = analyze_spectrum_full(sp_cur, enable_perturbation_audit=False)
    cli_txt = _format_detailed_report("sample_cured", l1_cur, dec_cur)
    assert "SGA Cure State:" in cli_txt
    assert "[NOT_VALIDATED]" in cli_txt
    assert UNVALIDATED_GAUGE_PREFIX in cli_txt
    assert "SGA Cure State:    CURED_ACRYLATE" not in cli_txt
    assert "SGA Cure State:    UNCURED_MONOMER" not in cli_txt

    # lab_tools.compare_spectra must route SGA cure drift notes through the same warning
    comp = compare_spectra(sp_unc, sp_cur, label_a="uncured", label_b="cured")
    assert comp.process_drift_notes, "Expected cure drift note between uncured and cured acrylate"
    for note in comp.process_drift_notes:
        assert "Lệch trạng thái đóng rắn keo SGA" not in note
        assert "Chênh lệch độ đóng rắn keo SGA" not in note
        assert "CURED_ACRYLATE" not in note
        assert "UNCURED_MONOMER" not in note
        if "acrylate" in note.lower():
            assert note.startswith(UNVALIDATED_GAUGE_PREFIX)

    # 3. Oxidation & free-NCO alerts in axioms and CLI
    y_ox_nco = (
        _lorentz(wn, 3380.0, 0.45, 110.0)
        + _lorentz(wn, 2918.0, 0.90, 14.0)
        + _lorentz(wn, 2850.0, 0.72, 12.0)
        + _lorentz(wn, 2270.0, 0.55, 14.0)
        + _lorentz(wn, 1712.0, 0.65, 35.0)
        + _lorentz(wn, 1465.0, 0.40, 10.0)
    )
    sp_ox = condition_spectrum(wn, y_ox_nco, modality="diamond_atr")
    l1_ox = evaluate_level1_rules(sp_ox)
    ax_ox = evaluate_spectroscopic_axioms(sp_ox, l1_ox)
    assert ax_ox.oxidation_alert is True
    assert ax_ox.free_isocyanate_alert is True
    assert ax_ox.oxidation_warning.startswith(UNVALIDATED_GAUGE_PREFIX)
    assert ax_ox.free_isocyanate_warning.startswith(UNVALIDATED_GAUGE_PREFIX)

    _, dec_ox = analyze_spectrum_full(sp_ox, enable_perturbation_audit=False)
    cli_ox = _format_detailed_report("sample_ox_nco", l1_ox, dec_ox)
    assert "HYDROCARBON_OXIDATION_INDICATOR [NOT_VALIDATED]" in cli_ox
    assert "FREE_ISOCYANATE_NCO_INDICATOR [NOT_VALIDATED]" in cli_ox
    assert "HYDROCARBON_OXIDATION_ALERT" not in cli_ox

    # 4. Forensics microstructure notes (PP, PE, PET, Carbonyl) all route through the warning
    y_ipp = (
        _lorentz(wn, 2952.0, 0.72, 12.0)
        + _lorentz(wn, 2918.0, 1.00, 12.0)
        + _lorentz(wn, 2870.0, 0.45, 10.0)
        + _lorentz(wn, 1456.0, 0.52, 9.0)
        + _lorentz(wn, 1376.0, 0.78, 8.0)
        + _lorentz(wn, 1167.0, 0.14, 7.0)
        + _lorentz(wn, 998.0, 0.16, 6.0)
        + _lorentz(wn, 973.0, 0.20, 6.0)
    )
    sp_pp = condition_spectrum(wn, y_ipp, modality="diamond_atr")
    l1_pp = evaluate_level1_rules(sp_pp)
    ms_pp = evaluate_microstructure(sp_pp, l1_pp, evaluate_spectroscopic_axioms(sp_pp, l1_pp))
    assert ms_pp.pp_isotacticity_index is not None
    assert any(n.startswith(UNVALIDATED_GAUGE_PREFIX) and "A998/A973" in n for n in ms_pp.notes)

    y_pet_hi = (
        _lorentz(wn, 1716.0, 1.00, 12.0)
        + _lorentz(wn, 1410.0, 0.30, 8.0)
        + _lorentz(wn, 1340.0, 0.32, 8.0)
        + _lorentz(wn, 1245.0, 0.85, 14.0)
        + _lorentz(wn, 1095.0, 0.70, 14.0)
        + _lorentz(wn, 725.0, 0.55, 8.0)
    )
    y_pet_lo = (
        _lorentz(wn, 1716.0, 1.00, 12.0)
        + _lorentz(wn, 1410.0, 0.30, 8.0)
        + _lorentz(wn, 1340.0, 0.08, 8.0)
        + _lorentz(wn, 1245.0, 0.85, 14.0)
        + _lorentz(wn, 1095.0, 0.70, 14.0)
        + _lorentz(wn, 725.0, 0.55, 8.0)
    )
    sp_pet_hi = condition_spectrum(wn, y_pet_hi, modality="diamond_atr")
    sp_pet_lo = condition_spectrum(wn, y_pet_lo, modality="diamond_atr")
    comp_pet = compare_spectra(sp_pet_hi, sp_pet_lo, label_a="pet_hi", label_b="pet_lo")
    pet_notes = [n for n in comp_pet.process_drift_notes if "A1340/A1410" in n]
    assert pet_notes, "Expected PET crystallinity drift note"
    assert all(n.startswith(UNVALIDATED_GAUGE_PREFIX) for n in pet_notes)
    assert all("Lệch độ kết tinh PET" not in n for n in comp_pet.process_drift_notes)

    # 5. 8D HTML report renders [NOT_VALIDATED] warnings in both single & compare modes
    pg_cur = compute_industrial_process_gauges(sp_cur, material_family="PMMA")
    single_payload = {
        "decision": asdict(dec_cur),
        "level1": asdict(l1_cur),
        "process_gauges": pg_cur.to_dict(),
    }
    html_single = generate_8d_report_html(mode="single", payload=single_payload)
    assert "[NOT_VALIDATED]" in html_single
    assert UNVALIDATED_GAUGE_PREFIX in html_single

    html_cmp = generate_8d_report_html(mode="compare", payload=asdict(comp))
    assert UNVALIDATED_GAUGE_PREFIX in html_cmp
    assert "Lệch trạng thái đóng rắn keo SGA" not in html_cmp

    # 6. UI app.js static contract: no pass/fail badge coloring for unvalidated SGA cure
    app_js = (Path(__file__).resolve().parents[1] / "src" / "spectra_axiom" / "ui" / "app.js").read_text(encoding="utf-8")
    assert "'NOT_VALIDATED'" in app_js
    assert "'CURED_ACRYLATE'" not in app_js.split("function badgeClass")[1].split("}")[0]
    assert "'UNCURED_MONOMER'" not in app_js.split("function badgeClass")[1].split("}")[0]
    assert "PP Iso (Chưa kiểm chứng)" in app_js
    assert "PET Cryst (Chưa kiểm chứng)" in app_js
    assert "CI (Chưa kiểm chứng)" in app_js
    assert "OXIDATION · Chưa kiểm chứng" in app_js
    assert "FREE -NCO · Chưa kiểm chứng" in app_js


def test_round6_saturated_transmission_pe_accepted_and_non_pe_rejected() -> None:
    """Thick-film transmission PE with flat-saturated 1465/720 cm^-1 bands & blacked-out 2918 cm^-1
    must compute SAUB carbonyl_oxidation_index (NOT_VALIDATED) in both hinted and auto modes,
    while rejecting hydroxyl_hydrolysis_index (no C-H reference) and saturated non-PE matrices."""
    wn = np.linspace(550.0, 4000.0, 1726)

    def _thick_pe(co_amp: float) -> np.ndarray:
        # Flat-top saturated CH2 scissoring (1435-1485) & rocking (708-735) clipped at A=6.0,
        # clean flanks at 1400/1500 and 700/750 cm^-1, blacked-out 2810-2990 C-H stretch,
        # and linear unsaturated oxidation C=O at 1715 cm^-1 (matching thick-film transmission UHMWPE).
        y = (
            np.minimum(45.0 * np.exp(-0.5 * ((wn - 1465.0) / 10.5) ** 2), 6.0)
            + np.minimum(45.0 * np.exp(-0.5 * ((wn - 722.0) / 6.5) ** 2), 6.0)
            + _lorentz(wn, 1376.0, 1.2, 8.0)
            + _lorentz(wn, 1715.0, co_amp, 16.0)
        )
        return np.clip(y, 0.0, 6.0)

    sp_unaged = condition_spectrum(wn, _thick_pe(0.05), modality="transmission")
    sp_aged = condition_spectrum(wn, _thick_pe(0.35), modality="transmission")

    for hint in ("", "PE"):
        r_un = _gauge_map(compute_industrial_process_gauges(sp_unaged, material_family=hint))
        r_ag = _gauge_map(compute_industrial_process_gauges(sp_aged, material_family=hint))
        assert r_un["carbonyl_oxidation_index"].applicable is True
        assert r_ag["carbonyl_oxidation_index"].applicable is True
        assert r_un["carbonyl_oxidation_index"].status == "NOT_VALIDATED"
        assert r_ag["carbonyl_oxidation_index"].status == "NOT_VALIDATED"
        assert r_un["carbonyl_oxidation_index"].interpretation.startswith("Chưa kiểm chứng")
        assert r_ag["carbonyl_oxidation_index"].value > r_un["carbonyl_oxidation_index"].value
        # Blacked-out 2810-2990 cm^-1 C-H stretch must keep HI rejected in both auto and hinted modes
        assert r_un["hydroxyl_hydrolysis_index"].applicable is False
        assert r_ag["hydroxyl_hydrolysis_index"].applicable is False

    # Saturated non-PE controls must still be rejected in auto mode:
    # (a) Saturated inorganic carbonate (broad 1415 + sharp 875)
    y_sat_carb = np.clip(
        np.minimum(_lorentz(wn, 1420.0, 35.0, 45.0), 6.0)
        + np.minimum(_lorentz(wn, 875.0, 12.0, 10.0), 6.0)
        + np.minimum(_lorentz(wn, 712.0, 12.0, 10.0), 6.0),
        0.0,
        6.0,
    )
    r_carb = _gauge_map(compute_industrial_process_gauges(condition_spectrum(wn, y_sat_carb, modality="transmission"), material_family=""))
    assert r_carb["carbonyl_oxidation_index"].applicable is False

    # (b) Saturated ester wax / triglyceride (1740 C=O + 1170 C-O-C + saturated 1465/720)
    y_sat_est = np.clip(
        _thick_pe(0.0)
        + _lorentz(wn, 1740.0, 3.2, 14.0)
        + _lorentz(wn, 1170.0, 2.6, 16.0),
        0.0,
        6.0,
    )
    r_est = _gauge_map(compute_industrial_process_gauges(condition_spectrum(wn, y_sat_est, modality="transmission"), material_family=""))
    assert r_est["carbonyl_oxidation_index"].applicable is False

    # (c) Saturated aromatic/amide polymer (1600/1540 present alongside saturated 1465/720)
    y_sat_ar = np.clip(
        _thick_pe(0.0)
        + _lorentz(wn, 1600.0, 1.5, 12.0)
        + _lorentz(wn, 1540.0, 1.5, 12.0),
        0.0,
        6.0,
    )
    r_ar = _gauge_map(compute_industrial_process_gauges(condition_spectrum(wn, y_sat_ar, modality="transmission"), material_family=""))
    assert r_ar["carbonyl_oxidation_index"].applicable is False
