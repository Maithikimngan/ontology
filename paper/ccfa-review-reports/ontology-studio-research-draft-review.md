# Review: Vòng khép kín từ tài liệu tới agent (bản thảo paper nghiên cứu)

## 1. Review Information

- **Template:** ccfa-review-1. **Mode:** full (scientific + writing). **Detail:** detailed. **Rubric:** generic-7.
- **Bài:** `2-paper-nghien-cuu.md`, bản ngày 2026-12-01, mô tả mã ở commit `db0e599`.
- **Loại đóng góp:** system paper kèm kế hoạch đánh giá và một bản thử (pilot).
- **Nơi nộp:** chưa chọn. Điểm dưới đây chấm theo chuẩn main research track của một hội nghị web ngữ nghĩa hoặc
  NLP ứng dụng, vì đó là mục tiêu bài tự nêu. Bài tự ghi là chưa đủ để nộp track đó.
- **Đã đọc:** toàn bộ bài; `studio/extract.py` (hàm `chunks`, `propose`, `verify`); kết quả thô trong
  `experiments/ket-qua/`; bộ `tai-lieu-mau/`. Đã chạy lại `extract.chunks` trên workspace `luot1` để kiểm một giả
  thuyết của bài (xem C004).
- **Tìm tài liệu:** một agent Claude tìm trên web ngày 2026-12-01 (29 truy vấn, khoảng 45 trang được mở, phần lớn
  chỉ đọc tóm tắt). Một model Gemini qua Antigravity đọc độc lập hồ sơ `NOVELTY_DOSSIER.md`; kết quả ghi ở mục 8.
- **Chưa kiểm:** quy định định dạng, số trang, ẩn danh của nơi nộp (chưa có nơi nộp); toàn văn của hầu hết bài liên
  quan; lời ghi thử DBHub trong README.
- **Giới hạn của người chấm:** người chấm là Claude, cùng họ model với model đã viết bản thảo và chạy bản thử.

## 2. Expected Review Outcome

**Kết luận: chưa nộp main research track được (reject ở trạng thái hiện tại); phần hệ thống đủ cho một demo hoặc
system/resource paper.** Ba lý do quyết định:

1. Hai luận điểm thực nghiệm mạnh nhất không có chứng cứ ủng hộ, và bản thử của chính bài đi ngược chúng [C001].
2. Điều kiện quan trọng nhất của thí nghiệm 3, ontology đã được người duyệt, chưa chạy; RQ2 và RQ4 chưa có số nào
   [C002].
3. Từng thành phần của vòng đã có trong công trình 2026 mà bài chưa trích, trong đó Plant Memory làm bốn trên sáu
   chặng của vòng [C005].

Giá trị có thật: thiết kế rõ, bốn bất biến phát biểu được và có test, phần giới hạn viết thẳng, và bài báo cáo cả
kết quả bất lợi cho mình. Mức tin cậy của kết luận: 4/5.

## 3. Desk Rejection Assessment

| Hạng mục | Kết quả | Căn cứ |
|---|---|---|
| Hoàn chỉnh để chấm | Concern | Mục 6 còn các ô `[chưa có số liệu]`; khối "Trạng thái bản thảo" ở đầu bài; đơn vị tác giả còn để chỗ trống [C009] |
| Ngôn ngữ và định dạng | Concern | Bài viết bằng tiếng Việt, Markdown; các hội nghị quốc tế cần tiếng Anh và mẫu LaTeX |
| Phù hợp chủ đề | Pass | Ontology learning bằng LLM, người trong vòng lặp, phục vụ agent |
| Số trang, ẩn danh, phụ lục | Not assessed | Chưa có nơi nộp |

## 4. Summary And Contributions

Bài mô tả Ontology Studio: LLM đề xuất mục ontology kèm câu trích nguyên văn; mã loại mục nào có câu trích không
tìm thấy trong nguồn bằng so khớp chuỗi; người duyệt từng mục và quyết định không bị lượt chạy sau ghi đè; các mục
đã duyệt được chốt thành bản đánh số; agent chỉ đọc bản chốt qua MCP và nhận "chưa có" khi không có kết quả; từ
khoá agent tìm trượt hiện lại cho người duyệt. Đầu vào gồm tài liệu và metadata của schema database.

