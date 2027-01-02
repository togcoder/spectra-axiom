"""Unit tests for the locked Round 7 open-source adhesives/blends/rubbers/phthalates benchmark."""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np

from spectra_axiom import library as lib_mod

REPO_ROOT = Path(__file__).resolve().parents[1]
MANIFEST_PATH = REPO_ROOT / "bench" / "adhesives_blends_manifest.json"
FORBIDDEN_TOKENS = (
    "adamopoulou", "carvalho", "hpu", "microplastix", "nrel", "pslc", "rruff",
    "sukumaran", "swgdrug", "granek", "teague", "scipoly", "primpke", "davidson",
    "kozloski", "flopp", "moore", "kimmel", "gicquel", "openspecy",
)


def test_manifest_schema_and_licensing():
    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    assert manifest["schema_version"] == "r7.adhesives_blends.v1"
    assert manifest["anti_leakage_threshold_r"] <= 0.992
    sources = manifest["sources"]
    samples = manifest["samples"]
    assert len(sources) >= 8
    assert len(samples) >= 100

    # Verify non-bundling flags on NC / copyrighted datasets
    assert sources["zen21993883"]["license"] == "CC BY-NC 4.0"
    assert sources["zen21993883"]["bundling_status"] == "unbundled-test-only"
    assert sources["nist_srd69"]["bundling_status"] == "unbundled-test-only"

    # Every source has sha256 hashes and every sample references a valid source
    for sid, spec in sources.items():
        assert "license" in spec and spec["license"]
        if "files" in spec:
            assert len(spec["files"]) > 0
            for fmeta in spec["files"].values():
                assert len(fmeta["sha256"]) == 64
                assert fmeta["url"].startswith("https://")
        else:
            assert len(spec["sha256"]) == 64
            assert spec["url"].startswith("https://")

    seen_ids = set()
    cats = set()
    for s in samples:
        assert s["id"] not in seen_ids
        seen_ids.add(s["id"])
        assert s["source_id"] in sources
        assert "ABSTAIN" in s["accept_groups"]
        cats.add(s["category"])
    assert {"phthalate_plasticizer", "monomer_adhesive", "rubber_tackifier_wax", "blend_lacquer_coating"} <= cats


def test_zero_overlap_with_shipped_library_or_forbidden_labs():
    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    lib_mod.reset()
    ship = lib_mod.get_active_library()
    ship_sids = {str(x).lower() for x in ship.source_id}

    raw_text = MANIFEST_PATH.read_text(encoding="utf-8").lower()
    for tok in FORBIDDEN_TOKENS:
        assert tok not in raw_text, f"Forbidden lab token found in manifest: {tok}"

    for sid, spec in manifest["sources"].items():
        doi_tail = str(spec.get("doi", "")).split("/")[-1].lower()
        assert sid.lower() not in ship_sids
        for sh in ship_sids:
            if doi_tail and doi_tail.startswith("zenodo."):
                rec = doi_tail.split(".")[-1]
                assert rec not in sh, f"Zenodo record {rec} overlaps shipped library source_id {sh}"


def test_no_nc_or_nist_spectra_bundled_in_repo():
    data_dir = REPO_ROOT / "src" / "spectra_axiom" / "data"
    for p in data_dir.rglob("*"):
        nm = p.name.lower()
        assert "infra_art" not in nm and "nist" not in nm and not nm.endswith(".jdx")
    bench_dir = REPO_ROOT / "bench"
    for p in bench_dir.rglob("*"):
        assert not p.name.lower().endswith((".jdx", ".dx"))


def test_bench_parsers_synthetic():
    import sys
    sys.path.insert(0, str(REPO_ROOT / "bench"))
    import adhesives_blends_bench as abb

    jdx = (
        "##TITLE=Synthetic\n"
        "##XUNITS=1/CM\n"
        "##YUNITS=TRANSMITTANCE\n"
        "##DELTAX=10\n"
        "##XYDATA=(X++(Y..Y))\n"
        "1000 50.0 25.0 10.0\n"
        "##END=\n"
    )
    wn, y = abb.parse_jdx_text(jdx)
    assert np.allclose(wn, [1000.0, 1010.0, 1020.0])
    assert np.allclose(y, [-np.log10(0.5), -np.log10(0.25), -np.log10(0.1)], atol=1e-4)

    eu_txt = "4000,0;0,12\n3998,0;0,25\n"
    wn2, y2 = abb.parse_xy_text(eu_txt, eu_comma=True)
    assert np.allclose(wn2, [4000.0, 3998.0])
    assert np.allclose(y2, [0.12, 0.25])
