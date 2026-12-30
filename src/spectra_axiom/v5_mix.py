"""Spectra-Axiom v5 mixture unmixing engine (`mix_v5`).

Architecture: "Library search for candidates + Axiom physics rules to veto false candidates."
Round 6 (Architecture E):
  - Multi-scale mask-aware Savitzky-Golay 1st derivatives: fine scale `SG1(w=7, p=2, trim=3)` for
    sharp band fidelity paired with coarse scale `SG1(w=9, p=3, trim=4)` for noise-robust confirmation.
  - Information-theoretic Delta-BIC parsimony criterion (`n_eff * log(RSS1/RSS2) - k*log(n_eff)`)
    alongside scale-invariant `RelRSS` and full-group `RelRSS_vs_all`, naturally adapting to both
    full-range (`650-3500 cm^-1`) and MCT-truncated (`1254-3500 cm^-1`) spectra.
  - Orthogonal functional-group sub-window verification for narrow high-specificity diagnostic bands:
    * Carbonyl (`1692-1795 cm^-1`) on non-carbonyl primaries (e.g. PU/ester on polyamide/olefin/PAN),
      allowing `+-1` step shift on secondary exemplars and prioritizing `pu` vs `acrylic` on polyamide.
    * Nitrile (`2215-2270 cm^-1`) on non-nitrile primaries (e.g. PAN on polyester/cellulose/olefin).
    * Amide II (`1510-1575 cm^-1`) + N-H on non-amide ester/olefin primaries (e.g. PU/polyamide on PET).
  - Top-2 group consensus reranking + residual-grounded Axiom physics vetoes.
"""

from __future__ import annotations

from typing import Any
import numpy as np
from spectra_axiom._fast_dsp import nnls, savgol_filter

_LIB_CACHE: dict[int, dict[str, Any]] = {}


def _mask_aware_sg(Y: np.ndarray, deriv: int = 1, win: int = 7, poly: int = 2, trim: int = 3) -> np.ndarray:
    """Compute Savitzky-Golay derivative strictly inside contiguous finite segments."""
    is_1d = Y.ndim == 1
    A = np.asarray(Y, dtype=np.float64)
    if is_1d:
        A = A[:, None]
    out = np.full_like(A, np.nan, dtype=np.float64)
    fin = np.isfinite(A)
    packed = np.packbits(fin, axis=0)
    dt = np.dtype((np.void, packed.shape[0]))
    keys = np.ascontiguousarray(packed.T).view(dt).ravel()
    uniq_keys, inv = np.unique(keys, return_inverse=True)
    for k_idx in range(len(uniq_keys)):
        cols = np.where(inv == k_idx)[0]
        f = fin[:, cols[0]]
        padded = np.concatenate([[False], f, [False]])
        starts = np.where(padded[1:] & ~padded[:-1])[0]
        ends = np.where(~padded[1:] & padded[:-1])[0]
        for s, e in zip(starts, ends):
            if e - s >= win + 2 * trim:
                seg = A[s:e, :][:, cols]
                d = savgol_filter(seg, win, poly, deriv=deriv, axis=0)
                out[s + trim : e - trim, cols] = d[trim:-trim, :]
    return out[:, 0] if is_1d else out


def _shift_matrix(M: np.ndarray, delta: int) -> np.ndarray:
    if delta == 0:
        return M
    out = np.full_like(M, np.nan, dtype=np.float64)
    if delta > 0:
        out[delta:] = M[:-delta]
    else:
        out[:delta] = M[-delta:]
    return out


def _band_max(wn: np.ndarray, y: np.ndarray, lo: float, hi: float) -> float | None:
    mk = (wn >= lo) & (wn <= hi) & np.isfinite(y)
    if not np.any(mk):
        return None
    return float(np.max(y[mk]))


def _band_prom(wn: np.ndarray, y: np.ndarray, lo: float, hi: float, flank: float = 36.0) -> float | None:
    mk = (wn >= lo) & (wn <= hi) & np.isfinite(y)
    if not np.any(mk):
        return None
    yc = float(np.max(y[mk]))
    mkl = (wn >= lo - flank - 12.0) & (wn < lo - 6.0) & np.isfinite(y)
    mkr = (wn > hi + 6.0) & (wn <= hi + flank + 12.0) & np.isfinite(y)
    if np.any(mkl) and np.any(mkr):
        base = 0.5 * (float(np.min(y[mkl])) + float(np.min(y[mkr])))
    elif np.any(mkl):
        base = float(np.min(y[mkl]))
    elif np.any(mkr):
        base = float(np.min(y[mkr]))
    else:
        base = 0.0
    return yc - base


def _peak_prom(wn: np.ndarray, y: np.ndarray, lo: float, hi: float, flank: float = 30.0) -> float | None:
    """True valley-separated peak prominence: yc - max(min_left, min_right)."""
    mk = (wn >= lo) & (wn <= hi) & np.isfinite(y)
    if not np.any(mk):
        return None
    yc = float(np.max(y[mk]))
    mkl = (wn >= lo - flank - 10.0) & (wn < lo) & np.isfinite(y)
    mkr = (wn > hi) & (wn <= hi + flank + 10.0) & np.isfinite(y)
    bl = float(np.min(y[mkl])) if np.any(mkl) else yc
    br = float(np.min(y[mkr])) if np.any(mkr) else yc
    return yc - max(bl, br)


def _band_max_cols(A: np.ndarray, bm: np.ndarray) -> np.ndarray:
    sub = A[bm, :]
    has = np.any(np.isfinite(sub), axis=0)
    out = np.full(A.shape[1], np.nan, dtype=np.float64)
    if np.any(has):
        out[has] = np.nanmax(sub[:, has], axis=0)
    return out


