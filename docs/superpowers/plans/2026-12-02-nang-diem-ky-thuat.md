# VerbaOnto: nâng điểm kỹ thuật demo paper (7 khuyến nghị) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Thêm năm năng lực còn thiếu (nhãn NLI từng mục, đo công duyệt, cập nhật khi tài liệu đổi, rà mâu thuẫn toàn ontology, xuất RDF có truy nguồn + SHACL), chạy bốn thí nghiệm có đáp án chuẩn với n = 3, đổi tên hệ thống thành VerbaOnto, viết bản tiếng Anh 5 trang cho ESWC 2027 Posters & Demos (hạn 18/3/2027), rồi chấm lại.

**Architecture:** Mỗi năng lực là hàm trong module của nó (`extract.py`, `nli.py`, `rdf.py`, `store.py`), route mỏng trong `app.py` có dòng quyền trong `auth.QUYEN`; việc gọi model hoặc chạy lâu đi qua `jobs.py`. Thí nghiệm mới ở `paper/experiments/tn9`–`tn12`, gọi đúng hàm của ứng dụng, ghi JSON kèm `meta` và trung bình ± độ lệch chuẩn qua 3 lượt. Bộ thử có đáp án chuẩn được dựng và lưu trước khi chạy bộ kiểm nào, không lọc bằng bộ kiểm.

**Tech Stack:** Python ≥3.12, FastAPI, pytest; thêm `rdflib>=7` (chính), `pyshacl>=0.26` (dev), extra tùy chọn `nli` = `transformers>=4.44`, `torch>=2.4`, `sentencepiece`, `protobuf` (mô hình `MoritzLaurer/mDeBERTa-v3-base-xnli-multilingual-nli-2mil7`).

**Spec:** Khuyến nghị kỹ thuật 1–7 (mục "Bối cảnh"); báo cáo chấm vòng 4 `paper/ccfa-review-reports/ontology-studio-demo-review.md` (mục 14, D018–D028); `reviews/code_review_report.md`; review plan `.ai/plan-reviews/2026-12-02-nang-diem-ky-thuat.md`.

### Bối cảnh

1. Thí nghiệm có đáp án chuẩn: RAG vs ontology tự duyệt vs ontology người duyệt, ablation (bỏ cổng câu trích, bỏ cờ), 3 lượt, tb ± độ lệch.
2. Nhãn NLI từng mục (chỉ gắn nhãn), bộ cài lỗi dựng độc lập với so khớp chuỗi.
3. Đo công duyệt: thẻ hiện đoạn bằng chứng, ghi thời gian mỗi thẻ, giây/mục và tỉ lệ đồng ý/sửa/bỏ.
4. Cập nhật khi tài liệu đổi: chỉ đề xuất lại vùng đổi, mục bị ảnh hưởng về hàng duyệt, đo số mục phải duyệt lại.
5. Mâu thuẫn toàn ontology: chọn mục đã có theo độ liên quan thay `ds[:200]`, lượt rà sau đề xuất, recall/precision trên cặp cài sẵn.
6. Xuất RDF có truy nguồn + SHACL.
7. Đổi tên (VerbaOnto), thêm Collate Ontology Studio và hệ của AgentFlow+ vào Bảng 1.

PO đã quyết (2026-12-02): tên VerbaOnto; người duyệt điều kiện `a` là business owner; chạy bằng gói Claude Team (tốn hạn mức, không trả thêm); gộp các sửa chữ vòng 4; nơi nộp ESWC 2027 Posters & Demos.

## Global Constraints

- Mục và cờ đã lưu không đổi dạng; chỉ thêm khoá tùy chọn: mục có `nli`; mục `history[]` có `giay`; cờ có `loai`. Dữ liệu thiếu các khoá này đọc như cũ. Không migration.
- Mọi route mới có dòng trong `auth.QUYEN` (`studio/auth.py`) và giá trị mẫu cho tham số mới trong `tests/test_auth.py::_dien`; `test_moi_route_co_trong_bang_quyen` phải pass.
- Việc gọi model hoặc chạy > 2 giây (đề xuất, rà, NLI, cập nhật) đi qua `jobs.py`, trả 409 khi job khác đang chạy, như `propose`.
- NLI chỉ gắn nhãn `item["nli"] = {"nhan": "keo_theo"|"trung_lap"|"mau_thuan", "diem": float, "mo_hinh": str, "chu": str}`; không loại, không chặn duyệt. Sửa mục xoá `nli`. Không có extra `nli` thì app chạy bình thường, `GET /api/{domain}` trả `nli_san_sang: false`.
- Thí nghiệm: không đường dẫn tuyệt đối; `claude` lấy từ `common.claude_bin()`. Mỗi JSON có `meta` = `{"commit", "model", "claude_version", "chay_luc", "so_luot"}`. Kết quả đã có thì không gọi model lại (kiểm **trước** khi gọi), trừ `--chay-lai`.
- Thí nghiệm không sửa workspace đã commit (`paper/experiments/workspaces/demo-sau-buoc-2`): luôn chép sang `paper/experiments/workspaces/<tn>-luot<k>-<dk>/` rồi làm trên bản chép.
- Bộ thử có đáp án chuẩn (tn10, tn11) được lưu (`*_bo_thu.json`) trước khi chạy bộ kiểm; không lọc bộ thử bằng kết quả bộ kiểm.
- Hạn mức: chạy bằng gói Team; script in chi phí quy đổi cộng dồn (từ `total_cost_usd` của CLI) và dừng ở `--tran-usd` để chia đợt.
- `uv run pytest -q` pass toàn bộ (hiện 456). Test không gọi model thật, không tải mô hình NLI thật.

## Review Focus

