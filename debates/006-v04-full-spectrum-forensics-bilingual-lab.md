# Debate 006 — Full-Spectrum Forensics (`500–3800 cm⁻¹`), Microstructure/Aging Diagnostics, Automated Basis Purity Auditing & Bilingual Industrial Lab (`v0.4.0`)

> **Status:** Verified on `n = 247` real industrial FTIR spectra (strictly local QC dataset; zero proprietary spectra or vendor identifiers committed to this repository).

## 1. Motivation: Extracting 100% of the Physics & Binary Telemetry Hidden Inside Every Bruker OPUS `.0` File

Through `v0.3.0`, **Spectra-Axiom** solved multi-component polymer blend unmixing, first-principles chemical axioms, methacrylate SGA curing, surface wax bloom, and open-set contaminant triage inside the standard `650–3600 cm⁻¹` mid-IR window. However, a deep binary and spectral audit of all `n = 247` real factory `.0` files revealed **four under-exploited information layers** still sitting untapped inside every measurement file:

1. **Shop-Floor Nomenclature Gap:** Engineers and QC operators on the production floor think in plain industrial terms (*"Bột tan (Talc)"*, *"Bột đá vôi (CaCO₃)"*, *"Nhựa Mica (PMMA) / Keo SGA"*, *"Xà phòng kim loại / Gỉ muối axit béo"*, *"Nhựa PP tái chế"*) rather than raw IUPAC strings alone.
2. **Untapped Far-IR (`500–645 cm⁻¹`) & High-Frequency Sharp O–H (`3600–3765 cm⁻¹`) Windows:**
   - `48/247` factory spectra reach below `645 cm⁻¹` (down to `500 cm⁻¹`), carrying decisive **C–Cl** (`616 cm⁻¹`, PVC/chlorinated flame retardants), **CF₂ wagging** (`508 cm⁻¹`, PTFE Teflon), **Si–O–Al** (`535 cm⁻¹`, Kaolin), and phthalate ring deformations.
   - All `247/247` spectra extend to `4000 cm⁻¹`, where razor-sharp non-H-bonded hydroxyl peaks (`3600–3765 cm⁻¹`) separate mineral fillers and oxide hydration states that overlap inside the `1000 cm⁻¹` silicate band: **Talc Mg–OH** (`3676 cm⁻¹`), **Kaolin Al–OH** (`3688 cm⁻¹`), **Mica Al–OH** (`3618–3626 cm⁻¹`), **MgO brucite hydration `Mg(OH)₂`** (`3698 cm⁻¹`), **TiO₂/SiO₂ surface O–H** (`3748 cm⁻¹`), and **Polyimide imide high-frequency signatures** (`Upilex 3624 cm⁻¹` vs. `Kapton`).
3. **Polymer Microstructure, Thermal Aging, 2nd-Derivative Shoulders & Thin-Film Fringes:** Beyond *"what polymer is this?"*, the same `.0` spectrum encodes **how aged, crystalline, impact-resistant, or thick** the part is:
   - **Carbonyl Aging Index (`A1715/A1460`)** separating virgin PP (`0.000`) from thermally/oxidatively aged recycled PP lots (`0.025–0.237`).
   - **PP Isotacticity (`A998/A973`)**, **PET Crystallinity (`A1340/A1410`)**, **PE HDPE `720/730 cm⁻¹` orthorhombic doublet**, and **ABS/HIPS/SBR Butadiene Retention (`A966/A700`)**.
   - **ATR Depth-Profiling Ratio (`I[2800–3050] / I[950–1500]`)** exploiting the ~2.5× difference in evanescent penetration depth between `~0.6 µm` and `~1.6 µm`.
   - **Savitzky–Golay 2nd-Derivative Shoulder Detection (`d²A/dν²`)** on native un-resampled resolution (`156/247` files have native resolution `≤ 2.0 cm⁻¹` or fine sampling) and **strict Fabry–Pérot Thin-Film Fringe Thickness** (`d = 1 / (2·n·Δν)`, requiring `≥ 6` regular cycles and `SNR ≥ 22`).
4. **Hidden OPUS Binary History & Optical Integrity Forensics:**
   - Binary OPUS headers (`HIS`, `RES`, `FXV`, `LXV`, `MXY`, `MNY`, `SNM`, `CNM`) expose prior software edits (`239/247` contain recorded `HIS` steps), **straight-line CO₂ interpolation edits** (`160/247` files with `max |d²A| < 1e-5` across `2305–2375 cm⁻¹`), **optical saturation** (`7/247` with `Max A > 1.80`, up to `2.76`), **negative baseline artifacts** (`4/247` with `Min A < -0.05`), **Mie/Rayleigh scattering baseline tilt** (`1/247` with `|Δbase| > 0.20`), and **Shift-JIS (`CP932`)** metadata stored inside `CPG=1252` headers (`247/247` cleanly decoded).

