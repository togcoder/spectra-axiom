#!/usr/bin/env python3
"""Real-data benchmark for industrial process gauges (`side/gauges` track).

Evaluates `spectra_axiom.quant_assay.compute_industrial_process_gauges` against
plain published literature band-ratio baselines on real public FTIR datasets
paired with independent ground truth (UV/thermal exposure time, DSC crystallinity,
real-time UV photopolymerization time, NMR-verified cure state), plus a
non-applicable material leak gate.

Strict split discipline:
  - DEV datasets (used during development & baseline recording):
      * Carbonyl Oxidation Index: Latvia (zenodo.14591484), Poznan (zenodo.18946029)
      * PE Crystallinity:         Latvia (zenodo.14591484), Poznan (zenodo.18946029)
      * PP Crystallinity:         Latvia (zenodo.14591484)
      * Acrylate UV Cure:         Torino/ICGM (zenodo.5800056)
      * Silicone Cure (sanity):   UCSB & Dow (zenodo.12667603, N=3 only)
      * Non-Applicable Leak Gate: Open Specy DEV_LABS only (ZERO EXAM, ZERO KIT)
  - HELD-OUT datasets (reserved strictly for final KIEM TRA evaluation):
      * Carbonyl Oxidation Index: NIVA Norway (zenodo.7920327), Augsburg (zenodo.14417456)
      * PE Crystallinity:         NIST (mds2-3035), Pamukkale (zenodo.25221613)
      * PP Crystallinity:         FTPO Slovenia (zenodo.17533338)
      * Acrylate UV Cure:         UMCS Lublin (zenodo.14723415, binary uncured vs cured)
      * Non-Applicable Leak Gate: bench/unknowns.npz (92 non-polymers) + NIVA PLA (34)

Usage:
  PYTHONPATH=src python3 bench/side_gauges.py --split dev --show-errors
  PYTHONPATH=src python3 bench/side_gauges.py --split heldout
  PYTHONPATH=src python3 bench/side_gauges.py --split all
"""
from __future__ import annotations

import argparse
import hashlib
import io
import math
import os
import re
import socket
import sys
import tempfile
import urllib.request
import zipfile
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable

import numpy as np
import openpyxl
import pandas as pd
from scipy.stats import spearmanr

socket.setdefaulttimeout(30)

ROOT = Path(__file__).resolve().parent.parent
BENCH_DIR = ROOT / "bench"
CACHE_DIR = BENCH_DIR / ".cache" / "side_gauges"
SRC_DIR = ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))
if str(BENCH_DIR) not in sys.path:
    sys.path.insert(0, str(BENCH_DIR))

from spectra_axiom import opus_io
from spectra_axiom.quant_assay import compute_industrial_process_gauges