1. Dữ liệu cũ (workspace trước `65def14`: câu trích không có `sha256`, mục không `nli`, cờ không `loai`) → mọi route, `export_yaml`, `version_ttl` (qua SHACL), `onto-mcp` vẫn chạy (Task 4, 5, 6, 7).
2. Tài liệu đổi khi đang có job; tài liệu bị xoá rồi thêm lại cùng tên; đổi hai lần liên tiếp → 409 khi có job; mục mất câu trích về `de_xuat` đúng một lần, không cờ trùng (Task 5).
3. Mục mâu thuẫn nằm ngoài `toi_da` mục đầu theo thứ tự lưu → vẫn vào prompt khi liên quan; rà lần hai không tạo cờ trùng; bộ ≤ 40 mục vẫn được rà (Task 2, 3).
4. Tên, định nghĩa, câu trích có `"`, `<`, `\n`, chữ tổ hợp NFD, id có `/` và khoảng trắng; quan hệ trỏ tới quan hệ → Turtle parse lại được, qua SHACL, nhãn ra NFC (Task 7).
5. `giay` gửi kèm quyết định là âm, `NaN`, `Infinity`, > 1 giờ; quyết định bị từ chối (thiếu căn cứ) rồi gửi lại → không ghi thời gian cho quyết định bị từ chối, thống kê không lệch (Task 6).

## Bảng task và phân công

Bậc model: Hydrogen < Neon < Carbon. Claude viết thì `agy / carbon` review; `agy` viết thì Claude review.

| Task | Worktree | Phạm vi file | Agent | Lý do |
|---|---|---|---|---|
| 1 | `tn-ha-tang` | `paper/experiments/common.py`, `paper/experiments/tn3_agent.py`, `studio/query.py` (2 dòng), `paper/experiments/README.md`, `tests/test_tn_common.py` | `agy / neon` | Sửa hai script theo kiểu có sẵn, phải giữ kết quả tn3 cũ tái lập được |
| 2 | `chon-muc-lien-quan` | `studio/extract.py`, `tests/test_extract.py` | `agy / neon` | Theo code có sẵn, đọc `propose` và `query.chuan_hoa` |
| 3 | `ra-soat-mau-thuan` | `studio/extract.py`, `studio/jobs.py`, `studio/app.py`, `studio/auth.py`, `studio/ui/index.html`, `tests/test_extract.py`, `tests/test_api.py`, `tests/test_auth.py` | `agy / carbon` | Nhiều bước: prompt mới, gộp cờ, cờ kế thừa, nối job và UI |
| 4 | `nhan-nli` | `studio/nli.py`, `studio/store.py`, `studio/jobs.py`, `studio/app.py`, `studio/auth.py`, `studio/ui/index.html`, `pyproject.toml`, `uv.lock`, `tests/test_nli.py`, `tests/test_auth.py` | `claude`, review `agy / carbon` | Đổi phụ thuộc/build, ghi khoá mới vào mục đã lưu |
| 5 | `cap-nhat-tai-lieu` | `studio/extract.py`, `studio/store.py`, `studio/jobs.py`, `studio/app.py`, `studio/auth.py`, `studio/ui/index.html`, `tests/test_cap_nhat.py`, `tests/test_auth.py` | `claude`, review `agy / carbon` | Mở lại mục đã duyệt, đổi cách gộp cờ: sai thì khó thấy |
| 6 | `cong-duyet` | `studio/store.py`, `studio/app.py`, `studio/auth.py`, `studio/ui/index.html`, `tests/test_cong_duyet.py`, `tests/test_auth.py` | `agy / neon` | Route + giao diện theo kiểu có sẵn, tự xem trình duyệt |
| 7 | `xuat-rdf` | `studio/rdf.py`, `studio/shapes.ttl`, `studio/app.py`, `studio/auth.py`, `pyproject.toml`, `uv.lock`, `tests/test_rdf.py`, `tests/test_auth.py` | `claude`, review `agy / carbon` | Thêm phụ thuộc, chọn từ vựng chuẩn |
| 8 | `tn10` | `paper/experiments/tn10_cai_loi.py`, `ket-qua/tn10_*.json` | `agy / neon` | Dựng bộ thử theo đặc tả, đọc `verify`/`cham` |
| 9 | `tn11` | `paper/experiments/tn11_mau_thuan.py`, `paper/experiments/du-lieu/tn11/`, `ket-qua/tn11_*.json` | `agy / neon` | Như trên |
| 10 | `tn12` | `paper/experiments/tn12_cap_nhat.py`, `ket-qua/tn12_*.json` | `agy / hydrogen` | Ba phép sửa cố định, gọi một hàm |
| 11 | `tn9` | `paper/experiments/tn9_chinh.py`, `paper/experiments/tn9_cau_hoi.json`, `ket-qua/tn9_*.json` | `agy / carbon` | Thí nghiệm chính, 5 điều kiện × 3 lượt |
| 12 | `aob-spike` | `paper/experiments/tn13_aob/GHI_CHU.md` | `agy / neon` | Thăm dò ≤ 2 giờ, chỉ báo cáo |
| 13 | `doi-ten-bai` | `studio/app.py:1,42`, `studio/ui/index.html:6,288`, `studio/ui/dang-nhap.html:6,116`, `tests/test_api.py:29`, `README.md`, `paper/1-demo-paper.md`, `paper/experiments/tong_hop.py` | `claude` | Viết bài, số phải khớp JSON |
| 14 | `eswc-2027` | `paper/eswc2027/` (LaTeX LNCS), `paper/hinh/` | `claude` | Bản tiếng Anh 5 trang, ảnh tiếng Anh, kịch bản video |
| 15 | — | `paper/ccfa-review-reports/`, `reviews/` | `claude` + `agy / neon` | Chấm lại bằng reviewer ngữ cảnh mới |

Đợt chạy (worktree song song được, gộp lần lượt và rebase task sau; `auth.QUYEN` xung đột chỉ là thêm dòng):
{1, 2, 7} → {3, 4 (sau khi 7 gộp, vì cùng `pyproject.toml`/`uv.lock`), 6} → 5 → 11 bước dựng + business owner duyệt → {8, 9, 10, 12} → 11 bước hỏi/chấm → 13 → 14 → 15.

