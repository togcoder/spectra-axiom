"""Unit tests for Round 3 unknown-rejection vetoes and cross-domain OOD scoring.

Covers:
  - ROUND3 §4 removal of spectral_entropy from v5_identify and _cross_domain_scoring
  - r3_required_band_veto (universal vibrational required-band physics)
  - r3_ligo_subband_chi2 (Allen 2005 / Usman 2016 equal-energy sub-band chi^2 & reweighted rho)
  - r3_asnorm_cohort (Thienpondt 2020/2021 query Z-norm & class T-norm)
  - r3_mahavar_subspace_ood (Kim & Yoon 2026 dual-view local class-subspace SVD residual)
  - r3_unexplained_peak_veto (Fei 2026 bidirectional prominent-peak accountability & band exclusions)
  - SPECTRA_AXIOM_OFF toggleability for every Round 3 switch
"""
from __future__ import annotations

import inspect
import numpy as np
import pytest

from spectra_axiom import _cross_domain_scoring as cds
from spectra_axiom import v5_identify as v5


def _make_grid() -> np.ndarray:
    return np.linspace(450.0, 4000.0, 888, dtype=np.float64)


def _gauss(wn: np.ndarray, center: float, width: float, amp: float = 1.0) -> np.ndarray:
    return amp * np.exp(-0.5 * ((wn - center) / width) ** 2)


def _make_query_from_peaks(peaks: list[tuple[float, float, float]]) -> dict:
    wn = _make_grid()
    y = np.zeros_like(wn)
    for c, w, a in peaks:
        y += _gauss(wn, c, w, a)
    valid = np.ones_like(wn, dtype=bool)
    return {
        "wn": wn,
        "bc_clean": y.astype(np.float64),
        "bc_all": y.astype(np.float64),
        "valid_good": valid,
        "valid_raw": valid,
        "q_wn_min": float(wn[0]),
        "sigma": 0.005,
    }


def test_spectral_entropy_removed_per_round3_sec4():
    """ROUND3 §4: spectral_entropy must be completely absent from v5_identify & _cross_domain_scoring."""
    assert not hasattr(cds, "_spectral_entropy_sim")
    assert not hasattr(v5, "_spectral_entropy_sim")
    assert "spectral_entropy" not in inspect.getsource(cds)
    assert "spectral_entropy" not in inspect.getsource(v5)


def test_ligo_equal_energy_subband_chi2_separates_single_band_mimic():
    """Multi-band match achieves rw ~ 1.0, chi2 ~ 0; single-band-only mimic is strongly penalized."""
    wn = _make_grid()
    ref = (
        _gauss(wn, 700, 18, 0.8)
        + _gauss(wn, 1050, 22, 0.9)
        + _gauss(wn, 1450, 20, 0.7)
        + _gauss(wn, 1730, 18, 1.0)
        + _gauss(wn, 2920, 25, 0.85)
    )
    # Query matching only the 1730 cm^-1 carbonyl band, missing the other four
    mimic = _gauss(wn, 1730, 18, 1.0) + _gauss(wn, 1280, 18, 0.9)
    n_wn = wn.size
    c_bc = ref[:, None].astype(np.float32)
    c_d1 = np.gradient(ref)[:, None].astype(np.float32)
    c_m = np.ones_like(c_bc, dtype=np.float32)
    ones_w = np.ones(n_wn, dtype=np.float64)
    bs = np.zeros(1, dtype=np.int32)
    rw1_s, c1_s, rw0_s, c0_s = cds.ligo_best_top_k_consistency(
        np.gradient(ref)[None, :].astype(np.float32), np.ones((1, n_wn), np.float32),
        ref[None, :].astype(np.float32), np.ones((1, n_wn), np.float32),
        c_d1, c_m, c_bc, c_m, bs, [0], ones_w, ones_w, use_ric=False, k_max=1, p_bins=6,
    )
    rw1_m, c1_m, rw0_m, c0_m = cds.ligo_best_top_k_consistency(
        np.gradient(mimic)[None, :].astype(np.float32), np.ones((1, n_wn), np.float32),
        mimic[None, :].astype(np.float32), np.ones((1, n_wn), np.float32),
        c_d1, c_m, c_bc, c_m, bs, [0], ones_w, ones_w, use_ric=False, k_max=1, p_bins=6,
    )
    assert rw0_s > 0.99 and rw1_s > 0.99 and c0_s < 0.05
    assert c0_m > 1.5 and rw0_m < 0.45


