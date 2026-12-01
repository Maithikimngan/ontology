# Bài viết về Ontology Studio và tài liệu đi kèm

Thư mục này gom bản thảo, ảnh, báo cáo chấm và dữ liệu thử nghiệm của các bài viết về Ontology Studio, trạng thái ngày
2026-12-01. Bản tóm tắt kết quả chấm gần nhất: `../docs/2026-12-01-ket-qua-cham-demo-paper.md`.

| Tệp, thư mục | Nội dung | Trạng thái |
|---|---|---|
| `1-demo-paper.md`, `hinh/` | Bản thảo demo paper (tiếng Việt) và bảy ảnh giao diện | Bản mới nhất; đã qua ba lượt chấm, các sửa sau lượt cuối chưa được chấm lại |
| `2-paper-nghien-cuu.md` | Bản thảo paper nghiên cứu | Viết trước khi có cờ mâu thuẫn, máy chấm và giữ bản tài liệu; chưa cập nhật theo ba cơ chế này |
| `3-blog.md` | Bài blog | Như trên |
| `ccfa-review-reports/` | Báo cáo chấm đầy đủ của hai bài | Demo paper: so ba bản; paper nghiên cứu: một lượt |
| `NOVELTY_REPORT.md`, `NOVELTY_DOSSIER.md` | Bốn lượt kiểm tính mới và hồ sơ gửi người chấm | |
| `review-traces/` | Câu trả lời nguyên văn của `gemini-4-neon-xhigh` (qua Antigravity) ở bốn lượt | |
| `PAPER_PLAN.md`, `PAPER_ACCEPTANCE_CONTRACT.md` | Kế hoạch và danh sách khẳng định kiểm được, lập lúc bắt đầu viết | Chưa cập nhật theo kết quả thử nghiệm |
| `tai-lieu-mau/` | Bộ tài liệu mẫu tự soạn cho một công ty giả định, và bản PDF hai cột | Số liệu pháp lý trong đó là minh hoạ |
| `experiments/` | Script, kết quả thô (`ket-qua/`) và cách chạy lại (`README.md`) | |
| `experiments/workspaces/demo-sau-buoc-2/` | Workspace ngay sau bước 2 của kịch bản, để mở khi trình diễn | Các workspace khác tạo lại được bằng script nên không lưu ở đây |

## Chạy lại thử nghiệm từ repo này

Các script và `experiments/README.md` được viết khi thư mục này nằm cạnh thư mục mã, nên trong lệnh có `../ontology/`.
Khi chạy từ repo, thay `../ontology/` bằng `../../` (gốc repo). `experiments/common.py` tự tìm thư mục mã ở cả hai cách
đặt. Ví dụ, mở workspace trình diễn:

    ONTO_DATA=$PWD/paper/experiments/workspaces/demo-sau-buoc-2 ONTO_CHAM_MODEL=haiku scripts/run.sh

Các thử nghiệm gọi model thật qua `claude` CLI (và Ollama cho model nhỏ); mỗi lượt tốn vài USD và vài phút.
