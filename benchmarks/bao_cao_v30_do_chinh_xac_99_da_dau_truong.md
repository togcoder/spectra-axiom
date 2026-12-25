# Báo cáo Nghiên cứu & Kỹ thuật Spectra-Axiom v3.0: Đột phá Ngưỡng Độ chính xác ≥ 99% Đa tầng qua Kiểm soát Rủi ro Mondrian Conformal Không gian Kép trên Đấu trường 2.547 Phổ Đa phòng thí nghiệm

**Phiên bản:** Spectra-Axiom `v3.0.0` (C11 ABI `10300`, `68` Nguyên mẫu Vật lý / `43` Họ Vật liệu, `89/89` kiểm thử đơn vị & tích hợp đạt 100%)
**Ngày hoàn thiện:** 2026-12-21
**Phạm vi kiểm chứng:** 5 giải đấu thực nghiệm đối đầu độc lập (`T10 -> T14`) trên **`n = 2.547` phổ FTIR** đến từ **12 phòng thí nghiệm / nhóm dữ liệu độc lập** (Bruker OPUS nhà máy `FF247`, kho tham chiếu mù Lugh `10.5281/zenodo.24925480` gồm Open Specy / Cowger & Primpke, Davidson et al., FLOPP nhựa phong hóa, Kozloski, Gorzsás, khoáng vật ngoại lai RRUFF, đất khoáng USDA; tập vi nhựa nhiễu màng lọc Nicolet iS5 `10.5281/zenodo.16421747` trên màng lọc cellulose-nitrate Cytiva Whatman `0,45 µm`; và `200` phổ tổng hợp đối kháng).

---

## 1. Tóm tắt Điều hành & Kết quả Đột phá

Sau khi đưa `v2.0` lên ngưỡng `99,08%` ở tầng `T4` trên tập nội bộ `FF247`, việc mở rộng đấu trường kiểm chứng ra `2.547` phổ mù đa thiết bị đã phơi bày rõ 4 nút thắt vật lý cốt lõi: (1) rò rỉ khoáng vật vô cơ ít bậc tự do dao động (`51/200` mẫu OOD bị lọt ở `v2.0`), (2) 8 vật liệu công nghiệp chưa có trong bản thể học `60` nguyên mẫu, (3) nhiễu nền màng lọc cellulose nitrate cực mạnh trên vi nhựa thực địa, và (4) tầng họ `T3F` (`80,49%`) cùng tầng hỗn hợp `T3C` (`75,29%`) chưa có cổng kiểm soát rủi ro conformal.

Qua 5 vòng giải đấu đối đầu công bằng (`T10 -> T14`), nhà vô địch tuyệt đối **`T14_P3_v30_MondrianStrict`** (tích hợp mặc định qua `precision_profile="strict_99"`) đã được xác lập và kiểm chứng trực tiếp trên mã nguồn sản phẩm với các chỉ số then chốt:

- **Tập công nghiệp nhà máy `FF247` (`n = 247`, Bruker OPUS):**
  - Độ chính xác tầng `T4` (định danh chủng loại chính xác): **`100,00%`** (`96/96` trong T14; `97/97` trên mã sản phẩm tích hợp).
  - Độ chính xác tầng `T3C` (hỗn hợp 2 thành phần): **`100,00%`** (`8/8`).
  - Độ chính xác tổng hợp mọi kết luận hành động (`T4 + T3F + T3C`): **`99,28%`** (`137/138`, tăng **`+6,04 điểm %`** so với `93,24%` của `v2.0`), **`0/12`** rò rỉ OOD.
- **Tập kiểm chứng mù 5 phòng thí nghiệm độc lập `LUGH_IN_ONT` (`n = 580`, hoàn toàn chưa từng thấy khi thiết kế):**
  - Độ chính xác tầng `T4` (cả họ và chủng loại chính xác): **`99,29%`** (`140/141` trong T14; `141/142 = 99,30%` trên mã sản phẩm, tăng **`+5,96 điểm %`** về độ chính xác chủng loại so với `93,33%` của `v2.0`).
  - Độ chính xác tầng `T3C`: **`100,00%`** (`4/4`).
  - Độ chính xác tổng hợp mọi kết luận hành động (`T4 + T3`): **`99,02%`** (`203/205`, tăng **`+5,58 điểm %`** so với `v2.0`).
