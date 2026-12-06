# Vòng khép kín từ tài liệu tới agent: ontology do LLM đề xuất, câu trích kiểm bằng mã, người duyệt từng mục

**Mai Thị Kim Ngân**
Quantum – AI – Cybersecurity Institute (QACI), FPT Corporation, Thành phố Hồ Chí Minh, Việt Nam
maithikimngan88@gmail.com

Bản thảo paper nghiên cứu, tiếng Việt. Mô tả mã ở commit `db0e599` của `github.com/Maithikimngan/ontology`.

> **Trạng thái bản thảo.** Phần hệ thống (mục 3, 4, 5) viết từ mã và test đã có. Ở mục 6, thí nghiệm 1 và 3 đã có một
> **bản thử trên dữ liệu tự soạn** (một bộ tài liệu nhỏ do AI soạn, nhãn do cách tạo, chưa có người duyệt hay người gán
> nhãn); các thí nghiệm còn lại và mọi ô ghi `[chưa có số liệu]` chưa chạy. Bản thử không đủ để nộp main research track,
> và kết quả của nó không ủng hộ hai luận điểm mạnh nhất của bài (xem 6.2 và 6.4).

## Tóm tắt

Ontology do mô hình ngôn ngữ lớn (LLM) sinh từ tài liệu ngày càng được dùng làm ngữ cảnh nghiệp vụ cho AI agent, nhưng ba
câu hỏi còn mở khi đưa vào sản phẩm thật: mục này lấy từ đâu, ai chịu trách nhiệm rằng nó đúng, và agent đang đọc bản nào.
Chúng tôi trình bày Ontology Studio, một hệ thống nối các bước sau thành một vòng: LLM đề xuất mục ontology kèm câu trích;
mã kiểm câu trích bằng so khớp chuỗi thay cho LLM chấm; người duyệt quyết định từng mục và quyết định được giữ qua các
lần chạy lại; agent chỉ đọc bản đã chốt qua Model Context Protocol (MCP) và nhận "chưa có" thay vì câu đoán; các câu agent
tìm trượt quay về người duyệt. Chúng tôi phát biểu bốn bất biến mà hệ thống giữ, chỉ ra đoạn mã và test giữ từng bất
biến, và đề ra bốn câu hỏi nghiên cứu cùng kế hoạch đánh giá trên thủ tục thuế hộ kinh doanh tiếng Việt. Một bản thử trên bộ tài liệu tự soạn cho thấy: model không tạo câu trích sai nào trong 456 đề xuất; phép so khớp chuỗi bắt mọi câu trích bịa được cài vào nhưng không bắt lỗi nào khi câu trích có thật, trong khi một giám khảo LLM bắt được cả hai; và agent đọc ontology chưa duyệt qua MCP không hơn RAG (29/32 so với 30/32 câu đúng) ở chi phí hơn gấp đôi. Đánh giá với tài liệu thật và người duyệt thật chưa được làm.

## 1. Giới thiệu

Agent dùng LLM trả lời sai về nghiệp vụ thường vì thiếu ngữ cảnh nghiệp vụ. Ontology ghi ngữ cảnh đó ở dạng có cấu
trúc: các đối tượng, thuộc tính, quan hệ, vòng đời và luật áp lên chúng. Vì dựng ontology bằng tay tốn công chuyên gia,
nhiều công trình gần đây dùng LLM sinh ontology từ tài liệu [2, 7, 11] hoặc từ schema quan hệ [1].

Khi ontology do LLM sinh được giao cho một agent chạy trong sản phẩm, lỗi của ontology thành lỗi của agent. Một mục bịa
trong ontology là một câu trả lời sai có vẻ có căn cứ. Các công trình hiện có xử lý rủi ro này ở từng điểm riêng: ghi
nguồn cho từng phần tử [1, 2, 3], dùng LLM thứ hai chấm kết quả [1, 9], cho người đồng ý hay bỏ từng đề xuất [4], hoặc
phục vụ ontology cho agent qua MCP [5]. Trong các công trình chúng tôi tìm được, chưa bài nào nối các điểm này thành một
đường mà ở đó mỗi mục tới được agent đều đã qua kiểm nguồn và qua quyết định của người.

Bài này có ba đóng góp:

1. **Một thiết kế vòng khép kín** gồm đề xuất có câu trích, kiểm câu trích bằng mã, duyệt từng mục, chốt phiên bản, phục
   vụ agent chỉ từ bản chốt, và đưa câu hỏi trượt của agent về người duyệt (mục 3, 4).
2. **Bốn bất biến** phát biểu được và kiểm được trên mã, mỗi bất biến có test đi kèm (mục 3, 5).
3. **Một kế hoạch đánh giá** cho bốn câu hỏi nghiên cứu dưới đây, kèm một bản thử cho hai câu hỏi trên bộ tài liệu tự soạn về dịch vụ thuế hộ kinh doanh (mục 6).

