# ADR-0004: Stage 5.2 Composite Residual Peeling (`T3_COMPOSITE_BLEND`), Plasticized-PVC MCT-650 Cutoff Interceptor, Smooth OOF Calibration & Stage 5.3 Corpus Hygiene Auditor

- **Trạng thái:** Accepted (Chốt từ `debates/010-v08-composite-peeling-plasticized-pvc-corpus-audit.md`)
- **Phiên bản áp dụng:** `v0.8.0` trở đi
- **Liên kết:** Mở rộng trực tiếp `ADR-0003` (Stage 5 Epistemic Protocol) và giữ nguyên tương thích với `ADR-0001` / `ADR-0002`.

## Bối cảnh & Vấn đề cần giải quyết

Sau khi triển khai Stage 5 ở `v0.7.0`, kiểm toán sâu toàn bộ `247` phổ thực tế chỉ ra 4 rào cản cốt lõi còn lại:

1. **Nhãn thư mục mẫu chuẩn nội bộ bị trộn bẩn:** Trong `125` mẫu nằm ở các thư mục "polymer nguyên chất", phát hiện `8` mẫu thuần gán nhầm họ (`PS` trong `PET`, `PC` trong `CaCO₃`, `PVA/PVAc` trong `PVC`, `Al₂O₃` trong `Al(OH)₃`), `2` chất ngoài danh mục (`PPS`, `PEEK`) gán nhầm vào `Polyester`, `13` hỗn hợp/composite chưa tách và `7` tệp trùng lặp (`cos ≥ 0.999999`).
2. **PVC hóa dẻo ester dưới ngưỡng cắt detector MCT `650 cm⁻¹`:** Ở chế độ hóa dẻo đậm trên đầu dò MCT cắt `≥ 650 cm⁻¹`, lớp phthalate rỉ bề mặt lấn át chiều sâu xuyên ATR trong khi đỉnh đặc trưng `C–Cl 616 cm⁻¹` của PVC bị cắt mất hoàn toàn. Ép gọi tên PVC sẽ gây dương tính giả trên ester/polyester thuần; còn chốt `T4` phthalate thuần sẽ bỏ sót nền PVC.
3. **Hỗn hợp 2 thành phần bị mắc kẹt ở `T2`:** Ở `v0.7.0`, các blend công nghiệp phổ biến (`PC+PET`, `PMMA+PS/ABS`, `PP+Talc`) đều trượt kiểm toán đỉnh dư `F2` nên bị hạ về `T2` thay vì được tách tường minh thành 2 thành phần có kiểm chứng.
4. **Bậc nhảy hiệu chuẩn quanh `P = 0.52`:** Cơ chế khóa cứng hậu kiểm `P <= 0.52` khi `F2/F3 FAIL` ở `v0.7.0` tạo ra điểm gãy xác suất (`ECE = 0.1001`, `Brier = 0.1253`).

## Quyết định Kiến trúc

### 1. Mở rộng Bản thể luận lên 34 Loài & Giữ `PPS`/`PEEK` làm Mốc OOD Thực tế (`spectroscopic_ontology.py`)
- Bổ sung 4 mẫu chuẩn mới theo nguyên lý đầu tiên: `pvc_plasticized`, `phthalate_plasticizer` (phân tách bằng bộ đôi đỉnh sắc nét `1122/1074 cm⁻¹` + aliphatic `2845–2975 cm⁻¹`), `lcp_aromatic_polyester`, và `alumina_oxide` (loại trừ dải `O–H` gibbsite của `Al(OH)₃`).
- Tách dải `C–Cl` của PVC thành 2 nhánh độc lập (`605–645 cm⁻¹` nhạy ngưỡng cắt MCT và `678–708 cm⁻¹` quan sát được trên MCT).
- Cố ý giữ `PPS` và `PEEK` bên ngoài bản thể luận để bảo toàn bộ kiểm chứng an toàn ngoài danh mục (open-world OOD) trên cả dữ liệu thực lẫn dữ liệu tổng hợp.

### 2. Bộ Đánh chặn Ngưỡng cắt PVC Hóa dẻo MCT `≥ 635 cm⁻¹` (`epistemic_engine.py`)
- Khi `min_wn >= 635 cm⁻¹` và ứng viên hàng đầu là `pvc_plasticized` hoặc `phthalate_plasticizer`:
  - Kích hoạt cờ `plasticized_pvc_cutoff_alert = True`, ghi nhận tường minh vùng mù `605–645 cm⁻¹` (`C–Cl 616 cm⁻¹`) vào `blind_spots`.
  - **Phủ quyết bậc `T4_EXACT_SPECIES`** (dừng an toàn ở `T3_POLYMER_FAMILY`), rà tìm vai khung PVC phụ (`1420–1442`, `1318–1344`, `680–706 cm⁻¹`), và xuất chỉ định ưu tiên số 1: **đo lại bằng detector DTGS xuống `400 cm⁻¹` hoặc lau bề mặt bằng Hexane/Methanol rồi đo lại lõi polymer**.

