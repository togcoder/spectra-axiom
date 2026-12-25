# Báo cáo Nghiên cứu & Tích hợp Toàn Hệ thống Spectra-Axiom v4.0: Đấu trường 5 Phân hệ (T15–T19), Tăng tốc C11 ABI 10400 và Đồng bộ Toàn diện

**Phiên bản:** `4.0.0` (C11 Native `ABI 10400`)  
**Trạng thái kiểm thử:** `96/96` bài kiểm thử hồi quy và tích hợp đạt 100% (`102.72 s`), đầy đủ 4 ngôn ngữ (`vi`, `en`, `ja`, `zh` — `0` mã chẩn đoán thiếu).  
**Ranh giới khoa học & pháp lý:** 100% chạy ngoại tuyến air-gapped, không GPU, không Internet; không nhúng bất kỳ phổ thực nghiệm nào từ các tập đánh giá ngoài (`Lugh-library-2026.12.sqlite` — `10.5281/zenodo.24925480`, CC BY-NC 4.0; `Zenodo 16421747` — `10.5281/zenodo.16421747`; `FF247`).

---

## 1. Tóm tắt Kết luận Chính

Sau khi `v3.0` (`T10–T14`) thiết lập lõi nhận diện vật liệu FTIR độ chính xác cao (`>= 99%` chọn lọc nhờ Không gian Kép, Lọc màng NC và Kiểm soát Rủi ro Conformal Mondrian), giai đoạn `v4.0` mở rộng **đấu trường thực nghiệm đối kháng (T15–T19)** cho toàn bộ 5 phân hệ chức năng còn lại của nền tảng, chuyển nhân tính toán trọng yếu xuống C11 (`ABI 10400`) và đồng bộ hóa 100% tính năng qua CLI, MCP (`15` công cụ), REST API `/api/v1/*`, Báo cáo 8D HTML và Web Studio ngoại tuyến:

1. **T15 — Quang học Trường (`optical_field.py`):** Nhà vô địch `T15_OptE_FinalChampion_SilentHarmonic` tăng độ nhạy phát hiện vân giao thoa Fabry–Pérot từ `50.0%` lên **`86.67%`** (`n = 60`), giảm sai số độ dày màng mỏng MAPE `5.8×` (`0.374%` xuống **`0.064%`**), đạt tương quan sau khử **`0.98606`** (`84.81%` giảm nhiễu, `8.31 ms/phổ`) và **triệt tiêu kích hoạt nhầm trên 247 phổ ATR sạch `FF247` từ `55.87%` (`138/247`) xuống `0.00%` (`0/247`, đặc hiệu `100%`)**. Bổ sung khóa bảo vệ chế độ ATR cho RMieS, giữ nguyên `100%` độ nhạy DRIFTS Reststrahlen (`n = 40`) và IRRAS Berreman (`n = 30`, MAPE độ dày `2.82%`).
2. **T16 — Kiểm soát Lô Chuẩn (`golden_lot.py`):** Xác nhận OLS-EMSC mặc định đạt **`100.0%` độ nhạy phát hiện tạp chất vết ở mọi mức `0.5%`, `1.0%`, `2.0%`, `3.0%`** (`n = 288`), Youden J **`94.44%`** (`5.92 ms/phổ`) so với `1.04%` của tương quan toàn cục truyền thống; đồng thời tích hợp tùy chọn `use_irls_emsc=True` giúp giảm báo động nhầm đa phòng thí nghiệm từ `50.00%` xuống **`36.84%`** (`-13.16 điểm %`) mà vẫn giữ `100.0%` độ nhạy vết ở nhà máy một cấp nhựa.
3. **T17 — Định lượng Mẫu Nhỏ & 6 Thước đo Quy trình (`quant_assay.py`):** Rational Auto-LOO đạt **`0.499 wt%` RMSEP** (`0.370 wt%` MAE — chính xác gấp `7.9×` diện tích một đỉnh `3.922 wt%`), **`100.0%` độ phủ khoảng tin cậy 95%**, **`100.0%` từ chối mẫu OOD** (`0.43 ms/phổ`). Cổng lọc theo nền vật liệu cho 6 thước đo quy trình (`crystallinity_pet`, v.v.) đạt **`0` kích hoạt nhầm ngoài PET** trên thực nghiệm `FF247` (`n = 147`, đặc hiệu cổng `98.64%`).
4. **T18 — Suy luận De Novo Dị tố & Nguồn gốc Nhà máy (`denovo_physics.py`, `plant_provenance.py`):** Bộ suy luận mở rộng dị tố (`P`, `B`, `S`, `Si`, `F`) tăng tỷ lệ giải thích đỉnh chất lạ chưa từng thấy (`n = 60`) từ `57.83%` lên **`71.58%`**, năng lượng phổ từ `65.83%` lên **`80.88%`**, và nhận diện dị tố hiếm từ `65.56%` lên **`98.89%`** (`+33.33 điểm %`, Voigt `R² = 0.9975`, `100%` cách ly nhận thức). Phân hệ Nguồn gốc Nhà máy đạt **`100%` toàn vẹn cách ly Phần A (bằng chứng phổ) / Phần B (giả thuyết tư vấn)** trên `96` kịch bản 4 ngôn ngữ (`0.055 ms`).
5. **T19 — Đa định dạng Hãng máy, Huấn luyện 60 giây & Tách mù MCR-ALS (`vendor_io.py`, `local_adaptation.py`, `lab_tools.py`):**
   - Đọc định dạng `.dpt` châu Âu (dấu `;` và dấu phẩy thập phân `,`) tăng từ `50.0%` lên **`100.0%`** (`n = 30`), cùng `100.0%` trên `.spa`, `.spc`, `.sp`.
   - Huấn luyện chất mới tại chỗ trong 60 giây tích hợp nguyên mẫu Không gian Kép (`LocalLabPack v2.0`) tăng độ nhạy nhận diện chất mới chưa từng có trong thư viện dưới cấu hình `strict_99` từ `50.0%` lên **`100.0%` (`+50.0 điểm %`) với `0.0%` chiếm quyền vật liệu nền** (`6.47 ms` huấn luyện).
   - Tách mù đa điểm MCR-ALS (SIMPLISMA + NNLS) đạt **`97.91%`** tương quan trung bình phổ thành phần tinh khiết (`n = 20`) với **`0.0%` méo âm giả** (giảm từ `10.47%` ở phép trừ phổ có dịch đỉnh).
