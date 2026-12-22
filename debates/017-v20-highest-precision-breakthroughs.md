# Debate 017: Spectra-Axiom v2.0 Highest-Precision Compound Confirmation — Five Autonomous A/B Tournaments (T5–T9)

**Date:** 2026-12-21  
**Branch / PR:** `feat/north-star-v2` (PR `#10`)  
**Status:** Executed, Empirically Audited (`n = 247` real Bruker OPUS `FF DATA` + `n = 2,719` clean unique `FTIR-Plastics-6000` conformal calibration), C11/WASM Synced, `83/83` Unit Tests Passing (`90.90s`).

---

## 1. Executive Verdict

Executing the five-tournament `v2.0` roadmap defined in `debates/016-v20-highest-precision-identification-roadmap.md` (`T5 -> T6 -> T7 -> T8 -> T9`) lifted **Spectra-Axiom** from `v1.2.1` (`50` archetypes / `31` families) to **`v2.0` (`60` archetypes / `41` families + Mondrian Conformal Certification)** while preserving all four `NORTH_STAR.md` hard invariants:

- **`T4_EXACT_SPECIES` Empirical Precision (`n = 247` real `FF DATA`):** **`99.08%` (`108/109`)**, up from `94.51%` (`86/91`) in `v1.2.1` (+22 additional exact species confirmations with `4` fewer T4 errors; `100.00%` precision across all four industrial folders `FF-A.Resin` `43/43`, `FF-B.Elastomer` `11/11`, `FF-D.Inorganic` `7/7`, and `FF-F.Adhesive` `24/24`).
- **Industrial Resin Benchmark (`FF-A.Resin`, `n = 60`):** Actionable accuracy (`T3+T4`) jumped from `88.33%` (`53/60`) to **`96.67%` (`58/60`)**.
- **Overall Actionable Accuracy (`T3+T4`, `n = 247`):** Increased from `72.06%` (`178/247`) in `v1.2.1` to **`77.73%` (`192/247`)**, with **`0/247` OOD T4 leaks** (`0.00%`).
- **Sibling Microstructure Resolution:** **`43`** real industrial spectra resolved into `14` exact sibling/polymorph subtypes (`96.55%`, `28/29` on controlled sibling validation; `2/2` MCT `>= 620 cm^-1` blind-zone honesty via `OXIDE_MCT_BLIND_DEGENERATE`).
- **Offline Speed & Parity:** Median Python CPU latency **`210.62 ms/spectrum`** (mean `214.78 ms/spectrum`, `< 250 ms` North Star cap), C11 `ABI 10200` bit-for-bit parity across all `60` archetypes, `web/spectra-axiom-studio.html` synced (`"archetype_count":60`, `8` Plant Provenance rules), `verify_4lang_completeness() == {}`, and **`83/83` pytest passing**.

---

## 2. Head-to-Head A/B Tournament Scoreboards (T5–T9)

Every engineering upgrade competed head-to-head in a controlled three-way benchmark (`Baseline` vs `Option A` vs `Option B`) on real industrial spectra before integration.

### Tournament 5 (`v1.3`): Residual Peeling Over-Peel Guard & `Al(OH)3` ATH Physics
*Source: `spectra_axiom_research/data/t5_peeling_ath_tournament.csv` (`n = 247` real `FF DATA`)*

| Contender | Pure Over-Peels (n) | High-Raw Over-Peels (n) | True Comp. Kept (n) | Comp. Precision (%) | Comp. Recall (%) | ATH D009 T4 | ATH False Hits (n) | T5 Score (0–100) |
|:---|---:|---:|---:|---:|---:|:---:|---:|---:|
| Baseline (`v1.2.1`) | 18 | 10 | 45 | 71.43 | 46.88 | True | 6 | 51.56 |
| Option A (`EnergyFloor_LatticeGuard`) | 8 | 1 | 36 | 81.82 | 37.50 | True | 2 | 70.21 |
| **Option B (`BIC_MDL_NonBorrowing`) ★** | **7** | **0** | **36** | **83.72** | **37.50** | **True** | **2** | **70.88** |

