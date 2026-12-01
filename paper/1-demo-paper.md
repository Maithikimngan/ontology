# Ontology Studio: dựng ontology cho AI agent từ tài liệu nghiệp vụ, có câu trích kiểm bằng mã và người duyệt từng mục

**Mai Thị Kim Ngân**
Quantum – AI – Cybersecurity Institute (QACI), FPT Corporation, Thành phố Hồ Chí Minh, Việt Nam
nganmtk2@fpt.com

Bản thảo demo paper, tiếng Việt. Mô tả mã của `github.com/Maithikimngan/ontology` ở commit `65def14`, đã có trên nhánh
`main` (giấy phép MIT). `[Repo trên GitHub đang để riêng tư; cần chuyển sang công khai trước khi nộp, rồi xoá ghi chú này.]`

## Tóm tắt

Ontology Studio là một ứng dụng web có mã nguồn công khai, giúp người nghiệp vụ dựng ontology cho AI agent từ tài liệu
tiếng Việt và từ cấu trúc database cũ. Một mô hình ngôn ngữ lớn (LLM) đề xuất thực thể, thuộc tính, quan hệ, trạng thái,
luật nội bộ và quy định pháp luật; mỗi mục phải kèm một câu trích nguyên văn. Mã của hệ thống tìm câu trích đó trong tài
liệu bằng so khớp chuỗi và loại mọi mục không tìm thấy; phép kiểm này tất định và không tốn lời gọi model. Người duyệt
đồng ý, sửa hoặc bỏ từng mục, và các lần đề xuất sau không ghi đè quyết định đó. Khi một phần tài liệu đọc sau nói khác
một mục đã có, hệ thống gắn cho mục đó một cờ kèm câu trích, và mục chỉ được duyệt khi người duyệt ghi căn cứ. Một bước tuỳ chọn cho một model
thứ hai đọc lại các mục chờ duyệt và đánh dấu mục đáng nghi cho người duyệt, không loại mục nào. Agent đọc ontology qua
một máy chủ Model Context Protocol (MCP) chỉ trả các bản đã chốt, và nhận câu "chưa có" khi ontology không có câu trả
lời. Các từ khoá agent tìm mà không ra kết quả được đưa lại cho người duyệt như danh sách lỗ hổng. Trong các paper chúng
tôi tìm được, chưa bài nào nối đủ các bước này thành một vòng; một sản phẩm thương mại mã đóng (Colrows) làm phần lớn các
chặng, và bài nêu rõ chỗ giống và khác. Đóng góp của bài là một hệ thống mã nguồn mở, nhẹ, trong đó câu trích kiểm bằng
mã là điều kiện nhận từng mục. Trên bộ tài liệu mẫu, cổng này không
loại mục nào của các model Claude và loại phần lớn đề xuất của một model nhỏ chạy trên máy. Bài mô tả hệ thống và kịch bản
trình diễn; hệ thống mới được chạy thử trên một bộ tài liệu tự soạn, chưa được đánh giá với tài liệu và người dùng thật.

## 1. Giới thiệu

Agent dùng LLM trả lời sai về nghiệp vụ thường vì thiếu ngữ cảnh: nó không biết trong nghiệp vụ có những đối tượng nào,
chúng nối với nhau ra sao, và luật nào áp lên chúng. Ontology là một cách ghi ngữ cảnh đó. Dựng ontology bằng tay tốn công
chuyên gia, nên nhiều công trình gần đây để LLM sinh ontology từ tài liệu hoặc từ schema database [1, 2, 5, 7, 11].

Giao một ontology do LLM sinh cho agent chạy trong sản phẩm thật vấp ba câu hỏi. Mục này lấy từ đâu trong tài liệu? Ai
chịu trách nhiệm rằng nó đúng? Agent đang đọc bản đã được duyệt hay bản đang sửa dở? Các công trình hiện có trả lời từng
câu riêng lẻ: ghi nguồn cho từng phần tử [1, 2, 3, 17, 18], cho người đồng ý hay bỏ từng đề xuất [4, 14, 16], hoặc phục
vụ ontology cho agent qua MCP [5, 14, 15, 16].

Ontology Studio trả lời cả ba trong một ứng dụng, bằng bốn luật do mã giữ:

1. Mục nào cũng phải có câu trích tìm thấy trong tài liệu, nếu không thì bị loại.
2. Máy chỉ đề xuất. Người quyết định từng mục, và đề xuất mới không ghi đè mục đã có. Khi tài liệu nói khác mục đã có,
   máy gắn cờ cho người xem chứ không sửa mục.
3. Qua MCP, agent chỉ thấy bản đã chốt, và nhận "chưa có" thay vì một câu đoán.
4. Từ khoá agent tìm trượt hiện lại cho người duyệt.

Hệ thống được viết cho bối cảnh doanh nghiệp Việt Nam: tài liệu quy trình tiếng Việt, hệ thống cũ (ví dụ VB6) có tri
thức nghiệp vụ nằm trong tên bảng và tên cột, và người duyệt là người nghiệp vụ không dùng terminal.

## 2. Hệ thống

Ontology Studio là một ứng dụng FastAPI một tiến trình, lưu trạng thái bằng tệp JSON và YAML, giao diện là trang HTML
tĩnh, không dùng framework, có đóng kèm Cytoscape để vẽ sơ đồ. Hình 1 vẽ đường đi của một mục.

```mermaid
flowchart LR
  A["Tài liệu nghiệp vụ<br/>hoặc cấu trúc database"] --> B["LLM đề xuất mục mới,<br/>báo chỗ nói khác mục đã có;<br/>cả hai kèm câu trích"]
  B --> C{"So khớp chuỗi:<br/>câu trích có trong nguồn?"}
  C -- không --> X["Loại, ghi lý do"]
  C -- "có, mục mới" --> D["Hàng chờ duyệt"]
  C -- "có, chỗ nói khác" --> K["Cờ gắn vào mục đã có:<br/>phải ghi căn cứ mới duyệt được"]
  K --> E
  D -. "tuỳ chọn" .-> M["Máy chấm:<br/>đánh dấu mục đáng nghi"]
  M -.-> D
  D --> E["Người duyệt:<br/>đồng ý, sửa, bỏ"]
  E --> F["Chốt bản vN"]
  F --> G["onto-mcp:<br/>agent đọc bản chốt"]
  G -- "tìm trượt" --> H["Danh sách lỗ hổng"]
  H -- "người duyệt bổ sung tài liệu" --> A
```

