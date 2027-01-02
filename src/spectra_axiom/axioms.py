"""Stage 2.5: First-Principles Spectroscopic Axiom Engine (Zero-Library Physical Chemistry Deduction)."""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
from spectra_axiom._fast_dsp import find_peaks, peak_widths

from spectra_axiom.nomenclature import resolve_plain_label
from spectra_axiom.opus_io import Spectrum
from spectra_axiom.quant_assay import format_unvalidated_gauge_warning, is_gauge_validated
from spectra_axiom.rules_l1 import Level1Report


@dataclass
class AxiomDiagnostics:
    """Quantitative physical-chemistry invariants & de novo deduction derived purely from IR physics."""

    carbonyl_class: str  # NONE | CARBONATE_ANHYDRIDE_IMIDE | ALIPHATIC_ESTER_TRIGLYCERIDE | CONJUGATED_ESTER_ACRYLATE | CARBOXYLIC_ACID_KETONE | AMIDE_PROTEIN_POLYAMIDE | METAL_CARBOXYLATE_SALT
    carbonyl_peak_cm1: float | None
    ch2_ch3_ratio: float | None
    methylene_rock_720: float
    aromaticity_index: float
    cis_unsaturation_3004: bool
    hydration_state: str  # DRY | AQUEOUS_LIQUID | H_BONDED_ORGANIC | MINERAL_HYDROXYL
    methacrylate_cure_state: str  # NOT_APPLICABLE | UNCURED_MONOMER | PARTIALLY_CURED | CURED_ACRYLATE
    estimated_cure_conversion_pct: float | None
    surface_wax_bloom: bool
    oxidation_alert: bool
    free_isocyanate_alert: bool
    de_novo_family: str
    de_novo_explanation: str
    diagnostic_signals: list[str] = field(default_factory=list)
    de_novo_family_vi: str = ""
    de_novo_role_vi: str = ""
    cure_validation_status: str = "NOT_APPLICABLE"  # NOT_APPLICABLE | NOT_VALIDATED | VALIDATED
    cure_warning: str = ""
    oxidation_warning: str = ""
    free_isocyanate_warning: str = ""


def _find_band_peak(
    wn: np.ndarray,
    y: np.ndarray,
    valid: np.ndarray,
    scale: float,
    sigma: float,
    lo: float,
    hi: float,
    *,
    min_rel_h: float = 0.06,
    min_rel_p: float = 0.03,
) -> tuple[float, float, float] | None:
    """Return (peak_wn, rel_height, fwhm_cm1) of the strongest local peak inside [lo, hi]."""
    dx = float(np.median(np.diff(wn))) if wn.size > 1 else 2.0
    y_clean = np.where(valid, y, 0.0)
    pks, props = find_peaks(
        y_clean,
        height=max(min_rel_h * scale, 4.0 * sigma),
        prominence=max(min_rel_p * scale, 2.5 * sigma),
        distance=max(2, int(round(6.0 / max(dx, 0.5)))),
    )
    if pks.size == 0:
        return None
    widths = peak_widths(y_clean, pks, rel_height=0.5)[0] * dx
    best: tuple[float, float, float, float] | None = None
    for i, idx in enumerate(pks):
        w_cm1 = float(wn[idx])
        if lo <= w_cm1 <= hi and valid[idx]:
            rel_h = float(y[idx] / scale)
            prom = float(props["prominences"][i] / scale)
            if best is None or prom > best[0]:
                best = (prom, w_cm1, rel_h, float(widths[i]))
    if best is None:
        return None
    return best[1], best[2], best[3]


def _band_rel_max(wn: np.ndarray, y: np.ndarray, valid: np.ndarray, scale: float, lo: float, hi: float) -> float:
    m = valid & (wn >= lo) & (wn <= hi)
    if not np.any(m):
        return 0.0
    return float(max(0.0, float(np.max(y[m])) / scale))