---

## 2. `v0.4.0` Architecture & Physics Design Decisions

| Module | `v0.4.0` Capability | Key Physics & Engineering Design Choice |
| --- | --- | --- |
| `opus_io.py` | Native Raw Resolution Preservation + Binary OPUS Forensics + `CP932` Decoder | Preserves `raw_wavenumbers`/`raw_absorbance` prior to `2.0 cm⁻¹` resampling so 2nd-derivative shoulders and Fabry–Pérot fringes retain native fidelity; decodes `SNM`/`CNM` via `UTF-8 → CP932 → latin-1` fallback. |
| `nomenclature.py` | Industrial Bilingual Nomenclature Layer | Maps every scientific IR class, Stage 2.5 de novo deduction, Stage 3 unmixed component, and Stage 4 residual triage to plain Vietnamese shop-floor names + loudspeaker manufacturing roles, prioritizing polyolefin/paraffin/mineral oil over triglyceride lipids. |
| `forensics.py` | Stage 1.5 Forensics + Full-Spectrum Microstructure + Automated Basis Purity Auditor | Tight physics gates eliminate false positives: `Si–O ≥ 0.25` required for Talc/Kaolin/Mica O–H; narrow `610–642 cm⁻¹` C–Cl gate; polyolefin-only guard for Carbonyl Aging Index; `is_imide_like` guard excluding Polyimide from PET crystallinity; `≥ 6` regular cycles (`SNR ≥ 22`) for Fabry–Pérot thickness. |
| `unmix.py` | Extended `650–3760 cm⁻¹` Unmixing + Optical Desaturation Weighting | Raises `UNMIX_GRID_MAX` from `3600` to `3760 cm⁻¹` (capturing mineral O–H bands directly) while keeping `UNMIX_GRID_MIN = 650 cm⁻¹` to prevent zero-pad mismatch when mixing MCT (`650`) and ATR (`500`) references; downweights optically saturated channels (`raw A > 1.80`) by `0.35` during NNLS fitting; adds `phys_pvc` (18 default physics atoms). |
| `gui_app.py` & `cli.py` | Offline Bilingual Forensics Lab + Automated Basis Purity Banner | Adds Stage 1.5 Forensics card, Full-Spectrum `500–3800 cm⁻¹` Microstructure + 2nd-Derivative card, full-range `400–4000 cm⁻¹` interactive SVG trace, bilingual component tables, and live purity warnings (`CLEAN` / `WARNING` / `REJECT_RECOMMENDED`) inside the 1-Click Local Basis Builder. |

---

## 3. Verified `v0.4.0` Benchmark Results (`n = 247` Real Industrial Spectra)

All mixture and foreign-contaminant evaluations were run against a strictly pure 22-standard local QC basis (zero mixtures, zero adhesives, zero foreign contaminants in the basis).

### 3.1 Zero-Regression Blend Unmixing & Optical Desaturation Improvement

| Unseen Industrial Sample | `v0.4.0` Decision | `R²` | Unmixed Components & Peak-Pursuit Evidence |
| --- | --- | --- | --- |
| `MS (PMMA + PS)` | `LEVEL_3_SPECIFIC` | `0.936` | **PMMA 83% (`δ=-2 cm⁻¹`) + PS 17%** *(Eliminated 53% of `700 cm⁻¹` peak)* |
| `MABS (PMMA + ABS)` | `LEVEL_3_SPECIFIC` | `0.975` | **PMMA 86% (`δ=-2 cm⁻¹`) + ABS 14%** *(Eliminated 68% of `702 cm⁻¹` peak)* |
| `PC + ABS` | `LEVEL_3_SPECIFIC` | `0.981` | **PC 90% (`δ=-2 cm⁻¹`) + PS/Styrenic 10%** *(Eliminated 77% of `700 cm⁻¹` peak)* |
| `PC + PET` | `LEVEL_3_SPECIFIC` | `0.979` | **PC 52% + Aromatic Polyester 36% + Ester 12%** |
| `Rec PP-(GF25+PD15)` (3 lots) | `LEVEL_3_SPECIFIC` | `0.961–0.972` | **PP (50–78%) + Mica Al-Silicate (22–50%)** |
| `Rec PP-(GF)` rough pellet (`Max A = 2.37`) | `LEVEL_3_SPECIFIC` | **`0.983`** *(up from `0.962`)* | **PP 87% + CaCO₃ 13%** *(improved by optical desaturation downweighting)* |
| `TPVC (PVC + Plasticizer + CaCO₃)` | `OPEN_SET_ALERT` | `0.870` | **CaCO₃ 58% + DEHP/DOP 27%** *(cleanly flags absent PVC)* |

