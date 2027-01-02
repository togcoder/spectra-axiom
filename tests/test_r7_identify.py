"""Round 7 Target 1 tests: vibrational physics hardening and v4/v5 fusion abstention."""
from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace
import numpy as np
import pytest

from spectra_axiom.library import get_active_library
from spectra_axiom.unmix import _apply_v5_engines
from spectra_axiom.v5_identify import _check_group_physics, _get_cache, _prepare_query


def _synth_spectrum(peaks: list[tuple[float, float, float]], wn_min: float = 400.0, wn_max: float = 4000.0) -> tuple[np.ndarray, np.ndarray]:
    wn = np.linspace(wn_min, wn_max, 1801)
    y = np.zeros_like(wn)
    for center, amp, sigma in peaks:
        y += amp * np.exp(-0.5 * ((wn - center) / sigma) ** 2)
    return wn, y


@pytest.fixture(scope="module")
def v5_cache():
    return _get_cache(get_active_library())


def _prep(v5_cache, peaks: list[tuple[float, float, float]], wn_min: float = 400.0):
    wn, y = _synth_spectrum(peaks, wn_min=wn_min)
    q = _prepare_query(wn, y, v5_cache)
    assert q is not None
    return q


def test_r7_v5_identify_line_count_cap():
    """bench/ROUND7.md §1.4: v5_identify.py must stay <= 1,746 lines."""
    path = Path(__file__).resolve().parents[1] / "src" / "spectra_axiom" / "v5_identify.py"
    n_lines = len(path.read_text(encoding="utf-8").splitlines())
    assert n_lines <= 1746, f"v5_identify.py grew to {n_lines} lines (> 1746 cap)"


def test_r7_olefin_vetoes_and_positive_controls(v5_cache, monkeypatch):
    # Clean PE passes
    q_pe = _prep(v5_cache, [(2916, 1.0, 12), (2848, 0.85, 10), (1465, 0.55, 10), (720, 0.40, 8)])
    assert _check_group_physics("olefin", q_pe)[0] is True

    # Clean PP passes
    q_pp = _prep(v5_cache, [(2950, 0.95, 12), (2918, 1.0, 12), (2868, 0.70, 10), (1456, 0.65, 10), (1377, 0.60, 8), (1167, 0.25, 8), (973, 0.22, 8)])
    assert _check_group_physics("olefin", q_pp)[0] is True

    # Ester wax (beeswax / carnauba-like): 1738 + 1170 without PP 1377
    q_wax = _prep(v5_cache, [(2918, 1.0, 12), (2850, 0.85, 10), (1738, 0.16, 10), (1465, 0.45, 10), (1170, 0.16, 10), (720, 0.22, 8)])
    ok, rsn = _check_group_physics("olefin", q_wax)
    assert (ok, rsn) == (False, "olefin_veto_ester_wax")

    # Aromatic 1600 without PE 720 or PP 1167
    q_arom = _prep(v5_cache, [(2922, 1.0, 12), (2855, 0.75, 10), (1602, 0.35, 10), (1455, 0.55, 10)])
    ok, rsn = _check_group_physics("olefin", q_arom)
    assert (ok, rsn) == (False, "olefin_veto_aromatic_1600")

    # Terpene / diene alkene (790 + 3030 without PE 720 or PP 1377)
    q_terp = _prep(v5_cache, [(3030, 0.14, 10), (2925, 1.0, 14), (2860, 0.70, 12), (1452, 0.50, 12), (790, 0.30, 10)])
    ok, rsn = _check_group_physics("olefin", q_terp)
    assert (ok, rsn) == (False, "olefin_veto_terpene_alkene")

    # Toggle off restores previous pass behavior
    monkeypatch.setenv("SPECTRA_AXIOM_OFF", "r7_physics_hardening")
    assert _check_group_physics("olefin", q_wax)[0] is True
    assert _check_group_physics("olefin", q_arom)[0] is True
    assert _check_group_physics("olefin", q_terp)[0] is True


def test_r7_polyester_ortho_phthalate_and_phenyl_blend(v5_cache, monkeypatch):
    # Clean PET passes (has para 725 + 873 + 1018)
    q_pet = _prep(v5_cache, [(1715, 1.0, 12), (1245, 0.90, 14), (1095, 0.70, 14), (1018, 0.35, 8), (873, 0.25, 8), (725, 0.65, 8)])
    assert _check_group_physics("polyester", q_pet)[0] is True

    # Ortho-phthalate plasticizer (BBP/DBP-like): 1724 + 1275 + 1120 + 1072 + 742, no para 725/873
    q_phth = _prep(v5_cache, [(2955, 0.35, 15), (1724, 1.0, 12), (1600, 0.18, 8), (1580, 0.16, 8), (1275, 0.95, 12), (1120, 0.50, 10), (1072, 0.40, 10), (742, 0.45, 9)])
    assert _check_group_physics("polyester", q_phth) == (False, "polyester_veto_ortho_phthalate")

    # PMMA + PS / MBS blend: ester 1730 + 1148 + phenyl doublet 698/756, no 725
    q_blend = _prep(v5_cache, [(2950, 0.40, 15), (1730, 1.0, 12), (1450, 0.35, 12), (1148, 0.80, 14), (756, 0.45, 9), (698, 0.65, 8)])
    assert _check_group_physics("polyester", q_blend) == (False, "polyester_veto_phenyl_blend")

    monkeypatch.setenv("SPECTRA_AXIOM_OFF", "r7_physics_hardening")
    assert _check_group_physics("polyester", q_phth)[0] is True
    assert _check_group_physics("polyester", q_blend)[0] is True


