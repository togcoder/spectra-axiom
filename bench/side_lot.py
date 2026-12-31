#!/usr/bin/env python3
"""Frozen benchmark harness for side/lot incoming-lot FTIR quality control.

Evaluates shipped incoming-lot QC functions (`golden_lot.py`, `lab_tools.py`)
against plain baselines (`baseline_corr`, `baseline_pca_t2q`) on real, open
Mid-IR / ATR-FTIR datasets with independent ground truth.

Subcommands
-----------
prepare       Download missing raw files and verify exact SHA-256 checksums.
verify-schema Verify schema, fold structure, and counts (ZERO model calls;
              strictly header/label-only on holdout).
run           Evaluate all methods on the requested split (`dev` for development;
              `holdout` strictly reserved for the final independent checker).
"""

from __future__ import annotations

import argparse
import collections
import csv
import hashlib
import io
import json
import math
import os
import re
import socket
import sqlite3
import sys
import time
import urllib.error
import urllib.request
import zipfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from scipy import stats

socket.setdefaulttimeout(60)

REPO_ROOT = Path(__file__).resolve().parent.parent
CACHE_ROOT = REPO_ROOT / "bench" / ".cache" / "side_lot"
SRC_DIR = REPO_ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))


# ---------------------------------------------------------------------------
# Frozen Dataset File Manifest (URLs, SHA-256, Licences, Provenance)
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class ManifestFile:
    file_id: str
    rel_path: str
    url: str
    sha256: str
    licence: str
    lab_id: str
    split: str  # "dev" | "holdout"
    who_measured: str
    instrument: str
    truth_description: str


MANIFEST: tuple[ManifestFile, ...] = (
    # ======================== DEV SPLIT (2 independent labs, 4 materials) ========================
    ManifestFile(
        file_id="dev_olive_oil",
        rel_path="dev/dev_olive_oil.xlsx",
        url="https://raw.githubusercontent.com/abdulhamidbatayhi123/kan-ftir-food-adulteration/main/data/foods/zeytinya%C4%9F%C4%B1%20ta%C4%9F%C5%9Fi%C5%9F.xlsx",
        sha256="8a773410b3e592bba1313acfea26ff0864c2c4181ef1b0d0434131b8106ef8b9",
        licence="CC BY 4.0",
        lab_id="Lab_A_YildizTech_Batayhi2026",
        split="dev",
        who_measured="Batayhi et al., Yildiz Technical University (Foods 2026)",
        instrument="Bruker Tensor 27 ATR-FTIR (600-3996 cm^-1)",
        truth_description="Extra virgin olive oil (5 commercial brands) adulterated with sunflower oil 3-30% v/v in 3% gravimetric/volumetric steps.",
    ),
    ManifestFile(
        file_id="dev_coffee",
        rel_path="dev/dev_coffee.xlsx",
        url="https://raw.githubusercontent.com/abdulhamidbatayhi123/kan-ftir-food-adulteration/main/data/foods/Kahve_Ta%C4%9F%C5%9Fi%C5%9F.xlsx",
        sha256="d4e2aadf93924ecf4c2e5ecc4275204b0af4ea1189ff58398e06133afd3eebd1",
        licence="CC BY 4.0",
        lab_id="Lab_A_YildizTech_Batayhi2026",
        split="dev",
        who_measured="Batayhi et al., Yildiz Technical University (Foods 2026)",
        instrument="Bruker Tensor 27 ATR-FTIR (600-3996 cm^-1)",
        truth_description="Roasted coffee (5 commercial brands) adulterated with malt flour (starch/carbohydrate) 5-50% w/w in 5% gravimetric steps.",
    ),
    ManifestFile(
        file_id="dev_orange_juice",
        rel_path="dev/dev_orange_juice.xlsx",
        url="https://raw.githubusercontent.com/abdulhamidbatayhi123/kan-ftir-food-adulteration/main/data/foods/meyve%20suyu%20ta%C4%9F%C5%9Fi%C5%9F.xlsx",
        sha256="0f2a07567ea542deed2c2a821af8be9008baefc4dadfa6a51dec0bd29322c2d3",
        licence="CC BY 4.0",
        lab_id="Lab_A_YildizTech_Batayhi2026",
        split="dev",
        who_measured="Batayhi et al., Yildiz Technical University (Foods 2026)",
        instrument="Bruker Tensor 27 ATR-FTIR (600-3996 cm^-1)",
        truth_description="Orange juice (5 commercial brands) adulterated with apple juice 5-50% w/w in 5% gravimetric steps.",
    ),
    ManifestFile(
        file_id="dev_asphalt_aging",
        rel_path="dev/PTF5_DB.db",
        url="https://raw.githubusercontent.com/TFHRC-ABML/AutoFTIR/main/example/PTF5_DB.db",
        sha256="79e1fe3bc1b7f8076c5a56a9704d821e6ebd58194ce989ae4bf542e957e47028",
        licence="GPL-3.0 (download-only, never committed)",
        lab_id="Lab_B_FHWA_TFHRC_Abdollahi2025",
        split="dev",
        who_measured="Abdollahi et al., U.S. Federal Highway Administration TFHRC-ABML (2025)",
        instrument="Mid-IR ATR-FTIR (400-3997 cm^-1)",
        truth_description="Unaged asphalt binders (ORG, 14 independent binders) vs standardized laboratory oxidative aging stages RTFO, 1PAV (20h), and 2PAV (40h) causing carbonyl C=O and sulfoxide S=O growth.",
    ),
    # ======================== HELD-OUT SPLIT (4 independent labs, 6 materials) ========================
    ManifestFile(
        file_id="holdout_fresh_meat",
        rel_path="holdout/FreshMeatFTIR.csv",
        url="https://raw.githubusercontent.com/QIBChemometrics/fresh-meat-ftir/main/FreshMeatFTIR.csv",
        sha256="a5d8738fea8c5aa4d8dade7cd731a7f385fb2f5ba7e24b83e0003b607cf7f5ae",
        licence="CC0-1.0",
        lab_id="Lab_H2_QIB_UK",
        split="holdout",
        who_measured="Al-Jowder et al., Quadram Institute Bioscience / IFR UK (1997)",
        instrument="ATR-FTIR MIR (1005-1868 cm^-1)",
        truth_description="Fresh minced chicken across 4 independent suppliers (leave-supplier-out unseen good) vs wrong-species substitution (pork, turkey).",
    ),
    ManifestFile(
        file_id="holdout_fruit_puree",
        rel_path="holdout/Fruit_purees_FTIR.csv",
        url="https://raw.githubusercontent.com/QIBChemometrics/fruit-puree-spectra/main/Fruit_purees_FTIR.csv",
        sha256="8facc537f7c000831cebfec24b2f3e5f0b394e6520be980a7587f0959dc76b98",
        licence="CC0-1.0",
        lab_id="Lab_H2_QIB_UK",
        split="holdout",
        who_measured="Holland / Kemsley et al., Quadram Institute Bioscience / IFR UK (1998)",
        instrument="ATR-FTIR MIR (899-1803 cm^-1)",
        truth_description="Fresh authentic strawberry purees (351 independent fruits) vs adulterated/other fruit purees (Neither) and raspberry purees.",
    ),
    ManifestFile(
        file_id="holdout_pvc_tape_pristine",
        rel_path="holdout/FTIRdataset_Pristine_Backing.csv",
        url="https://zenodo.org/api/records/20329120/files/FTIRdataset_Pristine_Backing.csv/content",
        sha256="68fb63ae4963ef6b36138719e7c81b53fcf6f78a62cd146128d9baabef7b293e",
        licence="CC BY 4.0",
        lab_id="Lab_H4_SHSU_NIJ_Buzzini2026",
        split="holdout",
        who_measured="Buzzini et al., Sam Houston State University / U.S. NIJ (2026)",
        instrument="ATR-FTIR MIR (652-1748 cm^-1)",
        truth_description="Pristine commercial PVC electrical tape backing across 15 independent lots (5 reps/lot) vs post-blast thermal/chemical degradation.",
    ),
    ManifestFile(
        file_id="holdout_pvc_tape_det1",
        rel_path="holdout/FTIRdataset_Det1_Backing.csv",
        url="https://zenodo.org/api/records/20329120/files/FTIRdataset_Det1_Backing.csv/content",
        sha256="7d48188ca8b7d3ec5bafc63968893afe3d03778dded629ca256d19563aa01bc4",
        licence="CC BY 4.0",
        lab_id="Lab_H4_SHSU_NIJ_Buzzini2026",
        split="holdout",
        who_measured="Buzzini et al., Sam Houston State University / U.S. NIJ (2026)",
        instrument="ATR-FTIR MIR (652-1748 cm^-1)",
        truth_description="Post-blast PVC electrical tape backing (Detonation 1; ester plasticizer loss, oxidation, filler shift).",
    ),
    ManifestFile(
        file_id="holdout_pvc_tape_det2",
        rel_path="holdout/FTIRdataset_Det2_Backing.csv",
        url="https://zenodo.org/api/records/20329120/files/FTIRdataset_Det2_Backing.csv/content",
        sha256="b35193cd8af6c1e4040a158e40f7c4746d3fe7196c49ca2165f3476dc1ca2a1c",
        licence="CC BY 4.0",
        lab_id="Lab_H4_SHSU_NIJ_Buzzini2026",
        split="holdout",
        who_measured="Buzzini et al., Sam Houston State University / U.S. NIJ (2026)",
        instrument="ATR-FTIR MIR (652-1748 cm^-1)",
        truth_description="Post-blast PVC electrical tape backing (Detonation 2; ester plasticizer loss, oxidation, filler shift).",
    ),
    ManifestFile(
        file_id="holdout_wood_coatings",
        rel_path="holdout/PDST_GAWNSPLS_data_and_codes.zip",
        url="https://zenodo.org/api/records/22971354/files/PDST_GAWNSPLS_data_and_codes.zip/content",
        sha256="555c18a2f9836e3ebe52cad2110d6d7abb944629c45e587bbef0936023f086ab",
        licence="CC BY 4.0",
        lab_id="Lab_H5_WoodCoatings_Teramoto2026",
        split="holdout",
        who_measured="Teramoto et al. (Zenodo 22971354, 2026)",
        instrument="ATR-FTIR MIR (400-4000 cm^-1)",
        truth_description="Alkyd (PC) and acrylic (SFC) wood coatings across 2 independent xenon-lamp campaigns (60 W/m^2 vs 120 W/m^2 unseen unexposed controls), progressive weathering 100-1500 h, and wrong coating chemistry.",
    ),
    ManifestFile(
        file_id="holdout_analgesics",
        rel_path="holdout/analgesics.csv",
        url="https://zenodo.org/api/records/20517832/files/analgesics.csv/content",
        sha256="f45dac833f25259628d34f6e58db2f59fab89d679641ba55f53b8276d1ce795c",
        licence="CC BY 4.0",
        lab_id="Lab_H6_ParaguayOTC_Zenodo20517832",
        split="holdout",
        who_measured="Commercial OTC Analgesics ATR-FTIR dataset (Zenodo 20517832, 2026)",
        instrument="ATR-FTIR MIR (400-4000 cm^-1)",
        truth_description="Commercial Acetaminophen tablets (50 samples, disjoint-block unseen good) vs wrong-API tablets (Aspirin, Ibuprofen).",
    ),
)

