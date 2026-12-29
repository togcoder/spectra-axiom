# Spectra-Axiom Reference Library (`docs/LIBRARY.md`)

## Commercial Redistribution Policy

Spectra-Axiom bundles **only** reference spectra whose upstream record explicitly grants **commercial redistribution** (`CC0`, `CC-BY-4.0`, `Public Domain`, `MIT`, or `BSD`).

- Any dataset with a blank/unspecified licence, `CC-BY-NC*` (Non-Commercial), `CC-BY-SA*` (ShareAlike copyleft), institutional copyright restriction, or computed synthetic spectra is **strictly excluded** from the shipped package.
- Zero spectra from any held-out arena EXAM/KIT laboratory (`Adamopoulou`, `Carvalho`, `HPU`, `MicroplastiX`, `NREL`, `PSLC`, `RRUFF`, `Sukumaran`, `SWGDRUG`, or `Granek and Teague`) are included.
- Every shipped spectrum passed required-band physical auditing (5 raw files failing mandatory vibrational band checks were excluded before packaging) and was normalized onto the uniform `402.0–3996.0 cm^-1` (`6.0 cm^-1` step, `600` points) absorbance grid.

## Bundled Commercially Redistributable Library

- **Package path:** `src/spectra_axiom/data/shippable_library.npz` (942.5 KB)
- **Matrix shape:** `(600, 510)` (`float32`, `402.0–3996.0 cm^-1`, `600` channels)
- **Total shipped spectra:** **510** across **15** verified `CC-BY-4.0` sources and **16** in-scope material groups plus **OOD** confounders (`167` spectra).

### Shipped Sources (100% `CC-BY-4.0`)

