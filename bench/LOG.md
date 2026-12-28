# Spectra-Axiom v5/quant — Experiment Log (`bench/arena.py quant`)

Branch: `v5/quant` (branched from `origin/bench/locked-arena` @ `dd2a21c`)
Dataset: Eigenvector `corn.mat` (`m5spec`, 80 NIR spectra, 1100–2498 nm / 4003.2–9090.9 cm^-1, fixed 57 train / 23 held-out test split; 4 targets: moisture, oil, protein, starch).
Strict No-Leakage Discipline: ALL preprocessing and regularization decisions are chosen strictly inside `calibrate_quantitative_assay` via internal cross-validation on `X_train` (`X[:57]`) alone. `bench/arena.py`, `bench/read_truth.json`, and all existing tests remain untouched.
Gate: Every ratio to PLS `<= 1.05` across all 4 targets + full `pytest` green.

---

## Round 0 — Baseline (`dd2a21c`)

- **Command:** `ARENA_CACHE=/tmp/arena_cache_quant python3 bench/arena.py quant`
- **Held-out Arena Results (`X[57:]`, RMSEP wt%):**
  - `corn moisture`: `0.284` vs PLS bar `0.015` (**ratio `19.21`**)
  - `corn oil`: `0.132` vs PLS bar `0.070` (**ratio `1.89`**)
  - `corn protein`: `0.201` vs PLS bar `0.156` (**ratio `1.29`**)
  - `corn starch`: `0.341` vs PLS bar `0.318` (**ratio `1.07`**)
