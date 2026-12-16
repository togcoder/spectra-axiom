# Spectra-Axiom — Tuyên ngôn Công nghệ, Kiểm toán Thiếu sót Lõi & Đích đến Tương lai (`NORTH_STAR`)

> *"Một công cụ phân tích phổ FTIR xuất sắc trong doanh nghiệp không phải là hệ thống AI nặng nề nhất hay bài báo học thuật phức tạp nhất — mà là một bộ não quang phổ chính xác tới từng hằng số vật lý, trung thực khi chưa đủ chứng cứ, chạy tức thì không cần Internet trên một chiếc laptop QC bị khóa chặt bởi bộ phận IT, và đủ linh hoạt để kỹ sư nhà máy tự dạy thêm vật liệu mới trong 60 giây."*

Tài liệu này được viết dưới góc nhìn của **chuyên gia quang phổ dao động & phân tích lỗi vật liệu (FTIR Failure Analysis)** kết hợp **thực tế vận hành doanh nghiệp sản xuất (IQC / IPQC / 8D / Kiểm soát nhà cung cấp)**. Mục tiêu của tài liệu là:
1. Chỉ thẳng những **thiếu sót thực sự còn tồn tại trong bộ lõi `v1.1.0`** mà không né tránh.
2. Xác lập **7 Đích đến Công nghệ (Destinations)** và **Hàng rào Chống lệch đường (Anti-Goals)** để mọi nghiên cứu, thí nghiệm và phiên bản tương lai tập trung xây dựng một **kho tàng công nghệ FTIR thực chiến**, không sa đà vào nghiên cứu hàn lâm xa rời nhà máy hay kiến trúc phình to quá mức doanh nghiệp cần.

> **Quy ước của tài liệu:** Tài liệu này cố ý **chỉ định nghĩa Đích đến, Bài toán thực tế và Tiêu chuẩn Công nhận (Acceptance Criteria)** — không vẽ lộ trình triển khai chi tiết hay ép buộc thuật toán cụ thể, để giữ không gian sáng tạo tối đa cho các thế hệ nghiên cứu sau mà vẫn khóa chặt hướng đi.

---

## Phần 1. Bối cảnh Doanh nghiệp & 4 Bất biến Thực dụng (Hard Invariants)

Trong môi trường doanh nghiệp (nhà máy linh kiện điện tử, âm thanh, nhựa kỹ thuật, kết dính, sơn phủ, lắp ráp):
- **Tài nguyên máy tính hạn chế:** Laptop phòng Lab/QC thường dùng CPU văn phòng, RAM `8–16 GB`, **không có GPU**, cài Windows doanh nghiệp bị khóa chặt bởi AppLocker / WDAC / EDR và **không cấp quyền Admin**.
- **Bảo mật dữ liệu tuyệt đối:** Phổ nguyên vật liệu, công thức keo, lỗi dây chuyền là bí mật thương mại. Dữ liệu **không được phép rời khỏi máy nội bộ** dưới bất kỳ hình thức nào.
- **Áp lực thời gian & chi phí:** Dây chuyền sản xuất dừng chờ kết quả 8D có chi phí tính theo phút; phòng QC không có nhân sự chuyên khoa học dữ liệu để gán nhãn lại mô hình hay tinh chỉnh tham số phức tạp.

Vì vậy, **mọi nghiên cứu và tính năng mới bắt buộc phải tôn trọng 4 Bất biến Thực dụng**:

1. **100% Air-Gapped Offline & Zero-Footprint:** Không Cloud, không Internet, không Telemetry, không GPU, không CSDL nặng. Tốc độ mục tiêu `< 100 ms`/phổ ở lõi C11/WASM và `< 1 s`/phổ trên CPU Python tiêu chuẩn.
2. **Kỷ luật Tự bác bỏ Popperian (Zero Silent Hallucination):** Không bao giờ đánh đổi độ trung thực (thang `T0..T4`, tự kiểm chứng `F1..F4`, chỉ rõ vùng mù đầu đo) để lấy điểm Top-1 HQI giả tạo. Mọi giả thuyết ngoại miền (De Novo) luôn phải mang nhãn cách ly khỏi kết luận định danh đã xác chứng.
3. **Linh hoạt Tự thích nghi Không cần Viết Code (Zero-Code Plant Adaptability):** Kỹ sư QC tại xưởng phải tự nạp được vật liệu độc quyền của công ty, tự tạo ngưỡng chấp nhận theo lô sản xuất, và dùng được bằng ngôn ngữ bản địa (`vi` / `en` / `ja` / `zh`) mà không đụng tới mã nguồn.
4. **Êm ái với Hàng rào IT Doanh nghiệp:** Không cần cài đặt, không cần quyền Admin, không giải nén `.exe`/`.dll` ra `%TEMP%` khi chạy, chỉ dùng loopback `127.0.0.1` hoặc HTML WebAssembly tĩnh.

