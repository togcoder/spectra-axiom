/* Spectra-Axiom v4.2.0 — Industrial FTIR Workbench Application Controller */

let currentLang = 'vi';
let currentTheme = 'light';
let currentLens = 'qc';
let activeViewId = 'viewAnalyze';

let batchResults = [];
let selectedBatchIdx = -1;
let currentSingleItem = null;
let currentSingleFile = null; // { filename, content_b64 } for 1-click Physics handoff

let subState = { fileA: null, fileB: null, lastRes: null, lastPayload: null };
let cmpState = { fileA: null, fileB: null, lastPayload: null };
let fldState = { fileQ: null, lastSearch: null, lastAudit: null, lastFolder: '' };
let trnState = { files: [], activePack: null };
let kkState = { file: null, lastPayload: null };
let mcrState = { files: [], lastPayload: null };
let phyState = { optFile: null, lastOpt: null, lastDn: null, lastTomo: null, lastFpa: null, fpaMode: 'phase' };
let dirBrowserState = { current: '', parent: null };

let active8DMode = 'single';
let alphaDebounce = null;
let phiDebounce = null;

// Interactive Charts
/* Optional Bearer-token-aware API helper for protected local server instances (SPECTRA_AXIOM_API_TOKEN) */
function getApiToken() {
  try {
    if (window.__SPECTRA_AXIOM_API_TOKEN__) return String(window.__SPECTRA_AXIOM_API_TOKEN__);
    if (window.location && window.location.hash && window.location.hash.includes('token=')) {
      const m = window.location.hash.match(/token=([^&]+)/);
      if (m && m[1]) {
        const tok = decodeURIComponent(m[1]);
        sessionStorage.setItem('sa_api_token', tok);
        if (window.history && window.history.replaceState) {
          window.history.replaceState(null, '', window.location.pathname + window.location.search);
        }
        return tok;
      }
    }
    return sessionStorage.getItem('sa_api_token') || '';
  } catch (_) {
    return '';
  }
}

function apiFetch(url, options = {}) {
  const opts = Object.assign({}, options);
  const headers = Object.assign({}, opts.headers || {});
  const tok = getApiToken();
  if (tok && typeof url === 'string' && url.startsWith('/api/')) {
    headers['Authorization'] = `Bearer ${tok}`;
  }
  opts.headers = headers;
  return fetch(url, opts);
}

const charts = {};

function initCharts() {
  charts.analyze = new InteractiveSpectrumChart('analyzeChart', { yLabel: 'Absorbance' });
  charts.sub = new InteractiveSpectrumChart('subChart', { yLabel: 'Absorbance', showZeroLine: true, compact: true });
  charts.cmp = new InteractiveSpectrumChart('cmpChart', { yLabel: 'Normalized / Diff', showZeroLine: true, compact: true });
  charts.kk = new InteractiveSpectrumChart('kkChart', { yLabel: 'Absorbance', showZeroLine: true, compact: true });
  charts.mcr = new InteractiveSpectrumChart('mcrChart', { yLabel: 'Pure Component S', compact: true });
  charts.phyOpt = new InteractiveSpectrumChart('phyOptChart', { yLabel: 'Normalized Optical Response', compact: true });
  charts.phyTomo = new InteractiveSpectrumChart('phyTomoChart', {
    descendingX: false,
    xUnit: 'µm',
    xLabel: 'Depth z (µm) — Surface (0 µm) to Bulk',
    yLabel: 'Overlayer Fraction c(z)',
    presets: [{ id: 'full', label: 'Full Depth', range: null }],
    compact: true,
  });
}

function cssVar(name, fallback) {
  const v = getComputedStyle(document.documentElement).getPropertyValue(name).trim();
  return v || fallback;
}

function toast(msg) {
  const rack = document.getElementById('toastRack');
  if (!rack) return;
  const el = document.createElement('div');
  el.className = 'toast';
  el.textContent = msg;
  rack.appendChild(el);
  setTimeout(() => { el.style.opacity = '0'; setTimeout(() => el.remove(), 220); }, 2400);
}

/* ==================== I18N, THEME & LENS ==================== */
function gt(key, vars) {
  const pack = GUI_I18N[currentLang] || GUI_I18N.vi;
  let s = pack[key] || GUI_I18N.en[key] || GUI_I18N.vi[key] || key;
  if (vars) {
    for (const [k, v] of Object.entries(vars)) s = s.replaceAll(`{${k}}`, String(v));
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

  const basisCard = document.getElementById('basisStatusCard');
  if (basisCard && !basisCard.dataset.custom) basisCard.innerHTML = gt('statusDefault');

  refreshNativeInfo();
  if (batchResults.length) renderBatchQueue();
  if (currentSingleItem) renderItem(currentSingleItem);
  if (subState.lastPayload) renderSubResult(subState.lastPayload);
  if (cmpState.lastPayload) renderCmpResult(cmpState.lastPayload);
  if (fldState.lastSearch) renderFolderSearchResult(fldState.lastSearch);
  if (fldState.lastAudit) renderFolderAuditResult(fldState.lastAudit);
  if (kkState.lastPayload) renderKKResult(kkState.lastPayload);
  if (mcrState.lastPayload) renderMCRResult(mcrState.lastPayload);
}

function setTheme(theme) {
  currentTheme = theme === 'dark' ? 'dark' : 'light';
  document.documentElement.setAttribute('data-theme', currentTheme);
  const sun = document.getElementById('themeIconSun');
  const moon = document.getElementById('themeIconMoon');
  if (sun) sun.style.display = currentTheme === 'dark' ? 'block' : 'none';
  if (moon) moon.style.display = currentTheme === 'dark' ? 'none' : 'block';
  try { if (window.localStorage) localStorage.setItem('sa_gui_theme', currentTheme); } catch (e) {}
  // Re-render plots with refreshed theme tokens
  if (currentSingleItem) drawAnalyzePlot(currentSingleItem);
  if (subState.lastPayload) renderSubPlot(subState.lastPayload);
  if (cmpState.lastPayload) renderCmpPlot(cmpState.lastPayload);
  if (kkState.lastPayload) renderKKPlot(kkState.lastPayload);
  if (mcrState.lastPayload) renderMCRPlot(mcrState.lastPayload);
  if (phyState.lastOpt) renderPhysicsOptPlot(phyState.lastOpt);
  if (phyState.lastTomo) renderPhysicsTomoPlot(phyState.lastTomo);
}

function toggleTheme() {
  setTheme(currentTheme === 'dark' ? 'light' : 'dark');
}

function setLens(lens) {
  currentLens = lens === 'rd' ? 'rd' : 'qc';
  document.body.setAttribute('data-lens', currentLens);
  document.getElementById('lensQcBtn').classList.toggle('active', currentLens === 'qc');
  document.getElementById('lensRdBtn').classList.toggle('active', currentLens === 'rd');
  try { if (window.localStorage) localStorage.setItem('sa_gui_lens', currentLens); } catch (e) {}
  if (currentSingleItem) {
    // In R&D mode default focus on Epistemic F1-F4 if user hasn't picked Repro
    const targetSub = currentLens === 'rd' ? 'dtEpistemicPane' : 'dtCompPane';
    const btn = document.querySelector(`#detailSubtabs .subtab-btn[data-sub="${targetSub}"]`);
    if (btn) switchSubtab('detailSubtabs', targetSub, btn);
  }
}

/* ==================== NAVIGATION ==================== */
function switchView(viewId, navBtn) {
  activeViewId = viewId;
  document.querySelectorAll('.view-pane').forEach(el => el.classList.remove('active'));
  document.querySelectorAll('.nav-item').forEach(el => el.classList.remove('active'));
  const target = document.getElementById(viewId);
  if (target) target.classList.add('active');
  if (navBtn) {
    navBtn.classList.add('active');
  } else {
    const match = document.querySelector(`.nav-item[data-view="${viewId}"]`);
    if (match) match.classList.add('active');
  }
  updateTop8DState();
  // Trigger chart resize on newly visible pane
  requestAnimationFrame(() => {
    Object.values(charts).forEach(ch => { if (ch && ch.series && ch.series.length) ch.render(); });
  });
  if (viewId === 'viewTrainer') refreshLabPackInfo();
}

function switchSubtab(barId, paneId, btn) {
  const bar = document.getElementById(barId);
  if (!bar) return;
  const parent = bar.parentElement;
  bar.querySelectorAll('.subtab-btn').forEach(b => b.classList.remove('active'));
  if (btn) btn.classList.add('active');
  parent.querySelectorAll(':scope > .subtab-pane').forEach(p => p.classList.remove('active'));
  const pane = document.getElementById(paneId);
  if (pane) pane.classList.add('active');
  requestAnimationFrame(() => {
    Object.values(charts).forEach(ch => { if (ch && ch.series && ch.series.length) ch.render(); });
  });
}

function updateTop8DState() {
  const btn = document.getElementById('btn8DTop');
  if (!btn) return;
  const modeMap = {
    viewAnalyze: { mode: 'single', ready: !!currentSingleItem },
    viewSubtract: { mode: 'subtract', ready: !!subState.lastPayload },
    viewCompare: { mode: 'compare', ready: !!cmpState.lastPayload },
    viewKK: { mode: 'kk', ready: !!kkState.lastPayload },
    viewMCR: { mode: 'mcr', ready: !!mcrState.lastPayload },
  };
  const info = modeMap[activeViewId] || { mode: 'single', ready: !!currentSingleItem };
  btn.disabled = !info.ready;
  btn.dataset.mode = info.mode;
}

function openActive8DModal() {
  const mode = document.getElementById('btn8DTop').dataset.mode || 'single';
  open8DModal(mode);
}

/* ==================== FILE HELPERS & DRAG-DROP ==================== */
async function fileToB64(file) {
  const buf = await file.arrayBuffer();
  const bytes = new Uint8Array(buf);
  let bin = '';
  for (let i = 0; i < bytes.length; i += 8192) {
    bin += String.fromCharCode.apply(null, bytes.subarray(i, i + 8192));
  }
  return btoa(bin);
}

function bindDropzone(elId, onFiles) {
  const el = document.getElementById(elId);
  if (!el) return;
  el.addEventListener('dragover', e => { e.preventDefault(); e.stopPropagation(); el.classList.add('drag'); });
  el.addEventListener('dragleave', () => el.classList.remove('drag'));
  el.addEventListener('drop', e => {
    e.preventDefault(); e.stopPropagation();
    el.classList.remove('drag');
    document.getElementById('globalDropOverlay').classList.remove('active');
    if (e.dataTransfer && e.dataTransfer.files && e.dataTransfer.files.length) onFiles(e.dataTransfer.files);
  });
}

function setupGlobalDragAndDrop() {
  let dragDepth = 0;
  const overlay = document.getElementById('globalDropOverlay');
  window.addEventListener('dragenter', e => {
    if (!e.dataTransfer || !Array.from(e.dataTransfer.types || []).includes('Files')) return;
    dragDepth++;
    overlay.classList.add('active');
  });
  window.addEventListener('dragover', e => { e.preventDefault(); });
  window.addEventListener('dragleave', () => {
    dragDepth = Math.max(0, dragDepth - 1);
    if (dragDepth === 0) overlay.classList.remove('active');
  });
  window.addEventListener('drop', e => {
    e.preventDefault();
    dragDepth = 0;
    overlay.classList.remove('active');
    if (e.dataTransfer && e.dataTransfer.files && e.dataTransfer.files.length) {
      switchView('viewAnalyze');
      handleFiles(e.dataTransfer.files);
    }
  });
}

/* ==================== BADGES & DISPLAY HELPERS ==================== */
function badgeClass(level) {
  if (['LEVEL_3_SPECIFIC', 'BOM_CONSISTENT', 'EXPLAINED', 'PASS', 'CLEAN', 'IDENTICAL_MATCH', 'T4_EXACT_SPECIES', 'HIGH'].includes(level)) return 'b-ok';
  if (['LEVEL_2_FAMILY', 'PROBABLE_TRUNCATED', 'NOT_VALIDATED', 'LOT_QC_NOT_VALIDATED', 'INSUFFICIENT_REFERENCE_SPECTRA', 'CAUTION', 'WARNING', 'WARN', 'SIMILAR_FAMILY_DIFFERENT_FORMULA', 'T3_POLYMER_FAMILY', 'T2_CHEMICAL_SUBCLASS', 'MODERATE', 'MEDIUM'].includes(level)) return 'b-warn';
  if (['OPEN_SET_ALERT', 'OPEN_SET_CONTAMINANT', 'BOM_UNEXPECTED_MATERIAL', 'SATURATED_OR_CORRUPTED', 'REJECT_RECOMMENDED', 'LOW_SNR_UNRELIABLE', 'IR_INACTIVE_SUSPECT', 'BATCH_DRIFT_WARNING', 'DIFFERENT_MATERIAL', 'FAIL', 'T0_ABSTAIN_INSUFFICIENT_EVIDENCE', 'ABSTAIN'].includes(level)) return 'b-alert';
  if (['DUAL_CRYSTAL_DEPTH_PROFILE', 'T1_DE_NOVO_STRUCTURAL_SKETCH', 'T3_COMPOSITE_BLEND'].includes(level)) return 'b-lab';
  return 'b-info';
}

function statusDotClass(level) {
  const bc = badgeClass(level);
  if (bc === 'b-ok') return 'ok';
  if (bc === 'b-warn') return 'warn';
  if (bc === 'b-alert') return 'danger';
  if (bc === 'b-lab') return 'lab';
  return 'info';
}

function summarizeProcess(ax) {
  const tags = [];
  const cureValidated = ax.cure_validation_status === 'VALIDATED';
  if (ax.methacrylate_cure_state !== 'NOT_APPLICABLE') {
    tags.push(cureValidated ? `SGA ${ax.estimated_cure_conversion_pct ?? '-'}%` : `SGA ${ax.estimated_cure_conversion_pct ?? '-'}% (Chưa kiểm chứng)`);
  }
  if (ax.surface_wax_bloom) tags.push('WAX+');
  if (ax.oxidation_alert) tags.push('OXIDATION (Chưa kiểm chứng)');
  if (ax.free_isocyanate_alert) tags.push('FREE -NCO (Chưa kiểm chứng)');
  return tags.join(' · ') || ax.hydration_state;
}

function epVerdictDisplay(ep) {
  if (!ep) return '';
  if (currentLang === 'vi') return ep.verdict_label_vi || ep.verdict_label_en || '';
  if (currentLang === 'en') return ep.verdict_label_en || ep.verdict_label_vi || '';
  const famLoc = ep.family_id ? localizeFamily(ep.family_id, ep.verdict_label_en, ep.verdict_label_vi) : '';
  const enLbl = ep.verdict_label_en || ep.verdict_label_vi || '';
  return famLoc ? `${famLoc} — ${enLbl}` : enLbl;
}

/* ==================== VIEW 1: ANALYZE & BATCH QUEUE ==================== */
async function handleFiles(fileList) {
  const files = Array.from(fileList || []);
  if (!files.length) return;
  const modality = document.getElementById('modalitySelect').value;
  const sigMode = document.getElementById('signalModeSelect').value;
  const precisionProfile = document.getElementById('precisionProfileSelect') ? document.getElementById('precisionProfileSelect').value : 'strict_99';
  const bom = document.getElementById('bomInput').value;
  const tilt = document.getElementById('tiltSelect').value === 'true';

  for (const f of files) {
    const b64 = await fileToB64(f);
    const resp = await apiFetch('/api/analyze', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        filename: f.name,
        content_b64: b64,
        modality,
        bom,
        harrick_tilt: tilt,
        precision_profile: precisionProfile,
        micro_mode: sigMode === 'micro',
        auto_denoise: sigMode !== 'raw',
        suppress_water_vapor: sigMode !== 'raw',
        auto_strip_nc_filter: sigMode !== 'raw',
      }),
    });
    const data = await resp.json();
    if (!resp.ok) { alert(`Error ${f.name}: ${data.error}`); continue; }
    data._rawFile = { filename: f.name, content_b64: b64 };
    batchResults.unshift(data);
  }
  if (batchResults.length) {
    document.getElementById('btnExport').disabled = false;
    selectedBatchIdx = 0;
    renderBatchQueue();
    renderItem(batchResults[0]);
  }
}