*Hình 1. Vòng khép kín của Ontology Studio. LLM có mặt ở ô đề xuất và ô máy chấm; cả hai chỉ đưa thông tin cho người
duyệt. Ô quyết định là mã (so khớp chuỗi) và người.*

**Đề xuất.** Tài liệu (`.md`, `.txt`, `.pdf` có chữ, `.docx`) được đổi thành văn bản thuần và chia thành các khối khoảng
60.000 ký tự; văn bản cấu trúc database đi riêng, mỗi khối tối đa 40 dòng. Với mỗi khối, hệ thống gọi model một lần, yêu cầu tối đa 60 mục dạng JSON thuộc sáu loại: thực thể, thuộc
tính, quan hệ, trạng thái, luật nội bộ, quy định pháp luật. Mỗi mục có mã, tên, định nghĩa, câu trích, và một trong ba mức
chắc chắn: "chắc", "cần đối chiếu", "các nguồn nói khác nhau". Prompt kèm tối đa 200 mục đã có (mã, tên và 120 ký tự
đầu của định nghĩa) để model không đề xuất lại. Model được gọi không có công cụ và không nhớ lần gọi trước; nhà cung cấp
chọn bằng biến môi trường (Claude qua CLI, Claude API, hoặc một máy chủ kiểu OpenAI như DeepSeek hay model tự host).

**Kiểm câu trích.** Hàm `verify` loại một mục khi câu trích không tìm thấy trong tài liệu mà model nêu tên; nếu tên đó
không khớp tài liệu nào thì mọi tài liệu của lượt chạy được tìm. Phép tìm là so khớp chuỗi nguyên văn; nếu không thấy thì
so lại sau khi đưa chữ về dạng Unicode dựng sẵn (NFC), gộp khoảng trắng và đổi ngoặc kép cong, nháy đơn cong phải thành thẳng. Câu trích ngắn hơn 8 ký tự bị coi
là không thấy. Quan hệ có một đầu trỏ tới mã không tồn tại cũng bị loại. Mục bị loại hiện cho người dùng kèm lý do. Phép
kiểm này là một bảo đảm tất định về nguồn: nó không tốn lời gọi model và chạy lại cho cùng kết quả. Nó không kiểm phần
ngữ nghĩa; phần đó do người duyệt quyết định, có máy chấm hỗ trợ nếu bật.

**Chỗ nói khác mục đã có.** Một mục đã có thì model không được đề xuất lại, nên trước đây một phần tài liệu đọc sau nói
khác mục đó sẽ bị bỏ qua trong im lặng. Nay, hễ bộ đã có mục (tức từ khối thứ hai của ngay lượt đầu), prompt yêu cầu
model báo các chỗ như vậy trong một danh sách riêng, mỗi chỗ gồm mã của mục đã có, câu trích nguyên văn và ghi chú. Hàm
`verify_mau_thuan` áp cùng phép tìm câu trích: cờ có câu trích không tìm thấy, trỏ tới mã không có, hoặc trích lại chính
câu mà mục đang trích, bị loại. Cờ được lưu ngoài mục và không đổi trường nào của mục. Mục đang có cờ mở chỉ được đồng ý
hay sửa khi người duyệt ghi căn cứ; quyết định đó đóng cờ và ghi ai, lúc nào. Bỏ mục không đòi căn cứ và không đóng cờ,
và mục đang bị bỏ vẫn nhận cờ, nên mở lại rồi duyệt vẫn phải ghi căn cứ. Chạy lại không thêm cờ trùng câu trích với một
cờ đã có của cùng mục (cùng tệp, câu này nằm trong câu kia), kể cả cờ đã xử lý. Một mục mà câu trích chính là chỗ đã
bị báo nói khác, dù mục có trước hay có sau cờ, thì nhận một cờ trỏ về mục kia, để chỗ nói khác không vào được thành một
mục riêng ở mức "chắc"; cờ gắn theo cách này không sinh tiếp cờ khác.
Mục đã duyệt mà có cờ tới sau vẫn giữ trạng thái đã duyệt; màn hình chốt báo số mục như vậy, và bản chốt mang theo chỗ
nói khác, nên agent xem mục đó qua `xem_muc` nhận kèm một cảnh báo và câu trích của chỗ nói khác. Cảnh báo chỉ có
từ bản chốt sau khi cờ tới; phép so hai bản tính cảnh báo mới, hay cảnh báo đã hết, là một thay đổi chưa chốt, nên màn
hình báo agent chưa thấy bản mới nhất. Cờ chỉ trỏ được tới mục
của khối hay lượt trước; hai chỗ nói khác nhau trong cùng một khối thì model gắn mức "các nguồn nói khác nhau" cho mục.
Ý chuyển mâu thuẫn cho người thay vì để máy tự xử lý đã có ở Knowledge Pull Requests [19] và SAGE [20]; phần riêng ở đây
là cờ gắn vào mục đã có, câu trích của cờ qua cùng cổng so khớp, và mục không được duyệt nếu thiếu căn cứ.

**Máy chấm (tuỳ chọn).** Khi người dùng tích "Nhờ máy chấm đọc lại", sau bước đề xuất một model đọc lại các mục chờ
duyệt, 20 mục một lời gọi, cùng tài liệu nguồn (cả tệp nếu ngắn hơn 20.000 ký tự, nếu dài hơn thì 30 dòng mỗi phía quanh
câu trích). Model trả cho mỗi mục một nhận xét: định nghĩa có khớp tài liệu không, và vì sao. Máy chấm không loại mục và
không đổi trạng thái; nhận xét chỉ hiện trên thẻ của mục. Kết quả được ghi theo từng lời gọi. Nhận xét bị xoá khi người duyệt
sửa mục, và không được ghi cho mục bị sửa trong lúc máy chấm đang chạy. Model của bước này đặt riêng bằng `ONTO_CHAM_MODEL`, nên có thể dùng model rẻ hơn model đề xuất. Cách xếp tầng
này theo nguyên tắc Bąba và Chudziak [21] đề xuất (kiểm tất định trước, rồi bộ giải hình thức, rồi LLM, và người cho phần còn lại); ở đây không có tầng
bộ giải, mọi mục phải có một quyết định của người, và LLM không quyết định gì.