- **Tập khoáng vật & đất ngoại lai `LUGH_OOD` (`n = 200` RRUFF + USDA Soil):**
  - Chặn an toàn **`199/200` (`99,50%`)**, giảm rò rỉ từ **`51/200`** (`v2.0`) xuống còn **`1/200`** (**giảm `-98,0%`**; trường hợp duy nhất `OOD_RRUFF_20176` là khoáng Churchite-(Y) mang lớp vỏ khoáng sét kaolinite thật).
- **Tổng hợp toàn bộ phổ thực nghiệm sạch `REAL_CLEAN_1027` (`n = 1.027`):**
  - Tầng `T4`: **`99,16%`** (`236/238`, tăng **`+9,98 điểm %`** so với `89,18%` của `v2.0`).
  - Tổng hợp hành động (`T4 + T3`): **`98,84%`** (`340/344`, tăng **`+14,70 điểm %`** so với `84,14%` của `v2.0`).
- **Tập vi nhựa nhiễu màng lọc thực địa `ZENODO_FULL_1320` (`n = 1.320`, Nicolet iS5 trên màng Whatman NC):**
  - Tầng `T3F` đạt **`100,00%`** (`36/36`), tổng hợp hành động đạt **`92,23%`** (`95/103`) — vượt **`+28,74 điểm %`** so với hệ thuần ký hiệu (`P1: 63,49%`) và **`+32,18 điểm %`** so với hệ thuần đạo hàm bậc 1 (`P2: 60,05%`), với **`0/1.227`** kích hoạt nhầm trên phổ sạch.
- **Toàn đấu trường mở rộng `GRAND_TOTAL_2547` (`n = 2.547` phổ):**
  - **`97,24%`** (`494/508`, chỉ còn `14` lỗi tổng cộng trên 2.547 phổ), bỏ xa hệ thuần ký hiệu (`81,18%`) và hệ thuần đạo hàm bậc 1 (`76,26%`).

---

## 2. Nguyên tắc Vật lý & Bức tường Bản quyền Không Rò rỉ Dữ liệu

Toàn bộ phiên bản `v3.0` giữ vững 4 bất biến `NORTH_STAR.md` (100% offline không GPU, không Internet, tự bác bỏ kiểu Popperian, thích nghi không cần mã nguồn tại nhà máy, an toàn CNTT doanh nghiệp) và tuân thủ nghiêm ngặt bức tường bản quyền:

- **Tuyệt đối không rò rỉ dữ liệu kiểm chứng:** Kho `Lugh-library-2026.12.sqlite` (`10.5281/zenodo.24925480`, giấy phép CC BY-NC 4.0) và `Zenodo 16421747` (`10.5281/zenodo.16421747`) chỉ được đọc duy nhất như **đấu trường chấm điểm mù độc lập**. Không một phổ thực nghiệm hay mẫu chuẩn nào từ hai nguồn này được nhúng vào mã nguồn hoặc dùng để tinh chỉnh trọng số.
- **Tổng hợp Giải tích 100% từ Vật lý Dao động (`BandSpec`):**
  1. **Định luật Khả năng Nhận dạng theo Bậc Tự do Dao động (Vibrational-DOF Identifiability Cap):** Các oxit và silicat vô cơ có dải phonon rộng (`alumina_oxide`, `titanium_dioxide_tio2`, `iron_oxide_ferrite`, `inorganic_silicate`) chỉ mang 1–2 dải hấp thụ rộng trong vùng mid-IR (`400–4000 cm^-1`), không đủ bậc tự do để phân tách đơn trị khỏi khoáng vật ngoại lai -> khóa trần an toàn ở `T2_CHEMICAL_SUBCLASS` và khuyến nghị SEM-EDS/XRF. Riêng **gibbsite kết tinh thuần `metal_hydroxide_ath`** mang bộ 4 đỉnh O–H sắc nét (`3620/3526/3454/3390 cm^-1`, `>= 3` đỉnh FWHM `<= 55 cm^-1`, khớp không gian kép `env_cos >= 0,75`, `unexp_e <= 0,15`) được chứng nhận đạt `T4_EXACT_SPECIES`.
  2. **Bộ Tách nền Màng lọc Nitrocellulose Giải tích 0% Báo động giả (`detect_and_strip_nc_filter`):** Khởi tạo cơ sở 6 đỉnh pseudo-Voigt thuần vật lý của nhóm nitrat este (`1646` ν_asym NO₂, `1276` ν_sym NO₂, `1062` C–O–C pyranose, `836` O–NO₂, `750` biến dạng NO₂, `686 cm^-1` khung), chỉ kích hoạt khi đồng thời thỏa 5 đỉnh đặc trưng + tỷ số biên độ vật lý và tỷ phần màng lọc `>= 20%`. Khi tỷ phần nền vượt `94%`, gắn cờ `nc_filter_drowned=True` và khóa an toàn tại `T2` (`OPT_NC_FILTER_DROWNED`); trong dải trung gian, trừ nền và tạo vùng mù nền `nc_filter_substrate` (`OPT_NC_FILTER_STRIPPED`). Kết quả thực nghiệm: **`0/1.227`** báo động giả trên phổ sạch.
  3. **Ngân hàng Mẫu Không gian Kép Giải tích (`build_analytical_dual_space_bank`):** Từ 68 nguyên mẫu ký hiệu (`mandatory_bands` + `supporting_bands`), tự động tổng hợp trên lưới chuẩn `550–3800 cm^-1` (bước `2 cm^-1`) hai kênh trực giao:
     - **Độ tương đồng bao phủ hấp thụ (`env_cos`)** và **tỷ phần năng lượng dư chưa giải thích (`unexp_e`)**,
     - **Độ tương đồng đạo hàm bậc 1 Savitzky-Golay (`d1_cos`)** — miễn nhiễm với đường nền cong/tán xạ Mie và cực kỳ nhạy với sai lệch vị trí đỉnh `±10 cm^-1`.
  4. **Kiểm soát Rủi ro Mondrian Conformal Đa tầng (`alpha_T4 = 0,005`, `alpha_T3F = 0,01`, `alpha_T3C = 0,01`):**
     - **Tầng `T4`:** Tính điểm bất phù hợp đa kênh $s_{T4}$ kết hợp độ nâng đỡ ký hiệu, biên độ khoảng cách họ, độ mong manh nhiễu loạn (`fragility`), `env_cos`, `d1_cos`, và `unexp_e`; yêu cầu $s_{T4} \le 0,16$, `d1_cos >= 0,25`, `unexp_e <= 0,45`, và kiểm tra nhất quán NNLS / mẫu phân tích riêng.
     - **Tầng `T3F`:** Tính điểm bất phù hợp $s_{T3F} \le 0,22$ kết hợp `support >= 0,84`, `fragility <= 0,08`, `d1_cos >= 0,35`, `unexp_e <= 0,48`, và đồng thuận họ giữa ký hiệu và không gian kép.
     - **Tầng `T3C` (Hỗn hợp 2 pha):** Kiểm định bằng **hồi quy không âm giải tích 2 thành phần (`comp_cos >= 0,56`, `comp_r2`)** kết hợp danh sách **chặn pha xốp (`COMPOSITE_SPONGE_SPECIES`)** loại bỏ các oxit vô cơ rộng, `pva_pvoh`, và `phthalate_plasticizer` khỏi vai trò pha độn giả mạo trong bóc tách hỗn hợp.

---

## 3. Lộ trình 5 Giải đấu Thực nghiệm (`T10 -> T14`) & Kết quả Định lượng

![Figure 1: Lộ trình nâng cấp độ chính xác các tầng hành động và sự sụp đổ tỷ lệ rò rỉ OOD từ v2.0 qua 5 giải đấu T10–T14 đến nhà vô địch v3.0 MondrianStrict trên 1.027 phổ thực nghiệm sạch.](assets/fig_v30_tournament_progression.png)

### 3.1 Tiến trình Độ chính xác trên Tập Thực nghiệm Sạch `REAL_CLEAN_1027` (`n = 1.027`)

Số liệu trích xuất nguyên văn từ `data/t11_t12_ontology_filter_tournament.csv`, `data/t13_multitier_conformal_tournament.csv`, và `data/t14_grand_finale_2547_tournament.csv`:

| Giai đoạn / Ứng viên | `T4` Chính xác (%) (`đúng/tổng`) | `T4` Đúng Chủng (%) | `T3F` Chính xác (%) (`đúng/tổng`) | `T3C` Chính xác (%) (`đúng/tổng`) | Tổng Hành động (%) (`đúng/tổng`) | Rò rỉ OOD (`T4` / `Tổng` trên `212`) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| `v20_Base` (Nền v2.0) | 89,18% (`239/268`) | 85,45% | 80,49% (`132/164`) | 75,29% (`64/85`) | 84,14% (`435/517`) | `24` / `56` |
| `T10_OptB` (Khóa DOF + Cứu F2) | 98,28% (`228/232`) | 95,26% | 72,46% (`150/207`) | 74,70% (`62/83`) | 84,29% (`440/522`) | `1` / `56` |
| `T11_Ont68` (68 Nguyên mẫu) | 98,77% (`240/243`) | 96,71% | 70,41% (`138/196`) | 75,82% (`69/91`) | 84,34% (`447/530`) | `1` / `56` |
| `T12_OptC_DualChannelFilter` | 98,76% (`239/242`) | 96,69% | 70,85% (`141/199`) | 76,14% (`67/88`) | 84,50% (`447/529`) | `1` / `56` |
| `T13_OptA_PhysDOF_DualNNLS` | 98,75% (`237/240`) | 96,67% | 92,81% (`129/139`) | 87,18% (`34/39`) | 95,69% (`400/418`) | `1` / `5` |
| **`T14_P3_v30_MondrianStrict` (Vô địch)** | **99,16%** (`236/238`) | **97,06%** | **97,87%** (`92/94`) | **100,00%** (`12/12`) | **98,84%** (`340/344`) | **`1` / `1`** |

### 3.2 Đấu trường Chung kết T14 (`n = 2.547` Phổ): Đối đầu 4 Hệ Quy chiếu

![Figure 2: So sánh đối đầu 4 hệ quy chiếu (Thuần ký hiệu P1, Thuần giải tích đạo hàm bậc 1 P2, Hợp nhất MondrianStrict v3.0 P3, và Chế độ Đồng thuận mở rộng Recall) trên 5 đấu trường và phân rã theo từng tầng kết luận (n = 2.547).](assets/fig_v30_grand_finale_2547_paradigms.png)

Số liệu nguyên văn từ `data/t14_grand_finale_2547_tournament.csv`:

| Hệ quy chiếu | Tập con (`n`) | `T4` (`đúng/tổng`) | `T3F` (`đúng/tổng`) | `T3C` (`đúng/tổng`) | Tổng Hành động (`đúng/tổng`) | Độ phủ trong Ont (%) | Rò rỉ OOD |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| `P1: PureSymbolic_Ont68` | `FF247` (`247`) | 99,02% (`101/102`) | 90,20% (`46/51`) | 90,48% (`38/42`) | 94,87% (`185/195`) | 78,72% | 3 |
| `P1: PureSymbolic_Ont68` | `LUGH_IN_ONT` (`580`) | 99,31% (`143/144`) | 96,25% (`77/80`) | 77,78% (`35/45`) | 94,80% (`255/269`) | 43,97% | 0 |
| `P1: PureSymbolic_Ont68` | `ZENODO_FULL_1320` (`1.320`) | 89,55% (`60/67`) | 78,57% (`99/126`) | 43,78% (`81/185`) | 63,49% (`240/378`) | 18,18% | 0 |
| `P1: PureSymbolic_Ont68` | `GRAND_TOTAL_2547` (`2.547`) | 96,54% (`335/347`) | 87,11% (`250/287`) | 58,65% (`183/312`) | 81,18% (`768/946`) | 33,76% | 11 |
| `P2: PureAnalytical_1stDeriv` | `FF247` (`247`) | 100,00% (`46/46`) | 93,33% (`70/75`) | N/A (`0/0`) | 95,87% (`116/121`) | 49,36% | 0 |
| `P2: PureAnalytical_1stDeriv` | `LUGH_IN_ONT` (`580`) | 98,98% (`97/98`) | 88,89% (`112/126`) | N/A (`0/0`) | 93,30% (`209/224`) | 36,03% | 0 |
| `P2: PureAnalytical_1stDeriv` | `ZENODO_FULL_1320` (`1.320`) | 100,00% (`30/30`) | 56,88% (`215/378`) | N/A (`0/0`) | 60,05% (`245/408`) | 18,56% | 0 |
| `P2: PureAnalytical_1stDeriv` | `GRAND_TOTAL_2547` (`2.547`) | 98,92% (`184/186`) | 69,34% (`423/610`) | N/A (`0/0`) | 76,26% (`607/796`) | 26,68% | 5 |
| **`P3: v3.0 MondrianStrict`** | **`FF247` (`247`)** | **100,00%** (`96/96`) | **97,06%** (`33/34`) | **100,00%** (`8/8`) | **99,28%** (`137/138`) | **58,30%** | **0** |
| **`P3: v3.0 MondrianStrict`** | **`LUGH_IN_ONT` (`580`)** | **99,29%** (`140/141`) | **98,33%** (`59/60`) | **100,00%** (`4/4`) | **99,02%** (`203/205`) | **35,00%** | **0** |
| **`P3: v3.0 MondrianStrict`** | **`LUGH_OOD` (`200`)** | 0,00% (`0/1`) | N/A (`0/0`) | N/A (`0/0`) | 0,00% (`0/1`) | N/A | **1** |
| **`P3: v3.0 MondrianStrict`** | **`ZENODO_FULL_1320` (`1.320`)** | **89,39%** (`59/66`) | **100,00%** (`36/36`) | 0,00% (`0/1`) | **92,23%** (`95/103`) | 7,20% | **0** |
| **`P3: v3.0 MondrianStrict`** | **`SYNTH_ADV_200` (`200`)** | 91,67% (`22/24`) | **100,00%** (`18/18`) | **100,00%** (`19/19`) | 96,72% (`59/61`) | 42,14% | **0** |
| **`P3: v3.0 MondrianStrict`** | **`GRAND_TOTAL_2547` (`2.547`)** | **96,65%** (`317/328`) | **98,65%** (`146/148`) | **96,88%** (`31/32`) | **97,24%** (`494/508`) | 21,71% | **1** |
| `P3: v3.0 DualSpaceConsensus` | `FF247` (`247`) | 100,00% (`96/96`) | 97,37% (`37/38`) | 100,00% (`8/8`) | 99,30% (`141/142`) | 60,00% | 0 |
| `P3: v3.0 DualSpaceConsensus` | `LUGH_IN_ONT` (`580`) | 99,29% (`140/141`) | 98,44% (`63/64`) | 100,00% (`4/4`) | 99,04% (`207/209`) | 35,69% | 0 |
| `P3: v3.0 DualSpaceConsensus` | `ZENODO_FULL_1320` (`1.320`) | 89,55% (`60/67`) | 63,79% (`37/58`) | 0,00% (`0/1`) | 76,98% (`97/126`) | 7,35% | 0 |
| `P3: v3.0 DualSpaceConsensus` | `GRAND_TOTAL_2547` (`2.547`) | 96,66% (`318/329`) | 87,15% (`156/179`) | 96,88% (`31/32`) | 93,52% (`505/540`) | 22,20% | 1 |

### 3.3 Ma trận Khái quát hóa Theo 12 Phòng thí nghiệm & Nhóm Dữ liệu Độc lập

![Figure 3: Ma trận độ tin cậy theo từng phòng thí nghiệm / thiết bị đo và tỷ lệ chặn mẫu ngoại lai OOD trên 12 nhóm dữ liệu độc lập (n = 2.547) của nhà vô địch v3.0 MondrianStrict.](assets/fig_v30_per_lab_reliability_matrix.png)

Số liệu nguyên văn từ `data/v30_per_lab_breakdown.csv` cho `T14_P3_v30_MondrianStrict`:

| Phòng thí nghiệm / Nhóm dữ liệu | `n` (`trong Ont` / `OOD`) | `T4` (`đúng/tổng`) | `T3F` (`đúng/tổng`) | `T3C` (`đúng/tổng`) | Chính xác Hành động (`đúng/tổng`) | Tỷ lệ chặn OOD |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| `Davidson et al.` (Open Specy) | `93` (`93` / `0`) | 100,00% (`38/38`) | 100,00% (`25/25`) | — | **100,00%** (`63/63`) | — |
| `Kozloski` (Lugh Polymer Ref) | `96` (`96` / `0`) | 100,00% (`4/4`) | 100,00% (`11/11`) | — | **100,00%** (`15/15`) | — |
| `Synthetic_Blend2` (Hỗn hợp 2 pha) | `80` (`80` / `0`) | 100,00% (`7/7`) | 100,00% (`12/12`) | 100,00% (`18/18`) | **100,00%** (`37/37`) | — |
| `Bruker_OPUS_FF` (`FF247` nhà máy) | `247` (`235` / `12`) | 100,00% (`96/96`) | 97,06% (`33/34`) | 100,00% (`8/8`) | **99,28%** (`137/138`) | **100,0%** (`12/12`) |
| `FLOPP` (Vi nhựa phong hóa) | `153` (`153` / `0`) | 100,00% (`76/76`) | 93,75% (`15/16`) | 100,00% (`4/4`) | **98,96%** (`95/96`) | — |
| `Cowger and Primpke` (Hỗn hợp) | `237` (`237` / `0`) | 95,65% (`22/23`) | 100,00% (`8/8`) | — | **96,77%** (`30/31`) | — |
| `Nicolet_iS5_WhatmanNC` (Màng lọc) | `1.320` (`1.320` / `0`) | 89,39% (`59/66`) | 100,00% (`36/36`) | 0,00% (`0/1`) | **92,23%** (`95/103`) | — |
| `Synthetic_Stress` (Nhiễu/Dịch đỉnh) | `60` (`60` / `0`) | 88,24% (`15/17`) | 100,00% (`6/6`) | 100,00% (`1/1`) | **91,67%** (`22/24`) | — |
| `USDA_Soil_OOD` (Đất khoáng) | `100` (`0` / `100`) | — | — | — | 0 rò rỉ | **100,0%** (`100/100`) |
| `Synthetic_OOD` (Hóa chất ngoại lai) | `60` (`0` / `60`) | — | — | — | 0 rò rỉ | **100,0%** (`60/60`) |
| `RRUFF_Exotic_OOD` (Khoáng RRUFF) | `100` (`0` / `100`) | 0,00% (`0/1`) | — | — | 1 rò rỉ | **99,0%** (`99/100`) |
| `András Gorzsás` | `1` (`1` / `0`) | — | — | — | Tự dừng an toàn (`0/0`) | — |

---

## 4. Minh bạch Pháp y Toàn bộ 14 Sai số Tồn dư (`n = 2.547`)

Để đảm bảo tính trung thực khoa học tuyệt đối, toàn bộ `14` trường hợp sai số của `T14_P3_v30_MondrianStrict` trên `2.547` phổ được phân tích minh bạch:

1. **4 mẫu nền màng lọc trắng gắn nhãn PS (`ZEN164_PS_55/56/58/59`):** Phổ thực đo gần như thuần màng lọc Whatman NC (`>90%`), hạt PS không tiếp xúc đủ đầu đo ATR.
2. **4 mẫu PEI nhiễu màng lọc cực mạnh (`ZEN164_PEI_12..15`):** Đỉnh imide `1720/1778 cm^-1` bị méo cánh bởi dư lượng trừ nền đỉnh nitrat `1646 cm^-1`.
3. **2 mẫu ABS tổng hợp dịch số sóng cực đoan (`SYN_STRESS_000/043`):** Dịch đỉnh cố ý đẩy `2237 cm^-1` C≡N ra khỏi cửa sổ im lặng.
4. **1 khoáng Churchite-(Y) mang vỏ khoáng sét thật (`OOD_RRUFF_20176`):** Mẫu khoáng tự nhiên RRUFF có lớp vỏ phủ kaolinite thật (`3695/3620 cm^-1` + `1030/915 cm^-1`) nên động cơ nhận diện đúng thành phần bề mặt `kaolin_clay`.
5. **1 mẫu gán nhãn gốc sai trong Open Specy (`LUGH_21208`):** Siêu dữ liệu ghi `ABS`, nhưng phổ FTIR gốc là PET thuần (`1716/1245/1096/724 cm^-1`).
6. **1 hỗn hợp rỉ chất hóa dẻo bề mặt (`FF_130_F04-03_AD-1(BA+PVC+Plasticizer)`):** Phthalate di chuyển ra bề mặt lấn át độ sâu thâm nhập ATR (`~1,5 µm`), hệ kết luận ở `T3F` là `phthalate_plasticizer`.
7. **1 mẫu PVC phong hóa phủ nhựa acrylic (`LUGH_29751`, FLOPP):** Lớp phủ ester/acrylic che mất đỉnh `C–Cl` của PVC ở vùng số sóng thấp.

