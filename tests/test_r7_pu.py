"""Round 7: a polymer without the 1530 cm-1 amide II band is never named polyurethane."""
from __future__ import annotations

from pathlib import Path
import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from spectra_axiom import library as lib_mod  # noqa: E402
from spectra_axiom import v5_identify as v5m  # noqa: E402

# Hydroxy-methacrylate adhesive: O-H 3430, C-H 2950, C=O 1720, C=C 1637, CH 1452, ester C-O 1296/1254/1160, C-O 1075.
ADHESIVE = [(3430, .25, 90), (2950, .35, 25), (1720, 1, 12), (1637, .25, 8), (1452, .3, 12),
            (1296, .45, 12), (1254, .4, 10), (1160, .8, 16), (1075, .3, 12)]


def _reason(peaks):
    lib_mod.reset()
    lib = lib_mod.get_active_library()
    wn = lib.wn.astype(float)
    y = sum(a * np.exp(-0.5 * ((wn - c) / s) ** 2) for c, a, s in peaks)
    return v5m._check_group_physics("pu", v5m._prepare_query(wn, y, v5m._get_cache(lib)))


def test_pu_needs_amide2(monkeypatch):
    monkeypatch.delenv("SPECTRA_AXIOM_OFF", raising=False)
    assert _reason(ADHESIVE) == (False, "pu_no_amide2")
    assert _reason(ADHESIVE + [(1530, .5, 14)])[0]
    monkeypatch.setenv("SPECTRA_AXIOM_OFF", "r7_pu_needs_amide2")
    assert _reason(ADHESIVE)[0]   # the old behaviour this rule closes
