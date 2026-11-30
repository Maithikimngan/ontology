# Thiết kế: đưa ontology tới agent và làm chặt tầng ontology

Ontology Studio hiện dừng ở tệp YAML các mục đã duyệt; chưa agent nào đọc được nó khi đang làm việc, và các mục mới là chữ
rời nhau. Thiết kế này chia phần còn thiếu thành sáu giai đoạn, làm lần lượt, và mô tả chi tiết giai đoạn 1: một cổng
MCP chỉ đọc trả bản đã chốt, kèm sổ ghi câu agent hỏi. Các giai đoạn sau mỗi cái có thiết kế riêng khi tới lượt.

Bối cảnh và lý do nằm ở `docs/2026-11-30-nghien-cuu-ba-tang-context-semantic-ontology.md`.

## Mục đích

Bộ ontology đầu tiên dùng các tính năng này là bộ bot kê khai thuế hộ kinh doanh (`workspaces/khai-ho`). Người dùng chưa
chọn giữa bot thuế và khách VB6; thiết kế lấy bot thuế làm mặc định vì đã có dữ liệu thật. Nếu khách VB6 tới trước, giai
đoạn 3 (nối dữ liệu) lên ngay sau giai đoạn 1.

Thành công nghĩa là:

- Một agent (Claude Code, hoặc bot thuế chạy Claude) tra được khái niệm nghiệp vụ trong bản đã chốt, nhận về định nghĩa
  kèm câu trích, và nhận "chưa có" thay vì một câu đoán khi khái niệm không có.
- Người duyệt thấy được những câu agent đã hỏi mà ontology chưa trả lời được.

## Mục tiêu, không làm, chống mục tiêu

Mục tiêu của toàn bộ lộ trình:

1. Agent đọc ontology đã chốt qua MCP.
2. Các mục nối thành mô hình: thuộc tính gắn thực thể, vòng đời trạng thái, luật có cấu trúc, số lượng quan hệ, tên gọi
   khác.
3. Người sửa được cấu trúc: thêm mục, sửa mọi trường, gộp mục trùng.
4. Thuộc tính trỏ tới trường dữ liệu có thật.
5. Kiểm thử bản sắp chốt bằng câu hỏi thật.
6. Quyền theo agent, và máy học từ quyết định của người.

Không làm:

- Semantic layer: công thức tính (thuế, doanh thu) ở trong mã có test của bot thuế, ontology chỉ trỏ tới.
- Kết nối trực tiếp vào database của khách.
- Cho agent ghi vào ontology qua MCP.
- Chuẩn OWL, TTL, LinkML: để khi có khách yêu cầu.

Chống mục tiêu, tức là những thứ làm thiết kế thất bại dù chạy được:

- Agent nhận về một mục chưa duyệt hoặc chưa chốt.
- Agent nhận về câu trả lời không truy được về câu trích hoặc căn cứ của người.
- Một trường máy điền mà không có bằng chứng, trình bày như sự thật.
- Dữ liệu cá nhân của khách đi vào ontology, vào sổ ghi, hoặc tới Claude.

## Các cách đã cân nhắc

**Đưa ontology tới agent.**

| Cách | Đánh đổi | Chọn |
|---|---|---|
| Dán tệp YAML vào prompt | Không cần xây gì; nhưng tốn token theo cỡ bộ, không biết agent cần gì, không ghi được câu hỏi | Không |
| API HTTP đọc thêm vào app FastAPI hiện có | Dễ; nhưng mỗi agent phải tự viết lời gọi và mô tả công cụ | Không, có thể thêm sau |
| Máy chủ MCP chỉ đọc, chạy kiểu stdio | Claude Code và các client MCP dùng ngay; cần thêm gói `mcp` | Có |

**Làm chặt cấu trúc** (giai đoạn 2). Người dùng đã chọn cách B: duyệt khái niệm trước như bây giờ, sau đó một bước riêng
để máy đề xuất cấu trúc trên các mục đã duyệt và người duyệt cấu trúc. Cách A (một prompt đề xuất mọi trường cùng lúc)
bị loại vì mỗi thẻ dày gấp đôi, và một khái niệm sai kéo cả cấu trúc sai theo.

