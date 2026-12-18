# Research Findings — Destination III: Trace Contaminant Detection (0.5–2%) on Drifting Material Lots

> **Status:** Pre-benchmark research package (code and harness staged; benchmark **not yet executed**).
> **Scope:** Spectra-Axiom `NORTH_STAR.md` Destination III — detecting 0.5–2% trace contaminants (silicone oil/PDMS, paraffin wax, phthalates, aliphatic esters, mold-release stearates) on polymer matrices exhibiting natural lot-to-lot drift (crystallinity, adsorbed moisture, ±3 wt% mineral filler, ATR contact pressure/tilt, wavenumber shift), given only **$n = 5\text{–}20$ OK reference lots**, running 100% offline on an office CPU (`< 1 s`/spectrum, pure NumPy, no GPU, no large deep learning models) while strictly preserving Popperian self-falsification and abstention.

---

## Executive Summary (English)

1. **Why Simple Subtraction (`A - alpha*B`) Fails:** Scalar subtraction assumes all clean lots are scalar multiples of a single reference `B`. In real industrial ATR-FTIR, natural lot variation (crystallinity ratio shifts, moisture uptake, ±3% filler fluctuation, Harrick $1/\nu$ penetration tilt, and $\pm 1.5\text{ cm}^{-1}$ wavenumber drift) produces multi-dimensional residuals whose amplitude exceeds a 1% contaminant peak. Tight thresholds flood QC with false alarms; raising thresholds to keep FPR $\le 2\%$ blinds the detector to 0.5–2% trace signals.
2. **Selected Architecture — Physics-First 3-Stage Hybrid Detector:** Implemented in pure NumPy + Python stdlib (`three_stage_detector.py`, zero SciPy/PyTorch dependency, C11/WASM-portable) with an explicit Stage 0 Measurement Quality Gate, Stage 1 Weighted Shift-Aware IRLS-EMSC, Stage 2 Bounded Ridge-EPO / Shrinkage Subspace with Out-of-Fold Empirical Bayes local noise $\sigma_{\text{loc}}(\nu)$ and Signal Retention Map $\rho(\nu)$, and Stage 3 Bipolar-Aware Multi-Scale Matched-Filter GLRT.
3. **Hard Mathematical Limit at $n = 5\text{–}20$:** Distribution-free conformal prediction cannot guarantee $\text{FPR} \le 2\%$ when $n \le 20$ because the smallest attainable conformal $p$-value is $1/(n+1) \ge 1/21 = 4.76\% > 2\%$. At small $n$, calibrated FWER control therefore requires a semi-parametric Out-of-Fold framework with finite-sample tail corrections (True Nested Group-LOO + 2-channel FWER budget $\alpha_1 = 0.005$ F-adjusted DD-SIMCA and $\alpha_2 = 0.015$ Studentized-Gumbel GLRT) combined with explicit sample-size regimes and Popperian abstention gates.
4. **Epistemic Caveat on Existing Repository Benchmarks:** The near-perfect validation numbers currently reported in the root `README.md` (e.g., `A_mae = 0.000000` for Maxwell–Fresnel KK, `MAE = 0.00000 µm` for 3D Virtual Microtome, `6/6 = 100.0%` De Novo Top-1, `mean R² = 0.9785` for FPA) were evaluated primarily on **self-generated synthetic data**. On the **247 real industrial spectra**, the current system reaches actionable/usable conclusions (`T3 + T3C + T4`) on only **176/247 (~71.3%)** of spectra (`T4=83, T3=77, T3C=16`). Accordingly, passing the semi-synthetic benchmark in `run_benchmark_suite.py` is a **necessary engineering gate**, not proof of factory readiness; real gravimetric and multi-lot ATR-FTIR data remain mandatory before production sign-off.

---

## 1. Selected Architecture & Rationale (Kiến trúc Lai 3 Tầng và lý do chọn)

We evaluated five envelope families for $n = 5\text{–}20$ OK lots—(a) simple subtraction $A - \alpha B$, (b) convex hull / polytope envelopes, (c) unregularized PCA / legacy `golden_lot.py` v1.2.0, (d) deep autoencoders / foundation embeddings, and (e) a **Physics-First 3-Stage Hybrid Architecture**—and selected **(e)** for four reasons:

1. **Separating optical physics from chemistry saves precious degrees of freedom:** With only $5\text{–}20$ OK lots, spending PCA dimensions on ATR contact pressure, $1/\nu$ penetration tilt, baseline drift, or $\pm 1.5\text{ cm}^{-1}$ wavenumber shift leaves no degrees of freedom for real material drift. **Stage 1 (Weighted Shift-Aware IRLS-EMSC)** removes optical variations explicitly using bounded physical parameters (polynomial degree $\le 2$ full MIR / $\le 1$ fingerprint per Solheim et al. 2022; $|c|/b \le 0.15$; $|\delta| \le 2.0\text{ cm}^{-1}$) and asymmetric Huber IRLS reweighting (extra $0.25\times$ down-weighting on positive spikes $>3\sigma$) so a 0.5–2% trace band cannot bias the baseline and erase itself.
2. **Bounded Ridge-EPO prevents subspace absorption and extrapolation:** In **Stage 2**, centering uses the Weiszfeld spatial median, rank $k \le 3$ is selected via Group-LOO / Procrustes CV with an $N_q$-jump overfitting guard (Kucheryavskiy et al. 2024; Qiu et al. 2023), ridge shrinkage $w_j = \lambda_j/(\lambda_j+\lambda_0)$ softens the rank cutoff, and hard score-box clipping $|\tilde{t}_j| \le \tau_j$ prevents a trace contaminant aligned with a filler direction from extrapolating infinitely. Crucially, Stage 2 preserves the **signed** residual $\mathbf{r}$, estimates an out-of-fold Empirical Bayes local variance map $\sigma_{\text{loc}}(\nu)$ ($\nu_0 = 4.0$), and computes a per-wavenumber **Signal Retention Ratio $\rho(\nu)$** and **local LOD map** so masked windows ($\rho < 0.35$ or $\text{LOD}_{\text{loc}} > 2\%$, e.g., talc Si–O at $1012\text{ cm}^{-1}$) are declared honestly via `LOT_VARIANCE_MASKED`.
3. **Unipolar Beer–Lambert physics vs. bipolar shift artifacts:** In **Stage 3**, a multi-scale whitened Gaussian matched-filter GLRT ($\text{FWHM} \in \{10, 20, 38\}\text{ cm}^{-1}$) boosts SNR on localized 0.5–2% bands, while a **Bipolar Derivative Veto** checks the signed residual around each positive candidate: if a deep adjacent negative trough ($|r_{\min}|/r_+ > 0.55$ within $\pm 1.5\,\text{FWHM}$) sits on a steep matrix shoulder ($\ge Q_{70}$ of $|d\hat{\mu}/d\nu|$), the peak is vetoed as `CRYSTALLINITY_OR_BANDSHIFT_DRIFT` rather than a unipolar contaminant.
4. **Fixes a concrete leakage bug in legacy `golden_lot.py` v1.2.0:** Legacy calibration computed `sigma_loc` across all $n$ residuals before scoring the held-out spectrum's $Z_{\max}$ (non-nested leakage), compressing thresholds and inflating real-world false positives. `three_stage_detector.py` enforces **Group-LOO by `lot_id`** and **True Nested Group-LOO** for $\sigma_{\text{loc}}^{(-g)}$.

---

## 2. Small-Sample Mathematical Limits ($n = 5\text{–}20$), 3 Regimes & Abstention Gates

