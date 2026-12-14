# Báo cáo Nghiên cứu & Đột phá Khoa học: Nâng cấp Spectra Axiom đến Giới hạn Vật lý của Phổ FTIR

**Đối tượng nghiên cứu:** Kho mã nguồn **Spectra Axiom** (`spectra-axiom`, phiên bản tương thích `ENGINE_VERSION="1.0.0"`, `SCHEMA_VERSION="spectra-axiom.v1"`, điểm kiểm định gốc `4062f5f2dccff0992f3f80d7e2683a5014ec291a`).  
**Dữ liệu đối chứng thực nghiệm:**
1. **Phản biện học thuật & 7 phản chứng định lượng:** `uploads/Phan-bien-Spectra-Axiom.md` (11 hạng mục I1–III2) và `uploads/Doi-chung.json`.
2. **Tập dữ liệu công khai FTIR-Plastics v1 (Villegas Camacho et al., 2024):** 6.000 bản ghi (3.000 phổ độ phân giải `4 cm⁻¹` `C4` + 3.000 phổ `8 cm⁻¹` `C8`; chính xác **5.039 phổ XY duy nhất**), DOI `10.5281/zenodo.10736650`, bài báo dữ liệu DOI `10.1016/j.dib.2024.110612`, đối chứng nền `uploads/FTIR-Plastics-6000.csv`.
3. **Tập dữ liệu thực nghiệm công nghiệp thực tế (`uploads/FF DATA.7z`):** 247 phổ Bruker OPUS / JCAMP-DX thực đo trên 5 nhóm vật liệu (`FF-A.Resin` [60], `FF-B.Elastomer` [24], `FF-D.Inorganic` [10], `FF-F.Adhesive` [73], `FF-H.Foreign` [80]).

---

## 1. Tóm tắt Điều hành (Executive Summary)

Nghiên cứu này giải quyết trọn vẹn **11/11 vấn đề phản biện (I1–III2)** và **7/7 phản chứng trong `Doi-chung.json`**, đồng thời xử lý các giới hạn vật lý–thống kê mới phát hiện trực tiếp trên dữ liệu thật (`FF DATA` và `FTIR-Plastics`), giữ nguyên hoàn toàn giao diện tương thích ngược (`ENGINE_VERSION == "1.0.0"`, `SCHEMA_VERSION == "spectra-axiom.v1"`, `9` công cụ MCP, bản thể học đúng `50` nguyên tử chuẩn thuộc `31` họ).

| Trục đột phá | Kết quả v1.0.0 (Trước) | Kết quả sau nâng cấp (Sau) | Bằng chứng định lượng |
| :--- | :--- | :--- | :--- |
| **7 phản chứng `Doi-chung.json`** | 0/7 vượt qua | **7/7 khắc phục triệt để** | `data/critique_doichung_before_after.csv` |
| **FTIR-Plastics (6.000 bản ghi)** | 72,52% T3–T4; 67,48% đúng họ toàn tập | **81,18% T3–T4 (+8,67 đpt)**; **75,65% đúng họ toàn tập (+8,17 đpt)**; **99,08%** đúng họ có điều kiện (loại 300 nhãn lỗi PS→PP) | `data/ftir_plastics_before_after_summary.csv` |
| **FTIR-Plastics (5.039 phổ XY duy nhất)** | 77,02% T3–T4; 73,11% đúng họ toàn tập | **83,71% T3–T4 (+6,69 đpt)**; **79,46% đúng họ toàn tập (+6,35 đpt)**; **99,40%** đúng họ có điều kiện | `data/ftir_plastics_before_after_summary.csv` |
| **Phân tách vi cấu trúc HDPE vs LDPE** | Gộp chung `polyethylene_wax`, không tách dưới-lớp | **98,74%** độ chính xác trên tập gọi nhãn ở `4 cm⁻¹` (độ phủ **95,40%**, F1 = **0,9876**, ROC-AUC rãnh `725 cm⁻¹` = **0,9999**); **95,98%** ở `8 cm⁻¹` (phủ **87,00%**) | `data/hdpe_ldpe_microstructure_eval.csv` |
| **FF DATA công nghiệp (`n = 247`)** | 71,26% T3–T4 (176/247), 1 `T0`, rel TB `0,6704` | **73,28% T3–T4 (181/247, +5 phổ)**, **0 `T0`**, `FF-B.Elastomer` **+12,5 đpt** (`62,5%→75,0%`), `30/84` `T4` gắn nhãn minh bạch `IR_EQUIVALENCE_CLASS` | `data/ff247_category_summary.csv` |
| **Quang học Maxwell–Fresnel & C11/NumPy** | Ngụy biện Abelès 45° (`recon_mae ~10⁻¹⁶` mọi $n_\infty$); lệch lưới KK C11 vs NumPy | Khớp C11/NumPy **< 4,05 × 10⁻¹³**; neo đuôi giảm chấn giảm `n_MAE` **33–40%** ($S \le 0,35$); đa tinh thể khôi phục $n_\infty$ sai số **0,0026–0,0169** ($S \le 0,35$) | `data/optical_inversion_benchmark.csv`, `data/optical_ninf_degeneracy_sweep.csv` |
| **MCR-ALS Miền khả thi chính xác (AFS)** | Tiêu chí SV báo sai `LOW` dù độ bất định xoay tới 45–76% | 3/3 kịch bản nội miền & chồng phổ bị bắt đúng `HIGH_ROTATIONAL_AMBIGUITY` (AFS rộng **45,0%–76,4%** vs **2,2%–2,3%** khi đủ đỉnh sạch) | `data/mcr_als_afs_benchmark.csv` |
| **So sánh & Trừ phổ thống nhất (≥ 400 cm⁻¹)** | Cắt `< 650 cm⁻¹`; mâu thuẫn So sánh `100%` vs Trừ `T4 PDMS` | Thống nhất lưới **≥ 400 cm⁻¹**; GLRT LOD **0,44–0,57%**; đồng nhất tại `0%` và mọi mức **≥ 4%** (`II2` đồng nhất `BATCH_DRIFT_WARNING` + phát hiện PDMS) | `data/compare_subtract_glrt_lod_benchmark.csv` |
| **De Novo Đồ thị Ràng buộc & OOT** | Khớp đóng 10 mẫu cứng, không từ chối ngoài mẫu | **8/8 (100%)** tách đúng trong/ngoài thư viện mẫu ngoại lai, dựng đồ thị 5–7 nhóm chức độc lập mẫu | `data/denovo_holdout_benchmark.csv` |
| **Hiệu chuẩn OOF chống rò rỉ theo nhóm** | Đánh giá dễ rò rỉ giữa bản sao cùng mẫu/họ | `Sample GroupKFold` (`ECE=0,0324`, `AUROC=1,000`) vs `Family GroupKFold` nghiêm ngặt (`ECE=0,0847`, `AUROC=0,8333`) | `data/calibration_grouped_cv_benchmark.csv` |

