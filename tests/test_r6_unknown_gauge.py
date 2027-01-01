"""Round 6 Step 1 tests for `bench/unknown_dev_gauge.py` and `bench/unknown_dev_extra_ood.npz`."""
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


def test_r6_extra_ood_archive_schema_and_non_overlap():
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

        assert wn.shape == (600,)
        assert np.allclose(wn, unk["wn"])
        assert spec.ndim == 2 and spec.shape[0] == 600 and spec.shape[1] >= 70
        assert len(names) == spec.shape[1] == len(sources) == len(families)
        assert len(set(sources.tolist())) >= 8
        assert set(sources.tolist()).isdisjoint(set(unk["source"].tolist()))
        assert set(sources.tolist()).isdisjoint(set(ship["source_id"].tolist()))

        for s in list(sources) + list(names):
            low = str(s).lower()
            for tok in FORBIDDEN_TOKENS:
                assert tok not in low, f"Forbidden token {tok!r} in {s!r}"

        # Strict non-overlap against unknowns.npz and shippable_library.npz
        assert _max_pearson_core(wn, spec, unk["spectra"]) < 0.992
        assert _max_pearson_core(wn, spec, ship["spectra"]) < 0.992


def test_r6_gauge_selects_at_least_500_dev_only_queries_deterministically():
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
    assert n_part_a + n_part_b >= 500


def test_r6_gauge_detects_missing_unexplained_peak_veto_on_factory(monkeypatch):
    """Disabling `r3_unexplained_peak_veto` must strictly worsen hidden-group rejection on the gauge."""
    if not (Path(os.environ.get("ARENA_CACHE", REPO_ROOT / "bench" / ".cache")) / "lib.npy").is_file():
        pytest.skip("ARENA_CACHE not prepared")
    import arena

    wn, x, m = arena.load()
    cells = udg.select_part_a_cells(wn, x, m, cap_per_cell=10, seed=1)
    # Run the targeted kimmel_center carbonate cell where r3_unexplained_peak_veto fires cleanly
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
