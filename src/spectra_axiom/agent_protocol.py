"""Stage 6 — Standardized Multi-Agent JSON Protocol (`spectra-axiom.v1`), Headless Batch Runner & Pure-Stdlib MCP Stdio Server.

Provides deterministic, machine-verifiable JSON contracts so external AI agents, LIMS pipelines,
and headless QC automation can invoke Spectra-Axiom via:
  1. Fixed versioned JSON envelope (`schema_version = "spectra-axiom.v1"`).
  2. Headless folder batch analysis (`--batch-dir <dir> --output-json <out.json> [--report-8d-dir <dir>]`).
  3. Zero-dependency Model Context Protocol (MCP) JSON-RPC 2.0 stdio server (`--mcp-stdio`)
     exposing 6 scientific tools (`analyze_spectrum`, `batch_analyze_folder`, `audit_corpus_folder`,
     `subtract_reference`, `compare_spectra`, `kk_recover_spectrum`).
"""

from __future__ import annotations

from collections import Counter
from dataclasses import asdict
from datetime import datetime, timezone
import json
from pathlib import Path
import re
import sys
from typing import Any, BinaryIO, Sequence

from spectra_axiom.corpus_audit import (
    _SUPPORTED_EXTENSIONS,
    audit_corpus_directory,
    corpus_audit_to_dict,
)
from spectra_axiom.epistemic_engine import ExpertProtocolReport
from spectra_axiom.frontier_physics import recover_kramers_kronig_dispersion
from spectra_axiom.lab_tools import compare_spectra, subtract_reference_spectrum
from spectra_axiom.local_adaptation import (
    LocalLabPack,
    analyze_with_lab_pack,
    load_lab_pack,
)
from spectra_axiom.opus_io import Spectrum, load_opus_file
from spectra_axiom.report_8d import Report8DMetadata, compute_sha256, generate_8d_report_html
from spectra_axiom.rules_l1 import Level1Report
from spectra_axiom.denovo_physics import infer_denovo_structure
from spectra_axiom.maxwell_tomography import (
    analyze_hyperspectral_fpa,
    generate_synthetic_fpa_cube,
    invert_atr_optical_constants,
    make_lorentz_optical_constants,
    run_virtual_microtome_dual_crystal,
)
from spectra_axiom.native_bridge import c_fresnel_2layer_forward, native_backend_info
from spectra_axiom.unmix import (
    ArchetypeAtom,
    HierarchicalDecision,
    build_default_physics_basis,
)


SCHEMA_VERSION = "spectra-axiom.v1"
ENGINE_VERSION = "4.2.0"
MCP_PROTOCOL_VERSION = "2024-11-05"
MAX_MCP_MESSAGE_BYTES = 16 * 1024 * 1024


