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

    if hasattr(lib, "sa_fabry_perot_defringe"):
        lib.sa_fabry_perot_defringe.argtypes = [
            c_dp, c_dp, c_i32, c_dbl, c_dbl, c_i32, c_dp, c_dp, c_dp,
        ]
        lib.sa_fabry_perot_defringe.restype = c_i32

    if hasattr(lib, "sa_rmies_emsc_correct"):
        lib.sa_rmies_emsc_correct.argtypes = [
            c_dp, c_dp, c_i32, c_i32, c_i32, c_dp, c_dp, c_dp,
        ]
        lib.sa_rmies_emsc_correct.restype = c_i32

    if hasattr(lib, "sa_kubelka_munk_convert"):
        lib.sa_kubelka_munk_convert.argtypes = [
            c_dp, c_i32, c_i32, c_dp, c_dp,
        ]
        lib.sa_kubelka_munk_convert.restype = c_i32

    if hasattr(lib, "sa_irras_berreman_forward"):
        lib.sa_irras_berreman_forward.argtypes = [
            c_dp, c_dp, c_dp, c_i32, c_dbl, c_dbl, c_dbl, c_dbl, c_dp, c_dp,
        ]
        lib.sa_irras_berreman_forward.restype = c_i32

    if hasattr(lib, "sa_stage5_score_archetypes"):
        c_u8p = ctypes.POINTER(ctypes.c_uint8)
        lib.sa_stage5_score_archetypes.argtypes = [
            c_dp, c_dp, c_u8p, c_i32,
            c_i32, c_i32p,
            c_dp, c_dp, c_dp, c_dp, c_i32,
            c_dp, c_dp, c_i32p, c_dp,
        ]
        lib.sa_stage5_score_archetypes.restype = c_i32

    if hasattr(lib, "sa_nc_filter_strip"):
        lib.sa_nc_filter_strip.argtypes = [
            c_dp, c_dp, c_i32,
            c_dp, c_dp, c_dp,
            c_dp, c_dp,
        ]
        lib.sa_nc_filter_strip.restype = c_i32

    if hasattr(lib, "sa_dual_space_score"):
        c_u8p = ctypes.POINTER(ctypes.c_uint8)
        lib.sa_dual_space_score.argtypes = [
            c_dp, c_u8p, c_i32,
            c_i32, c_dp, c_dp,
            c_i32p, c_u8p,
            c_i32, c_i32,
            c_dp, c_dp,
            c_dp, c_dp,
        ]
        lib.sa_dual_space_score.restype = c_i32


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
                if int(lib.sa_core_version()) < 10000:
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


# =============================================================================
# North Star II (v1.2.0) — Field-Ready Optical Physics C11 Bridges + Fallbacks
# =============================================================================