def _build_library_index(lib: Any, win: int = 7, poly: int = 2, trim: int = 3) -> dict[str, Any]:
    """Build physics-sanitized, density-filtered, sub-clustered real exemplar index."""
    wn = np.asarray(lib.wn, dtype=np.float64)
    X = np.asarray(lib.spectra, dtype=np.float64)
    groups = np.asarray(lib.group, dtype=str)

    noco2 = ~((wn >= 2285.0) & (wn <= 2420.0))
    fp_mask = (wn >= 650.0) & (wn <= 1850.0) & noco2

    valid_g = (groups != "") & (groups != "OOD")
    idx_all = np.where(valid_g)[0]
    if len(idx_all) == 0:
        empty = np.empty((len(wn), 0))
        return dict(
            wn=wn, X=empty, D1=empty, D1_w9=empty,
            X_har=empty, D1_har=empty,
            G=np.array([], dtype=str), win=win, poly=poly, trim=trim,
        )

    D1_all = _mask_aware_sg(X[:, idx_all], deriv=1, win=win, poly=poly, trim=trim)

    co_m = (wn >= 1695.0) & (wn <= 1765.0)
    am1_m = (wn >= 1615.0) & (wn <= 1675.0)
    am2_m = (wn >= 1505.0) & (wn <= 1570.0)
    cn_m = (wn >= 2215.0) & (wn <= 2270.0)
    nh_m = (wn >= 3200.0) & (wn <= 3500.0)
    ch2_b_m = (wn >= 1445.0) & (wn <= 1485.0)
    ch_m = (wn >= 2830.0) & (wn <= 2980.0)

    ex_X: list[np.ndarray] = []
    ex_D1: list[np.ndarray] = []
    ex_G: list[str] = []

    for g in sorted(set(groups[idx_all])):
        gi_local = np.where(groups[idx_all] == g)[0]
        if len(gi_local) < 3:
            continue
        Xg = X[:, idx_all[gi_local]]
        Dg = D1_all[:, gi_local]

        fin_cnt = np.sum(np.isfinite(Dg) & noco2[:, None], axis=0)
        fp_d = np.where(np.isfinite(Dg) & fp_mask[:, None], Dg, 0.0)
        fp_norm = np.linalg.norm(fp_d, axis=0)
        keep_g = (fin_cnt >= 60) & (fp_norm > 0.05)
        if np.sum(keep_g) < 3:
            continue
        Xg, Dg = Xg[:, keep_g], Dg[:, keep_g]

        phys_ok = np.ones(Xg.shape[1], dtype=bool)
        if g in ("polyester", "acrylic", "pc", "vinylester", "pu"):
            co_v = _band_max_cols(Xg, co_m)
            phys_ok &= np.isnan(co_v) | (co_v >= 0.18)
        if g == "pu":
            a2 = _band_max_cols(Xg, am2_m)
            nh = _band_max_cols(Xg, nh_m)
            phys_ok &= (np.isnan(a2) | (a2 >= 0.08)) | (np.isnan(nh) | (nh >= 0.05))
        elif g in ("polyamide", "protein"):
            a1 = _band_max_cols(Xg, am1_m)
            a2 = _band_max_cols(Xg, am2_m)
            phys_ok &= (np.isnan(a1) | (a1 >= 0.18)) & (np.isnan(a2) | (a2 >= 0.08))
            if g == "polyamide":
                co_v = _band_max_cols(Xg, co_m)
                phys_ok &= np.isnan(co_v) | (co_v <= 0.20)
        elif g == "pan":
            cn = _band_max_cols(Xg, cn_m)
            phys_ok &= np.isnan(cn) | (cn >= 0.12)
        elif g == "olefin":
            co_v = _band_max_cols(Xg, co_m)
            a1 = _band_max_cols(Xg, am1_m)
            ch2_b = _band_max_cols(Xg, ch2_b_m)
            ch_v = _band_max_cols(Xg, ch_m)
            phys_ok &= (
                (np.isnan(co_v) | (co_v <= 0.20))
                & (np.isnan(a1) | (a1 <= 0.20))
                & (np.isnan(ch2_b) | (ch2_b >= 0.08))
                & (np.isnan(ch_v) | (ch_v >= 0.25))
            )

        if np.sum(phys_ok) >= 3:
            Xg, Dg = Xg[:, phys_ok], Dg[:, phys_ok]

        N_g = Xg.shape[1]
        if N_g > 800:
            step = np.linspace(0, N_g - 1, 800, dtype=int)
            Xg, Dg = Xg[:, step], Dg[:, step]
            N_g = Xg.shape[1]

        F = np.where(np.isfinite(Dg) & noco2[:, None], Dg, 0.0)
        Fn = F / (np.linalg.norm(F, axis=0, keepdims=True) + 1e-12)
        S = Fn.T @ Fn
        np.fill_diagonal(S, -1.0)
        k_nn = min(5, max(1, N_g - 1))
        knn_sim = np.sort(S, axis=1)[:, -k_nn:].mean(axis=1)
        thr_dens = max(0.45, float(np.quantile(knn_sim, 0.20)))
        good = np.where(knn_sim >= thr_dens)[0]
        if len(good) < 3:
            good = np.argsort(knn_sim)[::-1][: min(10, N_g)]

        order = good[np.argsort(knn_sim[good])[::-1]]
        clusters: list[tuple[int, list[int]]] = []
        for idx_i in order:
            placed = False
            for seed, members in clusters:
                if S[idx_i, seed] >= 0.80:
                    members.append(int(idx_i))
                    placed = True
                    break
            if not placed:
                clusters.append((int(idx_i), [int(idx_i)]))

        clusters.sort(key=lambda c: -len(c[1]))
        kept = [c for c in clusters if len(c[1]) >= 2][:16]
        if not kept:
            kept = clusters[:6]

        for seed, members in kept:
            picked = [seed]
            if len(members) > 1:
                m_arr = np.array(members, dtype=int)
                for _ in range(min(3, len(members) - 1)):
                    max_sim = np.max(S[m_arr][:, picked], axis=1)
                    b = int(np.argmin(max_sim))
                    if max_sim[b] < 0.94:
                        picked.append(int(m_arr[b]))
            for p_idx in picked:
                ex_X.append(Xg[:, p_idx])
                ex_D1.append(Dg[:, p_idx])
                ex_G.append(str(g))

    ex_X_mat = np.column_stack(ex_X)
    ex_D1_mat = np.column_stack(ex_D1)
    ex_D1_w9 = _mask_aware_sg(ex_X_mat, deriv=1, win=9, poly=3, trim=4)
    ex_G_arr = np.array(ex_G, dtype=str)
    wn_scale = (wn / 1500.0)[:, None]
    ex_X_har = ex_X_mat * wn_scale
    ex_D1_har = _mask_aware_sg(ex_X_har, deriv=1, win=win, poly=poly, trim=trim)
    return dict(
        wn=wn,
        X=ex_X_mat,
        D1=ex_D1_mat,
        D1_w9=ex_D1_w9,
        X_har=ex_X_har,
        D1_har=ex_D1_har,
        G=ex_G_arr,
        win=win,
        poly=poly,
        trim=trim,
    )


