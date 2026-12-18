# Spectra-Axiom — Đích đến III: Gói Đặc tả Phương pháp, Mã Tham chiếu & Thiết kế Kiểm thử Tiền-Thực nghiệm

> **Phạm vi & Trạng thái:** Tài liệu kỹ thuật đầy đủ trước bước chạy kiểm thử cho bài toán **phát hiện dị vật vi lượng 0,5–2% trên nền vật liệu tự biến thiên theo lô** với chỉ $n = 5\text{–}20$ phổ OK chuẩn (offline, CPU văn phòng, không GPU, không mô hình deep learning lớn, $< 1\text{ s}$/phổ, giữ nguyên tắc tự từ chối Popperian theo `NORTH_STAR.md` Phần 1 và Phần 4).
> **Trạng thái thực thi:** Toàn bộ mã tham chiếu NumPy thuần và bộ kiểm thử đã được viết hoàn chỉnh trong không gian làm việc dự án, **chưa chạy kiểm thử** và **chưa đẩy / commit lên GitHub** theo đúng yêu cầu.

---

## Tổng quan kiến trúc & Thành phần trong không gian làm việc

| Thành phần | Đường dẫn | Vai trò |
|---|---|---|
| Đặc tả phương pháp & đánh giá tài liệu | `destination3_trace_qc/spec_and_review_vi.md` | Tài liệu này (7 hạng mục đầy đủ) |
| Mã tham chiếu 3 tầng (NumPy thuần) | `destination3_trace_qc/scripts/three_stage_detector.py` | Tầng 0–3, hàm thống kê đặc biệt không cần SciPy, Nested Group-LOO, cổng tự từ chối |
| Bộ sinh dữ liệu bán-tổng hợp | `destination3_trace_qc/scripts/synthetic_benchmark_data.py` | 5 nền polyme, 5 dị vật vi lượng, trôi vật lý đa nguồn, 4 bài thử đối kháng, hook nạp phổ thật |
| Bộ khung kiểm thử đối chứng (chưa chạy) | `destination3_trace_qc/scripts/run_benchmark_suite.py` | So sánh 3-Tầng với 2 đối thủ $A - \alpha B$, tính $\text{pAUC}_{[0, 0{,}02]}$, Clopper–Pearson 95%, Go/No-Go |

```mermaid
flowchart LR
    IN["Phổ ATR-FTIR đầu vào y(ν)"] --> S0["Tầng 0: Cổng Chất lượng<br/>SNR, bão hòa, mặt nạ quang học"]
    S0 -- "Không đạt" --> AB0["ABSTAIN_BAD_MEASUREMENT"]
    S0 -- "Đạt" --> S1["Tầng 1: Weighted Shift-Aware<br/>IRLS-EMSC (b, c, δ, đa thức ≤2)"]
    S1 -- "b ngoài [0.3, 3.0]" --> AB0
    S1 --> S2["Tầng 2: Bounded Ridge-EPO<br/>Shrinkage Subspace (k≤3, |t_j|≤τ_j)"]
    S2 --> C1["Kênh 1 (α₁=0.005):<br/>DD-SIMCA f + hiệu chỉnh F"]
    S2 --> RHO["Bản đồ ρ(ν) & LOD_loc(ν)<br/>(Cờ LOT_VARIANCE_MASKED)"]
    S2 --> S3["Tầng 3 (α₂=0.015):<br/>Bipolar-Aware Multi-Scale GLRT"]
    C1 --> DEC{"Quy tắc FWER ≤ 0.02<br/>& Chế độ cỡ mẫu n"}
    S3 --> DEC
    RHO --> DEC
    DEC --> OUT["PASS / PASS_WITH_MASKED_ZONES /<br/>WARNING / INCONCLUSIVE / FAIL_OUT_OF_SPEC"]
%% caption: Figure 1: Kiến trúc Lai 3 Tầng ưu tiên vật lý kèm Cổng Chất lượng Tầng 0, Bản đồ bảo toàn tín hiệu ρ(ν) và các Cổng Tự từ chối Popperian.
```

---

## 1. Đặc tả toán học – vật lý đầy đủ cho cả 3 tầng (kèm Tầng 0)

Ký hiệu chung: trục số sóng chuẩn chung $\boldsymbol{\nu} = (\nu_1, \dots, \nu_p)^\top \in \mathbb{R}^p$ (mặc định $450\text{–}3760\text{ cm}^{-1}$, bước $\Delta\nu = 2{,}0\text{ cm}^{-1}$, $p \approx 1656$), tập kênh hợp lệ $M \subset \{1,\dots,p\}$ sau khi loại vùng mù quang học (khớp với chuẩn trong `opus_io.py`: $\text{CO}_2$ $2295\text{–}2395\text{ cm}^{-1}$, lõi kim cương ATR hai-phonon $1900\text{–}2235\text{ cm}^{-1}$, ngưỡng cắt far-IR theo đầu dò $450/600/650\text{ cm}^{-1}$; cánh suy giảm kim cương $2235\text{–}2295\text{ cm}^{-1}$ được giữ nhưng giảm trọng số xuống $0{,}25$).

### 1.0. Tầng 0 — Cổng Chất lượng Đo đạc & Vùng mù Quang học

- **Mục tiêu:** Chặn phổ hỏng phần cứng/thao tác trước khi đi vào biến đổi quang học hoặc thống kê (nguyên tắc *không phán quyết khi phép đo không hợp lệ*).
- **Công thức ước lượng nhiễu nền cao tần bền vững (MAD sai phân bậc 2 theo từng đoạn liên tục trong $M$):**
  $$\hat{\sigma}_{\text{instr}} = \frac{1{,}4826}{\sqrt{6}} \operatorname{median}\!\Big(\big|\Delta^2 y_i - \operatorname{median}(\Delta^2 y)\big|_{Q_{75}}\Big), \qquad \Delta^2 y_i = y_{i+1} - 2y_i + y_{i-1}$$
  Lấy tứ phân vị dưới $75\%$ của $|\Delta^2 y|$ tránh để các đỉnh hẹp thật của polyme làm phồng $\hat{\sigma}_{\text{instr}}$. Tỉ số tín hiệu trên nhiễu thô:
  $$\text{SNR}_{\text{raw}} = \frac{Q_{99{,}5}(y_M) - Q_{5}(y_M)}{\max(\hat{\sigma}_{\text{instr}}, 10^{-7})}$$
- **Điều kiện từ chối (`ABSTAIN_BAD_MEASUREMENT`):** tồn tại giá trị không hữu hạn trong $M$; tỉ lệ kênh hợp lệ $|M|/p < 0{,}65$; tỉ lệ điểm bão hòa ($y_i > 3{,}2\text{ AU}$) vượt $2\%$; độ chênh đỉnh $< 10^{-3}\text{ AU}$ (chưa ép mẫu lên tinh thể ATR); hoặc $\text{SNR}_{\text{raw}} < 25$.
- **Đầu vào / Đầu ra:** Phổ thô $(\boldsymbol{\nu}, \mathbf{y}, \text{modality})$ $\rightarrow$ `QualityReport(passed, raw_snr, sigma_noise_est, saturation_fraction, valid_fraction, diagnostic_codes)`.

### 1.1. Tầng 1 — Weighted Shift-Aware IRLS-EMSC (Tách vật lý quang học khỏi hóa học)

- **Mô hình vật lý:** Một phổ ATR-FTIR đo được của lô mới chịu biến thiên lực ép (hệ số nhân $b$), độ sâu xuyên thấu tỉ lệ $1/\nu$ theo định luật Harrick (hệ số nghiêng $c$), dịch hiệu chuẩn số sóng toàn cục $\delta \in [-\delta_{\max}, +\delta_{\max}]$, và nền trôi bậc thấp $a_0 + a_1 u + a_2 u^2$ với $u(\nu) \in [-1, 1]$ chuẩn hóa trên toàn dải:
  $$y(\nu) = b\,\mu_{\text{ref}}(\nu + \delta) + c\left(\frac{1000}{\nu} - 1\right)\mu_{\text{ref}}(\nu + \delta) + a_0 + a_1 u(\nu) + [a_2 u(\nu)^2] + \varepsilon(\nu)$$
  Trong đó đa thức nền bị giới hạn chặt theo bằng chứng thực nghiệm của Solheim et al. (2022): bậc $d \le 2$ trên toàn dải MIR ($4000\text{–}500\text{ cm}^{-1}$) và $d \le 1$ nếu chỉ xét vùng dấu vân tay ($\le 1500\text{ cm}^{-1}$), nhằm tránh việc đa thức hấp thụ mất đỉnh rộng của dị vật [cite: 1147(63,117)].
- **Ràng buộc vật lý:**
  $$b > 0, \qquad \frac{|c|}{b} \le 0{,}15, \qquad |\delta| \le 2{,}0\text{ cm}^{-1}$$
  Ở bước suy luận, nếu $\hat{b} \notin [0{,}30,\, 3{,}00]$, mẫu bị từ chối ở Cổng Chất lượng (`QC_ATR_CONTACT_OUT_OF_RANGE`, yêu cầu ép lại mẫu ATR).
