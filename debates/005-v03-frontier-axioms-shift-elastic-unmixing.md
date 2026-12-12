# Debate 005 — Pushing to the Research Frontier (`v0.3.0`): First-Principles Axioms, Shift-Elastic Peak-Pursuit Unmixing & Split-Conformal Calibration

> **Status:** Verified on `n = 247` real industrial FTIR spectra (strictly local QC dataset; zero proprietary spectra committed to this repository).

## 1. Why `v0.2` Was Not Enough for a Frontier Spectroscopy Lab

Our `v0.2` release proved that a compact, library-free, law-driven pipeline (`arPLS` + mask-aware Level 1 rules + class-capped NNLS) can parse `247/247` real Bruker OPUS / JCAMP-DX `.0` files offline in ~120 ms and unmix common composites (`Rec PP + Mica`, `PC + PET`). However, pushing the lab to the frontier revealed four structural bottlenecks where even commercial HQI search libraries fail:

1. **Low-Area Sharp Minor Components:** A sharp diagnostic ring peak such as monosubstituted styrene (`700 cm⁻¹`, FWHM ≈ 14 cm⁻¹) carries tiny global L2 variance (`ΔR² ≈ 0.003–0.015`) inside a PMMA or PC matrix (`MS`, `MABS`, `PC+ABS`). Pure variance-driven NNLS skips it unless residual peak pursuit is explicitly coupled into support selection.
2. **H-Bonding & ATR Dispersion Micro-Shifts (`±2 to ±6 cm⁻¹`):** Blend intermolecular interactions and refractive-index dispersion shift peaks by 2–6 cm⁻¹, creating bipolar shift-ripples that degrade rigid-grid NNLS.
3. **Zero-Library Process Diagnostics & Never-Before-Seen Unknowns:** Commercial libraries treat uncured vs. cured methacrylate SGA adhesives, surface paraffin wax bloom, hydrocarbon oxidation, and metal soaps (`Copper Stearate`) as opaque lookup strings rather than verifiable physical-chemistry states.
4. **Cross-Stage Leakage & Uncalibrated Thresholds:** Without physical slot gates (`Stage 2 + Axioms → Stage 3`), `Al(OH)₃` can absorb broad organic/aqueous O–H envelopes and `PTFE` can partially fit silicate glass (`1150–1220 cm⁻¹`).

---

## 2. The `v0.3.0` Frontier Architecture

| Stage | Module | Frontier Mechanism |
| --- | --- | --- |
| **Stage 1** | `opus_io.py` | Magic-byte binary OPUS vs. ASCII JCAMP-DX `.0` routing, `arPLS` baseline, narrow `2295–2395 cm⁻¹` CO₂ mask preserving `2245–2295 cm⁻¹` free isocyanate, explicit Diamond ATR mask. |
| **Stage 2** | `rules_l1.py` | 14 local-peak prominence + relative-height + FWHM + veto functional-group rules with `truncated_verification` detector-cutoff handling (`≤ 0.65` cap). |
| **Stage 2.5 (NEW)** | `axioms.py` | **First-Principles Spectroscopic Axiom Engine (Zero Library):** Hooke/resonance carbonyl electronic ruler (`1776` carbonate → `1746` triglyceride → `1724` acrylate/polyester → `1694–1704` carboxylic acid → `1652` amide → `1584` metal carboxylate salt); `CH₂/CH₃` & `720 cm⁻¹` crystallinity; `cis =C–H 3004 cm⁻¹`; **interference-free methacrylate SGA cure triad** (`1638 cm⁻¹ C=C` + `1298 cm⁻¹` conjugated ester + `814 cm⁻¹ =CH₂` wag + `+8 to +10 cm⁻¹ C=O` blue-shift, immune to urethane/amide `1640 cm⁻¹` overlap); **razor-sharp `2848–2852 cm⁻¹` symmetric `CH₂` surface paraffin wax bloom detector**; broad-carbonyl + broad-OH hydrocarbon oxidation alert; de novo chemical family deduction. |
| **Stage 3 (UPGRADED)** | `unmix.py` | **Cross-Stage Physics Slot Gates** (`Al(OH)₃`, `PTFE`, `PDMS`, `CaCO₃`, `Silicate`, `Polyolefin`, `Polyamide`) + **Dual-Criterion Peak-Pursuit NNLS** (global `ΔR² ≥ 0.035` OR `≥ 38%` elimination of any non-ripple residual peak `≥ 0.16·y_max` with `ΔR² ≥ 0.003`) + **Bounded `±6 cm⁻¹` Shift-Elastic Alignment** reporting per-component `δ (cm⁻¹)`. |
| **Stage 4 (UPGRADED)** | `unmix.py` | **5-Way Residual Triage** (`EXPLAINED`, `AQUEOUS_MOISTURE`, `CELLULOSE_POLYSACCHARIDE`, `BIOLOGICAL_PROTEIN_LIPID`, `OXIDATION_CARBONYL`, `UNKNOWN_CONTAMINANT`) + **Split-Conformal Risk Control** (`ConformalCalibrator`, nonconformity score `s = (1 - R²) + 0.5 · unexp_peak_ratio`) + strictly post-hoc BOM verification. |

---

## 3. Quantitative Benchmark Results (`n = 247` Real Industrial Spectra, Strictly Held-Out)

All mixture and foreign-contaminant tests were evaluated against a strictly pure 21-atom reference basis (zero mixtures, zero adhesives, zero foreign spectra in basis).

### 3.1 Unseen Polymer Blends & Composites (`v0.2` → `v0.3`)

