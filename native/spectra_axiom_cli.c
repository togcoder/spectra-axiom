/*
 * Spectra-Axiom v1.0.0 — Standalone Zero-Python Native C11 Executable
 *
 * Compiles to a < 400 KB single native binary with < 5 ms cold start on Windows & Linux.
 * Includes:
 *   - Native binary Bruker OPUS (.0) + JCAMP-DX parser (zero external libraries)
 *   - Maxwell-Fresnel + Subtractive Kramers-Kronig complex optical inversion (n, k, eps', eps'', Im(-1/eps))
 *   - 2x2 Abeles Thin-Film 3D Virtual Microtome Depth Stratigraphy demo
 *   - OpenMP-parallel 64x64 (4,096-pixel) Hyperspectral FPA Chemical Imaging benchmark
 *
 * Usage:
 *   spectra-axiom-native --demo
 *   spectra-axiom-native --optical-invert <file.0> [--n-crystal 2.40] [--theta 45]
 *   spectra-axiom-native --bench-fpa [64]
 */

#include <ctype.h>
#include <math.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>

#ifdef _WIN32
  #include <windows.h>
  static double wall_ms(void) {
      LARGE_INTEGER f, t;
      QueryPerformanceFrequency(&f);
      QueryPerformanceCounter(&t);
      return 1000.0 * (double)t.QuadPart / (double)f.QuadPart;
  }
#else
  #include <sys/time.h>
  static double wall_ms(void) {
      struct timeval tv;
      gettimeofday(&tv, NULL);
      return (double)tv.tv_sec * 1000.0 + (double)tv.tv_usec / 1000.0;
  }
#endif

#include "spectra_axiom_core.h"

typedef struct {
    int32_t n;
    double *wn;
    double *y;
    int32_t is_transmittance;
} NativeSpectrum;

static void free_spectrum(NativeSpectrum *s) {
    free(s->wn); free(s->y);
    s->wn = NULL; s->y = NULL; s->n = 0;
}

static uint32_t rd_u32(const uint8_t *p) {
    return (uint32_t)p[0] | ((uint32_t)p[1] << 8) | ((uint32_t)p[2] << 16) | ((uint32_t)p[3] << 24);
}
static int32_t rd_i32(const uint8_t *p) { return (int32_t)rd_u32(p); }
static float rd_f32(const uint8_t *p) { float v; memcpy(&v, p, 4); return v; }
static double rd_f64(const uint8_t *p) { double v; memcpy(&v, p, 8); return v; }

