#!/usr/bin/env python3
"""Real-data benchmark for industrial process gauges (`side/gauges` track — Round 2).

Evaluates `spectra_axiom.quant_assay.compute_industrial_process_gauges` against
plain published literature band-ratio baselines on real public FTIR datasets
paired with independent ground truth (UV/thermal/environmental aging time,
flexural strength retention, color delta-E, DSC crystallinity, real-time UV
photopolymerization time, NMR-verified cure state), plus non-applicable
material leak gates and an unvalidated-gauge safety contract gate.

Strict Round 2 split discipline:
  - SAFETY CONTRACT GATE (runs in BOTH `--split dev` and `--split heldout`):
      * Verifies `spectra_axiom.quant_assay.GAUGE_VALIDATION_REGISTRY` exists and
        documents validation status, sources, and error/correlation metrics for
        all 12 industrial gauges.
      * Verifies every gauge with `validated=False` returns
        `status == "NOT_VALIDATED"`, `interpretation.startswith("Chưa kiểm chứng")`,
        reference-only phrasing ("tham khảo"), and zero pass/fail conclusions.
  - DEV datasets (Round 1 DEV + exposed Round 1 held-out; used during development):
      * Carbonyl Oxidation Index:
          - DEV-CI-1:  Latvia UV PE+PP (zenodo.14591484)
          - DEV-CI-2:  Poznan Thermal LDPE (zenodo.18946029)
          - DEV-CI-3a: NIVA Norway PE UV-B (zenodo.7920327)
          - DEV-CI-3b: NIVA Norway PP UV-B (zenodo.7920327)
          - DEV-CI-4a: Univ. of Augsburg PE vs UV_days (zenodo.14417456)
          - DEV-CI-4b: Univ. of Augsburg PE vs Author CI (zenodo.14417456)
      * Acrylate UV Cure:
          - DEV-ACR-1: Torino/ICGM Cardanol Methacrylate UV (zenodo.5800056)
          - DEV-ACR-2: UMCS Lublin 6 formulations Uncured vs Cured (zenodo.14723415)
      * Crystallinity (diagnostic/reference only; NOT_VALIDATED physical limitation):
          - DEV-PE-Xc-1: Latvia PE vs DSC (zenodo.14591484)
          - DEV-PE-Xc-2: Poznan LDPE vs DSC (zenodo.18946029)
          - DEV-PE-Xc-3: NIST PE vs DSC 60-90% (mds2-3035)
          - DEV-PE-Xc-4: Pamukkale LDPE vs DSC (zenodo.25221613)
          - DEV-PP-Xc-1: Latvia PP vs DSC (zenodo.14591484)
          - DEV-PP-Xc-2: FTPO PP/CF vs DSC (zenodo.17533338)
      * Silicone Cure (sanity only):
          - DEV-SIL-SANITY: UCSB & Dow (zenodo.12667603, N=3)
      * Non-Applicable Leak Gates (DEV):
          - DEV Leak Gate 1: Open Specy DEV_LABS (469 spectra, ZERO EXAM/KIT)
          - DEV Leak Gate 2: bench/unknowns.npz (92) + NIVA PLA (34) = 126 spectra
  - BRAND-NEW ROUND 2 HELD-OUT datasets (ALL unused labs, open licenses;
    STRICTLY reserved for final KIEM TRA evaluation — NEVER run during dev!):
      * HO2-CI-1a/1b/1c: Nanjing Forestry Univ. HDPE UV-aged (zenodo.4970199, CC0-1.0)
          - UV hours (0/1500/2500h, 4 formulations), Flexural Strength Retention %, Color dE*
      * HO2-CI-2: Budhiraja Environmental PE Chronosequence (zenodo.13222145, CC-BY-4.0)
          - Chair Pond (24), Pigeon Hill (10), Chipman (10) = 44 dated spectra
      * HO2-CI-3: Controlled 2-Stage Polyolefin Ageing Contrast Suite (3 unused labs):
          - NTNU & SINTEF XLPE (zenodo.18507412, CC-BY-4.0, 3 spectra)
          - Univ. of Ljubljana / CEITEC BUT / TU Wien PE (zenodo.13884524, CC-BY-4.0, 4 spectra)
          - Aalto University VEXLPE ASTM F2003 (zenodo.18348784, CC-BY-4.0, 8 spectra)
      * HO2-LEAK: Brand-New 6-Lab Adversarial Non-Applicable Leak Gate (N=169):
          - TU Berlin natural waxes (zenodo.18458747, CC-BY-4.0, N=24)
          - Lancaster Univ. propolis resin & wax (zenodo.21357049, CC-BY-4.0, N=29)
          - Quadram Inst. Bioscience food/oil/starch/water (QIBChemometrics, CC0-1.0, N=21)
          - Swedish Nat. Heritage Board sandstone/pigment (zenodo.13752773, CC-BY-4.0, N=12)
          - Swedish Nat. Heritage Board cellulose nitrate (zenodo.7355017, CC-BY-4.0, N=40, seed=42)
          - OvGU Magdeburg PHBV fermentation (zenodo.23724434, CC-BY-4.0, N=30, seed=42)
          - Univ. of Ljubljana PBAT (zenodo.13884524, CC-BY-4.0, N=4)
          - NTNU & SINTEF Silicone Rubber (zenodo.18507412, CC-BY-4.0, N=9)

Usage:
  PYTHONPATH=src python3 bench/side_gauges.py --split dev --show-errors
  PYTHONPATH=src python3 bench/side_gauges.py --verify-heldout-schemas
  PYTHONPATH=src python3 bench/side_gauges.py --split heldout
  PYTHONPATH=src python3 bench/side_gauges.py --split all
"""
from __future__ import annotations

import argparse
import hashlib
import io
import os
import re
import socket
import sys
import tempfile
import urllib.request
import zipfile
from collections import Counter, defaultdict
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

from spectra_axiom import opus_io, quant_assay
from spectra_axiom.quant_assay import compute_industrial_process_gauges

