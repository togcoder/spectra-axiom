"""Unified v4.2.0 Verification Suite: Code-Review Fixes #1-#5 + Arena Champions T28_C3 & T26_A2."""

from __future__ import annotations

import json
import re
import threading
import urllib.error
import urllib.request
from pathlib import Path

import numpy as np
from scipy.signal import hilbert

import spectra_axiom
from spectra_axiom.agent_protocol import ENGINE_VERSION
from spectra_axiom.denovo_physics import infer_denovo_structure
from spectra_axiom.frontier_physics import recover_piecewise_kk_km_non_atr
from spectra_axiom.gui_app import create_server
from spectra_axiom.opus_io import condition_spectrum
from spectra_axiom.spectroscopic_ontology import build_spectroscopic_ontology
from spectra_axiom.unmix import analyze_spectrum_full


REPO_ROOT = Path(__file__).resolve().parent.parent


def _http_json(url: str, *, method: str = "GET", payload: dict | None = None, token: str | None = None) -> tuple[int, dict, dict]:
    headers: dict[str, str] = {}
    data: bytes | None = None
    if payload is not None:
        data = json.dumps(payload).encode("utf-8")
        headers["Content-Type"] = "application/json"
    if token is not None:
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            return resp.status, json.loads(resp.read().decode("utf-8")), dict(resp.headers.items())
    except urllib.error.HTTPError as err:
        raw = err.read().decode("utf-8", errors="replace")
        try:
            body = json.loads(raw)
        except Exception:
            body = {"raw": raw}
        return err.code, body, dict(err.headers.items())


# -----------------------------------------------------------------------------
# Fix #1-#5: Unified v4.2.0 Version, CI Sidecar, CSP, Rust Drain, Auth & Chart
# -----------------------------------------------------------------------------

def test_fix1_unified_version_420_and_69_archetypes_parity() -> None:
    assert spectra_axiom.__version__ == "4.2.0"
    assert ENGINE_VERSION == "4.2.0"
    ont = build_spectroscopic_ontology()
    assert len(ont) == 69
    assert len({a.family_id for a in ont}) == 43

    pyproject = (REPO_ROOT / "pyproject.toml").read_text(encoding="utf-8")
    assert 'version = "4.2.0"' in pyproject
    assert '"ui/*"' in pyproject

    tauri_conf = json.loads((REPO_ROOT / "desktop" / "src-tauri" / "tauri.conf.json").read_text(encoding="utf-8"))
    assert tauri_conf["version"] == "4.2.0"
    assert "4.2.0" in tauri_conf["app"]["windows"][0]["title"]
    assert "backend/*" in tauri_conf["bundle"].get("resources", [])

    cargo_toml = (REPO_ROOT / "desktop" / "src-tauri" / "Cargo.toml").read_text(encoding="utf-8")
    assert 'version = "4.2.0"' in cargo_toml

    ui_html = (REPO_ROOT / "src" / "spectra_axiom" / "ui" / "index.html").read_text(encoding="utf-8")
    assert "v4.2.0" in ui_html
    assert "precisionProfileSelect" in ui_html
    assert 'value="drifts"' in ui_html


def test_fix2_fix4_ci_sidecar_staging_and_rust_continuous_stdout_drain() -> None:
    wf = (REPO_ROOT / ".github" / "workflows" / "build-win11-portable.yml").read_text(encoding="utf-8")
    assert "src/spectra_axiom/ui;spectra_axiom/ui" in wf
    assert "spectra-axiom-backend" in wf
    assert "needs: [build-linux-wasm, build-win11-exe]" in wf
    assert "desktop/src-tauri/backend" in wf

    lib_rs = (REPO_ROOT / "desktop" / "src-tauri" / "src" / "lib.rs").read_text(encoding="utf-8")
    assert "let mut ready_sent = false;" in lib_rs
    assert "if !ready_sent {" in lib_rs
    # Verify stdout reader loop drains continuously instead of breaking after READY
    m_block = re.search(r"SPECTRA_AXIOM_READY.*?}\s*\n\s*}\s*\n", lib_rs, re.S)
    assert m_block is not None
    assert "break;" not in m_block.group(0)


