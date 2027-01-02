"""Comprehensive v4.0 Full-Platform Test Suite.

Verifies:
  1. C11 ABI 10400 native kernels (`sa_nc_filter_strip`, `sa_dual_space_score`) exact parity (< 1e-12).
  2. T15 Field Optics: 3-stage harmonic Fabry-Perot defringing + RMieS ATR guard.
  3. T16 Golden-Lot QC: Default OLS-EMSC and opt-in Huber IRLS-EMSC (`use_irls_emsc=True`).
  4. T17 Quantitative Assay & Process Gauges: Small-N PLS1+Conformal + OOD/extrapolation gate + 6 process gauges.
  5. T18 De Novo Voigt + Exotic Heteroatom + Plant Provenance Section A/B quarantine.
  6. T19 Vendor CSV/DPT European parser, 60s Dual-Space Trainer (recall & anti-hijack), Blind MCR-ALS.
  7. Full-Stack Parity: 15 MCP tools, CLI v4.0 flags, Report 8D HTML + XSS escaping,
     REST `/api/v1/*` live endpoints, offline Web Studio HTML CSP & 0 external URLs, and 4-language completeness.
"""

from __future__ import annotations

import base64
import json
import re
import threading
import urllib.request
from pathlib import Path

import numpy as np

from spectra_axiom.agent_protocol import ENGINE_VERSION, MCP_TOOLS, SCHEMA_VERSION, handle_mcp_message
from spectra_axiom.cli import main as cli_main
from spectra_axiom.denovo_physics import infer_denovo_structure
from spectra_axiom.diagnostic_codes import verify_4lang_completeness
from spectra_axiom.epistemic_engine import compute_dual_space_metrics
from spectra_axiom.golden_lot import build_golden_lot_envelope
from spectra_axiom.gui_app import create_server
from spectra_axiom.lab_tools import evaluate_folder_golden_lot, unmix_multispot_blind_mcr_als
from spectra_axiom.local_adaptation import LocalLabPack, analyze_with_lab_pack, train_custom_material_60s
from spectra_axiom.native_bridge import c_dual_space_score, c_nc_filter_strip, native_backend_info
from spectra_axiom.optical_field import auto_condition_field_optics, defringe_fabry_perot
from spectra_axiom.opus_io import Spectrum, condition_spectrum, detect_and_strip_nc_filter, load_opus_file
from spectra_axiom.plant_provenance import evaluate_plant_provenance
from spectra_axiom.quant_assay import (
    calibrate_quantitative_assay,
    compute_industrial_process_gauges,
)
from spectra_axiom.report_8d import Report8DMetadata, generate_8d_report_html
from spectra_axiom.rules_l1 import evaluate_level1_rules
from spectra_axiom.unmix import analyze_spectrum_full


def _make_lorentz_spec(
    peaks: list[tuple[float, float, float]],
    *,
    wn_min: float = 500.0,
    wn_max: float = 4000.0,
    n_pts: int = 1751,
    noise: float = 0.002,
    seed: int = 4001,
    modality: str = "atr_diamond",
    name: str = "synth",
) -> Spectrum:
    rng = np.random.default_rng(seed)
    wn = np.linspace(wn_min, wn_max, n_pts, dtype=np.float64)
    y = np.zeros_like(wn)
    for c, amp, fwhm in peaks:
        y += amp / (1.0 + (2.0 * (wn - c) / max(fwhm, 4.0)) ** 2)
    y = np.maximum(y + rng.normal(0.0, noise, size=wn.shape), 0.0)
    return condition_spectrum(
        wn,
        y,
        modality=modality,
        auto_denoise=False,
        suppress_water_vapor=False,
        metadata={"sample_name": name},
    )


def _write_csv_spec(path: Path, spec: Spectrum, *, sep: str = ",", decimal: str = ".") -> None:
    lines = [f"wavenumber{sep}absorbance"]
    for w, y in zip(spec.wavenumbers, spec.corrected):
        ws = f"{w:.2f}".replace(".", decimal)
        ys = f"{y:.6f}".replace(".", decimal)
        lines.append(f"{ws}{sep}{ys}")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