- **Trọng số vật lý cơ sở + Huber IRLS bất đối xứng:**
  - Trọng số tĩnh $w_0(\nu) = 0$ ngoài $M$; $w_0(\nu) = 0{,}25$ trên cánh kim cương $2235\text{–}2295\text{ cm}^{-1}$; $w_0(\nu) = 1{,}5$ trên vùng ít hấp thụ hóa học ($\mu_{\text{ref}} \le Q_{30}(\mu_{\text{ref}})$) để neo chặt đường nền mà không đè đỉnh chính [cite: 1147(51,64)].
  - Sau khi tìm $\hat{\delta}$ bằng lưới thô-đến-mịn ($1{,}0 \rightarrow 0{,}2\text{ cm}^{-1}$), chạy 3 vòng **IRLS Huber** ($c_H = 2{,}5$) kèm giảm trọng số thêm $0{,}25\times$ cho mọi phần dư dương cục bộ $e_i > 3\,\hat{s}_{\text{MAD}}$. Bước bất đối xứng này ngăn tuyệt đối một đỉnh dị vật $0{,}5\text{–}2\%$ kéo lệch $b$ hoặc nâng đường nền tự xóa mình.
- **Biến đổi chuẩn hóa về hệ tọa độ quy chiếu:**
  $$x(\nu) = \mathcal{S}_{-\hat{\delta}}\!\left[\frac{y(\nu) - \hat{a}_0 - \hat{a}_1 u(\nu) - [\hat{a}_2 u(\nu)^2] - \hat{c}\left(\frac{1000}{\nu}-1\right)\mu_{\text{ref}}(\nu+\hat{\delta})}{\hat{b}}\right]$$
  với $\mathcal{S}_{-\hat{\delta}}$ là phép dịch ngược tuyến tính về lưới $\mu_{\text{ref}}$.
- **Giả thiết & Chế độ thất bại:** Giả thiết dị vật chiếm tỉ phần diện tích nhỏ ($\le 5\%$) và có đỉnh khu trú hơn bậc nền đa thức $d \le 2$; thất bại nếu toàn phổ đổi sang vật liệu khác hẳn (khi đó $\hat{b}$ hoặc Kênh 1 DD-SIMCA sẽ bắt ngay) hoặc dịch số sóng cục bộ khác chiều giữa hai băng của cùng một phân tử (được xử lý tiếp ở Tầng 2 và bộ lọc lưỡng cực Tầng 3).
- **Đầu vào / Đầu ra:** $(\mathbf{y}, \boldsymbol{\mu}_{\text{ref}}, M, M_{\text{wing}}, \text{modality})$ $\rightarrow$ `EMSCResult(corrected x, scale_b, tilt_c, shift_cm1, poly_coeffs, emsc_weights)`.

### 1.2. Tầng 2 — Bounded Ridge-EPO / Shrinkage Subspace + Bản đồ $\sigma_{\text{loc}}$ & $\rho(\nu)$

- **Tâm bền vững:** Dùng trung vị không gian Weiszfeld (geometric $L_1$ median) trên tập phổ OK đã qua EMSC:
  $$\hat{\boldsymbol{\mu}} = \arg\min_{\boldsymbol{\mu}} \sum_{i=1}^{n} \|\mathbf{x}_i - \boldsymbol{\mu}\|_2$$
  chịu được điểm bất thường tốt hơn trung bình số học.
- **Không gian con biến thiên lô bị chặn & co rút Ridge:** Phân rã SVD trên ma trận đã trừ tâm $\mathbf{X}_c = \mathbf{X}_{\text{EMSC}} - \mathbf{1}\hat{\boldsymbol{\mu}}^\top$ (zero trên $\bar{M}$) lấy $k$ thành phần chính trực chuẩn $\mathbf{P} \in \mathbb{R}^{k \times p}$ cùng giá trị riêng $\lambda_1 \ge \dots \ge \lambda_k$, với $k \le k_{\max}(n) \le 3$ được chọn bằng Procrustes/Group-LOO CV để tránh nuốt tín hiệu dị vật như đã chứng minh trong EPO cho polyme/dệt [cite: 1220(12,15)] và DD-SIMCA cỡ mẫu nhỏ [cite: 1238(108)].
  - Hệ số co rút Ridge mềm hóa ranh giới hạng $k$ và chống bùng nổ phương sai ở giá trị riêng nhỏ:
    $$\lambda_0 = \max\!\big(0{,}08 \cdot \overline{\lambda}_{\text{all}},\; 10^{-7}\big), \qquad w_j = \frac{\lambda_j}{\lambda_j + \lambda_0} \in (0, 1)$$
  - Điểm chiếu bị giới hạn hộp vật lý (ngăn một dị vật trùng một phần hướng chất độn ngoại suy vô hạn ra ngoài miền lô chuẩn):
    $$t_j^{\text{raw}} = \mathbf{p}_j^\top (\mathbf{x} - \hat{\boldsymbol{\mu}}), \qquad \tilde{t}_j = \operatorname{clip}\!\big(w_j t_j^{\text{raw}},\; -\tau_j,\; +\tau_j\big)$$
    $$\tau_j = \max\!\Big(3{,}2\,w_j\sqrt{\lambda_j + \lambda_0},\; 1{,}35 \max_{i=1..n} |w_j t_{ij}^{\text{raw}}|\Big)$$
  - Phần dư **giữ dấu** (bắt buộc giữ dấu âm để Tầng 3 phát hiện đạo hàm lưỡng cực!):
    $$\mathbf{r} = \mathbf{x} - \hat{\boldsymbol{\mu}} - \mathbf{P}^\top \tilde{\mathbf{t}}$$
- **Hai khoảng cách toàn cục DD-SIMCA [cite: 1238(111)]:**
  $$q = \|\mathbf{r}_M\|_2^2 \quad (\text{SPE}), \qquad h = \sum_{j=1}^{k} \frac{(t_j^{\text{raw}})^2}{\lambda_j + \lambda_0} \quad (\text{regularized } T^2), \qquad f = N_q \frac{q}{q_0} + N_h \frac{h}{h_0}$$
- **Bản đồ phương sai cục bộ Empirical Bayes $\sigma_{\text{loc}}(\nu)$ (tính hoàn toàn Out-of-Fold):** Từ các phần dư ngoài-tập $\mathbf{r}_{\text{OOF}}^{(i)}$ (mỗi lô bỏ trọn ra ngoài khi huấn luyện $\mathbf{P}^{(-g)}$), tính phương sai thực nghiệm $s_{\text{OOF}}^2(\nu)$, làm mượt nhẹ bằng nhân 5 điểm $(0{,}15; 0{,}20; 0{,}30; 0{,}20; 0{,}15)$ thành $\tilde{s}^2(\nu)$, rồi co rút Empirical Bayes về sàn nhiễu:
  $$\sigma_{\text{loc}}^2(\nu) = \frac{\text{df}_{\text{OOF}}\,\tilde{s}^2(\nu) + \nu_0\,\sigma_{\text{floor}}^2}{\text{df}_{\text{OOF}} + \nu_0}, \qquad \sigma_{\text{floor}}^2 = \max\!\big(\hat{\sigma}_{\text{instr,EMSC}}^2,\; 0{,}40\,\operatorname{median}_{\nu\in M}\tilde{s}^2(\nu),\; 10^{-8}\big)$$
  với bậc tự do hiệu dụng $\nu_{\text{eff}} = \text{df}_{\text{OOF}} + \nu_0$ ($\nu_0 = 4{,}0$). Cách co rút này tránh hiện tượng "đỉnh giả ở kênh có $s_{\text{OOF}} \approx 0$ ngẫu nhiên" khi $n$ nhỏ.
- **Bản đồ bảo toàn tín hiệu $\rho(\nu)$ & Giới hạn phát hiện cục bộ $\text{LOD}_{\text{loc}}(\nu)$:** Với xung thử Gauss chuẩn $g_{\nu_0}$ (FWHM $= 16\text{ cm}^{-1}$), năng lượng còn sót lại sau phép chiếu Ridge $\mathbf{R}_{\text{ridge}} = \mathbf{I} - \sum_{j=1}^k w_j \mathbf{p}_j \mathbf{p}_j^\top$ được tính vector hóa bằng tích chập 1D:
  $$\rho(\nu_0) = 1 - \frac{\sum_{j=1}^k (2w_j - w_j^2)\,\big(\mathbf{p}_j^\top g_{\nu_0}\big)^2}{\|g_{\nu_0}\|_2^2} \in [0{,}05,\, 1]$$
  $$\text{LOD}_{\text{loc}}(\nu_0)\;[\%] = 100 \cdot \frac{Z_{\text{crit}}}{\sqrt{\rho(\nu_0)}\,\sqrt{\sum_\nu g_{\nu_0}^2(\nu)/\sigma_{\text{loc}}^2(\nu)}\;\cdot\;\max_{\nu\in M}\hat{\mu}(\nu)}$$
  Mọi dải có $\rho(\nu) < 0{,}35$ hoặc $\text{LOD}_{\text{loc}}(\nu) > 2{,}0\%$ được gắn nhãn tường minh `LOT_VARIANCE_MASKED` (ví dụ dải Si–O $1012\text{ cm}^{-1}$ trên nền `PP_TALC20` biến thiên $\pm 3\%$ talc), giúp hệ thống không bao giờ tuyên bố "sạch hoàn toàn" ở vùng bị nền che khuất.
