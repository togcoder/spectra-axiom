"""Stage 2: Deterministic mask-aware Level 1 functional-group rules with local peak prominence & FWHM checks."""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
from spectra_axiom._fast_dsp import find_peaks, peak_widths

from spectra_axiom.opus_io import Spectrum


@dataclass(frozen=True)
class BandSpec:
    """Diagnostic IR absorption band specification grounded in local peak morphology."""

    name: str
    low_cm1: float
    high_cm1: float
    required: bool = True
    min_snr: float = 5.0
    min_rel_height: float = 0.08
    min_rel_prom: float = 0.04
    max_fwhm_cm1: float | None = None
    min_fwhm_cm1: float | None = None
    veto: bool = False  # If True, detecting a strong peak in this band vetoes the rule.


@dataclass(frozen=True)
class GroupRule:
    """Classical physicochemical IR group-frequency rule."""

    group_id: str
    label: str
    chemical_class: str
    bands: tuple[BandSpec, ...]
    notes: str = ""


@dataclass
class BandEvidence:
    """Observed or masked status of one diagnostic band."""

    band_name: str
    window_cm1: tuple[float, float]
    required: bool
    state: str  # DETECTED | NOT_DETECTED | OUT_OF_RANGE | MASKED
    peak_cm1: float | None = None
    peak_abs: float | None = None
    rel_height: float | None = None
    rel_prominence: float | None = None
    fwhm_cm1: float | None = None
    snr: float | None = None


@dataclass
class Level1Finding:
    """Structured Level 1 decision for a functional group."""

    group_id: str
    label: str
    chemical_class: str
    status: str  # PRESENT | PROBABLE_TRUNCATED | MASKED_UNOBSERVABLE | ABSENT
    confidence: float
    min_required_snr: float | None
    truncated_verification: bool
    supporting_peaks_cm1: list[float] = field(default_factory=list)
    unobservable_bands: list[str] = field(default_factory=list)
    band_evidence: list[BandEvidence] = field(default_factory=list)
    explanation: str = ""


@dataclass
class Level1Report:
    """Aggregated Level 1 report for a conditioned spectrum."""

    modality: str
    wavenumber_range_cm1: tuple[float, float]
    sigma_noise: float
    findings: list[Level1Finding]

    @property
    def present_groups(self) -> list[Level1Finding]:
        return [f for f in self.findings if f.status in ("PRESENT", "PROBABLE_TRUNCATED")]

    @property
    def masked_groups(self) -> list[Level1Finding]:
        return [f for f in self.findings if f.status == "MASKED_UNOBSERVABLE"]