---

## Phần 2. Kiểm toán Thẳng thắn: 5 Thiếu sót Thực sự trong Bộ Lõi Hiện tại (`v1.1.0`)

Dù `v1.1.0` đã đạt độ chín cao ở lõi vật lý C11/WASM (`spectra_axiom_core.c`), thẩm quyền nhận thức thống nhất 50 loài / 31 họ (`epistemic_engine.py`), vi cắt lớp Abeles (`maxwell_tomography.py`), bảo mật cục bộ và 4 ngôn ngữ (`i18n.py`), bộ lõi vẫn còn **5 khoảng trống thực chất** khi đối mặt với toàn cảnh xưởng sản xuất thực tế:

### Thiếu sót 1 — Hàng rào Định dạng Thiết bị Đa hãng (`opus_io.py`, `spectra_axiom_cli.c`)
- **Hiện trạng:** Hệ thống đọc mượt Bruker OPUS (`.0/.1/.2`) và JCAMP-DX (`.jdx`). Tuy nhiên, nhà máy và nhà cung cấp dùng nhiều hãng máy khác nhau.
- **Khoảng trống:** Chưa có trình giải mã nhị phân không phụ thuộc (zero-dependency) cho **Thermo OMNIC (`.spa` / `.spg`)**, **Galactic / Agilent / Thermo GRAMS (`.spc`)**, **PerkinElmer (`.sp`)**, định dạng xuất thô từ **Shimadzu / JASCO**, cũng như trình tự động nhận diện bảng **`.csv` / `.tsv` / `.txt`** đa cột hoặc file xuất hàng loạt chứa siêu dữ liệu (kích thước khẩu độ, tinh thể, số lần quét).

### Thiếu sót 2 — Nhiễu loạn Quang học trên Mẫu Thô Hiện trường (`maxwell_tomography.py`, `opus_io.py`)
- **Hiện trạng:** Khử nền `arPLS`, triệt hơi nước khí quyển, xoay pha `Kramers–Kronig` cho Carbon Black, và nghịch đảo `Bertie–Eysel` ATR ở góc chuẩn $\theta = 45^\circ$.
- **Khoảng trống lớn ngoài hiện trường:**
  1. **Tán xạ Mie Cộng hưởng (`Resonant Mie Scattering — RMieS`) trên vi hạt & sợi `5–30 µm` dưới kính hiển vi Micro-FTIR:** Sợi vải, bụi nhựa, vảy da chết dưới chế độ truyền qua/phản xạ-truyền qua (`transflection`) bị đường nền dao động hình sin và đỉnh bị kéo lệch `10–25 cm⁻¹` do chiết suất tán sắc quanh đỉnh hấp thụ — `arPLS` thông thường không tách được pha tán xạ ra khỏi phổ hấp thụ thực.
  2. **Vân giao thoa `Fabry–Pérot` trên màng mỏng polymer tự do:** Màng film cách điện, băng keo mỏng tạo sóng sin đều đặn che phủ vùng vân tay, đồng thời mang thông tin độ dày màng ($d = 1 / (2 n \Delta\nu)$) mà hiện chưa tận dụng.
  3. **Ngoài phạm vi ATR $\theta = 45^\circ$:** Thiếu chuẩn hóa vật lý cho góc tới ATR khác $45^\circ$ ($\theta \in [30^\circ, 60^\circ]$), phản xạ khuếch tán bột khoáng/nhựa nhám (**DRIFTS — `Kubelka–Munk`**), và phản xạ góc là trên bề mặt kim loại (**IRRAS / Hiệu ứng Berreman** cho lớp màng dầu/flux siêu mỏng `< 50 nm` trên pad hàn, chân tiếp điểm, mà ATR thường ép không đủ độ nhạy hoặc bị lệch đỉnh `TO → LO`).

