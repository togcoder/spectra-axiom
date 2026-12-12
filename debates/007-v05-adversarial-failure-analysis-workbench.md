# Debate #007 — `v0.5.0`: Proactive Adversarial Failure-Analysis Lab & Cross-Crystal Workbench

**Date:** 2026-12-12  
**Status:** Verified & Released (`v0.5.0`)  
**Scope:** Proactive interception of real-world FTIR failure modes + 4-Tab Offline Failure-Analysis Workbench (Single-Sample Adversarial Forensics, Shift-Aware Non-Negative Glue Subtraction, Deep `A vs B` / `Ge vs Di` Comparator, and 100% Offline Company Folder Matcher).

---

## 1. Problem Statement: Moving From Passive Identification to Proactive Failure Interception

A real failure-analysis QC laboratory rarely receives pristine, single-component polymer pellets. In daily loudspeaker failure analysis, engineers face five direct operational bottlenecks **plus** six silent spectroscopic traps that routinely cause commercial library search (HQI) engines to produce confident, wrong answers:

### Five Direct Shop-Floor Scenarios
1. **Comparing 1 adhesive/material against company internal standards** without buying commercial libraries or uploading proprietary files to the cloud.
2. **Heavily noisy spectra** from thin stains, low-scan runs, or poorly pressed hard samples.
3. **Contaminant buried inside known company glue (`A = Matrix B + Trace Contaminant R`)**, where the engineer has the pure glue `B` and needs to strip `B` cleanly and identify `R`.
4. **Ultra-small micro-particles (`< 50 µm`, peak absorbance `< 0.05`)** plagued by Mie baseline curvature, low SNR, and atmospheric water-vapor spikes.
5. **Cross-crystal optics (`Diamond ATR` vs `Germanium ATR` vs `ZnSe ATR` vs `Micro-FTIR MCT` vs `Transmission`)**, including Diamond's `1900–2235 cm⁻¹` two-phonon blind zone, Harrick penetration depth $d_p(\nu) \propto 1/\nu$, and dual-crystal depth profiling (`Ge ~0.65 µm` surface vs `Di ~2.0 µm` bulk).

### Six Proactive Adversarial Traps Intercepted Automatically in `v0.5.0`
| # | Silent Shop-Floor Trap | Failure Mode in Standard FTIR Software | Proactive `v0.5.0` Interceptor |
|---|---|---|---|
| **T1** | **Un-resampled Detector Noise & Correlated Smoothing Bias** | Linear resampling & Savitzky–Golay smoothing artificially collapse 1st-diff MAD $\sigma$, turning noise bumps into false peaks or hallucinated Level 3 IDs. | Computes true `raw_snr` on native `raw_absorbance`; applies peak-preserving SG denoising (`polyorder=3`) when `raw_snr < 28` while enforcing theoretical correlated-noise floor `max(sigma_after, 0.55*pre_sigma, 0.50*raw_sig)`; hard-locks `LEVEL_3` and clears `components=[]` when `raw_snr < 10`. |
| **T2** | **Atmospheric Water-Vapor Rovibrational Comb** | Sharp `H₂O(g)` rotational spikes (`1380–1880` & `3550–3920 cm⁻¹`) corrupt weak micro-samples and trigger false mineral `O–H` peaks. | Detects rovibrational spike combs (`>= 10` spikes or `>= 6` with high-frequency energy), applies localized comb suppression, and guards mineral `O–H` detectors against residual vapor spikes. |
| **T3** | **Dirty ATR Crystal Background (Negative Ghost Peaks)** | Residual silicone, IPA, or oil on the crystal during background scan creates inverted negative peaks that `arPLS` baseline quietly pulls downward and hides. | Anchors a stiff 5th-percentile linear baseline + chemically empty quiet floor (`2500–2750` & `3750–3950 cm⁻¹`) to catch genuine negative ghost peaks without false positives on inter-peak fingerprint valleys, outputting plain-Vietnamese chemical diagnosis of the background residue. |
| **T4** | **Kramers–Kronig / Carbon-Black Anomalous Dispersion** | High-refractive-index black rubber, carbon tape, or TiO₂/ZnO coatings on Diamond ATR ($n_1=2.40$) exhibit derivative-like dispersive flanks and rising low-$\nu$ baseline tilt. | Detects high-wavenumber negative dispersive flanks relative to quiet floor and low-$\nu$ carbon-black tilt (`tilt < -0.13` on weak bands), proactively recommending switching to **Germanium ATR ($n_1=4.00$)**. |
| **T5** | **IR-Inactive Metals / Pure Carbon / No-Contact Scans** | Aluminum/copper flakes, pure soot, or unpressed ATR runs yield flat spectra (`peak < 0.012`), which HQI library search still forces onto a random polymer match. | Triggers hard `IR_INACTIVE_SUSPECT` gate (`components=[]`, `level3_material=None`), blocks polymer hallucination, and directs the operator to check ATR contact or switch to **SEM-EDS / XRF**. |
| **T6** | **0.96–0.99 Cosine "Batch Drift" Trap** | Two adhesive lots or aged vs virgin plastics score `0.96+` cosine similarity while differing critically in SGA cure conversion, paraffin wax bloom, carbonyl aging, or PET crystallinity. | Combines shift-elastic `0.45·Cosine + 0.40·1st-Deriv + 0.15·Fingerprint` with a Delta Process & Microstructure Drift Audit (`BATCH_DRIFT_WARNING`) and chemical annotation of top `+A` / `+B` diverging peaks. |