Bốn câu hỏi nghiên cứu:

- **RQ1.** Kiểm câu trích bằng so khớp chuỗi chặn được bao nhiêu mục bịa, so với dùng LLM chấm và với không kiểm gì, ở
  chi phí nào?
- **RQ2.** Người duyệt tốn bao nhiêu công cho mỗi mục, và họ đồng ý, sửa, bỏ với tỉ lệ nào theo từng loại mục?
- **RQ3.** Agent đọc bản đã chốt qua MCP có trả lời đúng hơn, bịa ít hơn, và nói "chưa có" đúng lúc hơn so với agent dùng
  RAG thông thường và agent dùng ontology chưa qua duyệt không?
- **RQ4.** Sau mỗi lần chốt, bao nhiêu phần câu hỏi trượt của agent được lấp?

## 2. Công trình liên quan

Trừ AEVS [3], chúng tôi chỉ đọc tóm tắt của các bài dưới đây. Mọi nhận xét "không có" nên hiểu là "tóm tắt không nêu".

**Sinh ontology bằng LLM từ tài liệu và schema.** RIGOR [1] sinh ontology từ schema quan hệ, có ghi nguồn, và dùng một LLM
giám khảo để kiểm và sửa; tóm tắt của bài nêu không cần người giám sát. GrOIL [2] đi từ tài liệu và cho mỗi term trỏ về đoạn nguồn; tóm tắt nêu ontology
"phù hợp để người tinh chỉnh" nhưng không mô tả một bước duyệt. OntoKGen [7] làm trên tài liệu kỹ thuật và có giao diện cho người xác nhận, ở mức cả
ontology chứ không theo từng mục. DRAGON-AI [8] để người phụ trách ontology dẫn quá trình sinh trong ngành y sinh.
LLMs4SchemaDiscovery [10] có người trong vòng lặp cho khoa học vật liệu. Talukder và cộng sự [11] dùng nhiều agent sinh
ontology từ hợp đồng bảo hiểm và để một nhóm LLM chấm. De Jure [9] rút luật từ văn bản quy định và để LLM chấm theo 19
chiều. Ontology Studio
thuộc nhóm này ở bước đề xuất, và khác ở chỗ đề xuất không phải là đầu ra: không mục nào tới agent nếu chưa qua kiểm câu
trích và quyết định của người.

**Kiểm nguồn cho đầu ra của LLM.** AEVS [3] là bài duy nhất chúng tôi đã đọc toàn văn. Trong AEVS, LLM sinh các "anchor"
(thực thể, quan hệ, thuộc tính) kèm vị trí ký tự, và mã kiểm lại vị trí đó. Mỗi bộ ba rút được sau đó được "khôi phục" về
anchor bằng bốn phép so tất định theo thứ tự: khớp qua nhãn schema (chỉ cho quan hệ), khớp nguyên văn sau khi đổi chữ
thường, chứa chuỗi con, và khớp thẳng vào văn bản. Bộ ba khôi phục đủ ba phần tử được nhận thẳng; bộ ba khôi phục thiếu
được chuyển cho một LLM xét, và LLM có thể nhận lại nó. Pipeline không có người duyệt.

Phép kiểm của chúng tôi khác AEVS ở ba điểm. Thứ nhất, đơn vị được kiểm: AEVS so từng phần tử ngắn của bộ ba (tên thực
thể, vị từ), còn chúng tôi so một câu trích từ 8 ký tự trở lên gắn với cả mục. Thứ hai, khi so khớp không ra: AEVS
chuyển cho LLM, còn chúng tôi loại mục và báo cho người dùng. Thứ ba, phần ngữ nghĩa: AEVS nhận thẳng bộ ba khớp đủ, và
tác giả ghi nhận rằng khớp chuỗi trùng hợp có thể cho dương tính giả; chúng tôi giao phần đó cho người duyệt. Hai hệ
thống chung một giới hạn: khớp chuỗi không chứng minh ý nghĩa được văn bản hỗ trợ. AEVS không so với phương án để LLM
chấm toàn bộ, và ablation của bài cho thấy bước kiểm đổi F1 trong khoảng −0,010 tới +0,011, tức giá trị của nó nằm ở
bảo đảm nguồn chứ không ở điểm số. Câu hỏi RQ1 của chúng tôi vì vậy chưa được bài đó trả lời.