### Thiếu sót 3 — Săn Dị vật Vi lượng (`0.5%–3%`) trên Nền Lô Sản xuất Biến thiên (`epistemic_engine.py`, `lab_tools.py`)
- **Hiện trạng:** Tách hỗn hợp Stage 5.2/5.3 xử lý rất tốt các pha đồng pha trộn lớn (`>= 10–15%`), và trừ phổ `A - αB` dùng 1 phổ chuẩn `B` duy nhất.
- **Khoảng trống:** Trên dây chuyền thật, vật liệu "chuẩn" tự nó biến thiên bình thường giữa các lô (độ kết tinh, độ ẩm nhẹ, tỷ lệ chất độn $\pm 3\%$, lực ép tinh thể ATR). Khi dùng 1 phổ `B` duy nhất để trừ mẫu lỗi chứa `1%` dầu silicone hay chất tách khuôn, sai lệch vi mô của chính nhựa nền tạo ra **nhiễu đạo hàm cấp 1 giả** làm mờ hoặc che mất tín hiệu `1%` dị vật thật. Bộ lõi đang thiếu cơ chế **bao lồi / không gian con lô chuẩn ("Golden-Lot Normal Envelope")** để bóc sạch dao động bình thường của dây chuyền trước khi soi tạp nhiễm vi lượng.

### Thiếu sót 4 — Từ Định tính ("Là chất gì?") sang Con số Định lượng & Trạng thái Quy trình (`unmix.py`, `axioms.py`)
- **Hiện trạng:** Trọng số NNLS hiện là tỷ trọng *diện tích quang học*, **không phải phần trăm khối lượng (`wt%`)** (vì hệ số tắt mol $\varepsilon(\nu)$ của nhóm `C=O` hay `Si-O` lớn hơn `C-H` hoặc `C-F` tới `5–20` lần). Trạng thái đóng rắn hiện chỉ định lượng sâu cho keo **SGA methacrylate** (`1638/1298/814 cm⁻¹`), các họ khác mới ở mức cờ định tính.
- **Khoảng trống:** Kỹ sư QC cần những **đồng hồ đo định lượng gọn nhẹ (Standardized Process & Assay Gauges)** chạy với ít mẫu chuẩn (`Small-N`, 3–8 mẫu hiệu chuẩn tại xưởng):
  - Định lượng `wt%` thực tế (có bù độ nhạy quang học $\varepsilon$ / hồi quy ít mẫu có khoảng tin cậy).
  - Độ đóng rắn định lượng cho **Epoxy (vòng oxirane ~`915 cm⁻¹`)**, **Polyurethane (`-NCO ~2270 cm⁻¹` & chỉ số tách pha liên kết H-bond urê/urethane)**, **Silicone (`Si-H ~2160 cm⁻¹` & `Si-CH=CH₂`)**, và **keo UV Acrylic (`1635 / 810 cm⁻¹`)**.
  - Chỉ số **lão hóa nhiệt/UV (`Carbonyl Index` & `Hydrolysis Index`)** và **tỷ lệ kết tinh / đa hình** cho PP, PET, PA, PTFE.

### Thiếu sót 5 — Khoảng cách "De Novo Thật", Hợp nhất Lõi WASM & Tự Dạy tại Xưởng (`denovo_physics.py`, `web/spectra-axiom-studio.html`, `i18n.py`, `local_adaptation.py`)
- **Hiện trạng:**
  - `denovo_physics.py` giải đỉnh Voigt và tính đúng $k_{\text{eff}}$ / $-\Delta H_{\text{HB}}$, nhưng bảng xếp hạng cấu trúc cuối cùng vẫn đối chiếu với **10 mẫu cố định (`_DENOVO_MOTIF_TEMPLATES`)**, chưa phải suy luận tổ hợp mảnh cấu trúc mở cho phân tử lạ tùy ý.
  - Bản **Tier-0 HTML WebAssembly (`spectra-axiom-studio-offline.html`)** mới chạy được các phép giải quang học Maxwell/Abeles/Voigt/FPA, trong khi **toàn bộ trí tuệ Stage 5 (50 loài, tự bác bỏ `F1..F4`, tách hỗn hợp 3 pha, báo cáo 8D)** vẫn nằm ở Python — chưa hợp nhất vào một nhân WASM/C11 duy nhất chạy ngay trong trình duyệt.
  - Các câu giải thích chuyên sâu trong động cơ (`verdict_label_vi`, `detail_vi`, `action_vi`, `summary_vi`) còn sinh chuỗi văn bản cứng ngay trong logic vật lý, chưa tách thành **mã chẩn đoán chuẩn hóa (Structured Diagnostic Codes)** để hiển thị tự nhiên ở mọi ngôn ngữ (`vi` / `en` / `ja` / `zh`), và chưa có luồng 1-click trực quan giúp kỹ sư tự dạy vật liệu mới ngay trên GUI kèm cảnh báo đụng độ anh em (`Sibling Collision`).

