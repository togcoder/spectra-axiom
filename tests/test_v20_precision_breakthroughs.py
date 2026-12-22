"""Dedicated unit tests for Spectra-Axiom v2.0 Highest-Precision Breakthroughs (Tournaments 5-9).

Covers:
  - T5 (v1.3): BIC/MDL non-borrowing peeling guard + ATH broad Al-O lattice & H2O bend guard
  - T6 (v1.4): Stage 5B Harrick ATR<->Transmission continuous 1st-derivative waveform verifier + isotactic PP helical guard
  - T7 (v1.5): Hierarchical Sibling Micro-Discrimination Engine (Silicates, Polyesters, Amides/Proteins, Metal Oxides + MCT blind-zone honesty)
  - T8 (v2.0): 60-Archetype / 41-Family expanded industrial ontology (COP, m-PPE, POM, PPS, PEEK, PVF, CR, Stearic Acid, Rosin Flux, Nafion) + zero OOD leakage
  - T9 (v2.0): Mondrian Conformal Prediction certification layer (physics nonconformity gate + metadata certificate) + 4-language i18n completeness
"""

from __future__ import annotations

import numpy as np

from spectra_axiom.diagnostic_codes import verify_4lang_completeness
from spectra_axiom.opus_io import condition_spectrum
from spectra_axiom.spectroscopic_ontology import build_spectroscopic_ontology
from spectra_axiom.unmix import analyze_spectrum_full


def _make_lorentz(peaks: list[tuple[float, float, float]], wn_min: float = 450.0, wn_max: float = 4000.0, modality: str = "diamond_atr", seed: int = 2000):
    rng = np.random.default_rng(seed)
    wn = np.linspace(wn_min, wn_max, 1776)
    y = np.zeros_like(wn)
    for center, amp, fwhm in peaks:
        g = fwhm / 2.0
        y += amp * (g * g) / ((wn - center) ** 2 + g * g)
    y = np.maximum(y + rng.normal(0.0, 0.001, size=wn.size), 0.0)
    return condition_spectrum(wn, y, modality=modality)


def test_t5_ath_broad_alo_guard_and_pure_host_no_overpeel() -> None:
    # 1. Pure Al(OH)3 ATH with broad Al-O lattice band (~745 cm^-1, FWHM=68) reaches T4
    sp_ath = _make_lorentz(
        [(3620, 0.50, 22), (3526, 0.74, 28), (3454, 0.88, 36), (3390, 0.54, 34), (1022, 0.96, 52), (970, 0.48, 36), (745, 0.62, 68), (555, 0.52, 55)],
        wn_min=400.0, seed=2001,
    )
    _, dec_ath = analyze_spectrum_full(sp_ath)
    ep_ath = dec_ath.expert_protocol
    assert ep_ath is not None
    assert ep_ath.verdict_tier == "T4_EXACT_SPECIES"
    assert ep_ath.species_id == "metal_hydroxide_ath"

    # 2. Aqueous food/sauce spectrum with broad O-H + 1635 H2O bend and NO broad Al-O lattice must NOT mis-hit ATH at T3/T4
    sp_aq = _make_lorentz(
        [(3420, 1.00, 320), (1636, 0.55, 72), (1042, 0.38, 95)],
        wn_min=650.0, modality="micro_mct", seed=2002,
    )
    _, dec_aq = analyze_spectrum_full(sp_aq)
    ep_aq = dec_aq.expert_protocol
    assert ep_aq is not None
    assert not (ep_aq.verdict_tier in ("T4_EXACT_SPECIES", "T3_POLYMER_FAMILY") and ep_aq.family_id == "alumina_hydroxide")