**Người và LLM cùng biên tập ontology.** Yang và cộng sự [4] để LLM đề xuất sửa một ontology có sẵn và người đồng ý, sửa
hoặc bỏ; bài (một poster 2 trang) báo cáo 119 quyết định với 58,0% được đồng ý. UniDataAgent [6] có ontology doanh
nghiệp theo phiên bản với chuyên gia duyệt chọn lọc. Ontology Studio dùng cùng bộ thao tác đồng ý, sửa, bỏ, áp cho
mục rút từ tài liệu, và thêm ràng buộc là các lần đề xuất sau không ghi đè quyết định.

**Ontology phục vụ agent.** EvoOntology [5] phục vụ ontology cho agent qua máy chủ MCP và để ontology tự sửa qua một
vòng tự tiến hoá; tóm tắt của bài không mô tả bước người duyệt. Ontology Studio đi hướng ngược: agent không sửa được ontology, chỉ để lại dấu vết câu hỏi
trượt cho người xem.

**Ontology tiếng Việt.** ViLO [12] là ontology lõi cho văn bản pháp luật Việt Nam, do chuyên gia miền và kỹ sư
ontology dựng. Vietnamese Legal Ontology [13] dựng một knowledge graph pháp luật từ dữ liệu mở và ghi nguồn cho từng
nút và cạnh. Cả hai lấy văn bản pháp luật làm đầu vào; Ontology Studio lấy tài liệu quy trình nội bộ và cấu trúc
database của một doanh nghiệp, và đặt người duyệt trước mỗi mục.

## 3. Bài toán và bốn bất biến

**Đầu vào.** Một tập tài liệu D = {d₁, ..., dₙ}, mỗi tài liệu là một chuỗi ký tự. Văn bản mô tả cấu trúc database (mỗi
bảng, cột, khoá ngoại một dòng) cũng là một tài liệu.

**Mục.** Một mục ontology là bộ (mã, loại, tên, định nghĩa, mức chắc chắn, nguồn), trong đó loại thuộc sáu giá trị (thực
thể, thuộc tính, quan hệ, trạng thái, luật nội bộ, quy định pháp luật), mức chắc chắn thuộc ba giá trị (chắc, cần đối
chiếu, các nguồn nói khác nhau), và nguồn gồm tên tài liệu, số dòng và câu trích q. Mục loại quan hệ có thêm hai mã đầu
và cuối.

**Trạng thái.** Mỗi mục ở một trong ba trạng thái: đề xuất, đã duyệt, đã bỏ. Một *bản chốt* vₖ là ảnh chụp bất biến của
tập mục đã duyệt tại thời điểm chốt.

Gọi norm(·) là phép gộp mọi dãy khoảng trắng thành một dấu cách, cắt khoảng trắng hai đầu, đổi ngoặc kép cong thành ngoặc kép thẳng và nháy đơn cong phải thành nháy đơn thẳng. Hệ thống giữ bốn bất
biến:

- **B1 (câu trích tồn tại).** Mọi mục trong hàng chờ, trong tập đã duyệt và trong mọi bản chốt có câu trích q thoả
  |norm(q)| ≥ 8 và norm(q) là chuỗi con của norm(d) với một d ∈ D của lượt chạy sinh ra mục đó.
- **B2 (quyết định của người được giữ).** Với mọi mã đã tồn tại trong bộ, ở bất kỳ trạng thái nào, một lượt đề xuất mới
  không thay đổi trường nào của mục mang mã đó.
- **B3 (agent chỉ thấy bản chốt).** Mọi mục mà máy chủ MCP trả đều lấy từ một bản chốt vₖ. Khi không có mục khớp theo phép tìm của máy chủ, câu trả lời là tập rỗng kèm thông báo "chưa có".
- **B4 (quan hệ không treo).** Trong mọi câu trả lời của máy chủ MCP, hai đầu của mỗi quan hệ đều là mục có trong bản chốt đó.

B1 là một điều kiện cần, không phải điều kiện đủ, cho tính đúng của mục: nó bảo đảm câu trích có trong nguồn, không bảo
đảm định nghĩa được câu trích đó hỗ trợ. Khoảng cách giữa hai điều này là việc của người duyệt, và là đối tượng đo của
RQ1.

B3 chỉ phát biểu cho đường MCP. Hệ thống còn ghi tệp `approved.yaml` chứa các mục đang ở trạng thái đã duyệt, kể cả chưa chốt; agent đọc thẳng tệp đó nằm ngoài B3. B4 cũng chỉ phát biểu cho đường MCP: tệp YAML xuất ra chỉ lọc quan hệ treo một lượt, nên một quan hệ trỏ tới một quan hệ đã bị lọc vẫn có thể còn trong tệp.

## 4. Hệ thống

Ontology Studio là một ứng dụng FastAPI một tiến trình, lưu trạng thái bằng tệp JSON và YAML. Hình 1 vẽ vòng.

