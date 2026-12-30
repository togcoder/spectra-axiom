"""Pure-NumPy cross-domain scoring kernels for FTIR identification (zero SciPy on hot path).

Implements clean-room, open-equation adaptations across spectroscopy and non-IR domains:
  - Causal Fresnel Kramers-Kronig specular-reflectance modeling (ric_emsc)
  - Vision ViM orthogonal subspace + D-KNN localized band + DD-SIMCA structured residual OOD (vim_residual_ood)
  - Astronomy SNID L1 lap_diag + hierarchical selective conformal climbing (cut_climb_rlap)
  - Audio fingerprinting 1D peak-pair constellation matching (Wang 2003 / audfprint; peak_constellation)
"""
from __future__ import annotations

from typing import Any

import numpy as np
from spectra_axiom._fast_dsp import find_peaks, hilbert, nnls, savgol_filter
from spectra_axiom.library import is_feature_off
from spectra_axiom.opus_io import arpls_baseline

_FINE_SHIFTS: tuple[float, ...] = (-6.0, -3.0, 0.0, 3.0, 6.0)
_SG1_WIN: int = 9
_SG1_POLY: int = 3
_MINERAL_SUBGROUPS: frozenset[str] = frozenset({"silicate", "carbonate", "sulfate", "oxide"})
_MINERAL_ALL: frozenset[str] = _MINERAL_SUBGROUPS | frozenset({"mineral"})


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




def ligo_subband_sym_consistency(
    q_vec: np.ndarray,
    r_vec: np.ndarray,
    mask: np.ndarray,
    p_bins: int = 6,
) -> tuple[float, float, float]:
    """Symmetric LIGO/PyCBC equal-energy sub-band consistency (Allen 2005, Phys. Rev. D 71:062001).

    Partitions squared signal energy into p_bins contiguous equal-energy bins in BOTH
    directions:
      - Forward (template -> query): catches template vibrational bands missing in query.
      - Reverse (query -> template): catches unexplained query bands absent from template.

    Returns (chi2_sym, rw_sym, min_bin_cos_sym) where:
      chi2_sym = max(chi2_fwd, chi2_rev),
      rw_sym   = min(rw_fwd, rw_rev) with rw = rho * [0.5 * (1 + chi2^3)]^(-1/6) for chi2 > 1.
    Clean-room pure-NumPy implementation.
    """
    idx = np.flatnonzero(mask)
    if idx.size < p_bins * 4:
        return 0.0, 1.0, 1.0
    q_u = q_vec[idx].astype(np.float64, copy=False)
    r_u = r_vec[idx].astype(np.float64, copy=False)
    nq = float(np.linalg.norm(q_u))
    nr = float(np.linalg.norm(r_u))
    if nq < 1e-12 or nr < 1e-12:
        return 10.0, 0.0, 0.0
    q_u = q_u / nq
    r_u = r_u / nr
    rho = float(np.dot(q_u, r_u))
    if rho <= 1e-6:
        return 10.0, max(0.0, rho), 0.0

    q_grid = np.linspace(0.0, 1.0, p_bins + 1)

    def _one_dir(part: np.ndarray, other: np.ndarray) -> tuple[float, float, float]:
        cum = np.cumsum(part * part)
        edges = np.searchsorted(cum, q_grid)
        edges[0] = 0
        edges[-1] = idx.size
        br = np.zeros(p_bins, dtype=np.float64)
        min_bc = 1.0
        for b in range(p_bins):
            a = int(edges[b])
            e = int(edges[b + 1])
            if e <= a:
                min_bc = min(min_bc, 0.0)
                continue
            pa = part[a:e]
            oa = other[a:e]
            d = float(np.dot(pa, oa))
            br[b] = d
            den = float(np.linalg.norm(pa) * np.linalg.norm(oa))
            bc = d / max(den, 1e-12)
            if bc < min_bc:
                min_bc = bc
        exp_b = rho / p_bins
        chi2 = float((p_bins / (p_bins - 1)) * np.sum((br - exp_b) ** 2) / max(exp_b * exp_b, 1e-4))
        rw = rho if chi2 <= 1.0 else rho * ((0.5 * (1.0 + chi2 ** 3)) ** (-1.0 / 6.0))
        return chi2, float(rw), float(min_bc)

    c_f, rw_f, mb_f = _one_dir(r_u, q_u)
    c_r, rw_r, mb_r = _one_dir(q_u, r_u)
    return max(c_f, c_r), min(rw_f, rw_r), min(mb_f, mb_r)