Bài nêu ba đóng góp: thiết kế vòng (mục 3, 4); bốn bất biến B1 tới B4 có test (mục 3, 5); kế hoạch đánh giá bốn
câu hỏi nghiên cứu kèm bản thử cho RQ1 và RQ3 (mục 6). Đóng góp chính là thiết kế vòng; bất biến và bản thử là
phần hỗ trợ.

## 5. Strengths

1. **Bất biến viết được thành mệnh đề và trỏ được tới mã.** Mục 3 định nghĩa norm(·) và B1 tới B4; Bảng 1 nối từng
   bất biến với hàm và tên test. Người đọc kiểm được, điều mà nhiều system paper không cho.
2. **Bài tự giới hạn phạm vi bất biến.** Mục 3 nói B3 và B4 chỉ đúng trên đường MCP và nêu tệp `approved.yaml` là
   đường ra thứ hai; mục 5 nói test nào chưa phủ gì. Đây là mức trung thực hiếm gặp.
3. **Báo cáo kết quả bất lợi.** Mục 6.2 ghi rõ bản thử không ủng hộ luận điểm "so khớp chuỗi đủ thay LLM chấm";
   mục 6.4 ghi ontology qua MCP không hơn RAG và tốn hơn gấp đôi.
4. **Điều kiện (c) của thí nghiệm 3 là thiết kế đúng.** Ontology đã qua kiểm câu trích nhưng không ai duyệt tách
   được đóng góp của người duyệt khỏi đóng góp của cấu trúc. Phần tìm tài liệu không thấy bài nào đo riêng điều
   này.
5. **Tìm ra một lỗi cụ thể của hệ thống.** Mâu thuẫn "ngày 5 và ngày 10" bị mất khi đề xuất (mục 6.4) là một phát
   hiện có giá trị hơn một con số trung bình.
6. **Chạy lại được.** Mã, bộ tài liệu mẫu, bộ câu hỏi và kết quả thô có trong `experiments/`.

## 6. Major Concerns

### C001: Hai luận điểm thực nghiệm chính không được chứng cứ ủng hộ

Type: unsupported_claim
Severity: critical
Location: Tóm tắt ("so khớp chuỗi thay cho LLM chấm"); mục 1, RQ1 và RQ3; mục 6.2 Bảng 2; mục 6.4 Bảng 3
Evidence: Bảng 2: so khớp chuỗi loại 0/80 mục có câu trích thật nhưng nội dung sai, và loại nhầm 40/40 mục đúng có câu trích diễn đạt lại; LLM chấm loại 80/80 và loại nhầm 0 tới 1 trên 80. Bảng 3: RAG 30/32, MCP 29/32, cùng 10/10 câu từ chối đúng, MCP 7,10 USD so với 3,06 USD.
Countercheck: Bài không khẳng định hai luận điểm này là đã chứng minh; mục 6.2 điểm 3 và mục 6.4 nói thẳng là bản thử không ủng hộ. Vì vậy đây không phải khẳng định sai. Vấn đề còn lại là khung của bài (tiêu đề, tóm tắt, Hình 1, đóng góp 1) vẫn dựng trên lựa chọn "không dùng LLM chấm" trong khi chứng cứ duy nhất chỉ theo hướng ngược.
Judgment: Với một research paper, lý do để tin thiết kế này tốt hơn phương án thay thế chưa có. Người chấm sẽ dùng chính Bảng 2 và Bảng 3 để bác bài.
Criterion: Evidence, Significance
Resolution: Đổi luận điểm: so khớp chuỗi là lớp bảo đảm tất định về nguồn, không thay cho phép kiểm ngữ nghĩa; thêm câu hỏi "một LLM chấm rẻ đặt trước người duyệt bớt được bao nhiêu công duyệt" và đo nó. Với RQ3, đo trên bộ tài liệu đủ lớn để RAG không đọc được hết.
Status: unresolved

### C002: Phép so sánh quyết định chưa chạy

Type: unsupported_claim
Severity: critical
Location: Mục 6.3; mục 6.4 Bảng 3 dòng (a); mục 6.5; mục 6.6
Evidence: Dòng (a) "MCP, bản người đã duyệt" toàn `[chưa có số liệu]`. RQ2 (công người duyệt), RQ4 (vòng lỗ hổng) và phần schema chưa có số nào.
Countercheck: Mục 6.4 có giải thích lý do (chưa có người duyệt 145 mục). Không có số liệu nào ở chỗ khác trong bài hay trong `experiments/ket-qua/` bù cho phần này.
Judgment: Đóng góp riêng của bài so với các hệ thống tự động là bước người duyệt. Chưa có phép đo nào về bước đó, nên luận điểm trung tâm chưa được thử.
Criterion: Evidence
Resolution: Chạy điều kiện (a) với ít nhất hai người duyệt không thuộc nhóm tác giả; ghi thời gian mỗi quyết định; báo cáo đồng thuận.
Status: unresolved

