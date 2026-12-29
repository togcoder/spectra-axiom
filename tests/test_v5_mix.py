"""Unit tests for Spectra-Axiom v5 mixture unmixing engine (`spectra_axiom.v5_mix`)."""
from __future__ import annotations

from dataclasses import dataclass
import numpy as np
import pytest

from spectra_axiom.v5_mix import (
    _LIB_CACHE,
    _mask_aware_sg,
    _peak_prom,
    mix_v5,
)


@dataclass
class _MockLib:
    wn: np.ndarray
    spectra: np.ndarray
    group: np.ndarray
    key: int


def _gauss(wn: np.ndarray, center: float, amp: float, sigma: float) -> np.ndarray:
    return amp * np.exp(-0.5 * ((wn - center) / sigma) ** 2)


def _synth_spectrum(wn: np.ndarray, peaks: list[tuple[float, float, float]]) -> np.ndarray:
    y = np.zeros_like(wn, dtype=np.float64)
    for c, a, s in peaks:
        y += _gauss(wn, c, a, s)
    mx = np.nanmax(y)
    return y / mx if mx > 0 else y


# Physically grounded synthetic archetypes spanning textile AND non-textile groups
_POLYMER_PEAKS: dict[str, list[tuple[float, float, float]]] = {
    "polyester": [
        (1718.0, 1.00, 14.0),
        (1245.0, 0.92, 18.0),
        (1096.0, 0.78, 16.0),
        (1018.0, 0.45, 12.0),
        (872.0, 0.30, 10.0),
        (724.0, 0.85, 10.0),
        (1408.0, 0.32, 12.0),
        (2965.0, 0.20, 18.0),
    ],
    "cellulose": [
        (3335.0, 0.65, 110.0),
        (2900.0, 0.35, 35.0),
        (1640.0, 0.16, 28.0),
        (1428.0, 0.32, 15.0),
        (1370.0, 0.30, 14.0),
        (1316.0, 0.28, 14.0),
        (1160.0, 0.52, 18.0),
        (1108.0, 0.68, 20.0),
        (1055.0, 0.95, 22.0),
        (1030.0, 1.00, 22.0),
        (896.0, 0.22, 12.0),
    ],
    "polyamide": [
        (3300.0, 0.58, 42.0),
        (2932.0, 0.55, 22.0),
        (2858.0, 0.42, 20.0),
        (1638.0, 1.00, 16.0),
        (1540.0, 0.86, 18.0),
        (1464.0, 0.34, 14.0),
        (1372.0, 0.22, 12.0),
        (1272.0, 0.28, 14.0),
        (690.0, 0.36, 25.0),
    ],
    "pu": [
        (3325.0, 0.42, 48.0),
        (2940.0, 0.52, 24.0),
        (2860.0, 0.40, 22.0),
        (1730.0, 0.98, 16.0),
        (1704.0, 0.72, 14.0),
        (1598.0, 0.42, 12.0),
        (1532.0, 0.85, 16.0),
        (1414.0, 0.35, 12.0),
        (1224.0, 0.72, 18.0),
        (1105.0, 0.92, 24.0),
    ],
    "olefin": [
        (2918.0, 1.00, 16.0),
        (2850.0, 0.82, 15.0),
        (1468.0, 0.65, 11.0),
        (722.0, 0.55, 10.0),
    ],
    "ps": [
        (3060.0, 0.32, 14.0),
        (3026.0, 0.45, 14.0),
        (2924.0, 0.52, 18.0),
        (1601.0, 0.38, 10.0),
        (1493.0, 0.68, 11.0),
        (1452.0, 0.65, 12.0),
        (756.0, 0.82, 12.0),
        (698.0, 1.00, 12.0),
    ],
    "pan": [
        (2938.0, 0.52, 20.0),
        (2243.0, 0.95, 10.0),
        (1454.0, 0.78, 15.0),
        (1360.0, 0.25, 14.0),
        (1248.0, 0.24, 15.0),
        (1072.0, 0.30, 16.0),
    ],
    "protein": [
        (3285.0, 0.62, 85.0),
        (2960.0, 0.28, 30.0),
        (1648.0, 1.00, 22.0),
        (1522.0, 0.78, 22.0),
        (1448.0, 0.34, 18.0),
        (1235.0, 0.38, 22.0),
    ],
}


@pytest.fixture(scope="module")
def mock_lib() -> _MockLib:
    wn = np.arange(650.0, 3502.0, 6.0, dtype=np.float64)
    rng = np.random.default_rng(42)
    cols = []
    groups = []
    for g, peaks in _POLYMER_PEAKS.items():
        for _ in range(8):
            jittered = [
                (c + rng.uniform(-2.0, 2.0), max(0.05, a * rng.uniform(0.92, 1.08)), s * rng.uniform(0.94, 1.06))
                for c, a, s in peaks
            ]
            sp = _synth_spectrum(wn, jittered)
            sp = np.clip(sp + rng.normal(0.0, 0.004, size=wn.shape), 0.0, None)
            sp /= sp.max()
            cols.append(sp)
            groups.append(g)
    return _MockLib(
        wn=wn,
        spectra=np.column_stack(cols),
        group=np.array(groups, dtype=str),
        key=999001,
    )


