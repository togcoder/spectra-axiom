/*
 * Spectra-Axiom v1.0.0 — Zero-Dependency C11 Electromagnetic & Vibrational Physics Core
 *
 * Self-contained numeric implementation supporting:
 *   - Native x86_64 / arm64 shared libraries (.so / .dll) with optional OpenMP (-fopenmp)
 *   - Standalone native CLI executables (< 400 KB, zero Python)
 *   - Bare-metal WebAssembly (-target=wasm32 -nostdlib) with zero libc dependency
 */

#include "spectra_axiom_core.h"

#ifndef __wasm__
  #include <math.h>
  #ifdef _OPENMP
    #include <omp.h>
  #endif
  #define SA_SQRT(x)    sqrt(x)
  #define SA_SIN(x)     sin(x)
  #define SA_COS(x)     cos(x)
  #define SA_EXP(x)     exp(x)
  #define SA_LOG(x)     log(x)
  #define SA_LOG10(x)   log10(x)
  #define SA_FABS(x)    fabs(x)
  #define SA_ATAN2(y,x) atan2((y),(x))
#else
  /* Bare-metal IEEE-754 math helpers for nostdlib wasm32 (accurate to < 1e-12) */
  static double sa_fabs(double x) { return x < 0.0 ? -x : x; }
  static double sa_sqrt(double x) {
      if (x <= 0.0) return 0.0;
      double g = x > 1.0 ? x * 0.5 : 1.0;
      for (int i = 0; i < 40; ++i) {
          double ng = 0.5 * (g + x / g);
          if (sa_fabs(ng - g) <= 1e-15 * ng) break;
          g = ng;
      }
      return g;
  }
  static double sa_sin(double x) {
      const double PI = 3.14159265358979323846;
      const double TWO_PI = 6.28318530717958647692;
      long long k = (long long)(x / TWO_PI);
      x -= (double)k * TWO_PI;
      if (x > PI) x -= TWO_PI;
      if (x < -PI) x += TWO_PI;
      if (x > 0.5 * PI) x = PI - x;
      else if (x < -0.5 * PI) x = -PI - x;
      double x2 = x * x;
      double term = x, sum = x;
      for (int i = 1; i <= 11; ++i) {
          term *= -x2 / (double)((2 * i) * (2 * i + 1));
          sum += term;
      }
      return sum;
  }
  static double sa_cos(double x) { return sa_sin(x + 1.57079632679489661923); }
  static double sa_exp(double x) {
      if (x < -700.0) return 0.0;
      if (x > 700.0) return 1e304;
      const double LN2 = 0.69314718055994530942;
      int k = (int)(x / LN2 + (x >= 0.0 ? 0.5 : -0.5));
      double r = x - (double)k * LN2;
      double term = 1.0, sum = 1.0;
      for (int i = 1; i <= 18; ++i) {
          term *= r / (double)i;
          sum += term;
      }
      if (k > 0) { while (k--) sum *= 2.0; }
      else if (k < 0) { while (k++) sum *= 0.5; }
      return sum;
  }
  static double sa_log(double x) {
      if (x <= 1e-300) return -690.7755278982137;
      int k = 0;
      while (x >= 2.0) { x *= 0.5; ++k; }
      while (x < 0.5)  { x *= 2.0; --k; }
      double y = (x - 1.0) / (x + 1.0);
      double y2 = y * y, term = y, sum = 0.0;
      for (int i = 0; i < 16; ++i) {
          sum += term / (double)(2 * i + 1);
          term *= y2;
      }
      return 2.0 * sum + (double)k * 0.69314718055994530942;
  }
  static double sa_log10(double x) { return sa_log(x) * 0.43429448190325182765; }
  static double sa_atan(double z) {
      int sign = z < 0.0 ? -1 : 1;
      z = sa_fabs(z);
      int inv = 0;
      if (z > 1.0) { z = 1.0 / z; inv = 1; }
      z = z / (1.0 + sa_sqrt(1.0 + z * z));
      z = z / (1.0 + sa_sqrt(1.0 + z * z));
      double z2 = z * z, term = z, sum = 0.0;
      for (int i = 0; i < 12; ++i) {
          sum += (i % 2 == 0 ? term : -term) / (double)(2 * i + 1);
          term *= z2;
      }
      double res = 4.0 * sum;
      if (inv) res = 1.57079632679489661923 - res;
      return sign * res;
  }
  static double sa_atan2(double y, double x) {
      const double PI = 3.14159265358979323846;
      if (x > 0.0) return sa_atan(y / x);
      if (x < 0.0 && y >= 0.0) return sa_atan(y / x) + PI;
      if (x < 0.0 && y < 0.0)  return sa_atan(y / x) - PI;
      if (y > 0.0) return 0.5 * PI;
      if (y < 0.0) return -0.5 * PI;
      return 0.0;
  }
  #define SA_SQRT(x)    sa_sqrt(x)
  #define SA_SIN(x)     sa_sin(x)
  #define SA_COS(x)     sa_cos(x)
  #define SA_EXP(x)     sa_exp(x)
  #define SA_LOG(x)     sa_log(x)
  #define SA_LOG10(x)   sa_log10(x)
  #define SA_FABS(x)    sa_fabs(x)
  #define SA_ATAN2(y,x) sa_atan2((y),(x))

  extern unsigned char __heap_base;
  static uint32_t sa_wasm_heap_ptr = 0;
  SA_EXPORT void sa_wasm_reset(void) {
      sa_wasm_heap_ptr = (uint32_t)(uintptr_t)&__heap_base;
  }
  SA_EXPORT uint32_t sa_wasm_alloc(uint32_t nbytes) {
      if (sa_wasm_heap_ptr == 0) sa_wasm_heap_ptr = (uint32_t)(uintptr_t)&__heap_base;
      if (sa_wasm_heap_ptr > UINT32_MAX - 7u) return 0u;
      uint32_t p = (sa_wasm_heap_ptr + 7u) & ~7u;
      if (nbytes > UINT32_MAX - p) return 0u;
      uint64_t end = (uint64_t)p + (uint64_t)nbytes;
      uint64_t cur_bytes = (uint64_t)__builtin_wasm_memory_size(0) * 65536ULL;
      if (end > cur_bytes) {
          uint64_t need_bytes = end - cur_bytes;
          uint64_t pages = (need_bytes + 65535ULL) / 65536ULL;
          uint64_t cur_pages = (uint64_t)__builtin_wasm_memory_size(0);
          if (pages > 4096ULL || cur_pages + pages > 4096ULL) return 0u;
          if (__builtin_wasm_memory_grow(0, (size_t)pages) == (size_t)-1) return 0u;
      }
      sa_wasm_heap_ptr = (uint32_t)end;
      return p;
  }
  void *memset(void *dst, int val, size_t n) {
      unsigned char *p = (unsigned char *)dst;
      for (size_t i = 0; i < n; ++i) p[i] = (unsigned char)val;
      return dst;
  }
  void *memcpy(void *dst, const void *src, size_t n) {
      unsigned char *d = (unsigned char *)dst;
      const unsigned char *s = (const unsigned char *)src;
      for (size_t i = 0; i < n; ++i) d[i] = s[i];
      return dst;
  }
#endif

static const double SA_PI = 3.14159265358979323846;
static const double SA_LN2 = 0.69314718055994530942;

typedef struct { double r; double i; } sa_cpx;

static inline sa_cpx c_add(sa_cpx a, sa_cpx b) { sa_cpx c = {a.r + b.r, a.i + b.i}; return c; }
static inline sa_cpx c_sub(sa_cpx a, sa_cpx b) { sa_cpx c = {a.r - b.r, a.i - b.i}; return c; }
static inline sa_cpx c_mul(sa_cpx a, sa_cpx b) {
    sa_cpx c = {a.r * b.r - a.i * b.i, a.r * b.i + a.i * b.r};
    return c;
}
static inline sa_cpx c_div(sa_cpx a, sa_cpx b) {
    double d = b.r * b.r + b.i * b.i;
    if (d < 1e-30) d = 1e-30;
    sa_cpx c = {(a.r * b.r + a.i * b.i) / d, (a.i * b.r - a.r * b.i) / d};
    return c;
}
static inline double c_abs2(sa_cpx a) { return a.r * a.r + a.i * a.i; }
static inline sa_cpx c_exp(sa_cpx z) {
    double e = SA_EXP(z.r > 60.0 ? 60.0 : (z.r < -60.0 ? -60.0 : z.r));
    sa_cpx out = {e * SA_COS(z.i), e * SA_SIN(z.i)};
    return out;
}

#define SA_MAX_POINTS 1048576
#define SA_MAX_PIXELS 16777216

static int32_t next_pow2(int32_t m) {
    if (m <= 0 || m > (1 << 29)) return -1;
    int32_t p = 1;
    while (p < m) p <<= 1;
    return p;
}

SA_EXPORT int32_t sa_core_version(void) {
    return 10400; /* v4.0.0 Full-Platform NC Filter Strip + Dual-Space 2x2 NNLS + 68-Archetype Core */
}

/* ============================================================================
 * 1. EXACT RADIX-2 COOLEY-TUKEY FFT & HILBERT TRANSFORM
 * ============================================================================ */
SA_EXPORT int32_t sa_fft_radix2(double *re, double *im, int32_t n, int32_t inverse) {
    if (!re || !im || n <= 0 || n > (1 << 22) || (n & (n - 1)) != 0) return -1;
    for (int32_t i = 1, j = 0; i < n; ++i) {
        int32_t bit = n >> 1;
        for (; j & bit; bit >>= 1) j ^= bit;
        j ^= bit;
        if (i < j) {
            double tr = re[i]; re[i] = re[j]; re[j] = tr;
            double ti = im[i]; im[i] = im[j]; im[j] = ti;
        }
    }
    for (int32_t len = 2; len <= n; len <<= 1) {
        double ang = (inverse ? 2.0 : -2.0) * SA_PI / (double)len;
        double wlen_r = SA_COS(ang);
        double wlen_i = SA_SIN(ang);
        int32_t half = len >> 1;
        for (int32_t i = 0; i < n; i += len) {
            double wr = 1.0, wi = 0.0;
            for (int32_t j = 0; j < half; ++j) {
                int32_t u = i + j;
                int32_t v = u + half;
                double vr = re[v] * wr - im[v] * wi;
                double vi = re[v] * wi + im[v] * wr;
                re[v] = re[u] - vr;
                im[v] = im[u] - vi;
                re[u] += vr;
                im[u] += vi;
                double nwr = wr * wlen_r - wi * wlen_i;
                wi = wr * wlen_i + wi * wlen_r;
                wr = nwr;
            }
        }
    }
    if (inverse) {
        double inv_n = 1.0 / (double)n;
        for (int32_t i = 0; i < n; ++i) {
            re[i] *= inv_n;
            im[i] *= inv_n;
        }
    }
    return 0;
}

SA_EXPORT int32_t sa_hilbert_transform(
    const double *y, int32_t n, double *out,
    double *work_re, double *work_im, int32_t n_pow2
) {
    if (!y || !out || !work_re || !work_im || n <= 2 || n > SA_MAX_POINTS || n_pow2 <= 0 || n_pow2 > (1 << 22) || n_pow2 < 2 * n || (n_pow2 & (n_pow2 - 1)) != 0) return -1;
    int32_t pad = (n_pow2 - n) / 2;
    for (int32_t i = 0; i < n_pow2; ++i) {
        work_re[i] = 0.0;
        work_im[i] = 0.0;
    }
    for (int32_t i = 0; i < n; ++i) work_re[pad + i] = y[i];
    int32_t mirror_len = n < pad ? n : pad;
    for (int32_t i = 1; i <= mirror_len; ++i) {
        double taper = 0.5 * (1.0 + SA_COS(SA_PI * (double)i / (double)(mirror_len + 1)));
        work_re[pad - i] = y[i < n ? i : n - 1] * taper;
        if (pad + n - 1 + i < n_pow2) {
            int32_t idx_r = n - 1 - i;
            work_re[pad + n - 1 + i] = y[idx_r >= 0 ? idx_r : 0] * taper;
        }
    }

    if (sa_fft_radix2(work_re, work_im, n_pow2, 0) != 0) return -2;

    int32_t half = n_pow2 >> 1;
    for (int32_t i = 1; i < half; ++i) {
        work_re[i] *= 2.0;
        work_im[i] *= 2.0;
    }
    for (int32_t i = half + 1; i < n_pow2; ++i) {
        work_re[i] = 0.0;
        work_im[i] = 0.0;
    }

    if (sa_fft_radix2(work_re, work_im, n_pow2, 1) != 0) return -3;

    for (int32_t i = 0; i < n; ++i) out[i] = work_im[pad + i];
    return 0;
}

/* ============================================================================
 * 2. EXACT MAXWELL-FRESNEL ATR FORWARD & KRAMERS-KRONIG OPTICAL INVERSION
 * ============================================================================ */
static inline double fresnel_atr_point(double n2, double k2, double n1, double sin_t, double cos_t) {
    if (n2 < 0.05) n2 = 0.05;
    if (k2 < 0.0) k2 = 0.0;
    sa_cpx n_hat = {n2, k2};
    sa_cpx n_hat2 = c_mul(n_hat, n_hat);
    double n1s = n1 * sin_t;
    double n1c = n1 * cos_t;

    sa_cpx arg = {n_hat2.r - n1s * n1s, n_hat2.i};
    double mag = SA_SQRT(arg.r * arg.r + arg.i * arg.i);
    double kz_re = SA_SQRT(0.5 * (mag + arg.r > 0.0 ? mag + arg.r : 0.0));
    double kz_im = SA_SQRT(0.5 * (mag - arg.r > 0.0 ? mag - arg.r : 0.0));
    sa_cpx kz2 = {kz_re, kz_im};

    sa_cpx kz1 = {n1c, 0.0};
    sa_cpx rs = c_div(c_sub(kz1, kz2), c_add(kz1, kz2));

    sa_cpx p1 = {n_hat2.r * cos_t, n_hat2.i * cos_t};
    sa_cpx p2 = {n1 * kz2.r, n1 * kz2.i};
    sa_cpx rp = c_div(c_sub(p1, p2), c_add(p1, p2));

    double R = 0.5 * (c_abs2(rs) + c_abs2(rp));
    if (R < 1e-9) R = 1e-9;
    if (R > 1.0)  R = 1.0;
    return R;
}

static inline void fresnel_atr_sp_R(
    double n2, double k2, double n1, double sin_t, double cos_t,
    double *out_Rs, double *out_Rp
) {
    if (n2 < 0.05) n2 = 0.05;
    if (k2 < 0.0) k2 = 0.0;
    sa_cpx n_hat = {n2, k2};
    sa_cpx n_hat2 = c_mul(n_hat, n_hat);
    double n1s = n1 * sin_t;
    double n1c = n1 * cos_t;

    sa_cpx arg = {n_hat2.r - n1s * n1s, n_hat2.i};
    double mag = SA_SQRT(arg.r * arg.r + arg.i * arg.i);
    double kz_re = SA_SQRT(0.5 * (mag + arg.r > 0.0 ? mag + arg.r : 0.0));
    double kz_im = SA_SQRT(0.5 * (mag - arg.r > 0.0 ? mag - arg.r : 0.0));
    sa_cpx kz2 = {kz_re, kz_im};

    sa_cpx kz1 = {n1c, 0.0};
    sa_cpx rs = c_div(c_sub(kz1, kz2), c_add(kz1, kz2));

    sa_cpx p1 = {n_hat2.r * cos_t, n_hat2.i * cos_t};
    sa_cpx p2 = {n1 * kz2.r, n1 * kz2.i};
    sa_cpx rp = c_div(c_sub(p1, p2), c_add(p1, p2));

    *out_Rs = c_abs2(rs);
    *out_Rp = c_abs2(rp);
}

