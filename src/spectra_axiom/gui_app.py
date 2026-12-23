"""Offline Windows 11 Portable Green App UI & Local Agent REST API v0.9 (38-Archetype Ontology, 3-Component Orthogonal Peeling, Auto-KK Shadow Recovery, Local Adaptation Packs & /api/v1/*)."""

from __future__ import annotations

import base64
from dataclasses import asdict
import hmac
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import urllib.parse
import webbrowser

import numpy as np

from spectra_axiom.agent_protocol import (
    ENGINE_VERSION,
    SCHEMA_VERSION,
    batch_analyze_directory,
    build_agent_envelope,
)
from spectra_axiom.axioms import evaluate_spectroscopic_axioms
from spectra_axiom.corpus_audit import audit_corpus_directory, corpus_audit_to_dict
from spectra_axiom.forensics import audit_basis_candidate, evaluate_measurement_forensics
from spectra_axiom.frontier_physics import (
    blind_mcr_als_unmix,
    recover_kramers_kronig_dispersion,
)
from spectra_axiom.lab_tools import (
    compare_spectra,
    search_local_folder,
    subtract_reference_spectrum,
)
from spectra_axiom.local_adaptation import (
    LocalLabPack,
    analyze_with_lab_pack,
    build_archetype_from_spectra,
    lab_pack_to_dict,
    load_lab_pack,
    merge_ontology_with_pack,
    save_lab_pack,
)
from spectra_axiom.opus_io import OPTICAL_MODALITIES, Spectrum, load_opus_file
from spectra_axiom.report_8d import Report8DMetadata, compute_sha256, generate_8d_report_html
from spectra_axiom.rules_l1 import evaluate_level1_rules
from spectra_axiom.denovo_physics import infer_denovo_structure
from spectra_axiom.maxwell_tomography import (
    analyze_hyperspectral_fpa,
    generate_synthetic_fpa_cube,
    invert_atr_optical_constants,
    make_lorentz_optical_constants,
    run_virtual_microtome_dual_crystal,
)
from spectra_axiom.native_bridge import c_fresnel_2layer_forward, native_backend_info
from spectra_axiom.i18n import LANGUAGE_NAMES, SUPPORTED_LANGUAGES, normalize_lang
from spectra_axiom.unmix import (
    ArchetypeAtom,
    UNMIX_GRID_MAX,
    UNMIX_GRID_MIN,
    UNMIX_GRID_STEP,
    _shift_column,
    _standard_grid,
    analyze_spectrum_full,
    build_default_physics_basis,
    load_basis_json,
)

