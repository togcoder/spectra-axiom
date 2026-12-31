"""Spectra-Axiom v5 FTIR Material Identification Engine (Round 5).

Core Scientific Principle:
    "Use the reference library (`lib`) to retrieve candidates; use Axiom's
    vibrational physics rules both to sanitize physically impossible library
    exemplars and to veto false candidates and out-of-scope (OOD) spectra."
"""
from __future__ import annotations

from typing import Any

import numpy as np
from spectra_axiom._fast_dsp import savgol_filter

from spectra_axiom._cross_domain_scoring import (
    _band_max,
    _baseline_remove_query,
    _classify_pe_pp,
    _detrend_linear_matrix,
    _erode_1d,
    _estimate_noise_sigma,
    _is_ptfe_on_silicate,
    _shift_series,
    _band_min,
    _band_prom,
    _build_fresnel_kk_bank,
    _check_optical_constellations,
    _check_residual_veto,
    _cut_climb_rlap_gate,
    _r4_cut_margin_guard,
    _detrend_linear_vec,
    _score_fresnel_kk,
    _snid_group_lap,
    _vectorized_lib_physics_mask,
    _vim_residual_check,
    arpls_baseline,
    bidir_peak_accountability,
    local_band_peak_prom,
    cohort_znorm_score,
    compute_class_tnorm_stats,
    local_subspace_svd_residuals,
    peak_constellation_sim,
    shift_tolerant_pos_residual_fp,
)
from spectra_axiom.library import is_feature_off

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------
_SCREEN_SHIFTS: tuple[float, ...] = (-3.0, 0.0, 3.0)
_FINE_SHIFTS: tuple[float, ...] = (-6.0, -3.0, 0.0, 3.0, 6.0)
_CO2_LO: float = 2292.0
_CO2_HI: float = 2408.0
# Mask atmospheric CO2 combination band (3715-3745 cm^-1) while keeping clay OH (3624-3696 cm^-1)
_HI_CUTOFF: float = 3700.0
_FP_LO: float = 550.0
_FP_HI: float = 1850.0
_MIN_OVERLAP_PTS: int = 140
_SG1_WIN: int = 9
_SG1_POLY: int = 3

_MINERAL_SUBGROUPS: frozenset[str] = frozenset({"silicate", "carbonate", "sulfate", "oxide"})
_MINERAL_ALL: frozenset[str] = _MINERAL_SUBGROUPS | frozenset({"mineral"})

_LIB_CACHE: dict[int, dict[str, Any]] = {}


# ---------------------------------------------------------------------------
# Signal conditioning helpers
# ---------------------------------------------------------------------------


# ---------------------------------------------------------------------------
# Stage 0: Vectorized Library Physics Sanitization & Multi-View Cache
# ---------------------------------------------------------------------------


def _compute_clean_ood_mask(
    wn: np.ndarray,
    D1: np.ndarray,
    D1_sq: np.ndarray,
    M1: np.ndarray,
    BC: np.ndarray,
    BC_sq: np.ndarray,
    MBC: np.ndarray,
    wn_min: np.ndarray,
    groups: np.ndarray,
    is_ood: np.ndarray,
) -> np.ndarray:
    """Return boolean mask of genuine OOD rows, excluding in-scope spectral decoys.

    An OOD library row is excluded from OOD-rejection gates only when it is both
    spectroscopically indistinguishable from a specific named in-scope class
    (high dual-view or 1st-derivative similarity) AND satisfies every mandatory
    vibrational-physics rule of that class (while genuine OODs like ester waxes
    or non-target inorganics fail in-scope physics vetoes and are preserved).
    """
    is_ood_clean = is_ood.copy()
    ood_rows = np.flatnonzero(is_ood)
    in_rows = np.flatnonzero((~is_ood) & (groups != "mineral"))
    if ood_rows.size == 0 or in_rows.size == 0:
        return is_ood_clean

    # Fast 2x-strided normalized float32 prefilter (2 BLAS matmuls instead of 8),
    # followed by exact full-grid mutual-overlap verification on the top-5 hits per OOD row.
    O_d1_s = D1[::2, ood_rows]
    O_bc_s = BC[::2, ood_rows]
    I_d1_s = D1[::2, in_rows]
    I_bc_s = BC[::2, in_rows]

    O_d1_n = O_d1_s / np.maximum(np.linalg.norm(O_d1_s, axis=0, keepdims=True), np.float32(1e-6))
    I_d1_n = I_d1_s / np.maximum(np.linalg.norm(I_d1_s, axis=0, keepdims=True), np.float32(1e-6))
    O_bc_n = O_bc_s / np.maximum(np.linalg.norm(O_bc_s, axis=0, keepdims=True), np.float32(1e-6))
    I_bc_n = I_bc_s / np.maximum(np.linalg.norm(I_bc_s, axis=0, keepdims=True), np.float32(1e-6))

    approx_r1 = O_d1_n.T @ I_d1_n
    approx_rb = O_bc_n.T @ I_bc_n
    approx_comb = np.float32(0.55) * approx_r1 + np.float32(0.45) * approx_rb

    n_in = in_rows.size
    k_top = min(5, n_in)
    for k in range(ood_rows.size):
        ac_k = approx_comb[k]
        ar1_k = approx_r1[k]
        if float(np.max(ac_k)) < 0.62 and float(np.max(ar1_k)) < 0.78:
            continue
        top_c = np.argpartition(ac_k, -k_top)[-k_top:] if n_in > k_top else np.arange(n_in)
        top_r = np.argpartition(ar1_k, -k_top)[-k_top:] if n_in > k_top else np.arange(n_in)
        cand_in = in_rows[np.unique(np.concatenate([top_c, top_r]))]

        oi = int(ood_rows[k])
        od1 = D1[:, oi].astype(np.float64, copy=False)
        om1 = M1[:, oi].astype(np.float64, copy=False)
        obc = BC[:, oi].astype(np.float64, copy=False)
        ombc = MBC[:, oi].astype(np.float64, copy=False)

        c_m1 = M1[:, cand_in].astype(np.float64, copy=False)
        c_d1 = D1[:, cand_in].astype(np.float64, copy=False)
        c_d1sq = D1_sq[:, cand_in].astype(np.float64, copy=False)
        n1 = om1 @ c_m1
        r1 = np.where(n1 >= 80.0, (od1 @ c_d1) / np.sqrt(np.maximum(((od1 * od1) @ c_m1) * (om1 @ c_d1sq), 1e-12)), -1.0)

        c_mbc = MBC[:, cand_in].astype(np.float64, copy=False)
        c_bc = BC[:, cand_in].astype(np.float64, copy=False)
        c_bcsq = BC_sq[:, cand_in].astype(np.float64, copy=False)
        nb = ombc @ c_mbc
        rb = np.where(nb >= 80.0, (obc @ c_bc) / np.sqrt(np.maximum(((obc * obc) @ c_mbc) * (ombc @ c_bcsq), 1e-12)), -1.0)

        comb = np.where((n1 >= 80.0) & (nb >= 80.0), 0.55 * r1 + 0.45 * rb, -1.0)
        bi_c = int(np.argmax(comb))
        bi_r1 = int(np.argmax(r1))
        dual_hit = bool(comb[bi_c] >= 0.72 and r1[bi_c] >= 0.55 and rb[bi_c] >= 0.85)
        d1_hit = bool(r1[bi_r1] >= 0.85 and comb[bi_r1] >= 0.70)
        if not (dual_hit or d1_hit):
            continue

        valid_o = ombc > 0.5
        if not np.any(valid_o):
            continue
        q_o = {
            "wn": wn,
            "bc_clean": obc,
            "valid_good": valid_o,
            "q_wn_min": float(wn_min[oi]),
        }
        flagged = False
        if dual_hit:
            g_c = str(groups[cand_in[bi_c]])
            if _check_group_physics(g_c, q_o, is_kk=False)[0]:
                flagged = True
        if (not flagged) and d1_hit:
            g_r = str(groups[cand_in[bi_r1]])
            if _check_group_physics(g_r, q_o, is_kk=False)[0]:
                flagged = True
        if flagged:
            is_ood_clean[oi] = False

    return is_ood_clean


def _build_cache(lib) -> dict[str, Any]:
    wn = np.asarray(lib.wn, dtype=np.float64)
    n_wn = wn.size
    grp_raw = np.asarray(lib.group, dtype=object)
    mcls_raw = np.asarray(lib.material_class, dtype=object)

    is_empty_mineral = (grp_raw == "") & (mcls_raw == "mineral")
    usable = (grp_raw != "") | is_empty_mineral
    usable_idx = np.flatnonzero(usable)

    X_raw = np.asarray(lib.spectra[:, usable_idx], dtype=np.float32)
    groups_all = grp_raw[usable_idx].copy()
    groups_all[is_empty_mineral[usable_idx]] = "mineral"
    mcls_all = mcls_raw[usable_idx]
    n_tot = X_raw.shape[1]

    finite = np.isfinite(X_raw)
    not_co2 = ~((wn >= _CO2_LO) & (wn <= _CO2_HI))
    hi_ok = wn <= _HI_CUTOFF
    t_norm = np.linspace(-1.0, 1.0, n_wn, dtype=np.float64)
    half_sg = _SG1_WIN // 2

    D1 = np.zeros((n_wn, n_tot), dtype=np.float32)
    M1 = np.zeros((n_wn, n_tot), dtype=np.float32)
    BC = np.zeros((n_wn, n_tot), dtype=np.float32)
    MBC = np.zeros((n_wn, n_tot), dtype=np.float32)
    wn_min = np.full(n_tot, 4000.0, dtype=np.float32)

    pat_map: dict[bytes, list[int]] = {}
    for j in range(n_tot):
        pat_map.setdefault(finite[:, j].tobytes(), []).append(j)

    for cols in pat_map.values():
        col_arr = np.asarray(cols, dtype=np.int64)
        mask_1d = finite[:, col_arr[0]]
        idx_ok = np.flatnonzero(mask_1d)
        if idx_ok.size < 20:
            continue
        wn_min[col_arr] = float(wn[idx_ok[0]])
        sub = X_raw[idx_ok][:, col_arr].astype(np.float64)

        p5 = np.percentile(sub, 5, axis=0, keepdims=True)
        bc_sub = np.maximum(0.0, sub - np.minimum(p5, 0.0))
        m_bc = mask_1d & not_co2 & hi_ok
        BC[idx_ok[:, None], col_arr[None, :]] = bc_sub.astype(np.float32)
        BC[:, col_arr] *= m_bc[:, None].astype(np.float32)
        MBC[:, col_arr] = m_bc[:, None].astype(np.float32)

        if idx_ok.size >= _SG1_WIN + 4:
            d1_sub = savgol_filter(sub, _SG1_WIN, _SG1_POLY, deriv=1, axis=0, mode="interp")
            m_d1 = _erode_1d(mask_1d, half_sg) & not_co2 & hi_ok
            D1[idx_ok[:, None], col_arr[None, :]] = d1_sub.astype(np.float32)
            D1[:, col_arr] *= m_d1[:, None].astype(np.float32)
            v_d1 = np.flatnonzero(m_d1)
            if v_d1.size >= 10:
                sub_d1 = D1[:, col_arr]
                _detrend_linear_matrix(sub_d1, v_d1, t_norm)
                D1[:, col_arr] = sub_d1
            M1[:, col_arr] = m_d1[:, None].astype(np.float32)

    is_ood_all = groups_all == "OOD"
    phys_ok = _vectorized_lib_physics_mask(wn, BC, MBC > 0.5, groups_all)
    keep = (is_ood_all & (np.sum(MBC, axis=0) >= 80)) | ((~is_ood_all) & phys_ok & (np.sum(M1, axis=0) >= 80))
    keep_idx = np.flatnonzero(keep)

    D1 = np.ascontiguousarray(D1[:, keep_idx])
    M1 = np.ascontiguousarray(M1[:, keep_idx])
    BC = np.ascontiguousarray(BC[:, keep_idx])
    MBC = np.ascontiguousarray(MBC[:, keep_idx])
    wn_min = np.ascontiguousarray(wn_min[keep_idx])
    groups = groups_all[keep_idx]
    mcls = mcls_all[keep_idx]
    is_ood = groups == "OOD"

    group_rows: dict[str, np.ndarray] = {}
    for g in np.unique(groups):
        if g == "OOD":
            continue
        group_rows[str(g)] = np.flatnonzero(groups == g)
    ood_rows = np.flatnonzero(is_ood)
    is_ood_clean = _compute_clean_ood_mask(
        wn, D1, np.ascontiguousarray(D1 * D1), M1, BC, np.ascontiguousarray(BC * BC), MBC, wn_min, groups, is_ood
    )
    ood_rows_clean = np.flatnonzero(is_ood_clean)

    return dict(
        wn=wn,
        not_co2=not_co2,
        hi_ok=hi_ok,
        fp_wn=(wn >= _FP_LO) & (wn <= _FP_HI),
        t_norm=t_norm,
        D1=D1,
        D1_sq=np.ascontiguousarray(D1 * D1),
        M1=M1,
        BC=BC,
        BC_sq=np.ascontiguousarray(BC * BC),
        MBC=MBC,
        BC_tot_e=np.sum(BC * BC, axis=0).astype(np.float64),
        BC_tot_e_700=np.sum((BC * (wn >= 700.0)[:, None]) ** 2, axis=0).astype(np.float64),
        wn_min=wn_min,
        group=groups,
        mcls=mcls,
        is_ood=is_ood,
        is_ood_clean=is_ood_clean,
        group_rows=group_rows,
        ood_rows=ood_rows,
        ood_rows_clean=ood_rows_clean,
        fresnel_kk=None,
        fresnel_kk_built=False,
        w_atr_to_tr=np.clip(wn / 1500.0, 0.45, 2.20).astype(np.float64),
        w_tr_to_atr=np.clip(1500.0 / np.maximum(wn, 100.0), 0.45, 2.20).astype(np.float64),
    )


