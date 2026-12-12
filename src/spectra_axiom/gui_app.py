"""Offline Windows 11 Portable Green App UI (localhost HTTP server + Edge app-mode desktop window)."""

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

from spectra_axiom.opus_io import Spectrum, load_opus_file
from spectra_axiom.unmix import (
    ArchetypeAtom,
    UNMIX_GRID_MAX,
    UNMIX_GRID_MIN,
    analyze_spectrum_full,
    build_default_physics_basis,
    load_basis_json,
)

HTML_PAGE = r"""<!DOCTYPE html>
<html lang="vi">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<title>Spectra-Axiom — FTIR Green App (Offline)</title>
<style>
  :root {
    --bg: #f6f7fb; --card: #ffffff; --ink: #161b26; --muted: #5a6478;
    --line: #dfe3ec; --accent: #4c3ce6; --ok: #15803d; --warn: #b45309; --alert: #b91c1c;
  }
  * { box-sizing: border-box; font-family: "Segoe UI", system-ui, -apple-system, sans-serif; }
  body { margin: 0; background: var(--bg); color: var(--ink); }
  header { background: var(--card); border-bottom: 1px solid var(--line); padding: 14px 24px; display: flex; align-items: center; justify-content: space-between; }
  header h1 { margin: 0; font-size: 18px; letter-spacing: -0.2px; }
  header span { font-size: 12px; color: var(--muted); }
  main { max-width: 1180px; margin: 20px auto; padding: 0 20px 40px; display: grid; gap: 16px; }
  .panel { background: var(--card); border: 1px solid var(--line); border-radius: 10px; padding: 16px 18px; }
  .controls { display: grid; grid-template-columns: 1.5fr 1fr 1fr auto; gap: 12px; align-items: end; }
  label { display: block; font-size: 12px; font-weight: 600; color: var(--muted); margin-bottom: 4px; }
  input[type=text], select { width: 100%; padding: 8px 10px; border: 1px solid var(--line); border-radius: 6px; font-size: 13px; background: #fff; }
  .dropzone { border: 2px dashed #b9c1d4; border-radius: 10px; padding: 24px; text-align: center; cursor: pointer; background: #fbfcff; transition: 0.15s; }
  .dropzone.drag { border-color: var(--accent); background: #f0eeff; }
  .btn { background: var(--accent); color: #fff; border: 0; border-radius: 6px; padding: 9px 16px; font-weight: 600; cursor: pointer; font-size: 13px; }
  .btn.sec { background: #e8ecf4; color: var(--ink); }
  .grid2 { display: grid; grid-template-columns: 1fr 1fr; gap: 16px; }
  .badge { display: inline-block; padding: 3px 9px; border-radius: 999px; font-size: 12px; font-weight: 600; }
  .b-ok { background: #dcfce7; color: var(--ok); }
  .b-warn { background: #fef3c7; color: var(--warn); }
  .b-alert { background: #fee2e2; color: var(--alert); }
  .b-info { background: #e0e7ff; color: var(--accent); }
  table { width: 100%; border-collapse: collapse; font-size: 13px; margin-top: 8px; }
  th, td { text-align: left; padding: 7px 8px; border-bottom: 1px solid var(--line); }
  th { color: var(--muted); font-weight: 600; font-size: 12px; }
  svg { width: 100%; height: 290px; display: block; background: #fcfdff; border: 1px solid var(--line); border-radius: 8px; }
  .muted { color: var(--muted); font-size: 12px; }
  .row-meta { display: flex; gap: 16px; flex-wrap: wrap; font-size: 12px; color: var(--muted); margin-top: 6px; }
  @media (max-width: 820px) { .controls, .grid2 { grid-template-columns: 1fr; } }
</style>
</head>
<body>
<header>
  <div>
    <h1>Spectra-Axiom <span class="badge b-info">v0.2 Offline Green App</span></h1>
    <span>Phân tích phổ Bruker OPUS (.0) / JCAMP-DX không phụ thuộc thư viện thương mại • 100% cục bộ</span>
  </div>
  <div style="display:flex; gap:8px;">
    <button class="btn sec" onclick="runDemo()">Chạy mẫu Demo</button>
    <button class="btn sec" onclick="exportCSV()" id="btnExport" disabled>Xuất CSV</button>
  </div>
</header>

<main>
  <section class="panel">
    <div id="dropzone" class="dropzone" onclick="document.getElementById('fileInput').click()">
      <strong>Kéo & thả một hoặc nhiều tệp Bruker OPUS (<code>.0</code>, <code>.1</code>, <code>.JDX</code>) vào đây</strong>
      <div class="muted" style="margin-top:4px;">Hoặc nhấn để chọn tệp từ máy QC • Dữ liệu chỉ xử lý nội bộ trên máy này</div>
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
        <button class="btn" onclick="document.getElementById('basisInput').click()">Nạp Basis cục bộ (.json)</button>
        <input type="file" id="basisInput" accept=".json" style="display:none" />
      </div>
    </div>
    <div id="statusBar" class="row-meta">Cơ sở đang dùng: <strong>Cơ sở vật lý chuẩn (17 họ không cần thư viện)</strong></div>
  </section>

  <section class="panel" id="resultPanel" style="display:none;">
    <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:8px;">
      <div>
        <strong id="sampleTitle" style="font-size:16px;">-</strong>
        <div id="sampleMeta" class="row-meta"></div>
      </div>
      <div id="headlineBadges"></div>
    </div>

    <div style="margin-top:14px;">
      <svg id="specSvg" viewBox="0 0 1000 290"></svg>
      <div class="row-meta">
        <span><strong style="color:#1e3a8a;">━</strong> Phổ đã khử nền (arPLS)</span>
        <span><strong style="color:#059669;">┅</strong> Khớp Stage 3 (Unmixed Fit)</span>
        <span><strong style="color:#dc2626;">━</strong> Phần dư dương r_C (Tạp nhiễm mở)</span>
        <span><strong style="color:#94a3b8;">█</strong> Vùng mặt nạ (CO₂ / Diamond ATR)</span>
      </div>
    </div>

    <div class="grid2" style="margin-top:16px;">
      <div>
        <h3 style="margin:0 0 6px; font-size:14px;">Phân cấp Kết luận (Level 2 → Level 3 & Open-Set)</h3>
        <div id="decisionSummary" style="font-size:13px; line-height:1.5;"></div>
        <table id="compTable">
          <thead><tr><th>Thành phần</th><th>Họ vật liệu</th><th>Tỷ trọng</th><th>ΔR²</th><th>Swap</th></tr></thead>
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
      <h3 style="margin:0 0 6px; font-size:14px;">Danh sách Lô đã phân tích (Nhấn để xem phổ)</h3>
      <table id="batchTable">
        <thead><tr><th>Tệp</th><th>Cấp kết luận</th><th>R²</th><th>Thành phần chính</th><th>Phần dư r_C</th><th>BOM hậu kiểm</th></tr></thead>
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

async function uploadBasis(file) {
  if (!file) return;
  const text = await file.text();
  const resp = await fetch('/api/load_basis', {
    method: 'POST', headers: {'Content-Type': 'application/json'}, body: text
  });
  const data = await resp.json();
  if (!resp.ok) { alert(data.error || 'Lỗi nạp basis'); return; }
  document.getElementById('statusBar').innerHTML =
    `Cơ sở đang dùng: <strong>${file.name} (${data.count} mẫu cơ sở cục bộ)</strong>`;
}

async function handleFiles(fileList) {
  const files = Array.from(fileList || []);
  if (!files.length) return;
  const modality = document.getElementById('modalitySelect').value;
  const bom = document.getElementById('bomInput').value;
  const tilt = document.getElementById('tiltSelect').value === 'true';

  for (const f of files) {
    const buf = await f.arrayBuffer();
    const bytes = new Uint8Array(buf);
    let bin = '';
    for (let i = 0; i < bytes.length; i += 8192) {
      bin += String.fromCharCode.apply(null, bytes.subarray(i, i + 8192));
    }
    const resp = await fetch('/api/analyze', {
      method: 'POST',
      headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({ filename: f.name, content_b64: btoa(bin), modality, bom, harrick_tilt: tilt })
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
  if (level === 'LEVEL_3_SPECIFIC' || level === 'BOM_CONSISTENT' || level === 'EXPLAINED') return 'b-ok';
  if (level === 'LEVEL_2_FAMILY' || level === 'PROBABLE_TRUNCATED') return 'b-warn';
  if (level === 'OPEN_SET_ALERT' || level === 'OPEN_SET_CONTAMINANT' || level === 'BOM_UNEXPECTED_MATERIAL') return 'b-alert';
  return 'b-info';
}

function renderBatch() {
  const container = document.getElementById('batchContainer');
  container.style.display = batchResults.length > 1 ? 'block' : 'none';
  const tbody = document.querySelector('#batchTable tbody');
  tbody.innerHTML = '';
  batchResults.forEach((item, idx) => {
    const d = item.decision;
    const comps = d.components.map(c => `${c.material_label} (${Math.round(c.weight_fraction*100)}%)`).join(' + ') || '-';
    const tr = document.createElement('tr');
    tr.style.cursor = 'pointer';
    tr.onclick = () => renderItem(batchResults[idx]);
    tr.innerHTML = `<td><strong>${item.filename}</strong></td>
      <td><span class="badge ${badgeClass(d.decision_level)}">${d.decision_level}</span></td>
      <td>${d.residual.explained_r2.toFixed(3)}</td>
      <td>${comps}</td>
      <td>${d.residual.disposition}</td>
      <td>${d.bom_status}</td>`;
    tbody.appendChild(tr);
  });
}

function renderItem(item) {
  document.getElementById('resultPanel').style.display = 'block';
  const d = item.decision;
  const l1 = item.level1;
  document.getElementById('sampleTitle').textContent = item.filename;
  document.getElementById('sampleMeta').innerHTML =
    `<span>Đầu đo: <strong>${l1.modality}</strong></span>` +
    `<span>Dải số sóng: <strong>${l1.wavenumber_range_cm1[0]}–${l1.wavenumber_range_cm1[1]} cm⁻¹</strong></span>` +
    `<span>Nhiễu σ: <strong>${l1.sigma_noise}</strong></span>` +
    `<span>R² giải thích: <strong>${d.residual.explained_r2.toFixed(3)}</strong></span>` +
    (d.far_ir_cutoff_warning ? `<span class="badge b-warn">Cảnh báo oxit vô cơ dưới 650 cm⁻¹</span>` : '');

  document.getElementById('headlineBadges').innerHTML =
    `<span class="badge ${badgeClass(d.decision_level)}">${d.decision_level} (${Math.round(d.confidence*100)}%)</span> ` +
    `<span class="badge ${badgeClass(d.residual.disposition)}">${d.residual.disposition}</span> ` +
    (d.bom_status !== 'NOT_PROVIDED' ? `<span class="badge ${badgeClass(d.bom_status)}">${d.bom_status}</span>` : '');

  let html = '';
  if (d.level3_material) html += `<div><strong>Cấp 3 (Vật liệu):</strong> ${d.level3_material}</div>`;
  if (d.level2_families.length) html += `<div><strong>Cấp 2 (Họ vật liệu):</strong> ${d.level2_families.join(' + ')}</div>`;
  if (d.abstention_reason) html += `<div class="muted" style="margin-top:4px;"><strong>Lý do dừng/cảnh báo:</strong> ${d.abstention_reason}</div>`;
  html += `<div class="muted" style="margin-top:4px;"><strong>Phần dư r_C:</strong> ${d.residual.notes}` +
    (d.residual.unexplained_peaks_cm1.length ? ` (Đỉnh lạ: ${d.residual.unexplained_peaks_cm1.join(', ')} cm⁻¹)` : '') + `</div>`;
  if (d.bom_notes) html += `<div class="muted" style="margin-top:4px;"><strong>BOM hậu kiểm:</strong> ${d.bom_notes}</div>`;
  document.getElementById('decisionSummary').innerHTML = html;

  const ct = document.querySelector('#compTable tbody');
  ct.innerHTML = d.components.length ? d.components.map(c =>
    `<tr><td>${c.material_label}</td><td>${c.family_label}</td><td>${Math.round(c.weight_fraction*100)}%</td><td>${c.marginal_r2.toFixed(3)}</td><td>${c.swap_margin.toFixed(3)}</td></tr>`
  ).join('') : '<tr><td colspan="5" class="muted">Không có thành phần vượt ngưỡng tin cậy.</td></tr>';

  const lt = document.querySelector('#l1Table tbody');
  const activeL1 = l1.findings.filter(f => f.status !== 'ABSENT');
  lt.innerHTML = activeL1.length ? activeL1.map(f =>
    `<tr><td>${f.label}</td><td><span class="badge ${badgeClass(f.status)}">${f.status}</span></td><td>${Math.round(f.confidence*100)}%</td><td>${f.supporting_peaks_cm1.join(', ') || '-'}</td></tr>`
  ).join('') : '<tr><td colspan="4" class="muted">Không phát hiện nhóm chức hữu cơ trên ngưỡng.</td></tr>';

  drawPlot(item.plot);
}

function drawPlot(plot) {
  const svg = document.getElementById('specSvg');
  const W = 1000, H = 290, padL = 46, padR = 16, padT = 16, padB = 34;
  const wn = plot.wn, y = plot.y, fit = plot.fit, res = plot.resid_pos;
  const xMin = 400, xMax = 4000;
  // Standard FTIR axis: high wavenumber on left (4000 -> 400 cm^-1)
  const mapX = v => padL + (xMax - v) / (xMax - xMin) * (W - padL - padR);
  const yMax = Math.max(0.05, ...y, ...fit);
  const mapY = v => H - padB - (Math.max(0, v) / yMax) * (H - padT - padB);

  const pathOf = arr => arr.map((v, i) => `${i===0?'M':'L'}${mapX(wn[i]).toFixed(1)},${mapY(v).toFixed(1)}`).join(' ');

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

  svg.innerHTML = `
    ${masksSvg}
    ${ticksSvg}
    <line x1="${padL}" y1="${H-padB}" x2="${W-padR}" y2="${H-padB}" stroke="#94a3b8" />
    <path d="${pathOf(y)}" fill="none" stroke="#1e3a8a" stroke-width="1.8" />
    <path d="${pathOf(fit)}" fill="none" stroke="#059669" stroke-width="1.5" stroke-dasharray="5,3" />
    <path d="${pathOf(res)}" fill="none" stroke="#dc2626" stroke-width="1.3" opacity="0.85" />
    <text x="${W/2}" y="${H-1}" font-size="11" text-anchor="middle" fill="#475569">Số sóng (cm⁻¹)</text>
  `;
}

function exportCSV() {
  const header = ['filename','decision_level','confidence','explained_r2','components','residual_disposition','bom_status'];
  const rows = [header.join(',')];
  for (const item of batchResults) {
    const d = item.decision;
    const comps = d.components.map(c => `${c.material_label} ${Math.round(c.weight_fraction*100)}%`).join(' + ');
    rows.push([
      `"${item.filename}"`, d.decision_level, d.confidence, d.residual.explained_r2,
      `"${comps}"`, d.residual.disposition, d.bom_status
    ].join(','));
  }
  const blob = new Blob([rows.join('\n')], {type: 'text/csv;charset=utf-8;'});
  const a = document.createElement('a');
  a.href = URL.createObjectURL(blob);
  a.download = 'spectra_axiom_qc_report.csv';
  a.click();
}
</script>
</body>
</html>
"""