HTML_PAGE = r"""<!DOCTYPE html>
<html lang="vi">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<title>Spectra-Axiom v4.1.0 — Full-Platform C11 ABI 10400, Dual-Space strict_99 Conformal, Field Optics, Golden-Lot &amp; 69-Archetype Epistemic FTIR Lab</title>
<style>
  :root {
    --bg: #f5f7fb; --card: #ffffff; --ink: #141923; --muted: #5a6478;
    --line: #dfe4ee; --accent: #4c3ce6; --ok: #15803d; --warn: #b45309; --alert: #b91c1c;
    --lab: #0f766e; --deep: #1e3a8a;
  }
  * { box-sizing: border-box; font-family: "Segoe UI", "Hiragino Kaku Gothic ProN", "Yu Gothic UI", "Microsoft YaHei", "PingFang SC", "Noto Sans CJK JP", "Noto Sans CJK SC", system-ui, -apple-system, sans-serif; }
  body { margin: 0; background: var(--bg); color: var(--ink); }
  header { background: var(--card); border-bottom: 1px solid var(--line); padding: 14px 24px; display: flex; align-items: center; justify-content: space-between; flex-wrap: wrap; gap: 10px; }
  header h1 { margin: 0; font-size: 18px; letter-spacing: -0.2px; }
  header span { font-size: 12px; color: var(--muted); }
  .lang-select { width: auto !important; padding: 7px 10px !important; font-weight: 600; border: 1px solid var(--line); border-radius: 6px; background: #f8fafc; color: var(--ink); }
  nav.tabs { max-width: 1320px; margin: 14px auto 0; padding: 0 20px; display: flex; gap: 6px; flex-wrap: wrap; }
  .tab-btn { background: #e8ecf4; color: var(--ink); border: 1px solid var(--line); border-radius: 8px 8px 0 0; padding: 9px 13px; font-weight: 600; font-size: 12.5px; cursor: pointer; transition: 0.12s; }
  .tab-btn.active { background: var(--card); color: var(--accent); border-bottom-color: var(--card); box-shadow: 0 -2px 0 var(--accent) inset; }
  main { max-width: 1320px; margin: 0 auto 44px; padding: 0 20px; display: grid; gap: 16px; }
  .tab-pane { display: none; gap: 16px; }
  .tab-pane.active { display: grid; }
  .panel { background: var(--card); border: 1px solid var(--line); border-radius: 10px; padding: 16px 18px; }
  .panel.first-tab { border-top-left-radius: 0; }
  .controls { display: grid; grid-template-columns: 1.2fr 1.1fr 1.1fr 1.1fr auto auto; gap: 10px; align-items: end; }
  .controls3 { display: grid; grid-template-columns: 1fr 1fr 1fr; gap: 12px; align-items: end; }
  label { display: block; font-size: 12px; font-weight: 600; color: var(--muted); margin-bottom: 4px; }
  input[type=text], input[type=number], select, textarea { width: 100%; padding: 8px 10px; border: 1px solid var(--line); border-radius: 6px; font-size: 13px; background: #fff; }
  input[type=range] { width: 100%; accent-color: var(--accent); }
  .dropzone { border: 2px dashed #b9c1d4; border-radius: 10px; padding: 20px; text-align: center; cursor: pointer; background: #fbfcff; transition: 0.15s; }
  .dropzone.mini { padding: 14px; }
  .dropzone.drag { border-color: var(--accent); background: #f0eeff; }
  .dropzone.loaded { border-color: var(--ok); background: #f0fdf4; }
  .btn { background: var(--accent); color: #fff; border: 0; border-radius: 6px; padding: 9px 14px; font-weight: 600; cursor: pointer; font-size: 13px; white-space: nowrap; }
  .btn:disabled { opacity: 0.5; cursor: not-allowed; }
  .btn.sec { background: #e8ecf4; color: var(--ink); }
  .btn.teal { background: var(--lab); color: #fff; }
  .btn.navy { background: var(--deep); color: #fff; }
  .btn.sm { padding: 5px 10px; font-size: 12px; }
  .grid2 { display: grid; grid-template-columns: 1.15fr 0.85fr; gap: 16px; }
  .grid2eq { display: grid; grid-template-columns: 1fr 1fr; gap: 14px; }
  .axiom-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(175px, 1fr)); gap: 10px; margin-top: 10px; }
  .kpi { background: #f8fafc; border: 1px solid var(--line); border-radius: 8px; padding: 10px 12px; }
  .kpi .k-lbl { font-size: 11px; color: var(--muted); text-transform: uppercase; letter-spacing: 0.3px; }
  .kpi .k-val { font-size: 15px; font-weight: 700; margin-top: 2px; color: var(--ink); }
  .kpi .k-sub { font-size: 11px; color: var(--muted); margin-top: 2px; }
  .badge { display: inline-block; padding: 3px 9px; border-radius: 999px; font-size: 12px; font-weight: 600; }
  .b-ok { background: #dcfce7; color: var(--ok); }
  .b-warn { background: #fef3c7; color: var(--warn); }
  .b-alert { background: #fee2e2; color: var(--alert); }
  .b-info { background: #e0e7ff; color: var(--accent); }
  .b-lab { background: #ccfbf1; color: var(--lab); }
  .gauge-track { height: 8px; background: #e2e8f0; border-radius: 99px; overflow: hidden; margin-top: 6px; }
  .gauge-fill { height: 100%; background: var(--ok); transition: width 0.25s; }
  .axiom-box { background: linear-gradient(180deg, #f8faff 0%, #ffffff 100%); border: 1px solid #d7def5; border-radius: 10px; padding: 14px 16px; margin-top: 14px; }
  .forensics-box { background: #fbfcfd; border: 1px solid #d6dde8; border-radius: 10px; padding: 12px 15px; margin-top: 14px; }
  .guidance-box { background: #eff6ff; border: 1px solid #93c5fd; border-radius: 8px; padding: 9px 12px; margin-top: 8px; font-size: 12px; color: #1e3a8a; }
  .verdict-box { border-radius: 10px; padding: 13px 16px; font-size: 14px; font-weight: 600; border: 1px solid var(--line); }
  .audit-box { background: #fffbeb; border: 1px solid #fcd34d; border-radius: 8px; padding: 10px 14px; margin-top: 10px; font-size: 12px; display: none; }
  .vi-headline { color: var(--deep); font-size: 15px; font-weight: 700; margin-top: 4px; }
  table { width: 100%; border-collapse: collapse; font-size: 13px; margin-top: 8px; }
  th, td { text-align: left; padding: 7px 8px; border-bottom: 1px solid var(--line); vertical-align: top; }
  th { color: var(--muted); font-weight: 600; font-size: 12px; }
  svg { width: 100%; height: 300px; display: block; background: #fcfdff; border: 1px solid var(--line); border-radius: 8px; }
  .muted { color: var(--muted); font-size: 12px; }
  .row-meta { display: flex; gap: 12px; flex-wrap: wrap; font-size: 12px; color: var(--muted); margin-top: 6px; align-items: center; }
  ul.compact { margin: 6px 0 0 18px; padding: 0; font-size: 12px; line-height: 1.5; }
  .modal-backdrop { position: fixed; inset: 0; background: rgba(15,23,42,0.52); display: none; align-items: center; justify-content: center; z-index: 999; padding: 16px; }
  .modal-backdrop.open { display: flex; }
  .modal-card { background: #fff; border-radius: 12px; max-width: 560px; width: 100%; padding: 20px 22px; box-shadow: 0 12px 36px rgba(0,0,0,0.22); }
  .bar-mini { display: inline-block; height: 8px; border-radius: 4px; vertical-align: middle; margin-right: 6px; }
  @media (max-width: 900px) { .controls, .controls3, .grid2, .grid2eq { grid-template-columns: 1fr; } }
</style>
</head>
<body>
<header>
  <div>
    <h1>Spectra-Axiom <span class="badge b-info">v4.1.0 Full-Platform</span> <span class="badge b-lab">C11 ABI 10400 • /api/v1</span></h1>
    <span data-i18n="hdrSub">Lõi Vật lý C11/WASM ABI 10400 • Dual-Space strict_99 Conformal • 69 Hình mẫu / 43 Họ • Lọc màng NC • Field Optics • Golden-Lot • 6 Thước đo Quy trình • 15 MCP Tools</span>
  </div>
  <div style="display:flex; gap:8px; flex-wrap:wrap; align-items:center;">
    <select id="langSelect" class="lang-select" aria-label="Language" onchange="applyGuiLanguage(this.value)">
      <option value="vi">Tiếng Việt</option>
      <option value="en">English</option>
      <option value="ja">日本語</option>
      <option value="zh">中文 (简体)</option>
    </select>
    <button class="btn sec" data-i18n="btnDemo" onclick="runDemo()">Chạy 3 mẫu Demo</button>
    <button class="btn teal" data-i18n="btnBuildBasis" onclick="document.getElementById('buildBasisInput').click()">Tạo &amp; Kiểm toán Basis QC (.0 → .json)</button>
    <input type="file" id="buildBasisInput" multiple style="display:none" />
    <button class="btn sec" data-i18n="btnExportCsv" onclick="exportCSV()" id="btnExport" disabled>Xuất CSV</button>
    <button class="btn navy" data-i18n="btnExport8D" onclick="open8DModal('single')" id="btn8DSingle" disabled>Xuất Báo cáo 8D (A4)</button>
  </div>
</header>

<nav class="tabs">
  <button class="tab-btn active" data-i18n="tab1" onclick="switchTab('tabSingle', this)">1. Phân tích &amp; Pháp y</button>
  <button class="tab-btn" data-i18n="tab2" onclick="switchTab('tabSub', this)">2. Tách Phổ Keo (A−αB)</button>
  <button class="tab-btn" data-i18n="tab3" onclick="switchTab('tabCmp', this)">3. So sánh A vs B / Ge–Di</button>
  <button class="tab-btn" data-i18n="tab4" onclick="switchTab('tabFolder', this)">4. Quét Kho Công ty</button>
  <button class="tab-btn" data-i18n="tab5" onclick="switchTab('tabKK', this)">5. Giải Méo Pha KK (Mẫu Đen)</button>
  <button class="tab-btn" data-i18n="tab6" onclick="switchTab('tabMCR', this)">6. Tách Mù Đa Điểm MCR-ALS</button>
  <button class="tab-btn" data-i18n="tab7" onclick="switchTab('tabFrontier', this)">7. ⚡ Maxwell–3D–De Novo &amp; FPA</button>
</nav>

<main>
  <!-- ==================== TAB 1: SINGLE SAMPLE & ADVERSARIAL FORENSICS ==================== -->
  <div id="tabSingle" class="tab-pane active">
    <section class="panel first-tab">
      <div id="dropzone" class="dropzone" onclick="document.getElementById('fileInput').click()">
        <strong data-i18n="drop1Title">Kéo &amp; thả một hoặc nhiều tệp Bruker OPUS (.0, .1, .2, .JDX, .SPA, .SPC, .SP, .CSV/.DPT) vào đây</strong>
        <div class="muted" data-i18n="drop1Sub" style="margin-top:4px;">Tự động khử nhiễu SNR thấp, bóc màng lọc Nitrocellulose, triệt hơi nước khí quyển, bắt bóng âm tinh thể bẩn, méo tán sắc Carbon Black và phổ phẳng kim loại</div>
        <input type="file" id="fileInput" multiple style="display:none" />
      </div>
      <div class="controls" style="margin-top:14px;">
        <div>
          <label data-i18n="lblModality">Đầu đo / Tinh thể (Crystal Profile)</label>
          <select id="modalitySelect">
            <option value="auto" data-i18n="modAuto" selected>Tự động nhận diện (Auto)</option>
            <option value="diamond_atr" data-i18n="modDi">Kim cương — Diamond ATR (n=2.40, khóa 1900–2235)</option>
            <option value="ge_atr" data-i18n="modGe">Germanium — Ge ATR (n=4.00, mở C≡N &amp; N=C=O, mẫu đen)</option>
            <option value="znse_atr" data-i18n="modZnse">ZnSe ATR (n=2.40, cắt &lt;650 cm⁻¹)</option>
            <option value="micro_mct" data-i18n="modMct">Kính hiển vi Micro-FTIR (MCT, cắt &lt;650)</option>
            <option value="transmission" data-i18n="modTrans">Truyền qua / Cell nén kim cương (Transmission)</option>
          </select>
        </div>
        <div>
          <label data-i18n="lblSignalMode">Bảo vệ Vi mẫu &amp; Lọc màng NC (v4.0)</label>
          <select id="signalModeSelect">
            <option value="auto" data-i18n="sigAuto" selected>Tự động (SNR + Hơi nước + Bóc NC)</option>
            <option value="micro" data-i18n="sigMicro">Vi mẫu siêu nhỏ (Mie + Hơi nước + Bóc NC)</option>
            <option value="raw" data-i18n="sigRaw">Phổ thô (Tắt lọc nhiễu &amp; bóc NC)</option>
          </select>
        </div>
        <div>
          <label>Hồ sơ Độ chính xác (v4.0 Conformal)</label>
          <select id="precisionProfileSelect">
            <option value="strict_99" selected>strict_99 (Mặc định ≥99%)</option>
            <option value="consensus">consensus (Cân bằng)</option>
          </select>
        </div>
        <div>
          <label data-i18n="lblBom">BOM kỳ vọng (Hậu kiểm) &amp; Harrick</label>
          <div style="display:flex; gap:6px;">
            <input type="text" id="bomInput" data-i18n-placeholder="bomPh" placeholder="vd: polyolefin, silicate_mineral" />
            <select id="tiltSelect" style="width:110px;">
              <option value="false" data-i18n="harrickOff" selected>Harrick: Tắt</option>
              <option value="true" data-i18n="harrickOn">Harrick: Bật</option>
            </select>
          </div>
        </div>
        <div>
          <button class="btn" data-i18n="btnLoadBasis" onclick="document.getElementById('basisInput').click()">Nạp Basis (.json)</button>
          <input type="file" id="basisInput" accept=".json" style="display:none" />
        </div>
        <div>
          <button class="btn sec" data-i18n="btnResetBasis" onclick="resetPhysicsBasis()">Về cơ sở vật lý</button>
        </div>
      </div>
      <div id="statusBar" class="row-meta" data-i18n-html="statusDefault">Cơ sở đang dùng: <strong>Cơ sở vật lý chuẩn v4.0 (68 hình mẫu / 43 họ không cần thư viện)</strong></div>
      <div id="basisAuditBox" class="audit-box"></div>
    </section>

    <section class="panel" id="resultPanel" style="display:none;">
      <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:8px;">
        <div>
          <strong id="sampleTitle" style="font-size:16px;">-</strong>
          <div id="samplePlainVi" class="vi-headline"></div>
          <div id="sampleMeta" class="row-meta"></div>
        </div>
        <div id="headlineBadges"></div>
      </div>

      <div style="margin-top:14px;">
        <svg id="specSvg" viewBox="0 0 1000 300"></svg>
        <div class="row-meta">
          <span><strong style="color:#1e3a8a;">━</strong> <span data-i18n="legObs">Phổ toàn dải đã khử nền (arPLS)</span></span>
          <span><strong style="color:#059669;">┅</strong> <span data-i18n="legFit">Khớp Stage 3 (Shift-Elastic Fit)</span></span>
          <span><strong style="color:#dc2626;">━</strong> <span data-i18n="legRes">Phần dư dương r_C (Tạp nhiễm mở)</span></span>
          <span><strong style="color:#94a3b8;">█</strong> <span data-i18n="legMask">Vùng mặt nạ (CO₂ / Diamond ATR)</span></span>
        </div>
      </div>

      <!-- Stage 5 Expert Epistemic Protocol & 4-Way Self-Falsification Panel (v0.7) -->
      <div class="axiom-box" id="epistemicPanel" style="display:none; border-left:4px solid #0f766e; background:#f0fdfa;">
        <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:8px;">
          <div>
            <span class="badge b-lab" data-i18n="epBadge">Stage 5 • Giao thức Chuyên gia Tự kiểm chứng (v1.0)</span>
            <span id="epTierBadge" style="margin-left:6px;"></span>
            <span id="epRelBadge" style="margin-left:4px;"></span>
            <span id="epSelfErrBadge" style="margin-left:4px;"></span>
          </div>
          <div id="epFragBadge"></div>
        </div>
        <div id="epVerdictLabel" style="font-size:15px; font-weight:700; color:#0f172a; margin-top:6px;">-</div>
        <div id="epAbstainNote" class="muted" style="margin-top:3px;"></div>
        <div id="epFalsificationGrid" class="axiom-grid" style="margin-top:8px;"></div>
        <div class="grid2eq" style="margin-top:10px;">
          <div class="forensics-box" style="background:#ffffff;">
            <strong style="font-size:12.5px;" data-i18n="epElimTitle">Đã loại vì Số đo (Popperian Elimination)</strong>
            <ul id="epElimList" style="margin:6px 0 0 16px; padding:0; font-size:12px; line-height:1.45;"></ul>
          </div>
          <div class="forensics-box" style="background:#ffffff;">
            <strong style="font-size:12.5px;" data-i18n="epNextTitle">Vùng mù Đầu đo &amp; Cần thử gì tiếp theo</strong>
            <ul id="epNextList" style="margin:6px 0 0 16px; padding:0; font-size:12px; line-height:1.45;"></ul>
          </div>
        </div>
      </div>

      <!-- Stage 2.5 First-Principles Spectroscopic Axiom Lab Panel -->
      <div class="axiom-box" id="axiomPanel">
        <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:8px;">
          <div>
            <span class="badge b-lab" data-i18n="axBadge">Stage 2.5 • Tiên đề Hóa lý Không Thư viện</span>
            <strong id="deNovoFamilyVi" style="font-size:15px; margin-left:8px; color:#1e3a8a;">-</strong>
            <span id="deNovoFamily" class="muted" style="margin-left:6px;"></span>
          </div>
          <div id="processAlerts"></div>
        </div>
        <div id="deNovoRoleVi" style="font-size:12px; color:#0f766e; margin-top:4px; font-weight:600;"></div>
        <div id="deNovoExp" class="muted" style="margin-top:3px;"></div>
        <div class="axiom-grid" id="axiomKpis"></div>
        <div id="axiomSignals" class="row-meta" style="margin-top:8px;"></div>
      </div>

      <!-- Stage 1.5 Adversarial Forensics & Full-Spectrum Microstructure -->
      <div class="grid2eq">
        <div class="forensics-box" id="forensicsBox">
          <div style="display:flex; justify-content:space-between; align-items:center; gap:8px; flex-wrap:wrap;">
            <strong style="font-size:13px;" data-i18n="forTitle">Pháp y Quang học &amp; Đánh chặn Bẫy đo (v0.5)</strong>
            <span id="forensicsBadge"></span>
          </div>
          <div id="forensicsMeta" class="row-meta"></div>
          <div id="adversarialBadges" class="row-meta"></div>
          <div id="crystalGuidance" class="guidance-box" style="display:none;"></div>
          <div id="forensicsWarnings"></div>
        </div>
        <div class="forensics-box" id="microBox">
          <div style="display:flex; justify-content:space-between; align-items:center; gap:8px;">
            <strong style="font-size:13px;" data-i18n="microTitle">Khai thác Toàn phổ 500–3800 cm⁻¹ &amp; Vi cấu trúc</strong>
            <span id="microBadge"></span>
          </div>
          <div id="microMeta" class="row-meta"></div>
          <div id="microList"></div>
        </div>
      </div>

      <div class="grid2" style="margin-top:16px;">
        <div>
          <h3 style="margin:0 0 6px; font-size:14px;" data-i18n="unmixTitle">Phân tách Hỗn hợp Đàn hồi Dịch đỉnh (Stage 3–4)</h3>
          <div id="decisionSummary" style="font-size:13px; line-height:1.5;"></div>
          <table id="compTable">
            <thead><tr><th data-i18n="thMat">Vật liệu (Song ngữ công nghiệp)</th><th data-i18n="thWeight">Tỷ trọng</th><th data-i18n="thShift">Dịch δ</th><th>ΔR²</th><th data-i18n="thReason">Cơ sở chọn</th></tr></thead>
            <tbody></tbody>
          </table>
        </div>
        <div>
          <h3 style="margin:0 0 6px; font-size:14px;" data-i18n="l1Title">Chứng cứ Nhóm chức Cấp 1 (Mask-Aware)</h3>
          <table id="l1Table">
            <thead><tr><th data-i18n="thGroup">Nhóm chức</th><th data-i18n="thStatus">Trạng thái</th><th data-i18n="thConf">Tin cậy</th><th data-i18n="thPeaks">Đỉnh (cm⁻¹)</th></tr></thead>
            <tbody></tbody>
          </table>
        </div>
      </div>

      <div id="batchContainer" style="margin-top:16px; display:none;">
        <h3 style="margin:0 0 6px; font-size:14px;" data-i18n="batchTitle">Danh sách Lô đã phân tích (Nhấn dòng để xem chi tiết)</h3>
        <table id="batchTable">
          <thead><tr><th data-i18n="thFile">Tệp</th><th data-i18n="thLevel">Cấp kết luận</th><th data-i18n="thMeasQ">Chất lượng đo</th><th>SNR</th><th>R²</th><th data-i18n="thPlain">Tên công nghiệp / Cấu tử</th><th data-i18n="thProc">Trạng thái quy trình</th></tr></thead>
          <tbody></tbody>
        </table>
      </div>
    </section>
  </div>

  <!-- ==================== TAB 2: SPECTRAL SUBTRACTION (A - alpha * B) ==================== -->
  <div id="tabSub" class="tab-pane">
    <section class="panel">
      <strong style="font-size:15px;" data-i18n="subTitle">Tách Phổ Keo / Nền chuẩn khỏi Mẫu hỗn hợp (R = A − α·B(ν+δ))</strong>
      <div class="muted" data-i18n="subDesc" style="margin-top:4px;">Dùng khi dị vật bị dính keo hoặc lẫn nhựa nền nhưng bạn có sẵn phổ keo/nhựa gốc B. Hệ thống tự tối ưu hệ số α + dịch đỉnh ±6 cm⁻¹, chống trừ âm quá tay và tự động nhận diện phổ phần dư R.</div>
      <div class="grid2eq" style="margin-top:14px;">
        <div>
          <label data-i18n="subLblA">1. Mẫu hỗn hợp bị lẫn keo / dị vật (Mẫu A)</label>
          <div id="subDropA" class="dropzone mini" onclick="document.getElementById('subFileA').click()">
            <strong id="subLabelA" data-i18n="subPickA">Chọn tệp Mẫu A (.0 / .1 / .JDX)</strong>
            <input type="file" id="subFileA" style="display:none" />
          </div>
          <select id="subModA" style="margin-top:6px;">
            <option value="auto" data-i18n="modAAuto" selected>Đầu đo Mẫu A: Tự động</option>
            <option value="diamond_atr">Diamond ATR</option>
            <option value="ge_atr">Germanium (Ge ATR)</option>
            <option value="micro_mct">Micro-FTIR (MCT)</option>
            <option value="transmission" data-i18n="modTransShort">Truyền qua</option>
          </select>
        </div>
        <div>
          <label data-i18n="subLblB">2. Keo gốc / Nhựa nền muốn trừ bỏ (Mẫu B)</label>
          <div id="subDropB" class="dropzone mini" onclick="document.getElementById('subFileB').click()">
            <strong id="subLabelB" data-i18n="subPickB">Chọn tệp Keo/Nền gốc B (.0 / .1 / .JDX)</strong>
            <input type="file" id="subFileB" style="display:none" />
          </div>
          <select id="subModB" style="margin-top:6px;">
            <option value="auto" data-i18n="modBAuto" selected>Đầu đo Mẫu B: Tự động</option>
            <option value="diamond_atr">Diamond ATR</option>
            <option value="ge_atr">Germanium (Ge ATR)</option>
            <option value="micro_mct">Micro-FTIR (MCT)</option>
            <option value="transmission" data-i18n="modTransShort">Truyền qua</option>
          </select>
        </div>
      </div>

      <div class="controls3" style="margin-top:14px;">
        <div>
          <label><span data-i18n="subAlphaLbl">Hệ số trừ α:</span> <strong id="alphaValLbl" data-i18n="subAlphaAuto">Tự động tối ưu</strong></label>
          <input type="range" id="alphaSlider" min="0" max="2.5" step="0.02" value="0.50" oninput="onAlphaSlide(this.value)" />
          <div class="muted" data-i18n="subAlphaHint">Kéo thanh trượt để chỉnh tay trực tiếp hoặc bấm "Tự động tối ưu"</div>
        </div>
        <div>
          <label data-i18n="subHarrickLbl">Hiệu chỉnh chéo đầu đo (ATR ↔ Truyền qua)</label>
          <select id="subHarrick">
            <option value="true" data-i18n="subHarrickOn" selected>Bật chuẩn hóa quang học Harrick (1/ν)</option>
            <option value="false" data-i18n="subHarrickOff">Tắt</option>
          </select>
        </div>
        <div style="display:flex; gap:8px; flex-wrap:wrap;">
          <button class="btn" data-i18n="btnRunSub" onclick="runSubtraction(null)" id="btnRunSub" disabled>Tách phổ Tự động (Auto α)</button>
          <button class="btn teal" data-i18n="btnInspectRes" onclick="inspectResidualInTab1()" id="btnInspectRes" disabled>Mở phổ R ở Tab 1</button>
          <button class="btn navy" data-i18n="btn8DShort" onclick="open8DModal('subtract')" id="btn8DSub" disabled>Xuất 8D (A4)</button>
        </div>
      </div>
    </section>

    <section class="panel" id="subResultPanel" style="display:none;">
      <div id="subSummaryBox" class="verdict-box" style="background:#f8faff; border-color:#c7d2fe;"></div>
      <div class="axiom-grid" id="subKpis"></div>
      <div style="margin-top:12px;">
        <svg id="subSvg" viewBox="0 0 1000 300"></svg>
        <div class="row-meta">
          <span><strong style="color:#1e3a8a;">━</strong> <span data-i18n="subLegA">Mẫu hỗn hợp gốc A</span></span>
          <span><strong style="color:#64748b;">┅</strong> <span data-i18n="subLegB">Keo/Nền gốc α·B(ν+δ)</span></span>
          <span><strong style="color:#dc2626;">━</strong> <span data-i18n="subLegR">Phổ Dị vật Phần dư R = A − α·B (đường 0 nét chấm)</span></span>
        </div>
      </div>
      <div class="grid2" style="margin-top:14px;">
        <div>
          <h3 style="margin:0 0 6px; font-size:14px;" data-i18n="subResTitle">Kết quả Tự động Giải mã Phổ Dị vật R</h3>
          <div id="subResidualDecode" style="font-size:13px; line-height:1.55;"></div>
        </div>
        <div>
          <h3 style="margin:0 0 6px; font-size:14px;" data-i18n="subPksTitle">Các Đỉnh Dị vật Nổi bật trong Phần dư R</h3>
          <table id="subPeakTable">
            <thead><tr><th data-i18n="thWn">Số sóng (cm⁻¹)</th><th data-i18n="thInt">Cường độ</th><th data-i18n="thChemHint">Gợi ý hóa học</th></tr></thead>
            <tbody></tbody>
          </table>
        </div>
      </div>
    </section>
  </div>

  <!-- ==================== TAB 3: A vs B & DUAL-CRYSTAL Ge vs Di ==================== -->
  <div id="tabCmp" class="tab-pane">
    <section class="panel">
      <strong style="font-size:15px;" data-i18n="cmpTitle">So sánh Công thức Lô A vs B &amp; Phân tầng Chiều sâu Ge (~0.65 µm) vs Di (~2.0 µm)</strong>
      <div class="muted" data-i18n="cmpDesc" style="margin-top:4px;">Không chỉ tính điểm tương đồng Cosine: hệ thống kết hợp Đạo hàm bậc 1 (chống lệch nền), vùng vân tay và Kiểm toán Trôi lô (độ đóng rắn SGA, nở sáp WAX+, lão hóa carbonyl, kết tinh PET). Chọn 1 mẫu Ge ATR và 1 mẫu Diamond ATR để kích hoạt chế độ soi lớp phủ bề mặt vs lõi!</div>
      <div class="grid2eq" style="margin-top:14px;">
        <div>
          <label data-i18n="cmpLblA">Mẫu A (Lô cần kiểm tra / hoặc mẫu đo đầu Ge lớp mặt)</label>
          <div id="cmpDropA" class="dropzone mini" onclick="document.getElementById('cmpFileA').click()">
            <strong id="cmpLabelA" data-i18n="cmpPickA">Chọn tệp Mẫu A (.0 / .1 / .JDX)</strong>
            <input type="file" id="cmpFileA" style="display:none" />
          </div>
          <select id="cmpModA" style="margin-top:6px;">
            <option value="auto" data-i18n="modAAuto" selected>Đầu đo Mẫu A: Tự động</option>
            <option value="ge_atr">Germanium — Ge ATR (~0.65 µm)</option>
            <option value="diamond_atr">Diamond ATR (~2.0 µm)</option>
            <option value="micro_mct">Micro-FTIR (MCT)</option>
            <option value="transmission" data-i18n="modTransShort">Truyền qua</option>
          </select>
        </div>
        <div>
          <label data-i18n="cmpLblB">Mẫu B (Mẫu chuẩn công ty / hoặc mẫu đo đầu Di lớp sâu)</label>
          <div id="cmpDropB" class="dropzone mini" onclick="document.getElementById('cmpFileB').click()">
            <strong id="cmpLabelB" data-i18n="cmpPickB">Chọn tệp Mẫu B (.0 / .1 / .JDX)</strong>
            <input type="file" id="cmpFileB" style="display:none" />
          </div>
          <select id="cmpModB" style="margin-top:6px;">
            <option value="auto" data-i18n="modBAuto" selected>Đầu đo Mẫu B: Tự động</option>
            <option value="diamond_atr">Diamond ATR (~2.0 µm)</option>
            <option value="ge_atr">Germanium — Ge ATR (~0.65 µm)</option>
            <option value="micro_mct">Micro-FTIR (MCT)</option>
            <option value="transmission" data-i18n="modTransShort">Truyền qua</option>
          </select>
        </div>
      </div>
      <div style="margin-top:12px; display:flex; gap:10px; align-items:center; flex-wrap:wrap;">
        <button class="btn" data-i18n="btnRunCmp" onclick="runComparison()" id="btnRunCmp" disabled>Chạy So sánh Sâu A vs B</button>
        <button class="btn navy" data-i18n="btn8DShort" onclick="open8DModal('compare')" id="btn8DCmp" disabled>Xuất 8D (A4)</button>
        <span class="muted" id="cmpHint" data-i18n="cmpHint">Chọn đủ 2 tệp A và B để so sánh</span>
      </div>
    </section>

    <section class="panel" id="cmpResultPanel" style="display:none;">
      <div id="cmpVerdictBox" class="verdict-box"></div>
      <div class="axiom-grid" id="cmpKpis"></div>
      <div id="cmpDriftBox" class="guidance-box" style="display:none; background:#fffbeb; border-color:#fcd34d; color:#92400e;"></div>
      <div style="margin-top:12px;">
        <svg id="cmpSvg" viewBox="0 0 1000 300"></svg>
        <div class="row-meta">
          <span><strong style="color:#1e3a8a;">━</strong> <span data-i18n="cmpLegA">Phổ A (chuẩn hóa)</span></span>
          <span><strong style="color:#0f766e;">┅</strong> <span data-i18n="cmpLegB">Phổ B (đã căn dịch đỉnh δ)</span></span>
          <span><strong style="color:#dc2626;">━</strong> <span data-i18n="cmpLegD">Hiệu phổ (A − B) phóng đại xung quanh trục 0</span></span>
        </div>
      </div>
      <div class="grid2eq" style="margin-top:14px;">
        <div>
          <h3 style="margin:0 0 6px; font-size:14px;" data-i18n="cmpExA">Đỉnh vượt trội ở Mẫu A (+A)</h3>
          <table id="cmpTableA">
            <thead><tr><th data-i18n="thWn">Số sóng (cm⁻¹)</th><th data-i18n="thDiff">Chênh lệch</th><th data-i18n="thChemMean">Ý nghĩa hóa học</th></tr></thead>
            <tbody></tbody>
          </table>
        </div>
        <div>
          <h3 style="margin:0 0 6px; font-size:14px;" data-i18n="cmpExB">Đỉnh vượt trội ở Mẫu B (+B)</h3>
          <table id="cmpTableB">
            <thead><tr><th data-i18n="thWn">Số sóng (cm⁻¹)</th><th data-i18n="thDiff">Chênh lệch</th><th data-i18n="thChemMean">Ý nghĩa hóa học</th></tr></thead>
            <tbody></tbody>
          </table>
        </div>
      </div>
    </section>
  </div>

  <!-- ==================== TAB 4: OFFLINE COMPANY FOLDER MATCHER ==================== -->
  <div id="tabFolder" class="tab-pane">
    <section class="panel">
      <strong style="font-size:15px;" data-i18n="fldTitle">Quét Đối chiếu Thư mục Phổ Chuẩn Nội bộ Công ty (100% Offline)</strong>
      <div class="muted" data-i18n="fldDesc" style="margin-top:4px;">Chỉ cần trỏ vào thư mục chứa kho tệp .0/.1/.2/.JDX của công ty (keo, nhựa, dầu, cao su...) trên ổ cứng. Hệ thống tự đánh chỉ mục nội bộ trong RAM (lần sau tìm &lt; 1 giây), không cần xuất thư viện thương mại, không gửi dữ liệu ra internet.</div>
      <div class="grid2eq" style="margin-top:14px;">
        <div>
          <label data-i18n="fldLblQ">1. Mẫu cần đối chiếu (Query Sample)</label>
          <div id="fldDropQ" class="dropzone mini" onclick="document.getElementById('fldFileQ').click()">
            <strong id="fldLabelQ" data-i18n="fldPickQ">Chọn tệp mẫu cần tìm (.0 / .1 / .JDX)</strong>
            <input type="file" id="fldFileQ" style="display:none" />
          </div>
        </div>
        <div>
          <label data-i18n="fldLblPath">2. Đường dẫn Thư mục Chuẩn trên máy tính (vd: D:\FTIR_Standards)</label>
          <input type="text" id="folderPathInput" placeholder="D:\QC_Lab\Company_FTIR_Standards" />
          <div style="display:flex; gap:8px; margin-top:8px; align-items:center;">
            <select id="folderTopK" style="width:120px;">
              <option value="8" selected>Top 8</option>
              <option value="15">Top 15</option>
              <option value="25">Top 25</option>
            </select>
            <button class="btn" data-i18n="btnRunFld" onclick="runFolderSearch()" id="btnRunFolder" disabled>Quét Thư mục trên ổ cứng</button>
            <button class="btn teal" data-i18n="btnAuditFld" onclick="runFolderAudit()" id="btnAuditFolder">Kiểm toán Vệ sinh Kho (v1.0)</button>
          </div>
          <div class="muted" data-i18n="fldTip" style="margin-top:6px;">Mẹo: Copy đường dẫn thư mục rồi dán vào ô trên. Nút "Kiểm toán Vệ sinh Kho" không cần chọn mẫu Query — tự động bắt tệp gán sai thư mục, OOD, hỗn hợp, trùng lặp và lỗi cắt MCT 650 cm⁻¹.</div>
        </div>
      </div>
      <div id="folderStatus" class="row-meta" style="margin-top:8px;"></div>
    </section>

    <section class="panel" id="folderAuditPanel" style="display:none;">
      <div id="folderAuditSummary" class="verdict-box" style="background:#f0fdfa; border-color:#99f6e4;"></div>
      <div class="axiom-grid" id="folderAuditKpis"></div>
      <h3 style="margin:12px 0 6px; font-size:14px;" data-i18n="fldAuditTitle">Danh sách Cảnh báo Vệ sinh Kho phổ (Stage 5.3 Auditor)</h3>
      <table id="folderAuditTable">
        <thead><tr><th data-i18n="thSev">Mức độ</th><th data-i18n="thIssue">Loại lỗi</th><th data-i18n="thSample">Tệp mẫu</th><th data-i18n="thFolderExp">Thư mục (Kỳ vọng)</th><th data-i18n="thPhysVerdict">Kết luận Vật lý</th><th data-i18n="thExplAction">Giải thích &amp; Đề xuất</th></tr></thead>
        <tbody></tbody>
      </table>
    </section>

    <section class="panel" id="folderResultPanel" style="display:none;">
      <h3 style="margin:0 0 6px; font-size:14px;" data-i18n="fldResTitle">Kết quả Xếp hạng Tương đồng (Hybrid = 45% Cosine + 40% Đạo hàm 1 + 15% Vân tay)</h3>
      <table id="folderTable">
        <thead><tr><th data-i18n="thRank">Hạng</th><th data-i18n="thRefFile">Tên tệp công ty</th><th data-i18n="thPlainShort">Tên công nghiệp</th><th data-i18n="thHybrid">Điểm lai</th><th>Cosine</th><th data-i18n="thD1">Đạo hàm 1</th><th data-i18n="thFp">Vân tay</th><th data-i18n="thShift">Dịch δ</th><th data-i18n="thMod">Đầu đo</th></tr></thead>
        <tbody></tbody>
      </table>
    </section>
  </div>

  <!-- ==================== TAB 5: KRAMERS-KRONIG DISPERSION PHASE RECOVERY ==================== -->
  <div id="tabKK" class="tab-pane">
    <section class="panel">
      <strong style="font-size:15px;" data-i18n="kkTitle">Giải Méo Pha Tán Sắc Kramers–Kronig (Phổ Mẫu Đen Carbon Black / Chiết suất cao / Phản xạ gương)</strong>
      <div class="muted" data-i18n="kkDesc" style="margin-top:4px;">Khi đo cao su đen, keo đen hoặc màng phản xạ bằng đầu kim cương (không có đầu Ge), tán sắc dị thường gây hõm âm phía số sóng cao và làm lệch đỉnh hấp thụ về phía số sóng thấp. Hệ thống xoay pha ngược giải tích Hilbert z(ν) = y + i·H[y] để phục hồi đỉnh hấp thụ chuẩn và tự động khóa bảo vệ nếu phổ gốc đã sạch.</div>
      <div class="grid2eq" style="margin-top:14px;">
        <div>
          <label data-i18n="kkLblFile">Tệp phổ bị méo tán sắc / mẫu đen (.0 / .1 / .JDX)</label>
          <div id="kkDrop" class="dropzone mini" onclick="document.getElementById('kkFile').click()">
            <strong id="kkLabel" data-i18n="kkPick">Chọn tệp phổ mẫu đen / phản xạ cần giải méo pha</strong>
            <input type="file" id="kkFile" style="display:none" />
          </div>
        </div>
        <div>
          <label><span data-i18n="kkPhiLbl">Góc xoay pha φ:</span> <strong id="kkPhiLbl" data-i18n="kkPhiAuto">Tự động tối ưu (Auto KK)</strong></label>
          <input type="range" id="kkPhiSlider" min="-65" max="65" step="0.5" value="0" oninput="onPhiSlide(this.value)" />
          <div class="muted" data-i18n="kkSliderHint">Kéo thanh trượt để quan sát triệt cánh âm trực tiếp hoặc bấm "Tự động giải méo pha".</div>
          <div style="display:flex; gap:8px; margin-top:10px; flex-wrap:wrap;">
            <button class="btn" data-i18n="btnRunKK" onclick="runKK(null)" id="btnRunKK" disabled>Tự động Giải méo pha (Auto φ*)</button>
            <button class="btn teal" data-i18n="btnInspectKK" onclick="inspectKKInTab1()" id="btnInspectKK" disabled>Mở phổ đã khôi phục ở Tab 1</button>
            <button class="btn navy" data-i18n="btn8DShort" onclick="open8DModal('kk')" id="btn8DKK" disabled>Xuất 8D (A4)</button>
          </div>
        </div>
      </div>
    </section>

    <section class="panel" id="kkResultPanel" style="display:none;">
      <div id="kkSummaryBox" class="verdict-box" style="background:#f8faff; border-color:#c7d2fe;"></div>
      <div class="axiom-grid" id="kkKpis"></div>
      <div style="margin-top:12px;">
        <svg id="kkSvg" viewBox="0 0 1000 300"></svg>
        <div class="row-meta">
          <span><strong style="color:#64748b;">┅</strong> <span data-i18n="kkLegBefore">Phổ gốc trước giải méo (có cánh âm tán sắc)</span></span>
          <span><strong style="color:#1e3a8a;">━</strong> <span data-i18n="kkLegAfter">Phổ hấp thụ thuần sau xoay pha Kramers–Kronig</span></span>
        </div>
      </div>
      <div id="kkDecodeBox" class="axiom-box" style="margin-top:14px;"></div>
    </section>
  </div>

  <!-- ==================== TAB 6: BLIND MULTI-POINT MCR-ALS UNMIXING ==================== -->
  <div id="tabMCR" class="tab-pane">
    <section class="panel">
      <strong style="font-size:15px;" data-i18n="mcrTitle">Tách Mù Đa Điểm MCR-ALS (Phân tách Hỗn hợp Keo + Dị vật KHÔNG cần phổ Keo gốc B)</strong>
      <div class="muted" data-i18n="mcrDesc" style="margin-top:4px;">Khi không có mẫu keo thuần B để trừ phổ, hãy đo 2 đến 12 điểm không gian dọc theo vết lỗi (vùng ít dị vật → rìa → tâm dị vật). Động cơ SIMPLISMA + MCR-ALS không âm tự phân giải phổ thuần S của từng chất và bản đồ nồng độ C tại từng điểm đo, kèm cảnh báo đồng tuyến SVD.</div>
      <div class="grid2eq" style="margin-top:14px;">
        <div>
          <label data-i18n="mcrLblFiles">Chọn đồng thời ≥ 2 tệp phổ tại các điểm đo khác nhau trên cùng mẫu lỗi</label>
          <div id="mcrDrop" class="dropzone mini" onclick="document.getElementById('mcrFiles').click()">
            <strong id="mcrLabel" data-i18n="mcrPick">Kéo thả hoặc bấm chọn ≥ 2 tệp phổ điểm đo (.0 / .1 / .JDX)</strong>
            <input type="file" id="mcrFiles" multiple style="display:none" />
          </div>
        </div>
        <div>
          <label data-i18n="mcrLblK">Số cấu tử thuần mục tiêu (K)</label>
          <select id="mcrNumComp">
            <option value="auto" data-i18n="mcrKAuto" selected>Tự động ước lượng hạng SVD (Auto 2–3 cấu tử)</option>
            <option value="2" data-i18n="mcrK2">2 cấu tử thuần (vd: Keo nền + Dị vật)</option>
            <option value="3" data-i18n="mcrK3">3 cấu tử thuần (vd: Nhựa + Chất độn + Dị vật)</option>
            <option value="4" data-i18n="mcrK4">4 cấu tử thuần (hỗn hợp phức tạp)</option>
          </select>
          <div style="display:flex; gap:8px; margin-top:10px; flex-wrap:wrap;">
            <button class="btn" data-i18n="btnRunMCR" onclick="runMCR()" id="btnRunMCR" disabled>Chạy Tách Mù MCR-ALS</button>
            <button class="btn navy" data-i18n="btn8DShort" onclick="open8DModal('mcr')" id="btn8DMCR" disabled>Xuất 8D (A4)</button>
          </div>
          <div id="mcrStatus" class="muted" data-i18n="mcrStatusInit" style="margin-top:6px;">Chọn ít nhất 2 tệp điểm đo để kích hoạt.</div>
        </div>
      </div>
    </section>

    <section class="panel" id="mcrResultPanel" style="display:none;">
      <div id="mcrSummaryBox" class="verdict-box"></div>
      <div class="axiom-grid" id="mcrKpis"></div>
      <div style="margin-top:12px;">
        <svg id="mcrSvg" viewBox="0 0 1000 300"></svg>
        <div id="mcrLegend" class="row-meta"></div>
      </div>
      <div class="grid2eq" style="margin-top:14px;">
        <div>
          <h3 style="margin:0 0 6px; font-size:14px;" data-i18n="mcrSpecTitle">Định danh Hóa học từng Cấu tử Tách mù (Pure Spectra S)</h3>
          <table id="mcrCompTable">
            <thead><tr><th data-i18n="thComp">Cấu tử</th><th data-i18n="thPlainShort">Định danh công nghiệp</th><th>R²</th><th data-i18n="thMainPks">Đỉnh chính (cm⁻¹)</th></tr></thead>
            <tbody></tbody>
          </table>
        </div>
        <div>
          <h3 style="margin:0 0 6px; font-size:14px;" data-i18n="mcrConcTitle">Bản đồ Tỷ trọng theo Điểm đo (Concentration Map C)</h3>
          <table id="mcrConcTable">
            <thead><tr><th data-i18n="thSpot">Điểm đo</th><th data-i18n="thDist">Phân bố cấu tử</th></tr></thead>
            <tbody></tbody>
          </table>
        </div>
      </div>
    </section>
  </div>

  <!-- ==================== TAB 7: MAXWELL-FRESNEL, 3D MICROTOME, DE NOVO & FPA (v1.0.0) ==================== -->
  <div id="tabFrontier" class="tab-pane">
    <section class="panel first-tab">
      <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:8px;">
        <div>
          <strong style="font-size:15px; color:#1e3a8a;" data-i18n="frTitle">⚡ Lõi Vật lý C11 v1.1.0 — Maxwell–Fresnel (n, k, LO/TO), Cắt lớp 3D Abeles, De Novo Wilson-GF &amp; Siêu phổ FPA</strong>
          <div id="nativeBackendBadge" class="muted" style="margin-top:3px;">Đang kiểm tra backend tính toán C11/NumPy...</div>
        </div>
        <div style="display:flex; gap:8px; flex-wrap:wrap;">
          <button class="btn" data-i18n="btnRunMicro" onclick="runFrontierMicrotome()">Chạy Cắt lớp 3D Abeles</button>
          <button class="btn teal" data-i18n="btnRunFpa" onclick="runFrontierFPA()">Chạy Bản đồ Siêu phổ FPA 64×64</button>
        </div>
      </div>

      <div class="grid2eq" style="margin-top:14px;">
        <div class="forensics-box" style="margin-top:0;">
          <strong style="font-size:13px;" data-i18n="frSec1">1. Nghịch đảo Hằng số Quang học Maxwell–Fresnel &amp; De Novo Wilson-GF</strong>
          <div class="muted" data-i18n="frSec1Desc" style="margin:4px 0 8px;">Nạp tệp phổ ATR (.0/.1/.2/.JDX) để giải ngược trực tiếp n(ν), k(ν), Im(-1/ε) và giả thuyết cấu trúc SMILES ngoài danh mục.</div>
          <div style="display:flex; gap:8px; align-items:center; flex-wrap:wrap;">
            <input type="file" id="frontierFile" />
            <select id="frontierCrystal" style="width:140px;">
              <option value="diamond" selected>Diamond (n=2.417)</option>
              <option value="ge">Germanium (n=4.00)</option>
              <option value="znse">ZnSe (n=2.43)</option>
              <option value="si">Silicon (n=3.42)</option>
            </select>
            <button class="btn" data-i18n="btnRunOptDn" onclick="runFrontierOpticalAndDeNovo()">Giải Maxwell + De Novo</button>
          </div>
          <pre id="frontierOptOut" data-i18n="frOptIdle" style="margin-top:10px; background:#f8fafc; border:1px solid #e2e8f0; border-radius:8px; padding:10px; font-size:12px; max-height:240px; overflow:auto;">Chưa có kết quả. Chọn tệp phổ hoặc chạy Demo bên trên.</pre>
        </div>

        <div class="forensics-box" style="margin-top:0;">
          <strong style="font-size:13px;" data-i18n="frSec2">2. Cắt lớp 3D Virtual Microtome &amp; Bản đồ Pha Siêu phổ FPA (4.096 pixel)</strong>
          <div style="display:flex; gap:10px; align-items:center; margin-top:8px;">
            <label style="font-size:12px;" data-i18n="frLblD">Độ dày màng phủ mô phỏng (µm):</label>
            <input type="number" id="microtomeD" value="0.35" step="0.05" min="0.05" max="3.0" style="width:90px;" />
            <canvas id="fpaCanvas" width="192" height="192" style="border:1px solid #cbd5e1; border-radius:6px; background:#0f172a; margin-left:auto;"></canvas>
          </div>
          <pre id="frontierTomoOut" data-i18n="frTomoIdle" style="margin-top:10px; background:#f8fafc; border:1px solid #e2e8f0; border-radius:8px; padding:10px; font-size:12px; max-height:200px; overflow:auto;">Nhấn "Chạy Cắt lớp 3D Abeles" hoặc "Chạy Bản đồ Siêu phổ FPA 64×64".</pre>
        </div>
      </div>
    </section>
  </div>
</main>

<!-- ==================== 1-CLICK 8D FORENSIC REPORT MODAL ==================== -->
<div id="modal8d" class="modal-backdrop" onclick="if(event.target===this) close8DModal()">
  <div class="modal-card">
    <h3 style="margin:0 0 4px; font-size:16px; color:#1e3a8a;" data-i18n="m8dTitle">Xuất Hồ sơ Báo cáo Pháp y 8D (Khổ A4 — 100% Offline)</h3>
    <div class="muted" id="modal8dSubtitle">Điền thông tin truy xuất lô hàng để đóng dấu SHA-256 và xuất bản in A4 / Lưu PDF.</div>
    <div class="grid2eq" style="margin-top:12px;">
      <div><label data-i18n="m8dCase">Mã hồ sơ 8D (Case ID)</label><input type="text" id="m8dCase" value="8D-FTIR-2026-001" /></div>
      <div><label data-i18n="m8dPart">Tên linh kiện / Mẫu</label><input type="text" id="m8dPart" data-i18n-placeholder="m8dPartPh" placeholder="vd: Màng loa / Keo cổ côn" /></div>
      <div><label data-i18n="m8dLot">Số lô sản xuất (Lot No.)</label><input type="text" id="m8dLot" placeholder="LOT-2612-A" /></div>
      <div><label data-i18n="m8dCust">Khách hàng / Dây chuyền</label><input type="text" id="m8dCust" placeholder="Line Assembly #2" /></div>
    </div>
    <div style="margin-top:10px;"><label data-i18n="m8dAnalyst">Kỹ sư phân tích (Analyst)</label><input type="text" id="m8dAnalyst" value="QC Failure-Analysis Lab" /></div>
    <div style="margin-top:10px;"><label data-i18n="m8dNotes">Ghi chú hiện trường QC (Notes)</label><textarea id="m8dNotes" rows="2" data-i18n-placeholder="m8dNotesPh" placeholder="Mô tả vị trí lỗi, nhận xét hiện trường..."></textarea></div>
    <div style="display:flex; gap:8px; justify-content:flex-end; margin-top:16px;">
      <button class="btn sec" data-i18n="m8dClose" onclick="close8DModal()">Đóng</button>
      <button class="btn teal" data-i18n="m8dDl" onclick="submit8DReport(false)">Tải tệp HTML 8D</button>
      <button class="btn navy" data-i18n="m8dPrint" onclick="submit8DReport(true)">Mở Bản In A4 / Lưu PDF</button>
    </div>
  </div>
</div>

<script>
let currentLang = 'vi';
let batchResults = [];
let currentSingleItem = null;
let subState = { fileA: null, fileB: null, lastRes: null, lastPayload: null };
let cmpState = { fileA: null, fileB: null, lastPayload: null };
let fldState = { fileQ: null, lastSearch: null, lastAudit: null, lastFolder: '' };
let kkState = { file: null, lastPayload: null };
let mcrState = { files: [], lastPayload: null };
let active8DMode = 'single';
let alphaDebounce = null;
let phiDebounce = null;

function escHtml(v) {
  if (v === null || v === undefined) return '';
  return String(v)
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#39;');
}

function csvCell(v) {
  if (v === null || v === undefined) return '';
  let s = String(v);
  if (/^[=+\-@\t\r]/.test(s) && !/^-[0-9]+(\.[0-9]+)?$/.test(s)) {
    s = "'" + s;
  }
  return '"' + s.replace(/"/g, '""') + '"';
}

const FAMILY_I18N = {
  polycarbonate: { en: 'Polycarbonate (PC)', ja: 'ポリカーボネート (PC)', zh: '聚碳酸酯 (PC)' },
  polyimide: { en: 'Polyimide (PI / PEI)', ja: 'ポリイミド (PI / PEI)', zh: '聚酰亚胺 (PI / PEI)' },
  polyester: { en: 'Polyester (PET / PBT)', ja: 'ポリエステル (PET / PBT)', zh: '聚酯 (PET / PBT)' },
  acrylic: { en: 'Acrylic / PMMA / SGA', ja: 'アクリル / PMMA / SGA', zh: '丙烯酸树脂 / PMMA / SGA' },
  polyurethane: { en: 'Polyurethane (PU / TPU)', ja: 'ポリウレタン (PU / TPU)', zh: '聚氨酯 (PU / TPU)' },
  polyamide: { en: 'Polyamide / Nylon (PA)', ja: 'ポリアミド / ナイロン', zh: '聚酰胺 / 尼龙 (PA)' },
  epoxy_phenolic: { en: 'Epoxy / Phenolic', ja: 'エポキシ / フェノール樹脂', zh: '环氧 / 酚醛树脂' },
  polysulfone: { en: 'Polysulfone (PSU / PES)', ja: 'ポリスルホン (PSU / PES)', zh: '聚砜 (PSU / PES)' },
  polyolefin: { en: 'Polyolefin (PE / PP)', ja: 'ポリオレフィン (PE / PP)', zh: '聚烯烃 (PE / PP)' },
  styrenic: { en: 'Styrenic (PS / ABS)', ja: 'スチレン系樹脂 (PS / ABS)', zh: '苯乙烯类 (PS / ABS)' },
  pvc_vinyl: { en: 'PVC (Polyvinyl Chloride)', ja: 'ポリ塩化ビニル (PVC)', zh: '聚氯乙烯 (PVC)' },
  fluoropolymer: { en: 'Fluoropolymer (PTFE)', ja: 'フッ素樹脂 (PTFE)', zh: '含氟聚合物 (PTFE)' },
  silicone_pdms: { en: 'Silicone / PDMS', ja: 'シリコーン / PDMS', zh: '硅油 / 硅胶 (PDMS)' },
  carbonate_caco3: { en: 'Calcium Carbonate (CaCO₃)', ja: '炭酸カルシウム (CaCO₃)', zh: '碳酸钙 (CaCO₃)' },
  silicate_mineral: { en: 'Silicate Mineral (Talc/Mica)', ja: 'ケイ酸塩鉱物 (タルク/マイカ)', zh: '硅酸盐矿物 (滑石/云母)' },
  alumina_hydroxide: { en: 'Metal Hydroxide (ATH/MDH)', ja: '金属水酸化物 (ATH/MDH)', zh: '金属氢氧化物 (ATH/MDH)' },
  cellulose_fiber: { en: 'Cellulose / Paper / Cotton', ja: 'セルロース・紙・綿', zh: '纤维素 / 纸屑 / 棉' },
  lipid_oil: { en: 'Lipid / Triglyceride Oil', ja: '脂質・油脂', zh: '脂质 / 油脂' },
  biological_protein: { en: 'Biological Protein', ja: '生体タンパク質', zh: '生物蛋白' },
  phthalate_plasticizer: { en: 'Phthalate Plasticizer', ja: 'フタル酸エステル可塑剤', zh: '邻苯二甲酸酯增塑剂' },
};

const GUI_I18N = {
  vi: {
    docTitle: 'Spectra-Axiom v1.1.0 — Phòng Lab FTIR Ngoại tuyến (C11/WASM)',
    hdrSub: 'Lõi Vật lý C11/WASM • Nghịch đảo Hằng số Quang học (n, k, LO/TO) • Cắt lớp 3D Abeles • De Novo Wilson-GF • Siêu phổ FPA • 50 Hình mẫu • 9 MCP Tools',
    btnDemo: 'Chạy 3 mẫu Demo', btnBuildBasis: 'Tạo & Kiểm toán Basis QC (.0 → .json)',
    btnExportCsv: 'Xuất CSV', btnExport8D: 'Xuất Báo cáo 8D (A4)', btn8DShort: 'Xuất 8D (A4)',
    tab1: '1. Phân tích & Pháp y', tab2: '2. Tách Phổ Keo (A−αB)', tab3: '3. So sánh A vs B / Ge–Di',
    tab4: '4. Quét Kho Công ty', tab5: '5. Giải Méo Pha KK (Mẫu Đen)', tab6: '6. Tách Mù Đa Điểm MCR-ALS',
    tab7: '7. ⚡ Maxwell–3D–De Novo & FPA',
    drop1Title: 'Kéo & thả một hoặc nhiều tệp Bruker OPUS (.0, .1, .2, .JDX) vào đây',
    drop1Sub: 'Tự động khử nhiễu SNR thấp, triệt hơi nước khí quyển, bắt bóng âm tinh thể bẩn, méo tán sắc Carbon Black và phổ phẳng kim loại',
    lblModality: 'Đầu đo / Tinh thể (Crystal Profile)', modAuto: 'Tự động nhận diện (Auto)',
    modDi: 'Kim cương — Diamond ATR (n=2.40, khóa 1900–2235)', modGe: 'Germanium — Ge ATR (n=4.00, mở C≡N & N=C=O, mẫu đen)',
    modZnse: 'ZnSe ATR (n=2.40, cắt <650 cm⁻¹)', modMct: 'Kính hiển vi Micro-FTIR (MCT, cắt <650)',
    modTrans: 'Truyền qua / Cell nén kim cương (Transmission)', modTransShort: 'Truyền qua',
    lblSignalMode: 'Bảo vệ Vi mẫu & Khử nhiễu (v0.5)', sigAuto: 'Tự động (SNR-Adaptive + Khử hơi nước)',
    sigMicro: 'Vi mẫu siêu nhỏ (Bật lọc Mie + Khử hơi nước)', sigRaw: 'Phổ thô (Tắt tự động lọc nhiễu)',
    lblBom: 'BOM kỳ vọng (Hậu kiểm) & Harrick', bomPh: 'vd: polyolefin, silicate_mineral',
    harrickOff: 'Harrick: Tắt', harrickOn: 'Harrick: Bật',
    btnLoadBasis: 'Nạp Basis (.json)', btnResetBasis: 'Về cơ sở vật lý',
    statusDefault: 'Cơ sở đang dùng: <strong>Cơ sở vật lý chuẩn (18 họ không cần thư viện)</strong>',
    legObs: 'Phổ toàn dải đã khử nền (arPLS)', legFit: 'Khớp Stage 3 (Shift-Elastic Fit)',
    legRes: 'Phần dư dương r_C (Tạp nhiễm mở)', legMask: 'Vùng mặt nạ (CO₂ / Diamond ATR)',
    epBadge: 'Stage 5 • Giao thức Chuyên gia Tự kiểm chứng (v1.0)',
    epElimTitle: 'Đã loại vì Số đo (Popperian Elimination)', epNextTitle: 'Vùng mù Đầu đo & Cần thử gì tiếp theo',
    axBadge: 'Stage 2.5 • Tiên đề Hóa lý Không Thư viện',
    forTitle: 'Pháp y Quang học & Đánh chặn Bẫy đo (v0.5)', microTitle: 'Khai thác Toàn phổ 500–3800 cm⁻¹ & Vi cấu trúc',
    unmixTitle: 'Phân tách Hỗn hợp Đàn hồi Dịch đỉnh (Stage 3–4)', l1Title: 'Chứng cứ Nhóm chức Cấp 1 (Mask-Aware)',
    batchTitle: 'Danh sách Lô đã phân tích (Nhấn dòng để xem chi tiết)',
    thMat: 'Vật liệu (Song ngữ công nghiệp)', thWeight: 'Tỷ trọng', thShift: 'Dịch δ', thReason: 'Cơ sở chọn',
    thGroup: 'Nhóm chức', thStatus: 'Trạng thái', thConf: 'Tin cậy', thPeaks: 'Đỉnh (cm⁻¹)',
    thFile: 'Tệp', thLevel: 'Cấp kết luận', thMeasQ: 'Chất lượng đo', thPlain: 'Tên công nghiệp / Cấu tử', thProc: 'Trạng thái quy trình',
    subTitle: 'Tách Phổ Keo / Nền chuẩn khỏi Mẫu hỗn hợp (R = A − α·B(ν+δ))',
    subDesc: 'Dùng khi dị vật bị dính keo hoặc lẫn nhựa nền nhưng bạn có sẵn phổ keo/nhựa gốc B. Hệ thống tự tối ưu hệ số α + dịch đỉnh ±6 cm⁻¹, chống trừ âm quá tay và tự động nhận diện phổ phần dư R.',
    subLblA: '1. Mẫu hỗn hợp bị lẫn keo / dị vật (Mẫu A)', subPickA: 'Chọn tệp Mẫu A (.0 / .1 / .JDX)',
    subLblB: '2. Keo gốc / Nhựa nền muốn trừ bỏ (Mẫu B)', subPickB: 'Chọn tệp Keo/Nền gốc B (.0 / .1 / .JDX)',
    modAAuto: 'Đầu đo Mẫu A: Tự động', modBAuto: 'Đầu đo Mẫu B: Tự động',
    subAlphaLbl: 'Hệ số trừ α:', subAlphaAuto: 'Tự động tối ưu', subAlphaHint: 'Kéo thanh trượt để chỉnh tay trực tiếp hoặc bấm "Tự động tối ưu"',
    subHarrickLbl: 'Hiệu chỉnh chéo đầu đo (ATR ↔ Truyền qua)', subHarrickOn: 'Bật chuẩn hóa quang học Harrick (1/ν)', subHarrickOff: 'Tắt',
    btnRunSub: 'Tách phổ Tự động (Auto α)', btnInspectRes: 'Mở phổ R ở Tab 1',
    subLegA: 'Mẫu hỗn hợp gốc A', subLegB: 'Keo/Nền gốc α·B(ν+δ)', subLegR: 'Phổ Dị vật Phần dư R = A − α·B (đường 0 nét chấm)',
    subResTitle: 'Kết quả Tự động Giải mã Phổ Dị vật R', subPksTitle: 'Các Đỉnh Dị vật Nổi bật trong Phần dư R',
    thWn: 'Số sóng (cm⁻¹)', thInt: 'Cường độ', thChemHint: 'Gợi ý hóa học', thDiff: 'Chênh lệch', thChemMean: 'Ý nghĩa hóa học',
    cmpTitle: 'So sánh Công thức Lô A vs B & Phân tầng Chiều sâu Ge (~0.65 µm) vs Di (~2.0 µm)',
    cmpDesc: 'Kết hợp Cosine, Đạo hàm bậc 1, vùng vân tay và Kiểm toán Trôi lô. Chọn 1 mẫu Ge ATR và 1 mẫu Diamond ATR để kích hoạt chế độ soi lớp phủ bề mặt vs lõi!',
    cmpLblA: 'Mẫu A (Lô cần kiểm tra / Ge lớp mặt)', cmpPickA: 'Chọn tệp Mẫu A (.0 / .1 / .JDX)',
    cmpLblB: 'Mẫu B (Mẫu chuẩn / Diamond lớp sâu)', cmpPickB: 'Chọn tệp Mẫu B (.0 / .1 / .JDX)',
    btnRunCmp: 'Chạy So sánh Sâu A vs B', cmpHint: 'Chọn đủ 2 tệp A và B để so sánh',
    cmpLegA: 'Phổ A (chuẩn hóa)', cmpLegB: 'Phổ B (đã căn dịch đỉnh δ)', cmpLegD: 'Hiệu phổ (A − B) phóng đại xung quanh trục 0',
    cmpExA: 'Đỉnh vượt trội ở Mẫu A (+A)', cmpExB: 'Đỉnh vượt trội ở Mẫu B (+B)',
    fldTitle: 'Quét Đối chiếu Thư mục Phổ Chuẩn Nội bộ Công ty (100% Offline)',
    fldDesc: 'Trỏ vào thư mục chứa kho tệp .0/.1/.2/.JDX trên ổ cứng. Hệ thống tự đánh chỉ mục nội bộ trong RAM, không gửi dữ liệu ra internet.',
    fldLblQ: '1. Mẫu cần đối chiếu (Query Sample)', fldPickQ: 'Chọn tệp mẫu cần tìm (.0 / .1 / .JDX)',
    fldLblPath: '2. Đường dẫn Thư mục Chuẩn trên máy tính (vd: D:\\FTIR_Standards)',
    btnRunFld: 'Quét Thư mục trên ổ cứng', btnAuditFld: 'Kiểm toán Vệ sinh Kho (v1.0)',
    fldTip: 'Copy đường dẫn thư mục rồi dán vào ô trên. Nút Kiểm toán Vệ sinh Kho tự động bắt gán sai thư mục, OOD, hỗn hợp, trùng lặp và lỗi cắt MCT 650 cm⁻¹.',
    fldAuditTitle: 'Danh sách Cảnh báo Vệ sinh Kho phổ (Stage 5.3 Auditor)',
    thSev: 'Mức độ', thIssue: 'Loại lỗi', thSample: 'Tệp mẫu', thFolderExp: 'Thư mục (Kỳ vọng)', thPhysVerdict: 'Kết luận Vật lý', thExplAction: 'Giải thích & Đề xuất',
    fldResTitle: 'Kết quả Xếp hạng Tương đồng (Hybrid = 45% Cosine + 40% Đạo hàm 1 + 15% Vân tay)',
    thRank: 'Hạng', thRefFile: 'Tên tệp công ty', thPlainShort: 'Tên công nghiệp', thHybrid: 'Điểm lai', thD1: 'Đạo hàm 1', thFp: 'Vân tay', thMod: 'Đầu đo',
    kkTitle: 'Giải Méo Pha Tán Sắc Kramers–Kronig (Phổ Mẫu Đen Carbon Black / Phản xạ gương)',
    kkDesc: 'Xoay pha ngược giải tích Hilbert z(ν) = y + i·H[y] để khôi phục đỉnh hấp thụ chuẩn và tự động khóa bảo vệ nếu phổ gốc đã sạch.',
    kkLblFile: 'Tệp phổ bị méo tán sắc / mẫu đen (.0 / .1 / .JDX)', kkPick: 'Chọn tệp phổ mẫu đen / phản xạ cần giải méo pha',
    kkPhiLbl: 'Góc xoay pha φ:', kkPhiAuto: 'Tự động tối ưu (Auto KK)', kkSliderHint: 'Kéo thanh trượt để quan sát triệt cánh âm hoặc bấm Tự động.',
    btnRunKK: 'Tự động Giải méo pha (Auto φ*)', btnInspectKK: 'Mở phổ đã khôi phục ở Tab 1',
    kkLegBefore: 'Phổ gốc trước giải méo (có cánh âm tán sắc)', kkLegAfter: 'Phổ hấp thụ thuần sau xoay pha Kramers–Kronig',
    mcrTitle: 'Tách Mù Đa Điểm MCR-ALS (KHÔNG cần phổ Keo gốc B)',
    mcrDesc: 'Đo 2 đến 12 điểm không gian dọc vết lỗi. SIMPLISMA + MCR-ALS không âm tự phân giải phổ thuần S và bản đồ nồng độ C.',
    mcrLblFiles: 'Chọn ≥ 2 tệp phổ tại các điểm đo khác nhau', mcrPick: 'Kéo thả hoặc chọn ≥ 2 tệp điểm đo (.0 / .1 / .JDX)',
    mcrLblK: 'Số cấu tử thuần mục tiêu (K)', mcrKAuto: 'Tự động ước lượng hạng SVD (Auto 2–3)',
    mcrK2: '2 cấu tử thuần', mcrK3: '3 cấu tử thuần', mcrK4: '4 cấu tử thuần',
    btnRunMCR: 'Chạy Tách Mù MCR-ALS', mcrStatusInit: 'Chọn ít nhất 2 tệp điểm đo để kích hoạt.',
    mcrSpecTitle: 'Định danh Hóa học từng Cấu tử Tách mù (Pure Spectra S)', mcrConcTitle: 'Bản đồ Tỷ trọng theo Điểm đo (Concentration Map C)',
    thComp: 'Cấu tử', thMainPks: 'Đỉnh chính (cm⁻¹)', thSpot: 'Điểm đo', thDist: 'Phân bố cấu tử',
    frTitle: '⚡ Lõi Vật lý C11 v1.1.0 — Maxwell–Fresnel (n, k, LO/TO), Cắt lớp 3D Abeles, De Novo Wilson-GF & Siêu phổ FPA',
    btnRunMicro: 'Chạy Cắt lớp 3D Abeles', btnRunFpa: 'Chạy Bản đồ Siêu phổ FPA 64×64',
    frSec1: '1. Nghịch đảo Hằng số Quang học Maxwell–Fresnel & De Novo Wilson-GF',
    frSec1Desc: 'Nạp tệp phổ ATR (.0/.1/.2/.JDX) để giải ngược n(ν), k(ν), Im(-1/ε) và giả thuyết cấu trúc SMILES.',
    btnRunOptDn: 'Giải Maxwell + De Novo', frOptIdle: 'Chưa có kết quả. Chọn tệp phổ hoặc chạy Demo bên trên.',
    frSec2: '2. Cắt lớp 3D Virtual Microtome & Bản đồ Pha Siêu phổ FPA (4.096 pixel)',
    frLblD: 'Độ dày màng phủ mô phỏng (µm):', frTomoIdle: 'Nhấn "Chạy Cắt lớp 3D Abeles" hoặc "Chạy Bản đồ Siêu phổ FPA 64×64".',
    m8dTitle: 'Xuất Hồ sơ Báo cáo Pháp y 8D (Khổ A4 — 100% Offline)',
    m8dCase: 'Mã hồ sơ 8D (Case ID)', m8dPart: 'Tên linh kiện / Mẫu', m8dPartPh: 'vd: Màng loa / Keo cổ côn',
    m8dLot: 'Số lô sản xuất (Lot No.)', m8dCust: 'Khách hàng / Dây chuyền', m8dAnalyst: 'Kỹ sư phân tích (Analyst)',
    m8dNotes: 'Ghi chú hiện trường QC (Notes)', m8dNotesPh: 'Mô tả vị trí lỗi, nhận xét hiện trường...',
    m8dClose: 'Đóng', m8dDl: 'Tải tệp HTML 8D', m8dPrint: 'Mở Bản In A4 / Lưu PDF',
    verdictPrefix: 'Kết luận chuyên gia:', backendC11: 'Backend hoạt động: C11 Native Core (ABI {ver}) • Tăng tốc biên dịch sẵn sàng',
    backendPy: 'Backend hoạt động: NumPy/SciPy Fallback (chưa nạp thư viện động C11)',
    svgXLabel: 'Số sóng (cm⁻¹) — Toàn dải 400–4000 cm⁻¹', svgXShort: 'Số sóng (cm⁻¹)',
    cleanSpectrum: 'Phổ sạch quang học (không bão hòa, không bóng âm, không méo tán sắc, SNR tốt).',
    noMicro: 'Không có đỉnh vô cơ Far-IR / Hydroxyl khoáng bổ sung.',
    noElim: 'Không có đối thủ cận kề bị loại trừ đặc biệt.',
    noNext: 'Không cần bổ sung thí nghiệm tiếp theo.',
  },
  en: {
    docTitle: 'Spectra-Axiom v1.1.0 — Offline FTIR Epistemic & Physics Lab (C11/WASM)',
    hdrSub: 'C11/WASM Physics Core • Maxwell–Fresnel Optical Inversion (n, k, LO/TO) • 3D Abeles Microtome • De Novo Wilson-GF • FPA Imaging • 50 Archetypes • 9 MCP Tools',
    btnDemo: 'Run 3 Demo Samples', btnBuildBasis: 'Build & Audit QC Basis (.0 → .json)',
    btnExportCsv: 'Export CSV', btnExport8D: 'Export 8D Report (A4)', btn8DShort: 'Export 8D (A4)',
    tab1: '1. Analysis & Forensics', tab2: '2. Spectral Subtraction (A−αB)', tab3: '3. Compare A vs B / Ge–Di',
    tab4: '4. Local Folder & Audit', tab5: '5. KK Phase Recovery (Black)', tab6: '6. Blind MCR-ALS Unmixing',
    tab7: '7. ⚡ Maxwell–3D–De Novo & FPA',
    drop1Title: 'Drag & drop one or more Bruker OPUS (.0, .1, .2, .JDX) files here',
    drop1Sub: 'Auto low-SNR denoising, atmospheric H₂O comb suppression, dirty-crystal ghost detection, Carbon-Black KK distortion & metal flatline interception',
    lblModality: 'Crystal / Optical Modality', modAuto: 'Auto-Detect (Auto)',
    modDi: 'Diamond ATR (n=2.40, mask 1900–2235)', modGe: 'Germanium — Ge ATR (n=4.00, C≡N & N=C=O, black)',
    modZnse: 'ZnSe ATR (n=2.40, cutoff <650 cm⁻¹)', modMct: 'Micro-FTIR Microscope (MCT, cutoff <650)',
    modTrans: 'Transmission / Diamond Compression Cell', modTransShort: 'Transmission',
    lblSignalMode: 'Micro-Sample & Denoising (v0.5)', sigAuto: 'Auto (SNR-Adaptive + H₂O Suppression)',
    sigMicro: 'Micro-Particle (Mie Baseline + H₂O Suppression)', sigRaw: 'Raw Spectrum (Disable Auto-Denoise)',
    lblBom: 'Expected BOM & Harrick Tilt', bomPh: 'e.g. polyolefin, silicate_mineral',
    harrickOff: 'Harrick: Off', harrickOn: 'Harrick: On',
    btnLoadBasis: 'Load Basis (.json)', btnResetBasis: 'Reset Physics Basis',
    statusDefault: 'Active basis: <strong>First-Principles Physics Basis (18 library-free families)</strong>',
    legObs: 'Baseline-corrected spectrum (arPLS)', legFit: 'Stage 3 Fit (Shift-Elastic)',
    legRes: 'Positive residual r_C (Open-set contaminant)', legMask: 'Masked zones (CO₂ / Diamond ATR)',
    epBadge: 'Stage 5 • Self-Falsifying Expert Protocol (v1.0)',
    epElimTitle: 'Popperian Elimination (Ruled Out)', epNextTitle: 'Optical Blind Spots & Next Experiments',
    axBadge: 'Stage 2.5 • Library-Free Physical-Chemical Axioms',
    forTitle: 'Optical Forensics & Trap Interception (v0.5)', microTitle: 'Full-Spectrum 500–3800 cm⁻¹ & Microstructure',
    unmixTitle: 'Shift-Elastic Mixture Unmixing (Stage 3–4)', l1Title: 'Level-1 Functional Group Evidence (Mask-Aware)',
    batchTitle: 'Analyzed Batch List (Click row for details)',
    thMat: 'Material (Industrial Nomenclature)', thWeight: 'Weight', thShift: 'Shift δ', thReason: 'Selection Basis',
    thGroup: 'Functional Group', thStatus: 'Status', thConf: 'Confidence', thPeaks: 'Peaks (cm⁻¹)',
    thFile: 'File', thLevel: 'Decision Tier', thMeasQ: 'Quality', thPlain: 'Industrial Name / Components', thProc: 'Process State',
    subTitle: 'Adhesive / Matrix Subtraction (R = A − α·B(ν+δ))',
    subDesc: 'Subtract known glue or substrate B from contaminated sample A. Auto-optimizes scaling α and ±6 cm⁻¹ shift while guarding against over-subtraction.',
    subLblA: '1. Mixture / Contaminated Sample (A)', subPickA: 'Choose Sample A (.0 / .1 / .JDX)',
    subLblB: '2. Pure Reference Glue / Matrix (B)', subPickB: 'Choose Reference B (.0 / .1 / .JDX)',
    modAAuto: 'Sample A Modality: Auto', modBAuto: 'Sample B Modality: Auto',
    subAlphaLbl: 'Subtraction Factor α:', subAlphaAuto: 'Auto-Optimize', subAlphaHint: 'Drag slider for manual adjustment or click Auto-Optimize',
    subHarrickLbl: 'Cross-Modality Correction (ATR ↔ Trans)', subHarrickOn: 'Enable Harrick (1/ν) Correction', subHarrickOff: 'Off',
    btnRunSub: 'Auto Subtract (Auto α)', btnInspectRes: 'Inspect Residual R in Tab 1',
    subLegA: 'Mixture Sample A', subLegB: 'Scaled Reference α·B(ν+δ)', subLegR: 'Residual Contaminant R = A − α·B',
    subResTitle: 'Auto-Decoded Residual R Identification', subPksTitle: 'Prominent Residual Peaks in R',
    thWn: 'Wavenumber (cm⁻¹)', thInt: 'Intensity', thChemHint: 'Chemical Assignment', thDiff: 'Delta', thChemMean: 'Chemical Meaning',
    cmpTitle: 'Batch Formula Comparison A vs B & Ge (~0.65 µm) vs Di (~2.0 µm) Depth Profiling',
    cmpDesc: 'Combines Cosine, 1st-Derivative correlation, fingerprint score, and Batch-Drift Audit. Pick 1 Ge ATR and 1 Diamond ATR file to trigger surface-vs-core stratigraphy!',
    cmpLblA: 'Sample A (Test Lot / Ge Surface)', cmpPickA: 'Choose Sample A (.0 / .1 / .JDX)',
    cmpLblB: 'Sample B (Golden Ref / Diamond Bulk)', cmpPickB: 'Choose Sample B (.0 / .1 / .JDX)',
    btnRunCmp: 'Run Deep Comparison A vs B', cmpHint: 'Select both A and B files to compare',
    cmpLegA: 'Spectrum A (normalized)', cmpLegB: 'Spectrum B (shift-aligned δ)', cmpLegD: 'Difference Curve (A − B)',
    cmpExA: 'Excess Bands in Sample A (+A)', cmpExB: 'Excess Bands in Sample B (+B)',
    fldTitle: 'Offline Local Company Reference Folder Matcher & Corpus Hygiene Auditor',
    fldDesc: 'Point to a local folder of .0/.1/.2/.JDX spectra. Indexed purely in local RAM with zero internet traffic.',
    fldLblQ: '1. Query Sample', fldPickQ: 'Choose Query File (.0 / .1 / .JDX)',
    fldLblPath: '2. Local Reference Folder Path (e.g. D:\\FTIR_Standards)',
    btnRunFld: 'Search Local Folder', btnAuditFld: 'Audit Corpus Hygiene (v1.0)',
    fldTip: 'Paste folder path above. Corpus Hygiene Auditor requires no query file and automatically catches mislabels, OOD samples, blends, duplicates, and MCT 650 cm⁻¹ cutoff risks.',
    fldAuditTitle: 'Corpus Hygiene Findings (Stage 5.3 Auditor)',
    thSev: 'Severity', thIssue: 'Issue Type', thSample: 'Sample', thFolderExp: 'Folder (Expected)', thPhysVerdict: 'Physics Verdict', thExplAction: 'Explanation & Action',
    fldResTitle: 'Ranked Similarity Matches (Hybrid = 45% Cosine + 40% 1st-Deriv + 15% Fingerprint)',
    thRank: 'Rank', thRefFile: 'Reference File', thPlainShort: 'Industrial Name', thHybrid: 'Hybrid', thD1: '1st-Deriv', thFp: 'Fingerprint', thMod: 'Modality',
    kkTitle: 'Kramers–Kronig Dispersion Phase Recovery (Carbon Black / Specular Reflectance)',
    kkDesc: 'Applies analytical Hilbert phase rotation z(ν) = y + i·H[y] to restore true absorption peaks while guarding clean spectra.',
    kkLblFile: 'Dispersive / Carbon-Black Spectrum (.0 / .1 / .JDX)', kkPick: 'Choose spectrum for phase recovery',
    kkPhiLbl: 'Phase Angle φ:', kkPhiAuto: 'Auto-Optimize (Auto KK)', kkSliderHint: 'Drag slider to inspect negative-lobe suppression or click Auto.',
    btnRunKK: 'Auto Phase Recovery (Auto φ*)', btnInspectKK: 'Open Recovered in Tab 1',
    kkLegBefore: 'Original distorted spectrum (Before KK)', kkLegAfter: 'Recovered pure absorbance (After KK)',
    mcrTitle: 'Blind Multi-Point MCR-ALS Unmixing (Reference-Free)',
    mcrDesc: 'Select 2–12 spatial spots across a defect. Non-negative SIMPLISMA + MCR-ALS resolves pure spectra S and concentration map C without a glue reference.',
    mcrLblFiles: 'Select ≥ 2 spot spectra across the defect', mcrPick: 'Drag & drop or choose ≥ 2 spot files (.0 / .1 / .JDX)',
    mcrLblK: 'Target Pure Components (K)', mcrKAuto: 'Auto SVD Rank (2–3 components)',
    mcrK2: '2 pure components', mcrK3: '3 pure components', mcrK4: '4 pure components',
    btnRunMCR: 'Run Blind MCR-ALS', mcrStatusInit: 'Select at least 2 spot files to run.',
    mcrSpecTitle: 'Unmixed Pure Component Spectra (S)', mcrConcTitle: 'Spatial Concentration Map (C)',
    thComp: 'Component', thMainPks: 'Major Peaks (cm⁻¹)', thSpot: 'Spot', thDist: 'Component Distribution',
    frTitle: '⚡ C11 Physics Core v1.1.0 — Maxwell–Fresnel (n, k, LO/TO), 3D Abeles Microtome, De Novo Wilson-GF & FPA',
    btnRunMicro: 'Run 3D Abeles Microtome', btnRunFpa: 'Run 64×64 FPA Hyperspectral Map',
    frSec1: '1. Maxwell–Fresnel Optical Constant Inversion & Wilson-GF De Novo',
    frSec1Desc: 'Load an ATR spectrum (.0/.1/.2/.JDX) to invert n(ν), k(ν), Im(-1/ε) and infer De Novo SMILES hypotheses.',
    btnRunOptDn: 'Invert Maxwell + De Novo', frOptIdle: 'No results yet. Choose a spectrum file or run demos above.',
    frSec2: '2. 3D Virtual Microtome & 64×64 FPA Hyperspectral Phase Map (4,096 pixels)',
    frLblD: 'Simulated Overlayer Thickness (µm):', frTomoIdle: 'Click "Run 3D Abeles Microtome" or "Run 64×64 FPA Hyperspectral Map".',
    m8dTitle: 'Export 8D Forensic QC Report (A4 — 100% Offline)',
    m8dCase: '8D Case ID', m8dPart: 'Part / Sample Name', m8dPartPh: 'e.g. Speaker Diaphragm / Adhesive',
    m8dLot: 'Lot Number', m8dCust: 'Customer / Production Line', m8dAnalyst: 'Analyst',
    m8dNotes: 'Field QC Notes', m8dNotesPh: 'Defect location, visual notes...',
    m8dClose: 'Close', m8dDl: 'Download 8D HTML', m8dPrint: 'Open A4 Print / Save PDF',
    verdictPrefix: 'Expert Verdict:', backendC11: 'Active Backend: C11 Native Core (ABI {ver}) • Compiled acceleration ready',
    backendPy: 'Active Backend: NumPy/SciPy Fallback (C11 shared library not loaded)',
    svgXLabel: 'Wavenumber (cm⁻¹) — Full Range 400–4000 cm⁻¹', svgXShort: 'Wavenumber (cm⁻¹)',
    cleanSpectrum: 'Optically clean spectrum (no saturation, no ghost dips, no dispersion distortion, good SNR).',
    noMicro: 'No additional Far-IR or mineral O–H bands observed.',
    noElim: 'No close sibling candidates specifically ruled out.',
    noNext: 'No follow-up experiments required.',
  },
  ja: {
    docTitle: 'Spectra-Axiom v1.1.0 — オフライン FTIR 分光フォレンジックラボ (C11/WASM)',
    hdrSub: 'C11/WASM 物理コア • Maxwell–Fresnel 光学定数逆算 (n, k, LO/TO) • 3D Abeles 仮想ミクロトーム • De Novo Wilson-GF • FPA 画像化 • 50 原型 • 9 MCP ツール',
    btnDemo: '3 種デモを実行', btnBuildBasis: 'QC 基底作成・監査 (.0 → .json)',
    btnExportCsv: 'CSV 出力', btnExport8D: '8D 報告書出力 (A4)', btn8DShort: '8D 出力 (A4)',
    tab1: '1. 分析・フォレンジック', tab2: '2. 差スペクトル (A−αB)', tab3: '3. A vs B / Ge–Di 比較',
    tab4: '4. 社内フォルダ検索・監査', tab5: '5. KK 位相回復（黒色試料）', tab6: '6. ブラインド MCR-ALS 分離',
    tab7: '7. ⚡ Maxwell–3D–De Novo & FPA',
    drop1Title: 'Bruker OPUS (.0, .1, .2, .JDX) ファイルをドラッグ＆ドロップ',
    drop1Sub: '低 SNR ノイズ除去、大気水蒸気スパイク抑制、プリズム汚染負ピーク検出、カーボンブラック KK 歪み・金属フラットライン遮断を自動実行',
    lblModality: '測定法 / プリズムプロファイル', modAuto: '自動判定 (Auto)',
    modDi: 'ダイヤモンド ATR (n=2.40, 1900–2235 マスク)', modGe: 'ゲルマニウム Ge ATR (n=4.00, C≡N/N=C=O, 黒色試料)',
    modZnse: 'ZnSe ATR (n=2.40, <650 cm⁻¹ カット)', modMct: '顕微 Micro-FTIR (MCT, <650 カット)',
    modTrans: '透過法 / ダイヤモンド圧縮セル', modTransShort: '透過法',
    lblSignalMode: '微小試料保護・ノイズ除去 (v0.5)', sigAuto: '自動 (SNR 適応 + 水蒸気除去)',
    sigMicro: '超微小異物 (Mie ベースライン + 水蒸気除去)', sigRaw: '生スペクトル (自動スムージング無効)',
    lblBom: '期待 BOM & Harrick 補正', bomPh: '例: polyolefin, silicate_mineral',
    harrickOff: 'Harrick: OFF', harrickOn: 'Harrick: ON',
    btnLoadBasis: '基底読込 (.json)', btnResetBasis: '物理基底に戻す',
    statusDefault: '使用中の基底: <strong>第一原理物理基底（ライブラリ不要 18 系統）</strong>',
    legObs: 'ベースライン補正済みスペクトル (arPLS)', legFit: 'Stage 3 フィット (Shift-Elastic)',
    legRes: '正の残差 r_C（未知異物シグナル）', legMask: 'マスク領域 (CO₂ / Diamond ATR)',
    epBadge: 'Stage 5 • 自己反証エキスパートプロトコル (v1.0)',
    epElimTitle: 'ポパー的反証で除外された候補', epNextTitle: '測定盲点および次の検証ステップ',
    axBadge: 'Stage 2.5 • ライブラリ不要・物理化学公理ラボ',
    forTitle: '光学フォレンジック・測定トラップ遮断 (v0.5)', microTitle: '全波数 500–3800 cm⁻¹ 微細構造解析',
    unmixTitle: 'シフト弾性混合分離 (Stage 3–4)', l1Title: 'Level-1 官能基証拠 (マスク対応)',
    batchTitle: 'バッチ解析一覧（行をクリックして詳細表示）',
    thMat: '材料名（工業・現場名称）', thWeight: '構成比', thShift: 'シフト δ', thReason: '選択根拠',
    thGroup: '官能基', thStatus: '状態', thConf: '信頼度', thPeaks: 'ピーク (cm⁻¹)',
    thFile: 'ファイル', thLevel: '判定ティア', thMeasQ: '品質', thPlain: '材料名 / 成分', thProc: '工程状態',
    subTitle: '接着剤・基材スペクトル差引 (R = A − α·B(ν+δ))',
    subDesc: '異物に付着した接着剤・基材 B を差し引き、過差引を防止しつつ残差 R を自動同定します。',
    subLblA: '1. 混合・汚染試料 (試料 A)', subPickA: '試料 A を選択 (.0 / .1 / .JDX)',
    subLblB: '2. 差し引く基準接着剤・基材 (試料 B)', subPickB: '基準 B を選択 (.0 / .1 / .JDX)',
    modAAuto: '試料 A 測定法: 自動', modBAuto: '試料 B 測定法: 自動',
    subAlphaLbl: '差引係数 α:', subAlphaAuto: '自動最適化', subAlphaHint: 'スライダーで手動調整、または自動最適化をクリック',
    subHarrickLbl: '測定法間光学補正 (ATR ↔ 透過)', subHarrickOn: 'Harrick 補正 (1/ν) 有効', subHarrickOff: '無効',
    btnRunSub: '自動差引実行 (Auto α)', btnInspectRes: 'Tab 1 で残差 R を開く',
    subLegA: '元の混合試料 A', subLegB: '基準 α·B(ν+δ)', subLegR: '異物残差 R = A − α·B',
    subResTitle: '残差スペクトル R の自動同定結果', subPksTitle: '残差 R の主要特徴ピーク',
    thWn: '波数 (cm⁻¹)', thInt: '強度', thChemHint: '化学帰属', thDiff: '差分', thChemMean: '化学的意味',
    cmpTitle: '処方・ロット比較 A vs B ＆ Ge (~0.65 µm) vs Di (~2.0 µm) 深さ方向プロファイリング',
    cmpDesc: 'コサイン類似度・1次微分相関・指紋領域・工程ドリフト監査を統合。Ge ATR と Diamond ATR を選ぶと表面層 vs バルク比較が有効になります。',
    cmpLblA: '試料 A（検査ロット / Ge 表面側）', cmpPickA: '試料 A を選択 (.0 / .1 / .JDX)',
    cmpLblB: '試料 B（標準品 / Di バルク側）', cmpPickB: '試料 B を選択 (.0 / .1 / .JDX)',
    btnRunCmp: '詳細比較 A vs B を実行', cmpHint: 'A と B の 2 ファイルを選択してください',
    cmpLegA: 'スペクトル A（正規化）', cmpLegB: 'スペクトル B（シフト整列 δ）', cmpLegD: '差スペクトル (A − B)',
    cmpExA: '試料 A で過剰なピーク (+A)', cmpExB: '試料 B で過剰なピーク (+B)',
    fldTitle: 'オフライン社内標準フォルダ検索 ＆ ライブラリ衛生監査',
    fldDesc: 'PC 上の .0/.1/.2/.JDX フォルダを指定するだけで RAM 内インデックス検索。外部送信ゼロ。',
    fldLblQ: '1. 照合する未知試料 (Query)', fldPickQ: 'Query ファイルを選択 (.0 / .1 / .JDX)',
    fldLblPath: '2. 社内標準フォルダパス (例: D:\\FTIR_Standards)',
    btnRunFld: 'ローカルフォルダを検索', btnAuditFld: 'ライブラリ衛生監査 (v1.0)',
    fldTip: 'フォルダパスを貼り付けてください。「ライブラリ衛生監査」は Query 不要で誤ラベル・OOD・混合物・重複・MCT 650 カットオフを自動検出します。',
    fldAuditTitle: 'ライブラリ衛生監査アラート一覧 (Stage 5.3 Auditor)',
    thSev: '重要度', thIssue: '問題種別', thSample: '試料', thFolderExp: 'フォルダ (期待)', thPhysVerdict: '物理判定', thExplAction: '説明・推奨対応',
    fldResTitle: '類似度ランキング (Hybrid = 45% Cosine + 40% 1次微分 + 15% 指紋)',
    thRank: '順位', thRefFile: '標準ファイル名', thPlainShort: '工業名称', thHybrid: '総合スコア', thD1: '1次微分', thFp: '指紋', thMod: '測定法',
    kkTitle: 'Kramers–Kronig 分散位相回復（カーボンブラック・正反射歪み補正）',
    kkDesc: 'ヒルベルト位相回転 z(ν) = y + i·H[y] により歪んだピークを復元し、健全なスペクトルは自動保護します。',
    kkLblFile: '分散歪み・黒色試料スペクトル (.0 / .1 / .JDX)', kkPick: '位相回復するファイルを選択',
    kkPhiLbl: '位相回転角 φ:', kkPhiAuto: '自動最適化 (Auto KK)', kkSliderHint: 'スライダーで負ローブ抑制を確認するか自動ボタンを押してください。',
    btnRunKK: '自動位相回復 (Auto φ*)', btnInspectKK: '回復後スペクトルを Tab 1 で開く',
    kkLegBefore: '補正前スペクトル（分散歪みあり）', kkLegAfter: 'KK 位相回転後の純吸収スペクトル',
    mcrTitle: '多点ブラインド MCR-ALS 分離（基準接着剤 B 不要）',
    mcrDesc: '欠陥箇所の 2〜12 測定点を選択すると、非負 SIMPLISMA + MCR-ALS により純粋スペクトル S と濃度分布 C を自動分離します。',
    mcrLblFiles: '同一試料上の異なる測定点（2 ファイル以上）を選択', mcrPick: '2 点以上のスペクトルを選択 (.0 / .1 / .JDX)',
    mcrLblK: '目標純粋成分数 (K)', mcrKAuto: 'SVD ランク自動推定 (2–3 成分)',
    mcrK2: '2 純粋成分', mcrK3: '3 純粋成分', mcrK4: '4 純粋成分',
    btnRunMCR: 'ブラインド MCR-ALS 実行', mcrStatusInit: '2 点以上のファイルを選択してください。',
    mcrSpecTitle: '分離された各純粋成分の同定 (Pure Spectra S)', mcrConcTitle: '測定点ごとの濃度分布 (Concentration Map C)',
    thComp: '成分', thMainPks: '主要ピーク (cm⁻¹)', thSpot: '測定点', thDist: '成分分布',
    frTitle: '⚡ C11 物理コア v1.1.0 — Maxwell–Fresnel (n, k, LO/TO)、3D Abeles 仮想ミクロトーム、De Novo Wilson-GF & FPA',
    btnRunMicro: '3D Abeles 仮想ミクロトーム実行', btnRunFpa: '64×64 FPA 高スペクトルマップ実行',
    frSec1: '1. Maxwell–Fresnel 光学定数逆算 ＆ Wilson-GF De Novo 推論',
    frSec1Desc: 'ATR スペクトル (.0/.1/.2/.JDX) を読み込み、n(ν), k(ν), Im(-1/ε) および未知分子 SMILES 仮説を推論します。',
    btnRunOptDn: 'Maxwell + De Novo 実行', frOptIdle: '結果未取得。ファイルを選択するか上のデモを実行してください。',
    frSec2: '2. 3D 仮想ミクロトーム ＆ 64×64 FPA ハイパースペクトルマップ (4,096 画素)',
    frLblD: '模擬オーバーレイヤー膜厚 (µm):', frTomoIdle: '「3D Abeles 仮想ミクロトーム実行」または「64×64 FPA 実行」をクリックしてください。',
    m8dTitle: '8D 品質フォレンジック報告書出力（A4・完全オフライン）',
    m8dCase: '8D 管理番号 (Case ID)', m8dPart: '部品 / 試料名', m8dPartPh: '例: 振動板 / ボイスコイル接着剤',
    m8dLot: '製造ロット (Lot No.)', m8dCust: '顧客 / 製造ライン', m8dAnalyst: '分析担当者 (Analyst)',
    m8dNotes: '現場 QC 備考 (Notes)', m8dNotesPh: '欠陥位置や観察所見...',
    m8dClose: '閉じる', m8dDl: '8D HTML を保存', m8dPrint: 'A4 印刷 / PDF 保存',
    verdictPrefix: 'エキスパート判定:', backendC11: '稼働バックエンド: C11 ネイティブコア (ABI {ver}) • 高速化有効',
    backendPy: '稼働バックエンド: NumPy/SciPy フォールバック（C11 共有ライブラリ未読込）',
    svgXLabel: '波数 (cm⁻¹) — 全域 400–4000 cm⁻¹', svgXShort: '波数 (cm⁻¹)',
    cleanSpectrum: '光学的に良好なスペクトル（飽和・負ピーク・分散歪みなし、良好な SNR）。',
    noMicro: '追加の遠赤外または鉱物 O–H ピークは検出されませんでした。',
    noElim: '特に除外された近縁候補はありません。',
    noNext: '追加実験は不要です。',
  },
  zh: {
    docTitle: 'Spectra-Axiom v1.1.0 — 离线 FTIR 光谱法医与第一性原理实验室 (C11/WASM)',
    hdrSub: 'C11/WASM 物理内核 • Maxwell–Fresnel 光学常数反演 (n, k, LO/TO) • 3D Abeles 虚拟切片 • De Novo Wilson-GF • FPA 高光谱 • 50 原型 • 9 MCP 工具',
    btnDemo: '运行 3 个示例光谱', btnBuildBasis: '生成并审计 QC 基库 (.0 → .json)',
    btnExportCsv: '导出 CSV', btnExport8D: '导出 8D 报告 (A4)', btn8DShort: '导出 8D (A4)',
    tab1: '1. 光谱解析与法医溯源', tab2: '2. 胶黏剂差谱 (A−αB)', tab3: '3. 配方对比 A vs B / Ge–Di',
    tab4: '4. 本地库检索与清洁审计', tab5: '5. KK 相位恢复（炭黑样品）', tab6: '6. 多点盲分离 MCR-ALS',
    tab7: '7. ⚡ Maxwell–3D–De Novo & FPA',
    drop1Title: '拖拽一个或多个 Bruker OPUS (.0, .1, .2, .JDX) 文件到此处',
    drop1Sub: '自动执行低信噪比降噪、大气水汽梳状峰抑制、脏晶体负鬼峰拦截、炭黑 KK 色散畸变与金属平线识别',
    lblModality: '测量晶体 / 光学模式', modAuto: '自动识别 (Auto)',
    modDi: '金刚石 ATR (n=2.40, 屏蔽 1900–2235)', modGe: '锗晶体 Ge ATR (n=4.00, 解锁 C≡N/N=C=O, 炭黑)',
    modZnse: 'ZnSe ATR (n=2.40, 截止 <650 cm⁻¹)', modMct: '显微 Micro-FTIR (MCT, 截止 <650)',
    modTrans: '透射法 / 金刚石压片池', modTransShort: '透射法',
    lblSignalMode: '微区样品保护与降噪 (v0.5)', sigAuto: '自动 (SNR 自适应 + 水汽抑制)',
    sigMicro: '超微颗粒 (开启 Mie 基线 + 水汽抑制)', sigRaw: '原始光谱 (关闭自动滤波)',
    lblBom: '预期 BOM 校验与 Harrick', bomPh: '例如: polyolefin, silicate_mineral',
    harrickOff: 'Harrick: 关', harrickOn: 'Harrick: 开',
    btnLoadBasis: '加载基库 (.json)', btnResetBasis: '恢复物理基库',
    statusDefault: '当前基库: <strong>标准第一性原理物理基库（18 类无库大类）</strong>',
    legObs: '去基线实测光谱 (arPLS)', legFit: 'Stage 3 弹性移位拟合',
    legRes: '正残差 r_C（开放集未知异物）', legMask: '屏蔽区间 (CO₂ / Diamond ATR)',
    epBadge: 'Stage 5 • 四重自证伪专家协议 (v1.0)',
    epElimTitle: '波普尔证伪排除候选 (Ruled Out)', epNextTitle: '光学盲区与下一步验证建议',
    axBadge: 'Stage 2.5 • 无库物理化学公理推演',
    forTitle: '光学法医与测量陷阱拦截 (v0.5)', microTitle: '全波段 500–3800 cm⁻¹ 微结构解析',
    unmixTitle: '弹性峰移混合解混 (Stage 3–4)', l1Title: '一级官能团证据 (屏蔽感知)',
    batchTitle: '批量分析列表（点击行查看详情）',
    thMat: '材料名称（工业/现场通俗名）', thWeight: '占比', thShift: '位移 δ', thReason: '选择依据',
    thGroup: '官能团', thStatus: '状态', thConf: '置信度', thPeaks: '特征峰 (cm⁻¹)',
    thFile: '文件', thLevel: '判定层级', thMeasQ: '测量质量', thPlain: '工业名称 / 组分', thProc: '工艺状态',
    subTitle: '胶黏剂 / 基材光谱差减 (R = A − α·B(ν+δ))',
    subDesc: '当异物表面粘附胶水或基材时，自动优化缩放系数 α 与 ±6 cm⁻¹ 峰移并防止过减，直接解析残余异物 R。',
    subLblA: '1. 混合 / 受污染样品 (样品 A)', subPickA: '选择样品 A (.0 / .1 / .JDX)',
    subLblB: '2. 待减除的纯胶 / 基材基准 (样品 B)', subPickB: '选择基准 B (.0 / .1 / .JDX)',
    modAAuto: '样品 A 模式: 自动', modBAuto: '样品 B 模式: 自动',
    subAlphaLbl: '差减系数 α:', subAlphaAuto: '自动寻优', subAlphaHint: '拖动滑块手动调节或点击自动差减',
    subHarrickLbl: '跨晶体光学校正 (ATR ↔ 透射)', subHarrickOn: '开启 Harrick (1/ν) 校正', subHarrickOff: '关闭',
    btnRunSub: '自动差谱 (Auto α)', btnInspectRes: '在 Tab 1 中分析残余 R',
    subLegA: '原始混合样品 A', subLegB: '缩放基准 α·B(ν+δ)', subLegR: '异物残余谱 R = A − α·B',
    subResTitle: '残余异物光谱 R 自动解码结果', subPksTitle: '残余谱 R 中的显著异物特征峰',
    thWn: '波数 (cm⁻¹)', thInt: '强度', thChemHint: '化学归属', thDiff: '差值', thChemMean: '化学意义',
    cmpTitle: '批次配方对比 A vs B 与 Ge (~0.65 µm) vs Di (~2.0 µm) 深度分层',
    cmpDesc: '综合余弦相似度、一阶导相关性、指纹区与工艺漂移审计。分别选择 Ge ATR 与 Diamond ATR 可激活表层/芯层对比！',
    cmpLblA: '样品 A（待测批次 / Ge 表层）', cmpPickA: '选择样品 A (.0 / .1 / .JDX)',
    cmpLblB: '样品 B（黄金标准 / Di 深层）', cmpPickB: '选择样品 B (.0 / .1 / .JDX)',
    btnRunCmp: '执行深度对比 A vs B', cmpHint: '请先选择 A 和 B 两个文件',
    cmpLegA: '光谱 A（归一化）', cmpLegB: '光谱 B（位移对齐 δ）', cmpLegD: '差谱 (A − B)',
    cmpExA: '样品 A 偏高特征峰 (+A)', cmpExB: '样品 B 偏高特征峰 (+B)',
    fldTitle: '企业本地标准光谱库检索与清洁审计（100% 离线）',
    fldDesc: '指向本地硬盘上的 .0/.1/.2/.JDX 文件夹，在内存中建立索引，零数据外传。',
    fldLblQ: '1. 待检索样品 (Query)', fldPickQ: '选择待查样品 (.0 / .1 / .JDX)',
    fldLblPath: '2. 本地标准库文件夹路径 (如: D:\\FTIR_Standards)',
    btnRunFld: '检索本地文件夹', btnAuditFld: '光谱库清洁审计 (v1.0)',
    fldTip: '粘贴文件夹路径即可。“光谱库清洁审计”无需选择 Query，自动捕获错放标签、OOD 异物、混合谱、重复谱及 MCT 650 截止风险。',
    fldAuditTitle: '光谱库清洁审计警报列表 (Stage 5.3 Auditor)',
    thSev: '严重度', thIssue: '问题类型', thSample: '样品文件', thFolderExp: '目录 (预期)', thPhysVerdict: '物理判定', thExplAction: '解释与建议',
    fldResTitle: '相似度排序结果 (Hybrid = 45% 余弦 + 40% 一阶导 + 15% 指纹)',
    thRank: '排名', thRefFile: '标准文件名', thPlainShort: '工业名称', thHybrid: '综合分', thD1: '一阶导', thFp: '指纹区', thMod: '模式',
    kkTitle: 'Kramers–Kronig 色散相位恢复（炭黑样品 / 镜面反射校正）',
    kkDesc: '采用希尔伯特解析相位旋转 z(ν) = y + i·H[y] 恢复真实吸收峰，并对干净光谱自动锁定保护。',
    kkLblFile: '色散畸变 / 炭黑光谱 (.0 / .1 / .JDX)', kkPick: '选择需相位恢复的光谱文件',
    kkPhiLbl: '相位旋转角 φ:', kkPhiAuto: '自动寻优 (Auto KK)', kkSliderHint: '拖动滑块观察负瓣消除效果或点击自动恢复。',
    btnRunKK: '自动相位恢复 (Auto φ*)', btnInspectKK: '在 Tab 1 中打开恢复后光谱',
    kkLegBefore: '校正前实测谱（含色散负瓣）', kkLegAfter: 'KK 相位恢复后纯吸收谱',
    mcrTitle: '多点盲分离 MCR-ALS（无需纯胶标准谱 B）',
    mcrDesc: '选取缺陷处 2–12 个空间测点，非负 SIMPLISMA + MCR-ALS 自动解析纯组分光谱 S 与浓度分布 C。',
    mcrLblFiles: '同时选择 ≥ 2 个不同测点的光谱文件', mcrPick: '拖拽或选择 ≥ 2 个测点光谱 (.0 / .1 / .JDX)',
    mcrLblK: '目标纯组分数 (K)', mcrKAuto: '自动 SVD 秩估计 (2–3 组分)',
    mcrK2: '2 个纯组分', mcrK3: '3 个纯组分', mcrK4: '4 个纯组分',
    btnRunMCR: '运行盲分离 MCR-ALS', mcrStatusInit: '请至少选择 2 个测点文件。',
    mcrSpecTitle: '盲分离各纯组分鉴定 (Pure Spectra S)', mcrConcTitle: '各测点组分浓度分布 (Concentration Map C)',
    thComp: '组分', thMainPks: '主峰 (cm⁻¹)', thSpot: '测点', thDist: '组分分布',
    frTitle: '⚡ C11 物理内核 v1.1.0 — Maxwell–Fresnel (n, k, LO/TO)、3D Abeles 虚拟切片、De Novo Wilson-GF 与 FPA',
    btnRunMicro: '运行 3D Abeles 虚拟切片', btnRunFpa: '运行 64×64 FPA 高光谱图',
    frSec1: '1. Maxwell–Fresnel 光学常数反演与 Wilson-GF De Novo 推理',
    frSec1Desc: '加载 ATR 光谱 (.0/.1/.2/.JDX) 直接反演 n(ν), k(ν), Im(-1/ε) 并生成未知物 SMILES 假说。',
    btnRunOptDn: '求解 Maxwell + De Novo', frOptIdle: '暂无结果。请选择光谱文件或点击上方示例。',
    frSec2: '2. 3D 虚拟切片与 64×64 FPA 高光谱相分布图 (4,096 像素)',
    frLblD: '模拟覆层厚度 (µm):', frTomoIdle: '请点击“运行 3D Abeles 虚拟切片”或“运行 64×64 FPA 高光谱图”。',
    m8dTitle: '导出 8D 质量法医报告（A4 幅面 — 100% 离线）',
    m8dCase: '8D 报告编号 (Case ID)', m8dPart: '零件 / 样品名称', m8dPartPh: '例如: 扬声器振膜 / 音圈胶',
    m8dLot: '生产批号 (Lot No.)', m8dCust: '客户 / 产线', m8dAnalyst: '分析工程师 (Analyst)',
    m8dNotes: '现场质控备注 (Notes)', m8dNotesPh: '缺陷位置及现场观察描述...',
    m8dClose: '关闭', m8dDl: '下载 8D HTML 文件', m8dPrint: '打开 A4 打印 / 另存 PDF',
    verdictPrefix: '专家结论:', backendC11: '当前后端: C11 原生内核 (ABI {ver}) • 已开启原生加速',
    backendPy: '当前后端: NumPy/SciPy 回退模式（未加载 C11 动态库）',
    svgXLabel: '波数 (cm⁻¹) — 全波段 400–4000 cm⁻¹', svgXShort: '波数 (cm⁻¹)',
    cleanSpectrum: '光谱光学质量良好（无饱和、无负鬼峰、无色散畸变、信噪比良好）。',
    noMicro: '未检测到额外的远红外或矿物 O–H 特征峰。',
    noElim: '无特别排除的近邻候选物种。',
    noNext: '无需补充后续实验。',
  }
};

function gt(key, vars) {
  const pack = GUI_I18N[currentLang] || GUI_I18N.vi;
  let s = pack[key] || GUI_I18N.en[key] || GUI_I18N.vi[key] || key;
  if (vars) {
    for (const [k, v] of Object.entries(vars)) {
      s = s.replaceAll(`{${k}}`, String(v));
    }
  }
  return s;
}

function localizeFamily(fid, fbEn, fbVi) {
  if (currentLang === 'vi') return fbVi || fbEn || fid || '-';
  if (currentLang === 'en') return fbEn || fbVi || fid || '-';
  const f = FAMILY_I18N[fid];
  if (f && f[currentLang]) return f[currentLang];
  return fbEn || fbVi || fid || '-';
}

function detectInitialGuiLang() {
  try {
    const qp = new URLSearchParams(window.location.search).get('lang');
    const saved = window.localStorage ? localStorage.getItem('sa_gui_lang') : null;
    const cand = (qp || saved || 'vi').toLowerCase().slice(0, 2);
    if (GUI_I18N[cand]) return cand;
  } catch (e) {}
  return 'vi';
}

function applyGuiLanguage(lang) {
  currentLang = GUI_I18N[lang] ? lang : 'vi';
  document.documentElement.lang = currentLang;
  document.title = gt('docTitle');
  const sel = document.getElementById('langSelect');
  if (sel) sel.value = currentLang;
  try { if (window.localStorage) localStorage.setItem('sa_gui_lang', currentLang); } catch (e) {}
  document.querySelectorAll('[data-i18n]').forEach(el => {
    const k = el.getAttribute('data-i18n');
    if (k) el.textContent = gt(k);
  });
  document.querySelectorAll('[data-i18n-html]').forEach(el => {
    const k = el.getAttribute('data-i18n-html');
    if (k) el.innerHTML = gt(k);
  });
  document.querySelectorAll('[data-i18n-placeholder]').forEach(el => {
    const k = el.getAttribute('data-i18n-placeholder');
    if (k) el.setAttribute('placeholder', gt(k));
  });
  refreshNativeInfo();
  if (batchResults.length) renderBatch();
  if (currentSingleItem) renderItem(currentSingleItem);
  if (subState.lastPayload) renderSubResult(subState.lastPayload);
  if (cmpState.lastPayload) renderCmpResult(cmpState.lastPayload);
  if (fldState.lastSearch) renderFolderSearchResult(fldState.lastSearch, fldState.lastFolder);
  if (fldState.lastAudit) renderFolderAuditResult(fldState.lastAudit);
  if (kkState.lastPayload) renderKKResult(kkState.lastPayload);
  if (mcrState.lastPayload) renderMCRResult(mcrState.lastPayload);
}

function switchTab(id, btn) {
  document.querySelectorAll('.tab-pane').forEach(el => el.classList.remove('active'));
  document.querySelectorAll('.tab-btn').forEach(el => el.classList.remove('active'));
  document.getElementById(id).classList.add('active');
  btn.classList.add('active');
}

const dz = document.getElementById('dropzone');
dz.addEventListener('dragover', e => { e.preventDefault(); dz.classList.add('drag'); });
dz.addEventListener('dragleave', () => dz.classList.remove('drag'));
dz.addEventListener('drop', e => { e.preventDefault(); dz.classList.remove('drag'); handleFiles(e.dataTransfer.files); });
document.getElementById('fileInput').addEventListener('change', e => handleFiles(e.target.files));
document.getElementById('basisInput').addEventListener('change', e => uploadBasis(e.target.files[0]));
document.getElementById('buildBasisInput').addEventListener('change', e => buildLocalBasis(e.target.files));

// Tab 2, 3, 4 file pickers
document.getElementById('subFileA').addEventListener('change', async e => {
  const f = e.target.files[0]; if (!f) return;
  subState.fileA = { filename: f.name, content_b64: await fileToB64(f) };
  document.getElementById('subLabelA').textContent = '✓ ' + f.name;
  document.getElementById('subDropA').classList.add('loaded');
  document.getElementById('btnRunSub').disabled = !(subState.fileA && subState.fileB);
});
document.getElementById('subFileB').addEventListener('change', async e => {
  const f = e.target.files[0]; if (!f) return;
  subState.fileB = { filename: f.name, content_b64: await fileToB64(f) };
  document.getElementById('subLabelB').textContent = '✓ ' + f.name;
  document.getElementById('subDropB').classList.add('loaded');
  document.getElementById('btnRunSub').disabled = !(subState.fileA && subState.fileB);
});
document.getElementById('cmpFileA').addEventListener('change', async e => {
  const f = e.target.files[0]; if (!f) return;
  cmpState.fileA = { filename: f.name, content_b64: await fileToB64(f) };
  document.getElementById('cmpLabelA').textContent = '✓ ' + f.name;
  document.getElementById('cmpDropA').classList.add('loaded');
  document.getElementById('btnRunCmp').disabled = !(cmpState.fileA && cmpState.fileB);
});
document.getElementById('cmpFileB').addEventListener('change', async e => {
  const f = e.target.files[0]; if (!f) return;
  cmpState.fileB = { filename: f.name, content_b64: await fileToB64(f) };
  document.getElementById('cmpLabelB').textContent = '✓ ' + f.name;
  document.getElementById('cmpDropB').classList.add('loaded');
  document.getElementById('btnRunCmp').disabled = !(cmpState.fileA && cmpState.fileB);
});
document.getElementById('fldFileQ').addEventListener('change', async e => {
  const f = e.target.files[0]; if (!f) return;
  fldState.fileQ = { filename: f.name, content_b64: await fileToB64(f) };
  document.getElementById('fldLabelQ').textContent = '✓ ' + f.name;
  document.getElementById('fldDropQ').classList.add('loaded');
  document.getElementById('btnRunFolder').disabled = false;
});
document.getElementById('kkFile').addEventListener('change', async e => {
  const f = e.target.files[0]; if (!f) return;
  kkState.file = { filename: f.name, content_b64: await fileToB64(f) };
  document.getElementById('kkLabel').textContent = '✓ ' + f.name;
  document.getElementById('kkDrop').classList.add('loaded');
  document.getElementById('btnRunKK').disabled = false;
});
async function loadMcrFileList(fileList) {
  const arr = Array.from(fileList || []);
  if (!arr.length) return;
  mcrState.files = [];
  for (const f of arr) {
    mcrState.files.push({ filename: f.name, content_b64: await fileToB64(f) });
  }
  document.getElementById('mcrLabel').textContent = `✓ (${mcrState.files.length}): ` + mcrState.files.slice(0, 3).map(x => x.filename).join(', ') + (mcrState.files.length > 3 ? '...' : '');
  document.getElementById('mcrDrop').classList.add('loaded');
  document.getElementById('btnRunMCR').disabled = mcrState.files.length < 2;
  document.getElementById('mcrStatus').textContent = mcrState.files.length >= 2
    ? `✓ ${mcrState.files.length} files ready.`
    : gt('mcrStatusInit');
}
document.getElementById('mcrFiles').addEventListener('change', e => loadMcrFileList(e.target.files));
const mcrDrop = document.getElementById('mcrDrop');
mcrDrop.addEventListener('dragover', e => { e.preventDefault(); mcrDrop.classList.add('drag'); });
mcrDrop.addEventListener('dragleave', () => mcrDrop.classList.remove('drag'));
mcrDrop.addEventListener('drop', e => { e.preventDefault(); mcrDrop.classList.remove('drag'); loadMcrFileList(e.dataTransfer.files); });

async function fileToB64(file) {
  const buf = await file.arrayBuffer();
  const bytes = new Uint8Array(buf);
  let bin = '';
  for (let i = 0; i < bytes.length; i += 8192) {
    bin += String.fromCharCode.apply(null, bytes.subarray(i, i + 8192));
  }
  return btoa(bin);
}

async function uploadBasis(file) {
  if (!file) return;
  const text = await file.text();
  const resp = await fetch('/api/load_basis', {
    method: 'POST', headers: {'Content-Type': 'application/json'}, body: text
  });
  const data = await resp.json();
  if (!resp.ok) { alert(data.error || 'Error loading basis'); return; }
  document.getElementById('basisAuditBox').style.display = 'none';
  document.getElementById('statusBar').innerHTML =
    `Basis: <strong>${escHtml(file.name)} (${escHtml(data.count)})</strong>`;
}

async function resetPhysicsBasis() {
  const resp = await fetch('/api/reset_basis', { method: 'POST' });
  const data = await resp.json();
  if (resp.ok) {
    document.getElementById('basisAuditBox').style.display = 'none';
    document.getElementById('statusBar').innerHTML = gt('statusDefault');
  }
}

async function buildLocalBasis(fileList) {
  const files = Array.from(fileList || []);
  if (!files.length) return;
  const items = [];
  for (const f of files) {
    items.push({ filename: f.name, content_b64: await fileToB64(f) });
  }
  const resp = await fetch('/api/build_basis', {
    method: 'POST',
    headers: {'Content-Type': 'application/json'},
    body: JSON.stringify({ files: items })
  });
  const data = await resp.json();
  if (!resp.ok) { alert(data.error || 'Error building basis'); return; }
  document.getElementById('statusBar').innerHTML =
    `QC Basis: <strong>${escHtml(data.count)} (${escHtml(files.length)} files → qc_basis.json)</strong>`;

  const audits = data.purity_audit || [];
  const flagged = audits.filter(a => a.status !== 'CLEAN');
  const box = document.getElementById('basisAuditBox');
  box.style.display = 'block';
  if (!flagged.length) {
    box.style.background = '#f0fdf4';
    box.style.borderColor = '#86efac';
    box.innerHTML = `<strong>Basis Purity Audit:</strong> ${escHtml(audits.length)}/${escHtml(audits.length)} CLEAN.`;
  } else {
    box.style.background = '#fffbeb';
    box.style.borderColor = '#fcd34d';
    const lis = flagged.map(a =>
      `<li><strong>${escHtml(a.filename)}</strong> [${escHtml(a.slot_id)}] <span class="badge ${a.status==='REJECT_RECOMMENDED'?'b-alert':'b-warn'}">${escHtml(a.status)}</span>: ${escHtml((a.issues||[]).join(' | '))}</li>`
    ).join('');
    box.innerHTML = `<strong>Basis Purity Audit (${escHtml(flagged.length)}/${escHtml(audits.length)} flagged):</strong><ul class="compact">${lis}</ul>`;
  }

  const blob = new Blob([JSON.stringify(data.basis_json)], {type: 'application/json;charset=utf-8;'});
  const a = document.createElement('a');
  a.href = URL.createObjectURL(blob);
  a.download = 'qc_basis.json';
  a.click();
}

async function handleFiles(fileList) {
  const files = Array.from(fileList || []);
  if (!files.length) return;
  const modality = document.getElementById('modalitySelect').value;
  const sigMode = document.getElementById('signalModeSelect').value;
  const precisionProfile = document.getElementById('precisionProfileSelect') ? document.getElementById('precisionProfileSelect').value : 'strict_99';
  const bom = document.getElementById('bomInput').value;
  const tilt = document.getElementById('tiltSelect').value === 'true';

  for (const f of files) {
    const resp = await fetch('/api/analyze', {
      method: 'POST',
      headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({
        filename: f.name,
        content_b64: await fileToB64(f),
        modality,
        bom,
        harrick_tilt: tilt,
        precision_profile: precisionProfile,
        micro_mode: sigMode === 'micro',
        auto_denoise: sigMode !== 'raw',
        suppress_water_vapor: sigMode !== 'raw',
        auto_strip_nc_filter: sigMode !== 'raw'
      })
    });
    const data = await resp.json();
    if (!resp.ok) { alert(`Error ${f.name}: ${data.error}`); continue; }
    batchResults.unshift(data);
  }
  if (batchResults.length) {
    document.getElementById('btnExport').disabled = false;
    renderBatch();
    renderItem(batchResults[0]);
  }
}

async function runDemo() {
  const resp = await fetch('/api/demo');
  const data = await resp.json();
  batchResults = data.concat(batchResults);
  document.getElementById('btnExport').disabled = false;
  renderBatch();
  renderItem(batchResults[0]);
}

function badgeClass(level) {
  if (['LEVEL_3_SPECIFIC', 'BOM_CONSISTENT', 'EXPLAINED', 'CURED_ACRYLATE', 'PASS', 'CLEAN', 'IDENTICAL_MATCH', 'T4_EXACT_SPECIES', 'HIGH'].includes(level)) return 'b-ok';
  if (['LEVEL_2_FAMILY', 'PROBABLE_TRUNCATED', 'PARTIALLY_CURED', 'CAUTION', 'WARNING', 'WARN', 'SIMILAR_FAMILY_DIFFERENT_FORMULA', 'T3_POLYMER_FAMILY', 'T2_CHEMICAL_SUBCLASS', 'MODERATE', 'MEDIUM'].includes(level)) return 'b-warn';
  if (['OPEN_SET_ALERT', 'OPEN_SET_CONTAMINANT', 'BOM_UNEXPECTED_MATERIAL', 'UNCURED_MONOMER', 'SATURATED_OR_CORRUPTED', 'REJECT_RECOMMENDED', 'LOW_SNR_UNRELIABLE', 'IR_INACTIVE_SUSPECT', 'BATCH_DRIFT_WARNING', 'DIFFERENT_MATERIAL', 'FAIL', 'T0_ABSTAIN_INSUFFICIENT_EVIDENCE', 'ABSTAIN'].includes(level)) return 'b-alert';
  if (['DUAL_CRYSTAL_DEPTH_PROFILE', 'T1_DE_NOVO_STRUCTURAL_SKETCH', 'T3_COMPOSITE_BLEND'].includes(level)) return 'b-lab';
  return 'b-info';
}

function summarizeProcess(ax) {
  const tags = [];
  if (ax.methacrylate_cure_state !== 'NOT_APPLICABLE') {
    tags.push(`${ax.methacrylate_cure_state} (${ax.estimated_cure_conversion_pct ?? '-'}%)`);
  }
  if (ax.surface_wax_bloom) tags.push('WAX+');
  if (ax.oxidation_alert) tags.push('OXIDATION');
  if (ax.free_isocyanate_alert) tags.push('FREE -N=C=O');
  return tags.join(' • ') || ax.hydration_state;
}

function epVerdictDisplay(ep) {
  if (!ep) return '';
  if (currentLang === 'vi') return ep.verdict_label_vi || ep.verdict_label_en || '';
  if (currentLang === 'en') return ep.verdict_label_en || ep.verdict_label_vi || '';
  const famLoc = ep.family_id ? localizeFamily(ep.family_id, ep.verdict_label_en, ep.verdict_label_vi) : '';
  const enLbl = ep.verdict_label_en || ep.verdict_label_vi || '';
  return famLoc ? `${famLoc} — ${enLbl}` : enLbl;
}

function renderBatch() {
  const container = document.getElementById('batchContainer');
  container.style.display = batchResults.length > 1 ? 'block' : 'none';
  const tbody = document.querySelector('#batchTable tbody');
  tbody.innerHTML = '';
  batchResults.forEach((item, idx) => {
    const d = item.decision;
    const ax = d.axioms;
    const fr = d.forensics || {};
    const ep = d.expert_protocol || null;
    const labelDisp = (ep && epVerdictDisplay(ep)) || (currentLang === 'vi' ? (d.level3_material_vi || ax.de_novo_family_vi) : (d.level3_material || ax.de_novo_family)) || ax.de_novo_family;
    const tierBadge = ep
      ? `<span class="badge ${badgeClass(ep.verdict_tier)}">${escHtml(ep.verdict_tier.split('_')[0])} (${Math.round(ep.calibrated_reliability*100)}%)</span>`
      : `<span class="badge ${badgeClass(d.decision_level)}">${escHtml(d.decision_level)}</span>`;
    const tr = document.createElement('tr');
    tr.style.cursor = 'pointer';
    tr.onclick = () => renderItem(batchResults[idx]);
    tr.innerHTML = `<td><strong>${escHtml(item.filename)}</strong></td>
      <td>${tierBadge}</td>
      <td><span class="badge ${badgeClass(fr.quality_grade || 'PASS')}">${escHtml(fr.quality_grade || 'PASS')}</span></td>
      <td>${escHtml(fr.raw_snr ?? '-')}</td>
      <td>${d.residual.explained_r2.toFixed(3)}</td>
      <td><strong>${escHtml(labelDisp)}</strong></td>
      <td>${escHtml(summarizeProcess(ax))}</td>`;
    tbody.appendChild(tr);
  });
}

function renderItem(item) {
  currentSingleItem = item;
  document.getElementById('btn8DSingle').disabled = false;
  document.getElementById('resultPanel').style.display = 'block';
  const d = item.decision;
  const l1 = item.level1;
  const ax = d.axioms;
  const fr = d.forensics || {};
  const mi = d.microstructure || {};
  const ep = d.expert_protocol || null;

  document.getElementById('sampleTitle').textContent = item.filename;
  const mainDisp = (ep && epVerdictDisplay(ep))
    || (currentLang === 'vi' ? (d.level3_material_vi || ax.de_novo_family_vi) : (d.level3_material || ax.de_novo_family))
    || '';
  document.getElementById('samplePlainVi').textContent = mainDisp ? `${gt('verdictPrefix')} ${mainDisp}` : '';

  document.getElementById('sampleMeta').innerHTML =
    `<span>Modality: <strong>${escHtml(l1.modality)}</strong></span>` +
    `<span>Range: <strong>${escHtml(l1.wavenumber_range_cm1[0])}–${escHtml(l1.wavenumber_range_cm1[1])} cm⁻¹</strong></span>` +
    `<span>Raw SNR: <strong>${escHtml(fr.raw_snr ?? '—')}</strong></span>` +
    `<span>R²: <strong>${d.residual.explained_r2.toFixed(3)}</strong></span>` +
    `<span>s: <strong>${d.nonconformity_score.toFixed(3)}</strong></span>` +
    (d.far_ir_cutoff_warning ? `<span class="badge b-warn">&lt; 650 cm⁻¹ cutoff</span>` : '');

  document.getElementById('headlineBadges').innerHTML =
    (ep ? `<span class="badge ${badgeClass(ep.verdict_tier)}">${escHtml(ep.verdict_tier)} • P=${(ep.calibrated_reliability*100).toFixed(1)}%</span> ` : '') +
    `<span class="badge ${badgeClass(d.decision_level)}">${escHtml(d.decision_level)} (${Math.round(d.confidence*100)}%)</span> ` +
    `<span class="badge ${badgeClass(d.residual.disposition)}">${escHtml(d.residual.disposition)}</span> ` +
    (d.bom_status !== 'NOT_PROVIDED' ? `<span class="badge ${badgeClass(d.bom_status)}">${escHtml(d.bom_status)}</span>` : '');

  const epPanel = document.getElementById('epistemicPanel');
  if (ep && epPanel) {
    epPanel.style.display = 'block';
    document.getElementById('epTierBadge').innerHTML = `<span class="badge ${badgeClass(ep.verdict_tier)}">${escHtml(ep.verdict_tier)}</span>`;
    document.getElementById('epRelBadge').innerHTML = `<span class="badge ${badgeClass(ep.reliability_band)}">OOF P=${(ep.calibrated_reliability*100).toFixed(1)}% (${escHtml(ep.reliability_band)})</span>`;
    let errHtml = ep.self_error_detected
      ? `<span class="badge b-alert">SELF-ERROR INTERCEPTED</span>`
      : `<span class="badge b-ok">CONSISTENT</span>`;
    if (ep.plasticized_pvc_cutoff_alert) {
      errHtml += ` <span class="badge b-alert">MCT 650 cm⁻¹ CUTOFF (PVC)</span>`;
    }
    if (ep.kk_shadow_recovered) {
      errHtml += ` <span class="badge b-lab">AUTO-KK SHADOW (φ=${(ep.kk_phase_deg||0)>=0?'+':''}${(ep.kk_phase_deg||0).toFixed(1)}°, -${(ep.kk_neg_reduction_pct||0).toFixed(0)}%)</span>`;
    }
    document.getElementById('epSelfErrBadge').innerHTML = errHtml;
    document.getElementById('epFragBadge').innerHTML = `<span class="badge ${ep.fragility_score >= 0.45 ? 'b-warn' : 'b-info'}">Fragility: ${ep.fragility_score.toFixed(2)}</span>`;
    document.getElementById('epVerdictLabel').textContent = epVerdictDisplay(ep);
    const ch = ep.composite_hypothesis;
    let compTxt = '';
    if (ch) {
      const cNames = (ch.components && ch.components.length)
        ? ch.components.map(c => (currentLang === 'vi' ? c.name_vi : c.name_en) || c.species_id).join(' + ')
        : ((currentLang === 'vi' ? ch.primary_name_vi : ch.primary_name_en) + ' + ' + (currentLang === 'vi' ? ch.secondary_name_vi : ch.secondary_name_en));
      const nPeeled = (ch.resolved_peaks_cm1 || []).length;
      compTxt = ` [Stage 5.2B ${ch.n_components || 2}-comp: ${cNames} • cov ${Math.round(ch.joint_peak_coverage*100)}% • peeled ${nPeeled}]`;
    }
    const abstainTxt = currentLang === 'vi'
      ? (ep.abstention_explanation_vi || ep.verdict_tier_vi || '')
      : (ep.abstention_explanation_en || ep.verdict_tier_en || '');
    const sketchTxt = ep.novel_sketch
      ? ' ' + (currentLang === 'vi' ? (ep.novel_sketch.sketch_summary_vi || '') : (ep.novel_sketch.sketch_summary_en || ''))
      : '';
    document.getElementById('epAbstainNote').textContent = abstainTxt + compTxt + (ep.should_abstain ? sketchTxt : '');

    document.getElementById('epFalsificationGrid').innerHTML = (ep.falsification_checks || []).map(c => {
      const cTitle = currentLang === 'vi' ? c.title_vi : c.title_en;
      const cDetail = currentLang === 'vi' ? c.detail_vi : c.detail_en;
      return `<div class="kpi"><div class="k-lbl">${escHtml(c.check_id)}: ${escHtml(cTitle)}</div>` +
        `<div class="k-val"><span class="badge ${badgeClass(c.status)}">${escHtml(c.status)}</span></div>` +
        `<div class="k-sub">${escHtml(cDetail)}</div></div>`;
    }).join('');

    const elims = (ep.eliminated_competitors || []).slice(0, 5);
    document.getElementById('epElimList').innerHTML = elims.length
      ? elims.map(e => {
          const eName = currentLang === 'vi' ? e.name_vi : (e.name_en || e.name_vi);
          const eReas = currentLang === 'vi' ? ((e.reasons_vi && e.reasons_vi[0]) || '') : ((e.reasons_en && e.reasons_en[0]) || (e.reasons_vi && e.reasons_vi[0]) || '');
          return `<li><strong>${escHtml(eName)}:</strong> ${escHtml(eReas)}</li>`;
        }).join('')
      : `<li>${escHtml(gt('noElim'))}</li>`;

    const bs = (ep.blind_spots || []).slice(0, 3).map(b =>
      `<li><span class="badge b-warn">BLIND SPOT</span> <strong>${escHtml(b.band_cm1)} cm⁻¹:</strong> ${escHtml(currentLang === 'vi' ? b.assignment_vi : (b.assignment_en || b.assignment_vi))} — ${escHtml(currentLang === 'vi' ? b.reason_vi : (b.reason_en || b.reason_vi))}</li>`
    );
    const nx = (ep.next_experiments || []).slice(0, 3).map(n =>
      `<li><span class="badge b-lab">STEP ${escHtml(n.priority)}</span> <strong>${escHtml(currentLang === 'vi' ? n.action_vi : (n.action_en || n.action_vi))}</strong> — ${escHtml(currentLang === 'vi' ? n.rationale_vi : (n.rationale_en || n.rationale_vi))}</li>`
    );
    document.getElementById('epNextList').innerHTML = (bs.concat(nx)).join('') || `<li>${escHtml(gt('noNext'))}</li>`;
  } else if (epPanel) {
    epPanel.style.display = 'none';
  }

  document.getElementById('deNovoFamilyVi').textContent = (currentLang === 'vi' ? ax.de_novo_family_vi : ax.de_novo_family) || ax.de_novo_family;
  document.getElementById('deNovoFamily').textContent = `(${ax.de_novo_family})`;
  document.getElementById('deNovoRoleVi').textContent = (currentLang === 'vi' && ax.de_novo_role_vi) ? ax.de_novo_role_vi : '';
  document.getElementById('deNovoExp').textContent = ax.de_novo_explanation;

  let alertBadges = '';
  if (ax.methacrylate_cure_state !== 'NOT_APPLICABLE') {
    alertBadges += `<span class="badge ${badgeClass(ax.methacrylate_cure_state)}">SGA: ${escHtml(ax.methacrylate_cure_state)} (${escHtml(ax.estimated_cure_conversion_pct ?? '-')}%)</span> `;
  }
  if (ax.surface_wax_bloom) alertBadges += `<span class="badge b-warn">WAX+</span> `;
  if (ax.oxidation_alert) alertBadges += `<span class="badge b-alert">OXIDATION</span> `;
  if (ax.free_isocyanate_alert) alertBadges += `<span class="badge b-alert">FREE -N=C=O</span> `;
  document.getElementById('processAlerts').innerHTML = alertBadges || `<span class="badge b-ok">OK</span>`;

  let cureKpi = '';
  if (ax.methacrylate_cure_state !== 'NOT_APPLICABLE' && ax.estimated_cure_conversion_pct !== null) {
    const pct = Number(ax.estimated_cure_conversion_pct);
    const fillColor = pct >= 85 ? '#15803d' : (pct >= 45 ? '#d97706' : '#dc2626');
    cureKpi = `<div class="kpi"><div class="k-lbl">SGA Cure Conversion</div>
      <div class="k-val">${pct.toFixed(1)}%</div>
      <div class="gauge-track"><div class="gauge-fill" style="width:${Math.min(100, Math.max(0, pct))}%; background:${fillColor};"></div></div>
      <div class="k-sub">${escHtml(ax.methacrylate_cure_state)}</div></div>`;
  }

  document.getElementById('axiomKpis').innerHTML = `
    <div class="kpi"><div class="k-lbl">Carbonyl (C=O)</div><div class="k-val">${ax.carbonyl_peak_cm1 ? escHtml(ax.carbonyl_peak_cm1) + ' cm⁻¹' : 'None'}</div><div class="k-sub">${escHtml(ax.carbonyl_class)}</div></div>
    <div class="kpi"><div class="k-lbl">Alkyl (CH₂/CH₃ &amp; 720)</div><div class="k-val">${ax.ch2_ch3_ratio !== null ? escHtml(ax.ch2_ch3_ratio) : '—'} / ${ax.methylene_rock_720.toFixed(2)}</div><div class="k-sub">${ax.cis_unsaturation_3004 ? 'cis-3004 cm⁻¹' : 'Saturated'}</div></div>
    <div class="kpi"><div class="k-lbl">Aromaticity &amp; Hydration</div><div class="k-val">${ax.aromaticity_index.toFixed(2)} • ${escHtml(ax.hydration_state)}</div><div class="k-sub">${d.gated_out_slots.length ? 'Gated: ' + escHtml(d.gated_out_slots.join(', ')) : 'No gates'}</div></div>
    ${cureKpi}
  `;
  document.getElementById('axiomSignals').innerHTML = ax.diagnostic_signals.length
    ? ax.diagnostic_signals.map(s => `<span class="badge b-info" style="font-weight:500;">${escHtml(s)}</span>`).join(' ')
    : '<span class="muted">—</span>';

  document.getElementById('forensicsBadge').innerHTML = `<span class="badge ${badgeClass(fr.quality_grade || 'PASS')}">${escHtml(fr.quality_grade || 'PASS')}</span>`;
  const hisStr = (fr.his_operations && fr.his_operations.length) ? fr.his_operations.join(', ') : '—';
  document.getElementById('forensicsMeta').innerHTML =
    `<span>Raw SNR: <strong>${escHtml(fr.raw_snr ?? '-')}</strong></span>` +
    `<span>Max A: <strong>${escHtml(fr.max_raw_absorbance ?? '-')}</strong></span>` +
    `<span>Min A: <strong>${escHtml(fr.min_raw_absorbance ?? '-')}</strong></span>` +
    `<span>RES: <strong>${fr.resolution_cm1 ? escHtml(fr.resolution_cm1) + ' cm⁻¹' : '—'}</strong></span>` +
    `<span>Δbase Mie: <strong>${escHtml(fr.baseline_tilt_mie ?? 0)}</strong></span>` +
    `<span>HIS: <strong>${escHtml(hisStr)}</strong></span>` +
    (fr.decoded_origin ? `<span>Origin: <strong>${escHtml(fr.decoded_origin)}</strong></span>` : '');

  const advTags = [];
  if (fr.ir_inactive_suspect) advTags.push('<span class="badge b-alert">IR-INACTIVE / METAL</span>');
  if (fr.low_snr_unreliable) advTags.push('<span class="badge b-alert">SNR &lt; 10</span>');
  if (fr.denoised_applied) advTags.push('<span class="badge b-lab">Savitzky–Golay</span>');
  if (fr.water_vapor_interference) advTags.push(`<span class="badge ${fr.water_vapor_suppressed?'b-lab':'b-warn'}">${fr.water_vapor_suppressed?'H₂O Suppressed':'H₂O Vapor'}</span>`);
  if (fr.dispersive_distortion) advTags.push('<span class="badge b-alert">KK Dispersion</span>');
  if (fr.negative_ghost_peaks_cm1 && fr.negative_ghost_peaks_cm1.length) advTags.push(`<span class="badge b-alert">Ghost (${escHtml(fr.negative_ghost_peaks_cm1.join(', '))})</span>`);
  if (fr.straight_line_co2_edited) advTags.push('<span class="badge b-warn">CO₂ Flatline</span>');
  document.getElementById('adversarialBadges').innerHTML = advTags.join(' ');

  const gBox = document.getElementById('crystalGuidance');
  if (fr.recommended_crystal) {
    gBox.style.display = 'block';
    gBox.innerHTML = `<strong>Lab Guidance:</strong> ${escHtml(fr.recommended_crystal)}`;
  } else {
    gBox.style.display = 'none';
  }

  const fWarns = fr.warnings || [];
  document.getElementById('forensicsWarnings').innerHTML = fWarns.length
    ? `<ul class="compact" style="color:#92400e;">${fWarns.map(w => `<li>${escHtml(w)}</li>`).join('')}</ul>`
    : `<div class="muted" style="margin-top:6px;">${escHtml(gt('cleanSpectrum'))}</div>`;

  const microItems = [
    ...(mi.far_ir_signatures || []),
    ...(mi.mineral_oh_signatures || []),
    ...(mi.notes || []),
    ...(mi.surface_layer_hint ? [mi.surface_layer_hint] : []),
  ];
  document.getElementById('microBadge').innerHTML = fr.far_ir_available
    ? `<span class="badge b-lab">Far-IR &lt; 650 cm⁻¹</span>`
    : `<span class="badge b-info">650–3800 cm⁻¹</span>`;
  document.getElementById('microMeta').innerHTML =
    `<span>ATR hi/lo: <strong>${escHtml(mi.atr_depth_ratio_hi_lo ?? '—')}</strong></span>` +
    (mi.pp_isotacticity_index !== null && mi.pp_isotacticity_index !== undefined ? `<span>PP Iso: <strong>${escHtml(mi.pp_isotacticity_index)}</strong></span>` : '') +
    (mi.pet_crystallinity_index !== null && mi.pet_crystallinity_index !== undefined ? `<span>PET Cryst: <strong>${escHtml(mi.pet_crystallinity_index)}</strong></span>` : '') +
    (mi.carbonyl_aging_index !== null && mi.carbonyl_aging_index !== undefined ? `<span>CI: <strong>${escHtml(mi.carbonyl_aging_index)}</strong></span>` : '') +
    (mi.abs_butadiene_retention !== null && mi.abs_butadiene_retention !== undefined ? `<span>ABS Butadiene: <strong>${escHtml(mi.abs_butadiene_retention)}</strong></span>` : '') +
    (mi.thin_film_thickness_um ? `<span>Film ≈ <strong>${escHtml(mi.thin_film_thickness_um)} µm</strong></span>` : '');
  const d2Txt = (mi.second_deriv_shoulders_cm1 && mi.second_deriv_shoulders_cm1.length)
    ? `<div class="muted" style="margin-top:6px;"><strong>d²A/dν² shoulders:</strong> ${escHtml(mi.second_deriv_shoulders_cm1.join(', '))} cm⁻¹</div>`
    : '';
  document.getElementById('microList').innerHTML = (microItems.length
    ? `<ul class="compact">${microItems.map(x => `<li>${escHtml(x)}</li>`).join('')}</ul>`
    : `<div class="muted" style="margin-top:6px;">${escHtml(gt('noMicro'))}</div>`) + d2Txt;

  const epCommitted = !!(ep && ['T4_EXACT_SPECIES', 'T3_COMPOSITE_BLEND', 'T3_POLYMER_FAMILY'].includes(ep.verdict_tier));
  let sumHtml = '';
  const l3Disp = currentLang === 'vi' ? d.level3_material_vi : (d.level3_material || '');
  if (l3Disp) sumHtml += `<div><span style="color:#1e3a8a; font-weight:700;">${escHtml(l3Disp)}</span></div>`;
  if (d.level3_material && currentLang === 'vi') sumHtml += `<div><strong>Level 3:</strong> ${escHtml(d.level3_material)}</div>`;
  if (d.level2_families.length) sumHtml += `<div><strong>Level 2:</strong> ${escHtml(d.level2_families.join(' + '))}</div>`;
  if (d.abstention_reason) sumHtml += `<div style="margin-top:4px; color:#991b1b; font-weight:600;"><strong>Abstention:</strong> ${escHtml(d.abstention_reason)}</div>`;
  sumHtml += `<div class="muted" style="margin-top:4px;"><strong>r_C:</strong> ${escHtml((currentLang === 'vi' ? d.residual.disposition_vi : d.residual.disposition) || d.residual.notes)}` +
    (d.residual.unexplained_peaks_cm1.length ? ` (${escHtml(d.residual.unexplained_peaks_cm1.join(', '))} cm⁻¹)` : '') + `</div>`;
  if (d.bom_notes) sumHtml += `<div class="muted" style="margin-top:4px;"><strong>BOM:</strong> ${escHtml(d.bom_notes)}</div>`;
  document.getElementById('decisionSummary').innerHTML = sumHtml;

  const ct = document.querySelector('#compTable tbody');
  ct.innerHTML = d.components.length ? d.components.map(c => {
    const sh = c.shift_cm1 === 0 ? '0' : (c.shift_cm1 > 0 ? `+${c.shift_cm1}` : `${c.shift_cm1}`);
    const reason = c.peak_pursuit_reason || 'Global variance';
    const cLbl = currentLang === 'vi' ? (c.plain_label_vi || c.material_label) : c.material_label;
    const cSub = currentLang === 'vi' ? `${c.material_label} • ${c.role_hint_vi || c.family_label}` : c.family_label;
    return `<tr><td><strong>${escHtml(cLbl)}</strong><div class="muted">${escHtml(cSub)}</div></td>
      <td>${Math.round(c.weight_fraction*100)}%</td>
      <td>${escHtml(sh)} cm⁻¹</td>
      <td>${c.marginal_r2.toFixed(3)}</td>
      <td class="muted">${escHtml(reason)}</td></tr>`;
  }).join('') : (epCommitted
    ? `<tr><td colspan="5" class="muted">Stage 5 Verified: <strong>${escHtml(epVerdictDisplay(ep))}</strong></td></tr>`
    : '<tr><td colspan="5" class="muted">—</td></tr>');

  const lt = document.querySelector('#l1Table tbody');
  const activeL1 = l1.findings.filter(f => f.status !== 'ABSENT');
  lt.innerHTML = activeL1.length ? activeL1.map(f =>
    `<tr><td>${escHtml(f.label)}</td><td><span class="badge ${badgeClass(f.status)}">${escHtml(f.status)}</span></td><td>${Math.round(f.confidence*100)}%</td><td>${escHtml((f.supporting_peaks_cm1||[]).join(', ') || '-')}</td></tr>`
  ).join('') : '<tr><td colspan="4" class="muted">—</td></tr>';

  drawPlot(item.plot);
}

function drawPlot(plot) {
  const svg = document.getElementById('specSvg');
  const W = 1000, H = 300, padL = 46, padR = 16, padT = 16, padB = 34;
  const wn = plot.wn, y = plot.y, fit = plot.fit, res = plot.resid_pos;
  const xMin = 400, xMax = 4000;
  const mapX = v => padL + (xMax - v) / (xMax - xMin) * (W - padL - padR);
  const yMax = Math.max(0.05, ...y, ...fit);
  const mapY = v => H - padB - (Math.max(0, v) / yMax) * (H - padT - padB);
  const pathOf = (xs, arr) => arr.map((v, i) => `${i===0?'M':'L'}${mapX(xs[i]).toFixed(1)},${mapY(v).toFixed(1)}`).join(' ');

  let masksSvg = '';
  for (const [lo, hi] of (plot.masks || [])) {
    const x1 = mapX(hi), x2 = mapX(lo);
    masksSvg += `<rect x="${x1.toFixed(1)}" y="${padT}" width="${Math.max(1, x2-x1).toFixed(1)}" height="${H-padT-padB}" fill="#cbd5e1" opacity="0.38" />`;
  }
  let ticksSvg = '';
  for (let t = 4000; t >= 400; t -= 400) {
    const x = mapX(t);
    ticksSvg += `<line x1="${x}" y1="${padT}" x2="${x}" y2="${H-padB}" stroke="#e2e8f0" stroke-width="1"/>`;
    ticksSvg += `<text x="${x}" y="${H-12}" font-size="11" text-anchor="middle" fill="#64748b">${t}</text>`;
  }

  const wnFit = plot.wn_fit || wn;
  svg.innerHTML = `
    ${masksSvg}
    ${ticksSvg}
    <line x1="${padL}" y1="${H-padB}" x2="${W-padR}" y2="${H-padB}" stroke="#94a3b8" />
    <path d="${pathOf(wn, y)}" fill="none" stroke="#1e3a8a" stroke-width="1.8" />
    <path d="${pathOf(wnFit, fit)}" fill="none" stroke="#059669" stroke-width="1.5" stroke-dasharray="5,3" />
    <path d="${pathOf(wnFit, res)}" fill="none" stroke="#dc2626" stroke-width="1.3" opacity="0.85" />
    <text x="${W/2}" y="${H-1}" font-size="11" text-anchor="middle" fill="#475569">${escHtml(gt('svgXLabel'))}</text>
  `;
}

// ==================== TAB 2: SUBTRACTION ====================
function onAlphaSlide(val) {
  document.getElementById('alphaValLbl').textContent = `α = ${parseFloat(val).toFixed(2)}`;
  if (!(subState.fileA && subState.fileB)) return;
  clearTimeout(alphaDebounce);
  alphaDebounce = setTimeout(() => runSubtraction(parseFloat(val)), 180);
}

async function runSubtraction(manualAlpha) {
  if (!(subState.fileA && subState.fileB)) return;
  const resp = await fetch('/api/subtract', {
    method: 'POST',
    headers: {'Content-Type': 'application/json'},
    body: JSON.stringify({
      sample: subState.fileA,
      reference: subState.fileB,
      modality_a: document.getElementById('subModA').value,
      modality_b: document.getElementById('subModB').value,
      alpha: manualAlpha,
      cross_crystal_harrick: document.getElementById('subHarrick').value === 'true'
    })
  });
  const data = await resp.json();
  if (!resp.ok) { alert(data.error || 'Subtraction error'); return; }
  subState.lastRes = data.residual_analysis;
  subState.lastPayload = data;
  document.getElementById('btnInspectRes').disabled = false;
  document.getElementById('btn8DSub').disabled = false;
  if (manualAlpha === null) {
    document.getElementById('alphaSlider').value = Math.min(2.5, data.subtraction.optimal_alpha).toFixed(2);
    document.getElementById('alphaValLbl').textContent = `Auto α = ${data.subtraction.optimal_alpha.toFixed(3)}`;
  }
  renderSubResult(data);
}

function renderSubResult(data) {
  const sub = data.subtraction;
  document.getElementById('subResultPanel').style.display = 'block';
  document.getElementById('subSummaryBox').textContent = sub.summary_vi;
  document.getElementById('subKpis').innerHTML = `
    <div class="kpi"><div class="k-lbl">α &amp; δ</div><div class="k-val">${sub.optimal_alpha.toFixed(3)} • ${sub.optimal_shift_cm1 >= 0 ? '+' : ''}${sub.optimal_shift_cm1} cm⁻¹</div><div class="k-sub">${sub.cross_crystal_harrick_applied ? 'Harrick 1/ν' : 'Same modality'}</div></div>
    <div class="kpi"><div class="k-lbl">Removed Variance</div><div class="k-val">${sub.removed_variance_pct.toFixed(1)}%</div><div class="k-sub">Max R: ${escHtml(sub.residual_peak_scale)}</div></div>
    <div class="kpi"><div class="k-lbl">Over-Subtraction</div><div class="k-val">${sub.over_subtraction_warning ? '<span style="color:#b91c1c;">YES (' + Math.round(sub.over_subtraction_ratio*100) + '%)</span>' : '<span style="color:#15803d;">OK (' + Math.round(sub.over_subtraction_ratio*100) + '%)</span>'}</div><div class="k-sub">Neg / Peak A</div></div>
    <div class="kpi"><div class="k-lbl">Residual SNR</div><div class="k-val">${escHtml(sub.residual_snr)}</div><div class="k-sub">Ready</div></div>
  `;

  const dec = data.residual_analysis.decision;
  const ax = dec.axioms;
  const viName = (currentLang === 'vi' ? dec.level3_material_vi : dec.level3_material) || ax.de_novo_family_vi || ax.de_novo_family;
  const compStr = dec.components.length
    ? dec.components.map(c => `<li><strong>${escHtml((currentLang === 'vi' ? c.plain_label_vi : null) || c.material_label)}</strong> (${Math.round(c.weight_fraction*100)}%, δ=${escHtml(c.shift_cm1)} cm⁻¹)</li>`).join('')
    : '<li class="muted">—</li>';
  document.getElementById('subResidualDecode').innerHTML = `
    <div class="vi-headline">${escHtml(viName)}</div>
    <div class="row-meta"><span class="badge ${badgeClass(dec.decision_level)}">${escHtml(dec.decision_level)}</span> <span>R² = <strong>${dec.residual.explained_r2.toFixed(3)}</strong></span></div>
    <div class="muted" style="margin-top:6px;"><strong>Axioms:</strong> ${escHtml(ax.de_novo_explanation)}</div>
    <ul class="compact">${compStr}</ul>
  `;

  const pt = document.querySelector('#subPeakTable tbody');
  pt.innerHTML = (sub.top_residual_peaks_cm1 || []).length
    ? sub.top_residual_peaks_cm1.map(p => `<tr><td><strong>${escHtml(p.wavenumber_cm1)}</strong></td><td>${escHtml(p.absorbance)}</td><td>${escHtml(p.hint_vi)}</td></tr>`).join('')
    : '<tr><td colspan="3" class="muted">—</td></tr>';

  drawSignedTriplePlot('subSvg', sub.wavenumbers, sub.sample_curve, sub.scaled_ref_curve, sub.residual_curve, '#1e3a8a', '#64748b', '#dc2626');
}

function inspectResidualInTab1() {
  if (!subState.lastRes) return;
  batchResults.unshift(subState.lastRes);
  document.getElementById('btnExport').disabled = false;
  renderBatch();
  renderItem(subState.lastRes);
  switchTab('tabSingle', document.querySelectorAll('.tab-btn')[0]);
}

// ==================== TAB 3: COMPARE A vs B / Ge vs Di ====================
async function runComparison() {
  if (!(cmpState.fileA && cmpState.fileB)) return;
  const resp = await fetch('/api/compare', {
    method: 'POST',
    headers: {'Content-Type': 'application/json'},
    body: JSON.stringify({
      sample_a: cmpState.fileA,
      sample_b: cmpState.fileB,
      modality_a: document.getElementById('cmpModA').value,
      modality_b: document.getElementById('cmpModB').value,
    })
  });
  const c = await resp.json();
  if (!resp.ok) { alert(c.error || 'Compare error'); return; }
  cmpState.lastPayload = c;
  document.getElementById('btn8DCmp').disabled = false;
  renderCmpResult(c);
}

function renderCmpResult(c) {
  document.getElementById('cmpResultPanel').style.display = 'block';
  const vBox = document.getElementById('cmpVerdictBox');
  vBox.innerHTML = `<span class="badge ${badgeClass(c.verdict)}">${escHtml(c.verdict)}</span> &nbsp; ${escHtml(c.verdict_vi)}`;
  vBox.style.background = c.verdict === 'IDENTICAL_MATCH' ? '#f0fdf4' : (c.verdict === 'DUAL_CRYSTAL_DEPTH_PROFILE' ? '#f0fdfa' : '#fef2f2');

  document.getElementById('cmpKpis').innerHTML = `
    <div class="kpi"><div class="k-lbl">Hybrid Score</div><div class="k-val">${(c.hybrid_score*100).toFixed(1)}%</div><div class="k-sub">δ = ${c.optimal_shift_cm1 >= 0 ? '+' : ''}${escHtml(c.optimal_shift_cm1)} cm⁻¹</div></div>
    <div class="kpi"><div class="k-lbl">Global Cosine</div><div class="k-val">${(c.global_cosine*100).toFixed(1)}%</div><div class="k-sub">${c.cross_crystal_harrick_applied ? 'Harrick 1/ν' : 'Same modality'}</div></div>
    <div class="kpi"><div class="k-lbl">1st-Deriv Corr</div><div class="k-val">${(c.first_deriv_corr*100).toFixed(1)}%</div><div class="k-sub">Shape match</div></div>
    <div class="kpi"><div class="k-lbl">Fingerprint (650–1800)</div><div class="k-val">${(c.fingerprint_cosine*100).toFixed(1)}%</div><div class="k-sub">A: ${escHtml(c.modality_a)} • B: ${escHtml(c.modality_b)}</div></div>
  `;

  const dBox = document.getElementById('cmpDriftBox');
  if (c.process_drift_notes && c.process_drift_notes.length) {
    dBox.style.display = 'block';
    dBox.innerHTML = `<strong>Audit:</strong><ul class="compact">${c.process_drift_notes.map(n => `<li>${escHtml(n)}</li>`).join('')}</ul>`;
  } else {
    dBox.style.display = 'none';
  }

  const tA = document.querySelector('#cmpTableA tbody');
  tA.innerHTML = (c.excess_in_a || []).length
    ? c.excess_in_a.map(p => `<tr><td><strong>${escHtml(p.wavenumber_cm1)}</strong></td><td>+${escHtml(p.delta_norm)}</td><td>${escHtml(p.hint_vi)}</td></tr>`).join('')
    : '<tr><td colspan="3" class="muted">—</td></tr>';
  const tB = document.querySelector('#cmpTableB tbody');
  tB.innerHTML = (c.excess_in_b || []).length
    ? c.excess_in_b.map(p => `<tr><td><strong>${escHtml(p.wavenumber_cm1)}</strong></td><td>-${escHtml(p.delta_norm)}</td><td>${escHtml(p.hint_vi)}</td></tr>`).join('')
    : '<tr><td colspan="3" class="muted">—</td></tr>';

  drawSignedTriplePlot('cmpSvg', c.wavenumbers, c.curve_a_norm, c.curve_b_norm, c.diff_curve, '#1e3a8a', '#0f766e', '#dc2626');
}

// ==================== TAB 4: OFFLINE COMPANY FOLDER MATCHER ====================
async function runFolderSearch() {
  if (!fldState.fileQ) return;
  const folderPath = document.getElementById('folderPathInput').value.trim();
  if (!folderPath) { alert('Folder path required.'); return; }
  document.getElementById('folderStatus').textContent = '...';
  const t0 = performance.now();
  const resp = await fetch('/api/search_folder', {
    method: 'POST',
    headers: {'Content-Type': 'application/json'},
    body: JSON.stringify({
      query: fldState.fileQ,
      folder_path: folderPath,
      top_k: parseInt(document.getElementById('folderTopK').value, 10) || 8
    })
  });
  const data = await resp.json();
  if (!resp.ok) {
    document.getElementById('folderStatus').innerHTML = `<span style="color:#b91c1c;">${escHtml(data.error)}</span>`;
    return;
  }
  const dt = ((performance.now() - t0) / 1000).toFixed(2);
  fldState.lastSearch = data;
  fldState.lastFolder = folderPath;
  document.getElementById('folderStatus').innerHTML = `<strong>${escHtml(dt)}s</strong> • <strong>${escHtml(data.hits.length)}</strong> hits in <code>${escHtml(folderPath)}</code>.`;
  renderFolderSearchResult(data, folderPath);
}

function renderFolderSearchResult(data) {
  document.getElementById('folderResultPanel').style.display = 'block';
  const tb = document.querySelector('#folderTable tbody');
  tb.innerHTML = data.hits.map(h => `<tr>
    <td><strong>#${escHtml(h.rank)}</strong></td>
    <td><strong>${escHtml(h.filename)}</strong><div class="muted">${escHtml(h.decoded_name)}</div></td>
    <td>${escHtml(h.plain_label_vi)}</td>
    <td><span class="badge ${h.hybrid_score>=0.92?'b-ok':(h.hybrid_score>=0.80?'b-warn':'b-info')}">${(h.hybrid_score*100).toFixed(1)}%</span></td>
    <td>${(h.global_cosine*100).toFixed(1)}%</td>
    <td>${(h.first_deriv_corr*100).toFixed(1)}%</td>
    <td>${(h.fingerprint_cosine*100).toFixed(1)}%</td>
    <td>${h.optimal_shift_cm1 >= 0 ? '+' : ''}${escHtml(h.optimal_shift_cm1)}</td>
    <td class="muted">${escHtml(h.modality)}</td>
  </tr>`).join('') || '<tr><td colspan="9" class="muted">—</td></tr>';
}

async function runFolderAudit() {
  const folderPath = document.getElementById('folderPathInput').value.trim();
  if (!folderPath) { alert('Folder path required.'); return; }
  document.getElementById('folderStatus').textContent = '...';
  const t0 = performance.now();
  const resp = await fetch('/api/audit_folder', {
    method: 'POST',
    headers: {'Content-Type': 'application/json'},
    body: JSON.stringify({ folder_path: folderPath })
  });
  const rep = await resp.json();
  if (!resp.ok) {
    document.getElementById('folderStatus').innerHTML = `<span style="color:#b91c1c;">${escHtml(rep.error)}</span>`;
    return;
  }
  const dt = ((performance.now() - t0) / 1000).toFixed(2);
  fldState.lastAudit = rep;
  document.getElementById('folderStatus').innerHTML = `<strong>${escHtml(dt)}s</strong> • <strong>${escHtml(rep.total_scanned)}</strong> files.`;
  renderFolderAuditResult(rep);
}

function renderFolderAuditResult(rep) {
  document.getElementById('folderAuditPanel').style.display = 'block';
  document.getElementById('folderAuditSummary').textContent = currentLang === 'vi' ? rep.summary_vi : (rep.summary_en || rep.summary_vi);
  const ic = rep.issue_counts || {};
  document.getElementById('folderAuditKpis').innerHTML = `
    <div class="kpi"><div class="k-lbl">Scanned</div><div class="k-val">${escHtml(rep.total_scanned)}</div><div class="k-sub">${escHtml(rep.clean_count)} clean • ${escHtml(rep.flagged_sample_count)} flagged</div></div>
    <div class="kpi"><div class="k-lbl">LABEL_CONFLICT</div><div class="k-val">${escHtml(ic.LABEL_CONFLICT || 0)}</div><div class="k-sub">Misfiled labels</div></div>
    <div class="kpi"><div class="k-lbl">OOD / Blend</div><div class="k-val">${escHtml((ic.OOD_IN_PURE_FOLDER || 0) + (ic.COMPOSITE_IN_PURE_FOLDER || 0))}</div><div class="k-sub">OOD: ${escHtml(ic.OOD_IN_PURE_FOLDER || 0)} • Blend: ${escHtml(ic.COMPOSITE_IN_PURE_FOLDER || 0)}</div></div>
    <div class="kpi"><div class="k-lbl">Dup / MCT / T0</div><div class="k-val">${escHtml((ic.DUPLICATE_SPECTRUM || 0) + (ic.DETECTOR_CUTOFF_RISK || 0) + (ic.QUALITY_REJECT || 0))}</div><div class="k-sub">Dup: ${escHtml(ic.DUPLICATE_SPECTRUM || 0)} • MCT: ${escHtml(ic.DETECTOR_CUTOFF_RISK || 0)} • T0: ${escHtml(ic.QUALITY_REJECT || 0)}</div></div>
  `;
  const tb = document.querySelector('#folderAuditTable tbody');
  const fds = rep.findings || [];
  tb.innerHTML = fds.map(f => {
    const expTxt = currentLang === 'vi' ? f.explanation_vi : (f.explanation_en || f.explanation_vi);
    const actTxt = currentLang === 'vi' ? f.recommended_action_vi : (f.recommended_action_en || f.recommended_action_vi);
    return `<tr>
      <td><span class="badge ${badgeClass(f.severity)}">${escHtml(f.severity)}</span></td>
      <td><strong>${escHtml(f.issue_type)}</strong></td>
      <td><strong>${escHtml(f.sample_name)}</strong></td>
      <td>${escHtml(f.folder_label)}<div class="muted">${escHtml(f.expected_family || '—')}</div></td>
      <td><span class="badge ${badgeClass(f.predicted_tier)}">${escHtml(f.predicted_tier)}</span><div class="muted">${escHtml(f.predicted_family || '—')} (P=${(f.calibrated_reliability*100).toFixed(0)}%)</div></td>
      <td><div>${escHtml(expTxt)}</div><div class="muted" style="margin-top:3px;"><strong>Action:</strong> ${escHtml(actTxt)}</div></td>
    </tr>`;
  }).join('') || '<tr><td colspan="6" class="muted">CLEAN</td></tr>';
}

function drawSignedTriplePlot(svgId, wn, c1, c2, c3, col1, col2, col3) {
  const svg = document.getElementById(svgId);
  const W = 1000, H = 300, padL = 46, padR = 16, padT = 16, padB = 34;
  if (!wn || !wn.length) { svg.innerHTML = ''; return; }
  const xMin = Math.min(...wn), xMax = Math.max(...wn);
  const mapX = v => padL + (xMax - v) / Math.max(xMax - xMin, 1) * (W - padL - padR);
  const yMax = Math.max(0.08, ...c1, ...c2, ...c3);
  const yMin = Math.min(-0.05, ...c3);
  const mapY = v => H - padB - ((v - yMin) / Math.max(yMax - yMin, 1e-4)) * (H - padT - padB);
  const pathOf = arr => arr.map((v, i) => `${i===0?'M':'L'}${mapX(wn[i]).toFixed(1)},${mapY(v).toFixed(1)}`).join(' ');

  let ticksSvg = '';
  for (let t = 3600; t >= 600; t -= 400) {
    if (t < xMin || t > xMax) continue;
    const x = mapX(t);
    ticksSvg += `<line x1="${x}" y1="${padT}" x2="${x}" y2="${H-padB}" stroke="#e2e8f0" stroke-width="1"/>`;
    ticksSvg += `<text x="${x}" y="${H-12}" font-size="11" text-anchor="middle" fill="#64748b">${t}</text>`;
  }
  const y0 = mapY(0);
  svg.innerHTML = `
    ${ticksSvg}
    <line x1="${padL}" y1="${y0.toFixed(1)}" x2="${W-padR}" y2="${y0.toFixed(1)}" stroke="#94a3b8" stroke-dasharray="3,3" />
    <path d="${pathOf(c1)}" fill="none" stroke="${col1}" stroke-width="1.7" />
    <path d="${pathOf(c2)}" fill="none" stroke="${col2}" stroke-width="1.4" stroke-dasharray="5,3" />
    <path d="${pathOf(c3)}" fill="none" stroke="${col3}" stroke-width="1.7" />
    <text x="${W/2}" y="${H-1}" font-size="11" text-anchor="middle" fill="#475569">${escHtml(gt('svgXShort'))}</text>
  `;
}

function drawMultiCurvePlot(svgId, wn, curves) {
  const svg = document.getElementById(svgId);
  const W = 1000, H = 300, padL = 46, padR = 16, padT = 16, padB = 34;
  if (!wn || !wn.length || !curves || !curves.length) { svg.innerHTML = ''; return; }
  const xMin = Math.min(...wn), xMax = Math.max(...wn);
  const mapX = v => padL + (xMax - v) / Math.max(xMax - xMin, 1) * (W - padL - padR);
  const allVals = curves.flatMap(c => c.vals || []);
  const yMax = Math.max(0.08, ...allVals);
  const yMin = Math.min(0.0, ...allVals);
  const mapY = v => H - padB - ((v - yMin) / Math.max(yMax - yMin, 1e-4)) * (H - padT - padB);
  const pathOf = arr => arr.map((v, i) => `${i===0?'M':'L'}${mapX(wn[i]).toFixed(1)},${mapY(v).toFixed(1)}`).join(' ');

  let ticksSvg = '';
  for (let t = 3600; t >= 600; t -= 400) {
    if (t < xMin || t > xMax) continue;
    const x = mapX(t);
    ticksSvg += `<line x1="${x}" y1="${padT}" x2="${x}" y2="${H-padB}" stroke="#e2e8f0" stroke-width="1"/>`;
    ticksSvg += `<text x="${x}" y="${H-12}" font-size="11" text-anchor="middle" fill="#64748b">${t}</text>`;
  }
  const y0 = mapY(0);
  const paths = curves.map(c => `<path d="${pathOf(c.vals)}" fill="none" stroke="${c.color}" stroke-width="${c.width || 1.7}" ${c.dash ? `stroke-dasharray="${c.dash}"` : ''} />`).join('');
  svg.innerHTML = `
    ${ticksSvg}
    <line x1="${padL}" y1="${y0.toFixed(1)}" x2="${W-padR}" y2="${y0.toFixed(1)}" stroke="#94a3b8" stroke-dasharray="3,3" />
    ${paths}
    <text x="${W/2}" y="${H-1}" font-size="11" text-anchor="middle" fill="#475569">${escHtml(gt('svgXShort'))}</text>
  `;
}

// ==================== TAB 5: KRAMERS-KRONIG DISPERSION RECOVERY ====================
function onPhiSlide(val) {
  const v = parseFloat(val);
  document.getElementById('kkPhiLbl').textContent = `φ = ${v >= 0 ? '+' : ''}${v.toFixed(1)}°`;
  if (!kkState.file) return;
  clearTimeout(phiDebounce);
  phiDebounce = setTimeout(() => runKK(v), 220);
}

async function runKK(manualPhi) {
  if (!kkState.file) return;
  const resp = await fetch('/api/kk_recover', {
    method: 'POST',
    headers: {'Content-Type': 'application/json'},
    body: JSON.stringify({ sample: kkState.file, phase_deg: manualPhi })
  });
  const data = await resp.json();
  if (!resp.ok) { alert(data.error || 'KK error'); return; }
  kkState.lastPayload = data;
  document.getElementById('btnInspectKK').disabled = false;
  document.getElementById('btn8DKK').disabled = false;
  if (manualPhi === null) {
    document.getElementById('kkPhiSlider').value = data.kk.optimal_phase_deg;
    document.getElementById('kkPhiLbl').textContent = data.kk.applied
      ? `Auto φ* = ${data.kk.optimal_phase_deg >= 0 ? '+' : ''}${data.kk.optimal_phase_deg}°`
      : '0° (Clean Guard)';
  }
  renderKKResult(data);
}

function renderKKResult(data) {
  const kk = data.kk;
  document.getElementById('kkResultPanel').style.display = 'block';
  document.getElementById('kkSummaryBox').textContent = kk.summary_vi;
  document.getElementById('kkKpis').innerHTML = `
    <div class="kpi"><div class="k-lbl">Phase φ*</div><div class="k-val">${kk.applied ? (kk.optimal_phase_deg>=0?'+':'')+escHtml(kk.optimal_phase_deg)+'°' : '0°'}</div><div class="k-sub">${kk.applied ? 'Hilbert rotated' : 'Clean guard'}</div></div>
    <div class="kpi"><div class="k-lbl">Negative Dip Reduction</div><div class="k-val">${kk.negative_dip_reduction_pct.toFixed(1)}%</div><div class="k-sub">${escHtml(kk.before_neg_energy_ratio)} → ${escHtml(kk.after_neg_energy_ratio)}</div></div>
    <div class="kpi"><div class="k-lbl">Peak Shift Restored</div><div class="k-val">${kk.peak_shift_restored_cm1 >= 0 ? '+' : ''}${escHtml(kk.peak_shift_restored_cm1)} cm⁻¹</div><div class="k-sub">${escHtml(kk.major_peak_before_cm1 ?? '—')} → ${escHtml(kk.major_peak_after_cm1 ?? '—')} cm⁻¹</div></div>
    <div class="kpi"><div class="k-lbl">Post-KK R²</div><div class="k-val">${data.recovered_analysis.decision.residual.explained_r2.toFixed(3)}</div><div class="k-sub">${escHtml(data.recovered_analysis.decision.decision_level)}</div></div>
  `;

  drawMultiCurvePlot('kkSvg', kk.wavenumbers, [
    { vals: kk.before_curve, color: '#64748b', width: 1.4, dash: '5,3' },
    { vals: kk.after_curve, color: '#1e3a8a', width: 1.9 },
  ]);

  const dec = data.recovered_analysis.decision;
  const ax = dec.axioms;
  const viName = (currentLang === 'vi' ? dec.level3_material_vi : dec.level3_material) || ax.de_novo_family_vi || ax.de_novo_family;
  const compLi = dec.components.length
    ? dec.components.map(c => `<li><strong>${escHtml((currentLang === 'vi' ? c.plain_label_vi : null) || c.material_label)}</strong> (${Math.round(c.weight_fraction*100)}%, δ=${escHtml(c.shift_cm1)} cm⁻¹)</li>`).join('')
    : '<li class="muted">—</li>';
  document.getElementById('kkDecodeBox').innerHTML = `
    <strong>Post-KK Identification:</strong>
    <div class="vi-headline">${escHtml(viName)}</div>
    <div class="muted" style="margin-top:4px;">${escHtml(ax.de_novo_explanation)}</div>
    <ul class="compact">${compLi}</ul>
  `;
}

function inspectKKInTab1() {
  if (!kkState.lastPayload || !kkState.lastPayload.recovered_analysis) return;
  batchResults.unshift(kkState.lastPayload.recovered_analysis);
  document.getElementById('btnExport').disabled = false;
  renderBatch();
  renderItem(kkState.lastPayload.recovered_analysis);
  switchTab('tabSingle', document.querySelectorAll('.tab-btn')[0]);
}

// ==================== TAB 6: BLIND MULTI-POINT MCR-ALS ====================
async function runMCR() {
  if (mcrState.files.length < 2) return;
  const kSel = document.getElementById('mcrNumComp').value;
  document.getElementById('mcrStatus').textContent = 'SVD + SIMPLISMA + MCR-ALS...';
  const resp = await fetch('/api/mcr_als', {
    method: 'POST',
    headers: {'Content-Type': 'application/json'},
    body: JSON.stringify({
      files: mcrState.files,
      n_components: kSel === 'auto' ? null : parseInt(kSel, 10)
    })
  });
  const m = await resp.json();
  if (!resp.ok) {
    document.getElementById('mcrStatus').innerHTML = `<span style="color:#b91c1c;">${escHtml(m.error)}</span>`;
    return;
  }
  mcrState.lastPayload = m;
  document.getElementById('btn8DMCR').disabled = false;
  document.getElementById('mcrStatus').textContent = `K=${m.n_components}, N=${m.n_spots} (R² = ${m.explained_r2.toFixed(4)})`;
  renderMCRResult(m);
}

function renderMCRResult(m) {
  document.getElementById('mcrResultPanel').style.display = 'block';
  const sBox = document.getElementById('mcrSummaryBox');
  sBox.textContent = m.summary_vi;
  sBox.style.background = m.collinearity_warning ? '#fef2f2' : '#f0fdf4';
  sBox.style.borderColor = m.collinearity_warning ? '#fecaca' : '#bbf7d0';

  document.getElementById('mcrKpis').innerHTML = `
    <div class="kpi"><div class="k-lbl">Spots → Components</div><div class="k-val">${escHtml(m.n_spots)} → ${escHtml(m.n_components)}</div><div class="k-sub">Reference-Free</div></div>
    <div class="kpi"><div class="k-lbl">Matrix R²</div><div class="k-val">${m.explained_r2.toFixed(4)}</div><div class="k-sub">LOF = ${m.lack_of_fit_pct.toFixed(2)}%</div></div>
    <div class="kpi"><div class="k-lbl">SVD Ambiguity</div><div class="k-val"><span class="badge ${m.rotational_ambiguity_risk==='LOW'?'b-ok':(m.rotational_ambiguity_risk==='MODERATE'?'b-warn':'b-alert')}">${escHtml(m.rotational_ambiguity_risk)}</span></div><div class="k-sub">${escHtml((m.singular_value_ratios||[]).slice(0,4).join(', '))}</div></div>
  `;

  const palette = ['#1e3a8a', '#0f766e', '#dc2626', '#9333ea'];
  drawMultiCurvePlot('mcrSvg', m.wavenumbers, m.components.map((c, idx) => ({
    vals: c.spectrum_curve, color: palette[idx % palette.length], width: 1.8
  })));
  document.getElementById('mcrLegend').innerHTML = m.components.map((c, idx) =>
    `<span><strong style="color:${palette[idx % palette.length]};">━</strong> C${escHtml(c.component_index)}: ${escHtml(c.label_vi)}</span>`
  ).join('');

  document.querySelector('#mcrCompTable tbody').innerHTML = m.components.map((c, idx) => `
    <tr>
      <td><strong style="color:${palette[idx % palette.length]};">C${escHtml(c.component_index)}</strong></td>
      <td><strong>${escHtml(c.label_vi)}</strong><div class="muted">${escHtml(c.de_novo_family)} • ${escHtml(c.decision_level)}</div></td>
      <td>${c.explained_r2.toFixed(3)}</td>
      <td class="muted">${escHtml((c.top_peaks_cm1 || []).join(', '))}</td>
    </tr>
  `).join('');

  document.querySelector('#mcrConcTable tbody').innerHTML = m.spot_labels.map((lbl, sIdx) => {
    const bars = m.components.map((c, idx) => {
      const pct = Number(c.spot_fractions_pct[sIdx]);
      return `<div style="font-size:12px;"><span class="bar-mini" style="width:${Math.max(4, pct * 1.1)}px; background:${palette[idx % palette.length]};"></span>C${escHtml(c.component_index)}: <strong>${pct.toFixed(1)}%</strong></div>`;
    }).join('');
    return `<tr><td><strong>${escHtml(lbl)}</strong></td><td>${bars}</td></tr>`;
  }).join('');
}

// ==================== 1-CLICK 8D FORENSIC REPORT MODAL ====================
function open8DModal(mode) {
  active8DMode = mode;
  document.getElementById('modal8dSubtitle').textContent = gt('m8dTitle') + ` [${mode.toUpperCase()}]`;
  if (mode === 'single' && currentSingleItem && !document.getElementById('m8dPart').value) {
    document.getElementById('m8dPart').value = currentSingleItem.filename || '';
  }
  document.getElementById('modal8d').classList.add('open');
}

function close8DModal() {
  document.getElementById('modal8d').classList.remove('open');
}

async function submit8DReport(openPrintWindow) {
  const payloadMap = {
    single: currentSingleItem,
    subtract: subState.lastPayload,
    compare: cmpState.lastPayload,
    kk: kkState.lastPayload,
    mcr: mcrState.lastPayload,
  };
  const payload = payloadMap[active8DMode];
  if (!payload) { alert('No analysis result available.'); return; }
  const sourceFilename = (active8DMode === 'single' && currentSingleItem?.filename)
    || (active8DMode === 'subtract' && subState.fileA?.filename)
    || (active8DMode === 'compare' && cmpState.fileA?.filename)
    || (active8DMode === 'kk' && kkState.file?.filename)
    || (active8DMode === 'mcr' && mcrState.files[0]?.filename)
    || '';
  const sourceSha = payload.source_sha256 || '';
  const resp = await fetch('/api/report_8d', {
    method: 'POST',
    headers: {'Content-Type': 'application/json'},
    body: JSON.stringify({
      mode: active8DMode,
      lang: currentLang,
      payload,
      meta: {
        case_id: document.getElementById('m8dCase').value.trim() || '8D-FTIR-AUTO',
        part_name: document.getElementById('m8dPart').value.trim() || sourceFilename,
        lot_number: document.getElementById('m8dLot').value.trim(),
        customer: document.getElementById('m8dCust').value.trim(),
        analyst: document.getElementById('m8dAnalyst').value.trim() || 'QC Failure-Analysis Lab',
        source_filename: sourceFilename,
        source_sha256: sourceSha,
        notes: document.getElementById('m8dNotes').value.trim(),
        lang: currentLang,
      }
    })
  });
  if (!resp.ok) { const e = await resp.json().catch(() => ({})); alert(e.error || '8D export failed'); return; }
  const htmlText = await resp.text();
  close8DModal();
  const blob = new Blob([htmlText], {type: 'text/html;charset=utf-8;'});
  const blobUrl = URL.createObjectURL(blob);
  if (openPrintWindow) {
    const w = window.open(blobUrl, '_blank', 'noopener');
    if (w) return;
  }
  const a = document.createElement('a');
  a.href = blobUrl;
  const cid = (document.getElementById('m8dCase').value.trim() || '8D_Report').replace(/[^a-zA-Z0-9_-]/g, '_');
  a.download = `${cid}_${active8DMode}_${currentLang}.html`;
  a.click();
}

function exportCSV() {
  const header = [
    'filename','decision_level','quality_grade','raw_snr','denoised','water_vapor','dispersive_distortion',
    'negative_ghosts','ir_inactive','max_absorbance','co2_flatline','confidence','explained_r2',
    'nonconformity_score','plain_label_vi','de_novo_family','cure_state','cure_pct',
    'wax_bloom','oxidation_alert','far_ir_signals','mineral_oh_signals','pp_iso','pet_cryst',
    'carbonyl_aging_index','abs_butadiene','components','residual_disposition','bom_status'
  ];
  const rows = [header.join(',')];
  for (const item of batchResults) {
    const d = item.decision;
    const ax = d.axioms;
    const fr = d.forensics || {};
    const mi = d.microstructure || {};
    const comps = d.components.map(c => `${c.material_label} ${Math.round(c.weight_fraction*100)}% (d=${c.shift_cm1})`).join(' + ');
    const vi = d.level3_material_vi || ax.de_novo_family_vi || '';
    rows.push([
      csvCell(item.filename), csvCell(d.decision_level), csvCell(fr.quality_grade || ''), csvCell(fr.raw_snr ?? ''),
      csvCell(fr.denoised_applied ?? ''), csvCell(fr.water_vapor_interference ?? ''), csvCell(fr.dispersive_distortion ?? ''),
      csvCell((fr.negative_ghost_peaks_cm1||[]).join(';')), csvCell(fr.ir_inactive_suspect ?? ''),
      csvCell(fr.max_raw_absorbance ?? ''), csvCell(fr.straight_line_co2_edited ?? ''), csvCell(d.confidence), csvCell(d.residual.explained_r2),
      csvCell(d.nonconformity_score), csvCell(vi), csvCell(ax.de_novo_family), csvCell(ax.methacrylate_cure_state),
      csvCell(ax.estimated_cure_conversion_pct ?? ''), csvCell(ax.surface_wax_bloom), csvCell(ax.oxidation_alert),
      csvCell((mi.far_ir_signatures||[]).join('; ')), csvCell((mi.mineral_oh_signatures||[]).join('; ')),
      csvCell(mi.pp_isotacticity_index ?? ''), csvCell(mi.pet_crystallinity_index ?? ''), csvCell(mi.carbonyl_aging_index ?? ''),
      csvCell(mi.abs_butadiene_retention ?? ''), csvCell(comps), csvCell(d.residual.disposition), csvCell(d.bom_status)
    ].join(','));
  }
  const blob = new Blob([rows.join('\n')], {type: 'text/csv;charset=utf-8;'});
  const a = document.createElement('a');
  a.href = URL.createObjectURL(blob);
  a.download = 'spectra_axiom_v1_qc_report.csv';
  a.click();
}

async function refreshNativeInfo() {
  try {
    const r = await fetch('/api/v1/native_info');
    const d = await r.json();
    const el = document.getElementById('nativeBackendBadge');
    if (el) {
      el.textContent = d.available
        ? gt('backendC11', { ver: d.abi_version })
        : gt('backendPy');
    }
  } catch (e) {}
}

async function runFrontierOpticalAndDeNovo() {
  const f = document.getElementById('frontierFile').files[0];
  if (!f) { alert('Select an FTIR file (.0/.1/.2/.JDX).'); return; }
  const b64 = await fileToB64(f);
  const crys = document.getElementById('frontierCrystal').value;
  const out = document.getElementById('frontierOptOut');
  out.textContent = '...';
  const [rOpt, rDn] = await Promise.all([
    fetch('/api/v1/optical_invert', { method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({ filename: f.name, content_b64: b64, crystal: crys }) }).then(r => r.json()),
    fetch('/api/v1/denovo_physics', { method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({ filename: f.name, content_b64: b64 }) }).then(r => r.json()),
  ]);
  out.textContent = JSON.stringify({ optical_constants: rOpt.optical_constants || rOpt, denovo_physics: rDn.denovo_physics || rDn }, null, 2);
}

async function runFrontierMicrotome() {
  const dVal = parseFloat(document.getElementById('microtomeD').value || '0.35');
  const out = document.getElementById('frontierTomoOut');
  out.textContent = '...';
  const r = await fetch('/api/v1/tomography', { method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({ true_thickness_um: dVal }) });
  const d = await r.json();
  out.textContent = JSON.stringify(d, null, 2);
}

async function runFrontierFPA() {
  const out = document.getElementById('frontierTomoOut');
  out.textContent = '...';
  const r = await fetch('/api/v1/hyperspectral_demo', { method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({ side: 64 }) });
  const d = await r.json();
  out.textContent = JSON.stringify(d.fpa_summary || d, null, 2);
  if (d.dominant_grid) {
    const cv = document.getElementById('fpaCanvas');
    const ctx = cv.getContext('2d');
    const grid = d.dominant_grid;
    const h = grid.length, w = grid[0].length;
    const palette = { '-1': '#ef4444', '0': '#3b82f6', '1': '#10b981', '2': '#f59e0b', '3': '#8b5cf6', '4': '#06b6d4', '5': '#ec4899' };
    const sx = cv.width / w, sy = cv.height / h;
    for (let y = 0; y < h; y++) {
      for (let x = 0; x < w; x++) {
        ctx.fillStyle = palette[String(grid[y][x])] || '#64748b';
        ctx.fillRect(x * sx, y * sy, Math.ceil(sx), Math.ceil(sy));
      }
    }
  }
}

applyGuiLanguage(detectInitialGuiLang());
</script>
</body>
</html>
"""


