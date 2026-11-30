# Kiến trúc Ontology Studio

Tài liệu cho người sửa mã: các module trong `studio/`, đường đi của dữ liệu, các bất biến mà test giữ, và ranh giới an
toàn. Cách dùng, biến môi trường, quyền database và các bước triển khai nằm ở [`README.md`](../README.md); tài liệu này
không nhắc lại mà chỉ trỏ tới.

Mã được mô tả: thư mục `studio/` và `tests/`, đối chiếu ở commit `fb04344`. Số dòng trong các trích dẫn `tệp:dòng` là
của commit đó và sẽ lệch khi mã đổi.

## Tóm tắt

Ontology Studio là một ứng dụng FastAPI một tiến trình, lưu mọi thứ bằng tệp JSON và YAML, không dùng database. Một
lượt đề xuất đi qua bốn bước: tài liệu được đổi thành văn bản thuần, chia khối, gửi cho model, rồi từng mục model trả về
phải qua bước kiểm câu trích trước khi vào hàng chờ duyệt. Người duyệt đổi trạng thái từng mục; chỉ mục đã duyệt ra
`approved.yaml`, và chỉ bản đã chốt (`versions/vN.json`) tới được agent qua máy chủ MCP `onto-mcp`.

Ba điều ràng buộc gần như mọi thay đổi:

1. Máy chỉ đề xuất, người quyết định. Đề xuất mới không bao giờ ghi đè mục đã có mã (`studio/store.py:68`).
2. Mọi mục phải có câu trích tìm thấy nguyên văn trong tài liệu, nếu không bị loại (`studio/extract.py:176`).
3. Không dòng dữ liệu nào của khách đi qua phần đọc cấu trúc database; chỉ metadata (`studio/cau_truc.py:1`,
   `studio/db_mcp.py:1`).

Khoá ghi dữ liệu là `threading.RLock` trong tiến trình (`studio/store.py:25`), nên ứng dụng chỉ chạy đúng với một worker
uvicorn (`Dockerfile:28`).

## Phần Claude làm và phần Ontology Studio làm

Claude chỉ là một bộ phận của Ontology Studio: nó đọc một khối tài liệu và trả về danh sách mục đề xuất dạng JSON, không
làm gì khác. Mọi thứ còn lại, từ kiểm câu trích, duyệt, lưu, chốt phiên bản tới phục vụ agent, do mã trong `studio/` làm.
Claude cũng thay được: cùng chỗ gọi đó nhận Claude API hoặc DeepSeek (`studio/models.py:210`), nên phần lõi của sản phẩm
không phụ thuộc riêng vào Claude.

Claude được gọi không có công cụ, không có MCP, không lưu phiên (`claude -p --tools "" --strict-mcp-config
--no-session-persistence`, `studio/models.py:118`). Mỗi lần gọi Claude chỉ thấy một khối tài liệu và danh sách mã mục đã
có; nó không đọc được tệp, không ghi được vào ontology và không nhớ lần gọi trước.

| Việc | Ai làm | Ở đâu |
|---|---|---|
| Đọc tài liệu, đề xuất thực thể, thuộc tính, quan hệ, trạng thái, luật, quy định kèm câu trích | Claude (hoặc model thay thế) | Prompt `extract.PROMPT` (`extract.py:18`) |
| Đổi PDF, DOCX thành văn bản; tìm câu trích nằm ở dòng nào | Ontology Studio | `sources.to_text` (`sources.py:27`), `sources.locate` (`sources.py:106`) |
| Chia tài liệu dài thành khối khoảng 60.000 ký tự, báo cho model các mục đã có để không đề xuất lại | Ontology Studio | `extract.chunks`, `extract.propose` |
| Loại mục có câu trích không tìm thấy trong tài liệu, loại quan hệ trỏ tới mục không có | Ontology Studio | `extract.verify` (`extract.py:176`) |
| Giữ quyết định của người: đề xuất mới không ghi đè mục đã duyệt, đã sửa hay đã bỏ | Ontology Studio | `store.add_items` (`store.py:68`) |
| Duyệt từng mục, bắt ghi căn cứ cho mục các nguồn nói khác nhau, lưu lịch sử ai làm gì | Người duyệt, qua Ontology Studio | `store.decide` (`store.py:87`) |
| Chốt phiên bản, so hai bản, xuất YAML | Ontology Studio | `store.freeze`, `store.diff` |
| Trả cho agent chỉ bản đã chốt, trả "chưa có" thay vì đoán, ghi lại câu agent hỏi mà chưa có | Ontology Studio | `query.py`, `mcp_server.py`, `mcp_log.py` |
| Đọc cấu trúc database mà không đọc dòng dữ liệu nào | Ontology Studio | `cau_truc.py`, `db_mcp.py` |
| Đăng nhập, vai trò `xem`, `duyet`, `quan_tri` | Ontology Studio | `auth.py`, `tai_khoan.py` |