### C003: Thiết kế bản thử làm kết quả khó diễn giải

Type: confirmed_flaw
Severity: major
Location: Mục 6.2 ("Cài lỗi"); mục 6.4 ("Bản thử đã chạy")
Evidence: Nhãn sinh ra từ cách tạo lớp, không có người gán. Model tạo lỗi và model chấm cùng họ. Bộ tài liệu khoảng 9.000 ký tự do AI soạn; 42 câu hỏi do cùng nguồn soạn; đáp án do một LLM chấm; mỗi điều kiện một lượt chạy, không có khoảng tin cậy. Với 9.000 ký tự, BM25 lấy 4 đoạn đã phủ phần lớn bộ tài liệu.
Countercheck: Bài nêu gần hết các điểm này (mục 6.2 điểm 2 và 3, mục 6.4 đoạn sau Bảng 3). Chỗ chưa nêu: câu hỏi và tài liệu cùng một tác giả là AI, và giám khảo chấm đáp án cũng là LLM cùng họ.
Judgment: Bảng 2 và Bảng 3 chỉ dùng được như phép thử khói. Kết luận "LLM chấm gần như hoàn hảo" nhiều khả năng bị thổi phồng; kết luận "MCP ngang RAG" không khái quát được sang tài liệu lớn.
Criterion: Soundness
Resolution: Tài liệu thật; lỗi lấy từ đầu ra thật của model do người gán nhãn; model chấm khác họ với model đề xuất; ít nhất ba lượt chạy và khoảng tin cậy; một phần đáp án do người chấm lại.
Status: unresolved

### C004: Giải thích cho lỗi mất mâu thuẫn chưa đủ và mâu thuẫn với mô tả ở mục 4.1

Type: clarification
Severity: major
Location: Mục 6.4 đoạn "Câu sai duy nhất của (c)"; mục 4.1; mục 7 gạch đầu dòng "Mỗi lời gọi model chỉ thấy một khối"
Evidence: Mục 4.1 nói tài liệu được ghép vào khối khoảng 60.000 ký tự, mà cả bộ chỉ khoảng 9.000 ký tự, nên người đọc sẽ kết luận hai tài liệu phải nằm chung một khối. Tôi chạy lại `extract.chunks` trên workspace `luot1`: có 4 khối. Khối 1 chỉ chứa `chinh-sach-noi-bo.md` (có "ngày 10"); khối 2 và 3 là cấu trúc database; khối 4 chứa hai tệp quy trình (có "ngày 5"). Nguyên nhân: tài liệu được xếp theo tên, tệp cấu trúc database đứng giữa và buộc đóng khối đang ghép (`_flush_normal()` trong `studio/extract.py`).
Countercheck: Tiền đề của bài (hai tài liệu ở hai khối khác nhau) đúng. Phần còn lại của giả thuyết, rằng danh sách "mã đã có" khiến model không đề xuất lại, vẫn chưa được kiểm; bài có nói điều này.
Judgment: Người đọc cẩn thận sẽ nghi cả phát hiện vì nó trông như trái với mục 4.1. Ngoài ra đây là một lỗi thiết kế nặng hơn bài mô tả: thứ tự tên tệp quyết định hai tài liệu nhỏ có được model đọc cùng nhau hay không.
Criterion: Soundness, Clarity
Resolution: Ghi rõ cách chia khối đã xảy ra trong lượt chạy; chạy một phép thử đổi tên tệp để hai tài liệu chung khối và xem model có gắn mức "các nguồn nói khác nhau" không; nêu trong mục 7 rằng tệp cấu trúc đứng giữa làm tách khối.
Status: unresolved

### C005: Luận điểm tính mới chưa đối chiếu với các công trình gần nhất

