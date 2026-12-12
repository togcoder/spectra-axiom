# ADR-0003: Stage 5 Epistemic Self-Falsification, Taxonomic Abstention Ladder (`T0–T4`) & Sign-Constrained OOF Reliability Calibration

- **Trạng thái:** Accepted (Chốt từ `debates/009-v07-epistemic-self-falsification-calibration.md`)
- **Phiên bản áp dụng:** `v0.7.0` trở đi
- **Liên kết:** Kế thừa `ADR-0001` (nhập phổ OPUS + mặt nạ quang học) và `ADR-0002` (Green App `.exe` Windows 11).

## Bối cảnh & Vấn đề cần giải quyết

Ở `v0.6.0`, Spectra-Axiom đã có đủ các công cụ vật lý mạnh (nhập phổ OPUS, 6 bộ chặn bẫy đo, phục hồi pha Kramers–Kronig, giải trộn mù MCR-ALS, báo cáo 8D). Tuy nhiên, kiểm toán trên `247` phổ công nghiệp ở chế độ **không thư viện** cho thấy 3 khoảng trống cốt lõi khiến kỹ sư không chuyên hoặc một AI thông thường vẫn chưa thể tin cậy kết luận như chuyên gia phổ:

1. **Quá bảo thủ hoặc thiếu bậc chi tiết:** `95.1%` phổ (`235/247`) rơi vào nhãn nhị phân `OPEN_SET_ALERT`; tỷ lệ đạt kết luận hành động được (`L2+L3`) trên `125` phổ có nhãn họ chỉ đạt `8.8%` (`11/125`).
2. **Độ tin cậy chưa hiệu chuẩn:** Điểm `confidence` kinh nghiệm của `v0.6.0` có sai số hiệu chuẩn `ECE = 0.2714`, `Brier = 0.2335`, không mang ý nghĩa xác suất đúng thực nghiệm `P(correct)`.
3. **Thiếu cơ chế tự phát hiện sai sót & vùng mù nhận thức:** Chưa có bộ phản chứng độc lập kiểm tra khi Stage 3 NNLS tự mâu thuẫn với vật lý, chưa tách biệt rõ "không thấy đỉnh vì chất không có" với "không thấy đỉnh vì đầu đo mù", và chưa đóng gói kết luận thành giao thức chuẩn hóa (*Đo được · Hợp với · Đã loại vì số đo · Vùng mù · Cần thử gì*).

## Quyết định Kiến trúc

Bổ sung **Stage 5 — Epistemic Reasoning & Self-Falsification Engine** (`spectroscopic_ontology.py` + `epistemic_engine.py`), gắn mặc định vào mọi kết quả của `analyze_spectrum_full()` (CLI, GUI 6 Tab và Báo cáo 8D A4):

### 1. Bản thể luận Dao động 30 Mẫu chuẩn (`spectroscopic_ontology.py`)
- Mã hóa `30` loài polymer, cao su, keo và khoáng chất phổ biến bằng quy luật vật lý: dải **bắt buộc** (`mandatory`), dải **hỗ trợ phân biệt anh em gần** (`supporting`), dải **cấm** (`forbidden`) và cây phân loại `species → family → subclass`.
- Mọi quy tắc đều có nhãn **khả năng quan sát theo đầu đo**: dải trùng `≥ 45%` cửa sổ hấp thụ 2-phonon kim cương (`1900–2260 cm⁻¹`) dưới chế độ `diamond_atr` hoặc nằm dưới ngưỡng cắt đầu dò MCT (`<650 cm⁻¹`) được gán `UNOBSERVABLE_MASKED` thay vì `ABSENT` — tuyệt đối không loại nhầm ứng viên bằng Modus Tollens khi đầu đo bị mù.

### 2. Giao thức Tự phản chứng 4 Tầng (`F1–F4`)
Mọi kết luận trước khi xuất ra đều phải vượt qua 4 bài kiểm tra đối kháng độc lập:
- **`F1_MODUS_TOLLENS`:** Kiểm tra thiếu đỉnh bắt buộc (chỉ trên vùng quan sát được) và đỉnh cấm.
- **`F2_UNEXPLAINED_INNOVATION`:** Tìm mọi đỉnh đo nổi bật chưa được giải thích trong biên `±14 cm⁻¹` (`±16 cm⁻¹` phủ phổ); khi `FAIL`, hệ thống **khóa cứng** độ tin cậy hiệu chuẩn `≤ 0.52` và chặn lên `T3/T4`.
- **`F3_PERTURBATION_FRAGILITY`:** Thử nhiễu độ bền (`±4 cm⁻¹` dịch số sóng, nhiễu trắng, nghiêng nền và bỏ đỉnh mạnh nhất — Leave-Strongest-Band-Out) để đo độ mong manh `fragility_score`.
- **`F4_CROSS_ENGINE_CONSISTENCY`:** Trọng tài đối chiếu giữa vật lý tiên đề Stage 5 và giải trộn NNLS Stage 3; bật cờ `self_error_detected = True` khi NNLS chốt sai với `R²`/độ tin cậy cao.