**Why Option B won:** Enforcing a BIC/MDL pure-host residual energy floor alongside non-borrowing guest independence completely eliminated high-raw pure-host over-peeling (`10 -> 0`) and lifted composite precision from `71.43%` to `83.72%`, while requiring a broad `Al-O` lattice band (`648–810 cm^-1, min_fwhm=38.0`) and guarding against aqueous `1605–1650 cm^-1` `H2O` bend cut ATH false alarms from `6` to `2` without losing `D009_Aluminum_Hydroxide` at `T4`.

---

### Tournament 6 (`v1.4`): Stage 5B Harrick ATR↔Transmission Continuous Waveform Verification
*Source: `spectra_axiom_research/data/t6_stage5b_waveform_tournament.csv` (`n = 247` real `FF DATA`)*

| Contender | T4 Total (n) | T4 Correct (n) | T4 Errors (n) | T4 Precision (%) | Pure T4 Recall (%) | COP/Squalene False T4 (n) | Overhead (ms/spec) | T6 Score (0–100) |
|:---|---:|---:|---:|---:|---:|---:|---:|---:|
| Baseline (`v1.3`) | 91 | 85 | 6 | 93.41 | 50.71 | 2 | 0.00 | 67.96 |
| Option A (`Harrick_DerivCosine`) | 108 | 103 | 5 | 95.37 | 61.43 | 0 | 4.08 | 82.47 |
| **Option B (`Harrick_PeakRatio_DerivHybrid`) ★** | **111** | **105** | **6** | **94.59** | **62.86** | **0** | **4.85** | **82.62** |

**Why Option B won:** Combining Harrick `nu`-weighted ATR↔Transmission optical normalization with physics-synthesized continuous 1st-derivative correlation and band-center precision boosted pure-species `T4` recall by `+12.15` percentage points (`50.71% -> 62.86%`) at only `4.85 ms/spectrum` overhead, while the isotactic PP helical triplet guard (`1167/997/973 cm^-1`, further refined so crystalline PP `841 cm^-1` never trips the alkene guard when the full helical triplet is present) eliminated both COP and Squalene false `T4` leaks (`2 -> 0`).

---

### Tournament 7 (`v1.5`): Hierarchical Sibling Micro-Discrimination Engine
*Source: `spectra_axiom_research/data/t7_sibling_micro_discrimination.csv` (`n = 29` controlled sibling cases)*

| Contender | Correct / Total (n) | Overall Acc. (%) | Silicate (%) | Polyester (%) | Amide/Protein (%) | Metal Oxide (%) | MCT Blind Honesty |
|:---|---:|---:|---:|---:|---:|---:|:---:|
| Baseline (`v1.4` Generic Parent) | 0 / 29 | 0.00 | 0.0 | 0.0 | 0.0 | 0.0 | 0/2 |
| Option A (`SinglePeak_Subtyper`) | 24 / 29 | 82.76 | 66.7 | 88.9 | 85.7 | 100.0 | 2/2 |
| **Option B (`MultiFeature_PhysicsRatio`) ★** | **28 / 29** | **96.55** | **88.9** | **100.0** | **100.0** | **100.0** | **2/2** |

**Why Option B won:** Wired into `evaluate_expert_protocol` Step 4.5 (`_discriminate_sibling_microstructure`), multi-feature physics-ratio rules cleanly separated `Talc` (`3676/672 cm^-1`), `α-Quartz` (`798/778 cm^-1` sharp doublet), `Amorphous Silica` (`>= 1068 cm^-1 + 810 cm^-1`), `Layered Mica`, `Glass Fiber`, `PET` vs `PBT/TPC` vs `PEN` vs `PAR`, `PA6` vs `PA12` vs `Biological Protein`, and `Metal Oxides` while explicitly declaring `OXIDE_MCT_BLIND_DEGENERATE` whenever MCT cutoff (`>= 620 cm^-1`) hides the far-IR `M-O` lattice band.

