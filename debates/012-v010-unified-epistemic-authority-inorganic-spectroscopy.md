# Vòng Tranh luận #012 — `v0.10.0`: Thống nhất Thẩm quyền Nhận thức (`Zero Split-Brain`) & Động cơ Quang phổ Dao động Vô cơ Nguyên lý Đầu tiên (`50` Loài / `31` Họ)

- **Ngày:** 2026-12-13
- **Phiên bản mục tiêu:** `Spectra-Axiom v0.10.0` (tiếp nối `v0.9.0`, commit `38461c61`)
- **Động lực trực tiếp từ thực địa QC:** Báo cáo phản hồi của người vận hành trên bản `v0.9.0`:
  > *"Đã thử trên mẫu thực tế: tương đối đúng với các chất nhựa, nhưng với các chất vô cơ thì chưa chuẩn; ví dụ một mẫu đo được ~98% Cellulose nhưng phần kết luận Cấp 2 vẫn ghi là nhựa."*

---

## 1. Chẩn đoán Nguyên nhân Gốc (Hai Lỗ hổng Kiến trúc trên `v0.9.0`)

Phân tích sâu mã nguồn `v0.9.0` cho thấy hai khuyết tật mang tính hệ thống chứ không phải lỗi tinh chỉnh đơn lẻ:

### 1.1. Lỗi "Nhị nguyên Thẩm quyền" (*Split-Brain Authority*) giữa Stage 3 NNLS và Stage 5 Epistemic Engine
1. Trong `unmix.py`, Stage 3 NNLS chạy giải trộn trên tập cơ sở vật lý mặc định (`10` slot, phần lớn là nhựa polymer) và ghi chuỗi nhãn vào `decision.level2_families` trước khi Stage 5 (`evaluate_expert_protocol`) thực thi.
2. Khi mẫu là **Cellulose** (`98%` trên Stage 5), **chất vô cơ** (`Al₂O₃`, `BaSO₄`, `CaSO₄`, `Ca₃(PO₄)₂`, `Mg(OH)₂`, `NaHCO₃`, `TiO₂`, `Fe₂O₃`...), hoặc **chất lạ ngoài danh mục (OOD)** bị Stage 5 chủ động từ chối (`T0/T1/T2`), `unmix.py` **không hề đối soát ngược** kết luận của Stage 5 về `decision.level2_families` và `decision.components`.
3. Hậu quả: UI (`gui_app.py`), CLI (`cli.py`) và báo cáo 8D (`report_8d.py`) hiển thị song song hai tiếng nói mâu thuẫn — Stage 5 khẳng định *"Sợi Cellulose (98%)"* hoặc *"Bác bỏ / Chưa đủ bằng chứng"*, trong khi ô Cấp 2 lại in ra một họ nhựa giả do NNLS ép khớp phần dư.
4. Thêm vào đó, chuỗi nhãn tiếng Việt của tầng `T3_POLYMER_FAMILY` trước đây mặc định ghép cụm `"Họ Nhựa / Vật liệu"` kể cả khi `family_id` thuộc Cellulose, khoáng vô cơ hay protein sinh học.

