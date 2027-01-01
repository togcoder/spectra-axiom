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
