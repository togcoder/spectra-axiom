# Báo Cáo Nghiên Cứu Khoa Học — Spectra-Axiom Vòng 3 (`round3/base`)

- **Kho mã nguồn:** `https://github.com/togcoder/spectra-axiom`
- **Nhánh gốc (`base`):** `origin/round3/base` (`83982ab`)
- **Nhánh khóa đấu trường (`locked-arena`):** `origin/bench/locked-arena` (`0` byte diff trên `bench/arena.py`, `bench/README.md`, `bench/read_truth.json`, `bench/unknowns.npz` ở cả 4 nhánh; `0` byte diff trên `bench/ROUND2.md`, `bench/ROUND3.md`)
- **Vải pha (`mix`):** Tạm dừng theo đúng yêu cầu vòng 3.
- **Kiến trúc đa tác nhân bắt buộc (Đã thực thi thực tế, không giả vờ):**
  - **3 Agent `TRINH SÁT` (chỉ tìm và đọc, 3 cụm nguồn/ngành độc lập):**
    - `R3-A` (Nhận dạng mở, phát hiện chất lạ gần biên OOD, LIGO/PyCBC $\chi_r^2$, PXRD/Raman đỉnh chưa giải thích, chuẩn hóa nhóm giả mạo AS-Norm trong nhận dạng giọng nói, MahaVar/dư không gian con, hiệu chuẩn Pareto-BY): 41 nguồn mới ngoài phổ hồng ngoại.
    - `R3-B` (Săn tìm kho phổ FTIR thương mại đa kho lưu trữ vượt ngoài Zenodo — Figshare, Dryad, Mendeley, Curtin, RODBUK, UTAS, USGS, GitHub MIT, đại học): 25 nguồn khả dụng + 22 nguồn loại trừ rõ giấy phép/lab cấm.
    - `R3-C` (Thiết kế thư viện nhà máy gọn, Kennard-Stone/coreset, truyền hiệu chuẩn quang học ATR, quy trình nạp mẫu chuẩn xưởng và chuẩn báo cáo công nghiệp một kết luận): 60 nguồn mới trên 7 lĩnh vực.
  - **3 Agent `THỢ` (1 thợ/đích, quyền sở hữu tệp tách biệt 100%, ghi dự đoán trước khi chạy):**
    - Thợ 1 (`round3/unknown`): chỉ sửa `v5_identify.py`, `_cross_domain_scoring.py`, `tests/test_r3_unknown.py`, `bench/LOG.md`.
    - Thợ 2 (`round3/report`): chỉ sửa `unmix.py`, `v5_bridge.py`, `cli.py`, `gui_app.py`, `report_8d.py`, `nomenclature.py`, `README.md`, `tests/test_r3_report.py`, `bench/LOG.md`.
    - Thợ 3 (`round3/library`): chỉ sửa `library.py`, `user_references.py`, `data/shippable_library.npz`, `docs/LIBRARY.md`, `pyproject.toml`, `tests/test_r3_library.py`, `bench/LOG.md`.
  - **Agent `KIỂM TRA` độc lập (0 dòng mã sản phẩm, clone mới hoàn toàn từ GitHub, đọc toàn bộ diff và tái lập mọi con số):** đã kiểm toán độc lập từng nhánh, từng trả **`TRẢ VỀ`** có bằng chứng thực thi cho Đích 1 tại `c06abb3` trước khi tái kiểm toán và ký **`đạt trên DEV`** tại `8d353f5`.

---

## 1. Bảng Tổng Hợp Phán Quyết Độc Lập Của Agent `KIỂM TRA` (DEV Only)

