# Báo Cáo Nghiên Cứu Khoa Học — Spectra-Axiom Vòng 2 (`round2/base`)

- **Kho mã nguồn:** `https://github.com/togcoder/spectra-axiom`
- **Nhánh gốc (`base`):** `origin/round2/base` (`6dc1db27f1653029d024b35b518be174988e8299`)
- **Nhánh khóa đấu trường (`locked-arena`):** `origin/bench/locked-arena` (`6abce581a52db061d9f5d5babd977ae1a57623b0`)
- **Kiến trúc đa tác nhân (Bắt buộc — Đã thực thi thực tế):**
  - **4 Agent `TRINH SÁT` (chỉ tìm và đọc, 4 cụm ngành độc lập):** Cụm A (Khối phổ, NIR/Raman, quang học ATR, hóa lượng học), Cụm B (Nhận dạng mở/OOD, dự báo bảo giác phân cấp, dấu vân tay âm thanh 1D), Cụm C (Viễn thám siêu phổ, thiên văn học, địa chất hành tinh, bảo tồn nghệ thuật, pháp y, tái chế dệt may), Cụm D (Kiểm toán giấy phép thương mại kho phổ FTIR mở).
  - **3 Agent `THỢ` (1 thợ/đích, không sửa chung tệp):** Thợ 1 (`round2/app`), Thợ 2 (`round2/identify`), Thợ 3 (`round2/mix`).
  - **1 Agent `KIỂM TRA` độc lập (ZERO PRODUCT CODE):** Clone mới hoàn toàn từ GitHub vào ext4 độc lập, tự chạy lại mọi con số và đọc từng dòng diff để chống gian lận. Chỉ Agent KIỂM TRA được quyền ký `"đạt"`.

---

## 1. Tóm Tắt Điều Hành & Phán Quyết Độc Lập Của Agent KIỂM TRA

| Đích | Nhánh GitHub | Commit Đã Kiểm Toán | Kết Quả DEV Chính (`--engine axiom`, Seeds 1–3) | Phán Quyết Agent KIỂM TRA |
|---|---|---|---|---|
| **Đích 0 — Nghiên cứu mở** | `round2/research` | Chuẩn bị đẩy từ `6dc1db2` (`round2_sources_unified.md`) | 13 nhóm ngành, >130 nguồn kiểm toán; 7 cơ chế ngoài IR thử nghiệm Stage B/C (5 giữ lại, 4 đã loại) | Đầy đủ sổ nguồn `SOURCES.md`, `0 B` diff tệp khóa |
| **Đích 1 — Nối phần mềm & Thư viện thương mại** | `origin/round2/app` | `32dfe6ff2762a99b3f04194ad6ee9b71d0d5c640` | `read 16/16`; `quant 0.74/0.32/0.70/0.52`; DEV `identify` lệch `0.00` đến `-0.30 pt` (`<= 0.5 pt`); CLI lạnh offline `0.88–1.09 s < 3.0 s` (`SCIPY=[]`); `analyze_spectrum_full` `144.8 ms` (`< 250 ms`); `510` phổ `CC-BY-4.0`; **`164/164` pytest** | **`đạt`** |
| **Đích 2 — Nhận diện lab chưa thấy & OOD** | `origin/round2/identify` | `df3ecec7862c60224c905c1c89eabc5d26f6ec42` | **9/9 cổng DEV:** Clean s1–s3 **`STAGE 3/3`** (`right 97.0–97.7%`, `boot 93.7–95.8%`, `OOD 0/75`, `gicquel 91–94%`); `--stress` s1–s3 **`STAGE 3/3`** (`sụt ans <= 0.4 pp`, `OOD 0/75`, `gicquel 90–93%`); `--cut` s1–s3 **`KIT GATE passed`** (`right 93.2–96.7%`, `ans 45.3–46.4%`, `OOD 0–1/75`); `v5_identify.py` giảm `-435` dòng; **`164/164` pytest** | **`đạt`** |
| **Đích 3 — Vải pha** | `origin/round2/mix` | `c4a3b415c81c121916be9dec611c9b57524f5ae0` | `both_found_30plus 33% of 6` (`tf087` 6/6); `pure_right 85–86% >= 75%` (`+14..16 pp`); `invented 0% <= 5%`; `tf007` tăng `2/6 -> 6/6`; **trần vật lý ATR trên 64 vải lẻ DEV được chứng minh độc lập = `2/6 = 33.3%`**; `0` hồi quy `identify`; **`170/170` pytest** | **`chưa đạt cổng mix trên DEV (hiện 33%, cần >= 40%)`** *(đạt trần vật lý ATR `33.3%`)* |