---

## 2. Đối chứng Trực tiếp 7 Phản chứng `Doi-chung.json` (I1–III2)

Mọi phản chứng trong `uploads/Doi-chung.json` đã được tái lập nguyên bản và kiểm chứng lại trên cùng đầu vào sau nâng cấp:

| Mã phản chứng | Hành vi v1.0.0 (Trước) | Hành vi sau nâng cấp (Sau) | Đạt |
| :--- | :--- | :--- | :---: |
| `I1_JCAMP_NonUniform` | Diễn giải sai `XYPOINTS` không đều theo bước tuyến tính: đỉnh dịch `+305,6 cm⁻¹` (`1399,08 cm⁻¹`), chẩn đoán sai `T2 Carboxylate` (`rel=0,02`). | Bộ đọc JCAMP-DX bảo toàn đầy đủ tọa độ `(x, y)` không đều: đỉnh chính xác `1093,44 cm⁻¹`, định danh `T4_EXACT_SPECIES polyester_aromatic` (`rel=0,977`, gắn nhãn `IR_EQUIVALENCE_CLASS`). | Đạt |
| `I2_Filename_ATR_Image` | Chuỗi con `"ge"` trong `ATR_Image_01.jdx` kích hoạt nhầm `ge_atr`, làm hàm so sánh hai tệp giống hệt nhau kích hoạt giả `DUAL_CRYSTAL_DEPTH_PROFILE`. | Kiểm tra ranh giới từ (`\bge\b`) + trường `modality_provenance` & `modality_verified`: cả hai nhận `diamond_atr (filename_heuristic)`, so sánh trả `IDENTICAL_MATCH` (`dual_crystal=False`). | Đạt |
| `II1_FarIR_400_650_Cutoff` | Cả so sánh và trừ phổ đều cắt lưới ở `650 cm⁻¹`, bỏ sót hoàn toàn 2 đỉnh `602 cm⁻¹` (C–Cl) và `564 cm⁻¹` (oxit/biến dạng), báo `IDENTICAL_MATCH` (`1,0`). | Mở lưới xuống **400 cm⁻¹** thống nhất: so sánh báo `SIMILAR_FAMILY_DIFFERENT_FORMULA` (`hybrid=0,8082`, `excess_A=2`); trừ phổ phát hiện cả 2 đỉnh `564,0 cm⁻¹` (`A=0,6201`) và `602,0 cm⁻¹` (`A=0,5402`). | Đạt |
| `II2_Compare_Subtract_Contradiction` | Tạp chất 4% PDMS trong PC: So sánh báo `IDENTICAL_MATCH` (`100%`, `excess_A=[]`) trong khi Trừ phổ phát hiện `T4 PDMS` (`rel=0,98`) — mâu thuẫn trực diện. | Thống nhất động cơ GLRT hiệu chuẩn theo nhiễu (ngưỡng sàn `2,0–2,5%` + `Z ≥ 12`): So sánh báo `BATCH_DRIFT_WARNING` (`GLRT_Z=210,0`, `excess_A=3`, `LOD=0,07%`, `consistent=True`), đồng nhất với Trừ phổ (`silicone_pdms`, `Z=2821,2`). | Đạt |
| `II3_MCR_ALS_AFS_Ambiguity` | Với 5 điểm nội miền `x ∈ [0,4; 0,8]`, tiêu chí SV cũ báo `risk=LOW` dù phổ thành phần bị trộn `67% PDMS + 33% PC` và nồng độ sai `15%`. | Tính toán trực tiếp biên Miền khả thi AFS (Lawton–Sylvestre / MCR-BANDS): báo đúng `HIGH_ROTATIONAL_AMBIGUITY` (`afs_ang=24,3°`, `afs_cwidth=45,0%`); khi đủ đỉnh sạch `x ∈ [0; 1]` giảm xuống `LOW` (`afs_cwidth=2,3%`). | Đạt |
| `III1_Optical_Inversion_n_inf_Tautology` | Với $n_\infty \in \{1,35; 1,466; 1,50\}$, `recon_mae` đều bằng `~1,8 × 10⁻¹⁶` (tính đồng nhất toán học Abelès 45°) trong khi $k_{\max}$ nhảy từ `2,27` xuống `1,76` (thực `2,003`). | Gắn trạng thái `UNDERDETERMINED_SINGLE_ANGLE` + bao bất định $k_{\max} \in [1,465; 2,242]$ + chẩn đoán độc lập `kk_consistency_rmse` và `lorentz_fit_mae`; bổ sung bộ giải **đa tinh thể** (`Diamond + Ge`) khôi phục $n_\infty = 1,4829$ (thực `1,466`) và $k_{\max} = 2,0044$. | Đạt |
| `III2_DeNovo_Template_Retrieval` | Khớp 10 mẫu cứng mà không có đồ thị ràng buộc độc lập mẫu hay cơ chế từ chối phân tử ngoài thư viện. | Triển khai `DeNovoConstraintGraph` (suy luận 5–8 nhóm chức, nguyên tố ước lượng, liên kết cộng hưởng) + cờ phát hiện `out_of_template_detected` (`LOW_OUT_OF_TEMPLATE`). | Đạt |

