"""Round 4 Target 3 (round4/margin) regression, AST, equivalence, and unit tests.

Covers:
1. AST audit: zero nested `is_feature_off(...)` gates and zero `if not has_ood*` threshold gates
   in `v5_identify.py` and `_cross_domain_scoring.py`.
2. Exact 92/92 equivalence on `bench/unknowns.npz` between a `has_ood=False` shippable library
   and the identical library augmented with an inert full-range OOD column (`has_ood=True`).
3. Unit and toggle-independence tests for `r4_unknown_margin` and `_r4_cut_margin_guard`.
"""
from __future__ import annotations

import ast
from pathlib import Path

import numpy as np
import pytest

from spectra_axiom._cross_domain_scoring import _r4_cut_margin_guard
from spectra_axiom.library import get_active_library
from spectra_axiom.v5_identify import (
    _check_group_physics,
    _get_cache,
    _prepare_query,
    identify_v5,
)

REPO_ROOT = Path(__file__).resolve().parents[1]


class _SimpleLib:
    def __init__(self, wn, spectra, group, material_class, key):
        self.wn = wn
        self.spectra = spectra
        self.x = spectra
        self.group = group
        self.material_class = material_class
        self.key = key
        self.id = key


def _gauss(wn: np.ndarray, mu: float, sigma: float, amp: float) -> np.ndarray:
    return amp * np.exp(-0.5 * ((wn - mu) / sigma) ** 2)


def test_r4_ast_no_nested_feature_flags_or_has_ood_gates():
    """Verify zero nested `is_feature_off` blocks and zero `if not has_ood*` gates."""
    nested_flags: list[tuple[str, int, str, str]] = []
    has_ood_nots: list[tuple[str, int, str]] = []

    def _has_feature_off(node: ast.AST) -> bool:
        return any(
            isinstance(n, ast.Call)
            and isinstance(n.func, ast.Name)
            and n.func.id == "is_feature_off"
            for n in ast.walk(node)
        )

    for rel in (
        "src/spectra_axiom/v5_identify.py",
        "src/spectra_axiom/_cross_domain_scoring.py",
    ):
        src = (REPO_ROOT / rel).read_text(encoding="utf-8")
        tree = ast.parse(src, filename=rel)

        def _walk(node: ast.AST, in_flag: str | None = None) -> None:
            if isinstance(node, ast.If):
                test_src = ast.unparse(node.test)
                if "not has_ood" in test_src:
                    has_ood_nots.append((rel, node.lineno, test_src))
                cur_flag = in_flag
                if _has_feature_off(node.test):
                    if in_flag is not None:
                        nested_flags.append((rel, node.lineno, in_flag, test_src))
                    cur_flag = f"{rel}:{node.lineno}:{test_src}"
                for ch in node.body:
                    _walk(ch, cur_flag)
                for ch in node.orelse:
                    _walk(ch, in_flag)
                return
            for ch in ast.iter_child_nodes(node):
                _walk(ch, in_flag)

        _walk(tree)

    assert nested_flags == [], f"Nested feature flags found: {nested_flags}"
    assert has_ood_nots == [], f"has_ood threshold coupling found: {has_ood_nots}"


def test_r4_has_ood_exact_equivalence_on_unknowns():
    """Verify exact 92/92 equivalence on `bench/unknowns.npz` for has_ood=False vs inert has_ood=True."""
    unk_path = REPO_ROOT / "bench" / "unknowns.npz"
    if not unk_path.exists():
        pytest.skip("bench/unknowns.npz not present")

    ship = get_active_library()
    keep = np.asarray(ship.group != "OOD")
    wn = np.asarray(ship.wn, dtype=np.float64)
    x_in = np.asarray(ship.spectra[:, keep], dtype=np.float64)
    g_in = np.asarray(ship.group[keep], dtype=str)
    c_in = np.asarray(ship.material_class[keep], dtype=str)

    lib_no_ood = _SimpleLib(wn, x_in, g_in, c_in, 9401)
    inert_col = np.full((wn.size, 1), 1e-6, dtype=np.float64)
    lib_inert_ood = _SimpleLib(
        wn,
        np.concatenate([x_in, inert_col], axis=1),
        np.concatenate([g_in, np.array(["OOD"])]),
        np.concatenate([c_in, np.array(["OOD"])]),
        9402,
    )

    unk = np.load(unk_path, allow_pickle=True)
    unk_wn = np.asarray(unk["wn"], dtype=np.float64)
    unk_spec = np.asarray(unk["spectra"], dtype=np.float64)
    assert unk_spec.shape[1] == 92

    diffs_full = 0
    diffs_cut = 0
    for j in range(unk_spec.shape[1]):
        yj = unk_spec[:, j].copy()
        p0, _ = identify_v5(unk_wn.copy(), yj.copy(), lib_no_ood)
        p1, _ = identify_v5(unk_wn.copy(), yj.copy(), lib_inert_ood)
        if p0 != p1:
            diffs_full += 1

        yj_cut = yj.copy()
        yj_cut[(unk_wn < 1254.0) | (unk_wn > 3498.0)] = np.nan
        q0, _ = identify_v5(unk_wn.copy(), yj_cut.copy(), lib_no_ood)
        q1, _ = identify_v5(unk_wn.copy(), yj_cut.copy(), lib_inert_ood)
        if q0 != q1:
            diffs_cut += 1

    assert diffs_full == 0, f"has_ood full-range mismatch on {diffs_full}/92 spectra"
    assert diffs_cut == 0, f"has_ood truncated-range mismatch on {diffs_cut}/92 spectra"