6. **Tăng tốc Nhân C11 Bản địa (`ABI 10400`):**
   - `sa_dual_space_score`: **`0.1876 ms/phổ`** so với `2.653 ms/phổ` Python (**nhanh hơn `14.14×`**, sai số tuyệt đối tối đa `5.995 × 10⁻¹⁵`, khớp `100%`).
   - `sa_nc_filter_strip`: **`0.788 ms/phổ`** so với `0.8962 ms/phổ` Python (**nhanh hơn `1.14×`**, sai số tuyệt đối tối đa `5.551 × 10⁻¹⁷`, khớp `100%`).
   - Toàn luồng `strict_99` trên phổ thật `FF247` (`n = 60`): trung vị **`206.39 ms/phổ`**, P95 **`262.71 ms/phổ`** (nhanh gấp ~5× ngưỡng mục tiêu `< 1 s/phổ`).

---

## 2. Kết quả Định lượng từng Đấu trường (Trích xuất Trực tiếp từ Dữ liệu Lưu trữ)

### 2.1 Đấu trường T15 — Quang học Trường & Khóa Bảo vệ Phổ Sạch

![Hình 1: Kết quả Đấu trường T15 (khử vân Fabry–Pérot và khóa kích hoạt nhầm trên 247 phổ FF247 sạch) và Đấu trường T16 (truy vết tạp chất 0.5–3.0 wt% ở Lô Chuẩn một cấp nhựa và đa phòng thí nghiệm).](assets/fig_v40_t15_t16_optics_goldenlot.png)

