"""Unit tests for Round 2 Target 3 (`round2/mix`) modules and SPECTRA_AXIOM_OFF switches."""
from __future__ import annotations

import os
import subprocess
import sys

import numpy as np
import pytest

from spectra_axiom.r2_mix_tetracorder import (
    detect_secondary_tetracorder_btem,
    has_exclusive_band_candidate,
    local_continuum_removed,
    shift_tolerant_fratio,
)
from spectra_axiom.v5_bridge import (
    _is_co2_blank_query,
    _mixture_aware_secondary_penalty,
)


def _gauss(wn: np.ndarray, center: float, sigma: float, amp: float = 1.0) -> np.ndarray:
    return amp * np.exp(-0.5 * ((wn - center) / sigma) ** 2)


def test_r2_mix_tetracorder_zero_scipy_import() -> None:
    """Importing r2_mix_tetracorder must never pull scipy into the cold CLI hot path."""
    code = (
        "import sys; "
        "import spectra_axiom.r2_mix_tetracorder; "
        "scipy_mods = [m for m in sys.modules if m == 'scipy' or m.startswith('scipy.')]; "
        "assert scipy_mods == [], f'unexpected scipy imports: {scipy_mods}'"
    )
    p = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True)
    assert p.returncode == 0, p.stderr


def test_tetracorder_detects_hbonded_urethane_on_polyamide_and_toggles_off(monkeypatch: pytest.MonkeyPatch) -> None:
    """Shift-tolerant fratio detects H-bonded urethane C=O (1704 cm^-1) on polyamide and respects SPECTRA_AXIOM_OFF."""
    wn = np.arange(1254.0, 3500.0, 6.0)
    # Pure polyamide primary (Amide I 1640, Amide II 1542, CH2 2925/2855, NH 3300)
    pa = (
        _gauss(wn, 1640.0, 14.0, 0.95)
        + _gauss(wn, 1542.0, 14.0, 0.65)
        + _gauss(wn, 2925.0, 18.0, 0.55)
        + _gauss(wn, 2855.0, 16.0, 0.40)
        + _gauss(wn, 3300.0, 45.0, 0.45)
    )
    # PU exemplars with free urethane C=O at 1720-1724 cm^-1 + Amide II 1532 + MDI 1598
    pu1 = _gauss(wn, 1722.0, 14.0, 1.0) + _gauss(wn, 1532.0, 14.0, 0.75) + _gauss(wn, 1598.0, 10.0, 0.45)
    pu2 = _gauss(wn, 1718.0, 15.0, 1.0) + _gauss(wn, 1536.0, 14.0, 0.70) + _gauss(wn, 1596.0, 10.0, 0.40)
    X_lib = np.column_stack([pa, pu1, pu2])
    G_lib = np.array(["polyamide", "pu", "pu"], dtype=str)

    # Query: polyamide + shifted H-bonded urethane C=O at 1704 cm^-1
    y_blend = pa + _gauss(wn, 1704.0, 14.0, 0.48)
    s1_abs = pa / float(np.max(pa))

    # Pure polyamide must NOT trigger
    g2_pure, sc_pure, _ = detect_secondary_tetracorder_btem(wn, pa, s1_abs, "polyamide", X_lib, G_lib)
    assert g2_pure is None and sc_pure == 0.0
    assert has_exclusive_band_candidate(wn, pa, "polyamide") is False

    # Blend MUST trigger with high fratio
    assert has_exclusive_band_candidate(wn, y_blend, "polyamide") is True
    g2_b, sc_b, info = detect_secondary_tetracorder_btem(wn, y_blend, s1_abs, "polyamide", X_lib, G_lib)
    assert g2_b == "pu"
    assert sc_b >= 0.25
    assert info["n_passing_exemplars"] == 2

    # SPECTRA_AXIOM_OFF=mix_tetracorder_btem must cleanly disable both detector and pre-screen
    monkeypatch.setenv("SPECTRA_AXIOM_OFF", "mix_tetracorder_btem")
    assert has_exclusive_band_candidate(wn, y_blend, "polyamide") is False
    g2_off, sc_off, _ = detect_secondary_tetracorder_btem(wn, y_blend, s1_abs, "polyamide", X_lib, G_lib)
    assert g2_off is None and sc_off == 0.0


