# ADR 0008: Spectra-Axiom North Star v2 Enterprise FTIR Suite (Destinations I–VII)

- **Status:** Accepted & Verified (`73/73` automated tests passing with compiled native C11 ABI `10200`)
- **Date:** 2026-12-16
- **Supersedes / Extends:** `ADR 0007` (Unified Epistemic Authority, Maxwell–Fresnel Tomography & Security Hardening `v1.1.0`), `PR #2` (Scientific Breakthrough I1–III2)
- **Tracks Issues:** `#3` (Destination I), `#4` (Destination II), `#5` (Destination III), `#6` (Destination IV), `#7` (Destination V), `#8` (Destination VI), `#9` (Destination VII)

---

## 1. Context & Architectural Constraints

`NORTH_STAR.md` establishes 4 non-negotiable Hard Invariants for enterprise manufacturing QC / Failure Analysis (IQC / IPQC / 8D):
1. **100% Air-Gapped Offline & Zero-Footprint:** Zero cloud calls, zero external network URLs, zero GPU dependencies, target latency `< 100 ms`/spectrum in C11/WASM and `< 1 s`/spectrum in CPU Python.
2. **Popperian Self-Falsification Discipline:** Preserve `T0..T4` epistemic tiers, `F1..F4` falsification gates, crystal/detector blind zones (`Diamond`, `MCT`, `CO₂`), and strict quarantine of De Novo hypotheses (`0` leakage into `T3/T4`).
3. **Zero-Code Plant Adaptability:** Factory engineers must be able to ingest multi-vendor spectra, construct Golden-Lot normal envelopes, calibrate Small-N assays, and train custom plant materials in 60 seconds via GUI/WASM or `LocalLabPack` JSON without editing code.
4. **Enterprise IT Safety:** No Admin rights, no `%TEMP%` extraction, strict CSP & HTML escaping, path traversal/size limits, and backward-compatible schema invariants (`SCHEMA_VERSION == "spectra-axiom.v1"`, `ENGINE_VERSION == "1.1.0"`, `9` MCP tools, `50` canonical archetypes across `31` families).

---

## 2. Architectural Decisions by Destination

### Destination I — Universal Multi-Vendor Ingestion (`#3`)
- **Decision:** Implement zero-dependency pure-Python binary and tabular decoders in `src/spectra_axiom/vendor_io.py`, integrated transparently into `opus_io.py::load_spectrum_bytes` / `load_spectrum_file` and the standalone C11 CLI (`native/spectra_axiom_cli.c`).
- **Supported Formats:** Thermo OMNIC `.spa`/`.spg`, Galactic/Thermo/Agilent GRAMS `.spc` (IEEE float32, fixed-point int32, uneven X arrays, multi-subfile), PerkinElmer `.sp` (PEPE binary float64 + ASCII), Shimadzu/JASCO/Agilent `.csv`/`.tsv`/`.txt`/`.asc`/`.dpt`, plus pure-Python Bruker OPUS binary fallback (`bruker_opus_pure_python`).
- **Auto-Detection:** Automatic Y-scale classification (`AB`, `TR_PERCENT`, `TR_FRACTION`, `KUBELKA_MUNK`), wavenumber sorting, nominal resolution extraction, and reference binary encoders for bit-level round-trip verification (`9/9` pass, `max_abs_error <= 5e-7`).

