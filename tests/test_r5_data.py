"""Unit tests for Round 5 Step 3 modular toggleable commercial data sources (`r5_data/*.npz`)."""
from __future__ import annotations

from pathlib import Path
import numpy as np

from spectra_axiom import library as L
from spectra_axiom.v5_identify import _vectorized_lib_physics_mask


FORBIDDEN_LABS = (
    "adamopoulou", "carvalho", "hpu", "microplastix", "nrel", "pslc", "rruff",
    "sukumaran", "swgdrug", "granek", "primpke", "davidson", "kozloski",
    "flopp", "moore", "kimmel", "gicquel",
)


def test_r5_data_gh_fastex_kcl_active_and_toggleable(monkeypatch) -> None:
    """gh.fastex_kcl adds 12 verified Nylon ATR-FTIR spectra, preserves 510/43 parity, and toggles cleanly OFF."""
    monkeypatch.setenv("SPECTRA_AXIOM_OFF", "user_references")
    L.reset()
    try:
        lib_on = L.get_active_library()
        assert lib_on is not None
        assert lib_on.spectra.shape == (600, 510)
        sids_on = set(lib_on.source_id.tolist())
        assert len(sids_on) == 43
        assert "gh.fastex_kcl" in sids_on
        assert int(np.sum(lib_on.source_id == "gh.fastex_kcl")) == 12
        assert "zen.11393021" not in sids_on
        # All gh.fastex_kcl rows are polyamide and pass vibrational physics mask
        mask_f = lib_on.source_id == "gh.fastex_kcl"
        assert set(lib_on.group[mask_f].tolist()) == {"polyamide"}
        xf = np.asarray(lib_on.spectra[:, mask_f], dtype=np.float64)
        pm = _vectorized_lib_physics_mask(lib_on.wn.astype(np.float64), np.nan_to_num(xf, nan=0.0), np.isfinite(xf), lib_on.group[mask_f])
        assert bool(np.all(pm))
        # Zero forbidden lab tokens
        joined = " ".join(str(s).lower() for s in sids_on)
        for lab in FORBIDDEN_LABS:
            assert lab not in joined

        # Toggle ONLY gh.fastex_kcl OFF -> restores zen.11393021 while keeping exact 510/43 parity
        monkeypatch.setenv("SPECTRA_AXIOM_OFF", "r5_data_gh_fastex_kcl,user_references")
        L.reset()
        lib_off = L.get_active_library()
        assert lib_off is not None
        assert lib_off.spectra.shape == (600, 510)
        sids_off = set(lib_off.source_id.tolist())
        assert len(sids_off) == 43
        assert "gh.fastex_kcl" not in sids_off
        assert "zen.11393021" in sids_off
        assert lib_off.key != lib_on.key
    finally:
        L.reset()


def test_r5_data_zen_24319081_active_and_toggleable(monkeypatch) -> None:
    """zen.24319081 adds 2 verified bentonite silicate spectra, preserves 510/43 parity, and toggles independently."""
    monkeypatch.setenv("SPECTRA_AXIOM_OFF", "user_references")
    L.reset()
    try:
        lib_on = L.get_active_library()
        assert lib_on is not None
        assert lib_on.spectra.shape == (600, 510)
        sids_on = set(lib_on.source_id.tolist())
        assert len(sids_on) == 43
        assert "zen.24319081" in sids_on
        assert "gh.fastex_kcl" in sids_on
        assert int(np.sum(lib_on.source_id == "zen.24319081")) == 2
        assert "zen.25221613" not in sids_on
        mask_z = lib_on.source_id == "zen.24319081"
        assert set(lib_on.group[mask_z].tolist()) == {"silicate"}
        xz = np.asarray(lib_on.spectra[:, mask_z], dtype=np.float64)
        pm = _vectorized_lib_physics_mask(lib_on.wn.astype(np.float64), np.nan_to_num(xz, nan=0.0), np.isfinite(xz), lib_on.group[mask_z])
        assert bool(np.all(pm))

        # Toggle ONLY zen.24319081 OFF -> keeps gh.fastex_kcl ON and restores zen.25221613
        monkeypatch.setenv("SPECTRA_AXIOM_OFF", "r5_data_zen_24319081,user_references")
        L.reset()
        lib_off = L.get_active_library()
        assert lib_off is not None
        assert lib_off.spectra.shape == (600, 510)
        sids_off = set(lib_off.source_id.tolist())
        assert len(sids_off) == 43
        assert "zen.24319081" not in sids_off
        assert "gh.fastex_kcl" in sids_off
        assert "zen.25221613" in sids_off
        assert lib_off.key != lib_on.key

        # Master r5_data OFF -> disables both overlays and restores exact R5 coreset
        monkeypatch.setenv("SPECTRA_AXIOM_OFF", "r5_data,user_references")
        L.reset()
        lib_master_off = L.get_active_library()
        assert lib_master_off is not None
        assert lib_master_off.spectra.shape == (600, 510)
        sids_m = set(lib_master_off.source_id.tolist())
        assert len(sids_m) == 43
        assert "gh.fastex_kcl" not in sids_m and "zen.24319081" not in sids_m
        assert "zen.11393021" in sids_m and "zen.25221613" in sids_m
    finally:
        L.reset()
