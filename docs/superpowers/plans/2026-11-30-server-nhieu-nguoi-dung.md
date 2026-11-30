# Server nhiều người dùng Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** `ONTO_MODE=server` bật đăng nhập, ba vai trò, CSRF, ghi tên người thật; giao diện không gọi ra mạng ngoài; FDE dựng bằng Docker sau Caddy HTTPS.

**Architecture:** `studio/tai_khoan.py` giữ file tài khoản (khoá liên tiến trình, argon2id, `phien_so`), có CLI `onto-user`. `studio/auth.py` lo phiên cookie ký, CSRF, chặn đăng nhập sai, dependency `nguoi_dung(can)` và bảng quyền; `app.py` gắn dependency vào mọi route và có `lifespan` kiểm khởi động. Chế độ `local` giữ nguyên hành vi.

**Tech Stack:** FastAPI, `argon2-cffi`, `itsdangerous`, pytest; Docker, Caddy.

**Spec:** `docs/superpowers/specs/2026-11-30-server-nhieu-nguoi-dung-design.md` (đã qua Argon review; bảng quyền ở đó là chuẩn).

## Global Constraints

- `ONTO_MODE` không đặt hoặc `local`: toàn bộ test hiện có pass không sửa; không cần đăng nhập.
- Không mật khẩu mặc định, không tài khoản mặc định. Mật khẩu ≥12 ký tự, chỉ lưu băm argon2id.
- Không bao giờ ghi mật khẩu, băm, cookie, `ONTO_SECRET_KEY` vào log, JSON trả về hay giao diện.
- Mọi route có đúng một mức trong bảng quyền của spec; test quét `app.routes`.
- `uv run pytest -q` pass toàn bộ.

## Review Focus

1. Cookie sửa một ký tự, cookie của tài khoản đã khoá, đã đổi vai trò, đã đổi mật khẩu (cùng giây) → 401 (Task 2).
2. `xem` gọi thẳng mọi route ghi; `duyet` gọi route `quan_tri` → 403 (Task 2).
3. POST thiếu `X-Onto-CSRF`, CSRF của phiên khác, `Origin` lạ, `Sec-Fetch-Site: cross-site` → 403 (Task 2).
4. Hai tiến trình (CLI và server) cùng thêm tài khoản 50 lần → đủ 100 tài khoản, file đọc được (Task 1).
5. Khoá hoặc hạ vai trò quản trị cuối cùng → bị từ chối (Task 1, Task 2).

## Bảng task và phân công

Bậc model: Hydrogen < Neon < Carbon. Claude viết thì `agy / carbon` review; `agy` viết thì Claude review.

| Task | Worktree | Phạm vi file | Agent | Lý do |
|---|---|---|---|---|
| 1 | `tai-khoan` | `studio/tai_khoan.py`, `tests/test_tai_khoan.py`, `pyproject.toml`, `uv.lock` | `claude`, review `agy / carbon` | Mật khẩu, khoá liên tiến trình: sai là lỗ hổng bảo mật |
| 2 | `xac-thuc` | `studio/auth.py`, `studio/app.py`, `studio/jobs.py`, `tests/test_auth.py`, `tests/conftest.py` | `claude`, review `agy / carbon` | Phiên, CSRF, bảng quyền: sai là lỗ hổng bảo mật |
| 3 | `vendor` | `studio/ui/vendor/**`, `studio/ui/index.html` (chỉ thẻ `<head>`), `studio/app.py` (một route tĩnh), `tests/test_vendor.py` | `agy / hydrogen` | Tải file, sửa đường dẫn: việc cơ học, chữ ký và test ghi sẵn |
| 4 | `giao-dien-dang-nhap` | `studio/ui/index.html`, `studio/ui/dang-nhap.html` | `agy / neon` | Trang đăng nhập, màn Tài khoản, ẩn nút theo vai trò |
| 5 | `docker` | `Dockerfile`, `docker-compose.yml`, `Caddyfile`, `.dockerignore`, `README.md` | `agy / neon` | Đóng gói, chạy thử thật bằng Docker |

Đợt chạy: Task 1 và Task 3 song song → gộp → Task 2 → gộp → Task 4 và Task 5 song song → gộp.

---

### Task 1: Tài khoản và CLI `onto-user`