### 1.2. Độ phủ Quang phổ Vô cơ Mỏng & Giới hạn Vùng xa trên Đầu dò MCT `650 cm⁻¹`
1. Bản thể học `v0.9.0` có `38` loài (`26` họ), trong đó `32` loài là hữu cơ/polymer và chỉ vỏn vẹn `6` loài vô cơ (`calcium_carbonate_caco3`, `inorganic_silicate`, `kaolin_clay`, `metal_hydroxide_ath`, `alumina_oxide`, `carbon_black_graphite`).
2. Các họ khoáng–muối–oxit công nghiệp phổ biến trong QC linh kiện, bột độn, chất chống cháy và cặn ăn mòn — gồm **Sunfat** (`BaSO₄` Barite, `CaSO₄·2H₂O` Gypsum), **Phốt phát** (`Ca₁₀(PO₄)₆(OH)₂` Apatite / `Ca₃(PO₄)₂`), **Silicat tinh thể & phân lớp** (`Talc Mg₃Si₄O₁₀(OH)₂`, `Thạch anh α-SiO₂`), **Cacbonat biến thể** (`Dolomite CaMg(CO₃)₂`, `Hydromagnesite / Aragonite`), **Hydroxit Brucite** (`Mg(OH)₂` MDH), **Bicarbonat** (`NaHCO₃`), **Nitrat vô cơ** (`NO₃⁻`), **Oxit kim loại vùng xa** (`TiO₂` Rutile/Anatase, `Fe₂O₃/Fe₃O₄` Ferrite) — đều chưa có nguyên lý nhận dạng độc lập ở Cấp 1 (`rules_l1.py`), Cấp 2.5 (`axioms.py`) và Cấp 5 (`spectroscopic_ontology.py`).
3. Đồng thời, trong bài toán hỗn hợp đa thành phần (`Polymer + Bột độn vô cơ`), kiểm định `F1_MODUS_TOLLENS` và `F4_CROSS_ENGINE_CONSISTENCY` của `v0.9.0` có hai điểm mù:
   - `F1` dùng `all(se.eliminated)` cho từng thành phần NNLS, nên một thành phần bột độn vô cơ có đủ 100% đỉnh bắt buộc vẫn bị bác bỏ oan khi `forbidden_if_pure` (`C–H 2840–2970 cm⁻¹`) bật lên vì nhựa nền đi cùng.
   - `F4` chỉ so khớp `top` của Stage 5 với `nnls_slots[0]` (slot nặng nhất duy nhất) thay vì mọi thành phần NNLS đang hoạt động (`weight_fraction >= 0.22`), gây báo xung đột giả trên hỗn hợp đồng lượng như `PP + Silicate`.

---

## 2. Phương pháp Giải quyết Nguyên lý Đầu tiên (`v0.10.0`)

### 2.1. Thống nhất Thẩm quyền Nhận thức (`Unified Stage-5 Authority`)
- **Đối soát ngược bắt buộc trong `unmix.py`:** Sau khi `evaluate_expert_protocol()` hoàn tất:
  - Nếu `ep.self_error_detected` là `True`: xóa sạch `decision.components`, `decision.level2_families`, `decision.level3_material*` và hạ `decision_level = "OPEN_SET_ALERT"`.
  - Nếu `decision_level` là `OPEN_SET_ALERT` hoặc `LEVEL_1_GROUPS_ONLY`:
    - Chỉ giữ lại các thành phần NNLS có `slot_id` đồng thuận với họ/hỗn hợp mà Stage 5 cam kết; mọi thành phần nhựa mâu thuẫn trên mẫu Cellulose/vô cơ/OOD bị loại bỏ triệt để.
    - Ghi đồng bộ `decision.level2_families` theo đúng kết luận Stage 5 (`T4`, `T3`, hoặc danh sách thành phần `T3_COMPOSITE_BLEND`); nếu Stage 5 từ chối (`T0/T1/T2`), `decision.level2_families` bắt buộc rỗng `[]`.
- **Nhãn nhận thức trung tính vật liệu:** Giữ nguyên mã máy `verdict_tier == "T3_POLYMER_FAMILY"` và `SCHEMA_VERSION == "spectra-axiom.v1"` để bảo toàn tương thích ngược tuyệt đối với mọi client/agent; đồng thời sửa toàn bộ hiển thị tiếng Việt (`epistemic_engine.py`, `gui_app.py`, `cli.py`, `report_8d.py`) theo ngữ cảnh họ thực tế — tuyệt đối không bao giờ gắn chữ `"Nhựa"` cho Cellulose, khoáng vô cơ hay protein sinh học.
- **Sửa lỗ hổng `F1` & `F4` cho hỗn hợp đa thành phần (`epistemic_engine.py`):**
  - Trong `F1`: với hỗn hợp NNLS có `≥ 2` thành phần hoạt động (`weight_fraction ≥ 0.22`), một thành phần chỉ bị cứu khỏi `forbidden_if_pure` khi (a) toàn bộ đỉnh bắt buộc của nó đều hiện diện (`mandatory_observed_frac ≥ 0.65`, không thiếu đỉnh trọng số `≥ 2.8`) **và** (b) **mọi** đỉnh cấm bị kích hoạt đều được giải thích vật lý bởi một thành phần NNLS hợp lệ khác đi cùng. Bẫy NNLS đầu độc đơn thành phần hoặc thiếu đỉnh bắt buộc vẫn bị chặn `100%`.
  - Trong `F4`: đối chiếu `top` của Stage 5 với tập `nnls_active_slots` (`weight_fraction ≥ 0.22`), chỉ chấp nhận đồng thuận sau khi đã kiểm tra `nnls_falsified_components` rỗng.

