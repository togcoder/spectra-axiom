#!/usr/bin/env python3
"""Frozen multi-vendor FTIR file benchmark for spectra-axiom (side/files).

Runs standalone under /venv/bin/python3 (stdlib + numpy + spectra_axiom).
Optionally compares against open-source readers via --baseline when
/tmp/ref_readers_venv/bin/python (or --ref-python) is available.

Usage:
  python3 bench/side_files.py --split dev
  python3 bench/side_files.py --split dev --corrupt --baseline --json report.json
  python3 bench/side_files.py --split heldout --i-am-checking-agent
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import random
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import urllib.parse
import urllib.request
import zipfile
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

import numpy as np

socket.setdefaulttimeout(30)

BENCH_DIR = Path(__file__).resolve().parent
REPO_ROOT = BENCH_DIR.parent
MANIFEST_PATH = BENCH_DIR / "side_files_manifest.json"
TRUTH_PATH = BENCH_DIR / "side_files_truth.json"

if str(REPO_ROOT / "src") not in sys.path:
    sys.path.insert(0, str(REPO_ROOT / "src"))

CORRUPT_SEED = 20261231

UNIT_COMPAT = {
    "AB": {"AB"},
    "TR_PERCENT": {"TR_PERCENT", "TR_FRACTION"},
    "TR_FRACTION": {"TR_PERCENT", "TR_FRACTION"},
    "KM": {"KM"},
    "REFLECTANCE": {"REFLECTANCE", "LOG_1_R"},
    "LOG_1_R": {"REFLECTANCE", "LOG_1_R"},
}


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def truth_y_to_abs(y: np.ndarray, unit_class: str) -> np.ndarray:
    arr = np.asarray(y, dtype=np.float64)
    if unit_class == "TR_PERCENT":
        fin = arr[np.isfinite(arr)]
        p95 = float(np.percentile(fin, 95)) if len(fin) else 0.0
        scaled = arr / 100.0 if p95 > 1.5 else arr
        return -np.log10(np.clip(scaled, 1e-6, None))
    if unit_class == "TR_FRACTION":
        return -np.log10(np.clip(arr, 1e-6, None))
    if unit_class == "REFLECTANCE":
        fin = arr[np.isfinite(arr)]
        p95 = float(np.percentile(fin, 95)) if len(fin) else 0.0
        scaled = arr / 100.0 if p95 > 1.5 else arr
        return -np.log10(np.clip(scaled, 1e-6, 1.0))
    if unit_class == "KM":
        return np.maximum(arr, 0.0)
    if unit_class in ("AB", "LOG_1_R"):
        return arr.copy()
    raise ValueError(f"Unsupported truth unit_class: {unit_class}")


def default_cache_dir() -> Path:
    tmp_cache = Path("/tmp/side_files_cache")
    if tmp_cache.is_dir():
        return tmp_cache
    return Path.home() / ".cache" / "spectra-axiom" / "side_files"


class CacheManager:
    """Resolves manifest files by SHA-256 into per-file-id directories."""

    def __init__(self, cache_dir: Path) -> None:
        self.cache_dir = cache_dir
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self._by_id_root = self.cache_dir / "_by_id"
        self._zips_root = self.cache_dir / "_zips"
        self._sha_index: dict[str, Path] | None = None

    def _build_sha_index(self) -> dict[str, Path]:
        if self._sha_index is not None:
            return self._sha_index
        idx: dict[str, Path] = {}
        for root, dirs, files in os.walk(self.cache_dir):
            # Skip zip archives folder when indexing raw files
            dirs[:] = [d for d in dirs if d != "_zips"]
            for fn in files:
                p = Path(root) / fn
                try:
                    if p.is_file():
                        h = sha256_file(p)
                        idx.setdefault(h, p)
                except OSError:
                    continue
        self._sha_index = idx
        return idx

    def _download_bytes(self, url: str) -> bytes:
        if "#" in url:
            base_url, encoded_member = url.split("#", 1)
            member = urllib.parse.unquote(encoded_member)
            self._zips_root.mkdir(parents=True, exist_ok=True)
            zip_key = hashlib.sha256(base_url.encode("utf-8")).hexdigest()[:24]
            zip_path = self._zips_root / f"{zip_key}.zip"
            if not zip_path.is_file():
                req = urllib.request.Request(
                    base_url, headers={"User-Agent": "spectra-axiom-side-files-bench/1.0"}
                )
                with urllib.request.urlopen(req, timeout=60) as resp:
                    data = resp.read()
                tmp_zip = zip_path.with_suffix(".zip.tmp")
                tmp_zip.write_bytes(data)
                tmp_zip.replace(zip_path)
            with zipfile.ZipFile(zip_path, "r") as zf:
                return zf.read(member)
        req = urllib.request.Request(
            url, headers={"User-Agent": "spectra-axiom-side-files-bench/1.0"}
        )
        with urllib.request.urlopen(req, timeout=30) as resp:
            return resp.read()

    def _ensure_single(self, target_path: Path, url: str, expected_sha256: str) -> Path:
        if target_path.is_file() and sha256_file(target_path) == expected_sha256:
            return target_path
        target_path.parent.mkdir(parents=True, exist_ok=True)
        idx = self._build_sha_index()
        if expected_sha256 in idx and idx[expected_sha256].is_file():
            src = idx[expected_sha256]
            if src.resolve() != target_path.resolve():
                shutil.copy2(src, target_path)
            if sha256_file(target_path) == expected_sha256:
                return target_path
        data = self._download_bytes(url)
        got_sha = hashlib.sha256(data).hexdigest()
        if got_sha != expected_sha256:
            raise RuntimeError(
                f"SHA-256 mismatch downloading {url}: got {got_sha}, expected {expected_sha256}"
            )
        tmp = target_path.with_suffix(target_path.suffix + ".tmp")
        tmp.write_bytes(data)
        tmp.replace(target_path)
        if self._sha_index is not None:
            self._sha_index[expected_sha256] = target_path
        return target_path

    def materialize(self, entry: dict[str, Any]) -> Path:
        file_dir = self._by_id_root / entry["file_id"]
        main_path = self._ensure_single(
            file_dir / entry["filename"], entry["download_url"], entry["sha256"]
        )
        for comp in entry.get("companion_files") or []:
            self._ensure_single(
                file_dir / comp["filename"], comp["download_url"], comp["sha256"]
            )
        return main_path


def _extract_xy_unit_meta(sp: Any) -> tuple[np.ndarray, np.ndarray, str, dict[str, Any]]:
    if isinstance(sp, dict):
        ax = sp.get("raw_wavenumbers")
        if ax is None:
            ax = sp.get("wavenumbers")
        ay = sp.get("raw_absorbance")
        if ay is None:
            ay = sp.get("absorbance")
        unit = str(sp.get("source_unit") or "")
        meta = sp.get("metadata") or {}
    else:
        ax = getattr(sp, "raw_wavenumbers", None)
        if ax is None:
            ax = getattr(sp, "wavenumbers", None)
        ay = getattr(sp, "raw_absorbance", None)
        if ay is None:
            ay = getattr(sp, "absorbance", None)
        unit = str(getattr(sp, "source_unit", "") or "")
        meta = getattr(sp, "metadata", None) or {}
    return np.asarray(ax, dtype=np.float64), np.asarray(ay, dtype=np.float64), unit, dict(meta)


def _evaluate_order(
    extracted: list[tuple[np.ndarray, np.ndarray, str, dict[str, Any]]],
    truth: dict[str, Any],
    reverse: bool,
) -> tuple[bool, str, dict[str, Any]]:
    n_spec = int(truth["n_spectra"])
    unit_class = str(truth["unit_class"])
    probes = truth["probes"]
    worst_r = 1.0
    worst_nrmse = 0.0
    worst_mae = 0.0
    worst_axis_err = 0.0
    first_fail = ""
    any_midir_iso = False

    for probe in probes:
        t_idx = int(probe["index"])
        c_idx = (n_spec - 1 - t_idx) if reverse else t_idx
        ax, ay, _unit, meta = extracted[c_idx]

        order_x = np.argsort(ax)
        ax_s = ax[order_x]
        ay_s = ay[order_x]

        tx_min = float(probe["x_min"])
        tx_max = float(probe["x_max"])
        midir_iso = bool(meta.get("midir_window_isolated"))
        if midir_iso:
            any_midir_iso = True
            exp_min = max(395.0, tx_min)
            exp_max = min(4005.0, tx_max)
        else:
            exp_min = tx_min
            exp_max = tx_max
        span = max(exp_max - exp_min, 1.0)
        tol = max(8.0, 0.005 * span)
        err_lo = abs(float(ax_s[0]) - exp_min)
        err_hi = abs(float(ax_s[-1]) - exp_max)
        axis_err = max(err_lo, err_hi)
        worst_axis_err = max(worst_axis_err, axis_err)
        if axis_err > tol and not first_fail:
            first_fail = (
                f"axis_mismatch(probe={t_idx}): got [{ax_s[0]:.2f}, {ax_s[-1]:.2f}], "
                f"expected [{exp_min:.2f}, {exp_max:.2f}] (tol={tol:.2f})"
            )

        px = np.asarray(probe["probe_x"], dtype=np.float64)
        py_raw = np.asarray(probe["probe_y"], dtype=np.float64)
        ty_all = truth_y_to_abs(py_raw, unit_class)
        mask = (px >= ax_s[0] - 0.01) & (px <= ax_s[-1] + 0.01)
        n_overlap = int(np.sum(mask))
        min_req = min(15, len(px))
        if n_overlap < min_req or n_overlap < 5:
            worst_r = min(worst_r, -1.0)
            worst_nrmse = max(worst_nrmse, 999.0)
            if not first_fail:
                first_fail = f"insufficient_overlap(probe={t_idx}): {n_overlap} < {min_req}"
            continue

        pred = np.interp(px[mask], ax_s, ay_s)
        ty = ty_all[mask]
        if not np.all(np.isfinite(pred)) or not np.all(np.isfinite(ty)):
            worst_r = min(worst_r, -1.0)
            worst_nrmse = max(worst_nrmse, 999.0)
            if not first_fail:
                first_fail = f"non_finite_interp(probe={t_idx})"
            continue

        ptp = float(np.ptp(ty))
        diff = pred - ty
        rmse = float(np.sqrt(np.mean(diff ** 2)))
        mae = float(np.mean(np.abs(diff)))
        nrmse = rmse / max(ptp, 0.05)
        worst_nrmse = max(worst_nrmse, nrmse)
        worst_mae = max(worst_mae, mae)

        if ptp > 1e-4:
            if float(np.std(pred)) < 1e-12 or not np.isfinite(float(np.std(pred))):
                r = 0.0
            else:
                with np.errstate(all="ignore"):
                    r = float(np.corrcoef(pred, ty)[0, 1])
                if not np.isfinite(r):
                    r = 0.0
            worst_r = min(worst_r, r)
            if r <= 0.99 and not first_fail:
                first_fail = f"low_pearson(probe={t_idx}): r={r:.5f} <= 0.99 (nrmse={nrmse:.4f})"
            if nrmse >= 0.05 and not first_fail:
                first_fail = f"high_nrmse(probe={t_idx}): nrmse={nrmse:.4f} >= 0.05 (r={r:.5f})"
        else:
            if (mae >= 0.01 or nrmse >= 0.05) and not first_fail:
                first_fail = f"flat_mismatch(probe={t_idx}): mae={mae:.5f}, nrmse={nrmse:.4f}"

    # Full-cube check for n_spectra > 20
    stats_outliers = 0
    worst_stat_rel = 0.0
    if n_spec > 20 and truth.get("all_spectra_abs_stats"):
        all_stats = truth["all_spectra_abs_stats"]
        for t_idx in range(n_spec):
            c_idx = (n_spec - 1 - t_idx) if reverse else t_idx
            _ax, ay, _unit, meta = extracted[c_idx]
            tmin, tmed, tmax, _trms = all_stats[t_idx]
            amp = max(float(tmax) - float(tmin), 0.05)
            s_min = float(np.min(ay))
            s_med = float(np.median(ay))
            s_max = float(np.max(ay))
            if bool(meta.get("midir_window_isolated")) or any_midir_iso:
                rel = abs(s_med - float(tmed)) / amp
            else:
                rel = max(
                    abs(s_min - float(tmin)) / amp,
                    abs(s_med - float(tmed)) / amp,
                    abs(s_max - float(tmax)) / amp,
                )
            worst_stat_rel = max(worst_stat_rel, rel)
            if rel > 0.10:
                stats_outliers += 1
                if not first_fail:
                    first_fail = (
                        f"cube_stat_mismatch(idx={t_idx}): rel_err={rel:.4f} > 0.10 "
                        f"(got [{s_min:.4f},{s_med:.4f},{s_max:.4f}] vs "
                        f"[{tmin:.4f},{tmed:.4f},{tmax:.4f}])"
                    )

    ok = first_fail == ""
    metrics = {
        "order": "reversed" if reverse else "forward",
        "min_r": round(worst_r, 6),
        "max_nrmse": round(worst_nrmse, 6),
        "max_mae": round(worst_mae, 6),
        "max_axis_err": round(worst_axis_err, 3),
        "cube_stats_outliers": stats_outliers,
        "cube_max_stat_rel": round(worst_stat_rel, 5),
    }
    return ok, first_fail, metrics


def grade_loaded_collection(
    spectra: Any, truth: dict[str, Any]
) -> tuple[str, str, dict[str, Any]]:
    if spectra is None or not isinstance(spectra, (list, tuple)):
        return "SILENT_WRONG", f"invalid_return_type: {type(spectra).__name__}", {}

    n_got = len(spectra)
    n_exp = int(truth["n_spectra"])
    if n_got != n_exp:
        return "SILENT_WRONG", f"n_spectra_mismatch: got {n_got}, expected {n_exp}", {
            "n_spectra_got": n_got,
            "n_spectra_expected": n_exp,
        }

    extracted: list[tuple[np.ndarray, np.ndarray, str, dict[str, Any]]] = []
    allowed_units = UNIT_COMPAT[str(truth["unit_class"])]
    unit_mismatch: str | None = None
    seen_units: set[str] = set()

    for idx, sp in enumerate(spectra):
        try:
            ax, ay, unit, meta = _extract_xy_unit_meta(sp)
        except Exception as exc:
            return "SILENT_WRONG", f"malformed_spectrum(idx={idx}): {exc}", {}
        if ax.ndim != 1 or ay.ndim != 1 or len(ax) != len(ay) or len(ax) < 2:
            return (
                "SILENT_WRONG",
                f"bad_shape(idx={idx}): ax={ax.shape}, ay={ay.shape}",
                {},
            )
        if not np.all(np.isfinite(ax)) or not np.all(np.isfinite(ay)):
            n_bad = int(np.sum(~np.isfinite(ax)) + np.sum(~np.isfinite(ay)))
            return "SILENT_WRONG", f"non_finite_values(idx={idx}): count={n_bad}", {}
        seen_units.add(unit)
        if unit not in allowed_units and unit_mismatch is None:
            unit_mismatch = (
                f"unit_mismatch(idx={idx}): got {unit!r}, expected one of {sorted(allowed_units)} "
                f"(truth={truth['unit_class']})"
            )
        extracted.append((ax, ay, unit, meta))

    ok_fwd, fail_fwd, met_fwd = _evaluate_order(extracted, truth, reverse=False)
    best_ok, best_fail, best_met = ok_fwd, fail_fwd, met_fwd

    if not ok_fwd and n_exp > 1:
        ok_rev, fail_rev, met_rev = _evaluate_order(extracted, truth, reverse=True)
        if ok_rev or (
            met_rev["min_r"] > met_fwd["min_r"] + 0.01
            and met_rev["max_nrmse"] < met_fwd["max_nrmse"]
        ):
            best_ok, best_fail, best_met = ok_rev, fail_rev, met_rev

    best_met["n_spectra_got"] = n_got
    best_met["source_units_seen"] = sorted(seen_units)

    if unit_mismatch is not None:
        reason = unit_mismatch if best_ok else f"{unit_mismatch}; {best_fail}"
        return "SILENT_WRONG", reason, best_met

    if not best_ok:
        return "SILENT_WRONG", best_fail, best_met

    return "OK", "", best_met


def run_spectra_axiom_on_file(file_path: Path, truth: dict[str, Any]) -> dict[str, Any]:
    from spectra_axiom.opus_io import load_spectrum_collection

    t0 = time.perf_counter()
    try:
        col = load_spectrum_collection(str(file_path))
    except (ValueError, NotImplementedError) as exc:
        dt_ms = round((time.perf_counter() - t0) * 1000.0, 2)
        msg = str(exc).strip()
        if not msg:
            return {
                "status": "CRASH",
                "reason": f"empty_refusal_message({type(exc).__name__})",
                "elapsed_ms": dt_ms,
                "metrics": {},
            }
        return {
            "status": "REFUSED",
            "reason": f"{type(exc).__name__}: {msg[:240]}",
            "elapsed_ms": dt_ms,
            "metrics": {},
        }
    except Exception as exc:
        dt_ms = round((time.perf_counter() - t0) * 1000.0, 2)
        return {
            "status": "CRASH",
            "reason": f"{type(exc).__name__}: {str(exc).strip()[:240]}",
            "elapsed_ms": dt_ms,
            "metrics": {},
        }

    dt_ms = round((time.perf_counter() - t0) * 1000.0, 2)
    status, reason, metrics = grade_loaded_collection(col, truth)
    return {
        "status": status,
        "reason": reason,
        "elapsed_ms": dt_ms,
        "metrics": metrics,
    }


def _corrupt_family(entry: dict[str, Any]) -> str:
    fmt = entry["format"]
    ext = Path(entry["filename"]).suffix.lower()
    if fmt.startswith("OPUS"):
        return "bruker_opus"
    if fmt.startswith("OMNIC SPA"):
        return "thermo_spa"
    if fmt.startswith("OMNIC SRS"):
        return "thermo_srs"
    if fmt.startswith("PerkinElmer SP"):
        return "perkinelmer_sp"
    if fmt.startswith("PerkinElmer FSM"):
        return "perkinelmer_fsm"
    if fmt.startswith("GRAMS SPC"):
        return "grams_spc"
    if fmt.startswith("Agilent FPA SEQ"):
        return "agilent_seq"
    if fmt.startswith("Agilent FPA DMT"):
        return "agilent_dmt"
    if fmt.startswith("JASCO JWS"):
        return "jasco_jws"
    if fmt.startswith("JCAMP-DX"):
        return "jcamp_dx"
    if ext == ".csv":
        return "vendor_csv"
    return "vendor_txt"


def run_corrupt_suite(
    entries: list[dict[str, Any]], cache: CacheManager
) -> dict[str, Any]:
    from spectra_axiom.opus_io import load_spectrum_collection

    rng = random.Random(CORRUPT_SEED)
    # Pick first representative file per format family (deterministic order by file_id)
    reps: dict[str, dict[str, Any]] = {}
    for e in sorted(entries, key=lambda x: x["file_id"]):
        fam = _corrupt_family(e)
        if fam not in reps:
            reps[fam] = e

    results: list[dict[str, Any]] = []
    counts = Counter()

    with tempfile.TemporaryDirectory(prefix="side_files_corrupt_") as td:
        tmp_root = Path(td)
        for fam, entry in sorted(reps.items()):
            orig_path = cache.materialize(entry)
            raw = orig_path.read_bytes()
            is_text = fam in ("vendor_csv", "vendor_txt", "jcamp_dx")

            variants: list[tuple[str, bytes]] = []
            variants.append(("empty_0b", b""))
            variants.append(("trunc_16b", raw[:16]))

            if is_text:
                # Garbage binary bytes with valid text/jcamp extension
                garbage = bytes(rng.getrandbits(8) for _ in range(min(512, max(64, len(raw)))))
                variants.append(("binary_garbage", b"\x00\xff\xfe\x80\x81" + garbage))
                if fam == "jcamp_dx":
                    # Cut mid-stream removing ##END= and corrupt tail bytes
                    cut = max(32, len(raw) // 2)
                    variants.append(("trunc_mid_stream", raw[:cut] + b"\xff\xfe\x00BROKEN"))
                else:
                    # Cut mid-line and inject NaN/Inf tokens in middle numeric rows
                    lines = raw.splitlines(keepends=True)
                    if len(lines) > 10:
                        mid = len(lines) // 2
                        corrupted_lines = list(lines)
                        for k in range(mid, min(len(lines), mid + 5)):
                            corrupted_lines[k] = b"1500.0,NaN\n" if fam == "vendor_csv" else b"1500.0\tNaN\n"
                        variants.append(("nan_rows_injected", b"".join(corrupted_lines)))
                    cut = max(24, len(raw) // 3)
                    variants.append(("trunc_with_garbage", raw[:cut] + b"\x00\xff\xfe@@@"))
            else:
                # Binary formats: 30% truncation, corrupted magic/header, NaN-poisoned interior
                cut = max(32, int(len(raw) * 0.30))
                variants.append(("trunc_30pct", raw[:cut]))
                hdr_len = min(64, len(raw))
                corrupt_hdr = bytes(rng.getrandbits(8) for _ in range(hdr_len))
                variants.append(("corrupt_magic_hdr", corrupt_hdr + raw[hdr_len:]))
                # Poison middle 40% with IEEE-754 float32/float64 NaN bytes (0xFF)
                p0 = max(64, int(len(raw) * 0.30))
                p1 = min(len(raw), int(len(raw) * 0.70))
                if p1 > p0:
                    variants.append(("poison_nan_body", raw[:p0] + b"\xff" * (p1 - p0) + raw[p1:]))

            for vname, payload in variants:
                case_dir = tmp_root / f"{fam}_{vname}"
                case_dir.mkdir(parents=True, exist_ok=True)
                case_path = case_dir / entry["filename"]
                case_path.write_bytes(payload)
                # Copy companion files only for poison/trunc on Agilent if needed (keep corrupted main)
                if entry.get("companion_files") and vname in ("trunc_30pct", "corrupt_magic_hdr", "poison_nan_body"):
                    for comp in entry["companion_files"]:
                        csrc = orig_path.parent / comp["filename"]
                        if csrc.is_file():
                            if vname == "trunc_30pct" and comp["filename"].endswith(".dat"):
                                cdata = csrc.read_bytes()
                                (case_dir / comp["filename"]).write_bytes(cdata[: max(16, len(cdata) // 4)])
                            else:
                                shutil.copy2(csrc, case_dir / comp["filename"])

                try:
                    col = load_spectrum_collection(str(case_path))
                    status = "SILENT_NUMBERS"
                    reason = f"returned {len(col)} spectra on {vname}"
                except (ValueError, NotImplementedError) as exc:
                    msg = str(exc).strip()
                    if msg:
                        status = "REFUSED"
                        reason = f"{type(exc).__name__}: {msg[:180]}"
                    else:
                        status = "CRASH"
                        reason = f"empty_refusal_message({type(exc).__name__})"
                except Exception as exc:
                    status = "CRASH"
                    reason = f"{type(exc).__name__}: {str(exc).strip()[:180]}"

                counts[status] += 1
                results.append(
                    {
                        "family": fam,
                        "source_file_id": entry["file_id"],
                        "filename": entry["filename"],
                        "variant": vname,
                        "status": status,
                        "reason": reason,
                    }
                )

    return {
        "seed": CORRUPT_SEED,
        "total": len(results),
        "counts": {
            "REFUSED": counts["REFUSED"],
            "SILENT_NUMBERS": counts["SILENT_NUMBERS"],
            "CRASH": counts["CRASH"],
        },
        "cases": results,
    }


REF_BASELINE_WORKER_CODE = r"""
import collections, collections.abc, json, os, re, sys, warnings
from pathlib import Path
import numpy as np