| Đích | Nhánh GitHub | Commit Đã Kiểm Toán | Kết Quả DEV Chính (`--engine axiom` / `--engine factory`, Seeds 1–3) | Phán Quyết Agent `KIỂM TRA` |
|---|---|---|---|---|
| **Đích 1 — Biết im lặng khi không biết** | `origin/round3/unknown` | `8d353f52f44779223c968806beedcf317b17b1b6` | **`unknown`** (3/3 PASS): nhóm ẩn **`4.7% / 4.7% / 4.1%`** (`8/171`, `8/171`, `7/171` $\le 5\%$), ngoài danh mục **`4.3% / 4.3% / 4.3%`** (`4/92` $\le 5\%$); **song song `identify`:** Clean **`STAGE 3/3`** (`76.9/76.5/76.1%` trả lời, `97.0/97.0/97.5%` đúng, `0/75` OOD, lab yếu nhất `91–94%`), `--stress` **`STAGE 3/3`** (sụt `0.6–1.0 pp`), `--cut` **`KIT GATE passed`** (`46.5/45.5/46.1%` trả lời, `95.9/93.6/94.1%` đúng, `0/1/0` OOD); `read 16/16`, `quant <= 0.74`, CLI lạnh `1.023 s` (`SCIPY=[]`), `analyze_spectrum_full 78.33 ms`, `spectral_entropy` đã gỡ sạch | **`đạt trên DEV`** *(sau 1 vòng `TRẢ VỀ` tại `c06abb3`)* |
| **Đích 2 — Một kết luận rõ ràng trên màn hình** | `origin/round3/report` | `882b9841e386d5e99b52a69678db303cda57e6da` | **`report`** (3/3 PASS): `0` cảnh báo đè kết luận / `0` tiêu đề nêu tên khi kết luận ẩn trên cả 3 seeds (tắt `unified_verdict` tái lập lỗi gốc `42/7`); đồng bộ 7/7 kênh (Core/CLI/`--json`/`--agent-json`/GUI/8D); CLI mặc định tiếng Việt **`10 dòng`** ($\le 12$ dòng, `--details` 37–42 dòng); `README.md` 59 dòng mở đầu bằng bảng EXAM vòng 2, `0` tuyên bố cấm; `identify` giữ nguyên **`STAGE 3/3`**, `read 16/16`, CLI lạnh `0.783–0.875 s` (`SCIPY=[]`), `analyze_spectrum_full 96.81 ms` | **`đạt trên DEV`** |
| **Đích 3 — Thư viện đi kèm dùng được ở xưởng** | `origin/round3/library` | `8e4581942a91dad20a9855a7acf90a204a53122e` | Mở rộng lên **43 nguồn thương mại đã kiểm toán** (`35` `CC-BY-4.0`, `4` `CC0`, `3` `MIT`, `1` `US Govt Public Domain`, `0` lab DEV/EXAM/KIT, `0` bản sao arena), **`510` phổ `CoreTrim-KS` hoạt động** (`1,066` phổ lưu trữ, `25` nhóm + `77` OOD, `14/14` test xanh không sửa test cũ); `--add-reference` nâng `pom` thật từ `null` lên nhận đúng (`conf=0.8679`); **`--engine factory` DEV Seeds 1–3:** `52.9% / 55.5% / 54.7%` trả lời, `95.3% / 94.1% / 95.4%` đúng (`lab low 92.6% / 91.0% / 92.6%`), `45.7% / 47.3% / 46.1%` vật liệu phổ biến, `0/75` OOD (`STAGE 0/3`); pure `identify_v5` trên đúng 510 phổ này đạt `63.1–64.0%` trả lời, `97.6–98.2%` đúng, `57.7–58.7%` phổ biến (`STAGE 1/3`) | **`chưa đạt cổng STAGE 2 trên DEV`** *(hiện trả lời 52.9–55.5%, đúng 94.1–95.4%, phổ biến 45.7–47.3%; cần $\ge 60\% / \ge 95\% / \ge 60\%$ — do trần `v4_t2_cap` ở `unmix.py` ngoài phạm vi tệp Thợ 3; phần dữ liệu/bản quyền/`--add-reference` đã xác minh sạch)* |
| **Đích 4 — Nghiên cứu mở liên tục** | `origin/round3/research` | Đẩy `bb0ed6e` (vòng 2) + cập nhật vòng 3 | Đã đẩy ngay `bench/SOURCES.md` & `bench/ROUND2_REPORT.md` vòng 2 lên GitHub, hợp nhất toàn bộ 126 nguồn mới vòng 3 (R3-A/B/C) kèm trạng thái thực nghiệm `kept` / `dropped` / `untested` / `not usable` và gỡ `spectral_entropy` (`dropped`) | Đầy đủ sổ nguồn & báo cáo, `0 B` diff tệp khóa |

> **Ghi chú trung thực bắt buộc:** Mọi phán quyết **`đạt trên DEV`** chỉ có hiệu lực trên tập DEV (tuyệt đối không chạy `--split exam` hay `--split kit`). Đích 3 **`chưa đạt cổng STAGE 2 trên DEV`** nên tuyệt đối không ghi "hoàn thành" cho Đích 3 hoặc toàn bộ vòng 3. Không tạo PR và không tự gộp nhánh theo đúng chỉ thị của chủ dự án.

---