def ligo_best_top_k_consistency(
    Q_d1: np.ndarray,
    Q_m1: np.ndarray,
    Q_bc: np.ndarray,
    Q_mbc: np.ndarray,
    c_d1: np.ndarray,
    c_m1: np.ndarray,
    c_bc: np.ndarray,
    c_mbc: np.ndarray,
    best_shift: np.ndarray,
    pos_list: list[int],
    w_atr_to_tr: np.ndarray,
    w_tr_to_atr: np.ndarray,
    use_ric: bool = True,
    k_max: int = 3,
    p_bins: int = 6,
) -> tuple[float, float, float, float]:
    """Compute best symmetric LIGO reweighted consistency across top-k exemplars of winning class.

    Returns (best_rw_d1, best_chi2_d1, best_rw_bc, best_chi2_bc).
    """
    best_rw1 = -1.0
    best_c1 = 10.0
    best_rw0 = -1.0
    best_c0 = 10.0
    ric_weights = (None, w_atr_to_tr, w_tr_to_atr) if use_ric else (None,)
    for p_col in pos_list[:k_max]:
        si = int(best_shift[p_col])
        m1 = (Q_m1[si] > 0.5) & (c_m1[:, p_col] > 0.5)
        c1, rw1, _ = ligo_subband_sym_consistency(Q_d1[si], c_d1[:, p_col], m1, p_bins=p_bins)
        if rw1 > best_rw1:
            best_rw1 = rw1
            best_c1 = c1

        m0 = (Q_mbc[si] > 0.5) & (c_mbc[:, p_col] > 0.5)
        qb_raw = Q_bc[si]
        rb_col = c_bc[:, p_col]
        for w_r in ric_weights:
            qb_v = qb_raw if w_r is None else (qb_raw * w_r)
            c0, rw0, _ = ligo_subband_sym_consistency(qb_v, rb_col, m0, p_bins=p_bins)
            if rw0 > best_rw0:
                best_rw0 = rw0
                best_c0 = c0
    return best_rw1, best_c1, best_rw0, best_c0




def cohort_znorm_score(
    win_score: float,
    rival_scores: list[float],
    top_k: int = 10,
    min_std: float = 0.025,
) -> float:
    """Query-side Adaptive Cohort Z-Norm (Thienpondt et al. 2020/2021; Swart & Brummer 2017).

    Measures how many cohort standard deviations the winning group sits above the top-k
    non-matching rival groups (including physics-vetoed rivals).
    """
    if len(rival_scores) < 3:
        return 5.0
    coh = np.asarray(sorted(rival_scores, reverse=True)[:top_k], dtype=np.float64)
    mu = float(np.mean(coh))
    sd = max(float(np.std(coh)), min_std)
    return float((win_score - mu) / sd)




