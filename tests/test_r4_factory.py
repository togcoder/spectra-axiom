"""Round 4 Target 1 (`round4/factory`) unit tests.

Verifies the two uncoupled decision-layer mechanisms in `unmix.py` and `v5_bridge.py`:
  1. `r4_factory_decision_fix`: canonical v4 ontology aliases, physical low-DOF / NC-drowned T2 cap
     scoping, substantiated v4 composite gating (`unexplained_d1_energy >= 0.40`), v5 species
     promotion on family agreement, and non-forensic `self_error_detected` unblocking.
  2. `r4_factory_fallback_vetting`: weak-secondary / poor-fit 2-component fallback blend vetting
     and library blind-spot high-confidence T2 promotion when `v5_identify` abstains.
"""

from __future__ import annotations

import numpy as np
import pytest

from spectra_axiom.opus_io import Spectrum, condition_spectrum
from spectra_axiom.unmix import analyze_spectrum_full, resolve_unified_verdict
from spectra_axiom.v5_bridge import canonicalize_family


def _make_lorentz(
    peaks: list[tuple[float, float, float]],
    *,
    wn_min: float = 400.0,
    wn_max: float = 4000.0,
    step: float = 2.0,
    noise_sigma: float = 0.001,
    modality: str = "diamond_atr",
    seed: int = 4400,
) -> Spectrum:
    rng = np.random.default_rng(seed)
    wn = np.arange(wn_min, wn_max + 0.5 * step, step, dtype=np.float64)
    y = np.zeros_like(wn)
    for center, height, fwhm in peaks:
        gamma = 0.5 * fwhm
        y += height / (1.0 + ((wn - center) / gamma) ** 2)
    if noise_sigma > 0:
        y = np.clip(y + rng.normal(0.0, noise_sigma, size=wn.size), 0.0, None)
    return condition_spectrum(wn, y, modality=modality)


def test_r4_canonical_aliases_toggleable(monkeypatch: pytest.MonkeyPatch) -> None:
    expected = {
        "pvac_eva": "vinylester",
        "pva_pvoh": "pvoh",
        "chloroprene_rubber": "diene",
        "biological_protein": "protein",
        "polyvinyl_fluoride": "fluoro",
        "polysulfone": "sulfone",
        "polyaryletherketone": "peek",
    }
    monkeypatch.delenv("SPECTRA_AXIOM_OFF", raising=False)
    for raw, canon in expected.items():
        assert canonicalize_family(raw) == canon

    monkeypatch.setenv("SPECTRA_AXIOM_OFF", "r4_factory_decision_fix")
    for raw in expected:
        assert canonicalize_family(raw) == raw