Hệ quả cho người sửa mã: lỗi về nội dung đề xuất (mục thiếu, định nghĩa sai) sửa ở prompt hoặc chọn model khác; lỗi về
mục bịa lọt qua, mất quyết định của người hay agent thấy mục chưa chốt là lỗi của mã Ontology Studio và phải có test.

## So sánh với làm trực tiếp bằng Claude Code

Cách làm thay thế là đưa tài liệu cho Claude Code và yêu cầu nó viết tệp ontology (YAML hay JSON) trong một repo. Claude
Code nhanh hơn để bắt đầu và linh hoạt hơn khi sửa cấu trúc. Ontology Studio chậm hơn để dựng nhưng bắt buộc được những
việc mà với Claude Code chỉ là lời dặn: kiểm câu trích, giữ quyết định của người, tách bản đã chốt khỏi bản đang sửa, và
cho người nghiệp vụ không dùng terminal duyệt được.

Cột "Căn cứ" cho biết ý đó đọc từ mã trong repo này, hay là đánh giá. Đánh giá về Claude Code dựa trên cách dùng thông
thường (có công cụ đọc, ghi tệp, chạy lệnh), chưa đo trên bộ ontology nào.

### Ưu điểm của Ontology Studio

| Điểm | Căn cứ |
|---|---|
| Mục có câu trích không tìm thấy trong tài liệu luôn bị loại, do mã kiểm chứ không do model tự giác. Với Claude Code, việc này chỉ xảy ra nếu người dặn và model làm đúng lời dặn | Mã: `extract.verify` (`extract.py:176`) |
| Chạy lại đề xuất không bao giờ ghi đè mục người đã duyệt, sửa hay bỏ. Claude Code chạy lại có thể viết lại cả tệp | Mã: `store.add_items` (`store.py:68`) |
| Mỗi quyết định có người làm, thời điểm, giá trị trước khi sửa; mục "các nguồn nói khác nhau" phải có căn cứ mới duyệt được | Mã: `store.decide` (`store.py:87`) |
| Agent chỉ thấy bản đã chốt; mục đang duyệt dở không lọt ra. Với Claude Code, cần tự đặt quy ước nhánh hay thư mục | Mã: `query.ban_chot` (`query.py:55`) |
| Người nghiệp vụ duyệt trên trình duyệt, có vai trò `xem`, `duyet`, `quan_tri`; không cần cài Claude Code hay biết git | Mã: `auth.QUYEN` (`auth.py:46`) |
| Đọc database chỉ qua hai câu SQL cố định trên bảng hệ thống; model không bao giờ được chạy SQL. Claude Code có công cụ MCP database thì có thể đọc cả dòng dữ liệu khách | Mã: `db_mcp.SQL` (`db_mcp.py:68`); phần Claude Code là đánh giá |
| Thấy được câu agent hỏi mà ontology chưa có, để bổ sung | Mã: `mcp_log.cau_truot` (`mcp_log.py:47`) |
| Chế độ server dùng một khoá API chung trên máy chủ; người duyệt không cần gói Claude riêng | Mã: `auth.kiem_tra_khoi_dong` (`auth.py:130`) |

### Nhược điểm của Ontology Studio

| Điểm | Căn cứ |
|---|---|
| Người chỉ sửa được tên và định nghĩa; không sửa được loại, hai đầu quan hệ, độ chắc chắn. Claude Code sửa được mọi trường | Mã: `store.EDITABLE` (`store.py:24`) |
| Không thêm mục bằng tay, không gộp mục trùng; mọi mục phải từ model đề xuất | Mã: không có route nào trong `auth.QUYEN` làm việc này |
| Mỗi lần gọi model chỉ thấy một khối khoảng 60.000 ký tự, tối đa 60 mục, và tối đa 200 mã mục đã có; model không tự mở tài liệu khác để đối chiếu. Claude Code đọc được nhiều tệp, tìm kiếm và đối chiếu chéo trong một phiên | Mã: `extract.propose` (`extract.py:228`), `models.py:118`; phần Claude Code là đánh giá |
| Chất lượng đề xuất phụ thuộc một prompt cố định trong mã; đổi cách đề xuất phải sửa mã. Với Claude Code, đổi yêu cầu bằng lời ngay trong phiên | Mã: `extract.PROMPT` (`extract.py:18`) |
| Phải chạy và bảo trì một ứng dụng: máy chủ, sao lưu `/data`, tài khoản; chỉ chạy một worker | Mã: `Dockerfile:28`, README phần triển khai |
| Định dạng đầu ra cố định (sáu loại mục, YAML của `store.export_yaml`). Claude Code viết được theo mọi định dạng khách cần, ví dụ OWL | Mã: `store.KINDS` (`store.py:20`) |

