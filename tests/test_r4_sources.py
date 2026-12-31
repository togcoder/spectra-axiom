"""Round 4 Target 2 (`round4/sources`) tests: licence verification, user_references polish, and library expansion."""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pytest

from spectra_axiom import library, user_references


def _synth_spectrum(wn: np.ndarray, peaks: list[tuple[float, float, float]], seed: int = 0) -> np.ndarray:
    y = np.zeros_like(wn, dtype=np.float64)
    for center, width, height in peaks:
        y += height * np.exp(-0.5 * ((wn - center) / width) ** 2)
    rng = np.random.default_rng(seed)
    y = np.maximum(0.0, y + rng.normal(0.0, 0.003, size=wn.size))
    return (y - y.min()) / max(float(y.max() - y.min()), 1e-8)


def _write_csv(path: Path, wn: np.ndarray, y: np.ndarray) -> Path:
    lines = ["wavenumber,absorbance"] + [f"{w:.2f},{v:.6f}" for w, v in zip(wn, y)]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


@pytest.fixture()
def isolated_user_dir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    udir = tmp_path / "r4_plant_refs"
    monkeypatch.setenv("SPECTRA_AXIOM_USER_DIR", str(udir))
    monkeypatch.delenv("SPECTRA_AXIOM_OFF", raising=False)
    monkeypatch.delenv("SPECTRA_AXIOM_INSTRUMENT", raising=False)
    library.reset()
    yield udir
    library.reset()


def test_docs_library_records_exact_curtin_and_pdms_licences() -> None:
    docs_path = Path(__file__).resolve().parent.parent / "docs" / "LIBRARY.md"
    text = docs_path.read_text(encoding="utf-8")
    curtin_lines = [ln for ln in text.splitlines() if ln.startswith("| `curtin.fn6a` |")]
    assert len(curtin_lines) == 1
    assert "`CC BY 3.0 AU`" in curtin_lines[0]
    assert "`CC-BY-4.0`" not in curtin_lines[0]
    assert "researchdata.edu.au/exploratory-analysis-infrared-printing-polymers/3856792" in curtin_lines[0]

    # Verify zen.25733914 explicitly pins the irrevocable CC-BY-4.0 v2.0.0 release (zenodo.25417822)
    pdms_lines = [ln for ln in text.splitlines() if ln.startswith("| `zen.25733914` |")]
    assert len(pdms_lines) == 1
    assert "25417822" in pdms_lines[0]


def test_remove_reference_all_clears_store_via_api_and_cli(
    isolated_user_dir: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    wn = np.linspace(450.0, 3950.0, 600)
    f1 = _write_csv(tmp_path / "p1.csv", wn, _synth_spectrum(wn, [(900, 14, 1.0), (1095, 18, 0.9)], seed=1))
    f2 = _write_csv(tmp_path / "p2.csv", wn, _synth_spectrum(wn, [(1770, 16, 1.0), (1220, 20, 0.8)], seed=2))
    user_references.add_reference(f1, "pom", instrument="Bruker Alpha II")
    user_references.add_reference(f2, "pc", instrument="Thermo Nicolet iS50")
    assert len(user_references.list_references()) == 2

    # CLI `--remove-reference all` removes every stored reference cleanly
    rc = user_references.cli_entry(["--remove-reference", "all", "--json"])
    assert rc == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["status"] == "removed"
    assert len(payload["removed"]) == 2
    assert user_references.list_references() == []

    # Calling `--remove-reference ALL` on empty store returns exit code 1 cleanly
    rc_empty = user_references.cli_entry(["--remove-reference", "ALL", "--json"])
    assert rc_empty == 1
    payload_empty = json.loads(capsys.readouterr().out)
    assert payload_empty["status"] == "not_found"
    assert payload_empty["removed"] == []


def test_same_instrument_preference_is_applied_per_material_group(
    isolated_user_dir: Path, tmp_path: Path
) -> None:
    wn = np.linspace(450.0, 3950.0, 600)
    f_pom_a = _write_csv(tmp_path / "pom_alpha.csv", wn, _synth_spectrum(wn, [(900, 14, 1.0), (1095, 18, 0.9)], seed=10))
    f_pom_b = _write_csv(tmp_path / "pom_nicolet.csv", wn, _synth_spectrum(wn, [(902, 14, 0.95), (1098, 18, 0.92)], seed=11))
    f_other_b = _write_csv(tmp_path / "custom_nicolet.csv", wn, _synth_spectrum(wn, [(1150, 15, 1.0), (1210, 16, 0.9)], seed=12))
    f_agn = _write_csv(tmp_path / "custom_agnostic.csv", wn, _synth_spectrum(wn, [(1735, 18, 1.0), (1240, 20, 0.85)], seed=13))

    user_references.add_reference(f_pom_a, "plant_pom", instrument="Bruker Alpha II")
    user_references.add_reference(f_pom_b, "plant_pom", instrument="Thermo Nicolet iS50")
    user_references.add_reference(f_other_b, "plant_ptfe", instrument="Thermo Nicolet iS50")
    user_references.add_reference(f_agn, "plant_eva", instrument=None)

    # On Bruker Alpha II:
    # - `plant_pom` keeps ONLY the Bruker Alpha II reference (placed first)
    # - `plant_ptfe` (other group measured on Nicolet) MUST be preserved, NOT globally dropped!
    # - `plant_eva` (instrument-agnostic) MUST be preserved!
    arr_a = user_references.load_user_reference_arrays(active_instrument="Bruker Alpha II")
    assert arr_a is not None
    assert arr_a["preferred_groups"] == ["plant_pom"]
    grps_a = arr_a["group"].tolist()
    insts_a = arr_a["instrument"].tolist()
    assert grps_a[0] == "plant_pom" and insts_a[0] == "Bruker Alpha II"
    assert grps_a.count("plant_pom") == 1  # Nicolet duplicate of plant_pom filtered out
    assert "plant_ptfe" in grps_a  # Other group on Nicolet preserved!
    assert "plant_eva" in grps_a   # Agnostic group preserved!
    # Agnostic other-group ref ordered before other-instrument other-group ref
    assert grps_a.index("plant_eva") < grps_a.index("plant_ptfe")

    # On Thermo Nicolet iS50: both plant_pom and plant_ptfe have Nicolet refs -> both kept from Nicolet, Alpha II pom filtered out
    arr_b = user_references.load_user_reference_arrays(active_instrument="Thermo Nicolet iS50")
    assert arr_b is not None
    assert arr_b["preferred_groups"] == ["plant_pom", "plant_ptfe"]
    grps_b = arr_b["group"].tolist()
    insts_b = arr_b["instrument"].tolist()
    assert grps_b.count("plant_pom") == 1
    assert insts_b[grps_b.index("plant_pom")] == "Thermo Nicolet iS50"
    assert "plant_ptfe" in grps_b
    assert "plant_eva" in grps_b
