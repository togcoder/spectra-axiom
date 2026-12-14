# Kế hoạch Nghiên cứu & Đột phá Khoa học: Spectra Axiom Thế hệ Mới

## 1. Mục tiêu (Objective)

Theo đuổi hai mục tiêu nền tảng của nghiên cứu mở **Spectra Axiom — Beyond the Limits of Current Science** với kỷ luật trung thực khoa học tuyệt đối (mọi tuyên bố phải được kiểm chứng định lượng trên dữ liệu thật và đối chứng phản ví dụ):

1. **Mục tiêu 1 — Hiểu sự thật mẫu vật từ phổ đo đến giới hạn vật lý thực sự:**
   - Khôi phục trung thực trục phổ và điều kiện vật lý đầu đo (loại bỏ mọi sai lệch âm thầm ở tầng nạp dữ liệu và suy đoán chế độ đo).
   - Vượt khỏi nghịch đảo quang học đơn góc mơ hồ (nơi sai số tái tạo $10^{-16}$ là một đẳng thức đại số tầm thường và bị lệch do cắt cụt Kramers–Kronig + bất định $n_\infty$) sang **nghịch đảo hằng số quang học kèm biên bất định vật lý và nhận dạng đồng thời mô hình điện môi nhân quả (causal oscillator inversion)**.
   - Tách bạch rõ **loài định danh được bằng IR** với **lớp tương đương thoái hóa IR** (ví dụ PE vs sáp paraffin, PET vs PBT/PEN), đồng thời khai thác tối đa các chỉ báo vi cấu trúc (nhánh $\text{CH}_3$, tách đôi tinh thể $720/730\text{ cm}^{-1}$, vùng $400\text{–}650\text{ cm}^{-1}$) để đẩy giới hạn phân biệt sát giới hạn vật lý thực.
   - Thiết kế hệ thống **bất định nhận thức phân rã theo từng thành phần** (độ tin cậy nền, xác suất/Bayes factor tồn tại của từng thành phần phụ, rủi ro tạp chất chưa giải thích, và hiệu chuẩn mở ngoài phân bố không rò rỉ dữ liệu).
   - Vượt khỏi suy luận *de novo* đóng khung 10 mẫu SMILES sang **suy luận cấu trúc phân tử dựa trên giải tích dao động vật lý + đồ thị ràng buộc nhóm chức** được kiểm định thật trên phân tử ngoài danh mục (zero-template holdout).

2. **Mục tiêu 2 — Làm chủ phân tích, đối chiếu và thao tác thành phần ở đẳng cấp mới:**
   - Thống nhất toán học giữa **So sánh (Compare)** và **Trừ phổ (Subtract)** trên toàn dải số sóng chồng lấp ($400\text{–}4000\text{ cm}^{-1}$): thay phán quyết "trùng 100%" bằng **kiểm định tương đương hiệu chuẩn nhiễu kèm giới hạn phát hiện tối thiểu (Noise-Calibrated LOD / GLRT)** để không bao giờ mâu thuẫn giữa "trùng 100%" và "phần dư chứa PDMS 98%".
   - Nâng cấp tách mù đa điểm **MCR-ALS** từ ước lượng điểm thiếu trung thực sang **tách mù kèm bao nghiệm khả thi xoay chính xác (Area of Feasible Solutions — AFS / MCR-BANDS)**, chỉ rõ biên dao động phổ/nồng độ khả thi cho từng cấu tử, phân biệt cấu tử thực sự thuần vs cấu tử có thể còn lẫn, và gợi ý phép đo tiếp theo làm sập nón xoay nghiệm.
   - Mở rộng không gian thao tác thành phần: **trừ phổ đa cấu tử có kiểm soát âm/dịch đỉnh dưới độ phân giải lưới**, **phân rã đa lớp quang học Abeles trên dữ liệu thực** (không mô phỏng vòng tròn tự biết độ dày trước), và **mô phỏng can thiệp thành phần ("what-if" spectral synthesis & perturbation)**.

---

## 2. Phương pháp & Lộ trình Thực hiện (Approach & Methodology)

