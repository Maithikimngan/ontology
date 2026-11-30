# Cấu trúc dữ liệu (file, database qua MCP) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** FDE đưa cấu trúc dữ liệu của khách (file `.sql`/`.csv`/`.json`, hoặc database qua máy chủ MCP) vào một bộ, và máy đề xuất ontology có bằng chứng là dòng cấu trúc có thật, không dòng dữ liệu nào của khách rời database.

**Architecture:** `studio/cau_truc.py` định nghĩa dạng chung `CauTruc`, viết nó thành văn bản cấu trúc và lưu như một tài liệu trong `sources/` (cặp file `<tên>.cau-truc` + `.txt`, kèm `.meta.json`). Bộ đọc file nằm ở đó; bộ đọc database ở `studio/db_mcp.py` (client MCP stdio, SQL cố định theo loại database). `extract.py` nhận biết tài liệu cấu trúc để chia khối theo bảng và thêm hướng dẫn vào prompt. Kiểm câu trích chống bịa giữ nguyên.

**Tech Stack:** Python ≥3.12, FastAPI, gói `mcp` (đã có, client stdio), pytest.

**Spec:** `docs/superpowers/specs/2026-11-30-cau-truc-du-lieu-design.md` (đã qua Argon review).

## Global Constraints

- Không giá trị dữ liệu nào của khách vào `workspaces/`, log, giao diện hay prompt: chỉ tên bảng, tên cột, kiểu, cờ khoá, chú thích (≤150 ký tự).
- Không route HTTP nào nhận lệnh, đường dẫn chương trình hay câu SQL. Kết nối database chỉ khai trong file `ONTO_DB_SOURCES` (mặc định `<ONTO_DATA>/nguon-du-lieu.json`).
- Tiến trình MCP con chỉ nhận biến môi trường trong danh sách trắng (`PATH`, `HOME`, `USER`, `LANG`, `TMPDIR`, `NODE_EXTRA_CA_CERTS`) cộng `bien_moi_truong` của kết nối.
- Câu SQL gửi đi chỉ là các hằng trong mã, bắt đầu bằng `SELECT` hoặc `WITH`, chỉ nhắc bảng hệ thống.
- `uv run pytest -q` pass toàn bộ. `tests/conftest.py` cô lập `ONTO_DB_SOURCES` vào `tmp_path`.

## Review Focus

1. File `.csv` 100 MB, `.json` mảng 10.000 bản ghi, `.sql` có `INSERT` chứa số điện thoại → số điện thoại không xuất hiện ở bất kỳ file nào dưới `ONTO_DATA`, trong JSON trả về hay trong RAM quá dòng đầu (`.csv`) (Task 1).
2. Tên kết nối không có trong file khai báo, hoặc chứa `../`, `;` → 400, không khởi chạy gì (Task 2, Task 4).
3. Máy chủ MCP trả bảng Markdown, JSON, CSV, hoặc chữ lạ; trả cột thừa; trả 30.000 cột → đúng nhận hoặc từ chối cả, không dùng một phần (Task 2).
4. Bảng 120 cột, database 300 bảng → khối không cắt ngang bảng, mỗi khối ≤ 40 dòng cấu trúc, mỗi khối có dòng `BẢNG` (Task 3).
5. Đọc lại cấu trúc cùng tên → thay văn bản cũ, mục đã duyệt không bị đụng (đề xuất lần sau biết mục đã có) (Task 1, Task 3).

## Bảng task và phân công

Bậc model: Hydrogen < Neon < Carbon. Claude viết thì `agy / carbon` review; `agy` viết thì Claude review (soi kỹ rò rỉ dữ liệu).

| Task | Worktree | Phạm vi file | Agent | Lý do |
|---|---|---|---|---|
| 1 | `cau-truc-loi` | `studio/cau_truc.py`, `studio/sources.py`, `tests/test_cau_truc.py`, `tests/conftest.py` | `claude`, review `agy / carbon` | Chặn dữ liệu khách ở bước đọc file: sai ở đây là lộ dữ liệu, test khó bắt hết |
| 2 | `db-mcp` | `studio/db_mcp.py`, `tests/test_db_mcp.py`, `tests/may_chu_db_gia.py` | `agy / carbon` | Nhiều bước: 4 loại SQL, 3 dạng kết quả, giới hạn môi trường tiến trình con, máy chủ MCP giả |
| 3 | `cau-truc-de-xuat` | `studio/extract.py`, `tests/test_extract.py` | `agy / neon` | Chia khối theo bảng và thêm đoạn prompt, theo code có sẵn |
| 4 | `cau-truc-giao-dien` | `studio/app.py`, `studio/ui/index.html`, `tests/test_api.py`, `README.md` | `agy / neon` | Route và giao diện theo kiểu có sẵn, cần tự xem trình duyệt |