# -----------------------------------------------------------------------------
# 1. C11 ABI 10400 Exact Numerical Parity
# -----------------------------------------------------------------------------

def test_v40_c11_abi_10400_exact_parity() -> None:
    info = native_backend_info()
    assert info.get("available") is True, "Compiled libspectra_axiom_core.so must be available"
    assert int(info["abi_version"]) >= 10400

    # 1a. sa_nc_filter_strip C11 vs Python parity on synthetic 5-band NC-filter + PE composite
    wn = np.linspace(550.0, 4000.0, 1726, dtype=np.float64)
    y_pe = (
        0.55 / (1.0 + ((wn - 2918.0) / 14.0) ** 2)
        + 0.42 / (1.0 + ((wn - 2850.0) / 12.0) ** 2)
        + 0.30 / (1.0 + ((wn - 1468.0) / 10.0) ** 2)
    )
    y_nc = (
        0.95 / (1.0 + ((wn - 1648.0) / 22.0) ** 2)
        + 0.90 / (1.0 + ((wn - 1276.0) / 18.0) ** 2)
        + 0.65 / (1.0 + ((wn - 1064.0) / 24.0) ** 2)
        + 0.85 / (1.0 + ((wn - 836.0) / 24.0) ** 2)
        + 0.25 / (1.0 + ((wn - 750.0) / 16.0) ** 2)
    )
    y_mix = y_pe + 0.85 * y_nc
    c_res = c_nc_filter_strip(wn, y_mix, force_python=False)
    p_res = c_nc_filter_strip(wn, y_mix, force_python=True)
    assert c_res["backend"] == "native_c11"
    assert c_res["detected"] is True
    assert c_res["detected"] == p_res["detected"]
    assert abs(c_res["filter_fraction"] - p_res["filter_fraction"]) < 1e-12
    assert float(np.max(np.abs(c_res["y_clean"] - p_res["y_clean"]))) < 1e-12

    # Also check opus_io wrapper produces identical output
    y_out, detected_out, frac_out, masks_out = detect_and_strip_nc_filter(wn, y_mix)
    assert detected_out is True
    assert abs(frac_out - c_res["filter_fraction"]) < 1e-12
    assert len(masks_out) >= 1
    assert float(np.max(np.abs(y_out - c_res["y_clean"]))) < 1e-12

    # 1b. sa_dual_space_score C11 vs Python parity
    grid = np.linspace(600.0, 3800.0, 401, dtype=np.float64)
    obs = 0.8 / (1.0 + ((grid - 1774.0) / 15.0) ** 2) + 0.7 / (1.0 + ((grid - 1226.0) / 20.0) ** 2)
    v_g = np.ones(grid.size, dtype=bool)
    b0 = 0.75 / (1.0 + ((grid - 1772.0) / 16.0) ** 2) + 0.65 / (1.0 + ((grid - 1228.0) / 22.0) ** 2)
    b1 = 0.85 / (1.0 + ((grid - 2918.0) / 16.0) ** 2) + 0.60 / (1.0 + ((grid - 1468.0) / 14.0) ** 2)
    b_env = np.vstack([b0 / np.linalg.norm(b0), b1 / np.linalg.norm(b1)])
    d0 = np.gradient(b0)
    d1 = np.gradient(b1)
    b_d1 = np.vstack([d0 / np.linalg.norm(d0), d1 / np.linalg.norm(d1)])
    c_ds = c_dual_space_score(obs, v_g, b_env, b_d1, idx_a=0, idx_b=1, force_python=False)
    p_ds = c_dual_space_score(obs, v_g, b_env, b_d1, idx_a=0, idx_b=1, force_python=True)
    assert c_ds["backend"] == "native_c11"
    assert abs(c_ds["env_cos"] - p_ds["env_cos"]) < 1e-12
    assert abs(c_ds["d1_cos"] - p_ds["d1_cos"]) < 1e-12
    assert abs(c_ds["comp_cos"] - p_ds["comp_cos"]) < 1e-12
    assert float(np.max(np.abs(c_ds["env_cos_all"] - p_ds["env_cos_all"]))) < 1e-12

    # Epistemic engine compute_dual_space_metrics uses C11 cleanly
    from spectra_axiom.epistemic_engine import _get_cached_dual_space_bank
    from spectra_axiom.local_adaptation import merge_ontology_with_pack

    sp_pc = _make_lorentz_spec(
        [(2968, 0.26, 36), (1774, 0.92, 22), (1505, 0.72, 18), (1226, 0.90, 34), (1162, 0.68, 22)],
        wn_min=600.0, seed=4010,
    )
    ds_bank = _get_cached_dual_space_bank(merge_ontology_with_pack(None))
    ds_ep = compute_dual_space_metrics(sp_pc, ds_bank, "polycarbonate_bpa")
    assert ds_ep["env_cos"] > 0.70


