"""Spectra-Axiom v5 FTIR Material Identification Engine (Round 5).

Core Scientific Principle:
    "Use the reference library (`lib`) to retrieve candidates; use Axiom's
    vibrational physics rules both to sanitize physically impossible library
    exemplars and to veto false candidates and out-of-scope (OOD) spectra."
"""
from __future__ import annotations

from typing import Any

import numpy as np
from spectra_axiom._fast_dsp import find_peaks, hilbert, nnls, savgol_filter

from spectra_axiom.opus_io import arpls_baseline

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
_KK_GROUPS: frozenset[str] = frozenset({
    "silicone", "pc", "polyester", "vinylester", "polyamide", "styrenic",
})

_LIB_CACHE: dict[int, dict[str, Any]] = {}


# ---------------------------------------------------------------------------
# Signal conditioning helpers
# ---------------------------------------------------------------------------
def _estimate_noise_sigma(y_ok: np.ndarray) -> float:
    """2nd-difference MAD noise estimator (invariant to linear/quadratic baselines)."""
    if y_ok.size < 10:
        return 1e-6
    d2 = np.diff(y_ok, n=2)
    mad = float(np.median(np.abs(d2 - np.median(d2))))
    return max(mad / (0.67448975 * np.sqrt(6.0)), 1e-7)


def _detrend_linear_matrix(A: np.ndarray, valid_idx: np.ndarray, t_norm: np.ndarray) -> np.ndarray:
    """Project out {1, t} from rows `valid_idx` of 2D float32 matrix A in-place."""
    if valid_idx.size < 4:
        return A
    sub = A[valid_idx].astype(np.float64)
    t = t_norm[valid_idx].astype(np.float64)
    u0 = np.ones_like(t)
    u0 /= np.linalg.norm(u0)
    u1 = t - (u0 @ t) * u0
    n1 = np.linalg.norm(u1)
    if n1 > 1e-12:
        u1 /= n1
        sub -= np.outer(u0, u0 @ sub) + np.outer(u1, u1 @ sub)
    else:
        sub -= np.outer(u0, u0 @ sub)
    A[valid_idx] = sub.astype(np.float32)
    return A


def _detrend_linear_vec(v: np.ndarray, valid_mask: np.ndarray, t_norm: np.ndarray) -> np.ndarray:
    out = np.zeros_like(v, dtype=np.float32)
    idx = np.flatnonzero(valid_mask)
    if idx.size < 4:
        return out
    sub = v[idx].astype(np.float64)
    t = t_norm[idx].astype(np.float64)
    u0 = np.ones_like(t)
    u0 /= np.linalg.norm(u0)
    u1 = t - (u0 @ t) * u0
    n1 = np.linalg.norm(u1)
    if n1 > 1e-12:
        u1 /= n1
        sub -= (u0 @ sub) * u0 + (u1 @ sub) * u1
    else:
        sub -= (u0 @ sub) * u0
    out[idx] = sub.astype(np.float32)
    return out


def _baseline_remove_query(y_ok: np.ndarray) -> np.ndarray:
    """Whittaker arPLS(lam=1e4) baseline removal for a single query spectrum."""
    n = y_ok.size
    if n < 15:
        return np.maximum(0.0, y_ok - np.min(y_ok))
    w_sm = min(7, n if n % 2 == 1 else n - 1)
    y_sm = savgol_filter(y_ok.astype(np.float64), w_sm, 3, mode="interp") if w_sm >= 5 else y_ok.astype(np.float64)
    try:
        base = arpls_baseline(y_sm, lam=1e4, ratio=0.005, max_iter=35)
        bc = y_sm - base
        p5 = float(np.percentile(bc, 5))
        if p5 < 0.0:
            span = max(float(np.max(bc)) - p5, 1e-9)
            bc = bc - max(p5, -0.015 * span)
        return np.maximum(0.0, bc)
    except Exception:
        return np.maximum(0.0, y_sm - np.percentile(y_sm, 5))


def _erode_1d(mask: np.ndarray, radius: int) -> np.ndarray:
    if radius <= 0 or not np.any(mask):
        return mask.copy()
    n = mask.size
    out = mask.copy()
    for d in range(1, radius + 1):
        shifted_l = np.zeros(n, dtype=bool)
        shifted_l[d:] = mask[:-d]
        shifted_r = np.zeros(n, dtype=bool)
        shifted_r[:-d] = mask[d:]
        out &= shifted_l & shifted_r
    return out


def _shift_series(wn: np.ndarray, vec: np.ndarray, valid: np.ndarray, dv: float) -> tuple[np.ndarray, np.ndarray]:
    if dv == 0.0:
        return vec.astype(np.float32, copy=True), valid.astype(np.float32)
    idx = np.flatnonzero(valid)
    if idx.size < 10:
        return np.zeros_like(vec, dtype=np.float32), np.zeros_like(vec, dtype=np.float32)
    w_src = wn[idx]
    v_src = vec[idx].astype(np.float64)
    w_query = wn - dv
    in_bounds = (w_query >= w_src[0]) & (w_query <= w_src[-1])
    out = np.zeros_like(vec, dtype=np.float32)
    out[in_bounds] = np.interp(w_query[in_bounds], w_src, v_src).astype(np.float32)
    m_src = valid.astype(np.float64)
    m_interp = np.interp(w_query, wn, m_src, left=0.0, right=0.0)
    out_m = (in_bounds & (m_interp > 0.99)).astype(np.float32)
    out *= out_m
    return out, out_m


def _kk_pseudo_abs(y_abs: np.ndarray, s: float = 4.0, eps_inf: float = 2.25) -> np.ndarray:
    """Causal dielectric Kramers-Kronig specular-reflectance pseudo-absorbance -log10(R)."""
    a = np.maximum(0.0, y_abs.astype(np.float64))
    mx = float(np.max(a))
    if mx <= 1e-8:
        return np.zeros_like(a, dtype=np.float32)
    eps2 = s * (a / mx)
    eps1 = eps_inf - np.imag(hilbert(eps2))
    nc = np.sqrt(eps1 + 1j * eps2)
    R = np.abs((nc - 1.0) / (nc + 1.0)) ** 2
    R = np.clip(R, 1e-6, 1.0)
    pa = -np.log10(R)
    pa -= float(np.min(pa))
    pmx = float(np.max(pa))
    return (pa / pmx).astype(np.float32) if pmx > 1e-8 else np.zeros_like(a, dtype=np.float32)


# ---------------------------------------------------------------------------
# Stage 0: Vectorized Library Physics Sanitization & Multi-View Cache
# ---------------------------------------------------------------------------
def _vectorized_lib_physics_mask(
    wn: np.ndarray,
    bc: np.ndarray,
    valid: np.ndarray,
    groups: np.ndarray,
) -> np.ndarray:
    """Reject physically impossible/corrupted in-scope library rows using Axiom priors."""
    n = bc.shape[1]
    keep = np.ones(n, dtype=bool)
    scale = np.max(bc, axis=0)
    keep &= scale > 1e-6

    def band_rel(lo: float, hi: float) -> tuple[np.ndarray, np.ndarray]:
        m = (wn >= lo) & (wn <= hi)
        if not np.any(m):
            return np.zeros(n, dtype=np.float32), np.zeros(n, dtype=bool)
        obs = np.any(valid[m], axis=0)
        mx = np.max(bc[m], axis=0) / np.maximum(scale, 1e-8)
        return mx, obs

    ch, obs_ch = band_rel(2820.0, 2990.0)
    co_all, obs_co = band_rel(1685.0, 1795.0)
    co_est, _ = band_rel(1705.0, 1765.0)
    co_carb, _ = band_rel(1750.0, 1798.0)
    am1, obs_am1 = band_rel(1610.0, 1685.0)
    am2, obs_am2 = band_rel(1505.0, 1585.0)
    cn, obs_cn = band_rel(2215.0, 2268.0)
    ar1500, obs_ar15 = band_rel(1480.0, 1525.0)
    ar700, obs_700 = band_rel(685.0, 715.0)
    sio, obs_sio = band_rel(935.0, 1155.0)
    sich3, obs_sich3 = band_rel(1242.0, 1280.0)
    cf, obs_cf = band_rel(1075.0, 1275.0)
    coc_cel, obs_cel = band_rel(980.0, 1180.0)
    co3_v3, obs_co3 = band_rel(1375.0, 1510.0)
    so4, obs_so4 = band_rel(1055.0, 1215.0)
    oh, obs_oh = band_rel(3120.0, 3580.0)
    fp_all, obs_fp = band_rel(420.0, 1850.0)
    mid_min, obs_midm = band_rel(850.0, 1520.0)
    low_ox, obs_low = band_rel(410.0, 620.0)

    keep &= (~obs_fp) | (fp_all >= 0.08)

    def require(gname: str, cond: np.ndarray) -> None:
        idx = groups == gname
        keep[idx] &= cond[idx]

    require("olefin", ((~obs_ch) | (ch >= 0.14)) & ((~obs_co) | (co_all <= 0.45)) & ((~obs_700) | (ar700 <= 0.45)))
    require("polyester", ((~obs_co) | (co_est >= 0.12)) & ((~obs_sio) | (sio >= 0.12) | (co_est >= 0.35)))
    require("polyamide", ((~obs_am1) | (am1 >= 0.12)) & ((~obs_am2) | (am2 >= 0.08)))
    require("pc", ((~obs_co) | (co_carb >= 0.10)) & ((~obs_ar15) | (ar1500 >= 0.06)))
    require("pan", (~obs_cn) | (cn >= 0.05))
    require("silicone", ((~obs_sich3) | (sich3 >= 0.08)) & ((~obs_sio) | (sio >= 0.15)))
    require("fluoro", (~obs_cf) | (cf >= 0.25))
    require("acrylic", (~obs_co) | (co_est >= 0.12))
    require("vinylester", (~obs_co) | (co_est >= 0.12))
    require("styrenic", ((~obs_ar15) | (ar1500 >= 0.05) | ((obs_700) & (ar700 >= 0.15))))
    require("cellulose", ((~obs_cel) | (coc_cel >= 0.20)))
    require("carbonate", (~obs_co3) | (co3_v3 >= 0.18))
    require("silicate", ((~obs_sio) | (sio >= 0.22)) & ((~obs_ch) | (ch <= 0.45)))
    require("sulfate", (~obs_so4) | (so4 >= 0.22))
    require("protein", ((~obs_am1) | (am1 >= 0.14)) & ((~obs_am2) | (am2 >= 0.08)))
    require("pu", ((~obs_co) | (co_all >= 0.10) | (am1 >= 0.10)))
    require("epoxy", (~obs_ar15) | (ar1500 >= 0.10))
    require("pvoh", (~obs_oh) | (oh >= 0.10))
    require(
        "mineral",
        ((~obs_ch) | (ch <= 0.20))
        & ((~obs_co) | (co_all <= 0.25) | (co3_v3 >= 0.35))
        & (((obs_midm) & (mid_min >= 0.30)) | ((obs_low) & (low_ox >= 0.45))),
    )

    return keep


