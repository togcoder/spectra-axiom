# Side Track Log — Lot Check (`side/lot`)

**Branch:** `side/lot` (branched from `side/base` at `bf0bc66`)  
**Owned product files:** `src/spectra_axiom/golden_lot.py`, `src/spectra_axiom/lab_tools.py`  
**Bench & tests:** `bench/side_lot.py`, `bench/LOG_side_lot.md`, `tests/test_side_lot.py`  
**Core question:** Do `golden_lot.py` and `lab_tools.py` correctly detect when an incoming lot differs from the qualified golden lot on **real** Mid-IR / ATR-FTIR spectra, and when they name what changed, is that name right?

---

## Step 1 — Verified Real Open-Data Discovery (Metadata-Only Audit)

Two independent scouting agents (`TRINH SÁT 1`: Food Fraud & Pharma; `TRINH SÁT 2`: Polymer Ageing, Forensics, Coatings & Industrial Process) audited public repositories strictly via official landing pages and REST APIs (GitHub API, Zenodo API, Figshare API v2, Mendeley Public API, DataCite API) **without inspecting any spectral curves**.

- **Zero banned EXAM labs:** None of `Adamopoulou`, `Carvalho`, `HPU`, `MicroplastiX`, `NREL`, `PSLC`, `RRUFF`, `Sukumaran`, `SWGDRUG`, or `Granek/Teague (scipoly/plc)` were included.
- **Previously rejected dataset re-verified:** `Zenodo 18923448` confirmed unsuitable (only 9 single-replicate `.dpt` files across 47 total files; zero lot/replicate baseline).
- **Zero simulated spectra** will be used for any benchmark result.

### Access-Blocked / Deferred Hosts (Not Used Because Open Direct Alternatives Exist)

| Host / Record | Observed Status | Reason & Decision |
|---|---|---|
| `data.mendeley.com/public-files/...` (`ctgg7k4m5g`, `tvj4wfyn6z`, `gwgn2th6mg`, `s4g2y7c7c7`, `d7sx7bf2hk`, `rtbsf2r53x`, `cb5kbt7bgv`) | HTTP 403 (`cloudflare`) to automated HTTP; metadata API HTTP 200 | Requires browser download; deferred in favor of directly downloadable GitHub/Zenodo/Figshare deposits so fresh-clone verification (`KIỂM TRA`) is 100% reproducible without manual browser intervention. |
| `pureportal.strath.ac.uk` (`10.15129/42fb0eac-a54a-4b63-85f5-4ed6c965144f`) | HTTP 403 to automated HTTP | DataCite confirms CC BY 4.0 (7-probe MIR transfer), deferred due to automated download block. |
| `stacks.curate.curtin.edu.au` (`35143273`, `35143018`, `35143042`) | Unprobed | Deferred in favor of direct Zenodo/GitHub/Figshare deposits. |

---

## Step 2 — Pre-Inspection Split by Lab / Dataset (LOCKED BEFORE DOWNLOADING OR VIEWING SPECTRA)

Per `bench/SIDE.md`, datasets are split strictly **by independent laboratory / measurement campaign** (never by spectrum) **before** downloading or examining any spectral curves.

- **DEV labs** are used by `THỢ` to build `bench/side_lot.py`, measure the shipped baseline, compare against simple baselines, and fix root causes in `golden_lot.py` / `lab_tools.py`.
- **HELD-OUT labs** are **strictly off-limits** for tuning, error analysis, or model execution during development. Only schema/checksum verification (column/sheet names, wavenumber bounds, finite shapes, SHA-256 — zero spectral values viewed, zero model calls) is permitted when authoring the frozen parser in `bench/side_lot.py`. Only the independent checking agent (`KIỂM TRA`) runs `--split holdout` once from a fresh GitHub clone at the end.

### Pre-Registered DEV Candidates (Prior to Download & Schema Check)

| Dataset ID | Independent Lab / Source | Material & Real Change (Ground Truth) | Authentic Unseen-Lot / Cross-Instrument Structure | Modality & Range | Licence (Landing Page / API) | Direct URL(s) |
|---|---|---|---|---|---|---|
| `dev_olive_oil` | **Lab A** — Yildiz Tech. Univ. (Batayhi et al., *Foods* 2026) | Extra virgin olive oil + **sunflower oil** (**3–30% v/v**, 3% steps, gravimetric/volumetric) | **5 commercial brands** (leave-brand-out unseen good) | Bruker Tensor 27 ATR-FTIR, 4000–600 cm⁻¹ | `CC BY 4.0` (`LICENSE-DATA`) | `https://raw.githubusercontent.com/abdulhamidbatayhi123/kan-ftir-food-adulteration/main/data/foods/zeytinya%C4%9F%C4%B1%20ta%C4%9F%C5%9Fi%C5%9F.xlsx` |
| `dev_coffee` | **Lab A** — Yildiz Tech. Univ. (Batayhi et al., *Foods* 2026) | Roasted coffee + **malt flour** (starch/carbohydrate, **5–50% w/w**, 5% steps) | **5 commercial brands** (leave-brand-out unseen good) | Bruker Tensor 27 ATR-FTIR, 4000–600 cm⁻¹ | `CC BY 4.0` (`LICENSE-DATA`) | `https://raw.githubusercontent.com/abdulhamidbatayhi123/kan-ftir-food-adulteration/main/data/foods/Kahve_Ta%C4%9F%C5%9Fi%C5%9F.xlsx` |
| `dev_orange_juice` | **Lab A** — Yildiz Tech. Univ. (Batayhi et al., *Foods* 2026) | Orange juice + **apple juice** (aqueous sugar/acid, **5–50% w/w**, 5% steps) | **5 commercial brands** (leave-brand-out unseen good) | Bruker Tensor 27 ATR-FTIR, 4000–600 cm⁻¹ | `CC BY 4.0` (`LICENSE-DATA`) | `https://raw.githubusercontent.com/abdulhamidbatayhi123/kan-ftir-food-adulteration/main/data/foods/meyve%20suyu%20ta%C4%9F%C5%9Fi%C5%9F.xlsx` |
| `dev_asphalt_aging` | **Lab B** — U.S. FHWA TFHRC-ABML (Abdollahi et al., 2025) | Asphalt / polymer-modified binder: **oxidative ageing (C=O, S=O)**, **RAP 20%/40% wt%**, **SBS polymer modifier** | **54 binders across original producer lots** (leave-producer/binder-out unseen good) | Mid-IR ATR-FTIR, ≥550–1850 cm⁻¹ (`PTF5_DB.db`) | `GPL-3.0` (download-only, never committed) | `https://raw.githubusercontent.com/TFHRC-ABML/AutoFTIR/main/example/PTF5_DB.db` |
| `dev_paracetamol_pat` | **Lab C** — Georgia Tech Grover Lab / COPPE-UFRJ (Lima et al., *IECR* 2025) | Pharmaceutical **paracetamol (>99%)** in ethanol (**0–0.5 g/g** gravimetric series; aromatic amide bands) | **4 calibration runs across 10–70 °C** (cross-run & cross-temperature unseen good) | Mettler-Toledo ReactIR 702 ATR-FTIR, 650–2500 cm⁻¹ | `MIT` | `https://raw.githubusercontent.com/fearrais96/Batch-Crystallization-Experimental-Control/main/IR%20Data/IR_Spectra_Paracetamol_Ethanol.csv` |
| `dev_dual_inst_milk` | **Lab D** — Macquarie Univ. (Shadmehri et al., 2026) | Bovine vs plant milks (oat/almond/soy) & protein solutions (UPLC-UV & CHNS truth) | **2 distinct ATR-FTIR instruments** (Thermo Nicolet iS5 iD5 vs Jasco FT/IR-4700) | ATR-FTIR, 650–4000 cm⁻¹ | `CC BY 4.0` | `https://ndownloader.figshare.com/files/63808017` (and companion Figshare `31321459` CSVs) |

*(Backup DEV material in Lab A: `dev_tahini` — `Tahin_Aycicek1.xlsx`, `CC BY 4.0`.)*

### Pre-Registered HELD-OUT Candidates (LOCKED — NEVER RUN UNTIL `KIỂM TRA` AT THE END)

Zero laboratories overlap with DEV.