def _infer_slot_from_filename(filename: str) -> tuple[str, str, str]:
    """Infer canonical physics-gate slot_id, family_label, and clean material_label from a pure QC filename."""
    stem = Path(filename).stem
    low = stem.lower()
    mapping = [
        (("ptfe", "teflon", "fluor"), "fluoropolymer", "Fluoropolymer", stem),
        (("silicone", "pdms", "vmq"), "silicone_pdms", "Siloxane (PDMS)", stem),
        (("caco3", "calcium_carb", "calcite"), "carbonate_caco3", "Carbonate Mineral", stem),
        (("aloh", "al(oh)", "aluminum_hydroxide"), "alumina_hydroxide", "Metal Hydroxide", stem),
        (("silica", "sio2", "talc", "mica", "kaolin", "glass"), "silicate_mineral", "Silicate Mineral", stem),
        (("polycarbonate", "_pc(", "_pc_", "pc("), "polycarbonate", "Polycarbonate", stem),
        (("pmma", "acrylic", "methacrylat"), "acrylic", "Acrylic / Methacrylate", stem),
        (("polyamide", "nylon", "pa6", "pa12", "pa66"), "polyamide", "Polyamide (Nylon)", stem),
        (("polyimide", "kapton", "pei", "upilex"), "polyimide", "Polyimide (PI/PEI)", stem),
        (("pet", "pbt", "polyester"), "polyester", "Aromatic Polyester", stem),
        (("tpu", "polyurethane", "pu("), "polyurethane", "Polyurethane", stem),
        (("abs", "ps(", "polystyrene", "hips", "sps"), "styrenic", "Styrenic Polymer", stem),
        (("epoxy", "phenolic"), "epoxy_phenolic", "Epoxy / Phenolic", stem),
        (("pvc", "vinyl_chlor"), "pvc_vinyl", "PVC (Polyvinyl Chloride)", stem),
        (("dop", "dehp", "dbp", "bbp", "dibp", "phthalate"), "phthalate_plasticizer", "Phthalate Plasticizer", stem),
        (("pp(", "pe(", "polypropylene", "polyethylene", "olefin"), "polyolefin", "Polyolefin (PE/PP)", stem),
    ]
    for keys, slot_id, fam, mat in mapping:
        if any(k in low for k in keys):
            return slot_id, fam, mat
    clean_slot = "".join(ch if ch.isalnum() else "_" for ch in low).strip("_")[:24] or "custom_qc"
    return clean_slot, "Custom QC Material", stem


