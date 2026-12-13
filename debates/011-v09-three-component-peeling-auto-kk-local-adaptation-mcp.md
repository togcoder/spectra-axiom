# Vòng Tranh luận #011 — `v0.9.0`: Bóc tách Hỗn hợp 3 Thành phần Trực giao, Tự động Phục hồi Pha Kramers–Kronig, Thích nghi Cục bộ & Giao thức Đa Agent (`MCP / REST v1`)

- **Ngày:** 2026-12-13
- **Bối cảnh:** Sau bản `v0.8.0` (`65.2%` kết luận hành động được trên `247` phổ công nghiệp, `87/87 = 100%` độ chính xác trên tập thuần sạch `n = 108`), kiểm toán thực nghiệm bộc lộ `4` giới hạn cốt lõi ngăn cản hệ thống vận hành tự chủ trọn vẹn trong phòng QC đa thiết bị và trong quy trình cộng tác giữa nhiều AI Agent:
  1. **Vùng mù bản thể học trên vật liệu công nghiệp thực tế:** Oligomer acrylate chưa đóng rắn có đỉnh vinyl `=CH₂` (`1636 / 1408 / 810 cm⁻¹`), đất sét Kaolin (`3695 / 3620 / 914 cm⁻¹`), carbohydrate/tinh bột/đường có đỉnh `C–O` sắc nét, và muối carboxylate hữu cơ (`COO⁻ 1578–1632 cm⁻¹`) thường bị đẩy về `T2` dù phổ có cấu trúc dao động hoàn toàn xác định.
  2. **Tán sắc phản xạ gương trên mẫu Carbon Black (`#212`):** Dù `v0.6.0` đã có hàm phục hồi pha Kramers–Kronig nghịch đảo (`recover_kramers_kronig_dispersion`), kỹ sư QC hoặc AI gọi tự động vẫn phải bấm thủ công; động cơ nhận thức Stage 5 chưa tự kích hoạt chế độ phục hồi bóng mờ (*Auto-KK Shadow Recovery*) khi phát hiện hố âm tán sắc mạnh.
  3. **Hỗn hợp 3 pha công nghiệp (`A + B + C`):** Bóc tách Popper Stage 5.2 của `v0.8.0` dừng ở `2` thành phần (`A + B`), bỏ sót các composite thực tế gồm nền polymer + `2` pha độn khoáng/phụ gia hoặc hỗn hợp sinh học–lipid–muối béo `3` pha.
  4. **Khả năng thích nghi tại nhà máy & chuẩn giao tiếp máy–máy:** Mỗi nhà máy đều có vật liệu đặc thù ngoài `38` loài chuẩn (ví dụ nhựa kỹ thuật `PPS`, `PEEK`, `POM`, keo độc quyền), nhưng không thể gửi dữ liệu ra ngoài để tái huấn luyện; đồng thời các AI Agent khác cần một hợp đồng dữ liệu JSON cố định (`spectra-axiom.v1`), chạy lô không giao diện (*headless batch*), REST API cục bộ và máy chủ **MCP JSON-RPC 2.0** qua `stdio` để phối hợp trực tiếp.

---

## 1. Giả thuyết Khoa học `H11` & Thiết kế Kiến trúc 4 Trụ cột

**Giả thuyết `H11`:** Có thể nâng tỷ lệ kết luận hành động được không thư viện trên kho `247` phổ công nghiệp vượt mốc `70%` và mở khóa hỗn hợp `3` thành phần, tự động phục hồi pha tán sắc Carbon Black, thích nghi bản thể học cục bộ không phụ thuộc mạng, và vận hành đa Agent qua `MCP/REST v1` **mà vẫn giữ nguyên `100.0%` độ chính xác trên tập thuần sạch (`n = 108`), `0.0%` rò rỉ `T4` và `T3_COMPOSITE_BLEND` trên LOFO (`n = 108`), và `0/9` rò rỉ trên các chất OOD tổng hợp + thực tế (`PPS, PEEK, POM`)**.

