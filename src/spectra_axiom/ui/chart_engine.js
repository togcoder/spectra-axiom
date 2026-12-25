/* Spectra-Axiom v4.2.0 — Interactive High-DPI FTIR Spectrum Plot Engine
 * Zero external dependencies. Supports:
 *  - Standard descending FTIR wavenumber axis (4000 -> 400 cm^-1) or ascending depth axis (um)
 *  - Drag-to-zoom, cursor-anchored wheel zoom, double-click reset, preset spectral windows
 *  - Live precision crosshair + floating multi-trace numeric HUD
 *  - Toggleable traces, shaded optical masks, peak callout pins, click-to-highlight bands
 *  - High-DPI PNG export & live Light/Dark theme reactivity
 */

class InteractiveSpectrumChart {
  constructor(containerEl, options = {}) {
    this.container = typeof containerEl === 'string' ? document.getElementById(containerEl) : containerEl;
    if (!this.container) return;
    this.opts = Object.assign({
      descendingX: true,
      xUnit: 'cm⁻¹',
      xLabel: 'Wavenumber (cm⁻¹)',
      yLabel: 'Absorbance',
      showZeroLine: false,
      presets: [
        { id: 'full', label: 'Full', range: null },
        { id: 'fp', label: 'Fingerprint 400–1800', range: [400, 1800] },
        { id: 'co', label: 'C=O / C=C 1450–1900', range: [1450, 1900] },
        { id: 'mid', label: 'Triple / CO₂ 1900–2500', range: [1900, 2500] },
        { id: 'xh', label: 'X–H 2650–3800', range: [2650, 3800] },
      ],
      compact: false,
      onPeakClick: null,
    }, options);

    this.series = [];      // [{ id, label, x, y, color, width, dash, visible, fill }]
    this.masks = [];       // [[lo, hi], ...]
    this.peaks = [];       // [{ x, label, color }]
    this.highlightBand = null; // { center, width, label }
    this.fullXMin = 400;
    this.fullXMax = 4000;
    this.viewXMin = 400;
    this.viewXMax = 4000;
    this.showMasks = true;
    this.showPeaks = true;

    this.dragState = null;
    this.hoverX = null;
    this.pad = { l: 54, r: 18, t: 22, b: 36 };

    this._buildDOM();
    this._bindEvents();
    this._observeResize();
  }

  _buildDOM() {
    this.container.classList.add('chart-shell');
    const presetsHtml = (this.opts.presets || []).map((p, idx) =>
      `<button type="button" class="preset-btn${idx === 0 ? ' active' : ''}" data-preset="${p.id}">${p.label}</button>`
    ).join('');

    this.container.innerHTML = `
      <div class="chart-toolbar">
        <div class="chart-presets">${presetsHtml}</div>
        <div class="row-flex" style="gap:5px;">
          <button type="button" class="btn sec xs" data-act="toggle-peaks" title="Toggle Peak Markers">Peaks</button>
          <button type="button" class="btn sec xs" data-act="reset" title="Reset Zoom (Double-click)">Reset</button>
          <button type="button" class="btn sec xs" data-act="png" title="Save Chart PNG">PNG</button>
        </div>
      </div>
      <div class="chart-canvas-wrap${this.opts.compact ? ' compact' : ''}">
        <canvas></canvas>
        <div class="chart-hud"></div>
      </div>
      <div class="chart-footer">
        <div class="legend-strip"></div>
        <div class="chart-hint" data-role="hint">Drag to zoom • Scroll wheel • Double-click reset</div>
      </div>
    `;

    this.wrapEl = this.container.querySelector('.chart-canvas-wrap');
    this.canvas = this.container.querySelector('canvas');
    this.ctx = this.canvas.getContext('2d');
    this.hudEl = this.container.querySelector('.chart-hud');
    this.legendEl = this.container.querySelector('.legend-strip');
    this.hintEl = this.container.querySelector('[data-role="hint"]');
    this.peaksBtn = this.container.querySelector('[data-act="toggle-peaks"]');
  }