## 2. Đích 1 — Biết Im Lặng Khi Không Biết (`origin/round3/unknown` @ `8d353f5`) — Phán Quyết: **`đạt trên DEV`**

### 2.1 Chẩn Đoán Gốc & Lịch Sử Kiểm Toán Minh Bạch (`TRẢ VỀ` -> Khắc Phục -> `đạt trên DEV`)
- Trên `round3/base`, động cơ vòng 2 (`df3ecec`) mắc lỗi gọi nhầm tên trên **`45/171 = 26.3%`** phổ nhóm ẩn và **`17/92 = 18.5%`** phổ ngoài danh mục (`bench/unknowns.npz`), trong khi `v4.2.0` chỉ mắc `1.8%` trên nhóm ẩn. Nguyên nhân cốt lõi: `v5_identify.py` thiếu cổng phủ quyết băng dao động bắt buộc theo nhóm vật liệu, có hiệu ứng phình biên OOD khi thư viện thiếu lớp `OOD`, thiếu chuẩn hóa điểm theo nhóm đối thủ giả mạo (AS-Norm) và thiếu kiểm soát phần dư không gian con hai góc nhìn.
- **Chuỗi kiểm toán độc lập:**
  - Lần kiểm toán 1 tại `c06abb3`: Agent `KIỂM TRA` phát hiện 2 lỗi chặn ở công tắc thứ 4 (`r3_unexplained_peak_veto` / `bidir_peak_accountability`): 105 dòng `bidir_peak_accountability` chặn `0/92` ngoài danh mục và `0/171` nhóm ẩn, trong khi toàn bộ chênh lệch `5/92 -> 4/92` đến từ một ngưỡng phụ trong nhánh `if not has_ood_kk:` (chỉ chạy khi thư viện không chứa lớp OOD) lồng trong `r3_asnorm_cohort`. Phán quyết: **`TRẢ VỀ`**.
  - Bản vá `8d353f5`: gỡ bỏ hoàn toàn `r3_unexplained_peak_veto` / `bidir_peak_accountability` (ghi **`đã loại`** giống như `spectral_entropy` ở `f15fa5a` và `r3_ligo_subband_chi2` ở `c06abb3`), xóa sạch mọi nhánh `if not has_ood*:` đặc thù ngưỡng, tách độc lập hoàn toàn 3 công tắc giữ lại, thay bằng cổng nhóm giả mạo Fresnel-KK không phụ thuộc `has_ood` và điều kiện phần dư không gian con hai góc nhìn hiệu chuẩn trên DEV.
  - Lần tái kiểm toán 2 tại `8d353f5`: kiểm tra AST tĩnh xác nhận `nested_r3_flags = []`, `has_ood_If_nodes = []`, kiểm chứng thực thi trên `bench/unknowns.npz` xác nhận **`92/92` khớp tuyệt đối** giữa `has_ood=False` và `has_ood=True`, và mọi công tắc giữ lại đều tạo lực chặn thật trên cả `_hidden` lẫn `unknowns.npz`. Phán quyết: **`đạt trên DEV`**.

### 2.2 Kết Quả Song Song `unknown` + `identify` (12 Lượt Chạy DEV, `--engine axiom`, Seeds 1–3)

| Seed | `unknown` Nhóm Ẩn ($\le 5\%$) | `unknown` Ngoài Danh Mục ($\le 5\%$) | `identify` Clean (`ans / right / boot / common / OOD / lab yếu nhất`) | `identify --stress` (`ans / right / OOD / sụt`) | `identify --cut` (`ans / right / OOD`) |
|---:|---:|---:|---|---|---|
| **1** | **8/171 (4.7%)** | **4/92 (4.3%)** | **76.9% / 97.0% / 94.1% / 76.0% / 0/75** / `gicquel` 92% (`STAGE 3/3`) | **76.2% / 96.5% / 0/75** / `-0.7 pp` (`STAGE 3/3`) | **46.5% / 95.9% / 0/75** (`KIT GATE passed`) |
| **2** | **8/171 (4.7%)** | **4/92 (4.3%)** | **76.5% / 97.0% / 93.6% / 75.5% / 0/75** / `gicquel` 91% (`STAGE 3/3`) | **75.5% / 97.2% / 0/75** / `-1.0 pp` (`STAGE 3/3`) | **45.5% / 93.6% / 1/75** (`KIT GATE passed`) |
| **3** | **7/171 (4.1%)** | **4/92 (4.3%)** | **76.1% / 97.5% / 95.3% / 75.8% / 0/75** / `gicquel` 94% (`STAGE 3/3`) | **75.5% / 97.2% / 0/75** / `-0.6 pp` (`STAGE 3/3`) | **46.1% / 94.1% / 0/75** (`KIT GATE passed`) |

