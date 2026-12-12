"""Command-line & Green App entry point for Spectra-Axiom v0.4 (Full-Spectrum Forensics, Bilingual Lab & Shift-Elastic NNLS)."""

from __future__ import annotations

import argparse
from dataclasses import asdict
import json
from pathlib import Path

import numpy as np

from spectra_axiom.opus_io import condition_spectrum, load_opus_file
from spectra_axiom.rules_l1 import Level1Report
from spectra_axiom.unmix import (
    HierarchicalDecision,
    analyze_spectrum_full,
    load_basis_json,
)


def make_synthetic_spectrum(
    peaks: list[tuple[float, float, float]],
    *,
    wn_min: float = 400.0,
    wn_max: float = 4000.0,
    step: float = 2.0,
    noise_sigma: float = 0.002,
    baseline_slope: float = 0.04,
    seed: int = 42,
) -> tuple[np.ndarray, np.ndarray]:
    """Synthesize a realistic FTIR absorbance spectrum (Gaussian bands + curved baseline + noise)."""
    rng = np.random.default_rng(seed)
    wn = np.arange(wn_max, wn_min - 0.5 * step, -step)  # Bruker descending order
    y = np.zeros_like(wn)
    for center, height, fwhm in peaks:
        sigma = fwhm / 2.35482
        y += height * np.exp(-0.5 * ((wn - center) / sigma) ** 2)
    x_norm = (wn - wn_min) / max(wn_max - wn_min, 1.0)
    baseline = 0.03 + baseline_slope * (1.0 - x_norm) ** 2
    y += baseline + rng.normal(0.0, noise_sigma, size=wn.size)
    return wn, y