if not hasattr(collections, "Iterable"):
    collections.Iterable = collections.abc.Iterable

warnings.filterwarnings("ignore")

JASCO_YMODE = {
    0: "TR_FRACTION",
    2: "REFLECTANCE",
    3: "AB",
}

def _unit_from_str(s, y_vals=None):
    sl = (s or "").lower().strip()
    if not sl:
        return "UNKNOWN"
    if "kubelka" in sl or sl in ("km", "k-m", "k/m"):
        return "KM"
    if "log(1/r)" in sl or "log 1/r" in sl or "log1/r" in sl:
        return "LOG_1_R"
    if any(k in sl for k in ("%t", "% t", "percent trans", "transmittance %", "transmittance (%)", "transmittance percent", "t%", "tr%")):
        return "TR_PERCENT"
    if "trans" in sl or sl in ("t", "tr", "trm"):
        if y_vals is not None:
            fin = np.asarray(y_vals, dtype=np.float64)
            fin = fin[np.isfinite(fin)]
            if len(fin) and float(np.percentile(fin, 95)) > 2.0:
                return "TR_PERCENT"
        return "TR_FRACTION"
    if "reflect" in sl or "%r" in sl or sl in ("r", "refl", "rfl", "r%"):
        return "REFLECTANCE"
    if "absorb" in sl or sl in ("ab", "abs", "a", "au", "a.u.") or re.search(r"\babs\b", sl):
        return "AB"
    return "UNKNOWN"