---

### Task 1: Hạ tầng thí nghiệm

**Files:** Modify `paper/experiments/common.py`, `paper/experiments/tn3_agent.py`, `studio/query.py`, `paper/experiments/README.md`; Test `tests/test_tn_common.py`.

**Interfaces (Produces):**
- `claude_bin() -> str`: `os.environ["CLAUDE_BIN"]` nếu có, không thì `shutil.which("claude")`; không thấy → `RuntimeError("Không thấy claude; đặt CLAUDE_BIN.")`. Gọi lúc dùng, không lúc import.
- `meta(model: str, so_luot: int) -> dict`: `commit` = `git rev-parse --short HEAD` (+ `-dirty` khi `git status --porcelain` không rỗng), `claude_version` = `claude --version` (lỗi → `None`), `chay_luc` ISO-8601.
- `tom_tat(gia_tri: list[float]) -> dict`: `{"tb", "do_lech", "n", "cac_luot"}`; `statistics.stdev`, n = 1 → `0.0`.
- `da_co(ten: str) -> bool` và `ghi_ket_qua(ten: str, du_lieu: dict, *, chay_lai: bool) -> bool` (`ket-qua/<ten>.json`; đã có và không `chay_lai` → không ghi, `False`). Script gọi `da_co` trước khi gọi model.
- `class Ngansach(tran_usd: float)`: `.cong(usd)`, vượt trần → `RuntimeError`; `.runner(model: str | None = None) -> Callable[[str], str]`: gọi `claude -p --output-format json` (cờ như `studio.models.chay_claude_cli`), cộng `total_cost_usd`, trả `result`. Dùng làm `runner=` cho `extract.propose`/`cham`/`ra_soat_mau_thuan`.
- `tn3_agent.py`: chuyển `DOAN`, `_TOK`, `_TB` thành hàm lười `chi_muc(thu_muc_nguon: Path)`; `tra_loi_mcp(hoi, thu_muc: Path, nhan, *, ngansach=None, an_canh_bao=False)` dùng `claude_bin()`; `an_canh_bao=True` đặt `ONTO_AN_CANH_BAO=1` cho tiến trình `onto-mcp`. `studio/query.py::xem_muc` bỏ `canh_bao` khi biến này bằng `"1"`. Kết quả tn3 cũ không đổi.

- [ ] **Step 1: Test thất bại**: `tom_tat([1,2,3]) == {"tb": 2.0, "do_lech": 1.0, "n": 3, "cac_luot": [1,2,3]}`; `tom_tat([5])["do_lech"] == 0.0`; `meta` đủ 5 khoá; `ghi_ket_qua` lần hai không đổi file; `Ngansach(1).cong(0.6)` hai lần → `RuntimeError`; `import tn3_agent` khi `workspaces/luot1` không có → không lỗi; `claude_bin()` theo `monkeypatch.setenv("CLAUDE_BIN", ...)`; `xem_muc` với `ONTO_AN_CANH_BAO=1` không có `canh_bao`.
- [ ] **Step 2:** `uv run pytest tests/test_tn_common.py -v` → FAIL.
- [ ] **Step 3:** Viết code; README thí nghiệm sửa đường dẫn theo bố cục repo, thêm bảng "con số → script → json → commit".
- [ ] **Step 4:** `uv run pytest -q` → PASS.
- [ ] **Step 5:** Commit `chore(tn): claude_bin, meta, tóm tắt n lượt, ngân sách, tn3 không chạy lúc import`.

### Task 2: Chọn mục đã có theo độ liên quan

**Files:** Modify `studio/extract.py:325-334`; Test `tests/test_extract.py`.

**Interfaces (Produces):**
- `MUC_DA_CO_TOI_DA = 200`.
- `chon_muc_da_co(van_ban: str, known: dict[str, tuple[str, str]], da_bo: dict[str, str], toi_da: int = MUC_DA_CO_TOI_DA) -> list[str]`: mã mục (cả mục đã bỏ), dài ≤ `toi_da`. Điểm = số từ (sau `query.chuan_hoa`, tách khoảng trắng, bỏ từ < 2 ký tự) của tên (×3) + định nghĩa có trong tập từ của `van_ban`. Sắp điểm giảm, hoà giữ thứ tự lưu. Tổng ≤ `toi_da` → trả hết theo thứ tự lưu.
- `propose(..., toi_da_da_co: int = MUC_DA_CO_TOI_DA)` dùng `chon_muc_da_co` thay `ds[:200]`; kết quả thêm `"muc_da_co_dua_vao": int`.

- [ ] **Step 1: Test thất bại**: `test_chon_muc_lien_quan_vuot_nguong` (300 mục, mục 250 tên "Hạn mức tín dụng", văn bản chứa cụm đó → có mặt, `len == 200`); `test_chon_muc_it_giu_thu_tu`; `test_propose_prompt_co_muc_lien_quan` (runner giả bắt prompt).
- [ ] **Step 2:** FAIL. **Step 3:** Viết code. **Step 4:** `uv run pytest -q` PASS.
- [ ] **Step 5:** Commit `feat(extract): chọn mục đã có theo độ liên quan thay 200 mục đầu`.

### Task 3: Lượt rà mâu thuẫn sau đề xuất

**Files:** Modify `studio/extract.py`, `studio/jobs.py`, `studio/app.py`, `studio/auth.py`, `studio/ui/index.html`; Test `tests/test_extract.py`, `tests/test_api.py`, `tests/test_auth.py`.

