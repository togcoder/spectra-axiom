# Spectra-Axiom Reference Library (`docs/LIBRARY.md`)

## Commercial Redistribution Policy

Spectra-Axiom bundles **only** experimental FTIR reference spectra whose upstream record explicitly grants **commercial redistribution** (`CC0`, `CC-BY-4.0`, `CC BY 3.0 AU`, `Public Domain`, `MIT`, or `BSD`).

- **Strict licence gate:** Zero `CC-BY-NC*`, zero `CC-BY-SA*`, zero `UK OGL`, zero `GPL`, zero blank/unspecified licences, and zero computed/simulated spectra.
- **Strict DEV/EXAM non-overlap:** Zero spectra from any held-out arena DEV lab (`Primpke`, `Davidson`, `Kozloski`, `FLOPP`, `Moore`, `Kimmel`, `Gicquel`) or EXAM/KIT lab (`Adamopoulou`, `Carvalho`, `HPU`, `MicroplastiX`, `NREL`, `PSLC`, `RRUFF`, `Sukumaran`, `SWGDRUG`, `Granek and Teague`). Every new Round 3 candidate was additionally screened against all `43,569` arena cache spectra (`650–3900 cm^-1` Pearson `r < 0.992`; max kept `r = 0.9919`, `16` borderline matches dropped).
- **Required-band physical audit:** Every spectrum passed both `_vectorized_lib_physics_mask` and group-specific vibrational band checks (including a cellulose nitrate rejection rule rejecting strong `NO2/N-O` bands at `1620–1680`, `1265–1305`, and `820–865 cm^-1` so nitrocellulose membrane filters never contaminate `cellulose`), plus cross-batch (`r > 0.995`) and intra-source (`r > 0.999`) deduplication. In total, `647` candidate spectra were rejected before bundling.
- **Uniform grid:** All spectra are stored on the standard `402.0–3996.0 cm^-1` (`6.0 cm^-1` step, `600` points) absorbance grid with `NaN` outside each instrument's measured wavenumber bounds.

## Bundled Commercially Redistributable Library (Round 3)

- **Package path:** `src/spectra_axiom/data/shippable_library.npz` (2049.0 KB)
- **Stored audited pool (`batch_tag`):** `1066` spectra (`r2_base=510`, `r3_new=556`) across **43** verified commercial/public-domain sources.
- **Default active coreset (`coreset_keep=True`):** **`510`** spectra (`r2_base=214`, `r3_new=296`) spanning **all `43/43` verified commercial sources**, **all `25` in-scope material groups**, plus **`77`** audited `OOD` confounders.
- **Core-trimmed stratified Kennard-Stone coreset (`r3_factory_coreset`):** Trims redundant single-lab duplicates in oversized buckets (`>10` spectra, e.g. `zen.10736650`, `zen.14170891`, `usgs.splib07a`) by discarding the outer 20% distance tail from each bucket medoid in EMSC/1st-derivative space before medoid-seeded Kennard-Stone selection (preventing outlier amplification), while retaining 100% of thin/new workshop groups (`pc`, `pu`, `fluoro`, `diene`, `pvoh`, `vinylester`, `peek`, `peg`, `sulfone`, `polyamide`, `acrylic`, `epoxy`, `cellulose`, `pan`, `polyimide`, `protein`) and keeping `coreset_keep.sum() == 510` exact (preserving full backward parity with Round 2 `510`-spectrum wiring contracts). All `510` `r2_base` rows remain intact bit-for-bit when `SPECTRA_AXIOM_OFF=r3_factory_expansion` is set, and all `1,066` audited rows load when `SPECTRA_AXIOM_OFF=r3_factory_coreset` is set.

### All Bundled Commercial & Public-Domain Sources (43 Active Sources)