### 3. Thang Chi tiết & Khước từ 5 Bậc (`T0–T4`) + Phác thảo Chất lạ (`NovelMolecularSketch`)
- **`T4_EXACT_SPECIES`:** Chốt đúng tên hóa học cụ thể (vượt đủ `F1–F4`, không bị vùng mù che đỉnh bắt buộc, `P(correct)` hiệu chuẩn cao).
- **`T3_POLYMER_FAMILY`:** Chốt ở cấp họ vật liệu (ví dụ ABS đo trên Diamond ATR bị che đỉnh `C≡N 2237 cm⁻¹` → dừng ở `T3` và chỉ định đo lại bằng `Ge ATR` để mở khóa `T4`).
- **`T2_CHEMICAL_SUBCLASS`:** Chỉ chốt phân lớp chức hóa học khi có đỉnh tạp chưa giải thích hoặc bằng chứng hỗn hợp.
- **`T1_DE_NOVO_STRUCTURAL_SKETCH`:** Chất lạ ngoài mọi danh mục — không ép gán nhãn gần nhất mà xuất phác thảo cấu trúc từ đầu (*nhóm chức đo được, lớp chất đã loại vì số đo, đỉnh vân tay chưa giải thích, bước thử tiếp theo*).
- **`T0_ABSTAIN_INSUFFICIENT_EVIDENCE`:** Từ chối kết luận khi phổ phẳng vô cơ/kim loại (`IR_INACTIVE_SUSPECT`) hoặc `raw_snr < 10`.

### 4. Hiệu chuẩn Xác suất Đơn điệu Ràng buộc Dấu (`L-BFGS-B`)
- Thay điểm tự đặt bằng mô hình logistic trên 9 đặc trưng vật lý với **ràng buộc dấu đơn điệu** (`positive evidence >= 0`, `unexplained/eliminated penalties <= 0`), hiệu chuẩn ngoài mẫu (`5-fold Stratified OOF` + `LOFO Group-CV` trên `n = 250` mẫu phân phối trong + ngoài họ).
- Không dùng tối ưu không ràng buộc (vì cộng tuyến đặc trưng từng gây đảo dấu trọng số ở Iteration 1).

## Hệ quả & Giới hạn đã ghi nhận (Transparency)

- **Lợi ích kiểm chứng:** Nâng tỷ lệ kết luận hành động được (`T3+T4`) ở chế độ không thư viện từ `8.8%` lên `45.6%` (`5.2×`) với độ chính xác `54/57 (94.7%)` (`T4: 26/27 = 96.3%`); an toàn khước từ ngoài danh mục `122/125 (97.6%)` trong kiểm định LOFO và `6/6` trên chất tổng hợp mới; bắt `40/40 (100%)` lỗi NNLS đầu độc; hạ `ECE` từ `0.2714` xuống `0.1001` (`OOF AUROC = 0.9064`, `LOFO Group-CV AUROC = 0.9016`).
- **Giới hạn vật lý còn lại (cần hiển thị rõ cho kỹ sư):**
  1. PVC hóa dẻo ester nồng độ cao khi đo bằng đầu dò MCT cắt ở `650 cm⁻¹` làm ẩn đỉnh `C–Cl 616 cm⁻¹` dưới cường độ mạnh của ester — cần đo DTGS xuống `400 cm⁻¹` hoặc rửa chiết dung môi để tách pha.
  2. Mức trần hậu kiểm `P <= 0.52` khi `F2/F3 FAIL` tạo một bậc nhỏ quanh ngưỡng `0.52` (giữ an toàn chống tự tin thái quá, đổi lại `ECE` tổng thể quanh `0.10` trong khi vùng `P >= 0.55` sai lệch `< 2.7%`).
- **Đóng gói Windows 11:** Workflow PyInstaller bổ sung `--hidden-import spectra_axiom.epistemic_engine` và `--hidden-import spectra_axiom.spectroscopic_ontology` do `unmix.py` nạp Stage 5 theo cơ chế lazy import để tránh vòng phụ thuộc.