MANIFEST_BY_ID: dict[str, ManifestFile] = {m.file_id: m for m in MANIFEST}


# ---------------------------------------------------------------------------
# Download & SHA-256 Verification
# ---------------------------------------------------------------------------

def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def ensure_file(mf: ManifestFile) -> Path:
    dest = CACHE_ROOT / mf.rel_path
    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.exists():
        got = sha256_file(dest)
        if got == mf.sha256:
            return dest
        raise RuntimeError(
            f"SHA-256 mismatch for cached {dest}: got {got}, expected {mf.sha256}. "
            f"Delete corrupted file and re-run `prepare`."
        )

    last_err: Exception | None = None
    for attempt in range(1, 4):
        try:
            req = urllib.request.Request(
                mf.url,
                headers={"User-Agent": "spectra-axiom-side-lot/1.0"},
            )
            with urllib.request.urlopen(req, timeout=60) as resp:
                data = resp.read()
            tmp = dest.with_suffix(dest.suffix + ".part")
            tmp.write_bytes(data)
            got = sha256_file(tmp)
            if got != mf.sha256:
                tmp.unlink(missing_ok=True)
                raise RuntimeError(
                    f"SHA-256 mismatch downloading {mf.file_id} from {mf.url}: "
                    f"got {got}, expected {mf.sha256}"
                )
            tmp.replace(dest)
            return dest
        except (urllib.error.HTTPError, urllib.error.URLError, TimeoutError, OSError) as exc:
            last_err = exc
            if attempt < 3:
                time.sleep(2.0 * attempt)
    raise RuntimeError(f"Failed to download {mf.file_id} from {mf.url}: {last_err}")


def prepare_split(split: str) -> None:
    targets = [m for m in MANIFEST if split == "all" or m.split == split]
    for mf in targets:
        p = ensure_file(mf)
        size_b = p.stat().st_size
        print(f"[OK] {mf.split:7s} | {mf.file_id:26s} | {size_b:10d} B | {mf.sha256}")


# ---------------------------------------------------------------------------
# Dataset Data Structures
# ---------------------------------------------------------------------------

@dataclass
class RawRecord:
    sample_id: str
    group_id: str
    is_changed: bool
    dose_label: str | None
    wn: np.ndarray | None  # None in schema-only mode for holdout
    y: np.ndarray | None   # None in schema-only mode for holdout
    truth_tags: tuple[str, ...] = ()


@dataclass
class FoldSpec:
    fold_name: str
    train_good: list[RawRecord]
    unseen_good: list[RawRecord]
    changed: list[RawRecord]


@dataclass
class DatasetTask:
    dataset_id: str
    split: str
    lab_id: str
    material_name: str
    modality: str
    wn_min: float
    wn_max: float
    n_channels: int
    dose_order: tuple[str, ...]
    truth_tags: tuple[str, ...]
    folds: list[FoldSpec]


def _select_evenly(items: list[RawRecord], k: int) -> list[RawRecord]:
    """Deterministically pick k evenly spaced items from a non-empty list."""
    if k >= len(items):
        return list(items)
    idx = np.linspace(0, len(items) - 1, k, dtype=int)
    seen: set[int] = set()
    out: list[RawRecord] = []
    for i in idx:
        ii = int(i)
        while ii in seen and ii + 1 < len(items):
            ii += 1
        seen.add(ii)
        out.append(items[ii])
    return out


def _stratified_train_select(
    groups_to_recs: dict[str, list[RawRecord]],
    target_n: int = 16,
) -> list[RawRecord]:
    """Deterministically select 5..20 training good spectra across training groups."""
    groups = sorted(groups_to_recs.keys())
    if not groups:
        raise ValueError("No training groups available")
    total_avail = sum(len(groups_to_recs[g]) for g in groups)
    target = min(target_n, total_avail)
    assert 5 <= target <= 20, f"Training sample count {target} outside [5, 20]"

    base = target // len(groups)
    rem = target % len(groups)
    selected: list[RawRecord] = []
    for idx, g in enumerate(groups):
        want = base + (1 if idx < rem else 0)
        if want > 0:
            selected.extend(_select_evenly(groups_to_recs[g], want))
    # Top up deterministically if any group had fewer than `want`
    if len(selected) < target:
        used_ids = {id(r) for r in selected}
        for g in groups:
            for r in groups_to_recs[g]:
                if id(r) not in used_ids:
                    selected.append(r)
                    used_ids.add(id(r))
                    if len(selected) >= target:
                        break
            if len(selected) >= target:
                break
    assert 5 <= len(selected) <= 20, f"Selected {len(selected)} training spectra, expected 5..20"
    return selected


# ---------------------------------------------------------------------------
# DEV Loaders (Full Data)
# ---------------------------------------------------------------------------

def _parse_batayhi_brand(sample_id: str, mode: str) -> str:
    s = str(sample_id).strip()
    if mode == "olive":
        if s.upper().startswith("Z") and len(s) >= 2 and s[1].isdigit():
            return f"Brand_{s[1]}"
        if s and s[0].isdigit():
            return f"Brand_{s[0]}"
        raise ValueError(f"Unexpected olive oil sample_id: {s!r}")
    if mode == "coffee":
        if s and s[0].isdigit():
            return f"Brand_{s[0]}"
        raise ValueError(f"Unexpected coffee sample_id: {s!r}")
    if mode == "orange":
        m = re.match(r"^[pP]([1-5])", s)
        if m:
            return f"Brand_{m.group(1)}"
        raise ValueError(f"Unexpected orange juice sample_id: {s!r}")
    raise ValueError(mode)


def _load_batayhi_excel(
    *,
    file_id: str,
    sheet_name: str,
    header_row: int,
    brand_mode: str,
    material_name: str,
    dose_unit: str,
    truth_tags: tuple[str, ...],
    schema_only: bool,
) -> DatasetTask:
    mf = MANIFEST_BY_ID[file_id]
    path = ensure_file(mf)
    df = pd.read_excel(path, sheet_name=sheet_name, header=header_row)
    wn_cols = df.columns[4:]
    wn = np.array([float(c) for c in wn_cols], dtype=np.float64)
    # Sort ascending
    order = np.argsort(wn)
    wn_sorted = wn[order]

    # Filter out rows with missing adulteration flag
    valid_df = df[df.iloc[:, 1].notna()].reset_index(drop=True)
    y_mat = None if schema_only else valid_df.iloc[:, 4:].to_numpy(dtype=np.float64)[:, order]

    recs: list[RawRecord] = []
    doses_seen: set[float] = set()
    for i in range(len(valid_df)):
        sid = str(valid_df.iloc[i, 0]).strip()
        flag = int(round(float(valid_df.iloc[i, 1])))
        dose_val = float(valid_df.iloc[i, 3])
        brand = _parse_batayhi_brand(sid, brand_mode)
        is_changed = bool(flag == 1)
        if is_changed:
            doses_seen.add(dose_val)
            dlabel = f"{int(round(dose_val))}{dose_unit}"
        else:
            dlabel = None
        recs.append(
            RawRecord(
                sample_id=f"{file_id}_{i:04d}_{sid}",
                group_id=brand,
                is_changed=is_changed,
                dose_label=dlabel,
                wn=None if schema_only else wn_sorted,
                y=None if schema_only else y_mat[i],
                truth_tags=truth_tags if is_changed else (),
            )
        )

    brands = sorted({r.group_id for r in recs if not r.is_changed})
    folds: list[FoldSpec] = []
    for held_brand in brands:
        train_groups: dict[str, list[RawRecord]] = collections.defaultdict(list)
        unseen_good: list[RawRecord] = []
        changed: list[RawRecord] = []
        for r in recs:
            if not r.is_changed:
                if r.group_id == held_brand:
                    unseen_good.append(r)
                else:
                    train_groups[r.group_id].append(r)
            else:
                if r.group_id == held_brand:
                    changed.append(r)
        train_good = _stratified_train_select(train_groups, target_n=16)
        folds.append(
            FoldSpec(
                fold_name=f"leave_{held_brand}_out",
                train_good=train_good,
                unseen_good=unseen_good,
                changed=changed,
            )
        )

    dose_order = tuple(f"{int(round(d))}{dose_unit}" for d in sorted(doses_seen))
    return DatasetTask(
        dataset_id=file_id,
        split="dev",
        lab_id=mf.lab_id,
        material_name=material_name,
        modality="diamond_atr",
        wn_min=float(wn_sorted[0]),
        wn_max=float(wn_sorted[-1]),
        n_channels=int(wn_sorted.size),
        dose_order=dose_order,
        truth_tags=truth_tags,
        folds=folds,
    )