| Source ID | Batch | Licence | Dataset & Link / DOI | Instrument / Mode | How Label Is Known | Required-Band Audit | Spectra (Pool / Active) | Audited Active Groups |
|---|---|---|---|---|---|---|---:|---|
| `curtin.fn6a` | `r3_new` | `CC BY 3.0 AU` | Curtin University — ATR-FTIR dataset of 3D-printing polymer filaments — https://doi.org/10.25917/fn6a-az80 (landing page: https://researchdata.edu.au/exploratory-analysis-infrared-printing-polymers/3856792) | ATR-FTIR | Commercial 3D-printing filaments (PLA/PETG polyesters, ABS/HIPS styrenics) curated via Kennard-Stone coreset (8/group) | Pass; dropped 4 dup_intra_source | 34 / 16 | polyester (8), styrenic (8) |
| `fig.24593022` | `r3_new` | `CC-BY-4.0` | Multi-polymer microplastic ATR-FTIR reference collection (Figshare 24593022 v1) — https://doi.org/10.6084/m9.figshare.24593022.v1 | ATR-FTIR | Commercial reference polymers covering 11 groups (PMMA, PE, PP, PAN, PC, PA, PET, PU, PVC, PVOH, PS/ABS, PVAc/EVA) | Pass; dropped 14 arena_overlap, 1 dup_r2_base, 1 dup_intra_source | 37 / 37 | acrylic (5), olefin (5), pan (1), pc (1), polyamide (2), polyester (5), pu (1), pvc (2), pvoh (3), styrenic (8), vinylester (4) |
| `gh.br3nr` | `r3_new` | `MIT` | br3nr / Curtin — Microplastic Discriminant Analysis FTIR reflectance/ATR dataset — https://github.com/br3nr/microplastic-da | FTIR reflectance / ATR-FTIR | Known polymer pellets/fragments (PE, PP) validated by physics mask (103 low-SNR/distorted reflectance scans rejected by audit) | Pass; dropped 103 axiom_physics_mask | 6 / 6 | olefin (6) |
| `gh.erir_pigments` | `r3_new` | `MIT` | Rivas, G. et al. — ERIR Pigment Spectral Database — https://github.com/gabirivas25/erir-pigment-spectral-database (DOI: `10.5281/zenodo.24082163`) | External reflection / ATR-FTIR | Verified mineral/inorganic pigment standards (carbonates, metal oxides, silicates) | Pass; dropped 1 oxide_missing_MO | 14 / 14 | carbonate (8), oxide (4), silicate (2) |
| `gh.kosobrodova` | `r3_new` | `MIT` | Kosobrodova, E. — Polymer Database (Sydney Plasma/Polymer ATR-FTIR library) — https://github.com/ElenaKosobrodova/polymer-database | ATR-FTIR (600–4000 cm^-1) | Reference commercial polymer sheets/films (PTFE, PVDF, PC, PEEK, PSU, PES, PA6, PET, PI, PU, PDMS, PS, PE, PP, cellulose) | Pass; dropped 1 axiom_physics_mask | 15 / 15 | cellulose (1), fluoro (2), olefin (2), pc (1), peek (1), polyamide (1), polyester (1), polyimide (1), pu (1), silicone (1), styrenic (1), sulfone (2) |
| `usgs.splib07a` | `r3_new` | `Public Domain (US Govt)` | Kokaly, R. F. et al. (2017) — USGS Spectral Library Version 7 (splib07a, Nicolet NIC4) — https://doi.org/10.5066/F7RR1WDJ (USGS Data Series 1035, `10.3133/ds1035`) | Nicolet NIC4 FT-IR reflectance (1.12–216 um) | Geologically & XRD-verified USGS mineral standards (carbonates, oxides, silicates, sulfates, Mylar polyester, and IR-inactive sulfide/halide OOD standards); transformed as both R and 1-R and Kennard-Stone curated | Pass; dropped 266 axiom_physics_mask, 86 silicate_missing_SiO, 39 sulfate_missing_SO4 | 181 / 67 | OOD (10), carbonate (10), oxide (12), polyester (1), silicate (22), sulfate (12) |
| `zen.10409160` | `r3_new` | `CC0` | Karapin-Springorum, L. & Sarycheva, A. (2023) — Battery interphase compound IR database — https://zenodo.org/records/10409160 (DOI: `10.5281/zenodo.10409160`) | ATR-FTIR | Reagent-grade reference chemicals (lithium carbonate, polyethylene glycol PEG) | Pass (100% of ingested rows passed) | 2 / 2 | carbonate (1), peg (1) |
| `zen.10736650` | `r2_base` | `CC-BY-4.0` | Villegas Camacho, O. et al. (2024) — FTIR-Plastics (6 prevalent industrial polymers) — https://zenodo.org/records/10736650 (DOI: `10.5281/zenodo.10736650`) | ATR-FTIR (industrial polymer standards) | Resin-grade polymer pellets/samples labeled by resin code (HDPE, LDPE, PP, PET, PS, PVC) | Pass (100% of ingested rows passed) | 210 / 66 | olefin (26), polyester (14), pvc (12), styrenic (14) |
| `zen.1098206` | `r3_new` | `CC-BY-4.0` | Wu, T. & Chen, B. (2017) — Porous conductive thermoplastic polyurethane (neat TPU control) — https://zenodo.org/records/1098206 (DOI: `10.5281/zenodo.1098206`) | ATR-FTIR | Neat thermoplastic polyurethane (TPU) base polymer control | Pass (100% of ingested rows passed) | 1 / 1 | pu (1) |
| `zen.11393021` | `r3_new` | `CC-BY-4.0` | Lorber, R. & Slapnik, J. (2024) — FT-IR collected polymer data — https://zenodo.org/records/11393021 (DOI: `10.5281/zenodo.11393021`) | ATR-FTIR | Neat thermoplastic controls (polyolefin, styrenic) | Pass (100% of ingested rows passed) | 2 / 2 | olefin (1), styrenic (1) |
| `zen.12570844` | `r2_base` | `CC-BY-4.0` | Belt, T. et al. (2024) — Acetylated wood degradation by brown-rot fungi — https://zenodo.org/records/12570844 (DOI: `10.5281/zenodo.12570844`) | ATR-FTIR | Acetylated wood controls (retained in r2_base for expansion-OFF parity; masked from OOD in active coreset due to cellulose overlap) | Pass (100% of ingested rows passed) | 10 / 1 | OOD (1) |
| `zen.13890906` | `r3_new` | `CC-BY-4.0` | Bakar, M. & Sola-Wdowska, M. (2024) — Aging & Mullins stress softening of NBR and NR rubbers — https://zenodo.org/records/13890906 (DOI: `10.5281/zenodo.13890906`) | ATR-FTIR | Formulated nitrile-butadiene rubber (NBR) and natural rubber (NR) elastomer sheets (diene group) | Pass (100% of ingested rows passed) | 4 / 4 | diene (4) |
| `zen.14170891` | `r2_base+r3_new` | `CC-BY-4.0` | Toffolo, M. (2024) — FTIR spectral library of major components of archaeological sediments — https://zenodo.org/records/14170891 (DOI: `10.5281/zenodo.14170891`) | KBr transmission & ATR-FTIR | Curated mineral, sediment, and organic standard reference library; K2SO4/MgSO4 re-indexed as sulfate in r3_new | Pass (100% of ingested rows passed) | 150 / 84 | OOD (30), carbonate (6), cellulose (2), epoxy (2), oxide (6), polyester (2), protein (4), silicate (22), sulfate (10) |
| `zen.14469240` | `r3_new` | `CC-BY-4.0` | Severe, E. & Quinton, J. (2024) — Microplastics detachment from soil (polymer controls) — https://zenodo.org/records/14469240 (DOI: `10.5281/zenodo.14469240`) | ATR-FTIR | Known polymer test standards (PE/PP olefins, PS styrenics) | Pass (100% of ingested rows passed) | 4 / 4 | olefin (2), styrenic (2) |
| `zen.14627133` | `r2_base` | `CC-BY-4.0` | Štěpanovská, E. et al. (2026) — Pristine polymer foils (PI, PMMA) — https://zenodo.org/records/14627133 (DOI: `10.5281/zenodo.14627133`) | ATR-FTIR | Unmodified pristine Kapton polyimide and PMMA reference foils before ion implantation | Pass; dropped 1 dup_r2_base | 2 / 2 | acrylic (1), polyimide (1) |
| `zen.15277130` | `r3_new` | `CC-BY-4.0` | Zhdanov, I. (2026) — MICROSCAN database (Arctic microplastic IR spectra, v2 record 18783909) — https://zenodo.org/records/15277130 (DOI: `10.5281/zenodo.15277130`) | ATR-FTIR / micro-FTIR | Verified polymer microplastic reference/field particles (PE, PP, PS); stratified Kennard-Stone coreset (12 PE, 12 PP, 12 PS) | Pass; dropped 2 arena_overlap | 120 / 34 | olefin (22), styrenic (12) |
| `zen.17195859` | `r2_base` | `CC-BY-4.0` | Rebocho, A. T. et al. (2025) — Biopolymer FT-IR spectra (PHBV) — https://zenodo.org/records/17195859 (DOI: `10.5281/zenodo.17195859`) | ATR-FTIR | Purified PHBV biopolyester standard (non-polymer OOD rows masked in active coreset) | Pass; dropped 3 axiom_physics_mask, 1 dup_r2_base | 3 / 1 | polyester (1) |
| `zen.17349648` | `r3_new` | `CC-BY-4.0` | Berg, H. & Russo, S. (2025) — FTIR analysis of epoxy adhesive (Prisma sculpture, RAA) — https://zenodo.org/records/17349648 (DOI: `10.5281/zenodo.17349648`) | ATR-FTIR | Cured bisphenol-A epoxy resin samples (6 Kennard-Stone prototypes) | Pass (100% of ingested rows passed) | 8 / 6 | epoxy (6) |
| `zen.17435008` | `r2_base` | `CC-BY-4.0` | Cutroneo, M. (2025) — Pristine PMMA packaging foil — https://zenodo.org/records/17435008 (DOI: `10.5281/zenodo.17435008`) | ATR-FTIR | Neat PMMA reference film prior to palladium composite doping | Pass (100% of ingested rows passed) | 1 / 1 | acrylic (1) |
| `zen.17691644` | `r2_base` | `CC-BY-4.0` | Wang, X. (2025) — FTIR of Ecoflex silicone elastomer substrates — https://zenodo.org/records/17691644 (DOI: `10.5281/zenodo.17691644`) | ATR-FTIR | Neat Ecoflex platinum-cure silicone elastomer control substrates | Pass (100% of ingested rows passed) | 3 / 3 | silicone (3) |
| `zen.18458747` | `r2_base` | `CC-BY-4.0` | Brykczynski, H. et al. (2026) — Natural wax batch-to-batch variability for oleogels — https://zenodo.org/records/18458747 (DOI: `10.5281/zenodo.18458747`) | ATR-FTIR | Natural waxes (retained in r2_base for expansion-OFF parity; masked in active coreset to avoid aliphatic CH2 collision with PE) | Pass (100% of ingested rows passed) | 15 / 1 | OOD (1) |
| `zen.18478872` | `r2_base` | `CC-BY-4.0` | Slobodkina, L. et al. (2026) — FTIR of textile fibres — https://zenodo.org/records/18478872 (DOI: `10.5281/zenodo.18478872`) | ATR-FTIR | Known commercial textile fibre standards (cotton, linen, viscose, wool, nylon, acrylic/PAN, polyester) | Pass (100% of ingested rows passed) | 8 / 8 | cellulose (4), pan (1), polyamide (1), polyester (1), protein (1) |
| `zen.18923448` | `r3_new` | `CC-BY-4.0` | Paszkiewicz, S. & Walkowiak, K. (2026) — FTIR/DSC/TGA of PEF, PET, and epoxidized NR — https://zenodo.org/records/18923448 (DOI: `10.5281/zenodo.18923448`) | ATR-FTIR | Synthesized/commercial PEF/PET polyesters and natural rubber (diene) elastomer controls | Pass (100% of ingested rows passed) | 3 / 3 | diene (1), polyester (2) |
| `zen.20517832` | `r2_base` | `CC-BY-4.0` | Herrera, E. Z. et al. (2026) — FTIR dataset of commercial pharmaceutical tablets (Paraguay) — https://zenodo.org/records/20517832 (DOI: `10.5281/zenodo.20517832`) | ATR-FTIR | Commercial API tablets (aspirin, ibuprofen, paracetamol) used as pharmaceutical OOD confounders | Pass (100% of ingested rows passed) | 24 / 12 | OOD (12) |
| `zen.20932248` | `r3_new` | `CC-BY-4.0` | Krause, B. & Zimmerer, C. (2026) — Thermoplastic polyurethane (TPU) neat controls — https://zenodo.org/records/20932248 (DOI: `10.5281/zenodo.20932248`) | ATR-FTIR | Neat TPU elastomer matrices of known nitrogen/hard-segment content prior to SWCNT doping | Pass; dropped 1 dup_intra_source | 5 / 5 | pu (5) |
| `zen.21368109` | `r3_new` | `CC-BY-4.0` | Petric, M. & Ganguly, S. (2026) — Norway spruce wood surface ATR-FTIR (PerkinElmer) — https://zenodo.org/records/21368109 (DOI: `10.5281/zenodo.21368109`) | PerkinElmer ATR-FTIR | Unburned & heat-treated Norway spruce cellulosic wood references (Kennard-Stone curated to 8 prototypes) | Pass; dropped 25 dup_intra_source, 17 cellulose_nitrocellulose_NO2 | 20 / 8 | cellulose (8) |
| `zen.23262871` | `r3_new` | `CC-BY-4.0` | Skukis, E. & Starkova, O. (2026) — Moisture-dependent viscoelasticity of TPU (RTU) — https://zenodo.org/records/23262871 (DOI: `10.5281/zenodo.23262871`) | ATR-FTIR (absorbance) | Commercial poly(tetramethylene ether) glycol-based TPU conditioned controls | Pass; dropped 1 dup_intra_source | 3 / 3 | pu (3) |
| `zen.23808798` | `r3_new` | `CC-BY-4.0` | Ura, D. P. & Szewczyk, P. K. (2026) — Polycarbonate electrospun fibre surface characterization — https://zenodo.org/records/23808798 (DOI: `10.5281/zenodo.23808798`) | ATR-FTIR | Neat bisphenol-A polycarbonate (PC) reference fibres/films | Pass; dropped 3 dup_intra_source | 3 / 3 | pc (3) |
| `zen.24662427` | `r3_new` | `CC-BY-4.0` | Gómez, L. & Herrera, E. (2026) — Aregua_Clays_dataset (XRD & ATR-FTIR of clays) — https://zenodo.org/records/24662427 (DOI: `10.5281/zenodo.24662427`) | ATR-FTIR (400–4000 cm^-1) | XRD-confirmed clay and kaolinite silicate mineral samples (Kennard-Stone curated to 12 prototypes) | Pass (100% of ingested rows passed) | 20 / 12 | silicate (12) |
| `zen.25221613` | `r3_new` | `CC-BY-4.0` | Konukman, K. & Atalay, Ö. (2026) — LDPE reference films in diatomite/MCC study — https://zenodo.org/records/25221613 (DOI: `10.5281/zenodo.25221613`) | ATR-FTIR point spectra | Neat low-density polyethylene (LDPE) control films | Pass; dropped 1 axiom_physics_mask | 2 / 2 | olefin (2) |
| `zen.25733914` | `r2_base` | `CC-BY-4.0` (v2.0.0 `zenodo.25417822`) | Simone, N. et al. (2026) — Open ATR-FTIR spectral library of fungal conidia on PDMS membranes — pinned to irrevocable `CC-BY-4.0` v2.0.0 https://zenodo.org/records/25417822 (DOI: `10.5281/zenodo.25417822`, bit-for-bit identical archive `md5:2b23b6789db5238a506a47e6dbdf2bb2`; v2.1.0 `25733914` was later re-tagged `cc-by-nc-4.0`) | ATR-FTIR | Blank PDMS membrane standards kept as silicone; fungal-on-PDMS OOD rows masked in active coreset due to PDMS substrate bleed | Pass (100% of ingested rows passed) | 40 / 8 | silicone (8) |
| `zen.3631551` | `r3_new` | `CC-BY-4.0` | Culebras, M. & Beaucamp, A. (2018) — Biobased lignin/TPU polymer blends (neat TPU control) — https://zenodo.org/records/3631551 (DOI: `10.5281/zenodo.3631551`) | ATR-FTIR | Neat thermoplastic elastomer polyurethane (TPU) reference control | Pass (100% of ingested rows passed) | 1 / 1 | pu (1) |
| `zen.4882967` | `r2_base` | `CC-BY-4.0` | Yazdani, A. et al. (2021) — Primary & aged fine PM from wood and coal combustion — https://zenodo.org/records/4882967 (DOI: `10.5281/zenodo.4882967`) | Transmission FTIR on PTFE/aerosol filters | Combustion aerosol OOD confounders (1 bituminous coal row masked in active coreset) | Pass (100% of ingested rows passed) | 11 / 10 | OOD (10) |
| `zen.4946433` | `r3_new` | `CC0` | Zimmermann, B. & Tkalčec, Z. (2016) — Infrared spectroscopy of fresh fungal/pollen aeroallergens — https://zenodo.org/records/4946433 (DOI: `10.5281/zenodo.4946433`) | FTIR spectroscopy | Verified botanical/fungal aeroallergen OOD confounders (Kennard-Stone curated to 12 fresh pollen prototypes to preserve precision without cellulose bleed) | Pass; dropped 52 dup_intra_source | 30 / 12 | OOD (12) |
| `zen.5392755` | `r3_new` | `CC0` | Bandi, M. & Ishizu, N. (2021) — Electrocharging face masks (reference fabric layers) — https://zenodo.org/records/5392755 (DOI: `10.5281/zenodo.5392755`) | ATR-FTIR | Control fabric/filter layers (cotton cellulose, polyester, silk protein) | Pass (100% of ingested rows passed) | 3 / 3 | cellulose (1), polyester (1), protein (1) |
| `zen.5607039` | `r2_base` | `CC-BY-4.0` | dos Santos, A. C. V. D. et al. (2021) — AFM-IR and ATR-FTIR spectra of commercial polymers — https://zenodo.org/records/5607039 (DOI: `10.5281/zenodo.5607039`) | Bruker Tensor ATR-FTIR | Commercial polyolefin grades (Hifax PP, PE copolymers) from manufacturer resin sheets | Pass; dropped 1 dup_r2_base | 4 / 4 | olefin (4) |
| `zen.5791529` | `r3_new` | `CC0` | Obradovic, B. & Vidovic, S. (2021) — Poly(vinyl alcohol) neat film control — https://zenodo.org/records/5791529 (DOI: `10.5281/zenodo.5791529`) | ATR-FTIR | Pure poly(vinyl alcohol) (PVOH) control film prior to Ag/alginate blending | Pass (100% of ingested rows passed) | 1 / 1 | pvoh (1) |
| `zen.6592243` | `r2_base` | `CC-BY-4.0` | Robinson, H. et al. (2022) — ATR-FTIR lipidomics sample quality assessment — https://zenodo.org/records/6592243 (DOI: `10.5281/zenodo.6592243`) | ATR-FTIR | Lipid standards (retained in r2_base for expansion-OFF parity; masked from OOD in active coreset due to ester/CH2 overlap) | Pass (100% of ingested rows passed) | 10 / 1 | OOD (1) |
| `zen.7445703` | `r3_new` | `CC-BY-4.0` | Wurm, F. & Netzer, F. (2022) — Single fibre coating of viscose filaments with cellulose acetate — https://zenodo.org/records/7445703 (DOI: `10.5281/zenodo.7445703`) | ATR-FTIR | Neat viscose (regenerated cellulose) and pure cellulose acetate (CA-pure) controls | Pass; dropped 9 dup_intra_source | 6 / 6 | cellulose (6) |
| `zen.7559886` | `r3_new` | `CC-BY-4.0` | Pizzichetti, A. R. P. et al. (2023) — Membrane fouling in microplastics separation (URJC) — https://zenodo.org/records/7559886 (DOI: `10.5281/zenodo.7559886`) | micro-FTIR & ATR-FTIR | Reference polyamide (PA) and polystyrene (PS) microplastics/membranes; CA membrane files rejected by nitrate-band audit (confirmed nitrocellulose NO2 bands at 1638/1278/834 cm^-1) | Pass; dropped 2 cellulose_nitrocellulose_NO2 | 4 / 4 | polyamide (2), styrenic (2) |
| `zen.7671724` | `r3_new` | `CC-BY-4.0` | Hopkins, R. J. & Sklute, E. C. (2023) — Mars-analog mineral standards — https://zenodo.org/records/7671724 (DOI: `10.5281/zenodo.7671724`) | ATR-FTIR / MIR | Synthesized & verified mineral standards (carbonates, oxides, silicates, sulfates) | Pass; dropped 1 dup_intra_source | 15 / 15 | carbonate (3), oxide (3), silicate (6), sulfate (3) |
| `zen.7877809` | `r3_new` | `CC-BY-4.0` | Varatharajan, I. & Stangarone, C. (2023) — MERTIS thermal IR spectral library of silicates — https://zenodo.org/records/7877809 (DOI: `10.5281/zenodo.7877809`) | MERTIS/Bruker Vertex 80v thermal IR (100 C) | Well-characterized geological silicate mineral powders (Kennard-Stone curated to 8 prototypes) | Pass (100% of ingested rows passed) | 10 / 8 | silicate (8) |
| `zen.7920327` | `r2_base` | `CC-BY-4.0` | Binda, G. et al. (2023) — Biotic & abiotic ageing of environmental plastics — https://zenodo.org/records/7920327 (DOI: `10.5281/zenodo.7920327`) | ATR-FTIR | Pristine and aged PE/PP/PET experimental polymer controls (7 severely oxidized olefins masked in active coreset) | Pass (100% of ingested rows passed) | 21 / 14 | olefin (7), polyester (7) |
| **Total** | **43 active sources** | **CC0 / CC-BY-4.0 / CC BY 3.0 AU / MIT / US Govt PD** | — | — | — | **647 candidates rejected** | **1066 / 510** | **25 in-scope groups + OOD** |

