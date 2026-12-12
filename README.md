# Spectra-Axiom (`v0.5.0` — Adversarial Failure-Analysis Lab & Cross-Crystal Workbench)

**Library-free, law-driven FTIR spectral identification, proactive adversarial artifact interception, shift-aware glue subtraction (`A − α·B`), deep `A vs B` / `Ge vs Di` depth comparison, 100% offline company folder matching, and bilingual Vietnamese/English QC reporting for Bruker OPUS (`.0`).**

> *"Nếu đã là quy luật thì máy sẽ tính tốt hơn người."*

## Đột phá kiến trúc `v0.5.0` (Phòng thí nghiệm Pháp y FTIR Chống bẫy chủ động — 100% Offline)

Trong thực chiến phân tích lỗi (Failure Analysis) nhà máy sản xuất loa, phổ FTIR đo được hiếm khi sạch đẹp như mẫu chuẩn: dị vật siêu nhỏ bị dính keo công ty, mẫu cao su đen chứa muội than bị méo đỉnh trên đầu kim cương, phổ nhiễu nặng SNR thấp, gai hơi nước khí quyển tạo đỉnh giả, tinh thể ATR dính cặn khi quét nền, hoặc mạt kim loại không hoạt động IR khiến phần mềm tìm thư viện thương mại (HQI) đoán bừa tự tin.

**Spectra-Axiom `v0.5.0`** kết hợp 5 tầng hóa–lý không thư viện với **6 Bộ Đánh chặn Bẫy Quang học Chủ động** và **4 Phân hệ Thực chiến trên Green App Windows 11**:

### 1. Bộ Đánh chặn Bẫy Đo & Hướng dẫn Đầu đo Chủ động (`opus_io.py`, `forensics.py`, `unmix.py`)
- **Hồ sơ Quang học Đầy đủ 5 Đầu đo (`Di / Ge / ZnSe / Micro-MCT / Truyền qua`):** `Diamond ATR` ($n_1=2.40$) khóa vùng 2-phonon `1900–2235 cm⁻¹`; chuyển sang **`Germanium ATR`** ($n_1=4.00$, độ xuyên sâu nông `~0.65 µm`) tự động **mở khóa `C≡N` (`2237 cm⁻¹`) của ABS/NBR và `N=C=O` (`2270 cm⁻¹`) của keo PU**, đồng thời hỗ trợ chuẩn hóa độ xuyên sâu **Harrick ($d_p(\nu) \propto 1/\nu$)** khi đối chiếu chéo ATR ↔ Truyền qua.
- **Khử nhiễu Thích nghi SNR & Khóa Chống Đoán Bừa:** Tính `raw_snr` trên phổ gốc chưa nội suy; tự bật bộ lọc Savitzky–Golay bảo toàn hình dạng đỉnh khi `raw_snr < 28` (giữ chặt sàn nhiễu tương quan để chống đỉnh giả trên phổ phẳng), và **khóa cứng `LEVEL_3` (`components = []`)** khi `raw_snr < 10` (`LOW_SNR_UNRELIABLE`).
- **Diệt Răng cưa Hơi nước Khí quyển:** Phát hiện và triệt tiêu gai quay–dao động `H₂O(g)` vùng `1380–1880` & `3550–3920 cm⁻¹` (`13/13` mẫu nhiễu hơi nước trong kho 247 phổ công nghiệp được chặn sạch), ngăn tạo đỉnh `O–H` khoáng giả trên vi mẫu.
- **Bắt Bóng âm Tinh thể ATR Bẩn (`Negative Ghost Peaks`):** Dùng đường nền cứng phân vị 5% + sàn tĩnh (`2500–2750` & `3750–3950 cm⁻¹`) mà `arPLS` không thể che giấu, tự chẩn đoán cặn dính tinh thể bằng tiếng Việt (Silicone/Silicat, cồn IPA, keo Ester) với `0/247` báo động giả trên phổ sạch.
- **Phát hiện Méo Tán sắc Kramers–Kronig & Mẫu đen Carbon Black:** Bắt chính xác băng dính dẫn điện Carbon Black (`1/247` với `0` báo động giả) và chủ động khuyến nghị chuyển sang đầu đo **Germanium (Ge ATR)**.
- **Cổng Chặn Kim loại / Muội than Thuần / Chưa Chạm Mẫu (`IR_INACTIVE_SUSPECT`):** Khóa hoàn toàn suy luận polymer trên phổ phẳng (`peak < 0.012`), khuyến nghị kiểm tra lực ép ATR hoặc chuyển **SEM-EDS / XRF**.