### Khi nào chọn cách nào

Đây là đánh giá, không phải kết quả đo. Claude Code hợp khi một người kỹ thuật làm một mình, tài liệu ít, cần thử nhanh
cấu trúc ontology hay cần định dạng đầu ra đặc biệt. Ontology Studio hợp khi người duyệt là người nghiệp vụ, khi ontology
phải có nguồn kiểm được cho từng mục, khi agent dùng ontology trong sản phẩm thật nên phải tách bản đã chốt, hoặc khi
đọc database của khách mà không được chạm vào dữ liệu.

Hai cách dùng chung được: Claude Code dùng để thử cấu trúc và viết lại prompt, còn Ontology Studio dùng để đề xuất, duyệt
và chốt bản giao cho agent.

## Sơ đồ thành phần

```text
 Trình duyệt (studio/ui/index.html)
        │ HTTP JSON
        ▼
 app.py  (FastAPI, middleware _KiemQuyen ──► auth.py, tai_khoan.py)
        │
        ├──► sources.py ─────────────────────────────┐
        ├──► cau_truc.py ──► sources.py              │
        ├──► db_mcp.py ──stdio, 2 câu SELECT──► máy chủ MCP database (vd. DBHub)
        ├──► graph.py ──► store.py, query.py         │
        ├──► store.py ───────────────────────────────┤
        └──► jobs.py ──► extract.py                  │
                            ├──► models.py ──prompt──► claude CLI / Claude API / DeepSeek
                            ├──► sources.py          │
                            └──► store.py            │
                                                     ▼
                                          workspaces/<bộ>/  (tệp JSON, YAML)
                                                     ▲
 Agent (Claude Code...) ──stdio──► mcp_server.py     │
                                     ├──► query.py ──┤ chỉ đọc versions/
                                     └──► mcp_log.py ┘ ghi mcp_log.jsonl
```

## Bản đồ module

| Module | Việc | Ghi chú cho người sửa |
|---|---|---|
| `config.py` | Thư mục dữ liệu (`ONTO_DATA`), kiểm tên bộ, `atomic_write` | Tên bộ: `^[a-z0-9][a-z0-9-]{0,40}$` (`config.py:9`). Mọi tệp trạng thái ghi qua tệp tạm rồi `os.replace` |
| `app.py` | Route HTTP, middleware phân quyền, phiên tạm của cấu trúc dữ liệu | Route `/api/dang-nhap`, `/api/tai-khoan`, `/api/cau-truc/...` khai trước `/api/{domain}` để không bị hiểu là tên bộ (`app.py:141`) |
| `auth.py` | Chế độ local/server, bảng quyền `QUYEN`, cookie phiên, CSRF, chặn đăng nhập sai | Bảng quyền duy nhất của app (`auth.py:46`) |
| `tai_khoan.py` | Tài khoản chế độ server trong `nguoi-dung.json`, CLI `onto-user` | Băm argon2id; khoá `fcntl.flock` vì CLI và server cùng ghi (`tai_khoan.py:3`) |
| `sources.py` | Lưu tài liệu gốc và bản chữ, tìm dòng của câu trích | Nhận `.md`, `.txt`, `.pdf`, `.docx`, tối đa 20 MB (`sources.py:12`) |
| `extract.py` | Prompt, chia khối, gọi model, kiểm câu trích, thêm mục | Lõi chống bịa |
| `models.py` | Ba cách gọi model chung chữ ký `Runner = Callable[[str], str]` | Thông điệp lỗi tự viết, không nối `str(exc)` của SDK (`models.py:9`) |
| `jobs.py` | Chạy đề xuất ở luồng nền, mỗi bộ một việc | Trạng thái đang chạy chỉ nằm trong bộ nhớ |
| `store.py` | `ontology.json`, quyết định duyệt, `approved.yaml`, chốt và so phiên bản | Mọi ghi giữ `_LOCK` |
| `cau_truc.py` | Đọc cấu trúc từ `.sql`, `.csv`, `.json`; viết văn bản cấu trúc; lưu thành tài liệu | Bộ tách SQL tự viết, không chạy SQL |
| `db_mcp.py` | Đọc cấu trúc database đang chạy qua máy chủ MCP stdio | Hai câu SQL hằng cho mỗi loại database (`db_mcp.py:68`) |
| `graph.py` | Dữ liệu sơ đồ (nút thực thể, cạnh quan hệ) | Chỉ đọc |
| `query.py` | Tra bản đã chốt cho agent | Không bao giờ đọc `ontology.json` để trả mục |
| `mcp_log.py` | Sổ câu agent hỏi, tổng hợp câu tìm trượt | |
| `mcp_server.py` | Máy chủ MCP `onto-mcp` (stdio), bốn công cụ | Lớp mỏng trên `query` và `mcp_log` |
| `ui/index.html`, `ui/dang-nhap.html` | Giao diện một trang, JavaScript thuần | Thư viện và font đóng gói trong `ui/vendor/`, nguồn và SHA-256 ở `ui/vendor/NGUON.md` |

