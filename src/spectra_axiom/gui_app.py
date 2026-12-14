"""Offline Windows 11 Portable Green App UI & Local Agent REST API v0.9 (38-Archetype Ontology, 3-Component Orthogonal Peeling, Auto-KK Shadow Recovery, Local Adaptation Packs & /api/v1/*)."""

from __future__ import annotations

import base64
from dataclasses import asdict
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import threading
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
<title>Spectra-Axiom v1.0.0 — Maxwell–Wilson–Popper C11/WASM Optical Physics, 3D Microtome, De Novo &amp; 50-Archetype Epistemic FTIR Lab (Offline Green App)</title>
<style>
  :root {
    --bg: #f5f7fb; --card: #ffffff; --ink: #141923; --muted: #5a6478;
    --line: #dfe4ee; --accent: #4c3ce6; --ok: #15803d; --warn: #b45309; --alert: #b91c1c;
    --lab: #0f766e; --deep: #1e3a8a;
  }
  * { box-sizing: border-box; font-family: "Segoe UI", system-ui, -apple-system, sans-serif; }
  body { margin: 0; background: var(--bg); color: var(--ink); }
  header { background: var(--card); border-bottom: 1px solid var(--line); padding: 14px 24px; display: flex; align-items: center; justify-content: space-between; flex-wrap: wrap; gap: 10px; }
  header h1 { margin: 0; font-size: 18px; letter-spacing: -0.2px; }
  header span { font-size: 12px; color: var(--muted); }
  nav.tabs { max-width: 1320px; margin: 14px auto 0; padding: 0 20px; display: flex; gap: 6px; flex-wrap: wrap; }
  .tab-btn { background: #e8ecf4; color: var(--ink); border: 1px solid var(--line); border-radius: 8px 8px 0 0; padding: 9px 13px; font-weight: 600; font-size: 12.5px; cursor: pointer; transition: 0.12s; }
  .tab-btn.active { background: var(--card); color: var(--accent); border-bottom-color: var(--card); box-shadow: 0 -2px 0 var(--accent) inset; }
  main { max-width: 1320px; margin: 0 auto 44px; padding: 0 20px; display: grid; gap: 16px; }
  .tab-pane { display: none; gap: 16px; }
  .tab-pane.active { display: grid; }
  .panel { background: var(--card); border: 1px solid var(--line); border-radius: 10px; padding: 16px 18px; }
  .panel.first-tab { border-top-left-radius: 0; }
  .controls { display: grid; grid-template-columns: 1.3fr 1.2fr 1.1fr auto auto; gap: 10px; align-items: end; }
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
    <h1>Spectra-Axiom <span class="badge b-info">v1.0.0 Maxwell–Wilson–Popper</span> <span class="badge b-lab">C11 Core • /api/v1</span></h1>
    <span>Lõi Vật lý C11/WASM • Nghịch đảo Hằng số Quang học (n, k, LO/TO) • Cắt lớp 3D Abeles • De Novo Wilson-GF • Siêu phổ FPA • 50 Hình mẫu • 9 MCP Tools</span>
  </div>
  <div style="display:flex; gap:8px; flex-wrap:wrap;">
    <button class="btn sec" onclick="runDemo()">Chạy 3 mẫu Demo</button>
    <button class="btn teal" onclick="document.getElementById('buildBasisInput').click()">Tạo & Kiểm toán Basis QC (.0 → .json)</button>
    <input type="file" id="buildBasisInput" multiple style="display:none" />
    <button class="btn sec" onclick="exportCSV()" id="btnExport" disabled>Xuất CSV</button>
    <button class="btn navy" onclick="open8DModal('single')" id="btn8DSingle" disabled>Xuất Báo cáo 8D (A4)</button>
  </div>
</header>

<nav class="tabs">
  <button class="tab-btn active" onclick="switchTab('tabSingle', this)">1. Phân tích & Pháp y</button>
  <button class="tab-btn" onclick="switchTab('tabSub', this)">2. Tách Phổ Keo (A−αB)</button>
  <button class="tab-btn" onclick="switchTab('tabCmp', this)">3. So sánh A vs B / Ge–Di</button>
  <button class="tab-btn" onclick="switchTab('tabFolder', this)">4. Quét Kho Công ty</button>
  <button class="tab-btn" onclick="switchTab('tabKK', this)">5. Giải Méo Pha KK (Mẫu Đen)</button>
  <button class="tab-btn" onclick="switchTab('tabMCR', this)">6. Tách Mù Đa Điểm MCR-ALS</button>
  <button class="tab-btn" onclick="switchTab('tabFrontier', this)">7. ⚡ Maxwell–3D–De Novo & FPA</button>
</nav>

<main>
  <!-- ==================== TAB 1: SINGLE SAMPLE & ADVERSARIAL FORENSICS ==================== -->
  <div id="tabSingle" class="tab-pane active">
    <section class="panel first-tab">
      <div id="dropzone" class="dropzone" onclick="document.getElementById('fileInput').click()">
        <strong>Kéo & thả một hoặc nhiều tệp Bruker OPUS (<code>.0</code>, <code>.1</code>, <code>.2</code>, <code>.JDX</code>) vào đây</strong>
        <div class="muted" style="margin-top:4px;">Tự động khử nhiễu SNR thấp, triệt hơi nước khí quyển, bắt bóng âm tinh thể bẩn, méo tán sắc Carbon Black và phổ phẳng kim loại</div>
        <input type="file" id="fileInput" multiple style="display:none" />
      </div>
      <div class="controls" style="margin-top:14px;">
        <div>
          <label>Đầu đo / Tinh thể (Crystal Profile)</label>
          <select id="modalitySelect">
            <option value="auto" selected>Tự động nhận diện (Auto)</option>
            <option value="diamond_atr">Kim cương — Diamond ATR (n=2.40, khóa 1900–2235)</option>
            <option value="ge_atr">Germanium — Ge ATR (n=4.00, mở C≡N & N=C=O, mẫu đen)</option>
            <option value="znse_atr">ZnSe ATR (n=2.40, cắt &lt;650 cm⁻¹)</option>
            <option value="micro_mct">Kính hiển vi Micro-FTIR (MCT, cắt &lt;650)</option>
            <option value="transmission">Truyền qua / Cell nén kim cương (Transmission)</option>
          </select>
        </div>
        <div>
          <label>Bảo vệ Vi mẫu & Khử nhiễu (v0.5)</label>
          <select id="signalModeSelect">
            <option value="auto" selected>Tự động (SNR-Adaptive + Khử hơi nước)</option>
            <option value="micro">Vi mẫu siêu nhỏ (Bật lọc Mie + Khử hơi nước)</option>
            <option value="raw">Phổ thô (Tắt tự động lọc nhiễu)</option>
          </select>
        </div>
        <div>
          <label>BOM kỳ vọng (Hậu kiểm) & Harrick</label>
          <div style="display:flex; gap:6px;">
            <input type="text" id="bomInput" placeholder="vd: polyolefin, silicate_mineral" />
            <select id="tiltSelect" style="width:110px;">
              <option value="false" selected>Harrick: Tắt</option>
              <option value="true">Harrick: Bật</option>
            </select>
          </div>
        </div>
        <div>
          <button class="btn" onclick="document.getElementById('basisInput').click()">Nạp Basis (.json)</button>
          <input type="file" id="basisInput" accept=".json" style="display:none" />
        </div>
        <div>
          <button class="btn sec" onclick="resetPhysicsBasis()">Về cơ sở vật lý</button>
        </div>
      </div>
      <div id="statusBar" class="row-meta">Cơ sở đang dùng: <strong>Cơ sở vật lý chuẩn (18 họ không cần thư viện)</strong></div>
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
          <span><strong style="color:#1e3a8a;">━</strong> Phổ toàn dải đã khử nền (arPLS)</span>
          <span><strong style="color:#059669;">┅</strong> Khớp Stage 3 (Shift-Elastic Fit)</span>
          <span><strong style="color:#dc2626;">━</strong> Phần dư dương r_C (Tạp nhiễm mở)</span>
          <span><strong style="color:#94a3b8;">█</strong> Vùng mặt nạ (CO₂ / Diamond ATR)</span>
        </div>
      </div>

      <!-- Stage 5 Expert Epistemic Protocol & 4-Way Self-Falsification Panel (v0.7) -->
      <div class="axiom-box" id="epistemicPanel" style="display:none; border-left:4px solid #0f766e; background:#f0fdfa;">
        <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:8px;">
          <div>
            <span class="badge b-lab">Stage 5 • Giao thức Chuyên gia Tự kiểm chứng (v0.7)</span>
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
            <strong style="font-size:12.5px;">Đã loại vì Số đo (Popperian Elimination)</strong>
            <ul id="epElimList" style="margin:6px 0 0 16px; padding:0; font-size:12px; line-height:1.45;"></ul>
          </div>
          <div class="forensics-box" style="background:#ffffff;">
            <strong style="font-size:12.5px;">Vùng mù Đầu đo & Cần thử gì tiếp theo</strong>
            <ul id="epNextList" style="margin:6px 0 0 16px; padding:0; font-size:12px; line-height:1.45;"></ul>
          </div>
        </div>
      </div>

      <!-- Stage 2.5 First-Principles Spectroscopic Axiom Lab Panel -->
      <div class="axiom-box" id="axiomPanel">
        <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:8px;">
          <div>
            <span class="badge b-lab">Stage 2.5 • Tiên đề Hóa lý Không Thư viện</span>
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
            <strong style="font-size:13px;">Pháp y Quang học & Đánh chặn Bẫy đo (v0.5)</strong>
            <span id="forensicsBadge"></span>
          </div>
          <div id="forensicsMeta" class="row-meta"></div>
          <div id="adversarialBadges" class="row-meta"></div>
          <div id="crystalGuidance" class="guidance-box" style="display:none;"></div>
          <div id="forensicsWarnings"></div>
        </div>
        <div class="forensics-box" id="microBox">
          <div style="display:flex; justify-content:space-between; align-items:center; gap:8px;">
            <strong style="font-size:13px;">Khai thác Toàn phổ 500–3800 cm⁻¹ & Vi cấu trúc</strong>
            <span id="microBadge"></span>
          </div>
          <div id="microMeta" class="row-meta"></div>
          <div id="microList"></div>
        </div>
      </div>

      <div class="grid2" style="margin-top:16px;">
        <div>
          <h3 style="margin:0 0 6px; font-size:14px;">Phân tách Hỗn hợp Đàn hồi Dịch đỉnh (Stage 3–4)</h3>
          <div id="decisionSummary" style="font-size:13px; line-height:1.5;"></div>
          <table id="compTable">
            <thead><tr><th>Vật liệu (Song ngữ công nghiệp)</th><th>Tỷ trọng</th><th>Dịch δ</th><th>ΔR²</th><th>Cơ sở chọn</th></tr></thead>
            <tbody></tbody>
          </table>
        </div>
        <div>
          <h3 style="margin:0 0 6px; font-size:14px;">Chứng cứ Nhóm chức Cấp 1 (Mask-Aware)</h3>
          <table id="l1Table">
            <thead><tr><th>Nhóm chức</th><th>Trạng thái</th><th>Tin cậy</th><th>Đỉnh (cm⁻¹)</th></tr></thead>
            <tbody></tbody>
          </table>
        </div>
      </div>

      <div id="batchContainer" style="margin-top:16px; display:none;">
        <h3 style="margin:0 0 6px; font-size:14px;">Danh sách Lô đã phân tích (Nhấn dòng để xem chi tiết)</h3>
        <table id="batchTable">
          <thead><tr><th>Tệp</th><th>Cấp kết luận</th><th>Chất lượng đo</th><th>SNR</th><th>R²</th><th>Tên dễ hiểu (VN) / Cấu tử</th><th>Trạng thái quy trình</th></tr></thead>
          <tbody></tbody>
        </table>
      </div>
    </section>
  </div>

  <!-- ==================== TAB 2: SPECTRAL SUBTRACTION (A - alpha * B) ==================== -->
  <div id="tabSub" class="tab-pane">
    <section class="panel">
      <strong style="font-size:15px;">Tách Phổ Keo / Nền chuẩn khỏi Mẫu hỗn hợp (<code>R = A − α·B(ν+δ)</code>)</strong>
      <div class="muted" style="margin-top:4px;">Dùng khi dị vật bị dính keo hoặc lẫn nhựa nền nhưng bạn có sẵn phổ keo/nhựa gốc B. Hệ thống tự tối ưu hệ số α + dịch đỉnh ±6 cm⁻¹, chống trừ âm quá tay và tự động nhận diện phổ phần dư R.</div>
      <div class="grid2eq" style="margin-top:14px;">
        <div>
          <label>1. Mẫu hỗn hợp bị lẫn keo / dị vật (Mẫu A)</label>
          <div id="subDropA" class="dropzone mini" onclick="document.getElementById('subFileA').click()">
            <strong id="subLabelA">Chọn tệp Mẫu A (.0 / .1 / .JDX)</strong>
            <input type="file" id="subFileA" style="display:none" />
          </div>
          <select id="subModA" style="margin-top:6px;">
            <option value="auto" selected>Đầu đo Mẫu A: Tự động</option>
            <option value="diamond_atr">Diamond ATR</option>
            <option value="ge_atr">Germanium (Ge ATR)</option>
            <option value="micro_mct">Micro-FTIR (MCT)</option>
            <option value="transmission">Truyền qua</option>
          </select>
        </div>
        <div>
          <label>2. Keo gốc / Nhựa nền muốn trừ bỏ (Mẫu B)</label>
          <div id="subDropB" class="dropzone mini" onclick="document.getElementById('subFileB').click()">
            <strong id="subLabelB">Chọn tệp Keo/Nền gốc B (.0 / .1 / .JDX)</strong>
            <input type="file" id="subFileB" style="display:none" />
          </div>
          <select id="subModB" style="margin-top:6px;">
            <option value="auto" selected>Đầu đo Mẫu B: Tự động</option>
            <option value="diamond_atr">Diamond ATR</option>
            <option value="ge_atr">Germanium (Ge ATR)</option>
            <option value="micro_mct">Micro-FTIR (MCT)</option>
            <option value="transmission">Truyền qua</option>
          </select>
        </div>
      </div>

      <div class="controls3" style="margin-top:14px;">
        <div>
          <label>Hệ số trừ α: <strong id="alphaValLbl">Tự động tối ưu</strong></label>
          <input type="range" id="alphaSlider" min="0" max="2.5" step="0.02" value="0.50" oninput="onAlphaSlide(this.value)" />
          <div class="muted">Kéo thanh trượt để chỉnh tay trực tiếp hoặc bấm "Tự động tối ưu"</div>
        </div>
        <div>
          <label>Hiệu chỉnh chéo đầu đo (ATR ↔ Truyền qua)</label>
          <select id="subHarrick">
            <option value="true" selected>Bật chuẩn hóa quang học Harrick (1/ν)</option>
            <option value="false">Tắt</option>
          </select>
        </div>
        <div style="display:flex; gap:8px; flex-wrap:wrap;">
          <button class="btn" onclick="runSubtraction(null)" id="btnRunSub" disabled>Tách phổ Tự động (Auto α)</button>
          <button class="btn teal" onclick="inspectResidualInTab1()" id="btnInspectRes" disabled>Mở phổ R ở Tab 1</button>
          <button class="btn navy" onclick="open8DModal('subtract')" id="btn8DSub" disabled>Xuất 8D (A4)</button>
        </div>
      </div>
    </section>

    <section class="panel" id="subResultPanel" style="display:none;">
      <div id="subSummaryBox" class="verdict-box" style="background:#f8faff; border-color:#c7d2fe;"></div>
      <div class="axiom-grid" id="subKpis"></div>
      <div style="margin-top:12px;">
        <svg id="subSvg" viewBox="0 0 1000 300"></svg>
        <div class="row-meta">
          <span><strong style="color:#1e3a8a;">━</strong> Mẫu hỗn hợp gốc A</span>
          <span><strong style="color:#64748b;">┅</strong> Keo/Nền gốc α·B(ν+δ)</span>
          <span><strong style="color:#dc2626;">━</strong> Phổ Dị vật Phần dư R = A − α·B (đường 0 nét chấm)</span>
        </div>
      </div>
      <div class="grid2" style="margin-top:14px;">
        <div>
          <h3 style="margin:0 0 6px; font-size:14px;">Kết quả Tự động Giải mã Phổ Dị vật R</h3>
          <div id="subResidualDecode" style="font-size:13px; line-height:1.55;"></div>
        </div>
        <div>
          <h3 style="margin:0 0 6px; font-size:14px;">Các Đỉnh Dị vật Nổi bật trong Phần dư R</h3>
          <table id="subPeakTable">
            <thead><tr><th>Số sóng (cm⁻¹)</th><th>Cường độ</th><th>Gợi ý hóa học (VN)</th></tr></thead>
            <tbody></tbody>
          </table>
        </div>
      </div>
    </section>
  </div>

  <!-- ==================== TAB 3: A vs B & DUAL-CRYSTAL Ge vs Di ==================== -->
  <div id="tabCmp" class="tab-pane">
    <section class="panel">
      <strong style="font-size:15px;">So sánh Công thức Lô A vs B & Phân tầng Chiều sâu <code>Ge (~0.65 µm) vs Di (~2.0 µm)</code></strong>
      <div class="muted" style="margin-top:4px;">Không chỉ tính điểm tương đồng Cosine: hệ thống kết hợp Đạo hàm bậc 1 (chống lệch nền), vùng vân tay và Kiểm toán Trôi lô (độ đóng rắn SGA, nở sáp WAX+, lão hóa carbonyl, kết tinh PET). Chọn 1 mẫu <strong>Ge ATR</strong> và 1 mẫu <strong>Diamond ATR</strong> để kích hoạt chế độ soi lớp phủ bề mặt vs lõi!</div>
      <div class="grid2eq" style="margin-top:14px;">
        <div>
          <label>Mẫu A (Lô cần kiểm tra / hoặc mẫu đo đầu Ge lớp mặt)</label>
          <div id="cmpDropA" class="dropzone mini" onclick="document.getElementById('cmpFileA').click()">
            <strong id="cmpLabelA">Chọn tệp Mẫu A (.0 / .1 / .JDX)</strong>
            <input type="file" id="cmpFileA" style="display:none" />
          </div>
          <select id="cmpModA" style="margin-top:6px;">
            <option value="auto" selected>Đầu đo Mẫu A: Tự động</option>
            <option value="ge_atr">Germanium — Ge ATR (~0.65 µm lớp mặt)</option>
            <option value="diamond_atr">Kim cương — Diamond ATR (~2.0 µm lớp sâu)</option>
            <option value="micro_mct">Micro-FTIR (MCT)</option>
            <option value="transmission">Truyền qua</option>
          </select>
        </div>
        <div>
          <label>Mẫu B (Mẫu chuẩn công ty / hoặc mẫu đo đầu Di lớp sâu)</label>
          <div id="cmpDropB" class="dropzone mini" onclick="document.getElementById('cmpFileB').click()">
            <strong id="cmpLabelB">Chọn tệp Mẫu B (.0 / .1 / .JDX)</strong>
            <input type="file" id="cmpFileB" style="display:none" />
          </div>
          <select id="cmpModB" style="margin-top:6px;">
            <option value="auto" selected>Đầu đo Mẫu B: Tự động</option>
            <option value="diamond_atr">Kim cương — Diamond ATR (~2.0 µm lớp sâu)</option>
            <option value="ge_atr">Germanium — Ge ATR (~0.65 µm lớp mặt)</option>
            <option value="micro_mct">Micro-FTIR (MCT)</option>
            <option value="transmission">Truyền qua</option>
          </select>
        </div>
      </div>
      <div style="margin-top:12px; display:flex; gap:10px; align-items:center; flex-wrap:wrap;">
        <button class="btn" onclick="runComparison()" id="btnRunCmp" disabled>Chạy So sánh Sâu A vs B</button>
        <button class="btn navy" onclick="open8DModal('compare')" id="btn8DCmp" disabled>Xuất 8D (A4)</button>
        <span class="muted" id="cmpHint">Chọn đủ 2 tệp A và B để so sánh</span>
      </div>
    </section>

    <section class="panel" id="cmpResultPanel" style="display:none;">
      <div id="cmpVerdictBox" class="verdict-box"></div>
      <div class="axiom-grid" id="cmpKpis"></div>
      <div id="cmpDriftBox" class="guidance-box" style="display:none; background:#fffbeb; border-color:#fcd34d; color:#92400e;"></div>
      <div style="margin-top:12px;">
        <svg id="cmpSvg" viewBox="0 0 1000 300"></svg>
        <div class="row-meta">
          <span><strong style="color:#1e3a8a;">━</strong> Phổ A (chuẩn hóa)</span>
          <span><strong style="color:#0f766e;">┅</strong> Phổ B (đã căn dịch đỉnh δ)</span>
          <span><strong style="color:#dc2626;">━</strong> Hiệu phổ (A − B) phóng đại xung quanh trục 0</span>
        </div>
      </div>
      <div class="grid2eq" style="margin-top:14px;">
        <div>
          <h3 style="margin:0 0 6px; font-size:14px;">Đỉnh vượt trội ở Mẫu A (+A)</h3>
          <table id="cmpTableA">
            <thead><tr><th>Số sóng (cm⁻¹)</th><th>Chênh lệch</th><th>Ý nghĩa hóa học (VN)</th></tr></thead>
            <tbody></tbody>
          </table>
        </div>
        <div>
          <h3 style="margin:0 0 6px; font-size:14px;">Đỉnh vượt trội ở Mẫu B (+B)</h3>
          <table id="cmpTableB">
            <thead><tr><th>Số sóng (cm⁻¹)</th><th>Chênh lệch</th><th>Ý nghĩa hóa học (VN)</th></tr></thead>
            <tbody></tbody>
          </table>
        </div>
      </div>
    </section>
  </div>

  <!-- ==================== TAB 4: OFFLINE COMPANY FOLDER MATCHER ==================== -->
  <div id="tabFolder" class="tab-pane">
    <section class="panel">
      <strong style="font-size:15px;">Quét Đối chiếu Thư mục Phổ Chuẩn Nội bộ Công ty (100% Offline)</strong>
      <div class="muted" style="margin-top:4px;">Chỉ cần trỏ vào thư mục chứa kho tệp <code>.0/.1/.2/.JDX</code> của công ty (keo, nhựa, dầu, cao su...) trên ổ cứng Windows. Hệ thống tự đánh chỉ mục nội bộ trong RAM (lần sau tìm &lt; 1 giây), không cần xuất thư viện thương mại, không gửi dữ liệu ra internet.</div>
      <div class="grid2eq" style="margin-top:14px;">
        <div>
          <label>1. Mẫu cần đối chiếu (Query Sample)</label>
          <div id="fldDropQ" class="dropzone mini" onclick="document.getElementById('fldFileQ').click()">
            <strong id="fldLabelQ">Chọn tệp mẫu cần tìm (.0 / .1 / .JDX)</strong>
            <input type="file" id="fldFileQ" style="display:none" />
          </div>
        </div>
        <div>
          <label>2. Đường dẫn Thư mục Chuẩn trên máy tính (vd: <code>D:\FTIR_Standards</code>)</label>
          <input type="text" id="folderPathInput" placeholder="D:\QC_Lab\Company_FTIR_Standards" />
          <div style="display:flex; gap:8px; margin-top:8px; align-items:center;">
            <select id="folderTopK" style="width:120px;">
              <option value="8" selected>Top 8 mẫu</option>
              <option value="15">Top 15 mẫu</option>
              <option value="25">Top 25 mẫu</option>
            </select>
            <button class="btn" onclick="runFolderSearch()" id="btnRunFolder" disabled>Quét Thư mục trên ổ cứng</button>
            <button class="btn teal" onclick="runFolderAudit()" id="btnAuditFolder">Kiểm toán Vệ sinh Kho (v0.8)</button>
          </div>
          <div class="muted" style="margin-top:6px;">Mẹo: Copy đường dẫn thư mục trong Windows Explorer rồi dán vào ô trên. Nút "Kiểm toán Vệ sinh Kho" không cần chọn mẫu Query — tự động bắt tệp gán sai thư mục, OOD, hỗn hợp, trùng lặp và lỗi cắt MCT 650 cm⁻¹.</div>
        </div>
      </div>
      <div id="folderStatus" class="row-meta" style="margin-top:8px;"></div>
    </section>

    <section class="panel" id="folderAuditPanel" style="display:none;">
      <div id="folderAuditSummary" class="verdict-box" style="background:#f0fdfa; border-color:#99f6e4;"></div>
      <div class="axiom-grid" id="folderAuditKpis"></div>
      <h3 style="margin:12px 0 6px; font-size:14px;">Danh sách Cảnh báo Vệ sinh Kho phổ (Stage 5.3 Auditor)</h3>
      <table id="folderAuditTable">
        <thead><tr><th>Mức độ</th><th>Loại lỗi</th><th>Tệp mẫu</th><th>Thư mục (Kỳ vọng)</th><th>Kết luận Vật lý</th><th>Giải thích &amp; Đề xuất</th></tr></thead>
        <tbody></tbody>
      </table>
    </section>

    <section class="panel" id="folderResultPanel" style="display:none;">
      <h3 style="margin:0 0 6px; font-size:14px;">Kết quả Xếp hạng Tương đồng (Hybrid = 45% Cosine + 40% Đạo hàm 1 + 15% Vân tay)</h3>
      <table id="folderTable">
        <thead><tr><th>Hạng</th><th>Tên tệp công ty</th><th>Tên dễ hiểu (VN)</th><th>Điểm lai</th><th>Cosine</th><th>Đạo hàm 1</th><th>Vân tay</th><th>Dịch δ</th><th>Đầu đo</th></tr></thead>
        <tbody></tbody>
      </table>
    </section>
  </div>

  <!-- ==================== TAB 5: KRAMERS-KRONIG DISPERSION PHASE RECOVERY ==================== -->
  <div id="tabKK" class="tab-pane">
    <section class="panel">
      <strong style="font-size:15px;">Giải Méo Pha Tán Sắc Kramers–Kronig (Phổ Mẫu Đen Carbon Black / Chiết suất cao / Phản xạ gương)</strong>
      <div class="muted" style="margin-top:4px;">Khi đo cao su đen, keo đen hoặc màng phản xạ bằng đầu kim cương (không có đầu Ge), tán sắc dị thường gây hõm âm phía số sóng cao và làm lệch đỉnh hấp thụ về phía số sóng thấp. Hệ thống xoay pha ngược giải tích Hilbert <code>z(ν) = y + i·H[y]</code> để phục hồi đỉnh hấp thụ chuẩn và tự động khóa bảo vệ nếu phổ gốc đã sạch.</div>
      <div class="grid2eq" style="margin-top:14px;">
        <div>
          <label>Tệp phổ bị méo tán sắc / mẫu đen (.0 / .1 / .JDX)</label>
          <div id="kkDrop" class="dropzone mini" onclick="document.getElementById('kkFile').click()">
            <strong id="kkLabel">Chọn tệp phổ mẫu đen / phản xạ cần giải méo pha</strong>
            <input type="file" id="kkFile" style="display:none" />
          </div>
        </div>
        <div>
          <label>Góc xoay pha φ: <strong id="kkPhiLbl">Tự động tối ưu (Auto KK)</strong></label>
          <input type="range" id="kkPhiSlider" min="-65" max="65" step="0.5" value="0" oninput="onPhiSlide(this.value)" />
          <div class="muted">Kéo thanh trượt để quan sát triệt cánh âm trực tiếp hoặc bấm "Tự động giải méo pha".</div>
          <div style="display:flex; gap:8px; margin-top:10px; flex-wrap:wrap;">
            <button class="btn" onclick="runKK(null)" id="btnRunKK" disabled>Tự động Giải méo pha (Auto φ*)</button>
            <button class="btn teal" onclick="inspectKKInTab1()" id="btnInspectKK" disabled>Mở phổ đã khôi phục ở Tab 1</button>
            <button class="btn navy" onclick="open8DModal('kk')" id="btn8DKK" disabled>Xuất 8D (A4)</button>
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
          <span><strong style="color:#64748b;">┅</strong> Phổ gốc trước giải méo (có cánh âm tán sắc)</span>
          <span><strong style="color:#1e3a8a;">━</strong> Phổ hấp thụ thuần sau xoay pha Kramers–Kronig</span>
        </div>
      </div>
      <div id="kkDecodeBox" class="axiom-box" style="margin-top:14px;"></div>
    </section>
  </div>

  <!-- ==================== TAB 6: BLIND MULTI-POINT MCR-ALS UNMIXING ==================== -->
  <div id="tabMCR" class="tab-pane">
    <section class="panel">
      <strong style="font-size:15px;">Tách Mù Đa Điểm MCR-ALS (Phân tách Hỗn hợp Keo + Dị vật KHÔNG cần phổ Keo gốc B)</strong>
      <div class="muted" style="margin-top:4px;">Khi không có mẫu keo thuần B để trừ phổ, hãy đo <strong>2 đến 12 điểm không gian</strong> dọc theo vết lỗi (vùng ít dị vật → rìa → tâm dị vật). Động cơ SIMPLISMA + MCR-ALS không âm tự phân giải phổ thuần <code>S</code> của từng chất và bản đồ nồng độ <code>C</code> tại từng điểm đo, kèm cảnh báo đồng tuyến SVD.</div>
      <div class="grid2eq" style="margin-top:14px;">
        <div>
          <label>Chọn đồng thời ≥ 2 tệp phổ tại các điểm đo khác nhau trên cùng mẫu lỗi</label>
          <div id="mcrDrop" class="dropzone mini" onclick="document.getElementById('mcrFiles').click()">
            <strong id="mcrLabel">Kéo thả hoặc bấm chọn ≥ 2 tệp phổ điểm đo (.0 / .1 / .JDX)</strong>
            <input type="file" id="mcrFiles" multiple style="display:none" />
          </div>
        </div>
        <div>
          <label>Số cấu tử thuần mục tiêu (K)</label>
          <select id="mcrNumComp">
            <option value="auto" selected>Tự động ước lượng hạng SVD (Auto 2–3 cấu tử)</option>
            <option value="2">2 cấu tử thuần (vd: Keo nền + Dị vật)</option>
            <option value="3">3 cấu tử thuần (vd: Nhựa + Chất độn + Dị vật)</option>
            <option value="4">4 cấu tử thuần (hỗn hợp phức tạp)</option>
          </select>
          <div style="display:flex; gap:8px; margin-top:10px; flex-wrap:wrap;">
            <button class="btn" onclick="runMCR()" id="btnRunMCR" disabled>Chạy Tách Mù MCR-ALS</button>
            <button class="btn navy" onclick="open8DModal('mcr')" id="btn8DMCR" disabled>Xuất 8D (A4)</button>
          </div>
          <div id="mcrStatus" class="muted" style="margin-top:6px;">Chọn ít nhất 2 tệp điểm đo để kích hoạt.</div>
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
          <h3 style="margin:0 0 6px; font-size:14px;">Định danh Hóa học từng Cấu tử Tách mù (Pure Spectra S)</h3>
          <table id="mcrCompTable">
            <thead><tr><th>Cấu tử</th><th>Định danh dễ hiểu (VN)</th><th>R²</th><th>Đỉnh chính (cm⁻¹)</th></tr></thead>
            <tbody></tbody>
          </table>
        </div>
        <div>
          <h3 style="margin:0 0 6px; font-size:14px;">Bản đồ Tỷ trọng theo Điểm đo (Concentration Map C)</h3>
          <table id="mcrConcTable">
            <thead><tr><th>Điểm đo</th><th>Phân bố cấu tử</th></tr></thead>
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
          <strong style="font-size:15px; color:#1e3a8a;">⚡ Lõi Vật lý C11 v1.0.0 — Maxwell–Fresnel (n, k, LO/TO), Cắt lớp 3D Abeles, De Novo Wilson-GF &amp; Siêu phổ FPA</strong>
          <div id="nativeBackendBadge" class="muted" style="margin-top:3px;">Đang kiểm tra backend tính toán C11/NumPy...</div>
        </div>
        <div style="display:flex; gap:8px; flex-wrap:wrap;">
          <button class="btn" onclick="runFrontierMicrotome()">Chạy Cắt lớp 3D Abeles</button>
          <button class="btn teal" onclick="runFrontierFPA()">Chạy Bản đồ Siêu phổ FPA 64×64</button>
        </div>
      </div>

      <div class="grid2eq" style="margin-top:14px;">
        <div class="forensics-box" style="margin-top:0;">
          <strong style="font-size:13px;">1. Nghịch đảo Hằng số Quang học Maxwell–Fresnel &amp; De Novo Wilson-GF</strong>
          <div class="muted" style="margin:4px 0 8px;">Nạp tệp phổ ATR (<code>.0/.1/.2/.JDX</code>) để giải ngược trực tiếp <em>n(ν), k(ν), Im(-1/ε)</em> và giả thuyết cấu trúc SMILES ngoài danh mục.</div>
          <div style="display:flex; gap:8px; align-items:center; flex-wrap:wrap;">
            <input type="file" id="frontierFile" />
            <select id="frontierCrystal" style="width:140px;">
              <option value="diamond" selected>Diamond (n=2.417)</option>
              <option value="ge">Germanium (n=4.00)</option>
              <option value="znse">ZnSe (n=2.43)</option>
              <option value="si">Silicon (n=3.42)</option>
            </select>
            <button class="btn" onclick="runFrontierOpticalAndDeNovo()">Giải Maxwell + De Novo</button>
          </div>
          <pre id="frontierOptOut" style="margin-top:10px; background:#f8fafc; border:1px solid #e2e8f0; border-radius:8px; padding:10px; font-size:12px; max-height:240px; overflow:auto;">Chưa có kết quả. Chọn tệp phổ hoặc chạy Demo bên trên.</pre>
        </div>

        <div class="forensics-box" style="margin-top:0;">
          <strong style="font-size:13px;">2. Cắt lớp 3D Virtual Microtome &amp; Bản đồ Pha Siêu phổ FPA (4.096 pixel)</strong>
          <div style="display:flex; gap:10px; align-items:center; margin-top:8px;">
            <label style="font-size:12px;">Độ dày màng phủ mô phỏng (µm):</label>
            <input type="number" id="microtomeD" value="0.35" step="0.05" min="0.05" max="3.0" style="width:90px;" />
            <canvas id="fpaCanvas" width="192" height="192" style="border:1px solid #cbd5e1; border-radius:6px; background:#0f172a; margin-left:auto;"></canvas>
          </div>
          <pre id="frontierTomoOut" style="margin-top:10px; background:#f8fafc; border:1px solid #e2e8f0; border-radius:8px; padding:10px; font-size:12px; max-height:200px; overflow:auto;">Nhấn "Chạy Cắt lớp 3D Abeles" hoặc "Chạy Bản đồ Siêu phổ FPA 64×64".</pre>
        </div>
      </div>
    </section>
  </div>
</main>

<!-- ==================== 1-CLICK 8D FORENSIC REPORT MODAL ==================== -->
<div id="modal8d" class="modal-backdrop" onclick="if(event.target===this) close8DModal()">
  <div class="modal-card">
    <h3 style="margin:0 0 4px; font-size:16px; color:#1e3a8a;">Xuất Hồ sơ Báo cáo Pháp y 8D (Khổ A4 — 100% Offline)</h3>
    <div class="muted" id="modal8dSubtitle">Điền thông tin truy xuất lô hàng để đóng dấu SHA-256 và xuất bản in A4 / Lưu PDF.</div>
    <div class="grid2eq" style="margin-top:12px;">
      <div><label>Mã hồ sơ 8D (Case ID)</label><input type="text" id="m8dCase" value="8D-FTIR-2026-001" /></div>
      <div><label>Tên linh kiện / Mẫu</label><input type="text" id="m8dPart" placeholder="vd: Màng loa / Keo cổ côn" /></div>
      <div><label>Số lô sản xuất (Lot No.)</label><input type="text" id="m8dLot" placeholder="vd: LOT-2612-A" /></div>
      <div><label>Khách hàng / Dây chuyền</label><input type="text" id="m8dCust" placeholder="vd: Line Assembly #2" /></div>
    </div>
    <div style="margin-top:10px;"><label>Kỹ sư phân tích (Analyst)</label><input type="text" id="m8dAnalyst" value="QC Failure-Analysis Lab" /></div>
    <div style="margin-top:10px;"><label>Ghi chú hiện trường QC (Notes)</label><textarea id="m8dNotes" rows="2" placeholder="Mô tả vị trí lỗi, nhận xét hiện trường..."></textarea></div>
    <div style="display:flex; gap:8px; justify-content:flex-end; margin-top:16px;">
      <button class="btn sec" onclick="close8DModal()">Đóng</button>
      <button class="btn teal" onclick="submit8DReport(false)">Tải tệp HTML 8D</button>
      <button class="btn navy" onclick="submit8DReport(true)">Mở Bản In A4 / Lưu PDF</button>
    </div>
  </div>
</div>

<script>
let batchResults = [];
let currentSingleItem = null;
let subState = { fileA: null, fileB: null, lastRes: null, lastPayload: null };
let cmpState = { fileA: null, fileB: null, lastPayload: null };
let fldState = { fileQ: null };
let kkState = { file: null, lastPayload: null };
let mcrState = { files: [], lastPayload: null };
let active8DMode = 'single';
let alphaDebounce = null;
let phiDebounce = null;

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
  document.getElementById('mcrLabel').textContent = `✓ Đã nạp ${mcrState.files.length} điểm đo: ` + mcrState.files.slice(0, 3).map(x => x.filename).join(', ') + (mcrState.files.length > 3 ? '...' : '');
  document.getElementById('mcrDrop').classList.add('loaded');
  document.getElementById('btnRunMCR').disabled = mcrState.files.length < 2;
  document.getElementById('mcrStatus').textContent = mcrState.files.length >= 2
    ? `Sẵn sàng tách mù ${mcrState.files.length} điểm đo (không cần phổ keo gốc B).`
    : 'Cần chọn ít nhất 2 tệp điểm đo khác nhau.';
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
  if (!resp.ok) { alert(data.error || 'Lỗi nạp basis'); return; }
  document.getElementById('basisAuditBox').style.display = 'none';
  document.getElementById('statusBar').innerHTML =
    `Cơ sở đang dùng: <strong>${file.name} (${data.count} mẫu cơ sở cục bộ)</strong>`;
}

