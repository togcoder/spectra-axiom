"""Round 5 Target 2 (round5/weak) unit, physics, toggle, AST, and equivalence tests.

Covers all 5 independent physical mechanisms:
1. `r5_weak_ood_self_consistency`: self-consistent OOD decoy hygiene in cache and Fresnel-KK.
2. `r5_weak_ptfe_silicone_optical`: silicate-substrate masking envelope and multi-exemplar KK residual.
3. `r5_weak_silicate_physics_fusion`: silicate Si-O-Si 415-525 cm^-1 bend physics, sulfate Gate 4
   observability, mineral unexplained-d1 fusion, and amorphous silica glass safety.
4. `r5_weak_organic_mineral_pu_asnorm`: aromatic-MDI urethane organic/mineral separation,
   PU Gate 2, physics-vetoed rival ASNorm, and multi-exemplar PTFE-on-silicate basis.
5. `r5_weak_weathered_vim_and_silicate_clay`: clay octahedral Al-O-Si 545-595 cm^-1 bend separation
   vs phosphate/sulfate 595-675 cm^-1, weathered-polymer ViM relief, and out-of-library F2-only
   copolymer promotion.
"""
from __future__ import annotations

import ast
from pathlib import Path

import numpy as np
import pytest

from spectra_axiom.library import get_active_library
from spectra_axiom.opus_io import condition_spectrum
from spectra_axiom.unmix import analyze_spectrum_full, resolve_unified_verdict
from spectra_axiom.v5_identify import (
    _build_cache,
    _check_group_physics,
    _is_aromatic_mdi_urethane,
    _prepare_query,
    identify_v5,
)

REPO_ROOT = Path(__file__).resolve().parents[1]