def _get_cache(lib) -> dict[str, Any]:
    key = lib.key
    c = _LIB_CACHE.get(key)
    if c is None:
        if len(_LIB_CACHE) >= 8:
            _LIB_CACHE.clear()
        c = _build_cache(lib)
        _LIB_CACHE[key] = c
    return c

# ---------------------------------------------------------------------------
# Query Preprocessing
# ---------------------------------------------------------------------------
def _prepare_query(wn: np.ndarray, y: np.ndarray, cache: dict[str, Any]) -> dict[str, Any] | None:
    wn_ref = cache["wn"]
    y_arr = np.asarray(y, dtype=np.float64)
    wn_in = np.asarray(wn, dtype=np.float64)

    if wn_in.size == wn_ref.size and np.allclose(wn_in, wn_ref, atol=1e-3):
        y_grid = y_arr.copy()
    else:
        ok_in = np.isfinite(wn_in) & np.isfinite(y_arr)
        if int(ok_in.sum()) < 40:
            return None
        w_s = wn_in[ok_in]
        y_s = y_arr[ok_in]
        if w_s[0] > w_s[-1]:
            w_s, y_s = w_s[::-1], y_s[::-1]
        y_grid = np.full(wn_ref.size, np.nan, dtype=np.float64)
        inside = (wn_ref >= w_s[0] - 1e-6) & (wn_ref <= w_s[-1] + 1e-6)
        y_grid[inside] = np.interp(wn_ref[inside], w_s, y_s)

    valid_raw = np.isfinite(y_grid)
    idx_ok = np.flatnonzero(valid_raw)
    if idx_ok.size < 40:
        return None

    y_ok = y_grid[idx_ok]
    sigma = _estimate_noise_sigma(y_ok)
    q_wn_min = float(wn_ref[idx_ok[0]])

    bc_ok = _baseline_remove_query(y_ok)
    bc_all = np.zeros(wn_ref.size, dtype=np.float64)
    bc_all[idx_ok] = bc_ok

    not_co2 = cache["not_co2"]
    hi_ok = cache["hi_ok"]
    t_norm = cache["t_norm"]
    half_sg = _SG1_WIN // 2

    valid_good = valid_raw & not_co2 & hi_ok
    bc_clean = np.where(valid_good, bc_all, 0.0)

    d1_full = np.zeros(wn_ref.size, dtype=np.float32)
    if idx_ok.size >= _SG1_WIN + 4:
        d1_ok = savgol_filter(y_ok, _SG1_WIN, _SG1_POLY, deriv=1, mode="interp")
        d1_full[idx_ok] = d1_ok.astype(np.float32)
    m_d1 = _erode_1d(valid_raw, half_sg) & not_co2 & hi_ok
    d1_clean = _detrend_linear_vec(d1_full, m_d1, t_norm)

    n_sh = len(_FINE_SHIFTS)
    Q_d1 = np.zeros((n_sh, wn_ref.size), dtype=np.float32)
    Q_m1 = np.zeros((n_sh, wn_ref.size), dtype=np.float32)
    Q_bc = np.zeros((n_sh, wn_ref.size), dtype=np.float32)
    Q_mbc = np.zeros((n_sh, wn_ref.size), dtype=np.float32)
    for si, dv in enumerate(_FINE_SHIFTS):
        Q_d1[si], Q_m1[si] = _shift_series(wn_ref, d1_clean, m_d1, dv)
        Q_bc[si], Q_mbc[si] = _shift_series(wn_ref, bc_clean.astype(np.float32), valid_good, dv)

    return dict(
        wn=wn_ref,
        q_wn_min=q_wn_min,
        y_raw=y_grid,
        valid_raw=valid_raw,
        valid_good=valid_good,
        bc_all=bc_all,
        bc_clean=bc_clean,
        sigma=sigma,
        Q_d1=Q_d1,
        Q_m1=Q_m1,
        Q_bc=Q_bc,
        Q_mbc=Q_mbc,
        bc_tot_e=float(np.sum(bc_clean * bc_clean)),
    )


# ---------------------------------------------------------------------------
# Stage 2: Axiom Vibrational Physics Checks & Vetoes
# ---------------------------------------------------------------------------


def _is_aromatic_mdi_urethane(q: dict[str, Any]) -> bool:
    """Detect aromatic-MDI polyurethane signature (1510 Ar + 1536 Amide II + 2900 CH + 1650/1720 C=O)."""
    wn = q["wn"]
    bc = q["bc_clean"]
    valid = q["valid_good"]
    scale = float(np.max(bc[valid]))
    if scale <= 1e-8:
        return False
    ar1510, _ = local_band_peak_prom(wn, bc, valid, scale, 1495.0, 1525.0, 1470.0, 1555.0)
    am1536, _ = local_band_peak_prom(wn, bc, valid, scale, 1515.0, 1560.0, 1485.0, 1585.0)
    ch2900, _ = local_band_peak_prom(wn, bc, valid, scale, 2825.0, 2985.0, 2750.0, 3050.0)
    am1, _ = _band_max(wn, bc, valid, scale, 1615.0, 1682.0)
    co_all, _ = _band_max(wn, bc, valid, scale, 1690.0, 1805.0)
    return bool(
        ar1510 >= 0.23
        and am1536 >= 0.25
        and ch2900 >= 0.045
        and am1 >= 0.28
        and co_all >= 0.18
    )


def _is_strict_inorganic_mineral(q: dict[str, Any]) -> tuple[bool, str]:
    """Strict inorganic mineral physics filter (vetoes organic polymers & amides)."""
    wn = q["wn"]
    bc = q["bc_clean"]
    valid = q["valid_good"]
    scale = float(np.max(bc[valid]))
    if scale <= 1e-8:
        return False, "zero_scale"

    pruned = not is_feature_off("prune_single_lab_rules")

    ch_str, obs_ch = _band_max(wn, bc, valid, scale, 2825.0, 2995.0)
    ch_2962, obs_ch2962 = _band_max(wn, bc, valid, scale, 2948.0, 2980.0)
    ar_1500, _ = _band_prom(wn, bc, valid, scale, 1488.0, 1522.0)
    ar_1600, _ = _band_prom(wn, bc, valid, scale, 1582.0, 1622.0)
    cn_2240, obs_cn = _band_prom(wn, bc, valid, scale, 2215.0, 2265.0)
    sich3, _ = _band_prom(wn, bc, valid, scale, 1248.0, 1274.0)
    co3_v3, _ = _band_max(wn, bc, valid, scale, 1380.0, 1515.0)
    co3_v2, _ = _band_prom(wn, bc, valid, scale, 850.0, 895.0)
    sio, obs_sio = _band_max(wn, bc, valid, scale, 935.0, 1165.0)
    sio_so4_co3, obs_mid = _band_max(wn, bc, valid, scale, 850.0, 1520.0)
    low_ox, obs_low = _band_max(wn, bc, valid, scale, 410.0, 605.0)
    b580_690, _ = _band_max(wn, bc, valid, scale, 580.0, 690.0)
    edge_spike, _ = _band_max(wn, bc, valid, scale, 640.0, 760.0)
    oh_broad, obs_oh = _band_max(wn, bc, valid, scale, 3150.0, 3550.0)
    min_oh, obs_moh = _band_prom(wn, bc, valid, scale, 3605.0, 3698.0)
    c1030, _ = _band_max(wn, bc, valid, scale, 1005.0, 1070.0)
    am1, _ = _band_max(wn, bc, valid, scale, 1615.0, 1685.0)
    am2, _ = _band_max(wn, bc, valid, scale, 1510.0, 1585.0)

    if _is_ptfe_on_silicate(q):
        return False, "mineral_veto_ptfe"
    cf1_m, _ = _band_max(wn, bc, valid, scale, 1138.0, 1170.0)
    cf2_m, _ = _band_max(wn, bc, valid, scale, 1192.0, 1235.0)
    pr2_m, _ = _band_prom(wn, bc, valid, scale, 1192.0, 1235.0)
    cf2_sub_m = valid & (wn >= 1192.0) & (wn <= 1235.0)
    cf2_pk_m = float(wn[cf2_sub_m][np.argmax(bc[cf2_sub_m])]) if np.any(cf2_sub_m) else 0.0
    if cf1_m >= 0.35 and cf2_m >= 0.42 and pr2_m >= 0.14 and cf2_pk_m >= 1198.0:
        return False, "mineral_veto_ptfe_doublet"

    # Veto polystyrene foam / monosubstituted benzene ring pair (696 + 756 cm^-1)
    ps696, obs_696 = _band_max(wn, bc, valid, scale, 688.0, 712.0)
    ps756, obs_756 = _band_max(wn, bc, valid, scale, 742.0, 770.0)
    if obs_696 and obs_756 and ps696 >= 0.65 and ps756 >= 0.25 and (not obs_ch or ch_str >= 0.05):
        return False, "mineral_veto_ps_ring"
    if sich3 > 0.20 and (not obs_ch2962 or ch_2962 >= 0.05):
        return False, "mineral_veto_sich3"
    if obs_cn and cn_2240 > 0.10:
        return False, "mineral_veto_nitrile"
    if obs_ch and ch_str > 0.11:
        return False, "mineral_veto_organic_ch"

    if pruned:
        # Universal organic amide veto (polyacrylamides, polyamides, proteins, chitin):
        # Inorganic hydrated gypsum lacks aliphatic C-H (ch_str ~ 0.00), whereas organic amides show C-H or broad N-H/O-H.
        if am1 >= 0.45 and am2 >= 0.30 and ((not obs_ch) or ch_str >= 0.03):
            return False, "mineral_veto_organic_amide"
        if am1 >= 0.25 and am2 >= 0.10 and obs_oh and oh_broad >= 0.10 and (not obs_moh or min_oh < 0.10):
            return False, "mineral_veto_organic_amide_oh"
        # ATR silicone (Si-O-Si 1030 + Si-C 790 + Si-CH3 1260 + CH3 2962)
        b780_s, _ = _band_max(wn, bc, valid, scale, 760.0, 825.0)
        _sich3_min = 0.04 if not is_feature_off("peak_constellation") else 0.05
        _ch2962_min = 0.022 if not is_feature_off("peak_constellation") else 0.025
        if sich3 >= _sich3_min and b780_s >= 0.35 and obs_ch2962 and ch_2962 >= _ch2962_min:
            return False, "mineral_veto_atr_silicone"

    # Veto cotton/cellulose ATR (1030-1060 C-O-C without silicate 765-820 ring band)
    b765_820, _ = _band_max(wn, bc, valid, scale, 765.0, 820.0)
    _ch_cell_min = (0.012 if pruned else 0.025)
    if not is_feature_off("peak_constellation"):
        _ch_cell_min = max(_ch_cell_min, 2.5 * float(q.get("sigma", 0.0)))
    if c1030 >= 0.70 and b765_820 < 0.30 and obs_oh and oh_broad >= 0.06 and obs_ch and ch_str >= _ch_cell_min and (not obs_moh or min_oh < oh_broad * 0.8):
        return False, "mineral_veto_cellulose"

    # Veto specular-reflectance PVOH (isolated sharp 1110 peak)
    b1110, _ = _band_max(wn, bc, valid, scale, 1095.0, 1135.0)
    b1135_1180, _ = _band_max(wn, bc, valid, scale, 1135.0, 1180.0)
    b950_1070, _ = _band_max(wn, bc, valid, scale, 950.0, 1070.0)
    b870_950, _ = _band_max(wn, bc, valid, scale, 870.0, 950.0)
    b445_485, obs_445 = _band_max(wn, bc, valid, scale, 445.0, 485.0)
    if (
        b1110 >= 0.80
        and b1135_1180 < 0.50
        and b950_1070 < 0.42
        and b870_950 < 0.15
        and b765_820 < 0.20
        and ((not obs_445) or b445_485 < 0.22)
    ):
        b605_685, obs_610 = _band_max(wn, bc, valid, scale, 605.0, 685.0)
        if (not obs_610) or b605_685 < 0.40 or q["q_wn_min"] <= 450.0:
            return False, "mineral_veto_pvoh_refl"

    # Organic C=O veto (>1702 cm^-1 preserves gypsum 1680 cm^-1 crystal water)
    co_org, obs_co_org = _band_max(wn, bc, valid, scale, 1702.0, 1785.0)
    co_limit = 0.28 if (obs_sio and sio >= 0.70 and (not obs_ch or ch_str <= 0.08)) else 0.20
    if obs_co_org and co_org > co_limit and co3_v3 < 0.35:
        return False, "mineral_veto_organic_co"
    has_strong_sio = obs_sio and sio >= 0.55 and (not obs_ch or ch_str <= 0.11)
    has_inorg_low_ch = obs_mid and sio_so4_co3 >= 0.50 and (not obs_ch or ch_str <= 0.08)
    if not has_strong_sio and ar_1500 > 0.20 and co3_v3 < 0.40:
        return False, "mineral_veto_aromatic_1500"
    ar1600_lim = 0.55 if has_inorg_low_ch else 0.28
    if not has_strong_sio and ar_1600 > ar1600_lim and co3_v3 < 0.40:
        return False, "mineral_veto_aromatic_1600"

    has_mid_min = obs_mid and sio_so4_co3 >= 0.42
    hi_fp, _ = _band_max(wn, bc, valid, scale, 1200.0, 1850.0)
    has_clean_oxide = obs_low and low_ox >= 0.65 and edge_spike <= 0.35 and hi_fp <= 0.15
    if not (has_mid_min or has_clean_oxide):
        return False, "mineral_no_inorganic_stretch"

    if not is_feature_off("ric_emsc"):
        # PTFE CF2 triad (1146/1200 stretch + 640 wag + 505 rock): 0/572 DEV mineral false positives
        cf_hi_p, obs_cfh = _band_prom(wn, bc, valid, scale, 1130.0, 1230.0)
        cf_hi_m, _ = _band_max(wn, bc, valid, scale, 1130.0, 1230.0)
        cf_640_p, obs_cf6 = _band_prom(wn, bc, valid, scale, 615.0, 665.0)
        cf_505_m, obs_cf5 = _band_max(wn, bc, valid, scale, 480.0, 540.0)
        cf_hi_ok = (cf_hi_p >= 0.50) or ((not is_feature_off("vim_residual_ood")) and cf_hi_m >= 0.70 and cf_640_p >= 0.50 and cf_505_m >= 0.60)
        if obs_cfh and obs_cf6 and obs_cf5 and cf_hi_ok and cf_640_p >= 0.35 and cf_505_m >= 0.45:
            return False, "mineral_veto_ptfe_cf2"

    if pruned:
        # When <=775 cm^-1 is measured, a lone broad 1000-1070 cm^-1 peak with zero
        # secondary mineral bands (465, 620, 780, 875, 1420, 3620-3695) is physically
        # indistinguishable between ATR polysaccharide C-O-C and amorphous silica.
        if not is_feature_off("ric_emsc"):
            b_lo_p, _ = _band_prom(wn, bc, valid, scale, 600.0, 740.0)
            b_780_p, _ = _band_prom(wn, bc, valid, scale, 740.0, 825.0)
            b_oh_p, _ = _band_prom(wn, bc, valid, scale, 3580.0, 3720.0)
            has_secondary_mineral = (
                (obs_low and low_ox >= 0.25)
                or b_lo_p >= 0.14
                or b_780_p >= 0.14
                or co3_v2 >= 0.08
                or co3_v3 >= 0.20
                or b_oh_p >= 0.10
            )
        else:
            has_secondary_mineral = (
                (obs_low and low_ox >= 0.25)
                or b580_690 >= 0.22
                or b765_820 >= 0.18
                or co3_v2 >= 0.08
                or co3_v3 >= 0.20
                or (obs_moh and min_oh >= 0.10)
            )
        if q["q_wn_min"] <= 775.0 and c1030 >= 0.75 and not has_secondary_mineral:
            return False, "mineral_lone_1030_ambiguous"

    if not is_feature_off("r3_required_band_veto"):
        # Veto organic polyacetal (POM) C-O-C doublet (894 + 1092) + 1235 + sharp C-H stretch (~2916 cm^-1)
        pom_894, _ = _band_prom(wn, bc, valid, scale, 875.0, 920.0)
        pom_1090, _ = _band_max(wn, bc, valid, scale, 1065.0, 1130.0)
        pom_1235, _ = _band_prom(wn, bc, valid, scale, 1210.0, 1260.0)
        ch_loc, obs_ch_loc = local_band_peak_prom(wn, bc, valid, scale, 2825.0, 2985.0, 2750.0, 3050.0)
        if pom_894 >= 0.40 and pom_1090 >= 0.40 and pom_1235 >= 0.08 and obs_ch_loc and ch_loc >= 0.035:
            return False, "mineral_veto_polyacetal_pom"

    if not is_feature_off("r5_weak_organic_mineral_pu_asnorm") and _is_aromatic_mdi_urethane(q):
        return False, "mineral_veto_aromatic_urethane"

    return True, "ok"