### 2.1. Fundamental Small-Sample Constraints
- **Conformal impossibility at $n \le 20$:** Any exchangeable, distribution-free conformal calibrator on $n$ OK calibration lots has minimum nonzero $p$-value $p_{\min} = \frac{1}{n+1}$. At $n = 20$, $p_{\min} = 4.76\% > 2\%$; demanding $\text{FPR} \le 2\%$ yields an infinite threshold (zero sensitivity). Pure conformal calibration should only be wrapped around this detector once a site accumulates $n \ge 50$ independent OK lots (Fisch et al. 2022).
- **2-Channel FWER Allocation ($\alpha_1 + \alpha_2 = 0.020$):**
  - **Channel 1 (Global DD-SIMCA $f$, $\alpha_1 = 0.005$):** Robust moments $(q_0, N_q, h_0, N_h)$ on out-of-fold distances with finite-sample $F(N_f, \max(n_{\text{lots}}-k-1, 2))$ tail inflation (capped at $2.2\times$), converging smoothly to $\chi^2(N_f)$ as $n$ grows.
  - **Channel 2 (Local GLRT $Z_{\max}$, $\alpha_2 = 0.015$):** 75% of FWER budget allocated to localized peaks using Studentized-Gumbel $T_{\nu_{\text{eff}}}^{-1}(1 - \alpha_2 / M_{\text{eff}})$ over $M_{\text{eff}} = \sum_{w} L_{\text{valid}}/(1.8 w)$, scaled by $\max(1.0, \operatorname{median}(\text{oof\_z})/Z_{\text{med,theory}})$ with floor $4.8$.

### 2.2. Three Sample-Size Regimes & Popperian Abstention Gates

| Regime / Gate | Trigger Condition | Rank Cap $k$ | Allowed Verdict(s) | Mandatory Behavior |
|---|---|---|---|---|
| **Gate A — Insufficient Lots** | `n_unique_lots < 5` (before or after Stage 0 QC) | `0` (refused) | `ABSTAIN_INSUFFICIENT_LOTS` | Refuse statistical envelope construction; do not invent thresholds. |
| **Gate B — Poisoned Training Pool** | Any training OK spectrum exceeds DD-SIMCA outlier gate $(1-\gamma)^{1/n_{\text{lots}}}$ ($\gamma=0.01$) or $Z_{\text{OOF}} > 1.45\,Z_{\text{limit}}$ | Locked | `ABSTAIN_POISONED_ENVELOPE` | Halt build and list exact suspect `sample_name` / `lot_id` for QC removal. |
| **Gate C — Bad Measurement (Stage 0/1)** | Non-finite values, valid channels $< 65\%$, saturation $> 2\%$ ($> 3.2\text{ AU}$), $\text{SNR}_{\text{raw}} < 25$, or EMSC scale $b \notin [0.30, 3.00]$ | — | `ABSTAIN_BAD_MEASUREMENT` | Reject corrupted/no-contact spectrum; request ATR cleaning or re-clamping. |
| **Regime 2 — Provisional Low-$n$** | `5 <= n_unique_lots <= 11` (passes Gate B) | $k \le 1$ ($n=5\text{–}7$); $k \le 2$ ($n=8\text{–}11$) | `PASS`, `PASS_WITH_MASKED_ZONES`, `INCONCLUSIVE_REVIEW_REQUIRED` (0.85–1.00 of limit), `FAIL_OUT_OF_SPEC` | Emit `PROVISIONAL_LOW_N`; declare non-parametric 2% tail unverified; route gray-zone spectra to QC engineer. |
| **Regime 3 — Calibrated Envelope** | `12 <= n_unique_lots <= 20` (passes Gate B) | $k \le 3$ (Group-LOO/PCV + $N_q$-jump guard) | `PASS`, `PASS_WITH_MASKED_ZONES`, `WARNING`, `FAIL_OUT_OF_SPEC` | Target $\text{FPR} \le 2\%$; always emit `LOT_VARIANCE_MASKED` where $\rho < 0.35$ or $\text{LOD}_{\text{loc}} > 2\%$ and `BLIND_ZONE_PRESENT` for diamond/$\text{CO}_2$ optical blind zones. |

---

## 3. Three Critical Items Requiring Real Data Before Finalization (3 việc cần dữ liệu thật mới chốt được)