def compute_class_tnorm_stats(cache: dict[str, Any], max_per_grp: int = 12) -> dict[str, tuple[float, float]]:
    """Precompute class-side T-norm impostor cohort (mu_t, sd_t) per non-OOD group.

    Clean-room pure-NumPy Adaptive S-Norm T-norm (Thienpondt et al. 2020/2021):
    evaluates pairwise cross-class similarity on the exact dual-view + fingerprint
    scoring metric (0.35*r1 + 0.25*rb + 0.22*rf1 + 0.18*rfb) across up to max_per_grp
    full-range exemplars per class, taking the top-30 non-matching impostor cohort.
    Cached lazily on `cache["asnorm_tnorm"]` (~15 ms once per library).
    """
    cached = cache.get("asnorm_tnorm")
    if cached is not None:
        return cached
    D1, BC = cache["D1"], cache["BC"]
    fp_idx = np.flatnonzero(cache["fp_wn"])
    wn_min = cache["wn_min"]
    group_rows = cache["group_rows"]
    rep_cols: list[int] = []
    rep_grps: list[str] = []
    for g, rows in group_rows.items():
        if rows.size == 0:
            continue
        full = rows[wn_min[rows] <= 800.0]
        use = full if full.size >= 3 else rows
        if use.size > max_per_grp:
            use = use[np.linspace(0, use.size - 1, max_per_grp, dtype=int)]
        rep_cols.extend(int(c) for c in use)
        rep_grps.extend([g] * int(use.size))
    if len(rep_cols) < 10:
        cache["asnorm_tnorm"] = {}
        return {}
    rc = np.asarray(rep_cols, dtype=np.int32)
    rg = np.asarray(rep_grps, dtype=object)

    def _unit(M: np.ndarray) -> np.ndarray:
        A = M.astype(np.float64)
        return A / np.maximum(np.linalg.norm(A, axis=0, keepdims=True), 1e-9)

    A1 = _unit(D1[:, rc])
    AB = _unit(BC[:, rc])
    S = 0.35 * (A1.T @ A1) + 0.25 * (AB.T @ AB)
    if fp_idx.size >= 60:
        AF1 = _unit(D1[fp_idx][:, rc])
        AFB = _unit(BC[fp_idx][:, rc])
        S = S + 0.22 * (AF1.T @ AF1) + 0.18 * (AFB.T @ AFB)
    else:
        S = S / 0.60

    stats: dict[str, tuple[float, float]] = {}
    min_list = list(_MINERAL_ALL)
    for g in group_rows.keys():
        in_g = np.flatnonzero(rg == g)
        if in_g.size == 0:
            continue
        if g in _MINERAL_ALL:
            out_g = np.flatnonzero(~np.isin(rg, min_list))
        else:
            out_g = np.flatnonzero(rg != g)
        if out_g.size < 5:
            continue
        imp = np.max(S[np.ix_(out_g, in_g)], axis=1)
        top_imp = np.sort(imp)[-min(30, imp.size):]
        stats[g] = (float(np.mean(top_imp)), max(float(np.std(top_imp)), 0.03))
    cache["asnorm_tnorm"] = stats
    return stats


def shift_tolerant_pos_residual_fp(
    wn: np.ndarray,
    Q_bc: np.ndarray,
    Q_mbc: np.ndarray,
    c_bc: np.ndarray,
    c_mbc: np.ndarray,
    best_shift: np.ndarray,
    pos_list: list[int],
    w_atr_to_tr: np.ndarray,
    w_tr_to_atr: np.ndarray,
    use_ric: bool = True,
    k_max: int = 5,
    dil_bins: int = 3,
) -> tuple[float, float]:
    """Shift-tolerant unexplained positive residual energy (PXRD/Raman peak accountability).

    Computes the minimum normalized L2 positive residual ||max(q_u - alpha * dilate(r_u), 0)||_2
    across the winning class's top-k matched exemplars and Harrick RIC views, returning
    (best_pos_res_full, best_pos_res_fp) where fp restricts to wavenumber <= 1800 cm^-1.
    """
    best_full = 1.0
    best_fp = 1.0
    ric_weights = (None, w_atr_to_tr, w_tr_to_atr) if use_ric else (None,)
    shifts = tuple(range(-dil_bins, dil_bins + 1))
    for p_col in pos_list[:k_max]:
        si = int(best_shift[p_col])
        m0 = (Q_mbc[si] > 0.5) & (c_mbc[:, p_col] > 0.5)
        idx0 = np.flatnonzero(m0)
        if idx0.size < 40:
            continue
        rb = c_bc[idx0, p_col].astype(np.float64)
        nr = float(np.linalg.norm(rb))
        if nr < 1e-9:
            continue
        ru = rb / nr
        ru_dil = np.maximum.reduce([np.roll(ru, d) for d in shifts])
        if dil_bins > 0 and idx0.size > 2 * dil_bins:
            ru_dil[:dil_bins] = np.maximum(ru[:dil_bins], ru[min(dil_bins, idx0.size - 1)])
            ru_dil[-dil_bins:] = np.maximum(ru[-dil_bins:], ru[max(0, idx0.size - 1 - dil_bins)])
        fp_m = wn[idx0] <= 1800.0
        has_fp = bool(np.any(fp_m))
        qb_raw = Q_bc[si, idx0]
        for w_r in ric_weights:
            qv = qb_raw.astype(np.float64) if w_r is None else (qb_raw * w_r[idx0]).astype(np.float64)
            nq = float(np.linalg.norm(qv))
            if nq < 1e-9:
                continue
            qu = qv / nq
            alpha = max(0.0, float(np.dot(qu, ru)))
            pos_d = np.maximum(qu - alpha * ru_dil, 0.0)
            pr = float(np.linalg.norm(pos_d))
            if pr < best_full:
                best_full = pr
            if has_fp:
                nq_fp = float(np.linalg.norm(qu[fp_m]))
                if nq_fp > 1e-6:
                    pr_fp = float(np.linalg.norm(pos_d[fp_m]) / nq_fp)
                    if pr_fp < best_fp:
                        best_fp = pr_fp
    return best_full, best_fp