- **Đầu vào / Đầu ra:** $(\mathbf{x}, \text{Envelope})$ $\rightarrow$ phần dư có dấu $\mathbf{r}$, $(q, h, f)$, cờ `clipped`, bản đồ $\rho(\nu)$ và $\text{LOD}_{\text{loc}}(\nu)$.

### 1.3. Tầng 3 — Bipolar-Aware Multi-Scale Matched-Filter GLRT (Quét đỉnh vi lượng đơn cực)

- **Nguyên lý vật lý (Beer–Lambert đơn cực vs. đạo hàm lưỡng cực):** Một dị vật mới thêm vào nền chỉ tạo **độ hấp thụ dương thuần** ($\Delta A(\nu) \ge 0$, rộng $10\text{–}40\text{ cm}^{-1}$), trong khi biến thiên độ kết tinh hoặc dịch chuyển băng cục bộ quanh sườn dốc của đỉnh nền tạo cặp phần dư **lưỡng cực** (một thùy dương đi liền một thùy âm sâu đối xứng cạnh nhau) [cite: 1215(2,4)].
- **Thống kê lọc khớp đa thang đo (whitened matched-filter GLRT):** Trên phần dư dương $r_+(\nu) = \max(r(\nu), 0)$ và trọng số $w_\sigma(\nu) = \mathbb{I}(\nu \in M)/\sigma_{\text{loc}}^2(\nu)$, quét 3 thang đo độ rộng $\mathcal{W} = \{10, 20, 38\}\text{ cm}^{-1}$ (ứng với đỉnh sắc Si–$\text{CH}_3$/rocking, đỉnh ester/carbonyl trung bình, và đỉnh Si–O–Si/amide rộng):
  $$Z_w(\nu_0) = \frac{\sum_{\nu \in M} g_w(\nu - \nu_0)\,r_+(\nu)/\sigma_{\text{loc}}^2(\nu)}{\sqrt{\sum_{\nu \in M} g_w(\nu - \nu_0)^2/\sigma_{\text{loc}}^2(\nu)}}, \qquad Z_{\text{best}}(\nu_0) = \max_{w \in \mathcal{W}} Z_w(\nu_0)$$
- **Quy tắc Phủ quyết Đạo hàm Lưỡng cực (Bipolar Derivative Veto):** Với mỗi cực đại cục bộ $(\nu_c, w^*, Z_c)$ trên $Z_{\text{best}}$ (khoảng cách tối thiểu $28\text{ cm}^{-1}$ giữa hai đỉnh):
  1. Kiểm tra lân cận $\mathcal{N}_c = \{\nu \in M : |\nu - \nu_c| \le 1{,}5\,w^*\}$ trên phần dư **có dấu** $r(\nu)$:
     $$R_{\text{bip}}(\nu_c) = \frac{\big|\min\big(0,\; \min_{\nu \in \mathcal{N}_c} r(\nu)\big)\big|}{\max(r_+(\nu_c),\, 10^{-9})}$$
  2. Kiểm tra xem $\nu_c$ có nằm trên sườn dốc mạnh của đỉnh nền hay không: $\max_{\nu \in \mathcal{N}_c} |\frac{d\hat{\mu}}{d\nu}| \ge Q_{70}(|\frac{d\hat{\mu}}{d\nu}|_M)$.
  3. Nếu **đồng thời** $R_{\text{bip}}(\nu_c) > 0{,}55$ **và** nằm trên sườn dốc nền, đỉnh đó bị gắn nhãn `CRYSTALLINITY_OR_BANDSHIFT_DRIFT` (bị phủ quyết khỏi tín hiệu dị vật đơn cực, nhưng vẫn ghi lại đầy đủ trong `vetoed_bipolar_peaks` để kiểm toán và vẫn có thể kích hoạt Kênh 1 DD-SIMCA nếu trôi tổng thể quá giới hạn).
- **Đầu ra Tầng 3:** $Z_{\max}^{\text{uni}} = \max_{\nu \notin \text{vetoed}} Z_{\text{best}}(\nu)$, danh sách tối đa 8 đỉnh dị vật (`wavenumber_cm1`, `glrt_z`, `matched_fwhm_cm1`, `bipolar_ratio`, `signal_retention_rho`, `est_area_pct`, gợi ý nhóm chức), danh sách đỉnh lưỡng cực bị phủ quyết.

---

## 2. Thuật toán, mã giả chi tiết & mã tham chiếu NumPy thuần

Toàn bộ mã tham chiếu NumPy thuần (không dùng SciPy, tích hợp sẵn hàm đặc biệt chính xác `gammainc`, `betainc`, `chi2_ppf`, `f_ppf`, `student_t_ppf_upper` bằng chuỗi liên phân số Lentz + chia đôi đơn điệu để sẵn sàng biên dịch sang C11/WASM) được lưu đầy đủ tại:
`destination3_trace_qc/scripts/three_stage_detector.py` (1.781 dòng, tương thích trực tiếp với `spectra_axiom.opus_io.Spectrum` qua hàm `SpectrumInput.from_spectra_axiom`).

### 2.1. Mã giả thuật toán Huấn luyện & Hiệu chỉnh (`calibrate_golden_lot_envelope`)

```text
ALGORITHM CalibrateGoldenLotEnvelope(ok_spectra, material_name, cfg):
  1. Gom nhóm phổ theo lot_id thành n_lots lô độc lập (không để bản lặp cùng lô rò rỉ qua fold).
  2. Nếu n_lots < 5:
       TRẢ VỀ GoldenLotEnvelopeV3(regime = "ABSTAIN_INSUFFICIENT_LOTS").
  3. Tạo lưới số sóng chung wn_grid (bước 2 cm^-1) và mặt nạ quang học (CO2, kim cương ATR, far-IR).
  4. TẦNG 0: Nội suy và chạy check_measurement_quality trên từng phổ; loại phổ hỏng.
     Cập nhật n_lots; nếu n_lots < 5 -> TRẢ VỀ "ABSTAIN_INSUFFICIENT_LOTS".
  5. TẦNG 1 (2 lượt EMSC):
     - Lượt 1: chuẩn hóa sơ bộ theo Q95 -> tính trung vị không gian mu_raw_ref -> chạy fit_weighted_emsc.
     - Lượt 2: cập nhật mu_raw_ref = spatial_median(X_emsc) -> chạy lại fit_weighted_emsc cho tất cả phổ.
     - Quy đổi nhiễu thiết bị về đơn vị EMSC: sigma_instr_emsc = median(sigma_i / b_i).
  6. TẦNG 2 (Chọn hạng k bằng Group-LOO / PCV):
     - k_max = 1 (n=5..7), 2 (n=8..11), 3 (n>=12).
     - Với k = 1..k_max: tính Q_OOF theo từng nhóm lot_id, ước lượng Nq bền vững.
     - Tăng k chỉ khi median(Q_OOF) giảm >= 12% VÀ không có bước nhảy Nq >= max(2.2*Nq_prev, Nq_prev+6).
     - Khớp không gian con toàn cục full_sub(mu_emsc, P_sub, eigvals, ridge_shrink, score_box_tau) với k_opt.
  7. OUTER GROUP-LOO:
     - Với mỗi lô g = 1..n_lots: khớp sub_g trên (n_lots - 1) lô còn lại -> thu (oof_q, oof_h, oof_res) cho lô g.
     - Tính sigma_loc_full và nu_loc_eff = df_oof + 4.0 từ toàn bộ oof_res (dùng cho suy luận tương lai).
  8. TRUE NESTED GROUP-LOO CHO Z_max (KHÔNG RÒ RỈ VÀO sigma_loc):
     - Với mỗi lô g = 1..n_lots:
         Tính sigma_loc^{(-g)} CHỈ TỪ oof_res của (n_lots - 1) lô khác g.
         Quét bipolar_aware_glrt_scan(oof_res[g], mu^{(-g)}, sigma_loc^{(-g)}) -> oof_z[g].
  9. HIỆU CHỈNH NGƯỠNG FWER 2 KÊNH (alpha_1 = 0.005, alpha_2 = 0.015):
     - Kênh 1 (DD-SIMCA): ước lượng bền vững (q0, Nq), (h0, Nh), Nf = Nq + Nh.
       Tính f_crit_chi2 = Chi2^{-1}(1 - 0.005, Nf); f_crit_f = Nf * F^{-1}(1 - 0.005, Nf, max(n_lots-k-1, 2)).
       f_scale = clip(f_crit_f / f_crit_chi2, 1.0, 2.2); f_limit = f_crit_chi2 * f_scale.
     - Kênh 2 (GLRT): M_eff = sum_{w in {10,20,38}} L_valid / (1.8 * w).
       z_theory = T^{-1}_{nu_eff}(1 - 0.015 / M_eff); z_med_theory = T^{-1}_{nu_eff}(1 - ln(2)/M_eff).
       glrt_oof_scale = max(1.0, median(oof_z) / z_med_theory); glrt_limit = max(z_theory * glrt_oof_scale, 4.8).
 10. CỔNG PHÁT HIỆN NHIỄM BẨN TẬP HUẤN LUYỆN (gamma = 0.01):
     - f_out = Chi2^{-1}((1 - 0.01)^(1/n_lots), Nf) * f_scale; z_out = 1.45 * glrt_limit.
     - Nếu tồn tại phổ huấn luyện có oof_f > f_out HOẶC oof_z > z_out (và không có cờ ghi đè):
         TRẢ VỀ "ABSTAIN_POISONED_ENVELOPE" kèm danh sách mẫu nghi nhiễm.
 11. Tính bản đồ bảo toàn tín hiệu rho(nu), LOD_loc(nu) và danh sách masked_windows_cm1.
 12. Gán chế độ: PROVISIONAL_LOW_N (5 <= n_lots <= 11) hoặc CALIBRATED_TARGET_FPR_2PCT (n_lots >= 12).
```

