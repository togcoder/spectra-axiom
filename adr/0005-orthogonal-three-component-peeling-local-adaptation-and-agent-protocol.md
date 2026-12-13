# ADR-0005: Bóc tách Hỗn hợp 3 Thành phần Trực giao, Tự động Phục hồi Pha Kramers–Kronig, Thích nghi Cục bộ & Giao thức Đa Agent (`v0.9.0`)

- **Trạng thái:** Đã phê duyệt & Triển khai (`v0.9.0`)
- **Ngày:** 2026-12-13
- **Liên kết:** Tiếp nối `ADR-0003` (`v0.7.0`) và `ADR-0004` (`v0.8.0`); cơ sở thực nghiệm chi tiết tại `debates/011-v09-three-component-peeling-auto-kk-local-adaptation-mcp.md`.

---

## 1. Bối cảnh

Sau `ADR-0004`, hệ thống đã đạt `65.2%` độ phủ hành động trên `247` phổ công nghiệp không thư viện, giải quyết bài toán PVC hóa dẻo dưới ngưỡng cắt MCT `650 cm⁻¹` và cung cấp kiểm toán kho Stage 5.3. Tuy nhiên, bốn nhu cầu thực tế đặt ra ở giai đoạn triển khai rộng tại nhà máy và vận hành cùng hệ sinh thái đa AI Agent:

1. Một số nhóm vật liệu công nghiệp phổ biến (acrylate chưa đóng rắn, đất sét Kaolin, carbohydrate/tinh bột, muối carboxylate hữu cơ) và mẫu Carbon Black bị méo tán sắc phản xạ gương (`#212`) chưa được xử lý tự động trong vòng nhận thức Stage 5.
2. Composite công nghiệp thực tế thường có `3` pha độc lập (nền polymer + `2` pha khoáng/phụ gia).
3. Mỗi phòng thí nghiệm QC có các vật liệu đặc thù ngoài `38` loài chuẩn (`PPS`, `PEEK`, `POM`, keo độc quyền) cần bổ sung và tái hiệu chuẩn **hoàn toàn ngoại tuyến** mà không chia sẻ phổ nội bộ ra bên ngoài.
4. Các hệ thống tự động hóa QC và các AI Agent khác cần một chuẩn giao tiếp máy–máy ổn định, không phụ thuộc giao diện web hay thư viện mạng bên ngoài.

---

## 2. Các Quyết định Kiến trúc

### Q1. Mở rộng Bản thể học lên `38` Loài (`26` Họ) & Tự động Phục hồi Pha `Auto-KK Shadow` có Trần Nhận thức
- Bổ sung `4` loài theo quy luật dao động đầu tiên: `acrylate_uncured_oligomer`, `kaolin_clay`, `carbohydrate_starch_sugar`, `organic_carboxylate_salt`, cùng dải `Si–O` `450–545 cm⁻¹` cho `inorganic_silicate`.
- Tiếp tục giữ `PPS`, `PEEK`, `POM` ngoài bản thể học mặc định làm bộ đối chứng OOD độc lập.
- Tích hợp **Auto-KK Shadow Recovery** ở Bước 0 của `evaluate_expert_protocol`: chỉ kích hoạt khi phát hiện méo tán sắc âm rõ rệt, áp dụng **trần cứng bậc kết luận `T3_POLYMER_FAMILY`** (`P ≤ 0.91`), gắn cờ `kk_shadow_recovered = True`, và chèn khuyến nghị ưu tiên số 1 đo kiểm chứng lại bằng đầu dò `Ge ATR`.

### Q2. Bóc tách Hỗn hợp 3 Thành phần Trực giao (`Stage 5.2B`) & Quy tắc Ổn định Blend Đồng lượng
- Mở rộng `CompositeHypothesis` hỗ trợ `2–3` thành phần (`components`, `n_components`, `tertiary_*`, tương thích ngược hoàn toàn với `v0.8.0`).
- Áp dụng **Luật Bóc tách Trực giao**: mỗi thành phần phụ (`B`, `C`) phải khác họ các thành phần trước, tự vượt ngưỡng đỉnh bắt buộc trên phần dư sau khi che đỉnh của các pha trước, và không làm suy giảm sự nhất quán vật lý.
- Trong kiểm thử độ bền nhiễu Bước 2.5, cho phép `shift_flips == 1` đối với giả thuyết composite **chỉ khi** họ bị lật chính là một thành phần phụ `{B, C}` đã được bóc tách hợp lệ — đảm bảo `0/108` rò rỉ `T3_COMPOSITE_BLEND` trên LOFO và `0/6` rò rỉ trên OOD tổng hợp.