Đợt chạy: Task 1 → gộp → Task 2 và Task 3 song song → gộp → Task 4.

---

### Task 1: Dạng chung, bộ đọc file, lưu như tài liệu

**Files:** Create `studio/cau_truc.py`, `tests/test_cau_truc.py`; Modify `studio/sources.py` (`listing` đọc `.meta.json`), `tests/conftest.py` (`ONTO_DB_SOURCES`).

**Interfaces (Produces):**
- `@dataclass Cot(ten: str, kieu: str, cho_rong: bool, khoa_chinh: bool, chu_thich: str = "")`
- `@dataclass Bang(ten: str, cot: list[Cot], chu_thich: str = "")`
- `@dataclass KhoaNgoai(bang: str, cot: str, toi_bang: str, toi_cot: str)`
- `@dataclass CauTruc(bang: list[Bang], khoa_ngoai: list[KhoaNgoai], loai_nguon: str, cau_bo_qua: dict[str, int] = {})`
- `van_ban(ct: CauTruc) -> str`: đúng định dạng trong spec (dòng `BẢNG x (bảng, N cột) — chú thích`, `CỘT x.y: kiểu, khoá chính|không rỗng`, `KHOÁ NGOẠI x.y -> z.w`), chú thích cắt 150 ký tự, bỏ xuống dòng; thứ tự: mỗi bảng rồi các cột của nó, cuối cùng các khoá ngoại.
- `doc_csv(ten_file: str, luong: BinaryIO) -> CauTruc`: chỉ `luong.readline(65536)`; mã hoá thử `utf-8-sig` rồi `cp1258`, `latin-1`.
- `doc_json(ten_file: str, du_lieu: bytes) -> CauTruc`: >256 KB → `ValueError("Chỉ cần một bản ghi mẫu, không tải cả bản dữ liệu.")`.
- `doc_sql(ten_file: str, du_lieu: bytes) -> CauTruc`: >5 MB → `ValueError`; hiểu `CREATE TABLE`, `ALTER TABLE ... ADD [CONSTRAINT x] FOREIGN KEY`, khoá ngoại trong `CREATE TABLE`, `COMMENT ON TABLE/COLUMN`; câu khác đếm vào `cau_bo_qua` theo 2 từ khoá đầu viết hoa (`INSERT INTO` → `"INSERT"`); xử lý `[x]`, `` `x` ``, `"x"`, `dbo.x`, `GO`.
- `luu(domain: str, ten: str, ct: CauTruc, chon: list[str] | None = None) -> dict`: chỉ giữ bảng trong `chon` (và khoá ngoại giữa chúng); lưu `sources/<ten>.cau-truc` và `.cau-truc.txt` cùng nội dung `van_ban`, cùng `.cau-truc.meta.json` (`loai_nguon`, `so_bang`, `so_cot`, `doc_luc`, `cau_bo_qua`); ghi đè nếu đã có; trả mục như `sources.listing`.
- `sources.listing` thêm các khoá meta khi có file `.meta.json`, và `"cau_truc": true`. `sources.remove` xoá cả `.meta.json`.
- JSON: gốc là object thì dùng chính nó, là mảng thì dùng phần tử đầu (mảng rỗng → lỗi); khoá lồng nối bằng dấu chấm (`dia_chi.tinh`), tối đa 3 tầng, sâu hơn thì dừng ở tầng 3 với kiểu `đối tượng`; `null` → kiểu `chưa rõ`; cột nào cũng `cho_rong=True`, `khoa_chinh=False`.

- [ ] **Step 1: Test thất bại** (Review Focus 1, 5): mỗi bộ đọc dựng đúng `CauTruc` trên mẫu nhỏ; `doc_csv` với luồng 100 MB giả (một đối tượng đếm số byte đã đọc) chỉ đọc ≤ 65536 byte; dòng thứ 2 chứa `0912345678` → không có trong `van_ban` và không có trong bất kỳ file nào dưới `ONTO_DATA` sau `luu`; `.json` mảng có giá trị `0912345678` → tương tự, >256 KB → lỗi; `.sql` có `INSERT INTO kh VALUES ('0912345678')` → `cau_bo_qua == {"INSERT": 1}`, số không có trong file nào; mọi dòng `van_ban` dài ≥ 8 ký tự; `luu` hai lần cùng tên → một tài liệu, nội dung mới; `chon` lọc bảng và khoá ngoại.
- [ ] **Step 2:** FAIL. **Step 3:** viết code. **Step 4:** `uv run pytest -q` PASS.
- [ ] **Step 5:** Commit `feat(cau-truc): dạng chung, đọc file cấu trúc, lưu như tài liệu`.

