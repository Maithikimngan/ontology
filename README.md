# VerbaOnto

Bỏ tài liệu nghiệp vụ vào, máy đề xuất ontology (thực thể, thuộc tính, quan hệ, trạng thái, luật nội bộ, quy định
pháp luật), mỗi mục kèm câu trích nguyên văn. Người duyệt từng mục, chốt phiên bản, xuất YAML cho AI agent dùng.

Tên cũ: Ontology Studio. Tên gói Python (`studio`), lệnh `onto-mcp` và tên MCP server `ontology-studio` giữ nguyên để
không làm hỏng cài đặt đang có.

Người sửa mã đọc thêm [docs/kien-truc.md](docs/kien-truc.md): các module, luồng dữ liệu, bất biến và ranh giới an toàn.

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
   nhau", và mục đang có chỗ tài liệu khác nói khác, phải ghi căn cứ mới được đồng ý hay sửa.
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
  | `ONTO_CHAM` | `1`: mặc định tích ô "Nhờ máy chấm đọc lại" khi đề xuất | tắt |
  | `ONTO_CHAM_MODEL` | model riêng cho bước máy chấm, cùng nhà cung cấp (thường là model rẻ hơn) | model đề xuất |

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
- **Chỗ nói khác mục đã có:** khi bộ đã có mục (từ khối thứ hai của lượt đầu trở đi), model thấy định nghĩa (120 ký
  tự đầu) của các mục đã có. Khi khối đang đọc nói khác một mục đã có, model không đề xuất lại mà báo một cờ kèm câu
  trích; cờ có câu trích không tìm thấy, hoặc trích lại chính câu mà mục đang trích, bị loại. Cờ không đổi mục; nó hiện
  trên thẻ của mục, và mục chỉ được đồng ý hay sửa khi người duyệt ghi căn cứ (bỏ mục không đóng cờ, và mục đang bị bỏ vẫn nhận cờ). Chạy
  lại không thêm cờ trùng câu trích với cờ đã có (cùng tệp, câu này nằm trong câu kia). Mục nào mà câu trích chính là
  một chỗ đã bị báo nói khác (dù mục có trước hay có sau cờ) thì nhận một cờ trỏ về mục kia; cờ như vậy không sinh tiếp. Mục đã duyệt mà có cờ tới sau vẫn giữ trạng thái đã duyệt; màn hình chốt báo
  số mục như vậy, bản chốt mang theo chỗ nói khác để agent thấy cảnh báo khi xem mục, và "Xem khác nhau" tính cảnh báo
  mới hay cảnh báo đã hết là một thay đổi chưa chốt. Hai chỗ nói khác nhau nằm
  trong cùng một khối thì không thành cờ; model gắn mức "các nguồn nói khác nhau" cho mục.
- **Máy chấm (tuỳ chọn):** tích "Nhờ máy chấm đọc lại" trước khi bấm Đề xuất. Một model đọc lại từng mục chờ duyệt
  (20 mục một lời gọi) và đánh dấu mục có định nghĩa không khớp tài liệu. Máy chấm không loại mục và không đổi trạng
  thái; nhận xét chỉ hiện cho người duyệt, bị xoá khi mục được sửa, và không được ghi cho mục bị sửa trong lúc máy
  chấm đang chạy. So khớp câu trích vẫn là cổng duy nhất.
- **Giữ bản tài liệu theo lượt:** mỗi lượt đề xuất giữ một bản chữ của từng tài liệu dưới tên là mã SHA-256 của nó, và
  mỗi mục ghi mã đó. Khi tài liệu bị tải lại hoặc gỡ, thẻ của mục báo câu trích còn hay mất trong bản hiện tại. Thẻ có
  đường mở bản lúc đề xuất (cần quyền duyệt, vì nó trả nguyên văn tài liệu). Gỡ tài liệu không xoá bản đã giữ; muốn xoá hẳn thì xoá tệp trong `sources/ghim/`. Trong lúc
  đang đề xuất, máy chủ từ chối tải lên, gỡ tài liệu và lưu cấu trúc.

## Dữ liệu

`workspaces/<bộ>/` (ngoài git; đổi chỗ bằng `ONTO_DATA`):

