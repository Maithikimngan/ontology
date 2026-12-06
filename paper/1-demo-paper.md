# VerbaOnto: ontology cho AI agent mà mỗi quyết định của người gắn với một câu trích, và chỉ mở lại khi câu đó đổi hoặc bị tài liệu khác nói ngược

**Mai Thị Kim Ngân**
Quantum – AI – Cybersecurity Institute (QACI), FPT Corporation, Thành phố Hồ Chí Minh, Việt Nam
maithikimngan88@gmail.com

Bản thảo demo paper, tiếng Việt. Mục 2 mô tả mã của `github.com/Maithikimngan/ontology` ở commit `65def14`, đã có trên
nhánh `main` (giấy phép MIT). Các con số không cùng chạy trên commit này: bản thử cài lỗi và bản thử 32 câu chạy trên
`db0e599` (ghi trong `paper/experiments/README.md`), kịch bản ở mục 3 chạy trên `2e26906`. Ảnh giao diện chụp
trước khi đổi tên nên còn tên cũ. `[Repo trên GitHub đang để riêng tư; cần chuyển sang công khai trước khi nộp, rồi xoá ghi chú này.]`

## Tóm tắt

VerbaOnto (tên cũ: Ontology Studio) là một ứng dụng web có mã nguồn công khai, giúp người nghiệp vụ dựng ontology cho AI
agent từ tài liệu tiếng Việt và từ cấu trúc database cũ. Hệ thống được dựng quanh một vòng quản trị: máy đề xuất, người
quyết định, agent chỉ đọc bản đã chốt, và chỗ agent tìm không ra quay lại cho người. Một mô hình ngôn ngữ lớn (LLM) đề
xuất thực thể, thuộc tính, quan hệ, trạng thái, luật nội bộ và quy định pháp luật; mỗi mục phải kèm một câu trích nguyên
văn. Mã của hệ thống tìm câu trích đó trong tài liệu bằng so khớp chuỗi và loại mọi mục không tìm thấy; phép kiểm này tất
định và không tốn lời gọi model. Mục qua được phép kiểm chỉ tới agent khi có một quyết định ghi lại của người: đồng ý, sửa
hoặc bỏ, kèm ai làm và lúc nào. Người duyệt có thể đồng ý nhiều mục một lần, trừ các mục cần căn cứ, và các lần đề xuất
sau không ghi đè quyết định đã có. Khi một phần tài liệu đọc sau nói khác
một mục đã có, hệ thống gắn cho mục đó một cờ kèm câu trích, và mục chỉ được duyệt khi người duyệt ghi căn cứ. Một bước tuỳ chọn cho một model
thứ hai đọc lại các mục chờ duyệt và đánh dấu mục đáng nghi cho người duyệt, không loại mục nào. Agent đọc ontology qua
một máy chủ Model Context Protocol (MCP) chỉ trả các bản đã chốt, và nhận câu "chưa có" khi ontology không có câu trả
lời. Các từ khoá agent tìm mà không ra kết quả được đưa lại cho người duyệt như danh sách lỗ hổng. Từng chặng của vòng này đã có ở nơi khác, nhất là ở
một sản phẩm thương mại mã đóng (Colrows), và bài nêu rõ chỗ giống. Phần khác mà bài đặt làm đóng góp là cách quyết định
của người được giữ khi tài liệu thay đổi và mâu thuẫn nhau. Mỗi mục ghim mã băm SHA-256 của tài liệu nó trích; khi tài
liệu đổi, hệ thống so bản cũ với bản mới theo dòng và tìm lại từng câu trích, mở lại đúng các mục đã duyệt có câu trích bị đổi hay xoá, giữ mọi
quyết định khác, và chỉ đề xuất mục mới từ vùng đổi. Trên một bản thử ba chỗ sửa, nó tìm đúng 3/3 mục cần duyệt lại,
không thừa, qua ba lượt, trong khi đề xuất lại cả tài liệu sinh thêm 1–7 mục từ đoạn không đổi mà người duyệt phải xem
lại. Khi hai tài liệu nói khác nhau, mục bị gắn cờ và chỉ được duyệt khi người duyệt ghi căn cứ; trên 15 mâu thuẫn cài
sẵn, cách chọn mục theo liên quan cộng một lượt rà toàn ontology bắt được 0,82 (so với 0,47 của cách cũ), không báo
nhầm câu nhiễu nào. Với một model 7B chạy trên máy, cổng câu trích chặn các mục không có căn cứ (15 mục, khoảng 4 khái niệm khác nhau) và loại nhầm 4, còn 9
trong 22 mục qua cổng vẫn sai ý, là phần người duyệt phải bắt (nhãn do một LLM gán, một lượt). Trong các hệ thống chúng tôi đọc, chưa hệ thống nào nêu việc mở lại theo câu trích như vậy. Hệ thống
mới được chạy trên một bộ tài liệu tự soạn; người duyệt trong thí nghiệm agent là người duyệt giả lập (một LLM), nên bài
chưa cho thấy người duyệt thật làm agent trả lời tốt hơn.

## 1. Giới thiệu

Agent dùng LLM trả lời sai về nghiệp vụ thường vì thiếu ngữ cảnh: nó không biết trong nghiệp vụ có những đối tượng nào,
chúng nối với nhau ra sao, và luật nào áp lên chúng. Ontology là một cách ghi ngữ cảnh đó. Dựng ontology bằng tay tốn công
chuyên gia, nên nhiều công trình gần đây để LLM sinh ontology từ tài liệu hoặc từ schema database [1, 2, 5, 7, 11].

Giao một ontology do LLM sinh cho agent chạy trong sản phẩm thật vấp ba câu hỏi. Mục này lấy từ đâu trong tài liệu? Ai
chịu trách nhiệm rằng nó đúng? Agent đang đọc bản đã được duyệt hay bản đang sửa dở? Các công trình hiện có trả lời từng
câu riêng lẻ: ghi nguồn cho từng phần tử [1, 2, 3, 17, 18], cho người đồng ý hay bỏ từng đề xuất [4, 14, 16], hoặc phục
vụ ontology cho agent qua MCP [5, 14, 15, 16].

VerbaOnto trả lời cả ba trong một ứng dụng, bằng bốn luật do mã giữ:

1. Mục nào cũng phải có câu trích tìm thấy trong tài liệu, nếu không thì bị loại.
2. Máy chỉ đề xuất. Mỗi mục cần một quyết định ghi lại của người, và đề xuất mới không ghi đè mục đã có. Khi tài liệu nói khác mục đã có,
   máy gắn cờ cho người xem chứ không sửa mục.
3. Qua MCP, agent chỉ thấy bản đã chốt, và nhận "chưa có" thay vì một câu đoán.
4. Từ khoá agent tìm trượt hiện lại cho người duyệt.

Bốn luật này, từng luật một, đã có ở các hệ thống trong Bảng 1. Điều bài nhắm tới là câu hỏi các hệ thống đó để ngỏ:
quyết định của người còn đúng tới khi nào. Tài liệu nghiệp vụ đổi theo quy định mới, và các tài liệu của cùng một công
ty thường nói khác nhau. VerbaOnto gắn mỗi quyết định với một câu trích và mã băm của tài liệu chứa câu đó, nên khi
tài liệu đổi nó biết chính xác quyết định nào hết hiệu lực (mục 4.2), và khi tài liệu nói ngược nhau nó buộc người
duyệt ghi căn cứ thay vì để máy chọn (mục 4.1). Bảng 1 thêm một cột cho khía cạnh này.

Hệ thống được viết cho bối cảnh doanh nghiệp Việt Nam: tài liệu quy trình tiếng Việt, hệ thống cũ (ví dụ VB6) có tri
thức nghiệp vụ nằm trong tên bảng và tên cột, và người duyệt là người nghiệp vụ không dùng terminal.

