# Báo cáo Đột phá Nguyên lý Gốc & 4 Giải đấu A/B — Spectra-Axiom `v1.2.1`

**Ngày hoàn thành:** 2026-12-21  
**Kho mã nguồn:** `togcoder/spectra-axiom` — nhánh `feat/north-star-v2` (PR `#10`)  
**Dữ liệu thực nghiệm:** Toàn bộ `n = 247` phổ FTIR công nghiệp thực tế định dạng Bruker OPUS (`FF DATA`), các tập kiểm chuẩn lô mẫu đa lô, 14 cấu trúc OOD cho giải mã De Novo, ma trận 43 mẫu bóc tách hỗn hợp Stage 5.2, và 4 bộ chuẩn định lượng tuyến tính & bão hòa ánh sáng lạc.

---

## 1. Tóm tắt Điều hành (Executive Summary)

Xuất phát từ cuộc giải phẫu thực nghiệm trên **247 phổ FTIR nhà máy thực tế (`FF DATA`)**, nghiên cứu đã xác định **4 nút thắt vật lý – thống kê gốc rễ** mà các bản vá kinh nghiệm không thể giải quyết triệt để. Với từng nút thắt, chúng tôi xây dựng một **Giải đấu A/B định lượng** đối đầu trực tiếp giữa đường cơ sở (`v1.2.0`) và các phương án cơ học quang phổ cạnh tranh, chấm điểm theo hàm mục tiêu có chế tài nghiêm khắc đối với báo động giả, ảo giác hóa học và rò rỉ mẫu ngoài phân phối (OOD).

Cả **4 nhà vô địch thực nghiệm** đều đã được tích hợp hoàn chỉnh vào mã nguồn sản xuất (`golden_lot.py`, `denovo_physics.py`, `spectroscopic_ontology.py`, `epistemic_engine.py`, `quant_assay.py`), đồng bộ hóa sang trình duyệt WebAssembly/HTML (`web/spectra-axiom-studio.html`) và thư viện gốc C11 (`ABI 10200`), đạt **100% kiểm thử (78/78 PASSED, 0 hồi quy)** và nâng tỷ lệ mẫu đạt kết luận khả dụng (`T3` + `T4`) trên 247 phổ thực tế từ **193/247 (78,1%) lên 208/247 (84,2%, +15 phổ, trung bình 176,69 ms/phổ)**.

| Giải đấu | Chướng ngại vật lý / thống kê | Đường cơ sở `v1.2.0` | Nhà vô địch `v1.2.1` | Điểm `v1.2.0` | Điểm `v1.2.1` | Bước nhảy định lượng cốt lõi |
|---|---|---|---:|---:|---:|---|
| **T1** | Lô chuẩn & phát hiện tạp vết (GLRT) | `Baseline_v120` | `OptC_ExactShift_GLRT` | `-0.50` | **`52.25`** | FPR LOO thực tế `27.3% -> 3.0%`; thu hồi PP 1.0% đạt `100%` |
| **T2** | Giải mã cấu trúc từ nguyên lý gốc (De Novo) | `Baseline_v120_GreedySetCover` | `OptB_Beam_Coupled_FactorGraph` | `66.07` | **`92.78`** | Không ảo giác `9/14 -> 14/14`; mảnh cốt lõi `6/14 -> 13/14`; `9.53 ms` |
| **T3** | Bóc tách hỗn hợp Stage 5.2 & bản thể phổ | `Baseline_v120` | `OptD_HardenedJointTopK` | `55.33` | **`77.36`** | Thu hồi nội bản thể `0.0% -> 71.4%`; `0` ghép nhầm; `0` rò rỉ OOD |
| **T4A** | Chỉ số quy trình công nghiệp theo nền vật liệu | `Baseline_v120` | `OptB_PhysicsMatrixAware` | `47.50` | **`95.50`** | PE giả trên PI/PES `7 -> 0`; PE kết tinh chuẩn `1/4 -> 4/4`; HI giả `37 -> 0`; Epoxy giả `23 -> 0` |
| **T4B** | Hiệu chuẩn định lượng nhỏ-N phi tuyến | `Baseline_Linear_BandRatio` | `OptB_PhysicsRational_AutoLOO` | `71.87` | **`94.51`** | RMSEP kiểm thử `1.813 -> 0.381 wt%`; bề rộng CI 95% `26.75 -> 2.35 wt%` |

