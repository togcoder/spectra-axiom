"""Comprehensive verification tests for Spectra-Axiom v1.0.0 (Maxwell-Wilson-Popper).

Covers:
  1. Native C11 / NumPy fallback parity for Maxwell-Fresnel optical constant inversion
     including strong Reststrahlen dispersion cure (n < 1.0, critical-angle crossing).
  2. Exact 2x2 Abeles 3D Virtual Microtome (dual-crystal overlayer, homogeneous blend,
     buried sublayer, and single-crystal chromatic tomography).
  3. OpenMP 64x64 (4,096-pixel) FPA hyperspectral chemical imaging & OOD hotspot detection.
  4. First-principles Wilson-GF Voigt deconvolution, Hooke force constants k_eff (N/m),
     Badger-Bauer H-bond enthalpy, aromatic substitution symmetry, and 6/6 OOD De Novo SMILES.
  5. 9 MCP tools protocol contract, CLI flags, and /api/v1/* REST endpoints.
  6. Air-gapped WebAssembly HTML studio embedder.
"""

from __future__ import annotations

import json
import subprocess
import sys
import threading
import urllib.request
from pathlib import Path

import numpy as np
import pytest

from spectra_axiom import (
    ENGINE_VERSION,
    MCP_TOOLS,
    SCHEMA_VERSION,
    analyze_hyperspectral_fpa,
    compute_badger_bauer_hbond_enthalpy_kj,
    compute_hooke_force_constant_nm,
    generate_synthetic_fpa_cube,
    handle_mcp_message,
    infer_denovo_structure,
    invert_atr_optical_constants,
    make_lorentz_optical_constants,
    native_backend_info,
    run_single_crystal_chromatic_tomography,
    run_virtual_microtome_dual_crystal,
)
from spectra_axiom.gui_app import create_server
from spectra_axiom.native_bridge import c_fresnel_2layer_forward, c_fresnel_atr_forward


def _synth_lorentz_spectrum(wn: np.ndarray, peaks: list[tuple[float, float, float]]) -> np.ndarray:
    y = np.zeros_like(wn, dtype=np.float64)
    for center, fwhm, amp in peaks:
        y += amp / (1.0 + (2.0 * (wn - center) / fwhm) ** 2)
    return y / max(float(np.max(y)), 1e-9)


def test_version_and_schema_backward_compatibility() -> None:
    ver_tuple = tuple(int(p) for p in ENGINE_VERSION.split(".")[:3])
    assert ver_tuple >= (1, 1, 0)
    assert SCHEMA_VERSION == "spectra-axiom.v1"
    assert len(MCP_TOOLS) >= 9
    tool_names = {t["name"] for t in MCP_TOOLS}
    assert {"optical_invert_spectrum", "denovo_physics_infer", "virtual_microtome_demo"}.issubset(tool_names)


def test_maxwell_fresnel_reststrahlen_dispersion_cure() -> None:
    """Diamond ATR induces a >140 cm^-1 red-shift on a strong SiO2 Reststrahlen phonon;
    exact Bertie-Eysel complex phase KK must recover true TO k(nu) within <= 5 cm^-1."""
    wn = np.linspace(400.0, 2000.0, 512)
    n_true, k_true = make_lorentz_optical_constants(wn, 1.466, [(1090.0, 45.0, 0.90)])
    _, a_atr, _ = c_fresnel_atr_forward(n_true, k_true, n_crystal=2.417, theta_deg=45.0)
    true_to = float(wn[int(np.argmax(k_true))])
    atr_obs = float(wn[int(np.argmax(a_atr))])
    assert true_to - atr_obs > 100.0  # Massive anomalous dispersion red-shift confirmed

    res = invert_atr_optical_constants(wn, a_atr, crystal="diamond", theta_deg=45.0, n_inf=1.466)
    assert abs(res.true_to_peak_cm1 - true_to) <= 5.0
    assert res.reststrahlen_detected is True
    assert res.lo_phonon_peak_cm1 > res.true_to_peak_cm1 + 50.0
    assert res.recon_mae < 0.01


def test_maxwell_fresnel_c11_vs_python_parity() -> None:
    wn = np.linspace(400.0, 4000.0, 512)
    nt, kt = make_lorentz_optical_constants(wn, 1.50, [(1730.0, 26.0, 0.10), (1240.0, 38.0, 0.14)])
    _, a_atr, _ = c_fresnel_atr_forward(nt, kt, n_crystal=2.417, theta_deg=45.0)
    r_auto = invert_atr_optical_constants(wn, a_atr, crystal="diamond", n_inf=1.50, force_python=False)
    r_py = invert_atr_optical_constants(wn, a_atr, crystal="diamond", n_inf=1.50, force_python=True)
    assert abs(r_auto.true_to_peak_cm1 - r_py.true_to_peak_cm1) <= 8.0
    assert float(np.mean(np.abs(r_auto.k - r_py.k))) < 0.02