### Q3. Gói Thích nghi Phòng thí nghiệm Ngoại tuyến (`Stage 5.4`, `local_adaptation.py`)
- Thiết kế định dạng tệp di động `LocalLabPack` (JSON thuần) chứa `custom_archetypes` và `calibration_params` riêng của từng phòng QC, nạp qua `--lab-pack <path>` hoặc API `/api/v1/custom_archetype`.
- Cung cấp `build_archetype_from_spectra()` (trích xuất đồng thuận đỉnh bắt buộc/phụ trợ từ `1+` phổ chuẩn nội bộ) và `calibrate_reliability_offline()` (tối ưu `L-BFGS-B` ràng buộc dấu đơn điệu kèm đánh giá chéo K-fold OOF và tự sinh mẫu âm LOFO).

### Q4. Chuẩn Hợp đồng Dữ liệu `spectra-axiom.v1` & Đa Giao thức Máy–Máy Zero-Dependency (`Stage 6`, `agent_protocol.py`)
- Cố định cấu trúc JSON có phiên bản (`SCHEMA_VERSION = "spectra-axiom.v1"`, `ENGINE_VERSION = "0.9.0"`) chứa đầy đủ `sample` (kèm `sha256`), `verdict`, `composite_hypothesis`, `falsification_checks`, `top_candidates`, `blind_spots`, `next_experiments`, `novel_sketch`, `forensics`, và `unmix`.
- Hỗ trợ đồng thời `3` kênh vận hành cho các Agent và pipeline QC mà **không thêm bất kỳ thư viện ngoài nào** (giữ gọn tệp `.exe` Windows 11 di động):
  1. **Headless CLI:** `--batch-dir`, `--output-json`, `--report-8d-dir`, `--agent-json`, `--lab-pack`.
  2. **Local REST API (`/api/v1/*` & `--serve-api --port 8765`):** `health`, `analyze`, `batch`, `audit`, `subtract`, `kk_recover`, `custom_archetype`.
  3. **MCP JSON-RPC 2.0 Stdio Server (`--mcp-stdio`):** thuần thư viện chuẩn Python, cung cấp `6` công cụ (`analyze_spectrum`, `batch_analyze_folder`, `audit_corpus_folder`, `subtract_reference`, `compare_spectra`, `kk_recover_spectrum`).
- Bổ sung `--hidden-import spectra_axiom.local_adaptation` và `--hidden-import spectra_axiom.agent_protocol` vào workflow đóng gói PyInstaller Windows 11.

---

## 3. Hệ quả & Đánh đổi

### Tích cực
- Độ phủ hành động trên `247` phổ công nghiệp tăng từ `65.2%` (`v0.8.0`) lên **`70.4%` (`174/247`)** trong khi giữ **`91/91 (100.0%)`** độ chính xác trên tập thuần sạch (`n = 108`, độ phủ `84.3%`).
- Giữ vững hàng rào an toàn nhận thức: **`0/108 (0.0%)` rò rỉ `T4` và `T3C`** trên LOFO, **`0/9` rò rỉ** trên OOD tổng hợp + thực tế (`PPS`, `PEEK`, `POM`), **`40/40 (100.0%)`** chặn NNLS đầu độc, **`AUROC = 0.9971` / `Brier = 0.0265` / `ECE = 0.0675`** trên `n = 218` mà không cần đổi trọng số chuẩn.
- Tự động cứu thành công mẫu Carbon Black tán sắc `#212` (`T3 acrylic`, `P = 0.906`, giảm `99.9%` hố âm) với trần an toàn `T3` + khuyến nghị đo `Ge ATR`.
- Các AI Agent bên ngoài hoặc hệ thống tự động hóa QC có thể gọi Spectra-Axiom trực tiếp qua `MCP`, `REST /api/v1/*`, hoặc `CLI --batch-dir` trên cùng tệp thực thi `.exe` Windows 11 offline.

### Đánh đổi & Giới hạn Chấp nhận được
- Trên hỗn hợp sinh học nhiều pha có đỉnh ẩm cellulose `1640 cm⁻¹` trùng Amide I, `metal_stearate_soap` có thể cạnh tranh với `protein_biological` và các hỗn hợp sinh học đồng lượng vẫn dừng an toàn ở `T2` khi nhạy dịch đỉnh (`F3`).
- LOFO còn `4/108 (3.7%)` ca lọt `T3` giữa các cặp có nhóm chức trùng bản chất vật lý (ví dụ `polyamide` → `biological_protein`), `0%` lọt `T4` hay `T3C`.
- Không sử dụng thư viện MCP/FastAPI bên ngoài khiến máy chủ MCP/REST giữ thiết kế đồng bộ, gọn nhẹ trên `localhost` / `stdio` (phù hợp tuyệt đối cho môi trường lab nội bộ không internet, không thiết kế để phơi bày trực tiếp ra mạng công cộng).