**Duyệt.** Mục qua được phép kiểm vào hàng chờ. Người duyệt có bốn thao tác: đồng ý, sửa (tên và định nghĩa; sửa xong
mục được tính là đã duyệt), bỏ, mở lại. Với mục ở mức "các nguồn nói khác nhau" hoặc mục đang có cờ mở, cả đồng ý lẫn
sửa đều bị từ chối nếu người duyệt chưa ghi căn cứ. Mỗi thao tác thêm một dòng lịch sử gồm người làm, thời điểm và giá
trị trước khi sửa. Có một nút đồng ý một lần mọi mục đang hiện trên màn hình; nút này bỏ qua các mục cần căn cứ, nên
những mục đó vẫn phải được xem từng cái. Hệ thống ghi lại ai duyệt mục nào, nhưng không ép người duyệt mở từng mục: trong
lượt chạy của kịch bản, 80 trên 83 mục của bản v2 được duyệt bằng nút này. Khi chạy đề xuất lại, mục nào trùng mã với mục đã có thì bị bỏ qua, kể cả khi mục cũ đã bị người bỏ.

**Giữ bản tài liệu theo lượt.** Mỗi lượt đề xuất giữ một bản chữ của từng tài liệu dưới tên là mã SHA-256 của nó, và
mỗi mục ghi mã đó trong nguồn; mã đi theo mục vào bản chốt. Khi tài liệu bị tải lại hoặc gỡ, hàm `kiem_lai` tìm lại câu
trích trong bản hiện tại, và thẻ của mục báo một trong ba tình trạng: tài liệu đã gỡ, câu trích không còn, câu trích đã
chuyển dòng; thẻ có đường mở bản chữ lúc đề xuất, cho người có quyền duyệt. `kiem_lai` chỉ cảnh báo, không đổi trạng thái của mục. Trong lúc đang
đề xuất, máy chủ từ chối tải lên, gỡ tài liệu và lưu cấu trúc database. Gắn câu trích với một bản nguồn ghim bằng mã băm đã có ở Warranted
Extraction [22] và ở bản lưu bất biến của [18]; phần thêm ở đây là kiểm lại câu trích với bản hiện tại.

**Chốt và phục vụ agent.** Người duyệt chốt các mục đã duyệt thành một bản đánh số (`v1`, `v2`...), so hai bản để xem
thêm, bớt, đổi gì, và tải YAML của từng bản. Máy chủ `onto-mcp` (stdio) có bốn công cụ: `danh_sach_bo`, `tim`, `xem_muc`,
`lien_quan`. Nó chỉ đọc các bản đã chốt. Khi không có kết quả, cả ba công cụ tra cứu trả danh sách rỗng kèm câu "Chưa có
trong ontology bản vN". `tim` bỏ dấu tiếng Việt, không phân biệt hoa thường, khớp theo đầu từ trên tên, mã và định nghĩa, và trả tối đa 10 mục;
nó không hiểu từ đồng nghĩa. `xem_muc` và `lien_quan` trả kèm tên tệp, số dòng và câu trích của mục.
Ngoài đường MCP, hệ thống còn ghi tệp `approved.yaml` chứa các mục đang ở trạng thái đã duyệt, kể cả chưa chốt (trừ quan
hệ có đầu chưa duyệt); agent đọc thẳng tệp này sẽ không được bảo vệ bởi bước chốt.

**Lỗ hổng quay về người duyệt.** Mỗi lời gọi `tim`, `xem_muc`, `lien_quan` mà máy chủ trả lời được từ một bản chốt được
ghi vào một tệp nhật ký. Màn hình của bộ hiện các từ khoá `tim` không ra kết quả trong 30 ngày gần nhất và vẫn còn trượt
trên bản mới nhất, tối đa 20 từ khoá. Người duyệt dùng danh sách này để biết cần bổ sung tài liệu nào.

**Từ cấu trúc database.** Khi tri thức nằm trong database, hệ thống đọc tên bảng, tên cột, kiểu, cờ khoá và chú thích từ
tệp `.sql`, `.csv`, `.json`, hoặc từ một database đang chạy qua một máy chủ MCP database. Với database đang chạy, hệ thống
chỉ gửi hai câu `SELECT` cố định trong mã nguồn tới các bảng hệ thống (một câu lấy cột, một câu lấy khoá ngoại); giao diện
web không nhận câu SQL nào. Cấu trúc được viết thành văn bản mỗi phần tử một dòng, ví dụ `CỘT tbl_KH.MaKH: int, khoá
chính`, rồi đi qua đúng đường đề xuất, kiểm câu trích và duyệt như tài liệu thường. Câu trích của một mục lấy từ cấu trúc
là một dòng như vậy. README của repo ghi cách đọc này đã được thử với DBHub 2.1.0 trên SQL Server 2022, PostgreSQL 16 và
MySQL 8.4 ngày 2026-11-30, dùng tài khoản đọc được metadata mà không đọc được bảng dữ liệu; chúng tôi không chạy lại phép
thử đó cho bài này.

**Triển khai.** Chế độ mặc định chạy trên máy cá nhân. Chế độ server cho nhiều người dùng với ba vai trò (xem, duyệt, quản
trị), đặt sau một proxy HTTPS. Bộ test có 456 test, trong đó 31 test cho ba bổ sung; ba lần chạy đầy đủ liên tiếp ngày 2026-12-01 đều qua cả 456. Các test dùng model giả.

## 3. Kịch bản trình diễn

Người xem đi một vòng trên một bộ tài liệu mẫu về dịch vụ kê khai thuế cho hộ kinh doanh, là bối cảnh hệ thống được viết
ra để phục vụ. Bộ mẫu do chúng tôi tự soạn cho một công ty giả định (ba tài liệu quy trình và một tệp `.sql`, khoảng
9.000 ký tự), nằm ở `tai-lieu-mau/`; số liệu pháp lý trong đó là minh hoạ. Hai tài liệu trong bộ cố ý ghi hạn gửi hoá đơn
khác nhau (ngày 5 và ngày 10).