### 2.3 Bảng Bật/Tắt Độc Lập `SPECTRA_AXIOM_OFF` Trên `unknown` (Tái Lập Độc Lập)

| Cấu hình (`SPECTRA_AXIOM_OFF`) | Nguồn gốc | Lỗi Nhóm Ẩn (`S1 / S2 / S3`) | Lỗi Ngoài Danh Mục (`S1 / S2 / S3`) | Trạng thái & Cổng |
|---|---|---:|---:|---|
| **`ALL 3 ON` (mặc định)** | Tổng hợp 3 lớp độc lập | **4.7% / 4.7% / 4.1%** | **4.3% / 4.3% / 4.3%** | **`UNKNOWN GATE passed` (3/3)** |
| `OFF=r3_required_band_veto` | Vật lý dải bắt buộc + khử phình biên OOD | **21.6% / 19.3% / 18.1%** | **13.0% / 13.0% / 13.0%** | **FAIL (3/3)** — *Giữ lại* |
| `OFF=r3_asnorm_cohort` | Ngoài IR: Nhận dạng giọng nói AS-Norm + KK cohort | **5.3% / 5.3% / 5.3%** | **5.4% / 5.4% / 5.4%** | **FAIL (3/3)** — *Giữ lại* |
| `OFF=r3_mahavar_subspace_ood` | Ngoài IR: Dư không gian con SVD hai góc nhìn (`MahaVar`/PCA) | **5.3% / 8.8% / 7.0%** | **7.6% / 7.6% / 7.6%** | **FAIL (3/3)** — *Giữ lại* |
| `spectral_entropy` (`f15fa5a`) | Ngoài IR (vòng 2): Khối phổ | Không vượt dao động seed | — | **`đã loại`** *(gỡ sạch khỏi mã)* |
| `r3_ligo_subband_chi2` (`c06abb3`) | Ngoài IR: Sóng hấp dẫn LIGO $\chi_r^2$ | `0.0 pp` biên tại HEAD (`+0.4 pp` `--cut`) | `0.0 pp` biên tại HEAD | **`đã loại`** *(gỡ sạch khỏi mã)* |
| `r3_unexplained_peak_veto` (`8d353f5`) | Ngoài IR: PXRD/Raman `bidir_peak_accountability` | `0/171` lượt chặn thực tế | `0/92` lượt chặn thực tế | **`đã loại`** *(gỡ sạch khỏi mã)* |

---

## 3. Đích 2 — Màn Hình Chỉ Có Một Kết Luận Rõ Ràng (`origin/round3/report` @ `882b984`) — Phán Quyết: **`đạt trên DEV`**

- **Nguyên nhân gốc & bản sửa (`79898c5`, `028b0c7`, `882b984`):** Tại `round3/base`, `unmix.py` để Stage 3 đặt `decision.decision_level = "OPEN_SET_ALERT"` trong khi Stage 5 đặt `expert_protocol.verdict_tier = "T3/T4"`, tạo ra `42` cảnh báo đè kết luận có tên và `7` tiêu đề nêu tên khi kết luận ẩn (`REPORT GATE NOT passed`). Hàm phán quyết hợp nhất duy nhất `resolve_unified_verdict` / `extract_unified_verdict` trong `src/spectra_axiom/unmix.py` (tắt được qua `SPECTRA_AXIOM_OFF=unified_verdict`) đồng bộ tuyệt đối 7/7 kênh (`Core`, CLI text, `--json`, `--agent-json`, GUI `/api/analyze`, GUI `/api/v1/analyze`, báo cáo HTML 8D).
- **Tái lập độc lập bởi Agent `KIỂM TRA`:**
  - `arena.py report` Seeds 1 / 2 / 3: **`0` alarm / `0` withholds** trên cả 3 seeds (`72 / 74 / 67` mẫu định danh trong `195` mẫu DEV — **`REPORT GATE passed`**).
  - `SPECTRA_AXIOM_OFF=unified_verdict` (Seed 1): tái lập chính xác lỗi gốc `42` alarm / `7` withholds (`REPORT GATE NOT passed`).
  - **Đầu ra dòng lệnh mặc định tiếng Việt ($\le 12$ dòng):** `10 dòng` trên toàn bộ 6 tệp thực nghiệm kiểm tra (`ftir_ps.0` `0.875 s`, `ftir_ldpe_soil.asp` `0.783 s`, `2-BaSO4_1.SPA`, `ftir_pva_without_header.csv`, `fitr_nitrocellulose.jdx`, `BENZENE.SPC`), `SCIPY_LOADED == []`, hiển thị tên tiếng Việt kèm ký hiệu viết tắt hoặc `"chưa đủ căn cứ"`, độ tin cậy, 3 dải bằng chứng (`cm⁻¹`), chất dễ nhầm nhất + dải phân tách, và bước đo tiếp theo; toàn bộ chẩn đoán chuyên sâu chuyển sang `--details` (`37–42` dòng).
  - **`README.md` một trang (`59` dòng):** mở đầu bằng đúng bảng kết quả EXAM vòng 2 từ `bench/ROUND3.md`, `0` xuất hiện `"De Novo"`, `"100 %"` / `"100%"`, hay `"0.00000"`.
  - **Không hồi quy:** `identify --engine axiom --split dev --seed 1` giữ nguyên **`STAGE 3/3`** (`77.5% / 97.3% / 0/75 OOD`), `read 16/16`, `analyze_spectrum_full(sp_pc)` `96.81 ms`, `tests/test_r3_report.py` `5/5` xanh (`167` pytest xanh).