Type: unsupported_claim
Severity: major
Location: Mục 1 đoạn 2 ("chưa bài nào nối các điểm này thành một đường"); mục 2; mục 7 ("Luận điểm tính mới")
Evidence: Phần tìm tài liệu ngày 2026-12-01 thấy các bài chưa được trích: Plant Memory (arXiv 2610.19131) có chứng cứ theo từng fact, hàng chờ duyệt, giữ quyết định qua các lần dựng lại, phục vụ agent qua MCP; LMKG (AKBC 2026), "Every Edge Needs a Quote" (arXiv 2610.32781) và ClimateKG (arXiv 2610.32725) đều kiểm câu trích nguyên văn bằng so khớp tất định; Colrows (tài liệu sản phẩm) có hàng "Agent semantic gap" mở khi agent tìm trượt; NVIDIA Auto Ontology có chứng nhận của chuyên gia và công cụ MCP kiểm câu hỏi trả lời được hay không.
Countercheck: Không bài hay hệ thống nào trong số tìm được làm trọn vòng, nên câu của bài còn đúng theo nghĩa đen. Bài cũng tự ghi là mới đọc tóm tắt. Các mô tả trên do agent tìm kiếm đọc, phần lớn ở mức tóm tắt; tôi chưa mở lại từng trang.
Judgment: B1 không còn là điểm mới về kỹ thuật. Điểm mới còn lại là tổ hợp: không mục nào tới agent nếu chưa qua cả kiểm câu trích lẫn quyết định của người, và MCP chỉ đọc bản chốt bất biến. Bài cần nói đúng như vậy và so từng chặng với Plant Memory.
Criterion: Novelty
Resolution: Thêm các bài trên vào mục 2 và một bảng so theo chặng của vòng; sửa các mô tả ở C008; đọc toàn văn ít nhất Plant Memory, LMKG và EvoOntology.
Status: unresolved

### C006: Thiết kế "trùng mã thì bỏ qua" xung đột với mức "các nguồn nói khác nhau"

Type: confirmed_flaw
Severity: major
Location: Mục 3 (B2); mục 4.1 ("Prompt kèm tối đa 200 mã... để model không đề xuất lại"); mục 4.3; mục 6.2 ("Đề xuất thật")
Evidence: Trong 456 đề xuất của ba lượt, không mục nào được gắn mức "các nguồn nói khác nhau", dù bộ tài liệu có một mâu thuẫn được cài sẵn. B2 bảo đảm mục đã có không bị đổi, và prompt bảo model đừng đề xuất lại mục đã có.
Countercheck: Mục 7 có nêu "mâu thuẫn giữa hai tài liệu ở hai khối khác nhau khó được model phát hiện". Bài không nêu rằng chính cơ chế giữ B2 loại bỏ đường để mâu thuẫn hiện ra, và ràng buộc "phải ghi căn cứ" ở mục 4.3 vì vậy chưa từng được kích hoạt trong thực nghiệm.
Judgment: Tính năng dành cho trường hợp rủi ro nhất (hai nguồn nói khác nhau) hiện không có đường vào khi hai nguồn nằm ở hai khối. Người duyệt chỉ thấy một mục ở mức "chắc".
Criterion: Soundness
Resolution: Cho model một đường báo "mục đã có mâu thuẫn với khối này" mà không ghi đè mục (ví dụ một đề xuất loại "cờ mâu thuẫn" gắn vào mã cũ), rồi đo lại.
Status: unresolved

## 7. Minor And Presentation Concerns

### C007: Mục 6 trộn kế hoạch với kết quả

Type: clarification
Severity: minor
Location: Tiêu đề mục 6 "Kế hoạch đánh giá"; mục 6.2, 6.4
Evidence: Mục mang tên kế hoạch nhưng chứa Bảng 2 và Bảng 3 có số.
Countercheck: not needed; đây là vấn đề trình bày.
Judgment: Người đọc lướt sẽ không biết bài có kết quả hay không.
Criterion: Clarity
Resolution: Tách "Bản thử" thành một mục riêng, để phần chưa chạy vào "Việc tiếp theo".
Status: unresolved

### C008: Một số mô tả công trình liên quan cần sửa

