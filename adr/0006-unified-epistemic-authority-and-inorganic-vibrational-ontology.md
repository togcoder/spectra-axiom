# ADR-0006: Thống nhất Thẩm quyền Nhận thức (Stage-5 Single Authority) & Bản thể học Quang phổ Dao động Vô cơ Nguyên lý Đầu tiên (`v0.10.0`)

- **Trạng thái:** Đã phê duyệt & triển khai trong `Spectra-Axiom v0.10.0`
- **Ngày:** 2026-12-13
- **Liên kết:** Kế thừa `ADR-0003`, `ADR-0004`, `ADR-0005`; chi tiết thực nghiệm tại `debates/012-v010-unified-epistemic-authority-inorganic-spectroscopy.md`

---

## 1. Bối cảnh & Vấn đề Cần Quyết định

1. **Mâu thuẫn nhị nguyên Cấp 2 vs Cấp 5 (*Split-Brain*):** Trong `v0.7.0–v0.9.0`, Stage 3 NNLS (`unmix.py`) ghi `decision.level2_families` và `decision.components` độc lập trước khi Stage 5 (`epistemic_engine.py`) chạy kiểm chứng Popperian. Trên các phổ Cellulose hoặc vô cơ không nằm trong cơ sở nhựa NNLS, Stage 5 kết luận chính xác (ví dụ Cellulose `98%`) trong khi ô Cấp 2 vẫn in ra tên một họ nhựa polymer giả, gây hoang mang trực tiếp cho kỹ sư QC tại hiện trường.
2. **Thiếu hụt nguyên lý quang phổ vô cơ:** Khoản `38` loài của `v0.9.0` chỉ có `6` loài vô cơ, bỏ trống các họ công nghiệp cốt lõi (sunfat `BaSO₄`/`Gypsum`, phốt phát `Apatite`, silicat phân lớp/tinh thể `Talc`/`Thạch anh`, cacbonat `Dolomite`/`Hydromagnesite`, `Mg(OH)₂` MDH, `NaHCO₃`, nitrat vô cơ, `TiO₂`, `Fe₂O₃`).
3. **Bác bỏ oan bột độn trong hỗn hợp đa thành phần & mơ hồ vùng cắt MCT `650 cm⁻¹`:** Kiểm tra `F1_MODUS_TOLLENS` áp dụng `forbidden_if_pure` (như đỉnh `C–H` hữu cơ) lên cả thành phần vô cơ trong hỗn hợp 2 pha NNLS; đồng thời các oxyanion vùng xa (`PO₄³⁻`, `SO₄²⁻`) có nguy cơ trùng lặp với `Si–O` hoặc `CF₂` khi đầu dò MCT cắt tại `650 cm⁻¹`.

---

## 2. Quyết định Kiến trúc

### Quyết định 1 — Stage 5 là Nguồn Thẩm quyền Nhận thức Duy nhất (*Single Epistemic Authority*)
- Trong `analyze_spectrum_full()` (`src/spectra_axiom/unmix.py`), sau khi Stage 5 hoàn tất:
  1. Nếu `ep.self_error_detected` là `True`: xóa trắng `decision.components`, `decision.level2_families`, `decision.level3_material*` và đặt `decision_level = "OPEN_SET_ALERT"`.
  2. Nếu `decision_level ∈ {"OPEN_SET_ALERT", "LEVEL_1_GROUPS_ONLY"}`: giữ lại duy nhất các thành phần NNLS đồng thuận với tập họ cam kết của Stage 5 (bỏ mọi giả thuyết nhựa mâu thuẫn), và đồng bộ `decision.level2_families` từ Stage 5 (`[]` khi Stage 5 từ chối tại `T0/T1/T2`).
- Giữ nguyên định danh enum máy `verdict_tier = "T3_POLYMER_FAMILY"` và `SCHEMA_VERSION = "spectra-axiom.v1"` nhằm đảm bảo tương thích ngược 100%, nhưng tách hẳn nhãn hiển thị tiếng Việt khỏi từ `"Nhựa"` trên mọi vật liệu phi nhựa (Cellulose, khoáng vô cơ, oxit, muối, protein) xuyên suốt `epistemic_engine.py`, `gui_app.py`, `cli.py`, và `report_8d.py`.