def _build_kk_bank(
    wn: np.ndarray,
    BC: np.ndarray,
    MBC: np.ndarray,
    groups: np.ndarray,
    wn_min: np.ndarray,
    not_co2: np.ndarray,
    hi_ok: np.ndarray,
    t_norm: np.ndarray,
    half_sg: int,
) -> dict[str, Any]:
    """Build compact Forward Dielectric Kramers-Kronig specular-reflectance bank."""
    n_wn = wn.size
    kk_d1_list: list[np.ndarray] = []
    kk_m1_list: list[np.ndarray] = []
    kk_bc_list: list[np.ndarray] = []
    kk_mbc_list: list[np.ndarray] = []
    kk_grp_list: list[str] = []

    for g in sorted(_KK_GROUPS):
        cand = np.flatnonzero((groups == g) & (wn_min <= 700.0))
        if cand.size == 0:
            cand = np.flatnonzero((groups == g) & (wn_min <= 850.0))
        if cand.size == 0:
            continue

        sub_bc = BC[:, cand]
        norms = np.linalg.norm(sub_bc, axis=0)
        good_c = cand[norms > 1e-4]
        if good_c.size == 0:
            continue
        sub_bc = BC[:, good_c]
        sub_n = sub_bc / np.maximum(np.linalg.norm(sub_bc, axis=0, keepdims=True), 1e-9)

        mean_v = np.mean(sub_n, axis=1)
        mean_v /= max(float(np.linalg.norm(mean_v)), 1e-9)
        sims_mean = mean_v @ sub_n
        chosen = [int(np.argmax(sims_mean))]
        max_sim = sub_n[:, chosen[0]] @ sub_n
        while len(chosen) < min(6, good_c.size):
            score_div = np.where(sims_mean >= 0.48, -max_sim, -10.0)
            score_div[chosen] = -10.0
            nxt = int(np.argmax(score_div))
            if score_div[nxt] <= -0.985 or score_div[nxt] <= -5.0:
                break
            chosen.append(nxt)
            max_sim = np.maximum(max_sim, sub_n[:, nxt] @ sub_n)

        for ci in chosen:
            col_i = good_c[ci]
            raw_bc = BC[:, col_i]
            m_ok = MBC[:, col_i] > 0.5
            if int(m_ok.sum()) < 160:
                continue
            for s_val in (2.5, 4.0, 6.0):
                pa = _kk_pseudo_abs(raw_bc, s=s_val, eps_inf=2.25)
                idx_ok = np.flatnonzero(m_ok)
                pa_ok = pa[idx_ok]
                pa_bc = np.maximum(0.0, pa_ok - float(np.percentile(pa_ok, 5)))
                bc_full = np.zeros(n_wn, dtype=np.float32)
                bc_full[idx_ok] = pa_bc.astype(np.float32)
                m_bc = m_ok & not_co2 & hi_ok
                bc_full *= m_bc.astype(np.float32)

                d1_full = np.zeros(n_wn, dtype=np.float32)
                if idx_ok.size >= _SG1_WIN + 4:
                    d1_ok = savgol_filter(pa_ok.astype(np.float64), _SG1_WIN, _SG1_POLY, deriv=1, mode="interp")
                    d1_full[idx_ok] = d1_ok.astype(np.float32)
                m_d1 = _erode_1d(m_ok, half_sg) & not_co2 & hi_ok
                d1_full = _detrend_linear_vec(d1_full, m_d1, t_norm)
                d1_full *= m_d1.astype(np.float32)

                kk_d1_list.append(d1_full)
                kk_m1_list.append(m_d1.astype(np.float32))
                kk_bc_list.append(bc_full)
                kk_mbc_list.append(m_bc.astype(np.float32))
                kk_grp_list.append(g)

    if not kk_d1_list:
        return dict(
            D1=np.zeros((n_wn, 0), dtype=np.float32),
            M1=np.zeros((n_wn, 0), dtype=np.float32),
            BC=np.zeros((n_wn, 0), dtype=np.float32),
            MBC=np.zeros((n_wn, 0), dtype=np.float32),
            group=np.array([], dtype=object),
        )
    return dict(
        D1=np.stack(kk_d1_list, axis=1).astype(np.float32),
        M1=np.stack(kk_m1_list, axis=1).astype(np.float32),
        BC=np.stack(kk_bc_list, axis=1).astype(np.float32),
        MBC=np.stack(kk_mbc_list, axis=1).astype(np.float32),
        group=np.array(kk_grp_list, dtype=object),
    )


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

    kk_bank = _build_kk_bank(wn, BC, MBC, groups, wn_min, not_co2, hi_ok, t_norm, half_sg)

    # Compact high-wavenumber (2650-3900 cm^-1) overtone/combination bank for optically thick films
    hi_ov_mask = (wn >= 2650.0) & (wn <= 3900.0)
    hi_ov_idx = np.flatnonzero(hi_ov_mask)
    hi_bank: dict[str, Any] | None = None
    if hi_ov_idx.size >= 80:
        ok_hi_col = np.all(finite[hi_ov_idx, :], axis=0) & (groups_all != "")
        hi_cols = np.flatnonzero(ok_hi_col)
        if hi_cols.size > 0:
            L_hi = X_raw[hi_ov_idx][:, hi_cols].astype(np.float64)
            hi_d1 = savgol_filter(L_hi, _SG1_WIN, _SG1_POLY, deriv=1, axis=0, mode="interp").astype(np.float32)
            t_hi = np.linspace(-1.0, 1.0, hi_ov_idx.size, dtype=np.float64)
            _detrend_linear_matrix(hi_d1, np.arange(hi_ov_idx.size, dtype=np.int64), t_hi)
            hi_d1 /= np.maximum(np.linalg.norm(hi_d1, axis=0, keepdims=True), 1e-6)
            hi_bc = np.maximum(0.0, L_hi - np.percentile(L_hi, 5, axis=0, keepdims=True)).astype(np.float32)
            hi_bc /= np.maximum(np.linalg.norm(hi_bc, axis=0, keepdims=True), 1e-6)
            hi_grps = groups_all[hi_cols]
            hi_mcls = mcls_all[hi_cols]
            hi_g_rows: dict[str, np.ndarray] = {}
            for g_h in np.unique(hi_grps):
                if g_h != "OOD" and g_h not in _MINERAL_ALL:
                    hi_g_rows[str(g_h)] = np.flatnonzero(hi_grps == g_h)
            hi_bank = dict(
                idx=hi_ov_idx,
                wn=wn[hi_ov_idx],
                t_hi=t_hi,
                D1=np.ascontiguousarray(hi_d1),
                BC=np.ascontiguousarray(hi_bc),
                group=hi_grps,
                mcls=hi_mcls,
                group_rows=hi_g_rows,
                ood_rows=np.flatnonzero(hi_grps == "OOD"),
            )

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
        BC_log=(_bl := np.ascontiguousarray((np.log1p(12.0 * np.maximum(BC / np.maximum(np.max(BC, axis=0, keepdims=True), 1e-6), 0.0)) * MBC).astype(np.float32))),
        BC_log_sq=np.ascontiguousarray(_bl * _bl),
        wn_min=wn_min,
        group=groups,
        mcls=mcls,
        is_ood=is_ood,
        group_rows=group_rows,
        ood_rows=ood_rows,
        kk=kk_bank,
        hi_bank=hi_bank,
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
def _band_max(wn: np.ndarray, y: np.ndarray, valid: np.ndarray, scale: float, lo: float, hi: float) -> tuple[float, bool]:
    m = valid & (wn >= lo) & (wn <= hi)
    if not np.any(m):
        return 0.0, False
    return float(np.max(y[m]) / max(scale, 1e-9)), True


def _band_min(wn: np.ndarray, y: np.ndarray, valid: np.ndarray, scale: float, lo: float, hi: float) -> tuple[float, bool]:
    m = valid & (wn >= lo) & (wn <= hi)
    if not np.any(m):
        return 0.0, False
    return float(np.min(y[m]) / max(scale, 1e-9)), True