---

## 3. Mục tiêu 1 — Đặc trưng hóa Mẫu đến Giới hạn Vật lý

### 3.1. Đối chứng trên 247 phổ Công nghiệp Thực (`FF DATA`) và 6.000 phổ `FTIR-Plastics`

![Hình 1: Đối chứng thực nghiệm trước và sau nâng cấp trên tập công nghiệp FF DATA (n = 247), tập công khai FTIR-Plastics (n = 6.000), và phân tách vi cấu trúc HDPE vs LDPE ở độ phân giải 4 cm⁻¹.](assets/fig1_real_corpus_before_after.png)

#### A. Tập công nghiệp thực `FF DATA` (`n = 247` phổ Bruker OPUS / JCAMP-DX)

| Nhóm vật liệu | n | Trước T3–T4 | Sau T3–T4 | Δ T3–T4 | T4 Sau (Duy nhất / Lớp tương đương IR) | T3C / T3 Sau | T2 / T1 / T0 Sau | Rel TB Trước → Sau |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `FF-A.Resin` | 60 | 50 (83,33%) | **51 (85,00%)** | +1 | 31 (22 / 9) | 6 / 14 | 5 / 4 / 0 | 0,7921 → **0,7937** |
| `FF-B.Elastomer` | 24 | 15 (62,50%) | **18 (75,00%)** | **+3** | 8 (4 / 4) | 0 / 10 | 6 / 0 / 0 | 0,5825 → **0,6640** |
| `FF-D.Inorganic` | 10 | 9 (90,00%) | **9 (90,00%)** | 0 | 6 (2 / 4) | 0 / 3 | 1 / 0 / 0 | 0,8446 → 0,8446 |
| `FF-F.Adhesive` | 73 | 59 (80,82%) | **60 (82,19%)** | +1 | 21 (13 / 8) | 6 / 33 | 12 / 1 / 0 | 0,7316 → **0,7445** |
| `FF-H.Foreign` | 80 | 43 (53,75%) | **43 (53,75%)** | 0 | 18 (13 / 5) | 6 / 19 | 25 / 12 / 0 | 0,5279 → **0,5301** |
| **Tổng (`ALL_247`)** | **247** | **176 (71,26%)** | **181 (73,28%)** | **+5** | **84 (54 / 30)** | **18 / 79** | **49 / 17 / 0** | **0,6704 → 0,6832** |

Các cải tiến thực chất đáng chú ý trên `FF DATA`:
- **Sửa lỗi nhận diện tên tệp trên dữ liệu thật:** `H3-09_Atrix Hand Cream` (v1.0.0 từng gán sai `ge_atr` do chuỗi con `"tr"`/`"ix"` hoặc heuristic tên tệp lỏng) nay nhận đúng `micro_mct (range_fallback)`.
- **Loại bỏ chẩn đoán sai oxit vùng cắt MCT-650:** Trên `FF-D.Inorganic`, `D011_Titanium_Dioxide(TiO2 Whitener)` đo dưới giới hạn MCT-650 từng bị gán sai `T4 alumina_oxide` nay được hạ bậc trung thực về `T3` do vùng chẩn đoán Ti–O/Al–O (`< 650 cm⁻¹`) nằm ngoài dải đo.
- **Minh bạch lớp tương đương quang phổ IR:** Đúng **30/84** kết luận `T4` (chẳng hạn nhóm PE/Wax, PET/PBT, PA6/PA66, chuỗi siloxane) nay được gắn rõ `verdict_specificity = IR_EQUIVALENCE_CLASS` kèm định danh `equivalence_class_id`, phân tách rõ với **54/84** loài duy nhất IR (`IR_UNIQUE_SPECIES`).
- **Tình huống biên trung thực cần lưu ý (Real-data Caveat):** Mẫu `H4-11_Squalene Reagent (Squalene).JDX.0` (polyisoprenoid $\text{C}_{30}\text{H}_{50}$ phân nhánh methyl) chuyển từ `T3` sang `T4 polypropylene_pp` (`support = 0,8472`) do chia sẻ bộ đỉnh C–H phân nhánh `2964/2922/1446/1380 cm⁻¹` và đỉnh `990 cm⁻¹`. Để loại trừ polyisoprenoid không no khỏi PP trong các phiên bản tiếp theo, cần bổ sung kiểm tra loại trừ đỉnh `C=C` yếu tại `1668 cm⁻¹` và `=C–H` tại `835 cm⁻¹` hoặc kết hợp phổ Raman.