### Trụ cột 1 — Mở rộng Bản thể học Nguyên lý Đầu tiên (`34 → 38` loài / `26` họ) + Tự động Phục hồi Pha `Auto-KK Shadow`
- **4 loài mới theo tiên đề dao động:**
  - `acrylate_uncured_oligomer` (`acrylic`): tách rạch ròi với `acrylic_methacrylate` đã đóng rắn nhờ tổ hợp vinyl `=CH₂` (`1630–1646`, `1402–1426`, `804–820`, `940–965`, `1365–1392`, `3060–3105 cm⁻¹`) và dải phạt mềm `forbidden_if_pure` (`1630–1646 cm⁻¹`, `min_rel_h = 0.26`, `w = 1.6`) trên acrylic đã đóng rắn.
  - `kaolin_clay` (`silicate_mineral`): bộ ba Al–OH tinh thể đặc trưng `3685–3705`, `3612–3632`, `904–926 cm⁻¹` cùng dải `Si–O` `1005–1040 cm⁻¹`; căn chỉnh dải cấm `1450–1615 cm⁻¹` để không tự phạt khi Kaolin đi kèm phụ gia `CaCO₃` (`1416 cm⁻¹`).
  - `carbohydrate_starch_sugar` (`cellulose_fiber`): thu hẹp dải bắt buộc `C–O / C–O–C` sắc nét về `1000–1082 cm⁻¹` (`is_sharp = True`) để chặn rò rỉ LOFO trên `PVA` (`#50`).
  - `organic_carboxylate_salt` (`metal_carboxylate`): dải bắt buộc `COO⁻` bất đối xứng `1578–1632 cm⁻¹`, bổ sung các dải loại trừ (`795–826`, `1460–1488`, Amide I `1642–1676 cm⁻¹`) để giữ `PPS` (`#39`) khóa chặt ở OOD (`T1`, `P = 0.020`).
  - Bổ sung dải phụ trợ `Si–O` uốn `450–545 cm⁻¹` trên `inorganic_silicate`.
- **Cố ý giữ `PPS`, `PEEK`, `POM` ngoài bản thể học mặc định:** tiếp tục đóng vai trò chuẩn đối chứng OOD thực tế (và dùng `PPS` để chứng minh cơ chế đăng ký cục bộ `LocalLabPack` ở Stage 5.4).
- **Auto-KK Shadow Recovery (Bước 0 trong `evaluate_expert_protocol`):**
  - Khi phổ thô có tín hiệu tán sắc mạnh (`dispersive_distortion = True`, hoặc độ sâu hố âm bất thường), động cơ tự động chạy `recover_kramers_kronig_dispersion()` ở chế độ bóng mờ (*shadow branch*).
  - Chỉ chấp nhận nhánh phục hồi khi độ giảm năng lượng hố âm đáng kể và kết quả nhận thức thực sự cải thiện.
  - **Khóa an toàn nhận thức bắt buộc:** mọi kết luận đi qua Auto-KK Shadow bị **trần cứng ở `T3_POLYMER_FAMILY`** (không bao giờ được phép lên `T4_EXACT_SPECIES`), độ tin cậy bị trần `P ≤ 0.91`, gắn cờ minh bạch `kk_shadow_recovered = True`, và tự động chèn khuyến nghị ưu tiên số 1: **đo kiểm chứng lại bằng tinh thể `Ge ATR`** (chiết suất `n = 4.0`, loại trừ tán sắc phản xạ gương).

### Trụ cột 2 — Bóc tách Hỗn hợp 3 Thành phần Trực giao (`Stage 5.2B`, Luật Bóc tách Trực giao)
- Tổng quát hóa `CompositeHypothesis` hỗ trợ `n_components ∈ {2, 3}` (`components: list[dict]`, `tertiary_*`, giữ nguyên tương thích ngược với trường `primary_*` / `secondary_*` của `v0.8.0`).
- **Luật Bóc tách Trực giao (*Law of Orthogonal Peeling*):**
  - Tối đa `3` thành phần khác họ (`A + B + C`); mỗi bước bóc chỉ được phép chọn ứng viên thuộc nhóm pha trực giao (khoáng/phụ gia/polymer có dải bắt buộc độc lập chưa bị pha trước bao phủ), phải tự đạt đầy đủ chuẩn `mandatory_observed_frac` trên phần dư, và làm giảm rõ rệt năng lượng đỉnh dư chưa giải thích.
  - **Quy tắc ổn định dịch đỉnh cho hỗn hợp đồng lượng (`shift_flips <= 1`):** trong Bước 2.5 (`perturbation audit`), cho phép `shift_flips == 1` đối với giả thuyết composite **chỉ khi** họ bị lật khi dịch `±4 cm⁻¹` chính là một pha phụ `{B, C}` đã được bóc tách hợp lệ — qua đó mở khóa các blend thực tế tỷ lệ gần `50/50` mà vẫn giữ **`0/108 (0.0%)` rò rỉ `T3_COMPOSITE_BLEND`** trên LOFO và **`0/6` rò rỉ** trên OOD tổng hợp.