DEFAULT_L1_RULES: tuple[GroupRule, ...] = (
    GroupRule(
        group_id="aliphatic_ch",
        label="Aliphatic C-H (CH2/CH3)",
        chemical_class="hydrocarbon_backbone",
        bands=(
            BandSpec("ch_stretch", 2830.0, 2980.0, required=True, min_snr=6.0, min_rel_height=0.08, min_rel_prom=0.04),
            BandSpec("ch_bend", 1425.0, 1485.0, required=True, min_snr=5.0, min_rel_height=0.06, min_rel_prom=0.03),
        ),
        notes="Saturated hydrocarbon chains (polyolefins, rubbers, mineral oils, paraffin wax, adhesive backbones).",
    ),
    GroupRule(
        group_id="aromatic_ring",
        label="Aromatic Ring (C=C)",
        chemical_class="aromatic_polymer_or_resin",
        bands=(
            BandSpec("ar_cc_1600", 1575.0, 1625.0, required=True, min_snr=5.0, min_rel_height=0.06, min_rel_prom=0.03, max_fwhm_cm1=65.0),
            BandSpec("ar_cc_1500", 1485.0, 1525.0, required=True, min_snr=5.0, min_rel_height=0.08, min_rel_prom=0.04, max_fwhm_cm1=60.0),
            BandSpec("ar_ch_stretch", 3010.0, 3095.0, required=False, min_snr=4.0, min_rel_height=0.05, min_rel_prom=0.02),
        ),
        notes="Phenyl ring stretching doublet (PS, ABS, PC, PET, PBT, epoxy, phenolic, polyimide).",
    ),
    GroupRule(
        group_id="ester_carbonyl",
        label="Ester / Acrylate / Polyester Carbonyl (C=O + C-O)",
        chemical_class="ester_acrylate_polyester",
        bands=(
            BandSpec("ester_co", 1710.0, 1765.0, required=True, min_snr=6.0, min_rel_height=0.12, min_rel_prom=0.08, max_fwhm_cm1=70.0),
            BandSpec("ester_coc", 1100.0, 1295.0, required=True, min_snr=5.0, min_rel_height=0.12, min_rel_prom=0.06),
        ),
        notes="Strong ester/acrylate/triglyceride carbonyl paired with C-O stretch (PET, PMMA, SGA, phthalates, oils).",
    ),
    GroupRule(
        group_id="imide_carbonyl",
        label="Imide Ring (Polyimide / PEI)",
        chemical_class="polyimide",
        bands=(
            BandSpec("imide_asym_co", 1768.0, 1792.0, required=True, min_snr=5.0, min_rel_height=0.06, min_rel_prom=0.03, max_fwhm_cm1=35.0),
            BandSpec("imide_sym_co", 1705.0, 1742.0, required=True, min_snr=6.0, min_rel_height=0.25, min_rel_prom=0.15, max_fwhm_cm1=55.0),
            BandSpec("imide_cn", 1350.0, 1395.0, required=True, min_snr=5.0, min_rel_height=0.18, min_rel_prom=0.10, max_fwhm_cm1=55.0),
        ),
        notes="Characteristic imide doublet (1778 + 1720 cm^-1) and C-N stretch (~1375 cm^-1) for Kapton/Upilex/PEI.",
    ),
    GroupRule(
        group_id="amide_urethane",
        label="Amide / Urethane / Protein (NH-C=O)",
        chemical_class="polyamide_pu_or_protein",
        bands=(
            BandSpec("amide_i", 1625.0, 1710.0, required=True, min_snr=6.0, min_rel_height=0.15, min_rel_prom=0.08),
            BandSpec("amide_ii", 1515.0, 1575.0, required=True, min_snr=5.0, min_rel_height=0.12, min_rel_prom=0.06),
            BandSpec("nh_stretch", 3220.0, 3460.0, required=True, min_snr=5.0, min_rel_height=0.08, min_rel_prom=0.05),
        ),
        notes="Amide I/II + N-H triad for PA6/PA12, TPU/PU adhesives, and proteinaceous biological contaminants.",
    ),
    GroupRule(
        group_id="cured_epoxy_ether",
        label="Cured Epoxy / Phenolic Aryl Ether + OH",
        chemical_class="thermoset_epoxy_phenolic",
        bands=(
            BandSpec("bpa_ar_1508", 1500.0, 1520.0, required=True, min_snr=5.0, min_rel_height=0.12, min_rel_prom=0.06, max_fwhm_cm1=45.0),
            BandSpec("aryl_ether_1245", 1220.0, 1265.0, required=True, min_snr=5.0, min_rel_height=0.12, min_rel_prom=0.06),
            BandSpec("alkyl_ether_1035", 1020.0, 1055.0, required=True, min_snr=4.5, min_rel_height=0.08, min_rel_prom=0.04),
            BandSpec("hydroxyl_oh", 3200.0, 3560.0, required=True, min_snr=4.0, min_rel_height=0.06, min_rel_prom=0.04),
        ),
        notes="Aromatic ether + secondary hydroxyl signature of cured bisphenol-A epoxy and phenolic resins.",
    ),
    GroupRule(
        group_id="isocyanate_nco",
        label="Free Isocyanate (-N=C=O)",
        chemical_class="uncured_pu_isocyanate",
        bands=(
            BandSpec("nco_asym", 2250.0, 2288.0, required=True, min_snr=6.0, min_rel_height=0.08, min_rel_prom=0.05, max_fwhm_cm1=55.0),
        ),
        notes="Preserved by narrow CO2 mask (2295-2395 cm^-1); flags uncured PU adhesive or free MDI/TDI.",
    ),
    GroupRule(
        group_id="nitrile_cn",
        label="Nitrile (-C#N)",
        chemical_class="nitrile_rubber_or_abs",
        bands=(
            BandSpec("cn_stretch", 2218.0, 2250.0, required=True, min_snr=5.0, min_rel_height=0.03, min_rel_prom=0.02, max_fwhm_cm1=35.0),
        ),
        notes="Sharp diagnostic nitrile peak for ABS, MABS, NBR rubber, and PMMA+NBR SGA adhesives.",
    ),
    GroupRule(
        group_id="fluorocarbon_cf",
        label="Fluoropolymer (C-F Intense Doublet)",
        chemical_class="fluoropolymer",
        bands=(
            BandSpec("cf_stretch_1", 1135.0, 1185.0, required=True, min_snr=6.0, min_rel_height=0.35, min_rel_prom=0.18, max_fwhm_cm1=80.0),
            BandSpec("cf_stretch_2", 1190.0, 1245.0, required=True, min_snr=6.0, min_rel_height=0.35, min_rel_prom=0.15, max_fwhm_cm1=85.0),
            BandSpec("veto_carbonyl_pc", 1700.0, 1790.0, required=False, min_snr=6.0, min_rel_height=0.15, min_rel_prom=0.08, veto=True),
            BandSpec("veto_aromatic", 1485.0, 1525.0, required=False, min_snr=6.0, min_rel_height=0.15, min_rel_prom=0.08, max_fwhm_cm1=60.0, veto=True),
        ),
        notes="Intense C-F stretching doublet (PTFE, FKM, Nafion) without carbonate/ester carbonyl or aromatic ring.",
    ),
    GroupRule(
        group_id="siloxane_pdms",
        label="Siloxane / Silicone (Si-O-Si + Sharp Si-CH3)",
        chemical_class="silicone_elastomer_or_oil",
        bands=(
            BandSpec("siosi_stretch", 1000.0, 1125.0, required=True, min_snr=6.0, min_rel_height=0.25, min_rel_prom=0.12),
            BandSpec("sich3_sharp", 1252.0, 1268.0, required=True, min_snr=6.0, min_rel_height=0.12, min_rel_prom=0.08, max_fwhm_cm1=30.0),
            BandSpec("sic_rock", 780.0, 822.0, required=True, min_snr=5.0, min_rel_height=0.18, min_rel_prom=0.10, max_fwhm_cm1=60.0),
        ),
        notes="Sharp 1260 cm^-1 Si-CH3 rock (FWHM <= 30 cm^-1) separates PDMS silicone from inorganic silicates.",
    ),
    GroupRule(
        group_id="silicate_inorganic",
        label="Inorganic Silicate / Silica / Talc / Mica / Glass (Si-O)",
        chemical_class="inorganic_silicate",
        bands=(
            BandSpec("sio_main", 960.0, 1135.0, required=True, min_snr=6.0, min_rel_height=0.55, min_rel_prom=0.45),
            BandSpec("veto_sich3", 1252.0, 1268.0, required=False, min_snr=6.0, min_rel_height=0.12, min_rel_prom=0.08, max_fwhm_cm1=30.0, veto=True),
            BandSpec("veto_hydroxyl_cellulose", 3200.0, 3550.0, required=False, min_snr=5.0, min_rel_height=0.15, min_rel_prom=0.12, min_fwhm_cm1=120.0, veto=True),
            BandSpec("veto_carbonyl", 1695.0, 1790.0, required=False, min_snr=6.0, min_rel_height=0.20, min_rel_prom=0.12, veto=True),
            BandSpec("veto_aromatic_1500", 1485.0, 1525.0, required=False, min_snr=6.0, min_rel_height=0.18, min_rel_prom=0.10, max_fwhm_cm1=55.0, veto=True),
            BandSpec("veto_ch_strong", 2830.0, 2980.0, required=False, min_snr=6.0, min_rel_height=0.25, min_rel_prom=0.15, veto=True),
        ),
        notes="Dominant inorganic Si-O stretch (960-1135 cm^-1) without silicone Si-CH3, cellulose O-H, or dominant organic backbone.",
    ),
    GroupRule(
        group_id="carbonate_caco3",
        label="Carbonate Mineral Filler (CaCO3)",
        chemical_class="inorganic_carbonate",
        bands=(
            BandSpec("co3_v3", 1390.0, 1480.0, required=True, min_snr=6.0, min_rel_height=0.25, min_rel_prom=0.15),
            BandSpec("co3_v2", 868.0, 882.0, required=True, min_snr=6.0, min_rel_height=0.12, min_rel_prom=0.08, max_fwhm_cm1=32.0),
            BandSpec("co3_v4", 706.0, 718.0, required=True, min_snr=5.0, min_rel_height=0.05, min_rel_prom=0.03, max_fwhm_cm1=28.0),
        ),
        notes="Calcite/CaCO3 filler triad requiring sharp 875 cm^-1 v2 and 712 cm^-1 v4 peaks (truncated if cutoff > 718 cm^-1).",
    ),
    GroupRule(
        group_id="alumina_hydroxide",
        label="Aluminum Hydroxide / Hydrated Mineral (Al(OH)3)",
        chemical_class="inorganic_flame_retardant",
        bands=(
            BandSpec("aloh_oh", 3350.0, 3630.0, required=True, min_snr=6.0, min_rel_height=0.35, min_rel_prom=0.25),
            BandSpec("aloh_bend", 960.0, 1140.0, required=True, min_snr=5.0, min_rel_height=0.25, min_rel_prom=0.15),
            BandSpec("veto_ch", 2830.0, 2980.0, required=False, min_snr=6.0, min_rel_height=0.15, min_rel_prom=0.08, veto=True),
        ),
        notes="Strong O-H + Al-O-H bands without dominant hydrocarbon C-H backbone.",
    ),
    GroupRule(
        group_id="polysaccharide_cellulose",
        label="Cellulose / Starch / Sugar (O-H + C-O-C Glycosidic)",
        chemical_class="polysaccharide_foreign",
        bands=(
            BandSpec("glyco_co", 990.0, 1170.0, required=True, min_snr=6.0, min_rel_height=0.45, min_rel_prom=0.30),
            BandSpec("poly_oh", 3180.0, 3550.0, required=True, min_snr=5.0, min_rel_height=0.18, min_rel_prom=0.15, min_fwhm_cm1=100.0),
            BandSpec("veto_ester", 1705.0, 1765.0, required=False, min_snr=6.0, min_rel_height=0.30, min_rel_prom=0.20, veto=True),
        ),
        notes="Cotton, paper, cardboard, starch, and sugar contaminants (broad O-H + dominant ~1030 cm^-1 C-O-C).",
    ),
    GroupRule(
        group_id="sulfate_inorganic",
        label="Inorganic Sulfate Mineral (SO4^2-: BaSO4 / CaSO4 Gypsum)",
        chemical_class="inorganic_sulfate",
        bands=(
            BandSpec("so4_v3", 1070.0, 1190.0, required=True, min_snr=6.0, min_rel_height=0.45, min_rel_prom=0.25),
            BandSpec("so4_v4", 595.0, 676.0, required=True, min_snr=5.0, min_rel_height=0.14, min_rel_prom=0.06),
            BandSpec("veto_ch", 2830.0, 2980.0, required=False, min_snr=6.0, min_rel_height=0.22, min_rel_prom=0.12, veto=True),
            BandSpec("veto_carbonyl", 1695.0, 1790.0, required=False, min_snr=6.0, min_rel_height=0.18, min_rel_prom=0.10, veto=True),
            BandSpec("veto_sich3", 1252.0, 1268.0, required=False, min_snr=6.0, min_rel_height=0.12, min_rel_prom=0.08, max_fwhm_cm1=30.0, veto=True),
            BandSpec("veto_aromatic", 1485.0, 1525.0, required=False, min_snr=6.0, min_rel_height=0.16, min_rel_prom=0.08, max_fwhm_cm1=55.0, veto=True),
            BandSpec("veto_sio_800", 780.0, 820.0, required=False, min_snr=4.5, min_rel_height=0.06, min_rel_prom=0.03, veto=True),
            BandSpec("veto_cf_1210", 1198.0, 1240.0, required=False, min_snr=6.0, min_rel_height=0.45, min_rel_prom=0.20, veto=True),
        ),
        notes="Inorganic sulfate SO4^2- v3 stretch (1070-1190 cm^-1) paired with v4 bending doublet (602-669 cm^-1) without organic/silicate/PTFE vetoes.",
    ),
    GroupRule(
        group_id="phosphate_inorganic",
        label="Inorganic Phosphate Mineral (PO4^3-: Ca3(PO4)2 / Apatite)",
        chemical_class="inorganic_phosphate",
        bands=(
            BandSpec("po4_v3", 1010.0, 1075.0, required=True, min_snr=6.0, min_rel_height=0.50, min_rel_prom=0.30),
            BandSpec("po4_v4", 552.0, 618.0, required=True, min_snr=5.0, min_rel_height=0.16, min_rel_prom=0.07),
            BandSpec("veto_ch", 2830.0, 2980.0, required=False, min_snr=6.0, min_rel_height=0.22, min_rel_prom=0.12, veto=True),
            BandSpec("veto_carbonyl", 1695.0, 1790.0, required=False, min_snr=6.0, min_rel_height=0.18, min_rel_prom=0.10, veto=True),
            BandSpec("veto_sich3", 1252.0, 1268.0, required=False, min_snr=6.0, min_rel_height=0.12, min_rel_prom=0.08, max_fwhm_cm1=30.0, veto=True),
            BandSpec("veto_oh_broad", 3200.0, 3550.0, required=False, min_snr=5.0, min_rel_height=0.25, min_rel_prom=0.15, min_fwhm_cm1=110.0, veto=True),
            BandSpec("veto_mineral_oh", 3650.0, 3710.0, required=False, min_snr=4.5, min_rel_height=0.06, min_rel_prom=0.03, max_fwhm_cm1=45.0, veto=True),
            BandSpec("veto_sio_800", 780.0, 820.0, required=False, min_snr=4.5, min_rel_height=0.06, min_rel_prom=0.03, veto=True),
            BandSpec("veto_talc_670", 655.0, 685.0, required=False, min_snr=5.0, min_rel_height=0.14, min_rel_prom=0.06, max_fwhm_cm1=48.0, veto=True),
        ),
        notes="Inorganic orthophosphate PO4^3- v3 stretch (1010-1075 cm^-1) paired with v4 doublet (564/602 cm^-1).",
    ),
    GroupRule(
        group_id="nitrate_inorganic",
        label="Inorganic Nitrate Salt (NO3^-: NaNO3 / KNO3)",
        chemical_class="inorganic_nitrate",
        bands=(
            BandSpec("no3_v3", 1340.0, 1412.0, required=True, min_snr=6.0, min_rel_height=0.50, min_rel_prom=0.30),
            BandSpec("no3_v2", 822.0, 844.0, required=True, min_snr=5.0, min_rel_height=0.12, min_rel_prom=0.06, max_fwhm_cm1=28.0),
            BandSpec("veto_ch", 2830.0, 2980.0, required=False, min_snr=6.0, min_rel_height=0.20, min_rel_prom=0.10, veto=True),
            BandSpec("veto_carbonyl", 1600.0, 1785.0, required=False, min_snr=5.0, min_rel_height=0.22, min_rel_prom=0.10, veto=True),
            BandSpec("veto_aromatic", 1485.0, 1525.0, required=False, min_snr=6.0, min_rel_height=0.18, min_rel_prom=0.08, max_fwhm_cm1=55.0, veto=True),
            BandSpec("veto_bicarb_1000", 985.0, 1060.0, required=False, min_snr=5.0, min_rel_height=0.25, min_rel_prom=0.12, veto=True),
        ),
        notes="Ionic nitrate NO3^- v3 (~1380 cm^-1) + sharp v2 out-of-plane bend (~835 cm^-1) without organic C-H/C=O or bicarbonate bands.",
    ),
)