Các con số dưới đây lấy từ một lượt đi hết chín bước ngày 2026-12-01 (script `experiments/tn8_kich_ban.py`, kết quả thô
ở `experiments/ket-qua/tn8_kich_ban.json`). Mọi thao tác trên bộ đi qua API của ứng dụng đang chạy, là đường các nút
trên giao diện gọi; bước 8 dùng một agent thật nối với `onto-mcp`. Ứng dụng gọi `claude` CLI với model mặc định cho bước
đề xuất và `haiku` cho máy chấm; các lời gọi CLI khác trong cùng ngày ghi model tương ứng là `claude-fable-5-2` và
`claude-haiku-5-5`. Đây là một lượt, chạy trên commit `2e26906`; hai commit sau đó chỉ đổi cách hệ thống tự gắn cờ (xem bước 6 và mục
5). Đầu ra của model đổi theo lượt, nên buổi trình diễn mở workspace đã lưu ngay sau bước 2
(`experiments/workspaces/demo-sau-buoc-2`) và chỉ chạy lại bước đề xuất nếu còn thời gian.

1. **Tạo bộ và tải tài liệu.** Tạo bộ "thue", tải ba tệp quy trình, rồi đọc tệp `.sql` của hệ thống cũ: ứng dụng liệt kê
   6 bảng, người xem chọn và lưu (Hình 2).
2. **Đề xuất, có máy chấm.** Tích "Nhờ máy chấm đọc lại" rồi bấm "Đề xuất ontology". Lượt chạy đọc 4 khối (hai khối tài
   liệu, hai khối cấu trúc database) và mất khoảng 15 phút khi máy đang chạy việc khác; một lượt trước đó mất khoảng 7
   phút. Kết quả: 146 mục; không mục nào bị loại; 5 cờ; máy chấm xem 146 mục và nghi ngờ 1.
3. **Mục có tài liệu khác nói khác.** Mở mục "Hạn gửi hoá đơn" (Hình 3). Thẻ hiện câu trích gốc từ
   `chinh-sach-noi-bo.md` và, trong khung đỏ, câu "chậm nhất vào ngày 5" từ `quy-trinh-lap-to-khai.md`. Trên giao diện
   nút Đồng ý bị khoá tới khi ghi căn cứ; gọi thẳng API khi chưa có căn cứ thì bị từ chối. Ghi căn cứ rồi đồng ý thì cờ
   đóng. Thử Bỏ rồi Mở lại mục "Tạm ngưng", một mục có cờ khác: đồng ý vẫn bị từ chối. Trong 5 cờ, 3 cờ do model báo (chỗ
   chúng tôi cài, và hai chỗ lệch không cố ý về "Tạm ngưng" và "Tờ khai bổ sung"); 2 cờ còn lại do hệ thống tự gắn cho
   hai mục mới trích đúng câu đã bị báo nói khác.
4. **Mục lấy từ cấu trúc database.** Mở mục "Nhân viên" (Hình 4): câu trích là dòng `BẢNG tbl_NV (bảng, 4 cột)` của tệp
   cấu trúc, và mục đi qua cùng hàng chờ duyệt. Lượt chạy có 39 mục lấy từ tệp cấu trúc.
5. **Mục máy chấm nghi ngờ.** Mở mục "Tờ khai" (Hình 5). Máy chấm chỉ ra định nghĩa nói tờ khai được nộp cho hộ kinh
   doanh, trong khi câu trích chỉ nói công ty lưu các tờ khai đã nộp. Người xem sửa định nghĩa, và nhận xét của máy chấm
   biến mất vì nó nói về chữ cũ.
6. **Duyệt và chạy lại.** Đồng ý mục "Nhân viên", bỏ một mục, rồi bấm "Duyệt tất cả" trên 28 thực thể: 26 mục được
   duyệt, 2 mục cần căn cứ bị bỏ qua. Bấm đề xuất lần hai: không mục cũ nào đổi và cờ đã xử lý vẫn đóng; lần này thêm 57
   mục mới và 2 cờ. Một trong hai cờ là cờ sinh tiếp từ một cờ hệ thống tự gắn; mã hiện tại không còn sinh cờ như vậy. Người xem thấy cả điều hệ thống giữ được lẫn giới hạn nêu ở mục 5: model đề xuất thêm nhiều mục ở
   mỗi lần chạy, trong đó có mục trùng nghĩa với mục đã có.
7. **Chốt.** Chốt bản `v1` (29 mục), duyệt thêm 54 mục, chốt `v2` (83 mục), xem khác nhau giữa hai bản: thêm 54, bớt 0.
8. **Agent và lỗ hổng.** Một agent nối với `onto-mcp` được hỏi hai câu. Câu "Chủ hộ phải gửi hoá đơn của kỳ chậm nhất
   vào ngày nào?": agent trả lời ngày 10, kèm câu trích, tên tệp, số dòng, số bản và căn cứ người duyệt đã ghi. Câu "Gói
   Trọn gói có giá bao nhiêu tiền một kỳ khai?": agent trả lời ontology bản v2 chưa có mức giá này và nêu các mục gần
   nhất nó tìm được. Quay lại màn hình chốt: từ khoá "Trọn gói" hiện trong danh sách "Câu agent hỏi mà chưa có" (Hình 6).
9. **Tài liệu đổi.** Tải lại `chinh-sach-noi-bo.md` sau khi xoá câu về hạn gửi hoá đơn. Bốn mục trích câu đó báo "câu
   trích không còn trong bản hiện tại" (Hình 7); đường "mở bản đó" trả về bản lúc đề xuất, còn nguyên câu đã xoá.

