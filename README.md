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

- Mặc định gọi `claude -p` (gói Claude đang đăng nhập trên máy), không công cụ, không MCP. Ở máy không có `claude`
  CLI (dự án khách) thì chọn Claude API hoặc DeepSeek bằng biến môi trường lúc chạy app:

  | Biến | Ý nghĩa | Mặc định |
  |---|---|---|
  | `ONTO_MODEL_PROVIDER` | `claude_cli`, `anthropic` hoặc `deepseek` | `claude_cli` |
  | `ONTO_CLAUDE_MODEL` | model cho `claude_cli` và `anthropic` | CLI tự chọn; API: `claude-opus-5-5` |
  | `ANTHROPIC_API_KEY` | khoá Claude API (hoặc đăng nhập bằng `ant auth login`) | — |
  | `ONTO_EFFORT` | độ sâu suy nghĩ cho `anthropic`: `low`, `medium`, `high`, `xhigh`, `max` | `high` |
  | `DEEPSEEK_API_KEY` | khoá DeepSeek; bắt buộc khi gọi `api.deepseek.com` | — |
  | `ONTO_DEEPSEEK_BASE_URL` | máy chủ kiểu OpenAI tự host (vLLM, Ollama...) | `https://api.deepseek.com` |
  | `ONTO_DEEPSEEK_MODEL` | tên model | `deepseek-v4-pro` |

  Ví dụ: `ONTO_MODEL_PROVIDER=anthropic ANTHROPIC_API_KEY=... scripts/run.sh`. Khoá chỉ đọc từ biến môi trường, không
  ghi ra file hay giao diện. Cấu hình sai chỉ báo lỗi khi bấm Đề xuất.
- **Tài liệu được gửi nguyên văn tới nhà cung cấp đã chọn** (Anthropic, DeepSeek hoặc máy chủ tự host). Chọn nhà cung
  cấp mà khách đã đồng ý.
- Claude API bật dự phòng phía máy chủ khi Claude từ chối; nếu vẫn bị từ chối hoặc kết quả bị cắt vì quá dài, việc
  đề xuất báo lỗi thay vì lưu kết quả dở.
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

Tài liệu gửi tới nhà cung cấp model đã chọn để đề xuất. Đừng đưa vào đây dữ liệu cá nhân của khách (CCCD, doanh thu thật).

## Cho agent đọc ontology

Đăng ký máy chủ MCP (kiểu stdio, lệnh `onto-mcp`) với Claude Code:

```bash
claude mcp add ontology-studio -- uv --directory <đường dẫn repo> run onto-mcp
```

Máy chủ chỉ đọc các bản đã chốt (`versions/vN.json`), không bao giờ trả mục chờ duyệt hay đã duyệt mà chưa chốt.
Công cụ: `danh_sach_bo`, `tim`, `xem_muc`, `lien_quan`. Mỗi lời gọi `tim`, `xem_muc`, `lien_quan` được ghi vào
`workspaces/<bộ>/mcp_log.jsonl`.

## Triển khai server

Chạy Ontology Studio trên server Linux cho nhiều người dùng (`ONTO_MODE=server`), đặt sau Caddy HTTPS. Ứng dụng không
cần truy cập mạng ngoài ngoại trừ API của nhà cung cấp model đã chọn.

> **Lưu ý:** chỉ chạy một worker (`--workers 1`) vì khoá ghi dữ liệu nằm trong một tiến trình. Không nhân bản nhiều
> container `studio` cùng gắn một thư mục `/data`.

Các bước cho FDE:

1. **Tạo khoá phiên `ONTO_SECRET_KEY`** (ít nhất 32 byte, giữ bí mật, không commit):

   ```bash
   openssl rand -hex 32
   ```

2. **Chọn nhà cung cấp model và cấu hình `.env`** ở thư mục chứa `docker-compose.yml` (chế độ server không dùng được
   `claude_cli`; chọn `anthropic` hoặc `deepseek`):

   ```dotenv
   ONTO_DOMAIN=studio.cong-ty.vn
   ONTO_PUBLIC_URL=https://studio.cong-ty.vn
   ONTO_SECRET_KEY=<chuỗi vừa tạo ở bước 1>

   # Chọn một trong hai nhà cung cấp:
   ONTO_MODEL_PROVIDER=anthropic
   ANTHROPIC_API_KEY=<khoá Claude API>
   # Hoặc DeepSeek / máy chủ kiểu OpenAI tự host:
   # ONTO_MODEL_PROVIDER=deepseek
   # DEEPSEEK_API_KEY=<khoá DeepSeek>
   # ONTO_DEEPSEEK_BASE_URL=https://api.deepseek.com
   ```

3. **Tạo tài khoản quản trị đầu tiên** (không có tài khoản hay mật khẩu mặc định; mật khẩu tối thiểu 12 ký tự). Chọn
   một trong hai cách:
   - **Cách (a) — tự tạo lúc khởi động (một lệnh `up`):** thêm `ONTO_INIT_ADMIN_USER=admin` vào `.env`, tạo file
     `init_admin_password.txt` (không commit) chứa đúng mật khẩu quản trị đầu tiên rồi giới hạn quyền đọc. Studio chỉ
     tạo tài khoản này khi `/data/nguoi-dung.json` chưa có tài khoản nào; sau khi đã tạo và đăng nhập được, xoá
     `init_admin_password.txt` và bỏ `ONTO_INIT_ADMIN_USER` khỏi `.env`.
   - **Cách (b) — tạo tay bằng CLI trước khi `up`:** tạo một file `init_admin_password.txt` trống (hoặc bỏ khối
     `secrets` trong `docker-compose.yml`), rồi chạy:

     ```bash
     docker compose run --rm studio uv run onto-user add <tên> --vai-tro quan_tri
     ```

   Compose gán Caddy địa chỉ cố định `172.28.0.10` trong mạng riêng và đặt `ONTO_TRUSTED_PROXY` theo địa chỉ đó, để
   Studio thấy IP thật của người dùng. Đổi dải mạng thì đổi cả hai; nếu để trống, giới hạn đăng nhập sai theo IP sẽ tính
   chung cho mọi người (vì ai cũng đến từ Caddy).

4. **Khởi chạy Studio và Caddy HTTPS** (trỏ DNS của `ONTO_DOMAIN` về server và mở cổng 80, 443):

   ```bash
   docker compose up -d --build
   ```

   Mở `ONTO_PUBLIC_URL` trên trình duyệt và đăng nhập bằng tài khoản quản trị vừa tạo.

5. **Tạo tài khoản cho từng người** với vai trò `xem`, `duyet` hoặc `quan_tri`:
   - Trên giao diện web: vào màn **Tài khoản** (chỉ hiện với `quan_tri`).
   - Hoặc qua dòng lệnh trên server:

     ```bash
     docker compose exec studio uv run onto-user add <tên> --vai-tro duyet --ten-hien-thi "Nguyễn Văn A"
     docker compose exec studio uv run onto-user list
     ```

6. **Sao lưu dữ liệu `/data`** (volume `onto_data`, chứa mọi bộ ontology và file `nguoi-dung.json`):

   ```bash
   docker run --rm -v "$(basename "$PWD")_onto_data:/data:ro" -v "$PWD:/backup" \
     alpine tar czf "/backup/onto-data-$(date +%Y%m%d).tar.gz" -C /data .
   ```

## Test

```bash
uv run pytest
```