### Task 2: Đọc cấu trúc database qua MCP

**Files:** Create `studio/db_mcp.py`, `tests/test_db_mcp.py`, `tests/may_chu_db_gia.py` (máy chủ MCP giả bằng gói `mcp`, chạy stdio, công cụ `execute_sql` trả kết quả theo biến môi trường `GIA_DANG` = `json`/`rows`/`csv`/`markdown`/`la`, và ghi mọi câu SQL nhận được vào file `GIA_LOG`).

**Interfaces:**
- Consumes: `cau_truc.CauTruc`, `Bang`, `Cot`, `KhoaNgoai` (Task 1).
- Produces:
  - `LOAI = ("sqlserver", "postgres", "mysql", "sqlite")`; `SQL: dict[str, tuple[str, str]]` (câu cột, câu khoá ngoại) với bí danh cố định như spec.
  - `ket_noi() -> tuple[dict[str, dict], list[str]]`: (các kết nối hợp lệ, các câu lỗi tiếng Việt). File không có → `({}, [])`; JSON hỏng → `({}, ["nguon-du-lieu.json không đọc được."])`. Một kết nối hợp lệ khi: tên khớp `^[a-z0-9][a-z0-9-]{0,40}$`, `loai in LOAI`, `lenh` là danh sách chuỗi không rỗng, `cong_cu` và `tham_so_sql` là chuỗi không rỗng, `bien_moi_truong` (nếu có) là danh sách tên khớp `^[A-Z_][A-Z0-9_]*$`; sai thì bỏ và thêm một câu lỗi nêu tên kết nối và trường sai (không nêu giá trị).
  - Môi trường tiến trình con: truyền `env` tường minh cho `StdioServerParameters` và kiểm trên bản `mcp` đang cài rằng gói không trộn thêm biến của tiến trình cha (test (d) bắt điều này).
  - `danh_sach() -> dict`: `{"ket_noi": [{"ten", "loai"}], "loi": [...]}`, không lộ `lenh` hay biến môi trường.
  - `doc(ten: str, *, het_gio: float = 60) -> CauTruc`: tên không có → `ValueError("Không có kết nối {ten}.")`; khởi chạy tiến trình con với môi trường danh sách trắng; gọi `cong_cu` hai lần với hai câu SQL; đọc kết quả theo thứ tự `structured_content` → JSON mảng → `{"rows"}`/`{"columns","rows"}` → CSV → bảng Markdown; tiêu đề phải đúng bộ bí danh; kiểm giá trị như spec; >20.000 cột hoặc >5 MB → `ValueError`; quá giờ → dừng tiến trình, `RuntimeError`.
- [ ] **Step 1: Test thất bại**: (a) mọi câu trong `SQL` bắt đầu bằng `SELECT`/`WITH`, không có `;` ở giữa, không chứa `INSERT|UPDATE|DELETE|DROP|ALTER|EXEC|INTO`; (b) với máy chủ giả ở từng `GIA_DANG` hợp lệ → `CauTruc` đúng; `la` → lỗi "dạng chưa hỗ trợ"; cột thừa → lỗi; 30.000 cột → lỗi (Review Focus 3); (c) `GIA_LOG` chỉ chứa đúng hai câu SQL của loại đã khai; (d) môi trường: đặt `ANTHROPIC_API_KEY=sk-bi-mat` trong test, máy chủ giả có công cụ `in_moi_truong` (chỉ dùng trong test) → không thấy khoá, thấy biến khai trong `bien_moi_truong` (Global Constraints); (e) tên kết nối xấu → `ValueError`, không tiến trình con nào được tạo (Review Focus 2); (f) máy chủ giả ngủ 5 giây với `het_gio=1` → `RuntimeError`.
- [ ] **Step 2:** FAIL. **Step 3:** viết code. **Step 4:** PASS toàn bộ.
- [ ] **Step 5:** Commit `feat(db-mcp): đọc cấu trúc database qua máy chủ MCP, SQL cố định`.

### Task 3: Đề xuất từ văn bản cấu trúc

**Files:** Modify `studio/extract.py`, `tests/test_extract.py`.

**Interfaces:** Consumes định dạng `van_ban` (Task 1) và cờ `cau_truc` của `sources.listing`.
- `chunks(domain, names) -> list[tuple[str, bool]]`: mỗi khối kèm cờ `la_cau_truc`; tài liệu cấu trúc (theo cờ `cau_truc` của `sources.listing`) và tài liệu thường không bao giờ chung một khối. `propose` chèn đoạn hướng dẫn cấu trúc vào prompt chỉ khi cờ là `True`. Sửa các chỗ gọi `chunks` hiện có (`tests/test_extract.py:88`) theo chữ ký mới.