  _bindEvents() {
    this.container.querySelectorAll('.preset-btn').forEach(btn => {
      btn.addEventListener('click', () => {
        const pid = btn.getAttribute('data-preset');
        const pr = (this.opts.presets || []).find(p => p.id === pid);
        if (!pr) return;
        this.container.querySelectorAll('.preset-btn').forEach(b => b.classList.remove('active'));
        btn.classList.add('active');
        if (!pr.range) {
          this.viewXMin = this.fullXMin;
          this.viewXMax = this.fullXMax;
        } else {
          this.viewXMin = Math.max(this.fullXMin, pr.range[0]);
          this.viewXMax = Math.min(this.fullXMax, pr.range[1]);
          if (this.viewXMax - this.viewXMin < 20) {
            this.viewXMin = this.fullXMin;
            this.viewXMax = this.fullXMax;
          }
        }
        this.render();
      });
    });

    const resetBtn = this.container.querySelector('[data-act="reset"]');
    if (resetBtn) resetBtn.addEventListener('click', () => this.resetZoom());

    if (this.peaksBtn) {
      this.peaksBtn.addEventListener('click', () => {
        this.showPeaks = !this.showPeaks;
        this.peaksBtn.style.opacity = this.showPeaks ? '1' : '0.5';
        this.render();
      });
    }

    const pngBtn = this.container.querySelector('[data-act="png"]');
    if (pngBtn) pngBtn.addEventListener('click', () => this.exportPNG());

    this.canvas.addEventListener('mousedown', e => {
      if (e.button !== 0 || !this.series.length) return;
      const rect = this.canvas.getBoundingClientRect();
      const px = e.clientX - rect.left;
      this.dragState = { startPx: px, curPx: px };
    });

    this._onWinMouseMove = e => {
      if (!this.dragState) return;
      const rect = this.canvas.getBoundingClientRect();
      this.dragState.curPx = Math.max(this.pad.l, Math.min(rect.width - this.pad.r, e.clientX - rect.left));
      this.render();
    };
    window.addEventListener('mousemove', this._onWinMouseMove);

    this._onWinMouseUp = () => {
      if (!this.dragState) return;
      const { startPx, curPx } = this.dragState;
      this.dragState = null;
      if (Math.abs(curPx - startPx) > 12) {
        const x1 = this._pxToX(startPx);
        const x2 = this._pxToX(curPx);
        const lo = Math.min(x1, x2);
        const hi = Math.max(x1, x2);
        if (hi - lo > (this.opts.descendingX ? 15 : 0.05)) {
          this.viewXMin = Math.max(this.fullXMin, lo);
          this.viewXMax = Math.min(this.fullXMax, hi);
          this._clearActivePresets();
        }
      }
      this.render();
    };
    window.addEventListener('mouseup', this._onWinMouseUp);

    this.canvas.addEventListener('mousemove', e => {
      if (!this.series.length) return;
      const rect = this.canvas.getBoundingClientRect();
      const px = e.clientX - rect.left;
      if (px >= this.pad.l && px <= rect.width - this.pad.r) {
        this.hoverX = this._pxToX(px);
        this.render();
      } else {
        this.hoverX = null;
        this.hudEl.classList.remove('visible');
        this.render();
      }
    });

    this.canvas.addEventListener('mouseleave', () => {
      this.hoverX = null;
      this.hudEl.classList.remove('visible');
      this.render();
    });

    this.canvas.addEventListener('dblclick', () => this.resetZoom());

    this.canvas.addEventListener('wheel', e => {
      if (!this.series.length) return;
      e.preventDefault();
      const rect = this.canvas.getBoundingClientRect();
      const px = e.clientX - rect.left;
      const anchorX = this._pxToX(px);
      const span = this.viewXMax - this.viewXMin;
      const factor = e.deltaY > 0 ? 1.22 : 0.80;
      const minSpan = this.opts.descendingX ? 40 : 0.15;
      const newSpan = Math.min(this.fullXMax - this.fullXMin, Math.max(minSpan, span * factor));
      const frac = (anchorX - this.viewXMin) / Math.max(1e-9, span);
      let lo = anchorX - frac * newSpan;
      let hi = lo + newSpan;
      if (lo < this.fullXMin) { lo = this.fullXMin; hi = lo + newSpan; }
      if (hi > this.fullXMax) { hi = this.fullXMax; lo = hi - newSpan; }
      this.viewXMin = Math.max(this.fullXMin, lo);
      this.viewXMax = Math.min(this.fullXMax, hi);
      this._clearActivePresets();
      this.render();
    }, { passive: false });
  }