### 2.2. Mở rộng Quang phổ Dao động Vô cơ Nguyên lý Đầu tiên (`38 → 50` Loài, `26 → 31` Họ)
- **`rules_l1.py` (Cấp 1):** Bổ sung `3` bộ luật nhóm chức vô cơ nguyên thủy (`sulfate_inorganic`, `phosphate_inorganic` có phủ quyết `veto_talc_670`, `nitrate_inorganic`).
- **`axioms.py` (Cấp 2.5 De Novo):** Bổ sung nhánh suy luận de novo cho sunfat và phốt phát vô cơ với điều kiện `status == "PRESENT"` (không chỉ kích hoạt trên `POSSIBLE` bị cắt MCT) để mẫu silicat đo bằng MCT (`#87`, `#89`) giữ sạch nhãn `Inorganic Silicate`.
- **`spectroscopic_ontology.py` (Stage 5 — `50` loài / `31` họ):** Thêm `12` loài vô cơ mới có đầy đủ đỉnh bắt buộc, đỉnh phụ trợ và đỉnh cấm (`forbidden_if_pure`):
  1. `barium_sulfate_barite` (`inorganic_sulfate`: `ν₃` bộ ba `1184/1116/1076`, `ν₁ 982`, `ν₄ 636/608 cm⁻¹`)
  2. `calcium_sulfate_gypsum` (`inorganic_sulfate`: `H₂O 3545/3405`, `1621`, `SO₄²⁻ ν₃ 1116`, bắt buộc `ν₄ 669 cm⁻¹`, cấm `Al–O 712–775 cm⁻¹`)
  3. `calcium_phosphate_apatite` (`inorganic_phosphate`: `PO₄³⁻ ν₃ 1036`, `ν₄` đôi `602/564 cm⁻¹`)
  4. `talc_magnesium_silicate` (`silicate_mineral`: `Mg–OH 3676`, `Si–O 1016`, `Si–O–Mg 669 cm⁻¹`)
  5. `quartz_crystalline_silica` (`silicate_mineral`: `Si–O 1082`, bộ đôi tinh thể `798/778`, `694 cm⁻¹`)
  6. `dolomite_magnesium_carbonate` (`carbonate_caco3`: `CO₃²⁻ ν₃ 1436`, `ν₂ 881`, `ν₄ 728 cm⁻¹` dịch xanh so với Calcite `712 cm⁻¹`)
  7. `basic_magnesium_carbonate_aragonite` (`carbonate_caco3`: `ν₃` tách đôi `1480/1422`, `ν₂ 854`, `ν₄ 704 cm⁻¹`)
  8. `magnesium_hydroxide_mdh` (`alumina_hydroxide`: đỉnh kim `Mg–OH 3698`, mạng `445 cm⁻¹`)
  9. `sodium_bicarbonate` (`inorganic_bicarbonate`: `HCO₃⁻ 1658/1614/1455/1395/1302/996/836/696 cm⁻¹`)
  10. `titanium_dioxide_tio2` (`inorganic_oxide`: dải mạng `Ti–O` rộng `420–680 cm⁻¹`)
  11. `iron_oxide_ferrite` (`inorganic_oxide`: bộ đôi mạng `Fe–O 548/468 cm⁻¹`)
  12. `inorganic_nitrate` (`inorganic_nitrate`: `NO₃⁻ ν₃ 1382`, `ν₂ 836 cm⁻¹`)
