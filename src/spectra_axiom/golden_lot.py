"""North Star III (v1.2.1 — Tournament 1 Champion: ExactShift-EMSC-SignedGLRT) — Industrial Incoming-Lot QC & Golden-Lot Envelopes.

Built for factory IQC/OQC release where a quality engineer has 5-20 OK reference
spectra of a qualified resin/adhesive/additive lot and must answer:
  1. Is the incoming lot statistically inside the qualified Golden-Lot envelope?
     (PASS / WARNING / FAIL_OUT_OF_SPEC with LOO-calibrated Hotelling T^2 & Q-SPE
     holding false-positive rate <= 3% on real multi-lot industrial spectra despite
     contact pressure, baseline curvature, and wavenumber calibration drift.)
  2. Does the incoming lot hide a 0.5-3.0 wt% trace foreign contaminant (e.g.,
     silicone mold release, ester plasticizer, amide slip agent, oxidation carbonyl,
     carbonate/talc filler bleed) that global correlation (r > 0.995) completely misses?
     (Solved via Exact CubicSpline Sub-Pixel Wavenumber Registration + EMSC [mu, 1, u, u^2]
     + Low-Rank PCA + Signed Multi-Scale Gaussian Matched-Filter GLRT with bipolar
     shift-dipole veto and slope-jitter variance floor.)
  3. Are all training OK lots themselves clean, or is a hidden outlier lot contaminating
     the calibration set? (Automatic Training-Lot Purity Audit via robust MAD Z-scores
     and trimmed-LOO calibration.)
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
from scipy.signal import find_peaks, savgol_filter
from scipy.spatial.distance import pdist, squareform

from spectra_axiom.opus_io import Spectrum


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
    ("fluoropolymer_ptfe", "Fluorocarbon / PTFE (C-F)", [(1140.0, 1230.0), (500.0, 650.0)]),
    ("sulfate_barium", "Sulfate / BaSO4 (SO4 2-)", [(1060.0, 1195.0), (600.0, 645.0)]),
    ("alkene_unsaturation", "Alkene / Unsaturated Lipid (=C-H / C=C)", [(3000.0, 3022.0), (960.0, 978.0)]),
    ("carbohydrate_polysaccharide", "Carbohydrate / Starch / Sugar (C-O-C / C-O)", [(985.0, 1160.0), (840.0, 950.0)]),
    ("sulfoxide_aging", "Sulfoxide Oxidative Aging (S=O)", [(1018.0, 1048.0)]),
    ("aliphatic_hydrocarbon", "Aliphatic Hydrocarbon (CH2/CH3)", [(2845.0, 2965.0), (1450.0, 1475.0), (1370.0, 1388.0)]),
    ("organochlorine_pvc", "Organochlorine / PVC (C-Cl)", [(605.0, 645.0), (680.0, 700.0), (1245.0, 1265.0)]),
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


def _emsc_project(
    wn_grid: np.ndarray,
    x: np.ndarray,
    mu: np.ndarray,
    valid_mask: np.ndarray,
) -> np.ndarray:
    """Extended Multiplicative Signal Correction (EMSC) onto [mu, 1, u, u^2] on valid_mask."""
    n = wn_grid.size
    u = np.linspace(-1.0, 1.0, n, dtype=np.float64)
    # Design matrix on valid points: [mu, 1, u, u^2]
    B = np.column_stack([mu, np.ones(n, dtype=np.float64), u, u * u])
    Bv = B[valid_mask]
    xv = x[valid_mask]
    reg = np.diag([1e-9, 1e-6, 1e-6, 1e-6])
    try:
        coef = np.linalg.solve(Bv.T @ Bv + reg, Bv.T @ xv)
    except np.linalg.LinAlgError:
        return x.copy()
    a_mult = float(coef[0])
    if a_mult < 0.25 or a_mult > 4.0:
        return x.copy()
    baseline_corr = coef[1] + coef[2] * u + coef[3] * (u * u)
    x_emsc = (x - baseline_corr) / a_mult
    return np.where(valid_mask, x_emsc, 0.0)


def _emsc_project_irls(
    wn_grid: np.ndarray,
    x: np.ndarray,
    mu: np.ndarray,
    valid_mask: np.ndarray,
    *,
    n_iter: int = 4,
) -> np.ndarray:
    """Huber-IRLS EMSC projection (Tournament T16: reduces cross-lab/multi-supplier FPR without losing trace sensitivity)."""
    n = wn_grid.size
    u = np.linspace(-1.0, 1.0, n, dtype=np.float64)
    B = np.column_stack([mu, np.ones(n, dtype=np.float64), u, u * u])
    Bv = B[valid_mask]
    xv = x[valid_mask]
    w = np.ones(xv.size, dtype=np.float64)
    reg = np.diag([1e-9, 1e-6, 1e-6, 1e-6])
    coef = np.array([1.0, 0.0, 0.0, 0.0], dtype=np.float64)
    for _ in range(max(1, int(n_iter))):
        sw = np.sqrt(np.maximum(w, 1e-8))
        Bw = Bv * sw[:, None]
        xw = xv * sw
        try:
            coef = np.linalg.solve(Bw.T @ Bw + reg, Bw.T @ xw)
        except np.linalg.LinAlgError:
            return _emsc_project(wn_grid, x, mu, valid_mask)
        res = xv - Bv @ coef
        sc = max(1.4826 * float(np.median(np.abs(res))), 1e-5)
        dh = 1.345 * sc
        w = np.where(np.abs(res) <= dh, 1.0, dh / np.maximum(np.abs(res), 1e-9))
    a_mult = float(coef[0])
    if a_mult < 0.25 or a_mult > 4.0:
        return _emsc_project(wn_grid, x, mu, valid_mask)
    baseline_corr = coef[1] + coef[2] * u + coef[3] * (u * u)
    x_emsc = (x - baseline_corr) / a_mult
    return np.where(valid_mask, x_emsc, 0.0)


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

    Unlike rectified clipping ``max(res, 0)``, convolving the SIGNED orthogonal residual preserves
    exact zero-mean noise cancellation while detecting genuine positive additive contaminant bands,
    and suppresses residual shift-derivative dipoles (+/- adjacent lobes).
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
            # Bipolar shift-dipole veto: if a positive Z peak sits next to a comparable negative lobe
            # within +/- 1.5*FWHM, attenuate the dipole artifact (additive trace contaminants are monopolar +).
            rad = max(2, int(round(1.5 * fwhm / dwn)))
            neg_mag = np.maximum(-z, 0.0)
            # Local max of negative lobe magnitude via strided/sliding window
            if rad > 0 and n > 2 * rad:
                # Fast sliding max using padded chunks
                pad_neg = np.pad(neg_mag, (rad, rad), mode="constant", constant_values=0.0)
                win_view = np.lib.stride_tricks.sliding_window_view(pad_neg, 2 * rad + 1)
                local_neg = np.max(win_view, axis=1)
            else:
                local_neg = np.zeros_like(neg_mag)
            pos_z = np.maximum(z, 0.0)
            bipolar_ratio = local_neg / np.maximum(pos_z, 1e-6)
            # Smooth attenuation when adjacent negative lobe >= 55% of positive peak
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
    #    Never trigger solely from C-O without C=O or solely from an isolated C=O peak without C-O.
    has_ester_pair = _has_band(1726.0, 1758.0) and _has_band(1100.0, 1295.0)
    if has_ester_pair and (_in(1726.0, 1758.0) or _in(1100.0, 1295.0)):
        return ("ester_plasticizer", "Ester / Phthalate / Plasticizer (C=O / C-O)")

    # 4. Oxidation Carbonyl (ketone / carboxylic acid / conjugated aldehyde C=O: 1685-1735 cm^-1)
    if _in(1685.0, 1735.0):
        return ("oxidation_carbonyl", "Thermal/UV Oxidation Carbonyl (Ketone/Acid/Aldehyde)")

    # 5. Amide / Protein / Slip Agent: obligatory Amide I (1625-1675) + Amide II (1515-1575)
    #    (Never solely from 1635 water bend or 1635+3300 liquid water pair!)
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

    # 9. Fluoropolymer / PTFE: C-F stretch (1140-1230) + CF2 wag/rock (500-650)
    if _has_band(1140.0, 1230.0) and _has_band(500.0, 650.0):
        if _in(1140.0, 1230.0) or _in(500.0, 650.0):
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
    #     Guard against EMSC silent-region baseline ripples (1810-2200 / 2400-2790) or tiny diamond-edge noise.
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
    #     so generic organic matrix C-H variations do not misfire.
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
    include_tilt_mode: bool,
    *,
    use_emsc: bool = True,
    exact_shift_reg: bool = True,
) -> dict[str, Any]:
    """Fit robust median template, exact sub-pixel aligned EMSC-PCA subspace, and nuisance modes."""
    n_lots, n_wn = X_mat.shape
    mu = np.median(X_mat, axis=0)
    mu = np.where(valid_mask, mu, 0.0)
    mu_norm = float(np.linalg.norm(mu))
    if mu_norm > 1e-9:
        mu = mu / mu_norm

    # Sub-pixel CubicSpline alignment + EMSC conditioning on training lots
    X_aligned = np.empty_like(X_mat)
    for i in range(n_lots):
        xi = X_mat[i]
        if exact_shift_reg and include_shift_mode:
            xi, _ = _estimate_subpixel_shift(wn_grid, xi, mu, valid_mask, max_shift_cm1=2.0)
        if use_emsc:
            xi = _emsc_project(wn_grid, xi, mu, valid_mask)
        X_aligned[i] = xi

    # Refine robust median center on aligned & EMSC-conditioned lots
    mu_ref = np.median(X_aligned, axis=0)
    mu_ref = np.where(valid_mask, np.maximum(mu_ref, 0.0), 0.0)
    mn = float(np.linalg.norm(mu_ref))
    if mn > 1e-9:
        mu = mu_ref / mn

    Xc = X_aligned - mu[None, :]
    Xc[:, ~valid_mask] = 0.0

    # SVD of centered OK lot matrix
    _, s, Vt = np.linalg.svd(Xc, full_matrices=False)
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
    # Shrink small eigenvalues toward floor so T^2 never explodes on tight synthetic/clean lots
    lam_floor = max(float(np.mean(eigvals)) * 0.08 if eigvals.size else 1e-8, 1e-7)
    lam_reg = np.maximum(lam_pca, lam_floor)

    # Physical nuisance modes (kept for legacy compatibility & residual sub-degree-of-freedom cleanup)
    nuisance_vecs: list[np.ndarray] = []
    dmu = np.gradient(mu, wn_grid)
    dmu = np.where(valid_mask, dmu, 0.0)
    shift_norm = float(np.linalg.norm(dmu))
    if include_shift_mode and shift_norm > 1e-12:
        nuisance_vecs.append(dmu / shift_norm)
    if include_tilt_mode:
        wn_mid = 0.5 * (float(wn_grid[0]) + float(wn_grid[-1]))
        wn_half = max(0.5 * abs(float(wn_grid[-1] - wn_grid[0])), 10.0)
        tilt = ((wn_grid - wn_mid) / wn_half) * mu
        tilt = np.where(valid_mask, tilt, 0.0)
        tn = float(np.linalg.norm(tilt))
        if tn > 1e-12:
            nuisance_vecs.append(tilt / tn)

    # Orthogonalize nuisance modes against P_pca (Gram-Schmidt)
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
        "dmu_raw": dmu,
        "use_emsc": use_emsc,
        "exact_shift_reg": exact_shift_reg,
    }


def _project_residual(
    x: np.ndarray,
    model: dict[str, Any],
    wn_grid: np.ndarray | None = None,
    valid_mask: np.ndarray | None = None,
    max_shift_cm1: float = 2.0,
) -> dict[str, Any]:
    """Exact sub-pixel registration + EMSC + PCA projection onto Golden-Lot subspace."""
    mu = model["mu"]
    P_pca = model["P_pca"]
    lam_reg = model["lam_reg"]
    P_nuis = model["P_nuis"]
    shift_norm = float(model["shift_norm"])
    dmu_unit = model["dmu_unit"]
    use_emsc = bool(model.get("use_emsc", True))
    use_irls_emsc = bool(model.get("use_irls_emsc", False))
    exact_shift_reg = bool(model.get("exact_shift_reg", True))

    x_work = x
    shift_cm1 = 0.0
    if wn_grid is not None and valid_mask is not None:
        if exact_shift_reg and shift_norm > 1e-12:
            x_work, shift_cm1 = _estimate_subpixel_shift(wn_grid, x, mu, valid_mask, max_shift_cm1=max_shift_cm1)
        if use_emsc:
            if use_irls_emsc:
                x_work = _emsc_project_irls(wn_grid, x_work, mu, valid_mask)
            else:
                x_work = _emsc_project(wn_grid, x_work, mu, valid_mask)

    dx = x_work - mu
    scores = P_pca @ dx
    t2 = float(np.sum((scores * scores) / lam_reg))
    recon = mu + P_pca.T @ scores

    # Residual sub-shift / chromatic tilt cleanup bounded tightly
    if P_nuis.shape[0] > 0:
        dx_rem = x_work - recon
        c_nuis = P_nuis @ dx_rem
        if shift_norm > 1e-12:
            if abs(shift_cm1) < 1e-6:
                raw_shift = float(np.dot(dx_rem, dmu_unit)) / shift_norm
                shift_cm1 = float(np.clip(raw_shift, -max_shift_cm1, max_shift_cm1))
                max_c0 = max_shift_cm1 * shift_norm
            else:
                # Already sub-pixel registered; allow only tiny <=0.25 cm^-1 residual linear cleanup
                max_c0 = 0.25 * shift_norm
            c_nuis[0] = float(np.clip(c_nuis[0], -max_c0, max_c0))
        if c_nuis.size >= 2:
            c_nuis[1] = float(np.clip(c_nuis[1], -0.10, 0.10))
        recon = recon + P_nuis.T @ c_nuis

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

    def _model_dict(self) -> dict[str, Any]:
        return {
            "mu": self.mu,
            "P_pca": self.P_pca,
            "lam_reg": self.lam_reg,
            "P_nuis": self.P_nuis,
            "shift_norm": self.shift_norm,
            "dmu_unit": self.dmu_unit,
            "use_emsc": self.use_exact_shift_emsc,
            "exact_shift_reg": self.use_exact_shift_emsc,
        }

    def evaluate(
        self,
        spec: Spectrum,
        *,
        sample_name: str | None = None,
        use_irls_emsc: bool = False,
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

        md = self._model_dict()
        eff_t2_limit = self.t2_limit
        eff_q_limit = self.q_limit
        eff_glrt_limit = self.glrt_limit
        eff_min_pearson_r = self.min_pearson_r
        eff_sigma_loc = self.sigma_loc
        if use_irls_emsc:
            md["use_irls_emsc"] = True
            irls_cal = self.metadata.get("irls_calibration")
            if isinstance(irls_cal, dict):
                eff_t2_limit = float(irls_cal.get("t2_limit", eff_t2_limit))
                eff_q_limit = float(irls_cal.get("q_limit", eff_q_limit))
                eff_glrt_limit = float(irls_cal.get("glrt_limit", eff_glrt_limit))
                eff_min_pearson_r = float(irls_cal.get("min_pearson_r", eff_min_pearson_r))
                sig_raw = irls_cal.get("sigma_loc")
                if isinstance(sig_raw, (list, np.ndarray)) and len(sig_raw) == self.wn_grid.size:
                    eff_sigma_loc = np.asarray(sig_raw, dtype=np.float64)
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
        res_pos = np.maximum(residual, 0.0)
        x_al = proj["x_aligned"]

        # Pearson r on aligned valid points
        xv = x_al[self.valid_mask]
        mv = self.mu[self.valid_mask]
        c_mat = np.corrcoef(xv, mv)
        pearson_r = float(c_mat[0, 1]) if np.isfinite(c_mat[0, 1]) else 0.0

        # Localized Signed Multi-Scale Matched-Filter GLRT with bipolar shift-dipole veto
        z_curve, w_curve = _matched_filter_glrt(
            self.wn_grid,
            residual,
            eff_sigma_loc,
            self.valid_mask,
            signed_mode=self.use_exact_shift_emsc,
            bipolar_veto=self.use_exact_shift_emsc,
        )
        max_z = float(np.max(z_curve)) if z_curve.size else 0.0

        dwn = max(abs(float(self.wn_grid[-1] - self.wn_grid[0])) / max(self.wn_grid.size - 1, 1), 0.5)
        min_dist = max(4, int(round(32.0 / dwn)))
        pk_thresh = max(eff_glrt_limit * 0.90, 4.5)
        pks, _ = find_peaks(z_curve, height=pk_thresh, prominence=1.5, distance=min_dist)
        partner_thresh = max(eff_glrt_limit * 0.45, 3.5)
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

        # Estimate total trace foreign fraction from positive residual area above 2.2*sigma_loc
        sig_pos_mask = self.valid_mask & (res_pos > 2.2 * eff_sigma_loc)
        est_contam_pct = min(100.0, (float(np.sum(res_pos[sig_pos_mask])) / total_area) * 100.0)
        intensity_ratio = raw_norm / max(self.mean_raw_norm, 1e-9)

        # Disposition rules + structured diagnostic codes
        codes: list[str] = []
        notes: list[str] = []
        fail_flags = 0
        warn_flags = 0

        if q_spe > eff_q_limit:
            fail_flags += 1
            codes.append("QC_Q_RESIDUAL_FAIL")
            notes.append(f"Q-residual ({q_spe:.5f}) exceeds Golden-Lot limit ({eff_q_limit:.5f}).")
        elif q_spe > 0.85 * eff_q_limit:
            warn_flags += 1
            codes.append("QC_Q_RESIDUAL_WARNING")
            notes.append(f"Q-residual ({q_spe:.5f}) approaching upper warning limit ({eff_q_limit:.5f}).")

        if max_z > eff_glrt_limit and any(a.glrt_z_score > eff_glrt_limit for a in anomalies):
            fail_flags += 1
            codes.append("QC_TRACE_CONTAMINANT_DETECTED")
            top_a = anomalies[0]
            notes.append(
                f"Localized Signed-GLRT trace anomaly at {top_a.wavenumber_cm1:.1f} cm^-1 "
                f"(Z={top_a.glrt_z_score:.1f} > limit {eff_glrt_limit:.1f}; est. {est_contam_pct:.2f}% area; "
                f"clue: {top_a.chemical_clue_label})."
            )
        elif max_z > 0.88 * eff_glrt_limit:
            warn_flags += 1
            codes.append("QC_TRACE_ANOMALY_WARNING")

        if t2 > eff_t2_limit:
            fail_flags += 1
            codes.append("QC_HOTELLING_T2_FAIL")
            notes.append(f"Hotelling T^2 ({t2:.2f}) exceeds Golden-Lot subspace limit ({eff_t2_limit:.2f}).")
        elif t2 > 0.85 * eff_t2_limit:
            warn_flags += 1
            codes.append("QC_HOTELLING_T2_WARNING")

        if pearson_r < eff_min_pearson_r:
            fail_flags += 1
            codes.append("QC_CORRELATION_FAIL")
            notes.append(f"Lot correlation r={pearson_r:.4f} below minimum spec ({eff_min_pearson_r:.4f}).")

        # Dual-domain Mid-IR monitoring (2nd-derivative fingerprint for non-aqueous; local optical window for aqueous)
        dual_meta = self.metadata.get("dual_domain")
        if isinstance(dual_meta, dict):
            dd_mode = str(dual_meta.get("mode", ""))
            cal_key = "irls" if use_irls_emsc else "ols"
            dd_cal = dual_meta.get(cal_key) or dual_meta.get("ols")
            if dd_mode == "d2_fingerprint" and isinstance(dd_cal, dict):
                lo_d2 = float(dual_meta.get("lo_wn", 800.0))
                hi_d2 = float(dual_meta.get("hi_wn", 1800.0))
                win_d2 = float(dual_meta.get("win_cm1", 26.0))
                poly_d2 = int(dual_meta.get("poly", 3))
                v_d2, _ = _sg_d2_fingerprint(
                    x_al, self.wn_grid, self.valid_mask, lo=lo_d2, hi=hi_d2, win_cm1=win_d2, poly=poly_d2
                )
                d2_mu = np.asarray(dd_cal.get("mu", []), dtype=np.float64)
                d2_P = np.asarray(dd_cal.get("P_pca", []), dtype=np.float64)
                d2_lam = np.asarray(dd_cal.get("lam_reg", []), dtype=np.float64)
                if (
                    v_d2 is not None
                    and d2_mu.size == v_d2.size
                    and d2_P.ndim == 2
                    and d2_P.shape[1] == v_d2.size
                    and d2_lam.size == d2_P.shape[0]
                ):
                    t2_d2, q_d2, _ = _project_compact_pca(v_d2, d2_mu, d2_P, d2_lam)
                    d2_q_lim = float(dd_cal.get("q_limit", float("inf")))
                    d2_t2_lim = float(dd_cal.get("t2_limit", float("inf")))
                    if q_d2 > d2_q_lim or t2_d2 > d2_t2_lim:
                        fail_flags += 1
                        codes.append("QC_FINGERPRINT_D2_FAIL")
                        notes.append(
                            f"2nd-derivative fingerprint ({lo_d2:.0f}-{hi_d2:.0f} cm^-1) shift detected "
                            f"(Q_d2={q_d2:.5f}/{d2_q_lim:.5f}, T^2_d2={t2_d2:.2f}/{d2_t2_lim:.2f})."
                        )
            elif dd_mode == "aqueous_window" and isinstance(dd_cal, dict):
                lo_aq = float(dual_meta.get("lo_wn", 950.0))
                hi_aq = float(dual_meta.get("hi_wn", 1500.0))
                aq_mask = self.valid_mask & (self.wn_grid >= lo_aq) & (self.wn_grid <= hi_aq)
                ref_aq = np.asarray(dd_cal.get("ref", []), dtype=np.float64)
                mu_aq = np.asarray(dd_cal.get("mu", []), dtype=np.float64)
                P_aq = np.asarray(dd_cal.get("P_pca", []), dtype=np.float64)
                lam_aq = np.asarray(dd_cal.get("lam_reg", []), dtype=np.float64)
                n_aq = int(np.sum(aq_mask))
                if (
                    n_aq >= 24
                    and ref_aq.size == n_aq
                    and mu_aq.size == n_aq
                    and P_aq.ndim == 2
                    and P_aq.shape[1] == n_aq
                    and lam_aq.size == P_aq.shape[0]
                ):
                    xc_aq, _ = _local_aqueous_emsc(
                        self.wn_grid[aq_mask], x_norm[aq_mask], ref_aq, use_irls=use_irls_emsc
                    )
                    _, q_aq, _ = _project_compact_pca(xc_aq, mu_aq, P_aq, lam_aq)
                    aq_q_lim = float(dd_cal.get("q_limit", float("inf")))
                    if q_aq > aq_q_lim:
                        fail_flags += 1
                        codes.append("QC_AQUEOUS_WINDOW_FAIL")
                        notes.append(
                            f"Aqueous optical-window ({lo_aq:.0f}-{hi_aq:.0f} cm^-1) solute residual "
                            f"Q_aq={q_aq:.5f} exceeds limit ({aq_q_lim:.5f})."
                        )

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
                f"shift={shift_cm1:+.2f} cm^-1, T^2={t2:.2f}/{eff_t2_limit:.2f}, "
                f"Q={q_spe:.5f}/{eff_q_limit:.5f}, max_Z={max_z:.2f}/{eff_glrt_limit:.2f})."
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
            t2_limit=eff_t2_limit,
            q_residual=q_spe,
            q_limit=eff_q_limit,
            max_glrt_z=max_z,
            glrt_limit=eff_glrt_limit,
            pearson_r=pearson_r,
            min_pearson_r=eff_min_pearson_r,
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
            "use_exact_shift_emsc": bool(self.use_exact_shift_emsc),
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "GoldenLotEnvelope":
        """Deserialize a GoldenLotEnvelope from LocalLabPack JSON (backward-compatible with v1.2.0)."""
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
            use_exact_shift_emsc=bool(data.get("use_exact_shift_emsc", False)),
        )


def _robust_trimmed_upper_limit(
    vals: np.ndarray,
    n_lots: int,
    *,
    z_tail: float,
    min_floor: float,
    fin_scale: float = 1.15,
    min_rel_std: float = 0.25,
) -> float:
    """Finite-sample trimmed upper control limit robust against single-lot LOO leverage spikes."""
    arr = np.sort(np.asarray(vals, dtype=np.float64))
    fin_mult = 1.0 + fin_scale / np.sqrt(max(float(n_lots), 3.0))
    # When n_lots >= 8, guard against 1 extreme leverage outlier via Winsorized 90th-percentile blend
    if arr.size >= 8:
        med = float(np.median(arr))
        mad = float(np.median(np.abs(arr - med))) * 1.4826
        rob_hi = med + (z_tail + 0.6) * max(mad, min_rel_std * max(med, 1e-9))
        # Blend max with robust bound so genuine multi-lot spread is respected while 1 outlier cannot explode limit
        eff_max = float(min(arr[-1], max(arr[-2] * 1.18, rob_hi)))
        arr_m = np.minimum(arr, eff_max)
    else:
        eff_max = float(arr[-1])
        arr_m = arr
    mean_v = float(np.mean(arr_m))
    std_v = float(np.std(arr_m, ddof=1)) if arr_m.size > 1 else 0.0
    return float(max(
        eff_max * fin_mult,
        mean_v + z_tail * max(std_v, min_rel_std * mean_v),
        min_floor,
    ))


def _is_aqueous_matrix(wn_grid: np.ndarray, mu: np.ndarray, valid_mask: np.ndarray) -> bool:
    """Universal Mid-IR physical detector for water-dominated aqueous matrices.

    Aqueous matrices exhibit a strong broad O-H stretch (3050-3650 cm^-1) and H-O-H bend
    (1580-1700 cm^-1) that dominate over fingerprint solute absorbance (900-1450 cm^-1).
    """
    if int(np.sum(valid_mask)) < 32:
        return False
    y = mu - float(np.min(mu[valid_mask]))
    rng = float(np.max(y[valid_mask]) - np.min(y[valid_mask]))
    if rng <= 1e-9:
        return False
    m_oh = valid_mask & (wn_grid >= 3050.0) & (wn_grid <= 3650.0)
    m_hoh = valid_mask & (wn_grid >= 1580.0) & (wn_grid <= 1700.0)
    m_fp = valid_mask & (wn_grid >= 900.0) & (wn_grid <= 1450.0)
    if not (np.any(m_oh) and np.any(m_hoh) and np.any(m_fp)):
        return False
    oh = float(np.max(y[m_oh]))
    hoh = float(np.max(y[m_hoh]))
    fp = float(np.max(y[m_fp]))
    return (oh / rng > 0.35) and (hoh / rng > 0.12) and (hoh > 0.35 * fp)


def _sg_d2_fingerprint(
    X_al: np.ndarray,
    wn_grid: np.ndarray,
    valid_mask: np.ndarray,
    *,
    lo: float = 800.0,
    hi: float = 1800.0,
    win_cm1: float = 26.0,
    poly: int = 3,
) -> tuple[np.ndarray | None, np.ndarray]:
    """Negated Savitzky-Golay 2nd derivative (-d^2A/dwn^2) in the Mid-IR fingerprint window, unit-L2 normalized."""
    m = valid_mask & (wn_grid >= lo) & (wn_grid <= hi)
    n_m = int(np.sum(m))
    if n_m < 25:
        return None, m
    dwn = max(abs(float(wn_grid[-1] - wn_grid[0])) / max(wn_grid.size - 1, 1), 0.5)
    win = int(round(win_cm1 / dwn))
    if win % 2 == 0:
        win += 1
    min_win = poly + 2 if (poly + 2) % 2 == 1 else poly + 3
    win = max(min_win, win)
    if win >= wn_grid.size:
        win = max(min_win, (wn_grid.size // 2) * 2 - 1)
    if win > wn_grid.size or win <= poly:
        return None, m
    if X_al.ndim == 1:
        d2 = -savgol_filter(X_al, window_length=win, polyorder=poly, deriv=2, delta=dwn)
        v = d2[m]
        nrm = float(np.linalg.norm(v))
        return (v / nrm if nrm > 1e-12 else v), m
    d2 = -savgol_filter(X_al, window_length=win, polyorder=poly, deriv=2, delta=dwn, axis=1)
    V = d2[:, m]
    nrms = np.linalg.norm(V, axis=1, keepdims=True)
    return np.where(nrms > 1e-12, V / np.maximum(nrms, 1e-12), V), m


def _fit_compact_pca(
    V: np.ndarray,
    *,
    max_k: int = 2,
    var_thresh: float = 0.92,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Fit a compact low-rank PCA subspace with regularized eigenvalue floor."""
    mu = np.mean(V, axis=0)
    Xc = V - mu
    n = int(V.shape[0])
    _, S, Vt = np.linalg.svd(Xc, full_matrices=False)
    eigvals = (S * S) / max(n - 1, 1)
    tot = float(np.sum(eigvals))
    k_cap = min(max_k, max(1, n - 2), 5)
    k = 1
    if tot > 1e-15:
        cum = np.cumsum(eigvals) / tot
        for j in range(min(k_cap, eigvals.size)):
            k = j + 1
            if cum[j] >= var_thresh:
                break
    P = Vt[:k].copy()
    lam = eigvals[:k].copy()
    lam_floor = max(float(np.mean(eigvals)) * 0.08 if eigvals.size else 1e-8, 1e-7)
    return mu, P, np.maximum(lam, lam_floor)