---

## Phần 3. 7 Đích đến Công nghệ Mũi nhọn (North-Star Destinations)

> *Mỗi đích đến dưới đây mô tả **trạng thái năng lực mong muốn**, không khóa chặt phương pháp kỹ thuật. Mọi đề xuất nghiên cứu chỉ cần chứng minh mình đưa hệ thống tiệm cận hơn tới các tiêu chuẩn công nhận dưới đây.*

### Đích đến I — Thâu tóm Phổ Đa Hãng Không Rào cản *(Universal Multi-Vendor Ingestion)*
- **Bài toán doanh nghiệp:** Nhà cung cấp gửi file `.spa` (Thermo), phòng R&D dùng `.sp` (PerkinElmer), phòng IQC dùng `.0` (Bruker) hoặc `.spc` / `.csv`. Không thể bắt đối tác đổi máy hay mua phần mềm chuyển đổi đắt tiền.
- **Đích đến chuyên gia:** Mọi tệp phổ công nghiệp phổ biến (OPUS `.0/.1/.2`, JCAMP-DX `.jdx/.dx`, Thermo `.spa/.spg`, GRAMS `.spc`, PerkinElmer `.sp`, bảng `.csv/.txt/.tsv`) đều được nạp trực tiếp bằng bộ giải mã nội tại thuần túy (0 thư viện ngoài nặng nề), tự phát hiện thang `%T` / `Abs` / `Kubelka–Munk`, chiều trục số sóng, đơn vị, độ phân giải danh định và siêu dữ liệu đầu đo.
- **Tiêu chuẩn công nhận:** Đạt độ chính xác đọc trục X/Y và thông số đo $\ge 99.9\%$ trên bộ kiểm chuẩn đa hãng công khai & nội bộ; chi phí bộ nhớ/file $\le 2\times$ dung lượng gốc; chạy đồng nhất cả ở Python, CLI C11 lẫn WebAssembly.

### Đích đến II — Vật lý Quang học Mẫu Thô & Bề mặt Thực chiến *(Field-Grade Optical Correction)*
- **Bài toán doanh nghiệp:** Mẫu lỗi thực tế không phẳng đẹp như viên nén KBr: đó là sợi bụi micro `10 µm` bị tán xạ Mie, màng phim tạo vân giao thoa, bột nhám đo DRIFTS, hay vết dầu/flux `20 nm` trên chân đồng vàng/nhôm mà ATR thông thường nhìn rất mờ hoặc bị dịch đỉnh kim loại.
- **Đích đến chuyên gia:** Mở rộng lõi vật lý quang học từ trường hợp lý tưởng (`ATR 45°`, mẫu đồng nhất) sang xử lý được **tán xạ Mie trên vi hạt**, **khử/tận dụng vân giao thoa Fabry–Pérot để đo độ dày màng**, **chuyển đổi tương đương đa góc ATR & DRIFTS (Kubelka–Munk)**, và **nhận diện hiệu ứng dịch đỉnh Berreman / IRRAS trên nền kim loại phản xạ**.
- **Tiêu chuẩn công nhận:** Giảm sai số vị trí đỉnh danh nghĩa trên mẫu vi hạt/màng mỏng/màng nano trên kim loại xuống mức không còn gây nhận nhầm nhóm chức (`|Δν| <= 4 cm⁻¹` sau hiệu chỉnh), có cờ tự khóa bảo vệ (không can thiệp khi phổ đã sạch quang học).