- **`nomenclature.py` & `corpus_audit.py`:** Đồng bộ danh pháp công nghiệp Việt–Anh, mẫu ánh xạ thư mục cho toàn bộ `5` họ vô cơ mới và quan hệ tương thích đối xứng `("alumina_oxide", "inorganic_oxide")`.

---

## 3. Nhật ký Thử nghiệm, Lỗi Hồi quy Đã Bắt được & Cách Khắc phục (Ghi nhận Trung thực)

Quá trình kiểm chứng thực nghiệm trên kho `247` phổ thực tế và `108` bài kiểm thử LOFO đã phát hiện **5 lỗi hồi quy vật lý thực sự** trong các bản nháp đầu của `v0.10.0`; toàn bộ đều đã được khoanh vùng bằng phổ thực và xử lý triệt để bằng quy luật vật lý:

| # | Hồi quy phát hiện trong thử nghiệm nháp | Nguyên nhân Vật lý Quang phổ | Biện pháp Khắc phục Nguyên lý (`v0.10.0` cuối) |
| :-: | :--- | :--- | :--- |
| 1 | `calcium_sulfate_gypsum` cướp mẫu `#91` (Alumina ngậm nước / Boehmite thực tế trong kho) | Mẫu `#91` có `3460, 1124, 730, 1640 cm⁻¹` — **không có `669 cm⁻¹`** (`SO₄²⁻ ν₄`) nhưng có dải `Al–O` rất mạnh tại `730 cm⁻¹`. Bản nháp để `669 cm⁻¹` là đỉnh phụ trợ và cho phép `695–760 cm⁻¹`. | Nâng `656–682 cm⁻¹` (`SO₄²⁻ ν₄`) thành đỉnh **bắt buộc** của Gypsum, gỡ vùng `695–760`, và thêm `712–775 cm⁻¹` (`Al–O`) vào `forbidden_if_pure`. Khôi phục `91/91 (100.0%)` độ chính xác `curated_pure`. |
| 2 | `calcium_phosphate_apatite` gây rò rỉ LOFO trên `#87, #89` (Silicat MCT `650 cm⁻¹`) và bóc tách giả trên `#57, #115` | Khi đầu dò MCT cắt tại `650 cm⁻¹`, bộ đôi `PO₄³⁻ ν₄` (`602/564 cm⁻¹`) bị che hoàn toàn, chỉ còn 1 dải đơn `1036 cm⁻¹` trùng vùng `Si–O` của Silicat. | Thêm quy luật **Loại trừ Mơ hồ Đơn dải Oxyanion vùng cắt MCT** trong `_score_ontology_on_arrays`: khi `family_id ∈ {inorganic_phosphate, inorganic_sulfate}` có `≥ 2` đỉnh bắt buộc nhưng đầu dò che `≥ 50%` và chỉ còn `≤ 1` dải quan sát được -> tự động loại trừ thay vì đoán mù. |
| 3 | `sodium_bicarbonate` bóc tách giả vào nhựa phenolic/epoxy Bisphenol-A (`#94, #96, #100–#104`) và `BaSO₄` / `Apatite` bóc tách giả vào PTFE `#54` tại MCT `650 cm⁻¹` | Vòng thơm Bisphenol-A (`1608, 1300, 1035, 830 cm⁻¹`) trùng vị trí nhiều đỉnh `HCO₃⁻`; `CF₂` của PTFE (`1152/1210 cm⁻¹`) chồng lên `SO₄²⁻ ν₃` khi `ν₄` (`608/636 cm⁻¹`) bị cắt dưới `650 cm⁻¹`. | Gỡ muối tan nước (`inorganic_bicarbonate`, `inorganic_nitrate`) khỏi `ORTHOGONAL_MINERAL_ADDITIVE_FAMILIES` và chặn trong `_passes_mineral_catchall_guard`; bắt buộc quan sát thấy đầy đủ `ν₃ + ν₄` (`PO₄³⁻ 1036+602+564`, `BaSO₄ 1076+608/636`, `Gypsum 1116+669`) mới được bóc tách làm bột độn trên nền nhựa. |
| 4 | `metal_hydroxide_ath` cạnh tranh sát nút `kaolin_clay` (`3694 / 914 cm⁻¹`) | Vùng `3340–3710 cm⁻¹` của `ATH` (Gibbsite đỉnh tối đa `3620 cm⁻¹`) trùm lên đỉnh kim `3694 cm⁻¹` của Cao lanh. | Thêm `3684–3710 cm⁻¹` (`3694`) và `904–926 cm⁻¹` (`914 Al–OH`) vào `forbidden_if_pure` của `metal_hydroxide_ath` (không đụng `1124 cm⁻¹` của Boehmite `#91`). |
| 5 | Kiểm thử hỗn hợp `PP (+4 cm⁻¹) + Silicate` mất sạch `components` sau khi bật đối soát Stage 5 | `F1` loại `silicate_mineral` vì `forbidden_if_pure` (`C–H`) của chính nhựa nền `PP`; `F4` chỉ đối chiếu `nnls_slots[0]` (`silicate_mineral`) thay vì toàn bộ slot hoạt động (`['silicate_mineral', 'polyolefin']`). | Sửa `F1` phân biệt đỉnh cấm thuần chất được giải thích bởi thành phần đồng hiện diện hợp lệ, và sửa `F4` kiểm tra trên `nnls_active_slots` (`weight ≥ 0.22`). Khôi phục `35/35` bài kiểm thử xanh. |