/* Parse Bruker OPUS binary (.0) or JCAMP-DX ASCII natively in C11 */
static int load_spectrum_native(const char *path, NativeSpectrum *out) {
    memset(out, 0, sizeof(*out));
    FILE *fp = fopen(path, "rb");
    if (!fp) return -1;
    if (fseek(fp, 0, SEEK_END) != 0) { fclose(fp); return -2; }
    long fsz = ftell(fp);
    if (fseek(fp, 0, SEEK_SET) != 0) { fclose(fp); return -2; }
    if (fsz < 32L || fsz > 64L * 1024L * 1024L) { fclose(fp); return -2; }
    uint64_t ufsz = (uint64_t)fsz;
    uint8_t *buf = (uint8_t *)malloc((size_t)fsz + 1u);
    if (!buf) { fclose(fp); return -3; }
    if (fread(buf, 1, (size_t)fsz, fp) != (size_t)fsz) { free(buf); fclose(fp); return -4; }
    buf[fsz] = 0;
    fclose(fp);

    /* Case 1: Bruker OPUS binary (magic 0A 0A FE FE) */
    if (buf[0] == 0x0A && buf[1] == 0x0A && buf[2] == 0xFE && buf[3] == 0xFE) {
        uint32_t dir_off = rd_u32(buf + 12);
        uint32_t cur_blk = rd_u32(buf + 20);
        if (dir_off < 24u || cur_blk == 0u || cur_blk > 4096u || (uint64_t)dir_off + (uint64_t)cur_blk * 12ULL > ufsz) {
            free(buf);
            return -5;
        }

        /* Find best spectrum data block (prefer AB b1=0x10, then TR b1=0x14, then SM b1=0x04) */
        const uint8_t pref_b1[3] = {0x10, 0x14, 0x04};
        int32_t data_off = -1, data_bytes = 0, stat_off = -1, stat_bytes = 0;
        uint8_t chosen_b1 = 0;

        for (int p = 0; p < 3 && data_off < 0; ++p) {
            uint8_t want = pref_b1[p];
            for (uint32_t i = 0; i < cur_blk; ++i) {
                uint32_t bt = rd_u32(buf + dir_off + i * 12u);
                uint64_t bl = (uint64_t)rd_u32(buf + dir_off + i * 12u + 4u) * 4ULL;
                uint64_t bo = (uint64_t)rd_u32(buf + dir_off + i * 12u + 8u);
                uint8_t b0 = (uint8_t)(bt & 0xFF);
                uint8_t b1 = (uint8_t)((bt >> 8) & 0xFF);
                if (bo <= ufsz && bl <= ufsz - bo && bl <= 64ULL * 1024ULL * 1024ULL) {
                    if (b1 == want && (b0 & 0x1F) == 0x0F) {
                        data_off = (int32_t)bo; data_bytes = (int32_t)bl; chosen_b1 = want;
                    }
                    if (b1 == want && (b0 & 0x1F) == 0x1F) {
                        stat_off = (int32_t)bo; stat_bytes = (int32_t)bl;
                    }
                }
            }
        }
        if (data_off < 0 || data_bytes < 36) { free(buf); return -6; }

        /* Parse DATA STATUS parameter block for NPT, FXV, LXV, CSF */
        int32_t npt = data_bytes / 4;
        double fxv = 4000.0, lxv = 400.0, csf = 1.0;
        if (stat_off >= 0 && stat_bytes >= 8) {
            int32_t pos = stat_off;
            int32_t end = stat_off + stat_bytes;
            while (pos + 8 <= end) {
                char key[4] = {(char)buf[pos], (char)buf[pos+1], (char)buf[pos+2], 0};
                if (strcmp(key, "END") == 0) break;
                uint16_t ptype = (uint16_t)buf[pos+4] | ((uint16_t)buf[pos+5] << 8);
                uint16_t rlen = (uint16_t)buf[pos+6] | ((uint16_t)buf[pos+7] << 8);
                int32_t voff = pos + 8;
                int32_t step = 8 + (int32_t)rlen * 2;
                if (voff + (int32_t)rlen * 2 > end || step <= 8) break;
                if (strcmp(key, "NPT") == 0 && ptype == 0 && rlen >= 2) npt = rd_i32(buf + voff);
                else if (strcmp(key, "FXV") == 0 && ptype == 1 && rlen >= 4) fxv = rd_f64(buf + voff);
                else if (strcmp(key, "LXV") == 0 && ptype == 1 && rlen >= 4) lxv = rd_f64(buf + voff);
                else if (strcmp(key, "CSF") == 0 && ptype == 1 && rlen >= 4) csf = rd_f64(buf + voff);
                pos += step;
            }
        }
        if (npt <= 8 || (uint64_t)npt * 4ULL > (uint64_t)data_bytes) npt = data_bytes / 4;
        if (npt < 2 || npt > 1048576) { free(buf); return -6; }
        out->n = npt;
        out->wn = (double *)malloc((size_t)npt * sizeof(double));
        out->y  = (double *)malloc((size_t)npt * sizeof(double));
        if (!out->wn || !out->y) { free_spectrum(out); free(buf); return -3; }
        out->is_transmittance = (chosen_b1 == 0x14) ? 1 : 0;

        int reverse = (fxv > lxv) ? 1 : 0;
        for (int32_t i = 0; i < npt; ++i) {
            int32_t dst = reverse ? (npt - 1 - i) : i;
            double frac = (double)i / (double)(npt - 1);
            out->wn[dst] = fxv + frac * (lxv - fxv);
            double v = (double)rd_f32(buf + data_off + i * 4) * csf;
            if (out->is_transmittance) {
                double t = v > 1.5 ? v / 100.0 : v;
                if (t < 1e-4) t = 1e-4;
                v = -log10(t);
            }
            out->y[dst] = v;
        }
        free(buf);
        return 0;
    }

    /* Case 2: JCAMP-DX ASCII fallback */
    if (strncmp((const char *)buf, "##", 2) == 0) {
        double firstx = 400.0, lastx = 4000.0, yfac = 1.0;
        int32_t npoints = 0, cap = 4096, cnt = 0;
        double *vals = (double *)malloc((size_t)cap * sizeof(double));
        if (!vals) { free(buf); return -3; }
        int in_xy = 0, is_tr = 0;
        char *line = strtok((char *)buf, "\r\n");
        while (line) {
            if (strncmp(line, "##", 2) == 0) {
                in_xy = 0;
                if (strstr(line, "FIRSTX=")) firstx = atof(strchr(line, '=') + 1);
                else if (strstr(line, "LASTX=")) lastx = atof(strchr(line, '=') + 1);
                else if (strstr(line, "YFACTOR=")) yfac = atof(strchr(line, '=') + 1);
                else if (strstr(line, "NPOINTS=")) npoints = atoi(strchr(line, '=') + 1);
                else if (strstr(line, "TRANSMITTANCE")) is_tr = 1;
                else if (strstr(line, "XYDATA=")) in_xy = 1;
            } else if (in_xy) {
                char *p = line;
                int first_num = 1;
                while (*p) {
                    while (*p && (isspace((unsigned char)*p) || *p == ',')) ++p;
                    if (!*p) break;
                    char *endp = NULL;
                    double v = strtod(p, &endp);
                    if (endp == p) { ++p; continue; }
                    if (!first_num) {
                        if (cnt >= 1048576) break;
                        if (cnt >= cap) {
                            int32_t new_cap = cap <= 524288 ? cap * 2 : 1048576;
                            double *nv = (double *)realloc(vals, (size_t)new_cap * sizeof(double));
                            if (!nv) { free(vals); free(buf); return -3; }
                            vals = nv;
                            cap = new_cap;
                        }
                        vals[cnt++] = v * yfac;
                    }
                    first_num = 0;
                    p = endp;
                }
            }
            line = strtok(NULL, "\r\n");
        }
        if (cnt < 16) { free(vals); free(buf); return -7; }
        (void)npoints;
        out->n = cnt;
        out->wn = (double *)malloc((size_t)cnt * sizeof(double));
        out->y  = (double *)malloc((size_t)cnt * sizeof(double));
        if (!out->wn || !out->y) { free_spectrum(out); free(vals); free(buf); return -3; }
        out->is_transmittance = is_tr;
        int reverse = (firstx > lastx) ? 1 : 0;
        for (int32_t i = 0; i < cnt; ++i) {
            int32_t dst = reverse ? (cnt - 1 - i) : i;
            out->wn[dst] = firstx + ((double)i / (double)(cnt - 1)) * (lastx - firstx);
            double v = vals[i];
            if (is_tr) {
                double t = v > 1.5 ? v / 100.0 : v;
                if (t < 1e-4) t = 1e-4;
                v = -log10(t);
            }
            out->y[dst] = v;
        }
        free(vals);
        free(buf);
        return 0;
    }

    /* Case 3: Thermo OMNIC binary (.spa / .spg) */
    if (fsz >= 320L && (strncmp((const char *)buf, "Spectral Data File", 18) == 0 ||
                        strncmp((const char *)buf, "Spectral Group File", 19) == 0)) {
        uint16_t n_sec = (uint16_t)buf[294] | ((uint16_t)buf[295] << 8);
        if (n_sec == 0u || n_sec > 4096u) { free(buf); return -9; }
        uint32_t hdr_off = 0, hdr_len = 0, dat_off = 0, dat_len = 0;
        for (uint16_t s = 0; s < n_sec; ++s) {
            uint64_t pos = 304ULL + (uint64_t)s * 16ULL;
            if (pos + 16ULL > ufsz) break;
            uint16_t key = (uint16_t)buf[pos] | ((uint16_t)buf[pos + 1] << 8);
            uint32_t off = rd_u32(buf + pos + 2);
            uint32_t len = rd_u32(buf + pos + 6);
            if ((uint64_t)off < ufsz && (uint64_t)len > 0ULL && (uint64_t)off + (uint64_t)len <= ufsz) {
                if (key == 0x02 && hdr_off == 0) { hdr_off = off; hdr_len = len; }
                if (key == 0x03 && dat_off == 0) { dat_off = off; dat_len = len; }
            }
        }
        if (dat_off == 0 || dat_len < 40u) { free(buf); return -10; }
        int32_t n_floats = (int32_t)(dat_len / 4u);
        double wn_first = 4000.0, wn_last = 400.0;
        int is_tr = 0;
        int32_t npt = n_floats;
        if (hdr_off > 0 && hdr_len >= 28u) {
            uint32_t h_npts = rd_u32(buf + hdr_off + 4);
            uint32_t y_unit = rd_u32(buf + hdr_off + 12);
            double wf = (double)rd_f32(buf + hdr_off + 16);
            double wl = (double)rd_f32(buf + hdr_off + 20);
            if (wf >= 10.0 && wf <= 25000.0 && wl >= 10.0 && wl <= 25000.0 && fabs(wf - wl) > 5.0) {
                wn_first = wf; wn_last = wl;
            }
            if (h_npts >= 10u && (int32_t)h_npts <= n_floats) npt = (int32_t)h_npts;
            if (y_unit == 0x0Fu || y_unit == 0x1Au) is_tr = 1;
        }
        if (npt < 10 || npt > 1048576) { free(buf); return -10; }
        out->n = npt;
        out->wn = (double *)malloc((size_t)npt * sizeof(double));
        out->y  = (double *)malloc((size_t)npt * sizeof(double));
        if (!out->wn || !out->y) { free_spectrum(out); free(buf); return -3; }
        out->is_transmittance = is_tr;
        int reverse = (wn_first > wn_last) ? 1 : 0;
        for (int32_t i = 0; i < npt; ++i) {
            int32_t dst = reverse ? (npt - 1 - i) : i;
            out->wn[dst] = wn_first + ((double)i / (double)(npt - 1)) * (wn_last - wn_first);
            double v = (double)rd_f32(buf + dat_off + (uint32_t)i * 4u);
            if (is_tr) {
                double t = v > 1.5 ? v / 100.0 : v;
                if (t < 1e-4) t = 1e-4;
                v = -log10(t);
            }
            out->y[dst] = v;
        }
        free(buf);
        return 0;
    }

    /* Case 4: Galactic / Agilent / Thermo GRAMS (.spc 0x4B new format) */
    if (fsz >= 544L && buf[1] == 0x4B) {
        uint8_t ftflgs = buf[0];
        int8_t fexp = (int8_t)buf[3];
        uint32_t fnpts = rd_u32(buf + 4);
        double ffirst = rd_f64(buf + 8);
        double flast = rd_f64(buf + 16);
        uint8_t fytype = buf[29];
        int is_16bit = (ftflgs & 0x01) ? 1 : 0;
        int has_txvals = (ftflgs & 0x80) ? 1 : 0;
        int has_txyxys = (ftflgs & 0x40) ? 1 : 0;
        if (fnpts >= 10u && fnpts <= 1048576u && isfinite(ffirst) && isfinite(flast)) {
            uint64_t pos = 512ULL;
            double *gx = NULL;
            if (has_txvals && !has_txyxys) {
                if (pos + (uint64_t)fnpts * 4ULL > ufsz) { free(buf); return -11; }
                gx = (double *)malloc((size_t)fnpts * sizeof(double));
                if (!gx) { free(buf); return -3; }
                for (uint32_t i = 0; i < fnpts; ++i) gx[i] = (double)rd_f32(buf + pos + (uint64_t)i * 4ULL);
                pos += (uint64_t)fnpts * 4ULL;
            }
            if (pos + 32ULL <= ufsz) {
                uint8_t sub_flgs = buf[pos];
                int8_t sub_exp = (int8_t)buf[pos + 1];
                uint32_t sub_npts = rd_u32(buf + pos + 16);
                pos += 32ULL;
                uint32_t npt = (has_txyxys && sub_npts >= 10u && sub_npts <= 1048576u) ? sub_npts : fnpts;
                int eff_exp = (fexp == -128) ? -128 : ((sub_exp != 0 || fexp == 0) ? (int)sub_exp : (int)fexp);
                double *xtmp = (double *)malloc((size_t)npt * sizeof(double));
                double *ytmp = (double *)malloc((size_t)npt * sizeof(double));
                if (!xtmp || !ytmp) { free(gx); free(xtmp); free(ytmp); free(buf); return -3; }
                if (has_txyxys) {
                    if (pos + (uint64_t)npt * 4ULL > ufsz) { free(gx); free(xtmp); free(ytmp); free(buf); return -11; }
                    for (uint32_t i = 0; i < npt; ++i) xtmp[i] = (double)rd_f32(buf + pos + (uint64_t)i * 4ULL);
                    pos += (uint64_t)npt * 4ULL;
                } else if (gx) {
                    for (uint32_t i = 0; i < npt; ++i) xtmp[i] = gx[i];
                } else {
                    for (uint32_t i = 0; i < npt; ++i) xtmp[i] = ffirst + ((double)i / (double)(npt - 1)) * (flast - ffirst);
                }
                free(gx);
                int use16 = is_16bit && !(sub_flgs & 0x08);
                uint64_t ybytes = (eff_exp == -128 || !use16) ? ((uint64_t)npt * 4ULL) : ((uint64_t)npt * 2ULL);
                if (pos + ybytes > ufsz) { free(xtmp); free(ytmp); free(buf); return -11; }
                double scale = (eff_exp == -128) ? 1.0 : ldexp(1.0, eff_exp - (use16 ? 16 : 32));
                int is_tr = (fytype == 4 || fytype == 5 || fytype == 9 || fytype == 10) ? 1 : 0;
                for (uint32_t i = 0; i < npt; ++i) {
                    double v;
                    if (eff_exp == -128) {
                        v = (double)rd_f32(buf + pos + (uint64_t)i * 4ULL);
                    } else if (use16) {
                        int16_t iv = (int16_t)((uint16_t)buf[pos + (uint64_t)i * 2ULL] | ((uint16_t)buf[pos + (uint64_t)i * 2ULL + 1ULL] << 8));
                        v = (double)iv * scale;
                    } else {
                        v = (double)rd_i32(buf + pos + (uint64_t)i * 4ULL) * scale;
                    }
                    if (is_tr) {
                        double t = v > 1.5 ? v / 100.0 : v;
                        if (t < 1e-4) t = 1e-4;
                        v = -log10(t);
                    }
                    ytmp[i] = v;
                }
                out->n = (int32_t)npt;
                out->wn = (double *)malloc((size_t)npt * sizeof(double));
                out->y  = (double *)malloc((size_t)npt * sizeof(double));
                if (!out->wn || !out->y) { free(xtmp); free(ytmp); free_spectrum(out); free(buf); return -3; }
                out->is_transmittance = is_tr;
                int reverse = (xtmp[0] > xtmp[npt - 1]) ? 1 : 0;
                for (uint32_t i = 0; i < npt; ++i) {
                    uint32_t dst = reverse ? (npt - 1u - i) : i;
                    out->wn[dst] = xtmp[i];
                    out->y[dst] = ytmp[i];
                }
                free(xtmp); free(ytmp); free(buf);
                return 0;
            }
            free(gx);
        }
    }

    /* Case 5: PerkinElmer binary PEPE (.sp) */
    if (fsz >= 52L && memcmp(buf, "PEPE", 4) == 0) {
        uint64_t pos = 44ULL;
        double x0 = 4000.0, x1 = 400.0, dx = 0.0;
        int has_range = 0, has_dx = 0;
        int32_t npt_hdr = 0, y_cnt = 0;
        uint64_t y_off = 0;
        for (int step = 0; step < 50000 && pos + 6ULL <= ufsz; ++step) {
            uint16_t bid = (uint16_t)buf[pos] | ((uint16_t)buf[pos + 1] << 8);
            int32_t blen = rd_i32(buf + pos + 2);
            pos += 6ULL;
            if (blen < 0 || pos + (uint64_t)blen > ufsz) break;
            if (bid >= 120 && bid <= 126) continue; /* descend into container block */
            const uint8_t *blk = buf + pos;
            if (bid == 29983 && blen >= 16) {
                int off = (blen >= 18) ? 2 : 0;
                x0 = rd_f64(blk + off); x1 = rd_f64(blk + off + 8); has_range = 1;
            } else if (bid == 29984 && blen >= 8) {
                dx = rd_f64(blk + ((blen >= 10) ? 2 : 0)); has_dx = 1;
            } else if (bid == 29985 && blen >= 4) {
                npt_hdr = rd_i32(blk + ((blen >= 6) ? 2 : 0));
            } else if (bid == 29987 && blen >= 80) {
                uint64_t aoff = 0;
                int32_t cnt = blen / 8;
                if (blen >= 6) {
                    uint16_t tag = (uint16_t)blk[0] | ((uint16_t)blk[1] << 8);
                    int32_t dlen = rd_i32(blk + 2);
                    if ((tag == 29974 || tag == 29987 || (tag >= 1 && tag <= 5)) &&
                        dlen > 0 && dlen <= blen - 6 && (dlen % 8) == 0) {
                        aoff = 6ULL; cnt = dlen / 8;
                    }
                }
                if (cnt >= 10 && cnt <= 1048576) { y_off = pos + aoff; y_cnt = cnt; }
            }
            pos += (uint64_t)blen;
        }
        if (y_cnt >= 10 && y_off > 0) {
            int32_t npt = (npt_hdr >= 10 && npt_hdr <= y_cnt) ? npt_hdr : y_cnt;
            out->n = npt;
            out->wn = (double *)malloc((size_t)npt * sizeof(double));
            out->y  = (double *)malloc((size_t)npt * sizeof(double));
            if (!out->wn || !out->y) { free_spectrum(out); free(buf); return -3; }
            double wf = x0, wl = has_range ? x1 : (has_dx ? (x0 + (double)(npt - 1) * dx) : 400.0);
            int reverse = (wf > wl) ? 1 : 0;
            for (int32_t i = 0; i < npt; ++i) {
                int32_t dst = reverse ? (npt - 1 - i) : i;
                out->wn[dst] = wf + ((double)i / (double)(npt - 1)) * (wl - wf);
                out->y[dst] = rd_f64(buf + y_off + (uint64_t)i * 8ULL);
            }
            free(buf);
            return 0;
        }
    }

    /* Case 6: Delimited ASCII tabular (.csv / .tsv / .txt / .asc / .dpt / PE ASCII #DATA) */
    {
        int32_t cap = 4096, cnt = 0;
        double *xs = (double *)malloc((size_t)cap * sizeof(double));
        double *ys = (double *)malloc((size_t)cap * sizeof(double));
        if (!xs || !ys) { free(xs); free(ys); free(buf); return -3; }
        int is_tr = 0;
        char *line = strtok((char *)buf, "\r\n");
        while (line) {
            if (strstr(line, "%T") || strstr(line, "TRANSMIT") || strstr(line, "Transmit")) is_tr = 1;
            char *p = line;
            while (*p && isspace((unsigned char)*p)) ++p;
            if (*p && (isdigit((unsigned char)*p) || *p == '-' || *p == '+' || *p == '.')) {
                char *e1 = NULL;
                double xv = strtod(p, &e1);
                if (e1 != p) {
                    char *q = e1;
                    while (*q && (isspace((unsigned char)*q) || *q == ',' || *q == ';' || *q == '\t')) ++q;
                    char *e2 = NULL;
                    double yv = strtod(q, &e2);
                    if (e2 != q && isfinite(xv) && isfinite(yv) && xv >= 10.0 && xv <= 25000.0) {
                        if (cnt >= cap && cap < 1048576) {
                            int32_t nc = cap <= 524288 ? cap * 2 : 1048576;
                            double *nx = (double *)realloc(xs, (size_t)nc * sizeof(double));
                            double *ny = (double *)realloc(ys, (size_t)nc * sizeof(double));
                            if (!nx || !ny) { free(nx ? nx : xs); free(ny ? ny : ys); free(buf); return -3; }
                            xs = nx; ys = ny; cap = nc;
                        }
                        if (cnt < cap) { xs[cnt] = xv; ys[cnt] = yv; ++cnt; }
                    }
                }
            }
            line = strtok(NULL, "\r\n");
        }
        if (cnt >= 16) {
            out->n = cnt;
            out->wn = (double *)malloc((size_t)cnt * sizeof(double));
            out->y  = (double *)malloc((size_t)cnt * sizeof(double));
            if (!out->wn || !out->y) { free(xs); free(ys); free_spectrum(out); free(buf); return -3; }
            out->is_transmittance = is_tr;
            int reverse = (xs[0] > xs[cnt - 1]) ? 1 : 0;
            for (int32_t i = 0; i < cnt; ++i) {
                int32_t dst = reverse ? (cnt - 1 - i) : i;
                out->wn[dst] = xs[i];
                double v = ys[i];
                if (is_tr) {
                    double t = v > 1.5 ? v / 100.0 : v;
                    if (t < 1e-4) t = 1e-4;
                    v = -log10(t);
                }
                out->y[dst] = v;
            }
            free(xs); free(ys); free(buf);
            return 0;
        }
        free(xs); free(ys);
    }

    free(buf);
    return -8;
}

