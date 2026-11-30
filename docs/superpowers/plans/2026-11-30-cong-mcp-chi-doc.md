# Cổng MCP chỉ đọc (giai đoạn 1) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Agent tra được ontology đã chốt qua một máy chủ MCP chỉ đọc, mỗi câu tra được ghi sổ, và người duyệt thấy các câu agent hỏi mà chưa có.

**Architecture:** Bản chốt được dựng bằng một hàm ảnh chụp dùng chung (`store.snapshot_of`). Mô-đun thuần `studio/query.py` đọc bản chốt, lọc quan hệ treo, tìm kiếm không dấu; `studio/mcp_log.py` ghi và đọc sổ. Máy chủ `studio/mcp_server.py` (FastMCP, stdio) chỉ là lớp mỏng nối hai mô-đun đó; app FastAPI dùng lại chính hai mô-đun để dựng thẻ "Câu agent hỏi mà chưa có".

**Tech Stack:** Python ≥3.12, FastAPI, gói `mcp` (FastMCP, client stdio), pytest, uv, hatchling.

**Spec:** `docs/superpowers/specs/2026-11-30-tang-ontology-cho-agent-design.md` (mục "Giai đoạn 1").

## Global Constraints

- Máy chủ MCP chỉ trả bản đã chốt `versions/vN.json`; không bao giờ trả mục chờ duyệt, hoặc đã duyệt mà chưa chốt.
- Bộ chưa chốt bản nào: mọi công cụ trả `"Bộ này chưa chốt phiên bản nào."`
- Không tìm thấy: `{"ket_qua": [], "thong_bao": "Chưa có trong ontology bản vN."}`, không gợi ý mục gần giống.
- Mọi câu trả lời có `bo` và `phien_ban`. Tên trường JSON tiếng Việt không dấu.
- Máy chủ không ghi vào ontology. Chỉ kiểu stdio; không mở cổng mạng.
- Sổ ghi `workspaces/<bo>/mcp_log.jsonl`, từ khoá cắt ở 100 ký tự; không ghi khi bộ không tồn tại hoặc chưa chốt.
- Bản chốt cũ thiếu `certainty`: trả `"do_chac": "khong_ro"`.
- `diff` vẫn chỉ so `name, definition, from, to`.
- Lệnh kiểm tra chung của mọi task: `uv run pytest -q` pass toàn bộ (hiện 16 test).

## Quyết định của plan (spec để người làm tự quyết)

- Truy vấn tách thành mô-đun thuần `studio/query.py`.
- Một chữ của từ khoá "khớp" khi nó là **đầu của một từ** trong chuỗi đích sau chuẩn hoá (tách từ theo ký tự không phải chữ/số; mã `dai_ly_thue` tách thành `dai ly thue`). So chuỗi con thô bị loại vì `ho` sẽ khớp mọi từ chứa "ho" ("chon", "thoi").
- "Một dòng định nghĩa" = dòng đầu của `definition`, cắt ở 160 ký tự, thêm `…` nếu cắt.
- Từ khoá không còn chữ/số nào sau chuẩn hoá: `tim` raise `KhongTraLoi("Từ khoá trống.")`, nên máy chủ không ghi sổ; `con_truot` trả `False` cho từ khoá như vậy, nên dòng sổ cũ kiểu `"???"` không lên thẻ.
- `chuan_hoa` thay mọi ký tự không phải chữ/số bằng khoảng trắng, nên `"Hộ kinh doanh (khách)"` và `"hộ kinh doanh khách"` trùng nhau ở bậc 0, và mã `dai_ly_thue` thành `dai ly thue`.
- Quan hệ treo bị ẩn ở mọi nơi đọc bản chốt: `snapshot_of`, cả hai phía của `store.diff`, và `query.ban_chot`.
- Gộp từ khoá trong thẻ theo khoá "chữ thường + gộp khoảng trắng" (đúng spec, **không** bỏ dấu).