**Interfaces:**
- Consumes: `chon_muc_da_co` (Task 2), `verify_mau_thuan`, `_co_ke_thua`, `store.add_flags`.
- Produces:
  - `RA_SOAT_MOI_LO = 40`.
  - `ra_soat_mau_thuan(domain, *, runner=None, lo=RA_SOAT_MOI_LO, progress=lambda s: None) -> dict`: mục có `status != "da_bo"` chia lô `lo`. Mỗi lô một prompt `PROMPT_RA_SOAT`: các mục trong lô (mã, tên, định nghĩa, câu trích) + danh sách tham chiếu `chon_muc_da_co(văn bản lô, các mục ngoài lô)`; yêu cầu tìm mâu thuẫn **trong lô và với danh sách tham chiếu** (nên bộ ≤ 40 mục vẫn được rà). Model trả dạng `mau_thuan` như `propose`. Qua `verify_mau_thuan` (sửa để bắt `OSError` của `sources.text_of`, bỏ tài liệu đã gỡ), đổi `"by"` thành `"ra-soat"` trước `store.add_flags`; cuối cùng `store.add_flags(_co_ke_thua(doc))`. Trả `{"lo", "co_moi", "co_ke_thua", "bi_loai"}`.
  - `jobs.start(..., ra_soat: bool = False)`: chạy sau `propose`, trước `cham`; `last_job.json` thêm khoá `"ra_soat"` = kết quả trên; `jobs.start_ra_soat(domain, runner=None, by=...)` chạy riêng.
  - `POST /api/{domain}/ra-soat` (quyền `duyet`), 409 khi job đang chạy. UI: nút "Rà mâu thuẫn toàn bộ" cạnh nút đề xuất, khi xong hiện "N cờ mới".

- [ ] **Step 1: Test thất bại**: `test_ra_soat_tao_co` (2 mục mâu thuẫn ở hai lô, runner giả trả cặp có câu trích thật → `co_moi == 1`, cờ `by == "ra-soat"`); `test_ra_soat_bo_nho` (5 mục, mâu thuẫn trong cùng lô → có cờ); `test_ra_soat_khong_trung`; `test_ra_soat_cau_trich_bia`; `test_ra_soat_tai_lieu_da_go` (không lỗi); `test_api_ra_soat_409`; `test_moi_route_co_trong_bang_quyen` pass.
- [ ] **Step 2:** FAIL. **Step 3:** Viết code. **Step 4:** PASS toàn bộ.
- [ ] **Step 5:** Commit `feat(extract): lượt rà mâu thuẫn toàn ontology`.

### Task 4: Nhãn NLI từng mục

**Files:** Create `studio/nli.py`, `tests/test_nli.py`; Modify `studio/store.py`, `studio/jobs.py`, `studio/app.py`, `studio/auth.py`, `studio/ui/index.html`, `pyproject.toml`, `uv.lock`, `tests/test_auth.py`.

**Interfaces (Produces):**
- `MO_HINH`; `san_sang() -> bool`.
- `gia_thuyet(item: dict, theo_ma: dict[str, dict]) -> str`: mục thường `"<tên>: <định nghĩa>"`; quan hệ `"<tên from> <nhãn loại> <tên to>: <định nghĩa>"` với tên lấy từ `theo_ma` (không dùng mã snake_case).
- `phan_loai(cap: list[tuple[str, str]], *, mo_hinh=None) -> list[dict]`: (tiền đề = câu trích, giả thuyết) → `{"nhan", "diem", "mo_hinh"}`; `mo_hinh` tiêm được; mặc định nạp pipeline một lần, CPU, lô 16.
- `gan_nli(domain, ids=None, *, mo_hinh=None) -> dict`: mục chưa có `nli`; `{"da_gan", "mau_thuan", "trung_lap"}`.
- `store.set_nli(domain, ket_qua: dict[str, dict]) -> int`: như `set_cham`, chỉ ghi khi `chu` (tên + định nghĩa lúc chấm) còn khớp mục; trả số đã ghi. `decide(sua)` xoá `nli`.
- `jobs.start_nli(domain, by)`; `POST /api/{domain}/nli` (`duyet`) → 400 `"Chưa cài gói nli (uv sync --extra nli)."` khi `not san_sang()`; `GET /api/{domain}` thêm `nli_san_sang`. UI: huy hiệu NLI cạnh nhãn máy chấm; nút ẩn khi `nli_san_sang` false.

- [ ] **Step 1: Test thất bại**: `test_gan_nli_mo_hinh_gia` (mục `mau_thuan` vẫn `de_xuat`, duyệt được không cần căn cứ); `test_gia_thuyet_quan_he_dung_ten`; `test_set_nli_bo_qua_khi_da_sua`; `test_sua_xoa_nli`; `test_du_lieu_cu_khong_nli`; `test_api_nli_chua_cai`; bảng quyền pass.
- [ ] **Step 2:** FAIL. **Step 3:** Viết code; `uv lock`; kiểm `uv sync --frozen --no-dev` không kéo torch.
- [ ] **Step 4:** `uv run pytest -q` PASS. Chạy tay `uv sync --extra nli` rồi `gan_nli` trên **bản chép** của `paper/experiments/workspaces/demo-sau-buoc-2`, ghi giây/mục vào mô tả commit.
- [ ] **Step 5:** Commit `feat(nli): nhãn kéo theo/trung lập/mâu thuẫn từng mục, extra tùy chọn`.

### Task 5: Cập nhật khi tài liệu đổi

**Files:** Modify `studio/extract.py`, `studio/store.py`, `studio/jobs.py`, `studio/app.py`, `studio/auth.py`, `studio/ui/index.html`; Test `tests/test_cap_nhat.py`, `tests/test_auth.py`.