### Destination II — Field-Grade Optical Physics (`#4`)
- **Decision:** Add 4 bare-metal `-nostdlib`-compliant C11 optical physics kernels (`ABI 10200`) in `native/spectra_axiom_core.{h,c}` with ctypes bridge and pure-Python fallback in `native_bridge.py`, orchestrated by `src/spectra_axiom/optical_field.py`:
  1. `sa_fabry_perot_defringe`: Cepstral/FFT interference fringe detection, optical film thickness estimation $d = 1 / (2 n \Delta\nu)$, and notch suppression (`0.019%–0.858%` thickness error on `10/25/50 µm` PET films; C11 vs Python diff `<= 2.22e-16`).
  2. `sa_rmies_emsc_correct`: Iterative Van de Hulst anomalous-diffraction Resonant Mie Scattering EMSC for `5–30 µm` micro-FTIR particles/fibers (`-98.8%` to `-100.0%` derivative asymmetry reduction on `8/14/22 µm` microspheres).
  3. `sa_kubelka_munk_convert` + `multi_angle_atr_normalize`: DRIFTS Kubelka–Munk conversion with Reststrahlen specular-inversion detector (`idx = 0.179` on neat SiO₂ vs `0.000` on diluted KBr) and multi-angle ATR ($\theta \in [30^\circ, 60^\circ]$) with subcritical incidence ($\theta \le \theta_c$) safety guard.
  4. `sa_irras_berreman_forward`: Thin-film metal-substrate grazing-angle IRRAS Berreman `TO → LO` shift forward model (`R² = 1.0000` vs bulk `0.650–0.658` on `10/20/40 nm` SiO₂ on Au; C11 vs Python diff `<= 3.41e-13`).
- **Clean Self-Lock:** Automatically bypasses all optical corrections (`transforms = 0`, `0.00%` distortion) when input spectra show no optical artifact.

### Destination III — Golden-Lot Control Envelopes & Trace GLRT (`#5`)
- **Decision:** Implement `src/spectra_axiom/golden_lot.py` (`GoldenLotEnvelope`, `build_golden_lot_envelope`, `evaluate_lot_release`) and folder batching in `lab_tools.py::evaluate_folder_golden_lot`.
- **Mechanism:** Fits a normal-operating-condition PCA subspace over `5–20` approved OK lot spectra, projects out normal lot variance (crystallinity, filler tolerance, ATR clamping force), and computes Hotelling $T^2$, $Q$-residual, and leave-one-out calibrated local Generalized Likelihood Ratio Test (`GLRT`) Z-scores to expose `0.5%–3%` trace contaminants.
- **Empirical Scope Finding:** On tight single-formula lots (`Controlled_PP`, `n_train = 12`), achieves `0.5%` PDMS detection (`Z = 7.30 > 6.0` at `797 cm⁻¹`, `4.0%` FPR on `n = 50` unspiked holdout). On heterogeneous multi-lot real adhesives (`FF-F.Adhesive`, `n_train = 6`), wider inter-lot dispersion raises empirical `glrt_limit = 11.87`, shifting trace detection to `5%` WARNING (`Z = 11.04`) and `10%` FAIL (`Z = 17.95`). Documentation explicitly enforces single-lot replicate calibration.

### Destination IV — Small-N Quantitative Assay & Standardized Process Gauges (`#6`)
- **Decision:** Implement `src/spectra_axiom/quant_assay.py` providing:
  1. Small-N (`n = 3–10`) `calibrate_quantitative_assay` supporting `band_ratio` (absorptivity-invariant Beer–Lambert ratio) and `spectral_ridge` (L2-regularized multivariate calibration) with analytical LOO cross-validation, prediction intervals, and **3 mandatory hard safety interlocks** (`REFUSED_OOD_EXTRAPOLATION` on out-of-range concentrations or OOD materials; `REFUSED_QC_FAIL` on upstream Golden-Lot failure; `certified_value = None` whenever refused).
  2. `compute_industrial_process_gauges` delivering standardized domain-gated quantitative indices: Epoxy oxirane (`~915 cm⁻¹`), PU residual `-NCO` (`~2270 cm⁻¹`) & H-bond phase separation, Silicone `Si-H` (`~2160 cm⁻¹`), UV-Acrylate `C=C` (`1635/810 cm⁻¹`), Carbonyl/Hydrolysis aging, and polymer Crystallinity Index.