def test_r4_unknown_margin_physics_vetoes_and_toggle(monkeypatch):
    """Verify r4_unknown_margin vibrational vetoes fire when ON and disengage when OFF."""
    ship = get_active_library()
    cache = _get_cache(ship)
    wn = np.linspace(400.0, 4000.0, 1801)

    # Oxidized polymethylene / fatty-acid-like spectrum: strong CH2 2855/2920 + C=O 1715, no CH bend 1455, no OH
    y_fatty = (
        _gauss(wn, 2920.0, 15.0, 1.0)
        + _gauss(wn, 2855.0, 12.0, 0.75)
        + _gauss(wn, 1732.0, 14.0, 0.90)
        + _gauss(wn, 1235.0, 14.0, 0.40)
        + _gauss(wn, 1155.0, 18.0, 0.55)
    )
    q_fatty = _prepare_query(wn, y_fatty, cache)
    assert q_fatty is not None

    monkeypatch.delenv("SPECTRA_AXIOM_OFF", raising=False)
    ok_pet_on, reason_pet_on = _check_group_physics("polyester", q_fatty)
    assert not ok_pet_on and "polyester_veto_polymethylene_no_chb" in reason_pet_on

    ok_acr_on, reason_acr_on = _check_group_physics("acrylic", q_fatty)
    assert not ok_acr_on and "acrylic_veto_no_ch_bend_ester" in reason_acr_on

    ok_cel_on, reason_cel_on = _check_group_physics("cellulose", q_fatty)
    assert not ok_cel_on and "cellulose_veto_oxidized_polymethylene" in reason_cel_on

    # Aromatic ester with zero C-H: must veto styrenic and pvc under r4_unknown_margin
    y_ester_noch = (
        _gauss(wn, 1735.0, 14.0, 1.0)
        + _gauss(wn, 1265.0, 20.0, 0.85)
        + _gauss(wn, 1110.0, 18.0, 0.65)
        + _gauss(wn, 730.0, 12.0, 0.50)
    )
    q_noch = _prepare_query(wn, y_ester_noch, cache)
    assert q_noch is not None
    ok_pvc_on, reason_pvc_on = _check_group_physics("pvc", q_noch)
    assert not ok_pvc_on and "pvc_veto_ester_no_ch" in reason_pvc_on

    ok_pu_on, reason_pu_on = _check_group_physics("pu", q_noch)
    assert not ok_pu_on and "pu_no_ch_nh_or_amide2" in reason_pu_on

    # Turning r4_unknown_margin OFF cleanly disengages these vetoes without touching other switches
    monkeypatch.setenv("SPECTRA_AXIOM_OFF", "r4_unknown_margin")
    ok_pet_off, reason_pet_off = _check_group_physics("polyester", q_fatty)
    assert reason_pet_off != "polyester_veto_polymethylene_no_chb"
    ok_acr_off, reason_acr_off = _check_group_physics("acrylic", q_fatty)
    assert reason_acr_off != "acrylic_veto_no_ch_bend_ester"
    ok_cel_off, reason_cel_off = _check_group_physics("cellulose", q_fatty)
    assert reason_cel_off != "cellulose_veto_oxidized_polymethylene"
    ok_pvc_off, reason_pvc_off = _check_group_physics("pvc", q_noch)
    assert reason_pvc_off != "pvc_veto_ester_no_ch"
    ok_pu_off, reason_pu_off = _check_group_physics("pu", q_noch)
    assert reason_pu_off != "pu_no_ch_nh_or_amide2"