**Interfaces (Produces):**
- `VAI_TRO = ("xem", "duyet", "quan_tri")`; `CAP = {"xem": 1, "duyet": 2, "quan_tri": 3}`.
- `@dataclass TaiKhoan(ten, ten_hien_thi, vai_tro, mat_khau_bam, phien_so: int, khoa: bool, tao_luc)`.
- `doc() -> dict[str, TaiKhoan]`; `lay(ten) -> TaiKhoan | None`.
- `them(ten, mat_khau, vai_tro, ten_hien_thi="")`, `doi_mat_khau(ten, mat_khau)`, `doi_vai_tro(ten, vai_tro)`, `khoa(ten, co: bool)`: mọi hàm ghi tăng `phien_so` khi cần, giữ `fcntl.flock` trên `<ONTO_DATA>/.nguoi-dung.lock` suốt đọc-sửa-ghi, ghi file tạm tên riêng (`.nguoi-dung.json.<pid>.<uuid>.tmp`) rồi `os.replace`. Lỗi → `ValueError` tiếng Việt.
- `kiem_mat_khau(ten, mat_khau) -> TaiKhoan | None`: tên không có vẫn `verify` một băm hằng.
- Từ chối khoá/hạ vai trò `quan_tri` đang hoạt động cuối cùng.
- `tao_quan_tri_dau_tien() -> bool`: đọc `ONTO_INIT_ADMIN_USER`, `ONTO_INIT_ADMIN_PASSWORD_FILE`; chỉ tạo khi chưa có tài khoản nào.
- `pyproject.toml` `[project.scripts]` thêm `onto-user = "studio.tai_khoan:main"`.
- CLI `onto-user add <ten> --vai-tro X [--ten-hien-thi]`, `passwd <ten>`, `role <ten> <vai_tro>`, `lock|unlock <ten>`, `list` (không in băm); mật khẩu nhập bằng `getpass` hai lần.
- [ ] TDD: test các hàm, ràng buộc tên và mật khẩu, quản trị cuối cùng, băm không chứa mật khẩu, `phien_so` tăng, hai tiến trình (`multiprocessing`) cùng `them` 50 lần (Review Focus 4), `tao_quan_tri_dau_tien` chỉ chạy một lần. `uv add argon2-cffi`. Commit `feat(tai-khoan): tài khoản, mật khẩu argon2id, CLI onto-user`.

### Task 2: Phiên, CSRF, bảng quyền, ghi tên người

**Interfaces:**
- Consumes: Task 1.
- Produces: `che_do() -> str`; `QUYEN: dict[tuple[str, str], str | None]` (phương thức, mẫu đường dẫn đúng như `route.path` của FastAPI, ví dụ `("GET", "/vendor/{path:path}")` → vai trò tối thiểu, `None` là không cần) đúng bảng của spec, **gồm sẵn** các route `/cau-truc/*` của plan cấu trúc dữ liệu dù chưa gộp; test kiểm một chiều: mọi route trong `app.routes` (trừ `/openapi.json`, `/docs`, `/redoc` — tắt ở chế độ server) có trong `QUYEN`, và test gọi từng route chỉ lặp trên route đang có; route `GET /dang-nhap` (trả `studio/ui/dang-nhap.html`, Task 2 tạo bản tối thiểu, Task 4 làm đẹp); dependency `nguoi_dung(can)`; route `POST /api/dang-nhap`, `POST /api/dang-xuat`, `GET /api/phien`, `/api/tai-khoan` (GET danh sách, POST thêm, POST `/{ten}/vai-tro`, `/{ten}/khoa`, `/{ten}/mat-khau`); `lifespan` gọi `kiem_tra_khoi_dong()` và `tao_quan_tri_dau_tien()`; `jobs.start(..., by=...)`; `decide`, `freeze`, `propose` truyền tên đăng nhập (local: `nguoi-duyet`).
- `GET /api/phien`: chế độ local trả 200 `{"che_do": "local", "ten": "nguoi-duyet", "ten_hien_thi": "", "vai_tro": "quan_tri", "csrf": ""}`; chế độ server khi chưa có `quan_tri` đang hoạt động trả 200 `{"che_do": "server", "can_tao_quan_tri": true, "huong_dan": "..."}`; có phiên hợp lệ trả `{che_do, ten, ten_hien_thi, vai_tro, csrf}`; không có phiên → 401.
- Route tài khoản: `quan_tri` không tự khoá hay tự đổi vai trò chính mình (400), ngoài luật quản trị cuối cùng.
- `tests/conftest.py` xoá thêm `ONTO_MODE`, `ONTO_SECRET_KEY`, `ONTO_PUBLIC_URL`, `ONTO_INIT_ADMIN_USER`, `ONTO_INIT_ADMIN_PASSWORD_FILE`, `ONTO_TRUSTED_PROXY`, `ONTO_COOKIE_INSECURE`.
- [ ] TDD: Review Focus 1–3, 5; test quét `app.routes` (mọi route có trong `QUYEN`); chế độ local: test cũ không đổi; thiếu `ONTO_SECRET_KEY`/`ONTO_PUBLIC_URL`/dùng `claude_cli` → `with TestClient(app)` báo lỗi khởi động; chặn đăng nhập theo (tên, IP) sau 5 lần sai, bảng tối đa 10.000 mục. `uv add itsdangerous`. Commit `feat(auth): đăng nhập, phiên, CSRF, bảng quyền ở chế độ server`.

