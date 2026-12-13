<div align="center">

# Spectra-Axiom

**Library-free FTIR identification for Bruker OPUS (`.0`) spectra, driven by physical and chemical rules. Runs offline on Windows 11 and exports an 8D report in one click.**

![version](https://img.shields.io/badge/version-0.9.0-0284c7) ![python](https://img.shields.io/badge/python-%E2%89%A53.10-3776ab) ![platform](https://img.shields.io/badge/Windows%2011-portable%20.exe-7c3aed) ![offline](https://img.shields.io/badge/100%25-offline-059669)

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
# Spectra-Axiom (`v0.9.0` — Autonomous Epistemic Expert FTIR: 3-Component Orthogonal Peeling, Auto-KK Shadow Recovery, Offline Lab Adaptation & Multi-Agent MCP/REST Protocol)

**Library-free, law-driven FTIR spectral identification with a 38-archetype first-principles vibrational ontology, machine-executable expert epistemic protocol (`T0–T4` + 2/3-component `T3_COMPOSITE_BLEND`), automatic Kramers–Kronig shadow recovery capped at `T3`, 4-way adversarial self-falsification (`F1–F4`), MCT `650 cm⁻¹` plasticized-PVC cutoff interception, smooth sign-constrained OOF reliability calibration, offline factory adaptation packs (`LocalLabPack`), Stage 5.3 corpus hygiene auditing, headless batch processing, local `/api/v1/*` REST API, and a zero-dependency MCP JSON-RPC 2.0 stdio server for Bruker OPUS (`.0`).**

> *"Nếu đã là quy luật thì máy sẽ tính tốt hơn người — và khi quy luật chưa đủ bằng chứng, đầu dò bị cắt mù hoặc phổ bị méo tán sắc, máy phải tự biết dừng đúng bậc, giải thích vì sao, kê đơn phép đo kiểm chứng chính xác, và sẵn sàng phối hợp qua chuẩn máy–máy với các AI Agent khác."*

---

## Đột phá kiến trúc `v0.9.0` (Stage 5.1B / 5.2B / 5.4 & Stage 6 Đa Agent)

### 1. Bản thể học Nguyên lý Đầu tiên `38` Loài (`26` Họ) & Tự động Phục hồi Pha `Auto-KK Shadow`
- **Mở rộng `34 → 38` loài** (`spectroscopic_ontology.py`): bổ sung `acrylate_uncured_oligomer` (tách rạch ròi oligomer acrylate chưa đóng rắn có vinyl `=CH₂` `1636 / 1408 / 810 cm⁻¹`), `kaolin_clay` (`3695 / 3620 / 914 cm⁻¹`), `carbohydrate_starch_sugar`, `organic_carboxylate_salt` (`COO⁻ 1578–1632 cm⁻¹`), và dải uốn `Si–O` `450–545 cm⁻¹` trên `inorganic_silicate`. Tiếp tục giữ `PPS`, `PEEK`, `POM` ngoài bản thể học mặc định làm mốc đối chứng OOD thực tế.
- **Auto-KK Shadow Recovery (`epistemic_engine.py` Bước 0):** Khi phát hiện tán sắc phản xạ gương Carbon Black (`dispersive_distortion`), động cơ tự động chạy nhánh phục hồi pha Kramers–Kronig nghịch đảo, **trần cứng bậc kết luận tại `T3_POLYMER_FAMILY`** (`P ≤ 0.91`) và kê đơn ưu tiên số 1 đo kiểm chứng lại bằng đầu dò **`Ge ATR`**. Trên mẫu Carbon Black thực tế (`#212`), hệ thống tự phục hồi đạt `T3_POLYMER_FAMILY acrylic` (`P = 0.906`, `φ = +52.38°`, giảm `99.9%` năng lượng hố âm).

### 2. Stage 5.2B — Bóc tách Hỗn hợp 3 Thành phần Trực giao (`A + B + C`)
- Tổng quát hóa `CompositeHypothesis` hỗ trợ `2–3` thành phần (`n_components`, `components`, `tertiary_*`, giữ tương thích ngược đầy đủ với `v0.8.0`) dưới **Luật Bóc tách Trực giao** và quy tắc `shift_flips <= 1` cho hỗn hợp đồng lượng (chỉ chấp nhận khi họ bị lật thuộc pha phụ `{B, C}` đã bóc tách hợp lệ).
- Giải tách thành công các composite `2–3` pha thực tế (`kaolin_clay + calcium_carbonate_caco3`, `sbs_sbr_elastomer + inorganic_silicate`, `inorganic_silicate + cellulose_polysaccharide`, hỗn hợp `3` pha `cellulose_polysaccharide + metal_stearate_soap + triglyceride_lipid`, hỗn hợp ẩn `35%` Silicone trong PC `P = 0.899`, và `PP + CaCO₃ + Kaolin` `P = 0.713`) mà vẫn khóa chặt **`0/108 (0.0%)` rò rỉ `T3_COMPOSITE_BLEND`** trên LOFO và **`0/9` rò rỉ** trên OOD.

### 3. Stage 5.4 — Thích nghi Phòng thí nghiệm Cục bộ & Tái Hiệu chuẩn Ngoại tuyến (`local_adaptation.py`)
- **`LocalLabPack` (JSON di động, `100% Offline`):** Cho phép từng nhà máy tự đăng ký vật liệu nội bộ ngoài `38` loài chuẩn (ví dụ `PPS`, keo độc quyền) từ `1+` phổ chuẩn bằng `build_archetype_from_spectra()`, tự động trích xuất đỉnh bắt buộc và đỉnh phụ trợ, rồi nạp qua `--lab-pack <path>` hoặc `/api/v1/custom_archetype`.
- **`calibrate_reliability_offline()`:** Tái hiệu chuẩn trọng số logistic đơn điệu ràng buộc dấu bằng `L-BFGS-B` kèm đánh giá chéo phân tầng ngoài mẫu (*stratified K-fold OOF*) và tự sinh mẫu âm LOFO ngay trên máy QC mà không cần internet.

### 4. Stage 6 — Chuẩn Giao tiếp Đa Agent & Tự động hóa (`agent_protocol.py` + `cli.py` + `gui_app.py`)
- **Hợp đồng JSON cố định `spectra-axiom.v1`:** Mọi chế độ máy–máy đều trả về cùng cấu trúc chuẩn (`schema_version = "spectra-axiom.v1"`, `engine_version = "0.9.0"`, `sample` kèm `sha256`, `verdict`, `composite_hypothesis`, `falsification_checks`, `top_candidates`, `blind_spots`, `next_experiments`, `novel_sketch`, `forensics`, `unmix`).
- **Headless Batch CLI:** Quét hàng loạt thư mục `.0` và xuất đồng thời báo cáo JSON lô + Báo cáo Pháp y 8D HTML cho từng mẫu (`--batch-dir`, `--output-json`, `--report-8d-dir`, `--agent-json`, `--lab-pack`).
- **Local Agent REST API (`/api/v1/*` & `--serve-api`):** `7` endpoint chuẩn (`/api/v1/health`, `/api/v1/analyze`, `/api/v1/batch`, `/api/v1/audit`, `/api/v1/subtract`, `/api/v1/kk_recover`, `/api/v1/custom_archetype`).
- **Pure-Stdlib MCP JSON-RPC 2.0 Stdio Server (`--mcp-stdio`):** `0` thư viện ngoài, đóng gói trực tiếp vào tệp `.exe` Windows 11, cung cấp `6` công cụ cho các AI Agent khác: `analyze_spectrum`, `batch_analyze_folder`, `audit_corpus_folder`, `subtract_reference`, `compare_spectra`, `kk_recover_spectrum`.

---

## Bảng Tiến hóa Kiểm chứng Thực nghiệm (`v0.6.0 → v0.7.0 → v0.8.0 → v0.9.0`, Chế độ Không Thư viện)

| Chỉ tiêu Kiểm chứng (`247` phổ công nghiệp thực tế) | `v0.6.0` | `v0.7.0` | `v0.8.0` | **`v0.9.0`** |
| :--- | :---: | :---: | :---: | :---: |
| Kết luận hành động được — Toàn kho `247` (`T3 + T3C + T4`) | `12/247 (4.9%)` | `100/247 (40.5%)` | `161/247 (65.2%)` | **`174/247 (70.4%)`** (`T4=82, T3=75, T3C=17`) |
| Tập Thuần Sạch đã hiệu đính nhãn (`n = 108`) | — | — | `87/87 (100.0%)` @ `80.6%` | **`91/91 (100.0%)`** @ **`84.3%` cov** (`0` lỗi) |
| Tập ánh xạ thư mục thô (`n = 125`) | `11/125 (8.8%)` | `57/125 (45.6%)` | `98/125` (`90.8%` vs thô) | **`93/102 (91.2%)`** vs thô (`0` lỗi hóa học thật) |
| An toàn Ngoài Danh mục — LOFO (`n = 108`) | — | `122/125 (97.6%)` | `105/108 (97.2%)` | **`104/108 (96.3%)`** (**`0.0%` lọt `T4` & `T3C`**) |
| An toàn OOD Tổng hợp (`n = 6`) & Thực (`PPS, PEEK, POM`) | — | `6/6` | `6/6` + `2/2` | **`6/6` tổng hợp + `3/3` thực (`0.0%` rò rỉ)** |
| Chặn Lỗi NNLS Đầu độc (`F4`, `n = 40`) | `0/40 (0%)` | `40/40 (100%)` | `40/40 (100.0%)` | **`40/40 (100.0%)`** |
| Hiệu chuẩn Xác suất (`ECE / Brier / AUROC`, `n = 218`) | `0.2714 / 0.2335 / —` | `0.1001 / 0.1253 / 0.9064` | `0.0626 / 0.0229 / 0.9980` | **`0.0675 / 0.0265 / 0.9971`** |
| Tự động phục hồi Carbon Black (`#212`) & Hỗn hợp `3` pha | — | — | Thủ công / `2` pha | **Auto-KK `T3` (`P=0.906`) + `3` pha (`#224` & `PP+CaCO₃+Kaolin`)** |
| Kiểm thử đơn vị & tương thích mã hóa Windows (`cp1252`) | `16` tests | `22` tests | `27` tests | **`32/32` passed + `CP1252_SMOKE_OK`** |

---

## Nền tảng Vật lý Quang phổ & Hệ sinh thái 6 Tab (`v0.1 – v0.9`)

- **Giải bài toán PVC Hóa dẻo MCT `650 cm⁻¹`:** Đánh chặn vùng mù `C–Cl` (`605–645 cm⁻¹`), khóa an toàn tại `T3` khi phát hiện phthalate rỉ bề mặt (`#130`, `P = 0.933`, `pvc_alert = True`), khuyến nghị đo DTGS xuống `400 cm⁻¹` hoặc rửa bề mặt bằng dung môi.
- **Stage 5.3 Kiểm toán Vệ sinh Kho Phổ (`corpus_audit.py`, CLI `--audit-dir`, GUI Tab 4):** Tự động phát hiện `6` loại sai sót trên thư mục chuẩn nội bộ (`LABEL_CONFLICT`, `OOD_IN_PURE_FOLDER`, `COMPOSITE_IN_PURE_FOLDER`, `DUPLICATE_SPECTRUM`, `QUALITY_REJECT`, `DETECTOR_CUTOFF_RISK`) — phát hiện `35` mẫu có vấn đề (`38` cảnh báo) trên kho `247` phổ.
- **Phục hồi Pha Tán sắc Kramers–Kronig Nghịch đảo & Giải trộn Mù Đa điểm MCR-ALS (`frontier_physics.py`):** Quét pha Hilbert liên tục `φ ∈ [-65°, +65°]` (`0/217` báo động giả trên phổ sạch) và tách mù SIMPLISMA+NNLS không cần mẫu chuẩn `B` (`R² ≥ 0.9999`, `LOF ≤ 0.63%`).
- **Báo cáo Pháp y 8D Chuẩn A4 (`report_8d.py`) & 6 Tab Green App (`gui_app.py`):** Zero-CDN HTML/Print-to-PDF kèm đồ thị SVG vector, dấu vân tay `SHA-256`, banner Auto-KK Shadow, bảng bóc tách `2–3` thành phần, `5` hồ sơ đầu đo (`Di / Ge / ZnSe / Micro-MCT / Truyền qua`), tách keo `A − α·B`, và so sánh `Ge vs Di`.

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
│   └── 0005-orthogonal-three-component-peeling-local-adaptation-and-agent-protocol.md # Stage 5.1B/5.2B/5.4 & Stage 6 MCP/REST (v0.9.0)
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
│   └── 011-v09-three-component-peeling-auto-kk-local-adaptation-mcp.md # Vòng tranh luận #011 (v0.9.0)
├── docs/
│   └── architecture-synthesis.md                                # Tổng hợp kiến trúc nghiên cứu
├── src/spectra_axiom/
│   ├── opus_io.py                                               # Stage 1: OPUS/JCAMP-DX, 5 đầu đo, Harrick, SG denoise, diệt hơi nước
│   ├── forensics.py                                             # Stage 1.5: Pháp y bẫy đo, bóng âm ATR, KK/Carbon Black, kim loại, vi cấu trúc
│   ├── rules_l1.py                                              # Stage 2: 14 luật nhóm chức Cấp 1
│   ├── axioms.py                                                # Stage 2.5: Tiên đề hóa lý không thư viện
│   ├── unmix.py                                                 # Stage 3–4: NNLS 650–3760 cm⁻¹ dịch đỉnh ±6 cm⁻¹, Conformal & BOM
│   ├── spectroscopic_ontology.py                                # Stage 5.1B (v0.9): Bản thể học 38 loài / 26 họ
│   ├── epistemic_engine.py                                      # Stage 5.2B (v0.9): Auto-KK Shadow, Bóc tách 3 pha trực giao, F1–F4, MCT-650
│   ├── corpus_audit.py                                          # Stage 5.3: Kiểm toán vệ sinh kho phổ (6 loại lỗi)
│   ├── local_adaptation.py                                      # Stage 5.4 (v0.9): LocalLabPack JSON, đăng ký chuẩn cục bộ & hiệu chuẩn OOF ngoại tuyến
│   ├── agent_protocol.py                                        # Stage 6 (v0.9): Envelope spectra-axiom.v1, Headless Batch & MCP JSON-RPC 2.0 Stdio
│   ├── frontier_physics.py                                      # Phục hồi pha KK nghịch đảo & Giải trộn mù đa điểm MCR-ALS
│   ├── report_8d.py                                             # Báo cáo Pháp y 8D A4 (SVG + SHA-256 + Stage 5 v0.9)
│   ├── lab_tools.py                                             # Tách keo A-αB, So sánh A vs B / Ge vs Di, Quét thư mục nội bộ
│   ├── nomenclature.py                                          # Tầng danh pháp song ngữ Việt–Anh
│   ├── gui_app.py                                               # Green App v0.9.0 6 Tab + Local Agent REST API (/api/v1/*) + serve_api_only()
│   └── cli.py                                                   # CLI v0.9 (--batch-dir, --agent-json, --lab-pack, --serve-api, --mcp-stdio, --gui)
├── tests/
│   └── test_stage1_and_l1.py                                    # 32 kiểm thử đơn vị & kiểm thử đối kháng vật lý–nhận thức–MCP/REST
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

# Các chế độ chuyên sâu khác & Bộ kiểm thử 32 bài
PYTHONPATH=src python3 -m spectra_axiom.cli --demo
PYTHONPATH=src python3 -m spectra_axiom.cli --audit-dir /path/to/company_standards --audit-json audit_report.json
PYTHONPATH=src python3 -m spectra_axiom.cli carbon_black.0 --kk-recover --report-8d report_kk.html
PYTHONPATH=src python3 -m spectra_axiom.cli --mcr-als spot1.0 spot2.0 spot3.0 --n-components 2 --report-8d report_mcr.html
PYTHONPATH=src pytest -q
```