def build_agent_envelope(
    spec: Spectrum,
    l1_report: Level1Report,
    decision: HierarchicalDecision,
    *,
    sample_name: str = "",
    file_path: str | Path | None = None,
    lab_pack_name: str | None = None,
    precision_profile: str = "strict_99",
) -> dict[str, Any]:
    """Serialize a full Stage 1-5 analysis into the fixed versioned `spectra-axiom.v1` JSON contract."""
    ep: ExpertProtocolReport | None = decision.expert_protocol
    fp_str = str(file_path) if file_path is not None else ""
    sha256_hex: str | None = None
    if fp_str and Path(fp_str).is_file():
        sha256_hex = compute_sha256(Path(fp_str).read_bytes())
    elif spec.metadata.get("source_sha256"):
        sha256_hex = str(spec.metadata["source_sha256"])
    s_name = sample_name or (Path(fp_str).name if fp_str else str(spec.metadata.get("sample_name", "spectrum")))

    forensics_block: dict[str, Any] = {}
    if decision.forensics is not None:
        fr = decision.forensics
        forensics_block = {
            "quality_grade": fr.quality_grade,
            "raw_snr": round(float(fr.raw_snr), 2),
            "max_raw_absorbance": round(float(fr.max_raw_absorbance), 4),
            "min_raw_absorbance": round(float(fr.min_raw_absorbance), 4),
            "dispersive_distortion": bool(fr.dispersive_distortion),
            "ir_inactive_suspect": bool(fr.ir_inactive_suspect),
            "low_snr_unreliable": bool(fr.low_snr_unreliable),
            "water_vapor_interference": bool(fr.water_vapor_interference),
            "negative_artifact": bool(fr.negative_artifact),
            "detector_cutoff_cm1": round(float(spec.min_wn), 1),
        }

    comp_block: dict[str, Any] | None = None
    verdict_block: dict[str, Any] = {}
    falsification_block: list[dict[str, Any]] = []
    top_cands_block: list[dict[str, Any]] = []
    blind_spots_block: list[dict[str, Any]] = []
    next_exp_block: list[dict[str, Any]] = []
    novel_sketch_block: dict[str, Any] = {}

    if ep is not None:
        if ep.composite_hypothesis is not None:
            ch = ep.composite_hypothesis
            comp_block = {
                "n_components": ch.n_components,
                "components": ch.components,
                "primary_species_id": ch.primary_species_id,
                "primary_family_id": ch.primary_family_id,
                "secondary_species_id": ch.secondary_species_id,
                "secondary_family_id": ch.secondary_family_id,
                "tertiary_species_id": ch.tertiary_species_id,
                "tertiary_family_id": ch.tertiary_family_id,
                "resolved_peaks_cm1": ch.resolved_peaks_cm1,
                "joint_peak_coverage": ch.joint_peak_coverage,
                "residual_max_unexp_h": ch.residual_max_unexp_h,
                "composite_score": ch.composite_score,
                "explanation_vi": ch.explanation_vi,
                "explanation_en": ch.explanation_en,
            }
        verdict_block = {
            "verdict_tier": ep.verdict_tier,
            "verdict_tier_vi": ep.verdict_tier_vi,
            "verdict_label_vi": ep.verdict_label_vi,
            "verdict_label_en": ep.verdict_label_en,
            "family_id": ep.family_id,
            "species_id": ep.species_id,
            "subclass_id": ep.subclass_id,
            "calibrated_reliability": ep.calibrated_reliability,
            "reliability_band": ep.reliability_band,
            "precision_profile": precision_profile,
            "should_abstain": ep.should_abstain,
            "abstention_explanation_vi": ep.abstention_explanation_vi,
            "abstention_explanation_en": ep.abstention_explanation_en,
            "self_error_detected": ep.self_error_detected,
            "fragility_score": ep.fragility_score,
            "plasticized_pvc_cutoff_alert": ep.plasticized_pvc_cutoff_alert,
            "kk_shadow_recovered": ep.kk_shadow_recovered,
            "kk_phase_deg": ep.kk_phase_deg,
            "kk_neg_reduction_pct": ep.kk_neg_reduction_pct,
            "name": ep.identified_name,
            "evidence_bands": list(ep.evidence_bands),
            "closest_rival": ep.closest_rival,
            "separating_band": ep.separating_band,
            "mixture_components": list(ep.mixture_components),
            "engine_source": ep.engine_source,
        }
        falsification_block = [
            {
                "check_id": fc.check_id,
                "status": fc.status,
                "metric_value": fc.metric_value,
                "title_vi": fc.title_vi,
                "title_en": fc.title_en,
                "detail_vi": fc.detail_vi,
                "detail_en": fc.detail_en,
            }
            for fc in ep.falsification_checks
        ]
        top_cands_block = list(ep.top_candidates[:5])
        blind_spots_block = list(ep.blind_spots)
        next_exp_block = [
            {
                "priority": nx.priority,
                "action_vi": nx.action_vi,
                "action_en": nx.action_en,
                "rationale_vi": nx.rationale_vi,
                "rationale_en": nx.rationale_en,
            }
            for nx in ep.next_experiments
        ]
        novel_sketch_block = {
            "organic_vs_inorganic": ep.novel_sketch.organic_vs_inorganic,
            "observed_moieties_vi": ep.novel_sketch.observed_moieties_vi,
            "observed_moieties_en": ep.novel_sketch.observed_moieties_en,
            "unexplained_peaks": ep.novel_sketch.unexplained_peaks,
            "sketch_summary_vi": ep.novel_sketch.sketch_summary_vi,
            "sketch_summary_en": ep.novel_sketch.sketch_summary_en,
        }

    return {
        "schema_version": SCHEMA_VERSION,
        "engine_version": ENGINE_VERSION,
        "generated_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "lab_pack": lab_pack_name,
        "sample": {
            "name": s_name,
            "file_path": fp_str,
            "sha256": sha256_hex,
            "modality": spec.modality,
            "min_wn": round(float(spec.min_wn), 1),
            "max_wn": round(float(spec.max_wn), 1),
            "n_points": int(spec.wavenumbers.size),
            "raw_snr": round(float(spec.raw_snr), 2),
            "nc_filter_stripped": bool(getattr(spec, "nc_filter_stripped", False)),
            "nc_filter_drowned": bool(getattr(spec, "nc_filter_drowned", False)),
            "nc_filter_fraction": round(float(getattr(spec, "nc_filter_fraction", 0.0)), 4),
        },
        "name": ep.identified_name if ep is not None else None,
        "evidence_bands": list(ep.evidence_bands) if ep is not None else [],
        "closest_rival": ep.closest_rival if ep is not None else None,
        "separating_band": ep.separating_band if ep is not None else None,
        "mixture_components": list(ep.mixture_components) if ep is not None else [],
        "library_status": (
            ep.library_status
            if (ep is not None and ep.library_status)
            else __import__("spectra_axiom.library", fromlist=["library_status"]).library_status()
        ),
        "verdict": verdict_block,
        "composite_hypothesis": comp_block,
        "falsification_checks": falsification_block,
        "top_candidates": top_cands_block,
        "blind_spots": blind_spots_block,
        "next_experiments": next_exp_block,
        "novel_sketch": novel_sketch_block,
        "forensics": forensics_block,
        "unmix": {
            "decision_level": decision.decision_level,
            "explained_r2": round(float(decision.residual.explained_r2), 4),
            "unexplained_peak_ratio": round(float(decision.residual.unexplained_peak_ratio), 4),
            "disposition": decision.residual.disposition,
            "components": [
                {
                    "slot_id": c.slot_id,
                    "material_label": c.material_label,
                    "weight_fraction": round(float(c.weight_fraction), 4),
                    "marginal_r2": round(float(c.marginal_r2), 4),
                    "shift_cm1": round(float(c.shift_cm1), 2),
                }
                for c in decision.components
            ],
        },
        "level1_present_groups": [
            {
                "group_id": g.group_id,
                "label": g.label,
                "confidence": round(float(g.confidence), 3),
                "truncated_verification": bool(g.truncated_verification),
            }
            for g in l1_report.present_groups
        ],
    }


def analyze_file_to_envelope(
    file_path: str | Path,
    *,
    modality: str = "auto",
    lab_pack: LocalLabPack | None = None,
    basis: Sequence[ArchetypeAtom] | None = None,
    enable_perturbation_audit: bool = True,
    precision_profile: str = "strict_99",
    auto_strip_nc_filter: bool = True,
) -> dict[str, Any]:
    """Load an FTIR spectrum from disk and return its versioned `spectra-axiom.v1` JSON envelope."""
    fp = Path(file_path)
    spec = load_opus_file(fp, modality=modality, auto_strip_nc_filter=auto_strip_nc_filter)
    l1, dec = analyze_with_lab_pack(
        spec,
        lab_pack,
        basis=basis,
        enable_perturbation_audit=enable_perturbation_audit,
        precision_profile=precision_profile,
    )
    return build_agent_envelope(
        spec,
        l1,
        dec,
        sample_name=fp.name,
        file_path=fp,
        lab_pack_name=lab_pack.lab_name if lab_pack is not None else None,
        precision_profile=precision_profile,
    )