## 2. Hệ thống

VerbaOnto là một ứng dụng FastAPI một tiến trình, lưu trạng thái bằng tệp JSON và YAML, giao diện là trang HTML
tĩnh, không dùng framework, có đóng kèm Cytoscape để vẽ sơ đồ. Tên gói Python (`studio`), lệnh `onto-mcp` và tên MCP
server `ontology-studio` giữ theo tên cũ. Hình 1 vẽ đường đi của một mục.

![Vòng khép kín của VerbaOnto: tài liệu, LLM đề xuất, so khớp câu trích, hàng chờ, người duyệt, chốt bản, agent đọc, lỗ hổng quay về tài liệu](hinh/hinh-1-vong-khep-kin.png)

*Hình 1. Vòng khép kín của VerbaOnto. LLM có mặt ở ô đề xuất và ô máy chấm; cả hai chỉ đưa thông tin cho người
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

**Chỗ nói khác mục đã có.** Model không được đề xuất lại một mục đã có, nên nếu tài liệu đọc sau nói khác mục đó thì
model báo chỗ đó thành một cờ, gồm mã của mục, câu trích nguyên văn và ghi chú. Câu trích của cờ qua cùng phép so khớp
như câu trích của mục, và cờ không đổi trường nào của mục. Mục đang có cờ mở chỉ được đồng ý hay sửa khi người duyệt ghi
căn cứ; quyết định đó đóng cờ và ghi ai, lúc nào. Khung 1 tóm các quy tắc; các trường hợp cạnh nêu ở mục 6.

*Khung 1. Cờ: sự kiện và việc hệ thống làm.*

| Sự kiện | Hệ thống làm gì |
|---|---|
| Model báo một chỗ nói khác (từ khối thứ hai của lượt đầu trở đi) | `verify_mau_thuan` loại cờ có câu trích không thấy, trỏ tới mã không có, hoặc trích lại chính câu của mục; cờ qua được thì lưu ngoài mục |
| Người duyệt đồng ý hoặc sửa mục có cờ mở | Từ chối nếu chưa ghi căn cứ; có căn cứ thì đóng cờ và ghi ai, lúc nào |
| Người duyệt bỏ mục có cờ mở | Không đòi căn cứ, không đóng cờ; mở lại rồi duyệt vẫn phải ghi căn cứ |
| Một mục trích đúng câu đã bị báo nói khác | Mục nhận một cờ do hệ thống tự gắn, trỏ về mục kia; cờ này không sinh tiếp cờ khác |
| Cờ tới sau khi mục đã duyệt | Mục giữ trạng thái đã duyệt; màn hình chốt báo số mục như vậy; bản chốt sau đó mang chỗ nói khác, và `xem_muc` trả kèm cảnh báo |
| Chạy đề xuất lại | Không thêm cờ trùng câu trích với cờ đã có của cùng mục, kể cả cờ đã xử lý |

Khung 2 cho thấy agent nhận gì khi xem một mục có chỗ nói khác. Mục và cờ lấy từ workspace sau bước 2 của kịch bản
(`experiments/workspaces/demo-sau-buoc-2`); hình dạng câu trả lời theo hàm `xem_muc` trong `studio/query.py`, giả sử mục
đã được duyệt trước khi cờ tới rồi được chốt. Đây là khung dựng lại từ dữ liệu và mã, không phải bản ghi một lời gọi thật.

*Khung 2. Câu trả lời của `xem_muc` cho mục "Hạn gửi hoá đơn" khi bản chốt mang một chỗ nói khác (rút gọn).*

```json
{"bo": "thue", "phien_ban": 1,
 "ket_qua": {"ma": "luat_han_gui_hoa_don", "loai": "luat", "ten": "Hạn gửi hoá đơn",
   "dinh_nghia": "Chủ hộ phải gửi hoá đơn của kỳ chậm nhất vào ngày 10 của tháng sau kỳ khai.",
   "do_chac": "chac",
   "nguon": {"tep": "chinh-sach-noi-bo.md", "dong": 7,
             "trich": "Chủ hộ gửi hoá đơn của kỳ cho Sao Mai chậm nhất vào ngày 10 của tháng sau kỳ khai."},
   "canh_bao": "Có tài liệu khác nói khác mục này và chưa được người duyệt xem lại.",
   "noi_khac": [{"tep": "quy-trinh-lap-to-khai.md", "dong": 13,
                 "trich": "Chủ hộ gửi hoá đơn của kỳ cho Sao Mai chậm nhất vào ngày 5 của tháng sau kỳ khai.",
                 "ghi_chu": "Mục đã có ghi hạn là ngày 10 của tháng sau kỳ khai; tài liệu này ghi ngày 5."}]}}
```

Ý chuyển mâu thuẫn cho người thay vì để máy tự xử lý đã có ở Knowledge Pull Requests [19] và SAGE [20]; phần riêng ở đây
là cờ gắn vào mục đã có, câu trích của cờ qua cùng cổng so khớp, và mục không được duyệt nếu thiếu căn cứ.

**Máy chấm (tuỳ chọn).** Khi người dùng tích "Nhờ máy chấm đọc lại", sau bước đề xuất một model đọc lại các mục chờ
duyệt, 20 mục một lời gọi, cùng tài liệu nguồn (cả tệp nếu ngắn hơn 20.000 ký tự, nếu dài hơn thì 30 dòng mỗi phía quanh
câu trích). Model trả cho mỗi mục một nhận xét: định nghĩa có khớp tài liệu không, và vì sao. Máy chấm không loại mục và
không đổi trạng thái; nhận xét chỉ hiện trên thẻ của mục. Kết quả được ghi theo từng lời gọi. Nhận xét bị xoá khi người duyệt
sửa mục, và không được ghi cho mục bị sửa trong lúc máy chấm đang chạy. Model của bước này đặt riêng bằng `ONTO_CHAM_MODEL`, nên có thể dùng model rẻ hơn model đề xuất. Cách xếp tầng
này theo nguyên tắc Bąba và Chudziak [21] đề xuất (kiểm tất định trước, rồi bộ giải hình thức và LLM, cho các LLM tranh luận chỉ khi kết quả chưa chắc, và người cho phần
còn lại); ở đây không có tầng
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
Extraction [22] và ở bản đệm bất biến có mã băm theo cạnh của [18]; phần thêm ở đây là kiểm lại câu trích với bản hiện tại.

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
trị), đặt sau một proxy HTTPS. Bộ test có 567 test (ngày 2026-12-03, sau khi thêm cập nhật theo vùng đổi và các thí nghiệm tn9–tn13), chạy đầy đủ đều qua; một test cookie (`test_cookie_sua_mot_ky_tu`) từng hỏng một lần rồi qua khi chạy lại, chưa rõ nguyên nhân. Các test dùng model giả. Bộ test cần chạy bằng
`uv run pytest` để lệnh `onto-mcp` có trên PATH; chạy bằng python của venv mà không thêm PATH thì 1 test hỏng.

**Các phần thêm trong bản này.**

- **Chọn mục đã có theo độ liên quan.** Mỗi lần đề xuất, model chỉ thấy tối đa N mục đã có. Bản trước lấy N mục đầu
  theo thứ tự lưu; bản này chấm điểm mỗi mục theo số từ của tên (×3) và định nghĩa có mặt trong phần tài liệu đang đọc,
  rồi lấy N mục điểm cao nhất.
- **Lượt rà mâu thuẫn toàn ontology.** Một lượt riêng chia các mục đã có thành lô, hỏi model chỗ nào trong ontology nói
  khác nhau. Cờ chỉ được nhận khi câu trích của cả hai phía có trong tài liệu, như cờ của bước đề xuất.