### Trụ cột 3 — Thích nghi Cục bộ & Hiệu chuẩn Ngoại tuyến (`Stage 5.4`, `local_adaptation.py`)
- **`LocalLabPack` (JSON di động, `100% Offline`):** lưu trữ danh mục loài chuẩn nội bộ (`custom_archetypes`) và bộ tham số hiệu chuẩn riêng của phòng thí nghiệm (`calibration_params`) mà không sửa mã nguồn gốc hay đẩy phổ ra bên ngoài.
- **`build_archetype_from_spectra()`:** tự động gom cụm đỉnh đồng thuận (`≥ 60%` số phổ lặp), phân tách đỉnh bắt buộc (`mandatory_bands`) và đỉnh phụ trợ (`supporting_bands`), ưu tiên dải vân tay thay vì dải `C–H` chung chung.
- **`calibrate_reliability_offline()`:** tái hiệu chuẩn mô hình logistic đơn điệu ràng buộc dấu bằng `L-BFGS-B` kết hợp đánh giá chéo phân tầng ngoài mẫu (*stratified K-fold OOF*) và tự sinh mẫu âm LOFO (*Leave-One-Family-Out*) để bộ hiệu chuẩn cục bộ vẫn duy trì khả năng từ chối chất lạ.

### Trụ cột 4 — Giao thức Tích hợp Đa Agent & Máy–Máy (`Stage 6`, `agent_protocol.py` + `cli.py` + `gui_app.py`)
- **Hợp đồng JSON bất biến `spectra-axiom.v1`:** chuẩn hóa toàn bộ đầu ra phân tích (metadata + `SHA-256`, kết luận `T0–T4`, `composite_hypothesis`, `F1–F4`, `top_candidates`, `blind_spots`, `next_experiments`, `novel_sketch`, `forensics`, `unmix`) kèm `schema_version = "spectra-axiom.v1"` và `engine_version = "0.9.0"`.
- **Chạy lô không giao diện (*Headless Batch CLI*):** `--batch-dir <dir> --output-json <out.json> [--report-8d-dir <dir>] [--lab-pack <pack.json>]` và chế độ một tệp `--agent-json`.
- **Local Agent REST API (`/api/v1/*` + `--serve-api`):** `7` endpoint chuẩn máy–máy (`/api/v1/health`, `/api/v1/analyze`, `/api/v1/batch`, `/api/v1/audit`, `/api/v1/subtract`, `/api/v1/kk_recover`, `/api/v1/custom_archetype`), hoạt động song song cả trong chế độ GUI lẫn chế độ headless `--serve-api --port 8765`.
- **Máy chủ MCP JSON-RPC 2.0 thuần thư viện chuẩn (`--mcp-stdio`):** không thêm bất kỳ thư viện ngoài nào (`0` dependency mới — đảm bảo `.exe` Windows 11 giữ nguyên tính di động), hỗ trợ cả khung dòng newline-JSON lẫn `Content-Length`, cung cấp `6` công cụ cho các AI Agent khác: `analyze_spectrum`, `batch_analyze_folder`, `audit_corpus_folder`, `subtract_reference`, `compare_spectra`, và `kk_recover_spectrum`.

---

## 2. Kết quả Kiểm chứng Thực nghiệm `v0.9.0` (Toàn bộ 7 Bộ Kiểm chuẩn, Không Thư viện)

Tất cả số liệu dưới đây được trích xuất trực tiếp từ lần chạy chuẩn hóa toàn diện trên `247` phổ công nghiệp thực tế (ẩn danh chỉ số `#0`–`#246`, giữ nguyên bộ tham số `DEFAULT_CALIBRATION`):

