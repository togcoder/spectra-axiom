# Debate #003: Kiểm toán Thực nghiệm trên 247 Phổ Xưởng & Nâng cấp Stage 1–2 (v0.2)

- **Ngày mở:** 2026-12-12
- **Trạng thái:** Đang mở tranh luận → Chuẩn bị thiết kế Stage 3 (Unmixing) & Bản build Win 11 `.exe`
- **Lưu ý bảo mật dữ liệu:** Tài liệu này chỉ ghi nhận thống kê tổng hợp và quy luật phổ học đã kiểm chứng; **không** đưa các tệp phổ `.0` nội bộ của xưởng lên kho công khai.

---

## 1. Đặc tả vật lý đo được trên bộ dữ liệu thực tế (247 phổ, 5 nhóm QC)

| Nhóm vật liệu QC | Số lượng phổ | Đại diện điển hình |
| :--- | ---: | :--- |
| Nhựa kỹ thuật (`Resin`) | 60 | PE, PP, PS, ABS, HR-ABS, PC, PET, PBT, PMMA, PA6/12, POM, PEI, PI (Kapton/Upilex), PPS, PEEK, PES/PSU, LCP, PTFE, PP+GF25+Mica |
| Cao su / Elastomer (`Elastomer`) | 24 | TPS, TPO, TPU, TPC, NR+Talc+Silica, SBR, IIR, FKM, Silicone RTV, ACM, TPVC+CaCO₃, Phthalates |
| Chất độn vô cơ (`Inorganic`) | 10 | CaCO₃, SiO₂, Talc, Mica tổng hợp/vàng, Sợi thủy tinh (GF), Al₂O₃, Al(OH)₃, MgO, TiO₂ |
| Keo dán (`Adhesive`) | 73 | CR+Phenolic (+Al(OH)₃/Sb₂O₃), SBR/SBR+Phenolic, IIR/NBR+Phenolic, Acrylic emulsion (BA), SGA (Methacrylate+Elastomer/NBR — đủ bộ Phần A, Phần B, Cured, Surface Wax) |
| Tạp nhiễm ngoại lai (`Foreign`) | 80 | Da/tóc/gàu/nấm mốc (protein, chitin), giấy/bông (cellulose), mỹ phẩm/kem chống nắng (silicone, dầu khoáng, nước), dầu máy/sáp paraffin/flux nhựa thông, thủy tinh, thực phẩm (triglyceride, tinh bột, đường) |
| **Tổng cộng** | **247** | **100% đọc thành công (`247/247`, `0` lỗi) sau bản vá v0.2** |

### Phát hiện kỹ thuật quan trọng cho Stage 1 (đã vá trong `opus_io.py`)
1. **Khóa khối dữ liệu hấp thụ:** `246/247` phổ nhị phân OPUS lưu dữ liệu hấp thụ dưới khóa `'a'` (không phải `'ab'`), trục số sóng đã sắp xếp tăng dần.
2. **Tệp JCAMP-DX mang đuôi `.0`:** `1/247` tệp (`PBT`) là tệp văn bản ASCII chuẩn `##JCAMP-DX=5.01` nhưng lưu đuôi `.0`. Kiểm tra magic bytes (`\x0a\x0a\xfe\xfe` vs `##TITLE=`) giúp đạt tỷ lệ đọc **100% (`247/247`)** và chặn triệt để lỗi đệ quy trong thư viện đọc OPUS.
3. **Ngưỡng cắt số sóng thấp:** `197/246` (~80%) phổ bắt đầu từ **`650 cm⁻¹`** (đặc trưng micro-FTIR MCT / ZnSe ATR), `38/246` từ `500 cm⁻¹`. Bước lấy mẫu thực tế chủ yếu `0.964 cm⁻¹` (147 phổ) và `1.929 cm⁻¹` (91 phổ); `RES = 4.0 cm⁻¹` (86 phổ), `2.0 cm⁻¹` (7 phổ), còn lại là phổ chuyển từ JDX không ghi header `RES`.
4. **Dải nhiễu & biên độ thực tế:** Nhiễu nền `sigma_noise` trung vị rất thấp (`0.00003`, `p95 = 0.00017`), trong khi đỉnh cao nhất `y_max` trải rộng hơn 150 lần (`0.017` ở sáp/dầu mỏng tới `2.76` ở mẫu dày).

---

## 2. Kết quả nâng cấp Stage 2 (v0.1 → v0.2): Đỉnh cục bộ + Độ nổi tương đối + FWHM

Bản v0.1 dùng ngưỡng độ hấp thụ tuyệt đối (`min_abs = 0.015`) lấy cực đại cửa sổ đã gây bùng nổ dương tính giả trên sườn đỉnh của polymer mạnh và bỏ sót các phổ tiếp xúc yếu (`y_max ~ 0.026`). Bản **v0.2** chuyển sang phát hiện **đỉnh cục bộ (`find_peaks`)** kèm tỷ lệ chiều cao tương đối (`rel_height`), độ nổi cục bộ (`rel_prominence`), độ rộng nửa đỉnh (`FWHM`) và băng loại trừ (`veto`).