## Dữ liệu trên đĩa

Mỗi bộ ontology là một thư mục `<ONTO_DATA>/<bộ>/`; README liệt kê các tệp chính. Phần dưới đây ghi những gì README
không nói: cấu trúc bên trong và ai ghi tệp nào.

| Tệp | Ai ghi | Ai đọc |
|---|---|---|
| `ontology.json` | `store._save` | app, `graph`, `extract` (lấy mã đã có) |
| `approved.yaml` | `store._save`, ghi lại sau mỗi lần lưu `ontology.json` (`store.py:63`) | người, agent đọc tệp trực tiếp |
| `sources/<tên>`, `sources/<tên>.txt` | `sources.add`, `cau_truc.luu` | `extract`, `sources.listing` |
| `sources/<tên>.cau-truc.meta.json` | `cau_truc.luu` | `sources.muc`; có tệp này thì tài liệu được coi là văn bản cấu trúc |
| `versions/vN.json`, `vN.yaml`, `index.json` | `store.freeze` | `store.diff`, `graph`, `query` |
| `last_job.json` | `jobs.start` khi việc đề xuất kết thúc | `jobs.status` |
| `mcp_log.jsonl` | `mcp_log.ghi` (tiến trình `onto-mcp`) | `mcp_log.cau_truot` (app) |

Ở thư mục gốc `ONTO_DATA` còn có `nguoi-dung.json` và `.nguoi-dung.lock` (chế độ server), và tệp khai kết nối database
`nguon-du-lieu.json` (đổi đường dẫn bằng `ONTO_DB_SOURCES`).

### Một mục trong `ontology.json`

```json
{
  "id": "ho_so",
  "kind": "thuc_the",
  "name": "Hồ sơ",
  "definition": "...",
  "certainty": "chac",
  "note": "",
  "source": {"file": "quy-trinh.md", "line": 42, "quote": "..."},
  "proposed_by": "anthropic:claude-opus-5-5",
  "status": "de_xuat",
  "history": [{"action": "de_xuat", "by": "anthropic:claude-opus-5-5", "at": "2026-11-30T08:00:00+00:00"}]
}
```

Mục `quan_he` có thêm `from` và `to` là mã của hai mục khác. Sau khi người ghi căn cứ, mục có thêm `review_note`. Các
giá trị hợp lệ là hằng trong `store.py:20`:

| Trường | Giá trị |
|---|---|
| `kind` | `thuc_the`, `thuoc_tinh`, `quan_he`, `trang_thai`, `luat`, `quy_dinh` |
| `certainty` | `chac`, `can_doi_chieu`, `mau_thuan`; giá trị lạ từ model thành `can_doi_chieu` (`extract.py:208`) |
| `status` | `de_xuat`, `da_duyet`, `da_bo` |
| `history[].action` | `de_xuat`, `dong_y`, `sua`, `bo`, `mo_lai` |

Thuộc tính không có trường trỏ tới thực thể chủ. Prompt yêu cầu model ghi chủ vào `note` dạng "Thuộc <tên>."
(`extract.py:33`), và `graph._tim_chu` đoán chủ từ câu đó theo ba bước: khớp tên, khớp mã, khớp tiền tố từng chữ; bước
nào khớp từ hai nút trở lên thì bỏ (`graph.py:16`). Thuộc tính không tìm được chủ hiện ở danh sách `thuoc_tinh_le`.

## Luồng đề xuất

`POST /api/{domain}/propose` gọi `jobs.start`, hàm này mở một luồng daemon chạy `extract.propose` và trả ngay
(`jobs.py:27`). Mỗi bộ chỉ có một việc đang chạy; bấm lần hai khi việc trước chưa xong thì nhận lỗi 400.

`extract.propose` (`extract.py:228`) làm như sau:

1. **Chia khối** (`extract.py:134`). Tài liệu thường được ghép theo dòng vào các khối dưới 60.000 ký tự
   (`CHUNK_CHARS`). Văn bản cấu trúc không chung khối với tài liệu thường và được chia theo bảng, mỗi khối tối đa 40 dòng
   (`CHUNK_STRUCT_LINES`); bảng dài hơn được cắt theo cột và lặp lại dòng `BẢNG` ở đầu mỗi khối (`extract.py:79`).
2. **Gọi model** với `PROMPT` (`extract.py:18`). Prompt kèm danh sách tối đa 200 mục đã có để model không đề xuất lại và
   dùng đúng mã khi tạo quan hệ. Khối cấu trúc nhận thêm `HUONG_DAN_CAU_TRUC` (bảng thành thực thể, cột thành thuộc tính,
   khoá ngoại thành quan hệ).
