# Tổng hợp 5 Kiến trúc Nhận dạng Phổ FTIR (Từ Phiên Nghiên cứu Evidence-Based)

Tài liệu này tổng hợp 5 thiết kế hàng đầu (3 kiến trúc gốc và 2 biến thể cải tiến) từ phiên nghiên cứu phân tích phổ Bruker OPUS (`.0`) cho QC sản xuất loa. Mục tiêu chung là **loại bỏ sự phụ thuộc vào thư viện thương mại (HQI)**, giữ thời gian chạy offline trên PC QC ở mức dưới 2 giây/phổ, tách được hỗn hợp 2–3 thành phần, phát hiện tạp nhiễm ngoài quy trình (open-set) và chỉ đối chiếu BOM nội bộ ở bước hậu kiểm.

## 1. Bảng so sánh tổng quan

| Kiến trúc | Cơ chế cốt lõi | Tốc độ dự kiến (CPU đơn) | Điểm mạnh nổi bật | Điểm yếu / Lưu ý phản biện cần xử lý |
| :--- | :--- | :--- | :--- | :--- |
| **A. Noise-Whitened Sparse Unmixing + CRC** | Khử tương quan nhiễu Toeplitz + giải tách thưa theo bó mẫu + Conformal Risk Control | `~52 ms` (`<0.06 s`) | Hiệu chuẩn độ tin cậy không giả định phân phối (CRC), độ phủ có bảo chứng toán học, cực nhanh | Cần tập hiệu chuẩn thực tế đủ đại diện; cần kiểm tra tính ổn định ma trận nghịch đảo nhiễu khi `ZFF >= 2` |
| **B. Three-Pass Pooled Screening + Convex-Hull** | Nền arPLS + sàng lọc 3 lượt + giải tách bao lồi theo họ vật liệu | `~100 ms` (`<0.5 s p95`) | Cấu trúc gọn, chống nhiễu tốt, dễ giải thích theo từng lượt loại trừ | Nhạy cảm với biến thiên biên độ tiếp xúc ATR và chồng lấn đỉnh giữa các họ gần nhau |
| **C. Class-Capped Sparse Unmixing + Beer–Lambert Vetoes** | Nền AsLS + giải tách giới hạn số lượng theo lớp + bác bỏ vật lý Beer–Lambert | `1–2 s` | Ràng buộc vật lý chặt theo từng nhóm vật liệu, giảm khớp rác nhiều thành phần nhỏ | Chậm hơn A/B; dễ dính lỗi thang `%T` (`0–100` vs `0–1`) và ngưỡng năng lượng ở bước tiền xử lý |
| **C+. Class-Capped + Open-Set Contaminant Screening** *(cải tiến từ C)* | Vá chuẩn hóa `%T`, tách hơi nước H₂O dạng lược ngoài cửa sổ O–H khoáng, cơ sở trạng thái đóng rắn `[d_cured, d_uncured]` & `[d_ord, d_dis, d_free]`, lọc Stage 1 chỉ theo nhiễu, `w_k^max` tích phân `±6 cm⁻¹`, refit phần dư `r_C` | `~1 s` | Giải quyết tốt polymer đóng rắn/chưa đóng rắn, khoáng chất và hơi nước; `r_C` sạch để soi tạp nhiễm | Ràng buộc hộp `lsq_linear` chưa khóa tổng trọng số đa cột trong cùng 1 slot; chạy `U_peak` trước abstention có nguy cơ lọt open-set; nén `w_k^2` trong logistic; tập dev `120–150` phổ còn nhỏ |
| **B+. Amplitude-Invariant Family NNLS + Mask-Aware Rules** *(cải tiến từ B)* | 4 giai đoạn tất định + `8–9` tham số toàn cục; luật Cấp 1 nhận biết mặt nạ & `truncated_verification`; mặt nạ CO₂ hẹp `2295–2395 cm⁻¹` giữ vùng isocyanate; `λ_f` bất biến biên độ; hệ số phim mỏng Harrick `exp(-c·ν̃/1000)`; kiểm tra biên `y_{-r}` + swap test; bộ lọc gợn `±2 cm⁻¹` (`<15%`); phân loại phần dư 4 nhánh | `<0.5 s` | Siêu ít tham số tự do, bảo toàn đỉnh isocyanate (`2245–2295 cm⁻¹`), phân loại phần dư rõ (tạp nhiễm / cặn nước / oxy hóa / nhiễu) | Lệch lưới `Σ_e` sau resample `2 cm⁻¹`; ma trận Toeplitz `Σ_{e,c}^{-1}` không chính quy hóa dễ suy biến khi `ZFF >= 2`; thứ tự áp dụng `ν̃/1000` vs `10^{2A}` và trừ khí chưa chốt rõ; cổng hơi nước `FWHM < 4 cm⁻¹` bị gãy ở `RES = 4–8 cm⁻¹` |