### Đích đến III — Phát hiện Dị vật Vi lượng `< 1%` Bất biến theo Dao động Lô Chuẩn *(Golden-Lot Trace Anomaly)*
- **Bài toán doanh nghiệp:** Sản phẩm bị suy giảm độ bám dính chỉ vì nhiễm `0.5–2%` chất tách khuôn, dầu tay hoặc phụ gia di cư; trong khi nhựa nền tự nó biến thiên bình thường theo từng lô sản xuất khiến trừ phổ đơn `A - αB` thất bại.
- **Đích đến chuyên gia:** Thay vì so sánh với 1 phổ tham chiếu cứng, hệ thống hiểu được **"miền dao động hợp lệ của một lô sản xuất đạt chuẩn"** từ `5–20` mẫu OK nội bộ, chiếu phần biến thiên hợp lệ ra ngoài trước khi quét phần dư để khuếch đại tín hiệu dị vật vi lượng đạt ngưỡng phát hiện `0.5–2%` mà không báo động giả trên hàng OK.
- **Tiêu chuẩn công nhận:** Trên bộ kiểm thử hỗn hợp vi lượng (`0.5%–3%` Silicone / Wax / Phthalate / Ester trên nền lô biến thiên thật), đạt độ nhạy phát hiện dị vật vượt trội hẳn phép trừ đơn `A - αB` trong khi tỷ lệ báo giả trên tập mẫu OK duy trì $\le 2\%$.

### Đích đến IV — Đo lường Định lượng Ít Mẫu & Chỉ số Trạng thái Quy trình *(Small-N Assay & Process Gauges)*
- **Bài toán doanh nghiệp:** Chuyện "có keo" hay "không có keo" thường chưa đủ — QC cần biết *tỷ lệ pha trộn có lệch khỏi chuẩn `70:30 wt%` không*, *keo đã đóng rắn đủ `85%` trước khi xuất hàng chưa*, hoặc *nhựa ngoài trời đã lão hóa oxy hóa quá ngưỡng chưa*.
- **Đích đến chuyên gia:** Xây dựng tầng định lượng gọn nhẹ (không cần hàng nghìn mẫu) cho phép: (1) Hiệu chuẩn chuyển đổi từ cường độ phổ sang **`wt%` kèm khoảng tin cậy** từ chỉ `3–10` mẫu pha chuẩn tại xưởng (có hiệu chỉnh chênh lệch $\varepsilon$ và áp lực ATR); và (2) Bộ **chỉ số quy trình chuẩn hóa** (Epoxy oxirane, PU `-NCO` & tách pha H-bond, Silicone `Si-H`, UV-Acrylate, Carbonyl/Hydrolysis Aging, Crystallinity Index).
- **Tiêu chuẩn công nhận:** Sai số dự báo định lượng (RMSEP) đạt mức hữu dụng kiểm soát lô công nghiệp (`<= 2–4 wt%` trên hệ 2–3 pha chuẩn hóa) từ tập hiệu chuẩn `<= 10` mẫu, và không phát kết quả định lượng khi mẫu kích hoạt cờ ngoại miền `OOD` hoặc chất lượng đo `FAIL`.

### Đích đến V — Giải mã Cấu trúc Tổ hợp Thật cho Chất Lạ Ngoại miền *(Compositional De Novo Elucidation)*
- **Bài toán doanh nghiệp:** Hóa chất mới của nhà cung cấp (chất chống cháy phốt-pho mới, nhựa kỹ thuật lạ, chất hoạt động bề mặt đặc thù) chưa nằm trong `50` loài cơ sở. Danh mục đóng chỉ nói "không biết", còn kỹ sư 8D cần manh mối cấu trúc thực tế để tra cứu và chất vấn nhà cung cấp.
- **Đích đến chuyên gia:** Nâng cấp nhánh De Novo từ đối chiếu mẫu cố định (`fixed motifs`) sang **lập luận tổ hợp theo mảnh dao động vật lý–hóa học** (kết hợp hằng số lực $k_{\text{eff}}$, liên kết H-bond, đối xứng thế vòng, phát hiện dị nguyên tố `F/Si/P/S/Cl/N`, và ràng buộc hóa trị/cửa sổ cấm) để dựng ra các mảnh cấu trúc & nhóm chức tổ hợp giải thích được tối đa số đỉnh quan sát được cho **bất kỳ phân tử lạ hợp lệ nào** — đồng thời vẫn giữ cách ly tuyệt đối khỏi nhãn xác chứng Stage 5.
- **Tiêu chuẩn công nhận:** Khả năng suy ra đúng họ/tổ hợp mảnh chức & dị nguyên tố chính trên tập phân tử ngoại miền hoàn toàn mới (chưa từng được viết template riêng trước đó), có giải trình từng đỉnh khớp/chưa khớp.

