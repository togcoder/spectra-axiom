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

from spectra_axiom._cross_domain_scoring import local_band_peak_prom, peak_constellation_sim
from spectra_axiom.library import is_feature_off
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



def _build_fresnel_kk_bank(
    wn: np.ndarray,
    BC: np.ndarray,
    MBC: np.ndarray,
    groups: np.ndarray,
    mcls: np.ndarray,
    wn_min: np.ndarray,
    fp_wn: np.ndarray,
    t_norm: np.ndarray,
) -> dict[str, Any] | None:
    """Compact universal causal Fresnel Kramers-Kronig specular reflectance bank.

    Transforms clean full-range absorbance exemplars k(nu) into normal-incidence
    Fresnel reflectance R(nu) and pseudo-absorbance -log10(R(nu)) with causal
    anomalous dispersion n(nu) = n_inf - kappa * Im(H[k(nu)]) (Rowe et al. 2017),
    applied symmetrically across all in-scope groups and OOD exemplars.
    """
    fp_idx = np.flatnonzero(fp_wn)
    if fp_idx.size < 80:
        return None
    full_ok = (wn_min <= 700.0) & (np.sum(MBC, axis=0) >= 350.0)
    sel_cols: list[int] = []
    for g in np.unique(groups):
        cand = np.flatnonzero((groups == g) & full_ok)
        if cand.size == 0:
            continue
        cap = 16 if g == "OOD" else 8
        if cand.size > cap:
            cand = cand[np.linspace(0, cand.size - 1, cap, dtype=int)]
        sel_cols.extend(int(c) for c in cand)
    if not sel_cols:
        return None

    # Causal Fresnel regimes: moderate and strong oscillator in reflectance R and -log10(R)
    regimes = ((0.70, False), (0.45, True), (0.95, True))
    n_inf = 1.50
    L = wn.size
    pad = min(128, L // 4)
    half_sg = _SG1_WIN // 2
    n_tot = len(sel_cols) * len(regimes)
    K_d1 = np.zeros((fp_idx.size, n_tot), dtype=np.float64)
    K_m1 = np.zeros((fp_idx.size, n_tot), dtype=np.float64)
    K_bc = np.zeros((fp_idx.size, n_tot), dtype=np.float64)
    K_mbc = np.zeros((fp_idx.size, n_tot), dtype=np.float64)
    k_groups: list[str] = []
    k_mcls: list[str] = []
    k_src_col: list[int] = []

    col_out = 0
    for j in sel_cols:
        mask = MBC[:, j] > 0.5
        idx_ok = np.flatnonzero(mask)
        if idx_ok.size < 120:
            continue
        k_raw = BC[:, j].astype(np.float64)
        k_max = float(np.max(k_raw[mask]))
        if k_max <= 1e-6:
            continue
        k_unit = np.where(mask, np.maximum(k_raw / k_max, 0.0), 0.0)
        h_k = np.imag(hilbert(np.pad(k_unit, pad, mode="reflect")))[pad : pad + L]
        m_d1 = _erode_1d(mask, half_sg)
        v_fp = mask[fp_idx]
        v_fp1 = m_d1[fp_idx]
        for kappa, use_nlog in regimes:
            kk = kappa * k_unit
            nn = n_inf - kappa * h_k  # Causal KK: high n below resonance, low n above
            R = ((nn - 1.0) ** 2 + kk * kk) / np.maximum((nn + 1.0) ** 2 + kk * kk, 1e-9)
            sig = -np.log10(np.maximum(R, 1e-4)) if use_nlog else R
            # Fast positive-peak normalization matching query arPLS baseline polarity
            sig_fp = sig[idx_ok]
            base_p = float(np.percentile(sig_fp, 15.0))
            bc_full = np.zeros(L, dtype=np.float64)
            bc_full[idx_ok] = np.maximum(sig_fp - base_p, 0.0)
            d1_r = savgol_filter(sig, _SG1_WIN, _SG1_POLY, deriv=1, mode="interp")
            d1_r = _detrend_linear_vec(d1_r.astype(np.float32), m_d1, t_norm).astype(np.float64)
            K_d1[:, col_out] = np.where(v_fp1, d1_r[fp_idx], 0.0)
            K_m1[:, col_out] = v_fp1.astype(np.float64)
            K_bc[:, col_out] = np.where(v_fp, bc_full[fp_idx], 0.0)
            K_mbc[:, col_out] = v_fp.astype(np.float64)
            k_groups.append(str(groups[j]))
            k_mcls.append(str(mcls[j]))
            k_src_col.append(int(j))
            col_out += 1

    if col_out == 0:
        return None
    K_d1 = np.ascontiguousarray(K_d1[:, :col_out])
    K_m1 = np.ascontiguousarray(K_m1[:, :col_out])
    K_bc = np.ascontiguousarray(K_bc[:, :col_out])
    K_mbc = np.ascontiguousarray(K_mbc[:, :col_out])
    kg = np.asarray(k_groups, dtype=object)
    km = np.asarray(k_mcls, dtype=object)
    k_group_rows: dict[str, np.ndarray] = {}
    for g in np.unique(kg):
        if g != "OOD":
            k_group_rows[str(g)] = np.flatnonzero(kg == g)
    return dict(
        fp_idx=fp_idx,
        K_d1=K_d1,
        K_d1_sq=np.ascontiguousarray(K_d1 * K_d1),
        K_m1=K_m1,
        K_bc=K_bc,
        K_bc_sq=np.ascontiguousarray(K_bc * K_bc),
        K_mbc=K_mbc,
        group=kg,
        mcls=km,
        src_col=np.asarray(k_src_col, dtype=np.int32),
        group_rows=k_group_rows,
        ood_rows=np.flatnonzero(kg == "OOD"),
    )


def _score_fresnel_kk(q: dict[str, Any], cache: dict[str, Any]) -> tuple[str | None, float]:
    """Score a Reststrahlen / specular-reflectance query against the causal Fresnel-KK bank."""
    if q["q_wn_min"] > 750.0:
        return None, 0.0
    if not cache.get("fresnel_kk_built", False):
        cache["fresnel_kk"] = _build_fresnel_kk_bank(
            cache["wn"], cache["BC"], cache["MBC"], cache["group"], cache["mcls"],
            cache["wn_min"], cache["fp_wn"], cache["t_norm"],
        )
        cache["fresnel_kk_built"] = True
    kb = cache.get("fresnel_kk")
    if kb is None:
        return None, 0.0
    fp_idx = kb["fp_idx"]
    K_d1, K_d1_sq, K_m1 = kb["K_d1"], kb["K_d1_sq"], kb["K_m1"]
    K_bc, K_bc_sq, K_mbc = kb["K_bc"], kb["K_bc_sq"], kb["K_mbc"]
    Q_d1, Q_m1 = q["Q_d1"], q["Q_m1"]
    Q_bc, Q_mbc = q["Q_bc"], q["Q_mbc"]

    n_kk = K_d1.shape[1]
    best_s = np.full(n_kk, -1.0, dtype=np.float64)
    best_r1 = np.zeros(n_kk, dtype=np.float64)
    best_si = np.zeros(n_kk, dtype=np.int32)
    for si in range(len(_FINE_SHIFTS)):
        q1 = Q_d1[si, fp_idx].astype(np.float64, copy=False)
        qm1 = Q_m1[si, fp_idx].astype(np.float64, copy=False)
        n1 = qm1 @ K_m1
        r1 = np.where(
            n1 >= 79.5,
            (q1 @ K_d1) / np.sqrt(np.maximum(((q1 * q1) @ K_m1) * (qm1 @ K_d1_sq), 1e-12)),
            -1.0,
        )
        qb = Q_bc[si, fp_idx].astype(np.float64, copy=False)
        qmb = Q_mbc[si, fp_idx].astype(np.float64, copy=False)
        nb = qmb @ K_mbc
        rb = np.where(
            nb >= 79.5,
            (qb @ K_bc) / np.sqrt(np.maximum(((qb * qb) @ K_mbc) * (qmb @ K_bc_sq), 1e-12)),
            -1.0,
        )
        comb = np.where((n1 >= 79.5) & (nb >= 79.5), 0.62 * r1 + 0.38 * rb, -1.0)
        better = comb > best_s
        best_s = np.where(better, comb, best_s)
        best_r1 = np.where(better, r1, best_r1)
        best_si = np.where(better, si, best_si)

    ood_rows = kb["ood_rows"]
    ood_kk = float(np.max(best_s[ood_rows])) if ood_rows.size else -1.0
    ranked: list[tuple[float, float, str, int]] = []
    for gn, r in kb["group_rows"].items():
        if r.size:
            j = int(r[int(np.argmax(best_s[r]))])
            ranked.append((float(best_s[j]), float(best_r1[j]), gn, j))
    ranked.sort(reverse=True)
    if not ranked:
        return None, 0.0
    valid_kk = [item for item in ranked[:6] if _check_group_physics(item[2], q, is_kk=True)[0]]
    if not valid_kk:
        return None, 0.0
    s1, r1_top, g1, j1 = valid_kk[0]
    s2 = valid_kk[1][0] if len(valid_kk) > 1 else 0.0
    if g1 in _MINERAL_ALL:
        return None, 0.0
    use_vim = not is_feature_off("vim_residual_ood")
    kk_pass = (
        s1 >= 0.74 and r1_top >= 0.62 and (s1 - s2) >= 0.055 and (s1 - ood_kk) >= 0.16 and (ranked[0][0] - s1) <= 0.08
    ) or (
        use_vim and (ranked[0][0] - s1) <= 0.06 and (
            (s1 >= 0.84 and r1_top >= 0.78 and (s1 - s2) >= 0.07 and (s1 - ood_kk) >= 0.06)
            or (s1 >= 0.65 and r1_top >= 0.56 and (s1 - s2) >= 0.08 and (s1 - ood_kk) >= 0.25)
        )
    )
    if kk_pass:
        # Full-spectrum residual check (combining KK fingerprint + source absorbance template)
        # prevents novel OOD spectra with unexplained peaks outside the fingerprint from bypassing Gate 3.
        si1 = int(best_si[j1])
        src_j = int(kb["src_col"][j1])
        kk_full = np.zeros(q["wn"].size, dtype=np.float32)
        kk_mfull = np.zeros(q["wn"].size, dtype=np.float32)
        kk_full[fp_idx] = K_bc[:, j1].astype(np.float32)
        kk_mfull[fp_idx] = K_mbc[:, j1].astype(np.float32)
        ex_bc = np.column_stack([kk_full, cache["BC"][:, src_j]])
        ex_mbc = np.column_stack([kk_mfull, cache["MBC"][:, src_j]])
        res_ok, max_res = _check_residual_veto(Q_bc[si1], Q_mbc[si1], ex_bc, ex_mbc, q["wn"], q["sigma"])
        if not res_ok:
            return None, 0.0
        conf_kk = float(np.clip(0.75 * s1 - 0.10 * max_res, 0.58, 0.88))
        if g1 == "olefin":
            return _classify_pe_pp(q, [str(kb["mcls"][j1])]), conf_kk
        return g1, conf_kk
    return None, 0.0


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
        group_rows=group_rows,
        ood_rows=ood_rows,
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

    elif group == "styrenic":
        ar700, obs700 = bmax(688.0, 712.0)
        ar756, obs756 = bmax(742.0, 770.0)
        has_ar = (ar_1500 >= 0.08) or (obs700 and ar700 >= 0.20 and ((not obs756) or ar756 >= 0.12 or ar_1600 >= 0.06))
        if not has_ar:
            return False, "styrenic_no_aromatic"
        am1_s, obs_am1s = _band_prom(wn, bc, valid, scale, 1620.0, 1685.0)
        am2_s, obs_am2s = _band_prom(wn, bc, valid, scale, 1510.0, 1575.0)
        if obs_am1s and obs_am2s and am1_s >= 0.55 and am2_s >= 0.50:
            return False, "styrenic_veto_amide"
        if not is_feature_off("peak_constellation"):
            loc966, obs_loc966 = local_band_peak_prom(wn, bc, valid, scale, 952.0, 980.0, 915.0, 1005.0)
            if obs_loc966 and loc966 >= 0.08 and (not obs_cn or cn_2240 < 0.03):
                return False, "styrenic_veto_butadiene_966"
        else:
            t966_thr = 0.24 if (not is_feature_off("spectral_entropy")) else 0.11
            if obs_966 and trans_966 >= t966_thr and (not obs_cn or cn_2240 < 0.03):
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
            has_organic = (obs_ch and ch_str >= 0.09) or (obs_oh and nh_oh >= 0.08 and ((not obs_ch) or ch_str >= (0.012 if pruned else 0.025)))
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
        if _is_ptfe_on_silicate(q):
            return False, "silicate_veto_ptfe"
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
            if b_lo_p < 0.14 and b_780_p < 0.14 and b_oh_p < 0.10 and co3_v3_s < 0.30:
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
        if not is_feature_off("ric_emsc") and obs_ch:
            # Aliphatic polymethylene CH2 doublet (2855 sym + 2920 asym) separates
            # synthetic polyamides (nylon) from alpha-peptides/proteins (4 DEV protein labs max 2855=0.02)
            ch2855, _ = bprom(2840.0, 2875.0)
            ch2920, _ = bprom(2900.0, 2945.0)
            if ch2855 >= 0.14 and ch2920 >= 0.28:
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


def _vim_residual_check(
    q_bc_shift: np.ndarray,
    q_mbc_shift: np.ndarray,
    lib_bc_cols: np.ndarray,
    lib_mbc_cols: np.ndarray,
    wn: np.ndarray,
    sigma: float,
    mask_silicate_substrate: bool = False,
) -> tuple[bool, float, float, float, int, int]:
    """Non-IR ViM (Wang et al. 2022) + D-KNN (Peng et al. 2026) + DD-SIMCA (Kucheryavskiy et al. 2024).

    Projects query onto the nonnegative cone of top-K class exemplars (K<=6) and evaluates:
      - Q_orth: ViM orthogonal positive residual energy ratio ||r_+||_2^2 / ||y||_2^2 on diagnostic region
      - D_loc:  D-KNN max localized 60 cm^-1 window positive residual norm / ||y||_2
      - Q_str:  DD-SIMCA noise-normalized structured residual rms(r_+) / max(sigma, 1e-4)
      - n_fg:   count of unexplained functional-group peaks (>= 1500 cm^-1, >= 0.38)
      - n_fp:   count of unexplained fingerprint peaks (< 1500 cm^-1, >= 0.30)
    Returns (passes_strict, max_res_pk, Q_orth, D_loc, n_fg, n_fp).
    """
    ov = (q_mbc_shift > 0.5) & (lib_mbc_cols[:, 0] > 0.5)
    if ov.sum() < 80:
        return True, 0.0, 0.0, 0.0, 0, 0
    good_c = np.all(lib_mbc_cols[ov] > 0.5, axis=0)
    A = (lib_bc_cols[ov][:, good_c] if np.any(good_c) else lib_bc_cols[ov][:, :1]).astype(np.float64)
    y = q_bc_shift[ov].astype(np.float64)
    w_ov = wn[ov]
    scale = float(np.max(y))
    if scale <= 1e-8:
        return False, 1.0, 1.0, 1.0, 1, 0

    An = A / np.maximum(np.linalg.norm(A, axis=0), 1e-9)
    coef, _ = nnls(An, y)
    yhat = An @ coef
    r_pos = np.maximum(0.0, y - yhat)
    pos_res = r_pos / scale

    diag = (w_ov >= 580.0) & (w_ov <= 2285.0)
    if mask_silicate_substrate:
        diag &= ~(((w_ov >= 970.0) & (w_ov <= 1065.0)) | ((w_ov >= 680.0) & (w_ov <= 815.0)))
    if not np.any(diag):
        return True, 0.0, 0.0, 0.0, 0, 0

    yd = y[diag]
    rd = r_pos[diag]
    yhd = yhat[diag]
    wd = w_ov[diag]
    res_diag = pos_res[diag]

    # ViM orthogonal positive residual energy fraction
    q_orth = float(np.dot(rd, rd) / max(float(np.dot(yd, yd)), 1e-12))
    # D-KNN localized 60 cm^-1 band positive residual energy ratio
    y_norm = max(float(np.linalg.norm(y)), 1e-9)
    d_loc = 0.0
    for c_wn in range(610, 2260, 30):
        wm = (wd >= c_wn - 30.0) & (wd <= c_wn + 30.0)
        if np.any(wm):
            val = float(np.linalg.norm(rd[wm])) / y_norm
            if float(np.max(yhd[wm])) >= 0.25 * scale:
                val *= 0.5
            if val > d_loc:
                d_loc = val
    # DD-SIMCA structured residual SNR (noise-normalized)
    q_str = float(np.sqrt(np.mean(rd * rd)) / max(sigma, 1e-4))

    min_h = max(0.30, 8.0 * sigma / scale)
    min_p = max(0.20, 6.0 * sigma / scale)
    pks, props = find_peaks(res_diag, height=min_h, prominence=min_p, distance=3)
    true_pks: list[int] = []
    true_proms: list[float] = []
    for k_i, pk in enumerate(pks):
        wp = float(wd[pk])
        near = (w_ov >= wp - 24.0) & (w_ov <= wp + 24.0)
        if np.any(near) and float(np.max(yhat[near])) >= 0.22 * scale:
            continue
        true_pks.append(int(pk))
        true_proms.append(float(props["prominences"][k_i]))

    max_res_pk = float(np.max([res_diag[pk] for pk in true_pks])) if true_pks else 0.0
    fg_pks = [pk for pk in true_pks if wd[pk] >= 1500.0 and res_diag[pk] >= 0.38]
    fp_pks = [pk for pk in true_pks if wd[pk] < 1500.0]
    very_strong = [pk for pk, pr in zip(true_pks, true_proms) if res_diag[pk] >= 0.54 and pr >= 0.34]

    # Strict DD-SIMCA + ViM + D-KNN pass (catches broad unexplained OOD bands too)
    broad_ood = (q_orth >= 0.42 and d_loc >= 0.45 and q_str >= 25.0)
    passes = not (fg_pks or very_strong or len(true_pks) >= 3 or broad_ood)
    return passes, max_res_pk, q_orth, d_loc, len(fg_pks), len(fp_pks)


def _snid_group_lap(cache: dict[str, Any], q_valid_mask: np.ndarray, group: str) -> float:
    """Astronomy SNID diagnostic-band energy overlap lap_diag (Blondin & Tonry 2007, ApJ).

    Measures what fraction of a group's full-range spectral energy (using wn_min <= 800 refs)
    falls inside the query's measured wavenumber window.
    """
    rows = cache["group_rows"].get(group)
    if rows is None or rows.size == 0:
        return 1.0
    full_rows = rows[cache["wn_min"][rows] <= 800.0]
    if full_rows.size == 0:
        return 1.0
    sub = full_rows[:64]
    bc = cache["BC"][:, sub]
    mbc = cache["MBC"][:, sub]
    e_ov = np.sum(np.abs(bc) * (mbc * q_valid_mask[:, None]), axis=0)
    e_tot = np.maximum(np.sum(np.abs(bc) * mbc, axis=0), 1e-12)
    return float(np.median(e_ov / e_tot))


def _cut_climb_rlap_gate(
    q: dict[str, Any],
    cache: dict[str, Any],
    out_g: str,
    top1: float,
    r1_0: float,
    rfp_0: float,
    margin: float,
    ood_margin: float,
    ent_winner: float,
    strict_inorg: bool,
    valid_ranked: list[tuple[float, float, str, list[int]]],
) -> str | None:
    """SNID lap_diag + Hierarchical Conformal Climbing (Mortier 2025/2026; Goren 2024) for truncated queries.

    Activates strictly when q_wn_min > 950 cm^-1 (e.g., portable/kit FTIR lacking <1254 cm^-1 fingerprint).
    Returns accepted label (possibly climbed to coarse 'mineral') or None to abstain.
    """
    q_wn_min = float(q["q_wn_min"])
    if q_wn_min <= 950.0:
        return out_g

    wn = q["wn"]
    bc = q["bc_clean"]
    val = q["valid_good"]
    sc = max(float(np.max(bc[val])) if np.any(val) else 0.0, 1e-12)
    q_m = val.astype(np.float64)

    ch_m, _ = _band_max(wn, bc, val, sc, 2820.0, 2980.0)
    oh_33, _ = _band_max(wn, bc, val, sc, 3180.0, 3500.0)
    c1420, _ = _band_prom(wn, bc, val, sc, 1380.0, 1480.0)

    # 1. Mineral hierarchical climbing: when <1050 cm^-1 is unmeasured, Si-O / S=O / M-O cannot be separated;
    #    inside 1254-3498 cm^-1 only carbonate nu3 (~1420) or structural/hydration O-H (~3200-3500) is observable.
    if out_g in _MINERAL_ALL:
        if not strict_inorg or ch_m >= 0.18:
            return None
        if out_g == "carbonate":
            if c1420 < 0.40 or top1 < 0.70 or ood_margin < 0.08:
                return None
            return "carbonate"
        if q_wn_min > 1050.0:
            h2o_1630, _ = _band_prom(wn, bc, val, sc, 1615.0, 1665.0)
            has_carb = c1420 >= 0.45
            has_hyd = (oh_33 >= 0.08) or (h2o_1630 >= 0.10)
            if top1 >= 0.70 and r1_0 >= 0.50 and ood_margin >= 0.08 and (has_carb or has_hyd):
                return "mineral"
            return None
        return out_g

    # 2. SNID diagnostic-band L1 energy overlap lap_diag (Blondin & Tonry 2007):
    #    abstain when <16% of diagnostic mass falls inside measured window
    #    (exception: silicone has sharp 1260 Si-CH3 + 2962 CH3 inside 1254-3498).
    lap_diag = _snid_group_lap(cache, q_m, out_g)
    if lap_diag < 0.16 and out_g != "silicone":
        return None

    # 3. Observable high-wavenumber diagnostic gates when <1050 cm^-1 fingerprint is cut off
    if q_wn_min > 1050.0:
        co_est, _ = _band_prom(wn, bc, val, sc, 1705.0, 1775.0)
        cn_22, _ = _band_prom(wn, bc, val, sc, 2215.0, 2265.0)
        ar_3050, _ = _band_prom(wn, bc, val, sc, 3005.0, 3100.0)
        ar_1492, _ = _band_prom(wn, bc, val, sc, 1480.0, 1506.0)
        ar_1600, _ = _band_prom(wn, bc, val, sc, 1588.0, 1615.0)
        cc_1650, _ = _band_prom(wn, bc, val, sc, 1625.0, 1675.0)

        # General truncated-window floor (blocks IR-inactive OOD & low-SNR artifacts)
        if top1 < 0.71 or r1_0 < 0.54 or ood_margin < 0.08 or ent_winner < 0.66:
            return None

        if out_g == "styrenic":
            # Polystyrene has aromatic C-H (3005-3100) + ring 1492/1600 and NO strong alkene C=C (1650, SBR)
            if ar_3050 < 0.05 or ar_1492 < 0.14 or ar_1600 < 0.04 or ch_m < 0.15:
                return None
            if cc_1650 >= 0.35:
                return None
            # Guard PS vs SBR when 966 is absent: require aromatic ring dominance or nitrile (ABS) or margin
            diene_sc = next((e[0] for e in valid_ranked[1:] if e[2] == "diene"), 0.0)
            if cn_22 < 0.04 and ar_3050 < 0.16 and (valid_ranked[0][0] - diene_sc) < 0.035:
                return None
            if top1 < 0.73 or ood_margin < 0.09:
                return None

        elif out_g == "olefin":
            # Without 720/966/1240, veto ester carbonyl (EVA) & alkene C=C (diene)
            if co_est >= 0.10 or cc_1650 >= 0.12 or ch_m < 0.40:
                return None
            if top1 < 0.73 or r1_0 < 0.58 or ent_winner < 0.70 or margin < 0.03 or ood_margin < 0.09:
                return None

        elif out_g == "vinylester":
            # PVAc/EVA has ester C=O + clean low O-H (vetoes oxidized/hydrated cellulose)
            if co_est < 0.20 or oh_33 >= 0.15 or top1 < 0.72 or ood_margin < 0.10:
                return None
            if ch_m < 0.15 and top1 < 0.80:
                return None

        elif out_g == "cellulose":
            # Pyranose 1030-1160 unmeasured -> require high score + CH stretch + separation from oxidized olefin
            if ch_m < 0.20 or top1 < 0.80 or ood_margin < 0.12 or ent_winner < 0.76:
                return None
            if co_est >= 0.50 and ch_m > 0.65:
                return None

        elif out_g == "pan":
            if cn_22 < 0.35 or (cn_22 / max(ch_m, 0.05)) < 0.45:
                return None

        elif out_g == "diene":
            # Without 966/910/730, accept only high-confidence NBR/SBR/rubber with clean low OH and nitrile or vinyl/aromatic C-H
            if top1 < 0.80 or oh_33 >= 0.08 or ood_margin < 0.08:
                return None
            if ar_3050 < 0.06 and cn_22 < 0.10:
                return None

        elif out_g in ("pvc", "pvoh"):
            if top1 < 0.80 or r1_0 < 0.68 or ood_margin < 0.14 or margin < 0.05 or cn_22 >= 0.06:
                return None

        elif out_g == "polyamide":
            am1_p, _ = _band_prom(wn, bc, val, sc, 1620.0, 1680.0)
            am2_p, _ = _band_prom(wn, bc, val, sc, 1515.0, 1575.0)
            if am1_p < 0.18 or am2_p < 0.12 or top1 < 0.71 or ood_margin < 0.08:
                return None

        elif out_g == "acrylic":
            # Without 1150 C-O-C, PMMA/acrylic needs ester C=O + strong score to avoid polyester confusion
            if co_est < 0.30 or top1 < 0.78 or margin < 0.04 or ood_margin < 0.12:
                return None

        elif out_g == "silicone":
            si1260, _ = _band_prom(wn, bc, val, sc, 1252.0, 1278.0)
            if si1260 < 0.12 or ch_m < 0.18 or top1 < 0.72 or ood_margin < 0.10:
                return None

        elif out_g == "pc":
            c1770, _ = _band_prom(wn, bc, val, sc, 1748.0, 1792.0)
            if c1770 < 0.18 or top1 < 0.72 or ood_margin < 0.10:
                return None

    return out_g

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




# ---------------------------------------------------------------------------
# Main Engine Entry Point (Arena Engine Contract)
# ---------------------------------------------------------------------------

def _spectral_entropy_sim(
    q_vec: np.ndarray,
    l_mat: np.ndarray,
    ov_mask: np.ndarray,
) -> np.ndarray:
    """Mass-spec Spectral Entropy Similarity (Li et al. 2021, Nature Methods) on active bins.

    Uses the exact Li et al. (2021) adaptive entropy exponent:
      w = 1.0 if H(I) >= 3.0 else 0.25 + 0.25 * H(I)
    over active mutual-overlap bins (>=2.5% of max, Renner et al. 2017).
    Avoids L2 quadratic peak dominance without inflating mismatch floors.
    """
    q = np.where(ov_mask, np.maximum(q_vec[:, None], 0.0), 0.0)
    l = np.where(ov_mask, np.maximum(l_mat, 0.0), 0.0)
    qm = np.maximum(np.max(q, axis=0, keepdims=True), 1e-12)
    lm = np.maximum(np.max(l, axis=0, keepdims=True), 1e-12)
    active = ((q >= 0.025 * qm) | (l >= 0.025 * lm)) & ov_mask
    q_a = np.where(active, q, 0.0)
    l_a = np.where(active, l, 0.0)
    qs0 = np.sum(q_a, axis=0, keepdims=True)
    ls0 = np.sum(l_a, axis=0, keepdims=True)
    ok = (qs0[0] > 1e-12) & (ls0[0] > 1e-12) & (np.sum(active, axis=0) >= 8)

    p0 = q_a / np.maximum(qs0, 1e-12)
    r0 = l_a / np.maximum(ls0, 1e-12)
    hp0 = -np.sum(np.where(p0 > 1e-12, p0 * np.log(np.maximum(p0, 1e-12)), 0.0), axis=0, keepdims=True)
    hr0 = -np.sum(np.where(r0 > 1e-12, r0 * np.log(np.maximum(r0, 1e-12)), 0.0), axis=0, keepdims=True)
    wq = np.where(hp0 < 3.0, 0.25 + 0.25 * hp0, 1.0)
    wl = np.where(hr0 < 3.0, 0.25 + 0.25 * hr0, 1.0)

    qp = np.where(active & (q_a > 0.0), np.power(np.maximum(q_a, 1e-12), wq), 0.0)
    lp = np.where(active & (l_a > 0.0), np.power(np.maximum(l_a, 1e-12), wl), 0.0)
    p_dist = qp / np.maximum(np.sum(qp, axis=0, keepdims=True), 1e-12)
    r_dist = lp / np.maximum(np.sum(lp, axis=0, keepdims=True), 1e-12)
    m_dist = 0.5 * (p_dist + r_dist)

    hp = -np.sum(np.where(p_dist > 1e-12, p_dist * np.log(np.maximum(p_dist, 1e-12)), 0.0), axis=0)
    hr = -np.sum(np.where(r_dist > 1e-12, r_dist * np.log(np.maximum(r_dist, 1e-12)), 0.0), axis=0)
    hm = -np.sum(np.where(m_dist > 1e-12, m_dist * np.log(np.maximum(m_dist, 1e-12)), 0.0), axis=0)
    jsd = np.maximum(0.0, 2.0 * hm - hp - hr)
    return np.where(ok, np.clip(1.0 - jsd / np.log(4.0), 0.0, 1.0), 0.0)


def _identify_from_query(
    q: dict[str, Any],
    cache: dict[str, Any],
) -> tuple[str | None, float]:
    """Run dual-view shift-tolerant retrieval + Axiom physics gates on a prepared query."""
    ir_ok, _ = _check_ir_activity(q)
    if not ir_ok:
        return None, 0.0

    pruned = not is_feature_off("prune_single_lab_rules")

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

    use_ent = not is_feature_off("spectral_entropy")
    best_ent = np.zeros(cand_idx.size, dtype=np.float64)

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

    # Multi-lab verified PTFE-on-silicate doublet physics (3 DEV labs: gicquel, primpke, kozloski)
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

    # Saturated PTFE 5-mode CF2 constellation (rock 503 + bend 554 + wag 639 + sym/asym CF2 1152/1208, zero C-H/C=O/O-H/Si-O)
    use_pc = not is_feature_off("peak_constellation")
    bc_q = q["bc_clean"]; val_q = q["valid_good"]; sc_q0 = float(np.max(bc_q[val_q]))
    if use_pc and sc_q0 > 1e-8 and q["q_wn_min"] <= 520.0 and best_ood < 0.72:
        b498, o498 = _band_max(q["wn"], bc_q, val_q, sc_q0, 485.0, 520.0)
        b552, o552 = _band_max(q["wn"], bc_q, val_q, sc_q0, 535.0, 570.0)
        b640, o640 = _band_max(q["wn"], bc_q, val_q, sc_q0, 620.0, 660.0)
        b1150, o1150 = _band_max(q["wn"], bc_q, val_q, sc_q0, 1130.0, 1175.0)
        b1205, o1205 = _band_max(q["wn"], bc_q, val_q, sc_q0, 1185.0, 1235.0)
        ch_f, _ = _band_max(q["wn"], bc_q, val_q, sc_q0, 2820.0, 3000.0)
        co_f, _ = _band_max(q["wn"], bc_q, val_q, sc_q0, 1660.0, 1780.0)
        oh_f, _ = _band_max(q["wn"], bc_q, val_q, sc_q0, 3150.0, 3550.0)
        sio_f, _ = _band_max(q["wn"], bc_q, val_q, sc_q0, 940.0, 1085.0)
        if (
            o498 and o552 and o640 and o1150 and o1205
            and b498 >= 0.40 and b552 >= 0.40 and b640 >= 0.40
            and b1150 >= 0.65 and b1205 >= 0.65
            and ch_f < 0.15 and co_f < 0.15 and oh_f < 0.15 and sio_f < 0.25
        ):
            return "fluoro", 0.84
    if use_pc and sc_q0 > 1e-8 and q["q_wn_min"] <= 660.0 and best_ood < 0.68:
        b1122_r, o1_r = _band_max(q["wn"], bc_q, val_q, sc_q0, 1108.0, 1136.0)
        b1302_r, o2_r = _band_max(q["wn"], bc_q, val_q, sc_q0, 1288.0, 1318.0)
        b672_r, o3_r = _band_max(q["wn"], bc_q, val_q, sc_q0, 650.0, 690.0)
        mid_rf = val_q & (q["wn"] >= 1155.0) & (q["wn"] <= 1255.0)
        dip_r = float(np.min(bc_q[mid_rf]) / sc_q0) if np.any(mid_rf) else 1.0
        lo_rf = val_q & (q["wn"] >= 760.0) & (q["wn"] <= 1060.0)
        hi_rf = val_q & (q["wn"] >= 1370.0) & (q["wn"] <= 3450.0)
        lo_max_r = float(np.max(bc_q[lo_rf]) / sc_q0) if np.any(lo_rf) else 0.0
        hi_max_r = float(np.max(bc_q[hi_rf]) / sc_q0) if np.any(hi_rf) else 0.0
        if (
            o1_r and o2_r and o3_r
            and b1122_r >= 0.70 and b1302_r >= 0.55 and dip_r < 0.45 and b672_r >= 0.35
            and lo_max_r < 0.12 and hi_max_r < 0.12
        ):
            return "fluoro", 0.82

    # Thick-crystal inorganic carbonate & crystalline PE overtone triads (unit-tested optical physics)
    if sc_q0 > 1e-8 and best_ood < 0.65:
        c2514, o2514 = _band_max(q["wn"], bc_q, val_q, sc_q0, 2490.0, 2540.0)
        c1794, o1794 = _band_max(q["wn"], bc_q, val_q, sc_q0, 1775.0, 1815.0)
        c870, o870 = _band_max(q["wn"], bc_q, val_q, sc_q0, 850.0, 895.0)
        c_est, _ = _band_max(q["wn"], bc_q, val_q, sc_q0, 1705.0, 1755.0)
        c_co, _ = _band_max(q["wn"], bc_q, val_q, sc_q0, 1080.0, 1300.0)
        c_oh, _ = _band_max(q["wn"], bc_q, val_q, sc_q0, 3150.0, 3550.0)
        if o2514 and o1794 and o870 and c2514 >= 0.40 and c1794 >= 0.50 and c870 >= 0.20 and c_co < 0.25 and c_oh < 0.15 and c1794 > c_est:
            return "carbonate", 0.80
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
        if use_pc and q["q_wn_min"] <= 700.0:
            b720_c, o720_c = _band_max(q["wn"], bc_q, val_q, sc_q0, 708.0, 742.0)
            b1465_c, o1465_c = _band_max(q["wn"], bc_q, val_q, sc_q0, 1430.0, 1495.0)
            b1368_c, o1368_c = _band_max(q["wn"], bc_q, val_q, sc_q0, 1345.0, 1385.0)
            co_c, _ = _band_max(q["wn"], bc_q, val_q, sc_q0, 1680.0, 1780.0)
            ch_c, _ = _band_max(q["wn"], bc_q, val_q, sc_q0, 2820.0, 2990.0)
            sio_c, _ = _band_max(q["wn"], bc_q, val_q, sc_q0, 940.0, 1140.0)
            if (
                o720_c and o1465_c and o1368_c and o2022_pe and o1896_pe
                and b720_c >= 0.70 and b1465_c >= 0.45 and b1368_c >= 0.35
                and b2022_pe >= 0.25 and b1896_pe >= 0.10
                and sio_c < 0.22 and co_c < 0.10 and ch_c < 0.25
            ):
                return "olefin/polyethylene", 0.80
    if use_pc and sc_q0 > 1e-8 and q["q_wn_min"] <= 640.0 and best_ood < 0.68:
        # Reststrahlen specular polycarbonate optical constellation (1270 C-O + 655 ring def + aromatic, quiet mid/C=O dip)
        b1270_pc, o1270_pc = _band_max(q["wn"], bc_q, val_q, sc_q0, 1252.0, 1288.0)
        b655_pc, o655_pc = _band_max(q["wn"], bc_q, val_q, sc_q0, 615.0, 695.0)
        qmid_pc, _ = _band_max(q["wn"], bc_q, val_q, sc_q0, 820.0, 1160.0)
        qhi_pc, _ = _band_max(q["wn"], bc_q, val_q, sc_q0, 1650.0, 2700.0)
        b3070_pc, _ = _band_max(q["wn"], bc_q, val_q, sc_q0, 3045.0, 3095.0)
        b1515_pc, _ = _band_max(q["wn"], bc_q, val_q, sc_q0, 1500.0, 1528.0)
        if (
            o1270_pc and o655_pc
            and b1270_pc >= 0.55 and b655_pc >= 0.55
            and qmid_pc < 0.12 and qhi_pc < 0.12
            and (b3070_pc >= 0.04 or b1515_pc >= 0.04)
        ):
            return "pc", 0.80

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

    if use_ent:
        # Lazy Li et al. (2021) active-band spectral entropy on only the top candidate groups + top OOD refs.
        # Mathematically identical to full-shortlist evaluation for reranking/gating, at <2 ms overhead.
        ent_cols_set: set[int] = set()
        for item in valid_ranked[:4]:
            for p_col in item[3][:5]:
                ent_cols_set.add(int(p_col))
        ood_pos = np.flatnonzero(c_is_ood)
        if ood_pos.size:
            top_ood_pos = ood_pos[np.argsort(best_score[ood_pos])[-5:]]
            for p_col in top_ood_pos:
                ent_cols_set.add(int(p_col))
        if ent_cols_set:
            ent_cols = np.array(sorted(ent_cols_set), dtype=np.int32)
            fp_mask_col = fp_wn[:, None]
            for si in range(n_sh):
                sub = ent_cols[(best_shift[ent_cols] == si) & (best_score[ent_cols] > 0.0)]
                if sub.size == 0:
                    continue
                qb_s = Q_bc[si].astype(np.float64)
                ov_s = (Q_mbc[si][:, None] > 0.5) & (c_mbc_64[:, sub] > 0.5)
                l_s = c_bc_64[:, sub]
                se_full = _spectral_entropy_sim(qb_s, l_s, ov_s)
                ov_fp_s = ov_s & fp_mask_col
                has_fp = np.sum(ov_fp_s, axis=0) >= 60
                se_fp = np.where(has_fp, _spectral_entropy_sim(qb_s, l_s, ov_fp_s), se_full)
                best_ent[sub] = 0.55 * se_full + 0.45 * se_fp

    ood_ent = float(np.max(best_ent[c_is_ood])) if (use_ent and np.any(c_is_ood)) else 0.0
    if use_ent and len(valid_ranked) >= 2:
        # Close-rival Li et al. (2021) spectral-entropy reranking (non-inflating: preserves raw scores & OOD margins)
        ent0 = max((float(best_ent[p]) for p in valid_ranked[0][3][:5]), default=0.0)
        best_swap = 0
        best_ent_cand = ent0
        for k in range(1, min(4, len(valid_ranked))):
            if valid_ranked[0][0] - valid_ranked[k][0] <= 0.035 and valid_ranked[k][1] >= 0.72:
                ent_k = max((float(best_ent[p]) for p in valid_ranked[k][3][:5]), default=0.0)
                if ent_k >= best_ent_cand + 0.025 and ent_k >= 0.82 and (valid_ranked[k][1] - best_ood) >= 0.10:
                    best_swap = k
                    best_ent_cand = ent_k
        if best_swap > 0:
            valid_ranked[0], valid_ranked[best_swap] = valid_ranked[best_swap], valid_ranked[0]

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
    ent_winner = max((float(best_ent[p]) for p in pos_list[:5]), default=0.0) if use_ent else 1.0
    ent_rival = (
        max((float(best_ent[p]) for p in valid_ranked[1][3][:5]), default=0.0)
        if (use_ent and len(valid_ranked) > 1)
        else 0.0
    )
    p0 = pos_list[0]

    if use_ent and g not in _MINERAL_ALL:
        if q["q_wn_min"] <= 850.0 and ent_winner < 0.62:
            pc_ok_floor = False
            if use_pc and top1 >= 0.72 and (top1 - best_ood) >= 0.18:
                cf1_fl, _, _, _, ufp_fl = _get_pc(p0)
                pc_ok_floor = (cf1_fl >= 0.60 and ufp_fl <= 0.05)
            if not pc_ok_floor:
                return None, 0.0
        if ood_ent > ent_winner + 0.05 and best_ood > top1 - 0.12:
            pc_ok_ent = False
            if use_pc and top1 >= 0.67 and (top1 - best_ood) >= 0.10:
                cf1_e, _, _, _, ufp_e = _get_pc(p0)
                pc_ok_ent = (cf1_e >= 0.55 and ufp_e <= 0.05) or (cf1_e >= 0.35 and ufp_e <= 0.02 and float(best_rfp[p0]) >= 0.70)
            if not pc_ok_ent:
                return None, 0.0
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
        if (not olefin_ch_ok) and (top1 < min_top1 or rfp_0 < min_rfp or rb_0 < min_rb or r1_0 < min_r1):
            return None, 0.0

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
        ent_resolved = (
            use_ent
            and ent_winner >= 0.85
            and (ent_winner - ent_rival) >= 0.020
            and top1 >= 0.74
            and ood_margin >= 0.13
            and margin >= -0.015
        )
        pc_resolved = False
        if use_pc and (not is_prot_pa_pair) and (not ent_resolved) and rival_gscore > 0.62 and margin < min_margin:
            _riv_entry = (_eff_rivals[0] if (mineral_swapped_by_pc and _eff_rivals) else (valid_ranked[1] if len(valid_ranked) >= 2 else None))
            if top1 >= 0.74 and ood_margin >= 0.09 and _riv_entry is not None:
                cf1_w, _, _, _, ufp_w = _get_pc(p0)
                cf1_r, _, _, _, _ = _get_pc(_riv_entry[3][0])
                pc_resolved = (cf1_w >= 0.40 and (cf1_w - cf1_r) >= 0.20 and ufp_w <= 0.12)
        if not is_prot_pa_pair and not ent_resolved and not pc_resolved and rival_gscore > 0.62 and margin < min_margin:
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
                        and ent_winner >= 0.85 and q_orth < 0.40 and d_loc < 0.32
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
                if not (poly_relief or minor_add_ok or pc_weather_ok):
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

    if not is_feature_off("cut_climb_rlap") and q["q_wn_min"] > 950.0:
        strict_inorg_cut = _is_strict_inorganic_mineral(q)[0] if (out_g in _MINERAL_ALL) else False
        climbed = _cut_climb_rlap_gate(
            q, cache, out_g, top1, r1_0, rfp_0, margin, ood_margin, ent_winner, strict_inorg_cut, valid_ranked
        )
        if climbed is None:
            return None, 0.0
        out_g = climbed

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
            return _score_fresnel_kk(q, cache)
    return None, 0.0


def identify_v5(wn: np.ndarray, y: np.ndarray, lib) -> tuple[str | None, float]:
    """Identify FTIR spectrum using Dual-View Shift-Tolerant Library + Axiom Physics Veto."""
    cache = _get_cache(lib)
    q = _prepare_query(wn, y, cache)
    if q is None:
        return None, 0.0
    return _identify_v5_with_prepared(q, cache)
