"""1-Click A4 8D Forensic QC Report Generator (v1.0.0): 100% Offline Printable HTML/PDF with Vector SVG, Provenance & vi/en/ja/zh i18n."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
import hashlib
import html
import re
from typing import Any

from spectra_axiom.diagnostic_codes import render_diagnostic
from spectra_axiom.i18n import (
    localize_falsification_title,
    localize_family_name,
    normalize_lang,
    t,
)
from spectra_axiom.nomenclature import resolve_disposition, resolve_localized_label
from spectra_axiom.opus_io import get_modality_label
from spectra_axiom.plant_provenance import evaluate_plant_provenance

_SAFE_HEX_COLOR_RE = re.compile(r"^#[0-9a-fA-F]{3,8}$")
_SAFE_DASH_RE = re.compile(r"^[0-9.,\s]+$")


@dataclass
class Report8DMetadata:
    """Editable 8D Failure-Analysis QC Report header & sign-off metadata."""

    case_id: str = "8D-FTIR-AUTO"
    part_name: str = ""
    lot_number: str = ""
    customer: str = ""
    analyst: str = "QC Failure-Analysis Lab"
    source_filename: str = ""
    source_sha256: str = ""
    notes: str = ""
    lang: str = "vi"


def _esc(val: Any) -> str:
    return html.escape("" if val is None else str(val), quote=True)


def _safe_color(color: str) -> str:
    c = (color or "").strip()
    return c if _SAFE_HEX_COLOR_RE.match(c) else "#1e3a8a"


def _safe_dash(dash: str) -> str:
    d = (dash or "").strip()
    return d if (d and _SAFE_DASH_RE.match(d)) else ""


def _svg_polyline(
    wn: list[float],
    vals: list[float],
    x_min: float,
    x_max: float,
    y_min: float,
    y_max: float,
    W: int,
    H: int,
    padL: int,
    padR: int,
    padT: int,
    padB: int,
) -> str:
    if not wn or not vals:
        return ""
    pts = []
    dx = max(x_max - x_min, 1.0)
    dy = max(y_max - y_min, 1e-4)
    for x, y in zip(wn, vals):
        px = padL + (x_max - x) / dx * (W - padL - padR)
        py = H - padB - (y - y_min) / dy * (H - padT - padB)
        pts.append(f"{px:.1f},{py:.1f}")
    return " ".join(pts)


def _render_vector_svg(
    wn: list[float],
    series: list[tuple[str, list[float], str, str]],
    *,
    masks: list[list[float]] | None = None,
    x_label: str = "Số sóng (cm⁻¹)",
    no_chart_msg: str = "Không có dữ liệu biểu đồ.",
) -> str:
    """Render a crisp publication-grade inline vector SVG chart for A4 8D printouts."""
    W, H, padL, padR, padT, padB = 960, 270, 46, 16, 16, 34
    if not wn:
        return f"<div class='muted'>{_esc(no_chart_msg)}</div>"
    x_min, x_max = min(wn), max(wn)
    all_y = [v for _, arr, _, _ in series for v in arr]
    y_min = min(0.0, min(all_y) if all_y else 0.0)
    y_max = max(0.08, max(all_y) if all_y else 1.0)
    dx = max(x_max - x_min, 1.0)
    dy = max(y_max - y_min, 1e-4)
    map_x = lambda v: padL + (x_max - v) / dx * (W - padL - padR)
    map_y = lambda v: H - padB - (v - y_min) / dy * (H - padT - padB)

    masks_svg = ""
    for lo, hi in masks or []:
        if hi < x_min or lo > x_max:
            continue
        x1 = map_x(min(hi, x_max))
        x2 = map_x(max(lo, x_min))
        masks_svg += f'<rect x="{x1:.1f}" y="{padT}" width="{max(1.0, x2-x1):.1f}" height="{H-padT-padB}" fill="#cbd5e1" opacity="0.35"/>'

    ticks_svg = ""
    for t_wn in range(4000, 399, -400):
        if t_wn < x_min or t_wn > x_max:
            continue
        tx = map_x(float(t_wn))
        ticks_svg += f'<line x1="{tx:.1f}" y1="{padT}" x2="{tx:.1f}" y2="{H-padB}" stroke="#e2e8f0" stroke-width="1"/>'
        ticks_svg += f'<text x="{tx:.1f}" y="{H-12}" font-size="10.5" text-anchor="middle" fill="#64748b">{t_wn}</text>'

    y0 = map_y(0.0)
    paths_svg = ""
    legend_items = []
    for label, arr, color, dash in series:
        sc = _safe_color(color)
        sd = _safe_dash(dash)
        pts = _svg_polyline(wn, arr, x_min, x_max, y_min, y_max, W, H, padL, padR, padT, padB)
        dash_attr = f' stroke-dasharray="{sd}"' if sd else ""
        paths_svg += f'<polyline points="{pts}" fill="none" stroke="{sc}" stroke-width="1.6"{dash_attr}/>'
        legend_items.append(f'<span><strong style="color:{sc};">━━</strong> {_esc(label)}</span>')

    return (
        f'<svg viewBox="0 0 {W} {H}" xmlns="http://www.w3.org/2000/svg" class="chart-svg">'
        f"{masks_svg}{ticks_svg}"
        f'<line x1="{padL}" y1="{y0:.1f}" x2="{W-padR}" y2="{y0:.1f}" stroke="#94a3b8" stroke-dasharray="3,3"/>'
        f"{paths_svg}"
        f'<text x="{W/2}" y="{H-2}" font-size="10.5" text-anchor="middle" fill="#475569">{_esc(x_label)}</text>'
        f"</svg>"
        f'<div class="legend-row">{" &nbsp; ".join(legend_items)}</div>'
    )


def compute_sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _pick_verdict_label(ep: dict[str, Any], lang: str) -> str:
    if lang == "vi":
        return str(ep.get("verdict_label_vi") or ep.get("verdict_label_en") or "-")
    if lang == "en":
        return str(ep.get("verdict_label_en") or ep.get("verdict_label_vi") or "-")
    fam_id = ep.get("family_id")
    en_lbl = str(ep.get("verdict_label_en") or ep.get("verdict_label_vi") or "-")
    if fam_id:
        loc_fam = localize_family_name(str(fam_id), lang=lang, fallback_en=en_lbl)
        if loc_fam and loc_fam.lower() not in en_lbl.lower():
            return f"{loc_fam} — {en_lbl}"
    return en_lbl


def _pick_text(obj: dict[str, Any], base_key: str, lang: str) -> str:
    if lang == "vi":
        return str(obj.get(f"{base_key}_vi") or obj.get(f"{base_key}_en") or "")
    return str(obj.get(f"{base_key}_{lang}") or obj.get(f"{base_key}_en") or obj.get(f"{base_key}_vi") or "")


def _render_golden_lot_8d_section(gl_payload: dict[str, Any], eff_lang: str) -> str:
    """Render Golden-Lot QC section for 8D HTML reports with mandatory NOT_VALIDATED / Chưa kiểm chứng banner."""
    unval_msg = render_diagnostic("LOT_QC_NOT_VALIDATED", eff_lang)
    unval_banner = (
        f'<p class="alert-line"><strong>[NOT_VALIDATED · Chưa kiểm chứng]</strong> {_esc(unval_msg)}</p>'
    )
    decisions = gl_payload.get("decisions")
    if isinstance(decisions, list):
        items = [d for d in decisions if isinstance(d, dict)]
        n_train_top = gl_payload.get("n_train")
        min_ref_top = gl_payload.get("min_reference_spectra", 15)
        need_top = gl_payload.get("additional_spectra_needed", 0)
    else:
        items = [gl_payload]
        n_train_top = gl_payload.get("n_reference_spectra")
        min_ref_top = gl_payload.get("min_reference_spectra", 15)
        need_top = gl_payload.get("additional_spectra_needed", 0)

    rows_html = []
    notes_html = []
    for item in items:
        verdict = str(item.get("verdict", "-"))
        n_ref = item.get("n_reference_spectra", n_train_top)
        min_ref = item.get("min_reference_spectra", min_ref_top)
        need_more = int(item.get("additional_spectra_needed", need_top or 0) or 0)
        issued = item.get("lot_verdict_issued", verdict != "INSUFFICIENT_REFERENCE_SPECTRA")
        summary = (
            item.get("summary_vi")
            if eff_lang == "vi"
            else (item.get("summary_en") or item.get("summary_vi") or "")
        )
        if verdict == "INSUFFICIENT_REFERENCE_SPECTRA" or not issued:
            v_cell = (
                f"<strong>INSUFFICIENT_REFERENCE_SPECTRA</strong> "
                f"(Chưa đủ phổ chuẩn — KHÔNG kết luận ĐẠT/KHÔNG ĐẠT; cần đo thêm <strong>{need_more}</strong> phổ chuẩn)"
            )
            t2_cell = "—"
            q_cell = "—"
            glrt_cell = "—"
        else:
            v_cell = f"<strong>{_esc(verdict)}</strong> [NOT_VALIDATED · Chưa kiểm chứng]"
            t2_cell = f"{_esc(item.get('hotelling_t2', '-'))} / {_esc(item.get('t2_limit', '-'))}"
            q_cell = f"{_esc(item.get('q_residual', '-'))} / {_esc(item.get('q_limit', '-'))}"
            glrt_cell = f"{_esc(item.get('max_glrt_z', '-'))}"
        ref_cell = f"{_esc(n_ref if n_ref is not None else '-')} / {_esc(min_ref)}"
        sname = item.get("sample_name") or item.get("file") or "-"
        rows_html.append(
            f"<tr><td>{_esc(sname)}</td><td>{v_cell}</td><td>{ref_cell}</td>"
            f"<td>{t2_cell}</td><td>{q_cell}</td><td>{glrt_cell}</td></tr>"
        )
        if summary:
            notes_html.append(f'<p class="note">{_esc(summary)}</p>')

    if not rows_html:
        rows_html.append(
            f'<tr><td colspan="6" class="muted">n_ref={_esc(n_train_top)}/{_esc(min_ref_top)} '
            f'(additional_spectra_needed={_esc(need_top)})</td></tr>'
        )
    return (
        f'<section class="sec"><h2>Golden-Lot Incoming QC (Section A — NOT_VALIDATED · Chưa kiểm chứng)</h2>'
        f'{unval_banner}'
        f'<table><thead><tr><th>Sample</th><th>Verdict (NOT_VALIDATED)</th><th>Ref Spectra (n / N_min)</th>'
        f'<th>Hotelling T²</th><th>Q Residual</th><th>Max GLRT-Z</th></tr></thead>'
        f'<tbody>{"".join(rows_html)}</tbody></table>'
        f'{"".join(notes_html)}</section>'
    )


def generate_8d_report_html(
    *,
    mode: str,
    payload: dict[str, Any],
    meta: Report8DMetadata | None = None,
    lang: str | None = None,
) -> str:
    """Generate a self-contained, 100% offline A4 printable 8D Forensic FTIR QC Report (HTML -> 1-click PDF)."""
    m = meta or Report8DMetadata()
    eff_lang = normalize_lang(lang if lang is not None else m.lang)
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    x_label = t("r8d.x_label", eff_lang)
    no_chart = t("r8d.no_chart", eff_lang)

    mode_key = mode if mode in ("single", "subtract", "compare", "kk", "mcr", "golden_lot") else "single"
    report_title = t(f"r8d.title.{mode_key}", eff_lang)

    body_sections: list[str] = []

    if mode == "single":
        d = payload["decision"]
        l1 = payload["level1"]
        ax = d["axioms"]
        fr = d.get("forensics") or {}
        mi = d.get("microstructure") or {}
        plot = payload.get("plot") or {}
        from spectra_axiom.unmix import extract_unified_verdict

        ep = d.get("expert_protocol") or {}
        uv = extract_unified_verdict(d)
        ep_tier = str(uv.get("verdict_tier") or ep.get("verdict_tier") or "")
        uv_named = bool(uv.get("is_named"))
        uv_level = str(uv.get("decision_level") or d.get("decision_level") or "")
        uv_conf = float(uv.get("confidence", d.get("confidence", 0.0)) or 0.0)

        if eff_lang == "vi":
            main_headline = str(uv.get("display_name_vi") or "chưa đủ căn cứ")
        elif eff_lang == "en":
            main_headline = str(uv.get("display_name_en") or "insufficient evidence")
        else:
            raw_mat = str(uv.get("display_name_en") or d.get("level3_material") or "insufficient evidence")
            main_headline = resolve_localized_label(raw_mat, lang=eff_lang)["name"] if uv_named else raw_mat

        uv_ev_bands = list(uv.get("evidence_bands") or [])[:3]
        uv_rival = uv.get("closest_rival")
        uv_sep = uv.get("separating_band")
        uv_next = str(uv.get("next_step_vi") if eff_lang == "vi" else uv.get("next_step_en") or "")

        ev_summary_html = ""
        if uv_ev_bands:
            b_items = ", ".join(
                f"{float(b['wavenumber_cm1']):.0f} cm⁻¹ ({_esc(b.get('assignment_vi') if eff_lang == 'vi' else b.get('assignment', ''))})"
                for b in uv_ev_bands
                if b.get("wavenumber_cm1") is not None
            )
            if b_items:
                ev_lbl = "Bằng chứng (3 dải)" if eff_lang == "vi" else "Evidence bands"
                ev_summary_html += f'<p class="note"><strong>{_esc(ev_lbl)}:</strong> {b_items}</p>'
        if isinstance(uv_rival, dict) and uv_rival.get("name"):
            riv_disp = str(uv_rival.get("display_name_vi") if eff_lang == "vi" else uv_rival.get("display_name_en") or uv_rival.get("name"))
            sep_disp = ""
            if isinstance(uv_sep, dict) and uv_sep.get("wavenumber_cm1") is not None:
                sep_disp = str(uv_sep.get("description_vi") if eff_lang == "vi" else uv_sep.get("description") or f"{float(uv_sep['wavenumber_cm1']):.0f} cm⁻¹")
            riv_lbl = "Dễ nhầm nhất / Dải phân tách" if eff_lang == "vi" else "Closest rival / Separating band"
            ev_summary_html += f'<p class="note"><strong>{_esc(riv_lbl)}:</strong> {_esc(riv_disp)}' + (f" — {_esc(sep_disp)}" if sep_disp else "") + "</p>"
        if uv_next:
            nxt_lbl = "Bước đo tiếp theo" if eff_lang == "vi" else "Next step"
            ev_summary_html += f'<p class="info-line"><strong>{_esc(nxt_lbl)}:</strong> {_esc(uv_next)}</p>'

        mod_str = get_modality_label(str(l1.get("modality", "-")), eff_lang)
        ax_fam = ax.get("de_novo_family_vi") if eff_lang == "vi" else resolve_localized_label(str(ax.get("de_novo_family", "")), lang=eff_lang)["name"]

        body_sections.append(
            f"""<section class="sec">
            <h2>{_esc(t('r8d.single.sec1', eff_lang))}</h2>
            <div class="verdict">
              <div class="v-main">{_esc(main_headline)}</div>
              <div class="v-sub">
                {_esc(t('r8d.single.level', eff_lang))} <strong>{_esc(uv_level)}</strong> ({int(round(uv_conf*100))}%) &nbsp;|&nbsp;
                {_esc(t('r8d.single.r2', eff_lang))} <strong>{d.get('residual',{}).get('explained_r2',0):.3f}</strong> &nbsp;|&nbsp;
                {_esc(t('r8d.single.quality', eff_lang))} <strong>{_esc(fr.get('quality_grade','PASS'))}</strong> &nbsp;|&nbsp;
                Raw SNR: <strong>{_esc(fr.get('raw_snr','-'))}</strong> &nbsp;|&nbsp;
                {_esc(t('r8d.single.modality', eff_lang))} <strong>{_esc(mod_str)}</strong>
              </div>
            </div>
            {ev_summary_html}
            <p class="note"><strong>{_esc(t('r8d.single.axioms', eff_lang))}</strong> {_esc(ax_fam)} ({_esc(ax.get('de_novo_family'))}) — {_esc(ax.get('de_novo_explanation'))}</p>
            {''.join(f'<p class="note"><strong>[NOT_VALIDATED]</strong> {_esc(w)}</p>' for w in (ax.get('cure_warning'), ax.get('oxidation_warning'), ax.get('free_isocyanate_warning')) if w)}
            {f'<p class="alert-line"><strong>{_esc(t("r8d.single.abstention", eff_lang))}</strong> {_esc(d.get("abstention_reason"))}</p>' if d.get("abstention_reason") else ''}
            {f'<p class="info-line"><strong>{_esc(t("r8d.single.guidance", eff_lang))}</strong> {_esc(fr.get("recommended_crystal"))}</p>' if fr.get("recommended_crystal") else ''}
            </section>"""
        )

        # Vector spectrum chart
        wn = plot.get("wn", [])
        series = [(t("r8d.single.leg_obs", eff_lang), plot.get("y", []), "#1e3a8a", "")]
        if plot.get("fit") and len(plot.get("wn_fit", [])) == len(wn):
            series.append((t("r8d.single.leg_fit", eff_lang), plot["fit"], "#059669", "5,3"))
            series.append((t("r8d.single.leg_res", eff_lang), plot.get("resid_pos", []), "#dc2626", ""))
        body_sections.append(
            f'<section class="sec"><h2>{_esc(t("r8d.single.sec2", eff_lang))}</h2>'
            + _render_vector_svg(wn, series, masks=plot.get("masks"), x_label=x_label, no_chart_msg=no_chart)
            + "</section>"
        )

        # Components table
        comps = d.get("components") or []
        if comps:
            comp_rows_list = []
            for c in comps:
                nom = resolve_localized_label(str(c.get("material_label", "")), str(c.get("slot_id", "")), lang=eff_lang)
                c_title = (c.get("plain_label_vi") or nom["name"]) if eff_lang == "vi" else nom["name"]
                c_role = (c.get("role_hint_vi") or c.get("family_label")) if eff_lang == "vi" else nom["role"]
                comp_rows_list.append(
                    f"<tr><td><strong>{_esc(c_title)}</strong><br><span class='muted'>{_esc(c.get('material_label'))}</span></td>"
                    f"<td>{int(round(c.get('weight_fraction',0)*100))}%</td><td>{c.get('shift_cm1',0):+.0f} cm⁻¹</td>"
                    f"<td>{c.get('marginal_r2',0):.3f}</td><td>{_esc(c_role)}</td></tr>"
                )
            comp_rows = "".join(comp_rows_list)
        elif ep and ep_tier in ("T4_EXACT_SPECIES", "T3_COMPOSITE_BLEND", "T3_POLYMER_FAMILY"):
            ep_lbl_disp = _pick_verdict_label(ep, eff_lang)
            comp_rows = (
                f'<tr><td colspan="5" class="muted">{_esc(t("r8d.single.stage5_hidden", eff_lang, label=ep_lbl_disp))}</td></tr>'
            )
        else:
            comp_rows = f'<tr><td colspan="5" class="muted">{_esc(t("r8d.single.no_comp", eff_lang))}</td></tr>'

        warns = fr.get("warnings") or []
        warn_html = "".join(f"<li>{_esc(w)}</li>" for w in warns) or f"<li>{_esc(t('r8d.single.clean_opt', eff_lang))}</li>"
        micro_items = (mi.get("far_ir_signatures") or []) + (mi.get("mineral_oh_signatures") or []) + (mi.get("notes") or [])
        micro_html = "".join(f"<li>{_esc(x)}</li>" for x in micro_items) or f"<li>{_esc(t('r8d.single.no_micro', eff_lang))}</li>"

        body_sections.append(
            f"""<section class="sec">
            <h2>{_esc(t('r8d.single.sec3', eff_lang))}</h2>
            <table><thead><tr><th>{_esc(t('r8d.th.material', eff_lang))}</th><th>{_esc(t('r8d.th.weight', eff_lang))}</th><th>{_esc(t('r8d.th.shift', eff_lang))}</th><th>ΔR²</th><th>{_esc(t('r8d.th.role', eff_lang))}</th></tr></thead>
            <tbody>{comp_rows}</tbody></table>
            <div class="two-col">
              <div class="box"><h3>{_esc(t('r8d.single.forensics_box', eff_lang))}</h3><ul>{warn_html}</ul></div>
              <div class="box"><h3>{_esc(t('r8d.single.micro_box', eff_lang))}</h3><ul>{micro_html}</ul></div>
            </div>
            </section>"""
        )

        if ep:
            chk_rows = "".join(
                f"<tr><td><strong>{_esc(c.get('check_id'))}</strong></td>"
                f"<td><strong>{_esc(c.get('status'))}</strong></td>"
                f"<td>{_esc(_pick_text(c, 'detail', eff_lang))}</td></tr>"
                for c in (ep.get("falsification_checks") or [])
            )
            elim_li = "".join(
                f"<li><strong>{_esc(_pick_text(e, 'name', eff_lang))}:</strong> {_esc(((e.get('reasons_vi') if eff_lang == 'vi' else e.get('reasons_en')) or e.get('reasons_vi') or [''])[0])}</li>"
                for e in (ep.get("eliminated_competitors") or [])[:4]
            ) or f"<li>{_esc(t('r8d.single.no_elim', eff_lang))}</li>"
            bs_li = "".join(
                f"<li><strong>{_esc(b.get('band_cm1'))} cm⁻¹:</strong> {_esc(_pick_text(b, 'assignment', eff_lang))} — {_esc(_pick_text(b, 'reason', eff_lang))}</li>"
                for b in (ep.get("blind_spots") or [])[:3]
            ) or f"<li>{_esc(t('r8d.single.no_bs', eff_lang))}</li>"
            next_li = "".join(
                f"<li><strong>{_esc(_pick_text(n, 'action', eff_lang))}</strong> — {_esc(_pick_text(n, 'rationale', eff_lang))}</li>"
                for n in (ep.get("next_experiments") or [])[:3]
            )
            self_err_banner = (
                f'<p class="alert-line"><strong>{_esc(t("r8d.single.self_err", eff_lang))}</strong></p>'
                if ep.get("self_error_detected")
                else ""
            )
            pvc_cut_banner = (
                f'<p class="alert-line"><strong>{_esc(t("r8d.single.pvc_cut", eff_lang))}</strong></p>'
                if ep.get("plasticized_pvc_cutoff_alert")
                else ""
            )
            kk_banner = (
                f'<p class="info-line"><strong>{_esc(t("r8d.single.kk_banner", eff_lang, phi=ep.get("kk_phase_deg", 0), neg=ep.get("kk_neg_reduction_pct", 0)))}</strong></p>'
                if ep.get("kk_shadow_recovered")
                else ""
            )
            ch = ep.get("composite_hypothesis")
            if ch:
                n_comp = int(ch.get("n_components", 2))
                comps_list = ch.get("components") or []
                if comps_list:
                    comp_names = " + ".join(
                        str((c.get("name_vi") if eff_lang == "vi" else (c.get("name_en") or c.get("name_vi"))) or c.get("species_id"))
                        for c in comps_list
                    )
                else:
                    p_nm = ch.get("primary_name_vi") if eff_lang == "vi" else (ch.get("primary_name_en") or ch.get("primary_name_vi"))
                    s_nm = ch.get("secondary_name_vi") if eff_lang == "vi" else (ch.get("secondary_name_en") or ch.get("secondary_name_vi"))
                    t_nm = ch.get("tertiary_name_vi") if eff_lang == "vi" else (ch.get("tertiary_name_en") or ch.get("tertiary_name_vi"))
                    comp_names = f"{p_nm} + {s_nm}" + (f" + {t_nm}" if t_nm else "")
                resolved_pks = ch.get("resolved_peaks_cm1") or []
                comp_banner = (
                    f'<p class="info-line"><strong>{_esc(t("r8d.single.comp_peel", eff_lang, n=n_comp, names=comp_names, cov=ch.get("joint_peak_coverage", 0)*100, peeled=len(resolved_pks)))}</strong></p>'
                )
            else:
                comp_banner = ""
            abstain_txt = _pick_text(ep, "abstention_explanation", eff_lang)
            abstain_flag = t("r8d.yes", eff_lang) if ep.get("should_abstain") else t("r8d.no", eff_lang)
            body_sections.append(
                f"""<section class="sec">
                <h2>{_esc(t('r8d.single.sec4', eff_lang))}</h2>
                <div class="verdict">
                  <div class="v-main">{_esc(main_headline)}</div>
                  <div class="v-sub">
                    Tier: <strong>{_esc(ep_tier)}</strong> &nbsp;|&nbsp;
                    {_esc(t('r8d.single.rel_oof', eff_lang))} <strong>{uv_conf*100:.1f}% ({_esc(ep.get('reliability_band'))})</strong> &nbsp;|&nbsp;
                    {_esc(t('r8d.single.frag', eff_lang))} <strong>{ep.get('fragility_score', 0):.2f}</strong> &nbsp;|&nbsp;
                    {_esc(t('r8d.single.abstain', eff_lang))} <strong>{_esc(abstain_flag)}</strong>
                  </div>
                </div>
                {self_err_banner}{pvc_cut_banner}{kk_banner}{comp_banner}
                {f'<p class="note"><strong>{_esc(t("r8d.single.scope", eff_lang))}</strong> {_esc(abstain_txt)}</p>' if abstain_txt else ''}
                <table><thead><tr><th>{_esc(t('r8d.single.th_tier', eff_lang))}</th><th>{_esc(t('r8d.single.th_stat', eff_lang))}</th><th>{_esc(t('r8d.single.th_ev', eff_lang))}</th></tr></thead><tbody>{chk_rows}</tbody></table>
                <div class="two-col">
                  <div class="box"><h3>{_esc(t('r8d.single.elim_box', eff_lang))}</h3><ul>{elim_li}</ul></div>
                  <div class="box"><h3>{_esc(t('r8d.single.next_box', eff_lang))}</h3><ul>{bs_li}{next_li}</ul></div>
                </div>
                </section>"""
            )

        # Wrap all above verified spectroscopic blocks under explicit Section A banner
        sec_a_hdr = render_diagnostic("PROV_SECTION_A_EVIDENCE", eff_lang)
        s_meta = payload.get("sample_meta") or {}
        prof_tag = str(payload.get("precision_profile") or ep.get("precision_profile") or "strict_99")
        v40_badges = [f'<span class="v4-pill">Dual-Space Conformal: {_esc(prof_tag)}</span>']
        if s_meta.get("nc_filter_stripped"):
            nc_pct = float(s_meta.get("nc_filter_fraction", 0.0)) * 100.0
            v40_badges.append(f'<span class="v4-pill">NC Membrane Filter Stripped ({nc_pct:.1f}%)</span>')
        if s_meta.get("nc_filter_drowned"):
            v40_badges.append('<span class="v4-pill">NC Filter Drowned Guard</span>')
        body_sections.insert(
            0,
            f'<div class="sec-a-banner">{_esc(sec_a_hdr)} &nbsp; {" ".join(v40_badges)}</div>',
        )

        # Optional Field Optics & Golden-Lot QC inside Section A (direct physical measurements)
        f_opt = payload.get("field_optics")
        if isinstance(f_opt, dict) and f_opt:
            tr_list = ", ".join(str(x) for x in (f_opt.get("applied_transforms") or [])) or "NONE (Clean Locked)"
            body_sections.append(
                f'<section class="sec"><h2>Field Optics Conditioning (Section A)</h2>'
                f'<p class="note"><strong>Clean Locked:</strong> {_esc(f_opt.get("clean_locked"))} &nbsp;|&nbsp; '
                f'<strong>Applied Transforms:</strong> {_esc(tr_list)}</p></section>'
            )

        gl_payload = payload.get("golden_lot")
        if isinstance(gl_payload, dict) and gl_payload:
            body_sections.append(_render_golden_lot_8d_section(gl_payload, eff_lang))

        # Optional Process Gauges inside Section A (direct physical measurements)
        gauges_payload = payload.get("process_gauges") or []
        if isinstance(gauges_payload, dict):
            gauges_payload = gauges_payload.get("applicable_gauges") or []
        if gauges_payload:
            g_rows = "".join(
                f"<tr><td><strong>{_esc(g.get('name') or g.get('gauge_id'))}</strong></td>"
                f"<td><strong>{_esc(g.get('value'))} {_esc(g.get('unit',''))}</strong></td>"
                f"<td>{_esc(g.get('status'))}</td><td>{_esc(g.get('interpretation'))}</td></tr>"
                for g in gauges_payload if g.get("applicable", True)
            )
            if g_rows:
                has_unval = any(
                    g.get("applicable", True) and (g.get("status") == "NOT_VALIDATED" or g.get("diagnostic_code") == "GAUGE_NOT_VALIDATED")
                    for g in gauges_payload
                )
                unval_banner = (
                    f'<p class="alert-line"><strong>[NOT_VALIDATED]</strong> {_esc(render_diagnostic("GAUGE_NOT_VALIDATED", eff_lang))}</p>'
                    if has_unval
                    else ""
                )
                body_sections.append(
                    f'<section class="sec"><h2>Process &amp; Cure Gauges (Section A)</h2>'
                    f'{unval_banner}'
                    f'<table><thead><tr><th>Gauge</th><th>Value</th><th>Status</th><th>Detail</th></tr></thead>'
                    f'<tbody>{g_rows}</tbody></table></section>'
                )

        # SECTION B — Strictly separated Advisory Plant Root-Cause Hypotheses & Field Verification Checklist
        prov_data = payload.get("plant_provenance")
        if prov_data is None:
            ver_sp = str(ep.get("verdict_label_en") or d.get("level3_material") or ax.get("de_novo_family") or "")
            prov_obj = evaluate_plant_provenance(
                verified_species_or_family=ver_sp,
                verified_tier=ep_tier or str(d.get("decision_level") or ""),
                optical_flags=payload.get("optical_flags") or (),
                process_gauges=gauges_payload,
                golden_lot_result=payload.get("golden_lot"),
                tomography_class=payload.get("tomography_class"),
                lang=eff_lang,
            )
            prov_data = prov_obj.to_dict()

        if isinstance(prov_data, dict):
            sec_b_hdr = str(prov_data.get("section_b_heading") or render_diagnostic("PROV_SECTION_B_ADVISORY", eff_lang))
            sec_b_disc = str(prov_data.get("section_b_advisory_disclaimer") or render_diagnostic("PROV_ADVISORY_DISCLAIMER", eff_lang))
            hyps = prov_data.get("section_b_hypotheses") or []
            if hyps:
                hyp_cards = []
                for h in hyps[:4]:
                    chk_items = ""
                    for stp in (h.get("verification_checklist") or []):
                        chk_items += (
                            f"<tr><td><strong>{_esc(stp.get('station'))}</strong></td>"
                            f"<td>{_esc(stp.get('action'))}</td>"
                            f"<td>{_esc(stp.get('confirm_criterion'))}</td>"
                            f"<td>{_esc(stp.get('falsify_criterion'))}</td></tr>"
                        )
                    chk_tbl = (
                        f"<table><thead><tr><th>Station</th><th>Check Action</th><th>Confirm</th><th>Falsify</th></tr></thead><tbody>{chk_items}</tbody></table>"
                        if chk_items else ""
                    )
                    hyp_cards.append(
                        f"""<div class="advisory-card">
                          <div class="adv-head">#{_esc(h.get('rank'))} [{_esc(h.get('advisory_label','ADVISORY_PLANT_HYPOTHESIS_UNVERIFIED'))}] {_esc(h.get('title'))}</div>
                          <div class="muted">Zone: {_esc(h.get('plant_zone'))} &nbsp;|&nbsp; Form: {_esc(h.get('physical_form_clue'))}</div>
                          <p class="note"><strong>Sources:</strong> {_esc(h.get('likely_sources'))}</p>
                          <p class="note"><strong>Impact:</strong> {_esc(h.get('risk_impact'))}</p>
                          {chk_tbl}
                        </div>"""
                    )
                body_sections.append(
                    f"""<section class="sec sec-b-wrap">
                    <div class="sec-b-banner">{_esc(sec_b_hdr)}</div>
                    <div class="advisory-disclaimer">{_esc(sec_b_disc)}</div>
                    {"".join(hyp_cards)}
                    </section>"""
                )
            else:
                body_sections.append(
                    f"""<section class="sec sec-b-wrap">
                    <div class="sec-b-banner">{_esc(sec_b_hdr)}</div>
                    <div class="advisory-disclaimer">{_esc(sec_b_disc)}</div>
                    <p class="muted">—</p>
                    </section>"""
                )

    elif mode == "subtract":
        sub = payload["subtraction"]
        res = payload["residual_analysis"]
        dec = res["decision"]
        ax = dec["axioms"]
        if eff_lang == "vi":
            vi_main = dec.get("level3_material_vi") or ax.get("de_novo_family_vi") or ax.get("de_novo_family", "-")
        else:
            raw_mat = dec.get("level3_material") or ax.get("de_novo_family", "-")
            vi_main = resolve_localized_label(str(raw_mat), lang=eff_lang)["name"]
        oversub_flag = t("r8d.yes", eff_lang) if sub["over_subtraction_warning"] else t("r8d.no", eff_lang)
        sub_notice = sub.get("scope_notice_vi") if eff_lang == "vi" else sub.get("scope_notice_en")
        sub_notice = sub_notice or (
            "CÔNG CỤ SO SÁNH THỦ CÔNG 2 PHỔ (1-với-1): KHÔNG dùng để kết luận lô hàng đạt hay không đạt."
            if eff_lang == "vi"
            else "MANUAL TWO-SPECTRUM COMPARISON ONLY (1-vs-1): NOT a lot pass/fail verdict. Use Golden Lot multi-sample QC for lot acceptance."
        )
        body_sections.append(
            f"""<section class="sec">
            <h2>{_esc(t('r8d.sub.sec1', eff_lang))}</h2>
            <div class="box" style="margin-bottom:8px;border-left:4px solid #d97706;background:#fffbeb;"><strong>{_esc(sub_notice)}</strong></div>
            <div class="verdict">
              <div class="v-main">{_esc(t('r8d.sub.res_lbl', eff_lang))} {_esc(vi_main)}</div>
              <div class="v-sub">
                {_esc(t('r8d.sub.alpha', eff_lang))} <strong>{sub['optimal_alpha']:.3f}</strong> &nbsp;|&nbsp;
                {_esc(t('r8d.sub.shift', eff_lang))} <strong>{sub['optimal_shift_cm1']:+.1f} cm⁻¹</strong> &nbsp;|&nbsp;
                {_esc(t('r8d.sub.removed', eff_lang))} <strong>{sub['removed_variance_pct']:.1f}%</strong> &nbsp;|&nbsp;
                {_esc(t('r8d.sub.snr', eff_lang))} <strong>{sub['residual_snr']}</strong> &nbsp;|&nbsp;
                {_esc(t('r8d.sub.oversub', eff_lang))} <strong>{_esc(oversub_flag)}</strong>
              </div>
            </div>
            <p class="note">{_esc(sub['summary_vi'])}</p>
            </section>"""
        )
        body_sections.append(
            f'<section class="sec"><h2>{_esc(t("r8d.sub.sec2", eff_lang))}</h2>'
            + _render_vector_svg(
                sub["wavenumbers"],
                [
                    (t("r8d.sub.leg_a", eff_lang, name=sub["sample_name"]), sub["sample_curve"], "#1e3a8a", ""),
                    (t("r8d.sub.leg_b", eff_lang, name=sub["reference_name"]), sub["scaled_ref_curve"], "#64748b", "5,3"),
                    (t("r8d.sub.leg_r", eff_lang), sub["residual_curve"], "#dc2626", ""),
                ],
                x_label=x_label,
                no_chart_msg=no_chart,
            )
            + "</section>"
        )
        pk_rows = "".join(
            f"<tr><td><strong>{p['wavenumber_cm1']}</strong></td><td>{p['absorbance']}</td><td>{_esc(p['hint_vi'])}</td></tr>"
            for p in sub.get("top_residual_peaks_cm1", [])
        ) or f'<tr><td colspan="3" class="muted">{_esc(t("r8d.sub.no_pks", eff_lang))}</td></tr>'
        body_sections.append(
            f'<section class="sec"><h2>{_esc(t("r8d.sub.sec3", eff_lang))}</h2>'
            f'<table><thead><tr><th>{_esc(t("r8d.sub.th_wn", eff_lang))}</th><th>{_esc(t("r8d.sub.th_int", eff_lang))}</th><th>{_esc(t("r8d.sub.th_hint", eff_lang))}</th></tr></thead><tbody>{pk_rows}</tbody></table></section>'
        )

    elif mode == "compare":
        c = payload
        drift_li = "".join(f"<li>{_esc(n)}</li>" for n in c.get("process_drift_notes", [])) or f"<li>{_esc(t('r8d.cmp.no_drift', eff_lang))}</li>"
        cmp_notice = c.get("scope_notice_vi") if eff_lang == "vi" else c.get("scope_notice_en")
        cmp_notice = cmp_notice or (
            "CÔNG CỤ SO SÁNH THỦ CÔNG 2 PHỔ (1-với-1): KHÔNG dùng để kết luận lô hàng đạt hay không đạt."
            if eff_lang == "vi"
            else "MANUAL TWO-SPECTRUM COMPARISON ONLY (1-vs-1): NOT a lot pass/fail verdict. Use Golden Lot multi-sample QC for lot acceptance."
        )
        cmp_lbl = (c.get("display_label_vi") if eff_lang == "vi" else c.get("display_label_en")) or c.get("display_label_vi") or c.get("verdict_vi", "")
        cmp_sum = c.get("summary_vi") or c.get("verdict_vi", "")
        body_sections.append(
            f"""<section class="sec">
            <h2>{_esc(t('r8d.cmp.sec1', eff_lang))}</h2>
            <div class="box" style="margin-bottom:8px;border-left:4px solid #d97706;background:#fffbeb;"><strong>{_esc(cmp_notice)}</strong></div>
            <div class="verdict">
              <div class="v-main">{_esc(cmp_lbl)}</div>
              <p class="note" style="margin:4px 0 6px 0;">{_esc(cmp_sum)}</p>
              <div class="v-sub">
                Hybrid: <strong>{c['hybrid_score']*100:.1f}%</strong> &nbsp;|&nbsp;
                Cosine: <strong>{c['global_cosine']*100:.1f}%</strong> &nbsp;|&nbsp;
                {_esc(t('r8d.cmp.d1', eff_lang))} <strong>{c['first_deriv_corr']*100:.1f}%</strong> &nbsp;|&nbsp;
                {_esc(t('r8d.cmp.fp', eff_lang))} <strong>{c['fingerprint_cosine']*100:.1f}%</strong> &nbsp;|&nbsp;
                {_esc(t('r8d.sub.shift', eff_lang))} <strong>{c['optimal_shift_cm1']:+.1f} cm⁻¹</strong>
              </div>
            </div>
            <div class="box" style="margin-top:10px;"><h3>{_esc(t('r8d.cmp.drift_box', eff_lang))}</h3><ul>{drift_li}</ul></div>
            </section>"""
        )
        body_sections.append(
            f'<section class="sec"><h2>{_esc(t("r8d.cmp.sec2", eff_lang))}</h2>'
            + _render_vector_svg(
                c["wavenumbers"],
                [
                    (t("r8d.cmp.leg_a", eff_lang, lbl=c["label_a"], mod=c["modality_a"]), c["curve_a_norm"], "#1e3a8a", ""),
                    (t("r8d.cmp.leg_b", eff_lang, lbl=c["label_b"], mod=c["modality_b"]), c["curve_b_norm"], "#0f766e", "5,3"),
                    (t("r8d.cmp.leg_d", eff_lang), c["diff_curve"], "#dc2626", ""),
                ],
                x_label=x_label,
                no_chart_msg=no_chart,
            )
            + "</section>"
        )
        rA = "".join(f"<tr><td>{p['wavenumber_cm1']}</td><td>+{p['delta_norm']}</td><td>{_esc(p['hint_vi'])}</td></tr>" for p in c.get("excess_in_a", [])) or f'<tr><td colspan="3" class="muted">{_esc(t("r8d.cmp.none", eff_lang))}</td></tr>'
        rB = "".join(f"<tr><td>{p['wavenumber_cm1']}</td><td>-{p['delta_norm']}</td><td>{_esc(p['hint_vi'])}</td></tr>" for p in c.get("excess_in_b", [])) or f'<tr><td colspan="3" class="muted">{_esc(t("r8d.cmp.none", eff_lang))}</td></tr>'
        body_sections.append(
            f"""<section class="sec"><h2>{_esc(t('r8d.cmp.sec3', eff_lang))}</h2>
            <div class="two-col">
              <div><h3>{_esc(t('r8d.cmp.ex_a', eff_lang))}</h3><table><thead><tr><th>cm⁻¹</th><th>ΔA</th><th>{_esc(t('r8d.cmp.meaning', eff_lang))}</th></tr></thead><tbody>{rA}</tbody></table></div>
              <div><h3>{_esc(t('r8d.cmp.ex_b', eff_lang))}</h3><table><thead><tr><th>cm⁻¹</th><th>ΔA</th><th>{_esc(t('r8d.cmp.meaning', eff_lang))}</th></tr></thead><tbody>{rB}</tbody></table></div>
            </div></section>"""
        )

    elif mode == "kk":
        kk = payload["kk"]
        rec = payload["recovered_analysis"]
        dec = rec["decision"]
        ax = dec["axioms"]
        if eff_lang == "vi":
            vi_main = dec.get("level3_material_vi") or ax.get("de_novo_family_vi") or ax.get("de_novo_family", "-")
        else:
            raw_mat = dec.get("level3_material") or ax.get("de_novo_family", "-")
            vi_main = resolve_localized_label(str(raw_mat), lang=eff_lang)["name"]
        body_sections.append(
            f"""<section class="sec">
            <h2>{_esc(t('r8d.kk.sec1', eff_lang))}</h2>
            <div class="verdict">
              <div class="v-main">{_esc(t('r8d.kk.ident', eff_lang))} {_esc(vi_main)}</div>
              <div class="v-sub">
                {_esc(t('r8d.kk.phi', eff_lang))} <strong>{kk['optimal_phase_deg']:+.1f}°</strong> &nbsp;|&nbsp;
                {_esc(t('r8d.kk.neg', eff_lang))} <strong>{kk['negative_dip_reduction_pct']:.1f}%</strong> &nbsp;|&nbsp;
                {_esc(t('r8d.kk.shift', eff_lang))} <strong>{kk['peak_shift_restored_cm1']:+.1f} cm⁻¹</strong> &nbsp;|&nbsp;
                {_esc(t('r8d.kk.r2', eff_lang))} <strong>{dec['residual']['explained_r2']:.3f}</strong>
              </div>
            </div>
            <p class="note">{_esc(kk['summary_vi'])}</p>
            </section>"""
        )
        body_sections.append(
            f'<section class="sec"><h2>{_esc(t("r8d.kk.sec2", eff_lang))}</h2>'
            + _render_vector_svg(
                kk["wavenumbers"],
                [
                    (t("r8d.kk.leg_b", eff_lang), kk["before_curve"], "#64748b", "5,3"),
                    (t("r8d.kk.leg_a", eff_lang, phi=kk["optimal_phase_deg"]), kk["after_curve"], "#1e3a8a", ""),
                ],
                x_label=x_label,
                no_chart_msg=no_chart,
            )
            + "</section>"
        )

    elif mode == "golden_lot":
        body_sections.append(_render_golden_lot_8d_section(payload, eff_lang))

    elif mode == "mcr":
        mcr = payload
        palette = ["#1e3a8a", "#0f766e", "#dc2626", "#9333ea"]
        body_sections.append(
            f"""<section class="sec">
            <h2>{_esc(t('r8d.mcr.sec1', eff_lang))}</h2>
            <div class="verdict">
              <div class="v-main">{_esc(t('r8d.mcr.main', eff_lang, nc=mcr['n_components'], ns=mcr['n_spots']))}</div>
              <div class="v-sub">
                {_esc(t('r8d.mcr.r2', eff_lang))} <strong>{mcr['explained_r2']:.4f}</strong> &nbsp;|&nbsp;
                Lack-of-Fit (LOF): <strong>{mcr['lack_of_fit_pct']:.2f}%</strong> &nbsp;|&nbsp;
                {_esc(t('r8d.mcr.risk', eff_lang))} <strong>{_esc(mcr['rotational_ambiguity_risk'])}</strong>
              </div>
            </div>
            <p class="note">{_esc(mcr['summary_vi'])}</p>
            </section>"""
        )
        series = [
            (t("r8d.mcr.comp", eff_lang, idx=c["component_index"], lbl=c["label_vi"]), c["spectrum_curve"], palette[i % len(palette)], "")
            for i, c in enumerate(mcr.get("components", []))
        ]
        body_sections.append(
            f'<section class="sec"><h2>{_esc(t("r8d.mcr.sec2", eff_lang))}</h2>'
            + _render_vector_svg(mcr["wavenumbers"], series, x_label=x_label, no_chart_msg=no_chart)
            + "</section>"
        )
        c_headers = "".join(f"<th>C{c['component_index']} ({_esc(c['label_vi'][:28])})</th>" for c in mcr.get("components", []))
        spot_rows = ""
        for s_idx, s_lbl in enumerate(mcr.get("spot_labels", [])):
            cells = "".join(f"<td><strong>{c['spot_fractions_pct'][s_idx]:.1f}%</strong></td>" for c in mcr.get("components", []))
            spot_rows += f"<tr><td>{_esc(s_lbl)}</td>{cells}</tr>"
        body_sections.append(
            f'<section class="sec"><h2>{_esc(t("r8d.mcr.sec3", eff_lang))}</h2>'
            f'<table><thead><tr><th>{_esc(t("r8d.mcr.spot", eff_lang))}</th>{c_headers}</tr></thead><tbody>{spot_rows}</tbody></table></section>'
        )

    sha_line = f"<code>{_esc(m.source_sha256[:24])}...</code>" if m.source_sha256 else "—"
    return f"""<!DOCTYPE html>
