# Spectra-Axiom v5 (`v5/identify`) Experiment Log

Branch: `v5/identify` (branched from `origin/bench/locked-arena` `dd2a21c`)
Dataset policy: Strictly `DEV_LABS` only (`--split dev`). Zero access to EXAM labs.

---

## Baseline Reference (commit `dd2a21c`, seed 1)

### `openspecy` (DEV clean)
Command: `python3 bench/arena.py identify --engine openspecy --split dev --jobs 2`
- `answered 81.9% | right when answered 72.2% (lab bootstrap low 57.1%) | right overall 59.1% | balanced 52.8%`
- `coverage holding 95% right: 46.7% | out-of-scope named 24/67 | class-only answers 33 | crashes 0 | 13 ms | STAGE 0/3`
- `common plant materials right 56.4%, below half: vinylester, pvc, acrylic, epoxy, silicone, fluoro, pom | PE/PP told apart 92%, 0 wrong`

### `openspecy` (DEV stress)
Command: `python3 bench/arena.py identify --engine openspecy --split dev --stress --jobs 2`
- `answered 81.3% | right when answered 70.8% (lab bootstrap low 54.7%) | right overall 57.6% | balanced 51.8%`
- `coverage holding 95% right: 47.6% | out-of-scope named 23/67 | class-only answers 30 | crashes 0 | 13 ms | STAGE 0/3`
- `common plant materials right 55.0%, below half: vinylester, pvc, acrylic, epoxy, silicone, fluoro, pom, silicate | PE/PP told apart 92%, 0 wrong`

---

## Round 1 — Initial Multi-Shift Mutual-Overlap Library + Axiom Physics Veto

**Hypothesis:** Replacing Open Specy's NaN-zeroed `abs(SG1)` with NaN-safe, CO2-masked, linearly-detrended signed `SG1(w=11,p=3)` + `SG2(w=15,p=3)` + `arPLS(3e4)` across 5 shifts (`-6,-3,0,+3,+6 cm^-1`), paired with Axiom functional-group rules and NNLS unexplained-peak residual veto, will eliminate stress degradation and cut OOD false alarms dramatically.
**Prediction:** Precision ~93-96%, OOD <= 3/67, stress drop < 3 pp, coverage ~55-72%.

**Result (DEV clean, seed 1):**
- `answered 58.0% | right when answered 87.5% (lab bootstrap low 76.6%) | right overall 50.8% | balanced 43.9%`
- `coverage holding 95% right: 44.0% | out-of-scope named 9/67 | class-only answers 0 | crashes 0 | 547 ms | STAGE 0/3`
- `common plant materials right 46.7%, below half: vinylester, pvc, acrylic, pu, epoxy, silicone, fluoro, pom, silicate | PE/PP told apart 69%, 0 wrong`

**Result (DEV stress, seed 1):**
- `answered 58.7% | right when answered 87.7% (lab bootstrap low 77.1%) | right overall 51.5% | balanced 44.3%`
- `coverage holding 95% right: 46.7% | out-of-scope named 8/67 | class-only answers 0 | crashes 0 | 532 ms | STAGE 0/3`
- `common plant materials right 47.4% | PE/PP told apart 69%, 0 wrong`