def local_subspace_svd_residuals(
    Q_d1: np.ndarray,
    Q_m1: np.ndarray,
    Q_bc: np.ndarray,
    Q_mbc: np.ndarray,
    c_d1: np.ndarray,
    c_m1: np.ndarray,
    c_bc: np.ndarray,
    c_mbc: np.ndarray,
    best_shift: np.ndarray,
    pos_list: list[int],
    w_atr_to_tr: np.ndarray,
    w_tr_to_atr: np.ndarray,
    use_ric: bool = True,
    k_max: int = 5,
) -> tuple[float, float]:
    """Dual-view local class-subspace SVD reconstruction residuals (Kim & Yoon 2026).

    Projects the query onto the orthonormal SVD subspace spanned by the winning class's
    top-k matched exemplars in both absorbance (BC -> sub0) and 1st-derivative (D1 -> sub1)
    spaces, taking the minimum norm-normalized residual ||q_u - U U^T q_u||_2 across the
    Harrick RIC optical views.
    """
    cols = pos_list[:k_max]
    if not cols:
        return 1.0, 1.0
    ric_weights = (None, w_atr_to_tr, w_tr_to_atr) if use_ric else (None,)
    si0 = int(best_shift[cols[0]])

    def _view_res(Q_arr: np.ndarray, Q_msk: np.ndarray, C_arr: np.ndarray, C_msk: np.ndarray) -> float:
        m_comm = Q_msk[si0] > 0.5
        for c in cols:
            m_comm = m_comm & (C_msk[:, c] > 0.5)
        idx = np.flatnonzero(m_comm)
        if idx.size < 40:
            return 1.0
        R = C_arr[idx][:, cols].astype(np.float64)
        Rn = np.linalg.norm(R, axis=0, keepdims=True)
        valid_c = Rn[0] > 1e-9
        if not np.any(valid_c):
            return 1.0
        R = R[:, valid_c] / Rn[:, valid_c]
        U, S, _ = np.linalg.svd(R, full_matrices=False)
        k_rank = int(np.sum(S > 1e-3))
        if k_rank == 0:
            return 1.0
        Uk = U[:, :k_rank]
        q_raw = Q_arr[si0, idx]
        best_r = 1.0
        for wr in ric_weights:
            qv = q_raw.astype(np.float64) if wr is None else (q_raw * wr[idx]).astype(np.float64)
            nq = float(np.linalg.norm(qv))
            if nq < 1e-9:
                continue
            qu = qv / nq
            res = float(np.linalg.norm(qu - Uk @ (Uk.T @ qu)))
            if res < best_r:
                best_r = res
        return best_r

    return _view_res(Q_bc, Q_mbc, c_bc, c_mbc), _view_res(Q_d1, Q_m1, c_d1, c_m1)




def _find_prominent_peaks_1d(v: np.ndarray, min_prom: float = 0.14, half_win: int = 6) -> tuple[np.ndarray, np.ndarray]:
    """Detect local maxima in a [0, 1]-normalized spectrum with local prominence >= min_prom."""
    n = v.size
    if n < 20:
        return np.empty(0, dtype=np.int32), np.empty(0, dtype=np.float64)
    cands = np.flatnonzero((v[1:-1] >= v[:-2]) & (v[1:-1] >= v[2:]) & (v[1:-1] >= min_prom)) + 1
    if cands.size == 0:
        return np.empty(0, dtype=np.int32), np.empty(0, dtype=np.float64)
    ps: list[int] = []
    hs: list[float] = []
    for p in cands:
        lo = max(0, int(p) - half_win)
        hi = min(n, int(p) + half_win + 1)
        vp = float(v[p])
        if vp < float(np.max(v[lo:hi])) - 1e-12:
            continue
        lb = float(np.min(v[max(0, int(p) - 20):int(p) + 1]))
        rb = float(np.min(v[int(p):min(n, int(p) + 21)]))
        prom = vp - max(lb, rb)
        if prom >= min_prom:
            ps.append(int(p))
            hs.append(prom)
    return np.asarray(ps, dtype=np.int32), np.asarray(hs, dtype=np.float64)


