"""Round 5 Target 3 (round5/simplify) regression & invariant tests.

Verifies:
1. The empirically redundant standalone post-ViM `r3_unexplained_peak_veto`
   (`bidir_peak_accountability`) gate has been removed from `_identify_from_query`,
   while `_check_group_physics` retains the toggle asserted by `tests/test_r3_unknown.py`.
2. Every kept R2, R3, R4, and core switch across the 4 owned modules remains
   present and toggles cleanly via `SPECTRA_AXIOM_OFF`.
3. AST audit across `v5_identify.py`, `unmix.py`, `_cross_domain_scoring.py`, and
   `v5_bridge.py`: zero nested `is_feature_off(...)` blocks, zero `if not has_ood*`
   threshold gates, and zero hardcoded `== 510` library-size checks.
4. Exact 92/92 equivalence between `has_ood=False` and inert `has_ood=True` on
   `bench/unknowns.npz` (both full-range and truncated >= 1000 cm^-1).
"""
from __future__ import annotations

import ast
import inspect
from pathlib import Path
import numpy as np
import pytest

from spectra_axiom import _cross_domain_scoring as cds
from spectra_axiom import library as lib_mod
from spectra_axiom import unmix
from spectra_axiom import v5_bridge
from spectra_axiom import v5_identify as v5

REPO_ROOT = Path(__file__).resolve().parents[1]

OWNED_MODULES = [
    "src/spectra_axiom/unmix.py",
    "src/spectra_axiom/v5_identify.py",
    "src/spectra_axiom/_cross_domain_scoring.py",
    "src/spectra_axiom/v5_bridge.py",
]

KEPT_R2_R3_R4_AND_CORE_SWITCHES = [
    # Round 2 load-bearing
    "ric_emsc",
    "peak_constellation",
    "prune_single_lab_rules",
    "vim_residual_ood",
    "cut_climb_rlap",
    # Round 3 load-bearing
    "r3_required_band_veto",
    "r3_asnorm_cohort",
    "r3_mahavar_subspace_ood",
    # Round 4 load-bearing
    "r4_unknown_margin",
    "r4_cut_margin_guard",
    "r4_factory_decision_fix",
    "r4_factory_fallback_vetting",
    # Core / report switches
    "unified_verdict",
    "v5_identify",
    "v5_mix",
    "mix_promote",
    "evidence_bands",
]


def test_r5_simplify_standalone_unexplained_peak_gate_removed():
    """Standalone post-ViM r3_unexplained_peak_veto gate is gone from _identify_from_query."""
    fn_src = inspect.getsource(v5._identify_from_query)
    assert 'is_feature_off("r3_unexplained_peak_veto")' not in fn_src
    assert "is_feature_off('r3_unexplained_peak_veto')" not in fn_src
    # _check_group_physics retains the test-locked toggle for tests/test_r3_unknown.py
    phys_src = inspect.getsource(v5._check_group_physics)
    assert 'is_feature_off("r3_unexplained_peak_veto")' in phys_src


def test_r5_simplify_kept_switches_present_and_toggleable(monkeypatch):
    """Every kept R2/R3/R4/core switch exists in owned modules and toggles via SPECTRA_AXIOM_OFF."""
    combined = "\n".join((REPO_ROOT / rel).read_text(encoding="utf-8") for rel in OWNED_MODULES)
    for sw in KEPT_R2_R3_R4_AND_CORE_SWITCHES:
        assert f'"{sw}"' in combined or f"'{sw}'" in combined, f"Missing kept switch: {sw}"
        monkeypatch.delenv("SPECTRA_AXIOM_OFF", raising=False)
        assert lib_mod.is_feature_off(sw) is False
        monkeypatch.setenv("SPECTRA_AXIOM_OFF", sw)
        assert lib_mod.is_feature_off(sw) is True
    monkeypatch.delenv("SPECTRA_AXIOM_OFF", raising=False)


def test_r5_simplify_ast_invariants():
    """Zero nested is_feature_off blocks, zero `if not has_ood*` gates, zero ==510 checks."""
    def _has_feature_off(node: ast.AST) -> bool:
        return any(
            isinstance(n, ast.Call)
            and isinstance(n.func, ast.Name)
            and n.func.id == "is_feature_off"
            for n in ast.walk(node)
        )

    def _has_not_has_ood(node: ast.AST) -> bool:
        for n in ast.walk(node):
            if (
                isinstance(n, ast.UnaryOp)
                and isinstance(n.op, ast.Not)
                and isinstance(n.operand, ast.Name)
                and n.operand.id.startswith("has_ood")
            ):
                return True
        return False

    nested_flags: list[str] = []
    ood_gates: list[str] = []
    lib510_cheats: list[str] = []

    for rel in OWNED_MODULES:
        src = (REPO_ROOT / rel).read_text(encoding="utf-8")
        tree = ast.parse(src, filename=rel)
        for node in ast.walk(tree):
            if isinstance(node, ast.If):
                if _has_not_has_ood(node.test):
                    ood_gates.append(f"{rel}:{node.lineno}")
                if _has_feature_off(node.test):
                    for child in node.body + node.orelse:
                        for sub in ast.walk(child):
                            if _has_feature_off(sub):
                                nested_flags.append(f"{rel}:{node.lineno}->{getattr(sub, 'lineno', '?')}")
            if isinstance(node, ast.Compare):
                vals = [node.left, *node.comparators]
                if any(isinstance(v, ast.Constant) and v.value == 510 for v in vals):
                    lib510_cheats.append(f"{rel}:{node.lineno}")

    assert not nested_flags, f"Nested is_feature_off blocks found: {nested_flags}"
    assert not ood_gates, f"`if not has_ood*` gates found: {ood_gates}"
    assert not lib510_cheats, f"Hardcoded 510 library-size checks found: {lib510_cheats}"


