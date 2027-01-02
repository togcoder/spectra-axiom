#!/usr/bin/env python3
"""Locked Round 7 open-source unseen FTIR benchmark:
adhesives, monomers, compounded rubbers, polymer blends, lacquers, and phthalates.

Downloads missing source files on demand into $ARENA_CACHE/r7_adhesives/ and
verifies SHA-256 hashes against bench/adhesives_blends_manifest.json.
NEVER bundles CC BY-NC or NIST SRD 69 spectra into the package.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import os
import pickle
import re
import socket
import sys
import urllib.request
import zipfile
from collections import defaultdict
from pathlib import Path
from typing import Any

import numpy as np
import openpyxl

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "src"))
sys.path.insert(0, str(REPO_ROOT / "bench"))

import arena  # noqa: E402
from spectra_axiom import library as lib_mod  # noqa: E402
from spectra_axiom.opus_io import condition_spectrum  # noqa: E402
from spectra_axiom.unmix import analyze_spectrum_full  # noqa: E402

MANIFEST_PATH = Path(__file__).resolve().with_name("adhesives_blends_manifest.json")
DEV_LABS = {"primpke", "davidson", "kozloski", "flopp", "moore", "kimmel", "gicquel"}


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def ensure_file(cache_root: Path, relpath: str, url: str, expected_sha256: str) -> Path:
    target = cache_root / relpath
    target.parent.mkdir(parents=True, exist_ok=True)
    if not target.exists():
        socket.setdefaulttimeout(30)
        req = urllib.request.Request(url, headers={"User-Agent": "spectra-axiom-r7-bench/1.0"})
        with urllib.request.urlopen(req, timeout=30) as resp, target.open("wb") as out:
            while True:
                buf = resp.read(1 << 16)
                if not buf:
                    break
                out.write(buf)
    got = sha256_file(target)
    if expected_sha256 and got != expected_sha256:
        raise RuntimeError(f"SHA-256 mismatch for {target}: expected {expected_sha256}, got {got}")
    return target


def parse_jdx_text(txt: str) -> tuple[np.ndarray, np.ndarray]:
    xunits, yunits = "", ""
    deltax = None
    xfactor, yfactor = 1.0, 1.0
    xs: list[float] = []
    ys: list[float] = []
    in_xy = False
    mode = None
    for ln in txt.splitlines():
        s = ln.strip()
        if s.startswith("##"):
            in_xy = False
            up = s.upper()
            if up.startswith("##XUNITS="):
                xunits = up.split("=", 1)[1].strip()
            elif up.startswith("##YUNITS="):
                yunits = up.split("=", 1)[1].strip()
            elif up.startswith("##DELTAX="):
                try:
                    deltax = float(s.split("=", 1)[1])
                except ValueError:
                    pass
            elif up.startswith("##XFACTOR="):
                try:
                    xfactor = float(s.split("=", 1)[1])
                except ValueError:
                    pass
            elif up.startswith("##YFACTOR="):
                try:
                    yfactor = float(s.split("=", 1)[1])
                except ValueError:
                    pass
            elif up.startswith("##XYDATA="):
                in_xy = True
                mode = "XYDATA"
            elif up.startswith("##XYPOINTS="):
                in_xy = True
                mode = "XYPOINTS"
            elif up.startswith("##END="):
                break
            continue
        if not in_xy or not s:
            continue
        if mode == "XYPOINTS" or ("," in s and len(s.split()) <= 2):
            for pair in re.split(r"[;\s]+", s):
                if "," in pair:
                    a, b = pair.split(",", 1)
                    try:
                        xs.append(float(a) * xfactor)
                        ys.append(float(b) * yfactor)
                    except ValueError:
                        pass
        else:
            toks = re.findall(r"[+-]?\d+(?:\.\d+)?(?:[eE][+-]?\d+)?", s)
            if len(toks) == 2 and deltax is None:
                xs.append(float(toks[0]) * xfactor)
                ys.append(float(toks[1]) * yfactor)
            elif len(toks) >= 2:
                x0 = float(toks[0]) * xfactor
                step = deltax if deltax is not None else 1.0
                for k, tok in enumerate(toks[1:]):
                    xs.append(x0 + k * step)
                    ys.append(float(tok) * yfactor)
    wn = np.asarray(xs, dtype=float)
    y = np.asarray(ys, dtype=float)
    if "MICROMETER" in xunits:
        m = wn > 0
        wn, y = 10000.0 / wn[m], y[m]
    if "TRANSMIT" in yunits or "%T" in yunits or (len(y) and float(np.nanmedian(y)) > 20.0):
        if len(y) and float(np.nanmax(y)) > 2.0:
            y = y / 100.0
        y = -np.log10(np.clip(y, 1e-4, 1.5))
    return wn, y


def parse_xy_text(txt: str, eu_comma: bool = False) -> tuple[np.ndarray, np.ndarray]:
    xs: list[float] = []
    ys: list[float] = []
    for ln in txt.splitlines():
        s = ln.strip()
        if not s:
            continue
        if eu_comma:
            parts = re.split(r"[\t;]+", s)
            if len(parts) < 2:
                parts = s.split()
        else:
            parts = re.split(r"[,;\t]+", s)
            if len(parts) < 2:
                parts = s.split()
        if len(parts) >= 2:
            try:
                x_s = parts[0].replace(",", ".") if eu_comma else parts[0]
                y_s = parts[1].replace(",", ".") if eu_comma else parts[1]
                xs.append(float(x_s))
                ys.append(float(y_s))
            except ValueError:
                pass
    wn = np.asarray(xs, dtype=float)
    y = np.asarray(ys, dtype=float)
    if len(y) and float(np.nanmedian(y)) > 20.0:
        y = -np.log10(np.clip(y / 100.0, 1e-4, 1.5))
    return wn, y


def load_all_spectra(manifest: dict[str, Any], cache_root: Path) -> dict[str, tuple[np.ndarray, np.ndarray]]:
    sources = manifest["sources"]
    by_src: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for sample in manifest["samples"]:
        by_src[sample["source_id"]].append(sample)

    loaded: dict[str, tuple[np.ndarray, np.ndarray]] = {}

    for src_id, items in by_src.items():
        spec = sources[src_id]
        fmt = spec["format"]
        if fmt == "nist_jdx_multi_file":
            for it in items:
                fmeta = spec["files"][it["selector"]["file_key"]]
                p = ensure_file(cache_root, fmeta["local_relpath"], fmeta["url"], fmeta["sha256"])
                loaded[it["id"]] = parse_jdx_text(p.read_text(encoding="latin-1", errors="replace"))
        elif fmt == "dpt_multi_file":
            for it in items:
                fmeta = spec["files"][it["selector"]["file_key"]]
                p = ensure_file(cache_root, fmeta["local_relpath"], fmeta["url"], fmeta["sha256"])
                loaded[it["id"]] = parse_xy_text(p.read_text(encoding="utf-8", errors="replace"), eu_comma=False)
        elif fmt == "infra_art_zip":
            p = ensure_file(cache_root, spec["local_relpath"], spec["url"], spec["sha256"])
            want = {it["selector"]["sample_id"]: it["id"] for it in items}
            with zipfile.ZipFile(p) as zf:
                znames = {os.path.basename(n): n for n in zf.namelist()}
                meta_name = [n for n in zf.namelist() if n.lower().endswith("metadata.csv")][0]
                rows = csv.DictReader(io.StringIO(zf.read(meta_name).decode("latin-1")), delimiter=";")
                for r in rows:
                    sid = r["SampleID"]
                    if sid in want:
                        fn = os.path.basename(r["FTIR_raw_file"].strip())
                        loaded[want[sid]] = parse_jdx_text(zf.read(znames[fn]).decode("latin-1", errors="replace"))
        elif fmt == "carneiro_xlsx":
            p = ensure_file(cache_root, spec["local_relpath"], spec["url"], spec["sha256"])
            wb = openpyxl.load_workbook(p, read_only=True)
            for it in items:
                ws = wb[it["selector"]["sheet"]]
                col_wn = None
                xs, ys = [], []
                for row in ws.iter_rows(values_only=True):
                    if col_wn is None:
                        for ci, val in enumerate(row):
                            if isinstance(val, str) and "Onda" in val:
                                col_wn = ci
                                break
                        continue
                    if len(row) > col_wn + 1 and row[col_wn] is not None and row[col_wn + 1] is not None:
                        try:
                            xs.append(float(str(row[col_wn]).replace(",", ".")))
                            ys.append(float(str(row[col_wn + 1]).replace(",", ".")))
                        except ValueError:
                            pass
                loaded[it["id"]] = (np.asarray(xs, float), np.asarray(ys, float))
            wb.close()
        elif fmt == "zip_csv_xy":
            p = ensure_file(cache_root, spec["local_relpath"], spec["url"], spec["sha256"])
            with zipfile.ZipFile(p) as zf:
                for it in items:
                    loaded[it["id"]] = parse_xy_text(zf.read(it["selector"]["member"]).decode("utf-8", errors="replace"))
        elif fmt == "zip_eu_txt":
            p = ensure_file(cache_root, spec["local_relpath"], spec["url"], spec["sha256"])
            with zipfile.ZipFile(p) as zf:
                by_base = {os.path.basename(n): n for n in zf.namelist()}
                for it in items:
                    nm = by_base[it["selector"]["basename"]]
                    loaded[it["id"]] = parse_xy_text(zf.read(nm).decode("utf-8", errors="replace"), eu_comma=True)
        elif fmt == "zip_asc_xy":
            p = ensure_file(cache_root, spec["local_relpath"], spec["url"], spec["sha256"])
            with zipfile.ZipFile(p) as zf:
                by_base = {os.path.basename(n): n for n in zf.namelist()}
                for it in items:
                    nm = by_base[it["selector"]["basename"]]
                    loaded[it["id"]] = parse_xy_text(zf.read(nm).decode("utf-8", errors="replace"), eu_comma=False)
        elif fmt == "teramoto_zip_csv":
            p = ensure_file(cache_root, spec["local_relpath"], spec["url"], spec["sha256"])
            by_member: dict[str, list[dict[str, Any]]] = defaultdict(list)
            for it in items:
                by_member[it["selector"]["member"]].append(it)
            with zipfile.ZipFile(p) as zf:
                for mem, sub_items in by_member.items():
                    rdr = list(csv.reader(io.StringIO(zf.read(mem).decode("utf-8", errors="replace"))))
                    wn = np.asarray([float(h) for h in rdr[0][2:]], dtype=float)
                    for it in sub_items:
                        row = rdr[it["selector"]["row_index"]]
                        y = np.asarray([float(x) for x in row[2:]], dtype=float)
                        loaded[it["id"]] = (wn, y)
        elif fmt == "ftpo_xlsx_pct_t":
            p = ensure_file(cache_root, spec["local_relpath"], spec["url"], spec["sha256"])
            wb = openpyxl.load_workbook(p, read_only=True)
            for it in items:
                ws = wb[it["selector"]["sheet"]]
                xs, ys = [], []
                for row in ws.iter_rows(values_only=True):
                    if len(row) >= 2 and isinstance(row[0], (int, float)) and isinstance(row[1], (int, float)):
                        xs.append(float(row[0]))
                        ys.append(float(row[1]))
                y = -np.log10(np.clip(np.asarray(ys, float) / 100.0, 1e-4, 1.5))
                loaded[it["id"]] = (np.asarray(xs, float), y)
            wb.close()
        elif fmt == "curtin_tint_xlsx":
            p = ensure_file(cache_root, spec["local_relpath"], spec["url"], spec["sha256"])
            want = {it["selector"]["sample_name"]: it["id"] for it in items}
            wb = openpyxl.load_workbook(p, read_only=True)
            ws = wb["Population Diversity"]
            it_rows = ws.iter_rows(values_only=True)
            hdr = next(it_rows)
            wn = np.asarray([float(x) for x in hdr[1:]], dtype=float)
            for row in it_rows:
                nm = str(row[0] or "").strip()
                if nm in want:
                    y = np.asarray([float(x) if x is not None else np.nan for x in row[1:]], dtype=float)
                    loaded[want[nm]] = (wn, y)
                    if len(want) == sum(1 for k in want.values() if k in loaded):
                        break
            wb.close()
        else:
            raise ValueError(f"Unknown format: {fmt}")

    missing = [s["id"] for s in manifest["samples"] if s["id"] not in loaded]
    if missing:
        raise RuntimeError(f"Failed to load {len(missing)} manifest samples: {missing[:10]}")
    return loaded


def verify_anti_leakage(
    manifest: dict[str, Any],
    spectra: dict[str, tuple[np.ndarray, np.ndarray]],
    arena_cache: Path,
) -> tuple[float, float, list[str]]:
    grid = np.linspace(650.0, 3800.0, 800)

    def norm_vec(wn: np.ndarray, y: np.ndarray) -> np.ndarray | None:
        m = np.isfinite(wn) & np.isfinite(y)
        wn, y = wn[m], y[m]
        if len(wn) < 20:
            return None
        if wn[0] > wn[-1]:
            wn, y = wn[::-1], y[::-1]
        _, idx = np.unique(wn, return_index=True)
        wn, y = wn[idx], y[idx]
        v = np.interp(grid, wn, y, left=np.nan, right=np.nan)
        ok = np.isfinite(v)
        if ok.sum() < 100:
            return None
        v = np.where(ok, v, 0.0)
        v = np.where(ok, v - v[ok].mean(), 0.0)
        nrm = float(np.linalg.norm(v))
        return v / nrm if nrm > 1e-12 else None

    lib_mod.reset()
    ship = lib_mod.get_active_library()
    ship_wn = np.asarray(ship.wn, dtype=float)
    ship_S = np.asarray(ship.spectra, dtype=float)
    ship_mat = np.vstack([nv for j in range(ship_S.shape[1]) if (nv := norm_vec(ship_wn, ship_S[:, j])) is not None])

    dev_mat = np.zeros((0, len(grid)))
    lib_npy = arena_cache / "lib.npy"
    meta_pkl = arena_cache / "lib_meta.pkl"
    wn_npy = arena_cache / "lib_wn.npy"
    if lib_npy.exists() and meta_pkl.exists() and wn_npy.exists():
        dev_wn = np.load(wn_npy)
        dev_lib = np.load(lib_npy, mmap_mode="r")
        with meta_pkl.open("rb") as fh:
            dev_meta = pickle.load(fh)
        dev_mask = dev_meta["organization"].astype(str).str.lower().apply(lambda s: any(dl in s for dl in DEV_LABS))
        dev_idx = np.where(dev_mask.values)[0]
        sub = np.asarray(dev_lib[:, dev_idx], dtype=float)
        order = np.argsort(dev_wn)
        dwn_s = dev_wn[order]
        sub = sub[order, :]
        idx_hi = np.clip(np.searchsorted(dwn_s, grid), 1, len(dwn_s) - 1)
        idx_lo = idx_hi - 1
        t = (grid - dwn_s[idx_lo]) / np.maximum(dwn_s[idx_hi] - dwn_s[idx_lo], 1e-12)
        m_mat = np.nan_to_num((1.0 - t)[:, None] * sub[idx_lo, :] + t[:, None] * sub[idx_hi, :], nan=0.0)
        m_mat = m_mat - m_mat.mean(axis=0, keepdims=True)
        norms = np.linalg.norm(m_mat, axis=0, keepdims=True)
        valid = norms[0] > 1e-12
        dev_mat = (m_mat[:, valid] / norms[:, valid]).T

    thr = float(manifest.get("anti_leakage_threshold_r", 0.992))
    max_rs, max_rd = 0.0, 0.0
    violations: list[str] = []
    for sample in manifest["samples"]:
        wn, y = spectra[sample["id"]]
        nv = norm_vec(wn, y)
        rs = float(np.max(ship_mat @ nv)) if nv is not None else 1.0
        rd = float(np.max(dev_mat @ nv)) if (len(dev_mat) and nv is not None) else 0.0
        max_rs = max(max_rs, rs)
        max_rd = max(max_rd, rd)
        if rs >= thr or rd >= thr:
            violations.append(f"{sample['id']}: r_ship={rs:.4f}, r_dev={rd:.4f}")
    return max_rs, max_rd, violations


def evaluate(
    manifest: dict[str, Any],
    spectra: dict[str, tuple[np.ndarray, np.ndarray]],
    engine: str,
) -> dict[str, Any]:
    lib_mod.reset()
    ship = lib_mod.get_active_library()

    rows: list[dict[str, Any]] = []
    crashes = 0
    for sample in manifest["samples"]:
        wn, y = spectra[sample["id"]]
        ok = np.isfinite(wn) & np.isfinite(y)
        wn_c, y_c = wn[ok], y[ok]
        if wn_c[0] > wn_c[-1]:
            wn_c, y_c = wn_c[::-1], y_c[::-1]
        _, uidx = np.unique(wn_c, return_index=True)
        wn_c, y_c = wn_c[uidx], y_c[uidx]

        err = ""
        raw_name = "ABSTAIN"
        pred_group = "ABSTAIN"
        tier_or_conf: str = ""
        try:
            if engine == "factory":
                _, d = analyze_spectrum_full(condition_spectrum(wn_c, y_c, modality="auto"))
                e = d.expert_protocol
                named = e.verdict_tier[:2] in ("T3", "T4")
                if named:
                    raw_name = f"{e.family_id}/{e.species_id}" if e.verdict_tier.startswith("T4") else e.family_id
                    pred_group = arena.to_group(raw_name)
                tier_or_conf = f"{e.verdict_tier[:2]}({e.calibrated_reliability:.2f})"
            else:
                anm, aconf = arena.engine_axiom(wn_c, y_c, ship)
                if anm:
                    raw_name = anm
                    pred_group = arena.to_group(anm)
                tier_or_conf = f"{float(aconf):.2f}"
        except Exception as exc:
            crashes += 1
            err = repr(exc)[:160]

        accept = set(sample["accept_groups"])
        if pred_group == "ABSTAIN":
            outcome = "abstained"
        elif "+" in raw_name:
            comp_groups = {arena.to_group(part.strip()) for part in raw_name.split("+") if part.strip()}
            outcome = "correct" if (comp_groups and comp_groups.issubset(accept)) else "misnamed"
        elif pred_group in accept:
            outcome = "correct"
        else:
            outcome = "misnamed"

        rows.append({
            "id": sample["id"],
            "source_id": sample["source_id"],
            "category": sample["category"],
            "material_desc": sample["material_desc"],
            "accept_groups": sample["accept_groups"],
            "is_positive_control": bool(sample["is_positive_control"]),
            "pred_raw": raw_name,
            "pred_group": pred_group,
            "score_info": tier_or_conf,
            "outcome": outcome,
            "error": err,
        })

    by_cat: dict[str, dict[str, int]] = {}
    for cat in sorted({r["category"] for r in rows}):
        sub = [r for r in rows if r["category"] == cat]
        by_cat[cat] = {
            "n": len(sub),
            "correct": sum(1 for r in sub if r["outcome"] == "correct"),
            "abstained": sum(1 for r in sub if r["outcome"] == "abstained"),
            "misnamed": sum(1 for r in sub if r["outcome"] == "misnamed"),
        }

    pos = [r for r in rows if r["is_positive_control"]]
    summary = {
        "engine": engine,
        "total": len(rows),
        "correct": sum(1 for r in rows if r["outcome"] == "correct"),
        "abstained": sum(1 for r in rows if r["outcome"] == "abstained"),
        "misnamed": sum(1 for r in rows if r["outcome"] == "misnamed"),
        "misnamed_pct": round(100.0 * sum(1 for r in rows if r["outcome"] == "misnamed") / max(len(rows), 1), 2),
        "pos_total": len(pos),
        "pos_correct": sum(1 for r in pos if r["outcome"] == "correct"),
        "pos_misnamed": sum(1 for r in pos if r["outcome"] == "misnamed"),
        "crashes": crashes,
        "by_category": by_cat,
        "misnamed_samples": [r for r in rows if r["outcome"] == "misnamed"],
    }
    return summary


def main() -> int:
    ap = argparse.ArgumentParser(description="Round 7 locked unseen adhesives/blends/rubbers/phthalates FTIR benchmark")
    ap.add_argument("--engine", choices=("factory", "axiom"), default="factory")
    ap.add_argument("--verify-leakage", action="store_true", help="Assert max_r < 0.992 vs shippable_library and DEV labs")
    ap.add_argument("--json", type=str, default="", help="Optional path to write JSON results")
    args = ap.parse_args()

    arena_cache = Path(os.environ.get("ARENA_CACHE", "/tmp/arena_cache"))
    cache_root = arena_cache / "r7_adhesives"
    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    spectra = load_all_spectra(manifest, cache_root)

    if args.verify_leakage:
        max_rs, max_rd, viol = verify_anti_leakage(manifest, spectra, arena_cache)
        print(f"ANTI-LEAKAGE: max_r_ship={max_rs:.4f} | max_r_dev={max_rd:.4f} | violations={len(viol)}")
        if viol:
            for v in viol[:15]:
                print("  VIOLATION:", v)
            return 2

    res = evaluate(manifest, spectra, args.engine)
    print(
        f"R7 ADHESIVES/BLENDS [{res['engine']}] | n={res['total']} | "
        f"misnamed={res['misnamed']}/{res['total']} ({res['misnamed_pct']:.2f}%) | "
        f"correct={res['correct']} | abstained={res['abstained']} | "
        f"pos_ctrl={res['pos_correct']}/{res['pos_total']} (pos_mis={res['pos_misnamed']}) | "
        f"crashes={res['crashes']}"
    )
    for cat, st in res["by_category"].items():
        print(
            f"  {cat:24s} n={st['n']:3d} | misnamed={st['misnamed']:2d} | "
            f"correct={st['correct']:2d} | abstained={st['abstained']:2d}"
        )
    if res["misnamed_samples"]:
        print("MISNAMED SAMPLES:")
        for m in res["misnamed_samples"]:
            print(
                f"  - {m['id']:28s} [{m['category']:21s}] -> {m['pred_raw']} ({m['pred_group']} {m['score_info']}) "
                f"| accept={m['accept_groups']} | {m['material_desc']}"
            )
    if args.json:
        Path(args.json).write_text(json.dumps(res, indent=2), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
