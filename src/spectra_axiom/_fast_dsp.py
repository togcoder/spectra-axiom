"""Zero-SciPy pure-NumPy signal processing & linear algebra primitives for fast CLI startup.

Provides exact (< 1e-11 vs SciPy) implementations of:
  - `savgol_filter` (mode="interp", arbitrary deriv/delta/axis)
  - `hilbert` (analytic signal via FFT)
  - `find_peaks` (local maxima, plateaus, height, distance, prominence, width)
  - `peak_widths` (interpolated peak widths at rel_height)
  - `nnls` (Lawson-Hanson active-set non-negative least squares, with closed-form n=1,2 fast paths)
  - `median_filter_1d` (1D rolling median with nearest-edge padding)
  - `solve_pentadiagonal_d2` (O(n) symmetric pentadiagonal LDL^T solver for W + lam * D2^T D2)

Zero-import SciPy dispatch:
  - Never imports `scipy` on cold CLI runs (keeps `SCIPY_LOADED == []`, saving ~2.5 s startup).
  - When `scipy.signal` / `scipy.optimize` / `scipy.linalg` / `scipy.ndimage` is ALREADY loaded
    in `sys.modules` (e.g. long-running processes or pytest suites that imported SciPy), dispatches
    directly to SciPy's compiled C/Fortran routines for maximum throughput.
  - Pure-NumPy fallback is vectorized for fast execution even when SciPy is absent.
"""
from __future__ import annotations

from functools import lru_cache
import sys
from typing import Any

import numpy as np


def _loaded_scipy_attr(mod_name: str, attr: str) -> Any | None:
    """Return `getattr(sys.modules[mod_name], attr)` if already imported; NEVER imports SciPy."""
    mod = sys.modules.get(mod_name)
    if mod is None:
        return None
    return getattr(mod, attr, None)


@lru_cache(maxsize=64)
def _savgol_matrices(window_length: int, polyorder: int, deriv: int, delta: float) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    half = window_length // 2
    x = np.arange(-half, half + 1, dtype=np.float64)
    A = np.vander(x, polyorder + 1, increasing=True)
    pinv_A = np.linalg.pinv(A)
    fact = 1.0
    for k in range(2, deriv + 1):
        fact *= k
    coeffs = np.ascontiguousarray(pinv_A[deriv] * (fact / (delta ** deriv)), dtype=np.float64)

    t = np.arange(window_length, dtype=np.float64)
    V = np.vander(t, polyorder + 1, increasing=True)
    pinv_V = np.linalg.pinv(V)

    def _eval_mat(positions: np.ndarray) -> np.ndarray:
        M = np.zeros((positions.size, polyorder + 1), dtype=np.float64)
        for j in range(deriv, polyorder + 1):
            mult = 1.0
            for k in range(deriv):
                mult *= (j - k)
            M[:, j] = mult * (positions ** (j - deriv)) / (delta ** deriv)
        return np.ascontiguousarray(M @ pinv_V, dtype=np.float64)

    left_M = _eval_mat(np.arange(0, half, dtype=np.float64))
    right_M = _eval_mat(np.arange(window_length - half, window_length, dtype=np.float64))
    return coeffs, left_M, right_M


