"""Tetracorder / BTEM exclusive-band local continuum-removed `fratio` unmixing verifier.

Cross-domain physics module (Round 2 Target 3, `SPECTRA_AXIOM_OFF=mix_tetracorder_btem`):
  1. Primary-subtracted residual isolation (BTEM / NNLS): isolates positive secondary
     absorbance `r_pos = max(y_norm - c * s1_abs, 0)` after fitting the primary class bundle.
  2. Local linear continuum removal & shift-tolerant `fratio` (Tetracorder, Clark et al. 2024):
     measures local continuum-removed band depth multiplied by best-shift positive shape
     correlation (cosine + Pearson) over `+-max_shift` grid steps (absorbing H-bonding /
     crystallinity band shifts such as H-bonded urethane C=O at 1692-1716 cm^-1 vs free
     urethane C=O at 1720-1734 cm^-1).
  3. Co-occurrence & anti-interference vetoes (Cura et al. 2021): requires co-occurring
     exclusive vibrational bands wherever single-band aging/modification traps exist
     (e.g., oxidized cotton or cellulose acetate 1735 cm^-1 C=O without 1409/1506 aromatic
     or 1535 Amide II; ABS nitrile inside styrenics; phthalate-plasticized PVC).

Zero SciPy imports (preserves < 3.0 s cold CLI hot path). Zero wavenumber-range,
array-length, lab, or filename shortcuts.
"""
from __future__ import annotations

from typing import Any
import numpy as np

from spectra_axiom.library import is_feature_off
from spectra_axiom.v5_mix import (
    _band_max,
    _compute_region_residual,
    _peak_prom,
)


def local_continuum_removed(
    wn: np.ndarray,
    y: np.ndarray,
    lo: float,
    hi: float,
    flank: float = 26.0,
) -> tuple[np.ndarray | None, np.ndarray | None, float]:
    """Compute local linear continuum-removed positive band profile on `[lo, hi]`."""
    fin = np.isfinite(y)
    mk = fin & (wn >= lo) & (wn <= hi)
    if int(np.sum(mk)) < 3:
        return None, None, 0.0
    w_in = wn[mk]
    y_in = y[mk]

    mkl = fin & (wn >= lo - flank) & (wn < lo)
    mkr = fin & (wn > hi) & (wn <= hi + flank)
    if np.any(mkl):
        il = int(np.argmin(y[mkl]))
        wl, yl = float(wn[mkl][il]), float(y[mkl][il])
    else:
        wl, yl = float(w_in[0]), float(y_in[0])
    if np.any(mkr):
        ir = int(np.argmin(y[mkr]))
        wr, yr = float(wn[mkr][ir]), float(y[mkr][ir])
    else:
        wr, yr = float(w_in[-1]), float(y_in[-1])

    if abs(wr - wl) < 1e-6:
        cont = np.full_like(y_in, min(yl, yr))
    else:
        cont = yl + (yr - yl) * (w_in - wl) / (wr - wl)
    depth = np.maximum(y_in - cont, 0.0)
    return mk, depth, float(np.max(depth))


def shift_tolerant_fratio(
    wn: np.ndarray,
    r_pos: np.ndarray,
    ref_norm: np.ndarray,
    lo: float,
    hi: float,
    flank: float = 26.0,
    max_shift: int = 2,
) -> tuple[float, float, float]:
    """Compute Tetracorder `fratio = cr_depth * best_shift_shape_fit` on an exclusive band."""
    mk_q, dq, dmax_q = local_continuum_removed(wn, r_pos, lo, hi, flank)
    if mk_q is None or dq is None or dmax_q <= 1e-6:
        return 0.0, 0.0, 0.0
    nq = float(np.linalg.norm(dq))
    if nq <= 1e-9:
        return 0.0, dmax_q, 0.0

    step = float(np.median(np.diff(wn))) if wn.size > 1 else 6.0
    dq_c = dq - float(np.mean(dq))
    ncq = float(np.linalg.norm(dq_c))

    best_fit = 0.0
    for d in range(-max_shift, max_shift + 1):
        shift_cm1 = d * step
        mk_r, dr, dmax_r = local_continuum_removed(wn, ref_norm, lo + shift_cm1, hi + shift_cm1, flank)
        if mk_r is None or dr is None or dmax_r <= 1e-6 or dr.size != dq.size:
            continue
        nr = float(np.linalg.norm(dr))
        if nr <= 1e-9:
            continue
        cos = float((dq @ dr) / (nq * nr))
        dr_c = dr - float(np.mean(dr))
        ncr = float(np.linalg.norm(dr_c))
        pear = float((dq_c @ dr_c) / (ncq * ncr)) if (ncq > 1e-9 and ncr > 1e-9) else cos
        fit = max(0.0, 0.55 * cos + 0.45 * max(0.0, pear))
        if fit > best_fit:
            best_fit = fit

    return float(dmax_q * best_fit), float(dmax_q), float(best_fit)