> **Lưu ý trung thực theo quy tắc:** Đích 3 **`chưa đạt, hiện 33%, cần >= 40%`** nên tuyệt đối không ghi "hoàn thành" cho toàn bộ chiến dịch hay Đích 3. Báo cáo trần vật lý kèm số liệu kiểm chứng độc lập là kết quả khoa học hợp lệ theo `bench/ROUND2.md` §3.

---

## 2. Đích 0 — Nghiên Cứu Mở Liên Ngành (`round2/research`)

Bốn Agent `TRINH SÁT` đã tìm kiếm và mở đọc thật trên **13 nhóm ngành** (xem danh mục chi tiết trong `@spectra_axiom_research/round2_sources_unified.md`): Khối phổ (Mass Spectrometry), NIR/Raman & truyền hiệu chuẩn, Hóa lượng học một lớp & tách phổ, Thị giác máy tính/OOD mở, Thống kê bảo giác phân cấp, Dấu vân tay âm thanh 1D (MIR), Viễn thám siêu phổ, Thiên văn học phổ, Địa chất hành tinh (Tetracorder), Bảo tồn di sản, Pháp y sợi dệt, Tái chế nhựa/vải ATR-FTIR, và Kho dữ liệu FTIR mở cấp phép thương mại.

### Tổng Hợp Giả Thuyết Stage B/C (`giữ lại` vs `đã loại`)