SA_EXPORT int32_t sa_fresnel_atr_forward(
    const double *n_arr, const double *k_arr, int32_t n,
    double n_crystal, double theta_deg,
    double *out_r_atr, double *out_abs_atr
) {
    if (!n_arr || !k_arr || n <= 0 || n > SA_MAX_POINTS || n_crystal <= 1.0 || theta_deg <= 1.0 || theta_deg >= 89.0) return -1;
    double rad = theta_deg * (SA_PI / 180.0);
    double sin_t = SA_SIN(rad);
    double cos_t = SA_COS(rad);
    for (int32_t i = 0; i < n; ++i) {
        double R = fresnel_atr_point(n_arr[i], k_arr[i], n_crystal, sin_t, cos_t);
        if (out_r_atr) out_r_atr[i] = R;
        if (out_abs_atr) out_abs_atr[i] = -SA_LOG10(R);
    }
    return 0;
}

/* Exact Bertie-Eysel / Yamamoto-Ishida complex reflection-phase Kramers-Kronig
 * ATR optical constant inversion. Handles arbitrarily strong Reststrahlen bands
 * (including sub-unity n < 1.0 and critical-angle crossings n > n_c) without
 * Newton divergence. */
SA_EXPORT int32_t sa_fresnel_kk_invert(
    const double *wn, const double *abs_obs, int32_t n,
    double n_crystal, double theta_deg, double n_inf,
    int32_t max_iter, double tol,
    double *out_n, double *out_k,
    double *out_eps_re, double *out_eps_im,
    double *out_loss_fn, double *out_abs_recon,
    double *work_buf
) {
    if (!wn || !abs_obs || !out_n || !out_k || !work_buf || n < 16 || n > SA_MAX_POINTS || n_inf <= 0.5 || n_crystal <= n_inf + 0.05 || theta_deg <= 1.0 || theta_deg >= 89.0) return -1;
    if (max_iter < 1) max_iter = 25;
    if (tol <= 0.0) tol = 1e-5;

    int32_t n_pow2 = next_pow2(2 * n);
    if (n_pow2 <= 0) return -1;
    double *w_re = work_buf;
    double *w_im = work_buf + n_pow2;
    double *h_phi = work_buf + 2 * n_pow2;
    double *R_s_arr = work_buf + 3 * n_pow2;
    double *ln_r_arr = work_buf + 3 * n_pow2 + n;
    double *R_unpol = work_buf + 3 * n_pow2 + 2 * n;

    double rad = theta_deg * (SA_PI / 180.0);
    double sin_t = SA_SIN(rad);
    double cos_t = SA_COS(rad);
    double n1s = n_crystal * sin_t;
    double n1s2 = n1s * n1s;
    double kz1 = n_crystal * cos_t;

    /* Sign convention: for increasing wn, H[ln|r_s|] adds directly to phi_inf. */
    double phase_sign = (wn[n - 1] >= wn[0]) ? 1.0 : -1.0;

    /* Exact TIR evanescent baseline phase shift at transparent n_inf (k = 0). */
    double tir_diff = n1s2 - n_inf * n_inf;
    double phi_inf = (tir_diff > 0.0) ? (-2.0 * SA_ATAN2(SA_SQRT(tir_diff), kz1)) : 0.0;

    /* Initialize R_unpol = 10^(-A_obs) and R_s via 45-deg TIR identity R_p ~ R_s^2. */
    for (int32_t i = 0; i < n; ++i) {
        double a = abs_obs[i] > 0.0 ? abs_obs[i] : 0.0;
        double ru = SA_EXP(-a * 2.30258509299404568402);
        if (ru < 1e-9) ru = 1e-9;
        if (ru > 1.0)  ru = 1.0;
        R_unpol[i] = ru;
        double rs0 = 0.5 * (-1.0 + SA_SQRT(1.0 + 8.0 * ru));
        if (rs0 < 1e-8) rs0 = 1e-8;
        if (rs0 > 1.0)  rs0 = 1.0;
        R_s_arr[i] = rs0;
        out_n[i] = n_inf;
        out_k[i] = 0.01;
    }

    int32_t anchor_cnt = (n / 20 > 4 ? n / 20 : 4);
    int32_t anchor_start = (wn[n - 1] >= wn[0]) ? (n - anchor_cnt) : 0;

    int32_t it_done = 0;
    for (int32_t it = 0; it < max_iter; ++it) {
        it_done = it + 1;
        for (int32_t i = 0; i < n; ++i) {
            double rs_clamped = R_s_arr[i] > 1e-12 ? R_s_arr[i] : 1e-12;
            ln_r_arr[i] = 0.5 * SA_LOG(rs_clamped);
        }
        if (sa_hilbert_transform(ln_r_arr, n, h_phi, w_re, w_im, n_pow2) != 0) return -2;

        double h_anchor = 0.0;
        for (int32_t j = 0; j < anchor_cnt; ++j) h_anchor += h_phi[anchor_start + j];
        h_anchor /= (double)anchor_cnt;

        double max_dRs = 0.0;
        for (int32_t i = 0; i < n; ++i) {
            double phi = phi_inf + phase_sign * (h_phi[i] - h_anchor);
            double r_mag = SA_SQRT(R_s_arr[i] > 1e-12 ? R_s_arr[i] : 1e-12);
            sa_cpx r_cpx = {r_mag * SA_COS(phi), r_mag * SA_SIN(phi)};
            sa_cpx one = {1.0, 0.0};
            sa_cpx num = c_sub(one, r_cpx);
            sa_cpx den = c_add(one, r_cpx);
            sa_cpx ratio = c_div(num, den);
            sa_cpx kz2 = {kz1 * ratio.r, kz1 * ratio.i};

            /* n_hat^2 = (n1 sin theta)^2 + kz2^2 */
            sa_cpx kz2_sq = c_mul(kz2, kz2);
            sa_cpx n2_sq = {n1s2 + kz2_sq.r, kz2_sq.i};
            double mag2 = SA_SQRT(n2_sq.r * n2_sq.r + n2_sq.i * n2_sq.i);
            double n_new = SA_SQRT(0.5 * (mag2 + n2_sq.r > 0.0 ? mag2 + n2_sq.r : 0.0));
            double k_new = SA_SQRT(0.5 * (mag2 - n2_sq.r > 0.0 ? mag2 - n2_sq.r : 0.0));
            if (n2_sq.i < 0.0) k_new = 0.0;
            if (n_new < 0.05) n_new = 0.05;
            if (k_new < 0.0)  k_new = 0.0;
            if (k_new > 6.0)  k_new = 6.0;

            out_n[i] = (it == 0) ? n_new : (0.70 * n_new + 0.30 * out_n[i]);
            out_k[i] = (it == 0) ? k_new : (0.70 * k_new + 0.30 * out_k[i]);

            double Rs_c = 0.0, Rp_c = 0.0;
            fresnel_atr_sp_R(out_n[i], out_k[i], n_crystal, sin_t, cos_t, &Rs_c, &Rp_c);
            double Ru_c = 0.5 * (Rs_c + Rp_c);
            if (Ru_c < 1e-12) Ru_c = 1e-12;
            double sp_ratio = Rs_c / Ru_c;
            if (sp_ratio < 0.2) sp_ratio = 0.2;
            if (sp_ratio > 2.0) sp_ratio = 2.0;
            double Rs_new = R_unpol[i] * sp_ratio;
            if (Rs_new < 1e-10) Rs_new = 1e-10;
            if (Rs_new > 1.0)   Rs_new = 1.0;

            double diff = SA_FABS(Rs_new - R_s_arr[i]);
            if (diff > max_dRs) max_dRs = diff;
            R_s_arr[i] = 0.70 * Rs_new + 0.30 * R_s_arr[i];
        }
        if (max_dRs < tol) break;
    }

    for (int32_t i = 0; i < n; ++i) {
        double nv = out_n[i], kv = out_k[i];
        double er = nv * nv - kv * kv;
        double ei = 2.0 * nv * kv;
        double denom = er * er + ei * ei;
        if (denom < 1e-12) denom = 1e-12;
        if (out_eps_re) out_eps_re[i] = er;
        if (out_eps_im) out_eps_im[i] = ei;
        if (out_loss_fn) out_loss_fn[i] = ei / denom;
        if (out_abs_recon) {
            double R = fresnel_atr_point(nv, kv, n_crystal, sin_t, cos_t);
            out_abs_recon[i] = -SA_LOG10(R);
        }
    }
    return it_done;
}

/* ============================================================================
 * 3. EXACT 2x2 ABELES THIN-FILM FRESNEL MATRIX & 3D VIRTUAL MICROTOME
 * ============================================================================ */
static inline double fresnel_2layer_point(
    double wn_cm1,
    double na, double ka,
    double nb, double kb,
    double d_um, double n0, double sin_t, double cos_t
) {
    if (d_um <= 1e-6) return fresnel_atr_point(nb, kb, n0, sin_t, cos_t);
    if (na < 0.05) na = 0.05;
    if (ka < 0.0)  ka = 0.0;
    if (nb < 0.05) nb = 0.05;
    if (kb < 0.0)  kb = 0.0;

    sa_cpx ea = {na * na - ka * ka, 2.0 * na * ka};
    sa_cpx eb = {nb * nb - kb * kb, 2.0 * nb * kb};
    double n0s2 = (n0 * sin_t) * (n0 * sin_t);

    sa_cpx kza_arg = {ea.r - n0s2, ea.i};
    double ma = SA_SQRT(kza_arg.r * kza_arg.r + kza_arg.i * kza_arg.i);
    sa_cpx kza = {SA_SQRT(0.5 * (ma + kza_arg.r > 0.0 ? ma + kza_arg.r : 0.0)),
                  SA_SQRT(0.5 * (ma - kza_arg.r > 0.0 ? ma - kza_arg.r : 0.0))};

    sa_cpx kzb_arg = {eb.r - n0s2, eb.i};
    double mb = SA_SQRT(kzb_arg.r * kzb_arg.r + kzb_arg.i * kzb_arg.i);
    sa_cpx kzb = {SA_SQRT(0.5 * (mb + kzb_arg.r > 0.0 ? mb + kzb_arg.r : 0.0)),
                  SA_SQRT(0.5 * (mb - kzb_arg.r > 0.0 ? mb - kzb_arg.r : 0.0))};

    sa_cpx kz0 = {n0 * cos_t, 0.0};
    double pref = 2.0 * SA_PI * wn_cm1 * (d_um * 1e-4);
    sa_cpx phase2_arg = {-2.0 * pref * kza.i, 2.0 * pref * kza.r};
    sa_cpx e2ib = c_exp(phase2_arg);

    sa_cpx one = {1.0, 0.0};
    sa_cpx r01_s = c_div(c_sub(kz0, kza), c_add(kz0, kza));
    sa_cpx r12_s = c_div(c_sub(kza, kzb), c_add(kza, kzb));
    sa_cpx rs = c_div(c_add(r01_s, c_mul(r12_s, e2ib)),
                      c_add(one, c_mul(c_mul(r01_s, r12_s), e2ib)));

    sa_cpx e0 = {n0 * n0, 0.0};
    sa_cpx p01_a = c_mul(ea, kz0), p01_b = c_mul(e0, kza);
    sa_cpx r01_p = c_div(c_sub(p01_a, p01_b), c_add(p01_a, p01_b));
    sa_cpx p12_a = c_mul(eb, kza), p12_b = c_mul(ea, kzb);
    sa_cpx r12_p = c_div(c_sub(p12_a, p12_b), c_add(p12_a, p12_b));
    sa_cpx rp = c_div(c_add(r01_p, c_mul(r12_p, e2ib)),
                      c_add(one, c_mul(c_mul(r01_p, r12_p), e2ib)));

    double R = 0.5 * (c_abs2(rs) + c_abs2(rp));
    if (R < 1e-9) R = 1e-9;
    if (R > 1.0)  R = 1.0;
    return R;
}

SA_EXPORT int32_t sa_fresnel_2layer_forward(
    const double *wn,
    const double *n_a, const double *k_a,
    const double *n_b, const double *k_b,
    int32_t n,
    double d_um, double n_crystal, double theta_deg,
    double *out_abs_atr
) {
    if (!wn || !n_a || !k_a || !n_b || !k_b || !out_abs_atr || n <= 0 || n > SA_MAX_POINTS || n_crystal <= 1.0 || theta_deg <= 1.0 || theta_deg >= 89.0 || d_um < 0.0) return -1;
    double rad = theta_deg * (SA_PI / 180.0);
    double sin_t = SA_SIN(rad), cos_t = SA_COS(rad);
    for (int32_t i = 0; i < n; ++i) {
        double R = fresnel_2layer_point(wn[i], n_a[i], k_a[i], n_b[i], k_b[i], d_um, n_crystal, sin_t, cos_t);
        out_abs_atr[i] = -SA_LOG10(R);
    }
    return 0;
}

static double compute_r2(const double *obs, const double *pred, int32_t n) {
    double mean = 0.0;
    for (int32_t i = 0; i < n; ++i) mean += obs[i];
    mean /= (double)n;
    double ss_tot = 0.0, ss_res = 0.0;
    for (int32_t i = 0; i < n; ++i) {
        double d0 = obs[i] - mean, dr = obs[i] - pred[i];
        ss_tot += d0 * d0;
        ss_res += dr * dr;
    }
    if (ss_tot < 1e-18) return 0.0;
    return 1.0 - (ss_res / ss_tot);
}