def _format_report(title: str, report: Level1Report, decision: HierarchicalDecision) -> str:
    ax = decision.axioms
    fr = decision.forensics
    mi = decision.microstructure
    lines = [
        f"=== {title} ===",
        f"Modality: {report.modality} | Range: {report.wavenumber_range_cm1[0]}-{report.wavenumber_range_cm1[1]} cm^-1 | sigma_noise: {report.sigma_noise:.5f}",
        f"Decision: [{decision.decision_level}] conf={decision.confidence:.2f} | R^2={decision.residual.explained_r2:.3f} | Nonconformity s={decision.nonconformity_score:.3f} | Residual: {decision.residual.disposition}",
    ]
    if decision.level3_material:
        lines.append(f"  Level 3 Material: {decision.level3_material}")
    if decision.level3_material_vi:
        lines.append(f"  Tên dễ hiểu (VN): {decision.level3_material_vi}")
    if decision.level2_families:
        lines.append(f"  Level 2 Families: {' + '.join(decision.level2_families)}")
    if decision.components:
        comp_strs = [
            f"{c.material_label} [{c.plain_label_vi}] {c.weight_fraction*100:.0f}% (d={c.shift_cm1:+.0f} cm^-1"
            + (f"; {c.peak_pursuit_reason}" if "residual" in c.peak_pursuit_reason else "")
            + ")"
            for c in decision.components
        ]
        lines.append(f"  Unmixed Components: {', '.join(comp_strs)}")
    if decision.abstention_reason:
        lines.append(f"  Abstention/Alert: {decision.abstention_reason}")
    if decision.far_ir_cutoff_warning:
        lines.append("  Warning: Strong edge rise near low-wavenumber cutoff (possible far-IR metal oxide <650 cm^-1).")
    if decision.bom_status != "NOT_PROVIDED":
        lines.append(f"  Post-Hoc BOM: [{decision.bom_status}] {decision.bom_notes}")

    if fr is not None:
        his_txt = ", ".join(fr.his_operations) if fr.his_operations else "None"
        lines.append(
            f"  Stage 1.5 Measurement Forensics: [{fr.quality_grade}] MaxA={fr.max_raw_absorbance:.2f} | MinA={fr.min_raw_absorbance:.3f} | "
            f"RES={fr.resolution_cm1 or '-'} cm^-1 | CO2-flatline={fr.straight_line_co2_edited} | FarIR={fr.far_ir_available} | HIS=[{his_txt}]"
        )
        for w in fr.warnings:
            lines.append(f"    ! {w}")

    lines.append("  Stage 2.5 First-Principles Axioms:")
    lines.append(f"    De Novo Deduction: {ax.de_novo_family}  -->  [{ax.de_novo_family_vi}]")
    lines.append(f"    Physical Basis:    {ax.de_novo_explanation}")
    lines.append(
        f"    Invariants:        C=O={ax.carbonyl_class} ({ax.carbonyl_peak_cm1 or '-'} cm^-1) | "
        f"CH2/CH3={ax.ch2_ch3_ratio if ax.ch2_ch3_ratio is not None else '-'} | "
        f"720-rock={ax.methylene_rock_720:.2f} | Arom={ax.aromaticity_index:.2f} | Hydr={ax.hydration_state}"
    )
    if ax.methacrylate_cure_state != "NOT_APPLICABLE":
        lines.append(
            f"    SGA Cure State:    {ax.methacrylate_cure_state} (est. conversion {ax.estimated_cure_conversion_pct}%)"
        )
    alerts = []
    if ax.surface_wax_bloom:
        alerts.append("SURFACE_PARAFFIN_WAX_BLOOM")
    if ax.oxidation_alert:
        alerts.append("HYDROCARBON_OXIDATION_ALERT")
    if ax.free_isocyanate_alert:
        alerts.append("FREE_ISOCYANATE_NCO")
    if alerts:
        lines.append(f"    Process Alerts:    {', '.join(alerts)}")
    if decision.gated_out_slots:
        lines.append(f"    Physics Gates:     Blocked slots [{', '.join(decision.gated_out_slots)}]")

    if mi is not None:
        extra = mi.far_ir_signatures + mi.mineral_oh_signatures + mi.notes
        if extra or mi.second_deriv_shoulders_cm1:
            lines.append("  Full-Spectrum Microstructure & 2nd-Deriv (500-3800 cm^-1):")
            for item in extra:
                lines.append(f"    * {item}")
            if mi.second_deriv_shoulders_cm1:
                lines.append(f"    * 2nd-Deriv Shoulders (cm^-1): {', '.join(f'{v:.0f}' for v in mi.second_deriv_shoulders_cm1)}")

    active = [f for f in report.findings if f.status != "ABSENT"]
    lines.append("  Level 1 Functional Groups:")
    if not active:
        lines.append("    (none above threshold)")
    for f in active:
        peaks_str = ", ".join(f"{p:.1f}" for p in f.supporting_peaks_cm1) or "-"
        trunc_tag = " [TRUNCATED]" if f.truncated_verification else ""
        lines.append(
            f"    - [{f.status}{trunc_tag}] {f.label} | conf={f.confidence:.2f} | peaks(cm^-1): {peaks_str}"
        )
        if f.unobservable_bands:
            lines.append(f"        unobservable: {', '.join(f.unobservable_bands)}")
    return "\n".join(lines)


