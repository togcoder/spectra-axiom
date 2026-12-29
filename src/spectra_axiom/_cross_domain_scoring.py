"""Pure-NumPy cross-domain scoring kernels for FTIR identification (zero SciPy on hot path).

Implements clean-room, open-equation adaptations from outside infrared spectroscopy:
  - Audio fingerprinting 1D peak-pair constellation matching (`audfprint`/Shazam, Wang 2003)
    with unmatched query peak prominence mass (U_peak, U_peak_fp)
  - Topological local-maximum peak prominence (distinguishing true local peaks from monotonic flanks)
"""
from __future__ import annotations

import numpy as np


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