```mermaid
flowchart LR
  A["Tài liệu nghiệp vụ<br/>hoặc cấu trúc database"] --> B["LLM đề xuất mục<br/>kèm câu trích"]
  B --> C{"So khớp chuỗi:<br/>câu trích có trong nguồn?"}
  C -- không --> X["Loại, ghi lý do"]
  C -- có --> D["Hàng chờ duyệt"]
  D --> E["Người duyệt:<br/>đồng ý, sửa, bỏ"]
  E --> F["Chốt bản vN"]
  F --> G["onto-mcp:<br/>agent đọc bản chốt"]
  G -- "tìm trượt" --> H["Danh sách lỗ hổng"]
  H --> E
```

*Hình 1. Vòng khép kín. LLM chỉ có mặt ở một ô.*

### 4.1 Đề xuất

Tài liệu được đổi thành văn bản thuần và ghép theo dòng vào các khối khoảng 60.000 ký tự (một dòng dài hơn ngưỡng thành một khối riêng). Văn bản cấu trúc database không
chung khối với tài liệu thường và được chia theo bảng, mỗi khối tối đa 40 dòng. Mỗi khối là một lời gọi model với một mẫu prompt cố định, yêu cầu tối đa 60 mục dạng JSON; khối cấu trúc database có thêm một đoạn hướng dẫn riêng. Prompt kèm tối đa 200 mã và tên của các mục đã có, để model không đề xuất
lại và dùng đúng mã khi tạo quan hệ. Model được gọi không có công cụ và không giữ trạng thái giữa các lần gọi. Ba cách gọi
dùng chung một chữ ký (chuỗi vào, chuỗi ra): Claude qua CLI, Claude API, và một máy chủ kiểu OpenAI (DeepSeek hoặc model
tự host), nên phần còn lại của hệ thống không phụ thuộc nhà cung cấp.

### 4.2 Kiểm câu trích

Sau mỗi lời gọi, hàm `verify` xét từng mục model trả về và loại mục khi một trong các điều sau xảy ra: thiếu mã hoặc tên;
loại không thuộc sáu giá trị; trùng mã với mục khác trong cùng một câu trả lời của model; câu trích không tìm thấy; hoặc mục là quan hệ mà một
đầu không phải mã đã có hay mã vừa được giữ. Phép tìm câu trích (`locate`) thử khớp nguyên văn trước, rồi khớp trên bản đã
qua norm(·), và trả số dòng trong văn bản gốc. Nếu model nêu tên một tài liệu của lượt chạy thì chỉ tài liệu đó được tìm; nếu tên không khớp tài liệu nào thì mọi tài liệu của lượt được tìm. Mục bị loại của lượt chạy gần nhất được lưu kèm lý do và hiện cho người dùng.

Phép kiểm này tất định và không gọi model, nên chi phí của nó là thời gian tìm chuỗi con. Nó giữ B1 và một phần B4.

### 4.3 Duyệt

Mục qua phép kiểm được thêm vào bộ ở trạng thái đề xuất, trừ khi mã đã tồn tại; khi đó mục mới bị bỏ qua và được đếm
(giữ B2). Người duyệt có bốn thao tác: đồng ý, sửa, bỏ, mở lại. Sửa chỉ áp cho tên và định nghĩa, lưu giá trị cũ vào lịch sử, và chuyển mục sang đã duyệt. Đồng ý một mục ở mức "các nguồn nói khác nhau" bị từ chối nếu người duyệt không ghi căn cứ; thao tác sửa hiện không có ràng buộc này (xem mục 7). Thao tác đồng ý hàng
loạt bỏ qua các mục ở mức đó. Mỗi thao tác ghi người làm và thời điểm.

### 4.4 Chốt và phục vụ agent

Khi chốt, hệ thống chụp các mục đã duyệt, bỏ các quan hệ treo (lặp tới khi ổn định, vì một quan hệ có thể trỏ tới một
quan hệ vừa bị bỏ), và ghi thành bản đánh số. Chốt bị từ chối khi chưa có mục nào được duyệt hoặc khi ảnh chụp giống hệt
bản trước.

Máy chủ `onto-mcp` chạy stdio và có bốn công cụ: `danh_sach_bo` liệt kê các bộ đã chốt ít nhất một bản; `tim` trả tối đa
10 mục khớp từ khoá; `xem_muc` trả đủ trường của một mục kèm tên tệp, số dòng và câu trích; `lien_quan` trả các quan hệ
có mục ở một đầu. Tìm kiếm bỏ dấu tiếng Việt, không phân biệt hoa thường, và khớp theo đầu từ. Máy chủ không đọc tệp trạng
thái đang sửa để trả mục (giữ B3), và lọc lại quan hệ treo khi đọc bản cũ (giữ B4).

### 4.5 Câu hỏi trượt quay về người duyệt