def _to_abs(y, u):
    arr = np.asarray(y, dtype=np.float64)
    if u == "TR_PERCENT":
        return -np.log10(np.clip(arr / 100.0, 1e-6, None))
    if u == "TR_FRACTION":
        return -np.log10(np.clip(arr, 1e-6, None))
    if u == "REFLECTANCE":
        fin = arr[np.isfinite(arr)]
        p95 = float(np.percentile(fin, 95)) if len(fin) else 0.0
        sc = arr / 100.0 if p95 > 1.5 else arr
        return -np.log10(np.clip(sc, 1e-6, 1.0))
    if u == "KM":
        return np.maximum(arr, 0.0)
    return arr

def _pack_spectra(xs_list, ys_list, unit):
    out = []
    for x, y in zip(xs_list, ys_list):
        x = np.asarray(x, dtype=np.float64)
        y_abs = _to_abs(y, unit)
        out.append({
            "raw_wavenumbers": x.tolist(),
            "raw_absorbance": y_abs.tolist(),
            "source_unit": unit,
            "metadata": {},
        })
    return out

def try_spectrochempy(path):
    import spectrochempy as scp
    ext = Path(path).suffix.lower()
    if ext in (".spa", ".spg", ".srs"):
        nd = scp.read_omnic(str(path))
    elif ext == ".sp":
        nd = scp.read_sp(str(path))
    elif ext in (".jdx", ".dx", ".jcm"):
        nd = scp.read_jcamp(str(path))
    elif ext == ".spc":
        nd = scp.read_spc(str(path))
    elif ext.lstrip(".").isdigit() or ext == ".opus":
        nd = scp.read_opus(str(path))
    else:
        nd = scp.read(str(path))
    if nd is None:
        raise ValueError("spectrochempy returned None")
    if isinstance(nd, list):
        xs_list, ys_list, units = [], [], []
        for item in nd:
            x = np.asarray(item.x.data, dtype=np.float64)
            d = np.asarray(item.data, dtype=np.float64)
            u = _unit_from_str(f"{getattr(item, 'title', '')} {getattr(item, 'units', '')}", d)
            if d.ndim == 1:
                xs_list.append(x); ys_list.append(d); units.append(u)
            else:
                for row in d.reshape(-1, d.shape[-1]):
                    xs_list.append(x); ys_list.append(row); units.append(u)
        unit = units[0] if units else "UNKNOWN"
        return _pack_spectra(xs_list, ys_list, unit)
    x = np.asarray(nd.x.data, dtype=np.float64)
    d = np.asarray(nd.data, dtype=np.float64)
    u = _unit_from_str(f"{getattr(nd, 'title', '')} {getattr(nd, 'units', '')}", d)
    if d.ndim == 1:
        return _pack_spectra([x], [d], u)
    rows = d.reshape(-1, d.shape[-1])
    return _pack_spectra([x] * len(rows), list(rows), u)