## Review Focus

1. Từ khoá rỗng, chỉ khoảng trắng hoặc chỉ dấu câu → không trả toàn bộ mục, không ghi sổ (test ở Task 2, Task 4).
2. `phien_ban` không có (0, âm, lớn hơn bản mới nhất) → thông báo `"Không có phiên bản N."`, không lỗi, không ghi sổ (Task 2, Task 4).
3. Tham số `bo` không hợp lệ (`../x`, chữ hoa, rỗng) → thông báo lỗi của `domain_dir`, không đọc tệp ngoài `ONTO_DATA` (Task 2).
4. `mcp_log.jsonl` có dòng hỏng (máy tắt giữa lúc ghi) → bỏ dòng hỏng, thẻ vẫn hiện (Task 3).
5. Từ khoá gõ trên macOS ở dạng Unicode NFD hoặc NFC → cùng kết quả (Task 2).

## Bảng task và phân công

Bậc model theo Google: Hydrogen (việc thường ngày) < Neon (phần lớn việc code) < Carbon (việc khó, nhiều bước). Task do `claude` viết thì `agy / carbon` review code; task do `agy` viết thì Claude review. Fail 2 lần ở một bậc thì lên bậc trên.

| Task | Worktree | Phạm vi file | Lệnh xác nhận xong | Agent | Lý do chọn |
|---|---|---|---|---|---|
| 0 | (nhánh chính) | commit việc đang dở | `git status` sạch | Claude (phiên chính) + PO | Cần PO đồng ý commit |
| 1 | `snapshot-chung` | `studio/store.py`, `tests/test_store.py` | `uv run pytest -q tests/test_store.py` | `claude`, review `agy / carbon` | Đổi định dạng bản chốt, đụng dữ liệu đã lưu |
| 2 | `truy-van` | `studio/query.py`, `tests/test_query.py` | `uv run pytest -q tests/test_query.py` | `claude`, review `agy / carbon` | Chặn mục chưa chốt lọt tới agent: sai ở đây test chưa chắc bắt được, nên Claude viết và Carbon (model mạnh nhất của agy) review |
| 3 | `so-ghi` | `studio/mcp_log.py`, `tests/test_mcp_log.py` | `uv run pytest -q tests/test_mcp_log.py` | `agy / hydrogen` | Hai hàm trong một file mới, chữ ký và 7 test đã ghi sẵn, không phải tự chọn cách làm |
| 4 | `may-chu-mcp` | `studio/mcp_server.py`, `pyproject.toml`, `uv.lock`, `README.md`, `tests/test_mcp_server.py` | `uv run pytest -q tests/test_mcp_server.py` | `claude`, review `agy / carbon` | Đổi build của project, test khói qua tiến trình con |
| 5 | `the-cau-truot` | `studio/app.py`, `studio/ui/index.html`, `tests/test_api.py` | `uv run pytest -q tests/test_api.py` + xem thẻ trong trình duyệt | `agy / neon` | Sửa 3 file, phải đọc kiểu thẻ có sẵn trong `index.html` để theo, rồi tự xem trên trình duyệt ở hai giao diện sáng/tối |
| 6 | (nhánh chính) | không sửa code | Các bước ở Task 6 | Claude (phiên chính) + PO | PO phải tự duyệt mục thật |

**Đợt chạy:** Task 0 → đợt 1 song song (1, 2, 3) → gộp → đợt 2 song song (4, 5) → gộp → Task 6. Task 2 và 3 không gọi code của Task 1; chúng chỉ dựa vào định dạng tệp bản chốt mô tả ở Interfaces của Task 1.

---

### Task 0: Dọn nhánh chính trước khi tách worktree

Worktree tạo từ `HEAD`. Hiện `README.md`, `scripts/run.sh`, `scripts/service.sh`, `studio/ui/index.html` đang sửa dở và `docs/` chưa theo dõi; nếu không commit, worker sẽ làm trên bản cũ và Task 5 xung đột với `index.html`.