def _detect_local_peaks(spec: Spectrum) -> tuple[np.ndarray, dict[str, np.ndarray], np.ndarray]:
    """Run local peak finding once on a conditioned spectrum."""
    wn = spec.wavenumbers
    y = np.where(spec.valid_mask, spec.corrected, 0.0)
    dx = float(np.median(np.diff(wn))) if wn.size > 1 else 2.0
    scale = spec.peak_scale
    min_h = max(0.015 * scale, 3.0 * spec.sigma_noise)
    min_p = max(0.01 * scale, 2.0 * spec.sigma_noise)
    peaks, props = find_peaks(y, height=min_h, prominence=min_p, distance=max(2, int(round(6.0 / max(dx, 0.5)))))
    if peaks.size > 0:
        widths_cm1 = peak_widths(y, peaks, rel_height=0.5)[0] * dx
    else:
        widths_cm1 = np.array([], dtype=float)
    return peaks, props, widths_cm1


def _evaluate_band(
    spec: Spectrum,
    band: BandSpec,
    peaks: np.ndarray,
    props: dict[str, np.ndarray],
    widths_cm1: np.ndarray,
) -> BandEvidence:
    wn = spec.wavenumbers
    if band.high_cm1 < spec.min_wn or band.low_cm1 > spec.max_wn:
        return BandEvidence(
            band_name=band.name,
            window_cm1=(band.low_cm1, band.high_cm1),
            required=band.required,
            state="OUT_OF_RANGE",
        )

    in_window = (wn >= band.low_cm1) & (wn <= band.high_cm1)
    n_total = int(np.sum(in_window))
    if n_total == 0:
        return BandEvidence(
            band_name=band.name,
            window_cm1=(band.low_cm1, band.high_cm1),
            required=band.required,
            state="OUT_OF_RANGE",
        )

    observable = in_window & spec.valid_mask
    if float(np.sum(observable)) / float(n_total) < 0.5:
        return BandEvidence(
            band_name=band.name,
            window_cm1=(band.low_cm1, band.high_cm1),
            required=band.required,
            state="MASKED",
        )

    scale = spec.peak_scale
    best_cand: tuple[float, int] | None = None
    for i, pk_idx in enumerate(peaks):
        pk_wn = float(wn[pk_idx])
        if pk_wn < band.low_cm1 or pk_wn > band.high_cm1 or not spec.valid_mask[pk_idx]:
            continue
        h = float(spec.corrected[pk_idx])
        prom = float(props["prominences"][i])
        fwhm = float(widths_cm1[i])
        rel_h = h / scale
        rel_p = prom / scale
        snr = h / max(spec.sigma_noise, 1e-5)

        if band.max_fwhm_cm1 is not None and fwhm > band.max_fwhm_cm1:
            continue
        if band.min_fwhm_cm1 is not None and fwhm < band.min_fwhm_cm1:
            continue
        if snr >= band.min_snr and rel_h >= band.min_rel_height and rel_p >= band.min_rel_prom:
            if best_cand is None or prom > best_cand[0]:
                best_cand = (prom, i)

    if best_cand is None:
        return BandEvidence(
            band_name=band.name,
            window_cm1=(band.low_cm1, band.high_cm1),
            required=band.required,
            state="NOT_DETECTED",
        )

    _, idx_p = best_cand
    pk_idx = int(peaks[idx_p])
    peak_val = float(spec.corrected[pk_idx])
    peak_wn = float(wn[pk_idx])
    prom = float(props["prominences"][idx_p])
    fwhm = float(widths_cm1[idx_p])
    snr = peak_val / max(spec.sigma_noise, 1e-5)

    return BandEvidence(
        band_name=band.name,
        window_cm1=(band.low_cm1, band.high_cm1),
        required=band.required,
        state="DETECTED",
        peak_cm1=round(peak_wn, 1),
        peak_abs=round(peak_val, 4),
        rel_height=round(peak_val / scale, 3),
        rel_prominence=round(prom / scale, 3),
        fwhm_cm1=round(fwhm, 1),
        snr=round(snr, 1),
    )