**Khi nào cổng câu trích chặn mục.** Với các model của Claude nó chưa chặn mục nào: 1.249 đề xuất qua mười lượt trên bộ
mẫu không có câu trích sai: tám lượt bằng model mặc định trên tài liệu Markdown, một lượt bằng `haiku` trên Markdown, và
một lượt bằng `haiku` trên bản PDF hai cột của chính các tài liệu đó.
Với một model nhỏ chạy trên máy (`qwen2.5:3b` qua Ollama, cửa sổ ngữ cảnh 16.384 token, nhiệt độ 0, gọi bằng đúng đường
"máy chủ kiểu OpenAI" của ứng dụng, có ép đầu ra JSON) thì khác hẳn. Một lượt qua ứng dụng: 6 mục được nhận, 25 mục bị loại, trong đó 24 mục vì câu trích (18 câu không có ở tài
liệu nào, 6 câu có thật nhưng nằm ở tài liệu khác với tài liệu model nêu) và 1 quan hệ trỏ tới mã không có (Hình 8). Một
lượt khác gọi thẳng hàm: 4 mục được nhận, 29 mục bị loại vì câu trích không có ở tài liệu nào, 72 mục bị loại vì trùng mã
trong cùng câu trả lời. Buổi trình diễn có thể chạy lượt này tại chỗ để người xem thấy luật số 1 hoạt động. Điều đọc được từ hai lượt này: với
model mạnh trên tài liệu sạch, cổng câu trích là một bảo đảm ít khi phải dùng tới; với model nhỏ, nó chặn phần lớn đầu
ra. Chúng tôi chưa xem các mục model nhỏ được nhận có dùng được không: lượt qua ứng dụng chỉ còn 6 mục, đều là thực thể,
có mục đặt tên và phân loại sai, so với khoảng 146 mục của model mặc định. Cổng này vì vậy chặn được câu trích bịa của
model nhỏ, chưa đủ để nói model nhỏ dùng được.

![Màn hình Tài liệu: bốn tệp nguồn, kết quả lượt đề xuất, ô chọn máy chấm](hinh/hinh-2-tai-lieu.png)

*Hình 2. Màn hình tài liệu của bộ mẫu sau bước 2.*

![Thẻ mục Hạn gửi hoá đơn với cờ mâu thuẫn](hinh/hinh-3-co-mau-thuan.png)

*Hình 3. Một mục có tài liệu khác nói khác. Khung đỏ hiện câu trích của chỗ nói khác; ô căn cứ là bắt buộc.*

![Thẻ mục Nhân viên, lấy từ cấu trúc database](hinh/hinh-4-muc-tu-sql.png)

*Hình 4. Một mục lấy từ cấu trúc database; câu trích là một dòng của tệp cấu trúc.*

![Thẻ mục Tờ khai với nhận xét của máy chấm](hinh/hinh-5-may-cham.png)

*Hình 5. Nhận xét của máy chấm trên một mục có câu trích thật nhưng định nghĩa nói quá tài liệu.*

![Màn hình chốt: hai bản đã chốt và danh sách câu agent hỏi mà chưa có](hinh/hinh-6-chot-va-lo-hong.png)

*Hình 6. Màn hình chốt sau bước 8: bản v1 và v2, và từ khoá agent vừa tìm trượt.*

![Thẻ mục báo câu trích không còn trong bản tài liệu hiện tại](hinh/hinh-7-tai-lieu-doi.png)

*Hình 7. Sau khi tài liệu bị tải lại, mục báo câu trích không còn và cho mở bản lúc đề xuất.*

![Danh sách 25 mục bị loại kèm lý do, lượt chạy bằng model nhỏ](hinh/hinh-8-muc-bi-loai.png)

*Hình 8. Danh sách mục bị loại sau một lượt đề xuất bằng model nhỏ chạy trên máy.*

## 4. Công trình liên quan

Bảng 1 so Ontology Studio với các công trình và hệ thống gần nhất chúng tôi tìm được. Mức đọc khác nhau theo dòng: AEVS
[3], Plant Memory [14], LMKG [17] đọc toàn văn; "Every Edge Needs a Quote" [18] và EvoOntology [5] đọc phần chính; NVIDIA Auto Ontology [15]
và Colrows [16] là tài liệu sản phẩm, không phải paper (Colrows: tám trang tài liệu); các dòng còn lại chỉ đọc tóm tắt. Ô "không rõ" nghĩa là phần
chúng tôi đọc không nêu, không phải công trình đó không làm.

*Bảng 1. So sánh theo bảy khía cạnh của vòng.*