---

## 2. Architecture & Module Changes (`v0.5.0`)

- **`src/spectra_axiom/opus_io.py`:** Added `OPTICAL_MODALITIES` (`diamond_atr`, `ge_atr`, `znse_atr`, `micro_mct`, `transmission`), `estimate_raw_snr`, `detect_water_vapor_comb`, `suppress_water_vapor_comb`, `snr_adaptive_denoise` (with correlated-noise floor preservation), `convert_atr_to_transmission_equiv` ($d_p(\nu) \propto 1/\nu$ Harrick optical normalization), and adaptive Mie baseline stiffness (`arpls_lam = 2e4` for `micro_mode` or strong baseline tilt). Only crystals with `has_diamond_blind_zone=True` mask `1900–2235 cm⁻¹`; `ge_atr` fully unlocks `C≡N` (`2237 cm⁻¹`) and `N=C=O` (`2270 cm⁻¹`).
- **`src/spectra_axiom/forensics.py`:** Added proactive adversarial fields (`raw_snr`, `low_snr_unreliable`, `denoised_applied`, `water_vapor_interference`, `water_vapor_suppressed`, `negative_ghost_peaks_cm1`, `negative_ghost_diagnosis_vi`, `dispersive_distortion`, `ir_inactive_suspect`, `recommended_crystal`), 5-point rolling median noise-immune negative artifact detection, 5th-percentile stiff linear baseline + quiet-floor ghost & KK dispersion detectors, and Vietnamese hardware/crystal guidance.
- **`src/spectra_axiom/unmix.py`:** Enforced hard Stage 4B anti-hallucination abstention for `ir_inactive_suspect` and `low_snr_unreliable`, clearing `components=[]` and `l2_families=[]` so zero fabricated polymer weights leak into downstream reports.
- **`src/spectra_axiom/lab_tools.py` (NEW):**
  - `subtract_reference_spectrum(A, B, alpha=None)`: shift-aware ($\delta \in [-6, +6]\text{ cm}^{-1}$) non-negative subtraction with $16\times$ asymmetric negative-dip penalty, manual slider `α` override, Harrick cross-modality normalization, over-subtraction diagnostics, and first-class `Spectrum` residual output feeding directly into `analyze_spectrum_full(R)`.
  - `compare_spectra(A, B)`: hybrid `0.45·Cosine + 0.40·1st-Deriv + 0.15·Fingerprint` score, top `+A`/`+B` diverging peaks with plain-Vietnamese chemical annotations, Delta Process/Microstructure Drift Audit, and automatic `DUAL_CRYSTAL_DEPTH_PROFILE` mode when comparing `ge_atr` vs `diamond_atr`.
  - `search_local_folder(query, folder_path, top_k=8)`: 100% offline local folder matcher for `.0/.1/.2/.jdx` files with mtime-keyed in-RAM spectrum cache.
- **`src/spectra_axiom/cli.py` & `src/spectra_axiom/gui_app.py`:** Upgraded CLI (`--modality ge_atr|znse_atr|...`, `--micro-mode`, `--subtract`, `--alpha`, `--compare`, `--search-dir`) and built the 4-Tab Offline Windows 11 Green App (`v0.5 Failure-Analysis Lab`) with `/api/subtract`, `/api/compare`, and `/api/search_folder`.

---

## 3. Verification Results (Unit Torture Suite + Full `n = 247` Industrial Benchmark)

