"""Round 6 engine identification tests (`r6_*` first-principles vibrational physics guards)."""
from __future__ import annotations

import os
from pathlib import Path
import sys

import numpy as np
import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT / "src") not in sys.path:
    sys.path.insert(0, str(REPO_ROOT / "src"))

from spectra_axiom import library as lib_mod  # noqa: E402
from spectra_axiom import v5_identify as v5m  # noqa: E402


def _gauss_spectrum(wn: np.ndarray, peaks: list[tuple[float, float, float]]) -> np.ndarray:
    y = np.zeros_like(wn, dtype=float)
    for center, amp, sigma in peaks:
        y += amp * np.exp(-0.5 * ((wn - center) / sigma) ** 2)
    return y


def test_r6_pvc_aromatic_guard_vetoes_monosubstituted_styrenic_without_chcl(monkeypatch):
    """A monosubstituted-aromatic spectrum (698 + 756 + 1493 cm-1, no 1254/615 C-Cl) must be vetoed as PVC."""
    lib_mod.reset()
    lib = lib_mod.get_active_library()
    cache = v5m._get_cache(lib)
    wn = lib.wn.astype(float)

    # Synthetic polystyrene-like vibrational spectrum: 698, 756, 1452, 1493, 1601, 2920, 3026 cm-1 (no 1254, no 615)
    y_ps = _gauss_spectrum(
        wn,
        [
            (698.0, 1.00, 10.0),
            (756.0, 0.55, 10.0),
            (1452.0, 0.35, 12.0),
            (1493.0, 0.25, 8.0),
            (1601.0, 0.12, 8.0),
            (2922.0, 0.28, 18.0),
            (3026.0, 0.15, 12.0),
        ],
    )
    q_ps = v5m._prepare_query(wn, y_ps, cache)

    monkeypatch.delenv("SPECTRA_AXIOM_OFF", raising=False)
    ok_on, rsn_on = v5m._check_group_physics("pvc", q_ps)
    assert not ok_on
    assert rsn_on == "pvc_veto_monosub_aromatic"

    # Independent switch: disabling r6_pvc_aromatic_guard alone bypasses this veto
    monkeypatch.setenv("SPECTRA_AXIOM_OFF", "r6_pvc_aromatic_guard")
    ok_off, _ = v5m._check_group_physics("pvc", q_ps)
    assert ok_off


def test_r6_pvc_aromatic_guard_preserves_rigid_and_plasticized_pvc(monkeypatch):
    """True rigid PVC (1254 + 1428 + 615/690) and phthalate-plasticized PVC (1254/1275 + 1725) must pass."""
    lib_mod.reset()
    lib = lib_mod.get_active_library()
    cache = v5m._get_cache(lib)
    wn = lib.wn.astype(float)

    # Rigid PVC: C-Cl 615 & 690, CH-Cl wag 1254, CH2 bend 1428, CH 2912
    y_upvc = _gauss_spectrum(
        wn,
        [
            (615.0, 0.85, 14.0),
            (690.0, 0.60, 14.0),
            (960.0, 0.30, 12.0),
            (1254.0, 0.75, 14.0),
            (1332.0, 0.35, 12.0),
            (1428.0, 0.60, 14.0),
            (2912.0, 0.40, 18.0),
        ],
    )
    # Phthalate-plasticized PVC: ester C=O 1724, phthalate C-O / CH-Cl 1254-1275, ortho-aromatic 742, C-Cl 615
    y_ppvc = _gauss_spectrum(
        wn,
        [
            (615.0, 0.45, 14.0),
            (698.0, 0.40, 12.0),
            (744.0, 0.30, 10.0),
            (1124.0, 0.35, 14.0),
            (1258.0, 0.65, 16.0),
            (1428.0, 0.35, 14.0),
            (1493.0, 0.08, 8.0),
            (1724.0, 0.85, 14.0),
            (2924.0, 0.50, 20.0),
        ],
    )

    monkeypatch.delenv("SPECTRA_AXIOM_OFF", raising=False)
    for y_pvc in (y_upvc, y_ppvc):
        q = v5m._prepare_query(wn, y_pvc, cache)
        ok, rsn = v5m._check_group_physics("pvc", q)
        assert ok, f"True PVC unexpectedly vetoed: {rsn}"


