"""Round 2 Target 1 tests: swappable reference library, v5 wiring, offline missing-library resilience, JSON evidence contract & SPECTRA_AXIOM_OFF."""
from __future__ import annotations

import json
from pathlib import Path
import threading
import time
import urllib.request

import numpy as np
import pytest

from spectra_axiom import library as libmod
from spectra_axiom.agent_protocol import build_agent_envelope
from spectra_axiom.cli import main as cli_main, make_synthetic_spectrum
from spectra_axiom.gui_app import create_server
from spectra_axiom.opus_io import condition_spectrum
from spectra_axiom.unmix import analyze_spectrum_full


@pytest.fixture(autouse=True)
def _reset_library_state(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.delenv("SPECTRA_AXIOM_LIBRARY_PATH", raising=False)
    monkeypatch.delenv("SPECTRA_AXIOM_OFF", raising=False)
    monkeypatch.delenv("SPECTRA_AXIOM_PROMOTE_MIX", raising=False)
    libmod.reset()
    yield
    libmod.reset()


def test_shipped_commercial_library_loads_fast_and_documents_all_sources() -> None:
    t0 = time.perf_counter()
    lib = libmod.get_active_library()
    dt = time.perf_counter() - t0
    assert lib is not None
    assert dt < 1.0
    assert lib.wn.shape == (600,)
    assert lib.spectra.shape[0] == 600
    assert lib.spectra.shape[1] == lib.group.size == 510
    assert libmod.is_explicit_override() is False

    st = libmod.library_status()
    assert st["available"] is True
    assert st["missing"] is False
    assert st["mode"] == "shipped_commercial"
    assert st["n_spectra"] == 510
    assert st["n_groups"] >= 16
    assert "CC-BY-4.0" in st["licence"]

    docs_path = Path(__file__).resolve().parent.parent / "docs" / "LIBRARY.md"
    assert docs_path.is_file()
    docs_text = docs_path.read_text(encoding="utf-8")
    for src_id in st["sources"]:
        assert src_id in docs_text, f"Shipped source {src_id} missing from docs/LIBRARY.md"
    assert "510" in docs_text


def test_library_use_swaps_and_guards_reused_key_cache() -> None:
    from spectra_axiom import v5_identify

    base_lib = libmod.get_active_library()
    assert base_lib is not None

    lib_a = libmod.ReferenceLibrary(
        wn=base_lib.wn.copy(),
        spectra=base_lib.spectra[:, :60].copy(),
        group=base_lib.group[:60].copy(),
        material_class=base_lib.material_class[:60].copy(),
        key=0,
        origin="test_a",
    )
    lib_b = libmod.ReferenceLibrary(
        wn=base_lib.wn.copy(),
        spectra=base_lib.spectra[:, 60:140].copy(),
        group=base_lib.group[60:140].copy(),
        material_class=base_lib.material_class[60:140].copy(),
        key=0,
        origin="test_b",
    )

    libmod.use(lib_a)
    assert libmod.is_explicit_override() is True
    assert libmod.get_active_library() is lib_a
    _ = v5_identify._get_cache(lib_a)
    assert 0 in v5_identify._LIB_CACHE
    assert v5_identify._LIB_CACHE[0]["BC"].shape[1] <= 60

    # Swapping a different matrix with the SAME key=0 must evict the stale cache entry
    libmod.use(lib_b)
    assert 0 not in v5_identify._LIB_CACHE
    assert libmod.get_active_library() is lib_b

    libmod.reset()
    assert libmod.is_explicit_override() is False


def test_missing_library_offline_startup_cli_and_gui(monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    missing_p = tmp_path / "does_not_exist.npz"
    monkeypatch.setenv("SPECTRA_AXIOM_LIBRARY_PATH", str(missing_p))
    libmod.reset()

    assert libmod.get_active_library() is None
    st = libmod.library_status()
    assert st["available"] is False
    assert st["missing"] is True
    assert "missing" in st["message"].lower()

    # CLI --library-status works cleanly offline
    rc_st = cli_main(["--library-status", "--json"])
    assert rc_st == 0
    out_st = json.loads(capsys.readouterr().out)
    assert out_st["available"] is False and out_st["missing"] is True

    # Write a synthetic polystyrene CSV and analyze via CLI --json with missing library
    wn, y = make_synthetic_spectrum(
        peaks=[(3026, 0.25, 22), (2922, 0.35, 24), (1601, 0.28, 16), (1493, 0.50, 16), (1452, 0.45, 18), (756, 0.60, 18), (698, 1.00, 16)],
        wn_min=500.0,
        seed=7,
    )
    csv_file = tmp_path / "ps_sample.csv"
    csv_file.write_text("\n".join(f"{w:.2f},{v:.6f}" for w, v in zip(wn, y)), encoding="utf-8")

    rc_an = cli_main([str(csv_file), "--json"])
    assert rc_an == 0
    out_an = json.loads(capsys.readouterr().out)
    assert out_an["library_status"]["missing"] is True
    assert "name" in out_an
    assert isinstance(out_an["evidence_bands"], list) and len(out_an["evidence_bands"]) == 3
    assert out_an["closest_rival"] is not None
    assert out_an["separating_band"] is not None

    # GUI / REST server starts cleanly offline and reports missing library
    srv = create_server(port=0)
    port = srv.server_address[1]
    th = threading.Thread(target=srv.serve_forever, daemon=True)
    th.start()
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/v1/health", timeout=5) as resp:
            health = json.loads(resp.read().decode("utf-8"))
        assert health["status"] == "ok"
        assert health["library_status"]["missing"] is True

        with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/v1/library_status", timeout=5) as resp:
            lst = json.loads(resp.read().decode("utf-8"))
        assert lst["missing"] is True
    finally:
        srv.shutdown()
        srv.server_close()


def test_json_report_evidence_bands_rival_and_separating_band(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    # Pull a real audited polystyrene spectrum from the bundled library to test exact v5_identify path
    lib = libmod.get_active_library()
    assert lib is not None
    ps_idx = int(np.flatnonzero(lib.group == "styrenic")[0])
    wn = lib.wn.astype(np.float64)
    y = lib.spectra[:, ps_idx].astype(np.float64)

    csv_file = tmp_path / "ps_real.csv"
    csv_file.write_text("\n".join(f"{w:.2f},{v:.6f}" for w, v in zip(wn, y)), encoding="utf-8")

    rc = cli_main([str(csv_file), "--json"])
    assert rc == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["name"] == "styrenic"
    assert len(payload["evidence_bands"]) == 3
    for band in payload["evidence_bands"]:
        assert "wavenumber_cm1" in band and "assignment" in band and "query_intensity" in band
    assert payload["closest_rival"] is not None
    assert payload["closest_rival"]["name"] != "styrenic"
    assert payload["separating_band"] is not None
    assert "wavenumber_cm1" in payload["separating_band"]
    assert "description" in payload["separating_band"]

    # Also verify agent_protocol envelope mirrors the exact contract
    spec = condition_spectrum(wn, y, modality="auto")
    l1, dec = analyze_spectrum_full(spec)
    env = build_agent_envelope(spec, l1, dec, sample_name="ps_real.csv")
    assert env["name"] == "styrenic"
    assert len(env["evidence_bands"]) == 3
    assert env["closest_rival"] is not None
    assert env["separating_band"] is not None
    assert env["library_status"]["available"] is True


def test_spectra_axiom_off_flags_and_optional_library_confirmation(monkeypatch: pytest.MonkeyPatch) -> None:
    lib = libmod.get_active_library()
    assert lib is not None
    ps_idx = int(np.flatnonzero(lib.group == "styrenic")[0])
    spec = condition_spectrum(lib.wn.astype(np.float64), lib.spectra[:, ps_idx].astype(np.float64), modality="auto")

    monkeypatch.setenv("SPECTRA_AXIOM_OFF", "v5_identify")
    _, dec_off = analyze_spectrum_full(spec)
    assert dec_off.expert_protocol is not None
    assert dec_off.expert_protocol.engine_source == "v4_physics"

    monkeypatch.setenv("SPECTRA_AXIOM_OFF", "v5_mix")
    _, dec_nomix = analyze_spectrum_full(spec)
    assert dec_nomix.expert_protocol is not None
    assert dec_nomix.expert_protocol.mixture_components == []

    monkeypatch.setenv("SPECTRA_AXIOM_OFF", "shipped_library")
    libmod.reset()
    assert libmod.get_active_library() is None
    assert libmod.library_status()["mode"] == "disabled"

    # Optional downloads require explicit confirmation and never touch the network without confirm=True
    opts = libmod.list_optional_libraries()
    assert any(o["id"] == "openspecy_nobaseline" for o in opts)
    res = libmod.download_optional_library("openspecy_nobaseline", confirm=False)
    assert res["downloaded"] is False
    assert res["requires_confirmation"] is True


def test_fast_dsp_numerical_parity_against_scipy() -> None:
    """Verify pure-NumPy _fast_dsp primitives match SciPy to machine/solver precision."""
    from scipy.ndimage import median_filter as sp_median_filter
    from scipy.optimize import nnls as sp_nnls
    from scipy.signal import find_peaks as sp_find_peaks
    from scipy.signal import hilbert as sp_hilbert
    from scipy.signal import peak_widths as sp_peak_widths
    from scipy.signal import savgol_filter as sp_savgol_filter
    from scipy.sparse import diags as sp_diags
    from scipy.sparse.linalg import spsolve as sp_spsolve

    from spectra_axiom._fast_dsp import (
        find_peaks,
        hilbert,
        median_filter_1d,
        nnls,
        peak_widths,
        savgol_filter,
        solve_pentadiagonal_d2,
    )

    rng = np.random.default_rng(42)
    x = np.linspace(400.0, 4000.0, 600)
    y = (
        0.9 * np.exp(-0.5 * ((x - 1730.0) / 22.0) ** 2)
        + 0.65 * np.exp(-0.5 * ((x - 1245.0) / 30.0) ** 2)
        + 0.45 * np.exp(-0.5 * ((x - 2920.0) / 35.0) ** 2)
        + 0.015 * rng.normal(size=x.size)
    )

    # Savitzky-Golay (deriv 0, 1, 2)
    for deriv in (0, 1, 2):
        a = savgol_filter(y, 11, 3, deriv=deriv)
        b = sp_savgol_filter(y, 11, 3, deriv=deriv)
        assert np.max(np.abs(a - b)) < 1e-11

    # Hilbert transform
    assert np.max(np.abs(hilbert(y) - sp_hilbert(y))) < 1e-12

    # find_peaks (height, prominence, distance, width) + peak_widths
    p1, pr1 = find_peaks(y, height=0.1, prominence=0.05, distance=5, width=2.0)
    p2, pr2 = sp_find_peaks(y, height=0.1, prominence=0.05, distance=5, width=2.0)
    assert np.array_equal(p1, p2)
    assert np.max(np.abs(pr1["prominences"] - pr2["prominences"])) < 1e-12
    w1 = peak_widths(y, p1, rel_height=0.5)
    w2 = sp_peak_widths(y, p2, rel_height=0.5)
    assert np.max(np.abs(w1[0] - w2[0])) < 1e-12

    # NNLS
    A = rng.uniform(0.0, 1.0, size=(120, 8))
    b_vec = A @ np.array([0.5, 0.0, 1.2, 0.0, 0.3, 0.0, 0.8, 0.1]) + 0.02 * rng.normal(size=120)
    c1, r1 = nnls(A, b_vec)
    c2, r2 = sp_nnls(A, b_vec)
    assert np.max(np.abs(c1 - c2)) < 1e-10
    assert abs(r1 - r2) < 1e-10

    # 1D median filter
    assert np.max(np.abs(median_filter_1d(y, size=7) - sp_median_filter(y, size=7, mode="nearest"))) < 1e-15

    # Pentadiagonal arPLS linear solver (W + lam * D2^T D2) z = W y
    w = rng.uniform(0.1, 1.0, size=200)
    rhs = w * y[:200]
    lam = 1e5
    z1 = solve_pentadiagonal_d2(w, y[:200], lam)
    D2 = sp_diags([1.0, -2.0, 1.0], [0, 1, 2], shape=(198, 200), format="csc")
    z2 = sp_spsolve(sp_diags(w, 0, format="csc") + lam * (D2.T @ D2), rhs)
    assert np.max(np.abs(z1 - z2)) < 1e-8


def test_lazy_init_preserves_all_exports_without_eager_scipy() -> None:
    """Importing top-level `spectra_axiom` must not load SciPy, while every __all__ symbol resolves."""
    import subprocess
    import sys

    probe = subprocess.run(
        [
            sys.executable,
            "-c",
            "import sys, spectra_axiom; "
            "sc = [k for k in sys.modules if k.startswith('scipy')]; "
            "assert sc == [], f'SciPy loaded eagerly: {sc[:5]}'; "
            "assert spectra_axiom.__version__ == '4.2.0'; "
            "assert len(spectra_axiom.__all__) >= 150; "
            "print('OK')",
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    assert "OK" in probe.stdout

    import spectra_axiom

    for sym in spectra_axiom.__all__:
        assert hasattr(spectra_axiom, sym), f"Missing lazy export: {sym}"


def test_physical_blend_promotion_gate_and_toggle(monkeypatch: pytest.MonkeyPatch) -> None:
    """Verify 4-criterion physical blend gate blocks false promotions and honors SPECTRA_AXIOM_OFF=mix_promote."""
    from spectra_axiom import v5_bridge

    lib = libmod.get_active_library()
    assert lib is not None
    # Pure polystyrene from library has low unexplained_d1_energy -> must NOT promote a blend
    ps_idx = int(np.flatnonzero(lib.group == "styrenic")[0])
    res_pure = v5_bridge.run_v5_engines(lib.wn.astype(np.float64), lib.spectra[:, ps_idx].astype(np.float64), lib)
    assert res_pure.name == "styrenic"
    assert res_pure.blend_promoted is False
    assert res_pure.unexplained_d1_energy is not None and res_pure.unexplained_d1_energy < 0.28

    # Negative rival margin must block blend promotion even when unexplained_d1_energy is high
    cache = v5_bridge._id_get_cache(lib)
    q = v5_bridge._id_prepare_query(lib.wn.astype(np.float64), lib.spectra[:, ps_idx].astype(np.float64), cache)
    promo_neg, _, _ = v5_bridge._compute_blend_promotion_physics(
        lib.wn.astype(np.float64),
        lib.spectra[:, ps_idx].astype(np.float64),
        lib,
        "styrenic",
        "polyester",
        cache,
        q,
        unexplained_energy=0.35,
        rival_margin=-0.05,
    )
    assert promo_neg is False

    # Secondary functional-group violation (e.g., pan without C≡N on pure PS) must block blend promotion
    promo_pen, _, _ = v5_bridge._compute_blend_promotion_physics(
        lib.wn.astype(np.float64),
        lib.spectra[:, ps_idx].astype(np.float64),
        lib,
        "styrenic",
        "pan",
        cache,
        q,
        unexplained_energy=0.35,
        rival_margin=0.10,
    )
    assert promo_pen is False

    # SPECTRA_AXIOM_OFF=mix_promote disables blend promotion cleanly
    monkeypatch.setenv("SPECTRA_AXIOM_OFF", "mix_promote")
    assert v5_bridge.is_feature_off("mix_promote") is True