  _observeResize() {
    if (typeof ResizeObserver !== 'undefined') {
      this._ro = new ResizeObserver(() => this.render());
      this._ro.observe(this.wrapEl);
    } else {
      this._onWinResize = () => this.render();
      window.addEventListener('resize', this._onWinResize);
    }
  }

  destroy() {
    if (this._onWinMouseMove) {
      window.removeEventListener('mousemove', this._onWinMouseMove);
      this._onWinMouseMove = null;
    }
    if (this._onWinMouseUp) {
      window.removeEventListener('mouseup', this._onWinMouseUp);
      this._onWinMouseUp = null;
    }
    if (this._onWinResize) {
      window.removeEventListener('resize', this._onWinResize);
      this._onWinResize = null;
    }
    if (this._ro) {
      this._ro.disconnect();
      this._ro = null;
    }
    this.dragState = null;
    this.hoverX = null;
  }

  _clearActivePresets() {
    this.container.querySelectorAll('.preset-btn').forEach(b => b.classList.remove('active'));
  }

  resetZoom() {
    this.viewXMin = this.fullXMin;
    this.viewXMax = this.fullXMax;
    this.highlightBand = null;
    this.container.querySelectorAll('.preset-btn').forEach((b, i) => b.classList.toggle('active', i === 0));
    this.render();
  }

  focusBand(centerX, halfSpan = 260, label = '') {
    if (!Number.isFinite(centerX)) return;
    this.highlightBand = { center: centerX, width: Math.max(24, halfSpan * 0.14), label };
    const lo = Math.max(this.fullXMin, centerX - halfSpan);
    const hi = Math.min(this.fullXMax, centerX + halfSpan);
    if (hi - lo >= 40) {
      this.viewXMin = lo;
      this.viewXMax = hi;
      this._clearActivePresets();
    }
    this.render();
  }

  setData({ series = [], masks = [], peaks = [], xRange = null, showZeroLine = null, xLabel = null }) {
    this.series = series.map((s, idx) => ({
      id: s.id || `s${idx}`,
      label: s.label || `Series ${idx + 1}`,
      x: s.x || [],
      y: s.y || [],
      color: s.color || '#1d4ed8',
      width: s.width || 1.75,
      dash: s.dash || null,
      visible: s.visible !== false,
      fill: s.fill || null,
    }));
    this.masks = masks || [];
    this.peaks = peaks || [];
    this.highlightBand = null;
    if (showZeroLine !== null) this.opts.showZeroLine = showZeroLine;
    if (xLabel) this.opts.xLabel = xLabel;

    let xmin = Infinity, xmax = -Infinity;
    for (const s of this.series) {
      for (let i = 0; i < s.x.length; i++) {
        if (s.x[i] < xmin) xmin = s.x[i];
        if (s.x[i] > xmax) xmax = s.x[i];
      }
    }
    if (xRange && xRange.length === 2) {
      xmin = xRange[0];
      xmax = xRange[1];
    }
    if (!Number.isFinite(xmin) || !Number.isFinite(xmax) || xmax <= xmin) {
      xmin = 400; xmax = 4000;
    }
    this.fullXMin = xmin;
    this.fullXMax = xmax;
    this.viewXMin = xmin;
    this.viewXMax = xmax;
    this.container.querySelectorAll('.preset-btn').forEach((b, i) => b.classList.toggle('active', i === 0));

    this._renderLegend();
    this.render();
  }