def test_fix3_fix5_webview2_csp_bearer_token_and_chart_destroy(tmp_path: Path) -> None:
    # Verify UI JS routes all /api/ calls through apiFetch and Chart exposes destroy()
    app_js = (REPO_ROOT / "src" / "spectra_axiom" / "ui" / "app.js").read_text(encoding="utf-8")
    assert "function getApiToken()" in app_js
    assert "function apiFetch(" in app_js
    assert "Authorization" in app_js
    raw_api_fetches = re.findall(r"(?<!api)fetch\(\s*['\"`]/api/", app_js)
    assert raw_api_fetches == [], f"Found unrouted /api/ fetch calls: {raw_api_fetches}"

    chart_js = (REPO_ROOT / "src" / "spectra_axiom" / "ui" / "chart_engine.js").read_text(encoding="utf-8")
    assert "destroy()" in chart_js
    assert "removeEventListener('mousemove', this._onWinMouseMove)" in chart_js
    assert "removeEventListener('mouseup', this._onWinMouseUp)" in chart_js
    assert "removeEventListener('resize', this._onWinResize)" in chart_js
    assert "this._ro.disconnect()" in chart_js

    # Live HTTP server with Bearer token enabled: verify CSP + auth + unified endpoints
    srv = create_server("127.0.0.1", 0, allowed_root=tmp_path, api_token="secret-v42")
    port = srv.server_address[1]
    th = threading.Thread(target=srv.serve_forever, daemon=True)
    th.start()
    try:
        # Fix #3: Windows WebView2 IPC connect-src in CSP header on GET /
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/", timeout=10) as resp:
            csp = resp.headers.get("Content-Security-Policy", "")
            assert "connect-src 'self' ipc: http://ipc.localhost;" in csp

        # Fix #5: Unauthenticated /api/* rejected with 401; Bearer token accepted with 200
        code_noauth, _, _ = _http_json(f"http://127.0.0.1:{port}/api/v1/lab_pack")
        assert code_noauth == 401

        code_ok, lp, _ = _http_json(f"http://127.0.0.1:{port}/api/v1/lab_pack", token="secret-v42")
        assert code_ok == 200
        assert lp["total_archetypes"] == 69

        code_h, health, _ = _http_json(f"http://127.0.0.1:{port}/api/v1/health", token="secret-v42")
        assert code_h == 200
        assert health["engine_version"] == "4.2.0"
        assert "GET /api/v1/lab_pack" in health["endpoints"]
        assert "POST /api/v1/field_optics" in health["endpoints"]
        assert "POST /api/v1/train_60s" in health["endpoints"]

        # Verify POST /api/list_dir enforces Bearer token too
        code_ld_noauth, _, _ = _http_json(f"http://127.0.0.1:{port}/api/list_dir", method="POST", payload={"path": str(tmp_path)})
        assert code_ld_noauth == 401
        code_ld_ok, ld_body, _ = _http_json(f"http://127.0.0.1:{port}/api/list_dir", method="POST", payload={"path": str(tmp_path)}, token="secret-v42")
        assert code_ld_ok == 200
        assert Path(ld_body["current"]).resolve() == tmp_path.resolve()
    finally:
        srv.shutdown()
        srv.server_close()


# -----------------------------------------------------------------------------
# Arena Champion #1: T28_C3_DualPassRawBaseline + weak_xh_trace_note
# -----------------------------------------------------------------------------

def test_champion_t28_c3_dual_pass_acid_dimer_anhydrous_and_weak_xh_note() -> None:
    wn = np.linspace(450.0, 3950.0, 1751, dtype=np.float64)

    def _lor(c: float, a: float, fwhm: float) -> np.ndarray:
        return a / (1.0 + (2.0 * (wn - c) / fwhm) ** 2)

    # 1. Carboxylic acid with tilted baseline + broad Fermi-resonance O-H dimer continuum (2500-3100 cm^-1)
    #    and acid C=O at 1705 cm^-1 + strong fingerprint peaks (1290, 938, 705 cm^-1)
    y_acid = (
        0.10 * (1.0 - (wn - 450.0) / 3500.0)  # gentle broad baseline slope
        + 0.14 * np.exp(-0.5 * ((wn - 2820.0) / 280.0) ** 2)  # broad dimer continuum
        + _lor(1705.0, 0.72, 24.0)
        + _lor(1420.0, 0.38, 22.0)
        + _lor(1290.0, 0.85, 28.0)
        + _lor(938.0, 0.42, 28.0)
        + _lor(705.0, 0.90, 20.0)
    )
    rep_acid = infer_denovo_structure(wn, y_acid)
    assert rep_acid.carbonyl_k_nm is not None
    assert 1120.0 <= rep_acid.carbonyl_k_nm <= 1220.0
    assert rep_acid.hbond_type == "O-H (carboxylic dimer)"
    assert rep_acid.hbond_enthalpy_kj_mol >= 20.0
    assert rep_acid.weak_xh_trace_note is None

    # Determinism check
    rep_acid_2 = infer_denovo_structure(wn, y_acid)
    assert rep_acid.to_dict()["carbonyl_k_nm"] == rep_acid_2.to_dict()["carbonyl_k_nm"]
    assert rep_acid.to_dict()["hbond_enthalpy_kj_mol"] == rep_acid_2.to_dict()["hbond_enthalpy_kj_mol"]

    # 2. Strict anhydrous aliphatic hydrocarbon (PE-like) -> hbond_type MUST be None, no weak_xh note
    y_anhyd = (
        _lor(2918.0, 0.95, 24.0)
        + _lor(2850.0, 0.75, 20.0)
        + _lor(1465.0, 0.55, 18.0)
        + _lor(720.0, 0.42, 16.0)
    )
    rep_anhyd = infer_denovo_structure(wn, y_anhyd)
    assert rep_anhyd.hbond_type is None
    assert rep_anhyd.hbond_enthalpy_kj_mol == 0.0
    assert rep_anhyd.weak_xh_trace_note is None

    # 3. Weak biogenic X-H trace (broad ~0.048 elevation in 3200-3480 cm^-1, below 0.075 H-bond gate)
    #    MUST keep hbond_type=None (0 false alarms) while emitting non-alarming weak_xh_trace_note
    y_weak_xh = y_anhyd + 0.048 * np.exp(-0.5 * ((wn - 3350.0) / 140.0) ** 2)
    rep_weak = infer_denovo_structure(wn, y_weak_xh)
    assert rep_weak.hbond_type is None
    assert rep_weak.hbond_enthalpy_kj_mol == 0.0
    assert rep_weak.weak_xh_trace_note is not None
    assert "0.075" in rep_weak.weak_xh_trace_note
    assert rep_weak.constraint_graph is not None
    assert rep_weak.constraint_graph.hbond_network["present"] is False
    assert rep_weak.constraint_graph.hbond_network["weak_xh_trace_note"] == rep_weak.weak_xh_trace_note


