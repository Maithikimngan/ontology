# Thiết kế: chạy Ontology Studio trên server cho nhiều người dùng

PO giao ngày 30/11/2026: "chạy trên server cho nhiều người dùng", để FDE dựng Ontology Studio ở hạ tầng của khách,
nơi nhiều người (chuyên gia nghiệp vụ, người duyệt, FDE) cùng mở một trang. PO để Claude quyết cách làm.

## Hiện trạng

- App chỉ nhận yêu cầu có `Host` là `127.0.0.1`/`localhost` (`_local`, `studio/app.py:19`), và chỉ chính trang được ghi
  (`_write_ok`). Không có tài khoản; mọi quyết định duyệt ghi `by="nguoi-duyet"` (`studio/app.py:125`).
- Dữ liệu là file JSON dưới `ONTO_DATA`, ghi nguyên tử bằng `atomic_write`, khoá bằng `threading.RLock` trong một tiến
  trình (`studio/store.py:25`).
- Model gọi qua `studio/models.py`; trên server dùng `anthropic` hoặc `deepseek` (API key), không dùng `claude_cli`.
- Giao diện nạp font từ Google Fonts, icon Lucide từ unpkg, Cytoscape từ cdnjs: server của khách có thể không ra mạng.
- Máy chủ MCP cho agent (`onto-mcp`) chạy stdio trên máy của agent, đọc thẳng `ONTO_DATA`.

## Mục đích

Một FDE dựng được Studio trên một server Linux của khách bằng một lệnh, tạo tài khoản cho từng người, và mỗi người chỉ
làm được việc theo vai trò. Mọi quyết định duyệt ghi đúng tên người đã duyệt.

## Mục tiêu, không làm, chống mục tiêu

Mục tiêu:

1. Đăng nhập bằng tài khoản; ba vai trò: `xem` (đọc mọi màn, tải YAML), `duyet` (thêm vai trò xem: duyệt, sửa, bỏ, chốt
   bản, tải tài liệu, bấm Đề xuất), `quan_tri` (thêm vai trò duyệt: tạo bộ, đọc cấu trúc database, quản lý tài khoản).
2. Lịch sử quyết định và bản chốt ghi tên đăng nhập thật.
3. Chạy trong một container, sau một reverse proxy có HTTPS; không cần mạng ngoài ngoại trừ API của model đã chọn.
4. Chế độ một người trên máy (như hiện nay) vẫn giữ: không bật chế độ server thì không cần đăng nhập.

Không làm (để sau):

- Đăng nhập một lần qua SSO/OIDC của khách (Azure AD, Google Workspace). Thiết kế để thêm sau mà không đổi vai trò.
- Quyền theo từng bộ (giai đoạn 5 của lộ trình).
- Nhiều tiến trình hoặc nhiều server chạy cùng một `ONTO_DATA`.
- Máy chủ MCP cho agent qua HTTP (vẫn stdio, đọc `ONTO_DATA` trên cùng server).

Chống mục tiêu:

- Người chưa đăng nhập đọc hoặc ghi được bất cứ gì ngoài trang đăng nhập.
- Một trang web khác gửi yêu cầu ghi thay người đang đăng nhập (CSRF).
- Mật khẩu hay khoá phiên nằm ở dạng đọc được trong file, log hay giao diện.
- Bật chế độ server mà vẫn còn tài khoản mặc định hay mật khẩu mặc định.
- Vai trò `xem` làm được việc của `duyet` bằng cách gọi thẳng API.

## Các cách đã cân nhắc

| Cách | Đánh đổi | Chọn |
|---|---|---|
| Đặt app sau proxy có xác thực (oauth2-proxy, Basic Auth của nginx), app tin header tên người dùng | Không viết xác thực; nhưng tin header là lỗ hổng nếu ai vào thẳng cổng app, và vẫn phải tự làm vai trò | Không |
| Tài khoản trong app: file người dùng, mật khẩu băm, phiên bằng cookie ký | Tự chủ, chạy không cần hạ tầng xác thực của khách; phải viết cẩn thận | Có |
| Dựa hẳn vào SSO/OIDC | Đúng chuẩn doanh nghiệp; nhưng mỗi khách một nhà cung cấp, FDE không triển khai được trong một buổi | Sau |

## Thiết kế

### Chế độ

`ONTO_MODE=local` (mặc định): giữ nguyên hành vi hiện nay (`_local`, `_write_ok`). `ONTO_MODE=server`: bỏ kiểm `Host`
là localhost, bật xác thực, vai trò, CSRF.

Kiểm khởi động nằm trong hàm `kiem_tra_khoi_dong()` gắn vào `lifespan` của FastAPI (không chạy lúc import, để test
bật chế độ bằng `monkeypatch` rồi dùng `with TestClient(app)`): thiếu `ONTO_SECRET_KEY` (≥32 byte), thiếu
`ONTO_PUBLIC_URL`, hoặc nhà cung cấp model là `claude_cli` → không khởi động, thông báo rõ.