def _get_index(lib: Any) -> dict[str, Any]:
    key = getattr(lib, "key", None)
    if key is not None and key in _LIB_CACHE:
        cached = _LIB_CACHE[key]
        if len(cached["wn"]) == len(lib.wn) and cached["X"].shape[0] == lib.spectra.shape[0]:
            return cached
    idx = _build_library_index(lib)
    if key is not None:
        _LIB_CACHE[key] = idx
    return idx


def _primary_physics_penalty(wn: np.ndarray, y: np.ndarray, g: str) -> float:
    pen = 0.0
    fin = np.isfinite(y)
    if not np.any(fin):
        return 0.0
    ymax = float(np.max(y[fin]))
    if ymax <= 1e-6:
        return 0.0
    yn = y / ymax

    co = _band_max(wn, yn, 1695, 1765)
    co_prom = _band_prom(wn, yn, 1700, 1765, flank=36)
    am1 = _band_max(wn, yn, 1615, 1675)
    am1_prom = _band_prom(wn, yn, 1615, 1675, flank=40)
    am2 = _band_max(wn, yn, 1505, 1570)
    am2_prom = _band_prom(wn, yn, 1505, 1570, flank=40)
    am2_pu = _band_max(wn, yn, 1515, 1565)
    nh_oh = _band_max(wn, yn, 3180, 3550)
    cn = _band_max(wn, yn, 2215, 2270)
    ch = _band_max(wn, yn, 2830, 3000)
    ch_prom = _band_prom(wn, yn, 2835, 2985, flank=48)
    ch2_sym = _band_max(wn, yn, 2848, 2880)
    ch2_asym = _band_max(wn, yn, 2918, 2952)
    r1410_p = _band_prom(wn, yn, 1400, 1418, flank=24)
    r1506_p = _band_prom(wn, yn, 1496, 1514, flank=24)
    r1608 = _band_max(wn, yn, 1598, 1618)

    has_amide_doublet = (
        am1 is not None and am2 is not None
        and am1 >= 0.45 and am2 >= 0.18
        and (am1_prom or 0.0) >= 0.15 and (am2_prom or 0.0) >= 0.12
    )
    has_strong_oh = nh_oh is not None and nh_oh >= 0.22
    has_strong_co = co is not None and co >= 0.45 and (co_prom or 0.0) >= 0.25
    has_strong_ch = ch is not None and ch >= 0.25 and (ch_prom or 0.0) >= 0.12

    if g in ("silicate", "sulfate", "oxide", "carbonate"):
        if has_strong_ch:
            pen += 0.30
        if has_strong_co:
            pen += 0.30
        if has_amide_doublet:
            pen += 0.35

    if g in ("polyester", "acrylic", "vinylester", "pc", "pu"):
        if co is not None and co < 0.18:
            pen += 0.35
        elif co_prom is not None and co_prom < 0.08:
            pen += 0.18
    if g in ("acrylic", "vinylester"):
        if (r1410_p or 0.0) >= 0.18 and (r1506_p or 0.0) >= 0.07 and (co or 0.0) >= 0.60:
            pen += 0.12
    if g == "epoxy":
        if (co or 0.0) >= 0.70 and (co_prom or 0.0) >= 0.40 and (r1608 is not None and r1608 < 0.15):
            pen += 0.20
    if g == "pu":
        if (am2_pu is not None and am2_pu < 0.10) and (nh_oh is not None and nh_oh < 0.08):
            pen += 0.30
    if g in ("polyamide", "protein"):
        if am1 is not None and am1 < 0.25:
            pen += 0.35
        if am2 is not None and am2 < 0.12:
            pen += 0.30
        elif am2_prom is not None and am2_prom < 0.08:
            pen += 0.25
        if nh_oh is not None and nh_oh < 0.04:
            pen += 0.12
    if g == "polyamide":
        if ch2_sym is not None and am1 is not None and am1 >= 0.40:
            if ch2_sym / (am1 + 1e-6) < 0.22:
                pen += 0.15
    if g == "protein":
        if ch2_sym is not None and ch2_asym is not None and am1 is not None and am1 >= 0.40:
            if ch2_sym / (am1 + 1e-6) > 0.55 and ch2_asym / (am1 + 1e-6) > 0.65:
                pen += 0.10
    if g not in ("polyamide", "protein", "pu", "epoxy", "polyimide"):
        if has_amide_doublet:
            pen += 0.35
    if g in (
        "olefin", "styrenic", "pvc", "fluoro", "diene", "chloroprene",
        "silicone", "pom", "carbonate", "pc", "polyester", "acrylic",
        "vinylester", "sulfate", "silicate", "oxide", "peg",
    ):
        if has_strong_oh:
            pen += 0.22
    if g in (
        "olefin", "styrenic", "pvc", "fluoro", "diene", "chloroprene",
        "silicone", "pom", "sulfate", "silicate", "oxide", "peg", "polyamide",
    ):
        if has_strong_co:
            pen += 0.22
    if g == "pan":
        if cn is not None and cn < 0.12:
            pen += 0.40
    if g == "fluoro":
        if ch is not None and ch > 0.20:
            pen += 0.35
    return pen


def _compute_region_residual(wn: np.ndarray, yn: np.ndarray, s1_abs: np.ndarray) -> np.ndarray:
    fin = np.isfinite(yn) & np.isfinite(s1_abs)
    r_abs = np.full_like(yn, np.nan)
    for lo, hi in [(650.0, 1850.0), (1850.0, 2285.0), (2420.0, 3650.0)]:
        mk = fin & (wn >= lo) & (wn <= hi)
        if np.sum(mk) >= 12:
            a = np.maximum(s1_abs[mk], 0.0)
            b = np.maximum(yn[mk], 0.0)
            denom = float(a @ a)
            if denom > 1e-8:
                c = max(0.0, float((a @ b) / denom))
                r_abs[mk] = yn[mk] - c * s1_abs[mk]
            else:
                r_abs[mk] = yn[mk]
    return r_abs


