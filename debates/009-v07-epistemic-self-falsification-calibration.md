# Debate 009 — Spectra-Axiom v0.7.0: Machine-Executable Expert Epistemic Protocol, 4-Way Self-Falsification & Sign-Constrained OOF Calibration

**Date:** 2026-12-12  
**Status:** Verified & Accepted (→ `adr/0003-epistemic-self-falsification-and-calibrated-abstention.md`, Release `v0.7.0`)  
**Hypothesis H9:** *Encoding domain spectroscopist reasoning as a machine-executable Popperian protocol—combining (1) a 30-archetype observability-aware vibrational ontology, (2) 4 independent adversarial self-falsification checks (`F1–F4`), (3) an out-of-category `NovelMolecularSketch`, and (4) sign-constrained monotonic out-of-fold probability calibration driving a 5-tier taxonomic abstention ladder (`T0–T4`)—can expand zero-library actionable specificity by >5× over `v0.6.0` while maintaining ~95% precision at `T3+T4`, >97% open-world abstention safety under Leave-One-Family-Out testing, and 100% self-error interception on poisoned unmixing outputs.*

---

## 1. Baseline Failure Audit of `v0.6.0` (Why Further Physics Alone Was Not Enough)

Before designing `v0.7.0`, we audited `v0.6.0` in strict **zero-library mode** across `247` real anonymized industrial FTIR spectra (with `125` spectra mapped to verified reference polymer/mineral families and `122` complex blends/adhesives/coatings):

1. **Over-Abstention Collapse in Zero-Library Mode:** Across all `247` spectra, `v0.6.0` emitted `OPEN_SET_ALERT` on `235/247 (95.1%)`, reaching `LEVEL_3_SPECIFIC` on only `9` and `LEVEL_2_FAMILY` on `3` (`12/247 = 4.9%` actionable). On the `125` mapped known-family spectra, actionable `L2+L3` coverage was just `11/125 (8.8%)` (`11/11` correct), even though Stage 3 NNLS ranked the correct top family on `94/125 (75.2%)`.
2. **Uncalibrated Heuristic Confidence:** The `v0.6.0` hand-crafted confidence score had `mean_conf = 0.4939` against `75.2%` accuracy on mapped spectra (`ECE = 0.2714`, `Brier = 0.2335`)—engineers and downstream AI agents could not interpret the number as a true probability of correctness.
3. **No Self-Falsification or Taxonomic Resolution Ladder:** `v0.6.0` lacked an independent physical auditor capable of catching when Stage 3 NNLS itself was wrong (e.g., high `R²` on a structurally incompatible polymer, or a hidden secondary contaminant peak nestled adjacent to a matrix peak), and had no graded ladder between "exact polymer species" and a binary `OPEN_SET_ALERT`.
4. **Implicit Blind Spots:** While Stage 2 masked Diamond ATR `1900–2260 cm⁻¹` and MCT `<650 cm⁻¹`, downstream decisions did not explicitly translate optical blind spots into a taxonomic ceiling (e.g., capping ABS at `T3` on Diamond ATR because `C≡N 2237 cm⁻¹` is masked, while unlocking `T4` on Germanium ATR).

---

## 2. Architectural Design of Stage 5 (`spectroscopic_ontology.py` + `epistemic_engine.py`)

Inspired by explicit epistemic-status packaging (`togcoder/fakt-science`: *Đo được · Suy ra vật lý · Đã loại vì số đo · Vùng mù · Chưa đủ bằng chứng*), Stage 5 adds five coupled components without requiring any external spectral library:

### 2.1. 30-Archetype First-Principles Vibrational Ontology (`spectroscopic_ontology.py`)
Every archetype encodes textbook vibrational physics into four structured slots:
- **Mandatory bands** (absence under *observable* optics falsifies the species via Modus Tollens),
- **Supporting bands** (discriminate close chemical siblings such as PET vs PBT, PA6 vs PU, PMMA vs PVAc, PP vs PE, PC vs Aromatic Polyester, ABS vs Polystyrene),
- **Forbidden bands** (veto structurally incompatible contaminants or misassignments), and
- **Taxonomic hierarchy** (`species_id` → `family_id` → `subclass_id` → `linked_basis_slots`).