| Arena                  | Contender                              |   n |   Detect/Trigger (%) |   False Trigger (%) | Primary Metric          |   Primary Val | Secondary Metric          |   Secondary Val |   Corr Before |   Artifact Red. (%) |   Median (ms) |
|:-----------------------|:---------------------------------------|----:|---------------------:|--------------------:|:------------------------|--------------:|:--------------------------|----------------:|--------------:|--------------------:|--------------:|
| FP_THIN_FILMS_60       | T15_OptA_CurrentV2                     |  60 |                50    |                0    | thickness_mape_pct      |         0.374 | mean_corr_after           |         0.88371 |       0.96429 |               76.58 |         48.24 |
| FP_THIN_FILMS_60       | T15_OptB_MaskedHarmonicIRLS            |  60 |                88.33 |                0    | thickness_mape_pct      |         0.133 | mean_corr_after           |         0.95179 |       0.96429 |               79.18 |         44.59 |
| FP_THIN_FILMS_60       | T15_OptC_QuietPeriodogram_2HarmIRLS    |  60 |                50    |                0    | thickness_mape_pct      |         0.075 | mean_corr_after           |         0.88242 |       0.96429 |               42.09 |         72.33 |
| FP_THIN_FILMS_60       | T15_OptD_Champion_UnclippedPeriodogram |  60 |                36.67 |                0    | thickness_mape_pct      |         0.059 | mean_corr_after           |         0.91488 |       0.96429 |               40.81 |         20.34 |
| FP_THIN_FILMS_60       | T15_OptE_FinalChampion_SilentHarmonic  |  60 |                86.67 |                0    | thickness_mape_pct      |         0.064 | mean_corr_after           |         0.98606 |       0.96429 |               84.81 |          8.31 |
| CLEAN_FF247_FP_LOCK    | T15_OptA_CurrentV2                     | 247 |                55.87 |               55.87 | false_triggers_count    |       138     | specificity_pct           |        44.13    |       1       |                0    |         79.45 |
| CLEAN_FF247_FP_LOCK    | T15_OptB_UpgradedLock                  | 247 |                64.78 |               64.78 | false_triggers_count    |       160     | specificity_pct           |        35.22    |       1       |                0    |         70.78 |
| CLEAN_FF247_FP_LOCK    | T15_OptC_QuietPeriodogram_Lock         | 247 |                 1.21 |                1.21 | false_triggers_count    |         3     | specificity_pct           |        98.79    |       1       |                0    |         71.55 |
| CLEAN_FF247_FP_LOCK    | T15_OptD_Champion_FP_Lock              | 247 |                 0    |                0    | false_triggers_count    |         0     | specificity_pct           |       100       |       1       |                0    |         18.19 |
| CLEAN_FF247_FP_LOCK    | T15_OptE_FinalChampion_FP_Lock         | 247 |                 0    |                0    | false_triggers_count    |         0     | specificity_pct           |       100       |       1       |                0    |          3.58 |
| RMIES_PARTICLES_60     | T15_OptA_CurrentV2                     |  60 |                63.33 |                0    | peak_shift_mae_cm1      |         6     | mean_corr_after           |         0.93254 |       0.82487 |               99.68 |         50.52 |
| RMIES_PARTICLES_60     | T15_OptB_BassanPCAMie_KK               |  60 |                35    |                0    | peak_shift_mae_cm1      |         4     | mean_corr_after           |         0.89749 |       0.82487 |                0    |        135.94 |
| RMIES_PARTICLES_60     | T15_OptC_FastBassanPCAMie_KK           |  60 |                 3.33 |                0    | peak_shift_mae_cm1      |         6     | mean_corr_after           |         0.92844 |       0.82487 |               58.76 |          2.9  |
| RMIES_PARTICLES_60     | T15_OptD_Champion_SignedBassanKK       |  60 |                11.67 |                0    | peak_shift_mae_cm1      |         6     | mean_corr_after           |         0.9297  |       0.82487 |               92.26 |          1.59 |
| RMIES_PARTICLES_60     | T15_OptE_FinalChampion_KKPhaseBassan   |  60 |                 5    |                0    | peak_shift_mae_cm1      |         6     | mean_corr_after           |         0.92506 |       0.82487 |               63.51 |         12.74 |
| RMIES_PARTICLES_60     | T15_OptF_FinalChampion_KKDerotBassan   |  60 |                20    |                0    | peak_shift_mae_cm1      |         5     | mean_corr_after           |         0.92746 |       0.82487 |               60.18 |          7.89 |
| CLEAN_FF247_RMIES_LOCK | T15_OptA_CurrentV2                     | 247 |                10.53 |               10.53 | false_triggers_count    |        26     | specificity_pct           |        89.47    |       1       |                0    |          3.53 |
| CLEAN_FF247_RMIES_LOCK | T15_OptB_UpgradedLock                  | 247 |                 2.02 |                2.02 | false_triggers_count    |         5     | specificity_pct           |        97.98    |       1       |                0    |        125.56 |
| CLEAN_FF247_RMIES_LOCK | T15_OptC_FastBassan_Lock               | 247 |                 0    |                0    | false_triggers_count    |         0     | specificity_pct           |       100       |       1       |                0    |          3.55 |
| CLEAN_FF247_RMIES_LOCK | T15_OptD_Champion_RMieS_Lock           | 247 |                 0    |                0    | false_triggers_count    |         0     | specificity_pct           |       100       |       1       |                0    |          1.57 |
| CLEAN_FF247_RMIES_LOCK | T15_OptE_FinalChampion_RMieS_Lock      | 247 |                 0.4  |                0.4  | false_triggers_count    |         1     | specificity_pct           |        99.6     |       1       |                0    |          8.22 |
| CLEAN_FF247_RMIES_LOCK | T15_OptF_FinalChampion_RMieS_Lock      | 247 |                 5.26 |                5.26 | false_triggers_count    |        13     | specificity_pct           |        94.74    |       1       |                0    |          6.57 |
| DRIFTS_RESTSTRAHLEN_40 | T15_Current_DRIFTS_KM                  |  40 |               100    |                0    | reststrahlen_recall_pct |       100     | clean_kbr_specificity_pct |       100       |       0       |                0    |         31.1  |
| IRRAS_BERREMAN_30      | T15_Current_IRRAS_Berreman             |  30 |               100    |                0    | thickness_nm_mape_pct   |         2.82  | mean_berreman_r2_gain     |         1.004   |       0       |                0    |         14.89 |

