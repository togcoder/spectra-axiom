"""1-Click A4 8D Forensic QC Report Generator (v0.6.0): 100% Offline Printable HTML/PDF with Vector SVG & Provenance."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
import hashlib
import html
from typing import Any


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


def _esc(val: Any) -> str:
    return html.escape("" if val is None else str(val))


def _svg_polyline(wn: list[float], vals: list[float], x_min: float, x_max: float, y_min: float, y_max: float, W: int, H: int, padL: int, padR: int, padT: int, padB: int) -> str:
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
) -> str:
    """Render a crisp publication-grade inline vector SVG chart for A4 8D printouts."""
    W, H, padL, padR, padT, padB = 960, 270, 46, 16, 16, 34
    if not wn:
        return "<div class='muted'>Không có dữ liệu biểu đồ.</div>"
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
    for t in range(4000, 399, -400):
        if t < x_min or t > x_max:
            continue
        tx = map_x(float(t))
        ticks_svg += f'<line x1="{tx:.1f}" y1="{padT}" x2="{tx:.1f}" y2="{H-padB}" stroke="#e2e8f0" stroke-width="1"/>'
        ticks_svg += f'<text x="{tx:.1f}" y="{H-12}" font-size="10.5" text-anchor="middle" fill="#64748b">{t}</text>'

    y0 = map_y(0.0)
    paths_svg = ""
    legend_items = []
    for label, arr, color, dash in series:
        pts = _svg_polyline(wn, arr, x_min, x_max, y_min, y_max, W, H, padL, padR, padT, padB)
        dash_attr = f' stroke-dasharray="{dash}"' if dash else ""
        paths_svg += f'<polyline points="{pts}" fill="none" stroke="{color}" stroke-width="1.6"{dash_attr}/>'
        legend_items.append(f'<span><strong style="color:{color};">━━</strong> {_esc(label)}</span>')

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


def generate_8d_report_html(
    *,
    mode: str,
    payload: dict[str, Any],
    meta: Report8DMetadata | None = None,
) -> str:
    """Generate a self-contained, 100% offline A4 printable 8D Forensic FTIR QC Report (HTML -> 1-click PDF).

    Supported modes:
      - 'single': Single-sample full-spectrum analysis (Stage 1.5 -> Stage 4)
      - 'subtract': Glue / matrix subtraction A - alpha*B + residual decoding
      - 'compare': Deep A vs B / Ge vs Di formula & batch-drift comparison
      - 'kk': Kramers-Kronig dispersion phase recovery + re-identification
      - 'mcr': Blind multi-point MCR-ALS unmixing across M spatial spots
    """
    m = meta or Report8DMetadata()
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    mode_titles = {
        "single": "BÁO CÁO PHÁP Y PHỔ HỒNG NGOẠI FTIR (8D FAILURE ANALYSIS)",
        "subtract": "BÁO CÁO 8D — TÁCH PHỔ KEO / NỀN CHUẨN & TRUY TÌM DỊ VẬT (A − α·B)",
        "compare": "BÁO CÁO 8D — SO SÁNH CÔNG THỨC A vs B / PHÂN TẦNG CHIỀU SÂU Ge–Di",
        "kk": "BÁO CÁO 8D — GIẢI MÉO PHA TÁN SẮC KRAMERS–KRONIG (MẪU ĐEN / PHẢN XẠ)",
        "mcr": "BÁO CÁO 8D — TÁCH MÙ ĐA ĐIỂM MCR-ALS (KHÔNG CẦN PHỔ KEO GỐC)",
    }
    report_title = mode_titles.get(mode, mode_titles["single"])

    body_sections: list[str] = []

    if mode == "single":
        d = payload["decision"]
        l1 = payload["level1"]
        ax = d["axioms"]
        fr = d.get("forensics") or {}
        mi = d.get("microstructure") or {}
        plot = payload.get("plot") or {}
        ep = d.get("expert_protocol") or {}
        ep_tier = str(ep.get("verdict_tier") or "")
        if ep and ep_tier in ("T4_EXACT_SPECIES", "T3_COMPOSITE_BLEND", "T3_POLYMER_FAMILY") and ep.get("verdict_label_vi"):
            vi_main = f"[{ep_tier}] {ep.get('verdict_label_vi')}"
        else:
            vi_main = d.get("level3_material_vi") or ax.get("de_novo_family_vi") or ax.get("de_novo_family", "-")

        body_sections.append(
            f"""<section class="sec">
            <h2>1. Kết luận Định danh & Trạng thái Đạt/Cảnh báo (Executive Verdict)</h2>
            <div class="verdict">
              <div class="v-main">{_esc(vi_main)}</div>
              <div class="v-sub">
                Cấp kết luận: <strong>{_esc(d.get('decision_level'))}</strong> ({int(round(d.get('confidence',0)*100))}%) &nbsp;|&nbsp;
                R² giải thích: <strong>{d.get('residual',{}).get('explained_r2',0):.3f}</strong> &nbsp;|&nbsp;
                Chất lượng phép đo: <strong>{_esc(fr.get('quality_grade','PASS'))}</strong> &nbsp;|&nbsp;
                Raw SNR: <strong>{_esc(fr.get('raw_snr','-'))}</strong> &nbsp;|&nbsp;
                Đầu đo: <strong>{_esc(l1.get('modality','-'))}</strong>
              </div>
            </div>
            <p class="note"><strong>Tiên đề Hóa–Lý không thư viện (Stage 2.5):</strong> {_esc(ax.get('de_novo_family_vi'))} ({_esc(ax.get('de_novo_family'))}) — {_esc(ax.get('de_novo_explanation'))}</p>
            {f'<p class="alert-line"><strong>Cảnh báo / Khóa an toàn:</strong> {_esc(d.get("abstention_reason"))}</p>' if d.get("abstention_reason") else ''}
            {f'<p class="info-line"><strong>Khuyến nghị Đầu đo & Thao tác Lab:</strong> {_esc(fr.get("recommended_crystal"))}</p>' if fr.get("recommended_crystal") else ''}
            </section>"""
        )

        # Vector spectrum chart
        wn = plot.get("wn", [])
        series = [("Phổ đo đã khử nền (arPLS)", plot.get("y", []), "#1e3a8a", "")]
        if plot.get("fit") and len(plot.get("wn_fit", [])) == len(wn):
            series.append(("Khớp Stage 3 (Shift-Elastic)", plot["fit"], "#059669", "5,3"))
            series.append(("Phần dư dương (Dị vật mở)", plot.get("resid_pos", []), "#dc2626", ""))
        body_sections.append(
            f'<section class="sec"><h2>2. Biểu đồ Phổ Hồng ngoại Toàn dải (400–4000 cm⁻¹)</h2>'
            + _render_vector_svg(wn, series, masks=plot.get("masks"))
            + "</section>"
        )

        # Components table
        comps = d.get("components") or []
        if comps:
            comp_rows = "".join(
                f"<tr><td><strong>{_esc(c.get('plain_label_vi') or c.get('material_label'))}</strong><br><span class='muted'>{_esc(c.get('material_label'))}</span></td>"
                f"<td>{int(round(c.get('weight_fraction',0)*100))}%</td><td>{c.get('shift_cm1',0):+.0f} cm⁻¹</td>"
                f"<td>{c.get('marginal_r2',0):.3f}</td><td>{_esc(c.get('role_hint_vi') or c.get('family_label'))}</td></tr>"
                for c in comps
            )
        elif ep and ep_tier in ("T4_EXACT_SPECIES", "T3_COMPOSITE_BLEND", "T3_POLYMER_FAMILY"):
            comp_rows = (
                f'<tr><td colspan="5" class="muted">Đã xác thực bằng hệ tiên đề phổ Stage 5 '
                f'(50 nguyên mẫu hữu cơ &amp; vô cơ: <strong>{_esc(ep.get("verdict_label_vi"))}</strong>) '
                f'— không dùng khớp NNLS 18-nguyên-tử để tránh gán sai họ nhựa.</td></tr>'
            )
        else:
            comp_rows = '<tr><td colspan="5" class="muted">Không có thành phần vượt ngưỡng tin cậy (hoặc bị khóa an toàn chống đoán sai).</td></tr>'

        warns = fr.get("warnings") or []
        warn_html = "".join(f"<li>{_esc(w)}</li>" for w in warns) or "<li>Phổ sạch quang học, không ghi nhận lỗi đo nghiêm trọng.</li>"
        micro_items = (mi.get("far_ir_signatures") or []) + (mi.get("mineral_oh_signatures") or []) + (mi.get("notes") or [])
        micro_html = "".join(f"<li>{_esc(x)}</li>" for x in micro_items) or "<li>Không ghi nhận đỉnh phụ Far-IR / khoáng O–H bổ sung.</li>"

        body_sections.append(
            f"""<section class="sec">
            <h2>3. Phân tách Thành phần & Pháp y Quang học (Stage 1.5 – Stage 4)</h2>
            <table><thead><tr><th>Vật liệu (Song ngữ công nghiệp)</th><th>Tỷ trọng</th><th>Dịch đỉnh δ</th><th>ΔR²</th><th>Vai trò / Nguồn gốc</th></tr></thead>
            <tbody>{comp_rows}</tbody></table>
            <div class="two-col">
              <div class="box"><h3>Pháp y Tệp đo OPUS & Đánh chặn Bẫy</h3><ul>{warn_html}</ul></div>
              <div class="box"><h3>Vi cấu trúc Toàn phổ (500–3800 cm⁻¹)</h3><ul>{micro_html}</ul></div>
            </div>
            </section>"""
        )

        ep = d.get("expert_protocol") or {}
        if ep:
            chk_rows = "".join(
                f"<tr><td><strong>{_esc(c.get('check_id'))}</strong></td>"
                f"<td><strong>{_esc(c.get('status'))}</strong></td>"
                f"<td>{_esc(c.get('detail_vi'))}</td></tr>"
                for c in (ep.get("falsification_checks") or [])
            )
            elim_li = "".join(
                f"<li><strong>{_esc(e.get('name_vi'))}:</strong> {_esc((e.get('reasons_vi') or [''])[0])}</li>"
                for e in (ep.get("eliminated_competitors") or [])[:4]
            ) or "<li>Không có đối thủ cận kề bị loại trừ đặc biệt.</li>"
            bs_li = "".join(
                f"<li><strong>{_esc(b.get('band_cm1'))} cm⁻¹:</strong> {_esc(b.get('assignment_vi'))} — {_esc(b.get('reason_vi'))}</li>"
                for b in (ep.get("blind_spots") or [])[:3]
            ) or "<li>Không ghi nhận vùng mù quang học che đỉnh bắt buộc.</li>"
            next_li = "".join(
                f"<li><strong>{_esc(n.get('action_vi'))}</strong> — {_esc(n.get('rationale_vi'))}</li>"
                for n in (ep.get("next_experiments") or [])[:3]
            )
            self_err_banner = (
                '<p class="alert-line"><strong>TỰ PHÁT HIỆN MÂU THUẪN NỘI TẠI:</strong> Hệ thống đã chặn kết luận sai lệch giữa động cơ giải trộn và vật lý tiên đề.</p>'
                if ep.get("self_error_detected")
                else ""
            )
            pvc_cut_banner = (
                '<p class="alert-line"><strong>CẢNH BÁO GIỚI HẠN ĐẦU DÒ MCT ≥ 650 cm⁻¹ (PVC HÓA DẺO):</strong> '
                'Vùng C–Cl đặc trưng (605–645 cm⁻¹) bị cắt ngoài dải đo. Khuyến nghị đo bổ sung DTGS xuống 400 cm⁻¹ hoặc lau bề mặt bằng hexane/methanol để lộ lõi PVC.</p>'
                if ep.get("plasticized_pvc_cutoff_alert")
                else ""
            )
            kk_banner = (
                f'<p class="info-line"><strong>TỰ ĐỘNG GIẢI MÉO PHA KRAMERS–KRONIG (AUTO-KK SHADOW):</strong> '
                f'Đã tự động xoay pha Hilbert φ = {ep.get("kk_phase_deg", 0):+.1f}°, triệt tiêu {ep.get("kk_neg_reduction_pct", 0):.1f}% cánh âm tán sắc. '
                f'Trần kết luận khóa ở T3_POLYMER_FAMILY — khuyến nghị đo xác nhận bằng tinh thể Ge ATR (n=4.0).</p>'
                if ep.get("kk_shadow_recovered")
                else ""
            )
            ch = ep.get("composite_hypothesis")
            if ch:
                n_comp = int(ch.get("n_components", 2))
                comps_list = ch.get("components") or []
                if comps_list:
                    comp_names = " + ".join(str(c.get("name_vi") or c.get("species_id")) for c in comps_list)
                else:
                    comp_names = f'{ch.get("primary_name_vi")} + {ch.get("secondary_name_vi")}'
                    if ch.get("tertiary_name_vi"):
                        comp_names += f' + {ch.get("tertiary_name_vi")}'
                resolved_pks = ch.get("resolved_peaks_cm1") or []
                comp_banner = (
                    f'<p class="info-line"><strong>Tách phổ Tổ hợp {n_comp} thành phần (Stage 5.2B Orthogonal Peeling):</strong> '
                    f'{_esc(comp_names)} '
                    f'(phủ đỉnh chung {ch.get("joint_peak_coverage", 0)*100:.0f}%, triệt tiêu {len(resolved_pks)} đỉnh dư).</p>'
                )
            else:
                comp_banner = ""
            body_sections.append(
                f"""<section class="sec">
                <h2>4. Giao thức Chuyên gia Tự kiểm chứng 4 tầng & Tách phổ Tổ hợp (Stage 5 — v0.10)</h2>
                <div class="verdict">
                  <div class="v-main">[{_esc(ep.get('verdict_tier'))}] {_esc(ep.get('verdict_label_vi'))}</div>
                  <div class="v-sub">
                    Độ tin cậy hiệu chuẩn OOF: <strong>{ep.get('calibrated_reliability', 0)*100:.1f}% ({_esc(ep.get('reliability_band'))})</strong> &nbsp;|&nbsp;
                    Độ mong manh (Fragility): <strong>{ep.get('fragility_score', 0):.2f}</strong> &nbsp;|&nbsp;
                    Từ chối chốt hẹp: <strong>{'CÓ' if ep.get('should_abstain') else 'Không'}</strong>
                  </div>
                </div>
                {self_err_banner}{pvc_cut_banner}{kk_banner}{comp_banner}
                {f'<p class="note"><strong>Phạm vi & Giải thích:</strong> {_esc(ep.get("abstention_explanation_vi"))}</p>' if ep.get("abstention_explanation_vi") else ''}
                <table><thead><tr><th>Tầng Tự phản chứng</th><th>Trạng thái</th><th>Chứng cứ Vật lý</th></tr></thead><tbody>{chk_rows}</tbody></table>
                <div class="two-col">
                  <div class="box"><h3>Đã loại vì Số đo (Popperian Elimination)</h3><ul>{elim_li}</ul></div>
                  <div class="box"><h3>Vùng mù Đầu đo & Bước kiểm chứng tiếp theo</h3><ul>{bs_li}{next_li}</ul></div>
                </div>
                </section>"""
            )

    elif mode == "subtract":
        sub = payload["subtraction"]
        res = payload["residual_analysis"]
        dec = res["decision"]
        ax = dec["axioms"]
        vi_main = dec.get("level3_material_vi") or ax.get("de_novo_family_vi") or ax.get("de_novo_family", "-")
        body_sections.append(
            f"""<section class="sec">
            <h2>1. Kết quả Tách Phổ Keo / Nền Chuẩn & Định danh Dị vật R</h2>
            <div class="verdict">
              <div class="v-main">Dị vật sau khi tách nền: {_esc(vi_main)}</div>
              <div class="v-sub">
                α tối ưu = <strong>{sub['optimal_alpha']:.3f}</strong> &nbsp;|&nbsp;
                Dịch δ = <strong>{sub['optimal_shift_cm1']:+.1f} cm⁻¹</strong> &nbsp;|&nbsp;
                Loại nền: <strong>{sub['removed_variance_pct']:.1f}%</strong> &nbsp;|&nbsp;
                SNR phần dư: <strong>{sub['residual_snr']}</strong> &nbsp;|&nbsp;
                Trừ quá tay: <strong>{'CÓ' if sub['over_subtraction_warning'] else 'Không'}</strong>
              </div>
            </div>
            <p class="note">{_esc(sub['summary_vi'])}</p>
            </section>"""
        )
        body_sections.append(
            '<section class="sec"><h2>2. Biểu đồ Tách Phổ (Mẫu A, Keo α·B và Phần dư Dị vật R)</h2>'
            + _render_vector_svg(
                sub["wavenumbers"],
                [
                    (f"Mẫu hỗn hợp A ({sub['sample_name']})", sub["sample_curve"], "#1e3a8a", ""),
                    (f"Keo/Nền α·B ({sub['reference_name']})", sub["scaled_ref_curve"], "#64748b", "5,3"),
                    ("Phổ Dị vật Phần dư R = A − α·B", sub["residual_curve"], "#dc2626", ""),
                ],
            )
            + "</section>"
        )
        pk_rows = "".join(
            f"<tr><td><strong>{p['wavenumber_cm1']}</strong></td><td>{p['absorbance']}</td><td>{_esc(p['hint_vi'])}</td></tr>"
            for p in sub.get("top_residual_peaks_cm1", [])
        ) or '<tr><td colspan="3" class="muted">Không có đỉnh dị vật nổi bật.</td></tr>'
        body_sections.append(
            f'<section class="sec"><h2>3. Các Đỉnh Đặc trưng của Dị vật R</h2>'
            f'<table><thead><tr><th>Số sóng (cm⁻¹)</th><th>Cường độ</th><th>Giải mã hóa học (VN)</th></tr></thead><tbody>{pk_rows}</tbody></table></section>'
        )

    elif mode == "compare":
        c = payload
        drift_li = "".join(f"<li>{_esc(n)}</li>" for n in c.get("process_drift_notes", [])) or "<li>Không phát hiện sai lệch trạng thái quy trình (đóng rắn / sáp / lão hóa / kết tinh).</li>"
        body_sections.append(
            f"""<section class="sec">
            <h2>1. Kết luận So sánh Công thức / Phân tầng Chiều sâu</h2>
            <div class="verdict">
              <div class="v-main">[{_esc(c['verdict'])}] {_esc(c['verdict_vi'])}</div>
              <div class="v-sub">
                Hybrid: <strong>{c['hybrid_score']*100:.1f}%</strong> &nbsp;|&nbsp;
                Cosine: <strong>{c['global_cosine']*100:.1f}%</strong> &nbsp;|&nbsp;
                Đạo hàm bậc 1: <strong>{c['first_deriv_corr']*100:.1f}%</strong> &nbsp;|&nbsp;
                Vân tay: <strong>{c['fingerprint_cosine']*100:.1f}%</strong> &nbsp;|&nbsp;
                Dịch δ: <strong>{c['optimal_shift_cm1']:+.1f} cm⁻¹</strong>
              </div>
            </div>
            <div class="box" style="margin-top:10px;"><h3>Kiểm toán Trôi lô & Vi cấu trúc</h3><ul>{drift_li}</ul></div>
            </section>"""
        )
        body_sections.append(
            '<section class="sec"><h2>2. Biểu đồ Chồng phổ & Hiệu phổ (A − B)</h2>'
            + _render_vector_svg(
                c["wavenumbers"],
                [
                    (f"Mẫu A: {c['label_a']} ({c['modality_a']})", c["curve_a_norm"], "#1e3a8a", ""),
                    (f"Mẫu B: {c['label_b']} ({c['modality_b']})", c["curve_b_norm"], "#0f766e", "5,3"),
                    ("Hiệu phổ (A − B)", c["diff_curve"], "#dc2626", ""),
                ],
            )
            + "</section>"
        )
        rA = "".join(f"<tr><td>{p['wavenumber_cm1']}</td><td>+{p['delta_norm']}</td><td>{_esc(p['hint_vi'])}</td></tr>" for p in c.get("excess_in_a", [])) or '<tr><td colspan="3" class="muted">Không có</td></tr>'
        rB = "".join(f"<tr><td>{p['wavenumber_cm1']}</td><td>-{p['delta_norm']}</td><td>{_esc(p['hint_vi'])}</td></tr>" for p in c.get("excess_in_b", [])) or '<tr><td colspan="3" class="muted">Không có</td></tr>'
        body_sections.append(
            f"""<section class="sec"><h2>3. Đỉnh Chênh lệch Hóa học (+A vs +B)</h2>
            <div class="two-col">
              <div><h3>Vượt trội ở A (+A)</h3><table><thead><tr><th>cm⁻¹</th><th>ΔA</th><th>Ý nghĩa</th></tr></thead><tbody>{rA}</tbody></table></div>
              <div><h3>Vượt trội ở B (+B)</h3><table><thead><tr><th>cm⁻¹</th><th>ΔA</th><th>Ý nghĩa</th></tr></thead><tbody>{rB}</tbody></table></div>
            </div></section>"""
        )

    elif mode == "kk":
        kk = payload["kk"]
        rec = payload["recovered_analysis"]
        dec = rec["decision"]
        ax = dec["axioms"]
        vi_main = dec.get("level3_material_vi") or ax.get("de_novo_family_vi") or ax.get("de_novo_family", "-")
        body_sections.append(
            f"""<section class="sec">
            <h2>1. Kết quả Giải méo pha Kramers–Kronig & Tái định danh</h2>
            <div class="verdict">
              <div class="v-main">Định danh sau giải méo: {_esc(vi_main)}</div>
              <div class="v-sub">
                Góc pha φ*: <strong>{kk['optimal_phase_deg']:+.1f}°</strong> &nbsp;|&nbsp;
                Giảm cánh âm tán sắc: <strong>{kk['negative_dip_reduction_pct']:.1f}%</strong> &nbsp;|&nbsp;
                Khôi phục dịch đỉnh: <strong>{kk['peak_shift_restored_cm1']:+.1f} cm⁻¹</strong> &nbsp;|&nbsp;
                R² sau giải méo: <strong>{dec['residual']['explained_r2']:.3f}</strong>
              </div>
            </div>
            <p class="note">{_esc(kk['summary_vi'])}</p>
            </section>"""
        )
        body_sections.append(
            '<section class="sec"><h2>2. Biểu đồ Trước & Sau Giải méo pha Kramers–Kronig</h2>'
            + _render_vector_svg(
                kk["wavenumbers"],
                [
                    ("Phổ đo bị méo tán sắc (Trước KK)", kk["before_curve"], "#64748b", "5,3"),
                    (f"Phổ hấp thụ thuần sau xoay pha φ={kk['optimal_phase_deg']:+.1f}°", kk["after_curve"], "#1e3a8a", ""),
                ],
            )
            + "</section>"
        )

    elif mode == "mcr":
        mcr = payload
        palette = ["#1e3a8a", "#0f766e", "#dc2626", "#9333ea"]
        body_sections.append(
            f"""<section class="sec">
            <h2>1. Tổng quan Tách mù Đa điểm MCR-ALS (Không cần phổ keo gốc)</h2>
            <div class="verdict">
              <div class="v-main">Tách {mcr['n_components']} cấu tử thuần từ {mcr['n_spots']} điểm đo</div>
              <div class="v-sub">
                R² giải thích toàn ma trận: <strong>{mcr['explained_r2']:.4f}</strong> &nbsp;|&nbsp;
                Lack-of-Fit (LOF): <strong>{mcr['lack_of_fit_pct']:.2f}%</strong> &nbsp;|&nbsp;
                Rủi ro xoay nghiệm: <strong>{_esc(mcr['rotational_ambiguity_risk'])}</strong>
              </div>
            </div>
            <p class="note">{_esc(mcr['summary_vi'])}</p>
            </section>"""
        )
        series = [
            (f"Cấu tử C{c['component_index']}: {c['label_vi']}", c["spectrum_curve"], palette[i % len(palette)], "")
            for i, c in enumerate(mcr.get("components", []))
        ]
        body_sections.append(
            '<section class="sec"><h2>2. Phổ Thuần của từng Cấu tử được Tách mù (Pure Spectra S)</h2>'
            + _render_vector_svg(mcr["wavenumbers"], series)
            + "</section>"
        )
        # Concentration matrix table across spots
        c_headers = "".join(f"<th>C{c['component_index']} ({_esc(c['label_vi'][:28])})</th>" for c in mcr.get("components", []))
        spot_rows = ""
        for s_idx, s_lbl in enumerate(mcr.get("spot_labels", [])):
            cells = "".join(f"<td><strong>{c['spot_fractions_pct'][s_idx]:.1f}%</strong></td>" for c in mcr.get("components", []))
            spot_rows += f"<tr><td>{_esc(s_lbl)}</td>{cells}</tr>"
        body_sections.append(
            f'<section class="sec"><h2>3. Phân bố Tỷ lệ Cấu tử theo từng Điểm đo (Concentration Map C)</h2>'
            f'<table><thead><tr><th>Điểm đo (Spot)</th>{c_headers}</tr></thead><tbody>{spot_rows}</tbody></table></section>'
        )

    sha_line = f"<code>{_esc(m.source_sha256[:24])}...</code>" if m.source_sha256 else "—"
    return f"""<!DOCTYPE html>