async function runDemo() {
  const resp = await apiFetch('/api/demo');
  const data = await resp.json();
  batchResults = data.concat(batchResults);
  document.getElementById('btnExport').disabled = false;
  selectedBatchIdx = 0;
  switchView('viewAnalyze');
  renderBatchQueue();
  renderItem(batchResults[0]);
  toast('Loaded 3 synthetic QC spectra');
}

function renderBatchQueue() {
  const list = document.getElementById('queueList');
  const cnt = document.getElementById('queueCount');
  cnt.textContent = String(batchResults.length);
  if (!batchResults.length) {
    list.innerHTML = `<div class="queue-empty" onclick="document.getElementById('fileInput').click()">${escHtml(gt('queueEmpty'))}</div>`;
    return;
  }
  list.innerHTML = '';
  batchResults.forEach((item, idx) => {
    const d = item.decision;
    const ax = d.axioms;
    const ep = d.expert_protocol || null;
    const labelDisp = (ep && epVerdictDisplay(ep)) || (currentLang === 'vi' ? (d.level3_material_vi || ax.de_novo_family_vi) : (d.level3_material || ax.de_novo_family)) || ax.de_novo_family;
    const tierCode = ep ? ep.verdict_tier.split('_')[0] : d.decision_level;
    const dotCls = statusDotClass(ep ? ep.verdict_tier : d.decision_level);

    const btn = document.createElement('button');
    btn.type = 'button';
    btn.className = 'queue-item' + (idx === selectedBatchIdx ? ' selected' : '');
    btn.onclick = () => {
      selectedBatchIdx = idx;
      switchView('viewAnalyze');
      renderBatchQueue();
      renderItem(batchResults[idx]);
    };
    btn.innerHTML = `
      <span class="q-dot ${dotCls}"></span>
      <div style="min-width:0;">
        <div class="q-name" title="${escHtml(item.filename)}">${escHtml(item.filename)}</div>
        <div class="q-meta" title="${escHtml(labelDisp)}">${escHtml(labelDisp)}</div>
        <div class="q-tags">
          <span>${escHtml(tierCode)}</span>
          <span>R² ${d.residual.explained_r2.toFixed(2)}</span>
          ${ep ? `<span>P ${Math.round(ep.calibrated_reliability * 100)}%</span>` : ''}
        </div>
      </div>`;
    list.appendChild(btn);
  });
}

function drawAnalyzePlot(item) {
  if (!charts.analyze || !item || !item.plot) return;
  const plot = item.plot;
  const peaks = [];
  const l1 = item.level1 || { findings: [] };
  for (const f of (l1.findings || [])) {
    if (f.status === 'ABSENT') continue;
    for (const pk of (f.supporting_peaks_cm1 || []).slice(0, 2)) {
      peaks.push({ x: Number(pk), label: `${Math.round(pk)}`, color: cssVar('--teal', '#0f766e') });
    }
  }
  const obsCol = cssVar('--chart-obs', '#1e3a8a');
  const fitCol = cssVar('--chart-fit', '#059669');
  const resCol = cssVar('--chart-res', '#dc2626');
  const wnFit = plot.wn_fit || plot.wn;
  charts.analyze.setData({
    series: [
      { id: 'obs', label: gt('legObs'), x: plot.wn, y: plot.y, color: obsCol, width: 2.0 },
      { id: 'fit', label: gt('legFit'), x: wnFit, y: plot.fit, color: fitCol, width: 1.55, dash: [6, 4] },
      { id: 'res', label: gt('legRes'), x: wnFit, y: plot.resid_pos, color: resCol, width: 1.4, fill: 'rgba(220,38,38,0.08)' },
    ],
    masks: plot.masks || [],
    peaks,
    xRange: [400, 4000],
    xLabel: gt('svgXLabel'),
  });
}