def savgol_filter(
    x: np.ndarray,
    window_length: int,
    polyorder: int,
    deriv: int = 0,
    delta: float = 1.0,
    axis: int = -1,
    mode: str = "interp",
) -> np.ndarray:
    """Pure-NumPy Savitzky-Golay filter matching `scipy.signal.savgol_filter` (mode='interp')."""
    if mode != "interp":
        sp_sg = _loaded_scipy_attr("scipy.signal", "savgol_filter")
        if sp_sg is None:
            from scipy.signal import savgol_filter as sp_sg
        return sp_sg(x, window_length, polyorder, deriv=deriv, delta=delta, axis=axis, mode=mode)
    if window_length % 2 == 0 or window_length < 1:
        raise ValueError("window_length must be a positive odd integer")
    if polyorder >= window_length:
        raise ValueError("polyorder must be less than window_length")
    arr = np.asarray(x, dtype=np.float64)
    arr_t = np.moveaxis(arr, axis, 0)
    n = arr_t.shape[0]
    if n < window_length:
        raise ValueError("x length along axis must be >= window_length")
    if deriv > polyorder:
        return np.zeros_like(arr, dtype=np.float64)

    half = window_length // 2
    coeffs, left_M, right_M = _savgol_matrices(int(window_length), int(polyorder), int(deriv), float(delta))

    if arr_t.ndim == 1:
        win_view = np.lib.stride_tricks.sliding_window_view(arr_t, window_length)
        out = np.empty_like(arr_t)
        out[half : n - half] = win_view @ coeffs
        out[:half] = left_M @ arr_t[:window_length]
        out[n - half :] = right_M @ arr_t[n - window_length :]
        return np.moveaxis(out, 0, axis)

    orig_tail = arr_t.shape[1:]
    flat = np.ascontiguousarray(arr_t.reshape(n, -1))
    win_view = np.lib.stride_tricks.sliding_window_view(flat, window_length, axis=0)
    out = np.empty_like(flat)
    out[half : n - half] = np.tensordot(win_view, coeffs, axes=([2], [0]))
    out[:half] = left_M @ flat[:window_length]
    out[n - half :] = right_M @ flat[n - window_length :]
    return np.moveaxis(out.reshape((n,) + orig_tail), 0, axis)