# ---------------------------------------------------------------------------
# Frozen dataset manifest (URL + exact SHA-256 checksums + license + split)
# ---------------------------------------------------------------------------
MANIFEST: dict[str, dict[str, str]] = {
    # --- DEV: Latvia (zenodo.14591484, CC BY 4.0) ---
    "z14591484/ATR_FTIR_spectra.xlsx": {
        "url": "https://zenodo.org/api/records/14591484/files/ATR_FTIR_spectra.xlsx/content",
        "sha256": "429d380a484f5088e5c6a7ef9b576cb88f9b6d3dced8fab23ce42bc07a63cee9",
        "split": "dev",
        "license": "CC-BY-4.0",
    },
    "z14591484/DSC_set1_cryst_temp.xlsx": {
        "url": "https://zenodo.org/api/records/14591484/files/DSC_set1_cryst_temp.xlsx/content",
        "sha256": "b9fa81241bf5fa922e79f7e7bd9606eba008e4206f7bfc64e6c8e602c868e60f",
        "split": "dev",
        "license": "CC-BY-4.0",
    },
    # --- DEV: Poznan (zenodo.18946029, CC BY 4.0) ---
    "z18946029/FTIR_spectra.zip": {
        "url": "https://zenodo.org/api/records/18946029/files/FTIR_spectra.zip/content",
        "sha256": "53c81199d1ae432b91b0f2c82c0b09c02fc8802756a92c1584d25fde58bc5f9f",
        "split": "dev",
        "license": "CC-BY-4.0",
    },
    "z18946029/DSC.zip": {
        "url": "https://zenodo.org/api/records/18946029/files/DSC.zip/content",
        "sha256": "fa775d7a30b32cda0b5372cf618667ea3f112767368e3eceeb78674be59243a2",
        "split": "dev",
        "license": "CC-BY-4.0",
    },
    # --- DEV: Torino/ICGM (zenodo.5800056, CC BY 4.0) ---
    "z5800056/CM+PI_N2.zip": {
        "url": "https://zenodo.org/api/records/5800056/files/CM+PI%20N2.zip/content",
        "sha256": "c6b32605b44afd4b22bcd9783ef3105d5a6f693e5e9a89556de2732c3dc0723d",
        "split": "dev",
        "license": "CC-BY-4.0",
    },
    # --- DEV sanity only: UCSB & Dow (zenodo.12667603, CC0 1.0) ---
    "z12667603/MainText.zip": {
        "url": "https://zenodo.org/api/records/12667603/files/MainText.zip/content",
        "sha256": "e77e099a9547d3cf9b268f11757d12f02913c9e87f3a6311fc2b45e9ec14205f",
        "split": "dev",
        "license": "CC0-1.0",
    },
    # --- HELD-OUT: NIVA Norway (zenodo.7920327, CC BY 4.0) ---
    "z7920327/All_samples_dataset_FTIR.xlsx": {
        "url": "https://zenodo.org/api/records/7920327/files/All%20samples%20dataset%20FTIR.xlsx/content",
        "sha256": "d1d994c25be7b6ddac809bd4308c0afb0c6700dbfb4c15c882632fee5600236b",
        "split": "heldout",
        "license": "CC-BY-4.0",
    },
    # --- HELD-OUT: Univ. of Augsburg (zenodo.14417456, CC BY 4.0) ---
    "z14417456/ESR06_11.csv": {
        "url": "https://zenodo.org/api/records/14417456/files/ESR06_11.csv/content",
        "sha256": "09092644fe9c7fb2feaa6f2c88d033dbac61e56ed58d9b022f212f3cfa102f7b",
        "split": "heldout",
        "license": "CC-BY-4.0",
    },
    "z14417456/ESR06_16.csv": {
        "url": "https://zenodo.org/api/records/14417456/files/ESR06_16.csv/content",
        "sha256": "c5eb44a13e461692b2b457b7f76398ead8f1e899fcb554f19912381c1facffc3",
        "split": "heldout",
        "license": "CC-BY-4.0",
    },
    "z14417456/ESR06_17.csv": {
        "url": "https://zenodo.org/api/records/14417456/files/ESR06_17.csv/content",
        "sha256": "f2218aeb613eda1f3a992cb83b6d3d04b1c65929880fc18657e6c00502f53c6b",
        "split": "heldout",
        "license": "CC-BY-4.0",
    },
    "z14417456/ESR06_18.csv": {
        "url": "https://zenodo.org/api/records/14417456/files/ESR06_18.csv/content",
        "sha256": "aee76a9494c829104e62b29e3140635981193e6994549779fc5accca21e45df6",
        "split": "heldout",
        "license": "CC-BY-4.0",
    },
    "z14417456/ESR06_19.csv": {
        "url": "https://zenodo.org/api/records/14417456/files/ESR06_19.csv/content",
        "sha256": "3124dbd980d75656a5f573ae4a1094a1a3849ea7697c5d7519b0f6044a8291be",
        "split": "heldout",
        "license": "CC-BY-4.0",
    },
    "z14417456/ESR06_110.csv": {
        "url": "https://zenodo.org/api/records/14417456/files/ESR06_110.csv/content",
        "sha256": "29b65e3c7b82e3ed2b069f0c92adbffffd1250ae939958178271303cbdb68594",
        "split": "heldout",
        "license": "CC-BY-4.0",
    },
    "z14417456/ESR06_111.csv": {
        "url": "https://zenodo.org/api/records/14417456/files/ESR06_111.csv/content",
        "sha256": "f1c548792cb89002634110c71558c3fe9438cae9113f7795b557264559d9c975",
        "split": "heldout",
        "license": "CC-BY-4.0",
    },
    "z14417456/ESR06_112.csv": {
        "url": "https://zenodo.org/api/records/14417456/files/ESR06_112.csv/content",
        "sha256": "6c91631fdbc8ea6a88ec9b650ff74f83853e8eebb3de21803de5e344d044248a",
        "split": "heldout",
        "license": "CC-BY-4.0",
    },
    "z14417456/ESR06_113.csv": {
        "url": "https://zenodo.org/api/records/14417456/files/ESR06_113.csv/content",
        "sha256": "b8d74fb7efe16a9c7b1de5841fb3cc445ddd77ab856c57ba33ab2788459363f0",
        "split": "heldout",
        "license": "CC-BY-4.0",
    },
    # --- HELD-OUT: NIST mds2-3035 (NIST Open License / Public Domain) ---
    "nist_mds2_3035/README.txt": {
        "url": "https://data.nist.gov/od/ds/mds2-3035/README.txt",
        "sha256": "d9fced6a8937a47f6b4fe8c7e6b9542ec018eba622daa8f5c9b8e73c7b8ea963",
        "split": "heldout",
        "license": "NIST-Open",
    },
    "nist_mds2_3035/entry_01_atr.csv": {
        "url": "https://data.nist.gov/od/ds/ark:/88434/mds2-3035/Supporting%20Data%20for%20Selective%20deuteration%20along%20a%20polyethylene%20chain%20Measuring%20conformational%20differences%20segment%20by%20segment%2FEntry%201%2FFTIR%2FATR%2FATR.CSV",
        "sha256": "4ffed34ef5cd1d3a22ef9d9e30fb0163239dfa7653b4b86b1092f1b9c5e19469",
        "split": "heldout",
        "license": "NIST-Open",
    },
    "nist_mds2_3035/entry_02_atr.csv": {
        "url": "https://data.nist.gov/od/ds/ark:/88434/mds2-3035/Supporting%20Data%20for%20Selective%20deuteration%20along%20a%20polyethylene%20chain%20Measuring%20conformational%20differences%20segment%20by%20segment%2FEntry%202%2FFTIR%2FATR%2FATR.CSV",
        "sha256": "c2aae9dd944bd2ebdaa5d4eeaa658c96c9b2f68d06188d80d5a51243d10af45b",
        "split": "heldout",
        "license": "NIST-Open",
    },
    "nist_mds2_3035/entry_03_atr.csv": {
        "url": "https://data.nist.gov/od/ds/ark:/88434/mds2-3035/Supporting%20Data%20for%20Selective%20deuteration%20along%20a%20polyethylene%20chain%20Measuring%20conformational%20differences%20segment%20by%20segment%2FEntry%203%2FFTIR%2FATR%2FATR.CSV",
        "sha256": "f49b2504575aca74a997f55be0092a8d7f06bb77b19d202fd529e549c91ca7da",
        "split": "heldout",
        "license": "NIST-Open",
    },
    "nist_mds2_3035/entry_04_atr.csv": {
        "url": "https://data.nist.gov/od/ds/ark:/88434/mds2-3035/Supporting%20Data%20for%20Selective%20deuteration%20along%20a%20polyethylene%20chain%20Measuring%20conformational%20differences%20segment%20by%20segment%2FEntry%204%2FFTIR%2FATR%2FATR.CSV",
        "sha256": "2a802877962fdc99e1d95665048acf7685a424dfff1de1934b37a79726f1e29b",
        "split": "heldout",
        "license": "NIST-Open",
    },
    "nist_mds2_3035/entry_05_atr.csv": {
        "url": "https://data.nist.gov/od/ds/ark:/88434/mds2-3035/Supporting%20Data%20for%20Selective%20deuteration%20along%20a%20polyethylene%20chain%20Measuring%20conformational%20differences%20segment%20by%20segment%2FEntry%205%2FFTIR%2FATR%2FAB-3-095%20ATR.CSV",
        "sha256": "eda9bf0cfda2218a0b962fe94b2bfde16f3b8ca981ba1948fc24dcc451075aac",
        "split": "heldout",
        "license": "NIST-Open",
    },
    "nist_mds2_3035/entry_06_atr.csv": {
        "url": "https://data.nist.gov/od/ds/ark:/88434/mds2-3035/Supporting%20Data%20for%20Selective%20deuteration%20along%20a%20polyethylene%20chain%20Measuring%20conformational%20differences%20segment%20by%20segment%2FEntry%206%2FFTIR%2FATR%2FATR.CSV",
        "sha256": "f83caab0de5bc5ac1e07859c1024a3290c71ff823251c377585b0addc66e4127",
        "split": "heldout",
        "license": "NIST-Open",
    },
    "nist_mds2_3035/entry_07_atr.csv": {
        "url": "https://data.nist.gov/od/ds/ark:/88434/mds2-3035/Supporting%20Data%20for%20Selective%20deuteration%20along%20a%20polyethylene%20chain%20Measuring%20conformational%20differences%20segment%20by%20segment%2FEntry%207%2FFTIR%2FATR%2FAB-3-109%20ATR.CSV",
        "sha256": "efccd5d7fef9e68fa53dba1498cf40c19e8a56c3d39ea1918ca068ead506c59d",
        "split": "heldout",
        "license": "NIST-Open",
    },
    "nist_mds2_3035/entry_08_atr.csv": {
        "url": "https://data.nist.gov/od/ds/ark:/88434/mds2-3035/Supporting%20Data%20for%20Selective%20deuteration%20along%20a%20polyethylene%20chain%20Measuring%20conformational%20differences%20segment%20by%20segment%2FEntry%208%2FFTIR%2FATR%2FAB-3-150B%20ATR.CSV",
        "sha256": "26e85a74c58efe319694e664e77fc2dc70aa5182876b61f90cfdadd261e42bde",
        "split": "heldout",
        "license": "NIST-Open",
    },
    "nist_mds2_3035/entry_09_atr.csv": {
        "url": "https://data.nist.gov/od/ds/ark:/88434/mds2-3035/Supporting%20Data%20for%20Selective%20deuteration%20along%20a%20polyethylene%20chain%20Measuring%20conformational%20differences%20segment%20by%20segment%2FEntry%209%2FFTIR%2FATR%2FATR.CSV",
        "sha256": "02faaab5d0189c42ab83f4f52a431802be9be47900a0387281846f2589fdd1c1",
        "split": "heldout",
        "license": "NIST-Open",
    },
    "nist_mds2_3035/entry_10_atr.csv": {
        "url": "https://data.nist.gov/od/ds/ark:/88434/mds2-3035/Supporting%20Data%20for%20Selective%20deuteration%20along%20a%20polyethylene%20chain%20Measuring%20conformational%20differences%20segment%20by%20segment%2FEntry%2010%2FFTIR%2FATR%2FATR.CSV",
        "sha256": "a5e7fd9b11d430d170a3ae780eb606e3f6fb683c28f4c8fafc0dbbeb122e12d2",
        "split": "heldout",
        "license": "NIST-Open",
    },
    "nist_mds2_3035/entry_11_atr.csv": {
        "url": "https://data.nist.gov/od/ds/ark:/88434/mds2-3035/Supporting%20Data%20for%20Selective%20deuteration%20along%20a%20polyethylene%20chain%20Measuring%20conformational%20differences%20segment%20by%20segment%2FEntry%2011%2FFTIR%2FATR%2FATR.CSV",
        "sha256": "44720ecd875b240885caedfe911b4487254056dc9f3843cd0204bc9a0e3ad73e",
        "split": "heldout",
        "license": "NIST-Open",
    },
    "nist_mds2_3035/entry_12_atr.csv": {
        "url": "https://data.nist.gov/od/ds/ark:/88434/mds2-3035/Supporting%20Data%20for%20Selective%20deuteration%20along%20a%20polyethylene%20chain%20Measuring%20conformational%20differences%20segment%20by%20segment%2FEntry%2012%2FFTIR%2FATR%2FATR.CSV",
        "sha256": "280b6dba3ce3696b2f327bdf3d560c30ab92da7b30b4a20b547f31519938644d",
        "split": "heldout",
        "license": "NIST-Open",
    },
    "nist_mds2_3035/entry_13_atr.csv": {
        "url": "https://data.nist.gov/od/ds/ark:/88434/mds2-3035/Supporting%20Data%20for%20Selective%20deuteration%20along%20a%20polyethylene%20chain%20Measuring%20conformational%20differences%20segment%20by%20segment%2FEntry%2013%2FFTIR%2FATR%2FATR.CSV",
        "sha256": "46e11cb911cd158fff7da8ff486b19b94dff74fa0677976496618a06d5b4daaa",
        "split": "heldout",
        "license": "NIST-Open",
    },
    "nist_mds2_3035/entry_14_atr.csv": {
        "url": "https://data.nist.gov/od/ds/ark:/88434/mds2-3035/Supporting%20Data%20for%20Selective%20deuteration%20along%20a%20polyethylene%20chain%20Measuring%20conformational%20differences%20segment%20by%20segment%2FEntry%2014%2FFTIR%2FATR%2FATR.CSV",
        "sha256": "c4bb5b01f1ddee781729aba33bb24d330947a942b0d246c61c1ec0b85d589588",
        "split": "heldout",
        "license": "NIST-Open",
    },
    "nist_mds2_3035/entry_15_atr.csv": {
        "url": "https://data.nist.gov/od/ds/ark:/88434/mds2-3035/Supporting%20Data%20for%20Selective%20deuteration%20along%20a%20polyethylene%20chain%20Measuring%20conformational%20differences%20segment%20by%20segment%2FEntry%2015%2FFTIR%2FATR%2FATR.CSV",
        "sha256": "73de4d04ba174703c3bbda2bbe72dc67854c24cc6cb1d165755b713a36d42a03",
        "split": "heldout",
        "license": "NIST-Open",
    },
    "nist_mds2_3035/entry_16_atr.csv": {
        "url": "https://data.nist.gov/od/ds/ark:/88434/mds2-3035/Supporting%20Data%20for%20Selective%20deuteration%20along%20a%20polyethylene%20chain%20Measuring%20conformational%20differences%20segment%20by%20segment%2FEntry%2016%2FFTIR%2FATR%2FATR.CSV",
        "sha256": "acd4bc95dabfa7d7efddfc84d56508f36d2622a2c6f698a18a0e35080008631f",
        "split": "heldout",
        "license": "NIST-Open",
    },
    # --- HELD-OUT: Pamukkale Univ. (zenodo.25221613, CC BY 4.0) ---
    "z25221613/LDPE_Diatomite_MCC_Data_v1.1.0.zip": {
        "url": "https://zenodo.org/api/records/25221613/files/LDPE_Diatomite_MCC_Data_v1.1.0.zip/content",
        "sha256": "b432b66c908b25acd383ed997383b44c4ae478bc8f0ac0fc1cda5e9255440ff7",
        "split": "heldout",
        "license": "CC-BY-4.0",
    },
    # --- HELD-OUT: FTPO Slovenia (zenodo.17533338, CC BY 4.0) ---
    "z17533338/FTPO_051125_AM-PP-CF-Vitrimer-Dataset.zip": {
        "url": "https://zenodo.org/api/records/17533338/files/FTPO_051125_AM-PP-CF-Vitrimer-Dataset.zip/content",
        "sha256": "43b5fba1acfd9b63f289fd7f057b1e4e7e78747f45357d3baaf3bd7b28968347",
        "split": "heldout",
        "license": "CC-BY-4.0",
    },
    # --- HELD-OUT: UMCS Lublin (zenodo.14723415, CC BY 4.0) ---
    "z14723415/FT-IR_analysis.zip": {
        "url": "https://zenodo.org/api/records/14723415/files/FT-IR%20analysis.zip/content",
        "sha256": "7500de34298c40d4b05c83eafa1d3726e182de306f3cce11b3136d1808e1f663",
        "split": "heldout",
        "license": "CC-BY-4.0",
    },
}

ALL_GAUGE_KEYS = [
    "carbonyl_oxidation_index",
    "hydroxyl_hydrolysis_index",
    "epoxy_oxirane_ratio",
    "pu_residual_nco",
    "silicone_sih_cure",
    "uv_acrylate_cc_ratio",
    "crystallinity_pe",
    "crystallinity_pp",
    "crystallinity_pet",
    "crystallinity_pa",
    "crystallinity_ptfe",
]

# Gate thresholds (locked in Phase 1)
GATE_RHO = 0.90
GATE_ERR_RATIO = 1.00
GATE_LEAK_PCT = 2.0


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def fetch(rel: str) -> Path:
    info = MANIFEST[rel]
    dest = CACHE_DIR / rel
    if not dest.exists():
        dest.parent.mkdir(parents=True, exist_ok=True)
        tmp = dest.with_suffix(dest.suffix + ".part")
        req = urllib.request.Request(info["url"], headers={"User-Agent": "spectra-axiom-bench/1.0"})
        with urllib.request.urlopen(req, timeout=60) as resp, tmp.open("wb") as out:
            while True:
                buf = resp.read(1 << 18)
                if not buf:
                    break
                out.write(buf)
        tmp.replace(dest)
    got = _sha256(dest)
    if got != info["sha256"]:
        raise SystemExit(f"SHA-256 mismatch for {rel}: got {got}, expected {info['sha256']}")
    return dest


def _trans_to_abs(y: np.ndarray, is_percent: bool = True) -> np.ndarray:
    t = np.asarray(y, dtype=float)
    if is_percent:
        t = t / 100.0
    return -np.log10(np.clip(t, 1e-4, 1.0))