function renderItem(item) {
  currentSingleItem = item;
  currentSingleFile = item._rawFile || null;
  updateTop8DState();

  // Compress dropzone once data is active so spectrum dominates screen
  document.getElementById('dropzone').classList.add('compact-bar');
  const panel = document.getElementById('resultPanel');
  panel.style.display = 'flex';

  const d = item.decision;
  const l1 = item.level1;
  const ax = d.axioms;
  const fr = d.forensics || {};
  const mi = d.microstructure || {};
  const ep = d.expert_protocol || null;

  // Hero status tone
  const hero = document.getElementById('verdictHero');
  const tierForTone = ep ? ep.verdict_tier : d.decision_level;
  const tone = statusDotClass(tierForTone);
  hero.className = `verdict-hero status-${tone === 'info' ? 'ok' : tone}`;

  const mainDisp = (ep && epVerdictDisplay(ep))
    || (currentLang === 'vi' ? (d.level3_material_vi || ax.de_novo_family_vi) : (d.level3_material || ax.de_novo_family))
    || '-';
  document.getElementById('sampleTitle').textContent = item.filename;
  document.getElementById('samplePlainVi').textContent = mainDisp;

  document.getElementById('headlineBadges').innerHTML =
    (ep ? `<span class="badge ${badgeClass(ep.verdict_tier)}">${escHtml(ep.verdict_tier)}</span>` : '') +
    `<span class="badge ${badgeClass(fr.quality_grade || 'PASS')}">QC ${escHtml(fr.quality_grade || 'PASS')}</span>` +
    `<span class="badge ${badgeClass(d.residual.disposition)}">${escHtml(d.residual.disposition)}</span>` +
    (d.bom_status !== 'NOT_PROVIDED' ? `<span class="badge ${badgeClass(d.bom_status)}">${escHtml(d.bom_status)}</span>` : '') +
    (ep && ep.kk_shadow_recovered ? `<span class="badge b-lab">AUTO-KK φ=${(ep.kk_phase_deg||0)>=0?'+':''}${(ep.kk_phase_deg||0).toFixed(1)}°</span>` : '') +
    (ep && ep.plasticized_pvc_cutoff_alert ? `<span class="badge b-alert">MCT 650 CUTOFF</span>` : '') +
    (d.far_ir_cutoff_warning ? `<span class="badge b-warn">&lt;650 cm⁻¹</span>` : '');

  document.getElementById('sampleMeta').innerHTML =
    `<span class="mono">${escHtml(l1.modality)}</span> · ` +
    `<span class="mono">${escHtml(l1.wavenumber_range_cm1[0])}–${escHtml(l1.wavenumber_range_cm1[1])} cm⁻¹</span> · ` +
    `SNR <strong class="mono">${escHtml(fr.raw_snr ?? '—')}</strong> · ` +
    `R² <strong class="mono">${d.residual.explained_r2.toFixed(3)}</strong>`;

  // Actionable Industrial Guidance Banner
  const actEl = document.getElementById('verdictActionStrip');
  const nextStep0 = ep && ep.next_experiments && ep.next_experiments[0];
  let actionText = gt('actionOk');
  let actCls = '';
  if (tone === 'danger') {
    actionText = (nextStep0 ? (currentLang === 'vi' ? nextStep0.action_vi : (nextStep0.action_en || nextStep0.action_vi)) : gt('actionAbstain'));
    actCls = 'danger';
  } else if (tone === 'warn') {
    actionText = (nextStep0 ? (currentLang === 'vi' ? nextStep0.action_vi : (nextStep0.action_en || nextStep0.action_vi)) : gt('actionWarn'));
    actCls = 'warn';
  } else if (ep && ep.composite_hypothesis) {
    const ch = ep.composite_hypothesis;
    const cNames = (ch.components && ch.components.length)
      ? ch.components.map(c => (currentLang === 'vi' ? c.name_vi : c.name_en) || c.species_id).join(' + ')
      : `${ch.primary_name_vi} + ${ch.secondary_name_vi}`;
    actionText = `Composite (${ch.n_components || 2}-phase): ${cNames} (cov ${Math.round(ch.joint_peak_coverage * 100)}%)`;
  }
  actEl.className = `verdict-action-strip ${actCls}`;
  actEl.textContent = actionText;

  // Reliability Ring Meter
  const prob = ep ? ep.calibrated_reliability : d.confidence;
  const pct = Math.max(0, Math.min(100, Math.round(prob * 100)));
  const circ = 175.93;
  const arc = document.getElementById('ringArc');
  arc.setAttribute('stroke-dashoffset', (circ * (1 - pct / 100)).toFixed(1));
  arc.setAttribute('stroke', pct >= 85 ? '#16a34a' : (pct >= 60 ? '#d97706' : '#dc2626'));
  document.getElementById('ringVal').textContent = `${pct}%`;
  document.getElementById('ringCap').textContent = ep ? `OOF (${ep.reliability_band})` : 'Conf.';

  // Right Quick Summary Panel
  const cureValidated = ax.cure_validation_status === 'VALIDATED';
  let alertBadges = '';
  if (ax.methacrylate_cure_state !== 'NOT_APPLICABLE') {
    alertBadges += cureValidated
      ? `<span class="badge ${badgeClass(ax.methacrylate_cure_state)}">SGA ${escHtml(ax.estimated_cure_conversion_pct ?? '-')}%</span> `
      : `<span class="badge b-warn">SGA ${escHtml(ax.estimated_cure_conversion_pct ?? '-')}% · Chưa kiểm chứng</span> `;
  }
  if (ax.surface_wax_bloom) alertBadges += `<span class="badge b-warn">WAX+</span> `;
  if (ax.oxidation_alert) alertBadges += `<span class="badge b-warn">OXIDATION · Chưa kiểm chứng</span> `;
  if (ax.free_isocyanate_alert) alertBadges += `<span class="badge b-warn">FREE -NCO · Chưa kiểm chứng</span> `;
  document.getElementById('processAlerts').innerHTML = alertBadges || `<span class="badge b-ok">OK</span>`;

  const cureWrap = document.getElementById('cureGaugeWrap');
  if (ax.methacrylate_cure_state !== 'NOT_APPLICABLE' && ax.estimated_cure_conversion_pct !== null) {
    const cp = Number(ax.estimated_cure_conversion_pct);
    const col = cureValidated ? (cp >= 85 ? '#16a34a' : (cp >= 45 ? '#d97706' : '#dc2626')) : '#64748b';
    const badgeHtml = cureValidated
      ? `<span class="badge ${badgeClass(ax.methacrylate_cure_state)}">${escHtml(ax.methacrylate_cure_state)}</span>`
      : `<span class="badge b-warn">NOT_VALIDATED · Chưa kiểm chứng</span>`;
    const warnLine = (!cureValidated)
      ? `<div class="k-sub" style="margin-top:4px;">${escHtml(ax.cure_warning || 'Chưa kiểm chứng — trị số chỉ để tham khảo khi so với mẫu chuẩn của chính xưởng, không dùng để kết luận phân loại.')}</div>`
      : '';
    cureWrap.style.display = 'block';
    cureWrap.innerHTML = `<div class="kpi"><div class="k-lbl">${cureValidated ? 'SGA Cure Conversion' : 'SGA Cure Indicator (Chưa kiểm chứng — tham khảo)'}</div>
      <div class="row-flex" style="justify-content:space-between;"><div class="k-val">${cp.toFixed(1)}%</div>${badgeHtml}</div>
      <div class="gauge-track"><div class="gauge-fill" style="width:${Math.min(100, Math.max(0, cp))}%; background:${col};"></div></div>${warnLine}</div>`;
  } else {
    cureWrap.style.display = 'none';
  }

  const glWrap = document.getElementById('goldenLotWrap');
  if (glWrap) {
    if (item.golden_lot) {
      glWrap.style.display = 'block';
      renderGoldenLotCard(item.golden_lot, glWrap);
    } else {
      glWrap.style.display = 'none';
      glWrap.innerHTML = '';
    }
  }

  document.getElementById('quickKpis').innerHTML = `
    <div class="kpi"><div class="k-lbl">Explained R²</div><div class="k-val">${d.residual.explained_r2.toFixed(3)}</div><div class="k-sub">s = ${d.nonconformity_score.toFixed(3)}</div></div>
    <div class="kpi"><div class="k-lbl">Raw SNR</div><div class="k-val">${escHtml(fr.raw_snr ?? '—')}</div><div class="k-sub">Max A: ${escHtml(fr.max_raw_absorbance ?? '—')}</div></div>
    <div class="kpi"><div class="k-lbl">C=O Band</div><div class="k-val">${ax.carbonyl_peak_cm1 ? escHtml(ax.carbonyl_peak_cm1) : '—'}</div><div class="k-sub">${escHtml(ax.carbonyl_class)}</div></div>
    <div class="kpi"><div class="k-lbl">Fragility</div><div class="k-val">${ep ? ep.fragility_score.toFixed(2) : '—'}</div><div class="k-sub">${ep && ep.self_error_detected ? 'Self-Error Caught' : 'Consistent'}</div></div>
  `;

  const gBox = document.getElementById('crystalGuidance');
  if (fr.recommended_crystal) {
    gBox.style.display = 'block';
    gBox.innerHTML = `<strong>Lab Guidance:</strong> ${escHtml(fr.recommended_crystal)}`;
  } else {
    gBox.style.display = 'none';
  }

  // Next Steps + Blind spots quick list
  const bsList = (ep && ep.blind_spots ? ep.blind_spots.slice(0, 2) : []).map(b =>
    `<li><span class="badge b-warn">BLIND</span> <strong class="mono">${escHtml(b.band_cm1)} cm⁻¹</strong> ${escHtml(currentLang === 'vi' ? b.assignment_vi : (b.assignment_en || b.assignment_vi))}</li>`
  );
  const nxList = (ep && ep.next_experiments ? ep.next_experiments.slice(0, 3) : []).map(n =>
    `<li><span class="badge b-lab">P${escHtml(n.priority)}</span> <strong>${escHtml(currentLang === 'vi' ? n.action_vi : (n.action_en || n.action_vi))}</strong></li>`
  );
  document.getElementById('quickNextList').innerHTML = (bsList.concat(nxList)).join('') || `<li class="muted">${escHtml(gt('noNext'))}</li>`;

  // Subtab 1: Components & Level 1
  const epCommitted = !!(ep && ['T4_EXACT_SPECIES', 'T3_COMPOSITE_BLEND', 'T3_POLYMER_FAMILY'].includes(ep.verdict_tier));
  let sumHtml = '';
  if (d.level2_families.length) sumHtml += `<div><strong>Families:</strong> ${escHtml(d.level2_families.join(' + '))}</div>`;
  if (d.abstention_reason) sumHtml += `<div style="color:var(--danger); font-weight:600; margin-top:3px;">${escHtml(d.abstention_reason)}</div>`;
  sumHtml += `<div class="muted" style="margin-top:3px;"><strong>r_C:</strong> ${escHtml((currentLang === 'vi' ? d.residual.disposition_vi : d.residual.disposition) || d.residual.notes)}` +
    (d.residual.unexplained_peaks_cm1.length ? ` (<span class="mono">${escHtml(d.residual.unexplained_peaks_cm1.join(', '))} cm⁻¹</span>)` : '') + `</div>`;
  if (d.bom_notes) sumHtml += `<div class="muted" style="margin-top:3px;"><strong>BOM:</strong> ${escHtml(d.bom_notes)}</div>`;
  document.getElementById('decisionSummary').innerHTML = sumHtml;

  const ct = document.querySelector('#compTable tbody');
  ct.innerHTML = d.components.length ? d.components.map(c => {
    const sh = c.shift_cm1 === 0 ? '0' : (c.shift_cm1 > 0 ? `+${c.shift_cm1}` : `${c.shift_cm1}`);
    const pctW = Math.round(c.weight_fraction * 100);
    const cLbl = currentLang === 'vi' ? (c.plain_label_vi || c.material_label) : c.material_label;
    const cSub = currentLang === 'vi' ? `${c.material_label} · ${c.role_hint_vi || c.family_label}` : c.family_label;
    return `<tr>
      <td><strong>${escHtml(cLbl)}</strong><div class="muted">${escHtml(cSub)}</div></td>
      <td><div class="prop-bar-wrap"><div class="prop-bar"><span style="width:${pctW}%"></span></div><strong class="mono">${pctW}%</strong></div></td>
      <td class="mono">${escHtml(sh)}</td>
      <td class="mono">${c.marginal_r2.toFixed(3)}</td>
      <td class="muted">${escHtml(c.peak_pursuit_reason || 'Global')}</td>
    </tr>`;
  }).join('') : (epCommitted
    ? `<tr><td colspan="5" class="muted">Stage 5 Verified: <strong>${escHtml(epVerdictDisplay(ep))}</strong></td></tr>`
    : '<tr><td colspan="5" class="muted">—</td></tr>');

  const lt = document.querySelector('#l1Table tbody');
  const activeL1 = l1.findings.filter(f => f.status !== 'ABSENT');
  lt.innerHTML = '';
  if (!activeL1.length) {
    lt.innerHTML = '<tr><td colspan="4" class="muted">—</td></tr>';
  } else {
    activeL1.forEach(f => {
      const tr = document.createElement('tr');
      const pks = f.supporting_peaks_cm1 || [];
      if (pks.length) {
        tr.className = 'clickable-row';
        tr.onclick = () => charts.analyze.focusBand(Number(pks[0]), 240, `${f.label} (${Math.round(pks[0])} cm⁻¹)`);
      }
      tr.innerHTML = `<td><strong>${escHtml(f.label)}</strong></td>
        <td><span class="badge ${badgeClass(f.status)}">${escHtml(f.status)}</span></td>
        <td class="mono">${Math.round(f.confidence * 100)}%</td>
        <td class="mono">${escHtml(pks.map(p => Math.round(p)).join(', ') || '-')}</td>`;
      lt.appendChild(tr);
    });
  }

  // Subtab 2: Axioms & Microstructure
  document.getElementById('deNovoFamilyVi').textContent = (currentLang === 'vi' ? ax.de_novo_family_vi : ax.de_novo_family) || ax.de_novo_family;
  document.getElementById('deNovoFamily').textContent = `(${ax.de_novo_family})`;
  document.getElementById('deNovoRoleVi').textContent = (currentLang === 'vi' && ax.de_novo_role_vi) ? ax.de_novo_role_vi : '';
  document.getElementById('deNovoExp').textContent = ax.de_novo_explanation;

  document.getElementById('axiomKpis').innerHTML = `
    <div class="kpi"><div class="k-lbl">Carbonyl (C=O)</div><div class="k-val">${ax.carbonyl_peak_cm1 ? escHtml(ax.carbonyl_peak_cm1) + ' cm⁻¹' : 'None'}</div><div class="k-sub">${escHtml(ax.carbonyl_class)}</div></div>
    <div class="kpi"><div class="k-lbl">Alkyl CH₂/CH₃ &amp; 720</div><div class="k-val">${ax.ch2_ch3_ratio !== null ? escHtml(ax.ch2_ch3_ratio) : '—'} / ${ax.methylene_rock_720.toFixed(2)}</div><div class="k-sub">${ax.cis_unsaturation_3004 ? 'cis-3004 cm⁻¹' : 'Saturated'}</div></div>
    <div class="kpi"><div class="k-lbl">Aromaticity</div><div class="k-val">${ax.aromaticity_index.toFixed(2)}</div><div class="k-sub">${escHtml(ax.hydration_state)}</div></div>
    <div class="kpi"><div class="k-lbl">Physics Gates</div><div class="k-val">${d.gated_out_slots.length}</div><div class="k-sub">${d.gated_out_slots.length ? escHtml(d.gated_out_slots.join(', ')) : 'None'}</div></div>
  `;
  document.getElementById('axiomSignals').innerHTML = ax.diagnostic_signals.length
    ? ax.diagnostic_signals.map(s => `<span class="badge b-info">${escHtml(s)}</span>`).join(' ')
    : '<span class="muted">—</span>';

  const microItems = [...(mi.far_ir_signatures || []), ...(mi.mineral_oh_signatures || []), ...(mi.notes || []), ...(mi.surface_layer_hint ? [mi.surface_layer_hint] : [])];
  document.getElementById('microBadge').innerHTML = fr.far_ir_available
    ? `<span class="badge b-lab">Far-IR &lt; 650 cm⁻¹</span>`
    : `<span class="badge b-info">650–3800 cm⁻¹</span>`;
  document.getElementById('microMeta').innerHTML =
    `<span>ATR hi/lo: <strong class="mono">${escHtml(mi.atr_depth_ratio_hi_lo ?? '—')}</strong></span>` +
    (mi.pp_isotacticity_index != null ? `<span title="Chưa kiểm chứng — chỉ tham khảo">PP Iso (Chưa kiểm chứng): <strong class="mono">${escHtml(mi.pp_isotacticity_index)}</strong></span>` : '') +
    (mi.pet_crystallinity_index != null ? `<span title="Chưa kiểm chứng — chỉ tham khảo">PET Cryst (Chưa kiểm chứng): <strong class="mono">${escHtml(mi.pet_crystallinity_index)}</strong></span>` : '') +
    (mi.carbonyl_aging_index != null ? `<span title="Chưa kiểm chứng — chỉ tham khảo">CI (Chưa kiểm chứng): <strong class="mono">${escHtml(mi.carbonyl_aging_index)}</strong></span>` : '') +
    (mi.abs_butadiene_retention != null ? `<span>ABS Butadiene: <strong class="mono">${escHtml(mi.abs_butadiene_retention)}</strong></span>` : '') +
    (mi.thin_film_thickness_um ? `<span>Film ≈ <strong class="mono">${escHtml(mi.thin_film_thickness_um)} µm</strong></span>` : '');
  const d2Txt = (mi.second_deriv_shoulders_cm1 && mi.second_deriv_shoulders_cm1.length)
    ? `<div class="muted" style="margin-top:6px;"><strong>d²A/dν² shoulders:</strong> <span class="mono">${escHtml(mi.second_deriv_shoulders_cm1.join(', '))} cm⁻¹</span></div>`
    : '';
  document.getElementById('microList').innerHTML = (microItems.length
    ? `<ul class="compact-list">${microItems.map(x => `<li>${escHtml(x)}</li>`).join('')}</ul>`
    : `<div class="muted" style="margin-top:6px;">${escHtml(gt('noMicro'))}</div>`) + d2Txt;

  // Subtab 3: Stage 5 Epistemic F1-F4
  const epPanel = document.getElementById('epistemicPanel');
  if (ep) {
    epPanel.style.display = 'block';
    document.getElementById('epTierBadge').innerHTML = `<span class="badge ${badgeClass(ep.verdict_tier)}">${escHtml(ep.verdict_tier)}</span>`;
    document.getElementById('epRelBadge').innerHTML = `<span class="badge ${badgeClass(ep.reliability_band)}">OOF P=${(ep.calibrated_reliability * 100).toFixed(1)}%</span>`;
    document.getElementById('epSelfErrBadge').innerHTML = ep.self_error_detected
      ? `<span class="badge b-alert">SELF-ERROR INTERCEPTED</span>`
      : `<span class="badge b-ok">CONSISTENT</span>`;
    document.getElementById('epFragBadge').innerHTML = `<span class="badge ${ep.fragility_score >= 0.45 ? 'b-warn' : 'b-info'}">Fragility ${ep.fragility_score.toFixed(2)}</span>`;
    document.getElementById('epVerdictLabel').textContent = epVerdictDisplay(ep);
    const abstainTxt = currentLang === 'vi' ? (ep.abstention_explanation_vi || ep.verdict_tier_vi || '') : (ep.abstention_explanation_en || ep.verdict_tier_en || '');
    const sketchTxt = ep.novel_sketch ? ' ' + (currentLang === 'vi' ? (ep.novel_sketch.sketch_summary_vi || '') : (ep.novel_sketch.sketch_summary_en || '')) : '';
    document.getElementById('epAbstainNote').textContent = abstainTxt + (ep.should_abstain ? sketchTxt : '');

    document.getElementById('epFalsificationGrid').innerHTML = (ep.falsification_checks || []).map(c => {
      const cTitle = currentLang === 'vi' ? c.title_vi : c.title_en;
      const cDetail = currentLang === 'vi' ? c.detail_vi : c.detail_en;
      return `<div class="kpi"><div class="k-lbl">${escHtml(c.check_id)}: ${escHtml(cTitle)}</div>
        <div class="k-val"><span class="badge ${badgeClass(c.status)}">${escHtml(c.status)}</span></div>
        <div class="k-sub">${escHtml(cDetail)}</div></div>`;
    }).join('');

    const elims = (ep.eliminated_competitors || []).slice(0, 6);
    document.getElementById('epElimList').innerHTML = elims.length
      ? elims.map(e => `<li><strong>${escHtml(currentLang === 'vi' ? e.name_vi : (e.name_en || e.name_vi))}:</strong> ${escHtml(currentLang === 'vi' ? ((e.reasons_vi||[])[0]||'') : ((e.reasons_en||[])[0]||(e.reasons_vi||[])[0]||''))}</li>`).join('')
      : `<li class="muted">${escHtml(gt('noElim'))}</li>`;

    const bsFull = (ep.blind_spots || []).map(b =>
      `<li><span class="badge b-warn">BLIND SPOT</span> <strong class="mono">${escHtml(b.band_cm1)} cm⁻¹:</strong> ${escHtml(currentLang === 'vi' ? b.assignment_vi : (b.assignment_en || b.assignment_vi))} — ${escHtml(currentLang === 'vi' ? b.reason_vi : (b.reason_en || b.reason_vi))}</li>`
    );
    const nxFull = (ep.next_experiments || []).map(n =>
      `<li><span class="badge b-lab">STEP ${escHtml(n.priority)}</span> <strong>${escHtml(currentLang === 'vi' ? n.action_vi : (n.action_en || n.action_vi))}</strong> — ${escHtml(currentLang === 'vi' ? n.rationale_vi : (n.rationale_en || n.rationale_vi))}</li>`
    );
    document.getElementById('epNextList').innerHTML = (bsFull.concat(nxFull)).join('') || `<li class="muted">${escHtml(gt('noNext'))}</li>`;
  } else {
    epPanel.style.display = 'none';
  }

  // Subtab 4: Optical Forensics
  document.getElementById('forensicsBadge').innerHTML = `<span class="badge ${badgeClass(fr.quality_grade || 'PASS')}">${escHtml(fr.quality_grade || 'PASS')}</span>`;
  const hisStr = (fr.his_operations && fr.his_operations.length) ? fr.his_operations.join(', ') : 'None';
  document.getElementById('forensicsMeta').innerHTML = `
    <div class="kpi"><div class="k-lbl">Raw SNR</div><div class="k-val">${escHtml(fr.raw_snr ?? '—')}</div></div>
    <div class="kpi"><div class="k-lbl">Abs Range</div><div class="k-val">${escHtml(fr.min_raw_absorbance ?? '—')} .. ${escHtml(fr.max_raw_absorbance ?? '—')}</div></div>
    <div class="kpi"><div class="k-lbl">Resolution</div><div class="k-val">${fr.resolution_cm1 ? escHtml(fr.resolution_cm1) + ' cm⁻¹' : '—'}</div></div>
    <div class="kpi"><div class="k-lbl">Mie Tilt / HIS</div><div class="k-val">${escHtml(fr.baseline_tilt_mie ?? 0)}</div><div class="k-sub">${escHtml(hisStr)}</div></div>
  `;
  const advTags = [];
  if (fr.ir_inactive_suspect) advTags.push('<span class="badge b-alert">IR-INACTIVE / METAL</span>');
  if (fr.low_snr_unreliable) advTags.push('<span class="badge b-alert">SNR &lt; 10</span>');
  if (fr.denoised_applied) advTags.push('<span class="badge b-lab">Savitzky–Golay</span>');
  if (fr.water_vapor_interference) advTags.push(`<span class="badge ${fr.water_vapor_suppressed?'b-lab':'b-warn'}">${fr.water_vapor_suppressed?'H₂O Suppressed':'H₂O Vapor'}</span>`);
  if (fr.dispersive_distortion) advTags.push('<span class="badge b-alert">KK Dispersion</span>');
  if (fr.negative_ghost_peaks_cm1 && fr.negative_ghost_peaks_cm1.length) advTags.push(`<span class="badge b-alert">Ghost (${escHtml(fr.negative_ghost_peaks_cm1.join(', '))})</span>`);
  if (fr.straight_line_co2_edited) advTags.push('<span class="badge b-warn">CO₂ Flatline</span>');
  document.getElementById('adversarialBadges').innerHTML = advTags.join(' ');
  const fWarns = fr.warnings || [];
  document.getElementById('forensicsWarnings').innerHTML = fWarns.length
    ? `<div class="callout warn"><ul class="compact-list">${fWarns.map(w => `<li>${escHtml(w)}</li>`).join('')}</ul></div>`
    : `<div class="callout ok">${escHtml(gt('cleanSpectrum'))}</div>`;

  // Subtab 5: R&D Reproducibility (CLI + JSON)
  const modFlag = document.getElementById('modalitySelect').value;
  const bomVal = document.getElementById('bomInput').value.trim();
  const safeFname = (item.filename || 'sample.0').replace(/["$`\\]/g, '_');
  const cliParts = ['spectra-axiom', `"${safeFname}"`, `--modality ${modFlag}`, `--lang ${currentLang}`, '--agent-json'];
  if (bomVal) cliParts.push(`--bom "${bomVal.replace(/"/g, '')}"`);
  if (document.getElementById('tiltSelect').value === 'true') cliParts.push('--harrick-tilt');
  document.getElementById('reproCliCode').textContent = cliParts.join(' ');
  const cleanJson = { filename: item.filename, source_sha256: item.source_sha256 || '', level1: l1, decision: d };
  document.getElementById('reproJsonCode').textContent = JSON.stringify(cleanJson, null, 2);

  drawAnalyzePlot(item);
}

function sendCurrentToPhysics() {
  if (!currentSingleFile) {
    toast('Upload a real .0/.jdx file to invert optical constants');
    switchView('viewPhysics');
    return;
  }
  phyState.optFile = currentSingleFile;
  document.getElementById('phyOptLabel').textContent = '✓ ' + currentSingleFile.filename;
  document.getElementById('phyOptDrop').classList.add('loaded');
  switchView('viewPhysics');
  runFrontierOpticalAndDeNovo();
}

/* ==================== VIEW 2: SUBTRACTION ==================== */
function onAlphaSlide(val) {
  document.getElementById('alphaValLbl').textContent = `α = ${parseFloat(val).toFixed(2)}`;
  if (!(subState.fileA && subState.fileB)) return;
  clearTimeout(alphaDebounce);
  alphaDebounce = setTimeout(() => runSubtraction(parseFloat(val)), 180);
}

async function runSubtraction(manualAlpha) {
  if (!(subState.fileA && subState.fileB)) return;
  const resp = await apiFetch('/api/subtract', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      sample: subState.fileA,
      reference: subState.fileB,
      modality_a: document.getElementById('subModA').value,
      modality_b: document.getElementById('subModB').value,
      alpha: manualAlpha,
      cross_crystal_harrick: document.getElementById('subHarrick').value === 'true',
    }),
  });
  const data = await resp.json();
  if (!resp.ok) { alert(data.error || 'Subtraction error'); return; }
  subState.lastRes = data.residual_analysis;
  subState.lastPayload = data;
  document.getElementById('btnInspectRes').disabled = false;
  document.getElementById('btn8DSub').disabled = false;
  updateTop8DState();
  if (manualAlpha === null) {
    document.getElementById('alphaSlider').value = Math.min(2.5, data.subtraction.optimal_alpha).toFixed(2);
    document.getElementById('alphaValLbl').textContent = `Auto α = ${data.subtraction.optimal_alpha.toFixed(3)}`;
  }
  renderSubResult(data);
}