def _project_compact_pca(
    v: np.ndarray,
    mu: np.ndarray,
    P: np.ndarray,
    lam_reg: np.ndarray,
) -> tuple[float, float, np.ndarray]:
    """Project a feature vector onto a compact PCA subspace, returning (T^2, Q, residual)."""
    dx = v - mu
    sc = P @ dx
    t2 = float(np.sum((sc * sc) / lam_reg))
    res = dx - P.T @ sc
    q = float(np.dot(res, res))
    return t2, q, res


def _local_aqueous_emsc(
    wn_sub: np.ndarray,
    x_sub: np.ndarray,
    ref_sub: np.ndarray,
    *,
    use_irls: bool = False,
) -> tuple[np.ndarray, float]:
    """Local aqueous optical-window EMSC projecting out quadratic baseline and H2O Lorentzian wings."""
    u = np.linspace(-1.0, 1.0, wn_sub.size, dtype=np.float64)
    w_hoh = 1.0 / (1.0 + ((wn_sub - 1640.0) / 55.0) ** 2)
    w_lib = 1.0 / (1.0 + ((wn_sub - 700.0) / 120.0) ** 2)
    A = np.column_stack([ref_sub, np.ones_like(u), u, u * u, w_hoh, w_lib])
    coef, *_ = np.linalg.lstsq(A, x_sub, rcond=None)
    if use_irls:
        for _ in range(3):
            r = x_sub - A @ coef
            s = max(float(np.median(np.abs(r))) * 1.4826, 1e-8)
            w = np.where(np.abs(r) <= 1.345 * s, 1.0, (1.345 * s) / np.maximum(np.abs(r), 1e-12))
            sw = np.sqrt(w)
            coef, *_ = np.linalg.lstsq(A * sw[:, None], x_sub * sw, rcond=None)
    b = float(coef[0])
    bg = A[:, 1:] @ coef[1:]
    if abs(b) < 1e-4:
        b = 1e-4 if b >= 0.0 else -1e-4
    return (x_sub - bg) / b, b


