"""Round 3 Target 2 tests: single unified verdict, concise <=12-line Vietnamese CLI, --details, GUI/JSON/8D sync, and one-page README."""
from __future__ import annotations

import base64
import contextlib
import io
import json
import re
import threading
import urllib.request
from pathlib import Path

import numpy as np
import pytest

from spectra_axiom.cli import (
    _format_concise_report,
    _format_detailed_report,
    _single_8d_payload,
    build_default_physics_basis,
    main as cli_main,
    make_synthetic_spectrum,
)
from spectra_axiom.gui_app import create_server
from spectra_axiom.nomenclature import resolve_plain_material_name
from spectra_axiom.opus_io import condition_spectrum
from spectra_axiom.report_8d import generate_8d_report_html
from spectra_axiom.unmix import (
    analyze_spectrum_full,
    extract_unified_verdict,
    resolve_unified_verdict,
)

REPO_ROOT = Path(__file__).resolve().parent.parent

RAW_INTERNAL_TOKENS = (
    "olefin/polypropylene",
    "olefin/polyethylene",
    "polyolefin/polypropylene_pp",
    "polyolefin/polyethylene_pe",
    "T3_IDENTIFIED",
    "T4_EXACT_SPECIES",
    "T3_POLYMER_FAMILY",
    "T3_COMPOSITE_BLEND",
    "T2_CHEMICAL_SUBCLASS",
    "T0_ABSTAIN",
    "OPEN_SET_ALERT",
    "LEVEL_3_SPECIFIC",
    "LEVEL_2_FAMILY",
    "LEVEL_1_GROUPS_ONLY",
)


def _run_cli(argv: list[str]) -> tuple[int, str]:
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        rc = cli_main(argv)
    return rc, buf.getvalue()


def _make_pc_spectrum():
    wn, y = make_synthetic_spectrum(
        [
            (1772.0, 0.95, 22.0),
            (1504.0, 0.68, 22.0),
            (1224.0, 1.00, 32.0),
            (1190.0, 0.85, 25.0),
            (1160.0, 0.78, 25.0),
            (1080.0, 0.38, 22.0),
            (1014.0, 0.45, 20.0),
            (830.0, 0.65, 24.0),
            (2968.0, 0.25, 35.0),
        ],
        seed=101,
    )
    return condition_spectrum(wn, y)


def _make_flat_unknown_spectrum():
    wn = np.linspace(400.0, 4000.0, 1801)
    y = 0.01 + 0.002 * np.sin(wn / 50.0)
    return condition_spectrum(wn, y)


def _write_csv_spectrum(tmp_path: Path, name: str, spec) -> Path:
    p = tmp_path / name
    lines = [f"{w:.2f},{a:.6f}" for w, a in zip(spec.wavenumbers, spec.absorbance)]
    p.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return p