def try_brukeropus(path):
    from brukeropus import read_opus
    op = read_opus(str(path))
    for attr, u in (("a", "AB"), ("t", "TR_FRACTION"), ("km", "KM"), ("l", "LOG_1_R"), ("r", "REFLECTANCE")):
        blk = getattr(op, attr, None)
        if blk is not None and getattr(blk, "x", None) is not None:
            x = np.asarray(blk.x, dtype=np.float64)
            y = np.asarray(blk.y, dtype=np.float64)
            if u == "TR_FRACTION" and np.nanpercentile(y, 95) > 2.0:
                u = "TR_PERCENT"
            return _pack_spectra([x], [y], u)
    raise ValueError("No ratioed spectral block found by brukeropus")

def try_spc_io(path):
    import spc_io
    fy_map = {2: "AB", 3: "KM", 10: "LOG_1_R", 11: "TR_PERCENT", 128: "TR_FRACTION", 129: "REFLECTANCE"}
    with open(path, "rb") as f:
        spc = spc_io.SPC.from_bytes_io(f)
    raw = spc.to_spc_raw()
    mh = raw.main_header
    fy_val = int(getattr(mh.fytype, "value", mh.fytype))
    xs, ys = [], []
    for sub in raw.subs:
        sx = sub.xarray if getattr(sub, "xarray", None) is not None and len(sub.xarray) > 0 else spc.xarray
        xs.append(np.asarray(sx, dtype=np.float64))
        ys.append(np.asarray(sub.yarray, dtype=np.float64))
    y_all = np.concatenate(ys)
    u = fy_map.get(fy_val, "UNKNOWN")
    if u == "TR_FRACTION" and float(np.nanpercentile(y_all, 95)) > 2.0:
        u = "TR_PERCENT"
    if u == "UNKNOWN":
        fcatxt = mh.fcatxt.decode("latin1", errors="ignore") if isinstance(mh.fcatxt, bytes) else str(mh.fcatxt)
        u = _unit_from_str(fcatxt, y_all)
    return _pack_spectra(xs, ys, u)

