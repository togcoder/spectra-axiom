# Spectra-Axiom (`v0.3.0` — Frontier Lab)

**Library-free, law-driven FTIR spectral identification, first-principles chemical axioms, shift-elastic mixture unmixing, and open-set contaminant screening for Bruker OPUS (`.0`) quality control.**

> *"Nếu đã là quy luật thì máy sẽ tính tốt hơn người."*

## Đột phá kiến trúc `v0.3.0` (Không phụ thuộc thư viện thương mại)

Khi đo ATR-FTIR hoặc micro-FTIR trên máy Bruker OPUS (`.0`) trong kiểm soát chất lượng (QC) sản xuất loa, chức năng **Library Search (HQI)** truyền thống phụ thuộc vào thư viện hàng chục nghìn phổ, dễ lỗi trên hỗn hợp 2–3 thành phần, và ép dị vật lạ khớp gượng vào vật liệu gần nhất.

**Spectra-Axiom `v0.3.0`** giải quyết triệt để hoàn toàn offline bằng 4 tầng vật lý – toán học:

1. **Stage 1 — Đọc trực tiếp tệp Bruker OPUS `.0` & JCAMP-DX (`opus_io.py`):** Tự động nhận diện nhị phân OPUS vs. ASCII JCAMP-DX lưu đuôi `.0`, chuẩn hóa `%T → AB`, sắp xếp số sóng, mặt nạ CO₂ hẹp (`2295–2395 cm⁻¹`) bảo toàn cửa sổ isocyanate tự do (`2245–2295 cm⁻¹`), mặt nạ Diamond ATR (`1900–2235 cm⁻¹`), khử đường nền `arPLS` và ước lượng nhiễu `σ`.
2. **Stage 2 — 14 Luật Nhóm chức Cấp 1 có mặt nạ (`rules_l1.py`):** Dựa trên độ nổi đỉnh cục bộ, chiều cao tương đối, độ rộng bán đỉnh (FWHM), vùng phủ quyết (veto) và cơ chế `truncated_verification` khi phổ bị cắt đầu đo MCT.
3. **Stage 2.5 — Bộ Tiên đề Hóa–Lý Không Thư viện (`axioms.py`):**
   - **Thước đo điện tử Carbonyl:** Tự suy luận không thư viện từ Carbonate (`1776 cm⁻¹`) → Triglyceride (`1746 cm⁻¹`) → Acrylate/Polyester (`1724 cm⁻¹`) → Axit cacboxylic/Nhựa thông (`1694–1704 cm⁻¹`) → Amide/Protein (`1652 cm⁻¹`) → Muối kim loại Stearate (`1584 cm⁻¹`).
   - **Định lượng đóng rắn keo SGA Methacrylate (100% — 24/24 mẫu thực tế):** Bộ ba sạch nhiễu (`1638 cm⁻¹ C=C`, `1298 cm⁻¹`, `814 cm⁻¹ =CH₂` + dịch xanh `C=O`), miễn nhiễm với chồng lấn đỉnh amide `1640 cm⁻¹` ở keo biến tính urethane.
   - **Phát hiện lớp sáp bề mặt Paraffin (`WAX+`, 5/5 = 100%)** qua đỉnh `CH₂` đối xứng sắc nét (`2848–2852 cm⁻¹`) và **Cảnh báo Oxy hóa Hydrocarbon** (100% chính xác trên 247 phổ thực tế).
   - **Suy luận họ hóa chất De Novo** cho các dị vật chưa từng có trong cơ sở dữ liệu (`Copper Stearate`, `Stearic Acid`, `Rosin Flux`, `Olive Oil`, `Cellulose`, `Al₂O₃/TiO₂`).
