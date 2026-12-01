# Kết quả chấm demo paper, bản thứ ba (2026-12-01)

Ghi lại kết quả lượt chấm thứ ba của bản thảo demo paper về Ontology Studio, và những việc còn lại. Bản thảo và các báo
cáo chấm đầy đủ nằm ngoài repo này, trong thư mục làm việc `ontology-paper/` trên máy tác giả.

Điểm chung vẫn là 5/10 nhưng lần này sát mức 6, và thứ duy nhất chặn mức 6 là repo trên GitHub đang để riêng tư. Tính mới
vẫn là 5/10.

## Trạng thái mã trên GitHub

- Nhánh `main` và `bo-sung-demo` đã được đẩy lên; commit mã mới nhất tại thời điểm chấm là `65def14`.
- Repo đang để riêng tư, nên người ngoài chưa xem được mã, trong khi bài viết "mã nguồn công khai". Thư mục `docs/` có các
  ghi chú riêng cần xem lại trước khi mở repo.

## Cách chấm

Bản sửa do Claude viết, nên điểm lấy từ hai người chấm không tham gia sửa:

- Một agent Claude ngữ cảnh mới: đọc mã, chạy bộ test, đối chiếu từng câu của bài với mã và dữ liệu, tự viết script thử
  phá quy tắc ghi căn cứ.
- `gemini-4-neon-xhigh` qua Antigravity: chỉ đọc bản thảo, không xem điểm các lượt trước.

## Điểm của bản thứ ba

| Chiều | Agent Claude | Gemini | Tổng hợp | Lần trước |
|---|---|---|---|---|
| Tính mới | không chấm | 3 | 3 | 3 |
| Tính đúng đắn | 4 | 3 | 4 | 3 |
| Chứng cứ | 4 | 3 | 4 | 3 |
| Ý nghĩa | không chấm | 3 | 3 | 3 |
| Rõ ràng | 4 | 4 | 4 | 4 |
| Chạy lại được | 3 | 2 | 3 | 3 |
| Giới hạn | 4 | 4 | 4 | 4 |
| **Điểm chung (thang 10)** | | **5, ghi "sát mức 6"** | **5** | 5 |

Tính đúng đắn và chứng cứ lấy 4 theo agent Claude, vì nó đọc được mã còn Gemini chỉ đọc bản thảo:

- Quy tắc "phải ghi căn cứ" đứng vững qua 3.888 chuỗi thao tác thử phá.
- Mọi con số trong bài khớp dữ liệu, và cả bảy ảnh khớp chú thích.
- Cả chín bước của kịch bản đều có dữ liệu chạy thật, và cổng câu trích đã được thấy loại mục.

Tính mới: bốn lượt chấm liên tiếp đều cho 5/10, khuyến nghị tiếp tục nhưng thận trọng, và chỉ đủ cho demo hoặc system
track. Chưa paper nào chứa trọn vòng; hệ thống gần nhất là Colrows, một sản phẩm thương mại mã đóng.

## Hai người chấm còn nêu gì

1. **Repo riêng tư.** Gemini xếp đây là vấn đề nặng nhất với một demo paper.
2. **Cơ chế cờ còn vài trường hợp cạnh.** Phép so trùng câu trích có thể bỏ sót một chỗ nói khác mới, hoặc mở nhầm cờ đã
   xử lý. Trong chính lượt chạy của bài, một mục có trước cờ đã được duyệt hàng loạt mà không có căn cứ.
3. **Hai chỗ viết quá.** Bài kết luận model nhỏ "dùng được" trong khi dữ liệu chỉ cho thấy cổng chặn phần lớn đầu ra của
   nó. Bài viết "người xem mọi mục" trong khi 80 trên 83 mục của bản v2 được duyệt bằng nút "Duyệt tất cả".
4. **Cho demo track:** cần video trình diễn, bản tiếng Anh, và một ví dụ YAML cùng một câu trả lời của agent trong bài.

## Đã sửa ngay sau lượt chấm

Các sửa này chưa được chấm lại.

- **Mã (commit `65def14`):** cờ tự gắn xét cả mục có trước cờ; mục model đề xuất lại dưới mã cũ không còn kéo cờ; lỗi làm
  `test_jobs_start_by` thỉnh thoảng trượt đã hết. Bộ test là 456, qua cả 456 trong ba lần chạy liên tiếp.
- **Bài:** bỏ kết luận "model nhỏ dùng được" và ghi rõ chưa xem chất lượng các mục nó được nhận; ghi thẳng con số 80 trên
  83 mục duyệt bằng nút hàng loạt; sửa câu lỗi thời; ghi rõ lượt chạy dùng commit nào; thêm các giới hạn còn thiếu; đánh
  lại số hình theo thứ tự nhắc tới.

Phần còn lại của mục 2 ở trên (so trùng câu trích) mới được ghi vào phần giới hạn của bài, chưa vá trong mã.

## Kết quả chạy thật được dùng trong bài

Tất cả trên bộ tài liệu mẫu tự soạn (ba tài liệu quy trình và một tệp `.sql`, khoảng 9.000 ký tự), mỗi điều kiện một lượt.

| Lượt chạy | Kết quả |
|---|---|
| Kịch bản chín bước qua API của ứng dụng, bước đề xuất có máy chấm | 146 mục, 0 mục bị loại, 5 cờ (3 do model báo, 2 do hệ thống tự gắn), máy chấm nghi ngờ 1 mục |
| Đề xuất lần hai trong cùng kịch bản | Không đổi mục cũ, cờ đã xử lý vẫn đóng; thêm 57 mục và 2 cờ |
| Chốt | Bản v1 có 29 mục, bản v2 có 83 mục |
| Agent thật hỏi qua `onto-mcp` | Câu có trong ontology: trả lời kèm câu trích và căn cứ người duyệt đã ghi. Câu không có: trả lời "bản v2 chưa có", từ khoá hiện trong danh sách lỗ hổng |
| Các model Claude, mười lượt đề xuất | 1.249 mục được nhận, 0 mục bị loại |
| `qwen2.5:3b` chạy trên máy, qua ứng dụng | 6 mục được nhận, 25 mục bị loại (24 vì câu trích, 1 quan hệ treo) |
| `qwen2.5:3b` chạy trên máy, gọi thẳng hàm | 4 mục được nhận, 101 mục bị loại (29 vì câu trích, 72 vì trùng mã) |

## Việc còn lại

1. **Mở repo sang công khai**, sau khi xem lại `docs/`. Xong thì xoá ghi chú "repo đang riêng tư" ở đầu bài.
2. **Chốt nơi nộp**, để chuyển bài sang tiếng Anh và đúng mẫu.
3. **Quay video trình diễn** theo chín bước của kịch bản.
4. **Vá phần còn lại của phép so trùng câu trích**, hoặc giữ nguyên như một giới hạn đã nêu.

Nên dừng chấm lại cho tới khi việc 1 và 2 xong: những gì còn kéo được điểm đều nằm ngoài việc sửa chữ.
