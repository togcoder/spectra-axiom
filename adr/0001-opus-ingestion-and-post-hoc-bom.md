# ADR-0001: Chuẩn hóa Đọc file OPUS `.0`, Mặt nạ Phổ và Chính sách BOM Hậu kiểm

- **Trạng thái:** Accepted (Đã chốt làm nền tảng)
- **Phạm vi:** Stage 1 (Ingestion & Conditioning), Stage 2 (Level 1 Rules), Stage 4 (Reporting)

## Bối cảnh

Trong thực tế QC linh kiện loa sử dụng máy Bruker FTIR lưu định dạng OPUS `.0`, hai nguồn gây sai lệch nghiêm trọng nhất của quy trình truyền thống là:
1. Tiền xử lý thiếu nhất quán giữa chế độ hấp thụ (`AB`) và truyền qua (`TR` thang `0–100 %T` hoặc `0–1`), thứ tự số sóng giảm dần của Bruker, cùng việc che mù cả dải rộng quanh CO₂ làm mất tín hiệu isocyanate tự do của keo PU.
2. Ép không gian tìm kiếm đóng vào danh sách vật liệu nội bộ (BOM) hoặc thư viện thương mại khiến tạp nhiễm lạ bị "gán nhãn gượng" thành vật liệu quen.

## Quyết định

1. **Đọc trực tiếp file `.0` hoàn toàn offline:**
   - Hỗ trợ bộ đọc mã nguồn mở (`brukeropus` ưu tiên, dự phòng `opusFC`), không phụ thuộc phần mềm OPUS desktop hay khóa bản quyền thương mại.
   - Luôn chuyển đổi nội bộ sang **độ hấp thụ (Absorbance, `A`)** trên trục số sóng **tăng dần (`cm⁻¹`)**.
   - Nếu khối dữ liệu là truyền qua (`TR`): tự động phát hiện thang `0–100 %T` (khi phân vị 95% > `1.5`) để chia cho `100.0` trước khi tính `A = -log10(clip(T, 1e-6, 1.0))`.
   - Lưu đầy đủ siêu dữ liệu đo (`RES`, `ZFF`, `FXV`, `LXV`, `NPT`, `modality`) đi kèm đối tượng phổ để mọi tầng sau kiểm tra điều kiện vật lý.

2. **Mặt nạ phổ tường minh (Explicit Masking) & Cờ cắt vùng kiểm chứng:**
   - **Mặt nạ CO₂ hẹp:** `2295–2395 cm⁻¹` (không mở rộng xuống dưới `2295 cm⁻¹` nhằm bảo toàn tuyệt đối dải isocyanate `–N=C=O` ở `2245–2295 cm⁻¹`).
   - **Cửa sổ tinh thể Diamond ATR:** Gắn mặt nạ mềm/cứng vùng hấp thụ hai-phonon kim cương (`1900–2235 cm⁻¹`) khi `modality == "diamond_atr"`, ghi nhận riêng dải biên suy hao `2235–2295 cm⁻¹`.
   - **Ngưỡng cắt detector (`MCT`/`DTGS`):** Mọi luật kiểm chứng có đỉnh bắt buộc nằm ngoài `[min_wn, max_wn]` hoặc rơi vào vùng mặt nạ phải đặt `truncated_verification = True` (hoặc `MASKED_UNOBSERVABLE`) và **hạ trần độ tin cậy**, tuyệt đối không đánh giá là "vắng mặt".

3. **BOM nội bộ chỉ dùng hậu kiểm (Strictly Post-Hoc BOM):**
   - BOM linh kiện loa không được phép dùng làm tập ứng viên đóng hay hệ số ưu tiên (prior) trong bộ giải tách phổ.
   - Đầu ra vật lý (Cấp 1 → Cấp 2 → Cấp 3 + cờ tạp nhiễm phần dư) phải được kết luận độc lập trước; đối chiếu BOM chỉ chạy ở bước cuối để gắn cờ vận hành QC (`BOM_CONSISTENT`, `BOM_MISMATCH`, `OPEN_SET_CONTAMINANT`).

4. **Loại trừ khung quang học sóng điện từ nặng nề:**
   - Không tích hợp nghịch đảo hằng số điện môi Brendel–Bormann, ma trận truyền đa lớp Abeles/Fresnel, hay quy trình hiệu chuẩn đa chất lỏng. Ưu tiên tốc độ `<1–2 s/phổ` và khả năng triển khai trực tiếp trên máy tính QC tiêu chuẩn.

## Hệ quả

- **Tích cực:** Loại bỏ hoàn toàn lỗi chuyển đổi `%T`, bảo vệ phát hiện keo PU chưa đóng rắn hết (isocyanate tự do) và ngăn tạp nhiễm bị giấu dưới nhãn BOM.
- **Ràng buộc:** Các vòng tranh luận tiếp theo (`debates/001-...`, `ADR-0002+`) phải thiết kế bộ giải tách Stage 3 và hiệu chuẩn Stage 4 tương thích với mảng mặt nạ boolean `valid_mask` và `sigma_noise` do Stage 1 cung cấp.