def try_agilent(path):
    from agilent_ir_formats.agilent_ir_file import AgilentIRFile
    af = AgilentIRFile()
    af.read(str(path))
    wn = np.asarray(af.wavenumbers, dtype=np.float64)
    data = np.asarray(af.intensities, dtype=np.float64)
    rows = data.reshape(-1, data.shape[-1]) if data.ndim > 1 else data[None, :]
    return _pack_spectra([wn] * len(rows), list(rows), "AB")

def try_jws2txt(path):
    from jws2txt.helpers.helpers import JWSFile
    jf = JWSFile(str(path))
    rows = list(jf.iter_data_rows())
    arr = np.asarray(rows, dtype=np.float64)
    x = arr[:, 0]
    ys = arr[:, 1:].T
    hcodes = tuple(getattr(jf, "header_codes", ()))
    ycode = int(hcodes[1]) if len(hcodes) >= 2 else -1
    u = JASCO_YMODE.get(ycode, "UNKNOWN")
    if u == "TR_FRACTION" and float(np.nanpercentile(ys, 95)) > 2.0:
        u = "TR_PERCENT"
    return _pack_spectra([x] * len(ys), list(ys), u)

def try_jcamp(path):
    import jcamp
    res = jcamp.readfile(str(path))
    if "children" in res and res["children"]:
        xs, ys, units = [], [], []
        for ch in res["children"]:
            if "x" in ch and "y" in ch and len(ch["x"]) == len(ch["y"]) and len(ch["x"]) > 1:
                cx = np.asarray(ch["x"], dtype=np.float64)
                cy = np.asarray(ch["y"], dtype=np.float64)
                xs.append(cx); ys.append(cy)
                units.append(_unit_from_str(str(ch.get("yunits", res.get("yunits", ""))), cy))
        if not xs:
            raise ValueError("No valid children blocks in jcamp")
        return _pack_spectra(xs, ys, units[0])
    x = np.asarray(res["x"], dtype=np.float64)
    y = np.asarray(res["y"], dtype=np.float64)
    if len(x) != len(y):
        raise ValueError(f"jcamp x/y length mismatch {len(x)} vs {len(y)}")
    u = _unit_from_str(str(res.get("yunits", "")) or str(res.get("data type", "")), y)
    return _pack_spectra([x], [y], u)