1. **Converting peak-area / absorbance-equivalent % to true mass fraction (`wt%`):** Relative IR absorptivities vary by $2\text{–}5\times$ across contaminants (strong PDMS Si–O dipoles vs. weak aliphatic paraffin C–H), and ATR only probes the top $1\text{–}3\,\mu\text{m}$ where silicone oils and mold-release agents often surface-bloom. Gravimetric spiked standards ($0.5\%, 1.0\%, 2.0\%\text{ wt}$) on real polymers are required to convert absorbance-equivalent LOD into certified `wt%` LOD.
2. **True tail distribution of real factory lot-to-lot drift:** Semi-synthetic drift assumes bounded uniform/Gaussian variations. Real factory lots can exhibit heavy tails, multi-supplier bimodality, humidity seasonality, or cross-instrument variance. Validating the finite-sample $F$-scale and Rice correlation factor $c_0 = 1.8$ for true $\text{FPR} \le 2\%$ requires $\ge 100\text{–}300$ independent real OK production spectra.
3. **Closely adjacent contaminant–matrix peaks (specifically PDMS $\text{Si–CH}_3$ at $1260\text{ cm}^{-1}$ vs. PA6 crystalline band at $1262\text{ cm}^{-1}$):** When a real trace peak lands right on the steep flank of a drifting crystalline host band (or when plasticizers/moisture induce hydrogen-bond band shifts in PA6 Amide I/II), real spiked spectra are required to verify that the Bipolar Derivative Veto (`bipolar_veto_ratio = 0.55`, `Q70` host slope) does not suppress genuine trace detections or require a narrower veto window.

*(Additional real-data items documented in `spec_and_review_vi.md` Section 7: colored noise/interference fringes across spectrometers, systematic contamination affecting $>25\text{–}30\%$ of the initial OK pool, and concrete OPUS/CSV schema wiring in `load_real_csv_base_spectra`.)*

---

## 4. Two Open Questions for the Repo Owner (2 câu hỏi còn mở cho chủ repo)

1. **Definition of the 0.5–2% detection target:** In factory acceptance specs for Destination III, is **"0.5–2% trace contaminant"** defined strictly by **gravimetric mass fraction (`wt%`)** or by **spectral absorbance / peak-area equivalent**? (If `wt%`, low-absorptivity aliphatic waxes at 0.5 wt% on polyolefins may be physically below ATR noise floor, whereas silicone/phthalate at 0.5 wt% remain readily detectable—knowing the exact business definition sets per-contaminant LOD expectations.)
2. **Acceptable `INCONCLUSIVE_REVIEW_REQUIRED` rate when $n = 5\text{–}11$:** In Regime 2 (`PROVISIONAL_LOW_N`), spectra landing in the $0.85\text{–}1.00$ threshold gray zone are routed to `INCONCLUSIVE_REVIEW_REQUIRED` rather than forced into `PASS`/`FAIL`. What maximum inconclusive rate (e.g., $\le 5\%$, $\le 10\%$, or $\le 15\%$ of incoming lots) is operationally tolerable for QC engineers while waiting to accumulate $\ge 12$ OK lots?

---

## 5. Epistemic Reality Check vs. Root `README.md`

For scientific transparency (`NORTH_STAR.md` Part 1 & Part 4), any downstream agent or reviewer reading this repository must note:

- **Synthetic vs. Real Gap in `README.md`:** Several headline zero-error metrics in `README.md` (`A_mae = 0.000000` and `0.00 cm⁻¹` shift error on Diamond/Ge Maxwell–Fresnel KK; `MAE = 0.00000 µm` and `R² = 1.00000` on 3D Dual-Crystal Microtome; `6/6 = 100.0%` De Novo Top-1; `mean R² = 0.9785` on FPA `64×64`) were measured on **self-generated synthetic data**.
- **Actual Real-Corpus Coverage (`247` Industrial Spectra):** As documented in the `README.md` regression table, on the **247 real industrial spectra**, the current system reaches usable/actionable conclusions (`T3 + T3C + T4`) on **176/247 (~71.3%)** of spectra (`T4 = 83`, `T3 = 77`, `T3C = 16`).
- **Implication for Destination III:** Do **not** equate passing the semi-synthetic suite (`run_benchmark_suite.py`) with production certification. Treat the semi-synthetic benchmark strictly as a reproducible **Stage-1 falsification & ablation filter** before testing on real factory/public ATR-FTIR data.