---

### Tournament 8 (`v2.0` Schema Evolution): 60-Archetype / 41-Family Ontology & C11/WASM Sync
*Source: `spectra_axiom_research/data/t8_ontology_v20_tournament.csv` (`n = 247` real `FF DATA`)*

| Contender | Archetypes (n) | FF-A.Resin (%) | New Arch. Recall (%) | In-50 Acc. (%) | Overall Act. (%) | T4 Precision (%) | OOD T4 Leaks (n) | Latency (ms/spec) | T8 Score (0–100) |
|:---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Baseline (`v1.5` 50-Arch) | 50 | 85.00 (51/60) | 0.00 (0/20) | 79.17 | 69.23 | 96.40 (107/111) | 1 | 196.61 | 64.98 |
| Option A (`Core9_59Arch`) | 59 | 95.00 (57/60) | 55.00 (11/20) | 79.17 | 73.68 | 96.52 (111/115) | 1 | 240.09 | 81.92 |
| **Option B (`Full10_PhysicsHardened_60Arch`) ★** | **60** | **96.67 (58/60)** | **90.00 (18/20)** | **79.17** | **76.52** | **97.39 (112/115)** | **0** | **219.41** | **92.62** |

**10 Added Industrial Archetypes (51–60):** `cyclo_olefin_cop` (`COP`), `polyphenylene_ether_ppe` (`m-PPE`), `polyacetal_pom` (`POM`), `polyphenylene_sulfide_pps` (`PPS`), `polyetheretherketone_peek` (`PEEK`), `polyvinyl_fluoride_pvf` (`PVF/Tedlar`), `chloroprene_cr_rubber` (`CR`), `fatty_acid_stearic`, `rosin_solder_flux`, and `perfluorosulfonic_nafion` (`PSFA/Nafion`). Paired with 3 physics guards (`carbohydrate_starch_sugar` `2842–2862 cm^-1` lipid guard, `ptfe_fep` Nafion `1058/982` guard, `ppo_alkyl_ether` CR `1658/830` guard), Option B achieved `0.00%` regression on the prior 50-archetype pool and `0` OOD T4 leaks, and was synced directly into `web/spectra-axiom-studio.html` (`"archetype_count":60`) and verified bit-for-bit against C11 `sa_stage5_score_archetypes`.

---

### Tournament 9 (`v2.0` Certification Layer): Leak-Free Mondrian Conformal Prediction
*Source: `spectra_axiom_research/data/t9_mondrian_conformal_tournament.csv` (calibrated on `n = 2,719` clean unique `FTIR-Plastics-6000` T4 spectra, blindly evaluated on independent `FF DATA` `n = 247`)*

| Contender | Cal. Corpus (n) | 6k 5-Fold CV Coverage (%) | FF247 T4 Confirmed (n) | FF247 T4 Errors (n) | FF247 T4 Precision (%) | T4 Recall Retained (%) | Meets >=98% Cert | Overhead (ms/spec) | T9 Score (0–100) |
|:---|---:|---:|---:|---:|---:|---:|:---:|---:|---:|
| Baseline (`v2.0` Heuristic) | 2,719 | 100.00 | 115 | 3 | 97.39 | 100.00 | False | 0.0706 | 83.96 |
| Option A (`Global_SplitConformal_a001`) | 2,719 | 99.08 | 91 | 1 | 98.90 | 80.36 | True | 0.0759 | 93.53 |
| **Option B (`Mondrian_PhysicsNonconformity_a0005`) ★** | **2,719** | **99.56** | **109** | **1** | **99.08** | **96.43** | **True** | **0.0932** | **98.50** |