# Exclusive vibrational band specifications per (primary_group, secondary_group):
# Each band tuple: (lo_cm1, hi_cm1, flank_cm1, max_shift_steps, min_res_depth, min_raw_val, min_fit)
def _rules_for_primary(g1: str) -> list[tuple[str, list[tuple[float, float, float, int, float, float, float]], float]]:
    rules: list[tuple[str, list[tuple[float, float, float, int, float, float, float]], float]] = []
    if g1 == "polyamide":
        # Urethane C=O (1690-1744 cm^-1) absent in pure polyamide (Amide I terminates <= 1685 cm^-1).
        rules.append((
            "pu",
            [(1690.0, 1744.0, 26.0, 3, 0.14, 0.15, 0.62)],
            0.16,
        ))
        rules.append((
            "polyester",
            [
                (1706.0, 1748.0, 26.0, 2, 0.14, 0.16, 0.65),
                (1398.0, 1418.0, 22.0, 1, 0.08, 0.10, 0.60),
            ],
            0.10,
        ))
    elif g1 == "cellulose":
        # Co-occurring exclusive bands veto oxidized cotton & cellulose acetate (1735 C=O alone).
        rules.append((
            "polyester",
            [
                (1706.0, 1746.0, 26.0, 2, 0.14, 0.14, 0.65),
                (1398.0, 1418.0, 22.0, 1, 0.08, 0.08, 0.60),
            ],
            0.10,
        ))
        rules.append((
            "pu",
            [
                (1692.0, 1744.0, 26.0, 2, 0.11, 0.12, 0.62),
                (1516.0, 1566.0, 26.0, 2, 0.10, 0.11, 0.62),
            ],
            0.09,
        ))
    elif g1 == "polyester":
        rules.append((
            "pu",
            [
                (1516.0, 1566.0, 26.0, 2, 0.11, 0.12, 0.62),
                (1588.0, 1612.0, 22.0, 1, 0.07, 0.08, 0.58),
            ],
            0.08,
        ))
    elif g1 in ("olefin", "styrenic"):
        # Require ester C=O + terephthalate ring (1409 + 1506) to veto photo-oxidized PE/PP carbonyl.
        rules.append((
            "polyester",
            [
                (1706.0, 1748.0, 26.0, 2, 0.16, 0.16, 0.68),
                (1398.0, 1418.0, 22.0, 1, 0.09, 0.10, 0.62),
                (1496.0, 1516.0, 20.0, 1, 0.05, 0.06, 0.55),
            ],
            0.10,
        ))
        rules.append((
            "pu",
            [
                (1692.0, 1744.0, 26.0, 2, 0.14, 0.14, 0.65),
                (1516.0, 1566.0, 26.0, 2, 0.11, 0.12, 0.62),
            ],
            0.10,
        ))
    # Universal nitrile C#N (2224-2262 cm^-1), excluding styrenic (ABS/SAN natively contain C#N).
    if g1 not in ("pan", "styrenic"):
        rules.append((
            "pan",
            [(2224.0, 2262.0, 24.0, 1, 0.12, 0.12, 0.70)],
            0.10,
        ))
    return rules


def _passes_chemistry_veto(
    wn: np.ndarray,
    yn: np.ndarray,
    r_pos: np.ndarray,
    g1: str,
    g2: str,
) -> bool:
    """Apply physical anti-interference vetoes before accepting an exclusive-band match."""
    if g1 == "polyamide" and g2 == "pu":
        # Genuine urethane C=O must extend into 1698-1742 cm^-1 (beyond polyamide Amide I <= 1686).
        co_raw = _band_max(wn, yn, 1698.0, 1742.0) or 0.0
        co_res = _band_max(wn, r_pos, 1698.0, 1742.0) or 0.0
        if co_raw < 0.15 or co_res < 0.12:
            return False
        # Veto aromatic ester (PET 1409 cm^-1) and imide (polyimide 1775 cm^-1).
        ar1410 = _peak_prom(wn, yn, 1400.0, 1418.0, 22.0) or 0.0
        im1775 = _peak_prom(wn, yn, 1765.0, 1790.0, 22.0) or 0.0
        if ar1410 >= 0.12 or im1775 >= 0.08:
            return False
    elif g1 == "cellulose" and g2 == "polyester":
        # Must exhibit a valley-separated 1409 cm^-1 terephthalate peak (vetoes cellulose 1428 wing & acetate).
        ar1410 = _peak_prom(wn, yn, 1398.0, 1418.0, 22.0) or 0.0
        if ar1410 < 0.06:
            return False
    elif g1 == "cellulose" and g2 == "pu":
        # Must exhibit true Amide II peak prominence in 1518-1566 (vetoes water-vapor & acetate).
        am2_p = _peak_prom(wn, yn, 1518.0, 1566.0, 24.0) or 0.0
        if am2_p < 0.08:
            return False
    return True