def test_cohort_znorm_and_class_tnorm_invariants():
    """Cohort Z-norm rewards clear winners and penalizes flat impostor cohorts."""
    z_clear = cds.cohort_znorm_score(0.88, [0.55, 0.54, 0.52, 0.50, 0.48, 0.45], top_k=6)
    z_ambig = cds.cohort_znorm_score(0.72, [0.71, 0.70, 0.69, 0.68, 0.67, 0.66], top_k=6)
    assert z_clear > 8.0
    assert z_ambig < 1.5

    # Synthetic 4-class cache for T-norm precomputation
    wn = _make_grid()
    n_wn = wn.size
    rng = np.random.default_rng(42)
    centers = [700.0, 1100.0, 1500.0, 1730.0]
    cols, grps = [], []
    for ci, ctr in enumerate(centers):
        for k in range(4):
            v = _gauss(wn, ctr + k * 2.0, 20.0, 1.0) + 0.01 * rng.normal(size=n_wn)
            cols.append(np.maximum(v, 0.0))
            grps.append(f"grp{ci}")
    BC = np.column_stack(cols).astype(np.float32)
    D1 = np.gradient(BC, axis=0).astype(np.float32)
    grps_arr = np.asarray(grps, dtype=object)
    cache = {
        "D1": D1,
        "BC": BC,
        "fp_wn": wn <= 1800.0,
        "wn_min": np.full(BC.shape[1], float(wn[0]), dtype=np.float64),
        "group_rows": {f"grp{ci}": np.flatnonzero(grps_arr == f"grp{ci}") for ci in range(4)},
    }
    tnorm = cds.compute_class_tnorm_stats(cache)
    assert set(tnorm.keys()) == {"grp0", "grp1", "grp2", "grp3"}
    assert cache.get("asnorm_tnorm") is tnorm
    for mu_t, sd_t in tnorm.values():
        assert mu_t < 0.35 and sd_t >= 0.03


def test_local_subspace_svd_and_pos_residual_fp():
    """In-subspace query yields tiny SVD residual; orthogonal foreign peak yields large residual."""
    wn = _make_grid()
    n_wn = wn.size
    b1 = _gauss(wn, 1050, 20, 1.0) + _gauss(wn, 2920, 25, 0.7)
    b2 = _gauss(wn, 1120, 20, 1.0) + _gauss(wn, 2855, 25, 0.7)
    c_bc = np.column_stack([b1, b2]).astype(np.float32)
    c_d1 = np.gradient(c_bc, axis=0).astype(np.float32)
    c_m = np.ones_like(c_bc, dtype=np.float32)

    q_in = (0.6 * b1 + 0.4 * b2).astype(np.float32)
    q_out = (0.6 * b1 + 0.9 * _gauss(wn, 1605, 16, 1.0)).astype(np.float32)
    ones_w = np.ones(n_wn, dtype=np.float64)
    best_shift = np.zeros(2, dtype=np.int32)

    sub0_in, sub1_in = cds.local_subspace_svd_residuals(
        np.gradient(q_in)[None, :], np.ones((1, n_wn), np.float32),
        q_in[None, :], np.ones((1, n_wn), np.float32),
        c_d1, c_m, c_bc, c_m, best_shift, [0, 1], ones_w, ones_w, use_ric=False,
    )
    sub0_out, sub1_out = cds.local_subspace_svd_residuals(
        np.gradient(q_out)[None, :], np.ones((1, n_wn), np.float32),
        q_out[None, :], np.ones((1, n_wn), np.float32),
        c_d1, c_m, c_bc, c_m, best_shift, [0, 1], ones_w, ones_w, use_ric=False,
    )
    q_shift = (_gauss(wn, 1054, 20, 1.0) + _gauss(wn, 2924, 25, 0.7)).astype(np.float32)
    _, pfp_in = cds.shift_tolerant_pos_residual_fp(
        wn, q_shift[None, :], np.ones((1, n_wn), np.float32),
        c_bc, c_m, best_shift, [0, 1], ones_w, ones_w, use_ric=False,
    )
    _, pfp_out = cds.shift_tolerant_pos_residual_fp(
        wn, q_out[None, :], np.ones((1, n_wn), np.float32),
        c_bc, c_m, best_shift, [0, 1], ones_w, ones_w, use_ric=False,
    )
    assert sub0_in < 0.02 and sub1_in < 0.02
    assert sub0_out > 0.55 and sub1_out > 0.55
    assert pfp_in < 0.08 and pfp_out > 0.50


def test_bidir_peak_accountability_catches_extra_and_missing_peaks():
    """Joint per-exemplar peak accountability detects both unexplained query peaks and missing ref peaks."""
    wn = _make_grid()
    n_wn = wn.size
    ref = _gauss(wn, 1050, 18, 1.0) + _gauss(wn, 1450, 18, 0.8) + _gauss(wn, 2920, 22, 0.9)
    q_extra = ref + _gauss(wn, 1735, 16, 0.95)
    q_missing = _gauss(wn, 1050, 18, 1.0) + _gauss(wn, 2920, 22, 0.9)

    c_bc = ref[:, None].astype(np.float32)
    c_m = np.ones_like(c_bc, dtype=np.float32)
    ones_w = np.ones(n_wn, dtype=np.float64)
    bs = np.zeros(1, dtype=np.int32)

    q2r_ok, r2q_ok, f1_ok = cds.bidir_peak_accountability(
        ref[None, :].astype(np.float32), np.ones((1, n_wn), np.float32),
        c_bc, c_m, bs, [0], ones_w, ones_w, use_ric=False,
    )
    q2r_ex, r2q_ex, f1_ex = cds.bidir_peak_accountability(
        q_extra[None, :].astype(np.float32), np.ones((1, n_wn), np.float32),
        c_bc, c_m, bs, [0], ones_w, ones_w, use_ric=False,
    )
    q2r_ms, r2q_ms, f1_ms = cds.bidir_peak_accountability(
        q_missing[None, :].astype(np.float32), np.ones((1, n_wn), np.float32),
        c_bc, c_m, bs, [0], ones_w, ones_w, use_ric=False,
    )
    assert f1_ok == pytest.approx(1.0) and q2r_ok == 0.0 and r2q_ok == 0.0
    assert q2r_ex > 0.20 and f1_ex < 0.89
    assert r2q_ms > 0.20 and f1_ms < 0.89


