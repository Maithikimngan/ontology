# Sơ đồ ontology Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Người duyệt và FDE nhìn ontology của một bộ thành sơ đồ: thực thể là nút, quan hệ là mũi tên, thuộc tính nằm trong nút; xem được bản hiện tại hoặc một bản đã chốt.

**Architecture:** Mô-đun thuần `studio/graph.py` dựng dữ liệu sơ đồ từ ảnh chụp (bản chốt hoặc hiện tại) và trả JSON qua `GET /api/{domain}/graph`. Giao diện thêm tab "Sơ đồ" vẽ bằng Cytoscape.js nạp từ CDN, phiên bản cố định.

**Tech Stack:** Python ≥3.12, FastAPI, pytest; Cytoscape.js 3.30.2 (MIT) qua `https://cdnjs.cloudflare.com/ajax/libs/cytoscape/3.30.2/cytoscape.min.js`.

**Spec:** Không có spec riêng; PO giao việc trực tiếp ngày 30/11/2026 ("vẽ ontology thành sơ đồ") và để Claude quyết cách làm. Quyết định nằm ở mục "Quyết định của plan". Bối cảnh dữ liệu: `docs/superpowers/specs/2026-11-30-tang-ontology-cho-agent-design.md`.

## Global Constraints

- Chỉ đọc: sơ đồ không ghi gì vào ontology.
- Bản chốt chỉ hiện mục trong bản đó (đã ẩn quan hệ treo bằng `store.bo_quan_he_treo`). "Hiện tại" mặc định chỉ hiện mục đã duyệt; tuỳ chọn hiện thêm mục chờ duyệt. Mục đã bỏ (`da_bo`) không bao giờ hiện.
- Tên trường JSON tiếng Việt không dấu.
- Mọi chữ lấy từ dữ liệu đưa vào HTML phải qua `esc()`; trong Cytoscape dùng nhãn chữ thường (không HTML).
- `uv run pytest -q` pass toàn bộ (hiện 48 test).

## Quyết định của plan

- Chỉ vẽ `thuc_the` (nút) và `quan_he` (cạnh). `thuoc_tinh` gắn vào nút chủ. `trang_thai`, `luat`, `quy_dinh` không vẽ, chỉ đếm (`khac`), vì dữ liệu chưa ghi chúng áp lên đâu (giai đoạn 2 của spec).
- Chủ của thuộc tính: đọc `note` dạng `"Thuộc <tên thực thể>."` (theo prompt ở `studio/extract.py:34`). Máy hay ghi tên ngắn hơn tên thật: dữ liệu `khai-ho` có 5 thuộc tính ghi "Thuộc Hồ sơ." trong khi thực thể tên "Hồ sơ thuế" (mã `ho_so`). Khớp theo thứ tự, dừng ở bước đầu tiên có **đúng một** nút khớp: (1) `chuan_hoa(ten_chu) == chuan_hoa(ten nút)`; (2) `chuan_hoa(ten_chu) == chuan_hoa(mã nút)`; (3) mọi chữ của `chuan_hoa(ten_chu)` khớp đầu một từ trong tên nút (cùng quy tắc `query._khop`). Bước nào có ≥2 nút khớp thì dừng và đưa vào `thuoc_tinh_le` (không đoán bừa). Không khớp hoặc không có `note` → `thuoc_tinh_le`.
- Nguồn mục: bản chốt → `store.bo_quan_he_treo(store._snapshot(domain, n))` (agent không thấy quan hệ treo thì sơ đồ cũng không). Hiện tại → đọc thẳng `doc["items"]` lọc `status == "da_duyet"` (thêm `"de_xuat"` khi `chua_duyet`), **không** qua `snapshot_of`, để quan hệ đã duyệt có một đầu chưa duyệt không bị xoá mất.
- Quan hệ chỉ vẽ khi cả hai đầu là nút đang vẽ; còn lại (một đầu chưa duyệt, đầu không phải thực thể) vào `quan_he_le` (liệt kê tên).
- Cytoscape nạp từ CDN như Lucide đang làm (`studio/ui/index.html:9`). Đóng gói thư viện vào repo để chạy không mạng thuộc dự án "server nhiều người dùng".
- Bố cục: layout `cose` có sẵn của Cytoscape (không thêm plugin).

## Review Focus

1. Bộ chưa có thực thể nào (hoặc bản chốt toàn luật) → trạng thái rỗng "Chưa có thực thể nào để vẽ.", không lỗi JS (Task 1, Task 2).
2. Hai thực thể trùng tên sau chuẩn hoá → thuộc tính "Thuộc X." không gắn bừa: vào `thuoc_tinh_le` (Task 1).
3. Tên rất dài hoặc chứa `<script>` → nhãn hiện đúng chữ, không chạy mã (Task 2).
4. Bản chốt cũ thiếu `note` → mọi thuộc tính vào `thuoc_tinh_le`, sơ đồ vẫn vẽ (Task 1).
5. `version` không có, không phải số, hoặc là `0` → 400 với thông báo tiếng Việt (Task 1).