def _band_prom(wn: np.ndarray, y: np.ndarray, valid: np.ndarray, scale: float, lo: float, hi: float) -> tuple[float, bool]:
    m = valid & (wn >= lo) & (wn <= hi)
    if not np.any(m):
        return 0.0, False
    m_pad = valid & (wn >= lo - 35.0) & (wn <= hi + 35.0)
    local_min = float(np.percentile(y[m_pad], 10)) if np.any(m_pad) else 0.0
    val = max(0.0, float(np.max(y[m])) - local_min) / max(scale, 1e-9)
    return val, True


def _is_ptfe_on_silicate(q: dict[str, Any]) -> bool:
    """Detect unmistakable sharp PTFE C-F doublet (1152 + 1208) with inter-peak valley."""
    wn = q["wn"]
    bc = q["bc_clean"]
    valid = q["valid_good"]
    scale = float(np.max(bc[valid]))
    if scale <= 1e-8:
        return False
    cf1, obs1 = _band_max(wn, bc, valid, scale, 1142.0, 1164.0)
    cf2, obs2 = _band_max(wn, bc, valid, scale, 1196.0, 1224.0)
    pr1, _ = _band_prom(wn, bc, valid, scale, 1142.0, 1164.0)
    pr2, _ = _band_prom(wn, bc, valid, scale, 1196.0, 1224.0)
    val_mid, obs_val = _band_min(wn, bc, valid, scale, 1168.0, 1194.0)
    b1074, _ = _band_max(wn, bc, valid, scale, 1055.0, 1110.0)
    ch, obs_ch = _band_max(wn, bc, valid, scale, 2825.0, 2985.0)
    co, obs_co = _band_max(wn, bc, valid, scale, 1690.0, 1795.0)
    am1, _ = _band_max(wn, bc, valid, scale, 1615.0, 1682.0)
    valley, _ = _band_max(wn, bc, valid, scale, 1320.0, 1490.0)
    if not (obs1 and obs2 and obs_val):
        return False
    has_doublet = (
        cf1 >= 0.58 and cf2 >= 0.58
        and pr1 >= 0.10 and pr2 >= 0.18
        and val_mid <= 0.90 * min(cf1, cf2)
        and max(cf1, cf2) >= 0.92 * b1074
    )
    return (
        has_doublet
        and (not obs_ch or ch <= 0.22)
        and (not obs_co or co <= 0.22)
        and am1 <= 0.22
        and valley <= 0.18
    )


def _is_ptfe_transmission_or_reststrahlen(q: dict[str, Any]) -> bool:
    """Detect unmistakable PTFE transmission (504+636+1150) or Reststrahlen reflectance (672+1116+1302)."""
    wn = q["wn"]
    bc = q["bc_clean"]
    valid = q["valid_good"]
    scale = float(np.max(bc[valid]))
    if scale <= 1e-8:
        return False
    ch, obs_ch = _band_max(wn, bc, valid, scale, 2825.0, 2985.0)
    co, obs_co = _band_max(wn, bc, valid, scale, 1690.0, 1795.0)
    oh, obs_oh = _band_max(wn, bc, valid, scale, 3150.0, 3600.0)
    mid_dead, _ = _band_max(wn, bc, valid, scale, 1400.0, 2250.0)
    if (obs_ch and ch > 0.12) or (obs_co and co > 0.15) or (obs_oh and oh > 0.12):
        return False

    sio_low, _ = _band_max(wn, bc, valid, scale, 950.0, 1085.0)

    # Case 1: Full-range transmission PTFE (498-504 CF2 rock + 636-642 CF2 wag + 1146-1215 CF2 stretch)
    b504, obs504 = _band_max(wn, bc, valid, scale, 490.0, 518.0)
    b465, _ = _band_max(wn, bc, valid, scale, 445.0, 480.0)
    b636, obs636 = _band_max(wn, bc, valid, scale, 624.0, 650.0)
    b1150, obs1150 = _band_max(wn, bc, valid, scale, 1136.0, 1218.0)
    if (
        obs504 and obs636 and obs1150
        and b504 >= 0.55 and b636 >= 0.55 and b1150 >= 0.75
        and b504 >= b465 * 1.15
        and sio_low <= 0.22 and mid_dead <= 0.22
    ):
        return True

    # Case 2: Specular reflectance Reststrahlen PTFE (672 + 1116-1122 + 1302 triplet, deep Reststrahlen dip)
    b672, obs672 = _band_max(wn, bc, valid, scale, 660.0, 686.0)
    b1116, obs1116 = _band_max(wn, bc, valid, scale, 1104.0, 1132.0)
    b1302, obs1302 = _band_max(wn, bc, valid, scale, 1288.0, 1316.0)
    dip_rest, obs_dip = _band_min(wn, bc, valid, scale, 1155.0, 1255.0)
    if (
        obs672 and obs1116 and obs1302 and obs_dip
        and b672 >= 0.40 and b1116 >= 0.70 and b1302 >= 0.58
        and dip_rest <= 0.45 and sio_low <= 0.15 and mid_dead <= 0.14
    ):
        return True

    return False