- **Cập nhật khi tài liệu đổi.** Tải lại tài liệu chỉ làm thẻ của mục cảnh báo, không đổi trạng thái. Khi người duyệt
  bấm "Cập nhật theo bản mới", hệ thống so bản mới với bản máy đọc gần nhất (bản này được giữ theo mã băm SHA-256).
  Mục còn câu trích được đổi số dòng và mã băm sang bản mới. Mục có câu trích không còn ở đúng chỗ của nó nhận cờ "tài
  liệu đổi" và về hàng chờ duyệt. Chỉ các vùng đổi được gửi cho model, và model được nhờ đề xuất lại các mục mất câu
  trích, giữ nguyên mã: mục được đề xuất lại mang câu trích có trong bản mới, cờ của nó đóng và nó chờ duyệt như
  thường; mục không được đề xuất lại giữ cờ mở, nên duyệt lại phải ghi căn cứ. Mục người đã quyết giữ cho đúng bản
  tài liệu đó không bị mở lại ở lần chạy sau; quyết định gửi lên theo trạng thái cũ của một mục vừa bị mở lại hay vừa
  được máy đề xuất lại bị từ chối (HTTP 409).
- **Nhãn NLI cho từng mục.** Một mô hình suy diễn ngôn ngữ chạy trên máy (mDeBERTa-v3 đa ngữ) xét câu trích có kéo theo
  tên và định nghĩa của mục không, và gắn nhãn kéo theo, trung lập hay mâu thuẫn. Nhãn chỉ để người duyệt nhìn; không
  loại mục, không chặn duyệt. Đây là phép kiểm khác loại với so khớp chuỗi: so khớp chuỗi biết câu trích có trong tài
  liệu, nhãn NLI xét định nghĩa có đúng với câu trích hay không.
- **Đo công duyệt.** Giao diện ghi thời gian mỗi thẻ hiện trên màn hình đến lúc người duyệt quyết định (tối đa 3.600
  giây mỗi thẻ), và một trang thống kê tóm tắt thời gian và tỉ lệ đồng ý, sửa, bỏ.
- **Xuất RDF có nguồn và kiểm SHACL.** Mỗi bản chốt xuất được ra Turtle: mục là `skos:Concept`, quan hệ là một nút riêng
  có nhãn, nguồn là một nút `os:Excerpt` (tệp, dòng, câu trích, mã băm) nối bằng PROV-O. Một bộ hình SHACL kiểm nhãn,
  câu trích, mã băm và hai đầu quan hệ. Bản chốt v1 của lượt 1 trong thí nghiệm tn9 (168 mục) xuất ra 2.135 bộ ba và
  đạt kiểm SHACL.
- **Xuất OWL tối thiểu.** Mỗi bản chốt còn xuất được một tệp OWL 2 dạng Turtle, dùng cùng IRI với bản SKOS: thực thể
  là `owl:Class`, quan hệ giữa hai thực thể là `owl:ObjectProperty` có domain và range, thuộc tính là
  `owl:DatatypeProperty`. Thuộc tính không ghi thực thể chủ, nên domain chỉ được ghi khi suy được qua ánh xạ cột
  (cột thuộc một bảng mà đúng một thực thể ánh xạ tới), và range chỉ được ghi khi kiểu SQL của cột tra được sang một
  kiểu XSD hợp lệ trong OWL 2 (`DATE`, `TIME` không ghi). Trên bản chép của workspace ánh xạ tn15, duyệt theo đáp án
  ánh xạ lưu trước (đáp án do agent soạn, chưa người kiểm; không phải người duyệt), bản Sao Mai có 20 lớp, 6/6 quan hệ có domain và range, 3/4 thuộc tính
  có domain và 3/4 có range; bản D2 có 36 lớp, 25/25 quan hệ, 8/21 thuộc tính có domain và 11/21 có range
  (`experiments/owl_thong_ke.py`). Tệp mới chỉ được kiểm bằng rdflib (parse được, mọi domain và range của quan hệ trỏ
  tới một lớp đã khai), chưa mở bằng Protégé hay một reasoner OWL.

## 3. Kịch bản trình diễn

Người xem đi một vòng trên một bộ tài liệu mẫu về dịch vụ kê khai thuế cho hộ kinh doanh, là bối cảnh hệ thống được viết
ra để phục vụ. Bộ mẫu do chúng tôi soạn với sự trợ giúp của LLM cho một công ty giả định (hai tài liệu quy trình, một
tài liệu chính sách nội bộ và một tệp `.sql`, tổng 8.609 ký tự), nằm ở `tai-lieu-mau/`; số liệu pháp lý trong đó là minh hoạ. Hai tài liệu trong bộ cố ý ghi hạn gửi hoá đơn
khác nhau (ngày 5 và ngày 10).

Các con số dưới đây lấy từ một lượt đi hết chín bước ngày 2026-12-01 (script `experiments/tn8_kich_ban.py`, kết quả thô
ở `experiments/ket-qua/tn8_kich_ban.json`). Mọi thao tác trên bộ đi qua API của ứng dụng đang chạy, là đường các nút
trên giao diện gọi; bước 8 dùng một agent thật nối với `onto-mcp`. Ứng dụng gọi `claude` CLI với model mặc định cho bước
đề xuất và `haiku` cho máy chấm; các lời gọi CLI khác trong cùng ngày ghi model tương ứng là `claude-fable-5-2` và
`claude-haiku-5-5`. Đây là một lượt, chạy trên commit `2e26906`; hai commit sau đó chỉ đổi cách hệ thống tự gắn cờ (xem bước 6 và mục
5). Đầu ra của model đổi theo lượt, nên buổi trình diễn mở workspace đã lưu ngay sau bước 2
(`experiments/workspaces/demo-sau-buoc-2`) và chỉ chạy lại bước đề xuất nếu còn thời gian.

1. **Tạo bộ và tải tài liệu.** Tạo bộ "thue", tải ba tệp tài liệu, rồi đọc tệp `.sql` của hệ thống cũ: ứng dụng liệt kê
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
mẫu không có câu trích sai (hai trong mười lượt là lần đề xuất thứ hai trên cùng bộ): tám lượt bằng model mặc định trên tài liệu Markdown, một lượt bằng `haiku` trên Markdown, và
một lượt bằng `haiku` trên bản PDF hai cột của chính các tài liệu đó.
Với một model nhỏ chạy trên máy (`qwen2.5:3b` qua Ollama, cửa sổ ngữ cảnh 16.384 token, nhiệt độ 0, gọi bằng đúng đường
"máy chủ kiểu OpenAI" của ứng dụng, có ép đầu ra JSON) thì khác hẳn. Một lượt qua ứng dụng: 6 mục được nhận, 1 mục bị bỏ qua vì trùng mã, 25 mục bị loại, trong đó 24 mục vì câu trích (18 câu không có ở tài
liệu nào, 6 câu có thật nhưng nằm ở tài liệu khác với tài liệu model nêu) và 1 quan hệ trỏ tới mã không có (Hình 8). Một
lượt khác gọi thẳng hàm: 4 mục được nhận, 29 mục bị loại vì câu trích không có ở tài liệu nào, 72 mục bị loại vì trùng mã
trong cùng câu trả lời, và 2 mục bị bỏ qua vì trùng mã với mục đã có. Buổi trình diễn có thể chạy lượt này tại chỗ để người xem thấy luật số 1 hoạt động. Điều đọc được từ hai lượt này: với
model mạnh trên tài liệu sạch, cổng câu trích là một bảo đảm ít khi phải dùng tới; với model nhỏ, nó chặn phần lớn đầu
ra. Mục 4.5 lặp lại phép thử này với một model 7B và có chấm từng mục. Ở lượt với model 3B, chúng tôi chưa xem các mục model nhỏ được nhận có dùng được không: lượt qua ứng dụng chỉ còn 6 mục, đều là thực thể,
có mục đặt tên và phân loại sai, so với khoảng 146 mục của model mặc định. Cổng này vì vậy chặn được câu trích bịa của
model nhỏ, chưa đủ để nói model nhỏ dùng được. Bộ mẫu là văn bản sạch, soạn với sự trợ giúp của LLM, và văn bản
như vậy dễ được LLM trích nguyên văn; đây là một lý do cổng ít khi chặn đề xuất của Claude trên bộ mẫu.

