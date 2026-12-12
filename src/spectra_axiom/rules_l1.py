"""Stage 2: Deterministic mask-aware Level 1 functional-group rules with truncated verification handling."""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from spectra_axiom.opus_io import Spectrum


@dataclass(frozen=True)
class BandSpec:
    """Diagnostic IR absorption band specification."""

    name: str
    low_cm1: float
    high_cm1: float
    required: bool = True
    min_snr: float = 5.0
    min_abs: float = 0.015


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
            BandSpec("ch_stretch", 2830.0, 2980.0, required=True, min_snr=5.0, min_abs=0.02),
            BandSpec("ch_bend", 1430.0, 1485.0, required=True, min_snr=4.0, min_abs=0.015),
        ),
        notes="Saturated hydrocarbon chains common in polyolefins, rubbers, lubricants, and adhesive backbones.",
    ),
    GroupRule(
        group_id="aromatic_ring",
        label="Aromatic Ring (C=C)",
        chemical_class="aromatic_polymer_or_resin",
        bands=(
            BandSpec("ar_cc_1600", 1580.0, 1620.0, required=True, min_snr=4.5, min_abs=0.015),
            BandSpec("ar_cc_1500", 1485.0, 1522.0, required=True, min_snr=4.5, min_abs=0.015),
            BandSpec("ar_ch_stretch", 3010.0, 3095.0, required=False, min_snr=3.5, min_abs=0.01),
        ),
        notes="Phenyl ring stretching doublet characteristic of epoxy, PET, PC, PS, ABS, and aromatic PU.",
    ),
    GroupRule(
        group_id="ester_carbonyl",
        label="Ester / Acrylate Carbonyl (C=O + C-O)",
        chemical_class="ester_acrylate_polyester",
        bands=(
            BandSpec("ester_co", 1715.0, 1755.0, required=True, min_snr=6.0, min_abs=0.025),
            BandSpec("ester_coc", 1140.0, 1285.0, required=True, min_snr=4.5, min_abs=0.02),
        ),
        notes="Strong ester/acrylate carbonyl paired with C-O stretch (PET, PMMA, acrylates, plasticizers).",
    ),
    GroupRule(
        group_id="amide_urethane",
        label="Amide / Urethane (NH-C=O)",
        chemical_class="polyamide_or_polyurethane",
        bands=(
            BandSpec("amide_i", 1630.0, 1710.0, required=True, min_snr=5.0, min_abs=0.02),
            BandSpec("amide_ii", 1510.0, 1575.0, required=True, min_snr=4.5, min_abs=0.018),
            BandSpec("nh_stretch", 3240.0, 3460.0, required=True, min_snr=4.0, min_abs=0.015),
        ),
        notes="Amide I/II + N-H stretching triad for polyamides (nylon) and polyurethanes.",
    ),
    GroupRule(
        group_id="cured_epoxy_ether",
        label="Cured Epoxy (Bisphenol-A Aryl Ether + OH)",
        chemical_class="thermoset_epoxy",
        bands=(
            BandSpec("bpa_ar_1508", 1500.0, 1520.0, required=True, min_snr=5.0, min_abs=0.02),
            BandSpec("aryl_ether_1245", 1225.0, 1265.0, required=True, min_snr=5.0, min_abs=0.02),
            BandSpec("alkyl_ether_1035", 1020.0, 1055.0, required=True, min_snr=4.0, min_abs=0.015),
            BandSpec("hydroxyl_oh", 3200.0, 3560.0, required=True, min_snr=3.5, min_abs=0.015),
        ),
        notes="Distinguishes cured bisphenol-A epoxy adhesive by aromatic ether + secondary hydroxyl signature.",
    ),
    GroupRule(
        group_id="isocyanate_nco",
        label="Free Isocyanate (-N=C=O)",
        chemical_class="uncured_pu_isocyanate",
        bands=(
            BandSpec("nco_asym", 2250.0, 2288.0, required=True, min_snr=6.0, min_abs=0.02),
        ),
        notes="Preserved by narrow CO2 mask (2295-2395 cm^-1); flags uncured PU adhesive or residual MDI/TDI.",
    ),
    GroupRule(
        group_id="nitrile_cn",
        label="Nitrile (-C#N)",
        chemical_class="nitrile_rubber_or_abs_san",
        bands=(
            BandSpec("cn_stretch", 2215.0, 2248.0, required=True, min_snr=5.0, min_abs=0.015),
        ),
        notes="Diagnostic for NBR rubber, ABS/SAN, and cyanoacrylate; often obscured in diamond ATR phonon band.",
    ),
    GroupRule(
        group_id="siloxane_pdms",
        label="Siloxane / Silicone (Si-O-Si + Si-CH3)",
        chemical_class="silicone_elastomer_or_oil",
        bands=(
            BandSpec("siosi_stretch", 1000.0, 1130.0, required=True, min_snr=6.0, min_abs=0.025),
            BandSpec("sich3_sym", 1252.0, 1268.0, required=True, min_snr=5.0, min_abs=0.02),
            BandSpec("sic_rock", 780.0, 825.0, required=True, min_snr=5.0, min_abs=0.02),
        ),
        notes="Sharp 1260 cm^-1 Si-CH3 rock + Si-O-Si doublet + 800 cm^-1 rock; key for silicone damping/contaminants.",
    ),
    GroupRule(
        group_id="carbonate_caco3",
        label="Carbonate Mineral Filler (CaCO3)",
        chemical_class="inorganic_filler",
        bands=(
            BandSpec("co3_v3", 1400.0, 1475.0, required=True, min_snr=5.0, min_abs=0.025),
            BandSpec("co3_v2", 868.0, 882.0, required=True, min_snr=5.0, min_abs=0.018),
            BandSpec("co3_v4", 706.0, 718.0, required=True, min_snr=4.0, min_abs=0.012),
        ),
        notes="Calcite/CaCO3 filler triad; 712 cm^-1 v4 band tests detector low-wavenumber cutoff handling.",
    ),
)