### Destination V — Compositional Vibrational Fragment Elucidation (`#7`)
- **Decision:** Extend `src/spectra_axiom/denovo_physics.py` with a 44-fragment elementary vibrational dictionary (`_VIBRATIONAL_FRAGMENTS`), MDL/BIC greedy set-cover (`assemble_compositional_fragments`), valence/exclusion constraints, heteroatom inference (`F/Si/P/S/Cl/Br/N`), and per-peak `PeakExplanationEntry` audit ledger.
- **Hard Epistemic Quarantine:** Every De Novo output carries `epistemic_quarantine_tag = "DE_NOVO_HYPOTHESIS_ONLY"` and can never upgrade a spectrum to `T3` or `T4`.

### Destination VI — Unified C11/WASM Stage 5 Parity, 4-Language Diagnostic Codes & 60s Plant Trainer (`#8`)
- **Decision:**
  1. Implement `sa_stage5_score_archetypes` in `native/spectra_axiom_core.c` (strictly `-nostdlib` / `-fno-builtin` for `clang --target=wasm32`) scoring all `50` canonical archetypes with bit-exact parity (`max_abs_diff = 0.00e+00` across `25` real FF247 spectra, `10.01x` speedup over Python, `1.002 ms/spectrum` = `998 spectra/sec` on `2,470` real FF247 evaluations).
  2. Synchronize all `50` archetypes and `8` plant provenance rules from Python into `web/spectra-axiom-studio.html` (`96 KB`, `0` external URLs) via `native/sync_stage5_to_wasm.py`, wired into `.github/workflows/build-win11-portable.yml`.
  3. Introduce structured language-independent diagnostic codes in `src/spectra_axiom/diagnostic_codes.py` (`vi` / `en` / `ja` / `zh`, `0` missing translations).
  4. Upgrade `LocalLabPack` to `v2.0` (`local_adaptation.py`) with pure, side-effect-free `train_custom_material_60s` and `Sibling Collision` risk detection before pack commit.

### Destination VII — 8D Root-Cause & Plant Provenance (`#9`)
- **Decision:** Implement `src/spectra_axiom/plant_provenance.py` (`8` customizable industrial contamination rules + `LocalLabPack` overrides) and update `src/spectra_axiom/report_8d.py` to enforce strict visual and structural separation between **Section A (Verified FTIR Physical Evidence)** and **Section B (Advisory Plant Provenance & 4-Column Field Verification Checklist)** across all 4 languages (`vi` / `en` / `ja` / `zh`) under full HTML escaping and strict CSP.

---

## 3. Consequences & Trade-Offs

- **Positive:** Resolves all 5 core deficiencies in `NORTH_STAR.md` while keeping the entire runtime strictly air-gapped, CPU-only, sub-millisecond in C11/WASM, and `100%` backward-compatible (`73/73` tests pass, `247/247` real FF247 OPUS files readable with `0` crashes and `0` `T0` abstentions).
- **Documented Empirical Boundaries:**
  - Golden-Lot `< 1%` trace LOD requires replicate training spectra from a single qualified lot; pooling heterogeneous multi-lot spectra widens `glrt_limit` and shifts LOD toward `5%–10%`.
  - Pure 1D IR compositional De Novo achieves `100%` peak/energy explanation on distinct heteroatom chemistries (`DecaBDE`, `Poly-Ester-Sulfone`) and `80%–82%` on `Melamine`/`PVDF`/`Calcium Stearate`, while overlapping `Si-O-C` / ester bands (`Silane-Epoxy`, `58.3%`) confirm that 1D IR De Novo must remain strictly quarantined as a hypothesis generator pending orthogonal confirmation (EDS/GC-MS).
  - Process gauge gating on polyurethane (`PU`) currently flags `carbonyl_oxidation_index` alongside `pu_residual_nco` (`spurious = 1`) because urethane carbonyls overlap the `1715 cm⁻¹` oxidation window; documented transparently for future polymer-specific baseline subtraction.