def _check_ir_activity(q: dict[str, Any]) -> tuple[bool, str]:
    """Physics Gate 0: Reject IR-transparent, blackout-saturated, or CO2/water-only spectra."""
    wn = q["wn"]
    bc_all = q["bc_all"]
    bc = q["bc_clean"]
    valid_good = q["valid_good"]
    sigma = q["sigma"]

    if not np.any(valid_good):
        return False, "no_valid_points"

    scale_all = float(np.max(bc_all[q["valid_raw"]]))
    scale_good = float(np.max(bc[valid_good]))
    if scale_good <= 1e-6 or scale_all <= 1e-6:
        return False, "flat_spectrum"

    # Saturated transmission blackout check
    hi_m = q["valid_raw"] & (wn >= 3550.0)
    mid_m = valid_good & (wn >= 580.0) & (wn <= 3380.0)
    if np.any(hi_m) and np.any(mid_m):
        hi_max = float(np.max(bc_all[hi_m]))
        mid_max = float(np.max(bc[mid_m]))
        if hi_max >= 0.80 * scale_all and mid_max < 0.12 * hi_max:
            return False, "saturated_blackout"

    # Atmospheric CO2 dominance check: empty/IR-inactive spots show only atmospheric CO2 (2292-2408) + weak drift (<24%)
    co2_mask = q["valid_raw"] & (wn >= _CO2_LO) & (wn <= _CO2_HI)
    if np.any(co2_mask):
        co2_max = float(np.max(bc_all[co2_mask]))
        if co2_max >= 0.85 * scale_all and scale_good < 0.24 * co2_max:
            return False, "co2_dominated"

    snr_good = scale_good / max(sigma, 1e-7)
    if snr_good < 8.5:
        return False, f"low_snr({snr_good:.1f})"

    fp_mask = valid_good & (wn >= 420.0) & (wn <= 1850.0)
    if np.any(fp_mask):
        fp_max = float(np.max(bc[fp_mask]))
        fp_snr = fp_max / max(sigma, 1e-7)
        if fp_max < 0.08 * scale_good or fp_snr < 5.0:
            return False, f"no_fingerprint_band(fp_rel={fp_max/scale_good:.2f})"

    # Reject pure adsorbed-water-only spectra (e.g., hygroscopic halite: 1638 peak, nothing in 500-1520)
    non_h2o_fp = valid_good & (wn >= 500.0) & (wn <= 1520.0)
    h2o_bend = valid_good & (wn >= 1610.0) & (wn <= 1665.0)
    if np.any(non_h2o_fp) and np.any(h2o_bend):
        hb_max = float(np.max(bc[h2o_bend]))
        other_fp = float(np.max(bc[non_h2o_fp]))
        ch_m = valid_good & (wn >= 2830.0) & (wn <= 2980.0)
        ch_max = float(np.max(bc[ch_m])) if np.any(ch_m) else 0.0
        # Preserve hydrated sulfate (gypsum) which has 1620 + 1680 doublet and 2226 overtone
        gyp_1680 = valid_good & (wn >= 1670.0) & (wn <= 1692.0)
        gyp_2226 = valid_good & (wn >= 2210.0) & (wn <= 2245.0)
        is_gypsum_h2o = (
            np.any(gyp_1680) and float(np.max(bc[gyp_1680])) >= 0.25 * scale_good
            and np.any(gyp_2226) and float(np.max(bc[gyp_2226])) >= 0.18 * scale_good
        )
        am2_m = valid_good & (wn >= 1515.0) & (wn <= 1580.0)
        am2_max = float(np.max(bc[am2_m])) if np.any(am2_m) else 0.0
        if not is_gypsum_h2o and am2_max < 0.15 * scale_good and hb_max >= 0.80 * scale_good and other_fp < 0.18 * scale_good and ch_max < 0.12 * scale_good:
            return False, "adsorbed_water_only"

    return True, "ok"