<html lang="vi">
<head>
<meta charset="utf-8" />
<title>{_esc(m.case_id)} — Spectra-Axiom v0.8 8D Forensic FTIR Report</title>
<style>
  @page {{ size: A4; margin: 13mm; }}
  * {{ box-sizing: border-box; font-family: "Segoe UI", system-ui, -apple-system, sans-serif; }}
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
  @media print {{
    body {{ background: #fff; }}
    .toolbar {{ display: none !important; }}
    .page {{ margin: 0; padding: 0; box-shadow: none; max-width: none; }}
  }}
</style>
</head>
<body>
<div class="toolbar">
  <span><strong>Spectra-Axiom v0.8.0</strong> — Hồ sơ Báo cáo 8D Ngoại tuyến (100% Offline, Vector SVG)</span>
  <button onclick="window.print()">In / Lưu thành PDF (A4)</button>
</div>
<div class="page">
  <div class="hdr">
    <div>
      <h1>{_esc(report_title)}</h1>
      <div class="sub">Spectra-Axiom v0.8.0 • Động cơ Hóa–Lý Không Thư viện, Tách phổ Tổ hợp & Giao thức Tự kiểm chứng (100% Offline)</div>
    </div>
    <div style="text-align:right; font-size:11.5px;">
      <div><strong>Mã 8D:</strong> {_esc(m.case_id)}</div>
      <div class="muted">Ngày xuất: {_esc(now_str)}</div>
    </div>
  </div>

  <div class="meta-grid">
    <div><strong>Linh kiện / Mẫu:</strong> {_esc(m.part_name or m.source_filename or '—')}</div>
    <div><strong>Lô sản xuất (Lot):</strong> {_esc(m.lot_number or '—')}</div>
    <div><strong>Khách hàng / Dây chuyền:</strong> {_esc(m.customer or '—')}</div>
    <div><strong>Tệp phổ gốc:</strong> {_esc(m.source_filename or '—')}</div>
    <div><strong>Kỹ sư phân tích:</strong> {_esc(m.analyst)}</div>
    <div><strong>SHA-256 tệp gốc:</strong> {sha_line}</div>
  </div>

  {"".join(body_sections)}

  {f'<section class="sec"><h2>Ghi chú Hiện trường (QC Notes)</h2><p class="note">{_esc(m.notes)}</p></section>' if m.notes else ''}

  <div class="signoff">
    <div class="sig-box"><div class="sig-title">Người phân tích (Prepared By)</div><div class="muted" style="margin-top:26px;">{_esc(m.analyst)}</div></div>
    <div class="sig-box"><div class="sig-title">Kiểm soát Chất lượng (QC Review)</div><div class="muted" style="margin-top:26px;">Ký & ghi rõ họ tên</div></div>
    <div class="sig-box"><div class="sig-title">Phê duyệt 8D (Approved By)</div><div class="muted" style="margin-top:26px;">Trưởng phòng Lab / QA</div></div>
  </div>

  <div class="footer">
    <span>Generated offline by Spectra-Axiom v0.8.0 (Stage 5.2 Composite Peeling & Self-Falsifying Physics Engine)</span>
    <span>Provenance SHA-256: {_esc(m.source_sha256[:16] if m.source_sha256 else 'N/A')}</span>
  </div>
</div>
</body>
</html>"""