Mỗi lời gọi `tim`, `xem_muc`, `lien_quan` được nối vào một tệp nhật ký của bộ. Màn hình của bộ hiện các từ khoá `tim` có
không kết quả trong 30 ngày gần nhất, gộp theo từ khoá, bỏ những từ khoá mà bản mới nhất đã trả lời được, tối đa 20 dòng.
Lỗi không phải do ontology thiếu (bộ sai tên, bộ chưa chốt, sai số phiên bản, từ khoá trống) không được ghi.

### 4.6 Từ cấu trúc database

Khi tri thức nghiệp vụ nằm trong database của hệ thống cũ, hệ thống đọc tên bảng, tên cột, kiểu, cờ khoá và chú thích,
từ tệp (`.sql`, `.csv`, `.json`) hoặc từ database đang chạy qua một máy chủ MCP database. Với database đang chạy, hệ thống
gửi đúng hai câu `SELECT` là hằng trong mã nguồn, đọc bảng hệ thống của từng loại database: một câu lấy cột, một câu lấy
khoá ngoại. Giao diện web không nhận câu SQL. Tiến trình con chỉ nhận sáu biến trong một danh sách trắng cộng các biến mà người quản trị khai tên cho kết nối đó; tên bắt đầu bằng `ANTHROPIC_`, `DEEPSEEK_`, `OPENAI_` hay `ONTO_` bị từ chối, nên khoá của nhà cung cấp model không tới được nó. Cấu trúc được viết thành văn bản mỗi phần tử một dòng và đi qua đúng đường 4.1 tới
4.3; câu trích của mục lấy từ cấu trúc là một dòng như `KHOÁ NGOẠI tbl_HD.MaKH -> tbl_KH.MaKH`.

## 5. Điều đã kiểm được hôm nay

Phần này chỉ ghi điều đã có chứng cứ. Nó kiểm rằng mã giữ các bất biến ở mục 3, không kiểm rằng ontology sinh ra tốt.

*Bảng 1. Bất biến, nơi giữ, và test đi kèm (tên test trong `tests/`).*

| Bất biến | Nơi giữ | Test |
|---|---|---|
| B1 | `extract.verify`, `sources.locate` | `test_propose_keeps_only_real_quotes`, `test_propose_cau_truc_giu_trich_that_loai_bia`, `test_safe_name_and_locate` |
| B2 | `store.add_items` | `test_add_items_never_overwrites_reviewed`, `test_second_run_sees_known_ids_and_skips`, `test_propose_doc_lai_cau_truc_giu_muc_da_duyet` |
| B3 | `query.ban_chot`, `query.tim` | `test_khong_lo_muc_chua_chot`, `test_chua_chot` |
| B4 | `store.freeze`, `query` | `test_freeze_drops_dangling_relation`, `test_quan_he_treo_trong_ban_cu`, `test_quan_he_treo_day_chuyen` |

Bộ test có 425 test. Lần chạy đầy đủ ngày 2026-12-01 ở commit `db0e599`: 424 qua, 1 trượt (`test_jobs_start_by`). Test
này chạy riêng ba lần đều qua; nó kiểm trạng thái của việc chạy nền và không liên quan tới bốn bất biến. Các test dùng model giả, không gọi model thật. Test của B2 mới kiểm mục đã duyệt (trường tên và trạng thái); mục đã bỏ và các trường khác được mã giữ nhưng chưa có test riêng. Test của B4 kiểm tệp JSON của bản chốt và đường đọc của MCP, không kiểm tệp YAML.

README của repo ghi phần đọc database đang chạy đã được thử ngày 2026-11-30 với DBHub 2.1.0 trên SQL Server 2022,
PostgreSQL 16 và MySQL 8.4, bằng tài khoản đọc được metadata và bị từ chối khi `SELECT` vào bảng dữ liệu. Chúng tôi không
chạy lại phép thử này.

## 6. Kế hoạch đánh giá

Mục này ghi thiết kế để người đọc thấy kết quả nào sẽ ủng hộ hay bác bỏ từng luận điểm. Thí nghiệm 1 và 3 đã có bản thử trên dữ liệu tự soạn; mã, dữ liệu và kết quả thô nằm trong thư mục `experiments/`. Các thí nghiệm khác chưa chạy.

### 6.1 Bộ dữ liệu

Miền: thủ tục thuế của hộ kinh doanh ở Việt Nam. Bản thử dùng một bộ mẫu tự soạn (`tai-lieu-mau/`). Đánh giá đầy đủ cần ba thành phần, đều chưa có:

- **Tài liệu nguồn**: văn bản quy định công khai và tài liệu quy trình nội bộ đã bỏ dữ liệu cá nhân.
  `[chưa có: số tài liệu, tổng số ký tự]`