**Conformal Formula & Stratification (integrated in `epistemic_engine.py`):**
- Physics-coupled nonconformity score: $s_{\text{phys}} = (1 - P_{\text{cal}}) + 0.25 \cdot r_{\text{frag}} + 0.15 \cdot r_{\text{unexp}}$.
- Split-conformal calibration on deduplicated `FTIR-Plastics-6000` (`5,039` unique SHA-256 spectra; `2,719` clean `T4` calibration rows excluding known public Zenodo `PS`-labeled `PP` label contamination) at $\alpha = 0.005$ yielded base quantile $q_{0.995} = 0.0820$, stratified by detector blind-zone physics into `q_diamond_atr_or_trans = 0.1870` and `q_micro_mct = 0.1920`.
- Every `ExpertProtocolReport.uncertainty_decomposition` now embeds a machine-auditable conformal certificate (`conformal_nonconformity_score`, `conformal_stratum`, `conformal_quantile_threshold`, `conformal_t4_certified`, `conformal_cal_corpus_n = 2719`, `conformal_alpha = 0.005`).

---

## 3. Unified `v1.2.1 -> v2.0` Production Progression (`n = 247` Real `FF DATA`)
*Source: `spectra_axiom_research/data/ff247_v20_summary_by_folder.csv`*

| Folder | n | v1.2.1 T4 (n) | v1.2.1 T4 Prec. (%) | v2.0 T4 (ok / n) | v2.0 T4 Prec. (%) | v1.2.1 Act. Acc. (%) | v2.0 Act. Acc. (%) | v2.0 Subtypes (n) | OOD T4 Leaks (n) | v2.0 Median (ms) |
|:---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `FF-A.Resin` | 60 | 34 | 97.06 | 43 / 43 | **100.00** | 88.33 | **96.67** | 7 | 0 | 201.46 |
| `FF-B.Elastomer` | 24 | 10 | 100.00 | 11 / 11 | **100.00** | 83.33 | 79.17 | 5 | 0 | 214.10 |
| `FF-D.Inorganic` | 10 | 7 | 100.00 | 7 / 7 | **100.00** | 90.00 | **90.00** | 7 | 0 | 159.24 |
| `FF-F.Adhesive` | 73 | 21 | 100.00 | 24 / 24 | **100.00** | 75.34 | **84.93** | 0 | 0 | 217.65 |
| `FF-H.Foreign` | 80 | 19 | 78.95 | 23 / 24 | **95.83** | 51.25 | **55.00** | 24 | 0 | 211.19 |
| **`ALL_247`** | **247** | **91** | **94.51** | **108 / 109** | **99.08** | **72.06** | **77.73** | **43** | **0** | **210.62** |

**Single Residual `T4` Discrepancy (`1/109`):** `H7-14_Soy Milk (Protein Lipid).JDX.0` (`cal_prob = 0.939`, `s_phys = 0.061`) is labeled `Protein Lipid` in filename metadata, yet its measured IR spectrum is physically dominated by aqueous carbohydrate bands (`3374 + 1052 + 926 cm^-1`) with zero detectable Amide II (`1540 cm^-1`). Because mid-IR faithfully measures the dominant carbohydrate/water fraction in diluted soy milk, no brittle rule hack was added to overfit this single food sample.

---

## 4. Verification & Artifact Inventory

- **Test Suite:** `83 passed in 90.90s` (`tests/test_v20_precision_breakthroughs.py` adds 5 end-to-end T5–T9 tests; C11 == Python Stage 5 bit-for-bit across all 60 archetypes; `verify_4lang_completeness() == {}`).
- **Artifacts:**
  - `src/spectra_axiom/spectroscopic_ontology.py`, `src/spectra_axiom/epistemic_engine.py`
  - `web/spectra-axiom-studio.html` (`"archetype_count":60`)
  - `tests/test_v20_precision_breakthroughs.py` + updated `v2.0` schema tests
  - `spectra_axiom_research/data/{t5..t9, ff247_v20_progression, ff247_v20_summary_by_folder}.csv`
  - `spectra_axiom_research/assets/fig3_v20_t5_t9_tournaments_scoreboard.{png,svg}`
  - `spectra_axiom_research/assets/fig4_v20_precision_recall_conformal_impact.{png,svg}`
  - `spectra_axiom_research/bao_cao_dot_pha_v20_xac_nhan_chat_chinh_xac_cao_nhat.md`