| Unseen Industrial Sample | `v0.3` Decision | `R²` | Unmixed Components & Peak-Pursuit Evidence |
| --- | --- | --- | --- |
| `MS (PMMA + PS)` | `LEVEL_3_SPECIFIC` | `0.936` | **PMMA 83% (`δ=-2 cm⁻¹`) + PS 17%** *(Eliminated 53% of residual `700 cm⁻¹` peak)* |
| `MABS (PMMA + ABS)` | `LEVEL_3_SPECIFIC` | `0.975` | **PMMA 86% (`δ=-2 cm⁻¹`) + ABS 14%** *(Eliminated 68% of residual `702 cm⁻¹` peak)* |
| `PC + ABS` | `LEVEL_3_SPECIFIC` | `0.981` | **PC 90% (`δ=-2 cm⁻¹`) + PS/Styrenic 10%** *(Eliminated 77% of residual `700 cm⁻¹` peak)* |
| `PC + PET` | `LEVEL_3_SPECIFIC` | `0.979` | **PC 52% + Aromatic Polyester 36%** (+ minor `1734 cm⁻¹` ester contribution) |
| `Rec PP-(GF25+PD15)` (3 lots) | `LEVEL_3_SPECIFIC` | `0.961–0.972` | **PP (50–78%) + Mica Al-Silicate (22–50%)** |
| `Rec PP-(GF)` unground pellet | `LEVEL_3_SPECIFIC` | `0.962` | **PP 100%** (physically consistent with ATR glass-fiber opacity) |
| `TPVC (PVC + Plasticizer + CaCO₃)` | `OPEN_SET_ALERT` | `0.870` | **CaCO₃ 58% + DOP/DEHP 27%** (correctly flags absent PVC instead of false pass) |

> **Unexpected QA Discovery During Benchmarking:** First-principles spectral inspection automatically revealed that one archive reference labeled plain `PMMA` actually contained a strong styrenic aromatic signature (`700 cm⁻¹ = 0.400`, `1495 cm⁻¹ = 0.341`, `3030 cm⁻¹ = 0.353`) — decomposed by `v0.3` as `PMMA 76% + ABS 17%` *(84% drop at `702 cm⁻¹`)* — while one `PC` reference was optically saturated transmission vs. the clean ATR `PC` replicate (`700 cm⁻¹ = 0.016`). This validates automated physical purity auditing when building local QC bases.

### 3.2 Zero-Library Process State & Contaminant Benchmarks

- **Methacrylate SGA Cure State (`n = 24` industrial adhesive samples across 8 commercial formulas):**
  - Cured adhesives: **`8/8` (`100.0%`)**, including urethane/amide-modified formulations where `1640 cm⁻¹` persists post-cure (`1298`/`814 cm⁻¹` + `C=O` blue-shift triad cleanly resolves them).
  - Uncured Part A & Part B monomers: **`16/16` (`100.0%`)**.
- **Surface Paraffin Wax Bloom (`WAX+` surface layers):** **`5/5` (`100.0%`)** recall via sharp symmetric `CH₂` (`2848–2850 cm⁻¹`, `FWHM = 7.0–16.3 cm⁻¹`).
- **Hydrocarbon Oxidation Alert across all `247` spectra:** **`1/247`** (`100%` precision, `100%` recall — solely `Oxidized Squalene`, zero false alarms across all 246 non-oxidized spectra including fresh `Squalene`).
- **Zero-Library De Novo Deduction on Unseen Unknowns:** Correctly deduced `Metal Stearate / Soap` (`1584 cm⁻¹ COO⁻`), `Long-Chain Fatty Carboxylic Acid` (`1704 + 946 + 720 cm⁻¹`), `Resin Carboxylic Acid / Rosin Flux` (`1694 + 952 cm⁻¹`), `Triglyceride Lipid / Oil` (`1746 + cis 3004 cm⁻¹`), `Cellulose / Paper`, `Aqueous Solution`, `Amide / Biological Protein`, `Metal Hydroxide Al(OH)₃`, and `Far-IR Metal Oxides (Al₂O₃ / TiO₂ / MgO)`.
- **Open-Set Contaminant Screening (`n = 80` real factory foreign contaminants):** **`76/80` (`95.0%`)** flagged across all 5 triage dispositions (`25` Biological/Protein/Lipid, `16` Unknown Contaminant, `13` Aqueous/Moisture, `12` Cellulose/Polysaccharide, `10` Oxidation/Carbonyl); non-flagged items correspond to pure PE packaging (`R² = 1.000`) and saturated hydrocarbon petrolatum/sebum (`R² = 0.951–0.963`).
- **Split-Conformal Risk Control (`α = 0.05`, `n_cal = 23` held-out pure + synthetic 2-component blends):** **`7/7` (`100.0%`)** empirical coverage on held-out pure replicates and **`10/10` (`100.0%`)** coverage on real unseen factory polymer blends.
- **Runtime Performance (`n = 247`):** Stage 2 + 2.5 + 3 + 4 median **`17.90 ms`**, p95 **`24.75 ms`**, max **`28.23 ms`** per spectrum on CPU (100% offline).

---

## 4. Next Frontier (`v0.4` Roadmap)

1. **Automated Basis Purity Auditor:** Warn QC engineers inside the 1-Click Basis Builder when a candidate reference `.0` file shows optical saturation or unexpected secondary functional groups (e.g., aromatic `700 cm⁻¹` inside a nominal PMMA reference).
2. **Rust + Tauri v2 Native Green App (`ADR-0002` Stage B):** Port the frozen `v0.3–v1.0` math core to a ~8 MB native Windows 11 binary verified against Python Golden Reference Vectors (`< 1e-6`).