def _load_dev_asphalt_aging(schema_only: bool) -> DatasetTask:
    mf = MANIFEST_BY_ID["dev_asphalt_aging"]
    path = ensure_file(mf)
    truth_tags = ("oxidation_carbonyl", "sulfoxide", "hydroxyl_oh", "carboxylic_acid")

    con = sqlite3.connect(str(path))
    cur = con.cursor()
    rows = cur.execute(
        """
        SELECT id, Bnumber, Lab_Aging, RepNumber,
               RawWavenumber, RawWavenumber_dtype,
               RawAbsorbance, RawAbsorbance_dtype
        FROM FTIR
        WHERE IsOutlier = 0 AND Lab_Aging IN ('ORG', 'RTFO', '1PAV', '2PAV')
        ORDER BY Lab_Aging, Bnumber, RepNumber, id
        """
    ).fetchall()
    con.close()

    wn_mins: list[float] = []
    wn_maxs: list[float] = []
    n_ch_list: list[int] = []
    org_by_binder: dict[int, list[RawRecord]] = collections.defaultdict(list)
    aged_recs: list[tuple[int, RawRecord]] = []

    for row_id, bnum, aging, rep, wn_blob, wn_dt, ab_blob, ab_dt in rows:
        wn_raw = np.frombuffer(wn_blob, dtype=wn_dt).astype(np.float64)
        order = np.argsort(wn_raw)
        wn_s = wn_raw[order]
        wn_mins.append(float(wn_s[0]))
        wn_maxs.append(float(wn_s[-1]))
        n_ch_list.append(int(wn_s.size))
        y_s = None if schema_only else np.frombuffer(ab_blob, dtype=ab_dt).astype(np.float64)[order]

        is_changed = aging != "ORG"
        rec = RawRecord(
            sample_id=f"asphalt_B{bnum}_{aging}_r{rep}_{row_id}",
            group_id=f"B{bnum}",
            is_changed=is_changed,
            dose_label=aging if is_changed else None,
            wn=None if schema_only else wn_s,
            y=y_s,
            truth_tags=truth_tags if is_changed else (),
        )
        if not is_changed:
            org_by_binder[int(bnum)].append(rec)
        else:
            aged_recs.append((int(bnum), rec))

    org_binders = sorted(org_by_binder.keys())
    n_folds = 5
    # Deterministic partition of the 14 ORG binders into 5 folds (sizes 3,3,3,3,2)
    binder_to_fold: dict[int, int] = {b: i % n_folds for i, b in enumerate(org_binders)}

    # Partition aged binders deterministically across the 5 folds so each aged spectrum is tested once
    extra_binders = sorted({b for b, _ in aged_recs if b not in binder_to_fold})
    for idx, b in enumerate(extra_binders):
        binder_to_fold[b] = idx % n_folds

    folds: list[FoldSpec] = []
    for f_idx in range(n_folds):
        train_groups: dict[str, list[RawRecord]] = {}
        unseen_good: list[RawRecord] = []
        for b in org_binders:
            if binder_to_fold[b] == f_idx:
                unseen_good.extend(org_by_binder[b])
            else:
                train_groups[f"B{b}"] = org_by_binder[b]
        train_good = _stratified_train_select(train_groups, target_n=16)
        changed = [rec for b, rec in aged_recs if binder_to_fold[b] == f_idx]
        folds.append(
            FoldSpec(
                fold_name=f"binder_fold_{f_idx}",
                train_good=train_good,
                unseen_good=unseen_good,
                changed=changed,
            )
        )

    return DatasetTask(
        dataset_id="dev_asphalt_aging",
        split="dev",
        lab_id=mf.lab_id,
        material_name="Asphalt Binder (ORG)",
        modality="diamond_atr",
        wn_min=float(min(wn_mins)),
        wn_max=float(max(wn_maxs)),
        n_channels=int(round(float(np.median(n_ch_list)))),
        dose_order=("RTFO", "1PAV", "2PAV"),
        truth_tags=truth_tags,
        folds=folds,
    )


# ---------------------------------------------------------------------------
# HELD-OUT Loaders (Header/Label-Only when schema_only=True!)
# ---------------------------------------------------------------------------

def _load_holdout_fresh_meat(schema_only: bool) -> DatasetTask:
    mf = MANIFEST_BY_ID["holdout_fresh_meat"]
    path = ensure_file(mf)
    truth_tags = ("amide_protein", "ester_lipid", "carbohydrate_coc", "aliphatic_ch", "hydroxyl_oh")

    with path.open("r", encoding="utf-8", errors="replace") as f:
        header = [c.strip() for c in f.readline().strip().split(",")]
    sample_cols = header[1:]

    if schema_only:
        df_wn = pd.read_csv(path, usecols=[0])
        wn = df_wn.iloc[:, 0].to_numpy(dtype=np.float64)
        y_mat = None
    else:
        df_all = pd.read_csv(path)
        wn = df_all.iloc[:, 0].to_numpy(dtype=np.float64)
        y_mat = df_all.iloc[:, 1:].to_numpy(dtype=np.float64).T  # shape (n_samples, n_wn)

    order = np.argsort(wn)
    wn_s = wn[order]
    if y_mat is not None:
        y_mat = y_mat[:, order]

    chicken_by_sup: dict[str, list[RawRecord]] = collections.defaultdict(list)
    pork_by_sup: dict[str, list[RawRecord]] = collections.defaultdict(list)
    turkey_recs: list[RawRecord] = []

    for idx, col in enumerate(sample_cols):
        parts = col.split("_")
        species, supplier = parts[0], parts[1]
        is_changed = species != "FreshChicken"
        dose = None if not is_changed else ("Pork" if species == "FreshPork" else "Turkey")
        rec = RawRecord(
            sample_id=f"meat_{idx:03d}_{col}",
            group_id=supplier,
            is_changed=is_changed,
            dose_label=dose,
            wn=None if schema_only else wn_s,
            y=None if schema_only else y_mat[idx],
            truth_tags=truth_tags if is_changed else (),
        )
        if species == "FreshChicken":
            chicken_by_sup[supplier].append(rec)
        elif species == "FreshPork":
            pork_by_sup[supplier].append(rec)
        else:
            turkey_recs.append(rec)

    suppliers = sorted(chicken_by_sup.keys())
    folds: list[FoldSpec] = []
    for f_idx, held_sup in enumerate(suppliers):
        train_groups = {s: chicken_by_sup[s] for s in suppliers if s != held_sup}
        train_good = _stratified_train_select(train_groups, target_n=15)
        unseen_good = list(chicken_by_sup[held_sup])
        turkey_slice = [r for i, r in enumerate(turkey_recs) if i % len(suppliers) == f_idx]
        changed = list(pork_by_sup.get(held_sup, [])) + turkey_slice
        folds.append(
            FoldSpec(
                fold_name=f"leave_{held_sup}_out",
                train_good=train_good,
                unseen_good=unseen_good,
                changed=changed,
            )
        )

    return DatasetTask(
        dataset_id="holdout_fresh_meat",
        split="holdout",
        lab_id=mf.lab_id,
        material_name="Fresh Chicken (Minced)",
        modality="diamond_atr",
        wn_min=float(wn_s[0]),
        wn_max=float(wn_s[-1]),
        n_channels=int(wn_s.size),
        dose_order=("Pork", "Turkey"),
        truth_tags=truth_tags,
        folds=folds,
    )


def _load_holdout_fruit_puree(schema_only: bool) -> DatasetTask:
    mf = MANIFEST_BY_ID["holdout_fruit_puree"]
    path = ensure_file(mf)
    truth_tags = ("carbohydrate_coc", "hydroxyl_oh", "carboxylic_acid", "ester_carbonyl")

    with path.open("r", encoding="utf-8", errors="replace") as f:
        r0 = f.readline().strip().split(",")
        r1 = f.readline().strip().split(",")
        r2 = f.readline().strip().split(",")
        r3 = f.readline().strip().split(",")
    labels_raw = [x.strip().lower() for x in r3[1:]]

    if schema_only:
        df_wn = pd.read_csv(path, skiprows=4, header=None, usecols=[0])
        wn = df_wn.iloc[:, 0].to_numpy(dtype=np.float64)
        y_mat = None
    else:
        df_num = pd.read_csv(path, skiprows=4, header=None)
        wn = df_num.iloc[:, 0].to_numpy(dtype=np.float64)
        y_mat = df_num.iloc[:, 1:].to_numpy(dtype=np.float64).T

    order = np.argsort(wn)
    wn_s = wn[order]
    if y_mat is not None:
        y_mat = y_mat[:, order]

    straw_recs: list[RawRecord] = []
    other_recs: list[RawRecord] = []
    for idx, lab in enumerate(labels_raw):
        is_straw = lab == "strawberry"
        dose = None if is_straw else ("Raspberry" if lab == "raspberry" else "Neither_adul")
        rec = RawRecord(
            sample_id=f"puree_{idx:04d}_{lab}",
            group_id=f"block_{idx}",
            is_changed=not is_straw,
            dose_label=dose,
            wn=None if schema_only else wn_s,
            y=None if schema_only else y_mat[idx],
            truth_tags=truth_tags if not is_straw else (),
        )
        if is_straw:
            straw_recs.append(rec)
        else:
            other_recs.append(rec)

    # Partition independent fresh strawberry fruits into 5 contiguous disjoint blocks
    n_folds = 5
    blocks = np.array_split(np.arange(len(straw_recs)), n_folds)
    straw_blocks: dict[str, list[RawRecord]] = {}
    for b_idx, arr in enumerate(blocks):
        bname = f"FruitBlock_{b_idx}"
        straw_blocks[bname] = []
        for ii in arr:
            r = straw_recs[int(ii)]
            r.group_id = bname
            straw_blocks[bname].append(r)

    folds: list[FoldSpec] = []
    for f_idx in range(n_folds):
        held = f"FruitBlock_{f_idx}"
        train_groups = {k: v for k, v in straw_blocks.items() if k != held}
        train_good = _stratified_train_select(train_groups, target_n=16)
        unseen_good = list(straw_blocks[held])
        changed = [r for i, r in enumerate(other_recs) if i % n_folds == f_idx]
        folds.append(
            FoldSpec(
                fold_name=f"leave_{held}_out",
                train_good=train_good,
                unseen_good=unseen_good,
                changed=changed,
            )
        )

    return DatasetTask(
        dataset_id="holdout_fruit_puree",
        split="holdout",
        lab_id=mf.lab_id,
        material_name="Strawberry Puree",
        modality="diamond_atr",
        wn_min=float(wn_s[0]),
        wn_max=float(wn_s[-1]),
        n_channels=int(wn_s.size),
        dose_order=("Neither_adul", "Raspberry"),
        truth_tags=truth_tags,
        folds=folds,
    )