static double eval_2layer_joint_mse(
    const double *wn, const double *obs_ge, const double *obs_di, int32_t n,
    const double *n_top, const double *k_top,
    const double *n_sub, const double *k_sub,
    double d_um, double n_ge, double n_di, double sin_t, double cos_t,
    double *pred_ge, double *pred_di,
    double *out_r2_ge, double *out_r2_di
) {
    double mse = 0.0;
    int32_t cnt = 0;
    if (obs_ge) {
        double s_obs = 0.0, s_op = 0.0, s_pp = 0.0;
        for (int32_t i = 0; i < n; ++i) {
            double R = fresnel_2layer_point(wn[i], n_top[i], k_top[i], n_sub[i], k_sub[i], d_um, n_ge, sin_t, cos_t);
            pred_ge[i] = -SA_LOG10(R);
            s_op += obs_ge[i] * pred_ge[i];
            s_pp += pred_ge[i] * pred_ge[i];
            s_obs += obs_ge[i] * obs_ge[i];
        }
        double alpha = s_pp > 1e-15 ? (s_op / s_pp) : 1.0;
        if (alpha < 0.2) alpha = 0.2;
        if (alpha > 5.0) alpha = 5.0;
        double err_sq = 0.0;
        for (int32_t i = 0; i < n; ++i) {
            pred_ge[i] *= alpha;
            double d = obs_ge[i] - pred_ge[i];
            err_sq += d * d;
        }
        mse += err_sq / (s_obs > 1e-15 ? s_obs : 1.0);
        if (out_r2_ge) *out_r2_ge = compute_r2(obs_ge, pred_ge, n);
        ++cnt;
    }
    if (obs_di) {
        double s_obs = 0.0, s_op = 0.0, s_pp = 0.0;
        for (int32_t i = 0; i < n; ++i) {
            double R = fresnel_2layer_point(wn[i], n_top[i], k_top[i], n_sub[i], k_sub[i], d_um, n_di, sin_t, cos_t);
            pred_di[i] = -SA_LOG10(R);
            s_op += obs_di[i] * pred_di[i];
            s_pp += pred_di[i] * pred_di[i];
            s_obs += obs_di[i] * obs_di[i];
        }
        double alpha = s_pp > 1e-15 ? (s_op / s_pp) : 1.0;
        if (alpha < 0.2) alpha = 0.2;
        if (alpha > 5.0) alpha = 5.0;
        double err_sq = 0.0;
        for (int32_t i = 0; i < n; ++i) {
            pred_di[i] *= alpha;
            double d = obs_di[i] - pred_di[i];
            err_sq += d * d;
        }
        mse += err_sq / (s_obs > 1e-15 ? s_obs : 1.0);
        if (out_r2_di) *out_r2_di = compute_r2(obs_di, pred_di, n);
        ++cnt;
    }
    return cnt > 0 ? mse / (double)cnt : 1e9;
}

SA_EXPORT int32_t sa_depth_tomography_2layer(
    const double *wn,
    const double *obs_ge, const double *obs_di, int32_t n,
    const double *n_a, const double *k_a,
    const double *n_b, const double *k_b,
    double n_ge, double n_di, double theta_deg,
    const double *z_grid_um, int32_t n_depth,
    double *out_c_profile,
    double *out_summary,
    double *work_buf
) {
    if (!wn || (!obs_ge && !obs_di) || !n_a || !k_a || !n_b || !k_b || !work_buf || n < 16 || n > SA_MAX_POINTS || theta_deg <= 1.0 || theta_deg >= 89.0) return -1;
    double rad = theta_deg * (SA_PI / 180.0);
    double sin_t = SA_SIN(rad), cos_t = SA_COS(rad);

    double *pred_ge = work_buf;
    double *pred_di = work_buf + n;
    double *n_mix   = work_buf + 2 * n;
    double *k_mix   = work_buf + 3 * n;

    double best_bulk_mse = 1e9, best_bulk_f = 0.5, bulk_r2_ge = 0.0, bulk_r2_di = 0.0;
    for (int32_t step = 1; step <= 49; ++step) {
        double f = (double)step / 50.0;
        for (int32_t i = 0; i < n; ++i) {
            n_mix[i] = f * n_a[i] + (1.0 - f) * n_b[i];
            k_mix[i] = f * k_a[i] + (1.0 - f) * k_b[i];
        }
        double r2g = 0.0, r2d = 0.0;
        double mse = eval_2layer_joint_mse(
            wn, obs_ge, obs_di, n, n_mix, k_mix, n_mix, k_mix, 0.0, n_ge, n_di, sin_t, cos_t,
            pred_ge, pred_di, &r2g, &r2d
        );
        if (mse < best_bulk_mse) {
            best_bulk_mse = mse; best_bulk_f = f; bulk_r2_ge = r2g; bulk_r2_di = r2d;
        }
    }
    double lo_f = best_bulk_f - 0.025 > 0.005 ? best_bulk_f - 0.025 : 0.005;
    double hi_f = best_bulk_f + 0.025 < 0.995 ? best_bulk_f + 0.025 : 0.995;
    for (int32_t it = 0; it < 16; ++it) {
        double m1 = lo_f + 0.381966 * (hi_f - lo_f);
        double m2 = hi_f - 0.381966 * (hi_f - lo_f);
        for (int32_t i = 0; i < n; ++i) { n_mix[i] = m1*n_a[i]+(1.0-m1)*n_b[i]; k_mix[i] = m1*k_a[i]+(1.0-m1)*k_b[i]; }
        double r2g1 = 0.0, r2d1 = 0.0;
        double e1 = eval_2layer_joint_mse(wn, obs_ge, obs_di, n, n_mix, k_mix, n_mix, k_mix, 0.0, n_ge, n_di, sin_t, cos_t, pred_ge, pred_di, &r2g1, &r2d1);
        for (int32_t i = 0; i < n; ++i) { n_mix[i] = m2*n_a[i]+(1.0-m2)*n_b[i]; k_mix[i] = m2*k_a[i]+(1.0-m2)*k_b[i]; }
        double r2g2 = 0.0, r2d2 = 0.0;
        double e2 = eval_2layer_joint_mse(wn, obs_ge, obs_di, n, n_mix, k_mix, n_mix, k_mix, 0.0, n_ge, n_di, sin_t, cos_t, pred_ge, pred_di, &r2g2, &r2d2);
        if (e1 < e2) { hi_f = m2; if (e1 < best_bulk_mse) { best_bulk_mse = e1; best_bulk_f = m1; bulk_r2_ge = r2g1; bulk_r2_di = r2d1; } }
        else         { lo_f = m1; if (e2 < best_bulk_mse) { best_bulk_mse = e2; best_bulk_f = m2; bulk_r2_ge = r2g2; bulk_r2_di = r2d2; } }
    }

    double best_ov_mse = 1e9, best_ov_d = 0.25, ov_r2_ge = 0.0, ov_r2_di = 0.0;
    for (int32_t step = 0; step <= 60; ++step) {
        double d = 0.015 * SA_EXP((double)step / 60.0 * SA_LOG(4.0 / 0.015));
        double r2g = 0.0, r2d = 0.0;
        double mse = eval_2layer_joint_mse(wn, obs_ge, obs_di, n, n_a, k_a, n_b, k_b, d, n_ge, n_di, sin_t, cos_t, pred_ge, pred_di, &r2g, &r2d);
        if (mse < best_ov_mse) { best_ov_mse = mse; best_ov_d = d; ov_r2_ge = r2g; ov_r2_di = r2d; }
    }
    double lo_d = best_ov_d * 0.72, hi_d = best_ov_d * 1.38;
    if (lo_d < 0.005) lo_d = 0.005;
    for (int32_t it = 0; it < 20; ++it) {
        double m1 = lo_d + 0.381966 * (hi_d - lo_d);
        double m2 = hi_d - 0.381966 * (hi_d - lo_d);
        double r2g1 = 0.0, r2d1 = 0.0, r2g2 = 0.0, r2d2 = 0.0;
        double e1 = eval_2layer_joint_mse(wn, obs_ge, obs_di, n, n_a, k_a, n_b, k_b, m1, n_ge, n_di, sin_t, cos_t, pred_ge, pred_di, &r2g1, &r2d1);
        double e2 = eval_2layer_joint_mse(wn, obs_ge, obs_di, n, n_a, k_a, n_b, k_b, m2, n_ge, n_di, sin_t, cos_t, pred_ge, pred_di, &r2g2, &r2d2);
        if (e1 < e2) { hi_d = m2; if (e1 < best_ov_mse) { best_ov_mse = e1; best_ov_d = m1; ov_r2_ge = r2g1; ov_r2_di = r2d1; } }
        else         { lo_d = m1; if (e2 < best_ov_mse) { best_ov_mse = e2; best_ov_d = m2; ov_r2_ge = r2g2; ov_r2_di = r2d2; } }
    }

    double best_bur_mse = 1e9, best_bur_d = 0.25, bur_r2_ge = 0.0, bur_r2_di = 0.0;
    for (int32_t step = 0; step <= 60; ++step) {
        double d = 0.015 * SA_EXP((double)step / 60.0 * SA_LOG(4.0 / 0.015));
        double r2g = 0.0, r2d = 0.0;
        double mse = eval_2layer_joint_mse(wn, obs_ge, obs_di, n, n_b, k_b, n_a, k_a, d, n_ge, n_di, sin_t, cos_t, pred_ge, pred_di, &r2g, &r2d);
        if (mse < best_bur_mse) { best_bur_mse = mse; best_bur_d = d; bur_r2_ge = r2g; bur_r2_di = r2d; }
    }
    lo_d = best_bur_d * 0.72; hi_d = best_bur_d * 1.38;
    if (lo_d < 0.005) lo_d = 0.005;
    for (int32_t it = 0; it < 20; ++it) {
        double m1 = lo_d + 0.381966 * (hi_d - lo_d);
        double m2 = hi_d - 0.381966 * (hi_d - lo_d);
        double r2g1 = 0.0, r2d1 = 0.0, r2g2 = 0.0, r2d2 = 0.0;
        double e1 = eval_2layer_joint_mse(wn, obs_ge, obs_di, n, n_b, k_b, n_a, k_a, m1, n_ge, n_di, sin_t, cos_t, pred_ge, pred_di, &r2g1, &r2d1);
        double e2 = eval_2layer_joint_mse(wn, obs_ge, obs_di, n, n_b, k_b, n_a, k_a, m2, n_ge, n_di, sin_t, cos_t, pred_ge, pred_di, &r2g2, &r2d2);
        if (e1 < e2) { hi_d = m2; if (e1 < best_bur_mse) { best_bur_mse = e1; best_bur_d = m1; bur_r2_ge = r2g1; bur_r2_di = r2d1; } }
        else         { lo_d = m1; if (e2 < best_bur_mse) { best_bur_mse = e2; best_bur_d = m2; bur_r2_ge = r2g2; bur_r2_di = r2d2; } }
    }

    int32_t best_cls = 0;
    double best_d = 0.0, best_r2_ge = bulk_r2_ge, best_r2_di = bulk_r2_di;
    if (best_ov_mse < best_bulk_mse * 0.90 && best_ov_mse <= best_bur_mse) {
        best_cls = 1; best_d = best_ov_d; best_r2_ge = ov_r2_ge; best_r2_di = ov_r2_di;
    } else if (best_bur_mse < best_bulk_mse * 0.90 && best_bur_mse < best_ov_mse) {
        best_cls = 2; best_d = best_bur_d; best_r2_ge = bur_r2_ge; best_r2_di = bur_r2_di;
    }

    if (z_grid_um && out_c_profile && n_depth > 0) {
        double edge_w = best_d * 0.08 > 0.03 ? best_d * 0.08 : 0.03;
        for (int32_t j = 0; j < n_depth; ++j) {
            double z = z_grid_um[j];
            if (best_cls == 0) {
                out_c_profile[j] = best_bulk_f;
            } else if (best_cls == 1) {
                double x = (z - best_d) / edge_w;
                if (x > 25.0) out_c_profile[j] = 0.0;
                else if (x < -25.0) out_c_profile[j] = 1.0;
                else out_c_profile[j] = 1.0 / (1.0 + SA_EXP(x));
            } else {
                double x = (best_d - z) / edge_w;
                if (x > 25.0) out_c_profile[j] = 0.0;
                else if (x < -25.0) out_c_profile[j] = 1.0;
                else out_c_profile[j] = 1.0 / (1.0 + SA_EXP(x));
            }
        }
    }

    if (out_summary) {
        out_summary[0] = (double)best_cls;
        out_summary[1] = best_d;
        out_summary[2] = best_bulk_f;
        out_summary[3] = best_r2_ge;
        out_summary[4] = best_r2_di;
        out_summary[5] = best_ov_mse;
        out_summary[6] = best_bulk_mse;
        out_summary[7] = best_bur_mse;
    }
    return best_cls;
}

/* ============================================================================
 * 4. DAMPED LEVENBERG-MARQUARDT MULTI-OSCILLATOR PSEUDO-VOIGT DECONVOLUTION
 * ============================================================================ */
static void eval_voigt_model(
    const double *wn, int32_t n, const double *p, int32_t n_peaks, double *out_y
) {
    for (int32_t i = 0; i < n; ++i) out_y[i] = 0.0;
    for (int32_t k = 0; k < n_peaks; ++k) {
        double c   = p[4 * k + 0];
        double w   = p[4 * k + 1];
        double a   = p[4 * k + 2];
        double eta = p[4 * k + 3];
        if (w < 4.0) w = 4.0;
        double hw = 0.5 * w;
        double inv_hw2 = 1.0 / (hw * hw);
        for (int32_t i = 0; i < n; ++i) {
            double d = wn[i] - c;
            double u2 = d * d * inv_hw2;
            double lor = 1.0 / (1.0 + u2);
            double gau = u2 < 45.0 ? SA_EXP(-SA_LN2 * u2) : 0.0;
            out_y[i] += a * (eta * lor + (1.0 - eta) * gau);
        }
    }
}

static int32_t solve_linear_sym(double *A, double *b, double *x, int32_t m) {
    for (int32_t i = 0; i < m; ++i) {
        int32_t piv = i;
        double maxv = SA_FABS(A[i * m + i]);
        for (int32_t r = i + 1; r < m; ++r) {
            double v = SA_FABS(A[r * m + i]);
            if (v > maxv) { maxv = v; piv = r; }
        }
        if (maxv < 1e-18) return -1;
        if (piv != i) {
            for (int32_t c = i; c < m; ++c) {
                double t = A[i * m + c]; A[i * m + c] = A[piv * m + c]; A[piv * m + c] = t;
            }
            double tb = b[i]; b[i] = b[piv]; b[piv] = tb;
        }
        double diag = A[i * m + i];
        for (int32_t r = i + 1; r < m; ++r) {
            double f = A[r * m + i] / diag;
            for (int32_t c = i; c < m; ++c) A[r * m + c] -= f * A[i * m + c];
            b[r] -= f * b[i];
        }
    }
    for (int32_t i = m - 1; i >= 0; --i) {
        double s = b[i];
        for (int32_t c = i + 1; c < m; ++c) s -= A[i * m + c] * x[c];
        x[i] = s / A[i * m + i];
    }
    return 0;
}

