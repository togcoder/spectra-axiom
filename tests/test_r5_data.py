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