def batch_analyze_directory(
    input_dir: str | Path,
    *,
    output_json: str | Path | None = None,
    report_8d_dir: str | Path | None = None,
    lab_pack: LocalLabPack | None = None,
    basis: Sequence[ArchetypeAtom] | None = None,
    modality: str = "auto",
    recursive: bool = True,
    enable_perturbation_audit: bool = True,
    precision_profile: str = "strict_99",
    auto_strip_nc_filter: bool = True,
) -> dict[str, Any]:
    """Headless batch analysis across a folder of FTIR files with optional JSON & 8D HTML output."""
    root = Path(input_dir)
    if not root.is_dir():
        raise FileNotFoundError(f"Input directory not found: {root}")

    phys_basis = list(basis) if basis is not None else build_default_physics_basis()
    root_resolved = root.resolve()
    pattern = "**/*" if recursive else "*"
    files = sorted(
        p for p in root.glob(pattern)
        if p.is_file()
        and p.suffix.lower() in _SUPPORTED_EXTENSIONS
        and p.resolve().is_relative_to(root_resolved)
    )

    if report_8d_dir is not None:
        report_8d_root = Path(report_8d_dir).resolve()
        report_8d_root.mkdir(parents=True, exist_ok=True)
    else:
        report_8d_root = None

    envelopes: list[dict[str, Any]] = []
    errors: list[dict[str, str]] = []
    tier_counts: Counter[str] = Counter()
    kk_count = 0
    composite_count = 0
    self_error_count = 0

    for fp in files:
        try:
            spec = load_opus_file(fp, modality=modality, auto_strip_nc_filter=auto_strip_nc_filter)
            l1, dec = analyze_with_lab_pack(
                spec,
                lab_pack,
                basis=phys_basis,
                enable_perturbation_audit=enable_perturbation_audit,
                precision_profile=precision_profile,
            )
            env = build_agent_envelope(
                spec,
                l1,
                dec,
                sample_name=str(fp.relative_to(root)),
                file_path=fp,
                lab_pack_name=lab_pack.lab_name if lab_pack is not None else None,
                precision_profile=precision_profile,
            )
            ep = dec.expert_protocol
            if ep is not None:
                tier_counts[ep.verdict_tier] += 1
                if ep.kk_shadow_recovered:
                    kk_count += 1
                if ep.composite_hypothesis is not None and ep.verdict_tier == "T3_COMPOSITE_BLEND":
                    composite_count += 1
                if ep.self_error_detected:
                    self_error_count += 1
            if report_8d_root is not None:
                from spectra_axiom.gui_app import _build_plot_payload

                raw_rel = str(fp.relative_to(root)).replace("/", "__").replace("\\", "__").replace(".", "_")
                safe_stem = re.sub(r"[^A-Za-z0-9_.-]+", "_", raw_rel).strip("._") or "spectrum"
                html_path = (report_8d_root / f"{safe_stem}_8D.html").resolve()
                if not html_path.is_relative_to(report_8d_root):
                    raise ValueError(f"Unsafe 8D output path for {fp.name}")
                meta = Report8DMetadata(
                    case_id=f"BATCH-{fp.stem}",
                    part_name=fp.name,
                    analyst="Spectra-Axiom Headless Batch",
                    source_filename=fp.name,
                    source_sha256=env["sample"]["sha256"] or "",
                )
                payload_8d = {
                    "filename": fp.name,
                    "level1": asdict(l1),
                    "decision": asdict(dec),
                    "plot": _build_plot_payload(spec, dec.components, phys_basis),
                    "sample_meta": env["sample"],
                    "precision_profile": precision_profile,
                }
                html_str = generate_8d_report_html(mode="single", payload=payload_8d, meta=meta)
                html_path.write_text(html_str, encoding="utf-8")
                env["report_8d_html"] = str(html_path)
            envelopes.append(env)
        except Exception as exc:
            errors.append({"file_path": str(fp), "error": f"{type(exc).__name__}: {exc}"})

    actionable = sum(
        tier_counts[t] for t in ("T4_EXACT_SPECIES", "T3_POLYMER_FAMILY", "T3_COMPOSITE_BLEND")
    )
    payload: dict[str, Any] = {
        "schema_version": SCHEMA_VERSION,
        "engine_version": ENGINE_VERSION,
        "generated_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "input_dir": str(root),
        "lab_pack": lab_pack.lab_name if lab_pack is not None else None,
        "precision_profile": precision_profile,
        "summary": {
            "total_files": len(files),
            "succeeded": len(envelopes),
            "failed": len(errors),
            "actionable_count": actionable,
            "actionable_pct": round(100.0 * actionable / max(len(envelopes), 1), 1),
            "tier_counts": dict(tier_counts),
            "composite_blend_count": composite_count,
            "kk_shadow_recovered_count": kk_count,
            "self_error_caught_count": self_error_count,
        },
        "results": envelopes,
        "errors": errors,
    }
    if output_json is not None:
        out_p = Path(output_json)
        out_p.parent.mkdir(parents=True, exist_ok=True)
        out_p.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    return payload