### Giai đoạn 1: Kiểm toán Độc lập Toàn diện & Vệ sinh Dữ liệu Thực nghiệm
- **Giải nén và kiểm kê toàn bộ dữ liệu thực nghiệm:**
  - Bộ dữ liệu công nghiệp thực tế vừa bổ sung (`uploads/FF DATA.7z`) — xác định số lượng phổ, định dạng (OPUS `.0`, JCAMP-DX, CSV...), nhãn gốc, độ phân giải, dải số sóng, điều kiện đầu đo và bản trùng lặp.
  - Bộ dữ liệu đối chứng bên ngoài `FTIR-Plastics` (6.000 bản ghi gốc trong `Du-lieu-goc/FTIR_PLASTIC_c4.csv` và `c8.csv`, 5.039 dãy X,Y phân biệt, kiểm tra nguyên nhân bất đồng thực tế như 176 phổ nhãn PS nhưng đỉnh giống PP và tỷ lệ phủ thấp trên PVC/PS).
- **Tái lập và phản biện lại chính 11 điểm trong `Phan-bien-Spectra-Axiom.md` (I1–III2):**
  - Xác nhận điểm nào là lỗi kỹ thuật/vật lý nghiêm trọng, điểm nào là bất đồng nhãn dữ liệu bên ngoài (ví dụ `PSFTIR004` thực sự có phổ PP hay tạp chất), và điểm nào xuất phát từ giới hạn bản chất của phổ FTIR đơn góc.
- **Săn tìm các thất bại sâu hơn chưa có trong bản phản biện:**
  - Kiểm toán mặc định `diamond_atr` làm che mù vùng $1900\text{–}2300\text{ cm}^{-1}$ trên phổ truyền qua/không phải kim cương.
  - Kiểm toán sai lệch khi trừ đường nền `arPLS` trước nghịch đảo Fresnel.
  - Kiểm toán lỗi định lượng diện tích phổ vs hàm lượng khối lượng (hệ số tắt mol $\varepsilon$ khác nhau giữa các nhóm chức).
  - Kiểm toán hiệu năng và sai khác giữa nhánh C11 native và `numpy_fallback`.

### Giai đoạn 2: Đột phá Mục tiêu 1 — Động cơ Sự thật Vật lý & Nhận thức (Physical-Epistemic Truth Engine)
1. **Tầng Nạp & Bảo toàn Vật lý (`opus_io.py`):**
   - Đọc nguyên vẹn cặp $(X_i, Y_i)$ cho `XYPOINTS` không đều (nội suy bảo toàn hình dạng chỉ khi bước tính toán yêu cầu lưới đều, đồng thời ghi nhật ký biến đổi trục minh bạch).
   - Loại bỏ suy đoán tinh thể theo chuỗi con lỏng lẻo trong tên tệp (`"GE" in fname`); ưu tiên trường siêu dữ liệu OPUS/JCAMP thực, khớp biên từ chặt chẽ khi buộc phải suy luận từ tên, và gắn cờ `modality_provenance` (`MEASURED_HEADER` vs `USER_EXPLICIT` vs `INFERRED_HEURISTIC` — không tự kích hoạt chế độ phân tầng 2 tinh thể nếu nguồn chỉ là suy đoán tên tệp).
   - Không áp vùng mù phonon kim cương cho phổ truyền qua hoặc phổ chưa xác nhận tinh thể kim cương.
2. **Nghịch đảo Hằng số Quang học Trung thực (`maxwell_tomography.py`):**
   - Sửa lỗi cắt cụt Kramers–Kronig biên hữu hạn bằng mở rộng cánh tiệm cận / phương pháp trừ KK đơn điểm hoặc khớp **mô hình điện môi nhân quả đa dao động tử (Causal Multi-Oscillator Lorentz/Voigt Fresnel Fit)** tối ưu trực tiếp trên phổ phản xạ $R(\nu)$.
   - Loại bỏ ảo giác `recon_mae = 0.000000` như tiêu chí xác thực $n_\infty$: tính **dải bất định hằng số quang học $(n(\nu), k(\nu))$ theo biên độ $n_\infty$ khả dĩ** khi chỉ có 1 góc/1 tinh thể, và mở khóa **định danh duy nhất $n_\infty$** khi có cặp đo 2 tinh thể / 2 góc.