def test_r6_pvc_aromatic_guard_is_independent_of_other_switches(monkeypatch):
    """r6_pvc_aromatic_guard must remain active even when r3_*/r4_* switches are OFF."""
    lib_mod.reset()
    lib = lib_mod.get_active_library()
    cache = v5m._get_cache(lib)
    wn = lib.wn.astype(float)
    y_ps = _gauss_spectrum(
        wn,
        [
            (698.0, 1.00, 10.0),
            (756.0, 0.55, 10.0),
            (1493.0, 0.25, 8.0),
            (1601.0, 0.12, 8.0),
            (2922.0, 0.28, 18.0),
        ],
    )
    q_ps = v5m._prepare_query(wn, y_ps, cache)
    monkeypatch.setenv("SPECTRA_AXIOM_OFF", "r3_required_band_veto,r3_unexplained_peak_veto,r4_unknown_margin")
    ok, rsn = v5m._check_group_physics("pvc", q_ps)
    assert not ok
    assert rsn == "pvc_veto_monosub_aromatic"


def test_r6_vinylester_glycosidic_guard_vetoes_cellulose_acetate_and_preserves_pvac_eva(monkeypatch):
    """Cellulose acetate (dominant 1035-1055 cm-1 glycosidic C-O-C >= 1225 cm-1, weak C-H) is vetoed as vinylester;
    true PVAc (1228 > 1020 cm-1) and EVA (strong aliphatic C-H, weak 1035-1075 cm-1) pass."""
    lib_mod.reset()
    lib = lib_mod.get_active_library()
    cache = v5m._get_cache(lib)
    wn = lib.wn.astype(float)

    # Synthetic cellulose acetate: dominant pyranose C-O-C at 1042 cm-1, acetate 1225/1370/1742 cm-1, weak C-H
    y_ca = _gauss_spectrum(
        wn,
        [
            (902.0, 0.08, 12.0),
            (1042.0, 1.00, 18.0),
            (1225.0, 0.85, 16.0),
            (1370.0, 0.45, 12.0),
            (1742.0, 0.65, 14.0),
            (2945.0, 0.04, 18.0),
        ],
    )
    # Synthetic PVAc: dominant 1228 cm-1 acetate C-O, secondary 1020 cm-1 C-O (< 1228), strong 1734 cm-1 C=O
    y_pvac = _gauss_spectrum(
        wn,
        [
            (1020.0, 0.62, 16.0),
            (1228.0, 1.00, 16.0),
            (1372.0, 0.42, 12.0),
            (1432.0, 0.20, 12.0),
            (1734.0, 0.92, 14.0),
            (2925.0, 0.14, 18.0),
        ],
    )
    # Synthetic EVA: strong aliphatic C-H 2918/2850, CH2 1465, ester 1738/1238, weak 1020
    y_eva = _gauss_spectrum(
        wn,
        [
            (720.0, 0.30, 10.0),
            (1020.0, 0.22, 14.0),
            (1238.0, 0.80, 16.0),
            (1372.0, 0.28, 12.0),
            (1465.0, 0.48, 12.0),
            (1738.0, 0.65, 14.0),
            (2850.0, 0.65, 14.0),
            (2918.0, 1.00, 16.0),
        ],
    )

    q_ca = v5m._prepare_query(wn, y_ca, cache)
    q_pvac = v5m._prepare_query(wn, y_pvac, cache)
    q_eva = v5m._prepare_query(wn, y_eva, cache)

    monkeypatch.delenv("SPECTRA_AXIOM_OFF", raising=False)
    ok_ca, rsn_ca = v5m._check_group_physics("vinylester", q_ca)
    assert not ok_ca
    assert rsn_ca == "vinylester_veto_glycosidic_coc"

    ok_pvac, rsn_pvac = v5m._check_group_physics("vinylester", q_pvac)
    assert ok_pvac, f"True PVAc unexpectedly vetoed: {rsn_pvac}"
    ok_eva, rsn_eva = v5m._check_group_physics("vinylester", q_eva)
    assert ok_eva, f"True EVA unexpectedly vetoed: {rsn_eva}"

    # Standalone switch turns off this guard alone
    monkeypatch.setenv("SPECTRA_AXIOM_OFF", "r6_vinylester_glycosidic_guard")
    ok_off, _ = v5m._check_group_physics("vinylester", q_ca)
    assert ok_off

    # Independent of r3_*/r4_* switches
    monkeypatch.setenv("SPECTRA_AXIOM_OFF", "r3_required_band_veto,r3_unexplained_peak_veto,r4_unknown_margin")
    ok_ind, rsn_ind = v5m._check_group_physics("vinylester", q_ca)
    assert not ok_ind
    assert rsn_ind == "vinylester_veto_glycosidic_coc"