def _load_holdout_pvc_tape(schema_only: bool) -> DatasetTask:
    mf_p = MANIFEST_BY_ID["holdout_pvc_tape_pristine"]
    mf_1 = MANIFEST_BY_ID["holdout_pvc_tape_det1"]
    mf_2 = MANIFEST_BY_ID["holdout_pvc_tape_det2"]
    p_prist = ensure_file(mf_p)
    p_det1 = ensure_file(mf_1)
    p_det2 = ensure_file(mf_2)
    truth_tags = (
        "ester_plasticizer",
        "oxidation_carbonyl",
        "carbonate_filler",
        "c_cl_pvc",
        "aromatic_ring",
        "aliphatic_ch",
        "aryl_co",
    )

    with p_prist.open("r", encoding="utf-8", errors="replace") as f:
        hdr = [c.strip().strip('"') for c in f.readline().strip().split(",")]
    wn = np.array([float(x) for x in hdr[3:]], dtype=np.float64)
    order = np.argsort(wn)
    wn_s = wn[order]

    def _read_pvc_csv(p: Path, dose: str | None) -> list[RawRecord]:
        if schema_only:
            df = pd.read_csv(p, usecols=[0, 1, 2])
            y_mat = None
        else:
            df = pd.read_csv(p)
            y_mat = df.iloc[:, 3:].to_numpy(dtype=np.float64)[:, order]
        out: list[RawRecord] = []
        for i in range(len(df)):
            gid = f"Lot_{int(df.iloc[i, 0]):02d}"
            sname = str(df.iloc[i, 1])
            is_changed = dose is not None
            out.append(
                RawRecord(
                    sample_id=f"pvc_{dose or 'Pristine'}_{gid}_{sname}_{i:03d}",
                    group_id=gid,
                    is_changed=is_changed,
                    dose_label=dose,
                    wn=None if schema_only else wn_s,
                    y=None if schema_only else y_mat[i],
                    truth_tags=truth_tags if is_changed else (),
                )
            )
        return out

    pristine_recs = _read_pvc_csv(p_prist, None)
    det1_recs = _read_pvc_csv(p_det1, "Det1")
    det2_recs = _read_pvc_csv(p_det2, "Det2")

    pristine_by_lot: dict[str, list[RawRecord]] = collections.defaultdict(list)
    for r in pristine_recs:
        pristine_by_lot[r.group_id].append(r)
    lots = sorted(pristine_by_lot.keys())

    n_folds = 5
    lot_to_fold = {lot: idx % n_folds for idx, lot in enumerate(lots)}
    det1_lots = sorted({r.group_id for r in det1_recs})
    det2_lots = sorted({r.group_id for r in det2_recs})
    det1_fold = {lot: idx % n_folds for idx, lot in enumerate(det1_lots)}
    det2_fold = {lot: idx % n_folds for idx, lot in enumerate(det2_lots)}

    folds: list[FoldSpec] = []
    for f_idx in range(n_folds):
        train_groups = {lot: pristine_by_lot[lot] for lot in lots if lot_to_fold[lot] != f_idx}
        train_good = _stratified_train_select(train_groups, target_n=12)
        unseen_good = [r for lot in lots if lot_to_fold[lot] == f_idx for r in pristine_by_lot[lot]]
        changed = (
            [r for r in det1_recs if det1_fold[r.group_id] == f_idx]
            + [r for r in det2_recs if det2_fold[r.group_id] == f_idx]
        )
        folds.append(
            FoldSpec(
                fold_name=f"pvc_lot_fold_{f_idx}",
                train_good=train_good,
                unseen_good=unseen_good,
                changed=changed,
            )
        )

    return DatasetTask(
        dataset_id="holdout_pvc_tape",
        split="holdout",
        lab_id=mf_p.lab_id,
        material_name="PVC Electrical Tape Backing",
        modality="diamond_atr",
        wn_min=float(wn_s[0]),
        wn_max=float(wn_s[-1]),
        n_channels=int(wn_s.size),
        dose_order=("Det1", "Det2"),
        truth_tags=truth_tags,
        folds=folds,
    )


def _load_holdout_wood_coating(coating: str, schema_only: bool) -> DatasetTask:
    """coating in {'alkyd', 'acrylic'}."""
    mf = MANIFEST_BY_ID["holdout_wood_coatings"]
    path = ensure_file(mf)
    assert coating in ("alkyd", "acrylic")
    own_prefix = "PC" if coating == "alkyd" else "SFC"
    other_prefix = "SFC" if coating == "alkyd" else "PC"
    material_name = "Alkyd Wood Coating (PC)" if coating == "alkyd" else "Acrylic Wood Coating (SFC)"
    dataset_id = f"holdout_wood_coatings_{coating}"
    truth_tags = (
        "oxidation_carbonyl",
        "ester_carbonyl",
        "ester_plasticizer",
        "hydroxyl_oh",
        "carboxylic_acid",
        "aromatic_ring",
        "aryl_co",
    )

    def _read_zip_csv(zf: zipfile.ZipFile, member: str, camp: str, is_wrong_mat: bool) -> tuple[np.ndarray, list[RawRecord]]:
        with zf.open(member) as f:
            hdr = f.readline().decode("utf-8-sig", errors="replace").strip().split(",")
        wn = np.array([float(x) for x in hdr[2:]], dtype=np.float64)
        order = np.argsort(wn)
        wn_s = wn[order]
        with zf.open(member) as f:
            if schema_only:
                df = pd.read_csv(f, usecols=[0, 1])
                y_mat = None
            else:
                df = pd.read_csv(f)
                y_mat = df.iloc[:, 2:].to_numpy(dtype=np.float64)[:, order]
        recs: list[RawRecord] = []
        for i in range(len(df)):
            t_hr = int(round(float(df.iloc[i, 1])))
            if is_wrong_mat and t_hr != 0:
                continue
            is_changed = is_wrong_mat or (t_hr > 0)
            dose = "wrong_coating" if is_wrong_mat else (f"{t_hr}h" if t_hr > 0 else None)
            recs.append(
                RawRecord(
                    sample_id=f"{dataset_id}_{camp}_{'wrong' if is_wrong_mat else f't{t_hr}'}_{i:03d}",
                    group_id=camp,
                    is_changed=is_changed,
                    dose_label=dose,
                    wn=None if schema_only else wn_s,
                    y=None if schema_only else y_mat[i],
                    truth_tags=truth_tags if is_changed else (),
                )
            )
        return wn_s, recs

    with zipfile.ZipFile(path) as zf:
        wn_60, own_60 = _read_zip_csv(zf, f"PDST_GAWNSPLS_data_and_codes/01_data/{own_prefix}_60W.csv", "60W", False)
        wn_120, own_120 = _read_zip_csv(zf, f"PDST_GAWNSPLS_data_and_codes/01_data/{own_prefix}_120W.csv", "120W", False)
        _, oth_60 = _read_zip_csv(zf, f"PDST_GAWNSPLS_data_and_codes/01_data/{other_prefix}_60W.csv", "60W", True)
        _, oth_120 = _read_zip_csv(zf, f"PDST_GAWNSPLS_data_and_codes/01_data/{other_prefix}_120W.csv", "120W", True)

    good_60 = [r for r in own_60 if not r.is_changed]
    aged_60 = [r for r in own_60 if r.is_changed]
    good_120 = [r for r in own_120 if not r.is_changed]
    aged_120 = [r for r in own_120 if r.is_changed]

    folds = [
        FoldSpec(
            fold_name="train_60W_test_120W",
            train_good=good_60,
            unseen_good=good_120,
            changed=aged_120 + oth_120,
        ),
        FoldSpec(
            fold_name="train_120W_test_60W",
            train_good=good_120,
            unseen_good=good_60,
            changed=aged_60 + oth_60,
        ),
    ]

    return DatasetTask(
        dataset_id=dataset_id,
        split="holdout",
        lab_id=mf.lab_id,
        material_name=material_name,
        modality="diamond_atr",
        wn_min=float(min(wn_60[0], wn_120[0])),
        wn_max=float(max(wn_60[-1], wn_120[-1])),
        n_channels=int(wn_60.size),
        dose_order=("100h", "200h", "300h", "400h", "500h", "750h", "1000h", "1250h", "1500h", "wrong_coating"),
        truth_tags=truth_tags,
        folds=folds,
    )