def bidir_peak_accountability(
    Q_bc: np.ndarray,
    Q_mbc: np.ndarray,
    c_bc: np.ndarray,
    c_mbc: np.ndarray,
    best_shift: np.ndarray,
    pos_list: list[int],
    w_atr_to_tr: np.ndarray,
    w_tr_to_atr: np.ndarray,
    use_ric: bool = True,
    k_max: int = 5,
    min_prom: float = 0.12,
    match_prom: float = 0.04,
    tol_bins: int = 5,
) -> tuple[float, float, float]:
    """Joint per-exemplar bidirectional prominent-peak accountability (Fei et al. 2026; Mayo et al. 2023).

    Evaluates on the SAME matched exemplar and Harrick RIC optical view:
      - q2r: prominence-weighted fraction of query prominent peaks unexplained by exemplar
      - r2q: prominence-weighted fraction of exemplar prominent peaks missing in query
      - f1: harmonic mean of (1 - q2r) and (1 - r2q)
    A prominent peak is considered explained only if the opposing spectrum exhibits either a
    local peak (prominence >= match_prom) within +/- tol_bins or local height >= max(0.25 * h, 0.15).
    Returns (q2r, r2q, f1) of the single best-matching (exemplar, view) pair.
    """
    ric_weights = (None, w_atr_to_tr, w_tr_to_atr) if use_ric else (None,)
    best_f1 = -1.0
    best_pair = (1.0, 1.0, 0.0)
    for p_col in pos_list[:k_max]:
        si = int(best_shift[p_col])
        m0 = (Q_mbc[si] > 0.5) & (c_mbc[:, p_col] > 0.5)
        idx0 = np.flatnonzero(m0)
        if idx0.size < 40:
            continue
        rb = c_bc[idx0, p_col].astype(np.float64)
        rmx = float(np.max(rb))
        if rmx < 1e-9:
            continue
        rn = rb / rmx
        rp_hi, rh_hi = _find_prominent_peaks_1d(rn, min_prom=min_prom)
        rp_lo, _ = _find_prominent_peaks_1d(rn, min_prom=match_prom)
        qb_raw = Q_bc[si, idx0]
        n0 = idx0.size
        for wr in ric_weights:
            qv = qb_raw.astype(np.float64) if wr is None else (qb_raw * wr[idx0]).astype(np.float64)
            qmx = float(np.max(qv))
            if qmx < 1e-9:
                continue
            qn = qv / qmx
            qp_hi, qh_hi = _find_prominent_peaks_1d(qn, min_prom=min_prom)
            qp_lo, _ = _find_prominent_peaks_1d(qn, min_prom=match_prom)
            if qh_hi.size == 0:
                q2r = 0.0
            else:
                uq = 0.0
                for p, h in zip(qp_hi, qh_hi):
                    pi = int(p)
                    has_pk = bool(rp_lo.size and np.any(np.abs(rp_lo - pi) <= tol_bins))
                    rm = float(np.max(rn[max(0, pi - tol_bins):min(n0, pi + tol_bins + 1)]))
                    if not (has_pk or rm >= max(0.25 * float(qn[pi]), 0.15)):
                        uq += float(h)
                q2r = uq / float(np.sum(qh_hi))
            if rh_hi.size == 0:
                r2q = 0.0
            else:
                ur = 0.0
                for p, h in zip(rp_hi, rh_hi):
                    pi = int(p)
                    has_pk = bool(qp_lo.size and np.any(np.abs(qp_lo - pi) <= tol_bins))
                    qm = float(np.max(qn[max(0, pi - tol_bins):min(n0, pi + tol_bins + 1)]))
                    if not (has_pk or qm >= max(0.25 * float(rn[pi]), 0.15)):
                        ur += float(h)
                r2q = ur / float(np.sum(rh_hi))
            prec = 1.0 - q2r
            rec = 1.0 - r2q
            f1 = (2.0 * prec * rec / (prec + rec)) if (prec + rec) > 1e-9 else 0.0
            if f1 > best_f1:
                best_f1 = f1
                best_pair = (q2r, r2q, f1)
    return best_pair