![Màn hình Tài liệu: bốn tệp nguồn, kết quả lượt đề xuất, ô chọn máy chấm](hinh/hinh-2-tai-lieu.png)

*Hình 2. Màn hình tài liệu của bộ mẫu sau bước 2. Ô "Nhờ máy chấm đọc lại" trong ảnh không được tích; lượt của bước 2
có bật máy chấm, như dòng kết quả ở đầu khung ghi ("máy chấm nghi ngờ 1 mục").*

![Thẻ mục Hạn gửi hoá đơn với cờ mâu thuẫn](hinh/hinh-3-co-mau-thuan.png)

*Hình 3. Một mục có tài liệu khác nói khác. Khung đỏ hiện câu trích của chỗ nói khác; ô căn cứ là bắt buộc. Nhãn xanh
"Tài liệu nói rõ" là mức chắc chắn model gán lúc đề xuất; cờ không đổi nhãn này, nên thẻ có cờ mở vẫn mang nhãn xanh.*

![Thẻ mục Nhân viên, lấy từ cấu trúc database](hinh/hinh-4-muc-tu-sql.png)

*Hình 4. Một mục lấy từ cấu trúc database; câu trích là một dòng của tệp cấu trúc.*

![Thẻ mục Tờ khai với nhận xét của máy chấm](hinh/hinh-5-may-cham.png)

*Hình 5. Nhận xét của máy chấm trên một mục có câu trích thật nhưng định nghĩa nói quá tài liệu.*

![Màn hình chốt: hai bản đã chốt và danh sách câu agent hỏi mà chưa có](hinh/hinh-6-chot-va-lo-hong.png)

*Hình 6. Màn hình chốt sau bước 8: bản v1 (29 mục) và v2 (83 mục), và từ khoá agent vừa tìm trượt. Ô Duyệt ghi 84/203
vì đếm cả 83 mục đã duyệt và 1 mục đã bỏ.*

![Thẻ mục báo câu trích không còn trong bản tài liệu hiện tại](hinh/hinh-7-tai-lieu-doi.png)

*Hình 7. Sau khi tài liệu bị tải lại, mục báo câu trích không còn và cho mở bản lúc đề xuất.*

![Danh sách 25 mục bị loại kèm lý do, lượt chạy bằng model nhỏ](hinh/hinh-8-muc-bi-loai.png)

*Hình 8. Danh sách mục bị loại sau một lượt đề xuất bằng model nhỏ chạy trên máy.*

## 4. Đánh giá

Mọi số dưới đây lấy từ `paper/experiments/ket-qua/`; `paper/experiments/tong_hop.py` in từng số kèm tệp và khoá nguồn.
Model đề xuất là model mặc định của Claude Code CLI; "tb ± độ lệch" tính qua các lượt chạy độc lập (n ghi kèm). Bộ tài
liệu là bộ mẫu tự soạn của công ty giả định Sao Mai (4 tài liệu và một cấu trúc database), nên các số chỉ cho biết hệ
thống làm gì trên bộ này, không cho biết nó làm gì trên tài liệu thật.

### 4.1 Mâu thuẫn cài sẵn (tn11)

Nền là ontology đã duyệt của bộ mẫu (146 mục). Một tài liệu biến thể gồm 20 câu được thêm vào: 15 câu nói trái một mục
đã có (8 câu nhắm mục nằm sau vị trí 60 theo thứ tự lưu, tức ngoài số mục model được thấy), và 5 câu gần giống mà không
trái. Đáp án được soạn trước khi chạy. Sau lần chạy đầu, reviewer độc lập chỉ ra ba câu còn trái thêm một mục khác chưa
ghi trong đáp án và hai câu nhiễu trái câu khác trong cùng tài liệu; chúng tôi bổ sung đáp án, viết lại hai câu nhiễu và
chạy lại toàn bộ (các thay đổi ghi trong `dap_an.json`, trường `sua_doi`). Số mục đưa vào prompt là 60.

| Điều kiện (n = 3) | Recall | Recall, mục trong 60 | Recall, mục ngoài 60 | Precision | Báo nhầm câu nhiễu |
|---|---|---|---|---|---|
| a. 60 mục đầu theo thứ tự lưu (cách cũ) | 0,47 ± 0 | 1,00 | 0,00 | 1,00 | 0/5 |
| b. 60 mục chọn theo liên quan | 0,67 ± 0 | 0,57 | 0,75 | 1,00 | 0/5 |
| c. b, thêm lượt rà toàn ontology | 0,82 ± 0,04 | 0,76 | 0,88 | 1,00 | 0/5 |

Cách cũ không thấy được mâu thuẫn nào với mục ngoài 60 mục đầu. Chọn theo liên quan bắt được 6/8 câu loại này, nhưng
lại bỏ 3/7 câu nhắm mục trong 60 mục đầu: cách chấm đếm từ chung trên cả phần tài liệu, nên mục có định nghĩa dài và
nhiều từ phổ biến ("kế toán phụ trách", "chủ hộ") đẩy mục ngắn và cụ thể ra ngoài. Lượt rà toàn ontology bù một phần;
hai câu (m01, m11) vẫn bị bỏ ở cả ba lượt của c. Chúng tôi không chỉnh cách chấm trên chính bộ thử này; chấm theo từng
câu hoặc dùng trọng số kiểu BM25 là việc tiếp theo, cần một bộ thử khác để đo.

### 4.2 Cập nhật khi tài liệu đổi (tn12)

Trên bản chép của nền đã duyệt, tài liệu quy trình lập tờ khai bị sửa ba chỗ cùng lúc: đổi một con số trong một câu đã
trích ("hai mươi phần trăm" thành "mười lăm phần trăm"), chèn một đoạn 5 dòng mới, và xoá một khối 4 dòng có 2 mục
trích. Đáp án (3 mục phải duyệt lại) tính trước từ vị trí câu trích và được script kiểm lại trên workspace. Mốc so sánh
là đề xuất lại cả tài liệu bằng cùng khung prompt, chạy thật trên một bản chép khác.

| Chỉ số (n = 3) | Cập nhật theo vùng đổi | Đề xuất lại cả tài liệu |
|---|---|---|
| Mục phải duyệt lại được tìm ra | 3/3, thiếu 0, thừa 0 | không có cơ chế này |
| Mục đã duyệt bị mở lại | 3 (đúng 3 mục trên) | không có |
| Chi phí mỗi lượt (USD) | 0,144 ± 0,073 | 0,169 ± 0,081 |
| Tỉ lệ chi phí | 0,85 ± 0,05 | 1 |
| Mục mới đề xuất | 12,3 ± 0,6 | 15,7 ± 2,5 |
| Mục mới lấy từ đoạn không đổi | 0, 0, 1 | 7, 4, 1 |

Trên tài liệu ngắn này, tiết kiệm chi phí nhỏ (khoảng 15%), vì hướng dẫn cố định và danh sách mục đã có chiếm khoảng
18.000 ký tự mỗi lời gọi, còn phần tài liệu gửi đi chỉ giảm từ 2.601 xuống 1.754 ký tự. Phần đáng kể là việc duyệt:
cập nhật theo vùng đổi tìm đúng ba mục cần xem lại và gần như không sinh mục mới từ chỗ tài liệu không đổi, còn đề xuất
lại cả tài liệu sinh thêm 1–7 mục như vậy mà người duyệt phải xem.