### Đích đến VI — Đồng nhất Toàn bộ Trí tuệ vào Lõi Đơn Tệp C11/WASM & Tự Huấn luyện 60 Giây tại Xưởng *(Unified WASM Parity & 60s Plant Self-Service)*
- **Bài toán doanh nghiệp:** Doanh nghiệp bị IT khóa chạy `.exe` hiện mới chỉ dùng được WebAssembly Studio (`Tier 0 HTML`) cho một phần tính năng vật lý chứ chưa có toàn bộ Stage 5 (50 loài, tự bác bỏ `F1..F4`, `LocalLabPack`, báo cáo 8D A4); trong khi người dùng Nhật/Trung cần toàn bộ lý luận chi tiết hiển thị tự nhiên 100% theo ngôn ngữ của họ.
- **Đích đến chuyên gia:** Hợp nhất hoàn toàn khả năng suy luận nhận thức (Stage 5, 50 loài, `LocalLabPack` JSON, xuất báo cáo A4 8D) và hệ **mã chẩn đoán độc lập ngôn ngữ** (100% đồng nhất `vi` / `en` / `ja` / `zh` ở mọi tầng sâu nhất) để **cùng một tệp HTML ngoại tuyến `Tier 0` chạy mượt ngang bản Windows Desktop**, kèm quy trình **60 giây tự dạy vật liệu mới ngay trên giao diện** (tự trích băng đặc trưng + tự cảnh báo trùng lặp với `50` loài sẵn có trước khi lưu).
- **Tiêu chuẩn công nhận:** Trình duyệt mở 1 tệp `.html` air-gapped trả về kết luận Stage 5 (`T0..T4`, `F1..F4`, 8D A4) khớp nhất quán với Python/Desktop; 100% chuỗi lập luận Stage 5 xuất ra sạch theo cả 4 ngôn ngữ không trộn ngữ cảnh cứng.

### Đích đến VII — Pháp y Truy nguyên Nguồn gốc Lỗi Dây chuyền *(8D Root-Cause & Plant Provenance)*
- **Bài toán doanh nghiệp:** Báo cáo 8D xuất sắc không dừng ở câu *"dị vật là PDMS + Talc"* — trưởng phòng QA cần câu trả lời khả thi: *"nhiều khả năng phát sinh từ găng tay / chất tách khuôn silicon kết hợp bụi phấn talc, cần kiểm tra công đoạn X trên dây chuyền trước khi chốt hành động khắc phục"*.
- **Đích đến chuyên gia:** Kết hợp bằng chứng phổ (dạng vết: dầu lỏng vs sáp rắn vs hạt khoáng vs cặn oxy hóa, phân tầng bề mặt vs lõi `Ge vs Di`, hỗn hợp keo-nền) với kho ngữ cảnh công nghiệp bản địa hóa (`Plant Provenance Taxonomy` có thể tùy biến theo từng nhà máy trong `LocalLabPack`) để đề xuất giả thuyết nguồn gốc phát sinh & ma trận kiểm chứng chéo tại hiện trường (phân tách rõ giữa **chứng cứ vật lý đo được** và **giả thuyết quy trình tham khảo**).
- **Tiêu chuẩn công nhận:** Báo cáo 8D tự động phân tách rạch ròi 2 phần *(Bằng chứng Phổ Xác chứng vs Gợi ý Truy nguyên Hiện trường có thể cấu hình theo từng nhà máy)*, rút ngắn rõ rệt thời gian kỹ sư QC khoanh vùng nguyên nhân gốc.

---

## Phần 4. Hàng rào Chống Lệch Đường (Anti-Goals)

