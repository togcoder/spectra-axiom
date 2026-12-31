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

### DEV Split (4 Independent Labs, 6 Materials)

| Dataset ID | Independent Lab / Source | Material & Real Change (Ground Truth) | Authentic Unseen-Lot / Cross-Instrument Structure | Modality & Range | Licence (Landing Page / API) | Direct URL(s) |
|---|---|---|---|---|---|---|
| `dev_olive_oil` | **Lab A** — Yildiz Tech. Univ. (Batayhi et al., *Foods* 2026) | Extra virgin olive oil + **sunflower oil** (**3–30% v/v**, 3% steps, gravimetric/volumetric) | **5 commercial brands** (leave-brand-out unseen good) | Bruker Tensor 27 ATR-FTIR, 4000–600 cm⁻¹ | `CC BY 4.0` (`LICENSE-DATA`) | `https://raw.githubusercontent.com/abdulhamidbatayhi123/kan-ftir-food-adulteration/main/data/foods/zeytinya%C4%9F%C4%B1%20ta%C4%9F%C5%9Fi%C5%9F.xlsx` |
| `dev_coffee` | **Lab A** — Yildiz Tech. Univ. (Batayhi et al., *Foods* 2026) | Roasted coffee + **malt flour** (starch/carbohydrate, **5–50% w/w**, 5% steps) | **5 commercial brands** (leave-brand-out unseen good) | Bruker Tensor 27 ATR-FTIR, 4000–600 cm⁻¹ | `CC BY 4.0` (`LICENSE-DATA`) | `https://raw.githubusercontent.com/abdulhamidbatayhi123/kan-ftir-food-adulteration/main/data/foods/Kahve_Ta%C4%9F%C5%9Fi%C5%9F.xlsx` |
| `dev_orange_juice` | **Lab A** — Yildiz Tech. Univ. (Batayhi et al., *Foods* 2026) | Orange juice + **apple juice** (aqueous sugar/acid, **5–50% w/w**, 5% steps) | **5 commercial brands** (leave-brand-out unseen good) | Bruker Tensor 27 ATR-FTIR, 4000–600 cm⁻¹ | `CC BY 4.0` (`LICENSE-DATA`) | `https://raw.githubusercontent.com/abdulhamidbatayhi123/kan-ftir-food-adulteration/main/data/foods/meyve%20suyu%20ta%C4%9F%C5%9Fi%C5%9F.xlsx` |
| `dev_asphalt_aging` | **Lab B** — U.S. FHWA TFHRC-ABML (Abdollahi et al., 2025) | Asphalt / polymer-modified binder: **oxidative ageing (C=O, S=O)**, **RAP 20%/40% wt%**, **SBS polymer modifier** | **54 binders across original producer lots** (leave-producer/binder-out unseen good) | Mid-IR ATR-FTIR, ≥550–1850 cm⁻¹ (`PTF5_DB.db`) | `GPL-3.0` (download-only, never committed) | `https://raw.githubusercontent.com/TFHRC-ABML/AutoFTIR/main/example/PTF5_DB.db` |
| `dev_paracetamol_pat` | **Lab C** — Georgia Tech Grover Lab / COPPE-UFRJ (Lima et al., *IECR* 2025) | Pharmaceutical **paracetamol (>99%)** in ethanol (**0–0.5 g/g** gravimetric series; aromatic amide bands) | **4 calibration runs across 10–70 °C** (cross-run & cross-temperature unseen good) | Mettler-Toledo ReactIR 702 ATR-FTIR, 650–2500 cm⁻¹ | `MIT` | `https://raw.githubusercontent.com/fearrais96/Batch-Crystallization-Experimental-Control/main/IR%20Data/IR_Spectra_Paracetamol_Ethanol.csv` |
| `dev_dual_inst_milk` | **Lab D** — Macquarie Univ. (Shadmehri et al., 2026) | Bovine vs plant milks (oat/almond/soy) & protein solutions (UPLC-UV & CHNS truth) | **2 distinct ATR-FTIR instruments** (Thermo Nicolet iS5 iD5 vs Jasco FT/IR-4700) | ATR-FTIR, 650–4000 cm⁻¹ | `CC BY 4.0` | `https://ndownloader.figshare.com/files/63808017` (and companion Figshare `31321459` CSVs) |

*(Backup DEV material in Lab A if any DEV dataset fails schema checks: `dev_tahini` — `Tahin_Aycicek1.xlsx`, 5 production lots, 4–100% sunflower/peanut paste, `CC BY 4.0`.)*