def _ensure_ascending(wn: np.ndarray, y: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    wn = np.asarray(wn, dtype=float)
    y = np.asarray(y, dtype=float)
    ok = np.isfinite(wn) & np.isfinite(y)
    wn, y = wn[ok], y[ok]
    if len(wn) > 1 and wn[0] > wn[-1]:
        wn, y = wn[::-1], y[::-1]
    order = np.argsort(wn)
    return wn[order], y[order]


# ---------------------------------------------------------------------------
# Plain published literature band-ratio baselines
# ---------------------------------------------------------------------------
def _local_area(wn: np.ndarray, y: np.ndarray, lo: float, hi: float) -> float:
    m = (wn >= lo) & (wn <= hi)
    if m.sum() < 3:
        return float("nan")
    xs, ys = wn[m], y[m]
    bl = np.linspace(ys[0], ys[-1], len(ys))
    return float(np.trapezoid(np.maximum(0.0, ys - bl), xs))


def _local_height(wn: np.ndarray, y: np.ndarray, lo: float, hi: float, bl_lo: float, bl_hi: float) -> float:
    m_bl = (wn >= bl_lo) & (wn <= bl_hi)
    m_pk = (wn >= lo) & (wn <= hi)
    if m_bl.sum() < 3 or m_pk.sum() < 2:
        return float("nan")
    xb, yb = wn[m_bl], y[m_bl]
    bl_slope = (yb[-1] - yb[0]) / max(xb[-1] - xb[0], 1e-9)
    xp, yp = wn[m_pk], y[m_pk]
    bl_at_pk = yb[0] + bl_slope * (xp - xb[0])
    return float(np.max(np.maximum(0.0, yp - bl_at_pk)))


def baseline_ci_saub(wn: np.ndarray, y: np.ndarray, co_lo: float = 1550.0, co_hi: float = 1850.0,
                     ref_lo: float = 1400.0, ref_hi: float = 1500.0) -> float:
    """Published SAUB / Kuka (2024) / Almond (2020) Carbonyl Index area ratio."""
    a_co = _local_area(wn, y, co_lo, co_hi)
    a_ref = _local_area(wn, y, ref_lo, ref_hi)
    if not np.isfinite(a_co) or not np.isfinite(a_ref) or a_ref <= 1e-6:
        return float("nan")
    return a_co / a_ref


def baseline_zerbi_pe(wn: np.ndarray, y: np.ndarray) -> float:
    """Published Zerbi et al. (Polymer 1989) PE crystallinity (%) from 730/720 cm^-1 doublet heights."""
    h730 = _local_height(wn, y, 726.0, 735.0, 700.0, 750.0)
    h720 = _local_height(wn, y, 715.0, 725.0, 700.0, 750.0)
    if not np.isfinite(h730) or not np.isfinite(h720) or h720 <= 1e-6:
        return float("nan")
    r = h730 / h720
    xc = (1.0 - (1.0 - r / 1.233) / (1.0 + r)) * 100.0
    return float(np.clip(xc, 0.0, 100.0))


def baseline_pp_998_973(wn: np.ndarray, y: np.ndarray) -> float:
    """Published Luongo / Burfield & Loi PP crystallinity ratio A998 / A973."""
    a998 = _local_area(wn, y, 988.0, 1010.0)
    a973 = _local_area(wn, y, 960.0, 986.0)
    if not np.isfinite(a998) or not np.isfinite(a973) or a973 <= 1e-6:
        return float("nan")
    return a998 / a973


def baseline_acrylate_1638_1725(wn: np.ndarray, y: np.ndarray) -> float:
    """Published Vitale et al. (Materials 2022) C=C (1638, 1624-1655) / C=O (1725) area ratio."""
    a_cc = _local_area(wn, y, 1624.0, 1655.0)
    a_co = _local_area(wn, y, 1685.0, 1765.0)
    if not np.isfinite(a_cc) or not np.isfinite(a_co) or a_co <= 1e-6:
        return float("nan")
    return a_cc / a_co


def baseline_acrylate_813_1725(wn: np.ndarray, y: np.ndarray) -> float:
    """Published acrylate =CH2 wag (813) / C=O (1725) area ratio."""
    a_813 = _local_area(wn, y, 795.0, 828.0)
    a_co = _local_area(wn, y, 1685.0, 1765.0)
    if not np.isfinite(a_813) or not np.isfinite(a_co) or a_co <= 1e-6:
        return float("nan")
    return a_813 / a_co


def baseline_silicone_2160_1260(wn: np.ndarray, y: np.ndarray) -> float:
    """Published hydrosilylation Si-H (2160) / Si-CH3 (1260) area ratio."""
    a_sih = _local_area(wn, y, 2115.0, 2205.0)
    a_ref = _local_area(wn, y, 1240.0, 1285.0)
    if not np.isfinite(a_sih) or not np.isfinite(a_ref) or a_ref <= 1e-6:
        return float("nan")
    return a_sih / a_ref


# ---------------------------------------------------------------------------
# Statistical helpers (Spearman rho, raw & LOO-CV linear-calibrated RMSE/MAE)
# ---------------------------------------------------------------------------
def safe_spearman(x: np.ndarray, y: np.ndarray) -> float:
    x, y = np.asarray(x, float), np.asarray(y, float)
    ok = np.isfinite(x) & np.isfinite(y)
    if ok.sum() < 3 or np.std(x[ok]) < 1e-12 or np.std(y[ok]) < 1e-12:
        return float("nan")
    rho, _ = spearmanr(x[ok], y[ok])
    return float(rho)


def raw_rmse_mae(pred: np.ndarray, truth: np.ndarray) -> tuple[float, float]:
    ok = np.isfinite(pred) & np.isfinite(truth)
    if ok.sum() < 1:
        return float("nan"), float("nan")
    err = pred[ok] - truth[ok]
    return float(np.sqrt(np.mean(err ** 2))), float(np.mean(np.abs(err)))


def loocv_linear_rmse_mae(x: np.ndarray, truth: np.ndarray) -> tuple[float, float]:
    """Leave-one-out cross-validated linear mapping truth ~ a*x + b."""
    x, truth = np.asarray(x, float), np.asarray(truth, float)
    ok = np.isfinite(x) & np.isfinite(truth)
    x, truth = x[ok], truth[ok]
    n = len(x)
    if n < 3 or np.std(x) < 1e-12:
        return float("nan"), float("nan")
    preds = np.empty(n, float)
    for i in range(n):
        mask = np.ones(n, bool)
        mask[i] = False
        xm, ym = x[mask], truth[mask]
        if np.std(xm) < 1e-12:
            preds[i] = float(np.mean(ym))
        else:
            slope, intercept = np.polyfit(xm, ym, 1)
            preds[i] = slope * x[i] + intercept
    err = preds - truth
    return float(np.sqrt(np.mean(err ** 2))), float(np.mean(np.abs(err)))


@dataclass
class SampleRecord:
    sample_id: str
    series_id: str          # grouping key for per-trajectory Spearman (e.g. polymer grade / run)
    condition_id: str       # unique physical condition key for replicate averaging
    material_family: str
    modality: str
    wn: np.ndarray
    y_abs: np.ndarray
    truth: float
    truth_name: str
    extra: dict[str, Any] = field(default_factory=dict)


def _extract_gauge(report: Any, gauge_key: str) -> float:
    for g in report.applicable_gauges:
        if g.gauge_id == gauge_key and g.applicable and g.value is not None:
            v = float(g.value)
            if np.isfinite(v):
                return v
    return float("nan")


def run_gauge_on_record(rec: SampleRecord, gauge_key: str, use_hint: bool = True) -> float:
    spec = opus_io.condition_spectrum(rec.wn, rec.y_abs, modality=rec.modality)
    mf = rec.material_family if use_hint else ""
    report = compute_industrial_process_gauges(spec, material_family=mf)
    return _extract_gauge(report, gauge_key)


def evaluate_series_task(
    name: str,
    records: list[SampleRecord],
    gauge_key: str,
    baseline_fn: Callable[[np.ndarray, np.ndarray], float],
    baseline_label: str,
    direct_units: bool = False,
    per_series_rho: bool = False,
    show_errors: bool = False,
    extra_baseline: tuple[str, Callable[[np.ndarray, np.ndarray], float]] | None = None,
) -> dict[str, Any]:
    rows = []
    for rec in records:
        ax_val = run_gauge_on_record(rec, gauge_key, use_hint=True)
        ax_auto = run_gauge_on_record(rec, gauge_key, use_hint=False)
        bl_val = baseline_fn(rec.wn, rec.y_abs)
        row = {
            "sample_id": rec.sample_id,
            "series_id": rec.series_id,
            "condition_id": rec.condition_id,
            "truth": rec.truth,
            "axiom": ax_val,
            "axiom_auto": ax_auto,
            "baseline": bl_val,
        }
        if extra_baseline is not None:
            row["baseline2"] = extra_baseline[1](rec.wn, rec.y_abs)
        rows.append(row)

    df = pd.DataFrame(rows)
    n_spec = len(df)
    app_hint = float(np.isfinite(df["axiom"]).mean()) if n_spec else 0.0
    app_auto = float(np.isfinite(df["axiom_auto"]).mean()) if n_spec else 0.0

    # Condition-averaged table (mean across replicate spectra of same physical condition)
    agg_cols = ["truth", "axiom", "axiom_auto", "baseline"] + (["baseline2"] if extra_baseline else [])
    cdf = df.groupby(["series_id", "condition_id"], as_index=False)[agg_cols].mean()
    n_cond = len(cdf)

    # Compute Spearman rho
    if per_series_rho:
        ax_rhos, bl_rhos, bl2_rhos = [], [], []
        series_details = []
        for sid, g in cdf.groupby("series_id"):
            r_ax = safe_spearman(g["axiom"].to_numpy(), g["truth"].to_numpy())
            r_bl = safe_spearman(g["baseline"].to_numpy(), g["truth"].to_numpy())
            r_bl2 = safe_spearman(g["baseline2"].to_numpy(), g["truth"].to_numpy()) if extra_baseline else float("nan")
            if np.isfinite(r_ax):
                ax_rhos.append(r_ax)
            if np.isfinite(r_bl):
                bl_rhos.append(r_bl)
            if np.isfinite(r_bl2):
                bl2_rhos.append(r_bl2)
            series_details.append((sid, len(g), r_ax, r_bl, r_bl2))
        rho_ax = float(np.mean(ax_rhos)) if ax_rhos else float("nan")
        abs_rho_ax = float(np.mean([abs(r) for r in ax_rhos])) if ax_rhos else float("nan")
        rho_bl = float(np.mean(bl_rhos)) if bl_rhos else float("nan")
        abs_rho_bl = float(np.mean([abs(r) for r in bl_rhos])) if bl_rhos else float("nan")
        rho_ax_pool = safe_spearman(cdf["axiom"].to_numpy(), cdf["truth"].to_numpy())
        rho_bl_pool = safe_spearman(cdf["baseline"].to_numpy(), cdf["truth"].to_numpy())
        # Per-series LOO-CV RMSE (averaged across series)
        ax_rmses, bl_rmses, ax_maes, bl_maes = [], [], [], []
        for sid, g in cdf.groupby("series_id"):
            ra, ma = loocv_linear_rmse_mae(g["axiom"].to_numpy(), g["truth"].to_numpy())
            rb, mb = loocv_linear_rmse_mae(g["baseline"].to_numpy(), g["truth"].to_numpy())
            if np.isfinite(ra) and np.isfinite(rb):
                ax_rmses.append(ra)
                bl_rmses.append(rb)
                ax_maes.append(ma)
                bl_maes.append(mb)
        loo_rmse_ax = float(np.mean(ax_rmses)) if ax_rmses else float("nan")
        loo_rmse_bl = float(np.mean(bl_rmses)) if bl_rmses else float("nan")
        loo_mae_ax = float(np.mean(ax_maes)) if ax_maes else float("nan")
        loo_mae_bl = float(np.mean(bl_maes)) if bl_maes else float("nan")
        raw_rmse_ax = raw_mae_ax = raw_rmse_bl = raw_mae_bl = float("nan")
    else:
        series_details = []
        rho_ax = safe_spearman(cdf["axiom"].to_numpy(), cdf["truth"].to_numpy())
        abs_rho_ax = abs(rho_ax) if np.isfinite(rho_ax) else float("nan")
        rho_bl = safe_spearman(cdf["baseline"].to_numpy(), cdf["truth"].to_numpy())
        abs_rho_bl = abs(rho_bl) if np.isfinite(rho_bl) else float("nan")
        rho_ax_pool, rho_bl_pool = rho_ax, rho_bl
        loo_rmse_ax, loo_mae_ax = loocv_linear_rmse_mae(cdf["axiom"].to_numpy(), cdf["truth"].to_numpy())
        loo_rmse_bl, loo_mae_bl = loocv_linear_rmse_mae(cdf["baseline"].to_numpy(), cdf["truth"].to_numpy())
        if direct_units:
            raw_rmse_ax, raw_mae_ax = raw_rmse_mae(cdf["axiom"].to_numpy(), cdf["truth"].to_numpy())
            raw_rmse_bl, raw_mae_bl = raw_rmse_mae(cdf["baseline"].to_numpy(), cdf["truth"].to_numpy())
        else:
            raw_rmse_ax = raw_mae_ax = raw_rmse_bl = raw_mae_bl = float("nan")

    # Per-spectrum Spearman for completeness
    spec_rho_ax = safe_spearman(df["axiom"].to_numpy(), df["truth"].to_numpy())
    spec_rho_bl = safe_spearman(df["baseline"].to_numpy(), df["truth"].to_numpy())

    # Primary RMSE ratio for gate check
    if direct_units and np.isfinite(raw_rmse_ax) and np.isfinite(raw_rmse_bl) and raw_rmse_bl > 1e-12:
        err_ratio_raw = raw_rmse_ax / raw_rmse_bl
    else:
        err_ratio_raw = float("nan")
    if np.isfinite(loo_rmse_ax) and np.isfinite(loo_rmse_bl) and loo_rmse_bl > 1e-12:
        err_ratio_loo = loo_rmse_ax / loo_rmse_bl
    else:
        err_ratio_loo = float("nan")

    primary_err_ratio = err_ratio_raw if direct_units else err_ratio_loo
    rho_pass = np.isfinite(abs_rho_ax) and abs_rho_ax >= GATE_RHO
    err_pass = np.isfinite(primary_err_ratio) and primary_err_ratio <= GATE_ERR_RATIO
    status = "PASS" if (rho_pass and err_pass and app_hint >= 0.95) else "FAIL"

    print(f"\n--- [{name}] gauge={gauge_key} | baseline={baseline_label} ---")
    print(f"  N_spectra={n_spec} | N_conditions={n_cond} | applicable(hint)={app_hint*100:.1f}% | applicable(auto)={app_auto*100:.1f}%")
    if per_series_rho:
        print(f"  Mean per-series Spearman rho: Axiom={rho_ax:+.4f} (|rho|={abs_rho_ax:.4f}) | Baseline={rho_bl:+.4f} (|rho|={abs_rho_bl:.4f})")
        print(f"  Pooled cond Spearman rho:     Axiom={rho_ax_pool:+.4f} | Baseline={rho_bl_pool:+.4f} | Per-spec rho: Axiom={spec_rho_ax:+.4f}, Baseline={spec_rho_bl:+.4f}")
    else:
        print(f"  Condition Spearman rho:       Axiom={rho_ax:+.4f} (|rho|={abs_rho_ax:.4f}) | Baseline={rho_bl:+.4f} (|rho|={abs_rho_bl:.4f})")
        print(f"  Per-spectrum Spearman rho:    Axiom={spec_rho_ax:+.4f} | Baseline={spec_rho_bl:+.4f}")
    if direct_units:
        print(f"  Raw RMSE / MAE (phys units):  Axiom={raw_rmse_ax:.3f} / {raw_mae_ax:.3f} | Baseline={raw_rmse_bl:.3f} / {raw_mae_bl:.3f} | Ratio(Raw)={err_ratio_raw:.3f}")
    print(f"  LOO-CV RMSE / MAE (cal):      Axiom={loo_rmse_ax:.3f} / {loo_mae_ax:.3f} | Baseline={loo_rmse_bl:.3f} / {loo_mae_bl:.3f} | Ratio(LOO)={err_ratio_loo:.3f}")

    if extra_baseline is not None:
        b2_name = extra_baseline[0]
        if per_series_rho:
            r_b2 = float(np.mean([x[4] for x in series_details if np.isfinite(x[4])]))
            ar_b2 = float(np.mean([abs(x[4]) for x in series_details if np.isfinite(x[4])]))
            b2_rmses = [loocv_linear_rmse_mae(g["baseline2"].to_numpy(), g["truth"].to_numpy())[0]
                        for _, g in cdf.groupby("series_id")]
            b2_rmses = [v for v in b2_rmses if np.isfinite(v)]
            b2_loo = float(np.mean(b2_rmses)) if b2_rmses else float("nan")
        else:
            r_b2 = safe_spearman(cdf["baseline2"].to_numpy(), cdf["truth"].to_numpy())
            ar_b2 = abs(r_b2) if np.isfinite(r_b2) else float("nan")
            b2_loo, _ = loocv_linear_rmse_mae(cdf["baseline2"].to_numpy(), cdf["truth"].to_numpy())
        print(f"  Secondary baseline ({b2_name}): rho={r_b2:+.4f} (|rho|={ar_b2:.4f}) | LOO-CV RMSE={b2_loo:.3f}")

    reasons = []
    if not rho_pass:
        reasons.append(f"|rho|={abs_rho_ax:.4f} < {GATE_RHO:.2f}")
    if not err_pass:
        reasons.append(f"RMSE_ratio={primary_err_ratio:.3f} > {GATE_ERR_RATIO:.2f}")
    if app_hint < 0.95:
        reasons.append(f"applicable={app_hint*100:.1f}% < 95%")
    if status == "PASS":
        print(f"  GATE: PASS (|rho|={abs_rho_ax:.4f} >= {GATE_RHO:.2f}, RMSE_ratio={primary_err_ratio:.3f} <= {GATE_ERR_RATIO:.2f})")
    else:
        print(f"  GATE: FAIL (chua dat: {', '.join(reasons)})")

    if show_errors:
        if per_series_rho and series_details:
            print("  Per-series breakdown:")
            for sid, ng, rax, rbl, rbl2 in series_details:
                s2 = f" | b2_rho={rbl2:+.4f}" if extra_baseline else ""
                print(f"    {sid:26s} (n={ng:2d}): Axiom rho={rax:+.4f} | Baseline rho={rbl:+.4f}{s2}")
        print("  Sample condition table (first 15 or largest errors):")
        cdf_show = cdf.copy()
        if direct_units:
            cdf_show["err"] = cdf_show["axiom"] - cdf_show["truth"]
            cdf_show = cdf_show.reindex(cdf_show["err"].abs().sort_values(ascending=False).index)
        for _, r in cdf_show.head(15).iterrows():
            b2s = f" | b2={r['baseline2']:.4f}" if extra_baseline else ""
            print(f"    {r['series_id']:18s} | {r['condition_id']:18s} | truth={r['truth']:7.2f} | axiom={r['axiom']:8.4f} | base={r['baseline']:8.4f}{b2s}")

    return {
        "name": name,
        "gauge": gauge_key,
        "baseline_label": baseline_label,
        "n_spec": n_spec,
        "n_cond": n_cond,
        "app_hint": app_hint,
        "app_auto": app_auto,
        "rho_ax": rho_ax,
        "abs_rho_ax": abs_rho_ax,
        "rho_bl": rho_bl,
        "abs_rho_bl": abs_rho_bl,
        "raw_rmse_ax": raw_rmse_ax,
        "raw_rmse_bl": raw_rmse_bl,
        "loo_rmse_ax": loo_rmse_ax,
        "loo_rmse_bl": loo_rmse_bl,
        "err_ratio": primary_err_ratio,
        "status": status,
    }


# ---------------------------------------------------------------------------
# DEV Loaders
# ---------------------------------------------------------------------------
def _integrate_latvia_dsc_set1(xlsx_path: Path) -> dict[tuple[str, int], float]:
    """Cooling enthalpy Xc (%) from Latvia DSC_set1_cryst_temp.xlsx.
    Uses valid mass sheets (replaces PP1 1000h mass=1.0mg error with PP1 1000h - 2 mass=5.26mg).
    """
    wb = openpyxl.load_workbook(xlsx_path, read_only=True, data_only=True)
    out: dict[tuple[str, int], float] = {}
    for name in wb.sheetnames:
        if "kop" in name.lower():
            continue
        m = re.match(r"^(HDPE|LLDPE|LDPE|PP1|PP2)\s+(\d+)h(?:\s*-\s*2)?$", name.strip())
        if not m:
            continue
        poly, hrs = m.group(1), int(m.group(2))
        ws = wb[name]
        rows = list(ws.iter_rows(values_only=True))
        t_col = T_col = hf_col = mass_mg = None
        for r in rows[:5]:
            for j, v in enumerate(r):
                sv = str(v).strip().lower() if v is not None else ""
                if sv == "t":
                    t_col = j
                elif sv == "tr":
                    T_col = j
                elif sv == "heatflow":
                    hf_col = j
                elif "iesvars" in sv and j + 1 < len(r) and isinstance(r[j + 1], (int, float)):
                    mass_mg = float(r[j + 1])
        # Skip unweighed PP1 1000h sheet (mass=1.0 mg placeholder; valid repeat is 'PP1 1000h - 2')
        if mass_mg is not None and mass_mg <= 1.5:
            continue
        t_arr, T_arr, hf_arr = [], [], []
        for r in rows[2:]:
            if r and t_col is not None and T_col is not None and hf_col is not None and len(r) > hf_col:
                tv, Tv, hv = r[t_col], r[T_col], r[hf_col]
                if isinstance(tv, (int, float)) and isinstance(Tv, (int, float)) and isinstance(hv, (int, float)):
                    t_arr.append(float(tv))
                    T_arr.append(float(Tv))
                    if len(r) > hf_col + 1 and isinstance(r[hf_col + 1], (int, float)):
                        hf_arr.append(float(r[hf_col + 1]))
                    elif mass_mg:
                        hf_arr.append(float(hv) / mass_mg)
        t_arr, T_arr, hf_arr = np.array(t_arr), np.array(T_arr), np.array(hf_arr)
        is_pp = poly.startswith("PP")
        lo, hi = (80.0, 145.0) if is_pp else (60.0, 135.0)
        mask = (T_arr >= lo) & (T_arr <= hi)
        tm, hm = t_arr[mask], hf_arr[mask]
        order = np.argsort(tm)
        tm, hm = tm[order], hm[order]
        bl = np.linspace(hm[0], hm[-1], len(hm))
        diff = hm - bl
        peak_sign = np.sign(diff[np.argmax(np.abs(diff))])
        dH = float(np.trapezoid(np.maximum(0.0, peak_sign * diff), tm))
        dh100 = 207.0 if is_pp else 293.0
        out[(poly, hrs)] = 100.0 * dH / dh100
    wb.close()
    return out


def load_dev_latvia() -> tuple[list[SampleRecord], list[SampleRecord], list[SampleRecord]]:
    ftir_p = fetch("z14591484/ATR_FTIR_spectra.xlsx")
    dsc_p = fetch("z14591484/DSC_set1_cryst_temp.xlsx")
    dsc_map = _integrate_latvia_dsc_set1(dsc_p)

    wb = openpyxl.load_workbook(ftir_p, read_only=True, data_only=True)
    ci_recs, pe_recs, pp_recs = [], [], []
    for name in wb.sheetnames:
        m = re.match(r"^(LDPE|HDPE|LLDPE|PP1|PP2)(?:\s+(\d+)h)?$", name.strip())
        if not m:
            continue
        poly, hrs = m.group(1), int(m.group(2)) if m.group(2) else 0
        ws = wb[name]
        wns, reps = [], [[], [], []]
        for r in ws.iter_rows(values_only=True):
            if r and len(r) >= 4 and isinstance(r[0], (int, float)) and isinstance(r[1], (int, float)):
                wns.append(float(r[0]))
                for j in range(3):
                    reps[j].append(float(r[j + 1]) if isinstance(r[j + 1], (int, float)) else np.nan)
        wn_raw = np.array(wns, float)
        mf = "pp" if poly.startswith("PP") else "pe"
        cond = f"{poly}_{hrs}h"
        for j in range(3):
            y_raw = np.array(reps[j], float)
            wn, y = _ensure_ascending(wn_raw, y_raw)
            sid = f"{cond}_r{j+1}"
            ci_recs.append(SampleRecord(sid, poly, cond, mf, "diamond_atr", wn, y, float(hrs), "UV_hours"))
            if (poly, hrs) in dsc_map:
                xc = dsc_map[(poly, hrs)]
                if mf == "pe":
                    pe_recs.append(SampleRecord(sid, "Latvia_PE", cond, "pe", "diamond_atr", wn, y, xc, "DSC_Xc_%"))
                else:
                    pp_recs.append(SampleRecord(sid, "Latvia_PP", cond, "pp", "diamond_atr", wn, y, xc, "DSC_Xc_%"))
    wb.close()
    return ci_recs, pe_recs, pp_recs


def _parse_poznan_txt(raw_bytes: bytes) -> tuple[np.ndarray, np.ndarray]:
    txt = raw_bytes.decode("latin-1", errors="replace")
    wns, ys = [], []
    in_data = False
    for line in txt.splitlines():
        s = line.strip()
        if s.upper().startswith("XYDATA"):
            in_data = True
            continue
        if not in_data or not s:
            continue
        parts = s.split()
        if len(parts) >= 2:
            try:
                wns.append(float(parts[0].replace(",", ".")))
                ys.append(float(parts[1].replace(",", ".")))
            except ValueError:
                pass
    return _ensure_ascending(np.array(wns), np.array(ys))


def load_dev_poznan() -> tuple[list[SampleRecord], list[SampleRecord]]:
    ftir_zip = fetch("z18946029/FTIR_spectra.zip")
    dsc_zip = fetch("z18946029/DSC.zip")

    # Integrate DSC heating scans -> Xc (%)
    dsc_vals: dict[tuple[str, str], list[float]] = defaultdict(list)
    with zipfile.ZipFile(dsc_zip) as zf:
        for n in zf.namelist():
            m = re.match(r"DSC_(LDPE-[A-Z]+-\d+)_([^_]+)_H_(\d+)", Path(n).name)
            if not m:
                continue
            grade, cond = m.group(1), m.group(2)
            txt = zf.read(n).decode("latin-1", errors="replace")
            T, t, hf = [], [], []
            for line in txt.splitlines():
                if not line or line.startswith("#"):
                    continue
                parts = line.split(";")
                if len(parts) >= 3:
                    try:
                        T.append(float(parts[0].replace(",", ".")))
                        t.append(float(parts[1].replace(",", ".")))
                        hf.append(float(parts[2].replace(",", ".")))
                    except ValueError:
                        pass
            T, t, hf = np.array(T), np.array(t), np.array(hf)
            mask = (T >= 45.0) & (T <= 135.0)
            if mask.sum() < 20:
                continue
            tm, hm = t[mask] * 60.0, hf[mask]
            order = np.argsort(tm)
            tm, hm = tm[order], hm[order]
            bl = np.linspace(hm[0], hm[-1], len(hm))
            diff = hm - bl
            peak_sign = np.sign(diff[np.argmax(np.abs(diff))])
            dH = float(np.trapezoid(np.maximum(0.0, peak_sign * diff), tm))
            dsc_vals[(grade, cond)].append(100.0 * dH / 293.0)
    dsc_map = {k: float(np.mean(v)) for k, v in dsc_vals.items()}

    ci_recs, pe_recs = [], []
    # Also attach unaged (day=0) spectra to each temperature trajectory (90/100/110 C)
    unaged_by_grade: dict[str, list[tuple[str, np.ndarray, np.ndarray]]] = defaultdict(list)
    aged_items: list[tuple[str, str, int, int, str, np.ndarray, np.ndarray]] = []
    with zipfile.ZipFile(ftir_zip) as zf:
        for n in sorted(zf.namelist()):
            fn = Path(n).name
            m = re.match(r"FTIR_spectra_(LDPE-[A-Z]+-\d+)_([^_]+)_(\d+)", fn)
            if not m:
                continue
            grade, cond, rep = m.group(1), m.group(2), m.group(3)
            wn, y = _parse_poznan_txt(zf.read(n))
            if len(wn) < 100:
                continue
            if cond == "0":
                unaged_by_grade[grade].append((rep, wn, y))
            else:
                mt = re.match(r"^(\d+)-(\d+)$", cond)
                if mt:
                    temp, days = int(mt.group(1)), int(mt.group(2))
                    aged_items.append((grade, cond, temp, days, rep, wn, y))
            if (grade, cond) in dsc_map:
                pe_recs.append(
                    SampleRecord(f"{grade}_{cond}_r{rep}", "Poznan_LDPE", f"{grade}_{cond}",
                                 "pe", "diamond_atr", wn, y, dsc_map[(grade, cond)], "DSC_Xc_%")
                )

    # Build 9 (grade, temp) trajectories including t=0 unaged baseline for each
    temps_by_grade: dict[str, set[int]] = defaultdict(set)
    for grade, cond, temp, days, rep, wn, y in aged_items:
        temps_by_grade[grade].add(temp)
        ci_recs.append(
            SampleRecord(f"{grade}_{temp}C_{days}d_r{rep}", f"{grade}_{temp}C", f"{grade}_{temp}C_{days:02d}d",
                         "pe", "diamond_atr", wn, y, float(days), "aging_days")
        )
    for grade, temps in temps_by_grade.items():
        for temp in sorted(temps):
            for rep, wn, y in unaged_by_grade[grade]:
                ci_recs.append(
                    SampleRecord(f"{grade}_{temp}C_0d_r{rep}", f"{grade}_{temp}C", f"{grade}_{temp}C_00d",
                                 "pe", "diamond_atr", wn, y, 0.0, "aging_days")
                )
    return ci_recs, pe_recs


def load_dev_torino_acrylate() -> list[SampleRecord]:
    zp = fetch("z5800056/CM+PI_N2.zip")
    recs = []
    with zipfile.ZipFile(zp) as zf:
        for n in sorted(zf.namelist()):
            if not n.upper().endswith(".CSV") or "BKG" in n.upper() or "BACKGROUND" in n.upper():
                continue
            parts = Path(n).parts
            run_dir = parts[-2] if len(parts) >= 2 else "run"
            stem = Path(n).stem.upper()
            if "NOUV" in stem:
                t_sec = 0.0
            else:
                mt = re.search(r"(\d+)\s*SEC", stem)
                if not mt:
                    continue
                t_sec = float(mt.group(1))
            mp = re.search(r"(\d+)\s*MW", run_dir.upper())
            mw = float(mp.group(1)) if mp else 100.0
            txt = zf.read(n).decode("latin-1", errors="replace")
            wns, ys = [], []
            for line in txt.splitlines():
                cols = line.strip().split(",")
                if len(cols) >= 2:
                    try:
                        wns.append(float(cols[0]))
                        ys.append(float(cols[1]))
                    except ValueError:
                        pass
            wn, y = _ensure_ascending(np.array(wns), np.array(ys))
            if len(wn) < 100:
                continue
            recs.append(
                SampleRecord(
                    f"{run_dir}_{stem}",
                    run_dir,
                    f"{run_dir}_{int(t_sec):03d}s",
                    "methacrylate",
                    "transmission",
                    wn,
                    y,
                    t_sec,
                    "UV_seconds",
                    extra={"dose_mJ_cm2": mw * t_sec},
                )
            )
    return recs


def load_dev_ucsb_silicone() -> list[SampleRecord]:
    zp = fetch("z12667603/MainText.zip")
    recs = []
    with zipfile.ZipFile(zp) as zf:
        df = pd.read_csv(io.BytesIO(zf.read("MainText/Figure3/Figure3a.csv")))
    # Paired x/y columns: Figure3a_{name}_x, Figure3a_{name}_y (in %T)
    order_truth = [("crosslinker", 0.0), ("PDMScopolymer", 0.5), ("CuredNetwork", 1.0)]
    for name, cure_stage in order_truth:
        xcol, ycol = f"Figure3a_{name}_x", f"Figure3a_{name}_y"
        if xcol not in df.columns or ycol not in df.columns:
            continue
        wn, y_t = _ensure_ascending(df[xcol].to_numpy(float), df[ycol].to_numpy(float))
        y_abs = _trans_to_abs(y_t, is_percent=True)
        recs.append(SampleRecord(name, "UCSB_Silicone", name, "silicone", "transmission", wn, y_abs, cure_stage, "cure_stage"))
    return recs


# ---------------------------------------------------------------------------
# HELD-OUT Loaders (NEVER executed during Phase 1!)
# ---------------------------------------------------------------------------
def load_heldout_niva() -> tuple[list[SampleRecord], list[SampleRecord], list[SampleRecord]]:
    xlsx = fetch("z7920327/All_samples_dataset_FTIR.xlsx")
    wb = openpyxl.load_workbook(xlsx, read_only=True, data_only=True)
    ws = wb[wb.sheetnames[0]]
    rows = list(ws.iter_rows(values_only=True))
    wb.close()
    polys = rows[0][1:]
    treats = rows[1][1:]
    ages = rows[2][1:]
    reps = rows[3][1:]
    data_rows = [r for r in rows[5:] if r and isinstance(r[0], (int, float))]
    wn_raw = np.array([float(r[0]) for r in data_rows], float)
    mat = np.array([[float(c) if isinstance(c, (int, float)) else np.nan for c in r[1:]] for r in data_rows], float)

    pe_recs, pp_recs, pla_neg_recs = [], [], []
    for j in range(mat.shape[1]):
        poly = str(polys[j]).strip().upper()
        treat = str(treats[j]).strip()
        age = float(ages[j]) if ages[j] is not None else np.nan
        rep = str(reps[j])
        wn, y = _ensure_ascending(wn_raw, mat[:, j])
        if poly == "PLA":
            pla_neg_recs.append(SampleRecord(f"PLA_{treat}_{int(age)}h_r{rep}", "NIVA_PLA", f"PLA_{treat}_{int(age)}h",
                                             "pla", "diamond_atr", wn, y, age, "UV_hours"))
        elif treat in ("Pristine", "UV aged") and poly in ("PE", "PP"):
            mf = "pe" if poly == "PE" else "pp"
            rec = SampleRecord(f"{poly}_{treat}_{int(age)}h_r{rep}", f"NIVA_{poly}", f"{poly}_{int(age):03d}h",
                               mf, "diamond_atr", wn, y, age, "UV_hours")
            if poly == "PE":
                pe_recs.append(rec)
            else:
                pp_recs.append(rec)
    return pe_recs, pp_recs, pla_neg_recs


def load_heldout_augsburg() -> tuple[list[SampleRecord], list[SampleRecord]]:
    ci_df = pd.read_csv(fetch("z14417456/ESR06_11.csv"), sep=";")
    # Map (film, uv_days, rep, abraded) -> author CI
    author_ci: dict[tuple[str, int, int, bool], float] = {}
    for _, r in ci_df.iterrows():
        uv_d = int(round(float(r["UV_time"])))
        for col in ci_df.columns[1:]:
            val = float(r[col])
            if val <= -999:
                continue
            m = re.match(r"^([A-Z0-9]+?)(_a)?_(\d+)$", col.strip())
            if m:
                author_ci[(m.group(1), uv_d, int(m.group(3)), bool(m.group(2)))] = val

    film_files = [
        ("ML2B", "z14417456/ESR06_16.csv"),
        ("ML2W", "z14417456/ESR06_17.csv"),
        ("GL1", "z14417456/ESR06_18.csv"),
        ("GL2", "z14417456/ESR06_19.csv"),
        ("MS1", "z14417456/ESR06_110.csv"),
        ("MS2", "z14417456/ESR06_111.csv"),
        ("ML1B", "z14417456/ESR06_112.csv"),
        ("ML1W", "z14417456/ESR06_113.csv"),
    ]
    uv_recs, ci_truth_recs = [], []
    for film, rel in film_files:
        df = pd.read_csv(fetch(rel), sep=";")
        wn_raw = df.iloc[:, 0].to_numpy(float)
        for col in df.columns[1:]:
            m = re.match(r"^([A-Z0-9]+?)(_a)?_(\d+)_(\d+)$", col.strip())
            if not m:
                continue
            fcode, abr, days, rep = m.group(1), bool(m.group(2)), int(m.group(3)), int(m.group(4))
            y_raw = df[col].to_numpy(float)
            if np.any(y_raw <= -999) or not np.all(np.isfinite(y_raw)):
                continue
            wn, y_t = _ensure_ascending(wn_raw, y_raw)
            # Stored as fractional transmittance (0..1)
            is_pct = bool(np.nanmedian(y_t) > 2.0)
            y_abs = _trans_to_abs(y_t, is_percent=is_pct)
            series = f"{fcode}_UV+abr" if abr else f"{fcode}_UV"
            cond = f"{series}_{days:02d}d"
            if not abr:
                uv_recs.append(SampleRecord(f"{cond}_r{rep}", series, cond, "pe", "diamond_atr", wn, y_abs, float(days), "UV_days"))
            if (fcode, days, rep, abr) in author_ci:
                ci_truth_recs.append(SampleRecord(f"{cond}_r{rep}", series, cond, "pe", "diamond_atr",
                                                  wn, y_abs, author_ci[(fcode, days, rep, abr)], "Author_CI"))
    return uv_recs, ci_truth_recs


def load_heldout_nist_pe() -> list[SampleRecord]:
    readme = fetch("nist_mds2_3035/README.txt").read_text(errors="replace")
    xc_map: dict[int, float] = {}
    for line in readme.splitlines():
        m = re.match(r"^\s*(\d+)\s+\S+\s+[\d.]+\s+[\d.]+\s+[\d.]+\s+[\d.]+\s+([\d.]+)\s*$", line)
        if m:
            xc_map[int(m.group(1))] = float(m.group(2))
    recs = []
    for idx in range(1, 17):
        if idx not in xc_map:
            continue
        p = fetch(f"nist_mds2_3035/entry_{idx:02d}_atr.csv")
        arr = np.loadtxt(p, delimiter=",")
        wn, y = _ensure_ascending(arr[:, 0], arr[:, 1])
        recs.append(SampleRecord(f"NIST_Entry_{idx:02d}", "NIST_PE", f"Entry_{idx:02d}",
                                 "pe", "diamond_atr", wn, y, xc_map[idx], "DSC_Xc_%"))
    return recs


def load_heldout_pamukkale_pe() -> list[SampleRecord]:
    zp = fetch("z25221613/LDPE_Diatomite_MCC_Data_v1.1.0.zip")
    recs = []
    with zipfile.ZipFile(zp) as zf:
        idx_df = pd.read_csv(io.BytesIO(zf.read("LDPE_Diatomite_MCC_Data/FTIR/point_export_index.csv")))
        th_df = pd.read_csv(io.BytesIO(zf.read("LDPE_Diatomite_MCC_Data/analysis/thermal_parameters_recalculated.csv")))
        xc_map = {}
        for _, r in th_df.iterrows():
            val = pd.to_numeric(r["apparent_crystallinity_from_reported_enthalpy_percent"], errors="coerce")
            if np.isfinite(val):
                xc_map[str(r["sample_code"]).strip()] = float(val)
        for _, r in idx_df.iterrows():
            code = str(r["manuscript_sample_code"]).strip()
            if code not in xc_map:
                continue
            fn = f"LDPE_Diatomite_MCC_Data/FTIR/open_point_exports/{r['open_filename']}"
            sdf = pd.read_csv(io.BytesIO(zf.read(fn)))
            wn, y_t = _ensure_ascending(sdf.iloc[:, 0].to_numpy(float), sdf.iloc[:, 1].to_numpy(float))
            y_abs = _trans_to_abs(y_t, is_percent=True)
            recs.append(SampleRecord(str(r["source_point_code"]), "Pamukkale_LDPE", code,
                                     "pe", "diamond_atr", wn, y_abs, xc_map[code], "DSC_Xc_%"))
    return recs


def load_heldout_ftpo_pp() -> list[SampleRecord]:
    zp = fetch("z17533338/FTPO_051125_AM-PP-CF-Vitrimer-Dataset.zip")
    cf_frac = {"PP-CF20": 0.20, "PPV-CF20": 0.20}
    samples = ["PP-g-MAH", "PPV-0.5", "PPV-0.75", "PPV-1.0", "PP-CF20", "PPV-CF20"]
    recs = []
    with zipfile.ZipFile(zp) as zf:
        for s in samples:
            dsc_fn = f"FTPO_051125_AM-PP-CF-Vitrimer-Dataset/data/DSC/FTPO_301025_AMDSC_{s}_heating.txt"
            ftir_fn = f"FTPO_051125_AM-PP-CF-Vitrimer-Dataset/data/FTIR/FTPO_301025_AMFTIR_{s}.txt"
            # Integrate DSC heating melt peak (100-185 C)
            t_arr, T_arr, hf_arr = [], [], []
            for line in zf.read(dsc_fn).decode("latin-1", errors="replace").splitlines()[2:]:
                parts = line.split()
                if len(parts) >= 5:
                    try:
                        t_arr.append(float(parts[1].replace(",", ".")))
                        hf_arr.append(float(parts[2].replace(",", ".")))
                        T_arr.append(float(parts[4].replace(",", ".")))
                    except ValueError:
                        pass
            t_arr, T_arr, hf_arr = np.array(t_arr), np.array(T_arr), np.array(hf_arr)
            mask = (T_arr >= 100.0) & (T_arr <= 185.0)
            tm, hm = t_arr[mask], hf_arr[mask]
            order = np.argsort(tm)
            tm, hm = tm[order], hm[order]
            bl = np.linspace(hm[0], hm[-1], len(hm))
            diff = hm - bl
            peak_sign = np.sign(diff[np.argmax(np.abs(diff))])
            dH = float(np.trapezoid(np.maximum(0.0, peak_sign * diff), tm))
            w_pp = 1.0 - cf_frac.get(s, 0.0)
            xc = 100.0 * dH / (207.0 * w_pp)

            # Parse FTIR %T (decimal comma)
            wns, ys = [], []
            for line in zf.read(ftir_fn).decode("latin-1", errors="replace").splitlines()[2:]:
                parts = line.split()
                if len(parts) >= 2:
                    try:
                        wns.append(float(parts[0].replace(",", ".")))
                        ys.append(float(parts[1].replace(",", ".")))
                    except ValueError:
                        pass
            wn, y_t = _ensure_ascending(np.array(wns), np.array(ys))
            y_abs = _trans_to_abs(y_t, is_percent=True)
            recs.append(SampleRecord(s, "FTPO_PP", s, "pp", "diamond_atr", wn, y_abs, xc, "DSC_Xc_%"))
    return recs


def load_heldout_umcs_acrylate() -> list[SampleRecord]:
    """Binary uncured (0) vs cured (1) Bruker OPUS spectra across 7 acrylate/methacrylate formulations."""
    zp = fetch("z14723415/FT-IR_analysis.zip")
    target_folders = (
        "BMEP-HEA degree of conversion (DC)/",
        "BMEP-HPA DC/",
        "Non-dynamic reference copolymers DC/",
    )
    recs = []
    with zipfile.ZipFile(zp) as zf:
        for n in sorted(zf.namelist()):
            if n.endswith("/") or not any(f in n for f in target_folders):
                continue
            fn = Path(n).name
            if not re.search(r"\.\d+$", fn):
                continue
            # Determine formulation & binary uncured vs cured state
            is_uncured = "uncured" in fn.lower()
            base = re.sub(r"[\s_-]*uncured.*", "", fn, flags=re.I)
            base = re.sub(r"\.\d+$", "", base).strip(" -_")
            # Normalize formulation name
            for form in [
                "TEGDMA0.8-TMPTA0.2-HEA1.8", "TMPTA1-HEA5",
                "BMEP1-HEA2", "BMEP1-HEA6", "BMEP1-HPA2", "BMEP1-HPA6", "BMEP",
            ]:
                if base.startswith(form):
                    form_name = form
                    break
            else:
                continue
            raw = zf.read(n)
            with tempfile.NamedTemporaryFile(suffix=".0", delete=False) as tf:
                tf.write(raw)
                tmp = tf.name
            try:
                sp = opus_io.load_opus_file(tmp)
                wn, y = _ensure_ascending(sp.raw_wavenumbers, sp.raw_absorbance)
                if len(wn) < 100:
                    continue
                recs.append(
                    SampleRecord(
                        fn,
                        form_name,
                        f"{form_name}_{'uncured' if is_uncured else 'cured'}",
                        "methacrylate",
                        "diamond_atr",
                        wn,
                        y,
                        0.0 if is_uncured else 1.0,
                        "cured_binary",
                    )
                )
            except Exception:
                continue
            finally:
                os.unlink(tmp)
    return recs


# ---------------------------------------------------------------------------
# Non-Applicable Material Leak Gate (DEV = Open Specy DEV_LABS; HELD-OUT = unknowns + NIVA PLA)
# ---------------------------------------------------------------------------
GROUP_TO_HINT = {
    "olefin": "polyolefin",
    "styrenic": "polystyrene",
    "polyester": "polyester",
    "cellulose": "cellulose",
    "protein": "protein",
    "diene": "rubber",
    "vinylester": "eva",
    "polyamide": "polyamide",
    "OOD": "unknown_nonpolymer",
    "silicone": "silicone",
    "silicate": "silicate",
    "fluoro": "ptfe",
    "peg": "peg",
    "pom": "pom",
    "pc": "polycarbonate",
    "pu": "polyurethane",
    "sulfate": "gypsum",
    "oxide": "mineral_oxide",
    "carbonate": "calcite",
    "acrylic": "pmma",
    "pvc": "pvc",
    "pvoh": "pvoh",
    "polyimide": "polyimide",
    "pan": "pan",
    "epoxy": "epoxy",
}

NON_APPLICABLE_GROUPS: dict[str, set[str]] = {
    "carbonyl_oxidation_index": {
        "polyester", "acrylic", "pc", "polyamide", "pu", "vinylester", "polyimide",
        "protein", "carbonate", "silicate", "sulfate", "oxide", "silicone", "fluoro",
        "cellulose", "OOD", "pla",
    },
    "hydroxyl_hydrolysis_index": {
        "cellulose", "pvoh", "peg", "protein", "carbonate", "silicate", "sulfate",
        "oxide", "fluoro", "silicone", "OOD",
    },
    "epoxy_oxirane_ratio": set(GROUP_TO_HINT.keys()) - {"epoxy"} | {"pla"},
    "pu_residual_nco": set(GROUP_TO_HINT.keys()) - {"pu"} | {"pla"},
    "silicone_sih_cure": set(GROUP_TO_HINT.keys()) - {"silicone"} | {"pla"},
    "uv_acrylate_cc_ratio": set(GROUP_TO_HINT.keys()) - {"acrylic"} | {"pla"},
    "crystallinity_pe": set(GROUP_TO_HINT.keys()) - {"olefin"} | {"pla"},
    "crystallinity_pp": set(GROUP_TO_HINT.keys()) - {"olefin"} | {"pla"},
    "crystallinity_pet": set(GROUP_TO_HINT.keys()) - {"polyester"} | {"pla"},
    "crystallinity_pa": set(GROUP_TO_HINT.keys()) - {"polyamide"} | {"pla"},
    "crystallinity_ptfe": set(GROUP_TO_HINT.keys()) - {"fluoro"} | {"pla"},
}


def load_dev_openspecy_leak_pool(per_group: int = 25, seed: int = 42) -> list[tuple[str, str, str, np.ndarray, np.ndarray]]:
    """Balanced deterministic sample from Open Specy DEV_LABS ONLY (ZERO EXAM, ZERO KIT)."""
    import arena
    wn, x, m = arena.load()
    core = (wn >= 800) & (wn <= 3050)
    covered = np.isfinite(np.asarray(x[core])).mean(0) > 0.93
    sn = pd.to_numeric(m.sn, errors="coerce").fillna(0)
    ok = m.query_ok & covered & (sn >= 10) & m.lab.isin(arena.DEV_LABS) & (m.lab != arena.KIT_LAB)
    rng = np.random.default_rng(seed)
    pool = []
    seen_vecs: dict[str, list[np.ndarray]] = defaultdict(list)

    for grp, gdf in m[ok].groupby("group"):
        # Round-robin across DEV labs inside each group
        by_lab = {l: list(rng.permutation(d.index.to_numpy())) for l, d in gdf.groupby("lab")}
        labs = sorted(by_lab.keys())
        picked = 0
        while picked < per_group and any(by_lab.values()):
            for l in labs:
                if picked >= per_group:
                    break
                while by_lab[l]:
                    idx = int(by_lab[l].pop())
                    y = np.asarray(x[:, idx], float)
                    fin = np.isfinite(y)
                    if fin.sum() < 200:
                        continue
                    v = np.nan_to_num(y)
                    v = v - v.mean()
                    norm = np.linalg.norm(v)
                    if norm < 1e-12:
                        continue
                    v = v / norm
                    if any(float(v @ o) > 0.99999 for o in seen_vecs[l]):
                        continue
                    seen_vecs[l].append(v)
                    wn_i, y_i = _ensure_ascending(wn[fin], y[fin])
                    sid = f"{l}:{grp}:{m.loc[idx, 'spectrum_identity']}"
                    pool.append((sid, str(grp), GROUP_TO_HINT.get(str(grp), str(grp)), wn_i, y_i))
                    picked += 1
                    break
    return pool


def evaluate_leak_gate(
    title: str,
    items: list[tuple[str, str, str, np.ndarray, np.ndarray]],
    show_errors: bool = False,
) -> dict[str, Any]:
    """Evaluate non-applicable leak rates under BOTH material_family='' (auto) and explicit hint."""
    print(f"\n=== NON-APPLICABLE LEAK GATE: {title} (N={len(items)} spectra) ===")
    summary: dict[str, dict[str, Any]] = {}
    for mode_name, use_hint in [("auto (material_family='')", False), ("hinted (true group)", True)]:
        counts = {gk: [0, 0] for gk in ALL_GAUGE_KEYS}  # [leaks, total_non_applicable]
        leak_examples: dict[str, list[str]] = defaultdict(list)
        for sid, grp, hint, wn, y in items:
            spec = opus_io.condition_spectrum(wn, y, modality="diamond_atr")
            report = compute_industrial_process_gauges(spec, material_family=(hint if use_hint else ""))
            for gk in ALL_GAUGE_KEYS:
                if grp not in NON_APPLICABLE_GROUPS[gk]:
                    continue
                counts[gk][1] += 1
                val = _extract_gauge(report, gk)
                if np.isfinite(val):
                    counts[gk][0] += 1
                    if len(leak_examples[gk]) < 5:
                        leak_examples[gk].append(f"{sid} -> {float(val):.3f}")
        tot_leaks = sum(v[0] for v in counts.values())
        tot_checks = sum(v[1] for v in counts.values())
        overall_pct = 100.0 * tot_leaks / max(tot_checks, 1)
        gate_ok = overall_pct <= GATE_LEAK_PCT and all((100.0 * v[0] / max(v[1], 1)) <= GATE_LEAK_PCT for v in counts.values() if v[1] > 0)
        print(f"  Mode: {mode_name} | Overall: {tot_leaks}/{tot_checks} ({overall_pct:.2f}%) | GATE: {'PASS' if gate_ok else f'FAIL (chua dat, max/overall > {GATE_LEAK_PCT:.1f}%)'}")
        for gk in ALL_GAUGE_KEYS:
            lk, tot = counts[gk]
            pct = 100.0 * lk / max(tot, 1)
            flag = "  <-- LEAK" if pct > GATE_LEAK_PCT else ""
            print(f"    {gk:28s}: {lk:4d} / {tot:4d} ({pct:5.2f}%){flag}")
            if show_errors and leak_examples[gk]:
                for ex in leak_examples[gk][:3]:
                    print(f"      ex: {ex}")
        summary[mode_name] = {"leaks": tot_leaks, "total": tot_checks, "pct": overall_pct, "per_gauge": counts, "pass": gate_ok}
    return summary


# ---------------------------------------------------------------------------
# Split runners
# ---------------------------------------------------------------------------
def run_dev(show_errors: bool = False) -> None:
    print("=" * 78)
    print("SIDE/GAUGES BENCHMARK — DEV SPLIT (LOCKED PHASE 1)")
    print("=" * 78)

    results = []
    # 1. Latvia DEV (CI, PE Xc, PP Xc)
    lat_ci, lat_pe, lat_pp = load_dev_latvia()
    results.append(evaluate_series_task(
        "DEV-CI-1: Latvia UV PE+PP (z14591484)", lat_ci, "carbonyl_oxidation_index",
        lambda wn, y: baseline_ci_saub(wn, y, 1550.0, 1850.0, 1400.0, 1500.0),
        "SAUB A(1550-1850)/A(1400-1500)", direct_units=False, per_series_rho=True, show_errors=show_errors,
    ))

    # 2. Poznan DEV (CI, PE Xc)
    poz_ci, poz_pe = load_dev_poznan()
    results.append(evaluate_series_task(
        "DEV-CI-2: Poznan Thermal LDPE (z18946029)", poz_ci, "carbonyl_oxidation_index",
        lambda wn, y: baseline_ci_saub(wn, y, 1600.0, 1850.0, 1400.0, 1500.0),
        "Anisko A(1600-1850)/A(1400-1500)", direct_units=False, per_series_rho=True, show_errors=show_errors,
    ))

    # 3. PE Crystallinity DEV
    results.append(evaluate_series_task(
        "DEV-PE-Xc-1: Latvia PE vs DSC (z14591484)", lat_pe, "crystallinity_pe",
        baseline_zerbi_pe, "Zerbi I730/I720 (%)", direct_units=True, per_series_rho=False, show_errors=show_errors,
    ))
    results.append(evaluate_series_task(
        "DEV-PE-Xc-2: Poznan LDPE vs DSC (z18946029)", poz_pe, "crystallinity_pe",
        baseline_zerbi_pe, "Zerbi I730/I720 (%)", direct_units=True, per_series_rho=False, show_errors=show_errors,
    ))

    # 4. PP Crystallinity DEV
    results.append(evaluate_series_task(
        "DEV-PP-Xc-1: Latvia PP vs DSC (z14591484)", lat_pp, "crystallinity_pp",
        baseline_pp_998_973, "Luongo A998/A973", direct_units=False, per_series_rho=False, show_errors=show_errors,
    ))

    # 5. Acrylate / Methacrylate UV Cure DEV
    tor_acr = load_dev_torino_acrylate()
    results.append(evaluate_series_task(
        "DEV-ACR-1: Torino/ICGM Cardanol Methacrylate UV (z5800056)", tor_acr, "uv_acrylate_cc_ratio",
        baseline_acrylate_1638_1725, "Vitale A1638/A1725", direct_units=False, per_series_rho=True,
        show_errors=show_errors, extra_baseline=("A813/A1725", baseline_acrylate_813_1725),
    ))

    # 6. Silicone Cure DEV Sanity Endpoint ONLY (N=3, 1 lab)
    ucsb_sil = load_dev_ucsb_silicone()
    print("\n--- [DEV-SIL-SANITY: UCSB & Dow Silicone (z12667603, N=3 ONLY — NOT HELD-OUT VALIDATED)] ---")
    for mod in ["transmission", "diamond_atr"]:
        print(f"  Modality={mod}:")
        for rec in ucsb_sil:
            spec = opus_io.condition_spectrum(rec.wn, rec.y_abs, modality=mod)
            res_hint = compute_industrial_process_gauges(spec, material_family="silicone")
            res_auto = compute_industrial_process_gauges(spec, material_family="")
            vh = _extract_gauge(res_hint, "silicone_sih_cure")
            va = _extract_gauge(res_auto, "silicone_sih_cure")
            vh = round(vh, 4) if np.isfinite(vh) else None
            va = round(va, 4) if np.isfinite(va) else None
            bl = baseline_silicone_2160_1260(rec.wn, rec.y_abs)
            print(f"    {rec.sample_id:16s} | axiom(hint)={str(vh):>10s} | axiom(auto)={str(va):>10s} | base A2160/A1260={bl:.4f}")

    # 7. Non-Applicable Material Leak Gate (Open Specy DEV_LABS ONLY)
    dev_leak_pool = load_dev_openspecy_leak_pool(per_group=25, seed=42)
    leak_res = evaluate_leak_gate("Open Specy DEV_LABS (balanced, ZERO EXAM/KIT)", dev_leak_pool, show_errors=show_errors)

    # Final Summary Table
    print("\n" + "=" * 78)
    print("DEV BASELINE SUMMARY TABLE")
    print("=" * 78)
    print(f"{'Task':48s} | {'N_c':>3s} | {'App%':>5s} | {'|rho|_Ax':>8s} | {'|rho|_BL':>8s} | {'ErrRat':>6s} | {'Gate'}")
    print("-" * 102)
    for r in results:
        print(
            f"{r['name'][:48]:48s} | {r['n_cond']:3d} | {r['app_hint']*100:5.1f} | "
            f"{r['abs_rho_ax']:8.4f} | {r['abs_rho_bl']:8.4f} | {r['err_ratio']:6.3f} | {r['status']}"
        )
    for mname, mres in leak_res.items():
        print(f"Leak Gate [{mname:25s}]        | {mres['total']:4d} checks | leaks={mres['leaks']} ({mres['pct']:.2f}%) | {'PASS' if mres['pass'] else 'FAIL'}")


def run_heldout(show_errors: bool = False) -> None:
    print("=" * 78)
    print("SIDE/GAUGES BENCHMARK — HELD-OUT SPLIT (KIEM TRA FINAL EVALUATION)")
    print("=" * 78)
    results = []

    # 1. NIVA Norway PE & PP UV-B Carbonyl Index + PLA negative control
    niva_pe, niva_pp, niva_pla = load_heldout_niva()
    results.append(evaluate_series_task(
        "HO-CI-1a: NIVA PE UV-B (z7920327)", niva_pe, "carbonyl_oxidation_index",
        lambda wn, y: baseline_ci_saub(wn, y, 1550.0, 1850.0, 1400.0, 1500.0),
        "SAUB A(1550-1850)/A(1400-1500)", direct_units=False, per_series_rho=False, show_errors=show_errors,
    ))
    results.append(evaluate_series_task(
        "HO-CI-1b: NIVA PP UV-B (z7920327)", niva_pp, "carbonyl_oxidation_index",
        lambda wn, y: baseline_ci_saub(wn, y, 1550.0, 1850.0, 1400.0, 1500.0),
        "SAUB A(1550-1850)/A(1400-1500)", direct_units=False, per_series_rho=False, show_errors=show_errors,
    ))

    # 2. Augsburg plasticulture PE UV films
    aug_uv, aug_ci = load_heldout_augsburg()
    results.append(evaluate_series_task(
        "HO-CI-2a: Augsburg PE vs UV_days (z14417456)", aug_uv, "carbonyl_oxidation_index",
        lambda wn, y: baseline_ci_saub(wn, y, 1550.0, 1850.0, 1400.0, 1500.0),
        "SAUB A(1550-1850)/A(1400-1500)", direct_units=False, per_series_rho=True, show_errors=show_errors,
    ))
    results.append(evaluate_series_task(
        "HO-CI-2b: Augsburg PE vs Author CI (z14417456)", aug_ci, "carbonyl_oxidation_index",
        lambda wn, y: baseline_ci_saub(wn, y, 1550.0, 1850.0, 1400.0, 1500.0),
        "SAUB A(1550-1850)/A(1400-1500)", direct_units=False, per_series_rho=True, show_errors=show_errors,
    ))

    # 3. NIST & Pamukkale PE Crystallinity
    nist_pe = load_heldout_nist_pe()
    results.append(evaluate_series_task(
        "HO-PE-Xc-1: NIST PE vs DSC 60-90% (mds2-3035)", nist_pe, "crystallinity_pe",
        baseline_zerbi_pe, "Zerbi I730/I720 (%)", direct_units=True, per_series_rho=False, show_errors=show_errors,
    ))
    pam_pe = load_heldout_pamukkale_pe()
    results.append(evaluate_series_task(
        "HO-PE-Xc-2: Pamukkale LDPE vs DSC (z25221613)", pam_pe, "crystallinity_pe",
        baseline_zerbi_pe, "Zerbi I730/I720 (%)", direct_units=True, per_series_rho=False, show_errors=show_errors,
    ))

    # 4. FTPO Slovenia PP Crystallinity
    ftpo_pp = load_heldout_ftpo_pp()
    results.append(evaluate_series_task(
        "HO-PP-Xc-1: FTPO PP/CF vs DSC (z17533338)", ftpo_pp, "crystallinity_pp",
        baseline_pp_998_973, "Luongo A998/A973", direct_units=False, per_series_rho=False, show_errors=show_errors,
    ))

    # 5. UMCS Lublin Acrylate/Methacrylate binary uncured vs cured across 7 formulations
    umcs_acr = load_heldout_umcs_acrylate()
    print(f"\n--- [HO-ACR-1: UMCS Lublin 7 Formulations Uncured vs Cured (z14723415, N={len(umcs_acr)})] ---")
    by_form = defaultdict(lambda: {0.0: [], 1.0: []})
    for rec in umcs_acr:
        ax = run_gauge_on_record(rec, "uv_acrylate_cc_ratio", use_hint=True)
        b1638 = baseline_acrylate_1638_1725(rec.wn, rec.y_abs)
        b813 = baseline_acrylate_813_1725(rec.wn, rec.y_abs)
        by_form[rec.series_id][rec.truth].append((ax, b1638, b813))
    n_correct_ax = n_correct_b1 = n_forms = 0
    for form, d in sorted(by_form.items()):
        if not d[0.0] or not d[1.0]:
            continue
        n_forms += 1
        ax0, ax1 = np.nanmean([x[0] for x in d[0.0]]), np.nanmean([x[0] for x in d[1.0]])
        b1_0, b1_1 = np.nanmean([x[1] for x in d[0.0]]), np.nanmean([x[1] for x in d[1.0]])
        b2_0, b2_1 = np.nanmean([x[2] for x in d[0.0]]), np.nanmean([x[2] for x in d[1.0]])
        ok_ax = np.isfinite(ax0) and np.isfinite(ax1) and ax1 < ax0
        ok_b1 = np.isfinite(b1_0) and np.isfinite(b1_1) and b1_1 < b1_0
        n_correct_ax += int(ok_ax)
        n_correct_b1 += int(ok_b1)
        dc_ax = (1.0 - ax1 / ax0) * 100.0 if (np.isfinite(ax0) and ax0 > 0) else float("nan")
        dc_b1 = (1.0 - b1_1 / b1_0) * 100.0 if (np.isfinite(b1_0) and b1_0 > 0) else float("nan")
        print(f"  {form:26s} | uncured->cured Axiom={ax0:.4f}->{ax1:.4f} (DC={dc_ax:5.1f}%, {'OK' if ok_ax else 'FAIL'}) | A1638/1725={b1_0:.4f}->{b1_1:.4f} (DC={dc_b1:5.1f}%) | A813/1725={b2_0:.4f}->{b2_1:.4f}")
    print(f"  Directionality pass (cured < uncured): Axiom={n_correct_ax}/{n_forms} | Baseline A1638/1725={n_correct_b1}/{n_forms}")

    # 6. HELD-OUT Leak Gate: bench/unknowns.npz (92 non-polymers) + NIVA PLA (34)
    u = np.load(BENCH_DIR / "unknowns.npz", allow_pickle=True)
    u_wn = u["wn"].astype(float)
    ho_leak_items = []
    for i in range(u["spectra"].shape[1]):
        wn_i, y_i = _ensure_ascending(u_wn, u["spectra"][:, i].astype(float))
        ho_leak_items.append((f"unknowns:{u['name'][i]}", "OOD", str(u["cls"][i]), wn_i, y_i))
    for rec in niva_pla:
        ho_leak_items.append((f"NIVA:{rec.sample_id}", "pla", "pla", rec.wn, rec.y_abs))
    evaluate_leak_gate("HELD-OUT unknowns.npz (92) + NIVA PLA (34)", ho_leak_items, show_errors=show_errors)


def main() -> None:
    ap = argparse.ArgumentParser(description="spectra-axiom side/gauges real-data benchmark")
    ap.add_argument("--split", choices=["dev", "heldout", "all"], default="dev")
    ap.add_argument("--show-errors", action="store_true")
    ap.add_argument("--prepare-only", action="store_true")
    args = ap.parse_args()

    if args.prepare_only:
        for rel, info in MANIFEST.items():
            if args.split == "all" or info["split"] == args.split:
                p = fetch(rel)
                print(f"OK {rel} ({p.stat().st_size} B)")
        return

    if args.split in ("dev", "all"):
        run_dev(show_errors=args.show_errors)
    if args.split in ("heldout", "all"):
        run_heldout(show_errors=args.show_errors)


if __name__ == "__main__":
    main()