- [ ] **Step 1:** Hỏi PO rồi commit các thay đổi đang dở (một commit riêng, không lẫn code của plan này).
- [ ] **Step 2:** Thêm `.ai/` vào `.gitignore`, commit.
- [ ] **Step 3:** `uv run pytest -q` → `16 passed`.

### Task 1: Ảnh chụp dùng chung cho `freeze` và `diff`

**Files:**
- Modify: `studio/store.py:169-215` (`freeze`, `diff`)
- Test: `tests/test_store.py`

**Interfaces:**
- Produces: `bo_quan_he_treo(snap: dict[str, dict]) -> dict[str, dict]`: bỏ mục `quan_he` có `from` hoặc `to` không nằm trong `snap`.
- Produces: `SNAPSHOT_FIELDS = ("kind", "name", "definition", "certainty", "note", "from", "to", "review_note", "source")`; `snapshot_of(doc: dict) -> dict[str, dict]`: các mục `da_duyet`, mỗi mục chỉ giữ `SNAPSHOT_FIELDS`; mục `quan_he` chỉ giữ khi cả `from` và `to` nằm trong tập đã duyệt.
- Định dạng tệp mà Task 2 dựa vào: `versions/vN.json` = `{ma: {kind, name, definition, certainty, note, from, to, review_note, source: {file, line, quote}}}`; bản cũ thiếu `certainty`, `note`. `versions/index.json` = `[{version, note, by, at, items}]`.

- [ ] **Step 1: Viết test thất bại** trong `tests/test_store.py`, dùng fixture `bo` sẵn có:
  - `test_snapshot_has_certainty_and_note`: duyệt `ho_so`, `freeze` → `v1.json["ho_so"]["certainty"] == "chac"` và có khoá `note`.
  - `test_freeze_drops_dangling_relation`: duyệt `ho_so` và `ho_so_cua_ho` (không duyệt `ho`) → `"ho_so_cua_ho" not in v1.json`.
  - `test_diff_old_versions_ignore_dangling`: viết tay `v1.json` có quan hệ treo, chốt v2 → `store.diff("thu", 1, 2)["removed"]` không chứa quan hệ đó.
  - `test_diff_current_ignores_dangling_relation`: duyệt `ho_so`, chốt v1, duyệt thêm `ho_so_cua_ho` → `store.diff("thu", 1)["added"] == []`, và `store.freeze` lần nữa báo `"Không có gì thay đổi so với bản trước."`.
- [ ] **Step 2:** `uv run pytest -q tests/test_store.py` → 4 test mới FAIL.
- [ ] **Step 3:** Thêm `SNAPSHOT_FIELDS`, `bo_quan_he_treo`, `snapshot_of(doc)` (gọi `bo_quan_he_treo`); `freeze` và nhánh `b is None` của `diff` gọi `snapshot_of`; `diff` bọc `old` và `new` (khi đọc từ tệp) bằng `bo_quan_he_treo`. Bỏ hai chỗ tuple trường viết tay.
- [ ] **Step 4:** `uv run pytest -q` → toàn bộ PASS.
- [ ] **Step 5:** Commit `feat(store): ảnh chụp dùng chung, chụp certainty/note, bỏ quan hệ treo`.

### Task 2: Mô-đun truy vấn `studio/query.py`

**Files:**
- Create: `studio/query.py`
- Test: `tests/test_query.py`