def _load_holdout_analgesics(schema_only: bool) -> DatasetTask:
    mf = MANIFEST_BY_ID["holdout_analgesics"]
    path = ensure_file(mf)
    truth_tags = (
        "ester_carbonyl",
        "ester_plasticizer",
        "carboxylic_acid",
        "oxidation_carbonyl",
        "aromatic_ring",
        "amide_protein",
        "aliphatic_ch",
        "hydroxyl_oh",
        "aryl_co",
    )

    with path.open("r", encoding="utf-8", errors="replace") as f:
        header = [c.strip() for c in f.readline().strip().split(",")]
    classes = header[1:]

    if schema_only:
        df_wn = pd.read_csv(path, usecols=[0])
        wn = df_wn.iloc[:, 0].to_numpy(dtype=np.float64)
        y_mat = None
    else:
        df_all = pd.read_csv(path)
        wn = df_all.iloc[:, 0].to_numpy(dtype=np.float64)
        y_mat = df_all.iloc[:, 1:].to_numpy(dtype=np.float64).T

    order = np.argsort(wn)
    wn_s = wn[order]
    if y_mat is not None:
        y_mat = y_mat[:, order]

    ace_recs: list[RawRecord] = []
    asp_recs: list[RawRecord] = []
    ibu_recs: list[RawRecord] = []
    for idx, cls in enumerate(classes):
        is_changed = cls != "Acetaminophen"
        rec = RawRecord(
            sample_id=f"analgesic_{idx:03d}_{cls}",
            group_id=cls,
            is_changed=is_changed,
            dose_label=cls if is_changed else None,
            wn=None if schema_only else wn_s,
            y=None if schema_only else y_mat[idx],
            truth_tags=truth_tags if is_changed else (),
        )
        if cls == "Acetaminophen":
            ace_recs.append(rec)
        elif cls == "Aspirin":
            asp_recs.append(rec)
        else:
            ibu_recs.append(rec)

    n_folds = 5
    ace_blocks = np.array_split(np.arange(len(ace_recs)), n_folds)
    block_map: dict[str, list[RawRecord]] = {}
    for b_idx, arr in enumerate(ace_blocks):
        bname = f"TabBlock_{b_idx}"
        block_map[bname] = [ace_recs[int(i)] for i in arr]

    folds: list[FoldSpec] = []
    for f_idx in range(n_folds):
        held = f"TabBlock_{f_idx}"
        train_groups = {k: v for k, v in block_map.items() if k != held}
        train_good = _stratified_train_select(train_groups, target_n=16)
        unseen_good = list(block_map[held])
        changed = (
            [r for i, r in enumerate(asp_recs) if i % n_folds == f_idx]
            + [r for i, r in enumerate(ibu_recs) if i % n_folds == f_idx]
        )
        folds.append(
            FoldSpec(
                fold_name=f"leave_{held}_out",
                train_good=train_good,
                unseen_good=unseen_good,
                changed=changed,
            )
        )

    return DatasetTask(
        dataset_id="holdout_analgesics",
        split="holdout",
        lab_id=mf.lab_id,
        material_name="Acetaminophen Tablets (OTC)",
        modality="diamond_atr",
        wn_min=float(wn_s[0]),
        wn_max=float(wn_s[-1]),
        n_channels=int(wn_s.size),
        dose_order=("Aspirin", "Ibuprofen"),
        truth_tags=truth_tags,
        folds=folds,
    )


def load_tasks(split: str, *, schema_only: bool) -> list[DatasetTask]:
    tasks: list[DatasetTask] = []
    if split in ("dev", "all"):
        tasks.append(
            _load_batayhi_excel(
                file_id="dev_olive_oil",
                sheet_name="Sayfa7",
                header_row=1,
                brand_mode="olive",
                material_name="Extra Virgin Olive Oil",
                dose_unit="%",
                truth_tags=("ester_lipid", "alkene_unsat", "aliphatic_ch"),
                schema_only=schema_only,
            )
        )
        tasks.append(
            _load_batayhi_excel(
                file_id="dev_coffee",
                sheet_name="Sayfa4",
                header_row=0,
                brand_mode="coffee",
                material_name="Roasted Coffee",
                dose_unit="%",
                truth_tags=("carbohydrate_coc", "hydroxyl_oh"),
                schema_only=schema_only,
            )
        )
        tasks.append(
            _load_batayhi_excel(
                file_id="dev_orange_juice",
                sheet_name="Sayfa2",
                header_row=0,
                brand_mode="orange",
                material_name="Orange Juice",
                dose_unit="%",
                truth_tags=("carbohydrate_coc", "hydroxyl_oh", "carboxylic_acid", "ester_carbonyl"),
                schema_only=schema_only,
            )
        )
        tasks.append(_load_dev_asphalt_aging(schema_only=schema_only))

    if split in ("holdout", "all"):
        tasks.append(_load_holdout_fresh_meat(schema_only=schema_only))
        tasks.append(_load_holdout_fruit_puree(schema_only=schema_only))
        tasks.append(_load_holdout_pvc_tape(schema_only=schema_only))
        tasks.append(_load_holdout_wood_coating("alkyd", schema_only=schema_only))
        tasks.append(_load_holdout_wood_coating("acrylic", schema_only=schema_only))
        tasks.append(_load_holdout_analgesics(schema_only=schema_only))

    return tasks


# ---------------------------------------------------------------------------
# Schema-Only Verification (ZERO Model Calls)
# ---------------------------------------------------------------------------

def verify_schema(split: str) -> None:
    tasks = load_tasks(split, schema_only=True)
    labs = sorted({t.lab_id for t in tasks})
    print(f"=== VERIFY-SCHEMA ({split.upper()}) — {len(tasks)} materials across {len(labs)} independent labs (ZERO model calls) ===")
    hdr = (
        f"{'Dataset ID':30s} | {'Lab ID':32s} | {'WN Range (cm^-1)':17s} | "
        f"{'Folds':5s} | {'TrainGood':9s} | {'UnseenGood':10s} | {'Changed':7s} | {'Doses'}"
    )
    print(hdr)
    print("-" * len(hdr))
    for t in tasks:
        n_tr_list = [len(f.train_good) for f in t.folds]
        assert all(5 <= n <= 20 for n in n_tr_list), f"{t.dataset_id}: train counts {n_tr_list} violate 5..20!"
        # Assert zero sample_id overlap between train_good and unseen_good in every fold
        for f in t.folds:
            tr_ids = {r.sample_id for r in f.train_good}
            ug_ids = {r.sample_id for r in f.unseen_good}
            assert tr_ids.isdisjoint(ug_ids), f"{t.dataset_id}/{f.fold_name}: train/unseen overlap!"
        n_ug = sum(len(f.unseen_good) for f in t.folds)
        n_ch = sum(len(f.changed) for f in t.folds)
        tr_str = f"{min(n_tr_list)}-{max(n_tr_list)}" if min(n_tr_list) != max(n_tr_list) else f"{n_tr_list[0]}"
        print(
            f"{t.dataset_id:30s} | {t.lab_id:32s} | {t.wn_min:6.1f} - {t.wn_max:6.1f}   | "
            f"{len(t.folds):5d} | {tr_str:9s} | {n_ug:10d} | {n_ch:7d} | {', '.join(t.dose_order)}"
        )
        print(f"   truth_tags: {', '.join(t.truth_tags)}")
    assert len(tasks) >= 3, f"Split {split} has < 3 materials!"
    assert len(labs) >= 2, f"Split {split} has < 2 independent labs!"
    print(f"[OK] Schema check passed for split={split}: {len(tasks)} materials, {len(labs)} independent labs.")


# ---------------------------------------------------------------------------
# Chemistry-Grounded Change-Naming Precision Evaluator
# ---------------------------------------------------------------------------

GOLDEN_CLUE_TO_TAGS: dict[str, set[str]] = {
    "silicone_pdms": {"silicone_pdms"},
    "ester_plasticizer": {"ester_plasticizer", "ester_lipid", "ester_carbonyl"},
    "oxidation_carbonyl": {"oxidation_carbonyl", "carboxylic_acid", "ester_carbonyl"},
    "amide_slip_agent": {"amide_protein", "amide_slip"},
    "moisture_hydroxyl": {"hydroxyl_oh"},
    "carbonate_filler": {"carbonate_filler"},
    "silicate_talc_silica": {"silicate_talc"},
    "nitrile_rubber_cyanide": {"nitrile"},
    "isocyanate_unreacted": {"isocyanate"},
    "aromatic_contaminant": {"aromatic_ring"},
    "fluoropolymer_ptfe": {"fluoropolymer"},
    "sulfate_barium": {"sulfate"},
    # Forward-compatible explicit chemical clue IDs (if added in Phase 2)
    "carbohydrate_polysaccharide": {"carbohydrate_coc"},
    "sulfoxide_aging": {"sulfoxide"},
    "carboxylic_acid": {"carboxylic_acid"},
    "alkene_unsaturation": {"alkene_unsat"},
    "aliphatic_hydrocarbon": {"aliphatic_ch"},
    "organochlorine_pvc": {"c_cl_pvc"},
    "ester_lipid": {"ester_lipid", "ester_carbonyl"},
}

LAB_TOOLS_ABSTAIN = "Vùng dấu vân tay đặc thù (cần đối chiếu cấu tử)"


def _lab_tools_hint_to_tags(hint_vi: str) -> set[str]:
    h = hint_vi.strip()
    if not h or h == LAB_TOOLS_ABSTAIN:
        return set()
    if "Talc" in h or "Kaolin" in h or "Mica" in h:
        return {"silicate_talc"}
    if "Nhóm O–H / N–H" in h:
        return {"hydroxyl_oh", "amide_protein"}
    if "C–H vòng thơm / nối đôi" in h:
        return {"aromatic_ring", "alkene_unsat"}
    if "C–H mạch no" in h or "Nhóm Methyl" in h or "Mạch dài (CH₂)" in h:
        return {"aliphatic_ch"}
    if "Nitrile" in h or "Isocyanate" in h:
        return {"nitrile", "isocyanate"}
    if "Carbonate / Anhydride / Imide" in h:
        return {"carbonate_ester"}
    if "C=O Ester / Acrylic / Lão hóa Carbonyl" in h:
        return {"ester_plasticizer", "ester_lipid", "ester_carbonyl", "oxidation_carbonyl"}
    if "C=O Axit cacboxylic" in h:
        return {"carboxylic_acid", "oxidation_carbonyl"}
    if "Amide I / Nước" in h:
        return {"amide_protein", "hydroxyl_oh", "alkene_unsat"}
    if "Vòng thơm C=C" in h or "COO⁻" in h:
        return {"aromatic_ring", "carboxylic_acid"}
    if "Amide II" in h:
        return {"aromatic_ring", "amide_protein"}
    if "CaCO₃ (1420" in h:
        return {"carbonate_filler", "aliphatic_ch"}
    if "CaCO₃ đá vôi" in h:
        return {"carbonate_filler"}
    if "Si–CH₃" in h:
        return {"silicone_pdms", "aryl_co"}
    if "C–O Ester / C–F Teflon" in h:
        return {"ester_plasticizer", "ester_lipid", "ester_carbonyl", "fluoropolymer"}
    if "C–O–C Cellulose" in h:
        return {"silicate_talc", "carbohydrate_coc"}
    if "Trans-Butadiene" in h:
        return {"alkene_unsat"}
    if "vòng para-thơm" in h:
        return {"alkene_unsat", "aromatic_ring"}
    if "Vòng Phenyl" in h:
        return {"aromatic_ring"}
    if "Liên kết C–Cl" in h:
        return {"c_cl_pvc"}
    if "Vùng xa hồng ngoại" in h:
        return {"inorganic_oxide"}
    return set()