**10 Worst Errors & Root-Cause Diagnosis:**
1. `43128, 43136, 43135, 43133` (`OOD halite -> cellulose`, conf 0.80–0.83): Halite has only adsorbed water at 1638 cm^-1; it matched fingerprint-truncated (1254–3498 cm^-1) cellulose fibers on 1644 cm^-1 because mutual overlap ignored 800–1250 cm^-1 AND `cellulose` had no Axiom physics rule.
2. `29976, 29932, 43335, 43337` (`silicate -> cellulose`, conf 0.66–0.80): Muscovite/kaolinite (1032 cm^-1 Si–O, zero C–H, sharp 3624 mineral O–H) matched corrupted/low-CH cellulose library spectra at 0.92.
3. `29990-29992` (`silicate -> diene`), `23283` (`silicate -> styrenic`), `23483` (`OOD molybdenite -> styrenic`): Corrupted/silicate-substrate library spectra labeled `styrenic`/`olefin`/`diene` (peak at 1014–1038 cm^-1, `ch=0.01`, no aromatic ring!) poisoned top-1 retrieval.
4. `29605-29608` (`pu -> polyester`, conf 0.80–0.83): Polyester-polyol PU scored 0.957 polyester vs 0.949 pu (`margin=0.008`), bypassing the margin check because `top1 >= 0.88`.
5. `36737-36740, 36709-36712` (`diene -> olefin`, conf 0.68–0.80): NBR (696+720+1116+1644) and natural rubber (3696/3654 filler + 836) matched olefin without olefin forbidding strong 696/1116/3654 bands.
6. `34480-34482` (`diene sbc -> styrenic`, conf 0.77–0.79) & `34458, 34460` (`olefin tpcldpe -> styrenic`): Strong trans-1,4-butadiene 966 cm^-1 without 2237 cm^-1 nitrile distinguishes SBC from pure PS/ABS.
7. `22981, 22990` (`OOD halite -> protein`, conf 0.69–0.71): Adsorbed water 1644 + CO2 2364 with zero C–H stretch matched protein; `protein` physics lacked aliphatic C–H requirement and CO2-ratio awareness.
8. `42891` (`OOD sulfur -> olefin`, conf 0.68): Strong 840 (1.00) + 1080 (0.35) peaks incompatible with pure olefin.
9. `31432` (`cellulose cotton -> polyester`, conf 0.79): Cotton with slight 1734 peak matched polyester despite dominant 1032+1056 glycosidic band.
10. **Coverage & latency bottleneck:** `SG2` hurt OOD/broad bands (confirmed by Scout report), `grey_opening(85)` distorted broad-band `BC` (`silicate`, `sulfate`, `fluoro`), `rb < 0.68` rejected true PTFE (`0.67`), and 6 full `(5,600)@(600,38k)` matmuls took 547 ms/sp.

**Decision:** KEEP stress-invariant foundation; REDESIGN for Round 2 with Axiom library sanitization, overlap-energy coverage gating, Scout's `arPLS(1e4) + signed SG1(w=9,p=3)` (no `SG2`), fast 2-stage screening, and expanded Axiom physics vetoes.

---

## Rounds 2–6 — Dual-View Shift-Tolerant Retrieval + Forward Dielectric KK Bank + Axiom Physics Vetoes

**Hypothesis:**
1. Replace `SG2` and `grey_opening` with Scout's optimal `arPLS(lam=1e4)` + detrended signed `SG1(w=9, p=3)` across 5 wavenumber shifts (`-6, -3, 0, +3, +6 cm^-1`) and fast 2-stage class-balanced screening (`{-3, 0, +3}` fast screen -> exact 5-shift mutual-overlap reranking).
2. Add vectorized Axiom library sanitization (`_vectorized_lib_physics_mask`) to strip corrupted/mislabeled library rows, overlap-energy coverage gating (`q_cov`, `l_cov`, `fpa_pen`), and strict Axiom vibrational functional-group presence/absence rules (`_check_group_physics`) + multi-exemplar NNLS unexplained sharp-peak residual veto (`_check_residual_veto`).
3. Add a curated Forward Dielectric Kramers-Kronig (`_build_kk_bank`) specular-reflectance bank + dual-mode rescue for strong reststrahlen/Christiansen distortions (PC, PS, PET, PA), plus thick-crystal inorganic carbonate overtone/combination physics (`2514 + 1794 + 870 cm^-1`) and PTFE-on-silicate/transmission physics.

**Prediction:** Eliminate OOD false alarms (`<= 1/67`), lift precision above `96.5%` (bootstrap low `>= 94%`), keep `--stress` drop `< 3 pp`, and push `answered` above `70%` (`STAGE 2/3`).

**Result (Round 6 — DEV clean, seed 1):**
- `answered 71.8% | right when answered 97.5% (lab bootstrap low 96.6%) | right overall 70.0% | balanced 62.2%`
- `coverage holding 95% right: 71.8% | out-of-scope named 0/67 | class-only answers 41 | crashes 0 | 150 ms | STAGE 2/3`
- `common plant materials right 70.0% | PE/PP told apart 92%, 0 wrong`

**Result (Round 6 — DEV stress, seed 1):**
- `answered 70.2% (-1.6 pp) | right when answered 97.1% (lab bootstrap low 96.2%) | right overall 68.2% | balanced 60.8%`
- `out-of-scope named 1/67 (43518 OOD -> silicate) | common plant materials right 68.6% | PE/PP told apart 90%, 0 wrong | STAGE 2/3`

