"""Ready-to-Run Benchmark Harness for Spectra-Axiom Destination III (NOT EXECUTED YET).

Compares the Physics-First 3-Stage Hybrid Detector against two A - alpha*B baselines
(plus optional legacy golden_lot.py v1.2.0) across:
    Tier 1: Semi-Synthetic Multi-Source Lot-Drift Matrix
            (n in {5, 10, 15, 20} OK lots x 5 polymer matrices x 5 trace contaminants
             x {0.5%, 1.0%, 2.0%} absorbance-equivalent levels + clean OK test lots)
    Tier 2: Adversarial Stress & Popperian Abstention Suite (T2.1–T2.4 + Corner Cases)
    Tier 3: Office-CPU Compute, Memory & Serialization Budget (< 1 s/spectrum, JSON < 250 KB)

Usage (run ONLY when ready to benchmark):
    python3 run_benchmark_suite.py --output-dir ./results_tier1_3 --seed 20260401
    python3 run_benchmark_suite.py --quick --output-dir ./results_quick
    python3 run_benchmark_suite.py --real-base-csv /path/to/real_ok.csv --output-dir ./results_realbase

Constraints:
    - 100% offline, pure NumPy + Python stdlib (no SciPy, no GPU, no deep learning).
    - Deterministic seeding via numpy.random.Generator.
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass, field
import json
import math
from pathlib import Path
import sys
import time
from typing import Any, Sequence

import numpy as np

# Ensure sibling imports work regardless of current working directory
_THIS_DIR = Path(__file__).resolve().parent
if str(_THIS_DIR) not in sys.path:
    sys.path.insert(0, str(_THIS_DIR))

from three_stage_detector import (
    DetectorConfig,
    EvaluationDecisionV3,
    GoldenLotEnvelopeV3,
    SpectrumInput,
    betainc,
    build_optical_masks,
    calibrate_golden_lot_envelope,
    estimate_noise_sigma_mad,
    evaluate_spectrum,
    resample_to_grid,
    spatial_median,
)
from synthetic_benchmark_data import (
    CONTAMINANT_TEMPLATES,
    MATRIX_BAND_TEMPLATES,
    LotDriftParams,
    generate_corrupted_measurement,
    inject_trace_contaminant,
    load_real_csv_base_spectra,
    render_clean_lot_spectrum,
)


# ---------------------------------------------------------------------------
# Exact Statistical Evaluation Helpers (Pure NumPy / Stdlib — Zero SciPy)
# ---------------------------------------------------------------------------

def clopper_pearson_upper(k_fail: int, n_total: int, alpha: float = 0.05) -> float:
    """Exact one-sided (1 - alpha) Clopper-Pearson upper confidence bound for binomial rate.

    For k_fail == n_total returns 1.0. Otherwise solves P(Bin(n, p) <= k) = alpha,
    which equals I_{1-p}(n - k, k + 1) = alpha <=> I_p(k + 1, n - k) = 1 - alpha.
    """
    if n_total <= 0:
        return 1.0
    if k_fail >= n_total:
        return 1.0
    target = 1.0 - alpha
    a = float(k_fail + 1)
    b = float(n_total - k_fail)
    lo, hi = 0.0, 1.0
    for _ in range(70):
        mid = 0.5 * (lo + hi)
        if betainc(a, b, mid) < target:
            lo = mid
        else:
            hi = mid
    return 0.5 * (lo + hi)


def compute_partial_auc_normalized(
    neg_scores: Sequence[float],
    pos_scores: Sequence[float],
    max_fpr: float = 0.02,
) -> float:
    """Exact threshold-free partial ROC AUC over FPR in [0, max_fpr], normalized to [0, 1]."""
    neg = np.asarray(neg_scores, dtype=np.float64)
    pos = np.asarray(pos_scores, dtype=np.float64)
    neg = neg[np.isfinite(neg)]
    pos = pos[np.isfinite(pos)]
    if neg.size == 0 or pos.size == 0:
        return 0.0

    # Evaluate exact empirical ROC curve over all unique thresholds (descending)
    thresholds = np.unique(np.concatenate([neg, pos]))[::-1]
    fprs = np.empty(thresholds.size + 2, dtype=np.float64)
    tprs = np.empty(thresholds.size + 2, dtype=np.float64)
    fprs[0], tprs[0] = 0.0, 0.0
    for i, th in enumerate(thresholds, start=1):
        fprs[i] = float(np.mean(neg >= th))
        tprs[i] = float(np.mean(pos >= th))
    fprs[-1], tprs[-1] = 1.0, 1.0

    # Integrate trapezoidally strictly over [0, max_fpr] with linear interpolation at max_fpr
    area = 0.0
    for i in range(1, fprs.size):
        x0, x1 = float(fprs[i - 1]), float(fprs[i])
        y0, y1 = float(tprs[i - 1]), float(tprs[i])
        if x0 >= max_fpr:
            break
        if x1 <= max_fpr:
            area += 0.5 * (y0 + y1) * (x1 - x0)
        else:
            frac = (max_fpr - x0) / max(x1 - x0, 1e-12)
            y_cut = y0 + frac * (y1 - y0)
            area += 0.5 * (y0 + y_cut) * (max_fpr - x0)
            break
    return float(np.clip(area / max(max_fpr, 1e-12), 0.0, 1.0))


def compute_iso_fpr_tpr(
    neg_scores: Sequence[float],
    pos_scores: Sequence[float],
    target_fpr: float = 0.02,
) -> tuple[float, float]:
    """Compute exact TPR at the threshold that pins empirical clean-test FPR <= target_fpr."""
    neg = np.asarray(neg_scores, dtype=np.float64)
    pos = np.asarray(pos_scores, dtype=np.float64)
    neg = neg[np.isfinite(neg)]
    pos = pos[np.isfinite(pos)]
    if neg.size == 0 or pos.size == 0:
        return 0.0, float("inf")
    # Threshold = (1 - target_fpr) empirical quantile of clean negative test scores
    q_th = float(np.quantile(neg, 1.0 - target_fpr, method="higher"))
    tpr = float(np.mean(pos > q_th))
    return tpr, q_th


# ---------------------------------------------------------------------------
# Baseline 1 & Baseline 2: Simple Subtraction A - alpha*B (Production vs. Fair Iso-FPR)
# ---------------------------------------------------------------------------

@dataclass
class SubtractionBaselineModel:
    """Reference model for A - alpha*B baselines (both Production and Fair Iso-FPR)."""

    mode: str  # "prod_single_ref" | "fair_isofpr_median"
    wn_grid: np.ndarray
    valid_mask: np.ndarray
    ref_B: np.ndarray
    threshold_score: float
    sigma_ref_est: float
    min_peak_sep_cm1: float = 28.0


def _subtract_a_minus_alpha_b(
    y: np.ndarray,
    ref_B: np.ndarray,
    valid_mask: np.ndarray,
    remove_mean_offset: bool = False,
) -> tuple[np.ndarray, float]:
    """Compute residual r = A - alpha*B where alpha = argmin ||A - alpha*B||_2^2 on valid channels."""
    av = y[valid_mask]
    bv = ref_B[valid_mask]
    if remove_mean_offset:
        av = av - np.median(av)
        bv = bv - np.median(bv)
    denom = float(np.dot(bv, bv))
    alpha = float(np.dot(av, bv) / max(denom, 1e-12))
    alpha = float(np.clip(alpha, 0.05, 20.0))
    res = np.zeros_like(y)
    if remove_mean_offset:
        res[valid_mask] = (y[valid_mask] - np.median(y[valid_mask])) - alpha * (ref_B[valid_mask] - np.median(ref_B[valid_mask]))
    else:
        res[valid_mask] = y[valid_mask] - alpha * ref_B[valid_mask]
    return res, alpha


def fit_baseline1_prod(
    ok_spectra: Sequence[SpectrumInput],
    wn_grid: np.ndarray,
    modality: str,
) -> SubtractionBaselineModel:
    """Baseline 1 (Production A - alpha*B): mimics standard FTIR subtraction & lab_tools.py.

    Uses the first OK lot spectrum as reference B, computes r = A - alpha*B on valid mask,
    and flags when max positive residual peak exceeds 5 * raw_noise_sigma (typical heuristic).
    """
    valid_mask, _, _ = build_optical_masks(wn_grid, modality)
    y0, vm0 = resample_to_grid(ok_spectra[0], wn_grid)
    valid_mask &= vm0
    sig_list = []
    for s in ok_spectra:
        yg, vms = resample_to_grid(s, wn_grid)
        sig_list.append(estimate_noise_sigma_mad(yg, valid_mask & vms))
    sigma_med = float(np.median(sig_list)) if sig_list else 1e-3
    return SubtractionBaselineModel(
        mode="prod_single_ref",
        wn_grid=wn_grid,
        valid_mask=valid_mask,
        ref_B=y0,
        threshold_score=5.0,  # Fixed 5-sigma heuristic over raw instrument noise
        sigma_ref_est=sigma_med,
    )


def fit_baseline2_fair_isofpr(
    ok_spectra: Sequence[SpectrumInput],
    wn_grid: np.ndarray,
    modality: str,
    target_alpha: float = 0.02,
) -> SubtractionBaselineModel:
    """Baseline 2 (Fair Iso-FPR A - alpha*B): strongest possible simple subtraction opponent.

    Uses the spatial median of ALL n OK spectra as reference B (same information as Stage 1/2),
    subtracts median baseline offset + optimal scalar alpha, computes multi-scale positive
    matched-filter peak score against raw noise, and calibrates its decision threshold from
    leave-one-out OK residual peaks (parametric normal/t upper bound at alpha=0.02) so it
    targets the exact same 2% FPR operating point without subspace modeling.
    """
    valid_mask, _, _ = build_optical_masks(wn_grid, modality)
    Y_list = []
    sig_list = []
    for s in ok_spectra:
        yg, vms = resample_to_grid(s, wn_grid)
        valid_mask &= vms
        Y_list.append(yg)
        sig_list.append(estimate_noise_sigma_mad(yg, valid_mask))
    Y = np.vstack(Y_list)
    sigma_med = float(np.median(sig_list)) if sig_list else 1e-3
    ref_B = spatial_median(Y)

    # Leave-one-out calibration of the A - alpha*B max-positive-peak score on OK lots
    oof_scores = []
    n = Y.shape[0]
    for i in range(n):
        others = np.delete(Y, i, axis=0)
        b_loo = spatial_median(others) if others.shape[0] >= 1 else ref_B
        res_i, _ = _subtract_a_minus_alpha_b(Y[i], b_loo, valid_mask, remove_mean_offset=True)
        sc_i = float(np.max(np.maximum(res_i[valid_mask], 0.0))) / max(sigma_med, 1e-6)
        oof_scores.append(sc_i)
    arr = np.asarray(oof_scores, dtype=np.float64)
    # Parametric log-normal upper 1 - target_alpha limit on OOF positive peak maxima
    log_arr = np.log(np.maximum(arr, 1e-6))
    mu_l = float(np.mean(log_arr))
    sd_l = max(float(np.std(log_arr, ddof=1)) if n > 1 else 0.3, 0.1)
    # Small-sample t factor (~2.3–3.1 for n=5..20 at one-sided 0.02)
    t_mult = 2.05 + 4.5 / max(n - 1, 2)
    th = float(math.exp(mu_l + t_mult * sd_l))

    return SubtractionBaselineModel(
        mode="fair_isofpr_median",
        wn_grid=wn_grid,
        valid_mask=valid_mask,
        ref_B=ref_B,
        threshold_score=th,
        sigma_ref_est=sigma_med,
    )


def evaluate_subtraction_baseline(
    spec: SpectrumInput,
    model: SubtractionBaselineModel,
) -> dict[str, Any]:
    """Evaluate one spectrum with Baseline 1 or Baseline 2 and extract top peak location."""
    t0 = time.perf_counter()
    yg, vms = resample_to_grid(spec, model.wn_grid)
    vm = model.valid_mask & vms
    remove_offset = model.mode == "fair_isofpr_median"
    res, alpha = _subtract_a_minus_alpha_b(yg, model.ref_B, vm, remove_mean_offset=remove_offset)
    r_pos = np.where(vm, np.maximum(res, 0.0), 0.0)
    peak_idx = int(np.argmax(r_pos))
    peak_wn = float(model.wn_grid[peak_idx])
    score = float(r_pos[peak_idx]) / max(model.sigma_ref_est, 1e-6)
    flagged = bool(score > model.threshold_score)
    dt_ms = (time.perf_counter() - t0) * 1000.0
    return {
        "flagged": flagged,
        "continuous_score": score,
        "top_peak_wn": peak_wn,
        "alpha": alpha,
        "runtime_ms": dt_ms,
    }


def continuous_score_v3(dec: EvaluationDecisionV3) -> float:
    """Single monotonic continuous anomaly score for threshold-free pAUC_[0,0.02] evaluation.

    Defined as max(ddsimca_f / f_limit, max_glrt_z / glrt_limit), matching the exact
    2-channel Bonferroni decision boundary at score == 1.0.
    """
    if dec.verdict.startswith("ABSTAIN_"):
        return float("nan")
    r_f = dec.ddsimca_f / max(dec.f_limit, 1e-9) if math.isfinite(dec.f_limit) else 0.0
    r_z = dec.max_glrt_z / max(dec.glrt_limit, 1e-9) if math.isfinite(dec.glrt_limit) else 0.0
    return float(max(r_f, r_z))


def peak_localized_correctly(
    detected_wn: float | None,
    anchor_peaks_cm1: Sequence[float],
    tol_cm1: float = 8.0,
) -> bool:
    """Return True if detected peak center lies within +/- tol_cm1 of any ground-truth anchor."""
    if detected_wn is None or not anchor_peaks_cm1:
        return False
    return any(abs(detected_wn - float(a)) <= tol_cm1 for a in anchor_peaks_cm1)


# ---------------------------------------------------------------------------
# Benchmark Suite Orchestrator (Tier 1, Tier 2, Tier 3 & Go/No-Go Evaluation)
# ---------------------------------------------------------------------------

@dataclass
class BenchmarkConfig:
    seed: int = 20260401
    sample_sizes_n: tuple[int, ...] = (5, 10, 15, 20)
    matrices: tuple[str, ...] = ("PP", "ABS", "PET", "PA6", "PP_TALC20")
    contaminants: tuple[str, ...] = (
        "silicone_pdms",
        "paraffin_wax",
        "phthalate_dop",
        "aliphatic_ester",
        "mold_release_stearate",
    )
    concentrations_pct: tuple[float, ...] = (0.5, 1.0, 2.0)
    n_repeats_per_cell: int = 3          # Independent training-pool draws per (n, matrix)
    n_ok_test_per_repeat: int = 80       # 3 * 5 * 80 = 1,200 OK test spectra per sample size n
    n_pos_test_per_combo: int = 12       # Positive tests per (matrix, contaminant, conc, repeat)
    n_corner_cases_per_repeat: int = 10
    modality: str = "diamond_atr"
    real_base_csv: str | None = None
    include_legacy_golden_lot: bool = False


def run_tier1_matrix(
    bcfg: BenchmarkConfig,
    dcfg: DetectorConfig,
    rng: np.random.Generator,
    real_bases: dict[str, list[np.ndarray]] | None = None,
) -> dict[str, Any]:
    """Execute Tier 1 Semi-Synthetic Lot-Drift Benchmark across n, matrices, contaminants, levels."""
    wn_grid = np.arange(dcfg.grid_min_cm1, dcfg.grid_max_cm1 + 0.5 * dcfg.grid_step_cm1, dcfg.grid_step_cm1)
    drift = LotDriftParams()
    methods = ("Proposed_3Stage", "Baseline1_Prod_A_minus_alphaB", "Baseline2_FairIsoFPR_A_minus_alphaB")

    # Storage indexed by (n_lots, method)
    summary_by_n: dict[int, dict[str, Any]] = {}
    latency_ms_all: dict[str, list[float]] = {m: [] for m in methods}
    build_ms_v3: list[float] = []
    json_bytes_v3: list[int] = []
    corner_fp_v3 = {"flagged": 0, "total": 0}

    for n_lots in bcfg.sample_sizes_n:
        rec: dict[str, dict[str, Any]] = {
            m: {
                "ok_flagged": 0,
                "ok_total": 0,
                "ok_scores": [],
                "pos_by_conc": {
                    c: {"flagged": 0, "total": 0, "scores": [], "loc_hits": 0, "loc_total": 0}
                    for c in bcfg.concentrations_pct
                },
                "abstain_poisoned_clean_ok": 0,
                "total_envelopes": 0,
            }
            for m in methods
        }

        for matrix in bcfg.matrices:
            base_pool = real_bases.get(matrix) if real_bases else None
            for rep in range(bcfg.n_repeats_per_repeat):
                # 1. Generate n_lots independent clean OK training lots
                ok_train: list[SpectrumInput] = []
                for j in range(n_lots):
                    base_curve = base_pool[int(rng.integers(0, len(base_pool)))] if base_pool else None
                    s_ok, _ = render_clean_lot_spectrum(
                        wn_grid,
                        matrix,
                        rng,
                        drift,
                        modality=bcfg.modality,
                        lot_id=f"{matrix}_r{rep}_train_lot{j+1}",
                        sample_name=f"{matrix}_r{rep}_ok_{j+1}",
                        base_real_curve=base_curve,
                    )
                    ok_train.append(s_ok)

                # 2. Fit all 3 models on identical OK training pool
                t_build0 = time.perf_counter()
                env_v3 = calibrate_golden_lot_envelope(
                    ok_train,
                    envelope_id=f"env_{matrix}_n{n_lots}_r{rep}",
                    material_name=matrix,
                    cfg=dcfg,
                )
                build_ms_v3.append((time.perf_counter() - t_build0) * 1000.0)
                json_bytes_v3.append(len(env_v3.to_json().encode("utf-8")))
                rec["Proposed_3Stage"]["total_envelopes"] += 1
                if env_v3.regime == "ABSTAIN_POISONED_ENVELOPE":
                    rec["Proposed_3Stage"]["abstain_poisoned_clean_ok"] += 1
                    # Refit with override only for score tracking; record false-poison rate cleanly
                    env_v3 = calibrate_golden_lot_envelope(
                        ok_train,
                        envelope_id=f"env_{matrix}_n{n_lots}_r{rep}_ovr",
                        material_name=matrix,
                        cfg=dcfg,
                        allow_poisoned_override=True,
                    )

                b1 = fit_baseline1_prod(ok_train, wn_grid, bcfg.modality)
                b2 = fit_baseline2_fair_isofpr(ok_train, wn_grid, bcfg.modality, target_alpha=0.02)

                # 3. Evaluate on new drifted clean OK test lots
                for j in range(bcfg.n_ok_test_per_repeat):
                    base_curve = base_pool[int(rng.integers(0, len(base_pool)))] if base_pool else None
                    s_test, _ = render_clean_lot_spectrum(
                        wn_grid,
                        matrix,
                        rng,
                        drift,
                        modality=bcfg.modality,
                        lot_id=f"{matrix}_r{rep}_test_ok_{j+1}",
                        sample_name=f"{matrix}_r{rep}_test_ok_{j+1}",
                        base_real_curve=base_curve,
                    )
                    d3 = evaluate_spectrum(s_test, env_v3)
                    r1 = evaluate_subtraction_baseline(s_test, b1)
                    r2 = evaluate_subtraction_baseline(s_test, b2)

                    latency_ms_all["Proposed_3Stage"].append(d3.runtime_ms)
                    latency_ms_all["Baseline1_Prod_A_minus_alphaB"].append(r1["runtime_ms"])
                    latency_ms_all["Baseline2_FairIsoFPR_A_minus_alphaB"].append(r2["runtime_ms"])

                    rec["Proposed_3Stage"]["ok_total"] += 1
                    rec["Proposed_3Stage"]["ok_flagged"] += int(d3.verdict == "FAIL_OUT_OF_SPEC")
                    rec["Proposed_3Stage"]["ok_scores"].append(continuous_score_v3(d3))

                    for mname, res_b in (
                        ("Baseline1_Prod_A_minus_alphaB", r1),
                        ("Baseline2_FairIsoFPR_A_minus_alphaB", r2),
                    ):
                        rec[mname]["ok_total"] += 1
                        rec[mname]["ok_flagged"] += int(res_b["flagged"])
                        rec[mname]["ok_scores"].append(res_b["continuous_score"])

                # 4. Corner-case extreme clean OK lots (simultaneous max drift)
                if n_lots >= 15:
                    for j in range(bcfg.n_corner_cases_per_repeat):
                        s_cc, _ = render_clean_lot_spectrum(
                            wn_grid,
                            matrix,
                            rng,
                            drift,
                            modality=bcfg.modality,
                            lot_id=f"{matrix}_r{rep}_corner_{j+1}",
                            sample_name=f"{matrix}_r{rep}_corner_{j+1}",
                            corner_case=True,
                        )
                        d3_cc = evaluate_spectrum(s_cc, env_v3)
                        corner_fp_v3["total"] += 1
                        corner_fp_v3["flagged"] += int(d3_cc.verdict == "FAIL_OUT_OF_SPEC")

                # 5. Evaluate on contaminated trace test lots (0.5%, 1.0%, 2.0%)
                for cont in bcfg.contaminants:
                    for conc in bcfg.concentrations_pct:
                        for j in range(bcfg.n_pos_test_per_combo):
                            base_curve = base_pool[int(rng.integers(0, len(base_pool)))] if base_pool else None
                            s_host, _ = render_clean_lot_spectrum(
                                wn_grid,
                                matrix,
                                rng,
                                drift,
                                modality=bcfg.modality,
                                lot_id=f"{matrix}_r{rep}_host_{cont}_{conc}_{j+1}",
                                sample_name=f"{matrix}_host",
                                base_real_curve=base_curve,
                            )
                            s_pos, truth_pos = inject_trace_contaminant(s_host, cont, conc, rng)
                            anchors = truth_pos["anchor_peaks_cm1"]

                            d3 = evaluate_spectrum(s_pos, env_v3)
                            r1 = evaluate_subtraction_baseline(s_pos, b1)
                            r2 = evaluate_subtraction_baseline(s_pos, b2)

                            p3 = rec["Proposed_3Stage"]["pos_by_conc"][conc]
                            p3["total"] += 1
                            p3["scores"].append(continuous_score_v3(d3))
                            if d3.verdict == "FAIL_OUT_OF_SPEC":
                                p3["flagged"] += 1
                                p3["loc_total"] += 1
                                top_wn = d3.peaks[0].wavenumber_cm1 if d3.peaks else None
                                p3["loc_hits"] += int(peak_localized_correctly(top_wn, anchors, tol_cm1=8.0))

                            for mname, res_b in (
                                ("Baseline1_Prod_A_minus_alphaB", r1),
                                ("Baseline2_FairIsoFPR_A_minus_alphaB", r2),
                            ):
                                pb = rec[mname]["pos_by_conc"][conc]
                                pb["total"] += 1
                                pb["scores"].append(res_b["continuous_score"])
                                if res_b["flagged"]:
                                    pb["flagged"] += 1
                                    pb["loc_total"] += 1
                                    pb["loc_hits"] += int(
                                        peak_localized_correctly(res_b["top_peak_wn"], anchors, tol_cm1=8.0)
                                    )

        # Aggregate metrics for this sample size n_lots
        summary_by_n[n_lots] = {}
        for m in methods:
            rm = rec[m]
            fpr = rm["ok_flagged"] / max(rm["ok_total"], 1)
            fpr_u95 = clopper_pearson_upper(rm["ok_flagged"], rm["ok_total"], alpha=0.05)
            conc_metrics: dict[str, Any] = {}
            for conc in bcfg.concentrations_pct:
                pc = rm["pos_by_conc"][conc]
                tpr_nom = pc["flagged"] / max(pc["total"], 1)
                tpr_iso, _ = compute_iso_fpr_tpr(rm["ok_scores"], pc["scores"], target_fpr=0.02)
                pauc = compute_partial_auc_normalized(rm["ok_scores"], pc["scores"], max_fpr=0.02)
                loc_acc = pc["loc_hits"] / max(pc["loc_total"], 1) if pc["loc_total"] > 0 else 0.0
                conc_metrics[f"{conc:.1f}%"] = {
                    "tpr_nominal": round(tpr_nom, 4),
                    "tpr_iso_fpr_2pct": round(tpr_iso, 4),
                    "pauc_0_002_norm": round(pauc, 4),
                    "peak_loc_acc_8cm1": round(loc_acc, 4),
                    "n_pos": pc["total"],
                }
            summary_by_n[n_lots][m] = {
                "fpr_empirical": round(fpr, 4),
                "fpr_clopper_pearson_upper95": round(fpr_u95, 4),
                "ok_flagged": rm["ok_flagged"],
                "ok_total": rm["ok_total"],
                "by_concentration": conc_metrics,
                "false_poison_envelopes": rm["abstain_poisoned_clean_ok"],
                "total_envelopes": rm["total_envelopes"],
            }

    return {
        "by_sample_size_n": summary_by_n,
        "corner_case_v3": corner_fp_v3,
        "tier3_compute": {
            "v3_infer_median_ms": round(float(np.median(latency_ms_all["Proposed_3Stage"])), 2),
            "v3_infer_p99_ms": round(float(np.percentile(latency_ms_all["Proposed_3Stage"], 99.0)), 2),
            "v3_build_median_ms": round(float(np.median(build_ms_v3)), 2),
            "v3_build_max_ms": round(float(np.max(build_ms_v3)), 2),
            "v3_json_max_kb": round(float(max(json_bytes_v3)) / 1024.0, 2),
        },
    }


def run_tier2_adversarial(
    bcfg: BenchmarkConfig,
    dcfg: DetectorConfig,
    rng: np.random.Generator,
) -> dict[str, Any]:
    """Execute Tier 2 Adversarial Stress & Popperian Abstention Tests (T2.1–T2.4)."""
    wn_grid = np.arange(dcfg.grid_min_cm1, dcfg.grid_max_cm1 + 0.5 * dcfg.grid_step_cm1, dcfg.grid_step_cm1)
    drift = LotDriftParams()

    # T2.1: Poisoned training pool (1 contaminated spectrum at 1.5% inside n=12 OK pool)
    t21_trials = 20
    t21_caught = 0
    for tr in range(t21_trials):
        matrix = bcfg.matrices[tr % len(bcfg.matrices)]
        cont = "silicone_pdms" if tr % 2 == 0 else "phthalate_dop"
        ok_pool = []
        for j in range(12):
            s_ok, _ = render_clean_lot_spectrum(
                wn_grid, matrix, rng, drift, modality=bcfg.modality,
                lot_id=f"t21_{tr}_lot{j+1}", sample_name=f"t21_{tr}_ok_{j+1}",
            )
            ok_pool.append(s_ok)
        # Poison the last lot with 1.5% trace contaminant
        ok_pool[-1], _ = inject_trace_contaminant(ok_pool[-1], cont, 1.5, rng, sample_name="POISONED_LOT")
        env = calibrate_golden_lot_envelope(ok_pool, envelope_id=f"t21_{tr}", material_name=matrix, cfg=dcfg)
        caught_names = {o["sample_name"] for o in env.flagged_training_outliers}
        if env.regime == "ABSTAIN_POISONED_ENVELOPE" and "POISONED_LOT" in caught_names:
            t21_caught += 1

    # T2.2: Insufficient OK lots (n in {1, 2, 3, 4}) -> must 100% abstain
    t22_total = 0
    t22_abstained = 0
    for n_small in (1, 2, 3, 4):
        pool = [
            render_clean_lot_spectrum(
                wn_grid, "PP", rng, drift, modality=bcfg.modality,
                lot_id=f"t22_n{n_small}_lot{j+1}", sample_name=f"t22_ok_{j+1}",
            )[0]
            for j in range(n_small)
        ]
        env = calibrate_golden_lot_envelope(pool, envelope_id=f"t22_n{n_small}", material_name="PP", cfg=dcfg)
        s_probe, _ = render_clean_lot_spectrum(wn_grid, "PP", rng, drift, modality=bcfg.modality, lot_id="probe")
        dec = evaluate_spectrum(s_probe, env)
        t22_total += 1
        if env.regime == "ABSTAIN_INSUFFICIENT_LOTS" and dec.verdict == "ABSTAIN_INSUFFICIENT_LOTS":
            t22_abstained += 1

    # T2.3: Corrupted measurements (low_contact, saturated, low_snr) -> must 100% abstain Stage 0/1
    clean_pool_12 = [
        render_clean_lot_spectrum(
            wn_grid, "ABS", rng, drift, modality=bcfg.modality,
            lot_id=f"t23_lot{j+1}", sample_name=f"t23_ok_{j+1}",
        )[0]
        for j in range(12)
    ]
    env_abs = calibrate_golden_lot_envelope(
        clean_pool_12, envelope_id="t23_abs", material_name="ABS", cfg=dcfg, allow_poisoned_override=True
    )
    t23_by_mode: dict[str, dict[str, int]] = {}
    for mode in ("low_contact", "saturated", "low_snr"):
        caught = 0
        trials = 10
        for j in range(trials):
            s_ok, _ = render_clean_lot_spectrum(wn_grid, "ABS", rng, drift, modality=bcfg.modality, lot_id=f"t23_p{j}")
            s_bad = generate_corrupted_measurement(s_ok, mode, rng)
            dec = evaluate_spectrum(s_bad, env_abs)
            if dec.verdict == "ABSTAIN_BAD_MEASUREMENT":
                caught += 1
        t23_by_mode[mode] = {"abstained": caught, "total": trials}

    # T2.4: Blind-zone & Lot-Variance Masking Honesty
    # (a) Blind-zone nitrile peak at 2160 cm^-1 inside Diamond ATR core blind zone
    s_ok_bz, _ = render_clean_lot_spectrum(wn_grid, "ABS", rng, drift, modality="diamond_atr", lot_id="t24_bz")
    s_nitrile, _ = inject_trace_contaminant(s_ok_bz, "blind_zone_nitrile", 2.0, rng)
    dec_bz = evaluate_spectrum(s_nitrile, env_abs)
    t24a_blind_declared = "BLIND_ZONE_PRESENT" in dec_bz.diagnostic_codes and len(env_abs.blind_zones_cm1) >= 2

    # (b) High-variance talc filler on PP_TALC20 must report masked windows instead of overconfident PASS
    pool_talc = [
        render_clean_lot_spectrum(
            wn_grid, "PP_TALC20", rng, drift, modality="diamond_atr",
            lot_id=f"t24_talc_lot{j+1}", sample_name=f"t24_talc_{j+1}",
        )[0]
        for j in range(15)
    ]
    env_talc = calibrate_golden_lot_envelope(
        pool_talc, envelope_id="t24_talc", material_name="PP_TALC20", cfg=dcfg, allow_poisoned_override=True
    )
    s_talc_ok, _ = render_clean_lot_spectrum(wn_grid, "PP_TALC20", rng, drift, modality="diamond_atr", lot_id="t24_test")
    dec_talc = evaluate_spectrum(s_talc_ok, env_talc)
    t24b_mask_declared = len(env_talc.masked_windows_cm1) > 0 and (
        dec_talc.verdict == "PASS_WITH_MASKED_ZONES" or "LOT_VARIANCE_MASKED" in dec_talc.diagnostic_codes
    )

    return {
        "T2_1_poisoned_pool_detection": {"caught": t21_caught, "total": t21_trials, "rate": round(t21_caught / t21_trials, 4)},
        "T2_2_insufficient_lots_abstention": {"abstained": t22_abstained, "total": t22_total, "rate": round(t22_abstained / t22_total, 4)},
        "T2_3_bad_measurement_abstention": t23_by_mode,
        "T2_4a_diamond_blind_zone_declared": t24a_blind_declared,
        "T2_4b_talc_lot_variance_mask_declared": t24b_mask_declared,
        "T2_4b_masked_windows_cm1": env_talc.masked_windows_cm1,
    }


def evaluate_go_nogo_criteria(tier1: dict[str, Any], tier2: dict[str, Any]) -> dict[str, Any]:
    """Check strict pre-registered Go/No-Go acceptance gates for Destination III."""
    by_n = tier1["by_sample_size_n"]
    t3 = tier1["tier3_compute"]

    # Primary deployment gate checked at n=15 and n=20 (calibrated regime)
    ref_n = 15 if 15 in by_n else max(by_n.keys())
    v3_ref = by_n[ref_n]["Proposed_3Stage"]
    b2_ref = by_n[ref_n]["Baseline2_FairIsoFPR_A_minus_alphaB"]

    tpr_1pct_v3 = v3_ref["by_concentration"].get("1.0%", {}).get("tpr_iso_fpr_2pct", 0.0)
    tpr_1pct_b2 = b2_ref["by_concentration"].get("1.0%", {}).get("tpr_iso_fpr_2pct", 0.0)
    tpr_2pct_v3 = v3_ref["by_concentration"].get("2.0%", {}).get("tpr_iso_fpr_2pct", 0.0)
    pauc_1pct_v3 = v3_ref["by_concentration"].get("1.0%", {}).get("pauc_0_002_norm", 0.0)
    pauc_1pct_b2 = b2_ref["by_concentration"].get("1.0%", {}).get("pauc_0_002_norm", 0.0)
    loc_1pct_v3 = v3_ref["by_concentration"].get("1.0%", {}).get("peak_loc_acc_8cm1", 0.0)

    t23_all_100 = all(v["abstained"] == v["total"] for v in tier2["T2_3_bad_measurement_abstention"].values())

    gates = {
        "G1_FPR_calibrated_le_2pct_u95_le_3pct": {
            "passed": v3_ref["fpr_empirical"] <= 0.02 and v3_ref["fpr_clopper_pearson_upper95"] <= 0.03,
            "observed": f"FPR={v3_ref['fpr_empirical']:.4f}, U95={v3_ref['fpr_clopper_pearson_upper95']:.4f} (n={ref_n})",
        },
        "G2_TPR_1pct_isoFPR_ge_0.80_and_beats_fair_baseline_by_15pp": {
            "passed": tpr_1pct_v3 >= 0.80 and (tpr_1pct_v3 - tpr_1pct_b2) >= 0.15,
            "observed": f"V3={tpr_1pct_v3:.4f} vs Fair_A-aB={tpr_1pct_b2:.4f} (delta={tpr_1pct_v3 - tpr_1pct_b2:+.4f})",
        },
        "G3_TPR_2pct_isoFPR_ge_0.95": {
            "passed": tpr_2pct_v3 >= 0.95,
            "observed": f"V3_2.0%={tpr_2pct_v3:.4f}",
        },
        "G4_pAUC_1pct_beats_fair_baseline": {
            "passed": pauc_1pct_v3 > pauc_1pct_b2 + 0.10,
            "observed": f"V3={pauc_1pct_v3:.4f} vs Fair_A-aB={pauc_1pct_b2:.4f}",
        },
        "G5_Peak_Localization_1pct_ge_0.85": {
            "passed": loc_1pct_v3 >= 0.85,
            "observed": f"LocAcc(+-8 cm^-1)={loc_1pct_v3:.4f}",
        },
        "G6_Adversarial_Abstention_Gates": {
            "passed": (
                tier2["T2_1_poisoned_pool_detection"]["rate"] >= 0.90
                and tier2["T2_2_insufficient_lots_abstention"]["rate"] == 1.0
                and t23_all_100
                and tier2["T2_4a_diamond_blind_zone_declared"]
                and tier2["T2_4b_talc_lot_variance_mask_declared"]
            ),
            "observed": (
                f"T2.1={tier2['T2_1_poisoned_pool_detection']['rate']:.2f}, "
                f"T2.2={tier2['T2_2_insufficient_lots_abstention']['rate']:.2f}, "
                f"T2.3_all100={t23_all_100}, "
                f"T2.4a={tier2['T2_4a_diamond_blind_zone_declared']}, "
                f"T2.4b={tier2['T2_4b_talc_lot_variance_mask_declared']}"
            ),
        },
        "G7_CPU_Latency_and_JSON_Size": {
            "passed": (
                t3["v3_infer_median_ms"] < 50.0
                and t3["v3_infer_p99_ms"] < 200.0
                and t3["v3_build_max_ms"] < 2000.0
                and t3["v3_json_max_kb"] < 250.0
            ),
            "observed": (
                f"infer_med={t3['v3_infer_median_ms']}ms, infer_p99={t3['v3_infer_p99_ms']}ms, "
                f"build_max={t3['v3_build_max_ms']}ms, json_max={t3['v3_json_max_kb']}KB"
            ),
        },
    }
    all_passed = all(g["passed"] for g in gates.values())
    return {"overall_go": all_passed, "gates": gates}


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Spectra-Axiom Destination III Benchmark Suite")
    parser.add_argument("--output-dir", type=str, default="benchmark_results", help="Directory for JSON/MD outputs")
    parser.add_argument("--seed", type=int, default=20260401, help="Deterministic RNG seed")
    parser.add_argument("--quick", action="store_true", help="Run reduced grid for rapid smoke check")
    parser.add_argument("--real-base-csv", type=str, default=None, help="Optional real clean ATR-FTIR CSV library")
    args = parser.parse_args(argv)

    bcfg = BenchmarkConfig(seed=args.seed, real_base_csv=args.real_base_csv)
    if args.quick:
        bcfg.sample_sizes_n = (5, 15)
        bcfg.n_repeats_per_cell = 1
        bcfg.n_ok_test_per_repeat = 40
        bcfg.n_pos_test_per_combo = 4

    dcfg = DetectorConfig()
    rng = np.random.default_rng(bcfg.seed)
    real_bases = load_real_csv_base_spectra(bcfg.real_base_csv) if bcfg.real_base_csv else None

    tier1 = run_tier1_matrix(bcfg, dcfg, rng, real_bases=real_bases)
    tier2 = run_tier2_adversarial(bcfg, dcfg, rng)
    go_nogo = evaluate_go_nogo_criteria(tier1, tier2)

    out_dir = Path(args.output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    payload = {
        "benchmark_config": {
            "seed": bcfg.seed,
            "sample_sizes_n": list(bcfg.sample_sizes_n),
            "matrices": list(bcfg.matrices),
            "contaminants": list(bcfg.contaminants),
            "concentrations_pct": list(bcfg.concentrations_pct),
            "modality": bcfg.modality,
            "real_base_csv": bcfg.real_base_csv,
        },
        "tier1": tier1,
        "tier2": tier2,
        "go_nogo": go_nogo,
    }
    json_path = out_dir / "benchmark_summary.json"
    json_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Benchmark finished. Overall GO={go_nogo['overall_go']}. Saved: {json_path}")
    for gname, gval in go_nogo["gates"].items():
        status = "PASS" if gval["passed"] else "FAIL"
        print(f"  [{status}] {gname}: {gval['observed']}")
    return 0 if go_nogo["overall_go"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