---

## 4. Kết quả Kiểm chứng Toàn cục Cuối cùng (`v0.9.0` vs `v0.10.0`, So sánh Trực tiếp 7 Hạng mục)

Số liệu ghi nhận trực tiếp từ bộ chạy cuối cùng trên kho `247` phổ OPUS thực tế và tập đối chứng chuẩn hóa:

| Hạng mục Kiểm chứng | `v0.9.0` (Mốc trước) | **`v0.10.0` (Cuối cùng)** | Đánh giá |
| :--- | :---: | :---: | :--- |
| Quy mô Bản thể học Nguyên lý Đầu tiên | `38` loài / `26` họ | **`50` loài / `31` họ** (`33` hữu cơ + `17` vô cơ) | `+12` loài vô cơ, `+5` họ mới |
| **Suite 1:** `25` mẫu chuẩn Vô cơ + Cellulose (DTGS `400` & MCT `650`) | Chưa có đầy đủ | **`25/25 PASS`** (`24/25` đúng loài hạng 1; **`0/25` split-brain**) | `Talc_MCT` hạ an toàn về cùng họ `silicate_mineral` |
| **Suite 1B:** Hỗn hợp Nhựa + Khoáng mới (`PP+BaSO₄`, `PP+Talc`) | Không tách được `BaSO₄` | **`2/2 T3_COMPOSITE_BLEND`** | Xác nhận đúng cả hai pha vô cơ & hữu cơ |
| **Suite 2:** Toàn kho `247` phổ thực — Kết luận hành động (`T3+T3C+T4`) | `174/247 (70.4%)` | **`176/247 (71.3%)`** (`T4=83, T3=77, T3C=16, T2=54, T1=16, T0=1`) | Tăng `+2` ca hành động được; giữ `15` ca 2 pha + `1` ca 3 pha |
| **Suite 2B:** Xung đột Split-Brain Cấp 2 trên `247` phổ thực | Xảy ra trên mẫu Cellulose / vô cơ / OOD | **`0/247 (0.0%)`** | Triệt tiêu tuyệt đối mâu thuẫn Cấp 2 vs Cấp 5 |
| **Suite 2C:** Tập Thuần Sạch đã hiệu đính (`n = 108`) | `91/91 (100.0%)` @ `84.3%` cov | **`91/91 (100.0%)`** @ **`84.3%` cov** (`0` lỗi) | Bảo toàn `100.0%` độ chính xác khi tăng `+12` loài vô cơ |
| **Suite 2D:** Tập ánh xạ thư mục thô (`n = 125`) | `93/102 (91.2%)` | **`93/102 (91.2%)`** | Giữ nguyên, không hồi quy |
| **Suite 3:** An toàn LOFO (`n = 108`) | `104/108 (96.3%)` (`0` T4, `0` T3C, `4` T3) | **`104/108 (96.3%)`** (`0` T4, `0` T3C, `4` T3) | `0` rò rỉ vô cơ mới; giữ đúng 4 cặp hữu cơ quen thuộc (`#6, #28, #68, #137`) |
| **Suite 4:** Hiệu chuẩn Xác suất (`n = 218`, `ECE / Brier / AUROC`) | `0.0675 / 0.0265 / 0.9971` | **`0.0693 / 0.0278 / 0.9971`** | Duy trì phân tách `AUROC = 0.9971` |
| **Suite 5:** An toàn OOD Tổng hợp (`n = 6`) & Thực (`#39, #40`) | `0/6` + `0/2` rò rỉ | **`0/6` + `0/2` rò rỉ** (`level2_families == []`) | Khóa tuyệt đối cả Stage 5 lẫn Cấp 2 |
| **Suite 6:** Bẫy NNLS Đầu độc (`n = 40`) | `40/40 (100.0%)` | **`40/40 (100.0%)`** | Chặn và xóa sạch thành phần đầu độc `100%` |
| **Suite 7:** Auto-KK `#212` & Kiểm toán Kho `247` phổ | `#212` `T3 (0.906)`; `212` sạch / `35` cờ (`38` cảnh báo) | **`#212` `T3 (0.906)`**; **`217` sạch / `30` cờ (`30` cảnh báo)** | Giảm báo động giả vô cơ trên kho chuẩn |
| Kiểm thử đơn vị & tương thích mã hóa Windows (`cp1252`) | `32/32` passed | **`35/35` passed (`25.94s`) + `CP1252_SMOKE_OK`** | Sẵn sàng đóng gói Windows 11 `.exe` |

