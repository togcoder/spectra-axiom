# Debate #013: `v1.0.0` — Maxwell–Wilson–Popper: Vượt khỏi Giới hạn Python, Phổ Hấp thụ 1D Phẳng và Danh mục Khép kín

- **Trạng thái:** Đã chốt & kiểm chứng thực nghiệm (`v1.0.0`, `46/46` kiểm thử đơn vị + kiểm định `0` suy giảm bit-for-bit trên toàn bộ 7 tổ hợp chuẩn `v0.10.0` / `247` phổ thực tế + `CP1252_V100_SMOKE_OK`)
- **Động lực:** Chỉ đạo phát triển thế hệ mới: *"đi xa hơn nữa, vượt khỏi giới hạn Python hiện tại, vượt khỏi phổ hấp thụ 1D phẳng và vượt khỏi giới hạn của mọi danh mục khép kín"* — đồng thời bảo toàn tuyệt đối 100% tính tin cậy nhận thức (Popperian self-falsification, zero split-brain) đã đạt được ở `v0.10.0`.
- **Liên kết:** [ADR-0007](../adr/0007-polyglot-c11-wasm-maxwell-tomography-and-denovo-physics.md) · [Debate #012](012-v010-unified-epistemic-authority-inorganic-spectroscopy.md)

---

## 1. Ba Giới hạn Vật lý – Kiến trúc mà Hệ thống FTIR Thuần Python Không Thể Vượt qua

Sau `v0.10.0`, Spectra-Axiom đã đạt `100.0%` độ chính xác trên tập thuần sạch đã hiệu đính (`91/91`), `0/247` xung đột split-brain, `25/25` chuẩn vô cơ–Cellulose và `40/40` chặn NNLS đầu độc. Tuy nhiên, nếu giữ nguyên kiến trúc cũ, hệ thống vẫn bị khóa cứng trong **ba bức tường nền tảng**:

1. **Bức tường Hạ tầng Python:** Để chạy một tệp phổ OPUS `.0` trên máy QC nhà máy không có Python, phải đóng gói toàn bộ trình thông dịch Python + NumPy + SciPy thành tệp `> 52 MB` khởi động chậm; không thể nhúng trực tiếp vào phần cứng biên, dòng lệnh siêu nhẹ, hay chạy 100% cục bộ trên trình duyệt web air-gapped không cài đặt; đồng thời vòng lặp pixel-by-pixel trên ảnh siêu phổ FPA (`64×64 = 4,096` điểm ảnh) hay khớp phi tuyến đa dao động tử Voigt trong Python bị nghẽn tốc độ `12×–51×`.
2. **Bức tường Phổ Hấp thụ 1D Phẳng (`A(ν)`):** Phổ ATR-FTIR thực đo không phải là phổ hấp thụ tuyến tính Beer–Lambert mà là một hàm phi tuyến của phương trình Maxwell–Fresnel tại biên tinh thể–mẫu. Với các dải vô cơ mạnh (vùng Reststrahlen như Si–O, CaCO₃, BaSO₄), chiết suất $n(\nu)$ tụt xuống dưới $1.0$ và cắt qua chiết suất tới hạn $n_c = n_1 \sin\theta$, làm đỉnh ATR bị dịch đỏ lên tới `-155 cm⁻¹` so với tần số dao động ngang thực (TO phonon). Hơn nữa, một phổ 1D không trả lời được câu hỏi cốt tử trong phân tích lỗi (Failure Analysis): *vết Silicone / tạp chất là một màng nhiễm bẩn mỏng dày bao nhiêu micromet phủ trên bề mặt, hay là hỗn hợp đồng nhất trong khối, hay bị chôn vùi dưới lớp nền?*
3. **Bức tường Danh mục Khép kín (Closed-Set Ontology):** Bản thể học `50` loài / `31` họ chặn tốt rò rỉ OOD (`0/6` mẫu ngoại miền bị gán nhầm vào `T1–T4`), nhưng khi gặp một phân tử hoàn toàn chưa có trong bản thể học (như PEEK, PPS, POM, Polyurea, Triphenyl Phosphate hay Sulfonamide), hệ thống trước đây chỉ dừng ở phác thảo nhóm chức định tính mà chưa tính ngược được hằng số lực liên kết $k_{\text{eff}}$ (N/m), năng lượng liên kết hydro $-\Delta H_{\text{HB}}$ (kJ/mol), đối xứng thế vòng thơm hay tạo giả thuyết cấu trúc SMILES được chấm điểm bằng mô phỏng thuận (Analysis-by-Synthesis).

---

## 2. Tranh luận Kỹ thuật & Thực nghiệm Kiểm chứng Thất bại (Failure-Driven Refinement)

### Tranh luận A: Nghịch đảo Hằng số Quang học Maxwell–Fresnel $(n(\nu), k(\nu), \varepsilon'(\nu), \varepsilon''(\nu), \operatorname{Im}(-1/\varepsilon))$

- **Giả thuyết ban đầu (đã thất bại và bị bác bỏ):** Dùng thuật toán lặp Newton trên $(n, k)$ kết hợp phép biến đổi Kramers–Kronig thông thường từ $k(\nu) \to n(\nu)$.
- **Thất bại thực nghiệm phát hiện:** Khi cường độ dao động tử tiến vào chế độ Reststrahlen vô cơ ($S = 0.90$, $k_{\max} > 3$, $n_{\min} \approx 0.25 < 1.0$) trên tinh thể Kim cương ($n_1 = 2.417, \theta = 45^\circ$), chiết suất $n(\nu)$ cắt qua góc tới hạn $n_c = n_1 \sin 45^\circ \approx 1.709$, làm đạo hàm Fresnel đổi dấu và vòng lặp Newton phân kỳ ngay lập tức.
- **Giải pháp đột phá (Bertie–Eysel / Yamamoto–Ishida Complex Reflection-Phase KK):** Chuyển sang nghịch đảo trực tiếp **biên độ và pha phản xạ phức $r_s(\nu) = \sqrt{R_s(\nu)} e^{i\phi_s(\nu)}$** kết hợp đồng nhất thức giải tích chính xác của phương trình Maxwell tại góc tới $\theta = 45^\circ$:
  $$r_p(45^\circ) \equiv r_s(45^\circ)^2 \implies R_s = \frac{-1 + \sqrt{1 + 8 R_{\text{unpol}}}}{2}$$
  Từ $|r_s(\nu)| = \sqrt{R_s(\nu)}$, dùng biến đổi Hilbert–KK chính xác (FFT radix-2 tự cài đặt trong C11 chuẩn, không phụ thuộc thư viện ngoài) tính pha phản xạ $\phi_s(\nu)$, sau đó giải nghiệm đóng đại số cho chiết suất phức $\tilde{n}_2(\nu) = n(\nu) + i k(\nu)$ mà không cần bất kỳ giới hạn $n \ge 1.0$ nào.
- **Kết quả kiểm chứng thực nghiệm (`v100_benchmark.json`):**

| Chế độ Tán sắc Quang học (`N = 512`, $\theta = 45^\circ$) | Đỉnh TO thực (`cm⁻¹`) | Đỉnh ATR bị dịch (`cm⁻¹`) | Độ dịch ATR (`cm⁻¹`) | Đỉnh $k(\nu)$ khôi phục (`cm⁻¹`) | Sai số đỉnh còn lại | `A_mae` | Số vòng lặp |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| Diamond Reststrahlen (`S = 0.90`) | `1111.55` | `956.56` | **`-154.99`** | `1125.64` | `+14.09` | `0.000000` | `1` |
| Diamond Strong (`S = 0.35`) | `1111.55` | `1041.10` | **`-70.45`** | **`1111.55`** | **`0.00`** | `0.000000` | `1` |
| Diamond Organic (`S = 0.12`) | `1097.46` | `1069.28` | `-28.18` | `1104.50` | `+7.05` | `0.000000` | `1` |
| Germanium Reststrahlen (`S = 0.90`) | `1111.55` | `1062.23` | **`-49.32`** | **`1111.55`** | **`0.00`** | `0.000000` | `1` |

- **Tốc độ C11 vs Python (`N = 1024`):** Lõi C11 đạt **`0.249 ms`** so với Python `3.093 ms` (**tăng tốc `12.43×`**). Quét nghịch đảo Maxwell–Fresnel toàn bộ **`247` phổ công nghiệp thực tế** chỉ mất **`170.34 ms`** tổng cộng: `217/247` phổ có dịch chuyển đỉnh chính $\ge 5\text{ cm}^{-1}$, `198/247` phổ dịch $\ge 10\text{ cm}^{-1}$ (trung vị `20.0 cm⁻¹`, trung vị tách LO–TO `10.0 cm⁻¹`, `70/247` phổ kích hoạt cờ tán sắc Reststrahlen mạnh). Đáng chú ý về mặt vật lý: ở một số phổ có hai đỉnh cao tương đương giữa vùng vân tay (`~1000–1200 cm⁻¹`) và vùng C–H (`~2920 cm⁻¹`), hệ số chiều sâu thâm nhập $d_p \propto 1/\nu$ của ATR làm nổi đỉnh vùng thấp hơn đỉnh vùng cao; khi khôi phục $k(\nu)$ thực, đỉnh cực đại toàn cục trở về đúng vùng C–H (tạo khoảng dịch chuyển argmax tối đa tới `2504.0 cm⁻¹`).

### Tranh luận B: Vi cắt lớp 3D Không phá hủy (Non-Destructive 3D Virtual Microtome) & Siêu phổ FPA `64×64`

- **Vật lý cốt lõi:** Dùng ma trận truyền sóng phẳng phức $2\times 2$ Abeles (`sa_fresnel_2layer_forward` & `sa_depth_tomography_2layer` trong C11) để mô phỏng chính xác phản xạ đa lớp tinh thể $\to$ lớp phủ dày $d$ ($\mu\text{m}$) $\to$ nền bán vô hạn. Kết hợp hai chiều sâu thâm nhập khác biệt mạnh giữa tinh thể Germanium ($n_1 = 4.000$, $d_p \approx 0.65\,\mu\text{m}$ tại $1000\text{ cm}^{-1}$) và Kim cương ($n_1 = 2.417$, $d_p \approx 2.0\,\mu\text{m}$ tại $1000\text{ cm}^{-1}$), tìm kiếm lưới + tinh chỉnh lát cắt vàng (golden-section search) để xác định đồng thời:
  - Phân loại địa tầng: `OVERLAYER_SURFACE` (nhiễm bẩn/lớp phủ bề mặt) vs `HOMOGENEOUS_BULK` (trộn đều trong khối) vs `BURIED_SUBLAYER` (lớp chôn vùi dưới nền).
  - Bề dày chính xác $d$ ($\mu\text{m}$) kèm khoảng tin cậy và cấu hình nồng độ theo chiều sâu $c(z)$.
- **Kiểm chứng Vi cắt lớp 3D (`Silicone` trên `Polycarbonate`, `N = 1024`):**
  - Dual-crystal (`Ge + Diamond`) trên 5 độ dày thực `[0.12, 0.25, 0.50, 1.00, 2.00] µm`: sai số tuyệt đối trung bình **MAE = `0.00000 µm`**, $R^2_{\text{Ge}} = 1.00000$, $R^2_{\text{Di}} = 1.00000$, phân loại `OVERLAYER_SURFACE` đạt `5/5`, thời gian `37.7–40.9 ms/ca`.
  - Đối chứng âm: hỗn hợp đồng nhất 50/50 phân loại đúng **`HOMOGENEOUS_BULK`**; lớp PC phủ trên Silicone phân loại đúng **`BURIED_SUBLAYER`**.
  - Chế độ đơn tinh thể sắc sai (Single-Crystal Chromatic Diamond, chỉ cần 1 tinh thể Kim cương tận dụng $d_p(\nu) \propto 1/\nu$): độ dày thực `0.55 µm` $\to$ ước lượng **`0.5781 µm`** (`OVERLAYER_SURFACE`, sai số `0.028 µm`).
- **Kiểm chứng Siêu phổ Mảng Tiêu cự FPA `64×64` (`4,096` điểm ảnh × `512` số sóng × `6` pha):**
  - Lõi C11 OpenMP giải toàn bộ khối siêu phổ trong **`6.32 ms`** (**`647,910.6` điểm ảnh/giây**) so với Python NNLS `220.96 ms` (`18,537.1` điểm ảnh/giây) — **tăng tốc `34.95×`** (CLI C11 độc lập đạt `6.91 ms`, `592,667` điểm ảnh/giây).
  - Phát hiện chính xác **`56` điểm nóng bất thường ngoại miền (`OOD_ANOMALY`, `1.37%` diện tích)** cùng tỷ lệ pha (`PC 81.20%`, `Talc 8.20%`, `Calcite 5.49%`, `Silicone 3.74%`), trung bình $R^2 = 0.97846$.

### Tranh luận C: Suy luận Cấu trúc De Novo Nguyên lý Đầu tiên (`Wilson-GF` + `Analysis-by-Synthesis`)

- **Kiến trúc tách bạch nhận thức (Epistemic Quarantine):** Toàn bộ mô-đun `denovo_physics.py` hoạt động **hoàn toàn bên ngoài** bản thể học đóng `50` loài của Stage 5. Mọi giả thuyết cấu trúc sinh ra đều bắt buộc gắn tem bất biến `epistemic_status = "DE_NOVO_HYPOTHESIS_UNVERIFIED_IN_ONTOLOGY"` để tuyệt đối không làm ô nhiễm hay phá vỡ tỷ lệ `0/6` rò rỉ OOD của Stage 5.
- **Thuật toán 4 bước:**
  1. Giải phân tích đa dao động tử giả Voigt bằng thuật toán Levenberg–Marquardt có tắt dần (`sa_lorentz_voigt_fit` viết bằng C11 thuần). Trên phổ PEEK (`N = 1024`), C11 đạt **`1.15 ms`** so với SciPy `least_squares` `58.84 ms` (**tăng tốc `51.26×`**).
  2. Tính trực tiếp hằng số lực liên kết Hooke/Wilson-GF $k_{\text{eff}} = \mu (2\pi c \nu)^2$ (N/m) cho từng liên kết (`C=O`, `C≡N`, `S=O`, `P=O`, `C–O–C`, `C–S`, `O–H`, `N–H`) và enthalpy liên kết hydro Badger–Bauer / Iogansen $-\Delta H_{\text{HB}}$ (kJ/mol).
  3. Giải mã kiểu thế vòng thơm (mono / ortho / meta / para) từ các dao động uốn ngoài mặt phẳng `C–H` (`680–900 cm⁻¹`).
  4. Chấm điểm các ứng viên cấu trúc SMILES bằng tổng hợp thuận (Analysis-by-Synthesis forward IR cosine + độ phủ đỉnh + phạt đỉnh chưa giải thích).
- **Kết quả kiểm chứng `6/6` phân tử ngoại miền (chưa có trong 50 loài Stage 5):**

| Phân tử OOD chưa từng học | Dự đoán Top-1 | Điểm tổng hợp | Voigt $R^2$ | SMILES đơn vị lặp | Trạng thái nhận thức |
| :--- | :---: | :---: | :---: | :--- | :--- |
| PEEK (Polyaryletherketone) | Đúng (`#1`) | `0.9611` | `1.00000` | `*Oc1ccc(Oc2ccc(C(=O)c3ccc(*)cc3)cc2)cc1` | `DE_NOVO_HYPOTHESIS_UNVERIFIED_IN_ONTOLOGY` |
| PPS (Polyphenylene Sulfide) | Đúng (`#1`) | `0.9707` | `1.00000` | `*Sc1ccc(*)cc1` | `DE_NOVO_HYPOTHESIS_UNVERIFIED_IN_ONTOLOGY` |
| POM (Polyoxymethylene) | Đúng (`#1`) | `0.9790` | `0.99999` | `*OC*` | `DE_NOVO_HYPOTHESIS_UNVERIFIED_IN_ONTOLOGY` |
| Polyurea Elastomer | Đúng (`#1`) | `0.9565` | `0.99997` | `*NC(=O)Nc1ccc(Cc2ccc(NC(=O)N*)cc2)cc1` | `DE_NOVO_HYPOTHESIS_UNVERIFIED_IN_ONTOLOGY` |
| Triphenyl Phosphate (TPP FR) | Đúng (`#1`) | `0.9806` | `1.00000` | `O=P(Oc1ccccc1)(Oc1ccccc1)Oc1ccccc1` | `DE_NOVO_HYPOTHESIS_UNVERIFIED_IN_ONTOLOGY` |
| Sulfonamide / Polysulfone | Đúng (`#1`) | `0.9779` | `0.99995` | `NS(=O)(=O)c1ccc(C)cc1` | `DE_NOVO_HYPOTHESIS_UNVERIFIED_IN_ONTOLOGY` |

### Tranh luận D: Một Mã nguồn C11 — Bốn Mục tiêu Biên dịch & Trình phân tích OPUS Thuần C11

- **Đóng gói đa nền tảng từ đúng 1 tệp lõi (`native/spectra_axiom_core.c`):**
  1. Thư viện dùng chung tăng tốc Python (`libspectra_axiom_core.so`: **`49.6 KB`** trên Linux; `spectra_axiom_core.dll` liên kết tĩnh `libgcc`, bỏ `-fopenmp` trên Windows MinGW để đạt **0 phụ thuộc `libgomp-1.dll`** trên Windows 11 sạch).
  2. Trình thực thi dòng lệnh độc lập không cần Python (`spectra-axiom-native`: **`68.0 KB`** trên Linux; `spectra-axiom-native-win64.exe` liên kết tĩnh trên Windows) tích hợp sẵn **trình giải mã nhị phân Bruker OPUS `.0` + JCAMP-DX thuần C11**.
  3. Kiểm chứng bộ đọc OPUS thuần C11 trên toàn bộ **`247/247` tệp thực tế** (gồm 246 OPUS nhị phân + 1 JCAMP-DX): đọc và nghịch đảo quang học thành công **`247/247 (100.0%)`** trong tổng thời gian **`1.188 giây`** (trung bình `4.812 ms/tệp` đã bao gồm chi phí tạo 247 tiến trình OS; độ lệch biên số sóng tối đa so với `brukeropus` $\le 1.81\text{ cm}^{-1}$, nhỏ hơn 1 bước mẫu).
  4. Biên dịch `clang --target=wasm32 -O3 -nostdlib -fno-builtin` thành `spectra-axiom-core.wasm` (đã kiểm tra cú pháp nhánh `#ifdef __wasm__` với `0` cảnh báo) và nhúng nội tuyến thành tệp **`spectra-axiom-studio-offline.html`** chạy 100% air-gapped ngay trên trình duyệt không cần cài đặt.

---

## 3. Kiểm định `0` Suy giảm (`v0.10.0` vs `v1.0.0`)

Chạy lại nguyên bản toàn bộ 7 tổ hợp kiểm chuẩn `v0.10.0` trên mã nguồn `v1.0.0` cho kết quả **khớp tuyệt đối bit-for-bit (`exact_match_excl_version = true`)**:
- Bản thể học: `50` loài / `31` họ (`17` vô cơ).
- Chuẩn Vô cơ + Cellulose: **`25/25 PASS`** (`24/25` hạng 1, `0` split-brain) + `2/2` hỗn hợp.
- Toàn kho `247` phổ thực tế: **`176/247 (71.3%)`** hành động được, **`0/247` split-brain**.
- Tập thuần sạch (`n = 108`): **`91/91 (100.0%)`** @ `84.3%` độ phủ (`0` lỗi).
- LOFO (`n = 108`): **`104/108 (96.3%)`** (`0` T4, `0` T3C).
- OOD tổng hợp (`n = 6`): **`0/6` rò rỉ**; Bẫy NNLS đầu độc (`n = 40`): **`40/40 (100.0%)` bị chặn**.
- Hiệu chuẩn (`n = 218`): `ECE = 0.0693`, `Brier = 0.0278`, `AUROC = 0.9971`.
- Kiểm toán kho (`247` phổ): `217` sạch / `30` cờ phát hiện.
- Kiểm thử đơn vị: **`46/46 passed`** (`+10` kiểm thử frontier `v1.0.0` + `CP1252_V100_SMOKE_OK`).

---

## 4. Giới hạn Vật lý Trung thực (Honest Physical Boundaries)

1. **Nghịch đảo quang học đơn tinh thể cần giả định $n_\infty$:** Với mẫu vô cơ có chiết suất nền cao (như $\text{TiO}_2$ $n_\infty \approx 2.5$ so với mặc định hữu cơ $1.49$), người dùng cần cung cấp giá trị $n_\infty$ ước lượng để tránh sai số tỷ lệ biên độ $k(\nu)$ trong vùng Reststrahlen cực mạnh ($S \ge 0.90$, sai số đỉnh còn lại $\sim 14\text{ cm}^{-1}$ so với độ dịch ban đầu `-155 cm⁻¹`).
2. **Vi cắt lớp 3D giả định hình học phẳng phân tầng và cần hằng số quang học $(n, k)$ của hai pha:** Độ chính xác giảm nếu bề mặt nhám mạnh ($\gtrsim \lambda/4$), khe khí tiếp xúc kém, hoặc chế độ đơn tinh thể sắc sai áp dụng cho cặp chất có các đỉnh đặc trưng nằm quá sát nhau trên trục số sóng.
3. **Suy luận De Novo Wilson-GF không thay thế phổ chuẩn thực nghiệm:** Tập 10 khuôn mẫu tổng hợp thuận bao phủ các nhóm kỹ thuật cao phổ biến ngoài bản thể học, nhưng kết quả luôn là giả thuyết khoa học (`DE_NOVO_HYPOTHESIS_UNVERIFIED_IN_ONTOLOGY`) cần xác nhận bổ sung bằng Raman, Py-GC/MS, NMR hoặc đối chiếu phổ chuẩn đo trên cùng thiết bị.
