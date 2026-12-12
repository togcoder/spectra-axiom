# ADR-0002: Kiến trúc Green App `.exe` Di động cho Windows 11 (Không Cần Python)

- **Trạng thái:** Accepted (Chốt từ `debates/002-green-app-portable-architecture.md`)
- **Môi trường đích:** Windows 11 (64-bit), máy QC xưởng đo FTIR Bruker OPUS, **không cài sẵn Python**, chạy 100% offline.

## Quyết định

Áp dụng chiến lược **Dual-Core 2 chặng** để vừa nghiên cứu thuật toán nhanh trên dữ liệu `.0` thật, vừa cung cấp tệp `.exe` di động chạy ngay trên Windows 11:

### 1. Nguồn sự thật toán học (Single Source of Truth)
- Toàn bộ thuật toán Stage 1 → Stage 4 (đọc OPUS, mặt nạ phổ, khử nền, giải tách hỗn hợp, cổng tạp nhiễm mở, hiệu chuẩn phân cấp) được phát triển và kiểm chứng đầu tiên bằng Python khoa học trong `src/spectra_axiom/`.
- Mỗi mốc thuật toán xuất kèm **Golden Reference Vectors** (đầu vào phổ + kết quả tham chiếu chuẩn JSON) để kiểm định sai số chéo `< 1e-6` khi đóng gói hoặc chuyển ngôn ngữ.

### 2. Lộ trình đóng gói `.exe` di động (Windows 11)
- **Chặng A — Bản thử nghiệm thực chiến (v0.1–v0.9, dùng ngay trong giai đoạn R&D):**
  - Tự động biên dịch tệp `spectra-axiom-win11-portable.exe` trên runner `windows-latest` (GitHub Actions) từ lõi Python đã kiểm thử (`brukeropus` + `NumPy`/`SciPy` + giao diện nhẹ cục bộ hoặc CLI kéo-thả).
  - Người dùng chỉ cần tải 1 tệp `.exe` từ mục **Releases / Artifacts** của GitHub, copy sang máy Windows 11 (hoặc chạy trực tiếp từ USB) mà không cần cài Python.
  - Phù hợp cho giai đoạn tranh luận `D1–D5` vì mỗi lần tinh chỉnh thuật toán sẽ tự có bản `.exe` mới mà không phải viết lại hai bộ mã song song.

- **Chặng B — Bản phát hành nhẹ chính thức (v1.0+, sau khi chốt thuật toán trên `.0` thật):**
  - Chuyển lõi toán học (OPUS binary parser, arPLS banded solver, NNLS/QP unmixing, mask-aware rules, CRC thresholds) sang **Rust** và bọc giao diện đồ thị phổ bằng **Tauri v2**.
  - Tận dụng **Microsoft Edge WebView2 cài sẵn trên Windows 11** để cho ra **1 tệp `.exe` di động ~6–10 MB**, khởi động `<0.3 s`, hỗ trợ kéo-thả nhiều file `.0` và theo dõi thư mục đo tự động (watch folder), không bị phồng dung lượng hay khởi động chậm như gói Python.
  - Mọi phép toán trong lõi Rust bắt buộc vượt qua toàn bộ bộ **Golden Reference Vectors** sinh từ lõi Python với sai số `< 1e-6`.

## Hệ quả & Ràng buộc triển khai

- **Trước khi mở bản build `.exe` đầu tiên:** Cần kiểm chứng Stage 1 trên các file `.0` thực tế của xưởng (`FF DATA`) để xác định chính xác block dữ liệu (`AB`/`TR`), thông số (`RES`, `ZFF`, dải số sóng) và kiểm tra tính tương thích của bộ đọc OPUS.
- **Tự động hóa build Windows:** Do môi trường phát triển không chạy trực tiếp Windows, mọi tệp `.exe` sẽ được biên dịch sạch, tái lập được (reproducible) trên GitHub Actions `windows-latest` kèm mã băm SHA-256.
