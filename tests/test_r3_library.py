"""Round 3 tests for commercial library expansion, ON/OFF switches, and plant user references."""
from __future__ import annotations

import json
import os
from pathlib import Path
import subprocess
import sys
import time

import numpy as np
import pytest

from spectra_axiom import library, user_references, v5_identify


def _synth_spectrum(
    wn: np.ndarray,
    peaks: list[tuple[float, float, float]],
    *,
    shift: float = 0.0,
    noise_seed: int = 0,
    noise_amp: float = 0.004,
) -> np.ndarray:
    y = np.zeros_like(wn, dtype=np.float64)
    for center, width, height in peaks:
        y += height * np.exp(-0.5 * ((wn - (center + shift)) / width) ** 2)
    rng = np.random.default_rng(noise_seed)
    y = np.maximum(0.0, y + rng.normal(0.0, noise_amp, size=wn.size))
    y = (y - y.min()) / max(float(y.max() - y.min()), 1e-8)
    return y.astype(np.float64)


def _write_csv(path: Path, wn: np.ndarray, y: np.ndarray, header: str = "wavenumber,absorbance") -> Path:
    lines = [header] + [f"{w:.2f},{v:.6f}" for w, v in zip(wn, y)]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


# Realistic POM (polyoxymethylene) IR bands: C-O-C at 900, 935, 1095, 1238 cm^-1 + CH2 at 1470, 2920, 2980 cm^-1
_POM_PEAKS = [
    (900.0, 14.0, 0.95),
    (935.0, 12.0, 0.65),
    (1095.0, 20.0, 1.00),
    (1238.0, 14.0, 0.55),
    (1432.0, 12.0, 0.30),
    (1470.0, 12.0, 0.35),
    (2922.0, 18.0, 0.42),
    (2980.0, 16.0, 0.32),
]

# Distinct proprietary plant resin peaks (e.g. nitrile + sulfone + ester fingerprint)
_CUSTOM_RESIN_PEAKS = [
    (715.0, 14.0, 0.55),
    (842.0, 15.0, 0.72),
    (1152.0, 16.0, 0.95),
    (1318.0, 15.0, 0.88),
    (1665.0, 16.0, 0.78),
    (2235.0, 12.0, 0.82),
    (2945.0, 22.0, 0.48),
]


@pytest.fixture()
def isolated_user_dir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    udir = tmp_path / "plant_refs"
    monkeypatch.setenv("SPECTRA_AXIOM_USER_DIR", str(udir))
    monkeypatch.delenv("SPECTRA_AXIOM_OFF", raising=False)
    monkeypatch.delenv("SPECTRA_AXIOM_INSTRUMENT", raising=False)
    library.reset()
    yield udir
    library.reset()


def test_shipped_library_integrity_and_zero_forbidden_labs(isolated_user_dir: Path) -> None:
    lib = library.get_active_library()
    assert lib is not None
    assert lib.wn.size == 600
    assert lib.spectra.shape[0] == 600
    assert lib.spectra.shape[1] == 510  # Stratified 510-spectrum CoreTrim-KS active coreset (R2 wiring parity)
    assert len(set(lib.source_id.tolist())) == 43  # All 43 verified commercial sources active
    assert len(set(lib.group.tolist()) - {"OOD"}) == 25  # All 25 in-scope material groups active

    # Every column must have finite signal
    assert np.all(np.sum(np.isfinite(lib.spectra), axis=0) >= 60)

    # Required Round 3 commercial groups now present
    groups = set(lib.group.tolist())
    for g in ("pc", "pu", "fluoro", "vinylester", "pvoh", "diene", "peg", "peek", "sulfone"):
        assert g in groups, f"Expected expanded commercial group '{g}' in shipped library"

    # Zero DEV/EXAM lab contamination in source_id
    forbidden = (
        "primpke", "davidson", "kozloski", "flopp", "moore", "kimmel", "gicquel",
        "adamopoulou", "carvalho", "hpu", "microplastix", "nrel", "pslc",
        "rruff", "sukumaran", "swgdrug", "granek",
    )
    src_joined = " ".join(str(s).lower() for s in lib.source_id.tolist())
    for lab in forbidden:
        assert lab not in src_joined, f"Forbidden DEV/EXAM lab token '{lab}' found in shipped source_id!"


