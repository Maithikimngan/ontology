# VerbaOnto: nối dữ liệu có cấu trúc với tài liệu, và route việc duyệt về đúng business owner — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Hai năng lực mới, mỗi năng lực có một thí nghiệm có đáp án chuẩn.

- **(A) Ánh xạ tài liệu ↔ database (cách 2).** Đề xuất và kiểm liên kết giữa mục nghiệp vụ và bảng/cột.
  - Mỗi liên kết có hai căn cứ: một câu trích tài liệu và một dòng cấu trúc.
  - Chỗ tài liệu và database nói khác nhau thành cờ.
  - Schema đổi thì mở lại đúng các liên kết bị ảnh hưởng.
- **(B) Miền nghiệp vụ, owner và câu hỏi năng lực (cách 1).**
  - Mỗi mục và mỗi câu hỏi năng lực (CQ) được gán một miền (tài chính, nhân sự, …) và tự route về hàng chờ của owner miền đó.
  - Thí nghiệm dùng một bộ dữ liệu khác bộ Sao Mai, với người duyệt là các agent đóng vai owner từng miền (giả lập, ghi rõ).

**Architecture:** Theo khuôn plan 2026-12-02.
- Logic nằm trong module: `cau_truc.py`, `extract.py`, `store.py`, cùng module mới `mien.py`.
- Route trong `app.py` mỏng, mỗi route có dòng quyền trong `auth.QUYEN`.
- Việc gọi model đi qua `jobs.py`.
- Thí nghiệm mới là `paper/experiments/tn14_route_owner.py` và `tn15_anh_xa.py`. Hai script gọi đúng hàm của app, ghi JSON kèm `meta`, tb ± độ lệch qua 3 lượt.
- Bộ thử và đáp án được lưu trước khi chạy bộ kiểm.

**Tech Stack:** Python ≥3.12, FastAPI, pytest. Không thêm phụ thuộc. Agent đóng vai chạy qua `claude -p` (`common.goi_claude`) hoặc `agy -p` (Gemini), tuỳ PO chọn.

**Spec:**
- Yêu cầu PO 2026-12-03: "làm cách 2; cách 1 thì kiếm bộ dữ liệu khác để có thể kiểm tra, sinh dữ liệu và người duyệt dùng agent chia nhiều role".
- Báo cáo chấm lượt 6: `paper/ccfa-review-reports/verbaonto-demo-review-ban5.md`.

## Bối cảnh

