/*
 * Spectra-Axiom v1.0.0 — Zero-Dependency C11 Electromagnetic & Vibrational Physics Core
 *
 * Compiles identically to:
 *   1. Native Linux shared library   (libspectra_axiom_core.so)
 *   2. Native Windows shared library (spectra_axiom_core.dll)
 *   3. Standalone native CLI binary  (spectra-axiom-native / .exe, < 400 KB, zero Python)
 *   4. WebAssembly module            (spectra-axiom-core.wasm, zero libc / nostdlib)
 *
 * Physics kernels:
 *   - Exact Radix-2 Cooley-Tukey FFT & Subtractive Kramers-Kronig Hilbert Transform
 *   - Exact Complex Fresnel ATR Forward & Iterative Optical Constant Inversion (n, k, eps', eps'', Im(-1/eps))
 *   - Exact 2x2 Abeles Electromagnetic Multilayer Thin-Film Transfer Matrix & 3D Virtual Microtome Depth Inversion
 *   - Damped Levenberg-Marquardt Multi-Oscillator Pseudo-Voigt Deconvolution
 *   - Continuous Kramers-Kronig Reflection Phase Recovery (-65 deg .. +65 deg)
 *   - Fast Native AirPLS Baseline Correction & Savitzky-Golay Conditioning
 *   - OpenMP-Parallel Hyperspectral FPA Chemical Imaging (H x W x N_wn -> phase, thickness proxy, OOD anomaly)
 */

#ifndef SPECTRA_AXIOM_CORE_H
#define SPECTRA_AXIOM_CORE_H

#include <stdint.h>
#include <stddef.h>

#ifdef _WIN32
  #define SA_EXPORT __declspec(dllexport)
#elif defined(__wasm__)
  #define SA_EXPORT __attribute__((visibility("default")))
#else
  #define SA_EXPORT __attribute__((visibility("default")))
#endif