def test_tetracorder_vetoes_cellulose_acetate_and_oxidized_cotton() -> None:
    """Strong C=O (1735 cm^-1) on cellulose WITHOUT 1409 aromatic or 1535 Amide II must veto PET and PU."""
    wn = np.arange(1254.0, 3500.0, 6.0)
    cel = _gauss(wn, 3340.0, 85.0, 0.70) + _gauss(wn, 1428.0, 14.0, 0.45) + _gauss(wn, 1372.0, 12.0, 0.35)
    acetate = cel + _gauss(wn, 1735.0, 16.0, 0.95)  # strong ester C=O, NO 1409 aromatic, NO 1535 Amide II
    pet = _gauss(wn, 1720.0, 14.0, 1.0) + _gauss(wn, 1409.0, 8.0, 0.50) + _gauss(wn, 1506.0, 8.0, 0.22)
    pu = _gauss(wn, 1720.0, 14.0, 1.0) + _gauss(wn, 1535.0, 14.0, 0.75) + _gauss(wn, 1598.0, 10.0, 0.40)

    X_lib = np.column_stack([cel, pet, pet, pu, pu])
    G_lib = np.array(["cellulose", "polyester", "polyester", "pu", "pu"], dtype=str)
    s1_abs = cel / float(np.max(cel))

    g2, sc, _ = detect_secondary_tetracorder_btem(wn, acetate, s1_abs, "cellulose", X_lib, G_lib)
    assert g2 is None and sc == 0.0


def test_mixture_aware_secondary_penalty_physics_and_toggle(monkeypatch: pytest.MonkeyPatch) -> None:
    """Excuses primary-native O-H/Amide overlap for organic pairs while keeping absence and mineral penalties."""
    wn = np.arange(1254.0, 3500.0, 6.0)
    # 65% protein + 35% cellulose: strong Amide I+II (from protein) + O-H
    prot_cel = (
        _gauss(wn, 1645.0, 16.0, 0.90)
        + _gauss(wn, 1535.0, 16.0, 0.60)
        + _gauss(wn, 3320.0, 75.0, 0.55)
        + _gauss(wn, 1372.0, 12.0, 0.25)
    )
    assert _mixture_aware_secondary_penalty(wn, prot_cel, "protein", "cellulose") == 0.0
    # Mineral presence penalty MUST remain active!
    assert _mixture_aware_secondary_penalty(wn, prot_cel, "protein", "carbonate") >= 0.30
    # Absence penalty MUST remain active: polyester has NO C=O here!
    assert _mixture_aware_secondary_penalty(wn, prot_cel, "protein", "polyester") >= 0.35

    # 70% cellulose + 30% polyester: strong O-H (from cellulose) + ester C=O (from PET)
    cel_pet = _gauss(wn, 3340.0, 80.0, 0.80) + _gauss(wn, 1720.0, 14.0, 0.65) + _gauss(wn, 1409.0, 8.0, 0.30)
    assert _mixture_aware_secondary_penalty(wn, cel_pet, "cellulose", "polyester") == 0.0

    # SPECTRA_AXIOM_OFF=mix_cross_group_physics restores raw single-material presence penalty
    monkeypatch.setenv("SPECTRA_AXIOM_OFF", "mix_cross_group_physics")
    assert _mixture_aware_secondary_penalty(wn, prot_cel, "protein", "cellulose") >= 0.35
    assert _mixture_aware_secondary_penalty(wn, cel_pet, "cellulose", "polyester") >= 0.20


def test_co2_blank_query_guard_rejects_atmospheric_blank() -> None:
    """Atmospheric CO2-only spectrum must trigger _is_co2_blank_query so pure fallback abstains."""
    wn = np.arange(650.0, 3500.0, 6.0)
    co2 = _gauss(wn, 2350.0, 18.0, 1.0) + 0.02 * _gauss(wn, 1650.0, 20.0, 1.0)
    vraw = np.ones_like(wn, dtype=bool)
    vgood = ~((wn >= 2250.0) & (wn <= 2430.0))
    q_blank = {"wn": wn, "bc_all": co2, "bc_clean": np.where(vgood, co2, 0.0), "valid_raw": vraw, "valid_good": vgood}
    assert _is_co2_blank_query(q_blank) is True

    # Real polymer with strong band outside CO2 must NOT trigger blank guard
    poly = co2 + _gauss(wn, 1720.0, 16.0, 0.85)
    q_real = {"wn": wn, "bc_all": poly, "bc_clean": np.where(vgood, poly, 0.0), "valid_raw": vraw, "valid_good": vgood}
    assert _is_co2_blank_query(q_real) is False


def test_local_cr_and_shift_fratio_bounds() -> None:
    """Sanity checks for continuum removal and shift-tolerant fratio outputs."""
    wn = np.arange(1600.0, 1820.0, 6.0)
    y = 0.2 + 0.001 * (wn - 1600.0) + _gauss(wn, 1712.0, 12.0, 0.5)
    ref = _gauss(wn, 1724.0, 12.0, 1.0)
    mk, depth, dmax = local_continuum_removed(wn, y, 1688.0, 1742.0, flank=26.0)
    assert mk is not None and depth is not None and dmax > 0.35
    fr, d_res, fit = shift_tolerant_fratio(wn, y, ref, 1688.0, 1742.0, flank=26.0, max_shift=2)
    assert d_res > 0.35 and fit > 0.85 and fr > 0.30
