"""Unified 4-language offline internationalization (i18n) for Spectra-Axiom (vi / en / ja / zh).

Provides zero-dependency translations for:
  - Vietnamese (``vi``, default for backward compatibility)
  - English (``en``)
  - Japanese (``ja`` — 日本語)
  - Simplified Chinese (``zh`` — 中文)
"""

from __future__ import annotations

from typing import Any

SUPPORTED_LANGUAGES: tuple[str, ...] = ("vi", "en", "ja", "zh")

LANGUAGE_NAMES: dict[str, str] = {
    "vi": "Tiếng Việt",
    "en": "English",
    "ja": "日本語",
    "zh": "中文 (简体)",
}

_LANG_ALIASES: dict[str, str] = {
    "vi": "vi",
    "vn": "vi",
    "vi-vn": "vi",
    "vietnamese": "vi",
    "en": "en",
    "en-us": "en",
    "en-gb": "en",
    "english": "en",
    "ja": "ja",
    "jp": "ja",
    "ja-jp": "ja",
    "japanese": "ja",
    "zh": "zh",
    "cn": "zh",
    "zh-cn": "zh",
    "zh-hans": "zh",
    "zh-tw": "zh",
    "zh-hant": "zh",
    "chinese": "zh",
}


def normalize_lang(lang: str | None, default: str = "vi") -> str:
    """Normalize any locale code or alias into one of ('vi', 'en', 'ja', 'zh')."""
    if not lang:
        return default if default in SUPPORTED_LANGUAGES else "vi"
    raw = str(lang).strip().lower().replace("_", "-")
    if raw in _LANG_ALIASES:
        return _LANG_ALIASES[raw]
    prefix = raw.split("-", 1)[0]
    if prefix in _LANG_ALIASES:
        return _LANG_ALIASES[prefix]
    return default if default in SUPPORTED_LANGUAGES else "vi"