def c_fabry_perot_defringe(
    wn: np.ndarray,
    y: np.ndarray,
    n_film: float = 1.50,
    theta_deg: float = 0.0,
    force_apply: bool = False,
    force_python: bool = False,
) -> dict:
    """Fabry-Perot interference fringe detector, thickness meter, and Huber-IRLS de-fringer."""
    w = np.ascontiguousarray(wn, dtype=np.float64)
    yv = np.ascontiguousarray(y, dtype=np.float64)
    n = int(w.size)
    lib = None if force_python else load_native_library()
    if lib is not None and hasattr(lib, "sa_fabry_perot_defringe") and n >= 32:
        out_y = np.empty(n, dtype=np.float64)
        out_m = np.zeros(6, dtype=np.float64)
        n_pow2 = _next_pow2(2 * n)
        work = np.empty(3 * n_pow2 + 4 * n, dtype=np.float64)
        rc = lib.sa_fabry_perot_defringe(
            w.ctypes.data_as(ctypes.POINTER(ctypes.c_double)),
            yv.ctypes.data_as(ctypes.POINTER(ctypes.c_double)),
            n, float(n_film), float(theta_deg), 1 if force_apply else 0,
            out_y.ctypes.data_as(ctypes.POINTER(ctypes.c_double)),
            out_m.ctypes.data_as(ctypes.POINTER(ctypes.c_double)),
            work.ctypes.data_as(ctypes.POINTER(ctypes.c_double)),
        )
        if rc == 0:
            return {
                "y_clean": out_y,
                "applied": bool(out_m[0] > 0.5),
                "thickness_um": float(out_m[1]),
                "delta_wn_cm1": float(out_m[2]),
                "fringe_snr": float(out_m[3]),
                "fringe_amplitude": float(out_m[4]),
                "reduction_pct": float(out_m[5]),
                "backend": "native_c11",
            }

    # Pure-NumPy fallback mirroring C11 cepstral + asymmetric Huber-IRLS solver
    if n < 32:
        return {
            "y_clean": yv.copy(), "applied": False, "thickness_um": 0.0,
            "delta_wn_cm1": 0.0, "fringe_snr": 0.0, "fringe_amplitude": 0.0,
            "reduction_pct": 0.0, "backend": "numpy_fallback",
        }
    n_f = float(n_film) if n_film > 1.0 else 1.50
    sin_tf = np.sin(np.deg2rad(max(0.0, min(88.0, theta_deg)))) / n_f
    cos_tf = float(np.sqrt(max(1.0 - sin_tf * sin_tf, 1e-6)))
    wn_min, wn_max = float(np.min(w)), float(np.max(w))
    wn_span = wn_max - wn_min
    if wn_span < 100.0:
        return {
            "y_clean": yv.copy(), "applied": False, "thickness_um": 0.0,
            "delta_wn_cm1": 0.0, "fringe_snr": 0.0, "fringe_amplitude": 0.0,
            "reduction_pct": 0.0, "backend": "numpy_fallback",
        }
    wn_mid, wn_half = 0.5 * (wn_min + wn_max), 0.5 * wn_span
    dwn = wn_span / float(n - 1)
    u = (w - wn_mid) / wn_half
    X3 = np.column_stack([np.ones(n), u, u * u])
    c3, *_ = np.linalg.lstsq(X3, yv, rcond=None)
    detr = yv - X3 @ c3
    rob_sig = max(float(np.mean(np.abs(detr))) * 1.2533, 1e-6)
    clipped = np.clip(detr, -2.5 * rob_sig, 1.8 * rob_sig)
    hann = 0.5 * (1.0 - np.cos(2.0 * np.pi * np.arange(n) / float(n - 1)))
    n_pow2 = _next_pow2(2 * n)
    spec_fft = np.fft.rfft(clipped * hann, n=n_pow2)
    pwr = np.abs(spec_fft) ** 2

    opd_min = 2.0 * n_f * cos_tf * 1.8e-4
    opd_max = 2.0 * n_f * cos_tf * 150.0e-4
    k_lo = max(4, int(opd_min * n_pow2 * dwn))
    k_hi = min(n_pow2 // 2 - 4, int(opd_max * n_pow2 * dwn) + 1)
    if k_hi <= k_lo + 4:
        return {
            "y_clean": yv.copy(), "applied": False, "thickness_um": 0.0,
            "delta_wn_cm1": 0.0, "fringe_snr": 0.0, "fringe_amplitude": 0.0,
            "reduction_pct": 0.0, "backend": "numpy_fallback",
        }
    band = pwr[k_lo : k_hi + 1]
    best_k = k_lo + int(np.argmax(band))
    best_p = float(pwr[best_k])
    half_k = best_k // 2
    if k_lo <= half_k <= k_hi:
        lo_h, hi_h = max(k_lo, half_k - 1), min(k_hi, half_k + 1)
        sub_h = pwr[lo_h : hi_h + 1]
        if float(np.max(sub_h)) > 0.35 * best_p:
            best_k = lo_h + int(np.argmax(sub_h))
            best_p = float(pwr[best_k])
    bg = max(float(np.median(band)), 1e-18)
    fringe_snr = float(np.sqrt(best_p / bg))

    def _fit_irls(ws: np.ndarray, ys: np.ndarray, opd_cm: float, h2: bool) -> tuple[np.ndarray, np.ndarray]:
        us = (ws - wn_mid) / wn_half
        phi = 2.0 * np.pi * opd_cm * ws
        cols = [np.ones_like(ws), us, np.cos(phi), np.sin(phi)]
        if h2:
            cols.extend([np.cos(2.0 * phi), np.sin(2.0 * phi)])
        B = np.column_stack(cols)
        wt = np.ones_like(ys)
        beta = np.zeros(B.shape[1])
        for _ in range(6):
            Bw = B * wt[:, None]
            A = Bw.T @ B + 1e-9 * np.eye(B.shape[1])
            beta = np.linalg.solve(A, Bw.T @ ys)
            res = ys - B @ beta
            sc = max(float(np.mean(np.abs(res))) * 1.2533, 1e-6)
            wt = np.ones_like(ys)
            pos = res > 0.75 * sc
            wt[pos] = np.maximum(1.0 / ((res[pos] / (0.75 * sc)) ** 3), 1e-4)
            neg = res < -1.8 * sc
            wt[neg] = (1.8 * sc) / np.abs(res[neg])
        return beta, wt

    opd_step = 1.0 / (n_pow2 * dwn)
    opd_best = best_k * opd_step
    best_a2 = -1.0
    for s in range(-12, 13):
        opd_try = (best_k + s / 12.0) * opd_step
        if opd_try <= 0.0:
            continue
        bt, _ = _fit_irls(w, yv, opd_try, False)
        a2 = float(bt[2] ** 2 + bt[3] ** 2)
        if a2 > best_a2:
            best_a2, opd_best = a2, opd_try

    mid = n // 2
    b1, _ = _fit_irls(w[:mid], yv[:mid], opd_best, False)
    b2, _ = _fit_irls(w[mid:], yv[mid:], opd_best, False)
    a1, a2 = float(np.hypot(b1[2], b1[3])), float(np.hypot(b2[2], b2[3]))
    phase_coh = float((b1[2] * b2[2] + b1[3] * b2[3]) / (a1 * a2 + 1e-12))
    amp_ratio = float(min(a1, a2) / (max(a1, a2) + 1e-12))

    bf, wt_f = _fit_irls(w, yv, opd_best, True)
    fringe_amp = float(np.hypot(bf[2], bf[3]))
    y_span = max(float(np.max(yv) - np.min(yv)), 1e-6)
    pass_gate = bool(
        force_apply
        or (fringe_snr >= 4.2 and phase_coh >= 0.55 and amp_ratio >= 0.25 and fringe_amp >= max(0.004 * y_span, 0.0025))
    )
    if pass_gate:
        phi = 2.0 * np.pi * opd_best * w
        fr = bf[2] * np.cos(phi) + bf[3] * np.sin(phi) + bf[4] * np.cos(2.0 * phi) + bf[5] * np.sin(2.0 * phi)
        y_clean = yv - fr
        base = bf[0] + bf[1] * u
        vb = float(np.sum(wt_f * (yv - base) ** 2))
        va = float(np.sum(wt_f * (y_clean - base) ** 2))
        red = max(0.0, (1.0 - va / max(vb, 1e-12)) * 100.0)
    else:
        y_clean = yv.copy()
        red = 0.0
    return {
        "y_clean": y_clean,
        "applied": pass_gate,
        "thickness_um": float((opd_best * 1e4) / (2.0 * n_f * cos_tf)) if pass_gate else 0.0,
        "delta_wn_cm1": float(1.0 / max(opd_best, 1e-12)) if pass_gate else 0.0,
        "fringe_snr": fringe_snr,
        "fringe_amplitude": fringe_amp,
        "reduction_pct": float(red),
        "backend": "numpy_fallback",
    }


def c_rmies_emsc_correct(
    wn: np.ndarray,
    y: np.ndarray,
    max_iter: int = 5,
    force_apply: bool = False,
    force_python: bool = False,
) -> dict:
    """Iterative Resonant Mie Scattering EMSC (Van de Hulst basis + KK dispersion coupling)."""
    w = np.ascontiguousarray(wn, dtype=np.float64)
    yv = np.ascontiguousarray(y, dtype=np.float64)
    n = int(w.size)
    lib = None if force_python else load_native_library()
    if lib is not None and hasattr(lib, "sa_rmies_emsc_correct") and n >= 32:
        out_y = np.empty(n, dtype=np.float64)
        out_m = np.zeros(6, dtype=np.float64)
        n_pow2 = _next_pow2(2 * n)
        work = np.empty(3 * n_pow2 + 16 * n, dtype=np.float64)
        rc = lib.sa_rmies_emsc_correct(
            w.ctypes.data_as(ctypes.POINTER(ctypes.c_double)),
            yv.ctypes.data_as(ctypes.POINTER(ctypes.c_double)),
            n, int(max_iter), 1 if force_apply else 0,
            out_y.ctypes.data_as(ctypes.POINTER(ctypes.c_double)),
            out_m.ctypes.data_as(ctypes.POINTER(ctypes.c_double)),
            work.ctypes.data_as(ctypes.POINTER(ctypes.c_double)),
        )
        if rc == 0:
            return {
                "y_clean": out_y,
                "applied": bool(out_m[0] > 0.5),
                "eff_diameter_um": float(out_m[1]),
                "eff_n0": float(out_m[2]),
                "scatter_energy_ratio": float(out_m[3]),
                "disp_asym_before": float(out_m[4]),
                "disp_asym_after": float(out_m[5]),
                "backend": "native_c11",
            }

    from scipy.ndimage import minimum_filter1d, uniform_filter1d
    from scipy.signal import hilbert

    if n < 32:
        return {
            "y_clean": yv.copy(), "applied": False, "eff_diameter_um": 0.0,
            "eff_n0": 0.0, "scatter_energy_ratio": 0.0,
            "disp_asym_before": 0.0, "disp_asym_after": 0.0, "backend": "numpy_fallback",
        }
    wn_mid = 0.5 * (float(np.min(w)) + float(np.max(w)))
    wn_half = max(0.5 * (float(np.max(w)) - float(np.min(w))), 10.0)
    u = (w - wn_mid) / wn_half
    mie_d = np.array([6.0, 9.5, 13.5, 18.0, 23.0, 29.0], dtype=np.float64)
    mie_n = np.array([1.38, 1.44, 1.48, 1.42, 1.50, 1.46], dtype=np.float64)
    Q = []
    for dm, nm in zip(mie_d, mie_n):
        rho = np.maximum(2.0 * np.pi * (dm * 1e-4) * (nm - 1.0) * w, 1e-4)
        qv = 2.0 - (4.0 / rho) * np.sin(rho) + (4.0 / (rho * rho)) * (1.0 - np.cos(rho))
        qv -= float(np.mean(qv))
        qv /= max(float(np.sqrt(np.mean(qv * qv))), 1e-9)
        Q.append(qv)
    Q_mat = np.column_stack(Q)

    quiet = ((w >= 2500.0) & (w <= 2750.0)) | ((w >= 3750.0) & (w <= 3950.0))
    y_floor = float(np.mean(yv[quiet])) if int(np.sum(quiet)) >= 6 else float(yv[0])
    d0 = yv - y_floor
    disp_before = float(np.sum(d0[d0 < 0.0] ** 2) / (np.sum(d0[d0 >= 0.0] ** 2) + 1e-12))
    z_ref = np.maximum(d0, 0.0)

    pad = min(256, max(32, n // 4))
    reg = np.diag([1e-6, 1e-6, 1e-6, 1e-6, 1e-6] + [1e-2] * 6)
    beta = np.zeros(11)
    z_cur = yv.copy()
    for _ in range(max(1, min(12, int(max_iter)))):
        h_ref = np.imag(hilbert(np.pad(z_ref, pad, mode="reflect")))[pad : pad + n]
        X = np.column_stack([z_ref, h_ref, np.ones(n), u, u * u, Q_mat])
        beta = np.linalg.solve(X.T @ X + reg, X.T @ yv)
        b_sc = max(float(beta[0]), 0.25)
        scat = beta[2] + beta[3] * u + beta[4] * u * u + beta[1] * h_ref + Q_mat @ beta[5:]
        z_cur = (yv - scat) / b_sc
        z_ref = np.maximum(z_cur, 0.0)

    mie_only = beta[3] * u + beta[4] * u * u + Q_mat @ beta[5:]
    scatter_ratio = float(np.sum(mie_only ** 2) / max(float(np.sum((yv - np.mean(yv)) ** 2)), 1e-12))
    disp_after = float(np.sum(z_cur[z_cur < 0.0] ** 2) / (np.sum(z_cur[z_cur >= 0.0] ** 2) + 1e-12))
    disp_coupling = float(abs(beta[1]) / (abs(beta[0]) + 1e-6))
    wm = np.abs(beta[5:])
    wsum = float(np.sum(wm))
    d_est = float(np.dot(wm, mie_d) / wsum) if wsum > 1e-9 else 0.0
    n0_est = float(np.dot(wm, mie_n) / wsum) if wsum > 1e-9 else 1.45

    pass_gate = bool(
        force_apply
        or (disp_before >= 0.015 and disp_after <= 0.55 * disp_before and (disp_coupling >= 0.035 or scatter_ratio >= 0.06))
        or (scatter_ratio >= 0.16 and (disp_coupling >= 0.04 or disp_before >= 0.010))
    )
    return {
        "y_clean": np.maximum(z_cur, 0.0) if pass_gate else yv.copy(),
        "applied": pass_gate,
        "eff_diameter_um": d_est if pass_gate else 0.0,
        "eff_n0": n0_est if pass_gate else 0.0,
        "scatter_energy_ratio": scatter_ratio,
        "disp_asym_before": disp_before,
        "disp_asym_after": disp_after if pass_gate else disp_before,
        "backend": "numpy_fallback",
    }


def c_kubelka_munk_convert(
    r_in: np.ndarray,
    is_percent: bool = False,
    force_python: bool = False,
) -> dict:
    """Kubelka-Munk DRIFTS transform with Reststrahlen specular reflection diagnostic."""
    rv = np.ascontiguousarray(r_in, dtype=np.float64)
    n = int(rv.size)
    lib = None if force_python else load_native_library()
    if lib is not None and hasattr(lib, "sa_kubelka_munk_convert") and n >= 4:
        out_km = np.empty(n, dtype=np.float64)
        out_m = np.zeros(4, dtype=np.float64)
        rc = lib.sa_kubelka_munk_convert(
            rv.ctypes.data_as(ctypes.POINTER(ctypes.c_double)),
            n, 1 if is_percent else 0,
            out_km.ctypes.data_as(ctypes.POINTER(ctypes.c_double)),
            out_m.ctypes.data_as(ctypes.POINTER(ctypes.c_double)),
        )
        if rc == 0:
            return {
                "km": out_km,
                "r_min": float(out_m[0]),
                "r_max": float(out_m[1]),
                "km_max": float(out_m[2]),
                "reststrahlen_index": float(out_m[3]),
                "backend": "native_c11",
            }
    r_raw = rv * (0.01 if is_percent else 1.0)
    r_clip = np.clip(r_raw, 1e-4, 0.9999)
    km = ((1.0 - r_clip) ** 2) / (2.0 * r_clip)
    r_mean = float(np.mean(r_clip))
    spec_pts = int(np.sum(r_raw > 0.985))
    curv = 2.0 * r_raw[1:-1] - (r_raw[:-2] + r_raw[2:])
    mask = (r_raw[1:-1] > r_mean + 0.15) & (r_raw[1:-1] > 0.85) & (curv > 0.002)
    rest_idx = float(spec_pts / max(n, 1) + 3.0 * np.sum(mask) / max(n, 1) + 2.0 * np.sum(r_raw[1:-1][mask] - r_mean) / max(n, 1))
    return {
        "km": km,
        "r_min": float(np.min(r_raw)),
        "r_max": float(np.max(r_raw)),
        "km_max": float(np.max(km)),
        "reststrahlen_index": rest_idx,
        "backend": "numpy_fallback",
    }


def c_irras_berreman_forward(
    wn: np.ndarray,
    n_film: np.ndarray,
    k_film: np.ndarray,
    d_nm: float = 20.0,
    theta_deg: float = 80.0,
    n_metal: float = 10.0,
    k_metal: float = 60.0,
    force_python: bool = False,
) -> dict:
    """Exact 3-medium Abeles p-polarized IRRAS / Berreman LO-mode forward solver on metal substrates."""
    w = np.ascontiguousarray(wn, dtype=np.float64)
    nf = np.ascontiguousarray(n_film, dtype=np.float64)
    kf = np.ascontiguousarray(k_film, dtype=np.float64)
    n = int(w.size)
    lib = None if force_python else load_native_library()
    if lib is not None and hasattr(lib, "sa_irras_berreman_forward") and n >= 4:
        out_abs = np.empty(n, dtype=np.float64)
        out_lf = np.empty(n, dtype=np.float64)
        rc = lib.sa_irras_berreman_forward(
            w.ctypes.data_as(ctypes.POINTER(ctypes.c_double)),
            nf.ctypes.data_as(ctypes.POINTER(ctypes.c_double)),
            kf.ctypes.data_as(ctypes.POINTER(ctypes.c_double)),
            n, float(d_nm), float(theta_deg), float(n_metal), float(k_metal),
            out_abs.ctypes.data_as(ctypes.POINTER(ctypes.c_double)),
            out_lf.ctypes.data_as(ctypes.POINTER(ctypes.c_double)),
        )
        if rc == 0:
            return {
                "irras_absorbance": out_abs,
                "loss_fn": out_lf,
                "backend": "native_c11",
            }
    rad = np.deg2rad(theta_deg if 0.0 < theta_deg < 89.5 else 80.0)
    sin2, cos_t = float(np.sin(rad) ** 2), float(np.cos(rad))
    d_cm = max(float(d_nm), 0.0) * 1e-7
    eps0, kz0 = 1.0 + 0j, cos_t + 0j
    eps2 = (max(float(n_metal), 0.1) + 1j * max(float(k_metal), 0.1)) ** 2
    kz2 = np.sqrt(eps2 - sin2)
    if kz2.imag < 0:
        kz2 = -kz2
    Rp_bare = max(float(np.abs((eps2 * kz0 - eps0 * kz2) / (eps2 * kz0 + eps0 * kz2)) ** 2), 1e-12)
    eps1 = (np.maximum(nf, 0.05) + 1j * np.maximum(kf, 0.0)) ** 2
    loss_fn = eps1.imag / np.maximum(eps1.real ** 2 + eps1.imag ** 2, 1e-12)
    if d_cm <= 1e-12:
        return {"irras_absorbance": np.zeros(n, dtype=np.float64), "loss_fn": loss_fn, "backend": "numpy_fallback"}
    kz1 = np.sqrt(eps1 - sin2)
    kz1 = np.where(kz1.imag < 0, -kz1, kz1)
    r01p = (eps1 * kz0 - eps0 * kz1) / (eps1 * kz0 + eps0 * kz1)
    r12p = (eps2 * kz1 - eps1 * kz2) / (eps2 * kz1 + eps1 * kz2)
    e2ib = np.exp(1j * 4.0 * np.pi * w * d_cm * kz1)
    rp = (r01p + r12p * e2ib) / (1.0 + r01p * r12p * e2ib)
    Rp = np.abs(rp) ** 2
    irras_abs = -np.log10(np.maximum(Rp / Rp_bare, 1e-9))
    return {"irras_absorbance": irras_abs, "loss_fn": loss_fn, "backend": "numpy_fallback"}


def c_stage5_score_archetypes(
    wn: np.ndarray,
    y: np.ndarray,
    arch_meta: np.ndarray,
    band_lo: np.ndarray,
    band_hi: np.ndarray,
    band_min_h: np.ndarray,
    band_weight: np.ndarray,
    valid_mask: Optional[np.ndarray] = None,
    force_python: bool = False,
) -> dict:
    """Fast C11/WASM Stage 5 archetype scorer across built-in and LocalLabPack archetypes."""
    w = np.ascontiguousarray(wn, dtype=np.float64)
    yv = np.ascontiguousarray(y, dtype=np.float64)
    n = int(w.size)
    vm = np.ones(n, dtype=np.uint8) if valid_mask is None else np.ascontiguousarray(valid_mask.astype(np.uint8), dtype=np.uint8)
    am = np.ascontiguousarray(arch_meta, dtype=np.int32).ravel()
    n_arch = int(am.size // 6)
    blo = np.ascontiguousarray(band_lo, dtype=np.float64)
    bhi = np.ascontiguousarray(band_hi, dtype=np.float64)
    bmh = np.ascontiguousarray(band_min_h, dtype=np.float64)
    bwt = np.ascontiguousarray(band_weight, dtype=np.float64)
    n_bands = int(blo.size)

    lib = None if force_python else load_native_library()
    if lib is not None and hasattr(lib, "sa_stage5_score_archetypes") and n >= 8 and n_arch > 0 and n_bands > 0:
        out_scores = np.zeros(n_arch, dtype=np.float64)
        out_cov = np.zeros(n_arch, dtype=np.float64)
        out_forb = np.zeros(n_arch, dtype=np.int32)
        out_sum = np.zeros(6, dtype=np.float64)
        rc = lib.sa_stage5_score_archetypes(
            w.ctypes.data_as(ctypes.POINTER(ctypes.c_double)),
            yv.ctypes.data_as(ctypes.POINTER(ctypes.c_double)),
            vm.ctypes.data_as(ctypes.POINTER(ctypes.c_uint8)),
            n,
            n_arch,
            am.ctypes.data_as(ctypes.POINTER(ctypes.c_int32)),
            blo.ctypes.data_as(ctypes.POINTER(ctypes.c_double)),
            bhi.ctypes.data_as(ctypes.POINTER(ctypes.c_double)),
            bmh.ctypes.data_as(ctypes.POINTER(ctypes.c_double)),
            bwt.ctypes.data_as(ctypes.POINTER(ctypes.c_double)),
            n_bands,
            out_scores.ctypes.data_as(ctypes.POINTER(ctypes.c_double)),
            out_cov.ctypes.data_as(ctypes.POINTER(ctypes.c_double)),
            out_forb.ctypes.data_as(ctypes.POINTER(ctypes.c_int32)),
            out_sum.ctypes.data_as(ctypes.POINTER(ctypes.c_double)),
        )
        if rc == 0:
            return {
                "scores": out_scores,
                "mandatory_coverage": out_cov,
                "forbidden_violations": out_forb,
                "best_index": int(round(out_sum[0])),
                "second_index": int(round(out_sum[1])),
                "best_score": float(out_sum[2]),
                "margin": float(out_sum[3]),
                "best_mandatory_coverage": float(out_sum[4]),
                "tier_code": int(round(out_sum[5])),
                "backend": "native_c11",
            }

    # Exact NumPy fallback mirroring sa_stage5_score_archetypes
    vm_b = vm.astype(bool)
    y_max = float(np.max(yv[vm_b])) if np.any(vm_b) else 0.0
    out_scores = np.zeros(n_arch, dtype=np.float64)
    out_cov = np.zeros(n_arch, dtype=np.float64)
    out_forb = np.zeros(n_arch, dtype=np.int32)
    if y_max < 1e-9 or n < 8 or n_arch <= 0:
        return {
            "scores": out_scores,
            "mandatory_coverage": out_cov,
            "forbidden_violations": out_forb,
            "best_index": -1,
            "second_index": -1,
            "best_score": 0.0,
            "margin": 0.0,
            "best_mandatory_coverage": 0.0,
            "tier_code": 0,
            "backend": "numpy_fallback",
        }
    yn = yv / y_max
    best_idx, second_idx = -1, -1
    best_score, second_score, best_cov, best_forb = -1.0, -1.0, 0.0, 0
    for a in range(n_arch):
        m_off, m_cnt, s_off, s_cnt, f_off, f_cnt = (int(am[6 * a + k]) for k in range(6))
        m_wsum = m_wscore = 0.0
        m_testable = m_hits = 0
        for b in range(m_off, min(m_off + m_cnt, n_bands)):
            msk = vm_b & (w >= blo[b]) & (w <= bhi[b])
            if not np.any(msk):
                continue
            m_testable += 1
            h = max(0.0, float(np.max(yn[msk])))
            mh = max(float(bmh[b]), 1e-4)
            wt = float(bwt[b]) if bwt[b] > 0.0 else 1.0
            if h >= mh:
                m_hits += 1
            m_wsum += wt
            m_wscore += wt * min(1.0, h / mh)
        mand_cov = m_hits / m_testable if m_testable > 0 else 0.0
        mand_score = m_wscore / m_wsum if m_wsum > 1e-9 else 0.0

        s_wsum = s_wscore = 0.0
        for b in range(s_off, min(s_off + s_cnt, n_bands)):
            msk = vm_b & (w >= blo[b]) & (w <= bhi[b])
            if not np.any(msk):
                continue
            h = max(0.0, float(np.max(yn[msk])))
            mh = max(float(bmh[b]), 1e-4)
            wt = float(bwt[b]) if bwt[b] > 0.0 else 0.5
            s_wsum += wt
            s_wscore += wt * min(1.0, h / mh)
        supp_score = s_wscore / s_wsum if s_wsum > 1e-9 else mand_score

        f_pen = 0.0
        f_viol = 0
        for b in range(f_off, min(f_off + f_cnt, n_bands)):
            msk = vm_b & (w >= blo[b]) & (w <= bhi[b])
            if not np.any(msk):
                continue
            h = max(0.0, float(np.max(yn[msk])))
            mh = max(float(bmh[b]), 1e-4)
            wt = float(bwt[b]) if bwt[b] > 0.0 else 1.0
            if h >= mh:
                f_viol += 1
                f_pen += 0.22 * wt * min(2.0, h / mh)

        score = (0.68 * mand_score + 0.32 * supp_score) * (0.45 + 0.55 * mand_cov) - f_pen
        if f_viol > 0 and score > 0.45:
            score = 0.45
        score = float(np.clip(score, 0.0, 1.0))
        out_scores[a] = score
        out_cov[a] = mand_cov
        out_forb[a] = f_viol
        if score > best_score:
            second_score, second_idx = best_score, best_idx
            best_score, best_idx, best_cov, best_forb = score, a, mand_cov, f_viol
        elif score > second_score:
            second_score, second_idx = score, a

    margin = (best_score - second_score) if second_score >= 0.0 else best_score
    tier_code = 0
    if best_score >= 0.72 and margin >= 0.08 and best_cov >= 0.999 and best_forb == 0:
        tier_code = 4
    elif best_score >= 0.58 and margin >= 0.04 and best_cov >= 0.75 and best_forb == 0:
        tier_code = 3
    elif best_score >= 0.42 and best_cov >= 0.50:
        tier_code = 2
    elif best_score >= 0.25:
        tier_code = 1
    return {
        "scores": out_scores,
        "mandatory_coverage": out_cov,
        "forbidden_violations": out_forb,
        "best_index": best_idx,
        "second_index": second_idx,
        "best_score": max(0.0, best_score),
        "margin": max(0.0, margin),
        "best_mandatory_coverage": best_cov,
        "tier_code": tier_code,
        "backend": "numpy_fallback",
    }


def c_nc_filter_strip(
    wn: np.ndarray,
    y: np.ndarray,
    force_python: bool = False,
) -> dict:
    """Fast C11/WASM adaptive Nitrocellulose (NC) membrane filter detector & 7-oscillator stripper."""
    w = np.ascontiguousarray(wn, dtype=np.float64)
    yv = np.ascontiguousarray(y, dtype=np.float64)
    n = int(w.size)
    lib = None if force_python else load_native_library()
    if lib is not None and hasattr(lib, "sa_nc_filter_strip") and n >= 20:
        out_y = np.empty(n, dtype=np.float64)
        out_lo = np.zeros(6, dtype=np.float64)
        out_hi = np.zeros(6, dtype=np.float64)
        out_m = np.zeros(4, dtype=np.float64)
        work = np.empty(2 * n, dtype=np.float64)
        rc = lib.sa_nc_filter_strip(
            w.ctypes.data_as(ctypes.POINTER(ctypes.c_double)),
            yv.ctypes.data_as(ctypes.POINTER(ctypes.c_double)),
            n,
            out_y.ctypes.data_as(ctypes.POINTER(ctypes.c_double)),
            out_lo.ctypes.data_as(ctypes.POINTER(ctypes.c_double)),
            out_hi.ctypes.data_as(ctypes.POINTER(ctypes.c_double)),
            out_m.ctypes.data_as(ctypes.POINTER(ctypes.c_double)),
            work.ctypes.data_as(ctypes.POINTER(ctypes.c_double)),
        )
        if rc == 0:
            detected = bool(out_m[0] >= 0.5)
            n_masks = int(round(out_m[2])) if detected else 0
            mask_wins = [(float(out_lo[k]), float(out_hi[k])) for k in range(max(0, min(6, n_masks)))]
            return {
                "y_clean": out_y,
                "detected": detected,
                "filter_fraction": float(out_m[1]) if detected else 0.0,
                "mask_windows": mask_wins,
                "alpha_nc": float(out_m[3]) if detected else 0.0,
                "backend": "native_c11",
            }

    # Exact pure-NumPy fallback mirroring sa_nc_filter_strip / opus_io.detect_and_strip_nc_filter
    if n < 20 or float(w.min()) > 820.0 or float(w.max()) < 1700.0:
        return {
            "y_clean": yv.copy(),
            "detected": False,
            "filter_fraction": 0.0,
            "mask_windows": [],
            "alpha_nc": 0.0,
            "backend": "numpy_fallback",
        }
    y0 = np.clip(yv - float(np.percentile(yv, 3)), 0.0, None)
    ymax = float(np.max(y0))
    if ymax < 1e-5:
        return {
            "y_clean": yv.copy(),
            "detected": False,
            "filter_fraction": 0.0,
            "mask_windows": [],
            "alpha_nc": 0.0,
            "backend": "numpy_fallback",
        }
    yn = y0 / ymax

    def _bp(lo: float, hi: float):
        m = (w >= lo) & (w <= hi)
        if not np.any(m):
            return 0.0, 0.5 * (lo + hi), 0.0
        sw, sy = w[m], yn[m]
        i = int(np.argmax(sy))
        edge = min(float(sy[0]), float(sy[-1]))
        return float(sy[i]), float(sw[i]), float(sy[i] - edge)

    h836, c836, p836 = _bp(820.0, 852.0)
    h1276, c1276, p1276 = _bp(1262.0, 1292.0)
    h1646, c1646, p1646 = _bp(1630.0, 1664.0)
    h1062, c1062, p1062 = _bp(1044.0, 1084.0)
    h750, c750, _ = _bp(738.0, 762.0)
    r836 = h836 / max(h1276, 1e-6)
    r1646 = h1646 / max(h1276, 1e-6)
    is_nc = (
        h836 >= 0.28 and p836 >= 0.14
        and h1276 >= 0.34 and p1276 >= 0.16
        and h1646 >= 0.28 and p1646 >= 0.14
        and h1062 >= 0.24 and p1062 >= 0.08
        and h750 >= 0.08
        and 0.42 <= r836 <= 1.35
        and 0.45 <= r1646 <= 1.45
    )
    if not is_nc:
        return {
            "y_clean": yv.copy(),
            "detected": False,
            "filter_fraction": 0.0,
            "mask_windows": [],
            "alpha_nc": 0.0,
            "backend": "numpy_fallback",
        }

    def _pv(x: np.ndarray, c: float, g: float, eta: float) -> np.ndarray:
        u2 = ((x - c) / g) ** 2
        return eta / (1.0 + u2) + (1.0 - eta) * np.exp(-np.log(2.0) * u2)

    y_c836 = float(y0[int(np.argmin(np.abs(w - c836)))])
    y_c1276 = float(y0[int(np.argmin(np.abs(w - c1276)))])
    y_c1646 = float(y0[int(np.argmin(np.abs(w - c1646)))])
    y_c1062 = float(y0[int(np.argmin(np.abs(w - c1062)))])
    y_c750 = float(y0[int(np.argmin(np.abs(w - c750)))])
    alpha_nc = min(y_c836 / 1.00, y_c1276 / 1.15, y_c1646 / 1.05)

    def _hwhm(c: float, dg: float) -> float:
        m = (w >= c - 45.0) & (w <= c + 45.0)
        if not np.any(m):
            return dg
        xw, yw = w[m], y0[m]
        above = xw[yw >= 0.5 * float(np.max(yw))]
        return float(np.clip(0.5 * (above[-1] - above[0]), 8.0, 42.0)) if above.size >= 2 else dg

    a_836 = min(y_c836, 1.05 * alpha_nc)
    a_1276 = min(y_c1276, 1.32 * alpha_nc)
    a_1646 = min(y_c1646, 1.30 * alpha_nc)
    a_1062 = min(y_c1062, 1.45 * alpha_nc)
    a_750 = min(y_c750, 0.42 * alpha_nc)
    b_adapt = (
        a_836 * _pv(w, c836, _hwhm(c836, 20.0), 0.72)
        + a_1276 * _pv(w, c1276, _hwhm(c1276, 16.0), 0.68)
        + a_1646 * _pv(w, c1646, _hwhm(c1646, 20.0), 0.68)
        + a_1062 * _pv(w, c1062, _hwhm(c1062, 30.0), 0.58)
        + 0.35 * a_1062 * _pv(w, c1062 - 58.0, 24.0, 0.50)
        + a_750 * _pv(w, c750, 12.0, 0.65)
        + min(0.22 * alpha_nc, float(y0[int(np.argmin(np.abs(w - 686.0)))])) * _pv(w, 686.0, 16.0, 0.60)
    )
    y_clean = np.clip(y0 - 0.96 * b_adapt, 0.0, None)
    mask_wins = []
    nc_wins = [
        (c836 - 32.0, c836 + 32.0, a_836),
        (c1276 - 24.0, c1276 + 28.0, a_1276),
        (c1646 - 26.0, c1646 + 32.0, a_1646),
        (c1062 - 42.0, c1062 + 34.0, a_1062),
        (c750 - 14.0, c750 + 16.0, a_750),
        (668.0, 706.0, max(0.20 * alpha_nc, 1e-6)),
    ]
    m_ps700 = (w >= 694.0) & (w <= 706.0)
    for lo_w, hi_w, orig_h in nc_wins:
        mc = (w >= lo_w) & (w <= hi_w)
        if np.any(mc):
            if lo_w < 680.0 and np.any(m_ps700) and float(np.max(y0[m_ps700])) > 0.38 * alpha_nc:
                continue
            if float(np.max(y_clean[mc])) < 0.42 * orig_h:
                mask_wins.append((lo_w, hi_w))
    unmasked = np.ones_like(w, dtype=bool)
    for lo_w, hi_w in mask_wins:
        unmasked &= ~((w >= lo_w) & (w <= hi_w))
    rem_max = float(np.max(y_clean[unmasked])) if np.any(unmasked) else float(np.max(y_clean))
    filter_frac = float(np.clip(1.0 - (rem_max / max(ymax, 1e-9)), 0.0, 1.0))
    if filter_frac < 0.20:
        return {
            "y_clean": yv.copy(),
            "detected": False,
            "filter_fraction": 0.0,
            "mask_windows": [],
            "alpha_nc": 0.0,
            "backend": "numpy_fallback",
        }
    return {
        "y_clean": y_clean,
        "detected": True,
        "filter_fraction": filter_frac,
        "mask_windows": mask_wins,
        "alpha_nc": alpha_nc,
        "backend": "numpy_fallback",
    }


def c_dual_space_score(
    y_g: np.ndarray,
    v_g: np.ndarray,
    b_env: np.ndarray,
    b_d1: np.ndarray,
    fam_ids: Optional[np.ndarray] = None,
    fp_a: Optional[np.ndarray] = None,
    idx_a: int = -1,
    idx_b: int = -1,
    force_python: bool = False,
) -> dict:
    """Fast C11/WASM Dual-Space Envelope + 11-pt SG 1st-Derivative Cosine & Exact 2x2 NNLS scorer."""
    yg = np.ascontiguousarray(y_g, dtype=np.float64)
    vg = np.ascontiguousarray(v_g.astype(np.uint8), dtype=np.uint8)
    be = np.ascontiguousarray(b_env, dtype=np.float64)
    bd = np.ascontiguousarray(b_d1, dtype=np.float64)
    n_arch, n_grid = int(be.shape[0]), int(be.shape[1])
    fids = (
        np.ascontiguousarray(fam_ids, dtype=np.int32)
        if fam_ids is not None
        else np.arange(n_arch, dtype=np.int32)
    )
    fpa = (
        np.ascontiguousarray(fp_a.astype(np.uint8), dtype=np.uint8)
        if fp_a is not None
        else None
    )

    lib = None if force_python else load_native_library()
    if lib is not None and hasattr(lib, "sa_dual_space_score") and n_grid >= 11 and n_arch > 0:
        out_env = np.zeros(n_arch, dtype=np.float64)
        out_d1 = np.zeros(n_arch, dtype=np.float64)
        out_sum = np.zeros(12, dtype=np.float64)
        work = np.empty(n_grid, dtype=np.float64)
        c_u8p = ctypes.POINTER(ctypes.c_uint8)
        fp_ptr = fpa.ctypes.data_as(c_u8p) if fpa is not None else ctypes.cast(0, c_u8p)
        rc = lib.sa_dual_space_score(
            yg.ctypes.data_as(ctypes.POINTER(ctypes.c_double)),
            vg.ctypes.data_as(c_u8p),
            n_grid,
            n_arch,
            be.ctypes.data_as(ctypes.POINTER(ctypes.c_double)),
            bd.ctypes.data_as(ctypes.POINTER(ctypes.c_double)),
            fids.ctypes.data_as(ctypes.POINTER(ctypes.c_int32)),
            fp_ptr,
            int(idx_a),
            int(idx_b),
            out_env.ctypes.data_as(ctypes.POINTER(ctypes.c_double)),
            out_d1.ctypes.data_as(ctypes.POINTER(ctypes.c_double)),
            out_sum.ctypes.data_as(ctypes.POINTER(ctypes.c_double)),
            work.ctypes.data_as(ctypes.POINTER(ctypes.c_double)),
        )
        if rc == 0:
            return {
                "valid": True,
                "env_cos_all": out_env,
                "d1_cos_all": out_d1,
                "ds_top1_idx": int(round(out_sum[0])),
                "ds_top1_score": float(out_sum[1]),
                "ds_margin": float(out_sum[2]),
                "env_cos": float(out_sum[3]),
                "d1_cos": float(out_sum[4]),
                "unexp_e": float(out_sum[5]),
                "ds_r2": float(out_sum[6]),
                "comp_r2": float(out_sum[7]),
                "comp_gain": float(out_sum[8]),
                "comp_cos": float(out_sum[9]),
                "nnls_coef": (float(out_sum[10]), float(out_sum[11])),
                "backend": "native_c11",
            }
        return {
            "valid": False,
            "env_cos_all": out_env,
            "d1_cos_all": out_d1,
            "ds_top1_idx": -1,
            "ds_top1_score": 0.0,
            "ds_margin": 0.0,
            "env_cos": 0.0,
            "d1_cos": 0.0,
            "unexp_e": 1.0,
            "ds_r2": 0.0,
            "comp_r2": 0.0,
            "comp_gain": 0.0,
            "comp_cos": 0.0,
            "nnls_coef": (0.0, 0.0),
            "backend": "native_c11",
        }

    # Pure-NumPy / SciPy fallback
    from scipy.optimize import nnls
    from scipy.signal import savgol_filter

    vb = vg.astype(bool)
    out_env = np.zeros(n_arch, dtype=np.float64)
    out_d1 = np.zeros(n_arch, dtype=np.float64)
    if int(np.sum(vb)) < 60:
        return {
            "valid": False, "env_cos_all": out_env, "d1_cos_all": out_d1,
            "ds_top1_idx": -1, "ds_top1_score": 0.0, "ds_margin": 0.0,
            "env_cos": 0.0, "d1_cos": 0.0, "unexp_e": 1.0, "ds_r2": 0.0,
            "comp_r2": 0.0, "comp_gain": 0.0, "comp_cos": 0.0,
            "nnls_coef": (0.0, 0.0), "backend": "numpy_fallback",
        }
    y_v = yg[vb]
    y_norm = float(np.linalg.norm(y_v))
    if y_norm < 1e-8:
        return {
            "valid": False, "env_cos_all": out_env, "d1_cos_all": out_d1,
            "ds_top1_idx": -1, "ds_top1_score": 0.0, "ds_margin": 0.0,
            "env_cos": 0.0, "d1_cos": 0.0, "unexp_e": 1.0, "ds_r2": 0.0,
            "comp_r2": 0.0, "comp_gain": 0.0, "comp_cos": 0.0,
            "nnls_coef": (0.0, 0.0), "backend": "numpy_fallback",
        }
    d1_g = savgol_filter(yg, window_length=11, polyorder=2, deriv=1)
    d1_v = d1_g[vb]
    d1_norm = float(np.linalg.norm(d1_v)) + 1e-12
    Bv = be[:, vb]
    out_env = (Bv @ y_v) / ((np.linalg.norm(Bv, axis=1) + 1e-12) * y_norm)
    Dv = bd[:, vb]
    out_d1 = (Dv @ d1_v) / ((np.linalg.norm(Dv, axis=1) + 1e-12) * d1_norm)
    ds_all = 0.55 * np.maximum(out_env, 0.0) + 0.45 * np.maximum(out_d1, 0.0)
    top1_i = int(np.argmax(ds_all))
    top1_score = float(ds_all[top1_i])
    top1_fam = int(fids[top1_i])
    diff_mask = fids != top1_fam
    runner = float(np.max(ds_all[diff_mask])) if np.any(diff_mask) else 0.0
    env_cos_a = d1_cos_a = ds_r2_a = 0.0
    unexp_e_a = 1.0
    if 0 <= idx_a < n_arch:
        env_cos_a = float(out_env[idx_a])
        d1_cos_a = float(out_d1[idx_a])
        ds_r2_a = float(max(0.0, env_cos_a) ** 2)
        if fpa is not None:
            outside = vb & (~fpa.astype(bool))
            unexp_e_a = float(np.sum(yg[outside] ** 2) / max(float(np.sum(y_v ** 2)), 1e-12))
    comp_r2 = comp_gain = comp_cos = 0.0
    nnls_c = (0.0, 0.0)
    if 0 <= idx_a < n_arch and 0 <= idx_b < n_arch and idx_a != idx_b:
        M = np.column_stack([be[idx_a, vb], be[idx_b, vb]])
        coef, _ = nnls(M, y_v)
        nnls_c = (float(coef[0]), float(coef[1]))
        yhat = M @ coef
        ss_tot = float(np.sum(y_v ** 2)) + 1e-12
        ss_res = float(np.sum((y_v - yhat) ** 2))
        comp_r2 = float(max(0.0, 1.0 - ss_res / ss_tot))
        r2_single = max(float(max(0.0, out_env[idx_a]) ** 2), float(max(0.0, out_env[idx_b]) ** 2))
        comp_gain = float(comp_r2 - r2_single)
        comp_cos = float(np.dot(y_v, yhat) / (y_norm * (float(np.linalg.norm(yhat)) + 1e-12)))
    return {
        "valid": True,
        "env_cos_all": out_env,
        "d1_cos_all": out_d1,
        "ds_top1_idx": top1_i,
        "ds_top1_score": top1_score,
        "ds_margin": top1_score - runner,
        "env_cos": env_cos_a,
        "d1_cos": d1_cos_a,
        "unexp_e": unexp_e_a,
        "ds_r2": ds_r2_a,
        "comp_r2": comp_r2,
        "comp_gain": comp_gain,
        "comp_cos": comp_cos,
        "nnls_coef": nnls_c,
        "backend": "numpy_fallback",
    }