3. **Phân cấp Bản thể học & Hiệu chuẩn Nhận thức Trung thực (`spectroscopic_ontology.py`, `epistemic_engine.py`, `local_adaptation.py`):**
   - Tách rõ **T4_EXACT_SPECIES** (loài phân biệt được duy nhất về mặt quang phổ) với **T3E_IR_EQUIVALENCE_CLASS** (lớp tương đương không thể phân biệt tuyệt đối chỉ từ đỉnh chính, ví dụ PE vs sáp paraffin; PET vs PBT/PEN), đồng thời bổ sung bộ phân biệt vi cấu trúc thực (độ rộng/tách đôi $720/730\text{ cm}^{-1}$, tỷ số $\text{CH}_3/\text{CH}_2$ tại $1378/1462$ và $2956/2920\text{ cm}^{-1}$, vùng $400\text{–}650\text{ cm}^{-1}$ cho PVC/C–Cl và khoáng vô cơ).
   - Tách chỉ số tin cậy thành **vector bất định có nghĩa vật lý**: (a) xác suất đúng của thành phần chính, (b) xác suất/tỷ số hợp lý (LLR) tồn tại riêng cho từng thành phần phụ, (c) chỉ số hoàn thiện phổ (rủi ro còn thành phần vi lượng chưa giải thích), (d) phân định tập mở (Conformal / OOD calibration) hiệu chuẩn trên tập độc lập cấp mẫu vật (group-level CV, không trộn lặp lại và không hiệu chuẩn trên lỗi đã chỉnh tay).
4. **Suy luận De Novo Không Khung Mẫu (`denovo_physics.py`):**
   - Xây dựng tầng suy luận đồ thị nhóm chức & hằng số lực dao động (Wilson–GF + tương quan liên dải + ghép mảnh cấu trúc có trọng số vật lý) tách biệt hoàn toàn với danh sách 10 mẫu có sẵn, và kiểm thử mù trên các phân tử hoàn toàn ngoài danh sách mẫu (true holdout).

### Giai đoạn 3: Đột phá Mục tiêu 2 — Động cơ Phân tích & Thao tác Thành phần Thống nhất
1. **Hợp nhất So sánh và Trừ phổ trên toàn dải chồng lấp (`lab_tools.py`):**
   - Mở rộng lưới chung xuống toàn dải chồng lấp thực (từ $400\text{ cm}^{-1}$ thay vì cắt cứng tại $650\text{ cm}^{-1}$).
   - Tích hợp **kiểm định phần dư hiệu chuẩn nhiễu (Shift-Aware Optimal Subtraction + GLRT / Matched-Filter Residual Peak Detection)** ngay bên trong phép so sánh A vs B:
     - Nếu phần dư chứa đỉnh có cấu trúc vật lý vượt ngưỡng thống kê ($> k\sigma$, độ rộng phù hợp dải IR) hoặc phân tích phần dư nhận diện ra pha phụ có ý nghĩa, hệ thống **cấm** đưa ra kết luận "TRÙNG KHỚP CÔNG THỨC 100%" mà trả về **phát hiện chênh lệch vi lượng kèm ngưỡng phát hiện (LOD)** và phổ phần dư sẵn sàng giải mã.
     - Định lượng giới hạn phát hiện tối thiểu (Minimum Detectable Absorbance / Fraction) dựa trên mức nhiễu thực của cặp phổ.
2. **Tách mù MCR-ALS Kèm Bao Nghiệm Xoay Chính Xác — AFS (`frontier_physics.py`):**
   - Tính trực tiếp **biên độ mơ hồ xoay nghiệm thực (Area of Feasible Solutions / Dual-Cone Bounds)** bằng tối ưu hóa tuyến tính/lồi trên không gian con $k$ chiều, cho ra:
     - Dải phổ khả thi $[S_r^{\min}(\nu), S_r^{\max}(\nu)]$ và dải tỷ lệ tín hiệu khả thi $[C_{ir}^{\min}, C_{ir}^{\max}]$ cho từng điểm đo.
     - Chỉ số độ thuần thực tế (Pure-Vertex Proximity / Simplex Coverage Ratio) thay cho tỷ số giá trị kỳ dị $\sigma_2/\sigma_1$.
     - Đổi nhãn trung thực: phân biệt rõ **"tỷ trọng cường độ phổ"** với **"hàm lượng khối lượng"** (cảnh báo khi chưa biết hệ số hấp thụ mol tương đối), không bao giờ tuyên bố "cấu tử thuần" khi biên AFS cho phép pha trộn đáng kể hoặc tầng định danh báo cấu tử là hỗn hợp.
     - Gợi ý điểm đo tiếp theo cần bổ sung để thu hẹp nón xoay nghiệm tối đa.
