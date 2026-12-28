"""Unit tests for spectra_axiom.v5_identify (dual-view retrieval + Axiom physics veto)."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pytest

from spectra_axiom.v5_identify import (
    arpls_baseline,
    identify_v5,
    _check_group_physics,
    _check_ir_activity,
    _get_cache,
    _is_strict_inorganic_mineral,
    _prepare_query,
)


@dataclass
class _MockLibrary:
    wn: np.ndarray
    spectra: np.ndarray
    group: np.ndarray
    material_class: np.ndarray
    key: int


def _gauss(wn: np.ndarray, center: float, sigma: float, amp: float) -> np.ndarray:
    return amp * np.exp(-0.5 * ((wn - center) / sigma) ** 2)


def _synth_spectrum(wn: np.ndarray, peaks: list[tuple[float, float, float]]) -> np.ndarray:
    y = np.zeros_like(wn, dtype=np.float64)
    for c, s, a in peaks:
        y += _gauss(wn, c, s, a)
    m = float(np.max(y))
    return (y / m) if m > 0 else y


def _build_mock_library(key: int = 9001) -> tuple[np.ndarray, _MockLibrary, dict[str, np.ndarray]]:
    wn = np.linspace(402.0, 3996.0, 600, dtype=np.float64)
    templates = {
        "pe": _synth_spectrum(
            wn,
            [(2918, 16, 1.00), (2850, 14, 0.72), (1466, 12, 0.42), (722, 9, 0.32), (730, 8, 0.24)],
        ),
        "pp": _synth_spectrum(
            wn,
            [
                (2952, 16, 0.95),
                (2918, 16, 1.00),
                (2870, 14, 0.65),
                (2840, 14, 0.55),
                (1456, 13, 0.55),
                (1377, 10, 0.52),
                (1167, 10, 0.22),
                (997, 9, 0.20),
                (973, 9, 0.22),
                (841, 9, 0.16),
            ],
        ),
        "pet": _synth_spectrum(
            wn,
            [
                (1718, 14, 1.00),
                (1245, 22, 0.90),
                (1096, 20, 0.85),
                (1018, 12, 0.45),
                (872, 10, 0.28),
                (725, 11, 0.70),
                (2968, 18, 0.16),
            ],
        ),
        "pa6": _synth_spectrum(
            wn,
            [
                (3298, 45, 0.55),
                (2932, 20, 0.65),
                (2860, 18, 0.42),
                (1638, 18, 1.00),
                (1542, 18, 0.82),
                (1462, 14, 0.28),
                (1262, 14, 0.22),
                (688, 22, 0.30),
            ],
        ),
        "ptfe": _synth_spectrum(
            wn,
            [(1208, 18, 1.00), (1152, 16, 0.92), (638, 12, 0.28), (554, 14, 0.22), (506, 14, 0.30)],
        ),
        "ps": _synth_spectrum(
            wn,
            [
                (3026, 14, 0.35),
                (2922, 18, 0.55),
                (1601, 9, 0.26),
                (1493, 9, 0.52),
                (1452, 11, 0.58),
                (756, 11, 0.68),
                (698, 11, 1.00),
            ],
        ),
        "silicate": _synth_spectrum(
            wn,
            [(1082, 36, 1.00), (796, 14, 0.34), (778, 12, 0.28), (462, 20, 0.55)],
        ),
        "carbonate": _synth_spectrum(
            wn,
            [(1424, 38, 1.00), (875, 10, 0.52), (712, 8, 0.24)],
        ),
        "cellulose": _synth_spectrum(
            wn,
            [(3340, 95, 0.45), (2900, 26, 0.24), (1642, 22, 0.14), (1428, 16, 0.18), (1160, 18, 0.35), (1056, 26, 1.00), (1032, 22, 0.92)],
        ),
        "ood_drug": _synth_spectrum(
            wn,
            [(2242, 8, 0.55), (1685, 12, 0.90), (1592, 10, 0.72), (1320, 14, 0.65), (942, 10, 0.80), (812, 9, 0.60)],
        ),
    }

    cols = []
    groups = []
    mcls = []
    spec_map = [
        ("pe", "olefin", "polyethylene"),
        ("pp", "olefin", "polypropylene"),
        ("pet", "polyester", "polyethylene terephthalate"),
        ("pa6", "polyamide", "polyamide 6"),
        ("ptfe", "fluoro", "polytetrafluoroethylene"),
        ("ps", "styrenic", "polystyrene"),
        ("silicate", "silicate", "mineral"),
        ("carbonate", "carbonate", "mineral"),
        ("cellulose", "cellulose", "cellulose"),
        ("ood_drug", "OOD", "pharmaceutical"),
    ]
    # Add 3 slightly perturbed replicates per template for realistic multi-exemplar retrieval
    rng = np.random.default_rng(42)
    for k_name, grp, mc in spec_map:
        base = templates[k_name]
        for rep in range(3):
            y = np.clip(base + rng.normal(0.0, 0.004, size=wn.size), 0.0, None)
            cols.append(y.astype(np.float32))
            groups.append(grp)
            mcls.append(mc)

    lib = _MockLibrary(
        wn=wn,
        spectra=np.column_stack(cols),
        group=np.array(groups, dtype=object),
        material_class=np.array(mcls, dtype=object),
        key=key,
    )
    return wn, lib, templates


def test_arpls_baseline_removes_curved_background():
    wn = np.linspace(400.0, 4000.0, 600)
    t = np.linspace(-1.0, 1.0, 600)
    signal = _gauss(wn, 1720, 18, 0.8) + _gauss(wn, 1245, 22, 0.6)
    bg = 0.25 + 0.30 * t + 0.20 * (t ** 2)
    bl = arpls_baseline(signal + bg)
    corr = (signal + bg) - bl
    # Baseline outside peak windows should be near zero; peak amplitude preserved
    quiet = (wn > 2000) & (wn < 2600)
    assert float(np.max(np.abs(corr[quiet]))) < 0.05
    assert float(np.max(corr)) > 0.65


def test_identify_clean_and_pe_pp_disambiguation():
    wn, lib, tpl = _build_mock_library(key=9101)

    name_pe, conf_pe = identify_v5(wn, tpl["pe"], lib)
    assert name_pe == "olefin/polyethylene"
    assert 0.5 <= conf_pe <= 1.0

    name_pp, conf_pp = identify_v5(wn, tpl["pp"], lib)
    assert name_pp == "olefin/polypropylene"
    assert 0.5 <= conf_pp <= 1.0

    for k, expected in [
        ("pet", "polyester"),
        ("pa6", "polyamide"),
        ("ptfe", "fluoro"),
        ("ps", "styrenic"),
        ("cellulose", "cellulose"),
    ]:
        pred, conf = identify_v5(wn, tpl[k], lib)
        assert pred == expected, f"Expected {expected}, got {pred} ({conf:.3f})"
        assert 0.5 <= conf <= 1.0


def test_identify_stress_invariance_shift_baseline_noise():
    wn, lib, tpl = _build_mock_library(key=9102)
    rng = np.random.default_rng(7)
    t = np.linspace(-1.0, 1.0, wn.size)

    for k, expected in [
        ("pe", "olefin/polyethylene"),
        ("pp", "olefin/polypropylene"),
        ("pet", "polyester"),
        ("pa6", "polyamide"),
        ("ps", "styrenic"),
    ]:
        # Apply +3 cm^-1 calibration shift + sloping & curved baseline + 1% Gaussian noise
        y_shifted = np.interp(wn, wn + 3.0, tpl[k])
        y_stress = y_shifted + 0.18 * t + 0.14 * (t ** 2) + rng.normal(0.0, 0.01, size=wn.size)
        pred, conf = identify_v5(wn, y_stress, lib)
        assert pred == expected, f"Stress mismatch for {k}: got {pred} ({conf:.3f})"


def test_ood_and_physics_veto_rejection():
    wn, lib, tpl = _build_mock_library(key=9103)

    # 1. Flat / pure noise -> abstain
    rng = np.random.default_rng(123)
    assert identify_v5(wn, rng.normal(0.0, 0.01, size=wn.size), lib)[0] is None

    # 2. Atmospheric CO2-only blank (2358 cm^-1) -> abstain
    co2_blank = _synth_spectrum(wn, [(2358, 14, 1.0), (2336, 12, 0.65)])
    assert identify_v5(wn, co2_blank, lib)[0] is None

    # 3. Hygroscopic halite adsorbed-water monotonic tail (1638 cm^-1 + weak 3400 OH, no Amide II peak, no C-H) -> abstain
    halite_h2o = _synth_spectrum(wn, [(1638, 42, 1.0), (3410, 110, 0.35)])
    pred_h, _ = identify_v5(wn, halite_h2o, lib)
    assert pred_h is None

    # 4. Known library OOD drug -> abstain
    assert identify_v5(wn, tpl["ood_drug"], lib)[0] is None

    # 5. Novel OOD with unexplained sharp peaks not in library candidate -> abstain via residual veto
    novel_ood = tpl["pet"] + _gauss(wn, 2120, 10, 0.85) + _gauss(wn, 1560, 11, 0.75) + _gauss(wn, 915, 10, 0.70)
    pred_nov, _ = identify_v5(wn, novel_ood, lib)
    assert pred_nov is None


def test_physics_veto_biotite_vs_pvoh_and_ps_vs_mineral():
    wn, lib, tpl = _build_mock_library(key=9104)
    cache = _get_cache(lib)

    # Biotite silicate (1146 + 930 cm^-1, MCT wn >= 804) must pass _is_strict_inorganic_mineral
    y_biotite = _synth_spectrum(wn, [(1146, 26, 1.00), (930, 22, 0.35), (876, 16, 0.22)])
    y_biotite[wn < 804.0] = np.nan
    q_bio = _prepare_query(wn, y_biotite, cache)
    assert q_bio is not None
    ok_bio, why_bio = _is_strict_inorganic_mineral(q_bio)
    assert ok_bio, f"Biotite wrongly vetoed: {why_bio}"

    # Specular PVOH (isolated 1110 + 650, zero 870-950 / 1135-1180) must be vetoed as inorganic mineral
    y_pvoh_refl = _synth_spectrum(wn, [(1112, 12, 1.00), (650, 14, 0.60)])
    q_pvoh = _prepare_query(wn, y_pvoh_refl, cache)
    assert q_pvoh is not None
    ok_pvoh, why_pvoh = _is_strict_inorganic_mineral(q_pvoh)
    assert (not ok_pvoh) and why_pvoh == "mineral_veto_pvoh_refl"

    # Polystyrene foam (698 + 756 + low CH 0.08 + 1030 filler) must be vetoed as inorganic mineral
    y_ps_foam = _synth_spectrum(wn, [(698, 12, 1.00), (756, 12, 0.45), (1030, 25, 0.50), (2920, 18, 0.09)])
    q_ps = _prepare_query(wn, y_ps_foam, cache)
    assert q_ps is not None
    ok_ps, why_ps = _is_strict_inorganic_mineral(q_ps)
    assert (not ok_ps) and why_ps == "mineral_veto_ps_ring"


def test_thick_film_pe_and_thick_carbonate_physics_overrides():
    wn, lib, _ = _build_mock_library(key=9105)

    # Thick-film crystalline PE combination triad (720 + 1896 + 2022 + 1465, saturated C-H)
    y_thick_pe = _synth_spectrum(
        wn,
        [(720, 12, 1.00), (2022, 18, 0.72), (1896, 16, 0.50), (1465, 14, 0.28), (3606, 22, 0.60)],
    )
    pred_pe, conf_pe = identify_v5(wn, y_thick_pe, lib)
    assert pred_pe == "olefin/polyethylene"
    assert conf_pe >= 0.75

    # Thick-crystal inorganic carbonate overtone/combination triad (2514 + 1794 + 870)
    y_thick_carb = _synth_spectrum(
        wn,
        [(1794, 16, 1.00), (2514, 22, 0.85), (872, 12, 0.45)],
    )
    pred_c, conf_c = identify_v5(wn, y_thick_carb, lib)
    assert pred_c == "carbonate"
    assert conf_c >= 0.75


def test_nan_masks_descending_grid_and_empty_library_safety():
    wn, lib, tpl = _build_mock_library(key=9106)

    # Descending wavenumber array with different resolution
    wn_desc = np.linspace(3990.0, 410.0, 450)
    y_desc = np.interp(wn_desc, wn, tpl["pet"])
    pred, conf = identify_v5(wn_desc, y_desc, lib)
    assert pred == "polyester"
    assert 0.5 <= conf <= 1.0

    # Partial NaN window (e.g. MCT 700-3800)
    y_mct = tpl["pa6"].copy()
    y_mct[(wn < 700.0) | (wn > 3800.0)] = np.nan
    pred_mct, _ = identify_v5(wn, y_mct, lib)
    assert pred_mct == "polyamide"

    # All-NaN query must safely return (None, 0.0)
    assert identify_v5(wn, np.full_like(wn, np.nan), lib) == (None, 0.0)

    # Empty library must safely return (None, 0.0)
    empty_lib = _MockLibrary(
        wn=wn,
        spectra=np.zeros((wn.size, 0), dtype=np.float32),
        group=np.array([], dtype=object),
        material_class=np.array([], dtype=object),
        key=9107,
    )
    assert identify_v5(wn, tpl["pet"], empty_lib) == (None, 0.0)