3. **Đọc JSON** bằng `parse`: bỏ rào markdown nếu có, lấy đoạn từ `{` đầu tới `}` cuối, đòi khoá `items` là danh sách.
4. **Kiểm** bằng `verify` (`extract.py:176`), chi tiết ở phần sau.
5. **Thêm** mục qua `store.add_items` sau từng khối, nên khối đã xong vẫn được lưu nếu khối sau lỗi.

Kết quả (số mục thêm, số mục bỏ qua vì trùng mã, danh sách mục bị loại kèm lý do) được ghi vào `last_job.json`.
Tiến trình chết giữa chừng thì trạng thái "đang chạy" mất theo, `last_job.json` vẫn là kết quả của lần trước, còn các
khối đã thêm vẫn nằm trong `ontology.json`. Điều này đọc từ mã `jobs.py`, chưa có test riêng.

### Chống bịa

`verify` loại một mục khi:

- thiếu mã hoặc tên; mã được làm sạch về chữ thường ASCII, số và `_`, tối đa 60 ký tự (`extract.py:48`);
- `kind` không thuộc `store.KINDS`;
- trùng mã với mục khác trong cùng lượt;
- câu trích không tìm thấy trong tài liệu nào của lượt;
- mục `quan_he` có `from` hoặc `to` không phải mã đã có hay mã vừa được giữ.

`sources.locate` (`sources.py:106`) tìm câu trích nguyên văn trước. Không thấy thì so trên bản đã gộp khoảng trắng và đổi
ngoặc kép cong thành thẳng, rồi quy vị trí về số dòng của bản gốc. Câu trích ngắn hơn 8 ký tự sau chuẩn hoá luôn bị
coi là không thấy. Tệp model ghi trong `file` được thử trước; sai tên tệp thì thử mọi tài liệu của lượt.

### Nhà cung cấp model

`models.chon()` trả runner theo `ONTO_MODEL_PROVIDER` (`models.py:213`). Ba runner:

| Runner | Gọi | Điểm cần biết |
|---|---|---|
| `chay_claude_cli` | `claude -p --tools "" --strict-mcp-config --no-session-persistence --output-format json`, hết giờ 900 giây | Chạy với `cwd` là thư mục nhà. Không dùng được ở chế độ server (`auth.py:139`) |
| `chay_anthropic` | SDK `anthropic`, stream, `max_tokens=64000`, thinking `adaptive`, beta `server-side-fallback-2026-07-01` | `stop_reason` là `refusal`, `max_tokens` hay vượt cửa sổ ngữ cảnh thì báo lỗi thay vì lưu kết quả dở; chỉ lấy chữ sau khối `fallback` cuối (`models.py:171`) |
| `chay_deepseek` | SDK `openai`, `response_format=json_object`, hết giờ 900 giây | Máy tự host (host khác `api.deepseek.com`) được chạy không khoá |

Thêm nhà cung cấp mới cần sửa bốn chỗ trong `models.py`: hàm runner, `NHA_CUNG_CAP`, `_RUNNERS`, và hai hàm mô tả
`ten_hien_tai`, `thong_tin`. Test dùng `client` giả truyền vào runner, không gọi mạng (`tests/test_models.py`).

`extract.run_claude` là tên cũ còn giữ: test thay biến này để giả model, và `_mac_dinh` dùng nó nếu đã bị thay
(`extract.py:54`).

## Vòng đời một mục

```text
 add_items (mã chưa có)
        │
        ▼
   ┌──────────┐   dong_y / sua    ┌──────────┐
   │ de_xuat  │ ────────────────► │ da_duyet │
   │          │ ◄──────────────── │          │
   └──────────┘      mo_lai       └──────────┘
      │    ▲                         │    ▲
   bo │    │ mo_lai               bo │    │ dong_y / sua
      ▼    │                         ▼    │
   ┌──────────────────────────────────────────┐
   │                  da_bo                   │
   └──────────────────────────────────────────┘
```

`store.decide` (`store.py:87`) không kiểm trạng thái hiện tại: mọi thao tác áp được từ mọi trạng thái. Các luật nó giữ:

- `sua` chỉ đổi `name` và `definition`, không cho tên rỗng, lưu giá trị cũ vào `history[].before`, và đặt mục thành
  đã duyệt.
- `dong_y` trên mục `certainty: mau_thuan` phải có `note`; ghi chú được chép vào `review_note`.
- Mỗi thao tác thêm một dòng `history` với `by` là tên tài khoản (chế độ local luôn là `nguoi-duyet`).

`store.duyet_tat_ca` (`store.py:123`) đồng ý hàng loạt các mục đang chờ trong một lần ghi, không đụng mục đã duyệt hay
đã bỏ, và bỏ qua mục `mau_thuan` vì mục đó cần căn cứ riêng.