# -----------------------------------------------------------------------------
# 2. T15 Field Optics: Fabry-Perot Defringe + RMieS ATR Guard
# -----------------------------------------------------------------------------

def test_v40_t15_field_optics_fp_and_rmies_atr_guard() -> None:
    wn = np.linspace(600.0, 4000.0, 1701, dtype=np.float64)
    # 15 um PET-like film (n=1.50 -> FSR = 10000/(2*1.5*15) = 222.2 cm^-1)
    y_true = (
        0.85 / (1.0 + ((wn - 1715.0) / 14.0) ** 2)
        + 0.75 / (1.0 + ((wn - 1245.0) / 18.0) ** 2)
        + 0.65 / (1.0 + ((wn - 1098.0) / 16.0) ** 2)
        + 0.45 / (1.0 + ((wn - 725.0) / 12.0) ** 2)
    )
    fsr = 10000.0 / (2.0 * 1.50 * 15.0)
    fringe = 0.08 * np.cos(2.0 * np.pi * wn / fsr + 0.4) + 0.02 * np.cos(4.0 * np.pi * wn / fsr + 0.8)
    sp_fringe = condition_spectrum(
        wn, np.maximum(y_true + fringe + 0.12, 0.0), modality="transmission", auto_denoise=False, suppress_water_vapor=False
    )
    sp_clean, fp_rep = defringe_fabry_perot(sp_fringe, n_film=1.50)
    assert fp_rep.applied is True
    assert abs(fp_rep.thickness_um - 15.0) < 2.5
    assert fp_rep.reduction_pct > 50.0

    # Clean diamond ATR spectrum must NOT be altered by RMieS (ATR guard)
    sp_atr = _make_lorentz_spec(
        [(2918, 0.85, 22), (2850, 0.68, 18), (1468, 0.55, 16), (720, 0.35, 14)],
        modality="atr_diamond", seed=4020,
    )
    _, opt_rep = auto_condition_field_optics(sp_atr, n_film=1.50)
    assert opt_rep.rmies_emsc is not None
    assert opt_rep.rmies_emsc.applied is False


# -----------------------------------------------------------------------------
# 3. T16 Golden-Lot QC: Default OLS-EMSC & Opt-In Huber IRLS-EMSC
# -----------------------------------------------------------------------------