def test_r4_cut_margin_guard_behavior_and_bounds():
    """Verify _r4_cut_margin_guard FP rejection, low-residual recovery, and full-range invariance."""
    ship = get_active_library()
    cache = _get_cache(ship)
    wn = np.linspace(400.0, 4000.0, 1801)

    # 1. Full-range query (q_wn_min <= 950) must be completely untouched
    y_full = _gauss(wn, 2920.0, 15.0, 1.0) + _gauss(wn, 2850.0, 12.0, 0.8) + _gauss(wn, 1465.0, 12.0, 0.5)
    q_full = _prepare_query(wn, y_full, cache)
    assert q_full is not None and q_full["q_wn_min"] <= 950.0
    assert _r4_cut_margin_guard(q_full, cache, "olefin", False, 0.90, 0.90, 0.60, 0.75, 0.30, 1.0, True, 0.10) is False
    assert _r4_cut_margin_guard(q_full, cache, "olefin", True, 0.95, 0.95, 0.15, 0.10, 0.02, 4.0, False, 0.0) is True

    # 2. Truncated query (1254-3498 cm^-1)
    y_nbr = (
        _gauss(wn, 2920.0, 15.0, 1.0)
        + _gauss(wn, 2852.0, 12.0, 0.70)
        + _gauss(wn, 2237.0, 10.0, 0.45)
        + _gauss(wn, 1445.0, 14.0, 0.45)
    )
    y_nbr[(wn < 1254.0) | (wn > 3498.0)] = np.nan
    q_nbr = _prepare_query(wn, y_nbr, cache)
    assert q_nbr is not None and q_nbr["q_wn_min"] > 950.0

    # FP rejection: sub1 >= 0.58 rejects non-mineral
    assert _r4_cut_margin_guard(q_nbr, cache, "polyamide", False, 0.78, 0.65, 0.30, 0.70, 0.02, 2.5, False, 0.0) is True
    # FP rejection: veto cascade with low z_q and pfp >= 0.08 rejects
    assert _r4_cut_margin_guard(q_nbr, cache, "vinylester", False, 0.88, 0.86, 0.33, 0.37, 0.12, 1.10, True, 0.09) is True
    # Clean polyamide veto-cascade with low pfp (< 0.08) stays accepted
    assert _r4_cut_margin_guard(q_nbr, cache, "polyamide", False, 0.88, 0.86, 0.25, 0.50, 0.02, 1.15, True, 0.08) is False
    # FP rejection: truncated olefin with unexplained positive peak residual pfp >= 0.18 rejects
    assert _r4_cut_margin_guard(q_nbr, cache, "olefin", False, 0.97, 0.98, 0.16, 0.10, 0.19, 2.5, False, 0.0) is True
    assert _r4_cut_margin_guard(q_nbr, cache, "olefin", False, 0.97, 0.98, 0.16, 0.10, 0.05, 2.5, False, 0.0) is False
    # Mineral is untouched
    assert _r4_cut_margin_guard(q_nbr, cache, "mineral", False, 0.75, 0.65, 0.50, 0.75, 0.20, 1.5, False, 0.0) is False

    # High-precision TP recovery: clean low-residual NBR (diene with nitrile 2237, low OH) recovers
    assert _r4_cut_margin_guard(q_nbr, cache, "diene", True, 0.94, 0.90, 0.25, 0.35, 0.08, 2.30, False, 0.0) is False
    # Hydrated OOD-like diene (OH >= 0.08) stays abstained
    y_nbr_oh = y_nbr.copy()
    y_nbr_oh += np.where(np.isfinite(y_nbr_oh), _gauss(wn, 3350.0, 60.0, 0.25), 0.0)
    q_nbr_oh = _prepare_query(wn, y_nbr_oh, cache)
    assert q_nbr_oh is not None
    assert _r4_cut_margin_guard(q_nbr_oh, cache, "diene", True, 0.94, 0.90, 0.25, 0.35, 0.08, 2.30, False, 0.0) is True

    # Carbonyl-bearing EVA must NOT recover as olefin
    y_eva = (
        _gauss(wn, 2920.0, 15.0, 1.0)
        + _gauss(wn, 2852.0, 12.0, 0.75)
        + _gauss(wn, 1738.0, 12.0, 0.35)
        + _gauss(wn, 1465.0, 12.0, 0.45)
    )
    y_eva[(wn < 1254.0) | (wn > 3498.0)] = np.nan
    q_eva = _prepare_query(wn, y_eva, cache)
    assert q_eva is not None
    assert _r4_cut_margin_guard(q_eva, cache, "olefin", True, 0.96, 0.97, 0.16, 0.10, 0.04, 3.0, False, 0.0) is True
