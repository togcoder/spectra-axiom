"""The arena must not reward silence, one constant answer, or a composite name for a pure material."""
import sys
from pathlib import Path

import pytest

pd = pytest.importorskip("pandas")
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "bench"))
import arena  # noqa: E402


def test_selftest():
    arena.selftest()


@pytest.mark.parametrize("answer", [None, "olefin", "olefin+polyester"])
def test_gaming_never_reaches_a_stage(answer):
    true = ["olefin", "polyester", "pc", "OOD"] * 10
    d = pd.DataFrame(dict(true=true, pred=[answer] * 40, lab=list("abcd") * 10, conf=1.0, err="", ms=1.0, fine=None, said=None, cls="x"))
    assert arena.stage(arena.score(d)) == 0