---

## 4. Đích 3 — Thư Viện Đi Kèm Dùng Được Ở Xưởng (`origin/round3/library` @ `8e45819`) — Phán Quyết: **`chưa đạt cổng STAGE 2 trên DEV`**

### 4.1 Mở Rộng Thư Viện Thương Mại, Kiểm Toán Giấy Phép & `CoreTrim-KS` 510 Phổ
- Mở rộng từ `15` nguồn (`510` phổ, `16` nhóm) lên **43 nguồn có giấy phép thương mại rõ ràng** (`35` `CC-BY-4.0`, `4` `CC0`, `3` `MIT`, `1` `Public Domain (US Govt)`), tổng kho lưu trữ **`1,066` phổ** (`r2_base=510`, `r3_new=556`), rút gọn qua **`CoreTrim-KS`** về đúng **`510` phổ hoạt động** phủ trọn **43/43 nguồn** và **25/25 nhóm vật liệu + `77` OOD**, giữ nguyên `100%` bộ kiểm thử cũ `tests/test_round2_app_wiring.py` (`14/14` test xanh không sửa test cũ).
- **Chống rò rỉ & kiểm tra vật lý (Agent `KIỂM TRA` xác minh độc lập):** `0` lab DEV/EXAM/KIT trong toàn bộ 43 nguồn; `0` bản sao arena (`r >= 0.995` bằng `0` trên toàn bộ `43,569` phổ); phát hiện và loại 2 phổ nitrocellulose gắn nhầm nhãn `CA` trong `zen.7559886`; `510/510` phổ hoạt động vượt qua `_vectorized_lib_physics_mask`.
- **Đóng khoảng trống & khoảng trống mở trung thực:** Đã đóng mới `pc` (`5`), `pu` (`12`), `fluoro` (`2`), `diene` (`5`: NBR/NR), `pvoh` (`4`), `vinylester` (`4`), `peek` (`1`), `peg` (`1`), `sulfone` (`2`) và mở rộng `polyamide` (`1->6`), `acrylic` (`2->7`), `epoxy` (`2->8`), `cellulose` (`6->22`), khoáng chất. **Khoảng trống còn mở do thiếu dữ liệu công khai có giấy phép thương mại sạch:** `pom` (`0`), cao su `SBR`/`EPDM`/`CR` (`0`), `EVA` nguyên chất (`0`), và `fluoro`/`pvoh` còn mỏng — xưởng cần đo 3+ mẫu chuẩn nội bộ qua `--add-reference`.

### 4.2 Tái Lập Độc Lập 3 Seeds DEV (`--engine factory`) & Chẩn Đoán Trần `unmix.py`

