# Vòng 6

Phân nhánh từ `round6/base`. Mỗi mục dưới đây là một phiên và một nhánh riêng; chỉ sửa file của mục mình.
Luật cũ giữ nguyên: không sửa file khóa, không chạy `--split exam` hay `--split kit`, không viết quy tắc theo
tên chất, tên file hay tên lab, không đóng gói phổ chưa rõ giấy phép, không tự gộp. Chỉ agent KIỂM TRA (không
viết mã sản phẩm, clone mới từ GitHub) được ghi "đạt". Chưa đạt thì viết "chưa đạt, hiện X, cần Y".

`round6/base` = `round5/merged` + `side/files` + `side/gauges`, cộng một sửa đổi của chủ dự án.

## Chuyện đã xảy ra ở vòng 5

Commit de27988 xóa chốt `r3_unexplained_peak_veto` ở cuối `_identify_from_query` vì nó "thừa" trên DEV. Trên đề
kín, số chất lạ bị gọi nhầm tăng từ 1/25 lên 4/25. Chủ dự án đã trả chốt về. Bài học: DEV báo 0/75 ở cả hai bản,
nên DEV hiện không đủ nhạy để quyết định việc gỡ một chốt an toàn.

Việc tự gỡ cả năm quy tắc `r5_weak_*` khi chúng không giúp được ở lab khác là đúng. Hãy tiếp tục làm như vậy.

## 1. Nhận diện: nhánh `round6/identify`

1. Làm thước đo chất lạ trên DEV đủ nhạy trước khi sửa máy. Với mỗi lab DEV và mỗi nhóm chất, giấu nhóm đó khỏi thư
   viện rồi đếm số lần máy gọi sang tên khác; cộng thêm chất ngoài danh mục từ nguồn mở chưa dùng. Cần ít nhất 500
   câu hỏi. Thước đo chỉ dùng được khi nó cho thấy bản thiếu chốt trên tệ hơn bản có chốt.
2. Dùng thước đo đó chạy bật/tắt từng chốt an toàn còn lại. Không gỡ chốt nào làm tăng số gọi nhầm.
3. Nâng các nhóm trả lời kém nhất của `--engine factory` trên DEV (cao su diene khoảng 15 %, rồi xenlulo), chọn
   ngưỡng ở nửa số lab này và chấm ở nửa kia, đổi vai, ba seed.
4. Tiếp tục tìm phổ có giấy phép thương mại cho POM, EVA, SBR, EPDM và CR.

## 2. Đọc file: nhánh `side/files`

File sạch đã đọc đúng 56/56 trên bộ giấu kín. Còn lại là file hỏng. Chủ dự án thử trên file OPUS riêng, ghi đè một
đoạn liền 20 % độ dài file, và máy vẫn trả số mà không báo:

- đoạn `0xFF`: các điểm NaN bị bỏ lặng lẽ (`load` giữ phần `np.isfinite`), phổ 1738 điểm còn 1163 điểm;
- đoạn `0x00`: phổ có một dải dài đúng bằng 0.

Cần: NaN nằm giữa dải đo, hoặc một dải dài các giá trị 0 đúng tuyệt đối ở giữa phổ, phải bị từ chối hoặc hiện cảnh
báo rõ cho người dùng. Cũng sửa ba ca F201 và F238 của biên bản lượt 2. `--corrupt` phải thử đoạn hỏng ở nhiều vị
trí và nhiều độ dài, không chỉ ở 30–70 %. Không được từ chối thêm file sạch nào. Bộ giấu kín cũ nay thành DEV; khóa
một bộ mới.

## 3. Chỉ số công nghiệp: nhánh `side/gauges`

Cả 14 chỉ số đều chưa kiểm chứng và đã ghi đúng như vậy. Còn sót: `cli.py` vẫn in "SGA Cure State" kèm phần trăm
chuyển hóa, và `lab_tools.py` vẫn kết luận lệch trạng thái đóng rắn từ `axioms.py`, đều không có cảnh báo. Đưa các chỗ
đó qua cùng một cảnh báo, quét toàn bộ giao diện và báo cáo xem còn chỗ nào, thêm một test, sửa lỗi từ chối phổ
bão hòa (Aalto), rồi dừng đề tài này. Muốn đi tiếp cần mẫu có số đo DSC hoặc chuẩn độ của xưởng.

## 4. Kiểm lô hàng: nhánh `side/lot`

Trên bộ giấu kín: báo nhầm 15 % (cần tối đa 5 %), bắt được 70 % (cần ít nhất 80 %), thua cả PCA T²+Q chuẩn.

1. Lấy PCA T²+Q với ngưỡng chỉnh bằng kiểm định chéo trên lô chuẩn làm bộ phát hiện chính; giữ phần gọi tên của
   `golden_lot` (đúng 97 %) để giải thích lô khác ở chất gì.
2. Bỏ sàn cứng tương quan 0,80.
3. `lab_tools_compare` và `lab_tools_subtract` báo nhầm 63–96 %: chúng chỉ để so hai phổ bằng tay. Giao diện phải nói
   rõ điều đó và không được đưa ra kết luận về lô.
4. Bộ giấu kín cũ nay thành DEV; khóa một bộ mới, ít nhất 4 lab, trước khi sửa mã.