Type: clarification
Severity: minor
Location: Mục 2; mục 6.3; mục 6.4
Evidence: Theo agent tìm kiếm: (i) toàn văn EvoOntology nói hệ thống giữ trạng thái ontology có phiên bản và nút chứng cứ, khác biệt thật là sửa được nhận qua kiểm tự động chứ không qua người; (ii) tóm tắt RIGOR viết "minimal human intervention" và dùng cả schema lẫn tài liệu đi kèm; (iii) tóm tắt OntoKGen không nói người xác nhận "ở mức cả ontology chứ không theo từng mục"; (iv) poster [4] còn có 10,1% sửa, 31,9% bỏ và tỉ lệ đồng ý theo loại từ 15,8% tới 78,3%, đều so được với RQ2; (v) tóm tắt UniDataAgent báo 95,0% so với 72,5% của RAG, liên quan thẳng tới RQ3 nhưng bài không nhắc.
Countercheck: Tôi chưa mở lại các trang này; cần kiểm trước khi sửa. Tên và thứ tự bốn phép so của AEVS trong bài lấy từ lần đọc toàn văn trước đó, agent tìm kiếm không đọc được bảng tương ứng nên không xác nhận được.
Judgment: Người chấm quen các bài này sẽ coi mô tả lệch là dấu hiệu chưa đọc kỹ.
Criterion: Novelty
Resolution: Kiểm từng điểm trên nguồn rồi sửa câu.
Status: unresolved

### C009: Bản thảo chưa ở dạng nộp được

Type: clarification
Severity: minor
Location: Đầu bài (dòng đơn vị, khối "Trạng thái bản thảo"); các ô `[chưa có số liệu]`
Evidence: Đơn vị tác giả còn `[ghi tên đầy đủ...]`; bài bằng tiếng Việt, Markdown.
Countercheck: not needed; bài tự ghi là bản thảo.
Judgment: Không ảnh hưởng nội dung khoa học, nhưng chặn việc nộp.
Criterion: Clarity
Resolution: Điền đơn vị, chuyển tiếng Anh và mẫu của nơi nộp khi đã chọn.
Status: unresolved

### C010: "Kế hoạch đánh giá" được tính là một đóng góp

Type: clarification
Severity: minor
Location: Mục 1, đóng góp 3
Evidence: Đóng góp 3 là một kế hoạch kèm bản thử trên dữ liệu tự soạn.
Countercheck: not needed.
Judgment: Người chấm research track không tính kế hoạch là đóng góp; để nó ở vị trí này làm lộ chỗ thiếu.
Criterion: Significance
Resolution: Thay bằng phát hiện cụ thể đã có (lỗi mất mâu thuẫn; so khớp chuỗi và LLM chấm bắt hai loại lỗi khác nhau), hoặc bằng bộ dữ liệu khi có.
Status: unresolved

### C011: Chi phí lấy từ số do CLI báo

Type: clarification
Severity: minor
Location: Bảng 2 và Bảng 3, dòng và cột chi phí
Evidence: "Chi phí do CLI báo" là số quy đổi của một gói thuê bao, phụ thuộc bảng giá và bộ đệm prompt tại ngày chạy.
Countercheck: not needed.
Judgment: Tỉ lệ giữa các điều kiện dùng được; số tuyệt đối khó so với bài khác.
Criterion: Reproducibility
Resolution: Báo thêm số token vào và ra, số lời gọi, và thời gian.
Status: unresolved

## 8. Novelty And Positioning

Nguồn: tìm trên web ngày 2026-12-01 (trạng thái `searched`), đa số ở mức tóm tắt.

| Work / source | What it already establishes | Overlap and remaining difference | Consequence / concern ID |
| --- | --- | --- | --- |
| Plant Memory, arXiv 2610.19131 | Chứng cứ theo fact, hàng chờ duyệt, giữ quyết định qua các lần dựng lại, MCP, câu hỏi lỗ hổng | Gần nhất về hình dạng vòng. Thiếu: kiểm câu trích trên đầu ra LLM, bản chốt, chỉ phục vụ mục đã duyệt, lỗ hổng lấy từ câu agent tìm trượt | [C005] |
| LMKG (AKBC 2026); "Every Edge Needs a Quote", arXiv 2610.32781; ClimateKG, arXiv 2610.32725; AEVS [3] | Câu trích do LLM đưa, mã tìm bằng so khớp tất định | Trùng với B1. Khác: ở đây không khớp thì loại và báo người, không có LLM xét lại; áp cho mục ontology thay vì bộ ba | [C005] |
| Wesslund et al., arXiv 2602.11886; "Verifiable by Construction", arXiv 2609.15964 | So khớp chính xác vừa loại nhầm nhiều, vừa không bảo đảm nội dung được hỗ trợ | Trùng hướng với Bảng 2 của bài; RQ1 theo khung "so khớp chuỗi so với LLM chấm" có kết quả đoán trước được | [C001] |
| Colrows (tài liệu sản phẩm); CogMG, arXiv 2406.17231; Demand-Driven Context, arXiv 2603.14057 | Câu agent tìm trượt được ghi lại và đưa cho người quản trị | Trùng cơ chế mục 4.5. Chưa bài nào đo tỉ lệ lỗ hổng được lấp (RQ4) | [C005] |
| NVIDIA Auto Ontology (README); EvoOntology [5]; UniDataAgent [6] | Ontology hoặc semantic layer phục vụ agent qua MCP, có chứng nhận hoặc phiên bản | Khác: ở đây MCP chỉ đọc bản chốt bất biến và trả "chưa có" có số phiên bản | [C005], [C008] |
| UniDataAgent [6]; KDAF, arXiv 2608.20661; MOOSEDev, arXiv 2608.13662 | Kết quả ontology so với RAG lẫn lộn: có bài hơn rõ, có bài ngang BM25 | Chưa bài nào tách đóng góp của người duyệt (điều kiện (a) so với (c)) | [C002] |

