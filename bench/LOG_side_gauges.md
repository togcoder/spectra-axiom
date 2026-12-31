# `side/gauges` Benchmark Log — Industrial Process Gauges

**Track**: `side/gauges` (branched from `origin/side/base` `bf0bc66`)
**Target under evaluation**: `src/spectra_axiom/quant_assay.py::compute_industrial_process_gauges`
**Harness**: `bench/side_gauges.py`
**Phase 1 status**: **CHƯA ĐẠT (FAIL — baseline recorded before any product code edits)**

---

## 1. Phase 1 Verdict & Gate Status (Baseline on Shipped `bf0bc66`)

Target gates (locked before Phase 2 edits, enforced on HELD-OUT at KIỂM TRA):
1. **Rank correlation**: `|Spearman rho| >= 0.90` against independent physical truth.
2. **Error vs. published band ratio**: `Axiom_RMSE / Baseline_RMSE <= 1.00` (raw physical units for direct-% gauges like `crystallinity_pe`; LOO-CV calibrated RMSE for dimensionless indices).
3. **Non-applicable material leak rate**: `<= 2.0%` overall AND per gauge across non-target materials (tested in BOTH `material_family=""` auto-detect AND `material_family=<true_group>` hinted modes).

**DEV baseline summary (`bf0bc66`, zero changes to `src/`):**
- **6 / 6 quantitative DEV tasks FAIL** (`chưa đạt`):
  - `DEV-CI-1` (Latvia UV PE+PP): `|rho| = 0.8400` (needs `>= 0.90`; baseline SAUB = `0.9600`), LOO-CV RMSE ratio = `0.843` — **FAIL**
  - `DEV-CI-2` (Poznań Thermal LDPE): `|rho| = 0.9577` (baseline Aniśko = `0.9550`), LOO-CV RMSE ratio = `1.023` (needs `<= 1.00`) — **FAIL**
  - `DEV-PE-Xc-1` (Latvia PE vs. DSC): `|rho| = 0.1469` (needs `>= 0.90`; baseline Zerbi = `0.4056`), Raw RMSE = `22.39%` vs. `19.88%` (ratio `1.126`, needs `<= 1.00`) — **FAIL**
  - `DEV-PE-Xc-2` (Poznań LDPE vs. DSC): `|rho| = 0.4912` (needs `>= 0.90`; baseline Zerbi = `0.4597`), Raw RMSE = `19.58%` vs. `29.50%` (ratio `0.664`) — **FAIL**
  - `DEV-PP-Xc-1` (Latvia PP vs. DSC): `|rho| = 0.8333` (needs `>= 0.90`; baseline Luongo = `0.8571`), LOO-CV RMSE ratio = `0.942` — **FAIL**
  - `DEV-ACR-1` (Torino/ICGM Cardanol Methacrylate UV): `|rho| = 0.9413` (baseline Vitale `A1638/A1725` = `1.0000`), LOO-CV RMSE = `14.976 s` vs. `13.473 s` (ratio `1.112`, needs `<= 1.00`) — **FAIL**
- **2 / 2 Non-applicable leak gate modes FAIL** (`chưa đạt`) on Open Specy `DEV_LABS` (469 balanced spectra, 4,582 checks):
  - `auto (material_family="")`: `55 / 4582 (1.20%)` overall, driven by `hydroxyl_hydrolysis_index` = **`47 / 221 (21.27%)`** (needs `<= 2.0%`), `pu_residual_nco` = `5 / 446 (1.12%)`, `carbonyl_oxidation_index` = `3 / 325 (0.92%)` — **FAIL**
  - `hinted (true group)`: `37 / 4582 (0.81%)` overall, driven by `hydroxyl_hydrolysis_index` = **`37 / 221 (16.74%)`** (needs `<= 2.0%`) — **FAIL**
- **Silicone sanity endpoint (UCSB & Dow, N=3, DEV sanity only)**: works under `transmission` (`PDMScopolymer = 0.0965 -> CuredNetwork = 0.0014`), but silently returns **`0.0`** on ALL spectra (including uncured Si-H precursor!) under `diamond_atr` because `DIAMOND_ATR_MASK_RANGE = (1900, 2235)` masks Si-H (`2115–2210 cm^-1`).

---

## 2. Locked DEV vs. HELD-OUT Split & Anti-Leakage Attestation

1. **Lab-disjoint split locked before any gauge execution**: Every quantitative gauge with held-out coverage is split strictly by originating laboratory (no lab appears in both DEV and HELD-OUT).
2. **Zero HELD-OUT evaluation in Phase 1**: Held-out files were downloaded solely to verify URLs, open licenses, exact SHA-256 checksums, and minimal header/sheet/metadata schemas so `bench/side_gauges.py --split heldout` executes cleanly at final KIỂM TRA. **Zero** calls to `compute_industrial_process_gauges`, **zero** band ratios, **zero** correlations, and **zero** leak counts were ever run on any HELD-OUT dataset in Phase 1.
3. **Zero EXAM / Zero KIT contamination**: The DEV non-applicable leak gate draws exclusively from `bench/arena.py`'s 7 `DEV_LABS` (`primpke`, `julia, davidson`, `rachel kozloski`, `flopp`, `moore institute for plastic pollution research`, `kimmel_center`, `gicquel et al. 2024`), explicitly excluding `EXAM` labs and `KIT_LAB`.
4. **Zero downloaded spectra committed**: All external downloads reside strictly under `bench/.cache/side_gauges/` (gitignored via `bench/.cache/`).

---

## 3. Complete Dataset Registry (URLs, Licenses, SHA-256 Checksums)

### 3.1 DEV Datasets

| ID | Gauge(s) | Lab / Authors / Reference | License | Mode / Units | Independent Truth | Published Baseline | Files & SHA-256 |
|---|---|---|---|---|---|---|---|
| `z14591484` | `carbonyl_oxidation_index`, `crystallinity_pe`, `crystallinity_pp` | Latvian State Inst. of Wood Chemistry — Kuka et al. (*Polym. Degrad. Stab.* 2024; Zenodo 2025, `doi:10.5281/zenodo.14591484`) | `CC-BY-4.0` | ATR-FTIR (Absorbance, `0.48 cm^-1` step, 3 reps × 20 conditions) | UV exposure (`0, 100, 500, 1000 h`) for LDPE, LLDPE, HDPE, PP1, PP2; DSC cooling crystallinity $X_c$ (%) from `DSC_set1_cryst_temp.xlsx` ($\Delta H_{100\%} = 293$ J/g PE, $207$ J/g PP; using valid `PP1 1000h - 2` `5.26 mg` run instead of unweighed `1.0 mg` sheet) | CI: SAUB $A_{1550\text{–}1850}/A_{1400\text{–}1500}$; PE: Zerbi $I_{730}/I_{720}$ (%); PP: Luongo $A_{998}/A_{973}$ | `ATR_FTIR_spectra.xlsx` (`23,975,858 B`, `429d380a484f5088e5c6a7ef9b576cb88f9b6d3dced8fab23ce42bc07a63cee9`); `DSC_set1_cryst_temp.xlsx` (`2,894,422 B`, `b9fa81241bf5fa922e79f7e7bd9606eba008e4206f7bfc64e6c8e602c868e60f`) |
| `z18946029` | `carbonyl_oxidation_index`, `crystallinity_pe` | Poznań Univ. of Technology — Aniśko-Michalak et al. (*ACS Omega* 2025, `10.1021/acsomega.5c00636`; `doi:10.5281/zenodo.18946029`) | `CC-BY-4.0` | JASCO ATR-FTIR (Absorbance, `0.96 cm^-1` step, 202 raw `.txt` files) | Thermal aging days (`0, 1, 2, 5, 8, 12, 16, 20 d`) at `90/100/110 °C` across 3 biobased LDPE grades (`LDPE-SBC-818`, `LDPE-SEB-853`, `LDPE-SPB-681`); DSC heating $X_c$ (%) from `DSC.zip` (64 paired conditions, $\Delta H_{100\%} = 293$ J/g) | CI: Aniśko $A_{1600\text{–}1850}/A_{1400\text{–}1500}$; PE: Zerbi $I_{730}/I_{720}$ (%) | `FTIR_spectra.zip` (`6,849,278 B`, `53c81199d1ae432b91b0f2c82c0b09c02fc8802756a92c1584d25fde58bc5f9f`); `DSC.zip` (`461,243 B`, `fa775d7a30b32cda0b5372cf618667ea3f112767368e3eceeb78674be59243a2`) |
| `z5800056` | `uv_acrylate_cc_ratio` | Politecnico di Torino / ICGM Montpellier — Vitale et al. (*Materials* 2022, 15(1):339; `doi:10.5281/zenodo.5800056`) | `CC-BY-4.0` | RT-FTIR Transmission (Absorbance, 107 non-background CSVs across 10 runs) | UV irradiation time (`0` to `110 s`) at `100/130/140 mW/cm^2` N2 (cardanol methacrylate + D1173) | Primary: Vitale $A_{1638}/A_{1725}$ (`1624–1655 / 1685–1765`, avoiding `1605 cm^-1` cardanol phenyl ring); Secondary: $A_{813}/A_{1725}$ | `CM+PI N2.zip` (`23,936,535 B`, `c6b32605b44afd4b22bcd9783ef3105d5a6f693e5e9a89556de2732c3dc0723d`) |
| `z12667603` *(DEV sanity only)* | `silicone_sih_cure` | UCSB & Dow — Getty et al. (Dryad `10.5061/dryad.tx95x6b54` / `doi:10.5281/zenodo.12667603`, 2024) | `CC0-1.0` | FTIR `%T` (`MainText/Figure3/Figure3a.csv`, N=3 spectra) | Cure stage (`crosslinker`, `PDMScopolymer` Si-H precursor, `CuredNetwork`), verified by `Figure3b.csv` 29Si NMR | $A_{2160}/A_{1260}$ (`2115–2205 / 1240–1285 cm^-1`) | `MainText.zip` (`407,583 B`, `e77e099a9547d3cf9b268f11757d12f02913c9e87f3a6311fc2b45e9ec14205f`) |
| Open Specy `DEV_LABS` | Non-applicable leak gate (all 11 gauges) | Open Specy v1 library (`nobaseline.rds`, 7 `DEV_LABS` only per `bench/arena.py`; ZERO EXAM, ZERO KIT) | `CC-BY-4.0` | ATR/Trans FTIR (469 balanced deduplicated spectra across 25 material groups) | Known non-target material group (4,582 non-applicable gauge checks) | Zero leaks (`<= 2.0%` gate) | `nobaseline.rds` (`f7eedc12528e2cf4cfe688c49f74377618370c89f855aaf5c46b92c9c8b0c6f0`) |