#ifdef __cplusplus
extern "C" {
#endif

/* Library version and ABI check (returns 10000 for v1.0.0) */
SA_EXPORT int32_t sa_core_version(void);

/* Exact Radix-2 FFT (inverse = 0 forward, 1 inverse). n_pow2 must be power of 2. */
SA_EXPORT int32_t sa_fft_radix2(double *re, double *im, int32_t n_pow2, int32_t inverse);

/* Hilbert transform of real signal y[n] -> out[n] using zero-padded Radix-2 FFT.
 * work_re, work_im must each have length >= n_pow2 (smallest power of 2 >= 2*n). */
SA_EXPORT int32_t sa_hilbert_transform(
    const double *y, int32_t n, double *out,
    double *work_re, double *work_im, int32_t n_pow2
);

/* Exact unpolarized Fresnel ATR reflectance & absorbance (-log10 R) from complex index n(nu) + i*k(nu). */
SA_EXPORT int32_t sa_fresnel_atr_forward(
    const double *n_arr, const double *k_arr, int32_t n,
    double n_crystal, double theta_deg,
    double *out_r_atr, double *out_abs_atr
);

/* Iterative Exact Maxwell-Fresnel + Subtractive Kramers-Kronig ATR Inversion.
 * Recovers instrument-invariant n(nu), k(nu), eps_real(nu), eps_imag(nu), loss_fn Im(-1/eps),
 * and reconstructed ATR absorbance abs_recon(nu). Returns iteration count (>0) or negative on error. */
SA_EXPORT int32_t sa_fresnel_kk_invert(
    const double *wn, const double *abs_obs, int32_t n,
    double n_crystal, double theta_deg, double n_inf,
    int32_t max_iter, double tol,
    double *out_n, double *out_k,
    double *out_eps_re, double *out_eps_im,
    double *out_loss_fn, double *out_abs_recon,
    double *work_buf /* length >= 6 * n_pow2 */
);

/* Exact 2x2 Abeles complex electromagnetic transfer matrix for a thin overlayer
 * (index n_a + i*k_a, thickness d_um) on a semi-infinite substrate (index n_b + i*k_b)
 * probed through an ATR crystal (n_crystal, angle theta_deg). */
SA_EXPORT int32_t sa_fresnel_2layer_forward(
    const double *wn,
    const double *n_a, const double *k_a,
    const double *n_b, const double *k_b,
    int32_t n,
    double d_um, double n_crystal, double theta_deg,
    double *out_abs_atr
);

/* Dual-crystal (or single-crystal) 3D Virtual Microtome Depth Stratigraphy Solver.
 * Evaluates 3 physical hypotheses on pure optical constants (n_a, k_a) and (n_b, k_b):
 *   Class 0 = HOMOGENEOUS_BULK (effective-medium blend f_a in [0,1])
 *   Class 1 = OVERLAYER_SURFACE (A on top of B, thickness d_um in [0.01, 4.5])
 *   Class 2 = BURIED_SUBLAYER   (B on top of A, overlayer thickness d_um in [0.01, 4.5])
 * Also computes continuous Tikhonov-regularized non-negative depth profile c_a(z_j) across n_depth slices.
 * out_summary[8] = {best_class, best_d_um, best_bulk_frac, r2_ge, r2_di, mse_overlayer, mse_bulk, mse_buried}. */
SA_EXPORT int32_t sa_depth_tomography_2layer(
    const double *wn,
    const double *obs_ge, const double *obs_di, int32_t n,
    const double *n_a, const double *k_a,
    const double *n_b, const double *k_b,
    double n_ge, double n_di, double theta_deg,
    const double *z_grid_um, int32_t n_depth,
    double *out_c_profile,
    double *out_summary,
    double *work_buf /* length >= 6 * n */
);

/* Damped Levenberg-Marquardt Multi-Oscillator Pseudo-Voigt Deconvolution.
 * params_io has length 4 * n_peaks: [center, fwhm, amp, eta] per oscillator (updated in-place).
 * out_fit[n] receives reconstructed curve. out_metrics[2] = {r2, rmse}. */
SA_EXPORT int32_t sa_lorentz_voigt_fit(
    const double *wn, const double *y, int32_t n,
    double *params_io, int32_t n_peaks, int32_t max_iter,
    double *out_fit, double *out_metrics,
    double *work_buf /* length >= n * (4*n_peaks + 2) + (4*n_peaks)*(4*n_peaks) + 12*n_peaks */
);

/* Continuous Kramers-Kronig Reflection Phase Recovery scan (-65..+65 deg).
 * out_recovered[n] gets phase-corrected absorbance; out_metrics[3] = {best_phi_deg, neg_red_pct, r2_gain}. */
SA_EXPORT int32_t sa_kk_phase_scan(
    const double *y, int32_t n,
    double *out_recovered, double *out_metrics,
    double *work_buf /* length >= 3 * n_pow2 + 2 * n */
);

/* Fast Savitzky-Golay cubic 7-point smoothing & iterative asymmetric baseline correction. */
SA_EXPORT int32_t sa_condition_fast(
    const double *y_in, int32_t n, int32_t do_smooth,
    double *y_out, double *work_buf /* length >= 2 * n */
);

/* High-throughput OpenMP-parallel Hyperspectral FPA Chemical Imaging Kernel.
 * cube_flat: [n_pixels * n_wn] float32 absorbance spectra (row-major).
 * basis_flat: [n_basis * n_wn] float32 unit-normalized phase reference spectra.
 * wn: [n_wn] float64 wavenumber axis.
 * Outputs per pixel (length n_pixels):
 *   out_dom_id[p]: dominant phase index (0..n_basis-1), or -1 if OOD/low-SNR
 *   out_dom_frac[p]: weight fraction of dominant phase
 *   out_r2[p]: spectral reconstruction R^2
 *   out_anomaly[p]: unexplained peak residual ratio (OOD hotspot metric)
 *   out_depth_grad[p]: high-wn vs low-wn chromatic surface-enrichment index
 *   out_weights[p * n_basis]: non-negative unmixed phase weights. */
SA_EXPORT int32_t sa_hyperspectral_fpa_map(
    const float *cube_flat, int32_t n_pixels, int32_t n_wn,
    const double *wn,
    const float *basis_flat, int32_t n_basis,
    int32_t *out_dom_id,
    float *out_dom_frac,
    float *out_r2,
    float *out_anomaly,
    float *out_depth_grad,
    float *out_weights
);

/* ============================================================================
 * North Star II (v1.2.0) — Field-Ready Optical Physics Kernels (-nostdlib)
 * ============================================================================ */

/* Fabry-Perot interference fringe detector, thickness meter, and Huber-IRLS de-fringer.
 * out_metrics[6] = {applied (0/1), thickness_um, delta_wn_cm1, fringe_snr, fringe_amp, reduction_pct}.
 * work_buf length >= 3 * n_pow2 + 4 * n (where n_pow2 = next_pow2(2 * n)). */
SA_EXPORT int32_t sa_fabry_perot_defringe(
    const double *wn, const double *y, int32_t n,
    double n_film, double theta_deg, int32_t force_apply,
    double *out_y, double *out_metrics,
    double *work_buf
);

/* Iterative Resonant Mie Scattering EMSC (Van de Hulst basis + Kramers-Kronig dispersion coupling).
 * out_metrics[6] = {applied (0/1), eff_diameter_um, eff_n0, scatter_energy_ratio, disp_asym_before, disp_asym_after}.
 * work_buf length >= 3 * n_pow2 + 16 * n. */
SA_EXPORT int32_t sa_rmies_emsc_correct(
    const double *wn, const double *y, int32_t n,
    int32_t max_iter, int32_t force_apply,
    double *out_y, double *out_metrics,
    double *work_buf
);

/* Kubelka-Munk DRIFTS reflectance converter with Reststrahlen specular reflection diagnostic.
 * out_metrics[4] = {r_min, r_max, km_max, reststrahlen_index}. */
SA_EXPORT int32_t sa_kubelka_munk_convert(
    const double *r_in, int32_t n, int32_t is_percent,
    double *out_km, double *out_metrics
);

/* Exact 3-medium Abeles p-polarized IRRAS / Berreman LO-mode forward solver on metal substrates.
 * Computes grazing-incidence reflectance-absorbance -log10(Rp / Rp_bare) and dielectric energy-loss
 * function Im(-1 / eps(nu)). */
SA_EXPORT int32_t sa_irras_berreman_forward(
    const double *wn, const double *n_film, const double *k_film, int32_t n,
    double d_nm, double theta_deg, double n_metal, double k_metal,
    double *out_irras_abs, double *out_loss_fn
);

/* ============================================================================
 * North Star VI (v1.2.0) — Unified Stage 5 Epistemic Scoring Kernel (-nostdlib)
 * ============================================================================ */

/* Fast C11/WASM Stage 5 archetype scorer (50+ built-in + LocalLabPack custom archetypes).
 * arch_meta[6 * a + 0..5] = {mand_off, mand_cnt, supp_off, supp_cnt, forb_off, forb_cnt}.
 * out_summary[6] = {best_idx, second_idx, best_score, margin, best_mand_cov, tier_code (0..4)}. */
SA_EXPORT int32_t sa_stage5_score_archetypes(
    const double *wn, const double *y, const uint8_t *valid_mask, int32_t n,
    int32_t n_arch, const int32_t *arch_meta,
    const double *band_lo, const double *band_hi,
    const double *band_min_h, const double *band_weight, int32_t n_bands,
    double *out_scores, double *out_mand_cov, int32_t *out_forb_viol,
    double *out_summary
);

/* ============================================================================
 * North Star v4.0 (ABI 10400) — Adaptive NC Filter Stripper & Dual-Space Scorer
 * ============================================================================ */

/* Adaptive Nitrocellulose (NC) membrane filter detector & 7-oscillator pseudo-Voigt stripper.
 * Zero external spectra embedded (-nostdlib WASM-safe).
 * work_buf length >= 2 * n.
 * out_mask_lo / out_mask_hi: length 6 each (substrate-dominated mask windows).
 * out_metrics[4] = {detected (0/1), filter_frac, n_mask_wins, alpha_nc}. */
SA_EXPORT int32_t sa_nc_filter_strip(
    const double *wn, const double *y, int32_t n,
    double *out_y, double *out_mask_lo, double *out_mask_hi,
    double *out_metrics, double *work_buf
);

/* Dual-Space Envelope + 11-pt Quadratic Savitzky-Golay 1st-Derivative Cosine & Exact 2x2 NNLS.
 * Mirrors epistemic_engine.compute_dual_space_metrics (-nostdlib WASM-safe).
 * y_g: length n_grid (non-negative spectrum on uniform Dual-Space grid).
 * v_g: uint8_t length n_grid (valid mask with CO2 excluded).
 * b_env, b_d1: row-major [n_arch * n_grid] analytical reference banks.
 * fam_ids: int32_t length n_arch (integer family IDs for cross-family runner-up margin).
 * fp_a: optional uint8_t length n_grid (footprint mask for idx_a; NULL if unused).
 * work_buf: length >= n_grid.
 * out_env_cos, out_d1_cos: length n_arch.
 * out_summary[12] = {
 *   ds_top1_idx, ds_top1_score, ds_margin,
 *   env_cos_a, d1_cos_a, unexp_e_a, ds_r2_a,
 *   comp_r2, comp_gain, comp_cos, nnls_c0, nnls_c1
 * }. */
SA_EXPORT int32_t sa_dual_space_score(
    const double *y_g, const uint8_t *v_g, int32_t n_grid,
    int32_t n_arch, const double *b_env, const double *b_d1,
    const int32_t *fam_ids, const uint8_t *fp_a,
    int32_t idx_a, int32_t idx_b,
    double *out_env_cos, double *out_d1_cos,
    double *out_summary, double *work_buf
);

#ifdef __cplusplus
}
#endif

#endif /* SPECTRA_AXIOM_CORE_H */
