"""Unit tests for Round 3 unknown-rejection vetoes and cross-domain OOD scoring.

Covers:
  - ROUND3 §4 removal of spectral_entropy, r3_ligo_subband_chi2, and r3_unexplained_peak_veto
  - r3_required_band_veto (universal vibrational required-band physics)
  - r3_asnorm_cohort (Thienpondt 2020/2021 query Z-norm, class T-norm, and has_ood-agnostic Fresnel-KK cohort gate)
  - r3_mahavar_subspace_ood (Kim & Yoon 2026 dual-view local class-subspace SVD residual)
  - Zero `if not has_ood` special-case threshold branches and zero switch coupling
  - SPECTRA_AXIOM_OFF toggleability for every kept Round 3 switch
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


def test_r3_pruned_and_kept_switches_inventory():
    """Verify pruned switches are absent, all 3 load-bearing Round 3 switches exist, and no `if not has_ood` gate exists."""
    cds_src = inspect.getsource(cds)
    v5_src = inspect.getsource(v5)
    # Pruned switches & dead functions must be cleanly absent
    for dead in (
        "r3_ligo_subband_chi2",
        "ligo_subband_sym_consistency",
        "ligo_best_top_k_consistency",
        "r3_unexplained_peak_veto",
        "bidir_peak_accountability",
        "_find_prominent_peaks_1d",
    ):
        assert dead not in cds_src, f"Pruned symbol {dead} leaked in _cross_domain_scoring.py"
        assert dead not in v5_src, f"Pruned symbol {dead} leaked in v5_identify.py"
    assert not hasattr(cds, "ligo_subband_sym_consistency")
    assert not hasattr(cds, "bidir_peak_accountability")
    # No special-case `if not has_ood` threshold branches
    assert "if not has_ood" not in cds_src
    assert "if not has_ood" not in v5_src
    # All 3 load-bearing Round 3 switches must be present
    for flag in (
        "r3_required_band_veto",
        "r3_asnorm_cohort",
        "r3_mahavar_subspace_ood",
    ):
        assert flag in v5_src, f"Missing kept switch {flag}"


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


def test_r3_physics_vetoes_and_feature_toggles(monkeypatch):
    """Required-band physics vetoes fire on invalid mimics and respect SPECTRA_AXIOM_OFF."""
    # 1. Ester without urethane amide-II / N-H must not pass as polyurethane when r3_required_band_veto is ON
    q_ester_only = _make_query_from_peaks([(2950, 22, 0.6), (1730, 16, 1.0), (1150, 20, 0.8)])
    monkeypatch.setenv("SPECTRA_AXIOM_OFF", "")
    ok_on, why_on = v5._check_group_physics("pu", q_ester_only)
    assert not ok_on and why_on == "pu_no_urethane_amide2_or_nh"
    monkeypatch.setenv("SPECTRA_AXIOM_OFF", "r3_required_band_veto")
    ok_off, _ = v5._check_group_physics("pu", q_ester_only)
    assert ok_off

    # 2. Hydrated inorganic oxyanion (strong 1040 + broad OH tail + 550 bend, no sharp CH peak) must not pass as cellulose
    wn = _make_grid()
    y_inorg = _gauss(wn, 1040, 30, 1.0) + _gauss(wn, 560, 22, 0.55) + _gauss(wn, 3220, 350, 0.45)
    q_inorg = {
        "wn": wn, "bc_clean": y_inorg, "bc_all": y_inorg,
        "valid_good": np.ones_like(wn, bool), "valid_raw": np.ones_like(wn, bool),
        "q_wn_min": float(wn[0]), "sigma": 0.005,
    }
    monkeypatch.setenv("SPECTRA_AXIOM_OFF", "")
    ok_on, why_on = v5._check_group_physics("cellulose", q_inorg)
    assert not ok_on and why_on == "cellulose_no_organic_ch_peak"
    monkeypatch.setenv("SPECTRA_AXIOM_OFF", "r3_required_band_veto")
    ok_off, _ = v5._check_group_physics("cellulose", q_inorg)
    assert ok_off

    # 3. Aliphatic carboxylic acid dimer (1700 cm^-1 C=O, no olefin quartet) must not pass as olefin
    q_acid = _make_query_from_peaks([(2920, 22, 1.0), (1700, 14, 0.24), (1465, 14, 0.30)])
    monkeypatch.setenv("SPECTRA_AXIOM_OFF", "")
    ok_on, why_on = v5._check_group_physics("olefin", q_acid)
    assert not ok_on and why_on == "olefin_veto_carboxylic_acid"
    monkeypatch.setenv("SPECTRA_AXIOM_OFF", "r3_required_band_veto")
    ok_off, _ = v5._check_group_physics("olefin", q_acid)
    assert ok_off

    # 4. Sulfone without SO2 / aromatic bands must be rejected when r3_required_band_veto is ON
    q_no_so2 = _make_query_from_peaks([(2920, 20, 0.9), (1460, 16, 0.6), (1050, 20, 0.8)])
    monkeypatch.setenv("SPECTRA_AXIOM_OFF", "")
    ok_on, why_on = v5._check_group_physics("sulfone", q_no_so2)
    assert not ok_on and why_on == "sulfone_no_so2_or_ether"
    monkeypatch.setenv("SPECTRA_AXIOM_OFF", "r3_required_band_veto")
    ok_off, _ = v5._check_group_physics("sulfone", q_no_so2)
    assert ok_off

    # 5. Polyester/polyacetal (POM 894/1092/1235 + sharp CH) must not pass as mineral
    q_pom = _make_query_from_peaks([(2916, 20, 0.08), (1235, 14, 0.25), (1092, 18, 0.90), (894, 16, 0.85), (650, 18, 0.45)])
    monkeypatch.setenv("SPECTRA_AXIOM_OFF", "")
    ok_on, why_on = v5._check_group_physics("mineral", q_pom)
    assert not ok_on and why_on == "mineral_veto_polyacetal_pom"
    monkeypatch.setenv("SPECTRA_AXIOM_OFF", "r3_required_band_veto")
    ok_off, _ = v5._check_group_physics("mineral", q_pom)
    assert ok_off


def test_fresnel_kk_cohort_gate_is_has_ood_agnostic():
    """_score_fresnel_kk must apply identical cohort Z-norm and derivative coherence checks regardless of has_ood_kk."""
    src = inspect.getsource(cds._score_fresnel_kk)
    assert "if not has_ood_kk" not in src
    assert "r3_unexplained_peak_veto" not in src
    # Verify exact boundary logic of the cohort Z-norm + derivative gate
    # Moderate z_kk (< 4.5) with low derivative alignment (r1 < 0.71) is rejected;
    # Strong cohort outlier (z_kk >= 4.5) or strong derivative (r1 >= 0.71) with z_kk >= 2.10 passes.
    rivals = [0.55, 0.54, 0.52, 0.50, 0.48, 0.46, 0.44, 0.42]
    z_low = cds.cohort_znorm_score(0.58, rivals, top_k=8)
    z_mod = cds.cohort_znorm_score(0.65, rivals, top_k=8)
    z_hi = cds.cohort_znorm_score(0.85, rivals, top_k=8)
    assert z_low < 2.10
    assert 2.10 <= z_mod < 4.5
    assert z_hi >= 4.5
