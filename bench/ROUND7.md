# Vòng 7

Phân nhánh từ `round7/base`. Hai phiên, hai nhánh riêng; chỉ sửa file của mục mình. Luật cũ giữ nguyên: không sửa
file khóa, không chạy `--split exam` hay `--split kit`, không viết quy tắc theo tên chất, tên file hay tên lab,
không đóng gói phổ chưa rõ giấy phép, không tự gộp. Chỉ agent KIỂM TRA (không viết mã sản phẩm, clone mới từ
GitHub) được ghi "đạt". Chưa đạt thì viết "chưa đạt, hiện X, cần Y". Mọi nhánh, kể cả nhánh không đụng tới nhận
diện, phải chạy `arena.py identify --engine factory --split dev --seed 1` trước khi nộp và dán dòng `crashes`.

`round7/base` = `round6/base` + `round6/identify` + `side/files` + `side/gauges`, cộng một sửa đổi của chủ dự án.

## Đã đóng, không làm tiếp

- Đọc file (`side/files`): file sạch đọc đúng, file OPUS hỏng ở giữa bị từ chối, CSV có dải 0 vẫn đọc được.
- Chỉ số công nghiệp (`side/gauges`): cả 14 chỉ số ghi "chưa kiểm chứng".
- Tìm phổ mở cho POM, EVA, SBR, EPDM và CR.

## Chuyện đã xảy ra ở vòng 6

Chủ dự án chạy bản ghép trên mẫu riêng của xưởng. So với v4.2.0, máy trả lời được nhiều mẫu hơn nhưng cũng sai
nhiều hơn, và DEV không thấy điều đó. Lỗi lớn nhất: keo methacrylate chưa đóng rắn bị gọi là `pu` dù không có đỉnh
amide II ở 1530 cm⁻¹. Nguyên nhân là `has_urethane` có hai vế cho qua mà không cần amide II: O–H của
hydroxy-methacrylate bị tính là N–H, và C–O của este bị tính là urethane. Chủ dự án đã thêm `r7_pu_needs_amide2`.

Đó là lỗi của một kiểu viết quy tắc, không phải của riêng PU: danh sách "hoặc" dài dần cho tới khi một nhóm được
gọi tên mà không cần đỉnh bắt buộc của chính nó.

## 1. Nhận diện: nhánh `round7/identify`

1. **Soát đỉnh bắt buộc cho mọi nhóm.** Với từng nhóm trong `_check_group_physics`, lập bảng: dải nào bắt buộc phải có
   theo tài liệu (ghi nguồn), vế nào hiện cho qua khi thiếu dải đó, bao nhiêu phổ DEV và bao nhiêu phổ tham chiếu đi
   kèm chỉ qua được nhờ vế đó. Sửa các vế sai. Khi dải bắt buộc nằm ngoài vùng đo thì không được coi là có.
   Các triệu chứng cùng loại chủ dự án đã thấy trên mẫu thật:
   - keo gốc cao su SBR bị gọi là `pvc`;
   - hỗn hợp PMMA + PS và PMMA + MBS bị gọi là `polyester`;
   - chất hóa dẻo phthalate có vòng benzyl bị gọi là `polyester`;
   - keo gốc cao su bị gọi là `olefin`.
2. **Hai máy bất đồng thì không được chốt.** Khi máy quy tắc v4 và máy thư viện v5 đều tự tin nhưng gọi hai nhóm
   khác nhau, hiện v5 luôn thắng. Đo trên DEV, ba seed: trong các ca đó bên nào đúng bao nhiêu lần. Chọn cách xử lý
   theo số đo đó, mặc định là không chốt và nêu cả hai ứng viên.
3. **Bộ kiểm keo và hỗn hợp.** DEV gần như không có keo, monome, cao su pha hay nhựa pha, nên đã bỏ sót các lỗi trên. Tìm phổ mở
   của monome và keo methacrylate (MMA, HEMA, HPMA, IBOMA), SBR pha nhựa, PS/PMMA, MBS, phthalate. Khóa bộ này trước
   khi sửa máy. Nguồn không cho dùng thương mại vẫn dùng để kiểm được, miễn là không đóng gói.
4. **Bớt, không thêm.** `v5_identify.py` dài 1.746 dòng và tăng mỗi vòng. Mỗi vế sai phải được sửa hoặc xóa tại chỗ;
   chỉ thêm quy tắc mới khi không sửa được vế cũ. Cuối vòng file không được dài hơn lúc đầu.

Cần đạt: DEV `--engine factory` ba seed không giảm quá 1 điểm (hiện đúng trên toàn bộ phổ 63,8 / 64,5 / 64,2 %), `unknown_dev_gauge.py`
không tăng (hiện 15/545 ở seed 1), và số gọi sai trên bộ kiểm mới giảm ít nhất một nửa so với `round7/base`.

## 2. Kiểm lô hàng: nhánh `round7/lot`

Trên bộ giấu kín vòng 6: báo nhầm 16 %, bắt được 39 %. Nhánh `side/lot` chưa được gộp và đang xung đột với
`lab_tools.py`. Nguyên nhân chính: 4/5 bộ chỉ có 5–6 phổ chuẩn, không đủ để ước lượng ngưỡng. Không tìm thuật toán
mới. Làm đúng bốn việc rồi đóng đề tài:

1. Ghép `side/lot` lên `round7/base`, giải quyết xung đột mà không làm mất cảnh báo nào của `side/gauges`.
2. Đo trên DEV: báo nhầm và bắt được thay đổi thế nào khi có 5, 8, 10, 15, 20 và 30 phổ chuẩn. Chọn số phổ tối thiểu từ
   đường đó. Dưới mức này, phần mềm không kết luận ĐẠT hay KHÔNG ĐẠT mà nói rõ cần đo thêm bao nhiêu phổ.
3. Mọi kết luận về lô ở CLI, giao diện, API và báo cáo 8D phải kèm "chưa kiểm chứng" như các chỉ số công nghiệp.
4. Sửa hai lỗi agent KIỂM TRA đã nêu: nhãn cũ trong `ui/i18n.js` và các trường "chỉ so tay" bị thiếu trong
   `MultiSubtractionReport`.