def _secondary_physics_verified(
    wn: np.ndarray,
    y: np.ndarray,
    s1_abs: np.ndarray,
    s2_abs: np.ndarray,
    g1: str,
    g2: str,
) -> bool:
    fin = np.isfinite(y)
    if not np.any(fin):
        return False
    wn_min = float(np.min(wn[fin]))
    ymax = float(np.max(y[fin]))
    if ymax <= 1e-6:
        return False
    yn = y / ymax
    r_abs = _compute_region_residual(wn, yn, s1_abs)

    has_low_fp = wn_min <= 1150.0
    has_mid_low = wn_min <= 900.0

    if g2 in ("sulfate", "silicate", "oxide", "fluoro", "pom", "peg"):
        if not has_low_fp:
            return False
        if g2 == "fluoro":
            cf = _band_prom(wn, yn, 1130, 1245, 36)
            cf_r = _band_max(wn, r_abs, 1130, 1245)
            return (cf or 0.0) >= 0.18 and (cf_r or 0.0) >= 0.18
        if g2 in ("silicate", "sulfate"):
            so = _band_prom(wn, yn, 980, 1170, 48)
            so_r = _band_max(wn, r_abs, 980, 1170)
            s1_so = _band_max(wn, s1_abs, 980, 1170)
            return (so or 0.0) >= 0.25 and (so_r or 0.0) >= 0.25 and (s1_so is None or s1_so < 0.45)
        if g2 in ("pom", "peg"):
            coc = _band_prom(wn, yn, 880, 1150, 40)
            coc_r = _band_max(wn, r_abs, 880, 1150)
            return (coc or 0.0) >= 0.22 and (coc_r or 0.0) >= 0.20
        return False

    if g2 == "silicone":
        si_me = _peak_prom(wn, yn, 1252, 1272, 24)
        si_r = _band_max(wn, r_abs, 1252, 1272)
        if not has_low_fp:
            return (si_me or 0.0) >= 0.18 and (si_r or 0.0) >= 0.15
        si_o = _band_prom(wn, yn, 1000, 1120, 40)
        si_or = _band_max(wn, r_abs, 1000, 1120)
        return (si_me or 0.0) >= 0.12 and (si_r or 0.0) >= 0.10 and (si_o or 0.0) >= 0.15 and (si_or or 0.0) >= 0.12

    if g2 == "pvc":
        if not has_mid_low:
            return False
        ccl = _band_prom(wn, yn, 600, 700, 36)
        ccl_r = _band_max(wn, r_abs, 600, 700)
        chcl = _band_prom(wn, yn, 1245, 1265, 24)
        return (ccl or 0.0) >= 0.12 and (ccl_r or 0.0) >= 0.10 and (chcl or 0.0) >= 0.10

    if g2 == "carbonate":
        if not has_mid_low:
            return False
        c875 = _peak_prom(wn, yn, 864, 886, 24)
        c875_r = _band_max(wn, r_abs, 864, 886)
        c1420 = _band_prom(wn, yn, 1390, 1470, 48)
        return (c875 or 0.0) >= 0.10 and (c875_r or 0.0) >= 0.10 and (c1420 or 0.0) >= 0.18

    if g2 == "pc":
        co_pc = _peak_prom(wn, yn, 1762, 1790, 30)
        co_r = _band_max(wn, r_abs, 1762, 1790)
        ar = _band_prom(wn, yn, 1496, 1514, 24)
        return (co_pc or 0.0) >= 0.12 and (co_r or 0.0) >= 0.10 and (ar or 0.0) >= 0.07

    if g2 == "pan":
        cn = _peak_prom(wn, yn, 2228, 2262, 24)
        cn_r = _band_max(wn, r_abs, 2228, 2262)
        return (cn or 0.0) >= 0.08 and (cn_r or 0.0) >= 0.08

    if g2 == "styrenic":
        ar1 = _peak_prom(wn, yn, 1484, 1502, 24)
        ar2 = _peak_prom(wn, yn, 1592, 1610, 24)
        ar1_r = _band_max(wn, r_abs, 1484, 1502)
        arch = _band_prom(wn, yn, 3015, 3090, 36)
        if (ar1 or 0.0) < 0.06 or (ar2 or 0.0) < 0.04 or (ar1_r or 0.0) < 0.06:
            return False
        if arch is not None and arch < 0.04 and not has_mid_low:
            return False
        if has_mid_low:
            p700 = _peak_prom(wn, yn, 688, 712, 24)
            return (p700 or 0.0) >= 0.10
        return True

    if g2 == "polyester":
        co_val = _band_max(wn, yn, 1706, 1756)
        co_p = _band_prom(wn, yn, 1706, 1756, 36)
        co_r = _band_max(wn, r_abs, 1706, 1756)
        if (co_val or 0.0) < 0.14 or (co_p or 0.0) < 0.08:
            return False
        if g1 not in ("polyester", "acrylic", "vinylester", "pu", "pc"):
            if (co_r or 0.0) < 0.08:
                return False
        r1410_p = _peak_prom(wn, yn, 1400, 1418, 24)
        r1410_r = _band_max(wn, r_abs, 1400, 1418)
        p725 = _peak_prom(wn, yn, 716, 738, 24) if has_mid_low else None
        if g1 == "protein":
            has_arom = ((r1410_p or 0.0) >= 0.07 and (r1410_r or 0.0) >= 0.05) or ((p725 or 0.0) >= 0.10)
            co_pet = _band_max(wn, yn, 1712, 1742)
            if not has_arom or (co_pet or 0.0) < 0.16:
                return False
        elif g1 == "cellulose":
            has_arom = ((r1410_p or 0.0) >= 0.05) or ((p725 or 0.0) >= 0.09)
            if not has_arom:
                return False
        elif g1 in ("pu", "acrylic", "vinylester", "pc"):
            has_arom = ((r1410_p or 0.0) >= 0.07 and (r1410_r or 0.0) >= 0.06) or ((p725 or 0.0) >= 0.10)
            if not has_arom:
                return False
        return True

    if g2 == "cellulose":
        if has_low_fp:
            coc = _band_prom(wn, yn, 1000, 1165, 48)
            coc_r = _band_max(wn, r_abs, 1000, 1165)
            oh = _band_max(wn, yn, 3220, 3520)
            oh_r = _band_max(wn, r_abs, 3220, 3520)
            if (coc or 0.0) < 0.16 or (coc_r or 0.0) < 0.12:
                return False
            if g1 not in ("protein", "polyamide", "pvoh", "pu"):
                return (oh or 0.0) >= 0.10 and (oh_r or 0.0) >= 0.07
            return oh is None or oh >= 0.10
        p1320 = _band_prom(wn, yn, 1310, 1330, 24) or 0.0
        p1372 = _band_prom(wn, yn, 1364, 1384, 24) or 0.0
        p1430 = _band_prom(wn, yn, 1420, 1438, 24) or 0.0
        m1430 = _band_max(wn, yn, 1420, 1438) or 0.0
        r1320 = max(0.0, _band_max(wn, r_abs, 1310, 1330) or 0.0)
        r1372 = max(0.0, _band_max(wn, r_abs, 1364, 1384) or 0.0)
        r1430 = max(0.0, _band_max(wn, r_abs, 1420, 1438) or 0.0)
        oh = _band_max(wn, yn, 3240, 3480) or 0.0
        q_hits = int(p1320 >= 0.12) + int(p1372 >= 0.10) + int(m1430 >= 0.10 and p1430 >= 0.05)
        r_sum = r1320 + r1372 + r1430
        if q_hits >= 2 and r_sum >= 0.14:
            return True
        if g1 in ("polyester", "olefin", "styrenic", "acrylic", "pvc") and q_hits >= 1 and oh >= 0.14 and r_sum >= 0.08:
            return True
        return False

    if g2 == "pu":
        co_u = _band_max(wn, yn, 1694, 1744)
        co_r = _band_max(wn, r_abs, 1694, 1744)
        am2_p = _band_prom(wn, yn, 1515, 1565, 36)
        am2_r = _band_max(wn, r_abs, 1515, 1565)
        if (co_u or 0.0) < 0.12:
            return False
        if g1 == "polyamide":
            co_1700 = _band_max(wn, yn, 1698, 1742) or 0.0
            co_1700_r = _band_max(wn, r_abs, 1698, 1742) or 0.0
            return co_1700 >= 0.16 and co_1700_r >= 0.10
        if g1 == "protein":
            co_vp = _peak_prom(wn, yn, 1706, 1744, 24) or 0.0
            ar1596 = _peak_prom(wn, yn, 1588, 1608, 20) or 0.0
            u1225 = _peak_prom(wn, yn, 1212, 1245, 24) if has_low_fp else 0.0
            return co_vp >= 0.10 and (co_r or 0.0) >= 0.10 and (ar1596 >= 0.08 or (u1225 or 0.0) >= 0.10)
        if g1 in ("polyester", "acrylic", "vinylester", "pc"):
            nh = _band_max(wn, yn, 3260, 3400)
            return (am2_p or 0.0) >= 0.10 and (am2_r or 0.0) >= 0.08 and (nh is None or nh >= 0.08)
        return (co_u or 0.0) >= 0.13 and (co_r or 0.0) >= 0.08 and (am2_p or 0.0) >= 0.08 and (am2_r or 0.0) >= 0.06

    if g2 in ("polyamide", "protein"):
        am1 = _band_max(wn, yn, 1615, 1675)
        am1_p = _band_prom(wn, yn, 1615, 1675, 40)
        am2 = _band_max(wn, yn, 1510, 1568)
        am2_p = _band_prom(wn, yn, 1510, 1568, 40)
        am2_r = _band_max(wn, r_abs, 1510, 1568)
        if (am1 or 0.0) < 0.20 or (am1_p or 0.0) < 0.10:
            return False
        if (am2 or 0.0) < 0.12 or (am2_p or 0.0) < 0.08 or (am2_r or 0.0) < 0.06:
            return False
        if {g1, g2} == {"polyamide", "protein"}:
            return False
        if g2 == "polyamide" and g1 == "cellulose":
            co_u = _band_max(wn, yn, 1696, 1738) or 0.0
            ar1596 = _band_max(wn, yn, 1590, 1610) or 0.0
            if co_u >= 0.08 and ar1596 >= 0.15:
                return False
        return True

    if g2 in ("acrylic", "vinylester"):
        if g1 in ("polyester", "acrylic", "vinylester", "pu", "pc", "pan", "cellulose", "protein"):
            return False
        co_p = _peak_prom(wn, yn, 1716, 1756, 36)
        co_r = _band_max(wn, r_abs, 1716, 1756)
        return (co_p or 0.0) >= 0.12 and (co_r or 0.0) >= 0.12

    if g2 == "olefin":
        ch = _band_max(wn, yn, 2845, 2965)
        p1462 = _band_prom(wn, yn, 1450, 1478, 28)
        r1462 = _band_max(wn, r_abs, 1450, 1478)
        if (ch or 0.0) < 0.25 or (p1462 or 0.0) < 0.12 or (r1462 or 0.0) < 0.08:
            return False
        vp2848 = _peak_prom(wn, yn, 2836, 2862, 30) or 0.0
        vp2952 = _peak_prom(wn, yn, 2942, 2968, 30) or 0.0
        vp1376 = _peak_prom(wn, yn, 1368, 1386, 24) or 0.0
        r2848 = _band_max(wn, r_abs, 2836, 2862) or 0.0
        r2952 = _band_max(wn, r_abs, 2942, 2968) or 0.0
        has_pe = vp2848 >= 0.06 and r2848 >= 0.08
        co_ac = _band_max(wn, yn, 1720, 1755) or 0.0
        vp1456 = _peak_prom(wn, yn, 1446, 1478, 24) or 0.0
        has_pp = (
            vp2952 >= 0.08 and vp1376 >= 0.08 and r2952 >= 0.10 and vp1456 >= 0.06
            and not (g1 == "cellulose" and co_ac >= 0.35)
        )
        if g1 in ("cellulose", "protein", "polyamide", "pu"):
            if not (has_pe or has_pp):
                return False
            if g1 == "cellulose":
                p1430 = _band_prom(wn, yn, 1420, 1438, 24) or 0.0
                if (p1462 or 0.0) < 0.85 * p1430 and vp2848 < 0.12:
                    return False
        return True

    if g2 in ("diene", "chloroprene"):
        if g1 in ("cellulose", "protein", "polyamide", "polyester", "pu", "styrenic", "olefin"):
            return False
        return has_mid_low

    if g2 == "epoxy":
        ar1 = _peak_prom(wn, yn, 1502, 1516, 24)
        ar2 = _peak_prom(wn, yn, 1598, 1616, 24)
        ar1_r = _band_max(wn, r_abs, 1502, 1516)
        return (ar1 or 0.0) >= 0.08 and (ar2 or 0.0) >= 0.06 and (ar1_r or 0.0) >= 0.08

    if g2 == "polyimide":
        c1 = _peak_prom(wn, yn, 1765, 1790, 24)
        c2 = _peak_prom(wn, yn, 1708, 1735, 24)
        c1_r = _band_max(wn, r_abs, 1765, 1790)
        return (c1 or 0.0) >= 0.08 and (c2 or 0.0) >= 0.12 and (c1_r or 0.0) >= 0.08

    if g2 in ("peek", "sulfone"):
        ar1 = _peak_prom(wn, yn, 1584, 1606, 24)
        ar2 = _peak_prom(wn, yn, 1482, 1504, 24)
        ar1_r = _band_max(wn, r_abs, 1584, 1606)
        return (ar1 or 0.0) >= 0.10 and (ar2 or 0.0) >= 0.10 and (ar1_r or 0.0) >= 0.08

    if g2 == "pvoh":
        if not has_low_fp:
            return False
        oh = _band_max(wn, yn, 3220, 3480)
        co = _band_prom(wn, yn, 1070, 1150, 36)
        co_r = _band_max(wn, r_abs, 1070, 1150)
        return (oh or 0.0) >= 0.20 and (co or 0.0) >= 0.18 and (co_r or 0.0) >= 0.14

    return False


