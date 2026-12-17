"""North Star III (v1.2.0) — Industrial Incoming-Lot QC & Golden-Lot Envelopes.

Built for factory IQC/OQC release where a quality engineer has 5-20 OK reference
spectra of a qualified resin/adhesive/additive lot and must answer:
  1. Is the incoming lot statistically inside the qualified Golden-Lot envelope?
     (PASS / WARNING / FAIL_OUT_OF_SPEC with LOO-calibrated Hotelling T^2 & Q-SPE
     holding false-positive rate <= 2% on clean lots despite minor contact pressure
     and wavenumber calibration drift.)
  2. Does the incoming lot hide a 0.5-3.0 wt% trace foreign contaminant (e.g.,
     silicone mold release, ester plasticizer, amide slip agent, oxidation carbonyl,
     carbonate/talc filler bleed) that global correlation (r > 0.995) completely misses?
     (Solved via per-wavenumber variance-normalized matched-filter GLRT on the
     orthogonal lot residual, yielding localized anomaly peaks + chemical clue.)
  3. Can the calibrated Golden-Lot envelope be saved and reloaded directly inside
     a zero-code LocalLabPack JSON file?
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Sequence

import numpy as np
from scipy.signal import find_peaks

from spectra_axiom.opus_io import Spectrum


# Lightweight local chemical clue table for isolated trace-contaminant residual peaks
_TRACE_CLUE_BANDS: list[tuple[str, str, list[tuple[float, float]]]] = [
    ("silicone_pdms", "Silicone / PDMS (Si-CH3 / Si-O-Si)", [(1250.0, 1272.0), (1000.0, 1110.0), (780.0, 820.0)]),
    ("ester_plasticizer", "Ester / Phthalate / Plasticizer (C=O / C-O)", [(1718.0, 1755.0), (1230.0, 1295.0), (1100.0, 1190.0)]),
    ("oxidation_carbonyl", "Thermal/UV Oxidation Carbonyl (Ketone/Acid/Aldehyde)", [(1695.0, 1732.0)]),
    ("amide_slip_agent", "Amide / Erucamide / Oleamide Slip Agent (Amide I/II)", [(1625.0, 1665.0), (1530.0, 1570.0), (3250.0, 3380.0)]),
    ("moisture_hydroxyl", "Moisture / Alcohol / Hydrolysis (-OH)", [(3200.0, 3600.0), (1625.0, 1655.0)]),
    ("carbonate_filler", "Carbonate Mineral / CaCO3 (CO3 2-)", [(1390.0, 1480.0), (865.0, 885.0), (705.0, 720.0)]),
    ("silicate_talc_silica", "Silicate / Talc / Silica Dust (Si-O)", [(980.0, 1120.0), (655.0, 680.0)]),
    ("nitrile_rubber_cyanide", "Nitrile / Acrylonitrile (-C#N)", [(2220.0, 2255.0)]),
    ("isocyanate_unreacted", "Unreacted Isocyanate (-N=C=O)", [(2245.0, 2285.0)]),
    ("aromatic_contaminant", "Aromatic / Styrenic / Epoxy Residue", [(1590.0, 1620.0), (1490.0, 1520.0), (690.0, 710.0)]),
    ("fluoropolymer_ptfe", "Fluorocarbon / PTFE (C-F)", [(1140.0, 1230.0)]),
    ("sulfate_barium", "Sulfate / BaSO4 (SO4 2-)", [(1060.0, 1195.0), (605.0, 645.0)]),
]


@dataclass
class TraceAnomalyPeak:
    """Localized trace-contaminant peak detected by the orthogonal-residual GLRT scanner."""

    wavenumber_cm1: float
    residual_height: float
    glrt_z_score: float
    band_width_cm1: float
    est_area_pct: float
    chemical_clue_id: str
    chemical_clue_label: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "wavenumber_cm1": round(self.wavenumber_cm1, 1),
            "residual_height": round(self.residual_height, 5),
            "glrt_z_score": round(self.glrt_z_score, 2),
            "band_width_cm1": round(self.band_width_cm1, 1),
            "est_area_pct": round(self.est_area_pct, 3),
            "chemical_clue_id": self.chemical_clue_id,
            "chemical_clue_label": self.chemical_clue_label,
        }


@dataclass
class LotReleaseDecision:
    """Complete IQC/OQC incoming-lot release evaluation against a GoldenLotEnvelope."""

    sample_name: str
    envelope_id: str
    material_name: str
    verdict: str  # "PASS" | "WARNING" | "FAIL_OUT_OF_SPEC"
    hotelling_t2: float
    t2_limit: float
    q_residual: float
    q_limit: float
    max_glrt_z: float
    glrt_limit: float
    pearson_r: float
    min_pearson_r: float
    estimated_contaminant_pct: float
    shift_drift_cm1: float
    intensity_ratio: float
    localized_anomalies: list[TraceAnomalyPeak] = field(default_factory=list)
    diagnostic_codes: list[str] = field(default_factory=list)
    trace_clue_summary: str = ""
    residual_wavenumbers: list[float] = field(default_factory=list)
    residual_positive: list[float] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "sample_name": self.sample_name,
            "envelope_id": self.envelope_id,
            "material_name": self.material_name,
            "verdict": self.verdict,
            "hotelling_t2": round(self.hotelling_t2, 4),
            "t2_limit": round(self.t2_limit, 4),
            "q_residual": round(self.q_residual, 6),
            "q_limit": round(self.q_limit, 6),
            "max_glrt_z": round(self.max_glrt_z, 2),
            "glrt_limit": round(self.glrt_limit, 2),
            "pearson_r": round(self.pearson_r, 5),
            "min_pearson_r": round(self.min_pearson_r, 5),
            "estimated_contaminant_pct": round(self.estimated_contaminant_pct, 3),
            "shift_drift_cm1": round(self.shift_drift_cm1, 3),
            "intensity_ratio": round(self.intensity_ratio, 4),
            "localized_anomalies": [a.to_dict() for a in self.localized_anomalies],
            "diagnostic_codes": list(self.diagnostic_codes),
            "trace_clue_summary": self.trace_clue_summary,
            "notes": list(self.notes),
        }


def _resample_normalized(
    spec: Spectrum,
    wn_grid: np.ndarray,
    valid_mask: np.ndarray,
) -> tuple[np.ndarray, float]:
    """Interpolate baseline-corrected spectrum onto wn_grid and unit-L2 normalize on valid_mask."""
    w_src = spec.wavenumbers.astype(np.float64, copy=False)
    y_src = spec.corrected.astype(np.float64, copy=False)
    if w_src[0] > w_src[-1]:
        w_src = w_src[::-1]
        y_src = y_src[::-1]
    y_interp = np.interp(wn_grid, w_src, y_src)
    y_v = np.where(valid_mask, np.maximum(y_interp, 0.0), 0.0)
    norm = float(np.linalg.norm(y_v))
    if norm < 1e-9:
        return np.zeros_like(wn_grid), 0.0
    return y_v / norm, norm


def _matched_filter_glrt(
    wn: np.ndarray,
    res_pos: np.ndarray,
    sigma_loc: np.ndarray,
    valid_mask: np.ndarray,
) -> tuple[np.ndarray, np.ndarray]:
    """Multi-scale Gaussian matched-filter GLRT Z-score spectrum on positive lot residual."""
    n = wn.size
    dwn = max(abs(float(wn[-1] - wn[0])) / max(n - 1, 1), 0.5)
    z_best = np.zeros(n, dtype=np.float64)
    w_best = np.full(n, 18.0, dtype=np.float64)
    r_masked = np.where(valid_mask, np.maximum(res_pos, 0.0), 0.0)
    inv_var = np.where(valid_mask, 1.0 / np.maximum(sigma_loc * sigma_loc, 1e-12), 0.0)

    for fwhm in (12.0, 22.0, 40.0):
        sig_pts = max(1.0, (fwhm / 2.35482) / dwn)
        half = min(n // 4, max(3, int(round(3.0 * sig_pts))))
        kx = np.arange(-half, half + 1, dtype=np.float64)
        g = np.exp(-0.5 * (kx / sig_pts) ** 2)
        g2 = g * g
        num = np.convolve(r_masked * inv_var, g, mode="same")
        den = np.sqrt(np.maximum(np.convolve(inv_var, g2, mode="same"), 1e-12))
        z = np.where(valid_mask, num / den, 0.0)
        better = z > z_best
        z_best = np.where(better, z, z_best)
        w_best = np.where(better, fwhm, w_best)
    return z_best, w_best


def _clue_for_peak(wn_cm1: float, all_peak_wns: list[float]) -> tuple[str, str]:
    """Return best spectroscopic functional-group clue for a trace anomaly peak."""
    best_id = "unassigned_trace_band"
    best_lbl = f"Unknown Trace Band (~{wn_cm1:.0f} cm^-1)"
    best_hits = 0
    for cid, label, windows in _TRACE_CLUE_BANDS:
        if any(lo <= wn_cm1 <= hi for lo, hi in windows):
            hits = sum(1 for lo, hi in windows if any(lo <= p <= hi for p in all_peak_wns))
            if hits > best_hits:
                best_hits = hits
                best_id = cid
                best_lbl = label
    return best_id, best_lbl


def _fit_subspace(
    X_mat: np.ndarray,
    wn_grid: np.ndarray,
    valid_mask: np.ndarray,
    max_components: int,
    include_shift_mode: bool,
    include_tilt_mode: bool,
) -> dict[str, Any]:
    """Fit robust mean, PCA basis, physical shift/tilt nuisance modes, and eigenvalue floor."""
    n_lots, n_wn = X_mat.shape
    mu = np.median(X_mat, axis=0)
    mu = np.where(valid_mask, mu, 0.0)
    mu_norm = float(np.linalg.norm(mu))
    if mu_norm > 1e-9:
        mu = mu / mu_norm

    Xc = X_mat - mu[None, :]
    Xc[:, ~valid_mask] = 0.0

    # SVD of centered OK lot matrix
    U, s, Vt = np.linalg.svd(Xc, full_matrices=False)
    eigvals = (s * s) / max(n_lots - 1, 1)
    tot_var = float(np.sum(eigvals))
    # Cap PCA rank so we model real lot variance without swallowing future contaminants
    k_cap = min(max_components, max(1, n_lots - 2), 5)
    k = 1
    if tot_var > 1e-15:
        cum = np.cumsum(eigvals) / tot_var
        for j in range(min(k_cap, eigvals.size)):
            k = j + 1
            if cum[j] >= 0.94:
                break
    P_pca = Vt[:k].copy()  # (k, n_wn)
    lam_pca = eigvals[:k].copy()
    # Shrink small eigenvalues toward median/floor so T^2 never explodes on tight synthetic/clean lots
    lam_floor = max(float(np.mean(eigvals)) * 0.08 if eigvals.size else 1e-8, 1e-7)
    lam_reg = np.maximum(lam_pca, lam_floor)

    # Physical nuisance modes: wavenumber-shift derivative d(mu)/d(wn) + ATR chromatic tilt (u * mu)
    nuisance_vecs: list[np.ndarray] = []
    shift_norm = 0.0
    if include_shift_mode:
        dmu = np.gradient(mu, wn_grid)
        dmu = np.where(valid_mask, dmu, 0.0)
        shift_norm = float(np.linalg.norm(dmu))
        if shift_norm > 1e-12:
            nuisance_vecs.append(dmu / shift_norm)
    if include_tilt_mode:
        wn_mid = 0.5 * (float(wn_grid[0]) + float(wn_grid[-1]))
        wn_half = max(0.5 * abs(float(wn_grid[-1] - wn_grid[0])), 10.0)
        tilt = ((wn_grid - wn_mid) / wn_half) * mu
        tilt = np.where(valid_mask, tilt, 0.0)
        tn = float(np.linalg.norm(tilt))
        if tn > 1e-12:
            nuisance_vecs.append(tilt / tn)

    # Orthogonalize nuisance modes against P_pca (Gram-Schmidt) so they don't distort T^2 scores
    nuis_ortho: list[np.ndarray] = []
    for nv in nuisance_vecs:
        v = nv.copy()
        for row in P_pca:
            v -= float(np.dot(v, row)) * row
        for prev in nuis_ortho:
            v -= float(np.dot(v, prev)) * prev
        vn = float(np.linalg.norm(v))
        if vn > 1e-6:
            nuis_ortho.append(v / vn)

    P_nuis = np.vstack(nuis_ortho) if nuis_ortho else np.zeros((0, n_wn), dtype=np.float64)
    return {
        "mu": mu,
        "P_pca": P_pca,
        "lam_reg": lam_reg,
        "P_nuis": P_nuis,
        "shift_norm": shift_norm,
        "dmu_unit": nuisance_vecs[0] if (include_shift_mode and nuisance_vecs) else np.zeros(n_wn),
    }


def _project_residual(
    x: np.ndarray,
    model: dict[str, Any],
    max_shift_cm1: float = 2.0,
) -> dict[str, Any]:
    """Project normalized spectrum x onto Golden-Lot subspace & compute T^2, Q, shift, residual."""
    mu = model["mu"]
    P_pca = model["P_pca"]
    lam_reg = model["lam_reg"]
    P_nuis = model["P_nuis"]
    shift_norm = float(model["shift_norm"])
    dmu_unit = model["dmu_unit"]

    dx = x - mu
    scores = P_pca @ dx
    t2 = float(np.sum((scores * scores) / lam_reg))
    recon = mu + P_pca.T @ scores

    # Estimate physical shift drift (cm^-1), capped at +/- max_shift_cm1 so genuine chemical band shifts aren't absorbed!
    shift_cm1 = 0.0
    if P_nuis.shape[0] > 0:
        dx_rem = x - recon
        c_nuis = P_nuis @ dx_rem
        if shift_norm > 1e-12:
            raw_shift = float(np.dot(dx_rem, dmu_unit)) / shift_norm
            shift_cm1 = float(np.clip(raw_shift, -max_shift_cm1, max_shift_cm1))
            # Cap first nuisance coefficient (shift) to physical instrument drift bound
            max_c0 = max_shift_cm1 * shift_norm
            c_nuis[0] = float(np.clip(c_nuis[0], -max_c0, max_c0))
        if c_nuis.size >= 2:
            # Cap chromatic contact tilt to <= 12% of unit norm
            c_nuis[1] = float(np.clip(c_nuis[1], -0.12, 0.12))
        recon = recon + P_nuis.T @ c_nuis

    residual = x - recon
    q_spe = float(np.dot(residual, residual))
    return {
        "scores": scores,
        "t2": t2,
        "q_spe": q_spe,
        "shift_cm1": shift_cm1,
        "residual": residual,
        "recon": recon,
    }


@dataclass
class GoldenLotEnvelope:
    """Calibrated incoming-lot Golden-Lot statistical control envelope (JSON-serializable)."""

    envelope_id: str
    material_name: str
    modality: str
    n_training_lots: int
    created_at_utc: str
    wn_grid: np.ndarray
    valid_mask: np.ndarray
    mu: np.ndarray
    P_pca: np.ndarray
    lam_reg: np.ndarray
    P_nuis: np.ndarray
    shift_norm: float
    dmu_unit: np.ndarray
    sigma_loc: np.ndarray
    mean_raw_norm: float
    std_raw_norm: float
    t2_limit: float
    q_limit: float
    glrt_limit: float
    min_pearson_r: float
    alpha_fpr_target: float = 0.02
    loo_t2_values: list[float] = field(default_factory=list)
    loo_q_values: list[float] = field(default_factory=list)
    loo_glrt_values: list[float] = field(default_factory=list)
    supplier_lot_ids: list[str] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)

    def _model_dict(self) -> dict[str, Any]:
        return {
            "mu": self.mu,
            "P_pca": self.P_pca,
            "lam_reg": self.lam_reg,
            "P_nuis": self.P_nuis,
            "shift_norm": self.shift_norm,
            "dmu_unit": self.dmu_unit,
        }

    def evaluate(
        self,
        spec: Spectrum,
        *,
        sample_name: str | None = None,
    ) -> LotReleaseDecision:
        """Evaluate an incoming lot spectrum against this Golden-Lot envelope."""
        sname = sample_name or str(spec.metadata.get("sample_name") or spec.metadata.get("filename") or "incoming_lot")
        x_norm, raw_norm = _resample_normalized(spec, self.wn_grid, self.valid_mask)
        if raw_norm <= 1e-9:
            return LotReleaseDecision(
                sample_name=sname,
                envelope_id=self.envelope_id,
                material_name=self.material_name,
                verdict="FAIL_OUT_OF_SPEC",
                hotelling_t2=999.0,
                t2_limit=self.t2_limit,
                q_residual=1.0,
                q_limit=self.q_limit,
                max_glrt_z=0.0,
                glrt_limit=self.glrt_limit,
                pearson_r=0.0,
                min_pearson_r=self.min_pearson_r,
                estimated_contaminant_pct=100.0,
                shift_drift_cm1=0.0,
                intensity_ratio=0.0,
                diagnostic_codes=["QC_NO_SIGNAL_OR_EMPTY"],
                notes=["Incoming lot spectrum has near-zero absorbance signal (check ATR contact/crystal)."],
            )

        proj = _project_residual(x_norm, self._model_dict())
        t2 = float(proj["t2"])
        q_spe = float(proj["q_spe"])
        shift_cm1 = float(proj["shift_cm1"])
        residual = np.where(self.valid_mask, proj["residual"], 0.0)
        res_pos = np.maximum(residual, 0.0)

        # Pearson r on valid points
        xv = x_norm[self.valid_mask]
        mv = self.mu[self.valid_mask]
        c_mat = np.corrcoef(xv, mv)
        pearson_r = float(c_mat[0, 1]) if np.isfinite(c_mat[0, 1]) else 0.0

        # Localized matched-filter GLRT trace contaminant scanner
        z_curve, w_curve = _matched_filter_glrt(self.wn_grid, res_pos, self.sigma_loc, self.valid_mask)
        max_z = float(np.max(z_curve)) if z_curve.size else 0.0

        dwn = max(abs(float(self.wn_grid[-1] - self.wn_grid[0])) / max(self.wn_grid.size - 1, 1), 0.5)
        min_dist = max(4, int(round(32.0 / dwn)))
        # Trigger anomaly peak extraction above 0.85 * glrt_limit so warnings & fails both report peaks
        pk_thresh = max(self.glrt_limit * 0.90, 4.5)
        pks, _ = find_peaks(z_curve, height=pk_thresh, prominence=1.5, distance=min_dist)

        total_area = max(float(np.sum(np.abs(x_norm[self.valid_mask]))), 1e-9)
        raw_pks_wn = [float(self.wn_grid[idx]) for idx in pks]
        anomalies: list[TraceAnomalyPeak] = []
        for idx in pks:
            z_val = float(z_curve[idx])
            wn_c = float(self.wn_grid[idx])
            bw = float(w_curve[idx])
            win_m = self.valid_mask & (np.abs(self.wn_grid - wn_c) <= bw)
            peak_area = float(np.sum(res_pos[win_m]))
            est_pct = min(100.0, (peak_area / total_area) * 100.0)
            cid, clbl = _clue_for_peak(wn_c, raw_pks_wn)
            anomalies.append(
                TraceAnomalyPeak(
                    wavenumber_cm1=wn_c,
                    residual_height=float(res_pos[idx]),
                    glrt_z_score=z_val,
                    band_width_cm1=bw,
                    est_area_pct=est_pct,
                    chemical_clue_id=cid,
                    chemical_clue_label=clbl,
                )
            )
        anomalies.sort(key=lambda a: a.glrt_z_score, reverse=True)
        anomalies = anomalies[:8]

        # Estimate total trace foreign fraction from positive residual area above 2*sigma_loc
        sig_pos_mask = self.valid_mask & (res_pos > 2.2 * self.sigma_loc)
        est_contam_pct = min(100.0, (float(np.sum(res_pos[sig_pos_mask])) / total_area) * 100.0)
        intensity_ratio = raw_norm / max(self.mean_raw_norm, 1e-9)

        # Disposition rules + structured diagnostic codes
        codes: list[str] = []
        notes: list[str] = []
        fail_flags = 0
        warn_flags = 0

        if q_spe > self.q_limit:
            fail_flags += 1
            codes.append("QC_Q_RESIDUAL_FAIL")
            notes.append(f"Q-residual ({q_spe:.5f}) exceeds LOO Golden-Lot limit ({self.q_limit:.5f}).")
        elif q_spe > 0.85 * self.q_limit:
            warn_flags += 1
            codes.append("QC_Q_RESIDUAL_WARNING")
            notes.append(f"Q-residual ({q_spe:.5f}) approaching upper warning limit ({self.q_limit:.5f}).")

        if max_z > self.glrt_limit and any(a.glrt_z_score > self.glrt_limit for a in anomalies):
            fail_flags += 1
            codes.append("QC_TRACE_CONTAMINANT_DETECTED")
            top_a = anomalies[0]
            notes.append(
                f"Localized GLRT trace anomaly at {top_a.wavenumber_cm1:.1f} cm^-1 "
                f"(Z={top_a.glrt_z_score:.1f} > limit {self.glrt_limit:.1f}; est. {est_contam_pct:.2f}% area; "
                f"clue: {top_a.chemical_clue_label})."
            )
        elif max_z > 0.88 * self.glrt_limit:
            warn_flags += 1
            codes.append("QC_TRACE_ANOMALY_WARNING")

        if t2 > self.t2_limit:
            fail_flags += 1
            codes.append("QC_HOTELLING_T2_FAIL")
            notes.append(f"Hotelling T^2 ({t2:.2f}) exceeds Golden-Lot subspace limit ({self.t2_limit:.2f}).")
        elif t2 > 0.85 * self.t2_limit:
            warn_flags += 1
            codes.append("QC_HOTELLING_T2_WARNING")

        if pearson_r < self.min_pearson_r:
            fail_flags += 1
            codes.append("QC_CORRELATION_FAIL")
            notes.append(f"Lot correlation r={pearson_r:.4f} below minimum spec ({self.min_pearson_r:.4f}).")

        if intensity_ratio < 0.35 or intensity_ratio > 2.8:
            warn_flags += 1
            codes.append("QC_CONTACT_PRESSURE_DRIFT")
            notes.append(f"Absorbance scale ratio ({intensity_ratio:.2f}x) suggests atypical ATR contact or thickness.")

        if fail_flags > 0:
            verdict = "FAIL_OUT_OF_SPEC"
        elif warn_flags > 0:
            verdict = "WARNING"
        else:
            verdict = "PASS"
            codes.append("QC_GOLDEN_LOT_PASS")
            notes.append(
                f"Incoming lot PASSES Golden-Lot '{self.material_name}' (r={pearson_r:.5f}, "
                f"T^2={t2:.2f}/{self.t2_limit:.2f}, Q={q_spe:.5f}/{self.q_limit:.5f}, max_Z={max_z:.2f}/{self.glrt_limit:.2f})."
            )

        clue_summary = ""
        if anomalies:
            uniq_clues: list[str] = []
            for a in anomalies[:4]:
                if a.chemical_clue_label not in uniq_clues:
                    uniq_clues.append(a.chemical_clue_label)
            clue_summary = "; ".join(uniq_clues)

        return LotReleaseDecision(
            sample_name=sname,
            envelope_id=self.envelope_id,
            material_name=self.material_name,
            verdict=verdict,
            hotelling_t2=t2,
            t2_limit=self.t2_limit,
            q_residual=q_spe,
            q_limit=self.q_limit,
            max_glrt_z=max_z,
            glrt_limit=self.glrt_limit,
            pearson_r=pearson_r,
            min_pearson_r=self.min_pearson_r,
            estimated_contaminant_pct=est_contam_pct,
            shift_drift_cm1=shift_cm1,
            intensity_ratio=intensity_ratio,
            localized_anomalies=anomalies,
            diagnostic_codes=codes,
            trace_clue_summary=clue_summary,
            residual_wavenumbers=[round(float(v), 2) for v in self.wn_grid[::4]],
            residual_positive=[round(float(v), 6) for v in res_pos[::4]],
            notes=notes,
        )

    def to_dict(self) -> dict[str, Any]:
        """Serialize envelope into compact JSON-safe dictionary for LocalLabPack storage."""
        return {
            "envelope_id": self.envelope_id,
            "material_name": self.material_name,
            "modality": self.modality,
            "n_training_lots": int(self.n_training_lots),
            "created_at_utc": self.created_at_utc,
            "wn_grid": [round(float(v), 3) for v in self.wn_grid],
            "valid_mask": [bool(v) for v in self.valid_mask],
            "mu": [round(float(v), 7) for v in self.mu],
            "P_pca": [[round(float(x), 7) for x in row] for row in self.P_pca],
            "lam_reg": [float(v) for v in self.lam_reg],
            "P_nuis": [[round(float(x), 7) for x in row] for row in self.P_nuis],
            "shift_norm": float(self.shift_norm),
            "dmu_unit": [round(float(v), 7) for v in self.dmu_unit],
            "sigma_loc": [round(float(v), 7) for v in self.sigma_loc],
            "mean_raw_norm": float(self.mean_raw_norm),
            "std_raw_norm": float(self.std_raw_norm),
            "t2_limit": float(self.t2_limit),
            "q_limit": float(self.q_limit),
            "glrt_limit": float(self.glrt_limit),
            "min_pearson_r": float(self.min_pearson_r),
            "alpha_fpr_target": float(self.alpha_fpr_target),
            "loo_t2_values": [round(float(v), 4) for v in self.loo_t2_values],
            "loo_q_values": [round(float(v), 7) for v in self.loo_q_values],
            "loo_glrt_values": [round(float(v), 3) for v in self.loo_glrt_values],
            "supplier_lot_ids": list(self.supplier_lot_ids),
            "metadata": dict(self.metadata),
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "GoldenLotEnvelope":
        """Deserialize a GoldenLotEnvelope from LocalLabPack JSON."""
        wn = np.asarray(data["wn_grid"], dtype=np.float64)
        p_nuis_raw = data.get("P_nuis", [])
        p_nuis = np.asarray(p_nuis_raw, dtype=np.float64) if p_nuis_raw else np.zeros((0, wn.size), dtype=np.float64)
        return cls(
            envelope_id=str(data["envelope_id"]),
            material_name=str(data["material_name"]),
            modality=str(data.get("modality", "diamond_atr")),
            n_training_lots=int(data.get("n_training_lots", 0)),
            created_at_utc=str(data.get("created_at_utc", "")),
            wn_grid=wn,
            valid_mask=np.asarray(data["valid_mask"], dtype=bool),
            mu=np.asarray(data["mu"], dtype=np.float64),
            P_pca=np.asarray(data["P_pca"], dtype=np.float64),
            lam_reg=np.asarray(data["lam_reg"], dtype=np.float64),
            P_nuis=p_nuis,
            shift_norm=float(data.get("shift_norm", 0.0)),
            dmu_unit=np.asarray(data.get("dmu_unit", np.zeros(wn.size)), dtype=np.float64),
            sigma_loc=np.asarray(data["sigma_loc"], dtype=np.float64),
            mean_raw_norm=float(data.get("mean_raw_norm", 1.0)),
            std_raw_norm=float(data.get("std_raw_norm", 0.0)),
            t2_limit=float(data["t2_limit"]),
            q_limit=float(data["q_limit"]),
            glrt_limit=float(data["glrt_limit"]),
            min_pearson_r=float(data.get("min_pearson_r", 0.985)),
            alpha_fpr_target=float(data.get("alpha_fpr_target", 0.02)),
            loo_t2_values=[float(v) for v in data.get("loo_t2_values", [])],
            loo_q_values=[float(v) for v in data.get("loo_q_values", [])],
            loo_glrt_values=[float(v) for v in data.get("loo_glrt_values", [])],
            supplier_lot_ids=[str(s) for s in data.get("supplier_lot_ids", [])],
            metadata=dict(data.get("metadata", {})),
        )


def build_golden_lot_envelope(
    ok_spectra: Sequence[Spectrum],
    *,
    envelope_id: str,
    material_name: str,
    max_components: int = 3,
    alpha_fpr_target: float = 0.02,
    include_shift_mode: bool = True,
    include_tilt_mode: bool = True,
    grid_points: int = 850,
    metadata: dict[str, Any] | None = None,
) -> GoldenLotEnvelope:
    """Calibrate a GoldenLotEnvelope from 5-20 OK lot spectra via Leave-One-Out SPC.

    Uses robust median center, low-rank SVD lot-variance subspace, bounded physical
    shift-derivative & ATR-tilt nuisance modes, and LOO calibration of Hotelling T^2,
    Q-residual (SPE), and localized matched-filter GLRT thresholds targeting FPR <= 2%.
    """
    n_lots = len(ok_spectra)
    if n_lots < 3:
        raise ValueError(f"GoldenLotEnvelope requires at least 3 OK lot spectra (recommended 5-20); got {n_lots}.")

    # Build common ascending wavenumber grid covering intersection of all OK spectra
    lo_wn = max(float(np.min(s.wavenumbers)) for s in ok_spectra)
    hi_wn = min(float(np.max(s.wavenumbers)) for s in ok_spectra)
    if hi_wn - lo_wn < 200.0:
        raise ValueError("OK lot spectra do not share a sufficient overlapping wavenumber range.")
    wn_grid = np.linspace(lo_wn, hi_wn, int(grid_points), dtype=np.float64)

    # Intersect valid masks across all OK spectra (preserves diamond / CO2 blind zones)
    valid_mask = np.ones_like(wn_grid, dtype=bool)
    for s in ok_spectra:
        ws = s.wavenumbers.astype(np.float64, copy=False)
        ms = s.valid_mask.astype(np.float64, copy=False)
        if ws[0] > ws[-1]:
            ws = ws[::-1]
            ms = ms[::-1]
        valid_mask &= np.interp(wn_grid, ws, ms) > 0.5
    if int(np.sum(valid_mask)) < 32:
        valid_mask = np.ones_like(wn_grid, dtype=bool)

    X_rows: list[np.ndarray] = []
    raw_norms: list[float] = []
    lot_ids: list[str] = []
    for idx, s in enumerate(ok_spectra):
        xn, rn = _resample_normalized(s, wn_grid, valid_mask)
        if rn <= 1e-9:
            raise ValueError(f"OK lot spectrum #{idx} has near-zero signal.")
        X_rows.append(xn)
        raw_norms.append(rn)
        lot_ids.append(str(s.metadata.get("sample_name") or s.metadata.get("filename") or f"lot_{idx+1}"))
    X_mat = np.vstack(X_rows)

    # Full-sample subspace fit
    full_model = _fit_subspace(
        X_mat, wn_grid, valid_mask,
        max_components=max_components,
        include_shift_mode=include_shift_mode,
        include_tilt_mode=include_tilt_mode,
    )

    # Leave-One-Out calibration of T^2, Q-SPE, per-wavenumber residual std sigma_loc, and GLRT Z
    loo_t2: list[float] = []
    loo_q: list[float] = []
    loo_res_mat = np.zeros_like(X_mat)
    loo_r_vals: list[float] = []
    for i in range(n_lots):
        mask_tr = np.ones(n_lots, dtype=bool)
        mask_tr[i] = False
        sub_model = _fit_subspace(
            X_mat[mask_tr], wn_grid, valid_mask,
            max_components=max_components,
            include_shift_mode=include_shift_mode,
            include_tilt_mode=include_tilt_mode,
        )
        proj_i = _project_residual(X_mat[i], sub_model)
        loo_t2.append(float(proj_i["t2"]))
        loo_q.append(float(proj_i["q_spe"]))
        loo_res_mat[i] = proj_i["residual"]
        c_m = np.corrcoef(X_mat[i][valid_mask], sub_model["mu"][valid_mask])
        loo_r_vals.append(float(c_m[0, 1]) if np.isfinite(c_m[0, 1]) else 0.99)

    # Per-wavenumber LOO residual std with smooth local noise floor so empty quiet windows
    # stay ultra-sensitive to 0.5-1% contaminants while high-variance band shoulders stay calm
    emp_std = np.std(loo_res_mat, axis=0, ddof=1) if n_lots > 2 else np.std(loo_res_mat, axis=0)
    # Estimate broadband spectral noise floor from quiet 2500-2750 / 3750-3950 or median emp_std
    med_std = float(np.median(emp_std[valid_mask])) if np.any(valid_mask) else 1e-4
    floor_std = max(med_std * 0.65, 2.5e-4)
    # Mild local smoothing of emp_std (5-point kernel) to prevent single-point variance underestimates
    k5 = np.array([0.15, 0.20, 0.30, 0.20, 0.15], dtype=np.float64)
    emp_std_sm = np.convolve(emp_std, k5, mode="same")
    sigma_loc = np.sqrt(emp_std_sm * emp_std_sm + floor_std * floor_std)

    # Compute LOO GLRT max Z across clean holdout lots (using out-of-fold sigma_loc)
    loo_glrt: list[float] = []
    for i in range(n_lots):
        z_i, _ = _matched_filter_glrt(wn_grid, np.maximum(loo_res_mat[i], 0.0), sigma_loc, valid_mask)
        loo_glrt.append(float(np.max(z_i)) if z_i.size else 0.0)

    # Finite-sample conservative calibration targeting FPR <= alpha_fpr_target (default 2%)
    # Uses max(LOO_max * finite_sample_margin, mean + k_sigma * std)
    # Small-sample multiplier shrinks cleanly as n_lots grows (5 -> 1.55x, 10 -> 1.35x, 20 -> 1.22x)
    fin_mult = 1.0 + 1.15 / np.sqrt(max(float(n_lots), 3.0))
    z_tail = 2.65 if alpha_fpr_target <= 0.02 else 2.20

    t2_arr = np.asarray(loo_t2, dtype=np.float64)
    q_arr = np.asarray(loo_q, dtype=np.float64)
    g_arr = np.asarray(loo_glrt, dtype=np.float64)

    t2_limit = float(max(
        np.max(t2_arr) * fin_mult,
        np.mean(t2_arr) + z_tail * max(float(np.std(t2_arr, ddof=1)), 0.25 * float(np.mean(t2_arr))),
        6.0,
    ))
    q_limit = float(max(
        np.max(q_arr) * fin_mult,
        np.mean(q_arr) + z_tail * max(float(np.std(q_arr, ddof=1)), 0.25 * float(np.mean(q_arr))),
        1e-5,
    ))
    glrt_limit = float(max(
        np.max(g_arr) * (1.0 + 0.60 / np.sqrt(max(float(n_lots), 3.0))),
        np.mean(g_arr) + (z_tail + 0.4) * max(float(np.std(g_arr, ddof=1)), 0.35),
        6.0,
    ))
    min_r = float(min(0.995, max(0.92, float(np.min(loo_r_vals)) - 0.008)))

    return GoldenLotEnvelope(
        envelope_id=envelope_id,
        material_name=material_name,
        modality=ok_spectra[0].modality,
        n_training_lots=n_lots,
        created_at_utc=datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        wn_grid=wn_grid,
        valid_mask=valid_mask,
        mu=full_model["mu"],
        P_pca=full_model["P_pca"],
        lam_reg=full_model["lam_reg"],
        P_nuis=full_model["P_nuis"],
        shift_norm=float(full_model["shift_norm"]),
        dmu_unit=full_model["dmu_unit"],
        sigma_loc=sigma_loc,
        mean_raw_norm=float(np.mean(raw_norms)),
        std_raw_norm=float(np.std(raw_norms, ddof=1)) if n_lots > 1 else 0.0,
        t2_limit=t2_limit,
        q_limit=q_limit,
        glrt_limit=glrt_limit,
        min_pearson_r=min_r,
        alpha_fpr_target=alpha_fpr_target,
        loo_t2_values=loo_t2,
        loo_q_values=loo_q,
        loo_glrt_values=loo_glrt,
        supplier_lot_ids=lot_ids,
        metadata=dict(metadata or {}),
    )