### 2. Bốn Tab Thực chiến trên Ứng dụng Green App Windows 11 (`gui_app.py`, `lab_tools.py`)
1. **Tab 1 — Phân tích Đơn mẫu & Pháp y Quang học Toàn phổ (`500–3800 cm⁻¹`):**
   - Stage 1.5 Pháp y OPUS (giải mã CP932 `247/247`, bão hòa `A > 1.80`, CO₂ vẽ thẳng, lịch sử `HIS`, 6 cảnh báo bẫy quang học, khuyến nghị đầu đo).
   - Stage 2.5 Tiên đề Hóa–Lý không thư viện (thước đo Carbonyl `C=O`, định lượng đóng rắn keo SGA `100%`, cảnh báo nở sáp bề mặt `WAX+`, cảnh báo oxy hóa, vi cấu trúc Far-IR `C–Cl`/`CF₂`, đỉnh kim `O–H` khoáng Talc/Kaolin/Mica/Brucite, lão hóa nhiệt `CI`, kết tinh PP/PET, độ dày màng mỏng Fabry–Pérot, đạo hàm bậc 2 `d²A/dν²`).
   - Stage 3–4 Tách hỗn hợp đàn hồi dịch đỉnh (`±6 cm⁻¹`), sàng lọc mở Conformal, hậu kiểm BOM và danh pháp song ngữ Việt–Anh.
2. **Tab 2 — Tách Phổ Keo / Nền Chuẩn (`R = A − α·B(ν + δ)`):**
   - Tối ưu tự động hệ số trừ `α` và dịch đỉnh `±6 cm⁻¹` với hình phạt bất đối xứng `16×` lên hố âm để chống trừ quá tay, hỗ trợ thanh trượt chỉnh tay `α` trực tiếp và **tự động giải mã phổ dị vật phần dư `R`** (thử nghiệm tách `15%` Silicone bị chôn trong `85%` keo SGA: loại `99.9%` nền keo, khôi phục chính xác `Silicone PDMS 75% + Silica 25%`; tách sáp nổi khỏi bề mặt keo SGA `WAX+`: khôi phục đúng sáp Paraffin).
3. **Tab 3 — So sánh Công thức `A vs B` & Phân tầng Chiều sâu `Ge (~0.65 µm) vs Di (~2.0 µm)`:**
   - Kết hợp `45% Cosine + 40% Đạo hàm bậc 1 (chống lệch nền) + 15% Vân tay`, liệt kê các đỉnh lệch `+A`/`+B` kèm ý nghĩa hóa học tiếng Việt và **Kiểm toán Trôi lô (`BATCH_DRIFT_WARNING`)** chặn bẫy Cosine `0.96–0.99` (bắt lệch đóng rắn, nở sáp, lão hóa, kết tinh). Khi chọn 1 mẫu `Ge ATR` và 1 mẫu `Diamond ATR`, tự bật chế độ phân tầng lớp phủ mặt ngoài (`< 0.65 µm`) vs lõi nền (`~2.0 µm`).
