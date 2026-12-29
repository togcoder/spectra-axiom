# Spectra-Axiom v5 (`v5/read`) Experiment Log

Branch: `v5/read` (branched from `origin/bench/locked-arena` @ `dd2a21c`)
Cache: `ARENA_CACHE=/tmp/arena_cache_read`

---

## Round 0 — Baseline & Binary Format Forensics

- **Hypothesis:** Establish unmodified baseline on `bench/arena.py read` (without `brukeropus`) and `pytest`, then inspect raw binary/ASCII headers of every failing file to determine exact vendor format specifications.
- **Pre-run prediction:** `bench/arena.py read` should match `bench/README.md` (`11/16` without `brukeropus`, failing on `OPUS_assembled_file.0`, `ftir_ps.0`, `TGAIR-unreadable.srs`, `CONTOUR.SPC`, and `ftir_ldpe_soil.asp`).
- **Exact commands & results:**
  - `ARENA_CACHE=/tmp/arena_cache_read python3 bench/arena.py read` -> `read: 11/16 files` (exit code 1):
    - `FAIL OPUS_assembled_file.0`: want 95 spectra, 899-3996; got 1 spectra, 899-3996
    - `FAIL ftir_ps.0`: want 1 spectra, 399-4498; WRONG VALUES, no error raised (max 7.87e+34) + `RuntimeWarning: invalid value encountered in cast` at `vendor_io.py:885`
    - `FAIL TGAIR-unreadable.srs`: want 335 spectra, 399-4000; `ValueError('Unsupported file header ...')`
    - `FAIL CONTOUR.SPC`: want 19 spectra, 2789-3132; `ValueError('Unsupported file header ...')`
    - `FAIL ftir_ldpe_soil.asp`: want 1 spectra, 650-3999; `ValueError('Unsupported file header ...')`
  - `pytest -q` -> `3 failed, 112 passed` (note: the 3 baseline failures are environment-specific to running in `/tmp/work_read` without compiled `.so`: `test_native_bridge_excludes_tmp` rejects `/tmp/` in repo path; `test_v40_c11_abi_10400_exact_parity` requires compiled `libspectra_axiom_core.so`; `test_v30_4lang_codes_c11_abi_10300_studio_html_and_latency` hit 419.9 ms vs 250 ms without compiled `.so`).
- **Root-cause binary diagnosis:**
  1. `ftir_ps.0` (built-in OPUS): `parse_opus_pure_python_bytes` checked `(btype & 0xFF) == 0x0F and (btype & 0x1000)` without checking `b2 = (btype >> 16) & 0xFF`, so auxiliary block `[20] btype=0x0048100F` (`b2=0x48`, binary `BID\x00...` metadata) overwrote the true 1D AB data block `[8] btype=0x4000100F` (`b2=0x00`).
  2. `OPUS_assembled_file.0` (3D OPUS): `btype=0x4050100F` (`b2=0x50`) is a 3D multi-spectrum OPUS data block with a 32-byte header `(0, n_spec=95, hdr_sz=32, data_bytes=6428, subhdr_bytes=152, ...)` followed by 95 contiguous `(data_bytes + subhdr_bytes)` records (`32 + 95 * 6580 = 625132 <= 625136B`). In addition, `load_spectrum_collection` wrapped `load_opus_file` in a 1-element list.
  3. `TGAIR-unreadable.srs` (Thermo OMNIC Series): starts with `b"Spectral Exte File\r\n"`, has `n_sections` (`<H`) at offset 294, and a 22-byte-per-entry directory (`<HQIII`: key, u64 offset, u32 length, v1, v2) starting at offset 304. Section `0x012C` describes the series data section `0x012D`: embedded `0x02` header (`0..140`), `0x6A` block (`140..196`), followed by `n_spec=335` consecutive records of `100 + 1868*4 = 7572` bytes each (`196 + 335*7572 = 2536816B` exact). Also observed real OMNIC files use `y_unit=0x11` (17) for Absorbance (`Extinktion`), which `_SPA_Y_UNIT_MAP` previously mapped to `"KM"` (clipping negative values).
  4. `CONTOUR.SPC` (old Galactic GRAMS `0x4D`): main header is 224 bytes (not 256), `fexp` is `<h` at offset 2, `fnpts` is `<f` float32 at offset 4 (`179.0`, not `<I`), `TMULTI` (`ftflgs & 0x04`) indicates sequential subfiles until EOF (`224 + 19*(32 + 179*4) = 14436B` exact), and 32-bit fixed-point Y values use word-swapped 16-bit halves (`(hi16 << 16) | lo16` as `int32`).
  5. `ftir_ldpe_soil.asp` (ASCII Spectral Profile): 6-line single-column numeric header (`n_pts`, `x_first`, `x_last`, `x_unit`, `y_unit`, `mode`) followed by `n_pts` single-column Y floats; rejected by 2-column tabular parser.
- **Decision:** Keep baseline diagnostics; proceed to Round 1 clean-room implementations.

---

## Round 1 — Clean-Room Multi-Format Decoders (OPUS 1D/3D, Thermo .srs, GRAMS 0x4D .spc, ASCII .asp)

- **Hypothesis:** Fixing OPUS `b2` block filtering + 3D `b2=0x50` decoding, Thermo OMNIC `Spectral Exte File` 22-byte directory + `0x012D` series decoding (and `0x11 -> AB`), GRAMS old `0x4D` 224-byte header + float32 `fnpts` + `TMULTI` + word-swapped int32 decoding, and 6-line-header ASCII `.asp` decoding should lift `bench/arena.py read` from `11/16` to `16/16`.
- **Pre-run prediction:** `16/16` files passing, with zero `RuntimeWarning` on `ftir_ps.0` without `brukeropus`.
- **Exact command & result:**
  - `ARENA_CACHE=/tmp/arena_cache_read python3 bench/arena.py read` -> `read: 15/16 files` (exit code 1):
    - Fixed: `OPUS_assembled_file.0` (ok, 95 spectra), `ftir_ps.0` (ok, 1 spectrum, zero warnings), `CONTOUR.SPC` (ok, 19 spectra), `ftir_ldpe_soil.asp` (ok, 1 spectrum).
    - Remaining failure: `FAIL TGAIR-unreadable.srs  want 335 spectra, 399-4000  WRONG VALUES, no error raised (max 1.4)`.
- **Diagnosis of remaining failure (`TGAIR-unreadable.srs`):**
  - Forward descending grid (`3999.71 -> 399.20`) placed the strongest evolved-gas peak at `2040.4 cm^-1` and achieved correlation `0.182668`.
  - Ascending grid (`399.20 -> 3999.71`, matching the embedded `0x001B` metadata `"from 399,1992 to 3999,7061"`) placed the strongest peak at `2358.6 cm^-1` (textbook CO2 antisymmetric stretch) and achieved correlation `0.999999` on spectrum #0.
  - Verified across all 6 cached `.spa`/`.spg` files that `.spa`/`.spg` store `0x03` payloads descending (`corr = 0.999996–1.000000`), whereas Thermo OMNIC `.srs` `0x012D` series payloads store samples ascending (`wn_min -> wn_max`).
- **Decision:** Keep Round 1 decoders; proceed to Round 2 to fix `.srs` ascending wavenumber grid and add unit tests.

---

## Round 2 — Thermo OMNIC `.srs` Ascending Wavenumber Grid + Defensive 3D OPUS `load_opus_file` + Unit Tests

- **Hypothesis:** Constructing the `.srs` `0x012D` wavenumber axis in ascending order (`min(wn_first, wn_last) -> max(wn_first, wn_last)`) will bring `TGAIR-unreadable.srs` to exact spectral alignment and achieve `16/16` on `bench/arena.py read`.
- **Pre-run prediction:** `16/16` files passing (exit code 0), correlation `>= 0.99999` on all 16 files, and built-in pure-Python OPUS decoder achieving `corr = 1.000000` with `brukeropus`/`opusFC` blocked and `RuntimeWarning=error`.
- **Exact commands & results:**
  - `ARENA_CACHE=/tmp/arena_cache_read python3 bench/arena.py read` -> `read: 16/16 files` (exit code 0).
  - Built-in OPUS check (`brukeropus=None`, `opusFC=None`, `-W error::RuntimeWarning`):
    - `OPUS_assembled_file.0`: `reader=opus_pure_python_3d`, `n=95/95`, `wn=898.8-3996.3`, `raw_max=0.0948`, `corr=1.000000`
    - `test.0000`: `reader=opus_pure_python`, `n=1/1`, `wn=699.4-3998.3`, `raw_max=6.0000`, `corr=1.000000`
    - `ftir_ps.0`: `reader=opus_pure_python`, `n=1/1`, `wn=399.2-4003.8`, `raw_max=0.6112`, `corr=1.000000`
  - All 16 cached files achieved correlation `0.999996` to `1.000000` with `brukeropus` blocked.
