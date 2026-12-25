<div align="center">

# Spectra-Axiom

**Library-free FTIR identification for Bruker OPUS (`.0`) spectra, driven by physical and chemical rules. Runs offline on Windows 11 and exports an 8D report in one click.**

![version](https://img.shields.io/badge/version-1.1.0-0284c7) ![python](https://img.shields.io/badge/python-%E2%89%A53.10-3776ab) ![platform](https://img.shields.io/badge/Windows%2011-portable%20.exe-7c3aed) ![offline](https://img.shields.io/badge/100%25-offline-059669)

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
# Spectra-Axiom (`v1.1.0` — Enterprise Air-Gapped Offline, 4-Language `vi/en/ja/zh` & Maxwell–Wilson–Popper C11/WASM Core)

**Hệ thống pháp y phổ FTIR không cần thư viện, dựa trên quy luật vật lý–hóa học nguyên lý đầu tiên: hợp nhất một lõi C11 không phụ thuộc biên dịch đa mục tiêu (`.so` / `.dll` / CLI nhị phân OPUS `< 100 KB` / WebAssembly chạy trực tiếp trên trình duyệt ngoại tuyến), nghịch đảo hằng số quang học Maxwell–Fresnel $(n, k, \varepsilon', \varepsilon'', \operatorname{Im}(-1/\varepsilon))$ chống dịch đỉnh Reststrahlen, Vi cắt lớp 3D không phá hủy bằng ma trận Abeles $2\times 2$, hình ảnh siêu phổ FPA `64×64` tăng tốc OpenMP, suy luận cấu trúc phân tử De Novo Wilson–GF kèm giả thuyết SMILES cho chất ngoại miền, cùng đầy đủ Thẩm quyền Nhận thức Thống nhất `50` loài / `31` họ (`0` split-brain), `7` Tab Green App, `12` tuyến REST `/api/v1/*` và `9` công cụ MCP JSON-RPC 2.0.**

> *"Vượt khỏi giới hạn Python bằng một lõi C11/WASM không phụ thuộc; vượt khỏi phổ hấp thụ 1D phẳng bằng phương trình Maxwell–Fresnel và ma trận Abeles 3D; vượt khỏi danh mục khép kín bằng giải tích dao động Wilson–GF — nhưng tuyệt đối giữ nguyên kỷ luật tự bác bỏ Popperian: không bao giờ đánh đồng giả thuyết de novo với bằng chứng chuẩn hay ép chất vô cơ/Cellulose mang nhãn nhựa."*

> **Định hướng Công nghệ & Khoảng trống Lõi (`North Star`):** Xem [NORTH_STAR.md](NORTH_STAR.md) để nắm rõ **5 thiếu sót thực sự còn tồn tại sau `v1.1.0`**, **7 Đích đến Công nghệ FTIR Mũi nhọn** (đa hãng máy, hiệu chỉnh Mie/IRRAS/DRIFTS, săn dị vật vi lượng `< 1%`, định lượng `wt%` ít mẫu, De Novo tổ hợp thật, đồng nhất trí tuệ vào 1 tệp HTML/WASM & tự dạy 60 giây tại xưởng), cùng **Hàng rào Thực dụng Doanh nghiệp** để các nghiên cứu tương lai không đi lệch đường.

---

## Phiên bản `v1.1.0` — Hoàn toàn Offline, Hỗ trợ `vi/en/ja/zh` & Thân thiện Máy Doanh nghiệp

- **100% Air-Gapped Offline (Zero Telemetry, Zero CDN):** Toàn bộ tính toán, font hệ thống, biểu đồ SVG, WebAssembly và báo cáo A4 8D chạy hoàn toàn trên RAM máy tính nội bộ.
- **Hệ 4 Ngôn ngữ đồng bộ (`vi` / `en` / `ja` / `zh`):** Hỗ trợ Tiếng Việt, Tiếng Anh, Tiếng Nhật (`日本語`) và Tiếng Trung giản thể (`中文`) xuyên suốt Green App GUI, WebAssembly Studio, Báo cáo 8D A4, Bảng tên công nghiệp và CLI (`--lang vi|en|ja|zh` hoặc `SPECTRA_AXIOM_LANG`).
- **Tăng cường Bảo mật & Tương thích Hàng rào Doanh nghiệp (No Admin / No Firewall Prompt / No `%TEMP%` Extraction):**
  1. **Tier 0 — Zero-Install Air-Gapped HTML (`spectra-axiom-studio-offline.html`):** Mở trực tiếp bằng Edge/Chrome, **không chạy `.exe`**, không cần quyền Admin, không bị SmartScreen / AppLocker / WDAC / EDR chặn.
  2. **Tier 1 — Thư mục Doanh nghiệp Windows 11 (`spectra-axiom-win11-enterprise-folder.zip`, PyInstaller `--onedir --noupx`):** Giải nén vào `Documents` rồi chạy `Start-Spectra-Axiom.cmd`. **Không giải nén DLL vào `%TEMP%`** khi chạy (an toàn trước rule chặn `%TEMP%` của AppLocker / Defender ASR), không nén UPX, chỉ lắng nghe `127.0.0.1` (không bật popup Windows Firewall). Hỗ trợ `SPECTRA_AXIOM_BROWSER_MODE=tab` hoặc `SPECTRA_AXIOM_NO_BROWSER=1`.
  3. **Tier 2 — Bản đơn tệp & CLI C11 thuần (`spectra-axiom-win11-portable.exe` build `--noupx`, `spectra-axiom-native-win64.exe`):** Dành cho USB kỹ thuật hoặc pipeline không Python.
- **Bảo mật HTTP/MCP/Parser:** Chặn DNS Rebinding (`Host`), CSRF (`Origin` / `Sec-Fetch-Site`), giới hạn kích thước tệp OPUS/HTTP/MCP, phòng chống XSS & CSV Formula Injection, CSP chuẩn trên HTML/8D, kiểm soát `allowed_root` và xác thực Bearer token tùy chọn.

---

## Đột phá Kiến trúc `v1.0.0` (Maxwell–Wilson–Popper Frontier)

### 1. Một Lõi C11 Không Phụ thuộc — Bốn Đầu ra Triển khai (`native/spectra_axiom_core.{h,c}`, `native/spectra_axiom_cli.c`)
- **Tăng tốc trực tiếp Python (`ctypes`, ABI `10000`) & dự phòng NumPy/SciPy liền mạch:** `libspectra_axiom_core.so` (`49.6 KB` trên Linux) và `spectra_axiom_core.dll` (liên kết tĩnh `libgcc`, **0 phụ thuộc `libgomp-1.dll`** trên Windows 11 sạch).
- **Trình thực thi CLI không cần Python tích hợp giải mã nhị phân Bruker OPUS `.0` + JCAMP-DX thuần C11:** `spectra-axiom-native` (`68.0 KB` trên Linux) và `spectra-axiom-native-win64.exe` (Windows tĩnh). Đã kiểm chứng giải mã + nghịch đảo quang học **`247/247 (100.0%)`** tệp công nghiệp thực tế trong **`1.188 giây`** (`4.812 ms/tệp`, sai lệch biên số sóng tối đa $\le 1.81\text{ cm}^{-1}$).
- **Zero-Install Air-Gapped WebAssembly Forensic Studio (`web/spectra-axiom-studio.html` → `spectra-axiom-studio-offline.html`):** Biên dịch cùng mã nguồn C11 sang `wasm32` (`-nostdlib -fno-builtin`, `0` cảnh báo) và đóng gói thành một tệp HTML duy nhất chạy 100% cục bộ trên trình duyệt, kéo-thả tệp `.0` trực tiếp không cần cài đặt hay mạng Internet.

### 2. Nghịch đảo Hằng số Quang học Maxwell–Fresnel Chính xác (`maxwell_tomography.py`, C11 `sa_fresnel_kk_invert`)
- Sử dụng thuật toán **Bertie–Eysel / Yamamoto–Ishida Complex Reflection-Phase Kramers–Kronig** kết hợp đồng nhất thức giải tích chính xác tại $\theta = 45^\circ$ ($r_p(45^\circ) \equiv r_s(45^\circ)^2 \implies R_s = (-1 + \sqrt{1 + 8 R_{\text{unpol}}})/2$), khôi phục trọn bộ $n(\nu), k(\nu), \varepsilon'(\nu), \varepsilon''(\nu)$ và hàm tổn hao phonon dọc $\operatorname{Im}(-1/\varepsilon(\nu))$.
- **Chữa lệch đỉnh tán sắc Reststrahlen vô cơ:** Hội tụ trong `1` vòng lặp (`A_mae = 0.000000`), xử lý cả dải siêu mạnh có $n(\nu) < 1.0$ vượt góc tới hạn $n_c$:
  - Diamond Strong (`S = 0.35`): ATR dịch `-70.45 cm⁻¹` $\to$ khôi phục chính xác **`0.00 cm⁻¹`** sai số đỉnh.
  - Ge Reststrahlen (`S = 0.90`): ATR dịch `-49.32 cm⁻¹` $\to$ khôi phục chính xác **`0.00 cm⁻¹`** sai số đỉnh.
  - Diamond Reststrahlen cực mạnh (`S = 0.90`): ATR dịch `-154.99 cm⁻¹` $\to$ đưa về cách đỉnh TO thực `+14.09 cm⁻¹`.
- **Hiệu năng:** **`0.249 ms`** ở `N = 1024` (**`12.43×`** nhanh hơn Python); quét toàn bộ **`247` phổ thực tế trong `170.34 ms`** (phát hiện `217/247` phổ dịch $\ge 5\text{ cm}^{-1}$, `198/247` phổ dịch $\ge 10\text{ cm}^{-1}$, `70/247` phổ mang dấu hiệu Reststrahlen).

### 3. Vi cắt lớp 3D Không phá hủy (3D Virtual Microtome) & Siêu phổ FPA `64×64`
- **Ma trận truyền sóng phức $2\times 2$ Abeles (`run_virtual_microtome_dual_crystal` & `run_single_crystal_chromatic_tomography`):**
  - Dual-Crystal (`Ge + Diamond`) đo bề dày lớp phủ `Silicone` trên nền `PC` qua 5 mốc `[0.12, 0.25, 0.50, 1.00, 2.00] µm`: sai số tuyệt đối trung bình **MAE = `0.00000 µm`**, $R^2 = 1.00000$, phân biệt chính xác `OVERLAYER_SURFACE` vs `HOMOGENEOUS_BULK` vs `BURIED_SUBLAYER`.
  - Single-Crystal Chromatic (chỉ cần 1 tinh thể Kim cương): độ dày thực `0.55 µm` $\to$ ước lượng **`0.5781 µm`** (`OVERLAYER_SURFACE`).
- **Hình ảnh Hóa học Siêu phổ FPA `64×64` (`analyze_hyperspectral_fpa`):** Giải `4,096` điểm ảnh × `512` số sóng × `6` pha trong **`6.32 ms`** (**`647,910` điểm ảnh/giây**, **`34.95×`** nhanh hơn Python NNLS), đạt trung bình $R^2 = 0.9785$ và khoanh vùng chính xác **`56` điểm nóng bất thường ngoại miền (`OOD_ANOMALY`)**.

### 4. Suy luận Cấu trúc De Novo Wilson–GF (`denovo_physics.py`) — Cách ly An toàn khỏi Bản thể học Đóng
- **Giải phân tích đa dao động tử giả Voigt (C11 damped Levenberg–Marquardt):** **`1.15 ms`** trên PEEK (`N = 1024`) so với SciPy `58.84 ms` (**`51.26×`** nhanh hơn).
- Tính trực tiếp hằng số lực liên kết Hooke $k_{\text{eff}}$ (N/m), năng lượng liên kết hydro Badger–Bauer $-\Delta H_{\text{HB}}$ (kJ/mol), đối xứng thế vòng thơm và chấm điểm giả thuyết cấu trúc SMILES bằng mô phỏng thuận (Analysis-by-Synthesis).
- **Kiểm chứng trên 6 phân tử ngoại miền chưa có trong 50 loài Stage 5:** Đạt **`6/6 (100.0%)` Top-1** (PEEK `0.9611`, PPS `0.9707`, POM `0.9790`, Polyurea `0.9565`, Triphenyl Phosphate `0.9806`, Sulfonamide `0.9779`; Voigt $R^2 \ge 0.99995$), mọi kết quả đều mang tem bất biến `DE_NOVO_HYPOTHESIS_UNVERIFIED_IN_ONTOLOGY`.

---

## Bảng Kiểm chứng Hiệu năng & Hồi quy (`v0.7.0 → v0.10.0 → v1.0.0`)

### 1. Kiểm chứng Hiệu năng Lõi C11 vs Python (`v1.0.0`)

| Tác vụ Vật lý `v1.0.0` | Lõi C11 Native | Nhánh Python/SciPy | Tăng tốc | Độ chính xác Thực nghiệm |
| :--- | :---: | :---: | :---: | :--- |
| Nghịch đảo Maxwell–Fresnel KK (`N = 1024`) | **`0.249 ms`** | `3.093 ms` | **`12.43×`** | `A_mae = 0.000000`, `0.00 cm⁻¹` sai số (`S=0.35` Di / `S=0.90` Ge) |
| Vi cắt lớp 3D Dual-Crystal Abeles (`5` độ dày) | **`37.7–40.9 ms`** | — | Lõi C11 | **MAE = `0.00000 µm`**, `100%` phân loại 3 chế độ địa tầng |
| Siêu phổ FPA `64×64` (`4,096 px × 512 wn × 6` pha) | **`6.32 ms`** (`647,911 px/s`) | `220.96 ms` (`18,537 px/s`) | **`34.95×`** | `mean R² = 0.9785`, phát hiện `56` điểm nóng OOD |
| Giải phân tích Voigt LM (`PEEK`, `N = 1024`) | **`1.15 ms`** | `58.84 ms` | **`51.26×`** | **`6/6 (100.0%)` Top-1** phân tử OOD, Voigt $R^2 \ge 0.99995$ |
| Trình đọc OPUS/JCAMP độc lập (`247` tệp thực) | **`1.188 s`** (`4.81 ms/tệp`) | — | 0 Python | **`247/247 (100.0%)`** đọc sạch (`max Δν ≤ 1.81 cm⁻¹`) |

### 2. Kiểm định `0` Suy giảm trên Kho `247` Phổ Công nghiệp Thực tế (`exact_match_excl_version = true`)

| Chỉ tiêu Kiểm chứng (`247` phổ thực tế, Không Thư viện) | `v0.7.0` | `v0.9.0` | `v0.10.0` | **`v1.0.0`** |
| :--- | :---: | :---: | :---: | :---: |
| Quy mô Bản thể học Nguyên lý Đầu tiên | `34` / `23` | `38` / `26` | `50` / `31` | **`50` loài / `31` họ** (`17` vô cơ) |
| Chuẩn Vô cơ + Cellulose (`25` mẫu DTGS/MCT + `2` hỗn hợp) | — | — | `25/25 PASS` + `2/2` | **`25/25 PASS`** (`24/25` hạng 1) + **`2/2` blend** |
| Kết luận hành động được — Toàn kho `247` (`T3 + T3C + T4`) | `100/247 (40.5%)` | `174/247 (70.4%)` | `176/247 (71.3%)` | **`176/247 (71.3%)`** (`T4=83, T3=77, T3C=16`) |
| Xung đột Split-Brain Cấp 2 trên `247` phổ thực | Có | Có | `0/247 (0.0%)` | **`0/247 (0.0%)`** |
| Tập Thuần Sạch đã hiệu đính nhãn (`n = 108`) | — | `91/91 (100.0%)` | `91/91 (100.0%)` | **`91/91 (100.0%)`** @ **`84.3%` cov** (`0` lỗi) |
| An toàn Ngoài Danh mục — LOFO (`n = 108`) | `122/125 (97.6%)` | `104/108 (96.3%)` | `104/108 (96.3%)` | **`104/108 (96.3%)`** (**`0` T4, `0` T3C**) |
| An toàn OOD Tổng hợp (`n = 6`) & Chặn NNLS Đầu độc (`n = 40`) | `6/6` · `40/40` | `6/6` · `40/40` | `6/6` · `40/40` | **`0/6` rò rỉ · `40/40 (100.0%)` bị chặn** |
| Hiệu chuẩn Xác suất (`ECE / Brier / AUROC`, `n = 218`) | `0.1001 / 0.1253 / 0.9064` | `0.0675 / 0.0265 / 0.9971` | `0.0693 / 0.0278 / 0.9971` | **`0.0693 / 0.0278 / 0.9971`** |
| Kiểm toán Vệ sinh Kho (`247` phổ) | — | `212` sạch / `35` cờ | `217` sạch / `30` cờ | **`217` sạch / `30` cờ (`30` phát hiện)** |
| Kiểm thử đơn vị & tương thích Windows (`cp1252`) | `22` tests | `32/32` passed | `35/35` passed | **`46/46` passed + `CP1252_V100_SMOKE_OK`** |

---

## Cấu trúc Repository

```text
spectra-axiom/
├── .github/workflows/
│   └── build-win11-portable.yml         # CI/CD 3 tác vụ: Linux/WASM + Win11 (.dll/.exe) + GitHub Release
├── native/
│   ├── spectra_axiom_core.h             # Giao diện ABI C11 (SA_ABI_VERSION = 10000)
│   ├── spectra_axiom_core.c             # Lõi C11/WASM không phụ thuộc (FFT/KK, Fresnel, Abeles, Voigt LM, FPA OpenMP)
│   ├── spectra_axiom_cli.c              # Trình CLI độc lập không Python kèm bộ đọc OPUS .0 / JCAMP-DX thuần C11
│   └── embed_wasm_studio.py             # Đóng gói spectra-axiom-core.wasm vào HTML ngoại tuyến 1 tệp
├── web/
│   └── spectra-axiom-studio.html        # Trình duyệt WASM Forensic Studio (kéo-thả .0, đồ thị n/k/LO-TO, không cần cài)
├── adr/
│   ├── 0001..0006-*.md                  # Các quyết định kiến trúc v0.1 – v0.10
│   └── 0007-polyglot-c11-wasm-maxwell-tomography-and-denovo-physics.md  # ADR v1.0.0
├── debates/
│   ├── 001..012-*.md                    # Các vòng tranh luận #001 – #012
│   └── 013-v100-maxwell-wilson-popper-native-c11-wasm-tomography.md     # Vòng tranh luận #013 (v1.0.0)
├── src/spectra_axiom/
│   ├── native_bridge.py                 # Cầu nối ctypes tới .so/.dll + dự phòng NumPy/SciPy liền mạch
│   ├── maxwell_tomography.py            # Nghịch đảo quang học Maxwell–Fresnel, Vi cắt lớp 3D Abeles & FPA 64×64
│   ├── denovo_physics.py                # Giải phân tích Voigt, hằng số lực Wilson-GF, Badger–Bauer & SMILES De Novo
│   ├── spectroscopic_ontology.py        # Bản thể học đóng 50 loài (33 hữu cơ + 17 vô cơ) / 31 họ
│   ├── epistemic_engine.py              # Stage 5 Thống nhất Thẩm quyền, Auto-KK, Bóc tách 3 pha, F1–F4, MCT guard
│   ├── corpus_audit.py                  # Stage 5.3 Kiểm toán vệ sinh kho phổ (6 loại lỗi)
│   ├── local_adaptation.py              # Stage 5.4 LocalLabPack & hiệu chuẩn OOF ngoại tuyến
│   ├── agent_protocol.py                # Stage 6 Envelope spectra-axiom.v1 (engine 1.0.0), Batch & 9 công cụ MCP Stdio
│   ├── opus_io.py / forensics.py / rules_l1.py / axioms.py / unmix.py / frontier_physics.py / report_8d.py / lab_tools.py / nomenclature.py
│   ├── gui_app.py                       # Green App v1.0.0 7 Tab + 12 tuyến Local Agent REST API (/api/v1/*)
│   └── cli.py                           # CLI v1.0.0 (--optical-invert, --denovo, --microtome-demo, --fpa-demo, --serve-api, --mcp-stdio, --gui)
├── tests/
│   ├── test_stage1_and_l1.py            # 36 kiểm thử nền tảng, vô cơ, nhận thức, GUI, REST & MCP
│   └── test_v100_frontier.py            # 10 kiểm thử frontier v1.0.0 (C11, Maxwell, Microtome, FPA, De Novo, REST/MCP)
└── pyproject.toml                       # version = "1.0.0"
```

---

## Hướng dẫn Triển khai & Chạy Nhanh (100% Offline)

### 1. Không cài đặt — Trình duyệt WebAssembly Air-Gapped (Mọi hệ điều hành)
Tải `spectra-axiom-studio-offline.html` từ **[GitHub Releases](https://github.com/togcoder/spectra-axiom/releases)** và mở trực tiếp bằng Chrome/Edge/Firefox (không cần máy chủ, không cần Internet, không cần Python) để kéo-thả tệp `.0`, nghịch đảo quang học $(n, k, \operatorname{Im}(-1/\varepsilon))$ và chạy mô phỏng Vi cắt lớp 3D ngay trong trình duyệt.

### 2. Trình dòng lệnh C11 Siêu nhẹ (`< 100 KB`, 0 Python)
Tải `spectra-axiom-native-win64.exe` (Windows) hoặc `spectra-axiom-native-linux-x64` (Linux) từ Releases:
```bash
# Kiểm thử tự thân Maxwell–Fresnel + Vi cắt lớp 3D + Voigt LM
./spectra-axiom-native --demo

# Đọc trực tiếp tệp nhị phân Bruker OPUS .0 và xuất JSON hằng số quang học thực
./spectra-axiom-native --optical-invert sample.0

# Đo thông lượng siêu phổ mảng tiêu cự FPA 64x64
./spectra-axiom-native --bench-fpa 64
```

### 3. Windows 11 Green App Đầy đủ 7 Tab + REST API + MCP (`spectra-axiom-win11-portable.exe`)
Tải `spectra-axiom-win11-portable.exe` (đã nhúng sẵn `spectra_axiom_core.dll` không phụ thuộc DLL ngoài) và `SHA256SUMS.txt`:
- **Nhấn đúp** để mở giao diện 7 Tab offline (Tab 7 hỗ trợ Nghịch đảo Quang học, Vi cắt lớp 3D, Siêu phổ FPA và Suy luận De Novo; REST `/api/v1/*` hoạt động song song trên localhost).
- Hoặc gọi từ PowerShell / AI Agent:
  ```powershell
  .\spectra-axiom-win11-portable.exe --batch-dir D:\QC_Samples --output-json results.json --report-8d-dir D:\Reports8D
  .\spectra-axiom-win11-portable.exe sample.0 --optical-invert --crystal diamond --n-inf 1.49 --denovo
  .\spectra-axiom-win11-portable.exe --microtome-demo
  .\spectra-axiom-win11-portable.exe --fpa-demo
  .\spectra-axiom-win11-portable.exe --serve-api --port 8765 --lab-pack D:\local_lab_pack.json
  .\spectra-axiom-win11-portable.exe --mcp-stdio --lab-pack D:\local_lab_pack.json
  ```

### 4. Biên dịch cục bộ & Chạy từ Mã nguồn Python (`46/46` tests)
```bash
# Biên dịch lõi C11 (Linux)
gcc -O3 -Wall -Wextra -fopenmp -shared -fPIC native/spectra_axiom_core.c -lm -o /tmp/libspectra_axiom_core.so
gcc -O3 -Wall -Wextra -fopenmp native/spectra_axiom_cli.c native/spectra_axiom_core.c -lm -o /tmp/spectra-axiom-native

# Chạy toàn bộ 46 bài kiểm thử với lõi C11 kích hoạt
PYTHONPATH=src SPECTRA_AXIOM_NATIVE_LIB=/tmp/libspectra_axiom_core.so pytest -q

# Khởi động Green App 7 Tab + 12 tuyến REST API /api/v1/*
PYTHONPATH=src SPECTRA_AXIOM_NATIVE_LIB=/tmp/libspectra_axiom_core.so python3 -m spectra_axiom.cli --gui
```