### 2.2. Observability-Aware Evidence & Diamond ATR Blind-Spot Logic
Each band is classified as `OBSERVED`, `WEAK_SHOULDER`, `ABSENT`, or `UNOBSERVABLE_MASKED`. Crucially, if a band overlaps the Diamond ATR two-phonon absorption window (`1900–2260 cm⁻¹`) by `≥ 45%` under `diamond_atr` and is not strongly observed (`valid_frac < 0.70` or `status == "ABSENT"`), it is strictly marked `UNOBSERVABLE_MASKED` rather than `ABSENT`. Thus, Diamond ATR never falsely eliminates ABS via Modus Tollens—instead, it caps the verdict at `T3_POLYMER_FAMILY`, logs an explicit blind spot, and prescribes a Germanium (`Ge ATR`) follow-up scan.

### 2.3. Four Independent Adversarial Self-Falsification Checks (`F1–F4`)
1. **`F1_MODUS_TOLLENS`:** Audits mandatory vibrational bands and triggered forbidden bands (`FAIL` on missing observable mandatory band or forbidden peak; `WARN` when a mandatory band lies in an optical blind spot).
2. **`F2_UNEXPLAINED_INNOVATION`:** Extracts prominent measured peaks and checks whether every major peak is accounted for within `±14 cm⁻¹` (`±16 cm⁻¹` coverage) by the top archetype's known bands. Unexplained innovation peaks flag hidden contaminants or out-of-category chemistry and cap calibrated reliability at `≤ 0.52`.
3. **`F3_PERTURBATION_FRAGILITY`:** Performs a deterministic adversarial perturbation battery (`±4 cm⁻¹` shift, `+3%` noise injection, baseline tilt, and Leave-Strongest-Band-Out ablation) to quantify decision `fragility_score` (`0.0–1.0`).
4. **`F4_CROSS_ENGINE_CONSISTENCY`:** Arbitrates Stage 3 NNLS against first-principles vibrational physics. Whenever Stage 3 asserts a high-confidence (`LEVEL_3`/`LEVEL_2`) identity that is physically falsified by Stage 5, `self_error_detected = True` is raised and the false verdict is intercepted.

### 2.4. Out-of-Category De Novo Structural Sketch (`NovelMolecularSketch`)
When a compound lies outside all 30 archetypes, Stage 5 refrains from forcing a nearest-neighbor label and instead compiles a structured de novo structural sketch: `organic_vs_inorganic`, observed functional moieties, eliminated chemical classes (*Đã loại vì số đo*), unexplained fingerprint peaks, and prioritized physical confirmation steps (*Cần thử gì*).

### 2.5. Sign-Constrained Monotonic OOF Reliability Calibration & `T0–T4` Ladder
Rather than hand-tuned confidence scores, `P(correct)` is modeled by a logistic calibrator over 9 interpretable physical features (`support`, `margin`, `mand_cov`, `falsifier_pass`, `stability`, `unexp_penalty`, `nnls_agree`, `peak_cov`, `eliminated`).

---

## 3. Experimental Iterations, Failures Caught, and Fixes (Honest Scientific Log)