### 4.3 Agent trả lời câu hỏi có đáp án (tn9)

Cùng một agent (Claude Sonnet 5.5 qua Claude Code) trả lời 42 câu về bộ mẫu: 32 câu có đáp án trong tài liệu và 10 câu
mà tài liệu không nói (đáp án chuẩn là "tài liệu không có"). Câu hỏi và đáp án do Claude soạn. Một model khác (Claude
Opus 5.5) chấm theo bốn nhãn đúng, thiếu, từ chối, sai, và xét câu trả lời có dẫn đúng mục hay tài liệu chứa đáp án
không. Bốn điều kiện chỉ khác nhau ở nguồn ngữ cảnh: (a) ontology đã qua người duyệt rồi chốt, đọc qua MCP; (b) RAG,
BM25 trên các đoạn tài liệu, lấy 4 đoạn; (c) ontology tự duyệt mọi mục rồi chốt, đọc qua MCP; (c-co) như c nhưng máy
chủ MCP ẩn cảnh báo "nơi khác nói khác". Cả ba điều kiện ontology dùng chung một lượt đề xuất (168 mục).

**Hai giới hạn phải đọc trước bảng.** Thứ nhất, chưa có business owner: bước duyệt của (a) và bước rà 42 câu hỏi ở lượt
này là **giả lập**, do Claude đóng vai người duyệt (đồng ý 155 mục, bỏ 13 mục; ghi `gia-lap-bo` trong dữ liệu), nên (a)
không đo được lợi ích của người duyệt thật. Thứ hai, mới chạy một lượt (n = 1); chênh lệch dưới đây là 1–3 câu trên 32,
không đủ để kết luận điều kiện nào hơn.

| Điều kiện (n = 1) | Đúng / 32 | Từ chối sai / 32 | Sai / 32 | Thiếu / 32 | Bịa ở 10 câu không đáp án | Dẫn đúng nguồn |
|---|---|---|---|---|---|---|
| a. Ontology duyệt giả lập | 28 | 2 | 2 | 0 | 0/10 | 0,91 |
| b. RAG (BM25, 4 đoạn) | 30 | 2 | 0 | 0 | 0/10 | 0,97 |
| c. Ontology tự duyệt | 31 | 0 | 1 | 0 | 0/10 | 1,00 |
| c-co. c, ẩn cảnh báo mâu thuẫn | 29 | 0 | 2 | 1 | 0/10 | 1,00 |

Ba điều quan sát được. (1) Người duyệt giả lập đã bỏ bốn mục cốt lõi (`bot_lap_to_khai`, `qd_han_nop_quy`,
`hinh_thuc_khai`, `luat_bi_tra_lai_lap_bo_sung`), và (a) trả lời hỏng đúng ba câu dựa vào các mục đó (c13, c14, c18):
quyết định của người duyệt đi thẳng tới câu trả lời của agent, theo cả hai chiều; một người duyệt bỏ nhầm làm agent kém
hơn bản không duyệt. (2) Không điều kiện nào bịa câu trả lời cho 10 câu không có trong tài liệu. (3) Câu c24 hỏi một
chỗ hai tài liệu nói khác nhau (ngày 5 hay ngày 10); cả c và c-co đều bị chấm sai ở câu này, nên lượt này không cho
thấy cảnh báo "nơi khác nói khác" giúp gì; c-co sai thêm c14 và thiếu c13. Cổng câu trích không loại mục nào ở cả ba
lượt đề xuất (0/461), nên điều kiện bỏ cổng câu trích cho cùng một ontology với c và không được hỏi.

### 4.4 Nhãn NLI trên bộ mẫu

Trên 107 mục lấy từ tài liệu văn bản của bộ mẫu (bỏ mục lấy từ cấu trúc database, vì câu trích ở đó là dòng `CỘT
bảng.cột: kiểu`, không phải câu văn), mô hình gắn 81 nhãn kéo theo, 26 trung lập, 0 mâu thuẫn; nạp mô hình mất 75 giây
lần đầu, sau đó 0,08 giây mỗi mục trên CPU. Lần chạy thử đầu tiên tính cả mục từ cấu trúc database cho 4 nhãn mâu
thuẫn, cả 4 đều rơi vào loại mục này; vì vậy hệ thống bỏ qua chúng. Chúng tôi chưa đo nhãn NLI bắt được bao nhiêu lỗi
nghĩa; thí nghiệm cài lỗi độc lập với so khớp chuỗi (tn10) đã có script nhưng chưa chạy.

### 4.5 Cổng câu trích với một model 7B chạy trên máy (tn13)

Để thấy cổng câu trích làm gì khi đầu ra không sạch như của Claude, chúng tôi chạy đề xuất trên cùng bộ mẫu bằng
Qwen2.5-7B-Instruct (lượng tử Q4_K_M, llama.cpp trên một máy Apple M4 Max, nhiệt độ 0, trần 6.144 token mỗi lời gọi,
20 mục mỗi lời gọi), gọi qua đúng đường "máy chủ kiểu OpenAI" của ứng dụng. Một model khác (Claude Opus 5.5) đọc toàn văn
bộ mẫu và gán nhãn từng mục bị loại và từng mục được nhận. Đây là nhãn của model, chưa chấm tay, và chỉ có một lượt.

| Kết quả (n = 1) | Số mục |
|---|---|
| Được nhận vào hàng chờ duyệt | 22 |
| Bị loại vì câu trích không có trong tài liệu | 20 |
| trong đó: câu trích rỗng hoặc bịa, khái niệm không có trong tài liệu (11 là bản lặp của cùng một mã, khoảng 4 khái niệm khác nhau) | 15 |
| trong đó: viết lại một khoá ngoại có thật trong cấu trúc database (cổng loại nhầm) | 4 |
| trong đó: một phần đúng | 1 |
| Bị loại vì lý do khác (quan hệ treo, loại không hợp lệ, trùng mã trong cùng lượt) | 7 |
| Bỏ qua vì trùng mã với mục đã có | 7 |
| Trong 22 mục được nhận: đúng / sai / vô ích | 12 / 9 / 1 |

Hai điều đọc được. Thứ nhất, với model 7B, cổng câu trích có việc làm: nó chặn 15 mục không có căn cứ trước khi tới người
duyệt (11 trong số đó là bản lặp của cùng một mã khi model rơi vào vòng lặp, nên thực chất khoảng 4 khái niệm), đổi lại loại nhầm 4 mục mà model viết lại khoá ngoại theo dạng tóm tắt thay vì chép nguyên văn dòng SQL. Thứ hai,
cổng không bắt được mục sai ý: 9 trong 22 mục qua cổng vẫn sai, phần lớn gán sai loại (thực thể thành thuộc tính) hoặc
dựng khái niệm không có ("tổng kết năm") trên một câu trích có thật. Đây là phần việc của người duyệt trong vòng: cổng
bảo đảm mỗi mục trỏ được về một câu, người quyết định câu đó có nói điều mục nói hay không. Model 7B cũng không ổn định:
ba lần chạy trước (hai lần 60 mục mỗi lời gọi, một lần 20 mục) đều có một khối lặp tới trần token (lần đầu chưa đặt
trần, chúng tôi dừng tay ở khoảng 27.000 token), và ứng dụng dừng lượt đề xuất như thiết kế; lượt ở bảng trên là lần
chạy thứ tư, không khối nào bị cắt. Số liệu ở `ket-qua/tn13_cong_7b_luot1.json`,
script `paper/experiments/tn13_cong_7b.py`.

## 5. Công trình liên quan