def test_r6_cellulose_atr_organic_guard_accepts_atr_cellulose_and_rejects_inorganic_silicate(monkeypatch):
    """ATR-attenuated cellulose (dominant 1030 cm-1 C-O-C + beta-1,4-glycosidic 1160 cm-1 bridge +
    weak 2900 cm-1 C-H + either 3330 cm-1 O-H or 1310-1470 cm-1 CH bend) must pass cellulose physics,
    while pure inorganic silicate (1030 cm-1 Si-O without 1160/C-H/CH-bend) remains rejected."""
    lib_mod.reset()
    lib = lib_mod.get_active_library()
    cache = v5m._get_cache(lib)
    wn = lib.wn.astype(float)

    # Synthetic ATR cellulose (cotton/cellulose-like): huge 1032 C-O-C, clear 1160 bridge, attenuated 2900 C-H + 3340 O-H
    y_atr_cel_oh = _gauss_spectrum(
        wn,
        [
            (1032.0, 1.00, 28.0),
            (1160.0, 0.14, 12.0),
            (1370.0, 0.04, 15.0),
            (2900.0, 0.032, 22.0),
            (3340.0, 0.11, 110.0),
        ],
    )
    # Synthetic ATR cotton fiber with attenuated 2900 C-H (0.011) + strong 1160 bridge + 1315-1430 CH bend
    y_atr_cel_chb = _gauss_spectrum(
        wn,
        [
            (897.0, 0.07, 10.0),
            (1032.0, 1.00, 28.0),
            (1160.0, 0.16, 12.0),
            (1370.0, 0.08, 16.0),
            (1428.0, 0.07, 14.0),
            (2900.0, 0.011, 18.0),
        ],
    )
    # Pure inorganic silicate (quartz/clay): dominant 1035 Si-O only, no 1160 bridge, no C-H, no CH bend
    y_silicate = _gauss_spectrum(
        wn,
        [
            (795.0, 0.25, 18.0),
            (1035.0, 1.00, 35.0),
            (3400.0, 0.10, 120.0),
        ],
    )

    q_oh = v5m._prepare_query(wn, y_atr_cel_oh, cache)
    q_chb = v5m._prepare_query(wn, y_atr_cel_chb, cache)
    q_sil = v5m._prepare_query(wn, y_silicate, cache)

    monkeypatch.delenv("SPECTRA_AXIOM_OFF", raising=False)
    ok_oh, rsn_oh = v5m._check_group_physics("cellulose", q_oh)
    assert ok_oh, f"ATR cellulose (O-H branch) unexpectedly vetoed: {rsn_oh}"
    ok_chb, rsn_chb = v5m._check_group_physics("cellulose", q_chb)
    assert ok_chb, f"ATR cellulose (CH-bend branch) unexpectedly vetoed: {rsn_chb}"

    ok_sil, rsn_sil = v5m._check_group_physics("cellulose", q_sil)
    assert not ok_sil
    assert rsn_sil == "cellulose_no_organic_ch_peak"

    # Standalone switch disables ATR organic acceptance cleanly
    monkeypatch.setenv("SPECTRA_AXIOM_OFF", "r6_cellulose_atr_organic_guard")
    ok_oh_off, rsn_oh_off = v5m._check_group_physics("cellulose", q_oh)
    assert not ok_oh_off
    assert rsn_oh_off == "cellulose_no_organic_ch_peak"
    ok_chb_off, rsn_chb_off = v5m._check_group_physics("cellulose", q_chb)
    assert not ok_chb_off
    assert rsn_chb_off == "cellulose_no_organic_ch_peak"

    # Independent of r3_required_band_veto (still accepts ATR cellulose when r3_required_band_veto is OFF)
    monkeypatch.setenv("SPECTRA_AXIOM_OFF", "r3_required_band_veto")
    ok_ind, _ = v5m._check_group_physics("cellulose", q_chb)
    assert ok_ind