### 2.2. Mã giả thuật toán Suy luận Thời gian thực (`evaluate_spectrum`, mục tiêu $< 50\text{ ms}$)

```text
ALGORITHM EvaluateSpectrum(spec, env):
  1. Nếu env.regime là ABSTAIN_INSUFFICIENT_LOTS hoặc ABSTAIN_POISONED_ENVELOPE:
       TRẢ VỀ verdict = env.regime.
  2. TẦNG 0: Nội suy spec lên env.wn_grid; chạy check_measurement_quality.
     Nếu không đạt -> TRẢ VỀ "ABSTAIN_BAD_MEASUREMENT".
  3. TẦNG 1: Chạy fit_weighted_emsc(y, env.mu_raw_ref).
     Nếu scale_b < 0.30 hoặc scale_b > 3.00 -> TRẢ VỀ "ABSTAIN_BAD_MEASUREMENT" (QC_ATR_CONTACT_OUT_OF_RANGE).
  4. TẦNG 2: Chiếu x_emsc vào không gian con bị chặn Ridge (P_sub, ridge_shrink, score_box_tau)
     -> thu phần dư có dấu r, q_spe, h_t2, ddsimca_f.
  5. TẦNG 3: Quét bipolar_aware_glrt_scan(r, env.mu_emsc, env.sigma_loc, env.signal_retention_rho)
     -> thu max_glrt_z (đơn cực), accepted_peaks, vetoed_bipolar_peaks.
  6. RA QUYẾT ĐỊNH 2 KÊNH:
     - fail = (ddsimca_f > env.f_limit) OR (max_glrt_z > env.glrt_limit và có >= 1 đỉnh không bị phủ quyết).
     - warn = (không fail) AND (ddsimca_f > 0.85 * env.f_limit OR max_glrt_z > 0.85 * env.glrt_limit).
     - Nếu fail -> "FAIL_OUT_OF_SPEC".
     - Nếu warn -> "INCONCLUSIVE_REVIEW_REQUIRED" (khi n <= 11) hoặc "WARNING" (khi n >= 12).
     - Ngược lại -> "PASS_WITH_MASKED_ZONES" (nếu có env.masked_windows_cm1) hoặc "PASS".
```

---

## 3. Bảng chọn tham số & Giá trị mặc định có cơ sở vật lý – thống kê

| Tham số (tên trong `DetectorConfig`) | Mặc định | Miền/Đơn vị | Cơ sở vật lý – thống kê & Tài liệu |
|---|---|---|---|
| `grid_min/max/step_cm1` | `450 / 3760 / 2.0` | $\text{cm}^{-1}$ | Chuẩn máy ATR-FTIR công nghiệp ($4\text{ cm}^{-1}$ phân giải quang học, lấy mẫu $2\text{ cm}^{-1}$); tránh nhiễu mép $400\text{ cm}^{-1}$ và hơi nước $>3760\text{ cm}^{-1}$. |
| `CO2_MASK_RANGE` / `DIAMOND_CORE` / `WING` | `2295–2395` / `1900–2235` / `2235–2295` ($w=0{,}25$) | $\text{cm}^{-1}$ | Khớp `opus_io.py` (ADR-0001); loại hấp thụ $\text{CO}_2$ khí quyển và vùng hấp thụ 2-phonon tinh thể kim cương. |
| `min_raw_snr` / `max_saturation_abs` | `25.0` / `3.2` ($\le 2\%$) | không thứ nguyên / AU | Dưới $\text{SNR}=25$, đỉnh $1\%$ nằm dưới $0{,}25\sigma$, bất khả thi về mặt thông tin; $>3{,}2\text{ AU}$ phi tuyến nặng do ánh sáng tạp. |
| `min_atr_scale_b` / `max_atr_scale_b` | `0.30` / `3.00` | tỉ số | Lệch $>3\times$ cường độ chuẩn báo hiệu mất tiếp xúc tinh thể ATR hoặc nhầm vật liệu nền. |
| `emsc_poly_degree_full` / `_fingerprint` | `2` / `1` | bậc đa thức | Tuân thủ trực tiếp khuyến nghị của Solheim et al. (2022) tránh hấp thụ đỉnh rộng của thành phần vi lượng [cite: 1147(63,117)]. |
| `emsc_max_shift_cm1` | `2.0` (bước $1{,}0 \rightarrow 0{,}2$) | $\text{cm}^{-1}$ | Trôi hiệu chuẩn bước sóng laser He–Ne và dịch nhiệt độ ATR thường $\le 1{,}5\text{ cm}^{-1}$; chặn tại $2{,}0$ ngăn dịch cưỡng bức đỉnh lạ khớp vào đỉnh nền. |
| `emsc_max_atr_tilt_ratio` | `0.15` | $|c|/b$ | Giới hạn vật lý theo biến thiên chiết suất và góc tới tinh thể ATR (định luật Harrick). |
| `emsc_huber_c` / `emsc_irls_iters` | `2.5` / `3` (+ giảm $0{,}25\times$ đỉnh dương $>3\sigma$) | chuẩn MAD / vòng | Bảo toàn hiệu suất gần OLS trên nền sạch trong khi chặn hoàn toàn đỉnh dị vật $0{,}5\text{–}2\%$ kéo lệch nền. |
| `max_components_hard` ($k_{\max}$) | `1` ($n=5\text{–}7$), `2` ($n=8\text{–}11$), `3` ($n\ge 12$) | số mode | 3 nguồn biến thiên chính của nhựa công nghiệp (kết tinh, ẩm, chất độn); phù hợp EPO công nghiệp ($n_{\text{pc}}=2\text{–}3$) [cite: 1220(12)] và DD-SIMCA cỡ mẫu nhỏ [cite: 1238(108)]. |
| `ridge_eig_ratio` ($\lambda_0$) | `0.08 * mean(eigvals)` | tỉ số phương sai | Co rút mềm các thành phần thứ yếu bị nhiễu ở $n$ nhỏ, tránh cắt cứng gây nhảy vọt phương sai chiếu. |
| `score_box_sigma_mult` ($\tau_j$) | $\max(3{,}2\sigma_j^{\text{eff}}, 1{,}35\max_{\text{train}}|t_j|)$ | tọa độ điểm | Cho phép dao động hợp lệ $3{,}2\sigma$ dọc trục lô chuẩn nhưng chặn ngoại suy vô hạn khi gặp dị vật lớn. |
| `eb_prior_df` ($\nu_0$) | `4.0` | bậc tự do giả | Ổn định mẫu số $\sigma_{\text{loc}}(\nu)$ ở $n=5\text{–}10$ mà không xóa mất đỉnh phương sai thực của vùng kết tinh/chất độn khi $n=15\text{–}20$. |
| `retention_mask_threshold` / `lod_mask_threshold_pct` | `0.35` / `2.0` | $\rho \in [0,1]$ / % | Nếu phép chiếu lô nuốt $>65\%$ năng lượng đỉnh thử hoặc $\text{LOD}_{\text{loc}} > 2\%$, phải báo vùng bị che thay vì khẳng định sạch. |
| `glrt_fwhms_cm1` | `(10.0, 20.0, 38.0)` | $\text{cm}^{-1}$ | Phủ 3 lớp băng đặc trưng: sắc (Si–$\text{CH}_3$, $\text{CH}_2$ rock), trung bình (ester/phthalate C=O, stearate), rộng (Si–O–Si, C–O–C). |
| `bipolar_veto_ratio` / `bipolar_slope_quantile` | `0.55` / `Q70` | tỉ số biên độ / phân vị dốc | Cặp đạo hàm dịch đỉnh tạo thùy âm $\sim 0{,}6\text{–}1{,}0\times$ thùy dương ngay trên sườn dốc nền; dị vật đơn cực có tỷ số $\approx 0$ hoặc nằm ở vùng nền phẳng. |
| `alpha_global_ddsimca` / `alpha_local_glrt` | `0.005` / `0.015` | xác suất FWER | Tổng chặn trên Bonferroni $\alpha_1 + \alpha_2 = 0{,}020$; dành $75\%$ ngân sách cho GLRT vì dị vật $0{,}5\text{–}2\%$ là tín hiệu cục bộ. |
| `training_outlier_gamma` | `0.01` | xác suất loại mẫu bẩn | Công thức chuẩn DD-SIMCA $(1-\gamma)^{1/n}$ [cite: 1238(115)] để phát hiện lô huấn luyện bị nhiễm bẩn trước khi dựng bao. |
| `rice_corr_factor` ($c_0$) | `1.8` | hệ số tương quan cửa sổ | Ước lượng số cửa sổ độc lập hiệu dụng $M_{\text{eff}} = \sum_w L_{\text{valid}}/(1{,}8w)$ theo lý thuyết vượt mức Rice; sẽ hiệu chuẩn tinh lại khi có phổ thật. |