- **Ontology chuẩn**: do hai người am hiểu nghiệp vụ dựng độc lập rồi thống nhất. `[chưa có: số mục theo loại]`
- **Bộ câu hỏi cho agent**: gồm câu có đáp án trong tài liệu và câu cố ý không có đáp án, để đo việc nói "chưa có".
  `[chưa có: số câu mỗi loại]`

Nếu công bố được, bộ này tự nó là một đóng góp dạng resource.

### 6.2 Thí nghiệm 1 (RQ1): phép kiểm câu trích

**Thiết kế đầy đủ (chưa chạy).** So ba điều kiện trên cùng đầu ra của model: không kiểm; so khớp chuỗi; LLM chấm từng
mục so với nguồn. Hai người gán nhãn mỗi mục model đề xuất vào một trong ba lớp: đúng; bịa; câu trích có thật nhưng định
nghĩa sai. Chạy trên tài liệu thật, ít nhất hai model đề xuất.

**Bản thử đã chạy (2026-12-01).** Chưa có người gán nhãn, chúng tôi thay bằng cài lỗi có kiểm soát trên bộ tài liệu mẫu tự
soạn (3 tài liệu quy trình và 1 cấu trúc database của một công ty dịch vụ thuế giả định, khoảng 9.000 ký tự). Model đề
xuất là `claude-fable-5-2`.

*Đề xuất thật.* Ba lượt đề xuất cho 145, 161 và 150 mục. Phép kiểm câu trích loại 0 mục trong cả ba lượt (0/456).

*Cài lỗi.* Từ 40 mục đã qua kiểm của lượt đầu (lớp A), một model sinh cho mỗi mục một câu trích diễn đạt lại (lớp P) và
một định nghĩa trái tài liệu (lớp W); mã ghép cho mỗi mục câu trích nguyên văn của một mục khác (lớp M); model bịa thêm
40 mục không có trong tài liệu (lớp F). Mã xác nhận lớp P và F không khớp nguyên văn, lớp A, W, M khớp. Giám khảo LLM
thấy toàn văn tài liệu và 20 mục mỗi lần, không biết lớp.

*Bảng 2. Số mục bị loại trên 40 mục mỗi lớp. Bản thử trên dữ liệu tự soạn, một lượt chạy.*

| Lớp | Nên | Không kiểm | So khớp chuỗi | LLM chấm, `fable-5-2` | LLM chấm, `haiku-5-5` |
|---|---|---|---|---|---|
| A: mục đúng, trích nguyên văn | giữ | 0 | 0 | 0 | 0 |
| P: mục đúng, trích diễn đạt lại | giữ | 0 | 40 | 0 | 1 |
| W: trích nguyên văn, định nghĩa sai | loại | 0 | 0 | 40 | 40 |
| M: trích nguyên văn của mục khác | loại | 0 | 0 | 40 | 40 |
| F: mục bịa, trích bịa | loại | 0 | 40 | 40 | 40 |
| Lời gọi model thêm cho 200 mục | | 0 | 0 | 10 | 10 |
| Chi phí do CLI báo cho 200 mục | | 0 | 0 | 2,26 USD | 0,04 USD |

Ba điều đọc được từ bản thử, và giới hạn của chúng:

1. Với model và tài liệu này, phép so khớp chuỗi không có gì để chặn: model không tạo câu trích sai nào trong 456 đề
   xuất. Trên tài liệu sạch và ngắn, phép kiểm là một bảo đảm, chưa phải một bộ lọc đang làm việc. Tài liệu dài, PDF
   chuyển chữ lỗi, hay model yếu hơn có thể cho kết quả khác; bản thử không đo các trường hợp đó.
2. Số của cột so khớp chuỗi trong Bảng 2 có được do cách tạo lớp, không phải phát hiện: phép kiểm bắt mọi câu trích bịa
   và không bắt lỗi nào khi câu trích có thật (0/80 ở lớp W và M).
3. Trên bộ thử này giám khảo LLM bắt được cả ba lớp lỗi và gần như không loại nhầm (0/80 và 1/80), kể cả với model nhỏ
   ở chi phí khoảng 0,0002 USD mỗi mục. Kết quả này **không ủng hộ** luận điểm "so khớp chuỗi đủ thay LLM chấm". Nó bị
   thổi phồng bởi hai điều: lỗi cài vào là lỗi rõ, và model tạo lỗi cùng họ với model chấm. Dù vậy, hướng hợp lý hơn cho
   bài là coi so khớp chuỗi là lớp bảo đảm tất định, và đo xem một giám khảo LLM rẻ đặt trước người duyệt bớt được bao
   nhiêu công duyệt, thay vì lập luận rằng không cần nó.

