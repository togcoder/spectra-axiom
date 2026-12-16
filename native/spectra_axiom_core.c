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
    return 10000; /* v1.0.0 */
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
