# Debate #002: Kiến trúc "Green App" (Portable, Không Cần Python trên Máy QC)

- **Ngày mở:** 2026-12-12
- **Trạng thái:** Decided → Đã chốt thành [`adr/0002-windows-11-portable-green-app.md`](../adr/0002-windows-11-portable-green-app.md) (Windows 11 portable `.exe`, chiến lược 2 chặng: Chặng A auto-build `.exe` từ Python trong giai đoạn R&D → Chặng B Rust + Tauri v2 ~6–10 MB tận dụng WebView2 sẵn trên Win 11)
- **Bối cảnh:** Máy tính kiểm soát chất lượng (QC) tại xưởng đo FTIR Bruker OPUS **không có sẵn Python** (và thường bị hạn chế quyền cài đặt phần mềm/mạng nội bộ). Yêu cầu mới đặt ra là đóng gói **Spectra-Axiom** thành một **Green App** (copy sang là chạy ngay, hoàn toàn offline, không cần cài runtime).

---

## Yêu cầu bắt buộc của Green App cho máy QC

1. **Zero-install:** Không yêu cầu cài Python, không yêu cầu quyền Administrator, chạy trực tiếp từ USB hoặc thư mục cục bộ.
2. **100% Offline & Bảo mật dữ liệu xưởng:** Dữ liệu phổ `.0` và BOM linh kiện loa không bao giờ rời khỏi máy QC.
3. **Đọc trực tiếp file Bruker OPUS `.0`:** Hỗ trợ kéo-thả 1 hoặc nhiều file `.0` (không cần xuất thủ công sang `.csv`/`.dpt` từ phần mềm OPUS).
4. **Hiệu năng & Trực quan hóa QC:** Xử lý `<1 s/phổ`, hiển thị rõ kết quả theo 3 cấp độ + độ tin cậy + đồ thị phổ gốc, đường nền, các đỉnh quy luật và phần dư `r_C`.

---

## So sánh 3 Phương án Đóng gói Green App (Trục D6)

| Tiêu chí | Phương án G1: Single-File HTML/JS (+ WASM tùy chọn) | Phương án G2: Tauri / Native Rust `.exe` Portable | Phương án G3: PyInstaller / Portable Python Folder |
| :--- | :--- | :--- | :--- |
| **Cách chạy trên máy QC** | Mở 1 file `spectra-axiom.html` bằng Edge/Chrome có sẵn | Click đúp 1 file `spectra-axiom.exe` (~5–10 MB) | Giải nén thư mục (~120–250 MB) và chạy `.exe` |
| **Cài đặt / Quyền Admin** | Không cần | Không cần (dùng WebView2 sẵn trên Win 10/11) | Không cần, nhưng dễ bị Antivirus doanh nghiệp chặn |
| **Tốc độ khởi động** | Tức thì (`<0.2 s`) | Tức thì (`<0.3 s`) | Chậm (`2–5 s` với bản nén 1 file) |
| **Đọc binary OPUS `.0`** | Đọc trực tiếp bằng `ArrayBuffer` / `DataView` trong RAM | Đọc trực tiếp bằng Rust parser | Dùng sẵn `brukeropus` / `opusFC` |
| **Tốc độ toán học (arPLS + NNLS)** | `~10–30 ms/phổ` (JS banded solver hoặc Rust→WASM) | `<5 ms/phổ` (Native Rust) | `~50–200 ms/phổ` (`NumPy`/`SciPy`) |
| **Giao diện đồ thị phổ** | Rất mạnh (zoom/pan, tô vùng mặt nạ, hover đỉnh) | Rất mạnh (Web UI + đọc thư mục tự động) | Trung bình (cần bọc Tkinter/PyQt hoặc local web server) |
| **Công sức phát triển** | Trung bình (cần viết bộ giải banded Cholesky + NNLS ~200 dòng, đối chiếu sai số `<1e-6` với bản Python) | Cao hơn G1 một chút (cần build CI Windows bằng GitHub Actions) | Thấp nhất (tái sử dụng 100% mã nghiên cứu Python) |

---

## Kiến trúc đề xuất: Mô hình "Dual-Core" (Python Reference + Green App Delivery)

Để vừa nghiên cứu nhanh vừa ra được Green App thực chiến, đề xuất tách rõ hai vai trò:

1. **Lõi Nghiên cứu & Kiểm chuẩn (Python trong `src/spectra_axiom/`):**
   - Dùng để thử nghiệm thuật toán nhanh trên dữ liệu `.0` thật, hiệu chuẩn tham số, chạy bộ kiểm thử chuẩn (Golden Reference Vectors).
2. **Bản phát hành Green App cho máy QC (chọn G1 hoặc G2):**
   - **Giai đoạn 1 (Nhanh & an toàn nhất cho IT xưởng — G1):** Xây dựng **1 tệp `spectra-axiom-green.html` duy nhất** (100% offline, không CDN ngoài). Người dùng mở bằng Edge/Chrome, kéo-thả trực tiếp file `.0` vào trình duyệt để phân tích và xem đồ thị đỉnh/phần dư ngay lập tức.
   - **Giai đoạn 2 (Tự động hóa thư mục đo — G2):** Nếu xưởng cần tự động theo dõi thư mục lưu `.0` mới của OPUS theo thời gian thực (watch folder), bọc cùng giao diện đó bằng **Tauri (Rust)** thành 1 file `.exe` portable (~6 MB) biên dịch tự động qua GitHub Actions.
   - **Kiểm soát nhất quán toán học:** Bộ kiểm thử chéo đảm bảo kết quả `absorbance`, `arPLS baseline`, `sigma_noise`, `Level 1` và `Unmixing` giữa bản Green App và bản Python sai lệch `< 1e-6`.

---

## Câu hỏi cần chốt từ thực tế xưởng QC

1. **Hệ điều hành & môi trường máy QC:** Máy đo FTIR đang chạy **Windows 10/11** hay **Windows 7**, và chính sách IT có chặn chạy file `.exe` lạ không?
2. **Cách thao tác mong muốn:** Bạn thích **mở 1 file `.html` kéo-thả file `.0`** (G1 — không bao giờ bị antivirus chặn), **1 file `.exe` portable có theo dõi thư mục đo tự động** (G2), hay **thư mục `.exe` đóng gói từ Python** (G3)?
3. **Dữ liệu `.0` thực tế (`FF DATA`):** Cần phân tích ít nhất 3–5 file `.0` thật từ máy Bruker của xưởng để xác minh chính xác cấu trúc block nhị phân (`AB`/`TR`/`SC`/`RF`, `RES`, `ZFF`, phiên bản OPUS) trước khi viết bộ parser binary cho Green App.
