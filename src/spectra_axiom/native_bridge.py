"""Native C11 physics kernel bridge (ctypes) with seamless NumPy/SciPy fallback.

Loads the compiled zero-dependency C11 shared library (``libspectra_axiom_core.so``
on Linux, ``spectra_axiom_core.dll`` on Windows, ``libspectra_axiom_core.dylib`` on
macOS) when present, exposing exact electromagnetic, optical-inversion, 2x2 Abeles
thin-film tomography, Levenberg-Marquardt Voigt deconvolution, and OpenMP FPA
hyperspectral mapping at native compiled speed.
"""

from __future__ import annotations

import ctypes
import os
import sys
from pathlib import Path
from typing import Optional, Tuple

import numpy as np

_LIB_HANDLE: Optional[ctypes.CDLL] = None
_LIB_PATH: Optional[str] = None
_LIB_SEARCHED: bool = False


def _candidate_library_paths() -> list[Path]:
    names = []
    if sys.platform.startswith("win"):
        names = ["spectra_axiom_core.dll", "libspectra_axiom_core.dll"]
    elif sys.platform == "darwin":
        names = ["libspectra_axiom_core.dylib", "libspectra_axiom_core.so"]
    else:
        names = ["libspectra_axiom_core.so", "spectra_axiom_core.so"]

    paths: list[Path] = []
    env_path = os.environ.get("SPECTRA_AXIOM_NATIVE_LIB", "").strip()
    if env_path:
        paths.append(Path(env_path))

    # PyInstaller one-file bundle directory
    meipass = getattr(sys, "_MEIPASS", None)
    if meipass:
        mp = Path(meipass)
        for nm in names:
            paths.append(mp / nm)
            paths.append(mp / "native" / nm)

    here = Path(__file__).resolve().parent
    repo_root = here.parent.parent
    search_dirs = [
        here,
        here / "native",
        repo_root / "native" / "build",
        repo_root / "native",
    ]
    for d in search_dirs:
        for nm in names:
            paths.append(d / nm)
    return paths


def _configure_signatures(lib: ctypes.CDLL) -> None:
    c_dp = ctypes.POINTER(ctypes.c_double)
    c_fp = ctypes.POINTER(ctypes.c_float)
    c_i32p = ctypes.POINTER(ctypes.c_int32)
    c_i32 = ctypes.c_int32
    c_dbl = ctypes.c_double

    lib.sa_core_version.argtypes = []
    lib.sa_core_version.restype = c_i32

    lib.sa_hilbert_transform.argtypes = [c_dp, c_i32, c_dp, c_dp, c_dp, c_i32]
    lib.sa_hilbert_transform.restype = c_i32

    lib.sa_fresnel_atr_forward.argtypes = [c_dp, c_dp, c_i32, c_dbl, c_dbl, c_dp, c_dp]
    lib.sa_fresnel_atr_forward.restype = c_i32

    lib.sa_fresnel_kk_invert.argtypes = [
        c_dp, c_dp, c_i32, c_dbl, c_dbl, c_dbl, c_i32, c_dbl,
        c_dp, c_dp, c_dp, c_dp, c_dp, c_dp, c_dp,
    ]
    lib.sa_fresnel_kk_invert.restype = c_i32

    lib.sa_fresnel_2layer_forward.argtypes = [
        c_dp, c_dp, c_dp, c_dp, c_dp, c_i32, c_dbl, c_dbl, c_dbl, c_dp,
    ]
    lib.sa_fresnel_2layer_forward.restype = c_i32

    lib.sa_depth_tomography_2layer.argtypes = [
        c_dp, c_dp, c_dp, c_i32,
        c_dp, c_dp, c_dp, c_dp,
        c_dbl, c_dbl, c_dbl,
        c_dp, c_i32, c_dp, c_dp, c_dp,
    ]
    lib.sa_depth_tomography_2layer.restype = c_i32

    lib.sa_lorentz_voigt_fit.argtypes = [
        c_dp, c_dp, c_i32,
        c_dp, c_i32, c_i32,
        c_dp, c_dp, c_dp,
    ]
    lib.sa_lorentz_voigt_fit.restype = c_i32

    lib.sa_kk_phase_scan.argtypes = [c_dp, c_i32, c_dp, c_dp, c_dp]
    lib.sa_kk_phase_scan.restype = c_i32

    lib.sa_condition_fast.argtypes = [c_dp, c_i32, c_i32, c_dp, c_dp]
    lib.sa_condition_fast.restype = c_i32

    lib.sa_hyperspectral_fpa_map.argtypes = [
        c_fp, c_i32, c_i32, c_dp, c_fp, c_i32,
        c_i32p, c_fp, c_fp, c_fp, c_fp, c_fp,
    ]
    lib.sa_hyperspectral_fpa_map.restype = c_i32