## Lộ trình

Thứ tự do người dùng duyệt. Mỗi giai đoạn sau giai đoạn 1 cần thiết kế riêng trước khi làm.

| Giai đoạn | Nội dung | Phụ thuộc |
|---|---|---|
| 1 | Cổng MCP chỉ đọc, sổ ghi câu hỏi, thẻ "câu agent hỏi mà chưa có" | Không |
| 2 | Bước Cấu trúc (thuộc tính gắn thực thể, vòng đời, luật có cấu trúc, số lượng, tên gọi khác); người thêm, sửa mọi trường, gộp mục; lý do khi Bỏ | 1, để công cụ MCP mở rộng theo cấu trúc mới |
| 3 | Tài liệu loại "Cấu trúc dữ liệu" (JSON mẫu, tiêu đề CSV, câu lệnh tạo bảng); máy ghép thuộc tính với trường, code kiểm trường có thật | 2 |
| 4 | Bộ câu hỏi kiểm thử; agent trả lời bằng chính các công cụ MCP; điểm theo bản; agent soát định nghĩa với câu trích | 1, 2 |
| 5 | Quyền theo agent: mỗi agent thấy một tập mục | 1 |
| 6 | Quy ước rút từ lịch sử quyết định, người duyệt trước khi máy dùng | 2, 4 |

Nguyên tắc chung cho giai đoạn 2 trở đi: mỗi trường mới có câu trích làm bằng chứng, hoặc mang giá trị "chưa rõ", hoặc do
người nhập kèm căn cứ và mang nhãn "Người thêm, ngoài tài liệu".

## Giai đoạn 1: cổng MCP chỉ đọc

### Hành vi

Máy chủ MCP đọc thư mục dữ liệu của Studio (`ONTO_DATA`, mặc định `workspaces/`) và chỉ trả các bản đã chốt
(`versions/vN.json`). Không bao giờ trả mục đang chờ duyệt hay mục đã duyệt nhưng chưa chốt. Bộ chưa chốt bản nào thì mọi
công cụ trả lời "Bộ này chưa chốt phiên bản nào." Máy chủ không ghi vào ontology.

Công cụ:

| Công cụ | Tham số | Trả về |
|---|---|---|
| `danh_sach_bo` | không | Các bộ có ít nhất một bản chốt: mã bộ, tên, bản mới nhất, số mục agent thấy được trong bản đó (đếm sau khi lọc, không lấy từ `index.json`) |
| `tim` | `bo`, `tu_khoa`, `phien_ban` (tuỳ chọn) | Các mục khớp theo tên, mã hoặc định nghĩa, tối đa 10, mỗi mục gồm mã, loại, tên, một dòng định nghĩa; mục loại quan hệ có thêm tên hai đầu |
| `xem_muc` | `bo`, `ma`, `phien_ban` (tuỳ chọn) | Đủ trường của mục: loại, tên, định nghĩa, độ chắc chắn, ghi chú của máy (`note`), ghi chú duyệt (`review_note`), nguồn (tệp, dòng, câu trích); mục quan hệ có thêm hai đầu (mã và tên) |
| `lien_quan` | `bo`, `ma`, `phien_ban` (tuỳ chọn) | Các quan hệ có mục này ở một đầu, mỗi quan hệ kèm tên hai đầu và nguồn |

Mọi câu trả lời có trường `phien_ban` và `bo`. Không tìm thấy thì trả `{"ket_qua": [], "thong_bao": "Chưa có trong
ontology bản vN."}`, không gợi ý mục gần giống ngoài danh sách kết quả.

Tìm kiếm so khớp không phân biệt hoa thường và không phân biệt dấu tiếng Việt (`đ` tính là `d`), ở mọi bậc kể cả bậc
trùng tên. Từ khoá nhiều chữ được tách thành từng chữ, và một mục khớp khi mọi chữ đều xuất hiện, không cần liền nhau:
`tim("đại lý thuế hộ")` khớp mục có tên "Đại lý thuế" và định nghĩa nhắc "hộ". Thứ tự ưu tiên: trùng tên, tên chứa mọi
chữ, mã chứa mọi chữ, tên cộng định nghĩa chứa mọi chữ. Giai đoạn 2 thêm tên gọi khác vào cùng phép so. (Quyết định của
người thiết kế: so cả cụm liền nhau làm agent hỏi trượt nhiều, và thẻ câu hỏi trượt sẽ đầy câu trượt giả.)