def test_r7_pvc_styrenic_pu_and_chloroprene_hardening(v5_cache, monkeypatch):
    # Clean PVC passes
    q_pvc = _prep(v5_cache, [(2910, 0.45, 15), (1428, 0.70, 12), (1254, 0.75, 12), (960, 0.40, 12), (615, 0.85, 12), (690, 0.60, 12)])
    assert _check_group_physics("pvc", q_pvc)[0] is True

    # Rubber / hydrocarbon lacking 1254 and 595-710 C-Cl peaks fails pvc
    q_no_ccl = _prep(v5_cache, [(2920, 1.0, 15), (2850, 0.80, 12), (1435, 0.65, 12), (966, 0.50, 10)])
    assert _check_group_physics("pvc", q_no_ccl) == (False, "pvc_no_ccl_or_chcl_peak")

    # Strong-ester low-C-H spectrum (co_est ~ 0.66, ch_str ~ 0.08) fails pvc under tightened 0.60 cutoff
    q_est = _prep(v5_cache, [(2920, 0.07, 15), (1718, 0.66, 12), (1254, 1.0, 14), (1098, 0.70, 14), (724, 0.55, 8)])
    assert _check_group_physics("pvc", q_est) == (False, "pvc_veto_ester_no_ch")

    # Clean PS passes styrenic; 700-only spectrum without C-H, 1493, or 756 fails
    q_ps = _prep(v5_cache, [(3026, 0.40, 12), (2922, 0.55, 14), (1601, 0.30, 8), (1493, 0.60, 8), (1452, 0.55, 10), (756, 0.75, 10), (698, 1.0, 8)])
    assert _check_group_physics("styrenic", q_ps)[0] is True
    q_inorg_700 = _prep(v5_cache, [(1600, 0.14, 10), (1050, 1.0, 35), (700, 0.45, 10)])
    assert _check_group_physics("styrenic", q_inorg_700) == (False, "styrenic_no_ch_or_ring")

    # Clean PU passes; monotonic 1584 shoulder without distinct 1530 peak fails pu
    q_pu = _prep(v5_cache, [(3330, 0.40, 40), (2930, 0.55, 18), (1720, 1.0, 14), (1532, 0.75, 12), (1225, 0.65, 14), (1075, 0.55, 16)])
    assert _check_group_physics("pu", q_pu)[0] is True
    q_pu_sh = _prep(v5_cache, [(3350, 0.45, 45), (2930, 0.55, 18), (1728, 1.0, 14), (1586, 0.70, 26), (1250, 0.65, 16), (1100, 0.55, 18)])
    assert _check_group_physics("pu", q_pu_sh) == (False, "pu_no_amide2")

    # Clean CR passes; CH2-only without 1658 C=C fails chloroprene
    q_cr = _prep(v5_cache, [(2920, 0.50, 14), (1658, 0.65, 12), (1430, 0.70, 12), (1118, 0.80, 14)])
    assert _check_group_physics("chloroprene", q_cr)[0] is True
    q_cr_bad = _prep(v5_cache, [(2920, 0.80, 14), (1435, 0.75, 12), (1050, 0.50, 20)])
    assert _check_group_physics("chloroprene", q_cr_bad) == (False, "chloroprene_no_bands")

    monkeypatch.setenv("SPECTRA_AXIOM_OFF", "r7_physics_hardening")
    assert _check_group_physics("pvc", q_no_ccl)[0] is True
    assert _check_group_physics("pvc", q_est)[0] is True
    assert _check_group_physics("styrenic", q_inorg_700)[0] is True
    assert _check_group_physics("chloroprene", q_cr_bad)[0] is True


def _make_stub_objects(wn: np.ndarray, y: np.ndarray, *, v4_fid: str | None, v4_tier: str, v4_abstain: bool = False):
    spec = SimpleNamespace(wavenumbers=wn, absorbance=y, raw_wavenumbers=wn, raw_absorbance=y, corrected=y, valid_mask=np.ones_like(wn, dtype=bool))
    ep = SimpleNamespace(
        family_id=v4_fid,
        species_id=None,
        verdict_tier=v4_tier,
        verdict_tier_vi="",
        verdict_label_en="",
        verdict_label_vi="",
        should_abstain=v4_abstain,
        composite_hypothesis=None,
        reliability_band="HIGH" if not v4_abstain else "ABSTAIN",
        identified_name=v4_fid,
        engine_source="v4",
        abstention_explanation_en=None,
        abstention_explanation_vi=None,
        closest_rival=None,
        top_candidates=[{"family_id": v4_fid, "support_score": 0.90}] if v4_fid else [],
        self_error_detected=False,
        evidence_bands=["1725"],
        overall_confidence=0.90,
        decision_confidence=0.90,
        support_margin=0.25,
        separating_band=None,
        library_status=None,
        v5_mix_result=None,
        uncertainty_decomposition={},
        calibrated_reliability=0.90,
        subclass_id=None,
        falsification_checks=[],
    )
    forensics = SimpleNamespace(ir_inactive_suspect=False, low_snr_unreliable=False)
    decision = SimpleNamespace(
        expert_protocol=ep,
        unified_diagnostics={},
        forensics=forensics,
        level3_material=v4_fid,
        level3_material_vi=v4_fid,
        decision_level="LEVEL_3_MATERIAL" if not v4_abstain else "LEVEL_1_FUNCTIONAL_ONLY",
        abstention_reason=None,
    )
    return spec, decision, ep