SA_EXPORT int32_t sa_lorentz_voigt_fit(
    const double *wn, const double *y, int32_t n,
    double *params_io, int32_t n_peaks, int32_t max_iter,
    double *out_fit, double *out_metrics,
    double *work_buf
) {
    if (!wn || !y || !params_io || !work_buf || n < 8 || n > SA_MAX_POINTS || n_peaks < 1 || n_peaks > 16) return -1;
    if (max_iter < 1) max_iter = 40;
    int32_t m = 4 * n_peaks;

    double wn_min = wn[0] < wn[n - 1] ? wn[0] : wn[n - 1];
    double wn_max = wn[0] > wn[n - 1] ? wn[0] : wn[n - 1];

    double *J      = work_buf;
    double *f_cur  = J + n * m;
    double *f_try  = f_cur + n;
    double *JTJ    = f_try + n;
    double *JTr    = JTJ + m * m;
    double *delta  = JTr + m;
    double *p_try  = delta + m;
    double *p_init = p_try + m;

    for (int32_t k = 0; k < m; ++k) p_init[k] = params_io[k];

    eval_voigt_model(wn, n, params_io, n_peaks, f_cur);
    double cost = 0.0;
    for (int32_t i = 0; i < n; ++i) { double r = y[i] - f_cur[i]; cost += r * r; }

    double lambda = 1e-2;
    for (int32_t it = 0; it < max_iter; ++it) {
        for (int32_t k = 0; k < n_peaks; ++k) {
            double c   = params_io[4 * k + 0];
            double w   = params_io[4 * k + 1];
            double a   = params_io[4 * k + 2];
            double eta = params_io[4 * k + 3];
            if (w < 4.0) w = 4.0;
            double hw = 0.5 * w;
            double inv_hw = 1.0 / hw;
            for (int32_t i = 0; i < n; ++i) {
                double d = wn[i] - c;
                double u = d * inv_hw;
                double u2 = u * u;
                double lor = 1.0 / (1.0 + u2);
                double gau = u2 < 45.0 ? SA_EXP(-SA_LN2 * u2) : 0.0;
                double v = eta * lor + (1.0 - eta) * gau;
                double dlor_du = -2.0 * u * lor * lor;
                double dgau_du = -2.0 * SA_LN2 * u * gau;
                double dv_du = eta * dlor_du + (1.0 - eta) * dgau_du;
                J[i * m + 4 * k + 0] = -a * dv_du * inv_hw;
                J[i * m + 4 * k + 1] = -a * dv_du * u / w;
                J[i * m + 4 * k + 2] = v;
                J[i * m + 4 * k + 3] = a * (lor - gau);
            }
        }

        for (int32_t r = 0; r < m; ++r) {
            double g = 0.0;
            for (int32_t i = 0; i < n; ++i) g += J[i * m + r] * (y[i] - f_cur[i]);
            JTr[r] = g;
            for (int32_t c = r; c < m; ++c) {
                double s = 0.0;
                for (int32_t i = 0; i < n; ++i) s += J[i * m + r] * J[i * m + c];
                JTJ[r * m + c] = s;
                JTJ[c * m + r] = s;
            }
        }
        for (int32_t r = 0; r < m; ++r) {
            double d = JTJ[r * m + r];
            JTJ[r * m + r] += lambda * (d > 1e-6 ? d : 1e-6);
        }

        if (solve_linear_sym(JTJ, JTr, delta, m) != 0) {
            lambda *= 10.0;
            continue;
        }

        for (int32_t k = 0; k < n_peaks; ++k) {
            double c_new = params_io[4 * k + 0] + delta[4 * k + 0];
            double c0 = p_init[4 * k + 0];
            if (c_new < c0 - 28.0) c_new = c0 - 28.0;
            if (c_new > c0 + 28.0) c_new = c0 + 28.0;
            if (c_new < wn_min) c_new = wn_min;
            if (c_new > wn_max) c_new = wn_max;
            double w_new = params_io[4 * k + 1] + delta[4 * k + 1];
            if (w_new < 5.0) w_new = 5.0;
            if (w_new > 380.0) w_new = 380.0;
            double a_new = params_io[4 * k + 2] + delta[4 * k + 2];
            if (a_new < 0.0) a_new = 0.0;
            double e_new = params_io[4 * k + 3] + delta[4 * k + 3];
            if (e_new < 0.0) e_new = 0.0;
            if (e_new > 1.0) e_new = 1.0;
            p_try[4 * k + 0] = c_new;
            p_try[4 * k + 1] = w_new;
            p_try[4 * k + 2] = a_new;
            p_try[4 * k + 3] = e_new;
        }

        eval_voigt_model(wn, n, p_try, n_peaks, f_try);
        double new_cost = 0.0;
        for (int32_t i = 0; i < n; ++i) { double r = y[i] - f_try[i]; new_cost += r * r; }

        if (new_cost < cost) {
            double rel_imp = (cost - new_cost) / (cost > 1e-15 ? cost : 1.0);
            cost = new_cost;
            for (int32_t k = 0; k < m; ++k) params_io[k] = p_try[k];
            for (int32_t i = 0; i < n; ++i) f_cur[i] = f_try[i];
            lambda *= 0.35;
            if (lambda < 1e-7) lambda = 1e-7;
            if (rel_imp < 1e-6) break;
        } else {
            lambda *= 4.0;
            if (lambda > 1e7) break;
        }
    }

    if (out_fit) {
        for (int32_t i = 0; i < n; ++i) out_fit[i] = f_cur[i];
    }
    if (out_metrics) {
        out_metrics[0] = compute_r2(y, f_cur, n);
        out_metrics[1] = SA_SQRT(cost / (double)n);
    }
    return 0;
}

/* ============================================================================
 * 5. FAST NATIVE KRAMERS-KRONIG REFLECTION PHASE RECOVERY SCAN
 * ============================================================================ */
SA_EXPORT int32_t sa_kk_phase_scan(
    const double *y, int32_t n,
    double *out_recovered, double *out_metrics,
    double *work_buf
) {
    if (!y || !out_recovered || !work_buf || n < 16 || n > SA_MAX_POINTS) return -1;
    int32_t n_pow2 = next_pow2(2 * n);
    if (n_pow2 <= 0) return -1;
    double *w_re = work_buf;
    double *w_im = work_buf + n_pow2;
    double *hy   = work_buf + 2 * n_pow2;

    if (sa_hilbert_transform(y, n, hy, w_re, w_im, n_pow2) != 0) return -2;

    double orig_neg = 0.0, orig_pos = 0.0;
    for (int32_t i = 0; i < n; ++i) {
        if (y[i] < 0.0) orig_neg += y[i] * y[i];
        else orig_pos += y[i] * y[i];
    }

    double best_phi = 0.0, best_score = 1e30, best_neg = orig_neg;
    for (int32_t step = -130; step <= 130; ++step) {
        double phi_deg = (double)step * 0.5;
        double rad = phi_deg * (SA_PI / 180.0);
        double cp = SA_COS(rad), sp = SA_SIN(rad);
        double neg_e = 0.0, pos_e = 0.0;
        for (int32_t i = 0; i < n; ++i) {
            double v = y[i] * cp + hy[i] * sp;
            if (v < 0.0) neg_e += v * v;
            else pos_e += v * v;
        }
        double ratio = neg_e / (pos_e + 1e-12);
        if (ratio < best_score) {
            best_score = ratio; best_phi = phi_deg; best_neg = neg_e;
        }
    }

    double rad = best_phi * (SA_PI / 180.0);
    double cp = SA_COS(rad), sp = SA_SIN(rad);
    for (int32_t i = 0; i < n; ++i) {
        double v = y[i] * cp + hy[i] * sp;
        out_recovered[i] = v > 0.0 ? v : 0.0;
    }
    double neg_red = orig_neg > 1e-12 ? (1.0 - best_neg / orig_neg) * 100.0 : 0.0;
    if (neg_red < 0.0) neg_red = 0.0;
    if (out_metrics) {
        out_metrics[0] = best_phi;
        out_metrics[1] = neg_red;
        out_metrics[2] = orig_neg / (orig_pos + 1e-12);
    }
    return 0;
}

/* ============================================================================
 * 6. FAST NATIVE CONDITIONING (SAVITZKY-GOLAY + ROLLING MINIMUM BASELINE)
 * ============================================================================ */
SA_EXPORT int32_t sa_condition_fast(
    const double *y_in, int32_t n, int32_t do_smooth,
    double *y_out, double *work_buf
) {
    if (!y_in || !y_out || !work_buf || n < 9 || n > SA_MAX_POINTS) return -1;
    double *sm = work_buf;
    double *bl = work_buf + n;

    if (do_smooth) {
        for (int32_t i = 0; i < n; ++i) {
            if (i < 3 || i >= n - 3) sm[i] = y_in[i];
            else sm[i] = (-2.0*y_in[i-3] + 3.0*y_in[i-2] + 6.0*y_in[i-1] + 7.0*y_in[i]
                          + 6.0*y_in[i+1] + 3.0*y_in[i+2] - 2.0*y_in[i+3]) / 21.0;
        }
    } else {
        for (int32_t i = 0; i < n; ++i) sm[i] = y_in[i];
    }

    int32_t win = n / 16;
    if (win < 15) win = 15;
    if (win > 120) win = 120;
    for (int32_t i = 0; i < n; ++i) {
        int32_t lo = i - win < 0 ? 0 : i - win;
        int32_t hi = i + win >= n ? n - 1 : i + win;
        double mn = sm[lo];
        for (int32_t j = lo + 1; j <= hi; ++j) if (sm[j] < mn) mn = sm[j];
        bl[i] = mn;
    }
    int32_t sw = win / 2;
    for (int32_t i = 0; i < n; ++i) {
        int32_t lo = i - sw < 0 ? 0 : i - sw;
        int32_t hi = i + sw >= n ? n - 1 : i + sw;
        double s = 0.0;
        for (int32_t j = lo; j <= hi; ++j) s += bl[j];
        double v = sm[i] - s / (double)(hi - lo + 1);
        y_out[i] = v > 0.0 ? v : 0.0;
    }
    return 0;
}

/* ============================================================================
 * 7. OPENMP-PARALLEL HYPERSPECTRAL FPA CHEMICAL IMAGING KERNEL
 * ============================================================================ */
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
) {
    if (!cube_flat || !wn || !basis_flat || !out_dom_id || !out_dom_frac || !out_r2 || !out_anomaly || !out_depth_grad || n_pixels <= 0 || n_pixels > SA_MAX_PIXELS || n_wn < 8 || n_wn > SA_MAX_POINTS || n_basis <= 0 || n_basis > 32) return -1;

    float G[32 * 32];
    for (int32_t a = 0; a < n_basis; ++a) {
        const float *ba = basis_flat + (size_t)a * (size_t)n_wn;
        for (int32_t b = a; b < n_basis; ++b) {
            const float *bb = basis_flat + (size_t)b * (size_t)n_wn;
            float s = 0.0f;
            for (int32_t k = 0; k < n_wn; ++k) s += ba[k] * bb[k];
            G[a * n_basis + b] = s;
            G[b * n_basis + a] = s;
        }
    }

    int32_t hi_cnt = 0, lo_cnt = 0;
    for (int32_t k = 0; k < n_wn; ++k) {
        if (wn[k] >= 2400.0 && wn[k] <= 3750.0) ++hi_cnt;
        if (wn[k] >= 650.0  && wn[k] <= 1300.0) ++lo_cnt;
    }

    int32_t p;
    #ifdef _OPENMP
    #pragma omp parallel for schedule(static)
    #endif
    for (p = 0; p < n_pixels; ++p) {
        const float *y = cube_flat + (size_t)p * (size_t)n_wn;
        float bty[32];
        float w[32];
        float y_max = 0.0f, y_sum = 0.0f, y_sq = 0.0f;
        float hi_e = 0.0f, lo_e = 0.0f;

        for (int32_t k = 0; k < n_wn; ++k) {
            float v = y[k];
            if (v > y_max) y_max = v;
            y_sum += v;
            y_sq  += v * v;
            if (wn[k] >= 2400.0 && wn[k] <= 3750.0) hi_e += v;
            else if (wn[k] >= 650.0 && wn[k] <= 1300.0) lo_e += v;
        }

        if (y_max < 1e-4f || y_sq < 1e-7f) {
            out_dom_id[p] = -1;
            out_dom_frac[p] = 0.0f;
            out_r2[p] = 0.0f;
            out_anomaly[p] = 1.0f;
            out_depth_grad[p] = 0.0f;
            if (out_weights) {
                for (int32_t b = 0; b < n_basis; ++b) out_weights[(size_t)p * (size_t)n_basis + b] = 0.0f;
            }
            continue;
        }

        for (int32_t b = 0; b < n_basis; ++b) {
            const float *bb = basis_flat + (size_t)b * (size_t)n_wn;
            float s = 0.0f;
            for (int32_t k = 0; k < n_wn; ++k) s += bb[k] * y[k];
            bty[b] = s;
            w[b] = 0.0f;
        }

        for (int32_t it = 0; it < 28; ++it) {
            for (int32_t b = 0; b < n_basis; ++b) {
                float diag = G[b * n_basis + b];
                if (diag < 1e-9f) continue;
                float dot = 0.0f;
                for (int32_t j = 0; j < n_basis; ++j) if (j != b) dot += G[b * n_basis + j] * w[j];
                float nw = (bty[b] - dot) / diag;
                w[b] = nw > 0.0f ? nw : 0.0f;
            }
        }

        float y_mean = y_sum / (float)n_wn;
        float ss_tot = 0.0f, ss_res = 0.0f, max_pos_res = 0.0f;
        for (int32_t k = 0; k < n_wn; ++k) {
            float pred = 0.0f;
            for (int32_t b = 0; b < n_basis; ++b) {
                if (w[b] > 0.0f) pred += w[b] * basis_flat[(size_t)b * (size_t)n_wn + k];
            }
            float res = y[k] - pred;
            if (res > max_pos_res) max_pos_res = res;
            float dt = y[k] - y_mean;
            ss_tot += dt * dt;
            ss_res += res * res;
        }
        float r2 = ss_tot > 1e-12f ? (1.0f - ss_res / ss_tot) : 0.0f;
        float anom = max_pos_res / (y_max + 1e-9f);

        float w_sum = 0.0f, best_w = -1.0f;
        int32_t best_id = -1;
        for (int32_t b = 0; b < n_basis; ++b) {
            w_sum += w[b];
            if (w[b] > best_w) { best_w = w[b]; best_id = b; }
        }
        float dom_frac = w_sum > 1e-9f ? (best_w / w_sum) : 0.0f;
        if (r2 < 0.72f || anom > 0.35f) best_id = -1;

        float hi_avg = hi_cnt > 0 ? hi_e / (float)hi_cnt : 0.0f;
        float lo_avg = lo_cnt > 0 ? lo_e / (float)lo_cnt : 0.0f;
        float dgrad = (hi_avg + lo_avg) > 1e-6f ? (hi_avg - lo_avg) / (hi_avg + lo_avg) : 0.0f;

        out_dom_id[p] = best_id;
        out_dom_frac[p] = dom_frac;
        out_r2[p] = r2;
        out_anomaly[p] = anom;
        out_depth_grad[p] = dgrad;
        if (out_weights) {
            for (int32_t b = 0; b < n_basis; ++b) {
                out_weights[(size_t)p * (size_t)n_basis + b] = w_sum > 1e-9f ? (w[b] / w_sum) : 0.0f;
            }
        }
    }
    return 0;
}

/* ============================================================================
 * 8. NORTH STAR II (v1.2.0) — FIELD-READY OPTICAL PHYSICS KERNELS (-nostdlib)
 * ============================================================================ */

static double sa_median_positive_approx(const double *vals, int32_t n) {
    /* Fast O(n) trimmed mean / robust scale estimator without qsort or malloc */
    if (n <= 0) return 0.0;
    double mean = 0.0;
    for (int32_t i = 0; i < n; ++i) mean += vals[i];
    mean /= (double)n;
    /* Two rounds of Winsorized trimming around mean -> close to median for skewed spectra */
    double cut = mean * 2.5;
    for (int it = 0; it < 3; ++it) {
        double s = 0.0;
        int32_t c = 0;
        for (int32_t i = 0; i < n; ++i) {
            if (vals[i] <= cut) { s += vals[i]; ++c; }
        }
        if (c > 0) mean = s / (double)c;
        cut = mean * 2.0;
    }
    return mean;
}

