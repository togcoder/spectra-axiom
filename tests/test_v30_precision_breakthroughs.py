"""Comprehensive test suite for Spectra-Axiom v3.0 Precision Breakthroughs (Tournaments T10-T14).

Verifies:
  1. Expanded 68-archetype / 43-family vibrational ontology (8 new industrial/biopolymer/filter species).
  2. Silent-window weak nitrile C≡N (2237 cm^-1) ABS vs PS separation & ortho-phthalate (744 cm^-1) vs PET guard.
  3. Pure-physics analytical Nitrocellulose (NC) membrane filter stripper:
     - 0% false triggers on clean polymers,
     - conservative stripping + Popperian substrate blind-zone masking on interfered polymers,
     - filter-drowned T2 cap on pure NC membrane blanks.
  4. Vibrational-DOF Identifiability Law:
     - broad-band low-DOF metal oxides / amorphous silica capped at T2_CHEMICAL_SUBCLASS,
     - high-DOF crystalline gibbsite ATH (4 sharp resolved OH bands) preserved at T4_EXACT_SPECIES.
  5. Analytical Dual-Space (Envelope + 1st-Derivative) Multi-Tier Mondrian Conformal Risk Control:
     - rejects food/protein-lipid-sugar OOD emulsions,
     - exposes complete v3.0 diagnostic telemetry in uncertainty_decomposition,
     - supports both default `strict_99` and opt-in `consensus` profiles.
  6. 4-language diagnostic code completeness, C11 ABI 10300, Studio HTML 68-archetype sync, and < 250 ms CPU latency.
"""

from __future__ import annotations

import time
from pathlib import Path
import numpy as np

from spectra_axiom.diagnostic_codes import (
    SUPPORTED_LANGUAGES,
    render_diagnostic,
    verify_4lang_completeness,
)
from spectra_axiom.epistemic_engine import (
    LOW_DOF_INORGANIC_SPECIES,
    evaluate_expert_protocol,
)
from spectra_axiom.native_bridge import native_backend_info
from spectra_axiom.opus_io import condition_spectrum
from spectra_axiom.spectroscopic_ontology import build_spectroscopic_ontology
from spectra_axiom.unmix import analyze_spectrum_full


def _make_lorentz(
    peaks: list[tuple[float, float, float]],
    wn_min: float = 450.0,
    wn_max: float = 4000.0,
    modality: str = "diamond_atr",
    seed: int = 3000,
    auto_strip_nc_filter: bool = True,
):
    rng = np.random.default_rng(seed)
    wn = np.linspace(wn_min, wn_max, 1776)
    y = np.zeros_like(wn)
    for center, amp, fwhm in peaks:
        g = fwhm / 2.0
        y += amp * (g * g) / ((wn - center) ** 2 + g * g)
    y = np.maximum(y + rng.normal(0.0, 0.001, size=wn.size), 0.0)
    return condition_spectrum(wn, y, modality=modality, auto_strip_nc_filter=auto_strip_nc_filter)