def test_v40_t16_golden_lot_ols_and_irls_emsc(tmp_path: Path) -> None:
    base_peaks = [(2918, 0.90, 22), (2850, 0.72, 18), (1468, 0.52, 16), (720, 0.32, 14)]
    refs = [
        _make_lorentz_spec(base_peaks, noise=0.004, seed=4100 + i, name=f"ref_{i}")
        for i in range(15)
    ]
    sp_ok = _make_lorentz_spec(base_peaks, noise=0.004, seed=4120, name="lot_ok")
    sp_spiked = _make_lorentz_spec(
        base_peaks + [(1735.0, 0.12, 18.0), (1260.0, 0.10, 16.0)],
        noise=0.004, seed=4121, name="lot_spiked",
    )

    env = build_golden_lot_envelope(refs, envelope_id="pe_lot_v4", material_name="PE_Lot")
    r_ok_ols = env.evaluate(sp_ok, use_irls_emsc=False)
    r_bad_ols = env.evaluate(sp_spiked, use_irls_emsc=False)
    r_bad_irls = env.evaluate(sp_spiked, use_irls_emsc=True)

    assert r_ok_ols.verdict in ("PASS", "WARNING")
    assert r_bad_ols.verdict != "PASS"
    assert r_bad_irls.verdict != "PASS"

    # Verify folder wrapper forwards use_irls_emsc cleanly
    ref_dir = tmp_path / "golden_refs"
    ref_dir.mkdir()
    for i, sp in enumerate(refs):
        _write_csv_spec(ref_dir / f"ref_{i}.csv", sp)
    test_fp = tmp_path / "spiked.csv"
    _write_csv_spec(test_fp, sp_spiked)

    folder_res = evaluate_folder_golden_lot(ref_dir, material_name="PE_Lot", test_files=[test_fp], use_irls_emsc=True)
    assert folder_res["use_irls_emsc"] is True
    assert len(folder_res["decisions"]) == 1


# -----------------------------------------------------------------------------
# 4. T17 Small-N Quantitative Assay + 6 Industrial Process Gauges
# -----------------------------------------------------------------------------

def test_v40_t17_quant_assay_and_process_gauges() -> None:
    wn = np.linspace(600.0, 4000.0, 1701, dtype=np.float64)
    p_host = 0.85 / (1.0 + ((wn - 2918.0) / 14.0) ** 2) + 0.55 / (1.0 + ((wn - 1468.0) / 12.0) ** 2)
    p_add = 0.95 / (1.0 + ((wn - 1738.0) / 14.0) ** 2) + 0.70 / (1.0 + ((wn - 1242.0) / 16.0) ** 2)

    concs = [0.0, 5.0, 10.0, 15.0, 20.0, 30.0, 40.0]
    cal_specs = []
    rng = np.random.default_rng(4200)
    for c in concs:
        f = c / 100.0
        y = (1.0 - f) * p_host + f * p_add + rng.normal(0.0, 0.002, size=wn.shape)
        cal_specs.append(condition_spectrum(wn, np.maximum(y, 0.0), auto_denoise=False, suppress_water_vapor=False))

    model = calibrate_quantitative_assay(
        cal_specs,
        concs,
        model_id="eva_va_v4",
        analyte_name="VA",
        matrix_name="PE",
        analyte_window_cm1=(1700.0, 1775.0),
        reference_window_cm1=(1430.0, 1505.0),
    )
    # In-domain test at 18 wt%
    y_test = 0.82 * p_host + 0.18 * p_add
    sp_test = condition_spectrum(wn, y_test, auto_denoise=False, suppress_water_vapor=False)
    pred = model.predict(sp_test)
    assert pred.certified_wt_pct is not None
    assert abs(pred.certified_wt_pct - 18.0) < 2.0

    # Extrapolation test at 75 wt%
    y_ext = 0.25 * p_host + 0.75 * p_add
    sp_ext = condition_spectrum(wn, y_ext, auto_denoise=False, suppress_water_vapor=False)
    pred_ext = model.predict(sp_ext)
    assert pred_ext.certified_wt_pct is None or "EXTRAPOLATION" in pred_ext.status.upper() or "OOD" in pred_ext.status.upper()

    # 6 Industrial Process Gauges: PET crystallinity MUST be applicable for PET and blocked for PP
    sp_pet = _make_lorentz_spec(
        [(1715, 0.90, 20), (1410, 0.35, 16), (1340, 0.42, 16), (1245, 0.85, 28), (1098, 0.75, 24), (973, 0.28, 16), (898, 0.22, 16)],
        seed=4210,
    )
    pg_pet = compute_industrial_process_gauges(sp_pet, material_family="PET")
    pet_names = {g.gauge_id for g in pg_pet.applicable_gauges}
    assert "crystallinity_pet" in pet_names

    sp_pp = _make_lorentz_spec([(2950, 0.80, 24), (2918, 0.85, 22), (1456, 0.65, 18), (1376, 0.60, 16), (998, 0.30, 14), (973, 0.32, 14)], seed=4211)
    pg_pp = compute_industrial_process_gauges(sp_pp, material_family="PP")
    pp_names = {g.gauge_id for g in pg_pp.applicable_gauges}
    assert "crystallinity_pet" not in pp_names