def _check_group_physics(group: str, q: dict[str, Any], is_kk: bool = False) -> tuple[bool, str]:
    """Axiom vibrational functional-group mandatory presence & veto rules."""
    wn = q["wn"]
    bc = q["bc_clean"]
    valid = q["valid_good"]
    scale = float(np.max(bc[valid]))
    if scale <= 1e-8:
        return False, "zero_scale"

    pruned = not is_feature_off("prune_single_lab_rules")
    use_r3_req = not is_feature_off("r3_required_band_veto")
    use_r3_unexp = not is_feature_off("r3_unexplained_peak_veto")
    use_r4_unk = not is_feature_off("r4_unknown_margin")
    use_r5_sil = not is_feature_off("r5_weak_silicate_physics_fusion")
    use_r5_org_pu = not is_feature_off("r5_weak_organic_mineral_pu_asnorm")
    use_r5_wv = not is_feature_off("r5_weak_weathered_vim_and_silicate_clay")

    def bmax(lo: float, hi: float) -> tuple[float, bool]:
        return _band_max(wn, bc, valid, scale, lo, hi)

    def bprom(lo: float, hi: float) -> tuple[float, bool]:
        return _band_prom(wn, bc, valid, scale, lo, hi)

    ch_str, obs_ch = bmax(2825.0, 2985.0)
    ch_2962, obs_ch2962 = bmax(2948.0, 2980.0)
    ch_bend, obs_chb = bmax(1425.0, 1485.0)
    co_all, obs_co = bmax(1690.0, 1805.0)
    co_est, _ = bmax(1708.0, 1770.0)
    co_est_p, _ = bprom(1708.0, 1770.0)
    co_carb, _ = bmax(1752.0, 1805.0)
    amide1, _ = bmax(1615.0, 1682.0)
    amide2, _ = bmax(1510.0, 1580.0)
    nh_oh, obs_oh = bmax(3150.0, 3580.0)
    min_oh, obs_moh = bprom(3605.0, 3698.0)
    cn_2240, obs_cn = bprom(2215.0, 2265.0)
    ar_1500, _ = bprom(1482.0, 1525.0)
    ar_1600, _ = bprom(1580.0, 1625.0)
    sich3, _ = bprom(1245.0, 1282.0)
    sio, obs_sio = bmax(935.0, 1165.0)
    trans_966, obs_966 = bprom(955.0, 976.0)

    if group == "mineral":
        return _is_strict_inorganic_mineral(q)

    if group == "olefin":
        use_pc_phys = not is_feature_off("peak_constellation")
        rock_720, obs_720 = bmax(708.0, 742.0)
        ch3_1377, _ = bprom(1365.0, 1388.0)
        if obs_ch and ch_str < 0.22:
            b1368_pe, o1368_pe = bmax(1345.0, 1385.0)
            b2022_pe, o2022_pe = bmax(2005.0, 2040.0)
            b1465_pe, o1465_pe = bmax(1430.0, 1495.0)
            thick_pe_ok = (
                use_pc_phys and q["q_wn_min"] <= 700.0
                and obs_720 and o1465_pe and o1368_pe and o2022_pe
                and rock_720 >= 0.65 and b1465_pe >= 0.35 and b1368_pe >= 0.25 and b2022_pe >= 0.20
                and sio < 0.22 and co_all < 0.15
            )
            if not thick_pe_ok:
                return False, "olefin_no_ch_stretch"
        if obs_chb and ch_bend < 0.10:
            return False, "olefin_no_ch_bend"
        if pruned and amide1 >= 0.35 and amide2 >= 0.20:
            return False, "olefin_veto_amide"
        ester_co_rng, _ = bmax(1050.0, 1275.0)
        has_quartet = (
            obs_ch and ch_str >= 0.65 and obs_chb and ch_bend >= 0.18
            and ((obs_720 and rock_720 >= 0.18) or ch3_1377 >= 0.15)
        )
        # Oxidized isotactic polypropylene: unmistakable CH3 quartet (2952 + 1374 > 1455) with weak acetate 1240
        is_oxidized_pp = False
        if use_pc_phys and obs_ch and obs_chb and obs_co and co_est >= 0.20:
            c2952, _ = bmax(2944.0, 2966.0)
            c2916, _ = bmax(2906.0, 2932.0)
            c1374, _ = bmax(1364.0, 1386.0)
            c1455, _ = bmax(1442.0, 1474.0)
            c1240, _ = bmax(1228.0, 1256.0)
            is_oxidized_pp = (
                c2916 >= 0.30 and (c2952 / max(c2916, 1e-4)) >= 0.65
                and (c1374 / max(c1455, 1e-4)) >= 1.15
                and (c1240 / max(co_est, 1e-4)) < 0.55
                and amide2 < 0.15
            )
        if pruned and obs_co and co_est >= 0.20 and ester_co_rng >= 0.18 and not is_oxidized_pp:
            return False, "olefin_veto_ester"
        is_weathered = (has_quartet and ester_co_rng < 0.14 and amide2 < 0.15 and co_all <= 0.75) or is_oxidized_pp
        if obs_co and co_all > 0.30 and not is_weathered:
            return False, "olefin_veto_carbonyl"
        if use_r3_req and obs_co and not has_quartet:
            co_acid_p, _ = bprom(1685.0, 1715.0)
            if co_acid_p >= 0.16:
                return False, "olefin_veto_carboxylic_acid"
        if obs_cn and cn_2240 > 0.10:
            return False, "olefin_veto_nitrile"
        ar700, obs700 = bprom(686.0, 708.0)
        if obs700 and ar700 > 0.30:
            if use_pc_phys and obs_720 and rock_720 >= 0.65 and q["q_wn_min"] <= 670.0:
                loc696, _ = local_band_peak_prom(wn, bc, valid, scale, 684.0, 708.0, 660.0, 728.0)
                if loc696 >= 0.15:
                    return False, "olefin_veto_696_band"
            else:
                return False, "olefin_veto_696_band"
        if obs_moh and min_oh > 0.25:
            return False, "olefin_veto_mineral_oh"
        b840, obs840 = bprom(825.0, 855.0)
        if obs840 and b840 > 0.45 and ch3_1377 < 0.25:
            return False, "olefin_veto_840"
        if obs_sio and not has_quartet and (sio > 0.65 or (sio > 0.50 and ch_str < 0.70)):
            return False, "olefin_veto_sio"

    elif group == "polyester":
        if obs_co and (co_est < 0.16 or co_est_p < 0.10):
            return False, "polyester_no_ester_co"
        h2o_am, _ = bmax(1605.0, 1685.0)
        if h2o_am >= 0.50 and co_est < 0.70 * h2o_am:
            return False, "polyester_veto_water_amide"
        coc, obs_coc = bmax(1050.0, 1320.0)
        if obs_coc and coc < 0.14:
            return False, "polyester_no_coc"
        c1030, obs1030 = bmax(1010.0, 1065.0)
        if obs1030 and c1030 > 0.85 and obs_oh and nh_oh > 0.10 and co_est < 0.30:
            return False, "polyester_veto_cellulose"
        if obs_moh and min_oh >= 0.30 and obs_sio and sio >= 0.75 and (not obs_ch or ch_str < 0.12):
            return False, "polyester_veto_clay_mineral"
        if use_r4_unk and obs_ch and obs_chb:
            ch2855_pet, _ = bprom(2840.0, 2875.0)
            ch2920_pet, _ = bprom(2900.0, 2945.0)
            if ch2855_pet >= 0.38 and ch2920_pet >= 0.48 and ch_bend < 0.10:
                return False, "polyester_veto_polymethylene_no_chb"

    elif group == "polyamide":
        if amide1 < 0.18:
            return False, "polyamide_no_amide1"
        if amide2 < 0.07:
            return False, "polyamide_no_amide2"
        if obs_oh and nh_oh < 0.06 and (amide1 < 0.75 or amide2 < 0.08):
            return False, "polyamide_no_nh"
        if obs_oh and obs_ch and ch_str >= 0.35 and nh_oh < 0.12:
            return False, "polyamide_no_nh_with_strong_ch"
        p1602, _ = bprom(1592.0, 1618.0)
        if p1602 > 0.55 and amide2 < 0.20:
            return False, "polyamide_veto_primary_amide"
        g1680_p, _ = bmax(1670.0, 1692.0)
        g2226_p, _ = bmax(2210.0, 2245.0)
        if g1680_p >= 0.40 and g2226_p >= 0.15 and (not obs_ch or ch_str < 0.10):
            return False, "polyamide_veto_gypsum"
        if use_r3_req and obs_ch:
            ch2855_pa, _ = bprom(2840.0, 2875.0)
            ch2920_pa, _ = bprom(2900.0, 2945.0)
            b1315_pa, _ = bprom(1295.0, 1335.0)
            has_aliph_pa = (ch2855_pa >= 0.035) or (ch2920_pa >= 0.16 and (ch_str / max(amide1, 0.05)) >= 0.22)
            has_aramid_pa = (b1315_pa >= 0.15 and ar_1600 >= 0.12)
            if not (has_aliph_pa or has_aramid_pa):
                return False, "polyamide_no_polymethylene_or_aramid"
        other_fp_pa, obs_ofp_pa = bmax(500.0, 1500.0)
        if (not obs_ch or ch_str < 0.05) and obs_ofp_pa and other_fp_pa < 0.25:
            a2_core, obs_a2c = bmax(1510.0, 1562.0)
            a_trough, obs_tr = _band_min(wn, bc, valid, scale, 1562.0, 1602.0)
            if obs_a2c and obs_tr and a2_core <= a_trough + 0.015:
                return False, "polyamide_veto_monotonic_water"

    elif group == "pc":
        coc, obs_coc = bmax(1140.0, 1305.0 if is_kk else 1295.0)
        if obs_coc and coc < 0.22:
            return False, "pc_no_coc"
        co_pc_kk = bmax(1755.0, 1815.0)[0] if is_kk else co_carb
        if obs_co and co_pc_kk < (0.10 if is_kk else 0.16):
            return False, "pc_no_carbonate_co"
        ar_pc = bmax(1485.0, 1530.0)[0] if is_kk else ar_1500
        if ar_pc < 0.08:
            return False, "pc_no_aromatic_1505"

    elif group == "pan":
        if obs_cn and cn_2240 < 0.08:
            return False, "pan_no_nitrile"
        if obs_co and co_est > 0.50 and co_est > 1.6 * max(cn_2240, 0.01):
            return False, "pan_veto_dominant_ester"

    elif group == "silicone":
        b780_si, _ = bmax(760.0, 825.0)
        _sil_sich3 = 0.04 if not is_feature_off("peak_constellation") else 0.05
        atr_sil_ok = pruned and (sich3 >= _sil_sich3 and b780_si >= 0.35 and sio >= 0.70)
        if sich3 < 0.12 and not atr_sil_ok:
            return False, "silicone_no_sich3"
        if obs_ch2962 and ch_2962 < (0.022 if pruned else 0.03):
            return False, "silicone_no_ch2962"
        if obs_sio and sio < 0.20:
            return False, "silicone_no_siosi"

    elif group == "fluoro":
        if obs_co and co_all > 0.25:
            return False, "fluoro_veto_carbonyl"
        if _is_ptfe_on_silicate(q):
            return True, "ok"
        cf1, _ = bmax(1138.0, 1170.0)
        cf2, _ = bmax(1192.0, 1235.0)
        pr2, _ = bprom(1192.0, 1235.0)
        cf2_sub = valid & (wn >= 1192.0) & (wn <= 1235.0)
        cf2_pk_wn = float(wn[cf2_sub][np.argmax(bc[cf2_sub])]) if np.any(cf2_sub) else 0.0
        pvdf_878, _ = bprom(865.0, 892.0)
        pvdf_1402, _ = bprom(1390.0, 1418.0)
        has_ptfe = (cf1 >= 0.35 and cf2 >= 0.42 and pr2 >= 0.14 and cf2_pk_wn >= 1198.0)
        has_pvdf = (cf1 >= 0.35 and pvdf_878 >= 0.15 and pvdf_1402 >= 0.15)
        has_ptfe_triad = False
        if not is_feature_off("vim_residual_ood"):
            cf_640, o640 = bprom(615.0, 665.0)
            cf_505, o505 = bmax(480.0, 540.0)
            has_ptfe_triad = (cf1 >= 0.70 and o640 and cf_640 >= 0.50 and o505 and cf_505 >= 0.60)
        if not (has_ptfe or has_pvdf or has_ptfe_triad):
            return False, "fluoro_no_cf_doublet"

    elif group == "acrylic":
        if obs_co and co_est < 0.18:
            return False, "acrylic_no_ester_co"
        co_ac, obs_coac = bmax(1120.0, 1230.0)
        if obs_coac and co_ac < 0.18:
            return False, "acrylic_no_co"
        if use_r3_req:
            am2_ac, _ = bprom(1510.0, 1575.0)
            if am2_ac >= 0.08:
                return False, "acrylic_veto_urethane_amide2"
            c1150_p, obs_1150 = bprom(1120.0, 1205.0)
            c1235_p, _ = bprom(1210.0, 1265.0)
            if obs_1150 and q["q_wn_min"] <= 1100.0 and c1150_p < 0.15:
                return False, "acrylic_no_acrylate_co_peak"
            if obs_1150 and c1235_p >= 0.35 and c1235_p > 1.3 * max(c1150_p, 0.05):
                return False, "acrylic_veto_vinyl_acetate_1235"
        co_sub_m = valid & (wn >= 1690.0) & (wn <= 1765.0)
        if np.any(co_sub_m):
            co_peak_wn = float(wn[co_sub_m][np.argmax(bc[co_sub_m])])
            if co_peak_wn <= 1708.0 and ((obs_ch and ch_str < 0.12) or (use_r3_req and bprom(1120.0, 1205.0)[0] < 0.35)):
                return False, "acrylic_veto_acid_no_ch"
        if use_r4_unk and obs_chb and obs_co:
            c1235_ac_p, _ = bprom(1212.0, 1260.0)
            if ch_bend < 0.12 and co_est >= 0.70 and c1235_ac_p >= 0.25:
                return False, "acrylic_veto_no_ch_bend_ester"

    elif group == "vinylester":
        if obs_co and co_est < 0.18:
            return False, "vinylester_no_ester_co"
        co_va, obs_cova = bmax(1185.0, 1275.0)
        if obs_cova and co_va < 0.12:
            return False, "vinylester_no_acetate_co"
        if use_r3_req and q["q_wn_min"] <= 1190.0:
            co_va_p, obs_covap = bprom(1210.0, 1265.0)
            if obs_covap and co_va_p < 0.09:
                return False, "vinylester_no_acetate_1235_peak"
        if use_r3_unexp and q["q_wn_min"] <= 1120.0:
            es_1170, obs_es1170 = bmax(1140.0, 1200.0)
            ac_1235, obs_ac1235 = bmax(1210.0, 1270.0)
            ac_1235_p, _ = bprom(1210.0, 1270.0)
            if obs_es1170 and obs_ac1235 and es_1170 >= 0.40 and ac_1235 < 0.30 * es_1170 and ac_1235_p < 0.12:
                return False, "vinylester_veto_nonacetate_ester"
        if not is_feature_off("peak_constellation") and obs_ch and obs_chb and obs_co and co_est >= 0.20:
            c2952_v, _ = bmax(2944.0, 2966.0)
            c2916_v, _ = bmax(2906.0, 2932.0)
            c1374_v, _ = bmax(1364.0, 1386.0)
            c1455_v, _ = bmax(1442.0, 1474.0)
            c1240_v, _ = bmax(1228.0, 1256.0)
            if (
                c2916_v >= 0.30 and (c2952_v / max(c2916_v, 1e-4)) >= 0.65
                and (c1374_v / max(c1455_v, 1e-4)) >= 1.15
                and (c1240_v / max(co_est, 1e-4)) < 0.55
                and amide2 < 0.15
            ):
                return False, "vinylester_veto_oxidized_pp"
        if use_r4_unk and q["q_wn_min"] <= 1120.0:
            c1290_ve, obs_1290_ve = bmax(1272.0, 1315.0)
            c1235_ve_p, obs_1235_ve = bprom(1212.0, 1260.0)
            if obs_1290_ve and obs_1235_ve and c1290_ve >= 0.55 and c1290_ve > 1.15 * max(c1235_ve_p, 0.05):
                return False, "vinylester_veto_terephthalate_1290"

    elif group == "styrenic":
        ar700, obs700 = bmax(688.0, 712.0)
        ar756, obs756 = bmax(742.0, 770.0)
        has_ar = (ar_1500 >= 0.08) or (obs700 and ar700 >= 0.20 and ((not obs756) or ar756 >= 0.12 or ar_1600 >= 0.06))
        if not has_ar:
            return False, "styrenic_no_aromatic"
        am1_s, obs_am1s = _band_prom(wn, bc, valid, scale, 1620.0, 1685.0)
        am2_s, obs_am2s = _band_prom(wn, bc, valid, scale, 1510.0, 1575.0)
        if obs_am1s and obs_am2s and (
            (am1_s >= 0.55 and am2_s >= 0.50)
            or (use_r3_req and am1_s >= 0.50 and am2_s >= 0.28 and (not obs_oh or nh_oh >= 0.15))
        ):
            return False, "styrenic_veto_amide"
        if not is_feature_off("peak_constellation"):
            loc966, obs_loc966 = local_band_peak_prom(wn, bc, valid, scale, 952.0, 980.0, 915.0, 1005.0)
            if obs_loc966 and loc966 >= 0.08 and (not obs_cn or cn_2240 < 0.03):
                return False, "styrenic_veto_butadiene_966"
        else:
            if obs_966 and trans_966 >= 0.11 and (not obs_cn or cn_2240 < 0.03):
                return False, "styrenic_veto_butadiene_966"
        if use_r4_unk and obs_co and obs_ch and co_est >= 0.55 and ch_str < 0.05:
            return False, "styrenic_veto_ester_no_ch"

    elif group == "cellulose":
        if use_r5_org_pu and _is_aromatic_mdi_urethane(q):
            return False, "cellulose_veto_aromatic_urethane"
        coc_cel, obs_cel = bmax(985.0, 1175.0)
        no2_1275, _ = bmax(1255.0, 1295.0)
        ch3_ac, _ = bmax(1355.0, 1392.0)
        co_ac_1225, _ = bmax(1205.0, 1255.0)
        if use_r3_unexp:
            co_c_p, _ = local_band_peak_prom(wn, bc, valid, scale, 1685.0, 1775.0, 1640.0, 1820.0)
            ar16_c_p, _ = local_band_peak_prom(wn, bc, valid, scale, 1590.0, 1622.0, 1550.0, 1650.0)
            ar75_c_p, _ = local_band_peak_prom(wn, bc, valid, scale, 735.0, 775.0, 700.0, 810.0)
            if co_c_p >= 0.25 and (ar16_c_p >= 0.15 or ar75_c_p >= 0.10):
                return False, "cellulose_veto_aromatic_ester"
        is_ca = (co_est >= 0.25 and ch3_ac >= 0.15 and ((not obs_ch or ch_str >= 0.15) or (coc_cel >= 0.60 and co_ac_1225 >= 0.40)))
        is_cn = (amide1 >= 0.22 and no2_1275 >= 0.22)
        if not (is_ca or is_cn):
            if obs_cel and coc_cel < 0.25:
                return False, "cellulose_no_glycosidic_coc"
            if use_r3_req:
                ch_loc_c, obs_ch_loc_c = local_band_peak_prom(wn, bc, valid, scale, 2825.0, 2985.0, 2750.0, 3050.0)
                chb_c, obs_chb_c = bprom(1310.0, 1470.0)
                has_organic = (
                    (obs_ch_loc_c and ch_loc_c >= 0.045)
                    or (obs_ch_loc_c and ch_loc_c >= 0.012 and obs_chb_c and chb_c >= 0.045)
                    or ((not obs_ch) and obs_oh and nh_oh >= 0.08)
                )
                if (obs_ch or obs_oh) and not has_organic:
                    return False, "cellulose_no_organic_ch_peak"
                if q["q_wn_min"] <= 620.0 and obs_ch_loc_c and ch_loc_c < 0.08:
                    po_lo, _ = bprom(440.0, 650.0)
                    if po_lo >= 0.28:
                        return False, "cellulose_veto_inorganic_low_bend"
            else:
                has_organic = (obs_ch and ch_str >= 0.09) or (obs_oh and nh_oh >= 0.08 and ((not obs_ch) or ch_str >= (0.012 if pruned else 0.025)))
                if (obs_ch or obs_oh) and not has_organic:
                    return False, "cellulose_no_organic_ch_or_oh"
            if obs_moh and min_oh > nh_oh * 1.15 and ch_str < 0.10:
                return False, "cellulose_veto_mineral_oh"
        if use_r4_unk and obs_oh and nh_oh < 0.15 and obs_ch:
            ch2855_cel, _ = bprom(2840.0, 2875.0)
            ch2920_cel, _ = bprom(2900.0, 2945.0)
            if ch2855_cel >= 0.22 and ch2920_cel >= 0.35:
                return False, "cellulose_veto_oxidized_polymethylene"

    elif group == "pvc":
        ch2_1428, _ = bmax(1412.0, 1455.0)
        ccl_1255, _ = bmax(1235.0, 1275.0)
        ccl_low, obs_low = bmax(595.0, 715.0)
        if ch2_1428 < 0.10 and ccl_1255 < 0.10 and (not obs_low or ccl_low < 0.18):
            return False, "pvc_no_characteristic_bands"
        if use_r4_unk and obs_co and obs_ch and co_est >= 0.75 and ch_str < 0.18:
            return False, "pvc_veto_ester_no_ch"

    elif group == "pu":
        if amide1 < 0.10 and co_all < 0.15:
            return False, "pu_no_carbonyl"
        if use_r3_req:
            am2_pu, _ = bprom(1510.0, 1575.0)
            nh_pu, obs_nhpu = bprom(3220.0, 3460.0)
            c1065_pu, _ = bmax(1040.0, 1130.0)
            c1254_pu, _ = bprom(1230.0, 1280.0)
            pmma_984, _ = bprom(970.0, 1002.0)
            has_urethane = (
                (am2_pu >= 0.06)
                or (amide2 >= 0.10)
                or (obs_nhpu and nh_pu >= 0.05 and amide1 >= 0.15)
                or (co_all >= 0.25 and c1065_pu >= 0.22 and c1254_pu >= 0.25 and pmma_984 < 0.14)
            )
            if not has_urethane:
                return False, "pu_no_urethane_amide2_or_nh"
        if use_r4_unk and obs_ch and obs_oh and ((ch_str < 0.04 and nh_oh < 0.04 and amide2 < 0.08) or (ch_str < 0.01 and nh_oh < 0.01)):
            return False, "pu_no_ch_nh_or_amide2"

    elif group == "epoxy":
        if obs_ch and ch_str < 0.10:
            return False, "epoxy_no_ch"
        if ar_1500 < 0.12 or ar_1600 < 0.06:
            return False, "epoxy_no_aromatic_ring"
        ether, _ = bmax(1210.0, 1270.0)
        if ether < 0.15:
            return False, "epoxy_no_aryl_ether"

    elif group == "pom":
        if obs_ch and ch_str < 0.025 and (not obs_chb or ch_bend < 0.04):
            return False, "pom_no_ch"
        coc1, _ = bmax(875.0, 955.0)
        coc2, _ = bmax(1065.0, 1130.0)
        if coc1 < 0.22 or coc2 < 0.22:
            return False, "pom_no_coc_doublet"
        if obs_co and co_all > 0.25:
            return False, "pom_veto_carbonyl"

    elif group == "carbonate":
        co3_v3, _ = bmax(1375.0, 1525.0)
        co3_v2, obs_v2 = bprom(845.0, 895.0)
        if co3_v3 < 0.25:
            return False, "carbonate_no_v3"
        if obs_v2 and co3_v2 < 0.06:
            return False, "carbonate_no_v2_875"
        if obs_ch and ch_str > 0.30:
            return False, "carbonate_veto_organic_ch"

    elif group == "silicate":
        if _is_ptfe_on_silicate(q):
            return False, "silicate_veto_ptfe"
        if use_r5_org_pu and _is_aromatic_mdi_urethane(q):
            return False, "silicate_veto_aromatic_urethane"
        if obs_sio and sio < 0.35:
            return False, "silicate_no_sio"
        if sich3 > 0.20 and (not obs_ch2962 or ch_2962 >= 0.05):
            return False, "silicate_veto_silicone_sich3"
        if obs_co and co_all > 0.28:
            return False, "silicate_veto_carbonyl"
        if obs_ch and ch_str > 0.12 and (not obs_moh or min_oh < 0.20):
            return False, "silicate_veto_organic_ch"
        if not is_feature_off("ric_emsc") and q["q_wn_min"] <= 775.0 and sio >= 0.65:
            b_lo_p, _ = bprom(600.0, 740.0)
            b_780_p, _ = bprom(740.0, 825.0)
            b_oh_p, _ = bprom(3580.0, 3720.0)
            co3_v3_s, _ = bmax(1380.0, 1510.0)
            has_siosi_bend = False
            if use_r5_sil:
                b_415_p, _ = bprom(415.0, 525.0)
                b_545_lo = 595.0 if use_r5_wv else 545.0
                b_545_p, _ = bprom(b_545_lo, 675.0)
                has_siosi_bend = (b_415_p >= 0.25 and b_545_p < 0.14)
            if (not has_siosi_bend) and b_lo_p < 0.14 and b_780_p < 0.14 and b_oh_p < 0.10 and co3_v3_s < 0.30:
                return False, "silicate_lone_1030_ambiguous"

    elif group == "sulfate":
        so4, _ = bmax(1055.0, 1210.0)
        if so4 < 0.35:
            return False, "sulfate_no_so4"
        if obs_ch and ch_str > 0.20:
            return False, "sulfate_veto_ch"
        if obs_co and co_all > 0.22:
            return False, "sulfate_veto_carbonyl"

    elif group == "oxide":
        ok_min, why = _is_strict_inorganic_mineral(q)
        if not ok_min:
            return False, f"oxide_{why}"

    elif group == "protein":
        if amide1 < 0.25 or amide2 < 0.18:
            return False, "protein_no_amide_pair"
        if obs_oh and nh_oh < 0.10:
            return False, "protein_no_nh_oh"
        if use_r3_unexp:
            coc_pr, obs_cocpr = bmax(990.0, 1140.0)
            if obs_cocpr and coc_pr >= 0.45 and coc_pr > 1.25 * max(amide1, 0.05):
                return False, "protein_veto_polysaccharide_coc"
        if not is_feature_off("ric_emsc") and obs_ch:
            # Aliphatic polymethylene CH2 doublet (2855 sym + 2920 asym) separates
            # synthetic polyamides (nylon) from alpha-peptides/proteins (4 DEV protein labs max 2855=0.02)
            ch2855, _ = bprom(2840.0, 2875.0)
            ch2920, _ = bprom(2900.0, 2945.0)
            _c2855_thr = 0.055 if use_r3_req else 0.14
            _c2920_thr = 0.18 if use_r3_req else 0.28
            if ch2855 >= _c2855_thr and ch2920 >= _c2920_thr:
                return False, "protein_veto_aliphatic_ch2"

    elif group == "polyimide":
        if co_carb < 0.08 or co_est < 0.20:
            return False, "polyimide_no_imide_doublet"
        cn_im, _ = bmax(1350.0, 1398.0)
        if cn_im < 0.15:
            return False, "polyimide_no_cn"

    elif group == "pvoh":
        if obs_oh and nh_oh < 0.15:
            return False, "pvoh_no_oh"
        co_pv, _ = bmax(1060.0, 1160.0)
        if co_pv < 0.18:
            return False, "pvoh_no_co"
        if obs_ch and ch_str < 0.08:
            return False, "pvoh_no_ch"

    elif group == "diene":
        if obs_ch and ch_str < 0.12:
            return False, "diene_no_ch"
        if obs_co and co_all > 0.35:
            return False, "diene_veto_carbonyl"
        if use_r3_req and q["q_wn_min"] <= 950.0:
            t966_d, _ = local_band_peak_prom(wn, bc, valid, scale, 952.0, 980.0, 915.0, 1005.0)
            i835_d, _ = local_band_peak_prom(wn, bc, valid, scale, 820.0, 855.0, 790.0, 880.0)
            c730_d, _ = local_band_peak_prom(wn, bc, valid, scale, 720.0, 750.0, 695.0, 775.0)
            cc1650_d, _ = bprom(1625.0, 1680.0)
            ar696_d, _ = bmax(688.0, 712.0)
            ar756_d, _ = bmax(742.0, 770.0)
            c1020_d, _ = bprom(995.0, 1080.0)
            if c1020_d >= 0.50:
                return False, "diene_veto_polysaccharide_coc"
            # Veto isotactic PP quartet masquerading at 972 cm^-1
            pp_1374, _ = bprom(1364.0, 1388.0)
            pp_1164, _ = bprom(1150.0, 1180.0)
            pp_2955, _ = bmax(2945.0, 2972.0)
            if pp_1374 >= 0.25 and pp_1164 >= 0.08 and pp_2955 >= 0.50 and cc1650_d < 0.05 and cn_2240 < 0.05:
                return False, "diene_veto_isotactic_pp"
            has_diene_band = (
                (t966_d >= 0.05)
                or (i835_d >= 0.04)
                or (c730_d >= 0.12 and ar696_d < 0.50)
                or (cc1650_d >= 0.05)
                or (cn_2240 >= 0.06 and ar756_d < 0.50)
            )
            if not has_diene_band:
                return False, "diene_no_characteristic_band"

    elif group == "sulfone":
        if use_r3_req:
            so_asym, obs_soa = bprom(1275.0, 1340.0)
            so_sym, obs_sos = bprom(1130.0, 1175.0)
            c1240_s, obs_c1240 = bmax(1220.0, 1265.0)
            ar1485_s, _ = bprom(1475.0, 1510.0)
            ar1585_s, _ = bprom(1570.0, 1605.0)
            if (obs_soa and so_asym < 0.10) or (obs_sos and so_sym < 0.20) or (obs_c1240 and c1240_s < 0.25):
                return False, "sulfone_no_so2_or_ether"
            if ar1485_s < 0.12 and ar1585_s < 0.10:
                return False, "sulfone_no_aromatic"

    elif group == "chloroprene":
        ccl_ch, _ = bmax(1640.0, 1680.0)
        ch2_ch, _ = bmax(1415.0, 1460.0)
        if ccl_ch < 0.12 and ch2_ch < 0.15:
            return False, "chloroprene_no_bands"
        if obs_ch and ch_str < 0.06:
            return False, "chloroprene_no_ch"

    elif group == "peg":
        coc_peg, _ = bmax(1065.0, 1140.0)
        if coc_peg < 0.35 or (obs_ch and ch_str < 0.15):
            return False, "peg_no_ether_ch"
        if use_r3_unexp:
            ch_peg_p, obs_chpeg = local_band_peak_prom(wn, bc, valid, scale, 2825.0, 2985.0, 2750.0, 3050.0)
            co_peg_p, obs_copeg = bprom(1690.0, 1775.0)
            if coc_peg < 0.50 or (obs_chpeg and ch_peg_p < 0.06) or (obs_copeg and co_peg_p > 0.25):
                return False, "peg_no_aliphatic_ether_signature"

    return True, "ok"