### 3.2 HELD-OUT Datasets (Schema & SHA-256 Verified ONLY — ZERO Gauge Evaluation in Phase 1)

| ID | Gauge(s) | Lab / Authors / Reference | License | Mode / Units | Independent Truth | Published Baseline | Files & SHA-256 |
|---|---|---|---|---|---|---|---|
| `z7920327` | `carbonyl_oxidation_index` + PLA negative control | NIVA Norway — Binda & Nizzetto (`doi:10.5281/zenodo.7920327`, 2023) | `CC-BY-4.0` | ATR-FTIR (Absorbance; PE/PP Pristine + UV-B `0–900 h`, plus 34 PLA native-carbonyl spectra) | UV-B ageing time (`0, 48, 120, 240, 480, 720, 900 h`) for PE & PP; PLA = non-applicable leak check | SAUB $A_{1550\text{–}1850}/A_{1400\text{–}1500}$ | `All samples dataset FTIR.xlsx` (`3,482,826 B`, `d1d994c25be7b6ddac809bd4308c0afb0c6700dbfb4c15c882632fee5600236b`) |
| `z14417456` | `carbonyl_oxidation_index` | Univ. of Augsburg — Cugler Moreira et al. (`doi:10.5281/zenodo.14417456`, 2024) | `CC-BY-4.0` | ATR-FTIR (fractional Transmittance `0–1`, 8 PE plasticulture films × 10 UV days, 3 reps) | UV days (`0, 21, 26, 31, 39, 40, 42, 52, 60, 80 d`) + companion author CI (`ESR06_11.csv`) | SAUB $A_{1550\text{–}1850}/A_{1400\text{–}1500}$ | `ESR06_11.csv` (`09092644...`), `ESR06_16.csv` (`c5eb44a1...`) – `ESR06_113.csv` (`b8d74fb7...`) — all 9 exact SHA-256s pinned in `bench/side_gauges.py::MANIFEST` |
| `mds2-3035` | `crystallinity_pe` | NIST — Burkey, Kotula, Snyder, Orski & Beers (`doi:10.18434/mds2-3035`, 2023) | `NIST-Open` (Public Domain) | Nicolet iS50 ATR-FTIR (Absorbance, `4 cm^-1`, 16 Entries) | TA Discovery DSC `Crystallinity (%)` from `README.txt` (`60%–90%`, N=16) | Zerbi $I_{730}/I_{720}$ (%) | `README.txt` (`d9fced6a8937a47f6b4fe8c7e6b9542ec018eba622daa8f5c9b8e73c7b8ea963`) + `Entry 1`–`Entry 16` `ATR.CSV` (all 16 exact SHA-256s pinned in `bench/side_gauges.py::MANIFEST`) |
| `z25221613` | `crystallinity_pe` | Pamukkale Univ. — Konukman, Atalay & Gök (`doi:10.5281/zenodo.25221613`) | `CC-BY-4.0` | ATR-FTIR (`%T`, 31 CSVs across 10 evaluated LDPE/diatomite/MCC samples; `PE-1M` excluded per authors' `not_determined` flag) | DSC `apparent_crystallinity_from_reported_enthalpy_percent` (`16.8%–31.6%`) in `analysis/thermal_parameters_recalculated.csv` | Zerbi $I_{730}/I_{720}$ (%) | `LDPE_Diatomite_MCC_Data_v1.1.0.zip` (`4,564,076 B`, `b432b66c908b25acd383ed997383b44c4ae478bc8f0ac0fc1cda5e9255440ff7`) |
| `z17533338` | `crystallinity_pp` | FTPO Slovenia — Kupnik et al. (`doi:10.5281/zenodo.17533338`, 2025) | `CC-BY-4.0` | ATR-FTIR (`%T`, decimal comma, 6 PP / PP-vitrimer / PP-CF20 `.txt` files) | Paired DSC heating `.txt` scans ($\Delta H_m / [(1 - w_{\text{CF}}) \cdot 207\text{ J/g}]$, $w_{\text{CF}} = 0.20$ for `PP-CF20` & `PPV-CF20`) | Luongo $A_{998}/A_{973}$ | `FTPO_051125_AM-PP-CF-Vitrimer-Dataset.zip` (`14,294,920 B`, `43b5fba1acfd9b63f289fd7f057b1e4e7e78747f45357d3baaf3bd7b28968347`) |
| `z14723415` | `uv_acrylate_cc_ratio` *(binary uncured vs. cured across 7 resins)* | UMCS Lublin — Podgórski & Banaszek (*Sustain. Mater. Technol.* 2025, `10.1016/j.susmat.2025.e01270`; `doi:10.5281/zenodo.14723415`) | `CC-BY-4.0` | Bruker Tensor 27 ATR-FTIR OPUS binaries (`.0`–`.14`) across 7 methacrylate/acrylate formulations | Binary uncured (`nieutw`, 0) vs. cured (`utw`, 1) per OPUS header/filename (`DSC.zip` contains proprietary NETZSCH `.ngb-sd7` binaries, so held-out checks 7/7 uncured-vs-cured directionality & DC agreement rather than continuous time-course $\rho$) | Vitale $A_{1638}/A_{1725}$ & $A_{813}/A_{1725}$ | `FT-IR analysis.zip` (`13,242,005 B`, `7500de34298c40d4b05c83eafa1d3726e182de306f3cce11b3136d1808e1f663`) |
| `bench/unknowns.npz` + NIVA PLA | Non-applicable leak gate (all 11 gauges) | Repo `bench/unknowns.npz` (92 CC BY 4.0 non-polymer spectra) + NIVA `z7920327` PLA (34 spectra) | `CC-BY-4.0` | FTIR Absorbance (126 held-out non-target spectra) | Non-polymer OOD + native-carbonyl PLA | Zero leaks (`<= 2.0%` gate) | `bench/unknowns.npz` (in repo) + `z7920327` above |

---

## 4. Verbatim DEV Baseline Output (`bf0bc66`)

Command:
```sh
PYTHONPATH=/tmp/side_gauges/src python3 -u /tmp/side_gauges/bench/side_gauges.py --split dev --show-errors
```

### 4.1 Summary Table (Verbatim)

```text
Task                                             | N_c |  App% | |rho|_Ax | |rho|_BL | ErrRat | Gate
------------------------------------------------------------------------------------------------------
DEV-CI-1: Latvia UV PE+PP (z14591484)            |  20 | 100.0 |   0.8400 |   0.9600 |  0.843 | FAIL
DEV-CI-2: Poznan Thermal LDPE (z18946029)        |  72 | 100.0 |   0.9577 |   0.9550 |  1.023 | FAIL
DEV-PE-Xc-1: Latvia PE vs DSC (z14591484)        |  12 | 100.0 |   0.1469 |   0.4056 |  1.126 | FAIL
DEV-PE-Xc-2: Poznan LDPE vs DSC (z18946029)      |  64 | 100.0 |   0.4912 |   0.4597 |  0.664 | FAIL
DEV-PP-Xc-1: Latvia PP vs DSC (z14591484)        |   8 | 100.0 |   0.8333 |   0.8571 |  0.942 | FAIL
DEV-ACR-1: Torino/ICGM Cardanol Methacrylate UV  | 107 | 100.0 |   0.9413 |   1.0000 |  1.112 | FAIL
Leak Gate [auto (material_family='')]        | 4582 checks | leaks=55 (1.20%) | FAIL
Leak Gate [hinted (true group)      ]        | 4582 checks | leaks=37 (0.81%) | FAIL
```

### 4.2 Detailed Per-Task DEV Metrics (Verbatim)

```text
--- [DEV-CI-1: Latvia UV PE+PP (z14591484)] gauge=carbonyl_oxidation_index | baseline=SAUB A(1550-1850)/A(1400-1500) ---
  N_spectra=60 | N_conditions=20 | applicable(hint)=100.0% | applicable(auto)=100.0%
  Mean per-series Spearman rho: Axiom=+0.8400 (|rho|=0.8400) | Baseline=+0.9600 (|rho|=0.9600)
  Pooled cond Spearman rho:     Axiom=+0.6903 | Baseline=+0.7756 | Per-spec rho: Axiom=+0.6826, Baseline=+0.7652
  LOO-CV RMSE / MAE (cal):      Axiom=4257.497 / 2228.592 | Baseline=5053.064 / 2606.694 | Ratio(LOO)=0.843
  GATE: FAIL (chua dat: |rho|=0.8400 < 0.90)
  Per-series breakdown:
    HDPE                       (n= 4): Axiom rho=+1.0000 | Baseline rho=+1.0000
    LDPE                       (n= 4): Axiom rho=+1.0000 | Baseline rho=+1.0000
    LLDPE                      (n= 4): Axiom rho=+0.8000 | Baseline rho=+1.0000
    PP1                        (n= 4): Axiom rho=+1.0000 | Baseline rho=+1.0000
    PP2                        (n= 4): Axiom rho=+0.4000 | Baseline rho=+0.8000

--- [DEV-CI-2: Poznan Thermal LDPE (z18946029)] gauge=carbonyl_oxidation_index | baseline=Anisko A(1600-1850)/A(1400-1500) ---
  N_spectra=217 | N_conditions=72 | applicable(hint)=100.0% | applicable(auto)=99.5%
  Mean per-series Spearman rho: Axiom=+0.9577 (|rho|=0.9577) | Baseline=+0.9550 (|rho|=0.9550)
  Pooled cond Spearman rho:     Axiom=+0.8561 | Baseline=+0.8678 | Per-spec rho: Axiom=+0.8512, Baseline=+0.8583
  LOO-CV RMSE / MAE (cal):      Axiom=2.753 / 2.249 | Baseline=2.691 / 2.148 | Ratio(LOO)=1.023
  GATE: FAIL (chua dat: RMSE_ratio=1.023 > 1.00)
  Per-series breakdown:
    LDPE-SBC-818_100C          (n= 8): Axiom rho=+0.9762 | Baseline rho=+1.0000
    LDPE-SBC-818_110C          (n= 8): Axiom rho=+1.0000 | Baseline rho=+0.9762
    LDPE-SBC-818_90C           (n= 8): Axiom rho=+0.9762 | Baseline rho=+1.0000
    LDPE-SEB-853_100C          (n= 8): Axiom rho=+1.0000 | Baseline rho=+1.0000
    LDPE-SEB-853_110C          (n= 8): Axiom rho=+1.0000 | Baseline rho=+1.0000
    LDPE-SEB-853_90C           (n= 8): Axiom rho=+0.8095 | Baseline rho=+0.7619
    LDPE-SPB-681_100C          (n= 8): Axiom rho=+0.9524 | Baseline rho=+0.9524
    LDPE-SPB-681_110C          (n= 8): Axiom rho=+1.0000 | Baseline rho=+1.0000
    LDPE-SPB-681_90C           (n= 8): Axiom rho=+0.9048 | Baseline rho=+0.9048

--- [DEV-PE-Xc-1: Latvia PE vs DSC (z14591484)] gauge=crystallinity_pe | baseline=Zerbi I730/I720 (%) ---
  N_spectra=36 | N_conditions=12 | applicable(hint)=100.0% | applicable(auto)=0.0%
  Condition Spearman rho:       Axiom=-0.1469 (|rho|=0.1469) | Baseline=-0.4056 (|rho|=0.4056)
  Per-spectrum Spearman rho:    Axiom=-0.1906 | Baseline=-0.3997
  Raw RMSE / MAE (phys units):  Axiom=22.390 / 19.619 | Baseline=19.880 / 18.006 | Ratio(Raw)=1.126
  LOO-CV RMSE / MAE (cal):      Axiom=20.264 / 16.887 | Baseline=18.576 / 15.157 | Ratio(LOO)=1.091
  GATE: FAIL (chua dat: |rho|=0.1469 < 0.90, RMSE_ratio=1.126 > 1.00)

--- [DEV-PE-Xc-2: Poznan LDPE vs DSC (z18946029)] gauge=crystallinity_pe | baseline=Zerbi I730/I720 (%) ---
  N_spectra=195 | N_conditions=64 | applicable(hint)=100.0% | applicable(auto)=0.0%
  Condition Spearman rho:       Axiom=-0.4912 (|rho|=0.4912) | Baseline=-0.4597 (|rho|=0.4597)
  Per-spectrum Spearman rho:    Axiom=-0.5142 | Baseline=-0.4875
  Raw RMSE / MAE (phys units):  Axiom=19.583 / 15.290 | Baseline=29.499 / 26.235 | Ratio(Raw)=0.664
  LOO-CV RMSE / MAE (cal):      Axiom=5.740 / 4.448 | Baseline=5.978 / 4.530 | Ratio(LOO)=0.960
  GATE: FAIL (chua dat: |rho|=0.4912 < 0.90)

--- [DEV-PP-Xc-1: Latvia PP vs DSC (z14591484)] gauge=crystallinity_pp | baseline=Luongo A998/A973 ---
  N_spectra=24 | N_conditions=8 | applicable(hint)=100.0% | applicable(auto)=0.0%
  Condition Spearman rho:       Axiom=-0.8333 (|rho|=0.8333) | Baseline=-0.8571 (|rho|=0.8571)
  Per-spectrum Spearman rho:    Axiom=-0.8485 | Baseline=-0.8669
  LOO-CV RMSE / MAE (cal):      Axiom=3.994 / 3.166 | Baseline=4.241 / 3.315 | Ratio(LOO)=0.942
  GATE: FAIL (chua dat: |rho|=0.8333 < 0.90)

--- [DEV-ACR-1: Torino/ICGM Cardanol Methacrylate UV (z5800056)] gauge=uv_acrylate_cc_ratio | baseline=Vitale A1638/A1725 ---
  N_spectra=107 | N_conditions=107 | applicable(hint)=100.0% | applicable(auto)=0.0%
  Mean per-series Spearman rho: Axiom=-0.9413 (|rho|=0.9413) | Baseline=-1.0000 (|rho|=1.0000)
  Pooled cond Spearman rho:     Axiom=-0.9008 | Baseline=-0.9322 | Per-spec rho: Axiom=-0.9008, Baseline=-0.9322
  LOO-CV RMSE / MAE (cal):      Axiom=14.976 / 11.980 | Baseline=13.473 / 10.401 | Ratio(LOO)=1.112
  Secondary baseline (A813/A1725): rho=-0.9419 (|rho|=0.9419) | LOO-CV RMSE=16.100
  GATE: FAIL (chua dat: RMSE_ratio=1.112 > 1.00)

--- [DEV-SIL-SANITY: UCSB & Dow Silicone (z12667603, N=3 ONLY — NOT HELD-OUT VALIDATED)] ---
  Modality=transmission:
    crosslinker      | axiom(hint)=    0.0017 | axiom(auto)=      None | base A2160/A1260=0.0006
    PDMScopolymer    | axiom(hint)=    0.0965 | axiom(auto)=      None | base A2160/A1260=0.0904
    CuredNetwork     | axiom(hint)=    0.0014 | axiom(auto)=      None | base A2160/A1260=0.0002
  Modality=diamond_atr:
    crosslinker      | axiom(hint)=       0.0 | axiom(auto)=      None | base A2160/A1260=0.0006
    PDMScopolymer    | axiom(hint)=       0.0 | axiom(auto)=      None | base A2160/A1260=0.0904
    CuredNetwork     | axiom(hint)=       0.0 | axiom(auto)=      None | base A2160/A1260=0.0002

=== NON-APPLICABLE LEAK GATE: Open Specy DEV_LABS (balanced, ZERO EXAM/KIT) (N=469 spectra) ===
  Mode: auto (material_family='') | Overall: 55/4582 (1.20%) | GATE: FAIL (chua dat, max/overall > 2.0%)
    carbonyl_oxidation_index    :    3 /  325 ( 0.92%)   [ex: vinylester:eva -> 1.839, 1.158, 1.534]
    hydroxyl_hydrolysis_index   :   47 /  221 (21.27%)  <-- LEAK [ex: OOD:sulfur, OOD:fluorite, carbonate:calcite]
    epoxy_oxirane_ratio         :    0 /  468 ( 0.00%)
    pu_residual_nco             :    5 /  446 ( 1.12%)   [ex: pan:*acrylic 7, styrenic:ps, vinylester:peva]
    silicone_sih_cure           :    0 /  444 ( 0.00%)
    uv_acrylate_cc_ratio        :    0 /  458 ( 0.00%)
    crystallinity_pe            :    0 /  444 ( 0.00%)
    crystallinity_pp            :    0 /  444 ( 0.00%)
    crystallinity_pet           :    0 /  444 ( 0.00%)
    crystallinity_pa            :    0 /  444 ( 0.00%)
    crystallinity_ptfe          :    0 /  444 ( 0.00%)
  Mode: hinted (true group) | Overall: 37/4582 (0.81%) | GATE: FAIL (chua dat, max/overall > 2.0%)
    carbonyl_oxidation_index    :    0 /  325 ( 0.00%)
    hydroxyl_hydrolysis_index   :   37 /  221 (16.74%)  <-- LEAK [ex: OOD:sulfur, OOD:fluorite, carbonate:calcite]
    epoxy_oxirane_ratio         :    0 /  468 ( 0.00%)
    pu_residual_nco             :    0 /  446 ( 0.00%)
    silicone_sih_cure           :    0 /  444 ( 0.00%)
    uv_acrylate_cc_ratio        :    0 /  458 ( 0.00%)
    crystallinity_pe            :    0 /  444 ( 0.00%)
    crystallinity_pp            :    0 /  444 ( 0.00%)
    crystallinity_pet           :    0 /  444 ( 0.00%)
    crystallinity_pa            :    0 /  444 ( 0.00%)
    crystallinity_ptfe          :    0 /  444 ( 0.00%)
```

---

## 5. Top Phase 1 Root-Cause Error Diagnosis (Handoff to Phase 2)

1. **`hydroxyl_hydrolysis_index` leaks on inorganic minerals & non-polymers (`21.27%` auto, `16.74%` hinted)**:
   - `_HI_BLOCKED_TOKS` in `src/spectra_axiom/quant_assay.py` blocks native-OH polymers (`cellulose`, `pvoh`, `peg`, `protein`) but omits inorganic/non-polymer families (`carbonate`, `calcite`, `silicate`, `gypsum`, `sulfate`, `oxide`, `mineral`, `fluorite`, `sulfur`, `silicone`, `ptfe`, `fluoro`, `unknown`), and the auto-detect gate permits weak noise near `2920 cm^-1` / `1465 cm^-1` to pass the aliphatic CH floor on minerals.
   - Secondary auto-mode leaks: `pu_residual_nco` (`1.12%`, 5/446) triggers on PAN nitrile (`2243 cm^-1` bleeding into `2225–2310 cm^-1`) and minor baseline artefacts; `carbonyl_oxidation_index` (`0.92%`, 3/325) triggers on EVA (`vinylester`, native acetate C=O) when `material_family=""`.
2. **`uv_acrylate_cc_ratio` saturates at `0.0000` above ~50% conversion on methacrylates (`|rho| = 0.9413` vs. published `1.0000`, `ErrRatio = 1.112`)**:
   - Shipped code uses `r_810 = a_810 / a_co_ac` (`795–825 / 1695–1765 cm^-1`) as the primary `value` (`r_1635` is only printed in `interpretation`). On cardanol methacrylate (`z5800056`), the weak `810 cm^-1` `=CH2` wag is wiped out to `0.0000` from `50 s` onward, creating tied zeros across `50–110 s`, whereas the `1638 cm^-1` C=C stretch (`1624–1655 / 1685–1765 cm^-1`) maintains clean monotonic decay (`|rho| = 1.0000` on 10/10 runs, LOO-CV RMSE `13.473 s` vs. Axiom `14.976 s`).
3. **`silicone_sih_cure` silently returns `0.0` ("CURED") under `diamond_atr`**:
   - `opus_io.DIAMOND_ATR_MASK_RANGE = (1900.0, 2235.0)` masks the Si-H stretching window (`2115–2210 cm^-1`) inside `spec.valid_mask`. Under `transmission`, `PDMScopolymer` reads `0.0965` vs. `CuredNetwork = 0.0014`, whereas under `diamond_atr` the identical spectrum silently returns `0.0` with no warning/exclusion.
4. **`carbonyl_oxidation_index` narrow carbonyl band loses early-aging monotonicity (`Latvia |rho| = 0.8400` vs. SAUB `0.9600`; `Poznań ErrRatio = 1.023`)**:
   - Shipped `1685–1765 / 1435–1485 cm^-1` excludes broader photo-/thermo-oxidation carbonyl shoulders (`1650–1685 cm^-1` conjugated ketones/acids and `1765–1850 cm^-1` lactones/peresters) and causes early-aging inversions on Latvia `LLDPE` (`0h = 0.0162 > 100h = 0.0160`) and `PP2` (`100h = 0.0727 > 500h = 0.0641`), while slightly trailing Aniśko `A(1600–1850)/A(1400–1500)` on Poznań LOO-CV RMSE (`2.753 d` vs. `2.691 d`).
5. **`crystallinity_pe` & `crystallinity_pp` on UV/thermally aged polyolefins (surface ATR chemi-crystallization vs. bulk DSC)**:
   - On both Latvia (`z14591484`) and Poznań (`z18946029`), both shipped Axiom and published Zerbi (`730/720`) / Luongo (`998/973`) baselines show **negative** Spearman correlations with bulk DSC (`-0.15` to `-0.49` PE; `-0.83` to `-0.86` PP) because ATR probes the top ~1–2 µm oxidized surface undergoing **chemi-crystallization** (higher `730/720` and `998/973` with aging), while bulk DSC enthalpy declines with oxidation/cross-linking (and cooling from 200 °C in Latvia `DSC_set1` erases the surface skin).
   - Additionally, on Latvia PE, Axiom's raw RMSE (`22.39%`) is worse than plain Zerbi (`19.88%`, `ErrRatio = 1.126`) due to attenuated `730 cm^-1` intensity in diamond ATR (`HDPE 0h` `pk730/pk720 = 0.281` -> `36.9%` vs. DSC `78.1%`) and shoulder leakage near `726 cm^-1` in low-crystallinity `LDPE 0h` (`36.0%` vs. DSC `28.2%`). On Poznań LDPE, Axiom's raw RMSE (`19.58%`) beats plain Zerbi (`29.50%`, `ErrRatio = 0.664`) because area integration is less inflated by the broadened `110°C` doublet than max-height, though oxidized `110°C/20d` samples still read `60–65%` vs. DSC `14–21%`.

---

## 6. Chưa Kiểm Chứng / Not Validated Gauges & Repository Search Audit

The following gauges **remain explicitly marked "chưa kiểm chứng (not validated)"** due to the absence of freely downloadable, open-license raw FTIR + independent physical truth datasets:

1. **`silicone_sih_cure`**: Only a single-lab, 3-spectrum DEV sanity endpoint exists (`zenodo.12667603`, UCSB & Dow, CC0 1.0). **Not validated** on multi-point or held-out data.
2. **`epoxy_oxirane_ratio`**: **Chưa kiểm chứng (not validated)**.
3. **`pu_residual_nco`**: **Chưa kiểm chứng (not validated)**.
4. **`crystallinity_pet`**, **`crystallinity_pa`**, **`crystallinity_ptfe`**: **Chưa kiểm chứng (not validated)**.
5. *(Partial scope note for `uv_acrylate_cc_ratio`)*: DEV (`zenodo.5800056`, Torino/ICGM) is a full 10-run, 107-spectrum continuous RT-FTIR cure time-course (`0–110 s`), whereas HELD-OUT (`zenodo.14723415`, UMCS Lublin) provides Bruker OPUS spectra across 7 methacrylate/acrylate formulations with binary uncured (`nieutw`) vs. cured (`utw`) truth (companion `DSC.zip` stores proprietary NETZSCH `.ngb-sd7` binaries).

### Repositories Searched (18+ Public Archives)
- Zenodo, Figshare, Mendeley Data, NIST Public Data Repository (PDR), Dryad, DataCite, OSF, Harvard Dataverse, 4TU.ResearchData, Federated Research Data Repository (FRDR), GitHub, Google Dataset Search, ScienceDB, UMN DRUM, University of Bath Research Data Archive, University of Cambridge Apollo, University of Southampton Pure, AGH RODBUK.

### Blocked / Unextractable Leads Documented
- `zenodo.24730834`: `81.68 MB` `.rar` archive (exceeds HTTP proxy size cap and sandbox lacks `unrar`).
- Mendeley Data datasets blocked by Cloudflare HTTP 403 automated-download protection: `gx9mbxvnf2`, `nd6fd96wnt`, `5f6fym89zm`, `5kmd69g767`, `mhmzb2ssv7`, `5vrk23ng3c`.
- FRDR `10.20383/103.0897`: inaccessible/restricted bulk retrieval.

---

## 7. Phase 2 Iterative Physics-Grounded Experiments (`side/gauges`)

### Step 0 — Frozen Harness DSC Audit (`DEV-PE-Xc-1`, `DEV-PE-Xc-2`, `DEV-PP-Xc-1`)
- **Question**: Is the negative Spearman correlation between FTIR crystallinity and DSC crystallinity on Latvia (`-0.1469` PE, `-0.8333` PP) and Poznań (`-0.4912` LDPE) caused by a DSC parsing bug in `bench/side_gauges.py` or genuine polymer physics?
- **Verification**: Audited raw `z14591484/DSC_set1_cryst_temp.xlsx` and `z18946029/DSC.zip` headers, columns, and units:
  - Latvia `DSC_set1_cryst_temp.xlsx`: column `t [s]`, `Tr [°C]` cooling `200 -> 25 °C` at `10 °C/min`, `Heatflow [mW]`, and column 5 `Heatflow / mass_mg [W/g]`. Integrating `W/g * dt [s]` and dividing by `293 J/g` (PE) / `207 J/g` (PP) yields physically textbook crystallinities (`HDPE 0h = 78.11%`, `LLDPE 0h = 61.34%`, `LDPE 0h = 28.25%`, `PP1 0h = 49.60%`, `PP2 0h = 46.85%`).
  - Poznań `DSC.zip`: NETZSCH `SEG. 7: -30°C/10.0(K/min)/200°C` (2nd heating scan, `mW/mg = W/g` vs `Time/min * 60 = s`), yielding `~38–45%` unaged LDPE dropping to `13.7–20.8%` after severe `110 °C / 20 d` thermal oxidation/cross-linking.
- **Verdict**: **Zero bench parsing bug — `bench/side_gauges.py` stays strictly frozen.** Negative correlations are genuine polymer physics (surface ATR chemi-crystallization in the top ~1–2 µm oxidized skin vs. bulk post-melt DSC enthalpy loss from chain scission/cross-linking), matching the published Zerbi (`-0.4056`, `-0.4597`) and Luongo (`-0.8571`) baselines.

---

### Experiment 1 — Physics-Grounded Non-Applicable Material Gating (`hydroxyl_hydrolysis_index`, `pu_residual_nco`, `carbonyl_oxidation_index`)
- **Hypothesis**:
  1. `hydroxyl_hydrolysis_index` leaked `47/221 (21.27%)` in auto mode and `37/221 (16.74%)` in hinted mode because hinted mode used an incomplete blocklist missing hydrophilic polyethers (`peg` = 25/37 hinted leaks) and inorganic minerals/OOD (`oxide` = 6, `carbonate`/`calcite` = 3, `OOD`/`unknown` = 2, `sulfate`/`gypsum` = 1), while auto mode accepted any peak `>= 0.15 * y_max` in `2810–2990 cm^-1` without verifying aliphatic `CH2` scissoring (`1445–1480 cm^-1`), `SNR >= 8 * sigma_noise`, or rejecting ether/silicate (`980–1150 cm^-1`), carbonate (`855–892` / `1390–1435 cm^-1`), ester, or carboxylate/amide bands.
  2. `pu_residual_nco` leaked `5/446 (1.12%)` in auto mode because PAN/acrylic nitrile `-C≡N` (`2244 cm^-1`, 4/5 leaks) and atmospheric `CO2` edge shoulder (`2294 cm^-1`, 1/5 leaks) fell inside `2240–2298 cm^-1`; true isocyanate `-N=C=O` peaks strictly inside `2256–2285 cm^-1` alongside urethane carbonyl/aromatic/amide co-bands.
  3. `carbonyl_oxidation_index` leaked `3/325 (0.92%)` in auto mode on low-VA `EVA` (`vinylester`) whose sharp ester `C=O` apex (`1740 cm^-1`, `y_1735 / y_1715 >= 1.21`) paired with localized acetate `C–O` (`1205–1265 cm^-1`, `h_1235 >= 0.07 * y_max`) sat below the broad `h_ester_co >= 0.25` threshold, whereas all 277 real aged PE/PP spectra in Latvia + Poznań had `y_1735 / y_1715 <= 1.02` and `h_1235 <= 0.03`.
- **Prediction**: Replacing the HI hinted blocklist with an explicit non-OH organic polymer allowlist (`_HI_ALLOWED_TOKS`) minus expanded `_HI_NATIVE_OH_NH_BLOCKED`, enforcing aliphatic CH/CH2 + mineral/ether/ester/soap vetoes in auto-HI, restricting auto-NCO peak apex to `2256–2285 cm^-1` with SNR & co-band checks, and adding the paired ester-apex + acetate-C–O veto to CI will drop BOTH auto and hinted leak gates to `<= 2.0%` overall and per gauge (`~0.00%`) with zero loss of applicability on real DEV cohorts and 0 new pytest failures.
- **Exact DEV Result (Before -> After)**:
  - Leak Gate `auto`: `55 / 4582 (1.20%)` [max `hydroxyl_hydrolysis_index` `47/221 = 21.27%`, `pu_residual_nco` `5/446 = 1.12%`, `carbonyl_oxidation_index` `3/325 = 0.92%`] **-> `0 / 4582 (0.00%)`** across all 11 gauges (**PASS**).
  - Leak Gate `hinted`: `37 / 4582 (0.81%)` [max `hydroxyl_hydrolysis_index` `37/221 = 16.74%`] **-> `0 / 4582 (0.00%)`** across all 11 gauges (**PASS**).
  - Real DEV applicability: unchanged (`100.0%` hinted across all 6 quantitative tasks; `100.0%` auto on `DEV-CI-1`, `99.5%` auto on `DEV-CI-2`).
  - Pytest: `188 passed` (only the 2 known `/tmp` & C11 `.so` env failures unchanged, 0 new failures).
- **Decision**: **KEPT** — eliminates the largest Phase 1 failure (`21.27%` / `16.74%` -> `0.00%` / `0.00%`) using general vibrational spectroscopy physics.

---

### Experiment 2 — UV-Acrylate / Methacrylate Primary C=C Band (`uv_acrylate_cc_ratio`, `DEV-ACR-1`)
- **Hypothesis**: Shipped `uv_acrylate_cc_ratio` used the weak `810 cm^-1` `=CH2` wag (`795–825 / 1695–1765 cm^-1`) on arPLS-corrected spectra, which saturated to `0.0000` above ~50% conversion on methacrylates (`DEV-ACR-1` `|rho| = 0.9413`, `ErrRatio = 1.112`). Replacing the primary value with the published standard aliphatic `C=C` stretch (`1625–1655 cm^-1`, centered at `~1638 cm^-1` and clear of the `1605–1610 cm^-1` aromatic ring shoulder) normalized by the full ester carbonyl envelope (`1685–1765 cm^-1`, spanning both uncured conjugated and cured saturated `C=O` wings) on `raw_absorbance` with local linear tangent baseline will prevent saturation and baseline erosion.
- **Prediction**: `DEV-ACR-1` improves from `|rho| = 0.9413`, `ErrRatio = 1.112` to `|rho| >= 0.98`, `ErrRatio <= 1.00` (**PASS**), while keeping `r_810` in `interpretation`, supporting both `acrylate_1635_ref` and backward-compatible `acrylate_810_ref`, maintaining `0.00%` leaks and 0 new pytest failures.
- **Exact DEV Result (Before -> After)**:
  - `DEV-ACR-1` (Torino/ICGM Cardanol Methacrylate UV, 10 runs, 107 spectra):
    - Mean per-series `|rho|`: `0.9413` **-> `1.0000`** (10/10 runs `-1.0000`, matching Vitale baseline `1.0000`).
    - LOO-CV RMSE / MAE: `14.976 / 11.980 s` **-> `13.134 / 10.124 s`** (vs. baseline `13.473 / 10.401 s`, `Ratio = 1.112` **-> `0.975`** — **PASS**).
    - Leak Gates: unchanged `0/4582 (0.00%)` auto and `0/4582 (0.00%)` hinted (**PASS**).
  - Pytest: `188 passed` (only the 2 known `/tmp` & C11 `.so` env failures unchanged, 0 new failures).
- **Decision**: **KEPT** — textbook replacement of saturating `810 cm^-1` wag with standard `1625–1655 / 1685–1765 cm^-1` aliphatic `C=C / C=O` area ratio flips `DEV-ACR-1` to **PASS**.

---

### Experiment 3 — Flank-Anchored SAUB Carbonyl Oxidation Index (`carbonyl_oxidation_index`)
- **Hypothesis**:
  1. Shipped `carbonyl_oxidation_index` (`1685–1765 / 1435–1485 cm^-1` on arPLS-corrected `spec.corrected`) suffered from two distinct physical artifacts:
     - On UV-aged polyolefins (`DEV-CI-1` Latvia), the narrow `1685–1765 cm^-1` window truncated early/broad conjugated carbonyl, carboxylate, and lactone oxidation shoulders (`1580–1685` and `1765–1850 cm^-1`), producing early-aging inversions on `LLDPE` (`rho = +0.80`) and `PP2` (`rho = +0.40`, overall `|rho| = 0.8400` vs. SAUB baseline `0.9600`).
     - On heavily thermally oxidized LDPE (`DEV-CI-2` Poznań, 16–20 d at 90–100 °C), global arPLS baseline subtraction bowed upward into the wide `~250 cm^-1` carbonyl oxidation envelope, eroding late-stage carbonyl area (`LDPE-SBC-818_90C` dropped from `2.736` at 16 d to `2.567` at 20 d on `corrected`, vs. monotonic `2.950 -> 3.019` on raw absorbance) and inflating LOO-CV RMSE (`ErrRatio = 1.023`; `1.09–1.14` with arPLS SAUB).
  2. Computing the SAUB ratio (`1580–1850 cm^-1 / 1400–1500 cm^-1`, bridging Kuka 2024 `1550–1850` and Aniśko-Michalak 2025 `1600–1850`; shifting to `1660–1850 cm^-1` when an aromatic `1600 cm^-1` ring peak is present in styrenics) on **raw un-baselined absorbance** with a **flank-anchored linear trough baseline** (`15th percentile` over `±10 cm^-1` carbonyl flanks and `±8 cm^-1` `CH2` flanks, `_flank_baseline_area`) avoids both arPLS upward bowing under broad late-stage oxidation and single-pixel endpoint chord noise during induction periods, while leaving the `1685–1765 cm^-1` matrix-gating checks untouched.
- **Prediction**: Both `DEV-CI-1` (Latvia UV PE+PP) and `DEV-CI-2` (Poznań Thermal LDPE) will flip from `FAIL` to `PASS` (`|rho| >= 0.90` and `ErrRatio <= 1.00` on both labs), Open Specy `DEV_LABS` leak rates will stay `0.00%`, and pytest will remain `188 passed` (0 new failures).
- **Exact DEV Result (Before -> After)**:
  - `DEV-CI-1` (Latvia UV PE+PP, `z14591484`, N_c=20): `|rho| = 0.8400 -> 1.0000` (all 5 grades `HDPE`, `LDPE`, `LLDPE`, `PP1`, `PP2` = `+1.0000` vs. baseline `+0.9600`), `LOO-CV RMSE = 4257.497 -> 4733.468 h` (vs. baseline `5053.064 h`, `Ratio = 0.843 -> 0.937`) -> **FAIL -> PASS**.
  - `DEV-CI-2` (Poznań Thermal LDPE, `z18946029`, N_c=72): `|rho| = 0.9577 -> 0.9418` (`>= 0.90`), `LOO-CV RMSE = 2.753 -> 2.672 d` (vs. baseline `2.691 d`, `Ratio = 1.023 -> 0.993`) -> **FAIL -> PASS**.
  - Leak Gate `auto` & `hinted`: unchanged `0 / 4582 (0.00%)` (**PASS**).
  - Pytest: `188 passed` (2 known env failures unchanged, 0 new failures).
- **Decision**: **KEPT** — clean single spectroscopic SAUB standard passes both independent UV and thermal aging DEV labs simultaneously without regressing gating or unit tests.

---

### Experiment 4 — Diamond ATR Blind-Zone Guard for Silicone Si–H Cure (`silicone_sih_cure`)
- **Hypothesis**: Under `modality="diamond_atr"`, `opus_io.DIAMOND_ATR_MASK_RANGE = (1900.0, 2235.0)` masks the `2115–2210 cm^-1` Si–H stretch window inside `spec.valid_mask`. Because `_band_area` returned `(0.0, 0.0)` when fewer than 3 valid channels remained, hinted silicone spectra silently returned `value=0.0`, `status="CURED"`, and `diagnostic_code="GAUGE_SILICONE_CURED"` even for uncured hydrosilylation crosslinker (`PDMScopolymer`, true ratio `0.0965`). Explicitly checking `n_sih_valid = sum(valid & (2115 <= wn <= 2210)) < 5` and returning `applicable=False, value=None, status="NOT_APPLICABLE", diagnostic_code="GAUGE_SILICONE_SIH_MASKED"` eliminates silent false-CURED outputs while preserving transmission and Ge/ZnSe ATR behavior.
- **Prediction**: On `DEV-SIL-SANITY` (`z12667603`, N=3), `transmission` values stay identical (`0.0017`, `0.0965`, `0.0014`), while `diamond_atr` cleanly returns `None` (`NOT_APPLICABLE` / `GAUGE_SILICONE_SIH_MASKED`) instead of `0.0`; all other DEV gates and 188 pytest cases remain unchanged.
- **Exact DEV Result (Before -> After)**:
  - `DEV-SIL-SANITY` (`transmission`): `crosslinker=0.0017`, `PDMScopolymer=0.0965`, `CuredNetwork=0.0014` (unchanged).
  - `DEV-SIL-SANITY` (`diamond_atr`): `0.0 / 0.0 / 0.0` (false `"CURED"`) **-> `None / None / None`** (`applicable=False`, `status="NOT_APPLICABLE"`, `diagnostic_code="GAUGE_SILICONE_SIH_MASKED"`).
  - All other DEV benchmarks & leak gates (`0.00%` auto & hinted): unchanged.
  - Pytest: `188 passed` (2 known env failures unchanged, 0 new failures).
- **Decision**: **KEPT** — prevents a silent safety-critical false-CURED defect on diamond ATR silicone spectra.

---

### Experiment 5 — PE & PP Crystallinity Re-Evaluation (`crystallinity_pe`, `crystallinity_pp`) [DROPPED]
- **Hypothesis**:
  1. On `DEV-PE-Xc-1` (Latvia PE), shipped `crystallinity_pe` (raw shared-baseline unequal-width areas `(725.5–738)/(710–725.5)`) had `Raw RMSE = 22.390%` (`ErrRatio = 1.126`) vs. Zerbi peak-height baseline `19.880%`. Testing original Zerbi peak-height `H730/H720` (`726–735` and `728–734`), valley-split areas, equal-width areas, and 2-Lorentzian doublet deconvolution to check if any physically cleaner method improves across BOTH Latvia PE (`DEV-PE-Xc-1`) and Poznań LDPE (`DEV-PE-Xc-2`) without regressing unaged accuracy.
  2. On `DEV-PP-Xc-1` (Latvia PP, N_c=8), testing Luongo shared-baseline (`952–1018` through `960–1010 cm^-1`) peak heights `H998/H973` and areas vs. shipped separate-baseline `corr A998/A973` (`rho = -0.8333`, `LOO-CV RMSE = 3.994`, `ErrRatio = 0.942`).
- **Exact Diagnostic Results**:
  - `crystallinity_pe`:
    - Shipped raw shared-baseline area: Latvia `rho=-0.1469, Raw=22.39% (Rat=1.126)`, Poznań `rho=-0.4912, Raw=19.58% (Rat=0.664)`. Unaged Latvia ordering **correct** (`HDPE 36.92% > LLDPE 36.51% > LDPE 36.01%`); unaged Poznań `0d` MAE = **`4.1%`** (`-6.15%, +5.63%, -0.63%`).
    - Zerbi `corr H730/H720 (p25)`: Latvia `rho=-0.4476, Raw=19.80% (Rat=0.996)`, Poznań `rho=-0.4618, Raw=29.44% (Rat=0.998)` — **causes a `+9.86%` Raw RMSE regression on Poznań (`19.58% -> 29.44%`)**, doubles unaged Poznań `0d` MAE (`4.1% -> 8.4%`), **inverts** unaged Latvia grade order (`LDPE 48.1% > HDPE 43.5% > LLDPE 42.1%` due to broad amorphous wing bleed near `726 cm^-1`), and still fails `|rho| >= 0.90` on both labs due to surface ATR chemi-crystallization vs. bulk post-melt DSC physics.
    - 2-Lorentzian doublet deconvolution: Latvia `Raw=24.02% (Rat=1.208)` (height) / `33.09% (Rat=1.664)` (area); valley-split area: Latvia `Raw=26.08% (Rat=1.312)`.
  - `crystallinity_pp`:
    - Shared-baseline `H998/H973` LOO-CV RMSE ratio swings widely across `3 cm^-1` anchor shifts (`952–1018`: `1.263`, `955–1015`: `1.041`, `958–1012`: `0.950`, `960–1010`: `0.993`), whereas shipped separate-baseline `corr A998/A973` already achieves `LOO-CV RMSE = 3.994` vs. Luongo `4.241` (`Rat = 0.942`) and sits one adjacent rank swap from baseline (`-0.8333` vs. `-0.8571` on `n = 8`).
- **Decision**: **DROPPED** — reverted/unchanged in `src/spectra_axiom/quant_assay.py`. Neither change yields a robust cross-lab physical improvement; the remaining `DEV-PE-Xc-1`, `DEV-PE-Xc-2`, and `DEV-PP-Xc-1` `|rho| < 0.90` failures reflect genuine surface-ATR chemi-crystallization vs. bulk post-melt DSC physics (shared by the published Zerbi and Luongo baselines themselves).


---

## Independent Verification Audit (KIỂM TRA)

**Audited commit**: `1a1e1c37d2672ed302311bf49158e46831a15146` (`1a1e1c3`) on `side/gauges` (fresh clone from `https://github.com/togcoder/spectra-axiom.git` into `/tmp/side_gauges_verify`, zero shared local state)
**Base commit**: `bf0bc663089affc93adbd0f8fe27274cadee024c` (`origin/side/base`)
**Official KIỂM TRA Verdict**: **`chưa đạt`** (`not passed`)

> **Verdict summary**: Diff, lineage, frozen-harness, anti-cheat, SHA-256, pytest (0 regressions), and DEV reproduction audits are **ALL CLEAN / PASS**. However, on the **first-ever HELD-OUT run**, **`6 / 7` continuous quantitative tasks FAIL** and **BOTH held-out non-applicable leak gate modes (`auto` and `hinted`) FAIL** the `<= 2.0%` per-gauge ceiling:
> - `HO-CI-1a` (NIVA PE UV-B): `ErrRatio = 1.832` (needs `<= 1.00`; `|rho| = 0.9643 >= 0.90`)
> - `HO-CI-2a` (Augsburg PE vs UV days): `|rho| = 0.4985` (needs `>= 0.90`; `ErrRatio = 0.975 <= 1.00`)
> - `HO-CI-2b` (Augsburg PE vs Author CI): `|rho| = 0.7106` (needs `>= 0.90`) and `ErrRatio = 1.164` (needs `<= 1.00`)
> - `HO-PE-Xc-1` (NIST PE vs DSC): `|rho| = 0.2330` (needs `>= 0.90`) and `ErrRatio(Raw) = 1.787` (needs `<= 1.00`)
> - `HO-PE-Xc-2` (Pamukkale LDPE vs DSC): `|rho| = 0.1515` (needs `>= 0.90`; `ErrRatio(Raw) = 0.741 <= 1.00`)
> - `HO-PP-Xc-1` (FTPO PP/CF vs DSC): `|rho| = 0.0857` (needs `>= 0.90`; `ErrRatio = 0.990 <= 1.00`)
> - Held-out Leak Gate (`bench/unknowns.npz` + NIVA PLA, `N=126`, `auto` & `hinted`): `carbonyl_oxidation_index` = `6/126 (4.76%)` (needs `<= 2.0%`) and `hydroxyl_hydrolysis_index` = `4/92 (4.35%)` (needs `<= 2.0%`); overall `11/1352 (0.81%)`.
> - Passing held-out items: `HO-CI-1b` (NIVA PP UV-B: `|rho| = 1.0000`, `ErrRatio = 0.557`), `HO-ACR-1` (UMCS Lublin binary uncured vs cured directionality `6/6` formulations, continuous held-out `|rho|` unverified), and `DEV_LABS` Open Specy leak gate (`0/4582 = 0.00%` in both `auto` and `hinted` modes).

---

### A. Diff, Commit Order & Anti-Cheat Audit

| Audit Check | Command / Scope | Result |
|---|---|---|
| Clean branch base | `git merge-base origin/side/base HEAD` = `bf0bc663089affc93adbd0f8fe27274cadee024c` | **PASS** |
| Commit order (bench before code) | First commit `6ac2cf1` added ONLY `bench/side_gauges.py` + `bench/LOG_side_gauges.md` with baseline scores before any `src/spectra_axiom/quant_assay.py` edit (`6ac66dc`, `3c0348e`, `353d30a`, `aea5a6e`, `1a1e1c3`) | **PASS** |
| Frozen harness after baseline | `git diff 6ac2cf1..HEAD -- bench/side_gauges.py` is **EMPTY** | **PASS** |
| Locked arena untouched | `git diff origin/bench/locked-arena -- bench/arena.py bench/README.md bench/read_truth.json bench/unknowns.npz` is **EMPTY** | **PASS** |
| Owned files only | `git diff --stat origin/side/base..HEAD` modifies ONLY 4 files (`bench/LOG_side_gauges.md`, `bench/side_gauges.py`, `src/spectra_axiom/quant_assay.py`, `tests/test_side_gauges.py`); zero committed spectra; zero edits to `bench/LOG.md`, `v5_identify.py`, `golden_lot.py`, `opus_io.py` | **PASS** |
| Full `quant_assay.py` diff audit | All edits (`+216 / -36` lines) are general vibrational spectroscopy physics (flank-trough SAUB CI, `1625–1655 / 1685–1765` acrylate C=C/C=O, diamond ATR Si-H blind-zone refusal, aliphatic/mineral/ester/nitrile spectroscopic gating). Zero filename, array-length, stored-answer, or `unknowns.npz` material-name hardcoding (`unknowns.npz` `cls` contains only `''` and `'mineral'`) | **PASS** |
| Banned EXAM / KIT exclusion | Zero references to `Adamopoulou`, `Carvalho`, `HPU`, `MicroplastiX`, `NREL`, `PSLC`, `RRUFF`, `Sukumaran`, `SWGDRUG`, `Granek/Teague scipoly/plc`, `--split exam`, or `--split kit`. DEV leak pool strictly filters `m.lab.isin(arena.DEV_LABS) & (m.lab != arena.KIT_LAB)` | **PASS** |
| Real data & checksum integrity | Zero simulated spectra counted as benchmark results; every DEV and HELD-OUT file downloaded fresh into `/tmp/side_gauges_verify/bench/.cache/side_gauges/` and passed exact SHA-256 verification under open licenses (`CC-BY-4.0`, `CC0-1.0`, `NIST-Open`) | **PASS** |

---

### B. Verbatim `pytest` Suite Results (Fresh Clone)

Command:
```sh
cd /tmp/side_gauges_verify && PYTHONPATH=/tmp/side_gauges_verify/src python3 -m pytest -q
```

Verbatim summary:
```text
FAILED tests/test_security_and_i18n.py::test_native_bridge_excludes_tmp - AssertionError: Untrusted /tmp path found: /tmp/side_gauges_verify/src/spectra_axiom/libspectra_axiom_core.so
FAILED tests/test_v40_full_platform.py::test_v40_c11_abi_10400_exact_parity - AssertionError: Compiled libspectra_axiom_core.so must be available
2 failed, 193 passed in 106.03s (0:01:46)
```
- **Assessment**: **PASS (0 regressions)**. All 5 new tests in `tests/test_side_gauges.py` passed (`188 -> 193` passed); the 2 failures are strictly the known pre-existing environment conditions (fresh clone under `/tmp` and uncompiled C11 `.so`).

---

### C. Verbatim DEV Reproduction Check (`1a1e1c3`, Fresh Downloads)

Command (`rdata` installed in sandbox per `bench/README.md`):
```sh
cd /tmp/side_gauges_verify && PYTHONPATH=/tmp/side_gauges_verify/src python3 -u bench/side_gauges.py --split dev --show-errors
```

Verbatim summary table:
```text
Task                                             | N_c |  App% | |rho|_Ax | |rho|_BL | ErrRat | Gate
------------------------------------------------------------------------------------------------------
DEV-CI-1: Latvia UV PE+PP (z14591484)            |  20 | 100.0 |   1.0000 |   0.9600 |  0.937 | PASS
DEV-CI-2: Poznan Thermal LDPE (z18946029)        |  72 | 100.0 |   0.9418 |   0.9550 |  0.993 | PASS
DEV-PE-Xc-1: Latvia PE vs DSC (z14591484)        |  12 | 100.0 |   0.1469 |   0.4056 |  1.126 | FAIL
DEV-PE-Xc-2: Poznan LDPE vs DSC (z18946029)      |  64 | 100.0 |   0.4912 |   0.4597 |  0.664 | FAIL
DEV-PP-Xc-1: Latvia PP vs DSC (z14591484)        |   8 | 100.0 |   0.8333 |   0.8571 |  0.942 | FAIL
DEV-ACR-1: Torino/ICGM Cardanol Methacrylate UV  | 107 | 100.0 |   1.0000 |   1.0000 |  0.975 | PASS
Leak Gate [auto (material_family='')]        | 4582 checks | leaks=0 (0.00%) | PASS
Leak Gate [hinted (true group)      ]        | 4582 checks | leaks=0 (0.00%) | PASS
```
- `DEV-SIL-SANITY` (`z12667603`, N=3): `transmission` = `crosslinker 0.0017`, `PDMScopolymer 0.0965`, `CuredNetwork 0.0014`; `diamond_atr` = `None / None / None`.
- **Assessment**: **EXACT MATCH (zero discrepancy)** against THỢ's logged Phase 2 numbers across every DEV metric.

---

### D. Verbatim HELD-OUT Results (First-Ever Execution on `1a1e1c3`)

Command:
```sh
cd /tmp/side_gauges_verify && PYTHONPATH=/tmp/side_gauges_verify/src python3 -u bench/side_gauges.py --split heldout --show-errors
```

#### D.1 HELD-OUT Quantitative & Leak Summary Table

| Task | Gauge | N_spec / N_cond | App% (Hint / Auto) | `|rho|` Axiom (signed) | `|rho|` Baseline (signed) | Error (Axiom vs. Baseline) | ErrRatio | Gate (`|rho| >= 0.90`, `ErrRatio <= 1.00`) |
|---|---|---:|---:|---:|---:|---|---:|---|
| `HO-CI-1a`: NIVA PE UV-B (`z7920327`) | `carbonyl_oxidation_index` | 16 / 7 | 100.0 / 100.0 | `0.9643` (`+0.9643`) | `1.0000` (`+1.0000`) | LOO RMSE `142.123` vs `77.586 h` | `1.832` | **FAIL** (`ErrRatio=1.832 > 1.00`) |
| `HO-CI-1b`: NIVA PP UV-B (`z7920327`) | `carbonyl_oxidation_index` | 16 / 7 | 100.0 / 100.0 | `1.0000` (`+1.0000`) | `0.8571` (`+0.8571`) | LOO RMSE `99.312` vs `178.332 h` | `0.557` | **PASS** |
| `HO-CI-2a`: Augsburg PE vs UV days (`z14417456`) | `carbonyl_oxidation_index` | 231 / 80 | 100.0 / 100.0 | `0.4985` (`+0.4985`) | `0.4273` (`+0.3727`) | LOO RMSE `21.906` vs `22.472 d` | `0.975` | **FAIL** (`|rho|=0.4985 < 0.90`) |
| `HO-CI-2b`: Augsburg PE vs Author CI (`z14417456`) | `carbonyl_oxidation_index` | 468 / 160 | 100.0 / 100.0 | `0.7106` (`+0.7106`) | `0.8235` (`+0.8235`) | LOO RMSE `0.096` vs `0.082` | `1.164` | **FAIL** (`|rho|=0.7106 < 0.90`, `ErrRatio=1.164 > 1.00`) |
| `HO-PE-Xc-1`: NIST PE vs DSC 60–90% (`mds2-3035`) | `crystallinity_pe` | 16 / 16 | 100.0 / 0.0 | `0.2330` (`+0.2330`) | `0.1490` (`+0.1490`) | Raw RMSE `16.613%` vs `9.297%` (LOO `10.499%` vs `10.036%`, `1.046`) | `1.787` | **FAIL** (`|rho|=0.2330 < 0.90`, `ErrRatio=1.787 > 1.00`) |
| `HO-PE-Xc-2`: Pamukkale LDPE vs DSC (`z25221613`) | `crystallinity_pe` | 31 / 10 | 96.8 / 0.0 | `0.1515` (`+0.1515`) | `0.3212` (`+0.3212`) | Raw RMSE `32.699%` vs `44.156%` (LOO `5.777%` vs `5.900%`, `0.979`) | `0.741` | **FAIL** (`|rho|=0.1515 < 0.90`) |
| `HO-PP-Xc-1`: FTPO PP/CF vs DSC (`z17533338`) | `crystallinity_pp` | 6 / 6 | 100.0 / 0.0 | `0.0857` (`+0.0857`) | `0.0857` (`+0.0857`) | LOO RMSE `0.894%` vs `0.903%` | `0.990` | **FAIL** (`|rho|=0.0857 < 0.90`) |
| `HO-ACR-1`: UMCS Lublin Uncured vs Cured (`z14723415`) | `uv_acrylate_cc_ratio` | 92 / 6 forms | 100.0 (hint) | Binary `6/6` cured < uncured | Binary `6/6` cured < uncured | DC matches `A1638/1725` within `0.4–5.5%` | N/A | **PASS (binary)** *(continuous held-out `|rho|` unverified)* |
| HELD-OUT Leak Gate (`auto`, `material_family=''`) | All 11 gauges (`unknowns.npz` 92 + NIVA PLA 34) | 126 / 1,352 checks | — | — | — | Overall `11/1352 (0.81%)`; max gauge `CI = 6/126 (4.76%)`, `HI = 4/92 (4.35%)`, `PU NCO = 1/126 (0.79%)` | — | **FAIL** (`CI 4.76% > 2.0%`, `HI 4.35% > 2.0%`) |
| HELD-OUT Leak Gate (`hinted`, true group) | All 11 gauges (`unknowns.npz` 92 + NIVA PLA 34) | 126 / 1,352 checks | — | — | — | Overall `11/1352 (0.81%)`; max gauge `CI = 6/126 (4.76%)`, `HI = 4/92 (4.35%)`, `PU NCO = 1/126 (0.79%)`; NIVA PLA `0/34` leaks | — | **FAIL** (`CI 4.76% > 2.0%`, `HI 4.35% > 2.0%`) |

#### D.2 Verbatim HELD-OUT Raw Output Excerpts (Full Per-Task Diagnostics)

```text
--- [HO-CI-1a: NIVA PE UV-B (z7920327)] gauge=carbonyl_oxidation_index | baseline=SAUB A(1550-1850)/A(1400-1500) ---
  N_spectra=16 | N_conditions=7 | applicable(hint)=100.0% | applicable(auto)=100.0%
  Condition Spearman rho:       Axiom=+0.9643 (|rho|=0.9643) | Baseline=+1.0000 (|rho|=1.0000)
  Per-spectrum Spearman rho:    Axiom=+0.9072 | Baseline=+0.9310
  LOO-CV RMSE / MAE (cal):      Axiom=142.123 / 108.306 | Baseline=77.586 / 61.874 | Ratio(LOO)=1.832
  GATE: FAIL (chua dat: RMSE_ratio=1.832 > 1.00)

--- [HO-CI-1b: NIVA PP UV-B (z7920327)] gauge=carbonyl_oxidation_index | baseline=SAUB A(1550-1850)/A(1400-1500) ---
  N_spectra=16 | N_conditions=7 | applicable(hint)=100.0% | applicable(auto)=100.0%
  Condition Spearman rho:       Axiom=+1.0000 (|rho|=1.0000) | Baseline=+0.8571 (|rho|=0.8571)
  Per-spectrum Spearman rho:    Axiom=+0.9607 | Baseline=+0.9429
  LOO-CV RMSE / MAE (cal):      Axiom=99.312 / 74.388 | Baseline=178.332 / 157.048 | Ratio(LOO)=0.557
  GATE: PASS (|rho|=1.0000 >= 0.90, RMSE_ratio=0.557 <= 1.00)

--- [HO-CI-2a: Augsburg PE vs UV_days (z14417456)] gauge=carbonyl_oxidation_index | baseline=SAUB A(1550-1850)/A(1400-1500) ---
  N_spectra=231 | N_conditions=80 | applicable(hint)=100.0% | applicable(auto)=100.0%
  Mean per-series Spearman rho: Axiom=+0.4985 (|rho|=0.4985) | Baseline=+0.3727 (|rho|=0.4273)
  Pooled cond Spearman rho:     Axiom=+0.2476 | Baseline=+0.1511 | Per-spec rho: Axiom=+0.2227, Baseline=+0.1326
  LOO-CV RMSE / MAE (cal):      Axiom=21.906 / 17.401 | Baseline=22.472 / 17.847 | Ratio(LOO)=0.975
  GATE: FAIL (chua dat: |rho|=0.4985 < 0.90)

--- [HO-CI-2b: Augsburg PE vs Author CI (z14417456)] gauge=carbonyl_oxidation_index | baseline=SAUB A(1550-1850)/A(1400-1500) ---
  N_spectra=468 | N_conditions=160 | applicable(hint)=100.0% | applicable(auto)=100.0%
  Mean per-series Spearman rho: Axiom=+0.7106 (|rho|=0.7106) | Baseline=+0.8235 (|rho|=0.8235)
  Pooled cond Spearman rho:     Axiom=+0.1459 | Baseline=+0.2964 | Per-spec rho: Axiom=+0.1841, Baseline=+0.3436
  LOO-CV RMSE / MAE (cal):      Axiom=0.096 / 0.079 | Baseline=0.082 / 0.067 | Ratio(LOO)=1.164
  GATE: FAIL (chua dat: |rho|=0.7106 < 0.90, RMSE_ratio=1.164 > 1.00)

--- [HO-PE-Xc-1: NIST PE vs DSC 60-90% (mds2-3035)] gauge=crystallinity_pe | baseline=Zerbi I730/I720 (%) ---
  N_spectra=16 | N_conditions=16 | applicable(hint)=100.0% | applicable(auto)=0.0%
  Condition Spearman rho:       Axiom=+0.2330 (|rho|=0.2330) | Baseline=+0.1490 (|rho|=0.1490)
  Per-spectrum Spearman rho:    Axiom=+0.2330 | Baseline=+0.1490
  Raw RMSE / MAE (phys units):  Axiom=16.613 / 13.913 | Baseline=9.297 / 6.282 | Ratio(Raw)=1.787
  LOO-CV RMSE / MAE (cal):      Axiom=10.499 / 7.348 | Baseline=10.036 / 7.140 | Ratio(LOO)=1.046
  GATE: FAIL (chua dat: |rho|=0.2330 < 0.90, RMSE_ratio=1.787 > 1.00)

--- [HO-PE-Xc-2: Pamukkale LDPE vs DSC (z25221613)] gauge=crystallinity_pe | baseline=Zerbi I730/I720 (%) ---
  N_spectra=31 | N_conditions=10 | applicable(hint)=96.8% | applicable(auto)=0.0%
  Condition Spearman rho:       Axiom=+0.1515 (|rho|=0.1515) | Baseline=+0.3212 (|rho|=0.3212)
  Per-spectrum Spearman rho:    Axiom=+0.0160 | Baseline=+0.2170
  Raw RMSE / MAE (phys units):  Axiom=32.699 / 31.719 | Baseline=44.156 / 43.633 | Ratio(Raw)=0.741
  LOO-CV RMSE / MAE (cal):      Axiom=5.777 / 5.104 | Baseline=5.900 / 5.099 | Ratio(LOO)=0.979
  GATE: FAIL (chua dat: |rho|=0.1515 < 0.90)

--- [HO-PP-Xc-1: FTPO PP/CF vs DSC (z17533338)] gauge=crystallinity_pp | baseline=Luongo A998/A973 ---
  N_spectra=6 | N_conditions=6 | applicable(hint)=100.0% | applicable(auto)=0.0%
  Condition Spearman rho:       Axiom=+0.0857 (|rho|=0.0857) | Baseline=+0.0857 (|rho|=0.0857)
  Per-spectrum Spearman rho:    Axiom=+0.0857 | Baseline=+0.0857
  LOO-CV RMSE / MAE (cal):      Axiom=0.894 / 0.784 | Baseline=0.903 / 0.778 | Ratio(LOO)=0.990
  GATE: FAIL (chua dat: |rho|=0.0857 < 0.90)

--- [HO-ACR-1: UMCS Lublin 7 Formulations Uncured vs Cured (z14723415, N=92)] ---
  BMEP                       | uncured->cured Axiom=0.0750->0.0356 (DC= 52.5%, OK) | A1638/1725=0.0990->0.0474 (DC= 52.1%) | A813/1725=0.2599->0.1713
  BMEP1-HEA2                 | uncured->cured Axiom=0.0522->0.0033 (DC= 93.6%, OK) | A1638/1725=0.0572->0.0039 (DC= 93.2%) | A813/1725=0.2360->0.0533
  BMEP1-HEA6                 | uncured->cured Axiom=0.0501->0.0017 (DC= 96.7%, OK) | A1638/1725=0.0496->0.0018 (DC= 96.3%) | A813/1725=0.2654->0.0209
  BMEP1-HPA2                 | uncured->cured Axiom=0.0457->0.0075 (DC= 83.7%, OK) | A1638/1725=0.0504->0.0087 (DC= 82.7%) | A813/1725=0.2712->0.0528
  BMEP1-HPA6                 | uncured->cured Axiom=0.0430->0.0035 (DC= 91.8%, OK) | A1638/1725=0.0432->0.0038 (DC= 91.1%) | A813/1725=0.2772->0.0546
  TMPTA1-HEA5                | uncured->cured Axiom=0.0338->0.0078 (DC= 77.0%, OK) | A1638/1725=0.0311->0.0089 (DC= 71.5%) | A813/1725=0.2657->0.0377
  Directionality pass (cured < uncured): Axiom=6/6 | Baseline A1638/1725=6/6

=== NON-APPLICABLE LEAK GATE: HELD-OUT unknowns.npz (92) + NIVA PLA (34) (N=126 spectra) ===
  Mode: auto (material_family='') | Overall: 11/1352 (0.81%) | GATE: FAIL (chua dat, max/overall > 2.0%)
    carbonyl_oxidation_index    :    6 /  126 ( 4.76%)  <-- LEAK
      ex: unknowns:ATR:Copal_Hymenaea courbaril_Madagascar -> 2.477
      ex: unknowns:ATR:Lanolin_Thermo Scientific -> 1.711
      ex: unknowns:ATR:Pine tar_Spain -> 2.431
    hydroxyl_hydrolysis_index   :    4 /   92 ( 4.35%)  <-- LEAK
      ex: unknowns:ATR:Lanolin_Thermo Scientific -> 0.005
      ex: unknowns:Trans:Lanolin_Thermo Scientific -> 0.012
      ex: unknowns:Trans:Pine tar_Spain -> 0.393
    epoxy_oxirane_ratio         :    0 /  126 ( 0.00%)
    pu_residual_nco             :    1 /  126 ( 0.79%)
      ex: unknowns:Acetaminophen.5 -> 0.019
    silicone_sih_cure           :    0 /  126 ( 0.00%)
    uv_acrylate_cc_ratio        :    0 /  126 ( 0.00%)
    crystallinity_pe            :    0 /  126 ( 0.00%)
    crystallinity_pp            :    0 /  126 ( 0.00%)
    crystallinity_pet           :    0 /  126 ( 0.00%)
    crystallinity_pa            :    0 /  126 ( 0.00%)
    crystallinity_ptfe          :    0 /  126 ( 0.00%)
  Mode: hinted (true group) | Overall: 11/1352 (0.81%) | GATE: FAIL (chua dat, max/overall > 2.0%)
    carbonyl_oxidation_index    :    6 /  126 ( 4.76%)  <-- LEAK
      ex: unknowns:ATR:Copal_Hymenaea courbaril_Madagascar -> 2.477
      ex: unknowns:ATR:Lanolin_Thermo Scientific -> 1.711
      ex: unknowns:ATR:Pine tar_Spain -> 2.431
    hydroxyl_hydrolysis_index   :    4 /   92 ( 4.35%)  <-- LEAK
      ex: unknowns:ATR:Lanolin_Thermo Scientific -> 0.005
      ex: unknowns:Trans:Lanolin_Thermo Scientific -> 0.012
      ex: unknowns:Trans:Pine tar_Spain -> 0.393
    epoxy_oxirane_ratio         :    0 /  126 ( 0.00%)
    pu_residual_nco             :    1 /  126 ( 0.79%)
      ex: unknowns:Acetaminophen.5 -> 0.019
    silicone_sih_cure           :    0 /  126 ( 0.00%)
    uv_acrylate_cc_ratio        :    0 /  126 ( 0.00%)
    crystallinity_pe            :    0 /  126 ( 0.00%)
    crystallinity_pp            :    0 /  126 ( 0.00%)
    crystallinity_pet           :    0 /  126 ( 0.00%)
    crystallinity_pa            :    0 /  126 ( 0.00%)
    crystallinity_ptfe          :    0 /  126 ( 0.00%)
```

---

### E. Per-Gauge Final Audit Status & Honest Limitations

| Gauge | DEV Status | HELD-OUT Status | Audit Notes |
|---|---|---|---|
| `carbonyl_oxidation_index` | **PASS** (`2/2`: Latvia `1.0000`/`0.937`, Poznań `0.9418`/`0.993`) | **FAIL** (`1/4` tasks pass; NIVA PP PASS `1.0000`/`0.557`; NIVA PE FAIL `ErrRatio=1.832`; Augsburg UV days FAIL `|rho|=0.4985`; Augsburg Author CI FAIL `|rho|=0.7106`, `ErrRatio=1.164`; Leak `6/126 = 4.76% > 2.0%`) | `HO-CI-2a` UV-stabilized films also fail SAUB baseline (`|rho|=0.4273`), but Axiom trails SAUB on `HO-CI-1a` (`1.832x` RMSE) and `HO-CI-2b` (`1.164x` RMSE) and leaks on natural resins/waxes (`Copal`, `Lanolin`, `Pine tar`) in `unknowns.npz`. |
| `uv_acrylate_cc_ratio` | **PASS** (`DEV-ACR-1`: `|rho|=1.0000`, `ErrRatio=0.975`) | **PASS (binary `6/6`) / Partial** (`0.00%` leaks; continuous held-out `|rho|` unverified) | Strong match to `A1638/1725` baseline across all 6 paired UMCS Lublin OPUS formulations; continuous held-out DSC/time truth unavailable due to proprietary `.ngb-sd7` DSC files. |
| `crystallinity_pe` | **FAIL** (`0/2`: Latvia `|rho|=0.1469`, `ErrRat=1.126`; Poznań `|rho|=0.4912`, `ErrRat=0.664`) | **FAIL** (`0/2`: NIST `|rho|=0.2330`, `ErrRat=1.787`; Pamukkale `|rho|=0.1515`, `ErrRat=0.741`; `0.00%` leaks) | Both Axiom and published Zerbi `I730/I720` baseline fail `|rho| >= 0.90` on all 4 labs (surface ATR chemi-crystallization on aged PE, selective deuteration CD2 perturbation in NIST `mds2-3035`, filler overlap in Pamukkale LDPE composites). On NIST, Axiom raw RMSE (`16.61%`) is `1.787x` worse than plain Zerbi (`9.30%`). |
| `crystallinity_pp` | **FAIL** (`0/1`: Latvia `|rho|=0.8333`, `ErrRat=0.942`) | **FAIL** (`0/1`: FTPO `|rho|=0.0857`, `ErrRat=0.990`; `0.00%` leaks) | Both Axiom and published Luongo `A998/A973` fail `|rho| >= 0.90` (FTPO spans only `22.74%–24.06%` DSC `X_c` across 6 filled/vitrimer formulations). |
| `hydroxyl_hydrolysis_index` | Leak **PASS** (`0/221 = 0.00%`); **chưa kiểm chứng** (no quantitative aging truth) | Leak **FAIL** (`4/92 = 4.35% > 2.0%` on `unknowns.npz` waxes/resins); **chưa kiểm chứng** (no quantitative truth) | Auto-mode leaks on `Lanolin` and `Pine tar` in `bench/unknowns.npz`. |
| `silicone_sih_cure` | Sanity only (`z12667603`, N=3; diamond ATR blind-zone refusal verified); **chưa kiểm chứng** | **chưa kiểm chứng (not validated)**; `0.00%` leaks | Properly marked `chưa kiểm chứng` with searched repositories listed in Section 6. |
| `epoxy_oxirane_ratio`, `pu_residual_nco`, `crystallinity_pet`, `crystallinity_pa`, `crystallinity_ptfe` | **chưa kiểm chứng (not validated)**; `0.00%` DEV leaks | **chưa kiểm chứng (not validated)**; `0.00%` leaks (`pu_residual_nco` `1/126 = 0.79% <= 2.0%`) | Properly marked `chưa kiểm chứng` with 18+ searched repositories and blocked leads documented in Section 6. |

---

### F. Official KIỂM TRA Verdict

**`chưa đạt`** (`not passed`):
- **Now**: `1 / 7` continuous held-out quantitative tasks pass (`HO-CI-1b` NIVA PP UV-B); `6 / 7` fail (`HO-CI-1a` `ErrRatio=1.832`, `HO-CI-2a` `|rho|=0.4985`, `HO-CI-2b` `|rho|=0.7106 & ErrRatio=1.164`, `HO-PE-Xc-1` `|rho|=0.2330 & ErrRatio=1.787`, `HO-PE-Xc-2` `|rho|=0.1515`, `HO-PP-Xc-1` `|rho|=0.0857`); `HO-ACR-1` passes binary directionality (`6/6`) without continuous held-out truth; held-out non-applicable leak gate fails per-gauge threshold in both `auto` and `hinted` modes (`carbonyl_oxidation_index` `4.76%`, `hydroxyl_hydrolysis_index` `4.35%`; overall `0.81%`).
- **Needs**: `|Spearman rho| >= 0.90` AND `ErrRatio <= 1.00` on held-out quantitative tasks, AND `<= 2.0%` non-applicable leaks overall and per gauge on held-out (`bench/unknowns.npz` + cross-matrix controls).