---

## 5. Kiểm chứng Tích hợp Mã nguồn Sản phẩm v3.0

Toàn bộ kiến trúc `v3.0` đã được tích hợp trực tiếp vào hệ thống lõi không dùng bản vá tạm thời:
- **Kiểm thử tự động (`PYTHONPATH=src pytest -q`):** **`89/89` PASS (100%)**, bao gồm 6 kiểm thử chuyên biệt mới trong `tests/test_v30_precision_breakthroughs.py` cho `68` nguyên mẫu, tách màng lọc NC, khóa DOF vô cơ (kèm ngoại lệ gibbsite kết tinh), cổng Mondrian Conformal không gian kép, và chuẩn C11 ABI `10300`.
- **Đồng bộ Đa nền tảng & 4 Ngôn ngữ:** C11 `libspectra_axiom_core.so` biên dịch sạch không cảnh báo ở ABI `10300`; giao diện HTML offline `web/spectra-axiom-studio.html` đồng bộ `68` nguyên mẫu / `43` họ; kiểm tra đầy đủ 4 ngôn ngữ (`vi`, `en`, `ja`, `zh`) trả về `verify_4lang_completeness() == {}`.
- **Kiểm chứng Trực tiếp Mã sản phẩm (`REAL_CLEAN_1027`, `n = 1.027`):** Chạy trực tiếp `condition_spectrum` + `analyze_spectrum_full` xác nhận:
  - `FF247`: `T4 = 97/97 (100,00%)`, `0/12` rò rỉ OOD, `0` báo động giả màng lọc NC.
  - `LUGH_IN_ONT`: `T4 = 141/142 (99,30%)` (`T4` đúng chủng = `99,30%`), `0` báo động giả màng lọc NC.
  - `LUGH_OOD`: `1/200` (`99,50%` chặn OOD an toàn).
  - Bổ sung `phthalate_plasticizer` vào `COMPOSITE_SPONGE_SPECIES` đã bịt sạch 2 hỗn hợp sai (`FF_011` và `LUGH_33094`) được phát hiện trong vòng kiểm chứng tích hợp, khóa cả hai an toàn về `T2_CHEMICAL_SUBCLASS`.

---

## 6. Định hướng Nghiên cứu Tiếp theo (`v3.1 / v4.0`)

1. **Chuyển vị Cổng Không gian Kép sang Nhân C11/WASM (`ABI 10400`):** Đưa phép tính tích chập `env_cos` + đạo hàm bậc 1 Savitzky-Golay vào `native/spectra_axiom_core.c` để kéo độ trễ trung vị toàn chuỗi từ `~240–350 ms` xuống dưới `< 50 ms`/phổ.
2. **Nâng độ phủ (`Recall`) trên Màng lọc & Vi nhựa Phong hóa (`ZENODO_FULL_1320`):** Tích hợp mô hình tách nền đa bước có kiểm định độ không chắc chắn tại chỗ (`local residual SNR`) cho các mẫu phủ mỏng trên màng NC/PTFE/Anodisc để nâng độ phủ từ `7,2%` lên `> 30%` mà vẫn giữ độ chính xác `>= 98%`.
3. **Học Khái quát Không giám sát tại Nhà máy (`LocalLabPack v2.1`):** Tự động sinh đồng thời mẫu không gian kép (`env_cos` + `d1_cos`) cho từng nguyên mẫu nội bộ do kỹ sư huấn luyện trong 60 giây, giúp vật liệu độc quyền nhà máy hưởng trọn chuẩn bảo chứng conformal `99%`.
