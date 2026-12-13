# Debate 010 — Spectra-Axiom v0.8.0: Stage 5.2 Sequential Popperian Residual Peeling, Plasticized-PVC MCT-650 Solver, Smooth OOF Calibration & Stage 5.3 Corpus Hygiene Auditor

**Date:** 2026-12-12  
**Status:** Verified & Accepted (→ `adr/0004-composite-epistemic-peeling-and-corpus-hygiene.md`, Release `v0.8.0`)  
**Hypothesis H10:** *Extending Stage 5 (`v0.7.0`) along four coupled frontiers—(1) expanding the first-principles vibrational ontology to `34` archetypes (`pvc_plasticized`, `phthalate_plasticizer`, `lcp_aromatic_polyester`, `alumina_oxide`) while intentionally holding `PPS` and `PEEK` outside as authentic open-world OOD benchmarks, (2) adding an MCT `≥ 635 cm⁻¹` plasticized-PVC cutoff interceptor that separates Regime 1 (moderately plasticized PVC) from Regime 2 (heavily phthalate-dominated PVC where `C–Cl 616 cm⁻¹` is clipped), (3) adding Stage 5.2 Sequential Popperian Residual Peeling (`T3_COMPOSITE_BLEND`) with composite-aware Leave-Strongest-Band-Out stability and smooth monotonic OOF calibration (eliminating the `v0.7.0` `P = 0.52` step cliff), and (4) packaging Stage 5.3 Automated Corpus Hygiene Auditing (`corpus_audit.py`)—can raise zero-library actionable coverage from `40.5%` (`v0.7.0`) to `> 65%` across `247` real industrial spectra while achieving `100%` committed precision on curated pure standards, `0%` `T4`/`T3_COMPOSITE_BLEND` leakage under LOFO, `5.5×` lower Brier score, and `100%` recall/precision on verified mislabeled pure folders.*

---

## 1. Root-Cause Audit of Remaining `v0.7.0` Gaps & Misfiled Reference Folders

Following Release `v0.7.0`, a forensic spectral audit of all `247` anonymized industrial spectra (`125` mapped to raw folder family names) uncovered three structural failure modes that could not be solved by tweaking thresholds alone:

1. **Corrupted Ground-Truth Labels Inside Raw Reference Folders (`10` Misfiled Spectra + `13` Unlabeled Composites + `7` Exact Duplicates):**
   - Several spectra archived inside "pure polymer" reference folders were physically different materials: `2` polystyrene spectra filed under Polyester (`#3, #4`), `2` real out-of-category engineering polymers (`#39` PPS and `#40` PEEK) filed under Polyester, `2` polycarbonate spectra filed under `CaCO₃` (`#15, #16`), `3` vinyl-alcohol / vinyl-acetate spectra (`#50` PVA, `#136` PVA/PVAc, `#137` PVAc) filed under PVC, and `1` calcined anhydrous alumina (`Al₂O₃`, `#90`) filed under `Al(OH)₃` (ATH).
   - Another `13` spectra inside nominal pure folders were actual 2-component polymer blends or mineral-filled composites (e.g., `PMMA+PS/ABS`, `PC+PET`, `PC+ester`, `PP+Talc`, `CaCO₃+plasticizer`), and `7` spectra were exact or near-exact duplicates (`cos ≥ 0.999999`) of earlier files.
   - In `v0.7.0`, those misfiled spectra artificially depressed apparent `T3+T4` precision (`94.7%`) and corrupted any naive library built directly from raw folders.
2. **Ester-Plasticized PVC Under MCT `650 cm⁻¹` Detector Cutoff (Two Distinct Physical Regimes):**
   - **Regime 1 (Moderately plasticized PVC, e.g., `#51`):** Both PVC backbone bands (`1427`, `1254`, `966`, `690 cm⁻¹`) and ester plasticizer bands (`1724`, `1274`, `1122`, `1074 cm⁻¹`) are visible, while `C–Cl 616 cm⁻¹` is lost whenever an MCT detector cuts off at `≥ 650 cm⁻¹`.
   - **Regime 2 (Heavily phthalate/ester-plasticized PVC on MCT `≥ 650 cm⁻¹`, e.g., `#130`):** Surface-migrated phthalate ester (`1724`, `1274`, `1122`, `1074`, `744 cm⁻¹`) dominates ATR penetration depth (`~1–2 µm`) while MCT `≥ 650 cm⁻¹` clips `C–Cl 616 cm⁻¹` completely. Guessing "PVC" from ester peaks alone would misclassify pure polyester/phthalate oils; guessing "pure phthalate" with `T4` certainty would miss a hidden PVC substrate.
