"""Round 6 tests for `bench/unknown_dev_gauge.py` and `bench/unknown_dev_extra_ood.npz`."""
from __future__ import annotations

import os
from pathlib import Path
import sys

import numpy as np
import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT / "bench") not in sys.path:
    sys.path.insert(0, str(REPO_ROOT / "bench"))

import unknown_dev_gauge as udg  # noqa: E402

FORBIDDEN_TOKENS = (
    "adamopoulou",
    "carvalho",
    "hpu",
    "microplastix",
    "nrel",
    "pslc",
    "rruff",
    "sukumaran",
    "swgdrug",
    "granek",
    "teague",
    "scipoly",
    "primpke",
    "davidson",
    "kozloski",
    "flopp",
    "moore",
    "kimmel",
    "gicquel",
)


def _max_pearson_core(wn: np.ndarray, q_mat: np.ndarray, r_mat: np.ndarray) -> float:
    core = (wn >= 800.0) & (wn <= 3050.0)
    qc = np.nan_to_num(q_mat[core], nan=0.0)
    rc = np.nan_to_num(r_mat[core], nan=0.0)
    qc = qc - qc.mean(axis=0, keepdims=True)
    rc = rc - rc.mean(axis=0, keepdims=True)
    qn = qc / np.maximum(np.linalg.norm(qc, axis=0, keepdims=True), 1e-9)
    rn = rc / np.maximum(np.linalg.norm(rc, axis=0, keepdims=True), 1e-9)
    return float((qn.T @ rn).max())


def test_r6_extra_ood_archive_schema_labels_and_non_overlap():
    extra_path = REPO_ROOT / "bench" / "unknown_dev_extra_ood.npz"
    unk_path = REPO_ROOT / "bench" / "unknowns.npz"
    ship_path = REPO_ROOT / "src" / "spectra_axiom" / "data" / "shippable_library.npz"
    assert extra_path.is_file()

    with np.load(extra_path, allow_pickle=False) as ex, np.load(unk_path, allow_pickle=False) as unk, np.load(
        ship_path, allow_pickle=False
    ) as ship:
        wn = ex["wn"]
        spec = ex["spectra"]
        names = ex["name"]
        sources = ex["source"]
        families = ex["family"]
        cls = ex["cls"]

        assert wn.shape == (600,)
        assert np.allclose(wn, unk["wn"])
        assert spec.ndim == 2 and spec.shape == (600, 75)
        assert len(names) == len(sources) == len(families) == len(cls) == 75
        assert len(set(sources.tolist())) == 9
        assert set(sources.tolist()).isdisjoint(set(unk["source"].tolist()))
        assert set(sources.tolist()).isdisjoint(set(ship["source_id"].tolist()))

        # Part B corrected cls labels: natural_lipid -> lipid_oil; all others strict ""
        for fam, c in zip(families.tolist(), cls.tolist()):
            assert fam in udg.PART_B_FAMILY_POLICY
            if fam == "natural_lipid":
                assert c == "lipid_oil"
            else:
                assert c == ""

        for s in list(sources) + list(names):
            low = str(s).lower()
            for tok in FORBIDDEN_TOKENS:
                assert tok not in low, f"Forbidden token {tok!r} in {s!r}"

        # Strict non-overlap against unknowns.npz and shippable_library.npz
        assert _max_pearson_core(wn, spec, unk["spectra"]) < 0.992
        assert _max_pearson_core(wn, spec, ship["spectra"]) < 0.992


def test_r6_part_b_classification_policy():
    # Natural lipid called lipid_oil is acceptable_correct (NOT an error)
    assert udg.classify_part_b_prediction("natural_lipid", "lipid_oil", "lipid_oil") == (False, False, True)
    # Natural lipid called vinylester (as axiom does) IS a hard misnaming
    assert udg.classify_part_b_prediction("natural_lipid", "lipid_oil", "vinylester") == (True, False, False)
    # Abstention is never an error
    assert udg.classify_part_b_prediction("natural_lipid", "lipid_oil", None) == (False, False, False)
    # Thermoplastic starch called cellulose is reported separately as near_family ("gần họ")
    assert udg.classify_part_b_prediction("thermoplastic_starch", "", "cellulose") == (False, True, False)
    # Thermoplastic starch called a synthetic polymer IS a hard misnaming
    assert udg.classify_part_b_prediction("thermoplastic_starch", "", "polyester") == (True, False, False)
    # Strict OOD families (honey_sugar, polyphenol, lignin, pharmaceutical_api, pyrolyzed_oil_salt)
    assert udg.classify_part_b_prediction("polyphenol", "", "cellulose") == (True, False, False)
    assert udg.classify_part_b_prediction("pyrolyzed_oil_salt", "", "mineral") == (True, False, False)


def test_r6_gauge_selects_exact_545_dev_only_queries_deterministically():
    if not (Path(os.environ.get("ARENA_CACHE", REPO_ROOT / "bench" / ".cache")) / "lib.npy").is_file():
        pytest.skip("ARENA_CACHE not prepared")
    import arena

    wn, x, m = arena.load()
    cells_1 = udg.select_part_a_cells(wn, x, m, cap_per_cell=10, seed=1)
    cells_2 = udg.select_part_a_cells(wn, x, m, cap_per_cell=10, seed=1)
    assert cells_1 == cells_2

    labs_used = {lab for (lab, _grp) in cells_1}
    assert labs_used.issubset(set(arena.DEV_LABS))
    assert len(labs_used) == len(arena.DEV_LABS)

    n_part_a = sum(len(v) for v in cells_1.values())
    with np.load(udg.DEFAULT_OOD_PATH, allow_pickle=False) as ex:
        n_part_b = int(ex["name"].size)
    assert n_part_a == 470
    assert n_part_b == 75
    assert n_part_a + n_part_b == 545


def test_r6_gauge_kimmel_carbonate_unexplained_peak_veto_regression(monkeypatch):
    """Targeted regression check on `kimmel_center` carbonate (note: full 3-seed gauge is `chưa đủ nhạy`)."""
    if not (Path(os.environ.get("ARENA_CACHE", REPO_ROOT / "bench" / ".cache")) / "lib.npy").is_file():
        pytest.skip("ARENA_CACHE not prepared")
    import arena

    wn, x, m = arena.load()
    cells = udg.select_part_a_cells(wn, x, m, cap_per_cell=10, seed=1)
    target_key = ("kimmel_center", "carbonate")
    assert target_key in cells
    idxs = cells[target_key]

    monkeypatch.delenv("SPECTRA_AXIOM_OFF", raising=False)
    udg._init_worker("factory", str(udg.DEFAULT_OOD_PATH))
    rows_on = udg._run_hidden_cell((0, target_key[0], target_key[1], idxs))
    wrong_on = sum(int(r["wrong"]) for r in rows_on)

    monkeypatch.setenv("SPECTRA_AXIOM_OFF", "r3_unexplained_peak_veto")
    udg._init_worker("factory", str(udg.DEFAULT_OOD_PATH))
    rows_off = udg._run_hidden_cell((0, target_key[0], target_key[1], idxs))
    wrong_off = sum(int(r["wrong"]) for r in rows_off)

    assert wrong_off > wrong_on, f"Expected OFF ({wrong_off}) > ON ({wrong_on})"
