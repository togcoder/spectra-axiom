# Spectra-Axiom (`v0.4.0` — Full-Spectrum Forensics & Bilingual Industrial Lab)

**Library-free, law-driven FTIR spectral identification, full-spectrum (`500–3800 cm⁻¹`) forensics & microstructure diagnostics, automated basis purity auditing, shift-elastic mixture unmixing, and bilingual Vietnamese/English QC reporting for Bruker OPUS (`.0`).**

> *"Nếu đã là quy luật thì máy sẽ tính tốt hơn người."*

## Đột phá kiến trúc `v0.4.0` (Khai thác toàn diện tệp Bruker OPUS `.0` — 100% Offline)

Khi đo ATR-FTIR hoặc micro-FTIR trên máy Bruker OPUS (`.0`) trong kiểm soát chất lượng (QC) sản xuất loa, chức năng **Library Search (HQI)** truyền thống phụ thuộc vào thư viện hàng chục nghìn phổ, dễ lỗi trên hỗn hợp 2–3 thành phần, bỏ qua hoàn toàn lịch sử chỉnh sửa/bão hòa ẩn trong header nhị phân, và ép dị vật lạ khớp gượng vào vật liệu gần nhất.

**Spectra-Axiom `v0.4.0`** khai thác triệt để cả 5 tầng vật lý – toán học – pháp y tệp đo hoàn toàn offline:

1. **Stage 1 — Đọc trực tiếp tệp Bruker OPUS `.0` & JCAMP-DX (`opus_io.py`):** Tự động nhận diện nhị phân OPUS vs. ASCII JCAMP-DX lưu đuôi `.0`, lưu giữ nguyên vẹn phổ gốc ở độ phân giải tự nhiên (`raw_wavenumbers`/`raw_absorbance`), trích xuất metadata nhị phân (`HIS`, `RES`, `FXV`, `LXV`, `MXY`, `MNY`), tự giải mã tiếng Nhật **Shift-JIS (`CP932`)** trong `SNM`/`CNM` (`247/247` không lỗi font), mặt nạ CO₂ hẹp (`2295–2395 cm⁻¹`) bảo toàn cửa sổ isocyanate tự do (`2245–2295 cm⁻¹`), mặt nạ Diamond ATR (`1900–2235 cm⁻¹`) và khử đường nền `arPLS`.
2. **Stage 1.5 (MỚI `v0.4`) — Pháp y Tệp đo & Bộ Kiểm duyệt Chất chuẩn Tự động (`forensics.py`):**
   - Phát hiện **bão hòa quang học (`Max A > 1.80`)** kèm tự động giảm trọng số vùng bão hòa (`0.35`) khi giải NNLS, **hố âm trừ nền sai (`Min A < -0.05`)**, **chỉnh sửa đường thẳng CO₂ (`max |d²A| < 10⁻⁵`)**, **lịch sử thao tác OPUS `HIS`** và **nghiêng nền tán xạ Mie/Rayleigh (`|Δbase| > 0.20`)**.
   - **Automated Basis Purity Auditor** tích hợp trực tiếp vào nút *"Tạo Basis QC cục bộ"*: tự động báo `REJECT_RECOMMENDED` khi phát hiện mẫu chuẩn nhựa bị nhiễm chéo (vd: chuẩn `PMMA` chứa vòng thơm styrene `700 cm⁻¹ = 0.40`, `1495 cm⁻¹ = 0.34`) hoặc báo `WARNING` khi chuẩn bị bão hòa quang học (`Max A = 2.76`).