### A. Unit & Adversarial Torture Suite (`tests/test_stage1_and_l1.py`)
- **`16/16` tests passed in `10.32 s`** (`PYTHONPATH=src pytest -q`), including:
  - `Ge ATR` unlocking `2237 cm⁻¹ C≡N` (`MASKED_UNOBSERVABLE` on Diamond → `PRESENT` on Ge) and Harrick $1/\nu$ scaling.
  - Moderate noise (`SNR ~ 20`, `raw_snr = 23.8`): auto-denoised cleanly, `negative_artifact = False`, recovered `100% Polypropylene (PP)` with zero false corruption.
  - Extreme noise (`SNR ~ 6`, `raw_snr = 7.0`): hard-locked `LOW_SNR_UNRELIABLE`, `level3_material = None`, `components = []`.
  - Flat IR-inactive metal/no-contact (`peak = 0.0022`): `IR_INACTIVE_SUSPECT`, `components = []`, recommended `SEM-EDS / XRF`.
  - Synthetic dirty ATR negative Silicone ghost (`1020 cm⁻¹`): flagged `SATURATED_OR_CORRUPTED` with Vietnamese residue diagnosis.
  - Synthetic Kramers–Kronig dispersive flank: flagged `dispersive_distortion = True`, recommended `Germanium ATR`.
  - Synthetic atmospheric water-vapor comb: `water_vapor_detected = True`, `water_vapor_suppressed = True`.
  - Live HTTP endpoint tests for `/`, `/api/demo`, `/api/build_basis`, `/api/subtract`, `/api/compare`, and `/api/search_folder`.

### B. Full Calibrated `n = 247` Industrial QC Spectrum Benchmark
- **Zero crashes / zero regressions:** `247/247` parsed & analyzed cleanly in `42.1 s` (**median `172.6 ms`**, P95 `188.6 ms` including disk OPUS binary parsing and full Stage 1–4 pipeline).
- **Quality grades:** `PASS = 16`, `CAUTION = 220` (reflecting genuine factory OPUS straight-line CO₂ edits and detected water-vapor combs), `SATURATED_OR_CORRUPTED = 11` (down from 30 after calibrating the 5th-percentile stiff baseline and 5-point median artifact filter).
- **Adversarial interceptor precision on real factory data:**
  - **Atmospheric water-vapor combs:** `13/247` detected and **`13/13` suppressed** (including weak-signal mineral oil `48` spikes, fluoroelastomer O-ring `36` spikes, phthalate `27` spikes, rosin flux `24` spikes, starch `23` spikes, and acrylic tape `21` spikes).
  - **Kramers–Kronig / Carbon-Black dispersion:** **`1/247`** — isolating **exclusively** the real carbon-black acrylic conductive tape (`tilt = -0.145`) with **`0/246` false positives** on non-carbon polymers.
  - **Dirty-ATR negative ghost peaks:** **`0/247` false positives** on clean factory spectra (eliminating all 19 inter-peak valley false positives seen under the initial 35th-percentile prototype).
- **Shop-Floor Failure-Analysis Engine Benchmarks:**
  - **15% trace Silicone buried in 85% real Cured SGA adhesive (`A − α·B`):** `α = 0.859`, removed **`99.9%`** of matrix variance, `over_subtraction = False`, residual `R` automatically decoded as **`Silicone (PDMS) 75% + Amorphous Silica (SiO₂) 25%`**.
  - **Real surface-bloomed `WAX+` SGA minus cured SGA (`A − α·B`):** `α = 0.196`, `δ = +2.0 cm⁻¹`, removed `52.0%`, `over_subtraction = False`, residual `R` flagged `surface_wax_bloom = True` and de novo **Polyolefin / Paraffin Wax**.
  - **Deep `A vs B` comparison:** Two adjacent commercial acrylic adhesives (`hybrid = 0.9576`, `cosine = 0.9598`, `1st-deriv = 0.9462`) triggered `BATCH_DRIFT_WARNING` rather than masking localized formula differences; cured vs uncured SGA flagged cure conversion drift (`hybrid = 0.7728`).
  - **Cross-modality Harrick normalization:** Comparing the same commercial emulsion measured in Transmission vs Diamond ATR increased hybrid similarity from **`0.8727` → `0.8887`**.
  - **100% Offline Company Folder Matcher (`n = 247` files):** Cold index scan `35.0 s`; warm in-RAM cached search **`632 ms`** (`top-3` hybrid scores `1.0000`, `0.9788`, `0.9672`).