**Interfaces:**
- Consumes: `store.versions(domain)`, `store.domains()`, `config.domain_dir(domain)`; đọc `versions/vN.json` trực tiếp theo định dạng ở Task 1.
- Produces:
  - `class KhongTraLoi(ValueError)`: bộ không tồn tại, chưa chốt, sai phiên bản, tên bộ không hợp lệ, từ khoá trống. Thông điệp: `"Chưa có bộ {bo}."`, `"Bộ này chưa chốt phiên bản nào."`, `"Không có phiên bản {n}."`, `"Từ khoá trống."`, hoặc thông điệp của `domain_dir`. Máy chủ không ghi sổ cho mọi trường hợp này.
  - `chuan_hoa(s: str) -> str`: NFD, bỏ dấu (ký tự loại `Mn`), `đ/Đ → d`, chữ thường, mọi ký tự không phải chữ/số thành khoảng trắng, gộp khoảng trắng, bỏ khoảng trắng hai đầu.
  - `ban_chot` ẩn quan hệ treo bằng một hàm cục bộ cùng quy tắc với `store.bo_quan_he_treo` (Task 1 chạy song song nên Task 2 không import nó).
  - `ban_chot(bo: str, phien_ban: int | None = None) -> tuple[int, dict[str, dict]]`: bản yêu cầu hoặc mới nhất, đã ẩn quan hệ có đầu không nằm trong bản.
  - `danh_sach_bo() -> dict`: `{"ket_qua": [{"bo", "ten", "phien_ban", "so_muc"}]}`, chỉ bộ có bản chốt; `so_muc = len(ban_chot(...)[1])`.
  - `tim(bo, tu_khoa, phien_ban=None) -> dict`: `{"bo", "phien_ban", "ket_qua": [{"ma", "loai", "ten", "dinh_nghia", "tu"?, "den"?}]}`, tối đa 10; quan hệ có `tu`/`den` = `{"ma", "ten"}`.
  - `xem_muc(bo, ma, phien_ban=None) -> dict`: không thấy `ma` → `ket_qua: []` kèm `thong_bao`; thấy → `ket_qua` là object `{"ma", "loai", "ten", "dinh_nghia", "do_chac", "note", "review_note", "nguon": {"tep", "dong", "trich"}, "tu"?, "den"?}`; `do_chac` = `certainty` hoặc `"khong_ro"`.
  - `lien_quan(bo, ma, phien_ban=None) -> dict`: `ket_qua` = danh sách quan hệ có `ma` ở một đầu, mỗi phần tử `{"ma", "ten", "tu", "den", "nguon"}`. Mã không có, hoặc có mà không quan hệ nào: cùng trả `ket_qua: []` kèm `thong_bao`.
  - `con_truot(bo: str, tu_khoa: str) -> bool`: `tim` trên bản mới nhất trả 0 kết quả; `False` khi `tim` raise `KhongTraLoi` (kể cả từ khoá trống).
  - Mọi hàm trả rỗng thì thêm `"thong_bao": "Chưa có trong ontology bản v{n}."`.