_SAFE_SUFFIX_RE = re.compile(r"^\.[A-Za-z0-9]{1,8}$")
MAX_REQUEST_BODY_BYTES = 32 * 1024 * 1024
MAX_UPLOAD_FILES = 200
MAX_MCR_FILES = 32


def _load_b64_spectrum(
    item: dict,
    *,
    modality: str = "auto",
    auto_denoise: bool = True,
    suppress_water_vapor: bool = True,
    micro_mode: bool = False,
    auto_strip_nc_filter: bool = True,
) -> tuple[str, Spectrum]:
    fname = Path(str(item.get("filename", "sample.0"))).name or "sample.0"
    b64_val = item.get("content_b64")
    if not isinstance(b64_val, str) or not b64_val:
        raise ValueError("Missing or invalid 'content_b64' string.")
    if (len(b64_val) * 3) // 4 > MAX_REQUEST_BODY_BYTES:
        raise ValueError(f"Encoded payload exceeds maximum allowed size ({MAX_REQUEST_BODY_BYTES} bytes).")
    blob = base64.b64decode(b64_val, validate=False)
    if len(blob) > MAX_REQUEST_BODY_BYTES:
        raise ValueError(f"Decoded payload exceeds maximum allowed size ({MAX_REQUEST_BODY_BYTES} bytes).")
    raw_suffix = Path(fname).suffix
    safe_suffix = raw_suffix if _SAFE_SUFFIX_RE.match(raw_suffix) else ".0"
    with tempfile.NamedTemporaryFile(suffix=safe_suffix, delete=False) as tf:
        tf.write(blob)
        tmp_path = Path(tf.name)
    try:
        spec = load_opus_file(
            tmp_path,
            modality=modality,
            auto_denoise=auto_denoise,
            suppress_water_vapor=suppress_water_vapor,
            micro_mode=micro_mode,
            auto_strip_nc_filter=auto_strip_nc_filter,
        )
    finally:
        tmp_path.unlink(missing_ok=True)
    spec.metadata["file"] = fname
    spec.metadata["source_sha256"] = compute_sha256(blob)
    return fname, spec


