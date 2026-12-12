# Debate #004: Kiểm chứng Thực nghiệm Stage 3–4 (Unmixing + Open-Set) & Phát hành Green App Win 11 v0.2

- **Ngày mở:** 2026-12-12
- **Trạng thái:** Đang mở tranh luận (Open — tập trung 3 lỗi thực chiến vừa phát hiện cho bản v0.3)
- **Đóng góp chính trong v0.2:**
  - Hoàn thiện bộ giải tách **Stage 3** (`src/spectra_axiom/unmix.py`): NNLS giới hạn số lớp bất biến biên độ (`K <= 3`), kiểm tra sụt giảm không refit (`ΔR²`), kiểm tra hoán đổi (`swap_margin`), tùy chọn hiệu chỉnh độ sâu phim mỏng Harrick (`exp(-c·ν̃/1000)`).
  - Hoàn thiện **Stage 4**: Cổng tạp nhiễm mở trên phần dư chỉ gồm thành phần tin cậy (`r_C`) với cửa sổ chống gợn dịch đỉnh ATR `±6 cm⁻¹`, phân nhánh phần dư 4 chiều và đối chiếu BOM thuần hậu kiểm.
  - Hoàn thiện **Green App offline Windows 11** (`src/spectra_axiom/gui_app.py`) + quy trình GitHub Actions `windows-latest` tự động đóng gói `spectra-axiom-win11-portable.exe`.

---

## 1. Kết quả kiểm chứng Stage 2–4 trên 247 phổ thực tế (Không rò rỉ dữ liệu)

### A. Độ đặc hiệu luật Cấp 1 sau siết băng loại trừ (v0.2.1)
- **`fluorocarbon_cf`:** Đạt **`1/1`** — chỉ kích hoạt duy nhất trên **`PTFE`** (loại sạch toàn bộ dương tính giả trên PC và PES/PSU).
- **`silicate_inorganic`:** Giảm từ `65` xuống **`10` phổ**, trong đó **`8/10`** là khoáng/thủy tinh thực (`SiO₂`, `Talc`, `Synthetic Mica`, `Gold Mica`, `Glass Fiber`, `Kaolin`, `E-Glass`, `Soda-Lime Glass`); chỉ còn 2 polymer không carbonyl/aromatic là `POM` và `PPS`.
- **Cảnh báo oxit vô cơ xa-IR (`<650 cm⁻¹`):** Tự động gắn `far_ir_cutoff_warning = True` trên `Al₂O₃` và `TiO₂`.

### B. Giải tách hỗn hợp chưa từng thấy (Cơ sở thuần 21 đơn chất — loại hoàn toàn hỗn hợp & ngoại lai)
*(Tốc độ xử lý Stage 3+4 sau tiền xử lý: trung vị **`9.96 ms`**, p95 **`13.33 ms`** → tổng toàn tuyến ~`120 ms/phổ`)*

| Mẫu hỗn hợp thực tế (chưa từng đưa vào cơ sở) | Kết quả Stage 3 (21 đơn chất) | `R²` | Cấp kết luận | Nhận xét vật lý |
| :--- | :--- | ---: | :--- | :--- |
| `Rec PP-(GF25+PD15)_TOYOINK` | `PP (50%) + Mica PD (50%)` | `0.961` | `LEVEL_3_SPECIFIC` (`0.96`) | Tách chính xác nhựa nền + chất độn mica |
| `Rec PP-(GF25+PD15)_Molded` | `PP (78%) + Mica PD (22%)` | `0.970` | `LEVEL_3_SPECIFIC` (`0.97`) | Tách chính xác nhựa nền + chất độn mica |
| `Rec PP-(GF)_Pellet B` | `PP (100%)` | `0.962` | `LEVEL_3_SPECIFIC` (`0.97`) | Bề mặt hạt chưa nghiền chỉ lộ PP (khớp ghi chú GF cần nghiền) |
| `PC + PET` | `PC (56%) + PET (44%)` | `0.870` | `OPEN_SET_ALERT` | Tách đúng cả 2 nhựa (dừng cảnh báo do dịch đỉnh C=O giữa blend) |
| `TPVC (PVC + Plasticizer + CaCO₃)` | `CaCO₃ (61%) + DOP (39%)` | `0.857` | `OPEN_SET_ALERT` | Tách đúng độn + chất hóa dẻo, đồng thời **báo động đúng** vì PVC chưa có trong cơ sở |
| `MS (PMMA+PS)` / `MABS (PMMA+ABS)` | `PMMA (100%)` + `unexp=0.39–0.46` | `0.90–0.94` | `OPEN_SET_ALERT` | Không đoán sai thành 100% PMMA: cổng phần dư chặn lại nhờ đỉnh styrene chưa giải thích |