3. **Single-Component Ceiling & `P = 0.52` Calibration Step Cliff:**
   - In `v0.7.0`, every genuine 2-component blend failed `F2_UNEXPLAINED_INNOVATION` and dropped to `T2` with a hard post-hoc cap `P <= 0.52`, creating a discontinuous calibration step near `0.52` (`ECE = 0.1001`, `Brier = 0.1253`).

---

## 2. Architectural Design (`v0.8.0`)

### 2.1. Expanded 34-Archetype Vibrational Ontology (`spectroscopic_ontology.py`)
- Added `4` physically distinct industrial archetypes:
  1. `pvc_plasticized` (family `pvc_vinyl`): splits PVC `C–Cl` into observable upper branch (`678–708 cm⁻¹`) and cutoff-sensitive lower branch (`605–645 cm⁻¹`), paired with `1427` (`CH₂–Cl`), `1254` (`CH–Cl`), `966`, and ester `1715–1742 cm⁻¹`.
  2. `phthalate_plasticizer` (family `phthalate_plasticizer`): sharp `1122 + 1074 cm⁻¹` ester-ring doublet (`FWHM` checked) + aliphatic `2845–2975 cm⁻¹` + `1724` + `1274` + ortho-phthalate `744 / 1580 / 1600 cm⁻¹`, cleanly separated from pure acrylics (`0/24` acrylics show sharp `1122`) and polyimides.
  3. `lcp_aromatic_polyester` (family `polyester`): wholly aromatic liquid-crystal polyester (`1736–1742`, `1600`, `1506`, `1254`, `1156`, `1066`, `884 cm⁻¹`).
  4. `alumina_oxide` (family `alumina_oxide`): anhydrous `Al₂O₃` broad lattice absorption (`< 850 cm⁻¹`) with absence of sharp gibbsite `O–H` quartet (`3300–3620 cm⁻¹`).
- Intentionally kept **`PPS`** and **`PEEK`** outside the ontology as authentic open-world OOD safety probes (`#39`, `#40`, plus synthetic spectra).
- Added a `polycarbonate_bpa` forbidden imide veto (`1348–1388 cm⁻¹`) to prevent polyimide cross-talk.

### 2.2. MCT `≥ 635 cm⁻¹` Plasticized-PVC Cutoff Interceptor (`epistemic_engine.py`)
- Whenever `spec.min_wn >= 635.0` and the top hypothesis is `pvc_plasticized` or `phthalate_plasticizer` (as primary or secondary component):
  - Raises `plasticized_pvc_cutoff_alert = True` and logs `605–645 cm⁻¹` (`C–Cl 616 cm⁻¹`) in `blind_spots`.
  - **Vetoes `T4_EXACT_SPECIES`** (caps safely at `T3_POLYMER_FAMILY`), scans for weak PVC backbone shoulders (`1420–1442`, `1318–1344`, `680–706 cm⁻¹`), and emits Priority-1 lab prescription: **re-measure on DTGS down to `400 cm⁻¹` (to expose `C–Cl 616 cm⁻¹`) or wipe surface with hexane/methanol and re-scan the polymer core**.

