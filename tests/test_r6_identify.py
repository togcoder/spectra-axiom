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
