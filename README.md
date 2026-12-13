<div align="center">

# Spectra-Axiom

**Library-free FTIR identification for Bruker OPUS (`.0`) spectra, driven by physical and chemical rules. Runs offline on Windows 11 and exports an 8D report in one click.**

![version](https://img.shields.io/badge/version-0.8.0-0284c7) ![python](https://img.shields.io/badge/python-%E2%89%A53.10-3776ab) ![platform](https://img.shields.io/badge/Windows%2011-portable%20.exe-7c3aed) ![offline](https://img.shields.io/badge/100%25-offline-059669)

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
# Spectra-Axiom (`v0.8.0` — Autonomous Epistemic Expert FTIR: Stage 5.2 Composite Peeling, Plasticized-PVC MCT-650 Solver, Smooth OOF Calibration & Stage 5.3 Corpus Hygiene Auditor)

**Library-free, law-driven FTIR spectral identification with a machine-executable expert epistemic protocol (`T0–T4` + `T3_COMPOSITE_BLEND`), 4-way adversarial self-falsification (`F1–F4`), Stage 5.2 Sequential Popperian Residual Peeling, MCT `650 cm⁻¹` plasticized-PVC cutoff interception, smooth sign-constrained OOF reliability calibration, Stage 5.3 automated corpus label-hygiene auditing, inverse Kramers–Kronig dispersion recovery, blind multi-point MCR-ALS unmixing, shift-aware glue subtraction (`A − α·B`), `Ge vs Di` depth profiling, offline folder matching, and 1-click A4 8D Forensic QC Reports for Bruker OPUS (`.0`).**

> *"Nếu đã là quy luật thì máy sẽ tính tốt hơn người — và khi quy luật chưa đủ bằng chứng hoặc đầu dò bị cắt mù, máy phải tự biết dừng đúng bậc, giải thích vì sao, và chỉ định phép đo kiểm chứng chính xác thay vì đoán bừa."*

---

## Đột phá kiến trúc `v0.8.0` (Bóc tách Hỗn hợp Stage 5.2, Giải bài toán PVC Hóa dẻo MCT-650 & Kiểm toán Vệ sinh Kho Stage 5.3)

Dựa trên kiểm toán thực nghiệm `247` phổ công nghiệp và phản hồi từ `v0.7.0`, **`v0.8.0`** giải quyết triệt để 4 nút thắt thực tế khó nhất của phòng thí nghiệm FTIR không thư viện:

### 1. Giải bài toán PVC Hóa dẻo dưới Ngưỡng cắt Detector MCT `650 cm⁻¹` (`spectroscopic_ontology.py` + `epistemic_engine.py`)
- Mở rộng bản thể luận dao động lên **`34` loài** (bổ sung `pvc_plasticized`, `phthalate_plasticizer`, `lcp_aromatic_polyester`, `alumina_oxide`; cố ý giữ `PPS` và `PEEK` bên ngoài làm mốc kiểm thử OOD thực tế).
- Tách dải `C–Cl` của PVC thành hai nhánh độc lập (`605–645 cm⁻¹` nhạy ngưỡng cắt MCT và `678–708 cm⁻¹` quan sát được trên MCT) và phân tách sạch chất hóa dẻo phthalate bằng bộ đôi đỉnh sắc nét `1122/1074 cm⁻¹` + aliphatic `2845–2975 cm⁻¹`.
- **Bộ đánh chặn MCT `≥ 635 cm⁻¹`:** Xử lý chuẩn xác cả 2 chế độ thực tế:
  - *Chế độ 1 (PVC hóa dẻo vừa, đủ dải `500 cm⁻¹` vs cắt `650 cm⁻¹`):* Nhận diện đúng họ `pvc_vinyl` (`P = 94.0%` đủ dải; `P = 88.4%` khi cắt `650 cm⁻¹`), đồng thời bật cảnh báo vùng mù `605–645 cm⁻¹`.
  - *Chế độ 2 (PVC hóa dẻo đậm rỉ phthalate bề mặt trên MCT `≥ 650 cm⁻¹`):* Không đoán liều là PVC và cũng **phủ quyết chốt `T4`** phthalate thuần — dừng an toàn ở **`T3_POLYMER_FAMILY`** (`P = 93.3%`), ghi rõ vùng mù `C–Cl 616 cm⁻¹` và kê đơn ưu tiên số 1: **đo lại bằng detector DTGS xuống `400 cm⁻¹` hoặc lau bề mặt bằng Hexane/Methanol rồi đo lại lõi polymer**.

### 2. Stage 5.2 — Bóc tách Phần dư Popper Tuần tự (`T3_COMPOSITE_BLEND`)
- Khi thành phần chính `A` vượt qua `F1/F3/F4` nhưng để lại đỉnh dư nổi bật (`F2`), động cơ tự động bóc tách phần dư để tìm thành phần phụ `B` (khác họ `A`), bắt buộc `B` phải tự vượt chuẩn đỉnh bắt buộc quan sát được và vượt khóa **Composite-Aware LOBO Confirmation** (giữ nguyên độ nhạy với hỗn hợp `50/50` như `PC+PET`, `PMMA+PS/ABS`, `PP+Talc` trong khi khóa chặt **`0/108 (0.0%)` rò rỉ `T3_COMPOSITE_BLEND`** trên các chất lạ LOFO).

### 3. Hiệu chuẩn Xác suất Mượt Ràng buộc Dấu (Xóa bỏ bậc nhảy `P = 0.52` của `v0.7.0`)
- Đưa trực tiếp các phạt `F2` (`w_f2_failed = -3.5830`), `F3` (`w_f3_failed = -1.0000`) và hỗn hợp (`w_composite_resolved = -1.0827`) vào mô hình logistic đơn điệu `L-BFGS-B` huấn luyện ngoài mẫu (`n = 218`, `L2 = 0.001`) theo mục tiêu nhận thức chặt:
  - **5-Fold Stratified OOF:** **`Brier = 0.0229`** (giảm **`5.5×`** so với `0.1253` của `v0.7.0` và **`10.2×`** so với `0.2335` của `v0.6.0`), **`AUROC = 0.9980`**, **`ECE = 0.0626`**.
  - **LOFO Group-CV (họ hoàn toàn chưa thấy):** **`Brier = 0.0286`**, **`AUROC = 0.9971`**, **`ECE = 0.0615`**.
  - Nhiễu `35%` Silicone ẩn trong nền Polycarbonate bị bắt gọn bởi `F2`, hạ mượt về `T2_CHEMICAL_SUBCLASS` với **`P = 0.065`**.

### 4. Stage 5.3 — Bộ Kiểm toán Vệ sinh Kho Phổ Tự động (`corpus_audit.py`, CLI `--audit-dir`, GUI Tab 4)
- Tự động quét thư mục phổ chuẩn nội bộ của phòng thí nghiệm (`100% Offline`, không lộ dữ liệu) và gắn `6` nhóm cảnh báo độc lập:
  - `LABEL_CONFLICT` (phổ thuần gán sai thư mục — đạt **`8/8 = 100%` recall, `100%` precision** trên kho 247 phổ thực tế),
  - `DETECTOR_CUTOFF_RISK` (`1/1` phát hiện PVC hóa dẻo cắt ngưỡng `650 cm⁻¹`),
  - `OOD_IN_PURE_FOLDER` (bắt `PPS`, `PEEK` và chất lạ nằm trong thư mục mẫu chuẩn),
  - `COMPOSITE_IN_PURE_FOLDER` (bắt hỗn hợp/composite lẫn trong thư mục chuẩn thuần),
  - `DUPLICATE_SPECTRUM` (phát hiện phổ trùng lặp `cos ≥ 0.9995`),
  - `QUALITY_REJECT` (phổ phẳng/kim loại/nhiễu thấp `T0`).

---

## Bảng Tiến hóa Kiểm chứng Thực nghiệm (`v0.6.0 → v0.7.0 → v0.8.0`, Chế độ Không Thư viện)

| Chỉ tiêu Kiểm chứng (`247` phổ công nghiệp thực tế) | `v0.6.0` | `v0.7.0` | **`v0.8.0`** |
| :--- | :---: | :---: | :---: |
| Kết luận hành động được — Toàn kho `247` (`T3 + T3C + T4`) | `12/247 (4.9%)` | `100/247 (40.5%)` | **`161/247 (65.2%)`** (`T4=81, T3=66, T3C=14`) |
| Độ phủ hành động — Tập ánh xạ gốc `n = 125` | `11/125 (8.8%)` | `57/125 (45.6%)` | **`98/125 (78.4%)`** (`0/98` lỗi hóa học thật; `9/9` khác biệt = `8` nhãn sai + `#130` MCT-650) |
| Độ chính xác Tập Thuần Sạch (`n = 108` đã hiệu đính nhãn) | — | — | **`87/87 (100.0%)`** tại độ phủ **`80.6%`** (`T4=52/52, T3=33/33, T3C=2/2`) |
| An toàn Ngoài Danh mục — LOFO (`T0/T1/T2`) | — | `122/125 (97.6%)` | **`105/108 (97.2%)`** (**`0.0%` lọt `T4`**, **`0.0%` lọt `T3C`**) |
| An toàn Chất lạ Tổng hợp (`n = 6`) & OOD Thực (`PPS, PEEK`) | — | `6/6` | **`6/6` tổng hợp + `2/2` thực tế** (tất cả `P = 0.020`) |
| Chặn Lỗi NNLS Đầu độc (`F4`) | `0/40 (0%)` | `40/40 (100%)` | **`40/40 (100.0%)`** |
| Hiệu chuẩn Xác suất 5-Fold OOF (`ECE / Brier / AUROC`) | `0.2714 / 0.2335 / —` | `0.1001 / 0.1253 / 0.9064` | **`0.0626 / 0.0229 / 0.9980`** |
| Hiệu chuẩn Trên Họ Mới LOFO Group-CV (`ECE / Brier / AUROC`) | — | `0.1143 / 0.1310 / 0.9016` | **`0.0615 / 0.0286 / 0.9971`** |

---

## Nền tảng Vật lý Quang phổ Tiên phong & Hệ sinh thái 6 Tab (`v0.1 – v0.8`)

- **Phục hồi Pha Tán sắc Kramers–Kronig Nghịch đảo (`frontier_physics.py`):** Quét pha Hilbert liên tục `φ ∈ [-65°, +65°]` có khóa bảo vệ phổ sạch (`0/217` báo động giả trên polymer/khoáng sạch; giảm `99.9%` hố âm trên mẫu đen Carbon Black thực tế).
- **Giải trộn Mù Đa điểm Không Cần Mẫu Chuẩn `B` — Blind MCR-ALS (`frontier_physics.py`):** Khởi tạo SIMPLISMA + NNLS tối ưu thể tích đơn hình + cảnh báo đồng tuyến SVD (`HIGH_COLLINEAR`); tách sạch hỗn hợp 2–3 thành phần không có điểm nguyên chất (`R² ≥ 0.9999`, `LOF ≤ 0.63%`, `cos ≥ 0.995`).
- **Xuất Báo cáo Pháp y 8D Chuẩn Khổ A4 — 1 Click Offline (`report_8d.py`):** Zero-CDN HTML/Print-to-PDF kèm đồ thị SVG vector, dấu vân tay băm `SHA-256` của tệp `.0` gốc và **Mục 4: Giao thức Chuyên gia Tự kiểm chứng Stage 5 (`T0–T4`, `T3_COMPOSITE_BLEND`, cảnh báo MCT-650)**.
- **6 Bộ Đánh chặn Bẫy Quang học & 6 Tab Green App Windows 11 (`opus_io.py`, `forensics.py`, `lab_tools.py`, `corpus_audit.py`, `gui_app.py`):** 5 hồ sơ đầu đo (`Di / Ge / ZnSe / Micro-MCT / Truyền qua`) + chuẩn hóa Harrick; khử nhiễu SG thích nghi + khóa cứng `SNR < 10`; diệt hơi nước `H₂O(g)`; bắt bóng âm ATR bẩn; cổng chặn kim loại (`IR_INACTIVE_SUSPECT`); Tách keo `A − α·B`; So sánh `A vs B` / `Ge vs Di`; Quét & **Kiểm toán Vệ sinh Kho nội bộ `100% Offline`**.

## Cấu trúc Repository

```text
spectra-axiom/
├── .github/workflows/
│   └── build-win11-portable.yml                                 # Tự động build & phát hành .exe portable Win 11 (GitHub Releases)
├── README.md                                                    # Tổng quan mục tiêu và hướng dẫn chạy
├── adr/
│   ├── 0001-opus-ingestion-and-post-hoc-bom.md                  # Quyết định nền tảng đọc .0 & BOM hậu kiểm
│   ├── 0002-windows-11-portable-green-app.md                    # Quyết định đóng gói .exe di động Windows 11
│   ├── 0003-epistemic-self-falsification-and-calibrated-abstention.md # Stage 5, thang T0–T4 & hiệu chuẩn OOF (v0.7.0)
│   └── 0004-composite-epistemic-peeling-and-corpus-hygiene.md   # Stage 5.2 bóc tách hỗn hợp, PVC MCT-650 & kiểm toán kho (v0.8.0)
├── debates/
│   ├── 001-design-charter-and-architecture-tradeoffs.md         # Vòng tranh luận #001 (5 trục kỹ thuật D1–D5)
│   ├── 002-green-app-portable-architecture.md                   # Vòng tranh luận #002 (Đã chốt → ADR-0002)
│   ├── 003-ff-data-empirical-audit-and-l1-v02.md                # Vòng tranh luận #003 (Kiểm toán 247 phổ thực tế)
│   ├── 004-stage3-unmixing-and-win11-green-app.md               # Vòng tranh luận #004 (Kết quả Stage 3–4 & Win 11 .exe)
│   ├── 005-v03-frontier-axioms-shift-elastic-unmixing.md        # Vòng tranh luận #005 (Đột phá tiên phong v0.3.0)
│   ├── 006-v04-full-spectrum-forensics-bilingual-lab.md         # Vòng tranh luận #006 (Pháp y toàn phổ & Song ngữ v0.4.0)
│   ├── 007-v05-adversarial-failure-analysis-workbench.md        # Vòng tranh luận #007 (Chống bẫy chủ động & Lab 4-Tab v0.5.0)
│   ├── 008-v06-frontier-kk-mcr-als-8d-report.md                 # Vòng tranh luận #008 (KK Recovery, Blind MCR-ALS & 8D Report v0.6.0)
│   ├── 009-v07-epistemic-self-falsification-calibration.md      # Vòng tranh luận #009 (Stage 5 Tự phản chứng & Hiệu chuẩn OOF v0.7.0)
│   └── 010-v08-composite-peeling-plasticized-pvc-corpus-audit.md# Vòng tranh luận #010 (Stage 5.2–5.3 & PVC MCT-650 v0.8.0)
├── docs/
│   └── architecture-synthesis.md                                # Tổng hợp kiến trúc từ phiên nghiên cứu
├── src/spectra_axiom/
│   ├── opus_io.py                                               # Stage 1: OPUS/JCAMP-DX, 5 đầu đo Di/Ge/ZnSe/MCT/Tr, Harrick, SG denoise, diệt hơi nước
│   ├── forensics.py                                             # Stage 1.5 & Toàn phổ: Pháp y bẫy đo, bóng âm ATR, KK/Carbon Black, kim loại, vi cấu trúc
│   ├── rules_l1.py                                              # Stage 2: 14 luật nhóm chức Cấp 1 (mask-aware theo từng tinh thể)
│   ├── axioms.py                                                # Stage 2.5: Tiên đề hóa lý không thư viện, đóng rắn SGA, sáp, oxy hóa
│   ├── unmix.py                                                 # Stage 3–4: NNLS 650–3760 cm⁻¹ dịch đỉnh ±6 cm⁻¹, Conformal & BOM
│   ├── spectroscopic_ontology.py                                # Stage 5a (v0.8): Bản thể luận dao động 34 loài (kèm PVC hóa dẻo, Phthalate, LCP, Al₂O₃)
│   ├── epistemic_engine.py                                      # Stage 5b (v0.8): F1–F4, Bóc tách Hỗn hợp Stage 5.2, Đánh chặn PVC MCT-650 & Hiệu chuẩn mượt
│   ├── corpus_audit.py                                          # Stage 5.3 (v0.8): Kiểm toán vệ sinh kho phổ (6 loại lỗi: sai nhãn, OOD, hỗn hợp, cắt MCT, trùng lặp, chất lượng)
│   ├── frontier_physics.py                                      # Vật lý tiên phong v0.6: Phục hồi pha KK nghịch đảo & Giải trộn mù đa điểm MCR-ALS
│   ├── report_8d.py                                             # Bộ sinh Báo cáo Pháp y 8D chuẩn A4 (HTML/Print-to-PDF + SVG + SHA-256 + Stage 5)
│   ├── lab_tools.py                                             # Bộ công cụ Lab: Tách keo A-αB, So sánh A vs B / Ge vs Di, Quét thư mục nội bộ
│   ├── nomenclature.py                                          # Tầng danh pháp song ngữ công nghiệp Việt–Anh
│   ├── gui_app.py                                               # Green App v0.8.0 offline 6 Tab + Stage 5.2/5.3 + Kiểm toán Kho Tab 4 + Xuất 8D 1-click
│   └── cli.py                                                   # CLI v0.8 (--audit-dir, --audit-json, --kk-recover, --mcr-als, --report-8d, --gui)
├── tests/
│   └── test_stage1_and_l1.py                                    # 27 kiểm thử đơn vị & kiểm thử đối kháng vật lý–nhận thức toàn diện
└── pyproject.toml
```

## Chạy thử nhanh (100% Offline)

### 1. Chạy trên máy QC Windows 11 không có Python (Green App `.exe` — 1 Click)
Tải trực tiếp `spectra-axiom-win11-portable.exe` (và `SHA256SUMS.txt`) từ trang **[GitHub Releases](https://github.com/togcoder/spectra-axiom/releases)**, copy sang máy Windows 11 và **nhấn đúp để mở ứng dụng 6 Tab hoàn toàn nội bộ**:
- Không cần cài Python, không cần quyền Admin, không gửi dữ liệu ra internet.
- Đầy đủ 6 Tab cùng Bảng **Giao thức Chuyên gia Tự kiểm chứng Stage 5 (`T0–T4`, `T3_COMPOSITE_BLEND`, cảnh báo PVC MCT-650, `F1–F4`)**, nút **Kiểm toán Vệ sinh Kho (Tab 4)** và xuất **Báo cáo Pháp y 8D chuẩn A4** kèm dấu vân tay `SHA-256`.

### 2. Chạy bằng Python trên máy phát triển
```bash
PYTHONPATH=src python3 -m spectra_axiom.cli --gui
PYTHONPATH=src python3 -m spectra_axiom.cli --demo
PYTHONPATH=src python3 -m spectra_axiom.cli --audit-dir /path/to/company_standards --audit-json audit_report.json
PYTHONPATH=src python3 -m spectra_axiom.cli sample.0 --modality ge_atr --micro-mode --report-8d report_single.html --case-id 8D-2026-001
PYTHONPATH=src python3 -m spectra_axiom.cli carbon_black.0 --kk-recover --report-8d report_kk.html
PYTHONPATH=src python3 -m spectra_axiom.cli --mcr-als spot1.0 spot2.0 spot3.0 spot4.0 --n-components 2 --report-8d report_mcr.html
PYTHONPATH=src python3 -m spectra_axiom.cli mixed_with_glue.0 --subtract pure_glue.0 --report-8d report_sub.html
PYTHONPATH=src python3 -m spectra_axiom.cli surface_ge.0 --modality ge_atr --compare bulk_di.0 --ref-modality diamond_atr
PYTHONPATH=src python3 -m spectra_axiom.cli unknown_glue.0 --search-dir /path/to/company_standards --top-k 8
PYTHONPATH=src pytest -q
```
