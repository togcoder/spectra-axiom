# Debate 015 — First-Principles A/B Tournaments & Production Breakthroughs (`v1.2.1`)

**Date:** 2026-12-21  
**Branch:** `feat/north-star-v2` (PR `#10` on `togcoder/spectra-axiom`)  
**Empirical Grounding:** `n = 247` real industrial Bruker OPUS FTIR spectra (`FF DATA`), multi-lot holdout QC benchmarks, 14 real/synthetic OOD de novo structures, 43-case Stage 5.2 peeling matrix, and 4 small-N quantitative calibration benchmarks (linear & stray-light/binary saturation).

---

## 1. Executive Summary

Following the completion of the 7 North Star Destinations (`v1.2.0`), an end-to-end forensic autopsy on `n = 247` real factory Bruker OPUS spectra exposed four fundamental physics and statistical bottlenecks. Rather than patching heuristics, each bottleneck was formulated as a quantitative head-to-head **A/B Tournament** with explicit scoring rubrics, negative controls, and falsification penalties. All four empirically winning champions were integrated into production while preserving every backward-compatibility, Popperian quarantine, offline air-gapped, and 4-language (`vi`/`en`/`ja`/`zh`) invariant.

| # | Obstacle Domain | Production Module | Baseline `v1.2.0` Score | Champion `v1.2.1` | Champion Score | Headline Gain |
|---|---|---|---:|---|---:|---|
| **T1** | Golden-Lot Trace Contaminant QC | `golden_lot.py` | `-0.50` | `OptC_ExactShift_GLRT` | **`52.25`** | Real LOO FPR `27.3% -> 3.0%`; `100%` PP 1.0% recall |
| **T2** | Compositional De Novo Elucidation | `denovo_physics.py` | `66.07` | `OptB_Beam_Coupled_FactorGraph` | **`92.78`** | Zero-Hallucination `9/14 -> 14/14`; Key Frag `6/14 -> 13/14`; `9.53 ms` |
| **T3** | Stage 5.2 Composite Peeling & Ontology | `spectroscopic_ontology.py`, `epistemic_engine.py` | `55.33` | `OptD_HardenedJointTopK` | **`77.36`** | In-Ontology Rec `0.0% -> 71.4%`; `0` Pure False-Comp; `0` OOD Leaks |
| **T4A** | Matrix-Aware Industrial Process Gauges | `quant_assay.py` | `47.50` | `OptB_PhysicsMatrixAware` | **`95.50`** | Spurious PE on PI/PES `7 -> 0`; Valid PE Cryst `1/4 -> 4/4`; Spurious HI `37 -> 0`; Spurious Epoxy `23 -> 0` |
| **T4B** | Small-N Non-Linear Quant Calibration | `quant_assay.py` | `71.87` (Linear) / `81.19` (Ridge) | `OptB_PhysicsRational_AutoLOO` | **`94.51`** | Mean Test RMSEP `1.813 -> 0.381 wt%`; 95% CI Width `26.75 -> 2.35 wt%` (`98.3%` cov.) |

---

## 2. Tournament 1 — Golden-Lot Control Envelopes & Trace GLRT (`golden_lot.py`)

### Root Physical Bottleneck
Real factory multi-lot FTIR measurements suffer simultaneous sub-pixel wavenumber calibration drift (`±0.2–0.6 cm^-1`), quadratic ATR contact-pressure baselines, and steep peak-slope jitter. Baseline `v1.2.0` (`-0.50` points) suffered `27.3%` real LOO false-positive rate (FPR) and `22.5%` PP jitter FPR because uncompensated shift dipoles triggered unsigned residuals.

### Scoring Rubric
`Tournament_Score = 30*Real_AUROC_2% + 25*Real_AUROC_5% + 0.20*Real_Rec_2% + 0.15*Real_Rec_5% + 0.10*PP_Rec_0.5% - 1.5*max(0, Real_LOO_FPR_% - 5) - 2.0*max(0, PP_Jitter_FPR_% - 5)`.

### Head-to-Head Results