# ---------------------------------------------------------------------------
# Pure-Stdlib MCP JSON-RPC 2.0 Stdio Server (15 Scientific FTIR Tools — v4.0)
# ---------------------------------------------------------------------------
MCP_TOOLS: list[dict[str, Any]] = [
    {
        "name": "analyze_spectrum",
        "description": (
            "Analyze a single FTIR spectrum file (.0-.9 Bruker OPUS, CSV, TSV, TXT, DPT, JCAMP-DX, SPA, SPC, SP) "
            "using Spectra-Axiom v4.0 Dual-Space Mondrian Conformal physics (68 archetypes, C11 ABI 10400), "
            "adaptive NC membrane filter stripping, 4-way self-falsification, 2/3-component peeling, and Auto-KK."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "file_path": {"type": "string", "description": "Absolute or relative path to the FTIR spectrum file."},
                "modality": {"type": "string", "default": "auto", "description": "Optical modality (auto, diamond_atr, ge_atr, znse_atr, transmission, micro_mct)."},
                "lab_pack_path": {"type": "string", "description": "Optional path to a LocalLabPack JSON file."},
                "precision_profile": {"type": "string", "default": "strict_99", "enum": ["strict_99", "consensus"], "description": "Dual-Space Conformal operating profile."},
                "auto_strip_nc_filter": {"type": "boolean", "default": True, "description": "Automatically detect and strip Nitrocellulose (NC) membrane filter bands."},
            },
            "required": ["file_path"],
        },
    },
    {
        "name": "batch_analyze_folder",
        "description": "Batch-analyze all FTIR spectra in a folder and return aggregate tier statistics plus per-sample spectra-axiom.v1 envelopes.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "folder_path": {"type": "string", "description": "Directory containing FTIR files."},
                "output_json": {"type": "string", "description": "Optional output JSON path."},
                "report_8d_dir": {"type": "string", "description": "Optional folder to emit standalone 8D HTML reports."},
                "lab_pack_path": {"type": "string", "description": "Optional LocalLabPack JSON path."},
                "precision_profile": {"type": "string", "default": "strict_99", "enum": ["strict_99", "consensus"]},
                "auto_strip_nc_filter": {"type": "boolean", "default": True},
                "recursive": {"type": "boolean", "default": True},
            },
            "required": ["folder_path"],
        },
    },
    {
        "name": "audit_corpus_folder",
        "description": "Run Stage 5.3 Corpus Label-Hygiene Audit on a folder of FTIR spectra to detect misfiled labels, OOD materials, hidden composites, exact duplicates, and detector cutoff risks.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "folder_path": {"type": "string", "description": "Directory of labeled FTIR spectra."},
                "duplicate_cosine_threshold": {"type": "number", "default": 0.9995},
            },
            "required": ["folder_path"],
        },
    },
    {
        "name": "subtract_reference",
        "description": "Manual two-spectrum (1-vs-1) inspection only (NOT a lot pass/fail verdict; use evaluate_golden_lot_qc for multi-sample lot QC): physically subtract a known reference spectrum from a mixture spectrum using non-negative Beer-Lambert scaling and identify the residual.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "mixture_path": {"type": "string", "description": "Path to the mixture/contaminated spectrum."},
                "reference_path": {"type": "string", "description": "Path to the pure reference spectrum to subtract."},
                "modality": {"type": "string", "default": "auto"},
                "lab_pack_path": {"type": "string", "description": "Optional LocalLabPack JSON path."},
            },
            "required": ["mixture_path", "reference_path"],
        },
    },
    {
        "name": "compare_spectra",
        "description": "Manual two-spectrum (1-vs-1) comparison only (NOT a lot pass/fail verdict; uncalibrated 1-vs-1 cross-lot FPR is 63-96% — use evaluate_golden_lot_qc for multi-sample lot acceptance): compare two FTIR spectra for cosine similarity, first-derivative correlation, and localized peak differences.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "path_a": {"type": "string", "description": "Path to spectrum A (reference)."},
                "path_b": {"type": "string", "description": "Path to spectrum B (sample)."},
                "modality": {"type": "string", "default": "auto"},
            },
            "required": ["path_a", "path_b"],
        },
    },
    {
        "name": "kk_recover_spectrum",
        "description": "Apply Hilbert-transform Kramers-Kronig dispersion phase recovery to a derivative-like / carbon-black specularly distorted FTIR spectrum.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "file_path": {"type": "string", "description": "Path to the dispersive FTIR spectrum."},
                "modality": {"type": "string", "default": "auto"},
            },
            "required": ["file_path"],
        },
    },
    {
        "name": "optical_invert_spectrum",
        "description": "Exact Bertie-Eysel / Yamamoto-Ishida complex reflection-phase Kramers-Kronig ATR inversion (C11 core) into true optical constants n(nu), k(nu), eps'(nu), eps''(nu), and LO phonon loss function Im(-1/eps).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "file_path": {"type": "string", "description": "Path to ATR FTIR spectrum (.0/.1/.2/.jdx)."},
                "crystal": {"type": "string", "default": "diamond", "description": "ATR crystal (diamond, ge, znse, si)."},
                "theta_deg": {"type": "number", "default": 45.0},
                "n_inf": {"type": "number", "default": 1.50},
            },
            "required": ["file_path"],
        },
    },
    {
        "name": "denovo_physics_infer",
        "description": "First-principles Wilson-GF multi-oscillator Voigt deconvolution (C11), Hooke bond force constants k_eff (N/m), Badger-Bauer H-bond enthalpy, aromatic substitution symmetry, expanded heteroatom motifs (azide/alkyne/borate), and Analysis-by-Synthesis De Novo SMILES hypotheses.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "file_path": {"type": "string", "description": "Path to FTIR spectrum (.0/.1/.2/.jdx)."},
                "modality": {"type": "string", "default": "auto"},
                "top_k": {"type": "integer", "default": 4},
            },
            "required": ["file_path"],
        },
    },
    {
        "name": "virtual_microtome_demo",
        "description": "Run exact 2x2 Abeles complex thin-film 3D Virtual Microtome depth stratigraphy (dual-crystal Ge + Diamond) and/or 64x64 OpenMP FPA hyperspectral chemical imaging benchmark.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "true_thickness_um": {"type": "number", "default": 0.35},
                "include_fpa": {"type": "boolean", "default": True},
            },
        },
    },
    {
        "name": "analyze_optical_field",
        "description": "v4.0 Field-Ready Optical Physics conditioning: silent-window harmonic Fabry-Perot film de-fringing + thickness gauge, flat-slab ATR-locked RMieS-EMSC scatter correction, and DRIFTS Kubelka-Munk Reststrahlen check.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "file_path": {"type": "string", "description": "Path to FTIR spectrum file."},
                "modality": {"type": "string", "default": "auto"},
                "n_film": {"type": "number", "default": 1.50},
            },
            "required": ["file_path"],
        },
    },
    {
        "name": "evaluate_golden_lot_qc",
        "description": "v4.0 Golden-Lot incoming QC envelope (CV-PCA T2 + Q + Signed GLRT) [NOT_VALIDATED / Chưa kiểm chứng — reference-only screening]. Requires >= 15 OK reference spectra before issuing PASS/WARNING/FAIL; below 15 returns INSUFFICIENT_REFERENCE_SPECTRA with exact additional_spectra_needed.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "reference_dir": {"type": "string", "description": "Folder containing OK reference spectra (>= 15 required before issuing PASS/FAIL; below 15 refuses verdict and reports additional_spectra_needed)."},
                "test_file_path": {"type": "string", "description": "Suspect lot spectrum to screen."},
                "material_name": {"type": "string", "default": "Golden_Lot"},
                "use_irls_emsc": {"type": "boolean", "default": False},
                "min_reference_spectra": {"type": "integer", "default": 15, "description": "Minimum reference spectra required before issuing PASS/FAIL (default: 15)."},
                "lang": {"type": "string", "default": "vi"},
            },
            "required": ["reference_dir", "test_file_path"],
        },
    },
    {
        "name": "compute_process_gauges",
        "description": "v4.0 6 Industrial Process & Cure Gauges (Epoxy, PU NCO, Silicone, UV-Acrylate conversion, Carbonyl Index, and gated PET Crystallinity).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "file_path": {"type": "string", "description": "Path to FTIR spectrum file."},
                "modality": {"type": "string", "default": "auto"},
                "material_family": {"type": "string", "default": ""},
            },
            "required": ["file_path"],
        },
    },
    {
        "name": "evaluate_plant_provenance_8d",
        "description": "v4.0 Split Section A (Verified Spectroscopic Evidence) / Section B (Quarantined Advisory Plant Provenance & Field Verification Checklist) in vi/en/ja/zh.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "verified_species_or_family": {"type": "string", "description": "Verified chemical family or species from Section A."},
                "verified_tier": {"type": "string", "default": "T4_EXACT_SPECIES"},
                "optical_flags": {"type": "array", "items": {"type": "string"}, "default": []},
                "lang": {"type": "string", "default": "vi"},
            },
            "required": ["verified_species_or_family"],
        },
    },
    {
        "name": "unmix_multispot_mcr_als",
        "description": "v4.0 T19 Champion Blind Multi-Spot SIMPLISMA+NNLS MCR-ALS unmixing across >= 2 spatial spot spectra without any reference library.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "spot_paths": {"type": "array", "items": {"type": "string"}, "minItems": 2},
                "n_components": {"type": "integer", "default": 2},
                "modality": {"type": "string", "default": "auto"},
            },
            "required": ["spot_paths"],
        },
    },
    {
        "name": "train_custom_material_60s",
        "description": "v4.0 60s Dual-Space Plant Trainer: train a custom plant material archetype + continuous Dual-Space prototype from >= 3 spectra and persist LocalLabPack JSON v2.0.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "spectrum_paths": {"type": "array", "items": {"type": "string"}, "minItems": 3},
                "material_name": {"type": "string"},
                "pack_out_path": {"type": "string", "description": "Optional LocalLabPack JSON output path."},
                "lab_pack_path": {"type": "string", "description": "Optional existing LocalLabPack JSON to append to."},
                "modality": {"type": "string", "default": "auto"},
            },
            "required": ["spectrum_paths", "material_name"],
        },
    },
]