# -----------------------------------------------------------------------------
# 5. T18 De Novo Voigt + Exotic Heteroatoms + Plant Provenance Quarantine
# -----------------------------------------------------------------------------

def test_v40_t18_denovo_and_plant_provenance_quarantine() -> None:
    # Sulfone / silane-like exotic heteroatom spectrum (SO2 1320 + 1150, Si-CH3 1260, Si-O-Si 1080/1020)
    sp_exotic = _make_lorentz_spec(
        [(2962, 0.35, 24), (1320, 0.70, 20), (1260, 0.85, 14), (1152, 0.75, 22), (1085, 0.90, 32), (1020, 0.88, 30), (800, 0.72, 22)],
        seed=4300,
    )
    dn = infer_denovo_structure(sp_exotic.wavenumbers, sp_exotic.corrected)
    dn_dict = dn.to_dict()
    assert len(dn.oscillators) >= 5
    el_str = json.dumps(dn_dict).upper()
    assert ("SI" in el_str) or ("SILICON" in el_str) or ("SULFON" in el_str)

    # Plant provenance strict Section A / Section B quarantine
    prov = evaluate_plant_provenance(
        verified_species_or_family="Silicone_PDMS",
        verified_tier="T4_EXACT_SPECIES",
        optical_flags=("RESTSTRAHLEN_SHIFT",),
        lang="vi",
    )
    pdict = prov.to_dict()
    assert len(pdict["section_a_verified_evidence"]) >= 1
    assert len(pdict["section_b_hypotheses"]) >= 1
    assert pdict["section_b_advisory_disclaimer"]


# -----------------------------------------------------------------------------
# 6. T19 Vendor CSV/DPT, 60s Dual-Space Trainer & Blind MCR-ALS
# -----------------------------------------------------------------------------