#### B. Tập công khai `FTIR-Plastics` (`6.000` bản ghi / `5.039` phổ XY duy nhất)

Quy tắc đánh giá họ đúng tái lập chính xác `0/6.000` sai lệch so với cột `co_ho_tuong_ung_nhan_goc` trong `uploads/FTIR-Plastics-6000.csv`. Kiểm tra trực tiếp phổ thô xác nhận **300 bản ghi** (`150` trong `C4`, `150` trong `C8`; tương ứng **199 phổ XY duy nhất**) gán nhãn `PS` trong kho gốc Zenodo v1 hoàn toàn vắng mặt đỉnh vòng phenyl của PS (`698 cm⁻¹` và `1493 cm⁻¹`) nhưng mang rõ đỉnh đặc trưng của polypropylene (`1376 cm⁻¹`, `972 cm⁻¹`).

| Phạm vi đánh giá | n phổ | Trước T3–T4 (%) | Sau T3–T4 (%) | Δ T3–T4 (đpt) | Trước đúng họ toàn tập (%) | Sau đúng họ toàn tập (%) | Δ đúng họ (đpt) | Đúng họ có ĐK sạch* Sau (%) | T4 Sau (Lớp tương đương IR) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **`ALL_6000_ROWS`** | 6.000 | 72,52 | **81,18** | **+8,67** | 67,48 | **75,65** | **+8,17** | **99,08** | 3.596 (2.341) |
| **`UNIQUE_5039_XY`** | 5.039 | 77,02 | **83,71** | **+6,69** | 73,11 | **79,46** | **+6,35** | **99,40** | 3.129 (2.131) |
| `C4_3000_ROWS` (4 cm⁻¹) | 3.000 | 72,47 | **79,27** | +6,80 | 67,27 | **74,27** | +7,00 | **99,73** | 1.685 (1.089) |
| `C8_3000_ROWS` (8 cm⁻¹) | 3.000 | 72,57 | **83,10** | +10,53 | 67,70 | **77,03** | +9,33 | **98,47** | 1.911 (1.252) |
| `ALL_PET` | 1.000 | 95,70 | **96,50** | +0,80 | 95,70 | **96,50** | +0,80 | **100,00** | 712 (712) |
| `ALL_HDPE` | 1.000 | 84,00 | **85,80** | +1,80 | 84,00 | **85,80** | +1,80 | **100,00** | 629 (629) |
| `ALL_LDPE` | 1.000 | 100,00 | **100,00** | 0,00 | 100,00 | **100,00** | 0,00 | **100,00** | 1.000 (1.000) |
| `ALL_PP` | 1.000 | 88,80 | **90,50** | +1,70 | 88,80 | **90,50** | +1,70 | **100,00** | 652 (0) |
| `ALL_PS` *(gồm 300 nhãn lỗi)* | 1.000 | 40,70 | **73,00** | **+32,30** | 11,70 | **44,00** | **+32,30** | **100,00** | 600 (0) |
| `ALL_PVC` | 1.000 | 25,90 | **41,30** | **+15,40** | 24,70 | **37,10** | **+12,40** | **89,83** | 3 (0) |

*\*Chú thích:* Trên `C8_PS`, tỷ lệ phục hồi PS đúng họ tăng gấp **16,3 lần** (từ `2,60%` lên `42,40%`). Trên `ALL_PVC`, toàn bộ `42` trường hợp lệch sang `styrenic` đều bắt nguồn từ mẫu PVC hóa dẻo chứa phthalate thơm (gây xuất hiện vòng thơm mạnh quanh `700/740/1600 cm⁻¹` át đỉnh C–Cl yếu ở `615–690 cm⁻¹`); `C4_PVC` cải thiện mạnh độ chính xác có điều kiện từ `76,47%` lên **94,87%**.

#### C. Đột phá Phân tách Vi cấu trúc HDPE vs LDPE theo Độ phân giải (`730/720 cm⁻¹` & rãnh `725 cm⁻¹`)

Bằng cách đo trực tiếp trên lưới số sóng thô chưa nội suy (`raw_wavenumbers`), kết hợp trừ nền tuyến tính cục bộ trong cửa sổ `700–752 cm⁻¹`, tỷ lệ cặp đỉnh kết tinh trực thoi $I_{730}/I_{720}$ và độ sâu rãnh tách tại `725 cm⁻¹`, Spectra Axiom giải quyết giới hạn kinh điển giữa HDPE và LDPE mà vẫn trung thực giữ nhãn lớp tương đương IR `EC_ALIPHATIC_CH2_CHAIN` (khuyến nghị xác nhận nhiệt lượng kế DSC):