- [ ] **Step 1: Viết test thất bại.** Fixture tạo bộ `thu` với các mục: `dai_ly_thue` ("Đại lý thuế", định nghĩa nhắc "hộ kinh doanh"), `ho` ("Hộ kinh doanh"), `ho_so` ("Hồ sơ"), quan hệ `ho_so_cua_ho`; duyệt tất cả trừ `ho_so`, chốt v1; sau đó thêm và duyệt một mục `moi` mà **không** chốt. Test:
  - `test_chuan_hoa`: `chuan_hoa("  Đại   LÝ ") == "dai ly"`; `chuan_hoa("Hộ kinh doanh (khách)") == "ho kinh doanh khach"`; chuỗi NFD và NFC của "Hộ" cho cùng kết quả.
  - `test_tim_khong_dau_hoa_thuong`: `tim("thu", "dai ly")`, `tim("thu", "ĐẠI LÝ")` đều có `dai_ly_thue`.
  - `test_tim_cac_chu_khong_lien_nhau`: `tim("thu", "đại lý thuế hộ")` có `dai_ly_thue` (chữ "hộ" chỉ có trong định nghĩa).
  - `test_tim_thu_tu_uu_tien`: mục trùng tên đứng trước mục chỉ khớp qua định nghĩa.
  - `test_tim_toi_da_10`.
  - `test_khong_lo_muc_chua_chot`: `tim("thu", "moi")` rỗng kèm `"Chưa có trong ontology bản v1."`; `xem_muc("thu", "ho_so")` rỗng (mục chưa duyệt).
  - `test_quan_he_treo_trong_ban_cu`: viết tay `v1.json` có quan hệ trỏ tới mã không có trong bản → `lien_quan` không trả nó, `danh_sach_bo()["ket_qua"][0]["so_muc"]` không đếm nó dù `index.json` ghi `items` lớn hơn.
  - `test_ban_cu_thieu_certainty`: `xem_muc` trên bản viết tay thiếu `certainty` → `do_chac == "khong_ro"`.
  - `test_chua_chot`: bộ không có `versions/` → `KhongTraLoi("Bộ này chưa chốt phiên bản nào.")`.
  - `test_tham_so_xau` (Review Focus 1–3): `tim("thu", "  ,. ")` → `KhongTraLoi("Từ khoá trống.")` và `con_truot("thu", "???") is False`; `phien_ban=0`, `-1`, `99` → `KhongTraLoi("Không có phiên bản …")`; `bo="../x"`, `"THU"`, `""` → `KhongTraLoi`.
- [ ] **Step 2:** `uv run pytest -q tests/test_query.py` → FAIL (chưa có mô-đun).
- [ ] **Step 3:** Viết `studio/query.py` theo Interfaces. Xếp hạng, mỗi mục lấy bậc thấp nhất mà nó khớp, cùng bậc thì xếp theo `ten`:
  - bậc 0: `chuan_hoa(ten) == chuan_hoa(tu_khoa)`
  - bậc 1: mọi chữ khớp đầu từ trong tên
  - bậc 2: mọi chữ khớp đầu từ trong mã
  - bậc 3: mọi chữ khớp đầu từ trong `ten + " " + dinh_nghia`
- [ ] **Step 4:** `uv run pytest -q` → toàn bộ PASS.
- [ ] **Step 5:** Commit `feat(query): truy vấn bản chốt, tìm không dấu`.

### Task 3: Sổ ghi câu hỏi `studio/mcp_log.py`

**Files:**
- Create: `studio/mcp_log.py`
- Test: `tests/test_mcp_log.py`

**Interfaces:**
- Consumes: `config.domain_dir`. Ghi bằng `open(..., "a", encoding="utf-8")`, mỗi lời gọi một lần `write` một dòng.
- Produces:
  - `ghi(bo: str, cong_cu: str, tham_so: dict, phien_ban: int, so_ket_qua: int, *, luc: datetime | None = None) -> None`: thêm một dòng JSON `{"luc", "cong_cu", "tham_so", "phien_ban", "so_ket_qua"}` vào `domain_dir(bo)/"mcp_log.jsonl"`; `tham_so["tu_khoa"]` (nếu có) cắt còn 100 ký tự.
  - Thời gian luôn có múi giờ UTC: `luc` mặc định `datetime.now(timezone.utc)`, ghi bằng `isoformat(timespec="seconds")`.
  - `cau_truot(bo: str, con_truot: Callable[[str], bool], *, ngay: int = 30, toi_da: int = 20, luc: datetime | None = None) -> list[dict]`: dòng nào lỗi khi đọc (`json.JSONDecodeError`, `KeyError`, `ValueError`, `TypeError`, kể cả thời điểm không có múi giờ) thì bỏ qua; chỉ dòng `cong_cu == "tim"` và `so_ket_qua == 0` trong `ngay` ngày; gộp theo khoá `" ".join(tu_khoa.lower().split())`; mỗi nhóm `{"tu_khoa": bản gốc mới nhất, "so_lan", "lan_cuoi"}`; xếp `lan_cuoi` giảm dần; gọi `con_truot` lần lượt theo thứ tự đó, bỏ nhóm trả `False`, dừng khi đủ `toi_da`. Không có tệp → `[]`.