| Chỉ số kiểm chứng (247 phổ thực tế) | Bản v0.1 | Bản v0.2 | Ý nghĩa thực chiến |
| :--- | :--- | :--- | :--- |
| Tỷ lệ đọc thành công | `246/247` | **`247/247` (`100%`)** | Hỗ trợ đồng thời OPUS nhị phân và JCAMP-DX đuôi `.0` |
| Thời gian xử lý trung vị / p95 (CPU đơn) | Chưa đo | **`109.5 ms` / `117.6 ms`** | Đạt nhanh gấp ~9 lần mục tiêu `<1 s/phổ` |
| Dương tính nhóm `siloxane_pdms` | 149 phổ (nhiễu nặng) | **6 phổ** (`5/6` có silicone thực) | Nhờ khóa đỉnh sắc Si–CH₃ `1260 cm⁻¹` (`FWHM <= 30 cm⁻¹`) |
| Dương tính nhóm `carbonate_caco3` | 112 phổ (nhiễu nặng) | **4 phổ** (`3/3` CaCO₃/TPVC thực + 1 near-hit) | Khóa bộ ba `1435` + đỉnh sắc `875` & `712 cm⁻¹` |
| Dương tính nhóm `imide_carbonyl` | Chưa có | **8 phổ** (PEI, Kapton, Upilex, Midfil, HR-ABS) | Bắt trúng cả đồng trùng hợp maleimide trong `HR-ABS` |
| Dương tính nhóm `nitrile_cn` | 15 phổ | **10 phổ** (ABS, NBR, SGA PMMA+NBR) | Loại bỏ gần hết nhiễu giả trên nhựa không có nhóm nitrile |
| Dương tính giả `isocyanate_nco` | 3 phổ | **0 phổ** | Sạch tuyệt đối khi không có isocyanate tự do |
| Kiểm thử đơn vị (`pytest`) | `5 passed` | **`7 passed` (`4.17 s`)** | Bao gồm kiểm thử JCAMP-DX, sáp yếu và tách silicate/silicone |

---

## 3. Ba giới hạn vật lý của Cấp 1 đã lộ diện (chuyển thẳng sang Tranh luận Stage 3)

1. **Vùng `1000–1250 cm⁻¹` chồng lấn mạnh giữa `Si–O` vô cơ, `C–O–C` polymer hữu cơ và `C–F` fluoropolymer:**
   - Trong v0.2, `silicate_inorganic` vẫn chạm 65 phổ (gồm PC, PET, PBT, POM) và `fluorocarbon_cf` chạm PC (`C=O` ở `1770 cm⁻¹`) và PES/PSU (`SO₂` ở `1150 cm⁻¹`).
   - **Bài học cốt lõi:** Luật Cấp 1 chỉ nên khóa nhóm chức sạch ở mức **mô tả chứng cứ + loại trừ cứng**, còn việc tách **nhựa hữu cơ vs. hỗn hợp nhựa + sợi thủy tinh/mica (`Rec PP + GF25 + PD15`)** hay **SGA Phần A / Phần B / Cured / Lớp sáp bề mặt** bắt buộc phải giao cho **Stage 3 (Unmixing theo cơ sở vật lý/họ vật liệu)**.
2. **Oxit kim loại tinh khiết (`Al₂O₃`, `MgO`, `TiO₂`) nằm dưới ngưỡng cắt `650 cm⁻¹`:**
   - Hệ thống trả về không có nhóm hữu cơ nào (`ZERO_L1`) là hành vi **trung thực về vật lý**; Stage 2 cần gắn thêm nhãn cảnh báo `far_ir_inorganic_cutoff_warning` khi phổ chỉ có sườn tăng ở sát biên `650 cm⁻¹` mà không có đỉnh hữu cơ.
3. **Nước / dung dịch ẩm (`Soup`, `Fish Sauce`, `Soy Sauce`, `NIVEA Cream`) và da/nấm mốc:**
   - Bộ dữ liệu thực tế cho thấy tạp nhiễm sinh học/ẩm (`H1`, `H3`, `H6`, `H7`) chiếm tỷ trọng rất lớn ở xưởng loa — xác nhận nhánh phân loại phần dư 4 chiều trong **D4** (tách riêng `ẩm/nước`, `protein/sinh học`, `dầu/sáp`, `tạp nhiễm chưa biết`) là cực kỳ thiết thực.

---

## 4. Đề xuất bước tiếp theo cho vòng kế tiếp

1. **Siết nốt 2 luật loại trừ Cấp 1 (`silicate_inorganic`, `fluorocarbon_cf`) + thêm cờ cảnh báo oxit kim loại dưới `650 cm⁻¹`.**
2. **Thiết kế và chạy thử Stage 3 (Unmixing Cấp 2 → Cấp 3 + Open-Set Contaminant Gate)** dùng ngay bộ 247 phổ (đánh giá chéo theo họ vật liệu + kiểm tra hỗn hợp có sẵn như `PC+ABS`, `Rec PP+GF25+PD15`, `TPVC+CaCO₃`, `CR+Phenolic+Al(OH)₃`, `SGA Cured vs A/B/Wax` và tách nhóm `Foreign` làm tập open-set!).
3. **Dựng bản MVP Windows 11 `.exe` portable đầu tiên (theo `ADR-0002` Chặng A)** đọc trực tiếp file `.0` kéo-thả trên máy QC.