![Hình 1: Bảng điểm đối đầu trực tiếp của 4 Giải đấu A/B trên Spectra-Axiom v1.2.1 (T1 Lô chuẩn GLRT, T2 Giải mã De Novo, T3 Bóc tách hỗn hợp Stage 5.2, T4A Chỉ số quy trình và T4B Hiệu chuẩn định lượng phi tuyến).](assets/fig1_ab_tournaments_scoreboard.png)

---

## 2. Chi tiết 4 Giải đấu A/B & Cơ chế Vật lý Vô địch

### 2.1. Giải đấu 1 — Lô chuẩn & Phát hiện Tạp vết (`golden_lot.py`)
- **Bản chất chướng ngại:** Dịch chuyển bước sóng mức dưới điểm ảnh (`±0.2–0.6 cm⁻¹`) tạo ra lưỡng cực đạo hàm bậc nhất (bipolar shift-dipole) tại các sườn đỉnh dốc, khiến bộ phát hiện phần dư không dấu ở `v1.2.0` phát sinh tỷ lệ báo động giả (LOO FPR) lên tới **27,3%** trên dữ liệu nhiều lô thực tế.
- **Công thức chấm điểm:** `Tournament_Score = 30*Real_AUROC_2% + 25*Real_AUROC_5% + 0.20*Real_Rec_2% + 0.15*Real_Rec_5% + 0.10*PP_Rec_0.5% - 1.5*max(0, Real_LOO_FPR_% - 5) - 2.0*max(0, PP_Jitter_FPR_% - 5)`.
- **Cơ chế vô địch (`OptC_ExactShift_GLRT` — 52,25 điểm):** Đăng ký số sóng dưới điểm ảnh bằng `CubicSpline`, chiếu nền đa thức bậc 2 EMSC `[mu, 1, u, u^2]`, lọc khớp Gaussian đa tỷ lệ có dấu (Signed GLRT) kèm cơ chế phủ quyết lưỡng cực dịch sóng, sàn phương sai rung sườn `0.12 cm⁻¹`, hiệu chuẩn LOO cắt tỉa và **Kiểm toán Độ thuần Lô Huấn luyện** (`training_lot_purity_audit`) tự động phát hiện lô mẫu bị nhiễm bẩn lẫn trong tập huấn luyện.

| Phương án | Real LOO FPR (%) | PP Jitter FPR (%) | Real AUROC 2% | Real AUROC 5% | Real Rec 2% (%) | Real Rec 5% (%) | PP Rec 0.5% (%) | PP Rec 1.0% (%) | Điểm giải đấu |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **`OptC_ExactShift_GLRT` (Vô địch)** | **3.0** | **7.5** | **0.7051** | **0.7840** | **34.4** | **37.5** | **40.0** | **100.0** | **52.25** |
| `OptB_LocalTangent` | 6.1 | 0.0 | 0.7715 | 0.7903 | 15.6 | 15.6 | 0.0 | 100.0 | 46.78 |
| `OptA_NoVeto` | 3.0 | 10.0 | 0.7444 | 0.8194 | 25.0 | 25.0 | 40.0 | 100.0 | 45.57 |
| `OptA_SignedEMSC` | 3.0 | 10.0 | 0.7580 | 0.8389 | 25.0 | 25.0 | 20.0 | 100.0 | 44.46 |
| `OptD_ExactShift_DualGLRT_Q` | 9.1 | 7.5 | 0.7024 | 0.7184 | 37.5 | 37.5 | 20.0 | 100.0 | 43.02 |
| `Baseline_v120` | 27.3 | 22.5 | 0.7201 | 0.8285 | 59.4 | 78.1 | 20.0 | 100.0 | -0.50 |

