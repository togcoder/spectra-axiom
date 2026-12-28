"""Unit tests for v5/quant NIR conditioning preservation and chemometric spectral_ridge calibration."""

from __future__ import annotations

import json
import numpy as np
import pytest

from spectra_axiom.opus_io import condition_spectrum
from spectra_axiom.quant_assay import (
    QuantitativeAssayModel,
    _fit_ridge_svd_loo,
    calibrate_quantitative_assay,
)


def _gauss(wn: np.ndarray, mu: float, amp: float, fwhm: float) -> np.ndarray:
    sig = fwhm / (2.0 * np.sqrt(2.0 * np.log(2.0)))
    return amp * np.exp(-0.5 * ((wn - mu) / sig) ** 2)


def test_condition_spectrum_preserves_pure_nir_domain_without_arpls_distortion() -> None:
    wn_nir = 1e7 / np.arange(1100.0, 2500.0, 2.0)  # 4003.2 - 9090.9 cm^-1 (700 pts)
    y_nir = (
        0.20
        + 0.12 * (wn_nir - wn_nir.min()) / (wn_nir.max() - wn_nir.min())
        + _gauss(wn_nir, 5150.0, 0.35, 320.0)
        + _gauss(wn_nir, 6900.0, 0.22, 420.0)
    )
    sp = condition_spectrum(wn_nir, y_nir, modality="auto")
    assert sp.metadata.get("spectral_domain") == "nir"
    assert sp.metadata.get("midir_window_isolated") is False
    assert sp.wavenumbers.size == wn_nir.size
    assert float(np.max(np.abs(sp.baseline))) == 0.0
    assert np.allclose(sp.corrected, sp.absorbance, atol=1e-12)
    assert sp.modality == "transmission"

    # Mid-IR scan must still use mid_ir domain and arPLS baseline removal
    wn_mid = np.linspace(500.0, 4000.0, 1751)
    y_mid = 0.25 + _gauss(wn_mid, 1735.0, 0.85, 30.0) + _gauss(wn_mid, 1465.0, 0.55, 25.0)
    sp_mid = condition_spectrum(wn_mid, y_mid, modality="diamond_atr")
    assert sp_mid.metadata.get("spectral_domain") == "mid_ir"
    assert float(np.median(sp_mid.baseline)) > 0.15


def test_fit_ridge_svd_loo_matches_explicit_loo_to_machine_precision() -> None:
    rng = np.random.default_rng(2026)
    for n_samples, n_features in ((5, 60), (25, 180)):
        X = rng.normal(size=(n_samples, n_features))
        w_true = rng.normal(size=n_features) * 0.05
        y = 10.0 + X @ w_true + rng.normal(0.0, 0.05, size=n_samples)

        rmsep_svd, alpha_svd, _, _, _, loo_svd = _fit_ridge_svd_loo(X, y)
        loo_exp = np.empty(n_samples, dtype=np.float64)
        for i in range(n_samples):
            tr = np.ones(n_samples, dtype=bool)
            tr[i] = False
            xm = np.mean(X[tr], axis=0)
            ym = float(np.mean(y[tr]))
            U, s, Vt = np.linalg.svd(X[tr] - xm[None, :], full_matrices=False)
            w = Vt.T @ ((s / (s * s + alpha_svd)) * (U.T @ (y[tr] - ym)))
            loo_exp[i] = ym + float((X[i] - xm) @ w)

        rmsep_exp = float(np.sqrt(np.mean((y - loo_exp) ** 2)))
        assert float(np.max(np.abs(loo_svd - loo_exp))) < 1e-10
        assert pytest.approx(rmsep_svd, rel=1e-10, abs=1e-12) == rmsep_exp