### Task 3: Đóng gói font và thư viện

- [ ] Tải về `studio/ui/vendor/`: Lucide 0.468.0 UMD, Cytoscape 3.30.2 min, font Be Vietnam Pro 400/500/700 và JetBrains Mono 400/500 (`.woff2`, dải latin, latin-ext, vietnamese) kèm `fonts.css` và file giấy phép; ghi `vendor/NGUON.md` (URL gốc, phiên bản, SHA-256 từng file).
- [ ] Route `GET /vendor/{path:path}` chỉ phục vụ file trong `studio/ui/vendor/`: `target = (VENDOR / path).resolve()`, phải `target.is_relative_to(VENDOR.resolve()) and target.is_file()`, không thì 404; có `cache-control`; test gọi thẳng handler với `../index.html` và gọi URL có `%2e%2e%2f` (không chỉ dựa vào chuẩn hoá URL của client); sửa `<head>` của `index.html` trỏ `/vendor/...`.
- [ ] Test: route chặn `../`; `index.html` không còn `<link>`/`<script>`/CSS `url()` trỏ ra ngoài; mọi file liệt kê trong `NGUON.md` tồn tại và đúng SHA-256. Chạy app cổng 8031 với `ONTO_DATA` tạm, chụp màn Tài liệu và Sơ đồ (font tiếng Việt đúng, icon hiện) vào `.ai/anh-chup/`. Commit `chore(ui): đóng gói font, icon, thư viện sơ đồ, bỏ CDN`.

### Task 4: Giao diện đăng nhập và tài khoản

- [ ] `dang-nhap.html` theo kiểu sẵn có (khi `can_tao_quan_tri` thì hiện hướng dẫn thay ô nhập); `index.html` luôn gọi `GET /api/phien` trước: `che_do == "local"` thì như hiện nay (không nút Đăng xuất, không màn Tài khoản), server mà 401 thì chuyển `/dang-nhap`; mọi lời gọi `api()` nhận 401 cũng chuyển `/dang-nhap`; tên người quyết định ở thẻ mục lấy từ phần tử cuối của `i.history` có `action` khác `de_xuat`, tên người chốt lấy `x.by`; màn Tài khoản ẩn nút khoá, đổi vai trò ở dòng của chính mình; gửi `X-Onto-CSRF` ở mọi POST/DELETE; ẩn nút theo vai trò như spec; tên người ở thẻ mục và ở từng bản chốt; màn "Tài khoản" cho `quan_tri`; khung "Nối agent" chỉ cho `quan_tri` kèm ghi chú chạy trên server.
- [ ] Chụp: đăng nhập, sai mật khẩu, màn Duyệt của `xem` (không nút), của `duyet`, màn Tài khoản. Commit `feat(ui): đăng nhập, ẩn thao tác theo vai trò, màn tài khoản`.

### Task 5: Docker và hướng dẫn triển khai

- [ ] `Dockerfile` (python slim, `uv sync --frozen --no-dev`, người dùng không phải root, `ONTO_DATA=/data` là volume, `ONTO_MODE=server`, uvicorn một worker cổng 8030); `docker-compose.yml` (studio + Caddy, secret file cho mật khẩu quản trị đầu tiên, biến model); `Caddyfile` mẫu; `.dockerignore` (bỏ `workspaces/`, `.venv`, `.ai`).
- [ ] README mục "Triển khai server": từng bước đánh số cho FDE (tạo `ONTO_SECRET_KEY`, chọn model, tạo quản trị theo hai cách, `docker compose up -d`, tạo tài khoản khác, sao lưu `/data`), và câu "chỉ chạy một worker".
- [ ] Chạy thật trên máy (Docker có sẵn): build, `up`, đăng nhập bằng quản trị đầu tiên qua `curl` (cookie + CSRF), tạo một bộ, `down`. Ghi kết quả vào `.ai/kiem-docker.txt`. Commit `build: Docker, Caddy, hướng dẫn triển khai server`.