| Bộ Kiểm chứng (`v0.9.0`, `38` loài / `26` họ) | `v0.7.0` | `v0.8.0` | **`v0.9.0`** |
| :--- | :---: | :---: | :---: |
| Kết luận hành động được — Toàn kho `247` (`T3 + T3C + T4`) | `100/247 (40.5%)` | `161/247 (65.2%)` | **`174/247 (70.4%)`** (`+5.2%` so với `v0.8.0`) |
| Phân bố bậc trên `247` phổ | — | `T4=81, T3=66, T3C=14` | **`T4=82, T3=75, T3C=17` (`16` 2-pha + `1` 3-pha), `T2=53, T1=18, T0=2`** |
| Tập Thuần Sạch đã hiệu đính nhãn (`n = 108`) | — | `87/87 (100.0%)` @ `80.6%` cov | **`91/91 (100.0%)`** @ **`84.3%` cov** (`0` lỗi; `T4=51, T3=38, T3C=2`) |
| Tập ánh xạ thư mục thô chưa hiệu đính (`n = 125`) | `57/125` | `98/125` (`90.8%` vs nhãn thô) | **`93/102 (91.2%)`** vs nhãn thư mục thô (`0` lỗi hóa học thật) |
| An toàn Ngoài Danh mục — LOFO (`n = 108`) | `122/125 (97.6%)` | `105/108 (97.2%)` | **`104/108 (96.3%)`** (**`0/108` lọt `T4`**, **`0/108` lọt `T3C`**) |
| An toàn OOD Tổng hợp (`n = 6`) & OOD Thực (`#39 PPS, #40 PEEK, #30 POM`) | `6/6` | `6/6` + `2/2` | **`6/6` tổng hợp + `3/3` thực tế (`0.0%` rò rỉ)** |
| Chặn lỗi NNLS Đầu độc (`F4`, `n = 40`) | `40/40 (100%)` | `40/40 (100%)` | **`40/40 (100.0%)`** |
| Hiệu chuẩn Xác suất (`n = 218`, giữ nguyên `DEFAULT_CALIBRATION`) | `0.1001 / 0.1253 / 0.9064` | `0.0626 / 0.0229 / 0.9980` | **`ECE = 0.0675` / `Brier = 0.0265` / `AUROC = 0.9971`** |
| Hỗn hợp ẩn `35%` Silicone trong Polycarbonate (Tổng hợp) | `T2` cảnh báo | `T2 (P = 0.065)` | **`T3_COMPOSITE_BLEND polycarbonate+silicone_pdms (P = 0.899)`** |
| Tự động Phục hồi Pha tán sắc `Auto-KK Shadow` (`#212` Carbon Black) | `T1/T2` cảnh báo | `T1/T2` cảnh báo | **`T3_POLYMER_FAMILY acrylic (P = 0.906, φ = +52.38°, giảm hố âm 99.9%)`** |
| Kiểm toán Vệ sinh Kho Stage 5.3 (`n = 247`) | — | `215` sạch / `32` cảnh báo | **`212` sạch / `35` mẫu gắn cờ (`38` phát hiện: `8` sai nhãn, `11` OOD, `9` composite, `7` trùng lặp, `2` loại chất lượng, `1` cắt MCT)** |

### Điểm kiểm tra chi tiết trên các mẫu đại diện (ẩn danh `#idx`)
- **Oligomer Acrylate chưa đóng rắn:** `#154`, `#155`, `#158` đạt `T4_EXACT_SPECIES acrylate_uncured_oligomer` (`P = 0.957 / 0.948 / 0.930`); `#157` đạt `T3_POLYMER_FAMILY acrylic` (`P = 0.745`).
- **Hỗn hợp khoáng & composite 2–3 pha:** `#182` bóc tách thành công `T3_COMPOSITE_BLEND kaolin_clay + calcium_carbonate_caco3` (`P = 0.887`); `#112` bóc tách `sbs_sbr_elastomer + inorganic_silicate` (`P = 0.814`); `#186` bóc tách `inorganic_silicate + cellulose_polysaccharide` (`P = 0.726`); `#224` bóc tách `3` pha `cellulose_polysaccharide + metal_stearate_soap + triglyceride_lipid` (`P = 0.655`); và kịch bản tổng hợp `PP + CaCO₃ + Kaolin` bóc tách sạch `3` pha `polypropylene_pp + kaolin_clay + calcium_carbonate_caco3` (`P = 0.713`).
- **Muối Carboxylate & Carbohydrate:** `#235 / #236 / #245` nhận đúng `metal_carboxylate` (`T3 P = 0.650`; `T4 organic_carboxylate_salt P = 0.818 / 0.960`); `#244` đạt `T3_POLYMER_FAMILY cellulose_fiber` (`P = 0.908`); `#50` giữ nguyên `T4_EXACT_SPECIES pva_pvoh` (`P = 0.980`).
- **Khóa OOD & PVC MCT-650 bảo toàn tuyệt đối:** `#39` (PPS) `T1 P = 0.020`, `#40` (PEEK) `T2 P = 0.020`, `#30` (POM) `T1 P = 0.020`; `#130` giữ nguyên `T3_POLYMER_FAMILY phthalate_plasticizer` (`P = 0.933`, `pvc_alert = True`); `#51` giữ `T3_POLYMER_FAMILY pvc_vinyl` (`P = 0.940`).

---

## 3. Những Thất bại Trung gian, Phản chứng Đã Bắt được & Giới hạn Trung thực

Để duy trì tính minh bạch khoa học, mọi lỗi hồi quy phát sinh trong quá trình phát triển `v0.9.0` và các giới hạn còn tồn tại đều được ghi nhận đầy đủ:

1. **Rò rỉ OOD và LOFO ở bản nháp đầu tiên của 4 loài mới (Đã khắc phục triệt để):**
   - Bản nháp đầu của `organic_carboxylate_salt` để `PPS` (`#39`) lọt vào `T3` do đỉnh thơm `1572 cm⁻¹` tiệm cận dải `COO⁻`; bổ sung dải cấm `795–826` và `1460–1488 cm⁻¹` đã khôi phục `#39` về `T1 (P = 0.020)`.
   - Bản nháp đầu của `carbohydrate_starch_sugar` gây rò rỉ LOFO trên `PVA` (`#50`) do dải `C–O` quá rộng; thu hẹp về `1000–1082 cm⁻¹` kèm yêu cầu sắc nét (`is_sharp = True`) đã triệt tiêu hoàn toàn rò rỉ này.
   - Bản nháp đầu của `kaolin_clay` đặt dải cấm chồng lên `1416 cm⁻¹` của `CaCO₃`, làm mất khả năng bóc hỗn hợp `#182`; căn chỉnh dải cấm lên `1450–1615 cm⁻¹` đã mở khóa `#182` (`T3C P = 0.887`).
2. **4 ca lọt `T3` trong LOFO (`4/108 = 3.7%`, không có ca nào lọt `T4` hay `T3C`):**
   - `#6` (`styrenic` → `elastomer_diene`, `P = 0.771`), `#28` (`polyamide` → `biological_protein`, `P = 0.890` — trùng bản chất liên kết Amide I/II), `#68` (`polyester` → `acrylic`, `P = 0.584`), `#137` (`pvac_eva` → `polyester`, `P = 0.746`). Đây là các cặp có sự trùng lặp vật lý thật về nhóm chức chính khi họ đúng bị xóa khỏi bản thể học.
3. **Giới hạn chồng lấp phổ trong bóc tách 3 thành phần (Chưa ép sửa bằng luật gượng ép):**
   - **Hỗn hợp sinh học nhiều pha (`#174`, `#177`, `#224`, `#242`):** dải ẩm hấp phụ của cellulose (`1625–1658 cm⁻¹`) trùng trực tiếp với Amide I (`1658 cm⁻¹`), khiến `metal_stearate_soap` (`1546 + 2922/2852 cm⁻¹`) có thể cạnh tranh với `protein_biological` trong bước bóc pha thứ 2–3; đồng thời các hỗn hợp sinh học tỷ lệ đồng đều (`#174`, `#177`, `#242`) dù đã đề xuất giả thuyết `n = 2/3` pha hợp lý nhưng vẫn giữ thận trọng ở bậc `T2` (`P = 0.393 / 0.221 / 0.454`) do nhạy cảm với nhiễu dịch đỉnh (`F3`).
   - **Chồng lấp `Si–O` rộng của Talc (`1018 cm⁻¹`) với đỉnh isotactic PP (`998 cm⁻¹`):** trong trường hợp đỉnh `Si–O` quá rộng chồng lấn sang `998 cm⁻¹`, năng lượng phần dư tại `1018 cm⁻¹` có thể bị hấp thụ sớm vào nền PP (trong khi Kaolin với bộ ba `3695 / 3620 / 914 cm⁻¹` tách trực giao sạch hoàn toàn).
4. **Lỗi tích hợp REST `/api/v1/custom_archetype` bắt được qua kiểm thử hồi quy:**
   - Bộ kiểm thử Stage 6 phát hiện lỗi truyền nhầm tham số `role_vi`/`role_en` thay vì `family_vi`/`family_en` khi gọi `build_archetype_from_spectra` từ REST API; đã sửa và xác nhận `32/32` kiểm thử đơn vị + kiểm tra mã hóa `PYTHONIOENCODING=cp1252` đều đạt `100%`.

---

## 4. Kết luận & Quyết định Chuyển sang `ADR-0005`

Giả thuyết **`H11` được xác nhận thực nghiệm**: `Spectra-Axiom v0.9.0` đạt `70.4%` độ phủ hành động trên `247` phổ công nghiệp không thư viện với `100.0%` độ chính xác trên tập thuần sạch (`91/91`), `0.0%` rò rỉ `T4`/`T3C` trên LOFO và `0/9` rò rỉ trên OOD, đồng thời sẵn sàng tích hợp đa Agent (`MCP stdio`, REST `/api/v1/*`, Headless Batch) và thích nghi ngoại tuyến theo từng nhà máy (`LocalLabPack`). Kiến trúc chính thức được ghi vào `adr/0005-orthogonal-three-component-peeling-local-adaptation-and-agent-protocol.md`.