| Ý tưởng / Công tắc `SPECTRA_AXIOM_OFF` | Nhánh / Commit | Ngoài IR? | Nguồn gốc ngành | Kết luận | Tác động kiểm chứng độc lập (DEV Seeds 1–3, `--engine axiom`) |
|---|---|---|---|---|---|
| `prune_single_lab_rules` | `round2/identify` (`c08aaf5`) | Không (vệ sinh quy tắc) | Kiểm toán LOLO | **Giữ lại** | Cắt 493 dòng quy tắc 1-lab; tắt gây sụt Clean `right -4.2 pp`, `gicquel -> 78%`, OOD `0 -> 6/75` (`STAGE 3 -> 0`) |
| `ric_emsc` | `round2/identify` (`6d86bbb`) | Bán phần (Raman RIC + quang học) | Raman RIC (`Zhao 2017`) + EMSC (`Solheim 2022`) + ATR KK (`Mendoza-Galván 2025`, `Rowe 2017`) | **Giữ lại** | Tắt làm sụt Clean `common -5.5 pp`, `--stress right -2.2 pp` (`STAGE 3 -> 0`), `--cut right -3.3 pp` |
| `spectral_entropy` | `round2/identify` (`7dcc6eb`) | **Có (Ngoài IR #1)** | Khối phổ (`Li 2021`, `MSEntropy`) + `μIDENT` (`Renner 2017`) | **Giữ lại** *(kèm lưu ý)* | Ghép cặp `--cut ON − OFF`: `+0.8/+1.1/+0.8 pp` right & `+2.2/+1.4/+1.9 pp` boot trên 3/3 seeds (`primpke +3..+6 pp`); `0.0 pp` trên Clean; nhỏ hơn dao động không ghép cặp 3 seeds của `--cut` (`3.5 pp`) |
| `vim_residual_ood` | `round2/identify` (`e83c764`) | **Có (Ngoài IR #2)** | Thị giác máy tính OOD (`ViM`, `D-KNN`, `CORE`) + Hóa lượng học (`DD-SIMCA`) | **Giữ lại** | Tắt làm sụt Clean & `--stress common -6.4 pp` (`STAGE 3 -> 2` cả 3 seeds) và rò OOD `--stress` (`0 -> 1/75`) |
| `cut_climb_rlap` | `round2/identify` (`53c304d`) | **Có (Ngoài IR #3)** | Thiên văn (`SNID rlap`) + Bảo giác phân cấp (`CRSVP`, `HSC Climbing`) | **Giữ lại** | Nâng DEV `--cut` từ `83.9% right / 4–7/75 OOD` (`FAIL`) lên **`93.2–96.7% right / 0–1/75 OOD` (`KIT GATE passed` 3/3 seeds)** |
| `peak_constellation` | `round2/identify` (`564c27c`) | **Có (Ngoài IR #4)** | Dấu vân tay âm thanh (`audfprint` MIT, `dejavu` MIT, `SpectroMap` khái niệm độ nổi) | **Giữ lại** | Nâng Clean `common +5.8 pp` và `--stress common +6.1 pp`, mở khóa **`STAGE 3/3`** trên cả 6 lượt Clean & `--stress` |
| `equal_lab_conformal` | `round2/identify` *(không commit)* | **Có (Ngoài IR #5)** | Thống kê (`Dunn/Wasserman/Ramdas 2018`) + CV (`Lowe NNR`) | **`đã loại`** | Kiểm tra 7-lab LOLO thật (seeds 1–3): không vượt dao động seed (`tau=0.00` hoặc giảm `ans`/`common` 6–30 pp, `STAGE 3/3/3 -> 2/2/3`). Đã gỡ hoàn toàn. |
| `mix_pure_fallback` | `round2/mix` (`2170d11`) | Không (vật lý OOD) | Cổng phủ quyết vật lý 6 điều kiện | **Giữ lại** | Nâng `pure_right` từ `70–71%` lên **`85–86% >= 75%`**, giữ `invented = 0%`, tăng `identify +1.9..+2.5 pp` (`+0` OOD) |
| `mix_tetracorder_btem` | `round2/mix` (`ad3ef04`) | **Có (Ngoài IR #6)** | Địa chất hành tinh (`Tetracorder` `Clark 2024`) + Hóa lượng học (`BTEM`) + Tái chế (`Cura 2021`) | **Giữ lại** | Nâng `tf007` (`polyamide+pu`) từ `2/6` lên **`6/6` nửa mẫu** (3/3 seeds), `0/330` báo giả trên vải tinh khiết |
| `mix_cross_group_physics` | `round2/mix` (`e73ad53`) | Không (vật lý nhóm chức) | Bảo toàn nhóm chức hỗn hợp hữu cơ | **Giữ lại** *(kèm lưu ý)* | Tăng độ nhạy hỗn hợp đa nhóm tổng hợp (`cellulose+pu @50%: 12% -> 75%`, `0%` FAR); **`0/192` khác biệt trên vải DEV** |
| `mix_osp_ace` (M1) | `round2/mix` *(không commit)* | **Có (Ngoài IR #7)** | Viễn thám siêu phổ (`OSP`, `ACE/CFAR-ASD`) | **`đã loại`** | Lệch không gian con khác lab: `0/6` trên `tf007` & `tf087`, đỉnh giả trên `tf001_acetate` (`0.618`). Đã gỡ. |
| `mix_elmm_mesma` (M2) | `round2/mix` *(không commit)* | **Có (Ngoài IR #8)** | Viễn thám (`MESMA`, `ELMM`, `2LMM`) | **`đã loại`** | SNR trên `tf007` kém M3 4 lần, bỏ sót `tf087` (`0/6`), báo giả `tf085` (`3/6`). Đã gỡ. |
| `mix_rev_entropy` (M4) | `round2/mix` *(không commit)* | **Có (Ngoài IR #9)** | Khối phổ (`Li 2021`, `An 2024` reverse entropy) | **`đã loại`** | Phần dư chéo lab làm bão hòa vải đối chứng (`q95 = 0.90–0.95`), `0/6` trên `tf087`/`tf093`/`tf005`. Đã gỡ. |

---

## 3. Đích 1 — Nối Động Cơ Mới Vào Phần Mềm & Thư Viện Thương Mại (`origin/round2/app` @ `32dfe6f`) — Phán Quyết: **`đạt`**

### 3.1 Kiến Trúc & Lịch Sử Khắc Phục Độ Trễ
- Chuỗi 5 commit trên `origin/round2/base` (`6dc1db2`): `9c04a1a` (thư viện `library.py` + `shippable_library.npz` `510` phổ `CC-BY-4.0` từ 15 nguồn Zenodo + `docs/LIBRARY.md`), `bf8c741` (nối `v5_identify` & `v5_mix` vào `analyze_spectrum_full`, `cli.py`, `gui_app.py`), `42e43b0` (kiểm thử Target 1), `4196d4e` (CLI lạnh zero-SciPy `< 1.1 s` + quy tắc hỗn hợp vật lý 4 tiêu chí), và `32dfe6f` (khắc phục hoàn toàn lỗi trả về lần 1 về độ trễ).
- **Lịch sử kiểm toán minh bạch:** Lần kiểm tra 1 tại `4196d4e` bị Agent KIỂM TRA **`TRẢ VỀ`** do `analyze_spectrum_full(sp_pc)` đạt `339.66 ms` (`295–300 ms` trong pytest > ngưỡng `250.0 ms`). Bản vá `32dfe6f` (dispatch SciPy qua `sys.modules.get` không import + vector hóa `_fast_dsp.py` + chuẩn bị truy vấn 1 lần `_identify_v5_with_prepared` + `bisect`/prefix-sum trong `epistemic_engine.py`) hạ độ trễ xuống **`144.82 ms`** (không SciPy, max `152.02 ms`) và **`121.58 ms`** (có SciPy, max `126.50 ms`), vượt qua **`3/3` lần chạy liên tiếp `test_v30_precision_breakthroughs.py`** và toàn bộ **`164/164` pytest (`53.72 s`)**.

### 3.2 Báo Cáo Kép DEV (`--engine axiom`): Thư Viện Đầy Đủ vs Chỉ Thư Viện Thương Mại Đóng Gói (`510` Phổ `CC-BY-4.0`)

| Chế độ DEV (`origin/round2/app` @ `32dfe6f`) | Engine / Thư viện | Answered | Right When Answered | Lab Boot Low | Right Overall | Balanced | Cov@95% | OOD Named | Chênh vs `v5_identify` |
|---|---|---:|---:|---:|---:|---:|---:|---:|---|
| Clean seed 1 (`n=520`) | `axiom` (full arena `lib`) | 78.7% | 91.7% | 80.5% | 72.1% | 61.3% | 43.1% | 6/75 | **`0.00 / 0.00 pt`** |
| Clean seed 2 (`n=519`) | `axiom` (full arena `lib`) | 77.8% | 91.3% | 79.0% | 71.1% | 59.3% | 49.1% | 6/75 | **`0.00 / 0.00 pt`** |
| Clean seed 3 (`n=519`) | `axiom` (full arena `lib`) | 77.5% | 91.5% | 79.8% | 70.9% | 58.7% | 49.7% | 4/75 | **`0.00 / 0.00 pt`** |
| `--stress` seed 1 (`n=520`) | `axiom` (full arena `lib`) | 77.7% | 91.8% | 81.0% | 71.3% | 60.8% | 45.4% | 6/75 | **`0.00 / 0.00 pt`** |
| `--cut` seed 1 (`n=520`) | `axiom` (full arena `lib`) | 61.3% | 84.3% | 79.1% | 51.7% | 40.6% | 29.0% | 13/75 | **`-0.20 / -0.30 pt`** |
| Clean seed 1 (`n=520`) | **`use(shipped_lib)`** (`510` CC-BY-4.0) | 37.5% | 87.2% | 70.2% | 32.7% | 24.3% | 20.0% | 1/75 | Phiên bản nhà máy |
| `--cut` seed 1 (`n=520`) | **`use(shipped_lib)`** (`510` CC-BY-4.0) | 19.4% | 86.1% | 73.9% | 16.7% | 11.8% | 4.4% | 1/75 | Phiên bản nhà máy |
| Clean seed 1 (`n=520`) | **App mặc định `use(None)`** (`510` + vật lý) | 38.8% | 91.1% | 85.7% | 35.4% | 26.9% | 34.6% | 0/75 | Mặc định khi cài đặt |
| `--cut` seed 1 (`n=520`) | **App mặc định `use(None)`** (`510` + vật lý) | 21.3% | 81.1% | 66.7% | 17.3% | 9.9% | 16.5% | 3/75 | Mặc định khi cài đặt |

- **Kiểm tra cài sạch ngoại tuyến (`SPECTRA_AXIOM_OFFLINE=1`):** `ftir_ps.0` `0.92–1.03 s`, `IR.CSV` `1.07–1.09 s`, `ftir_ldpe_soil.asp` `0.88–0.92 s` (tất cả `< 3.0 s`, `SCIPY_LOADED == []`); JSON đủ `name`, `3` `evidence_bands`, `closest_rival`, `separating_band`; khởi động sạch offline khi thiếu thư viện trên cả CLI lẫn GUI (`/api/v1/health`, `/api/v1/library_status` trả HTTP `200`, `missing=true`).
- **Khoảng trống bản quyền thương mại trung thực:** Không có phòng thí nghiệm DEV nào của OpenSpecy đủ điều kiện đóng gói thương mại tự do (`CC-BY-NC`, `CC-BY-SA`, bản quyền học viện, trống giấy phép, hoặc phổ tính toán tổng hợp); trong kho dữ liệu `CC-BY-4.0` hiện vẫn còn thiếu phổ đo trực tiếp cho `pom`, `pvoh`, và cao su diene nguyên chất (`NR`/`SBR`/`NBR`/`EPDM`/`CR`).

---

## 4. Đích 2 — Nhận Diện Trên Lab Chưa Thấy, OOD & Phổ Bị Cắt (`origin/round2/identify` @ `df3ecec`) — Phán Quyết: **`đạt`**

- Phân nhánh sạch từ `origin/round2/app` (`32dfe6f`); 9 commit (`c08aaf5`, `6d86bbb`, `7dcc6eb`, `e83c764`, `53c304d`, `564c27c`, `83b9749`, `5de9ded`, `df3ecec`); `src/spectra_axiom/v5_identify.py` rút gọn từ `1,946` dòng (`round2/base`) / `1,969` dòng (`round2/app`) xuống **`1,511` dòng** (`-435` dòng), tách các hạt nhân liên ngành thuần NumPy sang `src/spectra_axiom/_cross_domain_scoring.py` (`1,124` dòng).
- **Toàn bộ 9/9 cổng DEV đạt** khi tái lập độc lập bằng `--engine axiom` trên clone mới:

### 4.1 Kết Quả 9 Lần Chạy Chính (`--engine axiom --split dev --jobs 2`)

| Chế độ | Seed | `n` (ID/OOD) | Answered | Right When Answered | Lab Boot Low | Common | PE/PP (sai) | OOD Named | Lab Yếu Nhất (`>=20` trả lời) | Cổng |
|---|---:|---|---:|---:|---:|---:|---|---:|---|---|
| Clean | 1 | 520 / 75 | 77.5% | **97.3%** | 94.7% | 76.4% | 82% (0) | **0/75** | `gicquel et al. 2024` **93%** (83%/147) | **STAGE 3/3** |
| Clean | 2 | 519 / 75 | 77.3% | **97.0%** | 93.7% | 76.0% | 87% (0) | **0/75** | `gicquel et al. 2024` **91%** (87%/146) | **STAGE 3/3** |
| Clean | 3 | 519 / 75 | 76.5% | **97.7%** | 95.8% | 76.3% | 87% (0) | **0/75** | `gicquel et al. 2024` **94%** (86%/146) | **STAGE 3/3** |
| `--stress` | 1 | 520 / 75 | 77.1% | **96.5%** | 93.3% | 76.3% | 82% (0) | **0/75** | `gicquel et al. 2024` **91%** (82%/147) | **STAGE 3/3** |
| `--stress` | 2 | 519 / 75 | 77.3% | **96.5%** | 92.6% | 75.7% | 84% (0) | **0/75** | `gicquel et al. 2024` **90%** (88%/146) | **STAGE 3/3** |
| `--stress` | 3 | 519 / 75 | 76.3% | **97.2%** | 94.7% | 76.1% | 82% (0) | **0/75** | `gicquel et al. 2024` **93%** (86%/146) | **STAGE 3/3** |
| `--cut` | 1 | 520 / 75 | **46.3%** | **96.7%** | 95.1% | 40.2% | 50% (0) | **0/75 (0.0%)** | `primpke` 93% (32%/143) | **KIT GATE passed** |
| `--cut` | 2 | 519 / 75 | **45.3%** | **93.2%** | 90.0% | 38.2% | 55% (0) | **1/75 (1.3%)** | `gicquel et al. 2024` 88% (51%/146) | **KIT GATE passed** |
| `--cut` | 3 | 519 / 75 | **46.4%** | **94.2%** | 91.8% | 39.2% | 63% (0) | **0/75 (0.0%)** | `primpke` 90% (34%/143) | **KIT GATE passed** |

### 4.2 Bảng Giấu Từng Phòng Thí Nghiệm (7-Lab LOLO, Trung Bình 3 Seeds)

| Phòng Thí Nghiệm DEV Bị Giấu (100% phổ bị loại khỏi `lib`) | Clean — Mean Right / Mean Ans (`n`) | `--stress` — Mean Right / Mean Ans (`n`) |
|---|---|---|
| `flopp` | **98.5%** / 100.0% (67) | **98.5%** / 100.0% (67) |
| `gicquel et al. 2024` *(vòng 1 chỉ đạt 72%)* | **92.8%** / 85.2% (146–147) | **91.2%** / 85.2% (146–147) |
| `julia, davidson` | **100.0%** / 94.7% (38) | **100.0%** / 93.9% (38) |
| `kimmel_center` | **100.0%** / 95.7% (23) | **100.0%** / 95.7% (23) |
| `moore institute for plastic pollution research` | **100.0%** / 58.6% (83) | **99.3%** / 57.4% (83) |
| `primpke` | **99.2%** / 58.0% (143) | **99.2%** / 58.3% (143) |
| `rachel kozloski` | **100.0%** / 100.0% (19) | **100.0%** / 100.0% (19) |

### 4.3 Lưu Ý Minh Bạch Về `spectral_entropy` & 11 Phổ DEV Nghi Sai Nhãn
- **`spectral_entropy`:** Dưới chồng đủ 6 tính năng, mức tăng ghép cặp cùng seed (`ON − OFF`) trên `--cut` dương nhất quán trên cả 3/3 seeds (`+0.8/+1.1/+0.8 pp` right, `+2.2/+1.4/+1.9 pp` boot, nâng `primpke` `+3..+6 pp`), nhưng nhỏ hơn độ trải không ghép cặp giữa 3 seeds của `--cut` (`3.5 pp` right / `5.1 pp` boot) và bằng `0.0 pp` trên Clean. Công tắc tắt riêng (`SPECTRA_AXIOM_OFF=spectral_entropy`) cho phép chủ dự án kiểm tra trực tiếp trên EXAM/KIT.
- **11 phổ DEV nghi gán nhãn sai** (đã ghi đầy đủ đỉnh đo vào `bench/LOG.md`, **tuyệt đối không sửa `bench/arena.py`**): `19658`, `21361`, `18539`, `16756` (`gicquel` nhãn `cellulose_like`, phổ Si–O silicat thuần), `31440` (`flopp` nhãn `*cotton 7. orange fiber`, phổ silicat), `21430`, `21426` (`gicquel` nhãn `eva`, phổ PE thuần không C=O `1735`), `21473` (`gicquel` nhãn `poly(amide)`, phổ protein không CH2 nylon), `34932` (`primpke` nhãn `nylon_6_6`, phổ vô cơ `1110`), `14570` (`gicquel` nhãn `silicone_ref`, phổ sét/silicat), `21732` (`gicquel` nhãn `poly(ethylene) like`, phổ polysaccharide `1026`).
- **Tiện ích & Kiểm thử:** `read 16/16`, `quant 0.74/0.32/0.70/0.52`, CLI lạnh `1.77 s` (`SCIPY_LOADED == []`), nhanh hơn `-17.2%` so với `32dfe6f` trên cùng VM, và **`164 passed in 99.41s`**.

---

## 5. Đích 3 — Vải Pha (`origin/round2/mix` @ `c4a3b41`) — Phán Quyết: **`chưa đạt cổng mix trên DEV (hiện 33%, cần >= 40%)`**

- Phân nhánh sạch từ `origin/round2/app` (`32dfe6f`); 4 commit (`2170d11`, `ad3ef04`, `e73ad53`, `c4a3b41`); không chạm `v5_identify.py`, `unmix.py`, hay bất kỳ tệp khóa/test cũ nào (`170/170` pytest xanh, CLI lạnh `1.185 s`, `SCIPY_LOADED == []`).

### 5.1 Chứng Minh Độc Lập Trần Vật Lý ATR Cùng Máy Đo Trên 64 Vải Lẻ DEV (`k % 2 == 1`)

Toàn bộ bộ vải ATR-MCT bị giới hạn cửa sổ đo trong **`1254.0 – 3498.0 cm^-1`** (toàn bộ vùng `< 1254 cm^-1` là `NaN`, nên mất băng PET `1245` và `725 cm^-1`). Đối chiếu trực tiếp với `32` vải cellulose tinh khiết lẻ DEV (`609` lượt đo: `1715 cm^-1` `q95 = +0.0456` / `raw q95 = 0.3160`; `1506 cm^-1` `q95 = 0.0000` / `raw q95 = 0.1576`):

| Vải pha `35–50%` (DEV lẻ) | Số lượt đo | Pearson vs Cotton / PET (d1) | `1715 cm^-1` (lượt `> q95` / raw) | `1506 cm^-1` (lượt `> q95` / raw) | Kết luận vật lý ATR |
|---|---:|---|---|---|---|
| `tf087` (`65 PET / 35 cotton`) | 19 | `+0.033` / **`+0.950`** (`-0.056` / `+0.765`) | **`+0.651`** (`19/19` / `19/19`) | **`+0.169`** (`19/19` / `10/19`) | Hiện rõ cả 2 sợi → nhận **`2/2`** |
| `tf089` (`50 PET / 50 cotton`) | 12 | **`+0.911`** / `-0.013` (`+0.186` / `-0.240`) | `-0.010` (**`0/12`** / **`0/12`**) | `-0.001` (**`0/12`** / **`0/12`**) | **Vắng hoàn toàn PET ở bề mặt ATR** |
| `tf091` (`50 PET / 50 cotton`) | 16 | **`+0.949`** / `-0.002` (`+0.846` / `-0.267`) | `-0.019` (**`0/16`** / **`0/16`**) | `0.000` (**`0/16`** / **`0/16`**) | **Vắng hoàn toàn PET ở bề mặt ATR** |

- **Tổng hợp:** **`0/28` lượt đo** của `tf089` + `tf091` vượt `q95` cotton tinh khiết ở cả `1715` lẫn `1506 cm^-1`. Vì độ sâu thâm nhập sóng suy giảm ATR chỉ `~1–2 μm`, hai vải dệt kim cotton phủ mặt này chỉ phơi sợi cotton tại bề mặt tinh thể ATR → **trần vật lý cùng máy đo trên DEV lẻ là chính xác `2/6 = 33.3%`** (`< 40%`).

### 5.2 Bảng LOFO DEV, `arena.py mix` (Seeds 1–3) & Ma Trận Bật/Tắt `SPECTRA_AXIOM_OFF`

| Cấu hình (`SPECTRA_AXIOM_OFF`) | LOFO Pure (`n=55`) | LOFO Invented | `arena mix` s1/s2/s3 Pure Right | `arena mix` s1/s2/s3 Invented | `arena mix` `35–50%` | `tf007` (`polyamide+pu`) |
|---|---:|---:|---:|---:|---:|---:|
| **`ALL ON` (`round2/mix`)** | **48/55 (87.3%)** | **0/55 (0.0%)** | **86% / 85% / 85%** | **0% / 0% / 0%** | **33% (2/6)** | **`6/6`** |
| `OFF=mix_tetracorder_btem` | 48/55 (87.3%) | 0/55 (0.0%) | 86% / 85% / 85% | 0% / 0% / 0% | 33% (2/6) | **`2/6`** *(giảm 4/6 nửa mẫu)* |
| `OFF=mix_pure_fallback` | 39/55 (70.9%) | 0/55 (0.0%) | **70% / 71% / 71%** | 0% / 0% / 0% | 33% (2/6) | `6/6` |
| `OFF=mix_cross_group_physics` | 48/55 (87.3%) | 0/55 (0.0%) | 86% / 85% / 85% | 0% / 0% / 0% | 33% (2/6) | `6/6` *(`0/192` khác biệt trên DEV)* |

### 5.3 Giới Hạn Phát Hiện Theo Cặp (`f_50%`) & Tỷ Lệ Báo Giả Trên Vải Tinh Khiết Tại Cùng Ngưỡng Sản Xuất

| Cặp sợi (Chính + Phụ) | FAR vải tinh khiết (`axiom` / `v5_mix`) | `--engine axiom` `f_50%` (Recall đỉnh `<=50%`) | `v5_mix` `f_50%` (Recall đỉnh `<=50%`) | Vải pha DEV lẻ thực tế |
|---|---:|---|---|---|
| `polyamide + pu` | `0/2 (0.0%)` / `0/2 (0.0%)` | **`40%`** (`50%` @40%) | **`33%`** (`75%` @35–50%) | `tf007`: **`6/6` (100%)** |
| `cellulose + pu` | `0/32 (0.0%)` / `0/32 (0.0%)` | **`46%`** (`75%` @50%) | **`37%`** (`75%` @50%) | `tf005/093/097` (5–8%): bị bọc lõi |
| `polyester + pu` | `0/11 (0.0%)` / `0/11 (0.0%)` | `>50%` (`38%` @50%) | **`45%`** (`56%` @50%) | `tf085` (5%): bị bọc lõi |
| `protein + cellulose` | `0/10 (0.0%)` / `0/10 (0.0%)` | `>50%` (`31%` @30%) | **`29%`** (`69%` @35%) | `tf095` (nhung lụa-rayon): tuyết lụa che đế |
| `polyester + cellulose` | `0/11 (0.0%)` / `0/11 (0.0%)` | `>50%` tổng hợp; **`6/6` trên `tf087` thực** | `>50%` (`38%`); **`6/6` trên `tf087`** | `tf087` (65/35): **`6/6` (100%)** |
| `cellulose + polyester` | `0/32 (0.0%)` / `0/32 (0.0%)` | `>50%` (`v5_identify` dừng ở hỗn hợp 30–50%) | **`22%`** (`62%` @25%) | `tf089/091` (50/50): cotton che mặt ATR |

---

## 6. Lệnh Chấm Độc Lập Trên `exam` & `kit` Dành Cho Chủ Dự Án

Tuyệt đối không chạy trong chiến dịch này; chủ dự án có thể chạy trực tiếp sau khi xem xét các PR vào `round2/base`:

```bash
# 1. Đích 1 & Đích 2 (nhánh round2/identify @ df3ecec)
for s in 1 2 3; do
  python3 bench/arena.py identify --engine axiom --split exam --seed $s --jobs 2
  python3 bench/arena.py identify --engine axiom --split exam --stress --seed $s --jobs 2
  python3 bench/arena.py identify --engine axiom --split kit --seed $s --jobs 2
done

# Kiểm tra ON/OFF từng công tắc trên EXAM (ví dụ seed 1):
for flag in prune_single_lab_rules ric_emsc spectral_entropy vim_residual_ood cut_climb_rlap peak_constellation; do
  SPECTRA_AXIOM_OFF=$flag python3 bench/arena.py identify --engine axiom --split exam --seed 1 --jobs 2
done

# 2. Đích 3 (nhánh round2/mix @ c4a3b41)
for s in 1 2 3; do
  python3 bench/arena.py mix --engine axiom --split exam --seed $s --show-errors
done
for flag in mix_pure_fallback mix_tetracorder_btem mix_cross_group_physics; do
  SPECTRA_AXIOM_OFF=$flag python3 bench/arena.py mix --engine axiom --split exam --seed 1 --show-errors
done
```