**Interfaces:**
- Consumes: `sources.ban_ghim`, `sources.text_of`, `sources.locate`, `propose`.
- Produces:
  - Cờ loại mới: `{"item", "loai": "tai_lieu_doi", "note", "source": {"file", "line": None, "quote": <câu trích cũ>, "sha256": <sha bản mới, hoặc None khi đã xoá>}, "by": "cap-nhat"}`.
  - `store.add_flags`: cờ có `loai == "tai_lieu_doi"` gộp trùng theo `(item, loai, source.sha256)` thay vì theo câu trích. `_co_ke_thua` bỏ qua cờ có `loai`. `snapshot_of` vẫn đọc được (`line` có thể `None`). UI hiện note của cờ `tai_lieu_doi` thay câu "Tài liệu khác nói khác mục này.".
  - `store.mo_lai_vi_tai_lieu(domain, ids: list[str], *, ly_do: str) -> int`: mục `da_duyet` → `de_xuat`, thêm `history` `{"action": "mo_lai", "by": "cap-nhat", "note": ly_do}`; mục `de_xuat`/`da_bo` giữ nguyên. Cờ mở khiến duyệt lại phải ghi căn cứ (`can_can_cu` sẵn có).
  - `store.add_items(domain, items, *, thay_the: set[str] = frozenset())`: mục có mã trong `thay_the` và đang `de_xuat` thì thay `name`, `definition`, `source`, `certainty` bằng bản mới (ghi `history` `{"action": "de_xuat_lai"}`).
  - `vung_doi(cu: str, moi: str, *, le: int = 3) -> list[tuple[int, int]]`: khoảng dòng 1-based nửa mở trong `moi` bị thêm/sửa, mở rộng `le` dòng, gộp khoảng chồng; `difflib.SequenceMatcher` trên dòng.
  - `propose(..., khoi: list[tuple[str, bool]] | None = None, thay_the: set[str] = frozenset())`: có `khoi` thì dùng thay `chunks(...)`; `thay_the` chuyển cho `add_items`, và mục trong `thay_the` được nêu trong prompt ở dạng "cần đề xuất lại theo bản mới, giữ mã".
  - `cap_nhat(domain, name, *, runner=None, progress=...) -> dict`:
    1. Bản ghim gần nhất = `sha256` mới nhất trong `source` của các mục có `source.file == name`; không có → `ValueError`.
    2. Tài liệu đã xoá: mọi mục của nó nhận cờ (note `"Tài liệu đã xoá."`) và `mo_lai_vi_tai_lieu`; không gọi model.
    3. Mục mất câu trích trong bản mới: cờ (note `"Câu trích không còn trong tài liệu."`) + `mo_lai_vi_tai_lieu`.
    4. Mục còn câu trích: cập nhật `source.line`, `source.sha256`; không cờ.
    5. `propose(khoi=[văn bản các vùng đổi], thay_the=<mã ở bước 3>)`.
    Trả `{"vung", "dong_doi", "muc_mat_trich", "muc_doi_dong", "added", "thay", "flags"}`.
  - `jobs.start_cap_nhat(domain, name, by)`; `POST /api/{domain}/sources/{name}/cap-nhat` (`duyet`), 409 khi job đang chạy. UI: nút "Cập nhật theo bản mới" cạnh tài liệu `kiem_lai` báo đổi.

- [ ] **Step 1: Test thất bại**: `test_vung_doi_sua_mot_dong` (tệp 20 dòng, sửa dòng 6, `le=2` → `[(4, 9)]`; sửa dòng 6 và 8 → `[(4, 11)]`); `test_cap_nhat_mo_lai_muc_mat_trich` (mục `da_duyet` → `de_xuat`, có cờ mở, `dong_y` không căn cứ → lỗi); `test_cap_nhat_hai_lan_khong_trung`; `test_cap_nhat_doi_dong` (thêm 3 dòng đầu → `line + 3`, không cờ); `test_cap_nhat_chi_gui_vung_doi`; `test_cap_nhat_thay_muc_cung_ma`; `test_cap_nhat_tai_lieu_xoa`; `test_co_tai_lieu_doi_khong_ke_thua`; `test_freeze_co_tai_lieu_doi`; `test_cap_nhat_409`; `test_co_cu_khong_loai`; bảng quyền pass.
- [ ] **Step 2:** FAIL. **Step 3:** Viết code. **Step 4:** PASS toàn bộ.
- [ ] **Step 5:** Commit `feat(extract): cập nhật theo vùng đổi, mục mất câu trích về hàng duyệt`.

### Task 6: Đo công duyệt

**Files:** Modify `studio/store.py`, `studio/app.py`, `studio/auth.py`, `studio/ui/index.html`; Test `tests/test_cong_duyet.py`, `tests/test_auth.py`.

**Interfaces (Produces):**
- Thời gian đi **kèm quyết định**, không request riêng (tránh lệch thứ tự và dòng mồ côi): body `Decision` thêm `giay: float | None`. `decide(..., giay: float | None = None)`: chỉ khi quyết định thành công mới ghi `entry["giay"]`; `giay` không hữu hạn hoặc ≤ 0 → bỏ qua (không lỗi); `> XEM_TOI_DA_GIAY = 3600` → kẹp, ghi `entry["kep"] = True`. Duyệt hàng loạt không ghi `giay`.
- `store.thong_ke_duyet(domain) -> dict`: từ `history` có `giay`: `{"so_the", "giay_tb", "giay_trung_vi", "ti_le": {"dong_y", "sua", "bo"}, "theo_nguoi": {by: {...}}}`.
- `GET /api/{domain}/thong-ke-duyet` (`xem`).
- `GET /api/{domain}` thêm `bang_chung` cho từng mục (±2 dòng quanh câu trích từ `ban_ghim`) **chỉ khi người gọi có quyền `duyet`**.
- UI: thẻ hiện đoạn bằng chứng (câu trích tô đậm) trên cùng, trước định nghĩa. Mốc bắt đầu của một thẻ = lúc thẻ ≥ 50% trong khung nhìn (`IntersectionObserver`) hoặc lúc quyết định thẻ trước, lấy mốc muộn hơn; gửi `giay` trong body của `decide`.

