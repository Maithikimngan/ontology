# PAPER_PLAN: Ontology Studio

Lập theo skill `paper-plan` của ARIS (bản SuperARIS ghim, commit `8f49392`), áp cho ba bài: demo paper, bản thảo paper
nghiên cứu, bài blog. Nguồn chứng cứ là repo `Maithikimngan/ontology` ở commit `db0e599` (ngày 2026-12-01).

## Câu đóng góp (một câu)

Ontology Studio là một vòng khép kín từ tài liệu nghiệp vụ và cấu trúc database tới AI agent, trong đó mỗi mục ontology
phải có câu trích được mã kiểm bằng so khớp chuỗi, người duyệt quyết định từng mục và quyết định không bị ghi đè khi chạy
lại, agent chỉ đọc bản đã chốt qua MCP và nhận "chưa có" thay vì câu đoán, còn các câu agent tìm trượt quay về người duyệt.

## Kho chứng cứ

| Mã | Chứng cứ | Ở đâu | Loại |
|---|---|---|---|
| E1 | Mục có câu trích không tìm thấy bị loại; quan hệ trỏ tới mã không có bị loại | `studio/extract.py` hàm `verify`; `studio/sources.py` hàm `locate`; test `test_propose_keeps_only_real_quotes`, `test_propose_cau_truc_giu_trich_that_loai_bia` | Mã + test |
| E2 | Đề xuất mới không ghi đè mục đã có mã | `studio/store.py` hàm `add_items`; test `test_add_items_never_overwrites_reviewed`, `test_propose_doc_lai_cau_truc_giu_muc_da_duyet` | Mã + test |
| E3 | Mục "các nguồn nói khác nhau" phải có căn cứ mới đồng ý được; mỗi quyết định ghi người, thời điểm, giá trị trước khi sửa | `store.decide`; test `test_contradiction_needs_basis`, `test_decisions` | Mã + test |
| E4 | Máy chủ MCP chỉ đọc `versions/vN.json`, trả "Chưa có trong ontology bản vN" khi không có kết quả | `studio/query.py`; test `test_khong_lo_muc_chua_chot`, `test_chua_chot` | Mã + test |
| E5 | Từ khoá `tim` trượt trong 30 ngày, còn trượt trên bản mới nhất, hiện cho người duyệt (tối đa 20) | `studio/mcp_log.py` hàm `cau_truot`; `tests/test_mcp_log.py` | Mã + test |
| E6 | Đọc cấu trúc database bằng hai câu `SELECT` cố định trên bảng hệ thống, lọc biến môi trường | `studio/db_mcp.py`, `studio/cau_truc.py`; `tests/test_db_mcp.py`, `tests/test_cau_truc.py` | Mã + test |
| E7 | DBHub 2.1.0 đã thử với SQL Server 2022, PostgreSQL 16, MySQL 8.4 ngày 2026-11-30 | `README.md` | Lời ghi của tác giả repo, chưa chạy lại |
| E8 | Bộ test: 425 test; lần chạy đầy đủ ngày 2026-12-01 qua 424, trượt 1 (`test_jobs_start_by`, chạy riêng 3 lần đều qua) | `uv run pytest` ở commit `db0e599` | Đo lại trong phiên này |
| E9 | So với 11 paper gần nhất, không bài nào làm trọn vòng | `docs/2026-11-30-kiem-tra-tinh-moi-paper.md` | Kiểm bằng trang abstract, chưa đọc toàn văn |

**Chưa có chứng cứ (không được viết như đã có):** mọi số đo về chất lượng đề xuất, precision/recall của phép kiểm câu
trích, công người duyệt, độ đúng của agent, tỉ lệ lấp lỗ hổng; mọi triển khai với người dùng thật.

## Ma trận luận điểm và chứng cứ