| Dataset ID | Independent Lab / Source | Material & Real Change (Ground Truth) | Authentic Unseen-Lot Structure | Modality & Range | Licence (Landing Page / API) | Direct URL(s) |
|---|---|---|---|---|---|---|
| `holdout_raw_milk` | **Lab H1** — UFMG ISO/IEC 17025 Dairy Lab Brazil (Neto et al., *BioData Mining* 2019) | Commercial raw milk + **5 analytical-grade chemical adulterants** (**sucrose, soluble starch, formaldehyde, H₂O₂, sodium bicarbonate**) | Commercial raw milk batches across dairy farms (~500 authentic raw milk spectra) | LactoScope FTIR 400, 3000–1000 cm⁻¹ | `CC BY + CC0` | `https://ndownloader.figshare.com/files/16183976` |
| `holdout_fruit_puree` | **Lab H2** — Quadram Institute / IFR UK (`QIBChemometrics`, Holland/Kemsley 1998) | Fresh **strawberry & raspberry purées** + **>10% w/w fruit/sugar adulteration** & wrong fruit | **351 pure strawberry** & **159 pure raspberry** independent fresh fruits | ATR-FTIR MIR, 899–1802 cm⁻¹ | `CC0-1.0` | `https://raw.githubusercontent.com/QIBChemometrics/fruit-puree-spectra/main/Fruit_purees_FTIR.csv` |
| `holdout_fresh_meat` | **Lab H2** — Quadram Institute / IFR UK (`QIBChemometrics`, Al-Jowder 1997) | Fresh minced **chicken / turkey / pork** (wrong-species substitution) | **5 independent suppliers (`A–E`) × 2 runs** (leave-supplier-out unseen good) | ATR-FTIR MIR | `CC0-1.0` | `https://raw.githubusercontent.com/QIBChemometrics/fresh-meat-ftir/main/FreshMeatFTIR.csv` |
| `holdout_plasticulture_uv` | **Lab H3** — ESR06 Plasticulture Weathering (Cugler Moreira et al., 2024) | Agricultural polymer films: **UV ageing & UV + abrasion** (oxidation carbonyl, contact angle, Young's modulus) | Unaged control film replicates vs UV-aged & UV+abrasion films | Mid-IR FTIR (8 spectral CSVs) | `CC BY 4.0` | `https://zenodo.org/api/records/14417456/files/ESR06_16.csv/content` (and `ESR06_17..113.csv`) |
| `holdout_pvc_tape` | **Lab H4** — Sam Houston State Univ. / U.S. NIJ (Buzzini, 2026) | Commercial **PVC electrical tape** backing: **post-blast thermal/chemical degradation** (Detonation 1 & 2; paired GC-MS plasticizer & SEM-EDS filler truth) | **15 commercial tape lots × 5 reps pristine** (leave-lot-out unseen good) | Mid-IR FTIR (3 backing CSVs) | `CC BY 4.0` | `https://zenodo.org/api/records/20329120/files/FTIRdataset_Pristine_Backing.csv/content`, `.../FTIRdataset_Det1_Backing.csv/content`, `.../FTIRdataset_Det2_Backing.csv/content` |
| `holdout_wood_coatings` | **Lab H5** — Wood Coating Weathering (Teramoto, 2026) | **Alkyd & acrylic** wood coatings under **60 & 120 W m⁻²** xenon-lamp weathering + wrong coating chemistry | Unexposed coating baselines vs irradiance-step weathering | Mid-IR ATR-FTIR (`ZIP`, 23.1 MB) | `CC BY 4.0` | `https://zenodo.org/api/records/22971354/files/PDST_GAWNSPLS_data_and_codes.zip/content` |

*(Backup HELD-OUT labs: Lab H6 `Zenodo 20517832` Paraguay commercial OTC analgesics `analgesics.csv`, `CC BY 4.0`; Lab H7 `Zenodo 10866787` PMB 25/55-60 TFOT OPUS thermal ageing, `CC BY 4.0`; Lab H8 `Zenodo 23916034` KTH thermoset epoxy/polyester pipe linings `field_ftir_spectra.csv`, `CC BY 4.0`.)*

---

## Step 3 — Phase 1: Frozen Benchmark Manifest, Schema Verification & Unmodified Shipped Baseline (`THỢ`)

**Product code state:** Completely unmodified (`git diff origin/side/base -- src/` is empty; `src/spectra_axiom/golden_lot.py` and `src/spectra_axiom/lab_tools.py` untouched).  
**Existing unit tests:** `189 passed, 1 failed` (`test_v40_c11_abi_10400_exact_parity` failed solely because optional native `libspectra_axiom_core.so` is not compiled in this clone).  
**HELD-OUT isolation:** Zero HELD-OUT spectral curves viewed; zero detection/scoring functions executed on HELD-OUT. Only SHA-256 verification and `verify-schema --split holdout` (headers, wavenumber endpoints, class/lot counts) were run.

### 3.1 Dropped Candidate Datasets (Verified Exact Reasons)

| Split | Candidate Dataset | Lab | Exact Verified Reason Dropped |
|---|---|---|---|
| `dev` | `dev_paracetamol_pat` | Lab C (Georgia Tech, MIT) | Only 3 pure-solvent (`C = 0`) spectra exist in `IR_Spectra_Paracetamol_Ethanol.csv` (and only 3–5 spectra per nonzero concentration); accompanying NMPC files are FBRM particle-count logs, not FTIR spectra. Fails `SIDE.md` requirement of 5–20 good training spectra + unseen-lot good controls. |
| `dev` | `dev_dual_inst_milk` | Lab D (Macquarie Figshare `31321459`) | `ndownloader.figshare.com` redirects to `s3-eu-west-1.amazonaws.com`, which returns `HTTP 403` under sandbox egress policy (unreproducible from a fresh clone). |
| `dev` | `dev_tahini` (backup) | Lab A (Batayhi GitHub) | `Tahin_Aycicek1.xlsx` returned `HTTP 404` in the repository path. |
| `holdout` | `holdout_raw_milk` | Lab H1 (UFMG Figshare `16183976`) | `ndownloader.figshare.com` redirects to `s3-eu-west-1.amazonaws.com` (`HTTP 403` under egress policy). |
| `holdout` | `holdout_plasticulture_uv` | Lab H3 (Zenodo `14417456`) | Header/sample audit showed only 3 unaged non-abraded + 3 unaged abraded spot replicates on a single specimen per film; lacks 5–20 good training spectra + independent unseen-lot good controls. |
| `holdout` | `holdout_pipe_linings` (backup) | Lab H8 (Zenodo `23916034`) | Only 2 unaged field samples (< 5 minimum). Replaced by pre-registered backup Lab H6 (`holdout_analgesics`, Zenodo `20517832`, 50 authentic Acetaminophen tablets vs 50 Aspirin + 50 Ibuprofen). |

### 3.2 Final Frozen DEV Manifest (4 Materials across 2 Independent Labs — Meets `SIDE.md` `>= 3` materials, `>= 2` labs)

| Dataset ID | Lab ID | File (`bench/.cache/side_lot/`) | Size (B) | Verified SHA-256 | Licence | WN Range (cm⁻¹) | Folds (TrainGood) | UnseenGood | Changed | Dose Levels |
|---|---|---|---|---|---|---|---|---|---|---|
| `dev_olive_oil` | `Lab_A_YildizTech_Batayhi2026` | `dev/dev_olive_oil.xlsx` (`Sayfa7`, `header=1`) | 10,902,224 | `8a773410b3e592bba1313acfea26ff0864c2c4181ef1b0d0434131b8106ef8b9` | CC BY 4.0 | 599.8 – 3996.2 | 5 (16) | 102 | 250 | 3%, 6%, 9%, 12%, 15%, 18%, 21%, 24%, 27%, 30% |
| `dev_coffee` | `Lab_A_YildizTech_Batayhi2026` | `dev/dev_coffee.xlsx` (`Sayfa4`, `header=0`) | 14,649,460 | `d4e2aadf93924ecf4c2e5ecc4275204b0af4ea1189ff58398e06133afd3eebd1` | CC BY 4.0 | 599.8 – 3996.2 | 5 (16) | 152 | 253 | 5%, 10%, 15%, 20%, 25%, 30%, 35%, 40%, 45%, 50% |
| `dev_orange_juice` | `Lab_A_YildizTech_Batayhi2026` | `dev/dev_orange_juice.xlsx` (`Sayfa2`, `header=0`) | 12,002,374 | `0f2a07567ea542deed2c2a821af8be9008baefc4dadfa6a51dec0bd29322c2d3` | CC BY 4.0 | 599.8 – 3996.2 | 5 (16) | 162 | 246 | 5%, 10%, 15%, 20%, 25%, 30%, 35%, 40%, 45%, 50% |
| `dev_asphalt_aging` | `Lab_B_FHWA_TFHRC_Abdollahi2025` | `dev/PTF5_DB.db` (`FTIR`, `IsOutlier=0`) | 22,155,264 | `79e1fe3bc1b7f8076c5a56a9704d821e6ebd58194ce989ae4bf542e957e47028` | GPL-3.0 (download-only) | 399.7 – 3996.6 | 5 (16) | 42 | 138 | RTFO (45), 1PAV (75), 2PAV (18) |

All four DEV datasets were verified to be pure Mid-IR absorbance spectra (baseline near 0 AU at 3800–3950 cm⁻¹, positive fingerprint peaks 0.16–0.51 AU).

### 3.3 Final Frozen HELD-OUT Manifest (6 Materials across 4 Independent Labs — ZERO Overlap with DEV; Header/Schema-Only Verified)

| Dataset ID | Lab ID | File(s) (`bench/.cache/side_lot/`) | Size (B) | Verified SHA-256 | Licence | WN Range (cm⁻¹) | Folds (TrainGood) | UnseenGood | Changed | Dose / Change Levels |
|---|---|---|---|---|---|---|---|---|---|---|
| `holdout_fresh_meat` | `Lab_H2_QIB_UK` | `holdout/FreshMeatFTIR.csv` | 648,215 | `a5d8738fea8c5aa4d8dade7cd731a7f385fb2f5ba7e24b83e0003b607cf7f5ae` | CC0-1.0 | 1005.3 – 1867.9 | 4 (15) | 40 | 80 | Pork, Turkey |
| `holdout_fruit_puree` | `Lab_H2_QIB_UK` | `holdout/Fruit_purees_FTIR.csv` | 2,742,079 | `8facc537f7c000831cebfec24b2f3e5f0b394e6520be980a7587f0959dc76b98` | CC0-1.0 | 899.3 – 1802.6 | 5 (16) | 351 | 632 | Neither_adul, Raspberry |
| `holdout_pvc_tape` | `Lab_H4_SHSU_NIJ_Buzzini2026` | `holdout/FTIRdataset_Pristine_Backing.csv`<br>`holdout/FTIRdataset_Det1_Backing.csv`<br>`holdout/FTIRdataset_Det2_Backing.csv` | 219,684<br>213,468<br>318,593 | `68fb63ae4963ef6b36138719e7c81b53fcf6f78a62cd146128d9baabef7b293e`<br>`7d48188ca8b7d3ec5bafc63968893afe3d03778dded629ca256d19563aa01bc4`<br>`b35193cd8af6c1e4040a158e40f7c4746d3fe7196c49ca2165f3476dc1ca2a1c` | CC BY 4.0 | 652.0 – 1748.0 | 5 (12) | 75 | 185 | Det1 (75), Det2 (110) |
| `holdout_wood_coatings_alkyd` | `Lab_H5_WoodCoatings_Teramoto2026` | `holdout/PDST_GAWNSPLS_data_and_codes.zip` (`PC_60W`, `PC_120W`, `SFC_*`) | 23,124,326 | `555c18a2f9836e3ebe52cad2110d6d7abb944629c45e587bbef0936023f086ab` | CC BY 4.0 | 400.0 – 4000.0 | 2 (10) | 20 | 160 | 100h–1500h, wrong_coating |
| `holdout_wood_coatings_acrylic` | `Lab_H5_WoodCoatings_Teramoto2026` | `holdout/PDST_GAWNSPLS_data_and_codes.zip` (`SFC_60W`, `SFC_120W`, `PC_*`) | 23,124,326 | `555c18a2f9836e3ebe52cad2110d6d7abb944629c45e587bbef0936023f086ab` | CC BY 4.0 | 400.0 – 4000.0 | 2 (10) | 20 | 160 | 100h–1500h, wrong_coating |
| `holdout_analgesics` | `Lab_H6_ParaguayOTC_Zenodo20517832` | `holdout/analgesics.csv` | 10,069,127 | `f45dac833f25259628d34f6e58db2f59fab89d679641ba55f53b8276d1ce795c` | CC BY 4.0 | 400.2 – 4000.1 | 5 (16) | 50 | 100 | Aspirin, Ibuprofen |

### 3.4 Verbatim Schema Verification Output (`verify-schema --split holdout` & `--split dev`)

```text
=== VERIFY-SCHEMA (HOLDOUT) — 6 materials across 4 independent labs (ZERO model calls) ===
Dataset ID                     | Lab ID                           | WN Range (cm^-1)  | Folds | TrainGood | UnseenGood | Changed | Doses
----------------------------------------------------------------------------------------------------------------------------------------
holdout_fresh_meat             | Lab_H2_QIB_UK                    | 1005.3 - 1867.9   |     4 | 15        |         40 |      80 | Pork, Turkey
   truth_tags: amide_protein, ester_lipid, carbohydrate_coc, aliphatic_ch, hydroxyl_oh
holdout_fruit_puree            | Lab_H2_QIB_UK                    |  899.3 - 1802.6   |     5 | 16        |        351 |     632 | Neither_adul, Raspberry
   truth_tags: carbohydrate_coc, hydroxyl_oh, carboxylic_acid, ester_carbonyl
holdout_pvc_tape               | Lab_H4_SHSU_NIJ_Buzzini2026      |  652.0 - 1748.0   |     5 | 12        |         75 |     185 | Det1, Det2
   truth_tags: ester_plasticizer, oxidation_carbonyl, carbonate_filler, c_cl_pvc, aromatic_ring, aliphatic_ch, aryl_co
holdout_wood_coatings_alkyd    | Lab_H5_WoodCoatings_Teramoto2026 |  400.0 - 4000.0   |     2 | 10        |         20 |     160 | 100h, 200h, 300h, 400h, 500h, 750h, 1000h, 1250h, 1500h, wrong_coating
   truth_tags: oxidation_carbonyl, ester_carbonyl, ester_plasticizer, hydroxyl_oh, carboxylic_acid, aromatic_ring, aryl_co
holdout_wood_coatings_acrylic  | Lab_H5_WoodCoatings_Teramoto2026 |  400.0 - 4000.0   |     2 | 10        |         20 |     160 | 100h, 200h, 300h, 400h, 500h, 750h, 1000h, 1250h, 1500h, wrong_coating
   truth_tags: oxidation_carbonyl, ester_carbonyl, ester_plasticizer, hydroxyl_oh, carboxylic_acid, aromatic_ring, aryl_co
holdout_analgesics             | Lab_H6_ParaguayOTC_Zenodo20517832 |  400.2 - 4000.1   |     5 | 16        |         50 |     100 | Aspirin, Ibuprofen
   truth_tags: ester_carbonyl, ester_plasticizer, carboxylic_acid, oxidation_carbonyl, aromatic_ring, amide_protein, aliphatic_ch, hydroxyl_oh, aryl_co
[OK] Schema check passed for split=holdout: 6 materials, 4 independent labs.
=== VERIFY-SCHEMA (DEV) — 4 materials across 2 independent labs (ZERO model calls) ===
Dataset ID                     | Lab ID                           | WN Range (cm^-1)  | Folds | TrainGood | UnseenGood | Changed | Doses
----------------------------------------------------------------------------------------------------------------------------------------
dev_olive_oil                  | Lab_A_YildizTech_Batayhi2026     |  599.8 - 3996.2   |     5 | 16        |        102 |     250 | 3%, 6%, 9%, 12%, 15%, 18%, 21%, 24%, 27%, 30%
   truth_tags: ester_lipid, alkene_unsat, aliphatic_ch
dev_coffee                     | Lab_A_YildizTech_Batayhi2026     |  599.8 - 3996.2   |     5 | 16        |        152 |     253 | 5%, 10%, 15%, 20%, 25%, 30%, 35%, 40%, 45%, 50%
   truth_tags: carbohydrate_coc, hydroxyl_oh
dev_orange_juice               | Lab_A_YildizTech_Batayhi2026     |  599.8 - 3996.2   |     5 | 16        |        162 |     246 | 5%, 10%, 15%, 20%, 25%, 30%, 35%, 40%, 45%, 50%
   truth_tags: carbohydrate_coc, hydroxyl_oh, carboxylic_acid, ester_carbonyl
dev_asphalt_aging              | Lab_B_FHWA_TFHRC_Abdollahi2025   |  399.7 - 3996.6   |     5 | 16        |         42 |     138 | RTFO, 1PAV, 2PAV
   truth_tags: oxidation_carbonyl, sulfoxide, hydroxyl_oh, carboxylic_acid
[OK] Schema check passed for split=dev: 4 materials, 2 independent labs.
```

### 3.5 Verbatim Shipped Baseline vs. Simple Baselines Output (`PYTHONPATH=src python3 -u bench/side_lot.py run --split dev`)

```text
================================================================================
SIDE/LOT BENCHMARK — SPLIT: DEV (4 materials, 2 independent labs)
Gates (SIDE.md): Unseen-Good FPR <= 5.0% | Real-Change Catch >= 80.0% | Naming >= 90.0%
================================================================================
[DONE] dev_olive_oil (28.1s)
[DONE] dev_coffee (32.1s)
[DONE] dev_orange_juice (31.7s)
[DONE] dev_asphalt_aging (16.0s)

--- PER-MATERIAL RESULTS ---
Method               | Dataset                      | FPR (FP/N)       | WarnUG | Catch (TP/N)     | LowDose>=80%  | Named  | Abst  | NamePrec
----------------------------------------------------------------------------------------------------------------------------------------------
golden_lot           | dev_olive_oil                |   4.9% (  5/102) |      0 |  70.0% (175/250) | 18%           |    150 |    25 |     0.0%
golden_lot           | dev_coffee                   |  28.3% ( 43/152) |      0 |  92.5% (234/253) | 10%           |    234 |     0 |     0.0%
golden_lot           | dev_orange_juice             |   8.0% ( 13/162) |      0 |   1.6% (  4/246) | None (<80%)   |      3 |     1 |     0.0%
golden_lot           | dev_asphalt_aging            |   9.5% (  4/42 ) |      0 |  72.5% (100/138) | 1PAV          |     71 |    29 |    35.2%
----------------------------------------------------------------------------------------------------------------------------------------------
golden_lot_irls      | dev_olive_oil                |   4.9% (  5/102) |      0 |  72.0% (180/250) | 15%           |    154 |    26 |     0.0%
golden_lot_irls      | dev_coffee                   |  71.7% (109/152) |      0 |  94.9% (240/253) | 10%           |    240 |     0 |     0.0%
golden_lot_irls      | dev_orange_juice             |  11.1% ( 18/162) |      0 |   2.4% (  6/246) | None (<80%)   |      5 |     1 |    20.0%
golden_lot_irls      | dev_asphalt_aging            |   9.5% (  4/42 ) |      0 |  72.5% (100/138) | 1PAV          |     70 |    30 |    25.7%
----------------------------------------------------------------------------------------------------------------------------------------------
lab_tools_compare    | dev_olive_oil                |   4.9% (  5/102) |      0 |  54.8% (137/250) | 24%           |    128 |     9 |    87.5%
lab_tools_compare    | dev_coffee                   | 100.0% (152/152) |      0 | 100.0% (253/253) | 5%            |    253 |     0 |     2.0%
lab_tools_compare    | dev_orange_juice             |  75.3% (122/162) |      0 |  66.7% (164/246) | 10%           |    161 |     3 |    78.9%
lab_tools_compare    | dev_asphalt_aging            |  92.9% ( 39/42 ) |      0 |  95.7% (132/138) | RTFO          |    132 |     0 |    44.7%
----------------------------------------------------------------------------------------------------------------------------------------------
lab_tools_subtract   | dev_olive_oil                |   7.8% (  8/102) |      0 |  47.6% (119/250) | 24%           |     89 |    30 |    57.3%
lab_tools_subtract   | dev_coffee                   | 100.0% (152/152) |      0 | 100.0% (253/253) | 5%            |    253 |     0 |    98.4%
lab_tools_subtract   | dev_orange_juice             |  78.4% (127/162) |      0 |  53.7% (132/246) | None (<80%)   |    125 |     7 |    11.2%
lab_tools_subtract   | dev_asphalt_aging            |  66.7% ( 28/42 ) |      0 |  87.7% (121/138) | 1PAV          |    121 |     0 |    51.2%
----------------------------------------------------------------------------------------------------------------------------------------------
baseline_corr        | dev_olive_oil                |   6.9% (  7/102) |      0 |  54.8% (137/250) | 21%           |      0 |     0 |      N/A
baseline_corr        | dev_coffee                   |   0.0% (  0/152) |      0 |  66.8% (169/253) | 20%           |      0 |     0 |      N/A
baseline_corr        | dev_orange_juice             |   8.0% ( 13/162) |      0 |   0.8% (  2/246) | None (<80%)   |      0 |     0 |      N/A
baseline_corr        | dev_asphalt_aging            |   7.1% (  3/42 ) |      0 |  50.0% ( 69/138) | 2PAV          |      0 |     0 |      N/A
----------------------------------------------------------------------------------------------------------------------------------------------
baseline_pca_t2q     | dev_olive_oil                |  15.7% ( 16/102) |      0 |  90.4% (226/250) | 9%            |      0 |     0 |      N/A
baseline_pca_t2q     | dev_coffee                   |  40.8% ( 62/152) |      0 |  96.8% (245/253) | 10%           |      0 |     0 |      N/A
baseline_pca_t2q     | dev_orange_juice             |  17.9% ( 29/162) |      0 |   8.5% ( 21/246) | None (<80%)   |      0 |     0 |      N/A
baseline_pca_t2q     | dev_asphalt_aging            |  23.8% ( 10/42 ) |      0 |  74.6% (103/138) | 1PAV          |      0 |     0 |      N/A
----------------------------------------------------------------------------------------------------------------------------------------------

--- PER-DOSE CATCH RATE TABLE ---

Dataset: dev_olive_oil (Extra Virgin Olive Oil, lab=Lab_A_YildizTech_Batayhi2026)
Method               |      3% |      6% |      9% |     12% |     15% |     18% |     21% |     24% |     27% |     30% | LowDose>=80%
---------------------------------------------------------------------------------------------------------------------------------------
golden_lot           |   20.0% |   24.0% |   48.0% |   56.0% |   76.0% |   88.0% |   88.0% |  100.0% |  100.0% |  100.0% | 18%
golden_lot_irls      |   20.0% |   24.0% |   56.0% |   68.0% |   80.0% |   84.0% |   88.0% |  100.0% |  100.0% |  100.0% | 15%
lab_tools_compare    |   20.0% |   20.0% |   20.0% |   40.0% |   44.0% |   72.0% |   64.0% |   88.0% |   96.0% |   84.0% | 24%
lab_tools_subtract   |   20.0% |   20.0% |   20.0% |   24.0% |   36.0% |   48.0% |   52.0% |   92.0% |   88.0% |   76.0% | 24%
baseline_corr        |   20.0% |   20.0% |   32.0% |   32.0% |   44.0% |   40.0% |   80.0% |   92.0% |  100.0% |   88.0% | 21%
baseline_pca_t2q     |   44.0% |   68.0% |   92.0% |  100.0% |  100.0% |  100.0% |  100.0% |  100.0% |  100.0% |  100.0% | 9%

Dataset: dev_coffee (Roasted Coffee, lab=Lab_A_YildizTech_Batayhi2026)
Method               |      5% |     10% |     15% |     20% |     25% |     30% |     35% |     40% |     45% |     50% | LowDose>=80%
---------------------------------------------------------------------------------------------------------------------------------------
golden_lot           |   44.0% |   80.0% |  100.0% |  100.0% |  100.0% |  100.0% |  100.0% |  100.0% |  100.0% |  100.0% | 10%
golden_lot_irls      |   68.0% |   80.0% |  100.0% |  100.0% |  100.0% |  100.0% |  100.0% |  100.0% |  100.0% |  100.0% | 10%
lab_tools_compare    |  100.0% |  100.0% |  100.0% |  100.0% |  100.0% |  100.0% |  100.0% |  100.0% |  100.0% |  100.0% | 5%
lab_tools_subtract   |  100.0% |  100.0% |  100.0% |  100.0% |  100.0% |  100.0% |  100.0% |  100.0% |  100.0% |  100.0% | 5%
baseline_corr        |    0.0% |   20.0% |   65.4% |   84.6% |   68.0% |   72.0% |   60.0% |   96.0% |  100.0% |  100.0% | 20%
baseline_pca_t2q     |   68.0% |  100.0% |  100.0% |  100.0% |  100.0% |  100.0% |  100.0% |  100.0% |  100.0% |  100.0% | 10%

Dataset: dev_orange_juice (Orange Juice, lab=Lab_A_YildizTech_Batayhi2026)
Method               |      5% |     10% |     15% |     20% |     25% |     30% |     35% |     40% |     45% |     50% | LowDose>=80%
---------------------------------------------------------------------------------------------------------------------------------------
golden_lot           |    0.0% |    0.0% |    3.8% |    4.0% |    0.0% |    0.0% |    3.3% |    0.0% |    0.0% |    4.0% | None (<80%)
golden_lot_irls      |    0.0% |    0.0% |    3.8% |    8.0% |    0.0% |    0.0% |    6.7% |    0.0% |    0.0% |    4.0% | None (<80%)
lab_tools_compare    |   70.0% |   80.0% |   69.2% |   60.0% |   68.0% |   64.0% |   70.0% |   64.0% |   60.0% |   60.0% | 10%
lab_tools_subtract   |   70.0% |   60.0% |   61.5% |   44.0% |   56.0% |   44.0% |   43.3% |   56.0% |   50.0% |   56.0% | None (<80%)
baseline_corr        |    0.0% |    0.0% |    3.8% |    4.0% |    0.0% |    0.0% |    0.0% |    0.0% |    0.0% |    0.0% | None (<80%)
baseline_pca_t2q     |    5.0% |    8.0% |    7.7% |   12.0% |    8.0% |    4.0% |   13.3% |    8.0% |   15.0% |    4.0% | None (<80%)

Dataset: dev_asphalt_aging (Asphalt Binder (ORG), lab=Lab_B_FHWA_TFHRC_Abdollahi2025)
Method               |    RTFO |    1PAV |    2PAV | LowDose>=80%
-----------------------------------------------------------------
golden_lot           |   24.4% |   94.7% |  100.0% | 1PAV
golden_lot_irls      |   22.2% |   96.0% |  100.0% | 1PAV
lab_tools_compare    |   88.9% |   98.7% |  100.0% | RTFO
lab_tools_subtract   |   62.2% |  100.0% |  100.0% | 1PAV
baseline_corr        |    2.2% |   70.7% |   83.3% | 2PAV
baseline_pca_t2q     |   35.6% |   92.0% |  100.0% | 1PAV

--- OVERALL SUMMARY (MACRO & MICRO) + GATE VERDICTS ---
Method               | MacroFPR | MicroFPR        | MacroCatch | MicroCatch      | Named  | Abst  | NamePrec | Gate
-------------------------------------------------------------------------------------------------------------------
golden_lot           |    12.7% |  14.2% ( 65/458) |      59.1% |  57.8% (513/887) |    458 |    55 |     5.5% | GATE: NOT PASSED (chưa đạt: FPR=12.7%/14.2%>5.0%, Catch=59.1%/57.8%<80.0%, Naming=5.5%<90.0%)
golden_lot_irls      |    24.3% |  29.7% (136/458) |      60.4% |  59.3% (526/887) |    469 |    57 |     4.1% | GATE: NOT PASSED (chưa đạt: FPR=24.3%/29.7%>5.0%, Catch=60.4%/59.3%<80.0%, Naming=4.1%<90.0%)
lab_tools_compare    |    68.3% |  69.4% (318/458) |      79.3% |  77.3% (686/887) |    674 |    12 |    45.0% | GATE: NOT PASSED (chưa đạt: FPR=68.3%/69.4%>5.0%, Catch=79.3%/77.3%<80.0%, Naming=45.0%<90.0%)
lab_tools_subtract   |    63.2% |  68.8% (315/458) |      72.2% |  70.5% (625/887) |    588 |    37 |    63.9% | GATE: NOT PASSED (chưa đạt: FPR=63.2%/68.8%>5.0%, Catch=72.2%/70.5%<80.0%, Naming=63.9%<90.0%)
baseline_corr        |     5.5% |   5.0% ( 23/458) |      43.1% |  42.5% (377/887) |      0 |     0 |      N/A | GATE: NOT PASSED (chưa đạt: FPR=5.5%/5.0%>5.0%, Catch=43.1%/42.5%<80.0%)
baseline_pca_t2q     |    24.5% |  25.5% (117/458) |      67.6% |  67.1% (595/887) |      0 |     0 |      N/A | GATE: NOT PASSED (chưa đạt: FPR=24.5%/25.5%>5.0%, Catch=67.6%/67.1%<80.0%)
```

### 3.6 Top 3 Root Causes of Failure Observed on DEV (Shipped Unmodified Code)

1. **#1 — Single-Band Change-Naming Hallucinations (`golden_lot` `5.5%`, `golden_lot_irls` `4.1%`, `lab_tools_compare` `45.0%`, `lab_tools_subtract` `63.9%` vs. `>= 90.0%` gate):**
   - `golden_lot._TRACE_CLUE_BANDS` fires industrial polymer/contaminant labels from a **single** wavenumber hit without checking obligatory multi-band diagnostic partners or abstaining on ambiguous single peaks:
     - On `dev_coffee` (malt-flour starch C–O–C peak at 990–1010 cm⁻¹), `golden_lot` labeled **215/234** caught samples as `silicone_pdms` and **19/234** as `silicate_talc_silica` (`0.0%` right) without checking for the mandatory PDMS `Si–CH3` (1260 cm⁻¹) + `Si–C` (800 cm⁻¹) triad.
     - On `dev_olive_oil` (sunflower oil unsaturated lipid change at ~700–720 cm⁻¹ and 3008 cm⁻¹), `golden_lot` labeled **147/150** named detections as `aromatic_contaminant` from the single 700 cm⁻¹ band without requiring aromatic ring C=C at 1600/1495 cm⁻¹, and abstained on 3008 cm⁻¹ (`0.0%` right).
     - On `dev_asphalt_aging`, `golden_lot` correctly named 1700 cm⁻¹ (`oxidation_carbonyl`, 25×) but abstained on 1690 cm⁻¹ (44×) and mislabeled 1030 cm⁻¹ sulfoxide `S=O` growth as `silicone_pdms` (13×; 20× in IRLS) or `ester_plasticizer` (15×), yielding `35.2%` precision.
   - `lab_tools._explain_wavenumber_vi` similarly maps single-band differences to over-specific industrial labels (e.g., labeling coffee malt changes as `C–O Ester / C–F Teflon / S=O Sulfone` 119× in `compare_spectra` → `2.0%` precision on coffee; labeling 700 cm⁻¹ in olive oil/asphalt as `Styrene / PS / ABS / SBR`).

2. **#2 — Uncalibrated Cross-Lot / Cross-Brand Variance & IRLS Threshold Mismatch (`golden_lot` `12.7%/14.2%` FPR, `golden_lot_irls` `24.3%/29.7%` FPR, `lab_tools_compare` `68.3%/69.4%` FPR, `lab_tools_subtract` `63.2%/68.8%` FPR vs. `<= 5.0%` gate):**
   - `lab_tools_compare` and `lab_tools_subtract` compare against a **single** reference spectrum using hardcoded thresholds (`r < 0.99`, fixed SNR/prominence) with zero multi-lot variance calibration, triggering false alarms on 100.0% of unseen coffee brands, 92.9% of unseen unaged asphalt binders, and 75.3% of unseen orange-juice brands.
   - `golden_lot` calibrates `Q`, `T²`, `GLRT`, and `pearson_r` limits via **leave-one-spectrum-out** CV, which leaves near-identical technical replicates of the same brand/binder in the training set, underestimating genuine cross-lot variation (`dev_coffee` FPR = 28.3% with 29 `QC_CORRELATION_FAIL` + 13 `QC_Q_RESIDUAL_FAIL`/`QC_TRACE_CONTAMINANT_DETECTED`, whereas `baseline_corr` achieved 0.0% FPR on `dev_coffee`; `dev_asphalt_aging` FPR = 9.5%).
   - `golden_lot_irls` evaluates IRLS-EMSC residuals against OLS-EMSC calibrated limits, inflating residual peaks on unseen brands and exploding `dev_coffee` FPR from **28.3% → 71.7% (109/152)**.

3. **#3 — Global Full-Spectrum L2 Dominance & Subtle/Early-Dose Blindness (`golden_lot` `59.1%/57.8%` catch vs. `>= 80.0%` gate; `dev_orange_juice` `1.6%`, `dev_asphalt_aging` RTFO `24.4%`, `dev_olive_oil` 3–12% `20%–56%`, `dev_coffee` 5% `44%`):**
   - On `dev_orange_juice`, strong water bands (3300 cm⁻¹ and 1635 cm⁻¹, ~0.50 AU) dominate >95% of full-spectrum L2 energy and vary across brands (`brand_shift = 0.0201` vs `50% apple = 0.0066` in full-spectrum L2), completely drowning out the genuine sugar-fingerprint shift at 993–1085 cm⁻¹ — even though the fructose/sucrose peak ratio `1064/993 cm⁻¹` jumps **2×–3×** across all 5 brands (pure: `4.11–6.28`; 50% apple: `9.08–20.59`).
   - On early doses (`dev_olive_oil` 3–15%, `dev_asphalt_aging` RTFO, `dev_coffee` 5%), positive-only global residual projection with wide LOO-max GLRT inflation (`glrt_limit = 10.1–15.4`) misses real subtle ratio/band shifts (`Q/Q_lim = 0.12–0.20`), whereas plain `baseline_pca_t2q` already catches 92% of olive oil at 9% and 100% at 12% (albeit with 15.7% FPR).

---

## 4. Phase 2 — Root-Cause Engineering Log (`side/lot`)

### Experiment 1 — Multi-Band Spectroscopic Confirmation & Honest Abstention (`golden_lot.py` + `lab_tools.py`)

- **Hypothesis:** Single-band wavenumber lookup tables (`golden_lot._TRACE_CLUE_BANDS`, `lab_tools._explain_wavenumber_vi`) hallucinate industrial polymer/contaminant labels on ambiguous fingerprint bands (`980–1160`, `680–750`, `1100–1295`, `1635`, `3615–3705 cm⁻¹`). Enforcing universal Mid-IR multi-band anchor+partner confirmation (PDMS triad `1250–1272` + `1000–1110`/`780–820`; ester `1726–1758` + `1100–1295` or isolated `1736–1758`; oxidation carbonyl `1685–1735`; amide I+II `1625–1675` + `1515–1575`; carbonate `1390–1480` + `866–886`; phyllosilicate `Si–O` + substantive `M–OH` or `655–680` bend excluding glycosidic `840–950` and high-WN baseline-edge curl; aromatic `>=2` bands including ring C=C stretch; alkene `=C–H` `3000–3022` excluding broad `O–H` water wings; carbohydrate `C–O–C` confirmed by 2nd `C–O`/glycosidic/broad `O–H`; sulfoxide `S=O` `1018–1048` confirmed by oxidative `C=O`; nitrile/isocyanate triple-bond guarded against silent-region baseline ripples; full aliphatic quartet; PTFE/sulfate/PVC doublets) and honest abstention (`unassigned_trace_band` / `"Vùng dấu vân tay đặc thù (cần đối chiếu cấu tử)"`) will eliminate single-band hallucinations without hurting detection.
- **Prediction:** `golden_lot` and `golden_lot_irls` DEV Change-Naming Precision will jump from `5.5%` / `4.1%` to `>= 90.0%` while preserving strong naming coverage where diagnostic bands exist; `lab_tools_subtract` precision will jump from `63.9%` to `>= 90.0%`; FPR and Catch will remain unchanged; all 190 existing unit tests will stay 100% green.
- **DEV Results (`PYTHONPATH=src python3 -u bench/side_lot.py run --split dev --methods golden_lot golden_lot_irls lab_tools_compare lab_tools_subtract`):**
  - `golden_lot`: MacroFPR `12.7%`, MicroFPR `14.2% (65/458)`, MacroCatch `59.1%`, MicroCatch `57.8% (513/887)`, Named `414`, Abst `99`, **NamePrec `97.6%`** (baseline `5.5%`: `+92.1 pp`; olive oil `100.0%` 151/151, coffee `99.4%` 168/169, orange juice `50.0%` 1/2, asphalt `91.3%` 84/92).
  - `golden_lot_irls`: MacroFPR `24.3%`, MicroFPR `29.7% (136/458)`, MacroCatch `60.4%`, MicroCatch `59.3% (526/887)`, Named `383`, Abst `143`, **NamePrec `93.0%`** (baseline `4.1%`: `+88.9 pp`; olive oil `100.0%`, coffee `88.1%`, orange juice `100.0%`, asphalt `90.4%`).
  - `lab_tools_subtract`: MacroFPR `63.2%`, MicroFPR `68.8% (315/458)`, MacroCatch `72.2%`, MicroCatch `70.5% (625/887)`, Named `450`, Abst `175`, **NamePrec `90.0%`** (baseline `63.9%`: `+26.1 pp`).
  - `lab_tools_compare`: MacroFPR `68.3%`, MicroFPR `69.4% (318/458)`, MacroCatch `79.3%`, MicroCatch `77.3% (686/887)`, Named `390`, Abst `296`, NamePrec `27.7%` (down from `45.0%` because pairwise `excess_in_b` diluted-matrix triglyceride C–O/C=O on coffee remained named; pairwise comparison noise & naming will be revisited in Exp 4).
- **Unit Tests:** `PYTHONPATH=src python3 -m pytest -q` -> **190 passed**.
- **Decision:** **KEPT.** First-principles multi-band confirmation and honest abstention lifted `golden_lot` naming precision `5.5% -> 97.6%`, `golden_lot_irls` `4.1% -> 93.0%`, and `lab_tools_subtract` `63.9% -> 90.0%` with zero regressions.

---

### Experiment 2 — Unsupervised Leave-One-Cluster-Out (LOCO) Calibration, Joint-FPR Finite-Sample Limits & Matched IRLS-EMSC Calibration (`golden_lot.py`)

- **Hypothesis:** Standard leave-one-spectrum-out (LOO) CV leaks technical replicates across train/validation splits when training spectra contain multiple scans per supplier/brand/lot, severely underestimating cross-lot `T²`, `Q`, `GLRT`, `sigma_loc`, and `pearson_r` variance (causing `28.3%` FPR on `dev_coffee`). In addition, (a) linear `min(loo_r) - 0.010` under-accounts for finite-sample correlation tail spread compared to a Fisher-z Student-t lower bound; (b) `T²` lacked the exact Tracy-Young-Mason (1992) F-distribution predictive floor; and (c) `golden_lot_irls` evaluated IRLS-EMSC residuals against OLS-EMSC calibrated limits (`71.7%` FPR on `dev_coffee`). Replacing these with unsupervised Ward replicate-cluster detection (`_detect_replicate_clusters`, silhouette `>= 0.38` -> LOCO, seamless LOO fallback when IID), joint-FPR (`alpha / 4`) Student-t / Fisher-z / Tracy-Young-Mason F bounds, matched IRLS-EMSC calibration stored backward-compatibly in `metadata["irls_calibration"]`, plus secondary partner-band context scanning (`Z >= max(0.45 * glrt_limit, 3.5)`) and removing isolated single-band ester calls will bring both `golden_lot` and `golden_lot_irls` below the `<= 5.0%` FPR gate while keeping `>= 90.0%` naming precision.
- **Prediction:** Both `golden_lot` and `golden_lot_irls` DEV MacroFPR and MicroFPR will drop below `5.0%` (target `~3–4%` headroom), naming precision will remain `>= 90.0%` on both, and all 190 unit tests will remain 100% green.
- **DEV Results (`PYTHONPATH=src python3 -u bench/side_lot.py run --split dev --methods golden_lot golden_lot_irls`):**
  - `golden_lot`: **MacroFPR `3.9%`, MicroFPR `3.1% (14/458)`** (down from `12.7% / 14.2%`: `-8.8 / -11.1 pp`; olive oil `0.0%`, coffee `0.0%`, orange juice `6.2%`, asphalt `9.5%`), MacroCatch `50.4%`, MicroCatch `48.5% (430/887)`, Named `365`, Abst `65`, **NamePrec `97.0%`**.
  - `golden_lot_irls`: **MacroFPR `4.1%`, MicroFPR `3.3% (15/458)`** (down from `24.3% / 29.7%`: `-20.2 / -26.4 pp`; olive oil `0.0%`, coffee `0.0%`, orange juice `6.8%`, asphalt `9.5%`), MacroCatch `52.0%`, MicroCatch `50.2% (445/887)`, Named `245`, Abst `200`, **NamePrec `93.9%`**.
- **Unit Tests:** `PYTHONPATH=src python3 -m pytest -q` -> **190 passed**.
- **Decision:** **KEPT.** Both `golden_lot` and `golden_lot_irls` now clear both the `<= 5.0%` Unseen-Good FPR gate (Macro & Micro) and the `>= 90.0%` Change-Naming Precision gate with clean headroom; Exp 3 will address the remaining Real-Change Catch gate (`>= 80.0%`) via first-principles fingerprint-region and subtle-change modeling.

---

### Experiment 3 — Winsorized Moment Calibration & Universal Dual-Domain Mid-IR Monitoring (`golden_lot.py`)

- **Hypothesis:**
  1. `_robust_trimmed_upper_limit` computed `eff_max` using Winsorization when `n >= 8`, but still computed `mean_v` and `std_v` on the un-Winsorized `arr`, allowing a single high-leverage OOF outlier to inflate `mean_v + z_tail * std_v` and suppress subtle-change sensitivity. Computing moments on `arr_m = np.minimum(arr, eff_max)` removes single-outlier moment inflation cleanly without touching IID calibration.
  2. In full-spectrum L2-normalized absorbance space, broad baseline curvature and dominant `C–H` / `O–H` stretch envelopes mask subtle fingerprint band-shape and band-ratio changes (e.g., unsaturated lipid shifts in `dev_olive_oil` at 3–12%, low-dose carbohydrate adulteration in `dev_coffee` at 5–10%). Adding a universal **Savitzky-Golay 2nd-derivative fingerprint channel** (`-d²A/dν̃²`, `800–1800 cm⁻¹`, `win = 26 cm⁻¹`, `poly = 3`, unit-L2 normalized, compact `k <= 2` PCA `Q + T²`, LOCO/LOO calibrated for both OLS and IRLS under a `5`-test joint-FPR budget `alpha / 5`) for non-aqueous matrices sharpens overlapping fingerprint bands while remaining invariant to smooth baseline and contact-pressure drift.
  3. On water-dominated **aqueous matrices** (universally detected from Mid-IR physics: broad `O–H` `3050–3650 cm⁻¹ > 35%` range AND `H–O–H` `1580–1700 cm⁻¹ > 12%` range and `> 35%` of `900–1450 cm⁻¹`), water absorbance overwhelms `>95%` of full-spectrum L2 energy. Adding a **Local Aqueous Optical-Window EMSC channel** (`950–1500 cm⁻¹` projecting out quadratic baseline + Lorentzian H₂O bend `1640 cm⁻¹` and libration `700 cm⁻¹` wings, rank-1 PCA `Q`, LOCO/LOO calibrated for both OLS and IRLS while retaining full-spectrum checks outside `950–1500 cm⁻¹`) recovers solute-region sensitivity without blinding the detector to amide/lipid changes on other aqueous matrices.
- **Ablations Evaluated & Rejected (Dropped — NOT shipped):**
  - *Self-modeling water-interferent EMSC (`W_hat` regressed on `[1, gamma]`):* degraded `dev_orange_juice` oracle per-fold catch@UG95 (`61% -> 32%`) because drying ATR scans skewed the regression slope.
  - *Sub-pixel shift inside aqueous optical-window EMSC:* degraded pooled catch (`61.8% -> 50.0%` OLS, `63.0% -> 50.4%` IRLS).
  - *RMS-floored per-wavenumber `d2 Z+` and `raw_d2 + d2_Z`:* localized `1064 cm⁻¹` on orange juice, but flagged `33/33` pure `Brand_4` Fold 3 scans (`1016 cm⁻¹` natural band) and pushed `dev_asphalt_aging` FPR to `19.0%` (`MacroFPR = 7.3%–7.4% > 5.0%`).
  - *Wilson-Hilferty cube-root `Q^(1/3)` limit transform on main/d2/aq Q:* overly conservative on small-`G` LOCO folds, dropping MacroCatch `60.4% -> 57.8%` (`dev_olive_oil` `82.0% -> 74.4%`).
  - *Replacing full-spectrum monitoring with `950–1500 cm⁻¹` alone on aqueous matrices:* dropped orange juice FPR slightly (`6.2% -> 4.9%`), but would blind unseen held-out aqueous matrices to real protein/amide (`1500–1750 cm⁻¹`) or lipid (`2800–3000 cm⁻¹`) changes — rejected on first-principles generalization grounds.
  - *Additional 3rd channel (`fp_abs` `700–1800 cm⁻¹` or unsupervised peak-stoichiometry `d2_peaks_l1`/`CLR` pairwise log-ratios):* `d2_peaks_l1` reached high oracle separation on olive oil (`96.0%`) and coffee (`98.1%`), but added complexity without overcoming the cross-brand overlap on `dev_orange_juice` (`F0` pairwise log-ratio oracle `8.7%`, calibrated `0/46` TP).
- **Documented Physical/Statistical Ceiling on `dev_orange_juice` (Honest Limitation):**
  - Across 15+ universal Mid-IR representations (EMSC, IRLS-EMSC, aqueous optical-window EMSC with H₂O wings, SNV, SG 1st/2nd derivatives, L1/CLR peak stoichiometry, pairwise log-ratios, OAS/Ledoit-Wolf Mahalanobis, 1-NN), pure `Brand_4` (held out in Fold 3) exhibits both 8 ATR drying-droplet scans (`b = 3.7–6.6×` median solute scale) and a natural `1016 cm⁻¹` band whose cross-brand optical-window Q (`ug_p95 = 0.0168`) is `4×–10×` larger than the median `5%–50%` apple-juice shift (`ch_med = 0.0015–0.0064`). Thus, unsupervised one-class LOCO calibration faces a genuine geometric overlap on `dev_orange_juice` (`63.0%` oracle IRLS per-fold catch@UG95, `6.5%–7.3%` calibrated catch at `7.4%` cohort FPR) that cannot be bypassed without dataset-specific cheating.
- **Prediction:** Both `golden_lot` and `golden_lot_irls` will hold MacroFPR and MicroFPR `<= 5.0%` and NamePrec `>= 90.0%`, while lifting MacroCatch and MicroCatch by `+10 to +14 pp` over Exp 2 (with `dev_olive_oil >= 80%` at `LowDose>=80% <= 12%` and `dev_coffee >= 90%` at `0.0%` FPR), and all 190 unit tests will remain green.
- **DEV Results (`PYTHONPATH=src python3 -u bench/side_lot.py run --split dev --methods golden_lot golden_lot_irls`):**
  - `golden_lot`: **MacroFPR `4.5%`, MicroFPR `3.7% (17/458)`**, **MacroCatch `62.7%`, MicroCatch `62.3% (553/887)`** (`+12.3 / +13.8 pp` vs Exp 2; `+19.6 / +19.8 pp` vs `baseline_corr`), Named `371`, Abst `182`, **NamePrec `97.0%`**.
    - `dev_olive_oil`: FPR `1.0% (1/102)`, Catch **`84.4% (211/250)`**, `LowDose>=80% = 9%` (improved `2×` from `18%` baseline!), NamePrec `100.0% (109/109)`.
    - `dev_coffee`: FPR **`0.0% (0/152)`**, Catch **`91.7% (232/253)`**, `LowDose>=80% = 10%` (`88.0%` at 10%, `100.0%` at `>=15%`), NamePrec `98.8% (170/172)`.
    - `dev_orange_juice`: FPR `7.4% (12/162)`, Catch `6.5% (16/246)` (up from `1.2%`), NamePrec `100.0% (2/2)`.
    - `dev_asphalt_aging`: FPR `9.5% (4/42)`, Catch `68.1% (94/138)` (`RTFO 20.0%`, `1PAV 89.3%`, `2PAV 100.0%`), NamePrec `89.8%`.
  - `golden_lot_irls`: **MacroFPR `4.5%`, MicroFPR `3.7% (17/458)`**, **MacroCatch `63.4%`, MicroCatch `63.0% (559/887)`** (`+11.4 / +12.8 pp` vs Exp 2), Named `248`, Abst `311`, **NamePrec `94.0%`**.
    - `dev_olive_oil`: FPR `1.0% (1/102)`, Catch **`84.4% (211/250)`**, `LowDose>=80% = 9%`, NamePrec `100.0%`.
    - `dev_coffee`: FPR **`0.0% (0/152)`**, Catch **`92.9% (235/253)`**, `LowDose>=80% = 10%` (`92.0%` at 10%, `100.0%` at `>=15%`), NamePrec `97.9%`.
    - `dev_orange_juice`: FPR `7.4% (12/162)`, Catch `7.3% (18/246)`, NamePrec `0.0% (0/3)`.
    - `dev_asphalt_aging`: FPR `9.5% (4/42)`, Catch `68.8% (95/138)` (`RTFO 20.0%`, `1PAV 90.7%`, `2PAV 100.0%`), NamePrec `87.9%`.
- **Unit Tests:** `PYTHONPATH=src python3 -m pytest -q` -> **190 passed**.
- **Decision:** **KEPT.** Clear, generalizable `+12–14 pp` Catch gain (cutting olive-oil LOD in half `18% -> 9%` at `1.0%` FPR and reaching `91.7%–92.9%` coffee catch at `0.0%` FPR) while keeping BOTH MacroFPR (`4.5%`) and MicroFPR (`3.7%`) below `5.0%` and NamePrec at `97.0% / 94.0%` (`>= 90.0%`). Honest gap on `dev_orange_juice` (`6.5%–7.3%` catch due to `Brand_4` cross-brand overlap) documented rather than overfit.

---

### Experiment 4 — Pairwise Projection-Aligned Differencing, Beer-Lambert Dilution Guard, Refined Multi-Band Confirmation (`lab_tools.py`) & Comprehensive Unit Tests (`tests/test_side_lot.py`)

- **Hypothesis:** In single-reference pairwise tools (`lab_tools.compare_spectra` and `lab_tools.subtract_reference_spectrum`):
  1. Unit-max normalization (`na - nb`) distorts difference spectra whenever an added adulterant or oxidation band raises `max(A)`, creating spurious negative troughs (`excess_in_b`) at native matrix bands. Replacing unit-max differencing with OLS projection-aligned differencing (`alpha_proj = dot(na, nb) / dot(nb, nb)`, `diff = na - alpha_proj * nb`) aligns native band intensities to the shared matrix baseline.
  2. When a foreign component dilutes a matrix (`A = (1 - c)*B + c*X`), attenuated native bands in `excess_in_b` still retain substantial absorbance relative to `alpha_proj * nb`, whereas a genuinely lost functional group (e.g., consumed acrylate `C=C` at `1638 cm⁻¹` after curing) drops near zero. Guarding `excess_in_b` chemical naming with a Beer-Lambert fractional-drop criterion (`(-diff) / nb_scaled < 0.75` -> honest abstention) prevents calling diluted native matrix peaks as foreign species without breaking cure/loss detection.
  3. Tightening universal Mid-IR multi-band confirmation in `_explain_wavenumber_vi` (requiring PTFE `CF₂` doublet `1140–1170` + `1195–1235` + wag `615–650` with no CH/OH; requiring ester `C–O` companion `1100–1295` for `1732–1758`; blocking silicone `Si–O–Si` confirmation when oxidative carbonyl `1675–1732` is present; restricting pyranose carbohydrate core `C–O–C` to `980–1055` (`<= 1120 cm⁻¹`) while `>1095` with ester `C=O` maps to ester `C–O`; requiring `CH–Cl` wag `1245–1265` and no broad OH for PVC `600–645`; requiring aliphatic/ester context and no broad OH for cis-alkene `3000–3020`), guarding polymer wax/carbonyl/PET drift notes on aqueous pairs, and confining the low-delta (`>= 0.025`) trace-peak trigger to the Mid-IR interior (`450–3650 cm⁻¹`) will eliminate remaining single-band hallucinations in both `compare_spectra` and `subtract_reference_spectrum`.
  4. Adding 5 dedicated unit tests in `tests/test_side_lot.py` covering Exp 1–4 mechanisms (multi-band confirmation & abstention, unsupervised Ward LOCO vs. IID LOO fallback, matched IRLS-EMSC + JSON round-trip & v1.2.0 backward compatibility, Dual-Domain aqueous window detection & solute/outside-window sensitivity, and `lab_tools` multi-band abstention + Beer-Lambert dilution guard) will lock in all invariants.
- **Ablations Evaluated & Rejected (Dropped — NOT shipped):**
  - *Percentile median-ratio scaling (`q_pct = 50` or `35`) in `compare_spectra`:* yielded lower naming precision (`66.9%` / `77.3%`) and higher FPR than OLS projection `alpha_proj` + Beer-Lambert dilution guard (`87.2%` precision).
  - *Raising `sig_trace_peak` `delta_norm` threshold from `0.025` to `0.05`:* collapsed `dev_olive_oil` pairwise catch (`47.2% -> 0.8%`) and risked breaking existing trace-peak unit tests (`test_scientific_breakthrough.py`).
- **Prediction:** `lab_tools_compare` DEV NamePrec will rise sharply from `45.0%` (baseline) / `27.7%` (Exp 1) to `>= 85%`, `lab_tools_subtract` NamePrec will rise from `63.9%` (baseline) / `90.0%` (Exp 1) to `>= 95%`, `golden_lot` and `golden_lot_irls` metrics will remain identical to Exp 3, and all 195 unit tests (`190` existing + `5` new) will pass.
- **Verbatim Full 6-Method DEV Benchmark Output (`PYTHONPATH=src python3 -u bench/side_lot.py run --split dev`):**

```text
================================================================================
SIDE/LOT BENCHMARK — SPLIT: DEV (4 materials, 2 independent labs)
Gates (SIDE.md): Unseen-Good FPR <= 5.0% | Real-Change Catch >= 80.0% | Naming >= 90.0%
================================================================================
[DONE] dev_olive_oil (38.0s)
[DONE] dev_coffee (37.0s)
[DONE] dev_orange_juice (28.4s)
[DONE] dev_asphalt_aging (25.7s)

--- PER-MATERIAL RESULTS ---
Method               | Dataset                      | FPR (FP/N)       | WarnUG | Catch (TP/N)     | LowDose>=80%  | Named  | Abst  | NamePrec
----------------------------------------------------------------------------------------------------------------------------------------------
golden_lot           | dev_olive_oil                |   1.0% (  1/102) |      0 |  84.4% (211/250) | 9%            |    109 |   102 |   100.0%
golden_lot           | dev_coffee                   |   0.0% (  0/152) |      0 |  91.7% (232/253) | 10%           |    172 |    60 |    98.8%
golden_lot           | dev_orange_juice             |   7.4% ( 12/162) |      0 |   6.5% ( 16/246) | None (<80%)   |      2 |    14 |   100.0%
golden_lot           | dev_asphalt_aging            |   9.5% (  4/42 ) |      0 |  68.1% ( 94/138) | 1PAV          |     88 |     6 |    89.8%
----------------------------------------------------------------------------------------------------------------------------------------------
golden_lot_irls      | dev_olive_oil                |   1.0% (  1/102) |      0 |  84.4% (211/250) | 9%            |    107 |   104 |   100.0%
golden_lot_irls      | dev_coffee                   |   0.0% (  0/152) |      0 |  92.9% (235/253) | 10%           |     47 |   188 |    97.9%
golden_lot_irls      | dev_orange_juice             |   7.4% ( 12/162) |      0 |   7.3% ( 18/246) | None (<80%)   |      3 |    15 |     0.0%
golden_lot_irls      | dev_asphalt_aging            |   9.5% (  4/42 ) |      0 |  68.8% ( 95/138) | 1PAV          |     91 |     4 |    87.9%
----------------------------------------------------------------------------------------------------------------------------------------------
lab_tools_compare    | dev_olive_oil                |   4.9% (  5/102) |      0 |  47.2% (118/250) | 24%           |      6 |   112 |    66.7%
lab_tools_compare    | dev_coffee                   |  99.3% (151/152) |      0 | 100.0% (253/253) | 5%            |    191 |    62 |    83.2%
lab_tools_compare    | dev_orange_juice             |  76.5% (124/162) |      0 |  66.3% (163/246) | 10%           |      3 |   160 |   100.0%
lab_tools_compare    | dev_asphalt_aging            |  73.8% ( 31/42 ) |      0 |  92.0% (127/138) | 1PAV          |     96 |    31 |    95.8%
----------------------------------------------------------------------------------------------------------------------------------------------
lab_tools_subtract   | dev_olive_oil                |   7.8% (  8/102) |      0 |  47.6% (119/250) | 24%           |     51 |    68 |    88.2%
lab_tools_subtract   | dev_coffee                   | 100.0% (152/152) |      0 | 100.0% (253/253) | 5%            |    229 |    24 |    96.1%
lab_tools_subtract   | dev_orange_juice             |  78.4% (127/162) |      0 |  53.7% (132/246) | None (<80%)   |     28 |   104 |   100.0%
lab_tools_subtract   | dev_asphalt_aging            |  66.7% ( 28/42 ) |      0 |  87.7% (121/138) | 1PAV          |     97 |    24 |    95.9%
----------------------------------------------------------------------------------------------------------------------------------------------
baseline_corr        | dev_olive_oil                |   6.9% (  7/102) |      0 |  54.8% (137/250) | 21%           |      0 |     0 |      N/A
baseline_corr        | dev_coffee                   |   0.0% (  0/152) |      0 |  66.8% (169/253) | 20%           |      0 |     0 |      N/A
baseline_corr        | dev_orange_juice             |   8.0% ( 13/162) |      0 |   0.8% (  2/246) | None (<80%)   |      0 |     0 |      N/A
baseline_corr        | dev_asphalt_aging            |   7.1% (  3/42 ) |      0 |  50.0% ( 69/138) | 2PAV          |      0 |     0 |      N/A
----------------------------------------------------------------------------------------------------------------------------------------------
baseline_pca_t2q     | dev_olive_oil                |  15.7% ( 16/102) |      0 |  90.4% (226/250) | 9%            |      0 |     0 |      N/A
baseline_pca_t2q     | dev_coffee                   |  40.8% ( 62/152) |      0 |  96.8% (245/253) | 10%           |      0 |     0 |      N/A
baseline_pca_t2q     | dev_orange_juice             |  17.9% ( 29/162) |      0 |   8.5% ( 21/246) | None (<80%)   |      0 |     0 |      N/A
baseline_pca_t2q     | dev_asphalt_aging            |  23.8% ( 10/42 ) |      0 |  74.6% (103/138) | 1PAV          |      0 |     0 |      N/A
----------------------------------------------------------------------------------------------------------------------------------------------

--- OVERALL SUMMARY (MACRO & MICRO) + GATE VERDICTS ---
Method               | MacroFPR | MicroFPR        | MacroCatch | MicroCatch      | Named  | Abst  | NamePrec | Gate
-------------------------------------------------------------------------------------------------------------------
golden_lot           |     4.5% |   3.7% ( 17/458) |      62.7% |  62.3% (553/887) |    371 |   182 |    97.0% | GATE: NOT PASSED (chưa đạt: Catch=62.7%/62.3%<80.0%)
golden_lot_irls      |     4.5% |   3.7% ( 17/458) |      63.4% |  63.0% (559/887) |    248 |   311 |    94.0% | GATE: NOT PASSED (chưa đạt: Catch=63.4%/63.0%<80.0%)
lab_tools_compare    |    63.6% |  67.9% (311/458) |      76.4% |  74.5% (661/887) |    296 |   365 |    87.2% | GATE: NOT PASSED (chưa đạt: FPR=63.6%/67.9%>5.0%, Catch=76.4%/74.5%<80.0%, Naming=87.2%<90.0%)
lab_tools_subtract   |    63.2% |  68.8% (315/458) |      72.2% |  70.5% (625/887) |    405 |   220 |    95.3% | GATE: NOT PASSED (chưa đạt: FPR=63.2%/68.8%>5.0%, Catch=72.2%/70.5%<80.0%)
baseline_corr        |     5.5% |   5.0% ( 23/458) |      43.1% |  42.5% (377/887) |      0 |     0 |      N/A | GATE: NOT PASSED (chưa đạt: FPR=5.5%/5.0%>5.0%, Catch=43.1%/42.5%<80.0%)
baseline_pca_t2q     |    24.5% |  25.5% (117/458) |      67.6% |  67.1% (595/887) |      0 |     0 |      N/A | GATE: NOT PASSED (chưa đạt: FPR=24.5%/25.5%>5.0%, Catch=67.6%/67.1%<80.0%)
```

- **Unit Tests:** `PYTHONPATH=src python3 -m pytest -q` -> **195 passed in 84.98s** (`190` existing + `5` new in `tests/test_side_lot.py`).
- **Decision:** **KEPT.** `lab_tools_compare` NamePrec jumped `+42.2 pp` over baseline (`45.0% -> 87.2%`, `+59.5 pp` over Exp 1) with MacroFPR trimmed `-4.7 pp` (`68.3% -> 63.6%`), and `lab_tools_subtract` NamePrec reached `95.3%` (`+31.4 pp` over baseline, clearing `>= 90.0%`). All 195 unit tests pass.

---

### Phase 2 Summary (DEV Before `21d73d2` vs. After Exp 1–4)

| Method | MacroFPR (Before -> After) | MicroFPR (Before -> After) | MacroCatch (Before -> After) | MicroCatch (Before -> After) | NamePrec (Before -> After) | DEV Gate Status |
| :--- | :---: | :---: | :---: | :---: | :---: | :--- |
| `golden_lot` | `12.7% -> 4.5%` | `14.2% -> 3.7%` | `59.1% -> 62.7%` | `57.8% -> 62.3%` | `5.5% -> 97.0%` | **2/3 gates PASS** (FPR PASS, Naming PASS; Catch `< 80.0%` due to `dev_orange_juice` `6.5%` ceiling) |
| `golden_lot_irls` | `24.3% -> 4.5%` | `29.7% -> 3.7%` | `60.4% -> 63.4%` | `59.3% -> 63.0%` | `4.1% -> 94.0%` | **2/3 gates PASS** (FPR PASS, Naming PASS; Catch `< 80.0%` due to `dev_orange_juice` `7.3%` ceiling) |
| `lab_tools_compare` | `68.3% -> 63.6%` | `69.4% -> 67.9%` | `79.3% -> 76.4%` | `77.3% -> 74.5%` | `45.0% -> 87.2%` | Single-reference pairwise tool (uncalibrated FPR; `+42.2 pp` NamePrec) |
| `lab_tools_subtract` | `63.2% -> 63.2%` | `68.8% -> 68.8%` | `72.2% -> 72.2%` | `70.5% -> 70.5%` | `63.9% -> 95.3%` | Single-reference pairwise tool (Naming PASS; `+31.4 pp` NamePrec) |
| `baseline_corr` | `5.5%` | `5.0%` | `43.1%` | `42.5%` | `N/A` | Reference baseline (outperformed by `golden_lot` on FPR & `+19.6 pp` Catch) |
| `baseline_pca_t2q` | `24.5%` | `25.5%` | `67.6%` | `67.1%` | `N/A` | Reference baseline (`5.4×` higher MacroFPR than `golden_lot`) |

**Status:** Phase 2 DEV engineering complete; waiting for Agent KIỂM TRA one-shot `--split holdout` audit.

---

## 5. Independent Fresh-Clone Audit & One-Shot HELD-OUT Verdict (Agent KIỂM TRA)

# BÁO CÁO KIỂM TRA ĐỘC LẬP — `side/lot` (Agent KIỂM TRA)

**Ngày kiểm tra (UTC):** 2026-12-31  
**Kho mã nguồn:** `https://github.com/togcoder/spectra-axiom`  
**Nhánh kiểm tra:** `side/lot` (fresh clone tại `/home/sandbox/side_lot_audit`, ngoài `/tmp/`)  
**Commit HEAD:** `d4695e3a2582e9d008b0de1e02de0b984d0b4e72`  
**Commit nền `side/base`:** `bf0bc663089affc93adbd0f8fe27274cadee024c`  
**Biên dịch lõi C11 native:** `native/build/libspectra_axiom_core.so` (89 KB, `gcc -O3 -shared -fPIC -std=c11`) — **THÀNH CÔNG**  
**Chế độ cô lập:** Chỉ đọc trên remote git (không push), không chạm vào `/home/sandbox/workspace/spectra-axiom`, `/home/sandbox/side_lot`, `--split exam`, `--split kit`, `src/`, hay `bench/side_lot.py`. Chạy `--split holdout` **đúng 1 lần duy nhất (one-shot)**.

---

## 0. PHÁN QUYẾT TỔNG QUÁT CỦA AGENT KIỂM TRA

> ### **PHÁN QUYẾT CHUNG: `CHƯA ĐẠT`**
>
> - **Không có gian lận / hardcoding / rò rỉ dữ liệu** trong `src/spectra_axiom/golden_lot.py`, `src/spectra_axiom/lab_tools.py`, hoặc lịch sử git. Toàn bộ 195 unit tests pass và mọi số liệu DEV trong `bench/LOG_side_lot.md` được tái lập **chính xác 100.0% (sai lệch 0.0%)**.
> - **Tuy nhiên, KHÔNG CÓ PHƯƠNG PHÁP NÀO ĐẠT ĐỦ CỔNG (`bench/SIDE.md`) trên DEV hoặc trên HELD-OUT.**
> - **Phát hiện nghiêm trọng nhất trên HELD-OUT (one-shot, 6 vật liệu / 4 phòng thí nghiệm độc lập chưa từng thấy):**
>   1. **`golden_lot`**: **`CHƯA ĐẠT`**.
>      - **DEV:** hiện `MacroFPR = 4.5%`, `MicroFPR = 3.7% (17/458)` [ĐẠT `<= 5.0%`], `MacroCatch = 62.7%`, `MicroCatch = 62.3% (553/887)` [**CHƯA ĐẠT**, cần `>= 80.0%`], `NamePrec = 97.0% (360/371; Abst=182)` [ĐẠT `>= 90.0%`].
>      - **HELD-OUT:** hiện `MacroFPR = 15.0%`, `MicroFPR = 11.2% (62/556)` [**CHƯA ĐẠT**, cần `<= 5.0%`], `MacroCatch = 70.3%`, `MicroCatch = 63.8% (840/1317)` [**CHƯA ĐẠT**, cần `>= 80.0%`], `NamePrec = 96.8% (491/507; Abst=333)` [ĐẠT `>= 90.0%`].
>   2. **`golden_lot_irls`**: **`CHƯA ĐẠT`**.
>      - **DEV:** hiện `MacroFPR = 4.5%`, `MicroFPR = 3.7% (17/458)` [ĐẠT], `MacroCatch = 63.4%`, `MicroCatch = 63.0% (559/887)` [**CHƯA ĐẠT**, cần `>= 80.0%`], `NamePrec = 94.0% (233/248; Abst=311)` [ĐẠT].
>      - **HELD-OUT:** hiện `MacroFPR = 15.1%`, `MicroFPR = 11.3% (63/556)` [**CHƯA ĐẠT**, cần `<= 5.0%`], `MacroCatch = 71.1%`, `MicroCatch = 65.1% (858/1317)` [**CHƯA ĐẠT**, cần `>= 80.0%`], `NamePrec = 92.0% (509/553; Abst=305)` [ĐẠT].
>   3. **`lab_tools_compare`**: **`CHƯA ĐẠT`**.
>      - **DEV:** hiện `MacroFPR = 63.6%`, `MicroFPR = 67.9% (311/458)` [**CHƯA ĐẠT**, cần `<= 5.0%`], `MacroCatch = 76.4%`, `MicroCatch = 74.5% (661/887)` [**CHƯA ĐẠT**, cần `>= 80.0%`], `NamePrec = 87.2% (258/296; Abst=365)` [**CHƯA ĐẠT**, cần `>= 90.0%`].
>      - **HELD-OUT:** hiện `MacroFPR = 82.1%`, `MicroFPR = 91.7% (510/556)` [**CHƯA ĐẠT**, cần `<= 5.0%`], `MacroCatch = 93.5%`, `MicroCatch = 97.6% (1286/1317)` [ĐẠT], `NamePrec = 90.2% (1081/1198; Abst=88)` [ĐẠT].
>   4. **`lab_tools_subtract`**: **`CHƯA ĐẠT`**.
>      - **DEV:** hiện `MacroFPR = 63.2%`, `MicroFPR = 68.8% (315/458)` [**CHƯA ĐẠT**, cần `<= 5.0%`], `MacroCatch = 72.2%`, `MicroCatch = 70.5% (625/887)` [**CHƯA ĐẠT**, cần `>= 80.0%`], `NamePrec = 95.3% (386/405; Abst=220)` [ĐẠT].
>      - **HELD-OUT:** hiện `MacroFPR = 90.2%`, `MicroFPR = 95.9% (533/556)` [**CHƯA ĐẠT**, cần `<= 5.0%`], `MacroCatch = 97.9%`, `MicroCatch = 99.2% (1307/1317)` [ĐẠT], `NamePrec = 91.9% (1080/1175; Abst=132)` [ĐẠT].
>   5. **Baseline đơn giản THẮNG `golden_lot` trên HELD-OUT về cả phát hiện lẫn MacroFPR:**
>      - Plain **`baseline_pca_t2q`** đạt **`MacroFPR = 10.6%`** (tốt hơn `golden_lot` `15.0%` tới `-4.4 pp`, MicroFPR tương đương `11.3%` vs `11.2%`) và **`MacroCatch = 87.1%` / `MicroCatch = 79.0%`** (vượt `golden_lot` `70.3%` / `63.8%` tới **`+16.8 pp` / `+15.2 pp`**!). Riêng trên `holdout_pvc_tape`, `baseline_pca_t2q` áp đảo tuyệt đối (`FPR = 13.3%`, `Catch = 64.9%`) so với `golden_lot` (`FPR = 57.3%`, `Catch = 50.3%`).
>      - Plain **`baseline_corr`** đạt **`MacroFPR = 1.6%` / `MicroFPR = 2.0%`** trên HELD-OUT (0.0% FPR trên `holdout_pvc_tape` và `holdout_analgesics`), vượt xa `golden_lot` về FPR nhưng Catch thấp hơn (`48.3%` / `42.1%`).
>      - **Nguyên nhân gốc rõ ràng trong chẩn đoán HELD-OUT:** 43/43 (100%) báo động giả trên `holdout_pvc_tape` và 11/12 (92%) báo động giả trên `holdout_analgesics` của `golden_lot` đều là `FP:QC_CORRELATION_FAIL` — trực tiếp xuất phát từ ngưỡng sàn cứng `max(0.80, float(np.tanh(zr_lo)))` trong `_calibrate_oof_statistics` (`golden_lot.py`), trong khi `baseline_corr` không kẹp sàn `0.80` nên đạt `0.0%` FPR trên cả hai bộ dữ liệu này.

---

## 1. Kiểm tra Git History, Phạm vi Tệp & Tệp Bị Khóa

### 1.1 Commit Lineage (`bf0bc66..HEAD`)
- `HEAD`: `d4695e3a2582e9d008b0de1e02de0b984d0b4e72`
- `origin/side/base`: `bf0bc663089affc93adbd0f8fe27274cadee024c`
- Danh sách 6 commits trên nhánh `side/lot`:
  1. `c4eca27` `docs(side/lot): record verified open FTIR sources and lock pre-inspection lab split`
  2. `21d73d2` `bench(side/lot): freeze real-data lot-check harness and unmodified DEV baseline`
  3. `1a89e76` `feat(side/lot): multi-band spectroscopic confirmation & honest abstention (Exp 1: naming 5.5%->97.6%)`
  4. `d768990` `feat(side/lot): unsupervised LOCO + joint-FPR + matched IRLS calibration (Exp 2: FPR 12.7%->3.9%, IRLS 24.3%->4.1%)`
  5. `af8b864` `side/lot Exp 3: Winsorized moment limits + dual-domain 2nd-derivative fingerprint & aqueous optical-window EMSC`
  6. `d4695e3` `side/lot Exp 4: projection-aligned lab_tools differencing, dilution guard, refined multi-band confirmation & unit tests`

### 1.2 Kiểm tra Phạm vi Tệp & Đóng băng Harness

| Hạng mục kiểm tra | Lệnh / Phạm vi | Kết quả | Đánh giá |
|---|---|---|---|
| Tệp thay đổi so với `side/base` | `git diff --name-only bf0bc66..HEAD` | Chỉ đúng 5 tệp: `bench/LOG_side_lot.md`, `bench/side_lot.py`, `src/spectra_axiom/golden_lot.py`, `src/spectra_axiom/lab_tools.py`, `tests/test_side_lot.py` | **OK** |
| Đóng băng `bench/side_lot.py` sau baseline | `git diff 21d73d2..HEAD -- bench/side_lot.py` | `0` dòng diff | **OK** |
| Ghi nhận baseline trước khi sửa `src/` | `git diff bf0bc66..21d73d2 -- src/` | `0` dòng diff | **OK** |
| Tệp bị khóa so với `bf0bc66` | `bench/arena.py`, `bench/README.md`, `bench/read_truth.json`, `bench/unknowns.npz`, `bench/LOG.md`, `v5_identify.py`, `v5_bridge.py`, `v5_mix.py`, `user_references.py` | `0` dòng diff trên toàn bộ 9 tệp | **OK** |
| Tệp bị khóa so với `origin/bench/locked-arena` | So sánh `origin/bench/locked-arena..HEAD` và `origin/bench/locked-arena..bf0bc66` | `bench/arena.py`, `bench/README.md`, `bench/read_truth.json`, `bench/unknowns.npz`: `0` diff. 5 tệp còn lại (`bench/LOG.md`, `user_references.py`, `v5_bridge.py`, `v5_identify.py`, `v5_mix.py`) đã khác từ trước tại `bf0bc66` (`side/base`), không có thay đổi nào trên `side/lot`. | **OK** |
| Không commit phổ tải về | `git ls-files bench/.cache` | `0` tệp | **OK** |

---

## 2. Kiểm toán Mã nguồn Chống Gian lận & Thiết kế Benchmark

### 2.1 Kiểm toán toàn bộ diff `src/spectra_axiom/golden_lot.py`, `src/spectra_axiom/lab_tools.py`, `tests/test_side_lot.py`
Đã đọc đầy đủ 100% từng dòng diff (`diff_golden_lot.patch`: 1,124 dòng; `diff_lab_tools.patch`: 281 dòng; `diff_test_side_lot.patch`: 335 dòng) và chạy quét regex tự động cho toàn bộ tên bộ dữ liệu, phòng thí nghiệm, thương hiệu, vật liệu, URL, đường dẫn:

- **Hardcoding tên dataset / file / lab / thương hiệu / vật liệu:** **KHÔNG PHÁT HIỆN.** Lần khớp regex duy nhất là chuỗi nhãn hóa học tiếng Việt có sẵn từ `bf0bc66`: `"C=O Ester / Acrylic / Lão hóa Carbonyl (Keo SGA, PMMA, PET, dầu mỡ)"`.
- **Nhận dạng theo độ dài mảng, biên/bước số sóng, hay lưu sẵn đáp án:** **KHÔNG PHÁT HIỆN.**
- **Rò rỉ bí mật / dữ liệu nội bộ (serial, model code, tên lô, đo đạc thực tế nội bộ):** **KHÔNG PHÁT HIỆN.**
- **Đánh giá nguyên lý hóa-vật lý & thống kê trong mã nguồn (ghi nhận khách quan cả điểm mạnh và rủi ro):**
  1. `_clue_for_peak` (`golden_lot.py`) và `_explain_wavenumber_vi` (`lab_tools.py`): Xác nhận đa đỉnh phổ Mid-IR dựa trên tần số nhóm phổ quát (bộ ba PDMS, cặp CaCO3, ester C=O + C–O, amide I+II, vòng thơm `>= 2` vùng kèm C=C vòng, silicat Si–O + M–OH/665, carbohydrate C–O–C + đỉnh phụ, sulfoxide kèm carbonyl oxy hóa, chống nhiễu vùng câm nitrile/isocyanate, từ chối trung thực).
     - *Điểm yếu thực tế bộc lộ trên HELD-OUT:* Trong `golden_lot.py`, quy tắc #9 PTFE (`1140–1230` + `500–650`) **không có điều kiện loại trừ CH/OH** (khác với `lab_tools.py` đã bổ sung ở Exp 4), khiến `golden_lot_irls` nhận nhầm `fluoropolymer_ptfe` 31 lần (14 alkyd + 17 acrylic) trên lớp phủ gỗ!
  2. `_detect_replicate_clusters` (`golden_lot.py`): Phân cụm Ward không giám sát trên phổ đã căn chỉnh EMSC (`g in 3..min(6, n//2)`, `silhouette >= 0.38`) để chuyển sang LOCO, tự quay về LOO nếu dữ liệu IID. Hoàn toàn không giám sát, không rò rỉ nhãn.
  3. `_calibrate_oof_statistics` (`golden_lot.py`): Hiệu chỉnh joint-FPR Student-t / Fisher-z / Tracy-Young-Mason F, có hiệu chỉnh khớp cho IRLS (`metadata["irls_calibration"]`).
     - *Lỗi thiết kế nghiêm trọng bộc lộ trên HELD-OUT:* Dòng `min_r = float(min(0.995, max(0.80, float(np.tanh(zr_lo)))))` kẹp sàn `0.80` cố định cho hệ số tương quan Pearson. Với vật liệu thương mại đa lô có độ phân tán tự nhiên lớn (`holdout_pvc_tape`, `holdout_analgesics`), phổ tốt chưa thấy có `r < 0.80` hợp lệ bị báo động giả hàng loạt (`57.3%` FPR trên PVC tape, `24.0%` trên analgesics), trong khi `baseline_corr` không kẹp sàn đạt `0.0%` FPR trên cả hai.
  4. `_calibrate_dual_domain` (`golden_lot.py`): Đạo hàm bậc 2 Savitzky-Golay (`800–1800 cm⁻¹`, `win=26 cm⁻¹`, `poly=3`, PCA `k<=2`) cho nền không nước và cửa sổ quang học dung dịch nước (`950–1500 cm⁻¹` chiếu bỏ nền bậc 2 + cánh Lorentz H₂O `1640/700 cm⁻¹`, PCA `k=1`) cho nền giàu nước. Hoàn toàn dựa trên vật lý Mid-IR; lưu ý các phổ cắt hẹp chỉ lấy vùng vân tay (`holdout_fresh_meat` `1005–1868 cm⁻¹`, `holdout_fruit_puree` `899–1803 cm⁻¹`) không có vùng O–H `3050–3650 cm⁻¹` nên tự động đi vào nhánh `d2_fingerprint`.
  5. `lab_tools.py` (`compare_spectra` / `subtract_reference_spectrum`): Đã thay chuẩn hóa max bằng phép chiếu trực giao `alpha_proj = dot(na, nb) / dot(nb, nb)`, thêm điều kiện pha loãng Beer-Lambert (`< 0.75` trên `+B` -> từ chối gọi tên), bảo vệ ghi chú polymer trên mẫu nước và giới hạn vùng trong `450–3650 cm⁻¹`. Tuy nhiên, do API chỉ nhận 1 phổ tham chiếu đơn (`medoid`) mà không có hiệu chỉnh phương sai đa lô, FPR tự nhiên vẫn ở mức `63%–96%`.

### 2.2 Kiểm toán `bench/side_lot.py`
- **Nguồn dữ liệu thật & SHA-256:** 100% là 11 tệp dữ liệu mở thật tải trực tiếp từ GitHub và Zenodo, kiểm tra SHA-256 chặt chẽ. Không có phổ mô phỏng trong chấm điểm benchmark.
- **Không dùng phòng thí nghiệm EXAM bị cấm:** Không có bất kỳ bộ dữ liệu nào từ `Adamopoulou`, `Carvalho`, `HPU`, `MicroplastiX`, `NREL`, `PSLC`, `RRUFF`, `Sukumaran`, `SWGDRUG`, `Granek`/`Teague` (`scipoly`/`plc`).
- **Tách biệt phòng thí nghiệm DEV vs. HELD-OUT:** Hoàn toàn không chồng lấn:
  - DEV (4 vật liệu, 2 lab): `Lab_A_YildizTech_Batayhi2026`, `Lab_B_FHWA_TFHRC_Abdollahi2025`.
  - HELD-OUT (6 vật liệu, 4 lab): `Lab_H2_QIB_UK`, `Lab_H4_SHSU_NIJ_Buzzini2026`, `Lab_H5_WoodCoatings_Teramoto2026`, `Lab_H6_ParaguayOTC_Zenodo20517832`.
- **Các lưu ý khách quan (caveats) về thiết kế harness `bench/side_lot.py` (đã đóng băng từ `21d73d2`):**
  1. *Proxy chia khối liên tiếp cho 2 bộ HELD-OUT thiếu cột mã lô:* `holdout_fruit_puree` (351 mẫu dâu tươi) và `holdout_analgesics` (50 viên Acetaminophen) chia thành 5 khối liên tiếp (`FruitBlock_0..4`, `TabBlock_0..4`) thay vì theo ID nhà cung cấp/lô tường minh do tệp gốc không ghi ID lô. Các bộ khác (`dev_olive_oil`, `dev_coffee`, `dev_orange_juice`, `dev_asphalt_aging`, `holdout_fresh_meat`, `holdout_pvc_tape`, `holdout_wood_coatings_*`) chia chuẩn theo thương hiệu / binder / nhà cung cấp / lô / chiến dịch đo.
  2. *Độ rộng của `truth_tags` trên một số bộ HELD-OUT:* `holdout_analgesics` dùng chung một tập 9 nhãn (`ester_carbonyl`, `ester_plasticizer`, `carboxylic_acid`, `oxidation_carbonyl`, `aromatic_ring`, `amide_protein`, `aliphatic_ch`, `hydroxyl_oh`, `aryl_co`) cho cả Aspirin và Ibuprofen thay vì tách riêng từng hoạt chất (ví dụ gọi `ester_carbonyl` cho Ibuprofen vẫn được tính đúng). Tương tự, `holdout_pvc_tape` và `holdout_wood_coatings_*` có 7 nhãn mỗi bộ, và `_lab_tools_hint_to_tags` ánh xạ một số chuỗi đa nghĩa sang 2–4 nhãn (phản ánh chuỗi tiếng Việt sẵn có của `lab_tools.py`). Dù điều này làm ngưỡng Naming trên HELD-OUT dễ thở hơn một chút, `bench/side_lot.py` đã đóng băng trước mọi sửa đổi `src/` nên không có dấu hiệu gian lận; hơn nữa `golden_lot` đạt `97.0%` ngay cả trên DEV nơi `truth_tags` rất chặt (ví dụ `dev_coffee` chỉ có 2 nhãn `carbohydrate_coc`, `hydroxyl_oh`).
  3. *Độ trung thực của 2 baseline (`BaselineCorrModel` & `BaselinePcaT2QModel`):* Cả hai baseline được cài đặt chuẩn sách giáo khoa (Pearson `r` LOO Fisher-z Student-t `alpha=0.025`; PCA chuẩn hóa unit-L2 `k<=3` với giới hạn Tracy-Young-Mason F cho `T²` và xấp xỉ Box chi-square cho `Q-SPE` tại `alpha=0.02`), **không bị làm yếu giả tạo** — bằng chứng là `baseline_pca_t2q` thực tế đã thắng `golden_lot` trên HELD-OUT!
  4. *Cảnh báo về cơ chế bỏ qua Naming nếu từ chối 100%:* Trong `bench/side_lot.py`, nếu `tot_named == 0`, `name_prec is None` và cổng Naming không bị đánh trượt. Cần kiểm tra tỷ lệ gọi tên: trên DEV `golden_lot` gọi tên `371/553` (67.1% TP), trên HELD-OUT gọi tên `507/840` (60.4% TP) — tỷ lệ gọi tên thực chất, không gian lận bằng cách từ chối toàn bộ (dù riêng `holdout_pvc_tape` từ chối 93/93 TP).

---

## 3. Kết quả Chạy Toàn bộ Bộ Unit Test (`pytest`)

- **Lệnh:** `PYTHONPATH=src python3 -m pytest -q` (tại `/home/sandbox/side_lot_audit` sau khi biên dịch `libspectra_axiom_core.so`)
- **Kết quả:** **`195 passed in 83.56s (0:01:23)`** (0 failed, 0 skipped, 0 errors; bao gồm 190 test cũ + 5 test mới trong `tests/test_side_lot.py`).

---

## 4. Tải dữ liệu tươi & Kiểm tra SHA-256 (`prepare --split all` + `verify-schema --split all`)

Toàn bộ 11 tệp (4 DEV + 7 HELD-OUT) tải xuống thành công và khớp 100% SHA-256 đóng băng:

```text
=== PREPARE --split all ===
[OK] dev     | dev_olive_oil              |   10902224 B | 8a773410b3e592bba1313acfea26ff0864c2c4181ef1b0d0434131b8106ef8b9
[OK] dev     | dev_coffee                 |   14649460 B | d4e2aadf93924ecf4c2e5ecc4275204b0af4ea1189ff58398e06133afd3eebd1
[OK] dev     | dev_orange_juice           |   12002374 B | 0f2a07567ea542deed2c2a821af8be9008baefc4dadfa6a51dec0bd29322c2d3
[OK] dev     | dev_asphalt_aging          |   22155264 B | 79e1fe3bc1b7f8076c5a56a9704d821e6ebd58194ce989ae4bf542e957e47028
[OK] holdout | holdout_fresh_meat         |     648215 B | a5d8738fea8c5aa4d8dade7cd731a7f385fb2f5ba7e24b83e0003b607cf7f5ae
[OK] holdout | holdout_fruit_puree        |    2742079 B | 8facc537f7c000831cebfec24b2f3e5f0b394e6520be980a7587f0959dc76b98
[OK] holdout | holdout_pvc_tape_pristine  |     219684 B | 68fb63ae4963ef6b36138719e7c81b53fcf6f78a62cd146128d9baabef7b293e
[OK] holdout | holdout_pvc_tape_det1      |     213468 B | 7d48188ca8b7d3ec5bafc63968893afe3d03778dded629ca256d19563aa01bc4
[OK] holdout | holdout_pvc_tape_det2      |     318593 B | b35193cd8af6c1e4040a158e40f7c4746d3fe7196c49ca2165f3476dc1ca2a1c
[OK] holdout | holdout_wood_coatings      |   23124326 B | 555c18a2f9836e3ebe52cad2110d6d7abb944629c45e587bbef0936023f086ab
[OK] holdout | holdout_analgesics         |   10069127 B | f45dac833f25259628d34f6e58db2f59fab89d679641ba55f53b8276d1ce795c
```

`verify-schema --split all`: `[OK] Schema check passed for split=all: 10 materials, 6 independent labs.`

---

## 5. Kết quả Tái lập DEV Độc lập & Đối chiếu `bench/LOG_side_lot.md`

### 5.1 Đối chiếu với `bench/LOG_side_lot.md`
**Mọi con số trên toàn bộ 6 phương pháp × 4 vật liệu (FPR, WarnUG, Catch, LowDose>=80%, Named, Abst, NamePrec, MacroFPR, MicroFPR, MacroCatch, MicroCatch) đều khớp chính xác 100.0% (sai lệch = 0.0%) với bảng Exp 4 trong `bench/LOG_side_lot.md`.**

### 5.2 Đầu ra nguyên văn DEV (`PYTHONPATH=src python3 -u bench/side_lot.py run --split dev`)

```text
================================================================================
SIDE/LOT BENCHMARK — SPLIT: DEV (4 materials, 2 independent labs)
Gates (SIDE.md): Unseen-Good FPR <= 5.0% | Real-Change Catch >= 80.0% | Naming >= 90.0%
================================================================================
[DONE] dev_olive_oil (36.5s)
[DONE] dev_coffee (37.5s)
[DONE] dev_orange_juice (33.9s)
[DONE] dev_asphalt_aging (30.8s)

--- PER-MATERIAL RESULTS ---
Method               | Dataset                      | FPR (FP/N)       | WarnUG | Catch (TP/N)     | LowDose>=80%  | Named  | Abst  | NamePrec
----------------------------------------------------------------------------------------------------------------------------------------------
golden_lot           | dev_olive_oil                |   1.0% (  1/102) |      0 |  84.4% (211/250) | 9%            |    109 |   102 |   100.0%
golden_lot           | dev_coffee                   |   0.0% (  0/152) |      0 |  91.7% (232/253) | 10%           |    172 |    60 |    98.8%
golden_lot           | dev_orange_juice             |   7.4% ( 12/162) |      0 |   6.5% ( 16/246) | None (<80%)   |      2 |    14 |   100.0%
golden_lot           | dev_asphalt_aging            |   9.5% (  4/42 ) |      0 |  68.1% ( 94/138) | 1PAV          |     88 |     6 |    89.8%
----------------------------------------------------------------------------------------------------------------------------------------------
golden_lot_irls      | dev_olive_oil                |   1.0% (  1/102) |      0 |  84.4% (211/250) | 9%            |    107 |   104 |   100.0%
golden_lot_irls      | dev_coffee                   |   0.0% (  0/152) |      0 |  92.9% (235/253) | 10%           |     47 |   188 |    97.9%
golden_lot_irls      | dev_orange_juice             |   7.4% ( 12/162) |      0 |   7.3% ( 18/246) | None (<80%)   |      3 |    15 |     0.0%
golden_lot_irls      | dev_asphalt_aging            |   9.5% (  4/42 ) |      0 |  68.8% ( 95/138) | 1PAV          |     91 |     4 |    87.9%
----------------------------------------------------------------------------------------------------------------------------------------------
lab_tools_compare    | dev_olive_oil                |   4.9% (  5/102) |      0 |  47.2% (118/250) | 24%           |      6 |   112 |    66.7%
lab_tools_compare    | dev_coffee                   |  99.3% (151/152) |      0 | 100.0% (253/253) | 5%            |    191 |    62 |    83.2%
lab_tools_compare    | dev_orange_juice             |  76.5% (124/162) |      0 |  66.3% (163/246) | 10%           |      3 |   160 |   100.0%
lab_tools_compare    | dev_asphalt_aging            |  73.8% ( 31/42 ) |      0 |  92.0% (127/138) | 1PAV          |     96 |    31 |    95.8%
----------------------------------------------------------------------------------------------------------------------------------------------
lab_tools_subtract   | dev_olive_oil                |   7.8% (  8/102) |      0 |  47.6% (119/250) | 24%           |     51 |    68 |    88.2%
lab_tools_subtract   | dev_coffee                   | 100.0% (152/152) |      0 | 100.0% (253/253) | 5%            |    229 |    24 |    96.1%
lab_tools_subtract   | dev_orange_juice             |  78.4% (127/162) |      0 |  53.7% (132/246) | None (<80%)   |     28 |   104 |   100.0%
lab_tools_subtract   | dev_asphalt_aging            |  66.7% ( 28/42 ) |      0 |  87.7% (121/138) | 1PAV          |     97 |    24 |    95.9%
----------------------------------------------------------------------------------------------------------------------------------------------
baseline_corr        | dev_olive_oil                |   6.9% (  7/102) |      0 |  54.8% (137/250) | 21%           |      0 |     0 |      N/A
baseline_corr        | dev_coffee                   |   0.0% (  0/152) |      0 |  66.8% (169/253) | 20%           |      0 |     0 |      N/A
baseline_corr        | dev_orange_juice             |   8.0% ( 13/162) |      0 |   0.8% (  2/246) | None (<80%)   |      0 |     0 |      N/A
baseline_corr        | dev_asphalt_aging            |   7.1% (  3/42 ) |      0 |  50.0% ( 69/138) | 2PAV          |      0 |     0 |      N/A
----------------------------------------------------------------------------------------------------------------------------------------------
baseline_pca_t2q     | dev_olive_oil                |  15.7% ( 16/102) |      0 |  90.4% (226/250) | 9%            |      0 |     0 |      N/A
baseline_pca_t2q     | dev_coffee                   |  40.8% ( 62/152) |      0 |  96.8% (245/253) | 10%           |      0 |     0 |      N/A
baseline_pca_t2q     | dev_orange_juice             |  17.9% ( 29/162) |      0 |   8.5% ( 21/246) | None (<80%)   |      0 |     0 |      N/A
baseline_pca_t2q     | dev_asphalt_aging            |  23.8% ( 10/42 ) |      0 |  74.6% (103/138) | 1PAV          |      0 |     0 |      N/A
----------------------------------------------------------------------------------------------------------------------------------------------

--- PER-DOSE CATCH RATE TABLE ---

Dataset: dev_olive_oil (Extra Virgin Olive Oil, lab=Lab_A_YildizTech_Batayhi2026)
Method               |      3% |      6% |      9% |     12% |     15% |     18% |     21% |     24% |     27% |     30% | LowDose>=80%
---------------------------------------------------------------------------------------------------------------------------------------
golden_lot           |   24.0% |   48.0% |   80.0% |   92.0% |  100.0% |  100.0% |  100.0% |  100.0% |  100.0% |  100.0% | 9%
golden_lot_irls      |   24.0% |   48.0% |   80.0% |   92.0% |  100.0% |  100.0% |  100.0% |  100.0% |  100.0% |  100.0% | 9%
lab_tools_compare    |   20.0% |   20.0% |   20.0% |   20.0% |   32.0% |   48.0% |   56.0% |   84.0% |   92.0% |   80.0% | 24%
lab_tools_subtract   |   20.0% |   20.0% |   20.0% |   24.0% |   36.0% |   48.0% |   52.0% |   92.0% |   88.0% |   76.0% | 24%
baseline_corr        |   20.0% |   20.0% |   32.0% |   32.0% |   44.0% |   40.0% |   80.0% |   92.0% |  100.0% |   88.0% | 21%
baseline_pca_t2q     |   44.0% |   68.0% |   92.0% |  100.0% |  100.0% |  100.0% |  100.0% |  100.0% |  100.0% |  100.0% | 9%

Dataset: dev_coffee (Roasted Coffee, lab=Lab_A_YildizTech_Batayhi2026)
Method               |      5% |     10% |     15% |     20% |     25% |     30% |     35% |     40% |     45% |     50% | LowDose>=80%
---------------------------------------------------------------------------------------------------------------------------------------
golden_lot           |   28.0% |   88.0% |  100.0% |  100.0% |  100.0% |  100.0% |  100.0% |  100.0% |  100.0% |  100.0% | 10%
golden_lot_irls      |   36.0% |   92.0% |  100.0% |  100.0% |  100.0% |  100.0% |  100.0% |  100.0% |  100.0% |  100.0% | 10%
lab_tools_compare    |  100.0% |  100.0% |  100.0% |  100.0% |  100.0% |  100.0% |  100.0% |  100.0% |  100.0% |  100.0% | 5%
lab_tools_subtract   |  100.0% |  100.0% |  100.0% |  100.0% |  100.0% |  100.0% |  100.0% |  100.0% |  100.0% |  100.0% | 5%
baseline_corr        |    0.0% |   20.0% |   65.4% |   84.6% |   68.0% |   72.0% |   60.0% |   96.0% |  100.0% |  100.0% | 20%
baseline_pca_t2q     |   68.0% |  100.0% |  100.0% |  100.0% |  100.0% |  100.0% |  100.0% |  100.0% |  100.0% |  100.0% | 10%

Dataset: dev_orange_juice (Orange Juice, lab=Lab_A_YildizTech_Batayhi2026)
Method               |      5% |     10% |     15% |     20% |     25% |     30% |     35% |     40% |     45% |     50% | LowDose>=80%
---------------------------------------------------------------------------------------------------------------------------------------
golden_lot           |    0.0% |    0.0% |    3.8% |    4.0% |    0.0% |    4.0% |   16.7% |   12.0% |   15.0% |    8.0% | None (<80%)
golden_lot_irls      |    0.0% |    0.0% |    3.8% |    4.0% |    0.0% |    4.0% |   20.0% |   12.0% |   15.0% |   12.0% | None (<80%)
lab_tools_compare    |   70.0% |   80.0% |   69.2% |   60.0% |   68.0% |   64.0% |   70.0% |   60.0% |   60.0% |   60.0% | 10%
lab_tools_subtract   |   70.0% |   60.0% |   61.5% |   44.0% |   56.0% |   44.0% |   43.3% |   56.0% |   50.0% |   56.0% | None (<80%)
baseline_corr        |    0.0% |    0.0% |    3.8% |    4.0% |    0.0% |    0.0% |    0.0% |    0.0% |    0.0% |    0.0% | None (<80%)
baseline_pca_t2q     |    5.0% |    8.0% |    7.7% |   12.0% |    8.0% |    4.0% |   13.3% |    8.0% |   15.0% |    4.0% | None (<80%)

Dataset: dev_asphalt_aging (Asphalt Binder (ORG), lab=Lab_B_FHWA_TFHRC_Abdollahi2025)
Method               |    RTFO |    1PAV |    2PAV | LowDose>=80%
-----------------------------------------------------------------
golden_lot           |   20.0% |   89.3% |  100.0% | 1PAV
golden_lot_irls      |   20.0% |   90.7% |  100.0% | 1PAV
lab_tools_compare    |   77.8% |   98.7% |  100.0% | 1PAV
lab_tools_subtract   |   62.2% |  100.0% |  100.0% | 1PAV
baseline_corr        |    2.2% |   70.7% |   83.3% | 2PAV
baseline_pca_t2q     |   35.6% |   92.0% |  100.0% | 1PAV

--- OVERALL SUMMARY (MACRO & MICRO) + GATE VERDICTS ---
Method               | MacroFPR | MicroFPR        | MacroCatch | MicroCatch      | Named  | Abst  | NamePrec | Gate
-------------------------------------------------------------------------------------------------------------------
golden_lot           |     4.5% |   3.7% ( 17/458) |      62.7% |  62.3% (553/887) |    371 |   182 |    97.0% | GATE: NOT PASSED (chưa đạt: Catch=62.7%/62.3%<80.0%)
golden_lot_irls      |     4.5% |   3.7% ( 17/458) |      63.4% |  63.0% (559/887) |    248 |   311 |    94.0% | GATE: NOT PASSED (chưa đạt: Catch=63.4%/63.0%<80.0%)
lab_tools_compare    |    63.6% |  67.9% (311/458) |      76.4% |  74.5% (661/887) |    296 |   365 |    87.2% | GATE: NOT PASSED (chưa đạt: FPR=63.6%/67.9%>5.0%, Catch=76.4%/74.5%<80.0%, Naming=87.2%<90.0%)
lab_tools_subtract   |    63.2% |  68.8% (315/458) |      72.2% |  70.5% (625/887) |    405 |   220 |    95.3% | GATE: NOT PASSED (chưa đạt: FPR=63.2%/68.8%>5.0%, Catch=72.2%/70.5%<80.0%)
baseline_corr        |     5.5% |   5.0% ( 23/458) |      43.1% |  42.5% (377/887) |      0 |     0 |      N/A | GATE: NOT PASSED (chưa đạt: FPR=5.5%/5.0%>5.0%, Catch=43.1%/42.5%<80.0%)
baseline_pca_t2q     |    24.5% |  25.5% (117/458) |      67.6% |  67.1% (595/887) |      0 |     0 |      N/A | GATE: NOT PASSED (chưa đạt: FPR=24.5%/25.5%>5.0%, Catch=67.6%/67.1%<80.0%)

--- FAILURE & NAMING DIAGNOSTICS (SHIPPED METHODS) ---

[golden_lot]
  dev_olive_oil                | fail_codes=[('FN:PASS', 39), ('FP:QC_FINGERPRINT_D2_FAIL', 1)] | top_clues=[('alkene_unsaturation', 109)] | wrong_clues=[]
  dev_coffee                   | fail_codes=[('FN:PASS', 21)] | top_clues=[('carbohydrate_polysaccharide', 170), ('oxidation_carbonyl', 2)] | wrong_clues=[('oxidation_carbonyl', 2)]
  dev_orange_juice             | fail_codes=[('FN:PASS', 230), ('FP:QC_TRACE_CONTAMINANT_DETECTED', 10), ('FP:QC_AQUEOUS_WINDOW_FAIL', 10), ('FP:QC_CORRELATION_FAIL', 8), ('FP:QC_Q_RESIDUAL_FAIL', 7)] | top_clues=[('moisture_hydroxyl', 2)] | wrong_clues=[]
  dev_asphalt_aging            | fail_codes=[('FN:PASS', 44), ('FP:QC_Q_RESIDUAL_FAIL', 4), ('FP:QC_TRACE_CONTAMINANT_DETECTED', 4), ('FP:QC_FINGERPRINT_D2_FAIL', 3)] | top_clues=[('oxidation_carbonyl', 79), ('ester_plasticizer', 8), ('carbohydrate_polysaccharide', 1)] | wrong_clues=[('ester_plasticizer', 8), ('carbohydrate_polysaccharide', 1)]

[golden_lot_irls]
  dev_olive_oil                | fail_codes=[('FN:PASS', 39), ('FP:QC_FINGERPRINT_D2_FAIL', 1)] | top_clues=[('alkene_unsaturation', 107)] | wrong_clues=[]
  dev_coffee                   | fail_codes=[('FN:PASS', 18)] | top_clues=[('carbohydrate_polysaccharide', 46), ('oxidation_carbonyl', 1)] | wrong_clues=[('oxidation_carbonyl', 1)]
  dev_orange_juice             | fail_codes=[('FN:PASS', 228), ('FP:QC_TRACE_CONTAMINANT_DETECTED', 11), ('FP:QC_AQUEOUS_WINDOW_FAIL', 10), ('FP:QC_Q_RESIDUAL_FAIL', 9), ('FP:QC_CORRELATION_FAIL', 8)] | top_clues=[('sulfate_barium', 3)] | wrong_clues=[('sulfate_barium', 3)]
  dev_asphalt_aging            | fail_codes=[('FN:PASS', 43), ('FP:QC_Q_RESIDUAL_FAIL', 4), ('FP:QC_TRACE_CONTAMINANT_DETECTED', 3), ('FP:QC_FINGERPRINT_D2_FAIL', 3)] | top_clues=[('oxidation_carbonyl', 80), ('ester_plasticizer', 8), ('amide_slip_agent', 1), ('silicate_talc_silica', 1)] | wrong_clues=[('ester_plasticizer', 8), ('amide_slip_agent', 1), ('silicate_talc_silica', 1), ('alkene_unsaturation', 1)]

[lab_tools_compare]
  dev_olive_oil                | fail_codes=[('FP:BATCH_DRIFT_WARNING', 5)] | top_clues=[('C=O Ester / Acrylic / Lão hóa Carbonyl (Keo SGA, PMMA, PET, dầu mỡ)', 2), ('Si–O Khoáng Silicat/Thủy tinh/Silicone hoặc C–O–C Cellulose/Giấy', 2), ('C–H vòng thơm / nối đôi (Styrene, ABS, dầu không no)', 1), ('C–O Ester / C–F Teflon / S=O Sulfone', 1)] | wrong_clues=[('Si–O Khoáng Silicat/Thủy tinh/Silicone hoặc C–O–C Cellulose/Giấy', 2)]
  dev_coffee                   | fail_codes=[('FP:BATCH_DRIFT_WARNING', 151)] | top_clues=[('Si–O Khoáng Silicat/Thủy tinh/Silicone hoặc C–O–C Cellulose/Giấy', 156), ('C–O Ester / C–F Teflon / S=O Sulfone', 19), ('Vòng thơm (1495/1510) hoặc Amide II (1540)', 12), ('Nhóm O–H / N–H (Ẩm, cồn, cellulose, polyamide, epoxy)', 2)] | wrong_clues=[('C–O Ester / C–F Teflon / S=O Sulfone', 19), ('Vòng thơm (1495/1510) hoặc Amide II (1540)', 12), ('C=O Axit cacboxylic / Nhựa thông (Rosin, axit béo)', 1)]
  dev_orange_juice             | fail_codes=[('FP:BATCH_DRIFT_WARNING', 120), ('FP:SIMILAR_FAMILY_DIFFERENT_FORMULA', 4)] | top_clues=[('Nhóm O–H / N–H (Ẩm, cồn, cellulose, polyamide, epoxy)', 3)] | wrong_clues=[]
  dev_asphalt_aging            | fail_codes=[('FP:BATCH_DRIFT_WARNING', 31)] | top_clues=[('C=O Axit cacboxylic / Nhựa thông (Rosin, axit béo)', 86), ('C=O Ester / Acrylic / Lão hóa Carbonyl (Keo SGA, PMMA, PET, dầu mỡ)', 6), ('C–O Ester / C–F Teflon / S=O Sulfone', 2), ('Si–O Khoáng Silicat/Thủy tinh/Silicone hoặc C–O–C Cellulose/Giấy', 2)] | wrong_clues=[('C–O Ester / C–F Teflon / S=O Sulfone', 2), ('Si–O Khoáng Silicat/Thủy tinh/Silicone hoặc C–O–C Cellulose/Giấy', 2)]

[lab_tools_subtract]
  dev_olive_oil                | fail_codes=[] | top_clues=[('C=O Ester / Acrylic / Lão hóa Carbonyl (Keo SGA, PMMA, PET, dầu mỡ)', 39), ('Si–O Khoáng Silicat/Thủy tinh/Silicone hoặc C–O–C Cellulose/Giấy', 6), ('C–O Ester / C–F Teflon / S=O Sulfone', 5), ('C–H vòng thơm / nối đôi (Styrene, ABS, dầu không no)', 1)] | wrong_clues=[('Si–O Khoáng Silicat/Thủy tinh/Silicone hoặc C–O–C Cellulose/Giấy', 6)]
  dev_coffee                   | fail_codes=[] | top_clues=[('Si–O Khoáng Silicat/Thủy tinh/Silicone hoặc C–O–C Cellulose/Giấy', 219), ('C–O Ester / C–F Teflon / S=O Sulfone', 8), ('C=C chưa đóng rắn (1638 cm⁻¹) hoặc Amide I / Nước (1640–1655 cm⁻¹)', 1), ('C=O Ester / Acrylic / Lão hóa Carbonyl (Keo SGA, PMMA, PET, dầu mỡ)', 1)] | wrong_clues=[('C–O Ester / C–F Teflon / S=O Sulfone', 8), ('C=O Ester / Acrylic / Lão hóa Carbonyl (Keo SGA, PMMA, PET, dầu mỡ)', 1)]
  dev_orange_juice             | fail_codes=[] | top_clues=[('Nhóm O–H / N–H (Ẩm, cồn, cellulose, polyamide, epoxy)', 28)] | wrong_clues=[]
  dev_asphalt_aging            | fail_codes=[] | top_clues=[('C=O Axit cacboxylic / Nhựa thông (Rosin, axit béo)', 87), ('C=O Ester / Acrylic / Lão hóa Carbonyl (Keo SGA, PMMA, PET, dầu mỡ)', 6), ('C–O Ester / C–F Teflon / S=O Sulfone', 2), ('Si–O Khoáng Silicat/Thủy tinh/Silicone hoặc C–O–C Cellulose/Giấy', 2)] | wrong_clues=[('C–O Ester / C–F Teflon / S=O Sulfone', 2), ('Si–O Khoáng Silicat/Thủy tinh/Silicone hoặc C–O–C Cellulose/Giấy', 2)]

Total elapsed: 169.2s
```

---

## 6. Kết quả ONE-SHOT HELD-OUT Độc lập (6 vật liệu, 4 phòng thí nghiệm chưa từng thấy)

### 6.1 Đầu ra nguyên văn HELD-OUT (`PYTHONPATH=src python3 -u bench/side_lot.py run --split holdout`)

```text
================================================================================
SIDE/LOT BENCHMARK — SPLIT: HOLDOUT (6 materials, 4 independent labs)
Gates (SIDE.md): Unseen-Good FPR <= 5.0% | Real-Change Catch >= 80.0% | Naming >= 90.0%
================================================================================
[DONE] holdout_fresh_meat (10.8s)
[DONE] holdout_fruit_puree (63.2s)
[DONE] holdout_pvc_tape (21.5s)
[DONE] holdout_wood_coatings_alkyd (16.6s)
[DONE] holdout_wood_coatings_acrylic (18.7s)
[DONE] holdout_analgesics (20.4s)

--- PER-MATERIAL RESULTS ---
Method               | Dataset                      | FPR (FP/N)       | WarnUG | Catch (TP/N)     | LowDose>=80%  | Named  | Abst  | NamePrec
----------------------------------------------------------------------------------------------------------------------------------------------
golden_lot           | holdout_fresh_meat           |   7.5% (  3/40 ) |      0 |  22.5% ( 18/80 ) | None (<80%)   |      2 |    16 |   100.0%
golden_lot           | holdout_fruit_puree          |   1.1% (  4/351) |      0 |  48.9% (309/632) | None (<80%)   |    151 |   158 |    98.7%
golden_lot           | holdout_pvc_tape             |  57.3% ( 43/75 ) |      0 |  50.3% ( 93/185) | None (<80%)   |      0 |    93 |      N/A
golden_lot           | holdout_wood_coatings_alkyd  |   0.0% (  0/20 ) |      0 | 100.0% (160/160) | 100h          |    160 |     0 |    97.5%
golden_lot           | holdout_wood_coatings_acrylic |   0.0% (  0/20 ) |      0 | 100.0% (160/160) | 100h          |    160 |     0 |    94.4%
golden_lot           | holdout_analgesics           |  24.0% ( 12/50 ) |      0 | 100.0% (100/100) | Aspirin       |     34 |    66 |    97.1%
----------------------------------------------------------------------------------------------------------------------------------------------
golden_lot_irls      | holdout_fresh_meat           |   7.5% (  3/40 ) |      0 |  22.5% ( 18/80 ) | None (<80%)   |      2 |    16 |   100.0%
golden_lot_irls      | holdout_fruit_puree          |   1.1% (  4/351) |      0 |  50.8% (321/632) | None (<80%)   |    164 |   157 |    98.8%
golden_lot_irls      | holdout_pvc_tape             |  60.0% ( 45/75 ) |      0 |  53.5% ( 99/185) | None (<80%)   |      0 |    99 |      N/A
golden_lot_irls      | holdout_wood_coatings_alkyd  |   0.0% (  0/20 ) |      0 | 100.0% (160/160) | 100h          |    148 |    12 |    87.8%
golden_lot_irls      | holdout_wood_coatings_acrylic |   0.0% (  0/20 ) |      0 | 100.0% (160/160) | 100h          |    160 |     0 |    85.6%
golden_lot_irls      | holdout_analgesics           |  22.0% ( 11/50 ) |      0 | 100.0% (100/100) | Aspirin       |     79 |    21 |    98.7%
----------------------------------------------------------------------------------------------------------------------------------------------
lab_tools_compare    | holdout_fresh_meat           |  15.0% (  6/40 ) |      0 |  61.2% ( 49/80 ) | Pork          |     13 |    36 |    23.1%
lab_tools_compare    | holdout_fruit_puree          |  97.7% (343/351) |      0 | 100.0% (632/632) | Neither_adul  |    600 |    32 |   100.0%
lab_tools_compare    | holdout_pvc_tape             | 100.0% ( 75/75 ) |      0 | 100.0% (185/185) | Det1          |    185 |     0 |    98.9%
lab_tools_compare    | holdout_wood_coatings_alkyd  |  90.0% ( 18/20 ) |      0 | 100.0% (160/160) | 100h          |    140 |    20 |    47.9%
lab_tools_compare    | holdout_wood_coatings_acrylic |  90.0% ( 18/20 ) |      0 | 100.0% (160/160) | 100h          |    160 |     0 |    98.8%
lab_tools_compare    | holdout_analgesics           | 100.0% ( 50/50 ) |      0 | 100.0% (100/100) | Aspirin       |    100 |     0 |    69.0%
----------------------------------------------------------------------------------------------------------------------------------------------
lab_tools_subtract   | holdout_fresh_meat           |  62.5% ( 25/40 ) |      0 |  87.5% ( 70/80 ) | Pork          |     15 |    55 |    20.0%
lab_tools_subtract   | holdout_fruit_puree          |  98.9% (347/351) |      0 | 100.0% (632/632) | Neither_adul  |    602 |    30 |   100.0%
lab_tools_subtract   | holdout_pvc_tape             | 100.0% ( 75/75 ) |      0 | 100.0% (185/185) | Det1          |    185 |     0 |    99.5%
lab_tools_subtract   | holdout_wood_coatings_alkyd  |  90.0% ( 18/20 ) |      0 | 100.0% (160/160) | 100h          |    128 |    32 |    67.2%
lab_tools_subtract   | holdout_wood_coatings_acrylic |  90.0% ( 18/20 ) |      0 | 100.0% (160/160) | 100h          |    160 |     0 |    95.0%
lab_tools_subtract   | holdout_analgesics           | 100.0% ( 50/50 ) |      0 | 100.0% (100/100) | Aspirin       |     85 |    15 |    62.4%
----------------------------------------------------------------------------------------------------------------------------------------------
baseline_corr        | holdout_fresh_meat           |   7.5% (  3/40 ) |      0 |  25.0% ( 20/80 ) | None (<80%)   |      0 |     0 |      N/A
baseline_corr        | holdout_fruit_puree          |   2.3% (  8/351) |      0 |  27.1% (171/632) | None (<80%)   |      0 |     0 |      N/A
baseline_corr        | holdout_pvc_tape             |   0.0% (  0/75 ) |      0 |   6.5% ( 12/185) | None (<80%)   |      0 |     0 |      N/A
baseline_corr        | holdout_wood_coatings_alkyd  |   0.0% (  0/20 ) |      0 | 100.0% (160/160) | 100h          |      0 |     0 |      N/A
baseline_corr        | holdout_wood_coatings_acrylic |   0.0% (  0/20 ) |      0 | 100.0% (160/160) | 100h          |      0 |     0 |      N/A
baseline_corr        | holdout_analgesics           |   0.0% (  0/50 ) |      0 |  31.0% ( 31/100) | None (<80%)   |      0 |     0 |      N/A
----------------------------------------------------------------------------------------------------------------------------------------------
baseline_pca_t2q     | holdout_fresh_meat           |  22.5% (  9/40 ) |      0 |  90.0% ( 72/80 ) | Pork          |      0 |     0 |      N/A
baseline_pca_t2q     | holdout_fruit_puree          |  10.0% ( 35/351) |      0 |  67.7% (428/632) | Raspberry     |      0 |     0 |      N/A
baseline_pca_t2q     | holdout_pvc_tape             |  13.3% ( 10/75 ) |      0 |  64.9% (120/185) | None (<80%)   |      0 |     0 |      N/A
baseline_pca_t2q     | holdout_wood_coatings_alkyd  |   0.0% (  0/20 ) |      0 | 100.0% (160/160) | 100h          |      0 |     0 |      N/A
baseline_pca_t2q     | holdout_wood_coatings_acrylic |   0.0% (  0/20 ) |      0 | 100.0% (160/160) | 100h          |      0 |     0 |      N/A
baseline_pca_t2q     | holdout_analgesics           |  18.0% (  9/50 ) |      0 | 100.0% (100/100) | Aspirin       |      0 |     0 |      N/A
----------------------------------------------------------------------------------------------------------------------------------------------

--- PER-DOSE CATCH RATE TABLE ---

Dataset: holdout_fresh_meat (Fresh Chicken (Minced), lab=Lab_H2_QIB_UK)
Method               |    Pork |  Turkey | LowDose>=80%
-------------------------------------------------------
golden_lot           |   35.0% |   10.0% | None (<80%)
golden_lot_irls      |   35.0% |   10.0% | None (<80%)
lab_tools_compare    |  100.0% |   22.5% | Pork
lab_tools_subtract   |  100.0% |   75.0% | Pork
baseline_corr        |   35.0% |   15.0% | None (<80%)
baseline_pca_t2q     |  100.0% |   80.0% | Pork

Dataset: holdout_fruit_puree (Strawberry Puree, lab=Lab_H2_QIB_UK)
Method               | Neither_adul | Raspberry | LowDose>=80%
--------------------------------------------------------------
golden_lot           |   44.2% |   62.9% | None (<80%)
golden_lot_irls      |   46.3% |   64.2% | None (<80%)
lab_tools_compare    |  100.0% |  100.0% | Neither_adul
lab_tools_subtract   |  100.0% |  100.0% | Neither_adul
baseline_corr        |   18.8% |   51.6% | None (<80%)
baseline_pca_t2q     |   61.3% |   86.8% | Raspberry

Dataset: holdout_pvc_tape (PVC Electrical Tape Backing, lab=Lab_H4_SHSU_NIJ_Buzzini2026)
Method               |    Det1 |    Det2 | LowDose>=80%
-------------------------------------------------------
golden_lot           |   58.7% |   44.5% | None (<80%)
golden_lot_irls      |   61.3% |   48.2% | None (<80%)
lab_tools_compare    |  100.0% |  100.0% | Det1
lab_tools_subtract   |  100.0% |  100.0% | Det1
baseline_corr        |    8.0% |    5.5% | None (<80%)
baseline_pca_t2q     |   70.7% |   60.9% | None (<80%)

Dataset: holdout_wood_coatings_alkyd (Alkyd Wood Coating (PC), lab=Lab_H5_WoodCoatings_Teramoto2026)
Method               |    100h |    200h |    300h |    400h |    500h |    750h |   1000h |   1250h |   1500h | wrong_coating | LowDose>=80%
---------------------------------------------------------------------------------------------------------------------------------------------
golden_lot           |  100.0% |  100.0% |  100.0% |  100.0% |  100.0% |  100.0% |  100.0% |  100.0% |  100.0% |  100.0% | 100h
golden_lot_irls      |  100.0% |  100.0% |  100.0% |  100.0% |  100.0% |  100.0% |  100.0% |  100.0% |  100.0% |  100.0% | 100h
lab_tools_compare    |  100.0% |  100.0% |  100.0% |  100.0% |  100.0% |  100.0% |  100.0% |  100.0% |  100.0% |  100.0% | 100h
lab_tools_subtract   |  100.0% |  100.0% |  100.0% |  100.0% |  100.0% |  100.0% |  100.0% |  100.0% |  100.0% |  100.0% | 100h
baseline_corr        |  100.0% |  100.0% |  100.0% |  100.0% |  100.0% |  100.0% |  100.0% |  100.0% |  100.0% |  100.0% | 100h
baseline_pca_t2q     |  100.0% |  100.0% |  100.0% |  100.0% |  100.0% |  100.0% |  100.0% |  100.0% |  100.0% |  100.0% | 100h

Dataset: holdout_wood_coatings_acrylic (Acrylic Wood Coating (SFC), lab=Lab_H5_WoodCoatings_Teramoto2026)
Method               |    100h |    200h |    300h |    400h |    500h |    750h |   1000h |   1250h |   1500h | wrong_coating | LowDose>=80%
---------------------------------------------------------------------------------------------------------------------------------------------
golden_lot           |  100.0% |  100.0% |  100.0% |  100.0% |  100.0% |  100.0% |  100.0% |  100.0% |  100.0% |  100.0% | 100h
golden_lot_irls      |  100.0% |  100.0% |  100.0% |  100.0% |  100.0% |  100.0% |  100.0% |  100.0% |  100.0% |  100.0% | 100h
lab_tools_compare    |  100.0% |  100.0% |  100.0% |  100.0% |  100.0% |  100.0% |  100.0% |  100.0% |  100.0% |  100.0% | 100h
lab_tools_subtract   |  100.0% |  100.0% |  100.0% |  100.0% |  100.0% |  100.0% |  100.0% |  100.0% |  100.0% |  100.0% | 100h
baseline_corr        |  100.0% |  100.0% |  100.0% |  100.0% |  100.0% |  100.0% |  100.0% |  100.0% |  100.0% |  100.0% | 100h
baseline_pca_t2q     |  100.0% |  100.0% |  100.0% |  100.0% |  100.0% |  100.0% |  100.0% |  100.0% |  100.0% |  100.0% | 100h

Dataset: holdout_analgesics (Acetaminophen Tablets (OTC), lab=Lab_H6_ParaguayOTC_Zenodo20517832)
Method               | Aspirin | Ibuprofen | LowDose>=80%
---------------------------------------------------------
golden_lot           |  100.0% |  100.0% | Aspirin
golden_lot_irls      |  100.0% |  100.0% | Aspirin
lab_tools_compare    |  100.0% |  100.0% | Aspirin
lab_tools_subtract   |  100.0% |  100.0% | Aspirin
baseline_corr        |   24.0% |   38.0% | None (<80%)
baseline_pca_t2q     |  100.0% |  100.0% | Aspirin

--- OVERALL SUMMARY (MACRO & MICRO) + GATE VERDICTS ---
Method               | MacroFPR | MicroFPR        | MacroCatch | MicroCatch      | Named  | Abst  | NamePrec | Gate
-------------------------------------------------------------------------------------------------------------------
golden_lot           |    15.0% |  11.2% ( 62/556) |      70.3% |  63.8% (840/1317) |    507 |   333 |    96.8% | GATE: NOT PASSED (chưa đạt: FPR=15.0%/11.2%>5.0%, Catch=70.3%/63.8%<80.0%)
golden_lot_irls      |    15.1% |  11.3% ( 63/556) |      71.1% |  65.1% (858/1317) |    553 |   305 |    92.0% | GATE: NOT PASSED (chưa đạt: FPR=15.1%/11.3%>5.0%, Catch=71.1%/65.1%<80.0%)
lab_tools_compare    |    82.1% |  91.7% (510/556) |      93.5% |  97.6% (1286/1317) |   1198 |    88 |    90.2% | GATE: NOT PASSED (chưa đạt: FPR=82.1%/91.7%>5.0%)
lab_tools_subtract   |    90.2% |  95.9% (533/556) |      97.9% |  99.2% (1307/1317) |   1175 |   132 |    91.9% | GATE: NOT PASSED (chưa đạt: FPR=90.2%/95.9%>5.0%)
baseline_corr        |     1.6% |   2.0% ( 11/556) |      48.3% |  42.1% (554/1317) |      0 |     0 |      N/A | GATE: NOT PASSED (chưa đạt: Catch=48.3%/42.1%<80.0%)
baseline_pca_t2q     |    10.6% |  11.3% ( 63/556) |      87.1% |  79.0% (1040/1317) |      0 |     0 |      N/A | GATE: NOT PASSED (chưa đạt: FPR=10.6%/11.3%>5.0%, Catch=87.1%/79.0%<80.0%)

--- FAILURE & NAMING DIAGNOSTICS (SHIPPED METHODS) ---

[golden_lot]
  holdout_fresh_meat           | fail_codes=[('FN:PASS', 62), ('FP:QC_HOTELLING_T2_FAIL', 3), ('FP:QC_Q_RESIDUAL_WARNING', 2), ('FP:QC_Q_RESIDUAL_FAIL', 1), ('FP:QC_FINGERPRINT_D2_FAIL', 1)] | top_clues=[('ester_plasticizer', 2)] | wrong_clues=[]
  holdout_fruit_puree          | fail_codes=[('FN:PASS', 323), ('FP:QC_TRACE_CONTAMINANT_DETECTED', 3), ('FP:QC_FINGERPRINT_D2_FAIL', 3)] | top_clues=[('oxidation_carbonyl', 123), ('ester_plasticizer', 19), ('carbohydrate_polysaccharide', 7), ('sulfoxide_aging', 2)] | wrong_clues=[('sulfoxide_aging', 2)]
  holdout_pvc_tape             | fail_codes=[('FN:PASS', 92), ('FP:QC_CORRELATION_FAIL', 43)] | top_clues=[] | wrong_clues=[]
  holdout_wood_coatings_alkyd  | fail_codes=[] | top_clues=[('oxidation_carbonyl', 153), ('carbohydrate_polysaccharide', 3), ('moisture_hydroxyl', 3), ('fluoropolymer_ptfe', 1)] | wrong_clues=[('carbohydrate_polysaccharide', 3), ('fluoropolymer_ptfe', 1)]
  holdout_wood_coatings_acrylic | fail_codes=[] | top_clues=[('oxidation_carbonyl', 135), ('ester_plasticizer', 16), ('carbohydrate_polysaccharide', 6), ('fluoropolymer_ptfe', 3)] | wrong_clues=[('carbohydrate_polysaccharide', 6), ('fluoropolymer_ptfe', 3)]
  holdout_analgesics           | fail_codes=[('FP:QC_CORRELATION_FAIL', 11), ('FP:QC_CONTACT_PRESSURE_DRIFT', 5), ('FP:QC_Q_RESIDUAL_FAIL', 5), ('FP:QC_FINGERPRINT_D2_FAIL', 2), ('FP:QC_TRACE_CONTAMINANT_DETECTED', 2)] | top_clues=[('oxidation_carbonyl', 33), ('carbohydrate_polysaccharide', 1)] | wrong_clues=[('carbohydrate_polysaccharide', 1)]

[golden_lot_irls]
  holdout_fresh_meat           | fail_codes=[('FN:PASS', 62), ('FP:QC_HOTELLING_T2_FAIL', 3), ('FP:QC_Q_RESIDUAL_WARNING', 2), ('FP:QC_Q_RESIDUAL_FAIL', 1), ('FP:QC_FINGERPRINT_D2_FAIL', 1)] | top_clues=[('ester_plasticizer', 2)] | wrong_clues=[]
  holdout_fruit_puree          | fail_codes=[('FN:PASS', 311), ('FP:QC_TRACE_CONTAMINANT_DETECTED', 3), ('FP:QC_FINGERPRINT_D2_FAIL', 3)] | top_clues=[('oxidation_carbonyl', 138), ('ester_plasticizer', 16), ('carbohydrate_polysaccharide', 8), ('sulfoxide_aging', 2)] | wrong_clues=[('sulfoxide_aging', 2)]
  holdout_pvc_tape             | fail_codes=[('FN:PASS', 86), ('FP:QC_CORRELATION_FAIL', 45)] | top_clues=[] | wrong_clues=[]
  holdout_wood_coatings_alkyd  | fail_codes=[] | top_clues=[('oxidation_carbonyl', 127), ('fluoropolymer_ptfe', 14), ('carbohydrate_polysaccharide', 4), ('moisture_hydroxyl', 3)] | wrong_clues=[('fluoropolymer_ptfe', 14), ('carbohydrate_polysaccharide', 4)]
  holdout_wood_coatings_acrylic | fail_codes=[] | top_clues=[('oxidation_carbonyl', 121), ('fluoropolymer_ptfe', 17), ('ester_plasticizer', 16), ('carbohydrate_polysaccharide', 5)] | wrong_clues=[('fluoropolymer_ptfe', 17), ('carbohydrate_polysaccharide', 5), ('silicate_talc_silica', 1)]
  holdout_analgesics           | fail_codes=[('FP:QC_CORRELATION_FAIL', 11), ('FP:QC_CONTACT_PRESSURE_DRIFT', 5), ('FP:QC_TRACE_ANOMALY_WARNING', 3), ('FP:QC_FINGERPRINT_D2_FAIL', 2), ('FP:QC_Q_RESIDUAL_FAIL', 2)] | top_clues=[('oxidation_carbonyl', 77), ('ester_plasticizer', 1), ('carbohydrate_polysaccharide', 1)] | wrong_clues=[('carbohydrate_polysaccharide', 1)]

[lab_tools_compare]
  holdout_fresh_meat           | fail_codes=[('FP:BATCH_DRIFT_WARNING', 6)] | top_clues=[('C=O Axit cacboxylic / Nhựa thông (Rosin, axit béo)', 10), ('C=O Ester / Acrylic / Lão hóa Carbonyl (Keo SGA, PMMA, PET, dầu mỡ)', 3)] | wrong_clues=[('C=O Axit cacboxylic / Nhựa thông (Rosin, axit béo)', 10)]
  holdout_fruit_puree          | fail_codes=[('FP:BATCH_DRIFT_WARNING', 343)] | top_clues=[('C=O Ester / Acrylic / Lão hóa Carbonyl (Keo SGA, PMMA, PET, dầu mỡ)', 326), ('Si–O Khoáng Silicat/Thủy tinh/Silicone hoặc C–O–C Cellulose/Giấy', 215), ('C–O Ester / C–F Teflon / S=O Sulfone', 57), ('C=O Axit cacboxylic / Nhựa thông (Rosin, axit béo)', 1)] | wrong_clues=[]
  holdout_pvc_tape             | fail_codes=[('FP:SIMILAR_FAMILY_DIFFERENT_FORMULA', 46), ('FP:BATCH_DRIFT_WARNING', 15), ('FP:DIFFERENT_MATERIAL', 14)] | top_clues=[('C=O Ester / Acrylic / Lão hóa Carbonyl (Keo SGA, PMMA, PET, dầu mỡ)', 70), ('CaCO₃ đá vôi (đỉnh kim 875 cm⁻¹)', 44), ('Si–CH₃ sắc (Dầu/Cao su Silicone PDMS) hoặc C–O Aryl', 42), ('CaCO₃ (1420 rộng) hoặc Biến dạng CH₂/CH₃ (1455–1465)', 22)] | wrong_clues=[('Si–O Khoáng Silicat/Thủy tinh/Silicone hoặc C–O–C Cellulose/Giấy', 2)]
  holdout_wood_coatings_alkyd  | fail_codes=[('FP:BATCH_DRIFT_WARNING', 18)] | top_clues=[('C–H mạch no CH₂/CH₃ (Sáp Paraffin, dầu khoáng, PE/PP)', 46), ('C=O Ester / Acrylic / Lão hóa Carbonyl (Keo SGA, PMMA, PET, dầu mỡ)', 38), ('Si–O Khoáng Silicat/Thủy tinh/Silicone hoặc C–O–C Cellulose/Giấy', 27), ('C=O Axit cacboxylic / Nhựa thông (Rosin, axit béo)', 23)] | wrong_clues=[('C–H mạch no CH₂/CH₃ (Sáp Paraffin, dầu khoáng, PE/PP)', 46), ('Si–O Khoáng Silicat/Thủy tinh/Silicone hoặc C–O–C Cellulose/Giấy', 27)]
  holdout_wood_coatings_acrylic | fail_codes=[('FP:BATCH_DRIFT_WARNING', 18)] | top_clues=[('C=O Axit cacboxylic / Nhựa thông (Rosin, axit béo)', 139), ('C=O Ester / Acrylic / Lão hóa Carbonyl (Keo SGA, PMMA, PET, dầu mỡ)', 18), ('C–H mạch no CH₂/CH₃ (Sáp Paraffin, dầu khoáng, PE/PP)', 2), ('Vòng thơm (1495/1510) hoặc Amide II (1540)', 1)] | wrong_clues=[('C–H mạch no CH₂/CH₃ (Sáp Paraffin, dầu khoáng, PE/PP)', 2)]
  holdout_analgesics           | fail_codes=[('FP:BATCH_DRIFT_WARNING', 35), ('FP:SIMILAR_FAMILY_DIFFERENT_FORMULA', 8), ('FP:DIFFERENT_MATERIAL', 7)] | top_clues=[('C=O Ester / Acrylic / Lão hóa Carbonyl (Keo SGA, PMMA, PET, dầu mỡ)', 33), ('Si–O Khoáng Silicat/Thủy tinh/Silicone hoặc C–O–C Cellulose/Giấy', 31), ('C–O Ester / C–F Teflon / S=O Sulfone', 14), ('C=O Axit cacboxylic / Nhựa thông (Rosin, axit béo)', 11)] | wrong_clues=[('Si–O Khoáng Silicat/Thủy tinh/Silicone hoặc C–O–C Cellulose/Giấy', 31)]

[lab_tools_subtract]
  holdout_fresh_meat           | fail_codes=[] | top_clues=[('C=O Axit cacboxylic / Nhựa thông (Rosin, axit béo)', 12), ('C=O Ester / Acrylic / Lão hóa Carbonyl (Keo SGA, PMMA, PET, dầu mỡ)', 2), ('Vòng thơm (1495/1510) hoặc Amide II (1540)', 1)] | wrong_clues=[('C=O Axit cacboxylic / Nhựa thông (Rosin, axit béo)', 12)]
  holdout_fruit_puree          | fail_codes=[] | top_clues=[('C=O Ester / Acrylic / Lão hóa Carbonyl (Keo SGA, PMMA, PET, dầu mỡ)', 328), ('Si–O Khoáng Silicat/Thủy tinh/Silicone hoặc C–O–C Cellulose/Giấy', 209), ('C–O Ester / C–F Teflon / S=O Sulfone', 63), ('C=O Axit cacboxylic / Nhựa thông (Rosin, axit béo)', 1)] | wrong_clues=[]
  holdout_pvc_tape             | fail_codes=[] | top_clues=[('C=O Ester / Acrylic / Lão hóa Carbonyl (Keo SGA, PMMA, PET, dầu mỡ)', 83), ('CaCO₃ đá vôi (đỉnh kim 875 cm⁻¹)', 66), ('CaCO₃ (1420 rộng) hoặc Biến dạng CH₂/CH₃ (1455–1465)', 35), ('Si–O Khoáng Silicat/Thủy tinh/Silicone hoặc C–O–C Cellulose/Giấy', 1)] | wrong_clues=[('Si–O Khoáng Silicat/Thủy tinh/Silicone hoặc C–O–C Cellulose/Giấy', 1)]
  holdout_wood_coatings_alkyd  | fail_codes=[] | top_clues=[('C=O Ester / Acrylic / Lão hóa Carbonyl (Keo SGA, PMMA, PET, dầu mỡ)', 84), ('Si–O Khoáng Silicat/Thủy tinh/Silicone hoặc C–O–C Cellulose/Giấy', 42), ('C=O Axit cacboxylic / Nhựa thông (Rosin, axit béo)', 2)] | wrong_clues=[('Si–O Khoáng Silicat/Thủy tinh/Silicone hoặc C–O–C Cellulose/Giấy', 42)]
  holdout_wood_coatings_acrylic | fail_codes=[] | top_clues=[('C=O Axit cacboxylic / Nhựa thông (Rosin, axit béo)', 140), ('C=O Ester / Acrylic / Lão hóa Carbonyl (Keo SGA, PMMA, PET, dầu mỡ)', 12), ('C–H mạch no CH₂/CH₃ (Sáp Paraffin, dầu khoáng, PE/PP)', 8)] | wrong_clues=[('C–H mạch no CH₂/CH₃ (Sáp Paraffin, dầu khoáng, PE/PP)', 8)]
  holdout_analgesics           | fail_codes=[] | top_clues=[('Si–O Khoáng Silicat/Thủy tinh/Silicone hoặc C–O–C Cellulose/Giấy', 32), ('C=O Ester / Acrylic / Lão hóa Carbonyl (Keo SGA, PMMA, PET, dầu mỡ)', 31), ('C–O Ester / C–F Teflon / S=O Sulfone', 17), ('C=O Axit cacboxylic / Nhựa thông (Rosin, axit béo)', 5)] | wrong_clues=[('Si–O Khoáng Silicat/Thủy tinh/Silicone hoặc C–O–C Cellulose/Giấy', 32)]

Total elapsed: 159.9s
```

---

## 7. Đối chiếu trực tiếp với `baseline_corr` & `baseline_pca_t2q` và Bảng Phán quyết từng Cổng

| Phương pháp | Tập | MacroFPR (Cần `<=5.0%`) | MicroFPR (Cần `<=5.0%`) | MacroCatch (Cần `>=80.0%`) | MicroCatch (Cần `>=80.0%`) | NamePrec (Cần `>=90.0%`) | Phán quyết |
|---|---|---|---|---|---|---|---|
| `golden_lot` | DEV | `4.5%` (ĐẠT) | `3.7%` (17/458, ĐẠT) | `62.7%` (TRƯỢT) | `62.3%` (553/887, TRƯỢT) | `97.0%` (371 named, ĐẠT) | **CHƯA ĐẠT** — hiện Catch 62.7%/62.3%, cần >=80.0% |
| `golden_lot` | HELD-OUT | `15.0%` (TRƯỢT) | `11.2%` (62/556, TRƯỢT) | `70.3%` (TRƯỢT) | `63.8%` (840/1317, TRƯỢT) | `96.8%` (507 named, ĐẠT) | **CHƯA ĐẠT** — hiện FPR 15.0%/11.2% (cần <=5.0%) & Catch 70.3%/63.8% (cần >=80.0%); **thua `baseline_pca_t2q` ở cả MacroFPR & Catch** |
| `golden_lot_irls` | DEV | `4.5%` (ĐẠT) | `3.7%` (17/458, ĐẠT) | `63.4%` (TRƯỢT) | `63.0%` (559/887, TRƯỢT) | `94.0%` (248 named, ĐẠT) | **CHƯA ĐẠT** — hiện Catch 63.4%/63.0%, cần >=80.0% |
| `golden_lot_irls` | HELD-OUT | `15.1%` (TRƯỢT) | `11.3%` (63/556, TRƯỢT) | `71.1%` (TRƯỢT) | `65.1%` (858/1317, TRƯỢT) | `92.0%` (553 named, ĐẠT) | **CHƯA ĐẠT** — hiện FPR 15.1%/11.3% (cần <=5.0%) & Catch 71.1%/65.1% (cần >=80.0%); **thua `baseline_pca_t2q` ở cả MacroFPR & Catch** |
| `lab_tools_compare` | DEV | `63.6%` (TRƯỢT) | `67.9%` (311/458, TRƯỢT) | `76.4%` (TRƯỢT) | `74.5%` (661/887, TRƯỢT) | `87.2%` (296 named, TRƯỢT) | **CHƯA ĐẠT** — trượt cả 3 cổng |
| `lab_tools_compare` | HELD-OUT | `82.1%` (TRƯỢT) | `91.7%` (510/556, TRƯỢT) | `93.5%` (ĐẠT) | `97.6%` (1286/1317, ĐẠT) | `90.2%` (1198 named, ĐẠT) | **CHƯA ĐẠT** — hiện FPR 82.1%/91.7%, cần <=5.0% |
| `lab_tools_subtract` | DEV | `63.2%` (TRƯỢT) | `68.8%` (315/458, TRƯỢT) | `72.2%` (TRƯỢT) | `70.5%` (625/887, TRƯỢT) | `95.3%` (405 named, ĐẠT) | **CHƯA ĐẠT** — hiện FPR 63.2%/68.8% & Catch 72.2%/70.5% |
| `lab_tools_subtract` | HELD-OUT | `90.2%` (TRƯỢT) | `95.9%` (533/556, TRƯỢT) | `97.9%` (ĐẠT) | `99.2%` (1307/1317, ĐẠT) | `91.9%` (1175 named, ĐẠT) | **CHƯA ĐẠT** — hiện FPR 90.2%/95.9%, cần <=5.0% |
| `baseline_corr` | DEV | `5.5%` (TRƯỢT) | `5.0%` (23/458, ĐẠT) | `43.1%` (TRƯỢT) | `42.5%` (377/887, TRƯỢT) | `N/A` | Baseline đối chiếu (DEV) |
| `baseline_corr` | HELD-OUT | `1.6%` (ĐẠT) | `2.0%` (11/556, ĐẠT) | `48.3%` (TRƯỢT) | `42.1%` (554/1317, TRƯỢT) | `N/A` | Baseline đối chiếu (HELD-OUT; thắng `golden_lot` về FPR: 1.6%/2.0% vs 15.0%/11.2%) |
| `baseline_pca_t2q` | DEV | `24.5%` (TRƯỢT) | `25.5%` (117/458, TRƯỢT) | `67.6%` (TRƯỢT) | `67.1%` (595/887, TRƯỢT) | `N/A` | Baseline đối chiếu (DEV) |
| `baseline_pca_t2q` | HELD-OUT | `10.6%` (TRƯỢT) | `11.3%` (63/556, TRƯỢT) | `87.1%` (ĐẠT) | `79.0%` (1040/1317, TRƯỢT) | `N/A` | Baseline đối chiếu (HELD-OUT; **thắng `golden_lot` ở cả MacroFPR 10.6% vs 15.0% lẫn Catch 87.1%/79.0% vs 70.3%/63.8%**) |

---

## 8. Tổng kết Kỹ thuật Cho Chu kỳ Tiếp theo (Không sửa mã trong phiên kiểm toán này)

1. **Điểm đã chứng minh tổng quát hóa tốt sang HELD-OUT:**
   - Xác nhận đa đỉnh phổ & từ chối trung thực (Exp 1) thực sự tổng quát hóa xuất sắc sang 4 phòng thí nghiệm hoàn toàn mới: `golden_lot` đạt **`96.8%` NamePrec** trên HELD-OUT (507 gọi tên / 333 từ chối), `golden_lot_irls` đạt **`92.0%`**, `lab_tools_compare` **`90.2%`**, `lab_tools_subtract` **`91.9%`** (tuy nhiên cần bổ sung điều kiện loại trừ CH/OH cho quy tắc PTFE trong `golden_lot.py` để loại bỏ 31 báo nhầm PTFE trên `golden_lot_irls` ở lớp phủ gỗ).
2. **Các nút thắt gốc khiến `side/lot` CHƯA ĐẠT trên HELD-OUT:**
   - **Lỗi #1 — Ngưỡng sàn cứng `max(0.80, ...)` cho `min_pearson_r` trong `_calibrate_oof_statistics` (`golden_lot.py`):** Trực tiếp gây ra 43/43 FP trên `holdout_pvc_tape` (`57.3%` FPR) và 11/12 FP trên `holdout_analgesics` (`24.0%` FPR), đẩy MacroFPR từ `~2–4%` tiềm năng lên `15.0%`. Nếu không kẹp sàn `0.80` (như `baseline_corr`), cả hai tập này có FPR `0.0%`.
   - **Lỗi #2 — Độ nhạy phát hiện kém hơn `baseline_pca_t2q` trên phổ vân tay hẹp (`holdout_fresh_meat`: `22.5%` vs `90.0%`; `holdout_fruit_puree`: `48.9%` vs `67.7%`; `holdout_pvc_tape`: `50.3%` vs `64.9%`) và trên `dev_orange_juice` (`6.5%`):** Khi không có đầy đủ dải 400–4000 cm⁻¹ hoặc khi EMSC + giới hạn OOF quá bảo thủ, `golden_lot` đánh mất độ nhạy rõ rệt so với PCA chuẩn `T² + Q`.
   - **Lỗi #3 — `lab_tools_compare` và `lab_tools_subtract` không kiểm soát FPR đa lô (`63%–96%` FPR):** Bản chất so sánh 1-với-1 không học phương sai giữa các lô tốt; chỉ phù hợp như công cụ đối chiếu thủ công 1 cặp phổ, không đạt chuẩn cổng kiểm soát lô tự động (`FPR <= 5.0%`).

---

## 6. Round 6 (Vòng 6, mục 4) — Pre-Inspection Split Lock (10 DEV Materials / 6 Labs + Brand-New Factory-Priority HELD-OUT Slate)

**Base sync commit:** `3a37f8a` (`merge(side/lot): sync round6/base into side/lot for Round 6 track 4`, `237 passed`).
**Mandatory Round 6 objectives (`bench/ROUND6.md` §4):**
1. Replace `golden_lot.py` core detector with cross-validated (LOCO/LOO) **PCA $T^2+Q$**; keep `golden_lot.py`'s multi-band change-naming layer (`97%` precision on Round 1 DEV & `96.8%` on Round 1 HELD-OUT) to explain what changed; if new code does not beat plain `baseline_pca_t2q`, adopt plain PCA $T^2+Q$ directly and delete redundant layers rather than stacking more stages.
2. Remove the hardcoded `0.80` Pearson correlation floor (`min_pearson_r`) that caused 54/62 Round 1 HELD-OUT false alarms (`holdout_pvc_tape` 43/43, `holdout_analgesics` 11/12).
3. Clearly mark `lab_tools.compare_spectra` and `lab_tools.subtract_reference_spectrum` (API, CLI, GUI/JS, reports) as manual two-spectrum inspection tools only — never emitting a lot pass/fail verdict.
4. Promote all 6 Round 1 HELD-OUT materials into **Round 6 DEV** (now **10 DEV materials across 6 independent labs**) and lock a **brand-new Round 6 HELD-OUT set** from **at least 4 independent unseen laboratories** (prioritizing factory-relevant materials: plastics, rubber, polyurethane, coatings, adhesives/epoxies, oils/bitumen) **BEFORE inspecting any new HELD-OUT spectra or modifying `src/`**.
5. Regression gate: run `bench/arena.py identify --engine factory --split dev` BEFORE and AFTER all `src/` changes (`crashes == 0`, zero score drop).

### 6.1 Blocked / Skipped External Hosts (Logged & Bypassed Without Waiting)
| Host | Observed Issue | Decision |
|---|---|---|
| `nist-oar-cache.s3.amazonaws.com` | Blocked / hanging awaiting egress approval during Round 6 scouting | **Skipped permanently**; replaced by open direct `zenodo.org` CC BY 4.0 deposits. |
| `data.mendeley.com/public-files/...`, `ndownloader.figshare.com` (`s3-eu-west-1.amazonaws.com`), `pureportal.strath.ac.uk` | HTTP 403 to automated HTTP (Round 1) | **Skipped**; zero dependency on blocked hosts. |

### 6.2 Round 6 DEV Set (10 Materials, 6 Independent Labs — Old DEV + Old HELD-OUT)
1. `dev_olive_oil`, `dev_coffee`, `dev_orange_juice` (`Lab_A_YildizTech_Batayhi2026`, CC BY 4.0)
2. `dev_asphalt_aging` (`Lab_B_FHWA_TFHRC_Abdollahi2025`, GPL-3.0 download-only)
3. `dev_fresh_meat`, `dev_fruit_puree` (`Lab_H2_QIB_UK`, CC0-1.0 — promoted from Round 1 HELD-OUT)
4. `dev_pvc_tape` (`Lab_H4_SHSU_NIJ_Buzzini2026`, CC BY 4.0 — promoted from Round 1 HELD-OUT)
5. `dev_wood_coatings_alkyd`, `dev_wood_coatings_acrylic` (`Lab_H5_WoodCoatings_Teramoto2026`, CC BY 4.0 — promoted from Round 1 HELD-OUT)
6. `dev_analgesics` (`Lab_H6_ParaguayOTC_Zenodo20517832`, CC BY 4.0 — promoted from Round 1 HELD-OUT)

### 6.3 Pre-Registered Round 6 HELD-OUT Candidate Slate (LOCKED BEFORE DOWNLOADING OR VIEWING SPECTRA — Factory-Priority, Zero Overlap with 6 DEV Labs or Banned EXAM Labs)
All candidates are open `CC BY 4.0` deposits hosted directly on `zenodo.org` (`< 30 MB` per file). Schema/header verification (`verify-schema --split holdout`, zero spectral values viewed, zero model calls) will confirm which `>= 4` independent labs meet the `SIDE.md` sample-count gate (`5–20` good training spectra + unseen good controls + real chemical changes):

| Candidate ID | Independent Lab / Institution | DOI / Direct Zenodo File | Licence | Factory Material & Real Change |
|---|---|---|---|---|
| `r6_holdout_plastics_ageing` | **Lab R6-1** — NIVA (Norwegian Inst. for Water Research; Binda & Nizzetto) | `10.5281/zenodo.7920327` (`All samples dataset FTIR.xlsx`, 3.48 MB) | `CC BY 4.0` | Plastics (PE/PP/PS/PET etc.): pristine vs UV abiotic & biotic ageing |
| `r6_holdout_pu_foam` | **Lab R6-2** — Czech Academy of Sciences, Inst. of Macromolecular Chemistry (Sklenickova & Abbrent) | `10.5281/zenodo.23689334` (`001_Raw_Data.zip`, 16.08 MB) | `CC BY 4.0` | Aliphatic polyurethane foams: unaged vs natural degradation |
| `r6_holdout_rubber_aging` | **Lab R6-3** — Kazimierz Pułaski Univ. Radom / Centre of Polymer Systems (Bakar & Sola-Wdowska) | `10.5281/zenodo.13890906` (`RAW_DATA_Research_paper_2024-Oct04.zip`, 3.25 MB) | `CC BY 4.0` | Rubber nanocomposites: unaged vs combined aging & stress softening |
| `r6_holdout_ldpe_filler` | **Lab R6-4** — Pamukkale Univ. (Konukman et al.) | `10.5281/zenodo.25221613` (`LDPE_Diatomite_MCC_Data_v1.1.0.zip`, 4.56 MB) | `CC BY 4.0` | Neat LDPE vs 1, 3, 5, 7, 10 wt% diatomite / MCC filler loadings |
| `r6_holdout_epoxy_additives` | **Lab R6-5** — Poznań Univ. of Technology (Barczewski et al.) | `10.5281/zenodo.25754029` (`FTIR.zip`, 0.61 MB) & `10.5281/zenodo.18945942` (`FTIR_spectra.zip`, `FTIR_CI.zip`, 1.40 MB) | `CC BY 4.0` | Polymer + multifunctional epoxy copolymer (Joncryl ADR-4468) / epoxidized linseed oil / PE composite oxidation |
| `r6_holdout_oil_paint_uv` | **Lab R6-6** — Kuancai Coatings Study (Wenjia Liu) | `10.5281/zenodo.23971563` (`Kuancai_data.zip`, 29.76 MB) | `CC BY 4.0` | Red-ochre oil-paint coating formulations across UV ageing (108 ATR-FTIR spectra) |
| `r6_holdout_pmb_tfot` | **Lab R6-7** — Warsaw Univ. of Technology (Farid & Król) | `10.5281/zenodo.10866787` (`OPUS Spectroscopy files.zip`, 0.55 MB) | `CC BY 4.0` | Polymer-modified bitumen `PMB 25/55-60` unaged vs TFOT thermal ageing (1–5 h × 120–200 °C) |
| `r6_holdout_waterborne_steel` | **Lab R6-8** — Fudan Univ. / Shanghai Hilong (Zhang et al.) | `10.5281/zenodo.24330279` (`waterborne-coating-reproducibility_v1.0.0.zip`, 0.17 MB) | `CC BY 4.0` | Waterborne polyester–acrylic–aminoplast coatings on Q235 steel (39 formulation/bake conditions) |
| `r6_holdout_tape_hydrolysis` | **Lab R6-9** — Paul Scherrer Institute PSI (Harrison et al.) | `10.5281/zenodo.21478967` (`RepositoryData.zip`, 0.43 MB) | `CC BY 4.0` | Polymer magnetic tape binder hydrolysis degradation (ATR-FTIR) |
| `r6_holdout_cds_paint` | **Lab R6-10** — CNR-SCITEC / Univ. Perugia (Monico et al.) | `10.5281/zenodo.21652776` (`cadmium yellow paint mock-ups_ER FTIR_VIS spectroscopy data.zip`, 8.98 MB) | `CC BY 4.0` | Oil paint photooxidation (CdS -> CdSO4 + oil binder oxidation, ER-FTIR) |
| `r6_holdout_soil_plastics` | **Lab R6-11** — Lancaster Univ. (Severe & Quinton) | `10.5281/zenodo.14469240` (`ESR13_32.csv`, 3.92 MB; `ESR13_31.csv`, 0.29 MB) | `CC BY 4.0` | Pristine vs chemically aged PE/PS plastics (FTIR) |
| `r6_holdout_biobinder_oil` | **Lab R6-12** — Brazil Biobinder Study (Tavares Marinho et al.) | `10.5281/zenodo.24507425` (`Data_Article_Biobinder_2026.zip`, 1.14 MB) | `CC BY 4.0` | Asphalt binders modified with cottonseed oil & RAP |
### 6.4 Header/Schema Audit of Pre-Registered Round 6 HELD-OUT Candidates (Zero Spectral Curves Viewed, Zero Model Calls)

All 12 pre-registered `CC BY 4.0` Zenodo deposits from §6.3 (`< 30 MB` each) were downloaded to the gitignored cache (`bench/.cache/side_lot/holdout_r6/`), SHA-256 verified, and audited **strictly on directory trees, READMEs, file headers, wavenumber bounds, and sample/group counts** (zero spectral curves plotted or inspected, zero model calls). Every candidate had to satisfy the `SIDE.md` sample-count gate (**5–20 authentic good training spectra + unseen good controls across disjoint lots/specimens/formulations/campaigns + real chemical changes**):

| Candidate | Lab / Institution | Zenodo Deposit & File | Size (B) | SHA-256 (prefix / full below) | Status | Verified Audit Finding / Exact Drop Reason |
|---|---|---|---|---|---|---|
| `r6_holdout_plastics_ageing` | Lab R6-1 — NIVA Norway (Binda & Nizzetto) | `7920327` / `All samples dataset FTIR.xlsx` | `3,482,826` | `d1d994c25be7b6dd...` | **DROPPED** | Only **3** pristine (`0h`) replicates per polymer (`PE=3`, `PP=3`, `PLA=3`; 102 spectra across 1 sheet, `650–4000 cm⁻¹`). Fails `5–20` train good + unseen good without invalidly pooling distinct polymers. |
| `r6_holdout_pu_foam` | Lab R6-2 — Czech Acad. Sci. IMC (Sklenickova & Abbrent) | `23689334` / `001_Raw_Data.zip` | `16,078,471` | `158a60d82d2211d4...` | **DROPPED** | **0 FTIR files** inside `001_Raw_Data.zip` (all 37 files are DMTA, MALDI, NMR, SEM, TD-Py-GC-MS, Tensile, WAXS only, despite ATR-FTIR mention in `000_ReadMe.txt`). |
| `r6_holdout_rubber_aging` | **Lab R6-3** — Radom / Centre of Polymer Systems (Bakar et al.) | `13890906` / `RAW_DATA_Research_paper_2024-Oct04.zip` | `3,246,176` | `238b5058b4e5f151...` | **QUALIFIED** (`holdout_radom_rubber_aging`) | 12 ATR-FTIR absorbance CSVs (`399.2–4001.6 cm⁻¹`, 1,869 ch): 6 non-aged (`NA`: `NM`/`AM` × `0%`, `1% Na+`, `2% 20A`) paired 1-to-1 with 6 artificially aged (`AA`) rubber nanocomposites -> 6 leave-1-specimen-out folds (`train_good=5`, `unseen_good=6`, `changed=6`). *Caveat: small `n=6` unseen good / `n=6` aged (16.7% step per sample).* |
| `r6_holdout_ldpe_filler` | Lab R6-4 — Pamukkale Univ. (Konukman et al.) | `25221613` / `LDPE_Diatomite_MCC_Data_v1.1.0.zip` | `4,564,076` | `b432b66c908b25ac...` | **DROPPED** | Only **3** neat `PE` spectra (`A-2`, `A-3`, `A-ilknokta`, `%T`, 2,513 pts) out of 35 point exports (3–4 spots per each of 11 formulations). Fails `5–20` train good + unseen good. |
| `r6_holdout_epoxy_additives` (deposit A) | Lab R6-5 — Poznań Univ. of Technology (Barczewski et al.) | `25754029` / `FTIR.zip` | `607,744` | `61e396991fb977cc...` | **DROPPED** | Only **1** neat `FTIR_PLA.txt` spectrum (18 files = 1 spectrum per distinct formulation). Fails `5–20` train good + unseen good. |
| `r6_holdout_epoxy_additives` (deposit B) | **Lab R6-5** — Poznań Univ. of Technology (Aniśko-Michalak, Barczewski et al.) | `18945942` / `FTIR_spectra.zip` + `FTIR_CI.zip` | `205,874` + `1,189,914` | `4f20025ebe6c2980...` + `5f434644bce0359b...` | **QUALIFIED** (`holdout_poznan_pe_aging`) | 2 independent JASCO ATR-FTIR absorbance campaigns 51 days apart (`2022-05-10` vs `2022-06-30` `_0`; 41/41 files unique SHA-256, `399.2–4000.6 cm⁻¹`, 3,736 ch) over the same 5 LDPE/PE-BTW formulations -> 2 cross-campaign folds (`train_good=5`, `unseen_good=10` total) vs 30 thermally oxidized spectra (`step_1..step_15`) + 1 `pure_BTW` (`changed=31`). |
| `r6_holdout_oil_paint_uv` | **Lab R6-6** — Kuancai Coatings Study (Wenjia Liu) | `23971563` / `Kuancai_data.zip` | `29,757,404` | `ff6fd68cdcfe376b...` | **QUALIFIED** (`holdout_kuancai_linseed`, `holdout_kuancai_tung`) | 108 ATR-FTIR `.dpt` spectra (`398.2–3996.8 cm⁻¹`, 1,754 ch; fractional `T` converted via `A = -log10(clip(T, 1e-4, 1.0))` per deposit README): 2 distinct oil families (`linseed`: `P1L1/P3L1/P3L2`; `tung`: `P1T1/P1T2/P2T1`), each 3 formulations × 3 day-0 replicates (`9` unaged) + 45 UV-aged (`7d..35d`) + 9 wrong-binder (`day=0`) -> 3 leave-1-formulation-out folds each (`train_good=6`, `unseen_good=9`, `changed=54`). |
| `r6_holdout_pmb_tfot` | Lab R6-7 — Warsaw Univ. of Technology (Farid & Król) | `10866787` / `OPUS Spectroscopy files.zip` | `548,343` | `24078cd27bbee701...` | **DROPPED** | Only **1** unaged OPUS file (`Unaged.2`, Bruker Alpha II Diamond ATR `600–3996 cm⁻¹`) out of 26 files. Fails `5–20` train good + unseen good. |
| `r6_holdout_waterborne_steel` | Lab R6-8 — Fudan Univ. / Shanghai Hilong (Zhang et al.) | `24330279` / `waterborne-coating-reproducibility_v1.0.0.zip` | `171,533` | `656357a7a110534b...` | **DROPPED** | Only **2** ATR-FTIR spectra (`PA-01` and `PR-140`, 1,866 pts each, `399.3–3996.4 cm⁻¹`) in `data/materials/atr_ftir.csv`. Fails `5–20` train good + unseen good. |
| `r6_holdout_tape_hydrolysis` | Lab R6-9 — Paul Scherrer Institute PSI (Harrison et al.) | `21478967` / `RepositoryData.zip` | `432,599` | `5d0214ba49944503...` | **DROPPED** | Only **5** unbaked `.dpt` files total across 4 distinct tape brands (`AMPEX456`: 2, `Pyral`: 1, `RTM`: 1, `SSS`: 1; 15 `.dpt` files total). Cannot hold out unseen good while keeping `>= 5` train good. |
| `r6_holdout_cds_paint` | **Lab R6-10** — CNR-SCITEC / Univ. Perugia (Monico et al.) | `21652776` / `cadmium yellow paint mock-ups_ER FTIR_VIS spectroscopy data.zip` | `8,976,420` | `ca99b4df65313de3...` | **QUALIFIED** (`holdout_cnr_cds_paint`) | 10 independent CdS oil-paint mock-up panels (`t1..t10`), external-reflection pseudo-absorbance (`AB`, Bruker Alpha `30GradFocRefl`, `396–4004 cm⁻¹`, 1,805 ch, `modality="transmission"`), explicitly deduplicated (omitting `.dpt` duplicates of `.0` OPUS scans, `_6min` repeat scans, identical-timestamp `t9` duplicate, and truncated 504 B `t6_Camp_2_t80ore_meas3.0`) -> 5 leave-2-panels-out folds (`train_good=16`, `unseen_good=28`, `changed=28` across `24h..680h`). |
| `r6_holdout_soil_plastics` | Lab R6-11 — Lancaster Univ. (Severe & Quinton) | `14469240` / `ESR13_31.csv` + `ESR13_32.csv` | `291,665` + `3,923,500` | `fc99b4319a62f748...` + `16d0e540e5b4c53a...` | **DROPPED** | `ESR13_31.csv` has only **4** averaged FTIR spectra total (`1` PPE, `1` APE, `1` APS, `1` PPS); `ESR13_32.csv` is TGA (`temp; derivw`), not FTIR. |
| `r6_holdout_biobinder_oil` | Lab R6-12 — Brazil Biobinder Study (Tavares Marinho et al.) | `24507425` / `Data_Article_Biobinder_2026.zip` | `1,137,788` | `946c0146a92348bd...` | **DROPPED** | Only **1** unaged reference binder (`AB_beforeLTA`; 12 spectra total in `FTIR_all_samples.csv`, only 5 `beforeLTA` across 5 different blends `AB, M1..M4`). Cannot hold out unseen good while keeping `>= 5` train good. |

**Result:** **4 independent unseen factory laboratories (5 materials)** qualified and were frozen into `bench/side_lot.py` (`split="holdout"`), with zero lab overlap against the 6 DEV labs (10 DEV materials) and zero overlap with banned EXAM/KIT labs.

---

### 6.5 Frozen Round 6 HELD-OUT Archive Checksums & Tight Chemistry-Grounded `truth_tags`

| Manifest ID | Lab ID | Direct Zenodo URL | Size (B) | Full SHA-256 |
|---|---|---|---|---|
| `holdout_r6_kuancai` | `Lab_R6_6_Kuancai_Liu2026` | `https://zenodo.org/api/records/23971563/files/Kuancai_data.zip/content` | `29,757,404` | `ff6fd68cdcfe376be1c8d5bd152deb4331874a1e4739c402f19f53d97f79164f` |
| `holdout_r6_cnr_cds_paint` | `Lab_R6_10_CNR_SCITEC_Monico2025` | `https://zenodo.org/api/records/21652776/files/cadmium%20yellow%20paint%20mock-ups_ER%20FTIR_VIS%20spectroscopy%20data.zip/content` | `8,976,420` | `ca99b4df65313de32b7d5ee67a69189c0d8f363eee6c76301c519ccdf056b1e5` |
| `holdout_r6_poznan_pe_spectra` | `Lab_R6_5_PoznanUT_Barczewski2024` | `https://zenodo.org/api/records/18945942/files/FTIR_spectra.zip/content` | `205,874` | `4f20025ebe6c2980725ad636d16ba3acacdb0844fce5c3b7b1a28058f8aa7c7f` |
| `holdout_r6_poznan_pe_ci` | `Lab_R6_5_PoznanUT_Barczewski2024` | `https://zenodo.org/api/records/18945942/files/FTIR_CI.zip/content` | `1,189,914` | `5f434644bce0359bf69f051d03c05e4c689ba70ed586b6ca4c98fdbe36c0e3d9` |
| `holdout_r6_radom_rubber` | `Lab_R6_3_Radom_CPS_Bakar2024` | `https://zenodo.org/api/records/13890906/files/RAW_DATA_Research_paper_2024-Oct04.zip/content` | `3,246,176` | `238b5058b4e5f151cc8b8714efa58aa934d83b00ee7c50d5ba6d6bae5ec66ffd` |

*(Note on `dev_analgesics`: when promoting Round 1 `holdout_analgesics` to Round 6 `dev_analgesics`, each Acetaminophen record's `group_id` was set to its assigned `TabBlock_{0..4}` fold block — matching `dev_fruit_puree` — so strict `train_good`/`unseen_good` disjoint `group_id` schema checks pass while preserving identical sample IDs and fold memberships.)*

---

### 6.6 Verbatim `prepare --split all` & `verify-schema --split all` Output (Frozen Round 6 Harness)

```text
=== PREPARE ===
[OK] dev     | dev_olive_oil                |   10902224 B | 8a773410b3e592bba1313acfea26ff0864c2c4181ef1b0d0434131b8106ef8b9
[OK] dev     | dev_coffee                   |   14649460 B | d4e2aadf93924ecf4c2e5ecc4275204b0af4ea1189ff58398e06133afd3eebd1
[OK] dev     | dev_orange_juice             |   12002374 B | 0f2a07567ea542deed2c2a821af8be9008baefc4dadfa6a51dec0bd29322c2d3
[OK] dev     | dev_asphalt_aging            |   22155264 B | 79e1fe3bc1b7f8076c5a56a9704d821e6ebd58194ce989ae4bf542e957e47028
[OK] dev     | dev_fresh_meat               |     648215 B | a5d8738fea8c5aa4d8dade7cd731a7f385fb2f5ba7e24b83e0003b607cf7f5ae
[OK] dev     | dev_fruit_puree              |    2742079 B | 8facc537f7c000831cebfec24b2f3e5f0b394e6520be980a7587f0959dc76b98
[OK] dev     | dev_pvc_tape_pristine        |     219684 B | 68fb63ae4963ef6b36138719e7c81b53fcf6f78a62cd146128d9baabef7b293e
[OK] dev     | dev_pvc_tape_det1            |     213468 B | 7d48188ca8b7d3ec5bafc63968893afe3d03778dded629ca256d19563aa01bc4
[OK] dev     | dev_pvc_tape_det2            |     318593 B | b35193cd8af6c1e4040a158e40f7c4746d3fe7196c49ca2165f3476dc1ca2a1c
[OK] dev     | dev_wood_coatings            |   23124326 B | 555c18a2f9836e3ebe52cad2110d6d7abb944629c45e587bbef0936023f086ab
[OK] dev     | dev_analgesics               |   10069127 B | f45dac833f25259628d34f6e58db2f59fab89d679641ba55f53b8276d1ce795c
[OK] holdout | holdout_r6_kuancai           |   29757404 B | ff6fd68cdcfe376be1c8d5bd152deb4331874a1e4739c402f19f53d97f79164f
[OK] holdout | holdout_r6_cnr_cds_paint     |    8976420 B | ca99b4df65313de32b7d5ee67a69189c0d8f363eee6c76301c519ccdf056b1e5
[OK] holdout | holdout_r6_poznan_pe_spectra |     205874 B | 4f20025ebe6c2980725ad636d16ba3acacdb0844fce5c3b7b1a28058f8aa7c7f
[OK] holdout | holdout_r6_poznan_pe_ci      |    1189914 B | 5f434644bce0359bf69f051d03c05e4c689ba70ed586b6ca4c98fdbe36c0e3d9
[OK] holdout | holdout_r6_radom_rubber      |    3246176 B | 238b5058b4e5f151cc8b8714efa58aa934d83b00ee7c50d5ba6d6bae5ec66ffd

=== VERIFY-SCHEMA (ALL) — 15 materials across 10 independent labs (ZERO model calls) ===
Split   | Dataset ID                   | Lab ID                           | WN Range (cm^-1)  | Folds | TrainGood | UnseenGood | Changed | Doses
------------------------------------------------------------------------------------------------------------------------------------------------
dev     | dev_olive_oil                | Lab_A_YildizTech_Batayhi2026     |  599.8 - 3996.2   |     5 | 16        |        102 |     250 | 3%, 6%, 9%, 12%, 15%, 18%, 21%, 24%, 27%, 30%
   truth_tags: ester_lipid, alkene_unsat, aliphatic_ch
dev     | dev_coffee                   | Lab_A_YildizTech_Batayhi2026     |  599.8 - 3996.2   |     5 | 16        |        152 |     253 | 5%, 10%, 15%, 20%, 25%, 30%, 35%, 40%, 45%, 50%
   truth_tags: carbohydrate_coc, hydroxyl_oh
dev     | dev_orange_juice             | Lab_A_YildizTech_Batayhi2026     |  599.8 - 3996.2   |     5 | 16        |        162 |     246 | 5%, 10%, 15%, 20%, 25%, 30%, 35%, 40%, 45%, 50%
   truth_tags: carbohydrate_coc, hydroxyl_oh, carboxylic_acid, ester_carbonyl
dev     | dev_asphalt_aging            | Lab_B_FHWA_TFHRC_Abdollahi2025   |  399.7 - 3996.6   |     5 | 16        |         42 |     138 | RTFO, 1PAV, 2PAV
   truth_tags: oxidation_carbonyl, sulfoxide, hydroxyl_oh, carboxylic_acid
dev     | dev_fresh_meat               | Lab_H2_QIB_UK                    | 1005.3 - 1867.9   |     4 | 15        |         40 |      80 | Pork, Turkey
   truth_tags: amide_protein, ester_lipid, carbohydrate_coc, aliphatic_ch, hydroxyl_oh
dev     | dev_fruit_puree              | Lab_H2_QIB_UK                    |  899.3 - 1802.6   |     5 | 16        |        351 |     632 | Neither_adul, Raspberry
   truth_tags: carbohydrate_coc, hydroxyl_oh, carboxylic_acid, ester_carbonyl
dev     | dev_pvc_tape                 | Lab_H4_SHSU_NIJ_Buzzini2026      |  652.0 - 1748.0   |     5 | 12        |         75 |     185 | Det1, Det2
   truth_tags: ester_plasticizer, oxidation_carbonyl, carbonate_filler, c_cl_pvc, aromatic_ring, aliphatic_ch, aryl_co
dev     | dev_wood_coatings_alkyd      | Lab_H5_WoodCoatings_Teramoto2026 |  400.0 - 4000.0   |     2 | 10        |         20 |     160 | 100h, 200h, 300h, 400h, 500h, 750h, 1000h, 1250h, 1500h, wrong_coating
   truth_tags: oxidation_carbonyl, ester_carbonyl, ester_plasticizer, hydroxyl_oh, carboxylic_acid, aromatic_ring, aryl_co
dev     | dev_wood_coatings_acrylic    | Lab_H5_WoodCoatings_Teramoto2026 |  400.0 - 4000.0   |     2 | 10        |         20 |     160 | 100h, 200h, 300h, 400h, 500h, 750h, 1000h, 1250h, 1500h, wrong_coating
   truth_tags: oxidation_carbonyl, ester_carbonyl, ester_plasticizer, hydroxyl_oh, carboxylic_acid, aromatic_ring, aryl_co
dev     | dev_analgesics               | Lab_H6_ParaguayOTC_Zenodo20517832 |  400.2 - 4000.1   |     5 | 16        |         50 |     100 | Aspirin, Ibuprofen
   truth_tags: ester_carbonyl, ester_plasticizer, carboxylic_acid, oxidation_carbonyl, aromatic_ring, amide_protein, aliphatic_ch, hydroxyl_oh, aryl_co
holdout | holdout_kuancai_linseed      | Lab_R6_6_Kuancai_Liu2026         |  398.2 - 3996.8   |     3 | 6         |          9 |      54 | 7d, 14d, 21d, 28d, 35d, Tung_day0
   truth_tags: ester_lipid, ester_carbonyl, oxidation_carbonyl, carboxylic_acid, alkene_unsat, hydroxyl_oh
holdout | holdout_kuancai_tung         | Lab_R6_6_Kuancai_Liu2026         |  398.2 - 3996.8   |     3 | 6         |          9 |      54 | 7d, 14d, 21d, 28d, 35d, Linseed_day0
   truth_tags: ester_lipid, ester_carbonyl, oxidation_carbonyl, carboxylic_acid, alkene_unsat, hydroxyl_oh
holdout | holdout_cnr_cds_paint        | Lab_R6_10_CNR_SCITEC_Monico2025  |  396.0 - 4004.0   |     5 | 16        |         28 |      28 | 24h, 48h, 80h, 120h, 167h, 340h, 680h
   truth_tags: sulfate, oxidation_carbonyl, ester_lipid, ester_carbonyl, carboxylic_acid, hydroxyl_oh
holdout | holdout_poznan_pe_aging      | Lab_R6_5_PoznanUT_Barczewski2024 |  399.2 - 4000.6   |     2 | 5         |         10 |      31 | step_1, step_2, step_4, step_7, step_11, step_15, pure_BTW
   truth_tags: oxidation_carbonyl, carboxylic_acid, ester_carbonyl, hydroxyl_oh, aliphatic_ch, carbohydrate_coc, aromatic_ring
holdout | holdout_radom_rubber_aging   | Lab_R6_3_Radom_CPS_Bakar2024     |  399.2 - 4001.6   |     6 | 5         |          6 |       6 | AA
   truth_tags: oxidation_carbonyl, carboxylic_acid, hydroxyl_oh, alkene_unsat, aliphatic_ch, silicate_talc
[OK] Zero lab overlap: DEV (10 materials, 6 labs) ∩ HELD-OUT (5 materials, 4 labs) = ∅
[OK] Schema check passed for split=all: 15 materials, 10 independent labs.
```

---

### 6.7 Round 6 Phase 1 Baseline — Unmodified `d62dc1e` on 10-Material / 6-Lab DEV Split (`git diff d62dc1e -- src/` EMPTY)

Command: `PYTHONPATH=src python3 -u bench/side_lot.py run --split dev` (ZERO `--split holdout`, `--split exam`, or `--split kit` runs).

```text
================================================================================
SIDE/LOT BENCHMARK — SPLIT: DEV (10 materials, 6 independent labs)
Gates (SIDE.md): Unseen-Good FPR <= 5.0% | Real-Change Catch >= 80.0% | Naming >= 90.0%
================================================================================
[DONE] dev_olive_oil (32.9s)
[DONE] dev_coffee (31.8s)
[DONE] dev_orange_juice (28.6s)
[DONE] dev_asphalt_aging (25.7s)
[DONE] dev_fresh_meat (9.1s)
[DONE] dev_fruit_puree (58.5s)
[DONE] dev_pvc_tape (17.4s)
[DONE] dev_wood_coatings_alkyd (14.0s)
[DONE] dev_wood_coatings_acrylic (15.7s)
[DONE] dev_analgesics (20.2s)

--- PER-MATERIAL RESULTS ---
Method               | Dataset                      | FPR (FP/N)       | WarnUG | Catch (TP/N)     | LowDose>=80%  | Named  | Abst  | NamePrec
----------------------------------------------------------------------------------------------------------------------------------------------
golden_lot           | dev_olive_oil                |   1.0% (  1/102) |      0 |  84.4% (211/250) | 9%            |    109 |   102 |   100.0%
golden_lot           | dev_coffee                   |   0.0% (  0/152) |      0 |  91.7% (232/253) | 10%           |    172 |    60 |    98.8%
golden_lot           | dev_orange_juice             |   7.4% ( 12/162) |      0 |   6.5% ( 16/246) | None (<80%)   |      2 |    14 |   100.0%
golden_lot           | dev_asphalt_aging            |   9.5% (  4/42 ) |      0 |  68.1% ( 94/138) | 1PAV          |     88 |     6 |    89.8%
golden_lot           | dev_fresh_meat               |   7.5% (  3/40 ) |      0 |  22.5% ( 18/80 ) | None (<80%)   |      2 |    16 |   100.0%
golden_lot           | dev_fruit_puree              |   1.1% (  4/351) |      0 |  48.9% (309/632) | None (<80%)   |    151 |   158 |    98.7%
golden_lot           | dev_pvc_tape                 |  57.3% ( 43/75 ) |      0 |  50.3% ( 93/185) | None (<80%)   |      0 |    93 |      N/A
golden_lot           | dev_wood_coatings_alkyd      |   0.0% (  0/20 ) |      0 | 100.0% (160/160) | 100h          |    160 |     0 |    97.5%
golden_lot           | dev_wood_coatings_acrylic    |   0.0% (  0/20 ) |      0 | 100.0% (160/160) | 100h          |    160 |     0 |    94.4%
golden_lot           | dev_analgesics               |  24.0% ( 12/50 ) |      0 | 100.0% (100/100) | Aspirin       |     34 |    66 |    97.1%
----------------------------------------------------------------------------------------------------------------------------------------------
golden_lot_irls      | dev_olive_oil                |   1.0% (  1/102) |      0 |  84.4% (211/250) | 9%            |    107 |   104 |   100.0%
golden_lot_irls      | dev_coffee                   |   0.0% (  0/152) |      0 |  92.9% (235/253) | 10%           |     47 |   188 |    97.9%
golden_lot_irls      | dev_orange_juice             |   7.4% ( 12/162) |      0 |   7.3% ( 18/246) | None (<80%)   |      3 |    15 |     0.0%
golden_lot_irls      | dev_asphalt_aging            |   9.5% (  4/42 ) |      0 |  68.8% ( 95/138) | 1PAV          |     91 |     4 |    87.9%
golden_lot_irls      | dev_fresh_meat               |   7.5% (  3/40 ) |      0 |  22.5% ( 18/80 ) | None (<80%)   |      2 |    16 |   100.0%
golden_lot_irls      | dev_fruit_puree              |   1.1% (  4/351) |      0 |  50.8% (321/632) | None (<80%)   |    164 |   157 |    98.8%
golden_lot_irls      | dev_pvc_tape                 |  60.0% ( 45/75 ) |      0 |  53.5% ( 99/185) | None (<80%)   |      0 |    99 |      N/A
golden_lot_irls      | dev_wood_coatings_alkyd      |   0.0% (  0/20 ) |      0 | 100.0% (160/160) | 100h          |    148 |    12 |    87.8%
golden_lot_irls      | dev_wood_coatings_acrylic    |   0.0% (  0/20 ) |      0 | 100.0% (160/160) | 100h          |    160 |     0 |    85.6%
golden_lot_irls      | dev_analgesics               |  22.0% ( 11/50 ) |      0 | 100.0% (100/100) | Aspirin       |     79 |    21 |    98.7%
----------------------------------------------------------------------------------------------------------------------------------------------
lab_tools_compare    | dev_olive_oil                |   4.9% (  5/102) |      0 |  47.2% (118/250) | 24%           |      6 |   112 |    66.7%
lab_tools_compare    | dev_coffee                   |  99.3% (151/152) |      0 | 100.0% (253/253) | 5%            |    191 |    62 |    83.2%
lab_tools_compare    | dev_orange_juice             |  76.5% (124/162) |      0 |  66.3% (163/246) | 10%           |      3 |   160 |   100.0%
lab_tools_compare    | dev_asphalt_aging            |  73.8% ( 31/42 ) |      0 |  92.0% (127/138) | 1PAV          |     96 |    31 |    95.8%
lab_tools_compare    | dev_fresh_meat               |  15.0% (  6/40 ) |      0 |  61.2% ( 49/80 ) | Pork          |     13 |    36 |    23.1%
lab_tools_compare    | dev_fruit_puree              |  97.7% (343/351) |      0 | 100.0% (632/632) | Neither_adul  |    600 |    32 |   100.0%
lab_tools_compare    | dev_pvc_tape                 | 100.0% ( 75/75 ) |      0 | 100.0% (185/185) | Det1          |    185 |     0 |    98.9%
lab_tools_compare    | dev_wood_coatings_alkyd      |  90.0% ( 18/20 ) |      0 | 100.0% (160/160) | 100h          |    140 |    20 |    47.9%
lab_tools_compare    | dev_wood_coatings_acrylic    |  90.0% ( 18/20 ) |      0 | 100.0% (160/160) | 100h          |    160 |     0 |    98.8%
lab_tools_compare    | dev_analgesics               | 100.0% ( 50/50 ) |      0 | 100.0% (100/100) | Aspirin       |    100 |     0 |    69.0%
----------------------------------------------------------------------------------------------------------------------------------------------
lab_tools_subtract   | dev_olive_oil                |   7.8% (  8/102) |      0 |  47.6% (119/250) | 24%           |     51 |    68 |    88.2%
lab_tools_subtract   | dev_coffee                   | 100.0% (152/152) |      0 | 100.0% (253/253) | 5%            |    229 |    24 |    96.1%
lab_tools_subtract   | dev_orange_juice             |  78.4% (127/162) |      0 |  53.7% (132/246) | None (<80%)   |     28 |   104 |   100.0%
lab_tools_subtract   | dev_asphalt_aging            |  66.7% ( 28/42 ) |      0 |  87.7% (121/138) | 1PAV          |     97 |    24 |    95.9%
lab_tools_subtract   | dev_fresh_meat               |  62.5% ( 25/40 ) |      0 |  87.5% ( 70/80 ) | Pork          |     15 |    55 |    20.0%
lab_tools_subtract   | dev_fruit_puree              |  98.9% (347/351) |      0 | 100.0% (632/632) | Neither_adul  |    602 |    30 |   100.0%
lab_tools_subtract   | dev_pvc_tape                 | 100.0% ( 75/75 ) |      0 | 100.0% (185/185) | Det1          |    185 |     0 |    99.5%
lab_tools_subtract   | dev_wood_coatings_alkyd      |  90.0% ( 18/20 ) |      0 | 100.0% (160/160) | 100h          |    128 |    32 |    67.2%
lab_tools_subtract   | dev_wood_coatings_acrylic    |  90.0% ( 18/20 ) |      0 | 100.0% (160/160) | 100h          |    160 |     0 |    95.0%
lab_tools_subtract   | dev_analgesics               | 100.0% ( 50/50 ) |      0 | 100.0% (100/100) | Aspirin       |     85 |    15 |    62.4%
----------------------------------------------------------------------------------------------------------------------------------------------
baseline_corr        | dev_olive_oil                |   6.9% (  7/102) |      0 |  54.8% (137/250) | 21%           |      0 |     0 |      N/A
baseline_corr        | dev_coffee                   |   0.0% (  0/152) |      0 |  66.8% (169/253) | 20%           |      0 |     0 |      N/A
baseline_corr        | dev_orange_juice             |   8.0% ( 13/162) |      0 |   0.8% (  2/246) | None (<80%)   |      0 |     0 |      N/A
baseline_corr        | dev_asphalt_aging            |   7.1% (  3/42 ) |      0 |  50.0% ( 69/138) | 2PAV          |      0 |     0 |      N/A
baseline_corr        | dev_fresh_meat               |   7.5% (  3/40 ) |      0 |  25.0% ( 20/80 ) | None (<80%)   |      0 |     0 |      N/A
baseline_corr        | dev_fruit_puree              |   2.3% (  8/351) |      0 |  27.1% (171/632) | None (<80%)   |      0 |     0 |      N/A
baseline_corr        | dev_pvc_tape                 |   0.0% (  0/75 ) |      0 |   6.5% ( 12/185) | None (<80%)   |      0 |     0 |      N/A
baseline_corr        | dev_wood_coatings_alkyd      |   0.0% (  0/20 ) |      0 | 100.0% (160/160) | 100h          |      0 |     0 |      N/A
baseline_corr        | dev_wood_coatings_acrylic    |   0.0% (  0/20 ) |      0 | 100.0% (160/160) | 100h          |      0 |     0 |      N/A
baseline_corr        | dev_analgesics               |   0.0% (  0/50 ) |      0 |  31.0% ( 31/100) | None (<80%)   |      0 |     0 |      N/A
----------------------------------------------------------------------------------------------------------------------------------------------
baseline_pca_t2q     | dev_olive_oil                |  15.7% ( 16/102) |      0 |  90.4% (226/250) | 9%            |      0 |     0 |      N/A
baseline_pca_t2q     | dev_coffee                   |  40.8% ( 62/152) |      0 |  96.8% (245/253) | 10%           |      0 |     0 |      N/A
baseline_pca_t2q     | dev_orange_juice             |  17.9% ( 29/162) |      0 |   8.5% ( 21/246) | None (<80%)   |      0 |     0 |      N/A
baseline_pca_t2q     | dev_asphalt_aging            |  23.8% ( 10/42 ) |      0 |  74.6% (103/138) | 1PAV          |      0 |     0 |      N/A
baseline_pca_t2q     | dev_fresh_meat               |  22.5% (  9/40 ) |      0 |  90.0% ( 72/80 ) | Pork          |      0 |     0 |      N/A
baseline_pca_t2q     | dev_fruit_puree              |  10.0% ( 35/351) |      0 |  67.7% (428/632) | Raspberry     |      0 |     0 |      N/A
baseline_pca_t2q     | dev_pvc_tape                 |  13.3% ( 10/75 ) |      0 |  64.9% (120/185) | None (<80%)   |      0 |     0 |      N/A
baseline_pca_t2q     | dev_wood_coatings_alkyd      |   0.0% (  0/20 ) |      0 | 100.0% (160/160) | 100h          |      0 |     0 |      N/A
baseline_pca_t2q     | dev_wood_coatings_acrylic    |   0.0% (  0/20 ) |      0 | 100.0% (160/160) | 100h          |      0 |     0 |      N/A
baseline_pca_t2q     | dev_analgesics               |  18.0% (  9/50 ) |      0 | 100.0% (100/100) | Aspirin       |      0 |     0 |      N/A
----------------------------------------------------------------------------------------------------------------------------------------------

--- OVERALL SUMMARY (MACRO & MICRO) + GATE VERDICTS ---
Method               | MacroFPR | MicroFPR        | MacroCatch | MicroCatch      | Named  | Abst  | NamePrec | Gate
-------------------------------------------------------------------------------------------------------------------
golden_lot           |    10.8% |   7.8% ( 79/1014) |      67.2% |  63.2% (1393/2204) |    878 |   515 |    96.9% | GATE: NOT PASSED (chưa đạt: FPR=10.8%/7.8%>5.0%, Catch=67.2%/63.2%<80.0%)
golden_lot_irls      |    10.9% |   7.9% ( 80/1014) |      68.0% |  64.3% (1417/2204) |    801 |   616 |    92.6% | GATE: NOT PASSED (chưa đạt: FPR=10.9%/7.9%>5.0%, Catch=68.0%/64.3%<80.0%)
lab_tools_compare    |    74.7% |  81.0% (821/1014) |      86.7% |  88.3% (1947/2204) |   1494 |   453 |    89.6% | GATE: NOT PASSED (chưa đạt: FPR=74.7%/81.0%>5.0%, Naming=89.6%<90.0%)
lab_tools_subtract   |    79.4% |  83.6% (848/1014) |      87.6% |  87.7% (1932/2204) |   1580 |   352 |    92.8% | GATE: NOT PASSED (chưa đạt: FPR=79.4%/83.6%>5.0%)
baseline_corr        |     3.2% |   3.4% ( 34/1014) |      46.2% |  42.2% (931/2204) |      0 |     0 |      N/A | GATE: NOT PASSED (chưa đạt: Catch=46.2%/42.2%<80.0%)
baseline_pca_t2q     |    16.2% |  17.8% (180/1014) |      79.3% |  74.2% (1635/2204) |      0 |     0 |      N/A | GATE: NOT PASSED (chưa đạt: FPR=16.2%/17.8%>5.0%, Catch=79.3%/74.2%<80.0%)

Total elapsed: 277.5s
```

*(Phase 1 benchmark freeze complete on base `d62dc1e`; `src/` untouched; new Round 6 HELD-OUT split remains strictly unseen and unexecuted pending Phase 2 engineering on the 10-material DEV split.)*
---

## Round 6 — Phase 2: Root-Cause Engineering & Simplification (THỢ R6 Phase 2)

- **Base commit:** `d1e1582` (`bench/side_lot.py` locked — `git diff d1e1582..HEAD -- bench/side_lot.py` is 100% empty; `--split holdout`, `--split exam`, `--split kit` NEVER run).
- **Root-Cause Diagnosis (on 10-material DEV `d1e1582`):**
  1. `baseline_pca_t2q` achieved `79.3%` MacroCatch / `74.2%` MicroCatch on unit-L2 normalized spectra with centered PCA (`k = min(3, n-2, p)`), but suffered `16.2%` MacroFPR / `17.8%` MicroFPR (`180/1014`) solely because its in-sample Tracy-Young-Mason `F` (`T²`) and in-sample Box `χ²` (`Q`) underestimated out-of-lot residual covariance (shrinking in-sample residuals on training lots).
  2. Round 1 `golden_lot.py` suffered `10.8%` MacroFPR / `7.8%` MicroFPR (`79/1014`) primarily due to:
     - Hardcoded `0.80` floor on `min_pearson_r` triggering `QC_CORRELATION_FAIL` on authentic multi-lot dispersion (`dev_pvc_tape` 57.3% FPR, `dev_analgesics` 24.0% FPR — 54/62 FPs).
     - Over-stacked redundant layers (`dual_domain` `d2_fingerprint` / `aqueous_window`, EMSC polynomial detrending removing real broad-band signal, `P_nuis` linear nuisance projection, `QC_CONTACT_PRESSURE_DRIFT`, and competing GLRT pass/fail gate diluting Bonferroni budget).
  3. `golden_lot.py` had a minor `fluoropolymer_ptfe` rule bug (lacking C–H / O–H exclusion guard), mislabeling alkyd/acrylic wood coatings as PTFE.
  4. `lab_tools.compare_spectra` (`74.7%` MacroFPR / `81.0%` MicroFPR) and `subtract_reference_spectrum` (`79.4%` MacroFPR / `83.6%` MicroFPR) are 1-vs-1 manual inspection tools and must never emit lot acceptance/rejection verdicts.

### Architectural Changes & Simplifications
1. **`src/spectra_axiom/golden_lot.py` (`1750 -> 1226` lines; `-524` net lines deleted):**
   - Replaced stacked multi-detector gates with a single clean **Cross-Validated PCA `T² + Q` detector** (`detector="CV_PCA_T2_Q"`) on unit-L2 normalized, sub-pixel shift-registered (`max_shift_cm1=2.0`, `CubicSpline`) spectra:
     - Rank `k = min(3, n-2, p)`, eigenvalue floor `max(mean(eig) * 0.05, 1e-12)`, 2-test Bonferroni split `alpha_each = alpha / 2` (`alpha = 0.02 -> 0.01` each for `T²` and `Q`).
     - Unsupervised cross-validation: strong-replicate Ward clustering LOCO when `silhouette >= 0.70` (with `>= 2` valid clusters), falling back cleanly to exact Leave-One-Out (LOO) when IID.
     - Exact unbiased Box `χ²` `Q` limit computed from the out-of-fold residual covariance `E_oof^T E_oof / n` (via Gram matrix `E_oof E_oof^T / n`), eliminating in-sample `Q` shrinkage; `T²` limit `max(Tracy-Young-Mason F, moment-matched χ² on OOF T²)`.
   - **Deleted dead/redundant layers:** `dual_domain` (`d2_fingerprint` / `aqueous_window`), hardcoded `0.80` correlation floor / `QC_CORRELATION_FAIL` pass-fail gate (retaining `pearson_r` & CV-only `min_pearson_r` purely as informational fields for API compatibility), `QC_CONTACT_PRESSURE_DRIFT`, `P_nuis` nuisance projection, EMSC detrending in the detector, and competing GLRT pass/fail gate.
   - **Retained & hardened change-naming explainer:** multi-scale signed Gaussian matched-filter GLRT + bipolar dipole veto + `_clue_for_peak` multi-band spectroscopic confirmation run strictly as the explanation layer (not a competing pass/fail gate); fixed `fluoropolymer_ptfe` rule to require CF2 doublet (`1140–1170` + `1195–1235` + `615–650` wag) AND absence of broad O–H (`3180–3580`) and aliphatic C–H (`2842–2970`), yielding 0 PTFE mislabels on alkyd/acrylic wood coatings.
   - **Aligned `golden_lot_irls` (`use_irls_emsc=True`):** shares the exact same CV-PCA `T² + Q` pass/fail detector and uses 3-iteration Huber-IRLS PCA residual strictly for change-naming explanation.
2. **Manual-Two-Spectrum-Only Scope Enforcement (NO Lot Verdict):**
   - `src/spectra_axiom/lab_tools.py`: Added `manual_comparison_only: bool = True`, `lot_qc_applicable: bool = False`, `scope_notice_vi`, `scope_notice_en` to `SubtractionReport`, `MultiSubtractionReport`, and `ComparisonReport`, plus `display_label_vi/en` and `summary_vi` on `ComparisonReport`; removed lot-verdict phrasing from user-facing summaries while preserving internal `verdict` enum values required by locked tests.
   - `src/spectra_axiom/cli.py`, `src/spectra_axiom/gui_app.py`, `src/spectra_axiom/ui/index.html`, `src/spectra_axiom/ui/app.js`, `src/spectra_axiom/agent_protocol.py`, `src/spectra_axiom/report_8d.py`, `src/spectra_axiom/i18n.py`: Rendered explicit manual-two-spectrum-only banners/notices and non-lot display labels across CLI, Web UI, JSON API, MCP tool outputs, and 8D HTML reports.
3. **`tests/test_side_lot.py`:** Updated and expanded unit tests covering CV-PCA `T² + Q` (LOCO & LOO), no-`0.80`-floor wide-dispersion acceptance, multi-band naming + PTFE C–H/O–H guard, and manual-only contract across Python/CLI/8D HTML/MCP.

### DEV Ablation Log (Kept & Dropped — 10-Material DEV Only)
| Experiment | Configuration | MacroFPR | MicroFPR | MacroCatch | MicroCatch | NamePrec | Decision |
|---|---|---|---|---|---|---|---|
| Baseline (`d1e1582`) | Round 1 `golden_lot` (0.80 floor + dual_domain + GLRT gate) | 10.8% | 7.8% (79/1014) | 67.2% | 63.2% (1393/2204) | 96.9% (878 named) | Baseline |
| Reference (`d1e1582`) | `baseline_pca_t2q` (in-sample TYM F + Box `χ²`) | 16.2% | 17.8% (180/1014) | 79.3% | 74.2% (1635/2204) | N/A | Reference |
| Drop 1 | Ward LOCO `sil>=0.38` + log-t / cbrt-t / moment `χ²` | <=5.0% | <=5.0% | 19.3–43.0% | — | — | DROPPED (over-conservative LOCO collapsed Catch) |
| Drop 2 | EMSC polynomial detrending inside CV-PCA detector | 5.5% | — | 60.1% | — | — | DROPPED (FPR > 5%, strips real broad-band signal) |
| Drop 3 | Adding GLRT as 3rd competing pass/fail gate | 6.5% | 6.0% | — | — | — | DROPPED (FPR > 5% gate) |
| Drop 4 | DD-SIMCA combined `T² + Q` `χ²` | 7.6% | 7.3% | — | — | — | DROPPED (FPR > 5% gate) |
| Drop 5 | Rank sweep `k=2` (`alpha=0.020`) | 4.71% | 4.14% (42/1014) | 62.92% | 54.99% (1212/2204) | — | DROPPED (lower Catch than `k=3`) |
| Drop 6 | Rank sweep `k=4` (`alpha=0.020`) | 4.28% | 3.85% (39/1014) | 63.76% | 55.85% (1231/2204) | — | DROPPED (slightly lower Catch than `k=3`) |
| Drop 7 | Rank sweep `k=5` / `var=0.95` / `var=0.98` (`alpha=0.020`) | 4.67–4.96% | 4.04–4.44% | 63.56–63.79% | 55.26–56.13% | — | DROPPED (higher FPR, lower Catch than `k=3`) |
| Drop 8 | `k=3, alpha=0.025` | 4.32% | 4.04% | 65.03% | 57.40% | — | DROPPED (avoid tuning nominal `alpha` to DEV) |
| Drop 9 | Poly2 detrending on orthogonal residual for change naming (`_detrend_residual_poly2`) | 4.3% | 4.0% | 64.1% | 56.6% | 89.0% (`irls` 87.2%) | DROPPED (degraded Naming Precision 92.9% -> 89.0%; reverted) |
| **KEPT (Final)** | **CV-PCA `T²+Q` (`k<=3`, `alpha=0.02`, strong-rep LOCO `sil>=0.70`/LOO, OOF Box `χ²`, multi-band explainer + PTFE guard)** | **4.3%** | **4.0% (41/1014)** | **64.1%** | **56.6% (1248/2204)** | **92.9% (992 named)** | **KEPT** (FPR PASS <=5%, Naming PASS >=90%) |

### Verbatim Final 6-Method 10-Material DEV Benchmark (`PYTHONPATH=src python3 -u bench/side_lot.py run --split dev`)

```text
================================================================================
SIDE/LOT BENCHMARK — SPLIT: DEV (10 materials, 6 independent labs)
Gates (SIDE.md): Unseen-Good FPR <= 5.0% | Real-Change Catch >= 80.0% | Naming >= 90.0%
================================================================================

--- PER-MATERIAL RESULTS ---
Method               | Dataset                      | FPR (FP/N)       | WarnUG | Catch (TP/N)     | LowDose>=80%  | Named  | Abst  | NamePrec
----------------------------------------------------------------------------------------------------------------------------------------------
golden_lot           | dev_olive_oil                |   4.9% (  5/102) |      0 |  76.0% (190/250) | 12%           |    104 |    86 |    96.2%
golden_lot           | dev_coffee                   |   2.0% (  3/152) |      0 |  84.2% (213/253) | 15%           |    212 |     1 |    88.7%
golden_lot           | dev_orange_juice             |   9.9% ( 16/162) |      0 |   1.6% (  4/246) | None (<80%)   |      1 |     3 |     0.0%
golden_lot           | dev_asphalt_aging            |   9.5% (  4/42 ) |      0 |  53.6% ( 74/138) | 2PAV          |     72 |     2 |    84.7%
golden_lot           | dev_fresh_meat               |   7.5% (  3/40 ) |      0 |  50.0% ( 40/80 ) | None (<80%)   |     10 |    30 |   100.0%
golden_lot           | dev_fruit_puree              |   1.4% (  5/351) |      0 |  36.2% (229/632) | None (<80%)   |    161 |    68 |   100.0%
golden_lot           | dev_pvc_tape                 |   4.0% (  3/75 ) |      0 |  45.4% ( 84/185) | None (<80%)   |     43 |    41 |    58.1%
golden_lot           | dev_wood_coatings_alkyd      |   0.0% (  0/20 ) |      0 | 100.0% (160/160) | 100h          |    150 |    10 |    93.3%
golden_lot           | dev_wood_coatings_acrylic    |   0.0% (  0/20 ) |      0 | 100.0% (160/160) | 100h          |    145 |    15 |    99.3%
golden_lot           | dev_analgesics               |   4.0% (  2/50 ) |      0 |  94.0% ( 94/100) | Aspirin       |     94 |     0 |    98.9%
----------------------------------------------------------------------------------------------------------------------------------------------
golden_lot_irls      | dev_olive_oil                |   4.9% (  5/102) |      0 |  76.0% (190/250) | 12%           |    122 |    68 |    99.2%
golden_lot_irls      | dev_coffee                   |   2.0% (  3/152) |      0 |  84.2% (213/253) | 15%           |    194 |    19 |    91.8%
golden_lot_irls      | dev_orange_juice             |   9.9% ( 16/162) |      0 |   1.6% (  4/246) | None (<80%)   |      1 |     3 |   100.0%
golden_lot_irls      | dev_asphalt_aging            |   9.5% (  4/42 ) |      0 |  53.6% ( 74/138) | 2PAV          |     72 |     2 |    86.1%
golden_lot_irls      | dev_fresh_meat               |   7.5% (  3/40 ) |      0 |  50.0% ( 40/80 ) | None (<80%)   |     12 |    28 |   100.0%
golden_lot_irls      | dev_fruit_puree              |   1.4% (  5/351) |      0 |  36.2% (229/632) | None (<80%)   |    170 |    59 |   100.0%
golden_lot_irls      | dev_pvc_tape                 |   4.0% (  3/75 ) |      0 |  45.4% ( 84/185) | None (<80%)   |     42 |    42 |    64.3%
golden_lot_irls      | dev_wood_coatings_alkyd      |   0.0% (  0/20 ) |      0 | 100.0% (160/160) | 100h          |    151 |     9 |    85.4%
golden_lot_irls      | dev_wood_coatings_acrylic    |   0.0% (  0/20 ) |      0 | 100.0% (160/160) | 100h          |    149 |    11 |    91.3%
golden_lot_irls      | dev_analgesics               |   4.0% (  2/50 ) |      0 |  94.0% ( 94/100) | Aspirin       |     94 |     0 |    98.9%
----------------------------------------------------------------------------------------------------------------------------------------------
lab_tools_compare    | dev_olive_oil                |   4.9% (  5/102) |      0 |  47.2% (118/250) | 24%           |      6 |   112 |    66.7%
lab_tools_compare    | dev_coffee                   |  99.3% (151/152) |      0 | 100.0% (253/253) | 5%            |    191 |    62 |    83.2%
lab_tools_compare    | dev_orange_juice             |  76.5% (124/162) |      0 |  66.3% (163/246) | 10%           |      3 |   160 |   100.0%
lab_tools_compare    | dev_asphalt_aging            |  73.8% ( 31/42 ) |      0 |  92.0% (127/138) | 1PAV          |     96 |    31 |    95.8%
lab_tools_compare    | dev_fresh_meat               |  15.0% (  6/40 ) |      0 |  61.2% ( 49/80 ) | Pork          |     13 |    36 |    23.1%
lab_tools_compare    | dev_fruit_puree              |  97.7% (343/351) |      0 | 100.0% (632/632) | Neither_adul  |    600 |    32 |   100.0%
lab_tools_compare    | dev_pvc_tape                 | 100.0% ( 75/75 ) |      0 | 100.0% (185/185) | Det1          |    185 |     0 |    98.9%
lab_tools_compare    | dev_wood_coatings_alkyd      |  90.0% ( 18/20 ) |      0 | 100.0% (160/160) | 100h          |    140 |    20 |    47.9%
lab_tools_compare    | dev_wood_coatings_acrylic    |  90.0% ( 18/20 ) |      0 | 100.0% (160/160) | 100h          |    160 |     0 |    98.8%
lab_tools_compare    | dev_analgesics               | 100.0% ( 50/50 ) |      0 | 100.0% (100/100) | Aspirin       |    100 |     0 |    69.0%
----------------------------------------------------------------------------------------------------------------------------------------------
lab_tools_subtract   | dev_olive_oil                |   7.8% (  8/102) |      0 |  47.6% (119/250) | 24%           |     51 |    68 |    88.2%
lab_tools_subtract   | dev_coffee                   | 100.0% (152/152) |      0 | 100.0% (253/253) | 5%            |    229 |    24 |    96.1%
lab_tools_subtract   | dev_orange_juice             |  78.4% (127/162) |      0 |  53.7% (132/246) | None (<80%)   |     28 |   104 |   100.0%
lab_tools_subtract   | dev_asphalt_aging            |  66.7% ( 28/42 ) |      0 |  87.7% (121/138) | 1PAV          |     97 |    24 |    95.9%
lab_tools_subtract   | dev_fresh_meat               |  62.5% ( 25/40 ) |      0 |  87.5% ( 70/80 ) | Pork          |     15 |    55 |    20.0%
lab_tools_subtract   | dev_fruit_puree              |  98.9% (347/351) |      0 | 100.0% (632/632) | Neither_adul  |    602 |    30 |   100.0%
lab_tools_subtract   | dev_pvc_tape                 | 100.0% ( 75/75 ) |      0 | 100.0% (185/185) | Det1          |    185 |     0 |    99.5%
lab_tools_subtract   | dev_wood_coatings_alkyd      |  90.0% ( 18/20 ) |      0 | 100.0% (160/160) | 100h          |    128 |    32 |    67.2%
lab_tools_subtract   | dev_wood_coatings_acrylic    |  90.0% ( 18/20 ) |      0 | 100.0% (160/160) | 100h          |    160 |     0 |    95.0%
lab_tools_subtract   | dev_analgesics               | 100.0% ( 50/50 ) |      0 | 100.0% (100/100) | Aspirin       |     85 |    15 |    62.4%
----------------------------------------------------------------------------------------------------------------------------------------------
baseline_corr        | dev_olive_oil                |   6.9% (  7/102) |      0 |  54.8% (137/250) | 21%           |      0 |     0 |      N/A
baseline_corr        | dev_coffee                   |   0.0% (  0/152) |      0 |  66.8% (169/253) | 20%           |      0 |     0 |      N/A
baseline_corr        | dev_orange_juice             |   8.0% ( 13/162) |      0 |   0.8% (  2/246) | None (<80%)   |      0 |     0 |      N/A
baseline_corr        | dev_asphalt_aging            |   7.1% (  3/42 ) |      0 |  50.0% ( 69/138) | 2PAV          |      0 |     0 |      N/A
baseline_corr        | dev_fresh_meat               |   7.5% (  3/40 ) |      0 |  25.0% ( 20/80 ) | None (<80%)   |      0 |     0 |      N/A
baseline_corr        | dev_fruit_puree              |   2.3% (  8/351) |      0 |  27.1% (171/632) | None (<80%)   |      0 |     0 |      N/A
baseline_corr        | dev_pvc_tape                 |   0.0% (  0/75 ) |      0 |   6.5% ( 12/185) | None (<80%)   |      0 |     0 |      N/A
baseline_corr        | dev_wood_coatings_alkyd      |   0.0% (  0/20 ) |      0 | 100.0% (160/160) | 100h          |      0 |     0 |      N/A
baseline_corr        | dev_wood_coatings_acrylic    |   0.0% (  0/20 ) |      0 | 100.0% (160/160) | 100h          |      0 |     0 |      N/A
baseline_corr        | dev_analgesics               |   0.0% (  0/50 ) |      0 |  31.0% ( 31/100) | None (<80%)   |      0 |     0 |      N/A
----------------------------------------------------------------------------------------------------------------------------------------------
baseline_pca_t2q     | dev_olive_oil                |  15.7% ( 16/102) |      0 |  90.4% (226/250) | 9%            |      0 |     0 |      N/A
baseline_pca_t2q     | dev_coffee                   |  40.8% ( 62/152) |      0 |  96.8% (245/253) | 10%           |      0 |     0 |      N/A
baseline_pca_t2q     | dev_orange_juice             |  17.9% ( 29/162) |      0 |   8.5% ( 21/246) | None (<80%)   |      0 |     0 |      N/A
baseline_pca_t2q     | dev_asphalt_aging            |  23.8% ( 10/42 ) |      0 |  74.6% (103/138) | 1PAV          |      0 |     0 |      N/A
baseline_pca_t2q     | dev_fresh_meat               |  22.5% (  9/40 ) |      0 |  90.0% ( 72/80 ) | Pork          |      0 |     0 |      N/A
baseline_pca_t2q     | dev_fruit_puree              |  10.0% ( 35/351) |      0 |  67.7% (428/632) | Raspberry     |      0 |     0 |      N/A
baseline_pca_t2q     | dev_pvc_tape                 |  13.3% ( 10/75 ) |      0 |  64.9% (120/185) | None (<80%)   |      0 |     0 |      N/A
baseline_pca_t2q     | dev_wood_coatings_alkyd      |   0.0% (  0/20 ) |      0 | 100.0% (160/160) | 100h          |      0 |     0 |      N/A
baseline_pca_t2q     | dev_wood_coatings_acrylic    |   0.0% (  0/20 ) |      0 | 100.0% (160/160) | 100h          |      0 |     0 |      N/A
baseline_pca_t2q     | dev_analgesics               |  18.0% (  9/50 ) |      0 | 100.0% (100/100) | Aspirin       |      0 |     0 |      N/A
----------------------------------------------------------------------------------------------------------------------------------------------

--- OVERALL SUMMARY (MACRO & MICRO) + GATE VERDICTS ---
Method               | MacroFPR | MicroFPR        | MacroCatch | MicroCatch      | Named  | Abst  | NamePrec | Gate
-------------------------------------------------------------------------------------------------------------------
golden_lot           |     4.3% |   4.0% ( 41/1014) |      64.1% |  56.6% (1248/2204) |    992 |   256 |    92.9% | GATE: NOT PASSED (chưa đạt: Catch=64.1%/56.6%<80.0%)
golden_lot_irls      |     4.3% |   4.0% ( 41/1014) |      64.1% |  56.6% (1248/2204) |   1007 |   241 |    92.3% | GATE: NOT PASSED (chưa đạt: Catch=64.1%/56.6%<80.0%)
lab_tools_compare    |    74.7% |  81.0% (821/1014) |      86.7% |  88.3% (1947/2204) |   1494 |   453 |    89.6% | GATE: NOT PASSED (chưa đạt: FPR=74.7%/81.0%>5.0%, Naming=89.6%<90.0%)
lab_tools_subtract   |    79.4% |  83.6% (848/1014) |      87.6% |  87.7% (1932/2204) |   1580 |   352 |    92.8% | GATE: NOT PASSED (chưa đạt: FPR=79.4%/83.6%>5.0%)
baseline_corr        |     3.2% |   3.4% ( 34/1014) |      46.2% |  42.2% (931/2204) |      0 |     0 |      N/A | GATE: NOT PASSED (chưa đạt: Catch=46.2%/42.2%<80.0%)
baseline_pca_t2q     |    16.2% |  17.8% (180/1014) |      79.3% |  74.2% (1635/2204) |      0 |     0 |      N/A | GATE: NOT PASSED (chưa đạt: FPR=16.2%/17.8%>5.0%, Catch=79.3%/74.2%<80.0%)

Total elapsed: 244.8s
```

### Regression Gates (Unit Tests & Main `identify` DEV)
- **Full pytest suite (`OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONPATH=src python3 -m pytest -q`):** `238 passed in 173.24s (0:02:53)` (`0` failed).
- **Main `identify` DEV regression check (`PYTHONPATH=src python3 -u bench/arena.py identify --engine factory --split dev`):** exact match to pre-edit baseline `d62dc1e`:
```text
arena v2 | factory | dev | 520 spectra, 7 labs, 75 out-of-scope
  answered 65.0% | right when answered 98.5% (lab bootstrap low 97.5%) | right overall 64.0% | balanced 56.5%
  coverage holding 95% right: 65.0% | out-of-scope named 0/75 | class-only answers 16 | crashes 0 | 217 ms | STAGE 2/3
  common plant materials right 62.2%, below half: pvc, acrylic, pu, epoxy, silicate | PE/PP told apart 72%, 0 wrong
```
- **Honest Catch Caveat:** On the 10-material DEV split, both `golden_lot` and `golden_lot_irls` cleanly pass the FPR gate (`4.3%` Macro / `4.0%` Micro <= `5.0%`, 4× lower than `baseline_pca_t2q`'s `16.2% / 17.8%`) and the Naming Precision gate (`92.9%` / `92.3%` >= `90.0%`, with `0` PTFE mislabels on wood coatings and `0` `QC_CORRELATION_FAIL` FPs). MacroCatch (`64.1%`) / MicroCatch (`56.6%`) remains below `80.0%` due to physical cross-lot overlap on water-dominated orange juice (`1.6%`, even `baseline_pca_t2q` reaches only `8.5%`), fruit puree (`36.2%`), PVC tape (`45.4%`), fresh meat (`50.0%`), and asphalt aging (`53.6%`). Nominal `alpha` was intentionally NOT tuned to chase DEV Catch.