4. **Stage 3 & 4 — Tách phổ Đàn hồi Dịch đỉnh (`±6 cm⁻¹`), Truy đuổi Đỉnh dư & Split-Conformal (`unmix.py`):**
   - **Cổng sàng lọc vật lý liên tầng (`Stage 2 + Axioms → Stage 3`):** Chặn `Al(OH)₃` hấp thụ nước/nhũ tương và chặn `PTFE` đánh tráo thủy tinh/PC.
   - **NNLS Truy đuổi Đỉnh dư Kép + Dịch chuyển Đàn hồi `±6 cm⁻¹`:** Cứu được các đỉnh nhọn diện tích nhỏ như vòng phenyl styrene `700 cm⁻¹` trong `MS (PMMA+PS)`, `MABS (PMMA+ABS)` và `PC+ABS` (`R² = 0.936–0.981`).
   - **Phân loại 5 nhánh phần dư mở (`95,0%` recall trên 80 dị vật thực tế)**, **Kiểm soát sai số Split-Conformal (`ConformalCalibrator`)**, và **BOM nội bộ chỉ dùng hậu kiểm (Post-Hoc BOM)**.

## Cấu trúc Repository

```text
spectra-axiom/
├── .github/workflows/
│   └── build-win11-portable.yml                       # Tự động build & phát hành .exe portable Win 11 (GitHub Releases)
├── README.md                                          # Tổng quan mục tiêu và hướng dẫn chạy
├── adr/
│   ├── 0001-opus-ingestion-and-post-hoc-bom.md        # Quyết định nền tảng đọc .0 & BOM hậu kiểm
│   └── 0002-windows-11-portable-green-app.md          # Quyết định đóng gói .exe di động Windows 11
├── debates/
│   ├── 001-design-charter-and-architecture-tradeoffs.md # Vòng tranh luận #001 (5 trục kỹ thuật D1–D5)
│   ├── 002-green-app-portable-architecture.md         # Vòng tranh luận #002 (Đã chốt → ADR-0002)
│   ├── 003-ff-data-empirical-audit-and-l1-v02.md      # Vòng tranh luận #003 (Kiểm toán 247 phổ thực tế)
│   ├── 004-stage3-unmixing-and-win11-green-app.md     # Vòng tranh luận #004 (Kết quả Stage 3–4 & Win 11 .exe)
│   └── 005-v03-frontier-axioms-shift-elastic-unmixing.md # Vòng tranh luận #005 (Đột phá tiên phong v0.3.0)
├── docs/
│   └── architecture-synthesis.md                      # Tổng hợp kiến trúc từ phiên nghiên cứu
├── src/spectra_axiom/
│   ├── opus_io.py                                     # Stage 1: Đọc .0 OPUS & JCAMP-DX, chuẩn hóa %T, mặt nạ, arPLS
│   ├── rules_l1.py                                    # Stage 2: 14 luật nhóm chức Cấp 1 (đỉnh cục bộ + FWHM + veto)
│   ├── axioms.py                                      # Stage 2.5: Tiên đề hóa lý không thư viện, đóng rắn SGA, sáp, oxy hóa
│   ├── unmix.py                                       # Stage 3–4: Cổng vật lý, NNLS dịch đỉnh ±6 cm⁻¹, Conformal & BOM
│   ├── gui_app.py                                     # Green App v0.3 offline (Bảng Tiên đề + Tạo Basis QC cục bộ 1 chạm)
│   └── cli.py                                         # Giao diện dòng lệnh & khởi chạy Green App
├── tests/
│   └── test_stage1_and_l1.py                          # Bộ kiểm thử đơn vị toàn diện Stage 1–4, Axioms & GUI
└── pyproject.toml
```

## Chạy thử nhanh (100% Offline)

### 1. Chạy trên máy QC Windows 11 không có Python (Green App `.exe` — 1 Click)
Tải trực tiếp `spectra-axiom-win11-portable.exe` từ trang **[GitHub Releases](https://github.com/togcoder/spectra-axiom/releases)**, copy sang máy Windows 11 và **nhấn đúp để mở giao diện kéo–thả tệp `.0`**:
- Chạy ngay không cần cài Python hay mở cổng mạng.
- Hỗ trợ nút **"Tạo Basis QC cục bộ (.0 → .json)"** ngay trên giao diện để hiệu chuẩn theo vật liệu nội bộ nhà máy mà không bao giờ tải phổ ra ngoài.

### 2. Chạy bằng Python trên máy phát triển
```bash
PYTHONPATH=src python3 -m spectra_axiom.cli --gui
PYTHONPATH=src python3 -m spectra_axiom.cli --demo
PYTHONPATH=src python3 -m spectra_axiom.cli path/to/sample.0 --bom polyolefin,silicate_mineral
PYTHONPATH=src pytest -q
```