/* Helper: fit 6-param asymmetric-Huber IRLS fringe + linear baseline on [start, end)
 * basis = [1, u, cos(phi), sin(phi), cos(2*phi), sin(2*phi)] */
static void sa_fit_fringe_irls(
    const double *wn, const double *y, int32_t start, int32_t end,
    double opd_cm, int32_t use_h2, double wn_mid, double wn_half,
    double *beta_out, double *w_buf
) {
    int32_t m = use_h2 ? 6 : 4;
    int32_t len = end - start;
    for (int32_t i = 0; i < len; ++i) w_buf[i] = 1.0;
    for (int32_t k = 0; k < 6; ++k) beta_out[k] = 0.0;

    double A[36], rhs[6], sol[6];
    double two_pi_opd = 2.0 * SA_PI * opd_cm;

    for (int iter = 0; iter < 6; ++iter) {
        for (int32_t r = 0; r < m * m; ++r) A[r] = 0.0;
        for (int32_t r = 0; r < m; ++r) rhs[r] = 0.0;
        for (int32_t i = 0; i < len; ++i) {
            double wi = w_buf[i];
            double x = wn[start + i];
            double yi = y[start + i];
            double phi = two_pi_opd * x;
            double b[6];
            b[0] = 1.0;
            b[1] = (x - wn_mid) / wn_half;
            b[2] = SA_COS(phi);
            b[3] = SA_SIN(phi);
            if (use_h2) {
                b[4] = SA_COS(2.0 * phi);
                b[5] = SA_SIN(2.0 * phi);
            }
            for (int32_t r = 0; r < m; ++r) {
                double wb = wi * b[r];
                rhs[r] += wb * yi;
                for (int32_t c = r; c < m; ++c) {
                    A[r * m + c] += wb * b[c];
                }
            }
        }
        for (int32_t r = 0; r < m; ++r) {
            A[r * m + r] += 1e-9;
            for (int32_t c = 0; c < r; ++c) A[r * m + c] = A[c * m + r];
        }
        if (solve_linear_sym(A, rhs, sol, m) != 0) break;
        for (int32_t r = 0; r < m; ++r) beta_out[r] = sol[r];

        /* Asymmetric Huber weighting: aggressively downweight positive molecular absorption peaks */
        double abs_sum = 0.0;
        for (int32_t i = 0; i < len; ++i) {
            double x = wn[start + i];
            double phi = two_pi_opd * x;
            double pred = beta_out[0] + beta_out[1] * ((x - wn_mid) / wn_half)
                        + beta_out[2] * SA_COS(phi) + beta_out[3] * SA_SIN(phi);
            if (use_h2) pred += beta_out[4] * SA_COS(2.0 * phi) + beta_out[5] * SA_SIN(2.0 * phi);
            double res = y[start + i] - pred;
            abs_sum += SA_FABS(res);
        }
        double scale = (abs_sum / (double)(len > 0 ? len : 1)) * 1.2533;
        if (scale < 1e-6) scale = 1e-6;
        for (int32_t i = 0; i < len; ++i) {
            double x = wn[start + i];
            double phi = two_pi_opd * x;
            double pred = beta_out[0] + beta_out[1] * ((x - wn_mid) / wn_half)
                        + beta_out[2] * SA_COS(phi) + beta_out[3] * SA_SIN(phi);
            if (use_h2) pred += beta_out[4] * SA_COS(2.0 * phi) + beta_out[5] * SA_SIN(2.0 * phi);
            double res = y[start + i] - pred;
            if (res > 0.75 * scale) {
                /* Absorption peak above fringe envelope -> suppress strongly */
                double r = res / (0.75 * scale);
                w_buf[i] = 1.0 / (r * r * r);
                if (w_buf[i] < 1e-4) w_buf[i] = 1e-4;
            } else if (res < -1.8 * scale) {
                w_buf[i] = (1.8 * scale) / SA_FABS(res);
            } else {
                w_buf[i] = 1.0;
            }
        }
    }
}

SA_EXPORT int32_t sa_fabry_perot_defringe(
    const double *wn, const double *y, int32_t n,
    double n_film, double theta_deg, int32_t force_apply,
    double *out_y, double *out_metrics,
    double *work_buf
) {
    if (!wn || !y || !out_y || !work_buf || n < 32 || n > SA_MAX_POINTS) return -1;
    if (n_film <= 1.0) n_film = 1.50;
    if (theta_deg < 0.0 || theta_deg >= 89.0) theta_deg = 0.0;

    int32_t n_pow2 = next_pow2(2 * n);
    if (n_pow2 <= 0) return -1;

    double *fft_re = work_buf;
    double *fft_im = fft_re + n_pow2;
    double *pow_sp = fft_im + n_pow2;
    double *detr   = pow_sp + n_pow2;
    double *w_irls = detr + n;

    double wn_min = wn[0] < wn[n - 1] ? wn[0] : wn[n - 1];
    double wn_max = wn[0] > wn[n - 1] ? wn[0] : wn[n - 1];
    double wn_span = wn_max - wn_min;
    if (wn_span < 100.0) {
        for (int32_t i = 0; i < n; ++i) out_y[i] = y[i];
        if (out_metrics) { for (int i = 0; i < 6; ++i) out_metrics[i] = 0.0; }
        return 0;
    }
    double wn_mid = 0.5 * (wn_min + wn_max);
    double wn_half = 0.5 * wn_span;
    double dwn = wn_span / (double)(n - 1);

    /* Snell's law cosine inside film */
    double sin_t0 = SA_SIN(theta_deg * (SA_PI / 180.0));
    double sin_tf = sin_t0 / n_film;
    double cos_tf = SA_SQRT(1.0 - sin_tf * sin_tf > 1e-6 ? 1.0 - sin_tf * sin_tf : 1e-6);

    /* 1. Quadratic baseline detrend + asymmetric peak clipping for clean cepstrum */
    double y_min = y[0], y_max = y[0];
    double A3[9] = {0}, b3[3] = {0}, c3[3] = {0};
    for (int32_t i = 0; i < n; ++i) {
        if (y[i] < y_min) y_min = y[i];
        if (y[i] > y_max) y_max = y[i];
        double u = (wn[i] - wn_mid) / wn_half;
        double u2 = u * u;
        A3[0] += 1.0; A3[1] += u;  A3[2] += u2;
        A3[4] += u2;  A3[5] += u2 * u; A3[8] += u2 * u2;
        b3[0] += y[i]; b3[1] += u * y[i]; b3[2] += u2 * y[i];
    }
    A3[3] = A3[1]; A3[6] = A3[2]; A3[7] = A3[5];
    A3[0] += 1e-9; A3[4] += 1e-9; A3[8] += 1e-9;
    solve_linear_sym(A3, b3, c3, 3);

    double y_span = y_max - y_min;
    if (y_span < 1e-6) y_span = 1e-6;

    double abs_d_sum = 0.0;
    for (int32_t i = 0; i < n; ++i) {
        double u = (wn[i] - wn_mid) / wn_half;
        detr[i] = y[i] - (c3[0] + c3[1] * u + c3[2] * u * u);
        abs_d_sum += SA_FABS(detr[i]);
    }
    double rob_sig = (abs_d_sum / (double)n) * 1.2533;
    if (rob_sig < 1e-6) rob_sig = 1e-6;

    /* Asymmetric clip: keep oscillatory baseline, cap sharp absorption bands */
    for (int32_t i = 0; i < n_pow2; ++i) { fft_re[i] = 0.0; fft_im[i] = 0.0; }
    for (int32_t i = 0; i < n; ++i) {
        double v = detr[i];
        if (v > 1.8 * rob_sig) v = 1.8 * rob_sig;
        if (v < -2.5 * rob_sig) v = -2.5 * rob_sig;
        double hann = 0.5 * (1.0 - SA_COS(2.0 * SA_PI * (double)i / (double)(n - 1)));
        fft_re[i] = v * hann;
    }
    if (sa_fft_radix2(fft_re, fft_im, n_pow2, 0) != 0) return -2;

    /* 2. Search physically valid OPD window: thickness d_um in [1.8, 150.0] um */
    double opd_min = 2.0 * n_film * cos_tf * (1.8 * 1e-4);
    double opd_max = 2.0 * n_film * cos_tf * (150.0 * 1e-4);
    int32_t k_lo = (int32_t)(opd_min * (double)n_pow2 * dwn);
    int32_t k_hi = (int32_t)(opd_max * (double)n_pow2 * dwn) + 1;
    if (k_lo < 4) k_lo = 4;
    if (k_hi > n_pow2 / 2 - 4) k_hi = n_pow2 / 2 - 4;
    if (k_hi <= k_lo + 4) {
        for (int32_t i = 0; i < n; ++i) out_y[i] = y[i];
        if (out_metrics) { for (int i = 0; i < 6; ++i) out_metrics[i] = 0.0; }
        return 0;
    }

    int32_t best_k = k_lo;
    double best_pow = -1.0;
    int32_t n_band = k_hi - k_lo + 1;
    for (int32_t k = k_lo; k <= k_hi; ++k) {
        double p = fft_re[k] * fft_re[k] + fft_im[k] * fft_im[k];
        pow_sp[k - k_lo] = p;
        if (p > best_pow) { best_pow = p; best_k = k; }
    }

    /* Check if best_k is actually the 2nd harmonic of a stronger/comparable fundamental at best_k/2 */
    int32_t half_k = best_k / 2;
    if (half_k >= k_lo && half_k <= k_hi) {
        double p_half = 0.0;
        int32_t best_hk = half_k;
        for (int32_t dk = -1; dk <= 1; ++dk) {
            int32_t kk = half_k + dk;
            if (kk >= k_lo && kk <= k_hi) {
                double pk = pow_sp[kk - k_lo];
                if (pk > p_half) { p_half = pk; best_hk = kk; }
            }
        }
        if (p_half > 0.35 * best_pow) {
            best_k = best_hk;
            best_pow = p_half;
        }
    }

    double bg_pow = sa_median_positive_approx(pow_sp, n_band);
    if (bg_pow < 1e-18) bg_pow = 1e-18;
    double fringe_snr = SA_SQRT(best_pow / bg_pow);

    /* 3. Fine frequency refinement around best_k (+/- 1.0 FFT bin, 25 points) */
    double opd_step = 1.0 / ((double)n_pow2 * dwn);
    double opd_best = (double)best_k * opd_step;
    double best_score = -1.0;
    for (int32_t s = -12; s <= 12; ++s) {
        double opd_try = ((double)best_k + (double)s / 12.0) * opd_step;
        if (opd_try <= 0.0) continue;
        double beta_t[6];
        sa_fit_fringe_irls(wn, y, 0, n, opd_try, 0, wn_mid, wn_half, beta_t, w_irls);
        double amp2 = beta_t[2] * beta_t[2] + beta_t[3] * beta_t[3];
        if (amp2 > best_score) {
            best_score = amp2;
            opd_best = opd_try;
        }
    }

    /* 4. Cross-band phase & amplitude coherence check (Optical Cleanliness Self-Lock Gate) */
    int32_t mid_idx = n / 2;
    double b_h1[6], b_h2[6];
    sa_fit_fringe_irls(wn, y, 0, mid_idx, opd_best, 0, wn_mid, wn_half, b_h1, w_irls);
    sa_fit_fringe_irls(wn, y, mid_idx, n, opd_best, 0, wn_mid, wn_half, b_h2, w_irls);
    double a1 = SA_SQRT(b_h1[2] * b_h1[2] + b_h1[3] * b_h1[3]);
    double a2 = SA_SQRT(b_h2[2] * b_h2[2] + b_h2[3] * b_h2[3]);
    double phase_coh = (b_h1[2] * b_h2[2] + b_h1[3] * b_h2[3]) / (a1 * a2 + 1e-12);
    double amp_min = a1 < a2 ? a1 : a2;
    double amp_max = a1 > a2 ? a1 : a2;
    double amp_ratio = amp_min / (amp_max + 1e-12);

    /* Full fit with 1st + 2nd harmonics */
    double b_full[6];
    sa_fit_fringe_irls(wn, y, 0, n, opd_best, 1, wn_mid, wn_half, b_full, w_irls);
    double fringe_amp = SA_SQRT(b_full[2] * b_full[2] + b_full[3] * b_full[3]);
    double delta_wn = 1.0 / (opd_best > 1e-12 ? opd_best : 1e-12);
    double thickness_um = (opd_best * 1e4) / (2.0 * n_film * cos_tf);

    int32_t pass_gate = 0;
    if (force_apply) {
        pass_gate = 1;
    } else if (
        fringe_snr >= 4.2 &&
        phase_coh >= 0.55 &&
        amp_ratio >= 0.25 &&
        fringe_amp >= 0.004 * y_span &&
        fringe_amp >= 0.0025
    ) {
        pass_gate = 1;
    }

    double reduction_pct = 0.0;
    if (pass_gate) {
        double two_pi_opd = 2.0 * SA_PI * opd_best;
        double var_before = 0.0, var_after = 0.0;
        for (int32_t i = 0; i < n; ++i) {
            double phi = two_pi_opd * wn[i];
            double fr = b_full[2] * SA_COS(phi) + b_full[3] * SA_SIN(phi)
                      + b_full[4] * SA_COS(2.0 * phi) + b_full[5] * SA_SIN(2.0 * phi);
            out_y[i] = y[i] - fr;
            /* Measure fringe energy reduction on baseline-weighted points */
            double wi = w_irls[i];
            double base = b_full[0] + b_full[1] * ((wn[i] - wn_mid) / wn_half);
            double db = y[i] - base;
            double da = out_y[i] - base;
            var_before += wi * db * db;
            var_after  += wi * da * da;
        }
        if (var_before > 1e-12) {
            reduction_pct = (1.0 - var_after / var_before) * 100.0;
            if (reduction_pct < 0.0) reduction_pct = 0.0;
        }
    } else {
        for (int32_t i = 0; i < n; ++i) out_y[i] = y[i];
    }

    if (out_metrics) {
        out_metrics[0] = (double)pass_gate;
        out_metrics[1] = pass_gate ? thickness_um : 0.0;
        out_metrics[2] = pass_gate ? delta_wn : 0.0;
        out_metrics[3] = fringe_snr;
        out_metrics[4] = fringe_amp;
        out_metrics[5] = reduction_pct;
    }
    return 0;
}

