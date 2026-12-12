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
├── README.md                                          # Tổng quan mục tiêu và cách chạy
├── adr/
│   ├── 0001-opus-ingestion-and-post-hoc-bom.md        # Quyết định nền tảng đọc .0 & BOM hậu kiểm
│   └── 0002-windows-11-portable-green-app.md          # Quyết định đóng gói .exe di động Windows 11
├── debates/
│   ├── 001-design-charter-and-architecture-tradeoffs.md # Vòng tranh luận #001 (5 trục kỹ thuật D1–D5)
│   └── 002-green-app-portable-architecture.md         # Vòng tranh luận #002 (Đã chốt → ADR-0002)
├── docs/
│   └── architecture-synthesis.md                      # Tổng hợp 5 kiến trúc hàng đầu từ phiên nghiên cứu
├── src/spectra_axiom/
│   ├── opus_io.py                                     # Giai đoạn 1: Đọc .0, tiền xử lý, chuẩn hóa %T, ước lượng nhiễu
│   ├── rules_l1.py                                    # Giai đoạn 2: Luật nhóm chức Cấp 1 nhận biết mặt nạ phổ
│   └── cli.py                                         # Giao diện dòng lệnh chạy thử (.0 hoặc --demo)
├── tests/
│   └── test_stage1_and_l1.py                          # Bộ kiểm thử đơn vị cho tiền xử lý & luật Cấp 1
└── pyproject.toml
```

## Chạy thử nhanh (Offline)

Chạy kiểm thử trên phổ tổng hợp (khi chưa tải file `.0` thực tế):

```bash
PYTHONPATH=src python3 -m spectra_axiom.cli --demo
```

Chạy kiểm tra trực tiếp trên một file Bruker OPUS `.0` (khi đã cài `brukeropus` hoặc `opusFC`):

```bash
PYTHONPATH=src python3 -m spectra_axiom.cli path/to/sample.0 --modality diamond_atr
```

Chạy bộ test đơn vị:

```bash
PYTHONPATH=src pytest -q
```

## Quy trình tranh luận & phát triển liên tục

Mỗi vòng trao đổi kỹ thuật mới sẽ được ghi nhận thành một file đánh số tăng dần trong `debates/` (`002-...`, `003-...`), các quyết định đã thống nhất sẽ chốt vào `adr/`, và thuật toán/kiểm thử sẽ được cập nhật trực tiếp trong `src/spectra_axiom/` và `tests/`.