_TRANSLATIONS: dict[str, dict[str, str]] = {
    # ---------------- 8D Report (report_8d.py) ----------------
    "r8d.toolbar": {
        "vi": "Hồ sơ Báo cáo 8D Ngoại tuyến (100% Offline, Vector SVG)",
        "en": "Offline 8D Forensic QC Report (100% Offline, Vector SVG)",
        "ja": "オフライン 8D 異物・品質フォレンジック報告書（完全オフライン・Vector SVG）",
        "zh": "离线 8D 红外光谱法医质控报告（100% 离线，Vector SVG）",
    },
    "r8d.print_btn": {
        "vi": "In / Lưu thành PDF (A4)",
        "en": "Print / Save as PDF (A4)",
        "ja": "印刷 / PDF 保存（A4）",
        "zh": "打印 / 另存为 PDF（A4）",
    },
    "r8d.subtitle": {
        "vi": "Spectra-Axiom v1.1.0 • Lõi Vật lý C11, Tách phổ Tổ hợp & Giao thức Tự kiểm chứng (100% Offline)",
        "en": "Spectra-Axiom v1.1.0 • C11 Physics Core, Composite Peeling & Self-Falsifying Epistemic Protocol (100% Offline)",
        "ja": "Spectra-Axiom v1.1.0 • C11物理コア・複合スペクトル分離・自己反証エピステミックプロトコル（完全オフライン）",
        "zh": "Spectra-Axiom v1.1.0 • C11 物理内核、多组分剥离与自证伪认知协议（100% 离线）",
    },
    "r8d.title.single": {
        "vi": "BÁO CÁO PHÁP Y PHỔ HỒNG NGOẠI FTIR (8D FAILURE ANALYSIS)",
        "en": "FTIR FORENSIC FAILURE ANALYSIS REPORT (8D QUALITY CONTROL)",
        "ja": "FTIR 赤外分光フォレンジック故障解析報告書（8D 品質管理）",
        "zh": "FTIR 红外光谱失效分析报告（8D 质量控制）",
    },
    "r8d.title.subtract": {
        "vi": "BÁO CÁO 8D — TÁCH PHỔ KEO / NỀN CHUẨN & TRUY TÌM DỊ VẬT (A − α·B)",
        "en": "8D REPORT — MATRIX / ADHESIVE SUBTRACTION & CONTAMINANT RESIDUAL (A − α·B)",
        "ja": "8D 報告書 — 接着剤・基材スペクトル差引および異物残差同定 (A − α·B)",
        "zh": "8D 报告 — 胶黏剂/基材光谱差减与异物残余解析 (A − α·B)",
    },
    "r8d.title.compare": {
        "vi": "BÁO CÁO 8D — SO SÁNH CÔNG THỨC A vs B / PHÂN TẦNG CHIỀU SÂU Ge–Di",
        "en": "8D REPORT — FORMULA COMPARISON A vs B / Ge–Di DEPTH PROFILING",
        "ja": "8D 報告書 — 処方・ロット比較 A vs B ／ Ge–Di 深さ方向プロファイリング",
        "zh": "8D 报告 — 配方对比 A vs B / Ge–Di 深度分层解析",
    },
    "r8d.title.kk": {
        "vi": "BÁO CÁO 8D — GIẢI MÉO PHA TÁN SẮC KRAMERS–KRONIG (MẪU ĐEN / PHẢN XẠ)",
        "en": "8D REPORT — KRAMERS–KRONIG DISPERSION PHASE RECOVERY (CARBON BLACK / SPECULAR)",
        "ja": "8D 報告書 — Kramers–Kronig 分散位相回復（カーボンブラック・正反射歪み補正）",
        "zh": "8D 报告 — Kramers–Kronig 色散相位恢复（炭黑/镜面反射校正）",
    },
    "r8d.title.golden_lot": {
        "vi": "BÁO CÁO SÀNG LỌC LÔ ĐẦU VÀO GOLDEN-LOT QC (CHƯA KIỂM CHỨNG)",
        "en": "GOLDEN-LOT INCOMING QC SCREENING REPORT (NOT VALIDATED)",
        "ja": "Golden-Lot 受入ロット検査報告書（未検証・参考）",
        "zh": "Golden-Lot 进料批次筛查报告（未验证・仅供参考）",
    },
    "r8d.title.mcr": {
        "vi": "BÁO CÁO 8D — TÁCH MÙ ĐA ĐIỂM MCR-ALS (KHÔNG CẦN PHỔ KEO GỐC)",
        "en": "8D REPORT — BLIND MULTI-POINT MCR-ALS UNMIXING (REFERENCE-FREE)",
        "ja": "8D 報告書 — 多点ブラインド MCR-ALS 分離（標準リファレンス不要）",
        "zh": "8D 报告 — 多点盲分离 MCR-ALS 解混（无需纯胶标准谱）",
    },
    "r8d.case_id": {"vi": "Mã 8D:", "en": "8D Case ID:", "ja": "8D 管理番号:", "zh": "8D 报告编号:"},
    "r8d.export_date": {"vi": "Ngày xuất:", "en": "Generated:", "ja": "発行日時:", "zh": "生成日期:"},
    "r8d.meta.part": {"vi": "Linh kiện / Mẫu:", "en": "Part / Sample:", "ja": "部品 / 試料名:", "zh": "零件 / 样品:"},
    "r8d.meta.lot": {"vi": "Lô sản xuất (Lot):", "en": "Lot Number:", "ja": "製造ロット:", "zh": "生产批次:"},
    "r8d.meta.customer": {"vi": "Khách hàng / Dây chuyền:", "en": "Customer / Line:", "ja": "顧客 / ライン:", "zh": "客户 / 产线:"},
    "r8d.meta.source": {"vi": "Tệp phổ gốc:", "en": "Source File:", "ja": "元スペクトルファイル:", "zh": "原始光谱文件:"},
    "r8d.meta.analyst": {"vi": "Kỹ sư phân tích:", "en": "Analyst:", "ja": "分析担当者:", "zh": "分析工程师:"},
    "r8d.meta.sha": {"vi": "SHA-256 tệp gốc:", "en": "Source SHA-256:", "ja": "元ファイル SHA-256:", "zh": "源文件 SHA-256:"},
    "r8d.x_label": {"vi": "Số sóng (cm⁻¹)", "en": "Wavenumber (cm⁻¹)", "ja": "波数 (cm⁻¹)", "zh": "波数 (cm⁻¹)"},
    "r8d.no_chart": {"vi": "Không có dữ liệu biểu đồ.", "en": "No chart data available.", "ja": "グラフデータがありません。", "zh": "暂无图表数据。"},
    "r8d.notes_title": {"vi": "Ghi chú Hiện trường (QC Notes)", "en": "Field QC Notes", "ja": "現場 QC 備考", "zh": "现场质控备注"},
    "r8d.sig.prep": {"vi": "Người phân tích (Prepared By)", "en": "Prepared By (Analyst)", "ja": "作成者（分析担当）", "zh": "分析人（Prepared By）"},
    "r8d.sig.qc": {"vi": "Kiểm soát Chất lượng (QC Review)", "en": "QC Review", "ja": "品質管理照査（QC Review）", "zh": "质量复核（QC Review）"},
    "r8d.sig.qc_sub": {"vi": "Ký & ghi rõ họ tên", "en": "Signature & Printed Name", "ja": "署名・押印", "zh": "签名及姓名"},
    "r8d.sig.app": {"vi": "Phê duyệt 8D (Approved By)", "en": "Approved By (QA Lead)", "ja": "承認者（品質保証責任者）", "zh": "批准人（QA 负责人）"},
    "r8d.sig.app_sub": {"vi": "Trưởng phòng Lab / QA", "en": "Lab / QA Manager", "ja": "ラボ長 / QA マネージャー", "zh": "实验室 / QA 经理"},
    "r8d.yes": {"vi": "CÓ", "en": "YES", "ja": "あり", "zh": "是"},
    "r8d.no": {"vi": "Không", "en": "No", "ja": "なし", "zh": "否"},
    "r8d.single.sec1": {
        "vi": "1. Kết luận Định danh & Trạng thái Đạt/Cảnh báo (Executive Verdict)",
        "en": "1. Executive Verdict & Quality Status",
        "ja": "1. 総合判定および測定品質ステータス",
        "zh": "1. 综合鉴定结论与测量质量状态",
    },
    "r8d.single.level": {"vi": "Cấp kết luận:", "en": "Decision Level:", "ja": "判定レベル:", "zh": "判定层级:"},
    "r8d.single.r2": {"vi": "R² giải thích:", "en": "Explained R²:", "ja": "寄与率 R²:", "zh": "解释方差 R²:"},
    "r8d.single.quality": {"vi": "Chất lượng phép đo:", "en": "Measurement Quality:", "ja": "測定品質:", "zh": "测量质量:"},
    "r8d.single.modality": {"vi": "Đầu đo:", "en": "Modality:", "ja": "測定法:", "zh": "测量模式:"},
    "r8d.single.axioms": {
        "vi": "Tiên đề Hóa–Lý không thư viện (Stage 2.5):",
        "en": "Library-Free Physical-Chemical Axioms (Stage 2.5):",
        "ja": "ライブラリ不要・物理化学公理推論 (Stage 2.5):",
        "zh": "无库物理化学公理推理 (Stage 2.5):",
    },
    "r8d.single.abstention": {"vi": "Cảnh báo / Khóa an toàn:", "en": "Safety Abstention / Alert:", "ja": "安全保留・警告:", "zh": "安全保留 / 警报:"},
    "r8d.single.guidance": {"vi": "Khuyến nghị Đầu đo & Thao tác Lab:", "en": "Crystal & Lab Action Guidance:", "ja": "推奨プリズム・ラボ対応:", "zh": "推荐晶体与实验室操作建议:"},
    "r8d.single.sec2": {
        "vi": "2. Biểu đồ Phổ Hồng ngoại Toàn dải (400–4000 cm⁻¹)",
        "en": "2. Full-Range FTIR Spectrum Chart (400–4000 cm⁻¹)",
        "ja": "2. 全波数域 FTIR スペクトル (400–4000 cm⁻¹)",
        "zh": "2. 全波段红外光谱图 (400–4000 cm⁻¹)",
    },
    "r8d.single.leg_obs": {"vi": "Phổ đo đã khử nền (arPLS)", "en": "Baseline-corrected spectrum (arPLS)", "ja": "ベースライン補正済みスペクトル (arPLS)", "zh": "去基线实测光谱 (arPLS)"},
    "r8d.single.leg_fit": {"vi": "Khớp Stage 3 (Shift-Elastic)", "en": "Stage 3 Fit (Shift-Elastic)", "ja": "Stage 3 フィット (Shift-Elastic)", "zh": "Stage 3 弹性移位拟合"},
    "r8d.single.leg_res": {"vi": "Phần dư dương (Dị vật mở)", "en": "Positive residual (Open-set contaminant)", "ja": "正の残差（未知異物シグナル）", "zh": "正残差（开放集未知异物）"},
    "r8d.single.sec3": {
        "vi": "3. Phân tách Thành phần & Pháp y Quang học (Stage 1.5 – Stage 4)",
        "en": "3. Component Unmixing & Optical Forensics (Stage 1.5 – Stage 4)",
        "ja": "3. 成分分離および光学フォレンジック (Stage 1.5 – Stage 4)",
        "zh": "3. 组分分解与光学法医溯源 (Stage 1.5 – Stage 4)",
    },
    "r8d.th.material": {"vi": "Vật liệu (Song ngữ công nghiệp)", "en": "Material (Industrial Nomenclature)", "ja": "材料名（工業規格・現場名称）", "zh": "材料名称（工业标准/现场通俗名）"},
    "r8d.th.weight": {"vi": "Tỷ trọng", "en": "Weight", "ja": "構成比", "zh": "占比"},
    "r8d.th.shift": {"vi": "Dịch đỉnh δ", "en": "Shift δ", "ja": "シフト δ", "zh": "峰位移 δ"},
    "r8d.th.role": {"vi": "Vai trò / Nguồn gốc", "en": "Role / Source Context", "ja": "用途・発生源", "zh": "用途 / 来源说明"},
    "r8d.single.stage5_hidden": {
        "vi": "Đã xác thực bằng hệ tiên đề phổ Stage 5 (50 nguyên mẫu hữu cơ & vô cơ: {label}) — không dùng khớp NNLS 18-nguyên-tử để tránh gán sai họ nhựa.",
        "en": "Verified by Stage 5 Epistemic Ontology (50 organic & inorganic archetypes: {label}) — 18-atom NNLS suppressed to prevent family misassignment.",
        "ja": "Stage 5 エピステミックオントロジー（有機・無機 50 原型: {label}）により検証済み — 樹脂系統の誤判定を防ぐため 18 基底 NNLS 表を非表示化。",
        "zh": "已通过 Stage 5 认知本体（50 种有机/无机原型：{label}）验证 — 已抑制 18 原子 NNLS 拟合以避免聚合物族误判。",
    },
    "r8d.single.no_comp": {
        "vi": "Không có thành phần vượt ngưỡng tin cậy (hoặc bị khóa an toàn chống đoán sai).",
        "en": "No component exceeded confidence gate (or safety abstention engaged).",
        "ja": "信頼閾値を超えた成分はありません（または誤判定防止のため保留中）。",
        "zh": "无组分超过置信阈值（或已触发安全拒识锁定）。",
    },
    "r8d.single.clean_opt": {
        "vi": "Phổ sạch quang học, không ghi nhận lỗi đo nghiêm trọng.",
        "en": "Optically clean spectrum; no severe measurement artifacts detected.",
        "ja": "光学的に良好なスペクトルです。重大な測定アーチファクトは検出されませんでした。",
        "zh": "光谱光学质量良好，未检测到严重测量伪影。",
    },
    "r8d.single.no_micro": {
        "vi": "Không ghi nhận đỉnh phụ Far-IR / khoáng O–H bổ sung.",
        "en": "No additional Far-IR or mineral O–H bands observed.",
        "ja": "追加の遠赤外 (Far-IR) または鉱物 O–H バンドは検出されませんでした。",
        "zh": "未检测到额外的远红外 (Far-IR) 或矿物 O–H 特征峰。",
    },
    "r8d.single.forensics_box": {"vi": "Pháp y Tệp đo OPUS & Đánh chặn Bẫy", "en": "OPUS Forensics & Trap Interception", "ja": "OPUS ファイル監査・測定トラップ検出", "zh": "OPUS 测量取证与陷阱拦截"},
    "r8d.single.micro_box": {"vi": "Vi cấu trúc Toàn phổ (500–3800 cm⁻¹)", "en": "Full-Spectrum Microstructure (500–3800 cm⁻¹)", "ja": "全波数微細構造 (500–3800 cm⁻¹)", "zh": "全波段微结构特征 (500–3800 cm⁻¹)"},
    "r8d.single.sec4": {
        "vi": "4. Giao thức Chuyên gia Tự kiểm chứng 4 tầng & Tách phổ Tổ hợp (Stage 5 — v1.0.0)",
        "en": "4. Stage 5 4-Tier Self-Falsifying Epistemic Protocol & Composite Peeling (v1.0.0)",
        "ja": "4. Stage 5 四重自己反証エキスパートプロトコル＆複合分離 (v1.0.0)",
        "zh": "4. Stage 5 四重自证伪专家协议与多组分剥离 (v1.0.0)",
    },
    "r8d.single.rel_oof": {"vi": "Độ tin cậy hiệu chuẩn OOF:", "en": "OOF Calibrated Reliability:", "ja": "OOF 校正信頼度:", "zh": "OOF 校准可靠度:"},
    "r8d.single.frag": {"vi": "Độ mong manh (Fragility):", "en": "Fragility Score:", "ja": "脆弱性スコア:", "zh": "脆弱度 (Fragility):"},
    "r8d.single.abstain": {"vi": "Từ chối chốt hẹp:", "en": "Narrow Verdict Abstained:", "ja": "狭義確定保留:", "zh": "窄结论拒识:"},
    "r8d.single.self_err": {
        "vi": "TỰ PHÁT HIỆN MÂU THUẪN NỘI TẠI: Hệ thống đã chặn kết luận sai lệch giữa động cơ giải trộn và vật lý tiên đề.",
        "en": "SELF-ERROR DETECTED: Cross-engine contradiction between unmixer and first-principles axioms intercepted.",
        "ja": "自己矛盾を検出: 分離エンジンと第一原理公理間の不整合を検知し誤判定をブロックしました。",
        "zh": "检测到内部自相矛盾：系统已拦截解混引擎与第一性原理公理之间的冲突结论。",
    },
    "r8d.single.pvc_cut": {
        "vi": "CẢNH BÁO GIỚI HẠN ĐẦU DÒ MCT ≥ 650 cm⁻¹ (PVC HÓA DẺO): Vùng C–Cl đặc trưng (605–645 cm⁻¹) bị cắt ngoài dải đo. Khuyến nghị đo bổ sung DTGS xuống 400 cm⁻¹ hoặc lau bề mặt bằng hexane/methanol để lộ lõi PVC.",
        "en": "MCT ≥ 650 cm⁻¹ DETECTOR CUTOFF ALERT (PLASTICIZED PVC): Diagnostic C–Cl band (605–645 cm⁻¹) is truncated. Re-measure with DTGS to 400 cm⁻¹ or wipe surface with hexane/methanol to expose the PVC core.",
        "ja": "MCT ≥ 650 cm⁻¹ 検出器カットオフ警告（可塑化 PVC）: 診断用 C–Cl バンド (605–645 cm⁻¹) が測定範囲外です。DTGS 検出器で 400 cm⁻¹ まで再測定するか、ヘキサン/メタノールで表面を拭いて PVC コアを露出させてください。",
        "zh": "MCT ≥ 650 cm⁻¹ 检测器截止警报（增塑 PVC）：特征 C–Cl 峰 (605–645 cm⁻¹) 超出测量范围。建议改用 DTGS 测至 400 cm⁻¹，或用正己烷/甲醇擦拭表面以暴露 PVC 基体。",
    },
    "r8d.single.kk_banner": {
        "vi": "TỰ ĐỘNG GIẢI MÉO PHA KRAMERS–KRONIG (AUTO-KK SHADOW): Đã tự động xoay pha Hilbert φ = {phi:+.1f}°, triệt tiêu {neg:.1f}% cánh âm tán sắc. Trần kết luận khóa ở T3_POLYMER_FAMILY — khuyến nghị đo xác nhận bằng tinh thể Ge ATR (n=4.0).",
        "en": "AUTO-KK SHADOW PHASE RECOVERY: Applied Hilbert rotation φ = {phi:+.1f}°, suppressing {neg:.1f}% dispersive negative lobes. Verdict capped at T3_POLYMER_FAMILY — confirm with Ge ATR (n=4.0).",
        "ja": "自動 Kramers–Kronig 位相回復 (AUTO-KK SHADOW): ヒルベルト位相回転 φ = {phi:+.1f}° を適用し、分散負ローブを {neg:.1f}% 低減しました。判定上限は T3_POLYMER_FAMILY に制限されます（Ge ATR n=4.0 での確認を推奨）。",
        "zh": "自动 Kramers–Kronig 相位恢复 (AUTO-KK SHADOW)：已应用希尔伯特相位旋转 φ = {phi:+.1f}°，抑制了 {neg:.1f}% 的色散负瓣。结论上限锁定为 T3_POLYMER_FAMILY — 建议使用 Ge ATR (n=4.0) 复测确认。",
    },
    "r8d.single.comp_peel": {
        "vi": "Tách phổ Tổ hợp {n} thành phần (Stage 5.2B Orthogonal Peeling): {names} (phủ đỉnh chung {cov:.0f}%, triệt tiêu {peeled} đỉnh dư).",
        "en": "Stage 5.2B {n}-Component Orthogonal Composite Peeling: {names} (joint peak coverage {cov:.0f}%, resolved {peeled} residual bands).",
        "ja": "Stage 5.2B {n}成分直交複合分離: {names}（結合ピーク被覆率 {cov:.0f}%、残差ピーク {peeled} 本を解消）。",
        "zh": "Stage 5.2B {n}组分正交复合剥离：{names}（联合峰覆盖率 {cov:.0f}%，消解 {peeled} 个残余峰）。",
    },
    "r8d.single.scope": {"vi": "Phạm vi & Giải thích:", "en": "Scope & Rationale:", "ja": "適用範囲と根拠:", "zh": "适用范围与解释:"},
    "r8d.single.th_tier": {"vi": "Tầng Tự phản chứng", "en": "Falsification Check", "ja": "反証チェック項目", "zh": "自证伪检验层"},
    "r8d.single.th_stat": {"vi": "Trạng thái", "en": "Status", "ja": "状態", "zh": "状态"},
    "r8d.single.th_ev": {"vi": "Chứng cứ Vật lý", "en": "Physical Evidence", "ja": "物理的根拠", "zh": "物理证据"},
    "r8d.single.elim_box": {"vi": "Đã loại vì Số đo (Popperian Elimination)", "en": "Popperian Elimination (Ruled Out)", "ja": "ポパー的反証により除外された候補", "zh": "波普尔证伪排除的近邻候选"},
    "r8d.single.no_elim": {"vi": "Không có đối thủ cận kề bị loại trừ đặc biệt.", "en": "No close sibling species specifically ruled out.", "ja": "特に除外された近縁候補はありません。", "zh": "无特别排除的近邻物种。"},
    "r8d.single.next_box": {"vi": "Vùng mù Đầu đo & Bước kiểm chứng tiếp theo", "en": "Blind Spots & Next Verification Steps", "ja": "測定盲点および次の検証ステップ", "zh": "检测盲区与下一步验证建议"},
    "r8d.single.no_bs": {"vi": "Không ghi nhận vùng mù quang học che đỉnh bắt buộc.", "en": "No optical blind spots masking mandatory bands.", "ja": "必須ピークを遮蔽する光学盲点はありません。", "zh": "未发现遮蔽必选特征峰的光学盲区。"},

    # Subtract mode
    "r8d.sub.sec1": {"vi": "1. Kết quả Tách Phổ Keo / Nền Chuẩn & Định danh Dị vật R", "en": "1. Matrix Subtraction & Residual Contaminant R Identification", "ja": "1. 基材スペクトル差引および異物残差 R の同定結果", "zh": "1. 胶黏剂/基材光谱差减与异物残余 R 鉴定结果"},
    "r8d.sub.res_lbl": {"vi": "Dị vật sau khi tách nền:", "en": "Extracted Residual Contaminant:", "ja": "差引後の残差異物:", "zh": "差减后残余异物："},
    "r8d.sub.alpha": {"vi": "α tối ưu =", "en": "Optimal α =", "ja": "最適 α =", "zh": "最优 α ="},
    "r8d.sub.shift": {"vi": "Dịch δ =", "en": "Shift δ =", "ja": "シフト δ =", "zh": "位移 δ ="},
    "r8d.sub.removed": {"vi": "Loại nền:", "en": "Matrix Removed:", "ja": "基材除去率:", "zh": "背景去除率:"},
    "r8d.sub.snr": {"vi": "SNR phần dư:", "en": "Residual SNR:", "ja": "残差 SNR:", "zh": "残余信噪比:"},
    "r8d.sub.oversub": {"vi": "Trừ quá tay:", "en": "Over-subtraction:", "ja": "過差引警告:", "zh": "过减警告:"},
    "r8d.sub.sec2": {"vi": "2. Biểu đồ Tách Phổ (Mẫu A, Keo α·B và Phần dư Dị vật R)", "en": "2. Spectral Subtraction Chart (Sample A, Scaled Reference α·B, Residual R)", "ja": "2. スペクトル差引チャート（試料 A・基準 α·B・異物残差 R）", "zh": "2. 光谱差减图（样品 A、缩放基准 α·B 与异物残余 R）"},
    "r8d.sub.leg_a": {"vi": "Mẫu hỗn hợp A ({name})", "en": "Mixture Sample A ({name})", "ja": "混合試料 A ({name})", "zh": "混合样品 A ({name})"},
    "r8d.sub.leg_b": {"vi": "Keo/Nền α·B ({name})", "en": "Adhesive/Matrix α·B ({name})", "ja": "接着剤・基材 α·B ({name})", "zh": "胶黏剂/基材 α·B ({name})"},
    "r8d.sub.leg_r": {"vi": "Phổ Dị vật Phần dư R = A − α·B", "en": "Residual Contaminant Spectrum R = A − α·B", "ja": "異物残差スペクトル R = A − α·B", "zh": "异物残余光谱 R = A − α·B"},
    "r8d.sub.sec3": {"vi": "3. Các Đỉnh Đặc trưng của Dị vật R", "en": "3. Diagnostic Residual Peaks of R", "ja": "3. 異物残差 R の主要特徴ピーク", "zh": "3. 异物残余 R 的主要特征峰"},
    "r8d.sub.no_pks": {"vi": "Không có đỉnh dị vật nổi bật.", "en": "No prominent residual peaks.", "ja": "顕著な残差ピークはありません。", "zh": "无显著残余异物峰。"},
    "r8d.sub.th_wn": {"vi": "Số sóng (cm⁻¹)", "en": "Wavenumber (cm⁻¹)", "ja": "波数 (cm⁻¹)", "zh": "波数 (cm⁻¹)"},
    "r8d.sub.th_int": {"vi": "Cường độ", "en": "Intensity", "ja": "強度", "zh": "强度"},
    "r8d.sub.th_hint": {"vi": "Giải mã hóa học", "en": "Chemical Assignment", "ja": "化学帰属・推定", "zh": "化学归属与提示"},

    # Compare mode
    "r8d.cmp.sec1": {"vi": "1. So sánh Thủ công 2 Phổ & Phân tầng Chiều sâu (Không kết luận lô)", "en": "1. Manual Two-Spectrum Comparison & Depth Stratigraphy (Not a Lot Verdict)", "ja": "1. 2スペクトル手動比較および深さ方向プロファイリング（ロット判定対象外）", "zh": "1. 双谱手动比对与深度分层分析（非批次判定）"},
    "r8d.cmp.d1": {"vi": "Đạo hàm bậc 1:", "en": "1st-Deriv Corr:", "ja": "1次微分相関:", "zh": "一阶导相关性:"},
    "r8d.cmp.fp": {"vi": "Vân tay:", "en": "Fingerprint:", "ja": "指紋領域:", "zh": "指纹区:"},
    "r8d.cmp.drift_box": {"vi": "Ghi chú Chênh lệch 2 Phổ & Vi cấu trúc (So sánh thủ công)", "en": "Two-Spectrum Difference & Microstructure Notes (Manual Inspection)", "ja": "2スペクトル差分・微細構造メモ（手動比較）", "zh": "双谱差异与微结构说明（手动比对）"},
    "r8d.cmp.no_drift": {"vi": "Không phát hiện sai lệch trạng thái quy trình (đóng rắn / sáp / lão hóa / kết tinh).", "en": "No process-state drift detected (cure / wax bloom / aging / crystallinity).", "ja": "工程状態ドリフト（硬化度・ワックス・酸化・結晶化）は検出されませんでした。", "zh": "未检测到工艺状态漂移（固化/析蜡/老化/结晶度）。"},
    "r8d.cmp.sec2": {"vi": "2. Biểu đồ Chồng phổ & Hiệu phổ (A − B)", "en": "2. Spectral Overlay & Difference Curve (A − B)", "ja": "2. スペクトル重ね合わせ＆差スペクトル (A − B)", "zh": "2. 光谱叠加与差谱图 (A − B)"},
    "r8d.cmp.leg_a": {"vi": "Mẫu A: {lbl} ({mod})", "en": "Sample A: {lbl} ({mod})", "ja": "試料 A: {lbl} ({mod})", "zh": "样品 A: {lbl} ({mod})"},
    "r8d.cmp.leg_b": {"vi": "Mẫu B: {lbl} ({mod})", "en": "Sample B: {lbl} ({mod})", "ja": "試料 B: {lbl} ({mod})", "zh": "样品 B: {lbl} ({mod})"},
    "r8d.cmp.leg_d": {"vi": "Hiệu phổ (A − B)", "en": "Difference (A − B)", "ja": "差スペクトル (A − B)", "zh": "差谱 (A − B)"},
    "r8d.cmp.sec3": {"vi": "3. Đỉnh Chênh lệch Hóa học (+A vs +B)", "en": "3. Chemical Divergence Peaks (+A vs +B)", "ja": "3. 化学成分差分ピーク (+A vs +B)", "zh": "3. 化学差异峰 (+A vs +B)"},
    "r8d.cmp.ex_a": {"vi": "Vượt trội ở A (+A)", "en": "Excess in A (+A)", "ja": "A で過剰なピーク (+A)", "zh": "A 中偏高特征峰 (+A)"},
    "r8d.cmp.ex_b": {"vi": "Vượt trội ở B (+B)", "en": "Excess in B (+B)", "ja": "B で過剰なピーク (+B)", "zh": "B 中偏高特征峰 (+B)"},
    "r8d.cmp.none": {"vi": "Không có", "en": "None", "ja": "なし", "zh": "无"},
    "r8d.cmp.meaning": {"vi": "Ý nghĩa", "en": "Assignment", "ja": "帰属", "zh": "化学意义"},

    # KK mode
    "r8d.kk.sec1": {"vi": "1. Kết quả Giải méo pha Kramers–Kronig & Tái định danh", "en": "1. Kramers–Kronig Phase Recovery & Re-Identification", "ja": "1. Kramers–Kronig 位相回復および再同定結果", "zh": "1. Kramers–Kronig 相位恢复与重鉴定结果"},
    "r8d.kk.ident": {"vi": "Định danh sau giải méo:", "en": "Post-Recovery Identification:", "ja": "位相回復後の同定結果:", "zh": "校正后鉴定结果："},
    "r8d.kk.phi": {"vi": "Góc pha φ*:", "en": "Phase φ*:", "ja": "位相角 φ*:", "zh": "最优相位角 φ*:"},
    "r8d.kk.neg": {"vi": "Giảm cánh âm tán sắc:", "en": "Negative Lobe Reduction:", "ja": "負ローブ低減率:", "zh": "负瓣抑制率:"},
    "r8d.kk.shift": {"vi": "Khôi phục dịch đỉnh:", "en": "Peak Shift Restored:", "ja": "ピークシフト復元:", "zh": "峰位恢复:"},
    "r8d.kk.r2": {"vi": "R² sau giải méo:", "en": "Post-Recovery R²:", "ja": "回復後 R²:", "zh": "恢复后 R²:"},
    "r8d.kk.sec2": {"vi": "2. Biểu đồ Trước & Sau Giải méo pha Kramers–Kronig", "en": "2. Before vs. After Kramers–Kronig Phase Recovery", "ja": "2. Kramers–Kronig 位相回復 前後スペクトル比較", "zh": "2. Kramers–Kronig 相位恢复前后对比图"},
    "r8d.kk.leg_b": {"vi": "Phổ đo bị méo tán sắc (Trước KK)", "en": "Dispersive distorted spectrum (Before KK)", "ja": "分散歪みスペクトル（KK 補正前）", "zh": "色散畸变实测谱（KK 校正前）"},
    "r8d.kk.leg_a": {"vi": "Phổ hấp thụ thuần sau xoay pha φ={phi:+.1f}°", "en": "Recovered pure absorbance (φ={phi:+.1f}°)", "ja": "位相回転後の純吸収スペクトル (φ={phi:+.1f}°)", "zh": "相位旋转后纯吸收谱 (φ={phi:+.1f}°)"},

    # MCR mode
    "r8d.mcr.sec1": {"vi": "1. Tổng quan Tách mù Đa điểm MCR-ALS (Không cần phổ keo gốc)", "en": "1. Blind Multi-Point MCR-ALS Overview (Reference-Free)", "ja": "1. 多点ブラインド MCR-ALS 分離概要（標準スペクトル不要）", "zh": "1. 多点盲分离 MCR-ALS 总览（无需纯胶标准谱）"},
    "r8d.mcr.main": {"vi": "Tách {nc} cấu tử thuần từ {ns} điểm đo", "en": "Resolved {nc} pure components from {ns} spatial spots", "ja": "{ns} 測定点から {nc} 純粋成分を分離", "zh": "从 {ns} 个空间测点盲分离出 {nc} 个纯组分"},
    "r8d.mcr.r2": {"vi": "R² giải thích toàn ma trận:", "en": "Matrix Explained R²:", "ja": "全体行列寄与率 R²:", "zh": "全局矩阵解释度 R²:"},
    "r8d.mcr.risk": {"vi": "Rủi ro xoay nghiệm:", "en": "Rotational Ambiguity Risk:", "ja": "回転曖昧性リスク:", "zh": "旋转模糊风险:"},
    "r8d.mcr.sec2": {"vi": "2. Phổ Thuần của từng Cấu tử được Tách mù (Pure Spectra S)", "en": "2. Unmixed Pure Component Spectra (S)", "ja": "2. 分離された各成分の純粋スペクトル (S)", "zh": "2. 盲分离各纯组分光谱 (S)"},
    "r8d.mcr.comp": {"vi": "Cấu tử C{idx}: {lbl}", "en": "Component C{idx}: {lbl}", "ja": "成分 C{idx}: {lbl}", "zh": "组分 C{idx}: {lbl}"},
    "r8d.mcr.sec3": {"vi": "3. Phân bố Tỷ lệ Cấu tử theo từng Điểm đo (Concentration Map C)", "en": "3. Spatial Concentration Profile Across Spots (C)", "ja": "3. 測定点ごとの成分濃度分布 (Concentration Map C)", "zh": "3. 各空间测点组分浓度分布 (Concentration Map C)"},
    "r8d.mcr.spot": {"vi": "Điểm đo (Spot)", "en": "Spot", "ja": "測定点 (Spot)", "zh": "测点 (Spot)"},

    # ---------------- CLI formatters ----------------
    "cli.modality": {"vi": "Đầu đo", "en": "Modality", "ja": "測定法", "zh": "测量模式"},
    "cli.range": {"vi": "Dải số sóng", "en": "Range", "ja": "波数範囲", "zh": "波数范围"},
    "cli.decision": {"vi": "Kết luận", "en": "Decision", "ja": "判定", "zh": "判定"},
    "cli.residual": {"vi": "Phần dư", "en": "Residual", "ja": "残差", "zh": "残余"},
    "cli.plain_label": {"vi": "Tên công nghiệp", "en": "Industrial Name", "ja": "工業名称", "zh": "工业名称"},
    "cli.families": {"vi": "Họ vật liệu (Cấp 2)", "en": "Level 2 Families", "ja": "材料系統 (Level 2)", "zh": "材料大类 (Level 2)"},
    "cli.components": {"vi": "Thành phần tách phổ", "en": "Unmixed Components", "ja": "分離成分", "zh": "解混组分"},
    "cli.abstention": {"vi": "Cảnh báo / Từ chối chốt", "en": "Abstention / Alert", "ja": "保留・警告", "zh": "拒识 / 警报"},
    "cli.far_ir_warn": {
        "vi": "Cảnh báo: Tín hiệu tăng mạnh gần biên thấp của đầu dò — nghi ngờ oxit/muối vô cơ dưới vùng cắt.",
        "en": "Warning: Strong edge rise near lower detector cutoff — suspect inorganic oxide/salt below cutoff.",
        "ja": "警告: 低波数カットオフ付近で強い立ち上がりを検出 — カットオフ以下の無機酸化物・塩の可能性があります。",
        "zh": "警告：低波数截止边缘吸收急剧上升 — 疑似存在截止波数以下的无机氧化物或盐类。",
    },
    "cli.axioms_lbl": {"vi": "Tiên đề Hóa–Lý", "en": "Axioms", "ja": "物理化学公理", "zh": "物理化学公理"},
}