async function resetPhysicsBasis() {
  const resp = await fetch('/api/reset_basis', { method: 'POST' });
  const data = await resp.json();
  if (resp.ok) {
    document.getElementById('basisAuditBox').style.display = 'none';
    document.getElementById('statusBar').innerHTML =
      `Cơ sở đang dùng: <strong>Cơ sở vật lý chuẩn (${data.count} họ không cần thư viện)</strong>`;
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
  if (!resp.ok) { alert(data.error || 'Lỗi tạo basis cục bộ'); return; }
  document.getElementById('statusBar').innerHTML =
    `Cơ sở đang dùng: <strong>Basis QC nội bộ vừa tạo (${data.count} mẫu từ ${files.length} tệp .0 — đã tải về qc_basis.json)</strong>`;

  const audits = data.purity_audit || [];
  const flagged = audits.filter(a => a.status !== 'CLEAN');
  const box = document.getElementById('basisAuditBox');
  box.style.display = 'block';
  if (!flagged.length) {
    box.style.background = '#f0fdf4';
    box.style.borderColor = '#86efac';
    box.innerHTML = `<strong>Kiểm toán Độ tinh khiết Tập chuẩn:</strong> Tất cả ${audits.length}/${audits.length} mẫu chuẩn đều ĐẠT SẠCH (không bão hòa, không lẫn vòng thơm/phụ gia lạ).`;
  } else {
    box.style.background = '#fffbeb';
    box.style.borderColor = '#fcd34d';
    const lis = flagged.map(a =>
      `<li><strong>${a.filename}</strong> [${a.slot_id}] <span class="badge ${a.status==='REJECT_RECOMMENDED'?'b-alert':'b-warn'}">${a.status}</span>: ${a.issues.join(' | ')}</li>`
    ).join('');
    box.innerHTML = `<strong>Kiểm toán Độ tinh khiết Tập chuẩn (${flagged.length}/${audits.length} tệp có cảnh báo):</strong><ul class="compact">${lis}</ul>`;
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
        micro_mode: sigMode === 'micro',
        auto_denoise: sigMode !== 'raw',
        suppress_water_vapor: sigMode !== 'raw'
      })
    });
    const data = await resp.json();
    if (!resp.ok) { alert(`Lỗi đọc ${f.name}: ${data.error}`); continue; }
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
  if (ax.surface_wax_bloom) tags.push('NỞ SÁP BỀ MẶT');
  if (ax.oxidation_alert) tags.push('OXY HÓA');
  if (ax.free_isocyanate_alert) tags.push('FREE -N=C=O');
  return tags.join(' • ') || ax.hydration_state;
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
    const labelVi = (ep && ep.verdict_label_vi) || d.level3_material_vi || ax.de_novo_family_vi || ax.de_novo_family;
    const tierBadge = ep
      ? `<span class="badge ${badgeClass(ep.verdict_tier)}">${ep.verdict_tier.split('_')[0]} (${Math.round(ep.calibrated_reliability*100)}%)</span>`
      : `<span class="badge ${badgeClass(d.decision_level)}">${d.decision_level}</span>`;
    const tr = document.createElement('tr');
    tr.style.cursor = 'pointer';
    tr.onclick = () => renderItem(batchResults[idx]);
    tr.innerHTML = `<td><strong>${item.filename}</strong></td>
      <td>${tierBadge}</td>
      <td><span class="badge ${badgeClass(fr.quality_grade || 'PASS')}">${fr.quality_grade || 'PASS'}</span></td>
      <td>${fr.raw_snr ?? '-'}</td>
      <td>${d.residual.explained_r2.toFixed(3)}</td>
      <td><strong>${labelVi}</strong></td>
      <td>${summarizeProcess(ax)}</td>`;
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
  const mainVi = (ep && ep.verdict_label_vi) || d.level3_material_vi || ax.de_novo_family_vi || '';
  document.getElementById('samplePlainVi').textContent = mainVi ? `Kết luận chuyên gia: ${mainVi}` : '';

  document.getElementById('sampleMeta').innerHTML =
    `<span>Đầu đo: <strong>${l1.modality}</strong></span>` +
    `<span>Dải số sóng: <strong>${l1.wavenumber_range_cm1[0]}–${l1.wavenumber_range_cm1[1]} cm⁻¹</strong></span>` +
    `<span>Raw SNR: <strong>${fr.raw_snr ?? '—'}</strong></span>` +
    `<span>R² giải thích: <strong>${d.residual.explained_r2.toFixed(3)}</strong></span>` +
    `<span>Điểm bất thường s: <strong>${d.nonconformity_score.toFixed(3)}</strong></span>` +
    (d.far_ir_cutoff_warning ? `<span class="badge b-warn">Cảnh báo oxit vô cơ dưới 650 cm⁻¹</span>` : '');

  document.getElementById('headlineBadges').innerHTML =
    (ep ? `<span class="badge ${badgeClass(ep.verdict_tier)}">${ep.verdict_tier} • P=${(ep.calibrated_reliability*100).toFixed(1)}%</span> ` : '') +
    `<span class="badge ${badgeClass(d.decision_level)}">${d.decision_level} (${Math.round(d.confidence*100)}%)</span> ` +
    `<span class="badge ${badgeClass(d.residual.disposition)}">${d.residual.disposition}</span> ` +
    (d.bom_status !== 'NOT_PROVIDED' ? `<span class="badge ${badgeClass(d.bom_status)}">${d.bom_status}</span>` : '');

  // Stage 5 Expert Epistemic Protocol Panel (v0.9)
  const epPanel = document.getElementById('epistemicPanel');
  if (ep && epPanel) {
    epPanel.style.display = 'block';
    document.getElementById('epTierBadge').innerHTML = `<span class="badge ${badgeClass(ep.verdict_tier)}">${ep.verdict_tier}</span>`;
    document.getElementById('epRelBadge').innerHTML = `<span class="badge ${badgeClass(ep.reliability_band)}">Tin cậy OOF: ${(ep.calibrated_reliability*100).toFixed(1)}% (${ep.reliability_band})</span>`;
    let errHtml = ep.self_error_detected
      ? `<span class="badge b-alert">TỰ PHÁT HIỆN MÂU THUẪN NỘI TẠI</span>`
      : `<span class="badge b-ok">Nhất quán đa tầng</span>`;
    if (ep.plasticized_pvc_cutoff_alert) {
      errHtml += ` <span class="badge b-alert">CẢNH BÁO CẮT MCT 650 cm⁻¹ (PVC HÓA DẺO)</span>`;
    }
    if (ep.kk_shadow_recovered) {
      errHtml += ` <span class="badge b-lab">AUTO-KK SHADOW (φ=${(ep.kk_phase_deg||0)>=0?'+':''}${(ep.kk_phase_deg||0).toFixed(1)}°, triệt ${(ep.kk_neg_reduction_pct||0).toFixed(0)}% âm)</span>`;
    }
    document.getElementById('epSelfErrBadge').innerHTML = errHtml;
    document.getElementById('epFragBadge').innerHTML = `<span class="badge ${ep.fragility_score >= 0.45 ? 'b-warn' : 'b-info'}">Fragility: ${ep.fragility_score.toFixed(2)}</span>`;
    document.getElementById('epVerdictLabel').textContent = `${ep.verdict_label_vi} (${ep.verdict_label_en})`;
    const ch = ep.composite_hypothesis;
    let compTxt = '';
    if (ch) {
      const cNames = (ch.components && ch.components.length)
        ? ch.components.map(c => c.name_vi || c.species_id).join(' + ')
        : (ch.primary_name_vi + ' + ' + ch.secondary_name_vi + (ch.tertiary_name_vi ? ' + ' + ch.tertiary_name_vi : ''));
      const nPeeled = (ch.resolved_peaks_cm1 || []).length;
      compTxt = ` [Tách phổ tổ hợp ${ch.n_components || 2} cấu tử (Stage 5.2B): ${cNames} • phủ đỉnh chung ${Math.round(ch.joint_peak_coverage*100)}% • triệt tiêu ${nPeeled} đỉnh dư]`;
    }
    const sketchTxt = (ep.novel_sketch && ep.novel_sketch.sketch_summary_vi) ? ` Phác thảo hóa học: ${ep.novel_sketch.sketch_summary_vi}` : '';
    document.getElementById('epAbstainNote').textContent = (ep.abstention_explanation_vi || ep.verdict_tier_vi || '') + compTxt + (ep.should_abstain ? sketchTxt : '');

    document.getElementById('epFalsificationGrid').innerHTML = (ep.falsification_checks || []).map(c =>
      `<div class="kpi"><div class="k-lbl">${c.check_id}: ${c.title_vi}</div>` +
      `<div class="k-val"><span class="badge ${badgeClass(c.status)}">${c.status}</span></div>` +
      `<div class="k-sub">${c.detail_vi}</div></div>`
    ).join('');

    const elims = (ep.eliminated_competitors || []).slice(0, 5);
    document.getElementById('epElimList').innerHTML = elims.length
      ? elims.map(e => `<li><strong>${e.name_vi}:</strong> ${(e.reasons_vi && e.reasons_vi[0]) || ''}</li>`).join('')
      : '<li>Không có đối thủ cận kề bị loại trừ đặc biệt.</li>';

    const bs = (ep.blind_spots || []).slice(0, 3).map(b => `<li><span class="badge b-warn">VÙNG MÙ</span> <strong>${b.band_cm1} cm⁻¹:</strong> ${b.assignment_vi} — ${b.reason_vi}</li>`);
    const nx = (ep.next_experiments || []).slice(0, 3).map(n => `<li><span class="badge b-lab">BƯỚC ${n.priority}</span> <strong>${n.action_vi}</strong> — ${n.rationale_vi}</li>`);
    document.getElementById('epNextList').innerHTML = (bs.concat(nx)).join('') || '<li>Không cần bổ sung thí nghiệm tiếp theo.</li>';
  } else if (epPanel) {
    epPanel.style.display = 'none';
  }

  // Stage 2.5 Axiom Lab Panel
  document.getElementById('deNovoFamilyVi').textContent = ax.de_novo_family_vi || ax.de_novo_family;
  document.getElementById('deNovoFamily').textContent = `(${ax.de_novo_family})`;
  document.getElementById('deNovoRoleVi').textContent = ax.de_novo_role_vi ? `Ứng dụng / Nguồn gốc thực tế: ${ax.de_novo_role_vi}` : '';
  document.getElementById('deNovoExp').textContent = ax.de_novo_explanation;

  let alertBadges = '';
  if (ax.methacrylate_cure_state !== 'NOT_APPLICABLE') {
    alertBadges += `<span class="badge ${badgeClass(ax.methacrylate_cure_state)}">SGA: ${ax.methacrylate_cure_state} (${ax.estimated_cure_conversion_pct ?? '-'}%)</span> `;
  }
  if (ax.surface_wax_bloom) alertBadges += `<span class="badge b-warn">CẢNH BÁO NỞ SÁP BỀ MẶT (WAX+)</span> `;
  if (ax.oxidation_alert) alertBadges += `<span class="badge b-alert">CẢNH BÁO OXY HÓA</span> `;
  if (ax.free_isocyanate_alert) alertBadges += `<span class="badge b-alert">ISOCYANATE TỰ DO (-N=C=O)</span> `;
  document.getElementById('processAlerts').innerHTML = alertBadges || `<span class="badge b-ok">Không có cảnh báo quy trình</span>`;

  let cureKpi = '';
  if (ax.methacrylate_cure_state !== 'NOT_APPLICABLE' && ax.estimated_cure_conversion_pct !== null) {
    const pct = ax.estimated_cure_conversion_pct;
    const fillColor = pct >= 85 ? '#15803d' : (pct >= 45 ? '#d97706' : '#dc2626');
    cureKpi = `<div class="kpi"><div class="k-lbl">Độ chuyển hóa keo SGA</div>
      <div class="k-val">${pct.toFixed(1)}%</div>
      <div class="gauge-track"><div class="gauge-fill" style="width:${pct}%; background:${fillColor};"></div></div>
      <div class="k-sub">${ax.methacrylate_cure_state}</div></div>`;
  }

  document.getElementById('axiomKpis').innerHTML = `
    <div class="kpi"><div class="k-lbl">Thước đo Carbonyl (C=O)</div><div class="k-val">${ax.carbonyl_peak_cm1 ? ax.carbonyl_peak_cm1 + ' cm⁻¹' : 'Không có'}</div><div class="k-sub">${ax.carbonyl_class}</div></div>
    <div class="kpi"><div class="k-lbl">Mạch Alkyl (CH₂/CH₃ & 720)</div><div class="k-val">${ax.ch2_ch3_ratio !== null ? ax.ch2_ch3_ratio : '—'} / ${ax.methylene_rock_720.toFixed(2)}</div><div class="k-sub">${ax.cis_unsaturation_3004 ? 'Có nối đôi cis 3004 cm⁻¹' : 'Bão hòa / không cis-alkene'}</div></div>
    <div class="kpi"><div class="k-lbl">Chỉ số Thơm & Hydrat hóa</div><div class="k-val">${ax.aromaticity_index.toFixed(2)} • ${ax.hydration_state}</div><div class="k-sub">${d.gated_out_slots.length ? 'Cổng khóa: ' + d.gated_out_slots.join(', ') : 'Không khóa cổng nào'}</div></div>
    ${cureKpi}
  `;
  document.getElementById('axiomSignals').innerHTML = ax.diagnostic_signals.length
    ? ax.diagnostic_signals.map(s => `<span class="badge b-info" style="font-weight:500;">${s}</span>`).join(' ')
    : '<span class="muted">Không có tín hiệu ngoại lệ bổ sung.</span>';

  // Stage 1.5 Adversarial Forensics Panel
  document.getElementById('forensicsBadge').innerHTML = `<span class="badge ${badgeClass(fr.quality_grade || 'PASS')}">${fr.quality_grade || 'PASS'}</span>`;
  const hisStr = (fr.his_operations && fr.his_operations.length) ? fr.his_operations.join(', ') : 'Chưa ghi HIS';
  document.getElementById('forensicsMeta').innerHTML =
    `<span>Raw SNR: <strong>${fr.raw_snr ?? '-'}</strong></span>` +
    `<span>Max A: <strong>${fr.max_raw_absorbance ?? '-'}</strong></span>` +
    `<span>Min A: <strong>${fr.min_raw_absorbance ?? '-'}</strong></span>` +
    `<span>RES: <strong>${fr.resolution_cm1 ? fr.resolution_cm1 + ' cm⁻¹' : '—'}</strong></span>` +
    `<span>Δbase Mie: <strong>${fr.baseline_tilt_mie ?? 0}</strong></span>` +
    `<span>HIS: <strong>${hisStr}</strong></span>` +
    (fr.decoded_origin ? `<span>Xuất xứ (CP932): <strong>${fr.decoded_origin}</strong></span>` : '');

  const advTags = [];
  if (fr.ir_inactive_suspect) advTags.push('<span class="badge b-alert">KHÔNG HOẠT ĐỘNG IR / KIM LOẠI</span>');
  if (fr.low_snr_unreliable) advTags.push('<span class="badge b-alert">SNR &lt; 10 • KHÓA LEVEL 3</span>');
  if (fr.denoised_applied) advTags.push('<span class="badge b-lab">Đã khử nhiễu Savitzky–Golay</span>');
  if (fr.water_vapor_interference) advTags.push(`<span class="badge ${fr.water_vapor_suppressed?'b-lab':'b-warn'}">${fr.water_vapor_suppressed?'Đã diệt răng cưa hơi nước':'Nhiễu hơi nước'}</span>`);
  if (fr.dispersive_distortion) advTags.push('<span class="badge b-alert">Méo tán sắc KK / Mẫu đen Carbon</span>');
  if (fr.negative_ghost_peaks_cm1 && fr.negative_ghost_peaks_cm1.length) advTags.push(`<span class="badge b-alert">Bóng âm tinh thể bẩn (${fr.negative_ghost_peaks_cm1.join(', ')})</span>`);
  if (fr.straight_line_co2_edited) advTags.push('<span class="badge b-warn">CO₂ vẽ thẳng</span>');
  document.getElementById('adversarialBadges').innerHTML = advTags.join(' ');

  const gBox = document.getElementById('crystalGuidance');
  if (fr.recommended_crystal) {
    gBox.style.display = 'block';
    gBox.innerHTML = `<strong>Khuyến nghị Đầu đo & Thao tác Lab:</strong> ${fr.recommended_crystal}`;
  } else {
    gBox.style.display = 'none';
  }

  const fWarns = fr.warnings || [];
  document.getElementById('forensicsWarnings').innerHTML = fWarns.length
    ? `<ul class="compact" style="color:#92400e;">${fWarns.map(w => `<li>${w}</li>`).join('')}</ul>`
    : `<div class="muted" style="margin-top:6px;">Phổ sạch quang học (không bão hòa, không bóng âm, không méo tán sắc, SNR tốt).</div>`;

  // Full-Spectrum Microstructure Panel
  const microItems = [
    ...(mi.far_ir_signatures || []),
    ...(mi.mineral_oh_signatures || []),
    ...(mi.notes || []),
    ...(mi.surface_layer_hint ? [mi.surface_layer_hint] : []),
  ];
  document.getElementById('microBadge').innerHTML = fr.far_ir_available
    ? `<span class="badge b-lab">Mở khóa Far-IR &lt; 650 cm⁻¹</span>`
    : `<span class="badge b-info">Cửa sổ 650–3800 cm⁻¹</span>`;
  document.getElementById('microMeta').innerHTML =
    `<span>Xuyên sâu ATR (cao/thấp): <strong>${mi.atr_depth_ratio_hi_lo ?? '—'}</strong></span>` +
    (mi.pp_isotacticity_index !== null && mi.pp_isotacticity_index !== undefined ? `<span>Tinh thể PP: <strong>${mi.pp_isotacticity_index}</strong></span>` : '') +
    (mi.pet_crystallinity_index !== null && mi.pet_crystallinity_index !== undefined ? `<span>Tinh thể PET: <strong>${mi.pet_crystallinity_index}</strong></span>` : '') +
    (mi.carbonyl_aging_index !== null && mi.carbonyl_aging_index !== undefined ? `<span>Lão hóa CI: <strong>${mi.carbonyl_aging_index}</strong></span>` : '') +
    (mi.abs_butadiene_retention !== null && mi.abs_butadiene_retention !== undefined ? `<span>Butadiene ABS: <strong>${mi.abs_butadiene_retention}</strong></span>` : '') +
    (mi.thin_film_thickness_um ? `<span>Độ dày màng ≈ <strong>${mi.thin_film_thickness_um} µm</strong></span>` : '');
  const d2Txt = (mi.second_deriv_shoulders_cm1 && mi.second_deriv_shoulders_cm1.length)
    ? `<div class="muted" style="margin-top:6px;"><strong>Đỉnh vai ẩn (Đạo hàm bậc 2 d²A/dν²):</strong> ${mi.second_deriv_shoulders_cm1.join(', ')} cm⁻¹</div>`
    : '';
  document.getElementById('microList').innerHTML = (microItems.length
    ? `<ul class="compact">${microItems.map(x => `<li>${x}</li>`).join('')}</ul>`
    : `<div class="muted" style="margin-top:6px;">Không có đỉnh vô cơ Far-IR / Hydroxyl khoáng bổ sung.</div>`) + d2Txt;

  // Decision Summary & Components Table (Unified Stage-5 Authority in v0.10)
  const epCommitted = !!(ep && ['T4_EXACT_SPECIES', 'T3_COMPOSITE_BLEND', 'T3_POLYMER_FAMILY'].includes(ep.verdict_tier));
  let html = '';
  if (d.level3_material_vi) html += `<div><strong>Tên công nghiệp (VN):</strong> <span style="color:#1e3a8a; font-weight:700;">${d.level3_material_vi}</span></div>`;
  if (d.level3_material) html += `<div><strong>Cấp 3 (Kỹ thuật):</strong> ${d.level3_material}</div>`;
  if (d.level2_families.length) html += `<div><strong>Cấp 2 (Họ vật liệu${epCommitted ? ' — đồng bộ Stage 5' : ''}):</strong> ${d.level2_families.join(' + ')}</div>`;
  if (d.abstention_reason) html += `<div style="margin-top:4px; color:#991b1b; font-weight:600;"><strong>Lý do dừng/khóa an toàn:</strong> ${d.abstention_reason}</div>`;
  html += `<div class="muted" style="margin-top:4px;"><strong>Phần dư r_C:</strong> ${d.residual.disposition_vi || d.residual.notes}` +
    (d.residual.unexplained_peaks_cm1.length ? ` (Đỉnh lạ: ${d.residual.unexplained_peaks_cm1.join(', ')} cm⁻¹)` : '') + `</div>`;
  if (d.bom_notes) html += `<div class="muted" style="margin-top:4px;"><strong>BOM hậu kiểm:</strong> ${d.bom_notes}</div>`;
  document.getElementById('decisionSummary').innerHTML = html;

  const ct = document.querySelector('#compTable tbody');
  ct.innerHTML = d.components.length ? d.components.map(c => {
    const sh = c.shift_cm1 === 0 ? '0' : (c.shift_cm1 > 0 ? `+${c.shift_cm1}` : `${c.shift_cm1}`);
    const reason = c.peak_pursuit_reason || 'Global variance';
    return `<tr><td><strong>${c.plain_label_vi || c.material_label}</strong><div class="muted">${c.material_label} • ${c.role_hint_vi || c.family_label}</div></td>
      <td>${Math.round(c.weight_fraction*100)}%</td>
      <td>${sh} cm⁻¹</td>
      <td>${c.marginal_r2.toFixed(3)}</td>
      <td class="muted">${reason}</td></tr>`;
  }).join('') : (epCommitted
    ? `<tr><td colspan="5" class="muted">Đã xác thực bằng hệ tiên đề phổ <strong>Stage 5 (50 nguyên mẫu hữu cơ &amp; vô cơ)</strong>: <strong>${ep.verdict_label_vi}</strong> — ẩn bảng khớp NNLS 18-nguyên-tử để tránh gán nhầm họ nhựa.</td></tr>`
    : '<tr><td colspan="5" class="muted">Không có thành phần vượt ngưỡng tin cậy (hoặc bị khóa an toàn chống đoán sai).</td></tr>');

  const lt = document.querySelector('#l1Table tbody');
  const activeL1 = l1.findings.filter(f => f.status !== 'ABSENT');
  lt.innerHTML = activeL1.length ? activeL1.map(f =>
    `<tr><td>${f.label}</td><td><span class="badge ${badgeClass(f.status)}">${f.status}</span></td><td>${Math.round(f.confidence*100)}%</td><td>${f.supporting_peaks_cm1.join(', ') || '-'}</td></tr>`
  ).join('') : '<tr><td colspan="4" class="muted">Không phát hiện nhóm chức hữu cơ trên ngưỡng.</td></tr>';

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
    <text x="${W/2}" y="${H-1}" font-size="11" text-anchor="middle" fill="#475569">Số sóng (cm⁻¹) — Toàn dải 400–4000 cm⁻¹</text>
  `;
}

// ==================== TAB 2: SUBTRACTION ====================
function onAlphaSlide(val) {
  document.getElementById('alphaValLbl').textContent = `Chỉnh tay α = ${parseFloat(val).toFixed(2)}`;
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
  if (!resp.ok) { alert(data.error || 'Lỗi tách phổ'); return; }
  subState.lastRes = data.residual_analysis;
  subState.lastPayload = data;
  document.getElementById('btnInspectRes').disabled = false;
  document.getElementById('btn8DSub').disabled = false;
  const sub = data.subtraction;
  if (manualAlpha === null) {
    document.getElementById('alphaSlider').value = Math.min(2.5, sub.optimal_alpha).toFixed(2);
    document.getElementById('alphaValLbl').textContent = `Tự động tối ưu α = ${sub.optimal_alpha.toFixed(3)}`;
  }

  document.getElementById('subResultPanel').style.display = 'block';
  document.getElementById('subSummaryBox').innerHTML = sub.summary_vi;
  document.getElementById('subKpis').innerHTML = `
    <div class="kpi"><div class="k-lbl">Hệ số trừ α & Dịch δ</div><div class="k-val">${sub.optimal_alpha.toFixed(3)} • ${sub.optimal_shift_cm1 >= 0 ? '+' : ''}${sub.optimal_shift_cm1} cm⁻¹</div><div class="k-sub">${sub.cross_crystal_harrick_applied ? 'Đã chuẩn hóa Harrick' : 'Cùng phương thức quang học'}</div></div>
    <div class="kpi"><div class="k-lbl">Năng lượng nền đã loại</div><div class="k-val">${sub.removed_variance_pct.toFixed(1)}%</div><div class="k-sub">Đỉnh dư cực đại: ${sub.residual_peak_scale}</div></div>
    <div class="kpi"><div class="k-lbl">Cảnh báo trừ quá tay</div><div class="k-val">${sub.over_subtraction_warning ? '<span style="color:#b91c1c;">CÓ (' + Math.round(sub.over_subtraction_ratio*100) + '%)</span>' : '<span style="color:#15803d;">An toàn (' + Math.round(sub.over_subtraction_ratio*100) + '%)</span>'}</div><div class="k-sub">Tỷ lệ hố âm / đỉnh A</div></div>
    <div class="kpi"><div class="k-lbl">SNR phần dư dị vật</div><div class="k-val">${sub.residual_snr}</div><div class="k-sub">Sẵn sàng giải mã độc lập</div></div>
  `;

  const dec = data.residual_analysis.decision;
  const ax = dec.axioms;
  const viName = dec.level3_material_vi || ax.de_novo_family_vi || ax.de_novo_family;
  const compStr = dec.components.length
    ? dec.components.map(c => `<li><strong>${c.plain_label_vi || c.material_label}</strong> (${Math.round(c.weight_fraction*100)}%, δ=${c.shift_cm1} cm⁻¹)</li>`).join('')
    : '<li class="muted">Không có cấu tử vượt ngưỡng (xem suy luận Tiên đề bên trên).</li>';
  document.getElementById('subResidualDecode').innerHTML = `
    <div class="vi-headline">${viName}</div>
    <div class="row-meta"><span class="badge ${badgeClass(dec.decision_level)}">${dec.decision_level}</span> <span>R² = <strong>${dec.residual.explained_r2.toFixed(3)}</strong></span></div>
    <div class="muted" style="margin-top:6px;"><strong>Tiên đề Hóa lý (De Novo):</strong> ${ax.de_novo_explanation}</div>
    <ul class="compact">${compStr}</ul>
  `;

  const pt = document.querySelector('#subPeakTable tbody');
  pt.innerHTML = (sub.top_residual_peaks_cm1 || []).length
    ? sub.top_residual_peaks_cm1.map(p => `<tr><td><strong>${p.wavenumber_cm1}</strong></td><td>${p.absorbance}</td><td>${p.hint_vi}</td></tr>`).join('')
    : '<tr><td colspan="3" class="muted">Không có đỉnh dị vật rõ rệt còn lại.</td></tr>';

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
  if (!resp.ok) { alert(c.error || 'Lỗi so sánh'); return; }
  cmpState.lastPayload = c;
  document.getElementById('btn8DCmp').disabled = false;
  document.getElementById('cmpResultPanel').style.display = 'block';

  const vBox = document.getElementById('cmpVerdictBox');
  vBox.innerHTML = `<span class="badge ${badgeClass(c.verdict)}">${c.verdict}</span> &nbsp; ${c.verdict_vi}`;
  vBox.style.background = c.verdict === 'IDENTICAL_MATCH' ? '#f0fdf4' : (c.verdict === 'DUAL_CRYSTAL_DEPTH_PROFILE' ? '#f0fdfa' : '#fef2f2');

  document.getElementById('cmpKpis').innerHTML = `
    <div class="kpi"><div class="k-lbl">Điểm lai tổng hợp (Hybrid)</div><div class="k-val">${(c.hybrid_score*100).toFixed(1)}%</div><div class="k-sub">Dịch đỉnh tối ưu δ = ${c.optimal_shift_cm1 >= 0 ? '+' : ''}${c.optimal_shift_cm1} cm⁻¹</div></div>
    <div class="kpi"><div class="k-lbl">Cosine Toàn phổ</div><div class="k-val">${(c.global_cosine*100).toFixed(1)}%</div><div class="k-sub">${c.cross_crystal_harrick_applied ? 'Đã hiệu chỉnh Harrick 1/ν' : 'Cùng chế độ quang học'}</div></div>
    <div class="kpi"><div class="k-lbl">Đạo hàm bậc 1 (Chống lệch nền)</div><div class="k-val">${(c.first_deriv_corr*100).toFixed(1)}%</div><div class="k-sub">Đo hình dạng đỉnh thực chất</div></div>
    <div class="kpi"><div class="k-lbl">Cosine Vùng vân tay (650–1800)</div><div class="k-val">${(c.fingerprint_cosine*100).toFixed(1)}%</div><div class="k-sub">A: ${c.modality_a} • B: ${c.modality_b}</div></div>
  `;

  const dBox = document.getElementById('cmpDriftBox');
  if (c.process_drift_notes && c.process_drift_notes.length) {
    dBox.style.display = 'block';
    dBox.innerHTML = `<strong>Kiểm toán Trôi lô / Chiều sâu quang học:</strong><ul class="compact">${c.process_drift_notes.map(n => `<li>${n}</li>`).join('')}</ul>`;
  } else {
    dBox.style.display = 'none';
  }

  const tA = document.querySelector('#cmpTableA tbody');
  tA.innerHTML = (c.excess_in_a || []).length
    ? c.excess_in_a.map(p => `<tr><td><strong>${p.wavenumber_cm1}</strong></td><td>+${p.delta_norm}</td><td>${p.hint_vi}</td></tr>`).join('')
    : '<tr><td colspan="3" class="muted">Không có đỉnh vượt trội đáng kể ở A.</td></tr>';
  const tB = document.querySelector('#cmpTableB tbody');
  tB.innerHTML = (c.excess_in_b || []).length
    ? c.excess_in_b.map(p => `<tr><td><strong>${p.wavenumber_cm1}</strong></td><td>-${p.delta_norm}</td><td>${p.hint_vi}</td></tr>`).join('')
    : '<tr><td colspan="3" class="muted">Không có đỉnh vượt trội đáng kể ở B.</td></tr>';

  drawSignedTriplePlot('cmpSvg', c.wavenumbers, c.curve_a_norm, c.curve_b_norm, c.diff_curve, '#1e3a8a', '#0f766e', '#dc2626');
}

// ==================== TAB 4: OFFLINE COMPANY FOLDER MATCHER ====================
async function runFolderSearch() {
  if (!fldState.fileQ) return;
  const folderPath = document.getElementById('folderPathInput').value.trim();
  if (!folderPath) { alert('Vui lòng nhập đường dẫn thư mục chứa các tệp chuẩn công ty.'); return; }
  document.getElementById('folderStatus').innerHTML = 'Đang quét thư mục nội bộ (lần đầu sẽ nạp cache vào RAM)...';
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
    document.getElementById('folderStatus').innerHTML = `<span style="color:#b91c1c;">Lỗi: ${data.error}</span>`;
    return;
  }
  const dt = ((performance.now() - t0) / 1000).toFixed(2);
  document.getElementById('folderStatus').innerHTML = `Hoàn tất trong <strong>${dt}s</strong> • Tìm thấy <strong>${data.hits.length}</strong> mẫu khớp nhất trong <code>${folderPath}</code>.`;
  document.getElementById('folderResultPanel').style.display = 'block';
  const tb = document.querySelector('#folderTable tbody');
  tb.innerHTML = data.hits.map(h => `<tr>
    <td><strong>#${h.rank}</strong></td>
    <td><strong>${h.filename}</strong><div class="muted">${h.decoded_name}</div></td>
    <td>${h.plain_label_vi}</td>
    <td><span class="badge ${h.hybrid_score>=0.92?'b-ok':(h.hybrid_score>=0.80?'b-warn':'b-info')}">${(h.hybrid_score*100).toFixed(1)}%</span></td>
    <td>${(h.global_cosine*100).toFixed(1)}%</td>
    <td>${(h.first_deriv_corr*100).toFixed(1)}%</td>
    <td>${(h.fingerprint_cosine*100).toFixed(1)}%</td>
    <td>${h.optimal_shift_cm1 >= 0 ? '+' : ''}${h.optimal_shift_cm1}</td>
    <td class="muted">${h.modality}</td>
  </tr>`).join('') || '<tr><td colspan="9" class="muted">Không tìm thấy tệp .0/.1/.2/.JDX nào trong thư mục.</td></tr>';
}

async function runFolderAudit() {
  const folderPath = document.getElementById('folderPathInput').value.trim();
  if (!folderPath) { alert('Vui lòng nhập đường dẫn thư mục kho phổ cần kiểm toán vệ sinh.'); return; }
  document.getElementById('folderStatus').innerHTML = 'Đang chạy Stage 5.3 Kiểm toán Vệ sinh Kho phổ (tự động bắt gán sai nhãn, OOD, hỗn hợp, trùng lặp và cắt MCT 650 cm⁻¹)...';
  const t0 = performance.now();
  const resp = await fetch('/api/audit_folder', {
    method: 'POST',
    headers: {'Content-Type': 'application/json'},
    body: JSON.stringify({ folder_path: folderPath })
  });
  const rep = await resp.json();
  if (!resp.ok) {
    document.getElementById('folderStatus').innerHTML = `<span style="color:#b91c1c;">Lỗi kiểm toán: ${rep.error}</span>`;
    return;
  }
  const dt = ((performance.now() - t0) / 1000).toFixed(2);
  document.getElementById('folderStatus').innerHTML = `Kiểm toán hoàn tất trong <strong>${dt}s</strong> trên <strong>${rep.total_scanned}</strong> tệp phổ.`;
  document.getElementById('folderAuditPanel').style.display = 'block';
  document.getElementById('folderAuditSummary').textContent = rep.summary_vi;
  const ic = rep.issue_counts || {};
  document.getElementById('folderAuditKpis').innerHTML = `
    <div class="kpi"><div class="k-lbl">Tổng số tệp quét</div><div class="k-val">${rep.total_scanned}</div><div class="k-sub">${rep.clean_count} sạch • ${rep.flagged_sample_count} cần rà soát</div></div>
    <div class="kpi"><div class="k-lbl">Mâu thuẫn nhãn (LABEL_CONFLICT)</div><div class="k-val">${ic.LABEL_CONFLICT || 0}</div><div class="k-sub">Tệp bị xếp sai thư mục họ nhựa</div></div>
    <div class="kpi"><div class="k-lbl">OOD / Hỗn hợp trong thư mục đơn</div><div class="k-val">${(ic.OOD_IN_PURE_FOLDER || 0) + (ic.COMPOSITE_IN_PURE_FOLDER || 0)}</div><div class="k-sub">OOD: ${ic.OOD_IN_PURE_FOLDER || 0} • Blend: ${ic.COMPOSITE_IN_PURE_FOLDER || 0}</div></div>
    <div class="kpi"><div class="k-lbl">Trùng lặp / Cắt MCT / Lỗi T0</div><div class="k-val">${(ic.DUPLICATE_SPECTRUM || 0) + (ic.DETECTOR_CUTOFF_RISK || 0) + (ic.QUALITY_REJECT || 0)}</div><div class="k-sub">Dup: ${ic.DUPLICATE_SPECTRUM || 0} • MCT: ${ic.DETECTOR_CUTOFF_RISK || 0} • T0: ${ic.QUALITY_REJECT || 0}</div></div>
  `;
  const tb = document.querySelector('#folderAuditTable tbody');
  const fds = rep.findings || [];
  tb.innerHTML = fds.map(f => `<tr>
    <td><span class="badge ${badgeClass(f.severity)}">${f.severity}</span></td>
    <td><strong>${f.issue_type}</strong></td>
    <td><strong>${f.sample_name}</strong></td>
    <td>${f.folder_label}<div class="muted">Kỳ vọng: ${f.expected_family || '—'}</div></td>
    <td><span class="badge ${badgeClass(f.predicted_tier)}">${f.predicted_tier}</span><div class="muted">${f.predicted_family || '—'} (P=${(f.calibrated_reliability*100).toFixed(0)}%)</div></td>
    <td><div>${f.explanation_vi}</div><div class="muted" style="margin-top:3px;"><strong>Đề xuất:</strong> ${f.recommended_action_vi}</div></td>
  </tr>`).join('') || '<tr><td colspan="6" class="muted">Kho phổ hoàn toàn sạch — không phát hiện bất thường nào.</td></tr>';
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
    <text x="${W/2}" y="${H-1}" font-size="11" text-anchor="middle" fill="#475569">Số sóng (cm⁻¹)</text>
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
    <text x="${W/2}" y="${H-1}" font-size="11" text-anchor="middle" fill="#475569">Số sóng (cm⁻¹)</text>
  `;
}