def _score_fresnel_kk(q: dict[str, Any], cache: dict[str, Any], check_group_physics_fn=None) -> tuple[str | None, float]:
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
    has_ood_kk = bool(ood_rows.size)
    ood_kk = float(np.max(best_s[ood_rows])) if has_ood_kk else -1.0
    ranked: list[tuple[float, float, str, int]] = []
    for gn, r in kb["group_rows"].items():
        if r.size:
            j = int(r[int(np.argmax(best_s[r]))])
            ranked.append((float(best_s[j]), float(best_r1[j]), gn, j))
    ranked.sort(reverse=True)
    if not ranked:
        return None, 0.0
    valid_kk = [item for item in ranked[:6] if (True if check_group_physics_fn is None else check_group_physics_fn(item[2], q, is_kk=True)[0])]
    if not valid_kk:
        return None, 0.0
    s1, r1_top, g1, j1 = valid_kk[0]
    s2 = valid_kk[1][0] if len(valid_kk) > 1 else 0.0
    if g1 in _MINERAL_ALL:
        return None, 0.0
    use_vim = not is_feature_off("vim_residual_ood")
    use_r3_req = not is_feature_off("r3_required_band_veto")
    eff_ood_gap = (s1 - ood_kk) if (has_ood_kk or not use_r3_req) else 0.10
    kk_pass = (
        s1 >= 0.74 and r1_top >= 0.62 and (s1 - s2) >= 0.055 and eff_ood_gap >= (0.10 if (use_r3_req and not has_ood_kk) else 0.16) and (ranked[0][0] - s1) <= 0.08
    ) or (
        use_vim and (ranked[0][0] - s1) <= 0.06 and (
            (s1 >= 0.84 and r1_top >= 0.78 and (s1 - s2) >= 0.07 and eff_ood_gap >= 0.06)
            or (has_ood_kk and s1 >= 0.65 and r1_top >= 0.56 and (s1 - s2) >= 0.08 and eff_ood_gap >= 0.25)
        )
    )
    if kk_pass and not is_feature_off("r3_asnorm_cohort"):
        if ranked[0][2] != g1 and (ranked[0][0] - s1) > 0.02:
            return None, 0.0
        if not has_ood_kk:
            kk_rivals = [item[0] for item in ranked if item[2] != g1 and item[2] not in _MINERAL_ALL]
            if cohort_znorm_score(s1, kk_rivals, top_k=8) < 2.10 or (s1 < 0.78 and r1_top < 0.68):
                return None, 0.0
            if not is_feature_off("r3_unexplained_peak_veto") and (s1 < 0.82 or r1_top < 0.72):
                return None, 0.0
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
        if top1 < 0.71 or r1_0 < 0.54 or ood_margin < 0.08:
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
            if top1 < 0.73 or r1_0 < 0.58 or margin < 0.03 or ood_margin < 0.09:
                return None

        elif out_g == "vinylester":
            # PVAc/EVA has ester C=O + clean low O-H (vetoes oxidized/hydrated cellulose)
            if co_est < 0.20 or oh_33 >= 0.15 or top1 < 0.72 or ood_margin < 0.10:
                return None
            if ch_m < 0.15 and top1 < 0.80:
                return None

        elif out_g == "cellulose":
            # Pyranose 1030-1160 unmeasured -> require high score + CH stretch + separation from oxidized olefin
            if ch_m < 0.20 or top1 < 0.80 or ood_margin < 0.12:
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



def _check_optical_constellations(
    q: dict[str, Any],
    best_ood: float,
    use_pc: bool,
) -> tuple[str | None, float]:
    """Unit-tested optical & specular-reflectance vibrational constellations (PTFE, carbonate, thick PE, PC)."""
    # Saturated PTFE 5-mode CF2 constellation (rock 503 + bend 554 + wag 639 + sym/asym CF2 1152/1208, zero C-H/C=O/O-H/Si-O)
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

    return None, 0.0