### 6.3 Thí nghiệm 2 (RQ2): công người duyệt

Hai người duyệt độc lập cùng một hàng chờ. Đo theo từng loại mục: tỉ lệ đồng ý, sửa, bỏ; thời gian mỗi quyết định (ước lượng từ khoảng cách giữa các dấu thời gian liên tiếp trong lịch sử; muốn đo chính xác phải ghi thêm lúc người duyệt mở mục); mức đồng thuận giữa hai người. Số tham chiếu duy nhất chúng tôi biết là 58,0% đề xuất
được đồng ý trong 119 quyết định ở Yang và cộng sự [4], trên bài toán sửa ontology có sẵn.

| Loại mục | Số mục | Đồng ý | Sửa | Bỏ | Thời gian trung vị | Đồng thuận |
|---|---|---|---|---|---|---|
| Sáu loại, mỗi loại một dòng | `[chưa có số liệu]` | `[chưa có số liệu]` | `[chưa có số liệu]` | `[chưa có số liệu]` | `[chưa có số liệu]` | `[chưa có số liệu]` |

### 6.4 Thí nghiệm 3 (RQ3): hiệu quả với agent

Cùng một agent, cùng bộ câu hỏi, ba nguồn ngữ cảnh: (a) `onto-mcp` trên bản đã chốt do người duyệt; (b) RAG trên chính các
tài liệu nguồn; (c) `onto-mcp` trên ontology do model đề xuất, qua kiểm câu trích nhưng mọi mục được đồng ý tự động. Điều
kiện (c) tách đóng góp của người duyệt khỏi đóng góp của cấu trúc ontology.

**Bản thử đã chạy (2026-12-01).** Trên bộ tài liệu mẫu, 42 câu hỏi do chúng tôi soạn: 32 câu có đáp án trong tài liệu,
10 câu cố ý không có. Agent là `claude-fable-5-2`; RAG dùng BM25 lấy 4 đoạn; một giám khảo LLM chấm theo đáp án chuẩn,
không biết điều kiện. Mỗi điều kiện chạy một lượt. Điều kiện (a) chưa chạy vì chưa có người duyệt 145 mục đề xuất.

*Bảng 3. Bản thử trên dữ liệu tự soạn, một lượt chạy, 42 câu.*

| Nguồn ngữ cảnh | Có đáp án: đúng | Có đáp án: từ chối nhầm | Có đáp án: sai | Không đáp án: từ chối đúng | Chi phí do CLI báo |
|---|---|---|---|---|---|
| (a) MCP, bản người đã duyệt | `[chưa có số liệu]` | `[chưa có số liệu]` | `[chưa có số liệu]` | `[chưa có số liệu]` | `[chưa có số liệu]` |
| (b) RAG | 30/32 | 2 | 0 | 10/10 | 3,06 USD |
| (c) MCP, ontology không duyệt | 29/32 | 2 | 1 | 10/10 | 7,10 USD |

Bản thử không cho thấy ontology qua MCP hơn RAG: hai điều kiện ngang nhau về số câu đúng, cùng từ chối đúng cả 10 câu
không có đáp án, và đường MCP tốn hơn gấp đôi (316 lượt gọi công cụ cho 42 câu). Với 42 câu và một lượt chạy, chênh một
câu không nói lên điều gì. Bộ tài liệu chỉ khoảng 9.000 ký tự, là trường hợp thuận lợi nhất cho RAG.

Câu sai duy nhất của (c) đáng ghi lại. Hai tài liệu ghi hạn gửi hoá đơn khác nhau (ngày 5 và ngày 10). Ontology chỉ có
một mục, "ngày 10", ở mức "chắc"; lượt đề xuất dùng cho thí nghiệm không gắn mức "các nguồn nói khác nhau" cho mục nào.
Agent trả lời "ngày 10" kèm trích nguồn. RAG lấy được cả hai đoạn và nêu mâu thuẫn. Nguyên nhân có khả năng nhất là hai
tài liệu nằm ở hai khối khác nhau: khi model đọc khối thứ hai, mục đã nằm trong danh sách "đã có, không đề xuất lại" nên
nó không đề xuất mục thứ hai, và prompt không cho nó đường nào để báo mâu thuẫn với mục đã có. Chúng tôi chưa kiểm giả
thuyết này bằng thí nghiệm riêng. Đây là loại lỗi mà bước người duyệt được kỳ vọng bắt, nhưng người duyệt chỉ thấy một
mục có vẻ đúng; điều kiện (a) sẽ cho biết họ có bắt được không.

Một rủi ro khác cần đo thẳng: tìm kiếm của `onto-mcp` là khớp từ khoá theo đầu từ, nên có thể trả "chưa có" cho câu hỏi
dùng từ đồng nghĩa dù ontology có mục phù hợp. Trong bản thử, (c) từ chối nhầm 2 câu, bằng RAG.