_VERDICT_TIER_LABELS: dict[str, dict[str, str]] = {
    "T4_EXACT_SPECIES": {
        "vi": "T4: Định danh Loài Chính xác (Xác chứng Popperian 4 tầng)",
        "en": "T4: Exact Species Identification (4-Way Popperian Verified)",
        "ja": "T4: 精密物質同定（4重ポパー反証検証済み）",
        "zh": "T4: 精确物种鉴定（通过四重波普尔证伪验证）",
    },
    "T3_POLYMER_FAMILY": {
        "vi": "T3: Định danh Họ Vật liệu (Khóa trần an toàn trước vùng mù / nhiễu)",
        "en": "T3: Polymer / Material Family (Safety-Capped)",
        "ja": "T3: ポリマー・材料系統同定（安全上限適用）",
        "zh": "T3: 聚合物/材料族鉴定（安全上限锁定）",
    },
    "T3_COMPOSITE_BLEND": {
        "vi": "T3: Hỗn hợp / Vật liệu Tổ hợp Đa thành phần (Stage 5.2B)",
        "en": "T3: Multi-Component Composite / Blend (Stage 5.2B)",
        "ja": "T3: 多成分複合材料・ブレンド (Stage 5.2B)",
        "zh": "T3: 多组分复合材料/共混物 (Stage 5.2B)",
    },
    "T2_CHEMICAL_SUBCLASS": {
        "vi": "T2: Phân lớp Nhóm chức Hóa học (Chưa đủ chứng cứ chốt loài hẹp)",
        "en": "T2: Chemical Subclass Only (Insufficient Evidence for Narrow Species)",
        "ja": "T2: 化学サブクラス推定（特定種の断定には根拠不足）",
        "zh": "T2: 化学亚类推断（不足以锁定单一物种）",
    },
    "T1_DE_NOVO_STRUCTURAL_SKETCH": {
        "vi": "T1: Phác thảo Cấu trúc De Novo (Chất lạ ngoài tập chuẩn OOD)",
        "en": "T1: De Novo Structural Sketch (Out-of-Distribution Chemistry)",
        "ja": "T1: De Novo 構造スケッチ（未知 OOD 化学種）",
        "zh": "T1: De Novo 从头结构草图（库外 OOD 新物质）",
    },
    "T0_ABSTAIN_INSUFFICIENT_EVIDENCE": {
        "vi": "T0: Từ chối Kết luận (Tín hiệu không đạt chuẩn / SNR thấp / Phẳng)",
        "en": "T0: Abstain — Insufficient Physical Evidence (Low SNR / Flat / Corrupted)",
        "ja": "T0: 判定保留 — 物理的根拠不足（低 SNR・平坦・破損スペクトル）",
        "zh": "T0: 拒绝判定 — 物理证据不足（低信噪比 / 平坦 / 畸变）",
    },
}