def test_v40_t19_vendor_dpt_60s_trainer_and_blind_mcr_als(tmp_path: Path) -> None:
    # 6a. European semicolon + comma-decimal .dpt parser
    sp_ref = _make_lorentz_spec(
        [(2968, 0.26, 36), (1774, 0.92, 22), (1505, 0.72, 18), (1226, 0.90, 34), (1162, 0.68, 22)],
        wn_min=600.0, seed=4400,
    )
    dpt_path = tmp_path / "euro_sample.dpt"
    _write_csv_spec(dpt_path, sp_ref, sep=";", decimal=",")
    sp_loaded = load_opus_file(dpt_path, modality="auto")
    assert len(sp_loaded.wavenumbers) >= 1000
    assert float(np.max(sp_loaded.corrected)) > 0.5

    # 6b. 60s Dual-Space Trainer: train exotic custom polymer -> unseen recall + zero hijack on built-in PC
    custom_peaks = [(3075, 0.40, 26), (2238, 0.85, 16), (1615, 0.78, 20), (1440, 0.62, 18), (1110, 0.88, 24), (885, 0.66, 18), (645, 0.52, 16)]
    train_specs = [_make_lorentz_spec(custom_peaks, noise=0.004, seed=4410 + i, name=f"tr_{i}") for i in range(3)]
    unseen_custom = _make_lorentz_spec(custom_peaks, noise=0.008, seed=4499, name="unseen_custom")

    pack = LocalLabPack(lab_name="UnitTestPlant")
    rep = train_custom_material_60s(
        train_specs,
        species_id="custom_nitrile_resin_x",
        family_id="custom_nitrile_resin_x",
        name_en="Custom Nitrile Resin X",
        name_vi="Nhựa Nitrile Tùy Chỉnh X",
        lab_pack=pack,
        auto_register=True,
    )
    assert rep.archetype.species_id == "custom_nitrile_resin_x"
    assert "custom_nitrile_resin_x" in pack.custom_prototypes

    _, dec_unseen = analyze_with_lab_pack(unseen_custom, pack, enable_perturbation_audit=False)
    assert dec_unseen.expert_protocol is not None
    assert dec_unseen.expert_protocol.species_id == "custom_nitrile_resin_x"

    # Must NOT hijack standard Polycarbonate BPA
    sp_pc = _make_lorentz_spec(
        [(2968, 0.26, 36), (1774, 0.92, 22), (1505, 0.72, 18), (1226, 0.90, 34), (1162, 0.68, 22), (1014, 0.50, 18), (830, 0.44, 18)],
        wn_min=600.0, seed=4450,
    )
    _, dec_pc = analyze_with_lab_pack(sp_pc, pack, enable_perturbation_audit=False)
    assert dec_pc.expert_protocol is not None
    assert dec_pc.expert_protocol.species_id == "polycarbonate_bpa"

    # 6c. Library-free Multi-Spot Blind MCR-ALS (SIMPLISMA + NNLS)
    wn = np.linspace(600.0, 3500.0, 1001, dtype=np.float64)
    s1 = 0.9 / (1.0 + ((wn - 1720.0) / 16.0) ** 2) + 0.7 / (1.0 + ((wn - 1250.0) / 20.0) ** 2)
    s2 = 0.9 / (1.0 + ((wn - 2918.0) / 18.0) ** 2) + 0.8 / (1.0 + ((wn - 1468.0) / 14.0) ** 2)
    spots = []
    for idx, frac in enumerate([0.92, 0.70, 0.45, 0.22, 0.08]):
        ymix = frac * s1 + (1.0 - frac) * s2
        spots.append(condition_spectrum(wn, ymix, auto_denoise=False, suppress_water_vapor=False, metadata={"sample_name": f"spot_{idx}"}))
    comp_specs, mcr_rep = unmix_multispot_blind_mcr_als(spots, n_components=2)
    assert len(comp_specs) == 2
    assert mcr_rep.explained_variance_pct > 94.0
    recovered_peaks = {round(pk) for pks in mcr_rep.top_component_peaks_cm1 for pk in pks}
    assert any(abs(p - 1720.0) <= 10.0 for p in recovered_peaks)
    assert any(abs(p - 2918.0) <= 10.0 for p in recovered_peaks)
    assert all(min(c) >= -1e-9 for c in mcr_rep.component_spectra)


# -----------------------------------------------------------------------------
# 7. Full-Stack Parity: 15 MCP Tools, CLI, Report 8D, REST /api/v1/*, Web Studio & 4-Lang
# -----------------------------------------------------------------------------