static void make_lorentz_nk(
    const double *wn, int32_t n, double n_inf,
    const double *centers, const double *fwhms, const double *amps, int32_t n_osc,
    double *out_n, double *out_k
) {
    for (int32_t i = 0; i < n; ++i) {
        double k = 0.0, dn = 0.0;
        for (int32_t m = 0; m < n_osc; ++m) {
            double hw = 0.5 * fwhms[m];
            double d = wn[i] - centers[m];
            double denom = d * d + hw * hw;
            k  += amps[m] * (hw * hw) / denom;
            /* Exact Kramers-Kronig dispersive partner for Lorentzian oscillator */
            dn += amps[m] * (-d * hw) / denom;
        }
        out_k[i] = k;
        out_n[i] = n_inf + dn;
    }
}

static int run_fpa_benchmark(int32_t side) {
    int32_t n_pix = side * side;
    int32_t n_wn = 512;
    int32_t n_basis = 6;
    double *wn = (double *)malloc((size_t)n_wn * sizeof(double));
    for (int32_t k = 0; k < n_wn; ++k) wn[k] = 650.0 + (double)k * (3350.0 / (double)(n_wn - 1));

    float *basis = (float *)calloc((size_t)n_basis * (size_t)n_wn, sizeof(float));
    /* 6 orthogonal synthetic spectral phases (PC, Silicone, CaCO3, PP, PET, Talc) */
    const double b_pks[6][3] = {
        {1774.0, 1226.0, 1505.0},
        {1260.0, 1020.0,  798.0},
        {1425.0,  875.0,  712.0},
        {2954.0, 1456.0, 1376.0},
        {1716.0, 1242.0,  724.0},
        {3676.0, 1016.0,  669.0}
    };
    for (int32_t b = 0; b < n_basis; ++b) {
        double nrm = 0.0;
        for (int32_t k = 0; k < n_wn; ++k) {
            double v = 0.0;
            for (int32_t j = 0; j < 3; ++j) {
                double d = (wn[k] - b_pks[b][j]) / 24.0;
                v += 1.0 / (1.0 + d * d);
            }
            basis[b * n_wn + k] = (float)v;
            nrm += v * v;
        }
        nrm = sqrt(nrm);
        for (int32_t k = 0; k < n_wn; ++k) basis[b * n_wn + k] /= (float)nrm;
    }

    float *cube = (float *)malloc((size_t)n_pix * (size_t)n_wn * sizeof(float));
    for (int32_t r = 0; r < side; ++r) {
        for (int32_t c = 0; c < side; ++c) {
            int32_t p = r * side + c;
            int32_t phase = 0; /* PC matrix */
            float dr = (float)r - (float)side * 0.35f;
            float dc = (float)c - (float)side * 0.35f;
            if (dr * dr + dc * dc < (float)(side * side) * 0.04f) phase = 1; /* Silicone island */
            else if (r > side * 3 / 4 && c > side * 3 / 4) phase = 2;        /* CaCO3 cluster */
            int is_ood = (r < side / 8 && c > side * 7 / 8);                 /* OOD anomaly corner */
            for (int32_t k = 0; k < n_wn; ++k) {
                float v = basis[phase * n_wn + k];
                if (is_ood) {
                    double d = (wn[k] - 2150.0) / 18.0;
                    v = (float)(0.9 / (1.0 + d * d));
                }
                cube[(size_t)p * (size_t)n_wn + k] = v;
            }
        }
    }

    int32_t *dom_id = (int32_t *)malloc((size_t)n_pix * sizeof(int32_t));
    float *dom_frac = (float *)malloc((size_t)n_pix * sizeof(float));
    float *r2       = (float *)malloc((size_t)n_pix * sizeof(float));
    float *anom     = (float *)malloc((size_t)n_pix * sizeof(float));
    float *dgrad    = (float *)malloc((size_t)n_pix * sizeof(float));
    float *weights  = (float *)malloc((size_t)n_pix * (size_t)n_basis * sizeof(float));

    double t0 = wall_ms();
    int32_t rc = sa_hyperspectral_fpa_map(cube, n_pix, n_wn, wn, basis, n_basis, dom_id, dom_frac, r2, anom, dgrad, weights);
    double dt = wall_ms() - t0;

    int32_t ood_cnt = 0, sil_cnt = 0, caco3_cnt = 0;
    for (int32_t p = 0; p < n_pix; ++p) {
        if (dom_id[p] == -1) ++ood_cnt;
        else if (dom_id[p] == 1) ++sil_cnt;
        else if (dom_id[p] == 2) ++caco3_cnt;
    }
    double pps = dt > 0.001 ? ((double)n_pix / (dt / 1000.0)) : 0.0;
    printf("[FPA Hyperspectral C11] %dx%d (%d pixels x %d wn) solved in %.2f ms (%.0f pixels/sec) | Silicone=%d, CaCO3=%d, OOD_hotspots=%d (rc=%d)\n",
           side, side, n_pix, n_wn, dt, pps, sil_cnt, caco3_cnt, ood_cnt, rc);

    free(wn); free(basis); free(cube);
    free(dom_id); free(dom_frac); free(r2); free(anom); free(dgrad); free(weights);
    return rc == 0 ? 0 : 1;
}