## Phiên bản và hai đường ra cho agent

Agent có hai cách đọc ontology, và chúng thấy hai trạng thái khác nhau:

| Đường | Nội dung | Cập nhật khi |
|---|---|---|
| `approved.yaml` | Mọi mục đang `da_duyet`, kể cả chưa chốt | Mỗi lần `ontology.json` được lưu |
| `onto-mcp` (`query.py`) | Bản đã chốt mới nhất, hoặc bản được hỏi | Chỉ khi người bấm chốt |

`store.freeze` (`store.py:212`) chụp các mục đã duyệt bằng `snapshot_of`: chỉ giữ chín trường trong `SNAPSHOT_FIELDS`
(không có `status`, `history`, `proposed_by`), và bỏ quan hệ treo lặp tới khi ổn định, vì một quan hệ có thể trỏ tới một
quan hệ vừa bị bỏ (`store.py:195`). Chốt bị từ chối khi chưa có mục nào được duyệt, hoặc khi ảnh chụp bằng hệt bản trước.

`store.diff` (`store.py:246`) chỉ so bốn trường `name`, `definition`, `from`, `to`. Vì vậy đổi riêng `certainty`,
`note`, `review_note` hay `source` của một mục đã duyệt vẫn cho chốt bản mới, nhưng "Xem khác nhau" và con số `chua_chot`
trên màn hình (`app.py:359`) không đếm thay đổi đó.

Bản chốt cũ có thể còn quan hệ treo; `diff`, `graph` và `query` đều lọc lại khi đọc (`query.py:34` là bản sao của
`store.bo_quan_he_treo`).

## Máy chủ MCP cho agent

`onto-mcp` chạy stdio, không mở cổng (`mcp_server.py:1`). Bốn công cụ:

| Công cụ | Trả | Ghi sổ |
|---|---|---|
| `danh_sach_bo` | Các bộ đã chốt ít nhất một bản | Không |
| `tim` | Tối đa 10 mục khớp từ khoá | Có |
| `xem_muc` | Đủ trường của một mục, kèm nguồn | Có |
| `lien_quan` | Các quan hệ có mục ở một đầu | Có |

Tìm kiếm (`query.py:117`) bỏ dấu tiếng Việt (`đ` thành `d`), không phân biệt hoa thường, và tính một chữ của từ khoá là
khớp khi nó là đầu của một từ trong chuỗi đích; mọi chữ phải khớp. Kết quả xếp theo bậc (`query.py:104`): tên trùng hẳn,
rồi khớp tên, khớp mã, khớp tên cộng định nghĩa. Không có kết quả thì trả `ket_qua` rỗng kèm câu "Chưa có trong ontology
bản vN", không trả lời đoán.

Lỗi không trả lời được (bộ sai, chưa chốt, sai phiên bản, từ khoá trống) là `KhongTraLoi` và không ghi sổ, vì đó không
phải lỗ hổng của ontology. Màn hình bộ hiện các từ khoá `tim` trượt trong 30 ngày, tối đa 20, và chỉ những từ vẫn còn
trượt trên bản mới nhất (`mcp_log.py:47`). Từ khoá được cắt còn 100 ký tự trước khi ghi.

## Đọc cấu trúc dữ liệu

Hai nguồn cùng ra một kiểu chung `CauTruc` (bảng, cột, khoá ngoại; `cau_truc.py:55`), rồi `cau_truc.van_ban` viết thành
văn bản mỗi phần tử một dòng:

```text
BẢNG tbl_KH (bảng, 3 cột) — Khách hàng
CỘT tbl_KH.MaKH: int, khoá chính
CỘT tbl_KH.TenKH: nvarchar, không rỗng
KHOÁ NGOẠI tbl_HD.MaKH -> tbl_KH.MaKH
```

Văn bản này được lưu như một tài liệu (`sources/<tên>.cau-truc` và `.txt`), nên bước đề xuất, kiểm câu trích và duyệt
dùng chung đường với tài liệu thường. Câu trích của mục lấy từ cấu trúc là một dòng như trên.

### Từ tệp

`POST /api/{domain}/cau-truc/file` đọc theo luồng có giới hạn, không đọc cả tệp vào bộ nhớ (`app.py:280`):

- `.csv`: chỉ dòng tiêu đề.
- `.json`: một bản ghi mẫu, tối đa 256 KB; chỉ giữ tên khoá và kiểu.
- `.sql`: tối đa 5 MB, bộ tách token tự viết hiểu `CREATE TABLE`, `ALTER TABLE ... FOREIGN KEY`, `COMMENT ON` và
  `sp_addextendedproperty` của SQL Server; câu khác chỉ được đếm theo loại vào `cau_bo_qua`.

