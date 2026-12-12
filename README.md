<div align="center">

# Spectra-Axiom

**Library-free FTIR identification for Bruker OPUS (`.0`) spectra, driven by physical and chemical rules. Runs offline on Windows 11 and exports an 8D report in one click.**

![version](https://img.shields.io/badge/version-0.7.0-0284c7) ![python](https://img.shields.io/badge/python-%E2%89%A53.10-3776ab) ![platform](https://img.shields.io/badge/Windows%2011-portable%20.exe-7c3aed) ![offline](https://img.shields.io/badge/100%25-offline-059669)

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
| All tabs, CLI and 8D | Stage 5 self-check: stops at the evidence level it can prove (`T0`–`T4`), tries to prove itself wrong four ways (`F1`–`F4`) and says what to measure next | `spectroscopic_ontology` → `epistemic_engine` | runs by default (`--no-perturbation-audit` skips one check) |

> The original README follows below, unchanged (in Vietnamese).

---
# Spectra-Axiom (`v0.7.0` — Autonomous Epistemic Expert FTIR: 4-Way Self-Falsification, Calibrated Abstention & Out-of-Category Deduction)

**Library-free, law-driven FTIR spectral identification with a machine-executable expert epistemic protocol (`T0–T4`), 4-way adversarial self-falsification (`F1–F4`), sign-constrained OOF reliability calibration, out-of-category de novo structural sketching, inverse Kramers–Kronig dispersion phase recovery, blind multi-point MCR-ALS unmixing, shift-aware glue subtraction (`A − α·B`), `Ge vs Di` depth profiling, offline folder matching, and 1-click A4 8D Forensic QC Reports for Bruker OPUS (`.0`).**

> *"Nếu đã là quy luật thì máy sẽ tính tốt hơn người — và khi quy luật chưa đủ bằng chứng, máy phải tự biết dừng đúng bậc thay vì đoán bừa."*

## Đột phá kiến trúc `v0.7.0` (Tầng Chuyên gia Tự kiểm chứng & Hiệu chuẩn Tin cậy — Stage 5)

Từ `v0.6.0` trở về trước, công cụ đã giải quyết các bài toán vật lý quang phổ khó (KK, MCR-ALS, chống bẫy đo), nhưng ở chế độ **không thư viện** vẫn còn 3 rào cản khiến kỹ sư QC không chuyên hoặc một AI thông thường khó đạt kết luận ngang chuyên gia: (1) quá bảo thủ (`95.1%` rơi vào `OPEN_SET_ALERT`), (2) điểm tin cậy kinh nghiệm chưa hiệu chuẩn xác suất (`ECE = 0.2714`), và (3) chưa có bộ phản chứng độc lập để **tự phát hiện khi chính mình sai** hoặc phác thảo cấu trúc khi gặp chất lạ ngoài mọi danh mục.

**Spectra-Axiom `v0.7.0`** bổ sung **Stage 5 (`spectroscopic_ontology.py` + `epistemic_engine.py`)** hoạt động tự động trên cả **CLI, Green App 6 Tab và Báo cáo 8D A4**:

### 1. Bản thể luận Dao động 30 Loài & Nhận thức Vùng mù Đầu đo (`spectroscopic_ontology.py`)
- Mã hóa `30` mẫu chuẩn polymer, cao su, keo và khoáng chất theo nguyên lý đầu tiên: dải **bắt buộc** (`mandatory`), dải **phân biệt anh em gần** (`supporting`), và dải **cấm** (`forbidden`).
- **Tách bạch "Vắng mặt vật lý" với "Đầu đo bị mù":** Đỉnh nằm trong cửa sổ 2-phonon kim cương (`1900–2260 cm⁻¹` trên `Diamond ATR`) hoặc dưới ngưỡng cắt MCT (`<650 cm⁻¹`) được đánh dấu `UNOBSERVABLE_MASKED` thay vì `ABSENT`. Ví dụ: nhựa **ABS** đo trên `Diamond ATR` không bị loại sai mà tự động dừng ở **`T3_POLYMER_FAMILY`** (`P = 85.0%`), ghi rõ vùng mù `C≡N 2237 cm⁻¹` và chỉ định đo lại bằng **Germanium (`Ge ATR`)** — ngay khi có phổ `Ge ATR`, hệ thống mở khóa **`T4_EXACT_SPECIES`** (`P = 92.8%`, `0` vùng mù).

### 2. Tự phát hiện khi Chính mình Sai — 4 Tầng Phản chứng Độc lập (`F1–F4`, `epistemic_engine.py`)
1. **`F1_MODUS_TOLLENS`:** Phản chứng bằng thiếu đỉnh bắt buộc (trên vùng quan sát được) hoặc xuất hiện đỉnh cấm.
2. **`F2_UNEXPLAINED_INNOVATION`:** Kiểm toán mọi đỉnh đo nổi bật trong biên chặt `±14 cm⁻¹` — tự động bắt các tạp chất ẩn sát đỉnh nền (như `35%` Silicone `796 / 1260 cm⁻¹` trộn trong Polycarbonate `830 / 1226 cm⁻¹`) và khóa cứng `P <= 0.52`, chặn kết luận sai ở `T3/T4`.
3. **`F3_PERTURBATION_FRAGILITY`:** Đo độ mong manh quyết định (`fragility_score`) qua nhiễu dịch số sóng `±4 cm⁻¹`, nhiễu nền và thử bỏ đỉnh mạnh nhất (*Leave-Strongest-Band-Out*).
4. **`F4_CROSS_ENGINE_CONSISTENCY`:** Trọng tài đối chiếu giữa vật lý tiên đề và giải trộn Stage 3 NNLS — bắt **`40/40 (100.0%)`** các kịch bản NNLS bị đầu độc với độ tin cậy giả `0.94` / `R² = 0.91`.

### 3. Thang Chi tiết & Khước từ 5 Bậc (`T0–T4`) + Phác thảo Chất lạ Ngoài Danh mục
- **`T4_EXACT_SPECIES` → `T3_POLYMER_FAMILY` → `T2_CHEMICAL_SUBCLASS` → `T1_DE_NOVO_STRUCTURAL_SKETCH` → `T0_ABSTAIN_INSUFFICIENT_EVIDENCE`**.
- Mọi kết luận xuất theo giao thức chuyên gia chuẩn hóa: **Đo được · Hợp với · Đã loại vì số đo (Popperian Elimination) · Vùng mù đầu đo · Cần thử gì tiếp theo**.
- Khi gặp chất hoàn toàn mới ngoài 30 loài, hệ thống không ép gán nhãn gần nhất mà tạo **`NovelMolecularSketch`** mô tả bản chất hữu cơ/vô cơ, nhóm chức đo được, các họ đã loại trừ và thí nghiệm xác nhận ưu tiên.

### 4. Hiệu chuẩn Xác suất Đơn điệu Ngoài mẫu (`L-BFGS-B` OOF + LOFO Group-CV)
- **Kiểm chứng trên `247` phổ công nghiệp thực tế (không thư viện) & `125` mẫu có nhãn họ đối chiếu:**
  - Tỷ lệ kết luận hành động được (`T3+T4`) trên toàn kho `247` phổ tăng từ **`4.9%`** (`12/247` ở `v0.6.0`) lên **`40.5%`** (`100/247`).
  - Trên `125` phổ đối chiếu: độ phủ `T3+T4` tăng **`5.2×`** (`8.8%` → **`45.6%`**) với độ chính xác **`54/57 (94.7%)`** (riêng `T4`: **`26/27 = 96.3%`**, `mean_P = 0.905`).
  - **An toàn ngoài danh mục (Ontology Leave-One-Family-Out, `n = 125`):** **`122/125 (97.6%)`** tự động lùi an toàn về `T0/T1/T2` (`T4` leak chỉ `0.8%`); **`0/6`** hợp chất tổng hợp ngoài danh mục (*Triphenyl Phosphate, POM, PPS, Gypsum, Rosin Flux, Urea-Formaldehyde*) lọt vào `T3/T4`.
  - **Độ chính xác xác suất hiệu chuẩn (`n = 250` mẫu phân phối trong + ngoài họ):** Hạ `ECE` từ `0.2714` (`v0.6.0`) và `0.1705` (trước hiệu chuẩn) xuống **`0.1001`** (`5-fold OOF`, `Brier = 0.1253`, **`AUROC = 0.9064`**) và giữ vững trên họ hoàn toàn chưa từng thấy (**`LOFO Group-CV ECE = 0.1143`, `AUROC = 0.9016`**).

---

## Nền tảng Vật lý Quang phổ Tiên phong & Hệ sinh thái 6 Tab (`v0.1 – v0.6`)

- **Phục hồi Pha Tán sắc Kramers–Kronig Nghịch đảo (`frontier_physics.py`):** Quét pha Hilbert liên tục `φ ∈ [-65°, +65°]` có khóa bảo vệ phổ sạch (`0/217` báo động giả trên polymer/khoáng sạch; giảm `99.9%` hố âm trên mẫu đen Carbon Black thực tế).
- **Giải trộn Mù Đa điểm Không Cần Mẫu Chuẩn `B` — Blind MCR-ALS (`frontier_physics.py`):** Khởi tạo SIMPLISMA + NNLS tối ưu thể tích đơn hình + cảnh báo đồng tuyến SVD (`HIGH_COLLINEAR`); tách sạch hỗn hợp 2–3 thành phần không có điểm nguyên chất (`R² ≥ 0.9999`, `LOF ≤ 0.63%`, `cos ≥ 0.995`).
- **Xuất Báo cáo Pháp y 8D Chuẩn Khổ A4 — 1 Click Offline (`report_8d.py`):** Zero-CDN HTML/Print-to-PDF kèm đồ thị SVG vector, dấu vân tay băm `SHA-256` của tệp `.0` gốc và **Mục 4: Giao thức Chuyên gia Tự kiểm chứng 4 tầng Stage 5**.
- **6 Bộ Đánh chặn Bẫy Quang học & 6 Tab Green App Windows 11 (`opus_io.py`, `forensics.py`, `lab_tools.py`, `gui_app.py`):** 5 hồ sơ đầu đo (`Di / Ge / ZnSe / Micro-MCT / Truyền qua`) + chuẩn hóa Harrick; khử nhiễu SG thích nghi + khóa cứng `SNR < 10`; diệt hơi nước `H₂O(g)`; bắt bóng âm ATR bẩn; cổng chặn kim loại (`IR_INACTIVE_SUSPECT`); Tách keo `A − α·B`; So sánh `A vs B` / `Ge vs Di`; Quét thư mục nội bộ `100% Offline`.

## Cấu trúc Repository

```text
spectra-axiom/
├── .github/workflows/
│   └── build-win11-portable.yml                         # Tự động build & phát hành .exe portable Win 11 (GitHub Releases)
├── README.md                                            # Tổng quan mục tiêu và hướng dẫn chạy
├── adr/
│   ├── 0001-opus-ingestion-and-post-hoc-bom.md          # Quyết định nền tảng đọc .0 & BOM hậu kiểm
│   ├── 0002-windows-11-portable-green-app.md            # Quyết định đóng gói .exe di động Windows 11
│   └── 0003-epistemic-self-falsification-and-calibrated-abstention.md # Kiến trúc Stage 5, thang T0–T4 & hiệu chuẩn OOF
├── debates/
│   ├── 001-design-charter-and-architecture-tradeoffs.md # Vòng tranh luận #001 (5 trục kỹ thuật D1–D5)
│   ├── 002-green-app-portable-architecture.md           # Vòng tranh luận #002 (Đã chốt → ADR-0002)
│   ├── 003-ff-data-empirical-audit-and-l1-v02.md        # Vòng tranh luận #003 (Kiểm toán 247 phổ thực tế)
│   ├── 004-stage3-unmixing-and-win11-green-app.md       # Vòng tranh luận #004 (Kết quả Stage 3–4 & Win 11 .exe)
│   ├── 005-v03-frontier-axioms-shift-elastic-unmixing.md# Vòng tranh luận #005 (Đột phá tiên phong v0.3.0)
│   ├── 006-v04-full-spectrum-forensics-bilingual-lab.md # Vòng tranh luận #006 (Pháp y toàn phổ & Song ngữ v0.4.0)
│   ├── 007-v05-adversarial-failure-analysis-workbench.md# Vòng tranh luận #007 (Chống bẫy chủ động & Lab 4-Tab v0.5.0)
│   ├── 008-v06-frontier-kk-mcr-als-8d-report.md         # Vòng tranh luận #008 (KK Recovery, Blind MCR-ALS & 8D Report v0.6.0)
│   └── 009-v07-epistemic-self-falsification-calibration.md # Vòng tranh luận #009 (Stage 5 Tự phản chứng & Hiệu chuẩn OOF v0.7.0)
├── docs/
│   └── architecture-synthesis.md                        # Tổng hợp kiến trúc từ phiên nghiên cứu
├── src/spectra_axiom/
│   ├── opus_io.py                                       # Stage 1: OPUS/JCAMP-DX, 5 đầu đo Di/Ge/ZnSe/MCT/Tr, Harrick, SG denoise, diệt hơi nước
│   ├── forensics.py                                     # Stage 1.5 & Toàn phổ: Pháp y bẫy đo, bóng âm ATR, KK/Carbon Black, kim loại, vi cấu trúc
│   ├── rules_l1.py                                      # Stage 2: 14 luật nhóm chức Cấp 1 (mask-aware theo từng tinh thể)
│   ├── axioms.py                                        # Stage 2.5: Tiên đề hóa lý không thư viện, đóng rắn SGA, sáp, oxy hóa
│   ├── unmix.py                                         # Stage 3–4: NNLS 650–3760 cm⁻¹ dịch đỉnh ±6 cm⁻¹, Conformal & BOM
│   ├── spectroscopic_ontology.py                        # Stage 5a (v0.7): Bản thể luận dao động 30 loài (mandatory/supporting/forbidden)
│   ├── epistemic_engine.py                              # Stage 5b (v0.7): Tự phản chứng F1–F4, Phác thảo chất lạ, Hiệu chuẩn OOF & Thang T0–T4
│   ├── frontier_physics.py                              # Vật lý tiên phong v0.6: Phục hồi pha KK nghịch đảo & Giải trộn mù đa điểm MCR-ALS
│   ├── report_8d.py                                     # Bộ sinh Báo cáo Pháp y 8D chuẩn A4 (HTML/Print-to-PDF + SVG + SHA-256 + Stage 5)
│   ├── lab_tools.py                                     # Bộ công cụ Lab: Tách keo A-αB, So sánh A vs B / Ge vs Di, Quét thư mục nội bộ
│   ├── nomenclature.py                                  # Tầng danh pháp song ngữ công nghiệp Việt–Anh
│   ├── gui_app.py                                       # Green App v0.7.0 offline 6 Tab + Bảng Giao thức Chuyên gia Stage 5 + Xuất 8D 1-click
│   └── cli.py                                           # CLI v0.7 (--no-perturbation-audit, --kk-recover, --mcr-als, --report-8d, --gui)
├── tests/
│   └── test_stage1_and_l1.py                            # 23 kiểm thử đơn vị & kiểm thử đối kháng vật lý–nhận thức toàn diện
└── pyproject.toml
```

## Chạy thử nhanh (100% Offline)

### 1. Chạy trên máy QC Windows 11 không có Python (Green App `.exe` — 1 Click)
Tải trực tiếp `spectra-axiom-win11-portable.exe` (và `SHA256SUMS.txt`) từ trang **[GitHub Releases](https://github.com/togcoder/spectra-axiom/releases)**, copy sang máy Windows 11 và **nhấn đúp để mở ứng dụng 6 Tab hoàn toàn nội bộ**:
- Không cần cài Python, không cần quyền Admin, không gửi dữ liệu ra internet.
- Đầy đủ 6 Tab cùng Bảng **Giao thức Chuyên gia Tự kiểm chứng Stage 5 (`T0–T4`, 4 tầng `F1–F4`, Đã loại vì số đo, Vùng mù & Cần thử gì)** và xuất Báo cáo Pháp y 8D chuẩn A4 kèm dấu vân tay `SHA-256`.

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