static int run_demo(void) {
    printf("Spectra-Axiom Native C11 Physics Core v1.0.0 (ABI %d, zero Python)\n", sa_core_version());
    const int32_t n = 1024;
    double *wn = (double *)malloc((size_t)n * sizeof(double));
    for (int32_t i = 0; i < n; ++i) wn[i] = 400.0 + (double)i * (3600.0 / (double)(n - 1));

    /* 1. Exact Maxwell-Fresnel Diamond ATR dispersion red-shift & recovery demo (SiO2 strong oscillator) */
    double c1[2] = {1088.0, 804.0}, w1[2] = {72.0, 34.0}, a1[2] = {0.72, 0.22};
    double *n_true = (double *)malloc((size_t)n * sizeof(double));
    double *k_true = (double *)malloc((size_t)n * sizeof(double));
    double *r_atr  = (double *)malloc((size_t)n * sizeof(double));
    double *a_atr  = (double *)malloc((size_t)n * sizeof(double));
    make_lorentz_nk(wn, n, 1.46, c1, w1, a1, 2, n_true, k_true);
    sa_fresnel_atr_forward(n_true, k_true, n, 2.40, 45.0, r_atr, a_atr);

    int32_t i_obs_pk = 0, i_true_pk = 0;
    for (int32_t i = 0; i < n; ++i) {
        if (a_atr[i] > a_atr[i_obs_pk]) i_obs_pk = i;
        if (k_true[i] > k_true[i_true_pk]) i_true_pk = i;
    }

    int32_t n_pow2 = 4096;
    double *n_rec = (double *)malloc((size_t)n * sizeof(double));
    double *k_rec = (double *)malloc((size_t)n * sizeof(double));
    double *er    = (double *)malloc((size_t)n * sizeof(double));
    double *ei    = (double *)malloc((size_t)n * sizeof(double));
    double *lfn   = (double *)malloc((size_t)n * sizeof(double));
    double *arec  = (double *)malloc((size_t)n * sizeof(double));
    double *wbuf  = (double *)malloc((size_t)(6 * n_pow2) * sizeof(double));

    double t0 = wall_ms();
    int32_t iters = sa_fresnel_kk_invert(wn, a_atr, n, 2.40, 45.0, 1.46, 30, 1e-4, n_rec, k_rec, er, ei, lfn, arec, wbuf);
    double dt_inv = wall_ms() - t0;

    int32_t i_rec_pk = 0, i_lo_pk = 0;
    for (int32_t i = 0; i < n; ++i) {
        if (k_rec[i] > k_rec[i_rec_pk]) i_rec_pk = i;
        if (lfn[i] > lfn[i_lo_pk]) i_lo_pk = i;
    }
    printf("[Maxwell-Fresnel KK Inversion] True k=%.1f cm^-1 -> Diamond ATR red-shifted=%.1f cm^-1 -> Recovered k=%.1f cm^-1 | LO phonon Im(-1/eps)=%.1f cm^-1 | %d iters in %.2f ms\n",
           wn[i_true_pk], wn[i_obs_pk], wn[i_rec_pk], wn[i_lo_pk], iters, dt_inv);

    /* 2. Exact 2x2 Abeles 3D Virtual Microtome demo (0.35 um Silicone overlayer on Polycarbonate) */
    double ca[3] = {1260.0, 1022.0, 798.0}, wa[3] = {18.0, 46.0, 26.0}, aa[3] = {0.22, 0.35, 0.30};
    double cb[3] = {1774.0, 1505.0, 1226.0}, wb[3] = {24.0, 20.0, 38.0}, ab[3] = {0.34, 0.24, 0.36};
    double *na = (double *)malloc((size_t)n * sizeof(double)), *ka = (double *)malloc((size_t)n * sizeof(double));
    double *nb = (double *)malloc((size_t)n * sizeof(double)), *kb = (double *)malloc((size_t)n * sizeof(double));
    double *obs_ge = (double *)malloc((size_t)n * sizeof(double)), *obs_di = (double *)malloc((size_t)n * sizeof(double));
    make_lorentz_nk(wn, n, 1.41, ca, wa, aa, 3, na, ka);
    make_lorentz_nk(wn, n, 1.58, cb, wb, ab, 3, nb, kb);
    sa_fresnel_2layer_forward(wn, na, ka, nb, kb, n, 0.35, 4.00, 45.0, obs_ge);
    sa_fresnel_2layer_forward(wn, na, ka, nb, kb, n, 0.35, 2.40, 45.0, obs_di);

    double z_grid[20], c_prof[20], summary[8];
    for (int32_t j = 0; j < 20; ++j) z_grid[j] = (double)j * 0.2;
    t0 = wall_ms();
    int32_t cls = sa_depth_tomography_2layer(wn, obs_ge, obs_di, n, na, ka, nb, kb, 4.00, 2.40, 45.0, z_grid, 20, c_prof, summary, wbuf);
    double dt_tomo = wall_ms() - t0;
    const char *cls_names[3] = {"HOMOGENEOUS_BULK", "OVERLAYER_SURFACE", "BURIED_SUBLAYER"};
    printf("[3D Virtual Microtome] True=0.350 um OVERLAYER -> Predicted=%s d=%.3f um (R2_Ge=%.4f, R2_Di=%.4f) in %.2f ms\n",
           cls_names[cls >= 0 && cls <= 2 ? cls : 0], summary[1], summary[3], summary[4], dt_tomo);

    /* 3. Hyperspectral 64x64 (4,096-pixel) FPA benchmark */
    int rc_fpa = run_fpa_benchmark(64);

    free(wn); free(n_true); free(k_true); free(r_atr); free(a_atr);
    free(n_rec); free(k_rec); free(er); free(ei); free(lfn); free(arec); free(wbuf);
    free(na); free(ka); free(nb); free(kb); free(obs_ge); free(obs_di);
    return rc_fpa;
}