def is_name_correct(clue_id_or_label: str, expected_truth_tags: tuple[str, ...], *, source: str) -> bool:
    """Chemistry-grounded check of whether a reported chemical change name matches ground truth."""
    truth = set(expected_truth_tags)
    if not truth:
        return False
    if source == "golden_lot":
        tags = GOLDEN_CLUE_TO_TAGS.get(clue_id_or_label, set())
        return bool(tags & truth)
    if source == "lab_tools":
        tags = _lab_tools_hint_to_tags(clue_id_or_label)
        return bool(tags & truth)
    return False


# ---------------------------------------------------------------------------
# Simple Baselines (Plain Correlation & Plain PCA T^2 / Q-SPE)
# ---------------------------------------------------------------------------

def _to_unit_l2_on_grid(spec: Any, wn_grid: np.ndarray, valid_mask: np.ndarray) -> np.ndarray:
    y = np.interp(wn_grid, spec.wavenumbers, spec.corrected)
    y = np.where(valid_mask, y, 0.0)
    nrm = float(np.linalg.norm(y))
    return y / max(nrm, 1e-12)


class BaselineCorrModel:
    """Simple baseline 1: Pearson correlation with mean unit-L2 good spectrum,
    with LOO-calibrated Fisher-z prediction lower bound (~2.5% target FPR)."""

    def __init__(self, train_specs: list[Any], alpha_fpr: float = 0.025) -> None:
        wn_min = max(float(s.wavenumbers[0]) for s in train_specs)
        wn_max = min(float(s.wavenumbers[-1]) for s in train_specs)
        self.wn_grid = np.linspace(wn_min, wn_max, 850)
        vm = np.ones(self.wn_grid.size, dtype=bool)
        for s in train_specs:
            sm = np.interp(self.wn_grid, s.wavenumbers, s.valid_mask.astype(float)) > 0.5
            vm &= sm
        self.valid_mask = vm

        X = np.vstack([_to_unit_l2_on_grid(s, self.wn_grid, self.valid_mask) for s in train_specs])
        self.mean_vec = X.mean(axis=0)
        self.mean_vec /= max(float(np.linalg.norm(self.mean_vec)), 1e-12)

        n = X.shape[0]
        loo_r: list[float] = []
        v = self.valid_mask
        for i in range(n):
            mu_i = np.delete(X, i, axis=0).mean(axis=0)
            r = float(np.corrcoef(X[i, v], mu_i[v])[0, 1])
            loo_r.append(float(np.clip(r, -0.999999, 0.999999)))
        z = np.arctanh(np.array(loo_r, dtype=np.float64))
        mu_z = float(np.mean(z))
        sd_z = float(np.std(z, ddof=1)) if n > 1 else 0.0
        t_crit = float(stats.t.ppf(1.0 - alpha_fpr, df=max(n - 1, 1)))
        z_lim = mu_z - t_crit * max(sd_z, 1e-4) * math.sqrt(1.0 + 1.0 / max(n, 1))
        self.r_limit = float(np.tanh(z_lim))

    def predict_alarm(self, spec: Any) -> bool:
        x = _to_unit_l2_on_grid(spec, self.wn_grid, self.valid_mask)
        v = self.valid_mask
        r = float(np.corrcoef(x[v], self.mean_vec[v])[0, 1])
        return bool(r < self.r_limit)


class BaselinePcaT2QModel:
    """Simple baseline 2: Plain mean-centered PCA on unit-L2 spectra with
    Hotelling T^2 (F-limit) and Q-SPE (Box chi^2-limit) at joint alpha=0.02,
    without EMSC, shift mode, or GLRT."""

    def __init__(self, train_specs: list[Any], max_components: int = 3, alpha_fpr: float = 0.02) -> None:
        wn_min = max(float(s.wavenumbers[0]) for s in train_specs)
        wn_max = min(float(s.wavenumbers[-1]) for s in train_specs)
        self.wn_grid = np.linspace(wn_min, wn_max, 850)
        vm = np.ones(self.wn_grid.size, dtype=bool)
        for s in train_specs:
            sm = np.interp(self.wn_grid, s.wavenumbers, s.valid_mask.astype(float)) > 0.5
            vm &= sm
        self.valid_mask = vm

        X = np.vstack([_to_unit_l2_on_grid(s, self.wn_grid, self.valid_mask) for s in train_specs])
        Xv = X[:, self.valid_mask]
        n = Xv.shape[0]
        self.mu = Xv.mean(axis=0)
        Xc = Xv - self.mu
        _, svals, vt = np.linalg.svd(Xc, full_matrices=False)
        eigvals = (svals ** 2) / max(n - 1, 1)

        k = min(max_components, max(1, n - 2), int(np.sum(eigvals > 1e-12)))
        k = max(1, k)
        self.P = vt[:k].T  # (p_valid, k)
        self.lam = np.maximum(eigvals[:k], 1e-12)

        alpha_each = alpha_fpr / 2.0
        # Hotelling T^2 prediction limit for a new independent observation:
        # T^2_new ~ k*(n^2 - 1) / (n*(n - k)) * F_{k, n - k}
        f_crit = float(stats.f.ppf(1.0 - alpha_each, k, max(n - k, 1)))
        self.t2_limit = float((k * (n * n - 1.0)) / max(n * (n - k), 1) * f_crit)

        # Q-SPE upper limit via Box's chi-squared approximation on residual eigenvalues
        res_eigs = eigvals[k:]
        res_eigs = res_eigs[res_eigs > 1e-15]
        if res_eigs.size > 0:
            theta1 = float(np.sum(res_eigs))
            theta2 = float(np.sum(res_eigs ** 2))
            g = theta2 / max(theta1, 1e-15)
            h = (theta1 ** 2) / max(theta2, 1e-15)
            self.q_limit = float(g * stats.chi2.ppf(1.0 - alpha_each, max(h, 1e-3)))
        else:
            # Fallback from training Q
            recon = (Xc @ self.P) @ self.P.T
            q_tr = np.sum((Xc - recon) ** 2, axis=1)
            self.q_limit = float(np.max(q_tr) * 1.5 + 1e-12)

    def predict_alarm(self, spec: Any) -> bool:
        x = _to_unit_l2_on_grid(spec, self.wn_grid, self.valid_mask)[self.valid_mask]
        xc = x - self.mu
        t = xc @ self.P
        t2 = float(np.sum((t ** 2) / self.lam))
        res = xc - t @ self.P.T
        q = float(np.sum(res ** 2))
        return bool((t2 > self.t2_limit) or (q > self.q_limit))


def _pick_medoid_spectrum(specs: list[Any]) -> Any:
    """Pick the actual training spectrum with highest mean cosine similarity to others."""
    wn_min = max(float(s.wavenumbers[0]) for s in specs)
    wn_max = min(float(s.wavenumbers[-1]) for s in specs)
    grid = np.linspace(wn_min, wn_max, 850)
    vm = np.ones(grid.size, dtype=bool)
    for s in specs:
        vm &= np.interp(grid, s.wavenumbers, s.valid_mask.astype(float)) > 0.5
    X = np.vstack([_to_unit_l2_on_grid(s, grid, vm) for s in specs])
    sim = X @ X.T
    mean_sim = sim.mean(axis=1)
    return specs[int(np.argmax(mean_sim))]


# ---------------------------------------------------------------------------
# Evaluation Engine
# ---------------------------------------------------------------------------

ALL_METHODS = (
    "golden_lot",
    "golden_lot_irls",
    "lab_tools_compare",
    "lab_tools_subtract",
    "baseline_corr",
    "baseline_pca_t2q",
)


@dataclass
class MethodMaterialStats:
    method: str
    dataset_id: str
    n_unseen_good: int = 0
    fp_unseen_good: int = 0
    warn_unseen_good: int = 0
    n_changed: int = 0
    tp_changed: int = 0
    warn_changed: int = 0
    dose_total: dict[str, int] = field(default_factory=lambda: collections.defaultdict(int))
    dose_caught: dict[str, int] = field(default_factory=lambda: collections.defaultdict(int))
    named_count: int = 0
    named_correct: int = 0
    abstained_count: int = 0
    clue_counter: collections.Counter[str] = field(default_factory=collections.Counter)
    wrong_clue_counter: collections.Counter[str] = field(default_factory=collections.Counter)
    fail_reason_counter: collections.Counter[str] = field(default_factory=collections.Counter)

    @property
    def fpr(self) -> float:
        return 100.0 * self.fp_unseen_good / max(self.n_unseen_good, 1)

    @property
    def catch_rate(self) -> float:
        return 100.0 * self.tp_changed / max(self.n_changed, 1)

    @property
    def naming_precision(self) -> float | None:
        if self.named_count == 0:
            return None
        return 100.0 * self.named_correct / self.named_count

    def lowest_dose_ge_80(self, dose_order: tuple[str, ...]) -> str:
        for d in dose_order:
            tot = self.dose_total.get(d, 0)
            if tot > 0 and (100.0 * self.dose_caught.get(d, 0) / tot) >= 80.0:
                return d
        return "None (<80%)"


def _extract_golden_top_clue(decision: Any) -> str | None:
    named = [
        a for a in decision.localized_anomalies
        if getattr(a, "chemical_clue_id", "unassigned_trace_band") != "unassigned_trace_band"
    ]
    if not named:
        return None
    top = max(named, key=lambda a: float(getattr(a, "glrt_z_score", 0.0)))
    return str(top.chemical_clue_id)


def _extract_compare_top_hint(report: Any) -> str | None:
    peaks = list(report.excess_in_a or []) + list(report.excess_in_b or [])
    named = [p for p in peaks if p.get("hint_vi") and p["hint_vi"] != LAB_TOOLS_ABSTAIN]
    if not named:
        return None
    top = max(named, key=lambda p: float(p.get("z_score", p.get("delta_norm", 0.0))))
    return str(top["hint_vi"])