- [ ] **Step 1: Test thất bại**: `test_giay_ghi_khi_thanh_cong`; `test_giay_khong_ghi_khi_thieu_can_cu`; `test_giay_xau_bo_qua` (âm, `nan`, `inf`); `test_giay_kep`; `test_thong_ke` (10/20/30 giây, 2 đồng ý 1 sửa → `giay_tb == 20`, `ti_le["dong_y"] == 2/3`); `test_bang_chung_chi_cho_duyet`; bảng quyền pass.
- [ ] **Step 2:** FAIL. **Step 3:** Viết code; mở `uv run uvicorn studio.app:app`, kiểm thẻ và body `decide` trong tab Network.
- [ ] **Step 4:** `uv run pytest -q` PASS.
- [ ] **Step 5:** Commit `feat(duyet): thẻ hiện bằng chứng trước, ghi thời gian kèm quyết định, thống kê công duyệt`.

### Task 7: Xuất RDF có truy nguồn và kiểm SHACL

**Files:** Create `studio/rdf.py`, `studio/shapes.ttl`, `tests/test_rdf.py`; Modify `studio/app.py`, `studio/auth.py`, `pyproject.toml`, `uv.lock`, `tests/test_auth.py`.

**Interfaces (Produces):**
- `version_ttl(domain: str, n: int, *, co_so: str = "urn:onto:") -> str`:
  - Mục không phải quan hệ: `skos:Concept`, IRI `<co_so><domain>/<quote(id, safe="")>`; `skos:prefLabel`, `skos:definition` (tag `vi`, chuẩn hoá NFC), `os:kind`, `os:certainty`; `skos:inScheme` `<co_so><domain>/v<n>`.
  - Quan hệ: node `os:Relation` có `os:from`, `os:to` (trỏ tới Concept hoặc Relation), `os:kind`.
  - Truy nguồn mỗi Concept/Relation: `prov:wasDerivedFrom` → `os:Excerpt` (`os:file`, `os:line` `xsd:integer` khi có, `os:quote`, `os:sha256` khi có).
  - Scheme: `prov:wasAttributedTo` người chốt (`versions/index.json` `by`), `prov:generatedAtTime` lúc chốt. Không ghi người duyệt từng mục (bản chốt không lưu).
  - Prefix `os:` = `<co_so>vocab#`.
- `studio/shapes.ttl`: Concept có đúng 1 `skos:prefLabel`, ≥ 1 `prov:wasDerivedFrom` tới `os:Excerpt`; Excerpt có đúng 1 `os:file`, `os:quote` độ dài ≥ 1, `os:sha256` tối đa 1 và khớp `^[0-9a-f]{64}$` khi có; Relation có đúng 1 `os:from` và 1 `os:to`, mỗi cái là `skos:Concept` hoặc `os:Relation` (`sh:or`).
- `kiem_shacl(ttl: str) -> tuple[bool, str]` (import `pyshacl` trong hàm).
- `GET /api/{domain}/versions/{n}.ttl` (`xem`) → `text/turtle`; `_dien` thêm `"n": "1"`.

- [ ] **Step 1: Test thất bại**: `test_ttl_parse_lai`, `test_ttl_qua_shacl` (bộ mẫu chốt v1); `test_ttl_ky_tu_kho`; `test_ttl_quan_he_toi_quan_he`; `test_shacl_bat_loi` (xoá `os:file` → không qua); `test_ttl_du_lieu_cu` (không `sha256`, quote `"q"` → qua); `test_api_ttl`; bảng quyền pass.
- [ ] **Step 2:** FAIL. **Step 3:** Viết code; `uv lock`.
- [ ] **Step 4:** `uv run pytest -q` PASS.
- [ ] **Step 5:** Commit `feat(rdf): xuất bản chốt ra Turtle (SKOS + PROV-O), kiểm SHACL`.

### Task 8: tn10 — cài lỗi độc lập với so khớp chuỗi

**Files:** Create `paper/experiments/tn10_cai_loi.py`; output `ket-qua/tn10_bo_thu.json`, `tn10_ket_qua.json`.

**Interfaces:** Consumes `common.*` (Task 1), `extract.verify`, `extract.cham`, `nli.gan_nli` (Task 4); workspace đã duyệt `paper/experiments/workspaces/tn9-luot1-a` (Task 11 bước 2).

Thiết kế:
- 60 mục gốc lấy ngẫu nhiên (seed 20261202) từ mục đã duyệt (đồng ý, không sửa) của `tn9-luot1-a`.
- Bốn lớp, mỗi lớp 60 mục, mã riêng `<id>__D|S|B|L`, dựng bằng biến đổi có luật (một lời gọi Claude riêng, không gọi bộ kiểm), lưu trước bước kiểm:
  - `D` đúng: mục gốc.
  - `S` sai nghĩa, trích thật: giữ câu trích, đổi định nghĩa (đảo phủ định, đổi số, đổi chủ thể).
  - `B` trích bịa: câu trích mới cùng chủ đề, không có trong nguồn.
  - `L` diễn đạt lại: câu trích viết lại đúng nghĩa.
- Bộ kiểm trên cả 240 mục, không lọc: (1) `verify` gọi riêng từng lớp; (2) `gan_nli`; (3) `extract.cham` của ứng dụng, mỗi lượt trên một bản chép workspace mới (không dùng lại `doc["cham"]`), 3 lượt.
- Báo cáo: lớp × bộ kiểm; tỉ lệ bắt (`S`, `B`), báo nhầm (`D`, `L`); (3) tb ± độ lệch. JSON ghi rõ `B` bị (1) loại theo thiết kế và `S` qua (1) theo thiết kế.

- [ ] **Step 1:** Script có `--dung-bo-thu`, `--kiem`; test khô với runner giả trên 4 mục.
- [ ] **Step 2:** Dựng bộ thử; Claude đọc 20 mục ngẫu nhiên kiểm lớp gán đúng.
- [ ] **Step 3:** Chạy thật (`--tran-usd 8`).
- [ ] **Step 4:** Commit `exp(tn10): cài lỗi độc lập, so khớp chuỗi vs NLI vs máy chấm`.

### Task 9: tn11 — mâu thuẫn cài sẵn, recall/precision