3. **Stage 2 & 2.5 — 14 Luật Nhóm chức Cấp 1 (`rules_l1.py`) + Bộ Tiên đề Hóa–Lý Không Thư viện (`axioms.py`):**
   - **Thước đo điện tử Carbonyl:** Tự suy luận không thư viện từ Carbonate (`1776 cm⁻¹`) → Triglyceride (`1746 cm⁻¹`) → Acrylate/Polyester (`1724 cm⁻¹`) → Axit cacboxylic/Nhựa thông (`1694–1704 cm⁻¹`) → Amide/Protein (`1652 cm⁻¹`) → Muối kim loại Stearate (`1584 cm⁻¹`).
   - **Định lượng đóng rắn keo SGA Methacrylate (`24/24 = 100%`)**, **Phát hiện lớp sáp bề mặt Paraffin (`WAX+`, `5/5 = 100%`)** và **Cảnh báo Oxy hóa Hydrocarbon (`100%` precision/recall trên 247 phổ)**.
4. **Full-Spectrum (`500–3800 cm⁻¹`) Vi cấu trúc, Lão hóa & Đạo hàm bậc 2 (`forensics.py`):**
   - **Vùng Hồng ngoại Xa Far-IR (`500–645 cm⁻¹`):** Xác nhận chính xác `100%` liên kết `C–Cl` của PVC (`616 cm⁻¹`) và `CF₂` của Teflon PTFE (`508 cm⁻¹`, 0 dương tính giả trên 247 phổ).
   - **Đỉnh kim O–H Khoáng/Oxit (`3600–3765 cm⁻¹`):** Tách sạch **Bột tan Talc** (`3676 cm⁻¹`), **Đất sét Kaolin** (`3688 cm⁻¹`), **Mica** (`3618–3626 cm⁻¹`), **Bột MgO đã hút ẩm thành Brucite `Mg(OH)₂`** (`3698 cm⁻¹`), **TiO₂ bề mặt** (`3748 cm⁻¹`) và **Polyimide Upilex** (`3624 cm⁻¹`).
   - **Chỉ số Lão hóa & Kết tinh Polymer:** `Carbonyl Aging Index (A1715/A1460)` phân tầng rõ PP nguyên sinh (`0.000`) với các lô PP tái chế lão hóa nhiệt (`0.025–0.237`); `PP Isotacticity (A998/A973)`, `PET Crystallinity (A1340/A1410)`, `ABS/HIPS Butadiene Retention (A966/A700)`, tỷ số xuyên sâu ATR (`2800–3050 / 950–1500 cm⁻¹`), tìm vai đỉnh ẩn bằng **đạo hàm bậc 2 Savitzky–Golay (`d²A/dν²`)**, và ước lượng **độ dày màng mỏng bằng vân giao thoa Fabry–Pérot** (`62.6–88.0 µm`).
5. **Stage 3 & 4 — Tách phổ Toàn dải (`650–3760 cm⁻¹`) Đàn hồi Dịch đỉnh (`±6 cm⁻¹`), Split-Conformal & Danh pháp Song ngữ (`unmix.py`, `nomenclature.py`):**
   - Tách chính xác các hỗn hợp công nghiệp chưa từng học (`MS`, `MABS`, `PC+ABS`, `PC+PET`, `Rec PP + Mica`, `Rec PP + CaCO₃`: `R² = 0.936–0.983`), sàng lọc mở **`76/80` (`95,0%`)** dị vật thực tế theo 5 nhánh song ngữ Việt–Anh, hậu kiểm BOM (`Post-Hoc BOM`), và hiển thị tên thực dụng nhà máy kèm vai trò linh kiện loa.
   - Tốc độ thực tế trên CPU offline (`n = 247`): trung vị **`25,3 ms`** / phổ cho toàn bộ Stage 1.5–4.

## Cấu trúc Repository