def extract_peaks_1d(
    wn: np.ndarray,
    y_bc: np.ndarray,
    valid: np.ndarray,
    *,
    max_peaks: int = 16,
    min_prom: float = 0.06,
    min_sep_pts: int = 3,
) -> tuple[np.ndarray, np.ndarray]:
    """Extract top topological local maxima with prominence >= min_prom and greedy NMS."""
    n = y_bc.size
    if n < 5 or not np.any(valid):
        return np.empty(0, dtype=np.float64), np.empty(0, dtype=np.float64)
    sc = float(np.max(y_bc[valid]))
    if sc <= 1e-8:
        return np.empty(0, dtype=np.float64), np.empty(0, dtype=np.float64)
    yn = np.where(valid, np.maximum(y_bc, 0.0) / sc, 0.0)
    is_max = np.zeros(n, dtype=bool)
    is_max[1:-1] = (yn[1:-1] >= yn[:-2]) & (yn[1:-1] > yn[2:]) & valid[1:-1] & (yn[1:-1] >= min_prom)
    idxs = np.flatnonzero(is_max)
    if idxs.size == 0:
        return np.empty(0, dtype=np.float64), np.empty(0, dtype=np.float64)

    proms = np.empty(idxs.size, dtype=np.float64)
    for k, idx in enumerate(idxs):
        h = float(yn[idx])
        lo = max(0, int(idx) - 25)
        hi = min(n, int(idx) + 26)
        lmin = h
        for j in range(int(idx) - 1, lo - 1, -1):
            v = float(yn[j])
            if v > h:
                break
            if v < lmin:
                lmin = v
        rmin = h
        for j in range(int(idx) + 1, hi):
            v = float(yn[j])
            if v > h:
                break
            if v < rmin:
                rmin = v
        proms[k] = h - max(lmin, rmin)

    keep = proms >= min_prom
    idxs = idxs[keep]
    proms = proms[keep]
    if idxs.size == 0:
        return np.empty(0, dtype=np.float64), np.empty(0, dtype=np.float64)

    order = np.argsort(-proms)
    chosen: list[tuple[int, float]] = []
    for k in order:
        idx = int(idxs[k])
        if all(abs(idx - c[0]) >= min_sep_pts for c in chosen):
            chosen.append((idx, float(proms[k])))
            if len(chosen) >= max_peaks:
                break
    chosen.sort(key=lambda t: t[0])
    p_wn = np.array([float(wn[t[0]]) for t in chosen], dtype=np.float64)
    p_pr = np.array([t[1] for t in chosen], dtype=np.float64)
    return p_wn, p_pr


def local_band_peak_prom(
    wn: np.ndarray,
    bc: np.ndarray,
    valid: np.ndarray,
    scale: float,
    lo: float,
    hi: float,
    wing_lo: float,
    wing_hi: float,
) -> tuple[float, bool]:
    """True topological local-maximum prominence inside [lo, hi] requiring dips on both flanks."""
    in_w = valid & (wn >= lo) & (wn <= hi)
    if scale <= 1e-8 or not np.any(in_w):
        return 0.0, False
    yn = np.where(valid, np.maximum(bc, 0.0) / scale, 0.0)
    idxs = np.flatnonzero(in_w)
    best_prom = 0.0
    n = wn.size
    for j in idxs:
        ji = int(j)
        if ji <= 0 or ji >= n - 1:
            continue
        if yn[ji] >= yn[ji - 1] and yn[ji] > yn[ji + 1]:
            lm = valid & (wn >= wing_lo) & (wn < wn[ji])
            rm = valid & (wn > wn[ji]) & (wn <= wing_hi)
            if np.any(lm) and np.any(rm):
                prom = float(yn[ji] - max(float(np.min(yn[lm])), float(np.min(yn[rm]))))
                if prom > best_prom:
                    best_prom = prom
    return best_prom, True