---

## 6. Recommended Literature to Add to the Project (5 Works with DOIs)

From the 9 works evaluated in `spec_and_review_vi.md` (Section 5), these **5 peer-reviewed / top-venue works** are recommended for inclusion in the project literature:

1. **Solheim, J. H., Zimmermann, B., Tafintseva, V., Dzurendová, S., Shapaval, V., & Köhler, A. (2022).** *The Use of Constituent Spectra and Weighting in Extended Multiplicative Signal Correction in Infrared Spectroscopy*. *Molecules*, 27(6), 1900. — DOI: `10.3390/molecules27061900` *(Core basis for Stage 1 EMSC polynomial degree caps and spectral weighting).*
2. **Kucheryavskiy, S., Rodionova, O., & Pomerantsev, A. (2024).** *A comprehensive tutorial on Data-Driven SIMCA: Theory and implementation in web*. *Journal of Chemometrics*. — DOI: `10.1002/cem.3556` *(Core basis for Stage 2 & Channel 1 DD-SIMCA $(q_0, N_q, h_0, N_h, f)$, training-pool outlier gate $(1-\gamma)^{1/I}$, $N_q$-jump overfitting check, and small-sample PCV).*
3. **Gabel, M., Gnegel, G., Kessler, W., Sacré, P.-Y., & Heide, L. (2023).** *Verification of the active pharmaceutical ingredient in tablets using a low-cost near-infrared spectrometer*. *Talanta Open*. — DOI: `10.1016/j.talo.2023.100270` *(Empirical validation of DD-SIMCA + PCV stability at $\alpha = 0.01$ on low-cost spectrometers with small sample sizes).*
4. **Qiu, S., Liu, Z., Zhang, X., Liu, C., Wang, Y., Wang, Z., Liu, S., Liu, Y., & Gong, J. (2023).** *Moisture insensitive analysis of polyester/viscose waste textiles using Near-Infrared spectroscopy and Orthogonalization of external parameters algorithm*. *Journal of Industrial Textiles*. — DOI: `10.1177/15280837231187671` *(Closest industrial polymer EPO reference: $n_{\text{pc}} = 2\text{–}3$ components and candid discussion of unmodeled surface-coating limits).*
5. **Fisch, A., Schuster, T., Jaakkola, T., & Barzilay, R. (2022).** *Conformal Prediction Sets with Limited False Positives*. *International Conference on Machine Learning (ICML 2022)*. — DOI: `10.48550/arxiv.2202.07650` *(Theoretical link between strict false-positive control and abstention, plus the distribution-free conformal upgrade path once $n \ge 50$).*

*(Optional secondary soil-VNIR references: Wijewardane et al. 2016, DOI `10.1016/j.geoderma.2015.12.014`; Veum et al. 2018, DOI `10.3390/s18113869`. Not recommended: Lintvedt 2019 thesis; Mossina & Friedrich 2025 image-segmentation preprint.)*

---

## 7. Files in `research/golden_lot_trace/`

- `three_stage_detector.py` — Pure-NumPy reference implementation of Stages 0–3, exact special functions, Nested Group-LOO calibration, 3 regimes, and JSON serialization.
- `synthetic_benchmark_data.py` — Physics-grounded semi-synthetic ATR-FTIR generator (5 matrices, 5 contaminants + blind-zone nitrile, multi-source lot drift, 3 measurement corruptions, real-CSV loader hook).
- `run_benchmark_suite.py` — End-to-end 3-tier benchmark comparing `Proposed_3Stage` vs. `Baseline1_Prod_A_minus_alphaB` and `Baseline2_FairIsoFPR_A_minus_alphaB`, plus Go/No-Go evaluator.
- `spec_and_review_vi.md` — Full Vietnamese technical specification, pseudocode, parameter justification table, and 9-work literature review.
- `FINDINGS.md` — This research summary.
- `AGENT_TESTING.md` — Step-by-step execution and verification runbook for the downstream coding/testing agent.