| Công trình | Đầu vào | Nguồn cho từng phần tử | Cách kiểm đầu ra của LLM | Người quyết định từng mục | Bản chốt bất biến | Phục vụ agent | Lỗ hổng từ câu agent tìm trượt |
|---|---|---|---|---|---|---|---|
| RIGOR [1] | Schema quan hệ và tài liệu đi kèm | Có | LLM chấm | Không; tóm tắt nêu ít cần người can thiệp | Không rõ | Không rõ | Không rõ |
| GrOIL [2] | Tài liệu | Có, trỏ về đoạn nguồn | Không rõ | Người có thể tinh chỉnh sau | Không rõ | Không rõ | Không rõ |
| AEVS [3] | Văn bản, rút bộ ba cho knowledge graph | Có, vị trí ký tự | LLM tìm anchor trước, mã kiểm vị trí; bộ ba được so khớp tất định về anchor, không khớp thì LLM xét | Không | Không nêu | Không; pipeline dừng ở knowledge graph | Không |
| Yang và cộng sự [4] | Ontology có sẵn | Không rõ | Không rõ | Có: đồng ý, sửa, bỏ | Không rõ | Không rõ | Không rõ |
| EvoOntology [5] | Dữ liệu và lịch sử dùng của agent | Có, nút chứng cứ | Kiểm tự động theo cặp trước khi nhận một thay đổi | Không; ontology tự sửa | Có phiên bản | Có, qua MCP | Dùng vết chạy của agent để tự sửa, không qua người |
| UniDataAgent [6] | Dữ liệu doanh nghiệp | Không rõ | Không rõ | Chuyên gia duyệt chọn lọc | Có phiên bản | Có | Không rõ |
| Plant Memory [14] | Phiếu công việc bảo trì xuất từ SAP | Có, đoạn chứng cứ và trường nguồn cho từng fact | Luật đọc trước; LLM là bộ đọc thứ hai, lệch thì giữ giá trị của luật | Có: xác nhận, sửa, bỏ; giữ quyết định khi dựng lại nếu giá trị không đổi | Không; bài ghi thay đổi chưa có phiên bản | Có, qua MCP; phục vụ cả fact chưa duyệt, có ghi là chưa duyệt | Không; câu hỏi lỗ hổng sinh từ mẫu trong dữ liệu |
| NVIDIA Auto Ontology [15] | Schema, metadata, lịch sử truy vấn, có lấy mẫu giá trị | Trỏ về bảng và cột | Chỉ giữ liên kết suy ra khi dữ liệu xác nhận | Chuyên gia chứng nhận từng phần tử; phần đã sửa được giữ khi biên dịch lại | Không rõ | Có, qua MCP chỉ đọc; phần chưa chứng nhận vẫn được phục vụ; có công cụ kiểm câu hỏi trả lời được không | Không rõ |
| Colrows [16] | Schema, hồ sơ cột, lịch sử truy vấn, và tài liệu | Không rõ cho mục của lớp ngữ nghĩa | Người duyệt và bộ kiểm hợp lệ; riêng tính năng hỏi tài liệu kiểm câu trích nguyên văn bằng mã | Có: đồng ý, bỏ, sửa; có hàng "Definition conflict" | Có phiên bản, thay đổi không ghi đè | Có, qua MCP; chỉ phần đã duyệt | Có: hàng "Agent semantic gap" |
| LMKG [17] | Văn bản | Có, câu trích và vị trí ký tự | So khớp tất định; không khớp thì để trống vị trí; LLM tự rà, loại mục thiếu căn cứ và thêm mục còn thiếu | Không | Không nêu | Không | Không |
| Every Edge Needs a Quote [18] | Trang web | Có, câu trích nguyên văn và URL | So khớp chuỗi, rồi năm lời gọi LLM bỏ phiếu | Không có trong pipeline | Không rõ | Không | Không |
| **Ontology Studio** | Tài liệu và cấu trúc database | Có, câu trích, số dòng, mã băm của tài liệu | So khớp chuỗi và các kiểm cấu trúc (loại, mã trùng, quan hệ treo) quyết định nhận hay loại; máy chấm LLM tuỳ chọn, chỉ gắn nhãn | Có; quyết định giữ qua các lần chạy lại; chỗ nói khác thành cờ | Có | Có, qua MCP, chỉ bản đã chốt, trượt thì báo "chưa có" | Có |

Từng thành phần của vòng đã có ở nơi khác. Kiểm câu trích bằng so khớp tất định có ở AEVS [3], LMKG [17] và "Every Edge
Needs a Quote" [18]; cả ba đặt một LLM sau phép so khớp để quyết định giữ hay loại, còn ở đây quyết định đó thuộc về
người. Hàng chờ duyệt có giữ quyết định qua các lần chạy lại có ở Plant Memory [14], paper gần nhất về hình dạng: nó
cũng phục vụ agent qua MCP, cũng đặt câu hỏi lỗ hổng cho người, và có một LLM làm bộ đọc thứ hai không ghi đè. Giao diện
đồng ý, sửa, bỏ có ở Yang và cộng sự [4].

Hệ thống gần nhất về tổng thể là Colrows [16], một sản phẩm thương mại mã đóng không có paper. Theo tài liệu của nó,
Colrows đọc schema và tài liệu rồi đề xuất thuật ngữ cho người duyệt, giữ phiên bản, phục vụ agent qua MCP, mở yêu cầu
khi agent tìm trượt và khi hai định nghĩa lệch nhau, và trong tính năng hỏi tài liệu thì kiểm bằng mã rằng mỗi câu trích
là chuỗi con nguyên văn của nguồn. Vì vậy chúng tôi không coi các chặng đó là điểm mới.

Phần của Ontology Studio còn khác các hệ thống trên, và kiểm được:

- So với các paper: không mục nào tới agent nếu chưa qua cả phép kiểm câu trích lẫn một quyết định có ghi lại của người,
  và agent chỉ đọc bản chốt đánh số. Plant Memory phục vụ cả fact chưa duyệt và ghi rõ chưa có phiên bản; Auto Ontology
  phục vụ cả phần chưa chứng nhận.
- So với Colrows: mã nguồn mở và chạy được trên một máy cá nhân; câu trích kiểm bằng mã là điều kiện để một mục ontology
  được nhận, cho cả mục lấy từ tài liệu lẫn mục lấy từ metadata của schema (tài liệu của Colrows nêu phép kiểm đó cho câu
  trả lời, không nêu cho mục của lớp ngữ nghĩa); mỗi mục mang mã băm của bản tài liệu nó được rút ra.

Các công trình khác làm một phần của vòng: OntoKGen [7] cho người điều khiển quá trình sinh ontology qua giao diện;
DRAGON-AI [8] để người phụ trách ontology dẫn quá trình sinh trong ngành y sinh; De Jure [9] rút luật từ văn bản quy định
và dùng LLM chấm theo 19 chiều; LLMs4SchemaDiscovery [10] có người trong vòng lặp cho khoa học vật liệu; Talukder và cộng
sự [11] sinh ontology từ hợp đồng bảo hiểm bằng nhiều agent và để một nhóm LLM chấm. Về tiếng Việt, ViLO [12] là ontology
lõi cho văn bản pháp luật do chuyên gia dựng, còn Vietnamese Legal Ontology [13] dựng một knowledge graph pháp luật từ dữ
liệu mở và ghi nguồn cho từng nút và cạnh. Cả hai lấy văn bản pháp luật làm đầu vào; Ontology Studio lấy tài liệu quy
trình nội bộ và cấu trúc database của một doanh nghiệp.

## 5. Giới hạn và việc tiếp theo