def _eval_multiscale_bic_nnls(
    q_w7: np.ndarray,
    q_w9: np.ndarray,
    D1_w7: np.ndarray,
    D1_w9: np.ndarray,
    X_full: np.ndarray,
    G_arr: np.ndarray,
    reg_mask: np.ndarray,
    low_sig: np.ndarray,
    best_g: str,
    uniq_g: list[str],
    wn_lib: np.ndarray,
    y_grid: np.ndarray,
    rel_thr: float = 0.22,
    rel_all_thr: float = 0.14,
    w_thr: float = 0.15,
    rcos_thr: float = 0.35,
    dbic_thr: float = 3.5,
) -> tuple[str | None, float, dict[str, Any]]:
    """Multi-scale Signed-SG1 Cardinality-2 NNLS with Delta-BIC parsimony + top-2 consensus."""
    q2 = q_w7[reg_mask]
    q2n = float(np.linalg.norm(q2))
    if q2n < 1e-12:
        return None, 0.0, {}
    q2 = q2 / q2n

    M2 = D1_w7[reg_mask, :]
    fin2 = np.isfinite(M2)
    ov2 = fin2.mean(axis=0)
    M20 = np.where(fin2, M2, 0.0)
    n2 = np.linalg.norm(M20, axis=0)
    valid_ex = (ov2 >= 0.85) & (~low_sig) & (n2 >= 0.12)
    Mn = M20 / (n2 + 1e-12)

    g1_all = np.where((G_arr == best_g) & valid_ex)[0]
    if len(g1_all) == 0:
        return None, 0.0, {}

    best_delta = 0
    best_sim_d = -1.0
    D1_g1_full = D1_w7[:, g1_all]
    for delta in (0, -1, 1, -2, 2):
        Ds = _shift_matrix(D1_g1_full, delta)[reg_mask, :]
        Ds0 = np.where(np.isfinite(Ds), Ds, 0.0)
        ns = np.linalg.norm(Ds0, axis=0)
        sim_d = float(np.max((Ds0.T @ q2) / (ns + 1e-12)))
        adj = sim_d - (0.0 if delta == 0 else 0.025 * abs(delta))
        if adj > best_sim_d:
            best_sim_d = adj
            best_delta = delta

    D1_g1_aligned = _shift_matrix(D1_g1_full, best_delta)[reg_mask, :]
    D1_g1_a0 = np.where(np.isfinite(D1_g1_aligned), D1_g1_aligned, 0.0)
    Mn_g1 = D1_g1_a0 / (np.linalg.norm(D1_g1_a0, axis=0) + 1e-12)

    sims_g1 = Mn_g1.T @ q2
    b1_loc = int(np.argmax(sims_g1))
    b1 = int(g1_all[b1_loc])

    sim_to_b1 = Mn_g1.T @ Mn_g1[:, b1_loc]
    coh_loc = np.where(sim_to_b1 >= 0.65)[0]
    coh_ord_loc = coh_loc[np.argsort(sims_g1[coh_loc])[::-1][:5]]

    A1 = Mn_g1[:, coh_ord_loc]
    w1, res1 = nnls(A1, q2)
    rss1 = float(res1 ** 2)
    r_vec = q2 - A1 @ w1
    r_norm = float(np.linalg.norm(r_vec))

    # Coarse-scale SG1(w=9,p=3) view for noise-robust multi-scale confirmation
    m9 = reg_mask & np.isfinite(q_w9)
    use_w9 = int(np.sum(m9)) >= 25
    if use_w9:
        q9 = q_w9[m9]
        q9n = float(np.linalg.norm(q9))
        use_w9 = q9n > 1e-12
    if use_w9:
        q9 = q9 / q9n
        D9_g1 = _shift_matrix(D1_w9[:, g1_all[coh_ord_loc]], best_delta)[m9, :]
        D9_g1_0 = np.where(np.isfinite(D9_g1), D9_g1, 0.0)
        A1_9 = D9_g1_0 / (np.linalg.norm(D9_g1_0, axis=0, keepdims=True) + 1e-12)
        _, res1_9 = nnls(A1_9, q9)
        rss1_9 = float(res1_9 ** 2)
        M9_all = D1_w9[m9, :]
        M9_0 = np.where(np.isfinite(M9_all), M9_all, 0.0)
        Mn9 = M9_0 / (np.linalg.norm(M9_0, axis=0, keepdims=True) + 1e-12)
    else:
        A1_9, q9, rss1_9, Mn9 = None, None, 1.0, None

    X_coh_shifted = _shift_matrix(X_full[:, g1_all[coh_ord_loc]], best_delta)
    if float(np.sum(w1)) > 1e-8:
        with np.errstate(all="ignore"):
            s1_abs = np.nansum(X_coh_shifted * w1[None, :], axis=1)
            s1_abs[np.all(~np.isfinite(X_coh_shifted), axis=1)] = np.nan
        s1_max = np.nanmax(s1_abs) if np.any(np.isfinite(s1_abs)) else 0.0
        s1_abs = (s1_abs / s1_max) if s1_max > 1e-6 else _shift_matrix(X_full[:, b1], best_delta)
    else:
        s1_abs = _shift_matrix(X_full[:, b1], best_delta)

    ctx = dict(q2=q2, r_vec=r_vec, Mn=Mn, valid_ex=valid_ex, s1_abs=s1_abs, rss1=rss1)
    if rss1 < 0.04:
        return None, 0.0, ctx

    g1_top_loc = np.argsort(sims_g1)[::-1][:10]
    _, res1_all = nnls(Mn_g1[:, g1_top_loc], q2)
    rss1_all = float(res1_all ** 2)

    # Effective independent spectral resolution elements (decorrelated SG window length ~ 4 pts)
    n_eff = max(12.0, float(np.sum(reg_mask)) / 4.0)

    best_sec = None
    best_consensus = 0.0
    for g2 in uniq_g:
        if g2 == best_g:
            continue
        g2_idx = np.where((G_arr == g2) & valid_ex)[0]
        if len(g2_idx) == 0:
            continue
        dots = Mn[:, g2_idx].T @ r_vec
        pos = np.where(dots > 0.0)[0]
        if len(pos) == 0:
            continue
        top_local = pos[np.argsort(dots[pos])[::-1][:4]]
        passing_scores: list[float] = []
        best_j_for_g2 = -1
        best_sc_for_g2 = 0.0
        for loc_i in top_local:
            j = int(g2_idx[loc_i])
            w2, res2 = nnls(np.column_stack([A1, Mn[:, j]]), q2)
            rss2 = float(res2 ** 2)
            rel_rss = (rss1 - rss2) / (rss1 + 1e-12)
            rel_vs_all = (rss1_all - rss2) / (rss1_all + 1e-12)
            w_frac = float(w2[-1] / (float(np.sum(w2)) + 1e-12))
            r_cos = float((Mn[:, j] @ r_vec) / (r_norm + 1e-12))
            # Information-theoretic Delta-BIC (positive = 2-component model preferred over 1-component)
            delta_bic = n_eff * float(np.log((rss1 + 1e-12) / (rss2 + 1e-12))) - float(np.log(n_eff))
            if (
                rel_rss >= rel_thr
                and rel_vs_all >= rel_all_thr
                and w_frac >= w_thr
                and r_cos >= rcos_thr
                and delta_bic >= dbic_thr
            ):
                # Multi-scale SG1(w=9,p=3) confirmation (rejects narrow-band noise spikes!)
                rel_9 = rel_rss
                if use_w9 and rss1_9 > 0.03:
                    _, res2_9 = nnls(np.column_stack([A1_9, Mn9[:, j]]), q9)
                    rel_9 = (rss1_9 - float(res2_9 ** 2)) / (rss1_9 + 1e-12)
                    if rel_9 < 0.14:
                        continue
                sc = 0.65 * rel_rss + 0.35 * rel_9
                passing_scores.append(sc)
                if sc > best_sc_for_g2:
                    best_sc_for_g2 = sc
                    best_j_for_g2 = j
        if best_j_for_g2 >= 0:
            passing_scores.sort(reverse=True)
            if len(passing_scores) >= 2:
                cons = 0.65 * passing_scores[0] + 0.35 * passing_scores[1]
            elif len(g2_idx) == 1:
                cons = passing_scores[0]
            else:
                cons = 0.85 * passing_scores[0]
            if _secondary_physics_verified(wn_lib, y_grid, s1_abs, X_full[:, best_j_for_g2], best_g, g2):
                if cons > best_consensus:
                    best_consensus = cons
                    best_sec = g2

    return best_sec, best_consensus, ctx