| Method | Real LOO FPR (%) | PP Jitter FPR (%) | Real AUROC (1%) | Real AUROC (2%) | Real AUROC (5%) | Real Rec (2%, %) | Real Rec (5%, %) | Real Rec (10%, %) | PP Rec (0.5%, %) | PP Rec (1.0%, %) | Time (s) | Tournament Score |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **`OptC_ExactShift_GLRT` (Champion)** | **3.0** | **7.5** | **0.6990** | **0.7051** | **0.7840** | **34.4** | **37.5** | **50.0** | **40.0** | **100.0** | 39.20 | **52.25** |
| `OptB_LocalTangent` | 6.1 | 0.0 | 0.7750 | 0.7715 | 0.7903 | 15.6 | 15.6 | 25.0 | 0.0 | 100.0 | 84.58 | 46.78 |
| `OptA_NoVeto` | 3.0 | 10.0 | 0.7271 | 0.7444 | 0.8194 | 25.0 | 25.0 | 31.2 | 40.0 | 100.0 | 37.63 | 45.57 |
| `OptA_SignedEMSC` | 3.0 | 10.0 | 0.7444 | 0.7580 | 0.8389 | 25.0 | 25.0 | 37.5 | 20.0 | 100.0 | 40.05 | 44.46 |
| `OptD_ExactShift_DualGLRT_Q` | 9.1 | 7.5 | 0.6997 | 0.7024 | 0.7184 | 37.5 | 37.5 | 50.0 | 20.0 | 100.0 | 39.89 | 43.02 |
| `Baseline_v120` | 27.3 | 22.5 | 0.6667 | 0.7201 | 0.8285 | 59.4 | 78.1 | 90.6 | 20.0 | 100.0 | 39.53 | -0.50 |

### Integrated Champion Mechanics (`OptC_ExactShift_EMSC_SignedGLRT`)
1. Exact `CubicSpline` sub-pixel wavenumber registration before residual evaluation (recovers `±0.55 cm^-1` shifts to `< 0.02 cm^-1`).
2. EMSC `[mu, 1, u, u^2]` baseline/scale projection + low-rank PCA orthogonal residual.
3. Signed multi-scale Gaussian matched-filter GLRT with bipolar shift-dipole veto and `0.12 cm^-1` peak-slope jitter variance floor.
4. Automatic **Training-Lot Purity Audit** (`metadata["training_lot_purity_audit"]`) via robust MAD Z-scores and trimmed-LOO calibration to quarantine poisoned reference lots.

---

## 3. Tournament 2 — First-Principles Compositional De Novo (`denovo_physics.py`)

### Root Physical Bottleneck
Greedy set-cover fragment assembly in `v1.2.0` (`66.07` points) hallucinated spurious heteroatoms (`5/14` cases) because narrow fingerprint peaks overlapped broad inorganic/heteroatom windows without FWHM constraints or global MDL parsimony.

### Scoring Rubric
`Tournament_Score = 30*Elem_F1 + 30*(Key_Fragment_Hit/14) + 20*(Zero_Hallucination/14) + 0.10*Mean_Peak_% + 0.10*Mean_Energy_%` (`n = 14` OOD & industrial test cases).

### Head-to-Head Results

| Method | Element F1 | Zero Hallucination | Key Fragment Hit | Mean Peak Explained (%) | Mean Energy Explained (%) | Mean Runtime (ms) | Tournament Score |
|---|---:|---|---|---:|---:|---:|---:|
| **`OptB_Beam_Coupled_FactorGraph` (Champion)** | **0.9857** | **14/14** | **13/14** | **65.9** | **87.7** | **9.53** | **92.78** |
| `OptA_NNLS_FWHM_OMP` | 0.9755 | 14/14 | 12/14 | 63.8 | 85.9 | 5.70 | 89.94 |
| `Baseline_v120_GreedySetCover` | 0.8590 | 9/14 | 6/14 | 66.9 | 79.0 | 32.93 | 66.07 |

### Integrated Champion Mechanics (`OptB_Beam_Coupled_FactorGraph`)
1. Expanded FWHM-aware physical fragment vocabulary (`melamine_nh2`, `alkoxysilane_sioc`, `vinyl_fluoride_cf`, `silicate_glass_nbo`, `carboxylic_acid_dimer`, `aryl_ether_ar_o_ar`, `acetal_coc_helical`, `aryl_thioether_cs`, `diaryl_ketone_co`).
2. Two-stage non-greedy Beam Search over continuous NNLS fragment amplitudes with heteroatom MDL parsimony penalty and mutual incompatibility vetoes.
3. Strict `DE_NOVO_HYPOTHESIS_ONLY` epistemic quarantine preserved with zero leakage into `T3`/`T4`.

