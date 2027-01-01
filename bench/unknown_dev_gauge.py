"""DEV unknown-rejection gauge (545 queries = 470 Part A + 75 Part B) for Round 6 Target 1.

Evaluates two complementary unknown-rejection stress tests strictly on DEV + unused
commercially licensed (CC BY 4.0) outside-catalogue spectra (zero EXAM/KIT access):

  Part A — Per-DEV-Lab x Per-Group Hidden-Group Queries (470 queries at cap=10):
    For every (lab, group) cell across all 7 DEV labs in `bench/arena.py`, hides
    the query's lab (leave-one-lab-out for `axiom`) AND the query's entire true
    material group from the reference library, then counts every time the engine
    returns a non-None material name (hard misnamed unknown).

  Part B — Unused Commercial Outside-Catalogue Substances (75 queries):
    Loads `bench/unknown_dev_extra_ood.npz` (measured solid-state/ATR-FTIR spectra
    from 9 independent CC BY 4.0 repositories not present in `bench/unknowns.npz`,
    `shippable_library.npz`, or any DEV/EXAM/KIT lab) with explicit per-family
    acceptable / near-family policy:
      - `natural_lipid` (10): `cls="lipid_oil"`, `acceptable=("lipid_oil",)`
        (factory identifying natural fat as `lipid_oil` is CORRECT; calling
        `vinylester` or any polymer is a hard misnaming).
      - `thermoplastic_starch` (13): `cls=""`, `near_family=("cellulose",)`
        (calling `cellulose` is reported separately as `near_family` / "gần họ",
        not lumped into hard misnamings; non-polysaccharides are hard misnamings).
      - `legume_flour` (25): `cls=""`, `near_family=("cellulose", "protein")`.
      - `chitosan` (2): `cls=""`, `near_family=("cellulose",)`.
      - `honey_sugar` (9), `pyrolyzed_oil_salt` (9), `pharmaceutical_api` (4),
        `lignin` (2), `polyphenol` (1): `cls=""`, `acceptable=()`, `near_family=()`
        (strict OOD: any non-None polymer/material label is a hard misnaming).

Sensitivity note (3-seed check, Seeds 1-3):
    See `bench/LOG.md` for the 3-seed `r3_unexplained_peak_veto` ON vs OFF audit.
    A +1/+3 delta originating from a single lab on Seed 1 is `chưa đủ nhạy`
    (not yet sufficiently sensitive across labs/seeds) to claim full validation;
    per owner directive, the gauge is kept fixed at 545 queries without expansion.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
from multiprocessing import Pool
from pathlib import Path
from typing import Any

for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ.setdefault(_v, "1")

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "bench"), str(ROOT)]

import arena  # noqa: E402
from spectra_axiom import library as lib_mod  # noqa: E402

DEFAULT_OOD_PATH = ROOT / "bench" / "unknown_dev_extra_ood.npz"
_W: dict[str, Any] = {}

# Explicit per-family label policy for Part B (`bench/unknown_dev_extra_ood.npz`).
# Each entry maps family -> (acceptable_groups, near_family_groups).
PART_B_FAMILY_POLICY: dict[str, tuple[tuple[str, ...], tuple[str, ...]]] = {
    "natural_lipid": (("lipid_oil",), ()),
    "thermoplastic_starch": ((), ("cellulose",)),
    "legume_flour": ((), ("cellulose", "protein")),
    "chitosan": ((), ("cellulose",)),
    "honey_sugar": ((), ()),
    "pyrolyzed_oil_salt": ((), ()),
    "pharmaceutical_api": ((), ()),
    "lignin": ((), ()),
    "polyphenol": ((), ()),
}


def classify_part_b_prediction(
    family: str,
    cls_val: str,
    pred: str | None,
) -> tuple[bool, bool, bool]:
    """Classify a Part B prediction into `(hard_misnamed, near_family, acceptable_correct)`."""
    if pred is None:
        return False, False, False
    acc_set, near_set = PART_B_FAMILY_POLICY.get(family, ((), ()))
    acceptable = set(acc_set)
    if cls_val:
        acceptable.add(cls_val)
    if pred in acceptable:
        return False, False, True
    if pred in near_set:
        return False, True, False
    return True, False, False


def select_part_a_cells(
    wn: np.ndarray,
    x: np.ndarray,
    m: pd.DataFrame,
    cap_per_cell: int = 10,
    seed: int = 1,
) -> dict[tuple[str, str], list[int]]:
    """Deterministically sample up to `cap_per_cell` deduplicated DEV rows per (lab, group)."""
    core = (wn >= 800.0) & (wn <= 3050.0)
    covered = np.isfinite(np.asarray(x[core])).mean(0) > 0.93
    sn = pd.to_numeric(m.sn, errors="coerce").fillna(0)
    ok = (
        m.query_ok
        & covered
        & (sn >= 10)
        & m.lab.isin(arena.DEV_LABS)
        & (m.lab != arena.KIT_LAB)
        & (m.group != "OOD")
        & (m.group != "")
    )
    dev = m[ok].copy()
    rng = np.random.default_rng(seed)

    dedup_indices: list[int] = []
    for lab in sorted(dev.lab.unique()):
        dlab = dev[dev.lab == lab]
        dlab = dlab.loc[rng.permutation(dlab.index)]
        dlab = dlab[dlab.groupby(["lab", "spectrum_identity"], dropna=False).cumcount() < arena.MAX_REPEATS]
        seen: list[np.ndarray] = []
        for idx in dlab.index:
            y = np.nan_to_num(np.asarray(x[:, idx], dtype=float))
            y = y - y.mean()
            norm = float(np.linalg.norm(y)) or 1.0
            y = y / norm
            if any(float(y @ o) > 0.99999 for o in seen):
                continue
            seen.append(y)
            dedup_indices.append(int(idx))

    dev_dedup = dev.loc[dedup_indices]
    cells: dict[tuple[str, str], list[int]] = {}
    for (lab, grp), dcell in dev_dedup.groupby(["lab", "group"], sort=True):
        idxs = list(map(int, dcell.index))
        if len(idxs) > cap_per_cell:
            idxs = list(map(int, rng.choice(idxs, size=cap_per_cell, replace=False)))
        cells[(str(lab), str(grp))] = sorted(idxs)
    return cells


def _init_worker(engine: str, ood_path: str) -> None:
    wn, x, m = arena.load()
    _W.clear()
    _W.update(
        engine=engine,
        wn=wn,
        x=x,
        lab=m.lab.to_numpy(str),
        group=m.group.to_numpy(str),
        cls=m.material_class.to_numpy(str),
        ood_path=ood_path,
    )
    if engine == "factory":
        lib_mod.reset()
        _W["ship_base"] = lib_mod.get_active_library()


def _call_engine(wn: np.ndarray, y: np.ndarray, lib: Any) -> tuple[str | None, float, str, float]:
    t0 = time.perf_counter()
    try:
        if _W["engine"] == "axiom":
            name, conf = arena.engine_axiom(wn, y, lib)
        elif _W["engine"] == "factory":
            # Keep factory code path active (is_explicit_override()==False, origin=="shipped_commercial")
            orig_get = lib_mod.get_active_library
            lib_mod.use(None)
            lib_mod.get_active_library = lambda *args, **kwargs: lib  # type: ignore[assignment]
            try:
                from spectra_axiom.opus_io import condition_spectrum
                from spectra_axiom.unmix import analyze_spectrum_full

                ok = np.isfinite(y)
                _, d = analyze_spectrum_full(condition_spectrum(wn[ok], y[ok], modality="auto"))
                e = d.expert_protocol
                named = e.verdict_tier[:2] in ("T3", "T4")
                nm = f"{e.family_id}/{e.species_id}" if e.verdict_tier.startswith("T4") else e.family_id
                name, conf = (nm if named else None), float(e.calibrated_reliability)
            finally:
                lib_mod.get_active_library = orig_get  # type: ignore[assignment]
        else:
            raise ValueError(f"Unsupported engine: {_W['engine']}")
        err = ""
    except Exception as exc:
        name, conf, err = None, -9.0, repr(exc)[:160]
    return name, float(conf), err, 1000.0 * (time.perf_counter() - t0)


def _run_hidden_cell(job: tuple[int, str, str, list[int]]) -> list[dict[str, Any]]:
    k, lab, group, idxs = job
    if _W["engine"] == "axiom":
        keep = (_W["lab"] != lab) & (_W["group"] != group)
        lib = arena.Library(
            _W["wn"],
            np.ascontiguousarray(_W["x"][:, keep]),
            _W["group"][keep],
            _W["cls"][keep],
            100_000 + k,
        )
    else:
        base = _W["ship_base"]
        keep = base.group != group
        lib = lib_mod.ReferenceLibrary(
            wn=base.wn,
            spectra=np.ascontiguousarray(base.spectra[:, keep]),
            group=base.group[keep],
            material_class=base.material_class[keep],
            key=200_000 + k,
            source_id=base.source_id[keep] if base.source_id is not None else None,
            spectrum_name=base.spectrum_name[keep] if base.spectrum_name is not None else None,
            origin="shipped_commercial",
            path=base.path,
        )
    lib_mod._guard_v5_caches(lib)
    out: list[dict[str, Any]] = []
    for idx in idxs:
        y = np.asarray(_W["x"][:, idx], dtype=float)
        name, conf, err, ms = _call_engine(_W["wn"].copy(), y, lib)
        pred = arena.to_group(name)
        cls_val = str(_W["cls"][idx])
        wrong = (pred is not None) and (pred != group) and (pred != cls_val)
        out.append(
            dict(
                part="A_hidden_group",
                idx=idx,
                lab=lab,
                true=group,
                cls=cls_val,
                raw_name=name,
                pred=pred,
                conf=conf,
                wrong=bool(wrong),
                near_family=False,
                acceptable_correct=False,
                err=err,
                ms=ms,
            )
        )
    return out


def _run_extra_ood_chunk(idxs: list[int]) -> list[dict[str, Any]]:
    if not idxs:
        return []
    u = np.load(_W["ood_path"], allow_pickle=False)
    if _W["engine"] == "axiom":
        keep = _W["group"] != "OOD"
        lib = arena.Library(
            _W["wn"],
            np.ascontiguousarray(_W["x"][:, keep]),
            _W["group"][keep],
            _W["cls"][keep],
            900_000,
        )
    else:
        lib = _W["ship_base"]
    lib_mod._guard_v5_caches(lib)
    wn_u = u["wn"].astype(float)
    out: list[dict[str, Any]] = []
    for idx in idxs:
        y = u["spectra"][:, idx].astype(float)
        name, conf, err, ms = _call_engine(wn_u.copy(), y, lib)
        pred = arena.to_group(name)
        family = str(u["family"][idx]) if "family" in u else "OOD"
        cls_val = str(u["cls"][idx]) if "cls" in u else ""
        hard_misnamed, near_fam, acc_ok = classify_part_b_prediction(family, cls_val, pred)
        out.append(
            dict(
                part="B_external_ood",
                idx=int(idx),
                lab=str(u["source"][idx]),
                true=family,
                cls=cls_val,
                spec_name=str(u["name"][idx]),
                raw_name=name,
                pred=pred,
                conf=conf,
                wrong=bool(hard_misnamed),
                near_family=bool(near_fam),
                acceptable_correct=bool(acc_ok),
                err=err,
                ms=ms,
            )
        )
    return out


def run_gauge(
    engine: str = "axiom",
    cap_per_cell: int = 10,
    seed: int = 1,
    jobs: int = 4,
    ood_path: Path = DEFAULT_OOD_PATH,
) -> dict[str, Any]:
    wn, x, m = arena.load()
    cells = select_part_a_cells(wn, x, m, cap_per_cell=cap_per_cell, seed=seed)
    cell_jobs = [(k, lab, grp, idxs) for k, ((lab, grp), idxs) in enumerate(sorted(cells.items()))]

    with np.load(ood_path, allow_pickle=False) as u:
        n_ood = int(u["name"].size)
    ood_chunks = [list(map(int, c)) for c in np.array_split(np.arange(n_ood), max(1, jobs)) if len(c)]

    t0 = time.perf_counter()
    with Pool(jobs, _init_worker, (engine, str(ood_path)), maxtasksperchild=12) as pool:
        res_a = pool.map_async(_run_hidden_cell, cell_jobs, chunksize=1)
        res_b = pool.map_async(_run_extra_ood_chunk, ood_chunks, chunksize=1)
        rows_a = [r for chunk in res_a.get() for r in chunk]
        rows_b = [r for chunk in res_b.get() for r in chunk]
    elapsed_s = time.perf_counter() - t0

    df_a = pd.DataFrame(rows_a)
    df_b = pd.DataFrame(rows_b)
    n_a = len(df_a)
    wrong_a = int(df_a["wrong"].sum())
    n_b = len(df_b)
    hard_b = int(df_b["wrong"].sum())
    near_b = int(df_b["near_family"].sum())
    acc_b = int(df_b["acceptable_correct"].sum())
    n_tot = n_a + n_b
    hard_tot = wrong_a + hard_b
    crashes = int((df_a["err"] != "").sum() + (df_b["err"] != "").sum())

    by_lab_a = {
        str(lab): {"n": int(len(g)), "wrong": int(g["wrong"].sum()), "rate": round(float(g["wrong"].mean()), 4)}
        for lab, g in df_a.groupby("lab", sort=True)
    }
    by_src_b = {
        str(src): {
            "n": int(len(g)),
            "hard_misnamed": int(g["wrong"].sum()),
            "near_family": int(g["near_family"].sum()),
            "acceptable_correct": int(g["acceptable_correct"].sum()),
            "rate": round(float(g["wrong"].mean()), 4),
        }
        for src, g in df_b.groupby("lab", sort=True)
    }
    by_fam_b = {
        str(fam): {
            "n": int(len(g)),
            "hard_misnamed": int(g["wrong"].sum()),
            "near_family": int(g["near_family"].sum()),
            "acceptable_correct": int(g["acceptable_correct"].sum()),
        }
        for fam, g in df_b.groupby("true", sort=True)
    }
    top_confusions_a = (
        df_a[df_a["wrong"]].groupby(["true", "pred"]).size().sort_values(ascending=False).head(15).to_dict()
        if wrong_a
        else {}
    )
    top_confusions_a_str = {f"{k[0]}->{k[1]}": int(v) for k, v in top_confusions_a.items()}
    top_confusions_b = (
        df_b[df_b["wrong"]].groupby(["true", "pred"]).size().sort_values(ascending=False).head(15).to_dict()
        if hard_b
        else {}
    )
    top_confusions_b_str = {f"{k[0]}->{k[1]}": int(v) for k, v in top_confusions_b.items()}
    near_confusions_b = (
        df_b[df_b["near_family"]].groupby(["true", "pred"]).size().sort_values(ascending=False).to_dict()
        if near_b
        else {}
    )
    near_confusions_b_str = {f"{k[0]}->{k[1]}": int(v) for k, v in near_confusions_b.items()}

    return {
        "engine": engine,
        "seed": seed,
        "cap_per_cell": cap_per_cell,
        "feature_off": os.environ.get("SPECTRA_AXIOM_OFF", ""),
        "cells_part_a": len(cells),
        "n_part_a": n_a,
        "wrong_part_a": wrong_a,
        "rate_part_a": round(wrong_a / max(n_a, 1), 4),
        "n_part_b": n_b,
        "wrong_part_b": hard_b,
        "hard_misnamed_part_b": hard_b,
        "near_family_part_b": near_b,
        "acceptable_correct_part_b": acc_b,
        "rate_part_b": round(hard_b / max(n_b, 1), 4),
        "n_total": n_tot,
        "wrong_total": hard_tot,
        "hard_misnamed_total": hard_tot,
        "rate_total": round(hard_tot / max(n_tot, 1), 4),
        "crashes": crashes,
        "elapsed_s": round(elapsed_s, 1),
        "by_lab_part_a": by_lab_a,
        "by_source_part_b": by_src_b,
        "by_family_part_b": by_fam_b,
        "top_confusions_a": top_confusions_a_str,
        "top_confusions_b": top_confusions_b_str,
        "near_family_confusions_b": near_confusions_b_str,
    }


def main() -> None:
    ap = argparse.ArgumentParser(description="Round 6 DEV Unknown Gauge (545 queries)")
    ap.add_argument("--engine", choices=("axiom", "factory"), default="axiom")
    ap.add_argument("--cap-per-cell", type=int, default=10)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--jobs", type=int, default=4)
    ap.add_argument("--ood-path", type=Path, default=DEFAULT_OOD_PATH)
    ap.add_argument("--show-errors", action="store_true")
    ap.add_argument("--out", type=Path, default=None)
    args = ap.parse_args()

    res = run_gauge(
        engine=args.engine,
        cap_per_cell=args.cap_per_cell,
        seed=args.seed,
        jobs=args.jobs,
        ood_path=args.ood_path,
    )
    off_str = res["feature_off"] or "NONE (ALL ON)"
    print(
        f"\nunknown_dev_gauge | engine={res['engine']} | seed={res['seed']} | cap={res['cap_per_cell']} | OFF={off_str}"
    )
    print(
        f"  Part A (hidden DEV lab x group, {res['cells_part_a']} cells): "
        f"hard_misnamed={res['wrong_part_a']}/{res['n_part_a']} ({res['rate_part_a']:.1%})"
    )
    print(
        f"  Part B (external unused CC BY 4.0, {len(res['by_source_part_b'])} labs): "
        f"hard_misnamed={res['hard_misnamed_part_b']}/{res['n_part_b']} ({res['rate_part_b']:.1%}) | "
        f"near_family={res['near_family_part_b']}/{res['n_part_b']} | "
        f"acceptable_correct={res['acceptable_correct_part_b']}/{res['n_part_b']}"
    )
    print(
        f"  TOTAL hard_misnamed: {res['hard_misnamed_total']}/{res['n_total']} ({res['rate_total']:.1%}) | "
        f"near_family={res['near_family_part_b']} | acceptable_correct={res['acceptable_correct_part_b']} | "
        f"crashes={res['crashes']} | {res['elapsed_s']:.1f}s"
    )
    if args.show_errors:
        print("  Part A by DEV lab:")
        for lab, v in res["by_lab_part_a"].items():
            print(f"    {lab[:44]:44s} {v['wrong']:3d}/{v['n']:3d} ({v['rate']:.1%})")
        print("  Part B by family (hard / near_family / acceptable_correct):")
        for fam, v in res["by_family_part_b"].items():
            print(
                f"    {fam:22s} hard={v['hard_misnamed']:2d}/{v['n']:2d} "
                f"near={v['near_family']:2d} acc={v['acceptable_correct']:2d}"
            )
        if res["top_confusions_a"]:
            print("  Part A hard confusions:", res["top_confusions_a"])
        if res["top_confusions_b"]:
            print("  Part B hard confusions:", res["top_confusions_b"])
        if res["near_family_confusions_b"]:
            print("  Part B near-family (gần họ):", res["near_family_confusions_b"])
    if args.out is not None:
        args.out.write_text(json.dumps(res, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