def _build_plot_payload(spec: Spectrum, decision_components, basis: list[ArchetypeAtom]) -> dict:
    """Create downsampled plot curves (<= 450 points) for instant SVG rendering."""
    grid = basis[0].wavenumbers
    obs_lo = max(UNMIX_GRID_MIN, spec.min_wn)
    obs_hi = min(UNMIX_GRID_MAX, spec.max_wn)
    active = (grid >= obs_lo) & (grid <= obs_hi)

    wn = grid[active]
    y = np.interp(wn, spec.wavenumbers, np.maximum(spec.corrected, 0.0), left=0.0, right=0.0)
    y_norm_val = float(np.linalg.norm(y))
    y_norm = y / max(y_norm_val, 1e-8)

    by_id = {a.atom_id: a for a in basis}
    fit_norm = np.zeros_like(y_norm)
    for comp in decision_components:
        atom = by_id.get(comp.atom_id)
        if atom is None:
            continue
        col = atom.profile[active]
        cn = float(np.linalg.norm(col))
        if cn > 1e-8:
            fit_norm += (col / cn) * comp.weight

    resid_pos = np.maximum(y_norm - fit_norm, 0.0)
    # Rescale back to absorbance units
    fit_abs = fit_norm * y_norm_val
    res_abs = resid_pos * y_norm_val

    stride = max(1, wn.size // 420)
    masks: list[list[float]] = []
    for rngs in spec.mask_ranges.values():
        for lo, hi in rngs:
            masks.append([float(lo), float(hi)])

    return {
        "wn": [round(float(v), 1) for v in wn[::stride]],
        "y": [round(float(v), 4) for v in y[::stride]],
        "fit": [round(float(v), 4) for v in fit_abs[::stride]],
        "resid_pos": [round(float(v), 4) for v in res_abs[::stride]],
        "masks": masks,
    }


def create_server(
    host: str = "127.0.0.1",
    port: int = 0,
    initial_basis: list[ArchetypeAtom] | None = None,
) -> ThreadingHTTPServer:
    """Create the local offline Spectra-Axiom HTTP server."""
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
                        "Demo_PP_plus_Silicate_Filler.0",
                        [(2954, 0.55, 45), (2918, 0.48, 28), (2838, 0.25, 20), (1456, 0.20, 22), (1376, 0.22, 14), (1020, 0.60, 80), (672, 0.16, 20)],
                        "micro_mct",
                    ),
                    (
                        "Demo_Silicone_RTV_plus_CaCO3.0",
                        [(2962, 0.08, 24), (1425, 0.35, 110), (1260, 0.22, 14), (1080, 0.36, 40), (1016, 0.42, 50), (875, 0.18, 14), (798, 0.45, 26), (712, 0.08, 12)],
                        "micro_mct",
                    ),
                ]
                out = []
                for name, pks, mod in demos:
                    wn, y = make_synthetic_spectrum(pks, wn_min=650.0, seed=7)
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
            raw = self.rfile.read(length)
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
    print(f"Spectra-Axiom Green App running offline at {url} (Ctrl+C to stop)")
    threading.Timer(0.4, lambda: _open_windows_app_window(url)).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    launch_gui()