## Bảng task và phân công

Bậc model: Hydrogen < Neon < Carbon. `agy` viết thì Claude review.

| Task | Worktree | Phạm vi file | Lệnh xác nhận xong | Agent | Lý do |
|---|---|---|---|---|---|
| 1 | `so-do-du-lieu` | `studio/graph.py`, `studio/app.py`, `tests/test_graph.py` | `uv run pytest -q` | `agy / hydrogen` | Hàm thuần, chữ ký và test ghi sẵn |
| 2 | `so-do-giao-dien` | `studio/ui/index.html` | xem trên trình duyệt + `uv run pytest -q` | `agy / neon` | Tích hợp thư viện mới, tự chỉnh bố cục và màu theo theme |

Đợt chạy: Task 1 → gộp → Task 2 (Task 2 gọi API của Task 1).

---

### Task 1: Dữ liệu sơ đồ và API

**Files:**
- Create: `studio/graph.py`, `tests/test_graph.py`
- Modify: `studio/app.py` (thêm route)

**Interfaces:**
- Consumes: `store.load`, `store.bo_quan_he_treo`, `store.versions`; `query.chuan_hoa`; đọc `versions/vN.json` qua `store._snapshot(domain, n)` sau khi kiểm `n` có trong `store.versions`.
- Produces:
  - `du_lieu(domain: str, phien_ban: int | None = None, chua_duyet: bool = False) -> dict` trả:
    `{"bo", "phien_ban": int | None, "nut": [{"ma", "ten", "dinh_nghia", "trang_thai", "thuoc_tinh": [{"ma", "ten", "trang_thai"}]}], "canh": [{"ma", "ten", "tu", "den", "trang_thai"}], "thuoc_tinh_le": [{"ma", "ten", "note"}], "quan_he_le": [{"ma", "ten"}], "khac": {"trang_thai": int, "luat": int, "quy_dinh": int}}`.
    `trang_thai` là `"da_duyet"` hoặc `"de_xuat"`; với bản chốt luôn `"da_duyet"`. `phien_ban=None` là hiện tại; `chua_duyet=True` chỉ có tác dụng với hiện tại. `phien_ban` là `bool`, `< 1`, hoặc không có trong `store.versions` → `ValueError("Không có phiên bản {n}.")`.
  - `GET /api/{domain}/graph?version=<n>&chua_duyet=1`: gọi `_local(request)` như mọi route đọc; khai `version: str | None = None` (không khai `int`, vì FastAPI sẽ trả 422 tiếng Anh); `version` không phải chuỗi số nguyên dương → 400 `"Phiên bản phải là số nguyên dương."`; lỗi `ValueError` khác → 400 qua `_guard`.

- [ ] **Step 1: Viết test thất bại** `tests/test_graph.py` (fixture tạo bộ có: 2 thực thể `ho_so` "Hồ sơ", `ho` "Hộ kinh doanh"; thuộc tính `ma_ho_so` note "Thuộc Hồ sơ."; thuộc tính `mo_coi` note "Thuộc Kho."; quan hệ `ho_so_cua_ho`; 1 luật; 1 thực thể chờ duyệt `to_khai`):
  - `test_hien_tai_chi_da_duyet`: `nut` có đúng `ho_so`, `ho`; `canh` có `ho_so_cua_ho`; `ma_ho_so` nằm trong `thuoc_tinh` của `ho_so`; `mo_coi` trong `thuoc_tinh_le`; `khac["luat"] == 1`; không có `to_khai`.
  - `test_hien_tai_co_chua_duyet`: `chua_duyet=True` → có `to_khai` với `trang_thai == "de_xuat"`; mục `da_bo` không có.
  - `test_ban_chot`: chốt v1, duyệt thêm `to_khai` → `du_lieu(bo, 1)` không có `to_khai`, `phien_ban == 1`.
  - `test_ban_cu_thieu_note` (Review Focus 4): viết tay `v1.json` không có `note` → thuộc tính vào `thuoc_tinh_le`, nút vẫn có.
  - `test_trung_ten_khong_gan_bua` (Review Focus 2): hai thực thể cùng tên "Kho" → thuộc tính "Thuộc Kho." vào `thuoc_tinh_le`.
  - `test_ten_ngan_khop_dau_tu`: thực thể `ho_so` tên "Hồ sơ thuế", thực thể `ho` tên "Hộ kinh doanh (khách)", thuộc tính note "Thuộc Hồ sơ." → gắn vào `ho_so` (dữ liệu thật của `khai-ho`). Thêm thực thể "Hồ sơ gốc" → thuộc tính vào `thuoc_tinh_le` (hai nút cùng khớp đầu từ).
  - `test_quan_he_mot_dau_chua_duyet`: quan hệ đã duyệt, một đầu là thực thể chờ duyệt → không có trong `canh`, có trong `quan_he_le` (khi `chua_duyet=False`); có trong `canh` khi `chua_duyet=True`.
  - `test_khong_co_thuc_the` (Review Focus 1): bộ chỉ có luật → `nut == []`, `canh == []`.
  - `test_api_graph` (Review Focus 5): `GET /api/<bo>/graph` 200; `?version=99` 400 "Không có phiên bản 99."; `?version=abc`, `?version=0`, `?version=-1` 400 "Phiên bản phải là số nguyên dương."; gọi từ host lạ (`http://evil.example.com`) → 403.
