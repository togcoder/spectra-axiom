"""Round 5 Target 1 (`round5/sources`) regression tests.

Covers:
1. Per-group same-instrument preference with spectral-alias conflict resolution
   (same plastic enrolled under two different names on two instruments prefers the
   active instrument cleanly without returning None, while distinct materials on
   other instruments and instrument-agnostic references remain preserved).
2. `--remove-reference all` (case-insensitive) via API and zero-SciPy CLI.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pytest

from spectra_axiom import library, user_references, v5_identify


def _synth_spectrum(
    wn: np.ndarray,
    peaks: list[tuple[float, float, float]],
    *,
    shift: float = 0.0,
    slope: float = 0.0,
    seed: int = 0,
) -> np.ndarray:
    y = np.zeros_like(wn, dtype=np.float64)
    for center, width, height in peaks:
        y += height * np.exp(-0.5 * ((wn - (center + shift)) / width) ** 2)
    if slope != 0.0:
        t = (wn - wn[0]) / max(float(wn[-1] - wn[0]), 1.0)
        y = y + slope * t
    rng = np.random.default_rng(seed)
    y = np.maximum(0.0, y + rng.normal(0.0, 0.003, size=wn.size))
    return (y - y.min()) / max(float(y.max() - y.min()), 1e-8)


def _write_csv(path: Path, wn: np.ndarray, y: np.ndarray) -> Path:
    lines = ["wavenumber,absorbance"] + [f"{w:.2f},{v:.6f}" for w, v in zip(wn, y)]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


_RESIN_A_PEAKS = [
    (715.0, 14.0, 0.55),
    (842.0, 15.0, 0.72),
    (1152.0, 16.0, 0.95),
    (1318.0, 15.0, 0.88),
    (1665.0, 16.0, 0.78),
    (2235.0, 12.0, 0.82),
    (2945.0, 22.0, 0.48),
]

_DISTINCT_PTFE_PEAKS = [
    (503.0, 12.0, 0.55),
    (553.0, 12.0, 0.42),
    (639.0, 14.0, 0.60),
    (1150.0, 18.0, 1.00),
    (1208.0, 20.0, 0.96),
]

_DISTINCT_EVA_PEAKS = [
    (720.0, 14.0, 0.45),
    (1020.0, 16.0, 0.58),
    (1238.0, 18.0, 0.85),
    (1372.0, 14.0, 0.52),
    (1465.0, 15.0, 0.65),
    (1738.0, 16.0, 0.95),
    (2850.0, 18.0, 0.70),
    (2920.0, 20.0, 0.92),
]


@pytest.fixture()
def isolated_user_dir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    udir = tmp_path / "r5_plant_refs"
    monkeypatch.setenv("SPECTRA_AXIOM_USER_DIR", str(udir))
    monkeypatch.delenv("SPECTRA_AXIOM_OFF", raising=False)
    monkeypatch.delenv("SPECTRA_AXIOM_INSTRUMENT", raising=False)
    library.reset()
    yield udir
    library.reset()


def test_remove_reference_all_clears_store_via_api_and_cli(
    isolated_user_dir: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    wn = np.linspace(450.0, 3950.0, 600)
    f1 = _write_csv(tmp_path / "p1.csv", wn, _synth_spectrum(wn, _RESIN_A_PEAKS, seed=1))
    f2 = _write_csv(tmp_path / "p2.csv", wn, _synth_spectrum(wn, _DISTINCT_PTFE_PEAKS, seed=2))
    user_references.add_reference(f1, "plant_resin_1", instrument="Bruker Alpha II")
    user_references.add_reference(f2, "plant_ptfe_1", instrument="Thermo Nicolet iS50")
    assert len(user_references.list_references()) == 2

    rc = user_references.cli_entry(["--remove-reference", "all", "--json"])
    assert rc == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["status"] == "removed"
    assert len(payload["removed"]) == 2
    assert user_references.list_references() == []

    rc_empty = user_references.cli_entry(["--remove-reference", "ALL", "--json"])
    assert rc_empty == 1
    payload_empty = json.loads(capsys.readouterr().out)
    assert payload_empty["status"] == "not_found"
    assert payload_empty["removed"] == []


def test_per_group_same_instrument_preference_preserves_distinct_materials(
    isolated_user_dir: Path, tmp_path: Path
) -> None:
    """Per-group preference drops same-group duplicates from other instruments while keeping distinct materials."""
    wn = np.linspace(420.0, 3980.0, 900)
    for k in range(3):
        f_a = _write_csv(tmp_path / f"res_alpha_{k}.csv", wn, _synth_spectrum(wn, _RESIN_A_PEAKS, shift=(k - 1) * 1.0, seed=10 + k))
        f_b = _write_csv(tmp_path / f"res_nicolet_{k}.csv", wn, _synth_spectrum(wn, _RESIN_A_PEAKS, shift=(k - 1) * 1.0 + 1.5, seed=20 + k))
        f_ptfe = _write_csv(tmp_path / f"ptfe_nicolet_{k}.csv", wn, _synth_spectrum(wn, _DISTINCT_PTFE_PEAKS, shift=(k - 1) * 1.0, seed=30 + k))
        f_eva = _write_csv(tmp_path / f"eva_agn_{k}.csv", wn, _synth_spectrum(wn, _DISTINCT_EVA_PEAKS, shift=(k - 1) * 1.0, seed=40 + k))
        user_references.add_reference(f_a, "plant_resin_shared", instrument="Bruker Alpha II")
        user_references.add_reference(f_b, "plant_resin_shared", instrument="Thermo Nicolet iS50")
        user_references.add_reference(f_ptfe, "plant_ptfe_seal", instrument="Thermo Nicolet iS50")
        user_references.add_reference(f_eva, "plant_eva_film", instrument=None)

    arr_a = user_references.load_user_reference_arrays(active_instrument="Bruker Alpha II")
    assert arr_a is not None
    assert arr_a["preferred_groups"] == ["plant_resin_shared"]
    grps_a = arr_a["group"].tolist()
    insts_a = arr_a["instrument"].tolist()
    assert grps_a[:3] == ["plant_resin_shared"] * 3
    assert insts_a[:3] == ["Bruker Alpha II"] * 3
    assert grps_a.count("plant_resin_shared") == 3  # Nicolet copies of same group removed
    assert "plant_ptfe_seal" in grps_a  # Distinct material on Nicolet preserved
    assert "plant_eva_film" in grps_a   # Agnostic material preserved
    assert grps_a.index("plant_eva_film") < grps_a.index("plant_ptfe_seal")

    # End-to-end identification on Bruker Alpha II still recognizes plant_ptfe_seal from Nicolet!
    lib_a = library.get_active_library(instrument="Bruker Alpha II")
    q_ptfe = _synth_spectrum(wn, _DISTINCT_PTFE_PEAKS, shift=0.5, seed=99)
    pred_ptfe, conf_ptfe = v5_identify.identify_v5(wn, q_ptfe, lib_a)
    assert pred_ptfe is not None and pred_ptfe.split("/")[0] == "plant_ptfe_seal"
    assert conf_ptfe >= 0.70


def test_same_plastic_two_names_two_instruments_prefers_active_instrument_without_none(
    isolated_user_dir: Path, tmp_path: Path
) -> None:
    """Same polymer enrolled under two different names on two instruments (even with shift/baseline drift)
    must prefer the active instrument rather than colliding and returning None, while keeping distinct materials."""
    wn = np.linspace(420.0, 3980.0, 900)
    for k in range(3):
        # Same resin with realistic cross-instrument shift (3 cm^-1) and baseline tilt on Thermo Nicolet iS50
        fa = _write_csv(tmp_path / f"line1_{k}.csv", wn, _synth_spectrum(wn, _RESIN_A_PEAKS, shift=(k - 1) * 1.2, slope=0.0, seed=100 + k))
        fb = _write_csv(tmp_path / f"line2_{k}.csv", wn, _synth_spectrum(wn, _RESIN_A_PEAKS, shift=(k - 1) * 1.2 + 3.0, slope=0.18, seed=200 + k))
        fc = _write_csv(tmp_path / f"other_{k}.csv", wn, _synth_spectrum(wn, _DISTINCT_PTFE_PEAKS, shift=(k - 1) * 1.0, seed=300 + k))
        user_references.add_reference(fa, "custom_line1_alpha", instrument="Bruker Alpha II")
        user_references.add_reference(fb, "custom_line2_nicolet", instrument="Thermo Nicolet iS50")
        user_references.add_reference(fc, "custom_other_nicolet", instrument="Thermo Nicolet iS50")

    q = _synth_spectrum(wn, _RESIN_A_PEAKS, shift=0.5, seed=777)

    # On Bruker Alpha II: custom_line2_nicolet is superseded, custom_line1_alpha wins, custom_other_nicolet preserved
    lib_alpha = library.get_active_library(instrument="Bruker Alpha II")
    grps_alpha = set(lib_alpha.group.tolist())
    assert "custom_line1_alpha" in grps_alpha
    assert "custom_line2_nicolet" not in grps_alpha
    assert "custom_other_nicolet" in grps_alpha
    pred_a, conf_a = v5_identify.identify_v5(wn, q, lib_alpha)
    assert pred_a is not None and pred_a.split("/")[0] == "custom_line1_alpha"
    assert conf_a >= 0.70

    # On Thermo Nicolet iS50: custom_line1_alpha is superseded, custom_line2_nicolet wins, custom_other_nicolet preserved
    lib_beta = library.get_active_library(instrument="Thermo Nicolet iS50")
    grps_beta = set(lib_beta.group.tolist())
    assert "custom_line2_nicolet" in grps_beta
    assert "custom_line1_alpha" not in grps_beta
    assert "custom_other_nicolet" in grps_beta
    pred_b, conf_b = v5_identify.identify_v5(wn, q, lib_beta)
    assert pred_b is not None and pred_b.split("/")[0] == "custom_line2_nicolet"
    assert conf_b >= 0.70

    # On an unregistered third instrument: all stored groups remain available
    lib_other = library.get_active_library(instrument="Agilent Cary 630")
    grps_other = set(lib_other.group.tolist())
    assert {"custom_line1_alpha", "custom_line2_nicolet", "custom_other_nicolet"}.issubset(grps_other)