def _is_strict_inorganic_mineral(q: dict[str, Any]) -> tuple[bool, str]:
    """Strict inorganic mineral physics filter (vetoes ALL organic polymers & SWGDRUG drugs)."""
    wn = q["wn"]
    bc = q["bc_clean"]
    valid = q["valid_good"]
    scale = float(np.max(bc[valid]))
    if scale <= 1e-8:
        return False, "zero_scale"

    ch_str, obs_ch = _band_max(wn, bc, valid, scale, 2825.0, 2995.0)
    ch_2962, obs_ch2962 = _band_max(wn, bc, valid, scale, 2948.0, 2980.0)
    co_all, obs_co = _band_max(wn, bc, valid, scale, 1690.0, 1785.0)
    ar_1500, _ = _band_prom(wn, bc, valid, scale, 1488.0, 1522.0)
    ar_1600, _ = _band_prom(wn, bc, valid, scale, 1582.0, 1622.0)
    cn_2240, obs_cn = _band_prom(wn, bc, valid, scale, 2215.0, 2265.0)
    sich3, _ = _band_prom(wn, bc, valid, scale, 1248.0, 1274.0)
    co3_v3, _ = _band_max(wn, bc, valid, scale, 1380.0, 1515.0)
    sio, obs_sio = _band_max(wn, bc, valid, scale, 935.0, 1165.0)
    sio_so4_co3, obs_mid = _band_max(wn, bc, valid, scale, 850.0, 1520.0)
    low_ox, obs_low = _band_max(wn, bc, valid, scale, 410.0, 605.0)
    edge_spike, _ = _band_max(wn, bc, valid, scale, 640.0, 760.0)
    oh_broad, obs_oh = _band_max(wn, bc, valid, scale, 3150.0, 3550.0)
    min_oh, obs_moh = _band_prom(wn, bc, valid, scale, 3605.0, 3698.0)
    c1030, _ = _band_max(wn, bc, valid, scale, 1005.0, 1070.0)

    if _is_ptfe_on_silicate(q) or _is_ptfe_transmission_or_reststrahlen(q):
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
    # Veto cotton/cellulose ATR (real cellulose has 1030-1060 dominant and no strong sharp 765-820 silicate ring band)
    b765_820, _ = _band_max(wn, bc, valid, scale, 765.0, 820.0)
    if c1030 >= 0.70 and b765_820 < 0.30 and obs_oh and oh_broad >= 0.06 and obs_ch and ch_str >= 0.025 and (not obs_moh or min_oh < oh_broad * 0.8):
        return False, "mineral_veto_cellulose"

    # Veto specular-reflectance PVOH (isolated sharp 1110 peak with absent 870-950 / 950-1070 / 1135-1180 Si-O, absent 445-485 & 765-820)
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
        # Ensure we don't accidentally veto quartz (765-820), biotite (870-950 + 1146), or anhydrite/barite (600-680 doublet)
        b605_685, obs_610 = _band_max(wn, bc, valid, scale, 605.0, 685.0)
        if (not obs_610) or b605_685 < 0.40 or q["q_wn_min"] <= 450.0:
            return False, "mineral_veto_pvoh_refl"

    # Veto specular-reflectance PC (Christiansen 1255-1295 aromatic C-O + 615-655 with no Si-O/SO4 935-1165)
    b1248_1295, _ = _band_max(wn, bc, valid, scale, 1248.0, 1295.0)
    b615_655, obs_630 = _band_max(wn, bc, valid, scale, 615.0, 655.0)
    if b1248_1295 >= 0.45 and obs_630 and b615_655 >= 0.50 and sio < 0.30 and co3_v3 < 0.30:
        return False, "mineral_veto_pc_refl"

    # Organic C=O veto starts at 1702 cm^-1 so hydrated-mineral crystal water (e.g. gypsum 1680 cm^-1) is preserved
    co_org, obs_co_org = _band_max(wn, bc, valid, scale, 1702.0, 1785.0)
    co_limit = 0.28 if (obs_sio and sio >= 0.70 and (not obs_ch or ch_str <= 0.08)) else 0.20
    if obs_co_org and co_org > co_limit and co3_v3 < 0.35:
        return False, "mineral_veto_organic_co"
    # Hydrated silicates/sulfates/clays often show H2O bending (1610-1645 cm^-1) with zero organic C-H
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
        if obs_ch and ch_str < 0.22:
            return False, "olefin_no_ch_stretch"
        if obs_chb and ch_bend < 0.10:
            return False, "olefin_no_ch_bend"
        ester_co_rng, _ = bmax(1050.0, 1275.0)
        rock_720_pre, obs_720_pre = bmax(712.0, 736.0)
        ch3_1377_pre, _ = bprom(1365.0, 1388.0)
        has_quartet_pre = (
            obs_ch and ch_str >= 0.65 and obs_chb and ch_bend >= 0.18
            and ((obs_720_pre and rock_720_pre >= 0.18) or ch3_1377_pre >= 0.15)
        )
        is_weathered_olefin = (has_quartet_pre and ester_co_rng < 0.14 and amide2 < 0.15 and co_all <= 0.75)
        if obs_co and co_all > 0.30 and not is_weathered_olefin:
            return False, "olefin_veto_carbonyl"
        if obs_cn and cn_2240 > 0.10:
            return False, "olefin_veto_nitrile"
        ar700, obs700 = bprom(686.0, 708.0)
        if obs700 and ar700 > 0.30:
            return False, "olefin_veto_696_band"
        if obs_moh and min_oh > 0.25:
            return False, "olefin_veto_mineral_oh"
        b840, obs840 = bprom(825.0, 855.0)
        ch3_1377, _ = bprom(1365.0, 1388.0)
        if obs840 and b840 > 0.45 and ch3_1377 < 0.25:
            return False, "olefin_veto_840"
        rock_720, obs_720_o = bmax(712.0, 736.0)
        has_full_olefin_quartet = (
            obs_ch and ch_str >= 0.65 and obs_chb and ch_bend >= 0.18
            and ((obs_720_o and rock_720 >= 0.18) or ch3_1377 >= 0.15)
        )
        if obs_sio and not has_full_olefin_quartet and (sio > 0.65 or (sio > 0.50 and ch_str < 0.70)):
            return False, "olefin_veto_sio"

    elif group == "polyester":
        if obs_co and (co_est < (0.10 if is_kk else 0.16) or (not is_kk and co_est_p < 0.10)):
            return False, "polyester_no_ester_co"
        if not is_kk:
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

    elif group == "polyamide":
        if amide1 < 0.18:
            return False, "polyamide_no_amide1"
        if amide2 < 0.07:
            return False, "polyamide_no_amide2"
        # Require either N-H stretch or reflectance Amide I+II (block opal 1674+2934 with zero amide2/nh)
        if obs_oh and nh_oh < 0.06 and not is_kk:
            if amide1 < 0.75 or amide2 < 0.08:
                return False, "polyamide_no_nh"
        if not is_kk and obs_oh and obs_ch and ch_str >= 0.35 and nh_oh < 0.12:
            return False, "polyamide_no_nh_with_strong_ch"
        p1602, _ = bprom(1592.0, 1618.0)
        if p1602 > 0.55 and amide2 < 0.20:
            return False, "polyamide_veto_primary_amide"
        g1680_p, _ = bmax(1670.0, 1692.0)
        g2226_p, _ = bmax(2210.0, 2245.0)
        if g1680_p >= 0.40 and g2226_p >= 0.15 and (not obs_ch or ch_str < 0.10):
            return False, "polyamide_veto_gypsum"
        # Veto hygroscopic mineral adsorbed-water peak (1638 cm^-1) whose monotonic left tail spans 1510-1580 with no real Amide II peak
        other_fp_pa, obs_ofp_pa = bmax(500.0, 1500.0)
        if (not is_kk) and (not obs_ch or ch_str < 0.05) and obs_ofp_pa and other_fp_pa < 0.25:
            a2_core, obs_a2c = bmax(1510.0, 1562.0)
            a_trough, obs_tr = _band_min(wn, bc, valid, scale, 1562.0, 1602.0)
            if obs_a2c and obs_tr and a2_core <= a_trough + 0.015:
                return False, "polyamide_veto_monotonic_water"

    elif group == "pc":
        coc, obs_coc = bmax(1140.0, 1295.0)
        if obs_coc and coc < 0.22:
            return False, "pc_no_coc"
        if not is_kk:
            if obs_co and co_carb < 0.16:
                return False, "pc_no_carbonate_co"
            if ar_1500 < 0.08:
                return False, "pc_no_aromatic_1505"
        else:
            # Specular reflectance PC: intense Christiansen 1266 C-O-C, low aliphatic CH
            if coc < 0.45 or (obs_ch and ch_str > 0.30):
                return False, "pc_kk_veto"

    elif group == "pan":
        if obs_cn and cn_2240 < 0.08:
            return False, "pan_no_nitrile"
        if obs_co and co_est > 0.50 and co_est > 1.6 * max(cn_2240, 0.01):
            return False, "pan_veto_dominant_ester"

    elif group == "silicone":
        if sich3 < 0.12:
            return False, "silicone_no_sich3"
        if obs_ch2962 and ch_2962 < 0.03:
            return False, "silicone_no_ch2962"
        if obs_sio and sio < 0.20:
            return False, "silicone_no_siosi"

    elif group == "fluoro":
        if obs_co and co_all > 0.25:
            return False, "fluoro_veto_carbonyl"
        if _is_ptfe_on_silicate(q) or _is_ptfe_transmission_or_reststrahlen(q):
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
        if not (has_ptfe or has_pvdf):
            return False, "fluoro_no_cf_doublet"

    elif group == "acrylic":
        if obs_co and co_est < 0.18:
            return False, "acrylic_no_ester_co"
        co_ac, obs_coac = bmax(1120.0, 1230.0)
        if obs_coac and co_ac < 0.18:
            return False, "acrylic_no_co"
        co_sub_m = valid & (wn >= 1690.0) & (wn <= 1765.0)
        if np.any(co_sub_m):
            co_peak_wn = float(wn[co_sub_m][np.argmax(bc[co_sub_m])])
            if co_peak_wn <= 1708.0 and obs_ch and ch_str < 0.12:
                return False, "acrylic_veto_acid_no_ch"

    elif group == "vinylester":
        if obs_co and co_est < 0.18:
            return False, "vinylester_no_ester_co"
        co_va, obs_cova = bmax(1185.0, 1275.0)
        if obs_cova and co_va < 0.12:
            return False, "vinylester_no_acetate_co"

    elif group == "styrenic":
        if is_kk:
            # Christiansen-shifted monosubstituted benzene (700->714, 756->774)
            r714, o714 = bmax(694.0, 728.0)
            r774, o774 = bmax(754.0, 788.0)
            if not (o714 and o774 and r714 >= 0.40 and r774 >= 0.30):
                return False, "styrenic_kk_no_ring"
        else:
            ar700, obs700 = bmax(688.0, 712.0)
            ar756, obs756 = bmax(742.0, 770.0)
            has_ar = (ar_1500 >= 0.08) or (obs700 and ar700 >= 0.20 and ((not obs756) or ar756 >= 0.12 or ar_1600 >= 0.06))
            if not has_ar:
                return False, "styrenic_no_aromatic"
            if obs_966 and trans_966 >= 0.11 and (not obs_cn or cn_2240 < 0.03):
                return False, "styrenic_veto_butadiene_966"

    elif group == "cellulose":
        coc_cel, obs_cel = bmax(985.0, 1175.0)
        no2_1275, _ = bmax(1255.0, 1295.0)
        ch3_ac, _ = bmax(1355.0, 1392.0)
        co_ac_1225, _ = bmax(1205.0, 1255.0)
        is_ca = (co_est >= 0.25 and ch3_ac >= 0.15 and ((not obs_ch or ch_str >= 0.15) or (coc_cel >= 0.60 and co_ac_1225 >= 0.40)))
        is_cn = (amide1 >= 0.22 and no2_1275 >= 0.22)
        if not (is_ca or is_cn):
            if obs_cel and coc_cel < 0.25:
                return False, "cellulose_no_glycosidic_coc"
            has_organic = (obs_ch and ch_str >= 0.09) or (obs_oh and nh_oh >= 0.08 and ((not obs_ch) or ch_str >= 0.025))
            if (obs_ch or obs_oh) and not has_organic:
                return False, "cellulose_no_organic_ch_or_oh"
            if obs_moh and min_oh > nh_oh * 1.15 and ch_str < 0.10:
                return False, "cellulose_veto_mineral_oh"

    elif group == "pvc":
        ch2_1428, _ = bmax(1412.0, 1455.0)
        ccl_1255, _ = bmax(1235.0, 1275.0)
        ccl_low, obs_low = bmax(595.0, 715.0)
        if ch2_1428 < 0.10 and ccl_1255 < 0.10 and (not obs_low or ccl_low < 0.18):
            return False, "pvc_no_characteristic_bands"

    elif group == "pu":
        if amide1 < 0.10 and co_all < 0.15:
            return False, "pu_no_carbonyl"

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
        if _is_ptfe_on_silicate(q) or _is_ptfe_transmission_or_reststrahlen(q):
            return False, "silicate_veto_ptfe"
        if obs_sio and sio < 0.35:
            return False, "silicate_no_sio"
        if sich3 > 0.20 and (not obs_ch2962 or ch_2962 >= 0.05):
            return False, "silicate_veto_silicone_sich3"
        if obs_co and co_all > 0.28:
            return False, "silicate_veto_carbonyl"
        if obs_ch and ch_str > 0.12 and (not obs_moh or min_oh < 0.20):
            return False, "silicate_veto_organic_ch"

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
        # Wool/keratin ATR has dominant Amide I (1630-1660) + Amide II (1515-1550) + broad N-H (3280);
        # 2925 C-H can be 0.00 after baseline removal due to 1/nu ATR penetration depth!
        if amide1 < 0.25 or amide2 < 0.18:
            return False, "protein_no_amide_pair"
        if obs_oh and nh_oh < 0.10:
            return False, "protein_no_nh_oh"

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

    return True, "ok"