function renderSubPlot(data) {
  const sub = data.subtraction;
  charts.sub.setData({
    series: [
      { id: 'a', label: gt('subLegA'), x: sub.wavenumbers, y: sub.sample_curve, color: cssVar('--chart-obs', '#1e3a8a'), width: 1.8 },
      { id: 'b', label: gt('subLegB'), x: sub.wavenumbers, y: sub.scaled_ref_curve, color: cssVar('--muted', '#64748b'), width: 1.4, dash: [5, 3] },
      { id: 'r', label: gt('subLegR'), x: sub.wavenumbers, y: sub.residual_curve, color: cssVar('--chart-res', '#dc2626'), width: 1.9 },
    ],
    peaks: (sub.top_residual_peaks_cm1 || []).slice(0, 6).map(p => ({ x: Number(p.wavenumber_cm1), label: `${Math.round(p.wavenumber_cm1)}`, color: cssVar('--chart-res', '#dc2626') })),
    showZeroLine: true,
    xLabel: gt('svgXLabel'),
  });
}

function renderSubResult(data) {
  const sub = data.subtraction;
  document.getElementById('subResultPanel').style.display = 'flex';
  const subScope = document.getElementById('subScopeBanner');
  if (subScope) {
    subScope.textContent = (currentLang === 'vi' ? sub.scope_notice_vi : sub.scope_notice_en) || sub.scope_notice_vi || '';
  }
  document.getElementById('subSummaryBox').textContent = sub.summary_vi;
  document.getElementById('subKpis').innerHTML = `
    <div class="kpi"><div class="k-lbl">α &amp; Shift δ</div><div class="k-val">${sub.optimal_alpha.toFixed(3)} · ${sub.optimal_shift_cm1 >= 0 ? '+' : ''}${sub.optimal_shift_cm1} cm⁻¹</div><div class="k-sub">${sub.cross_crystal_harrick_applied ? 'Harrick 1/ν' : 'Same modality'}</div></div>
    <div class="kpi"><div class="k-lbl">Removed Var</div><div class="k-val">${sub.removed_variance_pct.toFixed(1)}%</div><div class="k-sub">Max R: ${escHtml(sub.residual_peak_scale)}</div></div>
    <div class="kpi"><div class="k-lbl">Over-Sub Guard</div><div class="k-val"><span class="badge ${sub.over_subtraction_warning ? 'b-alert' : 'b-ok'}">${sub.over_subtraction_warning ? 'WARN' : 'OK'} (${Math.round(sub.over_subtraction_ratio * 100)}%)</span></div></div>
    <div class="kpi"><div class="k-lbl">Residual SNR</div><div class="k-val">${escHtml(sub.residual_snr)}</div></div>
  `;
  const dec = data.residual_analysis.decision;
  const ax = dec.axioms;
  const viName = (currentLang === 'vi' ? dec.level3_material_vi : dec.level3_material) || ax.de_novo_family_vi || ax.de_novo_family;
  const compStr = dec.components.length
    ? dec.components.map(c => `<li><strong>${escHtml((currentLang === 'vi' ? c.plain_label_vi : null) || c.material_label)}</strong> (${Math.round(c.weight_fraction * 100)}%, δ=${escHtml(c.shift_cm1)} cm⁻¹)</li>`).join('')
    : '<li class="muted">—</li>';
  document.getElementById('subResidualDecode').innerHTML = `
    <div style="font-size:15px; font-weight:700;">${escHtml(viName)}</div>
    <div class="row-flex" style="margin-top:5px;"><span class="badge ${badgeClass(dec.decision_level)}">${escHtml(dec.decision_level)}</span> <span class="mono muted">R² = ${dec.residual.explained_r2.toFixed(3)}</span></div>
    <div class="muted" style="margin-top:6px;">${escHtml(ax.de_novo_explanation)}</div>
    <ul class="compact-list">${compStr}</ul>
  `;
  const pt = document.querySelector('#subPeakTable tbody');
  pt.innerHTML = '';
  const pks = sub.top_residual_peaks_cm1 || [];
  if (!pks.length) {
    pt.innerHTML = '<tr><td colspan="3" class="muted">—</td></tr>';
  } else {
    pks.forEach(p => {
      const tr = document.createElement('tr');
      tr.className = 'clickable-row';
      tr.onclick = () => charts.sub.focusBand(Number(p.wavenumber_cm1), 220, `${Math.round(p.wavenumber_cm1)} cm⁻¹`);
      tr.innerHTML = `<td class="mono"><strong>${escHtml(p.wavenumber_cm1)}</strong></td><td class="mono">${escHtml(p.absorbance)}</td><td>${escHtml(p.hint_vi)}</td>`;
      pt.appendChild(tr);
    });
  }
  renderSubPlot(data);
}

function inspectResidualInAnalyze() {
  if (!subState.lastRes) return;
  batchResults.unshift(subState.lastRes);
  selectedBatchIdx = 0;
  document.getElementById('btnExport').disabled = false;
  renderBatchQueue();
  renderItem(subState.lastRes);
  switchView('viewAnalyze');
}

/* ==================== VIEW 3: COMPARE A vs B / Ge vs Di ==================== */
async function runComparison() {
  if (!(cmpState.fileA && cmpState.fileB)) return;
  const resp = await apiFetch('/api/compare', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      sample_a: cmpState.fileA,
      sample_b: cmpState.fileB,
      modality_a: document.getElementById('cmpModA').value,
      modality_b: document.getElementById('cmpModB').value,
    }),
  });
  const c = await resp.json();
  if (!resp.ok) { alert(c.error || 'Compare error'); return; }
  cmpState.lastPayload = c;
  document.getElementById('btn8DCmp').disabled = false;
  updateTop8DState();
  renderCmpResult(c);
}

function renderCmpPlot(c) {
  charts.cmp.setData({
    series: [
      { id: 'a', label: gt('cmpLegA'), x: c.wavenumbers, y: c.curve_a_norm, color: cssVar('--chart-obs', '#1e3a8a'), width: 1.85 },
      { id: 'b', label: gt('cmpLegB'), x: c.wavenumbers, y: c.curve_b_norm, color: cssVar('--chart-aux', '#0f766e'), width: 1.5, dash: [5, 3] },
      { id: 'd', label: gt('cmpLegD'), x: c.wavenumbers, y: c.diff_curve, color: cssVar('--chart-res', '#dc2626'), width: 1.7 },
    ],
    showZeroLine: true,
    xLabel: gt('svgXLabel'),
  });
}