3. **Thao tác Thành phần & Vi cắt lớp Thực nghiệm (`lab_tools.py`, `maxwell_tomography.py`):**
   - Trừ phổ đa cấu tử lặp có kiểm soát không âm, hiệu chỉnh dịch pha dưới bước lưới (sub-grid spline shift), và chế độ **phân tích mô phỏng nghịch/thuận (Interactive Component Synthesis & What-if Perturbation)**.
   - Mở rộng luồng vi cắt lớp 3D Abeles nhận trực tiếp phổ đo thực tế (không cứng hóa mô phỏng vòng tròn Silicone/PC), tự kiểm tra tính nhận dạng (identifiability) giữa mô hình đồng nhất vs lớp phủ bề mặt vs lớp chôn vùi.

### Giai đoạn 4: Tích hợp vào Kho Mã nguồn `spectra-axiom` & Kiểm định Hồi quy
- Tích hợp sạch các nâng cấp vào các mô-đun cốt lõi của `spectra-axiom` (và đồng bộ lõi C11 nếu cần thiết cho các hàm tính toán hiệu năng cao).
- Chạy kiểm chứng tự động toàn bộ:
  - 46 kiểm thử hiện có + bộ kiểm thử mới cho toàn bộ 11 phản ví dụ (I1–III2) và các ca thất bại sâu mới phát hiện.
  - Kiểm chứng đầy đủ trên **toàn bộ dữ liệu thật trong `uploads/FF DATA.7z`**.
  - Kiểm chứng đầy đủ trên **5.039 phổ phân biệt (6.000 bản ghi) của bộ `FTIR-Plastics` C4 & C8** (so sánh trước/sau rõ ràng về độ phủ, độ chính xác phân lớp, tách bạch T4 vs lớp tương đương, kiểm định PVC/PS, và hiệu chuẩn bất định ECE/Brier/selective risk).

### Giai đoạn 5: Báo cáo Khoa học, Hình vẽ Định lượng & Bảng điều khiển Tương tác
- Tổng hợp báo cáo khoa học toàn diện (tiếng Việt, chuẩn công bố) phân định rõ: (i) kết quả kiểm chứng lại bản phản biện, (ii) những thất bại nền tảng mới phát hiện, (iii) đột phá nguyên lý đã hiện thực hóa và chứng minh định lượng, và (iv) những giới hạn vật lý thực sự của tự nhiên còn tồn tại (cùng thí nghiệm vật lý cần thiết để vượt qua).

---

## 3. Kiểm chứng & Đối chứng (Verification & Controls)