def test_t6_stage5b_waveform_and_pp_helical_guard() -> None:
    # 1. True isotactic PP with resolved helical fingerprint (1167, 997, 973 cm^-1) passes cleanly to T4
    sp_pp = _make_lorentz(
        [(2952, 0.96, 20), (2918, 0.92, 22), (2868, 0.52, 18), (2838, 0.48, 18), (1456, 0.72, 18), (1376, 0.80, 14), (1167, 0.28, 10), (997, 0.24, 10), (973, 0.28, 10), (841, 0.16, 12)],
        wn_min=550.0, modality="diamond_atr", seed=2010,
    )
    _, dec_pp = analyze_spectrum_full(sp_pp)
    ep_pp = dec_pp.expert_protocol
    assert ep_pp is not None
    assert ep_pp.verdict_tier == "T4_EXACT_SPECIES"
    assert ep_pp.species_id == "polypropylene_pp"

    # 2. Squalene-like aliphatic alkene (lacks 973/997/1167, has 834 cm^-1 alkene) must NOT falsely hit PP at T4
    sp_sq = _make_lorentz(
        [(2922, 1.00, 65), (2966, 0.68, 18), (2854, 0.60, 18), (1446, 0.38, 32), (1380, 0.27, 16), (834, 0.20, 48)],
        wn_min=650.0, modality="micro_mct", seed=2011,
    )
    _, dec_sq = analyze_spectrum_full(sp_sq)
    ep_sq = dec_sq.expert_protocol
    assert ep_sq is not None
    assert ep_sq.verdict_tier != "T4_EXACT_SPECIES"


def test_t7_hierarchical_sibling_micro_discrimination_and_mct_honesty() -> None:
    # 1. Silicate Talc (3676 + 669 + 1016) -> SILICATE_TALC
    sp_talc = _make_lorentz(
        [(3676, 0.24, 12), (1016, 1.00, 48), (670, 0.56, 22), (465, 0.44, 24)],
        wn_min=400.0, modality="diamond_atr", seed=2020,
    )
    _, dec_talc = analyze_spectrum_full(sp_talc)
    ep_talc = dec_talc.expert_protocol
    assert ep_talc is not None
    assert ep_talc.microstructure_subtype == "SILICATE_TALC"

    # 2. Silicate Quartz (1082 + resolved sharp 798/778 doublet + 694) -> SILICATE_QUARTZ
    sp_qtz = _make_lorentz(
        [(1082, 1.00, 60), (798, 0.38, 9), (778, 0.34, 9), (694, 0.18, 10), (460, 0.55, 28)],
        wn_min=400.0, modality="diamond_atr", seed=2021,
    )
    _, dec_qtz = analyze_spectrum_full(sp_qtz)
    ep_qtz = dec_qtz.expert_protocol
    assert ep_qtz is not None
    assert ep_qtz.microstructure_subtype == "SILICATE_QUARTZ"

    # 3. MCT >= 650 cm^-1 blind-zone honesty for Metal Oxide -> OXIDE_MCT_BLIND_DEGENERATE
    sp_mct_ox = _make_lorentz([(685, 0.96, 125)], wn_min=650.0, modality="micro_mct", seed=2022)
    _, dec_ox = analyze_spectrum_full(sp_mct_ox)
    ep_ox = dec_ox.expert_protocol
    assert ep_ox is not None
    assert ep_ox.verdict_tier != "T4_EXACT_SPECIES"
    if ep_ox.microstructure_subtype is not None:
        assert ep_ox.microstructure_subtype == "OXIDE_MCT_BLIND_DEGENERATE"