  _renderLegend() {
    this.legendEl.innerHTML = '';
    for (const s of this.series) {
      const btn = document.createElement('button');
      btn.type = 'button';
      btn.className = 'legend-pill' + (s.visible ? '' : ' hidden-trace');
      const styleDash = s.dash ? `border-top: 2px dashed ${s.color}; background: transparent; height: 0;` : `background: ${s.color};`;
      btn.innerHTML = `<span class="legend-swatch" style="${styleDash}"></span><span>${escHtml(s.label)}</span>`;
      btn.addEventListener('click', () => {
        s.visible = !s.visible;
        btn.classList.toggle('hidden-trace', !s.visible);
        this.render();
      });
      this.legendEl.appendChild(btn);
    }
    if (this.masks.length) {
      const mBtn = document.createElement('button');
      mBtn.type = 'button';
      mBtn.className = 'legend-pill' + (this.showMasks ? '' : ' hidden-trace');
      mBtn.innerHTML = `<span class="legend-swatch" style="background:#94a3b8; height:9px; opacity:0.5;"></span><span>Masks</span>`;
      mBtn.addEventListener('click', () => {
        this.showMasks = !this.showMasks;
        mBtn.classList.toggle('hidden-trace', !this.showMasks);
        this.render();
      });
      this.legendEl.appendChild(mBtn);
    }
  }

  _css(varName, fallback) {
    const val = getComputedStyle(document.documentElement).getPropertyValue(varName).trim();
    return val || fallback;
  }

  _xToPx(x) {
    const W = this._w;
    const plotW = W - this.pad.l - this.pad.r;
    const span = Math.max(1e-9, this.viewXMax - this.viewXMin);
    if (this.opts.descendingX) {
      return this.pad.l + ((this.viewXMax - x) / span) * plotW;
    }
    return this.pad.l + ((x - this.viewXMin) / span) * plotW;
  }

  _pxToX(px) {
    const W = this._w;
    const plotW = Math.max(1, W - this.pad.l - this.pad.r);
    const frac = (px - this.pad.l) / plotW;
    const span = this.viewXMax - this.viewXMin;
    if (this.opts.descendingX) {
      return this.viewXMax - frac * span;
    }
    return this.viewXMin + frac * span;
  }

  _sampleY(s, targetX) {
    const xs = s.x, ys = s.y;
    if (!xs.length) return null;
    const asc = xs[xs.length - 1] >= xs[0];
    let lo = 0, hi = xs.length - 1;
    if (asc) {
      if (targetX < xs[0] || targetX > xs[hi]) return null;
      while (hi - lo > 1) {
        const mid = (lo + hi) >> 1;
        if (xs[mid] <= targetX) lo = mid; else hi = mid;
      }
    } else {
      if (targetX > xs[0] || targetX < xs[hi]) return null;
      while (hi - lo > 1) {
        const mid = (lo + hi) >> 1;
        if (xs[mid] >= targetX) lo = mid; else hi = mid;
      }
    }
    const dx = xs[hi] - xs[lo];
    if (Math.abs(dx) < 1e-12) return ys[lo];
    const t = (targetX - xs[lo]) / dx;
    return ys[lo] + t * (ys[hi] - ys[lo]);
  }