| Tập con PE | n (HDPE / LDPE) | ROC-AUC $I_{730}/I_{720}$ | ROC-AUC rãnh `725 cm⁻¹` | Độ phủ gọi nhãn (%) | Không chắc chắn (`AMBIGUOUS`) | TP / TN / FP / FN | Chính xác trên tập gọi nhãn (%) | F1 HDPE |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **`C4_PE_1000` (4 cm⁻¹)** | 1.000 (500 / 500) | 0,9566 | **0,9999** | **95,40%** | 46 | 478 / 464 / 11 / 1 | **98,74%** | **0,9876** |
| **`C8_PE_1000` (8 cm⁻¹)** | 1.000 (500 / 500) | 0,9180 | **0,9888** | **87,00%** | 102 | 399 / 436 / 16 / 19 | **95,98%** | **0,9580** |
| `UNIQUE_PE_1792` | 1.792 (994 / 798) | 0,9398 | 0,7038* | **91,57%** | 123 | 873 / 730 / 19 / 19 | **97,68%** | **0,9787** |
| `C4_UNIQUE_PE` | 996 (497 / 499) | 0,9563 | **0,9999** | **95,38%** | 46 | 475 / 463 / 11 / 1 | **98,74%** | **0,9875** |
| `C8_UNIQUE_PE` | 796 (497 / 299) | 0,9196 | **0,9892** | **86,81%** | 77 | 398 / 267 / 8 / 18 | **96,24%** | **0,9684** |

*\*Lưu ý vật lý quan trọng:* Khi gộp chung `C4` và `C8`, ROC-AUC thô của `valley_dip_725` giảm xuống `0,7038` dù riêng từng độ phân giải đạt `0,9999` (`4 cm⁻¹`) và `0,9888` (`8 cm⁻¹`). Nguyên nhân là ở `8 cm⁻¹`, hàm truyền thiết bị rộng tương đương khoảng tách `10 cm⁻¹` giữa hai đỉnh `730` và `720 cm⁻¹` làm dịch âm toàn bộ đáy rãnh `725 cm⁻¹` — chứng minh bằng thực nghiệm vì sao mọi bộ phân loại vi cấu trúc PE **bắt buộc phải nhận thức độ phân giải (`raw_dx`)** thay vì dùng một ngưỡng cố định.

---

### 3.2. Quang học Maxwell–Fresnel, Tương đồng C11/NumPy & Chụp cắt lớp 3D Phi vòng lặp

![Hình 2: Kiểm định nghịch đảo hằng số quang học Maxwell–Fresnel theo cường độ dao động S, bằng chứng phá vỡ ngụy biện Abelès 45° tại n∞ = 1,466, và đánh giá chụp cắt lớp 3D phi vòng lặp kèm khoảng tin cậy F-test.](assets/fig2_optical_inversion_and_tomography.png)

#### A. Đồng nhất lõi C11 vs NumPy, Neo đuôi KK giảm chấn & Khôi phục $n_\infty$ Đa tinh thể

| Cường độ $S$ | $k_{\max}$ thực | Lệch C11 vs NumPy ($\max|\Delta k|$ / $\max|\Delta n|$) | $n$ MAE không neo | $n$ MAE neo đuôi | KK RMSE không neo → neo đuôi | Bao CI đơn góc $k_{\max}$ | Đa tinh thể $n_\infty$ (sai số $|\Delta n_\infty|$) | Đa tinh thể $k_{\max}$ ($k$ MAE) |
| :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| 0,10 | 0,7693 | `1,68e-13` / `1,95e-14` | 0,00735 | **0,00451** (-38,6%) | 0,01059 → **0,00865** | `[0,4810; 0,8668]` | 1,4686 (**0,0026**) | 0,7678 (`0,00013`) |
| 0,20 | 1,3573 | `8,67e-14` / `3,34e-14` | 0,01530 | **0,00918** (-40,0%) | 0,01908 → **0,01474** | `[0,9169; 1,5062]` | 1,4714 (**0,0054**) | 1,3584 (`0,00037`) |
| 0,35 | 2,0032 | `9,33e-14` / `9,10e-14` | 0,02690 | **0,01812** (-32,6%) | 0,03161 → **0,02397** | `[1,4651; 2,2422]` | 1,4829 (**0,0169**) | 2,0044 (`0,00175`) |
| 0,60 | 2,7984 | `1,46e-13` / `2,15e-13` | 0,03863 | 0,04072 | 0,05904 → **0,04882** | `[2,2715; 3,2583]` | 1,5143 (0,0483) | 2,7956 (`0,01244`) |
| 0,90 | 3,5299 | `2,30e-13` / `4,05e-13` | 0,06481 | 0,07296 | 0,10538 → **0,09224** | `[3,0755; 4,3626]` | 1,5514 (0,0854) | 3,4609 (`0,04468`) |