Để giữ dự án sắc bén, gọn nhẹ và phù hợp thực tế doanh nghiệp, các hướng sau đây được xếp vào diện **TỪ CHỐI CHỦ ĐỘNG (Explicit Non-Goals)** trừ khi bối cảnh phần cứng doanh nghiệp thay đổi căn bản:

1. **KHÔNG chạy đua Deep Learning / Transformer / Foundation Model kích thước lớn:** Không nhúng mô hình hàng trăm MB, không đòi PyTorch/CUDA/GPU, không hy sinh tính giải trình nhân–quả vật lý lấy độ chính xác "hộp đen".
2. **KHÔNG tích hợp mô phỏng lượng tử DFT / ab-initio nặng vào luồng QC:** Tính toán tần số DFT mất hàng giờ không phù hợp SLA quyết định dưới 1 giây của phòng Lab nhà máy. Chỉ sử dụng mô hình vật lý giải tích / bán thực nghiệm có tốc độ mili-giây.
3. **KHÔNG đánh đổi cơ chế tự từ chối (`T0..T3` & `F1..F4`) lấy tỷ lệ đoán bừa:** Một thuật toán tăng Top-1 accuracy bằng cách bỏ qua vùng mù tinh thể hay ép chất lạ vào nhãn gần nhất là một bước lùi về kỹ thuật pháp y.
4. **KHÔNG phình to thành hệ thống Web Server / Cloud / Database đa người dùng:** Không PostgreSQL/Redis/Docker bắt buộc, không dịch vụ nền cần quyền Admin, không telemetry hay gọi API bên thứ ba.
5. **KHÔNG nghiên cứu hàn lâm tách rời vật liệu công nghiệp:** Mọi cải tiến thuật toán phải đo kiểm được trên các bài toán thật của polymer, keo dán, lớp phủ, dung môi, khoáng độn, sợi, cao su, chất hóa dẻo và tạp nhiễm bề mặt dây chuyền.

---

## Phần 5. Bộ Lọc 5 Câu hỏi Thẩm định Mọi Nghiên cứu Mới (The Pragmatic Litmus Test)

Trước khi bắt đầu một nhánh nghiên cứu, viết ADR mới hoặc gộp mã nguồn vào nhánh chính của `spectra-axiom`, tác giả (người hoặc AI agent) phải trả lời rõ **5 câu hỏi sau**:

1. **Giải quyết Đích đến nào?** Đóng góp này phục vụ trực tiếp **Thiếu sót 1–5** hoặc **Đích đến I–VII** nào? Có số đo chứng minh cải thiện thực chất trên mẫu công nghiệp/biên khó không?
2. **Chạy êm trên máy doanh nghiệp không?** Có chạy 100% offline, không cần GPU, không cần Admin, không giải nén tệp thực thi vào `%TEMP%`, không gọi mạng ngoài và giữ thời gian xử lý `< 1 s` (mục tiêu `< 100 ms` ở C11/WASM) không?
3. **Có làm hỏng kỷ luật Popperian không?** Toàn bộ bộ kiểm chuẩn hồi quy, khóa vùng mù (`Diamond/MCT/CO₂`), cách ly De Novo và tự bác bỏ `F1..F4` có còn nguyên vẹn `0%` hồi quy không?
4. **Kỹ sư xưởng có tự dùng được ngay không?** Tính năng có yêu cầu người dùng cuối viết code hoặc hiểu sâu toán tử mới dùng được không, hay hoạt động tự động/1-click qua GUI, WASM Studio hoặc `LocalLabPack` JSON?
5. **Có giữ sạch 4 ngôn ngữ (`vi` / `en` / `ja` / `zh`) & an toàn bảo mật không?** Chuỗi đầu ra có qua tầng mã chuẩn hóa đa ngôn ngữ và tuân thủ kiểm tra bảo mật (HTML escaping, CSP, giới hạn kích thước, kiểm soát đường dẫn) không?

---

*Tài liệu này là la bàn định hướng công nghệ chính thức của `spectra-axiom` từ sau mốc `v1.1.0`. Mọi kiến trúc chi tiết để chạm tới từng Đích đến sẽ được tranh luận và chốt độc lập thông qua `debates/` và `adr/` theo bằng chứng thực nghiệm.*