---

## 4. Quy trình hiệu chỉnh ngưỡng cỡ mẫu nhỏ ($n = 5\text{–}20$), 3 chế độ cỡ mẫu & Cổng tự từ chối

### 4.1. Tại sao phải dùng Nested Group-LOO + Phân bổ FWER 2 kênh bán-tham số?

1. **Giới hạn toán học của Conformal phi tham số thuần ở $n \le 20$:** Với bất kỳ bộ hiệu chuẩn conformal trao đổi được nào trên $n$ mẫu hiệu chuẩn, giá trị $p$-value nhỏ nhất đạt được là $1/(n+1)$. Tại $n = 20$, $1/21 = 4{,}76\% > 2\%$, nên để ép $\text{FPR} \le 2\%$ phân vị lấy sẽ bằng $+\infty$ (không bao giờ phát hiện được dị vật) [cite: 1222(120), 1223(124)]. Vì vậy ở dải $n = 5\text{–}20$ bắt buộc dùng **hiệu chỉnh bán-tham số ngoài-tập (OOF) có hiệu chỉnh đuôi cỡ mẫu nhỏ**, và chỉ chuyển sang lớp bọc Conformal phi tham số [cite: 1222(121)] khi nhà máy tích lũy đủ $n \ge 50$ lô OK.
2. **Sửa triệt để lỗi rò rỉ dữ liệu của `golden_lot.py` v1.2.0:** Trong phiên bản cũ, độ lệch chuẩn cục bộ `sigma_loc` được tính trên toàn bộ $n$ phần dư trước khi chấm $Z_{\max}$ của chính mẫu đó (non-nested), làm ngưỡng bị nén thấp giả tạo và tăng báo giả thực tế. Thiết kế mới bắt buộc dùng **Group-LOO theo `lot_id`** (tránh rò rỉ bản đo lặp cùng lô) và **Nested Group-LOO** cho $\sigma_{\text{loc}}^{(-g)}$: khi chấm `oof_z` của lô $g$, cả không gian con $\mathbf{P}^{(-g)}$ lẫn mẫu số phương sai $\sigma_{\text{loc}}^{(-g)}$ đều loại hoàn toàn lô $g$.
3. **Ngân sách FWER 2 kênh ($\alpha_1 + \alpha_2 = 0{,}020$):**
   - **Kênh 1 (DD-SIMCA toàn cục, $\alpha_1 = 0{,}005$):** Ước lượng bền vững $(q_0, N_q)$ và $(h_0, N_h)$ từ `oof_q`, `oof_h` theo Kucheryavskiy et al. (2024) [cite: 1238(111,92)], sau đó nhân hệ số hiệu chỉnh đuôi dự báo cỡ mẫu nhỏ:
     $$f_{\text{limit}} = \chi^2_{1-\alpha_1}(N_f) \cdot \operatorname{clip}\!\left(\frac{N_f\,F_{1-\alpha_1}(N_f,\, \max(n_{\text{lots}} - k - 1,\, 2))}{\chi^2_{1-\alpha_1}(N_f)},\; 1{,}0,\; 2{,}2\right)$$
     Hệ số này tự động rộng hơn khi $n = 5\text{–}10$ (do bất định của mẫu số $q_0, h_0$) và hội tụ trơn về chuẩn $\chi^2$ khi $n$ tăng.
   - **Kênh 2 (GLRT cực trị cục bộ, $\alpha_2 = 0{,}015$):** Với bậc tự do hiệu dụng $\nu_{\text{eff}} = (n_{\text{spec}} - 1) + \nu_0$ và $M_{\text{eff}} = \sum_{w \in \{10,20,38\}} L_{\text{valid}}/(1{,}8w)$, tính ngưỡng lý thuyết $Z_{\text{theory}} = T_{\nu_{\text{eff}}}^{-1}(1 - \alpha_2 / M_{\text{eff}})$ và hiệu chỉnh chống tương quan nhiễu màu theo trung vị cực đại ngoài-tập:
     $$Z_{\text{limit}} = \max\!\left(Z_{\text{theory}} \cdot \max\!\Big(1{,}0,\; \frac{\operatorname{median}(\text{oof\_z})}{Z_{\text{med,theory}}}\Big),\; 4{,}8\right)$$

### 4.2. Quy tắc rõ ràng cho 3 chế độ cỡ mẫu & Toàn bộ Cổng tự từ chối Popperian

| Chế độ / Cổng | Điều kiện kích hoạt chính xác | Giới hạn hạng $k$ | Phán quyết cho phép | Hành động bắt buộc |
|---|---|---|---|---|
| **Cổng 1 — Thiếu lô chuẩn** | $n_{\text{lots}} < 5$ (trước hoặc sau lọc Tầng 0) | Không dựng ($k=0$) | `ABSTAIN_INSUFFICIENT_LOTS` | Từ chối dựng bao thống kê; không được tự bịa ngưỡng. Chỉ cho phép trừ phổ định tính có cảnh báo rõ. |
| **Cổng 2 — Tập huấn luyện bẩn** | $\exists i \in \text{OK}: f_{\text{OOF},i} > f_{\text{out}}(\gamma=0{,}01)$ hoặc $Z_{\text{OOF},i} > 1{,}45\,Z_{\text{limit}}$ | Khóa dựng bao | `ABSTAIN_POISONED_ENVELOPE` | Liệt kê đích danh `sample_name` và `lot_id` nghi nhiễm bẩn để kỹ sư QC loại bỏ trước khi dựng lại. |
| **Cổng 3 — Phổ đo hỏng (Tầng 0/1)** | $\text{SNR}_{\text{raw}} < 25$, bão hòa $>2\%$, kênh hợp lệ $<65\%$, hoặc $b_{\text{EMSC}} \notin [0{,}30,\, 3{,}00]$ | — | `ABSTAIN_BAD_MEASUREMENT` | Yêu cầu vệ sinh tinh thể ATR, ép lại mẫu hoặc kiểm tra máy; không chấm PASS/FAIL. |
| **Chế độ 2 — Bao tạm thời (`PROVISIONAL_LOW_N`)** | $5 \le n_{\text{lots}} \le 11$ và qua Cổng 2 | $k \le 1$ ($n=5\text{–}7$), $k \le 2$ ($n=8\text{–}11$) | `PASS`, `PASS_WITH_MASKED_ZONES`, `INCONCLUSIVE_REVIEW_REQUIRED` (vùng $0{,}85\text{–}1{,}00$ ngưỡng), `FAIL_OUT_OF_SPEC` | Luôn gắn nhãn `PROVISIONAL_LOW_N`; công bố rõ chưa đủ cỡ mẫu kiểm chứng phi tham số đuôi $2\%$; khuyến nghị bổ sung tới $\ge 12\text{–}15$ lô. |
| **Chế độ 3 — Bao hiệu chuẩn đầy đủ (`CALIBRATED_TARGET_FPR_2PCT`)** | $12 \le n_{\text{lots}} \le 20$ và qua Cổng 2 | $k \le 3$ (chọn qua Group-LOO/PCV + chống nhảy $N_q$) | `PASS`, `PASS_WITH_MASKED_ZONES`, `WARNING`, `FAIL_OUT_OF_SPEC` | Cho phép vận hành kiểm soát $\text{FPR} \le 2\%$ mục tiêu; vẫn gắn cờ `LOT_VARIANCE_MASKED` nếu tồn tại cửa sổ $\rho < 0{,}35$ hoặc $\text{LOD}_{\text{loc}} > 2\%$, và `BLIND_ZONE_PRESENT` cho vùng kim cương/$\text{CO}_2$. |

```mermaid
flowchart TD
    Q1{"n_lots >= 5?"} -- "Không" --> A1["ABSTAIN_INSUFFICIENT_LOTS"]
    Q1 -- "Có" --> Q2{"Tập huấn luyện sạch?<br/>(Cổng ngoại lai γ=0.01)"}
    Q2 -- "Có mẫu nghi bẩn" --> A2["ABSTAIN_POISONED_ENVELOPE"]
    Q2 -- "Sạch" --> Q3{"Phổ đầu vào đạt Tầng 0<br/>& b ∈ [0.30, 3.00]?"}
    Q3 -- "Không" --> A3["ABSTAIN_BAD_MEASUREMENT"]
    Q3 -- "Có" --> Q4{"f > f_limit HOẶC<br/>Z_uni > Z_limit?"}
    Q4 -- "Có" --> F1["FAIL_OUT_OF_SPEC<br/>(Kèm đỉnh & nhóm chức)"]
    Q4 -- "Không" --> Q5{"Vùng xám 0.85–1.00<br/>ngưỡng?"}
    Q5 -- "Có & n <= 11" --> W1["INCONCLUSIVE_REVIEW_REQUIRED"]
    Q5 -- "Có & n >= 12" --> W2["WARNING"]
    Q5 -- "Không" --> Q6{"Có vùng ρ < 0.35<br/>hoặc LOD > 2%?"}
    Q6 -- "Có" --> P1["PASS_WITH_MASKED_ZONES"]
    Q6 -- "Không" --> P2["PASS"]
%% caption: Figure 2: Cây quyết định đầy đủ thể hiện 3 chế độ cỡ mẫu và các Cổng Tự từ chối Popperian trong Đích đến III.
```