def test_virtual_microtome_dual_crystal_stratigraphy_and_thickness() -> None:
    wn = np.linspace(400.0, 4000.0, 512)
    na, ka = make_lorentz_optical_constants(wn, 1.41, [(1260.0, 18.0, 0.03), (1022.0, 46.0, 0.12), (798.0, 26.0, 0.08)])
    nb, kb = make_lorentz_optical_constants(wn, 1.58, [(1774.0, 24.0, 0.06), (1505.0, 20.0, 0.04), (1226.0, 38.0, 0.11)])

    # 1. Surface overlayer (0.45 um Silicone on PC)
    og, _ = c_fresnel_2layer_forward(wn, na, ka, nb, kb, 0.45, 4.00, 45.0)
    od, _ = c_fresnel_2layer_forward(wn, na, ka, nb, kb, 0.45, 2.417, 45.0)
    rep_ov = run_virtual_microtome_dual_crystal(wn, og, od, (na, ka), (nb, kb), "Silicone", "PC")
    assert rep_ov.stratigraphy_class == "OVERLAYER_SURFACE"
    assert abs(rep_ov.overlayer_thickness_um - 0.45) < 0.05
    assert rep_ov.r2_ge > 0.99 and rep_ov.r2_di > 0.99

    # 2. Homogeneous bulk blend (40/60)
    _, og_h, _ = c_fresnel_atr_forward(0.4 * na + 0.6 * nb, 0.4 * ka + 0.6 * kb, 4.00, 45.0)
    _, od_h, _ = c_fresnel_atr_forward(0.4 * na + 0.6 * nb, 0.4 * ka + 0.6 * kb, 2.417, 45.0)
    rep_hom = run_virtual_microtome_dual_crystal(wn, og_h, od_h, (na, ka), (nb, kb), "Silicone", "PC")
    assert rep_hom.stratigraphy_class == "HOMOGENEOUS_BULK"
    assert abs(rep_hom.bulk_fraction - 0.40) < 0.10

    # 3. Buried sublayer (0.40 um PC capping Silicone)
    og_b, _ = c_fresnel_2layer_forward(wn, nb, kb, na, ka, 0.40, 4.00, 45.0)
    od_b, _ = c_fresnel_2layer_forward(wn, nb, kb, na, ka, 0.40, 2.417, 45.0)
    rep_bu = run_virtual_microtome_dual_crystal(wn, og_b, od_b, (na, ka), (nb, kb), "Silicone", "PC")
    assert rep_bu.stratigraphy_class == "BURIED_SUBLAYER"
    assert abs(rep_bu.overlayer_thickness_um - 0.40) < 0.06


def test_single_crystal_chromatic_tomography() -> None:
    wn = np.linspace(400.0, 4000.0, 512)
    na, ka = make_lorentz_optical_constants(wn, 1.41, [(2962.0, 28.0, 0.02), (1260.0, 18.0, 0.03), (1022.0, 46.0, 0.12)])
    nb, kb = make_lorentz_optical_constants(wn, 1.58, [(1774.0, 24.0, 0.06), (1505.0, 20.0, 0.04), (830.0, 24.0, 0.06)])
    od, _ = c_fresnel_2layer_forward(wn, na, ka, nb, kb, 0.55, 2.417, 45.0)
    rep = run_single_crystal_chromatic_tomography(wn, od, (na, ka), (nb, kb), "Silicone", "PC", crystal="diamond")
    assert rep.mode == "single_crystal_chromatic"
    assert rep.stratigraphy_class == "OVERLAYER_SURFACE"
    assert 0.25 <= rep.overlayer_thickness_um <= 0.90


def test_hyperspectral_fpa_64x64_imaging_and_ood_hotspots() -> None:
    cube, wn, basis, species = generate_synthetic_fpa_cube(side=64, n_wn=512, seed=42)
    rep = analyze_hyperspectral_fpa(cube, wn, basis, species)
    assert rep.height == 64 and rep.width == 64
    assert rep.ood_hotspot_count >= 40
    assert rep.mean_r2 > 0.95
    assert rep.phase_area_fractions["Silicone (PDMS)"] > 0.03
    assert rep.phase_area_fractions["Calcite (CaCO3)"] > 0.03


def test_hooke_force_constant_and_badger_bauer_physics() -> None:
    k_co_ester = compute_hooke_force_constant_nm(1735.0, "C", "O")
    k_co_amide = compute_hooke_force_constant_nm(1645.0, "C", "O")
    k_cn_nitrile = compute_hooke_force_constant_nm(2242.0, "C", "N")
    assert 1150.0 < k_co_ester < 1280.0
    assert k_co_amide < k_co_ester < k_cn_nitrile
    dh_hb = compute_badger_bauer_hbond_enthalpy_kj(3320.0, "OH")
    assert 20.0 < dh_hb < 30.0
    assert compute_badger_bauer_hbond_enthalpy_kj(3635.0, "OH") == 0.0