_FALSIFICATION_TITLES: dict[str, dict[str, str]] = {
    "F1_MODUS_TOLLENS": {
        "vi": "F1: Đối chứng Bắt buộc & Vùng Cấm (Modus Tollens)",
        "en": "F1: Mandatory & Forbidden Bands (Modus Tollens)",
        "ja": "F1: 必須・禁止バンド反証 (Modus Tollens)",
        "zh": "F1: 必选峰与禁戒峰反证 (Modus Tollens)",
    },
    "F2_RESIDUAL_OPENNESS": {
        "vi": "F2: Kiểm tra Đỉnh Dư Mở (Residual Openness)",
        "en": "F2: Unexplained Residual Peaks (Open-Set Guard)",
        "ja": "F2: 未説明残差ピーク検査 (Open-Set Guard)",
        "zh": "F2: 未解释残余峰检查（开放集防线）",
    },
    "F3_PERTURBATION_STABILITY": {
        "vi": "F3: Độ bền Nhiễu loạn & Cắt bỏ đỉnh (Fragility)",
        "en": "F3: Perturbation & Ablation Stability",
        "ja": "F3: 摂動・アブレーション安定性",
        "zh": "F3: 扰动与消融稳定性检验",
    },
    "F4_CROSS_ENGINE_CONSISTENCY": {
        "vi": "F4: Nhất quán Đa tầng (Stage 5 vs NNLS vs Tiên đề)",
        "en": "F4: Cross-Engine Consistency (Stage 5 vs NNLS vs Axioms)",
        "ja": "F4: エンジン間整合性（Stage 5 vs NNLS vs 公理）",
        "zh": "F4: 跨引擎一致性（Stage 5 vs NNLS vs 公理）",
    },
}