def test_r7_unmix_v4_v5_disagreement_abstains_and_toggles(monkeypatch):
    import spectra_axiom.v5_bridge as v5b
    from spectra_axiom.v5_bridge import V5BridgeResult

    wn, y = _synth_spectrum([(2950, 0.5, 15), (1730, 1.0, 12), (1150, 0.8, 14)])
    v5_stub = V5BridgeResult(
        name="polyester",
        family_id="polyester",
        species_id="pet",
        confidence=0.88,
        evidence_bands=["1715"],
        closest_rival=None,
        separating_band=None,
        mixture_components=[],
    )
    monkeypatch.setattr(v5b, "run_v5_engines", lambda *a, **kw: v5_stub)

    # Disagreement: v5=polyester vs v4=acrylic -> abstain
    spec, decision, ep = _make_stub_objects(wn, y, v4_fid="acrylic", v4_tier="T3_MATERIAL_FAMILY")
    _apply_v5_engines(spec, decision)
    assert ep.should_abstain is True
    assert ep.verdict_tier == "T2_CHEMICAL_SUBCLASS"
    assert ep.engine_source == "v4_v5_disagreement_abstain"
    assert ep.identified_name is None
    assert ep.closest_rival == "polyester vs acrylic"
    assert any(c.get("family_id") == "polyester" for c in ep.top_candidates)

    # Agreement: v5=polyester vs v4=pet -> stays named
    spec2, decision2, ep2 = _make_stub_objects(wn, y, v4_fid="pet", v4_tier="T3_MATERIAL_FAMILY")
    _apply_v5_engines(spec2, decision2)
    assert ep2.should_abstain is False
    assert ep2.identified_name is not None

    # Toggle off: disagreement no longer abstains
    monkeypatch.setenv("SPECTRA_AXIOM_OFF", "r7_v4_v5_disagreement_abstain")
    spec3, decision3, ep3 = _make_stub_objects(wn, y, v4_fid="acrylic", v4_tier="T3_MATERIAL_FAMILY")
    _apply_v5_engines(spec3, decision3)
    assert ep3.should_abstain is False
    assert ep3.identified_name is not None


def test_r7_unmix_v4_fallback_physics_vet_and_toggle(monkeypatch):
    import spectra_axiom.v5_bridge as v5b
    from spectra_axiom.v5_bridge import V5BridgeResult

    # Hydrocarbon spectrum lacking PVC 1254 & 615-690 bands
    wn, y = _synth_spectrum([(2920, 1.0, 15), (2850, 0.80, 12), (1435, 0.65, 12), (966, 0.50, 10)])
    v5_abstain = V5BridgeResult(
        name=None,
        family_id=None,
        species_id=None,
        confidence=0.20,
        evidence_bands=[],
        closest_rival=None,
        separating_band=None,
        mixture_components=[],
    )
    monkeypatch.setattr(v5b, "run_v5_engines", lambda *a, **kw: v5_abstain)

    spec, decision, ep = _make_stub_objects(wn, y, v4_fid="pvc", v4_tier="T3_MATERIAL_FAMILY")
    _apply_v5_engines(spec, decision)
    assert ep.should_abstain is True
    assert ep.identified_name is None
    assert "pvc_no_ccl_or_chcl_peak" in (ep.abstention_explanation_en or "")

    # Toggle off lets unvetted v4 fallback stay named
    monkeypatch.setenv("SPECTRA_AXIOM_OFF", "r7_v4_fallback_physics_vet")
    spec2, decision2, ep2 = _make_stub_objects(wn, y, v4_fid="pvc", v4_tier="T3_MATERIAL_FAMILY")
    _apply_v5_engines(spec2, decision2)
    assert ep2.should_abstain is False
    assert ep2.identified_name is not None

    # Degenerate all-zero spectrum does not crash _v4_fid_passes_v5_physics
    monkeypatch.delenv("SPECTRA_AXIOM_OFF", raising=False)
    wn0 = np.linspace(400.0, 4000.0, 1801)
    spec0, decision0, ep0 = _make_stub_objects(wn0, np.zeros_like(wn0), v4_fid="pvc", v4_tier="T3_MATERIAL_FAMILY")
    _apply_v5_engines(spec0, decision0)