def test_r5_simplify_unknowns_92_exact_has_ood_equivalence(monkeypatch):
    """Exact 92/92 equivalence between has_ood=False and inert has_ood=True on bench/unknowns.npz."""
    monkeypatch.delenv("SPECTRA_AXIOM_OFF", raising=False)
    base_lib = lib_mod.get_active_library()
    assert base_lib is not None

    unk_path = REPO_ROOT / "bench" / "unknowns.npz"
    if not unk_path.exists():
        pytest.skip("bench/unknowns.npz not present")

    data = np.load(unk_path, allow_pickle=True)
    wn = data["wn"].astype(np.float64)
    S = data["spectra"].astype(np.float64)
    assert S.shape[1] == 92

    # Build inert OOD-augmented library with zero-norm OOD column (has_ood=True, inert score)
    class _LibCopy:
        pass

    def _clone_subset(lib_obj, keep_mask, add_inert_ood: bool, key_offset: int):
        c = _LibCopy()
        c.wn = np.array(lib_obj.wn, copy=True)
        sp = lib_obj.spectra[:, keep_mask]
        gr = lib_obj.group[keep_mask]
        mc = lib_obj.material_class[keep_mask]
        sr = lib_obj.source_id[keep_mask]
        ins = lib_obj.instrument[keep_mask]
        sn = lib_obj.spectrum_name[keep_mask]
        if add_inert_ood:
            z_col = np.zeros((sp.shape[0], 1), dtype=sp.dtype)
            sp = np.hstack([sp, z_col])
            gr = np.concatenate([gr, np.array(["OOD"], dtype=object)])
            mc = np.concatenate([mc, np.array(["inert_ood"], dtype=object)])
            sr = np.concatenate([sr, np.array(["inert_ood"], dtype=object)])
            ins = np.concatenate([ins, np.array(["inert_ood"], dtype=object)])
            sn = np.concatenate([sn, np.array(["inert_ood"], dtype=object)])
        c.spectra, c.group, c.material_class = sp, gr, mc
        c.source_id, c.instrument, c.spectrum_name = sr, ins, sn
        c.key = int(lib_obj.key) + key_offset
        return c

    non_ood = np.asarray([str(g) != "OOD" for g in base_lib.group], dtype=bool)
    lib_no_ood = _clone_subset(base_lib, non_ood, add_inert_ood=False, key_offset=888888)
    lib_inert = _clone_subset(base_lib, non_ood, add_inert_ood=True, key_offset=999999)
    cache_no_ood = v5._build_cache(lib_no_ood)
    cache_inert = v5._build_cache(lib_inert)
    assert cache_no_ood["ood_rows"].size == 0
    assert cache_inert["ood_rows"].size == 1

    mismatches_full = 0
    mismatches_cut = 0
    cut_mask = wn >= 1000.0
    wn_cut = wn[cut_mask]
    for i in range(S.shape[1]):
        yi = S[:, i]
        p0, c0 = v5.identify_v5(wn, yi, lib_no_ood)
        p1, c1 = v5.identify_v5(wn, yi, lib_inert)
        if p0 != p1 or abs(c0 - c1) > 1e-9:
            mismatches_full += 1
        pc0, cc0 = v5.identify_v5(wn_cut, yi[cut_mask], lib_no_ood)
        pc1, cc1 = v5.identify_v5(wn_cut, yi[cut_mask], lib_inert)
        if pc0 != pc1 or abs(cc0 - cc1) > 1e-9:
            mismatches_cut += 1

    assert mismatches_full == 0, f"Full-range has_ood mismatches: {mismatches_full}/92"
    assert mismatches_cut == 0, f"Truncated has_ood mismatches: {mismatches_cut}/92"


def test_r5_simplify_shared_residual_helpers_and_unmix_helpers():
    """Shared residual-peak helpers and unmix verdict fusion helpers execute cleanly."""
    wn = np.linspace(550.0, 3800.0, 800)
    ref = np.exp(-0.5 * ((wn - 1460.0) / 15.0) ** 2) + 0.8 * np.exp(-0.5 * ((wn - 2918.0) / 18.0) ** 2)
    q_match = ref.copy()
    q_extra = ref + 0.9 * np.exp(-0.5 * ((wn - 1735.0) / 14.0) ** 2)
    mask = np.ones_like(wn)

    ok1, mr1 = cds._check_residual_veto(q_match, mask, ref[:, None], mask[:, None], wn, 0.005)
    ok2, mr2 = cds._check_residual_veto(q_extra, mask, ref[:, None], mask[:, None], wn, 0.005)
    assert ok1 is True and mr1 == 0.0
    assert ok2 is False and mr2 > 0.5

    vok1, vmr1, qo1, dl1, nfg1, nfp1 = cds._vim_residual_check(q_match, mask, ref[:, None], mask[:, None], wn, 0.005)
    vok2, vmr2, qo2, dl2, nfg2, nfp2 = cds._vim_residual_check(q_extra, mask, ref[:, None], mask[:, None], wn, 0.005)
    assert vok1 is True and nfg1 == 0 and nfp1 == 0 and qo1 < 1e-6
    assert vok2 is False and nfg2 >= 1 and abs(vmr2 - mr2) < 1e-9
    assert hasattr(unmix, "_apply_v5_engines") and hasattr(v5_bridge, "run_v5_engines")
