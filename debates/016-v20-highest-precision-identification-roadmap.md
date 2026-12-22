# Debate 016 — Spectra-Axiom `v2.0` Master Roadmap: Elevating Compound Confirmation & Accuracy to the Highest Level

**Date:** 2026-12-21  
**Branch:** `feat/north-star-v2` (PR `#10` on `togcoder/spectra-axiom`)  
**Empirical Foundation:** Forensic error-taxonomy audit of integrated `v1.2.1` across all `n = 247` real industrial Bruker OPUS spectra (`FF DATA`, `benchmarks/v1.2.1_ab_tournaments/data/ff247_before_after_v21.csv`).

---

## 1. Forensic Diagnosis of the `v1.2.1` Accuracy Ceiling (`n = 247` Real Factory Spectra)

While `v1.2.1` raised actionable `T3+T4` identification from `193/247 (78.1%)` to `208/247 (84.2%)` with `78/78` passing unit tests, a full ground-truth forensic audit across all 247 real industrial spectra exposes **five concrete physical & mathematical barriers** preventing near-100% precision and `T4` confirmation:

| # | Forensic Bottleneck Observed on `FF DATA` (`n = 247`) | Empirical Evidence (`v1.2.1`) | Root Physical / Mathematical Cause |
|---|---|---|---|
| **B1** | **False-Guest Composite Over-Peeling & Aqueous `Al(OH)3` Collisions** | `17/55` `T3_COMPOSITE_BLEND` calls have host `raw_score >= 0.94` (e.g., pure `A1-41 PSU` `1.000 -> PSU+PVDF`, `F02-03 SBR 99%` `1.000 -> SBR+Epoxy`, `H7-17 Juice` `1.000 -> Sugar+PVC`, `H6-03 Oil` `0.970 -> Lipid+PVAc`); `6` organic/food spectra (`Cookie`, `Chocolate`, `Fried Rice`, `Red/Passion Juice`, `Fish Sauce`) falsely hit `metal_hydroxide_ath` | (i) Stage 5.2C lacks a residual L2-energy share gate (`>= 15%`) and non-overlapping peak exclusivity gate when host alone already explains `>= 88%` of spectral energy; (ii) `metal_hydroxide_ath` accepts broad amorphous O-H (`FWHM > 180 cm^-1`) + sugar C-O instead of requiring sharp crystalline Gibbsite/Boehmite `M-OH` morphology (`FWHM <= 55 cm^-1`). |
| **B2** | **Margin Collapse in Discrete Band-Interval Scoring (`T4` Ceiling)** | **`40`** real spectra (`34` at `T3_POLYMER_FAMILY` with `raw_score >= 0.94` + `6` at `T2_CHEMICAL_SUBCLASS` with `raw_score >= 0.90`, e.g., `B4-01 BBP 0.9934`, `H6-09 Sucrose 0.9844`, `A1-48 PLA 1.000`, `A1-05/06/07 PS 0.966–1.000`) fail to confirm `T4_EXACT_SPECIES` | Binary peak-in-window checklists discard ~95% of continuous waveform information (1st-derivative curvature, multiplet splitting, and relative peak-height ratios), causing sibling archetypes to tie at `0.96–1.00` (margin `< 0.07`). |
| **B3** | **Modality-Induced Intensity Distortion (`diamond_atr` vs `micro_mct`)** | `33/39 (84.6%)` of all non-actionable (`T1+T2`) spectra are `micro_mct` (`T1+T2 = 16.8%` vs `12.5%` for `diamond_atr`), whereas `diamond_atr` has lower `T4` confirmation (`27.1%` vs `39.6%`) | ATR evanescent penetration depth (`dp ∝ 1/nu`) attenuates high-wavenumber C-H/O-H/N-H bands ~3x relative to fingerprint bands compared to transmission `micro_mct`, shifting peak-height ratios across modalities unless normalized into a unified optical intensity frame before Stage 5. |
| **B4** | **Missing Core Industrial Engineering Polymers & Contaminants** | `7` iconic factory materials in `FF-A` / `FF-F` / `FF-H` are absent from the frozen 50 archetypes (`A1-29 POM`, `A1-38 PPS`, `A1-39 PEEK`, `A1-51 PVF`, `A1-14 m-PPE`, `F01-08..11 CR Chloroprene+Phenolic`, `H4-04 Stearic/Fatty Acid`, plus `A1-03 COP` mis-typed as `PP` and `D011 TiO2` as `alumina_oxide`) | The `v1.x` frozen 50-archetype ceiling blocks explicit first-principles physical models for major high-performance thermoplastics and elastomers. |
| **B5** | **Coarse Family-Level Buckets & Uncalibrated Heuristic Confidence** | `PET`/`PBT`/`PEN` collapse into `polyester_aromatic`; `PA6`/`PA12` into `polyamide_nylon`; `Talc`/`Silica`/`Mica`/`Glass` into `inorganic_silicate`; confidence lacks distribution-free error-rate guarantees | No hierarchical sibling micro-discriminator (`T3 -> T4` sub-typer) and no Mondrian Conformal Prediction calibration on large real multi-instrument corpora (`FTIR-Plastics-6000` + `FF DATA`). |