_FAMILY_NAMES: dict[str, dict[str, str]] = {
    "polycarbonate": {"vi": "Nhựa Polycarbonate (PC)", "en": "Polycarbonate (PC)", "ja": "ポリカーボネート (PC)", "zh": "聚碳酸酯 (PC)"},
    "polyimide": {"vi": "Nhựa Polyimide (PI / PEI / Kapton)", "en": "Polyimide (PI / PEI / Kapton)", "ja": "ポリイミド (PI / PEI / Kapton)", "zh": "聚酰亚胺 (PI / PEI / Kapton)"},
    "polyester": {"vi": "Nhựa Polyester (PET / PBT / PEN)", "en": "Aromatic Polyester (PET / PBT / PEN)", "ja": "ポリエステル (PET / PBT / PEN)", "zh": "聚酯 (PET / PBT / PEN)"},
    "acrylic": {"vi": "Nhựa Acrylic / PMMA / Keo SGA", "en": "Acrylic / Methacrylate (PMMA / SGA)", "ja": "アクリル樹脂 / PMMA / SGA 接着剤", "zh": "丙烯酸树脂 / PMMA / SGA 结构胶"},
    "polyurethane": {"vi": "Nhựa Polyurethane (PU / TPU)", "en": "Polyurethane (PU / TPU)", "ja": "ポリウレタン (PU / TPU)", "zh": "聚氨酯 (PU / TPU)"},
    "polyamide": {"vi": "Nhựa Polyamide / Nylon (PA)", "en": "Polyamide / Nylon (PA)", "ja": "ポリアミド / ナイロン (PA)", "zh": "聚酰胺 / 尼龙 (PA)"},
    "epoxy_phenolic": {"vi": "Keo Epoxy / Nhựa Phenolic", "en": "Epoxy / Phenolic Resin", "ja": "エポキシ / フェノール樹脂", "zh": "环氧树脂 / 酚醛树脂"},
    "polysulfone": {"vi": "Nhựa Polysulfone (PSU / PES)", "en": "Polysulfone (PSU / PES)", "ja": "ポリスルホン (PSU / PES)", "zh": "聚砜 (PSU / PES)"},
    "polyolefin": {"vi": "Nhựa Polyolefin (PE / PP / Sáp)", "en": "Polyolefin (PE / PP / Paraffin Wax)", "ja": "ポリオレフィン (PE / PP / ワックス)", "zh": "聚烯烃 (PE / PP / 石蜡)"},
    "styrenic": {"vi": "Nhựa Styrenic (PS / ABS / SAN)", "en": "Styrenic Polymer (PS / ABS / SAN)", "ja": "スチレン系樹脂 (PS / ABS / SAN)", "zh": "苯乙烯类塑料 (PS / ABS / SAN)"},
    "elastomer_diene": {"vi": "Cao su Diene (SBS / NBR / SBR)", "en": "Diene Elastomer (SBS / NBR / SBR)", "ja": "ジエン系エラストマー (SBS / NBR / SBR)", "zh": "二烯类弹性体 (SBS / NBR / SBR)"},
    "pvc_vinyl": {"vi": "Nhựa PVC (Polyvinyl Chloride)", "en": "PVC (Polyvinyl Chloride)", "ja": "ポリ塩化ビニル (PVC)", "zh": "聚氯乙烯 (PVC)"},
    "pva_pvoh": {"vi": "Nhựa PVA / PVOH", "en": "Polyvinyl Alcohol (PVA / PVOH)", "ja": "ポリビニルアルコール (PVA / PVOH)", "zh": "聚乙烯醇 (PVA / PVOH)"},
    "pvac_eva": {"vi": "Keo PVAc / Nhựa EVA", "en": "PVAc / EVA Copolymer", "ja": "酢酸ビニル樹脂 (PVAc / EVA)", "zh": "聚醋酸乙烯酯 / EVA (PVAc / EVA)"},
    "fluoropolymer": {"vi": "Nhựa Fluoropolymer (PTFE / Teflon / PVDF)", "en": "Fluoropolymer (PTFE / PVDF)", "ja": "フッ素樹脂 (PTFE / テフロン / PVDF)", "zh": "含氟聚合物 (PTFE / 特氟龙 / PVDF)"},
    "silicone_pdms": {"vi": "Dầu / Cao su Silicone (PDMS)", "en": "Silicone / Siloxane (PDMS)", "ja": "シリコーン / シロキサン (PDMS)", "zh": "硅油 / 硅橡胶 (PDMS)"},
    "inorganic_bicarbonate": {"vi": "Muối Bicacbonat Vô cơ (NaHCO₃)", "en": "Inorganic Bicarbonate (NaHCO₃)", "ja": "無機炭酸水素塩 (NaHCO₃)", "zh": "无机碳酸氢盐 (NaHCO₃)"},
    "carbonate_caco3": {"vi": "Khoáng Cacbonat (CaCO₃ / Calcite)", "en": "Carbonate Mineral (CaCO₃ / Calcite)", "ja": "炭酸塩鉱物 (CaCO₃ / 炭酸カルシウム)", "zh": "碳酸盐矿物 (CaCO₃ / 碳酸钙)"},
    "inorganic_sulfate": {"vi": "Khoáng Sunfat Vô cơ (BaSO₄ / CaSO₄)", "en": "Inorganic Sulfate (BaSO₄ / CaSO₄)", "ja": "無機硫酸塩 (BaSO₄ / 石膏 CaSO₄)", "zh": "无机硫酸盐 (BaSO₄ / 石膏 CaSO₄)"},
    "inorganic_phosphate": {"vi": "Khoáng Phốt-phát Vô cơ (Apatite)", "en": "Inorganic Phosphate (Apatite)", "ja": "無機リン酸塩 (アパタイト)", "zh": "无机磷酸盐 (磷灰石)"},
    "inorganic_nitrate": {"vi": "Muối Nitrat Vô cơ (NaNO₃ / KNO₃)", "en": "Inorganic Nitrate (NaNO₃ / KNO₃)", "ja": "無機硝酸塩 (NaNO₃ / KNO₃)", "zh": "无机硝酸盐 (NaNO₃ / KNO₃)"},
    "silicate_mineral": {"vi": "Khoáng Silicat (Talc / Mica / Silica / Thủy tinh)", "en": "Silicate Mineral (Talc / Mica / Silica)", "ja": "ケイ酸塩鉱物 (タルク / マイカ / シリカ)", "zh": "硅酸盐矿物 (滑石粉 / 云母 / 二氧化硅)"},
    "alumina_hydroxide": {"vi": "Hydroxit Kim loại Chống cháy (ATH / MDH)", "en": "Metal Hydroxide Flame Retardant (ATH / MDH)", "ja": "金属水酸化物難燃剤 (ATH / MDH)", "zh": "金属氢氧化物阻燃剂 (ATH / MDH)"},
    "alumina_oxide": {"vi": "Oxit Nhôm (Al₂O₃)", "en": "Aluminum Oxide (Al₂O₃)", "ja": "酸化アルミニウム (Al₂O₃)", "zh": "氧化铝 (Al₂O₃)"},
    "inorganic_oxide": {"vi": "Oxit Kim loại Vô cơ (TiO₂ / Fe₂O₃)", "en": "Inorganic Metal Oxide (TiO₂ / Fe₂O₃)", "ja": "無機金属酸化物 (TiO₂ / Fe₂O₃)", "zh": "无机金属氧化物 (TiO₂ / Fe₂O₃)"},
    "cellulose_fiber": {"vi": "Sợi Cellulose / Giấy / Bông / Tinh bột", "en": "Cellulose / Paper / Cotton / Starch", "ja": "セルロース繊維 / 紙 / 綿 / デンプン", "zh": "纤维素 / 纸屑 / 棉纤维 / 淀粉"},
    "lipid_oil": {"vi": "Dầu mỡ / Lipid / Triglyceride", "en": "Lipid / Triglyceride / Oil", "ja": "脂質・油脂・トリグリセリド", "zh": "脂质 / 动植物油脂 / 甘油三酯"},
    "metal_carboxylate": {"vi": "Muối Axit béo Kim loại (Stearate)", "en": "Metal Carboxylate / Stearate Soap", "ja": "金属石鹸 / ステアリン酸塩", "zh": "金属羧酸盐 / 硬脂酸盐"},
    "biological_protein": {"vi": "Protein Sinh học (Da / Tóc / Nấm mốc)", "en": "Biological Protein (Skin / Hair / Mold)", "ja": "生体タンパク質（皮膚片・毛髪・カビ）", "zh": "生物蛋白（皮屑 / 毛发 / 霉菌）"},
    "phthalate_plasticizer": {"vi": "Chất hóa dẻo Phthalate (DOP / DEHP)", "en": "Phthalate Plasticizer (DOP / DEHP)", "ja": "フタル酸エステル系可塑剤 (DOP / DEHP)", "zh": "邻苯二甲酸酯增塑剂 (DOP / DEHP)"},
}