// ==================== TAB 5: KRAMERS-KRONIG DISPERSION RECOVERY ====================
function onPhiSlide(val) {
  const v = parseFloat(val);
  document.getElementById('kkPhiLbl').textContent = `Thủ công φ = ${v >= 0 ? '+' : ''}${v.toFixed(1)}°`;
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
  if (!resp.ok) { alert(data.error || 'Lỗi giải méo pha KK'); return; }
  kkState.lastPayload = data;
  document.getElementById('btnInspectKK').disabled = false;
  document.getElementById('btn8DKK').disabled = false;

  const kk = data.kk;
  if (manualPhi === null) {
    document.getElementById('kkPhiSlider').value = kk.optimal_phase_deg;
    document.getElementById('kkPhiLbl').textContent = kk.applied
      ? `Tự động tối ưu φ* = ${kk.optimal_phase_deg >= 0 ? '+' : ''}${kk.optimal_phase_deg}°`
      : 'Phổ gốc sạch (φ* = 0° — Khóa bảo vệ)';
  }
  document.getElementById('kkResultPanel').style.display = 'block';
  document.getElementById('kkSummaryBox').innerHTML = kk.summary_vi;
  document.getElementById('kkKpis').innerHTML = `
    <div class="kpi"><div class="k-lbl">Trạng thái & Góc pha φ*</div><div class="k-val">${kk.applied ? (kk.optimal_phase_deg>=0?'+':'')+kk.optimal_phase_deg+'°' : 'Giữ nguyên (0°)'}</div><div class="k-sub">${kk.applied ? 'Đã áp dụng xoay pha Hilbert' : 'Khóa chống bóp méo phổ sạch'}</div></div>
    <div class="kpi"><div class="k-lbl">Triệt cánh âm tán sắc</div><div class="k-val">${kk.negative_dip_reduction_pct.toFixed(1)}%</div><div class="k-sub">Tỷ lệ âm: ${kk.before_neg_energy_ratio} → ${kk.after_neg_energy_ratio}</div></div>
    <div class="kpi"><div class="k-lbl">Khôi phục dịch đỉnh</div><div class="k-val">${kk.peak_shift_restored_cm1 >= 0 ? '+' : ''}${kk.peak_shift_restored_cm1} cm⁻¹</div><div class="k-sub">${kk.major_peak_before_cm1 ?? '—'} → ${kk.major_peak_after_cm1 ?? '—'} cm⁻¹</div></div>
    <div class="kpi"><div class="k-lbl">R² sau giải méo</div><div class="k-val">${data.recovered_analysis.decision.residual.explained_r2.toFixed(3)}</div><div class="k-sub">Cấp: ${data.recovered_analysis.decision.decision_level}</div></div>
  `;

  drawMultiCurvePlot('kkSvg', kk.wavenumbers, [
    { vals: kk.before_curve, color: '#64748b', width: 1.4, dash: '5,3' },
    { vals: kk.after_curve, color: '#1e3a8a', width: 1.9 },
  ]);

  const dec = data.recovered_analysis.decision;
  const ax = dec.axioms;
  const viName = dec.level3_material_vi || ax.de_novo_family_vi || ax.de_novo_family;
  const compLi = dec.components.length
    ? dec.components.map(c => `<li><strong>${c.plain_label_vi || c.material_label}</strong> (${Math.round(c.weight_fraction*100)}%, δ=${c.shift_cm1} cm⁻¹)</li>`).join('')
    : '<li class="muted">Xem nhận diện Tiên đề Hóa–Lý bên trên.</li>';
  document.getElementById('kkDecodeBox').innerHTML = `
    <strong>Định danh Tự động Sau Giải Méo Pha:</strong>
    <div class="vi-headline">${viName}</div>
    <div class="muted" style="margin-top:4px;">${ax.de_novo_explanation}</div>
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
  document.getElementById('mcrStatus').textContent = 'Đang chạy phân tích hạng SVD + SIMPLISMA + MCR-ALS không âm...';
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
    document.getElementById('mcrStatus').innerHTML = `<span style="color:#b91c1c;">Lỗi: ${m.error}</span>`;
    return;
  }
  mcrState.lastPayload = m;
  document.getElementById('btn8DMCR').disabled = false;
  document.getElementById('mcrStatus').textContent = `Hoàn tất tách ${m.n_components} cấu tử từ ${m.n_spots} điểm đo (R² = ${m.explained_r2.toFixed(4)}).`;
  document.getElementById('mcrResultPanel').style.display = 'block';

  const sBox = document.getElementById('mcrSummaryBox');
  sBox.innerHTML = m.summary_vi;
  sBox.style.background = m.collinearity_warning ? '#fef2f2' : '#f0fdf4';
  sBox.style.borderColor = m.collinearity_warning ? '#fecaca' : '#bbf7d0';

  document.getElementById('mcrKpis').innerHTML = `
    <div class="kpi"><div class="k-lbl">Số điểm đo → Cấu tử thuần</div><div class="k-val">${m.n_spots} điểm → ${m.n_components} chất</div><div class="k-sub">Không cần phổ keo chuẩn B</div></div>
    <div class="kpi"><div class="k-lbl">R² Giải thích Toàn ma trận</div><div class="k-val">${m.explained_r2.toFixed(4)}</div><div class="k-sub">Lack-of-Fit (LOF) = ${m.lack_of_fit_pct.toFixed(2)}%</div></div>
    <div class="kpi"><div class="k-lbl">Rủi ro Xoay nghiệm (SVD)</div><div class="k-val"><span class="badge ${m.rotational_ambiguity_risk==='LOW'?'b-ok':(m.rotational_ambiguity_risk==='MODERATE'?'b-warn':'b-alert')}">${m.rotational_ambiguity_risk}</span></div><div class="k-sub">Tỷ lệ trị riêng: ${m.singular_value_ratios.slice(0,4).join(', ')}</div></div>
  `;

  const palette = ['#1e3a8a', '#0f766e', '#dc2626', '#9333ea'];
  drawMultiCurvePlot('mcrSvg', m.wavenumbers, m.components.map((c, idx) => ({
    vals: c.spectrum_curve, color: palette[idx % palette.length], width: 1.8
  })));
  document.getElementById('mcrLegend').innerHTML = m.components.map((c, idx) =>
    `<span><strong style="color:${palette[idx % palette.length]};">━</strong> C${c.component_index}: ${c.label_vi}</span>`
  ).join('');

  document.querySelector('#mcrCompTable tbody').innerHTML = m.components.map((c, idx) => `
    <tr>
      <td><strong style="color:${palette[idx % palette.length]};">C${c.component_index}</strong></td>
      <td><strong>${c.label_vi}</strong><div class="muted">${c.de_novo_family} • ${c.decision_level}</div></td>
      <td>${c.explained_r2.toFixed(3)}</td>
      <td class="muted">${(c.top_peaks_cm1 || []).join(', ')}</td>
    </tr>
  `).join('');

  document.querySelector('#mcrConcTable tbody').innerHTML = m.spot_labels.map((lbl, sIdx) => {
    const bars = m.components.map((c, idx) => {
      const pct = c.spot_fractions_pct[sIdx];
      return `<div style="font-size:12px;"><span class="bar-mini" style="width:${Math.max(4, pct * 1.1)}px; background:${palette[idx % palette.length]};"></span>C${c.component_index}: <strong>${pct.toFixed(1)}%</strong></div>`;
    }).join('');
    return `<tr><td><strong>${lbl}</strong></td><td>${bars}</td></tr>`;
  }).join('');
}

// ==================== 1-CLICK 8D FORENSIC REPORT MODAL ====================
function open8DModal(mode) {
  active8DMode = mode;
  const titles = {
    single: 'Chế độ: Phân tích & Pháp y Đơn mẫu (Tab 1)',
    subtract: 'Chế độ: Tách Phổ Keo / Dị vật A − α·B (Tab 2)',
    compare: 'Chế độ: So sánh A vs B / Phân tầng Ge–Di (Tab 3)',
    kk: 'Chế độ: Giải Méo Pha Kramers–Kronig (Tab 5)',
    mcr: 'Chế độ: Tách Mù Đa Điểm MCR-ALS (Tab 6)',
  };
  document.getElementById('modal8dSubtitle').textContent = titles[mode] || '';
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
  if (!payload) { alert('Chưa có kết quả phân tích để xuất báo cáo 8D.'); return; }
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
      }
    })
  });
  if (!resp.ok) { const e = await resp.json().catch(() => ({})); alert(e.error || 'Lỗi xuất báo cáo 8D'); return; }
  const htmlText = await resp.text();
  close8DModal();
  if (openPrintWindow) {
    const w = window.open('', '_blank');
    if (w) { w.document.open(); w.document.write(htmlText); w.document.close(); return; }
  }
  const blob = new Blob([htmlText], {type: 'text/html;charset=utf-8;'});
  const a = document.createElement('a');
  a.href = URL.createObjectURL(blob);
  const cid = (document.getElementById('m8dCase').value.trim() || '8D_Report').replace(/[^a-zA-Z0-9_-]/g, '_');
  a.download = `${cid}_${active8DMode}.html`;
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
      `"${item.filename}"`, d.decision_level, fr.quality_grade || '', fr.raw_snr ?? '',
      fr.denoised_applied ?? '', fr.water_vapor_interference ?? '', fr.dispersive_distortion ?? '',
      `"${(fr.negative_ghost_peaks_cm1||[]).join(';')}"`, fr.ir_inactive_suspect ?? '',
      fr.max_raw_absorbance ?? '', fr.straight_line_co2_edited ?? '', d.confidence, d.residual.explained_r2,
      d.nonconformity_score, `"${vi}"`, `"${ax.de_novo_family}"`, ax.methacrylate_cure_state,
      ax.estimated_cure_conversion_pct ?? '', ax.surface_wax_bloom, ax.oxidation_alert,
      `"${(mi.far_ir_signatures||[]).join('; ')}"`, `"${(mi.mineral_oh_signatures||[]).join('; ')}"`,
      mi.pp_isotacticity_index ?? '', mi.pet_crystallinity_index ?? '', mi.carbonyl_aging_index ?? '',
      mi.abs_butadiene_retention ?? '', `"${comps}"`, d.residual.disposition, d.bom_status
    ].join(','));
  }
  const blob = new Blob([rows.join('\n')], {type: 'text/csv;charset=utf-8;'});
  const a = document.createElement('a');
  a.href = URL.createObjectURL(blob);
  a.download = 'spectra_axiom_v05_qc_report.csv';
  a.click();
}
async function refreshNativeInfo() {
  try {
    const r = await fetch('/api/v1/native_info');
    const d = await r.json();
    const el = document.getElementById('nativeBackendBadge');
    if (el) {
      el.textContent = d.available
        ? `Backend hoạt động: C11 Native Core (ABI ${d.abi_version}) • Tăng tốc biên dịch sẵn sàng`
        : `Backend hoạt động: NumPy/SciPy Fallback (chưa nạp thư viện động C11)`;
    }
  } catch (e) {}
}
refreshNativeInfo();

async function runFrontierOpticalAndDeNovo() {
  const f = document.getElementById('frontierFile').files[0];
  if (!f) { alert('Vui lòng chọn tệp phổ FTIR (.0/.1/.2/.JDX).'); return; }
  const b64 = await fileToB64(f);
  const crys = document.getElementById('frontierCrystal').value;
  const out = document.getElementById('frontierOptOut');
  out.textContent = 'Đang chạy nghịch đảo Bertie-Eysel Maxwell-Fresnel & De Novo Wilson-GF...';
  const [rOpt, rDn] = await Promise.all([
    fetch('/api/v1/optical_invert', { method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({ filename: f.name, content_b64: b64, crystal: crys }) }).then(r => r.json()),
    fetch('/api/v1/denovo_physics', { method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({ filename: f.name, content_b64: b64 }) }).then(r => r.json()),
  ]);
  out.textContent = JSON.stringify({ optical_constants: rOpt.optical_constants || rOpt, denovo_physics: rDn.denovo_physics || rDn }, null, 2);
}

async function runFrontierMicrotome() {
  const dVal = parseFloat(document.getElementById('microtomeD').value || '0.35');
  const out = document.getElementById('frontierTomoOut');
  out.textContent = 'Đang giải bài toán ngược 2x2 Abeles 3D Virtual Microtome...';
  const r = await fetch('/api/v1/tomography', { method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({ true_thickness_um: dVal }) });
  const d = await r.json();
  out.textContent = JSON.stringify(d, null, 2);
}

async function runFrontierFPA() {
  const out = document.getElementById('frontierTomoOut');
  out.textContent = 'Đang giải ảnh siêu phổ FPA 64x64 (4.096 điểm phổ)...';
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


def _load_b64_spectrum(
    item: dict,
    *,
    modality: str = "auto",
    auto_denoise: bool = True,
    suppress_water_vapor: bool = True,
    micro_mode: bool = False,
) -> tuple[str, Spectrum]:
    fname = Path(str(item.get("filename", "sample.0"))).name
    blob = base64.b64decode(item["content_b64"])
    with tempfile.NamedTemporaryFile(suffix=Path(fname).suffix or ".0", delete=False) as tf:
        tf.write(blob)
        tmp_path = Path(tf.name)
    try:
        spec = load_opus_file(
            tmp_path,
            modality=modality,
            auto_denoise=auto_denoise,
            suppress_water_vapor=suppress_water_vapor,
            micro_mode=micro_mode,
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
) -> ThreadingHTTPServer:
    """Create the local offline Spectra-Axiom v0.9 HTTP server (Green App UI + /api/v1/* Agent REST API)."""
    init_pack = lab_pack
    if init_pack is None and lab_pack_path:
        init_pack = load_lab_pack(lab_pack_path)
    state: dict[str, object] = {
        "basis": initial_basis if initial_basis is not None else build_default_physics_basis(),
        "lab_pack": init_pack,
        "lab_pack_path": Path(lab_pack_path) if lab_pack_path else None,
    }

    def _active_pack(req_pack_path: str | None = None) -> LocalLabPack | None:
        if req_pack_path:
            return load_lab_pack(req_pack_path)
        return state["lab_pack"]  # type: ignore[return-value]

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args) -> None:  # noqa: A002
            return

        def _send_json(self, code: int, obj: object) -> None:
            raw = json.dumps(obj, ensure_ascii=False).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

        def do_GET(self) -> None:  # noqa: N802
            if self.path == "/" or self.path.startswith("/?"):
                body = HTML_PAGE.encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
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
                        "lab_pack": lp.lab_name if lp is not None else None,
                        "custom_archetypes": [a.species_id for a in lp.custom_archetypes] if lp is not None else [],
                        "endpoints": [
                            "GET /api/v1/health",
                            "GET /api/v1/native_info",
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
                cur_basis = state["basis"]  # type: ignore[assignment]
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
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length) if length > 0 else b""
            cur_basis: list[ArchetypeAtom] = state["basis"]  # type: ignore[assignment]

            # ---------------- Stage 6 Versioned Agent REST API (/api/v1/*) ----------------
            if self.path == "/api/v1/analyze":
                try:
                    req = json.loads(raw.decode("utf-8"))
                    modality = str(req.get("modality", "auto"))
                    lp = _active_pack(req.get("lab_pack_path"))
                    enable_pert = bool(req.get("enable_perturbation_audit", True))
                    fp_arg = req.get("file_path")
                    if fp_arg:
                        fp = Path(str(fp_arg))
                        fname = fp.name
                        spec = load_opus_file(fp, modality=modality)
                    elif req.get("content_b64"):
                        fp = None
                        fname, spec = _load_b64_spectrum(req, modality=modality)
                    else:
                        raise ValueError("Provide either 'file_path' or ('filename' + 'content_b64').")
                    l1, dec = analyze_with_lab_pack(
                        spec, lp, basis=cur_basis, enable_perturbation_audit=enable_pert
                    )
                    env = build_agent_envelope(
                        spec,
                        l1,
                        dec,
                        sample_name=fname,
                        file_path=fp,
                        lab_pack_name=lp.lab_name if lp is not None else None,
                    )
                    self._send_json(200, env)
                except Exception as exc:
                    self._send_json(400, {"schema_version": SCHEMA_VERSION, "error": f"{type(exc).__name__}: {exc}"})
                return

            if self.path == "/api/v1/batch":
                try:
                    req = json.loads(raw.decode("utf-8"))
                    folder_path = str(req.get("folder_path", "")).strip()
                    if not folder_path:
                        raise ValueError("Missing 'folder_path'.")
                    lp = _active_pack(req.get("lab_pack_path"))
                    res = batch_analyze_directory(
                        Path(folder_path),
                        output_json=req.get("output_json"),
                        report_8d_dir=req.get("report_8d_dir"),
                        lab_pack=lp,
                        basis=cur_basis,
                        modality=str(req.get("modality", "auto")),
                        recursive=bool(req.get("recursive", True)),
                        enable_perturbation_audit=bool(req.get("enable_perturbation_audit", True)),
                    )
                    self._send_json(200, res)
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
                        Path(folder_path),
                        duplicate_cosine_threshold=float(req.get("duplicate_cosine_threshold", 0.9995)),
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
                    alpha = float(alpha_val) if alpha_val is not None else None
                    if req.get("mixture_path") and req.get("reference_path"):
                        p_a = Path(str(req["mixture_path"]))
                        p_b = Path(str(req["reference_path"]))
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
                except Exception as exc:
                    self._send_json(400, {"schema_version": SCHEMA_VERSION, "error": f"{type(exc).__name__}: {exc}"})
                return

            if self.path == "/api/v1/kk_recover":
                try:
                    req = json.loads(raw.decode("utf-8"))
                    mod = str(req.get("modality", "auto"))
                    lp = _active_pack(req.get("lab_pack_path"))
                    phi_val = req.get("phase_deg", None)
                    manual_phi = float(phi_val) if phi_val is not None else None
                    if req.get("file_path"):
                        fp = Path(str(req["file_path"]))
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
                    specs: list[Spectrum] = []
                    for fp_str in req.get("file_paths") or []:
                        specs.append(load_opus_file(Path(str(fp_str)), modality=str(req.get("modality", "auto"))))
                    for item in req.get("files") or []:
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
                    lp = _active_pack()
                    if lp is None:
                        lp = LocalLabPack(lab_name=str(req.get("lab_name", "Local QC Laboratory")))
                    lp.custom_archetypes = [a for a in lp.custom_archetypes if a.species_id != arch.species_id]
                    lp.custom_archetypes.append(arch)
                    state["lab_pack"] = lp
                    saved_path = req.get("save_to_pack") or (
                        str(state["lab_pack_path"]) if state["lab_pack_path"] else None
                    )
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
                except Exception as exc:
                    self._send_json(400, {"schema_version": SCHEMA_VERSION, "error": f"{type(exc).__name__}: {exc}"})
                return

            if self.path == "/api/v1/optical_invert":
                try:
                    req = json.loads(raw.decode("utf-8"))
                    if req.get("file_path"):
                        fname = Path(str(req["file_path"])).name
                        sp = load_opus_file(Path(str(req["file_path"])), modality="auto")
                    else:
                        fname, sp = _load_b64_spectrum(req, modality="auto")
                    raw_y = sp.raw_absorbance if sp.raw_absorbance is not None else sp.absorbance
                    opt = invert_atr_optical_constants(
                        sp.wavenumbers,
                        raw_y,
                        crystal=str(req.get("crystal", "diamond")),
                        theta_deg=float(req.get("theta_deg", 45.0)),
                        n_inf=float(req.get("n_inf", 1.50)),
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
                except Exception as exc:
                    self._send_json(400, {"schema_version": SCHEMA_VERSION, "error": f"{type(exc).__name__}: {exc}"})
                return

            if self.path == "/api/v1/tomography":
                try:
                    req = json.loads(raw.decode("utf-8")) if raw else {}
                    d_true = float(req.get("true_thickness_um", 0.35))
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
                        fname = Path(str(req["file_path"])).name
                        sp = load_opus_file(Path(str(req["file_path"])), modality=str(req.get("modality", "auto")))
                    else:
                        fname, sp = _load_b64_spectrum(req, modality=str(req.get("modality", "auto")))
                    dn = infer_denovo_structure(sp.wavenumbers, sp.absorbance, top_k=int(req.get("top_k", 4)))
                    self._send_json(
                        200,
                        {
                            "schema_version": SCHEMA_VERSION,
                            "engine_version": ENGINE_VERSION,
                            "sample_name": fname,
                            "denovo_physics": dn.to_dict(),
                        },
                    )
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

            # ---------------- Existing Interactive Green App Routes (/api/*) ----------------
            if self.path == "/api/reset_basis":
                state["basis"] = build_default_physics_basis()
                self._send_json(200, {"ok": True, "count": len(state["basis"])})  # type: ignore[arg-type]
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
                    state["basis"] = atoms
                    self._send_json(200, {"ok": True, "count": len(atoms)})
                except Exception as exc:
                    self._send_json(400, {"error": str(exc)})
                return

            if self.path == "/api/build_basis":
                try:
                    req = json.loads(raw.decode("utf-8"))
                    grid = _standard_grid()
                    atoms: list[ArchetypeAtom] = []
                    audits: list[dict] = []
                    for item in req.get("files", []):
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
                    bom_str = str(req.get("bom", "")).strip()
                    bom_slots = [s.strip() for s in bom_str.split(",") if s.strip()] if bom_str else None
                    tilt = bool(req.get("harrick_tilt", False))
                    micro_mode = bool(req.get("micro_mode", False))
                    auto_denoise = bool(req.get("auto_denoise", True))
                    suppress_wv = bool(req.get("suppress_water_vapor", True))

                    fname, spec = _load_b64_spectrum(
                        req,
                        modality=modality,
                        auto_denoise=auto_denoise,
                        suppress_water_vapor=suppress_wv,
                        micro_mode=micro_mode,
                    )
                    l1, dec = analyze_with_lab_pack(
                        spec,
                        _active_pack(),
                        basis=cur_basis,
                        enable_harrick_tilt=tilt,
                        bom_expected_slots=bom_slots,
                    )
                    self._send_json(
                        200,
                        {
                            "filename": fname,
                            "source_sha256": spec.metadata.get("source_sha256", ""),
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
                    top_k = int(req.get("top_k", 8))
                    _, q_spec = _load_b64_spectrum(req["query"], modality="auto")
                    hits = search_local_folder(q_spec, Path(folder_path), top_k=top_k)
                    self._send_json(200, {"ok": True, "hits": [asdict(h) for h in hits]})
                except Exception as exc:
                    self._send_json(400, {"error": str(exc)})
                return

            if self.path == "/api/audit_folder":
                try:
                    req = json.loads(raw.decode("utf-8"))
                    folder_path = str(req.get("folder_path", "")).strip()
                    if not folder_path:
                        raise ValueError("Missing folder_path.")
                    rep = audit_corpus_directory(Path(folder_path))
                    self._send_json(200, corpus_audit_to_dict(rep))
                except Exception as exc:
                    self._send_json(400, {"error": str(exc)})
                return

            if self.path == "/api/kk_recover":
                try:
                    req = json.loads(raw.decode("utf-8"))
                    phi_val = req.get("phase_deg", None)
                    manual_phi = float(phi_val) if phi_val is not None else None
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
                    n_comp_val = req.get("n_components", None)
                    n_comp = int(n_comp_val) if n_comp_val is not None else None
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
                    meta = Report8DMetadata(
                        case_id=str(md.get("case_id", "8D-FTIR-AUTO")),
                        part_name=str(md.get("part_name", "")),
                        lot_number=str(md.get("lot_number", "")),
                        customer=str(md.get("customer", "")),
                        analyst=str(md.get("analyst", "QC Failure-Analysis Lab")),
                        source_filename=str(md.get("source_filename", "")),
                        source_sha256=str(md.get("source_sha256", "")),
                        notes=str(md.get("notes", "")),
                    )
                    html_bytes = generate_8d_report_html(mode=mode, payload=payload, meta=meta).encode("utf-8")
                    self.send_response(200)
                    self.send_header("Content-Type", "text/html; charset=utf-8")
                    self.send_header("Content-Length", str(len(html_bytes)))
                    self.end_headers()
                    self.wfile.write(html_bytes)
                except Exception as exc:
                    self._send_json(400, {"error": str(exc)})
                return

            self._send_json(404, {"error": "Not found"})

    return ThreadingHTTPServer((host, port), Handler)


def _open_windows_app_window(url: str) -> None:
    """Prefer Edge --app window on Windows 11 so the portable .exe looks like a native desktop app."""
    if sys.platform.startswith("win"):
        edge_candidates = [
            shutil.which("msedge"),
            r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
            r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
        ]
        for exe in edge_candidates:
            if exe and os.path.exists(exe):
                subprocess.Popen([exe, f"--app={url}"])
                return
    webbrowser.open(url)


def launch_gui(
    basis_path: str | Path | None = None,
    port: int = 0,
    lab_pack_path: str | Path | None = None,
) -> None:
    """Start the offline Green App desktop window (with /api/v1/* active) and serve until closed."""
    basis = load_basis_json(basis_path) if basis_path else None
    server = create_server(port=port, initial_basis=basis, lab_pack_path=lab_pack_path)
    actual_port = server.server_address[1]
    url = f"http://127.0.0.1:{actual_port}/"
    print(f"Spectra-Axiom v1.0.0 Maxwell-Wilson-Popper Epistemic & Agent Lab running offline at {url} (REST API: {url}api/v1/health | Ctrl+C to stop)")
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
        f"Spectra-Axiom v1.0.0 Headless Agent REST API listening on http://{host}:{actual_port}/api/v1/health "
        f"(schema={SCHEMA_VERSION} | Ctrl+C to stop)",
        flush=True,
    )
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