def run_demo(as_json: bool = False) -> None:
    """Run three loudspeaker-QC synthetic scenarios illustrating Stage 1 -> Stage 2.5 Axioms -> Stage 4."""
    scenarios = [
        (
            "Demo 1: Cured Bisphenol-A Epoxy Adhesive (Diamond ATR)",
            dict(
                peaks=[
                    (3380.0, 0.14, 220.0),
                    (2925.0, 0.16, 45.0),
                    (1608.0, 0.12, 20.0),
                    (1509.0, 0.24, 18.0),
                    (1455.0, 0.09, 25.0),
                    (1245.0, 0.22, 32.0),
                    (1035.0, 0.15, 24.0),
                ],
                wn_min=400.0,
                modality="diamond_atr",
                seed=101,
            ),
        ),
        (
            "Demo 2: Silicone + CaCO3 Filler on MCT Detector (750 cm^-1 cutoff -> truncated_verification)",
            dict(
                peaks=[
                    (2962.0, 0.09, 28.0),
                    (1435.0, 0.28, 70.0),
                    (1260.0, 0.22, 14.0),
                    (1080.0, 0.35, 50.0),
                    (1020.0, 0.38, 45.0),
                    (875.0, 0.15, 14.0),
                    (800.0, 0.28, 26.0),
                ],
                wn_min=750.0,
                modality="micro_mct",
                seed=202,
            ),
        ),
        (
            "Demo 3: Uncured SGA Methacrylate Monomer (1638/1298/814 cm^-1 Cure Triad) + CO2 Mask",
            dict(
                peaks=[
                    (2954.0, 0.32, 34.0),
                    (2924.0, 0.28, 26.0),
                    (2350.0, 0.40, 26.0),
                    (1720.0, 0.95, 24.0),
                    (1638.0, 0.24, 15.0),
                    (1450.0, 0.24, 22.0),
                    (1298.0, 0.52, 18.0),
                    (1160.0, 0.80, 38.0),
                    (814.0, 0.14, 12.0),
                ],
                wn_min=650.0,
                modality="micro_mct",
                seed=303,
            ),
        ),
    ]

    payload = []
    for title, cfg in scenarios:
        wn, y = make_synthetic_spectrum(cfg["peaks"], wn_min=cfg["wn_min"], seed=cfg["seed"])
        spec = condition_spectrum(wn, y, modality=cfg["modality"])
        report, decision = analyze_spectrum_full(spec)
        if as_json:
            payload.append({"scenario": title, "level1": asdict(report), "decision": asdict(decision)})
        else:
            print(_format_report(title, report, decision))
            print()

    if as_json:
        print(json.dumps(payload, indent=2))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="spectra-axiom",
        description="Library-free FTIR v0.4 Full-Spectrum Lab Analyzer & Windows 11 Portable Green App for Bruker OPUS (.0).",
    )
    parser.add_argument("opus_file", nargs="?", help="Path to Bruker OPUS (.0) or JCAMP-DX file.")
    parser.add_argument(
        "--modality",
        default="auto",
        choices=("auto", "diamond_atr", "micro_mct", "transmission"),
        help="Measurement modality determining hardware masks.",
    )
    parser.add_argument("--basis", help="Optional local qc_basis.json path.")
    parser.add_argument("--bom", help="Optional comma-separated post-hoc BOM slot IDs (e.g. polyolefin,silicate_mineral).")
    parser.add_argument("--harrick-tilt", action="store_true", help="Enable 1-parameter Harrick ATR layered-film tilt.")
    parser.add_argument("--no-shift", action="store_true", help="Disable +-6 cm^-1 shift-elastic component alignment.")
    parser.add_argument("--demo", action="store_true", help="Run built-in synthetic QC scenarios.")
    parser.add_argument("--gui", action="store_true", help="Launch offline Green App desktop window.")
    parser.add_argument("--json", action="store_true", help="Output structured JSON.")
    args = parser.parse_args(argv)

    # Double-clicking the portable .exe with no arguments launches the Green App GUI automatically.
    if args.gui or (not args.demo and not args.opus_file):
        from spectra_axiom.gui_app import launch_gui

        launch_gui(basis_path=args.basis)
        return 0

    if args.demo:
        run_demo(as_json=args.json)
        return 0

    basis = load_basis_json(args.basis) if args.basis else None
    bom_slots = [s.strip() for s in args.bom.split(",") if s.strip()] if args.bom else None
    spec = load_opus_file(Path(args.opus_file), modality=args.modality)
    report, decision = analyze_spectrum_full(
        spec,
        basis=basis,
        enable_harrick_tilt=args.harrick_tilt,
        enable_shift_alignment=not args.no_shift,
        bom_expected_slots=bom_slots,
    )
    if args.json:
        print(json.dumps({"level1": asdict(report), "decision": asdict(decision)}, indent=2))
    else:
        print(_format_report(args.opus_file, report, decision))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