**Worst Errors & Root-Cause Diagnosis (Round 6):**
1. `43518` (`OOD -> silicate` on stress): Fine mineral acceptance (`fine_ok`) allowed OOD minerals with small rival/OOD gap to emit fine `"silicate"` instead of coarse `"mineral"`.
2. `43299` (`silicate -> silicone` on stress): `silicone` physics lacked `ch_2962 >= 0.03` methyl C–H verification alongside Si–CH3 `1260 cm^-1`.
3. `36644` (`pc -> mineral` on stress): Specular-reflectance PC (Christiansen `1248–1295` + `615–655` with no Si–O) passed `_is_strict_inorganic_mineral`.
4. `31240, 31241` (`cellulose` acetate): Failed `is_ca` check due to attenuated ATR C–H despite strong `coc_cel >= 0.60` + `1225 >= 0.40`.
5. `29611` (`pom`): Failed `pom_no_ch` because ATR C–H was `< 0.05`.
6. `31421` (`styrenic` ABS) & `43413` (`silicate`): MCT-detector (`wn_min <= 850`) queries were penalized on `l_cov` for DTGS library bands below `700 cm^-1`.
7. `34566, 36547` (`polyamide`) & `43322` (`silicate`): High-wn (`> 3420`) or low-wn (`< 695`) edge spikes suppressed mid-IR bands (`700–3380 cm^-1`).
8. **Common-material ceiling gap (`70.0%` vs `75.0%` STAGE 3 gate):** Audited `primpke` blackout prevalence (`22` zero-clipped mid-IR transmission spectra inside DEV `COMMON`: `epoxy 1/1`, `pom 3/4`, `acrylic 6/11`, `pu 1/5`, `pvc 3/10`, `polyester 5/40`, `vinylester 3/40`) plus non-blackout misses in `silicate`, `vinylester`, `pvc`, `polyamide`, `olefin`.

**Decision:** KEEP Round 6 architecture; build Round 7 to fix the 3 stress errors, add MCT-aware `l_cov`, `pom`/`is_ca` fixes, PTFE `>= 1198` peak rule, and Core Mid-IR (`700–3380`) edge-artifact fallback.

---

## Round 7 — Core Mid-IR Edge Fallback + MCT-Aware Coverage + Stress Error Fixes

**Hypothesis:** Adding Core Mid-IR (`700–3380 cm^-1`) artifact-trimmed fallback, MCT-aware `BC_tot_e_700` coverage, smooth `q_cov`-scaled `fpa_pen`, `pom`/`is_ca` physics fixes, and tighter mineral/silicone/PC vetoes will lift `common_right` toward `75%` and eliminate all Round 6 stress errors.
**Prediction:** `answered ~75%`, `common_right ~73–75%`, `0/67` OOD on clean & stress.

**Result (DEV clean, seed 1):**
- `answered 75.2% | right when answered 96.4% (lab bootstrap low 93.8%) | right overall 72.5% | balanced 64.8%`
- `coverage holding 95% right: 75.2% | out-of-scope named 2/67 (22981, 43134) | class-only answers 47 | crashes 0 | 142 ms | STAGE 2/3`
- `common plant materials right 72.9%, below half: acrylic, epoxy, pom | PE/PP told apart 92%, 0 wrong`

**Result (DEV stress, seed 1):**
- `answered 73.4% (-1.8 pp) | right when answered 96.3% (lab bootstrap low 93.5%) | right overall 70.7% | balanced 63.5%`
- `out-of-scope named 3/67 (22981, 43134, 23236) | class-only answers 43 | crashes 0 | 136 ms | STAGE 1/3`
- `common plant materials right 71.6% | PE/PP told apart 92%, 0 wrong`