def test_v40_full_stack_parity_mcp_cli_report8d_rest_studio_and_4lang(tmp_path: Path) -> None:
    assert ENGINE_VERSION == "4.2.0"
    assert SCHEMA_VERSION == "spectra-axiom.v1"
    assert verify_4lang_completeness() == {}

    # 7a. 15 MCP Tools registered & executable via JSON-RPC
    assert len(MCP_TOOLS) == 15
    tool_names = {t["name"] for t in MCP_TOOLS}
    expected_new = {
        "analyze_optical_field",
        "evaluate_golden_lot_qc",
        "compute_process_gauges",
        "evaluate_plant_provenance_8d",
        "unmix_multispot_mcr_als",
        "train_custom_material_60s",
    }
    assert expected_new.issubset(tool_names)

    # Prepare workspace sample CSVs for MCP, CLI & REST
    sp_pc = _make_lorentz_spec(
        [(2968, 0.26, 36), (1774, 0.92, 22), (1505, 0.72, 18), (1226, 0.90, 34), (1162, 0.68, 22), (1014, 0.50, 18), (830, 0.44, 18)],
        wn_min=600.0, seed=4500, name="pc_sample",
    )
    pc_csv = tmp_path / "pc_sample.csv"
    _write_csv_spec(pc_csv, sp_pc)

    ref_dir = tmp_path / "refs"
    ref_dir.mkdir()
    for i in range(4):
        sp_r = _make_lorentz_spec(
            [(2968, 0.26, 36), (1774, 0.92, 22), (1505, 0.72, 18), (1226, 0.90, 34)],
            wn_min=600.0, noise=0.003, seed=4510 + i, name=f"r_{i}",
        )
        _write_csv_spec(ref_dir / f"r_{i}.csv", sp_r)

    spot_paths = []
    wn_m = np.linspace(600.0, 3500.0, 801, dtype=np.float64)
    a_m = 0.9 / (1.0 + ((wn_m - 1720.0) / 16.0) ** 2)
    b_m = 0.9 / (1.0 + ((wn_m - 2918.0) / 18.0) ** 2)
    for i, f in enumerate([0.85, 0.50, 0.15]):
        sp_m = condition_spectrum(wn_m, f * a_m + (1.0 - f) * b_m, auto_denoise=False, suppress_water_vapor=False)
        fp_m = tmp_path / f"spot_{i}.csv"
        _write_csv_spec(fp_m, sp_m)
        spot_paths.append(fp_m)

    def _mcp_call(name: str, args: dict) -> dict:
        resp = handle_mcp_message({"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": name, "arguments": args}})
        assert resp is not None and "result" in resp, f"MCP {name} failed: {resp}"
        return json.loads(resp["result"]["content"][0]["text"])

    r_opt = _mcp_call("analyze_optical_field", {"file_path": str(pc_csv)})
    assert "field_optics" in r_opt
    r_gl = _mcp_call("evaluate_golden_lot_qc", {"reference_dir": str(ref_dir), "test_file_path": str(pc_csv), "use_irls_emsc": True})
    assert r_gl["golden_lot"]["use_irls_emsc"] is True
    r_pg = _mcp_call("compute_process_gauges", {"file_path": str(pc_csv), "material_family": "PC"})
    assert "process_gauges" in r_pg
    r_prov = _mcp_call("evaluate_plant_provenance_8d", {"verified_species_or_family": "Silicone_PDMS"})
    assert len(r_prov["plant_provenance"]["section_b_hypotheses"]) >= 1
    r_mcr = _mcp_call("unmix_multispot_mcr_als", {"spot_paths": [str(p) for p in spot_paths], "n_components": 2})
    assert r_mcr["blind_mcr_als"]["n_components"] == 2
    pack_out = tmp_path / "mcp_trained_pack.json"
    r_tr = _mcp_call(
        "train_custom_material_60s",
        {"spectrum_paths": [str(ref_dir / "r_0.csv"), str(ref_dir / "r_1.csv")], "material_name": "Plant Resin Z", "pack_out_path": str(pack_out)},
    )
    assert r_tr["trained_species_id"] == "custom_plant_resin_z"
    assert pack_out.exists()

    # 7b. CLI v4.0 flags round-trip
    assert cli_main([str(pc_csv), "--precision-profile", "strict_99", "--json"]) == 0
    assert cli_main(["--train-60s", str(ref_dir / "r_0.csv"), str(ref_dir / "r_1.csv"), "--material-name", "CLI Resin", "--json"]) == 0
    assert cli_main(["--mcr-als", *[str(p) for p in spot_paths], "--blind-mcr-v4", "--json"]) == 0

    # 7c. Report 8D HTML v4.0 badges + strict XSS escaping
    from dataclasses import asdict as _asdict
    l1_pc = evaluate_level1_rules(sp_pc)
    _, dec_pc = analyze_spectrum_full(sp_pc, precision_profile="strict_99")
    html_8d = generate_8d_report_html(
        mode="single",
        payload={
            "level1": _asdict(l1_pc),
            "decision": _asdict(dec_pc),
            "precision_profile": "strict_99",
            "sample_meta": {"nc_filter_stripped": True, "nc_filter_fraction": 0.42},
            "field_optics": r_opt["field_optics"],
            "golden_lot": r_gl["golden_lot"]["decisions"][0],
            "plant_provenance": r_prov["plant_provenance"],
        },
        meta=Report8DMetadata(
            case_id="<script>alert(1)</script>",
            analyst="QC_Bot",
            lot_number="Line-A",
        ),
        lang="vi",
    )
    assert "<script>alert(1)</script>" not in html_8d
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in html_8d
    assert "strict_99" in html_8d
    assert "NC Membrane Filter Stripped" in html_8d
    assert "Field Optics Conditioning" in html_8d
    assert "Golden-Lot Incoming QC" in html_8d

    # 7d. REST /api/v1/* live round-trip on ephemeral localhost port
    server = create_server("127.0.0.1", 0, allowed_root=tmp_path)
    port = server.server_address[1]
    th = threading.Thread(target=server.serve_forever, daemon=True)
    th.start()
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/v1/health", timeout=5) as resp:
            health = json.loads(resp.read().decode("utf-8"))
        assert health["engine_version"] == "4.2.0"
        assert "POST /api/v1/field_optics" in health["endpoints"]
        assert "POST /api/v1/train_60s" in health["endpoints"]

        def _post(ep: str, payload: dict) -> dict:
            req = urllib.request.Request(
                f"http://127.0.0.1:{port}{ep}",
                data=json.dumps(payload).encode("utf-8"),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=15) as r:
                assert r.status == 200
                return json.loads(r.read().decode("utf-8"))

        b64_pc = base64.b64encode(pc_csv.read_bytes()).decode("ascii")
        a_res = _post("/api/v1/analyze", {"filename": "pc_sample.csv", "content_b64": b64_pc, "precision_profile": "strict_99", "auto_strip_nc_filter": True})
        assert a_res["engine_version"] == "4.2.0"
        assert _post("/api/v1/field_optics", {"file_path": str(pc_csv)})["field_optics"]["modality"]
        assert _post("/api/v1/process_gauges", {"file_path": str(pc_csv), "material_family": "PC"})["process_gauges"]
        assert _post("/api/v1/golden_lot", {"reference_dir": str(ref_dir), "test_file_paths": [str(pc_csv)], "use_irls_emsc": True})["golden_lot"]["use_irls_emsc"] is True
        assert _post("/api/v1/plant_provenance", {"verified_species_or_family": "Silicone_PDMS"})["plant_provenance"]["section_b_hypotheses"]
        assert _post("/api/v1/blind_mcr_als", {"file_paths": [str(p) for p in spot_paths], "n_components": 2})["mcr_als"]["n_components"] == 2
        tr_http = _post("/api/v1/train_60s", {"material_name": "HTTP Resin", "file_paths": [str(ref_dir / "r_0.csv"), str(ref_dir / "r_1.csv")]})
        assert tr_http["ok"] is True
        assert tr_http["trained_species_id"] == "custom_http_resin"
    finally:
        server.shutdown()
        server.server_close()

    # 7e. Offline Web Studio HTML v4.2 parity, strict CSP & 0 external URLs
    repo_root = Path(__file__).resolve().parent.parent
    studio_txt = (repo_root / "web" / "spectra-axiom-studio.html").read_text(encoding="utf-8")
    assert "v4.2.0" in studio_txt
    assert "ABI 10400" in studio_txt
    assert "precisionSel" in studio_txt
    assert "chkNcStrip" in studio_txt
    assert "default-src 'none'" in studio_txt
    ext_urls = re.findall(r"https?://[^\s'\"<>]+", studio_txt)
    assert ext_urls == [], f"Studio HTML must have 0 external URLs; found {ext_urls}"