Quản trị đầu tiên (Claude quyết thay PO): không có mật khẩu mặc định. Hai cách, README ghi cả hai:
(a) `ONTO_INIT_ADMIN_USER` + `ONTO_INIT_ADMIN_PASSWORD_FILE` (file chứa mật khẩu ≥12 ký tự, ví dụ docker secret): chỉ
khi `nguoi-dung.json` chưa có tài khoản nào, `lifespan` tạo tài khoản `quan_tri` đó, nên `docker compose up -d` lên ngay
trong một lệnh; (b) `docker compose run --rm studio uv run onto-user add <tên> --vai-tro quan_tri` trước khi `up`.
Không có tài khoản `quan_tri` nào và không có (a) → app vẫn chạy nhưng mọi trang chỉ hiện hướng dẫn tạo quản trị
(không vòng khởi động lại).

### Tài khoản

- File `<ONTO_DATA>/nguoi-dung.json` (nằm trong `workspaces/` đã bị gitignore). CLI `onto-user` và server là hai
  tiến trình, nên mọi đọc-sửa-ghi file này giữ `fcntl.flock` trên `<ONTO_DATA>/.nguoi-dung.lock`, và ghi bằng file tạm
  có tên riêng (kèm PID/UUID) rồi `os.replace`.
- Mỗi tài khoản có `phien_so` (số nguyên): tăng 1 mỗi khi đổi mật khẩu, khoá, mở khoá, đổi vai trò.
- Không cho khoá hay hạ vai trò `quan_tri` đang hoạt động cuối cùng (CLI báo lỗi, API 400); trên web `quan_tri` không tự
  khoá hay tự hạ vai trò chính mình.
  Mỗi tài khoản: `ten` (khớp `^[a-z0-9][a-z0-9._-]{1,40}$`), `ten_hien_thi`, `vai_tro`, `mat_khau_bam` (argon2id qua
  gói `argon2-cffi`), `tao_luc`, `doi_mat_khau_luc`, `khoa` (đúng/sai).
- Quản lý bằng dòng lệnh `uv run onto-user add|passwd|role|lock|list` (nhập mật khẩu ẩn, tối thiểu 12 ký tự); giao diện
  có màn "Tài khoản" cho `quan_tri` làm cùng các việc đó.
- Đăng nhập sai 5 lần trong 15 phút với cặp (tên, IP) → cặp đó bị chặn 15 phút (bảng trong bộ nhớ, dọn mục quá hạn,
  tối đa 10.000 mục; đầy thì bỏ mục cũ nhất). Khoá theo cặp để người khác không cố tình khoá tài khoản quản trị từ máy
  khác. Thông báo chung "Tên hoặc mật khẩu không đúng."; tên không tồn tại vẫn chạy `verify` trên một chuỗi băm hằng để
  thời gian trả lời như nhau. IP lấy từ `X-Forwarded-For` chỉ khi `ONTO_TRUSTED_PROXY` khớp địa chỉ kết nối.

### Phiên và CSRF

- Cookie phiên `onto_phien`: ký bằng `ONTO_SECRET_KEY` (`itsdangerous`), chứa tên, `phien_so` và thời điểm đăng nhập;
  `HttpOnly`, `Secure` (trừ khi `ONTO_COOKIE_INSECURE=1` cho thử nội bộ), `SameSite=Strict`, hết hạn 12 giờ.
- Mỗi yêu cầu, dependency đọc lại tài khoản từ file: không còn, `khoa`, hay `phien_so` trong cookie khác trong file → 401;
  quyền xét theo `vai_tro` hiện tại trong file, không theo cookie.
- Mọi yêu cầu ghi (POST, DELETE) ở chế độ server: phải có header `X-Onto-CSRF` bằng giá trị lấy từ `GET /api/phien`
  (ký từ phiên); `Origin` (nếu có) khớp `ONTO_PUBLIC_URL` sau chuẩn hoá về `scheme://host[:port]` (bỏ `/` cuối, cổng
  mặc định); `Sec-Fetch-Site` là `cross-site` → 403. `GET /api/phien` trả `{ten, ten_hien_thi, vai_tro, csrf}` để giao
  diện ẩn nút người dùng không được dùng.
- Một dependency FastAPI duy nhất `nguoi_dung(request, can: str) -> TaiKhoan` gắn vào mọi route theo bảng quyền dưới
  đây; test duyệt `app.routes` để chắc mỗi route có đúng một mức trong bảng.

### Bảng quyền (vai trò tối thiểu)

| Route | Vai trò |
|---|---|
| `GET /`, `GET /vendor/*`, `GET /dang-nhap`, `POST /api/dang-nhap`, `POST /api/dang-xuat` | không cần |
| `GET /api/phien`, `GET /api/domains`, `GET /api/{domain}`, `GET /api/{domain}/graph`, `GET /api/{domain}/diff`, `GET /api/{domain}/export.yaml`, `GET /api/cau-truc/ket-noi` | `xem` |
| `POST /api/{domain}/sources`, `DELETE /api/{domain}/sources/{name}`, `POST /api/{domain}/propose`, `POST /api/{domain}/decide` (mọi thao tác, gồm `mo_lai`), `POST /api/{domain}/versions`, `POST /api/{domain}/cau-truc/file`, `POST /api/{domain}/cau-truc/luu` | `duyet` |
| `POST /api/domains`, `POST /api/{domain}/cau-truc/ket-noi/{ten}`, `/api/tai-khoan*` | `quan_tri` |