function renderCmpResult(c) {
  document.getElementById('cmpResultPanel').style.display = 'flex';
  const cmpScope = document.getElementById('cmpScopeBanner');
  if (cmpScope) {
    cmpScope.textContent = (currentLang === 'vi' ? c.scope_notice_vi : c.scope_notice_en) || c.scope_notice_vi || '';
  }
  const vBox = document.getElementById('cmpVerdictBox');
  vBox.className = 'callout ' + (c.verdict === 'IDENTICAL_MATCH' ? 'ok' : (c.verdict === 'DUAL_CRYSTAL_DEPTH_PROFILE' ? 'lab' : 'info'));
  const dispLbl = (currentLang === 'vi' ? c.display_label_vi : c.display_label_en) || c.display_label_vi || 'Manual 1-vs-1 Comparison';
  vBox.innerHTML = `<span class="badge b-info">${escHtml(dispLbl)}</span> &nbsp; ${escHtml(c.summary_vi || c.verdict_vi)}`;
  document.getElementById('cmpKpis').innerHTML = `
    <div class="kpi"><div class="k-lbl">Hybrid Score</div><div class="k-val">${(c.hybrid_score * 100).toFixed(1)}%</div><div class="k-sub">δ = ${c.optimal_shift_cm1 >= 0 ? '+' : ''}${escHtml(c.optimal_shift_cm1)} cm⁻¹</div></div>
    <div class="kpi"><div class="k-lbl">Global Cosine</div><div class="k-val">${(c.global_cosine * 100).toFixed(1)}%</div><div class="k-sub">${c.cross_crystal_harrick_applied ? 'Harrick 1/ν' : 'Same modality'}</div></div>
    <div class="kpi"><div class="k-lbl">1st-Deriv Corr</div><div class="k-val">${(c.first_deriv_corr * 100).toFixed(1)}%</div><div class="k-sub">Shape match</div></div>
    <div class="kpi"><div class="k-lbl">Fingerprint</div><div class="k-val">${(c.fingerprint_cosine * 100).toFixed(1)}%</div><div class="k-sub">${escHtml(c.modality_a)} vs ${escHtml(c.modality_b)}</div></div>
  `;
  const dBox = document.getElementById('cmpDriftBox');
  if (c.process_drift_notes && c.process_drift_notes.length) {
    dBox.style.display = 'block';
    dBox.innerHTML = `<strong>Two-Spectrum Difference Notes (Manual 1-vs-1 Only — Not a Lot Verdict):</strong><ul class="compact-list">${c.process_drift_notes.map(n => `<li>${escHtml(n)}</li>`).join('')}</ul>`;
  } else {
    dBox.style.display = 'none';
  }
  const fillCmp = (sel, rows, sign) => {
    const tb = document.querySelector(sel);
    tb.innerHTML = '';
    if (!rows || !rows.length) { tb.innerHTML = '<tr><td colspan="3" class="muted">—</td></tr>'; return; }
    rows.forEach(p => {
      const tr = document.createElement('tr');
      tr.className = 'clickable-row';
      tr.onclick = () => charts.cmp.focusBand(Number(p.wavenumber_cm1), 220, `${Math.round(p.wavenumber_cm1)} cm⁻¹`);
      tr.innerHTML = `<td class="mono"><strong>${escHtml(p.wavenumber_cm1)}</strong></td><td class="mono">${sign}${escHtml(p.delta_norm)}</td><td>${escHtml(p.hint_vi)}</td>`;
      tb.appendChild(tr);
    });
  };
  fillCmp('#cmpTableA tbody', c.excess_in_a, '+');
  fillCmp('#cmpTableB tbody', c.excess_in_b, '-');
  renderCmpPlot(c);
}

/* ==================== VIEW 4: LOCAL VAULT & CROSS-PLATFORM FOLDER PICKER ==================== */
async function pickLocalFolder() {
  // Prefer Tauri v2 Native OS Dialog (Windows Explorer / Linux GTK Portal) when inside desktop app
  if (window.__TAURI__ && window.__TAURI__.core && typeof window.__TAURI__.core.invoke === 'function') {
    try {
      const picked = await window.__TAURI__.core.invoke('pick_folder');
      if (picked) {
        document.getElementById('folderPathInput').value = picked;
        toast('Selected: ' + picked);
      }
      return;
    } catch (e) {
      console.warn('Tauri native pick_folder fallback:', e);
    }
  }
  // Cross-platform server-side directory browser modal (works cleanly on both Linux & Windows browsers)
  document.getElementById('modalDir').classList.add('open');
  const seed = document.getElementById('folderPathInput').value.trim();
  await browseDir(seed || '');
}

function closeDirModal() { document.getElementById('modalDir').classList.remove('open'); }

async function browseDir(pathStr) {
  const resp = await apiFetch('/api/list_dir', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ path: pathStr || '' }),
  });
  const data = await resp.json();
  if (!resp.ok) { toast(data.error || 'Cannot read directory'); return; }
  dirBrowserState.current = data.current;
  dirBrowserState.parent = data.parent;
  document.getElementById('dirCurPath').value = data.current;
  document.getElementById('btnDirUp').disabled = !data.parent;

  const qr = document.getElementById('dirQuickRoots');
  qr.innerHTML = (data.roots || []).map(r =>
    `<button type="button" class="btn sec xs mono" onclick="browseDir(${JSON.stringify(r).replace(/"/g, '&quot;')})">${escHtml(r)}</button>`
  ).join('');

  const list = document.getElementById('dirEntries');
  const dirs = data.directories || [];
  list.innerHTML = dirs.length ? dirs.map(d => `
    <button type="button" class="dir-entry" onclick="browseDir(${JSON.stringify(d.path).replace(/"/g, '&quot;')})">
      <span class="mono">▸ ${escHtml(d.name)}</span>
      <span class="badge ${d.spectra_count > 0 ? 'b-lab' : 'b-neutral'}">${d.spectra_count > 0 ? d.spectra_count + ' spectra' : 'folder'}</span>
    </button>
  `).join('') : `<div class="muted" style="padding:14px;">No subdirectories (${escHtml(data.spectra_here)} spectral files in this folder)</div>`;
}

function browseDirParent() {
  if (dirBrowserState.parent) browseDir(dirBrowserState.parent);
}

function confirmDirModal() {
  if (dirBrowserState.current) document.getElementById('folderPathInput').value = dirBrowserState.current;
  closeDirModal();
}

async function runFolderSearch() {
  if (!fldState.fileQ) return;
  const folderPath = document.getElementById('folderPathInput').value.trim();
  if (!folderPath) { alert('Folder path required.'); return; }
  document.getElementById('folderStatus').textContent = 'Indexing local vault...';
  const t0 = performance.now();
  const resp = await apiFetch('/api/search_folder', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      query: fldState.fileQ,
      folder_path: folderPath,
      top_k: parseInt(document.getElementById('folderTopK').value, 10) || 8,
    }),
  });
  const data = await resp.json();
  if (!resp.ok) { document.getElementById('folderStatus').innerHTML = `<span style="color:var(--danger);">${escHtml(data.error)}</span>`; return; }
  const dt = ((performance.now() - t0) / 1000).toFixed(2);
  fldState.lastSearch = data;
  fldState.lastFolder = folderPath;
  document.getElementById('folderStatus').innerHTML = `<strong class="mono">${escHtml(dt)}s</strong> · <strong>${escHtml(data.hits.length)}</strong> hits in <code>${escHtml(folderPath)}</code>`;
  renderFolderSearchResult(data);
}

function renderFolderSearchResult(data) {
  document.getElementById('folderResultPanel').style.display = 'block';
  const tb = document.querySelector('#folderTable tbody');
  tb.innerHTML = (data.hits || []).map(h => `<tr>
    <td class="mono"><strong>#${escHtml(h.rank)}</strong></td>
    <td><strong>${escHtml(h.filename)}</strong><div class="muted">${escHtml(h.decoded_name)}</div></td>
    <td>${escHtml(h.plain_label_vi)}</td>
    <td><span class="badge ${h.hybrid_score>=0.92?'b-ok':(h.hybrid_score>=0.80?'b-warn':'b-info')}">${(h.hybrid_score*100).toFixed(1)}%</span></td>
    <td class="mono">${(h.global_cosine*100).toFixed(1)}%</td>
    <td class="mono">${(h.first_deriv_corr*100).toFixed(1)}%</td>
    <td class="mono">${(h.fingerprint_cosine*100).toFixed(1)}%</td>
    <td class="mono">${h.optimal_shift_cm1 >= 0 ? '+' : ''}${escHtml(h.optimal_shift_cm1)}</td>
    <td class="muted mono">${escHtml(h.modality)}</td>
  </tr>`).join('') || '<tr><td colspan="9" class="muted">—</td></tr>';
}

function renderGoldenLotCard(glPayload, containerEl) {
  if (!containerEl || !glPayload) return;
  const gl = glPayload.golden_lot || glPayload;
  const dec = (gl.decisions && gl.decisions.length) ? gl.decisions[0] : gl;
  const verdict = String(dec.verdict || 'INSUFFICIENT_REFERENCE_SPECTRA');
  const nRef = dec.n_reference_spectra ?? gl.n_train ?? 0;
  const minRef = dec.min_reference_spectra ?? gl.min_reference_spectra ?? 15;
  const needMore = Number(dec.additional_spectra_needed ?? gl.additional_spectra_needed ?? Math.max(0, minRef - nRef));
  const issued = dec.lot_verdict_issued !== false && verdict !== 'INSUFFICIENT_REFERENCE_SPECTRA';
  const warnTxt = (currentLang === 'vi'
    ? (dec.validation_warning_vi || gl.validation_warning_vi)
    : (dec.validation_warning_en || gl.validation_warning_en || dec.validation_warning_vi || gl.validation_warning_vi))
    || 'Chưa kiểm chứng — kết luận kiểm lô đầu vào chỉ để tham khảo.';
  const sumTxt = (currentLang === 'vi'
    ? (dec.summary_vi || '')
    : (dec.summary_en || dec.summary_vi || ''));

  const statusHtml = !issued
    ? `<span class="badge b-warn">INSUFFICIENT_REFERENCE_SPECTRA</span> <span class="badge b-warn">NOT_VALIDATED · Chưa kiểm chứng</span>`
    : `<span class="badge ${badgeClass(verdict)}">${escHtml(verdict)}</span> <span class="badge b-warn">NOT_VALIDATED · Chưa kiểm chứng</span>`;

  const bodyHtml = !issued
    ? `<div class="callout warn" style="margin-top:8px;"><strong>Chưa đủ phổ chuẩn (${escHtml(nRef)}/${escHtml(minRef)}) — KHÔNG kết luận ĐẠT hay KHÔNG ĐẠT.</strong> Cần đo thêm <strong>${escHtml(needMore)}</strong> phổ chuẩn nữa.</div>`
    : `<div class="kpi-grid" style="margin-top:8px;">
        <div class="kpi"><div class="k-lbl">Ref Spectra</div><div class="k-val">${escHtml(nRef)} / ${escHtml(minRef)}</div><div class="k-sub">NOT_VALIDATED</div></div>
        <div class="kpi"><div class="k-lbl">Hotelling T²</div><div class="k-val">${Number(dec.hotelling_t2 || 0).toFixed(2)}</div><div class="k-sub">limit ${Number(dec.t2_limit || 0).toFixed(2)}</div></div>
        <div class="kpi"><div class="k-lbl">Q Residual</div><div class="k-val">${Number(dec.q_residual || 0).toFixed(4)}</div><div class="k-sub">limit ${Number(dec.q_limit || 0).toFixed(4)}</div></div>
        <div class="kpi"><div class="k-lbl">Max GLRT-Z</div><div class="k-val">${Number(dec.max_glrt_z || 0).toFixed(2)}</div><div class="k-sub">r = ${Number(dec.pearson_r || 0).toFixed(4)}</div></div>
      </div>`;

  containerEl.innerHTML = `
    <div class="card-hdr" style="margin-bottom:6px;">
      <h3 class="card-title">${escHtml(gt('glTitle'))}</h3>
      <div>${statusHtml}</div>
    </div>
    <div class="callout warn" style="font-weight:600;"><strong>[NOT_VALIDATED · Chưa kiểm chứng]</strong> ${escHtml(warnTxt)}</div>
    ${bodyHtml}
    ${sumTxt ? `<div class="muted" style="margin-top:6px;">${escHtml(sumTxt)}</div>` : ''}
  `;
}

async function runFolderGoldenLot() {
  if (!fldState.fileQ) return;
  const folderPath = document.getElementById('folderPathInput').value.trim();
  if (!folderPath) { alert('Folder path required.'); return; }
  document.getElementById('folderStatus').textContent = 'Running Golden-Lot screening (NOT_VALIDATED)...';
  const resp = await apiFetch('/api/v1/golden_lot', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      reference_dir: folderPath,
      test_sample: fldState.fileQ,
      lang: currentLang,
    }),
  });
  const data = await resp.json();
  if (!resp.ok) {
    document.getElementById('folderStatus').textContent = 'Error: ' + (data.error || 'Golden-Lot failed');
    alert(data.error || 'Golden-Lot screening error');
    return;
  }
  const panel = document.getElementById('folderGoldenLotPanel');
  panel.style.display = 'block';
  renderGoldenLotCard(data, panel);
  const gl = data.golden_lot || {};
  document.getElementById('folderStatus').textContent =
    `Golden-Lot [NOT_VALIDATED · Chưa kiểm chứng]: n_ref=${gl.n_train ?? 0}/${gl.min_reference_spectra ?? 15} (need_more=${gl.additional_spectra_needed ?? 0}).`;
}

async function runFolderAudit() {
  const folderPath = document.getElementById('folderPathInput').value.trim();
  if (!folderPath) { alert('Folder path required.'); return; }
  document.getElementById('folderStatus').textContent = 'Running Stage 5.3 hygiene audit...';
  const t0 = performance.now();
  const resp = await apiFetch('/api/audit_folder', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ folder_path: folderPath }),
  });
  const rep = await resp.json();
  if (!resp.ok) { document.getElementById('folderStatus').innerHTML = `<span style="color:var(--danger);">${escHtml(rep.error)}</span>`; return; }
  const dt = ((performance.now() - t0) / 1000).toFixed(2);
  fldState.lastAudit = rep;
  document.getElementById('folderStatus').innerHTML = `<strong class="mono">${escHtml(dt)}s</strong> · <strong>${escHtml(rep.total_scanned)}</strong> files audited.`;
  renderFolderAuditResult(rep);
}