**Câu trích có thật chưa chắc mục đã đúng.** Phép so khớp chuỗi chỉ bảo đảm câu trích tồn tại trong tài liệu. Trong một
bản thử cài lỗi trên bộ mẫu (200 mục, 40 mục mỗi lớp, nhãn do cách tạo), nó loại 40/40 mục có câu trích bịa, không loại
mục nào trong 80 mục có câu trích thật nhưng nội dung sai, và loại nhầm 40/40 mục đúng có câu trích bị diễn đạt lại. Một
LLM chấm loại được cả ba lớp lỗi và loại nhầm 0 tới 1 mục trên 80. Vì vậy hệ thống giao phần ngữ nghĩa cho người duyệt
và thêm máy chấm làm bước hỗ trợ. Ngưỡng 8 ký tự cũng thấp, và khi model nêu sai tên tài liệu thì mọi tài liệu của lượt
được tìm, nên một câu trích ngắn có thể khớp ở chỗ không liên quan.

**Cờ mâu thuẫn phụ thuộc model và thứ tự đọc.** Cờ chỉ có khi model nhận ra chỗ nói khác, và model chỉ thấy 120 ký tự
đầu của định nghĩa của tối đa 200 mục đã có; mục ngoài 200 mục đó không bao giờ nhận cờ, và bộ mẫu đã vượt con số này
sau hai lần đề xuất (203 mục). Cờ chỉ trỏ tới mục của khối trước, nên kết quả phụ thuộc thứ tự tên tệp: trong bộ mẫu,
hai tài liệu ghi hạn khác nhau rơi vào hai khối chỉ vì tệp cấu trúc database đứng giữa chúng. Ba lượt chạy bằng model mặc định cho 3, 5 và
3 cờ do model báo; chúng tôi chưa đo tỉ lệ bắt được và tỉ lệ báo nhầm. Cờ do hệ thống tự gắn dựa trên việc hai câu trích
chứa nhau, nên nó gắn cả cho mục trích cùng câu nhưng nói về điều khác; trong lượt chạy của kịch bản, một cờ như vậy còn
sinh tiếp một cờ nữa ở lần đề xuất thứ hai, và chúng tôi đã tắt việc sinh tiếp này sau lượt chạy. Cũng trong lượt đó,
một mục có trước cờ và nêu đúng điều đang bị báo nói khác đã được duyệt hàng loạt mà không có căn cứ; mã hiện tại gắn cờ
cho cả mục có trước, nhưng chưa được chạy lại với model thật. Một quyết định đóng mọi
cờ đang mở của mục, kể cả cờ vừa tới trong lúc người duyệt đang xem. Sau khi người duyệt sửa định nghĩa theo tài liệu
kia, mục vẫn trích câu cũ làm nguồn, vì nguồn của mục không sửa được. Agent chỉ thấy cảnh báo ở `xem_muc`; `tim`,
`lien_quan` và tệp YAML không mang cảnh báo. Phép so trùng theo câu trích chứa nhau có hai sai số đã biết: một chỗ nói
khác mới mà câu trích bao trùm câu trích của một cờ đã xử lý thì bị bỏ qua và không được báo ở đâu; hai câu trích lệch
nhau của cùng một câu mà không câu nào chứa câu nào thì thành hai cờ. Căn cứ là bất kỳ chữ nào không rỗng; hệ thống không
kiểm nội dung của nó.

**Máy chấm chỉ là ý kiến thứ hai.** Nó có thể sai theo cả hai hướng; Bąba và Chudziak [21] đo được một LLM phản đối nhầm
khoảng một phần mười đầu ra đúng trong bài toán của họ. Trong bản thử của chúng tôi nó cùng họ model với model đề xuất.
Với tài liệu dài nó chỉ thấy vùng quanh câu trích, và phần ngữ cảnh đó không có giới hạn ký tự.

**Giữ bản tài liệu.** Khi tài liệu đổi, hệ thống chỉ cảnh báo: mục đã duyệt vẫn chốt được, và bản chốt cũ vẫn phục vụ
mục đó. Mã băm nằm trong tệp JSON của bản chốt, không có trong YAML và không tới agent. Gỡ tài liệu không xoá bản đã giữ;
một tệp tải nhầm có dữ liệu cá nhân phải được xoá tay khỏi thư mục giữ. Người có quyền duyệt mở được bản đã giữ của cả
tài liệu đã gỡ.

**Người duyệt làm được ít thao tác.** Chỉ sửa được tên và định nghĩa. Không thêm mục bằng tay, không gộp hai mục trùng
nghĩa, không sửa hai đầu của quan hệ. Vì vậy một lỗ hổng chỉ lấp được bằng cách bổ sung tài liệu rồi đề xuất lại.

**Trùng lặp xét theo mã.** Hai mục cùng nghĩa nhưng khác mã sẽ cùng tồn tại; trong lượt chạy của kịch bản, lần đề xuất
thứ hai thêm 57 mục, trong đó có mục trùng nghĩa với mục đã có. Một mục mới khác nghĩa nhưng trùng mã với mục cũ sẽ bị
bỏ qua.

**Quy mô và định dạng.** Mỗi lần gọi model chỉ thấy một khối. Một tệp cấu trúc database đứng giữa theo thứ tự tên sẽ
tách các tài liệu trước và sau nó thành hai khối dù chúng ngắn. Ứng dụng chỉ chạy đúng với một tiến trình vì khoá ghi
nằm trong bộ nhớ. Đầu ra là một danh sách mục thuộc sáu loại và các quan hệ có nhãn, ở dạng YAML riêng: không có phân
cấp lớp, tiên đề hay kiểm nhất quán, và chưa xuất OWL. Theo nghĩa của cộng đồng web ngữ nghĩa, đây là một ontology nhẹ.

**Dữ liệu gửi ra ngoài.** Tài liệu và cấu trúc database được gửi nguyên văn tới nhà cung cấp model đã chọn. Văn bản
trong tài liệu có thể chứa câu chỉ dẫn nhằm vào model; hệ thống không lọc chúng, và chỉ có phép kiểm câu trích cùng
người duyệt đứng sau.