| Luận điểm | Chứng cứ | Dùng ở bài nào | Trạng thái |
|---|---|---|---|
| C1. Hệ thống ép được "mục nào cũng có câu trích tồn tại trong nguồn" bằng mã, không dựa vào model | E1 | Cả ba | Đủ (ở mức bất biến của mã) |
| C2. Quyết định của người sống qua các lần chạy lại | E2, E3 | Cả ba | Đủ |
| C3. Agent chỉ thấy bản đã chốt qua MCP và nhận "chưa có" thay vì câu đoán | E4 | Cả ba | Đủ, kèm ghi chú `approved.yaml` là đường ra thứ hai chứa mục chưa chốt |
| C4. Câu agent tìm trượt quay về người duyệt | E5 | Cả ba | Đủ (cơ chế); chưa đo hiệu quả |
| C5. Đọc cấu trúc database mà không đọc dòng dữ liệu | E6, E7 | Demo, paper | Đủ (thiết kế + test); E7 là lời ghi |
| C6. Chưa paper nào tìm được làm trọn vòng này | E9 | Demo, paper | Có điều kiện: chỉ đọc abstract |
| C7. So khớp chuỗi đủ thay LLM chấm và rẻ hơn | Chưa có | Paper (thành câu hỏi nghiên cứu RQ1) | **Thiếu**, viết thành kế hoạch |
| C8. Duyệt + chỉ đưa bản chốt giúp agent sai ít hơn | Chưa có | Paper (RQ3) | **Thiếu**, viết thành kế hoạch |

## Cấu trúc từng bài

**Bài 1, demo paper** (khoảng 4 trang, kiểu demo track ISWC/ESWC/K-CAP): Tóm tắt; 1 Giới thiệu; 2 Hệ thống; 3 Kịch bản
trình diễn; 4 Công trình liên quan (một bảng so sánh); 5 Giới hạn và việc tiếp theo; Tài liệu tham khảo. Hình 1: vòng
khép kín. Bảng 1: so sánh với công trình gần nhất.

**Bài 2, bản thảo paper nghiên cứu**: Tóm tắt; 1 Giới thiệu (đóng góp, câu hỏi nghiên cứu); 2 Công trình liên quan (theo
nhóm phương pháp); 3 Bài toán và bốn bất biến; 4 Hệ thống; 5 Điều đã kiểm được hôm nay; 6 Kế hoạch đánh giá (chưa chạy,
bảng kết quả để trống có đánh dấu); 7 Giới hạn và mối đe doạ tới tính hợp lệ; 8 Kết luận.

**Bài 3, blog**: mở bằng vấn đề của agent thiếu ngữ cảnh nghiệp vụ; bốn luật của Studio; một ví dụ đi hết vòng; phần chưa
làm được; cách chạy thử.

## Kế hoạch trích dẫn

Chỉ dùng 11 paper đã kiểm trang abstract trong `docs/2026-11-30-kiem-tra-tinh-moi-paper.md`, cộng ViLO và Vietnamese Legal
Ontology. Không trích các bài gắn nhãn [UNVERIFIED] ở tài liệu đó (Text2Onto, OntoChat, Ontogenia, NeOn-GPT, OLLM,
LLMs4OL, RARR, ALCE, Direct Mapping, BootOX, Ontop) cho tới khi được kiểm. Mọi câu mô tả một paper chỉ nói điều đọc được
từ abstract.

## Lệch so với pipeline ARIS gốc

| Bước ARIS | Làm gì ở đây | Lý do |
|---|---|---|
| Đầu ra LaTeX tiếng Anh, biên dịch PDF | Markdown tiếng Việt, không biên dịch | Người dùng chọn; máy không có `pdflatex` |
| Reviewer là model khác họ qua Codex MCP | Agent Claude mới, không biết ngữ cảnh | Máy không có `codex`; đây không phải kiểm chéo giữa hai họ model |
| `paper-figure` sinh hình từ số liệu | Một sơ đồ Mermaid | Chưa có số liệu để vẽ |
| Team ba vai thường trú của SuperARIS | Một phiên Claude Code | Người dùng chọn không cài Herdr |