4. **Tab 4 — Quét Thư mục Chuẩn Nội bộ Công ty (`100% Offline`):**
   - Trỏ trực tiếp tới thư mục chứa kho tệp `.0/.1/.2/.JDX` nội bộ trên ổ cứng Windows, tự tạo cache RAM (quét nóng `247` tệp chỉ mất **`632 ms`**), xếp hạng theo điểm lai và chuẩn hóa chéo đầu đo Harrick.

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
│   └── 007-v05-adversarial-failure-analysis-workbench.md# Vòng tranh luận #007 (Chống bẫy chủ động & Lab 4-Tab v0.5.0)
├── docs/
│   └── architecture-synthesis.md                        # Tổng hợp kiến trúc từ phiên nghiên cứu
├── src/spectra_axiom/
│   ├── opus_io.py                                       # Stage 1: OPUS/JCAMP-DX, 5 đầu đo Di/Ge/ZnSe/MCT/Tr, Harrick, SG denoise, diệt hơi nước
│   ├── forensics.py                                     # Stage 1.5 & Toàn phổ: Pháp y bẫy đo, bóng âm ATR, KK/Carbon Black, kim loại, vi cấu trúc
│   ├── lab_tools.py                                     # Bộ công cụ Lab v0.5: Tách keo A-αB, So sánh A vs B / Ge vs Di, Quét thư mục nội bộ
│   ├── nomenclature.py                                  # Tầng danh pháp song ngữ công nghiệp Việt–Anh & vai trò sản xuất loa
│   ├── rules_l1.py                                      # Stage 2: 14 luật nhóm chức Cấp 1 (mask-aware theo từng tinh thể)
│   ├── axioms.py                                        # Stage 2.5: Tiên đề hóa lý không thư viện, đóng rắn SGA, sáp, oxy hóa
│   ├── unmix.py                                         # Stage 3–4: NNLS 650–3760 cm⁻¹ dịch đỉnh ±6 cm⁻¹, khóa chống đoán bừa, Conformal & BOM
│   ├── gui_app.py                                       # Green App v0.5.0 offline 4 Tab (Phân tích, Tách keo, A vs B / Ge-Di, Quét thư mục)
│   └── cli.py                                           # CLI v0.5 (--modality, --micro-mode, --subtract, --compare, --search-dir, --gui)
├── tests/
│   └── test_stage1_and_l1.py                            # 16 kiểm thử đơn vị & stress-test chống bẫy toàn diện
└── pyproject.toml
```

## Chạy thử nhanh (100% Offline)

### 1. Chạy trên máy QC Windows 11 không có Python (Green App `.exe` — 1 Click)
Tải trực tiếp `spectra-axiom-win11-portable.exe` (và `SHA256SUMS.txt`) từ trang **[GitHub Releases](https://github.com/togcoder/spectra-axiom/releases)**, copy sang máy Windows 11 và **nhấn đúp để mở ứng dụng 4 Tab hoàn toàn nội bộ**:
- Không cần cài Python, không cần quyền Admin, không gửi dữ liệu ra internet.
- Hỗ trợ tạo & kiểm duyệt tập chuẩn QC cục bộ (`qc_basis.json`), tách phổ keo (`A − α·B`), so sánh công thức / phân tầng `Ge vs Di`, và quét thư mục chuẩn nội bộ ngay trên ổ cứng máy QC.

### 2. Chạy bằng Python trên máy phát triển
```bash
PYTHONPATH=src python3 -m spectra_axiom.cli --gui
PYTHONPATH=src python3 -m spectra_axiom.cli --demo
PYTHONPATH=src python3 -m spectra_axiom.cli sample.0 --modality ge_atr --micro-mode
PYTHONPATH=src python3 -m spectra_axiom.cli mixed_with_glue.0 --subtract pure_glue.0
PYTHONPATH=src python3 -m spectra_axiom.cli lot_new.0 --compare lot_std.0
PYTHONPATH=src python3 -m spectra_axiom.cli surface_ge.0 --modality ge_atr --compare bulk_di.0 --ref-modality diamond_atr
PYTHONPATH=src python3 -m spectra_axiom.cli unknown_glue.0 --search-dir /path/to/company_standards --top-k 8
PYTHONPATH=src pytest -q
```
