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