def _build_plot_payload(spec: Spectrum, decision_components, basis: list[ArchetypeAtom]) -> dict:
    """Create downsampled full-range plot curves (including Far-IR <650 & Mineral O-H >3700) + shift-aligned Stage 3 fit."""
    wn_full = spec.wavenumbers
    y_full = np.maximum(spec.corrected, 0.0)
    stride_full = max(1, wn_full.size // 440)

    grid = basis[0].wavenumbers
    obs_lo = max(float(grid[0]), spec.min_wn)
    obs_hi = min(float(grid[-1]), spec.max_wn)
    active = (grid >= obs_lo) & (grid <= obs_hi)

    wn_fit = grid[active]
    y_fit_obs = np.interp(wn_fit, spec.wavenumbers, y_full, left=0.0, right=0.0)
    y_norm_val = float(np.linalg.norm(y_fit_obs))
    y_norm = y_fit_obs / max(y_norm_val, 1e-8)

    by_id = {a.atom_id: a for a in basis}
    fit_norm = np.zeros_like(y_norm)
    for comp in decision_components:
        atom = by_id.get(comp.atom_id)
        if atom is None:
            continue
        col = atom.profile[active]
        cn = float(np.linalg.norm(col))
        if cn > 1e-8:
            col_n = col / cn
            shift_steps = int(round(comp.shift_cm1 / UNMIX_GRID_STEP))
            if shift_steps != 0:
                col_n = _shift_column(col_n, shift_steps)
            fit_norm += col_n * comp.weight

    resid_pos = np.maximum(y_norm - fit_norm, 0.0)
    fit_abs = fit_norm * y_norm_val
    res_abs = resid_pos * y_norm_val
    stride_fit = max(1, wn_fit.size // 420)

    masks: list[list[float]] = []
    for rngs in spec.mask_ranges.values():
        for lo, hi in rngs:
            masks.append([float(lo), float(hi)])

    return {
        "wn": [round(float(v), 1) for v in wn_full[::stride_full]],
        "y": [round(float(v), 4) for v in y_full[::stride_full]],
        "wn_fit": [round(float(v), 1) for v in wn_fit[::stride_fit]],
        "fit": [round(float(v), 4) for v in fit_abs[::stride_fit]],
        "resid_pos": [round(float(v), 4) for v in res_abs[::stride_fit]],
        "masks": masks,
    }


def create_server(
    host: str = "127.0.0.1",
    port: int = 0,
    initial_basis: list[ArchetypeAtom] | None = None,
    lab_pack: LocalLabPack | None = None,
    lab_pack_path: str | Path | None = None,
    allowed_root: str | Path | None = None,
    api_token: str | None = None,
) -> ThreadingHTTPServer:
    """Create the local offline Spectra-Axiom v1.0.0 HTTP server (Green App UI + /api/v1/* Agent REST API)."""
    env_root = os.environ.get("SPECTRA_AXIOM_ALLOWED_ROOT", "").strip()
    eff_root_raw = allowed_root if allowed_root is not None else (env_root or None)
    allowed_root_resolved = Path(eff_root_raw).resolve() if eff_root_raw else None

    env_tok = os.environ.get("SPECTRA_AXIOM_API_TOKEN", "").strip()
    eff_token = api_token if api_token is not None else (env_tok or None)

    def _validate_path(raw_path: str | Path) -> Path:
        s = str(raw_path)
        if not s or "\x00" in s:
            raise ValueError("Invalid file or directory path.")
        p = Path(s)
        if allowed_root_resolved is not None:
            res = p.resolve()
            if not res.is_relative_to(allowed_root_resolved):
                raise PermissionError("Path is outside allowed root directory.")
            return res
        return p

    init_pack = lab_pack
    if init_pack is None and lab_pack_path:
        init_pack = load_lab_pack(_validate_path(lab_pack_path))
    state_lock = threading.RLock()
    state: dict[str, object] = {
        "basis": initial_basis if initial_basis is not None else build_default_physics_basis(),
        "lab_pack": init_pack,
        "lab_pack_path": Path(lab_pack_path) if lab_pack_path else None,
    }

    def _active_pack(req_pack_path: str | None = None) -> LocalLabPack | None:
        if req_pack_path:
            return load_lab_pack(_validate_path(req_pack_path))
        with state_lock:
            return state["lab_pack"]  # type: ignore[return-value]

    def _current_basis() -> list[ArchetypeAtom]:
        with state_lock:
            return list(state["basis"])  # type: ignore[arg-type]

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args) -> None:  # noqa: A002
            return

        def _send_security_headers(self, *, is_html: bool = False) -> None:
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("X-Frame-Options", "DENY")
            self.send_header("Referrer-Policy", "no-referrer")
            self.send_header("Cache-Control", "no-store")
            if is_html:
                self.send_header(
                    "Content-Security-Policy",
                    "default-src 'self'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; img-src 'self' data: blob:; connect-src 'self'; frame-ancestors 'none'",
                )

        def _send_json(self, code: int, obj: object) -> None:
            raw = json.dumps(obj, ensure_ascii=False).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(raw)))
            self._send_security_headers(is_html=False)
            self.end_headers()
            self.wfile.write(raw)

        def _drain_small_body(self, content_length: int) -> None:
            if 0 < content_length <= 65536:
                try:
                    self.rfile.read(content_length)
                except Exception:
                    pass

        def _check_request_security(self, *, is_post: bool = False, content_length: int = 0) -> bool:
            # 1. DNS Rebinding guard on Host header
            host_hdr = (self.headers.get("Host") or "").strip()
            if host_hdr:
                h_lower = host_hdr.lower()
                if h_lower.startswith("["):
                    host_only = h_lower.split("]", 1)[0] + "]"
                else:
                    host_only = h_lower.rsplit(":", 1)[0] if h_lower.count(":") == 1 else h_lower
                allowed_hosts = {"127.0.0.1", "localhost", "::1", "[::1]", host.lower()}
                if host_only not in allowed_hosts:
                    if is_post:
                        self._drain_small_body(content_length)
                    self._send_json(403, {"error": "Forbidden Host header."})
                    return False

            # 2. Optional Bearer Token auth for API routes
            if eff_token and self.path.startswith("/api/"):
                auth_hdr = (self.headers.get("Authorization") or "").strip()
                expected = f"Bearer {eff_token}"
                if not hmac.compare_digest(auth_hdr, expected):
                    if is_post:
                        self._drain_small_body(content_length)
                    self._send_json(401, {"error": "Unauthorized: missing or invalid Bearer token."})
                    return False

            # 3. CSRF & Content-Type checks on POST
            if is_post:
                sfs = (self.headers.get("Sec-Fetch-Site") or "").strip().lower()
                if sfs == "cross-site":
                    self._drain_small_body(content_length)
                    self._send_json(403, {"error": "Cross-site POST blocked by CSRF policy."})
                    return False
                origin_hdr = (self.headers.get("Origin") or "").strip()
                if origin_hdr:
                    parsed = urllib.parse.urlparse(origin_hdr)
                    orig_host = (parsed.hostname or "").lower()
                    orig_port = parsed.port
                    srv_port = int(self.server.server_address[1])
                    if orig_host not in {"127.0.0.1", "localhost", "::1", host.lower()}:
                        self._drain_small_body(content_length)
                        self._send_json(403, {"error": "Cross-origin POST blocked by CSRF policy."})
                        return False
                    if orig_port is not None and orig_port != srv_port:
                        self._drain_small_body(content_length)
                        self._send_json(403, {"error": "Origin port mismatch blocked by CSRF policy."})
                        return False
                if content_length > 0:
                    ctype = (self.headers.get("Content-Type") or "").strip().lower()
                    if not ctype.startswith("application/json"):
                        self._drain_small_body(content_length)
                        self._send_json(415, {"error": "Unsupported Media Type: expected application/json."})
                        return False
            return True

        def do_GET(self) -> None:  # noqa: N802
            if not self._check_request_security(is_post=False):
                return
            if self.path == "/" or self.path.startswith("/?"):
                body = HTML_PAGE.encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self._send_security_headers(is_html=True)
                self.end_headers()
                self.wfile.write(body)
                return
            if self.path == "/api/v1/i18n":
                self._send_json(
                    200,
                    {
                        "supported_languages": list(SUPPORTED_LANGUAGES),
                        "language_names": LANGUAGE_NAMES,
                    },
                )
                return
            if self.path == "/api/v1/health":
                lp = _active_pack()
                self._send_json(
                    200,
                    {
                        "status": "ok",
                        "schema_version": SCHEMA_VERSION,
                        "engine_version": ENGINE_VERSION,
                        "archetype_count": len(merge_ontology_with_pack(lp)),
                        "native_backend": native_backend_info(),
                        "supported_languages": list(SUPPORTED_LANGUAGES),
                        "lab_pack": lp.lab_name if lp is not None else None,
                        "custom_archetypes": [a.species_id for a in lp.custom_archetypes] if lp is not None else [],
                        "endpoints": [
                            "GET /api/v1/health",
                            "GET /api/v1/native_info",
                            "GET /api/v1/i18n",
                            "POST /api/v1/analyze",
                            "POST /api/v1/batch",
                            "POST /api/v1/audit",
                            "POST /api/v1/subtract",
                            "POST /api/v1/kk_recover",
                            "POST /api/v1/custom_archetype",
                            "POST /api/v1/optical_invert",
                            "POST /api/v1/tomography",
                            "POST /api/v1/denovo_physics",
                            "POST /api/v1/hyperspectral_demo",
                            "POST /api/v1/field_optics",
                            "POST /api/v1/process_gauges",
                            "POST /api/v1/golden_lot",
                            "POST /api/v1/plant_provenance",
                            "POST /api/v1/blind_mcr_als",
                            "POST /api/v1/train_60s",
                        ],
                    },
                )
                return
            if self.path == "/api/v1/native_info":
                self._send_json(200, native_backend_info())
                return
            if self.path == "/api/demo":
                from spectra_axiom.cli import make_synthetic_spectrum
                from spectra_axiom.opus_io import condition_spectrum

                demos = [
                    (
                        "Demo1_PP_plus_Talc_MineralOH.0",
                        [(3676, 0.14, 14), (2954, 0.55, 45), (2918, 0.48, 28), (2838, 0.25, 20), (1456, 0.20, 22), (1376, 0.22, 14), (1020, 0.60, 80), (998, 0.14, 14), (973, 0.15, 14), (672, 0.16, 20)],
                        "micro_mct",
                        650.0,
                    ),
                    (
                        "Demo2_PVC_FarIR_CCl_plus_CaCO3.0",
                        [(2914, 0.30, 34), (1425, 0.55, 90), (1254, 0.45, 28), (875, 0.24, 14), (712, 0.09, 12), (690, 0.25, 24), (617, 0.42, 24)],
                        "diamond_atr",
                        500.0,
                    ),
                    (
                        "Demo3_Uncured_SGA_Methacrylate_Monomer.0",
                        [(2954, 0.32, 34), (2924, 0.28, 26), (1720, 0.95, 24), (1638, 0.25, 15), (1450, 0.24, 22), (1298, 0.54, 18), (1160, 0.80, 38), (814, 0.14, 12)],
                        "micro_mct",
                        650.0,
                    ),
                ]
                out = []
                lp = _active_pack()
                cur_basis = _current_basis()
                for name, pks, mod, wmin in demos:
                    wn, y = make_synthetic_spectrum(pks, wn_min=wmin, seed=7)
                    spec = condition_spectrum(wn, y, modality=mod)
                    l1, dec = analyze_with_lab_pack(spec, lp, basis=cur_basis)
                    out.append(
                        {
                            "filename": name,
                            "level1": asdict(l1),
                            "decision": asdict(dec),
                            "plot": _build_plot_payload(spec, dec.components, cur_basis),
                        }
                    )
                self._send_json(200, out)
                return
            self._send_json(404, {"error": "Not found"})

        def do_POST(self) -> None:  # noqa: N802
            try:
                length = int(self.headers.get("Content-Length", "0"))
            except ValueError:
                self._send_json(400, {"error": "Invalid Content-Length header."})
                return
            if length < 0:
                self._send_json(400, {"error": "Negative Content-Length header."})
                return
            if length > MAX_REQUEST_BODY_BYTES:
                self._send_json(413, {"error": f"Request payload too large (max {MAX_REQUEST_BODY_BYTES} bytes)."})
                return
            if not self._check_request_security(is_post=True, content_length=length):
                return
            raw = self.rfile.read(length) if length > 0 else b""
            cur_basis = _current_basis()

            # ---------------- Stage 6 Versioned Agent REST API (/api/v1/*) ----------------
            if self.path == "/api/v1/analyze":
                try:
                    req = json.loads(raw.decode("utf-8"))
                    modality = str(req.get("modality", "auto"))
                    precision_profile = str(req.get("precision_profile", "strict_99"))
                    auto_strip_nc = bool(req.get("auto_strip_nc_filter", True))
                    lp = _active_pack(req.get("lab_pack_path"))
                    enable_pert = bool(req.get("enable_perturbation_audit", True))
                    fp_arg = req.get("file_path")
                    if fp_arg:
                        fp = _validate_path(str(fp_arg))
                        fname = fp.name
                        spec = load_opus_file(fp, modality=modality, auto_strip_nc_filter=auto_strip_nc)
                    elif req.get("content_b64"):
                        fp = None
                        fname, spec = _load_b64_spectrum(
                            req, modality=modality, auto_strip_nc_filter=auto_strip_nc
                        )
                    else:
                        raise ValueError("Provide either 'file_path' or ('filename' + 'content_b64').")
                    l1, dec = analyze_with_lab_pack(
                        spec,
                        lp,
                        basis=cur_basis,
                        enable_perturbation_audit=enable_pert,
                        precision_profile=precision_profile,
                    )
                    env = build_agent_envelope(
                        spec,
                        l1,
                        dec,
                        sample_name=fname,
                        file_path=fp,
                        lab_pack_name=lp.lab_name if lp is not None else None,
                        precision_profile=precision_profile,
                    )
                    self._send_json(200, env)
                except PermissionError as exc:
                    self._send_json(403, {"schema_version": SCHEMA_VERSION, "error": f"{type(exc).__name__}: {exc}"})
                except Exception as exc:
                    self._send_json(400, {"schema_version": SCHEMA_VERSION, "error": f"{type(exc).__name__}: {exc}"})
                return

            if self.path == "/api/v1/batch":
                try:
                    req = json.loads(raw.decode("utf-8"))
                    folder_path = str(req.get("folder_path", "")).strip()
                    if not folder_path:
                        raise ValueError("Missing 'folder_path'.")
                    folder_validated = _validate_path(folder_path)
                    out_json = _validate_path(req["output_json"]) if req.get("output_json") else None
                    rep_8d = _validate_path(req["report_8d_dir"]) if req.get("report_8d_dir") else None
                    lp = _active_pack(req.get("lab_pack_path"))
                    res = batch_analyze_directory(
                        folder_validated,
                        output_json=out_json,
                        report_8d_dir=rep_8d,
                        lab_pack=lp,
                        basis=cur_basis,
                        modality=str(req.get("modality", "auto")),
                        recursive=bool(req.get("recursive", True)),
                        enable_perturbation_audit=bool(req.get("enable_perturbation_audit", True)),
                        precision_profile=str(req.get("precision_profile", "strict_99")),
                        auto_strip_nc_filter=bool(req.get("auto_strip_nc_filter", True)),
                    )
                    self._send_json(200, res)
                except PermissionError as exc:
                    self._send_json(403, {"schema_version": SCHEMA_VERSION, "error": f"{type(exc).__name__}: {exc}"})
                except Exception as exc:
                    self._send_json(400, {"schema_version": SCHEMA_VERSION, "error": f"{type(exc).__name__}: {exc}"})
                return

            if self.path == "/api/v1/audit":
                try:
                    req = json.loads(raw.decode("utf-8"))
                    folder_path = str(req.get("folder_path", "")).strip()
                    if not folder_path:
                        raise ValueError("Missing 'folder_path'.")
                    rep = audit_corpus_directory(
                        _validate_path(folder_path),
                        duplicate_cosine_threshold=float(np.clip(float(req.get("duplicate_cosine_threshold", 0.9995)), 0.5, 1.0)),
                        enable_perturbation_audit=bool(req.get("enable_perturbation_audit", True)),
                    )
                    self._send_json(
                        200,
                        {
                            "schema_version": SCHEMA_VERSION,
                            "engine_version": ENGINE_VERSION,
                            "audit": corpus_audit_to_dict(rep),
                        },
                    )
                except PermissionError as exc:
                    self._send_json(403, {"schema_version": SCHEMA_VERSION, "error": f"{type(exc).__name__}: {exc}"})
                except Exception as exc:
                    self._send_json(400, {"schema_version": SCHEMA_VERSION, "error": f"{type(exc).__name__}: {exc}"})
                return

            if self.path == "/api/v1/subtract":
                try:
                    req = json.loads(raw.decode("utf-8"))
                    mod_a = str(req.get("modality_a", req.get("modality", "auto")))
                    mod_b = str(req.get("modality_b", req.get("modality", "auto")))
                    lp = _active_pack(req.get("lab_pack_path"))
                    alpha_val = req.get("alpha", None)
                    alpha = float(np.clip(float(alpha_val), 0.0, 20.0)) if alpha_val is not None else None
                    if req.get("mixture_path") and req.get("reference_path"):
                        p_a = _validate_path(str(req["mixture_path"]))
                        p_b = _validate_path(str(req["reference_path"]))
                        name_a, spec_a = p_a.name, load_opus_file(p_a, modality=mod_a)
                        name_b, spec_b = p_b.name, load_opus_file(p_b, modality=mod_b)
                    elif req.get("sample") and req.get("reference"):
                        name_a, spec_a = _load_b64_spectrum(req["sample"], modality=mod_a)
                        name_b, spec_b = _load_b64_spectrum(req["reference"], modality=mod_b)
                    else:
                        raise ValueError("Provide ('mixture_path' + 'reference_path') or ('sample' + 'reference').")
                    res_spec, sub_rep = subtract_reference_spectrum(spec_a, spec_b, alpha=alpha)
                    res_l1, res_dec = analyze_with_lab_pack(res_spec, lp, basis=cur_basis)
                    env = build_agent_envelope(
                        res_spec,
                        res_l1,
                        res_dec,
                        sample_name=f"residual({name_a} - {name_b})",
                        lab_pack_name=lp.lab_name if lp is not None else None,
                    )
                    self._send_json(
                        200,
                        {
                            "schema_version": SCHEMA_VERSION,
                            "subtraction": {
                                "optimal_alpha": round(float(sub_rep.optimal_alpha), 4),
                                "optimal_shift_cm1": round(float(sub_rep.optimal_shift_cm1), 2),
                                "removed_variance_pct": round(float(sub_rep.removed_variance_pct), 2),
                                "over_subtraction_warning": bool(sub_rep.over_subtraction_warning),
                                "residual_snr": round(float(sub_rep.residual_snr), 2),
                                "summary_vi": sub_rep.summary_vi,
                                "top_residual_peaks_cm1": sub_rep.top_residual_peaks_cm1,
                            },
                            "residual_analysis": env,
                        },
                    )
                except PermissionError as exc:
                    self._send_json(403, {"schema_version": SCHEMA_VERSION, "error": f"{type(exc).__name__}: {exc}"})
                except Exception as exc:
                    self._send_json(400, {"schema_version": SCHEMA_VERSION, "error": f"{type(exc).__name__}: {exc}"})
                return

            if self.path == "/api/v1/kk_recover":
                try:
                    req = json.loads(raw.decode("utf-8"))
                    mod = str(req.get("modality", "auto"))
                    lp = _active_pack(req.get("lab_pack_path"))
                    phi_val = req.get("phase_deg", None)
                    manual_phi = float(np.clip(float(phi_val), -180.0, 180.0)) if phi_val is not None else None
                    if req.get("file_path"):
                        fp = _validate_path(str(req["file_path"]))
                        fname, spec = fp.name, load_opus_file(fp, modality=mod)
                    elif req.get("sample"):
                        fname, spec = _load_b64_spectrum(req["sample"], modality=mod)
                    else:
                        raise ValueError("Provide 'file_path' or 'sample'.")
                    rec_spec, kk_rep = recover_kramers_kronig_dispersion(spec, manual_phase_deg=manual_phi)
                    rec_l1, rec_dec = analyze_with_lab_pack(rec_spec, lp, basis=cur_basis)
                    env = build_agent_envelope(
                        rec_spec,
                        rec_l1,
                        rec_dec,
                        sample_name=f"kk_recovered({fname})",
                        lab_pack_name=lp.lab_name if lp is not None else None,
                    )
                    self._send_json(
                        200,
                        {
                            "schema_version": SCHEMA_VERSION,
                            "kk_recovery": {
                                "applied": bool(kk_rep.applied),
                                "optimal_phase_deg": round(float(kk_rep.optimal_phase_deg), 2),
                                "before_neg_energy_ratio": round(float(kk_rep.before_neg_energy_ratio), 4),
                                "after_neg_energy_ratio": round(float(kk_rep.after_neg_energy_ratio), 4),
                                "negative_dip_reduction_pct": round(float(kk_rep.negative_dip_reduction_pct), 2),
                                "peak_shift_restored_cm1": round(float(kk_rep.peak_shift_restored_cm1), 2),
                                "summary_vi": kk_rep.summary_vi,
                            },
                            "recovered_analysis": env,
                        },
                    )
                except PermissionError as exc:
                    self._send_json(403, {"schema_version": SCHEMA_VERSION, "error": f"{type(exc).__name__}: {exc}"})
                except Exception as exc:
                    self._send_json(400, {"schema_version": SCHEMA_VERSION, "error": f"{type(exc).__name__}: {exc}"})
                return

            if self.path == "/api/v1/custom_archetype":
                try:
                    req = json.loads(raw.decode("utf-8"))
                    species_id = str(req.get("species_id", "")).strip()
                    family_id = str(req.get("family_id", "")).strip()
                    if not species_id or not family_id:
                        raise ValueError("Both 'species_id' and 'family_id' are required.")
                    fp_list = req.get("file_paths") or []
                    b64_list = req.get("files") or []
                    if len(fp_list) + len(b64_list) > MAX_UPLOAD_FILES:
                        raise ValueError(f"Too many reference files (max {MAX_UPLOAD_FILES}).")
                    specs: list[Spectrum] = []
                    for fp_str in fp_list:
                        specs.append(load_opus_file(_validate_path(str(fp_str)), modality=str(req.get("modality", "auto"))))
                    for item in b64_list:
                        _, sp = _load_b64_spectrum(item, modality=str(req.get("modality", "auto")))
                        specs.append(sp)
                    if not specs:
                        raise ValueError("Provide at least one reference spectrum in 'file_paths' or 'files'.")
                    arch = build_archetype_from_spectra(
                        specs,
                        species_id=species_id,
                        family_id=family_id,
                        name_vi=str(req.get("name_vi", species_id)),
                        name_en=str(req.get("name_en", species_id)),
                        family_vi=str(req.get("family_vi", req.get("name_vi", family_id))),
                        family_en=str(req.get("family_en", req.get("name_en", family_id))),
                    )
                    with state_lock:
                        lp = _active_pack()
                        if lp is None:
                            lp = LocalLabPack(lab_name=str(req.get("lab_name", "Local QC Laboratory")))
                        lp.custom_archetypes = [a for a in lp.custom_archetypes if a.species_id != arch.species_id]
                        lp.custom_archetypes.append(arch)
                        state["lab_pack"] = lp
                        raw_save = req.get("save_to_pack") or (
                            str(state["lab_pack_path"]) if state["lab_pack_path"] else None
                        )
                        saved_path = str(_validate_path(raw_save)) if raw_save else None
                        if saved_path:
                            save_lab_pack(lp, saved_path)
                    self._send_json(
                        200,
                        {
                            "schema_version": SCHEMA_VERSION,
                            "ok": True,
                            "species_id": arch.species_id,
                            "family_id": arch.family_id,
                            "mandatory_bands": len(arch.mandatory_bands),
                            "supporting_bands": len(arch.supporting_bands),
                            "total_archetypes": len(merge_ontology_with_pack(lp)),
                            "saved_pack_path": saved_path,
                            "lab_pack": lab_pack_to_dict(lp),
                        },
                    )
                except PermissionError as exc:
                    self._send_json(403, {"schema_version": SCHEMA_VERSION, "error": f"{type(exc).__name__}: {exc}"})
                except Exception as exc:
                    self._send_json(400, {"schema_version": SCHEMA_VERSION, "error": f"{type(exc).__name__}: {exc}"})
                return

            if self.path == "/api/v1/optical_invert":
                try:
                    req = json.loads(raw.decode("utf-8"))
                    if req.get("file_path"):
                        fp = _validate_path(str(req["file_path"]))
                        fname = fp.name
                        sp = load_opus_file(fp, modality="auto")
                    else:
                        fname, sp = _load_b64_spectrum(req, modality="auto")
                    raw_y = sp.raw_absorbance if sp.raw_absorbance is not None else sp.absorbance
                    theta_deg = float(np.clip(float(req.get("theta_deg", 45.0)), 1.0, 89.0))
                    n_inf = float(np.clip(float(req.get("n_inf", 1.50)), 1.0, 5.0))
                    opt = invert_atr_optical_constants(
                        sp.wavenumbers,
                        raw_y,
                        crystal=str(req.get("crystal", "diamond")),
                        theta_deg=theta_deg,
                        n_inf=n_inf,
                    )
                    self._send_json(
                        200,
                        {
                            "schema_version": SCHEMA_VERSION,
                            "engine_version": ENGINE_VERSION,
                            "sample_name": fname,
                            "optical_constants": opt.to_summary_dict(),
                        },
                    )
                except PermissionError as exc:
                    self._send_json(403, {"schema_version": SCHEMA_VERSION, "error": f"{type(exc).__name__}: {exc}"})
                except Exception as exc:
                    self._send_json(400, {"schema_version": SCHEMA_VERSION, "error": f"{type(exc).__name__}: {exc}"})
                return

            if self.path == "/api/v1/tomography":
                try:
                    req = json.loads(raw.decode("utf-8")) if raw else {}
                    d_true = float(np.clip(float(req.get("true_thickness_um", 0.35)), 0.0, 50.0))
                    wn_m = np.linspace(400.0, 4000.0, 512)
                    na, ka = make_lorentz_optical_constants(wn_m, 1.41, [(1260.0, 18.0, 0.03), (1022.0, 46.0, 0.12), (798.0, 26.0, 0.08)])
                    nb, kb = make_lorentz_optical_constants(wn_m, 1.58, [(1774.0, 24.0, 0.06), (1505.0, 20.0, 0.04), (1226.0, 38.0, 0.11)])
                    og, _ = c_fresnel_2layer_forward(wn_m, na, ka, nb, kb, d_true, 4.00, 45.0)
                    od, _ = c_fresnel_2layer_forward(wn_m, na, ka, nb, kb, d_true, 2.417, 45.0)
                    tomo = run_virtual_microtome_dual_crystal(wn_m, og, od, (na, ka), (nb, kb), "Silicone (PDMS)", "Polycarbonate (PC)")
                    self._send_json(
                        200,
                        {
                            "schema_version": SCHEMA_VERSION,
                            "engine_version": ENGINE_VERSION,
                            "true_thickness_um": d_true,
                            "tomography": tomo.to_dict(),
                        },
                    )
                except Exception as exc:
                    self._send_json(400, {"schema_version": SCHEMA_VERSION, "error": f"{type(exc).__name__}: {exc}"})
                return

            if self.path == "/api/v1/denovo_physics":
                try:
                    req = json.loads(raw.decode("utf-8"))
                    if req.get("file_path"):
                        fp = _validate_path(str(req["file_path"]))
                        fname = fp.name
                        sp = load_opus_file(fp, modality=str(req.get("modality", "auto")))
                    else:
                        fname, sp = _load_b64_spectrum(req, modality=str(req.get("modality", "auto")))
                    top_k = int(np.clip(int(req.get("top_k", 4)), 1, 20))
                    dn = infer_denovo_structure(sp.wavenumbers, sp.absorbance, top_k=top_k)
                    self._send_json(
                        200,
                        {
                            "schema_version": SCHEMA_VERSION,
                            "engine_version": ENGINE_VERSION,
                            "sample_name": fname,
                            "denovo_physics": dn.to_dict(),
                        },
                    )
                except PermissionError as exc:
                    self._send_json(403, {"schema_version": SCHEMA_VERSION, "error": f"{type(exc).__name__}: {exc}"})
                except Exception as exc:
                    self._send_json(400, {"schema_version": SCHEMA_VERSION, "error": f"{type(exc).__name__}: {exc}"})
                return

            if self.path == "/api/v1/hyperspectral_demo":
                try:
                    req = json.loads(raw.decode("utf-8")) if raw else {}
                    side = int(np.clip(int(req.get("side", 64)), 16, 128))
                    cube, wn_f, bas_f, sp_f = generate_synthetic_fpa_cube(side=side, n_wn=512)
                    fpa = analyze_hyperspectral_fpa(cube, wn_f, bas_f, sp_f)
                    self._send_json(
                        200,
                        {
                            "schema_version": SCHEMA_VERSION,
                            "engine_version": ENGINE_VERSION,
                            "fpa_summary": fpa.to_summary_dict(),
                            "dominant_grid": fpa.dominant_id.tolist(),
                        },
                    )
                except Exception as exc:
                    self._send_json(400, {"schema_version": SCHEMA_VERSION, "error": f"{type(exc).__name__}: {exc}"})
                return

            if self.path == "/api/v1/field_optics":
                try:
                    from spectra_axiom.optical_field import auto_condition_field_optics

                    req = json.loads(raw.decode("utf-8"))
                    if req.get("file_path"):
                        fp = _validate_path(str(req["file_path"]))
                        fname = fp.name
                        sp = load_opus_file(fp, modality=str(req.get("modality", "auto")))
                    else:
                        fname, sp = _load_b64_spectrum(req, modality=str(req.get("modality", "auto")))
                    n_film = float(np.clip(float(req.get("n_film", 1.50)), 1.0, 4.0))
                    _, f_rep = auto_condition_field_optics(sp, n_film=n_film)
                    self._send_json(
                        200,
                        {
                            "schema_version": SCHEMA_VERSION,
                            "engine_version": ENGINE_VERSION,
                            "sample_name": fname,
                            "field_optics": f_rep.to_dict(),
                        },
                    )
                except PermissionError as exc:
                    self._send_json(403, {"schema_version": SCHEMA_VERSION, "error": f"{type(exc).__name__}: {exc}"})
                except Exception as exc:
                    self._send_json(400, {"schema_version": SCHEMA_VERSION, "error": f"{type(exc).__name__}: {exc}"})
                return

            if self.path == "/api/v1/process_gauges":
                try:
                    from spectra_axiom.quant_assay import compute_industrial_process_gauges

                    req = json.loads(raw.decode("utf-8"))
                    if req.get("file_path"):
                        fp = _validate_path(str(req["file_path"]))
                        fname = fp.name
                        sp = load_opus_file(fp, modality=str(req.get("modality", "auto")))
                    else:
                        fname, sp = _load_b64_spectrum(req, modality=str(req.get("modality", "auto")))
                    mat_fam = str(req.get("material_family", "")).strip()
                    if not mat_fam:
                        _, dec_tmp = analyze_with_lab_pack(
                            sp, _active_pack(req.get("lab_pack_path")), basis=cur_basis, enable_perturbation_audit=False
                        )
                        mat_fam = dec_tmp.level3_material or ""
                    pg = compute_industrial_process_gauges(sp, material_family=mat_fam)
                    self._send_json(
                        200,
                        {
                            "schema_version": SCHEMA_VERSION,
                            "engine_version": ENGINE_VERSION,
                            "sample_name": fname,
                            "material_family": mat_fam,
                            "process_gauges": pg.to_dict(),
                        },
                    )
                except PermissionError as exc:
                    self._send_json(403, {"schema_version": SCHEMA_VERSION, "error": f"{type(exc).__name__}: {exc}"})
                except Exception as exc:
                    self._send_json(400, {"schema_version": SCHEMA_VERSION, "error": f"{type(exc).__name__}: {exc}"})
                return

            if self.path == "/api/v1/golden_lot":
                try:
                    from spectra_axiom.lab_tools import evaluate_folder_golden_lot

                    req = json.loads(raw.decode("utf-8"))
                    ref_dir = _validate_path(str(req.get("reference_dir", "")).strip())
                    test_fps = [_validate_path(str(p)) for p in (req.get("test_file_paths") or [])]
                    gl = evaluate_folder_golden_lot(
                        ref_dir,
                        material_name=str(req.get("material_name", ref_dir.name)),
                        test_files=test_fps if test_fps else None,
                        lang=normalize_lang(req.get("lang", "vi")),
                        use_irls_emsc=bool(req.get("use_irls_emsc", False)),
                    )
                    self._send_json(
                        200,
                        {
                            "schema_version": SCHEMA_VERSION,
                            "engine_version": ENGINE_VERSION,
                            "golden_lot": gl,
                        },
                    )
                except PermissionError as exc:
                    self._send_json(403, {"schema_version": SCHEMA_VERSION, "error": f"{type(exc).__name__}: {exc}"})
                except Exception as exc:
                    self._send_json(400, {"schema_version": SCHEMA_VERSION, "error": f"{type(exc).__name__}: {exc}"})
                return

            if self.path == "/api/v1/plant_provenance":
                try:
                    from spectra_axiom.plant_provenance import evaluate_plant_provenance

                    req = json.loads(raw.decode("utf-8"))
                    species = str(req.get("verified_species_or_family", "")).strip()
                    if not species:
                        raise ValueError("Missing 'verified_species_or_family'.")
                    lp = _active_pack(req.get("lab_pack_path"))
                    tax = lp.plant_provenance if (lp is not None and lp.plant_provenance is not None) else None
                    opt_flags = req.get("optical_flags") or ()
                    prov = evaluate_plant_provenance(
                        verified_species_or_family=species,
                        optical_flags=opt_flags,
                        taxonomy=tax if not isinstance(tax, dict) else None,
                        lang=normalize_lang(req.get("lang", "vi")),
                    )
                    self._send_json(
                        200,
                        {
                            "schema_version": SCHEMA_VERSION,
                            "engine_version": ENGINE_VERSION,
                            "plant_provenance": prov.to_dict(),
                        },
                    )
                except PermissionError as exc:
                    self._send_json(403, {"schema_version": SCHEMA_VERSION, "error": f"{type(exc).__name__}: {exc}"})
                except Exception as exc:
                    self._send_json(400, {"schema_version": SCHEMA_VERSION, "error": f"{type(exc).__name__}: {exc}"})
                return

            if self.path == "/api/v1/blind_mcr_als":
                try:
                    from spectra_axiom.lab_tools import unmix_multispot_blind_mcr_als

                    req = json.loads(raw.decode("utf-8"))
                    fp_list = req.get("file_paths") or []
                    b64_list = req.get("files") or []
                    if len(fp_list) + len(b64_list) < 2:
                        raise ValueError("Provide at least 2 spot spectra in 'file_paths' or 'files'.")
                    if len(fp_list) + len(b64_list) > MAX_MCR_FILES:
                        raise ValueError(f"MCR-ALS supports at most {MAX_MCR_FILES} spot files.")
                    spots_v4: list[Spectrum] = []
                    for fp_str in fp_list:
                        spots_v4.append(load_opus_file(_validate_path(str(fp_str)), modality=str(req.get("modality", "auto"))))
                    for item in b64_list:
                        _, sp_i = _load_b64_spectrum(item, modality=str(req.get("modality", "auto")))
                        spots_v4.append(sp_i)
                    n_comp = int(np.clip(int(req.get("n_components", 2)), 2, 4))
                    _, mcr_rep_v4 = unmix_multispot_blind_mcr_als(spots_v4, n_components=n_comp)
                    self._send_json(
                        200,
                        {
                            "schema_version": SCHEMA_VERSION,
                            "engine_version": ENGINE_VERSION,
                            "solver": "v4.0_simplisma_nnls",
                            "n_spots": len(spots_v4),
                            "mcr_als": mcr_rep_v4.to_dict(),
                        },
                    )
                except PermissionError as exc:
                    self._send_json(403, {"schema_version": SCHEMA_VERSION, "error": f"{type(exc).__name__}: {exc}"})
                except Exception as exc:
                    self._send_json(400, {"schema_version": SCHEMA_VERSION, "error": f"{type(exc).__name__}: {exc}"})
                return

            if self.path == "/api/v1/train_60s":
                try:
                    from spectra_axiom.local_adaptation import train_custom_material_60s

                    req = json.loads(raw.decode("utf-8"))
                    mat_name = str(req.get("material_name", "")).strip()
                    if not mat_name:
                        raise ValueError("Missing 'material_name'.")
                    fp_list = req.get("file_paths") or []
                    b64_list = req.get("files") or []
                    if len(fp_list) + len(b64_list) < 2:
                        raise ValueError("Provide at least 2 reference spectra in 'file_paths' or 'files'.")
                    if len(fp_list) + len(b64_list) > MAX_UPLOAD_FILES:
                        raise ValueError(f"Too many reference files (max {MAX_UPLOAD_FILES}).")
                    specs_tr: list[Spectrum] = []
                    for fp_str in fp_list:
                        specs_tr.append(load_opus_file(_validate_path(str(fp_str)), modality=str(req.get("modality", "auto"))))
                    for item in b64_list:
                        _, sp_i = _load_b64_spectrum(item, modality=str(req.get("modality", "auto")))
                        specs_tr.append(sp_i)
                    save_to = _validate_path(str(req["save_to_pack"])) if req.get("save_to_pack") else None
                    trained_pack = _active_pack() or LocalLabPack(
                        lab_name=str(req.get("lab_name", "Local QC Laboratory"))
                    )
                    mat_slug = mat_name.lower().replace(" ", "_")
                    fam_id = str(req.get("family_id", f"custom_{mat_slug}")).strip() or f"custom_{mat_slug}"
                    tr_rep = train_custom_material_60s(
                        specs_tr,
                        species_id=f"custom_{mat_slug}",
                        family_id=fam_id,
                        name_en=mat_name,
                        name_vi=str(req.get("material_name_vi", mat_name)),
                        lab_pack=trained_pack,
                        auto_register=True,
                    )
                    if save_to is not None:
                        save_lab_pack(trained_pack, save_to)
                    with state_lock:
                        state["lab_pack"] = trained_pack
                    self._send_json(
                        200,
                        {
                            "schema_version": SCHEMA_VERSION,
                            "engine_version": ENGINE_VERSION,
                            "ok": True,
                            "trained_species_id": tr_rep.archetype.species_id,
                            "highest_collision_risk": tr_rep.highest_risk,
                            "training_report": tr_rep.to_dict(),
                            "saved_pack_path": str(save_to) if save_to else None,
                            "lab_pack": lab_pack_to_dict(trained_pack),
                        },
                    )
                except PermissionError as exc:
                    self._send_json(403, {"schema_version": SCHEMA_VERSION, "error": f"{type(exc).__name__}: {exc}"})
                except Exception as exc:
                    self._send_json(400, {"schema_version": SCHEMA_VERSION, "error": f"{type(exc).__name__}: {exc}"})
                return

            # ---------------- Existing Interactive Green App Routes (/api/*) ----------------
            if self.path == "/api/reset_basis":
                new_b = build_default_physics_basis()
                with state_lock:
                    state["basis"] = new_b
                self._send_json(200, {"ok": True, "count": len(new_b)})
                return

            if self.path == "/api/load_basis":
                try:
                    with tempfile.NamedTemporaryFile(suffix=".json", delete=False) as tf:
                        tf.write(raw)
                        tmp_path = Path(tf.name)
                    try:
                        atoms = load_basis_json(tmp_path)
                    finally:
                        tmp_path.unlink(missing_ok=True)
                    with state_lock:
                        state["basis"] = atoms
                    self._send_json(200, {"ok": True, "count": len(atoms)})
                except Exception as exc:
                    self._send_json(400, {"error": str(exc)})
                return

            if self.path == "/api/build_basis":
                try:
                    req = json.loads(raw.decode("utf-8"))
                    file_items = req.get("files", [])
                    if len(file_items) > MAX_UPLOAD_FILES:
                        raise ValueError(f"Too many basis files (max {MAX_UPLOAD_FILES}).")
                    grid = _standard_grid()
                    atoms: list[ArchetypeAtom] = []
                    audits: list[dict] = []
                    for item in file_items:
                        fname, spec = _load_b64_spectrum(item, modality="auto")
                        slot_id, fam, mat = _infer_slot_from_filename(fname)
                        fr = evaluate_measurement_forensics(spec)
                        l1 = evaluate_level1_rules(spec)
                        ax = evaluate_spectroscopic_axioms(spec, l1)
                        audit = audit_basis_candidate(fname, slot_id, spec, l1, ax, fr)
                        audits.append(asdict(audit))

                        prof = np.interp(grid, spec.wavenumbers, np.maximum(spec.corrected, 0.0), left=0.0, right=0.0)
                        atoms.append(
                            ArchetypeAtom(
                                atom_id=f"qc_{Path(fname).stem}",
                                slot_id=slot_id,
                                family_label=fam,
                                material_label=mat,
                                wavenumbers=grid,
                                profile=prof,
                            )
                        )
                    if not atoms:
                        raise ValueError("No valid reference spectra provided.")
                    with state_lock:
                        state["basis"] = atoms
                    payload = {
                        "version": ENGINE_VERSION,
                        "grid_min": UNMIX_GRID_MIN,
                        "grid_max": UNMIX_GRID_MAX,
                        "grid_step": UNMIX_GRID_STEP,
                        "atoms": [
                            {
                                "atom_id": a.atom_id,
                                "slot_id": a.slot_id,
                                "family_label": a.family_label,
                                "material_label": a.material_label,
                                "profile": [round(float(v), 5) for v in a.profile],
                            }
                            for a in atoms
                        ],
                    }
                    self._send_json(
                        200,
                        {"ok": True, "count": len(atoms), "basis_json": payload, "purity_audit": audits},
                    )
                except Exception as exc:
                    self._send_json(400, {"error": str(exc)})
                return

            if self.path == "/api/analyze":
                try:
                    req = json.loads(raw.decode("utf-8"))
                    modality = str(req.get("modality", "auto"))
                    precision_profile = str(req.get("precision_profile", "strict_99"))
                    bom_str = str(req.get("bom", "")).strip()
                    bom_slots = [s.strip() for s in bom_str.split(",") if s.strip()] if bom_str else None
                    tilt = bool(req.get("harrick_tilt", False))
                    micro_mode = bool(req.get("micro_mode", False))
                    auto_denoise = bool(req.get("auto_denoise", True))
                    suppress_wv = bool(req.get("suppress_water_vapor", True))
                    auto_strip_nc = bool(req.get("auto_strip_nc_filter", True))

                    fname, spec = _load_b64_spectrum(
                        req,
                        modality=modality,
                        auto_denoise=auto_denoise,
                        suppress_water_vapor=suppress_wv,
                        micro_mode=micro_mode,
                        auto_strip_nc_filter=auto_strip_nc,
                    )
                    l1, dec = analyze_with_lab_pack(
                        spec,
                        _active_pack(),
                        basis=cur_basis,
                        enable_harrick_tilt=tilt,
                        bom_expected_slots=bom_slots,
                        precision_profile=precision_profile,
                    )
                    self._send_json(
                        200,
                        {
                            "filename": fname,
                            "source_sha256": spec.metadata.get("source_sha256", ""),
                            "precision_profile": precision_profile,
                            "sample_meta": {
                                "nc_filter_stripped": bool(spec.metadata.get("nc_filter_stripped", False)),
                                "nc_filter_fraction": round(float(spec.metadata.get("nc_filter_fraction", 0.0)), 4),
                            },
                            "level1": asdict(l1),
                            "decision": asdict(dec),
                            "plot": _build_plot_payload(spec, dec.components, cur_basis),
                        },
                    )
                except Exception as exc:
                    self._send_json(400, {"error": str(exc)})
                return

            if self.path == "/api/subtract":
                try:
                    req = json.loads(raw.decode("utf-8"))
                    mod_a = str(req.get("modality_a", "auto"))
                    mod_b = str(req.get("modality_b", "auto"))
                    alpha_val = req.get("alpha", None)
                    alpha = float(alpha_val) if alpha_val is not None else None
                    harrick = bool(req.get("cross_crystal_harrick", True))

                    name_a, spec_a = _load_b64_spectrum(req["sample"], modality=mod_a)
                    name_b, spec_b = _load_b64_spectrum(req["reference"], modality=mod_b)
                    res_spec, sub_rep = subtract_reference_spectrum(
                        spec_a, spec_b, alpha=alpha, cross_crystal_harrick=harrick
                    )
                    res_l1, res_dec = analyze_with_lab_pack(res_spec, _active_pack(), basis=cur_basis)
                    self._send_json(
                        200,
                        {
                            "source_sha256": spec_a.metadata.get("source_sha256", ""),
                            "subtraction": asdict(sub_rep),
                            "residual_analysis": {
                                "filename": f"RESIDUAL({name_a} - {sub_rep.optimal_alpha:.2f}*{name_b})",
                                "source_sha256": spec_a.metadata.get("source_sha256", ""),
                                "level1": asdict(res_l1),
                                "decision": asdict(res_dec),
                                "plot": _build_plot_payload(res_spec, res_dec.components, cur_basis),
                            },
                        },
                    )
                except Exception as exc:
                    self._send_json(400, {"error": str(exc)})
                return

            if self.path == "/api/compare":
                try:
                    req = json.loads(raw.decode("utf-8"))
                    mod_a = str(req.get("modality_a", "auto"))
                    mod_b = str(req.get("modality_b", "auto"))
                    name_a, spec_a = _load_b64_spectrum(req["sample_a"], modality=mod_a)
                    name_b, spec_b = _load_b64_spectrum(req["sample_b"], modality=mod_b)
                    comp = compare_spectra(spec_a, spec_b, label_a=name_a, label_b=name_b)
                    out = asdict(comp)
                    out["source_sha256"] = spec_a.metadata.get("source_sha256", "")
                    self._send_json(200, out)
                except Exception as exc:
                    self._send_json(400, {"error": str(exc)})
                return

            if self.path == "/api/search_folder":
                try:
                    req = json.loads(raw.decode("utf-8"))
                    folder_path = str(req.get("folder_path", "")).strip()
                    if not folder_path:
                        raise ValueError("Missing folder_path.")
                    top_k = int(np.clip(int(req.get("top_k", 8)), 1, 100))
                    _, q_spec = _load_b64_spectrum(req["query"], modality="auto")
                    hits = search_local_folder(q_spec, _validate_path(folder_path), top_k=top_k)
                    self._send_json(200, {"ok": True, "hits": [asdict(h) for h in hits]})
                except PermissionError as exc:
                    self._send_json(403, {"error": str(exc)})
                except Exception as exc:
                    self._send_json(400, {"error": str(exc)})
                return

            if self.path == "/api/audit_folder":
                try:
                    req = json.loads(raw.decode("utf-8"))
                    folder_path = str(req.get("folder_path", "")).strip()
                    if not folder_path:
                        raise ValueError("Missing folder_path.")
                    rep = audit_corpus_directory(_validate_path(folder_path))
                    self._send_json(200, corpus_audit_to_dict(rep))
                except PermissionError as exc:
                    self._send_json(403, {"error": str(exc)})
                except Exception as exc:
                    self._send_json(400, {"error": str(exc)})
                return

            if self.path == "/api/kk_recover":
                try:
                    req = json.loads(raw.decode("utf-8"))
                    phi_val = req.get("phase_deg", None)
                    manual_phi = float(np.clip(float(phi_val), -180.0, 180.0)) if phi_val is not None else None
                    fname, spec = _load_b64_spectrum(req["sample"], modality=str(req.get("modality", "auto")))
                    rec_spec, kk_rep = recover_kramers_kronig_dispersion(spec, manual_phase_deg=manual_phi)
                    rec_l1, rec_dec = analyze_with_lab_pack(rec_spec, _active_pack(), basis=cur_basis)
                    self._send_json(
                        200,
                        {
                            "source_sha256": spec.metadata.get("source_sha256", ""),
                            "kk": asdict(kk_rep),
                            "recovered_analysis": {
                                "filename": f"KK({fname}, phi={kk_rep.optimal_phase_deg:+.1f}deg)" if kk_rep.applied else fname,
                                "source_sha256": spec.metadata.get("source_sha256", ""),
                                "level1": asdict(rec_l1),
                                "decision": asdict(rec_dec),
                                "plot": _build_plot_payload(rec_spec, rec_dec.components, cur_basis),
                            },
                        },
                    )
                except Exception as exc:
                    self._send_json(400, {"error": str(exc)})
                return

            if self.path == "/api/mcr_als":
                try:
                    req = json.loads(raw.decode("utf-8"))
                    file_items = req.get("files") or []
                    if len(file_items) < 2:
                        raise ValueError("MCR-ALS requires at least 2 spatial spot spectra.")
                    if len(file_items) > MAX_MCR_FILES:
                        raise ValueError(f"MCR-ALS supports at most {MAX_MCR_FILES} spot files.")
                    n_comp_val = req.get("n_components", None)
                    n_comp = int(np.clip(int(n_comp_val), 1, 6)) if n_comp_val is not None else None
                    spots: list[Spectrum] = []
                    labels: list[str] = []
                    first_sha = ""
                    for idx, item in enumerate(file_items):
                        fn, sp = _load_b64_spectrum(item, modality="auto")
                        if idx == 0:
                            first_sha = sp.metadata.get("source_sha256", "")
                        spots.append(sp)
                        labels.append(fn)
                    _, mcr_rep = blind_mcr_als_unmix(
                        spots, labels=labels, n_components=n_comp, basis=cur_basis
                    )
                    out = asdict(mcr_rep)
                    out["source_sha256"] = first_sha
                    self._send_json(200, out)
                except Exception as exc:
                    self._send_json(400, {"error": str(exc)})
                return

            if self.path == "/api/report_8d":
                try:
                    req = json.loads(raw.decode("utf-8"))
                    mode = str(req.get("mode", "single"))
                    payload = req.get("payload") or {}
                    md = req.get("meta") or {}
                    rep_lang = normalize_lang(req.get("lang") or md.get("lang") or "vi")
                    meta = Report8DMetadata(
                        case_id=str(md.get("case_id", "8D-FTIR-AUTO")),
                        part_name=str(md.get("part_name", "")),
                        lot_number=str(md.get("lot_number", "")),
                        customer=str(md.get("customer", "")),
                        analyst=str(md.get("analyst", "QC Failure-Analysis Lab")),
                        source_filename=str(md.get("source_filename", "")),
                        source_sha256=str(md.get("source_sha256", "")),
                        notes=str(md.get("notes", "")),
                        lang=rep_lang,
                    )
                    html_bytes = generate_8d_report_html(mode=mode, payload=payload, meta=meta, lang=rep_lang).encode("utf-8")
                    self.send_response(200)
                    self.send_header("Content-Type", "text/html; charset=utf-8")
                    self.send_header("Content-Length", str(len(html_bytes)))
                    self._send_security_headers(is_html=False)
                    self.end_headers()
                    self.wfile.write(html_bytes)
                except Exception as exc:
                    self._send_json(400, {"error": str(exc)})
                return

            self._send_json(404, {"error": "Not found"})

    return ThreadingHTTPServer((host, port), Handler)


