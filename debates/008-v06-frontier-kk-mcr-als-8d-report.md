# Debate 008 — Spectra-Axiom v0.6.0: Frontier Spectral Physics (Inverse Kramers–Kronig Phase Recovery, Blind Multi-Point MCR-ALS & 1-Click A4 8D Forensic QC Reports)

**Date:** 2026-12-12  
**Status:** Verified & Ready for Release (`v0.6.0`)  
**Hypothesis H8:** *Three frontier failure-analysis bottlenecks—(1) Carbon-Black / high-RI Kramers–Kronig dispersion distortion without a Ge crystal, (2) adhesive-plus-contaminant mixtures with no pure reference spectrum `B`, and (3) audit-ready 8D QC reporting with raw-file provenance—can be solved 100% offline with zero external libraries, zero false-positive distortion on clean polymers, and sub-second runtime inside a portable Windows 11 `.exe`.*

---

## 1. Inverse Kramers–Kronig (KK) Dispersion Phase-Shift Recovery (`frontier_physics.py`)

### Physics & Numerical Design
- **Problem:** When carbon-black-filled rubbers, dark adhesives, or glossy coatings are measured on a standard Diamond ATR ($n = 2.40$) or external-reflection setup, anomalous dispersion mixes the real refractive-index derivative $\mathcal{H}[k(\nu)]$ into the measured absorbance $y(\nu)$, causing deep negative high-wavenumber flanks and red-shifting strong carbonyl/siloxane peaks by $4\text{–}15\ \text{cm}^{-1}$.
- **Solution:** Compute the mirror-padded analytic signal $z(\nu) = y_{\text{det}}(\nu) + i\mathcal{H}[y_{\text{det}}](\nu)$ (eliminating FFT edge ringing) and optimize phase rotation $\phi^* \in [-65^\circ, +65^\circ]$ via coarse-to-fine minimization of negative dispersive energy plus deepest negative trough depth.
- **Proactive Safety Guard Calibration (Caught & Fixed):**
  - *Initial Failure Mode Caught:* A naive 15th/25th-percentile linear detrend cut slightly above naturally convex ATR baselines on clean inorganic powders (e.g., $\text{Al(OH)}_3$, $\text{Al}_2\text{O}_3$) and LCP/PE, causing `67/247` unintended auto-rotations.
  - *Calibration Fix:* Anchor zero directly on chemically quiet windows (`2500–2750` & `3750–3950 cm⁻¹`), apply linear tilt detrending ONLY when monotonic low-wavenumber Carbon-Black / Mie lift exceeds `15%` of peak span, and require a genuine negative trough below the quiet-window floor (`quiet_trough >= 0.055`, `before_neg_energy_ratio >= 0.012`, `|\phi^*| >= 5^\circ`, `>= 35%` negative-energy reduction).
- **Verified Benchmark Results:**
  - Synthetic polycarbonate dispersion tests (`+25°, +35°, +45°, -30°`):
    - `+25.0°` $\rightarrow$ estimated `+24.75°` (err `0.25°`), `C=O` restored `1774 → 1776 cm⁻¹`, cosine `0.9049 → 1.0000`.
    - `+35.0°` $\rightarrow$ estimated `+34.50°` (err `0.50°`), `C=O` restored `1772 → 1776 cm⁻¹`, cosine `0.8375 → 1.0000`.
    - `+45.0°` $\rightarrow$ estimated `+44.50°` (err `0.50°`), `C=O` restored `1772 → 1776 cm⁻¹`, cosine `0.7966 → 1.0000`.
    - `-30.0°` $\rightarrow$ estimated `-29.00°` (err `1.00°`), `C=O` restored `1780 → 1776 cm⁻¹`, cosine `0.8679 → 0.9999`.
  - Industrial Carbon-Black Acrylic Tape (ATR): `applied=True`, $\phi^* = +52.38^\circ$, negative energy ratio `0.2811 → 0.0001` (`99.9%` reduction), peak shift restored `+4.0 cm⁻¹`.
  - Clean industrial polymers, elastomers, adhesives & minerals guard: **`0/217` false positives** (`applied=False` on clean PP, PC, PE, $\text{Al(OH)}_3$, $\text{Al}_2\text{O}_3$, LCP, RTV silicone, SGA adhesives).