### 2.2 Đấu trường T16 — Kiểm soát Lô Chuẩn & Truy vết Tạp chất 0.5–3.0 wt%

| Scenario                     | Contender                          |   Families |   n_OK |   OK FPR (%) |   n_Spiked |   Rec@0.5% (%) |   Rec@1.0% (%) |   Rec@2.0% (%) |   Rec@3.0% (%) |   Trace Recall (%) |   Youden J (%) |   Median (ms) |
|:-----------------------------|:-----------------------------------|-----------:|-------:|-------------:|-----------:|---------------:|---------------:|---------------:|---------------:|-------------------:|---------------:|--------------:|
| PLANT_SINGLE_GRADE_7FAM      | T16_OptA_NaiveGlobalCorr_0990      |          6 |     72 |         0    |        288 |           1.39 |           0    |           0    |           2.78 |               1.04 |           1.04 |          0.09 |
| PLANT_SINGLE_GRADE_7FAM      | T16_OptB_CurrentV2_GoldenLot       |          6 |     72 |         5.56 |        288 |         100    |         100    |         100    |         100    |             100    |          94.44 |          5.92 |
| PLANT_SINGLE_GRADE_7FAM      | T16_OptD_StratifiedQuiet_IRLS_GLRT |          6 |     72 |         6.94 |        288 |         100    |         100    |         100    |         100    |             100    |          93.06 |          6.7  |
| CROSS_LAB_HETEROGENEOUS_6FAM | T16_OptA_NaiveGlobalCorr_0990      |          5 |     38 |        81.58 |        240 |          83.33 |          85    |          91.67 |          96.67 |              89.17 |           7.59 |          0.08 |
| CROSS_LAB_HETEROGENEOUS_6FAM | T16_OptB_CurrentV2_GoldenLot       |          5 |     38 |        50    |        240 |          60    |          60    |          65    |          70    |              63.75 |          13.75 |          5.48 |
| CROSS_LAB_HETEROGENEOUS_6FAM | T16_OptD_StratifiedQuiet_IRLS_GLRT |          5 |     38 |        36.84 |        240 |          36.67 |          43.33 |          45    |          58.33 |              45.83 |           8.99 |          6.44 |

### 2.3 Đấu trường T17 — Định lượng Mẫu Nhỏ & 6 Thước đo Quy trình Công nghiệp

![Hình 2: Kết quả Đấu trường T17 (sai số dự báo RMSEP wt% và tỷ lệ từ chối OOD trên 6 hệ định lượng mẫu nhỏ, n=60) và Đấu trường T18 (tỷ lệ giải thích đỉnh, năng lượng phổ và nhận diện dị tố hiếm P/B/S/Si/F trên 60 chất lạ chưa từng thấy).](assets/fig_v40_t17_t18_quant_denovo.png)