def load_native_library(force_reload: bool = False) -> Optional[ctypes.CDLL]:
    """Load the compiled C11 physics core if available, caching the handle."""
    global _LIB_HANDLE, _LIB_PATH, _LIB_SEARCHED
    if _LIB_SEARCHED and not force_reload:
        return _LIB_HANDLE

    _LIB_SEARCHED = True
    _LIB_HANDLE = None
    _LIB_PATH = None
    for cand in _candidate_library_paths():
        try:
            resolved = cand.resolve()
        except Exception:
            continue
        if resolved.is_file():
            try:
                lib = ctypes.CDLL(str(resolved))
                _configure_signatures(lib)
                if int(lib.sa_core_version()) != 10000:
                    continue
                _LIB_HANDLE = lib
                _LIB_PATH = str(resolved)
                return _LIB_HANDLE
            except Exception:
                continue
    return None


def native_backend_info() -> dict:
    """Return runtime status of the compiled C11 physics core."""
    lib = load_native_library()
    if lib is not None:
        return {
            "available": True,
            "backend": "native_c11",
            "abi_version": int(lib.sa_core_version()),
            "library_path": _LIB_PATH,
        }
    return {
        "available": False,
        "backend": "numpy_fallback",
        "abi_version": None,
        "library_path": None,
    }


def _next_pow2(m: int) -> int:
    p = 1
    while p < m:
        p <<= 1
    return p


def c_fresnel_atr_forward(
    n_arr: np.ndarray,
    k_arr: np.ndarray,
    n_crystal: float = 2.417,
    theta_deg: float = 45.0,
    force_python: bool = False,
) -> Tuple[np.ndarray, np.ndarray, str]:
    """Exact unpolarized Fresnel ATR reflectance R(nu) and absorbance A(nu)."""
    na = np.ascontiguousarray(n_arr, dtype=np.float64)
    ka = np.ascontiguousarray(k_arr, dtype=np.float64)
    n = int(na.size)
    lib = None if force_python else load_native_library()
    if lib is not None:
        out_r = np.empty(n, dtype=np.float64)
        out_a = np.empty(n, dtype=np.float64)
        rc = lib.sa_fresnel_atr_forward(
            na.ctypes.data_as(ctypes.POINTER(ctypes.c_double)),
            ka.ctypes.data_as(ctypes.POINTER(ctypes.c_double)),
            n, float(n_crystal), float(theta_deg),
            out_r.ctypes.data_as(ctypes.POINTER(ctypes.c_double)),
            out_a.ctypes.data_as(ctypes.POINTER(ctypes.c_double)),
        )
        if rc == 0:
            return out_r, out_a, "native_c11"

    # Pure-NumPy fallback
    rad = np.deg2rad(theta_deg)
    sin_t, cos_t = np.sin(rad), np.cos(rad)
    n_hat = np.maximum(na, 0.05) + 1j * np.maximum(ka, 0.0)
    n_hat2 = n_hat * n_hat
    kz2 = np.sqrt(n_hat2 - (n_crystal * sin_t) ** 2)
    kz2 = np.where(kz2.imag < 0, -kz2, kz2)
    kz1 = n_crystal * cos_t
    rs = (kz1 - kz2) / (kz1 + kz2)
    rp = (n_hat2 * cos_t - n_crystal * kz2) / (n_hat2 * cos_t + n_crystal * kz2)
    R = np.clip(0.5 * (np.abs(rs) ** 2 + np.abs(rp) ** 2), 1e-9, 1.0)
    return R, -np.log10(R), "numpy_fallback"