---

## 4. Tournament 3 — Stage 5.2 Composite Peeling & Calibrated 50-Archetype Ontology (`spectroscopic_ontology.py`, `epistemic_engine.py`)

### Root Physical Bottleneck
On real `FF DATA`, five in-ontology materials (`H5-03` Soda-Lime Glass, `D009` Al(OH)3, `A1-44/45/46` LCP, `B4-03/04` DEHP/DIBP phthalate, and real composites `A1-12` MBS, `F04-04` BA+Epoxy, `B2-01` NR+Talc+Silica) dropped to `T1`/`T2` because Top-1 sequential peeling locked onto a composite's wrong primary peak or missed broad amorphous/crystal-field band widths. Naively adding Joint Top-K peeling (`OptB`/`OptC`) introduced `1` pure false-composite and `1` OOD leak (`53.55` points).

### Scoring Rubric
`Tournament_Score = 0.25*Axis1 + 0.15*Axis2 + 0.25*Axis3 + 0.20*Axis4 + 0.15*Axis5 - 8*Pure_FalseComp - 12*OOD_Leaks` (`n = 43` benchmark cases across 5 axes).

### Head-to-Head Results

| Method | Axis 1 In-Ont Rec (%) | Axis 2 Real Comp (%) | Axis 3 Real Mix (%) | Axis 4 Pure Spec (%) | Axis 5 OOD Quar (%) | Pure False Comp (n) | OOD Leaks (n) | Mean Runtime (ms) | Tournament Score |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **`OptD_HardenedJointTopK` (Champion)** | **71.4** | **80.0** | **50.0** | **100.0** | **100.0** | **0** | **0** | 123.60 | **77.36** |
| `OptA_PhysicsBands_Top1Peel` | 57.1 | 80.0 | 33.3 | 100.0 | 100.0 | 0 | 0 | 109.28 | 69.62 |
| `Baseline_v120` | 0.0 | 80.0 | 33.3 | 100.0 | 100.0 | 0 | 0 | 72.50 | 55.33 |
| `OptB_JointTopK_BeerLambert` | 71.4 | 80.0 | 50.0 | 91.7 | 85.7 | 1 | 1 | 126.52 | 53.55 |
| `OptC_JointTopK_EnergyGate` | 71.4 | 80.0 | 50.0 | 91.7 | 85.7 | 1 | 1 | 120.93 | 53.55 |

### Integrated Champion Mechanics (`OptD_HardenedJointTopK`)
1. Preserves exact **50 archetypes / 31 families** invariant (synced to `web/spectra-axiom-studio.html` and C11 `libspectra_axiom_core.so`).
2. Calibrated 5 physics band definitions (`calcium_carbonate_caco3`, `inorganic_silicate` with broad `min_fwhm=65.0` Si-O + sharp `914 cm^-1` Kaolin Al-OH discriminator so `kaolin_clay` retains `T4` margin, `metal_hydroxide_ath`, `phthalate_plasticizer` with branched-alkyl bands only, `lcp_aromatic_polyester`).
3. Added Stage 5.2C `_attempt_hardened_joint_topk_peeling` gated by Popperian F1 primary anchor checks, pure-host anti-overpeeling guard, and T1 branch guard (`composite_hyp is None`).

---

## 5. Tournament 4 — Matrix-Aware Process Gauges (4A) & Non-Linear Small-N Quant Calibration (4B) (`quant_assay.py`)

### Part 4A: Industrial Process Gauges (`n = 247` Real `FF DATA` + 2 Aged Polyolefin Controls)
`Part4A_Score = 40*(Aged_TP/2) + 30*(Valid_PE/4) + 30*max(0, 1 - total_spurious/40)`.

| Method | Spurious PE on PI/PES (n) | Valid PE Cryst >15% | Spurious CI Hint (n) | Spurious CI Auto (n) | Spurious HI Native/No-CH (n) | Spurious Epoxy Auto (n) | Aged Polyolefin TP | Part 4A Score |
|---|---:|---|---:|---:|---:|---:|---|---:|
| **`OptB_PhysicsMatrixAware` (Champion)** | **0** | **4/4** | **2** | **4** | **0** | **0** | **2/2** | **95.50** |
| `OptA_TokenBoundary` | 0 | 1/4 | 0 | 1 | 0 | 6 | 2/2 | 72.25 |
| `Baseline_v120` | 7 | 1/4 | 8 | 9 | 37 | 23 | 2/2 | 47.50 |