---

## 5. Giới hạn Vật lý Trung thực Cần Lưu ý cho Kỹ sư QC

1. **Giới hạn cắt đầu dò MCT `650 cm⁻¹` với chất vô cơ vùng xa:** Các oxit kim loại nặng (`TiO₂` ~`540 cm⁻¹`, `Fe₂O₃/Fe₃O₄` `548/468 cm⁻¹`), bộ đôi `PO₄³⁻ ν₄` (`602/564 cm⁻¹`) của Apatite và `SO₄²⁻ ν₄` (`636/608 cm⁻¹`) của Barite nằm **dưới ngưỡng cắt `650 cm⁻¹`** của kính hiển vi FTIR đầu dò MCT. Trong `v0.10.0`, hệ thống chủ động **từ chối hoặc hạ bậc an toàn** thay vì đoán mù từ một dải `~1030–1100 cm⁻¹` đơn lẻ; khi nghi mẫu vô cơ/cặn khoáng, kỹ sư cần chuyển sang đầu dò **Diamond ATR / DTGS quét xuống `400 cm⁻¹`** (hoặc bổ sung Raman / XRF đối với chất vô cơ đối xứng tâm không hoạt động hồng ngoại như `NaCl`, kim loại nguyên chất).
2. **Hỗn hợp ẩn `35%` Silicone trong Polycarbonate:** Trên bài kiểm thử đối kháng `PC + 35% PDMS` (`600–4000 cm⁻¹`), `v0.10.0` khóa an toàn vào `T2_CHEMICAL_SUBCLASS` (`P = 0.065`) để cảnh báo đỉnh lạ `796/1260 cm⁻¹` thay vì gán nhầm PC thuần (đáp ứng điều kiện an toàn `F2`).
3. **Chất vô cơ không hoạt động IR (IR-inactive):** Các muối halogenua ion đơn nguyên tử (`NaCl`, `KBr`, `CaF₂`) và kim loại tinh khiết không có mômen lưỡng cực dao động trong vùng Mid-IR; Stage 1.5 tiếp tục đánh dấu `ir_inactive_suspect` và hạ về `T0` theo đúng vật lý.