def peak_constellation_sim(
    wn: np.ndarray,
    q_bc: np.ndarray,
    q_val: np.ndarray,
    r_bc: np.ndarray,
    r_val: np.ndarray,
    *,
    tol_cm: float = 18.0,
    fp_max: float = 1500.0,
) -> tuple[float, float, float, float, float]:
    """1D wavenumber-pair constellation F1/precision/recall & unmatched query peak prominence mass.

    Adapted from audio fingerprinting peak-pair constellation matching (Wang 2003 / audfprint):
    pairs (nu_i, nu_j, delta_nu) with 30 <= delta_nu <= 900 cm^-1 tolerate global calibration
    shifts (<= 24 cm^-1) while locking inter-peak vibrational spacing (<= 14 cm^-1).
    Returns: (c_f1, c_prec, c_rec, u_peak, u_peak_fp).
    """
    ov = (q_val > 0.5) & (r_val > 0.5)
    if int(np.sum(ov)) < 30:
        return 0.0, 0.0, 0.0, 1.0, 1.0
    qp_wn, qp_pr = extract_peaks_1d(wn, q_bc, ov)
    rp_wn, rp_pr = extract_peaks_1d(wn, r_bc, ov)
    if qp_wn.size == 0 or rp_wn.size == 0:
        return 0.0, 0.0, 0.0, 1.0, 1.0

    sc_r = float(np.max(r_bc[ov])) if np.any(ov) else 1.0
    r_norm = np.where(ov, np.maximum(r_bc, 0.0) / max(sc_r, 1e-8), 0.0)
    q_matched = np.zeros(qp_wn.size, dtype=bool)
    for i, w in enumerate(qp_wn):
        if float(np.min(np.abs(rp_wn - w))) <= tol_cm:
            q_matched[i] = True
        else:
            win = ov & (np.abs(wn - w) <= tol_cm)
            if np.any(win) and float(np.max(r_norm[win])) >= 0.35 * float(qp_pr[i]):
                q_matched[i] = True

    tot_q = float(np.sum(qp_pr)) + 1e-8
    u_peak = float(np.sum(qp_pr[~q_matched])) / tot_q
    fp_q = qp_wn <= fp_max
    if np.any(fp_q):
        u_peak_fp = float(np.sum(qp_pr[fp_q & (~q_matched)])) / (float(np.sum(qp_pr[fp_q])) + 1e-8)
    else:
        u_peak_fp = 0.0

    def _make_pairs(pwn: np.ndarray, ppr: np.ndarray) -> np.ndarray:
        pairs: list[tuple[float, float, float]] = []
        m = pwn.size
        for i in range(m):
            for j in range(i + 1, m):
                dw = float(pwn[j] - pwn[i])
                if 30.0 <= dw <= 900.0:
                    pairs.append((float(pwn[i]), dw, float(np.sqrt(ppr[i] * ppr[j]))))
        return np.array(pairs, dtype=np.float64) if pairs else np.empty((0, 3), dtype=np.float64)

    qp_arr = _make_pairs(qp_wn, qp_pr)
    rp_arr = _make_pairs(rp_wn, rp_pr)
    if qp_arr.size == 0 or rp_arr.size == 0:
        c_prec = float(np.sum(qp_pr[q_matched])) / tot_q
        r_matched = np.array([float(np.min(np.abs(qp_wn - w))) <= tol_cm for w in rp_wn], dtype=bool)
        c_rec = float(np.sum(rp_pr[r_matched])) / (float(np.sum(rp_pr)) + 1e-8)
        c_f1 = 2.0 * c_prec * c_rec / max(c_prec + c_rec, 1e-8)
        return c_f1, c_prec, c_rec, u_peak, u_peak_fp

    hit = (
        (np.abs(qp_arr[:, 0:1] - rp_arr[None, :, 0]) <= 24.0)
        & (np.abs(qp_arr[:, 1:2] - rp_arr[None, :, 1]) <= 14.0)
    )
    c_prec = float(np.sum(qp_arr[np.any(hit, axis=1), 2])) / (float(np.sum(qp_arr[:, 2])) + 1e-8)
    c_rec = float(np.sum(rp_arr[np.any(hit, axis=0), 2])) / (float(np.sum(rp_arr[:, 2])) + 1e-8)
    c_f1 = 2.0 * c_prec * c_rec / max(c_prec + c_rec, 1e-8)
    return c_f1, c_prec, c_rec, u_peak, u_peak_fp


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