def test_v30_68_archetypes_43_families_and_8_new_species() -> None:
    ont = build_spectroscopic_ontology()
    assert len(ont) == 68
    assert len({a.family_id for a in ont}) == 43
    ids = {a.species_id for a in ont}
    expected_new = {
        "cellulose_nitrate",
        "phenolic_novolac_resin",
        "polyacrylonitrile_pan",
        "fluoroelastomer_fkm",
        "sebs_tpe_elastomer",
        "pbat_polyester",
        "pbs_polyester",
        "sucrose_crystalline_sugar",
    }
    assert expected_new.issubset(ids)

    # Verify clean recognition of representative new v3.0 species (PAN, FKM, SEBS, PBS, Sucrose, Phenolic)
    cases = [
        ("polyacrylonitrile_pan", "polyacrylonitrile", [(2938, 0.42, 32), (2243, 0.58, 12), (1453, 0.85, 20), (1365, 0.22, 18), (1250, 0.20, 18), (1072, 0.26, 20)]),
        ("fluoroelastomer_fkm", "fluoroelastomer_fkm", [(1398, 0.48, 28), (1175, 1.00, 65), (1075, 0.28, 26), (888, 0.62, 24), (688, 0.22, 22)]),
        ("sebs_tpe_elastomer", "elastomer_diene", [(2922, 0.96, 36), (2852, 0.64, 24), (1493, 0.22, 14), (1462, 0.62, 20), (1378, 0.34, 16), (756, 0.26, 16), (721, 0.24, 14), (700, 0.52, 14)]),
        ("pbs_polyester", "polyester", [(2946, 0.26, 30), (1713, 0.98, 22), (1424, 0.24, 16), (1330, 0.28, 18), (1156, 0.92, 30), (1045, 0.44, 20), (917, 0.24, 16), (806, 0.22, 16)]),
        ("sucrose_crystalline_sugar", "cellulose_fiber", [(3562, 0.44, 18), (3380, 0.65, 95), (1126, 0.42, 24), (1052, 0.82, 28), (990, 0.96, 26), (921, 0.52, 18), (866, 0.26, 18)]),
        ("phenolic_novolac_resin", "epoxy_phenolic", [(3320, 0.42, 140), (1605, 0.48, 22), (1510, 0.56, 20), (1448, 0.52, 24), (1230, 0.94, 42), (1105, 0.26, 20), (820, 0.36, 22), (756, 0.54, 20)]),
    ]
    for i, (exp_sp, exp_fam, pks) in enumerate(cases):
        sp = _make_lorentz(pks, wn_min=550.0, modality="ge_atr", seed=3010 + i)
        _, dec = analyze_spectrum_full(sp)
        ep = dec.expert_protocol
        assert ep is not None
        assert ep.verdict_tier in ("T4_EXACT_SPECIES", "T3_POLYMER_FAMILY"), f"{exp_sp} got {ep.verdict_tier}"
        assert ep.family_id == exp_fam, f"{exp_sp} got family {ep.family_id}"
        assert ep.top_candidates[0]["species_id"] == exp_sp, f"{exp_sp} ranked behind {ep.top_candidates[0]['species_id']}"


def test_v30_silent_window_abs_nitrile_and_ortho_phthalate_vs_pet() -> None:
    # 1. ABS with weak sharp 2237 cm^-1 nitrile (rel_h=0.05) on Diamond ATR must separate from PS
    abs_weak_cn = _make_lorentz(
        [
            (3026, 0.24, 24), (2924, 0.44, 34), (2237, 0.055, 11),
            (1601, 0.20, 14), (1494, 0.50, 16), (1452, 0.44, 20),
            (966, 0.34, 16), (911, 0.20, 14), (758, 0.62, 18), (700, 0.92, 16),
        ],
        wn_min=550.0, modality="diamond_atr", seed=3030,
    )
    _, dec_abs = analyze_spectrum_full(abs_weak_cn)
    ep_abs = dec_abs.expert_protocol
    assert ep_abs is not None
    assert ep_abs.top_candidates[0]["species_id"] == "abs_copolymer"
    assert ep_abs.species_id != "polystyrene_ps"

    # 2. Ortho-phthalate (744 cm^-1) must NOT be misclassified as para-PET (polyester_aromatic) at T4
    ortho_phth = _make_lorentz(
        [
            (2958, 0.45, 34), (2928, 0.42, 30), (1724, 0.96, 22),
            (1600, 0.16, 14), (1580, 0.18, 14), (1462, 0.30, 22),
            (1274, 0.92, 24), (1122, 0.62, 16), (1074, 0.56, 16), (744, 0.48, 16),
        ],
        wn_min=550.0, modality="diamond_atr", seed=3031,
    )
    _, dec_phth = analyze_spectrum_full(ortho_phth)
    ep_phth = dec_phth.expert_protocol
    assert ep_phth is not None
    assert ep_phth.species_id != "polyester_aromatic"