| Tệp | Nội dung |
|---|---|
| `ontology.json` | Mọi mục, trạng thái, lịch sử quyết định; cờ mâu thuẫn (`flags`); nhận xét của máy chấm (`cham`) |
| `approved.yaml` | Mục đã duyệt hiện tại, cho agent đọc |
| `sources/` | Tài liệu gốc và bản chữ |
| `sources/ghim/<sha256>.txt` | Bản chữ của tài liệu tại từng lượt đề xuất |
| `versions/vN.json`, `vN.yaml`, `index.json` | Các bản đã chốt |

Tài liệu gửi tới nhà cung cấp model đã chọn để đề xuất. Đừng đưa vào đây dữ liệu cá nhân của khách (CCCD, doanh thu thật).

## Đọc cấu trúc dữ liệu

Khi tri thức nghiệp vụ nằm trong database (ví dụ hệ thống VB6 cũ), tab Tài liệu có khu **Cấu trúc dữ liệu**. Máy chỉ
giữ tên bảng, tên cột, kiểu, cờ khoá và chú thích (tối đa 150 ký tự); không dòng dữ liệu nào của khách được đọc, lưu
hay gửi tới model.

- **Từ tệp:** `.sql` (chỉ hiểu `CREATE TABLE`, khoá ngoại, `COMMENT ON`; tối đa 5 MB; câu khác như `INSERT` chỉ được
  đếm theo loại), `.csv` (chỉ đọc dòng tiêu đề), `.json` (một bản ghi mẫu, tối đa 256 KB). Tệp gốc không được lưu.
- **Từ database đang chạy**, qua một máy chủ MCP database (người quản trị bấm "Đọc cấu trúc").

Sau khi đọc, chọn bảng cần đưa vào bộ (từ 50 bảng trở xuống thì chọn sẵn hết; nhiều hơn thì bắt buộc chọn), bấm
**Lưu vào bộ**, rồi bấm **Đề xuất ontology** như với tài liệu. Kết quả đọc chưa lưu chỉ giữ trong bộ nhớ 10 phút. Đọc lại
cùng tên thì thay văn bản cấu trúc cũ; mục đã duyệt không bị đụng.

### Đọc cấu trúc database

Kết nối chỉ khai trên server, trong tệp `ONTO_DB_SOURCES` (mặc định `<ONTO_DATA>/nguon-du-lieu.json`). Giao diện web
không nhận lệnh, đường dẫn chương trình hay câu SQL; nó chỉ liệt kê tên kết nối.