**Chưa có đánh giá với tài liệu và người dùng thật.** Các con số trong bài lấy từ bộ tài liệu tự soạn và từng lượt chạy
đơn lẻ. Trong một bản thử trước khi có cờ mâu thuẫn, chúng tôi tự động đồng ý mọi mục đề xuất, chốt, rồi cho một agent
trả lời 32 câu có đáp án qua MCP: 29 câu đúng, 1 câu sai, 2 câu từ chối nhầm, so với 30 câu đúng, 0 câu sai, 2 câu từ chối nhầm của một agent dùng RAG, ở
chi phí hơn gấp đôi. Câu sai là hạn gửi hoá đơn, chỗ mà cờ mâu thuẫn nay đưa ra cho người duyệt; chúng tôi chưa chạy lại 32 câu sau thay
đổi này. Bộ tài liệu nhỏ là trường hợp
thuận lợi cho RAG. Ba phép đo còn thiếu là việc tiếp theo: người duyệt tốn bao nhiêu công cho mỗi mục, agent dùng bản
đã có người duyệt có sai ít hơn không, và bao nhiêu lỗ hổng được lấp sau mỗi lần chốt.

## Tài liệu tham khảo

Thông tin thư mục và mô tả lấy từ nguồn đã mở ngày 2026-12-01. Đọc toàn văn: [3], [14], [17]; đọc phần chính: [5], [18],
[19], [20], [21]; tài liệu sản phẩm: [15], [16]; các bài còn lại, gồm [22], chỉ đọc trang tóm tắt.

1. Fathallah N., Nayyeri M., Yogi A. A., Thapa R. B., Tautenhahn H.-M., Schnurpel A., Staab S. *Retrieval-Augmented
   Generation of Ontologies from Relational Databases* (RIGOR). arXiv:2506.01232. Trang arXiv ghi bài được nhận ở ISWC 2026.
2. Mridul M. A., Talukder A., Seneviratne O. *GrOIL: Graph-Grounded Domain Ontology Induction with Constrained LLM
   Mediation.* arXiv:2608.22135, 2026.
3. Yang Y., Chen G., He B., Zhao Y. *Grounded Knowledge Graph Extraction via LLMs: An Anchor-Constrained Framework with
   Provenance Tracking* (AEVS). Computers 15(3), 178, 2026.
4. Yang Y., Min S., Cai A., Wang X., Nishtha A., Sun S., YeckehZaare I., Malone T. W. *Human-AI Collaborative Ontology
   Editing: An LLM-Assisted Dashboard for Improving an Ontology of Work Activities.* Collective Intelligence Conference
   (CI '26), 2026, poster 2 trang.
5. Chong M., Zhang S., Fan J., Du X. *EvoOntology: A Self-Evolving Ontology Layer for Data Agents.* arXiv:2609.15779, 2026.
6. Duan Y. và 7 tác giả khác. *UniDataAgent: An Ontology-Grounded Agent for Enterprise Question-to-Report Automation.*
   arXiv:2609.27257, 2026.
7. Abolhasani M. S., Pan R. *Leveraging LLM for Automated Ontology Extraction and Knowledge Graph Generation* (OntoKGen).
   arXiv:2412.00608, 2024.
8. Toro S. và 29 tác giả khác. *Dynamic Retrieval Augmented Generation of Ontologies using Artificial Intelligence
   (DRAGON-AI).* arXiv:2312.10904; DOI 10.1186/s13326-024-00320-3.
9. Guliani K. và 5 tác giả khác. *De Jure: Iterative LLM Self-Refinement for Structured Extraction of Regulatory Rules.*
   arXiv:2604.02276, 2026.
10. Sadruddin S. và 9 tác giả khác. *LLMs4SchemaDiscovery: A Human-in-the-Loop Workflow for Scientific Schema Mining with
    Large Language Models.* ESWC 2025, Resource track; arXiv:2504.00752.
11. Talukder A., Mridul M. A., Seneviratne O. *Towards Automated Ontology Generation from Unstructured Text: A Multi-Agent
    LLM Approach.* LLMS4KGOE @ ESWC 2026; arXiv:2604.23090.
12. Nguyen M. D., Nguyen-Thi G. H., Nguyen-Dinh C. H. *ViLO: A Core Ontology of Vietnamese Legal Documents.* Vietnam
    Journal of Computer Science 9(3), 297–312, 2022. DOI 10.1142/S2196888822500178.
13. Bui K.-H. N., Tran Minh Q. *Vietnamese Legal Ontology: Every legal answer, traced to the article that grounds it.*
    arXiv:2611.11426, 2026.
14. Raj A. *Plant Memory: Technical Language Processing and a Verified Maintenance Ontology for Agent-Accessible Failure
    Knowledge from SAP PM Work Orders.* arXiv:2610.19131, 2026.
15. NVIDIA. *Auto Ontology.* Kho mã và tài liệu, https://github.com/NVIDIA/auto-ontology, đọc ngày 2026-12-01.
16. Colrows. *Colrows Docs* (các trang Concepts, Review & Curation, Document Sources, Ask Your Documents, MCP). Tài liệu
    sản phẩm, https://colrows.com/docs/saas/index.html, đọc ngày 2026-12-01.
17. Pappacoda G., Torroni P. *LMKG: a flexible method for ontology-aware Knowledge Graph Extraction from text.* Proceedings
    of the 11th Workshop on Automated Knowledge Base Construction (AKBC 2026), 334–342. DOI 10.18653/2026.akbc-1.23.
18. Duran J. F., Tobler A., Vallières M. *Every Edge Needs a Quote: Building a Quote-Grounded Knowledge Graph of Healthcare
    Software Adoption with Language-Model Agents.* arXiv:2610.32781, 2026.
19. Martin A., Van Durme B. *Knowledge Pull Requests for Continual Document Authoring.* arXiv:2609.26634, 2026.
20. Sediqin M., Dalmia S., Thoppanahalli S., Kovvuri S. K. R., Mukherji A. *SAGE: Governed Artifact Generation from
    Enterprise Guidelines.* arXiv:2609.17775, 2026.
21. Bąba J., Chudziak J. A. *On the LLM Verification for Argument Graph Generation.* arXiv:2610.27361, 2026. Trang arXiv
    ghi bài được nhận ở workshop GaLM, CIKM 2026.
22. Rosing J. H. *Warranted Extraction: A Verification Architecture for Machine-Read Coverage.* Technical Disclosure
    Commons, Defensive Publications Series, 11564, 2026. Bản công bố phòng vệ, không qua bình duyệt.