# -----------------------------------------------------------------------------
# Arena Champion #2: T26_A2_PiecewiseKK_KMFresnel + Strict ATR Invariance
# -----------------------------------------------------------------------------

def test_champion_t26_a2_piecewise_kk_km_and_strict_atr_invariance() -> None:
    wn = np.linspace(500.0, 3950.0, 1726, dtype=np.float64)

    def _lor(c: float, a: float, fwhm: float) -> np.ndarray:
        return a / (1.0 + (2.0 * (wn - c) / fwhm) ** 2)

    # Pure polystyrene-like absorptive spectrum
    y_pure = (
        _lor(3026.0, 0.25, 22.0)
        + _lor(2922.0, 0.35, 28.0)
        + _lor(1601.0, 0.32, 18.0)
        + _lor(1493.0, 0.65, 18.0)
        + _lor(1452.0, 0.55, 20.0)
        + _lor(756.0, 0.72, 22.0)
        + _lor(698.0, 0.95, 18.0)
    )
    # Apply 45-deg Fresnel Kramers-Kronig dispersion mixing (Reststrahlen negative wings)
    pad = 256
    h_pure = np.imag(hilbert(np.pad(y_pure, pad, mode="reflect"))[pad : pad + wn.size])
    phi = np.deg2rad(-45.0)
    y_disp = np.cos(phi) * y_pure + np.sin(phi) * h_pure + 0.12

    # 1. Strict ATR invariance: recover_piecewise_kk_km_non_atr MUST NOT touch diamond_atr
    sp_atr = condition_spectrum(wn, y_disp, modality="diamond_atr", auto_denoise=False, suppress_water_vapor=False)
    sp_atr_out, applied_atr, info_atr = recover_piecewise_kk_km_non_atr(sp_atr)
    assert applied_atr is False
    assert info_atr["branch"] == "none"
    assert np.allclose(sp_atr_out.corrected, sp_atr.corrected)

    # 2. Non-ATR dispersive DRIFTS/external reflectance: Branch 1 piecewise_kk fires and collapses negative wings
    sp_refl = condition_spectrum(wn, y_disp, modality="drifts", auto_denoise=False, suppress_water_vapor=False)
    sp_rec, applied_rec, info_rec = recover_piecewise_kk_km_non_atr(sp_refl)
    assert applied_rec is True
    assert info_rec["branch"] == "piecewise_kk"
    assert info_rec["neg_reduction_frac"] >= 0.35

    # Full pipeline integration check on dispersive reflectance: optical honesty cap (never overclaims T4)
    _, dec_refl = analyze_spectrum_full(sp_refl, precision_profile="strict_99")
    ep_refl = dec_refl.expert_protocol
    assert ep_refl is not None
    if ep_refl.kk_shadow_recovered:
        assert ep_refl.verdict_tier != "T4_EXACT_SPECIES"
        assert ep_refl.calibrated_reliability <= 0.91

    # 2b. Multi-zone dispersive phase (fingerprint -50 deg vs C-H +40 deg): piecewise KK solves zone phases
    phi_z = np.deg2rad(np.where(wn < 1800.0, -50.0, 40.0))
    y_dual = np.cos(phi_z) * y_pure + np.sin(phi_z) * h_pure + 0.12
    sp_dual = condition_spectrum(wn, y_dual, modality="drifts", auto_denoise=False, suppress_water_vapor=False)
    sp_dual_rec, applied_dual, info_dual = recover_piecewise_kk_km_non_atr(sp_dual)
    assert applied_dual is True
    assert info_dual["branch"] == "piecewise_kk"
    assert info_dual["neg_reduction_frac"] >= 0.35
    assert len(info_dual["zone_phis_deg"]) == 4

    # 3. Non-dispersive DRIFTS: Branch 2 kubelka_munk fires cleanly
    sp_drifts = condition_spectrum(wn, 0.65 * y_pure, modality="drifts", auto_denoise=False, suppress_water_vapor=False)
    sp_km, applied_km, info_km = recover_piecewise_kk_km_non_atr(sp_drifts)
    assert applied_km is True
    assert info_km["branch"] == "kubelka_munk"
    assert float(np.max(sp_km.corrected)) > 0.0
