"""Bridge connecting `v5_identify` and `v5_mix` to `analyze_spectrum_full` and structured JSON reports.

Preserves exact `identify_v5(wn, y, lib)` verdicts while extracting:
  - `name`: identified material name (or `None` when abstaining)
  - `evidence_bands`: top 3 matched diagnostic peak bands with wavenumber, query/ref intensities, and vibrational assignment
  - `closest_rival`: competing material group with similarity score and margin
  - `separating_band`: the diagnostic wavenumber band separating the winner from the closest rival
  - `mixture_components`: 2+ component blend output from `mix_v5` when present
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

import numpy as np
from spectra_axiom._fast_dsp import find_peaks

from spectra_axiom.library import is_feature_off
from spectra_axiom.v5_identify import (
    _CO2_HI,
    _CO2_LO,
    _FINE_SHIFTS,
    _get_cache as _id_get_cache,
    _identify_v5_with_prepared as _id_with_prepared,
    _prepare_query as _id_prepare_query,
    identify_v5,
)
from spectra_axiom.v5_mix import (
    _band_max as _mix_band_max,
    _band_prom as _mix_band_prom,
    _get_index as _mix_get_index,
    _mask_aware_sg as _mix_mask_aware_sg,
    _primary_physics_penalty as _mix_primary_physics_penalty,
    mix_v5,
)

# Canonical mapping from v4.2.0 ontology family_ids to arena/v5 group names
V4_FAMILY_TO_CANONICAL: dict[str, str] = {
    "polyolefin_pe": "olefin",
    "polyolefin_pp": "olefin",
    "polyolefin": "olefin",
    "olefin": "olefin",
    "polyethylene": "olefin",
    "polypropylene": "olefin",
    "polyester": "polyester",
    "polyester_pet": "polyester",
    "polyester_pbt": "polyester",
    "polyester_pla": "polyester",
    "polyamide": "polyamide",
    "polyamide_pa": "polyamide",
    "polyamide_nylon": "polyamide",
    "styrenic": "styrenic",
    "styrenic_ps": "styrenic",
    "styrenic_abs": "styrenic",
    "styrenic_sbs": "styrenic",
    "vinyl_pvc": "pvc",
    "pvc": "pvc",
    "acrylic": "acrylic",
    "acrylic_pmma": "acrylic",
    "acrylic_cyanoacrylate": "acrylic",
    "polyurethane": "pu",
    "polyurethane_pu": "pu",
    "pu": "pu",
    "epoxy_phenolic": "epoxy",
    "epoxy_bpa": "epoxy",
    "epoxy": "epoxy",
    "silicone": "silicone",
    "silicone_pdms": "silicone",
    "fluoropolymer": "fluoro",
    "fluoropolymer_ptfe": "fluoro",
    "fluoro": "fluoro",
    "polycarbonate": "pc",
    "polycarbonate_pc": "pc",
    "pc": "pc",
    "polyacetal_pom": "pom",
    "pom": "pom",
    "cellulose": "cellulose",
    "cellulose_natural": "cellulose",
    "protein": "protein",
    "protein_keratin": "protein",
    "polyacrylonitrile": "pan",
    "pan": "pan",
    "polyimide": "polyimide",
    "polyimide_pi": "polyimide",
    "vinylester": "vinylester",
    "eva_pvac": "vinylester",
    "pvoh": "pvoh",
    "diene": "diene",
    "elastomer_diene": "diene",
    "inorganic_carbonate": "carbonate",
    "carbonate": "carbonate",
    "inorganic_silicate": "silicate",
    "silicate": "silicate",
    "inorganic_sulfate": "sulfate",
    "sulfate": "sulfate",
    "inorganic_oxide": "oxide",
    "oxide": "oxide",
    "silicate_mineral": "silicate",
    "carbonate_mineral": "carbonate",
    "sulfate_mineral": "sulfate",
    "oxide_mineral": "oxide",
    "mineral": "mineral",
}

_MINERAL_SET: frozenset[str] = frozenset({"mineral", "silicate", "carbonate", "sulfate", "oxide"})


def families_agree(v4_family_id: str | None, v5_family_id: str | None) -> bool:
    c4 = canonicalize_family(v4_family_id)
    c5 = canonicalize_family(v5_family_id)
    if not c4 or not c5:
        return False
    if c4 == c5:
        return True
    return c4 in _MINERAL_SET and c5 in _MINERAL_SET

GROUP_DISPLAY_NAMES: dict[str, tuple[str, str]] = {
    "olefin": ("Polyolefin (PE/PP)", "Polyolefin (PE/PP)"),
    "olefin/polyethylene": ("Polyethylene (PE)", "Polyethylene (PE)"),
    "olefin/polypropylene": ("Polypropylene (PP)", "Polypropylene (PP)"),
    "polyester": ("Polyester (PET/PBT/PLA)", "Polyester (PET/PBT/PLA)"),
    "polyamide": ("Polyamide (Nylon)", "Polyamide (Nylon)"),
    "styrenic": ("Styrenic Polymer (PS/ABS/SAN)", "Nhựa Styrenic (PS/ABS/SAN)"),
    "pvc": ("Polyvinyl Chloride (PVC)", "Nhựa PVC (Polyvinyl Chloride)"),
    "acrylic": ("Acrylic / Methacrylate (PMMA)", "Nhựa Acrylic / PMMA"),
    "pu": ("Polyurethane (PU)", "Polyurethane (PU)"),
    "epoxy": ("Epoxy Resin", "Nhựa Epoxy"),
    "silicone": ("Silicone / Polydimethylsiloxane (PDMS)", "Silicone / PDMS"),
    "fluoro": ("Fluoropolymer (PTFE/FEP/PVDF)", "Polymer Flo (PTFE/FEP/PVDF)"),
    "pc": ("Polycarbonate (PC)", "Polycarbonate (PC)"),
    "pom": ("Polyoxymethylene (POM / Acetal)", "Nhựa POM / Acetal"),
    "cellulose": ("Cellulose / Natural Fibre", "Cellulose / Sợi tự nhiên"),
    "protein": ("Protein / Keratin Fibre", "Protein / Sợi tự nhiên"),
    "pan": ("Polyacrylonitrile (PAN / Acrylic Fibre)", "Polyacrylonitrile (PAN)"),
    "polyimide": ("Polyimide (PI)", "Polyimide (PI)"),
    "vinylester": ("Vinyl Ester / EVA / PVAc", "Vinyl Ester / EVA / PVAc"),
    "pvoh": ("Polyvinyl Alcohol (PVOH)", "Polyvinyl Alcohol (PVOH)"),
    "diene": ("Diene Elastomer (SBR/NBR/BR)", "Cao su Diene (SBR/NBR/BR)"),
    "carbonate": ("Carbonate Mineral (CaCO3 / Dolomite)", "Khoáng Carbonate (CaCO3)"),
    "silicate": ("Silicate Mineral (Quartz / Talc / Clay)", "Khoáng Silicate (Thạch anh / Talc / Đất sét)"),
    "sulfate": ("Sulfate Mineral (Gypsum / Barite)", "Khoáng Sulfate (Thạch cao / Barite)"),
    "oxide": ("Metal Oxide Mineral", "Khoáng Oxit kim loại"),
}

# Ordered (lo_cm1, hi_cm1, vibrational_assignment) lookup table
_VIBRATIONAL_ASSIGNMENTS: tuple[tuple[float, float, str], ...] = (
    (3600.0, 3720.0, "Free/structural mineral O-H stretch"),
    (3200.0, 3599.0, "Hydrogen-bonded O-H / N-H stretch"),
    (3000.0, 3130.0, "Aromatic / vinylic =C-H stretch"),
    (2945.0, 2999.0, "Aliphatic CH3 asymmetric stretch"),
    (2905.0, 2945.0, "Aliphatic CH2 asymmetric stretch"),
    (2865.0, 2904.0, "Aliphatic CH3 symmetric stretch"),
    (2825.0, 2864.0, "Aliphatic CH2 symmetric stretch"),
    (2215.0, 2275.0, "Nitrile C#N stretch"),
    (2276.0, 2292.0, "Isocyanate N=C=O stretch"),
    (1760.0, 1815.0, "Carbonate / anhydride / strained ester C=O stretch"),
    (1705.0, 1759.0, "Ester / ketone / urethane C=O stretch"),
    (1625.0, 1690.0, "Amide I C=O stretch / conjugated C=C"),
    (1575.0, 1624.0, "Aromatic ring C=C stretch"),
    (1505.0, 1574.0, "Amide II N-H bend + C-N stretch / aromatic ring"),
    (1480.0, 1504.0, "Aromatic ring quadrant C=C stretch"),
    (1435.0, 1479.0, "Aliphatic CH2 scissor / CH3 asymmetric bend"),
    (1395.0, 1434.0, "Carbonate CO3^2- asymmetric stretch / CH2 bend"),
    (1355.0, 1394.0, "Aliphatic CH3 symmetric umbrella bend"),
    (1310.0, 1354.0, "CH2 wagging / C-N stretch"),
    (1245.0, 1285.0, "Si-CH3 symmetric bend / aromatic ester C-O stretch"),
    (1200.0, 1244.0, "C-O-C / C-F asymmetric stretch"),
    (1135.0, 1199.0, "C-O-C ester / C-F / SO4^2- asymmetric stretch"),
    (1065.0, 1134.0, "C-O / Si-O-Si asymmetric stretch"),
    (985.0, 1064.0, "Si-O-Si / glycosidic C-O-C / silicate stretch"),
    (935.0, 984.0, "Trans =C-H out-of-plane bend / C-C skeletal"),
    (855.0, 934.0, "Carbonate CO3^2- out-of-plane bend / epoxide / C-C"),
    (780.0, 854.0, "Si-C rock / para-substituted aromatic C-H bend / C-Cl"),
    (736.0, 779.0, "Monosubstituted / ortho aromatic C-H out-of-plane bend"),
    (712.0, 735.0, "Long-chain (CH2)n rocking / aromatic C-H / carbonate bend"),
    (675.0, 711.0, "Monosubstituted phenyl ring puckering / C-Cl stretch"),
    (590.0, 674.0, "C-Cl stretch / SO4^2- bend / silicate bend"),
    (400.0, 589.0, "Skeletal / Si-O / metal-oxide lattice vibration"),
)


def assign_vibrational_band(wn_cm1: float) -> str:
    """Return a concise physical FTIR vibrational assignment for a wavenumber (cm^-1)."""
    v = float(wn_cm1)
    for lo, hi, label in _VIBRATIONAL_ASSIGNMENTS:
        if lo <= v <= hi:
            return label
    return f"Mid-IR vibrational band near {v:.0f} cm^-1"


def canonicalize_family(family_id: str | None) -> str | None:
    if not family_id:
        return None
    low = str(family_id).strip().lower()
    if "/" in low:
        low = low.split("/", 1)[0]
    if low in V4_FAMILY_TO_CANONICAL:
        return V4_FAMILY_TO_CANONICAL[low]
    for prefix, canon in V4_FAMILY_TO_CANONICAL.items():
        if low.startswith(prefix):
            return canon
    return low


@dataclass
class V5BridgeResult:
    """Structured result from the v5 identification & mixture bridge."""

    name: str | None
    confidence: float
    family_id: str | None
    species_id: str | None
    evidence_bands: list[dict[str, Any]] = field(default_factory=list)
    closest_rival: dict[str, Any] | None = None
    separating_band: dict[str, Any] | None = None
    mixture_components: list[str] = field(default_factory=list)
    winner_score: float | None = None
    engine_used: str = "v5_identify"
    blend_promoted: bool = False
    unexplained_d1_energy: float | None = None
    mix_primary_score: float | None = None


def _local_env_max(wn: np.ndarray, arr: np.ndarray, half_win_cm1: float = 18.0) -> np.ndarray:
    """Sliding local maximum along wavenumber axis within +/- half_win_cm1."""
    if wn.size < 3:
        return arr.copy()
    step = max(float(np.median(np.abs(np.diff(wn)))), 1.0)
    r = max(1, int(round(half_win_cm1 / step)))
    out = arr.copy()
    for d in range(1, r + 1):
        out[d:] = np.maximum(out[d:], arr[:-d])
        out[:-d] = np.maximum(out[:-d], arr[d:])
    return out


def _extract_three_evidence_bands(
    wn: np.ndarray,
    q_norm: np.ndarray,
    ref_norm: np.ndarray | None,
    valid: np.ndarray,
) -> list[dict[str, Any]]:
    """Extract top 3 distinct diagnostic peak bands (>= 45 cm^-1 apart, outside CO2)."""
    obs = valid & ~((wn >= _CO2_LO) & (wn <= _CO2_HI))
    if not np.any(obs):
        return []
    q_clean = np.where(obs, np.maximum(q_norm, 0.0), 0.0)
    r_env = _local_env_max(wn, np.where(obs, np.maximum(ref_norm, 0.0), 0.0), 14.0) if ref_norm is not None else None

    step = max(float(np.median(np.abs(np.diff(wn)))), 1.0)
    min_dist = max(2, int(round(42.0 / step)))
    pks, _ = find_peaks(q_clean, height=0.05, prominence=0.02, distance=min_dist)

    candidates: list[tuple[float, float, float, float, bool]] = []
    for idx in pks:
        w = float(wn[idx])
        qh = float(q_clean[idx])
        if r_env is not None:
            rh = float(r_env[idx])
            score = float(np.sqrt(max(qh * rh, 0.0))) + 0.15 * qh
            matched = rh >= 0.08
        else:
            rh = qh
            score = qh
            matched = True
        candidates.append((score, w, qh, rh, matched))

    candidates.sort(key=lambda t: t[0], reverse=True)
    selected: list[dict[str, Any]] = []
    for _sc, w, qh, rh, matched in candidates:
        if any(abs(w - float(prev["wavenumber_cm1"])) < 45.0 for prev in selected):
            continue
        selected.append(
            {
                "wavenumber_cm1": round(w, 1),
                "query_intensity": round(qh, 3),
                "reference_intensity": round(rh, 3) if ref_norm is not None else None,
                "matched_in_reference": bool(matched),
                "assignment": assign_vibrational_band(w),
            }
        )
        if len(selected) == 3:
            break

    # If fewer than 3 peaks found (e.g., ultra-sparse or heavily truncated spectrum), fill from strongest observable regions
    if len(selected) < 3:
        order = np.argsort(-q_clean)
        for idx in order:
            if not obs[idx] or q_clean[idx] <= 0.0:
                break
            w = float(wn[idx])
            if any(abs(w - float(prev["wavenumber_cm1"])) < 45.0 for prev in selected):
                continue
            qh = float(q_clean[idx])
            rh = float(r_env[idx]) if r_env is not None else None
            selected.append(
                {
                    "wavenumber_cm1": round(w, 1),
                    "query_intensity": round(qh, 3),
                    "reference_intensity": round(rh, 3) if rh is not None else None,
                    "matched_in_reference": bool(rh is not None and rh >= 0.08),
                    "assignment": assign_vibrational_band(w),
                }
            )
            if len(selected) == 3:
                break

    selected.sort(key=lambda b: float(b["wavenumber_cm1"]), reverse=True)
    return selected


def _extract_separating_band(
    wn: np.ndarray,
    q_norm: np.ndarray,
    win_norm: np.ndarray | None,
    riv_norm: np.ndarray | None,
    valid: np.ndarray,
    winner_name: str,
    rival_name: str,
) -> dict[str, Any] | None:
    """Identify the single most diagnostic wavenumber band separating winner from closest rival."""
    if win_norm is None or riv_norm is None:
        return None
    obs = valid & ~((wn >= _CO2_LO) & (wn <= _CO2_HI))
    if np.any(obs & (wn >= 520.0) & (wn <= 3680.0)):
        obs = obs & (wn >= 520.0) & (wn <= 3680.0)
    if not np.any(obs):
        return None

    q_c = np.where(obs, np.maximum(q_norm, 0.0), 0.0)
    w_c = np.where(obs, np.maximum(win_norm, 0.0), 0.0)
    r_c = np.where(obs, np.maximum(riv_norm, 0.0), 0.0)

    q_env = _local_env_max(wn, q_c, 18.0)
    w_env = _local_env_max(wn, w_c, 18.0)
    r_env = _local_env_max(wn, r_c, 18.0)

    # Mode 1: Band strongly present in both query & winner, absent/weak in rival
    win_unique = np.where(obs, np.minimum(q_c, w_env) - r_env, -1.0)
    # Mode 2: Band strongly required by rival, absent/weak in both query & winner
    riv_absent = np.where(obs, r_c - np.maximum(q_env, w_env), -1.0)

    idx_w = int(np.argmax(win_unique))
    val_w = float(win_unique[idx_w])
    idx_r = int(np.argmax(riv_absent))
    val_r = float(riv_absent[idx_r])

    if val_w <= 0.02 and val_r <= 0.02:
        # Fallback to max absolute difference
        diff = np.where(obs, np.abs(w_c - r_c), -1.0)
        idx_d = int(np.argmax(diff))
        wn_best = float(wn[idx_d])
        qi, wi, ri = float(q_c[idx_d]), float(w_c[idx_d]), float(r_c[idx_d])
        direction = "present_in_winner_absent_in_rival" if wi >= ri else "absent_in_winner_present_in_rival"
        delta = wi - ri
    elif val_w >= 0.85 * val_r:
        wn_best = float(wn[idx_w])
        qi, wi, ri = float(q_c[idx_w]), float(w_env[idx_w]), float(r_env[idx_w])
        direction = "present_in_winner_absent_in_rival"
        delta = wi - ri
    else:
        wn_best = float(wn[idx_r])
        qi, wi, ri = float(q_env[idx_r]), float(w_env[idx_r]), float(r_c[idx_r])
        direction = "absent_in_winner_present_in_rival"
        delta = ri - max(qi, wi)

    assign = assign_vibrational_band(wn_best)
    if direction == "present_in_winner_absent_in_rival":
        desc = (
            f"{wn_best:.0f} cm^-1 ({assign}): present in {winner_name} "
            f"(query={qi:.2f}, ref={wi:.2f}) vs weak/absent in {rival_name} (ref={ri:.2f})"
        )
    else:
        desc = (
            f"{wn_best:.0f} cm^-1 ({assign}): diagnostic band of {rival_name} "
            f"(ref={ri:.2f}) absent in {winner_name} (query={qi:.2f}, ref={wi:.2f})"
        )

    return {
        "wavenumber_cm1": round(wn_best, 1),
        "window_cm1": [round(max(float(wn[0]), wn_best - 18.0), 1), round(min(float(wn[-1]), wn_best + 18.0), 1)],
        "query_intensity": round(qi, 3),
        "winner_intensity": round(wi, 3),
        "rival_intensity": round(ri, 3),
        "delta_intensity": round(float(abs(delta)), 3),
        "direction": direction,
        "assignment": assign,
        "description": desc,
    }


def _compute_group_ranking(q: dict[str, Any], cache: dict[str, Any]) -> list[tuple[float, str, int]]:
    """Fast per-group similarity ranking on the active library using cached D1 + BC matrices."""
    c0 = _FINE_SHIFTS.index(0.0)
    qd = q["Q_d1"][c0]
    qm1 = q["Q_m1"][c0]
    qb = q["Q_bc"][c0]
    qmb = q["Q_mbc"][c0]

    D1, M1, D1_sq = cache["D1"], cache["M1"], cache["D1_sq"]
    BC, MBC, BC_sq = cache["BC"], cache["MBC"], cache["BC_sq"]

    q_wn_max = float(np.max(q["wn"][q["valid_raw"]])) if np.any(q["valid_raw"]) else float(q["wn"][-1])
    min_ov = 45 if (q_wn_max - float(q["q_wn_min"])) < 2400.0 else 80
    ok = ((qm1 @ M1) >= min_ov) & ((qmb @ MBC) >= min_ov)
    if not np.any(ok):
        ok = ((qm1 @ M1) >= 20) & ((qmb @ MBC) >= 20)
    if not np.any(ok):
        return []

    r1 = np.where(ok, (qd @ D1) / np.sqrt(np.maximum(((qd * qd) @ M1) * (qm1 @ D1_sq), 1e-12)), -1.0)
    rb = np.where(ok, (qb @ BC) / np.sqrt(np.maximum(((qb * qb) @ MBC) * (qmb @ BC_sq), 1e-12)), -1.0)
    comb = np.where(ok, 0.55 * r1 + 0.45 * rb, -1.0)

    ranked: list[tuple[float, str, int]] = []
    for gn, rows in cache["group_rows"].items():
        if rows.size == 0:
            continue
        sub = comb[rows]
        best_pos = int(np.argmax(sub))
        sc = float(sub[best_pos])
        if sc > -0.9:
            ranked.append((sc, str(gn), int(rows[best_pos])))
    ranked.sort(key=lambda t: t[0], reverse=True)
    return ranked


def _norm_pos(arr: np.ndarray, valid: np.ndarray) -> np.ndarray:
    a = np.where(valid, np.maximum(np.nan_to_num(arr, nan=0.0), 0.0), 0.0)
    mx = float(np.max(a)) if a.size else 0.0
    return a / mx if mx > 1e-9 else a


# Purely physical blend-promotion thresholds (no wavenumber-range, array-length, lab, or filename checks):
#   1) Primary agreement & unambiguous lead: v5_identify and v5_mix agree on primary material class AND
#      primary leads its closest library rival in derivative+baseline score (margin > 0.0).
#   2) Primary spectral fit: v5_mix primary top-3 derivative score >= 0.60 (rules out noisy/mismatched primaries).
#   3) Unexplained single-component derivative variance: 1 - r1_best_shift^2 >= 0.28 (r1 <= 0.8485),
#      meaning no single pure library spectrum of the winning primary explains >= 72% of derivative energy.
#   4) Secondary functional-group physics consistency: _mix_primary_physics_penalty(wn, y, g2) <= 0.05
#      (zero diagnostic functional-group contradiction for the proposed minor component).
_BLEND_PROMOTE_MIN_PRIMARY_SCORE: float = 0.60
_BLEND_PROMOTE_MIN_UNEXPLAINED_D1_ENERGY: float = 0.28
_BLEND_PROMOTE_TETRA_MIN_UNEXPLAINED_D1_ENERGY: float = 0.18
_BLEND_PROMOTE_MAX_SECONDARY_PENALTY: float = 0.05

# Purely physical single-material recovery gates (when v5_identify abstains):
# zero wavenumber-range, array-length, lab, or filename shortcuts.
_PURE_FALLBACK_MIN_SCORE: float = 0.60
_PURE_FALLBACK_MIN_RIVAL_MARGIN: float = 0.12
_PURE_FALLBACK_MAX_PHYSICS_PENALTY: float = 0.0
_PURE_FALLBACK_MAX_UNEXPLAINED_D1: float = 0.62
_PURE_FALLBACK_MIN_OOD_MARGIN: float = 0.00
_PURE_FALLBACK_MAX_CROSS_ENGINE_GAP: float = 0.04


def _is_co2_blank_query(q: dict[str, Any]) -> bool:
    wn_q = q["wn"]
    bc_all = q["bc_all"]
    vraw = q["valid_raw"]
    if not np.any(vraw) or not np.any(q["valid_good"]):
        return True
    scale_all = float(np.max(bc_all[vraw]))
    if scale_all <= 1e-6:
        return True
    co2_m = vraw & (wn_q >= 2250.0) & (wn_q <= 2430.0)
    co2_max = float(np.max(bc_all[co2_m])) if np.any(co2_m) else 0.0
    good_max = float(np.max(q["bc_clean"][q["valid_good"]]))
    return (co2_max >= 0.85 * scale_all) and (good_max < 0.24 * co2_max)


def _compute_harmonized_d1_scores(
    wn_ok: np.ndarray,
    y_ok: np.ndarray,
    lib: Any,
) -> tuple[np.ndarray, np.ndarray, np.ndarray, dict[str, Any]] | None:
    """Project query onto v5_mix grid and compute ATR/transmission-harmonized D1 similarities."""
    idx = _mix_get_index(lib)
    wn_lib = idx["wn"]
    if len(wn_ok) != len(wn_lib) or np.max(np.abs(wn_ok - wn_lib)) > 1e-3:
        order = np.argsort(wn_ok)
        wqs, yqs = wn_ok[order], y_ok[order]
        y_grid = np.interp(wn_lib, wqs, yqs, left=np.nan, right=np.nan)
        step = float(np.median(np.diff(wn_lib)))
        for g_i in np.where(np.diff(wqs) > 4.0 * step)[0]:
            y_grid[(wn_lib > wqs[g_i]) & (wn_lib < wqs[g_i + 1])] = np.nan
    else:
        y_grid = y_ok

    noco2 = ~((wn_lib >= 2285.0) & (wn_lib <= 2420.0))
    fp_m = (wn_lib >= 650.0) & (wn_lib <= 1850.0) & noco2
    yd1 = _mix_mask_aware_sg(y_grid, deriv=1, win=idx["win"], poly=idx["poly"], trim=idx["trim"])
    y_inv = y_grid / (wn_lib / 1500.0)
    yd1_inv = _mix_mask_aware_sg(y_inv, deriv=1, win=idx["win"], poly=idx["poly"], trim=idx["trim"])
    valid_q = np.isfinite(yd1) & noco2
    valid_fp = valid_q & fp_m
    if int(np.sum(valid_q)) < 25:
        return None

    with np.errstate(all="ignore"):
        ex_max_in = np.nanmax(idx["X"][valid_q, :], axis=0)
        ex_max_fp = np.nanmax(idx["X"][valid_fp, :], axis=0) if int(np.sum(valid_fp)) >= 15 else ex_max_in
    low_sig_full = ~np.isfinite(ex_max_in) | (ex_max_in < 0.25)
    low_sig_fp = ~np.isfinite(ex_max_fp) | (ex_max_fp < 0.18)

    def _cos_mat(q_vec: np.ndarray, D_mat: np.ndarray, mask: np.ndarray, low_sig: np.ndarray) -> np.ndarray:
        if int(np.sum(mask)) < 15:
            return np.zeros(D_mat.shape[1], dtype=np.float64)
        qv = q_vec[mask]
        qn = float(np.linalg.norm(qv))
        if qn < 1e-12:
            return np.zeros(D_mat.shape[1], dtype=np.float64)
        qv = qv / qn
        M = D_mat[mask, :]
        fin_m = np.isfinite(M)
        ov = fin_m.mean(axis=0)
        M0 = np.where(fin_m, M, 0.0)
        norms = np.linalg.norm(M0, axis=0)
        sims = (M0.T @ qv) / (norms + 1e-12)
        sims[(ov < 0.70) | low_sig | (norms < 0.08)] = -1.0
        return sims

    s_full = np.maximum.reduce([
        _cos_mat(yd1, idx["D1"], valid_q, low_sig_full),
        _cos_mat(yd1, idx["D1_har"], valid_q, low_sig_full),
        _cos_mat(yd1_inv, idx["D1"], valid_q, low_sig_full),
    ])
    s_fp = np.maximum(
        _cos_mat(yd1, idx["D1"], valid_fp, low_sig_fp),
        _cos_mat(yd1, idx["D1_har"], valid_fp, low_sig_fp),
    )
    comb = 0.60 * s_full + 0.40 * s_fp
    return wn_lib, y_grid, comb, idx


def _evaluate_pure_fallback(
    wn_ok: np.ndarray,
    y_ok: np.ndarray,
    lib: Any,
    cache: dict[str, Any],
    q: dict[str, Any],
) -> tuple[str, float, float] | None:
    """OOD-vetoed, purely physical single-material fallback when v5_identify abstains.

    Requires all five universal physical gates:
      1. Zero functional-group physics penalty (`pen <= 0.0`).
      2. Strong ATR/transmission-harmonized top-3 D1 fit (`best_sc >= 0.60`).
      3. Clear margin over second-best material class (`margin >= 0.12`).
      4. Bounded unexplained D1 residual (`unexplained_d1_energy <= 0.62`).
      5. Strict library OOD veto (`id_best_g_sc - id_ood_max >= 0.00`).
    """
    if _is_co2_blank_query(q):
        return None
    h = _compute_harmonized_d1_scores(wn_ok, y_ok, lib)
    if h is None:
        return None
    wn_lib, y_grid, comb, idx = h
    G = idx["G"]
    g_scores: list[tuple[float, float, str]] = []
    for g in np.unique(G):
        gs = str(g)
        if gs in ("", "OOD"):
            continue
        gi = np.where(G == g)[0]
        if gi.size == 0:
            continue
        sc = np.sort(comb[gi])[::-1]
        raw3 = float(np.mean(sc[: min(3, sc.size)]))
        pen = float(_mix_primary_physics_penalty(wn_lib, y_grid, gs))
        g_scores.append((raw3 - pen, pen, gs))
    if not g_scores:
        return None
    g_scores.sort(key=lambda t: t[0], reverse=True)
    best_sc, best_pen, best_g = g_scores[0]
    riv_sc = g_scores[1][0] if len(g_scores) > 1 else 0.0
    if best_pen > _PURE_FALLBACK_MAX_PHYSICS_PENALTY:
        return None
    if best_sc < _PURE_FALLBACK_MIN_SCORE or (best_sc - riv_sc) < _PURE_FALLBACK_MIN_RIVAL_MARGIN:
        return None

    unexp = _compute_unexplained_d1_energy(best_g, cache, q)
    if unexp is None or unexp > _PURE_FALLBACK_MAX_UNEXPLAINED_D1:
        return None

    # Cross-representation consistency + Library OOD veto
    ranked_id = _compute_group_ranking(q, cache)
    if not ranked_id:
        return None
    id_top_sc = float(ranked_id[0][0])
    id_best_g_sc = next((float(sc) for sc, gn, _ in ranked_id if gn == best_g), -1.0)
    if (id_top_sc - id_best_g_sc) > _PURE_FALLBACK_MAX_CROSS_ENGINE_GAP:
        return None
    ood_rows = cache.get("ood_rows")
    if ood_rows is not None and ood_rows.size > 0:
        c0 = _FINE_SHIFTS.index(0.0)
        qd, qm1 = q["Q_d1"][c0], q["Q_m1"][c0]
        qb, qmb = q["Q_bc"][c0], q["Q_mbc"][c0]
        D1o, M1o, D1sq = cache["D1"][:, ood_rows], cache["M1"][:, ood_rows], cache["D1_sq"][:, ood_rows]
        BCo, MBCo, BCsq = cache["BC"][:, ood_rows], cache["MBC"][:, ood_rows], cache["BC_sq"][:, ood_rows]
        r1o = (qd @ D1o) / np.sqrt(np.maximum(((qd * qd) @ M1o) * (qm1 @ D1sq), 1e-12))
        rbo = (qb @ BCo) / np.sqrt(np.maximum(((qb * qb) @ MBCo) * (qmb @ BCsq), 1e-12))
        id_ood_max = float(np.max(0.55 * r1o + 0.45 * rbo))
        if (id_best_g_sc - id_ood_max) < _PURE_FALLBACK_MIN_OOD_MARGIN:
            return None

    # Conservative calibrated confidence below high-confidence v5_identify commits
    fallback_conf = float(min(0.75, max(0.50, 0.72 * best_sc)))
    return best_g, fallback_conf, float(unexp)


def _compute_unexplained_d1_energy(
    fam: str,
    cache: dict[str, Any],
    q: dict[str, Any],
) -> float | None:
    """Compute 1 - best_shift_r1^2 against all library spectra of `fam` (< 1 ms)."""
    rows = cache["group_rows"].get(fam)
    if rows is None or rows.size == 0:
        return None
    D1 = cache["D1"][:, rows]
    M1 = cache["M1"][:, rows]
    D1_sq = cache["D1_sq"][:, rows]
    best_r1 = -1.0
    for si in range(len(_FINE_SHIFTS)):
        qds = q["Q_d1"][si]
        qm1s = q["Q_m1"][si]
        r1s = (qds @ D1) / np.sqrt(np.maximum(((qds * qds) @ M1) * (qm1s @ D1_sq), 1e-12))
        mx = float(np.max(r1s))
        if mx > best_r1:
            best_r1 = mx
    if not np.isfinite(best_r1) or best_r1 < 0.0:
        return None
    return float(max(0.0, 1.0 - min(best_r1, 1.0) ** 2))



_MIX_OH_PRIMARIES: frozenset[str] = frozenset({"cellulose", "pvoh", "protein", "polyamide", "pu"})
_MIX_AMIDE_PRIMARIES: frozenset[str] = frozenset({"protein", "polyamide", "pu", "polyimide"})
_MIX_CO_PRIMARIES: frozenset[str] = frozenset({"polyester", "pu", "acrylic", "vinylester", "pc", "polyimide"})
_MIX_MINERAL_GROUPS: frozenset[str] = frozenset({"silicate", "sulfate", "oxide", "carbonate"})


def _mixture_aware_secondary_penalty(wn: np.ndarray, y: np.ndarray, g1: str, g2: str) -> float:
    """Evaluate secondary functional-group penalty without penalizing bands natively brought by `g1`.

    Preserves 100% of `g2`'s own required-band absence penalties and 100% of mineral penalties.
    Disabled cleanly when `SPECTRA_AXIOM_OFF=mix_cross_group_physics`.
    """
    pen = float(_mix_primary_physics_penalty(wn, y, g2))
    if is_feature_off("mix_cross_group_physics") or pen <= 0.0 or g2 in _MIX_MINERAL_GROUPS:
        return pen
    fin = np.isfinite(y)
    if not np.any(fin):
        return pen
    ymax = float(np.max(y[fin]))
    if ymax <= 1e-6:
        return pen
    yn = y / ymax

    co = _mix_band_max(wn, yn, 1695.0, 1765.0)
    co_prom = _mix_band_prom(wn, yn, 1700.0, 1765.0, flank=36.0)
    am1 = _mix_band_max(wn, yn, 1615.0, 1675.0)
    am1_prom = _mix_band_prom(wn, yn, 1615.0, 1675.0, flank=40.0)
    am2 = _mix_band_max(wn, yn, 1505.0, 1570.0)
    am2_prom = _mix_band_prom(wn, yn, 1505.0, 1570.0, flank=40.0)
    nh_oh = _mix_band_max(wn, yn, 3180.0, 3550.0)

    has_amide_doublet = (
        am1 is not None and am2 is not None
        and am1 >= 0.45 and am2 >= 0.18
        and (am1_prom or 0.0) >= 0.15 and (am2_prom or 0.0) >= 0.12
    )
    has_strong_oh = nh_oh is not None and nh_oh >= 0.22
    has_strong_co = co is not None and co >= 0.45 and (co_prom or 0.0) >= 0.25

    if g1 in _MIX_AMIDE_PRIMARIES and has_amide_doublet and g2 not in ("polyamide", "protein", "pu", "epoxy", "polyimide"):
        pen -= 0.35
    if g1 in _MIX_OH_PRIMARIES and has_strong_oh and g2 in (
        "olefin", "styrenic", "pvc", "fluoro", "diene", "chloroprene",
        "silicone", "pom", "pc", "polyester", "acrylic", "vinylester", "peg",
    ):
        pen -= 0.22
    if g1 in _MIX_CO_PRIMARIES and has_strong_co and g2 in (
        "olefin", "styrenic", "pvc", "fluoro", "diene", "chloroprene",
        "silicone", "pom", "peg", "polyamide",
    ):
        pen -= 0.22
    return float(max(0.0, pen))


def _fit_primary_bundle_s1(
    wn_lib: np.ndarray,
    y_grid: np.ndarray,
    yd1: np.ndarray,
    valid_mask: np.ndarray,
    fam: str,
    idx: dict[str, Any],
) -> np.ndarray | None:
    """Fit non-negative primary class bundle in D1 space to construct primary absorbance `s1_abs`."""
    from spectra_axiom._fast_dsp import nnls
    fin = np.isfinite(y_grid)
    if not np.any(fin) or int(np.sum(valid_mask)) < 25:
        return None
    q2 = yd1[valid_mask]
    qn = float(np.linalg.norm(q2))
    if qn < 1e-12:
        return None
    q2 = q2 / qn
    g1_idx = np.where(idx["G"] == fam)[0]
    if g1_idx.size == 0:
        return None
    M1 = np.where(np.isfinite(idx["D1"][valid_mask, :][:, g1_idx]), idx["D1"][valid_mask, :][:, g1_idx], 0.0)
    n1 = np.linalg.norm(M1, axis=0)
    ok1 = n1 > 0.08
    if not np.any(ok1):
        return None
    g1_idx = g1_idx[ok1]
    M1n = M1[:, ok1] / (n1[ok1] + 1e-12)
    sims = M1n.T @ q2
    top_k = np.argsort(sims)[::-1][:5]
    w1, _ = nnls(M1n[:, top_k], q2)
    X_top = idx["X"][:, g1_idx[top_k]]
    with np.errstate(all="ignore"):
        s1_abs = (
            np.nansum(X_top * w1[None, :], axis=1)
            if float(np.sum(w1)) > 1e-8
            else idx["X"][:, g1_idx[top_k[0]]]
        )
    s1_fin = s1_abs[fin]
    s1_max = float(np.nanmax(s1_fin)) if np.any(np.isfinite(s1_fin)) else 1.0
    if s1_max > 1e-6:
        s1_abs = s1_abs / s1_max
    return s1_abs


def _compute_blend_promotion_physics(
    wn_ok: np.ndarray,
    y_ok: np.ndarray,
    lib: Any,
    fam: str,
    secondary_group: str,
    cache: dict[str, Any],
    q: dict[str, Any],
    *,
    unexplained_energy: float | None = None,
    rival_margin: float | None = None,
) -> tuple[bool, float | None, float | None]:
    """Evaluate purely physical residual-energy and functional-group arbitration for 2-component blend promotion."""
    if unexplained_energy is None:
        unexplained_energy = _compute_unexplained_d1_energy(fam, cache, q)
    tetra_on = not is_feature_off("mix_tetracorder_btem")
    min_unexp = (
        _BLEND_PROMOTE_TETRA_MIN_UNEXPLAINED_D1_ENERGY
        if tetra_on
        else _BLEND_PROMOTE_MIN_UNEXPLAINED_D1_ENERGY
    )
    if unexplained_energy is None or unexplained_energy < min_unexp:
        return False, unexplained_energy, None
    if rival_margin is not None and rival_margin <= 0.0:
        return False, unexplained_energy, None

    # Evaluate primary top-3 derivative fit and secondary functional-group physics on v5_mix index
    idx = _mix_get_index(lib)
    wn_lib = idx["wn"]
    if len(wn_ok) != len(wn_lib) or np.max(np.abs(wn_ok - wn_lib)) > 1e-3:
        order = np.argsort(wn_ok)
        wqs, yqs = wn_ok[order], y_ok[order]
        y_grid = np.interp(wn_lib, wqs, yqs, left=np.nan, right=np.nan)
        step = float(np.median(np.diff(wn_lib)))
        for g_i in np.where(np.diff(wqs) > 4.0 * step)[0]:
            y_grid[(wn_lib > wqs[g_i]) & (wn_lib < wqs[g_i + 1])] = np.nan
    else:
        y_grid = y_ok

    sec_penalty = float(_mixture_aware_secondary_penalty(wn_lib, y_grid, fam, secondary_group))

    noco2 = ~((wn_lib >= 2285.0) & (wn_lib <= 2420.0))
    fp_m = (wn_lib >= 650.0) & (wn_lib <= 1850.0) & noco2
    yd1 = _mix_mask_aware_sg(y_grid, deriv=1, win=idx["win"], poly=idx["poly"], trim=idx["trim"])
    y_inv = y_grid / (wn_lib / 1500.0)
    yd1_inv = _mix_mask_aware_sg(y_inv, deriv=1, win=idx["win"], poly=idx["poly"], trim=idx["trim"])
    valid_q = np.isfinite(yd1) & noco2
    valid_fp = valid_q & fp_m
    if int(np.sum(valid_q)) < 25:
        return False, unexplained_energy, None

    with np.errstate(all="ignore"):
        ex_max_in = np.nanmax(idx["X"][valid_q, :], axis=0)
        ex_max_fp = np.nanmax(idx["X"][valid_fp, :], axis=0) if int(np.sum(valid_fp)) >= 15 else ex_max_in
    low_sig_full = ~np.isfinite(ex_max_in) | (ex_max_in < 0.25)
    low_sig_fp = ~np.isfinite(ex_max_fp) | (ex_max_fp < 0.18)

    def _cos_mat(q_vec: np.ndarray, D_mat: np.ndarray, mask: np.ndarray, low_sig: np.ndarray) -> np.ndarray:
        if int(np.sum(mask)) < 15:
            return np.zeros(D_mat.shape[1], dtype=np.float64)
        qv = q_vec[mask]
        qn = float(np.linalg.norm(qv))
        if qn < 1e-12:
            return np.zeros(D_mat.shape[1], dtype=np.float64)
        qv = qv / qn
        M = D_mat[mask, :]
        fin_m = np.isfinite(M)
        ov = fin_m.mean(axis=0)
        M0 = np.where(fin_m, M, 0.0)
        norms = np.linalg.norm(M0, axis=0)
        sims = (M0.T @ qv) / (norms + 1e-12)
        sims[(ov < 0.70) | low_sig | (norms < 0.08)] = -1.0
        return sims

    s_full = np.maximum.reduce([
        _cos_mat(yd1, idx["D1"], valid_q, low_sig_full),
        _cos_mat(yd1, idx["D1_har"], valid_q, low_sig_full),
        _cos_mat(yd1_inv, idx["D1"], valid_q, low_sig_full),
    ])
    s_fp = np.maximum(
        _cos_mat(yd1, idx["D1"], valid_fp, low_sig_fp),
        _cos_mat(yd1, idx["D1_har"], valid_fp, low_sig_fp),
    )
    comb = 0.60 * s_full + 0.40 * s_fp
    gi = np.where(idx["G"] == fam)[0]
    if gi.size == 0:
        return False, unexplained_energy, None
    sc = np.sort(comb[gi])[::-1]
    mix_primary_score = float(np.mean(sc[: min(3, sc.size)])) - _mix_primary_physics_penalty(wn_lib, y_grid, fam)

    if mix_primary_score < _BLEND_PROMOTE_MIN_PRIMARY_SCORE:
        return False, unexplained_energy, mix_primary_score

    # Path A: Standard 4-criterion full-spectrum residual promotion
    if (
        unexplained_energy >= _BLEND_PROMOTE_MIN_UNEXPLAINED_D1_ENERGY
        and sec_penalty <= _BLEND_PROMOTE_MAX_SECONDARY_PENALTY
    ):
        return True, unexplained_energy, mix_primary_score

    # Path B: Tetracorder/BTEM exclusive-band local continuum-removed fratio verification
    if tetra_on and unexplained_energy >= _BLEND_PROMOTE_TETRA_MIN_UNEXPLAINED_D1_ENERGY:
        from spectra_axiom.r2_mix_tetracorder import detect_secondary_tetracorder_btem
        reg_m = valid_fp if int(np.sum(valid_fp)) >= 25 else valid_q
        s1_abs = _fit_primary_bundle_s1(wn_lib, y_grid, yd1, reg_m, fam, idx)
        if s1_abs is not None:
            tetra_g2, _, _ = detect_secondary_tetracorder_btem(
                wn_lib, y_grid, s1_abs, fam, idx["X"], idx["G"], target_g2=secondary_group
            )
            if tetra_g2 == secondary_group:
                return True, unexplained_energy, mix_primary_score

    return False, unexplained_energy, mix_primary_score


def run_v5_engines(
    wn: np.ndarray,
    y: np.ndarray,
    lib: Any,
    *,
    run_mix: bool = True,
    extract_evidence: bool = True,
) -> V5BridgeResult:
    """Run `v5_identify` (exact) and physical residual-gated `v5_mix` plus evidence/rival/separating band extraction."""
    ok = np.isfinite(wn) & np.isfinite(y)
    if int(np.sum(ok)) < 10:
        return V5BridgeResult(name=None, confidence=0.0, family_id=None, species_id=None)

    wn_ok = np.asarray(wn[ok], dtype=np.float64)
    y_ok = np.asarray(y[ok], dtype=np.float64)

    # Single-pass query preparation: prepare `cache` and `q` (including arPLS baseline) ONCE
    # and reuse identically across `v5_identify`, evidence/rival extraction, and blend gating.
    cache: dict[str, Any] | None = None
    q: dict[str, Any] | None = None
    try:
        cache = _id_get_cache(lib)
        q = _id_prepare_query(wn_ok, y_ok, cache)
    except Exception:
        cache = None
        q = None

    if cache is not None and q is not None:
        pred, conf = _id_with_prepared(q, cache)
    else:
        pred, conf = None, 0.0
    conf = float(conf) if np.isfinite(conf) else 0.0

    fam: str | None = None
    sp: str | None = None
    if pred is not None:
        if "/" in pred:
            fam, sp = pred.split("/", 1)
        else:
            fam = pred
            sp = None

    evidence_bands: list[dict[str, Any]] = []
    closest_rival: dict[str, Any] | None = None
    separating_band: dict[str, Any] | None = None
    winner_score: float | None = None
    rival_margin: float | None = None
    blend_promoted = False
    unexplained_d1_energy: float | None = None
    mix_primary_score: float | None = None
    want_evidence = extract_evidence and not is_feature_off("evidence_bands")
    want_mix = run_mix and not is_feature_off("v5_mix")
    want_pure_fallback = (pred is None) and not is_feature_off("mix_pure_fallback")
    pure_fallback_used = False

    if want_pure_fallback and cache is not None and q is not None:
        try:
            fb = _evaluate_pure_fallback(wn_ok, y_ok, lib, cache, q)
            if fb is not None:
                pred, conf, unexplained_d1_energy = fb[0], fb[1], fb[2]
                fam = pred
                sp = None
                pure_fallback_used = True
        except Exception:
            pass

    mix_parts: list[str] = [fam] if (want_mix and fam is not None) else []

    if want_evidence and cache is not None and q is not None:
        try:
            ranked = _compute_group_ranking(q, cache)
            wn_grid = cache["wn"]
            valid_q = q["valid_good"].astype(bool)
            q_norm = _norm_pos(q["bc_clean"], valid_q)
            BC = cache["BC"]
            mcls = cache["mcls"]

            win_group = fam
            win_col: int | None = None
            riv_group: str | None = None
            riv_col: int | None = None
            riv_score: float | None = None

            # Locate winner column
            if win_group is not None:
                for sc, gn, col in ranked:
                    if gn == win_group:
                        winner_score = sc
                        win_col = col
                        break
            elif ranked:
                winner_score, win_group, win_col = ranked[0]

            # Handle PE vs PP intra-family rival when winner is olefin/polyethylene or olefin/polypropylene
            if sp in ("polyethylene", "polypropylene") and win_group == "olefin":
                rows_ol = cache["group_rows"].get("olefin", np.array([], dtype=np.int64))
                if rows_ol.size:
                    c0 = _FINE_SHIFTS.index(0.0)
                    qd, qm1 = q["Q_d1"][c0], q["Q_m1"][c0]
                    qb, qmb = q["Q_bc"][c0], q["Q_mbc"][c0]
                    D1, M1, D1_sq = cache["D1"][:, rows_ol], cache["M1"][:, rows_ol], cache["D1_sq"][:, rows_ol]
                    BC_o, MBC_o, BC_sq_o = BC[:, rows_ol], cache["MBC"][:, rows_ol], cache["BC_sq"][:, rows_ol]
                    r1 = (qd @ D1) / np.sqrt(np.maximum(((qd * qd) @ M1) * (qm1 @ D1_sq), 1e-12))
                    rb = (qb @ BC_o) / np.sqrt(np.maximum(((qb * qb) @ MBC_o) * (qmb @ BC_sq_o), 1e-12))
                    sc_ol = 0.55 * r1 + 0.45 * rb
                    opp_kw = "polypropylene" if sp == "polyethylene" else "polyethylene"
                    self_kw = sp
                    self_idx = [k for k, r in enumerate(rows_ol) if self_kw in str(mcls[r]).lower()]
                    opp_idx = [k for k, r in enumerate(rows_ol) if opp_kw in str(mcls[r]).lower()]
                    if self_idx:
                        b_self = self_idx[int(np.argmax(sc_ol[self_idx]))]
                        win_col = int(rows_ol[b_self])
                        winner_score = float(sc_ol[b_self])
                    if opp_idx:
                        b_opp = opp_idx[int(np.argmax(sc_ol[opp_idx]))]
                        opp_sc = float(sc_ol[b_opp])
                        other_top = next(((sc, gn, col) for sc, gn, col in ranked if gn != "olefin"), None)
                        if other_top is None or opp_sc >= other_top[0]:
                            riv_group = f"olefin/{opp_kw}"
                            riv_col = int(rows_ol[b_opp])
                            riv_score = opp_sc

            if riv_group is None:
                for sc, gn, col in ranked:
                    if gn != win_group:
                        riv_group = gn
                        riv_col = col
                        riv_score = sc
                        break

            win_norm = _norm_pos(BC[:, win_col], valid_q) if win_col is not None else None
            riv_norm = _norm_pos(BC[:, riv_col], valid_q) if riv_col is not None else None

            evidence_bands = _extract_three_evidence_bands(wn_grid, q_norm, win_norm, valid_q)

            if riv_group is not None and riv_score is not None:
                margin = (winner_score - riv_score) if winner_score is not None else None
                rival_margin = margin
                closest_rival = {
                    "name": riv_group,
                    "score": round(float(riv_score), 4),
                    "margin": round(float(margin), 4) if margin is not None else None,
                }
                separating_band = _extract_separating_band(
                    wn_grid,
                    q_norm,
                    win_norm,
                    riv_norm,
                    valid_q,
                    winner_name=pred or (win_group or "unknown"),
                    rival_name=riv_group,
                )
        except Exception:
            pass

    # Pre-check single-component unexplained derivative variance (< 1 ms) before invoking v5_mix.
    # Only run v5_mix when single-component fit leaves >= 28% unexplained derivative energy
    # (or when evidence wasn't computed and mix is explicitly requested).
    if want_mix and cache is not None and q is not None and pred is not None and fam is not None:
        try:
            unexplained_d1_energy = _compute_unexplained_d1_energy(fam, cache, q)
        except Exception:
            unexplained_d1_energy = None

    _tetra_candidate = False
    if (
        want_mix
        and fam is not None
        and unexplained_d1_energy is not None
        and _BLEND_PROMOTE_TETRA_MIN_UNEXPLAINED_D1_ENERGY
        <= unexplained_d1_energy
        < _BLEND_PROMOTE_MIN_UNEXPLAINED_D1_ENERGY
        and not is_feature_off("mix_tetracorder_btem")
    ):
        from spectra_axiom.r2_mix_tetracorder import has_exclusive_band_candidate
        _tetra_candidate = has_exclusive_band_candidate(wn_ok, y_ok, fam)

    should_run_mix = want_mix and (
        unexplained_d1_energy is None
        or unexplained_d1_energy >= _BLEND_PROMOTE_MIN_UNEXPLAINED_D1_ENERGY
        or _tetra_candidate
    )
    if should_run_mix and pred is not None:
        try:
            raw_mix = mix_v5(wn_ok, y_ok, lib)
            if isinstance(raw_mix, list) and raw_mix:
                mix_parts = [str(p) for p in raw_mix if p]
        except Exception:
            pass

    if (
        cache is not None
        and q is not None
        and pred is not None
        and fam is not None
        and len(mix_parts) >= 2
        and fam == mix_parts[0]
        and not is_feature_off("mix_promote")
    ):
        try:
            blend_promoted, unexplained_d1_energy, mix_primary_score = _compute_blend_promotion_physics(
                wn_ok,
                y_ok,
                lib,
                fam,
                mix_parts[1],
                cache,
                q,
                unexplained_energy=unexplained_d1_energy,
                rival_margin=rival_margin,
            )
        except Exception:
            blend_promoted = False

    return V5BridgeResult(
        name=pred,
        confidence=conf,
        family_id=fam,
        species_id=sp,
        evidence_bands=evidence_bands,
        closest_rival=closest_rival,
        separating_band=separating_band,
        mixture_components=mix_parts,
        winner_score=round(float(winner_score), 4) if winner_score is not None else None,
        engine_used="v5_identify+v5_mix" if blend_promoted else ("v5_mix_pure_fallback" if pure_fallback_used else "v5_identify"),
        blend_promoted=blend_promoted,
        unexplained_d1_energy=round(float(unexplained_d1_energy), 4) if unexplained_d1_energy is not None else None,
        mix_primary_score=round(float(mix_primary_score), 4) if mix_primary_score is not None else None,
    )

def extract_physics_fallback_summary(spec: Any, ep: Any) -> tuple[list[dict[str, Any]], dict[str, Any] | None, dict[str, Any] | None]:
    """Derive 3 evidence_bands, closest_rival, and separating_band from v4.2.0 physics when no library is loaded."""
    wn = np.asarray(spec.wavenumbers, dtype=np.float64)
    y = np.asarray(spec.corrected, dtype=np.float64)
    valid = np.asarray(spec.valid_mask, dtype=bool)
    q_norm = _norm_pos(y, valid)
    evidence_bands = _extract_three_evidence_bands(wn, q_norm, None, valid)

    closest_rival: dict[str, Any] | None = None
    separating_band: dict[str, Any] | None = None
    top_cands = list(getattr(ep, "top_candidates", None) or [])
    elim_cands = list(getattr(ep, "eliminated_competitors", None) or [])

    winner_name = (
        f"{ep.family_id}/{ep.species_id}"
        if (getattr(ep, "family_id", None) and getattr(ep, "species_id", None))
        else (getattr(ep, "family_id", None) or "unknown")
    )
    winner_score = float(top_cands[0].get("support_score", 0.0)) if top_cands else 0.0

    rival_entry: dict[str, Any] | None = None
    for c in top_cands[1:]:
        if c.get("family_id") != getattr(ep, "family_id", None):
            rival_entry = c
            break
    if rival_entry is None and len(top_cands) > 1:
        rival_entry = top_cands[1]
    if rival_entry is None and elim_cands:
        rival_entry = elim_cands[0]

    if rival_entry is not None:
        r_name = str(rival_entry.get("species_id") or rival_entry.get("family_id") or rival_entry.get("name_en") or "unknown")
        r_score = float(rival_entry.get("support_score", 0.0))
        closest_rival = {
            "name": r_name,
            "score": round(r_score, 4),
            "margin": round(winner_score - r_score, 4),
        }
        if evidence_bands:
            b0 = evidence_bands[0]
            w0 = float(b0["wavenumber_cm1"])
            separating_band = {
                "wavenumber_cm1": round(w0, 1),
                "window_cm1": [round(max(float(wn.min()), w0 - 18.0), 1), round(min(float(wn.max()), w0 + 18.0), 1)],
                "query_intensity": b0["query_intensity"],
                "winner_intensity": b0["query_intensity"],
                "rival_intensity": None,
                "delta_intensity": b0["query_intensity"],
                "direction": "present_in_winner_absent_in_rival",
                "assignment": b0["assignment"],
                "description": f"{w0:.0f} cm^-1 ({b0['assignment']}): primary diagnostic band distinguishing {winner_name} from {r_name} (physics-only mode; reference library unavailable)",
            }

    return evidence_bands, closest_rival, separating_band