Route mới thêm sau này phải được thêm vào bảng; test quét `app.routes` thất bại nếu có route chưa xếp mức. (Phân `duyet`
được xoá tài liệu và tải file cấu trúc, chỉ `quan_tri` đọc database qua MCP: Claude quyết thay PO.)

### Ghi tên người

`store.decide`, `store.freeze`, `jobs.start` (thêm tham số `by: str = "nguoi-duyet"`, lưu vào trạng thái và
`last_job.json`) nhận `by` là tên đăng nhập; ở chế độ local vẫn là `nguoi-duyet`. Màn Duyệt hiện tên người quyết định
cuối ở thẻ mục; màn Chốt và xuất hiện người chốt (`by`) ở từng bản.

Ở chế độ server: chân sidebar và hộp lỗi đề xuất nói theo `model.gui_toi` (đã làm ở plan nhà cung cấp model); khung "Nối
agent vào ontology" chỉ hiện cho `quan_tri` và ghi rằng lệnh phải chạy trên chính server (đường dẫn trong container);
nút Bộ mới, Đồng ý, Sửa, Bỏ, Mở lại, Chốt, Đề xuất, vùng thả tệp ẩn theo vai trò.

### Đóng gói và mạng

- Đưa font Be Vietnam Pro (400, 500, 700) và JetBrains Mono (400, 500), mỗi font đủ dải `latin`, `latin-ext`,
  `vietnamese` dạng `.woff2` kèm file CSS `@font-face` trỏ `/vendor/...`, cùng Lucide, Cytoscape vào
  `studio/ui/vendor/` (giấy phép OFL, ISC, MIT, chép file giấy phép kèm), phục vụ qua route tĩnh; bỏ mọi tham chiếu CDN.
- `Dockerfile` (python slim, `uv sync --frozen`, chạy uvicorn một worker, người dùng không phải root, `ONTO_DATA` là
  volume) và `docker-compose.yml` mẫu kèm Caddy làm HTTPS. README mục "Triển khai server" từng bước cho FDE.
- Một tiến trình uvicorn (một worker) vì khoá nằm trong tiến trình; README nói rõ không chạy nhiều worker.

## Phần để người làm tự quyết

- Cấu trúc mã của lớp xác thực (một mô-đun `studio/auth.py` là gợi ý).
- Giao diện trang đăng nhập và màn Tài khoản, theo kiểu sẵn có.

## Kiểm thử

- Mọi route: chưa đăng nhập → 401 (API) hoặc chuyển trang đăng nhập (`/`); từng vai trò gọi từng route ghi → đúng
  200/403 theo bảng quyền; test sinh tự động từ danh sách route.
- CSRF: thiếu header, header sai, `Origin` lạ → 403.
- Cookie bị sửa một ký tự → 401; phiên cũ sau đổi mật khẩu → 401; quá 12 giờ → 401.
- Khoá sau 5 lần sai; thông báo giống nhau cho tên không có và mật khẩu sai.
- `ONTO_MODE=server` thiếu `ONTO_SECRET_KEY`, thiếu `ONTO_PUBLIC_URL`, hay dùng `claude_cli` → không khởi động, thông báo rõ.
- Chưa có `quan_tri` đang hoạt động và không có `ONTO_INIT_ADMIN_*` → app chạy, `GET /api/phien` trả
  `{"can_tao_quan_tri": true, "huong_dan": "...onto-user add <tên> --vai-tro quan_tri..."}`, trang đăng nhập hiện hướng
  dẫn đó thay cho ô nhập.
- Chế độ local: toàn bộ test hiện có pass không sửa.
- `index.html` không còn thẻ `<link>`, `<script>` hay CSS `url()` trỏ ra ngoài (quét theo thẻ, không bắt nhầm chuỗi
  namespace `http://www.w3.org/2000/svg` trong mã).
- Khoá/hạ vai trò quản trị cuối cùng → bị từ chối; khoá hay đổi vai trò một tài khoản → phiên đang mở của nó 401 ngay
  lần gọi sau (cả khi trong cùng một giây).
- CLI và server ghi `nguoi-dung.json` cùng lúc (hai tiến trình trong test) → không mất tài khoản, file luôn đọc được.
- `ONTO_INIT_ADMIN_*` chỉ tạo quản trị khi chưa có tài khoản nào; có rồi thì bỏ qua.
- Chạy thật: `docker compose up`, tạo quản trị, tạo một tài khoản `xem` và một `duyet`, đăng nhập ở hai trình duyệt.