| Source ID | Dataset & Attribution | Licence | URL / DOI | Spectra | Audited Material Groups |
|---|---|---|---|---:|---|
| `zen.10736650` | Villegas Camacho, Octavio et al. (2024) — FTIR-Plastics: a Fourier Transform Infrared Spectroscopy dataset for the six most prevalent industrial plastic polymers. | `CC-BY-4.0` | https://zenodo.org/records/10736650 (DOI: `10.5281/zenodo.10736650`) | 210 | olefin (105), polyester (35), styrenic (35), pvc (35) |
| `zen.14170891` | Toffolo, Michael (2024) — FTIR spectral library of the major components of archaeological sediments | `CC-BY-4.0` | https://zenodo.org/records/14170891 (DOI: `10.5281/zenodo.14170891`) | 148 | OOD (70), silicate (48), sulfate (8), carbonate (6), oxide (6), protein (4), cellulose (2), epoxy (2), polyester (2) |
| `zen.25733914` | SIMONE, NICOLA et al. (2026) — An open ATR-FTIR spectral library of fungal conidia captured on PDMS membranes: Fusarium oxysporum, Botrytis cinerea and blind samples | `CC-BY-4.0` | https://zenodo.org/records/25733914 (DOI: `10.5281/zenodo.25733914`) | 40 | OOD (25), silicone (15) |
| `zen.20517832` | Herrera, Edher Zacarias et al. (2026) — Fourier Transform Infrared Spectroscopy Dataset of Commercial Pharmaceutical Samples Containing Aspirin, Ibuprofen, and Paracetamol in Paraguay | `CC-BY-4.0` | https://zenodo.org/records/20517832 (DOI: `10.5281/zenodo.20517832`) | 24 | OOD (24) |
| `zen.7920327` | Binda, Gilberto et al. (2023) — Fourier-transformed infrared (FTIR) spectra of the paper "Untangling the role of biotic and abiotic ageing of various environmental plastics toward the sorption of metals" | `CC-BY-4.0` | https://zenodo.org/records/7920327 (DOI: `10.5281/zenodo.7920327`) | 21 | olefin (14), polyester (7) |
| `zen.18458747` | Brykczynski, Henriette et al. (2026) — Natural wax batch-to-batch variability – Implications for oleogel application | `CC-BY-4.0` | https://zenodo.org/records/18458747 (DOI: `10.5281/zenodo.18458747`) | 15 | OOD (15) |
| `zen.4882967` | Yazdani, Amir et al. (2021) — AMS and FTIR spectra of primary and aged fine PM from wood burning and coal combustion. | `CC-BY-4.0` | https://zenodo.org/records/4882967 (DOI: `10.5281/zenodo.4882967`) | 11 | OOD (11) |
| `zen.12570844` | Belt, Tiina et al. (2024) — Progressive degradation of acetylated wood by the brown rot fungi Coniophora puteana and Rhodonia placenta | `CC-BY-4.0` | https://zenodo.org/records/12570844 (DOI: `10.5281/zenodo.12570844`) | 10 | OOD (10) |
| `zen.6592243` | Harley Robinson et al. (2022) — Rapid assessment of lipidomics sample quality and quantity using attenuated total reflectance Fourier-transform infrared spectroscopy | `CC-BY-4.0` | https://zenodo.org/records/6592243 (DOI: `10.5281/zenodo.6592243`) | 10 | OOD (10) |
| `zen.18478872` | Slobodkina, Lyudmila et al. (2026) — FTIR of textile fibres | `CC-BY-4.0` | https://zenodo.org/records/18478872 (DOI: `10.5281/zenodo.18478872`) | 8 | cellulose (4), polyamide (1), pan (1), polyester (1), protein (1) |
| `zen.5607039` | A. Catarina V. D. dos Santos et al. (2021) — AFM-IR images and spectra of commercial polymers | `CC-BY-4.0` | https://zenodo.org/records/5607039 (DOI: `10.5281/zenodo.5607039`) | 4 | olefin (4) |
| `zen.17195859` | Rebocho, Ana Teresa et al. (2025) — FT-IR spectra | `CC-BY-4.0` | https://zenodo.org/records/17195859 (DOI: `10.5281/zenodo.17195859`) | 3 | OOD (2), polyester (1) |
| `zen.17691644` | Wang, Xi (2025) — FTIR test for MXene-Based Ecoflex Dry Electrodes (TextrodeMisc Project Dataset) | `CC-BY-4.0` | https://zenodo.org/records/17691644 (DOI: `10.5281/zenodo.17691644`) | 3 | silicone (3) |
| `zen.14627133` | Štěpanovská, Eva et al. (2026) — Tailoring electrochemical properties of polymers via multi-energy ion implantation | `CC-BY-4.0` | https://zenodo.org/records/14627133 (DOI: `10.5281/zenodo.14627133`) | 2 | polyimide (1), acrylic (1) |
| `zen.17435008` | Cutroneo, Mariapompea (2025) — Dataset for Polymethylmethacrylate-palladium composites as promising packaging material | `CC-BY-4.0` | https://zenodo.org/records/17435008 (DOI: `10.5281/zenodo.17435008`) | 1 | acrylic (1) |
| **Total** | **15 verified `CC-BY-4.0` datasets** | **`CC-BY-4.0`** | — | **510** | **16 in-scope groups + OOD** |

### Spectrum Count by Material Group

| Group | Spectra |
|---|---:|
| `OOD` | 167 |
| `olefin` | 123 |
| `silicate` | 48 |
| `polyester` | 46 |
| `styrenic` | 35 |
| `pvc` | 35 |
| `silicone` | 18 |
| `sulfate` | 8 |
| `cellulose` | 6 |
| `carbonate` | 6 |
| `oxide` | 6 |
| `protein` | 5 |
| `acrylic` | 2 |
| `epoxy` | 2 |
| `polyamide` | 1 |
| `pan` | 1 |
| `polyimide` | 1 |

### Known Coverage Gaps in Commercially Redistributable Public Sources

Several industrial classes present in non-commercial academic collections currently have zero verified `CC0`/`CC-BY-4.0` experimental FTIR spectra in the bundled library:

- **Not yet covered by bundled `CC-BY-4.0` spectra:** `pu` (polyurethane), `pc` (polycarbonate), `fluoro` (PTFE/FEP/PVDF), `pom` (polyacetal), `pvoh` (polyvinyl alcohol), `vinylester` (EVA/PVAc), `diene` (SBR/NBR/BR elastomers).
- **Thin groups (1–2 spectra):** `polyamide` (1), `pan` (1), `polyimide` (1), `acrylic` (2), `epoxy` (2).
- In default offline app mode, Spectra-Axiom's built-in first-principles vibrational physics engine (v4.2.0 Stage 1–5 ontology) remains active for classes absent from the bundled library, and laboratories can supply custom reference libraries via `SPECTRA_AXIOM_LIBRARY_PATH` or `spectra_axiom.library.use(lib)`.