def _execute_mcp_tool(
    tool_name: str,
    arguments: dict[str, Any],
    default_lab_pack: LocalLabPack | None = None,
) -> dict[str, Any]:
    lp = default_lab_pack
    if arguments.get("lab_pack_path"):
        lp = load_lab_pack(arguments["lab_pack_path"])

    if tool_name == "analyze_spectrum":
        return analyze_file_to_envelope(
            arguments["file_path"],
            modality=str(arguments.get("modality", "auto")),
            lab_pack=lp,
            precision_profile=str(arguments.get("precision_profile", "strict_99")),
            auto_strip_nc_filter=bool(arguments.get("auto_strip_nc_filter", True)),
        )
    if tool_name == "batch_analyze_folder":
        return batch_analyze_directory(
            arguments["folder_path"],
            output_json=arguments.get("output_json"),
            report_8d_dir=arguments.get("report_8d_dir"),
            lab_pack=lp,
            recursive=bool(arguments.get("recursive", True)),
            precision_profile=str(arguments.get("precision_profile", "strict_99")),
            auto_strip_nc_filter=bool(arguments.get("auto_strip_nc_filter", True)),
        )
    if tool_name == "audit_corpus_folder":
        rep = audit_corpus_directory(
            arguments["folder_path"],
            duplicate_cosine_threshold=float(arguments.get("duplicate_cosine_threshold", 0.9995)),
        )
        return {
            "schema_version": SCHEMA_VERSION,
            "engine_version": ENGINE_VERSION,
            "audit": corpus_audit_to_dict(rep),
        }
    if tool_name == "subtract_reference":
        mod = str(arguments.get("modality", "auto"))
        mix_spec = load_opus_file(arguments["mixture_path"], modality=mod)
        ref_spec = load_opus_file(arguments["reference_path"], modality=mod)
        sub_spec, sub_rep = subtract_reference_spectrum(mix_spec, ref_spec)
        l1, dec = analyze_with_lab_pack(sub_spec, lp)
        env = build_agent_envelope(
            sub_spec,
            l1,
            dec,
            sample_name=f"residual({Path(arguments['mixture_path']).name} - {Path(arguments['reference_path']).name})",
            lab_pack_name=lp.lab_name if lp is not None else None,
        )
        return {
            "schema_version": SCHEMA_VERSION,
            "subtraction": {
                "optimal_alpha": round(float(sub_rep.optimal_alpha), 4),
                "optimal_shift_cm1": round(float(sub_rep.optimal_shift_cm1), 2),
                "removed_variance_pct": round(float(sub_rep.removed_variance_pct), 2),
                "over_subtraction_warning": bool(sub_rep.over_subtraction_warning),
                "residual_snr": round(float(sub_rep.residual_snr), 2),
                "summary_vi": sub_rep.summary_vi,
                "manual_comparison_only": bool(sub_rep.manual_comparison_only),
                "lot_qc_applicable": bool(sub_rep.lot_qc_applicable),
                "scope_notice_vi": sub_rep.scope_notice_vi,
                "scope_notice_en": sub_rep.scope_notice_en,
                "top_residual_peaks_cm1": sub_rep.top_residual_peaks_cm1,
            },
            "residual_analysis": env,
        }
    if tool_name == "compare_spectra":
        mod = str(arguments.get("modality", "auto"))
        sp_a = load_opus_file(arguments["path_a"], modality=mod)
        sp_b = load_opus_file(arguments["path_b"], modality=mod)
        cmp = compare_spectra(sp_a, sp_b)
        return {
            "schema_version": SCHEMA_VERSION,
            "comparison": {
                "verdict": cmp.verdict,
                "verdict_vi": cmp.verdict_vi,
                "display_label_vi": cmp.display_label_vi,
                "display_label_en": cmp.display_label_en,
                "summary_vi": cmp.summary_vi,
                "manual_comparison_only": bool(cmp.manual_comparison_only),
                "lot_qc_applicable": bool(cmp.lot_qc_applicable),
                "scope_notice_vi": cmp.scope_notice_vi,
                "scope_notice_en": cmp.scope_notice_en,
                "hybrid_score": round(float(cmp.hybrid_score), 5),
                "global_cosine": round(float(cmp.global_cosine), 5),
                "first_deriv_corr": round(float(cmp.first_deriv_corr), 5),
                "fingerprint_cosine": round(float(cmp.fingerprint_cosine), 5),
                "optimal_shift_cm1": round(float(cmp.optimal_shift_cm1), 2),
                "excess_in_a": cmp.excess_in_a,
                "excess_in_b": cmp.excess_in_b,
            },
        }
    if tool_name == "kk_recover_spectrum":
        mod = str(arguments.get("modality", "auto"))
        sp = load_opus_file(arguments["file_path"], modality=mod)
        rec_spec, kk_rep = recover_kramers_kronig_dispersion(sp)
        l1, dec = analyze_with_lab_pack(rec_spec, lp)
        env = build_agent_envelope(
            rec_spec,
            l1,
            dec,
            sample_name=f"kk_recovered({Path(arguments['file_path']).name})",
            lab_pack_name=lp.lab_name if lp is not None else None,
        )
        return {
            "schema_version": SCHEMA_VERSION,
            "kk_recovery": {
                "applied": bool(kk_rep.applied),
                "optimal_phase_deg": round(float(kk_rep.optimal_phase_deg), 2),
                "before_neg_energy_ratio": round(float(kk_rep.before_neg_energy_ratio), 4),
                "after_neg_energy_ratio": round(float(kk_rep.after_neg_energy_ratio), 4),
                "negative_dip_reduction_pct": round(float(kk_rep.negative_dip_reduction_pct), 2),
                "peak_shift_restored_cm1": round(float(kk_rep.peak_shift_restored_cm1), 2),
                "summary_vi": kk_rep.summary_vi,
            },
            "recovered_analysis": env,
        }
    if tool_name == "optical_invert_spectrum":
        sp = load_opus_file(arguments["file_path"], modality="auto")
        res = invert_atr_optical_constants(
            sp.wavenumbers,
            sp.raw_absorbance if sp.raw_absorbance is not None else sp.absorbance,
            crystal=str(arguments.get("crystal", "diamond")),
            theta_deg=float(arguments.get("theta_deg", 45.0)),
            n_inf=float(arguments.get("n_inf", 1.50)),
        )
        return {
            "schema_version": SCHEMA_VERSION,
            "engine_version": ENGINE_VERSION,
            "sample_name": Path(arguments["file_path"]).name,
            "optical_constants": res.to_summary_dict(),
        }
    if tool_name == "denovo_physics_infer":
        sp = load_opus_file(arguments["file_path"], modality=str(arguments.get("modality", "auto")))
        dn = infer_denovo_structure(
            sp.wavenumbers,
            sp.absorbance,
            top_k=int(arguments.get("top_k", 4)),
        )
        return {
            "schema_version": SCHEMA_VERSION,
            "engine_version": ENGINE_VERSION,
            "sample_name": Path(arguments["file_path"]).name,
            "denovo_physics": dn.to_dict(),
        }
    if tool_name == "virtual_microtome_demo":
        import numpy as np

        d_true = float(arguments.get("true_thickness_um", 0.35))
        wn = np.linspace(400.0, 4000.0, 512)
        na, ka = make_lorentz_optical_constants(wn, 1.41, [(1260.0, 18.0, 0.03), (1022.0, 46.0, 0.12), (798.0, 26.0, 0.08)])
        nb, kb = make_lorentz_optical_constants(wn, 1.58, [(1774.0, 24.0, 0.06), (1505.0, 20.0, 0.04), (1226.0, 38.0, 0.11)])
        og, _ = c_fresnel_2layer_forward(wn, na, ka, nb, kb, d_true, 4.00, 45.0)
        od, _ = c_fresnel_2layer_forward(wn, na, ka, nb, kb, d_true, 2.417, 45.0)
        tomo = run_virtual_microtome_dual_crystal(wn, og, od, (na, ka), (nb, kb), "Silicone (PDMS)", "Polycarbonate (PC)")
        out_obj: dict[str, Any] = {
            "schema_version": SCHEMA_VERSION,
            "engine_version": ENGINE_VERSION,
            "native_backend": native_backend_info(),
            "true_thickness_um": d_true,
            "tomography": tomo.to_dict(),
        }
        if bool(arguments.get("include_fpa", True)):
            cube, wn_fpa, basis, species = generate_synthetic_fpa_cube(side=64, n_wn=512)
            fpa = analyze_hyperspectral_fpa(cube, wn_fpa, basis, species)
            out_obj["fpa_64x64"] = fpa.to_summary_dict()
        return out_obj
    if tool_name == "analyze_optical_field":
        from spectra_axiom.optical_field import auto_condition_field_optics

        sp = load_opus_file(arguments["file_path"], modality=str(arguments.get("modality", "auto")))
        _, f_rep = auto_condition_field_optics(sp, n_film=float(arguments.get("n_film", 1.50)))
        return {
            "schema_version": SCHEMA_VERSION,
            "engine_version": ENGINE_VERSION,
            "sample_name": Path(arguments["file_path"]).name,
            "field_optics": f_rep.to_dict(),
        }
    if tool_name == "evaluate_golden_lot_qc":
        from spectra_axiom.lab_tools import evaluate_folder_golden_lot

        min_ref_arg = arguments.get("min_reference_spectra", None)
        gl = evaluate_folder_golden_lot(
            Path(arguments["reference_dir"]),
            material_name=str(arguments.get("material_name", "Golden_Lot")),
            test_files=[Path(arguments["test_file_path"])],
            lang=str(arguments.get("lang", "vi")),
            use_irls_emsc=bool(arguments.get("use_irls_emsc", False)),
            min_reference_spectra=int(min_ref_arg) if min_ref_arg is not None else None,
        )
        return {
            "schema_version": SCHEMA_VERSION,
            "engine_version": ENGINE_VERSION,
            "validation_status": gl["validation_status"],
            "validation_warning_vi": gl["validation_warning_vi"],
            "validation_warning_en": gl["validation_warning_en"],
            "min_reference_spectra": gl["min_reference_spectra"],
            "additional_spectra_needed": gl["additional_spectra_needed"],
            "has_sufficient_references": gl["has_sufficient_references"],
            "golden_lot": gl,
        }
    if tool_name == "compute_process_gauges":
        from spectra_axiom.quant_assay import compute_industrial_process_gauges

        sp = load_opus_file(arguments["file_path"], modality=str(arguments.get("modality", "auto")))
        mat_fam = str(arguments.get("material_family", "")).strip()
        if not mat_fam:
            _, dec_tmp = analyze_with_lab_pack(sp, lp, enable_perturbation_audit=False)
            mat_fam = dec_tmp.level3_material or ""
        pg = compute_industrial_process_gauges(sp, material_family=mat_fam)
        return {
            "schema_version": SCHEMA_VERSION,
            "engine_version": ENGINE_VERSION,
            "sample_name": Path(arguments["file_path"]).name,
            "material_family": mat_fam,
            "process_gauges": pg.to_dict(),
        }
    if tool_name == "evaluate_plant_provenance_8d":
        from spectra_axiom.plant_provenance import evaluate_plant_provenance

        tax = lp.plant_provenance if (lp is not None and lp.plant_provenance is not None) else None
        prov = evaluate_plant_provenance(
            verified_species_or_family=str(arguments["verified_species_or_family"]),
            verified_tier=str(arguments.get("verified_tier", "T4_EXACT_SPECIES")),
            optical_flags=tuple(arguments.get("optical_flags") or ()),
            taxonomy=tax,
            lang=str(arguments.get("lang", "vi")),
        )
        return {
            "schema_version": SCHEMA_VERSION,
            "engine_version": ENGINE_VERSION,
            "plant_provenance": prov.to_dict(),
        }
    if tool_name == "unmix_multispot_mcr_als":
        from spectra_axiom.lab_tools import unmix_multispot_blind_mcr_als

        mod = str(arguments.get("modality", "auto"))
        spots = [load_opus_file(p, modality=mod) for p in arguments["spot_paths"]]
        _, rep = unmix_multispot_blind_mcr_als(spots, n_components=int(arguments.get("n_components", 2)))
        return {
            "schema_version": SCHEMA_VERSION,
            "engine_version": ENGINE_VERSION,
            "blind_mcr_als": rep.to_dict(),
        }
    if tool_name == "train_custom_material_60s":
        from spectra_axiom.local_adaptation import (
            LocalLabPack,
            lab_pack_to_dict,
            save_lab_pack,
            train_custom_material_60s,
        )

        mod = str(arguments.get("modality", "auto"))
        specs = [load_opus_file(p, modality=mod) for p in arguments["spectrum_paths"]]
        m_name = str(arguments["material_name"])
        slug = m_name.lower().replace(" ", "_")
        pack = lp if lp is not None else LocalLabPack(lab_name="plant_local_pack")
        tr_rep = train_custom_material_60s(
            specs,
            species_id=f"custom_{slug}",
            family_id=f"custom_{slug}",
            name_en=m_name,
            name_vi=m_name,
            lab_pack=pack,
            auto_register=True,
        )
        if arguments.get("pack_out_path"):
            save_lab_pack(pack, arguments["pack_out_path"])
        return {
            "schema_version": SCHEMA_VERSION,
            "engine_version": ENGINE_VERSION,
            "trained_species_id": tr_rep.archetype.species_id,
            "n_train_spectra": len(specs),
            "highest_collision_risk": tr_rep.highest_risk,
            "training_report": tr_rep.to_dict(),
            "lab_pack": lab_pack_to_dict(pack),
        }
    raise KeyError(f"Unknown MCP tool: {tool_name}")


