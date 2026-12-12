"""Offline Windows 11 Portable Green App UI v0.4 (Full-Spectrum Forensics, Bilingual Industrial Lab, Basis Purity Auditor)."""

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

from spectra_axiom.axioms import evaluate_spectroscopic_axioms
from spectra_axiom.forensics import audit_basis_candidate, evaluate_measurement_forensics
from spectra_axiom.opus_io import Spectrum, load_opus_file
from spectra_axiom.rules_l1 import evaluate_level1_rules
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
<title>Spectra-Axiom v0.4 — Full-Spectrum Frontier FTIR Lab (Offline Green App)</title>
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
  main { max-width: 1280px; margin: 18px auto; padding: 0 20px 44px; display: grid; gap: 16px; }
  .panel { background: var(--card); border: 1px solid var(--line); border-radius: 10px; padding: 16px 18px; }
  .controls { display: grid; grid-template-columns: 1.5fr 1fr 1fr auto auto; gap: 10px; align-items: end; }
  label { display: block; font-size: 12px; font-weight: 600; color: var(--muted); margin-bottom: 4px; }
  input[type=text], select { width: 100%; padding: 8px 10px; border: 1px solid var(--line); border-radius: 6px; font-size: 13px; background: #fff; }
  .dropzone { border: 2px dashed #b9c1d4; border-radius: 10px; padding: 22px; text-align: center; cursor: pointer; background: #fbfcff; transition: 0.15s; }
  .dropzone.drag { border-color: var(--accent); background: #f0eeff; }
  .btn { background: var(--accent); color: #fff; border: 0; border-radius: 6px; padding: 9px 14px; font-weight: 600; cursor: pointer; font-size: 13px; white-space: nowrap; }
  .btn.sec { background: #e8ecf4; color: var(--ink); }
  .btn.teal { background: var(--lab); color: #fff; }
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
  .audit-box { background: #fffbeb; border: 1px solid #fcd34d; border-radius: 8px; padding: 10px 14px; margin-top: 10px; font-size: 12px; display: none; }
  .vi-headline { color: var(--deep); font-size: 15px; font-weight: 700; margin-top: 4px; }
  table { width: 100%; border-collapse: collapse; font-size: 13px; margin-top: 8px; }
  th, td { text-align: left; padding: 7px 8px; border-bottom: 1px solid var(--line); vertical-align: top; }
  th { color: var(--muted); font-weight: 600; font-size: 12px; }
  svg { width: 100%; height: 300px; display: block; background: #fcfdff; border: 1px solid var(--line); border-radius: 8px; }
  .muted { color: var(--muted); font-size: 12px; }
  .row-meta { display: flex; gap: 12px; flex-wrap: wrap; font-size: 12px; color: var(--muted); margin-top: 6px; align-items: center; }
  ul.compact { margin: 6px 0 0 18px; padding: 0; font-size: 12px; line-height: 1.5; }
  @media (max-width: 900px) { .controls, .grid2, .grid2eq { grid-template-columns: 1fr; } }
</style>
</head>
<body>
<header>
  <div>
    <h1>Spectra-Axiom <span class="badge b-info">v0.4 Full-Spectrum Lab</span> <span class="badge b-lab">100% Offline</span></h1>
    <span>Từ điển công nghiệp song ngữ • Pháp y tệp OPUS (.0) & Kiểm toán tập chuẩn • Toàn phổ 500–3800 cm⁻¹ • Đạo hàm bậc 2 & Vi cấu trúc</span>
  </div>
  <div style="display:flex; gap:8px; flex-wrap:wrap;">
    <button class="btn sec" onclick="runDemo()">Chạy 3 mẫu Demo v0.4</button>
    <button class="btn teal" onclick="document.getElementById('buildBasisInput').click()">Tạo & Kiểm toán Basis QC (.0 → .json)</button>
    <input type="file" id="buildBasisInput" multiple style="display:none" />
    <button class="btn sec" onclick="exportCSV()" id="btnExport" disabled>Xuất CSV</button>
  </div>
</header>

<main>
  <section class="panel">
    <div id="dropzone" class="dropzone" onclick="document.getElementById('fileInput').click()">
      <strong>Kéo & thả một hoặc nhiều tệp Bruker OPUS (<code>.0</code>, <code>.1</code>, <code>.JDX</code>) vào đây</strong>
      <div class="muted" style="margin-top:4px;">Hoặc nhấn để chọn tệp từ máy QC • Mọi tính toán chạy hoàn toàn nội bộ, không gửi dữ liệu ra ngoài</div>
      <input type="file" id="fileInput" multiple style="display:none" />
    </div>
    <div class="controls" style="margin-top:14px;">
      <div>
        <label>BOM kỳ vọng (Hậu kiểm, tùy chọn — cách nhau bởi dấu phẩy)</label>
        <input type="text" id="bomInput" placeholder="vd: polyolefin, silicate_mineral, polycarbonate" />
      </div>
      <div>
        <label>Chế độ đầu đo (Modality)</label>
        <select id="modalitySelect">
          <option value="auto" selected>Tự động nhận diện (Auto)</option>
          <option value="diamond_atr">Diamond ATR (khóa 1900–2235 cm⁻¹)</option>
          <option value="micro_mct">Micro-FTIR MCT / ZnSe</option>
          <option value="transmission">Truyền qua (Transmission)</option>
        </select>
      </div>
      <div>
        <label>Hiệu chỉnh độ sâu ATR (Harrick)</label>
        <select id="tiltSelect">
          <option value="false" selected>Tắt (Mặc định)</option>
          <option value="true">Bật (Phim mỏng / Lớp phủ)</option>
        </select>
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

    <!-- Stage 1.5 Forensics & Full-Spectrum Microstructure -->
    <div class="grid2eq">
      <div class="forensics-box" id="forensicsBox">
        <div style="display:flex; justify-content:space-between; align-items:center; gap:8px;">
          <strong style="font-size:13px;">Pháp y Chất lượng Phép đo (OPUS Forensics)</strong>
          <span id="forensicsBadge"></span>
        </div>
        <div id="forensicsMeta" class="row-meta"></div>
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
        <thead><tr><th>Tệp</th><th>Cấp kết luận</th><th>Chất lượng đo</th><th>R²</th><th>Tên dễ hiểu (Tiếng Việt) / Cấu tử</th><th>Trạng thái quy trình</th></tr></thead>
        <tbody></tbody>
      </table>
    </div>
  </section>
</main>

<script>
let batchResults = [];

const dz = document.getElementById('dropzone');
dz.addEventListener('dragover', e => { e.preventDefault(); dz.classList.add('drag'); });
dz.addEventListener('dragleave', () => dz.classList.remove('drag'));
dz.addEventListener('drop', e => { e.preventDefault(); dz.classList.remove('drag'); handleFiles(e.dataTransfer.files); });
document.getElementById('fileInput').addEventListener('change', e => handleFiles(e.target.files));
document.getElementById('basisInput').addEventListener('change', e => uploadBasis(e.target.files[0]));
document.getElementById('buildBasisInput').addEventListener('change', e => buildLocalBasis(e.target.files));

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

  // Render Basis Purity Audit report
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
  const bom = document.getElementById('bomInput').value;
  const tilt = document.getElementById('tiltSelect').value === 'true';

  for (const f of files) {
    const resp = await fetch('/api/analyze', {
      method: 'POST',
      headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({ filename: f.name, content_b64: await fileToB64(f), modality, bom, harrick_tilt: tilt })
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
  if (['LEVEL_3_SPECIFIC', 'BOM_CONSISTENT', 'EXPLAINED', 'CURED_ACRYLATE', 'PASS', 'CLEAN'].includes(level)) return 'b-ok';
  if (['LEVEL_2_FAMILY', 'PROBABLE_TRUNCATED', 'PARTIALLY_CURED', 'CAUTION', 'WARNING'].includes(level)) return 'b-warn';
  if (['OPEN_SET_ALERT', 'OPEN_SET_CONTAMINANT', 'BOM_UNEXPECTED_MATERIAL', 'UNCURED_MONOMER', 'SATURATED_OR_CORRUPTED', 'REJECT_RECOMMENDED'].includes(level)) return 'b-alert';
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
    const labelVi = d.level3_material_vi || ax.de_novo_family_vi || ax.de_novo_family;
    const tr = document.createElement('tr');
    tr.style.cursor = 'pointer';
    tr.onclick = () => renderItem(batchResults[idx]);
    tr.innerHTML = `<td><strong>${item.filename}</strong></td>
      <td><span class="badge ${badgeClass(d.decision_level)}">${d.decision_level}</span></td>
      <td><span class="badge ${badgeClass(fr.quality_grade || 'PASS')}">${fr.quality_grade || 'PASS'}</span></td>
      <td>${d.residual.explained_r2.toFixed(3)}</td>
      <td><strong>${labelVi}</strong></td>
      <td>${summarizeProcess(ax)}</td>`;
    tbody.appendChild(tr);
  });
}

function renderItem(item) {
  document.getElementById('resultPanel').style.display = 'block';
  const d = item.decision;
  const l1 = item.level1;
  const ax = d.axioms;
  const fr = d.forensics || {};
  const mi = d.microstructure || {};

  document.getElementById('sampleTitle').textContent = item.filename;
  const mainVi = d.level3_material_vi || ax.de_novo_family_vi || '';
  document.getElementById('samplePlainVi').textContent = mainVi ? `Nhận diện dễ hiểu: ${mainVi}` : '';

  document.getElementById('sampleMeta').innerHTML =
    `<span>Đầu đo: <strong>${l1.modality}</strong></span>` +
    `<span>Dải số sóng: <strong>${l1.wavenumber_range_cm1[0]}–${l1.wavenumber_range_cm1[1]} cm⁻¹</strong></span>` +
    `<span>Nhiễu σ: <strong>${l1.sigma_noise}</strong></span>` +
    `<span>R² giải thích: <strong>${d.residual.explained_r2.toFixed(3)}</strong></span>` +
    `<span>Điểm bất thường s: <strong>${d.nonconformity_score.toFixed(3)}</strong></span>` +
    (d.far_ir_cutoff_warning ? `<span class="badge b-warn">Cảnh báo oxit vô cơ dưới 650 cm⁻¹</span>` : '');

  document.getElementById('headlineBadges').innerHTML =
    `<span class="badge ${badgeClass(d.decision_level)}">${d.decision_level} (${Math.round(d.confidence*100)}%)</span> ` +
    `<span class="badge ${badgeClass(d.residual.disposition)}">${d.residual.disposition}</span> ` +
    (d.bom_status !== 'NOT_PROVIDED' ? `<span class="badge ${badgeClass(d.bom_status)}">${d.bom_status}</span>` : '');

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

  // Stage 1.5 Forensics Panel
  document.getElementById('forensicsBadge').innerHTML = `<span class="badge ${badgeClass(fr.quality_grade || 'PASS')}">${fr.quality_grade || 'PASS'}</span>`;
  const hisStr = (fr.his_operations && fr.his_operations.length) ? fr.his_operations.join(', ') : 'Chưa ghi lịch sử HIS';
  document.getElementById('forensicsMeta').innerHTML =
    `<span>Max A: <strong>${fr.max_raw_absorbance ?? '-'}</strong></span>` +
    `<span>Min A: <strong>${fr.min_raw_absorbance ?? '-'}</strong></span>` +
    `<span>RES: <strong>${fr.resolution_cm1 ? fr.resolution_cm1 + ' cm⁻¹' : '—'}</strong></span>` +
    `<span>CO₂ vẽ thẳng: <strong>${fr.straight_line_co2_edited ? 'CÓ' : 'Không'}</strong></span>` +
    `<span>Tán xạ Δbase: <strong>${fr.baseline_tilt_mie ?? 0}</strong></span>` +
    `<span>HIS: <strong>${hisStr}</strong></span>` +
    (fr.decoded_origin ? `<span>Xuất xứ gốc (CP932): <strong>${fr.decoded_origin}</strong></span>` : '');
  const fWarns = fr.warnings || [];
  document.getElementById('forensicsWarnings').innerHTML = fWarns.length
    ? `<ul class="compact" style="color:#92400e;">${fWarns.map(w => `<li>${w}</li>`).join('')}</ul>`
    : `<div class="muted" style="margin-top:6px;">Phổ sạch quang học (không bão hòa A&gt;1.8, không hố âm sâu, không nghiêng tán xạ mạnh).</div>`;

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

  // Decision Summary & Components Table
  let html = '';
  if (d.level3_material_vi) html += `<div><strong>Tên công nghiệp (VN):</strong> <span style="color:#1e3a8a; font-weight:700;">${d.level3_material_vi}</span></div>`;
  if (d.level3_material) html += `<div><strong>Cấp 3 (Kỹ thuật):</strong> ${d.level3_material}</div>`;
  if (d.level2_families.length) html += `<div><strong>Cấp 2 (Họ vật liệu):</strong> ${d.level2_families.join(' + ')}</div>`;
  if (d.abstention_reason) html += `<div class="muted" style="margin-top:4px;"><strong>Lý do dừng/cảnh báo:</strong> ${d.abstention_reason}</div>`;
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
  }).join('') : '<tr><td colspan="5" class="muted">Không có thành phần vượt ngưỡng tin cậy.</td></tr>';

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

function exportCSV() {
  const header = [
    'filename','decision_level','quality_grade','max_absorbance','co2_flatline','confidence',
    'explained_r2','nonconformity_score','plain_label_vi','de_novo_family','cure_state','cure_pct',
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
      `"${item.filename}"`, d.decision_level, fr.quality_grade || '', fr.max_raw_absorbance ?? '',
      fr.straight_line_co2_edited ?? '', d.confidence, d.residual.explained_r2, d.nonconformity_score,
      `"${vi}"`, `"${ax.de_novo_family}"`, ax.methacrylate_cure_state, ax.estimated_cure_conversion_pct ?? '',
      ax.surface_wax_bloom, ax.oxidation_alert, `"${(mi.far_ir_signatures||[]).join('; ')}"`,
      `"${(mi.mineral_oh_signatures||[]).join('; ')}"`, mi.pp_isotacticity_index ?? '',
      mi.pet_crystallinity_index ?? '', mi.carbonyl_aging_index ?? '', mi.abs_butadiene_retention ?? '',
      `"${comps}"`, d.residual.disposition, d.bom_status
    ].join(','));
  }
  const blob = new Blob([rows.join('\n')], {type: 'text/csv;charset=utf-8;'});
  const a = document.createElement('a');
  a.href = URL.createObjectURL(blob);
  a.download = 'spectra_axiom_v04_qc_report.csv';
  a.click();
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


def _build_plot_payload(spec: Spectrum, decision_components, basis: list[ArchetypeAtom]) -> dict:
    """Create downsampled full-range plot curves (including Far-IR <650 & Mineral O-H >3700) + shift-aligned Stage 3 fit."""
    # Full measured spectrum (400-4000 cm^-1)
    wn_full = spec.wavenumbers
    y_full = np.maximum(spec.corrected, 0.0)
    stride_full = max(1, wn_full.size // 440)

    # Stage 3 fit on active basis grid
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
) -> ThreadingHTTPServer:
    """Create the local offline Spectra-Axiom v0.4 HTTP server."""
    state: dict[str, list[ArchetypeAtom]] = {
        "basis": initial_basis if initial_basis is not None else build_default_physics_basis()
    }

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
                for name, pks, mod, wmin in demos:
                    wn, y = make_synthetic_spectrum(pks, wn_min=wmin, seed=7)
                    spec = condition_spectrum(wn, y, modality=mod)
                    l1, dec = analyze_spectrum_full(spec, basis=state["basis"])
                    out.append(
                        {
                            "filename": name,
                            "level1": asdict(l1),
                            "decision": asdict(dec),
                            "plot": _build_plot_payload(spec, dec.components, state["basis"]),
                        }
                    )
                self._send_json(200, out)
                return
            self._send_json(404, {"error": "Not found"})

        def do_POST(self) -> None:  # noqa: N802
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length) if length > 0 else b""
            if self.path == "/api/reset_basis":
                state["basis"] = build_default_physics_basis()
                self._send_json(200, {"ok": True, "count": len(state["basis"])})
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
                        fname = Path(str(item.get("filename", "ref.0"))).name
                        blob = base64.b64decode(item["content_b64"])
                        with tempfile.NamedTemporaryFile(suffix=Path(fname).suffix or ".0", delete=False) as tf:
                            tf.write(blob)
                            tmp_path = Path(tf.name)
                        try:
                            spec = load_opus_file(tmp_path, modality="auto", grid_step_cm1=UNMIX_GRID_STEP)
                        finally:
                            tmp_path.unlink(missing_ok=True)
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
                        "version": "0.4",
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
                    fname = Path(str(req.get("filename", "sample.0"))).name
                    blob = base64.b64decode(req["content_b64"])
                    modality = str(req.get("modality", "auto"))
                    bom_str = str(req.get("bom", "")).strip()
                    bom_slots = [s.strip() for s in bom_str.split(",") if s.strip()] if bom_str else None
                    tilt = bool(req.get("harrick_tilt", False))

                    with tempfile.NamedTemporaryFile(suffix=Path(fname).suffix or ".0", delete=False) as tf:
                        tf.write(blob)
                        tmp_path = Path(tf.name)
                    try:
                        spec = load_opus_file(tmp_path, modality=modality)
                    finally:
                        tmp_path.unlink(missing_ok=True)

                    l1, dec = analyze_spectrum_full(
                        spec,
                        basis=state["basis"],
                        enable_harrick_tilt=tilt,
                        bom_expected_slots=bom_slots,
                    )
                    self._send_json(
                        200,
                        {
                            "filename": fname,
                            "level1": asdict(l1),
                            "decision": asdict(dec),
                            "plot": _build_plot_payload(spec, dec.components, state["basis"]),
                        },
                    )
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


def launch_gui(basis_path: str | Path | None = None, port: int = 0) -> None:
    """Start the offline Green App desktop window and serve until closed."""
    basis = load_basis_json(basis_path) if basis_path else None
    server = create_server(port=port, initial_basis=basis)
    actual_port = server.server_address[1]
    url = f"http://127.0.0.1:{actual_port}/"
    print(f"Spectra-Axiom v0.4 Full-Spectrum Lab running offline at {url} (Ctrl+C to stop)")
    threading.Timer(0.4, lambda: _open_windows_app_window(url)).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    launch_gui()