function renderFolderAuditResult(rep) {
  document.getElementById('folderAuditPanel').style.display = 'block';
  document.getElementById('folderAuditSummary').textContent = currentLang === 'vi' ? rep.summary_vi : (rep.summary_en || rep.summary_vi);
  const ic = rep.issue_counts || {};
  document.getElementById('folderAuditKpis').innerHTML = `
    <div class="kpi"><div class="k-lbl">Scanned</div><div class="k-val">${escHtml(rep.total_scanned)}</div><div class="k-sub">${escHtml(rep.clean_count)} clean · ${escHtml(rep.flagged_sample_count)} flagged</div></div>
    <div class="kpi"><div class="k-lbl">Label Conflict</div><div class="k-val">${escHtml(ic.LABEL_CONFLICT || 0)}</div></div>
    <div class="kpi"><div class="k-lbl">OOD / Blend</div><div class="k-val">${escHtml((ic.OOD_IN_PURE_FOLDER || 0) + (ic.COMPOSITE_IN_PURE_FOLDER || 0))}</div></div>
    <div class="kpi"><div class="k-lbl">Dup / MCT / T0</div><div class="k-val">${escHtml((ic.DUPLICATE_SPECTRUM || 0) + (ic.DETECTOR_CUTOFF_RISK || 0) + (ic.QUALITY_REJECT || 0))}</div></div>
  `;
  const tb = document.querySelector('#folderAuditTable tbody');
  tb.innerHTML = (rep.findings || []).map(f => {
    const expTxt = currentLang === 'vi' ? f.explanation_vi : (f.explanation_en || f.explanation_vi);
    const actTxt = currentLang === 'vi' ? f.recommended_action_vi : (f.recommended_action_en || f.recommended_action_vi);
    return `<tr>
      <td><span class="badge ${badgeClass(f.severity)}">${escHtml(f.severity)}</span></td>
      <td><strong class="mono">${escHtml(f.issue_type)}</strong></td>
      <td><strong>${escHtml(f.sample_name)}</strong></td>
      <td>${escHtml(f.folder_label)}<div class="muted">${escHtml(f.expected_family || '—')}</div></td>
      <td><span class="badge ${badgeClass(f.predicted_tier)}">${escHtml(f.predicted_tier)}</span><div class="muted">${escHtml(f.predicted_family || '—')} (${(f.calibrated_reliability*100).toFixed(0)}%)</div></td>
      <td><div>${escHtml(expTxt)}</div><div class="muted" style="margin-top:3px;"><strong>Action:</strong> ${escHtml(actTxt)}</div></td>
    </tr>`;
  }).join('') || '<tr><td colspan="6" class="muted">CLEAN</td></tr>';
}

/* ==================== VIEW 5: 60-SECOND MATERIAL TRAINER & BASIS ==================== */
async function refreshLabPackInfo() {
  try {
    const resp = await apiFetch('/api/v1/lab_pack');
    if (!resp.ok) return;
    const d = await resp.json();
    trnState.activePack = d.lab_pack || null;
    const box = document.getElementById('labPackListBox');
    const custom = (d.lab_pack && d.lab_pack.custom_archetypes) || [];
    box.innerHTML = `<strong>Active Ontology:</strong> <span class="mono">${escHtml(d.total_archetypes)}</span> archetypes` +
      (custom.length
        ? `<ul class="compact-list">${custom.map(a => `<li><strong class="mono">${escHtml(a.species_id)}</strong> (${escHtml(a.family_id)}) — ${escHtml(a.name_vi || a.name_en)}</li>`).join('')}</ul>`
        : `<div class="muted" style="margin-top:4px;">No custom plant archetypes registered yet.</div>`);
  } catch (e) {}
}

async function registerCustomArchetype() {
  const speciesId = document.getElementById('trnSpeciesId').value.trim();
  const familyId = document.getElementById('trnFamilyId').value.trim();
  if (!speciesId || !familyId || !trnState.files.length) {
    alert('Provide species_id, family_id, and at least 1 reference spectrum.');
    return;
  }
  const resp = await apiFetch('/api/v1/custom_archetype', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      species_id: speciesId,
      family_id: familyId,
      name_vi: document.getElementById('trnNameVi').value.trim() || speciesId,
      name_en: document.getElementById('trnNameEn').value.trim() || speciesId,
      files: trnState.files,
    }),
  });
  const d = await resp.json();
  if (!resp.ok) { alert(d.error || 'Registration failed'); return; }
  trnState.activePack = d.lab_pack;
  document.getElementById('trnStatus').textContent = `✓ Registered ${d.species_id} (${d.mandatory_bands} mandatory, ${d.supporting_bands} supporting bands). Total=${d.total_archetypes}`;
  toast(`Registered ${d.species_id} into LocalLabPack`);
  refreshLabPackInfo();
}

function downloadActiveLabPack() {
  if (!trnState.activePack) { toast('Register at least 1 custom material first'); return; }
  const blob = new Blob([JSON.stringify(trnState.activePack, null, 2)], { type: 'application/json;charset=utf-8;' });
  const a = document.createElement('a');
  a.href = URL.createObjectURL(blob);
  a.download = 'local_lab_pack.json';
  a.click();
}

async function uploadBasis(file) {
  if (!file) return;
  const text = await file.text();
  const resp = await apiFetch('/api/load_basis', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: text });
  const data = await resp.json();
  if (!resp.ok) { alert(data.error || 'Error loading basis'); return; }
  const msg = `Basis: <strong>${escHtml(file.name)} (${escHtml(data.count)})</strong>`;
  document.getElementById('statusBar').innerHTML = msg;
  const bc = document.getElementById('basisStatusCard');
  bc.dataset.custom = '1'; bc.innerHTML = msg;
  document.getElementById('basisAuditBox').style.display = 'none';
  toast(`Loaded basis ${file.name}`);
}

async function resetPhysicsBasis() {
  const resp = await apiFetch('/api/reset_basis', { method: 'POST' });
  if (resp.ok) {
    document.getElementById('statusBar').innerHTML = gt('statusDefault');
    const bc = document.getElementById('basisStatusCard');
    delete bc.dataset.custom; bc.innerHTML = gt('statusDefault');
    document.getElementById('basisAuditBox').style.display = 'none';
    toast('Reset to first-principles physics basis');
  }
}

async function buildLocalBasis(fileList) {
  const files = Array.from(fileList || []);
  if (!files.length) return;
  const items = [];
  for (const f of files) items.push({ filename: f.name, content_b64: await fileToB64(f) });
  const resp = await apiFetch('/api/build_basis', {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ files: items }),
  });
  const data = await resp.json();
  if (!resp.ok) { alert(data.error || 'Error building basis'); return; }
  const msg = `QC Basis: <strong>${escHtml(data.count)} (${escHtml(files.length)} files → qc_basis.json)</strong>`;
  document.getElementById('statusBar').innerHTML = msg;
  const bc = document.getElementById('basisStatusCard');
  bc.dataset.custom = '1'; bc.innerHTML = msg;

  const audits = data.purity_audit || [];
  const flagged = audits.filter(a => a.status !== 'CLEAN');
  const box = document.getElementById('basisAuditBox');
  box.style.display = 'block';
  box.className = 'callout ' + (flagged.length ? 'warn' : 'ok');
  box.innerHTML = !flagged.length
    ? `<strong>Basis Purity Audit:</strong> ${escHtml(audits.length)}/${escHtml(audits.length)} CLEAN.`
    : `<strong>Basis Purity Audit (${escHtml(flagged.length)}/${escHtml(audits.length)} flagged):</strong><ul class="compact-list">${flagged.map(a => `<li><strong>${escHtml(a.filename)}</strong> [${escHtml(a.slot_id)}] <span class="badge ${a.status==='REJECT_RECOMMENDED'?'b-alert':'b-warn'}">${escHtml(a.status)}</span>: ${escHtml((a.issues||[]).join(' | '))}</li>`).join('')}</ul>`;

  const blob = new Blob([JSON.stringify(data.basis_json)], { type: 'application/json;charset=utf-8;' });
  const a = document.createElement('a');
  a.href = URL.createObjectURL(blob); a.download = 'qc_basis.json'; a.click();
}

/* ==================== VIEW 6: KRAMERS-KRONIG ==================== */
function onPhiSlide(val) {
  const v = parseFloat(val);
  document.getElementById('kkPhiLbl').textContent = `φ = ${v >= 0 ? '+' : ''}${v.toFixed(1)}°`;
  if (!kkState.file) return;
  clearTimeout(phiDebounce);
  phiDebounce = setTimeout(() => runKK(v), 220);
}

async function runKK(manualPhi) {
  if (!kkState.file) return;
  const resp = await apiFetch('/api/kk_recover', {
    method: 'POST', headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ sample: kkState.file, phase_deg: manualPhi }),
  });
  const data = await resp.json();
  if (!resp.ok) { alert(data.error || 'KK error'); return; }
  kkState.lastPayload = data;
  document.getElementById('btnInspectKK').disabled = false;
  document.getElementById('btn8DKK').disabled = false;
  updateTop8DState();
  if (manualPhi === null) {
    document.getElementById('kkPhiSlider').value = data.kk.optimal_phase_deg;
    document.getElementById('kkPhiLbl').textContent = data.kk.applied
      ? `Auto φ* = ${data.kk.optimal_phase_deg >= 0 ? '+' : ''}${data.kk.optimal_phase_deg}°`
      : '0° (Clean Guard)';
  }
  renderKKResult(data);
}

function renderKKPlot(data) {
  const kk = data.kk;
  charts.kk.setData({
    series: [
      { id: 'before', label: gt('kkLegBefore'), x: kk.wavenumbers, y: kk.before_curve, color: cssVar('--muted', '#64748b'), width: 1.5, dash: [5, 3] },
      { id: 'after', label: gt('kkLegAfter'), x: kk.wavenumbers, y: kk.after_curve, color: cssVar('--chart-obs', '#1e3a8a'), width: 2.0 },
    ],
    showZeroLine: true,
    xLabel: gt('svgXLabel'),
  });
}

function renderKKResult(data) {
  const kk = data.kk;
  document.getElementById('kkResultPanel').style.display = 'flex';
  document.getElementById('kkSummaryBox').textContent = kk.summary_vi;
  document.getElementById('kkKpis').innerHTML = `
    <div class="kpi"><div class="k-lbl">Phase φ*</div><div class="k-val">${kk.applied ? (kk.optimal_phase_deg>=0?'+':'')+escHtml(kk.optimal_phase_deg)+'°' : '0°'}</div><div class="k-sub">${kk.applied ? 'Hilbert rotated' : 'Clean guard'}</div></div>
    <div class="kpi"><div class="k-lbl">Neg-Dip Reduction</div><div class="k-val">${kk.negative_dip_reduction_pct.toFixed(1)}%</div></div>
    <div class="kpi"><div class="k-lbl">Peak Restored</div><div class="k-val">${kk.peak_shift_restored_cm1 >= 0 ? '+' : ''}${escHtml(kk.peak_shift_restored_cm1)} cm⁻¹</div></div>
    <div class="kpi"><div class="k-lbl">Post-KK R²</div><div class="k-val">${data.recovered_analysis.decision.residual.explained_r2.toFixed(3)}</div></div>
  `;
  const dec = data.recovered_analysis.decision;
  const ax = dec.axioms;
  const viName = (currentLang === 'vi' ? dec.level3_material_vi : dec.level3_material) || ax.de_novo_family_vi || ax.de_novo_family;
  document.getElementById('kkDecodeBox').innerHTML = `
    <strong class="muted">Post-KK Identification</strong>
    <div style="font-size:15px; font-weight:700; margin-top:4px;">${escHtml(viName)}</div>
    <div class="muted" style="margin-top:4px;">${escHtml(ax.de_novo_explanation)}</div>
  `;
  renderKKPlot(data);
}

function inspectKKInAnalyze() {
  if (!kkState.lastPayload || !kkState.lastPayload.recovered_analysis) return;
  batchResults.unshift(kkState.lastPayload.recovered_analysis);
  selectedBatchIdx = 0;
  document.getElementById('btnExport').disabled = false;
  renderBatchQueue();
  renderItem(kkState.lastPayload.recovered_analysis);
  switchView('viewAnalyze');
}

/* ==================== VIEW 7: BLIND MCR-ALS ==================== */
async function loadMcrFileList(fileList) {
  const arr = Array.from(fileList || []);
  if (!arr.length) return;
  mcrState.files = [];
  for (const f of arr) mcrState.files.push({ filename: f.name, content_b64: await fileToB64(f) });
  document.getElementById('mcrLabel').textContent = `✓ (${mcrState.files.length}): ` + mcrState.files.slice(0, 3).map(x => x.filename).join(', ') + (mcrState.files.length > 3 ? '...' : '');
  document.getElementById('mcrDrop').classList.add('loaded');
  document.getElementById('btnRunMCR').disabled = mcrState.files.length < 2;
  document.getElementById('mcrStatus').textContent = mcrState.files.length >= 2 ? `✓ ${mcrState.files.length} spot spectra ready.` : gt('mcrStatusInit');
}

async function runMCR() {
  if (mcrState.files.length < 2) return;
  const kSel = document.getElementById('mcrNumComp').value;
  document.getElementById('mcrStatus').textContent = 'Running SVD + SIMPLISMA + MCR-ALS...';
  const resp = await apiFetch('/api/mcr_als', {
    method: 'POST', headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ files: mcrState.files, n_components: kSel === 'auto' ? null : parseInt(kSel, 10) }),
  });
  const m = await resp.json();
  if (!resp.ok) { document.getElementById('mcrStatus').innerHTML = `<span style="color:var(--danger);">${escHtml(m.error)}</span>`; return; }
  mcrState.lastPayload = m;
  document.getElementById('btn8DMCR').disabled = false;
  updateTop8DState();
  document.getElementById('mcrStatus').textContent = `K=${m.n_components}, N=${m.n_spots} (R² = ${m.explained_r2.toFixed(4)})`;
  renderMCRResult(m);
}

function renderMCRPlot(m) {
  const palette = ['#2563eb', '#0d9488', '#dc2626', '#9333ea'];
  charts.mcr.setData({
    series: m.components.map((c, idx) => ({
      id: `c${idx}`, label: `C${c.component_index}: ${c.label_vi}`,
      x: m.wavenumbers, y: c.spectrum_curve, color: palette[idx % palette.length], width: 1.9,
    })),
    xLabel: gt('svgXLabel'),
  });
}