**Files:** Create `paper/experiments/tn11_mau_thuan.py`, `paper/experiments/du-lieu/tn11/` (tài liệu biến thể + `dap_an.json`); output `ket-qua/tn11_*.json`.

**Interfaces:** Consumes `extract.propose(toi_da_da_co=...)`, `chon_muc_da_co` (Task 2), `ra_soat_mau_thuan` (Task 3), `store.duyet_tat_ca`.

Thiết kế:
- Nền: bản chép của `paper/experiments/workspaces/demo-sau-buoc-2` (146 mục), duyệt hết. Ngưỡng thu nhỏ `toi_da_da_co = 60` để 86 mục nằm ngoài ngưỡng (tương đương ngưỡng 200 trên bộ lớn; bài ghi rõ phép thu nhỏ này).
- Tài liệu biến thể: 15 câu mâu thuẫn với mục đã có (8 câu nhắm mục ở vị trí > 60 theo thứ tự lưu) và 5 câu gần giống nhưng không mâu thuẫn. `dap_an.json`: (mã mục, câu biến thể).
- Ba điều kiện × 3 lượt: (a) 60 mục đầu (hành vi cũ, script tự dựng danh sách), (b) chọn theo liên quan, (c) (b) + `ra_soat_mau_thuan`.
- Đo: recall = cặp có cờ khớp mã / 15; precision = cờ khớp đáp án / cờ mới; báo nhầm trên 5 câu nhiễu. tb ± độ lệch.

- [ ] **Step 1:** Viết dữ liệu và script; test khô.
- [ ] **Step 2:** Claude đọc lại 20 câu cài sẵn, xác nhận đáp án.
- [ ] **Step 3:** Chạy thật (`--tran-usd 15`).
- [ ] **Step 4:** Commit `exp(tn11): mâu thuẫn cài sẵn, 60 mục đầu vs chọn liên quan vs rà`.

### Task 10: tn12 — cập nhật khi tài liệu đổi

**Files:** Create `paper/experiments/tn12_cap_nhat.py`; output `ket-qua/tn12_cap_nhat.json`.

**Interfaces:** Consumes `extract.cap_nhat` (Task 5), `extract.propose`.

Thiết kế: mỗi lượt trên bản chép mới của `demo-sau-buoc-2` (duyệt hết trước). Ba phép sửa cố định ghi trong script: đổi một con số trong một câu đã trích; chèn đoạn mới 5 dòng; xoá đoạn 4 dòng có 2 mục trích. Đáp án "mục phải duyệt lại" tính trước từ câu trích. Đo `muc_mat_trich` so với đáp án (đúng/thiếu/thừa), số mục mới/thay, ký tự gửi model và chi phí so với chạy `propose` lại cả tài liệu. 3 lượt.

- [ ] **Step 1:** Viết script; test khô.
- [ ] **Step 2:** Chạy thật (`--tran-usd 5`).
- [ ] **Step 3:** Commit `exp(tn12): cập nhật theo vùng đổi, số mục phải duyệt lại`.

### Task 11: tn9 — thí nghiệm chính có đáp án chuẩn

**Files:** Create `paper/experiments/tn9_chinh.py`, `paper/experiments/tn9_cau_hoi.json`; output `ket-qua/tn9_*.json`, `paper/experiments/workspaces/tn9-luot<k>-<dk>/`.

**Interfaces:** Consumes `tn3_agent.chi_muc`, `tra_loi_rag`, `tra_loi_mcp(..., an_canh_bao=)` (Task 1), `common.*`, `extract.propose`, `store.duyet_tat_ca`, `store.freeze`, `store.thong_ke_duyet` (Task 6).

Thiết kế:
- Câu hỏi: 32 câu tn3 + 10 câu không có trong tài liệu. Đáp án do Claude soạn từ tài liệu, business owner duyệt (`soan_boi`, `duyet_boi`).
- 3 lượt đề xuất độc lập trên bộ tài liệu mẫu (`tai-lieu-mau/`), mỗi lượt một thư mục. Năm điều kiện mỗi lượt:
  - `a` người duyệt: business owner duyệt lượt 1 trên giao diện (đo công duyệt, Task 6) → `tn9-luot1-a` (cũng là nguồn của tn10). Lượt 2–3 dùng lại quyết định theo mã mục; mục mới chưa có quyết định → business owner duyệt nốt, ghi số lượng.
  - `b` RAG trên tài liệu gốc (BM25 như tn3).
  - `c` tự duyệt (`duyet_tat_ca`), chốt.
  - `c-trich`: nhận mọi mục model trả (bỏ `verify`, script tự gọi `parse` + `store.add_items`), tự duyệt.
  - `c-co`: như `c`, agent hỏi qua `onto-mcp` với `an_canh_bao=True`.
- Chấm: model chấm khác model trả lời (`ONTO_CHAM_MODEL`), giữ nhãn của `tn3_agent.CHAM` (`dung`, `mot_phan`, `sai`, `tu_choi`), thêm trường `trich_dung` (câu trả lời có dẫn mã mục/tài liệu chứa đáp án hay không) vào prompt chấm. Business owner chấm tay 20% câu trả lời ngẫu nhiên (seed cố định); báo Cohen κ.
- Báo cáo mỗi điều kiện: tb ± độ lệch tỉ lệ đúng (32 câu), tỉ lệ bịa ở 10 câu không đáp án, tỉ lệ `tu_choi` sai, tỉ lệ `trich_dung`; giây/mục và tỉ lệ đồng ý/sửa/bỏ của `a`.

- [ ] **Step 1:** Script có `--dung`, `--hoi`, `--cham`, `--tong-hop`; test khô với runner giả trên 3 câu.
- [ ] **Step 2:** `--dung`; business owner duyệt `a` lượt 1 (rồi phần mới của lượt 2–3) và duyệt đáp án 42 câu.
- [ ] **Step 3:** `--hoi`, `--cham` (`--tran-usd 70`); business owner chấm mẫu 20%.
- [ ] **Step 4:** Commit `exp(tn9): RAG vs tự duyệt vs người duyệt, ablation, 3 lượt`.

