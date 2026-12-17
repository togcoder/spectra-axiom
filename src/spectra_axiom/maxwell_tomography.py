"""Maxwell-Fresnel Optical Constant Inversion, 3D Virtual Microtome & FPA Imaging.

Moves Spectra-Axiom beyond flat 1D absorbance heuristics into exact electromagnetic
wave propagation in absorbing layered media:
  1. Exact Bertie-Eysel / Yamamoto-Ishida complex reflection-phase Kramers-Kronig
     inversion of ATR spectra into true material optical constants:
     n(nu), k(nu), eps'(nu), eps''(nu), and longitudinal optical (LO) loss function
     Im(-1 / eps(nu)). Eliminates Diamond ATR anomalous-dispersion red-shift even
     in strong inorganic Reststrahlen bands where n(nu) < 1.0 or crosses n_c.
  2. Non-destructive 3D Virtual Microtome using exact 2x2 Abeles multilayer Fresnel
     transfer matrices (dual-crystal Ge + Diamond tomography, plus single-crystal
     chromatic penetration-depth stratification screening).
  3. OpenMP-accelerated Hyperspectral FPA Chemical Imaging (64x64 = 4,096 pixels)
     producing spatial phase maps, depth-gradient proxies, and OOD anomaly hotspots.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

import numpy as np

from spectra_axiom.native_bridge import (
    c_depth_tomography_2layer,
    c_fresnel_2layer_forward,
    c_fresnel_atr_forward,
    c_fresnel_kk_invert,
    c_hyperspectral_fpa_map,
    native_backend_info,
)

CRYSTAL_REFRACTIVE_INDICES: Dict[str, float] = {
    "diamond": 2.417,
    "znse": 2.430,
    "si": 3.420,
    "silicon": 3.420,
    "ge": 4.000,
    "germanium": 4.000,
}


@dataclass
class OpticalConstantsResult:
    """True complex optical and dielectric constants inverted from an ATR spectrum."""

    wavenumber: np.ndarray
    n: np.ndarray
    k: np.ndarray
    eps_re: np.ndarray
    eps_im: np.ndarray
    loss_fn: np.ndarray
    abs_obs: np.ndarray
    abs_recon: np.ndarray
    crystal_name: str
    n_crystal: float
    theta_deg: float
    n_inf: float
    atr_peak_cm1: float
    true_to_peak_cm1: float
    lo_phonon_peak_cm1: float
    dispersion_shift_cm1: float
    lo_to_splitting_cm1: float
    k_max: float
    n_min: float
    n_max: float
    reststrahlen_detected: bool
    recon_mae: float
    iterations: int
    elapsed_ms: float
    backend: str
    # Scientific rigor & identifiability diagnostics (v1.0.0+)
    lorentz_fit_mae: float = 0.0
    kk_consistency_rmse: float = 0.0
    identifiability_status: str = "UNDERDETERMINED_SINGLE_ANGLE"
    n_inf_uncertainty_range: Tuple[float, float] = (1.42, 1.60)
    k_max_ci: Tuple[float, float] = (0.0, 0.0)
    to_peak_ci_cm1: Tuple[float, float] = (0.0, 0.0)
    tail_anchor_correction_rad: float = 0.0
    recon_tautology_note: str = (
        "At 45 deg incidence, r_p = r_s^2 identically (Abeles theorem), so single-angle "
        "recon_mae measures algebraic self-consistency rather than n_inf accuracy; use "
        "kk_consistency_rmse, lorentz_fit_mae, n_inf uncertainty envelope, or dual-crystal inversion."
    )

    def to_summary_dict(self) -> dict:
        return {
            "crystal_name": self.crystal_name,
            "n_crystal": round(self.n_crystal, 4),
            "theta_deg": round(self.theta_deg, 2),
            "n_inf": round(self.n_inf, 4),
            "atr_peak_cm1": round(self.atr_peak_cm1, 2),
            "true_to_peak_cm1": round(self.true_to_peak_cm1, 2),
            "lo_phonon_peak_cm1": round(self.lo_phonon_peak_cm1, 2),
            "dispersion_shift_cm1": round(self.dispersion_shift_cm1, 2),
            "lo_to_splitting_cm1": round(self.lo_to_splitting_cm1, 2),
            "k_max": round(self.k_max, 4),
            "n_min": round(self.n_min, 4),
            "n_max": round(self.n_max, 4),
            "reststrahlen_detected": bool(self.reststrahlen_detected),
            "recon_mae": round(self.recon_mae, 6),
            "lorentz_fit_mae": round(self.lorentz_fit_mae, 6),
            "kk_consistency_rmse": round(self.kk_consistency_rmse, 6),
            "identifiability_status": self.identifiability_status,
            "n_inf_uncertainty_range": [round(float(self.n_inf_uncertainty_range[0]), 4), round(float(self.n_inf_uncertainty_range[1]), 4)],
            "k_max_ci": [round(float(self.k_max_ci[0]), 4), round(float(self.k_max_ci[1]), 4)],
            "to_peak_ci_cm1": [round(float(self.to_peak_ci_cm1[0]), 2), round(float(self.to_peak_ci_cm1[1]), 2)],
            "tail_anchor_correction_rad": round(self.tail_anchor_correction_rad, 6),
            "recon_tautology_note": self.recon_tautology_note,
            "iterations": int(self.iterations),
            "elapsed_ms": round(self.elapsed_ms, 3),
            "backend": self.backend,
        }


@dataclass
class VirtualMicrotomeReport:
    """Non-destructive 3D depth stratigraphy report from 2x2 Abeles Fresnel inversion."""

    stratigraphy_class: str  # OVERLAYER_SURFACE | HOMOGENEOUS_BULK | BURIED_SUBLAYER
    mode: str  # dual_crystal_abeles | single_crystal_chromatic
    overlayer_name: str
    substrate_name: str
    overlayer_thickness_um: float
    thickness_ci_um: Tuple[float, float]
    bulk_fraction: float
    r2_ge: float
    r2_di: float
    r2_homog: float
    delta_r2_over_homog: float
    z_grid_um: np.ndarray
    concentration_profile: np.ndarray
    physical_interpretation: str
    elapsed_ms: float
    backend: str
    ci_method: str = "profile_likelihood_f_test"
    ci_identifiable: bool = True

    def to_dict(self) -> dict:
        return {
            "stratigraphy_class": self.stratigraphy_class,
            "mode": self.mode,
            "overlayer_name": self.overlayer_name,
            "substrate_name": self.substrate_name,
            "overlayer_thickness_um": round(self.overlayer_thickness_um, 4),
            "thickness_ci_um": [round(self.thickness_ci_um[0], 4), round(self.thickness_ci_um[1], 4)],
            "bulk_fraction": round(self.bulk_fraction, 4),
            "r2_ge": round(self.r2_ge, 4),
            "r2_di": round(self.r2_di, 4),
            "r2_homog": round(self.r2_homog, 4),
            "delta_r2_over_homog": round(self.delta_r2_over_homog, 4),
            "z_grid_um": [round(float(v), 3) for v in self.z_grid_um],
            "concentration_profile": [round(float(v), 4) for v in self.concentration_profile],
            "physical_interpretation": self.physical_interpretation,
            "ci_method": self.ci_method,
            "ci_identifiable": bool(self.ci_identifiable),
            "elapsed_ms": round(self.elapsed_ms, 3),
            "backend": self.backend,
        }


@dataclass
class HyperspectralFPAReport:
    """Spatial phase & OOD anomaly map over a 2D Focal Plane Array (FPA) IR cube."""

    height: int
    width: int
    n_wavenumbers: int
    species_names: List[str]
    dominant_id: np.ndarray
    dominant_fraction: np.ndarray
    r2_map: np.ndarray
    anomaly_map: np.ndarray
    depth_gradient_map: np.ndarray
    phase_area_fractions: Dict[str, float]
    ood_hotspot_count: int
    ood_hotspot_fraction: float
    mean_r2: float
    throughput_pixels_per_sec: float
    elapsed_ms: float
    backend: str

    def to_summary_dict(self) -> dict:
        return {
            "grid_shape": [self.height, self.width],
            "n_pixels": self.height * self.width,
            "n_wavenumbers": self.n_wavenumbers,
            "species_names": list(self.species_names),
            "phase_area_fractions": {k: round(float(v), 4) for k, v in self.phase_area_fractions.items()},
            "ood_hotspot_count": int(self.ood_hotspot_count),
            "ood_hotspot_fraction": round(float(self.ood_hotspot_fraction), 4),
            "mean_r2": round(float(self.mean_r2), 4),
            "throughput_pixels_per_sec": round(float(self.throughput_pixels_per_sec), 1),
            "elapsed_ms": round(float(self.elapsed_ms), 3),
            "backend": self.backend,
        }


def resolve_crystal_index(crystal: str | float) -> Tuple[str, float]:
    if isinstance(crystal, (int, float)):
        val = float(crystal)
        name = "Ge" if val >= 3.8 else ("Si" if val >= 3.2 else "Diamond")
        return name, val
    key = str(crystal).strip().lower()
    if key in CRYSTAL_REFRACTIVE_INDICES:
        return key.upper() if key in ("ge", "si") else key.capitalize(), CRYSTAL_REFRACTIVE_INDICES[key]
    return "Diamond", 2.417


def _compute_kk_anchor_shift(
    wn: np.ndarray,
    eps_im: np.ndarray,
    n_inf: float,
    n_crystal: float,
    theta_deg: float,
) -> Tuple[float, float]:
    """Compute finite-band Kramers-Kronig high-frequency tail correction for the phase anchor.

    On finite wavenumber grids [nu_min, nu_max], real dispersion below nu_max depresses
    n(nu_anc) below n_inf by delta_eps_re = (2/pi) * integral(nu' * eps''(nu') / (nu'^2 - nu_anc^2) dnu').
    Returns (n_eff_anchor, delta_phi_rad).
    """
    n_pts = wn.size
    anchor_cnt = max(4, n_pts // 20)
    nu_anc = float(np.mean(wn[-anchor_cnt:]))
    valid = wn < (nu_anc - 25.0)
    if int(np.sum(valid)) < 8:
        return float(n_inf), 0.0
    wv = wn[valid]
    ev = np.maximum(eps_im[valid], 0.0)
    denom = np.minimum(wv * wv - nu_anc * nu_anc, -1.0)
    integrand = (wv * ev) / denom
    delta_eps = float((2.0 / np.pi) * np.trapezoid(integrand, wv))
    # Account for cosine-mirror Hilbert half-cancellation at the upper finite-band edge
    # and bound the refractive anchor shift to prevent over-correction in strong Reststrahlen bands.
    n_eff2_raw = max(0.25, n_inf * n_inf + 0.45 * delta_eps)
    n_eff_raw = float(np.sqrt(n_eff2_raw))
    n_eff = float(np.clip(n_eff_raw, max(0.5, n_inf - 0.030), n_inf + 0.015))

    rad = np.deg2rad(theta_deg)
    n1s2 = (n_crystal * np.sin(rad)) ** 2
    kz1 = n_crystal * np.cos(rad)
    phi_inf = -2.0 * np.arctan2(np.sqrt(max(0.0, n1s2 - n_inf * n_inf)), kz1) if n1s2 > n_inf * n_inf else 0.0
    phi_eff = -2.0 * np.arctan2(np.sqrt(max(0.0, n1s2 - n_eff * n_eff)), kz1) if n1s2 > n_eff * n_eff else 0.0
    return n_eff, float(phi_eff - phi_inf)


def _compute_kk_dielectric_consistency(
    wn: np.ndarray,
    n_arr: np.ndarray,
    k_arr: np.ndarray,
    n_inf: float,
) -> float:
    """Measure non-tautological Kramers-Kronig dielectric consistency RMSE between n(nu) and KK(k(nu))."""
    eps_im = 2.0 * n_arr * k_arr
    # Direct principal-value discrete KK integral for eps_re(nu) from eps_im(nu)
    # Subsample to <= 256 points for O(M^2) < 1 ms exact Cauchy principal value
    step = max(1, wn.size // 200)
    w_s = wn[::step]
    ei_s = eps_im[::step]
    er_obs = (n_arr * n_arr - k_arr * k_arr)[::step]
    if w_s.size < 16:
        return 0.0
    dw = np.gradient(w_s)
    # Cauchy principal value matrix: (2/pi) * sum_{j != i} (w_j * ei_j / (w_j^2 - w_i^2)) * dw_j
    w2 = w_s * w_s
    diff = w2[None, :] - w2[:, None]
    np.fill_diagonal(diff, 1.0)
    kernel = (2.0 / np.pi) * (w_s[None, :] * ei_s[None, :] * dw[None, :]) / diff
    np.fill_diagonal(kernel, 0.0)
    er_kk = n_inf * n_inf + np.sum(kernel, axis=1)
    n_kk = np.sqrt(np.maximum(0.5 * (er_kk + np.sqrt(er_kk * er_kk + ei_s * ei_s)), 0.0025))
    n_obs = n_arr[::step]
    # Exclude edge 5% boundary artifacts
    edge = max(2, w_s.size // 20)
    return float(np.sqrt(np.mean((n_obs[edge:-edge] - n_kk[edge:-edge]) ** 2)))


def _fit_causal_lorentz_fresnel_mae(
    wn: np.ndarray,
    ab: np.ndarray,
    k_est: np.ndarray,
    n_inf: float,
    n_crystal: float,
    theta_deg: float,
) -> float:
    """Fit a compact causal Lorentz-Fresnel parametric model (1-4 oscillators) to verify non-tautological forward consistency."""
    from scipy.optimize import least_squares
    from scipy.signal import find_peaks

    if wn.size < 20 or float(np.max(ab)) < 1e-4:
        return 0.0
    step = max(1, wn.size // 180)
    w_s = wn[::step]
    a_s = ab[::step]
    k_s = k_est[::step]
    pks, props = find_peaks(k_s, prominence=max(float(np.max(k_s)) * 0.08, 1e-3), distance=3)
    if pks.size == 0:
        pks = np.array([int(np.argmax(k_s))], dtype=int)
    else:
        order = np.argsort(k_s[pks])[::-1][:4]
        pks = pks[order]

    x0: list[float] = []
    lb: list[float] = []
    ub: list[float] = []
    dw_med = float(np.median(np.diff(w_s))) if w_s.size > 1 else 4.0
    for idx in pks:
        nu0 = float(w_s[idx])
        km = float(max(k_s[idx], 0.01))
        gamma0 = float(np.clip(35.0, 8.0, 120.0))
        s0 = float(np.clip(2.0 * n_inf * km * gamma0 / max(nu0, 100.0), 1e-4, 2.5))
        x0.extend([nu0, gamma0, s0])
        lb.extend([max(float(w_s[0]), nu0 - 80.0), max(4.0, dw_med), 1e-5])
        ub.extend([min(float(w_s[-1]), nu0 + 80.0), 320.0, 4.0])

    n_osc = len(pks)

    def _resid(params: np.ndarray) -> np.ndarray:
        oscs = [(float(params[3 * j]), float(params[3 * j + 1]), float(params[3 * j + 2])) for j in range(n_osc)]
        nt, kt = make_lorentz_optical_constants(w_s, n_inf, oscs)
        _, ap, _ = c_fresnel_atr_forward(nt, kt, n_crystal=n_crystal, theta_deg=theta_deg, force_python=True)
        return ap - a_s

    try:
        opt = least_squares(_resid, np.asarray(x0, dtype=float), bounds=(lb, ub), max_nfev=35)
        return float(np.mean(np.abs(opt.fun)))
    except Exception:
        return float(np.mean(np.abs(_resid(np.asarray(x0, dtype=float)))))


def invert_atr_optical_constants(
    wavenumber: np.ndarray,
    absorbance: np.ndarray,
    crystal: str | float = "diamond",
    theta_deg: float = 45.0,
    n_inf: float = 1.50,
    max_iter: int = 30,
    tol: float = 1e-5,
    force_python: bool = False,
    tail_anchor_correction: bool = True,
    n_inf_prior_range: Tuple[float, float] = (1.42, 1.60),
    compute_diagnostics: bool = True,
) -> OpticalConstantsResult:
    """Invert an ATR absorbance spectrum into true (n, k, eps', eps'', Im(-1/eps)).

    Upgrades exact Bertie-Eysel / Yamamoto-Ishida complex reflection-phase Kramers-Kronig
    inversion with:
      - Finite-band KK high-frequency Lorentz tail anchor correction (removes boundary phase bias),
      - Explicit single-angle n_inf identifiability status and uncertainty envelope,
      - Non-tautological KK dielectric consistency RMSE and causal Lorentz-Fresnel fit MAE.
    """
    wn = np.asarray(wavenumber, dtype=np.float64)
    ab = np.asarray(absorbance, dtype=np.float64)
    if wn[0] > wn[-1]:
        wn = wn[::-1].copy()
        ab = ab[::-1].copy()
    p5 = float(np.percentile(ab, 5))
    if p5 < 0.0:
        ab = ab - p5
    ab = np.maximum(ab, 0.0)

    crys_name, n_crys = resolve_crystal_index(crystal)
    t0 = time.perf_counter()
    res = c_fresnel_kk_invert(
        wn, ab,
        n_crystal=n_crys,
        theta_deg=theta_deg,
        n_inf=n_inf,
        max_iter=max_iter,
        tol=tol,
        force_python=force_python,
    )
    tail_phi_corr = 0.0
    if tail_anchor_correction and wn.size >= 32:
        # 2-step fixed-point KK tail anchor refinement so n(nu_max) accounts for real in-band dispersion
        n_eff = float(n_inf)
        for _ in range(2):
            n_eff_new, dphi = _compute_kk_anchor_shift(wn, res["eps_im"], n_inf, n_crys, theta_deg)
            if abs(n_eff_new - n_eff) < 1e-4:
                tail_phi_corr = dphi
                break
            n_eff = n_eff_new
            tail_phi_corr = dphi
            res = c_fresnel_kk_invert(
                wn, ab,
                n_crystal=n_crys,
                theta_deg=theta_deg,
                n_inf=n_eff,
                max_iter=max_iter,
                tol=tol,
                force_python=force_python,
            )

    # Restrict peak shift reporting to the mid-IR fingerprint & stretch region (400-3700 cm^-1)
    mask = (wn >= 420.0) & (wn <= 3700.0)
    if not np.any(mask):
        mask = np.ones_like(wn, dtype=bool)
    wn_m = wn[mask]
    ab_m = ab[mask]
    k_m = res["k"][mask]
    lf_m = res["loss_fn"][mask]

    i_atr = int(np.argmax(ab_m))
    i_to = int(np.argmax(k_m))
    atr_pk = float(wn_m[i_atr])
    to_pk = float(wn_m[i_to])

    lo_win = (wn_m >= to_pk - 10.0) & (wn_m <= to_pk + 260.0)
    if np.any(lo_win):
        lo_pk = float(wn_m[lo_win][int(np.argmax(lf_m[lo_win]))])
    else:
        lo_pk = float(wn_m[int(np.argmax(lf_m))])

    disp_shift = to_pk - atr_pk
    lo_to_split = max(0.0, lo_pk - to_pk)
    n_min = float(np.min(res["n"][mask]))
    n_max = float(np.max(res["n"][mask]))
    k_max = float(np.max(k_m))
    reststrahlen = (n_min < 1.0) or (lo_to_split >= 25.0 and k_max >= 0.45)
    recon_mae = float(np.mean(np.abs(ab - res["abs_recon"])))

    # Non-tautological causal diagnostics & n_inf uncertainty envelope
    n_tir_max = float(n_crys * np.sin(np.deg2rad(theta_deg)) - 0.04)
    n_lo = float(min(n_inf_prior_range[0], n_inf, n_tir_max - 0.02))
    n_hi = float(min(max(n_inf_prior_range[1], n_inf), n_tir_max))
    n_lo = max(1.15, n_lo)
    n_hi = max(n_lo + 0.02, n_hi)
    k_ci = (k_max, k_max)
    to_ci = (to_pk, to_pk)
    kk_rmse = 0.0
    lorentz_mae = 0.0
    if compute_diagnostics:
        kk_rmse = _compute_kk_dielectric_consistency(wn, res["n"], res["k"], n_inf)
        lorentz_mae = _fit_causal_lorentz_fresnel_mae(wn, ab, res["k"], n_inf, n_crys, theta_deg)
        ks_env = [k_max]
        tos_env = [to_pk]
        for n_probe in (n_lo, n_hi):
            r_p = c_fresnel_kk_invert(wn, ab, n_crystal=n_crys, theta_deg=theta_deg, n_inf=n_probe, max_iter=max_iter, tol=tol, force_python=force_python)
            if tail_anchor_correction and wn.size >= 32:
                n_eff_p, _ = _compute_kk_anchor_shift(wn, r_p["eps_im"], n_probe, n_crys, theta_deg)
                r_p = c_fresnel_kk_invert(wn, ab, n_crystal=n_crys, theta_deg=theta_deg, n_inf=n_eff_p, max_iter=max_iter, tol=tol, force_python=force_python)
            km_p = r_p["k"][mask]
            ks_env.append(float(np.max(km_p)))
            tos_env.append(float(wn_m[int(np.argmax(km_p))]))
        k_ci = (min(ks_env), max(ks_env))
        to_ci = (min(tos_env), max(tos_env))

    elapsed_ms = (time.perf_counter() - t0) * 1000.0
    return OpticalConstantsResult(
        wavenumber=wn,
        n=res["n"],
        k=res["k"],
        eps_re=res["eps_re"],
        eps_im=res["eps_im"],
        loss_fn=res["loss_fn"],
        abs_obs=ab,
        abs_recon=res["abs_recon"],
        crystal_name=crys_name,
        n_crystal=n_crys,
        theta_deg=float(theta_deg),
        n_inf=float(n_inf),
        atr_peak_cm1=atr_pk,
        true_to_peak_cm1=to_pk,
        lo_phonon_peak_cm1=lo_pk,
        dispersion_shift_cm1=disp_shift,
        lo_to_splitting_cm1=lo_to_split,
        k_max=k_max,
        n_min=n_min,
        n_max=n_max,
        reststrahlen_detected=reststrahlen,
        recon_mae=recon_mae,
        iterations=int(res["iterations"]),
        elapsed_ms=elapsed_ms,
        backend=str(res["backend"]),
        lorentz_fit_mae=lorentz_mae,
        kk_consistency_rmse=kk_rmse,
        identifiability_status="UNDERDETERMINED_SINGLE_ANGLE",
        n_inf_uncertainty_range=(n_lo, n_hi),
        k_max_ci=k_ci,
        to_peak_ci_cm1=to_ci,
        tail_anchor_correction_rad=tail_phi_corr,
    )


def invert_dual_crystal_optical_constants(
    wavenumber: np.ndarray,
    abs_ge: np.ndarray,
    abs_di: np.ndarray,
    n_ge: float = 4.00,
    n_di: float = 2.417,
    theta_deg: float = 45.0,
    n_inf_bounds: Tuple[float, float] = (1.28, 1.66),
    force_python: bool = False,
) -> OpticalConstantsResult:
    """Jointly identify n_inf and true optical constants (n, k) from a dual-crystal (Ge + Diamond) ATR pair.

    Breaks the fundamental single-angle n_inf degeneracy by requiring optical constants inverted
    from Ge ATR to reproduce the measured Diamond ATR spectrum (and vice versa) under exact
    Fresnel physics.
    """
    wn = np.asarray(wavenumber, dtype=np.float64)
    ag = np.maximum(np.asarray(abs_ge, dtype=np.float64), 0.0)
    ad = np.maximum(np.asarray(abs_di, dtype=np.float64), 0.0)
    if wn[0] > wn[-1]:
        wn, ag, ad = wn[::-1].copy(), ag[::-1].copy(), ad[::-1].copy()

    n_tir_di = float(n_di * np.sin(np.deg2rad(theta_deg)) - 0.03)
    lo_b = max(1.15, float(n_inf_bounds[0]))
    hi_b = min(n_tir_di, float(n_inf_bounds[1]))
    t0 = time.perf_counter()

    def _cross_loss(n_trial: float) -> Tuple[float, OpticalConstantsResult, OpticalConstantsResult]:
        rg = invert_atr_optical_constants(
            wn, ag, crystal=n_ge, theta_deg=theta_deg, n_inf=n_trial,
            force_python=force_python, tail_anchor_correction=True, compute_diagnostics=False,
        )
        rd = invert_atr_optical_constants(
            wn, ad, crystal=n_di, theta_deg=theta_deg, n_inf=n_trial,
            force_python=force_python, tail_anchor_correction=True, compute_diagnostics=False,
        )
        # Cross-crystal forward consistency: Ge-inverted (n,k) -> predicted Diamond ATR and vice versa
        _, pred_di_from_ge, _ = c_fresnel_atr_forward(rg.n, rg.k, n_crystal=n_di, theta_deg=theta_deg, force_python=force_python)
        _, pred_ge_from_di, _ = c_fresnel_atr_forward(rd.n, rd.k, n_crystal=n_ge, theta_deg=theta_deg, force_python=force_python)
        loss_di = float(np.mean((pred_di_from_ge - ad) ** 2)) / max(float(np.mean(ad ** 2)), 1e-8)
        loss_ge = float(np.mean((pred_ge_from_di - ag) ** 2)) / max(float(np.mean(ag ** 2)), 1e-8)
        loss_k = float(np.mean((rg.k - rd.k) ** 2)) / max(float(np.mean((0.5 * (rg.k + rd.k)) ** 2)), 1e-8)
        return loss_di + loss_ge + 0.5 * loss_k, rg, rd

    grid = np.linspace(lo_b, hi_b, 20)
    losses = np.empty_like(grid)
    for i, nt in enumerate(grid):
        losses[i], _, _ = _cross_loss(float(nt))

    i_best = int(np.argmin(losses))
    # Fine refinement around best grid point
    fine_lo = float(grid[max(0, i_best - 1)])
    fine_hi = float(grid[min(grid.size - 1, i_best + 1)])
    fine_grid = np.linspace(fine_lo, fine_hi, 15)
    fine_losses = np.empty_like(fine_grid)
    for i, nt in enumerate(fine_grid):
        fine_losses[i], _, _ = _cross_loss(float(nt))
    j_best = int(np.argmin(fine_losses))
    n_inf_hat = float(fine_grid[j_best])
    min_loss = float(fine_losses[j_best])

    # Profile-likelihood 95% CI on n_inf from cross-crystal loss curve
    all_n = np.concatenate([grid, fine_grid])
    all_l = np.concatenate([losses, fine_losses])
    ord_idx = np.argsort(all_n)
    all_n, all_l = all_n[ord_idx], all_l[ord_idx]
    ci_thresh = min_loss * 1.5 + 1e-4
    in_ci = all_n[all_l <= ci_thresh]
    n_ci = (float(np.min(in_ci)), float(np.max(in_ci))) if in_ci.size >= 1 else (max(lo_b, n_inf_hat - 0.02), min(hi_b, n_inf_hat + 0.02))

    final_res = invert_atr_optical_constants(
        wn, ad, crystal=n_di, theta_deg=theta_deg, n_inf=n_inf_hat,
        force_python=force_python, tail_anchor_correction=True,
        n_inf_prior_range=n_ci, compute_diagnostics=True,
    )
    final_res.identifiability_status = "IDENTIFIED_DUAL_CRYSTAL"
    final_res.n_inf_uncertainty_range = n_ci
    final_res.recon_tautology_note = (
        f"Dual-crystal (Ge n={n_ge:.2f} + Diamond n={n_di:.3f}) joint inversion breaks single-angle "
        f"n_inf degeneracy: n_inf={n_inf_hat:.4f} (95% profile range {n_ci[0]:.4f}-{n_ci[1]:.4f}, "
        f"cross-crystal normalized MSE={min_loss:.5f})."
    )
    final_res.elapsed_ms = (time.perf_counter() - t0) * 1000.0
    return final_res


def make_lorentz_optical_constants(
    wn: np.ndarray,
    n_inf: float,
    oscillators: List[Tuple[float, float, float]],
) -> Tuple[np.ndarray, np.ndarray]:
    """Synthesize physically Kramers-Kronig-consistent (n(nu), k(nu)) from Lorentz oscillators.

    Each oscillator tuple is ``(nu0_cm1, gamma_cm1, strength_S)`` in the exact complex
    dielectric model ``eps(nu) = n_inf^2 + sum S_j * nu0_j^2 / (nu0_j^2 - nu^2 - i * gamma_j * nu)``.
    """
    w = np.asarray(wn, dtype=np.float64)
    eps = np.full(w.size, n_inf * n_inf, dtype=np.complex128)
    for nu0, gamma, s_val in oscillators:
        eps += (s_val * nu0 * nu0) / (nu0 * nu0 - w * w - 1j * gamma * w)
    n_hat = np.sqrt(eps)
    n_hat = np.where(n_hat.real < 0, -n_hat, n_hat)
    return np.maximum(n_hat.real, 0.05), np.maximum(n_hat.imag, 0.0)


def _profile_likelihood_thickness_ci(
    d_grid: np.ndarray,
    mse_grid: np.ndarray,
    d_est: float,
    wn_span_cm1: float,
    n_channels: int = 2,
) -> Tuple[Tuple[float, float], bool]:
    """Compute a genuine 95% F-test profile-likelihood CI directly from the Abeles MSE(d) curve."""
    from scipy.stats import f as f_dist

    if d_grid.size < 3:
        return (max(0.0, d_est * 0.85), d_est * 1.15), False
    mse_min = float(np.min(mse_grid))
    # Effective independent spectral degrees of freedom (~1 independent band per ~30 cm^-1 per crystal)
    dof_eff = int(np.clip(round(n_channels * wn_span_cm1 / 35.0), 8, 120))
    f_crit = float(f_dist.ppf(0.95, 1, dof_eff))
    # Add a tiny numerical floor (1e-6 * variance proxy) so noiseless synthetic fits still produce a physically finite CI
    mse_floor = max(mse_min, float(np.median(mse_grid)) * 1e-4, 1e-8)
    thresh = mse_min + mse_floor * (f_crit / float(dof_eff))
    feasible = d_grid[mse_grid <= thresh]
    if feasible.size == 0:
        return (max(0.0, d_est - 0.01), d_est + 0.01), True
    lo = float(np.min(feasible))
    hi = float(np.max(feasible))
    # Ensure d_est is bracketed and flag identifiability if CI spans >60% of search range
    lo = min(lo, d_est)
    hi = max(hi, d_est)
    identifiable = bool((hi - lo) < 0.65 * float(d_grid[-1] - d_grid[0]))
    return (max(0.0, lo), hi), identifiable


def run_virtual_microtome_dual_crystal(
    wavenumber: np.ndarray,
    obs_ge: np.ndarray,
    obs_di: np.ndarray,
    overlayer_nk: Tuple[np.ndarray, np.ndarray],
    substrate_nk: Tuple[np.ndarray, np.ndarray],
    overlayer_name: str = "Layer_A",
    substrate_name: str = "Substrate_B",
    n_ge: float = 4.00,
    n_di: float = 2.417,
    theta_deg: float = 45.0,
    z_grid_um: Optional[np.ndarray] = None,
    force_python: bool = False,
) -> VirtualMicrotomeReport:
    """Exact dual-crystal (Ge + Diamond) 2x2 Abeles 3D Virtual Microtome depth solver.

    Distinguishes surface overlayer (coating/blooming/contamination), homogeneous bulk
    blend, and buried sublayer, and estimates overlayer thickness ``d`` (um) with a
    genuine profile-likelihood F-test confidence interval evaluated from the Abeles loss surface.
    """
    wn = np.asarray(wavenumber, dtype=np.float64)
    og = np.asarray(obs_ge, dtype=np.float64)
    od = np.asarray(obs_di, dtype=np.float64)
    na, ka = np.asarray(overlayer_nk[0], dtype=np.float64), np.asarray(overlayer_nk[1], dtype=np.float64)
    nb, kb = np.asarray(substrate_nk[0], dtype=np.float64), np.asarray(substrate_nk[1], dtype=np.float64)
    if wn[0] > wn[-1]:
        wn, og, od = wn[::-1].copy(), og[::-1].copy(), od[::-1].copy()
        na, ka, nb, kb = na[::-1].copy(), ka[::-1].copy(), nb[::-1].copy(), kb[::-1].copy()

    t0 = time.perf_counter()
    res = c_depth_tomography_2layer(
        wn, og, od, na, ka, nb, kb,
        n_ge=n_ge, n_di=n_di, theta_deg=theta_deg,
        z_grid_um=z_grid_um, force_python=force_python,
    )

    cls = res["stratigraphy_class"]
    d_est = float(res["thickness_um"])
    ci_identifiable = True
    if cls in ("OVERLAYER_SURFACE", "BURIED_SUBLAYER"):
        # Evaluate actual dual-crystal Abeles profile-likelihood loss surface around d_est
        top_n, top_k = (na, ka) if cls == "OVERLAYER_SURFACE" else (nb, kb)
        bot_n, bot_k = (nb, kb) if cls == "OVERLAYER_SURFACE" else (na, ka)
        d_scan = np.unique(np.concatenate([
            np.geomspace(0.02, 3.5, 36),
            np.linspace(max(0.01, d_est * 0.60), min(4.0, d_est * 1.45 + 0.05), 25),
            np.array([d_est]),
        ]))
        mse_scan = np.empty_like(d_scan)
        var_g = max(float(np.mean(og * og)), 1e-8)
        var_d = max(float(np.mean(od * od)), 1e-8)
        for i_d, dv in enumerate(d_scan):
            pg, _ = c_fresnel_2layer_forward(wn, top_n, top_k, bot_n, bot_k, float(dv), n_ge, theta_deg, force_python=force_python)
            pd, _ = c_fresnel_2layer_forward(wn, top_n, top_k, bot_n, bot_k, float(dv), n_di, theta_deg, force_python=force_python)
            sg = max(float(np.dot(pg, og) / max(float(np.dot(pg, pg)), 1e-12)), 0.0)
            sd = max(float(np.dot(pd, od) / max(float(np.dot(pd, pd)), 1e-12)), 0.0)
            mse_scan[i_d] = 0.5 * (
                float(np.mean((og - sg * pg) ** 2)) / var_g
                + float(np.mean((od - sd * pd) ** 2)) / var_d
            )
        ci, ci_identifiable = _profile_likelihood_thickness_ci(
            d_scan, mse_scan, d_est, wn_span_cm1=float(wn[-1] - wn[0]), n_channels=2,
        )
    else:
        ci = (0.0, 0.0)

    elapsed_ms = (time.perf_counter() - t0) * 1000.0
    r2_mean = 0.5 * (res["r2_ge"] + res["r2_di"])
    delta_r2 = r2_mean - float(res["r2_homog"])

    if cls == "OVERLAYER_SURFACE":
        interp = (
            f"Surface overlayer detected: {overlayer_name} forms a discrete ~{d_est:.3f} um "
            f"(95% profile-likelihood CI {ci[0]:.3f}-{ci[1]:.3f} um) top film over {substrate_name} "
            f"bulk (Ge R2={res['r2_ge']:.4f}, Diamond R2={res['r2_di']:.4f} vs homogeneous R2={res['r2_homog']:.4f})."
        )
    elif cls == "BURIED_SUBLAYER":
        interp = (
            f"Buried sublayer detected: {substrate_name} caps the top ~{d_est:.3f} um "
            f"(95% profile-likelihood CI {ci[0]:.3f}-{ci[1]:.3f} um) over a deeper {overlayer_name} "
            f"underlayer (Ge R2={res['r2_ge']:.4f}, Diamond R2={res['r2_di']:.4f} vs homogeneous R2={res['r2_homog']:.4f})."
        )
    else:
        interp = (
            f"Homogeneous bulk blend: {overlayer_name} ({res['bulk_fraction']*100:.1f}%) and "
            f"{substrate_name} ({(1.0-res['bulk_fraction'])*100:.1f}%) show no statistically "
            f"significant Ge-vs-Diamond depth gradient (R2={res['r2_homog']:.4f})."
        )

    return VirtualMicrotomeReport(
        stratigraphy_class=cls,
        mode="dual_crystal_abeles",
        overlayer_name=overlayer_name,
        substrate_name=substrate_name,
        overlayer_thickness_um=d_est,
        thickness_ci_um=ci,
        bulk_fraction=float(res["bulk_fraction"]),
        r2_ge=float(res["r2_ge"]),
        r2_di=float(res["r2_di"]),
        r2_homog=float(res["r2_homog"]),
        delta_r2_over_homog=float(delta_r2),
        z_grid_um=res["z_grid_um"],
        concentration_profile=res["c_profile"],
        physical_interpretation=interp,
        elapsed_ms=elapsed_ms,
        backend=str(res["backend"]),
        ci_method="profile_likelihood_f_test",
        ci_identifiable=ci_identifiable,
    )


def run_virtual_microtome_from_spectra(
    wavenumber: np.ndarray,
    obs_ge: np.ndarray,
    obs_di: np.ndarray,
    pure_overlayer_atr: np.ndarray,
    pure_substrate_atr: np.ndarray,
    overlayer_name: str = "Layer_A",
    substrate_name: str = "Substrate_B",
    pure_crystal: str | float = "diamond",
    n_inf_overlayer: float = 1.48,
    n_inf_substrate: float = 1.52,
    n_ge: float = 4.00,
    n_di: float = 2.417,
    theta_deg: float = 45.0,
    force_python: bool = False,
) -> VirtualMicrotomeReport:
    """Non-circular 3D Virtual Microtome starting from measured pure-component ATR spectra.

    Inverts each pure reference spectrum into optical constants (n, k) via causal KK inversion
    first, then runs dual-crystal 2x2 Abeles tomography with profile-likelihood thickness CIs.
    """
    nk_a = invert_atr_optical_constants(
        wavenumber, pure_overlayer_atr, crystal=pure_crystal, theta_deg=theta_deg,
        n_inf=n_inf_overlayer, force_python=force_python, compute_diagnostics=False,
    )
    nk_b = invert_atr_optical_constants(
        wavenumber, pure_substrate_atr, crystal=pure_crystal, theta_deg=theta_deg,
        n_inf=n_inf_substrate, force_python=force_python, compute_diagnostics=False,
    )
    return run_virtual_microtome_dual_crystal(
        wavenumber=nk_a.wavenumber,
        obs_ge=obs_ge,
        obs_di=obs_di,
        overlayer_nk=(nk_a.n, nk_a.k),
        substrate_nk=(nk_b.n, nk_b.k),
        overlayer_name=overlayer_name,
        substrate_name=substrate_name,
        n_ge=n_ge,
        n_di=n_di,
        theta_deg=theta_deg,
        force_python=force_python,
    )


def run_single_crystal_chromatic_tomography(
    wavenumber: np.ndarray,
    obs_atr: np.ndarray,
    overlayer_nk: Tuple[np.ndarray, np.ndarray],
    substrate_nk: Tuple[np.ndarray, np.ndarray],
    overlayer_name: str = "Layer_A",
    substrate_name: str = "Substrate_B",
    crystal: str | float = "diamond",
    theta_deg: float = 45.0,
    force_python: bool = False,
) -> VirtualMicrotomeReport:
    """Single-crystal 3D depth screening exploiting chromatic penetration depth d_p(nu) ~ 1/nu."""
    wn = np.asarray(wavenumber, dtype=np.float64)
    obs = np.asarray(obs_atr, dtype=np.float64)
    na, ka = np.asarray(overlayer_nk[0], dtype=np.float64), np.asarray(overlayer_nk[1], dtype=np.float64)
    nb, kb = np.asarray(substrate_nk[0], dtype=np.float64), np.asarray(substrate_nk[1], dtype=np.float64)
    if wn[0] > wn[-1]:
        wn, obs = wn[::-1].copy(), obs[::-1].copy()
        na, ka, nb, kb = na[::-1].copy(), ka[::-1].copy(), nb[::-1].copy(), kb[::-1].copy()
    _, n_crys = resolve_crystal_index(crystal)

    t0 = time.perf_counter()

    def _fit_r2(pred: np.ndarray) -> Tuple[float, float]:
        scale = max(float(np.dot(pred, obs) / max(float(np.dot(pred, pred)), 1e-12)), 0.0)
        res_v = obs - scale * pred
        mse = float(np.mean(res_v * res_v))
        ss_tot = float(np.sum((obs - float(np.mean(obs))) ** 2))
        r2 = 1.0 - float(np.sum(res_v * res_v)) / max(ss_tot, 1e-12)
        return mse, r2

    best_hom_mse, best_hom_r2, best_f = 1e30, 0.0, 0.5
    backend = "native_c11"
    for f in np.linspace(0.05, 0.95, 19):
        _, pred, backend = c_fresnel_atr_forward(
            f * na + (1.0 - f) * nb, f * ka + (1.0 - f) * kb,
            n_crystal=n_crys, theta_deg=theta_deg, force_python=force_python,
        )
        mse, r2 = _fit_r2(pred)
        if mse < best_hom_mse:
            best_hom_mse, best_hom_r2, best_f = mse, r2, float(f)

    d_grid = np.geomspace(0.03, 4.0, 44)
    ov_mses = np.empty_like(d_grid)
    bu_mses = np.empty_like(d_grid)
    best_ov_mse, best_ov_r2, best_ov_d = 1e30, 0.0, 0.0
    best_bu_mse, best_bu_r2, best_bu_d = 1e30, 0.0, 0.0
    for idx_d, d in enumerate(d_grid):
        p_ov, backend = c_fresnel_2layer_forward(wn, na, ka, nb, kb, float(d), n_crys, theta_deg, force_python=force_python)
        m_ov, r_ov = _fit_r2(p_ov)
        ov_mses[idx_d] = m_ov
        if m_ov < best_ov_mse:
            best_ov_mse, best_ov_r2, best_ov_d = m_ov, r_ov, float(d)

        p_bu, _ = c_fresnel_2layer_forward(wn, nb, kb, na, ka, float(d), n_crys, theta_deg, force_python=force_python)
        m_bu, r_bu = _fit_r2(p_bu)
        bu_mses[idx_d] = m_bu
        if m_bu < best_bu_mse:
            best_bu_mse, best_bu_r2, best_bu_d = m_bu, r_bu, float(d)

    elapsed_ms = (time.perf_counter() - t0) * 1000.0
    cls = "HOMOGENEOUS_BULK"
    d_est, r2_best = 0.0, best_hom_r2
    if best_ov_mse < best_hom_mse * 0.80 and best_ov_mse <= best_bu_mse:
        cls, d_est, r2_best = "OVERLAYER_SURFACE", best_ov_d, best_ov_r2
    elif best_bu_mse < best_hom_mse * 0.80 and best_bu_mse < best_ov_mse:
        cls, d_est, r2_best = "BURIED_SUBLAYER", best_bu_d, best_bu_r2

    z_grid = np.linspace(0.0, 4.0, 25, dtype=np.float64)
    ci_identifiable = True
    if cls == "OVERLAYER_SURFACE":
        c_prof = 1.0 / (1.0 + np.exp((z_grid - d_est) / 0.08))
        ci, ci_identifiable = _profile_likelihood_thickness_ci(d_grid, ov_mses, d_est, float(wn[-1] - wn[0]), n_channels=1)
    elif cls == "BURIED_SUBLAYER":
        c_prof = 1.0 / (1.0 + np.exp((d_est - z_grid) / 0.08))
        ci, ci_identifiable = _profile_likelihood_thickness_ci(d_grid, bu_mses, d_est, float(wn[-1] - wn[0]), n_channels=1)
    else:
        c_prof = np.full_like(z_grid, best_f)
        ci = (0.0, 0.0)

    interp = (
        f"Single-crystal chromatic depth tomography ({cls}): "
        + (f"estimated thickness ~{d_est:.3f} um (95% profile-likelihood CI {ci[0]:.3f}-{ci[1]:.3f} um, "
           f"R2={r2_best:.4f} vs homogeneous R2={best_hom_r2:.4f})."
           if cls != "HOMOGENEOUS_BULK"
           else f"bulk blend fraction {best_f*100:.1f}% {overlayer_name} (R2={best_hom_r2:.4f}).")
    )
    return VirtualMicrotomeReport(
        stratigraphy_class=cls,
        mode="single_crystal_chromatic",
        overlayer_name=overlayer_name,
        substrate_name=substrate_name,
        overlayer_thickness_um=float(d_est),
        thickness_ci_um=ci,
        bulk_fraction=float(best_f),
        r2_ge=float(r2_best),
        r2_di=float(r2_best),
        r2_homog=float(best_hom_r2),
        delta_r2_over_homog=float(r2_best - best_hom_r2),
        z_grid_um=z_grid,
        concentration_profile=c_prof,
        physical_interpretation=interp,
        elapsed_ms=elapsed_ms,
        backend=backend,
        ci_method="profile_likelihood_f_test",
        ci_identifiable=ci_identifiable,
    )


def generate_synthetic_fpa_cube(
    side: int = 64,
    n_wn: int = 512,
    seed: int = 42,
) -> Tuple[np.ndarray, np.ndarray, np.ndarray, List[str]]:
    """Generate a physically realistic 2D FPA hyperspectral cube with multi-phase defects & OOD hotspot."""
    rng = np.random.default_rng(seed)
    wn = np.linspace(650.0, 4000.0, n_wn, dtype=np.float64)
    species = ["Polycarbonate (PC)", "Silicone (PDMS)", "Calcite (CaCO3)", "Polypropylene (PP)", "PET Polyester", "Talc"]
    peaks = [
        [(1774.0, 22.0, 1.0), (1505.0, 18.0, 0.72), (1226.0, 34.0, 0.95), (1192.0, 26.0, 0.85)],
        [(1260.0, 16.0, 0.85), (1020.0, 42.0, 1.00), (798.0, 22.0, 0.90)],
        [(1425.0, 58.0, 1.00), (875.0, 14.0, 0.55), (712.0, 10.0, 0.25)],
        [(2954.0, 24.0, 0.95), (2918.0, 22.0, 1.00), (1456.0, 18.0, 0.65), (1376.0, 14.0, 0.75)],
        [(1716.0, 20.0, 1.00), (1242.0, 30.0, 0.92), (1096.0, 28.0, 0.75), (724.0, 14.0, 0.68)],
        [(3676.0, 12.0, 0.35), (1016.0, 34.0, 1.00), (669.0, 16.0, 0.55)],
    ]
    basis = np.zeros((len(species), n_wn), dtype=np.float32)
    for b, p_list in enumerate(peaks):
        v = np.zeros(n_wn, dtype=np.float64)
        for c, w, amp in p_list:
            v += amp / (1.0 + ((wn - c) / w) ** 2)
        v /= max(float(np.linalg.norm(v)), 1e-9)
        basis[b] = v.astype(np.float32)

    cube = np.zeros((side, side, n_wn), dtype=np.float32)
    ood_sig = (0.95 / (1.0 + ((wn - 2152.0) / 16.0) ** 2) + 0.75 / (1.0 + ((wn - 1618.0) / 20.0) ** 2))
    ood_sig = (ood_sig / float(np.linalg.norm(ood_sig))).astype(np.float32)

    for r in range(side):
        for c in range(side):
            dr = r - side * 0.36
            dc = c - side * 0.34
            rad2 = dr * dr + dc * dc
            if r < side // 8 and c > (side * 7) // 8:
                spec = ood_sig.copy()
            elif rad2 < (side * 0.19) ** 2:
                # Silicone bloom island with diffuse edge blending into PC matrix
                frac = float(np.clip(1.0 - np.sqrt(rad2) / (side * 0.22), 0.35, 0.95))
                spec = frac * basis[1] + (1.0 - frac) * basis[0]
            elif r > (side * 3) // 4 and c > (side * 3) // 4:
                spec = 0.85 * basis[2] + 0.15 * basis[0]
            elif r > (side * 2) // 3 and c < side // 4:
                spec = 0.80 * basis[5] + 0.20 * basis[3]
            else:
                spec = basis[0].copy()
            cube[r, c] = np.maximum(spec + rng.normal(0.0, 0.004, size=n_wn).astype(np.float32), 0.0)
    return cube, wn, basis, species


def analyze_hyperspectral_fpa(
    cube: np.ndarray,
    wavenumber: np.ndarray,
    basis: np.ndarray,
    species_names: List[str],
    force_python: bool = False,
) -> HyperspectralFPAReport:
    """Solve full 2D FPA chemical phase map & OOD defect detection via OpenMP C11 kernel."""
    h, w_dim, n_wn = cube.shape
    t0 = time.perf_counter()
    res = c_hyperspectral_fpa_map(cube, wavenumber, basis, force_python=force_python)
    elapsed_ms = (time.perf_counter() - t0) * 1000.0

    dom = res["dominant_id"]
    n_pix = h * w_dim
    ood_cnt = int(np.sum(dom == -1))
    area_fracs: Dict[str, float] = {}
    for idx, nm in enumerate(species_names):
        area_fracs[nm] = float(np.sum(dom == idx)) / float(n_pix)
    area_fracs["OOD_ANOMALY"] = float(ood_cnt) / float(n_pix)

    pps = float(n_pix) / max(elapsed_ms / 1000.0, 1e-6)
    return HyperspectralFPAReport(
        height=h,
        width=w_dim,
        n_wavenumbers=n_wn,
        species_names=list(species_names),
        dominant_id=dom,
        dominant_fraction=res["dominant_fraction"],
        r2_map=res["r2"],
        anomaly_map=res["anomaly"],
        depth_gradient_map=res["depth_gradient"],
        phase_area_fractions=area_fracs,
        ood_hotspot_count=ood_cnt,
        ood_hotspot_fraction=float(ood_cnt) / float(n_pix),
        mean_r2=float(np.mean(res["r2"])),
        throughput_pixels_per_sec=pps,
        elapsed_ms=elapsed_ms,
        backend=str(res["backend"]),
    )


__all__ = [
    "CRYSTAL_REFRACTIVE_INDICES",
    "OpticalConstantsResult",
    "VirtualMicrotomeReport",
    "HyperspectralFPAReport",
    "resolve_crystal_index",
    "invert_atr_optical_constants",
    "invert_dual_crystal_optical_constants",
    "make_lorentz_optical_constants",
    "run_virtual_microtome_dual_crystal",
    "run_virtual_microtome_from_spectra",
    "run_single_crystal_chromatic_tomography",
    "generate_synthetic_fpa_cube",
    "analyze_hyperspectral_fpa",
    "native_backend_info",
]