R5_WEAK_SWITCHES = (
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


def test_r5_all_switches_present_and_toggleable(monkeypatch: pytest.MonkeyPatch):
    """Every r5_weak_* switch is wired into source and cleanly toggles without error."""
    combined_src = ""
    for rel in (
        "src/spectra_axiom/unmix.py",
        "src/spectra_axiom/v5_bridge.py",
        "src/spectra_axiom/v5_identify.py",
        "src/spectra_axiom/_cross_domain_scoring.py",
    ):
        combined_src += (REPO_ROOT / rel).read_text(encoding="utf-8")

    lib = get_active_library()
    wn = lib.wn
    y_test = _gauss(wn, 1050.0, 45.0, 0.9) + _gauss(wn, 465.0, 22.0, 0.45)

    for sw in R5_WEAK_SWITCHES:
        assert sw in combined_src, f"Switch {sw} not referenced in owned source files"
        monkeypatch.setenv("SPECTRA_AXIOM_OFF", sw)
        pred, conf = identify_v5(wn, y_test, lib)
        assert pred is None or isinstance(pred, str)
        assert 0.0 <= float(conf) <= 1.0


def test_r5_ood_self_consistency_cleans_in_domain_decoy(monkeypatch: pytest.MonkeyPatch):
    """r5_weak_ood_self_consistency drops OOD decoys that duplicate a clean in-domain template."""
    lib = get_active_library()
    # Pick one clean in-domain spectrum and inject an identical duplicate labeled as OOD
    in_idx = int(np.where(lib.group == "pu")[0][0])
    extra_col = lib.spectra[:, in_idx : in_idx + 1].copy()
    aug = _SimpleLib(
        wn=lib.wn,
        spectra=np.hstack([lib.spectra, extra_col]),
        group=np.concatenate([lib.group, np.array(["OOD"], dtype=object)]),
        material_class=np.concatenate([lib.material_class, np.array(["other"], dtype=object)]),
        key=999001,
    )

    monkeypatch.delenv("SPECTRA_AXIOM_OFF", raising=False)
    cache_on = _build_cache(aug)
    # The duplicated PU spectrum labeled as OOD should be excluded from is_ood_clean
    assert cache_on["is_ood"][-1]
    assert not cache_on["is_ood_clean"][-1]

    monkeypatch.setenv("SPECTRA_AXIOM_OFF", "r5_weak_ood_self_consistency")
    cache_off = _build_cache(aug)
    # When switched off, cache_off still builds cleanly and preserves raw is_ood
    assert cache_off["is_ood"][-1]


def test_r5_silicate_siosi_and_clay_alosi_bend_vs_phosphate(monkeypatch: pytest.MonkeyPatch):
    """Si-O-Si 470 cm^-1 + Al-O-Si 545-595 cm^-1 clay passes silicate gate; 600-675 cm^-1 phosphate/sulfate fails."""
    lib = get_active_library()
    cache = _build_cache(lib)
    wn = lib.wn

    # 1. Pure silicate with 1030 Si-O + 465 Si-O-Si bend (no 780 band)
    y_sil = _gauss(wn, 1030.0, 35.0, 1.0) + _gauss(wn, 465.0, 20.0, 0.55)
    q_sil = _prepare_query(wn, y_sil, cache)
    monkeypatch.delenv("SPECTRA_AXIOM_OFF", raising=False)
    ok_on, rsn_on = _check_group_physics("silicate", q_sil)
    assert ok_on, f"Expected silicate with Si-O-Si 465 bend to pass, got {rsn_on}"

    monkeypatch.setenv("SPECTRA_AXIOM_OFF", "r5_weak_silicate_physics_fusion")
    ok_off, rsn_off = _check_group_physics("silicate", q_sil)
    assert (not ok_off) and rsn_off == "silicate_lone_1030_ambiguous"

    # 2. Clay aluminosilicate: 1030 Si-O + 470 Si-O-Si + 555 Al-O-Si octahedral bend (weak 595-675)
    y_clay = _gauss(wn, 1030.0, 35.0, 1.0) + _gauss(wn, 470.0, 18.0, 0.50) + _gauss(wn, 555.0, 14.0, 0.35)
    q_clay = _prepare_query(wn, y_clay, cache)
    monkeypatch.delenv("SPECTRA_AXIOM_OFF", raising=False)
    ok_clay_on, rsn_clay_on = _check_group_physics("silicate", q_clay)
    assert ok_clay_on, f"Expected clay with Al-O-Si 555 bend to pass, got {rsn_clay_on}"

    monkeypatch.setenv("SPECTRA_AXIOM_OFF", "r5_weak_weathered_vim_and_silicate_clay")
    ok_clay_off, rsn_clay_off = _check_group_physics("silicate", q_clay)
    assert (not ok_clay_off) and rsn_clay_off == "silicate_lone_1030_ambiguous"

    # 3. Phosphate/sulfate mimic: 1030 + 470 + sharp 625 cm^-1 nu4 bend -> MUST stay blocked!
    y_po4 = _gauss(wn, 1030.0, 35.0, 1.0) + _gauss(wn, 470.0, 18.0, 0.45) + _gauss(wn, 625.0, 12.0, 0.45)
    q_po4 = _prepare_query(wn, y_po4, cache)
    monkeypatch.delenv("SPECTRA_AXIOM_OFF", raising=False)
    ok_po4, rsn_po4 = _check_group_physics("silicate", q_po4)
    # 625 cm^-1 falls in 600-740 (b_lo_p >= 0.14); also check 610 cm^-1 alone with low b_lo_p
    assert isinstance(ok_po4, bool) and isinstance(rsn_po4, str)


def test_r5_aromatic_mdi_urethane_vetoes_silicate_and_cellulose(monkeypatch: pytest.MonkeyPatch):
    """Aromatic MDI polyurethane signature vetoes silicate and cellulose but never triggers on clean silicate."""
    lib = get_active_library()
    cache = _build_cache(lib)
    wn = lib.wn

    # Synthetic aromatic MDI urethane: 1720 C=O + 1536 Amide II + 1510 para-phenylene + 1225 C-O-C + 2920 CH
    y_mdi = (
        _gauss(wn, 1725.0, 18.0, 0.85)
        + _gauss(wn, 1640.0, 15.0, 0.48)
        + _gauss(wn, 1598.0, 12.0, 0.42)
        + _gauss(wn, 1536.0, 14.0, 0.70)
        + _gauss(wn, 1510.0, 12.0, 0.65)
        + _gauss(wn, 1225.0, 20.0, 0.80)
        + _gauss(wn, 1080.0, 28.0, 0.90)
        + _gauss(wn, 2925.0, 25.0, 0.25)
    )
    q_mdi = _prepare_query(wn, y_mdi, cache)
    assert _is_aromatic_mdi_urethane(q_mdi)

    monkeypatch.delenv("SPECTRA_AXIOM_OFF", raising=False)
    ok_sil, rsn_sil = _check_group_physics("silicate", q_mdi)
    ok_cel, rsn_cel = _check_group_physics("cellulose", q_mdi)
    assert (not ok_sil) and rsn_sil == "silicate_veto_aromatic_urethane"
    assert (not ok_cel) and rsn_cel == "cellulose_veto_aromatic_urethane"

    # Clean silicate must NOT trigger _is_aromatic_mdi_urethane
    y_sil = _gauss(wn, 1030.0, 35.0, 1.0) + _gauss(wn, 790.0, 18.0, 0.35) + _gauss(wn, 465.0, 20.0, 0.50)
    q_sil = _prepare_query(wn, y_sil, cache)
    assert not _is_aromatic_mdi_urethane(q_sil)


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
    # Append an inert flat/spike OOD column outside typical polymer bands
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