def handle_mcp_message(
    request: dict[str, Any],
    *,
    default_lab_pack: LocalLabPack | None = None,
) -> dict[str, Any] | None:
    """Process one MCP JSON-RPC 2.0 request object and return the response (or None for notifications)."""
    req_id = request.get("id")
    method = str(request.get("method", ""))
    params = request.get("params") or {}

    if method == "notifications/initialized" or (req_id is None and method.startswith("notifications/")):
        return None

    try:
        if method == "initialize":
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {
                    "protocolVersion": MCP_PROTOCOL_VERSION,
                    "capabilities": {"tools": {}},
                    "serverInfo": {
                        "name": "spectra-axiom",
                        "version": ENGINE_VERSION,
                        "schemaVersion": SCHEMA_VERSION,
                    },
                },
            }
        if method == "ping":
            return {"jsonrpc": "2.0", "id": req_id, "result": {}}
        if method == "tools/list":
            return {"jsonrpc": "2.0", "id": req_id, "result": {"tools": MCP_TOOLS}}
        if method == "tools/call":
            tool_name = str(params.get("name", ""))
            arguments = params.get("arguments") or {}
            result_obj = _execute_mcp_tool(tool_name, arguments, default_lab_pack=default_lab_pack)
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {
                    "content": [
                        {"type": "text", "text": json.dumps(result_obj, ensure_ascii=False, indent=2)}
                    ],
                    "structuredContent": result_obj,
                    "isError": False,
                },
            }
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "error": {"code": -32601, "message": f"Method not found: {method}"},
        }
    except Exception as exc:
        if method == "tools/call":
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {
                    "content": [{"type": "text", "text": f"Error: {type(exc).__name__}: {exc}"}],
                    "isError": True,
                },
            }
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "error": {"code": -32000, "message": f"{type(exc).__name__}: {exc}"},
        }