`_tieu_de_giong_du_lieu` (`cau_truc.py:111`) từ chối dòng tiêu đề trông như một dòng dữ liệu: có ô chứa `@`, có dãy từ 8
chữ số, hoặc từ một nửa số ô trở lên trông như giá trị số. Tên cắt còn 128 ký tự, chú thích 150 ký tự, ký tự điều khiển
bị bỏ.

### Từ database đang chạy

`db_mcp.doc` (`db_mcp.py:668`) khởi chạy máy chủ MCP đã khai trong `nguon-du-lieu.json`, gọi công cụ chạy SQL hai lần
(một câu lấy cột, một câu lấy khoá ngoại) với câu SQL hằng trong `db_mcp.SQL`, hết giờ sau 60 giây. Các lớp chặn rò rỉ:

- Giao diện chỉ thấy tên và loại kết nối (`db_mcp.py:321`); không route nào nhận lệnh, đường dẫn hay câu SQL.
- Tiến trình con được khởi chạy qua một trình bọc `python -I` (`db_mcp.py:333`): trình bọc nhận danh sách **tên** biến
  được phép trên argv, lọc môi trường rồi `execvpe` sang lệnh thật. Cách này cần thiết vì `stdio_client` của gói `mcp`
  luôn trộn thêm một số biến của tiến trình cha (`db_mcp.py:328`).
- Biến có tiền tố `ANTHROPIC_`, `DEEPSEEK_`, `OPENAI_`, `ONTO_`, `LD_`, `DYLD_` và `NODE_OPTIONS`, `PYTHONPATH`,
  `PYTHONSTARTUP`, `PYTHONHOME` không bao giờ được chuyển; khai chúng thì kết nối bị loại (`db_mcp.py:52`).
- stderr của tiến trình con vào `os.devnull`; logger phía client của gói `mcp` bị tắt khi `doc` chạy (`db_mcp.py:57`),
  vì chúng ghi kèm dòng stdout thô có thể chứa dữ liệu khách.
- Câu lỗi là hằng tự viết; không câu nào chứa nội dung máy chủ MCP trả về.

`db_mcp.doc` chặn luồng gọi, nên route gọi nó phải là `def` thường để FastAPI chạy trong threadpool; `async def` sẽ treo
event loop của cả app (`db_mcp.py:671`).

### Phiên tạm trước khi lưu

Kết quả đọc chưa ghi xuống đĩa; `app._giu_cau_truc` giữ nó trong bộ nhớ dưới một mã ngẫu nhiên, tối đa 50 phiên, mỗi
phiên 10 phút (`app.py:252`). `POST /api/{domain}/cau-truc/luu` lấy phiên ra trong khoá để hai yêu cầu cùng mã chỉ một
yêu cầu lưu được, và trả phiên lại nếu lưu lỗi (`app.py:315`). Quá 50 bảng thì bắt buộc chọn bảng.

## Phân quyền và an toàn web

`_KiemQuyen` là middleware ASGI chạy trước khi FastAPI đọc thân yêu cầu (`app.py:69`), nên người chưa đăng nhập không
tải được tệp lên. Nó tìm route khớp như Starlette, tra cặp (phương thức, `route.path`) trong `auth.QUYEN`, rồi gọi
`auth.nguoi_dung`. Route khớp mà không có trong `QUYEN` bị từ chối 403 (`app.py:61`), nên **thêm route mới phải thêm một
dòng vào `auth.QUYEN`**, không cần `Depends`. HEAD được xét như GET.

| Chế độ | Kiểm gì (`auth.nguoi_dung`, `auth.py:259`) |
|---|---|
| local (mặc định) | Header `Host` phải là `127.0.0.1`, `localhost` hoặc `[::1]`; `Origin` lạ và `Sec-Fetch-Site: cross-site` bị chặn; yêu cầu ghi chỉ nhận `same-origin` hoặc không có `Sec-Fetch-Site`. Mọi yêu cầu chạy dưới tài khoản ảo `nguoi-duyet` với vai trò `quan_tri` |
| server (`ONTO_MODE=server`) | Cookie `onto_phien` ký bằng `ONTO_SECRET_KEY`, sống 12 giờ; mỗi yêu cầu đọc lại tài khoản từ tệp. Yêu cầu ghi cần header `X-Onto-CSRF` (HMAC của cookie) và `Origin` khớp `ONTO_PUBLIC_URL`. Vai trò `xem` < `duyet` < `quan_tri` |

Đổi mật khẩu, đổi vai trò hay khoá tài khoản đều tăng `phien_so` (`tai_khoan.py:245`, `:258`, `:271`); cookie mang
`phien_so` cũ hết hiệu lực ngay. Chế độ server từ chối khởi động khi khoá phiên ngắn hơn 32 byte, thiếu
`ONTO_PUBLIC_URL`, hoặc nhà cung cấp là `claude_cli` (`auth.py:130`).