### Spectrum Count by Material Group (`r2_base` vs Round 3 Full Pool vs Active 510 Coreset)

| Group | `r2_base` (`N=510`) | Round 3 Full Pool (`N=1,066`) | Round 3 Active Coreset (`N=510`) | Delta (`r2_base -> Active`) |
|---|---:|---:|---:|---:|
| `OOD` | 167 | 213 | 77 | -90 |
| `acrylic` | 2 | 7 | 7 | +5 |
| `carbonate` | 6 | 35 | 28 | +22 |
| `cellulose` | 6 | 34 | 22 | +16 |
| `diene` | 0 | 5 | 5 | +5 |
| `epoxy` | 2 | 10 | 8 | +6 |
| `fluoro` | 0 | 2 | 2 | +2 |
| `olefin` | 123 | 221 | 77 | -46 |
| `oxide` | 6 | 53 | 25 | +19 |
| `pan` | 1 | 2 | 2 | +1 |
| `pc` | 0 | 5 | 5 | +5 |
| `peek` | 0 | 1 | 1 | +1 |
| `peg` | 0 | 1 | 1 | +1 |
| `polyamide` | 1 | 6 | 6 | +5 |
| `polyester` | 46 | 75 | 43 | -3 |
| `polyimide` | 1 | 2 | 2 | +1 |
| `protein` | 5 | 6 | 6 | +1 |
| `pu` | 0 | 12 | 12 | +12 |
| `pvc` | 35 | 37 | 14 | -21 |
| `pvoh` | 0 | 4 | 4 | +4 |
| `silicate` | 48 | 151 | 72 | +24 |
| `silicone` | 18 | 19 | 12 | -6 |
| `styrenic` | 35 | 104 | 48 | +13 |
| `sulfate` | 8 | 55 | 25 | +17 |
| `sulfone` | 0 | 2 | 2 | +2 |
| `vinylester` | 0 | 4 | 4 | +4 |
| **Total** | **510** | **1066** | **510** | **0 (rebalanced 15->43 sources, 16->25 groups)** |

