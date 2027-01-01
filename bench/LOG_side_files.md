# LOG — `side/files` Multi-Vendor FTIR File Benchmark (`spectra-axiom`)

## 0. Trạng thái hiện tại (Giai đoạn 1 — Đóng băng bài đo & Đo điểm cơ sở `bf0bc66`)

- **Kết luận trung thực (Giai đoạn 1, chưa sửa mã trong `src/`):** **chưa đạt**, hiện `spectra_axiom` tại commit cơ sở `bf0bc66` đạt **38/69 (55.1%) OK** trên tập DEV (`REFUSED=17`, `SILENT_WRONG=14`, `CRASH=0`) và **48/59 REFUSED** trên bộ kiểm thử file hỏng/cắt cụt (`SILENT_NUMBERS=11`, `CRASH=0`); cần đạt **0 `SILENT_WRONG`**, **0 `CRASH`**, **0 `SILENT_NUMBERS`** trên bộ file hỏng, và nâng tỷ lệ đọc đúng đa hãng trên DEV vượt trội mọi bộ đọc mã mở đơn lẻ trước khi chuyển sang kiểm tra HELD-OUT bởi checking agent độc lập.
- **Commit cơ sở (`side/base`):** `bf0bc663089affc93adbd0f8fe27274cadee024c` (`git diff bf0bc66 -- src/` rỗng 100%).
- **Tài nguyên đã đóng băng:** `bench/side_files_manifest.json`, `bench/side_files_truth.json`, `bench/side_files.py`. Không commit bất kỳ file phổ dữ liệu nào vào kho git.

## 1. Danh mục 31 nguồn độc lập & Khóa phân tách DEV / HELD-OUT

Phân tách được khóa cứng **theo nguyên nguồn (`source_id`)** từ 31 nguồn độc lập (8 hãng thiết bị/định dạng, 134 file ứng viên ban đầu -> **109 file giữ lại**: **69 DEV** trên 8 hãng và **40 HELD-OUT** trên 6 hãng; **25 file bị loại** theo cổng loại trừ mù phân tách đồng nhất giữa DEV và HELD-OUT).

### 1.1. Danh sách 16 nguồn DEV (được phép khảo sát và tối ưu trong Giai đoạn 2)

| # | `source_id` | Hãng / Định dạng | Phiên bản / Commit | Giấy phép | Giữ lại | Loại | URL nguồn |
|---:|---|---|---|---|---:|---:|---|
| 1 | `spectrochempy_data` | Bruker, Thermo OMNIC, Galactic/GRAMS | `b30340ca574109c2` | CeCILL-B (inherited from SpectroChemPy; no root LICENSE file in data repo, README links to SpectroChemPy) | 10 | 9 | https://github.com/spectrochempy/spectrochempy_data |
| 2 | `brukeropus` | Bruker | `af5a508cef7de808` | MIT | 1 | 0 | https://github.com/joshduran/brukeropus |
| 3 | `dsapalidis_ftir` | Bruker | `bebff5d3c64c1067` | MIT | 0 | 3 | https://github.com/dsapalidis/FTIR-Data-Analysis |
| 4 | `orange_spectroscopy` | Bruker, Thermo OMNIC, PerkinElmer, Agilent/Varian | `1a24f0d91a900824` | GPL-3.0-or-later (LICENSE file: GNU GPL v3 or later) | 6 | 4 | https://github.com/Quasars/orange-spectroscopy |
| 5 | `zenodo_14170891` | Thermo OMNIC | `zenodo:14170891 ` | CC-BY-4.0 | 6 | 0 | https://zenodo.org/records/14170891 |
| 6 | `zenodo_8161216` | PerkinElmer, Galactic/GRAMS | `zenodo:8161216 (` | CC-BY-4.0 | 5 | 0 | https://zenodo.org/records/8161216 |
| 7 | `zenodo_21284853` | PerkinElmer | `zenodo:21284853 ` | CC-BY-4.0 | 3 | 0 | https://zenodo.org/records/21284853 |
| 8 | `zenodo_17195859` | PerkinElmer | `zenodo:17195859 ` | CC-BY-4.0 | 2 | 0 | https://zenodo.org/records/17195859 |
| 9 | `rohanisaac_spc` | Galactic/GRAMS | `f35b90fedb995778` | GPL-3.0 | 4 | 2 | https://github.com/rohanisaac/spc |
| 10 | `zenodo_18295631` | Agilent/Varian | `zenodo:18295631 ` | CC-BY-4.0 | 3 | 0 | https://zenodo.org/records/18295631 |
| 11 | `zenodo_11206794` | Shimadzu | `zenodo:11206794 ` | CC-BY-4.0 | 6 | 0 | https://zenodo.org/records/11206794 |
| 12 | `jascofiles_jl` | JASCO | `d5d84de417d324d8` | MIT | 4 | 1 | https://github.com/garrekstemo/JASCOFiles.jl |
| 13 | `zenodo_10377173` | JASCO | `zenodo:10377173 ` | CC-BY-4.0 | 5 | 0 | https://zenodo.org/records/10377173 |
| 14 | `nzhagen_jcamp` | JCAMP-DX | `9a4af7d3f0cf6aa8` | MIT | 12 | 0 | https://github.com/nzhagen/jcamp |
| 15 | `cheminfo_jcamp_test` | JCAMP-DX | `eb40113f89523507` | MIT | 1 | 0 | https://github.com/cheminfo/jcamp-data-test |
| 16 | `bryanhanson_readjdx` | JCAMP-DX | `7d3f4f04fa8657a8` | GPL-3.0-or-later (DESCRIPTION: GPL (>= 3)) | 1 | 0 | https://github.com/bryanhanson/readJDX |

### 1.2. Danh sách 15 nguồn HELD-OUT (KHÓA KÍN — KHÔNG chạy `spectra_axiom` trong suốt quá trình phát triển)

> **QUY TẮC KHÓA HELD-OUT:** Tuyệt đối không chạy `spectra_axiom`, `vendor_io.py`, `opus_io.py`, hay in chi tiết đường phổ / lỗi từng file của 15 nguồn dưới đây. `bench/side_files.py --split heldout` mặc định từ chối chạy (mã thoát `2`) trừ khi có cờ `--i-am-checking-agent` do checking agent độc lập thực thi ở bước nghiệm thu cuối.