def _fit_aqueous_window(
    X_raw_sub: np.ndarray,
    wn_sub: np.ndarray,
    *,
    use_irls: bool = False,
    k_pca: int = 1,
) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Iteratively align aqueous optical-window solute spectra and fit a compact PCA subspace."""
    ref = np.median(X_raw_sub, axis=0)
    u = np.linspace(-1.0, 1.0, wn_sub.size, dtype=np.float64)
    B = np.column_stack([np.ones_like(u), u])
    ref = ref - B @ np.linalg.lstsq(B, ref, rcond=None)[0]
    rn = float(np.linalg.norm(ref))
    if rn > 1e-12:
        ref = ref / rn
    for _ in range(2):
        aligned = np.vstack([_local_aqueous_emsc(wn_sub, x, ref, use_irls=use_irls)[0] for x in X_raw_sub])
        ref = np.median(aligned, axis=0)
        rn = float(np.linalg.norm(ref))
        if rn > 1e-12:
            ref = ref / rn
    aligned = np.vstack([_local_aqueous_emsc(wn_sub, x, ref, use_irls=use_irls)[0] for x in X_raw_sub])
    mu, P, lam_reg = _fit_compact_pca(aligned, max_k=k_pca, var_thresh=0.99)
    return ref, mu, P, lam_reg, aligned


def _calibrate_dual_domain(
    X_mat: np.ndarray,
    sub_models: list[tuple[np.ndarray, np.ndarray, dict[str, Any]]],
    full_model: dict[str, Any],
    wn_grid: np.ndarray,
    valid_mask: np.ndarray,
    *,
    n_eff: int,
    alpha_fpr_target: float,
    max_components: int,
) -> dict[str, Any] | None:
    """Calibrate dual-domain channel (2nd-derivative fingerprint or aqueous optical window) for OLS & IRLS."""
    n_lots = int(X_mat.shape[0])
    aq_flag = _is_aqueous_matrix(wn_grid, full_model["mu"], valid_mask)
    alpha_each = max(float(alpha_fpr_target) / 5.0, 1e-4)

    if not aq_flag:
        lo_d2, hi_d2, win_d2, poly_d2 = 800.0, 1800.0, 26.0, 3
        d2_max_k = min(max(int(max_components), 1), 2)
        out: dict[str, Any] = {
            "mode": "d2_fingerprint",
            "lo_wn": lo_d2,
            "hi_wn": hi_d2,
            "win_cm1": win_d2,
            "poly": poly_d2,
        }
        df_t = max(int(n_eff) - 1, 6)
        t_crit = float(stats.t.ppf(1.0 - alpha_each, df=df_t))
        pred_scale = float(np.sqrt(1.0 + 1.0 / max(float(n_eff), 3.0)))
        z_joint = min(3.60, max(2.65, t_crit * pred_scale))

        for cal_key, use_irls in (("ols", False), ("irls", True)):
            fm_u = dict(full_model)
            fm_u["use_irls_emsc"] = use_irls
            X_al_full = np.vstack([
                _project_residual(X_mat[i], fm_u, wn_grid=wn_grid, valid_mask=valid_mask)["x_aligned"]
                for i in range(n_lots)
            ])
            V_full, _ = _sg_d2_fingerprint(
                X_al_full, wn_grid, valid_mask, lo=lo_d2, hi=hi_d2, win_cm1=win_d2, poly=poly_d2
            )
            if V_full is None:
                return None
            d2_mu, d2_P, d2_lam = _fit_compact_pca(V_full, max_k=d2_max_k, var_thresh=0.92)
            oof_t2 = np.zeros(n_lots, dtype=np.float64)
            oof_q = np.zeros(n_lots, dtype=np.float64)
            for idxs, mask_tr, sm in sub_models:
                sm_u = dict(sm)
                sm_u["use_irls_emsc"] = use_irls
                tr_al = np.vstack([
                    _project_residual(X_mat[j], sm_u, wn_grid=wn_grid, valid_mask=valid_mask)["x_aligned"]
                    for j in np.where(mask_tr)[0]
                ])
                V_tr, _ = _sg_d2_fingerprint(
                    tr_al, wn_grid, valid_mask, lo=lo_d2, hi=hi_d2, win_cm1=win_d2, poly=poly_d2
                )
                if V_tr is None:
                    return None
                m_s, P_s, l_s = _fit_compact_pca(V_tr, max_k=d2_max_k, var_thresh=0.92)
                for idx in idxs:
                    xal_i = _project_residual(X_mat[idx], sm_u, wn_grid=wn_grid, valid_mask=valid_mask)["x_aligned"]
                    v_i, _ = _sg_d2_fingerprint(
                        xal_i, wn_grid, valid_mask, lo=lo_d2, hi=hi_d2, win_cm1=win_d2, poly=poly_d2
                    )
                    if v_i is None:
                        continue
                    t2i, qi, _ = _project_compact_pca(v_i, m_s, P_s, l_s)
                    oof_t2[idx] = t2i
                    oof_q[idx] = qi

            kd2 = max(int(d2_P.shape[0]), 1)
            nf2 = max(int(n_eff), kd2 + 5)
            df22 = max(nf2 - kd2, 5)
            d2_tym = float((kd2 * (nf2 * nf2 - 1.0)) / (nf2 * df22) * float(stats.f.ppf(1.0 - alpha_each, kd2, df22)))
            d2_t2_lim = _robust_trimmed_upper_limit(
                oof_t2, n_eff, z_tail=z_joint, min_floor=max(6.0, d2_tym), fin_scale=1.05
            )
            d2_q_lim = _robust_trimmed_upper_limit(
                oof_q, n_eff, z_tail=z_joint, min_floor=1e-5, fin_scale=1.05
            )
            out[cal_key] = {
                "mu": [round(float(v), 7) for v in d2_mu],
                "P_pca": [[round(float(x), 7) for x in row] for row in d2_P],
                "lam_reg": [float(v) for v in d2_lam],
                "t2_limit": float(d2_t2_lim),
                "q_limit": float(d2_q_lim),
            }
        return out

    # Aqueous matrix: local optical-window EMSC solute monitor (950-1500 cm^-1)
    lo_aq, hi_aq = 950.0, 1500.0
    aq_mask = valid_mask & (wn_grid >= lo_aq) & (wn_grid <= hi_aq)
    if int(np.sum(aq_mask)) < 24:
        return None
    wn_aq = wn_grid[aq_mask]
    X_aq = X_mat[:, aq_mask]
    out_aq: dict[str, Any] = {
        "mode": "aqueous_window",
        "lo_wn": lo_aq,
        "hi_wn": hi_aq,
    }
    for cal_key, use_irls in (("ols", False), ("irls", True)):
        ref_f, mu_f, P_f, lam_f, al_f = _fit_aqueous_window(X_aq, wn_aq, use_irls=use_irls, k_pca=1)
        aq_lbl, aq_neff, _ = _detect_replicate_clusters(
            al_f, np.ones(wn_aq.size, dtype=bool), silhouette_threshold=0.38
        )
        oof_aq_q = np.zeros(n_lots, dtype=np.float64)
        if aq_lbl is not None:
            for cid in np.unique(aq_lbl):
                mtr = aq_lbl != cid
                r_s, m_s, P_s, l_s, _ = _fit_aqueous_window(X_aq[mtr], wn_aq, use_irls=use_irls, k_pca=1)
                for idx in np.where(~mtr)[0]:
                    xc, _ = _local_aqueous_emsc(wn_aq, X_aq[idx], r_s, use_irls=use_irls)
                    _, qi, _ = _project_compact_pca(xc, m_s, P_s, l_s)
                    oof_aq_q[idx] = qi
        else:
            aq_neff = n_eff
            for idxs, mask_tr, _ in sub_models:
                r_s, m_s, P_s, l_s, _ = _fit_aqueous_window(X_aq[mask_tr], wn_aq, use_irls=use_irls, k_pca=1)
                for idx in idxs:
                    xc, _ = _local_aqueous_emsc(wn_aq, X_aq[idx], r_s, use_irls=use_irls)
                    _, qi, _ = _project_compact_pca(xc, m_s, P_s, l_s)
                    oof_aq_q[idx] = qi

        df_aq = max(int(aq_neff) - 1, 6)
        tc_aq = float(stats.t.ppf(1.0 - alpha_each, df=df_aq))
        ps_aq = float(np.sqrt(1.0 + 1.0 / max(float(aq_neff), 3.0)))
        z_aq = min(3.60, max(2.65, tc_aq * ps_aq))
        aq_q_lim = _robust_trimmed_upper_limit(
            oof_aq_q, aq_neff, z_tail=z_aq, min_floor=1e-6, fin_scale=1.05
        )
        out_aq[cal_key] = {
            "ref": [round(float(v), 7) for v in ref_f],
            "mu": [round(float(v), 7) for v in mu_f],
            "P_pca": [[round(float(x), 7) for x in row] for row in P_f],
            "lam_reg": [float(v) for v in lam_f],
            "q_limit": float(aq_q_lim),
        }
    return out_aq


def _detect_replicate_clusters(
    X_aligned: np.ndarray,
    valid_mask: np.ndarray,
    *,
    silhouette_threshold: float = 0.38,
) -> tuple[np.ndarray | None, int, float]:
    """Unsupervised Ward-linkage replicate cluster detector on EMSC-aligned training spectra.

    When a training set contains multiple replicate scans from a small number of underlying
    lots/suppliers/brands, standard leave-one-spectrum-out CV leaks near-identical siblings across
    the train/validation split and underestimates unseen-lot variance. When strong cluster structure
    is detected (mean silhouette >= ``silhouette_threshold`` with >= 2 multi-spectrum clusters and
    every holdout leaving >= 3 training spectra), returns cluster labels for Leave-One-Cluster-Out
    (LOCO) calibration; otherwise returns ``None`` so IID sets seamlessly use standard LOO.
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