- **Điểm mới reviewer công nhận ở lượt 6** (Novelty 4): mở lại quyết định theo câu trích khi tài liệu đổi. (A) mở rộng điểm này sang database. Colrows chỉ đánh dấu "Invalid" khi schema đổi; NVIDIA mới có kế hoạch (issue #259); Bảng 1 ghi rằng không hệ thống nào làm theo căn cứ hai phía.
- **Hiện trạng cấu trúc database:**
  - `cau_truc.van_ban` chuyển schema thành văn bản, mỗi cột một dòng (`CỘT bang.cot: KIEU, không rỗng — chú thích`).
  - Model trích các dòng này như trích tài liệu.
  - Chưa có liên kết tường minh giữa mục và cột.
  - `CHECK (... IN (...))` hiện được nhận ra là ràng buộc rồi bỏ qua, chưa giữ danh sách giá trị.
- **(B) tự nó không mới:** Collate có owner, domain, Tasks. Giá trị của (B) cho bài là cho phép chạy thí nghiệm duyệt theo nhiều owner, rồi về sau với owner thật. Bài phải nói rõ phần owner là giả lập.

## Global Constraints

- **Dữ liệu cũ đọc như cũ, không migration.** Chỉ thêm khoá tùy chọn:
  - mục có `mien` và `source_ct`;
  - `KINDS` thêm `anh_xa`;
  - `ontology.json` có `owners` và `cau_hoi`;
  - `Cot` có `gia_tri` (danh sách giá trị cho phép, mặc định rỗng).
- **Đổi `van_ban` thì đổi mã băm của tệp `.cau-truc`.** Dòng cột chỉ được thêm phần `, giá trị: a | b | c` (đặt trước ` — chú thích`, tối đa 20 giá trị rồi `| …(+n)`, mỗi giá trị qua `_mot_dong`) khi `gia_tri` khác rỗng. Schema không có `CHECK IN` cho ra văn bản y hệt trước, có test khoá chuỗi.
- **Không cấu hình `owners` thì hành vi không đổi:** ai có vai trò `duyet` cũng duyệt được mọi mục. Có `owners` thì:
  - `store.decide` và `store.duyet_tat_ca` ném `PermissionError` nếu người duyệt không thuộc owner của `mien` của mục và không có vai trò `quan_tri`; `app._guard` thêm nhánh `PermissionError → 403`. `duyet_tat_ca` kiểm quyền cho toàn bộ `ids` trong `_LOCK` trước khi đổi mục nào (một mục sai miền thì không đổi mục nào);
  - mục `mien = None`, hoặc thuộc miền không còn owner, vào hàng chung: xem câu hỏi 3.
- Mọi route mới có dòng trong `auth.QUYEN`, gọi `_guard(store.load, domain)` trước (để `test_auth` với bộ chưa có nhận 400), và `test_moi_route_co_trong_bang_quyen` phải pass.
- Việc gọi model trong app đi qua `jobs.py`: job `de_xuat_anh_xa` (T3) và `gan_mien` (T6), mỗi job một route `POST` (vai trò `duyet`) và một nút trong UI (T7). `sinh_cau_hoi` (T9) chỉ phục vụ thí nghiệm, đặt ở `paper/experiments/`, không vào `studio/` và `ontology.json`.
- **Gán miền theo luật trước:** theo nguồn (tên tệp, hoặc mẫu tên bảng trong `owners[m].nguon`). Chỉ khi luật không quyết được mới gọi LLM. LLM trả `{mien, tin_cay}`; `tin_cay < 0.7` thì `mien = None` và mục vào hàng chung. Không đoán.
- **Agent đóng vai owner** ghi `by = "gia-lap-owner-<mien>"`. Bài và JSON gọi đây là "duyệt giả lập", không bao giờ là "người duyệt".
- **Thí nghiệm:**
  - không đường dẫn tuyệt đối;
  - `meta` có `commit`;
  - đã có kết quả thì không gọi lại, trừ khi chạy với `--chay-lai`;
  - có `--tran-usd`.
- `uv run pytest -q` pass toàn bộ (hiện 567). Test không gọi model thật.

## Review Focus

1. **Đổi `van_ban`:** mọi workspace cũ (Sao Mai, tn9–tn13) đọc lại không bị cờ "tài liệu đổi" giả (T1).
2. **Phân quyền theo miền** (T6): bypass qua `duyet_tat_ca`, qua sửa mục (`sua`), qua mở lại; người `quan_tri` vẫn duyệt được; xoá owner khi mục đang chờ.
3. **Mục `anh_xa` khi một phía bị bỏ** (T2, T4): mục nghiệp vụ mà nó trỏ tới bị `bo` thì `anh_xa` treo, xử lý giống quan hệ treo (`bo_quan_he_treo`). Cột bị xoá thì mở lại.
4. **Rò dữ liệu đáp án vào bộ kiểm** (T8, T10, T11): đáp án sinh trước và lưu trước, prompt bộ kiểm không thấy đáp án.

## Tasks

| Task | Việc | Agent | Lý do |
|---|---|---|---|
| T1 | `cau_truc`: đọc `CHECK (col IN (...))`, `ENUM(...)` vào `Cot.gia_tri`; `van_ban` in giá trị; `db_mcp` để `gia_tri` rỗng (ghi rõ giới hạn) | `claude` | Đổi văn bản → đổi mã băm của dữ liệu đã lưu; sai thì khó thấy bằng test |
| T2 | `store`: kind `anh_xa` (`muc`, `cot`, `source_ct`); kiểm hai căn cứ; treo khi mục đích bị bỏ; snapshot, YAML, RDF, MCP `xem_muc` trả ánh xạ | `claude` | Đổi dạng dữ liệu lưu và bản chốt |
| T3 | `extract.de_xuat_anh_xa`: lớp luật (chuẩn hoá tên, từ điển viết tắt VB6, khoá ngoại) + lớp LLM cho phần còn lại; qua `verify` hai phía | `agy / neon` | Nhiều hàm trong `extract.py`, theo kiểu sẵn có |
| T4 | Mâu thuẫn tài liệu ↔ database: luật (giá trị cho phép ≠ danh sách trong tài liệu, `không rỗng` ≠ "không bắt buộc", kiểu số ≠ định dạng) + `ra_soat_mau_thuan` nhận cặp căn cứ; cờ qua `add_flags` | `agy / neon` | Mở rộng cơ chế cờ có sẵn |
| T5 | Schema đổi: tải lại `.cau-truc` cùng tên đi qua `cap_nhat`; mở lại mục và `anh_xa` có dòng cột bị đổi hay xoá; test riêng cho cột đổi kiểu, cột bị xoá, thêm `CHECK` | `claude` | Đụng dữ liệu đã duyệt; sai thì mất quyết định |
| T6 | `mien.py`: `owners` trong `ontology.json`; `gan_mien` (luật rồi LLM, qua job); `hang_cho(user)`; chặn quyền trong `decide`/`duyet_tat_ca`; route `GET /api/{d}/hang-cho` (vai trò `duyet`), `PUT /api/{d}/owners` (vai trò `quan_tri`), `POST /api/{d}/gan-mien` (vai trò `duyet`) | `claude` | Phân quyền: sai thì rò hoặc bypass |
| T7 | UI: thẻ `anh_xa` hiện hai câu trích; lọc "Hàng chờ của tôi"; màn hình owner (quản trị) | `agy / neon` | Giao diện cần tự xem và chỉnh |
| T8 | Dựng bộ dữ liệu D2 (xem câu hỏi 1 cho PO) vào `paper/du-lieu/d2/` kèm `nguon.md` (nguồn, giấy phép, ngày tải) và đáp án: miền của từng tài liệu/bảng, bảng ánh xạ chuẩn, các chỗ lệch cài sẵn; thêm đáp án ánh xạ cho Sao Mai (`paper/du-lieu/sao-mai/dap_an_anh_xa.json`) | `agy / carbon` | Nhiều bước, phải tự thiết kế đáp án |
| T9 | Sinh CQ cho thí nghiệm: `paper/experiments/sinh_cq.py`; mỗi CQ kèm câu trích, qua `sources.locate`, gán miền bằng `mien.gan_mien_van_ban`; lưu `ket-qua/tn14_cq.json` | `agy / neon` | Theo khuôn `propose`, không đụng app |
| T10 | `tn15_anh_xa.py`: trên Sao Mai + D2 (bảng thí nghiệm bên dưới), n = 3 | `agy / neon` | Script thí nghiệm theo khuôn tn11/tn12 |
| T11 | `tn14_route_owner.py`: agent đóng vai owner từng miền + một người duyệt chung (bảng thí nghiệm bên dưới), n = 3 | `agy / carbon` | Nhiều bước, nhiều agent, dễ rò đáp án |
| T12 | Thêm số vào `tong_hop.SO_LIEU`, viết mục 4.6–4.7 của bài, cập nhật Bảng 1 | `claude` | Câu chữ của bài, phải khớp số |

Theo quy tắc review: task Claude viết thì Carbon review, task `agy` viết thì Claude review. Model fail 2 lần trên cùng task thì nâng bậc.

### T1 — giá trị cho phép trong cấu trúc

- [ ] Test: `CREATE TABLE t (TrangThai NVARCHAR(30) NOT NULL CHECK (TrangThai IN ('Nhap','DaNop','BiTraLai')))` → `Cot.gia_tri == ["Nhap","DaNop","BiTraLai"]`. Có thêm biến thể `CONSTRAINT ck CHECK (...)` ở mức bảng, và MySQL `ENUM('a','b')`.
- [ ] Test khoá chuỗi: `van_ban` của `paper/tai-lieu-mau/he-thong-cu.sql` không đổi một byte so với trước. Tạo thư mục mới `tests/du-lieu/` và lưu chuỗi mong đợi vào `tests/du-lieu/he-thong-cu.van-ban.txt` (sinh từ commit trước T1).
- [ ] Test định dạng: cột có cả `gia_tri` và chú thích ra `CỘT t.TrangThai: NVARCHAR(30), không rỗng, giá trị: Nhap | DaNop | BiTraLai — chú thích`; 25 giá trị ra 20 giá trị rồi `| …(+5)`; giá trị có xuống dòng bị gộp một dòng.
- `db_mcp` (đọc DB thật) không đọc ràng buộc `CHECK`, nên `gia_tri` rỗng; ghi giới hạn này vào docstring và README, không cài thêm ở plan này.
- Ghi chú tên tệp: tải qua app ra `he-thong-cu.sql.cau-truc`, còn `common.nap_bo` ra `he-thong-cu.cau-truc`. Test và thí nghiệm không giả định tên, tìm theo đuôi `.cau-truc`.
- [ ] Cài đặt và chạy test. Commit.

### T2 — kind `anh_xa`

Dạng mục:

```json
{"id": "anh_xa_ho_kinh_doanh__tbl_HKD", "kind": "anh_xa", "name": "Hộ kinh doanh ↔ tbl_HKD",
 "muc": "ho_kinh_doanh", "cot": "tbl_HKD",
 "source": {"file": "quy-trinh-tiep-nhan.md", "line": 4, "quote": "...", "sha256": "..."},
 "source_ct": {"file": "he-thong-cu.cau-truc", "line": 9, "quote": "BẢNG tbl_HKD", "sha256": "..."}}
```

- `cot` là `bang` hoặc `bang.cot`.
- `source_ct.quote`: với cột là **nguyên một dòng** `CỘT ...`; với bảng là đúng tiền tố `BẢNG <ten>` (không lấy phần `(bảng, N cột)`, để thêm/xoá cột khác không làm câu trích của ánh xạ cấp bảng mất).
- `verify` nhận mục nếu: `muc` tồn tại (đã có, hoặc cùng lượt); `source.quote` có trong tài liệu (`sources.locate` như cũ); `source_ct.quote` so **cả dòng** (cột) hoặc **tiền tố tới khoảng trắng** (bảng) với một dòng của văn bản cấu trúc, không dùng `locate` (khớp chuỗi con); và dòng đó nói về `cot`. `verify` tự nạp tệp `.cau-truc` của bộ, kể cả khi `names` chỉ có tài liệu thường.
- Khi nhận mục, ghim cả tệp `.cau-truc` (`sources.ghim`) như với tài liệu, để `_ban_cu` đối chiếu được vùng đổi ở T5.
- Thêm `"muc", "cot", "source_ct"` vào `SNAPSHOT_FIELDS` và `TRUONG_DE_XUAT_LAI`.
- Treo: sửa `store.bo_quan_he_treo` để bỏ cả `anh_xa` có `muc` không nằm trong ảnh chụp; `query._bo_quan_he_treo` bị xoá, `query.ban_chot` gọi `store.bo_quan_he_treo` (một chỗ, hết lệch).
- `nli.gan_nli` bỏ qua `kind == "anh_xa"`.
- Xuất: YAML gom dưới khoá `anh_xa:` (mỗi mục `muc`, `cot`, hai câu trích); `store.diff` so cả `muc`, `cot`; RDF: `iri(muc) os:mapsTo "bang.cot"^^xsd:string` gắn trên node của mục nghiệp vụ, node `anh_xa` riêng không xuất; `source_ct` không xuất ra RDF (ở YAML và MCP đã có). `shapes.ttl` thêm `os:mapsTo` kiểu chuỗi.
- [ ] Test các trường hợp loại:
  - thiếu `source_ct`;
  - `source_ct.quote` không có;
  - `cot` không khớp dòng;
  - `muc` không có.
- [ ] Test treo: mục nghiệp vụ bị `bo` thì snapshot và `query.ban_chot` không chứa `anh_xa` trỏ tới nó.
- [ ] Test bản chốt: `vN.json` có đủ `muc`, `cot`, `source_ct`.
- [ ] Test phục vụ: `onto-mcp xem_muc(ho_kinh_doanh)` trả `anh_xa: [{"cot": "tbl_HKD", ...}]`. RDF có `os:mapsTo` và vẫn qua SHACL.

### T3 — đề xuất ánh xạ

- Lớp luật:
  - Chuẩn hoá: bỏ dấu, tách CamelCase và `_`, bỏ tiền tố `tbl_`.
  - Từ điển viết tắt mặc định trong `studio/viet_tat.yaml` (`HKD` hộ kinh doanh, `NV` nhân viên, `HD` hoá đơn, `TK` tờ khai, `HS` hồ sơ, `MST` mã số thuế, `PT` phụ trách, …). Mỗi bộ có thể thêm `domain_dir/viet_tat.yaml`, gộp đè lên bản mặc định. Không làm màn hình sửa.
  - Khớp tên mục với tên bảng/cột. Khoá ngoại → gợi ý quan hệ.
- Chỉ ánh xạ mục lấy từ tài liệu thường; bỏ qua mục có `source.file` đuôi `.cau-truc` (39/146 mục của bộ mẫu), vì bản thân chúng đã là mục của database.
- Lớp LLM chỉ nhận phần lớp luật không khớp, prompt riêng `PROMPT_ANH_XA`, qua cùng cổng `verify`.
- Chạy qua job `jobs.start_de_xuat_anh_xa`, route `POST /api/{d}/anh-xa/de-xuat` (vai trò `duyet`).
- [ ] Test lớp luật trên `he-thong-cu.sql`, với bảng ánh xạ mong đợi nhỏ lưu trong test.

### T4 — mâu thuẫn tài liệu ↔ database

- [ ] Ba luật, mỗi luật một test:
  - Tài liệu liệt kê các trạng thái {A, B, C, D} (mục `trang_thai` nối qua `anh_xa` tới cột có `gia_tri`), còn `gia_tri` là {A, B, C}.
  - Tài liệu nói "không bắt buộc" mà cột `không rỗng`, hoặc ngược lại.
  - Tài liệu nói số có định dạng (ví dụ MST 10 hoặc 13 số) mà kiểu cột ngắn hơn.
- [ ] Cờ có `loai = "lech_cau_truc"`, gắn vào **mục nghiệp vụ** (`item = muc`), kèm `source` (câu trích tài liệu), `source_ct` (dòng cấu trúc) và `qua` (mã `anh_xa`). Gắn vào mục nghiệp vụ vì `can_can_cu`, `noi_khac` trong bản chốt và `onto-mcp` đều đọc cờ theo mục; agent đọc mục là thấy chỗ lệch.
- [ ] `add_flags`: nhánh `loai == "lech_cau_truc"` chống trùng theo `(item, loai, source.quote, source_ct.quote)`, không theo `sha256` (nhánh `tai_lieu_doi` giữ nguyên). Test: hai chỗ lệch khác nhau trên cùng mục, cùng tài liệu → hai cờ; tài liệu sửa ở đoạn khác → cờ đã đóng không mở lại.
- [ ] `snapshot_of`, `query`, `rdf` đọc thêm `source_ct` của cờ nếu có.

### T5 — schema đổi

- [ ] `extract.cap_nhat`, `extract.kiem_lai`, `store.cap_nhat_nguon` và điều kiện 400 ở `app.cap_nhat` xét cả `source_ct.file`, không chỉ `source.file`. Mục `anh_xa` có `source_ct` trỏ vào tệp đổi được tìm lại câu trích (`_tim_lai`) và ghi lại `source_ct`.
- [ ] Mục `anh_xa` mất câu trích không đi qua `thay_the` → `propose` (prompt mục thường không hiểu `anh_xa`); chuyển sang `de_xuat_anh_xa` giới hạn vào `muc` đó.
- [ ] Test: lưu lại `he-thong-cu` với `tbl_HKD.GoiDV` bị xoá, `tbl_HD.TongTien` đổi kiểu, `tbl_HS.TrangThai` thêm `CHECK`. Kết quả mong đợi:
  - các mục và `anh_xa` trích ba dòng cột đó bị mở lại (`danh_dau_tai_lieu_doi`);
  - mục thường trích nguyên dòng `BẢNG tbl_HKD (bảng, 7 cột)` cũng bị mở lại, vì dòng đó đổi thành `6 cột`. Test ghi rõ điều này là đúng thiết kế (dòng câu trích đã đổi); `anh_xa` cấp bảng trích `BẢNG tbl_HKD` thì giữ nguyên;
  - mục khác giữ nguyên quyết định; không có cờ trùng khi lưu lại lần hai.
- [ ] Kích hoạt ở tầng route: `app.luu_cau_truc` thấy trùng tên và văn bản khác thì trả kèm `can_cap_nhat: true`, UI hiện nút "Cập nhật theo bản mới" sẵn có. **Không** gọi job từ trong `cau_truc.luu` (đang được gọi đồng bộ ở test và `common.nap_bo`).

### T6 — miền và owner

`owners` trong `ontology.json`:

```json
{"tai_chinh": {"ten": "Tài chính", "nguoi": ["owner_tc"], "nguon": ["chinh-sach-tai-chinh.md", "tbl_HD*", "tbl_TK*"]}}
```

- `gan_mien(domain, ids=None, runner=None)`:
  - luật theo `source.file`, `source_ct`, mẫu tên bảng;
  - còn lại gọi LLM theo lô 40, có trần;
  - ghi `mien` và `mien_boi` (`luat` | `llm:<tin_cay>`).
- [ ] Test `gan_mien`: luật theo tệp, theo mẫu tên bảng (`tbl_HD*`), theo `source_ct`; runner giả trả `tin_cay 0.6` → `mien = None`; 85 mục chưa gán → 3 lô (40/40/5); mục đã có `mien_boi = "luat"` không bị LLM ghi đè.
- [ ] Test phân quyền (TestClient + `tai_khoan`):
  - owner tài chính duyệt mục nhân sự → 403, cả qua `duyet_tat_ca` (và không mục nào trong lô bị đổi);
  - sửa mục (`sua`) và mở lại mục miền khác → 403;
  - `quan_tri` → 200;
  - mục `mien = None` → theo câu trả lời câu hỏi 3;
  - không có `owners` → hành vi cũ;
  - gọi trực tiếp `store.decide` (như thí nghiệm) cũng ném `PermissionError`.
- [ ] Test `PUT /api/{d}/owners`: người không có trong `tai_khoan` → 400; người chỉ có vai trò `xem` → 400; xoá hết owner của một miền còn mục `de_xuat` → được phép, các mục đó vào hàng chung, trả kèm số mục bị chuyển.

### T7 — giao diện

- Thẻ `anh_xa`: hai câu trích (tài liệu bên trái, dòng cấu trúc bên phải), nút mở mục nghiệp vụ.
- Cờ `lech_cau_truc` hiện hai câu trích cạnh nhau như cờ mâu thuẫn.
- Bộ lọc "Hàng chờ của tôi" (gọi `GET /hang-cho`), nhãn miền trên mỗi thẻ; nút "Gán miền" và "Đề xuất ánh xạ" chạy job.
- Màn hình owner (chỉ `quan_tri`): bảng miền × người × mẫu nguồn.
- [ ] Kiểm bằng `kiem-chung` trên app thật (ảnh chụp), không chỉ test.

### T8 — bộ dữ liệu D2

Chờ PO chọn ở câu hỏi 1. Yêu cầu chung:
- 4–5 miền;
- mỗi miền có tài liệu không cấu trúc và có bảng;
- có giấy phép cho phép dùng lại;
- đáp án lưu trước: `d2/dap_an_mien.json`, `d2/dap_an_anh_xa.json`, `d2/lech_cai_san.json` (10 chỗ tài liệu ↔ database lệch, chèn có ghi lại vị trí).

### T9 — sinh CQ cho thí nghiệm

- `paper/experiments/sinh_cq.py --bo d2 --n 100`: mỗi miền khoảng 20 CQ, mỗi CQ kèm câu trích (kiểm bằng `sources.locate`), đáp án ngắn và miền.
- Agent sinh CQ khác agent chấm (khác model hoặc khác lượt, ghi trong `meta`). Lưu `ket-qua/tn14_cq.json` trước khi chạy tn14, không sinh lại nếu đã có.

### T10 — thí nghiệm ánh xạ (tn15)

- Độ đúng và độ phủ ánh xạ so với đáp án, hai cấu hình: chỉ lớp luật; luật + LLM. Chạy trên Sao Mai (đáp án từ T8) và D2.
- Tỉ lệ bắt được và độ đúng trên 10 chỗ lệch cài sẵn.
- Schema đổi 5 chỗ: số mục mở lại đúng, thiếu, thừa (giống tn12).
- n = 3.

### T11 — thí nghiệm owner (tn14)

- **Bộ thử:** D2.
  - Đề xuất một lần, dùng chung cho mọi điều kiện.
  - Cài 30 mục sai độc lập kiểu tn10, chia đều theo miền, lưu trước.
  - Sinh 100 CQ (khoảng 20 mỗi miền), có đáp án do agent soạn khác người chấm, lưu trước.
- **Thứ tự:** đề xuất → cài 30 mục sai → `gan_mien` (mục cài sai được route bằng đúng cơ chế như mục thường) → chạy từng điều kiện trên bản sao workspace.
- **Điều kiện:**
  - (g) một agent duyệt chung, xem mọi mục;
  - (o) mỗi agent owner chỉ xem hàng chờ miền mình (route theo T6); mục `mien = None` do agent duyệt chung của (g) duyệt, ghi riêng số mục này;
  - (t) chính model đề xuất tự rà lại mục của mình, cùng prompt duyệt, không có mô tả vai trò.
  - Prompt vai owner có mô tả vai trò và chỉ tài liệu của miền đó. Prompt người duyệt chung có mọi tài liệu.
- **Số đo:**
  - Độ đúng route (mục, CQ) so với đáp án miền.
  - Tải mỗi owner.
  - Tỉ lệ bắt được mục cài sai, theo điều kiện và theo miền.
  - Agent trả lời 100 CQ qua MCP trên bản chốt của mỗi điều kiện: đúng, sai, từ chối; chấm bằng model khác.
  - n = 3 cho phần duyệt; phần trả lời CQ theo phương án chi phí PO chọn ở câu hỏi 4.
- **Hạ tầng:** nếu PO chọn Gemini ở câu hỏi 2, thêm `common.goi_agy` (gọi `agy -p --output-format json`). `agy` không trả chi phí, nên `Ngansach` đếm số lời gọi với trần `--tran-loi-goi` thay cho USD, và JSON ghi rõ "chi phí: không đo, tính theo hạn mức Gemini".

### T12 — bài viết

- Thêm số tn14, tn15 vào `tong_hop.SO_LIEU`; viết mục 4.6 (ánh xạ, tn15) và 4.7 (route owner, tn14, ghi rõ "duyệt giả lập") ngay sau 4.5; thêm cột/ô Bảng 1 nếu số đỡ được.

## Câu hỏi cho PO

1. **Bộ dữ liệu D2** (cho cách 1, dùng cả cho cách 2). Đề xuất theo thứ tự:
   - (a) **Odoo Community**: schema thật của các module `account`, `hr`, `sale`, `stock`, `purchase`, cùng tài liệu người dùng của Odoo (CC BY-SA 4.0). Miền tự nhiên theo module, tài liệu nói về đúng các bảng đó. Tiếng Anh. Odoo khai báo bảng bằng ORM Python, không có tệp `.sql`; cách lấy: chạy Odoo + Postgres trong Docker (máy đã có Docker), cài 5 module, `pg_dump --schema-only` → `cau_truc.doc_sql` (đã đọc được DDL Postgres). Thêm khoảng nửa ngày. Odoo không sinh `CHECK IN` cho trường `selection`, nên luật lệch giá trị của T4 chỉ thử được trên các chỗ lệch cài sẵn.
   - (b) **Văn bản pháp luật Việt Nam công khai** cho phần tài liệu (Luật Kế toán, Bộ luật Lao động, NĐ 123/2020 về hoá đơn, Luật BHXH, NĐ 13/2023 về dữ liệu cá nhân), ghép với schema AdventureWorks (MIT; các schema HumanResources, Sales, Purchasing, Production). Tài liệu thật, tiếng Việt, nhưng tài liệu và schema không cùng một công ty: phần ánh xạ (A) và 10 chỗ lệch thành gượng ép, nên chỉ hợp cho (B).
   - (c) **Công ty giả định nhiều phòng ban do LLM sinh**. Đáp án dễ, nhưng lại là dữ liệu tự soạn, đúng điểm reviewer đã chê.
2. **Agent đóng vai owner** dùng họ model nào: Gemini qua `agy` (khác họ với Claude đề xuất, đỡ tự đồng ý với chính mình; tốn hạn mức Gemini) hay Claude.
3. **Mục chưa gán được miền** vào hàng chung cho mọi người `duyet` hay chỉ cho `quan_tri`?
4. **Trần chi phí** (ước cũ 15–30 USD là sai). Phần đắt là agent trả lời CQ qua `onto-mcp`: tn3 tốn 7,10 USD cho 42 câu, khoảng 0,17 USD/câu với Opus. Các phần còn lại (gán miền, duyệt giả lập, chấm, tn15) khoảng 10 USD. Ba phương án:
   - (i) trả lời CQ bằng Sonnet, n = 1: 300 câu, khoảng **30 USD** tổng (đề xuất);
   - (ii) trả lời CQ bằng Opus, n = 1: khoảng **60 USD**;
   - (iii) trả lời CQ bằng Opus, n = 3: 900 câu, khoảng **160 USD**.
5. **(Argon hỏi thêm)** Plan đã tự chốt: CQ chỉ phục vụ thí nghiệm (không thành tính năng app); từ điển viết tắt là tệp cấu hình, không có màn hình; cờ `lech_cau_truc` gắn vào mục nghiệp vụ. PO muốn khác thì báo.