def t(key: str, lang: str = "vi", **kwargs: Any) -> str:
    """Lookup localized UI/report/CLI string with graceful fallback to English then Vietnamese."""
    l = normalize_lang(lang)
    entry = _TRANSLATIONS.get(key)
    if entry is None:
        return key
    tpl = entry.get(l) or entry.get("en") or entry.get("vi") or key
    if kwargs:
        try:
            return tpl.format(**kwargs)
        except Exception:
            return tpl
    return tpl


def localize_verdict_tier(tier: str, lang: str = "vi") -> str:
    """Return localized human-readable title for a Stage 5 verdict tier."""
    l = normalize_lang(lang)
    entry = _VERDICT_TIER_LABELS.get(tier)
    if entry is None:
        return tier
    return entry.get(l) or entry.get("en") or entry.get("vi") or tier


def localize_falsification_title(check_id: str, lang: str = "vi", fallback: str = "") -> str:
    """Return localized title for a Stage 5 falsification check (F1-F4)."""
    l = normalize_lang(lang)
    entry = _FALSIFICATION_TITLES.get(check_id)
    if entry is None:
        return fallback or check_id
    return entry.get(l) or entry.get("en") or entry.get("vi") or fallback or check_id


def localize_family_name(
    family_id: str | None,
    *,
    lang: str = "vi",
    fallback_en: str = "",
    fallback_vi: str = "",
) -> str:
    """Return localized polymer/mineral family display name for any ontology family_id."""
    l = normalize_lang(lang)
    fid = (family_id or "").strip()
    if "+" in fid:
        parts = [
            localize_family_name(p.strip(), lang=l, fallback_en=p.strip(), fallback_vi=p.strip())
            for p in fid.split("+") if p.strip()
        ]
        return " + ".join(parts)
    entry = _FAMILY_NAMES.get(fid)
    if entry:
        return entry.get(l) or entry.get("en") or entry.get("vi") or fid
    if l == "vi":
        return fallback_vi or fallback_en or fid
    return fallback_en or fallback_vi or fid