# ---------------------------------------------------------------------------
# Main Engine Entry Point (Arena Engine Contract)
# ---------------------------------------------------------------------------


def _identify_from_query(
    q: dict[str, Any],
    cache: dict[str, Any],
) -> tuple[str | None, float]:
    """Run dual-view shift-tolerant retrieval + Axiom physics gates on a prepared query."""
    ir_ok, _ = _check_ir_activity(q)
    if not ir_ok:
        return None, 0.0

    pruned = not is_feature_off("prune_single_lab_rules")
    use_r5_org_pu = not is_feature_off("r5_weak_organic_mineral_pu_asnorm")
    use_r5_wv = not is_feature_off("r5_weak_weathered_vim_and_silicate_clay")

    D1, D1_sq, M1 = cache["D1"], cache["D1_sq"], cache["M1"]
    BC, BC_sq, MBC = cache["BC"], cache["BC_sq"], cache["MBC"]
    BC_tot_e = cache["BC_tot_e_700"] if (q["q_wn_min"] <= 850.0) else cache["BC_tot_e"]
    lib_wn_min = cache["wn_min"]
    Q_d1, Q_m1 = q["Q_d1"], q["Q_m1"]
    Q_bc, Q_mbc = q["Q_bc"], q["Q_mbc"]
    n_lib = D1.shape[1]
    if n_lib == 0:
        return None, 0.0

    ptfe_on_sil = _is_ptfe_on_silicate(q)

    # Stage 1a: Fast global screening across shifts {-3, 0, +3} cm^-1
    c0 = _FINE_SHIFTS.index(0.0)
    sh_idx = [_FINE_SHIFTS.index(s) for s in _SCREEN_SHIFTS]

    nov1 = Q_m1[c0] @ M1
    nq2_1 = (Q_d1[c0] * Q_d1[c0]) @ M1
    nl2_1 = Q_m1[c0] @ D1_sq
    den1 = np.sqrt(np.maximum(nq2_1 * nl2_1, 1e-12))

    novb = Q_mbc[c0] @ MBC
    q_ov_e = (Q_bc[c0] * Q_bc[c0]) @ MBC
    l_ov_e = Q_mbc[c0] @ BC_sq
    q_cov = q_ov_e / max(q["bc_tot_e"], 1e-12)
    l_cov = l_ov_e / np.maximum(BC_tot_e, 1e-12)

    is_fpa_mismatch = (q["q_wn_min"] <= 850.0) & (lib_wn_min >= 1100.0)
    _bc_fpa = q["bc_clean"]; _vg_fpa = q["valid_good"]
    _sc_fpa = float(np.max(_bc_fpa[_vg_fpa])) if np.any(_vg_fpa) else 0.0
    _ch_fpa, _obs_ch_fpa = _band_max(q["wn"], _bc_fpa, _vg_fpa, max(_sc_fpa, 1e-8), 2825.0, 2985.0)
    _e_fpa_hi = float(np.sum(_bc_fpa[_vg_fpa & (q["wn"] >= 1250.0) & (q["wn"] <= 1850.0)] ** 2))
    q_organic_fpa_ok = (_obs_ch_fpa and _ch_fpa >= 0.20 and (_e_fpa_hi / max(q["bc_tot_e"], 1e-12)) >= 0.25)

    l_cov_min = 0.44 if (q["q_wn_min"] <= 850.0) else 0.50
    valid_ov = (
        (nov1 >= _MIN_OVERLAP_PTS)
        & (novb >= _MIN_OVERLAP_PTS)
        & (q_cov >= np.where(is_fpa_mismatch, 0.62, 0.30))
        & (l_cov >= l_cov_min)
    )

    sim_d1_fast = np.where(valid_ov, np.max(Q_d1[sh_idx] @ D1, axis=0) / den1, -1.0)
    denb = np.sqrt(np.maximum(q_ov_e * l_ov_e, 1e-12))
    sim_bc_fast = np.where(valid_ov, (Q_bc[c0] @ BC) / denb, -1.0)
    fpa_pen_fast = np.where(is_fpa_mismatch, np.where(q_organic_fpa_ok & (q_cov >= 0.85), 0.03, 0.10), 0.0)
    cov_pen_fast = (
        0.07 * np.maximum(0.0, 0.68 - q_cov)
        + 0.05 * np.maximum(0.0, 0.68 - l_cov)
        + fpa_pen_fast
    )
    screen = np.where(valid_ov, 0.55 * sim_d1_fast + 0.45 * sim_bc_fast - cov_pen_fast, -1.0)

    # Per-group class-balanced shortlisting
    cand_parts: list[np.ndarray] = []
    for g_name, rows in cache["group_rows"].items():
        if rows.size == 0:
            continue
        k_s = min(8, rows.size)
        s_g = screen[rows]
        top_s = rows[np.argpartition(s_g, -k_s)[-k_s:]]
        k_b = min(4, rows.size)
        b_g = sim_bc_fast[rows]
        top_b = rows[np.argpartition(b_g, -k_b)[-k_b:]]
        cand_parts.append(top_s)
        cand_parts.append(top_b)

    use_clean_ood = not is_feature_off("r5_weak_ood_self_consistency")
    ood_rows = cache["ood_rows_clean"] if use_clean_ood else cache["ood_rows"]
    if ood_rows.size > 0:
        k_o = min(24, ood_rows.size)
        cand_parts.append(ood_rows[np.argpartition(screen[ood_rows], -k_o)[-k_o:]])

    cand_idx = np.unique(np.concatenate(cand_parts)) if cand_parts else np.array([], dtype=np.int64)
    if cand_idx.size == 0:
        return None, 0.0

    # Stage 1b: Exact 5-shift mutual-overlap dual-view reranking via BLAS matvec
    # All masked entries of Q_d1, c_d1, Q_bc, c_bc are strictly 0.0 and masks are binary {0.0, 1.0}.
    fp_wn = cache["fp_wn"]
    fp_idx = np.flatnonzero(fp_wn)
    c_d1 = D1[:, cand_idx]
    c_m1 = M1[:, cand_idx]
    c_bc = BC[:, cand_idx]
    c_mbc = MBC[:, cand_idx]
    c_d1_64 = c_d1.astype(np.float64)
    c_m1_64 = c_m1.astype(np.float64)
    c_d1_sq_64 = c_d1_64 * c_d1_64
    c_bc_64 = c_bc.astype(np.float64)
    c_mbc_64 = c_mbc.astype(np.float64)
    c_bc_sq_64 = c_bc_64 * c_bc_64

    c_d1_fp = c_d1_64[fp_idx]
    c_m1_fp = c_m1_64[fp_idx]
    c_d1_sq_fp = c_d1_sq_64[fp_idx]
    c_bc_fp = c_bc_64[fp_idx]
    c_mbc_fp = c_mbc_64[fp_idx]
    c_bc_sq_fp = c_bc_sq_64[fp_idx]

    c_l_tote = BC_tot_e[cand_idx]
    c_fpa_mis = is_fpa_mismatch[cand_idx]
    qc_min_thr = np.where(c_fpa_mis, 0.65, 0.30)
    lc_s_min = 0.45 if (q["q_wn_min"] <= 850.0) else 0.52

    use_ric_emsc = not is_feature_off("ric_emsc")
    w_atr_to_tr = cache["w_atr_to_tr"]
    w_tr_to_atr = cache["w_tr_to_atr"]
    w_atr_fp = w_atr_to_tr[fp_idx]
    w_tr_fp = w_tr_to_atr[fp_idx]
    n_sh = len(_FINE_SHIFTS)
    best_score = np.full(cand_idx.size, -1.0, dtype=np.float64)
    best_shift = np.zeros(cand_idx.size, dtype=np.int32)
    best_r1 = np.zeros(cand_idx.size, dtype=np.float64)
    best_rb = np.zeros(cand_idx.size, dtype=np.float64)
    best_rfp = np.zeros(cand_idx.size, dtype=np.float64)

    for si in range(n_sh):
        qd_s = Q_d1[si].astype(np.float64)
        qm1_s = Q_m1[si].astype(np.float64)
        qd_s2 = qd_s * qd_s
        n1 = qm1_s @ c_m1_64
        r1 = np.where(
            n1 >= (_MIN_OVERLAP_PTS - 0.5),
            (qd_s @ c_d1_64) / np.sqrt(np.maximum((qd_s2 @ c_m1_64) * (qm1_s @ c_d1_sq_64), 1e-12)),
            -1.0,
        )

        qb_s = Q_bc[si].astype(np.float64)
        qmb_s = Q_mbc[si].astype(np.float64)
        qb_s2 = qb_s * qb_s
        nb = qmb_s @ c_mbc_64
        qe = qb_s2 @ c_mbc_64
        le = qmb_s @ c_bc_sq_64
        q_tote_s = max(float(np.sum(Q_bc[si] * Q_bc[si])), 1e-12)
        qc_s = qe / q_tote_s
        lc_s = le / np.maximum(c_l_tote, 1e-12)
        cov_ok = (nb >= (_MIN_OVERLAP_PTS - 0.5)) & (qc_s >= qc_min_thr) & (lc_s >= lc_s_min)
        rb = np.where(cov_ok, (qb_s @ c_bc_64) / np.sqrt(np.maximum(qe * le, 1e-12)), -1.0)
        if use_ric_emsc:
            # Fixed-parameter Harrick ATR Reverse Intensity Correction (1/nu and nu scaling),
            # applied symmetrically to all candidates and OOD exemplars (zero per-candidate fitting).
            for w_ric in (w_atr_to_tr, w_tr_to_atr):
                qbr = qb_s * w_ric
                qe_r = (qbr * qbr) @ c_mbc_64
                rb_r = np.where(cov_ok, (qbr @ c_bc_64) / np.sqrt(np.maximum(qe_r * le, 1e-12)), -1.0)
                rb = np.maximum(rb, 0.985 * rb_r)

        qd_fp = qd_s[fp_idx]
        qm1_fp = qm1_s[fp_idx]
        nfp1 = qm1_fp @ c_m1_fp
        rf1 = np.where(
            nfp1 >= 59.5,
            (qd_fp @ c_d1_fp) / np.sqrt(np.maximum(((qd_fp * qd_fp) @ c_m1_fp) * (qm1_fp @ c_d1_sq_fp), 1e-12)),
            r1,
        )

        qb_fp = qb_s[fp_idx]
        qmb_fp = qmb_s[fp_idx]
        nfpb = qmb_fp @ c_mbc_fp
        rfb = np.where(
            nfpb >= 59.5,
            (qb_fp @ c_bc_fp) / np.sqrt(np.maximum(((qb_fp * qb_fp) @ c_mbc_fp) * (qmb_fp @ c_bc_sq_fp), 1e-12)),
            rb,
        )
        if use_ric_emsc:
            le_fp = qmb_fp @ c_bc_sq_fp
            for w_ric_fp in (w_atr_fp, w_tr_fp):
                qbr_fp = qb_fp * w_ric_fp
                rfb_r = np.where(
                    nfpb >= 59.5,
                    (qbr_fp @ c_bc_fp) / np.sqrt(np.maximum(((qbr_fp * qbr_fp) @ c_mbc_fp) * le_fp, 1e-12)),
                    rb,
                )
                rfb = np.maximum(rfb, 0.985 * rfb_r)

        fpa_pen = np.where(c_fpa_mis, np.where(q_organic_fpa_ok & (qc_s >= 0.85), 0.03, 0.12), 0.0)
        cov_pen = (
            0.07 * np.maximum(0.0, 0.68 - qc_s)
            + 0.05 * np.maximum(0.0, 0.68 - lc_s)
            + fpa_pen
        )
        comb = np.where(cov_ok, 0.35 * r1 + 0.25 * rb + 0.22 * rf1 + 0.18 * rfb - cov_pen, -1.0)
        better = comb > best_score
        best_score = np.where(better, comb, best_score)
        best_shift = np.where(better, si, best_shift)
        best_r1 = np.where(better, r1, best_r1)
        best_rb = np.where(better, rb, best_rb)
        best_rfp = np.where(better, 0.55 * rf1 + 0.45 * rfb, best_rfp)

    c_groups = cache["group"][cand_idx]
    c_mcls = cache["mcls"][cand_idx]
    c_is_ood = cache["is_ood"][cand_idx]
    c_is_ood_gate = cache["is_ood_clean"][cand_idx] if use_clean_ood else c_is_ood

    ood_scores = best_score[c_is_ood_gate]
    has_ood_lib = bool(ood_scores.size)
    best_ood = float(np.max(ood_scores)) if has_ood_lib else -1.0

    group_entries: dict[str, list[int]] = {}
    for pos in range(cand_idx.size):
        if c_is_ood[pos] or best_score[pos] < 0.38:
            continue
        g = str(c_groups[pos])
        group_entries.setdefault(g, []).append(pos)

    ranked_groups: list[tuple[float, float, str, list[int]]] = []
    for g, pos_list in group_entries.items():
        pos_list.sort(key=lambda p: best_score[p], reverse=True)
        top1 = float(best_score[pos_list[0]])
        top3 = float(np.mean([best_score[p] for p in pos_list[:3]]))
        g_score = 0.60 * top1 + 0.40 * top3
        ranked_groups.append((g_score, top1, g, pos_list))
    ranked_groups.sort(key=lambda t: t[0], reverse=True)

    # Multi-lab verified PTFE-on-silicate doublet physics (3 DEV labs: gicquel, primpke, kozloski)
    if ptfe_on_sil and "fluoro" in group_entries:
        f_pos = group_entries["fluoro"]
        f_p0 = f_pos[0]
        f_top1 = float(best_score[f_p0])
        if f_top1 >= 0.48 and best_ood < 0.72:
            si_f = int(best_shift[f_p0])
            if use_r5_org_pu:
                f_all = [pos for pos in range(cand_idx.size) if (not c_is_ood[pos]) and str(c_groups[pos]) == "fluoro" and best_score[pos] > 0.0]
                f_all.sort(key=lambda p: best_score[p], reverse=True)
                f_basis = f_all[:3] if f_all else f_pos[:3]
            else:
                f_basis = f_pos[:3]
            res_ok, max_res = _check_residual_veto(
                Q_bc[si_f], Q_mbc[si_f],
                c_bc[:, f_basis], c_mbc[:, f_basis],
                q["wn"], q["sigma"],
                mask_silicate_substrate=True,
            )
            if res_ok:
                return "fluoro", float(np.clip(0.75 + 0.20 * f_top1 - 0.10 * max_res, 0.60, 0.95))

    use_pc = not is_feature_off("peak_constellation")
    bc_q = q["bc_clean"]; val_q = q["valid_good"]; sc_q0 = float(np.max(bc_q[val_q]))
    opt_lbl, opt_conf = _check_optical_constellations(q, best_ood, use_pc)
    if opt_lbl is not None:
        return opt_lbl, opt_conf

    if not ranked_groups:
        return None, 0.0

    _, top1_overall, _, _ = ranked_groups[0]

    # Evaluate vibrational physics on top-6 candidate groups
    phys_status: dict[str, bool] = {}
    for _, _, g, _ in ranked_groups[:6]:
        phys_status[g] = _check_group_physics(g, q, is_kk=False)[0]

    valid_ranked = [entry for entry in ranked_groups[:6] if phys_status.get(entry[2], False)]
    if use_pc and valid_ranked and any(e[2] == "mineral" for e in valid_ranked):
        if not _is_strict_inorganic_mineral(q)[0]:
            valid_ranked = [e for e in valid_ranked if e[2] != "mineral"]
    if not valid_ranked:
        return None, 0.0

    # Legacy single-lab protein/polyamide swap (only active when prune_single_lab_rules is disabled)
    if not pruned:
        valid_names = [e[2] for e in valid_ranked[:3]]
        if "protein" in valid_names and "polyamide" in valid_names:
            i_prot = valid_names.index("protein")
            i_pa = valid_names.index("polyamide")
            if min(i_prot, i_pa) == 0 and abs(valid_ranked[i_prot][1] - valid_ranked[i_pa][1]) <= 0.08:
                am1_q, _ = _band_max(q["wn"], bc_q, val_q, sc_q0, 1615.0, 1682.0)
                ch_q, obs_ch_q = _band_max(q["wn"], bc_q, val_q, sc_q0, 2825.0, 2985.0)
                if obs_ch_q and am1_q / max(ch_q, 0.02) >= 4.8 and i_prot > 0:
                    valid_ranked[0], valid_ranked[i_prot] = valid_ranked[i_prot], valid_ranked[0]

    _pc_cache: dict[int, tuple[float, float, float, float, float]] = {}

    def _get_pc(col_pos: int) -> tuple[float, float, float, float, float]:
        if col_pos not in _pc_cache:
            si_c = int(best_shift[col_pos])
            _pc_cache[col_pos] = peak_constellation_sim(
                q["wn"], Q_bc[si_c], Q_mbc[si_c], c_bc[:, col_pos], c_mbc[:, col_pos]
            )
        return _pc_cache[col_pos]

    mineral_swapped_by_pc = False
    if use_pc and len(valid_ranked) >= 2 and valid_ranked[0][2] == "mineral":
        # Prefer a close physics-validated polymer over coarse "mineral" when 1D peak-pair constellation
        # or 1st-derivative matching decisively confirms structured polymer peaks.
        p0_m = valid_ranked[0][3][0]
        r1_0_m = float(best_r1[p0_m])
        cf1_0_m, _, _, _, _ = _get_pc(p0_m)
        best_poly_swap = 0
        best_poly_score = -1.0
        for k in range(1, min(4, len(valid_ranked))):
            if valid_ranked[k][2] in _MINERAL_ALL:
                continue
            if (valid_ranked[0][0] - valid_ranked[k][0]) <= 0.048 and valid_ranked[k][1] >= 0.72:
                if (valid_ranked[k][1] - best_ood) < 0.08:
                    continue
                pk = valid_ranked[k][3][0]
                r1_k = float(best_r1[pk])
                cf1_k, _, _, _, ufp_k = _get_pc(pk)
                if (
                    (cf1_k >= 0.55 and (cf1_k - cf1_0_m) >= 0.25 and ufp_k <= 0.08)
                    or ((r1_k - r1_0_m) >= 0.10 and cf1_k >= 0.55 and cf1_k > cf1_0_m and ufp_k <= 0.40)
                ):
                    if valid_ranked[k][0] > best_poly_score:
                        best_poly_score = valid_ranked[k][0]
                        best_poly_swap = k
        if best_poly_swap > 0:
            valid_ranked[0], valid_ranked[best_poly_swap] = valid_ranked[best_poly_swap], valid_ranked[0]
            mineral_swapped_by_pc = True

    g_score, top1, g, pos_list = valid_ranked[0]
    p0 = pos_list[0]
    r1_0, rb_0, rfp_0 = float(best_r1[p0]), float(best_rb[p0]), float(best_rfp[p0])

    # Gate 1: Library OOD competition veto
    if g in _MINERAL_ALL:
        if best_ood >= top1 + 0.04:
            return None, 0.0
    else:
        min_ood_gap = 0.08 if g == "protein" else 0.03
        if best_ood >= top1 - min_ood_gap:
            return None, 0.0

    top1_overall_vetoed = not phys_status.get(ranked_groups[0][2], False)
    max_gap_overall = 0.18 if top1_overall_vetoed else 0.12
    if (top1_overall - top1) > max_gap_overall:
        return None, 0.0

    non_min_rivals = [e for e in valid_ranked[1:] if e[2] not in _MINERAL_ALL]
    min_rivals = [e for e in valid_ranked[1:] if e[2] in _MINERAL_ALL]
    if mineral_swapped_by_pc:
        _eff_rivals = [e for e in valid_ranked[1:] if e[2] != "mineral"]
        rival_gscore = _eff_rivals[0][0] if _eff_rivals else 0.0
    else:
        rival_gscore = valid_ranked[1][0] if len(valid_ranked) > 1 else 0.0
    margin_g = g_score - rival_gscore
    ood_margin = top1 - best_ood

    pu_mdi_ok = False

    # Gate 2: Dual-view similarity floor
    is_min_group = g in _MINERAL_ALL
    if is_min_group:
        strict_inorg = _is_strict_inorganic_mineral(q)[0]
        if not strict_inorg and g == "mineral":
            return None, 0.0
        fp_min_ok = (strict_inorg and top1 >= 0.62 and rfp_0 >= 0.70 and r1_0 >= 0.50 and rb_0 >= 0.48 and ood_margin >= 0.10)
        hi_ood_min_ok = (strict_inorg and top1 >= 0.62 and rfp_0 >= 0.60 and r1_0 >= 0.58 and rb_0 >= 0.56 and ood_margin >= 0.18)
        broad_clay_ok = (
            use_pc and strict_inorg and g == "mineral"
            and top1 >= 0.62 and r1_0 >= 0.58 and rb_0 >= 0.80 and rfp_0 >= 0.45 and ood_margin >= 0.18
        )
        if not (fp_min_ok or hi_ood_min_ok or broad_clay_ok) and (top1 < 0.65 or rfp_0 < 0.55 or rb_0 < 0.56 or r1_0 < 0.46):
            return None, 0.0
    else:
        high_margin = (margin_g >= 0.08) and (ood_margin >= 0.12)
        if g == "protein":
            min_top1, min_rfp, min_rb, min_r1 = 0.78, 0.68, 0.68, 0.58
        elif high_margin:
            min_top1, min_rfp, min_rb, min_r1 = 0.68, 0.56, 0.60, 0.48
        else:
            min_top1, min_rfp, min_rb, min_r1 = 0.72, 0.64, 0.62, 0.54
        olefin_ch_ok = (
            g == "olefin"
            and top1 >= 0.72 and r1_0 >= 0.75 and rb_0 >= 0.80 and rfp_0 >= 0.42
            and margin_g >= 0.10 and ood_margin >= 0.25
        )
        pu_mdi_ok = (
            use_r5_org_pu
            and g == "pu"
            and _is_aromatic_mdi_urethane(q)
            and top1 >= 0.635 and r1_0 >= 0.52 and rb_0 >= 0.78 and rfp_0 >= 0.64
            and margin_g >= 0.05 and ood_margin >= 0.03
        )
        vetoed_rival_hi_margin = (
            use_r5_org_pu
            and top1_overall_vetoed
            and top1 >= 0.675 and r1_0 >= 0.54 and rb_0 >= 0.78 and rfp_0 >= 0.68
            and margin_g >= 0.20 and ood_margin >= 0.18
        )
        if (not (olefin_ch_ok or pu_mdi_ok or vetoed_rival_hi_margin)) and (top1 < min_top1 or rfp_0 < min_rfp or rb_0 < min_rb or r1_0 < min_r1):
            return None, 0.0

    use_r5_sil_g4 = not is_feature_off("r5_weak_silicate_physics_fusion")

    # Gate 4: Rival-group separation margin
    if is_min_group:
        rival_non_min = non_min_rivals[0][0] if non_min_rivals else 0.0
        if rival_non_min > 0.60 and (g_score - rival_non_min) < 0.045:
            return None, 0.0

        rival_min = min_rivals[0][0] if min_rivals else 0.0
        margin = g_score - max(rival_non_min, rival_min)
        strict_inorg = _is_strict_inorganic_mineral(q)[0]

        if g == "mineral":
            if not strict_inorg or top1 < 0.62 or r1_0 < 0.48:
                return None, 0.0
            out_g = "mineral"
        else:
            use_vim = not is_feature_off("vim_residual_ood")
            fine_ok = (
                (strict_inorg or (not use_vim))
                and top1 >= 0.80
                and rfp_0 >= 0.72
                and (g_score - rival_min >= 0.05 or rival_min < 0.68)
                and (best_ood < top1 - 0.06)
                and ((not use_r5_sil_g4) or g != "sulfate" or q["q_wn_min"] <= 700.0)
            )
            if fine_ok:
                out_g = g
            elif strict_inorg and top1 >= 0.62 and r1_0 >= 0.48:
                out_g = "mineral"
            else:
                return None, 0.0
    else:
        margin = margin_g
        is_prot_pa_pair = (not pruned) and (len(valid_ranked) > 1 and {g, valid_ranked[1][2]} == {"protein", "polyamide"} and g == "protein")
        if top1 >= 0.89 and ood_margin >= 0.25:
            min_margin = 0.008
        elif top1 >= 0.85:
            min_margin = 0.015
        elif top1 >= 0.80:
            min_margin = 0.030
        else:
            min_margin = 0.045
        pc_resolved = False
        if use_pc and (not is_prot_pa_pair) and rival_gscore > 0.62 and margin < min_margin:
            _riv_entry = (_eff_rivals[0] if (mineral_swapped_by_pc and _eff_rivals) else (valid_ranked[1] if len(valid_ranked) >= 2 else None))
            if top1 >= 0.74 and ood_margin >= 0.09 and _riv_entry is not None:
                cf1_w, _, _, _, ufp_w = _get_pc(p0)
                cf1_r, _, _, _, _ = _get_pc(_riv_entry[3][0])
                pc_resolved = (cf1_w >= 0.40 and (cf1_w - cf1_r) >= 0.20 and ufp_w <= 0.12)
        if not is_prot_pa_pair and not pc_resolved and rival_gscore > 0.62 and margin < min_margin:
            return None, 0.0
        out_g = g

    # Gate 3: ViM orthogonal subspace + D-KNN localized band + DD-SIMCA structured residual gate
    use_vim = not is_feature_off("vim_residual_ood")
    si0 = int(best_shift[p0])
    if use_vim:
        k_sub = 3 if (out_g in _MINERAL_ALL) else 6
        ex_pos = pos_list[:k_sub]
        res_ok, max_res, q_orth, d_loc, n_fg, n_fp = _vim_residual_check(
            Q_bc[si0], Q_mbc[si0],
            c_bc[:, ex_pos], c_mbc[:, ex_pos],
            q["wn"], q["sigma"],
            mask_silicate_substrate=(out_g == "fluoro" and ptfe_on_sil),
        )
        if not res_ok:
            if out_g not in _MINERAL_ALL:
                # High-confidence single-band fingerprint polymorph/copolymer relief (zero unexplained FG >=1500 cm^-1)
                poly_relief = (
                    n_fg == 0
                    and n_fp <= 1
                    and top1 >= 0.80
                    and rfp_0 >= 0.78
                    and margin >= 0.05
                    and ood_margin >= 0.14
                    and q_orth < 0.36
                    and d_loc < 0.46
                )
                minor_add_ok = (
                    n_fg == 0
                    and top1 >= 0.84 and rfp_0 >= 0.80 and margin >= 0.06 and ood_margin >= 0.14 and max_res < 0.50
                )
                pc_weather_ok = False
                if use_pc and (not (poly_relief or minor_add_ok)):
                    if (
                        n_fg == 1 and n_fp == 0
                        and top1 >= 0.78 and rfp_0 >= 0.78 and margin >= 0.04 and ood_margin >= 0.14
                        and q_orth < 0.32 and d_loc < 0.42
                    ):
                        cf1_v, _, _, _, ufp_v = _get_pc(p0)
                        pc_weather_ok = (cf1_v >= 0.28 and ufp_v <= 0.16)
                    elif (
                        n_fg == 1 and n_fp == 0
                        and top1 >= 0.85 and rfp_0 >= 0.80 and margin >= 0.06 and ood_margin >= 0.25
                        and q_orth < 0.40 and d_loc < 0.32
                    ):
                        cf1_v, _, _, _, ufp_v = _get_pc(p0)
                        pc_weather_ok = (cf1_v >= 0.18 and ufp_v <= 0.22)
                    elif (
                        n_fg == 0 and n_fp <= 1
                        and top1 >= 0.80 and rfp_0 >= 0.78 and margin >= 0.030 and ood_margin >= 0.16
                        and q_orth < 0.38 and d_loc < 0.52
                    ):
                        cf1_v, _, _, _, ufp_v = _get_pc(p0)
                        pc_weather_ok = (cf1_v >= 0.55 and ufp_v <= 0.05)
                    elif (
                        n_fg == 0 and n_fp <= 1
                        and top1 >= 0.78 and r1_0 >= 0.80 and rfp_0 >= 0.78 and margin >= 0.08 and ood_margin >= 0.12
                        and q_orth < 0.38 and d_loc < 0.52
                    ):
                        cf1_v, _, _, _, _ = _get_pc(p0)
                        pc_weather_ok = (cf1_v >= 0.60)
                pu_mdi_vim_ok = False
                if pu_mdi_ok and n_fg <= 1 and n_fp == 0 and q_orth < 0.25 and d_loc < 0.26:
                    _, _, f1_pu_v = bidir_peak_accountability(
                        Q_bc, Q_mbc, c_bc, c_mbc, best_shift, pos_list,
                        w_atr_to_tr, w_tr_to_atr, use_ric=use_ric_emsc, k_max=5,
                    )
                    pu_mdi_vim_ok = (f1_pu_v >= 0.96)
                r5_vim_ok = False
                if use_r5_wv and (not (poly_relief or minor_add_ok or pc_weather_ok or pu_mdi_vim_ok)):
                    # (a) Single weathered FG band (e.g., photo-oxidized C=O on polyolefin) with zero FP innovation
                    # and large rival + OOD margins; (b) tight local-manifold minor-additive hit.
                    r5_vim_ok = (
                        (
                            n_fg == 1 and n_fp == 0
                            and top1 >= 0.78 and rfp_0 >= 0.72 and rb_0 >= 0.85 and r1_0 >= 0.78
                            and margin >= 0.28 and ood_margin >= 0.16
                            and q_orth < 0.50 and d_loc < 0.42
                        )
                        or (
                            n_fg <= 1 and n_fp <= 1
                            and top1 >= 0.84 and rfp_0 >= 0.84 and margin >= 0.10 and ood_margin >= 0.30
                            and max_res < 0.46 and q_orth < 0.20 and d_loc < 0.25
                        )
                    )
                if not (poly_relief or minor_add_ok or pc_weather_ok or pu_mdi_vim_ok or r5_vim_ok):
                    return None, 0.0
            else:
                # Mineral polymorph relief: strict inorganic mineral with bounded ViM & D-KNN residual and zero FG band
                min_poly_ok = (
                    strict_inorg
                    and n_fg == 0
                    and n_fp <= 1
                    and top1 >= 0.66
                    and ood_margin >= 0.06
                    and q_orth < 0.22
                    and d_loc < 0.26
                )
                min_pc_ok = False
                if use_pc and (not min_poly_ok) and strict_inorg:
                    if n_fg == 1 and n_fp == 0 and top1 >= 0.65 and rb_0 >= 0.78 and ood_margin >= 0.01 and q_orth < 0.22 and d_loc < 0.26:
                        _, _, _, _, ufp_m = _get_pc(p0)
                        if ufp_m <= 0.22:
                            min_pc_ok = True
                            out_g = "mineral"
                    elif n_fg == 0 and n_fp <= 1 and top1 >= 0.65 and rfp_0 >= 0.65 and ood_margin >= 0.14 and q_orth < 0.56 and d_loc < 0.52:
                        min_pc_ok = True
                        out_g = "mineral"
                if not (min_poly_ok or min_pc_ok):
                    return None, 0.0
    else:
        ex_pos = pos_list[:3]
        res_ok, max_res = _check_residual_veto(
            Q_bc[si0], Q_mbc[si0],
            c_bc[:, ex_pos], c_mbc[:, ex_pos],
            q["wn"], q["sigma"],
            mask_silicate_substrate=(out_g == "fluoro" and ptfe_on_sil),
        )
        if not res_ok:
            if out_g not in _MINERAL_ALL:
                minor_add_ok = (
                    top1 >= 0.84 and rfp_0 >= 0.80 and margin >= 0.06 and ood_margin >= 0.14 and max_res < 0.50
                )
                if not minor_add_ok:
                    return None, 0.0
            else:
                if pruned:
                    return None, 0.0
            if not (_is_strict_inorganic_mineral(q)[0] and top1 >= 0.62 and r1_0 >= 0.50 and max_res < 0.68):
                return None, 0.0
            out_g = "mineral"

    pu_mdi_verified = False
    clean_vetoed_rival_ok = False
    z_q_valid_override: float | None = None
    if use_r5_org_pu and (out_g not in _MINERAL_ALL) and use_vim:
        if pu_mdi_ok and n_fg <= 1 and n_fp == 0 and q_orth < 0.25 and d_loc < 0.26:
            _riv_pu = [float(item[1]) for item in ranked_groups if item[2] != out_g and item[2] not in _MINERAL_ALL]
            _zq_pu = cohort_znorm_score(top1, _riv_pu, top_k=10, min_std=0.025)
            _, _, _f1_pu = bidir_peak_accountability(
                Q_bc, Q_mbc, c_bc, c_mbc, best_shift, pos_list,
                w_atr_to_tr, w_tr_to_atr, use_ric=use_ric_emsc, k_max=5,
            )
            pu_mdi_verified = (_zq_pu >= 2.5 and _f1_pu >= 0.96)
        if (
            top1_overall_vetoed
            and res_ok
            and max_res == 0.0
            and q_orth <= 0.22
            and d_loc <= 0.17
            and n_fg == 0
            and n_fp == 0
            and margin >= 0.18
            and ood_margin >= 0.17
        ):
            _valid_riv = [float(item[1]) for item in valid_ranked[1:] if item[2] not in _MINERAL_ALL]
            _zq_val = cohort_znorm_score(top1, _valid_riv, top_k=10, min_std=0.025) if _valid_riv else 9.9
            if _zq_val >= 2.2:
                _, _pfp_vr = shift_tolerant_pos_residual_fp(
                    cache["wn"], Q_bc, Q_mbc, c_bc, c_mbc, best_shift, pos_list,
                    w_atr_to_tr, w_tr_to_atr, use_ric=use_ric_emsc, k_max=5, dil_bins=3,
                )
                _, _, _f1_vr = bidir_peak_accountability(
                    Q_bc, Q_mbc, c_bc, c_mbc, best_shift, pos_list,
                    w_atr_to_tr, w_tr_to_atr, use_ric=use_ric_emsc, k_max=5,
                )
                if _pfp_vr <= 0.15 and _f1_vr >= 0.96:
                    clean_vetoed_rival_ok = True
                    z_q_valid_override = _zq_val

    if not is_feature_off("r3_asnorm_cohort") and (out_g not in _MINERAL_ALL):
        rival_scores = [
            float(item[1]) for item in ranked_groups
            if item[2] != out_g and item[2] not in _MINERAL_ALL
        ]
        z_q = cohort_znorm_score(top1, rival_scores, top_k=10, min_std=0.025)
        if clean_vetoed_rival_ok and z_q_valid_override is not None:
            z_q = max(z_q, z_q_valid_override)
        pos_fp_val: float | None = None

        if top1_overall_vetoed and (ranked_groups[0][2] not in _MINERAL_ALL) and top1 < 0.85:
            veto_gap_raw = top1_overall - top1
            if veto_gap_raw > 0.020:
                if veto_gap_raw > 0.12 and z_q < 1.0:
                    return None, 0.0
                if z_q < 1.68:
                    _, pos_fp_val = shift_tolerant_pos_residual_fp(
                        cache["wn"], Q_bc, Q_mbc, c_bc, c_mbc, best_shift, pos_list,
                        w_atr_to_tr, w_tr_to_atr, use_ric=use_ric_emsc, k_max=5, dil_bins=3,
                    )
                    if pos_fp_val > 0.15:
                        return None, 0.0

        # Symmetric Adaptive S-Norm (query-side Z-norm + class-side impostor T-norm)
        if top1 < 0.88:
            if z_q < 0.85:
                return None, 0.0
            tnorm = compute_class_tnorm_stats(cache)
            if out_g in tnorm:
                mu_t, sd_t = tnorm[out_g]
                z_t = (top1 - mu_t) / sd_t
                s_as = 0.5 * (z_q + z_t)
                if s_as < 1.30 and (z_t < 1.35 or z_q < 1.10):
                    if pos_fp_val is None:
                        _, pos_fp_val = shift_tolerant_pos_residual_fp(
                            cache["wn"], Q_bc, Q_mbc, c_bc, c_mbc, best_shift, pos_list,
                            w_atr_to_tr, w_tr_to_atr, use_ric=use_ric_emsc, k_max=5, dil_bins=3,
                        )
                    if pos_fp_val > 0.15 or s_as < 0.80:
                        return None, 0.0

    if not is_feature_off("r3_mahavar_subspace_ood") and (out_g not in _MINERAL_ALL) and (not pu_mdi_verified) and top1 < 0.90 and q["q_wn_min"] <= 950.0:
        rival_scores_sub = [
            float(item[1]) for item in ranked_groups
            if item[2] != out_g and item[2] not in _MINERAL_ALL
        ]
        z_q_sub = cohort_znorm_score(top1, rival_scores_sub, top_k=10, min_std=0.025)
        if z_q_sub < 4.5:
            sub0, sub1 = local_subspace_svd_residuals(
                Q_d1, Q_m1, Q_bc, Q_mbc,
                c_d1, c_m1, c_bc, c_mbc,
                best_shift, pos_list,
                w_atr_to_tr, w_tr_to_atr,
                use_ric=use_ric_emsc, k_max=5,
            )
            if sub0 > 0.37:
                _, pos_fp_sub = shift_tolerant_pos_residual_fp(
                    cache["wn"], Q_bc, Q_mbc, c_bc, c_mbc, best_shift, pos_list,
                    w_atr_to_tr, w_tr_to_atr, use_ric=use_ric_emsc, k_max=5, dil_bins=3,
                )
                if (
                    (sub0 > 0.410 and pos_fp_sub > 0.20)
                    or (sub0 > 0.400 and pos_fp_sub > 0.25)
                    or (sub1 > 0.64 and pos_fp_sub > 0.085 and z_q_sub < 2.5 and top1 < 0.85)
                ):
                    return None, 0.0

    if not is_feature_off("r3_unexplained_peak_veto") and (out_g not in _MINERAL_ALL) and top1 < 0.94 and q["q_wn_min"] <= 950.0:
        q2r_pk, r2q_pk, f1_pk = bidir_peak_accountability(
            Q_bc, Q_mbc, c_bc, c_mbc, best_shift, pos_list,
            w_atr_to_tr, w_tr_to_atr, use_ric=use_ric_emsc, k_max=5,
        )
        if f1_pk < 0.89 or q2r_pk > 0.175 or r2q_pk > 0.19:
            return None, 0.0

    if not is_feature_off("r4_unknown_margin") and (out_g not in _MINERAL_ALL) and q["q_wn_min"] <= 950.0:
        rival_scores_r4 = [
            float(item[1]) for item in ranked_groups
            if item[2] != out_g and item[2] not in _MINERAL_ALL
        ]
        z_q_r4 = cohort_znorm_score(top1, rival_scores_r4, top_k=10, min_std=0.025)
        tnorm_r4 = compute_class_tnorm_stats(cache)
        z_t_r4 = (top1 - tnorm_r4[out_g][0]) / tnorm_r4[out_g][1] if out_g in tnorm_r4 else 9.9
        s_as_r4 = 0.5 * (z_q_r4 + z_t_r4)
        vgap_r4 = top1_overall - top1
        if top1_overall_vetoed and (not clean_vetoed_rival_ok) and vgap_r4 >= 0.045 and z_q_r4 < 1.50:
            _, sub1_vc = local_subspace_svd_residuals(
                Q_d1, Q_m1, Q_bc, Q_mbc,
                c_d1, c_m1, c_bc, c_mbc,
                best_shift, pos_list,
                w_atr_to_tr, w_tr_to_atr,
                use_ric=use_ric_emsc, k_max=5,
            )
            if sub1_vc >= 0.55:
                return None, 0.0
        need_pfp_r4 = (
            (z_t_r4 < 1.25 and s_as_r4 < 1.85)
            or (top1_overall_vetoed and vgap_r4 > 0.008 and z_q_r4 < 3.5)
        )
        if need_pfp_r4:
            _, pfp_r4 = shift_tolerant_pos_residual_fp(
                cache["wn"], Q_bc, Q_mbc, c_bc, c_mbc, best_shift, pos_list,
                w_atr_to_tr, w_tr_to_atr, use_ric=use_ric_emsc, k_max=5, dil_bins=3,
            )
            if (not pu_mdi_verified) and z_t_r4 < 1.25 and s_as_r4 < 1.85 and pfp_r4 > 0.26:
                return None, 0.0
            if top1_overall_vetoed and vgap_r4 > 0.008 and z_q_r4 < 3.5 and pfp_r4 >= 0.17:
                sub0_r4, sub1_r4 = local_subspace_svd_residuals(
                    Q_d1, Q_m1, Q_bc, Q_mbc,
                    c_d1, c_m1, c_bc, c_mbc,
                    best_shift, pos_list,
                    w_atr_to_tr, w_tr_to_atr,
                    use_ric=use_ric_emsc, k_max=5,
                )
                if sub0_r4 >= 0.38 and sub1_r4 >= 0.55:
                    return None, 0.0

    cut_abstained = False
    if not is_feature_off("cut_climb_rlap") and q["q_wn_min"] > 950.0:
        strict_inorg_cut = _is_strict_inorganic_mineral(q)[0] if (out_g in _MINERAL_ALL) else False
        climbed = _cut_climb_rlap_gate(
            q, cache, out_g, top1, r1_0, rfp_0, margin, ood_margin, strict_inorg_cut, valid_ranked
        )
        if climbed is None:
            cut_abstained = True
        else:
            out_g = climbed

    if not is_feature_off("r4_cut_margin_guard") and q["q_wn_min"] > 950.0 and (out_g not in _MINERAL_ALL):
        sub0_cut, sub1_cut = local_subspace_svd_residuals(
            Q_d1, Q_m1, Q_bc, Q_mbc,
            c_d1, c_m1, c_bc, c_mbc,
            best_shift, pos_list,
            w_atr_to_tr, w_tr_to_atr,
            use_ric=use_ric_emsc, k_max=5,
        )
        _, pfp_cut = shift_tolerant_pos_residual_fp(
            cache["wn"], Q_bc, Q_mbc, c_bc, c_mbc, best_shift, pos_list,
            w_atr_to_tr, w_tr_to_atr, use_ric=use_ric_emsc, k_max=5, dil_bins=3,
        )
        rival_scores_cut = [
            float(item[1]) for item in ranked_groups
            if item[2] != out_g and item[2] not in _MINERAL_ALL
        ]
        z_q_cut = cohort_znorm_score(top1, rival_scores_cut, top_k=10, min_std=0.025)
        vgap_cut = top1_overall - top1
        cut_abstained = _r4_cut_margin_guard(
            q, cache, out_g, cut_abstained, top1, r1_0,
            sub0_cut, sub1_cut, pfp_cut, z_q_cut,
            top1_overall_vetoed, vgap_cut,
        )

    if cut_abstained:
        return None, 0.0

    conf = float(np.clip(0.55 * top1 + 0.30 * rfp_0 + 0.15 * min(max(margin, 0.0) * 3.0, 0.15) - 0.10 * max_res, 0.0, 1.0))

    if out_g == "olefin":
        top_mcls_list = [str(c_mcls[p]) for p in pos_list[:5]]
        return _classify_pe_pp(q, top_mcls_list), conf
    return out_g, conf


def _identify_v5_with_prepared(q: dict[str, Any], cache: dict[str, Any]) -> tuple[str | None, float]:
    """Run full v5_identify decision pipeline on an already-prepared query `q` and library `cache`."""
    pred, conf = _identify_from_query(q, cache)
    if pred is not None:
        return pred, conf
    if not is_feature_off("ric_emsc"):
        ir_ok, _ = _check_ir_activity(q)
        if ir_ok:
            return _score_fresnel_kk(q, cache, check_group_physics_fn=_check_group_physics)
    return None, 0.0


def identify_v5(wn: np.ndarray, y: np.ndarray, lib) -> tuple[str | None, float]:
    """Identify FTIR spectrum using Dual-View Shift-Tolerant Library + Axiom Physics Veto."""
    cache = _get_cache(lib)
    q = _prepare_query(wn, y, cache)
    if q is None:
        return None, 0.0
    return _identify_v5_with_prepared(q, cache)