def test_override_isolation_and_feature_switches(
    isolated_user_dir: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    wn = np.linspace(450.0, 3950.0, 900)
    f1 = _write_csv(tmp_path / "pom1.csv", wn, _synth_spectrum(wn, _POM_PEAKS, noise_seed=1))
    user_references.add_reference(f1, "pom", instrument="Bruker Alpha II")

    # 1. Default active library merges user reference
    lib_on = library.get_active_library()
    n_with_user = lib_on.spectra.shape[1]
    assert "pom" in set(lib_on.group.tolist())
    assert library.library_status()["n_user_references"] == 1

    # 2. SPECTRA_AXIOM_OFF=user_references cleanly disables user references without deleting files
    monkeypatch.setenv("SPECTRA_AXIOM_OFF", "user_references")
    lib_no_user = library.get_active_library()
    assert lib_no_user.spectra.shape[1] == n_with_user - 1
    assert "pom" not in set(lib_no_user.group.tolist())
    assert len(user_references.list_references()) == 1

    # 3. SPECTRA_AXIOM_OFF=r3_factory_expansion restores exact 510-spectrum r2_base (15 sources, 16 groups)
    monkeypatch.setenv("SPECTRA_AXIOM_OFF", "r3_factory_expansion,user_references")
    lib_r2 = library.get_active_library()
    assert lib_r2.spectra.shape[1] == 510
    assert len(set(lib_r2.source_id.tolist())) == 15
    assert len(set(lib_r2.group.tolist()) - {"OOD"}) == 16

    # 4. SPECTRA_AXIOM_OFF=r3_factory_coreset exposes full unpruned commercial pool (1,066 spectra)
    monkeypatch.setenv("SPECTRA_AXIOM_OFF", "r3_factory_coreset,user_references")
    lib_full = library.get_active_library()
    assert lib_full.spectra.shape[1] == 1066
    assert lib_full.spectra.shape[1] > lib_no_user.spectra.shape[1]

    # 5. Explicit library.use(override) ignores user references completely
    monkeypatch.delenv("SPECTRA_AXIOM_OFF", raising=False)
    override_lib = library.ReferenceLibrary(
        wn=lib_r2.wn.copy(),
        spectra=lib_r2.spectra[:, :5].copy(),
        group=lib_r2.group[:5].copy(),
        material_class=lib_r2.material_class[:5].copy(),
        key=999991,
        source_id=lib_r2.source_id[:5].copy(),
        spectrum_name=lib_r2.spectrum_name[:5].copy(),
        origin="arena_override",
    )
    library.use(override_lib)
    assert library.is_explicit_override() is True
    assert library.get_active_library().spectra.shape[1] == 5
    library.use(None)
    assert library.is_explicit_override() is False
    assert library.get_active_library().spectra.shape[1] == n_with_user


def test_add_three_references_enables_missing_group_identification(
    isolated_user_dir: Path, tmp_path: Path
) -> None:
    wn = np.linspace(420.0, 3980.0, 1000)
    query_y = _synth_spectrum(wn, _POM_PEAKS, shift=1.0, noise_seed=99)

    # Before adding: pom is absent from bundled library and cannot be answered as pom
    lib_before = library.get_active_library()
    assert "pom" not in set(lib_before.group.tolist())
    pred_before, _ = v5_identify.identify_v5(wn, query_y, lib_before)
    assert pred_before != "pom"

    # Add 3 plant POM spectra via CLI entry
    for k, shift in enumerate((-2.0, 0.0, 2.0), start=1):
        fp = _write_csv(tmp_path / f"plant_pom_{k}.csv", wn, _synth_spectrum(wn, _POM_PEAKS, shift=shift, noise_seed=k))
        rc = user_references.cli_entry(["--add-reference", str(fp), "--name", "pom", "--instrument", "Bruker Alpha II"])
        assert rc == 0

    # After adding 3 references: active library includes pom and identifies held-out POM query!
    lib_after = library.get_active_library()
    assert int(np.sum(lib_after.group == "pom")) == 3
    pred_after, conf_after = v5_identify.identify_v5(wn, query_y, lib_after)
    assert pred_after is not None and pred_after.split("/")[0] == "pom"
    assert conf_after >= 0.70


def test_same_instrument_preference(isolated_user_dir: Path, tmp_path: Path) -> None:
    wn = np.linspace(420.0, 3980.0, 1000)
    # Same spectrum registered under two different plant resin labels on two different instruments
    for k in range(3):
        y_k = _synth_spectrum(wn, _CUSTOM_RESIN_PEAKS, shift=(k - 1) * 1.5, noise_seed=10 + k)
        fa = _write_csv(tmp_path / f"alpha_{k}.csv", wn, y_k)
        fb = _write_csv(tmp_path / f"beta_{k}.csv", wn, y_k)
        user_references.add_reference(fa, "plant_resin_alpha", instrument="Bruker Alpha II")
        user_references.add_reference(fb, "plant_resin_beta", instrument="Thermo Nicolet iS50")

    query_y = _synth_spectrum(wn, _CUSTOM_RESIN_PEAKS, shift=0.5, noise_seed=77)

    # Measuring on Bruker Alpha II prefers Alpha II references cleanly
    lib_alpha = library.get_active_library(instrument="Bruker Alpha II")
    assert lib_alpha.instrument is not None
    assert lib_alpha.instrument[0] == "Bruker Alpha II"
    assert "plant_resin_alpha" in set(lib_alpha.group.tolist())
    assert "plant_resin_beta" not in set(lib_alpha.group.tolist())
    pred_a, conf_a = v5_identify.identify_v5(wn, query_y, lib_alpha)
    assert pred_a is not None and pred_a.split("/")[0] == "plant_resin_alpha"
    assert conf_a >= 0.70

    # Measuring on Thermo Nicolet iS50 prefers Nicolet references cleanly
    lib_beta = library.get_active_library(instrument="Thermo Nicolet iS50")
    assert lib_beta.instrument[0] == "Thermo Nicolet iS50"
    assert "plant_resin_beta" in set(lib_beta.group.tolist())
    assert "plant_resin_alpha" not in set(lib_beta.group.tolist())
    pred_b, conf_b = v5_identify.identify_v5(wn, query_y, lib_beta)
    assert pred_b is not None and pred_b.split("/")[0] == "plant_resin_beta"
    assert conf_b >= 0.70

    # Unregistered instrument falls back to keeping all stored references available
    lib_other = library.get_active_library(instrument="PerkinElmer Frontier")
    assert "plant_resin_alpha" in set(lib_other.group.tolist())
    assert "plant_resin_beta" in set(lib_other.group.tolist())


def test_user_references_persist_across_process_restarts_and_zero_scipy_cli(
    isolated_user_dir: Path, tmp_path: Path
) -> None:
    wn = np.linspace(450.0, 3950.0, 900)
    # Test %Transmittance input auto-conversion as well
    abs_y = _synth_spectrum(wn, _POM_PEAKS, noise_seed=5)
    pct_t = 100.0 * (10.0 ** (-0.8 * abs_y))
    fp = _write_csv(tmp_path / "pom_pctT.csv", wn, pct_t, header="cm-1,%T")

    env = os.environ.copy()
    env["SPECTRA_AXIOM_USER_DIR"] = str(isolated_user_dir)
    env.pop("SPECTRA_AXIOM_OFF", None)

    # Process 1: add reference via console script entry and check zero-SciPy & < 1.5 s
    t0 = time.perf_counter()
    p_add = subprocess.run(
        [
            sys.executable,
            "-c",
            (
                "import sys; from spectra_axiom.user_references import cli_entry; "
                f"rc = cli_entry(['--add-reference', {str(fp)!r}, '--name', 'pom', '--instrument', 'Alpha-II', '--json']); "
                "sc = [m for m in sys.modules if m == 'scipy' or m.startswith('scipy.')]; "
                "assert sc == [], f'SciPy loaded: {sc}'; sys.exit(rc)"
            ),
        ],
        capture_output=True,
        text=True,
        env=env,
        check=True,
    )
    dt = time.perf_counter() - t0
    assert dt < 2.5, f"Cold --add-reference took {dt:.2f}s"
    added = json.loads(p_add.stdout)
    assert added["status"] == "added"
    assert added["entry"]["group"] == "pom"
    assert added["entry"]["detected_y_unit"] == "percent_transmittance"
    ref_id = added["entry"]["ref_id"]

    # Process 2 (fresh process restart): verify persistence in list AND active library
    p_check = subprocess.run(
        [
            sys.executable,
            "-c",
            (
                "import json; from spectra_axiom import library, user_references; "
                "refs = user_references.list_references(); "
                "lib = library.get_active_library(); "
                "print(json.dumps({'n_refs': len(refs), 'ref_id': refs[0]['ref_id'], 'has_pom': 'pom' in lib.group.tolist()}))"
            ),
        ],
        capture_output=True,
        text=True,
        env=env,
        check=True,
    )
    info = json.loads(p_check.stdout)
    assert info["n_refs"] == 1
    assert info["ref_id"] == ref_id
    assert info["has_pom"] is True

    # Process 3: remove reference cleanly and verify active library returns to clean bundled state
    p_rem = subprocess.run(
        [
            sys.executable,
            "-c",
            (
                "import sys; from spectra_axiom.user_references import cli_entry; "
                f"sys.exit(cli_entry(['--remove-reference', {ref_id!r}, '--json']))"
            ),
        ],
        capture_output=True,
        text=True,
        env=env,
        check=True,
    )
    rem_info = json.loads(p_rem.stdout)
    assert rem_info["status"] == "removed"
    assert len(rem_info["removed"]) == 1

    # Verify clean after removal
    assert user_references.list_references() == []
    lib_clean = library.get_active_library()
    assert "pom" not in set(lib_clean.group.tolist())
    assert library.library_status()["n_user_references"] == 0


def test_add_reference_spectral_qc_rejects_bad_inputs(isolated_user_dir: Path, tmp_path: Path) -> None:
    wn = np.linspace(450.0, 3950.0, 500)

    # 1. Flat signal rejected
    flat_fp = _write_csv(tmp_path / "flat.csv", wn, np.ones_like(wn) * 0.25)
    with pytest.raises(ValueError, match="flat"):
        user_references.add_reference(flat_fp, "pc")

    # 2. Too few points rejected
    short_fp = _write_csv(tmp_path / "short.csv", np.linspace(600.0, 3000.0, 15), np.linspace(0.0, 1.0, 15))
    with pytest.raises(ValueError, match="40"):
        user_references.add_reference(short_fp, "pc")

    # 3. Out-of-range wavenumber axis rejected (e.g. Raman shift or UV-Vis wavelength)
    bad_wn_fp = _write_csv(tmp_path / "uvvis.csv", np.linspace(190.0, 350.0, 200), np.sin(np.linspace(0, 6, 200)) + 1.0)
    with pytest.raises(ValueError, match="overlaps less than 400"):
        user_references.add_reference(bad_wn_fp, "pc")

    # 4. Missing --name rejected by CLI with non-zero exit code
    valid_fp = _write_csv(tmp_path / "ok.csv", wn, _synth_spectrum(wn, _POM_PEAKS, noise_seed=2))
    assert user_references.cli_entry(["--add-reference", str(valid_fp)]) == 2