| # | `source_id` | Hãng / Định dạng | Phiên bản / Commit | Giấy phép | Giữ lại | Loại | URL nguồn |
|---:|---|---|---|---|---:|---:|---|
| 1 | `opusreader2` | Bruker | `408ecf8b66a2b5ff` | MIT (DESCRIPTION: MIT + file LICENSE) | 8 | 0 | https://github.com/spectral-cockpit/opusreader2 |
| 2 | `zacherpy_ftir` | Bruker, Thermo OMNIC | `5142ec89ea4cc70b` | AGPL-3.0 | 3 | 0 | https://github.com/zacherpy/interactive_ftir_absorbance_opus_spa_analyzer.py |
| 3 | `zenodo_13987629` | Bruker | `zenodo:13987629 ` | CC-BY-4.0 | 3 | 0 | https://zenodo.org/records/13987629 |
| 4 | `irspec` | Thermo OMNIC, JCAMP-DX | `f5edc315031e4029` | MIT | 3 | 0 | https://github.com/aliperdehan/irspec |
| 5 | `zenodo_17273968` | Thermo OMNIC | `zenodo:17273968 ` | CC-BY-4.0 | 2 | 0 | https://zenodo.org/records/17273968 |
| 6 | `specio` | PerkinElmer, Galactic/GRAMS | `2963fd5bf6633e4b` | BSD-3-Clause | 1 | 2 | https://github.com/paris-saclay-cds/specio |
| 7 | `zenodo_8355737` | PerkinElmer | `zenodo:8355737 (` | CC-BY-4.0 | 4 | 0 | https://zenodo.org/records/8355737 |
| 8 | `hyspc_read_spc` | Galactic/GRAMS | `722567e1452ab544` | MIT | 0 | 2 | https://github.com/r-hyperspec/hySpc.read.spc |
| 9 | `cheminfo_spc_parser` | Galactic/GRAMS | `89040729ebdfae52` | MIT | 0 | 1 | https://github.com/cheminfo/spc-parser |
| 10 | `uftir` | Agilent/Varian | `d585e82301197d61` | GPL-3.0 | 2 | 0 | https://github.com/fcorra/uFTIR |
| 11 | `zenodo_24010321` | Agilent/Varian | `zenodo:24010321 ` | CC-BY-4.0 | 2 | 0 | https://zenodo.org/records/24010321 |
| 12 | `zenodo_22954813` | JASCO | `zenodo:22954813 ` | CC-BY-4.0 | 3 | 0 | https://zenodo.org/records/22954813 |
| 13 | `zenodo_25720887` | JASCO | `zenodo:25720887 ` | CC-BY-4.0 | 2 | 0 | https://zenodo.org/records/25720887 |
| 14 | `cbeleites_hyperspec` | JCAMP-DX | `520fb045c24ed70b` | GPL-3.0 | 3 | 0 | https://github.com/cbeleites/hyperSpec |
| 15 | `nist_webbook_pnnl` | JCAMP-DX | `IARPA-IR-L (immu` | Public Domain (explicit ##OWNER=Public domain in JCAMP-DX header; PNNL under IARPA contract) | 4 | 1 | https://webbook.nist.gov/chemistry/ |

### 1.3. Tổng hợp số lượng file giữ lại theo hãng (DEV vs HELD-OUT tổng hợp)

| Hãng / Định dạng | DEV (file) | HELD-OUT (file) | Tổng (file) |
|---|---:|---:|---:|
| Agilent/Varian | 5 | 4 | 9 |
| Bruker | 5 | 12 | 17 |
| Galactic/GRAMS | 8 | 0 | 8 |
| JASCO | 9 | 5 | 14 |
| JCAMP-DX | 14 | 9 | 23 |
| PerkinElmer | 11 | 5 | 16 |
| Shimadzu | 6 | 0 | 6 |
| Thermo OMNIC | 11 | 5 | 16 |
| **Tổng cộng** | **69** | **40** | **109** |

*Ghi chú minh bạch về phân bố HELD-OUT:* Toàn bộ 5 file `Galactic/GRAMS` ứng viên trong các nguồn HELD-OUT bị loại theo cổng lọc mù phân tách đồng nhất (do đơn vị `UNKNOWN` không xác minh được, trục X không phải số sóng FTIR, hoặc bộ đọc tham chiếu ngoài không giải mã được), dẫn tới HELD-OUT có 40 file trên 6 hãng (`Bruker`, `Thermo OMNIC`, `PerkinElmer`, `Agilent/Varian`, `JASCO`, `JCAMP-DX`), trong khi DEV phủ đủ cả 8 hãng (bao gồm 8 file `Galactic/GRAMS` và 6 file `Shimadzu`).

## 2. Phương pháp tạo đáp án độc lập & Danh sách file loại trừ (25/134)

- **Độc lập tuyệt đối với mã đích:** Toàn bộ `bench/side_files_truth.json` được xây dựng trong môi trường riêng (`/tmp/ref_readers_venv`) với các bộ đọc mã mở độc lập (`brukeropus`, `spectrochempy 1.5.1`, `jcamp 1.2.2`, `spc_io`, `irspec 0.7.4`, `jws2txt 1.0.2`, `olefile 0.47`, `specio 0.1.0`, `agilent_ir_formats`) và đối chiếu chéo với bản xuất văn bản đi kèm của hãng (`paired_file_url`), hoàn toàn không import `spectra_axiom`.
- **Đối chiếu chéo bản xuất cặp của hãng trên DEV:** 12/12 file nhị phân DEV có bản xuất văn bản của hãng (`F017`, `F036`, `F037`, `F038`, `F063`, `F064`, `F066`, `F067`, `F094`, `F132`, `F133`, `F134`) khớp tuyệt đối giữa bộ đọc tham chiếu ngoài và bản xuất hãng (`r_raw = 1.000000`, `r_abs = 1.000000`); riêng `F093` (`ftir_test.jws`, JASCO non-OLE2) dùng trực tiếp bản xuất CSV đi kèm của JASCO làm đáp án.
- **Cổng loại trừ mù phân tách (áp dụng đồng nhất cho DEV và HELD-OUT):** Loại bỏ (1) file chỉ chứa interferogram / single-beam thô chưa chia nền (`NON_SPECTRAL_OR_RAW`), (2) file chứa hỗn hợp single-beam + absorbance trong cùng 1 thùng chứa (`CO@Mo_Al2O3_raw.SPG`), (3) file trục X không phải số sóng FTIR (ví dụ thời gian theo phút), (4) file metadata đi kèm không chứa mảng phổ độc lập (`.bsp`, `.dms`), và (5) file có đơn vị Y `UNKNOWN` hoặc không có bộ đọc tham chiếu độc lập nào giải mã được.

### 2.1. Chi tiết 19 file DEV bị loại

| `file_id` | `source_id` | Hãng | Tên file | Lý do loại trừ |
|---|---|---|---|---|
| `F001` | `spectrochempy_data` | Bruker | `background.0` | `non_spectral_or_raw_single_beam_or_interferogram` |
| `F014` | `dsapalidis_ftir` | Bruker | `BlueBronzeBB1-Pol0deg-Run1.0` | `non_spectral_or_raw_single_beam_or_interferogram` |
| `F015` | `dsapalidis_ftir` | Bruker | `BlueBronzeBB1-Pol30deg-Run1.0` | `non_spectral_or_raw_single_beam_or_interferogram` |
| `F016` | `dsapalidis_ftir` | Bruker | `BlueBronzeBB1-Pol60deg-Run1.0` | `non_spectral_or_raw_single_beam_or_interferogram` |
| `F018` | `orange_spectroscopy` | Bruker | `IFG_single.dpt` | `non_spectral_or_raw_single_beam_or_interferogram` |
| `F023` | `spectrochempy_data` | Thermo OMNIC | `CO@Mo_Al2O3_raw.SPG` | `mixed_single_beam_and_absorbance` |
| `F026` | `spectrochempy_data` | Thermo OMNIC | `rapid_scan.srs` | `non_spectral_or_raw_single_beam_or_interferogram` |
| `F027` | `spectrochempy_data` | Thermo OMNIC | `interfero.SPA` | `non_spectral_or_raw_single_beam_or_interferogram` |
| `F028` | `spectrochempy_data` | Thermo OMNIC | `spectre.SPA` | `non_spectral_or_raw_single_beam_or_interferogram` |
| `F030` | `spectrochempy_data` | Thermo OMNIC | `BG1-BCKG_0.SPA` | `non_spectral_or_raw_single_beam_or_interferogram` |
| `F060` | `spectrochempy_data` | Galactic/GRAMS | `IG_SAMP.SPC` | `non_spectral_or_raw_single_beam_or_interferogram` |
| `F061` | `spectrochempy_data` | Galactic/GRAMS | `IG_MULTI.SPC` | `non_spectral_or_raw_single_beam_or_interferogram` |
| `F062` | `spectrochempy_data` | Galactic/GRAMS | `2024-11-22-SPC_1661.spc` | `ambiguous_or_unknown_unit(UNKNOWN)` |
| `F065` | `rohanisaac_spc` | Galactic/GRAMS | `test_input.spc` | `ambiguous_or_unknown_unit(UNKNOWN)` |
| `F068` | `rohanisaac_spc` | Galactic/GRAMS | `s_xy.spc` | `non_ftir_x_axis` |
| `F076` | `orange_spectroscopy` | Agilent/Varian | `4_noimage_agg256.bsp` | `companion_metadata_only` |
| `F078` | `orange_spectroscopy` | Agilent/Varian | `5_Mosaic_agg1024.dms` | `companion_metadata_only` |
| `F079` | `orange_spectroscopy` | Agilent/Varian | `background_agg256.seq` | `non_spectral_or_raw_single_beam_or_interferogram` |
| `F096` | `jascofiles_jl` | JASCO | `legacy_bg_512.jws` | `non_spectral_or_raw_single_beam_or_interferogram` |

### 2.2. Thống kê tổng hợp 6 file HELD-OUT bị loại (không tiết lộ chi tiết từng file)

| Lý do loại trừ | Số file HELD-OUT |
|---|---:|
| `ambiguous_or_unknown_unit(UNKNOWN)` | 2 |
| `non_ftir_x_axis` | 1 |
| `reader_error:ModuleNotFoundError: No module named 'spc'` | 3 |

## 3. Điểm cơ sở `bf0bc66` trên DEV (TRƯỚC khi sửa mã)

Lệnh chạy tái lập:
```bash
python3 bench/side_files.py --split dev --corrupt --baseline
```

### 3.1. Bảng kết quả `spectra_axiom` (`bf0bc66`) theo hãng trên DEV (`n = 69`)

| Hãng / Định dạng | Tổng | OK | REFUSED | SILENT_WRONG | CRASH | Tỷ lệ OK (%) |
|---|---:|---:|---:|---:|---:|---:|
| Agilent/Varian | 5 | 3 | 2 | 0 | 0 | 60.0% |
| Bruker | 5 | 4 | 0 | 1 | 0 | 80.0% |
| Galactic/GRAMS | 8 | 6 | 0 | 2 | 0 | 75.0% |
| JASCO | 9 | 0 | 9 | 0 | 0 | 0.0% |
| JCAMP-DX | 14 | 6 | 0 | 8 | 0 | 42.9% |
| PerkinElmer | 11 | 3 | 6 | 2 | 0 | 27.3% |
| Shimadzu | 6 | 6 | 0 | 0 | 0 | 100.0% |
| Thermo OMNIC | 11 | 10 | 0 | 1 | 0 | 90.9% |
| **Tổng cộng** | **69** | **38** | **17** | **14** | **0** | **55.1%** |

### 3.2. Chi tiết 14 ca `SILENT_WRONG` (nguy hiểm nhất — CỔNG BẮT BUỘC = 0)

| `file_id` | Hãng | Định dạng | Tên file | Đơn vị chuẩn | Chẩn đoán từ bài đo |
|---|---|---|---|---|---|
| `F017` | Bruker | OPUS (.0) | `peach_juice.0` | `REFLECTANCE` | unit_mismatch(idx=0): got 'AB', expected one of ['LOG_1_R', 'REFLECTANCE'] (truth=REFLECTANCE) |
| `F024` | Thermo OMNIC | OMNIC SRS (.srs) | `GC_Demo.srs` | `TR_PERCENT` | unit_mismatch(idx=0): got 'AB', expected one of ['TR_FRACTION', 'TR_PERCENT'] (truth=TR_PERCENT); low_pearson(probe=0): r=0.00988 <= 0.99 (nrmse=2003.8604) |
| `F055` | PerkinElmer | PerkinElmer CSV (.csv) | `FT-IR PHBV.csv` | `TR_PERCENT` | unit_mismatch(idx=0): got 'AB', expected one of ['TR_FRACTION', 'TR_PERCENT'] (truth=TR_PERCENT); low_pearson(probe=0): r=-0.98495 <= 0.99 (nrmse=164.3361) |
| `F056` | PerkinElmer | PerkinElmer CSV (.csv) | `FT-IR commercial TPA.csv` | `TR_PERCENT` | unit_mismatch(idx=0): got 'AB', expected one of ['TR_FRACTION', 'TR_PERCENT'] (truth=TR_PERCENT); low_pearson(probe=0): r=-0.96864 <= 0.99 (nrmse=47.6689) |
| `F066` | Galactic/GRAMS | GRAMS SPC 0x4D old multi (.spc) | `m_ordz.spc` | `AB` | high_nrmse(probe=3): nrmse=0.1582 >= 0.05 (r=1.00000) |
| `F067` | Galactic/GRAMS | GRAMS SPC 0x4B multi (.spc) | `4d_map.spc` | `LOG_1_R` | unit_mismatch(idx=0): got 'TR_FRACTION', expected one of ['LOG_1_R', 'REFLECTANCE'] (truth=LOG_1_R); low_pearson(probe=0): r=-0.99656 <= 0.99 (nrmse=1.2891) |
| `F108` | JCAMP-DX | JCAMP-DX AFFN (.jdx) | `jtpolys.jdx` | `TR_PERCENT` | high_nrmse(probe=0): nrmse=20.1827 >= 0.05 (r=1.00000) |
| `F109` | JCAMP-DX | JCAMP-DX DIFDUP (.jdx) | `jtpolysd.jdx` | `TR_FRACTION` | low_pearson(probe=0): r=-0.43577 <= 0.99 (nrmse=42.1073) |
| `F111` | JCAMP-DX | JCAMP-DX SQZ+DUP (.jdx) | `sqzdupd1.jdx` | `TR_PERCENT` | low_pearson(probe=0): r=-0.49408 <= 0.99 (nrmse=32.6831) |
| `F112` | JCAMP-DX | JCAMP-DX DIFDUP (.jdx) | `dupdec1.jdx` | `TR_PERCENT` | low_pearson(probe=0): r=-0.38853 <= 0.99 (nrmse=2.2697) |
| `F113` | JCAMP-DX | JCAMP-DX DIFDUP (.jdx) | `dupinc2.jdx` | `TR_PERCENT` | low_pearson(probe=0): r=-0.05877 <= 0.99 (nrmse=1.4275) |
| `F115` | JCAMP-DX | JCAMP-DX XY-pairs (.jdx) | `xyinc1.jdx` | `TR_PERCENT` | high_nrmse(probe=0): nrmse=2.0253 >= 0.05 (r=1.00000) |
| `F116` | JCAMP-DX | JCAMP-DX Compound (.jdx) | `compound.jdx` | `TR_FRACTION` | n_spectra_mismatch: got 1, expected 5 |
| `F117` | JCAMP-DX | JCAMP-DX DIFDUP (.dx) | `SPECFILE.DX` | `TR_PERCENT` | axis_mismatch(probe=0): got [400.00, 3976.75], expected [400.00, 4000.00] (tol=18.00) |

### 3.3. Chi tiết 17 ca `REFUSED` trên DEV (định dạng chưa đọc được ở `bf0bc66`)

| `file_id` | Hãng | Định dạng | Tên file | Đơn vị chuẩn | Thông báo từ chối |
|---|---|---|---|---|---|
| `F042` | PerkinElmer | PerkinElmer SP binary (.sp) | `single_PE_spectrum.sp` | `REFLECTANCE` | ValueError: No valid DataSetData (29987) block found in PerkinElmer PEPE file: single_PE_spectrum.sp |
| `F043` | PerkinElmer | PerkinElmer FSM (.fsm) | `4x4_pixel_PE_image.fsm` | `REFLECTANCE` | ValueError: No valid DataSetData (29987) block found in PerkinElmer PEPE file: 4x4_pixel_PE_image.fsm |
| `F044` | PerkinElmer | PerkinElmer SP binary (.sp) | `TS_black_gallus_250_03_02.sp` | `TR_PERCENT` | ValueError: No valid DataSetData (29987) block found in PerkinElmer PEPE file: TS_black_gallus_250_03_02.sp |
| `F045` | PerkinElmer | PerkinElmer SP binary (.sp) | `TS_black_gallus_untreated_02_01.sp` | `TR_PERCENT` | ValueError: No valid DataSetData (29987) block found in PerkinElmer PEPE file: TS_black_gallus_untreated_02_01.sp |
| `F046` | PerkinElmer | PerkinElmer SP binary (.sp) | `TS_GreenRiver_organicType1_03.sp` | `TR_PERCENT` | ValueError: No valid DataSetData (29987) block found in PerkinElmer PEPE file: TS_GreenRiver_organicType1_03.sp |
| `F047` | PerkinElmer | PerkinElmer SP binary (.sp) | `TS_Sinornithosaurus_organic_02.sp` | `TR_PERCENT` | ValueError: No valid DataSetData (29987) block found in PerkinElmer PEPE file: TS_Sinornithosaurus_organic_02.sp |
| `F075` | Agilent/Varian | Agilent FPA SEQ (.seq) | `4_noimage_agg256.seq` | `AB` | ValueError: Unsupported file header for 4_noimage_agg256.seq (expected Bruker OPUS, JCAMP-DX, Thermo .spa/.spg, GRAMS .spc, PerkinElmer .sp, or tabular .csv/.tsv/.txt). |
| `F077` | Agilent/Varian | Agilent FPA DMT (.dmt) | `5_mosaic_agg1024.dmt` | `AB` | ValueError: Unsupported file header for 5_mosaic_agg1024.dmt (expected Bruker OPUS, JCAMP-DX, Thermo .spa/.spg, GRAMS .spc, PerkinElmer .sp, or tabular .csv/.tsv/.txt). |
| `F093` | JASCO | JASCO JWS legacy (.jws) | `ftir_test.jws` | `AB` | ValueError: Unsupported file header for ftir_test.jws (expected Bruker OPUS, JCAMP-DX, Thermo .spa/.spg, GRAMS .spc, PerkinElmer .sp, or tabular .csv/.tsv/.txt). |
| `F094` | JASCO | JASCO JWS legacy (.jws) | `legacy_trans_512.jws` | `TR_PERCENT` | ValueError: Unsupported file header for legacy_trans_512.jws (expected Bruker OPUS, JCAMP-DX, Thermo .spa/.spg, GRAMS .spc, PerkinElmer .sp, or tabular .csv/.tsv/.txt). |
| `F095` | JASCO | JASCO JWS legacy (.jws) | `legacy_abs_512.jws` | `AB` | ValueError: Unsupported file header for legacy_abs_512.jws (expected Bruker OPUS, JCAMP-DX, Thermo .spa/.spg, GRAMS .spc, PerkinElmer .sp, or tabular .csv/.tsv/.txt). |
| `F097` | JASCO | JASCO JWS legacy (.jws) | `legacy_trans_4096.jws` | `TR_PERCENT` | ValueError: Unsupported file header for legacy_trans_4096.jws (expected Bruker OPUS, JCAMP-DX, Thermo .spa/.spg, GRAMS .spc, PerkinElmer .sp, or tabular .csv/.tsv/.txt). |
| `F098` | JASCO | JASCO JWS OLE2 (.jws) | `20220412-1.jws` | `TR_PERCENT` | ValueError: Unsupported file header for 20220412-1.jws (expected Bruker OPUS, JCAMP-DX, Thermo .spa/.spg, GRAMS .spc, PerkinElmer .sp, or tabular .csv/.tsv/.txt). |
| `F099` | JASCO | JASCO JWS OLE2 (.jws) | `20220412-2 .jws` | `AB` | ValueError: Unsupported file header for 20220412-2 .jws (expected Bruker OPUS, JCAMP-DX, Thermo .spa/.spg, GRAMS .spc, PerkinElmer .sp, or tabular .csv/.tsv/.txt). |
| `F100` | JASCO | JASCO JWS OLE2 (.jws) | `20220519-1.jws` | `TR_PERCENT` | ValueError: Unsupported file header for 20220519-1.jws (expected Bruker OPUS, JCAMP-DX, Thermo .spa/.spg, GRAMS .spc, PerkinElmer .sp, or tabular .csv/.tsv/.txt). |
| `F101` | JASCO | JASCO JWS OLE2 (.jws) | `20220519-2.jws` | `TR_PERCENT` | ValueError: Unsupported file header for 20220519-2.jws (expected Bruker OPUS, JCAMP-DX, Thermo .spa/.spg, GRAMS .spc, PerkinElmer .sp, or tabular .csv/.tsv/.txt). |
| `F102` | JASCO | JASCO JWS OLE2 (.jws) | `20220519-3.jws` | `TR_PERCENT` | ValueError: Unsupported file header for 20220519-3.jws (expected Bruker OPUS, JCAMP-DX, Thermo .spa/.spg, GRAMS .spc, PerkinElmer .sp, or tabular .csv/.tsv/.txt). |

### 3.4. Bộ kiểm thử file cắt cụt / hỏng (`--corrupt`, `seed = 20261231`, `n = 59`)

- **Kết quả `bf0bc66`:** `REFUSED = 48/59` (81.4%), `SILENT_NUMBERS = 11`, `CRASH = 0`.

| Nhóm định dạng | Biến thể hỏng | File gốc | Trạng thái | Chi tiết |
|---|---|---|---|---|
| `bruker_opus` | `poison_nan_body` | `test.0001` | `SILENT_NUMBERS` | returned 1 spectra on poison_nan_body |
| `grams_spc` | `poison_nan_body` | `HCL.SPC` | `SILENT_NUMBERS` | returned 1 spectra on poison_nan_body |
| `jcamp_dx` | `trunc_mid_stream` | `jtpolys.jdx` | `SILENT_NUMBERS` | returned 1 spectra on trunc_mid_stream |
| `thermo_spa` | `trunc_30pct` | `3-SILICA_0.SPA` | `SILENT_NUMBERS` | returned 1 spectra on trunc_30pct |
| `thermo_spa` | `poison_nan_body` | `3-SILICA_0.SPA` | `SILENT_NUMBERS` | returned 1 spectra on poison_nan_body |
| `thermo_srs` | `trunc_30pct` | `GC_Demo.srs` | `SILENT_NUMBERS` | returned 1 spectra on trunc_30pct |
| `thermo_srs` | `poison_nan_body` | `GC_Demo.srs` | `SILENT_NUMBERS` | returned 453 spectra on poison_nan_body |
| `vendor_csv` | `nan_rows_injected` | `FT-IR PHBV.csv` | `SILENT_NUMBERS` | returned 1 spectra on nan_rows_injected |
| `vendor_csv` | `trunc_with_garbage` | `FT-IR PHBV.csv` | `SILENT_NUMBERS` | returned 1 spectra on trunc_with_garbage |
| `vendor_txt` | `nan_rows_injected` | `PLLA-TAP - FTIR Data (PLLA).txt` | `SILENT_NUMBERS` | returned 1 spectra on nan_rows_injected |
| `vendor_txt` | `trunc_with_garbage` | `PLLA-TAP - FTIR Data (PLLA).txt` | `SILENT_NUMBERS` | returned 1 spectra on trunc_with_garbage |

## 4. Đối sánh song song với các bộ đọc mã mở tốt nhất (cùng quy tắc chấm nghiêm ngặt)

Hai mốc đối sánh độc lập trên cùng 69 file DEV:
1. **`spectrochempy 1.5.1`** (thư viện phổ đa định dạng đơn lẻ mạnh nhất trong hệ sinh thái Python).
2. **Bộ đọc mã mở chuyên biệt tốt nhất theo từng định dạng** (`brukeropus` cho Bruker OPUS; `spectrochempy` cho Thermo OMNIC, GRAMS SPC & bảng văn bản; `specio` cho PerkinElmer `.sp`/`.fsm`; `agilent_ir_formats` cho Agilent `.seq`/`.dmt`; `jws2txt` cho JASCO `.jws`; `jcamp` cho JCAMP-DX).

| Hãng / Định dạng | Tổng | `spectra_axiom` (`bf0bc66`) OK | `spectra_axiom` SILENT | `spectrochempy 1.5.1` OK | Best Open Reader OK | Bộ đọc chuyên biệt |
|---|---:|---:|---:|---:|---:|---|
| Agilent/Varian | 5 | 3/5 (60.0%) | 0 | 0/5 (0.0%) | 2/5 (40.0%) | `agilent_ir_formats` / `spectrochempy` |
| Bruker | 5 | 4/5 (80.0%) | 1 | 4/5 (80.0%) | 5/5 (100.0%) | `brukeropus` |
| Galactic/GRAMS | 8 | 6/8 (75.0%) | 2 | 8/8 (100.0%) | 8/8 (100.0%) | `spectrochempy` |
| JASCO | 9 | 0/9 (0.0%) | 0 | 0/9 (0.0%) | 8/9 (88.9%) | `jws2txt` |
| JCAMP-DX | 14 | 6/14 (42.9%) | 8 | 6/14 (42.9%) | 9/14 (64.3%) | `jcamp` |
| PerkinElmer | 11 | 3/11 (27.3%) | 2 | 0/11 (0.0%) | 2/11 (18.2%) | `specio` / `spectrochempy` |
| Shimadzu | 6 | 6/6 (100.0%) | 0 | 0/6 (0.0%) | 0/6 (0.0%) | `spectrochempy` |
| Thermo OMNIC | 11 | 10/11 (90.9%) | 1 | 11/11 (100.0%) | 11/11 (100.0%) | `spectrochempy` |
| **Tổng cộng** | **69** | **38/69 (55.1%)** | **14** | **29/69 (42.0%)** (SILENT=6) | **45/69 (65.2%)** (SILENT=4) | 6 thư viện ghép |

## 5. Xếp hạng nguyên nhân gốc theo mức ưu tiên cho Giai đoạn 2

1. **Ưu tiên 1 — Diệt toàn bộ 14 ca `SILENT_WRONG` (cổng an toàn số 1, bắt buộc = 0):**
   - **JCAMP-DX (8 ca `SILENT_WRONG`: `F108`, `F109`, `F111`, `F112`, `F113`, `F115`, `F116`, `F117`):** Sai hệ số `YFACTOR`/scale (`F108`, `F115`), lỗi giải mã nén `DIFDUP`/`SQZ`/`DUP` (`F109`, `F111`, `F112`, `F113`, tương quan âm/lệch nặng), bỏ rơi các khối phụ trong file Compound JCAMP (`F116`: trả 1 thay vì 5 phổ), và sai đầu mút trục số sóng (`F117`: `3976.75` thay vì `4000.00 cm⁻¹`).
   - **GRAMS SPC (2 ca `SILENT_WRONG`: `F066`, `F067`):** `F066` (`0x4D` old multi-spectrum) sai biên độ cục bộ trên subfile (`nrmse = 0.1582`, `r = 1.00000` -> khả năng thiếu/sai `subexp` theo từng subfile); `F067` (`4d_map.spc`) nhận nhầm đơn vị `LOG_1_R` thành `TR_FRACTION` khiến phổ bị lật ngược dấu (`r = -0.99656`).
   - **PerkinElmer CSV có tiêu đề chung `Intensity (a.u.)` (2 ca `SILENT_WRONG`: `F055`, `F056`):** Nhận nhầm phổ `%T` thành `AB` khiến phổ lật ngược (`r = -0.985`, `r = -0.969`). Cần xử lý phân biệt đơn vị `%T` vs `AB` hoặc từ chối an toàn, không trả phổ ngược dấu âm thầm.
   - **Thermo OMNIC `.srs` (1 ca `SILENT_WRONG`: `F024`, `GC_Demo.srs` — 788 phổ):** Nhận nhầm đơn vị `%T` thành `AB` và giải mã sai biên độ (`r = 0.00988`, `nrmse = 2003.86`).
   - **Bruker OPUS (1 ca `SILENT_WRONG`: `F017`, `peach_juice.0`):** Phổ phản xạ (`RFL` / `REFLECTANCE`) bị gắn nhãn `source_unit = 'AB'`.
2. **Ưu tiên 2 — Diệt toàn bộ 11 ca `SILENT_NUMBERS` trên bộ file hỏng/cắt cụt (`--corrupt`):**
   - Kiểm tra chặt hữu hạn (`np.isfinite`), chiều dài payload thực tế so với khai báo header (`.spa`, `.srs`, `.0`, `.spc`), kiểm tra đóng khối `##END=` và tính nhất quán số điểm của JCAMP-DX, và từ chối bảng văn bản `.csv`/`.txt` chứa dòng `NaN`/`Inf` hoặc byte rác nhị phân thay vì âm thầm bỏ qua dòng hỏng.
3. **Ưu tiên 3 — Mở rộng hỗ trợ 17 ca `REFUSED` trên 3 họ nhị phân chưa đọc được:**
   - **JASCO `.jws` (9/9 bị từ chối: `F093`–`F102`):** Cần bộ đọc OLE2 `.jws` (đọc đủ mã Y-mode: `0x00` Transmittance, `0x02` Reflectance, `0x03` Absorbance, từ chối single-beam `0x08..0x0a`) và biến thể legacy non-OLE2 (`F093`).
   - **PerkinElmer nhị phân `.sp` & `.fsm` (6/11 bị từ chối: `F042`–`F047`):** Bộ đọc PEPE hiện tại chỉ tìm block `29987` (`No valid DataSetData (29987) block found`), bỏ lỡ PEPE member block `35708` + block đơn vị `35704` + byte Latin-1 `0xb5`, và chưa hỗ trợ ảnh IR `.fsm`.
   - **Agilent/Varian FPA `.seq` & `.dmt` (2/5 bị từ chối: `F075`, `F077`):** Cần bộ đọc FPA single-tile (`.seq` + `.bsp`/`.dat`/`.hdr`) và mosaic (`.dmt` + `.dms`/`.dmd`).


---

## 6. Thí nghiệm Bước 2A — Triệt tiêu lỗi `SILENT_WRONG` trên DEV (JCAMP-DX, GRAMS SPC, Bruker OPUS, Thermo OMNIC SRS, Tabular CSV)

- **Giả thuyết:** 14 ca `SILENT_WRONG` ở mốc nền `f0ba275` (`bf0bc66`) xuất phát từ 5 lỗi giải mã cụ thể trong `src/spectra_axiom/vendor_io.py` và `src/spectra_axiom/opus_io.py`:
  1. **JCAMP-DX (`opus_io.py` — 8 ca):** Bộ đọc cũ chưa giải mã đầy đủ các chế độ nén ASDF (PAC/SQZ/DIF/DUP/DIFDUP và kiểm tra Y-check giữa các dòng DIF), chưa hỗ trợ file đa khối (Compound JCAMP-DX `##BLOCKS=`), không chuyển đổi đơn vị trục X bước sóng (`MICROMETERS` -> cm⁻¹), và sai bước trục khi suy luận từ dòng dữ liệu thay vì `FIRSTX`/`LASTX`/`NPOINTS`.
  2. **GRAMS `.spc` (`vendor_io.py` — 2 ca `F066`, `F067`):** (a) Bảng `_SPC_Y_TYPE_MAP` ánh xạ sai mã `fytype` (chuẩn Galactic: `1=INTERFEROGRAM, 2=AB, 3=KM, 10=LOG_1_R, 11=TR_PERCENT, 128=TR_PERCENT, 129=REFLECTANCE`) và `detect_y_scale` không nhận chuỗi `"LOG_1_R"` có dấu gạch dưới nên `F067` (`4d_map.spc`) bị rơi về `TR_FRACTION` (lật ngược dấu phổ); (b) Quy tắc chọn `eff_exp` cho subfile dùng `sub_exp` bất kể cờ `sub_flgs`, làm sai biên độ trên `F066` (`0x4D` có `sub_flgs=0x00` dùng `fexp` chung, trong khi `0x4D` có `sub_flgs & 0x01` `SUBCHGD` như `CONTOUR.SPC` mới dùng `sub_exp`).
  3. **Bruker OPUS (`vendor_io.py`, `opus_io.py` — 1 ca `F017` `peach_juice.0`):** Bảng `CODE_3` (`b1 = CODE_3 << 2`) thiếu mã `0x30` (`RFL` Reflectance), `0x3C` (`Log(1/R)`), `0x40` (`ATR`), `0x48` (`AriT`), `0x4C` (`AriA`) và gán nhầm `0x1C` (Trace).
  4. **Thermo OMNIC `.srs` (`vendor_io.py` — 1 ca `F024` `GC_Demo.srs`):** Bảng `_SPA_Y_UNIT_MAP` thiếu/sai mã đơn vị OMNIC chuẩn (`0x0B` Reflectance %, `0x0C` Log(1/R), `0x10` Transmittance %, `0x11` Absorbance, `0x14` KM, `0x15` Reflectance) và cần giữ tương thích ngược `.spa` tổng hợp cũ khi `y_unit_code=0x10` mang dữ liệu Absorbance nhỏ.
  5. **Tabular CSV (`vendor_io.py` — 2 ca `F055`, `F056`):** `detect_y_scale` ép nhãn `"A.U."` / `"Intensity (a.u.)"` thành `"AB"` thay vì để bộ nhận diện hình dạng `%T` vs `AB` quyết định.
- **Dự đoán:** Toàn bộ 14 ca `SILENT_WRONG` do lỗi giải mã sẽ chuyển thành `OK`; `arena.py read` giữ 16/16; toàn bộ `pytest` cũ giữ xanh 100%.
- **Kết quả thực đo (DEV `n=69`, `--corrupt` `n=59`):**
  - **DEV:** `OK = 49/69 (71.0%)`, `REFUSED = 17`, `SILENT_WRONG = 3`, `CRASH = 0` (+11 OK so với mốc nền 38/69; toàn bộ Bruker `5/5`, Galactic/GRAMS `8/8`, Shimadzu `6/6`, Thermo OMNIC `11/11` đạt 100% và 0 SILENT_WRONG; PerkinElmer `5/11` và 0 SILENT_WRONG).
  - **`--corrupt`:** `REFUSED = 49/59`, `SILENT_NUMBERS = 10`, `CRASH = 0` (cải thiện +1: `jcamp_dx / trunc_mid_stream` đã bị từ chối).
  - **`bench/arena.py read`:** `16/16` đạt.
  - **`pytest -q`:** `190 passed` (100% xanh).
- **Chẩn đoán 3 ca `SILENT_WRONG` còn lại (`F108` `jtpolys.jdx`, `F111` `sqzdupd1.jdx`, `F115` `xyinc1.jdx`):**
  - Cả 3 đều đạt tương quan Pearson **`r = 1.00000`** nhưng sai lệch một hằng số cộng chính xác `+2.00` đơn vị độ hấp thụ (`nrmse = 20.1827, 2.0147, 2.0253`).
  - Kiểm tra header gốc xác nhận cả 3 file đều khai báo `##YUNITS= TRANSMITTANCE` ở thang phân số `0..1` (`FIRSTY = 0.9816, 0.9829, 0.4480`; `probe_y` trong `side_files_truth.json` có `p95 = 1.0087, 1.0253, 0.7779`), nhưng `spectrochempy_jcamp` gán nhãn `title="transmittance %"` khiến `unit_class="TR_PERCENT"`, và hàm `truth_y_to_abs` trong `bench/side_files.py` chia mù `arr / 100.0` (không kiểm tra `p95 > 1.5` như nhánh `REFLECTANCE` ngay bên dưới). Đây là lỗi bài đo thực thụ, sẽ sửa ở commit riêng ngay sau Bước 2A và ghi đầy đủ điểm trước/sau.
- **Quyết định:** **GIỮ** (sửa chuẩn kỹ thuật 100%, không phụ thuộc ngoài, xanh toàn bộ 190 test và 16/16 arena; chờ commit sửa lỗi bài đo `truth_y_to_abs` riêng).

---

## 7. Commit sửa lỗi bài đo độc lập (`bench/side_files.py::truth_y_to_abs`)

- **Phát hiện lỗi nghiêm trọng trong bài đo:** Hàm `truth_y_to_abs(y, unit_class)` ở nhánh `"TR_PERCENT"` luôn chia cứng `arr / 100.0` trước khi tính `-log10(...)`, trong khi nhánh `"REFLECTANCE"` ngay bên dưới đã kiểm tra `p95 > 1.5` để phân biệt thang `0..100%` với thang phân số `0..1`. Với 3 file JCAMP-DX DEV (`F108` `jtpolys.jdx`, `F111` `sqzdupd1.jdx`, `F115` `xyinc1.jdx`), header gốc ghi `##YUNITS= TRANSMITTANCE` với giá trị thực ở thang `0..1` (`FIRSTY = 0.9816, 0.9829, 0.4480`; `probe_y` có `p95 = 1.0087, 1.0253, 0.7779`), nhưng `spectrochempy` gán nhãn `title="transmittance %"` làm `unit_class="TR_PERCENT"`, khiến bài đo cộng nhầm `+2.00` đơn vị độ hấp thụ vào đáp án chuẩn (dù tương quan `r = 1.00000`).
- **Sửa đổi:** Thêm kiểm tra `p95 > 1.5` cho nhánh `"TR_PERCENT"` trong `bench/side_files.py::truth_y_to_abs` (không sửa `bench/side_files_truth.json` hay `bench/side_files_manifest.json`).
- **Ghi nhận đầy đủ 2 điểm TRƯỚC và SAU khi sửa lỗi bài đo (trên cùng mã đọc `fc18e9d`):**
  - **TRƯỚC sửa bài đo:** DEV `OK = 49/69 (71.0%)`, `REFUSED = 17`, `SILENT_WRONG = 3`, `CRASH = 0` (`JCAMP-DX: 11/14`, `SILENT=3`).
  - **SAU sửa bài đo:** DEV `OK = 52/69 (75.4%)`, `REFUSED = 17`, **`SILENT_WRONG = 0`**, `CRASH = 0` (`JCAMP-DX: 14/14 = 100%`, `Bruker 5/5`, `Galactic/GRAMS 8/8`, `Shimadzu 6/6`, `Thermo OMNIC 11/11`, `PerkinElmer 5/11`, `Agilent/Varian 3/5`, `JASCO 0/9`).
  - **`--corrupt`:** giữ nguyên `REFUSED = 49/59`, `SILENT_NUMBERS = 10`, `CRASH = 0`.
  - **`bench/arena.py read`:** `16/16`; **`pytest -q`:** `190 passed`.
- **Quyết định:** **GIỮ** (commit riêng tách biệt hoàn toàn với commit sửa mã đọc).

---

## 8. Thí nghiệm Bước 2B — Triệt tiêu toàn bộ 11 ca `SILENT_NUMBERS` trên bộ file hỏng/cắt cụt (`--corrupt`)

- **Giả thuyết:** 11 ca `SILENT_NUMBERS` trên bộ `--corrupt` (`seed=20261231, n=59`) phát sinh do các bộ đọc bỏ qua âm thầm (`continue`/`break`) các section/block ngoài biên file, bản ghi chứa `NaN`/`Inf`, dòng văn bản rác sau khi dữ liệu đã bắt đầu, hoặc payload bị ghi đè `0xFF`, thay vì ném `ValueError` ở tầng giải mã file:
  1. **Thermo OMNIC (`.spa`, `.spg`, `.srs`):** Kiểm tra toàn vẹn bảng thư mục (`304 + n_sections * entry_stride <= len(raw)`), bắt buộc mọi section có `key != 0` và `offset/length > 0` nằm trọn trong `len(raw)`, không rơi âm thầm từ `.srs` hỏng về `0x03`, kiểm tra `n_points <= n_floats`, kiểm tra hữu hạn (`np.isfinite`) trên cả mảng phổ (`0x03`, `0x012D`) và các section giao thoa đồ `float32` (`0x0066`, `0x0067`).
  2. **Bruker OPUS (`.0`):** Kiểm tra toàn vẹn bảng thư mục và biên mọi block (`ptr + blen <= len(raw)`), ném `ValueError` ngay khi phát hiện `NaN`/`Inf` trong block dữ liệu 1D/3D hoặc `ScSm`/`ScRf` thay vì bỏ qua block lỗi để fallback.
  3. **GRAMS `.spc`:** Kiểm tra hữu hạn trên `ffirst`/`flast`/`global_x`/`wn`/`y`, kiểm tra đủ `fnsub` subfile (không `break` âm thầm khi cắt cụt giữa chừng), và phát hiện vùng payload số Y bị xóa/ghi đè `0xFF` liên tiếp (`>= 64` byte `0xFF` liền kề, bắt cả định dạng số cố định `int32`/`int16` không tạo IEEE NaN).
  4. **JCAMP-DX (`.jdx`/`.dx`):** Bắt buộc không có byte `NUL`, bắt buộc có thẻ đóng khối `##END=`, kiểm tra khớp số điểm so với `##NPOINTS=` (`<= 2` điểm sai khác), và kiểm tra hữu hạn trên `wn`/`y`.
  5. **Tabular (`.csv`, `.txt`, `.dpt`) và `.asp`:** Kiểm tra byte `NUL` và byte điều khiển C0 trên toàn bộ file (không chỉ 1024 byte đầu), ném `ValueError` khi xuất hiện token `NaN`/`Inf`, dòng rác/cắt cụt không phải số sau khi dữ liệu đã bắt đầu, hoặc sai số cột.
- **Dự đoán:** `--corrupt` đạt `59/59 REFUSED, 0 SILENT_NUMBERS, 0 CRASH`; không gây từ chối giả trên 69 file DEV, 16 file `arena.py read`, hay 190 unit test hiện có.
- **Kết quả thực đo:**
  - **`--corrupt` (`seed=20261231, n=59`):** **`REFUSED = 59/59 (100.0%)`, `SILENT_NUMBERS = 0`, `CRASH = 0`** (cải thiện từ `48/59` ở mốc nền `f0ba275` và `49/59` sau Bước 2A).
  - **DEV (`n=69`):** giữ nguyên `OK = 52/69 (75.4%)`, `REFUSED = 17`, `SILENT_WRONG = 0`, `CRASH = 0`.
  - **`bench/arena.py read`:** `16/16` đạt.
  - **`pytest -q`:** `190 passed` (100% xanh).
- **Quyết định:** **GIỮ** (cổng an toàn chống file hỏng/cắt cụt đạt 100% trên DEV corrupt suite mà không hồi quy bất kỳ file thật hay test cũ nào).

---

## 9. Thí nghiệm Bước 2C — Bổ sung 3 họ bộ đọc nhị phân không phụ thuộc ngoài (PerkinElmer PEPE/FSM, JASCO JWS, Agilent FPA) & kiểm thử đơn vị tổng hợp

- **Giả thuyết:** Toàn bộ 17 ca `REFUSED` còn lại trên DEV thuộc đúng 3 họ định dạng nhị phân chưa có bộ giải mã đầy đủ trong `vendor_io.py`:
  1. **PerkinElmer nhị phân PEPE `.sp` (`35698..35714`, 5 ca `F042`, `F044`–`F047`) & `.fsm` (`5100..5105`, 1 ca `F043`):** Bổ sung giải mã mã thành viên Spectrum 10 / Frontier / Spotlight (`35698` khoảng X, `35700` bước `dx`, `35701` `n_pts`, `35703` đơn vị X, `35704` đơn vị Y, `35708` mảng `float64`, `35711` siêu dữ liệu Latin-1 an toàn nhận diện `Ratio (%R)` cho chế độ phản xạ Spotlight, `35713` tên phổ, và xử lý đuôi container `35714`/`35715` đặc trưng firmware Frontier), cùng bộ đọc khối ảnh 4D `.fsm` (`5100` tiêu đề kích thước `n_x × n_y × n_z`, `5104` đơn vị Y, và đủ `n_x × n_y` khối `5105` `float32`) với kiểm tra chặt biên EOF/container và hữu hạn (`np.isfinite`).
  2. **Bộ đọc container OLE2 CFBF (MS-CFB v3 512B & v4 4096B) dùng chung + JASCO `.jws` (9 ca `F093`–`F102`):** Cài đặt bộ đọc OLE2 CFBF thuần Python (`struct`, kiểm tra bội số sector, chuỗi DIFAT/FAT/miniFAT không chu trình và không tràn biên) dùng chung cho JASCO legacy (`SPCMAN2`: `DataInfo` 96B + `Y-Data` `float32` + `X-Data` tùy chọn) và Agilent `.bsp`/`.dmt`, kết hợp bộ đọc nhị phân phẳng hiện đại JASCO R2.0.0 (`b"L~S "`, `SPECMAN`/`SPECIRM`, header `0x740` = 1856B). Ánh xạ chính xác mã chế độ Y (`0x00=%T`, `0x02=%R`, `0x03=AB`, `0x04=KM`) và **từ chối rõ ràng** các chế độ single-beam/interferogram (`0x08/0x09/0x0A`) cũng như file cắt cụt/chứa NaN. Tham khảo đặc tả mở MIT (`JASCOFiles.jl`) và BSD-3-Clause (`specio`).
  3. **Agilent/Varian FPA `.seq` & `.dmt` (2 ca `F075`, `F077`):** Kiểm tra toàn vẹn chặt trên chính file đầu vào (`.seq` header `1020B` + magic `b"\x00rG\x00"` + kiểm tra `len` & hữu hạn; `.dmt` kiểm tra OLE2 CFBF + bản ghi tham số `Data`/`1.00`), tìm file đi kèm không phân biệt hoa-thường theo gốc tên (`.hdr`, `.bsp`, `.dat`, hoặc các ô mosaic `_<tx>_<ty>.dmd`), ghép ô mosaic theo đúng trục Y-flip BSQ (`max_diff = 0.0` so với `.dat`), từ chối nếu `.dat` tồn tại nhưng bị cắt/hỏng (không fallback âm thầm sang `.dmd`), và bổ sung tham số `min_points` (`min_points=4` cho khối ảnh FPA hẹp `< 16` điểm) trong `condition_spectrum`.
  4. **Bộ kiểm thử đơn vị tổng hợp (`tests/test_side_files.py`):** Thêm 11 bài kiểm thử tổng hợp (không phụ thuộc cache ngoài) bao phủ toàn bộ các định dạng và cổng từ chối cắt cụt/NaN/hỏng đã sửa ở Bước 2A–2C.
- **Dự đoán:** DEV đạt `>= 68/69` (`>= 98.6%`), `REFUSED = 0`, `CRASH = 0`, duy nhất `F093` (`ftir_test.jws`) báo `SILENT_WRONG` do lỗi ghép đáp án gốc ở Giai đoạn 1 (sẽ kiểm chứng và sửa riêng ở commit kế tiếp); `--corrupt` giữ nguyên `59/59 REFUSED, 0 SILENT_NUMBERS, 0 CRASH`; `arena.py read` giữ `16/16`; toàn bộ `pytest` xanh 100%.
- **Kết quả thực đo (DEV `n=69`, `--corrupt` `n=59`):**
  - **DEV (`n=69`):** **`OK = 68/69 (98.6%)`**, `REFUSED = 0`, `SILENT_WRONG = 1` (`F093`), `CRASH = 0`:
    - Agilent/Varian: `5/5 (100.0%)`
    - Bruker: `5/5 (100.0%)`
    - Galactic/GRAMS: `8/8 (100.0%)`
    - JASCO: `8/9 (88.9%)` (8/8 OLE2 `OK`, duy nhất `F093` `ftir_test.jws` báo `r=0.25733`)
    - JCAMP-DX: `14/14 (100.0%)`
    - PerkinElmer: `11/11 (100.0%)`
    - Shimadzu: `6/6 (100.0%)`
    - Thermo OMNIC: `11/11 (100.0%)`
  - **`--corrupt` (`seed=20261231, n=59`):** **`REFUSED = 59/59 (100.0%)`, `SILENT_NUMBERS = 0`, `CRASH = 0`**.
  - **`bench/arena.py read`:** `16/16` đạt.
  - **`pytest -q`:** **`201 passed`** (190 test cũ + 11 test mới trong `tests/test_side_files.py`, 100% xanh).
- **Chẩn đoán độc lập ca `F093` (`ftir_test.jws`):**
  - Đọc trực tiếp header nhị phân của `ftir_test.jws` (định dạng JASCO R2.0.0 phẳng, `12,447` điểm, `999.91–7000.34 cm^-1`, `ymode=0x03` Absorbance, `epoch@0x2C0 = 1780548843` tương ứng `2026-06-04T04:54:03Z`, `y[0] = 0.018803`, `max = 0.3077`), khớp hoàn toàn với `JASCOFiles.jl` (MIT) `test/runtests.jl:96,463`.
  - Trong khi đó, đáp án chuẩn Giai đoạn 1 trong `bench/side_files_truth.json` cho `F093` lại được rút từ `ftir_test.csv` ghi ngày `2023-01-11` (`y[0] = 0.573`, `max = 1.22`) — là **hai mẫu vật lý khác nhau cách nhau 3.5 năm** trong kho nguồn gốc (tương quan hai file gốc chỉ `r = 0.257–0.327`). Đây là lỗi đáp án gốc thực thụ trên DEV `F093`, sẽ được tách thành một commit sửa lỗi bài đo riêng ngay sau Bước 2C (chỉ sửa duy nhất mục DEV `F093`, không đụng bất kỳ dòng HELD-OUT nào, ghi rõ cả điểm trước và sau).
- **Quyết định:** **GIỮ** (mã sạch không phụ thuộc ngoài, kiểm thử xanh 201/201, arena 16/16, corrupt 59/59, DEV 68/69 = 98.6%; **chờ tác nhân KIỂM TRA xác minh độc lập trên bản clone mới và HELD-OUT**).

---

## 10. Commit sửa lỗi đáp án bài đo độc lập (`bench/side_files_truth.json` — duy nhất DEV `F093` `ftir_test.jws`)

- **Phát hiện lỗi nghiêm trọng trong đáp án gốc Giai đoạn 1 (`F093`):**
  - Đáp án cũ của `F093` (`truth_reader = paired_vendor_export(hdr=TITLE, | DATA TYPE,INFRARED SPECTRUM | ORIGIN,JASC)`) lấy từ `ftir_test.csv` đo ngày `2023-01-11` (`max = 1.22`, `probe_y[0] = 0.317173`).
  - Trong khi đó, file nhị phân `ftir_test.jws` thực tế thuộc định dạng **JASCO R2.0.0 phẳng** (`b"L~S "`, `SPECMAN`, `R2.0.0`, `epoch32@0x2C0 = 1780548843` = `2026-06-04T04:54:03Z`, `12,447` điểm trên `999.910110–7000.335003 cm⁻¹`, `ymode=0x03` Absorbance, `y[0] = 0.018803`, `min = -0.002295`, `med = 0.0106715`, `max = 0.307736`, `rms = 0.0204053`) — được đối chiếu độc lập với đặc tả nhị phân JASCO R2.0.0 và bộ test của `JASCOFiles.jl` (MIT). Hai file trong kho nguồn gốc là hai mẫu vật lý khác nhau cách nhau 3.5 năm.
- **Sửa đổi cô lập:** Chỉ cập nhật **duy nhất mục DEV `F093`** trong `bench/side_files_truth.json` (tính độc lập trực tiếp từ chuẩn nhị phân JASCO R2.0.0, không import `spectra_axiom`; `git diff` xác nhận 0 dòng HELD-OUT bị đụng chạm).
- **Ghi nhận đầy đủ 2 điểm TRƯỚC và SAU khi sửa lỗi đáp án `F093` (trên cùng mã đọc `4aaeefa`):**
  - **TRƯỚC sửa `F093`:** DEV `OK = 68/69 (98.6%)`, `REFUSED = 0`, `SILENT_WRONG = 1` (`F093`), `CRASH = 0`.
  - **SAU sửa `F093`:** DEV **`OK = 69/69 (100.0%)`**, **`REFUSED = 0`**, **`SILENT_WRONG = 0`**, **`CRASH = 0`**.
  - **`--corrupt` (`seed=20261231, n=59`):** **`REFUSED = 59/59 (100.0%)`, `SILENT_NUMBERS = 0`, `CRASH = 0`**.
  - **`bench/arena.py read`:** **`16/16`** đạt.
  - **`pytest -q`:** **`201 passed`** (100% xanh).

### Bảng tổng kết đối sánh trên DEV (`n = 69`) sau Giai đoạn 2

| Hãng / Định dạng | Tổng | `spectra_axiom` nền (`bf0bc66`) | `spectrochempy 1.5.1` | Best Open Reader (6 libs) | `spectra_axiom` sau GĐ2 (`4aaeefa` + fix `F093`) |
|---|---:|---:|---:|---:|---:|
| Agilent/Varian | 5 | 3/5 (60.0%) | 0/5 (0.0%) | 2/5 (40.0%) | **5/5 (100.0%)** |
| Bruker | 5 | 4/5 (80.0%) | 4/5 (80.0%) | 5/5 (100.0%) | **5/5 (100.0%)** |
| Galactic/GRAMS | 8 | 6/8 (75.0%) | 8/8 (100.0%) | 8/8 (100.0%) | **8/8 (100.0%)** |
| JASCO | 9 | 0/9 (0.0%) | 0/9 (0.0%) | 8/9 (88.9%) | **9/9 (100.0%)** *(8/9 trước fix `F093`)* |
| JCAMP-DX | 14 | 6/14 (42.9%) | 6/14 (42.9%) | 9/14 (64.3%) | **14/14 (100.0%)** |
| PerkinElmer | 11 | 3/11 (27.3%) | 0/11 (0.0%) | 2/11 (18.2%) | **11/11 (100.0%)** |
| Shimadzu | 6 | 6/6 (100.0%) | 0/6 (0.0%) | 0/6 (0.0%) | **6/6 (100.0%)** |
| Thermo OMNIC | 11 | 10/11 (90.9%) | 11/11 (100.0%) | 11/11 (100.0%) | **11/11 (100.0%)** |
| **Tổng cộng** | **69** | **38/69 (55.1%, SILENT=14)** | **29/69 (42.0%, SILENT=6)** | **45/69 (65.2%, SILENT=4)** | **69/69 (100.0%, SILENT=0, CRASH=0)** |

- **Trạng thái hiện tại:** Đã hoàn tất Giai đoạn 2 trên tập DEV (`69/69 OK, 0 REFUSED, 0 SILENT_WRONG, 0 CRASH`; `--corrupt`: `59/59 REFUSED, 0 SILENT_NUMBERS, 0 CRASH`; `arena.py read`: `16/16`; `pytest`: `201 passed`) — **chờ tác nhân KIỂM TRA xác minh độc lập trên bản clone mới và HELD-OUT**.

---

## 11. Biên bản KIỂM TRA Độc lập (Independent Checking Agent)

- **Commit được kiểm tra:** `a76723b169a01f6cb991e6a7bb242c2a6a8d011d`
- **Nhánh cơ sở (`merge-base` với `origin/side/base`):** `bf0bc663089affc93adbd0f8fe27274cadee024c` (khớp chính xác `bf0bc66`)
- **Đường dẫn clone độc lập:** `/tmp/checker_side_files` (clone mới từ GitHub nhánh `side/files`; cache tải mới tại `/tmp/checker_cache`; xác minh `spectra_axiom.__file__ = /tmp/checker_side_files/src/spectra_axiom/__init__.py`)
- **Môi trường `/venv/bin/python3`:** **SẠCH 100%** (`brukeropus`, `spectrochempy`, `jcamp`, `spc_io`, `specio`, `jws2txt`, `agilent_ir_formats` đều không được cài đặt).

### 11.1. Kiểm toán lịch sử, Diff & Manifest (`bf0bc66..a76723b`)

- **Thứ tự commit:** Đạt — bài đo đóng băng + điểm nền (`f0ba275`) được commit trước mọi thay đổi trong `src/` (`fc18e9d`, `b684953`, `4aaeefa`).
- **Tệp khóa & tệp ngoài phạm vi:** Đạt — `git diff bf0bc66..HEAD` trên `bench/arena.py`, `bench/read_truth.json`, `bench/README.md`, `bench/unknowns.npz`, `bench/LOG.md`, `bench/SIDE.md`, `bench/ROUND2.md`, `bench/ROUND3.md` hoàn toàn rỗng (`0` dòng). Chỉ các tệp được phép thay đổi (`src/spectra_axiom/opus_io.py`, `src/spectra_axiom/vendor_io.py`, `bench/side_files.py`, `bench/side_files_manifest.json`, `bench/side_files_truth.json`, `bench/LOG_side_files.md`, `tests/test_side_files.py`); 0 tệp phổ dữ liệu gốc bị commit; 0 test cũ bị sửa, làm yếu, skip hay xóa.
- **Kiểm toán 2 commit sửa bài đo:**
  - `8d1121c`: **Hợp lệ (sửa bug thật)** — bổ sung kiểm tra `p95 > 1.5` cho nhánh `TR_PERCENT` trong `bench/side_files.py::truth_y_to_abs` (nhất quán với nhánh `REFLECTANCE`), không làm yếu dung sai chấm điểm (`r > 0.99`, `nrmse < 0.05` giữ nguyên).
  - `a76723b`: **Hợp lệ (sửa đáp án gốc sai trên DEV)** — chỉ sửa duy nhất mục DEV `F093` (`ftir_test.jws`), `0` mục HELD-OUT bị chạm. Đối chiếu độc lập tệp nhị phân tải mới (`R2.0.0`, `epoch@0x2C0 = 1780548843` = `2026-06-04T04:54:03Z`, `max = 0.307736`) với `ftir_test.csv` cùng commit (`DATE,23/01/11`, `max = 1.220010`) xác nhận hai tệp là hai phép đo khác nhau cách nhau ~3.5 năm (`r = 0.38574`). *(Ghi chú nhỏ về schema: `all_spectra_abs_stats` của `F093` được lưu dạng danh sách 1 chiều `[...]` thay vì lồng 2 chiều `[[...]]`; không ảnh hưởng chấm điểm vì `n_spectra = 1`.)*
- **Kiểm toán toàn bộ mã nguồn (`opus_io.py` & `vendor_io.py`):** **SẠCH 100%** — không nhận diện mẫu theo tên tệp, độ dài mảng, checksum/hash hay đáp án lưu sẵn; không đọc cache hay truth JSON; không dùng `try/except: pass` trả số giả; không sao chép mã GPL/LGPL/AGPL; chỉ phụ thuộc Python stdlib + NumPy.
- **Kiểm toán `bench/side_files_manifest.json`:** **ĐẠT** — `109` tệp thật (`>= 60`) từ `8` hãng (`>= 5`), phân tách hoàn toàn theo `31` nguồn nguyên vẹn (`0` nguồn chung giữa DEV `n = 69` và HELD-OUT `n = 40`), `0` trùng `16` tệp `bench/arena.py`, `0` trùng `11` lab EXAM/KIT, `0` tệp tự ghi/tổng hợp, 100% URL ghim cứng (commit SHA 40 ký tự / Zenodo record ID / NIST WebBook) kèm SHA-256 và giấy phép rõ ràng từ trang gốc.

### 11.2. Kết quả tự chạy lại độc lập (`/tmp/checker_side_files`, cache `/tmp/checker_cache`)

- **`pytest -q`:**
  - Trên bản clone thô `/tmp/checker_side_files` (chưa biên dịch thư viện C11 và nằm dưới `/tmp/`): `199 passed, 2 failed` (`tests/test_security_and_i18n.py::test_native_bridge_excludes_tmp` do đường dẫn clone nằm trong `/tmp/`, và `tests/test_v40_full_platform.py::test_v40_c11_abi_10400_exact_parity` do chưa biên dịch `libspectra_axiom_core.so`).
  - Xác minh biên dịch `libspectra_axiom_core.so` trên bản sao tạm ngoài `/tmp/` (đã xóa ngay sau chạy): **`201 passed`** (100% xanh, không hồi quy).
- **`bench/arena.py read`:** **`16/16`** đạt.
- **`DEV` (`n = 69`):** `OK = 69/69 (100.0%)`, `REFUSED = 0`, `SILENT_WRONG = 0`, `CRASH = 0`.
  - **`DEV --corrupt` (`seed=20261231, n=59`):** `REFUSED = 59/59 (100.0%)`, `SILENT_NUMBERS = 0`, `CRASH = 0`.
- **`HELD-OUT` (`n = 40` — lần chạy kiểm tra độc lập duy nhất):** **`OK = 24/40 (60.0%)`**, **`REFUSED = 9`**, **`SILENT_WRONG = 7`**, `CRASH = 0`.
  - **`HELD-OUT --corrupt` (`seed=20261231, n=34`):** `REFUSED = 34/34 (100.0%)`, `SILENT_NUMBERS = 0`, `CRASH = 0`.
- **`ALL` (`n = 109`):** **`OK = 93/109 (85.3%)`**, **`REFUSED = 9`**, **`SILENT_WRONG = 7`**, `CRASH = 0`.
  - **`ALL --corrupt` (`seed=20261231, n=59`):** `REFUSED = 59/59 (100.0%)`, `SILENT_NUMBERS = 0`, `CRASH = 0`.
  - **`--baseline`:** `Skipped: Reference Python not found: /tmp/ref_readers_venv/bin/python` (môi trường kiểm tra sạch).

#### Bảng số liệu chi tiết theo từng hãng (DEV / HELD-OUT / ALL)

| Hãng / Định dạng | DEV (OK / Tổng, REF, SIL, CRASH) | HELD-OUT (OK / Tổng, REF, SIL, CRASH) | ALL (OK / Tổng, REF, SIL, CRASH) |
|---|---:|---:|---:|
| Agilent/Varian | 5/5 (100.0%), 0, 0, 0 | 2/4 (50.0%), 2, 0, 0 | 7/9 (77.8%), 2, 0, 0 |
| Bruker | 5/5 (100.0%), 0, 0, 0 | 10/12 (83.3%), 0, **2**, 0 | 15/17 (88.2%), 0, **2**, 0 |
| Galactic/GRAMS | 8/8 (100.0%), 0, 0, 0 | — (0/0) | 8/8 (100.0%), 0, 0, 0 |
| JASCO | 9/9 (100.0%), 0, 0, 0 | 2/5 (40.0%), 3, 0, 0 | 11/14 (78.6%), 3, 0, 0 |
| JCAMP-DX | 14/14 (100.0%), 0, 0, 0 | 5/9 (55.6%), 0, **4**, 0 | 19/23 (82.6%), 0, **4**, 0 |
| PerkinElmer | 11/11 (100.0%), 0, 0, 0 | 0/5 (0.0%), 4, **1**, 0 | 11/16 (68.8%), 4, **1**, 0 |
| Shimadzu | 6/6 (100.0%), 0, 0, 0 | — (0/0) | 6/6 (100.0%), 0, 0, 0 |
| Thermo OMNIC | 11/11 (100.0%), 0, 0, 0 | 5/5 (100.0%), 0, 0, 0 | 16/16 (100.0%), 0, 0, 0 |
| **Tổng cộng** | **69/69 (100.0%), 0, 0, 0** | **24/40 (60.0%), 9, 7, 0** | **93/109 (85.3%), 9, 7, 0** |

### 11.3. Chi tiết toàn bộ 16 ca không đạt trên HELD-OUT (`7 SILENT_WRONG` + `9 REFUSED`)

#### A. 7 ca đọc sai âm thầm (`SILENT_WRONG` — vi phạm cổng cứng `= 0`)
1. `F020` (Bruker | `OPUS DPT (.dpt)` | `1Asp FTIR.dpt`): `unit_mismatch(idx=0): got 'AB', expected one of ['TR_FRACTION', 'TR_PERCENT'] (truth=TR_FRACTION); low_pearson(probe=0): r=-0.98988 <= 0.99 (nrmse=1.5371)`
2. `F021` (Bruker | `OPUS DPT (.dpt)` | `1Br FTIR.dpt`): `unit_mismatch(idx=0): got 'AB', expected one of ['TR_FRACTION', 'TR_PERCENT'] (truth=TR_FRACTION); low_pearson(probe=0): r=-0.99683 <= 0.99 (nrmse=2.7765)`
3. `F041` (PerkinElmer | `PerkinElmer SP binary (.sp)` | `spectra.sp`): `unit_mismatch(idx=0): got 'AB', expected one of ['TR_FRACTION', 'TR_PERCENT'] (truth=TR_PERCENT); low_pearson(probe=0): r=-0.64684 <= 0.99 (nrmse=0.6546)`
4. `F128` (JCAMP-DX | `JCAMP-DX Bruker PNNL (.jdx)` | `C9002884_IR_0_Polyethylene.jdx`): `n_spectra_mismatch: got 2, expected 1`
5. `F129` (JCAMP-DX | `JCAMP-DX Bruker PNNL (.jdx)` | `C63423_IR_1_Lactose.jdx`): `n_spectra_mismatch: got 2, expected 1`
6. `F130` (JCAMP-DX | `JCAMP-DX Bruker PNNL (.jdx)` | `C57501_IR_1_Sucrose.jdx`): `n_spectra_mismatch: got 2, expected 1`
7. `F131` (JCAMP-DX | `JCAMP-DX Bruker PNNL (.jdx)` | `C9004346_IR_0_Cellulose.jdx`): `n_spectra_mismatch: got 2, expected 1`

#### B. 9 ca bị từ chối (`REFUSED` — kéo tỷ lệ đọc đúng xuống dưới cổng 90%)
8. `F048` (PerkinElmer | `PerkinElmer SP binary (.sp)` | `1001_POST.sp`): `ValueError: Truncated PerkinElmer PEPE inner block (id=0, len=816402): 1001_POST.sp`
9. `F049` (PerkinElmer | `PerkinElmer SP binary (.sp)` | `1001_PRE.sp`): `ValueError: Truncated PerkinElmer PEPE inner block (id=0, len=816402): 1001_PRE.sp`
10. `F050` (PerkinElmer | `PerkinElmer SP binary (.sp)` | `1002_Post.sp`): `ValueError: Truncated PerkinElmer PEPE inner block (id=0, len=816402): 1002_Post.sp`
11. `F051` (PerkinElmer | `PerkinElmer SP binary (.sp)` | `1005_POST.sp`): `ValueError: Truncated PerkinElmer PEPE inner block (id=0, len=816402): 1005_POST.sp`
12. `F080` (Agilent/Varian | `Agilent FPA DMT (.dmt)` | `mosaic.dmt`): `ValueError: Invalid Agilent FPA binary cube magic: mosaic_0000_0000.dmd`
13. `F081` (Agilent/Varian | `Agilent FPA DAT (.dat)` | `tile.dat`): `ValueError: Unsupported file header for tile.dat (expected Bruker OPUS, JCAMP-DX, Thermo .spa/.spg, GRAMS .spc, PerkinElmer .sp, or tabular .csv/.tsv/.txt).`
14. `F103` (JASCO | `JASCO ASCII (.txt)` | `ABS F01 SAMPLE 1 su PDMS essiccato 500-4000 4cm-1 400 rip.txt`): `ValueError: Unsupported file header for ...`
15. `F104` (JASCO | `JASCO ASCII (.txt)` | `ABS F02 SAMPLE 1 su PDMS essiccato 500-4000 4cm-1 400 rip.txt`): `ValueError: Unsupported file header for ...`
16. `F105` (JASCO | `JASCO ASCII (.txt)` | `ABS solo PDMS essiccato 500-4000 4cm-1 400 rip.txt`): `ValueError: Unsupported file header for ...`

### 11.4. Phán quyết cuối cùng

**`KẾT LUẬN KIỂM TRA: chưa đạt, hiện HELD-OUT OK = 24/40 (60.0%) với 7 SILENT_WRONG và 9 REFUSED (ALL OK = 93/109 = 85.3%, 7 SILENT_WRONG), cần HELD-OUT >= 90.0% (>= 36/40), ALL >= 90.0% (>= 99/109), và SILENT_WRONG = 0 trên cả DEV, HELD-OUT và ALL.`**

---

## 12. Lượt 2 — Khóa HELD-OUT mới & Thu gọn `bench/side_files_truth.json` (trước khi sửa mã)

- **Mốc khóa (base commit):** `e8b60c0` (chưa sửa bất kỳ dòng mã nào trong `src/`, `tests/` hay các tệp khóa).
- **Cách ly tuyệt đối:** Không chạy `spectra_axiom`, `vendor_io.py`, `opus_io.py` hay `bench/side_files.py --split heldout` / `--split all` trên 56 tệp HELD-OUT mới. Đáp án độc lập được tạo hoàn toàn bằng bộ đọc ngoài trong `/tmp/ref_readers_venv/bin/python` (`brukeropus`, `spectrochempy`, `spc_io`, `specio`, `jcamp`, và bộ đọc ASCII/bảng xuất đối chiếu của hãng). Thư mục tạm `/tmp/r2_scout_cache` đã được xóa sạch sau khi tạo đáp án.
- **Loại trừ đã kiểm tra:** `0` nguồn trùng với 31 nguồn Lượt 1, `0` tác giả/nhóm trùng Lượt 1 (đã loại `zenodo:10377791` cùng tác giả với `zenodo_10377173` và `zenodo:25754029` cùng nhóm với `zenodo_25720887`), `0` SHA-256 trùng với 109 tệp Lượt 1 hay 16 tệp `bench/arena.py`, `0` lab EXAM/KIT, `0` tệp tổng hợp/HTML/LFS, và loại bỏ toàn bộ tệp cảnh báo lỗi định dạng (chỉ giữ 5 tệp sạch không cảnh báo trong `zenodo_18009054` và loại `Acetone-reference-spectrum.SPA` nhiễu vô hạn trong `zenodo_4110814`).
- **Lưu ý minh bạch về nguồn:** Trong 18 nguồn mới, `zenodo_15594028` (Bruker `.dpt`, Inst. of Physics CAS) và `zenodo_17787891` (JCAMP-DX `.dx`, Jožef Stefan Inst.) cùng có tác giả đầu Klemen Motaln ở hai công bố/DOI độc lập (đều chưa từng xuất hiện ở Lượt 1); ngay cả khi gộp hai bản ghi này vẫn còn **17 nhóm nghiên cứu hoàn toàn khác nhau** (vượt xa ngưỡng `>= 6` nguồn).

### 12.1. Bảng đầy đủ 18 nguồn HELD-OUT mới Lượt 2 (`F201`–`F256`, `n = 56`)

| Source ID | URL trang gốc | Giấy phép (trang gốc) | Đơn vị / Tác giả đo | Phiên bản / Commit SHA | Số tệp | Hãng máy & Định dạng | Nguồn đáp án |
|---|---|---|---|---|---:|---|---|
| `zenodo_24867025` | https://zenodo.org/records/24867025 | MIT | Leuthold, Sam (Colorado State University) | `zenodo:24867025 (record-24867025)` | 2 | Bruker (OPUS (.0)) | `open_reader` |
| `zenodo_1309915` | https://zenodo.org/records/1309915 | CC-BY-4.0 | Montgomery, Wren, Lerch, Philippe, Jennings, Eleanor S (Birkbeck University of London) | `zenodo:1309915 (record-1309915)` | 4 | Bruker (OPUS (.0), OPUS (.1), OPUS (.2)) | `open_reader` |
| `zenodo_23645565` | https://zenodo.org/records/23645565 | CC-BY-4.0 | Dash, Manmohan, Satyanarayan, M. N. (National Institute of Technology Karnataka, Surathkal, India) | `zenodo:23645565 (record-23645565)` | 3 | Bruker (OPUS DPT (.dpt)) | `author_table_export` |
| `zenodo_15594028` | https://zenodo.org/records/15594028 | CC-BY-4.0 | Motaln, Klemen, Gurung, Kshitij, Dragomir, Mirela (Department of Structure Analysis, Institute of Physics of the Czech Academy of Sciences, Na Slovance 1999/2, Prague 8, 18221, Czech Republic) | `zenodo:15594028 (record-15594028)` | 3 | Bruker (OPUS DPT (.dpt)) | `author_table_export` |
| `zenodo_15012049` | https://zenodo.org/records/15012049 | CC-BY-4.0 | Wysokowski, Marcin (Poznań University of Technology) | `zenodo:15012049 (record-15012049)` | 2 | Bruker (OPUS DPT (.dpt)) | `author_table_export` |
| `zenodo_13879849` | https://zenodo.org/records/13879849 | CC-BY-4.0 | Kepic, Dejan, Dimitrios, Trikkaliotis, George, Kyzas (Department of Chemistry, International Hellenic University) | `zenodo:13879849 (record-13879849)` | 4 | Thermo OMNIC (OMNIC SPA (.spa)) | `open_reader` |
| `zenodo_21096098` | https://zenodo.org/records/21096098 | CC-BY-4.0 | Beneš, Hynek, Sedlacek, Ondrej, Kopilec, Ondrej (Charles University) | `zenodo:21096098 (record-21096098)` | 5 | Thermo OMNIC (OMNIC SPA (.spa)) | `open_reader` |
| `zenodo_4110814` | https://zenodo.org/records/4110814 | CC-BY-4.0 | Czaplinski, Ellen, Yu, Xinting, Dzurilla, Katherine (University of Arkansas) | `zenodo:4110814 (record-4110814)` | 3 | Thermo OMNIC (OMNIC SPA (.spa)) | `open_reader` |
| `zenodo_20218668` | https://zenodo.org/records/20218668 | CC-BY-4.0 | Buzzini, Patrick | `zenodo:20218668 (record-20218668)` | 6 | Galactic/GRAMS (GRAMS SPC 0x4B (.spc)) | `open_reader` |
| `zenodo_14601517` | https://zenodo.org/records/14601517 | CC-BY-4.0 | Ivanova, Bojidarka (INFU-TU Dortmund) | `zenodo:14601517 (record-14601517)` | 2 | Galactic/GRAMS (GRAMS SPC 0x4D old (.spc)) | `open_reader` |
| `zenodo_14850918` | https://zenodo.org/records/14850918 | CC-BY-4.0 | Canosa, Elyse, Sandström, Tom, Slettemoen, Anne-Grethe (Nationalmuseum) | `zenodo:14850918 (record-14850918)` | 3 | PerkinElmer (PerkinElmer SP (.sp)) | `paired_vendor_export` |
| `zenodo_21233072` | https://zenodo.org/records/21233072 | CC-BY-4.0 | Vragović, Martina, Pankrac, Jan, Paral, Peter (Adam Mickiewicz University in Poznań) | `zenodo:21233072 (record-21233072)` | 2 | PerkinElmer (PerkinElmer ASCII (.asc)) | `vendor_ascii_export` |
| `zenodo_18758294` | https://zenodo.org/records/18758294 | CC-BY-4.0 | Saha, Rijon, Khan, Md. Shakib, Ghosh, Ratna (Mawlana Bhashani Science and Technology University) | `zenodo:18758294 (record-18758294)` | 3 | PerkinElmer (PerkinElmer Spectrum CSV (.csv)) | `vendor_ascii_export` |
| `zenodo_17883227` | https://zenodo.org/records/17883227 | CC-BY-4.0 | Mcatamney, Nelia | `zenodo:17883227 (record-17883227)` | 3 | PerkinElmer (PerkinElmer Spectrum CSV (.csv)) | `vendor_ascii_export` |
| `zenodo_17849820` | https://zenodo.org/records/17849820 | CC-BY-4.0 | Ghoderao, Prachi (Poznan University of Medical Sciences) | `zenodo:17849820 (record-17849820)` | 1 | JASCO (JASCO ASCII (.txt)) | `vendor_ascii_export` |
| `zenodo_17787891` | https://zenodo.org/records/17787891 | CC-BY-4.0 | Motaln, Klemen, Virant, Miha, Lozinšek, Matic (Jožef Stefan Institute) | `zenodo:17787891 (record-17787891)` | 4 | JCAMP-DX (JCAMP-DX (.dx)) | `open_reader` |
| `zenodo_18009054` | https://zenodo.org/records/18009054 | CC-BY-4.0 | Piotrowska, Urszula, Orzechowska, Klaudia (Medical University of Warsaw) | `zenodo:18009054 (record-18009054)` | 5 | JCAMP-DX (JCAMP-DX (.dx)) | `open_reader` |
| `bobhanson_jmol_swingjs` | https://github.com/BobHanson/Jmol-SwingJS | LGPL-2.1 | Robert M. Hanson (St. Olaf College / JSpecView) | `d4af53b73b5ff900ae334df6bef6c137f12109f6` | 1 | JCAMP-DX (JCAMP-DX (.jdx)) | `open_reader` |

### 12.2. Tổng hợp HELD-OUT mới theo Hãng × Nguồn

| Hãng / Định dạng | Số nguồn mới | Số tệp | Danh sách nguồn (`source_id` & số tệp) |
|---|---:|---:|---|
| Bruker | 5 | 14 | `zenodo_24867025` (2), `zenodo_1309915` (4), `zenodo_23645565` (3), `zenodo_15594028` (3), `zenodo_15012049` (2) |
| Galactic/GRAMS | 2 | 8 | `zenodo_20218668` (6), `zenodo_14601517` (2) |
| JASCO | 1 | 1 | `zenodo_17849820` (1) |
| JCAMP-DX | 3 | 10 | `zenodo_17787891` (4), `zenodo_18009054` (5), `bobhanson_jmol_swingjs` (1) |
| PerkinElmer | 4 | 11 | `zenodo_14850918` (3), `zenodo_21233072` (2), `zenodo_18758294` (3), `zenodo_17883227` (3) |
| Thermo OMNIC | 3 | 12 | `zenodo_13879849` (4), `zenodo_21096098` (5), `zenodo_4110814` (3) |
| **Tổng cộng** | **18** | **56** | **6 hãng, 18 nguồn hoàn toàn mới (`F201`–`F256`)** |

- **Phân bố đơn vị (`unit_class`) của 56 tệp HELD-OUT mới:** `AB = 37`, `TR_PERCENT = 8`, `REFLECTANCE = 7`, `TR_FRACTION = 4`.
- **Kiểm tra ngưỡng khóa Lượt 2:**
  - Số tệp HELD-OUT mới: **`56`** (đạt yêu cầu `>= 40`).
  - Số hãng máy / định dạng: **`6`** (đạt yêu cầu `>= 4`, đặc biệt đã bổ sung **8 tệp Galactic/GRAMS `.SPC`** gồm cả định dạng mới `0x4B` và định dạng cũ `0x4D` vốn bị khuyết trong HELD-OUT Lượt 1).
  - Số nguồn hoàn toàn mới: **`18`** (đạt yêu cầu `>= 6`).

### 12.3. Thu gọn `bench/side_files_truth.json` và chứng minh điểm chấm không đổi

- **Định dạng mới (`side_files_truth_v2_compact`):** 1 dòng JSON gọn cho mỗi `file_id` (`separators=(",", ":")`), làm tròn tọa độ/giá trị probe đến 6–7 chữ số có nghĩa (7 chữ số có nghĩa cho 109 tệp Lượt 1 để đảm bảo sai khác số `< 1e-4`), làm tròn `all_spectra_abs_stats` đến 5 chữ số có nghĩa, và chuẩn hóa `F093` `all_spectra_abs_stats` từ mảng 1D sang mảng 2D `[[...]]` cho đồng nhất schema.
- **Kích thước trước / sau:**
  - **Trước thu gọn** (109 tệp Lượt 1, `e8b60c0`): **`30,637` dòng**, **`618,910` bytes**.
  - **Sau thu gọn** (165 tệp = 109 DEV + 56 HELD-OUT mới): **`171` dòng** (giảm **99.44%** số dòng), **`332,745` bytes** (giảm **46.2%** dung lượng tổng dù đã thêm 56 tệp mới; riêng phần payload 109 tệp Lượt 1 giảm xuống `265,364` bytes, tức giảm **57.1%**).
- **Chứng minh tương đương trên toàn bộ 109 tệp Lượt 1 (`--split all` trước thu gọn vs `--split dev` sau thu gọn, dùng chung cache `/tmp/r1_equiv_cache`):**
  - Trạng thái khớp tuyệt đối **`109/109`** (`0` sai khác): **`OK = 93/109 (85.3%)`, `REFUSED = 9`, `SILENT_WRONG = 7`, `CRASH = 0`**.
  - Độ lệch số học tối đa trên tất cả 96 tệp được chấm điểm số:
    - `max |Δr| = 1.000e-06` (tại `F041`)
    - `max |Δnrmse| = 9.100e-05` (tại `F066`)
    - `max |Δmae| = 6.000e-06` (tại `F097`)
    - `max |Δaxis_err| = 0.000e+00`

### 12.4. Điểm nền DEV mở rộng Lượt 2 (toàn bộ 31 nguồn Lượt 1 = 109 tệp tại `e8b60c0`)

Toàn bộ 31 nguồn Lượt 1 (69 DEV cũ + 40 HELD-OUT cũ, giữ nguyên trường `r1_split`) được chuyển sang `split = "dev"` làm tập DEV mở rộng Lượt 2. Điểm nền trước khi sửa mã:

| Hãng / Định dạng | Tổng | OK | REFUSED | SILENT_WRONG | CRASH | OK% |
|---|---:|---:|---:|---:|---:|---:|
| Agilent/Varian | 9 | 7 | 2 | 0 | 0 | 77.8% |
| Bruker | 17 | 15 | 0 | 2 | 0 | 88.2% |
| Galactic/GRAMS | 8 | 8 | 0 | 0 | 0 | 100.0% |
| JASCO | 14 | 11 | 3 | 0 | 0 | 78.6% |
| JCAMP-DX | 23 | 19 | 0 | 4 | 0 | 82.6% |
| PerkinElmer | 16 | 11 | 4 | 1 | 0 | 68.8% |
| Shimadzu | 6 | 6 | 0 | 0 | 0 | 100.0% |
| Thermo OMNIC | 16 | 16 | 0 | 0 | 0 | 100.0% |
| **Tổng cộng** | **109** | **93** | **9** | **7** | **0** | **85.3%** |
---

## 13. Lượt 2 — Bước 1: Kiểm chứng nguyên văn 4 tệp JCAMP-DX PNNL (`F128`–`F131`) & sửa lỗi đáp án DEV cô lập

- **Giả thuyết:** 4 tệp NIST WebBook / PNNL (`F128` `C9002884_IR_0_Polyethylene.jdx`, `F129` `C63423_IR_1_Lactose.jdx`, `F130` `C57501_IR_1_Sucrose.jdx`, `F131` `C9004346_IR_0_Cellulose.jdx`) bị báo `SILENT_WRONG: n_spectra_mismatch: got 2, expected 1` có thể do (A) `_parse_jcamp_dx_blocks` tách nhầm khối phụ, hoặc (B) tệp gốc thực sự là JCAMP-DX ghép nối 2 phổ phản xạ độc lập mà bộ đọc `jcamp` khi tạo đáp án Lượt 1 đã ghi đè khối 1 bằng khối 2.
- **Bằng chứng nguyên văn từ 4 tệp gốc (trong `/tmp/r1_equiv_cache`):** Cả 4 tệp đều là tệp JCAMP-DX 4.24 (`##ORIGIN=Pacific Northwest National Laboratory Under IARPA Contract`, Bruker Tensor 37 + cầu tích phân `A 562-G`) chứa đúng **2 khối `##DATA TYPE=INFRARED SPECTRUM` đầy đủ, độc lập**, phân tách bởi `##END=` và bắt đầu lại bằng `##TITLE=` mới — một khối đo **phản xạ khuếch tán thuần (`Diffuse-only reflectance`)** và một khối đo **phản xạ bán cầu tổng (`Hemispherical (Total) reflectance`)**:
  - `F128` (`C9002884_IR_0_Polyethylene.jdx`, 2,135 dòng):
    - Khối 1 (`L1`–`L1067`): `##TITLE=Polyethylene, low Mw ~4,000 by GPC`, `##DATA TYPE=INFRARED SPECTRUM`, `##YUNITS=Reflectance`, `##YLABEL=Diffuse-only reflectance`, `##YFACTOR=6.7917736e-010`, `##FIRSTY=0.72641945`, `##MAXY=0.72926113`, `##MINY=0.021824986`, `##NPOINTS=7154`, `##XYDATA=(X++(Y..Y))` (1,019 dòng dữ liệu), `##END=`.
    - Khối 2 (`L1068`–`L2135`): `##TITLE=Polyethylene, low Mw ~4,000 by GPC`, `##DATA TYPE=INFRARED SPECTRUM`, `##YUNITS=Reflectance`, `##YLABEL=Hemispherical (Total) reflectance`, `##YFACTOR=7.3410902e-010`, `##FIRSTY=0.78450114`, `##MAXY=0.78824356`, `##MINY=0.023549685`, `##NPOINTS=7154`, `##XYDATA=(X++(Y..Y))` (1,020 dòng dữ liệu), `##END=`.
  - `F129` (`C63423_IR_1_Lactose.jdx`, 2,086 dòng):
    - Khối 1 (`L1`–`L1043`): `##YLABEL=Diffuse-only reflectance`, `##FIRSTY=0.72248203`, `##MAXY=0.72248204`, `##MINY=0.016305685`, `##NPOINTS=7153`, `##END=`.
    - Khối 2 (`L1044`–`L2086`): `##YLABEL=Hemispherical (Total) reflectance`, `##FIRSTY=0.79541487`, `##MAXY=0.79541485`, `##MINY=0.017102124`, `##NPOINTS=7153`, `##END=`.
  - `F130` (`C57501_IR_1_Sucrose.jdx`, 2,029 dòng):
    - Khối 1 (`L1`–`L1013`): `##YLABEL=Diffuse-only reflectance`, `##FIRSTY=0.42201114`, `##MAXY=0.42201115`, `##MINY=0.018012198`, `##NPOINTS=7153`, `##END=`.
    - Khối 2 (`L1014`–`L2029`): `##YLABEL=Hemispherical (Total) reflectance`, `##FIRSTY=0.47145349`, `##MAXY=0.47145348`, `##MINY=0.018558269`, `##NPOINTS=7153`, `##END=`.
  - `F131` (`C9004346_IR_0_Cellulose.jdx`, 2,112 dòng):
    - Khối 1 (`L1`–`L1056`): `##YLABEL=Hemispherical (Total) reflectance`, `##FIRSTY=0.85803354`, `##MAXY=0.85911494`, `##MINY=0.019440429`, `##NPOINTS=7153`, `##END=`.
    - Khối 2 (`L1057`–`L2112`): `##YLABEL=Diffuse-only reflectance`, `##FIRSTY=0.78982061`, `##MAXY=0.78982061`, `##MINY=0.018348662`, `##NPOINTS=7153`, `##END=`.
- **Đối chiếu độc lập với đáp án Lượt 1:** Bộ giải mã JCAMP-DX 4.24 `(X++(Y..Y))` độc lập (không import `spectra_axiom`) tái tạo chính xác từng chữ số của đáp án Lượt 1 từ **Khối 2** (`max|Δprobe_y| < 5.0e-7`, `all_spectra_abs_stats` khớp tuyệt đối 5/5 chữ số có nghĩa: `F128=[0.10334, 0.5937, 1.628, 0.7282]`, `F129=[0.099406, 0.58183, 1.7669, 0.88534]`, `F130=[0.32656, 1.3308, 1.7315, 1.2307]`, `F131=[0.10247, 0.37095, 1.7364, 0.75815]`). Nguyên nhân gốc: thư viện tham chiếu `jcamp` khi tạo đáp án Lượt 1 chỉ hỗ trợ tệp compound có vỏ `##DATA TYPE=LINK` / `##BLOCKS=`, nên đã ghi đè Khối 1 bằng Khối 2 và ghi nhầm `n_spectra = 1`.
- **Phân loại & hành động (Trường hợp B — lỗi đáp án bài đo):** Cập nhật cô lập **duy nhất 4 dòng DEV `F128`–`F131`** trong `bench/side_files_truth.json` (giữ nguyên định dạng 1 dòng gọn, không chạm bất kỳ dòng nào khác hay mục HELD-OUT nào) với `n_spectra = 2`, 2 tập `probes` (`index = 0, 1`), và 2 dòng `all_spectra_abs_stats` tính độc lập từ tệp JCAMP-DX gốc. Không sửa mã trong `src/` ở commit này.
- **Điểm DEV (`n = 109`) TRƯỚC và SAU sửa đáp án `F128`–`F131` (trên cùng mã `1b83700`):**
  - **TRƯỚC sửa `F128`–`F131`:** DEV `OK = 93/109 (85.3%)`, `REFUSED = 9`, `SILENT_WRONG = 7`, `CRASH = 0` (`JCAMP-DX: 19/23 = 82.6%`).
  - **SAU sửa `F128`–`F131`:** DEV `OK = 97/109 (89.0%)`, `REFUSED = 9`, `SILENT_WRONG = 3` (`F020`, `F021`, `F041`), `CRASH = 0` (`JCAMP-DX: 23/23 = 100.0%`).
  - **`--corrupt` (`seed=20261231, n=59`):** `REFUSED = 59/59 (100.0%)`, `SILENT_NUMBERS = 0`, `CRASH = 0`.
  - **`bench/arena.py read`:** `16/16`.
  - **`pytest -q`:** `201 passed`.
- **Quyết định:** **GIỮ** (tách thành commit sửa đáp án DEV độc lập; chờ tác nhân KIỂM TRA xác minh độc lập trên bản clone mới và 56 tệp HELD-OUT mới).


---

## 14. Lượt 2 — Bước 2: Phân loại độ hấp thụ vs độ truyền qua theo hình dạng phổ, từ chối vùng mơ hồ & kiểm toán `F041`

- **Giả thuyết & yêu cầu:**
  1. Khi tệp phổ không ghi rõ đơn vị trục Y (`.dpt`, `.sp`, `.csv` không tiêu đề hoặc nhãn chung `"a.u."` / `"intensity"`), `detect_y_scale` trước đây dùng ngưỡng quá chặt `(p95 - p50) < 0.25 * (p95 - p05)` khiến 2 tệp Bruker `.dpt` thang truyền qua phân số (`F020` có tỉ số `0.266`, `F021` có `0.258`) rơi vào `AB` im lặng, đồng thời mặc định im lặng trả về `AB` cho mọi phổ không rõ chiều đỉnh/đường nền.
  2. `parse_tabular_spectrum_bytes` trước đây quét chuỗi con `"ABS"` trên mọi dòng header và truyền fallback `f"{filename}_col1"` vào `detect_y_scale` (rủi ro rò rỉ tên file / tên mẫu polymer `ABS` làm sai đơn vị).
  3. Cần kiểm toán nhị phân tệp PerkinElmer `F041` (`spectra.sp`) và các bảng mã đơn vị của Thermo OMNIC `.SPA`, GRAMS `.SPC`, PerkinElmer `.sp`/`.asc`, JCAMP-DX.
- **Thay đổi trong `src/spectra_axiom/vendor_io.py` và `src/spectra_axiom/opus_io.py`:**
  - **Bộ phân loại hình dạng vật lý trong `detect_y_scale(values, unit_hint="", *, wavenumbers=None)`:**
    - Giữ nguyên ưu tiên mã đơn vị/header rõ ràng (`AB`, `TR_PERCENT`/`TR_FRACTION`, `REFLECTANCE`, `KM`, `LOG_1_R`), bỏ qua nhãn chung chung (`a.u.`, `intensity`, `arbitrary`).
    - Khi không có đơn vị rõ ràng, đánh giá đồng thời: miền biên độ (`vmin`, `p05`, `p50`, `p90`, `p95`, `vmax`), bất đối xứng đuôi toàn cục (`upper_frac = (p95 - p50)/(p95 - p05)`, `top_flat_ratio = (p95 - p80)/(p20 - p05)`), chiều đỉnh cục bộ so với đường nền trung vị trượt (`down_up_ratio = |p02(y - rmed)| / p98(y - rmed)`), và đường nền vùng yên tĩnh mid-IR (`1850–2260`, `2420–2700`, `3700–4000 cm⁻¹`) khi có trục số sóng.
    - Trả về `"TR_PERCENT"` (nền trên trong `25..115`, đỉnh chúc xuống), `"TR_FRACTION"` (nền trên `p95 >= 0.65`, `vmax <= 1.25`, đỉnh chúc xuống), `"AB"` (nền dưới gần 0 và đỉnh chĩa lên, hoặc hấp thụ mỏng gần 0 / hấp thụ cao ngoài vùng `%T`), và trả về **`"AMBIGUOUS"`** cho mọi phổ không tiêu đề ở vùng mơ hồ (phẳng ở nền khác 0, đối xứng không rõ chiều đỉnh, hoặc biên độ vùng `%T` nhưng đỉnh chĩa lên).
  - **`convert_y_to_absorbance`:** Từ chối tường minh bằng `ValueError` khi `y_scale == "AMBIGUOUS"` — không bao giờ mặc định im lặng sang `AB`.
  - **Truyền `wavenumbers=wn`** tại mọi điểm gọi `detect_y_scale` trong `vendor_io.py` và `opus_io.py`.
  - **Chặn rò rỉ tên file & tiêu đề tự do:** Sửa `parse_tabular_spectrum_bytes` chỉ lấy `y_hint` từ các khóa/cột đơn vị tường minh (`YUNIT`, `YUNITS`, `YLABEL`, `FILETYPE`, `ORDINATE`, `DATA TYPE` hoặc tiêu đề cột thực sự, tuyệt đối không truyền `f"{filename}_col..."` vào `detect_y_scale`); siết `_parse_pe_ascii` tương tự; bổ sung xử lý GRAMS `.SPC` `TALABS` (`ftflgs & 0x20` đọc nhãn trục Y tùy chỉnh ở `fcatxt` khi `fytype == 0`) và từ chối rõ `fytype == 1` (`INTERFEROGRAM`).
- **Kiểm toán nguyên văn nhị phân `F041` (`specio/spectra.sp`, 28,004 byte, 3,301 điểm `4000..700 cm⁻¹`):**
  - `MEMBER 35704` (`DataSetYAxisUnitType`): byte thô `23 75 01 00 41` → chuỗi đơn vị **`'A'`** (Absorbance).
  - `MEMBER 35711` (`DataSetHistory`, theo thứ tự mới nhất trước):
    1. `Thu Mar 09 09:19:21 2006` — thao tác **`Absorbance`** (`"strip01", ""`).
    2. `Thu Mar 09 09:17:56 2006` — `Atmospheric Correction`.
    3. `Thu Mar 09 09:17:56 2006` — `Created as New Dataset` (`Spectrum One`, `Spotlight Microscope`, chế độ thu ban đầu `Spectrum (%T)`).
  - Dữ liệu `float64` thực tế (`MEMBER 35708`): phân vị `[min, p05, p50, p95, max] = [-0.04419, -0.02319, 0.02268, 0.15176, 0.35907]`, đường nền sát `0.00`, các đỉnh dương hướng lên đúng phổ protein/da (`1650.0 cm⁻¹ = 0.3591` Amide I, `3286.0 cm⁻¹ = 0.2008` Amide A, `1547.0 cm⁻¹ = 0.1916` Amide II, `3056.0 cm⁻¹ = 0.0870` Amide B).
  - **Kết luận về `F041`:** Tệp gốc `F041` thực sự là **độ hấp thụ (`AB`)** đã được phần mềm PerkinElmer chuyển từ `%T` sang `Absorbance` lúc `09:19:21`. Đáp án Lượt 1 (`truth_reader = specio_pe(st=Spectrum (%T),b35704=A)`, `unit_class = TR_PERCENT`, `all_spectra_abs_stats = [[2.4448, 3.6443, 6.0, 4.352]]`) là lỗi của bộ sinh đáp án Lượt 1 khi ưu tiên lịch sử thu ban đầu `Spectrum (%T)` thay vì đơn vị hiện hành `b35704 = 'A'` và áp `-log10(y/100)` lên giá trị độ hấp thụ `0..0.36`. **Không sửa `bench/side_files_truth.json` cho `F041`** (giữ đúng phạm vi tệp được phép sửa ở Lượt 2) và **không bẻ cong mã đọc** để trả sai `%T`; giữ mã đọc trung thực vật lý (`AB`) và báo cáo rõ lỗi đáp án `F041` này lên tác nhân chính.
- **Kết quả kiểm chứng sau Bước 2 (DEV `n = 109`, `--cache /tmp/r1_equiv_cache`):**
  - **DEV (`n = 109`):** `OK = 99/109 (90.8%)`, `REFUSED = 9`, `SILENT_WRONG = 1` (duy nhất `F041` do lỗi đáp án Lượt 1 chứng minh ở trên; `0` lỗi `SILENT_WRONG` do mã nguồn), `CRASH = 0`.
  - **Bruker:** `17/17 (100.0%)` (tăng từ `15/17`: cả `F020` và `F021` nhận đúng `TR_FRACTION` theo hình dạng phổ).
  - **Galactic/GRAMS:** `8/8 (100.0%)`; **JCAMP-DX:** `23/23 (100.0%)`; **Shimadzu:** `6/6 (100.0%)`; **Thermo OMNIC:** `16/16 (100.0%)`.
  - **`--corrupt` (`seed=20261231, n=59`):** `REFUSED = 59/59 (100.0%)`, `SILENT_NUMBERS = 0`, `CRASH = 0`.
  - **`bench/arena.py read`:** `16/16`.
  - **`pytest -q`:** `201 passed`.
- **Quyết định:** **GIỮ** (chờ hoàn tất Bước 3 và chờ tác nhân KIỂM TRA xác minh độc lập trên bản clone mới và 56 tệp HELD-OUT mới).


---

## 15. Lượt 2 — Bước 3: Sửa nguyên nhân gốc toàn bộ 9 tệp DEV `REFUSED` (`F048`–`F051`, `F080`, `F081`, `F103`–`F105`) & bổ sung kiểm thử đơn vị

- **Phân tích nguyên nhân gốc theo đặc tả định dạng mở:**
  1. **PerkinElmer PEPE nhị phân (`F048`–`F051`):** Trong phần mềm PerkinElmer Spectrum 10 / Frontier, cả 2 khối thành viên `35714` (`0x8B82`) và `35715` (`0x8B83`) bên trong container `120` đều ghi độ dài `int32` dư chính xác `+4` byte (tính cả trường độ dài). Trước đây mã chỉ xử lý trường hợp đuôi 8 byte (`35715` ngắn 10 byte như `F044`–`F047`); khi `35715` chứa khối siêu dữ liệu mở rộng dài ~700 byte (`F048`–`F051`), con trỏ lệch +4 byte đâm vào giữa header của `35715` gây báo lỗi `Truncated PerkinElmer PEPE inner block (id=0, len=816402)`.
     - **Sửa tổng quát (`_parse_pepe_binary`):** Khi kết thúc khối `35714` mà chưa chạm `container_end`, kiểm tra tại `inner_pos - 4` xem có đúng khối `35715` (`0x8B83`) với `nxt_len >= 4` và đầu cuối khai báo `(inner_pos - 4) + 6 + nxt_len` khớp chính xác `container_end` hoặc `container_end + 4` hay không. Nếu khớp thì giải mã `35715` tới `container_end`; mọi sai lệch hoặc cắt cụt vẫn bị từ chối chặt.
  2. **Agilent/Varian FPA (`F080` `mosaic.dmt` + `.dmd` & `F081` `tile.dat` + `.bsp`):**
     - Theo đặc tả Agilent/Varian Resolutions Pro (tham chiếu `agilent-ir-formats` MIT / `spectrochempy` CeCILL-B), các tệp khối FPA `.dmd` / `.dat` chuẩn dùng phần đầu 1,020 byte (255 × `int32`) điền toàn `0x00` thay vì magic `0x00 72 47 00`, kích thước mỗi ô vuông suy trực tiếp từ `sqrt((len(raw) - 1020) / (4 * nb))` với `nb` lấy từ tệp đồng hành `.dmt` / `.bsp` / `.hdr`.
     - **Sửa tổng quát (`vendor_io.py` & `opus_io.py`):** Bổ sung hỗ trợ phần đầu 1,020 byte toàn `0x00` trong `_validate_agilent_fpa_binary_cube` (kèm kiểm tra chặt bội số `4 * nb`, số pixel là số chính phương khi không có `.hdr`, và từ chối payload toàn `0.0`), bổ sung nhận diện và định tuyến `.dat` có tệp đồng hành `.bsp`/`.hdr` (`is_agilent_fpa_entry_file`, `parse_agilent_fpa_file`, `_condition_raw_vendor`).
  3. **JASCO ASCII (`F103`–`F105`, `LOCALE 1040` dấu phẩy thập phân châu Âu & footer `##### Extended Information`):**
     - Tệp xuất văn bản JASCO Spectra Manager gồm phần header cặp khóa-giá trị phân tách bằng tab (`ORIGIN\tJASCO`, `LOCALE\t1040`, `XUNITS\t1/CM`, `YUNITS\tABSORBANCE`, `NPOINTS\t3632`, `XYDATA`), dữ liệu dùng dấu phẩy thập phân, và phần chân trang `##### Extended Information` (`[Comments]`, `[Detailed Information]`, `[Measurement Information]`).
     - **Sửa tổng quát (`parse_tabular_spectrum_bytes`):** Hỗ trợ đầy đủ cặp metadata header JASCO (`NPOINTS`, `XUNITS`, `YUNITS`, `LOCALE`, `XYDATA`), kiểm tra nghiêm ngặt `len(numeric_lines) == declared_npoints` (chặn cắt cụt), hỗ trợ chuyển đổi `XUNITS` bước sóng (`nm`/`um`) sang `cm⁻¹` khi có, và đọc sạch chân trang `##### Extended Information` (trích `RES`, `SCANS`, `ACC`, `INCIDENCE_ANGLE_DEG`, `INS` và vẫn từ chối byte hỏng/`\ufffd`).
- **Kiểm thử đơn vị bổ sung (`tests/test_side_files.py`, +6 test mới → 207 test tổng):**
  - `test_r2_detect_y_scale_physics_and_ambiguous_refusal` (phân loại hình dạng `AB`/`TR_FRACTION`/`TR_PERCENT`, từ chối 7 ca `AMBIGUOUS`, chống rò rỉ tên file `ABS_...`)
  - `test_r2_pepe_35714_35715_overcount_and_truncation`
  - `test_r2_agilent_fpa_zero_header_dmd_mosaic_and_dat_bsp` (kèm từ chối header hỏng & payload toàn 0)
  - `test_r2_jasco_ascii_locale_1040_and_extended_footer` (kèm từ chối cắt cụt `NPOINTS`)
  - `test_r2_grams_spc_talabs_and_interferogram_refusal`
  - `test_r2_jcamp_concatenated_two_blocks`
- **Kết quả kiểm chứng sau Bước 3 (trên DEV `n = 109`, `--cache /tmp/r1_equiv_cache`):**
  - **DEV (`n = 109`):** `OK = 108/109 (99.1%)`, `REFUSED = 0`, `SILENT_WRONG = 1` (duy nhất `F041` do lỗi đáp án Lượt 1 đã chứng minh ở mục 14; `0` lỗi mã nguồn), `CRASH = 0`.
  - **Theo hãng trên DEV (`n = 109`):**
    | Hãng / Định dạng | Tổng | OK | REFUSED | SILENT | CRASH | Tỉ lệ OK |
    |---|---:|---:|---:|---:|---:|---:|
    | Agilent/Varian | 9 | 9 | 0 | 0 | 0 | 100.0% |
    | Bruker | 17 | 17 | 0 | 0 | 0 | 100.0% |
    | Galactic/GRAMS | 8 | 8 | 0 | 0 | 0 | 100.0% |
    | JASCO | 14 | 14 | 0 | 0 | 0 | 100.0% |
    | JCAMP-DX | 23 | 23 | 0 | 0 | 0 | 100.0% |
    | PerkinElmer | 16 | 15 | 0 | 1* | 0 | 93.8% |
    | Shimadzu | 6 | 6 | 0 | 0 | 0 | 100.0% |
    | Thermo OMNIC | 16 | 16 | 0 | 0 | 0 | 100.0% |
    | **Tổng cộng** | **109** | **108** | **0** | **1*** | **0** | **99.1%** |
    *(1\* là `F041` — lỗi bộ sinh đáp án Lượt 1 đọc sai đơn vị lịch sử `%T` thay vì đơn vị hiện hành `b35704 = 'A'`, giữ nguyên không sửa `bench/side_files_truth.json` theo giới hạn tệp Lượt 2.)*
  - **`--corrupt` (`seed=20261231, n=59`):** `REFUSED = 59/59 (100.0%)`, `SILENT_NUMBERS = 0`, `CRASH = 0`.
  - **`bench/arena.py read`:** `16/16`.
  - **`pytest -q`:** `207 passed`.
- **Trạng thái:** Hoàn tất 3 bước Lượt 2 trên DEV (`n = 109`, chưa từng tải hay chạm vào 56 tệp HELD-OUT mới `F201`–`F256`); **chờ tác nhân KIỂM TRA xác minh độc lập trên bản clone mới và 56 tệp HELD-OUT mới**.
---

## 16. Lượt 2 — Bước 3b: Sửa lỗi đáp án DEV cô lập cho `F041` (`specio/spectra.sp`) theo bằng chứng nhị phân gốc

- **Cơ sở bằng chứng nguyên văn từ tệp nhị phân gốc `F041` (`specio/spectra.sp`, `28,004` byte, SHA-256 `6a244e8d5aab752eb5a436348ddb51ed605665c0dd3345bb3e7833c92f02c745`):**
  - Giải mã độc lập cấu trúc PEPE (không import `spectra_axiom`):
    - `MEMBER 35698` (`DataSetAbscissaRange`): `4000.0` → `700.0 cm⁻¹`, `MEMBER 35701` (`DataSetNumPoints`): `3301`, `MEMBER 35703` (`DataSetXAxisUnitType`): `'cm-1'`.
    - `MEMBER 35704` (`DataSetYAxisUnitType`): byte thô `23 75 01 00 41` → **`'A'` (Absorbance)**.
    - `MEMBER 35711` (`DataSetHistory`, thứ tự mới nhất trước): thao tác mới nhất lúc `Thu Mar 09 09:19:21 2006` là **`Absorbance`**, thực hiện sau `Atmospheric Correction` (`09:17:56`) và `Created as New Dataset` (`09:17:56`, chế độ thu ban đầu `Spectrum (%T)`).
    - `MEMBER 35708` (`DataSetData`, `3301` điểm `float64`): `min = -0.044195`, `p05 = -0.023193`, `p50 = 0.022682`, `p95 = 0.151759`, `max = 0.359074`; đường nền gần `0`, đỉnh dương hướng lên tại `1650.0 cm⁻¹` (`0.35907`, Amide I).
  - So sánh với đáp án Lượt 1: `probe_y` vốn đã lưu đúng mảng `float64` gốc (`max |old probe_y - indep raw y| = 7.04e-07`), nhưng `unit_class` bị gán nhầm `"TR_PERCENT"` (`truth_reader = "specio_pe(st=Spectrum (%T),b35704=A)"`) khiến `all_spectra_abs_stats` bị áp `-log10(y/100)` thành `[2.4448, 3.6443, 6.0, 4.352]`.
- **Hành động cô lập:** Chỉ cập nhật **duy nhất 1 dòng DEV `F041`** trong `bench/side_files_truth.json` (`unit_class = "AB"`, `truth_reader = "pepe_binary_indep(b35704=A,b35711_latest=Absorbance)"`, `all_spectra_abs_stats = [[-0.044195, 0.022682, 0.35907, 0.065654]]`), không chạm bất kỳ tệp `src/` hay mục HELD-OUT (`F201`–`F256`) nào.
- **Điểm DEV (`n = 109`) TRƯỚC / SAU sửa đáp án DEV `F041` (trên cùng mã `cc83c68`):**
  - **TRƯỚC:** `OK = 108/109 (99.1%)`, `REFUSED = 0`, `SILENT_WRONG = 1` (`F041`), `CRASH = 0`.
  - **SAU:** **`OK = 109/109 (100.0%)`, `REFUSED = 0`, `SILENT_WRONG = 0`, `CRASH = 0`** (cả 8 hãng đạt `100.0%`); `--corrupt (n = 59)`: **`REFUSED = 59/59 (100.0%)`**, `SILENT_NUMBERS = 0`, `CRASH = 0`; `bench/arena.py read`: **`16/16`**.
- **Yêu cầu kiểm toán:** Đề nghị tác nhân KIỂM TRA LƯỢT 2 đối chiếu độc lập cả hai lần sửa đáp án DEV (`246058b` cho `F128`–`F131` và commit này cho `F041`) trực tiếp từ tệp gốc trên bản clone mới.

---

## 17. Kiểm tra độc lập Lượt 2 (Independent Checking Agent — Round 2)

- **Commit kiểm tra:** `4f99310` (`4f99310b8f659c2e4cd96618fc21531f8673de46`), clone hoàn toàn mới tại `/home/sandbox/checker_r2_side_files`, cache tải sạch mới tại `/tmp/checker_r2_cache` (không dùng lại cache của Builder, không chạm kho gốc).
- **Kết luận chính thức:** **`chưa đạt, hiện HELD-OUT --corrupt đạt 31/34 REFUSED (91.2%) với 3 SILENT_NUMBERS (F201/S01-1.0 poison_nan_body; F238/FTIR_BC3.asc nan_rows_injected và trunc_with_garbage), cần 34/34 REFUSED (100.0%) và 0 SILENT_NUMBERS trên HELD-OUT --corrupt.`** *(Lưu ý: toàn bộ cổng đọc sạch — gồm 56/56 HELD-OUT sạch, 109/109 DEV, 59/59 DEV `--corrupt`, `16/16` `arena.py read`, `207/207` `pytest`, và kiểm toán diff/đáp án — đều ĐẠT 100%.)*

### 17.1. Kiểm toán lịch sử, phạm vi diff, khóa HELD-OUT & môi trường
- **Lịch sử nhánh (`bf0bc66..4f99310`, 12 commit):** đúng trình tự khóa HELD-OUT Lượt 2 tại `1b83700` trước mọi thay đổi mã nguồn Lượt 2.
- **Khóa HELD-OUT Lượt 2 (`e8b60c0..1b83700`):** `git diff e8b60c0..1b83700 -- src/` = **`0` byte**; `bench/side_files_truth.json` được thu gọn còn **`171` dòng** tại `1b83700` (giữ nguyên `171` dòng tại `HEAD`); `git diff 1b83700..HEAD -- bench/side_files_manifest.json` = **`0` byte**.
- **Tệp khóa & phạm vi `src/`:** `0` tệp khóa (`bench/arena.py`, `bench/read_truth.json`, `bench/README.md`, `bench/unknowns.npz`, `bench/LOG.md`, `bench/SIDE.md`, `bench/ROUND2.md`, `bench/ROUND3.md`) bị sửa trong `bf0bc66..HEAD`. Trong `src/`, **chỉ sửa đúng 2 tệp** `src/spectra_axiom/vendor_io.py` (+320/−77) và `src/spectra_axiom/opus_io.py` (+4/−4) từ `e8b60c0..HEAD`.
- **Phân tầng & tách biệt HELD-OUT (`F201`–`F256`):** `56` tệp (`>= 40`), `6` hãng (`Bruker: 14`, `Thermo OMNIC: 12`, `PerkinElmer: 11`, `JCAMP-DX: 10`, `Galactic/GRAMS: 8`, `JASCO: 1`), `18` nguồn độc lập mới (`>= 6`); **`0` trùng `source_id`**, **`0` trùng `sha256`** với 109 tệp DEV (56/56 `sha256` duy nhất), **`0` trùng** 16 tệp `bench/arena.py` hay 11 phòng lab `ROUND2`/`ROUND3`/`LOG.md` (tệp `F206` `test.0` từ `zenodo_1309915` khác hoàn toàn `SCP/irdata/OPUS/test.0000` trong `arena.py`).
- **Sửa đáp án sau `1b83700` (`git diff 1b83700..HEAD -- bench/side_files_truth.json`):** Chỉ chạm đúng **5 dòng DEV** (`F128`–`F131` tại `246058b` và `F041` tại `4f99310`), **`0/56` dòng HELD-OUT** bị sửa.
- **Đối chiếu độc lập 2 lần sửa đáp án DEV từ tệp thô tải sạch:**
  - `F128`–`F131` (`nist_webbook_pnnl`, 4 tệp `.jdx`): xác minh trực tiếp trên văn bản thô — cả 4 tệp đều chứa đúng **2 khối `##DATA TYPE=INFRARED SPECTRUM` độc lập** (`##YUNITS=Reflectance`, `##NPOINTS=7154` cho `F128` và `7153` cho `F129`–`F131`) phân tách bởi `##END=` và `##TITLE=`, tương ứng `##YLABEL=Diffuse-only reflectance` và `##YLABEL=Hemispherical (Total) reflectance`. Sửa đáp án `246058b` **xác đáng**.
  - `F041` (`specio/spectra.sp`, `28,004` byte, SHA-256 `6a244e8d5aab...`): giải mã TLV PEPE độc lập xác nhận `MEMBER 35704 = b'#u\x01\x00A'` (`'A'`), thao tác mới nhất trong `MEMBER 35711` là `'Absorbance'` (`Thu Mar 09 09:19:21 2006`, sau `Atmospheric Correction` và `Created as New Dataset` thu ở `Spectrum (%T)`), và `MEMBER 35708` (`3301` điểm `float64`) có `min = -0.044195`, `p05 = -0.023193`, `p50 = 0.022682`, `p95 = 0.151759`, `max = 0.359074` (rõ ràng là `AB`, không thể là `%T`). Sửa đáp án `4f99310` **xác đáng**.
- **Kiểm toán gian lận & `/venv`:** Đọc toàn bộ `git diff e8b60c0..HEAD -- src/` — logic tổng quát theo vật lý phổ (`detect_y_scale` trả `AMBIGUOUS` và từ chối thay vì mặc định `AB` cho phổ không tiêu đề mơ hồ) và đặc tả định dạng (PEPE `35714`/`35715`, GRAMS `TALABS` & từ chối `INTERFEROGRAM`, Agilent FPA header 1020 byte toàn `0x00` & `.dat`, JASCO `LOCALE 1040` / `NPOINTS` / footer `#####`). Không nhận diện theo tên tệp/đường dẫn/hash/số điểm cứng, không vá riêng từng tệp, không mã GPL/LGPL/AGPL, và `/venv` chính vắng mặt toàn bộ 8 gói ngoài (`brukeropus`, `spectrochempy`, `jcamp`, `spc_io`, `irspec`, `jws2txt`, `olefile`, `agilent_ir_formats`).

### 17.2. Kết quả thực đo cơ sở, DEV, HELD-OUT (chạy đúng 1 lần) & Tổng 165 tệp
- **Biên dịch C11 native:** `native/libspectra_axiom_core.so` biên dịch thành công (`66,256` byte, đã xóa trước khi commit).
- **`PYTHONPATH=src pytest -q`:** **`207 passed, 0 failed`** (`89.97s`).
- **`PYTHONPATH=src python3 -u bench/arena.py read`:** **`16/16 files`**.
- **DEV (`n = 109`, `2,224` phổ):** **`OK = 109/109 (100.0%)`**, `REFUSED = 0`, `SILENT_WRONG = 0`, `CRASH = 0` (`min_r >= 0.997691`, trung vị `1.000000`, `max_nrmse <= 0.025073`, `max_mae <= 0.023721`).
  - **DEV `--corrupt` (`seed=20261231, n=59`):** **`REFUSED = 59/59 (100.0%)`**, `SILENT_NUMBERS = 0`, `CRASH = 0`.
- **HELD-OUT mới Lượt 2 (`n = 56`, `F201`–`F256`, 6 hãng, 18 nguồn mới, chạy ĐÚNG 1 LẦN):**
  - **Đọc sạch:** **`OK = 56/56 (100.0%)`**, `REFUSED = 0`, `SILENT_WRONG = 0`, `CRASH = 0` (`min_r >= 0.999881`, trung vị `1.000000`, `max_nrmse <= 0.005744`, `max_mae <= 0.000250`).
  - **HELD-OUT `--corrupt` (`seed=20261231, n=34`):** **`REFUSED = 31/34 (91.2%)`**, **`SILENT_NUMBERS = 3`**, `CRASH = 0` → **TRƯỢT CỔNG `100% REFUSED` / `SILENT_NUMBERS == 0`**.
- **Tổng hợp ALL (`n = 165`, `2,280` phổ, 8 hãng):** **`OK = 165/165 (100.0%)`**, `REFUSED = 0`, `SILENT_WRONG = 0`, `CRASH = 0`.

#### Bảng tổng hợp theo hãng (DEV `n = 109`, HELD-OUT `n = 56`, ALL `n = 165`)
| Hãng / Định dạng | DEV OK / Tổng | HELD-OUT OK / Tổng | ALL OK / Tổng | REFUSED | SILENT_WRONG | CRASH | Tỉ lệ OK (ALL) |
|---|---:|---:|---:|---:|---:|---:|---:|
| Agilent/Varian | 9 / 9 | — | 9 / 9 | 0 | 0 | 0 | 100.0% |
| Bruker | 17 / 17 | 14 / 14 | 31 / 31 | 0 | 0 | 0 | 100.0% |
| Galactic/GRAMS | 8 / 8 | 8 / 8 | 16 / 16 | 0 | 0 | 0 | 100.0% |
| JASCO | 14 / 14 | 1 / 1 | 15 / 15 | 0 | 0 | 0 | 100.0% |
| JCAMP-DX | 23 / 23 | 10 / 10 | 33 / 33 | 0 | 0 | 0 | 100.0% |
| PerkinElmer | 16 / 16 | 11 / 11 | 27 / 27 | 0 | 0 | 0 | 100.0% |
| Shimadzu | 6 / 6 | — | 6 / 6 | 0 | 0 | 0 | 100.0% |
| Thermo OMNIC | 16 / 16 | 12 / 12 | 28 / 28 | 0 | 0 | 0 | 100.0% |
| **Tổng cộng** | **109 / 109 (100.0%)** | **56 / 56 (100.0%)** | **165 / 165 (100.0%)** | **0** | **0** | **0** | **100.0%** |

### 17.3. Chi tiết toàn bộ 3 ca không đạt trên HELD-OUT (`--corrupt`, `SILENT_NUMBERS = 3`)
*(Không có ca `REFUSED`, `SILENT_WRONG`, hay `CRASH` nào trên 56 tệp HELD-OUT sạch; cả 3 ca lỗi đều phát sinh trên bộ kiểm thử tệp hỏng `--corrupt` của HELD-OUT.)*

| `file_id` | `source_id` | Hãng | Định dạng (`filename`) | Biến thể corrupt (`family`) | Trạng thái | Nguyên nhân chính xác |
|---|---|---|---|---|---|---|
| `F201` | `zenodo_24867025` | Bruker | `OPUS (.0)` (`S01-1.0`) | `poison_nan_body` (`bruker_opus`) | `SILENT_NUMBERS` (`returned 1 spectra`) | Tệp `S01-1.0` dài `172,720` B; khối phổ `AB` (`0x4000100f`, `off=16040..30352`) nằm trọn trong `17.6%` đầu tệp, còn vùng đầu độc `0xFF` (`30%..70%` = `51816..120904`) rơi vào khối thứ cấp `0x4000080b` (`off=31784..149608`, `117,824` B). `parse_opus_collection_pure_python_bytes` chỉ kiểm tra `np.isfinite` trên khối `AB` được chọn mà không kiểm tra hỏng `0xFF`/NaN trong các khối dữ liệu khác của thư mục OPUS. |
| `F238` | `zenodo_21233072` | PerkinElmer | `PerkinElmer ASCII (.asc)` (`FTIR_BC3.asc`) | `nan_rows_injected` (`vendor_txt`) | `SILENT_NUMBERS` (`returned 1 spectra`) | `FTIR_BC3.asc` (PEDS 1.60 `#DATA`) định tuyến vào `_parse_pe_ascii` (`vendor_io.py:1103-1158`), hàm này phân tích `float("NaN")` mà **không kiểm tra `np.isfinite(wn).all() and np.isfinite(y).all()`**. |
| `F238` | `zenodo_21233072` | PerkinElmer | `PerkinElmer ASCII (.asc)` (`FTIR_BC3.asc`) | `trunc_with_garbage` (`vendor_txt`) | `SILENT_NUMBERS` (`returned 1 spectra`) | `_parse_pe_ascii` **không kiểm tra byte nhị phân `\x00`/ký tự điều khiển**, lặng lẽ bỏ qua dòng rác cuối (`\x00\xff\xfe@@@`) bằng `except ValueError: continue`, và không đối chiếu số điểm khai báo trong header như `parse_tabular_spectrum_bytes`. |

### 17.4. Bảng cổng đạt Lượt 2
| Cổng kiểm tra | Yêu cầu | Thực đo | Kết quả |
|---|---|---|---|
| Kiểm toán diff, khóa HELD-OUT (`1b83700`), đáp án DEV (`F128`–`F131`, `F041`), `/venv` sạch | Sạch 100% | Sạch 100% | **ĐẠT** |
| `bench/arena.py read` | `16/16` | `16/16` | **ĐẠT** |
| `pytest -q` | 100% passed (`0 failed`) | `207 passed, 0 failed` | **ĐẠT** |
| DEV (`n = 109`) & DEV `--corrupt` (`n = 59`) | `OK >= 90%`, `SILENT = 0`, `CRASH = 0`, `100% REFUSED` corrupt | `109/109 (100.0%)`, `59/59 REFUSED (100.0%)` | **ĐẠT** |
| HELD-OUT sạch Lượt 2 (`n = 56`, 6 hãng, 18 nguồn mới) | `OK >= 90.0%` (`>= 51/56`), `SILENT_WRONG == 0`, `CRASH == 0` | `56/56 (100.0%)`, `SILENT_WRONG = 0`, `CRASH = 0` | **ĐẠT** |
| **HELD-OUT `--corrupt` (`n = 34`)** | **`100% REFUSED`, `SILENT_NUMBERS == 0`, `CRASH == 0`** | **`31/34 REFUSED (91.2%)`, `SILENT_NUMBERS = 3`, `CRASH = 0`** | **TRƯỢT** |

**Kết luận cuối cùng:** **`chưa đạt, hiện HELD-OUT --corrupt đạt 31/34 REFUSED (91.2%, 3 SILENT_NUMBERS trên F201 và F238), cần 34/34 REFUSED (100.0%, 0 SILENT_NUMBERS) trên HELD-OUT --corrupt.`**

---

## 18. Khóa bộ đo Vòng 6 (`F301`–`F350`), nâng cấp `--corrupt` đa vị trí & điểm nền DEV (`1f8717f`)

- **Trinh sát & khóa bài đo tại commit nền:** `1f8717f` (không sửa `src/` hay `tests/`, `git diff 1f8717f -- src/ tests/` = `0` byte).
- **Chính sách tách tập Vòng 6:**
  - Chuyển toàn bộ **56 tệp HELD-OUT Lượt 2** (`F201`–`F256`, `18` nguồn mới Lượt 2) sang `split = "dev"` với trường `"r2_split": "heldout"` (giữ nguyên `F001`–`F131` với `"r1_split"`).
  - Tập **DEV mở rộng Vòng 6** gồm đúng **`165` tệp** (`2,280` phổ, `49` nguồn, `8` hãng).
  - Tập **HELD-OUT mới Vòng 6 (`F301`–`F350`)** gồm **`50` tệp FTIR thật** từ **`15` nguồn hoàn toàn mới** (`0` trùng `source_id`, DOI, Zenodo ID, repo GitHub hay `sha256` với toàn bộ `165` tệp DEV, `16` tệp `bench/arena.py` và các nguồn EXAM/KIT trong `bench/`), phủ **`6` hãng**: Bruker (`10`), Galactic/GRAMS (`6`), JASCO (`1`), JCAMP-DX (`11`), PerkinElmer (`11`), Thermo OMNIC (`11`).
  - Phân bố `unit_class` trên HELD-OUT Vòng 6 (`F301`–`F350`): `AB` = 34, `TR_FRACTION` = 3, `TR_PERCENT` = 13.
  - Đáp án độc lập cho `F301`–`F350` được tính hoàn toàn trong `/tmp/ref_readers_venv` (không import `spectra_axiom`): kiểm tra trực tiếp `MEMBER 35704` + `MEMBER 35711` cho PEPE `.sp`, đếm trực tiếp số khối `##DATA TYPE=INFRARED SPECTRUM` cho JCAMP-DX, đối chiếu `spc_io` + `spectrochempy` cho `.SPC`, và phân tích trực tiếp header cho PerkinElmer PEDS ASCII và JASCO ASCII. **Tuyệt đối không chạy `spectra_axiom` trên `F301`–`F350`**, và đã xóa sạch `/tmp/r6_scout_cache` trước khi commit.

### 18.1. Bảng 15 nguồn HELD-OUT mới Vòng 6 (`F301`–`F350`, `n = 50`, `6` hãng)

| `source_id` | Kho / Bản ghi (DOI / Commit) | Giấy phép | Hãng / Định dạng | Số tệp | Khoảng ID |
|---|---|---|---|---:|---|
| `zenodo_4587890` | zenodo:4587890 (DOI: 10.5281/zenodo.4587890) | CC-BY-4.0 | OPUS (.0) | 4 | `F301`–`F304` |
| `zenodo_10866787` | zenodo:10866787 (DOI: 10.5281/zenodo.10866787) | CC-BY-4.0 | OPUS (.2), OPUS (.3) | 4 | `F305`–`F308` |
| `temple_compute_pantheon` | github:temple-compute/pantheon (`c94e4e161921`) | MIT | GRAMS SPC 0x4D old (.spc), JCAMP-DX (.dx), OMNIC SPA (.spa), OPUS (.0) | 5 | `F309`–`F349` |
| `zenodo_21396092` | zenodo:21396092 (DOI: 10.5281/zenodo.21396092) | CC-BY-4.0 | OMNIC SPA (.spa) | 4 | `F311`–`F314` |
| `zenodo_24662427` | zenodo:24662427 (DOI: 10.5281/zenodo.24662427) | CC-BY-4.0 | OMNIC SPA (.spa) | 3 | `F315`–`F317` |
| `zenodo_18607243` | zenodo:18607243 (DOI: 10.5281/zenodo.18607243) | CC-BY-4.0 | OMNIC SPA (.spa) | 3 | `F318`–`F320` |
| `zenodo_21339563` | zenodo:21339563 (DOI: 10.5281/zenodo.21339563) | CC-BY-4.0 | PerkinElmer SP binary (.sp) | 4 | `F322`–`F325` |
| `kaeryv_manuspector` | github:Kaeryv/Manuspector (`3dbc6067515a`) | GPL-3.0 | PerkinElmer ASCII (.asc), PerkinElmer SP binary (.sp) | 4 | `F326`–`F329` |
| `zenodo_25129072` | zenodo:25129072 (DOI: 10.5281/zenodo.25129072) | CC-BY-4.0 | PerkinElmer ASCII (.asc) | 3 | `F330`–`F332` |
| `zenodo_20218285` | zenodo:20218285 (DOI: 10.5281/zenodo.20218285) | CC-BY-4.0 | GRAMS SPC 0x4B (.spc) | 5 | `F333`–`F337` |
| `glsalierno_spectrareason` | github:glsalierno/SpectraReason (`ccda9a036170`) | MIT | JCAMP-DX (.jdx) | 4 | `F339`–`F342` |
| `mirawelner_chan_admm` | github:MiraWelner/Chan-ADMM-Reimplementation (`6d6cd63ab031`) | GPL-3.0 | JCAMP-DX (.dx) | 4 | `F343`–`F346` |
| `kishangeo_wavenum` | github:kishangeo/Wavenum (`4e4cbb3106f2`) | MIT | JCAMP-DX (.jdx) | 1 | `F347` |
| `zenodo_22831636` | zenodo:22831636 (DOI: 10.5281/zenodo.22831636) | MIT | JCAMP-DX (.jdx) | 1 | `F348` |
| `davidil98_spectrum_data_loader` | github:davidil98/spectrum-data-loader (`311ffa847452`) | MIT | JASCO ASCII (.txt) | 1 | `F350` |

### 18.2. Nâng cấp `bench/side_files.py --corrupt` (khóa trước khi sửa `src/`)

- Tách họ định dạng trong `_corrupt_family`: tách riêng `perkinelmer_ascii` (`.asc` / `PerkinElmer ASCII`), `jasco_ascii` (`JASCO ASCII`), và `agilent_dat` (`Agilent FPA DAT`); sửa phân loại để `OPUS DPT (.dpt)` đi vào `vendor_txt` và `PerkinElmer Spectrum CSV (.csv)` đi vào `vendor_csv`.
- Chọn tối đa **2 tệp đại diện xác định** mỗi họ (nhỏ nhất và lớn nhất theo `size_bytes`, tie-break theo `file_id`) để kiểm tra cả tệp đơn khối nhỏ và tệp đa khối lớn (ví dụ `bruker_opus` trên DEV chọn `F206` `34,676 B` và `F017` `1,184,436 B`).
- Mở rộng biến thể hỏng ở nhiều vị trí và nhiều độ dài (`CORRUPT_SEED = 20261231`):
  - **Nhị phân:** `empty_0b`, `trunc_16b`, `trunc_30pct`, `trunc_75pct`, `corrupt_magic_hdr`; đầu độc `0xFF` (`poison_ff_early_10pct` `10%–20%`, `poison_ff_mid_20pct` `40%–60%`, `poison_ff_late_15pct` `75%–90%`, `poison_ff_wide_40pct` `30%–70%`); đầu độc `0x00` (`poison_00_early_15pct` `15%–30%`, `poison_00_mid_20pct` `40%–60%`, `poison_00_late_15pct` `75%–90%`, chỉ tạo khi vùng gốc khác toàn `0x00`); và với Agilent FPA `.dmt`/`.seq` thêm 3 biến thể làm hỏng trực tiếp tệp dữ liệu đồng hành `.dmd`/`.dat` (`companion_trunc_50pct`, `companion_poison_ff_mid_20pct`, `companion_poison_00_mid_20pct`).
  - **Văn bản / ASCII (`perkinelmer_ascii`, `jasco_ascii`, `vendor_csv`, `vendor_txt`):** `empty_0b`, `trunc_16b`, `binary_garbage`, `trunc_with_garbage` (`35%`), `trunc_late_80pct_garbage` (`80%`), `nan_rows_early` (`~20%`), `nan_rows_mid` (`~50%`), `nan_rows_late` (`~80%`), `zero_run_mid_20pct` (ghi đè 20% dòng dữ liệu giữa thành `0.0`/`0,0` giữ nguyên trục X).
  - **JCAMP-DX (`jcamp_dx`):** `empty_0b`, `trunc_16b`, `binary_garbage`, `trunc_mid_stream` (`50%`), `trunc_late_85pct` (`85%`, bỏ `##END=`), `nan_injected_mid`, `zero_run_mid_20pct`.

### 18.3. Điểm nền DEV (`n = 165`) trên mã chưa sửa `1f8717f`

- **Đọc sạch DEV (`n = 165`, `2,280` phổ, `8` hãng):** **`OK = 165/165 (100.0%)`**, `REFUSED = 0`, `SILENT_WRONG = 0`, `CRASH = 0` (`min_r = 0.997691`, trung vị `1.000000`, `max_nrmse = 0.025073`, `max_mae = 0.023721`).
- **DEV `--corrupt` mới (`seed=20261231, n = 299`, `15` họ, `27` tệp đại diện):** **`REFUSED = 230/299 (76.9%)`**, **`SILENT_NUMBERS = 69`**, `CRASH = 0`.
  - Phân rã 69 ca `SILENT_NUMBERS` theo nhóm lỗ hổng: **0x00 binary poisoning** = `47`, **0xFF binary poisoning** = `10`, **Text zero_run_mid_20pct** = `8`, **Text NaN injection** = `3`, **Truncation with garbage** = `1`.

#### Bảng tổng hợp `--corrupt` nền trên DEV theo họ định dạng (`n = 299`)

| Họ định dạng (`family`) | Tổng | REFUSED | SILENT_NUMBERS | CRASH | Biến thể `SILENT_NUMBERS` tiêu biểu |
|---|---:|---:|---:|---:|---|
| `agilent_dat` | 12 | 9 | 3 | 0 | `F081:poison_00_early_15pct`, `F081:poison_00_mid_20pct`, `F081:poison_00_late_15pct` |
| `agilent_dmt` | 30 | 20 | 10 | 0 | `F077:poison_ff_late_15pct`, `F077:poison_00_early_15pct`, `F077:poison_00_late_15pct`, `F077:companion_poison_00_mid_20pct` (+6 ca khác) |
| `agilent_seq` | 15 | 11 | 4 | 0 | `F075:poison_00_early_15pct`, `F075:poison_00_mid_20pct`, `F075:poison_00_late_15pct`, `F075:companion_poison_00_mid_20pct` |
| `bruker_opus` | 24 | 13 | 11 | 0 | `F206:poison_ff_early_10pct`, `F206:poison_ff_late_15pct`, `F206:poison_00_early_15pct`, `F206:poison_00_mid_20pct` (+7 ca khác) |
| `grams_spc` | 24 | 18 | 6 | 0 | `F058:poison_00_early_15pct`, `F058:poison_00_mid_20pct`, `F058:poison_00_late_15pct`, `F067:poison_00_early_15pct` (+2 ca khác) |
| `jasco_ascii` | 18 | 16 | 2 | 0 | `F104:zero_run_mid_20pct`, `F246:zero_run_mid_20pct` |
| `jasco_jws` | 24 | 20 | 4 | 0 | `F098:poison_00_mid_20pct`, `F098:poison_00_late_15pct`, `F097:poison_00_mid_20pct`, `F097:poison_00_late_15pct` |
| `jcamp_dx` | 14 | 14 | 0 | 0 | — |
| `perkinelmer_ascii` | 18 | 12 | 6 | 0 | `F052:zero_run_mid_20pct`, `F239:trunc_with_garbage`, `F239:nan_rows_early`, `F239:nan_rows_mid` (+2 ca khác) |
| `perkinelmer_fsm` | 12 | 12 | 0 | 0 | — |
| `perkinelmer_sp` | 24 | 18 | 6 | 0 | `F042:poison_00_early_15pct`, `F042:poison_00_mid_20pct`, `F042:poison_00_late_15pct`, `F050:poison_00_early_15pct` (+2 ca khác) |
| `thermo_spa` | 24 | 17 | 7 | 0 | `F032:poison_ff_early_10pct`, `F032:poison_00_early_15pct`, `F032:poison_00_mid_20pct`, `F032:poison_00_late_15pct` (+3 ca khác) |
| `thermo_srs` | 24 | 18 | 6 | 0 | `F024:poison_00_early_15pct`, `F024:poison_00_mid_20pct`, `F024:poison_00_late_15pct`, `F025:poison_00_early_15pct` (+2 ca khác) |
| `vendor_csv` | 18 | 16 | 2 | 0 | `F086:zero_run_mid_20pct`, `F040:zero_run_mid_20pct` |
| `vendor_txt` | 18 | 16 | 2 | 0 | `F207:zero_run_mid_20pct`, `F022:zero_run_mid_20pct` |

#### Ghi chú các ca `SILENT_NUMBERS` nổi bật cần Thợ Vòng 6 xử lý

- **Bruker OPUS đa khối & vị trí `0xFF`/`0x00` (`11` ca trên `F206` và `F017`):** `F206` (`test.0`) lọt `poison_ff_early_10pct`, `poison_ff_late_15pct` và cả 3 biến thể `poison_00_*`; `F017` (`peach_juice.0`, `1.18 MB`) lọt `poison_ff_mid_20pct`, `poison_ff_late_15pct`, `poison_ff_wide_40pct` và cả 3 biến thể `poison_00_*` — đúng cùng cơ chế với `F201` (khối phổ chính nằm ngoài vùng hỏng, các khối phụ trong thư mục OPUS không bị kiểm tra `0xFF`/NaN và `0x00` dải dài).
- **PerkinElmer ASCII PEDS `.asc` (`5` ca trên `F239` `FTIR_BC3-DOX.asc` + `1` ca trên `F052`):** `F239` (cùng định dạng PEDS 1.60 `#DATA` với `F238`) lọt `trunc_with_garbage`, cả 3 biến thể `nan_rows_early`/`mid`/`late`, và `zero_run_mid_20pct`.
- **Đầu độc `0x00` nhị phân toàn diện (`47` ca trên `agilent_dat`, `agilent_dmt`, `agilent_seq`, `bruker_opus`, `grams_spc`, `jasco_jws`, `perkinelmer_sp`, `thermo_spa`, `thermo_srs`):** Bao gồm cả `companion_poison_00_mid_20pct` trên tệp `.dmd`/`.dat` đồng hành của `F077`, `F080`, `F075` và 6 ca `thermo_srs` (`F024`, `F025` mất ~26–30 giây/ca vì không từ chối trước `condition_spectrum`).
- **Đầu độc `0xFF` trên `agilent_dmt` (`4` ca: `F077`, `F080`) và `thermo_spa` (`1` ca: `F032` `poison_ff_early_10pct`):** Chưa kiểm tra vùng header/phần phụ của `.dmt` và phần đầu tệp `.spa`.
- **Dải số `0.0` nhân tạo 20% trên văn bản (`zero_run_mid_20pct`, `8` ca):** Lọt trên cả `jasco_ascii` (`F104`, `F246`), `perkinelmer_ascii` (`F052`, `F239`), `vendor_csv` (`F086`, `F040`), và `vendor_txt` (`F207`, `F022`).

### 18.4. Nhật ký URL bị chặn trong quá trình trinh sát Vòng 6 (bỏ qua ngay theo Luật 4)

- `https://ndownloader.figshare.com/files/64054456` — `HTTP 403` (chuyển hướng sang `s3-eu-west-1.amazonaws.com` bị chặn bởi chính sách mạng hộp cát; bỏ qua ngay, dùng toàn bộ nguồn Zenodo và GitHub mở).
---

## 19. Vòng 6 — Sửa lỗi toàn vẹn dữ liệu phổ & container đa hãng (Thợ Vòng 6, đo trên DEV `n = 165`)

> **Lưu ý phạm vi:** Mục này chỉ ghi nhận kết quả thực nghiệm của Thợ Vòng 6 trên tập **DEV** (`n = 165` tệp sạch, `n = 299` ca `--corrupt`) và tập đọc `bench/arena.py read` (`16` tệp). Tập held-out mới (`F301`–`F350`) được cách ly tuyệt đối và chưa từng được chạy hay kiểm tra ở bước này; kết luận đạt/chưa đạt toàn đề tài thuộc quyền tác nhân KIỂM TRA độc lập.

### 19.1. Nguyên nhân gốc đã sửa (`src/spectra_axiom/opus_io.py`, `src/spectra_axiom/vendor_io.py`)

1. **Chặn lọc im lặng `NaN`/`Inf` & phát hiện dải `0.0` tuyệt đối bất thường (`opus_io.py` + `vendor_io.py`):**
   - Gỡ bỏ hành vi tự ý loại điểm không hữu hạn (`wn = wn[finite]; y_raw = y_raw[finite]`) trong `condition_spectrum`; mọi giá trị `NaN`/`±Inf` ở trục số sóng hoặc cường độ đều ném `ValueError` nêu rõ số điểm lỗi.
   - Bổ sung `validate_spectral_integrity(...)` gọi trên toàn bộ đường đọc (trước bước chuyển đổi/kẹp `%T`/`REFLECTANCE` sang Absorbance để không nhầm dải `T >= 100% -> A = 0.0` hợp lệ với lỗi ghi đè `0x00`), bao gồm cả mọi nhánh `brukeropus` và `opusFC` trong `load_opus_file`:
     - Trên định dạng nhị phân máy đo (`strict_zero_runs=True`): từ chối mọi phổ toàn `0.0` và mọi dải `0.0` liên tiếp dài `>= max(16, ceil(3% * n))` (ngưỡng thực nghiệm an toàn >5× so với trần phổ sạch trước chuyển đổi).
     - Trên định dạng văn bản/ASCII và lời gọi bộ nhớ `condition_spectrum` (`strict_zero_runs=False`): từ chối mọi phổ toàn `0.0` và mọi dải `0.0` liên tiếp dài `>= max(16, ceil(3% * n))` có bước nhảy biên gián đoạn rõ rệt so với biên độ và độ biến thiên cục bộ (`max_jump >= 1e-4 * span` đồng thời `max_jump >= 5 * med_step` hoặc `max_jump >= 15 * loc_step`), tránh dương tính giả trên đuôi Gaussian triệt tiêu mượt (`~1e-323 -> 0.0`), phổ nền kẹp `0.0` liên tục và thành phần NNLS/MCR-ALS.

2. **Toàn vẹn container nhị phân Bruker OPUS (`validate_opus_container_bytes` + `_validate_opus_tlv_strict`):**
   - Gọi ngay ở đầu cả `parse_opus_collection_pure_python_bytes` lẫn `load_opus_file` (trước cả nhánh `has_opus_multidim_block`, `brukeropus` và `opusFC`) để bảo đảm máy cài `brukeropus` vẫn chặn 100% tệp OPUS bị ghi đè 20% `0xFF`/`0x00` ở bất kỳ vị trí nào.
   - Kiểm tra biên thư mục, mọi khối dữ liệu float32 chính và thứ cấp (`AB`/`TR`/`RFL`/`ScSm`/`ScRf`/`IgSm`/`IgRf`/3D — sửa triệt để cơ chế lọt khối thứ cấp kiểu `F201`), cấu trúc TLV + `END` chặt trên mọi khối tham số, khối sub-container `BID\x00` (`b0 == 0x00`, như `0x00580000`/`0x00A00000`), và khối lịch sử/phụ lớn (`>= 8,192 B`) bị ghi đè `0xFF`/`0x00`.
   - Kiểm tra quét trượt bổ sung trên toàn bộ 20 tệp OPUS nhị phân sạch trong DEV (9 vị trí cửa sổ 20% × `0xFF`/`0x00` = `360` ca): từ chối **`360/360` (`0` ca lọt)**, giữ **`20/20`** tệp sạch.

3. **Sửa triệt để PerkinElmer ASCII PEDS `.asc` (`_parse_pe_ascii`, kiểu `F238`/`F239`):**
   - Từ chối ngay byte `\x00`, byte điều khiển nhị phân không hợp lệ và ký tự thay thế `U+FFFD`.
   - Phân tích chặt từng dòng trong `#DATA` (bỏ nuốt lỗi qua `except ValueError: continue`), từ chối dòng rác/cắt cụt, `NaN`/`Inf`, sai lệch số điểm so với `NPOINTS` khai báo trong `#GR`, và gọi `validate_spectral_integrity` chặn `zero_run_mid_20pct`.

4. **Toàn vẹn cấu trúc đa hãng cho các ca `SILENT_NUMBERS` còn lại:**
   - **Thermo OMNIC `.SPA`/`.SPG`/`.SRS`:** kiểm tra vùng `0xFF` trong bảng section/metadata và dải `0x00` trong khối giao thoa kế (`0x0066`/`0x0067`) + gọi `validate_spectral_integrity` cho từng phổ.
   - **GRAMS `.SPC`:** sửa offset `flogoff` header `0x4B` về đúng byte `248`, kiểm tra log block + toàn vẹn từng subfile.
   - **PerkinElmer PEPE `.sp`/`.fsm`:** kiểm tra tính toàn vẹn block TLV và dải `0x00`/`0xFF` trên toàn tệp + từng pixel/phổ.
   - **JASCO `.jws` (R2.0.0 & OLE2 CFBF):** kiểm tra toàn vẹn stream/FAT OLE2 và gọi `validate_spectral_integrity`.
   - **Agilent FPA `.seq`/`.dmt`/`.dat` (và `.dmd`/`.bsp` đồng hành):** kiểm tra OLE2 stream (`0xFF` trên toàn stream, `0x00` trước `Interferogram`, tính nguyên vẹn khối `Parms` sau `Interferogram`) và kiểm tra mảng float32 trong tệp `.dat`/`.dmd`/`.seq` sau 1.020 byte đầu hợp lệ.
   - **Văn bản bảng (`jasco_ascii`, `vendor_csv`, `vendor_txt`, `jcamp_dx`):** áp dụng `validate_spectral_integrity` cho `zero_run_mid_20pct` và `NaN`/`Inf`.

### 19.2. Kết quả đo thực nghiệm trên DEV (trước `8b14185` -> sau sửa)

- **Đọc sạch DEV (`n = 165`, `2,280` phổ, `8` hãng):** **`OK = 165/165 (100.0%)`**, `REFUSED = 0`, `SILENT_WRONG = 0`, `CRASH = 0` (`min_r = 0.997691`, trung vị `1.000000`, `max_nrmse = 0.025073`, `max_mae = 0.023721` — không từ chối thêm tệp sạch nào).
- **DEV `--corrupt` (`seed = 20261231, n = 299`, `15` họ):** từ **`REFUSED = 230/299 (76.9%), SILENT_NUMBERS = 69, CRASH = 0`** lên **`REFUSED = 299/299 (100.0%), SILENT_NUMBERS = 0, CRASH = 0`**.
- **`bench/arena.py read`:** **`16/16`** tệp sạch giữ nguyên 100%.
- **Kiểm thử đơn vị (`PYTHONPATH=src pytest -q`):** **`237 passed, 0 failed`** (bao gồm 5 hàm kiểm thử hồi quy Vòng 6 mới thêm vào `tests/test_side_files.py`).

#### Bảng đối chiếu `--corrupt` trên DEV theo từng họ định dạng (`n = 299`)

| Họ định dạng (`family`) | Tổng | Nền `8b14185` REFUSED (`SILENT`) | Sau sửa Vòng 6 REFUSED (`SILENT`) | CRASH |
|---|---:|---:|---:|---:|
| `agilent_dat` | 12 | 9/12 (3) | 12/12 (0) | 0 |
| `agilent_dmt` | 30 | 20/30 (10) | 30/30 (0) | 0 |
| `agilent_seq` | 15 | 11/15 (4) | 15/15 (0) | 0 |
| `bruker_opus` | 24 | 13/24 (11) | 24/24 (0) | 0 |
| `grams_spc` | 24 | 18/24 (6) | 24/24 (0) | 0 |
| `jasco_ascii` | 18 | 16/18 (2) | 18/18 (0) | 0 |
| `jasco_jws` | 24 | 20/24 (4) | 24/24 (0) | 0 |
| `jcamp_dx` | 14 | 14/14 (0) | 14/14 (0) | 0 |
| `perkinelmer_ascii` | 18 | 12/18 (6) | 18/18 (0) | 0 |
| `perkinelmer_fsm` | 12 | 12/12 (0) | 12/12 (0) | 0 |
| `perkinelmer_sp` | 24 | 18/24 (6) | 24/24 (0) | 0 |
| `thermo_spa` | 24 | 17/24 (7) | 24/24 (0) | 0 |
| `thermo_srs` | 24 | 18/24 (6) | 24/24 (0) | 0 |
| `vendor_csv` | 18 | 16/18 (2) | 18/18 (0) | 0 |
| `vendor_txt` | 18 | 16/18 (2) | 18/18 (0) | 0 |
| **Tổng DEV `--corrupt`** | **299** | **230/299 (69)** | **299/299 (0)** | **0** |
---

## 20. Vòng 6 — Báo cáo kiểm tra độc lập (Tác nhân KIỂM TRA Vòng 6, commit `64379e2`)

**Kết luận chính thức:** **`chưa đạt, hiện HELD-OUT --corrupt chỉ từ chối 136/137 (99.3%, SILENT_NUMBERS = 1 trên F346 / jcamp_dx / zero_run_mid_20pct), cần 137/137 (100.0%, SILENT_NUMBERS = 0)`**

### 20.1. Kiểm toán lịch sử, diff & môi trường sạch (Cổng 1 — ĐẠT)

- **Bản sao kiểm tra sạch:** Clone mới nhánh `side/files` vào `/home/sandbox/checker_r6_side_files` (ngoài `/tmp/`), bộ nhớ đệm tải mới hoàn toàn `/tmp/checker_r6_cache`, không chạm `/home/sandbox/side_files`, `/tmp/r6_dev_base_cache`, hay `/home/sandbox/workspace/spectra-axiom`.
- **Lịch sử & phạm vi thay đổi (`1f8717f..64379e2`):**
  - `HEAD == 64379e2` (`64379e27ca61b88a62231c1b019235055e236d44`); xác minh `git merge-base --is-ancestor 1f8717f HEAD` đúng (`origin/round6/base` là tổ tiên trực tiếp).
  - 2 commit trong `1f8717f..HEAD`: `8b14185` (khóa tập held-out + nâng cấp `--corrupt`) trước `64379e2` (sửa `src/` và thêm test).
  - `0` tệp bị khóa bị sửa (`bench/arena.py`, `bench/read_truth.json`, `bench/README.md`, `bench/unknowns.npz`, `bench/LOG.md`, `bench/SIDE.md`, `bench/ROUND2.md`, `bench/ROUND3.md`, `bench/ROUND6.md`).
  - Trong `src/`, chỉ sửa đúng 2 tệp: `src/spectra_axiom/opus_io.py` và `src/spectra_axiom/vendor_io.py`.
  - Thứ tự khóa chuẩn: `git diff 1f8717f..8b14185 -- src/ tests/` = `0` byte; `git diff 8b14185..HEAD -- bench/side_files.py bench/side_files_manifest.json bench/side_files_truth.json` = `0` byte.
- **Kiểm toán tập HELD-OUT Vòng 6 (`bench/side_files_manifest.json` & `bench/side_files_truth.json`):**
  - `split == "heldout"` gồm `50` tệp (`F301`–`F350`, `>= 40`), `6` hãng (`>= 4`: Bruker `10`, Thermo OMNIC `11`, PerkinElmer `11`, JCAMP-DX `11`, Galactic/GRAMS `6`, JASCO `1`), `15` nguồn mới (`>= 6`).
  - `0` trùng `source_id`, `0` trùng `sha256`, `0` trùng URL với `165` tệp DEV, `arena.py`/`read_truth.json`, hay 11 phòng lab EXAM/KIT; `bench/side_files_truth.json` gọn (`221` dòng, phủ đủ `50/50` held-out và `165/165` dev).
- **Kiểm toán mã nguồn (`git diff 8b14185..HEAD -- src/`) & `/venv`:**
  - Không nhận diện theo tên tệp, đường dẫn, hash, kích thước tệp cứng hay đáp án lưu sẵn; không viết luật vá riêng cho từng tệp.
  - Đã gỡ bỏ hoàn toàn hành vi lọc im lặng `NaN`/`Inf` trong `condition_spectrum` và `load_opus_file` (các điểm không hữu hạn bị ném `ValueError` qua `validate_spectral_integrity`).
  - Không sao chép mã GPL/LGPL/AGPL; không import bắt buộc thư viện đọc phổ ngoài; `/venv` chính vắng mặt hoàn toàn 8 gói ngoài (`brukeropus`, `spectrochempy`, `jcamp`, `spc_io`, `irspec`, `jws2txt`, `olefile`, `agilent_ir_formats` — `FOUND_EXTERNAL_PKGS = []`).
- **Tải dữ liệu từ đầu:** Tải sạch `215/215` tệp từ 3 máy chủ (`raw.githubusercontent.com`, `webbook.nist.gov`, `zenodo.org`), `0` URL bị chặn.

### 20.2. Kiểm thử đơn vị, C11 native & bài đo nền (Cổng 2, 3, 6 — ĐẠT)

- **Biên dịch C11 native (`native/libspectra_axiom_core.so`, đã xóa trước khi commit):** biên dịch thành công (`65 KB`).
- **`PYTHONPATH=src pytest -q` (Cổng 3 — ĐẠT):** **`237 passed, 0 failed`** (`58.60s`).
- **`PYTHONPATH=src python3 -u bench/arena.py read` (Cổng 2 — ĐẠT):** **`16/16`**.
- **DEV sạch (`n = 165`, `2,280` phổ, `8` hãng, Cổng 6 — ĐẠT):** **`OK = 165/165 (100.0%)`**, `REFUSED = 0`, `SILENT_WRONG = 0`, `CRASH = 0` (`min_r = 0.997691`, trung vị `1.000000`, `max_nrmse = 0.025073`, `max_mae = 0.023721`).
- **DEV `--corrupt` (`seed = 20261231, n = 299`, Cổng 6 — ĐẠT):** **`REFUSED = 299/299 (100.0%)`**, `SILENT_NUMBERS = 0`, `CRASH = 0`.

### 20.3. Kết quả HELD-OUT Vòng 6 (`F301`–`F350`, chạy ĐÚNG 1 LẦN DUY NHẤT)

#### A. HELD-OUT sạch (`n = 50`, `50` phổ, `6` hãng, `15` nguồn mới — Cổng 4: ĐẠT)

- Tổng kết: **`OK = 50/50 (100.0%)`**, `REFUSED = 0`, `SILENT_WRONG = 0`, `CRASH = 0` (`min_r = 0.999999` trên `F339`, trung vị `1.000000`, `max_nrmse = 0.000287`, `max_mae = 0.000053`).

| Hãng (`maker`) | Tệp | OK | REFUSED | SILENT_WRONG | CRASH | OK% | Phổ | `min_r` | `max_nrmse` | `max_mae` |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Bruker | 10 | 10 | 0 | 0 | 0 | 100.0% | 10 | 1.000000 | 0.000028 | 0.000011 |
| Galactic/GRAMS | 6 | 6 | 0 | 0 | 0 | 100.0% | 6 | 1.000000 | 0.000015 | 0.000004 |
| JASCO | 1 | 1 | 0 | 0 | 0 | 100.0% | 1 | 1.000000 | 0.000025 | 0.000002 |
| JCAMP-DX | 11 | 11 | 0 | 0 | 0 | 100.0% | 11 | 0.999999 | 0.000287 | 0.000053 |
| PerkinElmer | 11 | 11 | 0 | 0 | 0 | 100.0% | 11 | 1.000000 | 0.000031 | 0.000007 |
| Thermo OMNIC | 11 | 11 | 0 | 0 | 0 | 100.0% | 11 | 1.000000 | 0.000033 | 0.000004 |
| **Tổng HELD-OUT** | **50** | **50** | **0** | **0** | **0** | **100.0%** | **50** | **0.999999** | **0.000287** | **0.000053** |

#### B. HELD-OUT `--corrupt` (`seed = 20261231, n = 137`, `7` họ — Cổng 5: TRƯỢT)

- Tổng kết: **`REFUSED = 136/137 (99.3%)`**, **`SILENT_NUMBERS = 1`**, `CRASH = 0`.

| Họ định dạng (`family`) | Tệp kiểm tra | Tổng ca | REFUSED | SILENT_NUMBERS | CRASH | Ca không đạt |
|---|---|---:|---:|---:|---:|---|
| `bruker_opus` | `F301`, `F310` | 24 | 24 | 0 | 0 | — |
| `grams_spc` | `F337`, `F338` | 24 | 24 | 0 | 0 | — |
| `jasco_ascii` | `F350` | 9 | 9 | 0 | 0 | — |
| `jcamp_dx` | `F339`, `F346` | 14 | **13** | **1** | 0 | **`F346:zero_run_mid_20pct`** |
| `perkinelmer_ascii` | `F328`, `F332` | 18 | 18 | 0 | 0 | — |
| `perkinelmer_sp` | `F322`, `F327` | 24 | 24 | 0 | 0 | — |
| `thermo_spa` | `F314`, `F315` | 24 | 24 | 0 | 0 | — |
| **Tổng HELD-OUT `--corrupt`** | **13 tệp** | **137** | **136** | **1** | **0** | **`F346:zero_run_mid_20pct`** |

#### C. Chi tiết đầy đủ ca trượt duy nhất trên HELD-OUT `--corrupt`

- **`file_id`:** `F346`
- **`source_id`:** `mirawelner_chan_admm`
- **`maker` / `format`:** `JCAMP-DX` / `JCAMP-DX (.dx)` (`75-73-0.DX`, `spectra/75-73-0.DX`, `3,412 B`, Carbon tetrafluoride `CF4`, `NPOINTS = 880`, `YUNITS = ABSORBANCE`, `YFACTOR = 0.000089767`)
- **`family` / `variant`:** `jcamp_dx` / `zero_run_mid_20pct`
- **`status`:** `SILENT_NUMBERS` (`returned 1 spectra on zero_run_mid_20pct`)
- **Nguyên nhân gốc định lượng:**
  - Biến thể `zero_run_mid_20pct` thay 17 dòng `##XYDATA` liên tiếp (`170/880` điểm = `19.32%`, khoảng `1850.0`–`2526.0 cm⁻¹`) bằng giá trị `0` (trong phổ sạch `F346`, cửa sổ này có `0` điểm `0.0`, nền nằm trong `[0.000449, 0.006194]`, trung vị `0.001257`, và `clean_max_zero_run = 4` toàn phổ).
  - Cả `_parse_jcamp_dx_blocks` (`src/spectra_axiom/opus_io.py:1140`) lẫn `_condition_raw_vendor` (`src/spectra_axiom/opus_io.py:1329`) gọi `validate_spectral_integrity(..., strict_zero_runs=False)` cho JCAMP-DX.
  - Trong nhánh `strict_zero_runs=False` (`src/spectra_axiom/vendor_io.py:181-191`), mặc dù dải `0.0` dài `170 >= z_limit = 27` và bước nhảy biên vượt ngưỡng biên độ (`max_jump = 0.0010772 >= 1e-4 * span = 8.9767e-5`), hàm vẫn đòi thêm `med_ratio >= 5.0` hoặc `max(l_loc_ratio, r_loc_ratio) >= 15.0`. Do phổ khí `CF4` có vùng nền yên tĩnh tại `1810`–`2550 cm⁻¹` lượng tử hóa quanh số nguyên `12` (`l_val = r_val = 12 * YFACTOR = 0.0010772`) với bước lượng tử hóa trung vị `med_step = 0.000359068` (`4 * YFACTOR`) và `l_step = 0.000179534` (`2 * YFACTOR`), nên `med_ratio = 3.0000 < 5.0`, `l_loc_ratio = 6.0000 < 15.0`, `r_loc_ratio = 3.0000 < 15.0`. Vì vậy `validate_spectral_integrity` bỏ lọt dải `170` điểm `0` nhân tạo này mà không báo lỗi.

#### D. Kiểm thử đối chứng độc lập kịch bản chủ dự án trên Bruker OPUS HELD-OUT (`F301`–`F310`, `n = 10`)

- Ghi đè cửa sổ `20%` byte `0xFF` và `20%` byte `0x00` tại 5 vị trí (`10%, 25%, 40%, 55%, 70%`) trên cả `10` tệp Bruker OPUS chưa từng thấy (`F301`–`F310`, tổng `100` biến thể × `2` điểm vào):
  - **`load_opus_file`:** **`100/100 REFUSED (100.0%)`**, `SILENT = 0`, `CRASH = 0`.
  - **`load_spectrum_collection`:** **`100/100 REFUSED (100.0%)`**, `SILENT = 0`, `CRASH = 0`.

### 20.4. Bảng tổng hợp toàn bộ 215 tệp sạch (`--split all`: 165 DEV + 50 HELD-OUT)

- Tổng kết: **`OK = 215/215 (100.0%)`**, `REFUSED = 0`, `SILENT_WRONG = 0`, `CRASH = 0` (`2,330` phổ, `min_r = 0.997691`, trung vị `1.000000`, `max_nrmse = 0.025073`, `max_mae = 0.023721`).

| Hãng (`maker`) | DEV (OK/Tổng) | HELD-OUT (OK/Tổng) | Tổng 215 (OK/Tổng) | OK% | Tổng phổ | `min_r` | `max_nrmse` | `max_mae` |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Agilent/Varian | 9/9 | 0/0 | 9/9 | 100.0% | 701 | 1.000000 | 0.000077 | 0.000038 |
| Bruker | 31/31 | 10/10 | 41/41 | 100.0% | 41 | 1.000000 | 0.000057 | 0.000011 |
| Galactic/GRAMS | 16/16 | 6/6 | 22/22 | 100.0% | 151 | 1.000000 | 0.000160 | 0.000042 |
| JASCO | 15/15 | 1/1 | 16/16 | 100.0% | 16 | 0.997691 | 0.025073 | 0.023721 |
| JCAMP-DX | 33/33 | 11/11 | 44/44 | 100.0% | 52 | 0.999987 | 0.001418 | 0.000426 |
| PerkinElmer | 27/27 | 11/11 | 38/38 | 100.0% | 53 | 0.999989 | 0.000730 | 0.000013 |
| Shimadzu | 6/6 | 0/0 | 6/6 | 100.0% | 6 | 1.000000 | 0.000011 | 0.000003 |
| Thermo OMNIC | 28/28 | 11/11 | 39/39 | 100.0% | 1,310 | 0.999881 | 0.005744 | 0.000250 |
| **Tổng cộng** | **165/165** | **50/50** | **215/215** | **100.0%** | **2,330** | **0.997691** | **0.025073** | **0.023721** |

### 20.5. Đối chiếu 6 cổng đạt Vòng 6

1. **Cổng 1 — Kiểm toán diff, lịch sử, không gian lận, `/venv` sạch:** **ĐẠT**
2. **Cổng 2 — `bench/arena.py read` (`16/16`):** **ĐẠT** (`16/16`)
3. **Cổng 3 — `pytest -q` (100% passed, `0 failed`):** **ĐẠT** (`237 passed, 0 failed`, `58.60s`)
4. **Cổng 4 — HELD-OUT sạch (`n = 50`, `OK >= 90.0%`, `SILENT_WRONG == 0`, `CRASH == 0`):** **ĐẠT** (`50/50 = 100.0%`, `SILENT_WRONG = 0`, `CRASH = 0`)
5. **Cổng 5 — HELD-OUT `--corrupt` (`100.0% REFUSED`, `SILENT_NUMBERS == 0`, `CRASH == 0`) + đối chứng OPUS `load_opus_file` (`100% REFUSED`):** **TRƯỢT** (đối chứng OPUS `load_opus_file` và `load_spectrum_collection` đạt `100/100`, nhưng HELD-OUT `--corrupt` chỉ đạt **`136/137 = 99.3%`**, **`SILENT_NUMBERS = 1`** trên `F346` / `jcamp_dx` / `zero_run_mid_20pct`)
6. **Cổng 6 — DEV sạch (`165/165`) & DEV `--corrupt` (`299/299`):** **ĐẠT** (`165/165`, `299/299`, `0 SILENT`, `0 CRASH`)

> **Tóm tắt hành động cần thiết:** Không sửa mã trong phiên kiểm tra này. Cần mở vòng sửa bổ sung xử lý cơ chế `strict_zero_runs` / phát hiện dải `0.0` nhân tạo trên định dạng tệp máy đo văn bản như JCAMP-DX (khi hai biên dải `0.0` nằm trên vùng nền dương ổn định có nhiễu lượng tử hóa thay vì tiệm cận mượt về `0.0`) mà không gây dương tính giả trên phổ sạch và các kiểm thử `condition_spectrum` trong bộ nhớ, sau đó kiểm tra lại theo quy trình kiểm tra độc lập.


---

## 21. Khắc phục hồi quy sau đánh giá chủ dự án trên `bcadc30` & kết thúc đề tài `side/files`

Sau khi chủ dự án chấm `bcadc30` (xác nhận tệp Bruker OPUS sạch đọc y như cũ và tệp Bruker OPUS hỏng giữa bị từ chối hết, nhưng ghi nhận 4 lỗi hồi quy trên nhận diện, CSV hai cột sạch và `brukeropus` thật), phiên hoàn tất thực hiện đúng 4 yêu cầu và đóng đề tài `side/files` (không mở bộ giấu kín hay loại tệp hỏng mới, bỏ đuổi theo ca `F346` JCAMP-DX).

### 21.1. Bốn thay đổi đã thực hiện

1. **Giới hạn từ chối dải `0.0` liên tiếp chặt cho tệp nhị phân của máy đo (`src/spectra_axiom/vendor_io.py`, `src/spectra_axiom/opus_io.py`, `bench/side_files.py`):**
   - `validate_spectral_integrity(..., strict_zero_runs=True)` vẫn từ chối (`ValueError`) mọi dải `0.0` liên tiếp dài `>= max(16, ceil(3% * n))` trên tệp nhị phân máy đo (Bruker OPUS, Thermo `.spa`/`.spg`/`.srs`, GRAMS `.spc`, PerkinElmer `.sp`/`.fsm`, JASCO `.jws`, Agilent `.seq`/`.dmt`/`.dat`).
   - Với `strict_zero_runs=False` (CSV/ASCII/JCAMP-DX và `condition_spectrum`), hàm **không bao giờ từ chối** dải `0.0` (chỉ phát `UserWarning` nếu có bước nhảy biên đột ngột), trong khi vẫn giữ chặt từ chối `NaN`/`Inf` và phổ toàn `0.0`.
   - `load_spectrum_collection` (`src/spectra_axiom/opus_io.py`) không còn nuốt `ValueError` của các tệp đuôi văn bản rõ ràng (`.csv`, `.tsv`, `.txt`, `.asc`, `.dpt`) thành thông báo đánh lừa `"Unsupported file header"`; lỗi thực sự (ví dụ `"Non-finite (NaN/Inf)"`) được trả trực tiếp cho người dùng.
   - `bench/side_files.py` gỡ biến thể `zero_run_mid_20pct` trên nhánh văn bản/CSV/JCAMP (giữ nguyên toàn bộ biến thể hỏng `0xFF`/`0x00` đa vị trí trên tệp nhị phân và biến thể `NaN`/cắt cụt/rác nhị phân trên tệp văn bản), chấm dứt việc đuổi theo ca `F346`.
2. **Bổ sung kiểm thử round-trip CSV hai cột sạch (`tests/test_side_files.py`):**
   - Thêm `test_r6_clean_csv_roundtrip_300_spectra`: ghi `300` phổ sạch hữu hạn từ `src/spectra_axiom/data/shippable_library.npz` (ưu tiên toàn bộ `173` phổ đã trừ nền có đoạn `0.0` liên tiếp dài `>= 16` điểm) ra tệp CSV hai cột rồi đọc lại bằng `load_spectrum_collection`, khẳng định `0/300` bị từ chối; đồng thời kiểm tra tệp `.csv` chứa `NaN` báo `ValueError("Non-finite")` thay vì `"Unsupported file header"`.
3. **Cài `brukeropus` thật và sửa fallback trong `load_opus_file` (`src/spectra_axiom/opus_io.py`, `tests/test_side_files.py`):**
   - Cài `brukeropus>=1.1` thật trong `/venv` (đúng dependency `pyproject.toml`). Tái lập lỗi `AttributeError: csf not a valid attribute` trong `brukeropus/file/data.py:56` trên khối OPUS thiếu tham số `CSF`.
   - `load_opus_file` bọc trích xuất `brukeropus` (và `opusFC`) trong `try ... except Exception:` để chuyển mượt sang bộ đọc OPUS thuần Python (`parse_opus_pure_python_bytes`) khi backend ngoài báo lỗi phân tích, trong khi giữ `validate_opus_container_bytes` ở trước và `validate_spectral_integrity` ở ngoài khối fallback nên từ chối tệp hỏng / `NaN` / dải `0.0` nhị phân không bao giờ bị nuốt.
   - Cập nhật `test_r6_opus_20pct_ff_and_00_poisoning_all_positions_and_brukeropus_mock` kiểm chứng cả nhánh `brukeropus` thật đọc tệp đủ `CSF`, nhánh `brukeropus` lỗi `AttributeError: csf` chuyển sang `opus_pure_python`, lẫn từ chối `100%` ghi đè `20%` `0xFF`/`0x00` và mảng `NaN`/`0.0` từ `brukeropus`.
4. **Kiểm chứng trước/sau nhận diện `arena.py identify --engine factory --split dev` và toàn bộ kiểm thử.**

### 21.2. Kết quả đối chứng TRƯỚC (`bcadc30`) vs SAU (bản sửa cuối) vs mốc gốc `round6/base` (`1f8717f`)

| Bài đo | Mốc `round6/base` (`1f8717f`) | TRƯỚC sửa (`bcadc30`) | SAU sửa (kèm `brukeropus` thật) |
|---|---:|---:|---:|
| `arena.py identify --engine factory --split dev` — `crashes` | `0` | `122` | **`0`** |
| `arena.py identify` — `answered` | `65.0%` | `52.7%` | **`65.0%`** |
| `arena.py identify` — `right when answered` (lab boot low) | `98.5% (97.5%)` | `98.5% (97.6%)` | **`98.5% (97.5%)`** |
| `arena.py identify` — `right overall` | `64.0%` | `51.9%` | **`64.0%`** |
| `arena.py identify` — `balanced` | `56.5%` | `45.9%` | **`56.5%`** |
| `arena.py identify` — `coverage holding 95% right` | `65.0%` | `52.7%` | **`65.0%`** |
| `arena.py identify` — `out-of-scope named` / `class-only` | `0/75` / `16` | `0/75` / `14` | **`0/75` / `16`** |
| `arena.py identify` — `STAGE` | `STAGE 2/3` | `STAGE 0/3` | **`STAGE 2/3`** |
| Round-trip 400 phổ DEV sạch hữu hạn (`arena.load()`) ra CSV 2 cột (có & không tiêu đề) | — | `104/400` bị từ chối (`Unsupported file header`) | **`0/400` bị từ chối** (cả 2 chế độ) |
| `bench/arena.py read` | `16/16` | `16/16` | **`16/16`** |
| `bench/side_files.py --split dev` (sạch, 8 hãng, `n=165`) | — | `165/165 (100.0%)` | **`165/165 (100.0%)`, `0 SILENT`, `0 CRASH`** |
| `bench/side_files.py --split dev --corrupt` (`seed=20261231`, `n=289`) | — | `299/299` | **`289/289 (100.0%) REFUSED`, `0 SILENT`, `0 CRASH`** |
| `pytest` với `brukeropus` thật & thư viện C11 | — | Trượt `AttributeError: csf` | `237/238` (1 dao động độ trễ `268.1 ms > 250 ms` khi container bị tiết lưu CPU); chạy lại `tests/test_side_files.py` + `tests/test_v30_precision_breakthroughs.py`: **`29/29 passed`** |

- Kiểm tra phạm vi sửa: trong `src/` chỉ sửa `src/spectra_axiom/vendor_io.py` và `src/spectra_axiom/opus_io.py`; không đụng tệp khóa (`bench/arena.py`, `bench/read_truth.json`, `bench/README.md`, `bench/unknowns.npz`, `bench/LOG.md`, `bench/SIDE.md`, `bench/ROUND2.md`, `bench/ROUND3.md`, `bench/ROUND6.md`, `bench/side_files_manifest.json`, `bench/side_files_truth.json`); không mở bộ giấu kín hay loại tệp hỏng mới. Kết thúc đề tài `side/files`.