- [ ] **Step 1: Viết test thất bại:**
  - `test_ghi_mot_dong_moi_loi_goi`: gọi `ghi` 2 lần → tệp có 2 dòng JSON đúng trường.
  - `test_cat_tu_khoa_100`: từ khoá 150 ký tự → lưu đúng 100 ký tự.
  - `test_gop_va_dem`: `"Đại lý"`, `"đại  lý"`, `"ĐẠI LÝ"` → một nhóm, `so_lan == 3`, `tu_khoa` là bản ghi mới nhất.
  - `test_loc_30_ngay`: dòng 31 ngày trước (dùng `luc=`) không tính.
  - `test_bo_tu_khoa_nay_da_co`: `con_truot` trả `False` cho một khoá → khoá đó biến mất.
  - `test_toi_da_20_va_dung_som`: 25 khoá trượt → 20 dòng; `con_truot` được gọi đúng 20 lần.
  - `test_dong_hong_bi_bo_qua` (Review Focus 4): chèn một dòng `{"luc": "2026-` cụt → vẫn trả các dòng tốt.
- [ ] **Step 2:** `uv run pytest -q tests/test_mcp_log.py` → FAIL.
- [ ] **Step 3:** Viết `studio/mcp_log.py` theo Interfaces.
- [ ] **Step 4:** `uv run pytest -q` → toàn bộ PASS.
- [ ] **Step 5:** Commit `feat(mcp_log): sổ ghi câu hỏi và danh sách câu trượt`.

### Task 4: Máy chủ MCP và lệnh `onto-mcp`

**Files:**
- Create: `studio/mcp_server.py`, `tests/test_mcp_server.py`
- Modify: `pyproject.toml`, `uv.lock`, `README.md`

**Interfaces:**
- Consumes: mọi hàm của `query` (Task 2), `mcp_log.ghi` (Task 3).
- Produces: lệnh `uv run onto-mcp`; bốn công cụ MCP `danh_sach_bo`, `tim`, `xem_muc`, `lien_quan`, tham số đúng tên trong spec.

- [ ] **Step 1:** `uv add mcp`; thêm vào `pyproject.toml`: `[build-system] requires = ["hatchling"]`, `build-backend = "hatchling.build"`; `[tool.hatch.build.targets.wheel] packages = ["studio"]`; `[project.scripts] onto-mcp = "studio.mcp_server:main"`. `uv sync` rồi `uv run which onto-mcp` in ra đường dẫn.
- [ ] **Step 2: Viết test thất bại** `tests/test_mcp_server.py`:
  - `test_ghi_so_dung_luc` (gọi thẳng hàm công cụ trong mô-đun, không qua stdio): `tim` thành công → sổ có 1 dòng; bộ chưa chốt, bộ không tồn tại, từ khoá rỗng, sai phiên bản → trả `{"bo", "thong_bao"}` và sổ **không** thêm dòng.
  - `test_khoi_stdio`: tạo bộ đã chốt trong `tmp_path`; `exe = shutil.which("onto-mcp")` phải khác `None` (lệnh thật trong `.venv/bin`, có trên PATH khi chạy `uv run pytest`; không gọi `uv run` lồng trong test); dùng `mcp.client.stdio.stdio_client(StdioServerParameters(command=exe, args=[], env={**os.environ, "ONTO_DATA": ...}))` trong `anyio.run`; `list_tools()` trả đúng 4 tên; gọi `tim` trả kết quả có `phien_ban == 1`.