def test_denovo_wilson_gf_six_unseen_ood_molecules() -> None:
    wn = np.linspace(400.0, 4000.0, 1024)
    cases = [
        ("peek_polyaryletherketone", [(1652, 26, 0.90), (1596, 24, 0.84), (1492, 24, 0.96), (1226, 36, 1.00), (838, 22, 0.78)]),
        ("pps_polyphenylene_sulfide", [(1574, 22, 0.58), (1474, 22, 0.95), (1094, 24, 0.92), (1008, 20, 0.62), (814, 22, 1.00)]),
        ("pom_polyoxymethylene", [(2980, 34, 0.42), (2920, 34, 0.48), (1092, 38, 1.00), (934, 28, 0.86), (898, 26, 0.92)]),
        ("polyurea_elastomer", [(3322, 92, 0.78), (2926, 44, 0.60), (1642, 34, 1.00), (1552, 36, 0.92), (1236, 34, 0.52)]),
        ("organophosphate_ester_tpp", [(1590, 22, 0.55), (1488, 22, 0.85), (1292, 28, 0.92), (1188, 28, 0.98), (958, 32, 1.00), (754, 22, 0.72), (688, 20, 0.58)]),
        ("sulfonamide_polysulfone", [(3342, 68, 0.58), (1596, 24, 0.60), (1328, 28, 0.98), (1156, 28, 1.00), (1092, 24, 0.66), (818, 24, 0.62)]),
    ]
    for expected_id, peaks in cases:
        rep = infer_denovo_structure(wn, _synth_lorentz_spectrum(wn, peaks))
        assert rep.epistemic_status == "DE_NOVO_HYPOTHESIS_UNVERIFIED_IN_ONTOLOGY"
        assert rep.voigt_r2 > 0.98
        assert rep.top_hypotheses[0].motif_id == expected_id
        assert rep.top_hypotheses[0].synthesis_score > 0.85


def test_mcp_v100_tools_and_rest_api_endpoints() -> None:
    # 1. MCP tools/list & virtual_microtome_demo call
    resp_list = handle_mcp_message({"jsonrpc": "2.0", "id": 1, "method": "tools/list"})
    assert resp_list is not None
    assert len(resp_list["result"]["tools"]) >= 9

    resp_call = handle_mcp_message({
        "jsonrpc": "2.0",
        "id": 2,
        "method": "tools/call",
        "params": {"name": "virtual_microtome_demo", "arguments": {"true_thickness_um": 0.40, "include_fpa": True}},
    })
    assert resp_call is not None and not resp_call["result"]["isError"]
    sc = resp_call["result"]["structuredContent"]
    assert sc["tomography"]["stratigraphy_class"] == "OVERLAYER_SURFACE"
    assert abs(sc["tomography"]["overlayer_thickness_um"] - 0.40) < 0.05
    assert sc["fpa_64x64"]["ood_hotspot_count"] >= 40

    # 2. Local HTTP REST API (/api/v1/health, /api/v1/native_info, /api/v1/tomography, /api/v1/hyperspectral_demo)
    srv = create_server(host="127.0.0.1", port=0)
    port = srv.server_address[1]
    th = threading.Thread(target=srv.serve_forever, daemon=True)
    th.start()
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/v1/health", timeout=10) as r:
            h = json.loads(r.read().decode("utf-8"))
        assert tuple(int(x) for x in h["engine_version"].split(".")[:3]) >= (1, 1, 0)
        assert "POST /api/v1/optical_invert" in h["endpoints"]
        assert "POST /api/v1/tomography" in h["endpoints"]

        req = urllib.request.Request(
            f"http://127.0.0.1:{port}/api/v1/tomography",
            data=json.dumps({"true_thickness_um": 0.35}).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=15) as r:
            td = json.loads(r.read().decode("utf-8"))
        assert td["tomography"]["stratigraphy_class"] == "OVERLAYER_SURFACE"

        req2 = urllib.request.Request(
            f"http://127.0.0.1:{port}/api/v1/hyperspectral_demo",
            data=json.dumps({"side": 32}).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req2, timeout=15) as r:
            fd = json.loads(r.read().decode("utf-8"))
        assert fd["fpa_summary"]["grid_shape"] == [32, 32]
    finally:
        srv.shutdown()
        srv.server_close()


def test_wasm_studio_embedder_script(tmp_path: Path) -> None:
    repo = Path(__file__).resolve().parent.parent
    tpl = repo / "web" / "spectra-axiom-studio.html"
    emb = repo / "native" / "embed_wasm_studio.py"
    assert tpl.is_file() and emb.is_file()
    fake_wasm = tmp_path / "dummy.wasm"
    fake_wasm.write_bytes(b"\x00asm\x01\x00\x00\x00")
    out_html = tmp_path / "studio_offline.html"
    proc = subprocess.run([sys.executable, str(emb), str(tpl), str(fake_wasm), str(out_html)], capture_output=True, text=True)
    assert proc.returncode == 0, proc.stderr
    content = out_html.read_text(encoding="utf-8")
    assert "AGFzbQEAAAA=" in content
    assert "__SPECTRA_AXIOM_WASM_B64__" not in content


def test_native_backend_info_schema() -> None:
    info = native_backend_info()
    assert "available" in info and info["backend"] in ("native_c11", "numpy_fallback")
