# Debate #001: Điều lệ Thiết kế & 5 Trục Tranh luận Kiến trúc (Stage 1 → Stage 4)

- **Ngày mở:** 2026-12-12
- **Trạng thái:** Đang mở tranh luận (Open)
- **Mục tiêu:** Tranh luận trực diện 5 trục kỹ thuật cốt lõi từ 5 kiến trúc nghiên cứu (`docs/architecture-synthesis.md`) để chốt thành `ADR-0002` và triển khai Stage 3–4.

---

## Trục D1: Khử đường nền & Làm trắng nhiễu (Baseline vs. Noise Whitening)

- **Vấn đề:** Kiến trúc **A** và **B+** đề xuất làm trắng nhiễu bằng ma trận hiệp phương sai Toeplitz `Σ_e^{-1}`, nhưng phản biện chỉ ra 2 bẫy thực tế trên file Bruker `.0`:
  1. Khi máy bật zero-filling (`ZFF >= 2`), các điểm liền kề tương quan mạnh khiến `Σ_e` gần suy biến (nghịch đảo mất ổn định số học).
  2. Resample về lưới `2 cm⁻¹` làm thay đổi độ dài tương quan của nhiễu gốc so với bước lấy mẫu thật của giao thoa kế.
- **Các phương án tranh luận:**
  - **Phương án D1.a:** Dùng `arPLS` + ước lượng phương sai nhiễu theo dải (`sigma_noise` đường chéo, bỏ nghịch đảo Toeplitz toàn phần) → đơn giản, bền vững với mọi `ZFF`.
  - **Phương án D1.b:** Dùng Toeplitz whitening **có chính quy hóa shrinkage** `Σ_reg = (1 - α)·Σ_e + α·diag(Σ_e)` (hoặc ước lượng trước khi resample, trên lưới gốc của OPUS).
- **Câu hỏi cần chốt:** Với dữ liệu `.0` thực tế của xưởng (mức `RES` và `ZFF` hay dùng), lợi ích phát hiện đỉnh yếu của Toeplitz shrinkage có đáng để tăng độ phức tạp so với trọng số phương sai đường chéo không?

---

## Trục D2: Bộ giải tách hỗn hợp & Khóa tổng trọng số theo Slot (Stage 3 Solver)

- **Vấn đề:** Hỗn hợp trên linh kiện loa thường gồm 2–3 thành phần (ví dụ: nhựa nền + keo + chất độn khoáng hoặc dầu/mỡ). Phản biện **C+** chỉ ra rằng dùng `scipy.optimize.lsq_linear` với biên hộp đơn thuần cho từng cột cơ sở **không khóa được tổng trọng số của nhiều cột trong cùng một slot** (ví dụ `[d_cured, d_uncured]` có thể cùng bật).
- **Các phương án tranh luận:**
  - **Phương án D2.a (Amplitude-Invariant Family NNLS — hướng B+):** Chuẩn hóa bất biến biên độ (`λ_f`) theo từng họ, giải NNLS thưa + kiểm tra độ sụt giảm phần dư không refit (`y_{-r}`) và kiểm tra hoán đổi (`swap test`).
  - **Phương án D2.b (Simplex / Group-Capped Convex QP — vá C+):** Ràng buộc tường minh tổng trọng số theo từng slot `∑_{j ∈ slot s} w_{s,j} <= c_s` kết hợp phạt nhóm (group-lasso / `L1`) và tối đa `K <= 3` slot hoạt động.
- **Câu hỏi cần chốt:** Nên chọn mô hình cực gọn ít tham số (**D2.a**) hay bộ giải có ràng buộc tổng slot chặt chẽ (**D2.b**) cho bản v0.2?

---

## Trục D3: Xử lý độ sâu thâm nhập ATR, Phim mỏng & Trạng thái đóng rắn

- **Vấn đề:** Trên ATR tinh thể kim cương, cường độ đỉnh vùng số sóng thấp mạnh hơn vùng số sóng cao tỷ lệ nghịch với `ν̃` (độ sâu thâm nhập `d_p ∝ 1/ν̃`), đồng thời lớp keo/dầu mỏng nằm trên nhựa nền tạo ra hệ số suy giảm theo độ sâu khác với mẫu khối. Ngoài ra, keo epoxy/PU khi đóng rắn thay đổi tỷ lệ đỉnh (như tiêu thụ đỉnh epoxide/isocyanate).
- **Các phương án tranh luận:**
  - **Phương án D3.a:** Chỉ dùng chuẩn hóa tỷ lệ đỉnh cục bộ theo từng vùng (tránh thêm biến phi tuyến) + tách rõ cơ sở `[d_cured, d_uncured]`.
  - **Phương án D3.b:** Thêm đúng **1 tham số suy giảm phim lớp Harrick** `exp(-c · ν̃ / 1000)` cho lớp phủ bề mặt trên nền + kiểm tra nghiêm ngặt thứ tự tính toán (luôn trừ khí quyển trước, rồi mới hiệu chỉnh cường độ hấp thụ tuyến tính thay vì trộn lẫn thang `10^{2A}`).
