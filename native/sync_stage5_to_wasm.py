#!/usr/bin/env python3
"""Single-source-of-truth exporter from Python Stage 5 Ontology -> C11/WASM & Browser Studio.

Serializes:
  1. All 50 canonical Stage 5 spectroscopic archetypes (mandatory/supporting/forbidden bands)
  2. Default Plant Provenance Advisory rules (Section B taxonomy)
into:
  - Contiguous flat arrays for `sa_stage5_score_archetypes` (C11 / WebAssembly)
  - Embedded JSON payload inside `web/spectra-axiom-studio.html` between sync markers
"""

from __future__ import annotations

import json
from pathlib import Path
import sys
from typing import Any

import numpy as np

REPO_ROOT = Path(__file__).resolve().parent.parent
SRC_DIR = REPO_ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from spectra_axiom.plant_provenance import build_default_plant_provenance_taxonomy  # noqa: E402
from spectra_axiom.spectroscopic_ontology import (  # noqa: E402
    SpeciesArchetype,
    build_spectroscopic_ontology,
)

MARKER_START = "/* __SPECTRA_AXIOM_STAGE5_ONTOLOGY_START__ */"
MARKER_END = "/* __SPECTRA_AXIOM_STAGE5_ONTOLOGY_END__ */"


def pack_ontology_for_c11(
    ontology: list[SpeciesArchetype] | None = None,
) -> dict[str, Any]:
    """Pack Stage 5 archetypes into contiguous NumPy arrays matching `sa_stage5_score_archetypes`."""
    ont = build_spectroscopic_ontology() if ontology is None else list(ontology)
    arch_meta: list[int] = []
    band_lo: list[float] = []
    band_hi: list[float] = []
    band_min_h: list[float] = []
    band_weight: list[float] = []
    species_ids: list[str] = []
    family_ids: list[str] = []

    for arch in ont:
        species_ids.append(arch.species_id)
        family_ids.append(arch.family_id)

        m_off = len(band_lo)
        for b in arch.mandatory_bands:
            band_lo.append(float(b.lo))
            band_hi.append(float(b.hi))
            band_min_h.append(float(b.min_rel_h))
            band_weight.append(float(b.weight))
        m_cnt = len(band_lo) - m_off

        s_off = len(band_lo)
        for b in arch.supporting_bands:
            band_lo.append(float(b.lo))
            band_hi.append(float(b.hi))
            band_min_h.append(float(b.min_rel_h))
            band_weight.append(float(b.weight))
        s_cnt = len(band_lo) - s_off

        f_off = len(band_lo)
        for b in arch.forbidden_if_pure:
            band_lo.append(float(b.lo))
            band_hi.append(float(b.hi))
            band_min_h.append(float(b.min_rel_h))
            band_weight.append(float(b.weight))
        f_cnt = len(band_lo) - f_off

        arch_meta.extend([m_off, m_cnt, s_off, s_cnt, f_off, f_cnt])

    return {
        "n_arch": len(ont),
        "n_bands": len(band_lo),
        "species_ids": species_ids,
        "family_ids": family_ids,
        "arch_meta": np.asarray(arch_meta, dtype=np.int32),
        "band_lo": np.asarray(band_lo, dtype=np.float64),
        "band_hi": np.asarray(band_hi, dtype=np.float64),
        "band_min_h": np.asarray(band_min_h, dtype=np.float64),
        "band_weight": np.asarray(band_weight, dtype=np.float64),
    }


def export_studio_payload() -> dict[str, Any]:
    """Build compact, deterministic JSON payload for `web/spectra-axiom-studio.html`."""
    ont = build_spectroscopic_ontology()
    tax = build_default_plant_provenance_taxonomy()

    archetypes = []
    for a in ont:
        archetypes.append(
            {
                "id": a.species_id,
                "fam": a.family_id,
                "en": a.name_en,
                "vi": a.name_vi,
                "m": [[round(b.lo, 1), round(b.hi, 1), round(b.min_rel_h, 3), round(b.weight, 2)] for b in a.mandatory_bands],
                "s": [[round(b.lo, 1), round(b.hi, 1), round(b.min_rel_h, 3), round(b.weight, 2)] for b in a.supporting_bands],
                "f": [[round(b.lo, 1), round(b.hi, 1), round(b.min_rel_h, 3), round(b.weight, 2)] for b in a.forbidden_if_pure],
            }
        )

    provenance = []
    for r in tax.rules:
        provenance.append(
            {
                "id": r.rule_id,
                "kw": list(r.match_species_keywords),
                "title": dict(r.hypothesis_title),
                "src": dict(r.likely_sources),
                "steps": [
                    {
                        "st": dict(st.station),
                        "act": dict(st.action),
                        "ok": dict(st.confirm_criterion),
                        "no": dict(st.falsify_criterion),
                    }
                    for st in r.verification_steps
                ],
            }
        )

    return {
        "schema_version": "spectra-axiom.stage5-wasm.v1",
        "archetype_count": len(archetypes),
        "family_count": len({a["fam"] for a in archetypes}),
        "archetypes": archetypes,
        "provenance_rules": provenance,
    }


def sync_studio_html(html_path: Path | None = None) -> tuple[int, int]:
    """Update the embedded Stage 5 ontology JSON inside `web/spectra-axiom-studio.html`."""
    target = html_path or (REPO_ROOT / "web" / "spectra-axiom-studio.html")
    text = target.read_text(encoding="utf-8")
    i0 = text.find(MARKER_START)
    i1 = text.find(MARKER_END)
    if i0 < 0 or i1 < 0 or i1 <= i0:
        raise ValueError(f"Sync markers not found in {target}")
    payload = export_studio_payload()
    js_json = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
    block = f"{MARKER_START}\nconst STAGE5_BUNDLE = {js_json};\n{MARKER_END}"
    updated = text[:i0] + block + text[i1 + len(MARKER_END) :]
    target.write_text(updated, encoding="utf-8")
    return payload["archetype_count"], len(payload["provenance_rules"])


def main(argv: list[str]) -> int:
    html_path = Path(argv[1]) if len(argv) > 1 else None
    n_arch, n_prov = sync_studio_html(html_path)
    print(f"Synced {n_arch} Stage 5 archetypes and {n_prov} Plant Provenance rules into studio HTML.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