def _evaluate_band(spec: Spectrum, band: BandSpec) -> BandEvidence:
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
    obs_frac = float(np.sum(observable)) / float(n_total)
    if obs_frac < 0.5:
        return BandEvidence(
            band_name=band.name,
            window_cm1=(band.low_cm1, band.high_cm1),
            required=band.required,
            state="MASKED",
        )

    idx_obs = np.flatnonzero(observable)
    vals = spec.corrected[idx_obs]
    best_local = int(np.argmax(vals))
    best_idx = int(idx_obs[best_local])
    peak_val = float(spec.corrected[best_idx])
    peak_wn = float(wn[best_idx])
    snr = peak_val / max(spec.sigma_noise, 1e-5)

    state = "DETECTED" if (peak_val >= band.min_abs and snr >= band.min_snr) else "NOT_DETECTED"
    return BandEvidence(
        band_name=band.name,
        window_cm1=(band.low_cm1, band.high_cm1),
        required=band.required,
        state=state,
        peak_cm1=round(peak_wn, 1),
        peak_abs=round(peak_val, 4),
        snr=round(snr, 1),
    )


def evaluate_level1_rules(
    spec: Spectrum,
    rules: tuple[GroupRule, ...] = DEFAULT_L1_RULES,
) -> Level1Report:
    """Evaluate mask-aware Level 1 functional-group rules on a conditioned spectrum."""
    findings: list[Level1Finding] = []

    for rule in rules:
        evidences = [_evaluate_band(spec, band) for band in rule.bands]
        req_ev = [e for e in evidences if e.required]
        opt_ev = [e for e in evidences if not e.required]

        req_unobs = [e for e in req_ev if e.state in ("OUT_OF_RANGE", "MASKED")]
        req_obs = [e for e in req_ev if e.state in ("DETECTED", "NOT_DETECTED")]
        req_detected = [e for e in req_obs if e.state == "DETECTED"]
        req_failed = [e for e in req_obs if e.state == "NOT_DETECTED"]

        peaks = [e.peak_cm1 for e in evidences if e.state == "DETECTED" and e.peak_cm1 is not None]
        unobs_names = [f"{e.band_name} ({e.state})" for e in evidences if e.state in ("OUT_OF_RANGE", "MASKED")]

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

        if len(req_failed) > 0:
            findings.append(
                Level1Finding(
                    group_id=rule.group_id,
                    label=rule.label,
                    chemical_class=rule.chemical_class,
                    status="ABSENT",
                    confidence=0.0,
                    min_required_snr=None,
                    truncated_verification=len(req_unobs) > 0,
                    supporting_peaks_cm1=peaks,
                    unobservable_bands=unobs_names,
                    band_evidence=evidences,
                    explanation="One or more observable required diagnostic bands were not detected above noise.",
                )
            )
            continue

        # All observable required bands passed.
        min_snr = min(float(e.snr) for e in req_detected if e.snr is not None)
        raw_conf = min(0.95, 0.55 + 0.04 * min(min_snr, 10.0))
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
                    supporting_peaks_cm1=peaks,
                    unobservable_bands=unobs_names,
                    band_evidence=evidences,
                    explanation=(
                        "Observable required bands passed, but verification is truncated because "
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
                    supporting_peaks_cm1=peaks,
                    unobservable_bands=unobs_names,
                    band_evidence=evidences,
                    explanation="All required diagnostic bands detected above SNR and absorbance thresholds.",
                )
            )

    return Level1Report(
        modality=spec.modality,
        wavenumber_range_cm1=(round(spec.min_wn, 1), round(spec.max_wn, 1)),
        sigma_noise=round(spec.sigma_noise, 6),
        findings=findings,
    )
