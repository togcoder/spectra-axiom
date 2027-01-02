"""Structured Language-Independent Diagnostic Code Registry (vi / en / ja / zh).

North Star Destination VI:
Decouples physical/epistemic reasoning logic from natural-language phrasing so every
verdict tier, falsification check, optical transform, Golden-Lot QC status, quantitative
interlock, process gauge, De Novo quarantine banner, and plant provenance advisory renders
cleanly in all 4 supported languages (`vi`, `en`, `ja`, `zh`) with zero hardcoded leakage.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from spectra_axiom.i18n import SUPPORTED_LANGUAGES, normalize_lang


_DIAGNOSTIC_CATALOG: dict[str, dict[str, str]] = {
    # --- Stage 5 Epistemic Verdict Tiers ---
    "TIER_T4_EXACT_SPECIES": {
        "vi": "Xác thực loài chính xác (T4) — vượt qua cả 4 kiểm chứng tự bác bỏ F1–F4.",
        "en": "Verified exact species (T4) — passed all 4 self-falsification checks F1–F4.",
        "ja": "厳密種同定確定 (T4) — 4つの自己反証検査 F1–F4 をすべて通過。",
        "zh": "精确物种确认 (T4) — 已通过全部 4 项自证伪检验 F1–F4。",
    },
    "TIER_T3_COMPOSITE_BLEND": {
        "vi": "Hỗn hợp / tổ hợp đa pha đã tách lớp (T3) — gồm {n_phases} pha đã kiểm chứng.",
        "en": "Verified multi-phase composite blend (T3) — resolved into {n_phases} verified phases.",
        "ja": "検証済み多相複合ブレンド (T3) — {n_phases} 相に分離確認。",
        "zh": "已验证多相复合体系 (T3) — 已解析为 {n_phases} 个已验证组分。",
    },
    "TIER_T3_POLYMER_FAMILY": {
        "vi": "Xác thực cấp họ vật liệu (T3) — chưa đủ bằng chứng phân tách loài anh em.",
        "en": "Verified material family (T3) — insufficient margin to separate sibling species.",
        "ja": "材料系統レベル確定 (T3) — 類似種を分離するための十分な証拠差が不足。",
        "zh": "材料族级确认 (T3) — 尚不足以区分相近同族亚种。",
    },
    "TIER_T2_CHEMICAL_CLASS": {
        "vi": "Nhận diện cấp lớp hóa học (T2) — khóa chốt loài do thiếu băng xác chứng hoặc trùng lấp.",
        "en": "Chemical class only (T2) — species verdict withheld due to missing bands or ambiguity.",
        "ja": "化学分類レベルのみ (T2) — 必須バンド不足または重複のため種確定を保留。",
        "zh": "仅限化学大类 (T2) — 因缺少关键峰或存在歧义，已保留物种级结论。",
    },
    "TIER_T1_FUNCTIONAL_GROUPS": {
        "vi": "Chỉ ghi nhận nhóm chức dao động (T1) — mẫu nằm ngoài bộ 68 nguyên mẫu xác chứng.",
        "en": "Functional groups only (T1) — sample lies outside the 68 verified archetypes.",
        "ja": "官能基レベルのみ (T1) — 試料は検証済み 68 原型の範囲外です。",
        "zh": "仅识别官能团 (T1) — 样品超出 68 种已验证原型范围。",
    },
    "TIER_T0_ABSTAIN_UNKNOWN": {
        "vi": "TỪ CHỐI ĐỊNH DANH (T0) — chất lượng đo hoặc chứng cứ vật lý không đủ tin cậy.",
        "en": "ABSTAINED / UNKNOWN (T0) — measurement quality or physical evidence is insufficient.",
        "ja": "同定保留・不明 (T0) — 測定品質または物理的根拠が不十分です。",
        "zh": "拒识 / 未知 (T0) — 测量质量或物理证据不足以支持鉴定。",
    },
    # --- Stage 5 Falsification Checks (F1..F4) ---
    "FALSIFY_F1_PASS": {
        "vi": "F1 (Băng bắt buộc): ĐẠT — quan sát đủ {observed}/{total} băng chẩn đoán bắt buộc.",
        "en": "F1 (Mandatory bands): PASS — observed {observed}/{total} mandatory diagnostic bands.",
        "ja": "F1（必須バンド）: 合格 — 必須診断バンド {observed}/{total} 本を確認。",
        "zh": "F1（必现特征峰）: 通过 — 检出 {observed}/{total} 个必现诊断峰。",
    },
    "FALSIFY_F1_FAIL": {
        "vi": "F1 (Băng bắt buộc): KHÔNG ĐẠT — thiếu băng bắt buộc trong vùng đo hợp lệ ({missing}).",
        "en": "F1 (Mandatory bands): FAIL — missing mandatory bands in valid window ({missing}).",
        "ja": "F1（必須バンド）: 不合格 — 有効測定域内の必須バンドが欠損 ({missing})。",
        "zh": "F1（必现特征峰）: 未通过 — 有效波段内缺失必现特征峰 ({missing})。",
    },
    "FALSIFY_F2_PASS": {
        "vi": "F2 (Băng cấm khi tinh khiết): ĐẠT — không ghi nhận băng cấm mâu thuẫn.",
        "en": "F2 (Forbidden bands): PASS — no contradictory forbidden bands detected.",
        "ja": "F2（禁止バンド）: 合格 — 矛盾する禁止バンドは検出されませんでした。",
        "zh": "F2（禁现特征峰）: 通过 — 未检出矛盾的禁现特征峰。",
    },
    "FALSIFY_F2_FAIL": {
        "vi": "F2 (Băng cấm khi tinh khiết): KHÔNG ĐẠT — phát hiện băng mâu thuẫn ({violations}).",
        "en": "F2 (Forbidden bands): FAIL — contradictory bands present ({violations}).",
        "ja": "F2（禁止バンド）: 不合格 — 矛盾するバンドを検出 ({violations})。",
        "zh": "F2（禁现特征峰）: 未通过 — 检出矛盾特征峰 ({violations})。",
    },
    "FALSIFY_F3_PASS": {
        "vi": "F3 (Đỉnh dư chưa giải thích): ĐẠT — mọi đỉnh mạnh đều được giải thích thỏa đáng.",
        "en": "F3 (Unexplained residual peaks): PASS — all strong peaks are physically accounted for.",
        "ja": "F3（未説明残差ピーク）: 合格 — すべての強ピークが物理的に説明済み。",
        "zh": "F3（未解释残余峰）: 通过 — 所有强特征峰均已获得物理解释。",
    },
    "FALSIFY_F3_FAIL": {
        "vi": "F3 (Đỉnh dư chưa giải thích): KHÔNG ĐẠT — còn đỉnh mạnh chưa giải thích ({peaks}).",
        "en": "F3 (Unexplained residual peaks): FAIL — unexplained strong peaks remain ({peaks}).",
        "ja": "F3（未説明残差ピーク）: 不合格 — 未説明の強ピークが残存 ({peaks})。",
        "zh": "F3（未解释残余峰）: 未通过 — 仍存在未解释的强特征峰 ({peaks})。",
    },
    "FALSIFY_F4_PASS": {
        "vi": "F4 (Ổn định nhiễu loạn): ĐẠT — kết luận ổn định {stability}% dưới nhiễu số sóng & đường nền.",
        "en": "F4 (Perturbation stability): PASS — verdict held {stability}% under shift & baseline noise.",
        "ja": "F4（摂動安定性）: 合格 — 波数シフト・ベースライン摂動下で {stability}% 維持。",
        "zh": "F4（扰动稳定性）: 通过 — 在波数偏移与基线扰动下稳定率达 {stability}%。",
    },
    "FALSIFY_F4_FAIL": {
        "vi": "F4 (Ổn định nhiễu loạn): CẢNH BÁO — kết luận mong manh ({stability}%), có nguy cơ đảo nhãn.",
        "en": "F4 (Perturbation stability): WARN — fragile verdict ({stability}%), risk of label flip.",
        "ja": "F4（摂動安定性）: 警告 — 判定が不安定 ({stability}%)、ラベル反転リスクあり。",
        "zh": "F4（扰动稳定性）: 警告 — 结论脆弱（{stability}%），存在标签翻转风险。",
    },
    # --- Destination II: Field-Ready Optical Physics ---
    "OPT_CLEAN_LOCKED": {
        "vi": "Khóa sạch quang học kích hoạt — không phát hiện vân Fabry–Pérot hay tán xạ Mie; giữ nguyên phổ đo.",
        "en": "Optical Cleanliness Self-Lock engaged — no Fabry–Pérot fringes or Mie scatter detected; spectrum untouched.",
        "ja": "光学クリーンロック作動 — ファブリー・ペロー干渉縞およびミー散乱なし。スペクトルを改変せず保持。",
        "zh": "光学洁净自锁已激活 — 未检出法布里-珀罗干涉条纹或米氏散射，原谱保持不变。",
    },
    "OPT_FP_DEFRINGED": {
        "vi": "Đã khử vân giao thoa Fabry–Pérot (giảm {reduction_pct}% gợn sóng); ước lượng độ dày màng d = {thickness_um} µm.",
        "en": "Fabry–Pérot interference fringes removed ({reduction_pct}% ripple reduction); estimated film thickness d = {thickness_um} µm.",
        "ja": "ファブリー・ペロー干渉縞を除去（リップル {reduction_pct}% 低減）；推定膜厚 d = {thickness_um} µm。",
        "zh": "已消除法布里-珀罗干涉条纹（波纹降低 {reduction_pct}%）；估算膜厚 d = {thickness_um} µm。",
    },
    "OPT_RMIES_CORRECTED": {
        "vi": "Đã hiệu chỉnh tán xạ Mie cộng hưởng (RMieS-EMSC, d_eff ≈ {diameter_um} µm); giảm bất đối xứng tán sắc {asym_drop}%.",
        "en": "Resonant Mie scattering corrected (RMieS-EMSC, d_eff ≈ {diameter_um} µm); dispersive asymmetry reduced by {asym_drop}%.",
        "ja": "共鳴ミー散乱を補正（RMieS-EMSC, d_eff ≈ {diameter_um} µm）；分散非対称性を {asym_drop}% 低減。",
        "zh": "已完成共振米氏散射校正（RMieS-EMSC，d_eff ≈ {diameter_um} µm）；色散不对称性降低 {asym_drop}%。",
    },
    "OPT_ATR_SUBCRITICAL_RISK": {
        "vi": "CẢNH BÁO GÓC TỚI HẠN ATR: θ = {theta_deg}° ≤ θ_c ({theta_c_deg}°) gây méo tán sắc phản xạ toàn phần suy giảm.",
        "en": "ATR CRITICAL-ANGLE WARNING: θ = {theta_deg}° ≤ θ_c ({theta_c_deg}°) risks sub-critical dispersive distortion.",
        "ja": "ATR 臨界角警告: 入射角 θ = {theta_deg}° ≤ 臨界角 θ_c ({theta_c_deg}°) のため分散歪みリスクあり。",
        "zh": "ATR 临界角警报：入射角 θ = {theta_deg}° ≤ 临界角 θ_c ({theta_c_deg}°)，存在色散畸变风险。",
    },
    "OPT_DRIFTS_RESTSTRAHLEN": {
        "vi": "Phát hiện phản xạ gương Reststrahlen trong phổ DRIFTS (chỉ số {index}); khuyến nghị pha loãng KBr 2–5 wt%.",
        "en": "DRIFTS specular Reststrahlen distortion detected (index {index}); dilute sample to 2–5 wt% in KBr.",
        "ja": "DRIFTS 正反射 Reststrahlen 歪みを検出（指標 {index}）；KBr で 2–5 wt% に希釈してください。",
        "zh": "检测到 DRIFTS 镜面反射 Reststrahlen 畸变（指数 {index}）；建议用 KBr 稀释至 2–5 wt%。",
    },
    "OPT_IRRAS_BERREMAN_SHIFT": {
        "vi": "Hiệu ứng Berreman IRRAS trên nền kim loại: đỉnh dịch TO→LO +{shift_cm1} cm⁻¹; độ dày ước lượng {thickness_nm} nm.",
        "en": "IRRAS Berreman effect on metal substrate: TO→LO peak shift +{shift_cm1} cm⁻¹; estimated film thickness {thickness_nm} nm.",
        "ja": "金属基板上の IRRAS Berreman 効果: TO→LO ピークシフト +{shift_cm1} cm⁻¹；推定膜厚 {thickness_nm} nm。",
        "zh": "金属基底 IRRAS Berreman 效应：TO→LO 峰位蓝移 +{shift_cm1} cm⁻¹；估算膜厚 {thickness_nm} nm。",
    },
    # --- Destination III: Golden-Lot Control Envelope & Trace Contaminant GLRT ---
    "LOT_QC_NOT_VALIDATED": {
        "vi": "Chưa kiểm chứng — kiểm lô Golden-Lot chưa đạt cổng kiểm định độc lập trên dữ liệu thực; kết luận chỉ để tham khảo nội bộ, không dùng để tự động phê duyệt hay từ chối lô hàng.",
        "en": "NOT VALIDATED (Chưa kiểm chứng) — Golden-Lot QC has not passed independent real-data validation; verdict is for internal reference only, not automated lot release/rejection.",
        "ja": "未検証 (NOT_VALIDATED) — Golden-Lot ロット検査は実データ独立検証未完了です。社内参考専用であり、自動合否判定には使用できません。",
        "zh": "未验证 (NOT_VALIDATED) — Golden-Lot 批次检验尚未通过真实数据独立验证；结论仅作厂内参考，不可用于自动放行或拒收。",
    },
    "QC_INSUFFICIENT_REFERENCE_SPECTRA": {
        "vi": "Chưa kiểm chứng — KHÔNG KẾT LUẬN ĐẠT/KHÔNG ĐẠT: mới có {n_ref}/{min_ref} phổ chuẩn, cần đo thêm ít nhất {need} phổ chuẩn nữa.",
        "en": "NOT VALIDATED (Chưa kiểm chứng) — NO PASS/FAIL VERDICT: only {n_ref}/{min_ref} reference spectra provided; measure at least {need} more reference spectra.",
        "ja": "未検証 (NOT_VALIDATED) — 合否判定不可: 基準スペクトルが {n_ref}/{min_ref} 本のみです。少なくともあと {need} 本の基準スペクトルを測定してください。",
        "zh": "未验证 (NOT_VALIDATED) — 不作合格/不合格判定：当前仅有 {n_ref}/{min_ref} 条标准光谱，需至少再测 {need} 条标准光谱。",
    },
    "GLOT_PASS_IN_SPEC": {
        "vi": "Chưa kiểm chứng — ĐẠT CHUẨN LÔ tham khảo (PASS_IN_SPEC) trong bao chuẩn Golden-Lot (T²={t2}, Q={q}, GLRT={glrt}).",
        "en": "NOT VALIDATED (Chưa kiểm chứng) — IN SPEC reference (PASS_IN_SPEC) within Golden-Lot control envelope (T²={t2}, Q={q}, GLRT={glrt}).",
        "ja": "未検証 (NOT_VALIDATED) — ロット規格内参考 (PASS_IN_SPEC) — Golden-Lot 管理エンベロープ内 (T²={t2}, Q={q}, GLRT={glrt})。",
        "zh": "未验证 (NOT_VALIDATED) — 批次合格参考 (PASS_IN_SPEC) — 处于 Golden-Lot 控制包络内（T²={t2}, Q={q}, GLRT={glrt}）。",
    },
    "GLOT_WARNING_DRIFT": {
        "vi": "Chưa kiểm chứng — CẢNH BÁO TRÔI LÔ tham khảo (WARNING_DRIFT) tiệm cận biên kiểm soát lô chuẩn (T²={t2}, Q={q}).",
        "en": "NOT VALIDATED (Chưa kiểm chứng) — LOT DRIFT WARNING reference (WARNING_DRIFT) approaching Golden-Lot boundary (T²={t2}, Q={q}).",
        "ja": "未検証 (NOT_VALIDATED) — ロットドリフト警告参考 (WARNING_DRIFT) — Golden-Lot 管理境界に接近 (T²={t2}, Q={q})。",
        "zh": "未验证 (NOT_VALIDATED) — 批次漂移警告参考 (WARNING_DRIFT) — 接近 Golden-Lot 控制边界（T²={t2}, Q={q}）。",
    },
    "GLOT_FAIL_OUT_OF_SPEC": {
        "vi": "Chưa kiểm chứng — KHÔNG ĐẠT LÔ tham khảo (FAIL_OUT_OF_SPEC) vượt ngưỡng bao chuẩn Golden-Lot (GLRT={glrt}, Q={q}).",
        "en": "NOT VALIDATED (Chưa kiểm chứng) — OUT OF SPEC reference (FAIL_OUT_OF_SPEC) exceeded Golden-Lot control envelope (GLRT={glrt}, Q={q}).",
        "ja": "未検証 (NOT_VALIDATED) — ロット規格外参考 (FAIL_OUT_OF_SPEC) — Golden-Lot 管理限界を超過 (GLRT={glrt}, Q={q})。",
        "zh": "未验证 (NOT_VALIDATED) — 批次不合格参考 (FAIL_OUT_OF_SPEC) — 超出 Golden-Lot 控制包络（GLRT={glrt}, Q={q}）。",
    },
    "GLOT_TRACE_CONTAMINANT_DETECTED": {
        "vi": "Phát hiện dị vật vi lượng tại {peak_cm1} cm⁻¹ (Z={z_score}) — manh mối: {clue}.",
        "en": "Trace contaminant anomaly at {peak_cm1} cm⁻¹ (Z={z_score}) — chemical clue: {clue}.",
        "ja": "{peak_cm1} cm⁻¹ に微量異物シグナル検出 (Z={z_score}) — 化学推定: {clue}。",
        "zh": "在 {peak_cm1} cm⁻¹ 检出痕量异物异常（Z={z_score}）— 化学线索：{clue}。",
    },
    # --- Destination IV: Quantitative Assay & Process Gauges ---
    "QUANT_CERTIFIED_IN_RANGE": {
        "vi": "Định lượng xác nhận trong miền hiệu chuẩn: {val} wt% (95% CI: [{lo}, {hi}] wt%).",
        "en": "Certified in-range quantification: {val} wt% (95% CI: [{lo}, {hi}] wt%).",
        "ja": "検量線範囲内の認証定量値: {val} wt%（95% 信頼区間: [{lo}, {hi}] wt%）。",
        "zh": "校准范围内确认定量：{val} wt%（95% 置信区间：[{lo}, {hi}] wt%）。",
    },
    "QUANT_WARNING_NEAR_BOUNDARY": {
        "vi": "Cảnh báo định lượng sát biên hiệu chuẩn: {val} wt% (95% CI: [{lo}, {hi}] wt%).",
        "en": "Quantitative value near calibration boundary: {val} wt% (95% CI: [{lo}, {hi}] wt%).",
        "ja": "定量値が検量線境界付近です: {val} wt%（95% CI: [{lo}, {hi}] wt%）。",
        "zh": "定量值接近校准边界：{val} wt%（95% CI：[{lo}, {hi}] wt%）。",
    },
    "QUANT_REFUSED_QC_FAIL": {
        "vi": "KHÓA ĐỊNH LƯỢNG: Từ chối xuất wt% vì kiểm soát Golden-Lot QC báo FAIL_OUT_OF_SPEC.",
        "en": "QUANTIFICATION INTERLOCK: Refused to emit wt% because upstream Golden-Lot QC returned FAIL_OUT_OF_SPEC.",
        "ja": "定量インターロック: 上流 Golden-Lot QC が FAIL_OUT_OF_SPEC のため wt% 出力を拒否。",
        "zh": "定量互锁拒绝：由于上游 Golden-Lot 质控判定为 FAIL_OUT_OF_SPEC，已拒绝对外输出 wt%。",
    },
    "QUANT_REFUSED_SPECTRAL_OOD": {
        "vi": "KHÓA ĐỊNH LƯỢNG: Từ chối xuất wt% vì phổ nằm ngoài miền vật liệu nền (OOD).",
        "en": "QUANTIFICATION INTERLOCK: Refused to emit wt% because spectrum is Out-of-Distribution (OOD) for this matrix.",
        "ja": "定量インターロック: スペクトルが検量モデルの母材領域外 (OOD) のため wt% 出力を拒否。",
        "zh": "定量互锁拒绝：光谱超出该基体校准模型的分布范围（OOD），已拒绝输出 wt%。",
    },
    "QUANT_REFUSED_EXTRAPOLATION": {
        "vi": "KHÓA ĐỊNH LƯỢNG: Từ chối ngoại suy vượt ngoài miền hiệu chuẩn [{ymin}, {ymax}] wt%.",
        "en": "QUANTIFICATION INTERLOCK: Refused to extrapolate outside calibrated range [{ymin}, {ymax}] wt%.",
        "ja": "定量インターロック: 検量範囲 [{ymin}, {ymax}] wt% 外への外挿を拒否。",
        "zh": "定量互锁拒绝：禁止超出校准区间 [{ymin}, {ymax}] wt% 进行外推。",
    },
    "QUANT_REFUSED_HIGH_LEVERAGE": {
        "vi": "KHÓA ĐỊNH LƯỢNG: Đòn bẩy thống kê (leverage) vượt giới hạn an toàn của tập chuẩn.",
        "en": "QUANTIFICATION INTERLOCK: Statistical leverage exceeds safe calibration limit.",
        "ja": "定量インターロック: 統計的レバレッジが検量モデルの安全上限を超過。",
        "zh": "定量互锁拒绝：统计杠杆值超出校准集安全上限。",
    },
    "GAUGE_EPOXY_CURED": {
        "vi": "Đóng rắn Epoxy: ĐẠT — vòng oxirane 915 cm⁻¹ đã phản ứng cao.",
        "en": "Epoxy cure: CURED — 915 cm⁻¹ oxirane ring strongly depleted.",
        "ja": "エポキシ硬化度: 硬化完了 — 915 cm⁻¹ オキシラン環が十分に消費。",
        "zh": "环氧固化度：已固化 — 915 cm⁻¹ 环氧基团已充分反应。",
    },
    "GAUGE_EPOXY_UNDERCURED": {
        "vi": "Đóng rắn Epoxy: CHƯA ĐỦ — còn dư đỉnh vòng oxirane 915 cm⁻¹.",
        "en": "Epoxy cure: UNDER-CURED — residual 915 cm⁻¹ oxirane ring detected.",
        "ja": "エポキシ硬化度: 硬化不足 — 915 cm⁻¹ オキシラン環の残存を検出。",
        "zh": "环氧固化度：固化不足 — 检出 915 cm⁻¹ 残留环氧基团。",
    },
    "GAUGE_PU_CURED": {
        "vi": "Đóng rắn Polyurethane: ĐẠT — nhóm -N=C=O tự do (2270 cm⁻¹) đã tiêu thụ hết.",
        "en": "Polyurethane cure: CURED — free -N=C=O (2270 cm⁻¹) depleted.",
        "ja": "ポリウレタン硬化度: 硬化完了 — 遊離 -N=C=O (2270 cm⁻¹) は消費済み。",
        "zh": "聚氨酯固化度：已固化 — 2270 cm⁻¹ 游离异氰酸酯 (-N=C=O) 已消耗完毕。",
    },
    "GAUGE_PU_NCO_RESIDUAL": {
        "vi": "Đóng rắn Polyurethane: CHƯA ĐỦ — còn dư nhóm isocyanate -N=C=O tại 2270 cm⁻¹.",
        "en": "Polyurethane cure: UNDER-CURED — residual free isocyanate -N=C=O at 2270 cm⁻¹.",
        "ja": "ポリウレタン硬化度: 硬化不足 — 2270 cm⁻¹ に未反応イソシアネート (-N=C=O) が残存。",
        "zh": "聚氨酯固化度：固化不足 — 在 2270 cm⁻¹ 检出未反应异氰酸酯 (-N=C=O)。",
    },
    "GAUGE_PU_HBI": {
        "vi": "Chỉ số liên kết H-bond PU (A1700/A1732) phản ánh mức độ tách pha đoạn cứng.",
        "en": "PU carbonyl H-bonding index (A1700/A1732) reflecting hard-segment phase separation.",
        "ja": "ポリウレタン H-bond 指標 (A1700/A1732) — ハードセグメント相分離度を反映。",
        "zh": "聚氨酯氢键指数 (A1700/A1732) 反映硬段微相分离程度。",
    },
    "GAUGE_SILICONE_CURED": {
        "vi": "Đóng rắn Silicone: ĐẠT — nhóm Si-H (2160 cm⁻¹) ở mức thấp danh định.",
        "en": "Silicone cure: CURED — residual Si-H (2160 cm⁻¹) is nominally low.",
        "ja": "シリコーン硬化度: 硬化完了 — 残存 Si-H (2160 cm⁻¹) は基準内。",
        "zh": "硅胶固化度：已固化 — 2160 cm⁻¹ 残留 Si-H 处于正常低水平。",
    },
    "GAUGE_SILICONE_UNDERCURED": {
        "vi": "Đóng rắn Silicone: CHƯA ĐỦ — còn dư liên kết Si-H tại 2160 cm⁻¹ (kiểm tra ngộ độc xúc tác Pt).",
        "en": "Silicone cure: UNDER-CURED — residual Si-H at 2160 cm⁻¹ (check Pt catalyst inhibition).",
        "ja": "シリコーン硬化度: 硬化不足 — 2160 cm⁻¹ に残存 Si-H を検出（白金触媒被毒を確認）。",
        "zh": "硅胶固化度：固化不足 — 检出 2160 cm⁻¹ 残留 Si-H（请排查铂金催化剂中毒）。",
    },
    "GAUGE_ACRYLATE_CURED": {
        "vi": "Đóng rắn UV-Acrylate: ĐẠT — liên kết đôi C=C (810/1635 cm⁻¹) chuyển hóa cao.",
        "en": "UV-Acrylate cure: CURED — high C=C (810/1635 cm⁻¹) double-bond conversion.",
        "ja": "UVアクリレート硬化度: 硬化完了 — C=C (810/1635 cm⁻¹) 転化率が十分。",
        "zh": "UV 丙烯酸酯固化度：已固化 — C=C（810/1635 cm⁻¹）双键转化率达标。",
    },
    "GAUGE_ACRYLATE_UNDERCURED": {
        "vi": "Đóng rắn UV-Acrylate: CHƯA ĐỦ — còn dư liên kết đôi C=C (810/1635 cm⁻¹).",
        "en": "UV-Acrylate cure: UNDER-CURED — residual acrylate C=C (810/1635 cm⁻¹) detected.",
        "ja": "UVアクリレート硬化度: 硬化不足 — 未反応 C=C (810/1635 cm⁻¹) を検出。",
        "zh": "UV 丙烯酸酯固化度：固化不足 — 检出未反应 C=C（810/1635 cm⁻¹）双键。",
    },
    "GAUGE_OXIDATION_AGED": {
        "vi": "Lão hóa oxy hóa nhiệt/UV: CẢNH BÁO — Chỉ số Carbonyl (CI) tăng cao.",
        "en": "Thermal/UV oxidation: AGED — elevated Carbonyl Index (CI).",
        "ja": "熱・UV酸化劣化: 劣化検出 — カルボニル指数 (CI) が上昇。",
        "zh": "热/紫外氧化老化：已老化 — 羰基指数 (CI) 明显升高。",
    },
    "GAUGE_OXIDATION_NOMINAL": {
        "vi": "Lão hóa oxy hóa nhiệt/UV: BÌNH THƯỜNG — Chỉ số Carbonyl (CI) thấp.",
        "en": "Thermal/UV oxidation: NOMINAL — low Carbonyl Index (CI).",
        "ja": "熱・UV酸化劣化: 正常 — カルボニル指数 (CI) は低値。",
        "zh": "热/紫外氧化老化：正常 — 羰基指数 (CI) 处于低水平。",
    },
    "GAUGE_HYDROLYSIS_ELEVATED": {
        "vi": "Chỉ số Hydroxyl / Thủy phân (HI): TĂNG CAO — hút ẩm hoặc cắt mạch thủy phân.",
        "en": "Hydroxyl / Hydrolysis Index (HI): ELEVATED — moisture uptake or hydrolytic scission.",
        "ja": "ヒドロキシル・加水分解指数 (HI): 上昇 — 吸湿または加水分解鎖切断を示唆。",
        "zh": "羟基/水解指数 (HI)：偏高 — 存在吸湿或水解断链迹象。",
    },
    "GAUGE_HYDROLYSIS_NOMINAL": {
        "vi": "Chỉ số Hydroxyl / Thủy phân (HI): BÌNH THƯỜNG.",
        "en": "Hydroxyl / Hydrolysis Index (HI): NOMINAL.",
        "ja": "ヒドロキシル・加水分解指数 (HI): 正常。",
        "zh": "羟基/水解指数 (HI)：正常。",
    },
    "GAUGE_CRYSTALLINITY_HIGH": {
        "vi": "Độ kết tinh polymer: CAO.",
        "en": "Polymer crystallinity index: HIGH.",
        "ja": "ポリマー結晶化度指標: 高。",
        "zh": "聚合物结晶度指标：高。",
    },
    "GAUGE_CRYSTALLINITY_LOW": {
        "vi": "Độ kết tinh polymer: THẤP (nguội nhanh / vô định hình).",
        "en": "Polymer crystallinity index: LOW (quenched / amorphous).",
        "ja": "ポリマー結晶化度指標: 低（急冷・非晶質傾向）。",
        "zh": "聚合物结晶度指标：低（急冷/无定形倾向）。",
    },
    "GAUGE_CRYSTALLINITY_NOMINAL": {
        "vi": "Độ kết tinh polymer: BÌNH THƯỜNG.",
        "en": "Polymer crystallinity index: NOMINAL.",
        "ja": "ポリマー結晶化度指標: 標準範囲。",
        "zh": "聚合物结晶度指标：正常范围。",
    },
    "GAUGE_NOT_VALIDATED": {
        "vi": "Chưa kiểm chứng — chỉ số công nghiệp chưa đạt cổng kiểm định trên dữ liệu thực; trị số chỉ để tham khảo khi so với mẫu chuẩn của chính xưởng, không dùng để kết luận phân loại.",
        "en": "NOT VALIDATED (Chưa kiểm chứng) — process gauge has not passed independent real-data validation; value is for reference against an in-house golden standard only, not pass/fail decisions.",
        "ja": "未検証 (NOT_VALIDATED) — 実データ独立検証未完了。社内標準サンプルとの参考比較専用であり、合否判定には使用できません。",
        "zh": "未验证 (NOT_VALIDATED) — 尚未通过真实数据独立验证；数值仅用于与厂内标准样参考对比，不可用于合格/不合格判定。",
    },
    "GAUGE_NOT_APPLICABLE": {
        "vi": "Không áp dụng cho họ vật liệu này (đã khóa theo vật liệu).",
        "en": "Not applicable to this material family (material-gated).",
        "ja": "この材料系統には適用対象外（材料ゲートにより非活性化）。",
        "zh": "不适用于该材料族（已按材料类型门控关闭）。",
    },
    # --- Destination V: De Novo Quarantine ---
    "DENOVO_HYPOTHESIS_ONLY": {
        "vi": "CÁCH LY GIẢ THUYẾT DE NOVO — Chưa xác chứng trong danh mục 68 loài; KHÔNG thay thế kết luận Stage 5 T3/T4.",
        "en": "DE NOVO HYPOTHESIS QUARANTINE — Unverified in the 68-species ontology; MUST NOT replace Stage 5 T3/T4 verdicts.",
        "ja": "De Novo 仮説隔離 — 68種オントロジー未検証。Stage 5 T3/T4 確定判定とは厳密に分離されます。",
        "zh": "从头推测隔离标签 — 未在 68 种本体库中验证，绝不替代 Stage 5 T3/T4 确证结论。",
    },
    "DENOVO_OUT_OF_TEMPLATE": {
        "vi": "Phổ ngoại mẫu cố định — ưu tiên sử dụng kết quả Tổ hợp Mảnh Dao động (Compositional Assembly).",
        "en": "Out-of-template spectrum — rely on Compositional Vibrational Fragment Assembly and peak ledger.",
        "ja": "テンプレート外スペクトル — 構成振動フラグメント推論とピーク説明台帳を参照してください。",
        "zh": "超出固定模板范围 — 请依据组合振动片段推理结果与逐峰解释台账进行研判。",
    },
    # --- Destination VI: 60s Plant Trainer & Sibling Collision ---
    "TRAINER_SIBLING_COLLISION_HIGH": {
        "vi": "CẢNH BÁO ĐỤNG ĐỘ ANH EM (CAO): Vật liệu mới trùng {overlap_pct}% đỉnh với '{species}' — đề xuất bổ sung băng phân tách hoặc lưu dưới dạng biến thể lô.",
        "en": "HIGH SIBLING COLLISION WARNING: New material shares {overlap_pct}% band overlap with '{species}' — add discriminating bands or register as a lot variant.",
        "ja": "類似種衝突警告（高）: 新規材料が '{species}' と {overlap_pct}% のバンド重複 — 識別バンド追加またはロット変種登録を推奨。",
        "zh": "高风险同族冲突警告：新材料与 '{species}' 的特征峰重叠达 {overlap_pct}% — 建议补充区分峰或注册为批次变体。",
    },
    "TRAINER_SIBLING_COLLISION_MODERATE": {
        "vi": "Lưu ý gần họ (TRUNG BÌNH): Vật liệu mới chia sẻ {overlap_pct}% băng với '{species}'.",
        "en": "MODERATE SIBLING PROXIMITY: New material shares {overlap_pct}% band overlap with '{species}'.",
        "ja": "類似種近接注意（中）: 新規材料が '{species}' と {overlap_pct}% のバンドを共有。",
        "zh": "中度同族接近提示：新材料与 '{species}' 共享 {overlap_pct}% 的特征峰。",
    },
    "TRAINER_CLEAN_REGISTRATION": {
        "vi": "Sẵn sàng lưu vào LocalLabPack: Không phát hiện xung đột nghiêm trọng với 68 loài cơ sở.",
        "en": "Ready to save into LocalLabPack: No severe band collision detected against the 68 base species.",
        "ja": "LocalLabPack 保存可能: 基底 68 種との重大なバンド衝突は検出されませんでした。",
        "zh": "可安全保存至 LocalLabPack：未检出与 68 种基础物种的严重特征峰冲突。",
    },
    # --- Destination VII: Plant Provenance Strict Separation ---
    "PROV_SECTION_A_EVIDENCE": {
        "vi": "PHẦN A — BẰNG CHỨNG PHỔ XÁC CHỨNG (ĐO ĐẠC VẬT LÝ TRỰC TIẾP)",
        "en": "SECTION A — VERIFIED SPECTROSCOPIC EVIDENCE (DIRECT PHYSICAL MEASUREMENTS)",
        "ja": "セクション A — 検証済み分光証拠（直接物理測定事実）",
        "zh": "A 部分 — 已验证光谱证据（直接物理测量事实）",
    },
    "PROV_SECTION_B_ADVISORY": {
        "vi": "PHẦN B — GỢI Ý TRUY NGUYÊN NGUỒN GỐC DÂY CHUYỀN & MA TRẬN KIỂM CHỨNG HIỆN TRƯỜNG (THAM KHẢO)",
        "en": "SECTION B — ADVISORY PLANT ROOT-CAUSE HYPOTHESES & FIELD VERIFICATION CHECKLIST (CONFIGURABLE)",
        "ja": "セクション B — 工場工程由来仮説および現場クロス検証チェックリスト（参考情報・カスタマイズ可能）",
        "zh": "B 部分 — 产线根因溯源参考假设与现场交叉验证清单（可按工厂配置）",
    },
    "PROV_ADVISORY_DISCLAIMER": {
        "vi": "LƯU Ý PHÁP Y: Các giả thuyết Phần B chỉ là gợi ý ngữ cảnh nhà máy (có thể cấu hình qua LocalLabPack), KHÔNG phải kết luận phổ học xác chứng. Bắt buộc xác minh trực tiếp tại dây chuyền trước khi chốt hành động khắc phục 8D.",
        "en": "FORENSIC NOTICE: Section B hypotheses are configurable plant-context advisories (via LocalLabPack), NOT verified spectroscopic facts. Field confirmation on the production line is mandatory before closing 8D corrective actions.",
        "ja": "フォレンジック注記: セクション B の仮説は工場設定（LocalLabPack）に基づく参考提案であり、確定的な分光測定事実ではありません。8D 是正処置の確定前に必ず現場確認を行ってください。",
        "zh": "法医声明：B 部分假设系基于工厂可配置语境（LocalLabPack）的参考建议，并非已验证光谱测量事实。在关闭 8D 纠正措施前，必须完成产线现场复核。",
    },
    # --- v3.0 Precision Breakthroughs: Analytical NC Filter Strip, Low-DOF Cap & Dual-Space Conformal ---
    "OPT_NC_FILTER_STRIPPED": {
        "vi": "Đã phát hiện và tách nền màng lọc Nitrocellulose ({filter_pct}% năng lượng phổ); che vùng mù nền lọc theo nguyên lý Popperian.",
        "en": "Nitrocellulose membrane filter interference stripped ({filter_pct}% spectral energy); substrate-dominated bands masked via Popperian blind-zone protocol.",
        "ja": "ニトロセルロース製メンブレンフィルター干渉を除去（スペクトルエネルギー {filter_pct}%）；基板支配帯域をポパー流ブラインドゾーンでマスク。",
        "zh": "已检出并剥离硝酸纤维素滤膜干扰（占光谱能量 {filter_pct}%）；滤膜主导波段已按波普尔盲区协议掩膜。",
    },
    "OPT_NC_FILTER_DROWNED": {
        "vi": "CẢNH BÁO CHÌM NỀN MÀNG LỌC: Màng lọc Nitrocellulose chiếm {filter_pct}% (>94%) tín hiệu phổ — khóa an toàn ở T2, cần đo lại trực tiếp hạt vi nhựa.",
        "en": "FILTER-DROWNED SUBSTRATE ALERT: Nitrocellulose membrane accounts for {filter_pct}% (>94%) of absorbance — safely capped at T2; re-scan isolated particle.",
        "ja": "フィルター飽和警告: ニトロセルロース膜が吸光度の {filter_pct}% (>94%) を占有 — 安全のため T2 に制限。単離粒子を再測定してください。",
        "zh": "滤膜淹没警报：硝酸纤维素滤膜占据 {filter_pct}% (>94%) 吸光度 — 已安全锁定为 T2，请分离颗粒后重新测定。",
    },
    "EPIS_LOW_DOF_INORGANIC_CAP": {
        "vi": "Định lý Khả năng Định danh Bậc tự do Dao động (v3.0): Khoáng vô cơ dải rộng ({species}) có ít bậc tự do mid-IR — giữ an toàn ở T2, khuyến nghị SEM-EDS/XRF/XRD.",
        "en": "Vibrational-DOF Identifiability Law (v3.0): Broad-band inorganic ({species}) has low mid-IR degrees of freedom — safely capped at T2; confirm cation via SEM-EDS/XRF/XRD.",
        "ja": "振動自由度識別定理 (v3.0): 広帯域無機物 ({species}) は中赤外自由度が低いため安全に T2 へ制限 — SEM-EDS/XRF/XRD による元素確認を推奨。",
        "zh": "振动自由度可辨识定理 (v3.0)：宽带无机物（{species}）中红外自由度不足 — 已安全限定为 T2，建议配合 SEM-EDS/XRF/XRD 确认元素。",
    },
    "EPIS_DUAL_SPACE_CONFORMAL_GATE": {
        "vi": "Cổng Kiểm soát Rủi ro Conformal Mondrian Đa tầng v3.0: kiểm chứng đồng thời hình phổ liên tục (env={env_cos}, d1={d1_cos}, unexp={unexp_e}) và logic băng Popperian.",
        "en": "v3.0 Multi-Tier Mondrian Conformal Risk Gate: jointly verified continuous analytical shape (env={env_cos}, d1={d1_cos}, unexp={unexp_e}) with Popperian band logic.",
        "ja": "v3.0 多階層 Mondrian Conformal リスク制御ゲート: 連続解析形状 (env={env_cos}, d1={d1_cos}, unexp={unexp_e}) とポパー流バンド論理を同時検証。",
        "zh": "v3.0 多层级 Mondrian Conformal 风险门控：已联合验证连续解析谱形（env={env_cos}，d1={d1_cos}，unexp={unexp_e}）与波普尔特征峰逻辑。",
    },
    "EPIS_COMPOSITE_NNLS_VETTED": {
        "vi": "Kiểm duyệt hỗn hợp 2 thành phần bằng NNLS giải tích liên tục (cos={comp_cos}, R²={nnls_r2}): loại trừ hoàn toàn hỗn hợp giả mạo.",
        "en": "2-Component composite vetted by continuous analytical NNLS (cos={comp_cos}, R²={nnls_r2}): sponge-padded false blends rejected.",
        "ja": "連続解析 NNLS による2成分複合体精査 (cos={comp_cos}, R²={nnls_r2}): 広帯域スポンジ由来の偽ブレンドを排除。",
        "zh": "双组分共混物已通过连续解析 NNLS 核验（cos={comp_cos}，R²={nnls_r2}）：已拦截宽带填料伪共混。",
    },
    # --- v4.0 Full-Platform Tournament Champions (T15-T19) ---
    "OPT_FP_SILENT_HARMONIC": {
        "vi": "Khử vân giao thoa Fabry-Pérot bằng cửa sổ lặng điều hòa v4.0 (d={thickness_um} µm, Δν={delta_wn} cm⁻¹, giảm {reduction_pct}% vân giao thoa, 0% báo động giả trên màng sạch).",
        "en": "v4.0 Silent-window harmonic Fabry-Pérot de-fringer applied (d={thickness_um} µm, Δν={delta_wn} cm⁻¹, {reduction_pct}% fringe reduction, 0% clean-spectrum FPR).",
        "ja": "v4.0 サイレント窓高調波ファブリ・ペロー干渉縞除去を適用（膜厚 {thickness_um} µm、Δν={delta_wn} cm⁻¹、干渉縞 {reduction_pct}% 低減、清浄スペクトル誤検出率 0%）。",
        "zh": "已应用 v4.0 静默窗谐波法布里-珀罗干涉条纹消除（膜厚 {thickness_um} µm，Δν={delta_wn} cm⁻¹，条纹衰减 {reduction_pct}%，洁净谱图误报率 0%）。",
    },
    "OPT_RMIES_ATR_LOCKED": {
        "vi": "Khóa an toàn tự động RMieS trên ATR bản phẳng ({modality}): giữ nguyên phổ gốc để tránh méo dải hấp thụ.",
        "en": "Flat-slab ATR RMieS self-lock ({modality}): Mie scattering EMSC safely bypassed to preserve true ATR lineshapes.",
        "ja": "平面 ATR モダリティ自動ロック ({modality}): 真の ATR 吸収線形状を保護するため共鳴ミー散乱補正を安全にバイパス。",
        "zh": "平板 ATR 模态自动锁定（{modality}）：已安全跳过共振米氏散射校正以保护真实 ATR 峰形。",
    },
    "TRAINER_DUALSPACE_VERIFIED": {
        "vi": "Xác nhận vật liệu nhà máy qua Nguyên mẫu Dual-Space 60 giây '{species}' (DS={ds_score}, raw={raw_cos}, d1={d1_cos}).",
        "en": "Factory custom material verified via 60s Dual-Space Prototype '{species}' (DS={ds_score}, raw={raw_cos}, d1={d1_cos}).",
        "ja": "60秒デュアルスペース原型プロトタイプにより工場独自材料 '{species}' を検証（DS={ds_score}, raw={raw_cos}, d1={d1_cos}）。",
        "zh": "已通过 60 秒双空间原型验证工厂自定义材料 '{species}'（DS={ds_score}，raw={raw_cos}，d1={d1_cos}）。",
    },
    "MCR_BLIND_UNMIX_OK": {
        "vi": "Tách mù đa điểm MCR-ALS không cần thư viện thành công: {n_comp} cấu tử tinh khiết không âm (sai số khôi phục LOF={lof_pct}%).",
        "en": "Library-free multi-spot Blind MCR-ALS succeeded: {n_comp} non-negative pure components extracted (LOF={lof_pct}%).",
        "ja": "ライブラリ不要の多点ブラインド MCR-ALS 分離に成功: {n_comp} 個の非負純成分を抽出（LOF={lof_pct}%）。",
        "zh": "无谱库多点盲源 MCR-ALS 解混成功：已提取 {n_comp} 个非负纯组分（拟合残差 LOF={lof_pct}%）。",
    },
}


@dataclass(frozen=True)
class StructuredDiagnostic:
    """Language-independent diagnostic event emitted by physics/QC engines."""

    code: str
    severity: str = "INFO"  # "INFO" | "PASS" | "WARNING" | "FAIL" | "QUARANTINE"
    params: dict[str, Any] = field(default_factory=dict)

    def render(self, lang: str = "vi") -> str:
        return render_diagnostic(self.code, lang=lang, **self.params)

    def to_dict(self, lang: str | None = None) -> dict[str, Any]:
        out: dict[str, Any] = {
            "code": self.code,
            "severity": self.severity,
            "params": dict(self.params),
        }
        if lang is not None:
            out["message"] = self.render(lang)
        else:
            out["messages"] = {lc: self.render(lc) for lc in SUPPORTED_LANGUAGES}
        return out


def render_diagnostic(code: str, lang: str = "vi", **params: Any) -> str:
    """Render a registered diagnostic code cleanly in vi / en / ja / zh."""
    lc = normalize_lang(lang)
    entry = _DIAGNOSTIC_CATALOG.get(code)
    if entry is None:
        return code
    tmpl = entry.get(lc) or entry.get("en") or code
    if not params:
        return tmpl
    try:
        return tmpl.format(**params)
    except Exception:
        return tmpl


def list_diagnostic_codes() -> list[str]:
    """Return sorted list of all registered structured diagnostic codes."""
    return sorted(_DIAGNOSTIC_CATALOG.keys())


def verify_4lang_completeness() -> dict[str, list[str]]:
    """Audit every diagnostic code for complete vi/en/ja/zh coverage (returns missing langs per code)."""
    gaps: dict[str, list[str]] = {}
    for code, entry in _DIAGNOSTIC_CATALOG.items():
        missing = [lc for lc in SUPPORTED_LANGUAGES if not str(entry.get(lc, "")).strip()]
        if missing:
            gaps[code] = missing
    return gaps


__all__ = [
    "StructuredDiagnostic",
    "render_diagnostic",
    "list_diagnostic_codes",
    "verify_4lang_completeness",
]