SA_EXPORT int32_t sa_rmies_emsc_correct(
    const double *wn, const double *y, int32_t n,
    int32_t max_iter, int32_t force_apply,
    double *out_y, double *out_metrics,
    double *work_buf
) {
    if (!wn || !y || !out_y || !work_buf || n < 32 || n > SA_MAX_POINTS) return -1;
    if (max_iter < 1) max_iter = 5;
    if (max_iter > 12) max_iter = 12;

    int32_t n_pow2 = next_pow2(2 * n);
    if (n_pow2 <= 0) return -1;

    /* Layout work_buf: 3*n_pow2 (Hilbert) + 16*n */
    double *w_re   = work_buf;
    double *w_im   = w_re + n_pow2;
    double *h_ref  = w_im + n_pow2; /* len n_pow2 >= n */
    double *z_ref  = h_ref + n_pow2;
    double *z_cur  = z_ref + n;
    double *bl_tmp = z_cur + n;
    double *Q_mat  = bl_tmp + 2 * n; /* 6 * n */
    double *u_arr  = Q_mat + 6 * n;  /* n */

    double wn_min = wn[0] < wn[n - 1] ? wn[0] : wn[n - 1];
    double wn_max = wn[0] > wn[n - 1] ? wn[0] : wn[n - 1];
    double wn_mid = 0.5 * (wn_min + wn_max);
    double wn_half = 0.5 * (wn_max - wn_min);
    if (wn_half < 10.0) wn_half = 10.0;

    for (int32_t i = 0; i < n; ++i) u_arr[i] = (wn[i] - wn_mid) / wn_half;

    /* Van de Hulst Mie scattering basis spanning d = 5..30 um, n0 = 1.35..1.55 */
    static const double MIE_D[6]  = {6.0, 9.5, 13.5, 18.0, 23.0, 29.0};
    static const double MIE_N0[6] = {1.38, 1.44, 1.48, 1.42, 1.50, 1.46};
    for (int32_t m = 0; m < 6; ++m) {
        double *qm = Q_mat + (size_t)m * (size_t)n;
        double mean = 0.0;
        double coeff = 2.0 * SA_PI * (MIE_D[m] * 1e-4) * (MIE_N0[m] - 1.0);
        for (int32_t i = 0; i < n; ++i) {
            double rho = coeff * wn[i];
            if (rho < 1e-4) rho = 1e-4;
            double qv = 2.0 - (4.0 / rho) * SA_SIN(rho) + (4.0 / (rho * rho)) * (1.0 - SA_COS(rho));
            qm[i] = qv;
            mean += qv;
        }
        mean /= (double)n;
        double nrm = 0.0;
        for (int32_t i = 0; i < n; ++i) { qm[i] -= mean; nrm += qm[i] * qm[i]; }
        nrm = SA_SQRT(nrm / (double)n);
        if (nrm < 1e-9) nrm = 1.0;
        for (int32_t i = 0; i < n; ++i) qm[i] /= nrm;
    }

    /* Measure pre-correction dispersive negative asymmetry relative to quiet floor */
    double quiet_sum = 0.0;
    int32_t quiet_cnt = 0;
    for (int32_t i = 0; i < n; ++i) {
        if ((wn[i] >= 2500.0 && wn[i] <= 2750.0) || (wn[i] >= 3750.0 && wn[i] <= 3950.0)) {
            quiet_sum += y[i];
            ++quiet_cnt;
        }
    }
    double y_floor = quiet_cnt >= 6 ? (quiet_sum / (double)quiet_cnt) : y[0];
    double neg_before = 0.0, pos_before = 0.0;
    for (int32_t i = 0; i < n; ++i) {
        double d = y[i] - y_floor;
        if (d < 0.0) neg_before += d * d;
        else pos_before += d * d;
        z_ref[i] = d > 0.0 ? d : 0.0;
    }
    double disp_asym_before = neg_before / (pos_before + 1e-12);
    (void)bl_tmp;

    /* Iterative RMieS-EMSC (11 parameters: b*z_ref, h*H[z_ref], c0, c1*u, c2*u^2, g0..g5*Q_m) */
    const int32_t M = 11;
    double beta[11] = {0};
    double A[121], rhs[11];
    for (int32_t it = 0; it < max_iter; ++it) {
        if (sa_hilbert_transform(z_ref, n, h_ref, w_re, w_im, n_pow2) != 0) return -2;

        for (int32_t r = 0; r < M * M; ++r) A[r] = 0.0;
        for (int32_t r = 0; r < M; ++r) rhs[r] = 0.0;

        for (int32_t i = 0; i < n; ++i) {
            double row[11];
            double u = u_arr[i];
            row[0] = z_ref[i];
            row[1] = h_ref[i];
            row[2] = 1.0;
            row[3] = u;
            row[4] = u * u;
            for (int32_t m = 0; m < 6; ++m) row[5 + m] = Q_mat[(size_t)m * (size_t)n + i];

            double yi = y[i];
            for (int32_t r = 0; r < M; ++r) {
                rhs[r] += row[r] * yi;
                for (int32_t c = r; c < M; ++c) A[r * M + c] += row[r] * row[c];
            }
        }
        for (int32_t r = 0; r < M; ++r) {
            double reg = (r >= 5) ? 1e-2 : 1e-6;
            A[r * M + r] += reg;
            for (int32_t c = 0; c < r; ++c) A[r * M + c] = A[c * M + r];
        }
        if (solve_linear_sym(A, rhs, beta, M) != 0) break;

        double b_scale = beta[0];
        if (b_scale < 0.25) b_scale = 0.25;
        for (int32_t i = 0; i < n; ++i) {
            double u = u_arr[i];
            double scat = beta[2] + beta[3] * u + beta[4] * u * u + beta[1] * h_ref[i];
            for (int32_t m = 0; m < 6; ++m) scat += beta[5 + m] * Q_mat[(size_t)m * (size_t)n + i];
            double corr = (y[i] - scat) / b_scale;
            z_cur[i] = corr;
            z_ref[i] = corr > 0.0 ? corr : 0.0;
        }
    }

    /* Evaluate post-correction metrics & scatter energy ratio */
    double scat_var = 0.0, tot_var = 0.0, y_mean = 0.0;
    for (int32_t i = 0; i < n; ++i) y_mean += y[i];
    y_mean /= (double)n;
    double neg_after = 0.0, pos_after = 0.0;
    for (int32_t i = 0; i < n; ++i) {
        double u = u_arr[i];
        double mie_only = beta[3] * u + beta[4] * u * u;
        for (int32_t m = 0; m < 6; ++m) mie_only += beta[5 + m] * Q_mat[(size_t)m * (size_t)n + i];
        scat_var += mie_only * mie_only;
        double dy = y[i] - y_mean;
        tot_var += dy * dy;
        if (z_cur[i] < 0.0) neg_after += z_cur[i] * z_cur[i];
        else pos_after += z_cur[i] * z_cur[i];
    }
    double scatter_ratio = tot_var > 1e-12 ? (scat_var / tot_var) : 0.0;
    double disp_asym_after = neg_after / (pos_after + 1e-12);
    double disp_coupling = SA_FABS(beta[1]) / (SA_FABS(beta[0]) + 1e-6);

    /* Estimate effective particle diameter and n0 from Mie weights */
    double w_sum = 0.0, d_est = 0.0, n0_est = 0.0;
    for (int32_t m = 0; m < 6; ++m) {
        double wm = SA_FABS(beta[5 + m]);
        w_sum += wm;
        d_est += wm * MIE_D[m];
        n0_est += wm * MIE_N0[m];
    }
    if (w_sum > 1e-9) { d_est /= w_sum; n0_est /= w_sum; }
    else { d_est = 0.0; n0_est = 1.45; }

    /* Optical Cleanliness Self-Lock Gate:
     * Only apply when genuine resonant Mie dispersion or strong oscillatory Mie scatter is present. */
    int32_t pass_gate = 0;
    if (force_apply) {
        pass_gate = 1;
    } else if (
        (disp_asym_before >= 0.015 && disp_asym_after <= 0.55 * disp_asym_before && (disp_coupling >= 0.035 || scatter_ratio >= 0.06)) ||
        (scatter_ratio >= 0.16 && (disp_coupling >= 0.04 || disp_asym_before >= 0.010))
    ) {
        pass_gate = 1;
    }

    if (pass_gate) {
        for (int32_t i = 0; i < n; ++i) out_y[i] = z_cur[i] > 0.0 ? z_cur[i] : 0.0;
    } else {
        for (int32_t i = 0; i < n; ++i) out_y[i] = y[i];
    }

    if (out_metrics) {
        out_metrics[0] = (double)pass_gate;
        out_metrics[1] = pass_gate ? d_est : 0.0;
        out_metrics[2] = pass_gate ? n0_est : 0.0;
        out_metrics[3] = scatter_ratio;
        out_metrics[4] = disp_asym_before;
        out_metrics[5] = pass_gate ? disp_asym_after : disp_asym_before;
    }
    return 0;
}

SA_EXPORT int32_t sa_kubelka_munk_convert(
    const double *r_in, int32_t n, int32_t is_percent,
    double *out_km, double *out_metrics
) {
    if (!r_in || !out_km || n < 4 || n > SA_MAX_POINTS) return -1;
    double scale = is_percent ? 0.01 : 1.0;
    double r_min = 1e9, r_max = -1e9, km_max = 0.0;
    int32_t specular_pts = 0;
    double r_sum = 0.0;
    for (int32_t i = 0; i < n; ++i) {
        double r_raw = r_in[i] * scale;
        if (r_raw < r_min) r_min = r_raw;
        if (r_raw > r_max) r_max = r_raw;
        double r = r_raw;
        if (r < 1e-4) r = 1e-4;
        if (r > 0.9999) r = 0.9999;
        double km = ((1.0 - r) * (1.0 - r)) / (2.0 * r);
        out_km[i] = km;
        if (km > km_max) km_max = km;
        r_sum += r;
        if (r_raw > 0.985) ++specular_pts;
    }
    double r_mean = r_sum / (double)n;
    /* Reststrahlen specular spike detector: sharp reflectance excursions above baseline */
    double rest_excess = 0.0;
    int32_t inv_cnt = 0;
    for (int32_t i = 1; i < n - 1; ++i) {
        double r = r_in[i] * scale;
        if (r > r_mean + 0.15 && r > 0.85) {
            double curv = 2.0 * r - (r_in[i - 1] + r_in[i + 1]) * scale;
            if (curv > 0.002) {
                rest_excess += (r - r_mean);
                ++inv_cnt;
            }
        }
    }
    double rest_idx = ((double)specular_pts / (double)n) + ((double)inv_cnt / (double)n) * 3.0 + (rest_excess / (double)n) * 2.0;
    if (out_metrics) {
        out_metrics[0] = r_min;
        out_metrics[1] = r_max;
        out_metrics[2] = km_max;
        out_metrics[3] = rest_idx;
    }
    return 0;
}

SA_EXPORT int32_t sa_irras_berreman_forward(
    const double *wn, const double *n_film, const double *k_film, int32_t n,
    double d_nm, double theta_deg, double n_metal, double k_metal,
    double *out_irras_abs, double *out_loss_fn
) {
    if (!wn || !n_film || !k_film || !out_irras_abs || n < 4 || n > SA_MAX_POINTS) return -1;
    if (d_nm < 0.0) d_nm = 0.0;
    if (theta_deg <= 0.0 || theta_deg >= 89.5) theta_deg = 80.0;
    if (n_metal <= 0.0) n_metal = 10.0;
    if (k_metal <= 0.0) k_metal = 60.0;

    double rad = theta_deg * (SA_PI / 180.0);
    double sin_t = SA_SIN(rad), cos_t = SA_COS(rad);
    double sin2 = sin_t * sin_t;
    double d_cm = d_nm * 1e-7;

    /* Ambient air: n0 = 1.0, eps0 = 1.0, kz0 = cos(theta) */
    sa_cpx eps0 = {1.0, 0.0};
    sa_cpx kz0  = {cos_t, 0.0};

    /* Metal substrate: eps2 = (n_m + i k_m)^2 */
    sa_cpx nm_c = {n_metal, k_metal};
    sa_cpx eps2 = c_mul(nm_c, nm_c);
    sa_cpx arg2 = {eps2.r - sin2, eps2.i};
    double mag2 = SA_SQRT(arg2.r * arg2.r + arg2.i * arg2.i);
    sa_cpx kz2  = {
        SA_SQRT(0.5 * (mag2 + arg2.r > 0.0 ? mag2 + arg2.r : 0.0)),
        SA_SQRT(0.5 * (mag2 - arg2.r > 0.0 ? mag2 - arg2.r : 0.0))
    };

    /* Bare metal p-polarized reflectance R_p,bare */
    sa_cpx r02_num = c_sub(c_mul(eps2, kz0), c_mul(eps0, kz2));
    sa_cpx r02_den = c_add(c_mul(eps2, kz0), c_mul(eps0, kz2));
    double Rp_bare = c_abs2(c_div(r02_num, r02_den));
    if (Rp_bare < 1e-12) Rp_bare = 1e-12;

    for (int32_t i = 0; i < n; ++i) {
        double nf = n_film[i] < 0.05 ? 0.05 : n_film[i];
        double kf = k_film[i] < 0.0 ? 0.0 : k_film[i];
        sa_cpx n1 = {nf, kf};
        sa_cpx eps1 = c_mul(n1, n1);

        if (out_loss_fn) {
            double denom = eps1.r * eps1.r + eps1.i * eps1.i;
            out_loss_fn[i] = eps1.i / (denom > 1e-12 ? denom : 1e-12);
        }

        if (d_cm <= 1e-12) {
            out_irras_abs[i] = 0.0;
            continue;
        }

        sa_cpx arg1 = {eps1.r - sin2, eps1.i};
        double mag1 = SA_SQRT(arg1.r * arg1.r + arg1.i * arg1.i);
        sa_cpx kz1  = {
            SA_SQRT(0.5 * (mag1 + arg1.r > 0.0 ? mag1 + arg1.r : 0.0)),
            SA_SQRT(0.5 * (mag1 - arg1.r > 0.0 ? mag1 - arg1.r : 0.0))
        };

        sa_cpx r01p = c_div(c_sub(c_mul(eps1, kz0), c_mul(eps0, kz1)),
                            c_add(c_mul(eps1, kz0), c_mul(eps0, kz1)));
        sa_cpx r12p = c_div(c_sub(c_mul(eps2, kz1), c_mul(eps1, kz2)),
                            c_add(c_mul(eps2, kz1), c_mul(eps1, kz2)));

        /* Phase 2 * i * beta = 2 * i * (2*pi*wn*d_cm * kz1) = (-4*pi*wn*d_cm*kz1.i) + i*(4*pi*wn*d_cm*kz1.r) */
        double fac = 4.0 * SA_PI * wn[i] * d_cm;
        sa_cpx e2ib = c_exp((sa_cpx){-fac * kz1.i, fac * kz1.r});

        sa_cpx prod = c_mul(r12p, e2ib);
        sa_cpx rp = c_div(c_add(r01p, prod), c_add((sa_cpx){1.0, 0.0}, c_mul(r01p, prod)));
        double Rp = c_abs2(rp);
        double ratio = Rp / Rp_bare;
        if (ratio < 1e-9) ratio = 1e-9;
        double a_val = -SA_LOG10(ratio);
        out_irras_abs[i] = a_val;
    }
    return 0;
}

/* ============================================================================
 * North Star VI (v1.2.0) — Unified Stage 5 Epistemic Scoring Kernel (-nostdlib)
 * ============================================================================ */

static int32_t sa_window_peak(
    const double *wn, const double *y, const uint8_t *valid_mask, int32_t n,
    double lo, double hi, double y_scale, double *out_h
) {
    double best = 0.0;
    int32_t valid_pts = 0;
    for (int32_t i = 0; i < n; ++i) {
        if (wn[i] >= lo && wn[i] <= hi) {
            if (!valid_mask || valid_mask[i]) {
                ++valid_pts;
                double v = y[i] / y_scale;
                if (v > best) best = v;
            }
        }
    }
    *out_h = best;
    return valid_pts;
}