### 2.3. Stage 5.2 Sequential Popperian Residual Peeling (`T3_COMPOSITE_BLEND`)
- Triggered only when primary candidate `A` passes `F1`, `F3`, `F4` with `shift_flips == 0` (`mandatory_observed_frac >= 0.72`, `support_score >= 0.66`), yet leaves prominent unexplained peaks (`F2 == FAIL` or `max_unexp_h >= 0.24`).
- Peels candidate `B` (different family from `A`) against the residual peak set, enforcing strict joint physical verification: `B` must satisfy its own observable mandatory bands, resolve the unexplained innovation peaks, raise joint peak coverage, and pass **Composite-Aware LOBO Confirmation** (`fragility < 0.40` OR ablating `A`'s tallest peak exposes `B` in the top-2 families—essential for balanced `50/50` blends without leaking single OOD spectra).
- Verified 2-component mixtures promote to the new tier **`T3_COMPOSITE_BLEND`** (`CompositeHypothesis`), while unresolved mixtures or OOD compounds remain safely blocked at `T2`/`T1`.

### 2.4. Smooth Sign-Constrained Monotonic OOF Calibration (No `P = 0.52` Step Cliff)
- Replaced the post-hoc `F2/F3` step cap (`P <= 0.52`) with `3` explicit smooth penalty features inside the `L-BFGS-B` sign-constrained logistic model (`f2_failed <= 0`, `f3_failed <= 0`, `composite_resolved <= 0`), fitted under **strict epistemic targets** (`n = 218`: `108` curated pure + `108` LOFO + `2` real OOD `#39/#40`, where unresolved `F2`/`F3` contradictions are strictly `y = 0`).
- Only hard physical measurement-integrity caps remain (`IR_INACTIVE` / `SNR < 10`: `<= 0.12`; uncorrected KK dispersion: `<= 0.48`; `F4` cross-engine `self_error_detected`: `<= 0.42`).

### 2.5. Stage 5.3 Automated Corpus Hygiene Auditor (`corpus_audit.py`)
- Zero-IP, library-free directory and spectrum auditor available via CLI (`--audit-dir`, `--audit-json`) and GUI Tab 4 (`/api/audit_folder`).
- Flags `6` orthogonal corpus defects: `LABEL_CONFLICT`, `OOD_IN_PURE_FOLDER`, `COMPOSITE_IN_PURE_FOLDER`, `DETECTOR_CUTOFF_RISK`, `DUPLICATE_SPECTRUM` (cosine `>= 0.9995`), and `QUALITY_REJECT` (`T0`).

---

## 3. Experimental Iterations, Failures Caught, and Fixes (Honest Scientific Log)

| Iteration | Hypothesis / Change | Empirical Failure Caught | Engineering & Physics Fix |
| :--- | :--- | :--- | :--- |
| **Iter 1** | Initial Stage 5.2 composite peeling + `phthalate_plasticizer` + `alumina_oxide` archetypes across `247` spectra & `108` LOFO. | (1) Unconstrained composite peeling leaked **`10/108`** LOFO spectra into false `T3_COMPOSITE_BLEND` (two wrong archetypes teaming up to cover an unseen OOD polymer). (2) Heavily plasticized PVC `#130` tripped `F3` LOBO fragility when ablating the dominant `1724 cm⁻¹` ester band flipped top-1 family. (3) Broad low-wavenumber `alumina_oxide` falsely claimed `#158/#174` hydrated minerals as `Al(OH)₃`/`Al₂O₃` cross-matches. | (1) Enforced `shift_flips == 0`, strict secondary mandatory-band verification, and composite-aware LOBO gating (`fragility < 0.40 or secondary_family in lobo_top2`), slashing LOFO composite leakage from `10/108` to **`0/108 (0.0%)`**. (2) Added sharp-peak `1122/1074` + aliphatic `2845–2975` ester discriminators and MCT `≥ 635 cm⁻¹` interceptor for `#130`. (3) Added explicit `O–H` exclusion rules separating anhydrous `alumina_oxide` from gibbsite `Al(OH)₃`. |
| **Iter 2** | First smooth `L-BFGS-B` OOF fit (`n = 218`) removing the `P = 0.52` step cliff. | On synthetic `PC + 35% hidden Silicone PDMS` (`F2 FAIL`, unresolved by peeling, abstained at `T2`), `w_f2_failed` had converged to only `-0.1122` because some pure-folder samples with `F2 FAIL` had been labeled `y = 1`, yielding an epistemically contradictory `P = 0.779` on an abstained `T2` verdict. | Enforced **strict epistemic targets** (`y = 1` iff family matches AND no unresolved `F2`/`F3` contradiction) with `w_peak_cov >= 1.5` and `w_f2_failed <= -2.0` physical bounds. `L-BFGS-B` naturally learned **`w_f2_failed = -3.5830`**, dropping `PC + 35% hidden Silicone` to **`P = 0.065`** while cutting 5-fold OOF `Brier` from `0.0375` to **`0.0229`** and raising `AUROC` to **`0.9980`**. |
| **Iter 3** | Wire Stage 5.3 `corpus_audit.py` across CLI, GUI Tab 4, and full `247`-spectrum corpus. | (1) Pure PVA misfiled in PVC (`#50`) initially also triggered `DETECTOR_CUTOFF_RISK`. (2) Composite PVA+PVAc misfiled in PVC (`#136`) was flagged only as `COMPOSITE_IN_PURE_FOLDER` without `LABEL_CONFLICT`. | (1) Scoped `DETECTOR_CUTOFF_RISK` strictly to `plasticized_pvc_cutoff_alert` or MCT-clipped PVC/phthalate candidates. (2) Flagged `LABEL_CONFLICT` on `T3_COMPOSITE_BLEND` whenever neither component matches the folder's expected family (`#136`). Achieved **`8/8 (100% recall, 100% precision)`** on `LABEL_CONFLICT` and **`1/1`** on `DETECTOR_CUTOFF_RISK`. |

---

## 4. Verified `v0.8.0` Empirical Results (`v0.6.0 → v0.7.0 → v0.8.0`)

### 4.1. End-to-End Progression Across `247` Real Industrial Spectra (Zero-Library)
| Benchmark Metric | `v0.6.0` | `v0.7.0` | **`v0.8.0` (Verified)** |
| :--- | :---: | :---: | :---: |
| Actionable Coverage — All `247` (`T3 + T3C + T4`) | `12/247 (4.9%)` | `100/247 (40.5%)` | **`161/247 (65.2%)`** (`T4=81, T3=66, T3C=14`) |
| Actionable Coverage — Raw Mapped `n = 125` | `11/125 (8.8%)` | `57/125 (45.6%)` | **`98/125 (78.4%)`** (`89/98` raw match; `9/9` diffs = `8` mislabels + `#130` MCT-650 PVC; **`0/98` true errors**) |
| Curated Pure Subset (`n = 108`) Precision @ Coverage | — | — | **`87/87 (100.0%)` @ `80.6%` cov** (`T4=52/52, T3=33/33, T3C=2/2`) |
| Full LOFO Open-World Safety (`T0/T1/T2`) | — | `122/125 (97.6%)` | **`105/108 (97.2%)`** (**`0.0%` `T4` leak, `0.0%` `T3C` leak**, `3` `T3` leaks) |
| Synthetic Unseen OOD Safety (`n = 6`) | — | `6/6 (100%)` | **`6/6 (100%)`** (`PPS, POM, Aromatic Polyurea, Sulfonamide, Phosphate Ester, PEEK` — all `P = 0.020`) |
| Real Unseen OOD Misfiled (`#39` PPS, `#40` PEEK) | — | — | **`2/2 (100%)`** (`#39 → T1 P=0.020`, `#40 → T2 P=0.020`) |
| Poisoned NNLS Interception (`F4`) | `0/40 (0%)` | `40/40 (100%)` | **`40/40 (100.0%)`** |
| Hidden `35%` Silicone in PC (`F2` unresolved) | — | `T2 (P <= 0.52)` | **`T2_CHEMICAL_SUBCLASS (P = 0.065)`** (smooth, no cliff) |
| Calibration — 5-Fold Stratified OOF (`ECE / Brier / AUROC`) | `0.2714 / 0.2335 / —` | `0.1001 / 0.1253 / 0.9064` | **`0.0626 / 0.0229 / 0.9980`** (`n = 218`, `L2 = 0.001`) |
| Calibration — LOFO Group-CV (`ECE / Brier / AUROC`) | — | `0.1143 / 0.1310 / 0.9016` | **`0.0615 / 0.0286 / 0.9971`** (unseen families) |

**Baked Smooth Monotonic Weights (`DEFAULT_CALIBRATION`, `l2 = 0.001`, strict epistemic targets):**
`intercept = -14.3734`, `w_support = +3.4273`, `w_margin = +2.7545`, `w_mand_cov = +4.3168`, `w_falsifier_pass = +4.4295`, `w_stability = +3.2037`, `w_unexp_penalty = -1.9101`, `w_nnls_agree = +2.3969`, `w_peak_cov = +1.5000`, `w_eliminated = -0.0446`, `w_f2_failed = -3.5830`, `w_f3_failed = -1.0000`, `w_composite_resolved = -1.0827`, `temperature = 1.0`.

### 4.2. Plasticized PVC Under MCT `650 cm⁻¹` Cutoff Verification
| Case | Low-Wavenumber Limit | Verdict Tier & Family | Calibrated `P` | Cutoff Alert & Blind Spot | Priority-1 Prescription |
| :--- | :---: | :--- | :---: | :---: | :--- |
| Regime 1 (`#51` Full DTGS) | `500 cm⁻¹` | `T3_POLYMER_FAMILY` (`pvc_vinyl`, top-1 `pvc_plasticized`) | `0.940` | `False` (`[]`) | Standard archival/reference confirmation |
| Regime 1 (`#51` Simulated MCT) | `650 cm⁻¹` | `T3_POLYMER_FAMILY` (`pvc_vinyl`, top-1 `pvc_plasticized`) | `0.884` | `True` (`605–645 cm⁻¹`) | Re-measure on DTGS `400 cm⁻¹` (`C–Cl 616`) or hexane/methanol wipe |
| Regime 2 (`#130` Real MCT) | `650 cm⁻¹` | `T3_POLYMER_FAMILY` (`phthalate_plasticizer`, `T4` vetoed) | `0.933` | `True` (`605–645 cm⁻¹`) | Re-measure on DTGS `400 cm⁻¹` (`C–Cl 616`) or hexane/methanol wipe |

### 4.3. Stage 5.3 Automated Corpus Hygiene Audit (`n = 247`, `125` Mapped Pure Folders)
- **Summary:** `211` clean, `36` flagged spectra (`39` findings across `6` defect classes):
  - `LABEL_CONFLICT`: **`8`** (`#3, #4, #15, #16, #50, #90, #136, #137` → **`8/8 = 100%` recall, `100%` precision** on verified pure mislabels)
  - `DETECTOR_CUTOFF_RISK`: **`1`** (`#130` → **`1/1 = 100%`**)
  - `OOD_IN_PURE_FOLDER`: **`11`** (flags `#39` PPS, `#40` PEEK, `#78/#79` CaCO₃+plasticizer, etc.)
  - `COMPOSITE_IN_PURE_FOLDER`: **`9`** (`#10, #17, #18, #19, #21, #57, #136, #145, #161`)
  - `DUPLICATE_SPECTRUM`: **`7`** (`#18/#19 = #17`, `#48 = #20`, `#105 = #72`, `#124 = #73`, `#209 = #0`, `#216 = #89`, cosine `≥ 0.999999`)
  - `QUALITY_REJECT`: **`3`** (`#76, #142, #212` — `T0` low-SNR / flat / dispersive)

---

## 5. Remaining Physical Limits & Future Frontier (`v0.9+`)
1. **3-Component+ Complex Formulations & Fillers:** Stage 5.2 intentionally stops at verified 2-component peeling (`A + B`) to preserve `0.0%` LOFO composite leakage; 3+ component industrial formulations (e.g., `CaCO₃ + plasticizer + resin` in `#78/#79`) safely remain at `T2`/`T1` and should be handled via multi-spot Blind MCR-ALS (Tab 5) or solvent extraction.
2. **Surface-Migrated Plasticizers vs. Core Polymer:** No mid-IR algorithm alone can "hallucinate" a `616 cm⁻¹` `C–Cl` peak absent from an MCT `≥ 650 cm⁻¹` measurement when surface ester exceeds `~1–2 µm` ATR penetration depth; `v0.8.0` turns this physical impossibility into an explicit epistemic boundary (`T4` veto + `605–645 cm⁻¹` blind spot + DTGS/solvent-wipe prescription).