def _check_residual_veto(
    q_bc_shift: np.ndarray,
    q_mbc_shift: np.ndarray,
    lib_bc_cols: np.ndarray,
    lib_mbc_cols: np.ndarray,
    wn: np.ndarray,
    sigma: float,
    mask_silicate_substrate: bool = False,
) -> tuple[bool, float]:
    """Local-band-aware multi-exemplar NNLS unexplained sharp-peak residual veto."""
    ov = (q_mbc_shift > 0.5) & np.all(lib_mbc_cols > 0.5, axis=1)
    if ov.sum() < 120:
        ov = (q_mbc_shift > 0.5) & (lib_mbc_cols[:, 0] > 0.5)
        lib_bc_cols = lib_bc_cols[:, :1]
    if ov.sum() < 80:
        return True, 0.0

    y = q_bc_shift[ov].astype(np.float64)
    A = lib_bc_cols[ov].astype(np.float64)
    w_ov = wn[ov]
    scale = float(np.max(y))
    if scale <= 1e-8:
        return False, 1.0

    col_norms = np.maximum(np.linalg.norm(A, axis=0), 1e-9)
    An = A / col_norms
    coef, _ = nnls(An, y)
    yhat = An @ coef
    pos_res = np.maximum(0.0, y - yhat) / scale

    diag = (w_ov >= 580.0) & (w_ov <= 2285.0)
    if mask_silicate_substrate:
        diag &= ~(((w_ov >= 970.0) & (w_ov <= 1065.0)) | ((w_ov >= 680.0) & (w_ov <= 815.0)))
    if not np.any(diag):
        return True, 0.0

    res_diag = pos_res[diag]
    w_diag = w_ov[diag]
    min_h = max(0.30, 8.0 * sigma / scale)
    min_p = max(0.20, 6.0 * sigma / scale)
    pks, props = find_peaks(res_diag, height=min_h, prominence=min_p, distance=3)

    true_pks: list[int] = []
    true_proms: list[float] = []
    for k_i, p in enumerate(pks):
        wp = float(w_diag[p])
        near = (w_ov >= wp - 24.0) & (w_ov <= wp + 24.0)
        if np.any(near) and float(np.max(yhat[near])) >= 0.22 * scale:
            continue
        true_pks.append(int(p))
        true_proms.append(float(props["prominences"][k_i]))

    max_res_pk = float(np.max([res_diag[p] for p in true_pks])) if true_pks else 0.0
    fg_pks = [p for p in true_pks if w_diag[p] >= 1500.0 and res_diag[p] >= 0.38]
    very_strong = [
        p for p, pr in zip(true_pks, true_proms)
        if res_diag[p] >= 0.54 and pr >= 0.34
    ]
    if fg_pks or len(very_strong) >= 1 or len(true_pks) >= 3:
        return False, max_res_pk
    return True, max_res_pk


def _classify_pe_pp(q: dict[str, Any], top_mcls: list[str]) -> str:
    """Distinguish PE vs PP using Axiom C-H vibrational physics + library consensus."""
    wn = q["wn"]
    bc = q["bc_clean"]
    valid = q["valid_good"]
    scale = float(np.max(bc[valid]))
    if scale <= 1e-8:
        return "olefin"

    ch2_2918, _ = _band_max(wn, bc, valid, scale, 2906.0, 2930.0)
    ch3_2955, _ = _band_max(wn, bc, valid, scale, 2944.0, 2968.0)
    bend_1458, _ = _band_max(wn, bc, valid, scale, 1445.0, 1478.0)
    ch3_1377, _ = _band_prom(wn, bc, valid, scale, 1365.0, 1388.0)
    rock_720, obs_720 = _band_prom(wn, bc, valid, scale, 712.0, 736.0)
    pp_997, _ = _band_prom(wn, bc, valid, scale, 988.0, 1006.0)
    pp_973, _ = _band_prom(wn, bc, valid, scale, 964.0, 982.0)
    pp_1167, _ = _band_prom(wn, bc, valid, scale, 1158.0, 1178.0)

    r_1377 = ch3_1377 / max(bend_1458, 0.05)
    r_2955 = ch3_2955 / max(ch2_2918, 0.05)
    pp_skeletal = (pp_997 >= 0.025) + (pp_973 >= 0.025) + (pp_1167 >= 0.025)

    pe_votes = sum(1 for c in top_mcls if c == "polyethylene")
    pp_votes = sum(1 for c in top_mcls if c == "polypropylene")

    is_pp_phys = (r_1377 >= 0.40 and r_2955 >= 0.48 and (pp_skeletal >= 1 or r_1377 >= 0.58))
    is_pe_phys = (
        r_1377 <= 0.30
        and ((obs_720 and rock_720 >= 0.10) or (r_2955 <= 0.52 and (not obs_720 or rock_720 >= 0.03)))
    )

    if is_pp_phys and pp_votes >= pe_votes and pp_votes >= 1:
        return "olefin/polypropylene"
    if is_pe_phys and pe_votes >= pp_votes and pe_votes >= 1:
        return "olefin/polyethylene"
    return "olefin"


def _score_kk_bank(q: dict[str, Any], cache: dict[str, Any]) -> list[tuple[str, float, float, float]]:
    """Score query against curated Forward Dielectric Kramers-Kronig specular-reflectance bank."""
    kk = cache["kk"]
    K_d1, K_m1 = kk["D1"], kk["M1"]
    K_bc, K_mbc = kk["BC"], kk["MBC"]
    K_grp = kk["group"]
    n_kk = K_d1.shape[1]
    if n_kk == 0:
        return []

    Q_d1, Q_m1 = q["Q_d1"], q["Q_m1"]
    Q_bc, Q_mbc = q["Q_bc"], q["Q_mbc"]
    fp_wn = cache["fp_wn"]

    # Restrict to fingerprint rows once and use exact BLAS matvecs (masked entries are strictly 0.0)
    fp_idx = np.flatnonzero(fp_wn)
    K_d1_fp = K_d1[fp_idx].astype(np.float64, copy=False)
    K_m1_fp = K_m1[fp_idx].astype(np.float64, copy=False)
    K_d1_fp_sq = K_d1_fp * K_d1_fp
    K_bc_fp = K_bc[fp_idx].astype(np.float64, copy=False)
    K_mbc_fp = K_mbc[fp_idx].astype(np.float64, copy=False)
    K_bc_fp_sq = K_bc_fp * K_bc_fp

    best_s = np.full(n_kk, -1.0, dtype=np.float64)
    best_r1 = np.zeros(n_kk, dtype=np.float64)
    best_rb = np.zeros(n_kk, dtype=np.float64)
    for si in range(len(_FINE_SHIFTS)):
        q1_v = Q_d1[si, fp_idx].astype(np.float64, copy=False)
        qm1_v = Q_m1[si, fp_idx].astype(np.float64, copy=False)
        n1 = qm1_v @ K_m1_fp
        r1 = np.where(
            n1 >= 79.5,
            (q1_v @ K_d1_fp) / np.sqrt(np.maximum(((q1_v * q1_v) @ K_m1_fp) * (qm1_v @ K_d1_fp_sq), 1e-12)),
            -1.0,
        )
        qb_v = Q_bc[si, fp_idx].astype(np.float64, copy=False)
        qmb_v = Q_mbc[si, fp_idx].astype(np.float64, copy=False)
        nb = qmb_v @ K_mbc_fp
        rb = np.where(
            nb >= 79.5,
            (qb_v @ K_bc_fp) / np.sqrt(np.maximum(((qb_v * qb_v) @ K_mbc_fp) * (qmb_v @ K_bc_fp_sq), 1e-12)),
            -1.0,
        )
        comb = np.where((n1 >= 79.5) & (nb >= 79.5), 0.62 * r1 + 0.38 * rb, -1.0)
        better = comb > best_s
        best_s = np.where(better, comb, best_s)
        best_r1 = np.where(better, r1, best_r1)
        best_rb = np.where(better, rb, best_rb)

    grp_best: dict[str, tuple[float, float, float]] = {}
    for j in range(n_kk):
        s = float(best_s[j])
        if s < 0.40:
            continue
        g = str(K_grp[j])
        if g not in grp_best or s > grp_best[g][0]:
            grp_best[g] = (s, float(best_r1[j]), float(best_rb[j]))

    return sorted(((g, v[0], v[1], v[2]) for g, v in grp_best.items()), key=lambda t: t[1], reverse=True)


def _select_kk_winner(
    kk_ranked: list[tuple[str, float, float, float]],
    q: dict[str, Any],
    best_ood: float,
) -> tuple[str | None, float]:
    """Select verified Dielectric KK specular-reflectance winner."""
    if not kk_ranked:
        return None, 0.0
    top_kk_s = kk_ranked[0][1]
    for g, s, r1, rb in kk_ranked[:3]:
        if not _check_group_physics(g, q, is_kk=True)[0]:
            continue
        rival_s = max((t[1] for t in kk_ranked if t[0] != g), default=0.0)
        margin = s - rival_s
        if (top_kk_s - s) > 0.04:
            continue
        # Standard dual-view KK match OR high-margin derivative-dominant KK match (e.g. styrenic 714/774, PC 1266)
        std_ok = (s >= 0.72 and r1 >= 0.70 and rb >= 0.55 and margin >= 0.06 and best_ood < s - 0.04)
        deriv_ok = (s >= 0.56 and r1 >= 0.75 and margin >= 0.18 and best_ood < r1 - 0.08)
        if std_ok or deriv_ok:
            conf_kk = float(np.clip(0.80 * max(s, 0.85 * r1) + 0.20 * min(margin * 1.5, 0.15), 0.0, 0.92))
            return g, conf_kk
    return None, 0.0


