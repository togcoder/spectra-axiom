<div align="center">

# Spectra-Axiom

**Library-free FTIR identification for Bruker OPUS (`.0`) spectra, driven by physical and chemical rules. Runs offline on Windows 11 and exports an 8D report in one click.**

![version](https://img.shields.io/badge/version-0.10.0-0284c7) ![python](https://img.shields.io/badge/python-%E2%89%A53.10-3776ab) ![platform](https://img.shields.io/badge/Windows%2011-portable%20.exe-7c3aed) ![offline](https://img.shields.io/badge/100%25-offline-059669)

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
# Spectra-Axiom (`v0.10.0` — Unified Epistemic Authority & First-Principles Inorganic Vibrational Spectroscopy Engine)

**Library-free, law-driven FTIR spectral forensics with a 50-archetype (33 organic + 17 inorganic) / 31-family first-principles vibrational ontology, zero-split-brain Unified Stage-5 Epistemic Authority (`T0–T4` + 2/3-component `T3_COMPOSITE_BLEND`), MCT `650 cm⁻¹` oxyanion & plasticized-PVC cutoff guards, automatic Kramers–Kronig shadow recovery capped at `T3`, mixture-aware 4-way adversarial self-falsification (`F1–F4`), smooth sign-constrained OOF reliability calibration, offline factory adaptation packs (`LocalLabPack`), Stage 5.3 corpus hygiene auditing, headless batch processing, local `/api/v1/*` REST API, and a zero-dependency MCP JSON-RPC 2.0 stdio server for Bruker OPUS (`.0`).**

> *"Nếu đã là quy luật thì máy sẽ tính tốt hơn người — không bao giờ mâu thuẫn giữa các tầng kết luận (Cellulose hay khoáng vô cơ không bao giờ bị ép gọi là nhựa), và khi đầu dò cắt mù vùng xa hoặc thiếu bằng chứng, máy phải tự biết dừng đúng bậc, giải thích vì sao và kê đơn phép đo kiểm chứng chính xác."*

---

## Đột phá kiến trúc `v0.10.0` (Stage 5.1C / Thống nhất Thẩm quyền & Quang phổ Vô cơ)

### 1. Thống nhất Thẩm quyền Nhận thức (`Zero Split-Brain Authority` — `unmix.py`, `epistemic_engine.py`, `gui_app.py`, `cli.py`, `report_8d.py`)
- **Xóa bỏ triệt để mâu thuẫn Cấp 2 vs Cấp 5:** Trước đây khi gặp Cellulose, khoáng vô cơ hoặc chất lạ ngoài danh mục (OOD), Stage 5 nhận diện đúng (ví dụ Cellulose `98%`) nhưng Stage 3 NNLS vẫn để sót nhãn họ nhựa giả trong `level2_families`. Từ `v0.10.0`, Stage 5 là nguồn thẩm quyền duy nhất: mọi thành phần NNLS mâu thuẫn bị loại bỏ, `level2_families` được đối soát trực tiếp từ Stage 5 (và rỗng `[]` khi Stage 5 từ chối tại `T0/T1/T2`), đạt **`0/247 (0.0%)` xung đột split-brain** trên toàn kho thực tế và **`0/25`** trên tập chuẩn vô cơ/Cellulose.
- **Nhãn vật liệu trung tính & tương thích ngược hoàn toàn:** Giữ nguyên enum máy `verdict_tier = "T3_POLYMER_FAMILY"` và `SCHEMA_VERSION = "spectra-axiom.v1"`, nhưng toàn bộ chuỗi hiển thị tiếng Việt tự động điều chỉnh theo đúng bản chất vật liệu (tuyệt đối không gắn chữ `"Nhựa"` cho Cellulose, khoáng vô cơ, oxit, muối hay protein).
- **Kiểm chứng chéo `F1`/`F4` nhận thức hỗn hợp đa thành phần:** Trong hỗn hợp NNLS có `≥ 2` thành phần hoạt động (`weight_fraction ≥ 0.22`), các đỉnh `forbidden_if_pure` của bột độn vô cơ (như `C–H` của nhựa nền đi cùng) được giải thích hợp lệ bởi thành phần đồng hiện diện thay vì bác bỏ oan, trong khi bẫy NNLS đầu độc vẫn bị chặn `40/40 (100.0%)`.

### 2. Động cơ Quang phổ Dao động Vô cơ Nguyên lý Đầu tiên (`38 → 50` Loài / `26 → 31` Họ)
- **Mở rộng `12` loài & `5` họ vô cơ mới xuyên suốt Cấp 1 → Cấp 2.5 → Cấp 5 → Kiểm toán Kho:**
  - **Sunfat vô cơ (`inorganic_sulfate`):** Bari Sunfat (`BaSO₄` Barite — `ν₃` bộ ba `1184/1116/1076`, `ν₁ 982`, `ν₄ 636/608 cm⁻¹`) và Thạch cao (`CaSO₄·2H₂O` Gypsum — `3545/3405`, `1621`, `1116`, bắt buộc `ν₄ 669 cm⁻¹`, cấm `Al–O 712–775 cm⁻¹`).
  - **Phốt phát vô cơ (`inorganic_phosphate`):** Canxi Phốt phát / Apatite (`PO₄³⁻ ν₃ 1036`, `ν₄` đôi `602/564 cm⁻¹`).
  - **Silicat phân lớp & tinh thể (`silicate_mineral`):** Talc (`Mg–OH 3676`, `1016`, `669 cm⁻¹`) và Thạch anh tinh thể `α-SiO₂` (`1082`, đôi `798/778`, `694 cm⁻¹`), bổ sung cùng `kaolin_clay` (`3694/3620/914 cm⁻¹`) và `inorganic_silicate`.
  - **Cacbonat biến thể (`carbonate_caco3`):** Dolomite (`CaMg(CO₃)₂` — `ν₄ 728 cm⁻¹` tách khỏi Calcite `712 cm⁻¹`) và Hydromagnesite / Aragonite (`1480/1422`, `854`, `704 cm⁻¹`).
  - **Hydroxit, Bicarbonat, Nitrat & Oxit kim loại:** Brucite `Mg(OH)₂` MDH (`3698 + 445 cm⁻¹`), Natri Bicarbonat `NaHCO₃` (`inorganic_bicarbonate`), Muối Nitrat `NO₃⁻` (`inorganic_nitrate`, `1382 + 836 cm⁻¹`), Titan Dioxit `TiO₂` và Sắt Oxit / Ferrite `Fe₂O₃/Fe₃O₄` (`inorganic_oxide`, tương thích đối xứng với `alumina_oxide`).
- **Bảo vệ Vùng Cắt Đầu dò MCT `650 cm⁻¹` & Bóc tách Hỗn hợp Vô cơ:** Tự động loại trừ oxyanion (`PO₄³⁻`, `SO₄²⁻`) khi ngưỡng cắt MCT che mất `≥ 50%` trọng số đỉnh bắt buộc và chỉ còn `≤ 1` dải đơn lẻ; yêu cầu quan sát đủ cặp `ν₃ + ν₄` trước khi bóc tách sunfat/phốt phát làm pha thứ cấp trên nhựa/PTFE, và chặn muối tan nước (`NaHCO₃`, `NO₃⁻`) khỏi nhánh bóc tách phụ gia polymer.

### 3. Hệ sinh thái Stage 5.1B / 5.2B / 5.4 & Stage 6 Đa Agent (Kế thừa & Đồng bộ `v0.10.0`)
- **Auto-KK Shadow Recovery:** Tự phục hồi phổ tán sắc Carbon Black (`#212` → `T3_POLYMER_FAMILY acrylic`, `P = 0.906`, trần cứng `T3`, khuyến nghị đo kiểm chứng `Ge ATR`).
- **Bóc tách 2–3 Thành phần Trực giao (`A + B + C`):** Giải tách hỗn hợp hữu cơ–hữu cơ và nhựa–khoáng vô cơ (`PP + BaSO₄`, `PP + Talc`, `PP + Silicate`, `15` ca 2 pha + `1` ca 3 pha trên kho thực) với `0.0%` rò rỉ `T3_COMPOSITE_BLEND` trên LOFO.
- **Thích nghi Ngoại tuyến (`LocalLabPack`) & Giao tiếp Đa Agent (`spectra-axiom.v1`):** Headless Batch CLI (`--batch-dir`, `--report-8d-dir`), Local Agent REST API `7` endpoint (`/api/v1/*`, `--serve-api`), và máy chủ MCP JSON-RPC 2.0 `0` phụ thuộc ngoài (`--mcp-stdio`, `6` công cụ).

---

## Bảng Tiến hóa Kiểm chứng Thực nghiệm (`v0.6.0 → v0.7.0 → v0.8.0 → v0.9.0 → v0.10.0`, Không Thư viện)

| Chỉ tiêu Kiểm chứng (`247` phổ công nghiệp thực tế) | `v0.7.0` | `v0.8.0` | `v0.9.0` | **`v0.10.0`** |
| :--- | :---: | :---: | :---: | :---: |
| Quy mô Bản thể học Nguyên lý Đầu tiên | `34` / `23` | `34` / `23` | `38` / `26` | **`50` loài / `31` họ** (`17` vô cơ) |
| Chuẩn Vô cơ + Cellulose (`25` mẫu DTGS/MCT + `2` hỗn hợp) | — | — | Chưa phủ đủ | **`25/25 PASS`** (`24/25` hạng 1) + **`2/2` blend** |
| Kết luận hành động được — Toàn kho `247` (`T3 + T3C + T4`) | `100/247 (40.5%)` | `161/247 (65.2%)` | `174/247 (70.4%)` | **`176/247 (71.3%)`** (`T4=83, T3=77, T3C=16`) |
| Xung đột Split-Brain Cấp 2 trên `247` phổ thực | Có (Cellulose/vô cơ) | Có (Cellulose/vô cơ) | Có (Cellulose/vô cơ) | **`0/247 (0.0%)`** |
| Tập Thuần Sạch đã hiệu đính nhãn (`n = 108`) | — | `87/87 (100.0%)` @ `80.6%` | `91/91 (100.0%)` @ `84.3%` | **`91/91 (100.0%)`** @ **`84.3%` cov** (`0` lỗi) |
| Tập ánh xạ thư mục thô (`n = 125`) | `57/125 (45.6%)` | `98/125` (`90.8%`) | `93/102 (91.2%)` | **`93/102 (91.2%)`** |
| An toàn Ngoài Danh mục — LOFO (`n = 108`) | `122/125 (97.6%)` | `105/108 (97.2%)` | `104/108 (96.3%)` | **`104/108 (96.3%)`** (**`0` T4, `0` T3C, `0` vô cơ**) |
| An toàn OOD Tổng hợp (`n = 6`) & Thực (`#39, #40`) | `6/6` | `6/6` + `2/2` | `6/6` + `2/2` | **`6/6` + `2/2` (`0.0%` rò rỉ, `L2=[]`)** |
| Chặn Lỗi NNLS Đầu độc (`F4`, `n = 40`) | `40/40 (100%)` | `40/40 (100.0%)` | `40/40 (100.0%)` | **`40/40 (100.0%)`** |
| Hiệu chuẩn Xác suất (`ECE / Brier / AUROC`, `n = 218`) | `0.1001 / 0.1253 / 0.9064` | `0.0626 / 0.0229 / 0.9980` | `0.0675 / 0.0265 / 0.9971` | **`0.0693 / 0.0278 / 0.9971`** |
| Kiểm toán Vệ sinh Kho (`247` phổ) | — | `203` sạch / `44` cờ | `212` sạch / `35` cờ (`38` lỗi) | **`217` sạch / `30` cờ (`30` phát hiện)** |
| Kiểm thử đơn vị & tương thích mã hóa Windows (`cp1252`) | `22` tests | `27` tests | `32/32` passed | **`35/35` passed + `CP1252_SMOKE_OK`** |

---

## Nền tảng Vật lý Quang phổ & Hệ sinh thái 6 Tab (`v0.1 – v0.10`)

- **Giải bài toán PVC Hóa dẻo MCT `650 cm⁻¹`:** Đánh chặn vùng mù `C–Cl` (`605–645 cm⁻¹`), khóa an toàn tại `T3` khi phát hiện phthalate rỉ bề mặt, khuyến nghị đo DTGS xuống `400 cm⁻¹` hoặc rửa bề mặt bằng dung môi.
- **Stage 5.3 Kiểm toán Vệ sinh Kho Phổ (`corpus_audit.py`, CLI `--audit-dir`, GUI Tab 4):** Tự động phát hiện `6` loại sai sót trên thư mục chuẩn nội bộ (`LABEL_CONFLICT`, `OOD_IN_PURE_FOLDER`, `COMPOSITE_IN_PURE_FOLDER`, `DUPLICATE_SPECTRUM`, `QUALITY_REJECT`, `DETECTOR_CUTOFF_RISK`) — hỗ trợ đầy đủ cả polymer lẫn `17` loài khoáng/muối/oxit vô cơ (`217` sạch / `30` cờ trên kho `247` phổ).
- **Phục hồi Pha Tán sắc Kramers–Kronig Nghịch đảo & Giải trộn Mù Đa điểm MCR-ALS (`frontier_physics.py`):** Quét pha Hilbert liên tục `φ ∈ [-65°, +65°]` (`0/217` báo động giả trên phổ sạch) và tách mù SIMPLISMA+NNLS không cần mẫu chuẩn `B` (`R² ≥ 0.9999`, `LOF ≤ 0.63%`).
- **Báo cáo Pháp y 8D Chuẩn A4 (`report_8d.py`) & 6 Tab Green App (`gui_app.py`):** Zero-CDN HTML/Print-to-PDF kèm đồ thị SVG vector, dấu vân tay `SHA-256`, thẩm quyền thống nhất Stage 5, banner Auto-KK Shadow, bảng bóc tách `2–3` thành phần, `5` hồ sơ đầu đo (`Di / Ge / ZnSe / Micro-MCT / Truyền qua`), tách keo `A − α·B`, và so sánh `Ge vs Di`.

---

## Cấu trúc Repository

```text
spectra-axiom/
├── .github/workflows/
│   └── build-win11-portable.yml                                 # Tự động build & phát hành .exe portable Win 11 (GitHub Releases)
├── README.md                                                    # Tổng quan kiến trúc, số liệu kiểm chứng & hướng dẫn sử dụng
├── adr/
│   ├── 0001-opus-ingestion-and-post-hoc-bom.md                  # Đọc OPUS .0 & BOM hậu kiểm
│   ├── 0002-windows-11-portable-green-app.md                    # Đóng gói .exe di động Windows 11
│   ├── 0003-epistemic-self-falsification-and-calibrated-abstention.md # Stage 5, thang T0–T4 & hiệu chuẩn OOF (v0.7.0)
│   ├── 0004-composite-epistemic-peeling-and-corpus-hygiene.md   # Stage 5.2 bóc tách hỗn hợp, PVC MCT-650 & kiểm toán kho (v0.8.0)
│   ├── 0005-orthogonal-three-component-peeling-local-adaptation-and-agent-protocol.md # Stage 5.1B/5.2B/5.4 & Stage 6 MCP/REST (v0.9.0)
│   └── 0006-unified-epistemic-authority-and-inorganic-vibrational-ontology.md # Thống nhất thẩm quyền Stage 5 & 50 loài vô cơ (v0.10.0)
├── debates/
│   ├── 001-design-charter-and-architecture-tradeoffs.md         # Vòng tranh luận #001
│   ├── 002-green-app-portable-architecture.md                   # Vòng tranh luận #002
│   ├── 003-ff-data-empirical-audit-and-l1-v02.md                # Vòng tranh luận #003
│   ├── 004-stage3-unmixing-and-win11-green-app.md               # Vòng tranh luận #004
│   ├── 005-v03-frontier-axioms-shift-elastic-unmixing.md        # Vòng tranh luận #005
│   ├── 006-v04-full-spectrum-forensics-bilingual-lab.md         # Vòng tranh luận #006
│   ├── 007-v05-adversarial-failure-analysis-workbench.md        # Vòng tranh luận #007
│   ├── 008-v06-frontier-kk-mcr-als-8d-report.md                 # Vòng tranh luận #008
│   ├── 009-v07-epistemic-self-falsification-calibration.md      # Vòng tranh luận #009
│   ├── 010-v08-composite-peeling-plasticized-pvc-corpus-audit.md# Vòng tranh luận #010
│   ├── 011-v09-three-component-peeling-auto-kk-local-adaptation-mcp.md # Vòng tranh luận #011 (v0.9.0)
│   └── 012-v010-unified-epistemic-authority-inorganic-spectroscopy.md # Vòng tranh luận #012 (v0.10.0)
├── docs/
│   └── architecture-synthesis.md                                # Tổng hợp kiến trúc nghiên cứu
├── src/spectra_axiom/
│   ├── opus_io.py                                               # Stage 1: OPUS/JCAMP-DX, 5 đầu đo, Harrick, SG denoise, diệt hơi nước
│   ├── forensics.py                                             # Stage 1.5: Pháp y bẫy đo, bóng âm ATR, KK/Carbon Black, kim loại, vi cấu trúc
│   ├── rules_l1.py                                              # Stage 2: 17 luật nhóm chức Cấp 1 (gồm sunfat, phốt phát, nitrat vô cơ)
│   ├── axioms.py                                                # Stage 2.5: Tiên đề hóa lý không thư viện (hữu cơ & vô cơ)
│   ├── unmix.py                                                 # Stage 3–4 + Đối soát Thẩm quyền Stage 5 (Zero Split-Brain)
│   ├── spectroscopic_ontology.py                                # Stage 5.1C (v0.10): Bản thể học 50 loài (33 hữu cơ + 17 vô cơ) / 31 họ
│   ├── epistemic_engine.py                                      # Stage 5.2C (v0.10): Auto-KK, Bóc tách 3 pha, F1–F4 hỗn hợp, bảo vệ MCT oxyanion
│   ├── corpus_audit.py                                          # Stage 5.3: Kiểm toán vệ sinh kho phổ (polymer & vô cơ, 6 loại lỗi)
│   ├── local_adaptation.py                                      # Stage 5.4: LocalLabPack JSON, đăng ký chuẩn cục bộ & hiệu chuẩn OOF ngoại tuyến
│   ├── agent_protocol.py                                        # Stage 6: Envelope spectra-axiom.v1 (engine 0.10.0), Batch & MCP Stdio
│   ├── frontier_physics.py                                      # Phục hồi pha KK nghịch đảo & Giải trộn mù đa điểm MCR-ALS
│   ├── report_8d.py                                             # Báo cáo Pháp y 8D A4 (SVG + SHA-256 + Stage 5 v0.10)
│   ├── lab_tools.py                                             # Tách keo A-αB, So sánh A vs B / Ge vs Di, Quét thư mục nội bộ
│   ├── nomenclature.py                                          # Tầng danh pháp song ngữ Việt–Anh (hữu cơ & vô cơ)
│   ├── gui_app.py                                               # Green App v0.10.0 6 Tab + Local Agent REST API (/api/v1/*)
│   └── cli.py                                                   # CLI v0.10 (--batch-dir, --agent-json, --lab-pack, --serve-api, --mcp-stdio, --gui)
├── tests/
│   └── test_stage1_and_l1.py                                    # 35 kiểm thử đơn vị & kiểm thử đối kháng vật lý–vô cơ–nhận thức–MCP/REST
└── pyproject.toml
```

---

## Hướng dẫn Chạy Nhanh (100% Offline)

### 1. Chạy trên máy QC Windows 11 không cần Python (Green App `.exe` — 1 Click)
Tải trực tiếp `spectra-axiom-win11-portable.exe` (và `SHA256SUMS.txt`) từ trang **[GitHub Releases](https://github.com/togcoder/spectra-axiom/releases)**:
- **Nhấn đúp** để mở giao diện 6 Tab offline (REST `/api/v1/*` hoạt động song song ngay trên localhost).
- Hoặc gọi cùng tệp `.exe` từ PowerShell / AI Agent mà không cần cài Python:
  ```powershell
  # Chạy lô toàn bộ thư mục .0 -> JSON chuẩn spectra-axiom.v1 + Báo cáo 8D HTML từng mẫu
  .\spectra-axiom-win11-portable.exe --batch-dir D:\QC_Samples --output-json results.json --report-8d-dir D:\Reports8D

  # Khởi động Local Agent REST API không giao diện tại cổng 8765 (nạp kèm gói chuẩn nhà máy)
  .\spectra-axiom-win11-portable.exe --serve-api --port 8765 --lab-pack D:\local_lab_pack.json

  # Khởi động máy chủ MCP JSON-RPC 2.0 qua stdio để kết nối trực tiếp với AI Agent
  .\spectra-axiom-win11-portable.exe --mcp-stdio --lab-pack D:\local_lab_pack.json
  ```

### 2. Chạy bằng Python trên máy phát triển hoặc hệ thống đa Agent
```bash
# Giao diện 6 Tab + REST API /api/v1/*
PYTHONPATH=src python3 -m spectra_axiom.cli --gui

# Chạy lô headless + xuất báo cáo 8D + JSON chuẩn spectra-axiom.v1
PYTHONPATH=src python3 -m spectra_axiom.cli --batch-dir /path/to/samples --output-json batch.json --report-8d-dir ./reports_8d

# Phân tích 1 tệp xuất JSON chuẩn cho Agent (kèm LocalLabPack nếu có)
PYTHONPATH=src python3 -m spectra_axiom.cli sample.0 --agent-json --lab-pack local_lab_pack.json --output-json verdict.json

# Khởi động Local Agent REST API (GET /api/v1/health; POST /analyze, /batch, /audit, /subtract, /kk_recover, /custom_archetype)
PYTHONPATH=src python3 -m spectra_axiom.cli --serve-api --port 8765

# Khởi động máy chủ MCP JSON-RPC 2.0 qua stdio (6 công cụ)
PYTHONPATH=src python3 -m spectra_axiom.cli --mcp-stdio

# Các chế độ chuyên sâu khác & Bộ kiểm thử 35 bài
PYTHONPATH=src python3 -m spectra_axiom.cli --demo
PYTHONPATH=src python3 -m spectra_axiom.cli --audit-dir /path/to/company_standards --audit-json audit_report.json
PYTHONPATH=src python3 -m spectra_axiom.cli carbon_black.0 --kk-recover --report-8d report_kk.html
PYTHONPATH=src python3 -m spectra_axiom.cli --mcr-als spot1.0 spot2.0 spot3.0 --n-components 2 --report-8d report_mcr.html
PYTHONPATH=src pytest -q
```