### Honest Open Coverage Gaps in Commercially Redistributable Public FTIR Sources

After exhaustive multi-repository search across Zenodo, Figshare, Dryad, RODBUK, Curtin Research Data, USGS, and GitHub, the following industrial polymer gaps remain open or thin in verified `CC0`/`CC-BY`/`MIT`/`BSD`/`Public Domain` FTIR datasets:

- **Still 0 bundled spectra:** `pom` (polyoxymethylene / polyacetal), plus synthetic elastomers `SBR`, `EPDM`, and `CR` (our `diene` class currently covers `NBR` and `NR` only from `zen.13890906` and `zen.18923448`), and pure `EVA` copolymer (our `vinylester` class has `4` `PVAc`/vinyl-ester spectra from `fig.24593022`).
- **Thin groups (1–4 active spectra):** `peek` (1), `peg` (1), `fluoro` (2: PTFE + PVDF from `gh.kosobrodova`), `pan` (2), `polyimide` (2), `sulfone` (2), `pvoh` (4), `vinylester` (4).
- **Notable candidate archives audited and explicitly REJECTED (zero spectra bundled):**
  - `10.25917/5bee6a54e0ead` (Curtin ID cards): DataCite `rightsList: []` (blank/unspecified licence).
  - `10.15125/BATH-01709` (Bath polymer spectra): licence not verified as explicit CC-BY/CC0 commercial redistribution / format mismatch.
  - `10.6084/m9.figshare.25661520` (repackaged multi-lab archive): unverified third-party provenance / potential OpenSpecy overlap.
  - `10.5281/zenodo.7355017` (cellulose nitrate): nitrocellulose membrane substrate, not polymer cellulose.
  - `10.5281/zenodo.23689334` (PU foams): DMTA/MALDI/NMR/SEM/Py-GC-MS only, zero FTIR files.
  - `10.5281/zenodo.10511437` (silicones, CC0): 1H/29Si NMR spectra (`ppm`), zero FTIR files.
  - `10.5281/zenodo.15604585` (`FTIR-ATR.xlsx`): undocumented sample codes without verified material labels.
  - `10.5281/zenodo.7559886` (`CA_ATR` and `CA_micro-FTIR` subset only): rejected by cellulose nitrate-band audit (`1638/1278/834 cm^-1` NO2 bands; PA and PS spectra from the same archive passed and were retained).