---

## 2. Five-Tournament `v2.0` Execution Roadmap (Tournaments T5–T9)

Every phase follows our strict **First-Principles A/B Tournament Protocol**: build a ground-truth benchmark with hard anti-false-positive and OOD-safety penalties, pit competing physical/statistical architectures head-to-head, integrate only the empirical champion, and verify zero regression across C11/WASM/Python.

### Phase D1 — Tournament 5 (`v1.3.0`, Zero Breaking Changes): **Hardened Peeling Precision & Crystalline-OH Physics Gate**
- **Target Bottleneck:** `B1` (17 over-peeled high-score hosts + 6 aqueous/food `metal_hydroxide_ath` false positives).
- **Competing Options:**
  - *Option A:* Residual L2-Energy Floor (`guest_energy_share >= 15%`) + Host-Exclusivity Gate (block peeling when host alone explains `>= 88%` spectral energy unless a sharp diagnostic orphan peak `> 0.18` relative height sits strictly outside host bands) + Crystalline `M-OH` `max_fwhm <= 55 cm^-1` gate on `metal_hydroxide_ath`.
  - *Option B:* Full Continuous Two-Component NNLS Beer-Lambert Residual Model (comparing 1-component vs 2-component BIC/MDL reduction on the continuous spectrum directly, plus mutual chemical-class incompatibility rules such as banning `pvdf`/`pvc` guests on sulfur/sugar hosts without matching `C-F`/`C-Cl` far-IR/fingerprint twins).
- **Target KPI:** Cut false-guest over-peeling on pure `raw_score >= 0.94` hosts from `17 -> <= 2`; eliminate `6/6 -> 0/6` aqueous/food `metal_hydroxide_ath` false hits while retaining `100%` recall on real composites (`PE+CaCO3`, `MBS`, `BA+Epoxy`, `Kaolin+CaCO3`, `NR+Talc+Silica`) and `0` OOD leaks.

### Phase D2 — Tournament 6 (`v1.4.0`, Zero Breaking Changes): **Two-Stage Hybrid Confirmation (`Stage 5A Physics Gate` + `Stage 5B Continuous Waveform & Derivative Verification`)**
- **Target Bottleneck:** `B2` & `B3` (40 high-score `>= 0.90` spectra stuck at `T2`/`T3` due to discrete interval ties + `diamond_atr` vs `micro_mct` intensity distortion).
- **Competing Options:**
  - *Option A:* Unified Optical Intensity Pre-Normalization (`Harrick ATR-to-Transmission` `I(nu) * (nu/1000)` with smooth Kramers-Kronig dispersion guard) + Shift-Invariant Savitzky-Golay 1st-Derivative Pearson & Weighted Cosine Verification against compact physics-synthesized continuous spectral templates (`<= 200 KB` total, 100% offline/WASM-compatible).
  - *Option B:* Hybrid Physics-Prior + Continuous Multi-Band Peak-Height Ratio Likelihood (`log P(ratios | archetype)` + Derivative Cosine) with adaptive MCT `650 cm^-1` and Diamond `1900-2350 cm^-1` mask renormalization.
- **Target KPI:** Unlock `>= 20/40` tied high-score real spectra to certified `T4_EXACT_SPECIES`, cut `A1-03 COP -> PP` false `T4` hits to `0`, and boost `FF DATA` ground-truth exact/family accuracy by `>= +8 pp`.