Chặn đăng nhập sai (`auth.py:296`) đếm trong bộ nhớ: 5 lần sai cho một cặp (tên, IP) hoặc 50 lần cho một IP trong 15
phút thì chặn 15 phút. Lần thử được tính trước khi kiểm mật khẩu để các yêu cầu song song không vượt giới hạn. Bảng đếm
tối đa 10.000 mục và không bao giờ bỏ mục đang chặn. IP thật chỉ lấy từ `X-Forwarded-For` khi kết nối đến từ
`ONTO_TRUSTED_PROXY`.

## Đồng thời và giới hạn

| Trạng thái | Nằm ở | Hệ quả |
|---|---|---|
| Khoá ghi ontology | `store._LOCK`, trong tiến trình | Chỉ một worker uvicorn; không chạy nhiều container cùng gắn một `/data` |
| Việc đề xuất đang chạy | `jobs._STATE`, trong tiến trình | Khởi động lại thì mất trạng thái đang chạy |
| Phiên tạm cấu trúc dữ liệu | `app._PHIEN_CT` | Khởi động lại thì phải đọc lại |
| Bảng chặn đăng nhập sai | `auth.CHAN` | Khởi động lại thì bảng trống |
| `nguoi-dung.json` | Tệp, khoá `fcntl.flock` | CLI `onto-user` và server ghi an toàn cùng lúc |
| `mcp_log.jsonl` | Tệp, mở chế độ nối thêm | Tiến trình `onto-mcp` ghi, app chỉ đọc |

`sources.add` ghi tệp gốc bằng `write_bytes` và không giữ `store._LOCK`; tải lại cùng tên thì ghi đè.

## Giao diện

`studio/ui/index.html` là một trang HTML với CSS biến (theme sáng và tối) và JavaScript thuần, không bước build. Mọi
lời gọi đi qua hàm `api` (`index.html:334`), hàm này gắn `X-Onto-CSRF` từ `GET /api/phien`. Sơ đồ ontology vẽ bằng
Cytoscape 3.30.2 từ `GET /api/{domain}/graph`; biểu tượng là Lucide 0.468.0. Mọi tệp bên thứ ba nằm trong `ui/vendor/`
và được phục vụ qua route `/vendor/{path}`, nên trang không tải gì từ CDN; `tests/test_vendor.py` kiểm SHA-256 với
`ui/vendor/NGUON.md`.

`GET /api/{domain}` trả trọn trạng thái một bộ trong một lần gọi: các mục, tài liệu, phiên bản, việc đề xuất, nhà cung cấp
model, `approved.yaml`, câu agent tìm trượt, số thay đổi chưa chốt (`app.py:352`).

## Kiểm thử

```bash
uv run pytest
```

Ở commit `fb04344`, lệnh trên chạy 426 test, tất cả qua, trong khoảng 24 giây trên máy phát triển (đo ngày 2026-11-30).

`tests/conftest.py` cho mỗi test một `ONTO_DATA` riêng trong thư mục tạm và xoá mọi biến `ONTO_*`, `ANTHROPIC_*`,
`DEEPSEEK_*` của shell, nên test mặc định chạy chế độ local và không gọi model thật. Test nào cần chế độ server tự đặt
biến.

| Tệp test | Phủ |
|---|---|
| `test_store.py`, `test_extract.py`, `test_models.py` | Duyệt, phiên bản, chống bịa, chia khối, ba runner với client giả |
| `test_api.py`, `test_auth.py`, `test_tai_khoan.py` | Route, bảng quyền, phiên, CSRF, chặn đăng nhập sai, CLI |
| `test_cau_truc.py`, `test_db_mcp.py` | Bộ đọc tệp, bộ tách SQL, các dạng kết quả MCP, lọc biến môi trường |
| `test_query.py`, `test_mcp_server.py`, `test_mcp_log.py`, `test_graph.py` | Đường đọc cho agent và sơ đồ |
| `test_vendor.py` | SHA-256 của tệp trong `ui/vendor/` |

`tests/may_chu_db_gia.py` là một máy chủ MCP database giả chạy stdio trên SQLite; biến `GIA_DANG` chọn dạng kết quả nó
trả (JSON, CSV, Markdown, dạng DBHub...) để test bộ đọc kết quả của `db_mcp`.

## Tài liệu liên quan

- [`README.md`](../README.md): cách dùng, biến môi trường, khai kết nối database, triển khai server.
- `docs/superpowers/specs/`: thiết kế từng tính năng (cấu trúc dữ liệu, server nhiều người dùng, tầng ontology cho
  agent).
- `docs/2026-11-30-nghien-cuu-ba-tang-context-semantic-ontology.md`: bối cảnh và lý do của hướng đi.