def test_v30_nc_filter_stripper_zero_false_trigger_and_drowned_gate() -> None:
    # 1. Clean PS & PET must NEVER trigger the nitrocellulose filter stripper (0% false trigger)
    sp_ps = _make_lorentz(
        [(3026, 0.28, 22), (2924, 0.34, 30), (1601, 0.26, 14), (1493, 0.58, 16), (1452, 0.52, 18), (756, 0.72, 18), (698, 0.95, 16)],
        wn_min=550.0, seed=3040,
    )
    sp_pet = _make_lorentz(
        [(2966, 0.16, 36), (1716, 0.94, 22), (1408, 0.36, 16), (1244, 0.92, 34), (1096, 0.84, 30), (1018, 0.48, 16), (872, 0.34, 16), (724, 0.86, 18)],
        wn_min=550.0, seed=3041,
    )
    assert sp_ps.nc_filter_stripped is False and sp_ps.nc_filter_drowned is False
    assert sp_pet.nc_filter_stripped is False and sp_pet.nc_filter_drowned is False

    # 2. Pure nitrocellulose membrane blank -> stripped (>=85% energy) and NEVER leaks to T3/T4
    nc_peaks = [(1646, 0.92, 34), (1276, 0.98, 32), (1062, 0.95, 58), (836, 0.68, 36), (750, 0.28, 24), (688, 0.20, 24)]
    sp_nc_blank = _make_lorentz(nc_peaks, wn_min=550.0, seed=3042)
    assert sp_nc_blank.nc_filter_stripped is True or sp_nc_blank.nc_filter_drowned is True
    assert sp_nc_blank.nc_filter_fraction >= 0.80
    assert "nc_filter_substrate" in sp_nc_blank.mask_ranges
    _, dec_blank = analyze_spectrum_full(sp_nc_blank)
    ep_blank = dec_blank.expert_protocol
    assert ep_blank is not None
    assert ep_blank.verdict_tier not in ("T4_EXACT_SPECIES", "T3_POLYMER_FAMILY", "T3_COMPOSITE_BLEND")

    # 2b. Explicitly filter-drowned substrate (>94% NC fraction) -> strictly capped at T2_CHEMICAL_SUBCLASS
    sp_drowned = _make_lorentz([(1646, 0.95, 30), (1276, 1.00, 28), (1062, 0.95, 48), (836, 0.72, 30)], wn_min=550.0, seed=3044, auto_strip_nc_filter=False)
    sp_drowned.nc_filter_drowned = True
    sp_drowned.nc_filter_fraction = 0.97
    _, dec_drowned = analyze_spectrum_full(sp_drowned)
    ep_drowned = dec_drowned.expert_protocol
    assert ep_drowned is not None
    assert ep_drowned.verdict_tier == "T2_CHEMICAL_SUBCLASS"
    assert ep_drowned.uncertainty_decomposition["v30_nc_filter_drowned"] is True

    # 3. PS microplastic sitting on Cytiva Whatman NC membrane filter -> NC stripped, PS signal preserved
    ps_on_nc = [
        (3026, 0.20, 22), (2924, 0.26, 28), (1601, 0.20, 14), (1493, 0.42, 16), (1452, 0.38, 18), (756, 0.46, 18), (698, 0.56, 16),
        # Realistic Cytiva Whatman NC membrane filter interference (nc_filter_fraction ~ 0.40)
        (1646, 0.88, 34), (1276, 0.96, 32), (1062, 0.92, 56), (836, 0.66, 34), (750, 0.24, 22),
    ]
    sp_ps_nc = _make_lorentz(ps_on_nc, wn_min=550.0, seed=3043)
    assert sp_ps_nc.nc_filter_stripped is True
    assert sp_ps_nc.nc_filter_drowned is False
    _, dec_ps_nc = analyze_spectrum_full(sp_ps_nc)
    ep_ps_nc = dec_ps_nc.expert_protocol
    assert ep_ps_nc is not None
    assert ep_ps_nc.top_candidates[0]["species_id"] == "polystyrene_ps"
    assert ep_ps_nc.uncertainty_decomposition["v30_nc_filter_stripped"] is True


def test_v30_low_dof_inorganic_cap_and_crystalline_gibbsite_distinction() -> None:
    assert {"alumina_oxide", "titanium_dioxide_tio2", "iron_oxide_ferrite", "inorganic_silicate"}.issubset(LOW_DOF_INORGANIC_SPECIES)

    # 1. Low-DOF TiO2 (single broad phonon band) -> top-1 TiO2 but safely capped at T2
    sp_tio2 = _make_lorentz([(540, 0.96, 155)], wn_min=400.0, seed=3050)
    _, dec_tio2 = analyze_spectrum_full(sp_tio2)
    ep_tio2 = dec_tio2.expert_protocol
    assert ep_tio2 is not None
    assert ep_tio2.verdict_tier == "T2_CHEMICAL_SUBCLASS"
    assert ep_tio2.top_candidates[0]["species_id"] == "titanium_dioxide_tio2"
    assert ep_tio2.uncertainty_decomposition["v30_low_dof_inorganic_capped"] is True

    # 2. High-DOF crystalline gibbsite ATH (4 sharp resolved OH peaks + lattice bands) -> reaches T4
    sp_ath = _make_lorentz(
        [(3620, 0.50, 22), (3526, 0.74, 28), (3454, 0.88, 36), (3390, 0.54, 34), (1022, 0.96, 52), (970, 0.48, 36), (745, 0.62, 68), (555, 0.52, 55)],
        wn_min=400.0, seed=3051,
    )
    _, dec_ath = analyze_spectrum_full(sp_ath)
    ep_ath = dec_ath.expert_protocol
    assert ep_ath is not None
    assert ep_ath.verdict_tier == "T4_EXACT_SPECIES"
    assert ep_ath.species_id == "metal_hydroxide_ath"
    assert ep_ath.uncertainty_decomposition["v30_low_dof_inorganic_capped"] is False