- **Khớp số học cấp độ máy giữa C11 và NumPy:** Sau khi đồng bộ chính xác đối xứng gương cosine (`cosine-mirror padding`) trong `native_core.c` và `maxwell_tomography.py`, sai khác lớn nhất trên toàn dải $S \in [0,10; 0,90]$ nhỏ hơn `4,05 × 10⁻¹³`.
- **Giới hạn vật lý tại chế độ Reststrahlen cực mạnh ($S \ge 0,60$):** Báo cáo ghi nhận trung thực rằng với $S \ge 0,60$ (như tinh thể vô cơ phân cực mạnh SiO₂/CaCO₃ có $k_{\max} > 2,8$), hấp thụ vượt xa dải đo `400–4000 cm⁻¹` làm sai số $n$ tăng nhẹ khi neo đuôi đơn cực (`0,0386→0,0407` ở $S=0,60$) dù độ nhất quán KK vẫn giảm mạnh (`0,0590→0,0488`), và ước lượng $n_\infty$ đa tinh thể còn độ lệch `+0,048` đến `+0,085`.

#### B. Chứng minh Định lượng Ngụy biện `recon_mae` Abelès 45° ($S = 0,35$, $n_\infty^{\text{thực}} = 1,466$, $k_{\max}^{\text{thực}} = 2,0032$)

| $n_\infty$ giả định | $k_{\max}$ ước lượng | Sai lệch $k_{\max}$ (%) | `recon_mae` (Đồng nhất Abelès 45°) | `kk_consistency_rmse` | `lorentz_fit_mae` |
| :---: | :---: | :---: | :---: | :---: | :---: |
| 1,350 | 2,4691 | +23,26% | `4,80 × 10⁻¹⁵` | 0,03175 | 0,01712 |
| 1,400 | 2,3124 | +15,44% | `6,02 × 10⁻¹⁵` | 0,02803 | 0,01086 |
| **1,466 (Thực)** | **2,0738** | **+3,53%** | `1,04 × 10⁻¹⁴` | 0,02397 | **0,00000** |
| 1,500 | 1,9350 | -3,40% | `1,36 × 10⁻¹⁴` | 0,02191 | 0,00721 |
| 1,550 | 1,7148 | -14,39% | `2,45 × 10⁻¹⁴` | 0,01895 | 0,02077 |
| 1,600 | 1,4693 | -26,65% | `4,20 × 10⁻⁴` | 0,01808 | 0,04062 |

Bảng trên chứng minh trực diện: trên phổ ATR đơn góc 45°, `recon_mae` vẫn bằng `~10⁻¹⁴` ngay cả khi $n_\infty$ sai lệch tới `±0,12` và $k_{\max}$ lệch `+23,3%` đến `-14,4%`, do đó không bao giờ được dùng làm thước đo độ chính xác của $(n, k)$. Ngược lại, chẩn đoán nhân quả `lorentz_fit_mae` đạt cực tiểu sắc nét `0,00000` duy nhất tại $n_\infty = 1,466$.

#### C. Chụp cắt lớp 3D Phi vòng lặp (`run_virtual_microtome_from_spectra`) & Độ lệch Hệ thống KK Dải hữu hạn

Kiểm định trên **15 kịch bản** (`d_thực ∈ {0,15; 0,35; 0,55; 0,85; 1,25} µm` × `σ ∈ {0,001; 0,005; 0,015}`) mà **không cấp hằng số quang học oracle $(n, k)$** (mọi lớp chuẩn được nghịch đảo trực tiếp từ phổ ATR đo được):
- **Phân loại cấu trúc phân tầng:** **15/15 (100%)** xác định chính xác `OVERLAYER_SURFACE`.
- **Tính nhạy nhiễu của khoảng tin cậy F-test (`profile_likelihood_f_test`):** Độ rộng CI 95% giãn nở đơn điệu theo mức nhiễu đo ở mọi độ dày (ví dụ tại `d = 0,55 µm`: CI rộng `0,0108 µm` ở $\sigma=0,001$, tăng lên `0,0200 µm` ở $\sigma=0,005$, và `0,0401 µm` ở $\sigma=0,015$; tại `d = 1,25 µm`: `0,0406 → 0,0812 µm`).
- **Phát hiện giới hạn vật lý trung thực (Systematic Bias vs Random Precision):** Dù sai số tuyệt đối nhỏ (`0,021–0,045 µm` với $d \le 0,55\ \mu\text{m}$ và `0,079–0,163 µm` với $d \in [0,85; 1,25]\ \mu\text{m}$), nghịch đảo KK dải hữu hạn trên phổ chuẩn ATR đơn góc tạo ra một độ lệch tỷ lệ hệ thống `-8%` đến `-13%` (ước lượng thấp hơn nhẹ so với $d_{\text{thực}}$), khiến khoảng tin cậy ngẫu nhiên F-test chưa bao phủ hết độ lệch hệ thống (`true_in_ci = False` ở 15/15 trường hợp). Đây là minh chứng thực nghiệm rõ ràng rằng độ chính xác tuyệt đối `< 5%` trong chụp cắt lớp ATR đòi hỏi hiệu chuẩn quang học đa tinh thể (`Diamond + Ge`) cho lớp chuẩn hoặc cộng gộp sai số hệ thống $n_\infty$ vào khoảng tin cậy tổng.

---

## 4. Mục tiêu 2 — Phân tích Thành phần, So sánh, Trừ phổ & Kiểm định Mở

### 4.1. MCR-ALS với Miền khả thi Chính xác (AFS) và So sánh/Trừ phổ Thống nhất GLRT

![Hình 3: So sánh đánh giá bất định xoay MCR-ALS theo biên miền khả thi AFS chính xác so với tiêu chí giá trị kỳ dị cũ (A) và đường cong phát hiện tạp chất vết GLRT cùng giới hạn phát hiện LOD (B).](assets/fig3_mcr_afs_and_glrt_lod.png)