Ví dụ dùng [DBHub](https://github.com/bytebase/dbhub) (`@bytebase/dbhub`, cần Node.js ≥ 22.5), một máy chủ MCP đọc
được SQL Server, PostgreSQL, MySQL, MariaDB, SQLite:

```json
{
  "kho-ban-le": {
    "loai": "sqlserver",
    "lenh": ["npx", "-y", "@bytebase/dbhub@2.1.0", "--transport", "stdio"],
    "bien_moi_truong": ["DSN"],
    "cong_cu": "execute_sql",
    "tham_so_sql": "sql"
  }
}
```

Chuỗi kết nối đặt trong biến môi trường `DSN` của server (không ghi vào tệp này), ví dụ:

- SQL Server: `sqlserver://<tài khoản>:<mật khẩu>@<máy>:1433/<database>?sslmode=disable`
- PostgreSQL: `postgres://<tài khoản>:<mật khẩu>@<máy>:5432/<database>?sslmode=require`
- MySQL: `mysql://<tài khoản>:<mật khẩu>@<máy>:3306/<database>`

`sslmode=disable` chỉ dùng khi thử trên máy; database thật hãy bật TLS. Ký tự đặc biệt trong mật khẩu phải mã hoá URL (`#` → `%23`, `@` → `%40`). Ghim phiên bản gói (`@2.1.0`), không dùng
`@latest`.

| Trường | Ý nghĩa |
|---|---|
| tên kết nối | chữ thường không dấu, số, gạch ngang (tối đa 41 ký tự) |
| `loai` | `sqlserver`, `postgres`, `mysql` hoặc `sqlite` (SQLite ≥ 3.16) |
| `lenh` | lệnh khởi chạy máy chủ MCP (kiểu stdio) |
| `cong_cu`, `tham_so_sql` | tên công cụ chạy SQL của máy chủ MCP, và tên tham số nhận câu SQL |
| `bien_moi_truong` | **tên** các biến môi trường của server chuyển cho máy chủ MCP (chuỗi kết nối, mật khẩu); giá trị không bao giờ nằm trong tệp này |

- VerbaOnto chỉ gửi hai câu `SELECT` cố định trong mã nguồn, đọc bảng hệ thống (`INFORMATION_SCHEMA`, `sys.extended_properties`,
  `pg_catalog`, `sqlite_master`/`pragma_*`): một câu lấy cột, một câu lấy khoá ngoại. Không câu nào đọc bảng dữ liệu.
- Máy chủ MCP con chỉ nhận các biến môi trường trong danh sách trắng `PATH`, `HOME`, `USER`, `LANG`, `TMPDIR`,
  `NODE_EXTRA_CA_CERTS`, cộng các biến trong `bien_moi_truong` của chính kết nối đó. Khoá model (`ANTHROPIC_*`,
  `DEEPSEEK_*`), biến `ONTO_*` và biến của kết nối khác không bao giờ được chuyển (khai chúng trong `bien_moi_truong`
  thì kết nối bị từ chối).
- **Dùng tài khoản database chỉ đọc được metadata, không đọc được dữ liệu.** Các quyền dưới đây đã thử với DBHub 2.1.0:
  tài khoản đọc đủ bảng, cột, khoá, chú thích, còn `SELECT` vào bảng dữ liệu thì bị từ chối.

  | Database | Quyền cấp cho tài khoản |
  |---|---|
  | SQL Server 2022 | `CREATE USER ... FOR LOGIN ...; GRANT VIEW DEFINITION TO <user>;` (không thêm `db_datareader`) |
  | PostgreSQL 16 | role đăng nhập được, không cấp quyền gì thêm (VerbaOnto đọc `pg_catalog`, mọi role đều thấy) |
  | MySQL 8.4 | `GRANT REFERENCES ON <database>.* TO <user>;` (không cấp `SELECT`) |

- Máy chủ MCP phải trả kết quả dạng JSON (mảng đối tượng, `{"rows": ...}`, `{"columns", "rows"}`, hay dạng của DBHub
  `{"success": true, "data": ...}`), CSV hoặc bảng Markdown có dòng tiêu đề; dạng khác bị từ chối cả, không dùng một
  phần. Quá 60 giây thì dừng và báo lỗi.
- Máy chủ MCP đã thử: DBHub 2.1.0 với SQL Server 2022, PostgreSQL 16, MySQL 8.4 (ngày 2026-11-30); máy chủ giả trong
  `tests/may_chu_db_gia.py` với SQLite.

## Cho agent đọc ontology

Đăng ký máy chủ MCP (kiểu stdio, lệnh `onto-mcp`) với Claude Code:

```bash
claude mcp add ontology-studio -- uv --directory <đường dẫn repo> run onto-mcp
```

Máy chủ chỉ đọc các bản đã chốt (`versions/vN.json`), không bao giờ trả mục chờ duyệt hay đã duyệt mà chưa chốt.
Công cụ: `danh_sach_bo`, `tim`, `xem_muc`, `lien_quan`. Mỗi lời gọi `tim`, `xem_muc`, `lien_quan` được ghi vào
`workspaces/<bộ>/mcp_log.jsonl`.

## Triển khai server

Chạy VerbaOnto trên server Linux cho nhiều người dùng (`ONTO_MODE=server`), đặt sau Caddy HTTPS. Ứng dụng không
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
     `init_admin_password.txt` (không commit) chứa đúng mật khẩu quản trị đầu tiên rồi giới hạn quyền đọc. VerbaOnto chỉ
     tạo tài khoản này khi `/data/nguoi-dung.json` chưa có tài khoản nào; sau khi đã tạo và đăng nhập được, xoá
     `init_admin_password.txt` và bỏ `ONTO_INIT_ADMIN_USER` khỏi `.env`.
   - **Cách (b) — tạo tay bằng CLI trước khi `up`:** tạo một file `init_admin_password.txt` trống (hoặc bỏ khối
     `secrets` trong `docker-compose.yml`), rồi chạy:

     ```bash
     docker compose run --rm studio uv run onto-user add <tên> --vai-tro quan_tri
     ```

   Compose gán Caddy địa chỉ cố định `172.28.0.10` trong mạng riêng và đặt `ONTO_TRUSTED_PROXY` theo địa chỉ đó, để
   VerbaOnto thấy IP thật của người dùng. Đổi dải mạng thì đổi cả hai; nếu để trống, giới hạn đăng nhập sai theo IP sẽ tính
   chung cho mọi người (vì ai cũng đến từ Caddy).

4. **Khởi chạy VerbaOnto và Caddy HTTPS** (trỏ DNS của `ONTO_DOMAIN` về server và mở cổng 80, 443):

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