# ---------------------------------------------------------------------------
# Main Engine Entry Point (Arena Engine Contract)
# ---------------------------------------------------------------------------
def _identify_from_query(
    q: dict[str, Any],
    cache: dict[str, Any],
    core_mode: bool = False,
) -> tuple[str | None, float]:
    """Run dual-view shift-tolerant retrieval + Axiom physics gates on a prepared query."""
    ir_ok, _ = _check_ir_activity(q)
    if not ir_ok:
        return None, 0.0

    D1, D1_sq, M1 = cache["D1"], cache["D1_sq"], cache["M1"]
    BC, BC_sq, MBC = cache["BC"], cache["BC_sq"], cache["MBC"]
    # MCT-detector-aware l_cov: full-range MCT queries (wn_min <= 850) should not be penalized
    # for DTGS library bands below 700 cm^-1 that lie outside the MCT detector window.
    BC_tot_e = cache["BC_tot_e_700"] if (q["q_wn_min"] <= 850.0) else cache["BC_tot_e"]
    lib_wn_min = cache["wn_min"]
    Q_d1, Q_m1 = q["Q_d1"], q["Q_m1"]
    Q_bc, Q_mbc = q["Q_bc"], q["Q_mbc"]
    n_lib = D1.shape[1]
    if n_lib == 0:
        return None, 0.0

    ptfe_on_sil = (not core_mode) and _is_ptfe_on_silicate(q)
    ptfe_special = (not core_mode) and _is_ptfe_transmission_or_reststrahlen(q)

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
    # Organic polymers with substantial fingerprint energy inside 1250-1850 cm^-1 (e.g. EVA/PET/PA) are well-resolved by FPA;
    # keep full FPA penalty on inorganic/hydrated minerals and low-fp-energy spectra so 1640 H2O bands never abuse FPA.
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

    ood_rows = cache["ood_rows"]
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

    ood_scores = best_score[c_is_ood]
    best_ood = float(np.max(ood_scores)) if ood_scores.size else -1.0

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

    kk_cache: list[tuple[str, float, float, float]] | None = None

    def get_kk() -> list[tuple[str, float, float, float]]:
        nonlocal kk_cache
        if kk_cache is None:
            kk_cache = _score_kk_bank(q, cache)
        return kk_cache

    def try_kk_fallback() -> tuple[str | None, float]:
        if core_mode:
            return None, 0.0
        return _select_kk_winner(get_kk(), q, best_ood)

    # Unmistakable PTFE physics overrides
    if ptfe_on_sil and "fluoro" in group_entries:
        f_pos = group_entries["fluoro"]
        f_p0 = f_pos[0]
        f_top1 = float(best_score[f_p0])
        if f_top1 >= 0.48 and best_ood < 0.72:
            si_f = int(best_shift[f_p0])
            res_ok, max_res = _check_residual_veto(
                Q_bc[si_f], Q_mbc[si_f],
                c_bc[:, f_pos[:3]], c_mbc[:, f_pos[:3]],
                q["wn"], q["sigma"],
                mask_silicate_substrate=True,
            )
            if res_ok:
                return "fluoro", float(np.clip(0.75 + 0.20 * f_top1 - 0.10 * max_res, 0.60, 0.95))

    if ptfe_special and best_ood < 0.70:
        return "fluoro", 0.84

    # Thick-crystal inorganic carbonate overtone/combination signature (v1+v3 ~2514, v1+v4 ~1794, v2 ~870)
    if not core_mode:
        bc_q = q["bc_clean"]; val_q = q["valid_good"]; sc_q0 = float(np.max(bc_q[val_q]))
        if sc_q0 > 1e-8 and best_ood < 0.65:
            c2514, o2514 = _band_max(q["wn"], bc_q, val_q, sc_q0, 2490.0, 2540.0)
            c1794, o1794 = _band_max(q["wn"], bc_q, val_q, sc_q0, 1775.0, 1815.0)
            c870, o870 = _band_max(q["wn"], bc_q, val_q, sc_q0, 850.0, 895.0)
            c_est, _ = _band_max(q["wn"], bc_q, val_q, sc_q0, 1705.0, 1755.0)
            c_co, _ = _band_max(q["wn"], bc_q, val_q, sc_q0, 1080.0, 1300.0)
            c_oh, _ = _band_max(q["wn"], bc_q, val_q, sc_q0, 3150.0, 3550.0)
            if o2514 and o1794 and o870 and c2514 >= 0.40 and c1794 >= 0.50 and c870 >= 0.20 and c_co < 0.25 and c_oh < 0.15 and c1794 > c_est:
                return "carbonate", 0.80
            # Thick-film crystalline polyethylene combination-band triad (720 CH2 rock + 1896 & 2022 crystalline PE comb. + 1465 scissor)
            r720_pe, o720_pe = _band_max(q["wn"], bc_q, val_q, sc_q0, 708.0, 736.0)
            b1896_pe, o1896_pe = _band_max(q["wn"], bc_q, val_q, sc_q0, 1880.0, 1920.0)
            b2022_pe, o2022_pe = _band_max(q["wn"], bc_q, val_q, sc_q0, 2005.0, 2040.0)
            chb_pe, o_chb_pe = _band_max(q["wn"], bc_q, val_q, sc_q0, 1425.0, 1485.0)
            sio_pe, _ = _band_max(q["wn"], bc_q, val_q, sc_q0, 935.0, 1165.0)
            est_pe, _ = _band_max(q["wn"], bc_q, val_q, sc_q0, 1050.0, 1275.0)
            ar15_pe, _ = _band_prom(q["wn"], bc_q, val_q, sc_q0, 1494.0, 1525.0)
            if (
                o720_pe and o1896_pe and o2022_pe and o_chb_pe
                and r720_pe >= 0.65 and b1896_pe >= 0.15 and b2022_pe >= 0.25 and chb_pe >= 0.15
                and sio_pe < 0.15 and est_pe < 0.15 and ar15_pe < 0.15
            ):
                return "olefin/polyethylene", 0.82

    if not ranked_groups:
        return try_kk_fallback()

    _, top1_overall, _, _ = ranked_groups[0]

    # Evaluate physics on top-6 candidate groups
    phys_status: dict[str, bool] = {}
    for gs_i, t1_i, g, pl_i in ranked_groups[:6]:
        ok_p, why_p = _check_group_physics(g, q, is_kk=False)
        if (not ok_p) and (not core_mode) and g == "cellulose" and why_p == "cellulose_no_organic_ch_or_oh":
            # ATR 1/nu penetration-depth attenuation can suppress 2900/3300 on polysaccharides with 1030 C-O-C;
            # accept ONLY on an ultra-high-confidence #1 cellulose match with zero silicate 765-820 / clay OH
            p0_c = pl_i[0]
            if (
                ranked_groups[0][2] == "cellulose"
                and t1_i >= 0.93
                and float(best_r1[p0_c]) >= 0.90
                and float(best_rfp[p0_c]) >= 0.92
                and (t1_i - best_ood) >= 0.10
                and (len(ranked_groups) == 1 or (t1_i - ranked_groups[1][1]) >= 0.06)
            ):
                bc_c = q["bc_clean"]; vg_c = q["valid_good"]; sc_c = float(np.max(bc_c[vg_c]))
                coc_c, _ = _band_max(q["wn"], bc_c, vg_c, sc_c, 985.0, 1175.0)
                b765_c, _ = _band_max(q["wn"], bc_c, vg_c, sc_c, 765.0, 820.0)
                moh_c, _ = _band_prom(q["wn"], bc_c, vg_c, sc_c, 3605.0, 3698.0)
                if coc_c >= 0.80 and b765_c < 0.20 and moh_c < 0.10:
                    ok_p = True
        phys_status[g] = ok_p

    valid_ranked = [entry for entry in ranked_groups[:6] if phys_status.get(entry[2], False)]
    if not valid_ranked:
        return try_kk_fallback()

    # Physical peptide vs polyamide disambiguation using top1
    valid_names = [e[2] for e in valid_ranked[:3]]
    if "protein" in valid_names and "polyamide" in valid_names:
        i_prot = valid_names.index("protein")
        i_pa = valid_names.index("polyamide")
        if min(i_prot, i_pa) == 0 and abs(valid_ranked[i_prot][1] - valid_ranked[i_pa][1]) <= 0.08:
            bc = q["bc_clean"]; val_m = q["valid_good"]; sc_q = float(np.max(bc[val_m]))
            am1_q, _ = _band_max(q["wn"], bc, val_m, sc_q, 1615.0, 1682.0)
            ch_q, obs_ch_q = _band_max(q["wn"], bc, val_m, sc_q, 2825.0, 2985.0)
            if obs_ch_q and am1_q / max(ch_q, 0.02) >= 4.8 and i_prot > 0:
                valid_ranked[0], valid_ranked[i_prot] = valid_ranked[i_prot], valid_ranked[0]

    g_score, top1, g, pos_list = valid_ranked[0]
    p0 = pos_list[0]
    r1_0, rb_0, rfp_0 = float(best_r1[p0]), float(best_rb[p0]), float(best_rfp[p0])

    # Gate 1: Library OOD competition veto
    if g in _MINERAL_ALL:
        if best_ood >= top1 + (0.00 if core_mode else 0.04):
            return try_kk_fallback()
    else:
        min_ood_gap = 0.12 if core_mode else (0.08 if g == "protein" else 0.03)
        if best_ood >= top1 - min_ood_gap:
            return try_kk_fallback()

    # Allow up to 0.18 gap behind a PHYSICALLY VETOED top1_overall
    top1_overall_vetoed = not phys_status.get(ranked_groups[0][2], False)
    max_gap_overall = 0.18 if top1_overall_vetoed else 0.12
    if (top1_overall - top1) > max_gap_overall:
        return try_kk_fallback()

    non_min_rivals = [e for e in valid_ranked[1:] if e[2] not in _MINERAL_ALL]
    min_rivals = [e for e in valid_ranked[1:] if e[2] in _MINERAL_ALL]
    rival_gscore = valid_ranked[1][0] if len(valid_ranked) > 1 else 0.0
    margin_g = g_score - rival_gscore
    ood_margin = top1 - best_ood

    def try_dual_mode_rescue() -> tuple[str | None, float]:
        if (not core_mode) and g in _KK_GROUPS and top1 >= 0.64 and margin_g >= 0.08 and ood_margin >= 0.14:
            kkr = get_kk()
            if (
                kkr
                and kkr[0][0] == g
                and kkr[0][1] >= 0.58
                and (kkr[0][1] - (kkr[1][1] if len(kkr) > 1 else 0.0)) >= 0.06
                and _check_group_physics(g, q, is_kk=True)[0]
            ):
                return g, float(np.clip(0.50 * top1 + 0.50 * kkr[0][1], 0.60, 0.88))
        return try_kk_fallback()

    # Gate 2: Dual-view similarity floor
    is_min_group = g in _MINERAL_ALL
    if is_min_group:
        strict_inorg = _is_strict_inorganic_mineral(q)[0]
        if not strict_inorg and g == "mineral":
            return try_kk_fallback()
        if core_mode:
            if not strict_inorg or top1 < 0.75 or rfp_0 < 0.72 or rb_0 < 0.75 or r1_0 < 0.60:
                return None, 0.0
        else:
            fp_min_ok = (strict_inorg and top1 >= 0.62 and rfp_0 >= 0.70 and r1_0 >= 0.50 and rb_0 >= 0.48 and ood_margin >= 0.10)
            hi_ood_min_ok = (strict_inorg and top1 >= 0.62 and rfp_0 >= 0.60 and r1_0 >= 0.58 and rb_0 >= 0.56 and ood_margin >= 0.18)
            if not (fp_min_ok or hi_ood_min_ok) and (top1 < 0.65 or rfp_0 < 0.55 or rb_0 < 0.56 or r1_0 < 0.46):
                return try_kk_fallback()
    else:
        high_margin = (margin_g >= 0.08) and (ood_margin >= 0.12)
        if core_mode:
            min_top1, min_rfp, min_rb, min_r1 = 0.74, 0.68, 0.66, 0.62
            if g == "olefin":
                bc_c = q["bc_clean"]; vg_c = q["valid_good"]; sc_c = float(np.max(bc_c[vg_c]))
                r720_c, _ = _band_max(q["wn"], bc_c, vg_c, sc_c, 712.0, 736.0)
                ch3_c, _ = _band_prom(q["wn"], bc_c, vg_c, sc_c, 1365.0, 1388.0)
                if top1 < 0.80 or (r720_c < 0.22 and ch3_c < 0.20):
                    return None, 0.0
        elif g == "protein":
            min_top1, min_rfp, min_rb, min_r1 = 0.78, 0.68, 0.68, 0.58
        elif high_margin:
            min_top1, min_rfp, min_rb, min_r1 = 0.68, 0.56, 0.60, 0.48
        else:
            min_top1, min_rfp, min_rb, min_r1 = 0.72, 0.64, 0.62, 0.54
        # Olefin has 85% intensity in C-H stretch (2850-2960); allow slightly lower fp derivative when full match is decisive
        olefin_ch_ok = (
            (not core_mode) and g == "olefin"
            and top1 >= 0.72 and r1_0 >= 0.75 and rb_0 >= 0.80 and rfp_0 >= 0.42
            and margin_g >= 0.10 and ood_margin >= 0.25
        )
        if (not olefin_ch_ok) and (top1 < min_top1 or rfp_0 < min_rfp or rb_0 < min_rb or r1_0 < min_r1):
            return try_dual_mode_rescue()

    # Gate 4: Rival-group separation margin
    if is_min_group:
        rival_non_min = non_min_rivals[0][0] if non_min_rivals else 0.0
        if rival_non_min > 0.60 and (g_score - rival_non_min) < (0.08 if core_mode else 0.045):
            return try_kk_fallback()

        rival_min = min_rivals[0][0] if min_rivals else 0.0
        margin = g_score - max(rival_non_min, rival_min)
        strict_inorg = _is_strict_inorganic_mineral(q)[0]

        if g == "mineral" or core_mode:
            if not strict_inorg or top1 < 0.62 or r1_0 < 0.48:
                return try_kk_fallback()
            out_g = "mineral"
        else:
            # Fine mineral (silicate/carbonate/sulfate/oxide) requires solid margin over OOD & rival minerals
            # (including coarse "mineral") so OOD minerals never trigger false alarms even under stress
            fine_ok = (
                top1 >= 0.80
                and rfp_0 >= 0.72
                and (g_score - rival_min >= 0.05 or rival_min < 0.68)
                and (best_ood < top1 - 0.06)
            )
            if fine_ok:
                out_g = g
            elif strict_inorg and top1 >= 0.62 and r1_0 >= 0.48:
                out_g = "mineral"
            else:
                return try_kk_fallback()
    else:
        margin = margin_g
        is_prot_pa_pair = (len(valid_ranked) > 1 and {g, valid_ranked[1][2]} == {"protein", "polyamide"} and g == "protein")
        if core_mode:
            min_margin = 0.06
        elif top1 >= 0.89 and ood_margin >= 0.25:
            min_margin = 0.008
        elif top1 >= 0.85:
            min_margin = 0.015
        elif top1 >= 0.80:
            min_margin = 0.030
        else:
            min_margin = 0.045
        if not is_prot_pa_pair and rival_gscore > (0.55 if core_mode else 0.62) and margin < min_margin:
            return try_kk_fallback()
        out_g = g

    # Gate 3: Local-band-aware multi-exemplar NNLS unexplained sharp-peak residual veto
    ex_pos = pos_list[:3]
    si0 = int(best_shift[p0])
    res_ok, max_res = _check_residual_veto(
        Q_bc[si0], Q_mbc[si0],
        c_bc[:, ex_pos], c_mbc[:, ex_pos],
        q["wn"], q["sigma"],
        mask_silicate_substrate=(out_g == "fluoro" and ptfe_on_sil),
    )
    if not res_ok:
        if out_g not in _MINERAL_ALL:
            # Allow minor single-peak additive/oxidation band only on very high-confidence polymer matches
            minor_add_ok = (
                (not core_mode)
                and top1 >= 0.84 and rfp_0 >= 0.80 and margin >= 0.06 and ood_margin >= 0.14 and max_res < 0.50
            )
            if not minor_add_ok:
                return try_dual_mode_rescue()
        else:
            if not (_is_strict_inorganic_mineral(q)[0] and top1 >= 0.62 and r1_0 >= 0.50 and max_res < 0.68):
                return try_kk_fallback()
            out_g = "mineral"

    conf = float(np.clip(0.55 * top1 + 0.30 * rfp_0 + 0.15 * min(max(margin, 0.0) * 3.0, 0.15) - 0.10 * max_res, 0.0, 1.0))

    if out_g == "olefin":
        top_mcls_list = [str(c_mcls[p]) for p in pos_list[:5]]
        return _classify_pe_pp(q, top_mcls_list), conf
    return out_g, conf