def try_specio(path):
    import specio
    res = specio.specread(str(path))
    if isinstance(res, list):
        xs = [np.asarray(r.wavelength, dtype=np.float64) for r in res]
        ys = [np.asarray(r.amplitudes, dtype=np.float64) for r in res]
        meta = res[0].meta or {}
        u = _unit_from_str(str(meta.get("spectrum_type", "") or meta.get("y_unit", "") or meta.get("ylabel", "")), ys[0])
        return _pack_spectra(xs, ys, u)
    x = np.asarray(res.wavelength, dtype=np.float64)
    y = np.asarray(res.amplitudes, dtype=np.float64)
    meta = res.meta or {}
    u = _unit_from_str(str(meta.get("spectrum_type", "") or meta.get("y_unit", "") or meta.get("ylabel", "")), y)
    if y.ndim == 1:
        return _pack_spectra([x], [y], u)
    rows = y.reshape(-1, y.shape[-1])
    return _pack_spectra([x] * len(rows), list(rows), u)

def select_best_reader(entry):
    fmt = entry["format"]
    if fmt.startswith("OPUS"):
        return ("brukeropus", try_brukeropus)
    if fmt.startswith("OMNIC"):
        return ("spectrochempy", try_spectrochempy)
    if fmt.startswith("PerkinElmer SP") or fmt.startswith("PerkinElmer FSM"):
        return ("specio", try_specio)
    if fmt.startswith("GRAMS SPC"):
        return ("spectrochempy", try_spectrochempy)
    if fmt.startswith("Agilent FPA"):
        return ("agilent_ir_formats", try_agilent)
    if fmt.startswith("JASCO JWS"):
        return ("jws2txt", try_jws2txt)
    if fmt.startswith("JCAMP-DX"):
        return ("jcamp", try_jcamp)
    return ("spectrochempy", try_spectrochempy)