def mix_v5(wn: np.ndarray, y: np.ndarray, lib: Any) -> list[str]:
    """Identify 1 or 2 materials in a mid-IR spectrum using library search + Axiom physics."""
    wn_q = np.asarray(wn, dtype=np.float64)
    y_q = np.asarray(y, dtype=np.float64)
    if len(wn_q) == 0 or not np.any(np.isfinite(y_q)):
        return []

    idx = _get_index(lib)
    wn_lib = idx["wn"]
    if len(wn_q) != len(wn_lib) or np.max(np.abs(wn_q - wn_lib)) > 1e-3:
        order = np.argsort(wn_q)
        wq, yqs = wn_q[order], y_q[order]
        fin = np.isfinite(yqs)
        if np.sum(fin) < 20:
            return []
        y_grid = np.interp(wn_lib, wq[fin], yqs[fin], left=np.nan, right=np.nan)
        step = float(np.median(np.diff(wn_lib)))
        wq_fin = wq[fin]
        gaps = np.where(np.diff(wq_fin) > 4.0 * step)[0]
        for g_i in gaps:
            y_grid[(wn_lib > wq_fin[g_i]) & (wn_lib < wq_fin[g_i + 1])] = np.nan
    else:
        y_grid = y_q

    noco2 = ~((wn_lib >= 2285.0) & (wn_lib <= 2420.0))
    fp_m = (wn_lib >= 650.0) & (wn_lib <= 1850.0) & noco2

    yd1 = _mask_aware_sg(y_grid, deriv=1, win=idx["win"], poly=idx["poly"], trim=idx["trim"])
    yd1_w9 = _mask_aware_sg(y_grid, deriv=1, win=9, poly=3, trim=4)
    y_inv = y_grid / (wn_lib / 1500.0)
    yd1_inv = _mask_aware_sg(y_inv, deriv=1, win=idx["win"], poly=idx["poly"], trim=idx["trim"])

    valid_q = np.isfinite(yd1) & noco2
    valid_fp = valid_q & fp_m
    if np.sum(valid_q) < 25:
        return []

    with np.errstate(all="ignore"):
        ex_max_in = np.nanmax(idx["X"][valid_q, :], axis=0)
        ex_max_fp = np.nanmax(idx["X"][valid_fp, :], axis=0) if np.sum(valid_fp) >= 15 else ex_max_in
    low_sig_full = ~np.isfinite(ex_max_in) | (ex_max_in < 0.25)
    low_sig_fp = ~np.isfinite(ex_max_fp) | (ex_max_fp < 0.18)

    def _cos_mat(q_vec: np.ndarray, D_mat: np.ndarray, mask: np.ndarray, low_sig: np.ndarray) -> np.ndarray:
        if np.sum(mask) < 15:
            return np.zeros(D_mat.shape[1], dtype=np.float64)
        q = q_vec[mask]
        qn = float(np.linalg.norm(q))
        if qn < 1e-12:
            return np.zeros(D_mat.shape[1], dtype=np.float64)
        q = q / qn
        M = D_mat[mask, :]
        fin_m = np.isfinite(M)
        ov = fin_m.mean(axis=0)
        M0 = np.where(fin_m, M, 0.0)
        norms = np.linalg.norm(M0, axis=0)
        sims = (M0.T @ q) / (norms + 1e-12)
        sims[(ov < 0.70) | low_sig | (norms < 0.08)] = -1.0
        return sims

    s_full = np.maximum.reduce([
        _cos_mat(yd1, idx["D1"], valid_q, low_sig_full),
        _cos_mat(yd1, idx["D1_har"], valid_q, low_sig_full),
        _cos_mat(yd1_inv, idx["D1"], valid_q, low_sig_full),
    ])
    s_fp = np.maximum(
        _cos_mat(yd1, idx["D1"], valid_fp, low_sig_fp),
        _cos_mat(yd1, idx["D1_har"], valid_fp, low_sig_fp),
    )
    comb = 0.60 * s_full + 0.40 * s_fp

    uniq_g = [str(g) for g in sorted(set(idx["G"]))]
    best_g = ""
    best_score = -1e9
    for g in uniq_g:
        gi = np.where(idx["G"] == g)[0]
        sc = comb[gi]
        order = np.argsort(sc)[::-1]
        k = min(3, len(order))
        top_mean = float(np.mean(sc[order[:k]]))
        score = top_mean - _primary_physics_penalty(wn_lib, y_grid, g)
        if score > best_score:
            best_score = score
            best_g = g

    if not best_g or best_score < 0.05:
        return []

    # --- Stage 2a: Multi-Scale Fingerprint Signed-SG1 NNLS + Delta-BIC + Top-2 Consensus ---
    mask2 = valid_fp if np.sum(valid_fp) >= 25 else valid_q
    low2 = low_sig_fp if np.sum(valid_fp) >= 25 else low_sig_full
    best_sec, _, ctx = _eval_multiscale_bic_nnls(
        yd1, yd1_w9, idx["D1"], idx["D1_w9"], idx["X"], idx["G"], mask2, low2,
        best_g, uniq_g, wn_lib, y_grid,
        rel_thr=0.22, rel_all_thr=0.14, w_thr=0.15, rcos_thr=0.35, dbic_thr=3.0,
    )

    # --- Stage 2b: Multi-Scale Full Non-CO2 Range Fallback ---
    if best_sec is None and np.sum(valid_q) > np.sum(mask2) + 40:
        best_sec_full, _, _ = _eval_multiscale_bic_nnls(
            yd1, yd1_w9, idx["D1"], idx["D1_w9"], idx["X"], idx["G"], valid_q, low_sig_full,
            best_g, uniq_g, wn_lib, y_grid,
            rel_thr=0.26, rel_all_thr=0.18, w_thr=0.18, rcos_thr=0.40, dbic_thr=4.5,
        )
        if best_sec_full in ("pan", "olefin", "styrenic", "cellulose", "polyamide", "protein", "pu", "polyester", "pc"):
            best_sec = best_sec_full

    # --- Stage 2c: Orthogonal Diagnostic Sub-Windows (Carbonyl 1692-1795 & Nitrile 2215-2270) ---
    if best_sec is None and ctx:
        # 1. Orthogonal Nitrile C#N (2215-2270 cm^-1) for non-nitrile primaries (PAN detection!)
        if best_g != "pan" and "pan" in uniq_g:
            cn_win = valid_q & (wn_lib >= 2215.0) & (wn_lib <= 2270.0)
            if np.sum(cn_win) >= 5:
                if _secondary_physics_verified(wn_lib, y_grid, ctx["s1_abs"], ctx["s1_abs"], best_g, "pan"):
                    q_cn = yd1[cn_win]
                    q_cn_n = float(np.linalg.norm(q_cn))
                    pan_idx = np.where((idx["G"] == "pan") & (~low_sig_full))[0]
                    if q_cn_n > 1e-6 and len(pan_idx) > 0:
                        M_cn = idx["D1"][cn_win, :][:, pan_idx]
                        M_cn0 = np.where(np.isfinite(M_cn), M_cn, 0.0)
                        n_cn = np.linalg.norm(M_cn0, axis=0)
                        ok = n_cn >= 0.05
                        if np.any(ok):
                            sims_cn = (M_cn0[:, ok] / (n_cn[ok] + 1e-12)).T @ (q_cn / q_cn_n)
                            if float(np.max(sims_cn)) >= 0.72:
                                best_sec = "pan"

        # 2. Orthogonal Carbonyl (1692-1795 cm^-1) for non-carbonyl primaries
        if best_sec is None and best_g in ("polyamide", "olefin", "styrenic", "pvc", "pan"):
            co_win = valid_fp & (wn_lib >= 1692.0) & (wn_lib <= 1795.0)
            if np.sum(co_win) >= 10:
                co_in_m2 = co_win[mask2]
                r_co = ctx["r_vec"][co_in_m2]
                q_co = ctx["q2"][co_in_m2]
                q_co_e = float(q_co @ q_co)
                r_co_e = float(r_co @ r_co)
                if r_co_e >= 0.030 and r_co_e >= 0.22 * q_co_e:
                    r_co_n = float(np.sqrt(r_co_e))
                    best_co_score = 0.0
                    for g2 in ("pu", "polyester", "pc", "acrylic", "vinylester", "polyimide"):
                        if g2 == best_g:
                            continue
                        g2_idx = np.where((idx["G"] == g2) & ctx["valid_ex"])[0]
                        if len(g2_idx) == 0:
                            continue
                        M_co = ctx["Mn"][co_in_m2, :][:, g2_idx]
                        n_co = np.linalg.norm(M_co, axis=0)
                        ok = n_co >= 0.15
                        if not np.any(ok):
                            continue
                        M_co_n = M_co[:, ok] / (n_co[ok] + 1e-12)
                        sims_co = M_co_n.T @ (r_co / r_co_n)
                        ord_co = np.argsort(sims_co)[::-1]
                        top1 = float(sims_co[ord_co[0]])
                        top2 = float(sims_co[ord_co[1]]) if len(ord_co) >= 2 else top1
                        cons_co = 0.65 * top1 + 0.35 * top2
                        j = int(g2_idx[np.where(ok)[0][ord_co[0]]])
                        if top1 >= 0.65 and cons_co >= 0.58:
                            if _secondary_physics_verified(wn_lib, y_grid, ctx["s1_abs"], idx["X"][:, j], best_g, g2):
                                if cons_co > best_co_score:
                                    best_co_score = cons_co
                                    best_sec = g2

    # --- Stage 2d: Tetracorder / BTEM Exclusive-Band Local Continuum-Removed fratio ---
    if best_sec is None and ctx:
        from spectra_axiom.r2_mix_tetracorder import detect_secondary_tetracorder_btem
        tetra_g2, _, _ = detect_secondary_tetracorder_btem(
            wn_lib, y_grid, ctx["s1_abs"], best_g, idx["X"], idx["G"]
        )
        if tetra_g2 is not None and tetra_g2 != best_g:
            best_sec = tetra_g2

    if best_sec is not None:
        return [best_g, best_sec]
    return [best_g]