```text
spectra-axiom/
├── .github/workflows/
│   └── build-win11-portable.yml                         # Tự động build & phát hành .exe portable Win 11 (GitHub Releases)
├── README.md                                            # Tổng quan mục tiêu và hướng dẫn chạy
├── adr/
│   ├── 0001-opus-ingestion-and-post-hoc-bom.md          # Quyết định nền tảng đọc .0 & BOM hậu kiểm
│   └── 0002-windows-11-portable-green-app.md            # Quyết định đóng gói .exe di động Windows 11
├── debates/
│   ├── 001-design-charter-and-architecture-tradeoffs.md # Vòng tranh luận #001 (5 trục kỹ thuật D1–D5)
│   ├── 002-green-app-portable-architecture.md           # Vòng tranh luận #002 (Đã chốt → ADR-0002)
│   ├── 003-ff-data-empirical-audit-and-l1-v02.md        # Vòng tranh luận #003 (Kiểm toán 247 phổ thực tế)
│   ├── 004-stage3-unmixing-and-win11-green-app.md       # Vòng tranh luận #004 (Kết quả Stage 3–4 & Win 11 .exe)
│   ├── 005-v03-frontier-axioms-shift-elastic-unmixing.md# Vòng tranh luận #005 (Đột phá tiên phong v0.3.0)
│   └── 006-v04-full-spectrum-forensics-bilingual-lab.md # Vòng tranh luận #006 (Pháp y toàn phổ & Song ngữ v0.4.0)
├── docs/
│   └── architecture-synthesis.md                        # Tổng hợp kiến trúc từ phiên nghiên cứu
├── src/spectra_axiom/
│   ├── opus_io.py                                       # Stage 1: Đọc .0 OPUS & JCAMP-DX, bảo toàn độ phân giải gốc, CP932, arPLS
│   ├── forensics.py                                     # Stage 1.5 & Toàn phổ: Pháp y tệp đo, Far-IR, O-H khoáng, Lão hóa, 2nd-Deriv, Purity Auditor
│   ├── nomenclature.py                                  # Tầng danh pháp song ngữ công nghiệp Việt–Anh & vai trò sản xuất loa
│   ├── rules_l1.py                                      # Stage 2: 14 luật nhóm chức Cấp 1 (đỉnh cục bộ + FWHM + veto)
│   ├── axioms.py                                        # Stage 2.5: Tiên đề hóa lý không thư viện, đóng rắn SGA, sáp, oxy hóa
│   ├── unmix.py                                         # Stage 3–4: NNLS 650–3760 cm⁻¹ dịch đỉnh ±6 cm⁻¹, khử bão hòa, Conformal & BOM
│   ├── gui_app.py                                       # Green App v0.4.0 offline song ngữ (Pháp y + Vi cấu trúc + Biểu đồ 400–4000 cm⁻¹)
│   └── cli.py                                           # Giao diện dòng lệnh & khởi chạy Green App
├── tests/
│   └── test_stage1_and_l1.py                            # 13 kiểm thử đơn vị toàn diện Stage 1–4, Forensics, Axioms & GUI
└── pyproject.toml
```

## Chạy thử nhanh (100% Offline)

### 1. Chạy trên máy QC Windows 11 không có Python (Green App `.exe` — 1 Click)
Tải trực tiếp `spectra-axiom-win11-portable.exe` (và `SHA256SUMS.txt`) từ trang **[GitHub Releases](https://github.com/togcoder/spectra-axiom/releases)**, copy sang máy Windows 11 và **nhấn đúp để mở giao diện kéo–thả tệp `.0`**:
- Chạy ngay không cần cài Python, không cần quyền Admin hay kết nối mạng.
- Hỗ trợ nút **"Tạo Basis QC cục bộ (.0 → .json)"** tích hợp **Bộ Kiểm duyệt Độ tinh khiết Chuẩn gốc Tự động** ngay trên máy nội bộ nhà máy.

### 2. Chạy bằng Python trên máy phát triển
```bash
PYTHONPATH=src python3 -m spectra_axiom.cli --gui
PYTHONPATH=src python3 -m spectra_axiom.cli --demo
PYTHONPATH=src python3 -m spectra_axiom.cli path/to/sample.0 --bom polyolefin,silicate_mineral
PYTHONPATH=src pytest -q
```
