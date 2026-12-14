# ADR-0007: Kiến trúc Lõi Vật lý C11/WebAssembly Đa Mục tiêu, Vi cắt lớp Quang học Maxwell–Abeles & Suy luận De Novo Wilson–GF (`v1.0.0`)

- **Trạng thái:** Accepted (`v1.0.0`)
- **Bối cảnh:** [Debate #013](../debates/013-v100-maxwell-wilson-popper-native-c11-wasm-tomography.md) · Kế thừa [ADR-0006](0006-unified-epistemic-authority-and-inorganic-vibrational-ontology.md)

---

## Bối cảnh & Vấn đề

Đến `v0.10.0`, Spectra-Axiom đã hoàn thiện tầng nhận thức thống nhất (`Zero Split-Brain`, `50` loài hữu cơ/vô cơ, `100.0%` độ chính xác trên tập thuần sạch `n = 108`). Tuy nhiên, kiến trúc thuần Python gặp ba giới hạn căn bản khi mở rộng ra phân tích vật lý định lượng thế hệ mới:

1. **Giới hạn thực thi của Python:** Chi phí đóng gói trình thông dịch lớn (`> 52 MB`), không chạy trực tiếp được trên trình duyệt web ngoại tuyến air-gapped, và nút thắt hiệu năng trong các tác vụ tính toán nặng (nghịch đảo Fresnel–KK, ma trận Abeles đa lớp, khớp phi tuyến đa đỉnh Voigt, và ảnh siêu phổ FPA `64×64`).
2. **Hạn chế của phổ hấp thụ 1D phẳng:** Chưa tách được hằng số quang học vật liệu thực $(n(\nu), k(\nu), \varepsilon'(\nu), \varepsilon''(\nu), \operatorname{Im}(-1/\varepsilon))$ khỏi sai lệch tán sắc ATR vùng Reststrahlen, và chưa định lượng được cấu trúc chiều sâu 3D (màng mỏng bề mặt vs trộn đồng nhất vs lớp chôn vùi).
3. **Hạn chế của danh mục đóng đối với phân tử mới:** Khi phát hiện mẫu ngoại miền (OOD), cần một nhánh suy luận vật lý phân tử de novo (tính hằng số lực $k_{\text{eff}}$, enthalpy liên kết hydro $-\Delta H_{\text{HB}}$, kiểu thế vòng thơm và chấm điểm tổng hợp thuận SMILES) mà không làm suy giảm sự chặt chẽ của tầng thẩm định Stage 5.

---

## Quyết định Kiến trúc

### 1. Một Lõi C11 Không Phụ thuộc (`native/spectra_axiom_core.{h,c}`) Biên dịch ra 4 Mục tiêu
- Tách toàn bộ thuật toán số cốt lõi (FFT radix-2 + biến đổi Hilbert/KK, nghịch đảo pha phản xạ phức Maxwell–Fresnel, ma trận truyền sóng $2\times 2$ Abeles, tối ưu lát cắt vàng vi cắt lớp 3D, Levenberg–Marquardt đa dao động tử Voigt, và giải trộn NNLS mảng tiêu cự FPA) vào một đơn vị biên dịch C11 duy nhất không phụ thuộc thư viện ngoài (`-lm` trên host, `-nostdlib` trên `wasm32`).
- **4 đầu ra phát hành từ cùng một mã nguồn:**
  1. **Thư viện chia sẻ tăng tốc Python** (`libspectra_axiom_core.so` trên Linux ~`50 KB`; `spectra_axiom_core.dll` trên Windows biên dịch với `-shared -static-libgcc` không kèm `-fopenmp` để đảm bảo **0 phụ thuộc `libgomp-1.dll`** trên máy Windows 11 sạch), nạp tự động qua `src/spectra_axiom/native_bridge.py` (`ctypes`, ABI `10000`) kèm cơ chế dự phòng NumPy/SciPy hoàn toàn tương thích.
  2. **Trình thực thi CLI độc lập không cần Python** (`spectra-axiom-native` ~`68 KB` trên Linux; `spectra-axiom-native-win64.exe` liên kết tĩnh `-static -static-libgcc` trên Windows) tích hợp trình giải mã nhị phân Bruker OPUS `.0` và JCAMP-DX viết bằng C11 thuần (`247/247` tệp thực tế giải mã đúng trong `1.188 s`).
  3. **Mô-đun WebAssembly không thư viện chuẩn** (`spectra-axiom-core.wasm` qua `clang --target=wasm32 -O3 -nostdlib -fno-builtin`, bộ cấp phát tuyến tính nội tại `sa_wasm_reset` / `sa_wasm_alloc`).
  4. **Ứng dụng Trình duyệt Ngoại tuyến 1 Tệp** (`web/spectra-axiom-studio.html` nhúng nhị phân WASM base64 bởi `native/embed_wasm_studio.py` tạo `spectra-axiom-studio-offline.html` trong CI) chạy trực tiếp trong trình duyệt air-gapped không cần cài đặt hay kết nối mạng.

### 2. Nghịch đảo Quang học Bertie–Eysel / Yamamoto–Ishida Chính xác tại $\theta = 45^\circ$
- Thay thế hoàn toàn phép lặp Newton trên $(n, k)$ bằng nghịch đảo pha phản xạ phức $r_s(\nu) = \sqrt{R_s} e^{i\phi_s}$ khởi tạo từ đồng nhất thức giải tích Maxwell $r_p(45^\circ) \equiv r_s(45^\circ)^2 \implies R_s = (-1 + \sqrt{1 + 8 R_{\text{unpol}}}) / 2$.
- Đảm bảo hội tụ ổn định trong 1 vòng lặp tại $\theta = 45^\circ$ ngay cả trong vùng Reststrahlen vô cơ cực mạnh nơi $n(\nu) < 1.0$ cắt qua góc tới hạn $n_c$.

### 3. Vi cắt lớp 3D Không phá hủy & Siêu phổ FPA (`src/spectra_axiom/maxwell_tomography.py`)
- Cung cấp đồng thời chế độ **Dual-Crystal Abeles (`Ge + Diamond`)** (MAE `0.00000 µm` trên 5 độ dày chuẩn `0.12–2.00 µm`, phân biệt chính xác `OVERLAYER_SURFACE` / `HOMOGENEOUS_BULK` / `BURIED_SUBLAYER`) và chế độ **Single-Crystal Chromatic** khai thác phụ thuộc bước sóng $d_p(\nu) \propto 1/\nu$ khi chỉ có một tinh thể ATR.
- Cung cấp giải trộn siêu phổ 2D FPA tăng tốc OpenMP (trên Linux/host hỗ trợ) đạt `647,910` điểm ảnh/giây (`34.95×` nhanh hơn Python NNLS), xuất bản đồ pha và phát hiện điểm nóng bất thường OOD.

### 4. Cách ly Nhận thức cho Nhánh De Novo Wilson–GF (`src/spectra_axiom/denovo_physics.py`)
- Giữ **đóng băng hoàn toàn** bản thể học `50` loài / `31` họ của Stage 5 (`epistemic_engine.py`, `spectroscopic_ontology.py`).
- Mọi kết quả suy luận cấu trúc phân tử chưa từng thấy (`infer_denovo_structure`, đạt `6/6` Top-1 trên tập kiểm thử OOD: PEEK, PPS, POM, Polyurea, TPP, Sulfonamide) đều tách biệt hoàn toàn và bắt buộc mang nhãn `epistemic_status = "DE_NOVO_HYPOTHESIS_UNVERIFIED_IN_ONTOLOGY"`.

### 5. Mở rộng Tương thích Ngược Hệ sinh thái CLI / GUI / REST / MCP
- Giữ nguyên `SCHEMA_VERSION = "spectra-axiom.v1"`, `verdict_tier = "T3_POLYMER_FAMILY"`, `alumina_oxide` và toàn bộ hợp đồng JSON của `v0.10.0`.
- Mở rộng theo hướng chỉ bổ sung (additive-only):
  - **CLI:** `--optical-invert`, `--crystal`, `--n-inf`, `--denovo`, `--microtome-demo`, `--fpa-demo`.
  - **REST API (`/api/v1/*`, nâng từ 7 lên 12 tuyến):** bổ sung `GET /api/v1/native_info`, `POST /api/v1/optical_invert`, `POST /api/v1/tomography`, `POST /api/v1/denovo_physics`, `POST /api/v1/hyperspectral_demo`.
  - **MCP JSON-RPC 2.0 Stdio (nâng từ 6 lên 9 công cụ):** bổ sung `invert_optical_constants`, `infer_denovo_physics`, `virtual_microtome_demo`.
  - **GUI Green App:** nâng lên 7 Tab với Tab 7 *Maxwell Optical, 3D Microtome, FPA & De Novo Physics*.
- **CI/CD 3 tác vụ song song (`.github/workflows/build-win11-portable.yml`):** `build-linux-wasm` (`.so`, CLI Linux, `.wasm`, `spectra-axiom-studio-offline.html`) + `build-win11-exe` (`.dll`, `spectra-axiom-native-win64.exe`, `spectra-axiom-win11-portable.exe` nhúng sẵn `spectra_axiom_core.dll`) + `publish-release` kèm `SHA256SUMS.txt`.

---

## Hệ quả & Đánh đổi

- **Tích cực:**
  - Tăng tốc `12.4×` (nghịch đảo quang học), `35.0×` (siêu phổ FPA `64×64`), và `51.3×` (khớp Voigt LM).
  - Xóa bỏ rào cản cài đặt: người dùng có thể chọn 1 trong 3 hình thái triển khai (trình duyệt WASM `0` cài đặt, CLI C11 `< 100 KB`, hoặc Windows Green App `.exe` đầy đủ 7 Tab + REST/MCP).
  - `0.0%` hồi quy trên toàn bộ 7 tổ hợp kiểm chuẩn `v0.10.0` (`exact_match_excl_version = true`) và `46/46` bài kiểm thử vượt qua.
- **Đánh đổi & Kiểm soát rủi ro:**
  - Duy trì song song lõi C11 và nhánh dự phòng NumPy/SciPy trong `native_bridge.py` đòi hỏi giữ chặt hợp đồng ABI (`SA_ABI_VERSION = 10000`) và kiểm thử đối chiếu tự động trong `tests/test_v100_frontier.py`.
  - Tắt `-fopenmp` trên bản dựng Windows MinGW đánh đổi một phần đa luồng trên mảng FPA rất lớn để đổi lấy đảm bảo chạy sạch 100% không thiếu DLL trên mọi máy Windows 11 nhà máy.
