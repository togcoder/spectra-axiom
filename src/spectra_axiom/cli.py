"""Command-line interface for running Stage 1 + Stage 2 on Bruker OPUS (.0) files or synthetic QC demos."""

from __future__ import annotations

import argparse
import json
from dataclasses import asdict

import numpy as np

from spectra_axiom.opus_io import condition_spectrum, load_opus_file
from spectra_axiom.rules_l1 import Level1Report, evaluate_level1_rules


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


def _format_report(title: str, report: Level1Report) -> str:
    lines = [
        f"=== {title} ===",
        f"Modality: {report.modality} | Range: {report.wavenumber_range_cm1[0]}-{report.wavenumber_range_cm1[1]} cm^-1 | sigma_noise: {report.sigma_noise:.5f}",
    ]
    active = [f for f in report.findings if f.status != "ABSENT"]
    if not active:
        lines.append("  No functional groups detected above threshold.")
        return "\n".join(lines)
    for f in active:
        peaks_str = ", ".join(f"{p:.1f}" for p in f.supporting_peaks_cm1) or "-"
        trunc_tag = " [TRUNCATED]" if f.truncated_verification else ""
        lines.append(
            f"  - [{f.status}{trunc_tag}] {f.label} | conf={f.confidence:.2f} | peaks(cm^-1): {peaks_str}"
        )
        if f.unobservable_bands:
            lines.append(f"      unobservable: {', '.join(f.unobservable_bands)}")
    return "\n".join(lines)


def run_demo(as_json: bool = False) -> None:
    """Run three loudspeaker-QC synthetic scenarios illustrating Stage 1 & Stage 2 rules."""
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
                    (1260.0, 0.22, 16.0),
                    (1080.0, 0.35, 55.0),
                    (1020.0, 0.38, 45.0),
                    (875.0, 0.14, 14.0),
                    (800.0, 0.26, 26.0),
                ],
                wn_min=750.0,
                modality="micro_mct",
                seed=202,
            ),
        ),
        (
            "Demo 3: Uncured PU with Free Isocyanate (2270 cm^-1) + Atmospheric CO2 (2350 cm^-1)",
            dict(
                peaks=[
                    (3320.0, 0.16, 120.0),
                    (2930.0, 0.15, 45.0),
                    (2350.0, 0.45, 28.0),  # CO2 artifact inside 2295-2395 cm^-1 mask
                    (2270.0, 0.20, 22.0),  # Free isocyanate preserved outside CO2 mask
                    (1725.0, 0.25, 28.0),
                    (1660.0, 0.18, 30.0),
                    (1535.0, 0.21, 28.0),
                    (1455.0, 0.08, 24.0),
                    (1220.0, 0.19, 35.0),
                ],
                wn_min=450.0,
                modality="transmission",
                seed=303,
            ),
        ),
    ]

    payload = []
    for title, cfg in scenarios:
        wn, y = make_synthetic_spectrum(
            cfg["peaks"],
            wn_min=cfg["wn_min"],
            seed=cfg["seed"],
        )
        spec = condition_spectrum(wn, y, modality=cfg["modality"])
        report = evaluate_level1_rules(spec)
        if as_json:
            payload.append({"scenario": title, "report": asdict(report)})
        else:
            print(_format_report(title, report))
            print()

    if as_json:
        print(json.dumps(payload, indent=2))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="spectra-axiom",
        description="Library-free FTIR Stage 1 + Level 1 analyzer for Bruker OPUS (.0) files.",
    )
    parser.add_argument("opus_file", nargs="?", help="Path to Bruker OPUS (.0) binary file.")
    parser.add_argument(
        "--modality",
        default="diamond_atr",
        choices=("diamond_atr", "micro_mct", "transmission"),
        help="Measurement modality determining hardware masks.",
    )
    parser.add_argument("--demo", action="store_true", help="Run built-in synthetic QC scenarios.")
    parser.add_argument("--json", action="store_true", help="Output structured JSON.")
    args = parser.parse_args(argv)

    if args.demo:
        run_demo(as_json=args.json)
        return 0

    if not args.opus_file:
        parser.error("Provide an OPUS .0 file path or pass --demo.")

    spec = load_opus_file(args.opus_file, modality=args.modality)
    report = evaluate_level1_rules(spec)
    if args.json:
        print(json.dumps(asdict(report), indent=2))
    else:
        print(_format_report(args.opus_file, report))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