req = json.load(open(sys.argv[1]))
out_path = sys.argv[2]
results = []
for item in req:
    fid = item["file_id"]
    path = item["path"]
    scp_res = {"reader": "spectrochempy"}
    try:
        scp_res["spectra"] = try_spectrochempy(path)
    except Exception as exc:
        scp_res["error"] = f"{type(exc).__name__}: {str(exc)[:180]}"
    rname, rfn = select_best_reader(item)
    best_res = {"reader": rname}
    if rname == "spectrochempy":
        best_res = dict(scp_res)
    else:
        try:
            best_res["spectra"] = rfn(path)
        except Exception as exc:
            best_res["error"] = f"{type(exc).__name__}: {str(exc)[:180]}"
    results.append({"file_id": fid, "spectrochempy": scp_res, "best_open_reader": best_res})

with open(out_path, "w") as f:
    json.dump(results, f)
"""


def run_open_reader_baseline(
    entries: list[dict[str, Any]],
    truth_map: dict[str, dict[str, Any]],
    cache: CacheManager,
    ref_python: str,
) -> dict[str, Any]:
    ref_py = Path(ref_python)
    if not ref_py.is_file():
        return {"available": False, "reason": f"Reference Python not found: {ref_python}"}

    payload = []
    for e in entries:
        p = cache.materialize(e)
        payload.append({"file_id": e["file_id"], "format": e["format"], "path": str(p)})

    with tempfile.TemporaryDirectory(prefix="side_files_ref_") as td:
        td_path = Path(td)
        worker_py = td_path / "worker.py"
        in_json = td_path / "in.json"
        out_json = td_path / "out.json"
        worker_py.write_text(REF_BASELINE_WORKER_CODE, encoding="utf-8")
        in_json.write_text(json.dumps(payload), encoding="utf-8")
        proc = subprocess.run(
            [str(ref_py), str(worker_py), str(in_json), str(out_json)],
            capture_output=True,
            text=True,
            timeout=300,
        )
        if proc.returncode != 0 or not out_json.is_file():
            return {
                "available": False,
                "reason": f"Baseline worker failed (rc={proc.returncode}): {proc.stderr[:400]}",
            }
        raw_results = json.loads(out_json.read_text(encoding="utf-8"))

    by_id = {e["file_id"]: e for e in entries}
    graded = {"spectrochempy": [], "best_open_reader": []}
    for row in raw_results:
        fid = row["file_id"]
        entry = by_id[fid]
        truth = truth_map[fid]
        for mode in ("spectrochempy", "best_open_reader"):
            rec = row[mode]
            if "error" in rec:
                status = "FAIL"
                reason = rec["error"]
                metrics = {}
            else:
                status, reason, metrics = grade_loaded_collection(rec["spectra"], truth)
            graded[mode].append(
                {
                    "file_id": fid,
                    "maker": entry["maker"],
                    "format": entry["format"],
                    "filename": entry["filename"],
                    "reader": rec["reader"],
                    "status": status,
                    "reason": reason,
                    "metrics": metrics,
                }
            )

    summary: dict[str, Any] = {"available": True, "ref_python": str(ref_py)}
    for mode in ("spectrochempy", "best_open_reader"):
        rows = graded[mode]
        by_maker: dict[str, Counter] = defaultdict(Counter)
        total_c = Counter()
        for r in rows:
            by_maker[r["maker"]][r["status"]] += 1
            total_c[r["status"]] += 1
        summary[mode] = {
            "total": len(rows),
            "counts": dict(total_c),
            "by_maker": {k: dict(v) for k, v in sorted(by_maker.items())},
            "rows": rows,
        }
    return summary


def print_summary(report: dict[str, Any]) -> None:
    sa = report["spectra_axiom"]
    c = sa["counts"]
    total = sa["total"]
    ok = c.get("OK", 0)
    refused = c.get("REFUSED", 0)
    sw = c.get("SILENT_WRONG", 0)
    cr = c.get("CRASH", 0)

    print(f"=== side/files benchmark ({report['split'].upper()}, n={total}) ===")
    print(
        f"spectra_axiom: OK={ok}/{total} ({100.0 * ok / max(total, 1):.1f}%), "
        f"REFUSED={refused}, SILENT_WRONG={sw}, CRASH={cr}"
    )
    print()
    print(f"{'Maker':<16} {'Total':>5} {'OK':>5} {'REFUSED':>8} {'SILENT':>7} {'CRASH':>6} {'OK%':>7}")
    print("-" * 60)
    for maker, mc in sorted(sa["by_maker"].items()):
        mtot = sum(mc.values())
        mok = mc.get("OK", 0)
        mref = mc.get("REFUSED", 0)
        msw = mc.get("SILENT_WRONG", 0)
        mcr = mc.get("CRASH", 0)
        print(f"{maker:<16} {mtot:>5} {mok:>5} {mref:>8} {msw:>7} {mcr:>6} {100.0 * mok / max(mtot, 1):>6.1f}%")

    if sw or cr:
        print("\n--- SILENT_WRONG & CRASH details ---")
        for row in sa["rows"]:
            if row["status"] in ("SILENT_WRONG", "CRASH"):
                print(
                    f"  [{row['status']}] {row['file_id']} ({row['maker']} | {row['format']} | "
                    f"{row['filename']}): {row['reason']}"
                )

    if report.get("corrupt"):
        cor = report["corrupt"]
        cc = cor["counts"]
        ctot = cor["total"]
        print(
            f"\n=== Corrupt/Truncated suite (seed={cor['seed']}, n={ctot}) ===\n"
            f"REFUSED={cc['REFUSED']}/{ctot}, SILENT_NUMBERS={cc['SILENT_NUMBERS']}, CRASH={cc['CRASH']}"
        )
        for ccase in cor["cases"]:
            if ccase["status"] != "REFUSED":
                print(
                    f"  [{ccase['status']}] {ccase['family']} / {ccase['variant']} "
                    f"({ccase['filename']}): {ccase['reason']}"
                )

    if report.get("baseline"):
        bl = report["baseline"]
        if not bl.get("available"):
            print(f"\n=== Open-reader baseline ===\nSkipped: {bl.get('reason')}")
        else:
            print("\n=== Open-reader baseline (graded by identical strict rules) ===")
            for mode, label in (
                ("spectrochempy", "spectrochempy 1.5.1 (single library)"),
                ("best_open_reader", "Best specialized open reader per format"),
            ):
                b = bl[mode]
                bc = b["counts"]
                btot = b["total"]
                bok = bc.get("OK", 0)
                print(
                    f"\n{label}: OK={bok}/{btot} ({100.0 * bok / max(btot, 1):.1f}%), "
                    f"SILENT_WRONG={bc.get('SILENT_WRONG', 0)}, FAIL={bc.get('FAIL', 0)}"
                )
                print(f"  {'Maker':<16} {'Total':>5} {'OK':>5} {'SILENT':>7} {'FAIL':>6} {'OK%':>7}")
                for maker, mc in sorted(b["by_maker"].items()):
                    mtot = sum(mc.values())
                    mok = mc.get("OK", 0)
                    print(
                        f"  {maker:<16} {mtot:>5} {mok:>5} {mc.get('SILENT_WRONG', 0):>7} "
                        f"{mc.get('FAIL', 0):>6} {100.0 * mok / max(mtot, 1):>6.1f}%"
                    )


def main() -> int:
    ap = argparse.ArgumentParser(description="Frozen side/files multi-vendor FTIR benchmark.")
    ap.add_argument(
        "--split",
        choices=("dev", "heldout", "all"),
        default="dev",
        help="Dataset split to evaluate (default: dev).",
    )
    ap.add_argument(
        "--i-am-checking-agent",
        action="store_true",
        help="Required guard flag to run on heldout or all splits.",
    )
    ap.add_argument(
        "--corrupt",
        action="store_true",
        help="Also run deterministic truncated/corrupted file refusal suite.",
    )
    ap.add_argument(
        "--baseline",
        action="store_true",
        help="Also compare against open-source reference readers (requires ref venv).",
    )
    ap.add_argument(
        "--ref-python",
        default="/tmp/ref_readers_venv/bin/python",
        help="Path to reference-readers Python interpreter for --baseline.",
    )
    ap.add_argument(
        "--cache",
        type=Path,
        default=default_cache_dir(),
        help="Local cache directory for benchmark files.",
    )
    ap.add_argument(
        "--json",
        type=Path,
        default=None,
        help="Write full JSON report to this path.",
    )
    args = ap.parse_args()

    if args.split in ("heldout", "all") and not args.i_am_checking_agent:
        print(
            "ERROR: Refusing to evaluate HELD-OUT split without --i-am-checking-agent. "
            "During development, use --split dev only.",
            file=sys.stderr,
        )
        return 2

    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    truth_doc = json.loads(TRUTH_PATH.read_text(encoding="utf-8"))
    truth_map: dict[str, dict[str, Any]] = truth_doc["entries"]

    if args.split == "all":
        selected = list(manifest["files"])
    else:
        selected = [f for f in manifest["files"] if f["split"] == args.split]

    cache = CacheManager(args.cache)

    rows: list[dict[str, Any]] = []
    counts = Counter()
    by_maker: dict[str, Counter] = defaultdict(Counter)
    by_format: dict[str, Counter] = defaultdict(Counter)

    for entry in selected:
        fid = entry["file_id"]
        truth = truth_map[fid]
        file_path = cache.materialize(entry)
        res = run_spectra_axiom_on_file(file_path, truth)
        status = res["status"]
        counts[status] += 1
        by_maker[entry["maker"]][status] += 1
        by_format[entry["format"]][status] += 1
        rows.append(
            {
                "file_id": fid,
                "source_id": entry["source_id"],
                "split": entry["split"],
                "maker": entry["maker"],
                "format": entry["format"],
                "filename": entry["filename"],
                "unit_class_truth": truth["unit_class"],
                "n_spectra_truth": truth["n_spectra"],
                "truth_type": entry["truth_type"],
                "status": status,
                "reason": res["reason"],
                "elapsed_ms": res["elapsed_ms"],
                "metrics": res["metrics"],
            }
        )

    report: dict[str, Any] = {
        "schema_version": "side_files_report_v1",
        "split": args.split,
        "manifest_base_commit": manifest.get("base_commit"),
        "spectra_axiom": {
            "total": len(rows),
            "counts": {
                "OK": counts["OK"],
                "REFUSED": counts["REFUSED"],
                "SILENT_WRONG": counts["SILENT_WRONG"],
                "CRASH": counts["CRASH"],
            },
            "by_maker": {k: dict(v) for k, v in sorted(by_maker.items())},
            "by_format": {k: dict(v) for k, v in sorted(by_format.items())},
            "rows": rows,
        },
    }

    if args.corrupt:
        report["corrupt"] = run_corrupt_suite(selected, cache)

    if args.baseline:
        report["baseline"] = run_open_reader_baseline(
            selected, truth_map, cache, args.ref_python
        )

    print_summary(report)

    if args.json is not None:
        args.json.parent.mkdir(parents=True, exist_ok=True)
        args.json.write_text(json.dumps(report, indent=2), encoding="utf-8")
        print(f"\nWrote JSON report to {args.json}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