def evaluate_spectroscopic_axioms(spec: Spectrum, l1_report: Level1Report) -> AxiomDiagnostics:
    """Derive de novo chemical structure & process diagnostics strictly from vibrational physics (zero library)."""
    wn = spec.wavenumbers
    y = spec.corrected
    valid = spec.valid_mask
    scale = spec.peak_scale
    sigma = spec.sigma_noise
    signals: list[str] = []

    # 1. Aliphatic chain geometry & crystallinity (CH2/CH3, 720 cm^-1 rocking, cis =C-H 3004 cm^-1)
    ch2 = _band_rel_max(wn, y, valid, scale, 2910.0, 2932.0)
    ch3 = _band_rel_max(wn, y, valid, scale, 2948.0, 2972.0)
    ch_stretch = max(ch2, ch3)
    ch2_ch3 = round(ch2 / max(ch3, 0.02), 2) if ch_stretch >= 0.08 else None
    rock_720 = round(_band_rel_max(wn, y, valid, scale, 714.0, 728.0), 3)
    pk_3004 = _find_band_peak(wn, y, valid, scale, sigma, 2998.0, 3015.0, min_rel_h=0.06, min_rel_p=0.03)
    cis_unsat = pk_3004 is not None and pk_3004[2] <= 30.0
    if ch2_ch3 is not None and ch2_ch3 >= 1.5 and rock_720 >= 0.10:
        signals.append(f"Long crystalline -(CH2)n- chain (CH2/CH3={ch2_ch3}, 720 cm^-1 rock={rock_720:.2f})")
    if cis_unsat and pk_3004 is not None:
        signals.append(f"Cis-alkene =C-H stretch at {pk_3004[0]:.0f} cm^-1 (unsaturated oil/elastomer)")

    # 2. Aromaticity index
    ar_1500 = _band_rel_max(wn, y, valid, scale, 1488.0, 1522.0)
    ar_1600 = _band_rel_max(wn, y, valid, scale, 1580.0, 1620.0)
    ar_3050 = _band_rel_max(wn, y, valid, scale, 3015.0, 3095.0)
    ar_700_pk = _find_band_peak(wn, y, valid, scale, sigma, 692.0, 708.0, min_rel_h=0.12, min_rel_p=0.08)
    ar_num = ar_1500 + ar_1600 + ar_3050 + (ar_700_pk[1] if (ar_700_pk and ar_700_pk[2] <= 26.0) else 0.0)
    arom_idx = round(ar_num / max(ar_num + ch_stretch, 0.05), 3)
    if ar_700_pk and ar_700_pk[2] <= 24.0:
        signals.append(f"Sharp monosubstituted phenyl ring peak at {ar_700_pk[0]:.0f} cm^-1 (FWHM={ar_700_pk[2]:.0f} cm^-1)")

    # 3. Carbonyl electronic environment ruler (Hooke's law & resonance order)
    co_pk = _find_band_peak(wn, y, valid, scale, sigma, 1685.0, 1795.0, min_rel_h=0.14, min_rel_p=0.08)
    amide1_pk = _find_band_peak(wn, y, valid, scale, sigma, 1625.0, 1685.0, min_rel_h=0.15, min_rel_p=0.08)
    amide2_pk = _find_band_peak(wn, y, valid, scale, sigma, 1515.0, 1575.0, min_rel_h=0.12, min_rel_p=0.05)
    coo_salt_pk = _find_band_peak(wn, y, valid, scale, sigma, 1550.0, 1605.0, min_rel_h=0.45, min_rel_p=0.35)
    acid_945_pk = _find_band_peak(wn, y, valid, scale, sigma, 915.0, 965.0, min_rel_h=0.12, min_rel_p=0.06)

    co_class = "NONE"
    co_wn: float | None = None
    if co_pk is not None:
        co_wn = round(co_pk[0], 1)
        if co_wn >= 1765.0:
            co_class = "CARBONATE_ANHYDRIDE_IMIDE"
            signals.append(f"High-frequency C=O at {co_wn:.0f} cm^-1 (carbonate / anhydride / imide)")
        elif co_wn >= 1736.0:
            co_class = "ALIPHATIC_ESTER_TRIGLYCERIDE"
            signals.append(f"Aliphatic ester / triglyceride C=O at {co_wn:.0f} cm^-1")
        elif co_wn >= 1715.0:
            co_class = "CONJUGATED_ESTER_ACRYLATE"
            signals.append(f"Conjugated ester / acrylate / aromatic polyester C=O at {co_wn:.0f} cm^-1")
        else:
            co_class = "CARBOXYLIC_ACID_KETONE"
            signals.append(f"Low-frequency H-bonded carboxylic acid / ketone C=O at {co_wn:.0f} cm^-1")
    elif coo_salt_pk is not None and coo_salt_pk[2] <= 38.0 and amide2_pk is None:
        co_class = "METAL_CARBOXYLATE_SALT"
        co_wn = round(coo_salt_pk[0], 1)
        signals.append(f"Sharp asymmetric metal carboxylate COO- peak at {co_wn:.0f} cm^-1 (FWHM={coo_salt_pk[2]:.0f} cm^-1)")
    elif amide1_pk is not None and amide2_pk is not None:
        co_class = "AMIDE_PROTEIN_POLYAMIDE"
        co_wn = round(amide1_pk[0], 1)
        signals.append(f"Amide I ({amide1_pk[0]:.0f} cm^-1) + Amide II ({amide2_pk[0]:.0f} cm^-1) coupling")

    # 4. Hydration & O-H / N-H bonding state
    oh_broad_pk = _find_band_peak(wn, y, valid, scale, sigma, 3150.0, 3580.0, min_rel_h=0.15, min_rel_p=0.10)
    oh_sharp_mineral = _find_band_peak(wn, y, valid, scale, sigma, 3590.0, 3710.0, min_rel_h=0.08, min_rel_p=0.05)
    h2o_bend_pk = _find_band_peak(wn, y, valid, scale, sigma, 1620.0, 1660.0, min_rel_h=0.14, min_rel_p=0.08)
    al_oh_1020 = _band_rel_max(wn, y, valid, scale, 960.0, 1065.0)
    far_edge_750 = _band_rel_max(wn, y, valid, scale, 650.0, 780.0)

    is_mineral_hydroxide = (
        (oh_sharp_mineral is not None and oh_sharp_mineral[2] <= 65.0)
        or (
            oh_broad_pk is not None
            and oh_broad_pk[0] >= 3440.0
            and al_oh_1020 >= 0.40
            and far_edge_750 >= 0.25
            and co_pk is None
            and ch_stretch < 0.15
        )
    )
    if is_mineral_hydroxide:
        hydration = "MINERAL_HYDROXYL"
        oh_pos = oh_sharp_mineral[0] if oh_sharp_mineral is not None else oh_broad_pk[0]
        signals.append(f"Structural mineral hydroxyl O-H at {oh_pos:.0f} cm^-1 (Al-OH / Mg-OH / silicate)")
    elif (
        oh_broad_pk is not None
        and oh_broad_pk[2] >= 180.0
        and h2o_bend_pk is not None
        and amide2_pk is None
        and co_pk is None
        and al_oh_1020 < 0.35
    ):
        hydration = "AQUEOUS_LIQUID"
        signals.append(f"Free liquid water signature (broad O-H {oh_broad_pk[0]:.0f} cm^-1 FWHM={oh_broad_pk[2]:.0f} + H-O-H {h2o_bend_pk[0]:.0f} cm^-1)")
    elif oh_broad_pk is not None:
        hydration = "H_BONDED_ORGANIC"
    else:
        hydration = "DRY"

    # 5. Methacrylate / SGA Cure-State Axiom (interference-free triad: 1638 C=C + 1298 conj. ester + 814 =CH2 wag + C=O shift)
    cc_1638_pk = _find_band_peak(wn, y, valid, scale, sigma, 1628.0, 1650.0, min_rel_h=0.08, min_rel_p=0.04)
    conj_1298_pk = _find_band_peak(wn, y, valid, scale, sigma, 1288.0, 1310.0, min_rel_h=0.22, min_rel_p=0.12)
    vinyl_814_pk = _find_band_peak(wn, y, valid, scale, sigma, 804.0, 822.0, min_rel_h=0.06, min_rel_p=0.03)
    coc_1155 = _band_rel_max(wn, y, valid, scale, 1135.0, 1185.0)
    is_acrylate_like = (
        co_pk is not None
        and 1714.0 <= co_pk[0] <= 1738.0
        and coc_1155 >= 0.35
        and ch_stretch >= 0.15
        and ar_1500 < 0.35
    )

    cure_state = "NOT_APPLICABLE"
    cure_pct: float | None = None
    cure_validation_status = "NOT_APPLICABLE"
    cure_warning = ""
    if is_acrylate_like:
        cc_ratio = cc_1638_pk[1] if (cc_1638_pk is not None and cc_1638_pk[2] <= 28.0) else 0.0
        has_1298 = conj_1298_pk is not None and conj_1298_pk[2] <= 45.0
        has_814 = vinyl_814_pk is not None and vinyl_814_pk[2] <= 24.0
        h_1298 = conj_1298_pk[1] if has_1298 and conj_1298_pk is not None else 0.0
        h_814 = vinyl_814_pk[1] if has_814 and vinyl_814_pk is not None else 0.0

        # In urethane/amide-modified SGAs (e.g., G-53), amide/urea overlaps 1640 cm^-1 even after cure.
        # True uncured methacrylate requires conjugated 1298 cm^-1 OR vinyl 814 cm^-1 wag OR C=O <= 1724 cm^-1.
        monomer_confirmed = has_1298 or has_814 or (cc_ratio >= 0.15 and co_pk[0] <= 1724.0)
        if not monomer_confirmed and co_pk[0] >= 1725.0:
            cure_state = "CURED_ACRYLATE"
            cure_pct = 99.0 if (cc_ratio < 0.10 or not has_814) else round(float(np.clip(100.0 * (1.0 - h_814 / 0.14), 85.0, 99.0)), 1)
            cure_meas = (
                f"tín hiệu dải acrylate/methacrylate (1298/814 cm^-1 suy giảm, C=O {co_pk[0]:.0f} cm^-1, "
                f"tỷ lệ quy đổi tham khảo {cure_pct:.0f}%)"
            )
        else:
            # Blend 1638 cm^-1 and 1298 cm^-1 monomer proxies into conversion estimate
            proxy_cc = cc_ratio / 0.27
            proxy_1298 = h_1298 / 0.50 if has_1298 else proxy_cc
            monomer_frac = max(proxy_cc, proxy_1298) if has_1298 else proxy_cc
            conv = float(np.clip(100.0 * (1.0 - monomer_frac), 0.0, 99.0))
            cure_pct = round(conv, 1)
            if has_1298 or (has_814 and cc_ratio >= 0.14) or (cc_ratio >= 0.15 and co_pk[0] <= 1724.0):
                cure_state = "UNCURED_MONOMER"
                cure_meas = (
                    f"tín hiệu dải C=C acrylate/methacrylate ({cc_1638_pk[0] if cc_1638_pk else 1638:.0f} / "
                    f"1298 [{h_1298:.2f}] / 814 [{h_814:.2f}] cm^-1 + C=O {co_pk[0]:.0f} cm^-1, "
                    f"tỷ lệ quy đổi tham khảo {cure_pct:.0f}%)"
                )
            elif has_814 or cc_ratio >= 0.09:
                cure_state = "PARTIALLY_CURED"
                cure_meas = f"dải C=C acrylate còn dư (tỷ lệ quy đổi tham khảo {cure_pct:.0f}%)"
            else:
                cure_state = "CURED_ACRYLATE"
                cure_meas = (
                    f"tín hiệu dải acrylate/methacrylate (C=C thấp, C=O {co_pk[0]:.0f} cm^-1, "
                    f"tỷ lệ quy đổi tham khảo {cure_pct:.0f}%)"
                )
        cure_validation_status = "VALIDATED" if is_gauge_validated("uv_acrylate_conversion") else "NOT_VALIDATED"
        cure_warning = format_unvalidated_gauge_warning("uv_acrylate_conversion", cure_meas)
        signals.append(cure_warning)

    # 6. Surface Paraffin Wax Bloom Axiom (razor-sharp symmetric CH2 2848-2852 cm^-1 + strong 2918 cm^-1 on ester/acrylate matrix)
    ch2_2918_h = _band_rel_max(wn, y, valid, scale, 2912.0, 2928.0)
    pk_2850 = _find_band_peak(wn, y, valid, scale, sigma, 2844.0, 2856.0, min_rel_h=0.18, min_rel_p=0.02)
    surface_wax = bool(
        co_pk is not None
        and 1720.0 <= co_pk[0] <= 1742.0
        and ch2_2918_h >= 0.35
        and pk_2850 is not None
        and pk_2850[2] <= 17.0
        and (ch2_ch3 is not None and ch2_ch3 >= 1.25)
        and not cis_unsat
    )
    if surface_wax:
        signals.append(
            f"Surface paraffin wax bloom detected (sharp sym-CH2 {pk_2850[0]:.0f} cm^-1 FWHM={pk_2850[2]:.1f}, CH2/CH3={ch2_ch3})"
        )

    # 7. Hydrocarbon Oxidation Alert & Free Isocyanate Alert
    l1_present = {f.group_id for f in l1_report.present_groups}
    l1_confirmed = {f.group_id for f in l1_report.present_groups if f.status == "PRESENT"}
    free_nco = "isocyanate_nco" in l1_present
    oxidation = bool(
        ch_stretch >= 0.35
        and co_pk is not None
        and 1698.0 <= co_pk[0] <= 1722.0
        and co_pk[2] >= 50.0  # Broad heterogeneous oxidation carbonyl envelope
        and oh_broad_pk is not None
        and oh_broad_pk[1] >= 0.30
    )
    oxidation_warning = ""
    if oxidation:
        oxidation_warning = format_unvalidated_gauge_warning(
            "carbonyl_oxidation_index",
            f"dải C=O rộng tại {co_pk[0]:.0f} cm^-1 (FWHM={co_pk[2]:.0f}) + O-H rộng tại {oh_broad_pk[0]:.0f} cm^-1",
        )
        signals.append(oxidation_warning)
    free_isocyanate_warning = ""
    if free_nco:
        free_isocyanate_warning = format_unvalidated_gauge_warning(
            "pu_residual_nco",
            "tín hiệu dải -N=C=O quanh 2270 cm^-1",
        )
        signals.append(free_isocyanate_warning)

    # 8. Zero-Library De Novo Chemical Deduction (synthesizes scientist-grade structural call for any unknown)
    if co_class == "METAL_CARBOXYLATE_SALT" and (ch2_ch3 or 0) >= 2.0 and rock_720 >= 0.12:
        dn_fam = "Metallic Fatty-Acid Salt (Metal Stearate / Soap)"
        dn_exp = f"Sharp asymmetric COO- ({co_wn:.0f} cm^-1) without free C=O + crystalline alkyl chain (CH2/CH3={ch2_ch3}, 720 cm^-1 rock)."
    elif hydration == "AQUEOUS_LIQUID":
        dn_fam = "Aqueous Solution / Moisture Residue"
        dn_exp = "Dominant broad O-H (~3400 cm^-1) coupled with H-O-H scissor (~1640 cm^-1) and negligible organic backbone."
    elif hydration == "MINERAL_HYDROXYL" and co_class == "NONE" and ch_stretch < 0.15 and "silicate_inorganic" not in l1_present:
        dn_fam = "Inorganic Metal Hydroxide Filler (e.g., Al(OH)3 / Mg(OH)2)"
        dn_exp = "Structural mineral O-H (~3460-3650 cm^-1) coupled with metal-OH bending (~1020 cm^-1) and low-wavenumber M-O lattice."
    elif oxidation:
        dn_fam = "Oxidized Hydrocarbon / Degraded Oil or Polymer"
        dn_exp = f"Hydrocarbon backbone accompanied by broad oxidation carbonyl ({co_wn:.0f} cm^-1) and broad hydroperoxide/hydroxyl band."
    elif co_class == "ALIPHATIC_ESTER_TRIGLYCERIDE" and (ch2_ch3 or 0) >= 1.3 and (cis_unsat or rock_720 >= 0.08):
        dn_fam = "Triglyceride Lipid / Vegetable or Biological Oil"
        dn_exp = f"Aliphatic ester C=O ({co_wn:.0f} cm^-1) + long CH2 chain (CH2/CH3={ch2_ch3})" + (" + cis =C-H (3004 cm^-1)." if cis_unsat else ".")
    elif co_class == "CARBOXYLIC_ACID_KETONE" and acid_945_pk is not None:
        if (ch2_ch3 or 0) >= 1.5 and rock_720 >= 0.15:
            dn_fam = "Long-Chain Fatty Carboxylic Acid (e.g., Stearic Acid)"
            dn_exp = f"H-bonded carboxylic C=O ({co_wn:.0f} cm^-1) + dimer O-H bend ({acid_945_pk[0]:.0f} cm^-1) + crystalline CH2 rock (720 cm^-1)."
        else:
            dn_fam = "Resin Carboxylic Acid / Rosin Flux"
            dn_exp = f"H-bonded carboxylic C=O ({co_wn:.0f} cm^-1) + dimer O-H bend ({acid_945_pk[0]:.0f} cm^-1) on branched/alicyclic backbone."
    elif "siloxane_pdms" in l1_present:
        dn_fam = "Silicone / Polydimethylsiloxane (PDMS)"
        dn_exp = "Razor-sharp Si-CH3 rock (~1260 cm^-1) + strong Si-O-Si (1010-1090 cm^-1) + Si-C (~800 cm^-1)."
    elif "fluorocarbon_cf" in l1_present:
        dn_fam = "Perfluoropolymer (PTFE / Fluorocarbon)"
        dn_exp = "Intense C-F stretching doublet (~1152/1210 cm^-1) without carbonyl or aromatic interference."
    elif "imide_carbonyl" in l1_present:
        dn_fam = "Polyimide / Polyetherimide (PI / PEI)"
        dn_exp = "Imide C=O doublet (~1778/1722 cm^-1) coupled with imide C-N stretch (~1376 cm^-1)."
    elif "carbonate_caco3" in l1_present and "aliphatic_ch" not in l1_present:
        dn_fam = "Inorganic Carbonate Mineral (CaCO3 / Calcite)"
        dn_exp = "Broad CO3 v3 (~1420 cm^-1) + sharp v2 (~875 cm^-1) + v4 (~712 cm^-1)."
    elif "nitrate_inorganic" in l1_present and "aliphatic_ch" not in l1_present:
        dn_fam = "Inorganic Nitrate Salt (NaNO3 / KNO3)"
        dn_exp = "Dominant ionic NO3^- v3 (~1380 cm^-1) paired with razor-sharp v2 out-of-plane bend (~835 cm^-1)."
    elif "sulfate_inorganic" in l1_confirmed and "aliphatic_ch" not in l1_present:
        dn_fam = "Inorganic Sulfate Mineral (BaSO4 / CaSO4 Gypsum)"
        dn_exp = "Strong SO4^2- v3 stretch (1070-1190 cm^-1) paired with SO4^2- v4 bend (602-669 cm^-1) without organic backbone."
    elif "phosphate_inorganic" in l1_confirmed and "aliphatic_ch" not in l1_present:
        dn_fam = "Inorganic Phosphate Mineral (Ca3(PO4)2 / Hydroxyapatite)"
        dn_exp = "Dominant PO4^3- v3 stretch (~1035 cm^-1) paired with sharp v4 bending doublet (~564/602 cm^-1)."
    elif "cured_epoxy_ether" in l1_present and "aromatic_ring" in l1_present:
        dn_fam = "Cured Bisphenol-A Epoxy / Phenolic Resin"
        dn_exp = "Aromatic ring (~1510/1608 cm^-1) + aryl ether (~1245 cm^-1) + C-O (~1035 cm^-1) + hydroxyl (~3380 cm^-1)."
    elif "polysaccharide_cellulose" in l1_present and arom_idx < 0.25:
        dn_fam = "Cellulose / Starch / Polysaccharide (Paper, Cotton, Sugar)"
        dn_exp = "Broad H-bonded O-H (~3330 cm^-1) + dominant C-O-C glycosidic envelope (~1030 cm^-1)."
    elif "silicate_inorganic" in l1_present:
        dn_fam = "Inorganic Silicate / Silica / Talc / Mica / Glass"
        dn_exp = "Dominant Si-O stretch (960-1135 cm^-1) without sharp silicone Si-CH3 or organic polymer backbone."
    elif co_class == "AMIDE_PROTEIN_POLYAMIDE":
        dn_fam = "Amide Polymer or Biological Protein (Polyamide / PU / Hair / Skin / Mold)"
        dn_exp = f"Coupled Amide I ({co_wn:.0f} cm^-1) + Amide II (~1535 cm^-1) + N-H stretch (~3300 cm^-1)."
    elif cure_state == "UNCURED_MONOMER":
        dn_fam = "Uncured Methacrylate / Acrylate Adhesive Monomer"
        dn_exp = (
            f"Active vinyl C=C (~1638 cm^-1) + conjugated ester C=O ({co_wn:.0f} cm^-1); "
            + format_unvalidated_gauge_warning(
                "uv_acrylate_conversion",
                f"tỷ lệ quy đổi tham khảo {cure_pct:.0f}%",
            )
        )
    elif surface_wax:
        dn_fam = "Acrylate / Ester Surface with Paraffin Wax Bloom"
        dn_exp = f"Crystalline paraffin CH2 doublet (2918/2850 cm^-1, CH2/CH3={ch2_ch3}) superimposed on ester C=O ({co_wn:.0f} cm^-1)."
    elif ("aliphatic_ch" in l1_present or ch_stretch >= 0.30) and co_class == "NONE" and arom_idx < 0.15:
        dn_fam = "Saturated Polyolefin / Paraffin Wax / Sebum / Mineral Oil"
        dn_exp = f"Pure aliphatic C-H backbone (CH2/CH3={ch2_ch3}, 720 cm^-1 rock={rock_720:.2f}) with no heteroatom carbonyl."
    elif len(l1_present) == 0 and ch_stretch < 0.25:
        dn_fam = "Possible Far-IR Inorganic Metal Oxide (Al2O3 / TiO2 / Fe2O3 / MgO) or Inorganic Salt"
        dn_exp = "No mid-IR organic functional groups detected above noise; inorganic oxyanion or metal-oxide lattice bands dominate."
    elif ch_stretch < 0.14 and co_class == "NONE" and arom_idx < 0.18:
        dn_fam = "Inorganic Salt / Mineral / Metal Oxide (Non-Organic Backbone)"
        dn_exp = "Absence of aliphatic C-H, aromatic C=C, and organic C=O indicates an inorganic mineral/salt/oxide; resolve via Stage 5 inorganic ontology."
    else:
        dn_fam = "Multi-Functional Organic Polymer / Composite Blend"
        dn_exp = "Multiple functional classes detected (" + ", ".join(sorted(l1_present)) + "); resolve via Stage 3 unmixing."

    plain_dn = resolve_plain_label(dn_fam)

    return AxiomDiagnostics(
        carbonyl_class=co_class,
        carbonyl_peak_cm1=co_wn,
        ch2_ch3_ratio=ch2_ch3,
        methylene_rock_720=rock_720,
        aromaticity_index=arom_idx,
        cis_unsaturation_3004=cis_unsat,
        hydration_state=hydration,
        methacrylate_cure_state=cure_state,
        estimated_cure_conversion_pct=cure_pct,
        surface_wax_bloom=surface_wax,
        oxidation_alert=oxidation,
        free_isocyanate_alert=free_nco,
        de_novo_family=dn_fam,
        de_novo_explanation=dn_exp,
        diagnostic_signals=signals,
        de_novo_family_vi=plain_dn["vi_name"],
        de_novo_role_vi=plain_dn["role_hint"],
        cure_validation_status=cure_validation_status,
        cure_warning=cure_warning,
        oxidation_warning=oxidation_warning,
        free_isocyanate_warning=free_isocyanate_warning,
    )