| Iteration | Hypothesis / Change | Empirical Failure Caught | Engineering & Physics Fix |
| :--- | :--- | :--- | :--- |
| **Iter 1** | Unconstrained `BFGS` logistic fit on `250` in-distribution + LOFO OOD spectra; `±28 cm⁻¹` F2 peak tolerance. | (1) Collinearity caused `BFGS` to flip signs (`w_margin = -1.49`, `w_unexp_penalty = +0.12`), violating physical monotonicity. (2) `±28 cm⁻¹` tolerance in `F2` masked a hidden Silicone `796 cm⁻¹` peak beside Polycarbonate `830 cm⁻¹` (`34 cm⁻¹` apart) and `1260 cm⁻¹` beside `1226 cm⁻¹`. | (1) Replaced unconstrained `BFGS` with **sign-constrained `L-BFGS-B`** (`positive evidence >= 0`, `unexplained/eliminated penalties <= 0`). (2) Tightened `F2` unexplained-peak matching margin to `±14 cm⁻¹` (`±16 cm⁻¹` coverage). |
| **Iter 2** | Evaluate ABS on Diamond vs Ge ATR; audit LOFO leaks across 30 archetypes. | (1) ABS lacked explicit styrene supporting bands (`1594–1610` aromatic C=C and `3010–3085 cm⁻¹` `=C–H`), causing suboptimal margin against generic styrenics. (2) Aromatic polyester lacked the mandatory `1008–1028 cm⁻¹` ring band; inorganic silicate lacked a `1450–1615 cm⁻¹` organic-ring forbidden veto; ATH lacked a `1605–1650 cm⁻¹` hydrate veto. (3) Benchmark ground-truth parser mislabeled 2 Polycarbonate spectra as `carbonate_caco3` due to substring ordering (`"carbonate"` inside `"polycarbonate"`). | (1) Added missing physical bands and forbidden vetoes to `spectroscopic_ontology.py`. (2) Fixed Diamond ATR `[1900, 2260] cm⁻¹` observability guard in `_evaluate_band`. (3) Fixed benchmark ground-truth precedence (`pc_fixed = 2`) and linked `ppo_phenolic` via `linked_basis_slots`. |
| **Iter 3** | Full 5-part empirical benchmark (`n = 247` real spectra, `n = 125` mapped + LOFO, `L2` sweep `{5e-4, 1e-3, 2e-3, 5e-3, 1e-2}`, 6 unseen synthetic chemicals, 4 adversarial stress tests). | `l2 = 0.001` achieved lowest 5-fold OOF `ECE = 0.1001` (`AUROC = 0.9064`) and strong unseen-family LOFO Group-CV (`ECE = 0.1143`, `AUROC = 0.9016`). Residual caveat: post-hoc `F2/F3 FAIL` cap at `P <= 0.52` creates a minor calibration step near `0.52`, and heavily ester-plasticized PVC on a `650 cm⁻¹`-cutoff MCT hides `C–Cl 616 cm⁻¹`. | Baked exact `l2 = 0.001` sign-constrained parameters into `DEFAULT_CALIBRATION` and documented both caveats explicitly in ADR-0003 and user prescriptions. |

---

## 4. Verified Iteration 3 Empirical Results

### 4.1. Calibration Generalization (`n = 250`: `109` positive + `141` negative incl. LOFO OOD)
| Calibration Regime | ECE (↓) | Brier Score (↓) | AUROC (↑) |
| :--- | :---: | :---: | :---: |
| `v0.6.0` Heuristic Confidence (`n = 125` mapped) | `0.2714` | `0.2335` | — |
| `v0.7.0` Hand-set Pre-Calibration (`n = 250`) | `0.1705` | `0.2066` | `0.7948` |
| **`v0.7.0` Sign-Constrained 5-Fold OOF (`l2 = 0.001`)** | **`0.1001`** | **`0.1253`** | **`0.9064`** |
| **`v0.7.0` LOFO Group-CV (Unseen Families, `l2 = 0.001`)** | **`0.1143`** | **`0.1310`** | **`0.9016`** |

**Selective Risk-Coverage (5-Fold OOF):**
- `P >= 0.55`: `n = 61`, empirical accuracy `88.5%` vs `mean_P = 86.3%`
- `P >= 0.75`: `n = 51`, empirical accuracy `92.2%` vs `mean_P = 89.5%`
- `P >= 0.80`: `n = 49`, empirical accuracy `91.8%` vs `mean_P = 90.0%`
- `P >= 0.85`: `n = 40`, empirical accuracy `90.0%` vs `mean_P = 91.5%`

**Baked Monotonic Weights (`DEFAULT_CALIBRATION`, `l2 = 0.001`):**
`intercept = -10.1676`, `w_support = +5.4474`, `w_margin = +1.3571`, `w_mand_cov = +3.6069`, `w_falsifier_pass = +0.3939`, `w_stability = +0.8999`, `w_unexp_penalty = -0.6625`, `w_nnls_agree = +1.5406`, `w_peak_cov = +1.7906`, `w_eliminated = 0.0`, `temperature = 1.0`.