## 2. Cơ sở phương pháp đã kiểm chứng từ tài liệu

- **Luật tần số nhóm kinh điển (Level 1):** Cần coi luật nhóm chức là **tầng lọc & giải trình có nhận thức mặt nạ**, không dùng đơn lẻ để kết luận chất cụ thể. Tham chiếu kiểm toán 101 luật tương quan IR trên 6.663 phổ ATR/truyền qua (Ibarguen Calvo, 2026 ChemRxiv preprint, DOI `10.26434/chemrxiv.15009229`) cho thấy độ chính xác thay đổi mạnh theo vùng phủ số sóng và hiện tượng che khuất đỉnh.
- **Khử đường nền (Baseline Correction):** Hai phương pháp thực nghiệm gọn nhẹ là **arPLS** (Baek et al., 2015) và **AsLS** (Eilers & Boelens, 2005), đủ nhanh để chạy trực tuyến mà không cần mô phỏng quang học phức tạp.
- **Kiểm soát rủi ro phân cấp (Hierarchical Calibration):** **Conformal Risk Control** (Angelopoulos et al., 2024) cho phép kiểm soát tỷ lệ sai sót trên cây phân cấp Cấp 1 → Cấp 2 → Cấp 3 bằng tập hiệu chuẩn cỡ vừa.

## 3. Đề xuất khung lai (Hybrid Blueprint) cho `spectra-axiom`

Thay vì chọn cứng một kiến trúc duy nhất, `spectra-axiom` tổ chức thành **4 tầng mô-đun độc lập** để tranh luận và thay thế từng phần dựa trên dữ liệu `.0` thực tế:

1. **Stage 1 — OPUS `.0` Ingestion & Conditioning** *(đã cài đặt bản đầu trong `src/spectra_axiom/opus_io.py`)*:
   - Đọc trực tiếp binary `.0` (`AB`/`TR`, tự nhận diện `%T 0–100` vs `0–1`, sắp xếp số sóng tăng dần).
   - Mặt nạ CO₂ hẹp (`2295–2395 cm⁻¹`) để bảo toàn isocyanate (`2245–2295 cm⁻¹`), theo dõi cửa sổ tinh thể Diamond ATR và ngưỡng cắt detector (`MCT`/`DTGS`).
   - Khử nền arPLS và ước lượng mức nhiễu nền `sigma_noise` ổn định.
2. **Stage 2 — Mask-Aware Level 1 Functional-Group Rules** *(đã cài đặt bản đầu trong `src/spectra_axiom/rules_l1.py`)*:
   - Suy luận nhóm chức bằng luật vật lý kết hợp SNR và mặt nạ phổ.
   - Tự động gắn cờ `truncated_verification` và hạ trần độ tin cậy khi vùng kiểm chứng bị cắt bởi detector/tinh thể, thay vì phủ nhận sai.
3. **Stage 3 — Constrained Family/Component Unmixing** *(trọng tâm tranh luận D2 & D3)*:
   - Kết hợp khung gọn nhẹ của **B+** (bất biến biên độ, hệ số độ sâu Harrick 1 tham số, kiểm tra `y_{-r}` + swap test) với cơ sở trạng thái đóng rắn/ràng buộc tổng slot chuẩn của **C+**.
4. **Stage 4 — Open-Set Residual Triage, Hierarchical Calibration & Post-Hoc BOM** *(trọng tâm tranh luận D4 & D5)*:
   - Phân tích phần dư `r_C` sau khi chỉ giữ các thành phần đủ độ tin cậy, phân 4 nhánh phần dư, áp dụng Conformal Risk Control (từ **A**), rồi mới gắn nhãn đối chiếu BOM nội bộ ở bước cuối cùng.