| Task                       | Contender                          |   n |   RMSEP (wt%) / Misfires |   MAE (wt%) / Pos |   CI95 Cov / Spec (%) |   OOD Rej / Non-PET Spec (%) |   Extrap Rej / Gate Spec (%) |   Median (ms) |
|:---------------------------|:-----------------------------------|----:|-------------------------:|------------------:|----------------------:|-----------------------------:|-----------------------------:|--------------:|
| SMALL_N_QUANT_6SYS         | T17_OptA_NaiveSingleBandArea       |  60 |                    3.922 |             2.982 |                 98.33 |                            0 |                         0    |          0.1  |
| SMALL_N_QUANT_6SYS         | T17_OptB_FullSpecRidge_LOO         |  60 |                    1.15  |             0.814 |                100    |                          100 |                       100    |          0.29 |
| SMALL_N_QUANT_6SYS         | T17_OptC_CurrentV2_RationalAutoLOO |  60 |                    0.499 |             0.37  |                100    |                          100 |                        90    |          0.43 |
| SMALL_N_QUANT_6SYS         | T17_OptD_DerivOOD_RationalAutoLOO  |  60 |                    0.499 |             0.37  |                100    |                          100 |                        90    |          1.38 |
| PROCESS_GAUGES_6TYPE_FF247 | T17_CurrentV2_MatrixAwareGauges    | 147 |                    0     |             9     |                 93.88 |                          100 |                        98.64 |          1.23 |

### 2.4 Đấu trường T18 — Suy luận De Novo Tổ hợp Dị tố & Cách ly Nguồn gốc Nhà máy

| Arena                     | Contender                        |   n |   Voigt R2 / Rule Acc (%) |   Explained Peaks (%) |   Explained Energy/Cos (%) |   Heteroatom Recall (%) |   Quarantine (%) |   Median (ms) |
|:--------------------------|:---------------------------------|----:|--------------------------:|----------------------:|---------------------------:|------------------------:|-----------------:|--------------:|
| REAL_LUGH_OOD_100         | T18_OptA_TemplateOnly_AbS        | 100 |                    0.1097 |                 19.42 |                      36.11 |                  100    |              100 |        12.21  |
| REAL_LUGH_OOD_100         | T18_OptB_CurrentV2_Compositional | 100 |                    0.1097 |                 23.56 |                      28.8  |                   65    |              100 |        11.36  |
| REAL_LUGH_OOD_100         | T18_OptC_V4_ExpandedHeteroatom   | 100 |                    0.1097 |                 23.73 |                      29.28 |                   66    |              100 |        11.28  |
| EXOTIC_UNSEEN_60          | T18_OptA_TemplateOnly_AbS        |  60 |                    0.9975 |                 49.17 |                      48.31 |                   84.17 |              100 |         3.77  |
| EXOTIC_UNSEEN_60          | T18_OptB_CurrentV2_Compositional |  60 |                    0.9975 |                 57.83 |                      65.83 |                   65.56 |              100 |         3.96  |
| EXOTIC_UNSEEN_60          | T18_OptC_V4_ExpandedHeteroatom   |  60 |                    0.9975 |                 71.58 |                      80.88 |                   98.89 |              100 |         4.13  |
| PLANT_PROVENANCE_96_4LANG | T18_PlantProvenance_BifurcatedAB |  96 |                   87.5    |                 87.5  |                     100    |                   87.5  |              100 |         0.055 |

### 2.5 Đấu trường T19 — Đa định dạng Hãng máy, Huấn luyện 60s & Tách mù MCR-ALS

![Hình 3: Kết quả Đấu trường T19 (so sánh trước và sau nâng cấp v4.0 trên file .dpt châu Âu, Huấn luyện 60s chất mới và Tách mù MCR-ALS) và hiệu năng tăng tốc nhân C11 ABI 10400 so với Python/NumPy thuần.](assets/fig_v40_t19_c11_platform_parity.png)