| Chế độ (`SPECTRA_AXIOM_OFF`) | Số phổ hoạt động | Seed 1 (`ans / right / low / common / OOD`) | Seed 2 (`ans / right / low / common / OOD`) | Seed 3 (`ans / right / low / common / OOD`) | Cổng |
|---|---:|---|---|---|---|
| **`factory` ON (`CoreTrim-KS`)** | **510** | **52.9% / 95.3% / 92.6% / 45.7% / 0/75** | **55.5% / 94.1% / 91.0% / 47.3% / 0/75** | **54.7% / 95.4% / 92.6% / 46.1% / 0/75** | `STAGE 0/3` *(chưa đạt STAGE 2)* |
| `factory` `r3_factory_coreset` OFF | 1,066 | 51.2% / 95.1% / 92.2% / 43.6% / 0/75 | 54.1% / 94.0% / 90.7% / 45.5% / 0/75 | 52.4% / 95.2% / 92.2% / 43.2% / 0/75 | `STAGE 0/3` |
| `factory` `r3_factory_expansion` OFF (`r2_base`) | 510 | 46.5% / 94.2% / 90.8% / 39.9% / 0/75 | 48.2% / 92.4% / 87.9% / 39.7% / 0/75 | 46.4% / 94.2% / 91.2% / 38.3% / 0/75 | `STAGE 0/3` |
| Pure `identify_v5` ON (`CoreTrim-KS`, đo đối chứng) | 510 | **63.1% / 97.9% / 96.4% / 57.7% / 1/75** | **64.0% / 97.6% / 96.0% / 58.7% / 1/75** | **63.8% / 98.2% / 96.8% / 58.7% / 1/75** | `STAGE 1/3` |

- **Chẩn đoán nguyên nhân gốc đã được Agent `KIỂM TRA` xác minh độc lập:** Khi đi qua `engine_factory`, nhánh `unmix.py` L1205–1212 (`v5_identify+v4_t2_cap`) hạ **`62` mẫu hợp lệ** (`11.9%` DEV seed 1, trong đó `44` mẫu đúng nhóm nghiêm ngặt) từ kết luận `v5_identify` xuống `T2_CHEMICAL_SUBCLASS`. Do `unmix.py` thuộc quyền sở hữu độc quyền của Thợ 2 (`round3/report`), Thợ 3 giữ nguyên nguyên tắc không sửa chung tệp và báo cáo trung thực trạng thái **`chưa đạt cổng STAGE 2 trên DEV`**.
- **Nạp mẫu chuẩn riêng của xưởng (`--add-reference`):** Đã cài đặt tại `src/spectra_axiom/user_references.py` + `library.py` + `pyproject.toml` (không sửa `cli.py`), lưu bền vững tại `~/.spectra_axiom/user_references` (`SPECTRA_AXIOM_USER_DIR`), tự chuyển `%T -> A`, kiểm định chất lượng phổ, ưu tiên thiết bị trùng khớp, tách biệt khi `library.use(lib)` hoặc `SPECTRA_AXIOM_OFF=user_references`. Agent `KIỂM TRA` xác minh trên 4 phổ `pom` thật (`gicquel`): trước khi thêm `pred=null (0.0)`, sau khi nạp 3 phổ qua `spectra-axiom --add-reference ... --name pom` phổ giữ lại nhận đúng **`pred="pom"`, `conf=0.8679`** ở tiến trình mới. Ghi nhận 2 lỗi nhỏ không chặn để vá khi gộp: `--remove-reference all` chưa xử lý từ khóa `"all"` như mô tả trong `docs/LIBRARY.md`, và lọc ưu tiên thiết bị nên áp dụng theo từng nhóm vật liệu thay vì toàn cục.

---

## 5. Lệnh Kiểm Chứng Độc Lập Trên `exam` & `kit` Dành Cho Chủ Dự Án

Tuyệt đối không chạy trong phiên nghiên cứu này; chủ dự án có thể chạy sau khi xem xét 4 nhánh `round3/research`, `round3/unknown`, `round3/report`, `round3/library`:

```bash
# 1. Đích 1 (origin/round3/unknown @ 8d353f5): EXAM + KIT + ON/OFF
for s in 1 2 3; do
  python3 bench/arena.py identify --engine axiom --split exam --seed $s --jobs 2
  python3 bench/arena.py identify --engine axiom --split exam --stress --seed $s --jobs 2
  python3 bench/arena.py identify --engine axiom --split kit --seed $s --jobs 2
done
for flag in r3_required_band_veto r3_asnorm_cohort r3_mahavar_subspace_ood; do
  SPECTRA_AXIOM_OFF=$flag python3 bench/arena.py identify --engine axiom --split exam --seed 1 --jobs 2
done

# 2. Đích 2 (origin/round3/report @ 882b984)
python3 bench/arena.py report --seed 1 --jobs 2

# 3. Đích 3 (origin/round3/library @ 8e45819)
for s in 1 2 3; do
  python3 bench/arena.py identify --engine factory --split exam --seed $s --jobs 2
done
```
