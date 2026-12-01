# PAPER_ACCEPTANCE_CONTRACT

Theo Phase 1.5 của skill `paper-writing` (ARIS): danh sách khẳng định kiểm được bằng cách đọc ba bài và repo. Lập trước khi
viết, chấm sau khi viết.

status: chưa thương lượng với reviewer khác họ model (máy không có Codex MCP). Ngày 2026-12-01 hai agent Claude mới, không biết ngữ cảnh, đã kiểm: một agent mở trang abstract của 15 trích dẫn (khẳng định 8, 9), một agent đối chiếu ba bài với mã (khẳng định 1–7, 10–15). Các lỗi họ tìm ra đã được sửa trong ba bài; chưa có vòng kiểm thứ hai sau khi sửa.

| # | Khẳng định | Kiểm bằng |
|---|---|---|
| 1 | Không bài nào chứa số đo chất lượng (precision, recall, độ đúng, thời gian duyệt, tỉ lệ đồng ý) của Ontology Studio | Đọc ba bài |
| 2 | Mọi con số về hệ thống (60.000 ký tự, 60 mục, 200 mã, 8 ký tự, 10 kết quả, 30 ngày, 20 từ khoá, 60 giây) khớp mã ở `db0e599` | Đối chiếu `studio/` |
| 3 | Số test ghi đúng: 425 test, lần chạy đầy đủ qua 424, trượt 1 test không ổn định | Kết quả `uv run pytest` |
| 4 | Tóm tắt của bài 1 và bài 2 nói rõ chưa có đánh giá thực nghiệm | Đọc tóm tắt |
| 5 | Bài 2 đánh dấu mọi ô kết quả là chưa có số liệu; không ô nào có số | Đọc mục 6 bài 2 |
| 6 | Luận điểm "câu trích có thật" không bị viết thành "mục đúng"; giới hạn này được nêu ở cả ba bài | Đọc ba bài |
| 7 | Bài nêu `approved.yaml` chứa mục đã duyệt chưa chốt, nên bất biến "chỉ bản chốt" chỉ đúng cho đường MCP | Đọc bài 1, bài 2 |
| 8 | Mọi paper được trích nằm trong danh sách đã kiểm abstract; không bài [UNVERIFIED] nào được trích | So với tài liệu kiểm tính mới |
| 9 | Câu mô tả từng paper liên quan không vượt quá điều tài liệu kiểm tính mới ghi | So từng dòng |
| 10 | Luận điểm tính mới ghi rõ phạm vi: "trong các paper tìm được", "chỉ đọc abstract" | Đọc bài 1, bài 2 |
| 11 | Phần giới hạn nêu ít nhất bốn giới hạn thật lấy từ mã (chỉ sửa tên và định nghĩa; không thêm tay, không gộp; một worker; trùng theo mã) | Đọc bài 1, bài 2 |
| 12 | Việc thử DBHub với ba database được ghi là lời ghi của repo ngày 2026-11-30, không phải đo lại | Đọc bài 1, bài 2 |
| 13 | Thuế hộ kinh doanh được viết là bối cảnh dự định, không phải nơi đã đánh giá | Đọc ba bài |
| 14 | Mỗi tên hàm, tên tệp, tên công cụ MCP được nhắc đều tồn tại trong repo | `grep` |
| 15 | Bài blog không hứa tính năng repo chưa có (chính sách theo agent, semantic layer, xuất OWL) | Đọc bài 3 |
