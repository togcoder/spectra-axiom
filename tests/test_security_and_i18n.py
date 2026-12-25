"""Security hardening and 4-language (vi / en / ja / zh) internationalization tests."""

from __future__ import annotations

import http.client
from io import BytesIO
import json
from pathlib import Path
import subprocess
import sys
import threading

import numpy as np
import pytest

from spectra_axiom import (
    LANGUAGE_NAMES,
    SUPPORTED_LANGUAGES,
    cli,
    get_modality_label,
    normalize_lang,
    opus_io,
    t,
)
from spectra_axiom.agent_protocol import run_mcp_stdio_server
from spectra_axiom.gui_app import HTML_PAGE, create_server
from spectra_axiom.native_bridge import _candidate_library_paths
from spectra_axiom.nomenclature import resolve_disposition, resolve_plain_label
from spectra_axiom.opus_io import OPTICAL_MODALITIES, condition_spectrum
from spectra_axiom.report_8d import Report8DMetadata, generate_8d_report_html


def _start_server(**kwargs):
    srv = create_server(port=0, **kwargs)
    port = srv.server_address[1]
    th = threading.Thread(target=srv.serve_forever, daemon=True)
    th.start()
    return srv, port


def test_http_security_guards(tmp_path: Path) -> None:
    allowed_dir = tmp_path / "allowed"
    outside_dir = tmp_path / "outside"
    allowed_dir.mkdir()
    outside_dir.mkdir()
    outside_file = outside_dir / "secret.0"
    outside_file.write_bytes(b"dummy")

    srv, port = _start_server(allowed_root=allowed_dir, api_token="secret-xyz")
    try:
        # 1. DNS Rebinding: bad Host header -> 403
        conn = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
        conn.request("GET", "/api/v1/health", headers={"Host": "evil.example:8765"})
        resp = conn.getresponse()
        resp.read()
        assert resp.status == 403
        conn.close()

        # 2. Missing / wrong Bearer token -> 401; valid token -> 200
        conn = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
        conn.request("GET", "/api/v1/i18n")
        resp = conn.getresponse()
        resp.read()
        assert resp.status == 401
        conn.close()

        conn = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
        conn.request("GET", "/api/v1/i18n", headers={"Authorization": "Bearer secret-xyz"})
        resp = conn.getresponse()
        body = json.loads(resp.read().decode("utf-8"))
        assert resp.status == 200
        assert body["supported_languages"] == ["vi", "en", "ja", "zh"]
        conn.close()

        # 3. GET / security headers & CSP
        conn = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
        conn.request("GET", "/", headers={"Authorization": "Bearer secret-xyz"})
        resp = conn.getresponse()
        html = resp.read().decode("utf-8")
        assert resp.status == 200
        assert resp.getheader("X-Content-Type-Options") == "nosniff"
        assert resp.getheader("X-Frame-Options") == "DENY"
        assert resp.getheader("Referrer-Policy") == "no-referrer"
        assert resp.getheader("Content-Security-Policy")
        assert "<select id=\"langSelect\"" in html
        conn.close()

        # 4. CSRF: cross-site Origin or Sec-Fetch-Site -> 403
        for csrf_hdr in (
            {"Origin": "https://evil.example"},
            {"Sec-Fetch-Site": "cross-site"},
        ):
            conn = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
            headers = {
                "Authorization": "Bearer secret-xyz",
                "Content-Type": "application/json",
                **csrf_hdr,
            }
            conn.request("POST", "/api/v1/analyze", body=b"{}", headers=headers)
            resp = conn.getresponse()
            resp.read()
            assert resp.status == 403
            conn.close()

        # 5. Non-JSON Content-Type -> 415
        conn = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
        conn.request(
            "POST",
            "/api/v1/analyze",
            body=b"plain-text",
            headers={
                "Authorization": "Bearer secret-xyz",
                "Content-Type": "text/plain",
            },
        )
        resp = conn.getresponse()
        resp.read()
        assert resp.status == 415
        conn.close()

        # 6. Negative & oversized Content-Length -> 400 / 413
        conn = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
        conn.putrequest("POST", "/api/v1/analyze", skip_accept_encoding=True)
        conn.putheader("Host", f"127.0.0.1:{port}")
        conn.putheader("Authorization", "Bearer secret-xyz")
        conn.putheader("Content-Type", "application/json")
        conn.putheader("Content-Length", "-5")
        conn.endheaders()
        resp = conn.getresponse()
        resp.read()
        assert resp.status == 400
        conn.close()

        conn = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
        conn.putrequest("POST", "/api/v1/analyze", skip_accept_encoding=True)
        conn.putheader("Host", f"127.0.0.1:{port}")
        conn.putheader("Authorization", "Bearer secret-xyz")
        conn.putheader("Content-Type", "application/json")
        conn.putheader("Content-Length", "99999999")
        conn.endheaders()
        resp = conn.getresponse()
        resp.read()
        assert resp.status == 413
        conn.close()

        # 7. Directory jail (allowed_root) -> 403
        conn = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
        conn.request(
            "POST",
            "/api/v1/analyze",
            body=json.dumps({"file_path": str(outside_file)}).encode("utf-8"),
            headers={
                "Authorization": "Bearer secret-xyz",
                "Content-Type": "application/json",
            },
        )
        resp = conn.getresponse()
        resp.read()
        assert resp.status == 403
        conn.close()

        # 8. Localized /api/report_8d
        single_payload = {
            "filename": "sample.0",
            "level1": {"modality": "diamond_atr", "wavenumber_range_cm1": [400.0, 4000.0], "sigma_noise": 0.002},
            "decision": {
                "decision_level": "LEVEL_3_SPECIES",
                "level3_material": "Epoxy",
                "level3_material_vi": "Keo Epoxy",
                "components": [],
                "residual": {"explained_r2": 0.98, "disposition": "UNKNOWN_CONTAMINANT"},
                "forensics": {"quality_grade": "EXCELLENT", "raw_snr": 50.0, "warnings": []},
                "axioms": {"de_novo_family": "epoxy", "de_novo_family_vi": "Epoxy", "de_novo_explanation": "OK"},
            },
            "plot": {"wn": [400.0, 1000.0, 1730.0, 4000.0], "obs": [0.1, 0.2, 0.5, 0.05], "fit": [0.1, 0.2, 0.5, 0.05], "residual": [0.0, 0.0, 0.0, 0.0]},
        }
        for rep_lang in ("ja", "zh"):
            conn = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
            conn.request(
                "POST",
                "/api/report_8d",
                body=json.dumps({"mode": "single", "lang": rep_lang, "payload": single_payload}).encode("utf-8"),
                headers={
                    "Authorization": "Bearer secret-xyz",
                    "Content-Type": "application/json",
                },
            )
            resp = conn.getresponse()
            rep_html = resp.read().decode("utf-8")
            assert resp.status == 200
            assert f'<html lang="{rep_lang}">' in rep_html
            conn.close()
    finally:
        srv.shutdown()
        srv.server_close()