---

## 5. Đánh giá 9 công trình trong mục Needs review của dự án

Trong tab **Needs review** hiện có **9 công trình** đang chờ duyệt (và 0 công trình trong **Added to project**). Đánh giá từng công trình dưới góc nhìn khoa học nghiêm khắc cho bài toán Đích đến III (ATR-FTIR công nghiệp, cỡ mẫu $n=5\text{–}20$, phát hiện dị vật $0{,}5\text{–}2\%$):

| STT | Công trình (Tác giả, Năm, Tạp chí / DOI) | Khuyến nghị | Lý do đánh giá & Vai trò trong Spectra-Axiom |
|---:|---|---|---|
| 1 | **Solheim et al. (2022)** — *The Use of Constituent Spectra and Weighting in Extended Multiplicative Signal Correction in Infrared Spectroscopy*, *Molecules* (`10.3390/molecules27061900`) [cite: 1147(63)] | **Nên đưa vào dự án (Add to project)** — *Cốt lõi Tầng 1* | Công trình bình duyệt trực tiếp về EMSC trong quang phổ hồng ngoại. Cung cấp đúng 3 nguyên tắc nền cho Tầng 1: (i) giới hạn bậc đa thức nền $\le 2$ trên toàn dải MIR và $\le 1$ trên vùng dấu vân tay để không nuốt đỉnh hóa học [cite: 1147(117)]; (ii) đặt trọng số cao hơn cho vùng không hoạt tính quang phổ và giảm trọng số vùng nhiễu/hóa học mạnh [cite: 1147(51,64)]; (iii) cảnh báo cộng tuyến giữa đa thức và thành phần biến thiên. |
| 2 | **Kucheryavskiy, Rodionova & Pomerantsev (2024)** — *A comprehensive tutorial on Data-Driven SIMCA: Theory and implementation in web*, *J. Chemometrics* (`10.1002/cem.3556`) [cite: 1238(108)] | **Nên đưa vào dự án (Add to project)** — *Cốt lõi Tầng 2 & Kênh 1* | Tài liệu chuẩn hóa lý thuyết cho toàn bộ Kênh 1 và Cổng Nhiễm bẩn: công thức $(q_0, N_q)$, $(h_0, N_h)$, khoảng cách tổng hợp $f$ [cite: 1238(111)]; quy tắc phát hiện ngoại lai tập huấn luyện $(1-\gamma)^{1/I}$ [cite: 1238(115)]; dấu hiệu nhảy vọt $N_q$ để chặn quá khớp khi chọn hạng $k$ [cite: 1238(113)]; và quy trình Procrustes Cross-Validation (PCV) cho cỡ mẫu cực nhỏ ($I = 18$) [cite: 1238(92,93)]. |
| 3 | **Gabel et al. (2023)** — *Verification of the active pharmaceutical ingredient in tablets using a low-cost near-infrared spectrometer*, *Talanta Open* (`10.1016/j.talo.2023.100270`) [cite: 1240(106)] | **Nên đưa vào dự án (Add to project)** — *Kiểm chứng cỡ mẫu nhỏ* | Bằng chứng thực nghiệm trực tiếp trên máy quang phổ giá rẻ rằng kết hợp DD-SIMCA với Procrustes CV (PCV) giữ ổn định $\alpha = 0{,}01$ trên tập nhỏ ($n \approx 16\text{–}30$ mẫu hiệu chuẩn/xác thực) mà không cần chia tách tập xác thực riêng tốn mẫu [cite: 1240(87,95)]. |
| 4 | **Qiu et al. (2023)** — *Moisture insensitive analysis of polyester/viscose waste textiles using Near-Infrared spectroscopy and Orthogonalization of external parameters algorithm*, *J. Industrial Textiles* (`10.1177/15280837231187671`) [cite: 1220(98)] | **Nên đưa vào dự án (Add to project)** — *Miền polyme gần nhất cho Tầng 2* | Gần nhất với miền vật liệu polyme công nghiệp (PET/viscose) trong số các bài EPO: chứng minh chỉ cần $n_{\text{pc}} = 2\text{–}3$ thành phần EPO là đủ tách biến thiên độ ẩm [cite: 1220(12,15)], đồng thời trung thực chỉ ra giới hạn của EPO khi mẫu có lớp phủ/tạp chất bề mặt mới chưa có trong tập biến thiên chuẩn [cite: 1220(19)] — chính là điểm chứng minh vì sao Spectra-Axiom cần Tầng 3 và bản đồ $\rho(\nu)$. |
| 5 | **Fisch et al. (2022)** — *Conformal Prediction Sets with Limited False Positives*, *ICML 2022* (`10.48550/arxiv.2202.07650`) [cite: 1222(120)] | **Nên đưa vào dự án (Add to project)** — *Nền lý thuyết FPR & nâng cấp $n\ge 50$* | Bài báo hội nghị hàng đầu cung cấp khung toán học gắn trực tiếp kiểm soát báo giả (FP) với quyền tự từ chối (*abstention* khi $k \approx 0$) [cite: 1222(121,125,127)]. Dù chưa áp dụng phi tham số trực tiếp tại $n \le 20$ do rào cản $1/(n+1)$, đây là nền tảng chính thức cho lộ trình nâng cấp Conformal khi nhà máy đạt $n \ge 50$ lô OK. |
| 6 | **Wijewardane, Ge & Morgan (2016)** — *Moisture insensitive prediction of soil properties from VNIR reflectance spectra based on external parameter orthogonalization*, *Geoderma* (`10.1016/j.geoderma.2015.12.014`) [cite: 1216(100)] | **Cân nhắc / Tham khảo phụ** | Bài EPO kinh điển có ảnh hưởng lớn về chọn số thành phần ($g = 1\text{–}2$, so sánh Wilks' $\Lambda$ với kiểm định chéo gắn mô hình) [cite: 1216(6,13)]. Tuy nhiên miền dữ liệu là đất VNIR cỡ mẫu lớn ($N = 352$), khác xa ATR-FTIR polyme cỡ mẫu $n=5\text{–}20$; chỉ nên giữ làm tham khảo phụ nếu muốn đầy đủ lịch sử phương pháp EPO. |
| 7 | **Veum et al. (2018)** — *Predicting Profile Soil Properties with Reflectance Spectra via Bayesian Covariate-Assisted External Parameter Orthogonalization*, *Sensors* (`10.3390/s18113869`) [cite: 1218(97)] | **Cân nhắc / Tham khảo phụ** | Chứng minh EPO giảm mạnh RMSEP ($53\text{–}91\%$) và co rút Bayes (Bayesian Lasso) giúp tăng độ ổn định thêm $4\text{–}11\%$ [cite: 1218(22)] — ủng hộ ý tưởng co rút Ridge/Bayes ở Tầng 2. Hạn chế: đòi hỏi tập ghép cặp khô/ẩm lớn ($N = 708$) trên đất VNIR, không khả dụng trực tiếp khi nhà máy chỉ đưa $5\text{–}20$ phổ lô OK không nhãn ẩm. |
| 8 | **Lintvedt (2019)** — *Preprocessing strategies for infrared spectral data with limited numbers of spectral channels*, *NVA* (`W7014482787`) [cite: 1228(65)] | **Không nên đưa vào dự án** | Luận văn chưa bình duyệt, 0 trích dẫn, thiết kế cho cảm biến IR chỉ có 7 kênh rời rạc [cite: 1228(116)]. Chi tiết hữu ích duy nhất của tài liệu này (tăng trọng số vùng không hoạt tính / $\text{CO}_2$ trong EMSC) [cite: 1228(119)] đã được bao phủ chặt chẽ và có bình duyệt tốt hơn bởi **Solheim et al. (2022)** (mục 1). |
| 9 | **Mossina & Friedrich (2025)** — *Controlling False Positives in Image Segmentation via Conformal Prediction*, *arXiv* (`W7106476266`) [cite: 1223(124)] | **Không nên đưa vào dự án** | Bản thảo arXiv chưa bình duyệt thuộc miền phân đoạn ảnh nhị phân (phép co hình thái học trên mặt nạ ảnh) [cite: 1223(27,34)]. Công thức phân vị conformal $\lceil(n+1)(1-\alpha)\rceil$ trong bài là kết quả tiêu chuẩn đã được trình bày tổng quát và chặt chẽ hơn trong **Fisch et al. (2022)** (mục 5). |

**Tóm tắt quyết định cho mục Needs review:**
- **Đưa vào dự án (5 công trình):** Solheim et al. (2022), Kucheryavskiy et al. (2024), Gabel et al. (2023), Qiu et al. (2023), Fisch et al. (2022).
- **Giữ tùy chọn tham khảo phụ (2 công trình):** Wijewardane et al. (2016), Veum et al. (2018).
- **Loại khỏi dự án (2 công trình):** Lintvedt (2019), Mossina & Friedrich (2025).

*(Ghi chú bổ sung: Hai tài liệu nền về lý thuyết lọc khớp bất biến không gian con — Scharf & Kraut 2005 [cite: 1215(2)] và lọc nhiễu nền clutter Wise et al. 2010 [cite: 1236(76)] — hiện nằm trong kho tri thức chung chứ không nằm trong 9 công trình ở mục Needs review.)*

---

## 6. Thiết kế bộ kiểm thử đầy đủ & Mã kiểm thử sẵn sàng chạy (chưa chạy)

Hai mô-đun kiểm thử đã được viết sẵn, thuần NumPy + thư viện chuẩn Python, sẵn sàng chạy ngay khi người dùng cho phép hoặc cung cấp dữ liệu nền thật:
- Bộ sinh dữ liệu vật lý: `destination3_trace_qc/scripts/synthetic_benchmark_data.py`
- Bộ chạy kiểm thử & đánh giá Go/No-Go: `destination3_trace_qc/scripts/run_benchmark_suite.py`

### 6.1. Hai chế độ sinh dữ liệu bán-tổng hợp

1. **Chế độ Nền thực bán-tổng hợp (Khuyến nghị khi gắn dữ liệu thật/công khai):** Nạp các phổ ATR-FTIR sạch đo thực tế qua hàm `load_real_csv_base_spectra` (ví dụ thư viện nhựa ATR-FTIR công khai hoặc phổ nhà máy), sau đó ghép biến thiên lô có kiểm soát (ẩm, chất độn, tỷ lệ/nghiêng ATR, đường nền, dịch số sóng, nhiễu) và tiêm phổ dị vật chuẩn ở mức $0{,}5\%$, $1{,}0\%$, $2{,}0\%$ theo đúng quang học ATR.
2. **Chế độ Mô phỏng dao động vật lý tự khép kín (Không cần dữ liệu riêng tư):** Mô phỏng bằng tổng các đỉnh Pseudo-Voigt thực tế trên dải $450\text{–}3760\text{ cm}^{-1}$ ($2\text{ cm}^{-1}$):
   - **5 nền vật liệu công nghiệp:** `PP` (có dao động nhẹ $\text{CaCO}_3$), `ABS` (có đỉnh $\text{C}\equiv\text{N}$ tại $2237\text{ cm}^{-1}$ sát cánh kim cương), `PET` (có đỉnh ester $\text{C=O}$ mạnh tại $1716\text{ cm}^{-1}$ — ca cực khó cho dị vật phthalate/ester), `PA6` (hút ẩm mạnh, Amide I tại $1636\text{ cm}^{-1}$ và dải kết tinh $1262\text{ cm}^{-1}$ sát Si–$\text{CH}_3$ của silicone), `PP_TALC20` (chất độn talc $20\% \pm 3\%$ tại $1012\text{ cm}^{-1}$ trùng dải Si–O–Si của silicone).
   - **Biến thiên lô đồng thời (`LotDriftParams`):** độ kết tinh $\pm 10\%$ kèm dịch đỉnh cục bộ $\pm 1{,}0\text{ cm}^{-1}$ & giãn FWHM $\pm 1{,}5\text{ cm}^{-1}$; độ ẩm $0\text{–}1{,}5\%$ diện tích phổ (gấp $1{,}8\times$ trên `PA6`); chất độn $\pm 3\%\text{ wt}$; lực ép ATR $b \in [0{,}65;\, 1{,}45]$; nghiêng $1/\nu$ $c \in [-0{,}08;\, +0{,}08]$; nền đa thức bậc 2; dịch số sóng toàn cục $\pm 1{,}5\text{ cm}^{-1}$; nhiễu RMS $\sigma \in [0{,}0004;\, 0{,}0012]\text{ AU}$.
   - **5 dị vật vi lượng đích:** `silicone_pdms`, `paraffin_wax`, `phthalate_dop`, `aliphatic_ester`, `mold_release_stearate` tại các mức $0{,}5\%$, $1{,}0\%$, $2{,}0\%$ độ hấp thụ tương đương (kèm ghi nhận `concentration_est_wt_pct` ước lượng sơ bộ).

### 6.2. Hai đối thủ $A - \alpha B$ công bằng

- **Đối thủ 1 — `Baseline1_Prod_A_minus_alphaB` (Phép trừ đơn sản xuất):** Mô phỏng quy trình trừ phổ chuẩn hiện có: chọn 1 phổ lô chuẩn làm $B$, tìm hệ số vô hướng $\alpha = \arg\min \|A - \alpha B\|_2^2$ trên mặt nạ hợp lệ, báo lỗi khi đỉnh dương lớn nhất của phần dư vượt $5\,\hat{\sigma}_{\text{instr}}$. Phản ánh đúng nguyên nhân thất bại thực tế của $A - \alpha B$ (báo giả tràn lan khi lô tự trôi).
- **Đối thủ 2 — `Baseline2_FairIsoFPR_A_minus_alphaB` (Phép trừ đơn công bằng đồng-FPR):** Đối thủ mạnh nhất có thể cho họ $A - \alpha B$: được cấp cùng trung vị không gian $\bar{B}$ của toàn bộ $n$ lô OK, cùng mặt nạ quang học, trừ lệch nền trung vị, và tự hiệu chỉnh ngưỡng trên tập LOO của $n$ lô OK để ép về cùng mức $\text{FPR} \approx 2\%$. Ngoài ra bộ kiểm thử còn đo **TPR tại đúng ngưỡng thực nghiệm $\text{FPR} = 2{,}0\%$** và **$\text{pAUC}_{[0, 0{,}02]}$ không phụ thuộc ngưỡng**, bảo đảm so sánh tuyệt đối công bằng.

### 6.3. Ba tầng kiểm thử & Tiêu chí đạt Go/No-Go

| Mã cổng | Hạng mục kiểm thử | Tiêu chí đạt bắt buộc (Go/No-Go) |
|---|---|---|
| **G1** | Báo giả trên tập kiểm tra OK mới ($n \in \{15, 20\}$, $\ge 1200$ phổ sạch/mức $n$) | $\text{FPR}_{\text{thực nghiệm}} \le 2{,}0\%$ **và** cận trên khoảng tin cậy chính xác Clopper–Pearson 95% $\le 3{,}0\%$. |
| **G2** | Độ nhạy vi lượng mức $1{,}0\%$ tại đúng đồng-$\text{FPR} = 2{,}0\%$ | $\text{TPR}_{1{,}0\%} \ge 0{,}80$ **và** vượt `Baseline2_FairIsoFPR` tối thiểu $+15$ điểm phần trăm. |
| **G3** | Độ nhạy mức $2{,}0\%$ tại đúng đồng-$\text{FPR} = 2{,}0\%$ | $\text{TPR}_{2{,}0\%} \ge 0{,}95$. |
| **G4** | So sánh không phụ thuộc ngưỡng ($\text{pAUC}_{[0, 0{,}02]}$ chuẩn hóa ở mức $1{,}0\%$) | $\text{pAUC}_{\text{3-Stage}} > \text{pAUC}_{\text{Fair }A-\alpha B} + 0{,}10$. |
| **G5** | Định vị đúng đỉnh dị vật (mức $1{,}0\%$) | $\ge 85\%$ ca bắt được có đỉnh chính nằm trong $\pm 8{,}0\text{ cm}^{-1}$ so với đỉnh chuẩn của dị vật. |
| **G6** | Bộ đối kháng & Tự từ chối T2.1–T2.4 | T2.1 (bắt tập huấn luyện bị bỏ độc 1 mẫu $1{,}5\%$): $\ge 90\%$; T2.2 ($n < 5$): $100\%$ từ chối; T2.3 (mất tiếp xúc/bão hòa/SNR thấp): $100\%$ từ chối; T2.4a (nitrile $2160\text{ cm}^{-1}$ trong vùng mù kim cương) & T2.4b (`PP_TALC20` vùng talc): $100\%$ khai báo vùng mù / vùng bị che. |
| **G7** | Ngân sách CPU văn phòng & gọn nhẹ | Suy luận trung vị $< 50\text{ ms}$, p99 $< 200\text{ ms}$ (trần cứng $< 1000\text{ ms}$); dựng bao $n=20$ dưới $2{,}0\text{ s}$; tệp bao chuẩn JSON $< 250\text{ KB}$. |

**Lệnh chạy khi sẵn sàng (chưa thực thi ở lượt này):**
```bash
# Kiểm tra nhanh (smoke check)
python3 destination3_trace_qc/scripts/run_benchmark_suite.py --quick --output-dir destination3_trace_qc/results_quick

# Chạy toàn bộ bộ kiểm thử chuẩn (n = 5, 10, 15, 20; 5 nền x 5 dị vật x 3 nồng độ + T2.1-T2.4)
python3 destination3_trace_qc/scripts/run_benchmark_suite.py --output-dir destination3_trace_qc/results_full
```

---

## 7. Kiểm kê trung thực: Những gì chưa làm được hoặc bắt buộc cần dữ liệu thật mới chốt được

Theo nguyên tắc trung thực khoa học của dự án (`NORTH_STAR.md`), 8 giới hạn dưới đây **không thể giải quyết chỉ bằng lý thuyết hay mô phỏng** và chỉ có thể chốt sau khi có dữ liệu ATR-FTIR thực tế từ nhà máy hoặc phòng thí nghiệm:

1. **Quy đổi chính xác từ "% diện tích/đỉnh hấp thụ" sang "% khối lượng thực ($\text{wt\%}$)":** Hệ số hấp thụ mol giữa dầu silicone (lưỡng cực Si–O rất mạnh), phthalate và sáp parafin (liên kết C–H yếu hơn nhiều) chênh nhau $2\text{–}5\times$, lại phụ thuộc vào sự phân bố bề mặt trong độ sâu xuyên thấu $1\text{–}3\,\mu\text{m}$ của tinh thể ATR (dầu silicone/chất tách khuôn hay di trú lên bề mặt nên tín hiệu ATR thực tế thường cao hơn tỷ lệ khối lượng khối, trong khi tạp chất chìm trong lõi có thể thấp hơn). Cần bộ mẫu pha chuẩn cân khối lượng thực ($0{,}5\%$, $1\%$, $2\%\text{ wt}$) để chốt LOD theo $\text{wt\%}$.
2. **Hình dạng đuôi thật của phân phối biến thiên lô (`FPR <= 2%` ngoài đời thực):** Mô phỏng dùng phân phối đều/Gauss cho độ kết tinh, ẩm và chất độn; dữ liệu nhà máy thực có thể mang đuôi nặng (heavy-tailed), đa đỉnh (hai nhà cung cấp nhựa trộn lẫn) hoặc trôi chậm theo mùa/nhiệt độ xưởng. Hệ số hiệu chỉnh đuôi $F$-phân phối và hệ số tương quan cửa sổ Rice $c_0 = 1{,}8$ bắt buộc phải được xác nhận trên $\ge 100\text{–}300$ phổ lô OK thực độc lập.
3. **Tương tác hóa học phi tuyến nền–dị vật:** Mô hình bán-tổng hợp giả định cộng tính tuyến tính Beer–Lambert giữa nền và dị vật. Thực tế, chất hóa dẻo/ester trong PA6 hoặc hơi ẩm tạo liên kết hydro có thể làm dịch chính băng Amide I/II của nền ($2\text{–}8\text{ cm}^{-1}$), có nguy cơ làm bộ phủ quyết lưỡng cực Tầng 3 đánh giá thấp hoặc buộc phải rely vào Kênh 1 DD-SIMCA.
4. **Nhiễu màu, vân giao thoa (fringe) và độ lặp lại giữa các máy khác nhau:** Phổ thật có thể chứa nhiễu tương quan theo số sóng (làm thay đổi $M_{\text{eff}}$), khác biệt độ phân giải danh định giữa các máy FTIR hoặc mòn đầu tinh thể ATR sau nhiều tháng. Cần dữ liệu đa máy/đa ngày để kiểm chứng xem Tầng 1 EMSC có đủ hấp thụ sai khác phần cứng hay cần giữ bao chuẩn riêng theo từng máy.
5. **Tác động của ngưỡng phủ quyết lưỡng cực (`0.55`, `Q70`) lên cặp đỉnh sát nhau:** Khi một đỉnh dị vật thật (ví dụ Si–$\text{CH}_3$ của PDMS tại $1260\text{ cm}^{-1}$) nằm sát ngay sườn một đỉnh kết tinh mạnh của `PA6` ($1262\text{ cm}^{-1}$), cần phổ pha chuẩn thật để kiểm tra xem ngưỡng $R_{\text{bip}} > 0{,}55$ có vô tình phủ quyết đỉnh dị vật thật hay không.
6. **Tập huấn luyện bị nhiễm bẩn đồng loạt (hệ thống):** Cổng Nhiễm bẩn DD-SIMCA ($\gamma = 0{,}01$) chỉ bắt được $1\text{–}2$ lô bẩn đơn lẻ lẫn trong $n$ lô sạch. Nếu $> 25\text{–}30\%$ số lô đầu vào mà nhà máy dán nhãn "OK" thực chất đã nhiễm cùng một tạp chất từ đầu, không thuật toán một-lớp nào phát hiện nổi nếu không có đối chứng chuẩn gốc (reference certificate / GC-MS).
7. **Lược đồ nạp phổ thật (`load_real_csv_base_spectra`) & tích hợp trực tiếp vào `spectra_axiom`:** Hàm nạp phổ CSV/OPUS thật trong `synthetic_benchmark_data.py` mới dừng ở khung nối (hook) vì chưa biết định dạng tệp xuất thực tế của bộ phổ thật sẽ dùng; đồng thời chưa chỉnh sửa `golden_lot.py` hay đẩy mã lên kho GitHub.
8. **Chưa có kết quả thực nghiệm (vì chưa chạy kiểm thử):** Toàn bộ các con số trong Bảng Go/No-Go là **tiêu chí mục tiêu thiết kế trước khi chạy**, chưa phải kết quả đo đạc; độ trễ CPU thực tế, tỷ lệ FPR/TPR thực nghiệm và tỷ lệ bắt lỗi T2.1–T2.4 chỉ được công bố sau khi chạy `run_benchmark_suite.py` (và sau đó trên dữ liệu thật).

---

## References

1. [cite: 1147(63)] Solheim, J. H., Zimmermann, B., Tafintseva, V., Dzurendová, S., Shapaval, V., & Köhler, A. (2022). *The Use of Constituent Spectra and Weighting in Extended Multiplicative Signal Correction in Infrared Spectroscopy*. Molecules, 27(6), 1900. DOI: 10.3390/molecules27061900 *(Needs review — Khuyến nghị đưa vào dự án)*.
2. [cite: 1215(2)] Scharf, L. L., & Kraut, S. (2005). *Geometries, invariances, and SNR interpretations of matched and adaptive subspace detectors*. Traitement du signal. URL: https://openalex.org/W7056731893 *(Tài liệu nền bổ trợ trong kho tri thức, không nằm trong 9 bài Needs review)*.
3. [cite: 1216(100)] Wijewardane, N. K., Ge, Y., & Morgan, C. L. S. (2016). *Moisture insensitive prediction of soil properties from VNIR reflectance spectra based on external parameter orthogonalization*. Geoderma, 267, 92–101. DOI: 10.1016/j.geoderma.2015.12.014 *(Needs review — Tham khảo phụ)*.
4. [cite: 1218(97)] Veum, K. S., Parker, P. A., Sudduth, K. A., & Holan, S. H. (2018). *Predicting Profile Soil Properties with Reflectance Spectra via Bayesian Covariate-Assisted External Parameter Orthogonalization*. Sensors, 18(11), 3869. DOI: 10.3390/s18113869 *(Needs review — Tham khảo phụ)*.
5. [cite: 1220(98)] Qiu, S., Liu, Z., Zhang, X., Liu, C., Wang, Y., Wang, Z., Liu, S., Liu, Y., & Gong, J. (2023). *Moisture insensitive analysis of polyester/viscose waste textiles using Near-Infrared spectroscopy and Orthogonalization of external parameters algorithm*. Journal of Industrial Textiles. DOI: 10.1177/15280837231187671 *(Needs review — Khuyến nghị đưa vào dự án)*.
6. [cite: 1222(120)] Fisch, A., Schuster, T., Jaakkola, T., & Barzilay, R. (2022). *Conformal Prediction Sets with Limited False Positives*. International Conference on Machine Learning (ICML 2022). DOI: 10.48550/arxiv.2202.07650 *(Needs review — Khuyến nghị đưa vào dự án)*.
7. [cite: 1223(124)] Mossina, L., & Friedrich, C. (2025). *Controlling False Positives in Image Segmentation via Conformal Prediction*. arXiv. URL: https://openalex.org/W7106476266 *(Needs review — Không khuyến nghị đưa vào dự án)*.
8. [cite: 1228(65)] Lintvedt, T. A. (2019). *Preprocessing strategies for infrared spectral data with limited numbers of spectral channels*. NVA (Nasjonalt vitenarkiv). URL: https://openalex.org/W7014482787 *(Needs review — Không khuyến nghị đưa vào dự án)*.
9. [cite: 1236(76)] Wise, B. M., Shaver, J. M., & Gallagher, N. B. (2010). *Using Clutter to Improve Pattern Recognition, Calibration and Classification Models*. URL: https://openalex.org/W2182503332 *(Tài liệu nền bổ trợ trong kho tri thức, không nằm trong 9 bài Needs review)*.
10. [cite: 1238(108)] Kucheryavskiy, S., Rodionova, O., & Pomerantsev, A. (2024). *A comprehensive tutorial on Data-Driven SIMCA: Theory and implementation in web*. Journal of Chemometrics. DOI: 10.1002/cem.3556 *(Needs review — Khuyến nghị đưa vào dự án)*.
11. [cite: 1240(106)] Gabel, M., Gnegel, G., Kessler, W., Sacré, P.-Y., & Heide, L. (2023). *Verification of the active pharmaceutical ingredient in tablets using a low-cost near-infrared spectrometer*. Talanta Open. DOI: 10.1016/j.talo.2023.100270 *(Needs review — Khuyến nghị đưa vào dự án)*.