### 3.2 Full-Spectrum Forensics, Microstructure & Purity Auditor Benchmarks (`n = 247`)

- **Process & Open-Set Core (Zero Regression):**
  - **SGA Methacrylate Cure State (`n = 24`):** Cured **`8/8` (`100.0%`)**, Uncured **`16/16` (`100.0%`)**.
  - **Surface Paraffin Wax Bloom (`WAX+`, `n = 5`):** **`5/5` (`100.0%`)**.
  - **Hydrocarbon Oxidation Alert (`n = 247`):** **`1/247`** (`100%` precision/recall — solely `Oxidized Squalene`).
  - **Foreign Contaminant Open-Set Recall (`H1–H7`, `n = 80`):** **`76/80` (`95.0%`)** across all 5 Vietnamese + English triage dispositions (`23` Biological/Protein/Lipid, `16` Unknown Contaminant, `13` Aqueous/Moisture, `13` Cellulose/Polysaccharide, `11` Oxidation/Carbonyl).
- **Stage 1.5 Binary & Optical Forensics (`n = 247`):**
  - **Quality Grades:** `PASS: 17`, `CAUTION: 219` (primarily due to `239` recorded `HIS` operations and `160` straight-line CO₂ edits), `SATURATED_OR_CORRUPTED: 11` (`7` optically saturated `Max A > 1.80` + `4` deep negative baseline dips `Min A < -0.05`); `1` strong Mie/Rayleigh scattering tilt (`|Δbase| > 0.20`).
  - **Shift-JIS (`CP932`) / UTF-8 Metadata Decoding:** **`247/247` (`100%`)** recovered without mojibake.
- **Automated Basis Purity Auditor:**
  - Contaminated nominal `PMMA` archive reference → **`REJECT_RECOMMENDED`** (`700 cm⁻¹ = 0.40`, `1495 cm⁻¹ = 0.34` styrenic signature).
  - Saturated transmission `PC` reference → **`WARNING`** (`700 cm⁻¹ = 0.17` anomalous).
  - Optically saturated `Rec PP` pellet → **`WARNING`** (`Max A = 2.76 > 1.80`).
  - Clean ATR `PMMA` & `PC` references → **`CLEAN`**.
- **Full-Spectrum (`500–3800 cm⁻¹`) Precision Audit (`n = 247`):**
  - **Far-IR C–Cl (`610–642 cm⁻¹`):** **`1/247`** (`PVC-PVAc` at `616 cm⁻¹` — `100%` precision, zero false positives).
  - **Far-IR CF₂ (`500–520 cm⁻¹`):** **`1/247`** (`PTFE Teflon` at `508 cm⁻¹` — `100%` precision, zero false positives).
  - **Sharp Mineral/Oxide/Imide O–H (`3600–3765 cm⁻¹`):** Only **`10`** hits across 247 files, cleanly resolving **Talc** (`3676.0 cm⁻¹`), **Kaolin** (`3688.0 cm⁻¹`), **Mica** (`3618–3626 cm⁻¹`), **MgO brucite hydration** (`3698.0 cm⁻¹`), **TiO₂ surface O–H** (`3748.0 cm⁻¹`), and **Upilex Polyimide** (`3624.0 cm⁻¹`).
  - **Recycled PP Thermal Aging (`Carbonyl Aging Index A1715/A1460`):** Virgin `PP` = **`0.000`** (clean) and virgin `PE` = **`0.007`**, whereas recycled PP lots stratify clearly from fresh (`CI = 0.025`) to thermally aged (`CI = 0.141, 0.150, 0.166, 0.237`).
  - **ABS / HIPS Impact Toughness (`A966/A700`):** `HIPS = 0.14` < standard `ABS = 0.26` < heat-resistant `HR-ABS = 0.34` < `SBR = 0.55–1.08`.
  - **PET Crystallinity (`A1340/A1410`):** Pure crystalline `PET` films measure `1.26–1.37` vs. `PC+PET` blend `0.53`.
  - **Strict Fabry–Pérot Thin-Film Fringes (`≥ 6` cycles, `SNR ≥ 22`):** Only **`7`** hits across 247 files — `6/7` are genuine free-standing transmission polymer films (`PC 88.0 µm`, `PEEK 71.6 µm`, `PES 68.5 µm`, `PSU 62.8 µm`, `LCP 62.8 µm`, `Upilex PI 62.6 µm`).
- **Offline CPU Performance (`n = 247`):**
  - Stage 1 load + OPUS metadata + `arPLS` mean **`108.9 ms`**.
  - Stage 1.5 + 2 + 2.5 + 3 + 4 full forensics & unmixing median **`25.32 ms`** (p95 **`35.87 ms`**, max **`42.41 ms`**).
- **Automated Verification:** `13/13` unit tests pass (`pytest -q`), `cli --demo` exits `0`.