def _calibrate_oof_statistics(
    X_mat: np.ndarray,
    sub_models: list[tuple[np.ndarray, np.ndarray, dict[str, Any]]],
    full_model: dict[str, Any],
    wn_grid: np.ndarray,
    valid_mask: np.ndarray,
    *,
    n_eff: int,
    alpha_fpr_target: float,
    include_shift_mode: bool,
    use_irls_emsc: bool,
    n_joint_tests: int = 5,
) -> dict[str, Any]:
    """Compute out-of-fold (LOCO or LOO) control statistics and joint-FPR limits for OLS or IRLS EMSC."""
    n_lots = int(X_mat.shape[0])
    oof_t2 = np.zeros(n_lots, dtype=np.float64)
    oof_q = np.zeros(n_lots, dtype=np.float64)
    oof_r = np.zeros(n_lots, dtype=np.float64)
    oof_res = np.zeros_like(X_mat)

    for idxs, _, sm in sub_models:
        sm_use = dict(sm)
        sm_use["use_irls_emsc"] = use_irls_emsc
        for idx in idxs:
            proj_i = _project_residual(X_mat[idx], sm_use, wn_grid=wn_grid, valid_mask=valid_mask)
            oof_t2[idx] = float(proj_i["t2"])
            oof_q[idx] = float(proj_i["q_spe"])
            oof_res[idx] = proj_i["residual"]
            c_m = np.corrcoef(proj_i["x_aligned"][valid_mask], sm_use["mu"][valid_mask])
            oof_r[idx] = float(c_m[0, 1]) if np.isfinite(c_m[0, 1]) else 0.99

    # Per-wavenumber out-of-fold residual std + broadband noise floor + slope-jitter repeatability floor
    emp_std = np.std(oof_res, axis=0, ddof=1) if n_lots > 2 else np.std(oof_res, axis=0)
    med_std = float(np.median(emp_std[valid_mask])) if np.any(valid_mask) else 1e-4
    floor_std = max(med_std * 0.65, 2.5e-4)
    k5 = np.array([0.15, 0.20, 0.30, 0.20, 0.15], dtype=np.float64)
    emp_std_sm = np.convolve(emp_std, k5, mode="same")
    slope_jitter = 0.12 * np.abs(full_model["dmu_raw"]) if include_shift_mode else np.zeros_like(emp_std)
    sigma_loc = np.sqrt(emp_std_sm * emp_std_sm + floor_std * floor_std + slope_jitter * slope_jitter)

    # Out-of-fold Signed-GLRT max Z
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

    # Joint-FPR finite-sample calibration across control tests (T^2, Q, GLRT, Pearson r, dual-domain)
    alpha_each = max(float(alpha_fpr_target) / float(max(n_joint_tests, 4)), 1e-4)
    df_t = max(int(n_eff) - 1, 6)
    t_crit = float(stats.t.ppf(1.0 - alpha_each, df=df_t))
    pred_scale = float(np.sqrt(1.0 + 1.0 / max(float(n_eff), 3.0)))
    z_base = 2.65 if alpha_fpr_target <= 0.02 else 2.20
    z_joint = min(3.60, max(z_base, t_crit * pred_scale))

    # Exact Tracy-Young-Mason (1992) F-distribution predictive floor for Hotelling's T^2
    k_pca = max(int(full_model["P_pca"].shape[0]), 1)
    n_f = max(int(n_eff), k_pca + 5)
    df2_f = max(n_f - k_pca, 5)
    t2_tym_floor = float(
        (k_pca * (n_f * n_f - 1.0)) / (n_f * df2_f)
        * float(stats.f.ppf(1.0 - alpha_each, k_pca, df2_f))
    )

    t2_limit = _robust_trimmed_upper_limit(
        oof_t2, n_eff, z_tail=z_joint, min_floor=max(6.0, t2_tym_floor), fin_scale=1.15
    )
    q_limit = _robust_trimmed_upper_limit(
        oof_q, n_eff, z_tail=z_joint, min_floor=1e-5, fin_scale=1.20
    )
    glrt_std = float(np.std(oof_glrt, ddof=1)) if n_lots > 1 else 0.0
    glrt_limit = float(max(
        float(np.max(oof_glrt)) * (1.0 + 0.75 / np.sqrt(max(float(n_eff), 3.0))),
        float(np.mean(oof_glrt)) + (z_joint + 0.35) * max(glrt_std, 0.35) * pred_scale,
        5.5,
    ))

    # Fisher-z Student-t finite-sample lower prediction bound for Pearson correlation r
    zr = np.arctanh(np.clip(oof_r, -0.99999, 0.99999))
    zr_std = max(float(np.std(zr, ddof=1)) if n_lots > 1 else 0.05, 0.05)
    zr_lo = min(float(np.mean(zr)) - t_crit * pred_scale * zr_std, float(np.min(zr)) - 0.15)
    min_r = float(min(0.995, max(0.80, float(np.tanh(zr_lo)))))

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
    metadata: dict[str, Any] | None = None,
) -> GoldenLotEnvelope:
    """Calibrate a GoldenLotEnvelope from 5-20 OK lot spectra via ExactShift-EMSC-SignedGLRT SPC.

    Upgrades (Tournament 1 Champion — OptC_ExactShift_GLRT + Unsupervised LOCO + Dual-Domain):
      - Exact CubicSpline sub-pixel wavenumber registration (eliminates Taylor curvature ghosting)
      - EMSC [mu, 1, u, u^2] nuisance projection prior to low-rank PCA
      - Unsupervised Ward replicate-cluster detection -> Leave-One-Cluster-Out (LOCO) when clustered,
        seamless LOO fallback when IID
      - Joint-FPR finite-sample Student-t / Fisher-z / Tracy-Young-Mason F predictive control limits
      - Matched IRLS-EMSC calibration stored backward-compatibly in metadata
      - Dual-domain Mid-IR monitoring: Savitzky-Golay 2nd-derivative fingerprint (800-1800 cm^-1)
        for non-aqueous matrices and local optical-window EMSC (950-1500 cm^-1 with H2O wings)
        for water-dominated aqueous matrices
      - Signed multi-scale Gaussian matched-filter GLRT + bipolar shift-dipole veto
      - Slope-jitter variance floor (0.12 cm^-1 * |dmu/dwn|) on steep band flanks
      - Automatic Training-Lot Purity Audit (flags outlier reference lots in metadata)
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

    # Full-sample ExactShift-EMSC-PCA subspace fit
    full_model = _fit_subspace(
        X_mat, wn_grid, valid_mask,
        max_components=max_components,
        include_shift_mode=include_shift_mode,
        include_tilt_mode=include_tilt_mode,
        use_emsc=True,
        exact_shift_reg=include_shift_mode,
    )

    # Unsupervised replicate cluster detection on EMSC-aligned training spectra
    X_al_full = np.vstack([
        _project_residual(X_mat[i], full_model, wn_grid=wn_grid, valid_mask=valid_mask)["x_aligned"]
        for i in range(n_lots)
    ])
    cluster_labels, n_eff, sil_score = _detect_replicate_clusters(X_al_full, valid_mask, silhouette_threshold=0.38)
    use_loco = cluster_labels is not None

    # Build out-of-fold subspaces once (shared across OLS, matched IRLS, and dual-domain calibration)
    sub_models: list[tuple[np.ndarray, np.ndarray, dict[str, Any]]] = []
    if use_loco and cluster_labels is not None:
        for cid in np.unique(cluster_labels):
            mask_tr = cluster_labels != cid
            sm = _fit_subspace(
                X_mat[mask_tr], wn_grid, valid_mask,
                max_components=max_components,
                include_shift_mode=include_shift_mode,
                include_tilt_mode=include_tilt_mode,
                use_emsc=True,
                exact_shift_reg=include_shift_mode,
            )
            sub_models.append((np.where(~mask_tr)[0], mask_tr, sm))
    else:
        for i in range(n_lots):
            mask_tr = np.ones(n_lots, dtype=bool)
            mask_tr[i] = False
            sm = _fit_subspace(
                X_mat[mask_tr], wn_grid, valid_mask,
                max_components=max_components,
                include_shift_mode=include_shift_mode,
                include_tilt_mode=include_tilt_mode,
                use_emsc=True,
                exact_shift_reg=include_shift_mode,
            )
            sub_models.append((np.array([i], dtype=int), mask_tr, sm))

    dual_domain = _calibrate_dual_domain(
        X_mat, sub_models, full_model, wn_grid, valid_mask,
        n_eff=n_eff,
        alpha_fpr_target=alpha_fpr_target,
        max_components=max_components,
    )
    n_joint_tests = 5 if dual_domain is not None else 4

    ols_cal = _calibrate_oof_statistics(
        X_mat, sub_models, full_model, wn_grid, valid_mask,
        n_eff=n_eff,
        alpha_fpr_target=alpha_fpr_target,
        include_shift_mode=include_shift_mode,
        use_irls_emsc=False,
        n_joint_tests=n_joint_tests,
    )
    irls_cal = _calibrate_oof_statistics(
        X_mat, sub_models, full_model, wn_grid, valid_mask,
        n_eff=n_eff,
        alpha_fpr_target=alpha_fpr_target,
        include_shift_mode=include_shift_mode,
        use_irls_emsc=True,
        n_joint_tests=n_joint_tests,
    )

    loo_t2 = [float(v) for v in ols_cal["oof_t2"]]
    loo_q = [float(v) for v in ols_cal["oof_q"]]
    loo_glrt = [float(v) for v in ols_cal["oof_glrt"]]

    # Training-Lot Purity Audit: flag any suspicious outlier lot in training set via robust MAD of OOF-Q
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

    meta_out = dict(metadata or {})
    meta_out["algorithm"] = "OptC_ExactShift_EMSC_SignedGLRT"
    meta_out["cross_validation"] = {
        "mode": "LOCO" if use_loco else "LOO",
        "n_effective_groups": int(n_eff),
        "cluster_silhouette": round(float(sil_score), 4),
    }
    meta_out["irls_calibration"] = {
        "t2_limit": float(irls_cal["t2_limit"]),
        "q_limit": float(irls_cal["q_limit"]),
        "glrt_limit": float(irls_cal["glrt_limit"]),
        "min_pearson_r": float(irls_cal["min_pearson_r"]),
        "sigma_loc": [round(float(v), 7) for v in irls_cal["sigma_loc"]],
    }
    if dual_domain is not None:
        meta_out["dual_domain"] = dual_domain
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
        sigma_loc=ols_cal["sigma_loc"],
        mean_raw_norm=float(np.mean(raw_norms)),
        std_raw_norm=float(np.std(raw_norms, ddof=1)) if n_lots > 1 else 0.0,
        t2_limit=float(ols_cal["t2_limit"]),
        q_limit=float(ols_cal["q_limit"]),
        glrt_limit=float(ols_cal["glrt_limit"]),
        min_pearson_r=float(ols_cal["min_pearson_r"]),
        alpha_fpr_target=alpha_fpr_target,
        loo_t2_values=loo_t2,
        loo_q_values=loo_q,
        loo_glrt_values=loo_glrt,
        supplier_lot_ids=lot_ids,
        metadata=meta_out,
        use_exact_shift_emsc=True,
    )