def test_unified_verdict_reconciles_contradictions_and_respects_feature_switch(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Root-cause fix in unmix.py eliminates alarm-over-named and headline-over-withheld, toggleable via SPECTRA_AXIOM_OFF."""
    basis = build_default_physics_basis()
    sp_pc = _make_pc_spectrum()

    # 1. Alarm-over-named: Stage 3 OPEN_SET_ALERT with Stage 5 T4_EXACT_SPECIES
    _, dec = analyze_spectrum_full(sp_pc, basis=basis)
    dec.decision_level = "OPEN_SET_ALERT"
    dec.unified_verdict = None
    assert dec.expert_protocol is not None
    dec.expert_protocol.verdict_tier = "T4_EXACT_SPECIES"

    monkeypatch.delenv("SPECTRA_AXIOM_OFF", raising=False)
    uv = resolve_unified_verdict(dec, sp_pc)
    assert uv.is_named is True
    assert dec.decision_level != "OPEN_SET_ALERT"
    assert dec.decision_level == uv.decision_level == "LEVEL_3_SPECIFIC"
    assert "PC" in uv.display_name_vi

    # 2. Headline-over-withheld: Stage 3 LEVEL_3_SPECIFIC with Stage 5 T2_CHEMICAL_SUBCLASS
    _, dec2 = analyze_spectrum_full(sp_pc, basis=basis)
    dec2.decision_level = "LEVEL_3_SPECIFIC"
    dec2.unified_verdict = None
    assert dec2.expert_protocol is not None
    dec2.expert_protocol.verdict_tier = "T2_CHEMICAL_SUBCLASS"
    dec2.expert_protocol.should_abstain = True
    dec2.expert_protocol.open_set_flag = False

    uv2 = resolve_unified_verdict(dec2, sp_pc)
    assert uv2.is_named is False
    assert dec2.decision_level not in {"LEVEL_3_SPECIFIC", "LEVEL_2_FAMILY"}
    assert dec2.decision_level == uv2.decision_level
    assert uv2.display_name_vi == "chưa đủ căn cứ"
    assert uv2.canonical_name is None

    # 3. Feature switch SPECTRA_AXIOM_OFF=unified_verdict leaves stale Stage 3 untouched
    _, dec3 = analyze_spectrum_full(sp_pc, basis=basis)
    dec3.decision_level = "OPEN_SET_ALERT"
    dec3.unified_verdict = None
    assert dec3.expert_protocol is not None
    dec3.expert_protocol.verdict_tier = "T4_EXACT_SPECIES"
    monkeypatch.setenv("SPECTRA_AXIOM_OFF", "unified_verdict")
    resolve_unified_verdict(dec3, sp_pc)
    assert dec3.decision_level == "OPEN_SET_ALERT"


def test_default_cli_concise_vietnamese_under_12_lines_and_details_flag(
    tmp_path: Path,
) -> None:
    """Default CLI text is <= 12 lines in plain Vietnamese with required 5 elements; --details reveals full diagnostics."""
    basis = build_default_physics_basis()
    sp_pc = _make_pc_spectrum()
    sp_unk = _make_flat_unknown_spectrum()

    csv_pc = _write_csv_spectrum(tmp_path, "sample_pc.csv", sp_pc)
    csv_unk = _write_csv_spectrum(tmp_path, "sample_unknown.csv", sp_unk)

    # Named spectrum (PC)
    rc, out_default = _run_cli([str(csv_pc)])
    assert rc == 0
    lines = [ln for ln in out_default.strip().splitlines() if ln.strip()]
    assert len(lines) <= 12, f"Expected <= 12 lines, got {len(lines)}:\n{out_default}"
    assert "Polycarbonate" in out_default and "(PC)" in out_default
    assert "Độ tin cậy" in out_default and "%" in out_default
    assert "Bằng chứng" in out_default
    assert out_default.count("cm⁻¹") >= 4  # 3 evidence bands + 1 separating band
    assert "Dễ nhầm nhất" in out_default
    assert "Dải phân tách" in out_default
    assert "Bước tiếp theo" in out_default
    for raw_tok in RAW_INTERNAL_TOKENS:
        assert raw_tok not in out_default, f"Raw internal ID {raw_tok!r} leaked into default CLI"

    # --details flag expands output with full multi-engine diagnostics
    rc_det, out_det = _run_cli([str(csv_pc), "--details"])
    assert rc_det == 0
    det_lines = [ln for ln in out_det.strip().splitlines() if ln.strip()]
    assert len(det_lines) > len(lines)
    assert len(det_lines) > 12

    # Withheld spectrum (flat unknown)
    rc_unk, out_unk = _run_cli([str(csv_unk)])
    assert rc_unk == 0
    unk_lines = [ln for ln in out_unk.strip().splitlines() if ln.strip()]
    assert len(unk_lines) <= 12, f"Expected <= 12 lines, got {len(unk_lines)}:\n{out_unk}"
    assert "chưa đủ căn cứ" in out_unk
    assert "Độ tin cậy" in out_unk
    assert "Bước tiếp theo" in out_unk
    for raw_tok in RAW_INTERNAL_TOKENS:
        assert raw_tok not in out_unk, f"Raw internal ID {raw_tok!r} leaked into withheld CLI"


def test_single_verdict_consistency_across_text_json_gui_and_8d(
    tmp_path: Path,
) -> None:
    """Text CLI, --json, --agent-json, GUI (/api/demo, /api/analyze, /api/v1/analyze), and 8D HTML read the same verdict."""
    basis = build_default_physics_basis()
    sp_pc = _make_pc_spectrum()
    sp_unk = _make_flat_unknown_spectrum()
    csv_pc = _write_csv_spectrum(tmp_path, "pc_consistency.csv", sp_pc)
    csv_unk = _write_csv_spectrum(tmp_path, "unk_consistency.csv", sp_unk)

    # Named spectrum: core decision -> CLI text / JSON / agent-JSON / 8D HTML
    l1_pc, dec_pc = analyze_spectrum_full(sp_pc, basis=basis)
    uv_pc = extract_unified_verdict(dec_pc)
    assert uv_pc["is_named"] is True
    assert uv_pc["decision_level"] != "OPEN_SET_ALERT"

    rc_t, txt_pc = _run_cli([str(csv_pc)])
    rc_j, js_pc_raw = _run_cli([str(csv_pc), "--json"])
    rc_a, ag_pc_raw = _run_cli([str(csv_pc), "--agent-json"])
    assert rc_t == rc_j == rc_a == 0
    js_pc = json.loads(js_pc_raw)
    ag_pc = json.loads(ag_pc_raw)
    html_pc = generate_8d_report_html(
        mode="single",
        payload=_single_8d_payload(sp_pc, "pc_consistency.csv", l1_pc, dec_pc, basis),
        lang="vi",
    )

    assert uv_pc["display_name_vi"] in txt_pc
    assert js_pc["display_name_vi"] == uv_pc["display_name_vi"]
    assert js_pc["decision_level"] == uv_pc["decision_level"]
    assert js_pc["name"] == uv_pc["canonical_name"]
    assert len(js_pc["evidence_bands"]) == 3
    assert js_pc["closest_rival"] is not None
    assert js_pc["separating_band"] is not None
    assert ag_pc["display_name_vi"] == uv_pc["display_name_vi"]
    assert ag_pc["unified_verdict"]["decision_level"] == uv_pc["decision_level"]
    assert uv_pc["display_name_vi"] in html_pc
    assert "OPEN_SET_ALERT" not in html_pc

    # Withheld spectrum across CLI, JSON, and 8D
    l1_u, dec_u = analyze_spectrum_full(sp_unk, basis=basis)
    uv_u = extract_unified_verdict(dec_u)
    assert uv_u["is_named"] is False
    assert uv_u["display_name_vi"] == "chưa đủ căn cứ"
    assert uv_u["decision_level"] not in {"LEVEL_3_SPECIFIC", "LEVEL_2_FAMILY"}

    rc_ju, js_u_raw = _run_cli([str(csv_unk), "--json"])
    assert rc_ju == 0
    js_u = json.loads(js_u_raw)
    html_u = generate_8d_report_html(
        mode="single",
        payload=_single_8d_payload(sp_unk, "unk_consistency.csv", l1_u, dec_u, basis),
        lang="vi",
    )
    assert js_u["name"] is None
    assert js_u["display_name_vi"] == "chưa đủ căn cứ"
    assert js_u["decision_level"] == uv_u["decision_level"]
    assert "chưa đủ căn cứ" in html_u.lower()

    # Live GUI endpoints (/api/demo, /api/analyze, /api/v1/analyze)
    srv = create_server(host="127.0.0.1", port=0, allowed_root=tmp_path)
    port = srv.server_address[1]
    thread = threading.Thread(target=srv.serve_forever, daemon=True)
    thread.start()
    try:
        base = f"http://127.0.0.1:{port}"
        with urllib.request.urlopen(f"{base}/api/demo", timeout=15) as resp:
            demo_items = json.loads(resp.read().decode("utf-8"))
        assert len(demo_items) >= 1
        for item in demo_items:
            dl = item["decision"]["decision_level"]
            uv_item = item["unified_verdict"]
            assert dl == uv_item["decision_level"]
            assert item["display_name_vi"] == uv_item["display_name_vi"]
            if uv_item["is_named"]:
                assert dl != "OPEN_SET_ALERT"
            else:
                assert dl not in {"LEVEL_3_SPECIFIC", "LEVEL_2_FAMILY"}

        pc_b64 = base64.b64encode(csv_pc.read_bytes()).decode("ascii")
        req_an = urllib.request.Request(
            f"{base}/api/analyze",
            data=json.dumps({"filename": "pc_consistency.csv", "content_b64": pc_b64, "lang": "vi"}).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req_an, timeout=15) as resp:
            j_an = json.loads(resp.read().decode("utf-8"))
        assert j_an["display_name_vi"] == uv_pc["display_name_vi"]
        assert j_an["decision"]["decision_level"] == uv_pc["decision_level"]
        assert j_an["unified_verdict"]["decision_level"] == uv_pc["decision_level"]

        req_v1 = urllib.request.Request(
            f"{base}/api/v1/analyze",
            data=json.dumps({"file_path": str(csv_pc), "lang": "vi"}).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req_v1, timeout=15) as resp:
            j_v1 = json.loads(resp.read().decode("utf-8"))
        assert j_v1["display_name_vi"] == uv_pc["display_name_vi"]
        assert j_v1["name"] == uv_pc["canonical_name"]
        assert j_v1["unified_verdict"]["decision_level"] == uv_pc["decision_level"]
    finally:
        srv.shutdown()
        srv.server_close()


def test_plain_vietnamese_nomenclature_no_internal_ids_or_plastic_mislabeling() -> None:
    """Plain Vietnamese material names include usual abbreviations, never leak internal paths, and never label non-plastics as plastic."""
    samples = {
        "olefin/polypropylene": ("Polypropylene", "(PP)"),
        "olefin/polyethylene": ("Polyethylene", "(PE)"),
        "polycarbonate": ("Polycarbonate", "(PC)"),
        "polyester": ("PET",),
        "pvc": ("PVC",),
        "styrenic": ("PS",),
    }
    for raw_id, expected_tokens in samples.items():
        vi = resolve_plain_material_name(raw_id, lang="vi")
        assert "/" not in vi or "PS/ABS" in vi or "PA/Nylon" in vi or "PET/PBT" in vi or "Polystyrene / Nhựa Styrenic" in vi
        assert "olefin/" not in vi
        assert "polyolefin/" not in vi
        for tok in expected_tokens:
            assert tok in vi, f"Expected {tok!r} in {vi!r} for {raw_id!r}"

    for non_plastic in ("cellulose", "protein", "mineral", "silica_glass"):
        vi = resolve_plain_material_name(non_plastic, lang="vi")
        assert "nhựa" not in vi.lower(), f"Non-plastic {non_plastic!r} must not be labeled Nhựa: {vi!r}"


def test_readme_one_page_opens_with_exam_table_and_zero_forbidden_claims() -> None:
    """README.md is one concise page, opens with the Round 2 EXAM table, and contains zero forbidden claims."""
    readme_text = (REPO_ROOT / "README.md").read_text(encoding="utf-8")
    lines = readme_text.splitlines()
    assert 35 <= len(lines) <= 100, f"README.md should be one concise page (~60-90 lines), got {len(lines)}"

    # Exact EXAM table from bench/ROUND3.md near the top
    top_block = "\n".join(lines[:25])
    required_exam_rows = [
        "| EXAM right when answered / answered | 97.6 % / 88.6 % | passed |",
        "| EXAM out-of-scope named | 4/25 | 2 %, **failed** |",
        "| Kit right when answered | 88.1 % | 92 %, **failed** |",
        "| `unknown`: group hidden from the library, given another name | 45/171 = 26.3 % | 5 %, **failed** (v4.2.0: 1.8 %) |",
        "| `unknown`: outside the catalogue, named | 17/92 = 18.5 % | 5 %, **failed** (v4.2.0: 10.9 %) |",
        "| `report`: alarm in the headline over a named verdict | 42 of 72 | 0, **failed** |",
        "| `--engine factory` DEV: answered / right / common | 46.5 / 94.2 / 39.9 % | STAGE 2, **failed** |",
    ]
    for row in required_exam_rows:
        assert row in top_block, f"Missing exact EXAM row in top 25 lines of README.md: {row}"

    # Zero forbidden claims anywhere in README.md
    assert not re.search(r"de\s+novo", readme_text, flags=re.IGNORECASE), "Forbidden 'De Novo' claim found in README.md"
    assert not re.search(r"100\s*%", readme_text), "Forbidden '100 %' claim found in README.md"
    assert "0.00000" not in readme_text, "Forbidden '0.00000' claim found in README.md"