**10 Worst Errors & Root-Cause Diagnosis (Round 7):**
1. `22981, 43134` (`OOD -> protein`, clean & stress): Smooth `q_cov`-scaled `fpa_pen` decaying to `0` allowed hydrated inorganic OOD minerals to match FPA (`wn >= 1254`) protein spectra on the `1644 cm^-1` H2O bending band!
2. `23236` (`OOD silicon -> cellulose`, stress): Same relaxed `fpa_pen` allowed man-made silicon (high C–H, only 4.9% energy in `1250–1850`) to match FPA cellulose.
3. `22745` (`sulfate gypsum -> polyamide`): Hydrated gypsum `1620 + 1680 + 2226 cm^-1` matched FPA polyamide when `fpa_pen` decayed to 0.
4. `35107–35109` (`pvoh -> mineral`): `core_mode` clipped `wn < 700` (setting `q_wn_min = 700`), bypassing `mineral_veto_pvoh_refl` which had gated on `q_wn_min <= 450`.
5. `36709–36712` (`diene -> olefin`): `core_mode` clipped `wn > 3380`, hiding the `3654/3696 cm^-1` kaolin filler O–H band that vetoed olefin on natural rubber.
6. `31440` (`cellulose` missed): ATR 1/nu penetration depth suppressed C–H/O–H despite `top1 >= 0.93` pure polysaccharide `1030 cm^-1` C–O–C match.
7. `23609` (`pvc` missed) & `23567` (`polyester` PET missed): Distorted C–H / Beer-Lambert thick-film saturation suppressed full-spectrum cosine despite unmistakable fingerprint / log-compressed match.

**Decision:** KEEP MCT-aware `l_cov`, `core_mode` concept, `pom`/`is_ca`/PTFE/PC/silicone/fine-mineral fixes; REVERT smooth `fpa_pen` back to `0.10`/`0.12`; fix `core_mode` PVOH & diene guards; add strict ATR polysaccharide exception + Fingerprint-Only (2a) & Beer-Lambert Log-Compressed (2b) fallbacks in Round 8.

---

## Round 8 — Precision Hardening + Fingerprint-Only (2a) & Beer-Lambert Log (2b) Fallbacks

**Hypothesis:** Reverting `fpa_pen` (`0.10`/`0.12`), adding polyamide gypsum veto (`1680 + 2226`), tightening `core_mode` PVOH/diene guards, and adding strict ATR polysaccharide + Fingerprint-Only (2a) + Beer-Lambert Log-Compressed (2b) fallbacks will restore `0/67` OOD and `>= 98%` precision while raising `common_right` above Round 7.
**Prediction:** `right >= 98%`, `OOD 0/67` clean & stress, `common_right ~73.5–74.5%`.

**Result (DEV clean, seed 1):**
- `answered 73.6% | right when answered 98.8% (lab bootstrap low 97.6%) | right overall 72.7% | balanced 65.3%`
- `coverage holding 95% right: 73.6% | out-of-scope named 0/67 | class-only answers 45 | crashes 0 | 187 ms | STAGE 2/3`
- `common plant materials right 73.6%, below half: acrylic, epoxy, pom | PE/PP told apart 92%, 0 wrong`
- Multi-seed clean: `seed=2`: `71.8% ans | 99.4% right (low 97.9%) | OOD 0/67 | common 72.7% | PE/PP 77%, 0w`; `seed=3`: `73.4% ans | 98.8% right (low 97.7%) | OOD 1/67 (43137 halite -> polyamide) | common 73.2% | PE/PP 85%, 0w`.

**Result (DEV stress, seed 1):**
- `answered 71.6% (-2.0 pp) | right when answered 99.1% (lab bootstrap low 98.3%) | right overall 70.9% | balanced 64.0%`
- `coverage holding 95% right: 71.6% | out-of-scope named 0/67 | class-only answers 41 | crashes 0 | 149 ms | STAGE 2/3`
- `common plant materials right 72.3% | PE/PP told apart 92%, 0 wrong`