#### A. Bất định xoay MCR-ALS (`mcr_als_afs_benchmark.csv`)

| Kịch bản MCR-ALS | Điểm | Dải nồng độ $x$ | $\sigma_2/\sigma_1$ | Góc phổ AFS lớn nhất (°) | Độ rộng nồng độ AFS (%) | Kênh chọn lọc | Rủi ro SV cũ | Rủi ro AFS mới |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `Pure_Vertices_PC_PDMS` | 5 | 0,00–1,00 | 0,5547 | 0,85 | **2,19%** | `[True, True]` | LOW | **LOW** |
| `DoiChung_II3_7pts_0_to_1` | 7 | 0,00–1,00 | 0,4294 | 0,85 | **2,29%** | `[True, True]` | LOW | **LOW** |
| `Wide_PP_PDMS_0.15_to_0.85` | 4 | 0,28–0,85 | 0,3646 | 15,66 | 29,02% | `[True, True]` | LOW | LOW |
| `DoiChung_II3_5pts_0.4_to_0.8` | 5 | 0,40–0,80 | 0,2049 | **24,31** | **44,98%** | `[False, True]` | *LOW (Sai)* | **HIGH_ROTATIONAL_AMBIGUITY** |
| `Narrow_Interior_PP_PDMS_0.35_to_0.65` | 4 | 0,35–0,65 | 0,1852 | **22,56** | **56,51%** | `[False, True]` | *LOW (Sai)* | **HIGH_ROTATIONAL_AMBIGUITY** |
| `NonSelective_Overlap_0.15_to_0.85` | 4 | 0,25–0,85 | 0,0851 | **27,09** | **76,44%** | `[False, False]` | *LOW (Sai)* | **HIGH_ROTATIONAL_AMBIGUITY** |
| `Very_Narrow_PP_PDMS_0.44_to_0.56` | 4 | 0,44–0,56 | 0,0742 | **30,85** | **80,33%** | `[False, True]` | MODERATE | **HIGH_ROTATIONAL_AMBIGUITY** |

Ngoài việc trả về đầy đủ biên `[S_min, S_max]`, `[C_min, C_max]` và tự động gợi ý điểm đo chủ động tiếp theo (`active_next_measurement_vi`), báo cáo MCR-ALS công bố rõ ràng mọi tỷ lệ giải trộn là **tỷ phần cường độ hấp thụ IR** (không đồng nhất với phần trăm khối lượng `wt%` nếu thiếu hiệu chuẩn hệ số hấp thụ mol $\varepsilon_i$).

#### B. So sánh & Trừ phổ Thống nhất GLRT (`compare_subtract_glrt_lod_benchmark.csv`, PDMS trong PC, $\sigma = 0,002$)

- **Giới hạn phát hiện ước lượng (`estimated_lod_pct`):** ổn định ở **0,44%–0,57%** trên toàn dải quét `0%–20%`.
- **Không dương tính giả tại `0%`:** `hybrid_score = 0,9999`, `GLRT max Z = 5,87`, `IDENTICAL_MATCH`, `sub_residual_detected = False` (đồng nhất).
- **Đồng nhất hoàn toàn tại mọi mức tạp chất `≥ 4%` (bao gồm mốc `II2` 4%):** Tại `4%`, `GLRT max Z = 35,14`, cả So sánh (`BATCH_DRIFT_WARNING`) và Trừ phổ (`sub_residual_detected = True`) đều kích hoạt đồng nhất (`9/10` điểm khớp hoàn toàn).
- **Ghi nhận trung thực dải biên `3%`:** Ở đúng `3%` (`GLRT max Z = 21,38`), động cơ Trừ phổ bắt đầu kích hoạt ở ngưỡng sàn biên độ `2,0%`, trong khi động cơ So sánh chuyển sang `BATCH_DRIFT_WARNING` ở ngưỡng `delta_norm ≥ 2,5%` (kích hoạt từ `4%`). Ranh giới hẹp `2,0%–2,5%` này được công bố rõ trong hồ sơ hiệu chuẩn để kỹ thuật viên kiểm soát độ nhạy theo mục đích QC.
- **Trừ đồng thời đa phổ chuẩn:** Bổ sung `subtract_multiple_references` sử dụng bình phương tối thiểu không âm (NNLS) trên lưới `≥ 400 cm⁻¹` kèm chẩn đoán đa cộng tuyến (`collinearity_condition_number`) và kiểm định dư GLRT.

---

### 4.2. Suy luận *De Novo* Độc lập Mẫu & Kiểm định Hiệu chuẩn Chống rò rỉ theo Nhóm

![Hình 4: Kiểm định đồ thị ràng buộc De Novo và cơ chế từ chối phân tử ngoài thư viện mẫu (A) cùng so sánh sai số hiệu chuẩn OOF chống rò rỉ giữa phân chia theo mẫu và theo họ (B).](assets/fig4_denovo_and_calibration.png)

#### A. Kiểm định Holdout *De Novo* (`denovo_holdout_benchmark.csv`)