### HELD-OUT Split (LOCKED — NEVER RUN UNTIL `KIỂM TRA` AT THE END)

Zero laboratories overlap with DEV.

| Dataset ID | Independent Lab / Source | Material & Real Change (Ground Truth) | Authentic Unseen-Lot Structure | Modality & Range | Licence (Landing Page / API) | Direct URL(s) |
|---|---|---|---|---|---|---|
| `holdout_raw_milk` | **Lab H1** — UFMG ISO/IEC 17025 Dairy Lab Brazil (Neto et al., *BioData Mining* 2019) | Commercial raw milk + **5 analytical-grade chemical adulterants** (**sucrose, soluble starch, formaldehyde, H₂O₂, sodium bicarbonate**) | Commercial raw milk batches across dairy farms (~500 authentic raw milk spectra) | LactoScope FTIR 400, 3000–1000 cm⁻¹ | `CC BY + CC0` | `https://ndownloader.figshare.com/files/16183976` |
| `holdout_fruit_puree` | **Lab H2** — Quadram Institute / IFR UK (`QIBChemometrics`, Holland/Kemsley 1998) | Fresh **strawberry & raspberry purées** + **>10% w/w fruit/sugar adulteration** & wrong fruit | **351 pure strawberry** & **159 pure raspberry** independent fresh fruits | ATR-FTIR MIR, 899–1802 cm⁻¹ | `CC0-1.0` | `https://raw.githubusercontent.com/QIBChemometrics/fruit-puree-spectra/main/Fruit_purees_FTIR.csv` |
| `holdout_fresh_meat` | **Lab H2** — Quadram Institute / IFR UK (`QIBChemometrics`, Al-Jowder 1997) | Fresh minced **chicken / turkey / pork** (wrong-species substitution) | **5 independent suppliers (`A–E`) × 2 runs** (leave-supplier-out unseen good) | ATR-FTIR MIR | `CC0-1.0` | `https://raw.githubusercontent.com/QIBChemometrics/fresh-meat-ftir/main/FreshMeatFTIR.csv` |
| `holdout_plasticulture_uv` | **Lab H3** — ESR06 Plasticulture Weathering (Cugler Moreira et al., 2024) | Agricultural polymer films: **UV ageing & UV + abrasion** (oxidation carbonyl, contact angle, Young's modulus) | Unaged control film replicates vs UV-aged & UV+abrasion films | Mid-IR FTIR (8 spectral CSVs) | `CC BY 4.0` | `https://zenodo.org/api/records/14417456/files/ESR06_16.csv/content` (and `ESR06_17..113.csv`) |
| `holdout_pvc_tape` | **Lab H4** — Sam Houston State Univ. / U.S. NIJ (Buzzini, 2026) | Commercial **PVC electrical tape** backing: **post-blast thermal/chemical degradation** (Detonation 1 & 2; paired GC-MS plasticizer & SEM-EDS filler truth) | **30 commercial tape lots × 5 reps pristine** (leave-lot-out unseen good) | Mid-IR FTIR (3 backing CSVs) | `CC BY 4.0` | `https://zenodo.org/api/records/20329120/files/FTIRdataset_Pristine_Backing.csv/content`, `.../FTIRdataset_Det1_Backing.csv/content`, `.../FTIRdataset_Det2_Backing.csv/content` |
| `holdout_wood_coatings` | **Lab H5** — Wood Coating Weathering (Teramoto, 2026) | **Alkyd & acrylic** wood coatings under **60 & 120 W m⁻²** xenon-lamp weathering + wrong coating chemistry | Unexposed coating baselines vs irradiance-step weathering | Mid-IR ATR-FTIR (`ZIP`, 23.1 MB) | `CC BY 4.0` | `https://zenodo.org/api/records/22971354/files/PDST_GAWNSPLS_data_and_codes.zip/content` |

*(Backup HELD-OUT labs if any held-out archive has an unparseable schema or missing multi-lot grouping: Lab H6 `Zenodo 20517832` Paraguay commercial OTC analgesics `analgesics.csv`, `CC BY 4.0`; Lab H7 `Zenodo 10866787` PMB 25/55-60 TFOT OPUS thermal ageing, `CC BY 4.0`; Lab H8 `Zenodo 23916034` KTH thermoset epoxy/polyester pipe linings `field_ftir_spectra.csv`, `CC BY 4.0`.)*

---

## Step 3 — Initial Frozen Benchmark & Shipped Baseline

*(Pending: to be populated by `THỢ` when committing `bench/side_lot.py` BEFORE any edits to `golden_lot.py` or `lab_tools.py`.)*