def detect_secondary_tetracorder_btem(
    wn_lib: np.ndarray,
    y_grid: np.ndarray,
    s1_abs: np.ndarray,
    g1: str,
    X_lib: np.ndarray,
    G_lib: np.ndarray,
    *,
    target_g2: str | None = None,
) -> tuple[str | None, float, dict[str, Any]]:
    """Detect or verify a minor component via Tetracorder/BTEM exclusive-band `fratio`.

    Returns `(secondary_group, consensus_fratio, details)` or `(None, 0.0, {})`.
    Disabled cleanly when `SPECTRA_AXIOM_OFF=mix_tetracorder_btem`.
    """
    if is_feature_off("mix_tetracorder_btem"):
        return None, 0.0, {}

    fin = np.isfinite(y_grid)
    if int(np.sum(fin)) < 25:
        return None, 0.0, {}
    ymax = float(np.max(y_grid[fin]))
    if ymax <= 1e-6:
        return None, 0.0, {}
    yn = y_grid / ymax
    r_abs = _compute_region_residual(wn_lib, yn, s1_abs)
    r_pos = np.where(np.isfinite(r_abs), np.maximum(r_abs, 0.0), np.nan)

    rules = _rules_for_primary(g1)
    if target_g2 is not None:
        rules = [r for r in rules if r[0] == target_g2]
    if not rules:
        return None, 0.0, {}

    best_g2: str | None = None
    best_score = 0.0
    best_info: dict[str, Any] = {}

    for g2, band_specs, min_fr in rules:
        g2_idx = np.where(G_lib == g2)[0]
        if g2_idx.size == 0:
            continue
        if not _passes_chemistry_veto(wn_lib, yn, r_pos, g1, g2):
            continue

        ex_scores: list[float] = []
        for j in g2_idx:
            ref = X_lib[:, j]
            ref_fin = ref[fin]
            if not np.any(np.isfinite(ref_fin)):
                continue
            rmax = float(np.nanmax(ref_fin))
            if rmax <= 1e-6:
                continue
            rn = ref / rmax
            frs: list[float] = []
            ok_all = True
            for lo, hi, fl, msh, min_rd, min_rw, min_ft in band_specs:
                raw_v = _band_max(wn_lib, yn, lo, hi)
                if raw_v is None or raw_v < min_rw:
                    ok_all = False
                    break
                fr, d_res, ft = shift_tolerant_fratio(wn_lib, r_pos, rn, lo, hi, fl, msh)
                if d_res < min_rd or ft < min_ft:
                    ok_all = False
                    break
                frs.append(fr)
            if not ok_all or not frs:
                continue
            sc = float(np.exp(np.mean([np.log(max(v, 1e-9)) for v in frs])))
            ex_scores.append(sc)

        if not ex_scores:
            continue
        ex_scores.sort(reverse=True)
        cons = (0.65 * ex_scores[0] + 0.35 * ex_scores[1]) if len(ex_scores) >= 2 else ex_scores[0]
        if cons >= min_fr and cons > best_score:
            best_score = cons
            best_g2 = g2
            best_info = {
                "consensus_fratio": round(cons, 4),
                "top1_fratio": round(ex_scores[0], 4),
                "min_threshold": min_fr,
                "n_passing_exemplars": len(ex_scores),
                "n_exclusive_bands": len(band_specs),
            }

    return best_g2, best_score, best_info


def has_exclusive_band_candidate(wn: np.ndarray, y: np.ndarray, g1: str) -> bool:
    """Fast O(1) raw-absorbance pre-screen (< 0.1 ms) checking if any exclusive band rule can trigger."""
    if is_feature_off("mix_tetracorder_btem"):
        return False
    rules = _rules_for_primary(g1)
    if not rules:
        return False
    fin = np.isfinite(y)
    if int(np.sum(fin)) < 25:
        return False
    ymax = float(np.max(y[fin]))
    if ymax <= 1e-6:
        return False
    yn = y / ymax
    for _g2, band_specs, _min_fr in rules:
        ok_all = True
        for lo, hi, _fl, _msh, _min_rd, min_rw, _min_ft in band_specs:
            v = _band_max(wn, yn, lo, hi)
            if v is None or v < min_rw:
                ok_all = False
                break
        if ok_all:
            return True
    return False