def run_mcp_stdio_server(
    *,
    default_lab_pack: LocalLabPack | None = None,
    in_stream: BinaryIO | None = None,
    out_stream: BinaryIO | None = None,
) -> int:
    """Run the pure-stdlib MCP JSON-RPC 2.0 server over stdio (supports newline-JSON & Content-Length framing)."""
    inp = in_stream if in_stream is not None else sys.stdin.buffer
    out = out_stream if out_stream is not None else sys.stdout.buffer

    while True:
        raw_line = inp.readline()
        if not raw_line:
            break
        stripped = raw_line.strip()
        if not stripped:
            continue

        use_content_length = False
        if stripped.lower().startswith(b"content-length:"):
            use_content_length = True
            try:
                length = int(stripped.split(b":", 1)[1].strip())
            except ValueError:
                length = -1
            # Drain remaining headers until blank line
            while True:
                hdr = inp.readline()
                if not hdr or hdr in (b"\r\n", b"\n"):
                    break
            if length <= 0 or length > MAX_MCP_MESSAGE_BYTES:
                if length > 0:
                    # Drain up to cap or reject cleanly without unbounded allocation
                    pass
                err_resp = {
                    "jsonrpc": "2.0",
                    "id": None,
                    "error": {"code": -32700, "message": f"Invalid or oversized Content-Length ({length})."},
                }
                encoded_err = json.dumps(err_resp, ensure_ascii=False).encode("utf-8")
                out.write(f"Content-Length: {len(encoded_err)}\r\n\r\n".encode("ascii") + encoded_err)
                out.flush()
                continue
            body = inp.read(length)
            if not body:
                break
        else:
            if len(stripped) > MAX_MCP_MESSAGE_BYTES:
                err_resp = {
                    "jsonrpc": "2.0",
                    "id": None,
                    "error": {"code": -32700, "message": "Message exceeds maximum allowed size."},
                }
                out.write(json.dumps(err_resp, ensure_ascii=False).encode("utf-8") + b"\n")
                out.flush()
                continue
            body = stripped

        try:
            msg = json.loads(body.decode("utf-8"))
        except Exception as exc:
            resp = {
                "jsonrpc": "2.0",
                "id": None,
                "error": {"code": -32700, "message": f"Parse error: {exc}"},
            }
        else:
            resp = handle_mcp_message(msg, default_lab_pack=default_lab_pack)

        if resp is None:
            continue
        encoded = json.dumps(resp, ensure_ascii=False).encode("utf-8")
        if use_content_length:
            out.write(f"Content-Length: {len(encoded)}\r\n\r\n".encode("ascii") + encoded)
        else:
            out.write(encoded + b"\n")
        out.flush()
    return 0