def _extract_subtract_top_hint(report: Any) -> str | None:
    peaks = list(report.top_residual_peaks_cm1 or [])
    named = [p for p in peaks if p.get("hint_vi") and p["hint_vi"] != LAB_TOOLS_ABSTAIN]
    if not named:
        return None
    top = max(named, key=lambda p: float(p.get("z_score", p.get("absorbance", 0.0))))
    return str(top["hint_vi"])


def _infer_is_transmittance(y_samples: list[np.ndarray]) -> bool:
    """Physics-based transmittance orientation check (%T in 0..100 or fraction in 0..1).

    Applied uniformly across a dataset's raw spectra before `condition_spectrum`:
    - %T: median > 20 and max <= 135 and min >= -10 (Mid-IR absorbance never has median > 20 AU).
    - 0..1 T: median in [0.65, 1.15], max <= 1.35, min >= -0.05, and downward dips dominate
      upward excursions: (p50 - p05) > 2.5 * max(p95 - p50, 1e-4).
    """
    arr = np.concatenate([np.asarray(y, dtype=float) for y in y_samples])
    arr = arr[np.isfinite(arr)]
    if arr.size < 10:
        return False
    p05, p50, p95 = np.percentile(arr, [5.0, 50.0, 95.0])
    y_min = float(np.min(arr))
    y_max = float(np.max(arr))
    if p50 > 20.0 and y_max <= 135.0 and y_min >= -10.0:
        return True
    if 0.65 <= p50 <= 1.15 and y_max <= 1.35 and y_min >= -0.05:
        if (p50 - p05) > 2.5 * max(p95 - p50, 1e-4):
            return True
    return False


def _evaluate_task(task: DatasetTask, methods: tuple[str, ...]) -> dict[str, MethodMaterialStats]:
    from spectra_axiom.golden_lot import build_golden_lot_envelope
    from spectra_axiom.lab_tools import compare_spectra, subtract_reference_spectrum
    from spectra_axiom.opus_io import condition_spectrum

    # Collect unique records and detect absorbance vs transmittance once per dataset
    unique_recs: dict[str, RawRecord] = {}
    for fold in task.folds:
        for rec in fold.train_good + fold.unseen_good + fold.changed:
            if rec.sample_id not in unique_recs:
                unique_recs[rec.sample_id] = rec
    is_tr = _infer_is_transmittance([r.y for r in unique_recs.values() if r.y is not None])

    # Condition each unique spectrum once
    spec_cache: dict[str, Any] = {}
    for sid, rec in unique_recs.items():
        assert rec.wn is not None and rec.y is not None
        spec_cache[sid] = condition_spectrum(
            rec.wn,
            rec.y,
            is_transmittance=is_tr,
            modality=task.modality,
            metadata={"file": rec.sample_id, "dataset": task.dataset_id},
        )

    out = {m: MethodMaterialStats(method=m, dataset_id=task.dataset_id) for m in methods}

    for fold in task.folds:
        train_specs = [spec_cache[r.sample_id] for r in fold.train_good]

        env = None
        if "golden_lot" in methods or "golden_lot_irls" in methods:
            env = build_golden_lot_envelope(
                train_specs,
                envelope_id=f"{task.dataset_id}_{fold.fold_name}",
                material_name=task.material_name,
            )

        medoid_spec = None
        if "lab_tools_compare" in methods or "lab_tools_subtract" in methods:
            medoid_spec = _pick_medoid_spectrum(train_specs)

        corr_model = BaselineCorrModel(train_specs) if "baseline_corr" in methods else None
        pca_model = BaselinePcaT2QModel(train_specs) if "baseline_pca_t2q" in methods else None

        # 1. Evaluate unseen good spectra
        for rec in fold.unseen_good:
            sp = spec_cache[rec.sample_id]

            if "golden_lot" in methods and env is not None:
                st = out["golden_lot"]
                dec = env.evaluate(sp, sample_name=rec.sample_id, use_irls_emsc=False)
                st.n_unseen_good += 1
                if dec.verdict == "FAIL_OUT_OF_SPEC":
                    st.fp_unseen_good += 1
                    for code in dec.diagnostic_codes:
                        st.fail_reason_counter[f"FP:{code}"] += 1
                elif dec.verdict == "WARNING_DRIFT_DETECTED":
                    st.warn_unseen_good += 1

            if "golden_lot_irls" in methods and env is not None:
                st = out["golden_lot_irls"]
                dec = env.evaluate(sp, sample_name=rec.sample_id, use_irls_emsc=True)
                st.n_unseen_good += 1
                if dec.verdict == "FAIL_OUT_OF_SPEC":
                    st.fp_unseen_good += 1
                    for code in dec.diagnostic_codes:
                        st.fail_reason_counter[f"FP:{code}"] += 1
                elif dec.verdict == "WARNING_DRIFT_DETECTED":
                    st.warn_unseen_good += 1

            if "lab_tools_compare" in methods and medoid_spec is not None:
                st = out["lab_tools_compare"]
                rep = compare_spectra(sp, medoid_spec, label_a=rec.sample_id, label_b="medoid_good")
                st.n_unseen_good += 1
                if rep.verdict != "IDENTICAL_MATCH":
                    st.fp_unseen_good += 1
                    st.fail_reason_counter[f"FP:{rep.verdict}"] += 1

            if "lab_tools_subtract" in methods and medoid_spec is not None:
                st = out["lab_tools_subtract"]
                _, rep = subtract_reference_spectrum(sp, medoid_spec)
                st.n_unseen_good += 1
                if rep.residual_detected:
                    st.fp_unseen_good += 1

            if "baseline_corr" in methods and corr_model is not None:
                st = out["baseline_corr"]
                st.n_unseen_good += 1
                if corr_model.predict_alarm(sp):
                    st.fp_unseen_good += 1

            if "baseline_pca_t2q" in methods and pca_model is not None:
                st = out["baseline_pca_t2q"]
                st.n_unseen_good += 1
                if pca_model.predict_alarm(sp):
                    st.fp_unseen_good += 1

        # 2. Evaluate real changed spectra
        for rec in fold.changed:
            sp = spec_cache[rec.sample_id]
            dlabel = rec.dose_label or "changed"

            if "golden_lot" in methods and env is not None:
                st = out["golden_lot"]
                dec = env.evaluate(sp, sample_name=rec.sample_id, use_irls_emsc=False)
                st.n_changed += 1
                st.dose_total[dlabel] += 1
                if dec.verdict == "FAIL_OUT_OF_SPEC":
                    st.tp_changed += 1
                    st.dose_caught[dlabel] += 1
                    clue = _extract_golden_top_clue(dec)
                    if clue is None:
                        st.abstained_count += 1
                    else:
                        st.named_count += 1
                        st.clue_counter[clue] += 1
                        if is_name_correct(clue, rec.truth_tags, source="golden_lot"):
                            st.named_correct += 1
                        else:
                            st.wrong_clue_counter[clue] += 1
                elif dec.verdict == "WARNING_DRIFT_DETECTED":
                    st.warn_changed += 1
                    st.fail_reason_counter["FN:WARNING_ONLY"] += 1
                else:
                    st.fail_reason_counter["FN:PASS"] += 1

            if "golden_lot_irls" in methods and env is not None:
                st = out["golden_lot_irls"]
                dec = env.evaluate(sp, sample_name=rec.sample_id, use_irls_emsc=True)
                st.n_changed += 1
                st.dose_total[dlabel] += 1
                if dec.verdict == "FAIL_OUT_OF_SPEC":
                    st.tp_changed += 1
                    st.dose_caught[dlabel] += 1
                    clue = _extract_golden_top_clue(dec)
                    if clue is None:
                        st.abstained_count += 1
                    else:
                        st.named_count += 1
                        st.clue_counter[clue] += 1
                        if is_name_correct(clue, rec.truth_tags, source="golden_lot"):
                            st.named_correct += 1
                        else:
                            st.wrong_clue_counter[clue] += 1
                elif dec.verdict == "WARNING_DRIFT_DETECTED":
                    st.warn_changed += 1
                    st.fail_reason_counter["FN:WARNING_ONLY"] += 1
                else:
                    st.fail_reason_counter["FN:PASS"] += 1

            if "lab_tools_compare" in methods and medoid_spec is not None:
                st = out["lab_tools_compare"]
                rep = compare_spectra(sp, medoid_spec, label_a=rec.sample_id, label_b="medoid_good")
                st.n_changed += 1
                st.dose_total[dlabel] += 1
                if rep.verdict != "IDENTICAL_MATCH":
                    st.tp_changed += 1
                    st.dose_caught[dlabel] += 1
                    hint = _extract_compare_top_hint(rep)
                    if hint is None:
                        st.abstained_count += 1
                    else:
                        st.named_count += 1
                        st.clue_counter[hint] += 1
                        if is_name_correct(hint, rec.truth_tags, source="lab_tools"):
                            st.named_correct += 1
                        else:
                            st.wrong_clue_counter[hint] += 1

            if "lab_tools_subtract" in methods and medoid_spec is not None:
                st = out["lab_tools_subtract"]
                _, rep = subtract_reference_spectrum(sp, medoid_spec)
                st.n_changed += 1
                st.dose_total[dlabel] += 1
                if rep.residual_detected:
                    st.tp_changed += 1
                    st.dose_caught[dlabel] += 1
                    hint = _extract_subtract_top_hint(rep)
                    if hint is None:
                        st.abstained_count += 1
                    else:
                        st.named_count += 1
                        st.clue_counter[hint] += 1
                        if is_name_correct(hint, rec.truth_tags, source="lab_tools"):
                            st.named_correct += 1
                        else:
                            st.wrong_clue_counter[hint] += 1

            if "baseline_corr" in methods and corr_model is not None:
                st = out["baseline_corr"]
                st.n_changed += 1
                st.dose_total[dlabel] += 1
                if corr_model.predict_alarm(sp):
                    st.tp_changed += 1
                    st.dose_caught[dlabel] += 1

            if "baseline_pca_t2q" in methods and pca_model is not None:
                st = out["baseline_pca_t2q"]
                st.n_changed += 1
                st.dose_total[dlabel] += 1
                if pca_model.predict_alarm(sp):
                    st.tp_changed += 1
                    st.dose_caught[dlabel] += 1

    return out