- [ ] **Step 2:** `uv run pytest -q tests/test_graph.py` → FAIL.
- [ ] **Step 3:** Viết `studio/graph.py` và route. Chủ thuộc tính: `re.match(r"^\s*Thuộc\s+(.+?)\.?\s*$", note)` lấy tên, rồi khớp theo 3 bước ở "Quyết định của plan".
- [ ] **Step 4:** `uv run pytest -q` → toàn bộ PASS.
- [ ] **Step 5:** Commit `feat(graph): dữ liệu sơ đồ ontology và API`.

### Task 2: Tab "Sơ đồ"

**Files:**
- Modify: `studio/ui/index.html`

**Interfaces:**
- Consumes: `GET /api/{domain}/graph` (Task 1).

- [ ] **Step 1:** Nạp Cytoscape: `<script src="https://cdnjs.cloudflare.com/ajax/libs/cytoscape/3.30.2/cytoscape.min.js"></script>` cạnh thẻ Lucide.
- [ ] **Step 2:** Thêm tab thứ 4 "Sơ đồ" (không đánh số bước, vì không phải một bước của quy trình) vào `tabsHtml`; thêm nhánh `view === "graph" ? graphHtml()` trong `render()`.
- [ ] **Step 2b: Vòng đời.** `render()` dựng lại toàn bộ `root.innerHTML` (kể cả mỗi 4 giây khi đang đề xuất, `poll`), nên: giữ state riêng `graph = {data, ver, chuaDuyet, sel}` và biến `cy`; `graphHtml()` chỉ trả khung HTML, sau `render()` mới gắn Cytoscape vào `#cy` từ `graph.data` (gọi `cy.destroy()` trước khi tạo mới, giữ vị trí nút cũ nếu dữ liệu không đổi); chỉ gọi `GET /graph` khi vào tab lần đầu, đổi bản, đổi ô chờ duyệt, hoặc sau `decide`/`freeze`; reset `graph` và hủy `cy` trong `selectDomain()`.
- [ ] **Step 2c:** `window.cytoscape` chưa nạp được (mất mạng, CDN chặn) → khung vẽ hiện "Không tải được thư viện vẽ sơ đồ. Kiểm tra mạng rồi tải lại trang.", các tab khác vẫn chạy (giống cách `if (window.lucide)` đang làm).
- [ ] **Step 3:** `graphHtml()` gồm: hàng điều khiển (chọn "Hiện tại" hoặc "Bản N"; ô "Hiện cả mục chờ duyệt", chỉ bật khi chọn Hiện tại; nút "Xếp lại"; nút "Tải ảnh PNG" dùng `cy.png({full: true, scale: 2})`); khung vẽ cao ~560px; khung chi tiết khi bấm nút/cạnh (tên, định nghĩa, danh sách thuộc tính); dưới sơ đồ: "Thuộc tính chưa rõ thuộc thực thể nào" (`thuoc_tinh_le`), "Quan hệ chưa vẽ được" (`quan_he_le`), và một dòng đếm "Chưa vẽ: N luật, N quy định, N trạng thái".
- [ ] **Step 4:** Kiểu vẽ: nút hình chữ nhật bo góc, nhãn = tên + các thuộc tính mỗi dòng một (`text-wrap: wrap`); cạnh có mũi tên và nhãn tên quan hệ; mục `de_xuat` viền nét đứt và mờ hơn. Màu lấy từ biến CSS đang có (đọc bằng `getComputedStyle`) để đúng cả giao diện sáng và tối; đổi theme thì vẽ lại.
- [ ] **Step 5:** Trạng thái rỗng dùng khối `.empty` sẵn có: "Chưa có thực thể nào để vẽ." Lỗi API hiện qua `flash` như các thao tác khác.
- [ ] **Step 6:** `uv run pytest -q` → PASS. Chạy app ở cổng 8031 với `ONTO_DATA` tạm (không dùng 8030, không dùng `workspaces/` thật), tạo bộ có ≥5 thực thể, ≥4 quan hệ, vài thuộc tính, 1 tên chứa `<script>alert(1)</script>` (Review Focus 3); chụp: sơ đồ sáng, sơ đồ tối có mục chờ duyệt nét đứt, khung chi tiết khi bấm một nút, trạng thái rỗng. Lưu vào `.ai/anh-chup/` (đã nằm trong `.gitignore`); chỉ `git add studio/ui/index.html`.
- [ ] **Step 7:** Commit `feat(ui): tab sơ đồ ontology`.