def test_native_bridge_excludes_tmp() -> None:
    paths = _candidate_library_paths()
    for p in paths:
        assert "/tmp/" not in str(p).replace("\\", "/"), f"Untrusted /tmp path found: {p}"
        assert not str(p).replace("\\", "/").startswith("/tmp"), f"Untrusted /tmp path found: {p}"


def test_opus_io_size_limit_and_modality_i18n(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    big = tmp_path / "too_large.0"
    big.write_bytes(b"A" * 128)
    monkeypatch.setattr(opus_io, "MAX_SPECTRUM_FILE_BYTES", 64)
    with pytest.raises(ValueError, match="exceeds maximum allowed size"):
        opus_io.load_opus_file(big)

    for mod in OPTICAL_MODALITIES:
        labels = [get_modality_label(mod, lang) for lang in SUPPORTED_LANGUAGES]
        assert all(isinstance(lbl, str) and len(lbl.strip()) > 0 for lbl in labels)
        assert len(set(labels)) >= 2


def test_i18n_and_nomenclature_four_languages() -> None:
    assert SUPPORTED_LANGUAGES == ("vi", "en", "ja", "zh")
    assert set(LANGUAGE_NAMES) == {"vi", "en", "ja", "zh"}

    assert normalize_lang("vn") == "vi"
    assert normalize_lang("en-US") == "en"
    assert normalize_lang("jp") == "ja"
    assert normalize_lang("zh-CN") == "zh"
    assert normalize_lang("unknown-xx", default="en") == "en"

    res = resolve_plain_label("PDMS Silicone", slot_id="silicone_pdms", lang="ja")
    for key in ("vi_name", "en_name", "ja_name", "zh_name", "role_hint", "name", "role"):
        assert res.get(key), f"Missing nomenclature field: {key}"
    assert res["name"] == res["ja_name"]

    disps = [resolve_disposition("AQUEOUS_MOISTURE", lang) for lang in SUPPORTED_LANGUAGES]
    assert len(set(disps)) == 4
    assert t("r8d.print_btn", "en") != t("r8d.print_btn", "ja")


def test_report_8d_xss_csp_svg_and_all_modes_i18n() -> None:
    from spectra_axiom.report_8d import _render_vector_svg

    wn, y = cli.make_synthetic_spectrum([(1730.0, 0.4, 24.0), (1240.0, 0.35, 30.0)])
    spec = condition_spectrum(wn, y, modality="diamond_atr")
    wn_list = spec.wavenumbers.tolist()
    y_list = spec.absorbance.tolist()

    bad_svg = _render_vector_svg(wn_list, [("s", y_list, 'red" onload="alert(1)', '5,3;alert(1)')])
    assert 'onload=' not in bad_svg
    assert 'stroke="#1e3a8a"' in bad_svg

    xss = '<script>alert(1)</script>" onmouseover="alert(1)'
    meta = Report8DMetadata(
        case_id=xss,
        part_name=xss,
        lot_number=xss,
        customer=xss,
        analyst=xss,
        source_filename=xss,
        notes=xss,
        lang="vi",
    )

    single_dec = {
        "decision_level": "LEVEL_3_SPECIES",
        "level3_material": "Epoxy",
        "level3_material_vi": xss,
        "components": [],
        "residual": {"explained_r2": 0.98, "disposition": "UNKNOWN_CONTAMINANT"},
        "forensics": {"quality_grade": "EXCELLENT", "raw_snr": 50.0, "warnings": [xss]},
        "axioms": {"de_novo_family": "epoxy_phenolic", "de_novo_family_vi": xss, "de_novo_explanation": xss},
    }

    payloads = {
        "single": {
            "filename": xss,
            "level1": {"modality": "diamond_atr", "wavenumber_range_cm1": [400.0, 4000.0], "sigma_noise": 0.002},
            "decision": single_dec,
            "plot": {"wn": wn_list, "obs": y_list, "fit": y_list, "residual": [0.0] * len(wn_list)},
        },
        "subtract": {
            "subtraction": {
                "sample_name": "A.0",
                "reference_name": "B.0",
                "optimal_alpha": 0.85,
                "optimal_shift_cm1": 1.0,
                "removed_variance_pct": 80.0,
                "residual_snr": 15.0,
                "over_subtraction_warning": False,
                "summary_vi": "OK",
                "top_residual_peaks_cm1": [{"wavenumber_cm1": 1730.0, "absorbance": 0.2, "hint_vi": "Ester"}],
                "wavenumbers": wn_list,
                "sample_curve": y_list,
                "scaled_ref_curve": y_list,
                "residual_curve": [0.0] * len(wn_list),
            },
            "residual_analysis": {"decision": single_dec},
        },
        "compare": {
            "label_a": "A",
            "label_b": "B",
            "modality_a": "ge_atr",
            "modality_b": "diamond_atr",
            "verdict": "SAME_FORMULA",
            "verdict_vi": "Match",
            "hybrid_score": 0.97,
            "global_cosine": 0.98,
            "first_deriv_corr": 0.96,
            "fingerprint_cosine": 0.97,
            "optimal_shift_cm1": 0.5,
            "process_drift_notes": [],
            "excess_in_a": [],
            "excess_in_b": [],
            "wavenumbers": wn_list,
            "curve_a_norm": y_list,
            "curve_b_norm": y_list,
            "diff_curve": [0.0] * len(wn_list),
        },
        "kk": {
            "kk": {
                "sample_name": "Black.0",
                "applied": True,
                "optimal_phase_deg": 18.5,
                "negative_dip_reduction_pct": 65.0,
                "peak_shift_restored_cm1": 12.0,
                "summary_vi": "Recovered",
                "wavenumbers": wn_list,
                "before_curve": y_list,
                "after_curve": y_list,
            },
            "recovered_analysis": {"decision": single_dec},
        },
        "mcr": {
            "n_spots": 2,
            "n_components": 1,
            "explained_r2": 0.99,
            "lack_of_fit_pct": 1.2,
            "rotational_ambiguity_risk": "LOW",
            "summary_vi": "Resolved",
            "wavenumbers": wn_list,
            "spot_labels": ["Spot1", "Spot2"],
            "components": [
                {
                    "component_index": 1,
                    "label_vi": "Silicone",
                    "decision_level": "LEVEL_3",
                    "explained_r2": 0.98,
                    "top_peaks_cm1": [1260.0],
                    "spot_fractions_pct": [70.0, 30.0],
                    "spectrum_curve": y_list,
                }
            ],
        },
    }

    for mode, payload in payloads.items():
        for lang in SUPPORTED_LANGUAGES:
            html = generate_8d_report_html(mode=mode, payload=payload, meta=meta, lang=lang)
            assert f'<html lang="{lang}">' in html
            assert "Content-Security-Policy" in html
            assert "<script>alert(1)</script>" not in html
            assert '&lt;script&gt;alert(1)&lt;/script&gt;' in html


def test_gui_and_web_studio_i18n_and_embed_script(tmp_path: Path) -> None:
    assert "function escHtml" in HTML_PAGE
    assert "function csvCell" in HTML_PAGE
    assert "const GUI_I18N =" in HTML_PAGE
    for lang in SUPPORTED_LANGUAGES:
        assert f'"{lang}"' in HTML_PAGE or f"{lang}:" in HTML_PAGE

    repo_root = Path(__file__).resolve().parent.parent
    studio_path = repo_root / "web" / "spectra-axiom-studio.html"
    studio_html = studio_path.read_text(encoding="utf-8")
    assert "__SPECTRA_AXIOM_WASM_B64__" in studio_html
    assert "Content-Security-Policy" in studio_html
    assert '<select id="langSelect"' in studio_html
    for lang in SUPPORTED_LANGUAGES:
        assert f"{lang}:" in studio_html or f'"{lang}"' in studio_html

    dummy_wasm = tmp_path / "dummy.wasm"
    dummy_wasm.write_bytes(b"\x00asm\x01\x00\x00\x00")
    out_html = tmp_path / "studio-offline.html"
    embed_script = repo_root / "native" / "embed_wasm_studio.py"
    proc = subprocess.run(
        [sys.executable, str(embed_script), str(studio_path), str(dummy_wasm), str(out_html)],
        capture_output=True,
        text=True,
        check=True,
    )
    assert out_html.exists()
    assert "__SPECTRA_AXIOM_WASM_B64__" not in out_html.read_text(encoding="utf-8")
    assert "Embedded 8 bytes WASM" in proc.stdout


def test_mcp_stdio_rejects_oversized_and_negative_content_length() -> None:
    for bad_len in (-10, 999999999):
        inp = BytesIO(f"Content-Length: {bad_len}\r\n\r\n".encode("ascii"))
        out = BytesIO()
        rc = run_mcp_stdio_server(in_stream=inp, out_stream=out)
        assert rc == 0
        raw_out = out.getvalue().decode("utf-8")
        assert '"-32700"' in raw_out or '"code": -32700' in raw_out


def test_cli_demo_four_languages(capsys: pytest.CaptureFixture[str]) -> None:
    expected_tokens = {
        "vi": "Đầu đo:",
        "en": "Modality:",
        "ja": "測定法:",
        "zh": "测量模式:",
    }
    for lang in SUPPORTED_LANGUAGES:
        rc = cli.main(["--demo", "--lang", lang])
        assert rc == 0
        captured = capsys.readouterr().out
        assert expected_tokens[lang] in captured


def test_zero_external_network_urls_in_runtime_code() -> None:
    import re

    repo_root = Path(__file__).resolve().parent.parent
    targets = list((repo_root / "src" / "spectra_axiom").glob("*.py")) + [
        repo_root / "web" / "spectra-axiom-studio.html"
    ]
    allowed_prefixes = (
        "http://127.0.0.1",
        "http://localhost",
        "http://ipc.localhost",
        "http://{host}",
        "http://www.w3.org/2000/svg",
    )
    for fpath in targets:
        text = fpath.read_text(encoding="utf-8")
        for url in re.findall(r"https?://[^\s'\"<>\\)]+", text):
            assert url.startswith(allowed_prefixes), f"Unexpected external URL in {fpath.name}: {url}"


def test_enterprise_browser_launcher_guards(monkeypatch: pytest.MonkeyPatch) -> None:
    from spectra_axiom.gui_app import _open_windows_app_window

    with pytest.raises(ValueError, match="non-local"):
        _open_windows_app_window("https://evil.example/")

    monkeypatch.setenv("SPECTRA_AXIOM_NO_BROWSER", "1")
    _open_windows_app_window("http://127.0.0.1:8765/")