## Swapping or Running Without a Library (Offline Behavior)

- **Programmatic swap (`bench/arena.py` contract):**
  ```python
  import spectra_axiom.library as libmod
  libmod.use(custom_lib)   # swaps the active reference library and guards engine caches
  libmod.reset()           # restores default bundled library
  ```
- **Custom path override:** set `SPECTRA_AXIOM_LIBRARY_PATH=/path/to/library.npz`.
- **Feature toggles:** set `SPECTRA_AXIOM_OFF=v5_identify`, `SPECTRA_AXIOM_OFF=v5_mix`, `SPECTRA_AXIOM_OFF=v5`, or `SPECTRA_AXIOM_OFF=shipped_library`.
- **Missing library offline guarantee:** if `shippable_library.npz` is removed or `SPECTRA_AXIOM_LIBRARY_PATH` points to a missing file, `spectra-axiom` (CLI, REST/GUI server, and `analyze_spectrum_full`) still starts cleanly offline with zero network calls, reports `library_status.missing = true` with a clear diagnostic message, and falls back to first-principles physics analysis.

## Optional Non-Shippable Libraries (User-Triggered Download Only)

The following external collections are **NOT shipped** in Spectra-Axiom because their upstream licences restrict commercial redistribution (`CC-BY-NC-4.0`, `CC-BY-SA-4.0`, or unlicenced contributors). Spectra-Axiom never downloads them automatically; users who are permitted under those licences may inspect or download them explicitly:

```bash
spectra-axiom --list-optional-libraries
spectra-axiom --download-library openspecy_nobaseline --confirm --dest ./optional_libs
```

| Optional ID | Collection | Licence & Exclusion Reason | Source URL |
|---|---|---|---|
| `openspecy_nobaseline` | Open Specy FTIR Library (nobaseline.rds) | Mixed upstream licences (package CC-BY-4.0; upstream contributors include CC-BY-NC-4.0, CC-BY-SA-4.0, and unlicenced labs — NOT commercially redistributable as a bundle) | https://d2jrxerjcsjhs7.cloudfront.net/nobaseline.rds |
| `flopp` | FLOPP & FLOPP-e FTIR Library of Plastic Particles (De Frond et al.) | CC-BY-NC-4.0 (Non-Commercial — excluded from shipped package) | https://doi.org/10.1021/acs.est.1c01788 |
| `primpke` | Primpke et al. FTIR Microplastics Reference Database | CC-BY-SA-4.0 (ShareAlike copyleft — excluded from shipped package) | https://doi.org/10.1007/s00216-018-1156-x |
| `moore_hida` | Moore Institute / HIDA Plastic Pollution FTIR Library | CC-BY-NC-4.0 (Non-Commercial — excluded from shipped package) | https://openanalysis.org/openspecy/ |
| `davidson` | Davidson Lab FTIR Polymer Library | CC-BY-NC-4.0 (Non-Commercial — excluded from shipped package) | https://openanalysis.org/openspecy/ |

### Open Specy Upstream DEV Lab Licence Audit (Why Open Specy Is Not Bundled)

Although the Open Specy R package carries a package-level `CC-BY-4.0` notice, auditing individual upstream contributing laboratories shows that redistributing its combined FTIR library commercially is not cleared:

- `FLOPP` / `FLOPP-e` (De Frond et al.): `CC-BY-NC-4.0` (Non-Commercial — **excluded**)
- `Moore Institute / HIDA`: `CC-BY-NC-4.0` (Non-Commercial — **excluded**)
- `Julia, Davidson`: `CC-BY-NC-4.0` (Non-Commercial — **excluded**)
- `Primpke et al.`: `CC-BY-SA-4.0` (ShareAlike copyleft — **excluded**)
- `Rachel Kozloski` / `Kimmel Center`: no explicit commercial redistribution licence (**excluded**)
- `Gicquel et al. 2024`: computed synthetic spectra (**excluded**)