### Phase D3 — Tournament 7 (`v1.5.0`, Zero Breaking Changes): **Hierarchical Sibling Micro-Discrimination Engine (`T3 -> T4` Sub-Typing)**
- **Target Bottleneck:** `B5` (coarse family buckets masking distinct industrial resins and minerals).
- **Dedicated Physics Sub-Typers (run ONLY after parent family passes Stage 5A/5B):**
  1. `silicate_mineral` -> **Talc** (`3676` razor-sharp + `670`) vs **Amorphous Silica** (`1095` + `804`) vs **Soda-Lime Glass** (`935` broad + `770`) vs **Mica** (`3625` + `1005/535`) vs **Kaolin** (`3694/3620` + `914`).
  2. `polyester_aromatic` -> **PET** (`1340/1096/873/725`) vs **PBT** (`1268/1104/727` + CH2 `2960/1456`) vs **PEN** (naphthalene `1600/1180/762`).
  3. `polyamide_nylon` -> **PA6 / PA66** vs **PA12** (exact `CH2 / Amide I` ratio `2920/1640` + skeletal `1200/930` bands) vs **Biological Protein** (Amide I/II ratio + broad water/OH + lipid/sugar co-bands).
  4. `polyolefin` -> **HDPE / LDPE** (Zerbi `730/720` + `1378` branch ratio) vs **PP** (`1376/1456` + `998/973` isotactic) vs **COP** (cyclic `2940/2865/1455` without `1376`/`998`/`973`).
  5. `inorganic_oxide` -> **Al2O3** vs **TiO2** (far-IR `400-700 cm^-1` envelope + Raman/XRF verification prescription when MCT cuts at `650 cm^-1`).
- **Target KPI:** `>= 90%` sub-type accuracy on real `FF-A` and `FF-D` sibling sets while keeping `0` forced guesses when MCT cutoff hides the diagnostic band.

### Phase D4 — Tournament 8 (`v2.0.0` Schema Evolution): **Expanded 62-Archetype Industrial Ontology (`v2` Pack)**
- **Target Bottleneck:** `B4` (missing major factory engineering polymers & contaminants).
- **New Physics-Verified Archetypes (with strict F1/F4 falsification rules and C11/WASM sync):**
  - `pom_polyacetal` (POM), `pps_polyphenylene_sulfide` (PPS), `peek_polyaryletherketone` (PEEK), `pvf_polyvinyl_fluoride` (PVF), `ppe_polyphenylene_ether` (PPE/m-PPE), `cr_chloroprene_neoprene` (CR), `fatty_acid_carboxylic` (Stearic/Oleic Acid), `cop_cyclo_olefin` (COP/ZEONEX), `tio2_rutile_anatase` (TiO2), `melamine_triazine` (Melamine), `alkoxysilane_silicate_primer`, `rosin_terpene_flux`.
- **Target KPI:** Recover `FF-A.Resin` actionable rate from `54/60 (90.0%)` to `>= 59/60 (98.3%)` and overall `FF DATA` (`n = 247`) ground-truth actionable accuracy to `>= 92%` (`>= 227/247`), while maintaining `0` OOD leaks on truly unseen chemistries.

### Phase D5 — Tournament 9 (`v2.0.0` Certification Layer): **Distribution-Free Mondrian Conformal Confirmation (`<= 2%` Guaranteed `T4` Error Bound)**
- **Target Bottleneck:** `B5` (converting heuristic confidence scores into mathematically certified industrial release guarantees).
- **Dataset & Protocol:** Leak-free grouped calibration on **`FTIR-Plastics-6000` (`5,039` unique real spectra)** + stratified holdout evaluation on **`FF DATA` (`247` real spectra)**.
- **Deliverable:** Every `T4_EXACT_SPECIES` confirmation outputs a calibrated Conformal p-value (`p_top >= alpha`, `p_runner_up < alpha` at `alpha = 0.02`), guaranteeing empirical `T4` precision `>= 98%` and emitting explicit **Conformal Prediction Sets** + targeted physical disambiguation experiments whenever `|C(x)| > 1`.

---

## 3. Target Performance Progression (`v1.2.0 -> v1.2.1 -> v2.0.0`)

| Metric (Real Industrial `FF DATA`, `n = 247`) | `v1.2.0` (Verified) | `v1.2.1` (Verified) | `v2.0.0` Target |
|---|---:|---:|---:|
| Actionable Rate (`T3` + `T4`) | `78.1%` (`193/247`) | `84.2%` (`208/247`) | **`>= 92.0%` (`>= 227/247`)** |
| True `T4_EXACT_SPECIES` Precision (zero false `T4`) | Uncertified | Uncertified (`COP->PP`, `MgO->Carb`) | **`>= 98.0%` (Conformal certified)** |
| Pure-Host False-Guest Composite Over-Peeling (`raw >= 0.94`) | Baseline | `17` cases | **`<= 2` cases** |
| Aqueous/Food Spurious `Al(OH)3` False Hits | Baseline | `6` cases | **`0` cases** |
| `FF-A.Resin` Engineering Polymer Coverage (`n = 60`) | `85.0%` (`51/60`) | `90.0%` (`54/60`) | **`>= 98.3%` (`>= 59/60`)** |
| Runtime (`Python CPU` / `C11+WASM`) | `< 200 ms` / `< 50 ms` | `176.7 ms` / `< 50 ms` | **`< 250 ms` / `< 60 ms` (100% air-gapped)** |