**Đánh giá.** Từng thành phần không mới; tổ hợp thì chưa thấy ở đâu làm trọn. Câu định vị kiểm được: đây là hệ
thống duy nhất tìm được mà không mục nào tới agent nếu chưa qua cả kiểm câu trích tất định lẫn quyết định có ghi
lại của người, với các quyết định và bản chốt bất biến được phát biểu thành bất biến có test. Agent tìm kiếm (Claude) chấm
5/10, khuyến nghị PROCEED. Model `gemini-4-neon-xhigh` qua Antigravity, đọc độc lập và không biết điểm của agent
kia, cũng chấm 5/10, khuyến nghị PROCEED WITH CAUTION, cùng chỉ Plant Memory là bài gần nhất, và nêu thêm một bài
bị sót: Bąba & Chudziak, arXiv 2610.27361, cài lỗi để so kiểm tất định với LLM chấm (chỉ Gemini mở, chưa kiểm
lại). Chi tiết ở `NOVELTY_REPORT.md`.

## 9. Soundness And Claim Support

| Claim / location | Inspected support | Judgment | Consequence / concern ID |
| --- | --- | --- | --- |
| B1: mọi mục có câu trích tồn tại trong nguồn (mục 3) | `extract.verify`, `sources.locate`, ba test ở Bảng 1; 0/456 bị loại trong bản thử | Được hỗ trợ ở mức bất biến của mã tại thời điểm đề xuất; bài tự nêu không kiểm lại khi tài liệu đổi | Không |
| B2: đề xuất mới không đổi mục đã có (mục 3) | `store.add_items`; test chỉ phủ mục đã duyệt | Được hỗ trợ một phần, bài có nêu; tác dụng phụ ở [C006] | [C006] |
| B3, B4 trên đường MCP (mục 3) | `query`, test ở Bảng 1 | Được hỗ trợ; phạm vi đã giới hạn đúng | Không |
| So khớp chuỗi thay được LLM chấm (tóm tắt, RQ1) | Bảng 2 | Bị chứng cứ của chính bài đi ngược | [C001] |
| Agent đọc bản chốt trả lời tốt hơn RAG (RQ3) | Bảng 3, chỉ có (b) và (c) | Chưa được thử; phần đã thử cho kết quả ngang | [C001], [C002] |
| Mâu thuẫn bị mất do hai tài liệu ở hai khối (mục 6.4) | Tôi chạy lại `extract.chunks`: đúng là hai khối | Tiền đề đúng; cơ chế còn là giả thuyết | [C004] |
| Chưa bài nào nối trọn vòng (mục 1) | Tìm tài liệu ngày 2026-12-01 | Đúng theo nghĩa đen; cần so với Plant Memory | [C005] |

## 10. Evaluation And Reproducibility

- **Chứng cứ cần có cho loại bài này:** một system paper ở research track cần ít nhất một phép đo cho thấy hệ thống
  làm được điều nó được dựng ra để làm, trên dữ liệu không do tác giả tạo. Hiện chưa có [C001, C002].