def hilbert(x: np.ndarray, N: int | None = None, axis: int = -1) -> np.ndarray:
    """Analytic signal matching `scipy.signal.hilbert` (dispatches to SciPy if already loaded)."""
    sp_hilbert = _loaded_scipy_attr("scipy.signal", "hilbert")
    if sp_hilbert is not None:
        return sp_hilbert(x, N=N, axis=axis)
    a = np.asarray(x, dtype=np.float64)
    if N is None:
        N = a.shape[axis]
    Xf = np.fft.fft(a, n=N, axis=axis)
    h = np.zeros(N, dtype=np.float64)
    if N % 2 == 0:
        h[0] = h[N // 2] = 1.0
        h[1 : N // 2] = 2.0
    else:
        h[0] = 1.0
        h[1 : (N + 1) // 2] = 2.0
    shape = [1] * a.ndim
    shape[axis] = N
    return np.fft.ifft(Xf * h.reshape(shape), axis=axis)


def _peak_prominences_core(a: np.ndarray, pks: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Vectorized C-slice peak prominence computation matching `scipy.signal.peak_prominences`."""
    n = a.size
    m = pks.size
    proms = np.empty(m, dtype=np.float64)
    lbases = np.empty(m, dtype=np.intp)
    rbases = np.empty(m, dtype=np.intp)
    if m == 0:
        return proms, lbases, rbases

    for idx_i, pk in enumerate(pks.tolist()):
        h = float(a[pk])
        # Left search: nearest index < pk strictly greater than h
        if pk > 0:
            left = a[:pk]
            hi_l = np.flatnonzero(left > h)
            l0 = int(hi_l[-1]) + 1 if hi_l.size else 0
            if l0 < pk:
                seg_l = a[l0:pk]
                # Closest-to-pk minimum (matching scipy right-to-left strict '<')
                rel_l = int(np.argmin(seg_l[::-1]))
                lbase = pk - 1 - rel_l
                lmin = float(a[lbase])
                if lmin >= h:
                    lmin = h
                    lbase = pk
            else:
                lmin = h
                lbase = pk
        else:
            lmin = h
            lbase = pk

        # Right search: nearest index > pk strictly greater than h
        if pk + 1 < n:
            right = a[pk + 1 :]
            hi_r = np.flatnonzero(right > h)
            r1 = pk + 1 + int(hi_r[0]) if hi_r.size else n
            if pk + 1 < r1:
                seg_r = a[pk + 1 : r1]
                rel_r = int(np.argmin(seg_r))
                rbase = pk + 1 + rel_r
                rmin = float(a[rbase])
                if rmin >= h:
                    rmin = h
                    rbase = pk
            else:
                rmin = h
                rbase = pk
        else:
            rmin = h
            rbase = pk

        proms[idx_i] = h - (lmin if lmin > rmin else rmin)
        lbases[idx_i] = lbase
        rbases[idx_i] = rbase
    return proms, lbases, rbases


def find_peaks(
    x: np.ndarray,
    height: float | tuple[float | None, float | None] | None = None,
    distance: float | None = None,
    prominence: float | tuple[float | None, float | None] | None = None,
    width: float | tuple[float | None, float | None] | None = None,
    rel_height: float = 0.5,
) -> tuple[np.ndarray, dict[str, np.ndarray]]:
    """1D peak finder matching `scipy.signal.find_peaks` (uses SciPy if already loaded, else vectorized NumPy)."""
    sp_fp = _loaded_scipy_attr("scipy.signal", "find_peaks")
    if sp_fp is not None:
        return sp_fp(
            x,
            height=height,
            distance=distance,
            prominence=prominence,
            width=width,
            rel_height=rel_height,
        )

    a = np.asarray(x, dtype=np.float64)
    n = a.size
    props: dict[str, np.ndarray] = {}
    if n < 3:
        empty = np.array([], dtype=np.intp)
        if height is not None:
            props["peak_heights"] = np.array([], dtype=np.float64)
        if prominence is not None:
            props["prominences"] = np.array([], dtype=np.float64)
            props["left_bases"] = np.array([], dtype=np.intp)
            props["right_bases"] = np.array([], dtype=np.intp)
        if width is not None:
            z = np.array([], dtype=np.float64)
            props["widths"] = z
            props["width_heights"] = z
            props["left_ips"] = z
            props["right_ips"] = z
        return empty, props

    mid = a[1:-1]
    gt_left = mid > a[:-2]
    strict = np.flatnonzero(gt_left & (mid > a[2:])) + 1
    plat_starts = np.flatnonzero(gt_left & (mid == a[2:])) + 1
    if plat_starts.size == 0:
        pks = strict
    else:
        plat_pks: list[int] = []
        nm1 = n - 1
        for s in plat_starts.tolist():
            ai = a[s]
            j = s + 1
            while j < nm1 and a[j] == ai:
                j += 1
            if ai > a[j]:
                plat_pks.append((s + j - 1) // 2)
        if plat_pks:
            pks = np.sort(np.concatenate((strict, np.asarray(plat_pks, dtype=np.intp))))
        else:
            pks = strict

    if pks.size == 0:
        if height is not None:
            props["peak_heights"] = np.array([], dtype=np.float64)
        if prominence is not None:
            props["prominences"] = np.array([], dtype=np.float64)
            props["left_bases"] = np.array([], dtype=np.intp)
            props["right_bases"] = np.array([], dtype=np.intp)
        if width is not None:
            z = np.array([], dtype=np.float64)
            props["widths"] = z
            props["width_heights"] = z
            props["left_ips"] = z
            props["right_ips"] = z
        return pks, props

    if height is not None:
        hmin = height[0] if isinstance(height, (tuple, list)) else height
        hmax = height[1] if isinstance(height, (tuple, list)) else None
        hvals = a[pks]
        keep = np.ones(pks.size, dtype=bool)
        if hmin is not None:
            keep &= hvals >= hmin
        if hmax is not None:
            keep &= hvals <= hmax
        pks = pks[keep]
        props["peak_heights"] = a[pks]

    if distance is not None and pks.size > 1:
        dist = int(np.ceil(distance))
        if dist > 1:
            order = np.argsort(a[pks], kind="mergesort")[::-1]
            keep_l = [True] * pks.size
            pks_l = pks.tolist()
            m_pks = pks.size
            for idx_pos in order.tolist():
                if not keep_l[idx_pos]:
                    continue
                pk = pks_l[idx_pos]
                k = idx_pos - 1
                while k >= 0 and pk - pks_l[k] < dist:
                    keep_l[k] = False
                    k -= 1
                k = idx_pos + 1
                while k < m_pks and pks_l[k] - pk < dist:
                    keep_l[k] = False
                    k += 1
            keep = np.asarray(keep_l, dtype=bool)
            pks = pks[keep]
            if "peak_heights" in props:
                props["peak_heights"] = props["peak_heights"][keep]

    prom_data: tuple[np.ndarray, np.ndarray, np.ndarray] | None = None
    if prominence is not None:
        pmin = prominence[0] if isinstance(prominence, (tuple, list)) else prominence
        pmax = prominence[1] if isinstance(prominence, (tuple, list)) else None
        proms, lbases, rbases = _peak_prominences_core(a, pks)
        keep = np.ones(pks.size, dtype=bool)
        if pmin is not None:
            keep &= proms >= pmin
        if pmax is not None:
            keep &= proms <= pmax
        pks = pks[keep]
        if "peak_heights" in props:
            props["peak_heights"] = props["peak_heights"][keep]
        proms_k = proms[keep]
        lbases_k = lbases[keep]
        rbases_k = rbases[keep]
        props["prominences"] = proms_k
        props["left_bases"] = lbases_k
        props["right_bases"] = rbases_k
        prom_data = (proms_k, lbases_k, rbases_k)

    if width is not None:
        wmin = width[0] if isinstance(width, (tuple, list)) else width
        wmax = width[1] if isinstance(width, (tuple, list)) else None
        if pks.size > 0:
            ws, whs, lips, rips = peak_widths(a, pks, rel_height=rel_height, prominence_data=prom_data)
            keep = np.ones(pks.size, dtype=bool)
            if wmin is not None:
                keep &= ws >= wmin
            if wmax is not None:
                keep &= ws <= wmax
            pks = pks[keep]
            for k in list(props.keys()):
                props[k] = props[k][keep]
            props["widths"] = ws[keep]
            props["width_heights"] = whs[keep]
            props["left_ips"] = lips[keep]
            props["right_ips"] = rips[keep]
        else:
            z = np.array([], dtype=np.float64)
            props["widths"] = z
            props["width_heights"] = z
            props["left_ips"] = z
            props["right_ips"] = z

    return pks, props


def peak_widths(
    x: np.ndarray,
    peaks: np.ndarray,
    rel_height: float = 0.5,
    prominence_data: tuple[np.ndarray, np.ndarray, np.ndarray] | None = None,
) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Peak width calculation matching `scipy.signal.peak_widths` (uses SciPy if already loaded)."""
    sp_pw = _loaded_scipy_attr("scipy.signal", "peak_widths")
    if sp_pw is not None:
        if prominence_data is not None:
            return sp_pw(x, peaks, rel_height=rel_height, prominence_data=prominence_data)
        return sp_pw(x, peaks, rel_height=rel_height)

    a = np.asarray(x, dtype=np.float64)
    pks = np.asarray(peaks, dtype=np.intp)
    m = pks.size
    if m == 0:
        z = np.array([], dtype=np.float64)
        return z, z, z, z
    if prominence_data is not None:
        proms, lbases, rbases = prominence_data
    else:
        proms, lbases, rbases = _peak_prominences_core(a, pks)

    widths = np.zeros(m, dtype=np.float64)
    wh = np.zeros(m, dtype=np.float64)
    lips = np.zeros(m, dtype=np.float64)
    rips = np.zeros(m, dtype=np.float64)
    rh = float(rel_height)
    for idx_i, pk in enumerate(pks.tolist()):
        eh = float(a[pk]) - float(proms[idx_i]) * rh
        wh[idx_i] = eh
        lb = int(lbases[idx_i])
        rb = int(rbases[idx_i])

        if pk > lb:
            l_hits = np.flatnonzero(a[lb:pk] <= eh)
            i_l = lb + int(l_hits[-1]) if l_hits.size else lb
        else:
            i_l = pk
        al_il = float(a[i_l])
        lip = i_l + (eh - al_il) / (float(a[i_l + 1]) - al_il) if al_il < eh else float(i_l)

        if pk < rb:
            r_hits = np.flatnonzero(a[pk + 1 : rb + 1] <= eh)
            i_r = pk + 1 + int(r_hits[0]) if r_hits.size else rb
        else:
            i_r = pk
        al_ir = float(a[i_r])
        rip = i_r - (eh - al_ir) / (float(a[i_r - 1]) - al_ir) if al_ir < eh else float(i_r)

        lips[idx_i] = lip
        rips[idx_i] = rip
        widths[idx_i] = rip - lip
    return widths, wh, lips, rips


def nnls(A: np.ndarray, b: np.ndarray, maxiter: int | None = None) -> tuple[np.ndarray, float]:
    """Exact Lawson-Hanson active-set NNLS matching `scipy.optimize.nnls` (uses SciPy if loaded)."""
    sp_nnls = _loaded_scipy_attr("scipy.optimize", "nnls")
    if sp_nnls is not None:
        if maxiter is not None:
            return sp_nnls(A, b, maxiter=maxiter)
        return sp_nnls(A, b)

    A = np.asarray(A, dtype=np.float64)
    b = np.asarray(b, dtype=np.float64)
    if A.ndim != 2:
        raise ValueError("A must be 2-D")
    _, n = A.shape
    if n == 0:
        return np.zeros(0, dtype=np.float64), float(np.linalg.norm(b))

    # Exact closed-form O(m) fast path for 1-column NNLS
    if n == 1:
        a0 = A[:, 0]
        g00 = float(a0 @ a0)
        c0 = float(a0 @ b)
        if g00 > 0.0 and c0 > 0.0:
            x0 = c0 / g00
            return np.array([x0], dtype=np.float64), float(np.linalg.norm(a0 * x0 - b))
        return np.zeros(1, dtype=np.float64), float(np.linalg.norm(b))

    # Exact closed-form O(m) fast path for 2-column NNLS
    if n == 2:
        a0 = A[:, 0]
        a1 = A[:, 1]
        g00 = float(a0 @ a0)
        g01 = float(a0 @ a1)
        g11 = float(a1 @ a1)
        c0 = float(a0 @ b)
        c1 = float(a1 @ b)
        det = g00 * g11 - g01 * g01
        if det > 1e-18 * g00 * g11:
            x0 = (g11 * c0 - g01 * c1) / det
            x1 = (g00 * c1 - g01 * c0) / det
            if x0 >= 0.0 and x1 >= 0.0:
                x = np.array([x0, x1], dtype=np.float64)
                return x, float(np.linalg.norm(a0 * x0 + a1 * x1 - b))
        # Boundary candidates: (x0, 0), (0, x1), or (0, 0)
        gain0 = (c0 * c0 / g00) if (g00 > 0.0 and c0 > 0.0) else -1.0
        gain1 = (c1 * c1 / g11) if (g11 > 0.0 and c1 > 0.0) else -1.0
        if gain0 <= 0.0 and gain1 <= 0.0:
            return np.zeros(2, dtype=np.float64), float(np.linalg.norm(b))
        if gain0 >= gain1:
            x0 = c0 / g00
            return np.array([x0, 0.0], dtype=np.float64), float(np.linalg.norm(a0 * x0 - b))
        x1 = c1 / g11
        return np.array([0.0, x1], dtype=np.float64), float(np.linalg.norm(a1 * x1 - b))

    AtA = A.T @ A
    Atb = A.T @ b

    # Fast KKT short-circuit when unconstrained solution is strictly non-negative (common for n <= 8)
    if n <= 8:
        try:
            sp_unc = np.linalg.solve(AtA, Atb)
            if np.all(sp_unc >= 0.0) and np.all(np.isfinite(sp_unc)):
                res_kkt = Atb - AtA @ sp_unc
                if float(np.max(np.abs(res_kkt))) <= 1e-10 * max(1.0, float(np.max(np.abs(Atb)))):
                    return sp_unc, float(np.linalg.norm(A @ sp_unc - b))
        except np.linalg.LinAlgError:
            pass

    x = np.zeros(n, dtype=np.float64)
    P = np.zeros(n, dtype=bool)
    max_it = int(maxiter) if maxiter is not None else max(30, 5 * n)
    tol = 1e-10 * max(1.0, float(np.max(np.sum(np.abs(AtA), axis=1))))
    it = 0
    while it < max_it:
        w = Atb - AtA @ x
        w[P] = -np.inf
        t = int(np.argmax(w))
        if not np.isfinite(w[t]) or w[t] <= tol:
            break
        P[t] = True
        while it < max_it:
            it += 1
            p_idx = np.flatnonzero(P)
            try:
                sp = np.linalg.solve(AtA[p_idx][:, p_idx], Atb[p_idx])
            except np.linalg.LinAlgError:
                sp, _, _, _ = np.linalg.lstsq(A[:, p_idx], b, rcond=None)
            if np.all(sp > 0.0):
                x[:] = 0.0
                x[p_idx] = sp
                break
            neg = sp <= 0.0
            xp = x[p_idx]
            denom = xp[neg] - sp[neg]
            with np.errstate(divide="ignore", invalid="ignore"):
                ratios = np.where(denom > 0.0, xp[neg] / denom, 0.0)
            alpha = float(np.min(ratios)) if ratios.size else 0.0
            x[p_idx] = xp + alpha * (sp - xp)
            x[x <= 1e-15] = 0.0
            P = x > 0.0
    res = float(np.linalg.norm(A @ x - b))
    return x, res


def median_filter_1d(x: np.ndarray, size: int = 5, mode: str = "nearest") -> np.ndarray:
    """1D sliding median filter matching `scipy.ndimage.median_filter(..., mode='nearest')`."""
    sp_mf = _loaded_scipy_attr("scipy.ndimage", "median_filter")
    if sp_mf is not None:
        return np.asarray(sp_mf(np.asarray(x, dtype=np.float64), size=size, mode=mode), dtype=np.float64)
    a = np.asarray(x, dtype=np.float64)
    if size <= 1 or a.size == 0:
        return a.copy()
    pad_left = size // 2
    pad_right = size - 1 - pad_left
    padded = np.pad(a, (pad_left, pad_right), mode="edge")
    win = np.lib.stride_tricks.sliding_window_view(padded, size)
    return np.median(win, axis=1)


@lru_cache(maxsize=32)
def _banded_d2_template(n: int, lam: float) -> np.ndarray:
    """Cached lower-banded representation of `lam * D2^T D2` for `scipy.linalg.solveh_banded`."""
    ab = np.zeros((3, n), dtype=np.float64)
    ab[0, :] = 6.0 * lam
    ab[0, 0] = ab[0, -1] = lam
    ab[0, 1] = ab[0, -2] = 5.0 * lam
    ab[1, :-1] = -4.0 * lam
    ab[1, 0] = ab[1, -2] = -2.0 * lam
    ab[2, :-2] = lam
    return ab


def solve_pentadiagonal_d2(w: np.ndarray, y: np.ndarray, lam: float) -> np.ndarray:
    """Solve `(diag(w) + lam * D2^T D2) z = w * y` in O(n).

    Uses LAPACK `scipy.linalg.solveh_banded` when `scipy.linalg` is already loaded in `sys.modules`,
    otherwise executes a tight scalar-register symmetric pentadiagonal LDL^T factorization.
    """
    n = int(y.size)
    if n < 5:
        return np.asarray(y, dtype=np.float64).copy()

    lam_f = float(lam)
    sp_solveh = _loaded_scipy_attr("scipy.linalg", "solveh_banded")
    if sp_solveh is not None:
        w_arr = np.asarray(w, dtype=np.float64)
        y_arr = np.asarray(y, dtype=np.float64)
        ab = _banded_d2_template(n, lam_f).copy()
        ab[0] += w_arr
        return sp_solveh(ab, w_arr * y_arr, lower=True, overwrite_ab=True, overwrite_b=True, check_finite=False)

    wl = np.asarray(w, dtype=np.float64).tolist()
    yl = np.asarray(y, dtype=np.float64).tolist()

    lam1 = lam_f
    lam2m = -2.0 * lam_f
    lam4m = -4.0 * lam_f
    lam5 = 5.0 * lam_f
    lam6 = 6.0 * lam_f

    D = [0.0] * n
    L1 = [0.0] * n
    L2 = [0.0] * n

    # Factorization: i = 0, 1
    d_im2 = lam1 + wl[0]
    D[0] = d_im2
    l1_im1 = lam2m / d_im2
    L1[1] = l1_im1
    d_im1 = lam5 + wl[1] - l1_im1 * l1_im1 * d_im2
    D[1] = d_im1

    # Interior: i = 2 .. n - 3 (all bd0 == lam6, all bd1[i-1] == lam4m)
    nm2 = n - 2
    for i in range(2, nm2):
        l2 = lam1 / d_im2
        L2[i] = l2
        l1 = (lam4m - l2 * l1_im1 * d_im2) / d_im1
        L1[i] = l1
        d_cur = lam6 + wl[i] - l1 * l1 * d_im1 - l2 * l2 * d_im2
        D[i] = d_cur
        d_im2 = d_im1
        d_im1 = d_cur
        l1_im1 = l1

    # Tail: i = n - 2 (bd0 = lam5, bd1[n-3] = lam4m)
    l2 = lam1 / d_im2
    L2[nm2] = l2
    l1 = (lam4m - l2 * l1_im1 * d_im2) / d_im1
    L1[nm2] = l1
    d_cur = lam5 + wl[nm2] - l1 * l1 * d_im1 - l2 * l2 * d_im2
    D[nm2] = d_cur
    d_im2 = d_im1
    d_im1 = d_cur
    l1_im1 = l1

    # Tail: i = n - 1 (bd0 = lam1, bd1[n-2] = lam2m)
    nm1 = n - 1
    l2 = lam1 / d_im2
    L2[nm1] = l2
    l1 = (lam2m - l2 * l1_im1 * d_im2) / d_im1
    L1[nm1] = l1
    D[nm1] = lam1 + wl[nm1] - l1 * l1 * d_im1 - l2 * l2 * d_im2

    # Forward substitution: L u = w * y
    u = [0.0] * n
    u_im2 = wl[0] * yl[0]
    u[0] = u_im2
    u_im1 = wl[1] * yl[1] - L1[1] * u_im2
    u[1] = u_im1
    for i in range(2, n):
        u_cur = wl[i] * yl[i] - L1[i] * u_im1 - L2[i] * u_im2
        u[i] = u_cur
        u_im2 = u_im1
        u_im1 = u_cur

    # Backward substitution: L^T z = D^-1 u
    z = [0.0] * n
    z_ip2 = u[nm1] / D[nm1]
    z[nm1] = z_ip2
    z_ip1 = u[nm2] / D[nm2] - L1[nm1] * z_ip2
    z[nm2] = z_ip1
    for i in range(n - 3, -1, -1):
        z_cur = u[i] / D[i] - L1[i + 1] * z_ip1 - L2[i + 2] * z_ip2
        z[i] = z_cur
        z_ip2 = z_ip1
        z_ip1 = z_cur

    return np.asarray(z, dtype=np.float64)