  render() {
    const rect = this.wrapEl.getBoundingClientRect();
    const W = Math.max(260, Math.floor(rect.width));
    const H = Math.max(180, Math.floor(rect.height));
    const dpr = Math.min(2, window.devicePixelRatio || 1);
    if (this.canvas.width !== W * dpr || this.canvas.height !== H * dpr) {
      this.canvas.width = W * dpr;
      this.canvas.height = H * dpr;
    }
    this._w = W;
    this._h = H;
    const ctx = this.ctx;
    ctx.save();
    ctx.scale(dpr, dpr);

    const bg = this._css('--chart-bg', '#ffffff');
    const gridCol = this._css('--chart-grid', '#e2e8f0');
    const axisCol = this._css('--chart-axis', '#94a3b8');
    const textCol = this._css('--chart-text', '#475569');
    const maskCol = this._css('--chart-mask', 'rgba(148,163,184,0.22)');
    const hlCol = this._css('--chart-highlight', 'rgba(217,119,6,0.20)');
    const crossCol = this._css('--chart-crosshair', 'rgba(29,78,216,0.45)');
    const selCol = this._css('--chart-select', 'rgba(29,78,216,0.14)');

    ctx.fillStyle = bg;
    ctx.fillRect(0, 0, W, H);

    const { l, r, t, b } = this.pad;
    const plotW = W - l - r;
    const plotH = H - t - b;

    // Compute visible Y range (include 1 neighbor past viewport edges + generous 16% top headroom for peak labels)
    let yMin = this.opts.showZeroLine ? 0 : Infinity;
    let yMax = -Infinity;
    for (const s of this.series) {
      if (!s.visible) continue;
      for (let i = 0; i < s.x.length; i++) {
        const xv = s.x[i];
        const inWin = xv >= this.viewXMin && xv <= this.viewXMax;
        const adjIn = !inWin && (
          (i > 0 && s.x[i - 1] >= this.viewXMin && s.x[i - 1] <= this.viewXMax) ||
          (i + 1 < s.x.length && s.x[i + 1] >= this.viewXMin && s.x[i + 1] <= this.viewXMax)
        );
        if (!inWin && !adjIn) continue;
        const yv = s.y[i];
        if (yv < yMin) yMin = yv;
        if (yv > yMax) yMax = yv;
      }
    }
    if (!Number.isFinite(yMin) || !Number.isFinite(yMax) || yMax <= yMin) {
      yMin = 0; yMax = 1;
    } else {
      const spanY = yMax - yMin;
      if (!this.opts.showZeroLine && yMin >= 0) yMin = Math.max(0, yMin - spanY * 0.03);
      else yMin -= spanY * 0.08;
      yMax += spanY * 0.16;
    }
    const yToPx = v => H - b - ((v - yMin) / Math.max(1e-9, yMax - yMin)) * plotH;

    // Clip to plot area for masks/curves
    ctx.save();
    ctx.beginPath();
    ctx.rect(l, t, plotW, plotH);
    ctx.clip();

    // Masked optical windows
    if (this.showMasks && this.masks.length) {
      ctx.fillStyle = maskCol;
      for (const [mLo, mHi] of this.masks) {
        const x1 = this._xToPx(mHi);
        const x2 = this._xToPx(mLo);
        const rx = Math.min(x1, x2);
        const rw = Math.abs(x2 - x1);
        ctx.fillRect(rx, t, Math.max(1, rw), plotH);
      }
    }

    // Highlighted target band
    if (this.highlightBand) {
      const { center, width, label } = this.highlightBand;
      const x1 = this._xToPx(center + width);
      const x2 = this._xToPx(center - width);
      const rx = Math.min(x1, x2);
      const rw = Math.max(4, Math.abs(x2 - x1));
      ctx.fillStyle = hlCol;
      ctx.fillRect(rx, t, rw, plotH);
      ctx.strokeStyle = '#d97706';
      ctx.lineWidth = 1.2;
      ctx.setLineDash([4, 3]);
      const cx = this._xToPx(center);
      ctx.beginPath(); ctx.moveTo(cx, t); ctx.lineTo(cx, H - b); ctx.stroke();
      ctx.setLineDash([]);
      if (label) {
        ctx.font = 'bold 11px ui-monospace, Consolas, monospace';
        const tw = ctx.measureText(label).width;
        const bx = Math.min(W - r - tw - 14, Math.max(l + 6, cx + 6));
        ctx.fillStyle = bg;
        ctx.globalAlpha = 0.92;
        ctx.fillRect(bx - 4, t + 4, tw + 8, 17);
        ctx.globalAlpha = 1.0;
        ctx.strokeStyle = '#d97706';
        ctx.lineWidth = 1;
        ctx.strokeRect(bx - 4, t + 4, tw + 8, 17);
        ctx.fillStyle = '#d97706';
        ctx.textAlign = 'left';
        ctx.textBaseline = 'top';
        ctx.fillText(label, bx, t + 7);
      }
    }

    // Horizontal gridlines
    ctx.strokeStyle = gridCol;
    ctx.lineWidth = 1;
    const nYGrid = 4;
    for (let g = 0; g <= nYGrid; g++) {
      const yv = yMin + (g / nYGrid) * (yMax - yMin);
      const py = Math.round(yToPx(yv)) + 0.5;
      ctx.beginPath(); ctx.moveTo(l, py); ctx.lineTo(W - r, py); ctx.stroke();
    }

    // Vertical gridlines (nice ticks)
    const xTicks = this._computeNiceTicks(this.viewXMin, this.viewXMax, Math.max(4, Math.floor(plotW / 95)));
    for (const tk of xTicks) {
      const px = Math.round(this._xToPx(tk)) + 0.5;
      ctx.beginPath(); ctx.moveTo(px, t); ctx.lineTo(px, H - b); ctx.stroke();
    }

    // Zero baseline if signed
    if (yMin < 0 && yMax > 0) {
      const y0 = Math.round(yToPx(0)) + 0.5;
      ctx.strokeStyle = axisCol;
      ctx.setLineDash([4, 3]);
      ctx.beginPath(); ctx.moveTo(l, y0); ctx.lineTo(W - r, y0); ctx.stroke();
      ctx.setLineDash([]);
    }

    // Curves
    for (const s of this.series) {
      if (!s.visible || !s.x.length) continue;
      ctx.save();
      ctx.strokeStyle = s.color;
      ctx.lineWidth = s.width;
      if (s.dash) ctx.setLineDash(s.dash);
      ctx.beginPath();
      let started = false;
      for (let i = 0; i < s.x.length; i++) {
        const px = this._xToPx(s.x[i]);
        const py = yToPx(s.y[i]);
        if (!started) { ctx.moveTo(px, py); started = true; }
        else ctx.lineTo(px, py);
      }
      ctx.stroke();
      if (s.fill && started) {
        ctx.setLineDash([]);
        ctx.lineTo(this._xToPx(s.x[s.x.length - 1]), yToPx(0));
        ctx.lineTo(this._xToPx(s.x[0]), yToPx(0));
        ctx.closePath();
        ctx.fillStyle = s.fill;
        ctx.fill();
      }
      ctx.restore();
    }

    // Peak markers (de-overlapped & clear of highlight band label)
    if (this.showPeaks && this.peaks.length && this.series.length) {
      const primary = this.series.find(s => s.visible) || this.series[0];
      const placed = [];
      const hlPx = this.highlightBand ? this._xToPx(this.highlightBand.center) : null;
      ctx.font = '600 10.5px ui-monospace, Consolas, monospace';
      for (const pk of this.peaks) {
        if (pk.x < this.viewXMin || pk.x > this.viewXMax) continue;
        const px = this._xToPx(pk.x);
        if (placed.some(p => Math.abs(p - px) < 46)) continue;
        const yv = this._sampleY(primary, pk.x);
        if (yv === null) continue;
        const py = yToPx(yv);
        placed.push(px);
        const col = pk.color || '#0f766e';
        ctx.fillStyle = col;
        ctx.beginPath();
        ctx.arc(px, py, 3.2, 0, Math.PI * 2);
        ctx.fill();
        if (hlPx !== null && Math.abs(px - hlPx) < 44) continue;
        const txt = pk.label || `${Math.round(pk.x)}`;
        if (!this.opts.descendingX) {
          // Place cleanly offset to the right with subtle backdrop so label never cuts curve
          const tw = ctx.measureText(txt).width;
          const bx = Math.min(W - r - tw - 10, px + 8);
          const by = Math.max(t + 6, Math.min(H - b - 20, py - 10));
          ctx.fillStyle = bg; ctx.globalAlpha = 0.88;
          ctx.fillRect(bx - 3, by - 2, tw + 6, 15);
          ctx.globalAlpha = 1.0;
          ctx.fillStyle = col;
          ctx.textAlign = 'left'; ctx.textBaseline = 'top';
          ctx.fillText(txt, bx, by);
        } else {
          const ty = Math.max(t + 14, py - 9);
          ctx.textAlign = 'center'; ctx.textBaseline = 'alphabetic';
          ctx.fillText(txt, px, ty);
        }
      }
      ctx.textAlign = 'left';
    }

    // Drag zoom selection box
    if (this.dragState && Math.abs(this.dragState.curPx - this.dragState.startPx) > 4) {
      const x0 = Math.min(this.dragState.startPx, this.dragState.curPx);
      const sw = Math.abs(this.dragState.curPx - this.dragState.startPx);
      ctx.fillStyle = selCol;
      ctx.fillRect(x0, t, sw, plotH);
      ctx.strokeStyle = crossCol;
      ctx.lineWidth = 1;
      ctx.strokeRect(x0 + 0.5, t + 0.5, sw, plotH - 1);
    }

    // Crosshair + snapped dots
    if (this.hoverX !== null && this.hoverX >= this.viewXMin && this.hoverX <= this.viewXMax) {
      const cx = this._xToPx(this.hoverX);
      ctx.strokeStyle = crossCol;
      ctx.lineWidth = 1;
      ctx.setLineDash([3, 3]);
      ctx.beginPath(); ctx.moveTo(cx, t); ctx.lineTo(cx, H - b); ctx.stroke();
      ctx.setLineDash([]);

      const hudLines = [`<strong>${this.hoverX.toFixed(this.opts.descendingX ? 1 : 2)} ${escHtml(this.opts.xUnit)}</strong>`];
      for (const s of this.series) {
        if (!s.visible) continue;
        const yv = this._sampleY(s, this.hoverX);
        if (yv === null) continue;
        const py = yToPx(yv);
        ctx.fillStyle = s.color;
        ctx.beginPath(); ctx.arc(cx, py, 3.5, 0, Math.PI * 2); ctx.fill();
        ctx.strokeStyle = bg; ctx.lineWidth = 1.5; ctx.stroke();
        hudLines.push(`<span style="color:${s.color};">■</span> ${escHtml(s.label)}: ${yv.toFixed(4)}`);
      }
      this.hudEl.innerHTML = hudLines.join('<br/>');
      this.hudEl.classList.add('visible');
    }

    ctx.restore(); // end clip

    // Axes border
    ctx.strokeStyle = axisCol;
    ctx.lineWidth = 1;
    ctx.strokeRect(l + 0.5, t + 0.5, plotW, plotH);

    // Y tick labels
    ctx.fillStyle = textCol;
    ctx.font = '10.5px ui-monospace, Consolas, monospace';
    ctx.textAlign = 'right';
    ctx.textBaseline = 'middle';
    for (let g = 0; g <= nYGrid; g++) {
      const yv = yMin + (g / nYGrid) * (yMax - yMin);
      const py = yToPx(yv);
      ctx.fillText(Math.abs(yv) >= 10 ? yv.toFixed(1) : yv.toFixed(2), l - 6, py);
    }

    // X tick labels
    ctx.textAlign = 'center';
    ctx.textBaseline = 'top';
    for (const tk of xTicks) {
      const px = this._xToPx(tk);
      ctx.fillText(this.opts.descendingX ? String(Math.round(tk)) : tk.toFixed(2), px, H - b + 6);
    }

    // X axis title
    ctx.fillStyle = textCol;
    ctx.font = '600 11px system-ui, sans-serif';
    ctx.fillText(this.opts.xLabel, l + plotW / 2, H - 14);

    ctx.restore();
  }

  _computeNiceTicks(lo, hi, maxTicks) {
    const span = Math.max(1e-6, hi - lo);
    const rawStep = span / Math.max(2, maxTicks);
    const mag = Math.pow(10, Math.floor(Math.log10(rawStep)));
    const norm = rawStep / mag;
    let step = mag;
    if (norm >= 5) step = 5 * mag;
    else if (norm >= 2) step = 2 * mag;
    const ticks = [];
    const start = Math.ceil(lo / step) * step;
    for (let v = start; v <= hi + step * 1e-6; v += step) {
      ticks.push(v);
    }
    return ticks;
  }

  exportPNG(filename = 'spectra_axiom_plot.png') {
    const url = this.canvas.toDataURL('image/png');
    const a = document.createElement('a');
    a.href = url;
    a.download = filename;
    a.click();
  }
}
