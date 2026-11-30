# Ontology Studio

Bỏ tài liệu nghiệp vụ vào, máy đề xuất ontology (thực thể, thuộc tính, quan hệ, trạng thái, luật nội bộ, quy định
pháp luật), mỗi mục kèm câu trích nguyên văn. Người duyệt từng mục, chốt phiên bản, xuất YAML cho AI agent dùng.

## Chạy

```bash
uv sync
scripts/service.sh install   # chạy nền, tự bật khi đăng nhập; mở http://127.0.0.1:8030
# hoặc chạy tay: scripts/run.sh
```

## Cách dùng

1. **Tạo bộ** (mỗi nghiệp vụ một bộ, ví dụ "Quy trình nhận hàng", "Chính sách đổi trả").
2. **Tải tài liệu** (.md, .txt, .pdf có chữ, .docx) rồi bấm **Đề xuất ontology**. Mất vài phút.
3. **Duyệt**: Đồng ý, Sửa (sửa tên, định nghĩa; lưu xong tính là đã duyệt), Bỏ, Mở lại. Mục "Các nguồn nói khác
   nhau" phải ghi căn cứ mới được đồng ý.
4. **Chốt phiên bản** khi xong một đợt; so hai bản để xem thêm, bớt, đổi gì; tải YAML của từng bản.

## Cách máy đề xuất

- Gọi `claude -p` (gói Claude đang đăng nhập trên máy), không công cụ, không MCP. Đổi model: biến `ONTO_CLAUDE_MODEL`.
- Tài liệu dài được chia khối khoảng 60.000 ký tự; lần chạy sau biết các mục đã có nên không đề xuất lại.
- **Chống bịa:** mục có câu trích không tìm thấy trong tài liệu bị loại; quan hệ trỏ tới thực thể không có bị loại.
  Danh sách mục bị loại hiện ở mục Tài liệu.
- Đề xuất mới không bao giờ ghi đè mục người đã duyệt, sửa hay bỏ.

## Dữ liệu

`workspaces/<bộ>/` (ngoài git; đổi chỗ bằng `ONTO_DATA`):

| Tệp | Nội dung |
|---|---|
| `ontology.json` | Mọi mục, trạng thái, lịch sử quyết định |
| `approved.yaml` | Mục đã duyệt hiện tại, cho agent đọc |
| `sources/` | Tài liệu gốc và bản chữ |
| `versions/vN.json`, `vN.yaml`, `index.json` | Các bản đã chốt |

Tài liệu gửi tới Claude để đề xuất. Đừng đưa vào đây dữ liệu cá nhân của khách (CCCD, doanh thu thật).

## Cho agent đọc ontology

Đăng ký máy chủ MCP (kiểu stdio, lệnh `onto-mcp`) với Claude Code:

```bash
claude mcp add ontology-studio -- uv --directory <đường dẫn repo> run onto-mcp
```

Máy chủ chỉ đọc các bản đã chốt (`versions/vN.json`), không bao giờ trả mục chờ duyệt hay đã duyệt mà chưa chốt.
Công cụ: `danh_sach_bo`, `tim`, `xem_muc`, `lien_quan`. Mỗi lời gọi `tim`, `xem_muc`, `lien_quan` được ghi vào
`workspaces/<bộ>/mcp_log.jsonl`.

## Test

```bash
uv run pytest
```