- [ ] **Step 3:** `uv run pytest -q tests/test_mcp_server.py` → FAIL.
- [ ] **Step 4:** Viết `studio/mcp_server.py`: `FastMCP("ontology-studio")`; mỗi công cụ gọi hàm `query` tương ứng, bắt `KhongTraLoi` → `{"bo": bo, "thong_bao": str(e)}` và không ghi sổ; còn lại `tim`, `xem_muc`, `lien_quan` gọi `mcp_log.ghi` với số kết quả: `len(ket_qua)` cho `tim` và `lien_quan`, `1 if ket_qua else 0` cho `xem_muc` (không dùng `len` vì `ket_qua` là object). `danh_sach_bo` không ghi sổ. Mô tả công cụ `tim` ghi: "Chỉ tra khái niệm nghiệp vụ (ví dụ: đại lý thuế, hồ sơ). Không tra tên, số điện thoại hay dữ liệu của khách." `main()` gọi `mcp.run()` (stdio).
- [ ] **Step 5:** `uv run pytest -q` → toàn bộ PASS.
- [ ] **Step 6:** README thêm mục "Cho agent đọc ontology": `claude mcp add ontology-studio -- uv --directory <đường dẫn repo> run onto-mcp`, kèm một câu: máy chủ chỉ đọc bản đã chốt.
- [ ] **Step 7:** Commit `feat(mcp): máy chủ MCP chỉ đọc qua stdio`.

### Task 5: Thẻ "Câu agent hỏi mà chưa có"

**Files:**
- Modify: `studio/app.py:63-69` (`board`), `studio/ui/index.html` (`versionsHtml`, khoảng dòng 473-515)
- Test: `tests/test_api.py`

**Interfaces:**
- Consumes: `mcp_log.cau_truot`, `query.con_truot`, `query.KhongTraLoi`.
- Produces: `GET /api/{domain}` thêm khoá `mcp_misses: [{"tu_khoa", "so_lan", "lan_cuoi"}]`; bộ chưa chốt → `[]`.

- [ ] **Step 1: Viết test thất bại** trong `tests/test_api.py`:
  - `test_mcp_misses`: tạo bộ, thêm và duyệt một mục, chốt v1; `mcp_log.ghi(..., "tim", {"tu_khoa": "đại lý"}, 1, 0)` → `GET` có `mcp_misses[0]["tu_khoa"] == "đại lý"`, `so_lan == 1`. Thêm mục "Đại lý thuế", duyệt, chốt v2 → `mcp_misses == []`.
  - `test_mcp_misses_chua_chot`: bộ mới → `mcp_misses == []`.
- [ ] **Step 2:** `uv run pytest -q tests/test_api.py` → FAIL.
- [ ] **Step 3:** Trong `board`: `mcp_misses = mcp_log.cau_truot(domain, lambda k: query.con_truot(domain, k)) if store.versions(domain) else []`.
- [ ] **Step 4:** Trong `versionsHtml` thêm một `card` tiêu đề "Câu agent hỏi mà chưa có", mỗi dòng: từ khoá, "N lần", ngày hỏi gần nhất. Rỗng: dùng khối `.empty` sẵn có với tiêu đề "Chưa có agent nào hỏi trượt." Theo đúng kiểu thẻ đang có trong file (biến CSS, `esc()`, `icon()`).
- [ ] **Step 5:** `uv run pytest -q` → toàn bộ PASS; mở `http://127.0.0.1:8030`, sang "Chốt và xuất", chụp màn hình thẻ ở cả trạng thái rỗng và có dòng, ở giao diện sáng và tối.
- [ ] **Step 6:** Commit `feat(ui): thẻ câu agent hỏi mà chưa có`.

### Task 5b: Cho người duyệt biết agent đang đọc gì và cách nối agent (PO thêm ngày 30/11, ngoài spec)

PO chọn thêm hai thứ trên màn "Chốt và xuất". Việc thứ ba PO chọn, nút "Thêm mục" từ một câu trượt, thuộc giai đoạn 2
(người thêm mục) nên để sang plan giai đoạn 2.

Agent: `agy / neon`, cùng worktree `the-cau-truot`. Lý do: sửa 3 file theo kiểu có sẵn, cần tự xem trên trình duyệt.