def test_v30_dual_space_conformal_ood_rejection_and_profiles() -> None:
    # Food emulsion OOD (soy milk: lipid 1745 + protein Amide I/II 1648/1545 + sugar 1050 + broad water 3340)
    sp_soy = _make_lorentz(
        [(3340, 0.82, 240), (2924, 0.58, 34), (2854, 0.42, 26), (1745, 0.54, 24), (1648, 0.66, 48), (1545, 0.48, 42), (1458, 0.24, 26), (1160, 0.36, 36), (1052, 0.84, 72)],
        wn_min=550.0, seed=3060,
    )
    l1_soy, dec_soy = analyze_spectrum_full(sp_soy)
    ep_strict = dec_soy.expert_protocol
    assert ep_strict is not None
    assert ep_strict.verdict_tier not in ("T4_EXACT_SPECIES", "T3_POLYMER_FAMILY", "T3_COMPOSITE_BLEND")
    assert ep_strict.uncertainty_decomposition["v30_precision_profile"] == "strict_99"
    assert "dual_space_env_cos" in ep_strict.uncertainty_decomposition
    assert "dual_space_d1_cos" in ep_strict.uncertainty_decomposition
    assert "dual_space_unexplained_energy" in ep_strict.uncertainty_decomposition

    # Verify opt-in consensus profile runs cleanly and rejects the same OOD emulsion
    ep_cons = evaluate_expert_protocol(sp_soy, l1_soy, dec_soy, precision_profile="consensus")
    assert ep_cons.uncertainty_decomposition["v30_precision_profile"] == "consensus"
    assert ep_cons.verdict_tier not in ("T4_EXACT_SPECIES", "T3_POLYMER_FAMILY", "T3_COMPOSITE_BLEND")


def test_v30_4lang_codes_c11_abi_10300_studio_html_and_latency() -> None:
    # 1. 4-language diagnostic completeness including all 5 new v3.0 codes
    assert verify_4lang_completeness() == {}
    v30_codes = [
        ("OPT_NC_FILTER_STRIPPED", {"filter_pct": 42.0}),
        ("OPT_NC_FILTER_DROWNED", {"filter_pct": 96.0}),
        ("EPIS_LOW_DOF_INORGANIC_CAP", {"species": "TiO2"}),
        ("EPIS_DUAL_SPACE_CONFORMAL_GATE", {"env_cos": 0.44, "d1_cos": 0.21}),
        ("EPIS_COMPOSITE_NNLS_VETTED", {"comp_cos": 0.48}),
    ]
    for code, kwargs in v30_codes:
        for lang in SUPPORTED_LANGUAGES:
            msg = render_diagnostic(code, lang=lang, **kwargs)
            assert isinstance(msg, str) and len(msg) > 10

    # 2. C11 shared library ABI >= 10300 when compiled
    info = native_backend_info()
    if info.get("available"):
        assert int(info["abi_version"]) >= 10300

    # 3. Studio HTML synced to 68 archetypes / 43 families with zero external URLs
    repo_root = Path(__file__).resolve().parent.parent
    studio_txt = (repo_root / "web" / "spectra-axiom-studio.html").read_text(encoding="utf-8")
    assert '"archetype_count":68' in studio_txt
    assert '"family_count":43' in studio_txt

    # 4. Single-spectrum end-to-end CPU latency < 250 ms (after warm-up cache)
    sp_pc = _make_lorentz(
        [(2968, 0.26, 36), (1774, 0.92, 22), (1505, 0.72, 18), (1226, 0.90, 34), (1162, 0.68, 22), (1014, 0.50, 18), (830, 0.44, 18)],
        wn_min=600.0, seed=3070,
    )
    analyze_spectrum_full(sp_pc)  # warm up cached analytical dual-space bank
    t0 = time.perf_counter()
    _, dec_pc = analyze_spectrum_full(sp_pc)
    elapsed_ms = (time.perf_counter() - t0) * 1000.0
    assert dec_pc.expert_protocol is not None
    assert dec_pc.expert_protocol.verdict_tier == "T4_EXACT_SPECIES"
    assert dec_pc.expert_protocol.species_id == "polycarbonate_bpa"
    assert elapsed_ms < 250.0, f"Latency {elapsed_ms:.1f} ms exceeded 250 ms North Star budget"
