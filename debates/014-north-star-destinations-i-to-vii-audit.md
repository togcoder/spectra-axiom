# Debate 014: Quantitative Audit of North Star Destinations I–VII & 5-Question Pragmatic Litmus Test

- **Date:** 2026-12-16
- **Scope:** End-to-end empirical verification of `NORTH_STAR.md` Destinations I–VII (Issues `#3`–`#9`) merged atop `main` (`v1.1.0`, commit `e55e0ebcf576`) and `PR #2` scientific breakthroughs.
- **Verification Environment:** CPU-only Linux sandbox, `gcc -O3 -Wall -Wextra -fstack-protector-strong -D_FORTIFY_SOURCE=2 -Wformat -Wformat-security -fopenmp`, `libspectra_axiom_core.so` (`ABI 10200`), real industrial corpus `FF DATA` (`n = 247` Bruker OPUS files) + `FTIR-Plastics-6000.csv` metadata catalog (`6,000` records, `5,039` unique XY SHA-256 hashes).

---

## 1. Quantitative Answers to the 5 Pragmatic Litmus Test Questions (`NORTH_STAR.md` §5)

### Q1. Giải quyết Đích đến nào? (Which Destinations & Deficiencies are solved, with hard numbers?)

| Destination / Issue | Core Deficiency Addressed | Verified Empirical Metric | Status & Honest Boundary |
| :--- | :--- | :--- | :--- |
| **I (`#3`) Multi-Vendor Ingestion** | Deficiency 1 (Bruker/JCAMP lock-in) | `9/9` format cases pass (`.spa` AB/%T, `.spc` f32/i32/uneven-3sub, `.sp` PEPE, `.csv`/`.tsv`, pure-Python OPUS fallback on `n = 20` real FF247); `max_abs_error <= 5e-7` (`0.0` on OPUS fallback); `0.14–6.45 ms/file` | **PASS (`9/9`)** |
| **II (`#4`) Field-Grade Optical Physics** | Deficiency 2 (Microparticles, thin films, DRIFTS, IRRAS) | `16/16` pass: Clean Self-Lock (`0.00%`, `0` transforms); Fabry–Pérot `10/25/50 µm` thickness error `0.858% / 0.148% / 0.019%` (C11 vs Py `<= 2.22e-16`); RMieS-EMSC asymmetry suppression `-100.0% / -99.9% / -98.8%`; Multi-Angle ATR (`35°–60°` Di/Ge) subcritical guard; DRIFTS Reststrahlen index `0.179` vs `0.000`; IRRAS/Berreman `10/20/40 nm` `R² = 1.0000` vs bulk `0.650–0.658` (`<= 3.41e-13` C11/Py diff) | **PASS (`16/16`)** |
| **III (`#5`) Golden-Lot Trace Anomaly** | Deficiency 3 (Sub-1% trace detection under lot variance) | Tight single-formula resin (`Controlled_PP`, `n_train = 12`): `0.5%` PDMS detected (`Z = 7.30 > 6.0` at `797 cm⁻¹`), `1%` (`Z = 13.64`), `2%` (`Z = 25.58`), `3%` (`Z = 46.59`), holdout `FPR = 4.0%` (`n = 50`). Heterogeneous multi-lot real adhesives (`FF-F.Adhesive`, `n_train = 6`): `glrt_limit = 11.87`, `5%` PDMS `WARNING` (`Z = 11.04`), `10%` PDMS/Ester `FAIL_OUT_OF_SPEC` (`Z = 17.95 / 13.53`), holdout `FPR = 25.0%` (`1/4` FAIL) | **REGIME-DEPENDENT (`13/16`):** Proves single-lot replicate calibration is mandatory for `< 1%` LOD |
| **IV (`#6`) Small-N Assay & Process Gauges** | Deficiency 4 (Qualitative-only NNLS & SGA-only cure) | Small-N EVA (`n = 5`): `band_ratio` (`LOO R² = 1.0000`, `RMSEP = 0.002 wt%`, pred `21.999 wt%`) & `spectral_ridge` (`LOO R² = 0.9995`, `RMSEP = 0.279 wt%`, pred `22.025 wt%`); `6/6` hard safety interlocks refuse (`70 wt%` extrapolation, PDMS OOD, QC FAIL). Process gauges: `4/5` zero-spurious pass (`Epoxy 0.042`, `Silicone Si-H 0.5103`, `UV-Acrylate 0.0094`, `PP Carbonyl 0.6929`); `PU` detects `pu_residual_nco = 0.1722` (`UNDER_CURED`) with `1` overlapping carbonyl gauge alert | **PASS on Assay (`8/8`), `4/5` zero-spurious on Gauges (`12/13` total)** |
| **V (`#7`) Compositional De Novo** | Deficiency 5a (Fixed 10-motif templates) | `44` elementary fragments + MDL/BIC set-cover; `6/6` strictly quarantined (`DE_NOVO_HYPOTHESIS_ONLY`), `6/6` valence valid, `5.26–7.30 ms`; `5/6` heteroatom sets hit; `100%` peak/energy explained on `DecaBDE` & `Poly-Ester-Sulfone`, `80.0%–81.8%` energy on `Melamine`/`PVDF`/`Calcium Stearate`, `58.29%` on `Silane-Epoxy` (`Si-O-C` overlap) | **PASS Quarantine (`6/6`), `2/6` meet strict `>= 85%` peak & energy bar** — honest 1D IR physical ambiguity boundary |
| **VI (`#8`) Unified C11/WASM Stage 5 & 60s Trainer** | Deficiency 5b–c (WASM lacks Stage 5, hardcoded strings, manual pack authoring) | `5/5` pass: C11 vs Python Stage 5 `max_abs_diff = 0.00e+00`, `25/25` (`100%`) top-1 agreement, `1.213 ms` vs `12.138 ms` (`10.01x` speedup); steady-state `2,470` real FF247 evals = `1.002 ms/spectrum` (`998 spectra/sec`); Tier-0 Studio HTML `96 KB`, `50` synced archetypes, `0` external URLs, `0` missing i18n keys (`vi/en/ja/zh`); 60s Trainer detects `100%` PDMS Sibling Collision (`HIGH`) | **PASS (`5/5`)** |
| **VII (`#9`) Plant Provenance & 8D Split** | Deficiency 5d (No actionable plant root-cause bridge) | `4/4` pass: `8` customizable provenance rules; Section A (Verified FTIR) strictly separated from Section B (Advisory Provenance + 4-col Checklist) across `4/4` languages with XSS/CSP passing; `247/247` real FF247 OPUS files readable (`0` crashes, `0` `T0` abstentions, `153.15 ms/spectrum`, `93.5%` tier concordance vs PR #2) | **PASS (`4/4`)** |

---

### Q2. Chạy êm trên máy doanh nghiệp không? (Enterprise Air-Gapped & Latency Compliance)
- **Zero Internet / Zero External URLs:** Verified by `test_zero_external_network_urls_in_runtime_code` (`0` external `http://`/`https://` URLs across `src/spectra_axiom/*.py` and `web/spectra-axiom-studio.html`).
- **Zero GPU / Zero Admin / Zero `%TEMP%` Extraction:** Verified by `test_native_bridge_excludes_tmp` and `test_enterprise_browser_launcher_guards`. Native C11 library compiled with `-fstack-protector-strong -D_FORTIFY_SOURCE=2 -Wformat -Wformat-security` and zero warnings (`ABI 10200`); `-nostdlib`/`-fno-builtin` guarded for `clang --target=wasm32`.
- **Latency Budgets:**
  - C11 Stage 5 throughput on `2,470` real FF247 evaluations: **`1.002 ms/spectrum`** (`998 spectra/sec`) — **99.8× below** the `< 100 ms` North Star invariant.
  - Full Python Stage 5 pipeline on `247` real FF247 OPUS files: **`153.15 ms/spectrum`** — **6.5× below** the `< 1,000 ms` Python invariant.
  - Multi-vendor decoding: **`0.14–6.45 ms/file`**. Compositional De Novo: **`5.26–7.30 ms/spectrum`**.

---

### Q3. Có làm hỏng kỷ luật Popperian không? (Zero-Regression Epistemic Integrity)
- **Full Automated Suite:** **`73/73 PASSED`** (`100%`) in `69.38 s`, including all `66/66` pre-existing tests across `test_stage1_and_l1.py`, `test_v100_frontier.py`, `test_security_and_i18n.py`, and `test_scientific_breakthrough.py`, plus `7/7` new North Star tests in `test_north_star_destinations.py`.
- **Backward Compatibility Invariants Preserved:** `SCHEMA_VERSION == "spectra-axiom.v1"`, `ENGINE_VERSION == "1.1.0"`, `9` MCP tools, `50` canonical archetypes across `31` families.
- **Blind-Zone & Quarantine Integrity:** `Diamond` nitrile mask, `MCT` cutoff (`CaCO₃` / `PVC` / `Al₂O₃` / oxyanions), `CO₂` isocyanate protection, `F1..F4` falsification gates, and `DE_NOVO_HYPOTHESIS_ONLY` quarantine (`6/6` unseen chemistries) remain `100%` intact.
- **No Silent Extrapolation:** Quantitative Assay enforces `certified_value = None` whenever concentration exceeds calibration bounds, material is OOD, or upstream Golden-Lot fails (`6/6` interlocks verified).

---

### Q4. Kỹ sư xưởng có tự dùng được ngay không? (Zero-Code Plant Self-Service)
- **Tier-0 Single-File Studio (`web/spectra-axiom-studio.html`, `96 KB`):** Runs completely offline in any corporate browser with all `50` canonical archetypes and `8` plant provenance rules synced directly from Python via `native/sync_stage5_to_wasm.py`.
- **60-Second Plant Self-Service Trainer (`train_custom_material_60s`):** Extracts mandatory peaks from `3+` factory sample scans, flags `Sibling Collision` (`HIGH`/`MEDIUM`/`LOW`) against existing archetypes before committing to `LocalLabPack v2.0` JSON without touching source code.
- **Zero-Code CLI & Folder Workflows:** `--field-optics`, `--process-gauges`, `--provenance`, and `--golden-lot-dir` allow drag-and-drop / folder-based QC execution directly on `.0`, `.spa`, `.spc`, `.sp`, `.jdx`, `.csv`, and `.tsv` files.

---

### Q5. Có giữ sạch 4 ngôn ngữ (`vi` / `en` / `ja` / `zh`) & an toàn bảo mật không?
- **Structured Diagnostic Codes (`diagnostic_codes.py`):** `0` missing translations across `vi`, `en`, `ja`, and `zh` for all Stage 5, optical-field, Golden-Lot, quantitative interlock, De Novo quarantine, 60s Trainer, and provenance diagnostic codes.
- **Security Hardening:** `test_security_and_i18n.py` (`10/10` pass) verifies strict CSP (`default-src 'none'`), HTML XSS escaping on all 8D report fields (both Section A and Section B), file size caps (`opus_io.py`), HTTP loopback guards, and MCP stdio `Content-Length` limits.

---

## 2. Adversarial Audit Conclusions & Deferred Refinements

1. **Golden-Lot Calibration Discipline (Honest Boundary):** Our real-data benchmark on `FF-F.Adhesive` demonstrates that building a Golden-Lot envelope across heterogeneous multi-lot mixtures degrades trace sensitivity (`glrt_limit = 11.87`, LOD `~5–10%`) compared to replicate scans of a single approved lot (`glrt_limit = 6.0`, LOD `0.5%`). Standard operating procedure must mandate single-lot replicate calibration (`n = 5–20` scans).
2. **Polyurethane Carbonyl Gauge Overlap (Minor Refinement Backlog):** In `compute_industrial_process_gauges`, cured/under-cured polyurethane properly triggers `pu_residual_nco` (`0.1722`, `UNDER_CURED`), while also firing `carbonyl_oxidation_index` due to the intrinsic urethane `C=O` stretch (`~1715 cm⁻¹`). Restricting `carbonyl_oxidation_index` strictly to non-carbonyl polyolefin backbones (`PE`, `PP`, `EPR`, `PS`) is logged as a targeted v1.2.1 refinement.
3. **WASM Binary Build Parity:** The local Linux sandbox lacks `clang`/`wasm-ld`/`node`; C11 source strictly obeys `-nostdlib` (`SA_SQRT`/`SA_LOG10`/`SA_SIN`/`SA_COS`), and `.github/workflows/build-win11-portable.yml` runs `native/sync_stage5_to_wasm.py` plus `clang --target=wasm32` in CI to produce the production `.wasm` binary.