def _open_windows_app_window(url: str) -> None:
    """Open local loopback URL cleanly without triggering enterprise child-process or firewall alerts."""
    if not (url.startswith("http://127.0.0.1:") or url.startswith("http://localhost:")):
        raise ValueError("Refusing to launch browser for non-local URL.")
    if os.environ.get("SPECTRA_AXIOM_NO_BROWSER", "").strip().lower() in ("1", "true", "yes"):
        return
    browser_mode = os.environ.get("SPECTRA_AXIOM_BROWSER_MODE", "auto").strip().lower()
    if sys.platform.startswith("win") and browser_mode != "tab":
        edge_candidates = [
            shutil.which("msedge"),
            r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
            r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
        ]
        for exe in edge_candidates:
            if exe and os.path.exists(exe):
                try:
                    subprocess.Popen([exe, f"--app={url}"], close_fds=True)
                    return
                except OSError:
                    break
    try:
        webbrowser.open(url)
    except Exception:
        pass


def launch_gui(
    basis_path: str | Path | None = None,
    port: int = 0,
    lab_pack_path: str | Path | None = None,
    lang: str = "vi",
) -> None:
    """Start the offline Green App desktop window (with /api/v1/* active) and serve until closed."""
    basis = load_basis_json(basis_path) if basis_path else None
    server = create_server(port=port, initial_basis=basis, lab_pack_path=lab_pack_path)
    actual_port = server.server_address[1]
    eff_lang = normalize_lang(lang)
    url = f"http://127.0.0.1:{actual_port}/" + (f"?lang={eff_lang}" if eff_lang != "vi" else "")
    print(f"Spectra-Axiom v4.1.0 Full-Platform Epistemic & Agent Lab (C11 ABI 10400) running offline at {url} (REST API: http://127.0.0.1:{actual_port}/api/v1/health | Ctrl+C to stop)")
    threading.Timer(0.4, lambda: _open_windows_app_window(url)).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


def serve_api_only(
    host: str = "127.0.0.1",
    port: int = 8765,
    basis_path: str | Path | None = None,
    lab_pack_path: str | Path | None = None,
) -> None:
    """Run headless local REST API server (/api/v1/*) without launching a browser window."""
    basis = load_basis_json(basis_path) if basis_path else None
    server = create_server(host=host, port=port, initial_basis=basis, lab_pack_path=lab_pack_path)
    actual_port = server.server_address[1]
    print(
        f"Spectra-Axiom v4.1.0 Headless Agent REST API (C11 ABI 10400) listening on http://{host}:{actual_port}/api/v1/health "
        f"(schema={SCHEMA_VERSION} | Ctrl+C to stop)",
        flush=True,
    )
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