def c_fresnel_kk_invert(
    wn: np.ndarray,
    abs_obs: np.ndarray,
    n_crystal: float = 2.417,
    theta_deg: float = 45.0,
    n_inf: float = 1.50,
    max_iter: int = 30,
    tol: float = 1e-5,
    force_python: bool = False,
) -> dict:
    """Exact Bertie-Eysel / Yamamoto-Ishida complex reflection-phase KK ATR inversion."""
    w = np.ascontiguousarray(wn, dtype=np.float64)
    a = np.ascontiguousarray(abs_obs, dtype=np.float64)
    n = int(w.size)
    lib = None if force_python else load_native_library()
    if lib is not None:
        out_n = np.empty(n, dtype=np.float64)
        out_k = np.empty(n, dtype=np.float64)
        out_er = np.empty(n, dtype=np.float64)
        out_ei = np.empty(n, dtype=np.float64)
        out_lf = np.empty(n, dtype=np.float64)
        out_ar = np.empty(n, dtype=np.float64)
        n_pow2 = _next_pow2(2 * n)
        work = np.empty(4 * n_pow2 + 4 * n, dtype=np.float64)
        iters = lib.sa_fresnel_kk_invert(
            w.ctypes.data_as(ctypes.POINTER(ctypes.c_double)),
            a.ctypes.data_as(ctypes.POINTER(ctypes.c_double)),
            n, float(n_crystal), float(theta_deg), float(n_inf),
            int(max_iter), float(tol),
            out_n.ctypes.data_as(ctypes.POINTER(ctypes.c_double)),
            out_k.ctypes.data_as(ctypes.POINTER(ctypes.c_double)),
            out_er.ctypes.data_as(ctypes.POINTER(ctypes.c_double)),
            out_ei.ctypes.data_as(ctypes.POINTER(ctypes.c_double)),
            out_lf.ctypes.data_as(ctypes.POINTER(ctypes.c_double)),
            out_ar.ctypes.data_as(ctypes.POINTER(ctypes.c_double)),
            work.ctypes.data_as(ctypes.POINTER(ctypes.c_double)),
        )
        if iters >= 0:
            return {
                "n": out_n,
                "k": out_k,
                "eps_re": out_er,
                "eps_im": out_ei,
                "loss_fn": out_lf,
                "abs_recon": out_ar,
                "iterations": int(iters),
                "backend": "native_c11",
            }

    # Pure-NumPy / SciPy fallback using identical Bertie-Eysel complex phase KK math
    from scipy.signal import hilbert

    rad = np.deg2rad(theta_deg)
    sin_t, cos_t = np.sin(rad), np.cos(rad)
    n1s2 = (n_crystal * sin_t) ** 2
    kz1 = n_crystal * cos_t
    phase_sign = 1.0 if w[-1] >= w[0] else -1.0
    tir_diff = n1s2 - n_inf * n_inf
    phi_inf = -2.0 * np.arctan2(np.sqrt(max(0.0, tir_diff)), kz1) if tir_diff > 0 else 0.0

    R_unpol = np.clip(np.power(10.0, -np.maximum(a, 0.0)), 1e-9, 1.0)
    R_s = np.clip(0.5 * (-1.0 + np.sqrt(1.0 + 8.0 * R_unpol)), 1e-8, 1.0)
    n_cur = np.full(n, n_inf, dtype=np.float64)
    k_cur = np.full(n, 0.01, dtype=np.float64)
    anchor_cnt = max(4, n // 20)
    it_done = 0
    n_pow2 = _next_pow2(2 * n)
    pad = (n_pow2 - n) // 2
    mirror_len = min(n, pad)
    taper_idx = np.arange(1, mirror_len + 1, dtype=np.float64)
    taper = 0.5 * (1.0 + np.cos(np.pi * taper_idx / float(mirror_len + 1)))
    left_src = np.minimum(np.arange(1, mirror_len + 1), n - 1)
    right_src = np.maximum(n - 1 - np.arange(1, mirror_len + 1), 0)
    right_slots = min(mirror_len, n_pow2 - (pad + n))

    for it in range(max_iter):
        it_done = it + 1
        ln_r = 0.5 * np.log(np.maximum(R_s, 1e-12))
        padded = np.zeros(n_pow2, dtype=np.float64)
        padded[pad : pad + n] = ln_r
        if mirror_len > 0:
            padded[pad - np.arange(1, mirror_len + 1)] = ln_r[left_src] * taper
            if right_slots > 0:
                padded[pad + n : pad + n + right_slots] = ln_r[right_src[:right_slots]] * taper[:right_slots]
        h_phi = np.imag(hilbert(padded))[pad : pad + n]
        h_anc = float(np.mean(h_phi[-anchor_cnt:] if w[-1] >= w[0] else h_phi[:anchor_cnt]))
        phi = phi_inf + phase_sign * (h_phi - h_anc)
        r_cpx = np.sqrt(np.maximum(R_s, 1e-12)) * np.exp(1j * phi)
        kz2 = kz1 * (1.0 - r_cpx) / (1.0 + r_cpx)
        nh_new = np.sqrt(n1s2 + kz2 * kz2)
        nh_new = np.where(nh_new.real < 0, -nh_new, nh_new)
        n_new = np.maximum(nh_new.real, 0.05)
        k_new = np.clip(nh_new.imag, 0.0, 6.0)
        n_cur = n_new if it == 0 else (0.70 * n_new + 0.30 * n_cur)
        k_cur = k_new if it == 0 else (0.70 * k_new + 0.30 * k_cur)

        nh_c = n_cur + 1j * k_cur
        nh_c2 = nh_c * nh_c
        kz2_c = np.sqrt(nh_c2 - n1s2)
        kz2_c = np.where(kz2_c.imag < 0, -kz2_c, kz2_c)
        rs_c = (kz1 - kz2_c) / (kz1 + kz2_c)
        rp_c = (nh_c2 * cos_t - n_crystal * kz2_c) / (nh_c2 * cos_t + n_crystal * kz2_c)
        Rs_c = np.abs(rs_c) ** 2
        Ru_c = np.maximum(0.5 * (Rs_c + np.abs(rp_c) ** 2), 1e-12)
        R_s_new = np.clip(R_unpol * np.clip(Rs_c / Ru_c, 0.2, 2.0), 1e-10, 1.0)
        if float(np.max(np.abs(R_s_new - R_s))) < tol:
            break
        R_s = 0.70 * R_s_new + 0.30 * R_s

    eps_re = n_cur * n_cur - k_cur * k_cur
    eps_im = 2.0 * n_cur * k_cur
    loss_fn = eps_im / np.maximum(eps_re * eps_re + eps_im * eps_im, 1e-12)
    _, abs_recon, _ = c_fresnel_atr_forward(n_cur, k_cur, n_crystal, theta_deg, force_python=True)
    return {
        "n": n_cur,
        "k": k_cur,
        "eps_re": eps_re,
        "eps_im": eps_im,
        "loss_fn": loss_fn,
        "abs_recon": abs_recon,
        "iterations": it_done,
        "backend": "numpy_fallback",
    }


def c_fresnel_2layer_forward(
    wn: np.ndarray,
    na: np.ndarray,
    ka: np.ndarray,
    nb: np.ndarray,
    kb: np.ndarray,
    d_um: float,
    n_crystal: float = 2.417,
    theta_deg: float = 45.0,
    force_python: bool = False,
) -> Tuple[np.ndarray, str]:
    """Exact 2x2 Abeles complex thin-film ATR forward model (Layer A over semi-infinite B)."""
    w = np.ascontiguousarray(wn, dtype=np.float64)
    na_c = np.ascontiguousarray(na, dtype=np.float64)
    ka_c = np.ascontiguousarray(ka, dtype=np.float64)
    nb_c = np.ascontiguousarray(nb, dtype=np.float64)
    kb_c = np.ascontiguousarray(kb, dtype=np.float64)
    n = int(w.size)
    lib = None if force_python else load_native_library()
    if lib is not None:
        out_a = np.empty(n, dtype=np.float64)
        rc = lib.sa_fresnel_2layer_forward(
            w.ctypes.data_as(ctypes.POINTER(ctypes.c_double)),
            na_c.ctypes.data_as(ctypes.POINTER(ctypes.c_double)),
            ka_c.ctypes.data_as(ctypes.POINTER(ctypes.c_double)),
            nb_c.ctypes.data_as(ctypes.POINTER(ctypes.c_double)),
            kb_c.ctypes.data_as(ctypes.POINTER(ctypes.c_double)),
            n, float(d_um), float(n_crystal), float(theta_deg),
            out_a.ctypes.data_as(ctypes.POINTER(ctypes.c_double)),
        )
        if rc == 0:
            return out_a, "native_c11"

    # Pure-NumPy fallback
    if d_um <= 1e-6:
        _, a_b, _ = c_fresnel_atr_forward(nb_c, kb_c, n_crystal, theta_deg, force_python=True)
        return a_b, "numpy_fallback"
    rad = np.deg2rad(theta_deg)
    sin_t, cos_t = np.sin(rad), np.cos(rad)
    n0s2 = (n_crystal * sin_t) ** 2
    ea = (np.maximum(na_c, 0.05) + 1j * np.maximum(ka_c, 0.0)) ** 2
    eb = (np.maximum(nb_c, 0.05) + 1j * np.maximum(kb_c, 0.0)) ** 2
    kza = np.sqrt(ea - n0s2)
    kza = np.where(kza.imag < 0, -kza, kza)
    kzb = np.sqrt(eb - n0s2)
    kzb = np.where(kzb.imag < 0, -kzb, kzb)
    kz0 = n_crystal * cos_t
    e2ib = np.exp(1j * 4.0 * np.pi * w * (d_um * 1e-4) * kza)

    r01s = (kz0 - kza) / (kz0 + kza)
    r12s = (kza - kzb) / (kza + kzb)
    rs = (r01s + r12s * e2ib) / (1.0 + r01s * r12s * e2ib)

    e0 = n_crystal * n_crystal
    r01p = (ea * kz0 - e0 * kza) / (ea * kz0 + e0 * kza)
    r12p = (eb * kza - ea * kzb) / (eb * kza + ea * kzb)
    rp = (r01p + r12p * e2ib) / (1.0 + r01p * r12p * e2ib)

    R = np.clip(0.5 * (np.abs(rs) ** 2 + np.abs(rp) ** 2), 1e-9, 1.0)
    return -np.log10(R), "numpy_fallback"


def c_depth_tomography_2layer(
    wn: np.ndarray,
    obs_ge: np.ndarray,
    obs_di: np.ndarray,
    na: np.ndarray,
    ka: np.ndarray,
    nb: np.ndarray,
    kb: np.ndarray,
    n_ge: float = 4.00,
    n_di: float = 2.417,
    theta_deg: float = 45.0,
    z_grid_um: Optional[np.ndarray] = None,
    force_python: bool = False,
) -> dict:
    """Exact 2-layer dual-crystal ATR 3D Virtual Microtome depth inversion."""
    w = np.ascontiguousarray(wn, dtype=np.float64)
    og = np.ascontiguousarray(obs_ge, dtype=np.float64)
    od = np.ascontiguousarray(obs_di, dtype=np.float64)
    na_c = np.ascontiguousarray(na, dtype=np.float64)
    ka_c = np.ascontiguousarray(ka, dtype=np.float64)
    nb_c = np.ascontiguousarray(nb, dtype=np.float64)
    kb_c = np.ascontiguousarray(kb, dtype=np.float64)
    if z_grid_um is None:
        z_grid = np.linspace(0.0, 4.0, 25, dtype=np.float64)
    else:
        z_grid = np.ascontiguousarray(z_grid_um, dtype=np.float64)
    n = int(w.size)
    nz = int(z_grid.size)

    lib = None if force_python else load_native_library()
    if lib is not None:
        c_prof = np.empty(nz, dtype=np.float64)
        summary = np.empty(8, dtype=np.float64)
        work = np.empty(6 * n, dtype=np.float64)
        cls = lib.sa_depth_tomography_2layer(
            w.ctypes.data_as(ctypes.POINTER(ctypes.c_double)),
            og.ctypes.data_as(ctypes.POINTER(ctypes.c_double)),
            od.ctypes.data_as(ctypes.POINTER(ctypes.c_double)),
            n,
            na_c.ctypes.data_as(ctypes.POINTER(ctypes.c_double)),
            ka_c.ctypes.data_as(ctypes.POINTER(ctypes.c_double)),
            nb_c.ctypes.data_as(ctypes.POINTER(ctypes.c_double)),
            kb_c.ctypes.data_as(ctypes.POINTER(ctypes.c_double)),
            float(n_ge), float(n_di), float(theta_deg),
            z_grid.ctypes.data_as(ctypes.POINTER(ctypes.c_double)),
            nz,
            c_prof.ctypes.data_as(ctypes.POINTER(ctypes.c_double)),
            summary.ctypes.data_as(ctypes.POINTER(ctypes.c_double)),
            work.ctypes.data_as(ctypes.POINTER(ctypes.c_double)),
        )
        if cls >= 0:
            cls_names = ["HOMOGENEOUS_BULK", "OVERLAYER_SURFACE", "BURIED_SUBLAYER"]
            mse_ov, mse_hom, mse_bu = float(summary[5]), float(summary[6]), float(summary[7])
            loss_best = min(mse_ov, mse_hom, mse_bu)
            var_tot = max(float(np.var(og) + np.var(od)), 1e-12)
            r2_hom = float(1.0 - mse_hom / var_tot)
            return {
                "stratigraphy_class": cls_names[cls] if 0 <= cls <= 2 else "HOMOGENEOUS_BULK",
                "thickness_um": float(summary[1]),
                "bulk_fraction": float(summary[2]),
                "r2_ge": float(summary[3]),
                "r2_di": float(summary[4]),
                "r2_homog": r2_hom,
                "loss_best": loss_best,
                "loss_homog": mse_hom,
                "z_grid_um": z_grid,
                "c_profile": c_prof,
                "backend": "native_c11",
            }

    # Pure-NumPy fallback mirroring C11 exact 2-layer Abeles search
    def _loss(pred_g, pred_d):
        sg = float(np.dot(pred_g, og) / max(float(np.dot(pred_g, pred_g)), 1e-12))
        sd = float(np.dot(pred_d, od) / max(float(np.dot(pred_d, pred_d)), 1e-12))
        sg, sd = max(sg, 0.0), max(sd, 0.0)
        return float(np.mean((og - sg * pred_g) ** 2) + np.mean((od - sd * pred_d) ** 2))

    def _r2(y, p):
        s = max(float(np.dot(p, y) / max(float(np.dot(p, p)), 1e-12)), 0.0)
        ss_res = float(np.sum((y - s * p) ** 2))
        ss_tot = float(np.sum((y - float(np.mean(y))) ** 2))
        return 1.0 - ss_res / max(ss_tot, 1e-12)

    best_hom_l, best_f, best_hom_r2 = 1e30, 0.5, 0.0
    for f in np.linspace(0.05, 0.95, 19):
        nm = f * na_c + (1.0 - f) * nb_c
        km = f * ka_c + (1.0 - f) * kb_c
        _, pg, _ = c_fresnel_atr_forward(nm, km, n_ge, theta_deg, force_python=True)
        _, pd, _ = c_fresnel_atr_forward(nm, km, n_di, theta_deg, force_python=True)
        lv = _loss(pg, pd)
        if lv < best_hom_l:
            best_hom_l, best_f = lv, float(f)
            best_hom_r2 = 0.5 * (_r2(og, pg) + _r2(od, pd))

    d_grid = np.concatenate([[0.0], np.geomspace(0.02, 5.0, 48)])
    best_ov_l, best_ov_d, best_ov_rg, best_ov_rd = 1e30, 0.0, 0.0, 0.0
    best_bu_l, best_bu_d, best_bu_rg, best_bu_rd = 1e30, 0.0, 0.0, 0.0
    for d in d_grid:
        pg, _ = c_fresnel_2layer_forward(w, na_c, ka_c, nb_c, kb_c, float(d), n_ge, theta_deg, force_python=True)
        pd, _ = c_fresnel_2layer_forward(w, na_c, ka_c, nb_c, kb_c, float(d), n_di, theta_deg, force_python=True)
        lv = _loss(pg, pd)
        if lv < best_ov_l:
            best_ov_l, best_ov_d = lv, float(d)
            best_ov_rg, best_ov_rd = _r2(og, pg), _r2(od, pd)

        pg2, _ = c_fresnel_2layer_forward(w, nb_c, kb_c, na_c, ka_c, float(d), n_ge, theta_deg, force_python=True)
        pd2, _ = c_fresnel_2layer_forward(w, nb_c, kb_c, na_c, ka_c, float(d), n_di, theta_deg, force_python=True)
        lv2 = _loss(pg2, pd2)
        if lv2 < best_bu_l:
            best_bu_l, best_bu_d = lv2, float(d)
            best_bu_rg, best_bu_rd = _r2(og, pg2), _r2(od, pd2)

    cls_name = "HOMOGENEOUS_BULK"
    best_l, best_d, rg, rd = best_hom_l, 0.0, best_hom_r2, best_hom_r2
    if best_ov_l < best_hom_l * 0.85 and best_ov_l <= best_bu_l:
        cls_name, best_l, best_d, rg, rd = "OVERLAYER_SURFACE", best_ov_l, best_ov_d, best_ov_rg, best_ov_rd
    elif best_bu_l < best_hom_l * 0.85 and best_bu_l < best_ov_l:
        cls_name, best_l, best_d, rg, rd = "BURIED_SUBLAYER", best_bu_l, best_bu_d, best_bu_rg, best_bu_rd

    if cls_name == "OVERLAYER_SURFACE":
        c_prof = 1.0 / (1.0 + np.exp((z_grid - best_d) / 0.06))
    elif cls_name == "BURIED_SUBLAYER":
        c_prof = 1.0 / (1.0 + np.exp((best_d - z_grid) / 0.06))
    else:
        c_prof = np.full(nz, best_f, dtype=np.float64)

    return {
        "stratigraphy_class": cls_name,
        "thickness_um": float(best_d),
        "bulk_fraction": float(best_f),
        "r2_ge": float(rg),
        "r2_di": float(rd),
        "r2_homog": float(best_hom_r2),
        "loss_best": float(best_l),
        "loss_homog": float(best_hom_l),
        "z_grid_um": z_grid,
        "c_profile": c_prof,
        "backend": "numpy_fallback",
    }


def c_fit_voigt_oscillators(
    wn: np.ndarray,
    y: np.ndarray,
    centers: np.ndarray,
    amplitudes: np.ndarray,
    fwhms: np.ndarray,
    etas: np.ndarray,
    max_iter: int = 35,
    force_python: bool = False,
) -> dict:
    """Damped Levenberg-Marquardt multi-oscillator pseudo-Voigt deconvolution."""
    w = np.ascontiguousarray(wn, dtype=np.float64)
    yv = np.ascontiguousarray(y, dtype=np.float64)
    c = np.ascontiguousarray(centers, dtype=np.float64).copy()
    a = np.ascontiguousarray(amplitudes, dtype=np.float64).copy()
    g = np.ascontiguousarray(fwhms, dtype=np.float64).copy()
    e = np.ascontiguousarray(etas, dtype=np.float64).copy()
    n = int(w.size)
    n_peaks = int(c.size)

    lib = None if force_python else load_native_library()
    if lib is not None and 1 <= n_peaks <= 16:
        # C11 layout per peak: [center, fwhm, amp, eta]
        params_io = np.empty(4 * n_peaks, dtype=np.float64)
        for k in range(n_peaks):
            params_io[4 * k + 0] = c[k]
            params_io[4 * k + 1] = g[k]
            params_io[4 * k + 2] = a[k]
            params_io[4 * k + 3] = e[k]
        out_fit = np.empty(n, dtype=np.float64)
        out_metrics = np.empty(2, dtype=np.float64)
        n_par = 4 * n_peaks
        work_len = n * (n_par + 4) + n_par * n_par + 16 * n_peaks + 64
        work_buf = np.empty(work_len, dtype=np.float64)
        rc = lib.sa_lorentz_voigt_fit(
            w.ctypes.data_as(ctypes.POINTER(ctypes.c_double)),
            yv.ctypes.data_as(ctypes.POINTER(ctypes.c_double)),
            n,
            params_io.ctypes.data_as(ctypes.POINTER(ctypes.c_double)),
            n_peaks, int(max_iter),
            out_fit.ctypes.data_as(ctypes.POINTER(ctypes.c_double)),
            out_metrics.ctypes.data_as(ctypes.POINTER(ctypes.c_double)),
            work_buf.ctypes.data_as(ctypes.POINTER(ctypes.c_double)),
        )
        if rc >= 0:
            for k in range(n_peaks):
                c[k] = params_io[4 * k + 0]
                g[k] = params_io[4 * k + 1]
                a[k] = params_io[4 * k + 2]
                e[k] = params_io[4 * k + 3]
            return {
                "centers": c,
                "amplitudes": a,
                "fwhms": g,
                "etas": e,
                "fit": out_fit,
                "residual": yv - out_fit,
                "r2": float(out_metrics[0]),
                "iterations": int(rc),
                "backend": "native_c11",
            }

    # Pure-NumPy / SciPy fallback
    from scipy.optimize import least_squares

    ln2 = np.log(2.0)

    def _eval(p):
        fit = np.zeros(n, dtype=np.float64)
        for k in range(n_peaks):
            ck, ak, gk, ek = p[4 * k], p[4 * k + 1], max(p[4 * k + 2], 4.0), np.clip(p[4 * k + 3], 0.0, 1.0)
            u = 2.0 * (w - ck) / gk
            u2 = u * u
            fit += ak * (ek / (1.0 + u2) + (1.0 - ek) * np.exp(-ln2 * np.minimum(u2, 80.0)))
        return fit

    p0 = np.empty(4 * n_peaks, dtype=np.float64)
    lb = np.empty(4 * n_peaks, dtype=np.float64)
    ub = np.empty(4 * n_peaks, dtype=np.float64)
    for k in range(n_peaks):
        p0[4 * k : 4 * k + 4] = [c[k], a[k], g[k], e[k]]
        lb[4 * k : 4 * k + 4] = [c[k] - 25.0, 0.0, 4.0, 0.0]
        ub[4 * k : 4 * k + 4] = [c[k] + 25.0, max(float(np.max(yv)) * 2.5, 1.0), 320.0, 1.0]

    sol = least_squares(lambda p: _eval(p) - yv, p0, bounds=(lb, ub), max_nfev=max_iter * 6)
    p = sol.x
    for k in range(n_peaks):
        c[k], a[k], g[k], e[k] = p[4 * k : 4 * k + 4]
    fit = _eval(p)
    res = yv - fit
    ss_tot = float(np.sum((yv - float(np.mean(yv))) ** 2))
    r2 = 1.0 - float(np.sum(res * res)) / max(ss_tot, 1e-12)
    return {
        "centers": c,
        "amplitudes": a,
        "fwhms": g,
        "etas": e,
        "fit": fit,
        "residual": res,
        "r2": float(r2),
        "iterations": int(sol.nfev),
        "backend": "numpy_fallback",
    }


def c_hyperspectral_fpa_map(
    cube: np.ndarray,
    wn: np.ndarray,
    basis: np.ndarray,
    force_python: bool = False,
) -> dict:
    """OpenMP-accelerated FPA hyperspectral chemical mapping & OOD hotspot detection."""
    if cube.ndim == 3:
        h, w_dim, n_wn = cube.shape
        cube_2d = np.ascontiguousarray(cube.reshape(h * w_dim, n_wn), dtype=np.float32)
    else:
        n_pix, n_wn = cube.shape
        h, w_dim = n_pix, 1
        cube_2d = np.ascontiguousarray(cube, dtype=np.float32)

    n_pix = int(cube_2d.shape[0])
    wn_c = np.ascontiguousarray(wn, dtype=np.float64)
    basis_c = np.ascontiguousarray(basis, dtype=np.float32)
    n_basis = int(basis_c.shape[0])

    lib = None if force_python else load_native_library()
    if lib is not None and n_basis <= 32:
        dom_id = np.empty(n_pix, dtype=np.int32)
        dom_frac = np.empty(n_pix, dtype=np.float32)
        r2 = np.empty(n_pix, dtype=np.float32)
        anom = np.empty(n_pix, dtype=np.float32)
        dgrad = np.empty(n_pix, dtype=np.float32)
        weights = np.empty((n_pix, n_basis), dtype=np.float32)
        rc = lib.sa_hyperspectral_fpa_map(
            cube_2d.ctypes.data_as(ctypes.POINTER(ctypes.c_float)),
            n_pix, n_wn,
            wn_c.ctypes.data_as(ctypes.POINTER(ctypes.c_double)),
            basis_c.ctypes.data_as(ctypes.POINTER(ctypes.c_float)),
            n_basis,
            dom_id.ctypes.data_as(ctypes.POINTER(ctypes.c_int32)),
            dom_frac.ctypes.data_as(ctypes.POINTER(ctypes.c_float)),
            r2.ctypes.data_as(ctypes.POINTER(ctypes.c_float)),
            anom.ctypes.data_as(ctypes.POINTER(ctypes.c_float)),
            dgrad.ctypes.data_as(ctypes.POINTER(ctypes.c_float)),
            weights.ctypes.data_as(ctypes.POINTER(ctypes.c_float)),
        )
        if rc == 0:
            return {
                "dominant_id": dom_id.reshape(h, w_dim) if cube.ndim == 3 else dom_id,
                "dominant_fraction": dom_frac.reshape(h, w_dim) if cube.ndim == 3 else dom_frac,
                "r2": r2.reshape(h, w_dim) if cube.ndim == 3 else r2,
                "anomaly": anom.reshape(h, w_dim) if cube.ndim == 3 else anom,
                "depth_gradient": dgrad.reshape(h, w_dim) if cube.ndim == 3 else dgrad,
                "weights": weights.reshape(h, w_dim, n_basis) if cube.ndim == 3 else weights,
                "backend": "native_c11",
            }

    # Pure-NumPy / SciPy NNLS fallback
    from scipy.optimize import nnls

    dom_id = np.empty(n_pix, dtype=np.int32)
    dom_frac = np.empty(n_pix, dtype=np.float32)
    r2 = np.empty(n_pix, dtype=np.float32)
    anom = np.empty(n_pix, dtype=np.float32)
    dgrad = np.empty(n_pix, dtype=np.float32)
    weights = np.zeros((n_pix, n_basis), dtype=np.float32)
    B_t = basis_c.T.astype(np.float64)
    lo_mask = (wn_c >= 650.0) & (wn_c <= 1300.0)
    hi_mask = (wn_c >= 2700.0) & (wn_c <= 3600.0)

    for p in range(n_pix):
        y = cube_2d[p].astype(np.float64)
        yn = float(np.dot(y, y))
        if yn < 1e-8:
            dom_id[p], dom_frac[p], r2[p], anom[p], dgrad[p] = -1, 0.0, 0.0, 1.0, 0.0
            continue
        w_vec, _ = nnls(B_t, y)
        pred = B_t @ w_vec
        ss_res = float(np.sum((y - pred) ** 2))
        ss_tot = float(np.sum((y - float(np.mean(y))) ** 2))
        r2_val = 1.0 - ss_res / max(ss_tot, 1e-12)
        an = float(np.sqrt(ss_res / yn))
        ws = float(np.sum(w_vec))
        best_b = int(np.argmax(w_vec))
        best_f = float(w_vec[best_b] / ws) if ws > 1e-9 else 0.0
        dom_id[p] = -1 if (r2_val < 0.55 or an > 0.45) else best_b
        dom_frac[p] = best_f
        r2[p] = r2_val
        anom[p] = an
        lo_e = float(np.sum(np.maximum(y[lo_mask], 0.0)))
        hi_e = float(np.sum(np.maximum(y[hi_mask], 0.0)))
        dgrad[p] = float(hi_e / (lo_e + hi_e + 1e-9))
        weights[p] = (w_vec / ws) if ws > 1e-9 else 0.0

    return {
        "dominant_id": dom_id.reshape(h, w_dim) if cube.ndim == 3 else dom_id,
        "dominant_fraction": dom_frac.reshape(h, w_dim) if cube.ndim == 3 else dom_frac,
        "r2": r2.reshape(h, w_dim) if cube.ndim == 3 else r2,
        "anomaly": anom.reshape(h, w_dim) if cube.ndim == 3 else anom,
        "depth_gradient": dgrad.reshape(h, w_dim) if cube.ndim == 3 else dgrad,
        "weights": weights.reshape(h, w_dim, n_basis) if cube.ndim == 3 else weights,
        "backend": "numpy_fallback",
    }