`xem_muc` trả `note` vì tới giai đoạn 2, thực thể chủ của một thuộc tính chỉ nằm trong ghi chú của máy ("Thuộc Hồ sơ.",
theo `studio/extract.py:33`); bỏ `note` thì agent không biết thuộc tính thuộc về đâu. Hai loại ghi chú mang hai tên trường
khác nhau để agent phân biệt lời máy với lời người duyệt.

`luat_ap_len` và `vong_doi` chưa có ở giai đoạn này vì dữ liệu chưa ghi luật áp lên đâu và trạng thái nối nhau thế nào;
chúng tới cùng giai đoạn 2.

### Bản chốt cần thêm trường

`store.freeze` hiện chụp `kind, name, definition, from, to, review_note, source`, thiếu `certainty` và `note`
(`studio/store.py:174`). Agent cần biết mục nào còn "Cần đối chiếu", nên bản chốt từ nay chụp thêm hai trường đó. Bản chốt
cũ không có chúng; công cụ trả `"do_chac": "khong_ro"` cho bản cũ. Hệ quả phụ: lần chốt đầu tiên sau thay đổi luôn được
coi là có thay đổi so với bản trước; chấp nhận được. `diff` vẫn chỉ so `name, definition, from, to`.

`freeze` hiện chụp cả quan hệ có một đầu chưa duyệt, trong khi `export_yaml` lọc bỏ chúng. Từ nay `freeze` lọc giống
`export_yaml`: quan hệ chỉ vào bản chốt khi cả hai đầu cùng vào. Việc dựng ảnh chụp (chọn trường, lọc quan hệ treo) nằm
trong một hàm dùng chung cho `freeze` và cho `diff` khi so với hiện tại (`b` bỏ trống, `studio/store.py:209`); nếu không,
"Xem khác nhau" giữa bản N và Hiện tại sẽ báo một quan hệ treo là "Thêm" trong khi chốt lại báo "Không có gì thay đổi".
Với bản chốt cũ, công cụ MCP ẩn quan hệ có đầu không nằm trong bản; `items` trong `index.json` của bản cũ vì vậy có thể
lớn hơn số mục agent thấy, nên `danh_sach_bo` tự đếm. (Quyết định của người thiết kế.)

### Sổ ghi câu hỏi

Mỗi lời gọi `tim`, `xem_muc`, `lien_quan` ghi một dòng vào `workspaces/<bo>/mcp_log.jsonl`: thời điểm, công cụ, tham số,
bản đã dùng, số kết quả. Từ khoá cắt ở 100 ký tự. Lời gọi vào bộ không tồn tại hoặc bộ chưa chốt bản nào không ghi vào
sổ, vì không có bản nào để trả lời và chúng không phải lỗ hổng của ontology.

Rủi ro: bot có thể đưa tên khách hay số điện thoại vào `tu_khoa`. Sổ ghi nằm ngoài git (cùng chỗ với `workspaces/`), không
gửi đi đâu, và mô tả công cụ `tim` dặn agent chỉ tra khái niệm nghiệp vụ, không tra dữ liệu khách.

### Trong giao diện

Màn "Chốt và xuất" thêm một thẻ "Câu agent hỏi mà chưa có": các từ khoá của lời gọi `tim` trả 0 kết quả trong 30 ngày,
gộp theo từ khoá đã chuẩn hoá (chữ thường, gộp khoảng trắng; vẫn hiện bản có dấu mới nhất cho người đọc), đếm số lần,
mới nhất trước, tối đa 20 dòng. Thẻ là danh sách việc cần làm, nên trước khi hiện, app chạy lại từng từ khoá trên bản
chốt mới nhất và bỏ những từ khoá nay đã có kết quả. Vì vậy app dùng chung mô-đun tìm kiếm với máy chủ MCP. Thứ tự xử lý:
lọc 30 ngày, gộp, rồi mới chạy lại tìm kiếm, dừng khi đủ 20 từ khoá còn trượt. (Quyết định của người thiết kế.) Thẻ rỗng
thì hiện trạng thái rỗng: "Chưa có agent nào hỏi trượt."