### Part 4B: Small-N Quantitative Calibration (`4` Linear + Stray-Light/Binary Saturation Datasets)
`Part4B_Score = max(0, 60 - 10*Mean_Test_RMSEP) + 0.30*min(Mean_CI95_Cov, 100) - 0.8*max(0, 90 - Mean_CI95_Cov) + max(0, 10 - 0.5*Mean_CI95_Width)`.

| Method | Mean Test RMSEP (wt%) | DS1 Linear RMSEP (wt%) | DS2 Stray-Light Sat RMSEP (wt%) | DS3 PE+CaCO3 RMSEP (wt%) | DS4 PP+SiO2 RMSEP (wt%) | Mean 95% CI Cov (%) | Mean 95% CI Width (wt%) | Part 4B Score |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| **`OptB_PhysicsRational_AutoLOO` (Champion)** | **0.381** | **0.320** | **0.335** | **0.420** | **0.451** | **98.3** | **2.35** | **94.51** |
| `OptA_AutoLOO_Poly12_BandRatio` | 0.437 | 0.295 | 0.358 | 0.646 | 0.451 | 100.0 | 7.78 | 91.74 |
| `Baseline_Spectral_Ridge` | 0.999 | 0.601 | 0.724 | 1.933 | 0.739 | 100.0 | 17.63 | 81.19 |
| `Baseline_Linear_BandRatio` | 1.813 | 1.559 | 1.768 | 2.094 | 1.832 | 100.0 | 26.75 | 71.87 |

---

## 6. Refreshed Production Verification (`n = 247` Real `FF DATA` & Full Regression Suite)

End-to-end execution of integrated `v1.2.1` across all `n = 247` real Bruker OPUS files completed in **44.51 s** (mean **176.69 ms/spectrum**, p95 **233.63 ms/spectrum**, `0` crashes):

| Verdict Tier | Baseline `v1.2.0` (n) | Champion `v1.2.1` (n) | Delta (n) |
|---|---:|---:|---:|
| `T4_EXACT_SPECIES` | 89 | 91 | +2 |
| `T3_POLYMER_FAMILY` | 77 | 62 | -15 |
| `T3_COMPOSITE_BLEND` | 27 | 55 | +28 |
| `T2_CHEMICAL_SUBCLASS` | 37 | 24 | -13 |
| `T1_DE_NOVO_STRUCTURAL_SKETCH` | 17 | 15 | -2 |
| `T0_INACTIVE_OR_NOISE` | 0 | 0 | 0 |
| **Total Actionable (`T3` + `T4`)** | **193 (78.1%)** | **208 (84.2%)** | **+15 (+6.1 pp)** |

- **Notable Real-Factory Recoveries:** `H5-03_Soda-Lime Slide Glass` (`T1 -> T4 inorganic_silicate`), `D009_Aluminum_Hydroxide` (`T2 -> T4 metal_hydroxide_ath`), `A1-44/45/46 LCP` (`T2/T3 -> T4 lcp_aromatic_polyester`), `B4-03/04 DEHP/DIBP` (`T2/T3 -> T4 phthalate_plasticizer`), `A1-12_MBS(PMMA+BS)` (`T2 -> T3_COMPOSITE_BLEND`), `F04-04_DA-829A(BA+Epoxy)` (`T2 -> T3_COMPOSITE_BLEND`), `B2-01_NR+Talc+Silica` (`T2 -> T3_COMPOSITE_BLEND`).
- **Live Real-Factory Gauge Audit (`v1.2.1`):** `spurious_pe_on_pi_pei_pes = 0`, `spurious_hi_inorganic_noch = 0`, `spurious_epoxy_auto = 0`; `A1-01_PE(Polyethylene).0` Zerbi crystallinity = `32.3%` (`applicable=True`), `A1-14_m-PPE` = `False` (`0` substring collision).
- **Hard Invariants Verified:** `50` archetypes, `31` families, `0` missing 4-language diagnostic keys (`vi`/`en`/`ja`/`zh`), `0` external URLs, C11 ABI `10200` parity, and `78/78` pytest tests passing (`0` regressions).
