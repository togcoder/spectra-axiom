"""Industrial Incoming-Lot QC & Golden-Lot Envelopes (Cross-Validated PCA T² + Q + Multi-Band Change Naming).

Built for factory IQC/OQC release where a quality engineer has 3-20+ OK reference
spectra of a qualified material lot and must answer:
  1. Is the incoming lot statistically inside the qualified Golden-Lot envelope?
     (PASS / WARNING / FAIL_OUT_OF_SPEC via mean-centered PCA Hotelling T² and Q-SPE
     on unit-L2 normalized, sub-pixel shift-registered spectra, with out-of-fold
     cross-validated control limits: Leave-One-Cluster-Out when tight technical
     replicates are detected [Kaufman-Rousseeuw silhouette >= 0.70], falling back
     cleanly to Leave-One-Out otherwise; exact 2-test joint FPR alpha/2 via
     Tracy-Young-Mason (1992) predictive F / OOF moment-matched chi-square for T²
     and unbiased Box (1954) chi-square on the OOF residual covariance for Q.)
  2. When a lot diverges, what functional-group change explains the orthogonal residual?
     (Multi-scale signed Gaussian matched-filter GLRT with bipolar shift-dipole veto
     and multi-band spectroscopic confirmation — strictly an explanation/naming layer,
     not a competing pass/fail gate.)
  3. Are all training OK lots themselves clean, or is an outlier lot contaminating
     the calibration set? (Automatic Training-Lot Purity Audit via robust MAD Z-scores
     on out-of-fold Q residuals.)
  4. Can the calibrated Golden-Lot envelope be saved and reloaded directly inside
     a zero-code LocalLabPack JSON file?
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Sequence

import numpy as np
from scipy import stats
from scipy.cluster.hierarchy import fcluster, linkage
from scipy.interpolate import CubicSpline
from scipy.signal import find_peaks
from scipy.spatial.distance import pdist, squareform

from spectra_axiom.opus_io import Spectrum


# Empirically chosen from the Round 7 DEV sample-size curve (n_train = 5, 8, 10, 15, 20, 30):
# below 15 reference spectra, CV-PCA T^2+Q control limits lack degrees of freedom and catch drops sharply.
MIN_REFERENCE_SPECTRA: int = 15
LOT_QC_VALIDATION_STATUS: str = "NOT_VALIDATED"
LOT_QC_UNVERIFIED_PREFIX: str = "Chưa kiểm chứng"
LOT_QC_UNVERIFIED_WARNING_VI: str = (
    "Chưa kiểm chứng — kiểm lô Golden-Lot chưa đạt cổng kiểm định độc lập trên dữ liệu thực "
    "(vòng 6 giấu kín: báo nhầm 16,1%, bắt được 39,3%); kết luận chỉ để tham khảo nội bộ, "
    "không dùng để tự động phê duyệt hay từ chối lô hàng."
)
LOT_QC_UNVERIFIED_WARNING_EN: str = (
    "NOT VALIDATED (Chưa kiểm chứng) — Golden-Lot QC has not passed independent real-data validation "
    "(Round 6 held-out: 16.1% FPR, 39.3% catch); verdict is for internal reference only and must not "
    "be used for automated lot release or rejection."
)


def format_insufficient_reference_summary(
    n_ref: int,
    min_ref: int = MIN_REFERENCE_SPECTRA,
    *,
    lang: str = "vi",
) -> str:
    need = max(0, int(min_ref) - int(n_ref))
    if lang == "vi":
        return (
            f"{LOT_QC_UNVERIFIED_PREFIX} — KHÔNG KẾT LUẬN ĐẠT/KHÔNG ĐẠT: mới có {n_ref}/{min_ref} phổ chuẩn, "
            f"cần đo thêm ít nhất {need} phổ chuẩn nữa trước khi kiểm lô."
        )
    return (
        f"NOT VALIDATED ({LOT_QC_UNVERIFIED_PREFIX}) — NO PASS/FAIL VERDICT: only {n_ref}/{min_ref} reference "
        f"spectra provided; measure at least {need} more reference spectra before lot screening."
    )


# Universal Mid-IR vibrational group-frequency clue table (used with multi-band confirmation in _clue_for_peak)
_TRACE_CLUE_BANDS: list[tuple[str, str, list[tuple[float, float]]]] = [
    ("silicone_pdms", "Silicone / PDMS (Si-CH3 / Si-O-Si)", [(1250.0, 1272.0), (1000.0, 1110.0), (780.0, 820.0)]),
    ("ester_plasticizer", "Ester / Phthalate / Plasticizer (C=O / C-O)", [(1722.0, 1758.0), (1230.0, 1295.0), (1100.0, 1195.0)]),
    ("oxidation_carbonyl", "Thermal/UV Oxidation Carbonyl (Ketone/Acid/Aldehyde)", [(1685.0, 1732.0)]),
    ("amide_slip_agent", "Amide / Protein / Slip Agent (Amide I/II)", [(1625.0, 1675.0), (1515.0, 1575.0)]),
    ("moisture_hydroxyl", "Moisture / Alcohol / Hydrolysis (-OH)", [(3180.0, 3600.0)]),
    ("carbonate_filler", "Carbonate Mineral / CaCO3 (CO3 2-)", [(1390.0, 1480.0), (866.0, 886.0), (705.0, 720.0)]),
    ("silicate_talc_silica", "Silicate / Talc / Silica Dust (Si-O)", [(980.0, 1120.0), (3665.0, 3690.0), (655.0, 682.0), (775.0, 805.0)]),
    ("nitrile_rubber_cyanide", "Nitrile / Acrylonitrile (-C#N)", [(2220.0, 2252.0)]),
    ("isocyanate_unreacted", "Unreacted Isocyanate (-N=C=O)", [(2255.0, 2285.0)]),
    ("aromatic_contaminant", "Aromatic / Styrenic / Epoxy Residue", [(1585.0, 1620.0), (1488.0, 1520.0), (690.0, 710.0), (735.0, 770.0), (815.0, 845.0), (3025.0, 3090.0)]),
    ("fluoropolymer_ptfe", "Fluorocarbon / PTFE (C-F)", [(1140.0, 1170.0), (1195.0, 1235.0), (615.0, 650.0)]),
    ("sulfate_barium", "Sulfate / BaSO4 (SO4 2-)", [(1060.0, 1195.0), (600.0, 645.0)]),
    ("alkene_unsaturation", "Alkene / Unsaturated Lipid (=C-H / C=C)", [(3000.0, 3022.0), (960.0, 978.0)]),
    ("carbohydrate_polysaccharide", "Carbohydrate / Starch / Sugar (C-O-C / C-O)", [(985.0, 1160.0), (840.0, 950.0)]),
    ("sulfoxide_aging", "Sulfoxide Oxidative Aging (S=O)", [(1018.0, 1048.0)]),
    ("aliphatic_hydrocarbon", "Aliphatic Hydrocarbon (CH2/CH3)", [(2845.0, 2965.0), (1450.0, 1475.0), (1370.0, 1388.0)]),
    ("organochlorine_pvc", "Organochlorine / PVC (C-Cl)", [(605.0, 645.0), (680.0, 700.0), (1245.0, 1265.0)]),
]


@dataclass
class TraceAnomalyPeak:
    """Localized change-explanation peak identified on the orthogonal PCA residual."""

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
    """Complete IQC/OQC incoming-lot evaluation against a GoldenLotEnvelope (currently NOT_VALIDATED)."""

    sample_name: str
    envelope_id: str
    material_name: str
    verdict: str  # "PASS" | "WARNING" | "FAIL_OUT_OF_SPEC" | "INSUFFICIENT_REFERENCE_SPECTRA"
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
    lot_verdict_issued: bool = True
    n_reference_spectra: int = 0
    min_reference_spectra: int = MIN_REFERENCE_SPECTRA
    additional_spectra_needed: int = 0
    validation_status: str = LOT_QC_VALIDATION_STATUS
    validation_warning_vi: str = LOT_QC_UNVERIFIED_WARNING_VI
    validation_warning_en: str = LOT_QC_UNVERIFIED_WARNING_EN
    summary_vi: str = ""
    summary_en: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "sample_name": self.sample_name,
            "envelope_id": self.envelope_id,
            "material_name": self.material_name,
            "verdict": self.verdict,
            "lot_verdict_issued": bool(self.lot_verdict_issued),
            "n_reference_spectra": int(self.n_reference_spectra),
            "min_reference_spectra": int(self.min_reference_spectra),
            "additional_spectra_needed": int(self.additional_spectra_needed),
            "validation_status": self.validation_status,
            "validation_warning_vi": self.validation_warning_vi,
            "validation_warning_en": self.validation_warning_en,
            "summary_vi": self.summary_vi,
            "summary_en": self.summary_en,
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


def _shift_spectrum_cubic(
    wn_grid: np.ndarray,
    x: np.ndarray,
    valid_mask: np.ndarray,
    shift_cm1: float,
) -> np.ndarray:
    """Exact sub-pixel CubicSpline shift registration on wn_grid (eliminates Taylor curvature ghosting)."""
    if abs(shift_cm1) < 1e-5 or wn_grid.size < 8:
        return x.copy()
    cs = CubicSpline(wn_grid, x, bc_type="natural", extrapolate=True)
    xq = np.clip(wn_grid + shift_cm1, float(wn_grid[0]), float(wn_grid[-1]))
    xs = cs(xq)
    xs = np.where(valid_mask, np.maximum(xs, 0.0), 0.0)
    nrm = float(np.linalg.norm(xs))
    return xs / nrm if nrm > 1e-9 else x.copy()


def _estimate_subpixel_shift(
    wn_grid: np.ndarray,
    x: np.ndarray,
    mu: np.ndarray,
    valid_mask: np.ndarray,
    max_shift_cm1: float = 2.0,
) -> tuple[np.ndarray, float]:
    """Find optimal sub-pixel wavenumber shift delta in [-max_shift_cm1, +max_shift_cm1] via CubicSpline."""
    if max_shift_cm1 <= 0.0 or wn_grid.size < 16:
        return x.copy(), 0.0
    cs = CubicSpline(wn_grid, x, bc_type="natural", extrapolate=True)
    w0, w1 = float(wn_grid[0]), float(wn_grid[-1])
    mv = mu[valid_mask]
    m_norm = float(np.linalg.norm(mv))
    if m_norm < 1e-9:
        return x.copy(), 0.0

    # Coarse 17-point scan (0.25 cm^-1 step) followed by fine 9-point local scan (0.04 cm^-1 step)
    def _eval_shift(delta: float) -> float:
        xq = np.clip(wn_grid + delta, w0, w1)
        yv = np.maximum(cs(xq)[valid_mask], 0.0)
        yn = float(np.linalg.norm(yv))
        if yn < 1e-9:
            return -1.0
        return float(np.dot(yv, mv)) / (yn * m_norm)

    coarse = np.linspace(-max_shift_cm1, max_shift_cm1, 17)
    c_scores = [_eval_shift(float(d)) for d in coarse]
    best_idx = int(np.argmax(c_scores))
    d_center = float(coarse[best_idx])

    step = max_shift_cm1 / 8.0
    fine = np.linspace(max(-max_shift_cm1, d_center - step), min(max_shift_cm1, d_center + step), 9)
    f_scores = [_eval_shift(float(d)) for d in fine]
    fi = int(np.argmax(f_scores))
    d_opt = float(fine[fi])

    # Parabolic sub-step refinement when interior optimum
    if 0 < fi < len(fine) - 1:
        y_l, y_c, y_r = f_scores[fi - 1], f_scores[fi], f_scores[fi + 1]
        denom = (y_l - 2.0 * y_c + y_r)
        if abs(denom) > 1e-12:
            df = float(fine[1] - fine[0])
            d_opt = float(np.clip(d_opt + 0.5 * df * (y_l - y_r) / denom, -max_shift_cm1, max_shift_cm1))

    # Only apply shift if it strictly improves alignment over 0.0 cm^-1
    if _eval_shift(d_opt) <= _eval_shift(0.0) + 1e-6:
        return x.copy(), 0.0
    x_reg = _shift_spectrum_cubic(wn_grid, x, valid_mask, d_opt)
    return x_reg, d_opt


def _irls_pca_residual(
    dx: np.ndarray,
    P_pca: np.ndarray,
    valid_mask: np.ndarray,
    *,
    n_iter: int = 3,
) -> np.ndarray:
    """Huber-IRLS robust projection onto P_pca strictly for change-naming residual clarity.

    Prevents large localized additive contaminant peaks from pulling ordinary least-squares
    PCA scores and distorting band ratios during functional-group attribution.
    """
    if P_pca.size == 0 or not np.any(valid_mask):
        return np.where(valid_mask, dx, 0.0)
    dx_v = dx[valid_mask]
    P_v = P_pca[:, valid_mask]  # (k, m)
    scores = P_v @ dx_v
    res_v = dx_v - P_v.T @ scores
    k = P_v.shape[0]
    eye_k = 1e-10 * np.eye(k, dtype=np.float64)
    for _ in range(max(1, n_iter)):
        med_r = float(np.median(res_v))
        mad = float(np.median(np.abs(res_v - med_r))) * 1.4826
        scale = max(mad, 1e-5)
        u = np.abs(res_v) / (1.345 * scale)
        w = np.where(u <= 1.0, 1.0, 1.0 / np.maximum(u, 1e-9))
        Pw = P_v * w[None, :]
        gram = Pw @ P_v.T + eye_k
        rhs = Pw @ dx_v
        try:
            scores = np.linalg.solve(gram, rhs)
        except np.linalg.LinAlgError:
            break
        res_v = dx_v - P_v.T @ scores
    out = np.zeros_like(dx)
    out[valid_mask] = res_v
    return out




def _matched_filter_glrt(
    wn: np.ndarray,
    residual: np.ndarray,
    sigma_loc: np.ndarray,
    valid_mask: np.ndarray,
    *,
    signed_mode: bool = True,
    bipolar_veto: bool = True,
) -> tuple[np.ndarray, np.ndarray]:
    """Signed multi-scale Gaussian matched-filter GLRT Z-score spectrum with bipolar dipole veto.

    Used as the localized change-explanation scanner on the orthogonal PCA residual.
    """
    n = wn.size
    dwn = max(abs(float(wn[-1] - wn[0])) / max(n - 1, 1), 0.5)
    z_best = np.zeros(n, dtype=np.float64)
    w_best = np.full(n, 18.0, dtype=np.float64)
    r_in = residual if signed_mode else np.maximum(residual, 0.0)
    r_masked = np.where(valid_mask, r_in, 0.0)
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

        if bipolar_veto and signed_mode:
            rad = max(2, int(round(1.5 * fwhm / dwn)))
            neg_mag = np.maximum(-z, 0.0)
            if rad > 0 and n > 2 * rad:
                pad_neg = np.pad(neg_mag, (rad, rad), mode="constant", constant_values=0.0)
                win_view = np.lib.stride_tricks.sliding_window_view(pad_neg, 2 * rad + 1)
                local_neg = np.max(win_view, axis=1)
            else:
                local_neg = np.zeros_like(neg_mag)
            pos_z = np.maximum(z, 0.0)
            bipolar_ratio = local_neg / np.maximum(pos_z, 1e-6)
            veto_mask = (pos_z > 2.0) & (bipolar_ratio >= 0.55)
            z = np.where(veto_mask, pos_z * np.clip(1.0 - 0.70 * (bipolar_ratio - 0.55) / 0.45, 0.25, 1.0), pos_z)
        else:
            z = np.maximum(z, 0.0)

        better = z > z_best
        z_best = np.where(better, z, z_best)
        w_best = np.where(better, fwhm, w_best)
    return z_best, w_best


def _clue_for_peak(
    wn_cm1: float,
    all_peak_wns: list[float],
    *,
    peak_heights: dict[float, float] | None = None,
) -> tuple[str, str]:
    """Return spectroscopically confirmed functional-group clue for a trace anomaly peak, or abstain honestly.

    Multi-band chemical families (silicone, ester, amide, carbonate, silicate, aromatic, PTFE, sulfate,
    carbohydrate, sulfoxide, organochlorine, aliphatic) require obligatory diagnostic anchor + partner
    confirmation so single ambiguous fingerprint peaks never hallucinate industrial labels.
    """
    abstain = ("unassigned_trace_band", f"Unknown Trace Band (~{wn_cm1:.0f} cm^-1)")
    pks = list(all_peak_wns) if all_peak_wns else [wn_cm1]

    def _has_band(lo: float, hi: float) -> bool:
        return any(lo <= p <= hi for p in pks)

    def _in(lo: float, hi: float) -> bool:
        return lo <= wn_cm1 <= hi

    # 1. Silicone / PDMS: obligatory sharp Si-CH3 (1250-1272) + partner (Si-O-Si 1000-1110 OR Si-C 780-820)
    has_pdms = _has_band(1250.0, 1272.0) and (_has_band(1000.0, 1110.0) or _has_band(780.0, 820.0))
    if has_pdms and (_in(1250.0, 1272.0) or _in(1000.0, 1110.0) or _in(780.0, 820.0)):
        return ("silicone_pdms", "Silicone / PDMS (Si-CH3 / Si-O-Si)")

    # 2. Carbonate mineral (CaCO3): obligatory CO3^2- antisym stretch (1390-1480) + sharp out-of-plane bend (866-886)
    has_carb = _has_band(1390.0, 1480.0) and _has_band(866.0, 886.0)
    if has_carb and (_in(1390.0, 1480.0) or _in(866.0, 886.0) or _in(705.0, 720.0)):
        return ("carbonate_filler", "Carbonate Mineral / CaCO3 (CO3 2-)")

    # 3. Ester / Phthalate / Plasticizer: obligatory ester C=O (1726-1758) + C-O partner (1100-1295).
    has_ester_pair = _has_band(1726.0, 1758.0) and _has_band(1100.0, 1295.0)
    if has_ester_pair and (_in(1726.0, 1758.0) or _in(1100.0, 1295.0)):
        return ("ester_plasticizer", "Ester / Phthalate / Plasticizer (C=O / C-O)")

    # 4. Oxidation Carbonyl (ketone / carboxylic acid / conjugated aldehyde C=O: 1685-1735 cm^-1)
    if _in(1685.0, 1735.0):
        return ("oxidation_carbonyl", "Thermal/UV Oxidation Carbonyl (Ketone/Acid/Aldehyde)")

    # 5. Amide / Protein / Slip Agent: obligatory Amide I (1625-1675) + Amide II (1515-1575)
    has_amide = _has_band(1625.0, 1675.0) and _has_band(1515.0, 1575.0)
    if has_amide and (_in(1625.0, 1675.0) or _in(1515.0, 1575.0)):
        return ("amide_slip_agent", "Amide / Protein / Slip Agent (Amide I/II)")

    # 6. Aromatic ring: obligatory ring C=C stretch (1585-1620 OR 1488-1520) + >=2 distinct aromatic windows
    arom_windows = [
        (1585.0, 1620.0),
        (1488.0, 1520.0),
        (690.0, 710.0),
        (735.0, 770.0),
        (815.0, 845.0),
        (3025.0, 3090.0),
    ]
    has_ring_stretch = _has_band(1585.0, 1620.0) or _has_band(1488.0, 1520.0)
    arom_hits = sum(1 for lo, hi in arom_windows if _has_band(lo, hi))
    if has_ring_stretch and arom_hits >= 2 and any(_in(lo, hi) for lo, hi in arom_windows):
        return ("aromatic_contaminant", "Aromatic / Styrenic / Epoxy Residue")

    # 7. Alkene / Unsaturated Lipid: sharp cis-=C-H stretch (3000-3022) without aromatic ring stretch
    #    or broad liquid-water O-H wing (3180-3580), or trans-C=C (960-978) confirmed by 3000-3022/1645-1665
    has_broad_oh = _has_band(3180.0, 3580.0)
    if _in(3000.0, 3022.0) and not has_ring_stretch and not has_broad_oh:
        return ("alkene_unsaturation", "Alkene / Unsaturated Lipid (=C-H / C=C)")
    if _in(960.0, 978.0) and (_has_band(3000.0, 3022.0) or _has_band(1645.0, 1665.0)):
        return ("alkene_unsaturation", "Alkene / Unsaturated Lipid (=C-H / C=C)")

    # 8. Silicate / Talc / Silica: Si-O (980-1120) + true phyllosilicate partner:
    #    substantive M-OH (3615-3705, not a tiny vapor/baseline-edge ripple) OR silicate bend (655-680),
    #    excluding carbohydrate/glycosidic signatures (840-950).
    has_glycosidic = _has_band(840.0, 950.0)
    moh_pks = [p for p in pks if 3615.0 <= p <= 3705.0]
    sio_pks = [p for p in pks if 980.0 <= p <= 1120.0]
    edge_pks = [p for p in pks if p >= 3800.0]
    has_mineral_oh = False
    if moh_pks and sio_pks and not has_glycosidic:
        if peak_heights is not None:
            h_moh = max((float(peak_heights.get(p, 0.0)) for p in moh_pks), default=0.0)
            h_sio = max((float(peak_heights.get(p, 0.0)) for p in sio_pks), default=0.0)
            h_edge = max((float(peak_heights.get(p, 0.0)) for p in edge_pks), default=0.0)
            if h_moh >= 0.08 * h_sio and h_moh > h_edge:
                has_mineral_oh = True
        else:
            has_mineral_oh = not edge_pks
    has_mineral_bend = _has_band(655.0, 680.0) and not has_glycosidic and not has_broad_oh
    has_mineral_partner = has_mineral_oh or has_mineral_bend
    if has_mineral_partner and sio_pks and not has_pdms:
        if _in(980.0, 1120.0) or _in(3615.0, 3705.0) or _in(655.0, 680.0):
            return ("silicate_talc_silica", "Silicate / Talc / Silica Dust (Si-O)")

    # 9. Fluoropolymer / PTFE: require perfluorinated CF2 doublet (1140-1170 + 1195-1235)
    #    + CF2 wag (615-650) AND absence of aliphatic C-H (2842-2970) and broad O-H (3180-3580)
    #    so hydrocarbon resins/coatings (alkyd/acrylic) never misfire as PTFE.
    has_aliphatic_ch = _has_band(2842.0, 2970.0)
    has_ptfe = (
        _has_band(1140.0, 1170.0)
        and _has_band(1195.0, 1235.0)
        and _has_band(615.0, 650.0)
        and not has_broad_oh
        and not has_aliphatic_ch
    )
    if has_ptfe and (_in(1140.0, 1235.0) or _in(615.0, 650.0)):
        return ("fluoropolymer_ptfe", "Fluorocarbon / PTFE (C-F)")

    # 10. Sulfate / BaSO4: SO4^2- stretch (1060-1195) + bend (600-645), without PDMS
    if _has_band(1060.0, 1195.0) and _has_band(600.0, 645.0) and not has_pdms:
        if _in(1060.0, 1195.0) or _in(600.0, 645.0):
            return ("sulfate_barium", "Sulfate / BaSO4 (SO4 2-)")

    # 11. Organochlorine / PVC: C-Cl (605-645) + partner (680-700 or 1245-1265), without sulfate/PDMS
    if _has_band(605.0, 645.0) and (_has_band(680.0, 700.0) or _has_band(1245.0, 1265.0)) and not has_pdms:
        if not _has_band(1060.0, 1195.0):
            if _in(605.0, 645.0) or _in(680.0, 700.0) or _in(1245.0, 1265.0):
                return ("organochlorine_pvc", "Organochlorine / PVC (C-Cl)")

    # 12. Carbohydrate / Polysaccharide / Sugar: C-O-C / C-O (985-1160) confirmed by a second C-O band
    #     (separated by >= 25 cm^-1), OR glycosidic/anomeric band (840-950), OR broad O-H (3180-3580),
    #     excluding silicone/mineral signatures.
    coc_pks = [p for p in pks if 985.0 <= p <= 1160.0]
    has_two_coc = len(coc_pks) >= 2 and (max(coc_pks) - min(coc_pks) >= 25.0)
    has_carb_partner = has_two_coc or has_glycosidic or has_broad_oh
    if _in(985.0, 1160.0) and has_carb_partner and not has_pdms and not has_mineral_partner:
        return ("carbohydrate_polysaccharide", "Carbohydrate / Starch / Sugar (C-O-C / C-O)")

    # 13. Sulfoxide oxidative aging: S=O (1018-1048) ONLY when confirmed by oxidative carbonyl (1685-1735)
    #     and without multi-band carbohydrate/silicone/mineral signatures.
    if _in(1018.0, 1048.0) and _has_band(1685.0, 1735.0) and not has_two_coc and not has_pdms and not has_mineral_partner:
        return ("sulfoxide_aging", "Sulfoxide Oxidative Aging (S=O)")

    # 14. Nitrile (-C#N, 2220-2252) & Unreacted Isocyanate (-N=C=O, 2255-2285):
    #     Guard against silent-region baseline ripples (1810-2200 / 2400-2790) or tiny diamond-edge noise.
    if _in(2220.0, 2252.0) or _in(2255.0, 2285.0):
        silent_ripples = [p for p in pks if (1810.0 <= p <= 2200.0) or (2400.0 <= p <= 2790.0)]
        is_baseline_ripple = False
        if peak_heights is not None:
            h_self = float(peak_heights.get(wn_cm1, 0.0))
            h_max = max((float(v) for v in peak_heights.values()), default=0.0)
            h_rip = max((float(peak_heights.get(p, 0.0)) for p in silent_ripples), default=0.0)
            if h_self < 0.015 or (h_max > 0.0 and h_self < 0.20 * h_max):
                is_baseline_ripple = True
            elif silent_ripples and h_self < 2.5 * h_rip:
                is_baseline_ripple = True
        elif silent_ripples:
            is_baseline_ripple = True
        if not is_baseline_ripple:
            if _in(2220.0, 2252.0):
                return ("nitrile_rubber_cyanide", "Nitrile / Acrylonitrile (-C#N)")
            return ("isocyanate_unreacted", "Unreacted Isocyanate (-N=C=O)")

    # 15. Moisture / Alcohol / Hydrolysis (-OH stretch 3180-3600; never solely from 1635 water bend)
    if _in(3180.0, 3600.0) and not has_amide:
        return ("moisture_hydroxyl", "Moisture / Alcohol / Hydrolysis (-OH)")

    # 16. Aliphatic Hydrocarbon (Paraffin/PE/Wax): require full hydrocarbon quartet
    #     (>=2 C-H stretches in 2845-2965 + CH2 bend 1450-1475 + long-chain rock 715-735)
    ch_pks = [p for p in pks if 2845.0 <= p <= 2965.0]
    has_full_aliphatic = (
        len(ch_pks) >= 2
        and (max(ch_pks) - min(ch_pks) >= 25.0)
        and _has_band(1450.0, 1475.0)
        and _has_band(715.0, 735.0)
    )
    if _in(2845.0, 2965.0) and has_full_aliphatic:
        return ("aliphatic_hydrocarbon", "Aliphatic Hydrocarbon (CH2/CH3)")

    return abstain


def _fit_subspace(
    X_mat: np.ndarray,
    wn_grid: np.ndarray,
    valid_mask: np.ndarray,
    max_components: int,
    include_shift_mode: bool,
    *,
    exact_shift_reg: bool = True,
) -> dict[str, Any]:
    """Fit mean-centered PCA subspace on unit-L2 normalized, sub-pixel shift-registered spectra."""
    n_lots, n_wn = X_mat.shape
    mu0 = np.mean(X_mat, axis=0)
    mu0 = np.where(valid_mask, mu0, 0.0)

    X_aligned = np.empty_like(X_mat)
    for i in range(n_lots):
        xi = X_mat[i]
        if exact_shift_reg and include_shift_mode:
            xi, _ = _estimate_subpixel_shift(wn_grid, xi, mu0, valid_mask, max_shift_cm1=2.0)
        X_aligned[i] = np.where(valid_mask, xi, 0.0)

    mu = np.mean(X_aligned, axis=0)
    mu = np.where(valid_mask, mu, 0.0)

    Xc = X_aligned - mu[None, :]
    Xc[:, ~valid_mask] = 0.0

    _, s, Vt = np.linalg.svd(Xc, full_matrices=False)
    eigvals = (s * s) / max(n_lots - 1, 1)
    k = min(int(max_components), max(1, n_lots - 2), int(eigvals.size))
    P_pca = Vt[:k].copy()
    lam_pca = eigvals[:k].copy()
    lam_floor = max(float(np.mean(eigvals)) * 0.05 if eigvals.size else 1e-12, 1e-12)
    lam_reg = np.maximum(lam_pca, lam_floor)

    dmu = np.gradient(mu, wn_grid)
    dmu = np.where(valid_mask, dmu, 0.0)
    shift_norm = float(np.linalg.norm(dmu))
    dmu_unit = (dmu / shift_norm) if (include_shift_mode and shift_norm > 1e-12) else np.zeros(n_wn, dtype=np.float64)

    return {
        "mu": mu,
        "P_pca": P_pca,
        "lam_reg": lam_reg,
        "P_nuis": np.zeros((0, n_wn), dtype=np.float64),
        "shift_norm": shift_norm,
        "dmu_unit": dmu_unit,
        "dmu_raw": dmu,
        "exact_shift_reg": bool(exact_shift_reg and include_shift_mode),
        "X_aligned": X_aligned,
    }


def _project_residual(
    x: np.ndarray,
    model: dict[str, Any],
    wn_grid: np.ndarray | None = None,
    valid_mask: np.ndarray | None = None,
    max_shift_cm1: float = 2.0,
) -> dict[str, Any]:
    """Sub-pixel wavenumber registration + mean-centered PCA Hotelling T² and Q-SPE projection."""
    mu = model["mu"]
    P_pca = model["P_pca"]
    lam_reg = model["lam_reg"]
    shift_norm = float(model["shift_norm"])
    exact_shift_reg = bool(model.get("exact_shift_reg", True))

    x_work = x
    shift_cm1 = 0.0
    if wn_grid is not None and valid_mask is not None and exact_shift_reg and shift_norm > 1e-12:
        x_work, shift_cm1 = _estimate_subpixel_shift(wn_grid, x, mu, valid_mask, max_shift_cm1=max_shift_cm1)
    if valid_mask is not None:
        x_work = np.where(valid_mask, x_work, 0.0)

    dx = x_work - mu
    if valid_mask is not None:
        dx = np.where(valid_mask, dx, 0.0)
    scores = P_pca @ dx
    t2 = float(np.sum((scores * scores) / lam_reg))
    recon = mu + P_pca.T @ scores
    residual = x_work - recon
    if valid_mask is not None:
        residual = np.where(valid_mask, residual, 0.0)
    q_spe = float(np.dot(residual, residual))
    return {
        "scores": scores,
        "t2": t2,
        "q_spe": q_spe,
        "shift_cm1": shift_cm1,
        "residual": residual,
        "recon": recon,
        "x_aligned": x_work,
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
    use_exact_shift_emsc: bool = True
    min_reference_spectra: int = MIN_REFERENCE_SPECTRA
    validation_status: str = LOT_QC_VALIDATION_STATUS

    @property
    def additional_spectra_needed(self) -> int:
        return max(0, int(self.min_reference_spectra) - int(self.n_training_lots))

    @property
    def has_sufficient_references(self) -> bool:
        return int(self.n_training_lots) >= int(self.min_reference_spectra)

    def _model_dict(self) -> dict[str, Any]:
        return {
            "mu": self.mu,
            "P_pca": self.P_pca,
            "lam_reg": self.lam_reg,
            "P_nuis": self.P_nuis,
            "shift_norm": self.shift_norm,
            "dmu_unit": self.dmu_unit,
            "exact_shift_reg": self.use_exact_shift_emsc,
        }

    def evaluate(
        self,
        spec: Spectrum,
        *,
        sample_name: str | None = None,
        use_irls_emsc: bool = False,
    ) -> LotReleaseDecision:
        """Evaluate an incoming lot spectrum against this Golden-Lot envelope.

        Pass/fail detection uses strictly the cross-validated PCA T² + Q control limits.
        When `use_irls_emsc=True`, Huber-IRLS PCA projection is used for the orthogonal
        change-naming residual while sharing the exact same CV-calibrated T² + Q detector.
        """
        sname = sample_name or str(spec.metadata.get("sample_name") or spec.metadata.get("filename") or "incoming_lot")
        min_ref = max(3, int(self.min_reference_spectra))
        need_more = max(0, min_ref - int(self.n_training_lots))
        x_norm, raw_norm = _resample_normalized(spec, self.wn_grid, self.valid_mask)
        if need_more > 0:
            sum_vi = format_insufficient_reference_summary(self.n_training_lots, min_ref, lang="vi")
            sum_en = format_insufficient_reference_summary(self.n_training_lots, min_ref, lang="en")
            notes_insuf = [sum_vi, LOT_QC_UNVERIFIED_WARNING_VI]
            codes_insuf = ["QC_INSUFFICIENT_REFERENCE_SPECTRA", "LOT_QC_NOT_VALIDATED"]
            if raw_norm <= 1e-9:
                codes_insuf.append("QC_NO_SIGNAL_OR_EMPTY")
                notes_insuf.append("Incoming spectrum also has near-zero absorbance signal (check ATR contact/crystal).")
                return LotReleaseDecision(
                    sample_name=sname,
                    envelope_id=self.envelope_id,
                    material_name=self.material_name,
                    verdict="INSUFFICIENT_REFERENCE_SPECTRA",
                    hotelling_t2=0.0,
                    t2_limit=self.t2_limit,
                    q_residual=0.0,
                    q_limit=self.q_limit,
                    max_glrt_z=0.0,
                    glrt_limit=self.glrt_limit,
                    pearson_r=0.0,
                    min_pearson_r=self.min_pearson_r,
                    estimated_contaminant_pct=0.0,
                    shift_drift_cm1=0.0,
                    intensity_ratio=0.0,
                    diagnostic_codes=codes_insuf,
                    notes=notes_insuf,
                    lot_verdict_issued=False,
                    n_reference_spectra=int(self.n_training_lots),
                    min_reference_spectra=min_ref,
                    additional_spectra_needed=need_more,
                    validation_status=self.validation_status,
                    validation_warning_vi=LOT_QC_UNVERIFIED_WARNING_VI,
                    validation_warning_en=LOT_QC_UNVERIFIED_WARNING_EN,
                    summary_vi=sum_vi,
                    summary_en=sum_en,
                )
            md_ins = self._model_dict()
            proj_ins = _project_residual(x_norm, md_ins, wn_grid=self.wn_grid, valid_mask=self.valid_mask)
            x_al_ins = proj_ins["x_aligned"]
            c_ins = np.corrcoef(x_al_ins[self.valid_mask], self.mu[self.valid_mask])
            pr_ins = float(c_ins[0, 1]) if np.isfinite(c_ins[0, 1]) else 0.0
            res_ins = np.where(self.valid_mask, proj_ins["residual"], 0.0)
            res_pos_ins = np.maximum(res_ins, 0.0)
            return LotReleaseDecision(
                sample_name=sname,
                envelope_id=self.envelope_id,
                material_name=self.material_name,
                verdict="INSUFFICIENT_REFERENCE_SPECTRA",
                hotelling_t2=float(proj_ins["t2"]),
                t2_limit=self.t2_limit,
                q_residual=float(proj_ins["q_spe"]),
                q_limit=self.q_limit,
                max_glrt_z=0.0,
                glrt_limit=self.glrt_limit,
                pearson_r=pr_ins,
                min_pearson_r=self.min_pearson_r,
                estimated_contaminant_pct=0.0,
                shift_drift_cm1=float(proj_ins["shift_cm1"]),
                intensity_ratio=raw_norm / max(self.mean_raw_norm, 1e-9),
                diagnostic_codes=codes_insuf,
                residual_wavenumbers=[round(float(v), 2) for v in self.wn_grid[::4]],
                residual_positive=[round(float(v), 6) for v in res_pos_ins[::4]],
                notes=notes_insuf,
                lot_verdict_issued=False,
                n_reference_spectra=int(self.n_training_lots),
                min_reference_spectra=min_ref,
                additional_spectra_needed=need_more,
                validation_status=self.validation_status,
                validation_warning_vi=LOT_QC_UNVERIFIED_WARNING_VI,
                validation_warning_en=LOT_QC_UNVERIFIED_WARNING_EN,
                summary_vi=sum_vi,
                summary_en=sum_en,
            )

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
                diagnostic_codes=["QC_NO_SIGNAL_OR_EMPTY", "LOT_QC_NOT_VALIDATED"],
                notes=[
                    LOT_QC_UNVERIFIED_WARNING_VI,
                    "Incoming lot spectrum has near-zero absorbance signal (check ATR contact/crystal).",
                ],
                lot_verdict_issued=True,
                n_reference_spectra=int(self.n_training_lots),
                min_reference_spectra=min_ref,
                additional_spectra_needed=0,
                validation_status=self.validation_status,
                validation_warning_vi=LOT_QC_UNVERIFIED_WARNING_VI,
                validation_warning_en=LOT_QC_UNVERIFIED_WARNING_EN,
                summary_vi=f"{LOT_QC_UNVERIFIED_PREFIX} — FAIL_OUT_OF_SPEC (tín hiệu phổ gần bằng 0; kiểm tra tiếp xúc tinh thể ATR).",
                summary_en=f"NOT VALIDATED ({LOT_QC_UNVERIFIED_PREFIX}) — FAIL_OUT_OF_SPEC (near-zero absorbance signal; check ATR contact/crystal).",
            )

        md = self._model_dict()
        proj = _project_residual(
            x_norm,
            md,
            wn_grid=self.wn_grid,
            valid_mask=self.valid_mask,
        )
        t2 = float(proj["t2"])
        q_spe = float(proj["q_spe"])
        shift_cm1 = float(proj["shift_cm1"])
        residual = np.where(self.valid_mask, proj["residual"], 0.0)
        x_al = proj["x_aligned"]

        # Informational Pearson r on aligned valid points (never a hardcoded 0.80 pass/fail gate)
        xv = x_al[self.valid_mask]
        mv = self.mu[self.valid_mask]
        c_mat = np.corrcoef(xv, mv)
        pearson_r = float(c_mat[0, 1]) if np.isfinite(c_mat[0, 1]) else 0.0

        # Change-Naming Explainer residual (Huber-IRLS PCA residual when use_irls_emsc=True)
        if use_irls_emsc:
            res_name = _irls_pca_residual(x_al - self.mu, self.P_pca, self.valid_mask)
        else:
            res_name = residual
        res_pos = np.maximum(res_name, 0.0)

        # Localized Signed Multi-Scale Matched-Filter GLRT + multi-band chemical attribution (explanation only)
        z_curve, w_curve = _matched_filter_glrt(
            self.wn_grid,
            res_name,
            self.sigma_loc,
            self.valid_mask,
            signed_mode=self.use_exact_shift_emsc,
            bipolar_veto=self.use_exact_shift_emsc,
        )
        max_z = float(np.max(z_curve)) if z_curve.size else 0.0

        dwn = max(abs(float(self.wn_grid[-1] - self.wn_grid[0])) / max(self.wn_grid.size - 1, 1), 0.5)
        min_dist = max(4, int(round(32.0 / dwn)))
        pk_thresh = max(self.glrt_limit * 0.90, 4.5)
        pks, _ = find_peaks(z_curve, height=pk_thresh, prominence=1.5, distance=min_dist)
        partner_thresh = max(self.glrt_limit * 0.45, 3.5)
        partner_pks, _ = find_peaks(z_curve, height=partner_thresh, prominence=1.2, distance=min_dist)

        total_area = max(float(np.sum(np.abs(x_norm[self.valid_mask]))), 1e-9)
        ctx_indices = sorted(set(int(i) for i in pks) | set(int(i) for i in partner_pks))
        raw_pks_wn = [float(self.wn_grid[idx]) for idx in ctx_indices]
        raw_pks_heights = {float(self.wn_grid[idx]): float(res_pos[idx]) for idx in ctx_indices}
        anomalies: list[TraceAnomalyPeak] = []
        for idx in pks:
            z_val = float(z_curve[idx])
            wn_c = float(self.wn_grid[idx])
            bw = float(w_curve[idx])
            win_m = self.valid_mask & (np.abs(self.wn_grid - wn_c) <= bw)
            peak_area = float(np.sum(res_pos[win_m]))
            est_pct = min(100.0, (peak_area / total_area) * 100.0)
            cid, clbl = _clue_for_peak(wn_c, raw_pks_wn, peak_heights=raw_pks_heights)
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

        sig_pos_mask = self.valid_mask & (res_pos > 2.2 * self.sigma_loc)
        est_contam_pct = min(100.0, (float(np.sum(res_pos[sig_pos_mask])) / total_area) * 100.0)
        intensity_ratio = raw_norm / max(self.mean_raw_norm, 1e-9)

        # Clean 2-test CV-PCA T² + Q pass/fail gate (no 0.80 correlation floor, no competing GLRT/dual-domain gates)
        codes: list[str] = []
        notes: list[str] = []
        fail_flags = 0
        warn_flags = 0

        if q_spe > self.q_limit:
            fail_flags += 1
            codes.append("QC_Q_RESIDUAL_FAIL")
            notes.append(f"Q-residual ({q_spe:.5f}) exceeds CV-calibrated limit ({self.q_limit:.5f}).")
        elif q_spe > 0.85 * self.q_limit:
            warn_flags += 1
            codes.append("QC_Q_RESIDUAL_WARNING")
            notes.append(f"Q-residual ({q_spe:.5f}) approaching upper warning limit ({self.q_limit:.5f}).")

        if t2 > self.t2_limit:
            fail_flags += 1
            codes.append("QC_HOTELLING_T2_FAIL")
            notes.append(f"Hotelling T^2 ({t2:.2f}) exceeds CV-calibrated subspace limit ({self.t2_limit:.2f}).")
        elif t2 > 0.85 * self.t2_limit:
            warn_flags += 1
            codes.append("QC_HOTELLING_T2_WARNING")
            notes.append(f"Hotelling T^2 ({t2:.2f}) approaching upper warning limit ({self.t2_limit:.2f}).")

        # Annotate localized spectroscopic explanation when PCA T²+Q triggers FAIL_OUT_OF_SPEC
        if fail_flags > 0 and max_z > self.glrt_limit and anomalies:
            top_a = anomalies[0]
            notes.append(
                f"Localized change band at {top_a.wavenumber_cm1:.1f} cm^-1 "
                f"(Z={top_a.glrt_z_score:.1f} > {self.glrt_limit:.1f}; est. {est_contam_pct:.2f}% area; "
                f"clue: {top_a.chemical_clue_label})."
            )

        if fail_flags > 0:
            verdict = "FAIL_OUT_OF_SPEC"
        elif warn_flags > 0:
            verdict = "WARNING"
        else:
            verdict = "PASS"
            codes.append("QC_GOLDEN_LOT_PASS")
            notes.append(
                f"Incoming lot PASSES Golden-Lot '{self.material_name}' (r={pearson_r:.5f}, "
                f"shift={shift_cm1:+.2f} cm^-1, T^2={t2:.2f}/{self.t2_limit:.2f}, "
                f"Q={q_spe:.5f}/{self.q_limit:.5f})."
            )

        clue_summary = ""
        if anomalies:
            uniq_clues: list[str] = []
            for a in anomalies[:4]:
                if a.chemical_clue_label not in uniq_clues:
                    uniq_clues.append(a.chemical_clue_label)
            clue_summary = "; ".join(uniq_clues)

        if "LOT_QC_NOT_VALIDATED" not in codes:
            codes.append("LOT_QC_NOT_VALIDATED")
        notes.insert(0, LOT_QC_UNVERIFIED_WARNING_VI)
        verdict_vi_map = {
            "PASS": "ĐẠT tham khảo (PASS)",
            "WARNING": "CẢNH BÁO tham khảo (WARNING)",
            "FAIL_OUT_OF_SPEC": "KHÔNG ĐẠT tham khảo (FAIL_OUT_OF_SPEC)",
        }
        sum_vi = (
            f"{LOT_QC_UNVERIFIED_PREFIX} — {verdict_vi_map.get(verdict, verdict)} đối với '{self.material_name}' "
            f"(n_chuẩn={self.n_training_lots}/{min_ref}, T²={t2:.2f}/{self.t2_limit:.2f}, "
            f"Q={q_spe:.5f}/{self.q_limit:.5f}, r={pearson_r:.4f})."
        )
        sum_en = (
            f"NOT VALIDATED ({LOT_QC_UNVERIFIED_PREFIX}) — {verdict} reference for '{self.material_name}' "
            f"(n_ref={self.n_training_lots}/{min_ref}, T2={t2:.2f}/{self.t2_limit:.2f}, "
            f"Q={q_spe:.5f}/{self.q_limit:.5f}, r={pearson_r:.4f})."
        )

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
            lot_verdict_issued=True,
            n_reference_spectra=int(self.n_training_lots),
            min_reference_spectra=min_ref,
            additional_spectra_needed=0,
            validation_status=self.validation_status,
            validation_warning_vi=LOT_QC_UNVERIFIED_WARNING_VI,
            validation_warning_en=LOT_QC_UNVERIFIED_WARNING_EN,
            summary_vi=sum_vi,
            summary_en=sum_en,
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
            "use_exact_shift_emsc": bool(self.use_exact_shift_emsc),
            "min_reference_spectra": int(self.min_reference_spectra),
            "additional_spectra_needed": int(self.additional_spectra_needed),
            "has_sufficient_references": bool(self.has_sufficient_references),
            "validation_status": self.validation_status,
            "validation_warning_vi": LOT_QC_UNVERIFIED_WARNING_VI,
            "validation_warning_en": LOT_QC_UNVERIFIED_WARNING_EN,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "GoldenLotEnvelope":
        """Deserialize a GoldenLotEnvelope from LocalLabPack JSON (backward-compatible with legacy schemas)."""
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
            min_pearson_r=float(data.get("min_pearson_r", 0.0)),
            alpha_fpr_target=float(data.get("alpha_fpr_target", 0.02)),
            loo_t2_values=[float(v) for v in data.get("loo_t2_values", [])],
            loo_q_values=[float(v) for v in data.get("loo_q_values", [])],
            loo_glrt_values=[float(v) for v in data.get("loo_glrt_values", [])],
            supplier_lot_ids=[str(s) for s in data.get("supplier_lot_ids", [])],
            metadata=dict(data.get("metadata", {})),
            use_exact_shift_emsc=bool(data.get("use_exact_shift_emsc", False)),
            min_reference_spectra=int(data.get("min_reference_spectra", MIN_REFERENCE_SPECTRA)),
            validation_status=str(data.get("validation_status", LOT_QC_VALIDATION_STATUS)),
        )


def _detect_replicate_clusters(
    X_aligned: np.ndarray,
    valid_mask: np.ndarray,
    *,
    silhouette_threshold: float = 0.70,
) -> tuple[np.ndarray | None, int, float]:
    """Unsupervised Ward-linkage replicate cluster detector on aligned training spectra.

    Activates Leave-One-Cluster-Out (LOCO) only when strong replicate-cluster structure is
    present (Kaufman & Rousseeuw 1990 mean silhouette >= 0.70, with >= 2 multi-spectrum
    clusters and every holdout leaving >= 3 training spectra). Otherwise returns None so
    non-replicated sets use Leave-One-Out (LOO) without slicing continuous lot manifolds.
    """
    n = int(X_aligned.shape[0])
    if n < 8 or int(np.sum(valid_mask)) < 8:
        return None, n, 0.0
    dvec = pdist(X_aligned[:, valid_mask], metric="euclidean")
    if dvec.size == 0 or float(np.max(dvec)) < 1e-9:
        return None, n, 0.0
    D = squareform(dvec)
    Zw = linkage(dvec, method="ward")

    best_g: int | None = None
    best_sil = -1.0
    best_lbl: np.ndarray | None = None
    max_g = min(6, n // 2)
    for g in range(3, max_g + 1):
        lbl = fcluster(Zw, t=g, criterion="maxclust")
        uniq = np.unique(lbl)
        if uniq.size < 3:
            continue
        sizes = [int(np.sum(lbl == c)) for c in uniq]
        if max(sizes) > n - 3 or sum(s >= 2 for s in sizes) < 2:
            continue
        s_vals = np.zeros(n, dtype=np.float64)
        for i in range(n):
            c = lbl[i]
            same = (lbl == c)
            same[i] = False
            if not np.any(same):
                s_vals[i] = 0.0
                continue
            a_i = float(np.mean(D[i, same]))
            b_i = min(float(np.mean(D[i, lbl == oc])) for oc in uniq if oc != c)
            s_vals[i] = (b_i - a_i) / max(a_i, b_i, 1e-12)
        sil = float(np.mean(s_vals))
        if sil > best_sil:
            best_sil = sil
            best_g = int(uniq.size)
            best_lbl = lbl

    if best_lbl is not None and best_g is not None and best_sil >= silhouette_threshold:
        return best_lbl, best_g, best_sil
    return None, n, max(best_sil, 0.0)


def _calibrate_cv_t2q(
    X_mat: np.ndarray,
    sub_models: list[tuple[np.ndarray, np.ndarray, dict[str, Any]]],
    full_model: dict[str, Any],
    wn_grid: np.ndarray,
    valid_mask: np.ndarray,
    *,
    n_eff: int,
    alpha_fpr_target: float,
    include_shift_mode: bool,
) -> dict[str, Any]:
    """Calibrate exact 2-test CV-PCA T² + Q control limits and localized change-naming scale."""
    n_lots = int(X_mat.shape[0])
    oof_t2 = np.zeros(n_lots, dtype=np.float64)
    oof_q = np.zeros(n_lots, dtype=np.float64)
    oof_r = np.zeros(n_lots, dtype=np.float64)
    oof_res = np.zeros_like(X_mat)

    for idxs, _, sm in sub_models:
        for idx in idxs:
            proj_i = _project_residual(X_mat[idx], sm, wn_grid=wn_grid, valid_mask=valid_mask)
            oof_t2[idx] = float(proj_i["t2"])
            oof_q[idx] = float(proj_i["q_spe"])
            oof_res[idx] = proj_i["residual"]
            c_m = np.corrcoef(proj_i["x_aligned"][valid_mask], sm["mu"][valid_mask])
            oof_r[idx] = float(c_m[0, 1]) if np.isfinite(c_m[0, 1]) else 0.99

    # Exact 2-test joint FPR budget: alpha/2 for T² and alpha/2 for Q
    alpha_each = float(np.clip(alpha_fpr_target / 2.0, 1e-4, 0.25))

    # 1. Q-SPE limit: unbiased Box (1954) chi-square approximation on the OOF residual covariance
    #    Each OOF residual r_i is already zero-mean centered out-of-fold, so E_oof^T E_oof / n_lots
    #    estimates the true out-of-sample residual covariance directly without in-sample shrinkage.
    E_oof = oof_res[:, valid_mask]
    s_oof = np.linalg.svd(E_oof, compute_uv=False)
    e_cv = (s_oof * s_oof) / max(n_lots, 1)
    theta1 = float(np.sum(e_cv))
    theta2 = float(np.sum(e_cv * e_cv))
    if theta1 > 1e-18 and theta2 > 1e-36:
        g_q = theta2 / theta1
        h_q = max(1.0, (theta1 * theta1) / theta2)
        q_limit = float(g_q * stats.chi2.ppf(1.0 - alpha_each, df=h_q))
    else:
        q_limit = float(max(float(np.max(oof_q)) * 1.5, 1e-5))
    q_limit = max(q_limit, 1e-6)

    # 2. Hotelling T² limit: max(Tracy-Young-Mason 1992 predictive F, moment-matched chi-square on OOF T²)
    k_pca = max(int(full_model["P_pca"].shape[0]), 1)
    n_f = max(int(n_eff), k_pca + 2)
    df2_f = max(n_f - k_pca, 2)
    t2_tym = float(
        (k_pca * (n_f * n_f - 1.0)) / (n_f * df2_f)
        * float(stats.f.ppf(1.0 - alpha_each, k_pca, df2_f))
    )
    m_t = float(np.mean(oof_t2))
    v_t = float(np.var(oof_t2, ddof=1)) if n_lots > 1 else 0.0
    if m_t > 1e-12 and v_t > 1e-18:
        h_t = float(np.clip(2.0 * m_t * m_t / v_t, 1.0, 30.0))
        g_t = m_t / h_t
        t2_cv = float(g_t * stats.chi2.ppf(1.0 - alpha_each, df=h_t))
    else:
        t2_cv = t2_tym
    t2_limit = max(t2_tym, t2_cv)

    # 3. Informational Pearson-r CV lower bound (purely CV-derived, NO hardcoded 0.80 floor, NOT a gate)
    df_t = max(int(n_eff) - 1, 2)
    t_crit = float(stats.t.ppf(1.0 - alpha_each, df=df_t))
    pred_scale = float(np.sqrt(1.0 + 1.0 / max(float(n_eff), 3.0)))
    zr = np.arctanh(np.clip(oof_r, -0.99999, 0.99999))
    zr_std = max(float(np.std(zr, ddof=1)) if n_lots > 1 else 0.02, 0.01)
    zr_lo = float(np.mean(zr)) - t_crit * pred_scale * zr_std
    min_r = float(np.clip(np.tanh(zr_lo), -1.0, 0.999))

    # 4. Change-Naming Explainer: per-wavenumber OOF residual scale + GLRT significance threshold
    emp_std = np.std(oof_res, axis=0, ddof=1) if n_lots > 2 else np.std(oof_res, axis=0)
    med_std = float(np.median(emp_std[valid_mask])) if np.any(valid_mask) else 1e-4
    floor_std = max(med_std * 0.65, 2.5e-4)
    k5 = np.array([0.15, 0.20, 0.30, 0.20, 0.15], dtype=np.float64)
    emp_std_sm = np.convolve(emp_std, k5, mode="same")
    slope_jitter = 0.12 * np.abs(full_model["dmu_raw"]) if include_shift_mode else np.zeros_like(emp_std)
    sigma_loc = np.sqrt(emp_std_sm * emp_std_sm + floor_std * floor_std + slope_jitter * slope_jitter)

    oof_glrt = np.zeros(n_lots, dtype=np.float64)
    for i in range(n_lots):
        z_i, _ = _matched_filter_glrt(
            wn_grid,
            oof_res[i],
            sigma_loc,
            valid_mask,
            signed_mode=True,
            bipolar_veto=True,
        )
        oof_glrt[i] = float(np.max(z_i)) if z_i.size else 0.0

    z_glrt = min(3.60, max(2.65 if alpha_fpr_target <= 0.02 else 2.20, t_crit * pred_scale))
    glrt_std = float(np.std(oof_glrt, ddof=1)) if n_lots > 1 else 0.0
    glrt_limit = float(max(
        float(np.max(oof_glrt)) * (1.0 + 0.75 / np.sqrt(max(float(n_eff), 3.0))),
        float(np.mean(oof_glrt)) + (z_glrt + 0.35) * max(glrt_std, 0.35) * pred_scale,
        5.5,
    ))

    return {
        "oof_t2": oof_t2,
        "oof_q": oof_q,
        "oof_glrt": oof_glrt,
        "oof_r": oof_r,
        "sigma_loc": sigma_loc,
        "t2_limit": t2_limit,
        "q_limit": q_limit,
        "glrt_limit": glrt_limit,
        "min_pearson_r": min_r,
    }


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
    min_reference_spectra: int = MIN_REFERENCE_SPECTRA,
    metadata: dict[str, Any] | None = None,
) -> GoldenLotEnvelope:
    """Calibrate a GoldenLotEnvelope from OK lot spectra using Cross-Validated PCA T² + Q.

    Pipeline:
      - Unit-L2 normalized baseline-corrected spectra on common wavenumber intersection grid
      - Exact CubicSpline sub-pixel wavenumber registration (when include_shift_mode=True)
      - Mean-centered PCA (k = min(max_components, n-2, rank))
      - Unsupervised strong-replicate Ward clustering (silhouette >= 0.70 -> LOCO, else LOO)
      - Exact 2-test joint FPR (alpha/2 each):
          * Q limit: unbiased Box (1954) chi-square on the out-of-fold residual covariance
          * T² limit: max(Tracy-Young-Mason 1992 predictive F, moment-matched chi-square on OOF T²)
      - Multi-band signed GLRT change-naming explainer calibrated from OOF residuals (explanation only)
      - Automatic Training-Lot Purity Audit via robust MAD Z-scores on OOF Q residuals
    """
    _ = include_tilt_mode  # retained in signature for backward API compatibility
    n_lots = len(ok_spectra)
    if n_lots < 3:
        raise ValueError(f"GoldenLotEnvelope requires at least 3 OK lot spectra (recommended 5-20); got {n_lots}.")

    lo_wn = max(float(np.min(s.wavenumbers)) for s in ok_spectra)
    hi_wn = min(float(np.max(s.wavenumbers)) for s in ok_spectra)
    if hi_wn - lo_wn < 200.0:
        raise ValueError("OK lot spectra do not share a sufficient overlapping wavenumber range.")
    wn_grid = np.linspace(lo_wn, hi_wn, int(grid_points), dtype=np.float64)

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

    full_model = _fit_subspace(
        X_mat,
        wn_grid,
        valid_mask,
        max_components=max_components,
        include_shift_mode=include_shift_mode,
        exact_shift_reg=include_shift_mode,
    )

    cluster_labels, n_eff, sil_score = _detect_replicate_clusters(
        full_model["X_aligned"], valid_mask, silhouette_threshold=0.70
    )
    use_loco = cluster_labels is not None

    sub_models: list[tuple[np.ndarray, np.ndarray, dict[str, Any]]] = []
    if use_loco and cluster_labels is not None:
        for cid in np.unique(cluster_labels):
            mask_tr = cluster_labels != cid
            sm = _fit_subspace(
                X_mat[mask_tr],
                wn_grid,
                valid_mask,
                max_components=max_components,
                include_shift_mode=include_shift_mode,
                exact_shift_reg=include_shift_mode,
            )
            sub_models.append((np.where(~mask_tr)[0], mask_tr, sm))
    else:
        for i in range(n_lots):
            mask_tr = np.ones(n_lots, dtype=bool)
            mask_tr[i] = False
            sm = _fit_subspace(
                X_mat[mask_tr],
                wn_grid,
                valid_mask,
                max_components=max_components,
                include_shift_mode=include_shift_mode,
                exact_shift_reg=include_shift_mode,
            )
            sub_models.append((np.array([i], dtype=int), mask_tr, sm))

    cal = _calibrate_cv_t2q(
        X_mat,
        sub_models,
        full_model,
        wn_grid,
        valid_mask,
        n_eff=n_eff,
        alpha_fpr_target=alpha_fpr_target,
        include_shift_mode=include_shift_mode,
    )

    loo_t2 = [float(v) for v in cal["oof_t2"]]
    loo_q = [float(v) for v in cal["oof_q"]]
    loo_glrt = [float(v) for v in cal["oof_glrt"]]

    # Training-Lot Purity Audit: flag any outlier lot in training set via robust MAD of OOF-Q
    q_arr = np.asarray(loo_q, dtype=np.float64)
    q_med = float(np.median(q_arr))
    q_mad = max(float(np.median(np.abs(q_arr - q_med))) * 1.4826, 1e-8)
    suspect_training_lots: list[dict[str, Any]] = []
    if n_lots >= 5:
        for i, qv in enumerate(loo_q):
            rz = (qv - q_med) / q_mad
            if rz > 4.5 and qv > 3.0 * q_med:
                suspect_training_lots.append({
                    "lot_index": i,
                    "lot_id": lot_ids[i],
                    "loo_q": round(qv, 6),
                    "robust_z": round(float(rz), 2),
                })

    min_ref_eff = max(3, int(min_reference_spectra))
    meta_out = dict(metadata or {})
    meta_out["algorithm"] = "OptC_ExactShift_EMSC_SignedGLRT"
    meta_out["detector"] = "CV_PCA_T2_Q"
    meta_out["min_reference_spectra"] = min_ref_eff
    meta_out["additional_spectra_needed"] = max(0, min_ref_eff - n_lots)
    meta_out["validation_status"] = LOT_QC_VALIDATION_STATUS
    meta_out["cross_validation"] = {
        "mode": "LOCO" if use_loco else "LOO",
        "n_effective_groups": int(n_eff),
        "cluster_silhouette": round(float(sil_score), 4),
    }
    meta_out["training_lot_purity_audit"] = {
        "n_suspect_lots": len(suspect_training_lots),
        "suspect_lots": suspect_training_lots,
        "status": "CLEAN" if not suspect_training_lots else "WARNING_SUSPECT_REFERENCE_LOT",
    }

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
        sigma_loc=cal["sigma_loc"],
        mean_raw_norm=float(np.mean(raw_norms)),
        std_raw_norm=float(np.std(raw_norms, ddof=1)) if n_lots > 1 else 0.0,
        t2_limit=float(cal["t2_limit"]),
        q_limit=float(cal["q_limit"]),
        glrt_limit=float(cal["glrt_limit"]),
        min_pearson_r=float(cal["min_pearson_r"]),
        alpha_fpr_target=alpha_fpr_target,
        loo_t2_values=loo_t2,
        loo_q_values=loo_q,
        loo_glrt_values=loo_glrt,
        supplier_lot_ids=lot_ids,
        metadata=meta_out,
        use_exact_shift_emsc=True,
        min_reference_spectra=min_ref_eff,
        validation_status=LOT_QC_VALIDATION_STATUS,
    )