function renderMCRResult(m) {
  document.getElementById('mcrResultPanel').style.display = 'flex';
  const sBox = document.getElementById('mcrSummaryBox');
  sBox.textContent = m.summary_vi;
  sBox.className = 'callout ' + (m.collinearity_warning ? 'danger' : 'ok');
  document.getElementById('mcrKpis').innerHTML = `
    <div class="kpi"><div class="k-lbl">Spots → Pure K</div><div class="k-val">${escHtml(m.n_spots)} → ${escHtml(m.n_components)}</div></div>
    <div class="kpi"><div class="k-lbl">Matrix R²</div><div class="k-val">${m.explained_r2.toFixed(4)}</div><div class="k-sub">LOF = ${m.lack_of_fit_pct.toFixed(2)}%</div></div>
    <div class="kpi"><div class="k-lbl">SVD Ambiguity</div><div class="k-val"><span class="badge ${m.rotational_ambiguity_risk==='LOW'?'b-ok':(m.rotational_ambiguity_risk==='MODERATE'?'b-warn':'b-alert')}">${escHtml(m.rotational_ambiguity_risk)}</span></div></div>
  `;
  const palette = ['#2563eb', '#0d9488', '#dc2626', '#9333ea'];
  document.querySelector('#mcrCompTable tbody').innerHTML = m.components.map((c, idx) => `
    <tr>
      <td><strong class="mono" style="color:${palette[idx % palette.length]};">C${escHtml(c.component_index)}</strong></td>
      <td><strong>${escHtml(c.label_vi)}</strong><div class="muted">${escHtml(c.de_novo_family)} · ${escHtml(c.decision_level)}</div></td>
      <td class="mono">${c.explained_r2.toFixed(3)}</td>
      <td class="mono muted">${escHtml((c.top_peaks_cm1 || []).join(', '))}</td>
    </tr>`).join('');
  document.querySelector('#mcrConcTable tbody').innerHTML = m.spot_labels.map((lbl, sIdx) => {
    const bars = m.components.map((c, idx) => {
      const pct = Number(c.spot_fractions_pct[sIdx]);
      return `<div class="prop-bar-wrap" style="margin-bottom:3px;"><span class="mono" style="width:24px; color:${palette[idx%palette.length]};">C${escHtml(c.component_index)}</span><div class="prop-bar"><span style="width:${pct.toFixed(1)}%; background:${palette[idx%palette.length]};"></span></div><span class="mono" style="width:42px; text-align:right;">${pct.toFixed(1)}%</span></div>`;
    }).join('');
    return `<tr><td><strong>${escHtml(lbl)}</strong></td><td>${bars}</td></tr>`;
  }).join('');
  renderMCRPlot(m);
}

/* ==================== VIEW 8: MAXWELL OPTICAL, 3D ABELES, FPA & DE NOVO ==================== */
async function runFrontierOpticalAndDeNovo() {
  let fileObj = phyState.optFile;
  const fInput = document.getElementById('frontierFile').files[0];
  if (fInput) fileObj = { filename: fInput.name, content_b64: await fileToB64(fInput) };
  if (!fileObj && currentSingleFile) fileObj = currentSingleFile;
  if (!fileObj) { alert('Select an FTIR file (.0/.1/.2/.JDX) first.'); return; }
  phyState.optFile = fileObj;

  const crys = document.getElementById('frontierCrystal').value;
  const nInf = parseFloat(document.getElementById('frontierNInf').value || '1.50');
  const theta = parseFloat(document.getElementById('frontierTheta').value || '45.0');

  const [rOpt, rDn] = await Promise.all([
    apiFetch('/api/v1/optical_invert', {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ filename: fileObj.filename, content_b64: fileObj.content_b64, crystal: crys, n_inf: nInf, theta_deg: theta }),
    }).then(r => r.json()),
    apiFetch('/api/v1/denovo_physics', {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ filename: fileObj.filename, content_b64: fileObj.content_b64 }),
    }).then(r => r.json()),
  ]);
  if (rOpt.error) { alert(rOpt.error); return; }
  phyState.lastOpt = rOpt;
  phyState.lastDn = rDn;
  renderPhysicsOptAndDeNovo(rOpt, rDn);
}

function renderPhysicsOptPlot(rOpt) {
  if (!rOpt || !rOpt.plot || !rOpt.plot.wn) return;
  const p = rOpt.plot;
  const norm = arr => { const m = Math.max(...arr, 1e-6); return arr.map(v => v / m); };
  charts.phyOpt.setData({
    series: [
      { id: 'obs', label: 'Measured ATR A_obs', x: p.wn, y: norm(p.abs_obs), color: cssVar('--muted', '#64748b'), width: 1.5, dash: [5, 3] },
      { id: 'k', label: 'True TO k(ν)', x: p.wn, y: norm(p.k), color: cssVar('--chart-obs', '#1d4ed8'), width: 2.1 },
      { id: 'lo', label: 'LO Phonon Im(-1/ε)', x: p.wn, y: norm(p.loss_fn), color: cssVar('--chart-res', '#dc2626'), width: 1.6 },
      { id: 'n', label: 'Dispersion n(ν) / max', x: p.wn, y: norm(p.n), color: cssVar('--chart-aux', '#0f766e'), width: 1.3, visible: false },
    ],
    xLabel: gt('svgXLabel'),
  });
}

function renderPhysicsOptAndDeNovo(rOpt, rDn) {
  document.getElementById('phyOptResults').style.display = 'flex';
  const oc = rOpt.optical_constants || {};
  document.getElementById('phyOptKpis').innerHTML = `
    <div class="kpi"><div class="k-lbl">ATR → True TO k(ν)</div><div class="k-val">${escHtml(oc.atr_peak_cm1)} → ${escHtml(oc.true_to_peak_cm1)} cm⁻¹</div><div class="k-sub">Shift: ${oc.dispersion_shift_cm1>=0?'+':''}${escHtml(oc.dispersion_shift_cm1)} cm⁻¹</div></div>
    <div class="kpi"><div class="k-lbl">LO Phonon Im(-1/ε)</div><div class="k-val">${escHtml(oc.lo_phonon_peak_cm1)} cm⁻¹</div><div class="k-sub">LO–TO split: ${escHtml(oc.lo_to_splitting_cm1)} cm⁻¹</div></div>
    <div class="kpi"><div class="k-lbl">n Range / k_max</div><div class="k-val">${escHtml(oc.n_min)}..${escHtml(oc.n_max)} / ${escHtml(oc.k_max)}</div><div class="k-sub">${oc.reststrahlen_detected ? '<span class="badge b-warn">Reststrahlen</span>' : 'Normal dispersion'}</div></div>
    <div class="kpi"><div class="k-lbl">Solver &amp; MAE</div><div class="k-val">${escHtml(oc.elapsed_ms)} ms</div><div class="k-sub">${escHtml(oc.backend)} · MAE=${escHtml(oc.recon_mae)}</div></div>
  `;
  renderPhysicsOptPlot(rOpt);

  const dn = (rDn && rDn.denovo_physics) || {};
  const hyps = dn.top_hypotheses || [];
  document.getElementById('phyDeNovoCard').innerHTML = `
    <div class="row-flex" style="justify-content:space-between; margin-bottom:8px;">
      <strong>Wilson–GF De Novo Structure Inference</strong>
      <span class="badge b-warn">${escHtml(dn.epistemic_status || 'DE_NOVO_HYPOTHESIS_UNVERIFIED_IN_ONTOLOGY')}</span>
    </div>
    <div class="kpi-grid" style="margin-bottom:10px;">
      <div class="kpi"><div class="k-lbl">Voigt Fit R²</div><div class="k-val">${dn.voigt_r2 != null ? Number(dn.voigt_r2).toFixed(4) : '—'}</div><div class="k-sub">${escHtml(dn.voigt_backend || '')} · ${escHtml(dn.elapsed_ms || '')} ms</div></div>
      <div class="kpi"><div class="k-lbl">Hooke k(C=O)</div><div class="k-val">${dn.carbonyl_k_nm != null ? escHtml(dn.carbonyl_k_nm) + ' N/m' : '—'}</div></div>
      <div class="kpi"><div class="k-lbl">H-Bond −ΔH</div><div class="k-val">${dn.hbond_enthalpy_kj_mol != null ? Number(dn.hbond_enthalpy_kj_mol).toFixed(1) + ' kJ/mol' : '—'}</div></div>
      <div class="kpi"><div class="k-lbl">Ring Symmetry</div><div class="k-val">${escHtml(dn.aromatic_substitution_symmetry || '—')}</div></div>
    </div>
    <table>
      <thead><tr><th>Rank</th><th>Candidate Class</th><th>SMILES Repeat Unit</th><th>Score</th><th>Cosine / Recall</th></tr></thead>
      <tbody>${hyps.map(h => `
        <tr>
          <td class="mono"><strong>#${escHtml(h.rank)}</strong></td>
          <td><strong>${escHtml(h.chemical_class)}</strong></td>
          <td><code class="mono">${escHtml(h.repeat_unit_smiles)}</code></td>
          <td><div class="prop-bar-wrap"><div class="prop-bar"><span style="width:${Math.round(h.synthesis_score*100)}%"></span></div><strong class="mono">${Number(h.synthesis_score).toFixed(3)}</strong></div></td>
          <td class="mono muted">${Number(h.forward_cosine).toFixed(3)} / ${Math.round(h.peak_recall*100)}%</td>
        </tr>`).join('') || '<tr><td colspan="5" class="muted">No candidates</td></tr>'}
      </tbody>
    </table>
  `;
}

async function runFrontierMicrotome() {
  const dVal = parseFloat(document.getElementById('microtomeD').value || '0.35');
  const r = await apiFetch('/api/v1/tomography', {
    method: 'POST', headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ true_thickness_um: dVal }),
  });
  const d = await r.json();
  if (!r.ok) { alert(d.error || 'Tomography error'); return; }
  phyState.lastTomo = d;
  document.getElementById('phyTomoResults').style.display = 'flex';
  const t = d.tomography || {};
  document.getElementById('phyTomoKpis').innerHTML = `
    <div class="kpi"><div class="k-lbl">Stratigraphy</div><div class="k-val"><span class="badge b-lab">${escHtml(t.stratigraphy_class)}</span></div></div>
    <div class="kpi"><div class="k-lbl">Recovered d_est</div><div class="k-val">${Number(t.overlayer_thickness_um).toFixed(3)} µm</div><div class="k-sub">True: ${Number(d.true_thickness_um).toFixed(3)} µm</div></div>
    <div class="kpi"><div class="k-lbl">Dual-Crystal Fit</div><div class="k-val">Ge ${Number(t.r2_ge).toFixed(4)} / Di ${Number(t.r2_di).toFixed(4)}</div></div>
    <div class="kpi"><div class="k-lbl">Runtime</div><div class="k-val">${Number(t.elapsed_ms).toFixed(2)} ms</div><div class="k-sub">${escHtml(t.backend)}</div></div>
  `;
  document.getElementById('phyTomoNote').textContent = t.physical_interpretation || '';
  renderPhysicsTomoPlot(d);
}

function renderPhysicsTomoPlot(d) {
  const t = d.tomography || {};
  if (!t.z_grid_um || !t.concentration_profile) return;
  charts.phyTomo.setData({
    series: [{
      id: 'c_z', label: `Overlayer c(z) — ${t.overlayer_name || 'Top Layer'}`,
      x: t.z_grid_um, y: t.concentration_profile,
      color: cssVar('--teal', '#0f766e'), width: 2.3, fill: 'rgba(15,118,110,0.16)',
    }],
    peaks: [{ x: Number(t.overlayer_thickness_um), label: `d=${Number(t.overlayer_thickness_um).toFixed(2)}µm`, color: cssVar('--primary', '#1d4ed8') }],
    xRange: [0, Math.max(...t.z_grid_um)],
    xLabel: 'Depth z (µm) — Surface (0 µm) to Substrate',
  });
}

const FPA_PALETTE = { '-1': '#ef4444', '0': '#3b82f6', '1': '#10b981', '2': '#f59e0b', '3': '#8b5cf6', '4': '#06b6d4', '5': '#ec4899' };

async function runFrontierFPA() {
  const r = await apiFetch('/api/v1/hyperspectral_demo', {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ side: 64 }),
  });
  const d = await r.json();
  if (!r.ok) { alert(d.error || 'FPA error'); return; }
  phyState.lastFpa = d;
  document.getElementById('phyFpaResults').style.display = 'block';
  const sm = d.fpa_summary || {};
  document.getElementById('phyFpaKpis').innerHTML = `
    <div class="kpi"><div class="k-lbl">Pixels Solved</div><div class="k-val">${escHtml(sm.n_pixels)}</div><div class="k-sub">${escHtml((sm.grid_shape||[]).join('×'))} FPA</div></div>
    <div class="kpi"><div class="k-lbl">Throughput</div><div class="k-val">${Math.round(sm.throughput_pixels_per_sec || 0).toLocaleString()} px/s</div><div class="k-sub">${Number(sm.elapsed_ms||0).toFixed(2)} ms (${escHtml(sm.backend)})</div></div>
    <div class="kpi"><div class="k-lbl">Mean Fit R²</div><div class="k-val">${Number(sm.mean_r2||0).toFixed(4)}</div></div>
    <div class="kpi"><div class="k-lbl">OOD Hotspots</div><div class="k-val"><span class="badge b-alert">${escHtml(sm.ood_hotspot_count)} px</span></div><div class="k-sub">${((sm.ood_hotspot_fraction||0)*100).toFixed(2)}% area</div></div>
  `;
  const fracs = sm.phase_area_fractions || {};
  const species = sm.species_names || [];
  document.getElementById('fpaLegendList').innerHTML = Object.entries(fracs).map(([name, frac]) => {
    const idx = species.indexOf(name);
    const col = idx >= 0 ? (FPA_PALETTE[String(idx)] || '#64748b') : '#ef4444';
    const pct = (Number(frac) * 100).toFixed(1);
    return `<div style="margin-bottom:8px;">
      <div class="row-flex" style="justify-content:space-between; font-size:12.2px;">
        <span><span style="color:${col};">■</span> <strong>${escHtml(name)}</strong></span>
        <span class="mono">${pct}%</span>
      </div>
      <div class="prop-bar" style="margin-top:3px;"><span style="width:${pct}%; background:${col};"></span></div>
    </div>`;
  }).join('');
  drawFpaCanvas();
}