def test_t8_v20_60_archetypes_41_families_and_zero_ood_leakage() -> None:
    ont = build_spectroscopic_ontology()
    assert len(ont) == 60
    assert len({a.family_id for a in ont}) == 41

    new_cases = [
        ("cyclo_olefin_cop", "cyclo_olefin", [(2924, 1.00, 48), (2954, 0.92, 18), (2862, 0.84, 24), (1458, 0.45, 22), (1480, 0.28, 12), (1376, 0.19, 14), (936, 0.12, 16)]),
        ("polyphenylene_ether_ppe", "polyphenylene_ether", [(1188, 1.00, 26), (1470, 0.62, 26), (1304, 0.34, 18), (962, 0.32, 22), (1022, 0.28, 18), (1602, 0.24, 24), (860, 0.12, 20), (2922, 0.22, 32)]),
        ("polyacetal_pom", "polyacetal_pom", [(1098, 1.00, 34), (934, 0.92, 32), (904, 0.90, 18), (1236, 0.30, 16), (2918, 0.20, 36), (632, 0.12, 18)]),
        ("polyphenylene_sulfide_pps", "polyphenylene_sulfide", [(812, 1.00, 24), (1470, 0.90, 26), (1092, 0.88, 28), (1010, 0.80, 16), (1390, 0.70, 18), (1572, 0.55, 20), (3066, 0.14, 30)]),
        ("polyetheretherketone_peek", "polyaryletherketone", [(1224, 1.00, 44), (1492, 0.92, 22), (1598, 0.86, 24), (1188, 0.78, 16), (1160, 0.74, 16), (1654, 0.62, 22), (928, 0.50, 16), (862, 0.42, 26)]),
        ("polyvinyl_fluoride_pvf", "polyvinyl_fluoride", [(1096, 1.00, 56), (1034, 0.90, 28), (1408, 0.84, 32), (2936, 0.72, 48), (830, 0.64, 32), (1368, 0.46, 22), (892, 0.40, 22)]),
        ("chloroprene_cr_rubber", "chloroprene_rubber", [(1482, 0.90, 42), (2956, 0.74, 48), (2864, 0.32, 18), (1308, 0.30, 26), (1118, 0.28, 22), (1658, 0.26, 24), (830, 0.24, 22), (1218, 0.30, 26)]),
        ("fatty_acid_stearic", "fatty_acid", [(2918, 1.00, 36), (1704, 0.92, 30), (2850, 0.86, 16), (1298, 0.54, 26), (1464, 0.46, 18), (1432, 0.34, 16), (946, 0.30, 36), (720, 0.30, 14)]),
        ("rosin_solder_flux", "rosin_terpene_resin", [(1692, 1.00, 26), (1276, 0.56, 32), (2928, 0.42, 65), (1458, 0.36, 30), (2868, 0.34, 16), (1384, 0.32, 16), (1366, 0.24, 12), (1186, 0.24, 18), (952, 0.20, 48)]),
        ("perfluorosulfonic_nafion", "perfluorosulfonic_nafion", [(1226, 1.00, 58), (1154, 0.88, 22), (982, 0.36, 24), (1058, 0.36, 16), (634, 0.18, 20)]),
    ]
    for i, (exp_sp, exp_fam, pks) in enumerate(new_cases):
        sp = _make_lorentz(pks, wn_min=550.0, modality="diamond_atr", seed=2030 + i)
        _, dec = analyze_spectrum_full(sp)
        ep = dec.expert_protocol
        assert ep is not None
        assert ep.verdict_tier in ("T4_EXACT_SPECIES", "T3_POLYMER_FAMILY"), f"{exp_sp} got {ep.verdict_tier}"
        assert ep.family_id == exp_fam, f"{exp_sp} got family {ep.family_id}"
        assert ep.top_candidates[0]["species_id"] == exp_sp, f"{exp_sp} ranked behind {ep.top_candidates[0]['species_id']}"

    # Emulsion OOD guard (Atrix-like water + glycerin + mineral oil + dimethicone must NOT leak to carbohydrate T4)
    sp_emul = _make_lorentz(
        [(3356, 1.00, 260), (2918, 0.90, 32), (2850, 0.64, 14), (1642, 0.45, 52), (1468, 0.32, 34), (1260, 0.22, 16), (1042, 0.65, 84), (802, 0.24, 34)],
        wn_min=650.0, modality="micro_mct", seed=2050,
    )
    _, dec_em = analyze_spectrum_full(sp_emul)
    assert dec_em.expert_protocol is not None
    assert dec_em.expert_protocol.verdict_tier != "T4_EXACT_SPECIES"


def test_t9_mondrian_conformal_certificate_and_4lang_completeness() -> None:
    # 1. Clean high-certainty PET receives conformal T4 certification metadata
    sp_pet = _make_lorentz(
        [(2966, 0.12, 32), (1716, 0.96, 20), (1408, 0.32, 14), (1340, 0.22, 14), (1244, 0.94, 30), (1096, 0.86, 28), (1018, 0.46, 14), (872, 0.32, 14), (724, 0.88, 16)],
        wn_min=500.0, modality="diamond_atr", seed=2060,
    )
    _, dec = analyze_spectrum_full(sp_pet)
    ep = dec.expert_protocol
    assert ep is not None
    assert ep.verdict_tier == "T4_EXACT_SPECIES"
    ud = ep.uncertainty_decomposition
    assert ud["conformal_t4_certified"] is True
    assert ud["conformal_cal_corpus_n"] == 2719
    assert ud["conformal_alpha"] == 0.005
    assert ud["conformal_nonconformity_score"] <= ud["conformal_quantile_threshold"]

    # 2. All 4 UI languages remain 100% complete
    assert verify_4lang_completeness() == {}