- **Đủ dùng:** test cho bốn bất biến; mã và dữ liệu của bản thử.
- **Thiếu, gắn với luận điểm trung tâm:** điều kiện (a); người gán nhãn; tài liệu thật; lặp lại nhiều lượt [C003].
- **Mở rộng tuỳ chọn:** model đề xuất thứ hai; phần schema trên database thật; so với một hệ thống khác (Plant
  Memory hoặc Auto Ontology) trên cùng dữ liệu.
- **Chạy lại:** mã ở commit cố định, script trong `experiments/`. Repo chưa có tệp LICENSE dù bài demo gọi là "mã
  nguồn công khai". Có một test không ổn định (`test_jobs_start_by`).

## 11. Reviewer Perspectives And Synthesis

Ba góc nhìn dưới đây do cùng một người chấm viết, không phải ba lượt chấm độc lập.

- **Thuận lợi nhất.** Bài trung thực, kiểm được, và đặt đúng câu hỏi chưa ai trả lời (người duyệt thêm được gì).
  Nếu nộp ở dạng system hoặc demo paper, các bất biến có test và lỗi mất mâu thuẫn đã đủ thành nội dung.
- **Phê bình nặng nhất có căn cứ.** Bài đưa ra một thiết kế, rồi bản thử của chính nó cho thấy hai lựa chọn thiết
  kế chính (không dùng LLM chấm; ontology thay RAG) không có lợi trên dữ liệu đã thử, và lựa chọn thứ ba (người
  duyệt) chưa được đo [C001, C002].
- **Diễn giải được chứng cứ ủng hộ nhiều nhất.** Đây là một bản thảo có phần hệ thống hoàn chỉnh và phần đánh giá
  mới ở mức thử khói. Chưa có chứng cứ cho thấy thiết kế sai; cũng chưa có chứng cứ cho thấy nó đúng.

**Tổng hợp.** Các góc nhìn đồng ý về chất lượng mô tả hệ thống và về chỗ thiếu thực nghiệm; chỉ khác ở việc chọn
nơi nộp. Quyết định: tách phần hệ thống ra nộp dạng demo ngay, giữ bài nghiên cứu tới khi có điều kiện (a).

## 12. Critical Reviewer Ratings

### Scorecard

| Dimension | Score (1-5) | Confidence (1-5) | Evidence basis | Deduction / score-change condition |
|:---|:---:|:---:|:---|:---|
| Novelty / 新颖性 | 3 | 3 | Mục 1, 2; bảng ở mục 8 | Từng phần đã có; tổ hợp chưa thấy. Lên 4 khi so được từng chặng với Plant Memory và có phát hiện thực nghiệm riêng [C005] |
| Soundness / 正确性 | 3 | 4 | Mục 3 tới 5; mục 6.2, 6.4 | Bất biến vững; bản thử có lỗi thiết kế và hệ thống có xung đột B2 với phát hiện mâu thuẫn [C003, C004, C006] |
| Evidence / 证据 | 2 | 4 | Bảng 2, Bảng 3, các ô trống | Luận điểm trung tâm chưa được thử, phần đã thử đi ngược. Lên 3 khi có điều kiện (a) trên tài liệu thật [C001, C002] |
| Significance / 意义 | 3 | 3 | Mục 1; mục 6.4 | Giá trị thực tế hợp lý nhưng chưa chứng minh; lên 4 khi cho thấy người duyệt giảm câu sai [C002, C010] |
| Clarity / 清晰度 | 4 | 4 | Toàn bài | Trừ điểm vì mục 6 trộn kế hoạch và kết quả, và giải thích ở mục 6.4 trông trái với mục 4.1 [C004, C007] |
| Reproducibility / 可复核性 | 4 | 4 | Mục 5; `experiments/` | Trừ điểm vì chi phí chỉ có số CLI, chưa có LICENSE, một test không ổn định [C011] |
| Ethics / Limitations / 伦理与局限 | 5 | 4 | Mục 7 | Giới hạn nêu đầy đủ và cụ thể; chỉ thiếu ý ở [C006] |

**Overall:** 3  | **Scholarly Confidence:** 4

**Recommendation:** reject (cho main research track ở trạng thái hiện tại)
**Verdict:** Điểm sẽ đổi khi có điều kiện (a) với người duyệt thật trên tài liệu thật đủ lớn, vì đó là phép đo duy nhất thử được đóng góp riêng của bài; nếu (a) không hơn (c) và (b), bài cần đổi luận điểm sang giá trị kiểm toán được (truy nguồn, phiên bản) thay vì độ đúng.