| Hạng mục Kiểm chứng | Tiêu chí Đạt (Pass / Falsification Criteria) | Đối chứng / Baseline |
|---|---|---|
| **I1 (Trục X không đều)** | Bảo toàn chính xác đỉnh cực đại ($\Delta\nu < 1\text{ cm}^{-1}$) giữa mảng số và `XYPOINTS` không đều; không đổi kết luận | Spectra Axiom v1.0.0 lệch $305{,}6\text{ cm}^{-1}$ |
| **I2 (Đổi tên tệp)** | Hai tệp trùng SHA-256 cho chế độ đo và kết quả đồng nhất tuyệt đối; không kích hoạt phân tầng 2 tinh thể từ chuỗi `"GE"` trong `"Image"` | v1.0.0 bật `DUAL_CRYSTAL_DEPTH_PROFILE` |
| **I3 (Lớp tương đương T4)** | Tách bạch minh bạch giữa loài định danh duy nhất và lớp tương đương IR; đo cải thiện phân biệt vi cấu trúc trên PE/PP/PET | v1.0.0 gắn T4 cho 2.069/2.897 nhãn gộp |
| **I4 (Hiệu chuẩn bất định)** | Báo cáo riêng xác suất thành phần chính, thành phần phụ và rủi ro phần dư; đánh giá OOF cấp mẫu vật độc lập (không rò rỉ) | v1.0.0 gộp 1 điểm duy nhất trên tập 218 tự lặp |
| **II1 (Vùng 400–650 cm⁻¹)** | So sánh và trừ phổ phủ toàn dải chồng lấp $\ge 400\text{ cm}^{-1}$; phát hiện rõ 2 đỉnh 602/564 cm⁻¹ giữa A và B | v1.0.0 cắt tại 650 cm⁻¹, báo trùng 100% |
| **II2 (Tạp chất vi lượng 4% PDMS)** | Phép so sánh phát hiện sai khác thống kê vượt LOD, đồng nhất với kết quả trừ phổ (0 mâu thuẫn giữa Compare & Subtract) | v1.0.0 báo trùng 100,0% dù trừ ra PDMS 98% |
| **II3 (Mơ hồ xoay MCR-ALS)** | Trả về bao nghiệm khả thi AFS chính xác $[S^{\min}, S^{\max}]$ và $[C^{\min}, C^{\max}]$; cảnh báo đúng khi tập điểm không chạm đỉnh thuần | v1.0.0 báo rủi ro LOW & "cấu tử thuần" |
| **III1 (Nghịch đảo quang học)** | Giảm mạnh sai số $k_{\max}$ khi đúng $n_\infty$ bằng sửa cắt cụt KK / mô hình điện môi nhân quả; báo biên bất định khi $n_\infty$ chưa biết | v1.0.0 sai số tái tạo $10^{-16}$ nhưng $k_{\max}$ sai |
| **III2 (De Novo ngoại miền)** | Kiểm thử mù trên phân tử **không có trong bất kỳ mẫu định sẵn nào** (zero-template holdout) | v1.0.0 chỉ kiểm thử 6/10 mẫu định sẵn |
| **Dữ liệu thật (`FF DATA.7z` + 5.039 phổ `FTIR-Plastics`)** | Chạy đối chiếu định lượng trước vs sau nâng cấp; phân tích nguyên nhân thực của các bất đồng nhãn (PS vs PP, PVC); bảo đảm không suy giảm hồi quy | Bảng chuẩn `FTIR-Plastics-6000.csv` & 46 unit tests |

---

## 4. Sản phẩm Bàn giao (Deliverables)

1. **Mã nguồn Spectra Axiom nâng cấp** tại `spectra-axiom/` (đầy đủ kiểm thử đơn vị và kiểm thử đối chứng mới vượt qua 100%).
2. **Báo cáo Khoa học & Kiểm toán Toàn diện**: `spectra_axiom_research/bao_cao_nghien_cuu_spectra_axiom.md` — bao gồm kiểm chứng lại bản phản biện, các giới hạn mới phát hiện, nền tảng toán–lý của kiến trúc mới, kết quả định lượng trên `FF DATA.7z` và 5.039 phổ `FTIR-Plastics`, cùng ranh giới vật lý thực sự.
3. **Bảng dữ liệu đối chiếu định lượng** tại `spectra_axiom_research/data/`:
   - Kết quả chạy so sánh trước/sau trên toàn bộ bộ `FTIR-Plastics` (6.000 bản ghi / 5.039 phổ phân biệt).
   - Kết quả kiểm toán & phân tích trên bộ dữ liệu thực `FF DATA.7z`.
   - Bảng tổng hợp đối chứng I1–III2 và các ca phản ví dụ mới.
4. **Hệ thống Hình vẽ Khoa học (`.png` + `.svg`)** tại `spectra_axiom_research/assets/`:
   - So sánh hiệu chuẩn nhận thức & độ phủ theo vật liệu (trước vs sau).
   - Biểu đồ đồng nhất Compare–Subtract & đường cong giới hạn phát hiện tạp chất vi lượng (LOD).
   - Minh họa bao nghiệm xoay AFS trong MCR-ALS (nhóm 5 điểm vs 7 điểm).
   - Đường cong biên bất định nghịch đảo quang học $(n, k)$ và sửa lỗi cắt cụt KK.
5. **Trình khám phá Tương tác HTML**: `spectra_axiom_research/spectra_axiom_benchmark_explorer.html` giúp kiểm tra trực quan kết quả từng thí nghiệm và bộ dữ liệu.