---

### 2.2. Giải đấu 2 — Giải mã Cấu trúc De Novo Nguyên lý Gốc (`denovo_physics.py`)
- **Bản chất chướng ngại:** Thuật toán phủ tập tham lam (Greedy Set-Cover) ở `v1.2.0` không ràng buộc độ rộng bán đỉnh (FWHM) và không phạt độ phức tạp dị nguyên tố, dẫn tới **ảo giác dị nguyên tố ở 5/14 mẫu** (như đoán nhầm F, Si, N trên mạch hydrocarbon/ester) và chỉ trúng `6/14` mảnh chức cốt lõi.
- **Công thức chấm điểm:** `Tournament_Score = 30*Elem_F1 + 30*(Key_Fragment_Hit/14) + 20*(Zero_Hallucination/14) + 0.10*Mean_Peak_% + 0.10*Mean_Energy_%`.
- **Cơ chế vô địch (`OptB_Beam_Coupled_FactorGraph` — 92,78 điểm):** Từ điển mảnh chức có ràng buộc FWHM (`melamine_nh2`, `alkoxysilane_sioc`, `vinyl_fluoride_cf`, `silicate_glass_nbo`, `carboxylic_acid_dimer`, `aryl_ether_ar_o_ar`, `acetal_coc_helical`, `aryl_thioether_cs`, `diaryl_ketone_co`), kết hợp tìm kiếm chùm hai tầng (Beam Search) trên biên độ NNLS liên tục, phạt tối giản MDL dị nguyên tố và cách ly triệt để dưới nhãn `DE_NOVO_HYPOTHESIS_ONLY`.

| Phương án | Element F1 | Không ảo giác | Trúng mảnh cốt lõi | Đỉnh giải thích (%) | Năng lượng giải thích (%) | Thời gian TB (ms) | Điểm giải đấu |
|---|---:|---|---|---:|---:|---:|---:|
| **`OptB_Beam_Coupled_FactorGraph` (Vô địch)** | **0.9857** | **14/14** | **13/14** | **65.9** | **87.7** | **9.53** | **92.78** |
| `OptA_NNLS_FWHM_OMP` | 0.9755 | 14/14 | 12/14 | 63.8 | 85.9 | 5.70 | 89.94 |
| `Baseline_v120_GreedySetCover` | 0.8590 | 9/14 | 6/14 | 66.9 | 79.0 | 32.93 | 66.07 |

---

### 2.3. Giải đấu 3 — Bóc tách Hỗn hợp Stage 5.2 & Chuẩn hóa 50 Nguyên mẫu Phổ (`spectroscopic_ontology.py`, `epistemic_engine.py`)
- **Bản chất chướng ngại:** Trên dữ liệu nhà máy thật, nhiều mẫu đơn chất nội bản thể (Thủy tinh soda-vôi `H5-03`, `Al(OH)3`, `LCP`, `DEHP/DIBP`) bị tụt xuống `T1`/`T2` do dải đỉnh quá hẹp, trong khi phương pháp bóc tách tuần tự Top-1 bỏ sót các cặp hỗn hợp thật (`MBS`, `BA+Epoxy`, `NR+Talc+Silica`). Tuy nhiên, nới lỏng bóc tách đồng thời Top-K thiếu chốt Popperian F1 (`OptB`/`OptC`) lại gây ra `1` ghép hỗn hợp giả trên mẫu tinh khiết và `1` rò rỉ mẫu OOD.
- **Cơ chế vô địch (`OptD_HardenedJointTopK` — 77,36 điểm):** Giữ nguyên bất biến **50 nguyên mẫu / 31 họ vật liệu**, hiệu chuẩn vật lý 5 nguyên mẫu (gồm cả bộ lọc đỉnh kim Al–OH `914 cm⁻¹` sắc nét cho `inorganic_silicate` nhằm bảo toàn tuyệt đối độ tách biên bậc `T4` của `kaolin_clay` mà không ảnh hưởng dải rộng `> 65 cm⁻¹` của thủy tinh soda-vôi), và kích hoạt tầng bóc tách **Stage 5.2C Joint Top-K Beer-Lambert** có chốt neo F1, chặn bóc quá mức trên nền tinh khiết và khóa bảo vệ nhánh T1.