*(Thử nghiệm thêm với **cơ sở vật lý thuần túy 0 phổ thư viện** gồm 17 đường cong tổng hợp sách giáo khoa: vẫn tách đúng `PC+PET` `48%/52%`, `MABS` `PMMA 77% + ABS 23%`, và `Rec PP-(GF25+PD15)` `PP 50–76% + Silicate 24–50%` ở mức `R² = 0.82–0.87`!)*

### C. Bắt tạp nhiễm mở trên 80 mẫu `Foreign` chưa từng thấy
- Ngưỡng nghiêm ngặt (`open_set_peak_thresh = 0.18`): bắt **`77/80` (`96.2%`)** — 3 mẫu không báo động chính là **túi PE (`R²=1.00`)**, **sợi thủy tinh E-Glass (`R²=1.00`)** và **kính Soda-Lime (`R²=0.989`)** (đều trùng bản chất hóa học với đơn chất trong cơ sở).
- Ngưỡng cân bằng (`open_set_peak_thresh = 0.25`, `±6 cm⁻¹` ripple guard): bắt **`72/80` (`90.0%`)**, phân nhánh phần dư gồm `29` sinh học/protein/lipid, `12` oxy hóa/carbonyl, `4` ẩm/nước, `27` tạp nhiễm lạ.

---

## 2. Ba điểm yếu thực chiến phát hiện từ 80 mẫu ngoại lai & hỗn hợp (Trọng tâm v0.3)

1. **Ràng buộc nhất quán Cấp 1 → Cấp 3 (Cross-Stage Physics Guard):**
   - Với ngưỡng `0.25`, có 4 mẫu tạp nhiễm bị khớp gượng vào chất vô cơ (`Copy Paper` → `Mica + Al(OH)₃ + CaCO₃`; `Fish Sauce` → `Al(OH)₃`; `NIVEA Cream` → `Al(OH)₃ + PE + PA6`) và `PC+ABS` kéo nhầm `PTFE (40%)` vào dải `1160–1220 cm⁻¹` của PC.
   - **Hướng sửa cho v0.3:** Áp dụng **khóa nhất quán vật lý từ Cấp 1 sang Cấp 3** — ví dụ: không cho `Al(OH)₃` hấp thụ vùng ẩm `3350 cm⁻¹` nếu mẫu có đỉnh H–O–H tự do `1640 cm⁻¹` hoặc không có đỉnh sắc gibbsite; và hạ trọng số `PTFE` khi không có dải đối xứng C–F độc lập khỏi C=O polycarbonate.
2. **Đỉnh phụ yếu có ý nghĩa hóa học cao (`PS/ABS` trong `MS`/`MABS`):**
   - Trong `MS (PMMA+PS)`, vòng thơm `700 cm⁻¹` của styrene rất đặc trưng nhưng năng lượng toàn phổ chiếm `< 4%` tổng `L2` nên ngưỡng `min_delta_r2 = 0.04` bỏ qua thành phần thứ 2.
   - **Hướng sửa cho v0.3:** Bổ sung **điều kiện nhập thành phần theo độ giảm đỉnh phần dư cục bộ** (nhập thêm thành phần nếu nó triệt tiêu >= `50%` một đỉnh phần dư mạnh `>= 0.25 * y_max`, ngay cả khi `ΔR²` toàn phổ chỉ `0.015–0.03`).
3. **Chặng B Green App (`ADR-0002`):**
   - Bản Chặng A (`spectra-axiom-win11-portable.exe` qua GitHub Actions `windows-latest`) đã sẵn sàng chạy kéo-thả `.0` trên Windows 11 không cần Python. Sau khi chốt 2 cải tiến thuật toán v0.3 ở trên, tiến hành xuất Golden Vectors để chuyển lõi sang Rust + Tauri v2 (~6–10 MB).