### Task 12: AutoOntologyBench — thăm dò go/no-go (≤ 2 giờ)

**Files:** Create `paper/experiments/tn13_aob/GHI_CHU.md`.

- [ ] **Step 1:** Đọc làn L03 (DMN) và L12 (PM4Py): đầu vào, đầu ra, thước đo, cách chạy, ước hạn mức.
- [ ] **Step 2:** Kết luận go/no-go; "go" thì đề xuất task cho đợt sau, không chạy trong plan này.
- [ ] **Step 3:** Commit `docs(tn13): thăm dò AutoOntologyBench`.

### Task 13: Đổi tên, cập nhật bài tiếng Việt, script tổng hợp số

**Files:** Modify `studio/app.py:1,42`, `studio/ui/index.html:6,288`, `studio/ui/dang-nhap.html:6,116`, `tests/test_api.py:29`, `README.md`, `paper/1-demo-paper.md`; Create `paper/experiments/tong_hop.py`.

- [ ] **Step 1:** `tong_hop.py`: đọc `ket-qua/*.json`, in mọi con số bài dùng kèm tệp và khoá nguồn; không gọi model.
- [ ] **Step 2:** Đổi "Ontology Studio" → "VerbaOnto" ở các dòng trên (gói `studio`, `onto-mcp` giữ nguyên); `uv run pytest -q` PASS.
- [ ] **Step 3:** Chạy lại `tn8_kich_ban.py` trên commit cuối (D022), cập nhật số kịch bản.
- [ ] **Step 4:** Bài: mục 2 thêm NLI, công duyệt, cập nhật, rà mâu thuẫn, RDF/SHACL; mục thí nghiệm viết lại theo tn9–tn12 (tb ± độ lệch, n); bảng nguồn số liệu; Bảng 1 thêm Collate Ontology Studio và AgentFlow+, kèm tài liệu tham khảo của cả hai.
- [ ] **Step 5:** Sửa chữ vòng 4: tn1 nói rõ 40/40 đúng do cách dựng; câu "không bao giờ nhận cờ"; cách chấm 32 câu; "9.000 ký tự" → 8.609; Hình 2, Hình 6; dòng 7 không ngụ ý mọi số chạy trên một commit; D019/D021 (tiêu đề, tóm tắt theo vòng quản trị và "mỗi mục cần một quyết định ghi lại"); D023; D024; D025 (9 mô tả: [1], [3], [5], [8], [14], [15], [16], [18], [21] và thông tin xuất bản [2], [6], [8]); D028.
- [ ] **Step 6:** Mọi số trong bài đối chiếu với `tong_hop.py`; commit `paper: VerbaOnto, kết quả tn9–tn12, sửa chữ vòng 4`.

### Task 14: Bản ESWC 2027 Posters & Demos (tiếng Anh, 5 trang LNCS)

**Files:** Create `paper/eswc2027/main.tex`, `paper/eswc2027/refs.bib`, `paper/eswc2027/KICH_BAN_VIDEO.md`; ảnh tiếng Anh trong `paper/hinh/`.

Ràng buộc nơi nộp (trang call, đọc 2026-12-02): ≤ 5 trang **kể cả tài liệu tham khảo và tuyên bố dùng AI tạo sinh**, Springer LNCS, PDF; demo phải có link demo online hoặc video; quá trang hoặc sai khổ bị loại không chấm.

- [ ] **Step 1:** Dàn ý 5 trang: vấn đề, vòng khép kín (Hình 1), kịch bản demo, đánh giá (một bảng tn9 + một dòng mỗi tn10–tn12), liên quan (Bảng 1 rút gọn), tuyên bố AI.
- [ ] **Step 2:** Ảnh giao diện nhãn tiếng Anh (D018) chụp từ workspace đã lưu; Hình 1 dựng thành ảnh.
- [ ] **Step 3:** Viết `main.tex`; trích dẫn chỉ lấy từ tài liệu tham khảo đã kiểm của bài tiếng Việt; biên dịch, kiểm ≤ 5 trang.
- [ ] **Step 4:** `KICH_BAN_VIDEO.md` 3–5 phút, phụ đề tiếng Anh (D027); PO quay.
- [ ] **Step 5:** Commit `paper(eswc2027): bản tiếng Anh 5 trang LNCS, kịch bản video`.

### Task 15: Chấm lại

- [ ] **Step 1:** Reviewer ngữ cảnh mới, không đọc báo cáo cũ: agent CCFA (`ccf-paper-reviewer`, rubric generic-7) trên bản tiếng Việt và bản ESWC; hai agent `review-paper-code` (A, B); `agy -p` với `gemini-4-neon-medium`.
- [ ] **Step 2:** Lưu báo cáo vòng 5 (giữ vòng 4); bảng so điểm vòng 4 → 5 theo 7 tiêu chí.
- [ ] **Step 3:** Báo PO điểm mới và việc còn lại.

---

## Hạn mức ước lượng (quy đổi USD theo CLI; gói Team không trả thêm)

| Thí nghiệm | Ước lượng | Căn cứ |
|---|---|---|
| tn9 | 50–70 | tn3: 10,78 cho 2 điều kiện × 1 lượt; ở đây 5 × 3, dựng ontology 3 lần |
| tn10 | 4–8 | máy chấm 240 mục × 3 lượt |
| tn11 | 8–15 | 3 điều kiện × 3 lượt |
| tn12 | 2–5 | chỉ vùng đổi |
| tn8 chạy lại | ~0,4 | lần trước 0,38 |
| Tổng | 64–98 | NLI chạy local |

## Câu hỏi đã trả lời (PO, 2026-12-02)

Tên VerbaOnto; người duyệt business owner; gói Claude Team; gộp sửa chữ vòng 4; ESWC 2027 Posters & Demos.