- [ ] **Step 1: Test thất bại**: `chunks` cho tài liệu cấu trúc: không cắt ngang bảng, ≤40 dòng/khối, bảng 120 cột chia thành 3 khối mỗi khối bắt đầu bằng dòng `BẢNG` (Review Focus 4); tài liệu thường vẫn chia như cũ; prompt của khối cấu trúc chứa đoạn hướng dẫn (bảng → thực thể, cột → thuộc tính, khoá ngoại → quan hệ, `note` "Thuộc <tên nghiệp vụ>."); `propose` với runner giả trả mục có câu trích là một dòng `CỘT` có thật → được nhận; câu trích là dòng bịa → bị loại (dùng `verify` sẵn có).
- [ ] **Step 2:** FAIL. **Step 3:** viết code (khối cấu trúc không trộn với tài liệu thường). **Step 4:** PASS.
- [ ] **Step 5:** Commit `feat(extract): đề xuất từ văn bản cấu trúc, chia khối theo bảng`.

### Task 4: Route và giao diện

**Files:** Modify `studio/app.py`, `studio/ui/index.html`, `tests/test_api.py`, `README.md`.

**Interfaces:** Consumes `cau_truc.doc_csv/doc_json/doc_sql/luu`, `db_mcp.danh_sach/doc`.
- `POST /api/{domain}/cau-truc/file` (multipart, một file; `.csv` đọc từ `UploadFile.file`, không gọi `await f.read()`; `.json`, `.sql` đọc có giới hạn cỡ) → trả `{"ten", "bang": [{"ten", "so_cot"}], "cau_bo_qua"}` và **chưa lưu**; giữ `CauTruc` trong bộ nhớ theo mã phiên tạm (`ma`) tối đa 10 phút.
- `GET /api/cau-truc/ket-noi` → `db_mcp.danh_sach()`.
- `POST /api/{domain}/cau-truc/ket-noi/{ten}` → đọc qua MCP, trả như trên kèm `ma`.
- `POST /api/{domain}/cau-truc/luu` body `{"ma", "chon": [...]}` → `cau_truc.luu`; >50 bảng mà `chon` rỗng → 400 "Chọn bảng trước khi lưu.".
- Mọi route ghi dùng `_write_ok`, rồi `_guard(store.load, domain)` trước khi đọc file hay khởi chạy tiến trình con. Phiên tạm `ma` gắn với `domain` tạo ra nó; `/luu` với `ma` của bộ khác, hết hạn hoặc không có → 400.
- `.json` đọc `f.file.read(256*1024 + 1)`, `.sql` đọc `f.file.read(5*1024*1024 + 1)`, rồi mới chuyển cho bộ đọc; `.csv` chuyển thẳng `f.file`.
- [ ] **Step 1: Test thất bại**: ba route chính; bộ không có hoặc tên bộ xấu → 400 và không tiến trình con nào được tạo; `ma` của bộ A dùng ở bộ B → 400; `.sql` 50 MB không bị đọc quá 5 MB + 1; tên kết nối xấu → 400; không route nào nhận trường `lenh`, `sql`, `command` (gửi thì bị bỏ qua, không tác dụng); `.csv` 50 MB qua API không bị đọc hết (đếm byte); >50 bảng không chọn → 400.
- [ ] **Step 2–4:** FAIL, code, PASS.
- [ ] **Step 5: Giao diện** tab Tài liệu, khu "Cấu trúc dữ liệu". State riêng `cauTruc = {ketNoi, ma, bang, chon, loc}` nằm ngoài `docsHtml()` (để `poll` và gõ ô tìm không làm mất ô đã chọn), nạp `GET /api/cau-truc/ket-noi` khi vào tab, reset trong `selectDomain()`. Nội dung: tải file; danh sách kết nối với nút "Đọc cấu trúc"; sau khi đọc: danh sách bảng có ô chọn và ô tìm, ≤50 bảng chọn sẵn, nút "Lưu vào bộ"; tài liệu cấu trúc trong danh sách tài liệu hiện "N bảng · M cột · đọc lúc …" và "Đã bỏ qua: 12 CREATE INDEX, 3 INSERT" nếu có.
- [ ] **Step 6:** README mục "Đọc cấu trúc database": mẫu `nguon-du-lieu.json`, khuyến nghị tài khoản chỉ có quyền đọc metadata, danh sách trắng biến môi trường.
- [ ] **Step 7:** Chạy app cổng 8031 với `ONTO_DATA` tạm và một database SQLite mẫu qua máy chủ giả của Task 2; chụp các bước vào `.ai/anh-chup/`.
- [ ] **Step 8:** Commit `feat(ui): đọc cấu trúc dữ liệu từ file và database`.