# ---------------------------------------------------------------------------
# Reporting & Gate Verdicts
# ---------------------------------------------------------------------------

def _fmt_pct(val: float | None) -> str:
    return "N/A" if val is None else f"{val:5.1f}%"


def run_benchmark(split: str, methods: tuple[str, ...], json_out: str | None = None) -> None:
    t0 = time.time()
    tasks = load_tasks(split, schema_only=False)
    labs = sorted({t.lab_id for t in tasks})
    print(f"================================================================================")
    print(f"SIDE/LOT BENCHMARK — SPLIT: {split.upper()} ({len(tasks)} materials, {len(labs)} independent labs)")
    print(f"Gates (SIDE.md): Unseen-Good FPR <= 5.0% | Real-Change Catch >= 80.0% | Naming >= 90.0%")
    print(f"================================================================================")

    all_stats: dict[str, dict[str, MethodMaterialStats]] = {}
    for task in tasks:
        t_task = time.time()
        all_stats[task.dataset_id] = _evaluate_task(task, methods)
        print(f"[DONE] {task.dataset_id} ({time.time() - t_task:.1f}s)")

    # 1. Per-material summary table
    print("\n--- PER-MATERIAL RESULTS ---")
    hdr = (
        f"{'Method':20s} | {'Dataset':28s} | {'FPR (FP/N)':16s} | {'WarnUG':6s} | "
        f"{'Catch (TP/N)':16s} | {'LowDose>=80%':13s} | {'Named':6s} | {'Abst':5s} | {'NamePrec':8s}"
    )
    print(hdr)
    print("-" * len(hdr))
    for m in methods:
        for task in tasks:
            st = all_stats[task.dataset_id][m]
            low_d = st.lowest_dose_ge_80(task.dose_order)
            print(
                f"{m:20s} | {task.dataset_id:28s} | "
                f"{st.fpr:5.1f}% ({st.fp_unseen_good:3d}/{st.n_unseen_good:<3d}) | "
                f"{st.warn_unseen_good:6d} | "
                f"{st.catch_rate:5.1f}% ({st.tp_changed:3d}/{st.n_changed:<3d}) | "
                f"{low_d:13s} | {st.named_count:6d} | {st.abstained_count:5d} | {_fmt_pct(st.naming_precision):>8s}"
            )
        print("-" * len(hdr))

    # 2. Per-dose catch rate table
    print("\n--- PER-DOSE CATCH RATE TABLE ---")
    for task in tasks:
        print(f"\nDataset: {task.dataset_id} ({task.material_name}, lab={task.lab_id})")
        dose_cols = list(task.dose_order)
        header_line = f"{'Method':20s} | " + " | ".join(f"{d:>7s}" for d in dose_cols) + " | LowDose>=80%"
        print(header_line)
        print("-" * len(header_line))
        for m in methods:
            st = all_stats[task.dataset_id][m]
            cells = []
            for d in dose_cols:
                tot = st.dose_total.get(d, 0)
                ct = st.dose_caught.get(d, 0)
                pct = 100.0 * ct / max(tot, 1)
                cells.append(f"{pct:6.1f}%")
            print(f"{m:20s} | " + " | ".join(cells) + f" | {st.lowest_dose_ge_80(task.dose_order)}")

    # 3. Overall Macro / Micro Summary + Explicit Gate Verdicts
    print("\n--- OVERALL SUMMARY (MACRO & MICRO) + GATE VERDICTS ---")
    shdr = (
        f"{'Method':20s} | {'MacroFPR':8s} | {'MicroFPR':15s} | "
        f"{'MacroCatch':10s} | {'MicroCatch':15s} | {'Named':6s} | {'Abst':5s} | {'NamePrec':8s} | Gate"
    )
    print(shdr)
    print("-" * len(shdr))
    json_summary: dict[str, Any] = {"split": split, "methods": {}}

    for m in methods:
        sts = [all_stats[t.dataset_id][m] for t in tasks]
        macro_fpr = float(np.mean([s.fpr for s in sts]))
        macro_catch = float(np.mean([s.catch_rate for s in sts]))
        tot_ug = sum(s.n_unseen_good for s in sts)
        tot_fp = sum(s.fp_unseen_good for s in sts)
        tot_ch = sum(s.n_changed for s in sts)
        tot_tp = sum(s.tp_changed for s in sts)
        micro_fpr = 100.0 * tot_fp / max(tot_ug, 1)
        micro_catch = 100.0 * tot_tp / max(tot_ch, 1)

        tot_named = sum(s.named_count for s in sts)
        tot_right = sum(s.named_correct for s in sts)
        tot_abst = sum(s.abstained_count for s in sts)
        name_prec = (100.0 * tot_right / tot_named) if tot_named > 0 else None

        # Gate check uses BOTH macro and micro (strict: require macro & micro FPR <= 5.0%,
        # macro & micro Catch >= 80.0%, and Naming >= 90.0% when method names changes).
        fails: list[str] = []
        if macro_fpr > 5.0 or micro_fpr > 5.0:
            fails.append(f"FPR={macro_fpr:.1f}%/{micro_fpr:.1f}%>5.0%")
        if macro_catch < 80.0 or micro_catch < 80.0:
            fails.append(f"Catch={macro_catch:.1f}%/{micro_catch:.1f}%<80.0%")
        if m not in ("baseline_corr", "baseline_pca_t2q"):
            if name_prec is not None and name_prec < 90.0:
                fails.append(f"Naming={name_prec:.1f}%<90.0%")

        if not fails:
            gate_str = "GATE: PASSED"
        else:
            gate_str = f"GATE: NOT PASSED (chưa đạt: {', '.join(fails)})"

        print(
            f"{m:20s} | {macro_fpr:7.1f}% | {micro_fpr:5.1f}% ({tot_fp:3d}/{tot_ug:<3d}) | "
            f"{macro_catch:9.1f}% | {micro_catch:5.1f}% ({tot_tp:3d}/{tot_ch:<3d}) | "
            f"{tot_named:6d} | {tot_abst:5d} | {_fmt_pct(name_prec):>8s} | {gate_str}"
        )

        json_summary["methods"][m] = {
            "macro_fpr_pct": round(macro_fpr, 2),
            "micro_fpr_pct": round(micro_fpr, 2),
            "fp_unseen_good": tot_fp,
            "n_unseen_good": tot_ug,
            "macro_catch_pct": round(macro_catch, 2),
            "micro_catch_pct": round(micro_catch, 2),
            "tp_changed": tot_tp,
            "n_changed": tot_ch,
            "named_count": tot_named,
            "named_correct": tot_right,
            "abstained_count": tot_abst,
            "naming_precision_pct": None if name_prec is None else round(name_prec, 2),
            "gate": gate_str,
            "per_material": {
                t.dataset_id: {
                    "fpr_pct": round(all_stats[t.dataset_id][m].fpr, 2),
                    "fp": all_stats[t.dataset_id][m].fp_unseen_good,
                    "n_unseen_good": all_stats[t.dataset_id][m].n_unseen_good,
                    "warn_unseen_good": all_stats[t.dataset_id][m].warn_unseen_good,
                    "catch_pct": round(all_stats[t.dataset_id][m].catch_rate, 2),
                    "tp": all_stats[t.dataset_id][m].tp_changed,
                    "n_changed": all_stats[t.dataset_id][m].n_changed,
                    "lowest_dose_ge_80": all_stats[t.dataset_id][m].lowest_dose_ge_80(t.dose_order),
                    "named_count": all_stats[t.dataset_id][m].named_count,
                    "named_correct": all_stats[t.dataset_id][m].named_correct,
                    "abstained_count": all_stats[t.dataset_id][m].abstained_count,
                    "naming_precision_pct": (
                        None
                        if all_stats[t.dataset_id][m].naming_precision is None
                        else round(all_stats[t.dataset_id][m].naming_precision, 2)
                    ),
                }
                for t in tasks
            },
        }

    # 4. Diagnostic breakdown for failure analysis (FP reasons & top wrong change names)
    print("\n--- FAILURE & NAMING DIAGNOSTICS (SHIPPED METHODS) ---")
    for m in ("golden_lot", "golden_lot_irls", "lab_tools_compare", "lab_tools_subtract"):
        if m not in methods:
            continue
        print(f"\n[{m}]")
        for task in tasks:
            st = all_stats[task.dataset_id][m]
            top_reasons = st.fail_reason_counter.most_common(5)
            top_clues = st.clue_counter.most_common(4)
            top_wrong = st.wrong_clue_counter.most_common(4)
            print(
                f"  {task.dataset_id:28s} | fail_codes={top_reasons} | "
                f"top_clues={top_clues} | wrong_clues={top_wrong}"
            )

    if json_out:
        Path(json_out).write_text(json.dumps(json_summary, indent=2, ensure_ascii=False))
        print(f"\n[SAVED] JSON summary -> {json_out}")

    print(f"\nTotal elapsed: {time.time() - t0:.1f}s")


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Frozen side/lot incoming-lot FTIR benchmark")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_prep = sub.add_parser("prepare", help="Download and SHA-256 verify raw benchmark files")
    p_prep.add_argument("--split", choices=("dev", "holdout", "all"), default="all")

    p_ver = sub.add_parser("verify-schema", help="Verify schema & fold counts (ZERO model calls)")
    p_ver.add_argument("--split", choices=("dev", "holdout", "all"), default="all")

    p_run = sub.add_parser("run", help="Run evaluation on requested split")
    p_run.add_argument("--split", choices=("dev", "holdout"), required=True)
    p_run.add_argument(
        "--methods",
        nargs="+",
        choices=ALL_METHODS,
        default=list(ALL_METHODS),
        help="Subset of methods to evaluate (default: all 6)",
    )
    p_run.add_argument("--json-out", default=None, help="Optional path to save JSON summary")

    args = parser.parse_args(argv)
    if args.cmd == "prepare":
        prepare_split(args.split)
    elif args.cmd == "verify-schema":
        verify_schema(args.split)
    elif args.cmd == "run":
        run_benchmark(args.split, tuple(args.methods), json_out=args.json_out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
