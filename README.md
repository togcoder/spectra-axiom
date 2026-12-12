# Spectra-Axiom

**Library-free, law-driven FTIR spectral identification and open-set contaminant screening for Bruker OPUS (`.0`) quality control.**

> *"Nếu đã là quy luật thì máy sẽ tính tốt hơn người."*

## Mục tiêu dự án

Khi đo ATR-FTIR hoặc micro-FTIR trên máy Bruker OPUS (`.0`) trong kiểm soát chất lượng (QC) sản xuất loa, chức năng **Library Search (HQI)** truyền thống thường:
- Phụ thuộc nặng vào thư viện phổ thương mại hàng chục nghìn phổ;
- Trả về danh sách ứng viên khó hiểu hoặc sai lệch khi mẫu là **hỗn hợp 2–3 thành phần** (nhựa nền + keo + chất độn khoáng + dầu/mỡ);
- Ép **chất lạ / tạp nhiễm ngoài quy trình** khớp gượng vào một vật liệu gần nhất trong thư viện.

**Spectra-Axiom** hướng tới một thuật toán chạy hoàn toàn offline bằng Python khoa học chuẩn (`NumPy`, `SciPy`, `scikit-learn` + thư viện đọc file `.0` mã nguồn mở), đưa ra quyết định trực tiếp dựa trên **quy luật quang phổ hóa–lý, giải tách hỗn hợp thưa không âm, và hiệu chuẩn độ tin cậy phân cấp**:

1. **Đọc trực tiếp file Bruker OPUS `.0`** (xử lý tự động `AB`/`TR`, thang `0–100 %T` vs `0–1`, sắp xếp số sóng tăng dần, mặt nạ vùng cắt detector/tinh thể, không cần mở phần mềm OPUS).
2. **Định danh phân cấp có kiểm soát độ tin cậy (Hierarchical Abstention):**
   - **Cấp 1 (Level 1):** Nhóm chức hóa học có chứng cứ đỉnh phổ rõ ràng (aliphatic C–H, vòng thơm, carbonyl ester/amide/urethane/anhydride, nitrile, isocyanate, siloxane, carbonate, talc/silicate...).
   - **Cấp 2 (Level 2):** Họ vật liệu / polymer / keo / cao su / chất độn khoáng.
   - **Cấp 3 (Level 3):** Vật liệu cụ thể (chỉ kết luận khi có đủ đỉnh phân biệt không bị che khuất và vượt độ phân giải máy; nếu không đủ chứng cứ sẽ tự động dừng ở Cấp 2 hoặc Cấp 1 thay vì đoán mò).
3. **Phát hiện tạp nhiễm mở (Open-Set) & Giải trình theo từng đỉnh:** Tách rõ đỉnh nào thuộc thành phần nào và đỉnh nào là phần dư chưa giải thích được.
4. **BOM nội bộ chỉ dùng hậu kiểm (Post-Hoc BOM):** Danh sách vật liệu linh kiện loa (BOM) tuyệt đối không ép không gian tìm kiếm; chỉ đối chiếu ở bước cuối để gắn nhãn phù hợp hay bất thường.
5. **Loại trừ các khung quang học sóng điện từ nặng nề:** Không dùng nghịch đảo ma trận truyền Abeles/Fresnel hay danh mục hằng số điện môi Brendel–Bormann đòi hỏi hiệu chuẩn đa chất lỏng phức tạp.

## Cấu trúc Repository

```text
spectra-axiom/
├── .github/workflows/
│   └── build-win11-portable.yml                       # Tự động build file .exe portable Win 11 (GitHub Actions)
├── README.md                                          # Tổng quan mục tiêu và cách chạy
├── adr/
│   ├── 0001-opus-ingestion-and-post-hoc-bom.md        # Quyết định nền tảng đọc .0 & BOM hậu kiểm
│   └── 0002-windows-11-portable-green-app.md          # Quyết định đóng gói .exe di động Windows 11
├── debates/
│   ├── 001-design-charter-and-architecture-tradeoffs.md # Vòng tranh luận #001 (5 trục kỹ thuật D1–D5)
│   ├── 002-green-app-portable-architecture.md         # Vòng tranh luận #002 (Đã chốt → ADR-0002)
│   ├── 003-ff-data-empirical-audit-and-l1-v02.md      # Vòng tranh luận #003 (Kiểm toán 247 phổ thực tế)
│   └── 004-stage3-unmixing-and-win11-green-app.md     # Vòng tranh luận #004 (Kết quả Stage 3–4 & Win 11 .exe)
├── docs/
│   └── architecture-synthesis.md                      # Tổng hợp 5 kiến trúc hàng đầu từ phiên nghiên cứu
├── src/spectra_axiom/
│   ├── opus_io.py                                     # Stage 1: Đọc .0 OPUS & JCAMP-DX, chuẩn hóa %T, mặt nạ, arPLS
│   ├── rules_l1.py                                    # Stage 2: 14 luật nhóm chức Cấp 1 (đỉnh cục bộ + FWHM + veto)
│   ├── unmix.py                                       # Stage 3–4: NNLS giới hạn lớp, phần dư r_C, open-set & BOM hậu kiểm
│   ├── gui_app.py                                     # Green App offline (giao diện kéo-thả .0 + đồ thị SVG trên Edge Win 11)
│   └── cli.py                                         # Giao diện dòng lệnh & khởi chạy Green App
├── tests/
│   └── test_stage1_and_l1.py                          # Bộ kiểm thử đơn vị cho Stage 1–4 & giao diện cục bộ
└── pyproject.toml
```

## Chạy thử nhanh (Offline)

### 1. Chạy trên máy QC Windows 11 không có Python (Green App `.exe`)
Tải tệp `spectra-axiom-win11-portable.exe` từ mục **Actions → Build Windows 11 Portable Green App (.exe) → Artifacts** (hoặc **Releases**), copy sang máy Windows 11 và **nhấn đúp để mở giao diện kéo-thả tệp `.0`** (chạy 100% cục bộ, không cần cài Python).

### 2. Chạy bằng Python trên máy phát triển
Mở giao diện Green App cục bộ:
```bash
PYTHONPATH=src python3 -m spectra_axiom.cli --gui
```

Chạy kiểm thử nhanh trên phổ tổng hợp hoặc một tệp `.0` thực tế (có hỗ trợ BOM hậu kiểm):
```bash
PYTHONPATH=src python3 -m spectra_axiom.cli --demo
PYTHONPATH=src python3 -m spectra_axiom.cli path/to/sample.0 --bom polyolefin,silicate_mineral
```

Chạy bộ test đơn vị:
```bash
PYTHONPATH=src pytest -q
```

## Quy trình tranh luận & phát triển liên tục

Mỗi vòng trao đổi kỹ thuật mới sẽ được ghi nhận thành một file đánh số tăng dần trong `debates/` (`001`, `002`, `003`, `004`...), các quyết định đã thống nhất sẽ chốt vào `adr/`, và thuật toán/kiểm thử sẽ được cập nhật trực tiếp trong `src/spectra_axiom/` và `tests/`.