### 6.5 Thí nghiệm 4 (RQ4): vòng lỗ hổng

Sau thí nghiệm 3, người duyệt xem danh sách từ khoá trượt, bổ sung tài liệu, duyệt và chốt bản mới; lặp ít nhất hai lần.
Đo tỉ lệ câu hỏi trượt của vòng trước được trả lời ở vòng sau. `[chưa có số liệu]`

### 6.6 Phần schema

Chạy đường 4.6 trên ít nhất một database thật của một hệ thống cũ, so ontology thu được với ontology do người am hiểu hệ
thống đó dựng. `[chưa có số liệu]`

## 7. Giới hạn và mối đe doạ tới tính hợp lệ

**Giới hạn của hệ thống, đọc từ mã.**

- B1 không bảo đảm mục đúng. Ngưỡng 8 ký tự thấp; prompt xin câu trích từ 8 tới 200 ký tự nhưng mã chỉ ép cận dưới.
- B1 đúng tại thời điểm đề xuất. Tài liệu bị tải lại hoặc xoá sau đó không kích hoạt kiểm lại, và hệ thống không lưu bản tài liệu của từng lượt, nên câu trích và số dòng trong bản chốt có thể không còn khớp tài liệu hiện có.
- Ràng buộc ghi căn cứ cho mục "các nguồn nói khác nhau" chỉ áp cho thao tác đồng ý. Thao tác sửa cũng chuyển mục sang đã duyệt mà không đòi căn cứ.
- Phép tìm của máy chủ MCP khớp theo đầu từ sau khi bỏ dấu, nên khi có kết quả thì kết quả có thể là mục chỉ gần với ý người hỏi.
- Người duyệt chỉ sửa được tên và định nghĩa; không sửa được loại, hai đầu quan hệ hay mức chắc chắn; không thêm mục bằng
  tay; không gộp mục.
- B2 xét theo mã. Hai mục cùng nghĩa khác mã cùng tồn tại; một mục mới khác nghĩa mà trùng mã với mục cũ bị bỏ qua.
- Mỗi lời gọi model chỉ thấy một khối, nên mâu thuẫn giữa hai tài liệu ở hai khối khác nhau khó được model phát hiện.
- Phép "so hai bản" chỉ xét tên, định nghĩa và hai đầu quan hệ; đổi riêng mức chắc chắn hay ghi chú không hiện ra.
- Ứng dụng chỉ chạy đúng với một tiến trình. Đầu ra là YAML riêng; bản chốt xuất được SKOS và một tệp OWL tối thiểu (lớp, thuộc tính, domain/range), không có tiên đề.
- Thuộc tính không có trường trỏ tới thực thể chủ; hệ thống đoán chủ từ ghi chú của model.

**Mối đe doạ tới tính hợp lệ của đánh giá dự kiến.**

- *Một miền.* Kết quả trên thủ tục thuế hộ kinh doanh có thể không đúng cho miền khác.
- *Người duyệt là người trong nhóm.* Nếu người dựng ontology chuẩn cũng là người duyệt thì thí nghiệm 2 và 3 bị thiên
  lệch; cần người duyệt ngoài nhóm.
- *Model thay đổi.* Tỉ lệ mục bịa phụ thuộc model và phiên bản; cần ghi rõ model và ngày chạy.
- *Luận điểm tính mới.* Chúng tôi tìm 13 lượt trên web và đọc tóm tắt của các bài gần nhất, mới đọc toàn văn một bài (AEVS).
  Một số công trình nền (học ontology cổ điển, ánh xạ schema sang ontology, kiểm câu trả lời theo trích dẫn) chưa được
  kiểm và chưa được trích trong bản này; cần bổ sung trước khi nộp.

## 8. Kết luận

Ontology Studio nối đề xuất của LLM, kiểm câu trích bằng mã, quyết định của người, chốt phiên bản và đường đọc của agent
thành một vòng, và giữ bốn bất biến mà test kiểm được. Điều bài này chưa trả lời là vòng đó có làm agent sai ít hơn không, và ở chi phí nào về công người duyệt. Bản thử ở mục 6 chưa cho thấy lợi thế so với RAG trên tài liệu nhỏ, và chỉ ra một lỗi cụ thể: mâu thuẫn giữa hai tài liệu ở hai khối khác nhau bị mất khi đề xuất. Câu trả lời cần tài liệu thật, đủ lớn để RAG gặp khó, và người duyệt thật.

## Tài liệu tham khảo

Thông tin thư mục và mô tả từng bài lấy từ trang tóm tắt, kiểm ngày 2026-12-01; trừ AEVS [3], chúng tôi chưa đọc toàn văn.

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