**Files:**
- Modify: `studio/app.py` (`board`), `studio/ui/index.html` (`versionsHtml`)
- Test: `tests/test_api.py`

**Interfaces:**
- Produces: `GET /api/{domain}` thêm khoá `mcp_cmd: str` = `f"claude mcp add ontology-studio -- uv --directory {config.ROOT} run onto-mcp"`.

- [ ] **Step 1: Viết test thất bại** `test_mcp_cmd`: `GET /api/{domain}` có `mcp_cmd` bắt đầu bằng `"claude mcp add ontology-studio -- uv --directory "`, chứa `str(config.ROOT)` và kết thúc bằng `" run onto-mcp"`.
- [ ] **Step 2:** `uv run pytest -q tests/test_api.py` → FAIL.
- [ ] **Step 3:** Thêm `mcp_cmd` vào `board`.
- [ ] **Step 4: Dòng "agent đang đọc"** ngay dưới đoạn `t-lead` của `versionsHtml`, tính từ `data.versions` (bản lớn nhất), không thêm API:
  - Có bản: `Agent đang đọc bản v{N}` kèm ghi chú bản đó nếu có; nếu `data.summary.da_duyet` lớn hơn số mục của bản đó hoặc còn mục chờ duyệt, thêm câu "Mục duyệt sau bản này agent chưa thấy cho tới khi chốt bản mới."
  - Chưa có bản: `Agent chưa đọc được gì: bộ này chưa chốt bản nào.`
- [ ] **Step 5: Thẻ "Nối agent vào ontology"** đặt sau thẻ "Câu agent hỏi mà chưa có", trước khung "Xem YAML". Dạng `<details>` đóng sẵn như khung YAML. Bên trong, đánh số từng bước bằng lời thường:
  1. Mở Terminal, dán lệnh (khối `pre.code` chứa `data.mcp_cmd`, kèm nút "Sao chép" dùng `navigator.clipboard.writeText`, đổi chữ thành "Đã chép" trong 2 giây).
  2. Mở phiên Claude Code mới, hỏi ví dụ: `Tra trong bộ {mã bộ}: đại lý thuế là gì?`
  3. Agent chỉ đọc bản đã chốt; muốn agent thấy mục mới thì chốt bản mới.
- [ ] **Step 6:** `uv run pytest -q` → toàn bộ PASS; chạy app ở cổng 8031 với `ONTO_DATA` tạm (không dùng 8030, không dùng `workspaces/` thật); chụp: bộ chưa chốt (sáng), bộ đã chốt có mục duyệt sau bản (tối), thẻ nối agent mở ra (sáng); lưu vào `.anh-chup/`.
- [ ] **Step 7:** Commit `feat(ui): cho biết agent đang đọc bản nào, hướng dẫn nối agent`.

### Task 6: Chạy thật với bộ `khai-ho`

- [ ] **Step 1:** PO duyệt ít nhất "Đại lý thuế" trong `khai-ho` rồi chốt bản 1 trên giao diện.
- [ ] **Step 2:** Đăng ký máy chủ: `claude mcp add ontology-studio -- uv --directory /Users/ngan/Documents/ontology-studio run onto-mcp`.
- [ ] **Step 3:** Trong một phiên Claude Code mới gọi `tim` với `bo="khai-ho"`, `tu_khoa="đại lý"` → có mục "Đại lý thuế" kèm `phien_ban: 1`.
- [ ] **Step 4:** Gọi `tim` với một từ khoá không có (ví dụ "hoá đơn điện tử") → `ket_qua: []`, `"Chưa có trong ontology bản v1."`.
- [ ] **Step 5:** Mở "Chốt và xuất" → thẻ có dòng "hoá đơn điện tử", 1 lần.
- [ ] **Step 6:** Chạy `kiem-chung` cho toàn nhánh trước khi báo xong.