| Phương án | Trục 1 Nội bản thể (%) | Trục 2 Composite thật (%) | Trục 3 Hỗn hợp thật (%) | Trục 4 Độ đặc hiệu tinh khiết (%) | Trục 5 Cách ly OOD (%) | Ghép giả tinh khiết (n) | Rò rỉ OOD (n) | TB (ms) | Điểm giải đấu |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **`OptD_HardenedJointTopK` (Vô địch)** | **71.4** | **80.0** | **50.0** | **100.0** | **100.0** | **0** | **0** | 123.60 | **77.36** |
| `OptA_PhysicsBands_Top1Peel` | 57.1 | 80.0 | 33.3 | 100.0 | 100.0 | 0 | 0 | 109.28 | 69.62 |
| `Baseline_v120` | 0.0 | 80.0 | 33.3 | 100.0 | 100.0 | 0 | 0 | 72.50 | 55.33 |
| `OptB_JointTopK_BeerLambert` | 71.4 | 80.0 | 50.0 | 91.7 | 85.7 | 1 | 1 | 126.52 | 53.55 |
| `OptC_JointTopK_EnergyGate` | 71.4 | 80.0 | 50.0 | 91.7 | 85.7 | 1 | 1 | 120.93 | 53.55 |

---

### 2.4. Giải đấu 4 — Chỉ số Quy trình theo Nền Vật liệu (4A) & Hiệu chuẩn Định lượng Phi tuyến Nhỏ-N (4B) (`quant_assay.py`)
- **Phần 4A (`OptB_PhysicsMatrixAware` — 95,50 vs 47,50 điểm):** Thay so khớp chuỗi con bằng tách từ ranh giới chính xác (triệt tiêu hoàn toàn `7 -> 0` cảnh báo độ kết tinh PE giả trên nhựa `PI`/`PEI`/`PES`), bổ sung cổng kép quang phổ (loại `37 -> 0` chỉ số Hydroxyl giả trên nền không có mạch C–H và `23 -> 0` Epoxy giả), và tính độ kết tinh Zerbi PE (`730/720 cm⁻¹`) trực tiếp trên phổ gốc chưa nội suy qua một đường nền tuyến tính dùng chung (`698–709 / 741–752 cm⁻¹`), đưa tỷ lệ đo chuẩn PE từ `1/4` lên **`4/4`**.
- **Phần 4B (`OptB_PhysicsRational_AutoLOO` — 94,51 vs 71,87 điểm):** Cho đấu tự động theo LOO-CV giữa định luật Beer-Lambert tuyến tính, **phương trình phân thức chính xác cho hỗn hợp nhị phân / bão hòa ánh sáng lạc** `w = c0 + c1*R/(1 + k*R)` (trên lưới 45 điểm `k` an toàn với điều kiện đơn điệu `c1 > 0`), và đa thức bậc 2 đơn điệu, kèm ngưỡng tối giản giảm LOO-RMSEP `>= 15%` và khoảng tin cậy lai 95% `max(Student-t, 1.15*loo_abs_p95)`. Sai số RMSEP trung bình giảm **4,76 lần** (từ `1.813 wt%` xuống **`0.381 wt%`**) và bề rộng khoảng dự báo 95% thu hẹp **11,4 lần** (từ `26.75 wt%` xuống **`2.35 wt%`** với độ phủ thực nghiệm **`98.3%`**).

---

## 3. Kiểm chứng Toàn diện trên 247 Phổ Công nghiệp Thực tế (`FF DATA`)

Chạy đường ống sản xuất hoàn chỉnh `v1.2.1` trên toàn bộ **247 phổ Bruker OPUS thực tế** tốn **44,51 giây** (trung bình **176,69 ms/phổ**, phân vị p95 **233,63 ms/phổ**, 0 lỗi):