---

## 2. Blind Multi-Point MCR-ALS Unmixing without Reference `B` (`frontier_physics.py`)

### Chemometrics & Numerical Design
- **Problem:** Field defects frequently mix an unknown adhesive matrix with an unknown contaminant, and no pure reference `B` is available to perform `A − α·B` subtraction.
- **Solution:** Given $M \ge 2$ spatial spots measured across a concentration gradient (`D = C · S + E`), run SVD singular-value rank diagnostics, deterministic SIMPLISMA pure-variable initialization (Windig & Guilment), and non-negative Alternating Least Squares (NNLS) with a controlled minimum-volume simplex contrast push (accepted strictly when fit error remains within `1.03×` or `LOF <= 2.5%`). Each resolved pure spectrum $S_k$ is fed straight into Stage 1.5–4 chemical identification.
- **Proactive Collinearity Interceptor:** When $\sigma_2/\sigma_1 < 0.03$, immediately raises `rotational_ambiguity_risk = "HIGH_COLLINEAR"` and instructs the operator to acquire spatial contrast spots (defect edge + clean background).
- **Verified Benchmark Results:**
  - **2-Component Blind Unmixing (4 spots, Methacrylate Adhesive + RTV Silicone, zero pure spots: 85/15, 70/30, 50/50, 30/70):** `R² = 0.9999`, `LOF = 0.63%`, `risk = LOW`; pure-spectrum cosine to ground truth = **`1.0000`** (adhesive) and **`0.9973`** (silicone + fumed silica).
  - **3-Component Blind Unmixing (5 spots, Polypropylene + Silica + $\text{CaCO}_3$, zero pure spots):** `R² = 1.0000`, `LOF = 0.55%`, `risk = LOW`; pure-spectrum cosines to ground truth = **`1.000`** ($\text{CaCO}_3$), **`0.995`** (PP), and **`0.999`** ($\text{SiO}_2$).
  - **Rank-1 Collinear Negative Control (3 scaled replicates of same PP):** Caught `HIGH_COLLINEAR` (`σ₂/σ₁ = 0.0034`, `collinearity_warning = True`).
  - **Unsupervised Industrial Adhesive Cure Series (29 real spectra):** Blindly separated cured/wax-bearing methacrylate (`1730 / 2918 cm⁻¹`) from uncured monomer (`1718 / 1298 / 1320 cm⁻¹`) with zero labels.

---

## 3. 1-Click Offline A4 8D Forensic QC Report (`report_8d.py`)

- Zero external binaries, zero internet/CDN dependencies, inline crisp vector SVG plots (`960×270`), `@media print` A4 layout (`window.print()` $\rightarrow$ Save as PDF), raw-file **SHA-256 cryptographic provenance**, bilingual Vietnamese/English tables, and formal Prepared/Reviewed/Approved 8D sign-off blocks.
- Verified across all 5 forensic modes (`single`, `subtract`, `compare`, `kk`, `mcr`) via both CLI (`--report-8d`) and live GUI `/api/report_8d` (`16.4–28.6 KB` standalone HTML per mode).

---

## 4. Verification Summary
- Automated test suite: **`19/19` passed** (`PYTHONPATH=src pytest -q`, `14.98s`), including KK recovery + guard, blind MCR-ALS + collinearity guard, CLI `--kk-recover`/`--mcr-als`/`--report-8d`, and live HTTP endpoints `/api/kk_recover`, `/api/mcr_als`, `/api/report_8d`.
- Windows `cp1252` console encoding smoke test: `CP1252_SMOKE_OK`.
- Packaging: Added `--hidden-import scipy.fft` to Windows 11 PyInstaller CI workflow.