- **Internal Training LOO-CV (`X[:57]`):**
  - `moisture`: LOO-RMSEP `0.1630`, R2 `0.7741`, selected `alpha=1e-5` (worst residuals: #11 `-0.4713`, #31 `+0.4221`, #24 `+0.3310`, #46 `-0.3224`, #56 `-0.2764`, #41 `+0.2707`, #47 `+0.2414`, #4 `+0.2352`, #55 `-0.2319`, #51 `-0.2260`)
  - `oil`: LOO-RMSEP `0.0672`, R2 `0.8336`, selected `alpha=1e-5` (worst residuals: #56 `-0.2061`, #14 `+0.1687`, #49 `+0.1252`, #11 `-0.1247`, #15 `+0.1195`, #19 `-0.0948`, #4 `+0.0945`, #17 `-0.0874`, #55 `-0.0832`, #3 `-0.0816`)
  - `protein`: LOO-RMSEP `0.1624`, R2 `0.8881`, selected `alpha=1e-5` (worst residuals: #13 `-0.5530`, #10 `+0.4077`, #24 `+0.3310`, #12 `+0.3130`, #35 `-0.2480`, #48 `+0.2396`, #46 `-0.2346`, #8 `+0.2261`, #20 `+0.2085`, #55 `-0.2075`)
  - `starch`: LOO-RMSEP `0.3228`, R2 `0.8455`, selected `alpha=1e-5` (worst residuals: #24 `-1.1307`, #35 `+0.7626`, #46 `+0.6880`, #10 `+0.6343`, #29 `-0.5466`, #12 `-0.5132`, #27 `+0.4973`, #7 `+0.4659`, #8 `-0.4072`, #18 `-0.4039`)
- **Root-Cause Diagnosis (strictly from `X[:57]`):**
  1. `condition_spectrum` treats pure NIR (`4003–9091 cm^-1`) as Mid-IR: upsamples 700 native points to 2544 points (`2.0 cm^-1`) and subtracts `arpls_baseline` (`baseline` up to `0.561` out of `0.731` absorbance — removing ~77% of the broad NIR overtone/combination signal and nonlinearly warping the broad water O-H bands).
  2. `_resample_roi` clips `corrected` at `0.0` (zeroing 27.6% of points), forces L2 normalization (distorting Beer-Lambert intensity proportionality), and interpolates onto 600 uniform `cm^-1` points (undersampling the rich `4000–5200 cm^-1` combination-band region by 2.6x relative to the native `3.2 cm^-1` spacing).
  3. `spectral_ridge` sweeps fixed `alphas = [1e-5, ..., 10.0]` and hits the `1e-5` lower floor on all 4 targets because centered L2-normalized Gram eigenvalues drop below `1e-5` past component ~10.
- **Status:** BASELINE.

---

## Round 1 — Pure NIR Preservation in `condition_spectrum` + Scale-Invariant SVD LOO Ridge (`{raw_abs, corrected_l2}`) [FAILED / DISCARDED]

- **Hypothesis:** Preserving pure NIR (`wn[0] >= 3500`, `wn[-1] > 4200`) without Mid-IR arPLS subtraction or 2 cm^-1 upsampling, preserving the native ROI wavenumber grid, and replacing fixed `[1e-5..10]` Ridge with scale-invariant analytical SVD LOO-CV (`lam_rel in logspace(-11, 1, 49)`) competing over `("raw_abs", "corrected_l2")` will eliminate the `19.21x` moisture blowup.
- **Pre-run Prediction:** Based on nested 10-fold CV strictly inside `X[:57]`, moisture ratio should drop from `19.21x` to `< 1.0x`, and oil/protein/starch to `~0.6–0.9x`.
- **Command:** `ARENA_CACHE=/tmp/arena_cache_quant python3 bench/arena.py quant`
- **Held-out Arena Results (`X[57:]`, RMSEP wt%):**
  - `corn moisture`: `0.291` vs PLS bar `0.015` (**ratio `19.69`**)
  - `corn oil`: `0.109` vs PLS bar `0.070` (**ratio `1.56`**)
  - `corn protein`: `0.227` vs PLS bar `0.156` (**ratio `1.45`**)
  - `corn starch`: `0.286` vs PLS bar `0.318` (**ratio `0.90`**)
- **Internal Training LOO-CV (`X[:57]`):**
  - `moisture`: `prep=corrected_l2`, `alpha=6.43e-14`, **FAKE LOO-RMSEP `0.0001`**, R2 `1.00000`
  - `oil`: `prep=corrected_l2`, `alpha=6.43e-14`, **FAKE LOO-RMSEP `0.0000`**, R2 `1.00000`
  - `protein`: `prep=corrected_l2`, `alpha=6.43e-14`, **FAKE LOO-RMSEP `0.0000`**, R2 `1.00000`
  - `starch`: `prep=corrected_l2`, `alpha=6.43e-14`, **FAKE LOO-RMSEP `0.0000`**, R2 `1.00000`
- **Failure Diagnosis:** `np.linalg.svd(Xc, full_matrices=False)` on mean-centered `Xc` (`n=57 < p=700`) returns `n=57` singular triplets whose 57th column is the constant vector `1/sqrt(n)` with singular value `s[56] ~ 1e-16`. In the cancellation-free hat-matrix complement `1 - H_ii`, keeping that zero singular value added a spurious `1.0 * (1/n)` term to `one_minus_h` even as `alpha -> 0`, artificially dividing tiny residuals by `1/57` instead of the true `1 - H_ii ~ 1e-8` and selecting severely overfitted `corrected_l2` at `alpha = 6.43e-14`.
- **Decision:** **DISCARD** buggy SVD rank handling; fix exact rank truncation (`rank <= min(n-1, p)` and `s > 1e-14 * s[0]`) and assert machine-precision parity against an explicit leave-one-out loop.

---

## Round 2 — Truncated-Rank Exact Analytical SVD LOO Ridge (`{raw_abs, corrected_l2}`) [KEPT — INTERMEDIATE]

- **Hypothesis:** Truncating `np.linalg.svd(Xc, full_matrices=False)` strictly to the non-constant rank subspace (`< min(n-1, p)` and `s > 1e-14 * s[0]`) restores exact analytical LOO-CV parity (`< 1e-12` max error vs explicit LOO), allowing internal LOO-CV to select true optimal regularization and `raw_abs` on NIR spectra.
- **Pre-run Prediction:** Exact LOO parity (`< 1e-12`), moisture ratio `< 0.9x`, oil/starch `< 0.9x`, protein near `~0.8–1.1x`.
- **Command:** `ARENA_CACHE=/tmp/arena_cache_quant python3 bench/arena.py quant`
- **Verification:** Exact SVD LOO parity vs explicit LOO loop: `max_diff = 1.42e-14` (`n=57`), `max_diff = 1.78e-15` (`n=5`).
- **Held-out Arena Results (`X[57:]`, RMSEP wt%):**
  - `corn moisture`: `0.011` vs PLS bar `0.015` (**ratio `0.74`**)
  - `corn oil`: `0.041` vs PLS bar `0.070` (**ratio `0.59`**)
  - `corn protein`: `0.167` vs PLS bar `0.156` (**ratio `1.07`**) — **just above `1.05` gate**
  - `corn starch`: `0.194` vs PLS bar `0.318` (**ratio `0.61`**)
- **Internal Training LOO-CV (`X[:57]`):**
  - `moisture`: `prep=raw_abs`, `alpha=2.89e-7`, LOO-RMSEP `0.0074`, R2 `0.99954` (worst residuals: #45 `+0.0199`, #28 `+0.0168`, #39 `-0.0157`, #27 `-0.0147`, #56 `+0.0141`, #17 `+0.0132`, #38 `-0.0118`, #23 `+0.0114`, #48 `-0.0104`, #14 `+0.0103`)
  - `oil`: `prep=raw_abs`, `alpha=5.14e-10`, LOO-RMSEP `0.0299`, R2 `0.96710` (worst residuals: #33 `+0.0786`, #56 `-0.0779`, #26 `-0.0764`, #55 `+0.0590`, #48 `+0.0509`, #1 `+0.0476`, #54 `+0.0444`, #11 `+0.0443`, #0 `-0.0417`, #3 `-0.0369`)
  - `protein`: `prep=raw_abs`, `alpha=5.14e-10`, LOO-RMSEP `0.0684`, R2 `0.98014` (worst residuals: #12 `+0.2459`, #13 `-0.2060`, #47 `-0.1427`, #27 `-0.1408`, #29 `-0.1196`, #6 `-0.0955`, #0 `+0.0953`, #40 `-0.0940`, #48 `+0.0873`, #11 `+0.0749`)
  - `starch`: `prep=raw_abs`, `alpha=5.14e-10`, LOO-RMSEP `0.1122`, R2 `0.98133` (worst residuals: #55 `+0.2666`, #10 `+0.2523`, #56 `-0.2446`, #44 `-0.2293`, #18 `-0.1903`, #29 `-0.1813`, #34 `+0.1692`, #4 `-0.1666`, #28 `+0.1573`, #46 `+0.1562`)
- **Residual Diagnosis (strictly from `X[:57]`):** On oil, protein, and starch, diffuse-reflectance baseline offset/slope across corn kernels masks weak overlapping C-H, N-H, and C-O combination/overtone bands, forcing raw-absorbance Ridge to tiny `alpha=5.14e-10` with large protein CV residuals (#12 `+0.2459`, #13 `-0.2060`).
- **Decision:** **KEEP** as foundation; proceed to Round 3 to address additive/multiplicative scatter and overlapping shoulders with standard chemometric preprocessing.

---

## Round 3 — Chemometric Preprocessing Competition (`{raw_abs, sg1_abs, snv_abs, corrected_l2}`) via Internal LOO-CV [KEPT]

- **Hypothesis:** Adding Savitzky-Golay 1st derivative (`sg1_abs`, polyorder=2, adaptive odd window up to 11 pts) and Standard Normal Variate (`snv_abs`) to the internal LOO-CV candidate pool inside `calibrate_quantitative_assay(..., method="spectral_ridge")` will analytically eliminate linear baseline tilt and resolve overlapping N-H/C-H/C-O combination bands on oil, protein, and starch while preserving `raw_abs` for broad moisture O-H bands and `corrected_l2`/`snv_abs` for variable-thickness Mid-IR spectra.
- **Pre-run Prediction:** Strictly internal nested 10-fold CV inside `X[:57]` predicts `protein` error dropping ~20% (`0.0792 -> 0.0631`), `oil` ~40% (`0.0322 -> 0.0194`), `starch` ~30% (`0.1206 -> 0.0848`), and `moisture` staying at `0.0081` (`raw_abs`), bringing all 4 held-out ratios well below `1.05`.
- **Command:** `ARENA_CACHE=/tmp/arena_cache_quant python3 bench/arena.py quant`
- **Held-out Arena Results (`X[57:]`, RMSEP wt%):**
  - `corn moisture`: `0.011` vs PLS bar `0.015` (**ratio `0.74`**)
  - `corn oil`: `0.022` vs PLS bar `0.070` (**ratio `0.32`**)
  - `corn protein`: `0.109` vs PLS bar `0.156` (**ratio `0.70`**)
  - `corn starch`: `0.165` vs PLS bar `0.318` (**ratio `0.52`**)
- **Internal Training LOO-CV (`X[:57]`):**
  - `moisture`: `prep=raw_abs`, `alpha=2.89e-7`, LOO-RMSEP `0.0074`, R2 `0.99954` (worst residuals: #45 `+0.0199`, #28 `+0.0168`, #39 `-0.0157`, #27 `-0.0147`, #56 `+0.0141`, #17 `+0.0132`, #38 `-0.0118`, #23 `+0.0114`, #48 `-0.0104`, #14 `+0.0103`)
  - `oil`: `prep=sg1_abs`, `alpha=1.47e-14`, LOO-RMSEP `0.0180`, R2 `0.98800` (worst residuals: #55 `+0.0507`, #26 `-0.0493`, #33 `+0.0436`, #56 `-0.0410`, #1 `+0.0337`, #10 `-0.0272`, #3 `-0.0228`, #18 `-0.0227`, #34 `+0.0217`, #0 `-0.0214`)
  - `protein`: `prep=sg1_abs`, `alpha=1.47e-14`, LOO-RMSEP `0.0576`, R2 `0.98591` (worst residuals: #12 `+0.2045`, #27 `-0.1830`, #13 `-0.1498`, #6 `-0.1102`, #47 `-0.0900`, #29 `-0.0812`, #52 `-0.0752`, #1 `-0.0727`, #41 `+0.0707`, #20 `+0.0702`)
  - `starch`: `prep=sg1_abs`, `alpha=1.47e-14`, LOO-RMSEP `0.0790`, R2 `0.99075` (worst residuals: #14 `-0.1844`, #34 `+0.1780`, #44 `-0.1563`, #56 `-0.1463`, #54 `+0.1410`, #29 `-0.1323`, #33 `-0.1144`, #51 `-0.1131`, #5 `+0.1118`, #24 `-0.1081`)
- **Cross-Instrument & Mid-IR Generality Check (unseen spectrometers & synthetic Mid-IR):**
  - `mp6spec` (unseen NIR instrument): ratios `0.95` (moisture), `0.95` (oil), `0.90` (protein), `0.96` (starch).
  - `mp5spec` (unseen NIR instrument): ratios `1.10` (moisture), `1.11` (oil), `0.89` (protein), `0.90` (starch).
  - Synthetic Mid-IR EVA (N=8, curved quadratic baseline + 0.6x–1.6x variable film thickness + noise): auto-selected `snv_abs`, LOO-RMSEP `0.950 wt%`, test RMSEP `1.329 wt%`, certified 5/5 in-domain samples, refused OOD PDMS and 80 wt% extrapolation, and preserved legacy JSON backward compatibility.
- **Decision:** **KEEP**. All 4 arena quant targets pass `<= 1.05` (max ratio `0.74`), strictly via zero-leakage internal CV.