### Score-Change Conditions

| Change | Condition | Likely affected dimensions | Expected movement |
| --- | --- | --- | --- |
| Raise score | Chạy (a) với hai người duyệt ngoài nhóm, tài liệu thật, ba lượt, có khoảng tin cậy | Evidence, Significance | Có thể lên mốc kế tiếp; không bảo đảm |
| Raise score | So theo chặng với Plant Memory, LMKG, Colrows, Auto Ontology; sửa mô tả ở C008 | Novelty | Có thể lên 4 |
| Lower score | (a) không hơn (c) mà bài vẫn giữ luận điểm độ đúng | Evidence, Soundness | Giữ ở mức reject |
| No quick change | Bộ dữ liệu thật có ontology chuẩn do hai người dựng | Evidence | Không kịp nếu hạn nộp gần |

## 13. Questions And Decision Conditions

1. **(Bổ sung chứng cứ, [C002])** Trên cùng 42 câu, ontology đã được người duyệt cho bao nhiêu câu đúng, và người
   duyệt có bắt được mục "ngày 10" không? Nếu bắt được, đây là chứng cứ đầu tiên cho giá trị của bước duyệt.
2. **(Làm rõ, [C004])** Khi hai tài liệu chung một khối, model có gắn mức "các nguồn nói khác nhau" không? Câu trả
   lời quyết định lỗi nằm ở cách chia khối hay ở prompt.
3. **(Thay đổi nghiên cứu, [C001])** Bài có giữ luận điểm "không cần LLM chấm" không? Nếu chuyển sang "lớp tất định
   cộng LLM chấm rẻ trước người duyệt", RQ1 cần viết lại và đo công duyệt tiết kiệm được.
4. **(Làm rõ, [C006])** Có bao nhiêu mục trong hàng chờ bị bỏ qua vì trùng mã ở khối sau trong ba lượt chạy? Số này
   cho biết B2 che mất bao nhiêu đề xuất.
5. **(Làm rõ, [C005])** Khác biệt với Plant Memory, phát biểu theo từng chặng của vòng, là gì?

## 14. Action Priorities And Re-Review

| ID | Priority / severity | Required change | Why it matters | Status / version |
| --- | --- | --- | --- | --- |
| C002 | 1 / critical | Chạy điều kiện (a) với người duyệt thật | Phép đo duy nhất thử được đóng góp riêng của bài | unresolved / 2026-12-01 |
| C001 | 2 / critical | Đổi khung luận điểm ở tiêu đề, tóm tắt, RQ1, RQ3 | Khung hiện tại bị chính bản thử bác | unresolved / 2026-12-01 |
| C005 | 3 / major | Thêm Plant Memory, LMKG, "Every Edge Needs a Quote", ClimateKG, Colrows, Auto Ontology; bảng so theo chặng | Người chấm sẽ trích các bài này | unresolved / 2026-12-01 |
| C004 | 4 / major | Ghi đúng cách chia khối; chạy phép thử đổi thứ tự tệp | Phát hiện đáng giá nhất của bài đang trông thiếu căn cứ | unresolved / 2026-12-01 |
| C006 | 5 / major | Thêm đường báo mâu thuẫn với mục đã có | Tính năng cho trường hợp rủi ro nhất hiện không kích hoạt được | unresolved / 2026-12-01 |
| C003 | 6 / major | Tài liệu thật, người gán nhãn, model chấm khác họ, nhiều lượt | Bản thử hiện chỉ là thử khói | unresolved / 2026-12-01 |
| C008 | 7 / minor | Kiểm và sửa năm mô tả công trình liên quan | Tránh bị coi là chưa đọc kỹ | unresolved / 2026-12-01 |
| C007 | 8 / minor | Tách bản thử khỏi kế hoạch | Người đọc lướt hiểu sai trạng thái | unresolved / 2026-12-01 |
| C010 | 9 / minor | Thay đóng góp 3 | Kế hoạch không được tính là đóng góp | unresolved / 2026-12-01 |
| C011 | 10 / minor | Báo token, số lời gọi, thời gian | So được với bài khác | unresolved / 2026-12-01 |
| C009 | 11 / minor | Điền đơn vị, chuyển tiếng Anh và mẫu nơi nộp | Điều kiện để nộp | unresolved / 2026-12-01 |

Việc quyết định: C002 và C001. Các việc còn lại là tinh chỉnh.