| Phân tử kiểm định | Thuộc thư viện ngoại lai? | Số nhóm chức suy luận độc lập | Nguyên tố ước lượng | Khớp mẫu cao nhất | `synthesis_score` | `forward_cosine` | Độ tin cậy khớp mẫu | Phát hiện ngoài mẫu (OOT) |
| :--- | :---: | :---: | :---: | :--- | :---: | :---: | :---: | :---: |
| `Polyimide_Kapton` | Có | 6 | C, N, O | `polyimide_kapton` | **0,9885** | 0,9791 | `HIGH` | `False` |
| `Nitrobenzene` | Có | 6 | C, H, N, O | `nitroaromatic_compound` | **0,7779** | 0,8871 | `MODERATE` | `False` |
| `Aliphatic_Nitrile` | Có | 5 | C, H, N | `aliphatic_nitrile_cyano` | **0,8878** | 0,9414 | `HIGH` | `False` |
| `Organophosphate_TPP` | Có | 7 | C, F, H, O, P | `organophosphate_ester_tpp` | **0,9684** | 0,9425 | `HIGH` | `False` |
| `1-Pentyne_Alkyne` | Không | 5 | C, H, O | `peek_polyaryletherketone` | **0,0000** | 0,0484 | `LOW_OUT_OF_TEMPLATE` | **`True`** |
| `2-Pentanone_Ketone` | Không | 6 | C, H, O, S | `polyimide_kapton` | **0,1317** | 0,4940 | `LOW_OUT_OF_TEMPLATE` | **`True`** |
| `Polystyrene` | Không | 7 | C, H | `organophosphate_ester_tpp` | **0,2101** | 0,4093 | `LOW_OUT_OF_TEMPLATE` | **`True`** |
| `PDMS_Siloxane` | Không | 5 | C, H, O, P, Si | `pps_polyphenylene_sulfide` | **0,3658** | 0,5470 | `LOW_OUT_OF_TEMPLATE` | **`True`** |

Đạt **8/8 (100%)** tách biệt rạch ròi: mọi mẫu thuộc thư viện ngoại lai đều có `synthesis_score ∈ [0,7779; 0,9885]` và khớp đúng định danh, trong khi cả 4 phân tử ngoài thư viện đều bị từ chối với `synthesis_score ≤ 0,3658` và vẫn cung cấp đồ thị ràng buộc `5–7` nhóm chức trực tiếp từ tần số dao động.

#### B. Hiệu chuẩn OOF Chống rò rỉ theo Nhóm (`calibration_grouped_cv_benchmark.csv`)

| Chế độ kiểm định chéo (5-fold GroupKFold) | n mẫu | ECE | Brier Score | AUROC | Family-Group ECE | Family-Group Brier |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| `Sample_GroupKFold_no_LOFO` | 18 | 0,0115 | 0,0004 | 1,0000 | 0,0121 | 0,0004 |
| `Sample_GroupKFold_with_LOFO` | 33 | 0,0324 | 0,0023 | 1,0000 | 0,0847 | 0,0891 |
| `Family_GroupKFold_with_LOFO` | 33 | **0,0847** | **0,0891** | **0,8333** | 0,0847 | 0,0891 |

Kết quả phơi bày trung thực khoảng cách khái quát hóa giữa chia nhóm theo mẫu (`ECE=0,0324`, `AUROC=1,000`) và chia nhóm nghiêm ngặt theo họ hóa học (`ECE=0,0847`, `AUROC=0,8333`), xác nhận vai trò thiết yếu của chế độ kiểm định theo họ khi triển khai trên họ vật liệu mới chưa từng thấy.

---

## 5. Phương pháp, Tái lập & Danh mục Hiện vật

Toàn bộ mã nguồn nâng cấp nằm trong kho `spectra-axiom/src/spectra_axiom/` (`opus_io.py`, `native_bridge.py`, `maxwell_tomography.py`, `spectroscopic_ontology.py`, `epistemic_engine.py`, `local_adaptation.py`, `denovo_physics.py`, `lab_tools.py`, `frontier_physics.py`) cùng bộ kiểm thử đối nghịch mới `spectra-axiom/tests/test_scientific_breakthrough.py` (tổng 56 kiểm thử: 46 nguyên bản + 10 kiểm thử đột phá).

- **Bảng dữ liệu đối chứng (`spectra_axiom_research/data/`):**
  - `critique_doichung_before_after.csv`, `ff247_before_after_comparison.csv`, `ff247_category_summary.csv`, `ftir_plastics_before_after_summary.csv`, `hdpe_ldpe_microstructure_eval.csv`, `optical_inversion_benchmark.csv`, `optical_ninf_degeneracy_sweep.csv`, `tomography_noncircular_benchmark.csv`, `compare_subtract_glrt_lod_benchmark.csv`, `mcr_als_afs_benchmark.csv`, `denovo_holdout_benchmark.csv`, `calibration_grouped_cv_benchmark.csv`.
- **Hình vẽ tĩnh chuẩn công bố (`spectra_axiom_research/assets/`, cặp `.png` 300 DPI + `.svg`):**
  - `fig1_real_corpus_before_after.png/.svg`, `fig2_optical_inversion_and_tomography.png/.svg`, `fig3_mcr_afs_and_glrt_lod.png/.svg`, `fig4_denovo_and_calibration.png/.svg`.
- **Bảng điều khiển tương tác:** `spectra_axiom_research/spectra_axiom_benchmark_explorer.html`.