- **Plant workaround for open gaps:** Plants that routinely inspect `POM`, `PTFE`, `EVA`, `SBR`/`EPDM`, or proprietary grades can add 3+ spectra measured on their own spectrometer in seconds using `spectra-axiom --add-reference` (see below).

## Plant's Own References (`--add-reference`)

A manufacturing plant can add its own verified resin or incoming-lot spectra directly from the CLI. Added references are stored in a persistent user directory outside the installed package (`~/.spectra_axiom/user_references`, overrideable via `SPECTRA_AXIOM_USER_DIR`), survive package upgrades, pass basic spectral QC (valid wavenumber axis, finite values, non-flat signal, automatic `%T -> Absorbance` conversion, normalization onto the standard `600`-point grid), and are merged automatically into `get_active_library()`.

```bash
# Add plant reference spectra (supports CSV, TSV, TXT, JDX, SPA, SPC, OPUS .0)
spectra-axiom --add-reference incoming_pom_lot1.csv --name pom --instrument "Bruker Alpha II"
spectra-axiom --add-reference incoming_pc_lot1.0 --name pc --instrument "Thermo Nicolet iS50"

# List stored plant references
spectra-axiom --list-references

# Identify using same-instrument preference (prefers user references matching --instrument)
spectra-axiom unknown_part.csv --instrument "Bruker Alpha II"

# Remove by reference ID, material name/group, or 'all'
spectra-axiom --remove-reference pom
```