**10 Worst Errors & Abstained Common-Material Root Causes (Round 8, across seeds 1–3):**
1. `22475` (`vinylester -> polyester`, clean seed 1 error #1): Flat `fpa_pen = 0.12` knocked true cross-lab FPA EVA match (`0.80`, `q_cov=0.93`, `e(1250-1850)/e_tot=0.484`, `ch=0.47`) down to `0.68`, losing to `polyester (0.72)`.
2. `43137` (`OOD halite -> polyamide`, clean seed 3): Broad adsorbed-water band at `1638 cm^-1` rises strictly monotonically across `1488–1638 cm^-1` (`0.11 -> 1.00`) with zero Amide II peak/valley, fooling `_band_max(1510, 1580)`.
3. `31395` (`styrenic ps 9. white foam -> mineral`, clean seed 3): Polystyrene foam with `696 (1.00) + 756 (0.44)` ring doublet and `ch=0.09` passed `_is_strict_inorganic_mineral`.
4. `43299, 43303` (seed 1) & `43310, 43313` (seeds 2–3) (`silicate biotite` abstained): Overbroad `mineral_veto_pvoh_refl` hit biotite silicates (`b870_950 = 0.31–0.63`, `b1135_1180 = 0.71–1.00`), whereas specular PVOH (`35107–35109`) has `b870_950 = 0.00` and `b1135_1180 = 0.19–0.30`.
5. `43413` (`silicate quartz`, seed 1) & `23245` (`silicate talc`, seed 2–3): Both strict inorganic minerals missed Gate 2 by `0.02` (`rb=0.50 vs 0.52` on `43413`; `top1=0.63 vs 0.65` with `+0.24` OOD margin on `23245`).
6. `24360` (`fluoro ptfe`, seed 3): Standard PTFE `CF2` doublet (`1152/1212`) did not veto rival `mineral`, dropping `margin` below threshold (`fluoro 94%`).
7. `35355` (seed 1) & `34634, 34635, 35333, 35336` (seeds 2–3) (`olefin` thick-film HDPE/MDPE/LDPE): Saturated C–H fundamental (`2850–2920`) left the unmistakable textbook crystalline PE combination-band triad (`720 CH2 rock >= 0.65`, `1896 comb. >= 0.15`, `2022 comb. >= 0.25`, `1465 scissor >= 0.15`, zero Si–O/ester — audited `16/16 = 100.0%` pure `olefin` across all 6 DEV labs!).
8. `31242` (`olefin` EAA pellet, seed 2): Missed `is_weathered_olefin` by `0.011` (`amide2 = 0.111 vs 0.10`).
9. `34444–34446, 34880–34883, 34888–34891` (`vinylester` thick-film EVA, 11 samples on seed 1): Fundamental fingerprint (`600–1850`) is optically saturated (`< 0.18`), while the unsaturated `2650–3900 cm^-1` overtone/combination region (`2920/2850 CH + 3120 + 3456 2*nu(C=O) + 3606`) matches cross-lab EVA references at `0.77–0.81` with `+0.18–0.22` rival margin and `+0.14–0.23` OOD margin (audited `19/19 = 100.0%` right, `0` errors, `0` OODs across all 6 DEV labs!).
10. `34458` (`olefin -> styrenic`), `34460` (`olefin -> diene`), `42929` (`oxide hematite -> cellulose`): Upstream mislabeled/contaminated DEV spectra (physically pure PS, diene, and cellulose spectra respectively) — left untouched to preserve physical fidelity.

**Decision:** KEEP Round 8 precision framework; implement all 9 physical fixes in Round 9.

---

## Round 9 / 9b — Biotite/PTFE/PS/Halite Physics Refinements + Organic FPA Weighting + Crystalline PE Triad + Shift-Tolerant Overtone Bank (2650–3900 cm^-1)

**Hypothesis:**
1. Separate biotite (`b870_950 >= 0.15` or `b1135_1180 >= 0.50`) from specular PVOH (`0.00` / `< 0.30`) in `mineral_veto_pvoh_refl`.
2. Add PTFE `CF2` doublet veto and PS `696 + 756` ring veto to `_is_strict_inorganic_mineral`.
3. Add monotonic adsorbed-water tail veto (`max(1510–1562) <= min(1562–1602) + 0.015` when `ch < 0.05` and `other_fp < 0.25`) to `polyamide` (eliminating `43137` halite).
4. Apply reduced `fpa_pen = 0.03` ONLY when the query is genuinely organic with strong FPA-window fingerprint energy (`ch >= 0.20`, `e(1250–1850)/e_tot >= 0.25`, `q_cov >= 0.85`), fixing `22475` EVA without exposing hydrated minerals or `23236` silicon.
5. Add crystalline thick-film PE combination-band triad override (`720 + 1896 + 2022 + 1465`, aromatic `1494–1525` prominence `< 0.15`, `sio < 0.15`, `est_co < 0.15`) -> `"olefin/polyethylene"`.
6. Calibrate strict inorganic mineral Gate 2 (`fp_min_ok` `rb >= 0.48` and `hi_ood_min_ok` with `ood_margin >= 0.18`) and EAA `amide2 < 0.15`.
7. Add shift-tolerant (`-6, -3, 0, +3, +6 cm^-1`) High-Wavenumber Overtone/Combination Fallback (`2650–3900 cm^-1`, detrended SG1 + BC, `s1 >= 0.72`, `margin >= 0.12`, `ood_margin >= 0.12`, guarded by `SNR >= 8.5`, `!is_co2_blank`, `fp_r < 0.18`, `ch31_r >= 0.28`, `ov_r >= 0.75`) BEFORE the mid-IR `no_fingerprint_band` gate (Round 9b fix after Round 9 initial hit `74.9%` common due to `ir_ok_fb` ordering & `1488` CH2 wing in `ar15_pe`).

**Prediction:** Pass **STAGE 3/3** (`common_right >= 75.0%`, `answered >= 75%`, `right >= 99%`, `low >= 98%`, `OOD 0/67`) across ALL 3 DEV seeds (`1, 2, 3`) and pass all `--stress` gates with `< 3 pp` answered drop and `0/67` OOD.

**Result (Round 9 initial — before 9b ordering/prominence fix, DEV seed 1):**
- Clean: `answered 75.4% | right 99.1% (low 98.4%) | OOD 0/67 | common 74.9% | PE/PP 92%, 0w | STAGE 2/3`
- Stress: `answered 73.6% (-1.8 pp) | right 99.1% (low 98.4%) | OOD 0/67 | common 73.6% | PE/PP 92%, 0w`

**Result (Round 9b — FINAL, across DEV seeds 1, 2, 3, clean & stress):**

| Split / Seed | Answered | Right (when ans) | Lab Bootstrap Low | Right Overall | Balanced | Common Right | OOD Named | PE/PP | Stress Ans Drop | Stage |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| DEV Clean `seed=1` | 77.0% | 99.1% | 98.5% | 76.3% | 67.1% | 76.0% | 0/67 | 95%, 0w | — | STAGE 3/3 |
| DEV Stress `seed=1` | 74.9% | 99.1% | 98.4% | 74.3% | 65.8% | 74.5% | 0/67 | 95%, 0w | -2.1 pp | Stress pass |
| DEV Clean `seed=2` | 75.6% | 99.7% | 99.0% | 75.4% | 66.7% | 75.3% | 0/67 | 87%, 0w | — | STAGE 3/3 |
| DEV Stress `seed=2` | 74.7% | 99.7% | 99.0% | 74.5% | 66.0% | 74.8% | 0/67 | 87%, 0w | -0.9 pp | Stress pass |
| DEV Clean `seed=3` | 75.6% | 99.4% | 98.8% | 75.2% | 66.6% | 75.2% | 0/67 | 85%, 0w | — | STAGE 3/3 |
| DEV Stress `seed=3` | 74.7% | 99.4% | 98.8% | 74.3% | 65.9% | 74.7% | 0/67 | 85%, 0w | -0.9 pp | Stress pass |

**Remaining Errors on DEV `seed=1` (ONLY 3 errors out of 341 answered, 0/67 OOD):**
1. `34458` (`olefin tpcldpe -> styrenic`, conf 0.843, `primpke`): Pure polystyrene spectrum (`698/756/1493/1601`) mislabeled `tpcldpe` upstream.
2. `34460` (`olefin tpcldpe -> diene`, conf 0.662, `primpke`): Strong `966 cm^-1` trans-butadiene spectrum mislabeled `tpcldpe` upstream.
3. `42929` (`oxide hematite -> cellulose`, conf 0.729, `moore`): Pure cellulose contamination spectrum (`1038/1104/2892/3360`, zero iron-oxide `445–580`) mislabeled `hematite` upstream.

**Decision:** KEEP Round 9b as final `v5/identify` implementation. Every clean DEV seed (`1, 2, 3`) reaches **STAGE 3/3** with `99.1%–99.7%` precision (`98.5%–99.0%` bootstrap low), `0/67` OOD across all 6 clean+stress runs, `85%–95%` PE/PP (0 wrong), and `-0.9` to `-2.1 pp` stress answered drop.