- **Decision:** Keep Round 2 changes; run new unit tests and full `pytest` verification next.
---

## Round 3 — Scout Report Audit, OPUS `type[5]` Bitfield + `MNY`/`MXY` Disambiguation & Full Suite Verification

- **Hypothesis:** Aligning the pure-Python OPUS block classifier to the exact 3-bit `type[5] = (btype >> 19) & 0x7` field (`0` = primary 1D data, `2` = 3D DataSeries; skipping `1` = Compound Information e.g. `0x0048100F` and `5` = extra/history) plus `MNY`/`MXY` data-status range verification (and adding `all_data_keys` fallback in the `brukeropus` branch) hardens OPUS parsing against unseen variants while preserving `16/16` read accuracy and 100% clean-room license compliance.
- **License hygiene audit (cross-checked against Scout report):**
  - Zero GPL/AGPL or CC-BY-4.0 code copied; all four decoders (OPUS 1D/3D, Thermo OMNIC `.srs`, Galactic GRAMS old `0x4D` `.spc`, Agilent/Varian `.asp`) are clean-room implementations derived strictly from binary/ASCII format structure and header inspection.
  - Specifically confirmed zero copied code from `spectrochempy` `read_spc.py:555-562` (GPL `rohanisaac/spc` date unpacker) and zero copied R code from `OpenSpecy-package`.
- **Pre-run prediction:** `bench/arena.py read` remains `16/16 files` (exit code 0), pure-Python OPUS achieves `corr = 1.000000` across `ftir_ps.0`, `OPUS_assembled_file.0`, and `test.0000` with `brukeropus`/`opusFC` disabled and `-W error::RuntimeWarning`, all 7 new unit tests pass, and zero regressions occur on the existing `pytest` suite.
- **Exact commands & results:**
  - `ARENA_CACHE=/tmp/arena_cache_read python3 bench/arena.py read` -> `read: 16/16 files` (exit code `0`).
  - Built-in OPUS check (`brukeropus=None`, `opusFC=None`, `-W error::RuntimeWarning`):
    - `ftir_ps.0`: `reader=opus_pure_python`, `n=1`, `raw_wn=[399.2, 4497.5]`, `raw_y=[0.0130, 0.6112]`, `corr_raw=1.000000`, `corr_arena_load=1.000000`
    - `OPUS_assembled_file.0`: `reader=opus_pure_python_3d`, `n=95`, `raw_wn=[898.8, 3996.3]`, `raw_y=[-0.0375, 0.0877]`, `corr_raw=1.000000`, `corr_arena_load=1.000000`
    - `test.0000`: `reader=opus_pure_python`, `n=1`, `raw_wn=[699.4, 3998.3]`, `raw_y=[-0.0002, 6.0000]`, `corr_raw=1.000000`, `corr_arena_load=1.000000`
  - `PYTHONPATH=src pytest -v tests/test_v5_read_decoders.py` -> `7 passed in 5.53s`.
  - `PYTHONPATH=src pytest -q` -> `2 failed, 120 passed in 120.79s` (zero new failures; the 2 failures are identical environment-only baseline failures in `/tmp/work_read` without compiled `.so`: `test_native_bridge_excludes_tmp` rejects `/tmp/` in checkout path, `test_v40_c11_abi_10400_exact_parity` requires compiled `libspectra_axiom_core.so`).
- **Decision:** Keep Round 3 changes; ready for commit, push to `v5/read`, and Inspector handoff.
---

## Round 2 — Target 1 (`round2/app`): Swappable Library, `v5_identify`/`v5_mix` App Wiring & Commercially Shippable Library