def _identify_v5_with_prepared(q: dict[str, Any], cache: dict[str, Any]) -> tuple[str | None, float]:
    """Run full v5_identify decision pipeline on an already-prepared query `q` and library `cache`."""
    pred, conf = _identify_from_query(q, cache, core_mode=False)
    if pred is not None:
        return pred, conf

    # Core Mid-IR (700-3380 cm^-1) artifact-trimmed fallback:
    # Only when full-spectrum retrieval abstained AND strong edge (<695) or high-wn (>3420) spikes
    # suppress genuinely present mid-IR polymer/mineral bands (never on CO2-blank or blackout spectra).
    wn_q = q["wn"]
    bc_all = q["bc_all"]
    vraw = q["valid_raw"]
    scale_all = float(np.max(bc_all[vraw])) if np.any(vraw) else 0.0
    is_co2_blank = True
    if scale_all > 1e-6:
        co2_m = vraw & (wn_q >= _CO2_LO) & (wn_q <= _CO2_HI)
        co2_max = float(np.max(bc_all[co2_m])) if np.any(co2_m) else 0.0
        is_co2_blank = (co2_max >= 0.85 * scale_all and float(np.max(q["bc_clean"][q["valid_good"]])) < 0.24 * co2_max) if np.any(q["valid_good"]) else True
        if not is_co2_blank:
            hi_m = vraw & (wn_q >= 3420.0)
            lo_m = vraw & (wn_q <= 695.0)
            mid_m = q["valid_good"] & (wn_q >= 700.0) & (wn_q <= 3380.0)
            hi_max = float(np.max(bc_all[hi_m])) if np.any(hi_m) else 0.0
            lo_max = float(np.max(bc_all[lo_m])) if np.any(lo_m) else 0.0
            mid_max = float(np.max(q["bc_clean"][mid_m])) if np.any(mid_m) else 0.0
            if (hi_max >= 0.45 * scale_all or lo_max >= 0.45 * scale_all) and mid_max >= 0.14 * scale_all:
                y_core = q["y_raw"].copy()
                y_core[(wn_q < 700.0) | (wn_q > 3380.0)] = np.nan
                q_core = _prepare_query(wn_q, y_core, cache)
                if q_core is not None:
                    pred_c, conf_c = _identify_from_query(q_core, cache, core_mode=True)
                    if pred_c is not None:
                        # Guard: do not allow core_mode to call a spectrum with 3605-3698 spike an olefin (diene rubber)
                        if pred_c.startswith("olefin"):
                            sc_orig = float(np.max(q["bc_clean"][q["valid_good"]])) if np.any(q["valid_good"]) else 1.0
                            moh_o, obs_moh_o = _band_prom(wn_q, q["bc_clean"], q["valid_good"], sc_orig, 3605.0, 3698.0)
                            if obs_moh_o and moh_o > 0.25:
                                pred_c = None
                        if pred_c is not None:
                            return pred_c, conf_c

    # 2c. Thick-film overtone/combination fallback (2650-3900 cm^-1) for optically saturated polymers
    # Only when fundamental fingerprint (600-1850) is optically suppressed (<0.18) while 2750-3220 & 3400-3950 overtones are strong
    hi_bank = cache.get("hi_bank")
    if hi_bank is not None and scale_all > 1e-6 and (scale_all / max(q["sigma"], 1e-7)) >= 8.5 and (not is_co2_blank) and q["q_wn_min"] <= 700.0:
        hi_idx = hi_bank["idx"]
        if np.all(vraw[hi_idx]):
            m_fp_o = vraw & (wn_q >= 600.0) & (wn_q <= 1850.0)
            m_ch31_o = vraw & (wn_q >= 2750.0) & (wn_q <= 3220.0)
            m_ov_o = vraw & (wn_q >= 3400.0) & (wn_q <= 3950.0)
            fp_r_o = float(np.max(bc_all[m_fp_o])) / scale_all if np.any(m_fp_o) else 0.0
            ch31_r_o = float(np.max(bc_all[m_ch31_o])) / scale_all if np.any(m_ch31_o) else 0.0
            ov_r_o = float(np.max(bc_all[m_ov_o])) / scale_all if np.any(m_ov_o) else 0.0
            if fp_r_o < 0.18 and ch31_r_o >= 0.28 and ov_r_o >= 0.75:
                yh = q["y_raw"][hi_idx]
                wn_h = hi_bank["wn"]
                t_hi = hi_bank["t_hi"]
                qd1_0 = savgol_filter(yh, _SG1_WIN, _SG1_POLY, deriv=1, mode="interp").astype(np.float32)
                qd1_0 = _detrend_linear_vec(qd1_0, np.ones(hi_idx.size, dtype=bool), t_hi)
                qbc_0 = _baseline_remove_query(yh).astype(np.float32)
                hi_D1 = hi_bank["D1"]
                hi_BC = hi_bank["BC"]
                best_hi = np.full(hi_D1.shape[1], -1.0, dtype=np.float32)
                m_all_hi = np.ones(hi_idx.size, dtype=bool)
                for dv in _FINE_SHIFTS:
                    qd_s, _ = _shift_series(wn_h, qd1_0, m_all_hi, dv)
                    qb_s, _ = _shift_series(wn_h, qbc_0, m_all_hi, dv)
                    qd_n = qd_s / max(float(np.linalg.norm(qd_s)), 1e-6)
                    qb_n = qb_s / max(float(np.linalg.norm(qb_s)), 1e-6)
                    sc_h = 0.55 * (qd_n @ hi_D1) + 0.45 * (qb_n @ hi_BC)
                    best_hi = np.maximum(best_hi, sc_h)
                ood_h = float(np.max(best_hi[hi_bank["ood_rows"]])) if hi_bank["ood_rows"].size else -1.0
                best_hg: list[tuple[float, str, int]] = []
                for gn, r in hi_bank["group_rows"].items():
                    if r.size:
                        j = int(r[int(np.argmax(best_hi[r]))])
                        best_hg.append((float(best_hi[j]), gn, j))
                best_hg.sort(reverse=True)
                if best_hg:
                    s1, g1, j1 = best_hg[0]
                    s2 = best_hg[1][0] if len(best_hg) > 1 else 0.0
                    if s1 >= 0.72 and (s1 - s2) >= 0.12 and (s1 - ood_h) >= 0.12:
                        conf_h = float(np.clip(0.75 * s1, 0.58, 0.86))
                        if g1 == "olefin":
                            return _classify_pe_pp(q, [str(hi_bank["mcls"][j1])]), conf_h
                        return g1, conf_h

    # Fallback 2: Strict Beer-Lambert Log-Compressed & Fingerprint-Only fallbacks
    # Only on genuinely IR-active spectra when full + core + KK all abstained
    ir_ok_fb, _ = _check_ir_activity(q)
    if not ir_ok_fb:
        return None, 0.0

    c0 = _FINE_SHIFTS.index(0.0)
    BC, MBC, D1, M1 = cache["BC"], cache["MBC"], cache["D1"], cache["M1"]
    D1_sq, BC_sq = cache["D1_sq"], cache["BC_sq"]
    qb, qm = q["Q_bc"][c0], q["Q_mbc"][c0]
    non_fpa = cache["wn_min"] < 1100.0
    use_nf = non_fpa if (q["q_wn_min"] <= 850.0) else np.ones(BC.shape[1], dtype=bool)

    # 2a. Fingerprint-only (600-1850 cm^-1) fallback for C-H-distorted / plasticized organic polymers
    bc_q0 = q["bc_clean"]; vg_q0 = q["valid_good"]; sc_q0 = float(np.max(bc_q0[vg_q0]))
    ch_q0, obs_ch0 = _band_max(wn_q, bc_q0, vg_q0, sc_q0, 2825.0, 2985.0)
    if (not obs_ch0) or ch_q0 >= 0.25:
        fp_m = ((wn_q >= 600.0) & (wn_q <= 1850.0)).astype(np.float32)
        qd_fp, qm_fp = q["Q_d1"][c0] * fp_m, q["Q_m1"][c0] * fp_m
        qb_fp, qmb_fp = qb * fp_m, qm * fp_m
        ok_f = ((qm_fp @ M1) >= 60) & ((qmb_fp @ MBC) >= 60) & use_nf
        if np.any(ok_f):
            r1f = np.where(ok_f, (qd_fp @ D1) / np.sqrt(np.maximum(((qd_fp * qd_fp) @ M1) * (qm_fp @ D1_sq), 1e-12)), -1.0)
            rbf = np.where(ok_f, (qb_fp @ BC) / np.sqrt(np.maximum(((qb_fp * qb_fp) @ MBC) * (qmb_fp @ BC_sq), 1e-12)), -1.0)
            cfp = np.where(ok_f, 0.50 * r1f + 0.50 * rbf, -1.0)
            ood_f = float(np.max(cfp[cache["ood_rows"]])) if cache["ood_rows"].size else -1.0
            g_fp: list[tuple[float, str, int]] = []
            for gn, r in cache["group_rows"].items():
                if r.size and gn not in _MINERAL_ALL:
                    j = int(r[int(np.argmax(cfp[r]))])
                    if cfp[j] > 0.40:
                        g_fp.append((float(cfp[j]), gn, j))
            g_fp.sort(reverse=True)
            v_fp = [(s, gn, j) for s, gn, j in g_fp[:6] if _check_group_physics(gn, q, is_kk=False)[0]]
            if v_fp:
                s1, g1, j1 = v_fp[0]
                s2 = v_fp[1][0] if len(v_fp) > 1 else 0.0
                if s1 >= 0.82 and (s1 - s2) >= 0.06 and (s1 - ood_f) >= 0.14 and (g_fp[0][0] - s1) <= 0.10:
                    rok, mres = _check_residual_veto(qb, qm, BC[:, [j1]], MBC[:, [j1]], wn_q, q["sigma"])
                    if rok:
                        conf_fp = float(np.clip(0.75 * s1 - 0.10 * mres, 0.55, 0.88))
                        if g1 == "olefin":
                            return _classify_pe_pp(q, [str(cache["mcls"][j1])]), conf_fp
                        return g1, conf_fp

    # 2b. Beer-Lambert Log-Compressed fallback for optically saturated thick-film organic polymers
    qmax_b = max(float(np.max(qb)), 1e-6)
    ql = (np.log1p(12.0 * np.maximum(qb / qmax_b, 0.0)) * qm).astype(np.float32)
    ok_l = ((qm @ MBC) >= 60) & use_nf
    if np.any(ok_l):
        den_l = np.sqrt(np.maximum(((ql * ql) @ MBC) * (qm @ cache["BC_log_sq"]), 1e-12))
        rlog = np.where(ok_l, (ql @ cache["BC_log"]) / den_l, -1.0)
        ood_l = float(np.max(rlog[cache["ood_rows"]])) if cache["ood_rows"].size else -1.0
        best_l: list[tuple[float, str, int]] = []
        for gn, r in cache["group_rows"].items():
            if r.size and gn not in _MINERAL_ALL:
                j = int(r[int(np.argmax(rlog[r]))])
                best_l.append((float(rlog[j]), gn, j))
        best_l.sort(reverse=True)
        if best_l:
            s1, g1, j1 = best_l[0]
            s2 = best_l[1][0] if len(best_l) > 1 else 0.0
            if s1 >= 0.91 and (s1 - s2) >= 0.07 and (s1 - ood_l) >= 0.25:
                conf_l = float(np.clip(0.70 * s1, 0.55, 0.86))
                if g1 == "olefin":
                    return _classify_pe_pp(q, [str(cache["mcls"][j1])]), conf_l
                return g1, conf_l

    return None, 0.0


def identify_v5(wn: np.ndarray, y: np.ndarray, lib) -> tuple[str | None, float]:
    """Identify FTIR spectrum using Dual-View Shift-Tolerant Library + Axiom Physics Veto."""
    cache = _get_cache(lib)
    q = _prepare_query(wn, y, cache)
    if q is None:
        return None, 0.0
    return _identify_v5_with_prepared(q, cache)