SA_EXPORT int32_t sa_stage5_score_archetypes(
    const double *wn, const double *y, const uint8_t *valid_mask, int32_t n,
    int32_t n_arch, const int32_t *arch_meta,
    const double *band_lo, const double *band_hi,
    const double *band_min_h, const double *band_weight, int32_t n_bands,
    double *out_scores, double *out_mand_cov, int32_t *out_forb_viol,
    double *out_summary
) {
    if (!wn || !y || !arch_meta || !band_lo || !band_hi || !band_min_h || !band_weight ||
        !out_scores || !out_mand_cov || !out_forb_viol || !out_summary) {
        return -1;
    }
    if (n < 8 || n_arch <= 0 || n_bands <= 0) return -2;

    double y_max = 0.0;
    for (int32_t i = 0; i < n; ++i) {
        if (!valid_mask || valid_mask[i]) {
            if (y[i] > y_max) y_max = y[i];
        }
    }
    if (y_max < 1e-9) {
        for (int32_t a = 0; a < n_arch; ++a) {
            out_scores[a] = 0.0;
            out_mand_cov[a] = 0.0;
            out_forb_viol[a] = 0;
        }
        out_summary[0] = -1.0;
        out_summary[1] = -1.0;
        out_summary[2] = 0.0;
        out_summary[3] = 0.0;
        out_summary[4] = 0.0;
        out_summary[5] = 0.0;
        return 0;
    }

    int32_t best_idx = -1, second_idx = -1;
    double best_score = -1.0, second_score = -1.0;
    double best_cov = 0.0;
    int32_t best_forb = 0;

    for (int32_t a = 0; a < n_arch; ++a) {
        int32_t m_off = arch_meta[6 * a + 0];
        int32_t m_cnt = arch_meta[6 * a + 1];
        int32_t s_off = arch_meta[6 * a + 2];
        int32_t s_cnt = arch_meta[6 * a + 3];
        int32_t f_off = arch_meta[6 * a + 4];
        int32_t f_cnt = arch_meta[6 * a + 5];

        double m_wsum = 0.0, m_wscore = 0.0;
        int32_t m_testable = 0, m_hits = 0;
        for (int32_t k = 0; k < m_cnt; ++k) {
            int32_t b = m_off + k;
            if (b < 0 || b >= n_bands) continue;
            double h = 0.0;
            int32_t vpts = sa_window_peak(wn, y, valid_mask, n, band_lo[b], band_hi[b], y_max, &h);
            if (vpts <= 0) continue; /* blind zone masked out */
            ++m_testable;
            double mh = band_min_h[b] > 1e-4 ? band_min_h[b] : 0.05;
            double wt = band_weight[b] > 0.0 ? band_weight[b] : 1.0;
            double r = h / mh;
            if (r > 1.0) r = 1.0;
            if (h >= mh) ++m_hits;
            m_wsum += wt;
            m_wscore += wt * r;
        }
        double mand_cov = m_testable > 0 ? ((double)m_hits / (double)m_testable) : 0.0;
        double mand_score = m_wsum > 1e-9 ? (m_wscore / m_wsum) : 0.0;

        double s_wsum = 0.0, s_wscore = 0.0;
        for (int32_t k = 0; k < s_cnt; ++k) {
            int32_t b = s_off + k;
            if (b < 0 || b >= n_bands) continue;
            double h = 0.0;
            int32_t vpts = sa_window_peak(wn, y, valid_mask, n, band_lo[b], band_hi[b], y_max, &h);
            if (vpts <= 0) continue;
            double mh = band_min_h[b] > 1e-4 ? band_min_h[b] : 0.03;
            double wt = band_weight[b] > 0.0 ? band_weight[b] : 0.5;
            double r = h / mh;
            if (r > 1.0) r = 1.0;
            s_wsum += wt;
            s_wscore += wt * r;
        }
        double supp_score = s_wsum > 1e-9 ? (s_wscore / s_wsum) : mand_score;

        double f_pen = 0.0;
        int32_t f_viol = 0;
        for (int32_t k = 0; k < f_cnt; ++k) {
            int32_t b = f_off + k;
            if (b < 0 || b >= n_bands) continue;
            double h = 0.0;
            int32_t vpts = sa_window_peak(wn, y, valid_mask, n, band_lo[b], band_hi[b], y_max, &h);
            if (vpts <= 0) continue;
            double mh = band_min_h[b] > 1e-4 ? band_min_h[b] : 0.08;
            double wt = band_weight[b] > 0.0 ? band_weight[b] : 1.0;
            if (h >= mh) {
                ++f_viol;
                double r = h / mh;
                if (r > 2.0) r = 2.0;
                f_pen += 0.22 * wt * r;
            }
        }

        double score = (0.68 * mand_score + 0.32 * supp_score) * (0.45 + 0.55 * mand_cov) - f_pen;
        if (f_viol > 0 && score > 0.45) score = 0.45;
        if (score < 0.0) score = 0.0;
        if (score > 1.0) score = 1.0;

        out_scores[a] = score;
        out_mand_cov[a] = mand_cov;
        out_forb_viol[a] = f_viol;

        if (score > best_score) {
            second_score = best_score;
            second_idx = best_idx;
            best_score = score;
            best_idx = a;
            best_cov = mand_cov;
            best_forb = f_viol;
        } else if (score > second_score) {
            second_score = score;
            second_idx = a;
        }
    }

    double margin = second_score >= 0.0 ? (best_score - second_score) : best_score;
    double tier_code = 0.0;
    if (best_score >= 0.72 && margin >= 0.08 && best_cov >= 0.999 && best_forb == 0) {
        tier_code = 4.0;
    } else if (best_score >= 0.58 && margin >= 0.04 && best_cov >= 0.75 && best_forb == 0) {
        tier_code = 3.0;
    } else if (best_score >= 0.42 && best_cov >= 0.50) {
        tier_code = 2.0;
    } else if (best_score >= 0.25) {
        tier_code = 1.0;
    }

    out_summary[0] = (double)best_idx;
    out_summary[1] = (double)second_idx;
    out_summary[2] = best_score > 0.0 ? best_score : 0.0;
    out_summary[3] = margin > 0.0 ? margin : 0.0;
    out_summary[4] = best_cov;
    out_summary[5] = tier_code;
    return 0;
}

/* ============================================================================
 * 10. NORTH STAR v4.0 (ABI 10400) — NC FILTER STRIPPER & DUAL-SPACE SCORER
 * ============================================================================ */

static void sa_heapsort_double(double *a, int32_t n) {
    for (int32_t start = (n - 2) / 2; start >= 0; --start) {
        int32_t root = start;
        while (2 * root + 1 < n) {
            int32_t child = 2 * root + 1;
            int32_t sw = root;
            if (a[sw] < a[child]) sw = child;
            if (child + 1 < n && a[sw] < a[child + 1]) sw = child + 1;
            if (sw == root) break;
            double tmp = a[root]; a[root] = a[sw]; a[sw] = tmp;
            root = sw;
        }
    }
    for (int32_t end = n - 1; end > 0; --end) {
        double tmp = a[end]; a[end] = a[0]; a[0] = tmp;
        int32_t root = 0;
        while (2 * root + 1 < end) {
            int32_t child = 2 * root + 1;
            int32_t sw = root;
            if (a[sw] < a[child]) sw = child;
            if (child + 1 < end && a[sw] < a[child + 1]) sw = child + 1;
            if (sw == root) break;
            double t2 = a[root]; a[root] = a[sw]; a[sw] = t2;
            root = sw;
        }
    }
}

static void sa_nc_band_peak(
    const double *wn, const double *y0, double inv_ymax, int32_t n,
    double lo, double hi, double *out_h, double *out_c, double *out_prom
) {
    int32_t first_i = -1, last_i = -1, best_i = -1;
    double best_v = -1.0;
    for (int32_t i = 0; i < n; ++i) {
        if (wn[i] >= lo && wn[i] <= hi) {
            if (first_i < 0) first_i = i;
            last_i = i;
            if (y0[i] > best_v) {
                best_v = y0[i];
                best_i = i;
            }
        }
    }
    if (best_i < 0) {
        *out_h = 0.0;
        *out_c = 0.5 * (lo + hi);
        *out_prom = 0.0;
        return;
    }
    double h = best_v * inv_ymax;
    double e0 = y0[first_i] * inv_ymax;
    double e1 = y0[last_i] * inv_ymax;
    double edge = e0 < e1 ? e0 : e1;
    *out_h = h;
    *out_c = wn[best_i];
    *out_prom = h - edge;
}

static double sa_nc_nearest_y0(const double *wn, const double *y0, int32_t n, double target) {
    int32_t best_i = 0;
    double best_d = SA_FABS(wn[0] - target);
    for (int32_t i = 1; i < n; ++i) {
        double d = SA_FABS(wn[i] - target);
        if (d < best_d) {
            best_d = d;
            best_i = i;
        }
    }
    return y0[best_i];
}

static double sa_nc_est_hwhm(const double *wn, const double *y0, int32_t n, double center, double default_g) {
    double lo = center - 45.0, hi = center + 45.0;
    double pk = -1.0;
    int32_t found = 0;
    for (int32_t i = 0; i < n; ++i) {
        if (wn[i] >= lo && wn[i] <= hi) {
            found = 1;
            if (y0[i] > pk) pk = y0[i];
        }
    }
    if (!found) return default_g;
    double thr = 0.5 * pk;
    int32_t cnt = 0;
    double first_x = 0.0, last_x = 0.0;
    for (int32_t i = 0; i < n; ++i) {
        if (wn[i] >= lo && wn[i] <= hi && y0[i] >= thr) {
            if (cnt == 0) first_x = wn[i];
            last_x = wn[i];
            ++cnt;
        }
    }
    if (cnt >= 2) {
        double g = 0.5 * (last_x - first_x);
        if (g < 8.0) g = 8.0;
        if (g > 42.0) g = 42.0;
        return g;
    }
    return default_g;
}

static double sa_nc_pvoigt(double x, double center, double gamma, double eta) {
    const double LN2 = 0.69314718055994530942;
    double u = (x - center) / gamma;
    double u2 = u * u;
    double g = SA_EXP(-LN2 * u2);
    double l = 1.0 / (1.0 + u2);
    return eta * l + (1.0 - eta) * g;
}

SA_EXPORT int32_t sa_nc_filter_strip(
    const double *wn, const double *y, int32_t n,
    double *out_y, double *out_mask_lo, double *out_mask_hi,
    double *out_metrics, double *work_buf
) {
    if (!wn || !y || !out_y || !out_mask_lo || !out_mask_hi || !out_metrics || !work_buf || n <= 0) {
        return -1;
    }
    out_metrics[0] = 0.0;
    out_metrics[1] = 0.0;
    out_metrics[2] = 0.0;
    out_metrics[3] = 0.0;
    for (int32_t k = 0; k < 6; ++k) {
        out_mask_lo[k] = 0.0;
        out_mask_hi[k] = 0.0;
    }

    if (n < 20) {
        for (int32_t i = 0; i < n; ++i) out_y[i] = y[i];
        return 0;
    }
    double wn_min = wn[0], wn_max = wn[0];
    for (int32_t i = 1; i < n; ++i) {
        if (wn[i] < wn_min) wn_min = wn[i];
        if (wn[i] > wn_max) wn_max = wn[i];
    }
    if (wn_min > 820.0 || wn_max < 1700.0) {
        for (int32_t i = 0; i < n; ++i) out_y[i] = y[i];
        return 0;
    }

    double *y0 = work_buf;
    double *ysort = work_buf + n;
    for (int32_t i = 0; i < n; ++i) ysort[i] = y[i];
    sa_heapsort_double(ysort, n);
    double pos = 0.03 * (double)(n - 1);
    int32_t idx_lo = (int32_t)pos;
    int32_t idx_hi = (idx_lo + 1 < n) ? (idx_lo + 1) : idx_lo;
    double p3 = ysort[idx_lo] + (pos - (double)idx_lo) * (ysort[idx_hi] - ysort[idx_lo]);

    double ymax = 0.0;
    for (int32_t i = 0; i < n; ++i) {
        double v = y[i] - p3;
        if (v < 0.0) v = 0.0;
        y0[i] = v;
        if (v > ymax) ymax = v;
    }
    if (ymax < 1e-5) {
        for (int32_t i = 0; i < n; ++i) out_y[i] = y[i];
        return 0;
    }
    double inv_ymax = 1.0 / ymax;

    double h836, c836, p836, h1276, c1276, p1276, h1646, c1646, p1646;
    double h1062, c1062, p1062, h750, c750, p750;
    sa_nc_band_peak(wn, y0, inv_ymax, n, 820.0, 852.0, &h836, &c836, &p836);
    sa_nc_band_peak(wn, y0, inv_ymax, n, 1262.0, 1292.0, &h1276, &c1276, &p1276);
    sa_nc_band_peak(wn, y0, inv_ymax, n, 1630.0, 1664.0, &h1646, &c1646, &p1646);
    sa_nc_band_peak(wn, y0, inv_ymax, n, 1044.0, 1084.0, &h1062, &c1062, &p1062);
    sa_nc_band_peak(wn, y0, inv_ymax, n, 738.0, 762.0, &h750, &c750, &p750);

    double denom = h1276 > 1e-6 ? h1276 : 1e-6;
    double r836 = h836 / denom;
    double r1646 = h1646 / denom;
    int32_t is_nc = (
        h836 >= 0.28 && p836 >= 0.14 &&
        h1276 >= 0.34 && p1276 >= 0.16 &&
        h1646 >= 0.28 && p1646 >= 0.14 &&
        h1062 >= 0.24 && p1062 >= 0.08 &&
        h750 >= 0.08 &&
        r836 >= 0.42 && r836 <= 1.35 &&
        r1646 >= 0.45 && r1646 <= 1.45
    );
    if (!is_nc) {
        for (int32_t i = 0; i < n; ++i) out_y[i] = y[i];
        return 0;
    }

    double y_c836 = sa_nc_nearest_y0(wn, y0, n, c836);
    double y_c1276 = sa_nc_nearest_y0(wn, y0, n, c1276);
    double y_c1646 = sa_nc_nearest_y0(wn, y0, n, c1646);
    double y_c1062 = sa_nc_nearest_y0(wn, y0, n, c1062);
    double y_c750 = sa_nc_nearest_y0(wn, y0, n, c750);
    double y_686 = sa_nc_nearest_y0(wn, y0, n, 686.0);

    double alpha_nc = y_c836 / 1.00;
    double a2 = y_c1276 / 1.15;
    double a3 = y_c1646 / 1.05;
    if (a2 < alpha_nc) alpha_nc = a2;
    if (a3 < alpha_nc) alpha_nc = a3;

    double g836 = sa_nc_est_hwhm(wn, y0, n, c836, 20.0);
    double g1276 = sa_nc_est_hwhm(wn, y0, n, c1276, 16.0);
    double g1646 = sa_nc_est_hwhm(wn, y0, n, c1646, 20.0);
    double g1062 = sa_nc_est_hwhm(wn, y0, n, c1062, 30.0);

    double a_836 = y_c836 < 1.05 * alpha_nc ? y_c836 : 1.05 * alpha_nc;
    double a_1276 = y_c1276 < 1.32 * alpha_nc ? y_c1276 : 1.32 * alpha_nc;
    double a_1646 = y_c1646 < 1.30 * alpha_nc ? y_c1646 : 1.30 * alpha_nc;
    double a_1062 = y_c1062 < 1.45 * alpha_nc ? y_c1062 : 1.45 * alpha_nc;
    double a_750 = y_c750 < 0.42 * alpha_nc ? y_c750 : 0.42 * alpha_nc;
    double a_686 = 0.22 * alpha_nc < y_686 ? 0.22 * alpha_nc : y_686;

    for (int32_t i = 0; i < n; ++i) {
        double x = wn[i];
        double b_adapt =
            a_836 * sa_nc_pvoigt(x, c836, g836, 0.72) +
            a_1276 * sa_nc_pvoigt(x, c1276, g1276, 0.68) +
            a_1646 * sa_nc_pvoigt(x, c1646, g1646, 0.68) +
            a_1062 * sa_nc_pvoigt(x, c1062, g1062, 0.58) +
            0.35 * a_1062 * sa_nc_pvoigt(x, c1062 - 58.0, 24.0, 0.50) +
            a_750 * sa_nc_pvoigt(x, c750, 12.0, 0.65) +
            a_686 * sa_nc_pvoigt(x, 686.0, 16.0, 0.60);
        double yc = y0[i] - 0.96 * b_adapt;
        out_y[i] = yc > 0.0 ? yc : 0.0;
    }

    double win_lo[6] = {c836 - 32.0, c1276 - 24.0, c1646 - 26.0, c1062 - 42.0, c750 - 14.0, 668.0};
    double win_hi[6] = {c836 + 32.0, c1276 + 28.0, c1646 + 32.0, c1062 + 34.0, c750 + 16.0, 706.0};
    double win_h[6] = {
        a_836, a_1276, a_1646, a_1062, a_750,
        (0.20 * alpha_nc > 1e-6 ? 0.20 * alpha_nc : 1e-6)
    };

    double ps700_max = -1.0;
    int32_t has_ps700 = 0;
    for (int32_t i = 0; i < n; ++i) {
        if (wn[i] >= 694.0 && wn[i] <= 706.0) {
            has_ps700 = 1;
            if (y0[i] > ps700_max) ps700_max = y0[i];
        }
    }

    int32_t n_masks = 0;
    for (int32_t k = 0; k < 6; ++k) {
        double lo_w = win_lo[k], hi_w = win_hi[k];
        double mc_max = -1.0;
        int32_t mc_any = 0;
        for (int32_t i = 0; i < n; ++i) {
            if (wn[i] >= lo_w && wn[i] <= hi_w) {
                mc_any = 1;
                if (out_y[i] > mc_max) mc_max = out_y[i];
            }
        }
        if (!mc_any) continue;
        if (lo_w < 680.0 && has_ps700 && ps700_max > 0.38 * alpha_nc) continue;
        if (mc_max < 0.42 * win_h[k]) {
            out_mask_lo[n_masks] = lo_w;
            out_mask_hi[n_masks] = hi_w;
            ++n_masks;
        }
    }

    double rem_max = -1.0;
    double all_max = 0.0;
    int32_t any_unmasked = 0;
    for (int32_t i = 0; i < n; ++i) {
        if (out_y[i] > all_max) all_max = out_y[i];
        int32_t masked = 0;
        for (int32_t k = 0; k < n_masks; ++k) {
            if (wn[i] >= out_mask_lo[k] && wn[i] <= out_mask_hi[k]) {
                masked = 1;
                break;
            }
        }
        if (!masked) {
            any_unmasked = 1;
            if (out_y[i] > rem_max) rem_max = out_y[i];
        }
    }
    if (!any_unmasked) rem_max = all_max;

    double ymax_safe = ymax > 1e-9 ? ymax : 1e-9;
    double filter_frac = 1.0 - (rem_max / ymax_safe);
    if (filter_frac < 0.0) filter_frac = 0.0;
    if (filter_frac > 1.0) filter_frac = 1.0;
    if (filter_frac < 0.20) {
        for (int32_t i = 0; i < n; ++i) out_y[i] = y[i];
        for (int32_t k = 0; k < 6; ++k) {
            out_mask_lo[k] = 0.0;
            out_mask_hi[k] = 0.0;
        }
        return 0;
    }

    out_metrics[0] = 1.0;
    out_metrics[1] = filter_frac;
    out_metrics[2] = (double)n_masks;
    out_metrics[3] = alpha_nc;
    return 0;
}