- **Per-group same-instrument preference:** When `--instrument <name>` (or `spectra_axiom.library.set_active_instrument(name)`) is set, matching-instrument plant references are preferred **per material group** (placed first and replacing different-instrument references of that same group), while preserving user references of all other material groups measured on other instruments.
- **Isolation guarantee:** Explicit benchmark/programmatic overrides via `spectra_axiom.library.use(custom_lib)` bypass user references completely, and `SPECTRA_AXIOM_OFF=user_references` disables user-reference merging cleanly.

## Feature Switches (`SPECTRA_AXIOM_OFF`) & Offline Behavior

- `SPECTRA_AXIOM_OFF=r3_factory_expansion`: Filters `shippable_library.npz` strictly to `batch_tag == "r2_base"` (`510` spectra), reproducing the exact Round 2 baseline without duplicate files.
- `SPECTRA_AXIOM_OFF=r3_factory_coreset`: Loads the full un-thinned `1,066`-spectrum commercial pool (`coreset_keep` filter bypassed).
- `SPECTRA_AXIOM_OFF=user_references`: Disables auto-merging persistent plant references from `~/.spectra_axiom/user_references`.
- `SPECTRA_AXIOM_OFF=shipped_library` / `v5_identify` / `v5_mix` / `v5`: Disables the bundled library or v5 engines.
- **Programmatic swap (`bench/arena.py` contract):** `spectra_axiom.library.use(custom_lib)` and `spectra_axiom.library.reset()`.
- **Custom path override:** `SPECTRA_AXIOM_LIBRARY_PATH=/path/to/library.npz`.
- **Missing library offline guarantee:** If `shippable_library.npz` is absent, `spectra-axiom` starts cleanly offline with zero network calls and falls back to first-principles vibrational physics.

## Optional Non-Shippable Libraries (User-Triggered Download Only)

The following external collections are **NOT shipped** in Spectra-Axiom because their upstream licences restrict commercial redistribution (`CC-BY-NC-4.0`, `CC-BY-SA-4.0`, or unlicenced contributors). Spectra-Axiom never downloads them automatically; users permitted under those licences may inspect or download them explicitly:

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

- `FLOPP` / `FLOPP-e` (De Frond et al.): `CC-BY-NC-4.0` (Non-Commercial — **excluded**)
- `Moore Institute / HIDA`: `CC-BY-NC-4.0` (Non-Commercial — **excluded**)
- `Julia, Davidson`: `CC-BY-NC-4.0` (Non-Commercial — **excluded**)
- `Primpke et al.`: `CC-BY-SA-4.0` (ShareAlike copyleft — **excluded**)
- `Rachel Kozloski` / `Kimmel Center`: no explicit commercial redistribution licence (**excluded**)
- `Gicquel et al. 2024`: computed synthetic spectra (**excluded**)