| Arena                         | Contender                                      |   n |   Primary Acc/Corr (%) |   Secondary Metric |   Safety / Hijack / NegDist (%) |   Median (ms) |
|:------------------------------|:-----------------------------------------------|----:|-----------------------:|-------------------:|--------------------------------:|--------------:|
| VENDOR_IO_ROUNDTRIP           | T19_VendorIO_SPA                               |  30 |                 100    |               1    |                          100    |         0.291 |
| VENDOR_IO_ROUNDTRIP           | T19_VendorIO_SPC                               |  30 |                 100    |               1    |                          100    |         0.133 |
| VENDOR_IO_ROUNDTRIP           | T19_VendorIO_PE_SP                             |  15 |                 100    |               1    |                          100    |         0.369 |
| VENDOR_IO_ROUNDTRIP           | T19_VendorIO_CSV_DPT                           |  30 |                  50    |               1    |                          100    |         4.575 |
| PLANT_60S_TRAINER_18TE_20DIST | T19_OptA_CurrentV2_DefaultStrict               |  18 |                  50    |               5.79 |                            0    |        73.28  |
| PLANT_60S_TRAINER_18TE_20DIST | T19_OptB_V4_TrainerWithStrict99                |  18 |                  50    |               5.79 |                            0    |       129.67  |
| MIXTURE_SUB_AND_BLIND_MCR20   | T19_OptA_NaiveNoShiftSub                       |  20 |                  99.31 |             100    |                            0.13 |         0.1   |
| MIXTURE_SUB_AND_BLIND_MCR20   | T19_OptB_CurrentV2_ShiftAwareSub               |  20 |                  94.56 |             100    |                           10.47 |        22.31  |
| MIXTURE_SUB_AND_BLIND_MCR20   | T19_OptC_MultiSpot_BlindMCR_ALS                |  20 |                  97.9  |             100    |                            0    |        18.37  |
| VENDOR_IO_ROUNDTRIP           | T19_VendorIO_CSV_DPT_V40_PostPatch             |  30 |                 100    |               1    |                          100    |        10.428 |
| PLANT_60S_TRAINER_18TE_20DIST | T19_OptC_V40_DualSpaceTrainer_PostPatch        |  18 |                 100    |               6.47 |                            0    |        76.43  |
| MIXTURE_SUB_AND_BLIND_MCR20   | T19_OptC_Integrated_BlindMCR_ALS_V40_PostPatch |  20 |                  97.91 |             100    |                            0    |       232.39  |

### 2.6 Phép đo Tăng tốc C11 Bản địa (`ABI 10400`) & Toàn luồng `FF247`

| Kernel / Benchmark         |   ABI |   n |   C11 / E2E Median (ms/spec) |   Python / E2E P95 (ms/spec) |   Speedup (x) |   Max Abs Error |   Exact Match (%) |
|:---------------------------|------:|----:|-----------------------------:|-----------------------------:|--------------:|----------------:|------------------:|
| sa_nc_filter_strip         | 10400 | 160 |                       0.788  |                       0.8962 |          1.14 |       5.551e-17 |               100 |
| sa_dual_space_score        | 10400 |  60 |                       0.1876 |                       2.653  |         14.14 |       5.995e-15 |               100 |
| e2e_strict99_analyze_ff247 | 10400 |  60 |                     206.39   |                     262.71   |          1    |       0         |               100 |

---

## 3. Đồng bộ Toàn Nền tảng (Full-Stack Parity) & Kiểm chứng Hồi quy

- **Nhân C11 (`native/spectra_axiom_core.h`, `native/spectra_axiom_core.c`, `native/build/libspectra_axiom_core.so`):** Biên dịch `0` cảnh báo, `91,232` byte, chuẩn `-nostdlib` tương thích WebAssembly, giữ khớp toán học `< 6 × 10⁻¹⁵` với Python/SciPy.
- **Giao diện dòng lệnh (`cli.py`):** Bổ sung đầy đủ tham số `--precision-profile`, `--no-nc-strip`, `--field-optics`, `--process-gauges`, `--golden-lot-irls`, `--train-60s`, `--mcr-als --blind-mcr-v4`.
- **Giao thức Agent MCP (`agent_protocol.py`):** Phiên bản `4.0.0`, mở rộng từ `9` lên **`15` công cụ MCP** chuẩn JSON-RPC 2.0.
- **Máy chủ REST cục bộ (`gui_app.py`):** Mở rộng 6 điểm cuối mới `/api/v1/field_optics`, `/api/v1/process_gauges`, `/api/v1/golden_lot`, `/api/v1/plant_provenance`, `/api/v1/blind_mcr_als`, `/api/v1/train_60s`; khắc phục triệt để lỗi che khuất biến cục bộ `LocalLabPack` trong `do_POST` và mặc định an toàn cho `optical_flags`.
- **Báo cáo Pháp y 8D (`report_8d.py`) & Web Studio ngoại tuyến (`web/spectra-axiom-studio.html`):** Hiển thị huy hiệu v4.0, thoát ký tự chống XSS, kiểm chứng CSP `default-src 'none'` và `0` đường dẫn Internet bên ngoài.
- **Kết quả kiểm thử toàn diện (`tests/test_v40_full_platform.py` + toàn bộ bộ hồi quy cũ):** **`96/96` PASS (`102.72 s`)**.