def test_r4_preserves_low_dof_amorphous_silica_and_ood_safety(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("SPECTRA_AXIOM_OFF", raising=False)

    # Broad amorphous SiO2 glass -> must stay capped at T2_CHEMICAL_SUBCLASS
    sp_glass = _make_lorentz([(1065.0, 0.98, 185.0), (800.0, 0.22, 95.0), (460.0, 0.55, 85.0)], seed=4401)
    _, dec_glass = analyze_spectrum_full(sp_glass)
    ep_glass = dec_glass.expert_protocol
    assert ep_glass is not None
    assert ep_glass.verdict_tier == "T2_CHEMICAL_SUBCLASS"
    assert ep_glass.family_id is None and ep_glass.identified_name is None
    assert resolve_unified_verdict(dec_glass).is_named is False

    # Broad TiO2 phonon band -> must stay abstained / T2-capped
    sp_tio2 = _make_lorentz([(540.0, 0.96, 155.0)], seed=4402)
    _, dec_tio2 = analyze_spectrum_full(sp_tio2)
    ep_tio2 = dec_tio2.expert_protocol
    assert ep_tio2 is not None
    assert ep_tio2.verdict_tier in ("T0_ABSTAIN_INSUFFICIENT_EVIDENCE", "T2_CHEMICAL_SUBCLASS")
    assert ep_tio2.family_id is None and ep_tio2.identified_name is None
    assert resolve_unified_verdict(dec_tio2).is_named is False

    # Soy milk OOD emulsion -> must NOT be named as a synthetic polymer
    sp_soy = _make_lorentz(
        [
            (3340, 0.82, 240), (2924, 0.58, 34), (2854, 0.42, 26),
            (1745, 0.54, 24), (1648, 0.66, 48), (1545, 0.48, 42),
            (1458, 0.24, 26), (1160, 0.36, 36), (1052, 0.84, 72),
        ],
        wn_min=550.0,
        seed=4403,
    )
    _, dec_soy = analyze_spectrum_full(sp_soy)
    ep_soy = dec_soy.expert_protocol
    assert ep_soy is not None
    assert ep_soy.should_abstain is True or ep_soy.verdict_tier[:2] not in ("T3", "T4")


def test_r4_preserves_genuine_filled_and_polymer_blends(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("SPECTRA_AXIOM_OFF", raising=False)

    # PP + BaSO4 (filled blend with 100% secondary mandatory confirmation)
    sp_pp_baso4 = _make_lorentz(
        [
            (2954.0, 0.78, 34.0), (2918.0, 0.72, 28.0), (2838.0, 0.40, 22.0),
            (1456.0, 0.48, 22.0), (1376.0, 0.54, 16.0), (998.0, 0.24, 14.0), (973.0, 0.28, 14.0),
            (1184.0, 0.62, 36.0), (1116.0, 0.86, 34.0), (1076.0, 0.90, 34.0),
            (982.0, 0.22, 16.0), (636.0, 0.48, 18.0), (608.0, 0.58, 18.0),
        ],
        seed=4410,
    )
    _, dec1 = analyze_spectrum_full(sp_pp_baso4)
    ep1 = dec1.expert_protocol
    assert ep1 is not None and ep1.verdict_tier == "T3_COMPOSITE_BLEND"
    assert ep1.composite_hypothesis is not None

    # PP + Talc (filled blend)
    sp_pp_talc = _make_lorentz(
        [
            (3677.0, 0.36, 12.0), (2954.0, 0.78, 34.0), (2918.0, 0.72, 28.0), (2838.0, 0.40, 22.0),
            (1456.0, 0.48, 22.0), (1376.0, 0.54, 16.0), (1016.0, 0.96, 42.0), (669.0, 0.66, 22.0),
        ],
        seed=4411,
    )
    _, dec2 = analyze_spectrum_full(sp_pp_talc)
    ep2 = dec2.expert_protocol
    assert ep2 is not None and ep2.verdict_tier == "T3_COMPOSITE_BLEND"
    assert ep2.composite_hypothesis is not None


def test_r4_fallback_vetting_toggle_decoupled_and_consistent(monkeypatch: pytest.MonkeyPatch) -> None:
    # Clean synthetic POM (polyacetal) spectrum: absent from the compact 510 library -> v4_physics_fallback
    sp_pom = _make_lorentz(
        [
            (2980.0, 0.28, 34.0), (2922.0, 0.38, 34.0), (1470.0, 0.24, 24.0),
            (1434.0, 0.20, 20.0), (1238.0, 0.42, 22.0), (1092.0, 0.96, 36.0),
            (932.0, 0.88, 28.0), (898.0, 0.98, 24.0), (630.0, 0.34, 22.0),
        ],
        wn_min=500.0,
        seed=4420,
    )
    monkeypatch.delenv("SPECTRA_AXIOM_OFF", raising=False)
    _, dec_on = analyze_spectrum_full(sp_pom)
    ep_on = dec_on.expert_protocol
    uv_on = resolve_unified_verdict(dec_on)
    assert ep_on is not None
    assert canonicalize_family(ep_on.family_id) == "pom"
    assert ep_on.should_abstain is False
    assert uv_on.is_named is True
    assert canonicalize_family(uv_on.canonical_name) == "pom"

    # Toggle only r4_factory_decision_fix OFF while keeping r4_factory_fallback_vetting ON
    monkeypatch.setenv("SPECTRA_AXIOM_OFF", "r4_factory_decision_fix")
    _, dec_dec_off = analyze_spectrum_full(sp_pom)
    assert dec_dec_off.expert_protocol is not None
    assert canonicalize_family(dec_dec_off.expert_protocol.family_id) == "pom"

    # Toggle r4_factory_fallback_vetting OFF independently
    monkeypatch.setenv("SPECTRA_AXIOM_OFF", "r4_factory_fallback_vetting")
    _, dec_vet_off = analyze_spectrum_full(sp_pom)
    assert dec_vet_off.expert_protocol is not None
    uv_off = resolve_unified_verdict(dec_vet_off)
    assert uv_off is not None


def test_r4_unified_verdict_matches_report_contract_on_named_and_abstained(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("SPECTRA_AXIOM_OFF", raising=False)
    # Clean Polystyrene -> named verdict, zero alarm over named
    sp_ps = _make_lorentz(
        [
            (3026, 0.28, 22), (2924, 0.34, 30), (1601, 0.26, 14),
            (1493, 0.58, 16), (1452, 0.52, 18), (756, 0.72, 18), (698, 0.95, 16),
        ],
        wn_min=550.0,
        seed=4430,
    )
    _, dec_ps = analyze_spectrum_full(sp_ps)
    uv_ps = resolve_unified_verdict(dec_ps)
    assert uv_ps.is_named is True
    assert uv_ps.canonical_name == "styrenic"
    assert dec_ps.expert_protocol is not None
    assert dec_ps.expert_protocol.self_error_detected is False
    assert dec_ps.expert_protocol.should_abstain is False

    # Pure NC membrane blank -> withheld verdict, must NOT name a material
    sp_nc = _make_lorentz(
        [(1646, 0.92, 34), (1276, 0.98, 32), (1062, 0.95, 58), (836, 0.68, 36), (750, 0.28, 24), (688, 0.20, 24)],
        wn_min=550.0,
        seed=4431,
    )
    _, dec_nc = analyze_spectrum_full(sp_nc)
    uv_nc = resolve_unified_verdict(dec_nc)
    assert uv_nc.is_named is False