function setFpaViewMode(mode, btn) {
  phyState.fpaMode = mode;
  document.querySelectorAll('#fpaModeSwitch .lens-btn').forEach(b => b.classList.remove('active'));
  if (btn) btn.classList.add('active');
  drawFpaCanvas();
}

function drawFpaCanvas() {
  const d = phyState.lastFpa;
  if (!d || !d.dominant_grid) return;
  const cv = document.getElementById('fpaCanvas');
  const ctx = cv.getContext('2d');
  const grid = d.dominant_grid;
  const h = grid.length, w = grid[0].length;
  const sx = cv.width / w, sy = cv.height / h;
  const r2Grid = d.r2_grid;
  const anGrid = d.anomaly_grid;

  for (let y = 0; y < h; y++) {
    for (let x = 0; x < w; x++) {
      let col = '#64748b';
      if (phyState.fpaMode === 'r2' && r2Grid) {
        const v = Math.max(0, Math.min(1, r2Grid[y][x]));
        const r = Math.round(239 * (1 - v) + 16 * v);
        const g = Math.round(68 * (1 - v) + 185 * v);
        const b = Math.round(68 * (1 - v) + 129 * v);
        col = `rgb(${r},${g},${b})`;
      } else if (phyState.fpaMode === 'anomaly' && anGrid) {
        const a = Math.max(0, Math.min(1, anGrid[y][x]));
        col = `rgb(${Math.round(15 + 230 * a)}, ${Math.round(23 + 30 * (1 - a))}, ${Math.round(42 * (1 - a))})`;
      } else {
        col = FPA_PALETTE[String(grid[y][x])] || '#64748b';
      }
      ctx.fillStyle = col;
      ctx.fillRect(x * sx, y * sy, Math.ceil(sx), Math.ceil(sy));
    }
  }
}

function bindFpaHover() {
  const cv = document.getElementById('fpaCanvas');
  if (!cv) return;
  cv.addEventListener('mousemove', e => {
    const d = phyState.lastFpa;
    if (!d || !d.dominant_grid) return;
    const rect = cv.getBoundingClientRect();
    const h = d.dominant_grid.length, w = d.dominant_grid[0].length;
    const x = Math.min(w - 1, Math.max(0, Math.floor(((e.clientX - rect.left) / rect.width) * w)));
    const y = Math.min(h - 1, Math.max(0, Math.floor(((e.clientY - rect.top) / rect.height) * h)));
    const dom = d.dominant_grid[y][x];
    const sp = (d.fpa_summary && d.fpa_summary.species_names) || [];
    const phName = dom >= 0 && sp[dom] ? sp[dom] : 'OOD_ANOMALY';
    const r2 = d.r2_grid ? d.r2_grid[y][x].toFixed(3) : '—';
    const fr = d.fraction_grid ? (d.fraction_grid[y][x] * 100).toFixed(1) + '%' : '—';
    const an = d.anomaly_grid ? d.anomaly_grid[y][x].toFixed(3) : '—';
    document.getElementById('fpaPixelHud').innerHTML = `Pixel (${x}, ${y}) · <strong>${escHtml(phName)}</strong><br/>Frac=${fr} · R²=${r2} · Anomaly=${an}`;
  });
}

/* ==================== 8D REPORT MODAL & CSV EXPORT ==================== */
function open8DModal(mode) {
  active8DMode = mode;
  document.getElementById('modal8dSubtitle').textContent = `${gt('m8dTitle')} [${mode.toUpperCase()}]`;
  if (mode === 'single' && currentSingleItem && !document.getElementById('m8dPart').value) {
    document.getElementById('m8dPart').value = currentSingleItem.filename || '';
  }
  document.getElementById('modal8d').classList.add('open');
}

function close8DModal() { document.getElementById('modal8d').classList.remove('open'); }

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
    || (active8DMode === 'mcr' && mcrState.files[0]?.filename) || '';
  const resp = await apiFetch('/api/report_8d', {
    method: 'POST', headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      mode: active8DMode, lang: currentLang, payload,
      meta: {
        case_id: document.getElementById('m8dCase').value.trim() || '8D-FTIR-AUTO',
        part_name: document.getElementById('m8dPart').value.trim() || sourceFilename,
        lot_number: document.getElementById('m8dLot').value.trim(),
        customer: document.getElementById('m8dCust').value.trim(),
        analyst: document.getElementById('m8dAnalyst').value.trim() || 'QC Failure-Analysis Lab',
        source_filename: sourceFilename,
        source_sha256: payload.source_sha256 || '',
        notes: document.getElementById('m8dNotes').value.trim(),
        lang: currentLang,
      },
    }),
  });
  if (!resp.ok) { const e = await resp.json().catch(() => ({})); alert(e.error || '8D export failed'); return; }
  const htmlText = await resp.text();
  close8DModal();
  const blobUrl = URL.createObjectURL(new Blob([htmlText], { type: 'text/html;charset=utf-8;' }));
  if (openPrintWindow) { const w = window.open(blobUrl, '_blank', 'noopener'); if (w) return; }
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
    'nonconformity_score','plain_label_vi','de_novo_family','cure_state','cure_validation_status','cure_pct',
    'wax_bloom','oxidation_alert','far_ir_signals','mineral_oh_signals','pp_iso','pet_cryst',
    'carbonyl_aging_index','abs_butadiene','components','residual_disposition','bom_status'
  ];
  const rows = [header.join(',')];
  for (const item of batchResults) {
    const d = item.decision, ax = d.axioms, fr = d.forensics || {}, mi = d.microstructure || {};
    const comps = d.components.map(c => `${c.material_label} ${Math.round(c.weight_fraction*100)}% (d=${c.shift_cm1})`).join(' + ');
    const vi = d.level3_material_vi || ax.de_novo_family_vi || '';
    rows.push([
      csvCell(item.filename), csvCell(d.decision_level), csvCell(fr.quality_grade || ''), csvCell(fr.raw_snr ?? ''),
      csvCell(fr.denoised_applied ?? ''), csvCell(fr.water_vapor_interference ?? ''), csvCell(fr.dispersive_distortion ?? ''),
      csvCell((fr.negative_ghost_peaks_cm1||[]).join(';')), csvCell(fr.ir_inactive_suspect ?? ''),
      csvCell(fr.max_raw_absorbance ?? ''), csvCell(fr.straight_line_co2_edited ?? ''), csvCell(d.confidence), csvCell(d.residual.explained_r2),
      csvCell(d.nonconformity_score), csvCell(vi), csvCell(ax.de_novo_family), csvCell(ax.methacrylate_cure_state === 'NOT_APPLICABLE' ? 'NOT_APPLICABLE' : (ax.cure_validation_status === 'VALIDATED' ? ax.methacrylate_cure_state : 'NOT_VALIDATED')),
      csvCell(ax.cure_validation_status || 'NOT_VALIDATED'), csvCell(ax.estimated_cure_conversion_pct ?? ''), csvCell(ax.surface_wax_bloom), csvCell(ax.oxidation_alert),
      csvCell((mi.far_ir_signatures||[]).join('; ')), csvCell((mi.mineral_oh_signatures||[]).join('; ')),
      csvCell(mi.pp_isotacticity_index ?? ''), csvCell(mi.pet_crystallinity_index ?? ''), csvCell(mi.carbonyl_aging_index ?? ''),
      csvCell(mi.abs_butadiene_retention ?? ''), csvCell(comps), csvCell(d.residual.disposition), csvCell(d.bom_status)
    ].join(','));
  }
  const a = document.createElement('a');
  a.href = URL.createObjectURL(new Blob([rows.join('\n')], { type: 'text/csv;charset=utf-8;' }));
  a.download = 'spectra_axiom_qc_report.csv';
  a.click();
}

async function copyTextEl(id) {
  const el = document.getElementById(id);
  if (!el) return;
  try {
    await navigator.clipboard.writeText(el.textContent || '');
    toast(gt('copied'));
  } catch (e) { toast('Clipboard unavailable'); }
}

/* ==================== BACKEND HEALTH & TAURI DETECTION ==================== */
async function refreshNativeInfo() {
  try {
    const r = await apiFetch('/api/v1/native_info');
    const d = await r.json();
    const el = document.getElementById('nativeBackendBadge');
    const dot = document.getElementById('engineDot');
    if (el) el.textContent = d.available ? gt('backendC11', { ver: d.abi_version }) : gt('backendPy');
    if (dot) dot.className = 'led-dot ' + (d.available ? 'active' : 'fallback');
  } catch (e) {}

  const rtBadge = document.getElementById('runtimeBadge');
  if (window.__TAURI__ && window.__TAURI__.core && rtBadge) {
    try {
      const info = await window.__TAURI__.core.invoke('get_platform_info');
      rtBadge.style.display = 'inline-flex';
      rtBadge.textContent = `Tauri · ${info.os}/${info.arch}`;
    } catch (e) {
      rtBadge.style.display = 'inline-flex';
      rtBadge.textContent = 'Desktop Native';
    }
  }
}

/* ==================== INITIALIZATION ==================== */
function bindAllInputs() {
  document.getElementById('btnToggleSidebar').addEventListener('click', () => {
    document.getElementById('appShell').classList.toggle('sidebar-collapsed');
    requestAnimationFrame(() => Object.values(charts).forEach(ch => { if (ch && ch.series && ch.series.length) ch.render(); }));
  });

  bindDropzone('dropzone', handleFiles);
  document.getElementById('fileInput').addEventListener('change', e => handleFiles(e.target.files));
  document.getElementById('basisInput').addEventListener('change', e => uploadBasis(e.target.files[0]));
  document.getElementById('buildBasisInput').addEventListener('change', e => buildLocalBasis(e.target.files));

  const bindSingle = (inpId, dropId, lblId, onLoad) => {
    const loadOne = async f => {
      if (!f) return;
      const obj = { filename: f.name, content_b64: await fileToB64(f) };
      document.getElementById(lblId).textContent = '✓ ' + f.name;
      document.getElementById(dropId).classList.add('loaded');
      onLoad(obj);
    };
    document.getElementById(inpId).addEventListener('change', e => loadOne(e.target.files[0]));
    bindDropzone(dropId, fs => loadOne(fs[0]));
  };

  bindSingle('subFileA', 'subDropA', 'subLabelA', o => { subState.fileA = o; document.getElementById('btnRunSub').disabled = !(subState.fileA && subState.fileB); });
  bindSingle('subFileB', 'subDropB', 'subLabelB', o => { subState.fileB = o; document.getElementById('btnRunSub').disabled = !(subState.fileA && subState.fileB); });
  bindSingle('cmpFileA', 'cmpDropA', 'cmpLabelA', o => { cmpState.fileA = o; document.getElementById('btnRunCmp').disabled = !(cmpState.fileA && cmpState.fileB); });
  bindSingle('cmpFileB', 'cmpDropB', 'cmpLabelB', o => { cmpState.fileB = o; document.getElementById('btnRunCmp').disabled = !(cmpState.fileA && cmpState.fileB); });
  bindSingle('fldFileQ', 'fldDropQ', 'fldLabelQ', o => { fldState.fileQ = o; document.getElementById('btnRunFolder').disabled = false; const glBtn = document.getElementById('btnGoldenLotFolder'); if (glBtn) glBtn.disabled = false; });
  bindSingle('kkFile', 'kkDrop', 'kkLabel', o => { kkState.file = o; document.getElementById('btnRunKK').disabled = false; });
  bindSingle('frontierFile', 'phyOptDrop', 'phyOptLabel', o => { phyState.optFile = o; });

  document.getElementById('mcrFiles').addEventListener('change', e => loadMcrFileList(e.target.files));
  bindDropzone('mcrDrop', loadMcrFileList);

  const loadTrnFiles = async fs => {
    const arr = Array.from(fs || []);
    if (!arr.length) return;
    trnState.files = [];
    for (const f of arr) trnState.files.push({ filename: f.name, content_b64: await fileToB64(f) });
    document.getElementById('trnLabel').textContent = `✓ (${trnState.files.length}): ` + trnState.files.slice(0, 3).map(x => x.filename).join(', ');
    document.getElementById('trnDrop').classList.add('loaded');
    document.getElementById('btnRegisterArch').disabled = false;
  };
  document.getElementById('trnFiles').addEventListener('change', e => loadTrnFiles(e.target.files));
  bindDropzone('trnDrop', loadTrnFiles);

  bindFpaHover();
  setupGlobalDragAndDrop();

  // Keyboard shortcuts (non-input context)
  window.addEventListener('keydown', e => {
    const tag = (e.target && e.target.tagName || '').toLowerCase();
    if (tag === 'input' || tag === 'textarea' || tag === 'select') return;
    if (e.key === 'ArrowDown' && batchResults.length > 1) {
      e.preventDefault();
      selectedBatchIdx = (selectedBatchIdx + 1) % batchResults.length;
      renderBatchQueue(); renderItem(batchResults[selectedBatchIdx]);
    } else if (e.key === 'ArrowUp' && batchResults.length > 1) {
      e.preventDefault();
      selectedBatchIdx = (selectedBatchIdx - 1 + batchResults.length) % batchResults.length;
      renderBatchQueue(); renderItem(batchResults[selectedBatchIdx]);
    }
  });
}

(function boot() {
  initCharts();
  bindAllInputs();
  let savedTheme = 'light';
  let savedLens = 'qc';
  try {
    savedTheme = localStorage.getItem('sa_gui_theme') || 'light';
    savedLens = localStorage.getItem('sa_gui_lens') || 'qc';
  } catch (e) {}
  setTheme(savedTheme);
  setLens(savedLens);
  applyGuiLanguage(detectInitialGuiLang());
})();