def test_spectral_ridge_nir_multivariate_calibration_with_scatter_and_serialization() -> None:
    rng = np.random.default_rng(77)
    wn_nir = 1e7 / np.arange(1100.0, 2500.0, 4.0)  # 350 pts, non-uniform in cm^-1
    b_moist = _gauss(wn_nir, 5150.0, 1.0, 280.0) + _gauss(wn_nir, 6900.0, 0.55, 380.0)
    b_oil = _gauss(wn_nir, 4330.0, 0.85, 110.0) + _gauss(wn_nir, 5780.0, 0.65, 160.0)
    b_matrix = _gauss(wn_nir, 4760.0, 0.90, 240.0) + _gauss(wn_nir, 6400.0, 0.45, 320.0)

    n_total = 36
    c_oil = rng.uniform(2.0, 6.0, size=n_total)
    c_moist = rng.uniform(8.0, 13.0, size=n_total)
    slope_axis = (wn_nir - wn_nir.min()) / (wn_nir.max() - wn_nir.min())

    specs = []
    for i in range(n_total):
        offset = float(rng.uniform(0.08, 0.25))
        tilt = float(rng.uniform(-0.08, 0.12))
        y_spec = (
            offset
            + tilt * slope_axis
            + 0.03 * c_moist[i] * b_moist
            + 0.02 * c_oil[i] * b_oil
            + 0.35 * b_matrix
            + rng.normal(0.0, 2e-4, size=wn_nir.shape)
        )
        specs.append(condition_spectrum(wn_nir, y_spec, modality="auto"))

    mod = calibrate_quantitative_assay(
        specs[:26],
        c_oil[:26],
        model_id="nir_oil_synth",
        analyte_name="Oil",
        matrix_name="Grain",
        method="spectral_ridge",
        roi_window_cm1=(float(wn_nir.min()), float(wn_nir.max())),
    )
    assert mod.spectral_preprocess in ("raw_abs", "sg1_abs", "snv_abs", "corrected_l2")
    assert mod.wn_grid.size == wn_nir.size
    assert mod.loo_r2 > 0.99

    preds = [mod.predict(sp) for sp in specs[26:]]
    yhat = np.array([p.raw_unverified_estimate_wt_pct for p in preds])
    rmsep = float(np.sqrt(np.mean((yhat - c_oil[26:]) ** 2)))
    assert rmsep < 0.08

    # JSON serialization round-trip must preserve spectral_preprocess and predictions
    reloaded = QuantitativeAssayModel.from_dict(json.loads(json.dumps(mod.to_dict())))
    assert reloaded.spectral_preprocess == mod.spectral_preprocess
    yhat_rt = np.array([reloaded.predict(sp).raw_unverified_estimate_wt_pct for sp in specs[26:]])
    assert float(np.max(np.abs(yhat - yhat_rt))) < 1e-3


def test_spectral_ridge_midir_variable_thickness_ood_and_legacy_json() -> None:
    rng = np.random.default_rng(123)
    wn = np.linspace(500.0, 4000.0, 1751, dtype=np.float64)
    pe = _gauss(wn, 2918.0, 0.90, 44.0) + _gauss(wn, 2850.0, 0.72, 40.0) + _gauss(wn, 1465.0, 0.50, 36.0)
    va = _gauss(wn, 1738.0, 1.00, 44.0) + _gauss(wn, 1240.0, 0.80, 52.0)
    pdms = _gauss(wn, 1260.0, 0.80, 32.0) + _gauss(wn, 1020.0, 0.90, 84.0) + _gauss(wn, 798.0, 0.85, 52.0)

    concs = [2.0, 8.0, 14.0, 20.0, 28.0, 36.0, 44.0]
    cal_specs = []
    for c in concs:
        f = c / 100.0
        thick = float(rng.uniform(0.7, 1.4))
        bl = float(rng.uniform(0.10, 0.22)) + float(rng.uniform(0.05, 0.16)) * ((wn - 500.0) / 3500.0) ** 2
        y = thick * ((1.0 - f) * pe + f * va) + bl + rng.normal(0.0, 0.002, size=wn.shape)
        cal_specs.append(condition_spectrum(wn, np.maximum(y, 0.0), modality="diamond_atr", auto_denoise=False, suppress_water_vapor=False))

    mod = calibrate_quantitative_assay(
        cal_specs,
        concs,
        model_id="midir_eva_ridge",
        analyte_name="VA",
        matrix_name="EVA",
        method="spectral_ridge",
        roi_window_cm1=(650.0, 3600.0),
    )
    bl_in = 0.16 + 0.10 * ((wn - 500.0) / 3500.0) ** 2
    sp_in = condition_spectrum(wn, 1.15 * (0.78 * pe + 0.22 * va) + bl_in, modality="diamond_atr", auto_denoise=False, suppress_water_vapor=False)
    pr_in = mod.predict(sp_in)
    assert pr_in.certified_wt_pct is not None
    assert abs(pr_in.certified_wt_pct - 22.0) < 3.0

    sp_ood = condition_spectrum(wn, pdms, modality="diamond_atr", auto_denoise=False, suppress_water_vapor=False)
    assert mod.predict(sp_ood).certified_wt_pct is None

    sp_ext = condition_spectrum(wn, 0.20 * pe + 0.80 * va, modality="diamond_atr", auto_denoise=False, suppress_water_vapor=False)
    assert mod.predict(sp_ext).certified_wt_pct is None

    # Legacy JSON without spectral_preprocess defaults safely to corrected_l2
    d_legacy = mod.to_dict()
    d_legacy.pop("spectral_preprocess", None)
    reloaded_legacy = QuantitativeAssayModel.from_dict(d_legacy)
    assert reloaded_legacy.spectral_preprocess == "corrected_l2"