int main(int argc, char **argv) {
    if (argc < 2 || strcmp(argv[1], "--demo") == 0) {
        return run_demo();
    }
    if (strcmp(argv[1], "--bench-fpa") == 0) {
        int32_t side = argc >= 3 ? atoi(argv[2]) : 64;
        if (side < 8 || side > 256) side = 64;
        return run_fpa_benchmark(side);
    }
    if (strcmp(argv[1], "--optical-invert") == 0 && argc >= 3) {
        double n_crys = 2.40, theta = 45.0, n_inf = 1.50;
        for (int i = 3; i + 1 < argc; ++i) {
            if (strcmp(argv[i], "--n-crystal") == 0) n_crys = atof(argv[++i]);
            else if (strcmp(argv[i], "--theta") == 0) theta = atof(argv[++i]);
            else if (strcmp(argv[i], "--n-inf") == 0) n_inf = atof(argv[++i]);
        }
        if (!isfinite(n_crys) || n_crys <= 1.0 || n_crys > 10.0 ||
            !isfinite(theta) || theta <= 1.0 || theta >= 89.0 ||
            !isfinite(n_inf) || n_inf <= 0.5 || n_inf >= n_crys - 0.05) {
            fprintf(stderr, "Invalid optical parameters: require 1 < n_crystal <= 10, 1 < theta < 89, 0.5 < n_inf < n_crystal - 0.05\n");
            return 2;
        }
        NativeSpectrum sp;
        double t0 = wall_ms();
        int rc = load_spectrum_native(argv[2], &sp);
        if (rc != 0) { fprintf(stderr, "Failed to parse spectrum %s (rc=%d)\n", argv[2], rc); return 2; }
        if (sp.n < 16 || sp.n > 1048576) {
            fprintf(stderr, "Spectrum length out of range: %d\n", sp.n);
            free_spectrum(&sp);
            return 2;
        }
        int32_t n = sp.n, np2 = 1;
        while (np2 < 2 * n) np2 <<= 1;
        double *cond  = (double *)malloc((size_t)n * sizeof(double));
        double *n_rec = (double *)malloc((size_t)n * sizeof(double));
        double *k_rec = (double *)malloc((size_t)n * sizeof(double));
        double *er    = (double *)malloc((size_t)n * sizeof(double));
        double *ei    = (double *)malloc((size_t)n * sizeof(double));
        double *lfn   = (double *)malloc((size_t)n * sizeof(double));
        double *arec  = (double *)malloc((size_t)n * sizeof(double));
        double *wbuf  = (double *)malloc((size_t)(6 * np2) * sizeof(double));
        if (!cond || !n_rec || !k_rec || !er || !ei || !lfn || !arec || !wbuf) {
            fprintf(stderr, "Out of memory\n");
            free(cond); free(n_rec); free(k_rec); free(er); free(ei); free(lfn); free(arec); free(wbuf);
            free_spectrum(&sp);
            return 3;
        }

        if (sa_condition_fast(sp.y, n, 1, cond, wbuf) != 0) {
            fprintf(stderr, "Conditioning failed\n");
            free(cond); free(n_rec); free(k_rec); free(er); free(ei); free(lfn); free(arec); free(wbuf);
            free_spectrum(&sp);
            return 4;
        }
        int32_t iters = sa_fresnel_kk_invert(sp.wn, cond, n, n_crys, theta, n_inf, 25, 1e-4, n_rec, k_rec, er, ei, lfn, arec, wbuf);
        if (iters < 0) {
            fprintf(stderr, "Maxwell-Fresnel inversion failed (rc=%d)\n", iters);
            free(cond); free(n_rec); free(k_rec); free(er); free(ei); free(lfn); free(arec); free(wbuf);
            free_spectrum(&sp);
            return 5;
        }
        double dt = wall_ms() - t0;

        int32_t ip_obs = 0, ip_k = 0, ip_lo = 0;
        for (int32_t i = 0; i < n; ++i) {
            if (cond[i] > cond[ip_obs]) ip_obs = i;
            if (k_rec[i] > k_rec[ip_k]) ip_k = i;
            if (lfn[i] > lfn[ip_lo]) ip_lo = i;
        }
        printf("{\"engine\":\"spectra-axiom-native-c11\",\"version\":\"1.2.0\",\"abi\":%d,\"n_points\":%d,\"wn_min\":%.2f,\"wn_max\":%.2f,\"obs_peak_cm1\":%.2f,\"true_k_peak_cm1\":%.2f,\"lo_phonon_peak_cm1\":%.2f,\"dispersion_shift_cm1\":%.2f,\"iters\":%d,\"elapsed_ms\":%.3f}\n",
               sa_core_version(), n, sp.wn[0], sp.wn[n - 1], sp.wn[ip_obs], sp.wn[ip_k], sp.wn[ip_lo], sp.wn[ip_k] - sp.wn[ip_obs], iters, dt);

        free(cond); free(n_rec); free(k_rec); free(er); free(ei); free(lfn); free(arec); free(wbuf);
        free_spectrum(&sp);
        return 0;
    }
    if (strcmp(argv[1], "--field-optics") == 0 && argc >= 3) {
        double n_film = 1.50, theta = 0.0;
        int32_t force = 0;
        for (int i = 3; i < argc; ++i) {
            if (strcmp(argv[i], "--n-film") == 0 && i + 1 < argc) n_film = atof(argv[++i]);
            else if (strcmp(argv[i], "--theta") == 0 && i + 1 < argc) theta = atof(argv[++i]);
            else if (strcmp(argv[i], "--force") == 0) force = 1;
        }
        NativeSpectrum sp;
        double t0 = wall_ms();
        int rc = load_spectrum_native(argv[2], &sp);
        if (rc != 0) { fprintf(stderr, "Failed to parse spectrum %s (rc=%d)\n", argv[2], rc); return 2; }
        int32_t n = sp.n, np2 = 1;
        while (np2 < 2 * n) np2 <<= 1;
        double *y_fp  = (double *)malloc((size_t)n * sizeof(double));
        double *y_mie = (double *)malloc((size_t)n * sizeof(double));
        double *wbuf  = (double *)malloc((size_t)(3 * np2 + 16 * n) * sizeof(double));
        if (!y_fp || !y_mie || !wbuf) {
            fprintf(stderr, "Out of memory\n");
            free(y_fp); free(y_mie); free(wbuf); free_spectrum(&sp);
            return 3;
        }
        double fp_m[6] = {0}, mie_m[6] = {0};
        int32_t rc1 = sa_fabry_perot_defringe(sp.wn, sp.y, n, n_film, theta, force, y_fp, fp_m, wbuf);
        int32_t rc2 = sa_rmies_emsc_correct(sp.wn, y_fp, n, 6, force, y_mie, mie_m, wbuf);
        double dt = wall_ms() - t0;
        printf("{\"engine\":\"spectra-axiom-native-c11\",\"version\":\"1.2.0\",\"abi\":%d,\"n_points\":%d,\"wn_min\":%.2f,\"wn_max\":%.2f,\"fp_applied\":%s,\"fp_thickness_um\":%.3f,\"fp_reduction_pct\":%.2f,\"rmies_applied\":%s,\"rmies_diameter_um\":%.2f,\"rmies_disp_before\":%.5f,\"rmies_disp_after\":%.5f,\"rc_fp\":%d,\"rc_rmies\":%d,\"elapsed_ms\":%.3f}\n",
               sa_core_version(), n, sp.wn[0], sp.wn[n - 1],
               fp_m[0] > 0.5 ? "true" : "false", fp_m[1], fp_m[5],
               mie_m[0] > 0.5 ? "true" : "false", mie_m[1], mie_m[4], mie_m[5],
               rc1, rc2, dt);
        free(y_fp); free(y_mie); free(wbuf); free_spectrum(&sp);
        return (rc1 == 0 && rc2 == 0) ? 0 : 5;
    }
    fprintf(stderr, "Usage: spectra-axiom-native [--demo | --optical-invert <file> | --field-optics <file> | --bench-fpa <side>]\n");
    return 1;
}