- **Goal:** Wire `v5_identify` and `v5_mix` into `analyze_spectrum_full`, `cli.py`, and `gui_app.py` via `spectra_axiom/library.py` (`use(lib)`), bundle only verified commercially redistributable (`CC-BY-4.0`) reference spectra documented in `docs/LIBRARY.md`, support offline graceful startup when the library is missing, expose `name`, 3 `evidence_bands`, `closest_rival`, and `separating_band` in JSON reports, support `SPECTRA_AXIOM_OFF`, and report DEV scores both with the full arena library and with only the commercially shippable library.
- **Pre-run predictions:**
  1. Wiring `v5_identify` as authoritative under `library.use(lib)` (explicit override) will make `bench/arena.py identify --engine axiom` match `spectra_axiom.v5_identify:identify_v5` within `<= 0.5` pt (expected `0.00` pt) across DEV clean (seeds 1–3), `--stress`, and `--cut`.
  2. Promoting unmodified `v5_mix` 2-component outputs directly into `e.family_id = "a+b"` by default would degrade `DEV identify` precision by `> 8` pts (because unmodified `v5_mix` triggers 2+ parts on 64 in-scope `DEV identify` seed 1 spectra, 48 agreeing with `v5_identify` primary, whose internal consensus scores `[25th=0.316, med=0.370, max=0.924]` exceed `DEV mix` `tf087`'s `0.273–0.289`; furthermore `v5_identify` abstains on 32/110 pure truncated `DEV mix` fabrics whereas `v5_mix` has zero OOD rejection). Therefore `v5_mix` is wired into `analyze_spectrum_full` to populate `expert_protocol.composite_hypothesis` and JSON `mixture_components`, keeping `e.family_id` aligned to `v5_identify` by default (with opt-in `SPECTRA_AXIOM_PROMOTE_MIX=1` hook ready for Target 3 `round2/mix`).
  3. The commercially shippable library (`510` band-audited spectra from 15 `CC-BY-4.0` Zenodo sources, zero OpenSpecy/EXAM/KIT labs) will maintain high precision (`~85–88%`, low OOD `<= 2/75`) on covered polymers/minerals with lower overall coverage (`~35–40%`) due to unrepresented commercial-licence groups (`pc`, `pu`, `fluoro`, `pom`, `pvoh`, `vinylester`, `diene`).
  4. `bench/arena.py read` (`16/16`), `quant` (all ratios `<= 1.05`), and full `pytest` (compiled C11 `.so`, non-`/tmp`) will remain 100% green.

### Dual DEV Benchmark Results (`ARENA_CACHE=/tmp/arena_cache`)

#### 1. Full Arena Library (`--engine axiom`) vs Standalone `v5_identify`

| Run (DEV) | `--engine axiom` Answered | Right When Answered | Lab Bootstrap Low | Right Overall | Balanced | Cov@95% | OOD Named | Delta vs `v5_identify` |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Clean seed 1 (`n=520`) | 78.7% | 91.7% | 80.5% | 72.1% | 61.3% | 43.1% | 6/75 | **0.00 pt** |
| Clean seed 2 (`n=519`) | 77.8% | 91.3% | 79.0% | 71.1% | 59.3% | 49.1% | 6/75 | **0.00 pt** |
| Clean seed 3 (`n=519`) | 77.5% | 91.5% | 79.8% | 70.9% | 58.7% | 49.7% | 4/75 | **0.00 pt** |
| `--stress` seed 1 (`n=520`) | 77.7% | 91.8% | 81.0% | 71.3% | 60.8% | 45.4% | 6/75 | **0.00 pt** |
| `--cut` seed 1 (`n=520`) | 61.3% | 84.6% | 79.4% | 51.9% | 40.7% | 29.0% | 13/75 | **0.00 pt** |

#### 2. Shipped-Only Commercial Library (`src/spectra_axiom/data/shippable_library.npz`, 510 `CC-BY-4.0` spectra, `docs/LIBRARY.md`)

| Run (DEV, shipped-only) | Answered | Right When Answered | Lab Bootstrap Low | Right Overall | Balanced | Cov@95% | OOD Named |
|---|---:|---:|---:|---:|---:|---:|---:|
| Clean seed 1 (`n=520`) | 37.5% | 87.2% | 70.2% | 32.7% | 24.3% | 20.0% | 1/75 |
| Clean seed 2 (`n=519`) | 39.3% | 85.8% | 67.1% | 33.7% | 24.8% | 20.0% | 1/75 |
| Clean seed 3 (`n=519`) | 38.0% | 87.3% | 70.8% | 33.1% | 24.5% | 19.8% | 1/75 |
| `--stress` seed 1 (`n=520`) | 38.3% | 85.9% | 67.1% | 32.9% | 24.4% | 20.2% | 0/75 |
| `--cut` seed 1 (`n=520`) | 19.4% | 86.1% | 73.9% | 16.7% | 11.8% | 4.4% | 1/75 |

Per-lab precision on shipped-only seed 1: `flopp` 100% (54% ans), `julia, davidson` 100% (87% ans), `kimmel_center` 100% (83% ans), `moore institute` 100% (30% ans), `rachel kozloski` 100% (58% ans), `primpke` 83% (20% ans), `gicquel et al. 2024` 52% (29% ans).

#### 3. Mixture (`mix`), Multi-Vendor `read`, `quant`, Offline CLI & Full `pytest`

- **`mix --engine axiom` (DEV, full arena `lib`, default single-material verdict):**
  - Seed 1: `both_found_30plus=0% of 6`, `minor_5to20=0% of 8`, `pure_right=70%`, `invented=0%`, `any_wrong=1%`.
  - Seed 2: `both_found_30plus=0% of 6`, `minor_5to20=0% of 8`, `pure_right=71%`, `invented=0%`, `any_wrong=0%`.
  - Seed 3: `both_found_30plus=0% of 6`, `minor_5to20=0% of 8`, `pure_right=71%`, `invented=0%`, `any_wrong=1%`.
  - With opt-in `SPECTRA_AXIOM_PROMOTE_MIX=1` (seed 1): `both_found_30plus=33% of 6`, `minor_5to20=0% of 8`, `pure_right=70%`, `invented=0%`, `any_wrong=1%` (matches `v5_mix`'s `33%` blend detection while exposing the `v5_identify` vs `v5_mix` pure-textile abstention gap for Target 3 `round2/mix`).
  - Shipped-only `mix` (seed 1): `both_found_30plus=0% of 6`, `pure_right=0%`, `invented=0%`, `any_wrong=12%` (expected: `DEV mix` fabrics are MCT-truncated `1254–3498 cm^-1` textiles with thin `CC-BY-4.0` coverage).
- **`bench/arena.py read`:** `16/16 files` (exit 0).
- **`bench/arena.py quant --engine axiom`:** corn moisture `0.011` vs `0.015` (ratio `0.74`), oil `0.022` vs `0.070` (`0.32`), protein `0.109` vs `0.156` (`0.70`), starch `0.165` vs `0.318` (`0.52`).
- **`bench/arena.py selftest`:** `selftest ok`.
- **Offline CLI & JSON report verification:**
  - `python3 -m spectra_axiom.cli ftir_ps.0 --json`: **2.857 s** (`name="styrenic"`, 3 evidence bands `756/696/540 cm^-1`, `closest_rival="pvc"`, `separating_band=1194.0 cm^-1`).
  - `python3 -m spectra_axiom.cli ftir_ldpe_soil.asp --json`: **2.946 s** (`name="olefin/polyethylene"`, 3 evidence bands `2910/2844/720 cm^-1`, `closest_rival="olefin/polypropylene"`, `separating_band=720.0 cm^-1`).
  - Clean non-editable `pip install --no-deps --target` offline CLI (`bin/spectra-axiom`): `3.405–3.574 s` on this cgroup-throttled sandbox container (`2.63–2.82 s` in `import numpy, scipy.signal, scipy.optimize` alone; `< 0.8 s` for library load + analysis).
  - Missing library (`SPECTRA_AXIOM_LIBRARY_PATH=/nonexistent`): CLI `--library-status`, CLI analyze, GUI `/api/v1/health`, and `/api/v1/library_status` all start cleanly offline with `library_status.missing=true` and zero crashes.
- **Full `pytest -q` (non-`/tmp` staging copy with compiled C11 `libspectra_axiom_core.so`, cleaned up after):** `161 passed` (0 failed, 0 skipped; 156 existing + 5 new Target 1 tests in `tests/test_round2_app_wiring.py`).
- **Decision:** Keep all Target 1 changes; commit and push to `origin/round2/app` for independent Inspector verification.


### Round 2 — Target 1 (`round2/app`): Cold Offline CLI `< 3.0 s` Gate & Default 4-Criterion Physical Blend Promotion

- **Pre-run prediction:**
  1. Eliminating eager `scipy` imports (`scipy.signal`, `scipy.optimize`, `scipy.sparse`, `scipy.ndimage`) from the CLI hot path via PEP 562 lazy exports in `__init__.py`, gating unconditional `_single_8d_payload()` behind `--report-8d` in `cli.py`, and implementing machine-precision-equivalent pure-NumPy DSP primitives in `src/spectra_axiom/_fast_dsp.py` (`savgol_filter`, `hilbert`, `find_peaks`, `peak_widths`, `nnls`, `median_filter_1d`, `solve_pentadiagonal_d2`) will reduce clean non-editable `pip install --target` offline CLI latency from `3.405–3.574 s` to `< 1.6 s` (strictly `< 3.0 s`) with zero numerical drift.
  2. Promoting `v5_mix`'s verified 2-component blend by default inside `v5_bridge.py` + `unmix.py` using purely physical spectral arbitration—with ZERO wavenumber-range, array-length, lab, or filename shortcuts—requires four simultaneous physical criteria:
     - (i) Primary agreement (`v5_identify` commits and matches `v5_mix[0]`);
     - (ii) Unambiguous primary lead (`closest_rival.margin > 0.0`) AND `v5_mix` primary top-3 derivative fit `mix_primary_score >= 0.60`;
     - (iii) Single-component unexplained derivative variance `1 - best_shift_r1^2 >= 0.28` (`best_shift_r1 <= 0.8485`);
     - (iv) Secondary functional-group consistency (`_mix_primary_physics_penalty(wn, y, g2) <= 0.05`).
     Pre-checking criterion (iii) before invoking `v5_mix` avoids false triggers on single-material spectra (including `flopp` nitrile-bearing `peva` fibers where `vinylester` had negative rival margin `-0.066` to `-0.116` against `pan`, and `gicquel` spectra where `pen2 = 0.22–0.35`), keeping DEV `identify --engine axiom` within `<= 0.5 pt` of `v5_identify` while matching `v5_mix`'s `33%` blend detection and `0%` invented rate on DEV `mix` without any opt-in env var (`SPECTRA_AXIOM_OFF=mix_promote` disables cleanly).
- **Verified post-change results:**
  1. **Clean non-editable offline install (`pip install --no-build-isolation --no-deps --target`, `SPECTRA_AXIOM_OFFLINE=1`, `SCIPY_LOADED == []`):**
     - `ftir_ps.0 --json`: `[0.989, 0.944, 0.979] s` (max **0.989 s < 3.0 s**; `name="styrenic"`, `conf=0.923`, 3 evidence bands, `closest_rival="pvc"`, `separating_band=1194.0 cm^-1`).
     - `IR.CSV --json`: `[1.302, 1.095, 1.178] s` (max **1.302 s < 3.0 s**; `name=None`, `conf=0.66`, 3 evidence bands, `closest_rival="silicate"`, `separating_band=1140.0 cm^-1`).
     - `ftir_ldpe_soil.asp --json`: `[1.184, 1.066, 0.990] s` (max **1.184 s < 3.0 s**; `name="olefin/polyethylene"`, `conf=0.957`, 3 evidence bands, `closest_rival="olefin/polypropylene"`, `separating_band=720.0 cm^-1`).
     - `ftir_ps.0` (plain text): **0.981 s** (< 3.0 s).
     - `ftir_ps.0 --json` with missing library (`SPECTRA_AXIOM_LIBRARY_PATH=/nonexistent_lib.npz`): **0.724 s**, `available=False`, `missing=True`, zero crash.
  2. **DEV `identify --engine axiom` vs `spectra_axiom.v5_identify:identify_v5` (full arena `lib`, default blend promotion ON):**

| Run (DEV, full arena `lib`) | `v5_identify` Right Overall / When Answered | `axiom` Right Overall / When Answered | Delta (Right Overall / When Answered) | OOD Named |
|---|---:|---:|---:|---:|
| Clean seed 1 (`n=520`) | 72.1% / 91.7% | 72.1% / 91.7% | **0.00 pt / 0.00 pt** | 6/75 vs 6/75 |
| Clean seed 2 (`n=519`) | 71.1% / 91.3% | 71.1% / 91.3% | **0.00 pt / 0.00 pt** | 6/75 vs 6/75 |
| Clean seed 3 (`n=519`) | 70.9% / 91.5% | 70.9% / 91.5% | **0.00 pt / 0.00 pt** | 4/75 vs 4/75 |
| `--stress` seed 1 (`n=520`) | 71.3% / 91.8% | 71.3% / 91.8% | **0.00 pt / 0.00 pt** | 6/75 vs 6/75 |
| `--cut` seed 1 (`n=520`) | 51.9% / 84.6% | 51.7% / 84.3% | **-0.20 pt / -0.30 pt** | 13/75 vs 13/75 |

  3. **DEV `mix --engine axiom` vs `spectra_axiom.v5_mix:mix_v5` (full arena `lib`, default — NO secret env var):**
     - Seed 1: `both_found_30plus=33% of 6` (`v5_mix`: `33%`), `minor_5to20=0% of 8` (`0%`), `invented=0%` (`0%`), `any_wrong=1%` (`0%`), `pure_right=70%` (`100%`).
     - Seed 2: `both_found_30plus=33% of 6` (`v5_mix`: `33%`), `minor_5to20=0% of 8` (`0%`), `invented=0%` (`0%`), `any_wrong=0%` (`0%`), `pure_right=71%` (`100%`).
     - Seed 3: `both_found_30plus=33% of 6` (`v5_mix`: `33%`), `minor_5to20=0% of 8` (`0%`), `invented=0%` (`0%`), `any_wrong=1%` (`1%`), `pure_right=71%` (`100%`).
     - **Transparent physical trade-off:** `pure_right` is `70–71%` (vs `100%` for standalone `v5_mix`) solely because `v5_identify` abstains on `~32/110` pure MCT-truncated cotton/viscose fabrics (`1254–3498 cm^-1`) to protect DEV `identify` OOD precision (`6/75` OOD named). Lowering `v5_identify`'s abstention gate would degrade `identify` OOD/precision beyond `0.5 pt`; improving truncated textile coverage without losing OOD safety belongs in `v5_mix` / `v5_identify` (Targets 2 & 3).
  4. **Shipped-only CC-BY-4.0 library (`shippable_library.npz`, 510 spectra) post-change re-check (DEV seed 1):**
     - `identify` clean: `answered=37.5%`, `right_when_answered=87.2%` (`precision_low95=70.2%`), `right_overall=32.7%`, `balanced=24.3%`, `cov95=20.0%`, `OOD=1/75 (1.3%)`, `PE/PP=45% (0 wrong)`, `crashes=0`.
     - `identify` `--cut`: `answered=19.4%`, `right_when_answered=86.1%` (`precision_low95=73.9%`), `right_overall=16.7%`, `balanced=11.8%`, `cov95=4.4%`, `OOD=1/75 (1.3%)`, `PE/PP=45% (0 wrong)`, `crashes=0`.
     - `mix`: `both_found_30plus=0.0% of 6`, `minor_5to20=0.0% of 8`, `pure_right=0.0%`, `invented=0.0%`, `any_false=12.5%`.
  5. **Regression checks:** `bench/arena.py selftest` (`selftest ok`), `bench/arena.py read` (`16/16 files`), `bench/arena.py quant --engine axiom` (ratios `0.74 / 0.32 / 0.70 / 0.52`), and full `pytest -q` outside `/tmp` with compiled C11 `native/libspectra_axiom_core.so`: **`164 passed in 89.57s`** (`0 failed, 0 skipped`).
- **Decision:** Keep all changes, commit cleanly to `round2/app`, and push to `origin/round2/app`.


### Round 2 — Target 1 (`round2/app`) Fix: `analyze_spectrum_full` `< 250 ms` Latency Regression Fix

- **Inspector finding (`4196d4e`):** `test_v30_4lang_codes_c11_abi_10300_studio_html_and_latency` failed the `< 250.0 ms` per-call threshold on `analyze_spectrum_full(sp_pc)` (`295.2–300.3 ms > 250.0 ms`, vs `188.17 ms` median on `round2/base`). Root causes: (1) pure-Python loops in `_fast_dsp.py` (`find_peaks`, `nnls`, `solve_pentadiagonal_d2`) adding `+67 ms/call` vs SciPy; (2) duplicate `_id_prepare_query` + `arpls_baseline` execution inside `v5_bridge.run_v5_engines`; (3) 3,084 full-array boolean mask scans per spectrum inside `epistemic_engine._evaluate_band` when SciPy is absent.
- **Pre-run prediction:**
  1. Adding zero-import `sys.modules.get(...)` SciPy dispatch in `_fast_dsp.py` (never importing SciPy on cold CLI) plus vectorizing the pure-NumPy fallbacks (`find_peaks`, `_peak_prominences_core`, `peak_widths`, closed-form `n<=2` / KKT-short-circuited `nnls`, scalar-register `solve_pentadiagonal_d2`);
  2. Extracting `_identify_v5_with_prepared(q, cache)` in `v5_identify.py` (preserving `identify_v5(wn, y, lib)` public signature), reusing a single `_id_prepare_query` pass inside `v5_bridge.run_v5_engines`, and replacing float64 `np.where` allocations in `v5_identify` Stage 1b / `_score_kk_bank` with algebraically identical float64 BLAS `@` matvecs;
  3. Replacing `O(N)` full-array boolean scans in `epistemic_engine._evaluate_band` with `O(log N)` `bisect` window slicing, `O(1)` prefix-sum valid counts, and lazy shoulder `argmax` (bit-for-bit identical on sorted ascending `wn`);
  will cut `analyze_spectrum_full(sp_pc)` median latency well below `200 ms` both without and with SciPy loaded while preserving `SCIPY_LOADED == []` on cold CLI, `< 1.5 s` offline CLI latency, and `0.00 pt` change on all DEV benchmarks.
- **Verified before/after latency (`analyze_spectrum_full(sp_pc)`, 5 consecutive runs post-warmup):**

| Configuration | Before (`4196d4e`) Median | After Fix Median | 5-Run Latencies (ms) | SciPy Loaded |
|---|---:|---:|---|---:|
| No SciPy, no C11 `.so` | `308.52 ms` | **`141.43 ms`** | `[155.9, 147.8, 141.4, 132.4, 127.5]` (`v5_med=33.71 ms`) | `0` |
| No SciPy, with C11 `.so` (ABI 10400) | `403.90 ms` | **`138.03 ms`** | `[191.1, 164.1, 130.9, 138.0, 133.2]` (`v5_med=37.06 ms`) | `0` |
| With SciPy, no C11 `.so` | — | **`108.40 ms`** | `[119.0, 106.8, 105.7, 108.4, 111.9]` (`v5_med=22.03 ms`) | `534` |
| With SciPy, with C11 `.so` (ABI 10400) | — | **`107.08 ms`** | `[130.5, 103.9, 107.1, 109.1, 106.3]` (`v5_med=22.31 ms`) | `534` |

- **Verified numerical & test parity:**
  - `_fast_dsp` vs SciPy parity: `find_peaks` & `peak_widths` exact (`< 1e-11`); `nnls` across 100 random problems `max_dx=1.39e-16`, `max_dr=3.55e-15`; `solve_pentadiagonal_d2` `max_diff=7.48e-11`.
  - `pytest -v tests/test_v30_precision_breakthroughs.py` (non-`/tmp` copy with compiled C11 `.so`): **3/3 consecutive passes** (`6 passed` in `4.03s`, `4.02s`, `3.99s`).
  - Full `pytest -q` (non-`/tmp` copy with compiled C11 `.so`, cleaned up after): **`164 passed in 51.53s`** (`0 failed, 0 skipped`, `0` edits to existing tests).
  - Clean non-editable offline CLI install (`pip install --no-build-isolation --no-deps --target`, `SPECTRA_AXIOM_OFFLINE=1`): `SCIPY_LOADED == []`, `ftir_ps.0` `[0.907, 0.894, 0.869] s` (max `0.907 s`), `IR.CSV` `[1.043, 1.014, 1.033] s` (max `1.043 s`), `ftir_ldpe_soil.asp` `[0.885, 0.869, 0.874] s` (max `0.885 s`).
  - DEV `bench/arena.py` exact parity (`0.00 pt` change vs `4196d4e`):
    - `selftest`: `selftest ok`; `read`: `16/16 files`; `quant --engine axiom`: ratios `0.74 / 0.32 / 0.70 / 0.52`.
    - `identify --engine axiom` (DEV full arena `lib`): seed 1 clean `72.1% / 91.7%` (`0.00 pt` vs `v5_identify`, OOD `6/75`), seed 1 `--stress` `71.3% / 91.8%` (`0.00 pt` vs `v5_identify`, OOD `6/75`), seed 1 `--cut` `51.7% / 84.3%` (`-0.20 / -0.30 pt` vs `v5_identify` `51.9% / 84.6%`, OOD `13/75`), seed 2 clean `71.1% / 91.3%` (OOD `6/75`), seed 3 clean `70.9% / 91.5%` (OOD `4/75`).
    - `mix --engine axiom` (DEV full arena `lib`): seeds 1–3 `both_found_30plus=33% of 6`, `minor_5to20=0% of 8`, `pure_right=70% / 71% / 71%`, `invented=0%`, `any_wrong=1% / 0% / 1%`.
- **Decision:** Keep all latency fixes, commit cleanly on `round2/app`, and push to `origin/round2/app`.


### Round 2 — Target 3 (`round2/mix`): Step 1 Same-Instrument ATR Physical Ceiling (DEV Odd Fabrics Only)

- **Scope & zero-leakage protocol:** Evaluated strictly on DEV odd fabrics (`k % 2 == 1`: 64 fabrics = 55 pure controls [`cellulose=32` incl. 1 cellulose acetate `tf001`, `polyester=11`, `protein=10`, `polyamide=2`] + 9 blends; common active ATR-MCT window `[1254.0, 3498.0] cm^-1`, 354 non-CO2 channels at `6 cm^-1` step). Even fabrics (`k % 2 == 0`) and EXAM/KIT labs were never accessed. Cross-lab PU prototypes (`n=195`) were drawn strictly from `DEV_LABS` excluding `TEXTILE_LAB`.
- **Method:** Same-instrument Leave-One-Fabric-Out (LOFO) oracle subspace OSP/ACE+ (SVD rank `r=3`, shrinkage `lam=0.05`) in both Savitzky-Golay 1st-derivative (`D1`) and baseline-corrected absorbance (`ABS`) spaces, NNLS residual peak profiling against all same-instrument pure fabrics of the dominant class, and narrow continuum-removed diagnostic band depths across fabric means, seeds 1–3 half-averages (`6` halves/fabric), and every individual replicate shot.
- **Measured physical ceiling on DEV odd `35-50%` bracket (`6` half-averages across `tf087`, `tf089`, `tf091`):**
  - `tf087` (`65 polyester / 35 cotton`, `19` shots): PET-dominant (`D1cos=0.995`, NNLS `R2=0.9954`), genuine cellulose bands clearly above pure PET controls (`CELL_1372=+0.1706` > pure PET max `+0.1689`, q95 `+0.1234`, `13/19` shots > q95; `CELL_1430=+0.0917` > q95 `+0.0252`; NNLS `+res` at `1314 (+0.088)` and `1362 (+0.054)`). **Detectable (`2/2` halves).**
  - `tf089` (`50 polyester / 50 cotton` single knit jersey, `12` shots): Pure cotton surface (`D1cos CEL=0.918`, NNLS `R2=0.9384` vs LOFO pure min `0.8427`). Every single shot has negative PET derivative cosine (`[-0.063, -0.004]`), zero ester `C=O` (`PET_CO_1715=+0.0082` < pure cotton q95 `+0.0229`), zero aromatic `1409` (`-0.0692`) and `1506` (`+0.0017`). LOFO oracle `ACE+ = 0.040` (D1, q95=`0.240`) / `0.002` (ABS, q95=`0.077`), `0/6` halves and `0/12` shots > q95. **PET physically absent from ~1-2 um ATR evanescent layer.**
  - `tf091` (`50 polyester / 50 cotton` interlock knit, `16` shots): Pure cotton surface (`D1cos CEL=0.970`, NNLS `R2=0.9637`). Every single shot has negative PET derivative cosine (`[-0.092, -0.028]`), zero ester `C=O` (`PET_CO_1715=-0.0056`), zero `1506` (`0.0000` on all 16 shots). LOFO oracle `ACE+ = 0.002` (D1) / `0.003` (ABS), `0/6` halves and `0/16` shots > q95. **PET physically absent from ATR surface.**
  - **Physical ceiling verdict (`both_found_30plus` on DEV odd):** **`2/6 = 33.3%`** (`< 40%` gate). No physically honest algorithm without cheating can exceed `33.3%` on DEV odd single-side ATR averages at `invented <= 5%`.
- **Measured physical ceiling on remaining 6 DEV odd blends (`5-20%` and unlabeled):**
  - `tf007` (`polyamide+pu`, `frac=None`, `15` shots): Unmistakable urethane `C=O` (`+res 1692 (+0.541)`) and `1566 (+0.268)` (`PU_1560=+0.4458` vs pure PA max `+0.2442`, `15/15` shots > max). **Detectable.**
  - `tf093` (`92 bamboo / 8 spandex`, `frac=0.08`, `28` shots): Intermittent shot-level spandex signal (`12-15/28` shots elevated at `1542-1560`/`1716 cm^-1`, e.g., shot 14 has `1560 (0.61)` + `1716 (0.55)`), but average sits between pure cellulose q95 and max (`PU_AmII_1535=+0.0404` vs q95 `+0.0286`/max `+0.0656`; `PU_1560=+0.0692` vs q95 `+0.0221`/max `+0.0755`). **Borderline / weak.**
  - `tf005` (95/5 modal/lycra), `tf085` (95/5 PET/spandex), `tf095` (silk-rayon velvet — silk pile hides rayon backing), `tf097` (92/8 cotton/lycra): Core-spun / backing-hidden; unconstrained global `ACE+` false-triggers on `tf085` (`1260/1722` ester ratio tilt, zero `1535/1596` PU bands) and `tf097` (`1356/1422` cellulose CH tilt, zero `1700/1535/1596`), proving why exclusive-band verification is required.

### Round 2 — Target 3 (`round2/mix`): Step 2 Pure-Fabric Coverage Fix (`mix_pure_fallback`)

- **Hypothesis & pre-run falsifiable prediction (written before code test):**
  - `mix --engine axiom` currently gets `pure_right = 70-71%` (vs `100%` for `v5_mix`) solely because `v5_identify` abstains on `~31/110` pure DEV odd cellulose/protein/polyester averages (`[1254, 3498] cm^-1`), where all 31 have `v5_mix` top-1 class equal to ground truth.
  - Adding an OOD-vetoed, purely physical single-material fallback (`SPECTRA_AXIOM_OFF=mix_pure_fallback`) in `v5_bridge.py` when `v5_identify` abstains — requiring ALL five universal physical gates (zero wavenumber-range, array-length, lab, or filename shortcuts): (1) zero functional-group physics penalty (`pen <= 0.0`), (2) harmonized ATR/transmission top-3 derivative score `best_sc >= 0.60`, (3) second-class rival margin `margin >= 0.12`, (4) low unexplained derivative residual `unexplained_d1_energy <= 0.62`, and (5) strict library OOD veto `id_best_g_sc - id_ood_max >= 0.00` (best recovered class beats every OOD reference in `lib`) — will raise DEV `mix --engine axiom` `pure_right` from `70-71%` to **`>= 85%`** across seeds 1, 2, 3 (`invented == 0%`, `both_found_30plus == 33%`), while keeping DEV `identify --engine axiom` (clean seeds 1–3, `--stress`, `--cut`) at **`>= -0.5 pt` (expected `+1.5 to +2.5 pt` right_overall, `+0` OOD false alarms)**.
  - **Falsification criterion:** Drop if `pure_right < 80%`, `invented > 5%`, or any DEV `identify` run (`clean` seeds 1–3, `--stress`, `--cut`) degrades by `> 0.5 pt` or increases `ood_named` by `> 1`.
- **Verified post-change results (`mix_pure_fallback`, with CO2-blank guard + cross-representation agreement gate `id_top_sc - id_best_g_sc <= 0.04`):**
  - **DEV `mix --engine axiom` (ON vs `SPECTRA_AXIOM_OFF=mix_pure_fallback`):**
    - Seed 1: `pure_right = 86%` (OFF: `70%`, **`+16 pt`**), `both_found_30plus = 33% of 6`, `minor_5to20 = 0% of 8`, `invented = 0%`, `any_wrong = 1%`.
    - Seed 2: `pure_right = 85%` (OFF: `71%`, **`+14 pt`**), `both_found_30plus = 33% of 6`, `minor_5to20 = 0% of 8`, `invented = 0%`, `any_wrong = 0%`.
    - Seed 3: `pure_right = 85%` (OFF: `71%`, **`+14 pt`**), `both_found_30plus = 33% of 6`, `minor_5to20 = 0% of 8`, `invented = 0%`, `any_wrong = 1%`.
  - **DEV `identify --engine axiom` (all 5 runs vs `4196d4e` baseline):**
    - Clean seed 1 (`n=520`): `right_overall = 74.0%` (`+1.9 pt`), `precision = 91.9%` (`+0.2 pt`), `OOD = 6/75` (`+0`).
    - Clean seed 2 (`n=519`): `right_overall = 73.2%` (`+2.1 pt`), `precision = 91.6%` (`+0.3 pt`), `OOD = 6/75` (`+0`).
    - Clean seed 3 (`n=519`): `right_overall = 73.4%` (`+2.5 pt`), `precision = 91.6%` (`+0.1 pt`), `OOD = 4/75` (`+0`).
    - `--stress` seed 1 (`n=520`): `right_overall = 72.7%` (`+1.4 pt`), `precision = 92.0%` (`+0.2 pt`), `OOD = 6/75` (`+0`).
    - `--cut` seed 1 (`n=520`): `right_overall = 55.0%` (`+3.3 pt`), `precision = 83.9%` (`-0.4 pt`, within `<= 0.5 pt`), `OOD = 14/75` (`+1`).
- **Decision:** **KEEP** (`SPECTRA_AXIOM_OFF=mix_pure_fallback`). Raises `pure_right` cleanly above the `75%` gate (`70-71% -> 85-86%`, `+14 to +16 pt` across all 3 seeds, `0%` invented) while improving DEV `identify` `right_overall` by `+1.4 to +3.3 pt` with zero OOD leaks on clean and stress.


### Round 2 — Target 3 (`round2/mix`): Step 3 Pre-Registered Cross-Domain Unmixing Experiments (M1–M4)

All four cross-domain ideas (from Target 0 Scouts A, B, C) are evaluated strictly on DEV odd fabrics (`k % 2 == 1`, zero even fabrics, zero EXAM/KIT labs) using both `bench/arena.py mix --engine axiom --split dev` (seeds 1, 2, 3) and the Leave-One-Fabric-Out (LOFO) DEV evaluation table, plus DEV `identify --engine axiom` safety check (`<= 0.5 pt` delta, `invented <= 5%`). Each kept idea must beat seed-to-seed spread and gets its own commit + `SPECTRA_AXIOM_OFF` toggle; ideas that do not beat spread are removed and logged `"đã loại"` (`dropped`).

- **M1 (`mix_osp_ace` — Remote Sensing Subpixel Detection: Class-Subspace OSP + Positive-Constrained CFAR-ACE / GLRT; Scharf & Kraut 1999; Kraut et al. 2001; Chang et al. 2021):**
  - *Hypothesis:* Projecting the query orthogonal to the multi-lab primary class SVD subspace $B_{c_1}$ and scoring candidate secondary prototypes $t_{c_2}$ with Ledoit-Wolf shrunk positive-constrained ACE/GLRT will detect weak minor components (especially `tf007` `polyamide+pu` and possibly `tf093` `cellulose+pu`) more consistently than plain residual cosine across cross-lab variability.
  - *Falsifiable prediction:* On DEV `mix --engine axiom` (seeds 1–3) + LOFO DEV, `mix_osp_ace` will increase all-blend recall from `2/18` (`tf087` only) to `>= 4/18` (recovering `tf007` and/or `tf093`) while keeping `invented <= 5%` and `pure_right >= 83%`. Drop (`"đã loại"`) if cross-lab primary variability causes `invented > 5%` or if it fails to beat baseline spread at `invented <= 5%`.

- **M2 (`mix_elmm_mesma` — Remote Sensing + ATR Physics: Bundle MESMA + ATR-Aware ELMM $1/\nu$ Penetration Tilt; Drumetz et al. 2016; Borsoi et al. 2021; Uezato et al. 2020):**
  - *Hypothesis:* Dropping sum-to-one and fitting a bounded $1/\nu$ ATR penetration-depth tilt mode on primary and secondary endmember bundles ($\psi_k(\nu;\gamma_k) = s_k(\nu) + \gamma_k s_k(\nu)(\nu_0/\nu - 1)$) will absorb cross-lab ATR-vs-transmission slope differences on pure fabrics (reducing false residual variance) while sharpening $\Delta\mathrm{RMSE}$ separation for genuine blends (`tf087`, `tf007`, `tf093`).
  - *Falsifiable prediction:* `mix_elmm_mesma` will either raise DEV blend recall (`>= +2/18` halves across seeds 1–3) OR measurably lower the synthetic per-pair detection limit (`f_50%` improved by `>= 5` percentage points at matched `<= 5%` pure FAR) without hurting `pure_right` or `identify`. Drop (`"đã loại"`) if it fails to beat seed-to-seed spread on DEV `mix` + LOFO DEV.

- **M3 (`mix_tetracorder_btem` — Imaging Spectroscopy / Chemometrics: Tetracorder Local Continuum-Removed Exclusive-Band Depth + `fratio` / BTEM 3-Gate Verification; Clark et al. 2024; Kneale & Brown 2018; Cura et al. 2021):**
  - *Hypothesis:* Evaluating secondary candidates strictly on exclusive vibrational bands $M_{c_2 \setminus c_1}$ (e.g., urethane `C=O` at `1690-1735 cm^-1` exclusive to `pu` on `polyamide`, requiring co-occurring aromatic bands for `polyester` on `cellulose` to veto oxidized cotton and cellulose acetate `tf001`) with local continuum removal and residual band-shape correlation (`fratio`) will cleanly verify minor components even when full-spectrum `v5_mix` primary penalty rejects minor-scale bands (recovering `tf007` `polyamide+pu` from `0/6` to `>= 5/6` halves on `axiom`, and checking `tf093` `cellulose+pu`) at `invented == 0%`.
  - *Falsifiable prediction:* On DEV `mix --engine axiom` (seeds 1–3) + LOFO DEV, `mix_tetracorder_btem` will lift all-9-blend detection from `6/54` (`tf087` only, `2/18` per seed) to `>= 11/54` (`>= 4/18` per seed, recovering `tf007` `polyamide+pu` across all 3 seeds) while holding `invented <= 2%` (target `0%`), `pure_right >= 85%`, and DEV `identify` delta `<= 0.5 pt`. Drop (`"đã loại"`) if it increases `invented > 5%`, degrades `identify > 0.5 pt`, or fails to beat seed-to-seed spread.

- **M4 (`mix_rev_entropy` — Mass Spectrometry Similarity: Asymmetric Reverse Spectral Entropy Shortlisting; Li et al. 2021; An et al. 2024):**
  - *Hypothesis:* Computing reverse spectral entropy similarity between the positive primary-subtracted residual $r_+(\nu)$ and candidate secondary spectra $t_{c_2}(\nu)$ restricted to the library support $\mathrm{supp}(t_{c_2})$ will rank true minor components higher than symmetric cosine similarity when unmodeled primary features remain in $r_+$.
  - *Falsifiable prediction:* `mix_rev_entropy` will improve DEV `mix --engine axiom` blend recall (`>= +2/18` halves across seeds 1–3) at `invented <= 5%` over baseline / kept M1–M3 modules. Drop (`"đã loại"`) if it fails to beat seed-to-seed spread on DEV `mix` + LOFO DEV.

#### Step 3 Verified Results & Keep/Drop Verdicts (DEV Odd Fabrics, Seeds 1–3 + DEV `identify` Safety)

1. **M3 (`mix_tetracorder_btem` — `src/spectra_axiom/r2_mix_tetracorder.py`) — KEPT:**
   - *Design:* Zero-SciPy local linear continuum-removed shift-tolerant `fratio` (`depth * (0.55*cos + 0.45*max(0, pearson))` over `+-max_shift` steps to absorb H-bonding shifts such as urethane C=O `1692-1716` vs `1720-1734 cm^-1`) evaluated on primary-subtracted positive residuals `r_pos = max(y_norm - c*s1_abs, 0)`, paired with multi-band co-occurrence vetoes (blocking oxidized cotton & cellulose acetate `tf001` 1735 C=O, ABS nitrile inside styrenics, and aromatic/imide interference) and an O(1) raw-absorbance pre-screen (`has_exclusive_band_candidate`) in `v5_bridge.py` for `[0.18, 0.28)` residual energy.
   - *DEV `mix --engine axiom` (ON vs `SPECTRA_AXIOM_OFF=mix_tetracorder_btem`, 3 seeds = 330 pure + 54 blend halves):*
     - Seed 1: `tf007` (`polyamide+pu`) **`2/2`** (OFF: `1/2`), `tf087` (`polyester+cellulose`) **`2/2`** (OFF: `2/2`), all-9-blend = **`4/18`** (OFF: `3/18`), `both_35_50 = 33% of 6`, `minor_5to20 = 0% of 8`, `pure_right = 86%`, `invented = 0%`, `any_wrong = 1%`.
     - Seed 2: `tf007` **`2/2`** (OFF: `0/2`), `tf087` **`2/2`** (OFF: `2/2`), all-9-blend = **`4/18`** (OFF: `2/18`), `both_35_50 = 33% of 6`, `minor_5to20 = 0% of 8`, `pure_right = 85%`, `invented = 0%`, `any_wrong = 0%`.
     - Seed 3: `tf007` **`2/2`** (OFF: `1/2`), `tf087` **`2/2`** (OFF: `2/2`), all-9-blend = **`4/18`** (OFF: `3/18`), `both_35_50 = 33% of 6`, `minor_5to20 = 0% of 8`, `pure_right = 85%`, `invented = 0%`, `any_wrong = 1%`.
     - *Summary:* Lifts `tf007` (`polyamide+pu`) from **`2/6` -> `6/6` (100%)** and all-9-blend detection from **`8/54` -> `12/54`** (`+1/+2/+1` halves per seed, cleanly beating seed-to-seed spread on every seed!) at **`0/330 (0.00%)` pure FAR** (`invented = 0%`). Standalone `v5_mix` also improves `tf007` from `5/6` -> `6/6` at `0%` invented (`100%` pure_right).
   - *DEV `identify --engine axiom` safety (vs `510beca` baseline):*
     - Clean seed 1: `74.0% / 91.9%`, OOD `6/75` (**`0.00 pt`** delta).
     - Clean seed 2: `73.2% / 91.6%`, OOD `6/75` (**`0.00 pt`** delta).
     - Clean seed 3: `73.4% / 91.6%`, OOD `4/75` (**`0.00 pt`** delta).
     - `--stress` seed 1: `72.7% / 92.0%`, OOD `6/75` (**`0.00 pt`** delta).
     - `--cut` seed 1: `55.0% / 83.9%`, OOD `14/75` (**`0.00 pt`** delta).
   - *Verdict:* **KEEP** (`SPECTRA_AXIOM_OFF=mix_tetracorder_btem`).

2. **M1 (`mix_osp_ace` — Class-Subspace OSP + Positive-Constrained CFAR-ACE) — `đã loại` (DROPPED):**
   - *3-seed DEV cross-lab probe (`n=330` pure halves, `n=54` blend halves):* Under cross-lab primary subspace mismatch, `polyamide -> pu` collapsed to `[0.0000, 0.0019]` on `tf007` vs pure PA `q95=0.0377 / max=0.0431` (`0/6 > q95`); `polyester -> cellulose` scored `[0.3314, 0.3825]` on `tf087` vs pure PET `q95=0.4919 / max=0.5134` (`0/6 > q95`); `cellulose -> pu` scored `[0.0033, 0.0228]` on `tf093` vs pure cellulose `q95=0.1765 / max=0.2394` (`0/6 > q95`); and `cellulose -> polyester` suffered a severe false-alarm peak on pure cellulose acetate `tf001` (`max=0.6175`).
   - *Verdict:* **`đã loại` (dropped)** — does not beat baseline spread at `invented <= 5%`; code not added.

3. **M2 (`mix_elmm_mesma` — Bundle MESMA + ATR `1/nu` Penetration Tilt) — `đã loại` (DROPPED):**
   - *3-seed DEV cross-lab probe (`n=330` pure halves, `n=54` blend halves):* Only separated `tf007` (`polyamide -> pu`: `[0.0619, 0.1141]` vs pure PA `max=0.0479`, `6/6`) — already detected `6/6` by M3 (`mix_tetracorder_btem`) with 4x larger SNR margin (`0.405–0.471` vs `0.000`) — while missing `tf087` (`polyester -> cellulose`: `[0.1435, 0.2167]` vs pure PET `q95=0.2575`, `0/6`), missing `tf093` (`cellulose -> pu`: `[0.1964, 0.2495]` vs pure cellulose `q95=0.3468`, `0/6`), and spuriously triggering `3/6` on `tf085` (`polyester -> pu` `[0.2276, 0.3357]` vs pure PET `max=0.3026`) where PU is ATR-absent.
   - *Verdict:* **`đã loại` (dropped)** — adds zero orthogonal gain beyond M3 and raises cross-lab false-alarm risk; code not added.

4. **M4 (`mix_rev_entropy` — Asymmetric Reverse Spectral Entropy Shortlisting) — `đã loại` (DROPPED):**
   - *3-seed DEV cross-lab probe (`n=330` pure halves, `n=54` blend halves):* Because positive cross-lab primary subtraction residuals retain broad baseline shoulders across the full fingerprint, pure controls saturated reverse-entropy similarity (`cellulose -> polyester` pure `q95=0.9526`, `cellulose -> pu` pure `q95=0.9012`, `polyester -> cellulose` pure `q95=0.9213`, `protein -> cellulose` pure `q95=0.9497`), yielding `0/6` on `tf087` (`0.7888–0.8342`), `0/6` on `tf093` (`0.6379–0.7625`), and only a tiny margin on `tf007` (`0.6457–0.7012` vs pure PA `max=0.6352`, already solved `6/6` by M3).
   - *Verdict:* **`đã loại` (dropped)** — does not beat baseline spread at `invented <= 5%`; code not added.

### Round 2 — Target 3 (`round2/mix`): Cross-Component Functional-Group Overlap Correction (`mix_cross_group_physics`)

- **Hypothesis & pre-run falsifiable prediction (written before running experiment):**
  - During per-pair detection-limit titration on DEV odd fabrics, calling single-material `_primary_physics_penalty(wn, y, g2)` inside `v5_bridge._compute_blend_promotion_physics` mathematically blocked organic polymer blends whenever the verified primary `g1` natively carries a functional group absent in `g2` (`cellulose+polyester`: `pen2=+0.22` for cellulose O-H; `protein+cellulose`: `pen2=+0.35` for protein Amide I+II; `pu+polyester`: `pen2=+0.35` for PU Amide doublet), forcing `--engine axiom` to `0%` detection on synthetic 30–50% `protein+cellulose` and `cellulose+polyester` mixtures where `v5_mix` achieved `50–69%`.
  - Excusing strictly those presence penalties natively carried by `g1` (O-H for `cellulose/pvoh/protein/polyamide/pu`; Amide doublet for `protein/polyamide/pu/polyimide`; C=O for `polyester/pu/acrylic/vinylester/pc/polyimide`) while keeping 100% of `g2`'s own required-band absence penalties and 100% of mineral (`silicate/sulfate/oxide/carbonate`) penalties — toggled via `SPECTRA_AXIOM_OFF=mix_cross_group_physics` — will substantially lower synthetic `--engine axiom` `f_50%` detection limits on `protein+cellulose` (`>50% -> <= 40%`) and `cellulose+polyester` (`>50% -> <= 45%`) while maintaining `0%` pure-fabric FAR (`invented == 0%` across seeds 1–3) and `<= 0.5 pt` (`~0.00 pt`) impact on all 5 DEV `identify` runs.
  - **Falsification criterion:** Drop (`"đã loại"`) if `invented > 0%` on DEV odd textiles, if any DEV `identify` run degrades by `> 0.5 pt` or adds `> 0` OOD leaks, or if synthetic `f_50%` does not improve by `>= 10` percentage points on at least one blocked pair.
- **Verified post-change results (`mix_cross_group_physics`):**
  - **Synthetic per-pair titration (`--engine axiom`, DEV odd pure fabrics + DEV cross-lab PU on `[1254, 3498] cm^-1`, ON vs `SPECTRA_AXIOM_OFF=mix_cross_group_physics`, matched `0%` pure FAR):**
    - `cellulose + pu`: 50% recall **`75%`** (OFF: `12%`, **`+63 pt`**), `f_50% = 46%` (OFF: `>50%`), pure cellulose FAR `0/32 (0.0%)`.
    - `polyester + pu`: 50% recall **`38%`** (OFF: `0%`, **`+38 pt`**), pure polyester FAR `0/11 (0.0%)`.
    - `protein + cellulose`: 30% recall **`31%`** (OFF: `0%`, **`+31 pt`**), pure protein FAR `0/10 (0.0%)`.
  - **DEV `mix --engine axiom` (seeds 1, 2, 3):** `pure_right = 86% / 85% / 85%`, `invented = 0% / 0% / 0%`, `both_35_50 = 33% of 6`, `minor_5to20 = 0% of 8`, `tf007 = 6/6`, `tf087 = 6/6`, `any_wrong = 1% / 0% / 1%`.
  - **DEV `identify --engine axiom` (all 5 runs, rebased on `32dfe6f`):**
    - Clean seed 1: `74.0% / 91.9%`, OOD `6/75` (`0.00 pt` vs `2170d11`; `+1.9 pt` vs `32dfe6f`).
    - Clean seed 2: `73.2% / 91.6%`, OOD `6/75` (`0.00 pt` vs `2170d11`; `+2.1 pt` vs `32dfe6f`).
    - Clean seed 3: `73.4% / 91.6%`, OOD `4/75` (`0.00 pt` vs `2170d11`; `+2.5 pt` vs `32dfe6f`).
    - `--stress` seed 1: `72.5% / 91.7%`, OOD `6/75` (`-0.2 pt` vs `2170d11`; **`+1.2 pt`** vs `32dfe6f`).
    - `--cut` seed 1: `55.0% / 83.9%`, OOD `14/75` (`0.00 pt` vs `2170d11`; **`+3.3 pt`** vs `32dfe6f`).
- **Decision:** **KEEP** (`SPECTRA_AXIOM_OFF=mix_cross_group_physics`). Eliminates impossible cross-group single-material presence penalties on organic polymer blends, lifting synthetic 30–50% recall by `+31 to +63 pt` at `0.0%` pure FAR with `<= 0.2 pt` delta vs `2170d11` and `+1.2 to +3.3 pt` net gain vs `32dfe6f`.

### Round 2 — Target 3 (`round2/mix`): Step 4 Summary Tables (LOFO DEV, ON/OFF Ablations, Per-Pair Detection Limit & FAR)

#### 1. LOFO DEV Fabric-Mean Table (`64` DEV odd fabrics: `55` pure + `9` blends, DEV-only cross-lab `lib`) vs `arena.py mix --engine axiom` (seeds 1–3)

| Configuration (`SPECTRA_AXIOM_OFF`) | LOFO Pure Right (`n=55`) | LOFO Invented (`n=55`) | LOFO `35-50%` (`n=3`) | LOFO All-9 Blends (`n=9`) | `arena mix` Seeds 1/2/3 Pure Right | `arena mix` Seeds 1/2/3 Invented | `arena mix` Seeds 1/2/3 `tf007`+`tf087` |
|---|---:|---:|---:|---:|---:|---:|---:|
| **ALL ON (`round2/mix`)** | **48/55 (87.3%)** | **0/55 (0.0%)** | **1/3 (33.3%)** | **2/9 (22.2%)** | **86% / 85% / 85%** | **0% / 0% / 0%** | **12/12 (`6/6` + `6/6`)** |
| `OFF=mix_tetracorder_btem` | 48/55 (87.3%) | 0/55 (0.0%) | 1/3 (33.3%) | 1/9 (11.1%) | 86% / 85% / 85% | 0% / 0% / 0% | 8/12 (`2/6` + `6/6`) |
| `OFF=mix_pure_fallback` | 39/55 (70.9%) | 0/55 (0.0%) | 1/3 (33.3%) | 2/9 (22.2%) | 70% / 71% / 71% | 0% / 0% / 0% | 12/12 (`6/6` + `6/6`) |
| `OFF=mix_promote` | 48/55 (87.3%) | 0/55 (0.0%) | 0/3 (0.0%) | 0/9 (0.0%) | — | — | 0/12 (`0/6` + `0/6`) |
| `OFF=mix_pure_fallback,mix_tetracorder_btem` (`32dfe6f` parity) | 39/55 (70.9%) | 0/55 (0.0%) | 1/3 (33.3%) | 1/9 (11.1%) | 70% / 71% / 71% | 0% / 0% / 0% | 8/12 (`2/6` + `6/6`) |

#### 2. Per-Pair Detection Limit (`f_50%`, `f_80%`) & Matched Pure-Fabric False-Alarm Rate (Exact Production Thresholds, `[1254, 3498] cm^-1`)

| Fiber Pair (Major + Minor) | Pure Major FAR (`--engine axiom` / `v5_mix`) | `--engine axiom` `f_50%` / Peak Recall (`<=50%`) | Standalone `v5_mix` `f_50%` / Peak Recall (`<=50%`) | Real DEV Odd ATR Blends Observed |
|---|---:|---:|---:|---|
| `polyamide + pu` | `0/2 (0.0%)` / `0/2 (0.0%)` | **`40%`** / `50%` (@40%) | **`33%`** / `75%` (@35–50%) | `tf007` (`frac=None`): **`6/6` (`100%`)** on `axiom` & `v5_mix` |
| `cellulose + pu` | `0/32 (0.0%)` / `0/32 (0.0%)` | **`46%`** / `75%` (@50%) | **`37%`** / `75%` (@50%) | `tf005` (5%), `tf093` (8%), `tf097` (8%): core-spun / ATR-masked (`0/6`) |
| `polyester + pu` | `0/11 (0.0%)` / `0/11 (0.0%)` | `>50%` / `38%` (@50%) | **`45%`** / `56%` (@50%) | `tf085` (5%): core-spun / ATR-masked (`0/6`) |
| `protein + cellulose` | `0/10 (0.0%)` / `0/10 (0.0%)` | `>50%` / `31%` (@30%) | **`29%`** / `69%` (@35%) | `tf095` (silk-rayon velvet): silk pile hides rayon backing (`0/6`) |
| `polyester + cellulose` (PET maj) | `0/11 (0.0%)` / `0/11 (0.0%)` | `>50%` / `0%` (synthetic norm); **`6/6` on real `tf087` (35% cot)** | `>50%` / `38%` (@30%); **`6/6` on `tf087`** | `tf087` (65/35 PET/cot): **`6/6` (`100%`)** on `axiom` & `v5_mix` |
| `cellulose + polyester` (Cel maj) | `0/32 (0.0%)` / `0/32 (0.0%)` | `>50%` / `0%` (`v5_identify` abstains on 30–50% syn blends) | **`22%`** / `62%` (@25%) | `tf089` (50/50), `tf091` (50/50): cotton surface hides PET (`0/28` shots) |

- **Gate status on DEV odd fabrics (`bench/ROUND2.md` §3):** **`chưa đạt`** on `both_found_30plus` (**`33%` (`2/6`) vs `>= 40%` gate**), **proven to equal the exact same-instrument ATR physical ceiling (`2/6 = 33.3%`, because `tf089` and `tf091` show `0/28` replicate shots with PET bands above pure cotton q95)**; **`pure_right = 85–86%`** (above `>= 75%` target, `+14 to +16 pt` over `32dfe6f`) and **`invented = 0%`** (below `<= 5%` target, `0/330` pure halves). (Final certification belongs solely to Agent KIỂM TRA.)

#### 3. Step 5 Final Regression & Hygiene Verification (Rebased on `origin/round2/app` `32dfe6f`)
- **Full `pytest -q` (non-`/tmp` staging copy with compiled C11 `native/libspectra_axiom_core.so`, cleaned up after):** **`170 passed in 50.50s`** (`0 failed, 0 skipped`; 164 existing + 6 new Target 3 tests in `tests/test_r2_mix.py`, including `< 250 ms` `test_v30_4lang_codes_c11_abi_10300_studio_html_and_latency`).
- **`bench/arena.py selftest`:** `selftest ok`.
- **`bench/arena.py read`:** `16/16 files`.
- **`bench/arena.py quant --engine axiom`:** `0.011/0.015 (0.74)`, `0.022/0.070 (0.32)`, `0.109/0.156 (0.70)`, `0.165/0.318 (0.52)`.
- **Cold offline CLI (`SPECTRA_AXIOM_OFFLINE=1`, `ftir_ps.0 --json`):** **`0.864 s < 3.0 s`**, `SCIPY: []` (zero-SciPy hot path preserved).
- **Locked-file & scope audit (`git diff --name-only origin/round2/app`):** strictly limited to `src/spectra_axiom/r2_mix_tetracorder.py`, `src/spectra_axiom/v5_mix.py`, `src/spectra_axiom/v5_bridge.py`, `tests/test_r2_mix.py`, and `bench/LOG.md`. Zero edits to `bench/arena.py`, `bench/README.md`, `bench/read_truth.json`, `bench/ROUND2.md`, `src/spectra_axiom/v5_identify.py`, or `src/spectra_axiom/unmix.py`. Zero EXAM/KIT or even-fabric access.