<html lang="{_esc(eff_lang)}">
<head>
<meta charset="utf-8" />
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline';" />
<title>{_esc(m.case_id)} — Spectra-Axiom v1.1.0 8D Forensic FTIR Report</title>
<style>
  @page {{ size: A4; margin: 13mm; }}
  * {{ box-sizing: border-box; font-family: "Segoe UI", "Hiragino Kaku Gothic ProN", "Yu Gothic UI", "Microsoft YaHei", "PingFang SC", "Noto Sans CJK JP", "Noto Sans CJK SC", system-ui, -apple-system, sans-serif; }}
  body {{ margin: 0; background: #f1f5f9; color: #0f172a; font-size: 12.5px; line-height: 1.48; }}
  .toolbar {{ background: #1e293b; color: #fff; padding: 10px 20px; display: flex; justify-content: space-between; align-items: center; }}
  .toolbar button {{ background: #4c3ce6; color: #fff; border: 0; padding: 8px 14px; border-radius: 6px; font-weight: 600; cursor: pointer; }}
  .page {{ max-width: 210mm; margin: 14px auto; background: #fff; padding: 14mm 15mm; box-shadow: 0 2px 14px rgba(0,0,0,0.08); }}
  .hdr {{ border-bottom: 2px solid #1e3a8a; padding-bottom: 10px; margin-bottom: 14px; display: flex; justify-content: space-between; align-items: flex-end; gap: 12px; }}
  .hdr h1 {{ margin: 0; font-size: 16px; color: #1e3a8a; letter-spacing: -0.2px; }}
  .hdr .sub {{ font-size: 11px; color: #475569; margin-top: 3px; }}
  .meta-grid {{ display: grid; grid-template-columns: repeat(3, 1fr); gap: 6px 14px; background: #f8fafc; border: 1px solid #e2e8f0; border-radius: 6px; padding: 9px 12px; margin-bottom: 14px; font-size: 11.5px; }}
  .meta-grid strong {{ color: #334155; }}
  .sec {{ margin-bottom: 14px; page-break-inside: avoid; }}
  h2 {{ font-size: 13.5px; color: #0f172a; border-left: 3.5px solid #4c3ce6; padding-left: 8px; margin: 0 0 8px; }}
  h3 {{ font-size: 12px; color: #1e3a8a; margin: 0 0 5px; }}
  .verdict {{ background: #f8faff; border: 1px solid #c7d2fe; border-radius: 8px; padding: 10px 13px; }}
  .v-main {{ font-size: 14.5px; font-weight: 700; color: #1e3a8a; }}
  .v-sub {{ font-size: 11.5px; color: #334155; margin-top: 4px; }}
  .note {{ margin: 8px 0 0; font-size: 12px; color: #334155; }}
  .alert-line {{ margin: 7px 0 0; padding: 6px 10px; background: #fef2f2; border: 1px solid #fecaca; border-radius: 6px; color: #991b1b; font-size: 12px; }}
  .info-line {{ margin: 7px 0 0; padding: 6px 10px; background: #eff6ff; border: 1px solid #bfdbfe; border-radius: 6px; color: #1e3a8a; font-size: 12px; }}
  .chart-svg {{ width: 100%; height: 245px; display: block; border: 1px solid #e2e8f0; border-radius: 6px; background: #fcfdff; }}
  .legend-row {{ font-size: 11px; color: #475569; margin-top: 5px; display: flex; gap: 12px; flex-wrap: wrap; }}
  table {{ width: 100%; border-collapse: collapse; font-size: 11.8px; margin-top: 6px; }}
  th, td {{ border: 1px solid #e2e8f0; padding: 5px 7px; text-align: left; vertical-align: top; }}
  th {{ background: #f8fafc; color: #475569; font-weight: 600; }}
  .two-col {{ display: grid; grid-template-columns: 1fr 1fr; gap: 10px; margin-top: 10px; }}
  .box {{ background: #fcfdff; border: 1px solid #e2e8f0; border-radius: 6px; padding: 8px 10px; }}
  ul {{ margin: 4px 0 0 16px; padding: 0; font-size: 11.5px; }}
  .muted {{ color: #64748b; font-size: 11px; }}
  .signoff {{ display: grid; grid-template-columns: repeat(3, 1fr); gap: 14px; margin-top: 18px; padding-top: 12px; border-top: 1px solid #cbd5e1; page-break-inside: avoid; }}
  .sig-box {{ border: 1px dashed #cbd5e1; border-radius: 6px; padding: 10px; min-height: 68px; font-size: 11.5px; }}
  .sig-title {{ font-weight: 700; color: #334155; }}
  .footer {{ margin-top: 12px; font-size: 10.5px; color: #64748b; display: flex; justify-content: space-between; border-top: 1px solid #e2e8f0; padding-top: 6px; }}
  .sec-a-banner {{ background: #1e3a8a; color: #ffffff; font-weight: 700; font-size: 11.5px; padding: 6px 10px; border-radius: 5px; margin-bottom: 10px; letter-spacing: 0.3px; }}
  .sec-b-wrap {{ border-top: 2px dashed #d97706; padding-top: 12px; margin-top: 16px; }}
  .sec-b-banner {{ background: #b45309; color: #ffffff; font-weight: 700; font-size: 11.5px; padding: 6px 10px; border-radius: 5px; margin-bottom: 8px; letter-spacing: 0.3px; }}
  .advisory-disclaimer {{ background: #fffbeb; border: 1px solid #fcd34d; color: #92400e; padding: 7px 10px; border-radius: 6px; font-size: 11.3px; margin-bottom: 10px; }}
  .advisory-card {{ background: #fffdf5; border: 1px solid #fde68a; border-radius: 6px; padding: 9px 11px; margin-bottom: 10px; page-break-inside: avoid; }}
  .adv-head {{ font-weight: 700; color: #92400e; font-size: 12.2px; margin-bottom: 3px; }}
  @media print {{
    body {{ background: #fff; }}
    .toolbar {{ display: none !important; }}
    .page {{ margin: 0; padding: 0; box-shadow: none; max-width: none; }}
  }}
</style>
</head>
<body>
<div class="toolbar">
  <span><strong>Spectra-Axiom v1.1.0</strong> — {_esc(t('r8d.toolbar', eff_lang))}</span>
  <button onclick="window.print()">{_esc(t('r8d.print_btn', eff_lang))}</button>
</div>
<div class="page">
  <div class="hdr">
    <div>
      <h1>{_esc(report_title)}</h1>
      <div class="sub">{_esc(t('r8d.subtitle', eff_lang))}</div>
    </div>
    <div style="text-align:right; font-size:11.5px;">
      <div><strong>{_esc(t('r8d.case_id', eff_lang))}</strong> {_esc(m.case_id)}</div>
      <div class="muted">{_esc(t('r8d.export_date', eff_lang))} {_esc(now_str)}</div>
    </div>
  </div>

  <div class="meta-grid">
    <div><strong>{_esc(t('r8d.meta.part', eff_lang))}</strong> {_esc(m.part_name or m.source_filename or '—')}</div>
    <div><strong>{_esc(t('r8d.meta.lot', eff_lang))}</strong> {_esc(m.lot_number or '—')}</div>
    <div><strong>{_esc(t('r8d.meta.customer', eff_lang))}</strong> {_esc(m.customer or '—')}</div>
    <div><strong>{_esc(t('r8d.meta.source', eff_lang))}</strong> {_esc(m.source_filename or '—')}</div>
    <div><strong>{_esc(t('r8d.meta.analyst', eff_lang))}</strong> {_esc(m.analyst)}</div>
    <div><strong>{_esc(t('r8d.meta.sha', eff_lang))}</strong> {sha_line}</div>
  </div>

  {"".join(body_sections)}

  {f'<section class="sec"><h2>{_esc(t("r8d.notes_title", eff_lang))}</h2><p class="note">{_esc(m.notes)}</p></section>' if m.notes else ''}

  <div class="signoff">
    <div class="sig-box"><div class="sig-title">{_esc(t('r8d.sig.prep', eff_lang))}</div><div class="muted" style="margin-top:26px;">{_esc(m.analyst)}</div></div>
    <div class="sig-box"><div class="sig-title">{_esc(t('r8d.sig.qc', eff_lang))}</div><div class="muted" style="margin-top:26px;">{_esc(t('r8d.sig.qc_sub', eff_lang))}</div></div>
    <div class="sig-box"><div class="sig-title">{_esc(t('r8d.sig.app', eff_lang))}</div><div class="muted" style="margin-top:26px;">{_esc(t('r8d.sig.app_sub', eff_lang))}</div></div>
  </div>

  <div class="footer">
    <span>Generated offline by Spectra-Axiom v1.1.0 (Stage 5 Epistemic &amp; C11/WASM Physics Engine)</span>
    <span>Provenance SHA-256: {_esc(m.source_sha256[:16] if m.source_sha256 else 'N/A')}</span>
  </div>
</div>
</body>
</html>"""