### Quyết định 2 — Mở rộng Bản thể học lên `50` Loài (`31` Họ) kèm Quy luật Loại trừ Oxyanion Vùng Cắt MCT
- Mở rộng xuyên suốt 4 tầng: Cấp 1 (`rules_l1.py`: `+3` nhóm chức vô cơ), Cấp 2.5 (`axioms.py`: nhánh de novo chỉ kích hoạt trên `status == "PRESENT"`), Cấp 5 (`spectroscopic_ontology.py`: `38 → 50` loài, `26 → 31` họ, gồm `33` hữu cơ và `17` vô cơ), và kiểm toán kho (`corpus_audit.py` + `nomenclature.py`, bổ sung quan hệ đối xứng `alumina_oxide ↔ inorganic_oxide`).
- **Quy luật Cấm Đoán Đơn dải Oxyanion dưới Cắt MCT (`epistemic_engine.py`):** Mọi ứng viên `inorganic_phosphate` hoặc `inorganic_sulfate` có `≥ 2` đỉnh bắt buộc nhưng bị đầu dò che `≥ 50%` trọng số bắt buộc và chỉ còn `≤ 1` dải quan sát được sẽ bị loại trừ ở chế độ thuần chất.
- **Quy luật Bảo vệ Bóc tách Khoáng (`_passes_mineral_catchall_guard`):**
  - Chặn muối tan nước (`inorganic_bicarbonate`, `inorganic_nitrate`) khỏi nhánh bóc tách bột độn trên nền polymer (vẫn giữ đầy đủ nhận dạng `T4` cho cặn muối thuần).
  - Yêu cầu quan sát đồng thời cả dải giãn `ν₃` lẫn dải biến dạng vùng xa `ν₄` (`PO₄³⁻`: `1036 + 602 + 564`; `BaSO₄`: `1076 + 608/636`; `Gypsum`: `1116 + 669 cm⁻¹`) trước khi cho phép bóc tách sunfat/phốt phát làm pha thứ cấp trên nền polymer/fluoropolymer.
  - Bổ sung đỉnh cấm vật lý phân biệt rõ cặp khoáng dễ nhầm: `Al–O` (`712–775 cm⁻¹`) cấm trên `calcium_sulfate_gypsum` (bảo vệ Boehmite/Alumina ngậm nước); `3694` & `914 cm⁻¹` cấm trên `metal_hydroxide_ath` (tách rạch ròi Gibbsite/Boehmite khỏi Cao lanh).

### Quyết định 3 — Kiểm chứng Chéo `F1`/`F4` Nhận thức Hỗn hợp Đa thành phần
- Trong `F1_MODUS_TOLLENS`: khi NNLS đề xuất `≥ 2` thành phần hoạt động (`weight_fraction ≥ 0.22`), một thành phần không bị coi là falsified nếu toàn bộ đỉnh bắt buộc của nó đều hiện diện (`mandatory_observed_frac ≥ 0.65`, không thiếu đỉnh trọng số `≥ 2.8`) và mọi đỉnh `forbidden_if_pure` bị kích hoạt đều được giải thích bởi một thành phần NNLS hợp lệ đi cùng.
- Trong `F4_CROSS_ENGINE_CONSISTENCY`: kiểm tra `nnls_falsified_components` trước; nếu rỗng, so khớp `top` của Stage 5 với tập mọi slot hoạt động (`weight_fraction ≥ 0.22`) thay vì chỉ `nnls_slots[0]`.

---

## 3. Hệ quả & Tiêu chuẩn Nghiệm thu Đã Xác minh

- **Triệt tiêu tuyệt đối Split-Brain:** `0/247` mâu thuẫn Cấp 2 trên toàn bộ kho phổ công nghiệp thực tế và `0/25` trên bộ chuẩn vô cơ/Cellulose (DTGS `400 cm⁻¹` & MCT `650 cm⁻¹`).
- **Tăng năng lực vô cơ mà không đánh đổi an toàn polymer/OOD:**
  - `25/25` mẫu chuẩn vô cơ + Cellulose đạt chuẩn (`24/25` đúng loài hạng 1) + `2/2` hỗn hợp vô cơ–nhựa (`PP+BaSO₄`, `PP+Talc`) đạt `T3_COMPOSITE_BLEND`.
  - Toàn kho `247` phổ thực: `176/247 (71.3%)` hành động được (`+2` ca so với `v0.9.0`).
  - Tập thuần sạch (`n = 108`): bảo toàn `91/91 (100.0%)` độ chính xác @ `84.3%` độ phủ (`0` lỗi).
  - LOFO (`n = 108`): `104/108 (96.3%)` an toàn (`0` rò rỉ `T4`, `0` rò rỉ `T3C`, `0` rò rỉ vô cơ); Synthetic OOD `0/6` rò rỉ; Poisoned NNLS `40/40 (100.0%)`; `AUROC = 0.9971` (`n = 218`, `ECE = 0.0693`, `Brier = 0.0278`).
  - Kiểm toán kho `247` phổ: `217` sạch / `30` cờ (`30` phát hiện, giảm từ `35` cờ / `38` phát hiện trên `v0.9.0`).
  - `35/35` bài kiểm thử đơn vị xanh kèm kiểm tra mã hóa console Windows (`cp1252`).
- **Đánh đổi được chấp nhận có ý thức:** Các oxit/oxyanion có đỉnh đặc trưng nằm hoàn toàn dưới `650 cm⁻¹` sẽ bị hệ thống chủ động giữ lại/hạ bậc khi đo bằng kính hiển vi MCT thay vì đưa ra suy đoán rủi ro cao, và yêu cầu xác nhận bằng Diamond ATR / DTGS (`400 cm⁻¹`).