def test_mask_aware_sg_preserves_nan_gaps():
    wn = np.arange(650.0, 2000.0, 6.0)
    y = _gauss(wn, 1200.0, 1.0, 30.0)
    y[80:95] = np.nan
    d1 = _mask_aware_sg(y, deriv=1, win=7, poly=2, trim=3)
    assert d1.shape == y.shape
    assert np.all(np.isnan(d1[80:95]))
    # Boundary trim around the NaN gap prevents edge spikes
    assert np.all(np.isnan(d1[77:80]))
    assert np.all(np.isnan(d1[95:98]))
    assert np.isfinite(d1[20:70]).all()


def test_peak_prom_rejects_monotonic_slope():
    wn = np.arange(2700.0, 3100.0, 6.0)
    slope = np.linspace(0.0, 1.0, len(wn))
    prom_slope = _peak_prom(wn, slope, 2836.0, 2862.0, flank=30.0)
    assert prom_slope is not None and prom_slope <= 0.01

    peak = _gauss(wn, 2850.0, 0.8, 12.0)
    prom_peak = _peak_prom(wn, peak, 2836.0, 2862.0, flank=30.0)
    assert prom_peak is not None and prom_peak > 0.5


@pytest.mark.parametrize("group", sorted(_POLYMER_PEAKS.keys()))
def test_pure_materials_named_alone_and_right(mock_lib: _MockLib, group: str):
    wn = mock_lib.wn
    y = _synth_spectrum(wn, _POLYMER_PEAKS[group])
    pred = mix_v5(wn, y, mock_lib)
    assert isinstance(pred, list)
    assert pred == [group], f"Expected pure [{group!r}], got {pred!r}"


@pytest.mark.parametrize("group", ["polyester", "cellulose", "polyamide", "olefin", "ps", "pan"])
def test_pure_robust_to_baseline_co2_and_dispersion_shift(mock_lib: _MockLib, group: str):
    wn = mock_lib.wn
    # Slight wavenumber shift (+4 cm^-1), linear baseline drift, and strong atmospheric CO2 artifact
    shifted_peaks = [(c + 4.0, a, s) for c, a, s in _POLYMER_PEAKS[group]]
    y = _synth_spectrum(wn, shifted_peaks)
    y = y + 0.12 * (wn - wn[0]) / (wn[-1] - wn[0]) + _gauss(wn, 2349.0, 0.9, 14.0)
    pred = mix_v5(wn, y, mock_lib)
    assert pred == [group], f"False split or wrong ID under shift+baseline+CO2 for {group}: {pred}"


@pytest.mark.parametrize(
    "g1,g2,w1,w2",
    [
        ("polyester", "cellulose", 0.60, 0.40),
        ("polyamide", "pu", 0.58, 0.42),
        ("olefin", "ps", 0.55, 0.45),
        ("polyester", "pan", 0.60, 0.40),
        ("cellulose", "pan", 0.58, 0.42),
    ],
)
def test_binary_mixtures_recovered_across_textile_and_nontextile(
    mock_lib: _MockLib, g1: str, g2: str, w1: float, w2: float
):
    wn = mock_lib.wn
    y1 = _synth_spectrum(wn, _POLYMER_PEAKS[g1])
    y2 = _synth_spectrum(wn, _POLYMER_PEAKS[g2])
    y = w1 * y1 + w2 * y2
    pred = mix_v5(wn, y, mock_lib)
    assert isinstance(pred, list)
    assert len(pred) == 2 and len(set(pred)) == 2
    assert set(pred) == {g1, g2}, f"Expected {{{g1}, {g2}}}, got {pred}"


def test_mct_truncated_window_and_reversed_grid(mock_lib: _MockLib):
    # MCT detector window (1254-3500 cm^-1) with descending wavenumber axis
    wn_mct = np.arange(3500.0, 1252.0, -4.0, dtype=np.float64)
    y_pure = _synth_spectrum(wn_mct, _POLYMER_PEAKS["polyester"])
    assert mix_v5(wn_mct, y_pure, mock_lib) == ["polyester"]

    y_blend = 0.60 * _synth_spectrum(wn_mct, _POLYMER_PEAKS["polyamide"]) + 0.40 * _synth_spectrum(
        wn_mct, _POLYMER_PEAKS["pu"]
    )
    pred = mix_v5(wn_mct, y_blend, mock_lib)
    assert set(pred) == {"polyamide", "pu"}


def test_edge_cases_and_cache_isolation(mock_lib: _MockLib):
    wn = mock_lib.wn
    # All NaN or flat spectrum should return [] cleanly without raising
    assert mix_v5(wn, np.full_like(wn, np.nan), mock_lib) == []
    assert mix_v5(wn, np.zeros_like(wn), mock_lib) == []
    assert mix_v5(wn, np.ones_like(wn) * 0.5, mock_lib) == []

    # Empty library
    empty_lib = _MockLib(
        wn=wn,
        spectra=np.empty((len(wn), 0)),
        group=np.array([], dtype=str),
        key=999002,
    )
    assert mix_v5(wn, _synth_spectrum(wn, _POLYMER_PEAKS["olefin"]), empty_lib) == []

    # Cache stores separate entries by lib.key
    assert 999001 in _LIB_CACHE
    assert 999002 in _LIB_CACHE