Bảng 1 so VerbaOnto với các công trình và hệ thống gần nhất chúng tôi tìm được. Mức đọc khác nhau theo dòng: AEVS
[3], Plant Memory [14], LMKG [17] đọc toàn văn; "Every Edge Needs a Quote" [18] và EvoOntology [5] đọc phần chính; NVIDIA Auto Ontology [15]
và Colrows [16] là tài liệu sản phẩm, không phải paper (Colrows: tám trang tài liệu); Collate Ontology Studio [23] và
AgentFlow+ [24] cũng là trang sản phẩm (Collate: hai trang tài liệu; AgentFlow+: trang giới thiệu sản phẩm, chúng tôi chưa
xem video); các dòng còn lại chỉ đọc tóm tắt. Ô "không rõ" hay "không thấy nêu" nghĩa là phần chúng tôi đọc không nêu,
không phải công trình đó không làm.

*Bảng 1. So sánh theo tám khía cạnh của vòng. Cột cuối kiểm ngày 2026-12-03 trên tài liệu của từng hệ thống.*

| Công trình | Đầu vào | Nguồn cho từng phần tử | Cách kiểm đầu ra của LLM | Người quyết định từng mục | Bản chốt bất biến | Phục vụ agent | Lỗ hổng từ câu agent tìm trượt | Khi tài liệu nguồn đổi |
|---|---|---|---|---|---|---|---| --- |
| RIGOR [1] | Schema quan hệ và tài liệu đi kèm | Có, theo mảnh ontology ("provenance-annotated ontology fragments") | LLM chấm | Không; tóm tắt nêu ít cần người can thiệp | Không rõ | Không rõ | Không rõ | Không rõ |
| GrOIL [2] | Tài liệu | Có, trỏ về đoạn nguồn | Không rõ | Người có thể tinh chỉnh sau | Không rõ | Không rõ | Không rõ | Không rõ |
| AEVS [3] | Văn bản, rút bộ ba cho knowledge graph | Có, vị trí ký tự | LLM tìm anchor trước, mã kiểm vị trí; bộ ba được so khớp tất định về anchor, không khớp thì LLM kiểm lại | Không | Không nêu | Không; pipeline dừng ở knowledge graph | Không | Không nêu |
| Yang và cộng sự [4] | Ontology có sẵn | Không rõ | Không rõ | Có: đồng ý, sửa, bỏ | Không rõ | Không rõ | Không rõ | Không rõ |
| EvoOntology [5] | Dữ liệu và lịch sử dùng của agent | Có, nút chứng cứ | Kiểm tự động theo cặp trước khi nhận một thay đổi | Không; ontology tự sửa | Trạng thái có phiên bản; không nêu quay lui | Có, qua MCP | Dùng vết chạy của agent để tự sửa, không qua người | Không rõ |
| UniDataAgent [6] | Dữ liệu doanh nghiệp | Không rõ | Không rõ | Chuyên gia duyệt chọn lọc | Có phiên bản | Có | Không rõ | Không rõ |
| Plant Memory [14] | Phiếu công việc bảo trì xuất từ SAP | Có, đoạn chứng cứ và trường nguồn cho từng fact | Luật đọc trước; LLM là bộ đọc thứ hai, lệch thì giữ giá trị của luật | Có: xác nhận, sửa, bỏ; giữ quyết định khi dựng lại nếu giá trị không đổi | Không; bài ghi thay đổi chưa có phiên bản | Có, qua MCP; máy chủ dặn agent nói rõ fact đề xuất là chưa xác minh | Không; câu hỏi lỗ hổng sinh từ mẫu trong dữ liệu | Dựng lại từ mọi tệp; giữ quyết định của fact có giá trị rút ra không đổi; fact đổi giá trị thì không nêu; không ghi mã băm nguồn |
| NVIDIA Auto Ontology [15] | Schema, metadata, lịch sử truy vấn, có lập hồ sơ giá trị (value profiling) | Trỏ về bảng và cột | Chỉ giữ liên kết suy ra khi dữ liệu xác nhận | Chuyên gia chứng nhận từng phần tử; phần đã sửa được giữ khi biên dịch lại, trừ khi đặt lại hay dựng lại thì mất chứng nhận (issue #259) | Không rõ | Có, qua MCP chỉ đọc; phần chưa chứng nhận vẫn được phục vụ; có công cụ kiểm câu hỏi trả lời được không | Không rõ | Biên dịch lại giữ mô tả đã chứng nhận; đặt lại hay dựng lại thì mất; biến cột bị xoá hay đổi kiểu thành đề xuất duyệt lại mới là kế hoạch (issue #259, đang mở) |
| Colrows [16] | Schema, hồ sơ cột, lịch sử truy vấn, và tài liệu | Không rõ cho mục của lớp ngữ nghĩa | Người duyệt và bộ kiểm hợp lệ; riêng tính năng hỏi tài liệu kiểm câu trích nguyên văn bằng mã | Có: đồng ý, bỏ, sửa; có hàng "Definition conflict" | Có phiên bản, thay đổi không ghi đè | Có, qua MCP; chỉ phần đã duyệt (theo trang Review & Curation và Concepts; trang MCP không nêu) | Có: hàng "Agent semantic gap" | Đổi schema (bảng, cột) làm tài sản phụ thuộc thành "Invalid" chờ sửa; không nêu cho tài liệu tải lên |
| LMKG [17] | Văn bản | Có, câu trích và vị trí ký tự | So khớp tất định; không khớp thì để trống vị trí; LLM tự rà, loại mục thiếu căn cứ và thêm mục còn thiếu | Không | Không nêu | Không | Không | Không nêu |
| Every Edge Needs a Quote [18] | Trang web | Có, câu trích nguyên văn và URL | Một bước tham chiếu bằng model, rồi sửa chuỗi và kiểm tất định, rồi năm lời gọi LLM bỏ phiếu theo chín tiêu chí | Không có trong pipeline | Không rõ | Không | Không | Không nêu |
| Collate Ontology Studio [23] | Khái niệm do người soạn hoặc cài từ gói chuẩn (FIBO, HL7 FHIR...), nối với bảng và cột | Không thấy nêu | Chế độ AI chỉ tạo bản nháp xem lại được, không áp thẳng; cách kiểm không thấy nêu | Không thấy nêu cho từng mục; xin duyệt ở mức ontology, người duyệt chấp thuận trong Tasks; xử lý mâu thuẫn không thấy nêu | Có: release là bản chụp đóng băng | Có, qua MCP; không thấy nêu chỉ phục vụ bản đã phát hành | Không thấy nêu | Không đồng bộ với tệp gốc: người tải bản mới, xoá bản cũ; khái niệm trỏ nguồn bằng IRI, không mã băm |
| AgentFlow+ [24] | Quy trình BPMN, tài liệu, phỏng vấn | Không thấy nêu | Không thấy nêu | Không thấy nêu cho mục ontology; bước workflow có người duyệt và ký | Không thấy nêu cho ontology; solution có phiên bản, đóng gói có ký | Neo agent vào thuật ngữ nghiệp vụ; dùng ontology CRGO qua OWL và trực tiếp qua MCP | Có nêu "tìm khoảng trống", không thấy nêu cách làm | Không thấy nêu cho mục ontology; "phê duyệt gắn với đúng nội dung đã xem" áp cho bước workflow |
| **VerbaOnto** | Tài liệu và cấu trúc database | Có, câu trích, số dòng, mã băm của tài liệu | So khớp chuỗi và các kiểm cấu trúc (loại, mã trùng, quan hệ treo) quyết định nhận hay loại; máy chấm LLM tuỳ chọn, chỉ gắn nhãn | Có; quyết định giữ qua các lần chạy lại; chỗ nói khác thành cờ | Có | Có, qua MCP, chỉ bản đã chốt, trượt thì báo "chưa có" | Có | Mã băm SHA-256 của tài liệu ghim theo từng mục; so bản cũ với bản mới, mở lại đúng mục đã duyệt có câu trích bị đổi hay xoá, giữ các quyết định khác; chỉ đề xuất mục mới từ vùng đổi |

Từng thành phần của vòng đã có ở nơi khác. Kiểm câu trích bằng so khớp tất định có ở AEVS [3], LMKG [17] và "Every Edge
Needs a Quote" [18]; cả ba đặt một LLM sau phép so khớp để quyết định giữ hay loại, còn ở đây quyết định đó thuộc về
người. Hàng chờ duyệt có giữ quyết định qua các lần chạy lại có ở Plant Memory [14], paper gần nhất về hình dạng: nó
cũng phục vụ agent qua MCP, cũng đặt câu hỏi lỗ hổng cho người, và có một LLM làm bộ đọc thứ hai không ghi đè. Giao diện
đồng ý, sửa, bỏ có ở Yang và cộng sự [4].

Hệ thống gần nhất về tổng thể là Colrows [16], một sản phẩm thương mại mã đóng không có paper. Theo tài liệu của nó,
Colrows đọc schema và tài liệu rồi đề xuất thuật ngữ cho người duyệt, giữ phiên bản, phục vụ agent qua MCP, mở yêu cầu
khi agent tìm trượt và khi hai định nghĩa lệch nhau, và trong tính năng hỏi tài liệu thì kiểm bằng mã rằng mỗi câu trích
là chuỗi con nguyên văn của nguồn. Vì vậy chúng tôi không coi các chặng đó là điểm mới.

Phần chúng tôi coi là khác nằm ở cột cuối của Bảng 1: điều gì xảy ra với quyết định của người khi tài liệu nguồn đổi.
Trong các hệ thống đã đọc, chưa hệ thống nào nêu việc ghim mã băm tài liệu theo từng mục, so bản cũ với bản mới theo
dòng và tìm lại từng câu trích, rồi mở lại đúng các mục đã duyệt có câu trích bị đổi. Gần nhất là Plant Memory [14] (giữ quyết định khi giá trị rút
ra không đổi), Colrows [16] (đổi schema làm tài sản phụ thuộc thành "Invalid") và kế hoạch đang mở của NVIDIA Auto
Ontology [15] (cột bị xoá hay đổi kiểu thành đề xuất duyệt lại); cả ba xét ở mức giá trị hay schema, không ở mức câu của
tài liệu. COATER [25] dùng các thành phần duyệt, mỗi thành phần so một phạm vi ontology với một nguồn ngoài đang thay đổi, và đưa phần bị
thách thức cho người xử lý; nó không ghim mã băm và không so ở mức câu. Ý chung, đưa chỗ nguồn đổi cho người thay vì tự sửa, vì vậy
không mới; phần mới là làm điều đó ở mức từng mục, có số đo ở mục 4.2.

Hai sản phẩm thương mại giới thiệu gần đây cũng đặt một lớp ontology giữa dữ liệu nghiệp vụ và agent, và cả hai đều có
một thành phần tên Ontology Studio, trùng tên cũ của hệ thống này. Collate Ontology Studio [23], công bố trong Collate 2.1
ngày 2026-11-17 và đang ở mức Beta, cho định nghĩa khái niệm nghiệp vụ nối với bảng và cột, giữ phiên bản và phát hành,
và phục vụ agent qua MCP. AgentFlow+ [24] dựng knowledge graph từ quy trình, tài liệu và phỏng vấn, rồi neo agent vào các
thuật ngữ đó. Các trang chúng tôi đọc của hai sản phẩm không nêu câu trích cho từng mục, quyết định của người cho từng
mục, hay cách xử lý khi hai nguồn nói khác nhau.

Phần của VerbaOnto còn khác các hệ thống trên, và kiểm được:

- So với các paper: không mục nào tới agent nếu chưa qua cả phép kiểm câu trích lẫn một quyết định có ghi lại của người,
  và agent chỉ đọc bản chốt đánh số. máy chủ MCP của Plant Memory dặn agent nói rõ fact đề xuất là chưa xác minh, và bài ghi
  chưa có phiên bản; Auto Ontology phục vụ cả phần chưa chứng nhận.
- So với Colrows: mã nguồn mở và chạy được trên một máy cá nhân; câu trích kiểm bằng mã là điều kiện để một mục ontology
  được nhận, cho cả mục lấy từ tài liệu lẫn mục lấy từ metadata của schema (tài liệu của Colrows nêu phép kiểm đó cho câu
  trả lời, không nêu cho mục của lớp ngữ nghĩa); mỗi mục mang mã băm của bản tài liệu nó được rút ra.

Các công trình khác làm một phần của vòng: OntoKGen [7] cho người điều khiển quá trình sinh ontology qua giao diện;
DRAGON-AI [8] để người phụ trách ontology dẫn quá trình sinh, đánh giá trên ontology y sinh và các ngành gần (môi
trường, thực phẩm); De Jure [9] rút luật từ văn bản quy định
và dùng LLM chấm theo 19 chiều; LLMs4SchemaDiscovery [10] có người trong vòng lặp cho khoa học vật liệu; Talukder và cộng
sự [11] sinh ontology từ hợp đồng bảo hiểm bằng nhiều agent và để một nhóm LLM chấm. Về tiếng Việt, ViLO [12] là ontology
lõi cho văn bản pháp luật do chuyên gia dựng, còn Vietnamese Legal Ontology [13] dựng một knowledge graph pháp luật từ dữ
liệu mở và ghi nguồn cho từng nút và cạnh. Cả hai lấy văn bản pháp luật làm đầu vào; VerbaOnto lấy tài liệu quy
trình nội bộ và cấu trúc database của một doanh nghiệp.

## 6. Giới hạn và việc tiếp theo

**Câu trích có thật chưa chắc mục đã đúng.** Phép so khớp chuỗi chỉ bảo đảm câu trích tồn tại trong tài liệu. Trong một
bản thử cài lỗi trên bộ mẫu (200 mục, 40 mục mỗi lớp, nhãn do cách tạo), nó loại 40/40 mục có câu trích bịa và loại nhầm
40/40 mục đúng có câu trích bị diễn đạt lại. Hai tỉ lệ này đúng do cách dựng, không phải số đo: lúc dựng, bộ thử đã bỏ mọi
mục bịa hay diễn đạt lại mà câu trích vẫn khớp nguyên văn, bằng chính phép so khớp này. Phần đo được là phép so khớp không
loại mục nào trong 80 mục có câu trích thật nhưng nội dung sai, và phần của LLM chấm: nó loại được cả ba lớp lỗi và loại
nhầm 0 tới 1 mục trên 80. LLM chấm trong bản thử dùng một prompt riêng, đọc toàn văn tài liệu và được quyền loại mục; máy
chấm của ứng dụng chỉ gắn nhãn và với tài liệu dài chỉ đọc vùng quanh câu trích, và chưa được đo theo cách này. Vì vậy hệ thống giao phần ngữ nghĩa cho người duyệt
và thêm máy chấm làm bước hỗ trợ. Ngưỡng 8 ký tự cũng thấp, và khi model nêu sai tên tài liệu thì mọi tài liệu của lượt
được tìm, nên một câu trích ngắn có thể khớp ở chỗ không liên quan.

**Cờ mâu thuẫn phụ thuộc model và thứ tự đọc.** Cờ chỉ có khi model nhận ra chỗ nói khác, và model chỉ thấy 120 ký tự
đầu của định nghĩa của tối đa 200 mục đã có; model không thấy các mục ngoài 200 mục đó nên không báo cờ cho chúng, và
chúng chỉ nhận được cờ do hệ thống tự gắn. Bộ mẫu đã vượt con số này sau hai lần đề xuất (203 mục). Cờ chỉ trỏ tới mục của khối hay lượt trước; hai chỗ nói khác nhau trong cùng một khối thì model chỉ gắn mức "các nguồn
nói khác nhau" cho mục. Vì vậy kết quả phụ thuộc thứ tự tên tệp: trong bộ mẫu,
hai tài liệu ghi hạn khác nhau rơi vào hai khối chỉ vì tệp cấu trúc database đứng giữa chúng. Ba lượt chạy bằng model mặc định cho 3, 5 và
3 cờ do model báo; chúng tôi chưa đo tỉ lệ bắt được và tỉ lệ báo nhầm. Cờ do hệ thống tự gắn dựa trên việc hai câu trích
chứa nhau, nên nó gắn cả cho mục trích cùng câu nhưng nói về điều khác; trong lượt chạy của kịch bản, một cờ như vậy còn
sinh tiếp một cờ nữa ở lần đề xuất thứ hai, và chúng tôi đã tắt việc sinh tiếp này sau lượt chạy. Cũng trong lượt đó,
một mục có trước cờ và nêu đúng điều đang bị báo nói khác đã được duyệt hàng loạt mà không có căn cứ; mã hiện tại gắn cờ
cho cả mục có trước, nhưng chưa được chạy lại với model thật. Một quyết định đóng mọi
cờ đang mở của mục, kể cả cờ vừa tới trong lúc người duyệt đang xem. Sau khi người duyệt sửa định nghĩa theo tài liệu
kia, mục vẫn trích câu cũ làm nguồn, vì nguồn của mục không sửa được. Cảnh báo chỉ tới agent từ bản chốt đầu tiên sau khi cờ tới; cờ mới, hay cờ đã đóng, là một thay đổi chưa chốt, nên màn
hình báo agent chưa thấy bản mới nhất. Agent chỉ thấy cảnh báo ở `xem_muc`; `tim`,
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
cấp lớp, tiên đề hay kiểm nhất quán; bản xuất OWL chỉ có lớp, thuộc tính và domain/range. Theo nghĩa của cộng đồng web ngữ nghĩa, đây là một ontology nhẹ.

**Dữ liệu gửi ra ngoài.** Tài liệu và cấu trúc database được gửi nguyên văn tới nhà cung cấp model đã chọn. Văn bản
trong tài liệu có thể chứa câu chỉ dẫn nhằm vào model; hệ thống không lọc chúng, và chỉ có phép kiểm câu trích cùng
người duyệt đứng sau.

**Chưa có đánh giá với tài liệu và người dùng thật.** Các con số trong bài lấy từ bộ tài liệu tự soạn và từng lượt chạy
đơn lẻ. Trong một bản thử trước khi có cờ mâu thuẫn, chúng tôi tự động đồng ý mọi mục đề xuất, chốt, rồi cho một agent
trả lời 42 câu qua MCP, 32 câu có đáp án trong tài liệu và 10 câu không có (`experiments/tn3_cau_hoi.json`; người soạn
câu hỏi và đáp án chuẩn `[cần kiểm]`). Câu trả lời không do người chấm: một LLM (model mặc định của `claude -p`) đọc câu
hỏi, đáp án chuẩn và câu trả lời, rồi gán một trong bốn nhãn đúng, thiếu, từ chối, sai; nhãn có được người kiểm lại hay không `[cần kiểm]`. Với 32 câu có
đáp án: 29 câu đúng, 1 câu sai, 2 câu từ chối nhầm, so với 30 câu đúng, 0 câu sai, 2 câu từ chối nhầm của một agent dùng RAG, ở
chi phí hơn gấp đôi; cả hai từ chối đúng 10/10 câu không có đáp án. Câu sai là hạn gửi hoá đơn, chỗ mà cờ mâu thuẫn nay đưa ra cho người duyệt; chúng tôi chưa chạy lại 32 câu sau thay
đổi này. Bộ tài liệu nhỏ là trường hợp
thuận lợi cho RAG. Ba phép đo còn thiếu là việc tiếp theo: người duyệt tốn bao nhiêu công cho mỗi mục, agent dùng bản
đã có người duyệt có sai ít hơn không, và bao nhiêu lỗ hổng được lấp sau mỗi lần chốt.

## Tài liệu tham khảo

Thông tin thư mục và mô tả lấy từ nguồn đã mở ngày 2026-12-01; [23], [24] và [25] mở ngày 2026-12-03. Đọc toàn văn: [3], [14], [17]; đọc phần chính: [5], [18],
[19], [20], [21]; tài liệu sản phẩm: [15], [16], [23], [24]; các bài còn lại, gồm [22], chỉ đọc trang tóm tắt.

1. Fathallah N., Nayyeri M., Yogi A. A., Thapa R. B., Tautenhahn H.-M., Schnurpel A., Staab S. *Retrieval-Augmented
   Generation of Ontologies from Relational Databases* (RIGOR). arXiv:2506.01232. Trang arXiv ghi bài được nhận ở ISWC 2026.
2. Mridul M. A., Talukder A., Seneviratne O. *GrOIL: Graph-Grounded Domain Ontology Induction with Constrained LLM
   Mediation.* arXiv:2608.22135, 2026. Có bản ACM, DOI 10.1145/3799682.3840910.
3. Yang Y., Chen G., He B., Zhao Y. *Grounded Knowledge Graph Extraction via LLMs: An Anchor-Constrained Framework with
   Provenance Tracking* (AEVS). Computers 15(3), 178, 2026.
4. Yang Y., Min S., Cai A., Wang X., Nishtha A., Sun S., YeckehZaare I., Malone T. W. *Human-AI Collaborative Ontology
   Editing: An LLM-Assisted Dashboard for Improving an Ontology of Work Activities.* Collective Intelligence Conference
   (CI '26), 2026, poster 2 trang.
5. Chong M., Zhang S., Fan J., Du X. *EvoOntology: A Self-Evolving Ontology Layer for Data Agents.* arXiv:2609.15779, 2026.
6. Duan Y. và 7 tác giả khác. *UniDataAgent: An Ontology-Grounded Agent for Enterprise Question-to-Report Automation.*
   arXiv:2609.27257, 2026. Được nhận ở ICDM 2026, Demo track.
7. Abolhasani M. S., Pan R. *Leveraging LLM for Automated Ontology Extraction and Knowledge Graph Generation* (OntoKGen).
   arXiv:2412.00608, 2024.
8. Toro S. và 29 tác giả khác. *Dynamic Retrieval Augmented Generation of Ontologies using Artificial Intelligence
   (DRAGON-AI).* Journal of Biomedical Semantics 15:19, 2024. DOI 10.1186/s13326-024-00320-3; arXiv:2312.10904.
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
23. Collate. *Ontology & Knowledge Graph* và *Ontology Studio* (tài liệu Collate AI 2.0, Collate 2.1). Tài liệu sản phẩm,
    https://docs.getcollate.io/ai-2-0/how-to-guides/ontology và
    https://docs.getcollate.io/ai-2-0/how-to-guides/ontology/studio, đọc ngày 2026-12-03. Ngày công bố 2026-11-17 lấy từ
    tin của bên thứ ba, chưa thấy trang công bố của Collate `[cần kiểm]`.
24. Léger M.-A. *AgentFlow+* (phiên bản 2.0, phần Ontology Studio). Trang sản phẩm, https://www.leger.ca/agentflowplus/,
    đọc ngày 2026-12-03. Video giới thiệu Ontology Studio (25 phút) được nêu trên trang; ngày video `[cần kiểm]`.
25. Lämmel R. *Continuous Ontology Assurance through External Resources: An Ontology Engineering Method with a Case
    Study in Software Language Engineering.* arXiv:2610.24322, 2026. Trang arXiv, đọc ngày 2026-12-03.
