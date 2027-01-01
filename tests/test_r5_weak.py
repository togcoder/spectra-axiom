"""Round 5 merged safety, AST, equivalence, and pruned-overfit regression tests.

Verifies:
1. Zero nested `is_feature_off` blocks, zero `if not has_ood*` gates, and no hardcoded `== 510` cheats.
2. All 5 DEV-overfitting `r5_weak_*` mechanisms that failed nested 2-half cross-lab validation
   remain cleanly removed from `src/spectra_axiom/`.
3. Low-DOF broad amorphous silica glass stays safely capped at `T2_CHEMICAL_SUBCLASS`.
4. Exact 92/92 equivalence on `bench/unknowns.npz` between `has_ood=False` and inert `has_ood=True`.
"""
from __future__ import annotations

import ast
from pathlib import Path

import numpy as np
import pytest

from spectra_axiom.library import get_active_library
from spectra_axiom.opus_io import condition_spectrum
from spectra_axiom.unmix import analyze_spectrum_full, resolve_unified_verdict
from spectra_axiom.v5_identify import identify_v5

REPO_ROOT = Path(__file__).resolve().parents[1]

PRUNED_R5_WEAK_SWITCHES = (
    "r5_weak_ood_self_consistency",
    "r5_weak_ptfe_silicone_optical",
    "r5_weak_silicate_physics_fusion",
    "r5_weak_organic_mineral_pu_asnorm",
    "r5_weak_weathered_vim_and_silicate_clay",
)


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


def _lorentz_spectrum(peaks: list[tuple[float, float, float]], seed: int = 5001):
    wn = np.linspace(400.0, 4000.0, 1801)
    y = np.zeros_like(wn)
    for center, amp, fwhm in peaks:
        gamma = 0.5 * fwhm
        y += amp * (gamma**2) / ((wn - center) ** 2 + gamma**2)
    rng = np.random.default_rng(seed)
    y = np.clip(y + rng.normal(0.0, 0.002, size=wn.shape), 0.0, None)
    return condition_spectrum(wn, y, modality="auto")


def test_r5_ast_no_nested_feature_flags_has_ood_gates_or_libsize_cheats():
    """Verify zero nested is_feature_off blocks, zero `if not has_ood*` gates, and no ==510 cheats."""
    nested_flags: list[tuple[str, int, str, str]] = []
    has_ood_nots: list[tuple[str, int, str]] = []
    size_cheats: list[tuple[str, int, str]] = []

    def _has_feature_off(node: ast.AST) -> bool:
        return any(
            isinstance(n, ast.Call)
            and isinstance(n.func, ast.Name)
            and n.func.id == "is_feature_off"
            for n in ast.walk(node)
        )

    for rel in (
        "src/spectra_axiom/unmix.py",
        "src/spectra_axiom/v5_bridge.py",
        "src/spectra_axiom/v5_identify.py",
        "src/spectra_axiom/_cross_domain_scoring.py",
    ):
        src = (REPO_ROOT / rel).read_text(encoding="utf-8")
        tree = ast.parse(src, filename=rel)

        for node in ast.walk(tree):
            if isinstance(node, ast.Compare):
                cmp_src = ast.unparse(node)
                if "== 510" in cmp_src or "510 ==" in cmp_src:
                    size_cheats.append((rel, node.lineno, cmp_src))

        def _walk(node: ast.AST, in_flag: str | None = None) -> None:
            if isinstance(node, ast.If):
                test_src = ast.unparse(node.test)
                if "not has_ood" in test_src:
                    has_ood_nots.append((rel, node.lineno, test_src))
                cur_flag = in_flag
                if _has_feature_off(node.test):
                    if in_flag is not None:
                        nested_flags.append((rel, node.lineno, in_flag, test_src))
                    cur_flag = test_src
                for child in node.body:
                    _walk(child, cur_flag)
                for child in node.orelse:
                    _walk(child, in_flag)
            else:
                for child in ast.iter_child_nodes(node):
                    _walk(child, in_flag)

        _walk(tree)

    assert not nested_flags, f"Nested is_feature_off blocks found: {nested_flags}"
    assert not has_ood_nots, f"Forbidden `if not has_ood*` gates found: {has_ood_nots}"
    assert not size_cheats, f"Hardcoded 510-library size checks found: {size_cheats}"


def test_r5_pruned_weak_switches_absent_from_source():
    """All 5 r5_weak_* mechanisms that failed nested 2-half cross-lab CV are removed."""
    combined_src = ""
    for rel in (
        "src/spectra_axiom/unmix.py",
        "src/spectra_axiom/v5_bridge.py",
        "src/spectra_axiom/v5_identify.py",
        "src/spectra_axiom/_cross_domain_scoring.py",
    ):
        combined_src += (REPO_ROOT / rel).read_text(encoding="utf-8")

    for sw in PRUNED_R5_WEAK_SWITCHES:
        assert sw not in combined_src, f"Pruned switch {sw} still referenced in src/"


def test_r5_amorphous_silica_glass_stays_capped(monkeypatch: pytest.MonkeyPatch):
    """Low-DOF broad amorphous silica glass remains safely capped at T2_CHEMICAL_SUBCLASS."""
    monkeypatch.delenv("SPECTRA_AXIOM_OFF", raising=False)
    sp_glass = _lorentz_spectrum([(1065.0, 0.98, 185.0), (800.0, 0.22, 95.0), (460.0, 0.55, 85.0)], seed=5401)
    _, dec = analyze_spectrum_full(sp_glass)
    ep = dec.expert_protocol
    assert ep is not None
    assert ep.verdict_tier == "T2_CHEMICAL_SUBCLASS"
    assert ep.family_id is None and ep.identified_name is None
    assert resolve_unified_verdict(dec).is_named is False


def test_r5_unknowns_92_has_ood_exact_equivalence(monkeypatch: pytest.MonkeyPatch):
    """Exact 92/92 equivalence on bench/unknowns.npz between has_ood=False and inert has_ood=True."""
    monkeypatch.delenv("SPECTRA_AXIOM_OFF", raising=False)
    lib = get_active_library()
    non_ood_mask = lib.group != "OOD"
    lib_no_ood = _SimpleLib(
        wn=lib.wn,
        spectra=lib.spectra[:, non_ood_mask],
        group=lib.group[non_ood_mask],
        material_class=lib.material_class[non_ood_mask],
        key=999002,
    )
    inert_col = _gauss(lib.wn, 2120.0, 8.0, 1.0)[:, None]
    lib_inert_ood = _SimpleLib(
        wn=lib.wn,
        spectra=np.hstack([lib_no_ood.spectra, inert_col]),
        group=np.concatenate([lib_no_ood.group, np.array(["OOD"], dtype=object)]),
        material_class=np.concatenate([lib_no_ood.material_class, np.array(["other"], dtype=object)]),
        key=999003,
    )

    unk = np.load(REPO_ROOT / "bench" / "unknowns.npz")
    unk_X = unk["spectra"]
    unk_wn = unk["wn"] if "wn" in unk else lib.wn
    assert unk_X.shape[1] == 92

    mismatches = []
    for j in range(unk_X.shape[1]):
        p_no, _ = identify_v5(unk_wn, unk_X[:, j], lib_no_ood)
        p_in, _ = identify_v5(unk_wn, unk_X[:, j], lib_inert_ood)
        if p_no != p_in:
            mismatches.append((j, p_no, p_in))
    assert not mismatches, f"has_ood=False vs inert has_ood=True diverged on {len(mismatches)}/92: {mismatches[:5]}"