- **Câu hỏi cần chốt:** Mẫu QC thực tế ở xưởng chủ yếu là mẫu khối đồng nhất (cạo/ép sát ATR) hay mẫu lớp phủ/keo mỏng trên đế (layered film)?

---

## Trục D4: Thứ tự Cổng Tạp nhiễm Mở (Open-Set Gate) & Phân nhánh Phần dư

- **Vấn đề:**
  1. Trong **C+**, chạy kiểm tra đỉnh lạ `U_peak` *trước* bước từ chối (abstention) có nguy cơ để tạp nhiễm bị hấp thụ một phần vào các thành phần độ tin cậy thấp.
  2. Trong **B+**, cổng loại trừ hơi nước dựa trên độ rộng đỉnh `FWHM < 4 cm⁻¹` sẽ **thất bại** nếu máy đo ở độ phân giải phổ thông `RES = 4–8 cm⁻¹` (khi đó vạch hơi nước bị giãn rộng theo hàm thiết bị).
- **Các phương án tranh luận:**
  - **Phương án D4.a:** Luôn tính phần dư `r_C` **chỉ sau khi giữ lại các thành phần vượt ngưỡng tin cậy** (confident-only refit), rồi kiểm tra đỉnh phần dư `> k · sigma_noise` kết hợp bộ lọc gợn `±2 cm⁻¹` (`<15%`).
  - **Phương án D4.b:** Bổ sung bộ tách mẫu hơi nước H₂O dạng lược (comb template phù hợp đúng `RES` của file `.0`, chạy ngoài cửa sổ O–H khoáng) trước khi quyết định nhánh phần dư 4 chiều (`tạp nhiễm lạ` / `cặn nước-ẩm` / `oxy hóa bề mặt` / `nhiễu-artefact`).
- **Câu hỏi cần chốt:** Độ phân giải `RES` phổ biến nhất trên máy Bruker ở xưởng của bạn là `2 cm⁻¹`, `4 cm⁻¹` hay `8 cm⁻¹`?

---

## Trục D5: Hiệu chuẩn Độ tin cậy Phân cấp với Tập dữ liệu QC nhỏ

- **Vấn đề:** Giai đoạn khởi đầu xưởng thường chỉ có `50–150` phổ `.0` chuẩn có nhãn xác thực (vật liệu chuẩn + một số hỗn hợp/tạp nhiễm thực tế).
- **Các phương án tranh luận:**
  - **Phương án D5.a (Conformal Risk Control — từ A):** Dùng phân tầng không giả định phân phối trên cây `Cấp 1 → Cấp 2 → Cấp 3`, bảo đảm biên sai số thống kê hữu hạn ngay cả khi điểm số thô chưa chuẩn xác suất.
  - **Phương án D5.b (Rule-Gated Scoring + Calibrated Margins — từ B+/C+):** Khóa cứng ngưỡng từ chối bằng vật lý (đỉnh bắt buộc, `truncated_verification`, tỷ lệ phần dư `r_C`), chỉ hiệu chuẩn xác suất khi tập dữ liệu vượt `>= 200` phổ độc lập theo lô (lot-grouped split).
- **Câu hỏi cần chốt:** Bạn muốn ưu tiên hệ thống chạy được ngay từ ngày đầu với `<50` mẫu thực tế (**D5.b → tiến lên D5.a**) hay thu thập trước bộ `150–200` phổ mẫu chuẩn để chạy CRC ngay?

---

## Bảng theo dõi trạng thái tranh luận

| Trục | Tiêu đề | Hướng nghiêng hiện tại | Trạng thái | ADR đích |
| :--- | :--- | :--- | :--- | :--- |
| **D1** | Baseline & Noise Whitening | D1.a (mặc định) + thử nghiệm D1.b trên `.0` thật | Open | `ADR-0002` |
| **D2** | Unmixing Solver & Slot Constraints | So sánh trực tiếp D2.a vs D2.b trên hỗn hợp 2–3 chất | Open | `ADR-0002` |
| **D3** | ATR Depth / Layered-Film & Cure State | Cần xác nhận tỷ lệ mẫu khối vs mẫu phủ mỏng ở xưởng | Open | `ADR-0003` |
| **D4** | Open-Set Gate & `RES`-Aware Vapor Filter | Kết hợp D4.a + D4.b (loại bỏ ngưỡng cứng `FWHM < 4`) | Open | `ADR-0003` |
| **D5** | Hierarchical Calibration (Small-N QC) | Hai pha: D5.b khởi động → D5.a (CRC) khi đủ lô chuẩn | Open | `ADR-0004` |