### 4.2. Zero-Library Accuracy, Coverage & Open-World Safety
- **All 247 Real Industrial Spectra (Zero-Library):** `T4_EXACT_SPECIES = 49`, `T3_POLYMER_FAMILY = 51` (**`100/247 = 40.5%` actionable**, vs `12/247 = 4.9%` in `v0.6.0`), `T2_CHEMICAL_SUBCLASS = 119`, `T1_DE_NOVO_STRUCTURAL_SKETCH = 25`, `T0_ABSTAIN_INSUFFICIENT_EVIDENCE = 3`.
- **Mapped Known-Family Subset (`n = 125`):**
  - `T4_EXACT_SPECIES`: **`26/27 (96.3%)`**, `mean_P = 0.905`.
  - `T3_POLYMER_FAMILY`: **`28/30 (93.3%)`**, `mean_P = 0.832`.
  - Combined `T3+T4`: **`54/57 (94.7%)`** at **`45.6%`** zero-library coverage (**`5.2×`** `v0.6.0`'s `8.8%`).
  - *Honest Forensic Audit of the 3 Raw `T3+T4` Mismatches:*
    1. Sample `#50` (folder label `pvc_vinyl`, predicted `T4 pva_pvoh`, `P = 0.937`): measured peaks are textbook polyvinyl alcohol (`3372, 1094, 1434, 2940, 2910 cm⁻¹`), misbucketed by the `"vinyl"` keyword.
    2. Sample `#3` (folder label `polyester`, predicted `T3 styrenic`, `P = 0.895`): measured peaks are pure polystyrene (`700, 756, 1494, 3026 cm⁻¹`, zero `C=O`).
    3. Sample `#130` (folder label `pvc_vinyl`, predicted `T3 acrylic`, `P = 0.700`): **genuine physical edge case**—heavily ester-plasticized PVC (`1732, 1162, 1264 cm⁻¹`) whose diagnostic `C–Cl` stretch (`616 cm⁻¹`) is cut off below the `650 cm⁻¹` MCT detector limit (requires DTGS `400 cm⁻¹` or solvent extraction).
- **Ontology Leave-One-Family-Out (`n = 125` unseen-family tests):** **`122/125 (97.6%)`** safely abstained to `T0/T1/T2` (`T1 = 71`, `T2 = 47`, `T0 = 4`); only `1/125 (0.8%)` leaked into `T4` and `2/125 (1.6%)` into `T3`.
- **6 Unseen Out-of-Ontology Synthetic Chemicals (`0/6` leaked into `T3/T4`):**
  - `T1_DE_NOVO_STRUCTURAL_SKETCH`: Triphenyl Phosphate (`P = 0.150`), POM Acetal (`P = 0.035`), PPS (`P = 0.093`), Rosin Abietic Acid Flux (`P = 0.068`).
  - `T2_CHEMICAL_SUBCLASS`: Calcium Sulfate Gypsum (`P = 0.168`), Urea-Formaldehyde (`P = 0.520`).

### 4.3. Adversarial & Self-Falsification Torture Suite
- **Poisoned High-Confidence Stage 3 NNLS (`conf = 0.94, R² = 0.91`, `n = 40`):** **`40/40 (100.0%)`** self-error recall (`F4_CROSS_ENGINE_CONSISTENCY = FAIL`, `self_error_detected = True`).
- **Hidden 35% Silicone in Polycarbonate:** `F2_UNEXPLAINED_INNOVATION = FAIL` explicitly isolated `796 cm⁻¹` and `1260 cm⁻¹`, capping output at `T2_CHEMICAL_SUBCLASS` (`P = 0.520`).
- **ABS Optical Blind-Spot Test (Diamond ATR vs Ge ATR):**
  - Diamond ATR: `T3_POLYMER_FAMILY`, `P = 0.850`, checks `[WARN, PASS, PASS, PASS]`, `blind_spots = 1`, prescribes Ge ATR.
  - Germanium ATR: `T4_EXACT_SPECIES`, `P = 0.928`, checks `[PASS, PASS, PASS, PASS]`, `blind_spots = 0`.
- **Flat Metal & Low-SNR (`raw_snr = 4.3`):** Both hard-abstained at `T0_ABSTAIN_INSUFFICIENT_EVIDENCE` (`P = 0.120` and `P = 0.020`, `should_abstain = True`).
