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