def evaluate_level1_rules(
    spec: Spectrum,
    rules: tuple[GroupRule, ...] = DEFAULT_L1_RULES,
) -> Level1Report:
    """Evaluate mask-aware Level 1 functional-group rules using local peak prominence & FWHM."""
    peaks, props, widths_cm1 = _detect_local_peaks(spec)
    findings: list[Level1Finding] = []

    for rule in rules:
        evidences = [_evaluate_band(spec, band, peaks, props, widths_cm1) for band in rule.bands]
        veto_tripped = any(
            band.veto and ev.state == "DETECTED" for band, ev in zip(rule.bands, evidences)
        )
        req_ev = [ev for band, ev in zip(rule.bands, evidences) if band.required and not band.veto]
        opt_ev = [ev for band, ev in zip(rule.bands, evidences) if (not band.required) and (not band.veto)]

        req_unobs = [e for e in req_ev if e.state in ("OUT_OF_RANGE", "MASKED")]
        req_obs = [e for e in req_ev if e.state in ("DETECTED", "NOT_DETECTED")]
        req_detected = [e for e in req_obs if e.state == "DETECTED"]
        req_failed = [e for e in req_obs if e.state == "NOT_DETECTED"]

        pos_peaks = [
            ev.peak_cm1
            for band, ev in zip(rule.bands, evidences)
            if (not band.veto) and ev.state == "DETECTED" and ev.peak_cm1 is not None
        ]
        unobs_names = [
            f"{ev.band_name} ({ev.state})"
            for band, ev in zip(rule.bands, evidences)
            if (not band.veto) and ev.state in ("OUT_OF_RANGE", "MASKED")
        ]

        if len(req_obs) == 0:
            findings.append(
                Level1Finding(
                    group_id=rule.group_id,
                    label=rule.label,
                    chemical_class=rule.chemical_class,
                    status="MASKED_UNOBSERVABLE",
                    confidence=0.0,
                    min_required_snr=None,
                    truncated_verification=True,
                    supporting_peaks_cm1=[],
                    unobservable_bands=unobs_names,
                    band_evidence=evidences,
                    explanation="All required diagnostic bands lie outside detector range or inside spectral masks.",
                )
            )
            continue

        if veto_tripped or len(req_failed) > 0:
            reason = (
                "Excluded by spectroscopic veto band (conflicting diagnostic signature present)."
                if veto_tripped
                else "One or more observable required diagnostic local peaks were not detected."
            )
            findings.append(
                Level1Finding(
                    group_id=rule.group_id,
                    label=rule.label,
                    chemical_class=rule.chemical_class,
                    status="ABSENT",
                    confidence=0.0,
                    min_required_snr=None,
                    truncated_verification=len(req_unobs) > 0,
                    supporting_peaks_cm1=pos_peaks,
                    unobservable_bands=unobs_names,
                    band_evidence=evidences,
                    explanation=reason,
                )
            )
            continue

        min_snr = min(float(e.snr) for e in req_detected if e.snr is not None)
        min_rel_p = min(float(e.rel_prominence) for e in req_detected if e.rel_prominence is not None)
        raw_conf = min(0.95, 0.55 + 0.03 * min(min_snr, 10.0) + 0.25 * min(min_rel_p, 0.4))
        if any(e.state == "DETECTED" for e in opt_ev):
            raw_conf = min(0.97, raw_conf + 0.02)

        if len(req_unobs) > 0:
            capped_conf = round(min(0.65, raw_conf), 3)
            findings.append(
                Level1Finding(
                    group_id=rule.group_id,
                    label=rule.label,
                    chemical_class=rule.chemical_class,
                    status="PROBABLE_TRUNCATED",
                    confidence=capped_conf,
                    min_required_snr=round(min_snr, 1),
                    truncated_verification=True,
                    supporting_peaks_cm1=pos_peaks,
                    unobservable_bands=unobs_names,
                    band_evidence=evidences,
                    explanation=(
                        "Observable required local peaks passed, but verification is truncated because "
                        f"{', '.join(unobs_names)} could not be observed; confidence capped at 0.65."
                    ),
                )
            )
        else:
            findings.append(
                Level1Finding(
                    group_id=rule.group_id,
                    label=rule.label,
                    chemical_class=rule.chemical_class,
                    status="PRESENT",
                    confidence=round(raw_conf, 3),
                    min_required_snr=round(min_snr, 1),
                    truncated_verification=False,
                    supporting_peaks_cm1=pos_peaks,
                    unobservable_bands=unobs_names,
                    band_evidence=evidences,
                    explanation="All required diagnostic local peaks passed SNR, prominence, and FWHM checks.",
                )
            )

    return Level1Report(
        modality=spec.modality,
        wavenumber_range_cm1=(round(spec.min_wn, 1), round(spec.max_wn, 1)),
        sigma_noise=round(spec.sigma_noise, 6),
        findings=findings,
    )