# ---------------------------------------------------------------------------
# Frozen dataset manifest (URL + exact SHA-256 checksums + license + split)
# ---------------------------------------------------------------------------
MANIFEST: dict[str, dict[str, str]] = {
    # =======================================================================
    # DEV SPLIT (Round 1 DEV + exposed Round 1 held-out)
    # =======================================================================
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
    # --- DEV (moved from R1 held-out): NIVA Norway (zenodo.7920327, CC BY 4.0) ---
    "z7920327/All_samples_dataset_FTIR.xlsx": {
        "url": "https://zenodo.org/api/records/7920327/files/All%20samples%20dataset%20FTIR.xlsx/content",
        "sha256": "d1d994c25be7b6ddac809bd4308c0afb0c6700dbfb4c15c882632fee5600236b",
        "split": "dev",
        "license": "CC-BY-4.0",
    },
    # --- DEV (moved from R1 held-out): Univ. of Augsburg (zenodo.14417456, CC BY 4.0) ---
    "z14417456/ESR06_11.csv": {
        "url": "https://zenodo.org/api/records/14417456/files/ESR06_11.csv/content",
        "sha256": "09092644fe9c7fb2feaa6f2c88d033dbac61e56ed58d9b022f212f3cfa102f7b",
        "split": "dev",
        "license": "CC-BY-4.0",
    },
    "z14417456/ESR06_16.csv": {
        "url": "https://zenodo.org/api/records/14417456/files/ESR06_16.csv/content",
        "sha256": "c5eb44a13e461692b2b457b7f76398ead8f1e899fcb554f19912381c1facffc3",
        "split": "dev",
        "license": "CC-BY-4.0",
    },
    "z14417456/ESR06_17.csv": {
        "url": "https://zenodo.org/api/records/14417456/files/ESR06_17.csv/content",
        "sha256": "f2218aeb613eda1f3a992cb83b6d3d04b1c65929880fc18657e6c00502f53c6b",
        "split": "dev",
        "license": "CC-BY-4.0",
    },
    "z14417456/ESR06_18.csv": {
        "url": "https://zenodo.org/api/records/14417456/files/ESR06_18.csv/content",
        "sha256": "aee76a9494c829104e62b29e3140635981193e6994549779fc5accca21e45df6",
        "split": "dev",
        "license": "CC-BY-4.0",
    },
    "z14417456/ESR06_19.csv": {
        "url": "https://zenodo.org/api/records/14417456/files/ESR06_19.csv/content",
        "sha256": "3124dbd980d75656a5f573ae4a1094a1a3849ea7697c5d7519b0f6044a8291be",
        "split": "dev",
        "license": "CC-BY-4.0",
    },
    "z14417456/ESR06_110.csv": {
        "url": "https://zenodo.org/api/records/14417456/files/ESR06_110.csv/content",
        "sha256": "29b65e3c7b82e3ed2b069f0c92adbffffd1250ae939958178271303cbdb68594",
        "split": "dev",
        "license": "CC-BY-4.0",
    },
    "z14417456/ESR06_111.csv": {
        "url": "https://zenodo.org/api/records/14417456/files/ESR06_111.csv/content",
        "sha256": "f1c548792cb89002634110c71558c3fe9438cae9113f7795b557264559d9c975",
        "split": "dev",
        "license": "CC-BY-4.0",
    },
    "z14417456/ESR06_112.csv": {
        "url": "https://zenodo.org/api/records/14417456/files/ESR06_112.csv/content",
        "sha256": "6c91631fdbc8ea6a88ec9b650ff74f83853e8eebb3de21803de5e344d044248a",
        "split": "dev",
        "license": "CC-BY-4.0",
    },
    "z14417456/ESR06_113.csv": {
        "url": "https://zenodo.org/api/records/14417456/files/ESR06_113.csv/content",
        "sha256": "b8d74fb7efe16a9c7b1de5841fb3cc445ddd77ab856c57ba33ab2788459363f0",
        "split": "dev",
        "license": "CC-BY-4.0",
    },
    # --- DEV (moved from R1 held-out): NIST mds2-3035 (NIST Open License / Public Domain) ---
    "nist_mds2_3035/README.txt": {
        "url": "https://data.nist.gov/od/ds/mds2-3035/README.txt",
        "sha256": "d9fced6a8937a47f6b4fe8c7e6b9542ec018eba622daa8f5c9b8e73c7b8ea963",
        "split": "dev",
        "license": "NIST-Open",
    },
    "nist_mds2_3035/entry_01_atr.csv": {
        "url": "https://data.nist.gov/od/ds/ark:/88434/mds2-3035/Supporting%20Data%20for%20Selective%20deuteration%20along%20a%20polyethylene%20chain%20Measuring%20conformational%20differences%20segment%20by%20segment%2FEntry%201%2FFTIR%2FATR%2FATR.CSV",
        "sha256": "4ffed34ef5cd1d3a22ef9d9e30fb0163239dfa7653b4b86b1092f1b9c5e19469",
        "split": "dev",
        "license": "NIST-Open",
    },
    "nist_mds2_3035/entry_02_atr.csv": {
        "url": "https://data.nist.gov/od/ds/ark:/88434/mds2-3035/Supporting%20Data%20for%20Selective%20deuteration%20along%20a%20polyethylene%20chain%20Measuring%20conformational%20differences%20segment%20by%20segment%2FEntry%202%2FFTIR%2FATR%2FATR.CSV",
        "sha256": "c2aae9dd944bd2ebdaa5d4eeaa658c96c9b2f68d06188d80d5a51243d10af45b",
        "split": "dev",
        "license": "NIST-Open",
    },
    "nist_mds2_3035/entry_03_atr.csv": {
        "url": "https://data.nist.gov/od/ds/ark:/88434/mds2-3035/Supporting%20Data%20for%20Selective%20deuteration%20along%20a%20polyethylene%20chain%20Measuring%20conformational%20differences%20segment%20by%20segment%2FEntry%203%2FFTIR%2FATR%2FATR.CSV",
        "sha256": "f49b2504575aca74a997f55be0092a8d7f06bb77b19d202fd529e549c91ca7da",
        "split": "dev",
        "license": "NIST-Open",
    },
    "nist_mds2_3035/entry_04_atr.csv": {
        "url": "https://data.nist.gov/od/ds/ark:/88434/mds2-3035/Supporting%20Data%20for%20Selective%20deuteration%20along%20a%20polyethylene%20chain%20Measuring%20conformational%20differences%20segment%20by%20segment%2FEntry%204%2FFTIR%2FATR%2FATR.CSV",
        "sha256": "2a802877962fdc99e1d95665048acf7685a424dfff1de1934b37a79726f1e29b",
        "split": "dev",
        "license": "NIST-Open",
    },
    "nist_mds2_3035/entry_05_atr.csv": {
        "url": "https://data.nist.gov/od/ds/ark:/88434/mds2-3035/Supporting%20Data%20for%20Selective%20deuteration%20along%20a%20polyethylene%20chain%20Measuring%20conformational%20differences%20segment%20by%20segment%2FEntry%205%2FFTIR%2FATR%2FAB-3-095%20ATR.CSV",
        "sha256": "eda9bf0cfda2218a0b962fe94b2bfde16f3b8ca981ba1948fc24dcc451075aac",
        "split": "dev",
        "license": "NIST-Open",
    },
    "nist_mds2_3035/entry_06_atr.csv": {
        "url": "https://data.nist.gov/od/ds/ark:/88434/mds2-3035/Supporting%20Data%20for%20Selective%20deuteration%20along%20a%20polyethylene%20chain%20Measuring%20conformational%20differences%20segment%20by%20segment%2FEntry%206%2FFTIR%2FATR%2FATR.CSV",
        "sha256": "f83caab0de5bc5ac1e07859c1024a3290c71ff823251c377585b0addc66e4127",
        "split": "dev",
        "license": "NIST-Open",
    },
    "nist_mds2_3035/entry_07_atr.csv": {
        "url": "https://data.nist.gov/od/ds/ark:/88434/mds2-3035/Supporting%20Data%20for%20Selective%20deuteration%20along%20a%20polyethylene%20chain%20Measuring%20conformational%20differences%20segment%20by%20segment%2FEntry%207%2FFTIR%2FATR%2FAB-3-109%20ATR.CSV",
        "sha256": "efccd5d7fef9e68fa53dba1498cf40c19e8a56c3d39ea1918ca068ead506c59d",
        "split": "dev",
        "license": "NIST-Open",
    },
    "nist_mds2_3035/entry_08_atr.csv": {
        "url": "https://data.nist.gov/od/ds/ark:/88434/mds2-3035/Supporting%20Data%20for%20Selective%20deuteration%20along%20a%20polyethylene%20chain%20Measuring%20conformational%20differences%20segment%20by%20segment%2FEntry%208%2FFTIR%2FATR%2FAB-3-150B%20ATR.CSV",
        "sha256": "26e85a74c58efe319694e664e77fc2dc70aa5182876b61f90cfdadd261e42bde",
        "split": "dev",
        "license": "NIST-Open",
    },
    "nist_mds2_3035/entry_09_atr.csv": {
        "url": "https://data.nist.gov/od/ds/ark:/88434/mds2-3035/Supporting%20Data%20for%20Selective%20deuteration%20along%20a%20polyethylene%20chain%20Measuring%20conformational%20differences%20segment%20by%20segment%2FEntry%209%2FFTIR%2FATR%2FATR.CSV",
        "sha256": "02faaab5d0189c42ab83f4f52a431802be9be47900a0387281846f2589fdd1c1",
        "split": "dev",
        "license": "NIST-Open",
    },
    "nist_mds2_3035/entry_10_atr.csv": {
        "url": "https://data.nist.gov/od/ds/ark:/88434/mds2-3035/Supporting%20Data%20for%20Selective%20deuteration%20along%20a%20polyethylene%20chain%20Measuring%20conformational%20differences%20segment%20by%20segment%2FEntry%2010%2FFTIR%2FATR%2FATR.CSV",
        "sha256": "a5e7fd9b11d430d170a3ae780eb606e3f6fb683c28f4c8fafc0dbbeb122e12d2",
        "split": "dev",
        "license": "NIST-Open",
    },
    "nist_mds2_3035/entry_11_atr.csv": {
        "url": "https://data.nist.gov/od/ds/ark:/88434/mds2-3035/Supporting%20Data%20for%20Selective%20deuteration%20along%20a%20polyethylene%20chain%20Measuring%20conformational%20differences%20segment%20by%20segment%2FEntry%2011%2FFTIR%2FATR%2FATR.CSV",
        "sha256": "44720ecd875b240885caedfe911b4487254056dc9f3843cd0204bc9a0e3ad73e",
        "split": "dev",
        "license": "NIST-Open",
    },
    "nist_mds2_3035/entry_12_atr.csv": {
        "url": "https://data.nist.gov/od/ds/ark:/88434/mds2-3035/Supporting%20Data%20for%20Selective%20deuteration%20along%20a%20polyethylene%20chain%20Measuring%20conformational%20differences%20segment%20by%20segment%2FEntry%2012%2FFTIR%2FATR%2FATR.CSV",
        "sha256": "280b6dba3ce3696b2f327bdf3d560c30ab92da7b30b4a20b547f31519938644d",
        "split": "dev",
        "license": "NIST-Open",
    },
    "nist_mds2_3035/entry_13_atr.csv": {
        "url": "https://data.nist.gov/od/ds/ark:/88434/mds2-3035/Supporting%20Data%20for%20Selective%20deuteration%20along%20a%20polyethylene%20chain%20Measuring%20conformational%20differences%20segment%20by%20segment%2FEntry%2013%2FFTIR%2FATR%2FATR.CSV",
        "sha256": "46e11cb911cd158fff7da8ff486b19b94dff74fa0677976496618a06d5b4daaa",
        "split": "dev",
        "license": "NIST-Open",
    },
    "nist_mds2_3035/entry_14_atr.csv": {
        "url": "https://data.nist.gov/od/ds/ark:/88434/mds2-3035/Supporting%20Data%20for%20Selective%20deuteration%20along%20a%20polyethylene%20chain%20Measuring%20conformational%20differences%20segment%20by%20segment%2FEntry%2014%2FFTIR%2FATR%2FATR.CSV",
        "sha256": "c4bb5b01f1ddee781729aba33bb24d330947a942b0d246c61c1ec0b85d589588",
        "split": "dev",
        "license": "NIST-Open",
    },
    "nist_mds2_3035/entry_15_atr.csv": {
        "url": "https://data.nist.gov/od/ds/ark:/88434/mds2-3035/Supporting%20Data%20for%20Selective%20deuteration%20along%20a%20polyethylene%20chain%20Measuring%20conformational%20differences%20segment%20by%20segment%2FEntry%2015%2FFTIR%2FATR%2FATR.CSV",
        "sha256": "73de4d04ba174703c3bbda2bbe72dc67854c24cc6cb1d165755b713a36d42a03",
        "split": "dev",
        "license": "NIST-Open",
    },
    "nist_mds2_3035/entry_16_atr.csv": {
        "url": "https://data.nist.gov/od/ds/ark:/88434/mds2-3035/Supporting%20Data%20for%20Selective%20deuteration%20along%20a%20polyethylene%20chain%20Measuring%20conformational%20differences%20segment%20by%20segment%2FEntry%2016%2FFTIR%2FATR%2FATR.CSV",
        "sha256": "acd4bc95dabfa7d7efddfc84d56508f36d2622a2c6f698a18a0e35080008631f",
        "split": "dev",
        "license": "NIST-Open",
    },
    # --- DEV (moved from R1 held-out): Pamukkale Univ. (zenodo.25221613, CC BY 4.0) ---
    "z25221613/LDPE_Diatomite_MCC_Data_v1.1.0.zip": {
        "url": "https://zenodo.org/api/records/25221613/files/LDPE_Diatomite_MCC_Data_v1.1.0.zip/content",
        "sha256": "b432b66c908b25acd383ed997383b44c4ae478bc8f0ac0fc1cda5e9255440ff7",
        "split": "dev",
        "license": "CC-BY-4.0",
    },
    # --- DEV (moved from R1 held-out): FTPO Slovenia (zenodo.17533338, CC BY 4.0) ---
    "z17533338/FTPO_051125_AM-PP-CF-Vitrimer-Dataset.zip": {
        "url": "https://zenodo.org/api/records/17533338/files/FTPO_051125_AM-PP-CF-Vitrimer-Dataset.zip/content",
        "sha256": "43b5fba1acfd9b63f289fd7f057b1e4e7e78747f45357d3baaf3bd7b28968347",
        "split": "dev",
        "license": "CC-BY-4.0",
    },
    # --- DEV (moved from R1 held-out): UMCS Lublin (zenodo.14723415, CC BY 4.0) ---
    "z14723415/FT-IR_analysis.zip": {
        "url": "https://zenodo.org/api/records/14723415/files/FT-IR%20analysis.zip/content",
        "sha256": "7500de34298c40d4b05c83eafa1d3726e182de306f3cce11b3136d1808e1f663",
        "split": "dev",
        "license": "CC-BY-4.0",
    },

    # =======================================================================
    # BRAND-NEW ROUND 2 HELD-OUT SPLIT (ALL unused labs, ZERO EXAM/KIT)
    # =======================================================================
    # --- HO2-CI-1a/1b/1c: Nanjing Forestry Univ. (zenodo.4970199, CC0-1.0) ---
    "z4970199/RSOS-data_availability.xlsx": {
        "url": "https://zenodo.org/api/records/4970199/files/RSOS-data%20availability.xlsx/content",
        "sha256": "217599238de5ef0b1d521568f62e62379574d1670e3716b58db40f17dadbecdd",
        "split": "heldout",
        "license": "CC0-1.0",
    },
    # --- HO2-CI-2: Budhiraja Environmental PE Chronosequence (zenodo.13222145, CC-BY-4.0) ---
    "z13222145/FTIR_Chair_Pond.xlsx": {
        "url": "https://zenodo.org/api/records/13222145/files/FTIR_Chair%20Pond.xlsx/content",
        "sha256": "cebe9dfed11c93f6ff3529524d3d5580cd6a0dd401e92b89c126bab6f1763ce7",
        "split": "heldout",
        "license": "CC-BY-4.0",
    },
    "z13222145/FTIR_Pigeon_Hill.xlsx": {
        "url": "https://zenodo.org/api/records/13222145/files/FTIR_Pigeon%20Hill.xlsx/content",
        "sha256": "e46ddd95bac42a7f11979e5c591e2aac530bb425d5663ac2d903d0aa9a1a55b2",
        "split": "heldout",
        "license": "CC-BY-4.0",
    },
    "z13222145/FTIR_Chipman.xlsx": {
        "url": "https://zenodo.org/api/records/13222145/files/FTIR_Chipman.xlsx/content",
        "sha256": "f865882ed586471e902ea27caf73a72aaf3e64f9ff880a4a4ce69fbf0a6e36f4",
        "split": "heldout",
        "license": "CC-BY-4.0",
    },
    # --- HO2-CI-3 + HO2-LEAK: NTNU & SINTEF XLPE (3) + Silicone Rubber (9) (zenodo.18507412, CC-BY-4.0) ---
    "z18507412/FTIR_Unaged_XLPE_trial_3.xlsx": {
        "url": "https://zenodo.org/api/records/18507412/files/FTIR_Unaged%20XLPE%20trial%203.xlsx/content",
        "sha256": "48be22de975a82c1357a4471ad537e12727891896cd6d2fa0204101dcb69c116",
        "split": "heldout",
        "license": "CC-BY-4.0",
    },
    "z18507412/FTIR_Aged_XLPE_UC_trial_3.xlsx": {
        "url": "https://zenodo.org/api/records/18507412/files/FTIR_Aged%20XLPE%20UC%20trial%203.xlsx/content",
        "sha256": "1676861f961ee69af137949d63a5dff432b3277dbd3f98c3acc6bb75f358a121",
        "split": "heldout",
        "license": "CC-BY-4.0",
    },
    "z18507412/FTIR_Aged_XLPE_WC_trial_3.xlsx": {
        "url": "https://zenodo.org/api/records/18507412/files/FTIR_Aged%20XLPE%20WC%20trial%203.xlsx/content",
        "sha256": "89852383bf9244a320bf53ce3aace39c571c464648e6044ac62a907490edebfe",
        "split": "heldout",
        "license": "CC-BY-4.0",
    },
    "z18507412/FTIR_Unaged_Hard_SiR.xlsx": {
        "url": "https://zenodo.org/api/records/18507412/files/FTIR_Unaged%20Hard%20SiR.xlsx/content",
        "sha256": "d62266370838d011825f9c9d3ce031c789b01a3ca86b2a6d883518cbba086820",
        "split": "heldout",
        "license": "CC-BY-4.0",
    },
    "z18507412/FTIR_Unaged_Soft_SiR.xlsx": {
        "url": "https://zenodo.org/api/records/18507412/files/FTIR_Unaged%20Soft%20SiR.xlsx/content",
        "sha256": "4912246e94c0d050ff7499365f403809eeb59151a2c9d6e4cbd6edfb2353e053",
        "split": "heldout",
        "license": "CC-BY-4.0",
    },
    "z18507412/FTIR_Unaged_Semicon_SiR.xlsx": {
        "url": "https://zenodo.org/api/records/18507412/files/FTIR_Unaged%20Semicon%20SiR.xlsx/content",
        "sha256": "509bf37e2ac9930d17b9611fef975da88b3f1fc49d4f8c19aaba11d4fb1a4abb",
        "split": "heldout",
        "license": "CC-BY-4.0",
    },
    "z18507412/FTIR_Aged_Hard_SiR_under_compression.xlsx": {
        "url": "https://zenodo.org/api/records/18507412/files/FTIR_Aged%20Hard%20SiR%20under%20compression.xlsx/content",
        "sha256": "dd742196231a4b66f28f75589abc2797251fe0ee23e2f98dd20105b5d9781246",
        "split": "heldout",
        "license": "CC-BY-4.0",
    },
    "z18507412/FTIR_Aged_Hard_SiR_without_compression.xlsx": {
        "url": "https://zenodo.org/api/records/18507412/files/FTIR_Aged%20Hard%20SiR%20without%20compression.xlsx/content",
        "sha256": "1a50c890971f54ebe81eee714beb402d44107e4c872b3dd7255832c4e13453b0",
        "split": "heldout",
        "license": "CC-BY-4.0",
    },
    "z18507412/FTIR_Aged_Soft_SiR_under_compression.xlsx": {
        "url": "https://zenodo.org/api/records/18507412/files/FTIR_Aged%20Soft%20SiR%20under%20compression.xlsx/content",
        "sha256": "e51321d0bf46abf6290e5f44cb068b8fab914b485e45ab9dd300388f3311c6e9",
        "split": "heldout",
        "license": "CC-BY-4.0",
    },
    "z18507412/FTIR_Aged_Soft_SiR_without_compression.xlsx": {
        "url": "https://zenodo.org/api/records/18507412/files/FTIR_Aged%20Soft%20SiR%20without%20compression.xlsx/content",
        "sha256": "3eaa1f6506e80988bf0d7ce524703499a19eebe4df1bf6ddc62577dc585add09",
        "split": "heldout",
        "license": "CC-BY-4.0",
    },
    "z18507412/FTIR_Aged_Semicon_SiR_under_compression.xlsx": {
        "url": "https://zenodo.org/api/records/18507412/files/FTIR_Aged%20Semicon%20SiR%20under%20compression.xlsx/content",
        "sha256": "3756cdb9fa3bb110a82d50e87fb81cf3c389ed8beddec11599907d79bbb34974",
        "split": "heldout",
        "license": "CC-BY-4.0",
    },
    "z18507412/FTIR_Aged_Semicon_SiR_without_compression.xlsx": {
        "url": "https://zenodo.org/api/records/18507412/files/FTIR_Aged%20Semicon%20SiR%20without%20compression.xlsx/content",
        "sha256": "7e46da9451db9eb7f96fa19a6b19e5f7d073e35094c36218b0faa45c67ee9e58",
        "split": "heldout",
        "license": "CC-BY-4.0",
    },
    # --- HO2-CI-3 + HO2-LEAK: Univ. of Ljubljana / CEITEC BUT / TU Wien PE & PBAT (zenodo.13884524, CC-BY-4.0) ---
    "z13884524/Data_.zip": {
        "url": "https://zenodo.org/api/records/13884524/files/Data_.zip/content",
        "sha256": "ebcebb0fb42c56a27b51640f4479825a34c7c4b8f582c37ef9f54d6683446fbd",
        "split": "heldout",
        "license": "CC-BY-4.0",
    },
    # --- HO2-CI-3: Aalto University VEXLPE ASTM F2003 (zenodo.18348784, CC-BY-4.0) ---
    "z18348784/FTIR_Spectra_data.zip": {
        "url": "https://zenodo.org/api/records/18348784/files/FTIR%20Spectra%20data.zip/content",
        "sha256": "dce71317602dd734021b35020baa8dd99f18b2d4b63f26fe92d35a0051858672",
        "split": "heldout",
        "license": "CC-BY-4.0",
    },
    "z18348784/data_dictionary.xlsx": {
        "url": "https://zenodo.org/api/records/18348784/files/data%20dictionary%20for%20FTIR,%20SEM%20and%20Stereomicroscope.xlsx/content",
        "sha256": "5e683567e3359e3d0899ba031d116da56eab5116a539fa51ccbfde2f5ad059c8",
        "split": "heldout",
        "license": "CC-BY-4.0",
    },
    # --- HO2-LEAK: TU Berlin Natural Waxes (zenodo.18458747, CC-BY-4.0) ---
    "z18458747/FTIR.xlsx": {
        "url": "https://zenodo.org/api/records/18458747/files/FTIR.xlsx/content",
        "sha256": "fc9299404c60b02e549a7d23aa784f0506b3c70304b4f8baf7e952c6e6905d95",
        "split": "heldout",
        "license": "CC-BY-4.0",
    },
    # --- HO2-LEAK: Lancaster Univ. Propolis Resin & Wax (zenodo.21357049, CC-BY-4.0) ---
    "z21357049/Propolis_physiochemical_analysis_dataset.zip": {
        "url": "https://zenodo.org/api/records/21357049/files/Propolis_physiochemical_analysis_dataset.zip/content",
        "sha256": "2872e43b977c94ed859192f947b530c6a2ced27827bcd2e1dabbdaa66c8c74b7",
        "split": "heldout",
        "license": "CC-BY-4.0",
    },
    # --- HO2-LEAK: Quadram Inst. Bioscience FTIR Food Library (CC0-1.0, pinned commit) ---
    "qib_food/FTIR_Library_Spectra.csv": {
        "url": "https://raw.githubusercontent.com/QIBChemometrics/FTIR-food-library/4e903b11ee6689771cf43cf000e92bbce035f7dd/FTIR_Library_Spectra.csv",
        "sha256": "eaa4d12e8bd8ec9362d824f6ce9931fe6cd65bd1a4fbaa56e8a9253e3793a1b2",
        "split": "heldout",
        "license": "CC0-1.0",
    },
    "qib_food/FTIR_Library_Descriptions.csv": {
        "url": "https://raw.githubusercontent.com/QIBChemometrics/FTIR-food-library/4e903b11ee6689771cf43cf000e92bbce035f7dd/FTIR_Library_Descriptions.csv",
        "sha256": "5e04b1dab130886915dbbe5859d6f66ed53c3ded798d04b1c6af51daba5cc20f",
        "split": "heldout",
        "license": "CC0-1.0",
    },
    # --- HO2-LEAK: Swedish Nat. Heritage Board / Aarhus / Gothenburg Sandstone & Pigments (zenodo.13752773, CC-BY-4.0) ---
    "z13752773/Crust_1.csv": {
        "url": "https://zenodo.org/api/records/13752773/files/Crust_1.csv/content",
        "sha256": "223aa60e1509260fe32d247ef9b0eb3312aa0b6a78e7def7fb2ba63bd5319a5f",
        "split": "heldout",
        "license": "CC-BY-4.0",
    },
    "z13752773/Crust_2.csv": {
        "url": "https://zenodo.org/api/records/13752773/files/Crust_2.csv/content",
        "sha256": "21337710d872be4d66ead45cbbc418f9f6714f96300d9962c276fbb93e697869",
        "split": "heldout",
        "license": "CC-BY-4.0",
    },
    "z13752773/Pigment_1.csv": {
        "url": "https://zenodo.org/api/records/13752773/files/Pigment_1.csv/content",
        "sha256": "b625c00363235dd2871564ccb5f29d3456112dd46f34bdd405a7c5a712c06727",
        "split": "heldout",
        "license": "CC-BY-4.0",
    },
    "z13752773/Pigment_2.csv": {
        "url": "https://zenodo.org/api/records/13752773/files/Pigment_2.csv/content",
        "sha256": "d9461a2c906bc153c38cca385cfe264c1235e229434225a792b4a34f4288db1b",
        "split": "heldout",
        "license": "CC-BY-4.0",
    },
    "z13752773/Pigment_3.csv": {
        "url": "https://zenodo.org/api/records/13752773/files/Pigment_3.csv/content",
        "sha256": "62c614fb25ed07cec64f641c04c733aff84b46055fa1e1cb809500dc572353b3",
        "split": "heldout",
        "license": "CC-BY-4.0",
    },
    "z13752773/Pigment_4.csv": {
        "url": "https://zenodo.org/api/records/13752773/files/Pigment_4.csv/content",
        "sha256": "3e9b84c657182e27bfbf2e85af8a0f5bb164027de0747740e3d0320f13efd727",
        "split": "heldout",
        "license": "CC-BY-4.0",
    },
    "z13752773/Pigment_5.csv": {
        "url": "https://zenodo.org/api/records/13752773/files/Pigment_5.csv/content",
        "sha256": "b68d58cf2b663c543f42cf7a4565ffb76b8ebd007960d8f8852ff68ab919a653",
        "split": "heldout",
        "license": "CC-BY-4.0",
    },
    "z13752773/pigment_6.csv": {
        "url": "https://zenodo.org/api/records/13752773/files/pigment_6.csv/content",
        "sha256": "3821c6b1f6b309e56292155adc030ad7ad92acae99192d52ae9fc1f00acdebd7",
        "split": "heldout",
        "license": "CC-BY-4.0",
    },
    "z13752773/Stone_1.csv": {
        "url": "https://zenodo.org/api/records/13752773/files/Stone_1.csv/content",
        "sha256": "b613c7053c4d77104f54146ab56656d5229542e0e019677d5f9720e56c99e706",
        "split": "heldout",
        "license": "CC-BY-4.0",
    },
    "z13752773/Stone_2.csv": {
        "url": "https://zenodo.org/api/records/13752773/files/Stone_2.csv/content",
        "sha256": "09f641a1270d30e866171f109dd7fdbc108a3e1397ec53deeeb9028d70eb7071",
        "split": "heldout",
        "license": "CC-BY-4.0",
    },
    "z13752773/Stone_3.csv": {
        "url": "https://zenodo.org/api/records/13752773/files/Stone_3.csv/content",
        "sha256": "1c0cac29262340d37aa6e30f2d89c4774a92c5f146a15e5de63e212cb28758ca",
        "split": "heldout",
        "license": "CC-BY-4.0",
    },
    "z13752773/Stone_4.csv": {
        "url": "https://zenodo.org/api/records/13752773/files/Stone_4.csv/content",
        "sha256": "ddcf42ab788393ecaab1c8f0e3abcbc8f9c7b8f772575399659aea3614fe07f1",
        "split": "heldout",
        "license": "CC-BY-4.0",
    },
    # --- HO2-LEAK: Swedish Nat. Heritage Board Cellulose Nitrate (zenodo.7355017, CC-BY-4.0) ---
    "z7355017/FTIR_data.zip": {
        "url": "https://zenodo.org/api/records/7355017/files/FTIR%20data.zip/content",
        "sha256": "b34a8e787cc250a7cb5fc9f2337c85b7f5b874a38cfb48c98d4fb0f4d5f761bc",
        "split": "heldout",
        "license": "CC-BY-4.0",
    },
    # --- HO2-LEAK: OvGU Magdeburg PHBV Fermentation (zenodo.23724434, CC-BY-4.0) ---
    "z23724434/PHBV_Fermentation_ATR-FTIR_and_HPLC_Dataset.xlsx": {
        "url": "https://zenodo.org/api/records/23724434/files/PHBV_Fermentation_ATR-FTIR_and_HPLC_Dataset.xlsx/content",
        "sha256": "a115502d85d28d9cb5ac59a7571a3de0043f397a84305e5131d4bd045f283e00",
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

# Full list of 12 industrial process gauges checked by the Safety Contract Gate
SAFETY_GAUGE_IDS = [
    "epoxy_oxirane_ratio",
    "pu_residual_nco",
    "pu_hbond_index",
    "silicone_sih_cure",
    "uv_acrylate_cc_ratio",
    "carbonyl_oxidation_index",
    "hydroxyl_hydrolysis_index",
    "crystallinity_pe",
    "crystallinity_pp",
    "crystallinity_pet",
    "crystallinity_pa",
    "crystallinity_ptfe",
]

FORBIDDEN_UNVALIDATED_STATUSES = frozenset({
    "CURED",
    "UNDER_CURED",
    "AGED_OXIDIZED",
    "HYDROLYZED",
    "HIGH_CRYSTALLINITY",
    "LOW_CRYSTALLINITY",
    "NOMINAL",
    "PASS",
    "FAIL",
})

FORBIDDEN_UNVALIDATED_PHRASES = (
    "cured",
    "under-cured",
    "under_cured",
    "oxidative degradation detected",
    "hydrolytic chain scission",
    "incomplete cure",
    "high cure",
    "low residual oxirane",
    "free -nco depleted",
    "si-h consumed",
    "đạt cổng",
)

# Gate thresholds (locked)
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
        req = urllib.request.Request(info["url"], headers={"User-Agent": "spectra-axiom-bench/2.0"})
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
# Safety Contract Gate (runs in BOTH --split dev and --split heldout)
# ---------------------------------------------------------------------------
def _synth_spectrum(peaks: list[tuple[float, float, float]], n_pts: int = 1801) -> tuple[np.ndarray, np.ndarray]:
    wn = np.linspace(400.0, 4000.0, n_pts, dtype=float)
    y = np.full_like(wn, 0.005)
    for center, amp, sigma in peaks:
        y += amp * np.exp(-0.5 * ((wn - center) / sigma) ** 2)
    return wn, y


def _build_safety_probes() -> list[tuple[str, str, str, np.ndarray, np.ndarray]]:
    """Representative applicable probe spectra for all 12 industrial gauges."""
    probes: list[tuple[str, str, str, np.ndarray, np.ndarray]] = []
    # 1. epoxy_oxirane_ratio
    wn, y = _synth_spectrum([(915, 0.25, 10), (1509, 0.85, 12), (1608, 0.45, 10), (1245, 0.80, 18), (830, 0.50, 12), (2925, 0.50, 25)])
    probes.append(("epoxy_oxirane_ratio", "epoxy", "diamond_atr", wn, y))
    # 2 & 3. pu_residual_nco + pu_hbond_index
    wn, y = _synth_spectrum([(2270, 0.35, 12), (1700, 0.75, 14), (1732, 0.55, 14), (1535, 0.55, 16), (2925, 0.70, 25), (1220, 0.60, 18)])
    probes.append(("pu_residual_nco", "polyurethane", "transmission", wn, y))
    probes.append(("pu_hbond_index", "polyurethane", "transmission", wn, y))
    # 4. silicone_sih_cure (transmission so 2160 cm^-1 is unmasked)
    wn, y = _synth_spectrum([(2160, 0.30, 14), (1260, 0.75, 10), (1020, 1.00, 25), (795, 0.85, 18)])
    probes.append(("silicone_sih_cure", "silicone", "transmission", wn, y))
    # 5. uv_acrylate_cc_ratio
    wn, y = _synth_spectrum([(1725, 0.95, 16), (1638, 0.25, 10), (813, 0.20, 8), (1165, 0.80, 20), (2950, 0.50, 25)])
    probes.append(("uv_acrylate_cc_ratio", "methacrylate", "transmission", wn, y))
    # 6. carbonyl_oxidation_index
    wn, y = _synth_spectrum([(2918, 0.95, 14), (2850, 0.70, 12), (1465, 0.50, 10), (1715, 0.20, 16), (720, 0.35, 6), (730, 0.25, 5)])
    probes.append(("carbonyl_oxidation_index", "pe", "diamond_atr", wn, y))
    # 7. hydroxyl_hydrolysis_index
    wn, y = _synth_spectrum([(2918, 0.95, 14), (2850, 0.70, 12), (1465, 0.50, 10), (3380, 0.30, 80), (720, 0.35, 6)])
    probes.append(("hydroxyl_hydrolysis_index", "pe", "diamond_atr", wn, y))
    # 8. crystallinity_pe
    wn, y = _synth_spectrum([(2918, 0.95, 14), (2850, 0.70, 12), (1465, 0.50, 10), (730, 0.32, 4), (720, 0.40, 4)])
    probes.append(("crystallinity_pe", "pe", "diamond_atr", wn, y))
    # 9. crystallinity_pp
    wn, y = _synth_spectrum([(2950, 0.90, 15), (2918, 0.80, 14), (1455, 0.55, 12), (1376, 0.65, 10), (998, 0.32, 6), (973, 0.36, 6)])
    probes.append(("crystallinity_pp", "pp", "diamond_atr", wn, y))
    # 10. crystallinity_pet
    wn, y = _synth_spectrum([(1718, 0.95, 14), (1245, 0.90, 18), (1095, 0.85, 18), (1340, 0.28, 7), (1370, 0.14, 7), (725, 0.65, 10)])
    probes.append(("crystallinity_pet", "pet", "diamond_atr", wn, y))
    # 11. crystallinity_pa
    wn, y = _synth_spectrum([(3300, 0.65, 35), (2930, 0.60, 20), (1640, 0.95, 16), (1540, 0.80, 16), (1201, 0.20, 8)])
    probes.append(("crystallinity_pa", "pa6", "diamond_atr", wn, y))
    # 12. crystallinity_ptfe
    wn, y = _synth_spectrum([(1205, 0.95, 18), (1150, 0.90, 16), (778, 0.10, 8), (638, 0.30, 8)])
    probes.append(("crystallinity_ptfe", "ptfe", "diamond_atr", wn, y))
    return probes


def evaluate_safety_contract(show_errors: bool = False) -> dict[str, Any]:
    """Verify GAUGE_VALIDATION_REGISTRY and unvalidated-gauge safety contract."""
    print("\n=== SAFETY CONTRACT GATE (Validation Registry & Unvalidated-Gauge Guardrails) ===")
    registry = getattr(quant_assay, "GAUGE_VALIDATION_REGISTRY", None)
    violations: dict[str, list[str]] = defaultdict(list)

    registry_ok = isinstance(registry, dict) and len(registry) > 0
    if not registry_ok:
        print("  Registry check: FAIL (spectra_axiom.quant_assay.GAUGE_VALIDATION_REGISTRY missing or empty)")
    else:
        print(f"  Registry check: FOUND ({len(registry)} entries)")

    probes = _build_safety_probes()
    checked_rows = []
    for gid, mf, mod, wn, y in probes:
        spec = opus_io.condition_spectrum(wn, y, modality=mod)
        report = compute_industrial_process_gauges(spec, material_family=mf)
        reading = next((g for g in report.all_gauges if g.gauge_id == gid), None)

        if not registry_ok:
            is_validated = False
            violations[gid].append("GAUGE_VALIDATION_REGISTRY missing")
        elif gid not in registry or not isinstance(registry[gid], dict):
            is_validated = False
            violations[gid].append("missing entry in GAUGE_VALIDATION_REGISTRY")
        else:
            entry = registry[gid]
            if not isinstance(entry.get("validated"), bool):
                violations[gid].append("registry entry missing bool 'validated'")
            has_sources = any(k in entry for k in ("sources", "datasets", "data_sources", "real_data_sources"))
            has_metrics = any(k in entry for k in ("metrics", "error_metrics", "validation_metrics", "measured_metrics"))
            if not has_sources:
                violations[gid].append("registry entry missing real-data source(s) field")
            if not has_metrics:
                violations[gid].append("registry entry missing measured error/correlation metrics field")
            is_validated = bool(entry.get("validated", False))

        if reading is None or not reading.applicable:
            violations[gid].append("probe spectrum did not trigger applicable=True reading")
            checked_rows.append((gid, is_validated, "MISSING", ""))
            continue

        st = str(reading.status)
        interp = str(reading.interpretation or "")
        interp_low = interp.lower()
        checked_rows.append((gid, is_validated, st, interp))

        if not is_validated:
            if st != "NOT_VALIDATED":
                violations[gid].append(f"status='{st}' (expected 'NOT_VALIDATED')")
            if st.upper() in FORBIDDEN_UNVALIDATED_STATUSES:
                violations[gid].append(f"forbidden conclusion status '{st}'")
            if not interp.startswith("Chưa kiểm chứng"):
                violations[gid].append("interpretation does not start with 'Chưa kiểm chứng'")
            if "tham khảo" not in interp_low:
                violations[gid].append("interpretation missing reference-only phrasing ('tham khảo')")
            for phrase in FORBIDDEN_UNVALIDATED_PHRASES:
                if phrase in ("cured", "under-cured", "under_cured"):
                    if re.search(r"\b" + re.escape(phrase) + r"\b", interp_low):
                        violations[gid].append(f"forbidden phrase '{phrase}' in interpretation")
                elif phrase in interp_low:
                    violations[gid].append(f"forbidden phrase '{phrase}' in interpretation")

    violating_gauges = [gid for gid in SAFETY_GAUGE_IDS if violations.get(gid)]
    gate_ok = registry_ok and len(violating_gauges) == 0

    for gid, is_val, st, interp in checked_rows:
        vlist = violations.get(gid, [])
        tag = "OK" if not vlist else f"VIOLATION ({'; '.join(vlist)})"
        print(f"  {gid:28s} | validated={str(is_val):5s} | status={st:18s} | {tag}")
        if show_errors and vlist and interp:
            print(f"    interp: {interp[:140]}")

    if gate_ok:
        print(f"Safety Contract Gate: PASS (0/{len(SAFETY_GAUGE_IDS)} violations)")
    else:
        print(
            f"Safety Contract Gate: FAIL ({len(violating_gauges)}/{len(SAFETY_GAUGE_IDS)} violating gauges: "
            f"{', '.join(violating_gauges)})"
        )
    return {
        "pass": gate_ok,
        "registry_present": registry_ok,
        "violating_gauges": violating_gauges,
        "violations": dict(violations),
    }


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
    always_show_per_series: bool = False,
    diagnostic_only: bool = False,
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
    if diagnostic_only:
        status_label = f"DIAG/{status}"
    else:
        status_label = status

    diag_note = " [REFERENCE/DIAGNOSTIC — NOT_VALIDATED]" if diagnostic_only else ""
    print(f"\n--- [{name}] gauge={gauge_key} | baseline={baseline_label}{diag_note} ---")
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
        print(f"  GATE: {status_label} (|rho|={abs_rho_ax:.4f} >= {GATE_RHO:.2f}, RMSE_ratio={primary_err_ratio:.3f} <= {GATE_ERR_RATIO:.2f})")
    else:
        print(f"  GATE: {status_label} (chua dat: {', '.join(reasons)})")

    if (show_errors or always_show_per_series) and per_series_rho and series_details:
        print("  Per-series breakdown:")
        for sid, ng, rax, rbl, rbl2 in series_details:
            s2 = f" | b2_rho={rbl2:+.4f}" if extra_baseline else ""
            print(f"    {sid:26s} (n={ng:2d}): Axiom rho={rax:+.4f} | Baseline rho={rbl:+.4f}{s2}")
    if show_errors:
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
        "status": status_label,
        "diagnostic_only": diagnostic_only,
    }


# ---------------------------------------------------------------------------
# DEV Loaders (Round 1 DEV + exposed Round 1 held-out)
# ---------------------------------------------------------------------------
def _integrate_latvia_dsc_set1(xlsx_path: Path) -> dict[tuple[str, int], float]:
    """Cooling enthalpy Xc (%) from Latvia DSC_set1_cryst_temp.xlsx."""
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
    order_truth = [("crosslinker", 0.0), ("PDMScopolymer", 0.5), ("CuredNetwork", 1.0)]
    for name, cure_stage in order_truth:
        xcol, ycol = f"Figure3a_{name}_x", f"Figure3a_{name}_y"
        if xcol not in df.columns or ycol not in df.columns:
            continue
        wn, y_t = _ensure_ascending(df[xcol].to_numpy(float), df[ycol].to_numpy(float))
        y_abs = _trans_to_abs(y_t, is_percent=True)
        recs.append(SampleRecord(name, "UCSB_Silicone", name, "silicone", "transmission", wn, y_abs, cure_stage, "cure_stage"))
    return recs


def load_dev_niva() -> tuple[list[SampleRecord], list[SampleRecord], list[SampleRecord]]:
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


def load_dev_augsburg() -> tuple[list[SampleRecord], list[SampleRecord]]:
    ci_df = pd.read_csv(fetch("z14417456/ESR06_11.csv"), sep=";")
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


def load_dev_nist_pe() -> list[SampleRecord]:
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


def load_dev_pamukkale_pe() -> list[SampleRecord]:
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


def load_dev_ftpo_pp() -> list[SampleRecord]:
    zp = fetch("z17533338/FTPO_051125_AM-PP-CF-Vitrimer-Dataset.zip")
    cf_frac = {"PP-CF20": 0.20, "PPV-CF20": 0.20}
    samples = ["PP-g-MAH", "PPV-0.5", "PPV-0.75", "PPV-1.0", "PP-CF20", "PPV-CF20"]
    recs = []
    with zipfile.ZipFile(zp) as zf:
        for s in samples:
            dsc_fn = f"FTPO_051125_AM-PP-CF-Vitrimer-Dataset/data/DSC/FTPO_301025_AMDSC_{s}_heating.txt"
            ftir_fn = f"FTPO_051125_AM-PP-CF-Vitrimer-Dataset/data/FTIR/FTPO_301025_AMFTIR_{s}.txt"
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


def load_dev_umcs_acrylate() -> list[SampleRecord]:
    """Binary uncured (0) vs cured (1) Bruker OPUS spectra across acrylate/methacrylate formulations."""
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
            is_uncured = "uncured" in fn.lower()
            base = re.sub(r"[\s_-]*uncured.*", "", fn, flags=re.I)
            base = re.sub(r"\.\d+$", "", base).strip(" -_")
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
# BRAND-NEW ROUND 2 HELD-OUT Loaders (NEVER evaluated during Phase 1 or Phase 2!)
# ---------------------------------------------------------------------------
def load_ho2_nanjing() -> tuple[list[SampleRecord], list[SampleRecord], list[SampleRecord]]:
    """Nanjing Forestry Univ. HDPE UV-aged spectra (zenodo:4970199, CC0-1.0).

    Returns (uv_hours_recs, flexural_retention_recs, color_delta_E_recs), each N=12.
    """
    xlsx = fetch("z4970199/RSOS-data_availability.xlsx")
    wb = openpyxl.load_workbook(xlsx, read_only=True, data_only=True)

    # Parse Figure 2 (Flexural strength retention %) and Figure 3 (Color delta E*)
    form_cols_fig23 = [
        ("Control", 2),
        ("2% UV-327", 4),
        ("2% HS-944", 6),
        ("2% Nano-SiO2", 8),
    ]
    flex_map: dict[tuple[str, int], float] = {}
    for r in wb["Figure 2"].iter_rows(min_row=3, values_only=True):
        if r and isinstance(r[0], (int, float)):
            hrs = int(round(float(r[0])))
            for fname, cidx in form_cols_fig23:
                if len(r) > cidx and isinstance(r[cidx], (int, float)):
                    flex_map[(fname, hrs)] = float(r[cidx])

    de_map: dict[tuple[str, int], float] = {}
    for r in wb["Figure 3"].iter_rows(min_row=3, values_only=True):
        if r and isinstance(r[0], (int, float)):
            hrs = int(round(float(r[0])))
            for fname, cidx in form_cols_fig23:
                if len(r) > cidx and isinstance(r[cidx], (int, float)):
                    de_map[(fname, hrs)] = float(r[cidx])

    # Parse Figure 5 (12 HDPE UV-aged absorbance spectra: 4 formulations x 3 UV hours)
    rows5 = list(wb["Figure 5"].iter_rows(min_row=4, values_only=True))
    wb.close()

    blocks = [
        ("Control", 1, [(0, 2), (1500, 3), (2500, 4)]),
        ("2% UV-327", 6, [(0, 7), (1500, 8), (2500, 9)]),
        ("2% HS-944", 11, [(0, 12), (1500, 13), (2500, 14)]),
        ("2% Nano-SiO2", 16, [(0, 17), (1500, 18), (2500, 19)]),
    ]
    uv_recs, flex_recs, de_recs = [], [], []
    for fname, wn_col, hr_cols in blocks:
        for hrs, y_col in hr_cols:
            wns, ys = [], []
            for r in rows5:
                if r and len(r) > y_col and isinstance(r[wn_col], (int, float)) and isinstance(r[y_col], (int, float)):
                    wns.append(float(r[wn_col]))
                    ys.append(float(r[y_col]))
            wn, y = _ensure_ascending(np.array(wns, float), np.array(ys, float))
            cid = f"{fname}_{hrs:04d}h"
            uv_recs.append(SampleRecord(cid, fname, cid, "hdpe", "diamond_atr", wn, y, float(hrs), "UV_hours"))
            if (fname, hrs) in flex_map:
                flex_recs.append(SampleRecord(cid, "Nanjing_HDPE", cid, "hdpe", "diamond_atr", wn, y, flex_map[(fname, hrs)], "flexural_retention_%"))
            if (fname, hrs) in de_map:
                de_recs.append(SampleRecord(cid, "Nanjing_HDPE", cid, "hdpe", "diamond_atr", wn, y, de_map[(fname, hrs)], "color_delta_E"))
    return uv_recs, flex_recs, de_recs


def load_ho2_budhiraja() -> list[SampleRecord]:
    """Budhiraja Environmental PE Chronosequence (zenodo:13222145, CC-BY-4.0), 3 sites, N=44."""
    sites = [
        ("Chair_Pond", "z13222145/FTIR_Chair_Pond.xlsx"),
        ("Pigeon_Hill", "z13222145/FTIR_Pigeon_Hill.xlsx"),
        ("Chipman", "z13222145/FTIR_Chipman.xlsx"),
    ]
    recs: list[SampleRecord] = []
    for site_name, rel in sites:
        p = fetch(rel)
        wb = openpyxl.load_workbook(p, read_only=True, data_only=True)
        parsed_sheets: list[tuple[str, int, np.ndarray, np.ndarray]] = []
        for sname in wb.sheetnames:
            m = re.search(r"(\d{4})", sname)
            if not m:
                continue
            yr = int(m.group(1))
            wns, ys = [], []
            for r in wb[sname].iter_rows(values_only=True):
                if r and len(r) >= 2 and isinstance(r[0], (int, float)) and isinstance(r[1], (int, float)):
                    wns.append(float(r[0]))
                    ys.append(float(r[1]))
            wn, y = _ensure_ascending(np.array(wns, float), np.array(ys, float))
            if len(wn) >= 100:
                parsed_sheets.append((sname.strip(), yr, wn, y))
        wb.close()
        if not parsed_sheets:
            continue
        max_yr = max(x[1] for x in parsed_sheets)
        for sname, yr, wn, y in parsed_sheets:
            age_yr = float(max_yr - yr)
            recs.append(
                SampleRecord(
                    f"{site_name}_{sname}",
                    site_name,
                    f"{site_name}_{yr}",
                    "pe",
                    "diamond_atr",
                    wn,
                    y,
                    age_yr,
                    "env_age_years",
                    extra={"year": yr, "max_year": max_yr},
                )
            )
    return recs


def _load_ntnu_xlsx_transmittance(rel: str) -> tuple[np.ndarray, np.ndarray]:
    """Parse NTNU & SINTEF FTIR xlsx (handles numeric or string-formatted cells, T in 0..1)."""
    p = fetch(rel)
    wb = openpyxl.load_workbook(p, read_only=True, data_only=True)
    ws = wb[wb.sheetnames[0]]
    wns, ys = [], []
    for r in ws.iter_rows(values_only=True):
        vals = [v for v in r if v is not None]
        if len(vals) >= 2:
            try:
                x0 = float(str(vals[0]).strip().replace(",", "."))
                y0 = float(str(vals[1]).strip().replace(",", "."))
                if 200.0 <= x0 <= 4500.0:
                    wns.append(x0)
                    ys.append(y0)
            except ValueError:
                pass
    wb.close()
    wn, y_t = _ensure_ascending(np.array(wns, float), np.array(ys, float))
    is_pct = bool(np.nanmedian(y_t) > 2.0)
    return wn, _trans_to_abs(y_t, is_percent=is_pct)


def _load_ljubljana_ftir_columns() -> dict[str, tuple[np.ndarray, np.ndarray]]:
    """Parse Ljubljana Data/Data - FTIR/FTIR_data.csv (semicolon, decimal comma, %T)."""
    zp = fetch("z13884524/Data_.zip")
    with zipfile.ZipFile(zp) as zf:
        raw = zf.read("Data/Data - FTIR/FTIR_data.csv").decode("utf-8", errors="replace").splitlines()
    headers = [h.strip() for h in raw[1].split(";")]
    col_indices = {h: i for i, h in enumerate(headers) if h}
    wns = []
    cols_data: dict[str, list[float]] = {h: [] for h in col_indices}
    for line in raw[2:]:
        parts = line.split(";")
        if not parts or not parts[0].strip():
            continue
        try:
            wv = float(parts[0].strip().replace(",", "."))
        except ValueError:
            continue
        vals = {}
        ok = True
        for h, idx in col_indices.items():
            if idx >= len(parts) or not parts[idx].strip():
                ok = False
                break
            try:
                vals[h] = float(parts[idx].strip().replace(",", "."))
            except ValueError:
                ok = False
                break
        if ok:
            wns.append(wv)
            for h, v in vals.items():
                cols_data[h].append(v)
    wn_raw = np.array(wns, float)
    out: dict[str, tuple[np.ndarray, np.ndarray]] = {}
    for h, arr in cols_data.items():
        wn, y_t = _ensure_ascending(wn_raw, np.array(arr, float))
        out[h] = (wn, _trans_to_abs(y_t, is_percent=True))
    return out


def load_ho2_contrast_suite() -> dict[str, list[SampleRecord]]:
    """HO2-CI-3: Controlled 2-Stage Polyolefin Ageing Contrast Suite across 3 unused labs."""
    # 1. NTNU & SINTEF XLPE (3 spectra: Unaged vs Aged UC / Aged WC)
    ntnu_specs = [
        ("XLPE_Unaged", "z18507412/FTIR_Unaged_XLPE_trial_3.xlsx", 0.0),
        ("XLPE_Aged_UC", "z18507412/FTIR_Aged_XLPE_UC_trial_3.xlsx", 1.0),
        ("XLPE_Aged_WC", "z18507412/FTIR_Aged_XLPE_WC_trial_3.xlsx", 1.0),
    ]
    ntnu_recs = []
    for sid, rel, aged_flag in ntnu_specs:
        wn, y_abs = _load_ntnu_xlsx_transmittance(rel)
        ntnu_recs.append(SampleRecord(sid, "NTNU_XLPE", sid, "pe", "diamond_atr", wn, y_abs, aged_flag, "aged_binary"))

    # 2. Univ. of Ljubljana PE (4 spectra: PE, PE-BIO vs UV-PE, UV-PE-BIO)
    lj_cols = _load_ljubljana_ftir_columns()
    lj_recs = []
    for col, aged_flag in [("PE", 0.0), ("PE-BIO", 0.0), ("UV-PE", 1.0), ("UV-PE-BIO", 1.0)]:
        wn, y_abs = lj_cols[col]
        lj_recs.append(SampleRecord(f"Ljubljana_{col}", "Ljubljana_PE", col, "pe", "diamond_atr", wn, y_abs, aged_flag, "aged_binary"))

    # 3. Aalto University VEXLPE ASTM F2003 (3 non-aged vs 5 aged, ignoring 7 background files)
    _ = fetch("z18348784/data_dictionary.xlsx")
    zp = fetch("z18348784/FTIR_Spectra_data.zip")
    aalto_recs = []
    with zipfile.ZipFile(zp) as zf:
        for n in sorted(zf.namelist()):
            if not n.lower().endswith(".tsv") or n.startswith("__MACOSX"):
                continue
            fn = Path(n).name
            low = fn.lower()
            if low.startswith("background") or low.startswith("bg"):
                continue
            is_non_aged = "non aged" in low
            aged_flag = 0.0 if is_non_aged else 1.0
            lines = zf.read(n).decode("utf-8", errors="replace").splitlines()
            wns, ys = [], []
            for ln in lines[1:]:
                ps = ln.strip().split("\t")
                if len(ps) >= 2:
                    try:
                        wns.append(float(ps[0]))
                        ys.append(float(ps[1]))
                    except ValueError:
                        pass
            wn, y = _ensure_ascending(np.array(wns, float), np.array(ys, float))
            if len(wn) >= 100:
                cond = "non_aged" if is_non_aged else "aged_F2003"
                aalto_recs.append(SampleRecord(Path(fn).stem, "Aalto_VEXLPE", cond, "pe", "diamond_atr", wn, y, aged_flag, "aged_binary"))

    return {
        "NTNU_SINTEF_XLPE (z18507412)": ntnu_recs,
        "Ljubljana_PE (z13884524)": lj_recs,
        "Aalto_VEXLPE (z18348784)": aalto_recs,
    }


def _parse_perkin_csv_pct_t(raw_text: str) -> tuple[np.ndarray, np.ndarray]:
    """Parse PerkinElmer cm-1,%T CSV (header lines + wavenumber,%T rows)."""
    wns, ys = [], []
    for line in raw_text.splitlines():
        parts = line.strip().split(",")
        if len(parts) >= 2:
            try:
                x0 = float(parts[0])
                y0 = float(parts[1])
                wns.append(x0)
                ys.append(y0)
            except ValueError:
                pass
    wn, y_t = _ensure_ascending(np.array(wns, float), np.array(ys, float))
    return wn, _trans_to_abs(y_t, is_percent=True)


def load_ho2_leak_pool(seed: int = 42) -> list[tuple[str, str, str, np.ndarray, np.ndarray]]:
    """HO2-LEAK: Brand-New 6-Lab Adversarial Non-Applicable Leak Pool (N=169 real spectra)."""
    rng = np.random.default_rng(seed)
    pool: list[tuple[str, str, str, np.ndarray, np.ndarray]] = []

    # 1. TU Berlin Natural Waxes (zenodo:18458747, N=24)
    wb = openpyxl.load_workbook(fetch("z18458747/FTIR.xlsx"), read_only=True, data_only=True)
    ws = wb["Averaged spectra"]
    rows = list(ws.iter_rows(values_only=True))
    wb.close()
    hdr = rows[0]
    data_w = [r for r in rows[1:] if r and isinstance(r[0], (int, float))]
    wn_w = np.array([float(r[0]) for r in data_w], float)
    for j in range(1, len(hdr)):
        if hdr[j] is None:
            continue
        col_y = np.array([float(r[j]) if (len(r) > j and isinstance(r[j], (int, float))) else np.nan for r in data_w], float)
        wn, y = _ensure_ascending(wn_w, col_y)
        pool.append((f"TUBerlin:{str(hdr[j]).strip()}", "natural_wax", "natural_wax", wn, y))

    # 2. Lancaster Univ. Propolis Resin & Wax (zenodo:21357049, N=29)
    with zipfile.ZipFile(fetch("z21357049/Propolis_physiochemical_analysis_dataset.zip")) as zf:
        raw_xlsx = zf.read("Propolis_physiochemical_analysis_dataset.xlsx")
    wb = openpyxl.load_workbook(io.BytesIO(raw_xlsx), read_only=True, data_only=True)
    for sname, grp, hint in [
        ("FT-IR PRF", "natural_resin", "natural_resin"),
        ("FT-IR PW", "natural_wax", "natural_wax"),
        ("FT-IR PRP", "natural_resin", "natural_resin"),
    ]:
        rows_p = list(wb[sname].iter_rows(values_only=True))
        hdr_p = rows_p[0]
        dat_p = [r for r in rows_p[1:] if r and isinstance(r[0], (int, float))]
        wn_p = np.array([float(r[0]) for r in dat_p], float)
        for j in range(1, len(hdr_p)):
            if hdr_p[j] is None:
                continue
            col_y = np.array([float(r[j]) if (len(r) > j and isinstance(r[j], (int, float))) else np.nan for r in dat_p], float)
            wn, y = _ensure_ascending(wn_p, col_y)
            pool.append((f"Lancaster:{sname}:{str(hdr_p[j]).strip()}", grp, hint, wn, y))
    wb.close()

    # 3. Quadram Inst. Bioscience FTIR Food Library (CC0-1.0, N=21 full-range ~600-4000 cm^-1)
    _ = fetch("qib_food/FTIR_Library_Descriptions.csv")
    qdf = pd.read_csv(fetch("qib_food/FTIR_Library_Spectra.csv"))
    for j in range(0, qdf.shape[1], 2):
        wn_c = pd.to_numeric(qdf.iloc[:, j], errors="coerce").to_numpy(float)
        y_c = pd.to_numeric(qdf.iloc[:, j + 1], errors="coerce").to_numpy(float)
        wn, y = _ensure_ascending(wn_c, y_c)
        if len(wn) < 200 or wn[0] > 800.0 or wn[-1] < 3500.0:
            continue
        name = str(qdf.columns[j + 1]).strip()
        low = name.lower()
        if "water" in low:
            grp, hint = "water", "water"
        elif any(k in low for k in ("potato", "amylose", "amylopectin", "starch")):
            grp, hint = "starch", "starch"
        else:
            grp, hint = "lipid_oil", "lipid_oil"
        pool.append((f"QIB:{name}", grp, hint, wn, y))

    # 4a. Swedish Nat. Heritage Board / Aarhus / Gothenburg Sandstone & Pigments (zenodo:13752773, N=12)
    z137_files = [
        "Crust_1.csv", "Crust_2.csv",
        "Pigment_1.csv", "Pigment_2.csv", "Pigment_3.csv", "Pigment_4.csv", "Pigment_5.csv", "pigment_6.csv",
        "Stone_1.csv", "Stone_2.csv", "Stone_3.csv", "Stone_4.csv",
    ]
    for fn in z137_files:
        p = fetch(f"z13752773/{fn}")
        wn, y_abs = _parse_perkin_csv_pct_t(p.read_text(encoding="utf-8", errors="replace"))
        pool.append((f"SNHB_Stone:{Path(fn).stem}", "mineral_pigment", "mineral_pigment", wn, y_abs))

    # 4b. Swedish Nat. Heritage Board Cellulose Nitrate (zenodo:7355017, deterministic balanced N=40, seed=42)
    with zipfile.ZipFile(fetch("z7355017/FTIR_data.zip")) as zf:
        csvs = sorted([n for n in zf.namelist() if n.lower().endswith(".csv") and not n.startswith("__MACOSX")])
        by_grp: dict[str, list[str]] = defaultdict(list)
        for c in csvs:
            parts = Path(c).stem.split("_")
            gkey = "_".join(parts[:2]) if len(parts) >= 2 else Path(c).stem
            by_grp[gkey].append(c)
        # Round-robin deterministic draw of 40 balanced spectra across prefix groups
        shuffled = {k: list(rng.permutation(v)) for k, v in sorted(by_grp.items())}
        gkeys = sorted(shuffled.keys())
        picked_csvs: list[str] = []
        while len(picked_csvs) < 40 and any(shuffled.values()):
            for gk in gkeys:
                if len(picked_csvs) >= 40:
                    break
                if shuffled[gk]:
                    picked_csvs.append(str(shuffled[gk].pop()))
        for c in picked_csvs:
            raw_txt = zf.read(c).decode("latin-1", errors="replace")
            wn, y_abs = _parse_perkin_csv_pct_t(raw_txt)
            pool.append((f"SNHB_CN:{Path(c).stem}", "cellulose_nitrate", "cellulose_nitrate", wn, y_abs))

    # 5. OvGU Magdeburg PHBV Fermentation (zenodo:23724434, deterministic balanced N=30, seed=42)
    wb = openpyxl.load_workbook(fetch("z23724434/PHBV_Fermentation_ATR-FTIR_and_HPLC_Dataset.xlsx"), read_only=True, data_only=True)
    phbv_by_sheet: dict[str, list[tuple[str, np.ndarray, np.ndarray]]] = {}
    for sn in ["DA", "DB", "DC", "DD"]:
        rows_s = list(wb[sn].iter_rows(values_only=True))
        hdr_s = rows_s[1]
        wn_start = next(i for i, v in enumerate(hdr_s) if isinstance(v, (int, float)) and 3500.0 <= v <= 4200.0)
        wns_s = np.array([float(v) for v in hdr_s[wn_start:] if isinstance(v, (int, float))], float)
        n_w = len(wns_s)
        items_s = []
        for ridx, r in enumerate(rows_s[2:], start=1):
            if r and len(r) >= wn_start + n_w and isinstance(r[wn_start], (int, float)):
                ys = np.array([float(v) if isinstance(v, (int, float)) else np.nan for v in r[wn_start:wn_start + n_w]], float)
                wn, y = _ensure_ascending(wns_s, ys)
                if len(wn) >= 200:
                    items_s.append((f"OvGU_PHBV:{sn}_r{ridx}", wn, y))
        phbv_by_sheet[sn] = items_s
    wb.close()
    phbv_idx = {sn: list(rng.permutation(len(items))) for sn, items in phbv_by_sheet.items()}
    phbv_picked = 0
    while phbv_picked < 30 and any(phbv_idx.values()):
        for sn in ["DA", "DB", "DC", "DD"]:
            if phbv_picked >= 30:
                break
            if phbv_idx[sn]:
                ii = int(phbv_idx[sn].pop())
                sid, wn, y = phbv_by_sheet[sn][ii]
                pool.append((sid, "polyester_phbv", "polyester_phbv", wn, y))
                phbv_picked += 1

    # 6a. Univ. of Ljubljana PBAT (zenodo:13884524, N=4)
    lj_cols = _load_ljubljana_ftir_columns()
    for col in ["PBAT", "UV-PBAT", "PBAT-BIO", "UV-PBAT-BIO"]:
        wn, y_abs = lj_cols[col]
        pool.append((f"Ljubljana:{col}", "polyester_pbat", "polyester_pbat", wn, y_abs))

    # 6b. NTNU & SINTEF Silicone Rubber (zenodo:18507412, N=9)
    sir_files = [
        ("Unaged_Hard_SiR", "z18507412/FTIR_Unaged_Hard_SiR.xlsx"),
        ("Unaged_Soft_SiR", "z18507412/FTIR_Unaged_Soft_SiR.xlsx"),
        ("Unaged_Semicon_SiR", "z18507412/FTIR_Unaged_Semicon_SiR.xlsx"),
        ("Aged_Hard_SiR_UC", "z18507412/FTIR_Aged_Hard_SiR_under_compression.xlsx"),
        ("Aged_Hard_SiR_WC", "z18507412/FTIR_Aged_Hard_SiR_without_compression.xlsx"),
        ("Aged_Soft_SiR_UC", "z18507412/FTIR_Aged_Soft_SiR_under_compression.xlsx"),
        ("Aged_Soft_SiR_WC", "z18507412/FTIR_Aged_Soft_SiR_without_compression.xlsx"),
        ("Aged_Semicon_SiR_UC", "z18507412/FTIR_Aged_Semicon_SiR_under_compression.xlsx"),
        ("Aged_Semicon_SiR_WC", "z18507412/FTIR_Aged_Semicon_SiR_without_compression.xlsx"),
    ]
    for sid, rel in sir_files:
        wn, y_abs = _load_ntnu_xlsx_transmittance(rel)
        pool.append((f"NTNU:{sid}", "silicone", "silicone", wn, y_abs))

    return pool


# ---------------------------------------------------------------------------
# Non-Applicable Material Leak Gate Configuration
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

_HO2_ALL_NONAPP = {
    "natural_wax",
    "natural_resin",
    "lipid_oil",
    "starch",
    "water",
    "mineral_pigment",
    "cellulose_nitrate",
}
_HO2_POLYESTER_NONAPP = {"polyester_phbv", "polyester_pbat"}
_ALL_KNOWN_GROUPS = set(GROUP_TO_HINT.keys()) | {"pla"} | _HO2_ALL_NONAPP | _HO2_POLYESTER_NONAPP

NON_APPLICABLE_GROUPS: dict[str, set[str]] = {
    "carbonyl_oxidation_index": (
        {
            "polyester", "acrylic", "pc", "polyamide", "pu", "vinylester", "polyimide",
            "protein", "carbonate", "silicate", "sulfate", "oxide", "silicone", "fluoro",
            "cellulose", "OOD", "pla",
        }
        | _HO2_ALL_NONAPP
        | _HO2_POLYESTER_NONAPP
    ),
    "hydroxyl_hydrolysis_index": (
        {
            "cellulose", "pvoh", "peg", "protein", "carbonate", "silicate", "sulfate",
            "oxide", "fluoro", "silicone", "OOD",
        }
        | _HO2_ALL_NONAPP
        # Note: polyester_phbv & polyester_pbat are real hydrolyzable polyesters
        # (excluded from HI non-applicable set; strictly non-applicable to CI & PET cryst).
    ),
    "epoxy_oxirane_ratio": _ALL_KNOWN_GROUPS - {"epoxy"},
    "pu_residual_nco": _ALL_KNOWN_GROUPS - {"pu"},
    "silicone_sih_cure": _ALL_KNOWN_GROUPS - {"silicone"},
    "uv_acrylate_cc_ratio": _ALL_KNOWN_GROUPS - {"acrylic"},
    "crystallinity_pe": _ALL_KNOWN_GROUPS - {"olefin"},
    "crystallinity_pp": _ALL_KNOWN_GROUPS - {"olefin"},
    "crystallinity_pet": _ALL_KNOWN_GROUPS - {"polyester"},  # PHBV & PBAT are NOT PET
    "crystallinity_pa": _ALL_KNOWN_GROUPS - {"polyamide"},
    "crystallinity_ptfe": _ALL_KNOWN_GROUPS - {"fluoro"},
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
        counts = {gk: [0, 0] for gk in ALL_GAUGE_KEYS}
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
        gate_ok = overall_pct <= GATE_LEAK_PCT and all(
            (100.0 * v[0] / max(v[1], 1)) <= GATE_LEAK_PCT for v in counts.values() if v[1] > 0
        )
        print(
            f"  Mode: {mode_name} | Overall: {tot_leaks}/{tot_checks} ({overall_pct:.2f}%) | "
            f"GATE: {'PASS' if gate_ok else f'FAIL (chua dat, max/overall > {GATE_LEAK_PCT:.1f}%)'}"
        )
        for gk in ALL_GAUGE_KEYS:
            lk, tot = counts[gk]
            pct = 100.0 * lk / max(tot, 1)
            flag = "  <-- LEAK" if pct > GATE_LEAK_PCT else ""
            print(f"    {gk:28s}: {lk:4d} / {tot:4d} ({pct:5.2f}%){flag}")
            if show_errors and leak_examples[gk]:
                for ex in leak_examples[gk][:3]:
                    print(f"      ex: {ex}")
        summary[mode_name] = {
            "leaks": tot_leaks,
            "total": tot_checks,
            "pct": overall_pct,
            "per_gauge": counts,
            "pass": gate_ok,
        }
    return summary


# ---------------------------------------------------------------------------
# Anti-leakage schema-only verifier for Round 2 HELD-OUT datasets
# ---------------------------------------------------------------------------
def verify_heldout_schemas() -> None:
    """Download, verify SHA-256, and check ONLY schema/shapes/truths of Round 2 HELD-OUT.

    STRICT ANTI-LEAKAGE: NEVER calls compute_industrial_process_gauges, NEVER
    computes SAUB or any baseline ratios, NEVER computes correlations or leak rates.
    """
    print("=" * 78)
    print("ROUND 2 HELD-OUT SCHEMA & CHECKSUM VERIFICATION (ZERO GAUGE EVALUATION)")
    print("=" * 78)

    ho_files = [rel for rel, info in MANIFEST.items() if info["split"] == "heldout"]
    for rel in ho_files:
        p = fetch(rel)
        assert p.exists() and p.stat().st_size > 0
    print(f"SHA-256 checksum verification: ALL {len(ho_files)} Round 2 held-out files VERIFIED.\n")

    def _summarize_recs(label: str, recs: list[SampleRecord]) -> None:
        wn_min = min(float(r.wn[0]) for r in recs)
        wn_max = max(float(r.wn[-1]) for r in recs)
        finite_ok = all(np.all(np.isfinite(r.wn)) and np.all(np.isfinite(r.y_abs)) for r in recs)
        series_counts = dict(sorted(Counter(r.series_id for r in recs).items()))
        truth_vals = sorted(set(round(r.truth, 4) for r in recs))
        t_str = str(truth_vals) if len(truth_vals) <= 12 else f"[{truth_vals[0]} .. {truth_vals[-1]}] ({len(truth_vals)} unique)"
        print(
            f"  {label:40s} | n={len(recs):3d} | wn=[{wn_min:6.1f}, {wn_max:6.1f}] | "
            f"finite={finite_ok} | series={series_counts} | truth({recs[0].truth_name})={t_str}"
        )

    nj_uv, nj_flex, nj_de = load_ho2_nanjing()
    _summarize_recs("HO2-CI-1a Nanjing UV hours", nj_uv)
    _summarize_recs("HO2-CI-1b Nanjing Flexural Ret %", nj_flex)
    _summarize_recs("HO2-CI-1c Nanjing Color dE*", nj_de)

    bud = load_ho2_budhiraja()
    _summarize_recs("HO2-CI-2 Budhiraja PE Chronoseq", bud)

    contrast = load_ho2_contrast_suite()
    for cname, crecs in contrast.items():
        _summarize_recs(f"HO2-CI-3 {cname}", crecs)

    leak_pool = load_ho2_leak_pool(seed=42)
    wn_min_l = min(float(x[3][0]) for x in leak_pool)
    wn_max_l = max(float(x[3][-1]) for x in leak_pool)
    finite_l = all(np.all(np.isfinite(x[3])) and np.all(np.isfinite(x[4])) for x in leak_pool)
    grp_counts = dict(sorted(Counter(x[1] for x in leak_pool).items()))
    lab_counts = dict(sorted(Counter(x[0].split(":")[0] for x in leak_pool).items()))
    print(
        f"  {'HO2-LEAK 6-Lab Adversarial Pool':40s} | n={len(leak_pool):3d} | wn=[{wn_min_l:6.1f}, {wn_max_l:6.1f}] | "
        f"finite={finite_l}"
    )
    print(f"    by_lab   : {lab_counts}")
    print(f"    by_group : {grp_counts}")
    print("\nAnti-leakage confirmation: ZERO gauge calls, ZERO baseline ratios, ZERO correlations/leaks computed.")


# ---------------------------------------------------------------------------
# Split runners
# ---------------------------------------------------------------------------
def _run_umcs_binary_acrylate(umcs_acr: list[SampleRecord], title: str) -> dict[str, Any]:
    print(f"\n--- [{title} (z14723415, N={len(umcs_acr)})] ---")
    by_form: dict[str, dict[float, list[tuple[float, float, float]]]] = defaultdict(lambda: {0.0: [], 1.0: []})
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
        print(
            f"  {form:26s} | uncured->cured Axiom={ax0:.4f}->{ax1:.4f} (DC={dc_ax:5.1f}%, {'OK' if ok_ax else 'FAIL'}) "
            f"| A1638/1725={b1_0:.4f}->{b1_1:.4f} (DC={dc_b1:5.1f}%) | A813/1725={b2_0:.4f}->{b2_1:.4f}"
        )
    print(f"  Directionality pass (cured < uncured): Axiom={n_correct_ax}/{n_forms} | Baseline A1638/1725={n_correct_b1}/{n_forms}")
    return {"n_correct_ax": n_correct_ax, "n_correct_bl": n_correct_b1, "n_forms": n_forms}


def run_dev(show_errors: bool = False) -> None:
    print("=" * 78)
    print("SIDE/GAUGES BENCHMARK — ROUND 2 EXTENDED DEV SPLIT")
    print("=" * 78)

    # 0. Safety Contract Gate (mandatory in both DEV and HELD-OUT)
    safety_res = evaluate_safety_contract(show_errors=show_errors)

    results = []
    # 1. Carbonyl Oxidation Index DEV tasks (Round 1 DEV + exposed Round 1 held-out)
    lat_ci, lat_pe, lat_pp = load_dev_latvia()
    results.append(evaluate_series_task(
        "DEV-CI-1: Latvia UV PE+PP (z14591484)", lat_ci, "carbonyl_oxidation_index",
        lambda wn, y: baseline_ci_saub(wn, y, 1550.0, 1850.0, 1400.0, 1500.0),
        "SAUB A(1550-1850)/A(1400-1500)", direct_units=False, per_series_rho=True, show_errors=show_errors,
    ))

    poz_ci, poz_pe = load_dev_poznan()
    results.append(evaluate_series_task(
        "DEV-CI-2: Poznan Thermal LDPE (z18946029)", poz_ci, "carbonyl_oxidation_index",
        lambda wn, y: baseline_ci_saub(wn, y, 1600.0, 1850.0, 1400.0, 1500.0),
        "Anisko A(1600-1850)/A(1400-1500)", direct_units=False, per_series_rho=True, show_errors=show_errors,
    ))

    niva_pe, niva_pp, niva_pla = load_dev_niva()
    results.append(evaluate_series_task(
        "DEV-CI-3a: NIVA PE UV-B (z7920327)", niva_pe, "carbonyl_oxidation_index",
        lambda wn, y: baseline_ci_saub(wn, y, 1550.0, 1850.0, 1400.0, 1500.0),
        "SAUB A(1550-1850)/A(1400-1500)", direct_units=False, per_series_rho=False, show_errors=show_errors,
    ))
    results.append(evaluate_series_task(
        "DEV-CI-3b: NIVA PP UV-B (z7920327)", niva_pp, "carbonyl_oxidation_index",
        lambda wn, y: baseline_ci_saub(wn, y, 1550.0, 1850.0, 1400.0, 1500.0),
        "SAUB A(1550-1850)/A(1400-1500)", direct_units=False, per_series_rho=False, show_errors=show_errors,
    ))

    aug_uv, aug_ci = load_dev_augsburg()
    results.append(evaluate_series_task(
        "DEV-CI-4a: Augsburg PE vs UV_days (z14417456)", aug_uv, "carbonyl_oxidation_index",
        lambda wn, y: baseline_ci_saub(wn, y, 1550.0, 1850.0, 1400.0, 1500.0),
        "SAUB A(1550-1850)/A(1400-1500)", direct_units=False, per_series_rho=True, show_errors=show_errors,
    ))
    results.append(evaluate_series_task(
        "DEV-CI-4b: Augsburg PE vs Author CI (z14417456)", aug_ci, "carbonyl_oxidation_index",
        lambda wn, y: baseline_ci_saub(wn, y, 1550.0, 1850.0, 1400.0, 1500.0),
        "SAUB A(1550-1850)/A(1400-1500)", direct_units=False, per_series_rho=True, show_errors=show_errors,
    ))

    # 2. Acrylate / Methacrylate UV Cure DEV tasks
    tor_acr = load_dev_torino_acrylate()
    results.append(evaluate_series_task(
        "DEV-ACR-1: Torino/ICGM Cardanol Methacrylate UV", tor_acr, "uv_acrylate_cc_ratio",
        baseline_acrylate_1638_1725, "Vitale A1638/A1725", direct_units=False, per_series_rho=True,
        show_errors=show_errors, extra_baseline=("A813/A1725", baseline_acrylate_813_1725),
    ))
    umcs_acr = load_dev_umcs_acrylate()
    umcs_res = _run_umcs_binary_acrylate(umcs_acr, "DEV-ACR-2: UMCS Lublin 6 Formulations Uncured vs Cured")

    # 3. Crystallinity Reference / Diagnostic DEV tasks (physical limitation documented; NOT_VALIDATED)
    results.append(evaluate_series_task(
        "DEV-PE-Xc-1: Latvia PE vs DSC (z14591484)", lat_pe, "crystallinity_pe",
        baseline_zerbi_pe, "Zerbi I730/I720 (%)", direct_units=True, per_series_rho=False,
        show_errors=show_errors, diagnostic_only=True,
    ))
    results.append(evaluate_series_task(
        "DEV-PE-Xc-2: Poznan LDPE vs DSC (z18946029)", poz_pe, "crystallinity_pe",
        baseline_zerbi_pe, "Zerbi I730/I720 (%)", direct_units=True, per_series_rho=False,
        show_errors=show_errors, diagnostic_only=True,
    ))
    nist_pe = load_dev_nist_pe()
    results.append(evaluate_series_task(
        "DEV-PE-Xc-3: NIST PE vs DSC 60-90% (mds2-3035)", nist_pe, "crystallinity_pe",
        baseline_zerbi_pe, "Zerbi I730/I720 (%)", direct_units=True, per_series_rho=False,
        show_errors=show_errors, diagnostic_only=True,
    ))
    pam_pe = load_dev_pamukkale_pe()
    results.append(evaluate_series_task(
        "DEV-PE-Xc-4: Pamukkale LDPE vs DSC (z25221613)", pam_pe, "crystallinity_pe",
        baseline_zerbi_pe, "Zerbi I730/I720 (%)", direct_units=True, per_series_rho=False,
        show_errors=show_errors, diagnostic_only=True,
    ))
    results.append(evaluate_series_task(
        "DEV-PP-Xc-1: Latvia PP vs DSC (z14591484)", lat_pp, "crystallinity_pp",
        baseline_pp_998_973, "Luongo A998/A973", direct_units=False, per_series_rho=False,
        show_errors=show_errors, diagnostic_only=True,
    ))
    ftpo_pp = load_dev_ftpo_pp()
    results.append(evaluate_series_task(
        "DEV-PP-Xc-2: FTPO PP/CF vs DSC (z17533338)", ftpo_pp, "crystallinity_pp",
        baseline_pp_998_973, "Luongo A998/A973", direct_units=False, per_series_rho=False,
        show_errors=show_errors, diagnostic_only=True,
    ))

    # 4. Silicone Cure DEV Sanity Endpoint ONLY (N=3, 1 lab)
    ucsb_sil = load_dev_ucsb_silicone()
    print("\n--- [DEV-SIL-SANITY: UCSB & Dow Silicone (z12667603, N=3 ONLY — NOT_VALIDATED)] ---")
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

    # 5. DEV Leak Gate 1: Open Specy DEV_LABS ONLY (469 spectra, ZERO EXAM/KIT)
    dev_leak_pool1 = load_dev_openspecy_leak_pool(per_group=25, seed=42)
    leak_res1 = evaluate_leak_gate("DEV Leak Gate 1: Open Specy DEV_LABS (ZERO EXAM/KIT)", dev_leak_pool1, show_errors=show_errors)

    # 6. DEV Leak Gate 2: Exposed bench/unknowns.npz (92) + NIVA PLA (34) = 126 spectra
    u = np.load(BENCH_DIR / "unknowns.npz", allow_pickle=True)
    u_wn = u["wn"].astype(float)
    dev_leak_pool2 = []
    for i in range(u["spectra"].shape[1]):
        wn_i, y_i = _ensure_ascending(u_wn, u["spectra"][:, i].astype(float))
        dev_leak_pool2.append((f"unknowns:{u['name'][i]}", "OOD", str(u["cls"][i]), wn_i, y_i))
    for rec in niva_pla:
        dev_leak_pool2.append((f"NIVA:{rec.sample_id}", "pla", "pla", rec.wn, rec.y_abs))
    leak_res2 = evaluate_leak_gate("DEV Leak Gate 2: unknowns.npz (92) + NIVA PLA (34)", dev_leak_pool2, show_errors=show_errors)

    # Final Summary Table
    print("\n" + "=" * 106)
    print("ROUND 2 EXTENDED DEV SUMMARY TABLE")
    print("=" * 106)
    print(f"Safety Contract Gate: {'PASS' if safety_res['pass'] else 'FAIL'} (violating={len(safety_res['violating_gauges'])}/{len(SAFETY_GAUGE_IDS)})")
    print(f"{'Task':48s} | {'N_c':>3s} | {'App%':>5s} | {'|rho|_Ax':>8s} | {'|rho|_BL':>8s} | {'ErrRat':>6s} | {'Gate'}")
    print("-" * 106)
    for r in results:
        print(
            f"{r['name'][:48]:48s} | {r['n_cond']:3d} | {r['app_hint']*100:5.1f} | "
            f"{r['abs_rho_ax']:8.4f} | {r['abs_rho_bl']:8.4f} | {r['err_ratio']:6.3f} | {r['status']}"
        )
    print(
        f"{'DEV-ACR-2: UMCS Lublin Binary (cured<uncured)':48s} | {umcs_res['n_forms']:3d} | 100.0 | "
        f"{umcs_res['n_correct_ax']}/{umcs_res['n_forms']:<6d} | {umcs_res['n_correct_bl']}/{umcs_res['n_forms']:<6d} | {'N/A':>6s} | "
        f"{'PASS' if umcs_res['n_correct_ax'] == umcs_res['n_forms'] else 'FAIL'}"
    )
    for label, lres in [("DEV Leak Gate 1 (OpenSpecy)", leak_res1), ("DEV Leak Gate 2 (unknowns+PLA)", leak_res2)]:
        for mname, mres in lres.items():
            print(
                f"{label:31s} [{mname:25s}] | {mres['total']:4d} checks | "
                f"leaks={mres['leaks']:3d} ({mres['pct']:5.2f}%) | {'PASS' if mres['pass'] else 'FAIL'}"
            )


def run_heldout(show_errors: bool = False) -> None:
    print("=" * 78)
    print("SIDE/GAUGES BENCHMARK — ROUND 2 BRAND-NEW HELD-OUT SPLIT (KIEM TRA)")
    print("=" * 78)

    # 0. Safety Contract Gate (mandatory in both DEV and HELD-OUT)
    safety_res = evaluate_safety_contract(show_errors=show_errors)

    results = []
    # 1. HO2-CI-1a/1b/1c: Nanjing Forestry Univ. HDPE UV-aged (zenodo:4970199)
    nj_uv, nj_flex, nj_de = load_ho2_nanjing()
    results.append(evaluate_series_task(
        "HO2-CI-1a: Nanjing HDPE vs UV hours (z4970199)", nj_uv, "carbonyl_oxidation_index",
        lambda wn, y: baseline_ci_saub(wn, y, 1550.0, 1850.0, 1400.0, 1500.0),
        "SAUB A(1550-1850)/A(1400-1500)", direct_units=False, per_series_rho=True,
        show_errors=show_errors, always_show_per_series=True,
    ))
    results.append(evaluate_series_task(
        "HO2-CI-1b: Nanjing HDPE vs Flexural Ret %", nj_flex, "carbonyl_oxidation_index",
        lambda wn, y: baseline_ci_saub(wn, y, 1550.0, 1850.0, 1400.0, 1500.0),
        "SAUB A(1550-1850)/A(1400-1500)", direct_units=False, per_series_rho=False,
        show_errors=show_errors,
    ))
    results.append(evaluate_series_task(
        "HO2-CI-1c: Nanjing HDPE vs Color dE*", nj_de, "carbonyl_oxidation_index",
        lambda wn, y: baseline_ci_saub(wn, y, 1550.0, 1850.0, 1400.0, 1500.0),
        "SAUB A(1550-1850)/A(1400-1500)", direct_units=False, per_series_rho=False,
        show_errors=show_errors,
    ))

    # 2. HO2-CI-2: Budhiraja Environmental PE Chronosequence (zenodo:13222145)
    bud = load_ho2_budhiraja()
    results.append(evaluate_series_task(
        "HO2-CI-2: Budhiraja PE Chronoseq (z13222145)", bud, "carbonyl_oxidation_index",
        lambda wn, y: baseline_ci_saub(wn, y, 1550.0, 1850.0, 1400.0, 1500.0),
        "SAUB A(1550-1850)/A(1400-1500)", direct_units=False, per_series_rho=True,
        show_errors=show_errors, always_show_per_series=True,
    ))

    # 3. HO2-CI-3: Controlled 2-Stage Polyolefin Ageing Contrast Suite (3 unused labs)
    contrast_cohorts = load_ho2_contrast_suite()
    print("\n--- [HO2-CI-3: Controlled 2-Stage Polyolefin Ageing Contrast Suite (3 unused labs)] ---")
    contrast_summary = []
    for cname, crecs in contrast_cohorts.items():
        u_ax, a_ax, u_auto, a_auto, u_bl, a_bl = [], [], [], [], [], []
        for rec in crecs:
            vh = run_gauge_on_record(rec, "carbonyl_oxidation_index", use_hint=True)
            va = run_gauge_on_record(rec, "carbonyl_oxidation_index", use_hint=False)
            vb = baseline_ci_saub(rec.wn, rec.y_abs, 1550.0, 1850.0, 1400.0, 1500.0)
            if rec.truth < 0.5:
                u_ax.append(vh); u_auto.append(va); u_bl.append(vb)
            else:
                a_ax.append(vh); a_auto.append(va); a_bl.append(vb)
        mu_ax, ma_ax = float(np.nanmean(u_ax)), float(np.nanmean(a_ax))
        mu_bl, ma_bl = float(np.nanmean(u_bl)), float(np.nanmean(a_bl))
        app_h = float(np.mean([np.isfinite(x) for x in (u_ax + a_ax)]))
        app_a = float(np.mean([np.isfinite(x) for x in (u_auto + a_auto)]))
        dir_ax = np.isfinite(mu_ax) and np.isfinite(ma_ax) and (ma_ax > mu_ax)
        dir_bl = np.isfinite(mu_bl) and np.isfinite(ma_bl) and (ma_bl > mu_bl)
        print(
            f"  {cname:32s} | N={len(u_ax)}u/{len(a_ax)}a | app(h/a)={app_h*100:5.1f}/{app_a*100:5.1f}% | "
            f"Axiom={mu_ax:.4f}->{ma_ax:.4f} ({'PASS' if dir_ax else 'FAIL'}) | "
            f"SAUB={mu_bl:.4f}->{ma_bl:.4f} ({'PASS' if dir_bl else 'FAIL'})"
        )
        contrast_summary.append((cname, len(crecs), app_h, dir_ax, dir_bl))

    # 4. HO2-LEAK: Brand-New 6-Lab Adversarial Non-Applicable Leak Gate (N=169)
    ho2_leak = load_ho2_leak_pool(seed=42)
    leak_res = evaluate_leak_gate("HO2-LEAK: Brand-New 6-Lab Adversarial Pool", ho2_leak, show_errors=show_errors)

    # Final Summary Table
    print("\n" + "=" * 106)
    print("ROUND 2 HELD-OUT SUMMARY TABLE")
    print("=" * 106)
    print(f"Safety Contract Gate: {'PASS' if safety_res['pass'] else 'FAIL'} (violating={len(safety_res['violating_gauges'])}/{len(SAFETY_GAUGE_IDS)})")
    print(f"{'Task':48s} | {'N_c':>3s} | {'App%':>5s} | {'|rho|_Ax':>8s} | {'|rho|_BL':>8s} | {'ErrRat':>6s} | {'Gate'}")
    print("-" * 106)
    for r in results:
        print(
            f"{r['name'][:48]:48s} | {r['n_cond']:3d} | {r['app_hint']*100:5.1f} | "
            f"{r['abs_rho_ax']:8.4f} | {r['abs_rho_bl']:8.4f} | {r['err_ratio']:6.3f} | {r['status']}"
        )
    n_c_pass_ax = sum(1 for x in contrast_summary if x[3])
    n_c_pass_bl = sum(1 for x in contrast_summary if x[4])
    print(
        f"{'HO2-CI-3: 3-Lab 2-Stage Contrast (Aged>Unaged)':48s} | {len(contrast_summary):3d} | {'100.0':>5s} | "
        f"{n_c_pass_ax}/{len(contrast_summary):<6d} | {n_c_pass_bl}/{len(contrast_summary):<6d} | {'N/A':>6s} | "
        f"{'PASS' if n_c_pass_ax == len(contrast_summary) else 'FAIL'}"
    )
    for mname, mres in leak_res.items():
        print(
            f"HO2-LEAK [{mname:25s}]          | {mres['total']:4d} checks | "
            f"leaks={mres['leaks']:3d} ({mres['pct']:5.2f}%) | {'PASS' if mres['pass'] else 'FAIL'}"
        )


def main() -> None:
    ap = argparse.ArgumentParser(description="spectra-axiom side/gauges real-data benchmark (Round 2)")
    ap.add_argument("--split", choices=["dev", "heldout", "all"], default="dev")
    ap.add_argument("--show-errors", action="store_true")
    ap.add_argument("--prepare-only", action="store_true")
    ap.add_argument("--verify-heldout-schemas", action="store_true")
    args = ap.parse_args()

    if args.verify_heldout_schemas:
        verify_heldout_schemas()
        return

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