SA_EXPORT int32_t sa_dual_space_score(
    const double *y_g, const uint8_t *v_g, int32_t n_grid,
    int32_t n_arch, const double *b_env, const double *b_d1,
    const int32_t *fam_ids, const uint8_t *fp_a,
    int32_t idx_a, int32_t idx_b,
    double *out_env_cos, double *out_d1_cos,
    double *out_summary, double *work_buf
) {
    if (!y_g || !v_g || !b_env || !b_d1 || !out_env_cos || !out_d1_cos ||
        !out_summary || !work_buf || n_grid < 11 || n_arch <= 0) {
        return -1;
    }
    for (int32_t k = 0; k < 12; ++k) out_summary[k] = 0.0;
    out_summary[0] = -1.0;
    out_summary[5] = 1.0; /* unexp_e default */

    int32_t n_valid = 0;
    double y_norm2 = 0.0;
    for (int32_t i = 0; i < n_grid; ++i) {
        if (v_g[i]) {
            ++n_valid;
            y_norm2 += y_g[i] * y_g[i];
        }
    }
    double y_norm = SA_SQRT(y_norm2);
    if (n_valid < 60 || y_norm < 1e-8) {
        for (int32_t a = 0; a < n_arch; ++a) {
            out_env_cos[a] = 0.0;
            out_d1_cos[a] = 0.0;
        }
        return -1;
    }

    /* Exact 11-point quadratic Savitzky-Golay 1st derivative (mode='interp' parity < 1e-15) */
    static const double SG_LEFT[5][11] = {
        {-945.0, -456.0,  -67.0,  222.0,  411.0,  500.0,  489.0,  378.0,  167.0, -144.0, -555.0},
        {-795.0, -396.0,  -77.0,  162.0,  321.0,  400.0,  399.0,  318.0,  157.0,  -84.0, -405.0},
        {-645.0, -336.0,  -87.0,  102.0,  231.0,  300.0,  309.0,  258.0,  147.0,  -24.0, -255.0},
        {-495.0, -276.0,  -97.0,   42.0,  141.0,  200.0,  219.0,  198.0,  137.0,   36.0, -105.0},
        {-345.0, -216.0, -107.0,  -18.0,   51.0,  100.0,  129.0,  138.0,  127.0,   96.0,   45.0}
    };
    const double inv_4290 = 1.0 / 4290.0;
    const double inv_110 = 1.0 / 110.0;
    double *d1_g = work_buf;

    for (int32_t i = 0; i < 5; ++i) {
        double s = 0.0;
        for (int32_t j = 0; j < 11; ++j) s += SG_LEFT[i][j] * y_g[j];
        d1_g[i] = s * inv_4290;
    }
    for (int32_t i = 5; i < n_grid - 5; ++i) {
        d1_g[i] = (
            -5.0 * y_g[i - 5] - 4.0 * y_g[i - 4] - 3.0 * y_g[i - 3] - 2.0 * y_g[i - 2] - y_g[i - 1]
            + y_g[i + 1] + 2.0 * y_g[i + 2] + 3.0 * y_g[i + 3] + 4.0 * y_g[i + 4] + 5.0 * y_g[i + 5]
        ) * inv_110;
    }
    for (int32_t k = 0; k < 5; ++k) {
        int32_t i = n_grid - 1 - k;
        double s = 0.0;
        for (int32_t j = 0; j < 11; ++j) s += SG_LEFT[k][j] * y_g[n_grid - 1 - j];
        d1_g[i] = -s * inv_4290;
    }

    double d1_norm2 = 0.0;
    for (int32_t i = 0; i < n_grid; ++i) {
        if (v_g[i]) d1_norm2 += d1_g[i] * d1_g[i];
    }
    double d1_norm = SA_SQRT(d1_norm2) + 1e-12;

    int32_t top1_i = 0;
    double top1_ds = -1.0;

#ifndef __wasm__
  #ifdef _OPENMP
    #pragma omp parallel for schedule(static) if(n_arch >= 32)
  #endif
#endif
    for (int32_t a = 0; a < n_arch; ++a) {
        const double *row_e = b_env + (size_t)a * (size_t)n_grid;
        const double *row_d = b_d1 + (size_t)a * (size_t)n_grid;
        double dot_e = 0.0, bn2 = 0.0;
        double dot_d = 0.0, dn2 = 0.0;
        for (int32_t i = 0; i < n_grid; ++i) {
            if (v_g[i]) {
                double ev = row_e[i];
                double dv = row_d[i];
                dot_e += ev * y_g[i];
                bn2 += ev * ev;
                dot_d += dv * d1_g[i];
                dn2 += dv * dv;
            }
        }
        out_env_cos[a] = dot_e / ((SA_SQRT(bn2) + 1e-12) * y_norm);
        out_d1_cos[a] = dot_d / ((SA_SQRT(dn2) + 1e-12) * d1_norm);
    }

    for (int32_t a = 0; a < n_arch; ++a) {
        double ec = out_env_cos[a] > 0.0 ? out_env_cos[a] : 0.0;
        double dc = out_d1_cos[a] > 0.0 ? out_d1_cos[a] : 0.0;
        double ds = 0.55 * ec + 0.45 * dc;
        if (ds > top1_ds) {
            top1_ds = ds;
            top1_i = a;
        }
    }
    int32_t top1_fam = fam_ids ? fam_ids[top1_i] : top1_i;
    double runner_ds = 0.0;
    for (int32_t a = 0; a < n_arch; ++a) {
        int32_t f_id = fam_ids ? fam_ids[a] : a;
        if (f_id == top1_fam) continue;
        double ec = out_env_cos[a] > 0.0 ? out_env_cos[a] : 0.0;
        double dc = out_d1_cos[a] > 0.0 ? out_d1_cos[a] : 0.0;
        double ds = 0.55 * ec + 0.45 * dc;
        if (ds > runner_ds) runner_ds = ds;
    }
    double ds_margin = top1_ds - runner_ds;

    double env_cos_a = 0.0, d1_cos_a = 0.0, unexp_e_a = 1.0, ds_r2_a = 0.0;
    if (idx_a >= 0 && idx_a < n_arch) {
        env_cos_a = out_env_cos[idx_a];
        d1_cos_a = out_d1_cos[idx_a];
        double ec_pos = env_cos_a > 0.0 ? env_cos_a : 0.0;
        ds_r2_a = ec_pos * ec_pos;
        if (fp_a) {
            double out_e = 0.0;
            for (int32_t i = 0; i < n_grid; ++i) {
                if (v_g[i] && !fp_a[i]) out_e += y_g[i] * y_g[i];
            }
            double denom_y2 = y_norm2 > 1e-12 ? y_norm2 : 1e-12;
            unexp_e_a = out_e / denom_y2;
        }
    }

    double comp_r2 = 0.0, comp_gain = 0.0, comp_cos = 0.0, nnls_c0 = 0.0, nnls_c1 = 0.0;
    if (idx_a >= 0 && idx_a < n_arch && idx_b >= 0 && idx_b < n_arch && idx_a != idx_b) {
        const double *u = b_env + (size_t)idx_a * (size_t)n_grid;
        const double *v = b_env + (size_t)idx_b * (size_t)n_grid;
        double aa = 0.0, ab = 0.0, bb = 0.0, uy = 0.0, vy = 0.0;
        for (int32_t i = 0; i < n_grid; ++i) {
            if (v_g[i]) {
                double ui = u[i], vi = v[i], yi = y_g[i];
                aa += ui * ui;
                ab += ui * vi;
                bb += vi * vi;
                uy += ui * yi;
                vy += vi * yi;
            }
        }
        /* Exact closed-form 4-case KKT 2x2 NNLS solver */
        double cand_c0[4] = {0.0, 0.0, 0.0, 0.0};
        double cand_c1[4] = {0.0, 0.0, 0.0, 0.0};
        int32_t n_cand = 1; /* case 0: (0, 0) */
        if (aa > 1e-24 && uy > 0.0) {
            cand_c0[n_cand] = uy / aa;
            cand_c1[n_cand] = 0.0;
            ++n_cand;
        }
        if (bb > 1e-24 && vy > 0.0) {
            cand_c0[n_cand] = 0.0;
            cand_c1[n_cand] = vy / bb;
            ++n_cand;
        }
        double det = aa * bb - ab * ab;
        if (det > 1e-18 * (aa * bb + 1e-30)) {
            double c0_int = (bb * uy - ab * vy) / det;
            double c1_int = (aa * vy - ab * uy) / det;
            if (c0_int >= 0.0 && c1_int >= 0.0) {
                cand_c0[n_cand] = c0_int;
                cand_c1[n_cand] = c1_int;
                ++n_cand;
            }
        }
        double best_obj = y_norm2;
        for (int32_t k = 1; k < n_cand; ++k) {
            double c0 = cand_c0[k], c1 = cand_c1[k];
            double obj = y_norm2 - 2.0 * (c0 * uy + c1 * vy) + c0 * c0 * aa + 2.0 * c0 * c1 * ab + c1 * c1 * bb;
            if (obj < best_obj) {
                best_obj = obj;
                nnls_c0 = c0;
                nnls_c1 = c1;
            }
        }
        double ss_res = 0.0, yhat_n2 = 0.0, dot_yh = 0.0;
        for (int32_t i = 0; i < n_grid; ++i) {
            if (v_g[i]) {
                double yh = nnls_c0 * u[i] + nnls_c1 * v[i];
                double r = y_g[i] - yh;
                ss_res += r * r;
                yhat_n2 += yh * yh;
                dot_yh += y_g[i] * yh;
            }
        }
        double ss_tot = y_norm2 + 1e-12;
        comp_r2 = 1.0 - ss_res / ss_tot;
        if (comp_r2 < 0.0) comp_r2 = 0.0;
        double ea = out_env_cos[idx_a] > 0.0 ? out_env_cos[idx_a] : 0.0;
        double eb = out_env_cos[idx_b] > 0.0 ? out_env_cos[idx_b] : 0.0;
        double r2_single = (ea * ea > eb * eb) ? (ea * ea) : (eb * eb);
        comp_gain = comp_r2 - r2_single;
        comp_cos = dot_yh / (y_norm * (SA_SQRT(yhat_n2) + 1e-12));
    }

    out_summary[0] = (double)top1_i;
    out_summary[1] = top1_ds;
    out_summary[2] = ds_margin;
    out_summary[3] = env_cos_a;
    out_summary[4] = d1_cos_a;
    out_summary[5] = unexp_e_a;
    out_summary[6] = ds_r2_a;
    out_summary[7] = comp_r2;
    out_summary[8] = comp_gain;
    out_summary[9] = comp_cos;
    out_summary[10] = nnls_c0;
    out_summary[11] = nnls_c1;
    return 0;
}



