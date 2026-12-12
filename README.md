<div align="center">

# Spectra-Axiom

**Library-free FTIR identification for Bruker OPUS (`.0`) spectra, driven by physical and chemical rules. Runs offline on Windows 11 and exports an 8D report in one click.**

![version](https://img.shields.io/badge/version-0.6.0-0284c7) ![python](https://img.shields.io/badge/python-%E2%89%A53.10-3776ab) ![platform](https://img.shields.io/badge/Windows%2011-portable%20.exe-7c3aed) ![offline](https://img.shields.io/badge/100%25-offline-059669)

[Download the .exe](https://github.com/togcoder/spectra-axiom/releases) · [Run with Python](#2-chạy-bằng-python-trên-máy-phát-triển) · [Architecture notes](docs/architecture-synthesis.md) · [Design debates](debates/)

</div>

## Workflow

![Workflow: measure, open the Green App, pick a mode, read results, export 8D](docs/assets/workflow.svg)

## Architecture

![Architecture: input, four-stage analysis core, lab tools, interfaces and output](docs/assets/architecture.svg)

## Features

| Green App tab | What it does | Module | CLI |
|---|---|---|---|
| 1 · Single sample | Identifies the material across `500–3800 cm⁻¹` and flags measurement artifacts | `opus_io` → `unmix` | `sample.0 --modality ge_atr` |
| 2 · Glue subtraction | Removes a glue or matrix spectrum: `R = A − α·B(ν + δ)` | `lab_tools` | `--subtract pure_glue.0` |
| 3 · Compare | Formula `A vs B`, depth profiling `Ge vs Di`, lot drift | `lab_tools` | `--compare bulk_di.0` |
| 4 · Folder search | Finds the closest match in an in-house reference folder | `lab_tools` | `--search-dir <folder>` |
| 5 · KK recovery | Repairs phase-distorted spectra from black, ceramic or micro samples | `frontier_physics` | `--kk-recover` |
| 6 · MCR-ALS unmixing | Splits 3–10 spots into pure component spectra without a pure `B` | `frontier_physics` | `--mcr-als s1.0 s2.0 …` |
| Tabs 1, 2, 3, 5, 6 | A4 8D report with SVG plots and the `SHA-256` of the source file | `report_8d` | `--report-8d report.html` |

> The original README follows below, unchanged (in Vietnamese).

---


# Spectra-Axiom (`v0.6.0` — Frontier Spectral Physics: Inverse KK Phase Recovery, Blind Multi-Point MCR-ALS & 1-Click 8D Forensic Reports)

**Library-free, law-driven FTIR spectral identification, proactive adversarial artifact interception, inverse Kramers–Kronig dispersion phase recovery, blind multi-point MCR-ALS unmixing without reference `B`, shift-aware glue subtraction (`A − α·B`), deep `A vs B` / `Ge vs Di` depth comparison, 100% offline company folder matching, and 1-click printable A4 8D Forensic QC Reports for Bruker OPUS (`.0`).**

> *"Nếu đã là quy luật thì máy sẽ tính tốt hơn người."*

## Đột phá kiến trúc `v0.6.0` (Vật lý Quang phổ Tiên phong — 100% Offline)

Trong thực chiến phân tích lỗi (Failure Analysis) nhà máy sản xuất loa, có 3 bài toán cực khó mà các phần mềm FTIR thương mại thường bó tay hoặc buộc phải gửi mẫu ra ngoài:
1. **Phổ bị méo pha tán sắc Kramers–Kronig (KK) trên mẫu đen Carbon Black, gốm chỉ số khúc xạ cao, hoặc vi mẫu phản xạ/Mie** khiến đỉnh hấp thụ bị lệch số sóng sang thấp và tụt hố âm sâu (`derivative-like`), làm sai lệch hoàn toàn nhận dạng nhóm chức và tìm kiếm thư viện.
2. **Dị vật dính keo khi không có mẫu keo tinh khiết `B` riêng để trừ (`A − α·B`)** — kỹ sư chỉ đo được 3–10 điểm quét ở các vị trí khác nhau trên vết lỗi mà **không điểm nào là 100% nguyên chất**.
3. **Báo cáo Pháp y 8D / 5-Why gửi khách hàng OEM và nhà cung cấp** đòi hỏi hồ sơ chuẩn khổ A4 có đồ thị vector sắc nét, chuỗi bằng chứng pháp y và mã băm nguyên vẹn tệp gốc (`SHA-256`) mà không phụ thuộc mạng internet hay công cụ ngoài.

**Spectra-Axiom `v0.6.0`** giải quyết triệt để cả 3 bài toán này cùng toàn bộ hệ sinh thái chống bẫy quang học từ `v0.5.0` trên **6 Tab Thực chiến của Green App Windows 11**:

### 1. Phục hồi Pha Tán sắc Kramers–Kronig Nghịch đảo (`frontier_physics.py`)
- **Quét pha Hilbert liên tục (`φ ∈ [-65°, +65°]`):** Khôi phục phổ hấp thụ thuần từ tín hiệu bị trộn lẫn tán sắc khúc xạ $S_{\text{obs}}(\nu) = \cos\phi \cdot A(\nu) + \sin\phi \cdot \mathcal{H}\{A\}(\nu)$ bằng biến đổi Hilbert chính xác (`scipy.fft.hilbert`).
- **Neo nền Tĩnh & Khóa Bảo vệ Phổ Sạch:** Neo mức `0` trên các cửa sổ trống hóa học (`2500–2750` & `3750–3950 cm⁻¹`), chỉ khử độ dốc đơn điệu Carbon Black / Mie khi chênh nền thấp–cao `> 15%` biên độ đỉnh, và áp khóa chống xoay nhầm (`quiet_trough ≥ 0.055`, `|φ*| ≥ 5°`, tỷ lệ khử hố âm `≥ 35%`).
- **Hiệu năng kiểm chứng:**
  - Sai số khôi phục pha tổng hợp trên Polycarbonate `≤ 1.00°` (từ `-30°` đến `+45°`), khôi phục `cos ≥ 0.9999` và trả đỉnh `C=O` về đúng `1776 cm⁻¹`.
  - Trên băng dính đen Carbon Black thực tế: tự động tìm góc `φ* = +52.38°`, giảm `99.9%` năng lượng hố âm (`0.2811 → 0.0001`), trả lại dịch đỉnh `+4.0 cm⁻¹`.
  - Độ đặc hiệu trên kho `247` phổ công nghiệp: **`0/217` báo động giả** trên toàn bộ nhóm polymer, cao su, keo, khoáng chất và phụ gia sạch (`A*–G*`); chỉ kích hoạt có chọn lọc trên nhóm dị vật bị méo tán sắc / Carbon Black / vi mẫu phản xạ (`H*`).

### 2. Giải trộn Mù Đa điểm Không Cần Mẫu Chuẩn `B` — Blind MCR-ALS (`frontier_physics.py`)
- **Khởi tạo SIMPLISMA + Vòng lặp NNLS tối ưu thể tích đơn hình tối thiểu (Minimum-Volume MCR-ALS):** Tách ma trận phổ đa điểm $D \approx C \cdot S^T$ (`C ≥ 0, S ≥ 0`) thành phổ nguyên chất từng thành phần $S_k(\nu)$ và bản đồ tỷ lệ nồng độ theo từng vị trí đo $C_{ik}$, phá vỡ tính bất định xoay ngay cả khi **không có điểm đo nào nguyên chất**.
- **Cảnh báo Đồng tuyến SVD (`HIGH_COLLINEAR`):** Giám sát trực tiếp tỷ lệ giá trị kỳ dị $\sigma_2 / \sigma_1$ (cảnh báo khi `< 0.03`) để tự động chặn trường hợp kỹ sư đo lặp lại cùng một vị trí đồng nhất.
- **Tự động giải mã hóa học từng phổ nguyên chất $S_k$:** Đưa từng thành phần đã tách thẳng qua động cơ hóa–lý 4 tầng của Spectra-Axiom để xuất tên song ngữ Việt–Anh và nhóm chức.
- **Hiệu năng kiểm chứng:**
  - Hỗn hợp mù 2 thành phần (`SGA + Silicone`, 4 điểm đo, không có điểm nguyên chất): `R² = 0.9999`, `LOF = 0.63%`, `cos = 1.0000` (SGA) và `0.9973` (Silicone — giải mã `Silicone PDMS 71% + Silica 29%`).
  - Hỗn hợp mù 3 thành phần (`PP + SiO₂ + CaCO₃`, 5 điểm đo, không có điểm nguyên chất): `R² = 1.0000`, `LOF = 0.55%`, `cos = 1.000 / 0.995 / 0.999`.
  - Chuỗi `29` tệp đóng rắn keo SGA thực tế: tự động phân tách không giám sát pha đã đóng rắn / sáp (`1730/2918 cm⁻¹`) với pha monome chưa đóng rắn (`1718/1298/1320 cm⁻¹`).

### 3. Xuất Báo cáo Pháp y 8D Chuẩn Khổ A4 — 1 Click Offline (`report_8d.py`)
- **Độc lập hoàn toàn (Zero-CDN / Zero-LaTeX):** Sinh tệp báo cáo HTML chuẩn khổ in `@media print` A4 (Print → Save as PDF trong 1 cú nhấp) với đồ thị phổ vector SVG sắc nét, dấu vân tay băm `SHA-256` nguyên vẹn của tệp `.0` gốc (chống chỉnh sửa dữ liệu kiểm toán), bảng đối chiếu nhóm chức, 6 cảnh báo pháp y quang học và khung điền thông tin sự cố (`Case ID / Part No / Lot / Customer / Analyst / Notes`).
- **Hỗ trợ đồng bộ cả 5 chế độ phân tích:** Đơn mẫu (`single`), Tách keo (`subtract`), So sánh `A vs B` / `Ge vs Di` (`compare`), Phục hồi pha KK (`kk`), và Giải trộn mù MCR-ALS (`mcr`).

### 4. Hệ sinh thái Chống bẫy Chủ động & 6 Tab Thực chiến trên Green App Windows 11 (`gui_app.py`)
- **6 Bộ Đánh chặn Bẫy Quang học (`opus_io.py`, `forensics.py`, `unmix.py`):** 5 hồ sơ đầu đo (`Di / Ge / ZnSe / Micro-MCT / Truyền qua`) + chuẩn hóa Harrick; khử nhiễu Savitzky–Golay thích nghi + khóa cứng `LEVEL_3` khi `raw_snr < 10`; diệt răng cưa hơi nước `H₂O(g)`; bắt bóng âm tinh thể ATR bẩn; cảnh báo méo KK & Carbon Black; cổng chặn kim loại / chưa chạm mẫu (`IR_INACTIVE_SUSPECT`).
- **6 Tab Trực quan trên Green App Windows 11:**
  1. **Tab 1 — Phân tích Đơn mẫu & Pháp y Quang học Toàn phổ (`500–3800 cm⁻¹`)** (+ nút xuất 8D).
  2. **Tab 2 — Tách Phổ Keo / Nền Chuẩn (`R = A − α·B(ν + δ)`)** (+ thanh trượt `α` & nút xuất 8D).
  3. **Tab 3 — So sánh Công thức `A vs B` & Phân tầng Chiều sâu `Ge (~0.65 µm) vs Di (~2.0 µm)`** (+ Kiểm toán Trôi lô & nút xuất 8D).
  4. **Tab 4 — Quét Thư mục Chuẩn Nội bộ Công ty (`100% Offline`, RAM Cache `632 ms` / 247 tệp)**.
  5. **Tab 5 — Phục hồi Pha Tán sắc Kramers–Kronig (KK)** (quét tự động + thanh trượt góc pha `φ` trực tiếp + nút xuất 8D).
  6. **Tab 6 — Giải trộn Mù Đa điểm MCR-ALS (Không cần mẫu chuẩn `B`)** (kéo thả 3–10 tệp điểm đo + cảnh báo SVD + đồ thị phổ nguyên chất `S` & bản đồ nồng độ `C` + nút xuất 8D).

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
│   ├── 006-v04-full-spectrum-forensics-bilingual-lab.md # Vòng tranh luận #006 (Pháp y toàn phổ & Song ngữ v0.4.0)
│   ├── 007-v05-adversarial-failure-analysis-workbench.md# Vòng tranh luận #007 (Chống bẫy chủ động & Lab 4-Tab v0.5.0)
│   └── 008-v06-frontier-kk-mcr-als-8d-report.md         # Vòng tranh luận #008 (KK Recovery, Blind MCR-ALS & 8D Report v0.6.0)
├── docs/
│   └── architecture-synthesis.md                        # Tổng hợp kiến trúc từ phiên nghiên cứu
├── src/spectra_axiom/
│   ├── opus_io.py                                       # Stage 1: OPUS/JCAMP-DX, 5 đầu đo Di/Ge/ZnSe/MCT/Tr, Harrick, SG denoise, diệt hơi nước
│   ├── forensics.py                                     # Stage 1.5 & Toàn phổ: Pháp y bẫy đo, bóng âm ATR, KK/Carbon Black, kim loại, vi cấu trúc
│   ├── frontier_physics.py                              # Vật lý tiên phong v0.6: Phục hồi pha KK nghịch đảo & Giải trộn mù đa điểm MCR-ALS
│   ├── report_8d.py                                     # Bộ sinh Báo cáo Pháp y 8D chuẩn A4 (HTML/Print-to-PDF + SVG + SHA-256)
│   ├── lab_tools.py                                     # Bộ công cụ Lab: Tách keo A-αB, So sánh A vs B / Ge vs Di, Quét thư mục nội bộ
│   ├── nomenclature.py                                  # Tầng danh pháp song ngữ công nghiệp Việt–Anh & vai trò sản xuất loa
│   ├── rules_l1.py                                      # Stage 2: 14 luật nhóm chức Cấp 1 (mask-aware theo từng tinh thể)
│   ├── axioms.py                                        # Stage 2.5: Tiên đề hóa lý không thư viện, đóng rắn SGA, sáp, oxy hóa
│   ├── unmix.py                                         # Stage 3–4: NNLS 650–3760 cm⁻¹ dịch đỉnh ±6 cm⁻¹, khóa chống đoán bừa, Conformal & BOM
│   ├── gui_app.py                                       # Green App v0.6.0 offline 6 Tab + Xuất báo cáo 8D 1-click
│   └── cli.py                                           # CLI v0.6 (--kk-recover, --mcr-als, --report-8d, --subtract, --compare, --search-dir, --gui)
├── tests/
│   └── test_stage1_and_l1.py                            # 19 kiểm thử đơn vị & stress-test vật lý tiên phong toàn diện
└── pyproject.toml
```

## Chạy thử nhanh (100% Offline)

### 1. Chạy trên máy QC Windows 11 không có Python (Green App `.exe` — 1 Click)
Tải trực tiếp `spectra-axiom-win11-portable.exe` (và `SHA256SUMS.txt`) từ trang **[GitHub Releases](https://github.com/togcoder/spectra-axiom/releases)**, copy sang máy Windows 11 và **nhấn đúp để mở ứng dụng 6 Tab hoàn toàn nội bộ**:
- Không cần cài Python, không cần quyền Admin, không gửi dữ liệu ra internet.
- Đầy đủ 6 Tab: Phân tích Đơn mẫu, Tách phổ keo (`A − α·B`), So sánh công thức / phân tầng `Ge vs Di`, Quét thư mục chuẩn nội bộ, Phục hồi pha tán sắc KK, Giải trộn mù đa điểm MCR-ALS, và xuất Báo cáo Pháp y 8D chuẩn A4 kèm dấu vân tay `SHA-256`.

### 2. Chạy bằng Python trên máy phát triển
```bash
PYTHONPATH=src python3 -m spectra_axiom.cli --gui
PYTHONPATH=src python3 -m spectra_axiom.cli --demo
PYTHONPATH=src python3 -m spectra_axiom.cli sample.0 --modality ge_atr --micro-mode --report-8d report_single.html --case-id 8D-2026-001
PYTHONPATH=src python3 -m spectra_axiom.cli carbon_black.0 --kk-recover --report-8d report_kk.html
PYTHONPATH=src python3 -m spectra_axiom.cli --mcr-als spot1.0 spot2.0 spot3.0 spot4.0 --n-components 2 --report-8d report_mcr.html
PYTHONPATH=src python3 -m spectra_axiom.cli mixed_with_glue.0 --subtract pure_glue.0 --report-8d report_sub.html
PYTHONPATH=src python3 -m spectra_axiom.cli surface_ge.0 --modality ge_atr --compare bulk_di.0 --ref-modality diamond_atr
PYTHONPATH=src python3 -m spectra_axiom.cli unknown_glue.0 --search-dir /path/to/company_standards --top-k 8
PYTHONPATH=src pytest -q
```
