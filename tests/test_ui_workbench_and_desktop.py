"""Tests for Spectra-Axiom v1.2 Industrial Workbench UI, cross-platform APIs, and Tauri v2 wrapper."""

from __future__ import annotations

import base64
import json
from pathlib import Path
import re
import threading
import urllib.error
import urllib.request

import pytest

from spectra_axiom.gui_app import HTML_PAGE, _open_app_window, create_server
from spectra_axiom.i18n import SUPPORTED_LANGUAGES


def _post_json(url: str, payload: dict) -> tuple[int, dict]:
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=data,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            return resp.status, json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as err:
        return err.code, json.loads(err.read().decode("utf-8"))


def _get_json(url: str) -> tuple[int, dict]:
    with urllib.request.urlopen(url, timeout=15) as resp:
        return resp.status, json.loads(resp.read().decode("utf-8"))


def test_modular_ui_assets_air_gapped_and_complete() -> None:
    repo_root = Path(__file__).resolve().parent.parent
    ui_dir = repo_root / "src" / "spectra_axiom" / "ui"
    for fname in ("index.html", "styles.css", "i18n.js", "chart_engine.js", "app.js"):
        fpath = ui_dir / fname
        assert fpath.is_file(), f"Missing UI asset {fname}"
        txt = fpath.read_text(encoding="utf-8")
        # Strict zero-external-URL invariant across all modular UI assets
        urls = re.findall(r"https?://[^\s'\"<>\\)]+", txt)
        assert not urls, f"Unexpected external URL in {fname}: {urls}"

    assert "class InteractiveSpectrumChart" in HTML_PAGE
    assert 'data-theme="light"' in HTML_PAGE
    assert '[data-theme="dark"]' in HTML_PAGE
    assert 'setLens(\'qc\')' in HTML_PAGE
    assert 'setLens(\'rd\')' in HTML_PAGE
    assert "function escHtml" in HTML_PAGE
    assert "function csvCell" in HTML_PAGE
    assert "const GUI_I18N =" in HTML_PAGE
    for lang in SUPPORTED_LANGUAGES:
        assert f"{lang}:" in HTML_PAGE or f'"{lang}"' in HTML_PAGE


def test_workbench_directory_browser_and_lab_pack_and_physics_plots(tmp_path: Path) -> None:
    sub = tmp_path / "Lot_2026"
    sub.mkdir()
    (sub / "sample1.0").write_bytes(b"dummy")
    outside = tmp_path.parent

    srv = create_server(port=0, allowed_root=tmp_path)
    port = srv.server_address[1]
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    try:
        # 1. GET /api/v1/lab_pack
        code, lp = _get_json(f"http://127.0.0.1:{port}/api/v1/lab_pack")
        assert code == 200
        assert lp["total_archetypes"] >= 50

        # 2. POST /api/list_dir inside allowed_root
        code, listing = _post_json(f"http://127.0.0.1:{port}/api/list_dir", {"path": str(tmp_path)})
        assert code == 200
        assert Path(listing["current"]).resolve() == tmp_path.resolve()
        assert listing["parent"] is None  # Clamped at allowed_root
        assert len(listing["directories"]) == 1
        assert listing["directories"][0]["name"] == "Lot_2026"
        assert listing["directories"][0]["spectra_count"] == 1

        # 3. POST /api/list_dir escape outside allowed_root -> 403
        code_esc, _ = _post_json(f"http://127.0.0.1:{port}/api/list_dir", {"path": str(outside)})
        assert code_esc == 403

        # 4. POST /api/v1/optical_invert includes downsampled plot curves for interactive canvas
        jcamp = (
            "##TITLE=Quartz_Test\n##JCAMP-DX=5.01\n##YUNITS=ABSORBANCE\n"
            "##FIRSTX=400.0\n##LASTX=4000.0\n##XFACTOR=1.0\n##YFACTOR=1.0\n##XYDATA=(X++(Y..Y))\n"
            + "\n".join(f"{400 + i*20}.0 {0.02 + (0.6 if 1040 <= 400 + i*20 <= 1120 else 0.0):.4f}" for i in range(181))
            + "\n##END=\n"
        )
        code_opt, opt = _post_json(
            f"http://127.0.0.1:{port}/api/v1/optical_invert",
            {
                "filename": "quartz.jdx",
                "content_b64": base64.b64encode(jcamp.encode("ascii")).decode("ascii"),
                "crystal": "diamond",
            },
        )
        assert code_opt == 200
        assert "optical_constants" in opt
        assert "plot" in opt
        assert len(opt["plot"]["wn"]) > 30
        assert len(opt["plot"]["k"]) == len(opt["plot"]["wn"])
        assert len(opt["plot"]["loss_fn"]) == len(opt["plot"]["wn"])

        # 5. POST /api/v1/hyperspectral_demo includes pixel inspection grids
        code_fpa, fpa = _post_json(f"http://127.0.0.1:{port}/api/v1/hyperspectral_demo", {"side": 16})
        assert code_fpa == 200
        assert len(fpa["dominant_grid"]) == 16
        assert len(fpa["r2_grid"]) == 16
        assert len(fpa["fraction_grid"]) == 16
        assert len(fpa["anomaly_grid"]) == 16
    finally:
        srv.shutdown()
        srv.server_close()


def test_cross_platform_launcher_headless_linux_safe(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("spectra_axiom.gui_app.sys.platform", "linux")
    monkeypatch.delenv("DISPLAY", raising=False)
    monkeypatch.delenv("WAYLAND_DISPLAY", raising=False)
    monkeypatch.delenv("SPECTRA_AXIOM_NO_BROWSER", raising=False)
    # Should cleanly no-op without calling webbrowser.open on headless SSH Linux
    called = []
    monkeypatch.setattr("spectra_axiom.gui_app.webbrowser.open", lambda u: called.append(u))
    _open_app_window("http://127.0.0.1:8765/")
    assert called == []


def test_tauri_v2_desktop_scaffold_integrity() -> None:
    repo_root = Path(__file__).resolve().parent.parent
    tauri_dir = repo_root / "desktop" / "src-tauri"
    conf = json.loads((tauri_dir / "tauri.conf.json").read_text(encoding="utf-8"))
    assert conf["productName"] == "Spectra-Axiom"
    assert conf["app"]["withGlobalTauri"] is True
    assert set(conf["bundle"]["targets"]) >= {"nsis", "msi", "appimage", "deb"}

    cap = json.loads((tauri_dir / "capabilities" / "default.json").read_text(encoding="utf-8"))
    assert "http://127.0.0.1:*/*" in cap["remote"]["urls"]
    assert "dialog:default" in cap["permissions"]

    for icon_rel in conf["bundle"]["icon"]:
        assert (tauri_dir / icon_rel).is_file(), f"Missing Tauri icon: {icon_rel}"
    assert (repo_root / "desktop" / "ui" / "index.html").is_file()
    assert (repo_root / "desktop" / "launch-linux.sh").is_file()