def test_r3_physics_vetoes_and_feature_toggles(monkeypatch):
    """Required-band and unexplained-peak physics vetoes fire on invalid mimics and respect SPECTRA_AXIOM_OFF."""
    # 1. Aromatic ester/acid (1750 + 1605 + 755) must not pass as cellulose (aliphatic carbohydrate)
    q_arom_ester = _make_query_from_peaks([
        (1750, 15, 1.0), (1605, 12, 0.7), (1370, 14, 0.4), (1220, 18, 0.8), (1050, 20, 0.7), (755, 12, 0.6),
    ])
    monkeypatch.setenv("SPECTRA_AXIOM_OFF", "")
    ok_on, why_on = v5._check_group_physics("cellulose", q_arom_ester)
    assert not ok_on and why_on == "cellulose_veto_aromatic_ester"
    monkeypatch.setenv("SPECTRA_AXIOM_OFF", "r3_unexplained_peak_veto")
    ok_off, _ = v5._check_group_physics("cellulose", q_arom_ester)
    assert ok_off

    # 2. Polysaccharide-dominated C-O-C (1050 >> Amide I 1650) must not pass as protein
    q_glyco = _make_query_from_peaks([
        (3320, 80, 0.5), (1650, 18, 0.55), (1550, 18, 0.45), (1060, 25, 1.0),
    ])
    monkeypatch.setenv("SPECTRA_AXIOM_OFF", "")
    ok_on, why_on = v5._check_group_physics("protein", q_glyco)
    assert not ok_on and why_on == "protein_veto_polysaccharide_coc"
    monkeypatch.setenv("SPECTRA_AXIOM_OFF", "r3_unexplained_peak_veto")
    ok_off, _ = v5._check_group_physics("protein", q_glyco)
    assert ok_off

    # 3. Hydrated ether mimic without prominent CH2 peak (only broad OH tail) must not pass as PEG
    wn = _make_grid()
    y_min = _gauss(wn, 1100, 25, 1.0) + _gauss(wn, 3250, 350, 0.4)
    q_peg_mimic = {
        "wn": wn, "bc_clean": y_min, "bc_all": y_min,
        "valid_good": np.ones_like(wn, bool), "valid_raw": np.ones_like(wn, bool),
        "q_wn_min": float(wn[0]), "sigma": 0.005,
    }
    monkeypatch.setenv("SPECTRA_AXIOM_OFF", "")
    ok_on, why_on = v5._check_group_physics("peg", q_peg_mimic)
    assert not ok_on and why_on == "peg_no_aliphatic_ether_signature"
    monkeypatch.setenv("SPECTRA_AXIOM_OFF", "r3_unexplained_peak_veto")
    ok_off, _ = v5._check_group_physics("peg", q_peg_mimic)
    assert ok_off

    # 4. Non-acetate fatty ester (1740 + 1165, no 1235 acetate) must not pass as vinylester
    q_fatty = _make_query_from_peaks([
        (2920, 20, 0.9), (2852, 16, 0.65), (1742, 14, 1.0), (1462, 14, 0.4), (1165, 18, 0.85), (1235, 12, 0.10),
    ])
    monkeypatch.setenv("SPECTRA_AXIOM_OFF", "")
    ok_on, why_on = v5._check_group_physics("vinylester", q_fatty)
    assert not ok_on and why_on == "vinylester_veto_nonacetate_ester"

    # 5. Ester without urethane amide-II / N-H must not pass as polyurethane when r3_required_band_veto is ON
    q_ester_only = _make_query_from_peaks([(2950, 22, 0.6), (1730, 16, 1.0), (1150, 20, 0.8)])
    monkeypatch.setenv("SPECTRA_AXIOM_OFF", "")
    ok_on, why_on = v5._check_group_physics("pu", q_ester_only)
    assert not ok_on and why_on == "pu_no_urethane_amide2_or_nh"
    monkeypatch.setenv("SPECTRA_AXIOM_OFF", "r3_required_band_veto")
    ok_off, _ = v5._check_group_physics("pu", q_ester_only)
    assert ok_off