Danh sách này đi kèm trong câu trả lời `GET /api/{domain}` dưới khoá `mcp_misses`, vì giao diện tải dữ liệu một bộ một
lần qua API đó (`studio/app.py:65`) và tải lại sau mỗi thao tác như chốt bản. Không thêm API riêng.

### Cách chạy

Lệnh `uv run onto-mcp` (khai trong `[project.scripts]` của `pyproject.toml`) chạy máy chủ kiểu stdio. `pyproject.toml`
hiện không có `[build-system]`, nên uv không cài project thành gói và không tạo lệnh `onto-mcp`; phải thêm
`[build-system]` (ví dụ hatchling) hoặc `[tool.uv] package = true`. README ghi cách đăng ký với Claude Code:
`claude mcp add ontology-studio -- uv --directory <đường dẫn repo> run onto-mcp`. Máy chủ đọc `ONTO_DATA` giống app, nên
chạy song song với app không xung đột: app ghi tệp bằng `atomic_write`, máy chủ chỉ đọc.

Bot thuế chạy trên chính máy Mac này: bot nằm trong OpenMausBot, công cụ của nó gọi qua MCP của omnichannel, bot lễ tân
chạy Claude, bot lập tờ khai chạy Qwen local (`~/Documents/DW/docs/superpowers/specs/2026-11-23-bot-ke-khai-thue-hkd-design.md`,
mục Ràng buộc và bảng hai bot). Vì vậy không cần mở cổng ra mạng.

Giai đoạn 1 chỉ có kiểu stdio. Chưa rõ OpenMausBot khởi chạy được máy chủ MCP kiểu stdio hay chỉ nối qua HTTP (không tìm
thấy mã nguồn OpenMausBot trên máy để kiểm). Nếu cần HTTP, nó là một thay đổi riêng, và phải có kiểm tra `Host`/`Origin`
như `_local` trong `studio/app.py:18`: chỉ nghe ở `127.0.0.1` là chưa đủ, vì một trang web trong trình duyệt vẫn gọi được
vào cổng cục bộ (kể cả qua DNS rebinding). Gắn bot thuế vào cổng này là việc của dự án bot thuế, ngoài thiết kế này.

### Phần để người làm tự quyết

- Tách phần truy vấn thành mô-đun thuần (ví dụ `studio/query.py`) để test không cần MCP, hay viết thẳng trong máy chủ.
- Cách đặt tên trường JSON trả về, miễn là tiếng Việt không dấu và ổn định.
- Phiên bản gói `mcp`.

### Kiểm thử

- Test đơn vị cho tìm kiếm (có dấu, không dấu, hoa thường, thứ tự ưu tiên), cho trả "chưa chốt", cho không lộ mục chưa
  chốt, cho bản cũ thiếu `certainty`.
- Test hàm ảnh chụp dùng chung: `freeze` bỏ quan hệ treo; `diff` với hiện tại không báo quan hệ treo là "Thêm"; công cụ
  MCP ẩn quan hệ treo trong bản chốt cũ và `danh_sach_bo` đếm đúng.
- Test sổ ghi: ghi một dòng mỗi lời gọi, cắt từ khoá 100 ký tự, không ghi khi bộ không tồn tại hoặc chưa chốt.
- Test `mcp_misses`: gộp theo từ khoá chuẩn hoá, lọc 30 ngày, tự biến mất sau khi mục tương ứng được duyệt và chốt ở bản
  mới.
- Một test khói gọi máy chủ MCP qua client stdio và nhận về danh sách công cụ, chạy qua lệnh `onto-mcp` thật.
- Chạy thật với bộ `khai-ho`. Bộ này hiện có 56 mục, đều đang chờ duyệt và chưa có bản chốt, nên trước hết duyệt vài mục
  (ít nhất "Đại lý thuế") rồi chốt. Sau đó gọi `tim("đại lý")` từ Claude Code, rồi một từ khoá không có, và xem thẻ ở màn
  "Chốt và xuất".