### 3. Stage 5.2 — Bóc tách Phần dư Popper Tuần tự (`T3_COMPOSITE_BLEND`)
- Khi thành phần chính `A` vượt `F1/F3/F4` (`shift_flips == 0`) nhưng còn đỉnh dư `F2`, hệ thống thử ghép thành phần phụ `B` (khác họ `A`) trên tập đỉnh dư với 3 điều kiện khóa chặt chống rò rỉ OOD:
  1. `B` phải vượt kiểm chứng đỉnh bắt buộc quan sát được trên phổ đo và triệt tiêu đỉnh dư lớn nhất;
  2. Giảm mạnh biên độ đỉnh dư còn lại và nâng độ phủ đỉnh hợp nhất;
  3. Vượt **Composite-Aware LOBO Confirmation**: độ mong manh `fragility < 0.40` HOẶC khi che đỉnh mạnh nhất của `A`, họ của `B` nổi lên trong top-2 (bảo vệ hỗn hợp `50/50` mà vẫn giữ `0.0%` rò rỉ LOFO).
- Bổ sung bậc kết luận **`T3_COMPOSITE_BLEND`** (`CompositeHypothesis`), hiển thị đồng bộ trên CLI, GUI 6 Tab và Báo cáo 8D A4.

### 4. Hiệu chuẩn Xác suất Mượt Ràng buộc Dấu theo Mục tiêu Nhận thức Chặt (`epistemic_engine.py`)
- Loại bỏ trần cứng `P <= 0.52` của `v0.7.0`, thay bằng 3 đặc trưng phạt mượt trong mô hình logistic `L-BFGS-B` (`w_f2_failed <= -2.0`, `w_f3_failed <= -1.0`, `w_composite_resolved <= 0.0`, `w_peak_cov >= 1.5`).
- Huấn luyện theo mục tiêu nhận thức chặt (`n = 218`, trong đó mọi ca có mâu thuẫn `F2`/`F3` chưa giải được đều mang nhãn `y = 0`): trọng số phạt tự hội tụ tại `w_f2_failed = -3.5830`, hạ `5-fold OOF Brier` từ `0.1253` xuống **`0.0229`** (`AUROC = 0.9980`, `ECE = 0.0626`), `LOFO Group-CV Brier = 0.0286` (`AUROC = 0.9971`, `ECE = 0.0615`), và giữ `P = 0.065` cho ca nhiễm `35%` Silicone ẩn trên nền PC.

### 5. Stage 5.3 — Bộ Kiểm toán Vệ sinh Kho Phổ Tự động (`corpus_audit.py`)
- Đóng gói hoàn toàn không dữ liệu riêng tư (`zero-IP`), chạy qua CLI (`--audit-dir`, `--audit-json`) và Tab 4 GUI (`/api/audit_folder`).
- Tự động gắn 6 loại cảnh báo độc lập: `LABEL_CONFLICT`, `OOD_IN_PURE_FOLDER`, `COMPOSITE_IN_PURE_FOLDER`, `DETECTOR_CUTOFF_RISK`, `DUPLICATE_SPECTRUM` (`cos >= 0.9995`), và `QUALITY_REJECT` (`T0`).

## Hệ quả & Ràng buộc Đóng gói

- **Hiệu năng kiểm chứng:** Nâng tỷ lệ kết luận hành động được (`T3 + T3C + T4`) trên toàn kho `247` phổ từ `40.5%` (`v0.7.0`) lên **`65.2%` (`161/247`)**; đạt **`87/87 (100.0%)`** độ chính xác trên tập thuần sạch `n = 108` (`80.6%` độ phủ); giữ an toàn LOFO **`105/108 (97.2%)`** với **`0.0%` rò rỉ `T4` và `0.0%` rò rỉ `T3_COMPOSITE_BLEND`**; phát hiện **`8/8 (100% recall, 100% precision)`** thư mục thuần gán sai nhãn và **`1/1`** ca PVC hóa dẻo cắt ngưỡng MCT-650.
- **Đóng gói Windows 11 Portable:** Workflow PyInstaller (`.github/workflows/build-win11-portable.yml`) bổ sung `--hidden-import spectra_axiom.corpus_audit` để bảo đảm cả CLI `--audit-dir` và Tab 4 `/api/audit_folder` chạy 100% offline trong tệp `.exe` đơn nhất.