| Bậc phán quyết tri thức luận | Đường cơ sở `v1.2.0` (n) | Nhà vô địch `v1.2.1` (n) | Biến thiên (n) |
|---|---:|---:|---:|
| `T4_EXACT_SPECIES` (Định danh chính xác) | 89 | 91 | +2 |
| `T3_POLYMER_FAMILY` (Họ vật liệu) | 77 | 62 | -15 |
| `T3_COMPOSITE_BLEND` (Hỗn hợp / Composite) | 27 | 55 | +28 |
| `T2_CHEMICAL_SUBCLASS` (Phân lớp hóa học) | 37 | 24 | -13 |
| `T1_DE_NOVO_STRUCTURAL_SKETCH` (Phác thảo De Novo) | 17 | 15 | -2 |
| `T0_INACTIVE_OR_NOISE` (Không hoạt IR / Nhiễu) | 0 | 0 | 0 |
| **Tổng mẫu khả dụng (`T3` + `T4`)** | **193 (78,1%)** | **208 (84,2%)** | **+15 (+6,1 điểm %)** |

![Hình 2: Dịch chuyển phân bố 6 bậc phán quyết trên 247 phổ công nghiệp thực tế (Trái) và mức giảm sai số RMSEP hiệu chuẩn định lượng nhỏ-N trên 4 tập tuyến tính & bão hòa ánh sáng lạc (Phải).](assets/fig2_ff247_production_impact.png)

- **Các ca phục hồi công nghiệp nổi bật:**
  - `H5-03_Soda-Lime Slide Glass`: `T1_DE_NOVO_STRUCTURAL_SKETCH -> T4_EXACT_SPECIES` (`inorganic_silicate`).
  - `D009_Aluminum_Hydroxide (Al(OH)3)`: `T2_CHEMICAL_SUBCLASS -> T4_EXACT_SPECIES` (`metal_hydroxide_ath`).
  - `A1-44 / A1-45 / A1-46 LCP (DIC, GORE, KURARAY)`: `T2/T3 -> T4_EXACT_SPECIES` (`lcp_aromatic_polyester`).
  - `B4-03 DEHP/DOP` & `B4-04 DIBP`: `T2/T3 -> T4_EXACT_SPECIES` (`phthalate_plasticizer`).
  - `A1-12_MBS(PMMA+BS)`, `F04-04_DA-829A(BA+Epoxy)`, `B2-01_NR+Talc+Silica`: `T2_CHEMICAL_SUBCLASS -> T3_COMPOSITE_BLEND`.
  - Độ kết tinh PE Zerbi trực tiếp trên `A1-01_PE(Polyethylene).0` đạt **32,3%**, đồng thời triệt tiêu tuyệt đối báo động giả trên `A1-14_m-PPE` và các nền `PI`/`PEI`/`PES`/vô cơ.

---

## 4. Danh mục Tệp Dữ liệu & Biểu đồ Kiểm chứng

- Bảng điểm T1: `spectra_axiom_research/data/t1_golden_lot_tournament.csv`
- Bảng điểm T2: `spectra_axiom_research/data/t2_denovo_tournament.csv`
- Bảng điểm T3: `spectra_axiom_research/data/t3_stage5_peeling_tournament.csv`
- Bảng điểm T4A: `spectra_axiom_research/data/t4a_process_gauges_tournament.csv`
- Bảng điểm T4B: `spectra_axiom_research/data/t4b_quant_calibration_tournament.csv`
- Đối chiếu 247 phổ `FF DATA` trước/sau: `spectra_axiom_research/data/ff247_before_after_v21.csv`
- Hình 1 (300 DPI `.png` + `.svg`): `spectra_axiom_research/assets/fig1_ab_tournaments_scoreboard.png`
- Hình 2 (300 DPI `.png` + `.svg`): `spectra_axiom_research/assets/fig2_ff247_production_impact.png`
- Hồ sơ kiến trúc trong kho Git: `spectra-axiom/debates/015-first-principles-ab-tournaments-v21.md`
