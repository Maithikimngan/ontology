# Review: Ontology Studio (bản thảo demo paper), chấm lần thứ tư

## 1. Review Information

- **Template:** ccfa-review-1. **Mode:** full + version-comparison. **Detail:** detailed. **Rubric:** generic-7 cho cả
  hai bản (hợp đồng so sánh giữ nguyên từ lượt đầu).
- **Bản đang chấm (bản 4):** `paper/1-demo-paper.md` ở commit `a2b2b4c`, mô tả mã ở commit `65def14` (nhánh `main`,
  giấy phép MIT). Khoảng 7.400 từ, tiếng Việt, Markdown, 8 hình (Hình 1 là Mermaid), 1 bảng, 22 tài liệu tham khảo.
- **Bản so sánh (bản 3):** bản mô tả commit `542d96b`, đã chấm ở lượt trước (điểm còn trong phần 12 và phần 14 dưới đây).
  Bản 3 không còn trên đĩa; phần so sánh dựa trên điểm đã ghi và trên danh sách việc của lượt trước, không đọc lại bản 3.
- **Loại đóng góp:** demo / system description. **Nơi nộp:** chưa chọn; chấm theo kỳ vọng chung của demo track (ví dụ
  ISWC, ESWC, CIKM, ACL demo). Không áp quy định riêng của nơi nào vì chưa kiểm quy định năm nay.
- **Hợp đồng so sánh:** bảy chiều generic-7, thang 1 tới 5, trọng số bằng nhau; điểm chung 1 tới 10; ngưỡng phân loại
  tiến bộ là 0. Lỗi có từ bản cũ mà giờ mới thấy thì tính cho cả hai bản.
- **Ai chấm, đã xem gì.** Một agent Claude ngữ cảnh mới, chưa đọc vết chấm cũ (`review-traces/`, `docs/`) trước khi tự
  chấm; chỉ đọc phần 1, 12, 14 của báo cáo này để lấy hợp đồng và mã vấn đề cũ.
  - Đọc toàn văn bài và xem Hình 3.
  - Kiểm số (ccf-integrity-auditor, numeric-audit): đối chiếu mọi con số của mục 2, 3, 5 với
    `experiments/ket-qua/*.json`, `experiments/README.md`, `tai-lieu-mau/`, và `git log`.
  - Kiểm tài liệu tham khảo (ccf-integrity-auditor, citation-audit): một agent con mở trang arXiv, Crossref, MDPI, ACL
    Anthology, World Scientific, TDCommons, GitHub và tài liệu Colrows cho cả 22 mục; chỉ tìm bằng tiêu đề, mã arXiv,
    DOI hoặc URL công khai, không gửi chữ nào của bản thảo ra ngoài.
  - Đọc mã có chọn lọc: `studio/sources.py` (ngưỡng 8 ký tự), `studio/extract.py` (khối 60.000 ký tự, 40 dòng),
    `studio/query.py` (câu "Chưa có trong ontology bản vN"). Đối chiếu đầy đủ bài với mã do một người chấm khác làm.
  - Chạy bộ test: 456 test được thu; chạy bằng `.venv/bin/python -m pytest` thì 455 qua, 1 hỏng
    (`test_khoi_stdio` vì lệnh `onto-mcp` không có trên PATH); thêm `.venv/bin` vào PATH thì qua cả 456.
- **Chưa kiểm:** quy định của nơi nộp; thao tác tay trên giao diện; chạy lại model thật; toàn văn của phần lớn công trình
  trong Bảng 1 (agent con đọc tóm tắt và phần thân khi cần cho từng nhận định).
- **Repo riêng tư.** Bài ghi repo trên GitHub đang để riêng tư. Tác giả sẽ tự chuyển sang công khai; báo cáo nêu một lần ở
  [D010] và không đưa việc này vào danh sách việc ưu tiên.

## 2. Expected Review Outcome

**5/10, borderline nghiêng về dưới, với một demo track quốc tế ở dạng hiện tại. Bỏ qua chuyện ngôn ngữ và repo, phần nội
dung ở mức 6.** Tin cậy: 4/5 cho các phát hiện, 3/5 cho điểm số.

- **Điểm mạnh quyết định:** hệ thống thật, có 456 test qua; cả chín bước kịch bản có dữ liệu thô khớp từng con số;
  phần giới hạn thẳng thắn hiếm thấy; Bảng 1 tự nhận phần lớn vòng đã có ở Colrows.
- **Điều giữ điểm lại, theo thứ tự:**
  1. Bài bằng tiếng Việt, dạng Markdown, dài khoảng 7.400 từ. Demo track quốc tế cần bản tiếng Anh theo mẫu của hội
     nghị và thường ngắn hơn nhiều [D018].
  2. Cơ chế được đặt làm đóng góp chính (cổng câu trích) chưa chặn mục nào của model Claude (0 trên 1.249) và không bắt
     được lỗi ngữ nghĩa (0 trên 80 mục cài lỗi); chỉ thấy tác dụng với một model 3B chỉ còn lại 6 mục [D019].
  3. Chưa có chứng cứ rằng bước người duyệt làm agent trả lời tốt hơn: bản thử duy nhất (ontology tự đồng ý hết) đúng
     29/32 so với RAG 30/32, tốn gấp 2,3 lần. Script đã có sẵn điều kiện "đã duyệt" nhưng chưa chạy [D020].
  4. Số của kịch bản lấy từ commit `2e26906`, còn bài mô tả `65def14`; thay đổi cuối về cờ chưa chạy với model thật [D022].
- **Kiểm số và tài liệu tham khảo:** mọi con số kiểm được đều khớp kết quả thô; 22 tài liệu đều có thật, tác giả và mã
  đúng; 9 chỗ mô tả công trình khác nói hơi quá hoặc hơi lệch, sửa bằng câu chữ [D025].

## 3. Desk Rejection Assessment

| Hạng mục | Kết quả | Căn cứ |
|---|---|---|
| Ngôn ngữ và định dạng | Concern | Tiếng Việt, Markdown; Hình 1 là mã Mermaid chưa dựng thành ảnh [D018] |
| Độ dài | Concern | Khoảng 7.400 từ; chưa đối chiếu được giới hạn trang vì chưa chọn nơi nộp [D018] |
| Mã và bản chạy thử truy cập được | Concern | Repo riêng tư; dòng 7–8 của bài còn ghi chú phải xoá [D010] |
| Video trình diễn | Not assessed | Chưa chọn nơi nộp; nhiều demo track đề nghị kèm video [D027] |
| Phù hợp chủ đề | Pass | Công cụ dựng ontology có người trong vòng lặp, phục vụ agent qua MCP |
| Ẩn danh | Not assessed | Bài có tên tác giả; nhiều demo track không ẩn danh, cần kiểm khi chọn nơi |

## 4. Summary And Contributions

Ontology Studio là ứng dụng FastAPI một tiến trình. LLM đọc tài liệu quy trình tiếng Việt và cấu trúc database cũ, đề
xuất mục ontology thuộc sáu loại, mỗi mục kèm một câu trích. Mã tìm câu trích trong tài liệu bằng so khớp chuỗi (sau chuẩn
hoá NFC, khoảng trắng, ngoặc) và loại mục không thấy. Người duyệt đồng ý, sửa, bỏ từng mục; đề xuất lại không ghi đè.
Khi phần tài liệu đọc sau nói khác mục đã có, model báo một cờ kèm câu trích, cờ qua cùng phép so khớp, và mục có cờ mở
chỉ được duyệt khi người duyệt ghi căn cứ. Một model thứ hai tuỳ chọn gắn nhãn mục đáng nghi. Mỗi mục mang mã SHA-256 của
bản tài liệu; khi tài liệu đổi, thẻ báo câu trích còn hay mất. Agent đọc bản đã chốt qua máy chủ MCP `onto-mcp` và nhận
"chưa có" khi trượt; từ khoá trượt hiện lại cho người duyệt.

Đóng góp chính bài tự nêu: một hệ thống mã nguồn mở, nhẹ, nối đủ vòng đề xuất, kiểm, duyệt, chốt, phục vụ, báo lỗ hổng,
trong đó câu trích kiểm bằng mã là điều kiện nhận mục. Phần phụ: cờ mâu thuẫn bắt buộc căn cứ; giữ bản tài liệu theo
lượt; đường đi từ cấu trúc database. Kết quả nêu: kịch bản chín bước trên bộ tài liệu mẫu (146 mục, 5 cờ, v1 29 mục, v2
83 mục, agent trả lời có nguồn và báo "chưa có"); cổng câu trích không chặn mục nào của Claude, chặn phần lớn đề xuất của
`qwen2.5:3b`; bản thử cài lỗi cho thấy cổng chỉ bắt câu trích bịa.

## 5. Strengths

1. **Mọi con số kiểm được đều khớp dữ liệu thô.** Bước 2 (146 mục, 4 khối, 0 loại, 5 cờ, máy chấm xem 146 nghi 1, 918
   giây), bước 6 (26 duyệt, 2 bỏ qua, 57 mục mới, 2 cờ), bước 7 (v1 29, v2 83, thêm 54), bước 8 (câu trả lời có tên tệp,
   dòng 7, bản 2, căn cứ người duyệt) và bước 9 (4 mục mất câu trích) khớp `tn8_kich_ban.json`. Con số 1.249 đề xuất qua
   mười lượt cộng lại đúng từ `tn1_phan_a_tu_nhien.json` (145, 161, 150), `tn5_demo.json` (150), `tn6_*.json` (151, 39),
   `tn8_kich_ban.json` (146, 57) và `tn7_muc_bi_loai_haiku_md_haiku_pdf.json` (120, 130). Đây là mức kỷ luật dữ liệu
   hiếm ở demo paper.
2. **Kịch bản trình diễn chạy được và có đường dự phòng.** Workspace sau bước 2 được lưu
   (`experiments/workspaces/demo-sau-buoc-2`), nên buổi trình diễn không phụ thuộc model trả gì hôm đó (mục 3, đoạn đầu).
   Bước 8 dùng agent thật nối với `onto-mcp`.
3. **Phần giới hạn thẳng và cụ thể.** Mục 5 tự nêu cổng câu trích không bắt lỗi ngữ nghĩa (0/80), cờ phụ thuộc cửa sổ
   200 mục và thứ tự tên tệp, `approved.yaml` đi vòng qua bước chốt, prompt injection, dữ liệu gửi ra ngoài, kết quả bản
   thử không hơn RAG.
4. **Bảng 1 có ghi mức đọc từng dòng và tự nhận Colrows làm phần lớn vòng.** Mục 4 đoạn đầu và đoạn "Hệ thống gần nhất
   về tổng thể". Agent con xác nhận các nhận định về Colrows có trong tài liệu sản phẩm, gồm câu "Every quote is checked
   in code to be a verbatim substring of the source".
5. **Thiết kế tách rõ chỗ LLM chỉ đưa thông tin và chỗ mã hoặc người quyết định** (Hình 1 và chú thích). Máy chấm không
   loại mục; quyết định cuối luôn có dòng lịch sử.
6. **Có đường đi riêng từ cấu trúc database qua cùng cổng** (mục 2 "Từ cấu trúc database", bước 4): câu trích là một
   dòng `BẢNG tbl_NV (bảng, 4 cột)`; database đang chạy chỉ nhận hai câu `SELECT` cố định.

## 6. Major Concerns

### D018: Bài chưa ở dạng nộp được cho demo track quốc tế

Type / 类型: confirmed_flaw
Severity / 严重程度: critical
Location / 位置: toàn bài; Hình 1 (mục 2); hình 2–8
Evidence / 证据: bài viết tiếng Việt, Markdown, khoảng 7.400 từ; Hình 1 là mã Mermaid; chữ trên ảnh giao diện là tiếng
Việt; tên công cụ MCP và mã mục là tiếng Việt không dấu (`tim`, `xem_muc`, `lien_quan`, `danh_sach_bo`).
Countercheck / 反证复核: tìm trong bài xem có bản tiếng Anh hay tóm tắt tiếng Anh: không có. Nếu nơi nộp là một hội
nghị trong nước nhận tiếng Việt thì mục này không áp dụng; bài chưa nêu nơi như vậy.
Judgment / 判断: ở các demo track quốc tế đã nêu, bài ở dạng này không vào được vòng chấm nội dung. Ảnh giao diện
tiếng Việt vẫn dùng được nếu chú thích dịch các nhãn chính.
Criterion / 维度: Clarity (và điều kiện nộp)
Resolution / 解决或改判条件: bản tiếng Anh theo mẫu của nơi nộp, cắt theo giới hạn trang; dựng Hình 1 thành ảnh; thêm
bảng dịch tên công cụ MCP hoặc đổi tên sang tiếng Anh trong giao diện MCP; chú thích ảnh có dịch nhãn.
Status / 状态: unresolved
Provenance: first_seen bản gốc (ghi ở phần "No quick change" lượt trước); origin previously_undetected; applies_to both.

### D019: Cơ chế đặt làm đóng góp chính chưa cho thấy tác dụng ở điều kiện bài nhắm tới

Type / 类型: unsupported_claim
Severity / 严重程度: major
Location / 位置: tiêu đề; Tóm tắt câu "Đóng góp của bài là ... câu trích kiểm bằng mã là điều kiện nhận từng mục"; mục 3
đoạn "Khi nào cổng câu trích chặn mục"; mục 5 đoạn đầu
Evidence / 证据: 0 trên 1.249 đề xuất của Claude bị loại (khớp dữ liệu thô). Bản thử cài lỗi (`tn1_bang.json`): chuỗi
loại 40/40 câu trích bịa, 0/80 mục sai nghĩa có câu trích thật, và loại nhầm 40/40 mục đúng có câu trích diễn đạt lại.
Với `qwen2.5:3b`, cổng loại 24/31 mục nhưng còn 6 mục, đều là thực thể, có mục sai tên.
Countercheck / 反证复核: bài đã tự nói điều này rất rõ ("một bảo đảm ít khi phải dùng tới", mục 3; "chưa đủ để nói
model nhỏ dùng được"). Vì vậy đây không phải lỗi trung thực. Vấn đề còn lại là cách đặt đóng góp: tiêu đề và tóm tắt
đưa cổng lên đầu, còn chứng cứ cho thấy giá trị thực của hệ thống nằm ở vòng người duyệt, cờ, bản chốt và lỗ hổng.
Judgment / 判断: người chấm demo sẽ hỏi "điểm mới chính không làm gì trong buổi trình diễn thì người xem thấy gì". Ý
nghĩa thực tế của cổng mới chỉ có cho model rất nhỏ.
Criterion / 维度: Significance, Novelty
Resolution / 解决或改判条件: (a) đổi trọng tâm tiêu đề và tóm tắt sang "vòng quản trị có người quyết định, chỉ phục vụ
bản chốt, lỗ hổng quay về người", giữ cổng câu trích là một luật trong vòng; và/hoặc (b) cho thấy cổng chặn mục ở đầu vào
thật hơn: PDF scan qua OCR, tài liệu dài nhiều trang, model mở cỡ 7–14B mà doanh nghiệp tự host. Một lượt (b) là đủ cho
demo, không cần thống kê.
Status / 状态: unresolved
Provenance: first_seen bản 2 (lượt trước gọi là "luật số 1 chưa chặn mục nào", nay một phần đã có với model 3B); origin
inherited; applies_to both.

### D020: Chưa có chứng cứ rằng bước người duyệt giúp agent

Type / 类型: unsupported_claim
Severity / 严重程度: major
Location / 位置: mục 1 (ba câu hỏi, "Ai chịu trách nhiệm rằng nó đúng?"); mục 5 đoạn cuối
Evidence / 证据: `tn3_bang_b_c.json`: điều kiện c (ontology tự đồng ý hết, `khong-duyet`) đúng 29, sai 1, từ chối nhầm 2
trên 32; RAG BM25 (điều kiện b) đúng 30, sai 0, từ chối nhầm 2. Chi phí `tn3_loi_goi_b_c.json`: 7,10 USD so với 3,06 USD
(2,3 lần, khớp "hơn gấp đôi"). Câu sai là hạn gửi hoá đơn. `tn3_agent.py` có sẵn điều kiện a (bản đã người duyệt, workspace
`da-duyet`) nhưng chưa chạy.
Countercheck / 反证复核: bài đã nêu đủ số và nói bộ tài liệu nhỏ có lợi cho RAG; demo paper không bắt buộc đánh giá định
lượng. Nhưng bài lập luận động cơ bằng độ tin cậy cho agent, và con số duy nhất hiện có nghiêng về phía ngược lại.
Bài cũng bỏ qua 10 câu không có đáp án mà cả hai điều kiện đều từ chối đúng 10/10, là con số có lợi cho bài.
Judgment / 判断: người chấm sẽ đọc đoạn này như "RAG rẻ hơn mà không kém". Đây là chỗ dễ bị trừ điểm nhất ở chiều ý nghĩa.
Criterion / 维度: Significance, Evidence
Resolution / 解决或改判条件: chạy điều kiện a trên bản v2 đã duyệt của kịch bản (đã có căn cứ "ngày 10"), báo cả 32 câu
có đáp án và 10 câu không có đáp án cho a, b, c; nói rõ ontology có lợi ở chỗ nào (có nguồn, có bản chốt, có căn cứ người
duyệt) chứ không chỉ ở tỉ lệ đúng. Nếu a vẫn không hơn RAG, nêu thẳng và chuyển lập luận sang khả năng truy vết.
Status / 状态: unresolved
Provenance: first_seen bản gốc; origin previously_undetected; applies_to both.

### D021: Tiêu đề nói "người duyệt từng mục" trong khi kịch bản duyệt hàng loạt 80/83 mục

Type / 类型: unsupported_claim
Severity / 严重程度: major
Location / 位置: tiêu đề; Tóm tắt "Người duyệt đồng ý, sửa hoặc bỏ từng mục"; mục 2 "Duyệt", câu "80 trên 83 mục của bản
v2 được duyệt bằng nút này"
Evidence / 证据: `tn8_kich_ban.json` bước 6 và 7: 26 + 54 = 80 mục duyệt bằng nút "Duyệt tất cả"; ba mục còn lại duyệt
riêng.
Countercheck / 反证复核: bài tự nêu con số này và nói hệ thống "không ép người duyệt mở từng mục"; mục cần căn cứ vẫn bị
nút bỏ qua. Lời hứa đúng hơn là "mỗi mục có một quyết định ghi lại của người", không phải "người xem từng mục".
Judgment / 判断: tiêu đề hứa nhiều hơn điều kịch bản cho thấy; người chấm kỹ sẽ thấy ngay ở mục 2.
Criterion / 维度: Clarity, Evidence
Resolution / 解决或改判条件: đổi tiêu đề và tóm tắt thành "mỗi mục cần một quyết định ghi lại của người"; nếu muốn giữ chữ
"từng mục" thì đo thời gian duyệt mỗi mục trong một buổi thử với một người nghiệp vụ.
Status / 状态: unresolved
Provenance: first_seen bản 4 (câu 80/83 mới thêm); origin previously_undetected cho tiêu đề; applies_to both.

### D022: Số của kịch bản lấy từ một commit khác commit bài mô tả

Type / 类型: confirmed_flaw
Severity / 严重程度: major
Location / 位置: mục 3 đoạn thứ hai ("chạy trên commit `2e26906`; hai commit sau đó chỉ đổi cách hệ thống tự gắn cờ");
bước 6; mục 5 "Cờ mâu thuẫn phụ thuộc model"
Evidence / 证据: `git log 2e26906..65def14` có `542d96b` (cờ kế thừa không sinh tiếp) và `65def14` (cờ kế thừa xét cả mục
có trước cờ), đổi `studio/extract.py` và `studio/jobs.py`. Bước 6 có một cờ sinh tiếp mà mã hiện tại không còn sinh; mục 5
nói thay đổi cho mục có trước cờ "chưa được chạy lại với model thật".
Countercheck / 反证复核: bài khai thật cả hai điều; thay đổi nhỏ (20 dòng thêm, 11 dòng bớt). Kịch bản vẫn chạy được trên
mã mới theo 456 test với model giả. Nhưng một demo paper nên trình diễn đúng mã nó mô tả, và hai câu khai này làm người
đọc phải tự đoán số nào còn đúng.
Judgment / 判断: số mục, số cờ của bước 2 và 6 có thể đổi trên mã cuối; câu chữ về cờ sinh tiếp trở thành chuyện lịch sử.
Criterion / 维度: Reproducibility, Soundness
Resolution / 解决或改判条件: chạy lại `experiments/tn8_kich_ban.py` trên commit cuối (khoảng 20 phút; theo các lượt trước, mỗi lượt
đề xuất tốn khoảng 2 USD, bước agent khoảng 0,4 USD), cập nhật số, Hình 2–7 nếu đổi, và xoá hai câu khai về commit cũ.
Status / 状态: unresolved
Provenance: first_seen bản 4; origin previously_undetected (bản 3 cũng mô tả `542d96b` trong khi số lấy từ `2e26906`);
applies_to both.

### Vấn đề cũ ở mức major (giữ mã, ghi gọn)

### D001: Hai bước của kịch bản không trình diễn được

Type / 类型: confirmed_flaw
Severity / 严重程度: major
Location / 位置: mục 3 (bản gốc)
Evidence / 证据: lượt trước; bản 4 có dữ liệu cho cả chín bước (`tn8_kich_ban.json`).
Countercheck / 反证复核: đã đối chiếu từng bước với kết quả thô ở lượt này.
Judgment / 判断: đã hết.
Criterion / 维度: Evidence
Resolution / 解决或改判条件: không cần thêm.
Status / 状态: resolved

### D002: Bảng so sánh thiếu các hệ thống gần nhất

Type / 类型: unsupported_claim
Severity / 严重程度: major
Location / 位置: Bảng 1
Evidence / 证据: Bảng 1 nay có Colrows, NVIDIA Auto Ontology, Plant Memory, EvoOntology, UniDataAgent.
Countercheck / 反证复核: agent con xác nhận các dòng đó có nguồn; phần chữ còn lệch nhỏ đưa sang [D025].
Judgment / 判断: phần thiếu đã hết.
Criterion / 维度: Novelty
Resolution / 解决或改判条件: xem [D025].
Status / 状态: resolved

### D007: Bài mô tả sai Colrows và dựa một điểm khác biệt vào mô tả sai đó

Type / 类型: confirmed_flaw
Severity / 严重程度: major
Location / 位置: Bảng 1 dòng Colrows; mục 4
Evidence / 证据: agent con đọc năm trang tài liệu Colrows: đầu vào, hàng "Definition conflict", "Agent semantic gap",
phiên bản không ghi đè, phép kiểm chuỗi con trong "Ask your documents" đều có.
Countercheck / 反证复核: câu "MCP chỉ phục vụ phần đã duyệt" không nằm ở trang MCP mà ở trang Review & Curation và
Concepts; xem [D025].
Judgment / 判断: đã hết.
Criterion / 维度: Novelty
Resolution / 解决或改判条件: không cần thêm.
Status / 状态: resolved

### D008: Mã và bài không khớp về "buộc ghi căn cứ"

Type / 类型: confirmed_flaw
Severity / 严重程度: major
Location / 位置: mục 2 "Chỗ nói khác mục đã có", "Duyệt"; bước 3
Evidence / 证据: `tn8_kich_ban.json` bước 3: đồng ý không căn cứ trả 400; Bỏ rồi Mở lại rồi đồng ý không căn cứ trả 400;
bước 6 "Duyệt tất cả" bỏ qua 2 mục cần căn cứ.
Countercheck / 反证复核: không thử thêm chuỗi thao tác ở lượt này; người chấm đối chiếu mã đảm nhận.
Judgment / 判断: theo dữ liệu chạy thật, quy tắc giữ được ở các đường đã nêu.
Criterion / 维度: Soundness
Resolution / 解决或改判条件: không cần thêm cho bài.
Status / 状态: resolved

### D009: Kịch bản mô tả thao tác chưa từng chạy theo đúng cách đó

Type / 类型: confirmed_flaw
Severity / 严重程度: major
Location / 位置: mục 3
Evidence / 证据: chín bước có dữ liệu qua API của ứng dụng; phần còn lại là commit cũ, đưa sang [D022].
Countercheck / 反证复核: đối chiếu số từng bước ở lượt này.
Judgment / 判断: đã hết.
Criterion / 维度: Evidence
Resolution / 解决或改判条件: xem [D022].
Status / 状态: resolved

### D010: Bài mô tả mã chưa công khai

Type / 类型: confirmed_flaw
Severity / 严重程度: major
Location / 位置: dòng 7–8; Tóm tắt "mã nguồn công khai"
Evidence / 证据: bài tự ghi repo đang riêng tư.
Countercheck / 反证复核: mã đã commit, có LICENSE MIT, 456 test qua trên máy.
Judgment / 判断: tác giả sẽ tự chuyển sang công khai; khi đó mục này hết. Không xếp vào danh sách việc ưu tiên.
Criterion / 维度: Reproducibility
Resolution / 解决或改判条件: công khai repo, gắn tag theo commit bài mô tả, xoá ghi chú ở dòng 8.
Status / 状态: partially_resolved

### D015: Cơ chế cờ còn lỗ hở ở trường hợp cạnh

Type / 类型: confirmed_flaw
Severity / 严重程度: minor
Location / 位置: mục 2 "Chỗ nói khác mục đã có"; mục 5 "Cờ mâu thuẫn phụ thuộc model"
Evidence / 证据: commit `542d96b` và `65def14` vá chiều cờ kế thừa; mục 5 nêu hai sai số còn lại của phép so trùng theo câu
trích chứa nhau.
Countercheck / 反证复核: các sai số còn lại đã được nêu trong bài; chưa chạy lại với model thật, đưa sang [D022].
Judgment / 判断: hạ từ major xuống minor vì phần còn lại đã được khai.
Criterion / 维度: Soundness
Resolution / 解决或改判条件: chạy lại kịch bản trên mã cuối [D022].
Status / 状态: partially_resolved

### D016: Hai câu mô tả hành vi sai trong trường hợp với tới được

Type / 类型: confirmed_flaw
Severity / 严重程度: major
Location / 位置: mục 2 "Máy chấm", "Giữ bản tài liệu theo lượt"
Evidence / 证据: bài nay nêu máy chủ từ chối tải lên, gỡ tài liệu và lưu cấu trúc khi đang đề xuất; nhận xét không ghi cho
mục bị sửa khi máy chấm đang chạy.
Countercheck / 反证复核: lượt trước đã xác nhận bằng mã; lượt này không thử lại.
Judgment / 判断: đã hết.
Criterion / 维度: Soundness
Resolution / 解决或改判条件: không cần thêm.
Status / 状态: resolved

## 7. Minor And Presentation Concerns

### D023: Bài nói bộ tài liệu "do chúng tôi tự soạn", README của thí nghiệm nói "do AI soạn"

Type / 类型: clarification
Severity / 严重程度: minor
Location / 位置: mục 3 đoạn đầu; `experiments/README.md` dòng 3–5
Evidence / 证据: README: "bộ tài liệu nhỏ, sạch, do AI soạn".
Countercheck / 反证复核: not needed; hai câu không loại trừ nhau nếu tác giả soạn bằng AI rồi sửa.
Judgment / 判断: chi tiết này liên quan tới kết quả: văn bản sạch do LLM viết dễ được LLM trích nguyên văn, góp phần giải
thích 0/1.249. Người chấm mà đọc repo sẽ thấy chỗ lệch.
Criterion / 维度: Ethics / Limitations
Resolution / 解决或改判条件: một câu ở mục 3: bộ mẫu soạn với sự trợ giúp của LLM, và đây là một lý do cổng ít khi chặn.
Status / 状态: unresolved

### D024: Mục 2 khó đọc ở phần cờ; thiếu ví dụ đầu ra cho agent

Type / 类型: clarification
Severity / 严重程度: minor
Location / 位置: mục 2 đoạn "Chỗ nói khác mục đã có" (khoảng 20 quy tắc trong một đoạn), đoạn "Duyệt", "Chốt và phục vụ
agent"
Evidence / 证据: đoạn cờ vừa kể lịch sử ("trước đây ... Nay"), vừa liệt kê trường hợp cạnh (bỏ, mở lại, cờ trùng, cờ kế
thừa, cờ tới sau khi duyệt). Bài không có một mẫu YAML hay một câu trả lời của `xem_muc`.
Countercheck / 反证复核: not needed; phần giới hạn đã chứa nhiều trường hợp cạnh, nên có thể dời bớt.
Judgment / 判断: người đọc mất ý chính (cờ là gì, khi nào chặn duyệt) giữa các ngoại lệ; người chấm demo cần thấy agent
nhận được gì.
Criterion / 维度: Clarity
Resolution / 解决或改判条件: viết ý chính trong ba câu; đưa quy tắc vào một bảng nhỏ (sự kiện, hệ thống làm gì); dời trường
hợp cạnh sang mục 5 hoặc phụ lục; thêm một khung ví dụ: một mục trong YAML và câu trả lời JSON của `xem_muc` kèm cảnh báo.
Status / 状态: unresolved

### D025: Kiểm tài liệu tham khảo: đủ 22 mục có thật, chín chỗ mô tả cần chỉnh

Type / 类型: unsupported_claim
Severity / 严重程度: minor
Location / 位置: Bảng 1; mục 2 (dẫn [21]); mục 4; danh mục tài liệu
Evidence / 证据: agent con mở nguồn chính cho cả 22 mục. Tiêu đề, tác giả, thứ tự tác giả, mã arXiv, DOI đều đúng; DOI của
LMKG đúng như ghi (ACL Anthology không dùng "v1/" cho mục này); arXiv 2610.32781 tồn tại. Các chỗ chỉnh xem bảng ở phần 9.
Countercheck / 反证复核: với từng chỗ, agent con trích câu của nguồn; không chỗ nào sai tới mức đổi kết luận của Bảng 1.
Judgment / 判断: không có trích dẫn bịa. Các chỗ lệch là tóm tắt gọn quá; người chấm biết công trình đó có thể bắt.
Criterion / 维度: Novelty (định vị), Clarity
Resolution / 解决或改判条件: sửa chín câu theo bảng ở phần 9; thêm thông tin xuất bản: GrOIL có bản ACM (DOI
10.1145/3799682.3840910); UniDataAgent được nhận ở ICDM 2026 Demo track; DRAGON-AI là J Biomed Semantics 15:19 (2024).
Status / 状态: unresolved

### D026: Đầu ra là "ontology nhẹ", chưa xuất OWL hay SKOS

Type / 类型: clarification
Severity / 严重程度: minor
Location / 位置: mục 5 "Quy mô và định dạng"
Evidence / 证据: bài tự nêu không có phân cấp lớp, tiên đề, kiểm nhất quán, không xuất OWL.
Countercheck / 反证复核: bài đã khai; ở CIKM, ACL hay ICDM demo điều này ít bị hỏi hơn ở ISWC, ESWC.
Judgment / 判断: ở hội nghị web ngữ nghĩa, chữ "ontology" sẽ bị chất vấn và hệ thống khó nối vào công cụ của cộng đồng.
Criterion / 维度: Significance
Resolution / 解决或改判条件: thêm xuất SKOS (khái niệm, nhãn, định nghĩa, quan hệ có nhãn, `dct:source` cho câu trích) hoặc
OWL tối thiểu; hoặc chọn nơi nộp không thuộc web ngữ nghĩa và gọi đầu ra là "lớp ngữ nghĩa có nguồn".
Status / 状态: unresolved

### D027: Chưa có video hay bản chạy thử công khai

Type / 类型: clarification
Severity / 严重程度: minor
Location / 位置: toàn bài
Evidence / 证据: bài không nêu video hay địa chỉ chạy thử.
Countercheck / 反证复核: not needed; quy định cụ thể tuỳ nơi nộp, chưa kiểm.
Judgment / 判断: với demo track, video ngắn thường là thứ người chấm xem trước tiên; ở bài này nó còn bù được việc ảnh giao
diện là tiếng Việt.
Criterion / 维度: Clarity, Reproducibility
Resolution / 解决或改判条件: video 3–5 phút theo chín bước, phụ đề tiếng Anh, dùng workspace đã lưu; ghi địa chỉ trong bài.
Status / 状态: unresolved

### D028: Mấy chỗ số và giao diện nhỏ

Type / 类型: clarification
Severity / 严重程度: minor
Location / 位置: mục 3 đoạn "Khi nào cổng câu trích chặn mục"; mục 2 "Triển khai"; Hình 3
Evidence / 证据: (1) lượt `qwen2.5:3b` qua ứng dụng còn 1 mục bị bỏ qua vì trùng (`skipped: 1` trong
`tn7_model_nho_qua_ung_dung.json`), bài chỉ nêu 6 nhận và 25 loại. (2) Lượt gọi thẳng hàm có `trung_ma: 2` ngoài 72 mục trùng
mã trong cùng câu trả lời; bài không nêu. (3) Bộ test qua 456/456 khi `onto-mcp` có trên PATH (`uv run pytest`); chạy bằng
python của venv mà không thêm PATH thì 1 test hỏng. (4) Hình 3: mục có cờ mở vẫn mang nhãn xanh "Tài liệu nói rõ" (mức
"chắc"), dễ làm người xem hiểu ngược.
Countercheck / 反证复核: con số 18/6 trong 24 mục loại vì câu trích kiểm lại được (2 câu trích rỗng tính vào 18); "khoảng
9.000 ký tự" khớp 8.609 ký tự của ba tệp `.md` và tệp `.sql`.
Judgment / 判断: không đổi kết luận; người kiểm số sẽ thắc mắc (1), (2).
Criterion / 维度: Clarity
Resolution / 解决或改判条件: nêu (1), (2) trong một vế câu; README ghi chạy test bằng `uv run pytest`; thẻ có cờ mở đổi
nhãn hoặc thêm nhãn "có chỗ nói khác".
Status / 状态: unresolved

### Vấn đề cũ ở mức minor (giữ mã, ghi gọn)

### D003: Bài nói chưa có đánh giá trong khi đã có bản thử

Type / 类型: clarification
Severity / 严重程度: minor
Location / 位置: mục 5 đoạn cuối
Evidence / 证据: bài nay nêu bản thử 32 câu và nói rõ chưa có đánh giá với người dùng thật.
Countercheck / 反证复核: not needed.
Judgment / 判断: đã hết; phần số còn thiếu ở [D020].
Criterion / 维度: Evidence
Resolution / 解决或改判条件: không cần thêm.
Status / 状态: resolved

### D004: Không có hình giao diện

Type / 类型: clarification
Severity / 严重程度: minor
Location / 位置: Hình 2–8
Evidence / 证据: bảy ảnh giao diện.
Countercheck / 反证复核: not needed.
Judgment / 判断: đã hết; phần dịch nhãn ở [D018].
Criterion / 维度: Clarity
Resolution / 解决或改判条件: không cần thêm.
Status / 状态: resolved

### D005: Chi tiết lệch và chỗ trống

Type / 类型: clarification
Severity / 严重程度: minor
Location / 位置: dòng đầu bài
Evidence / 证据: LICENSE MIT có trong repo; mã commit đã điền.
Countercheck / 反证复核: not needed.
Judgment / 判断: đã hết, trừ ghi chú repo riêng tư ở [D010].
Criterion / 维度: Reproducibility
Resolution / 解决或改判条件: xem [D010].
Status / 状态: resolved

### D006: Câu "không dùng LLM thứ hai để chấm" được nêu như ưu điểm

Type / 类型: clarification
Severity / 严重程度: minor
Location / 位置: mục 2 "Máy chấm"
Evidence / 证据: bài nay có máy chấm tuỳ chọn và nêu nó là ý kiến thứ hai.
Countercheck / 反证复核: not needed.
Judgment / 判断: đã hết.
Criterion / 维度: Clarity
Resolution / 解决或改判条件: không cần thêm.
Status / 状态: resolved

### D011: Phần giới hạn thiếu các giới hạn thật của ba bổ sung

Type / 类型: clarification
Severity / 严重程度: minor
Location / 位置: mục 5
Evidence / 证据: mục 5 nay nêu giới hạn của cờ, máy chấm và kho giữ bản tài liệu.
Countercheck / 反证复核: not needed.
Judgment / 判断: đã hết.
Criterion / 维度: Ethics / Limitations
Resolution / 解决或改判条件: không cần thêm.
Status / 状态: resolved

### D012: Các con số của bản thử nêu thiếu

Type / 类型: clarification
Severity / 严重程度: minor
Location / 位置: mục 5
Evidence / 证据: đủ số 32 câu; 10 câu không đáp án vẫn chưa nêu, đưa sang [D020].
Countercheck / 反证复核: not needed.
Judgment / 判断: đã hết phần cũ.
Criterion / 维度: Evidence
Resolution / 解决或改判条件: xem [D020].
Status / 状态: resolved

### D013: Mô tả thiếu ở phần tìm kiếm, chia khối và Hình 1

Type / 类型: clarification
Severity / 严重程度: minor
Location / 位置: mục 2
Evidence / 证据: bài nêu cách `tim` khớp, khối 60.000 ký tự và 40 dòng; khớp `studio/extract.py`.
Countercheck / 反证复核: đọc mã ở lượt này.
Judgment / 判断: đã hết.
Criterion / 维度: Clarity
Resolution / 解决或改判条件: không cần thêm.
Status / 状态: resolved

### D014: Giới hạn chung chưa nêu

Type / 类型: clarification
Severity / 严重程度: minor
Location / 位置: mục 5
Evidence / 证据: mục 5 nêu một tiến trình, ontology nhẹ, dữ liệu gửi ra ngoài, prompt injection.
Countercheck / 反证复核: not needed.
Judgment / 判断: đã hết.
Criterion / 维度: Ethics / Limitations
Resolution / 解决或改判条件: không cần thêm.
Status / 状态: resolved

### D017: Chỗ bài còn lệch hoặc nêu thiếu ở bản 2 và bản 3

Type / 类型: clarification
Severity / 严重程度: minor
Location / 位置: nhiều chỗ
Evidence / 证据: các câu lượt trước nêu (kết luận về model nhỏ, "người xem mọi mục", câu về dòng, thứ tự hình) đã sửa
trong bản 4; chỗ lệch mới đưa sang [D021], [D028].
Countercheck / 反证复核: đọc lại các đoạn tương ứng ở lượt này.
Judgment / 判断: đã hết phần cũ.
Criterion / 维度: Clarity
Resolution / 解决或改判条件: xem [D021], [D028].
Status / 状态: resolved

## 8. Novelty And Positioning

Nguồn: 22 tài liệu bài trích, kiểm qua nguồn chính ngày 2026-12-02. Không tìm thêm công trình mới ở lượt này.

| Work / source | What it already establishes | Overlap and remaining difference | Consequence / concern ID |
| --- | --- | --- | --- |
| Colrows [16] (tài liệu sản phẩm) | Đọc schema, hồ sơ cột, lịch sử truy vấn, tài liệu; người duyệt đồng ý, bỏ, sửa; hàng "Definition conflict" và "Agent semantic gap"; thay đổi không ghi đè; kiểm câu trích bằng mã trong "Ask your documents" | Gần nhất về tổng thể. Còn khác: mã đóng; tài liệu không nêu câu trích là điều kiện nhận mục ngữ nghĩa; không nêu mã băm theo mục | [D019], [D025] |
| Plant Memory [14] | Hàng chờ xác nhận, sửa, bỏ; giữ quyết định khi dựng lại; MCP; câu hỏi lỗ hổng; luật đọc trước, LLM đọc sau | Gần nhất trong các paper. Còn khác: không có phiên bản ("audited but not yet versioned"); lỗ hổng sinh từ mẫu dữ liệu chứ không từ câu agent trượt | Không |
| NVIDIA Auto Ontology [15] | Chuyên gia chứng nhận từng phần tử; MCP chỉ đọc; công cụ `check_answerable`; phần chưa chứng nhận vẫn được phục vụ | Khác: Ontology Studio chỉ phục vụ bản chốt; nhận định "giữ phần đã sửa khi biên dịch lại" cần thêm ngoại lệ | [D025] |
| UniDataAgent [6] (ICDM 2026 Demo) | Ontology doanh nghiệp có phiên bản, chuyên gia duyệt chọn lọc, phục vụ agent | Là tiền lệ demo track gần nhất về đề tài; nên nêu nơi đã nhận | [D025] |
| AEVS [3], LMKG [17], Every Edge Needs a Quote [18] | Câu trích nguyên văn, so khớp tất định, LLM xét sau | Khác: ở đây người quyết định thay LLM. Mô tả [18] cần thêm bước tham chiếu bằng model và chín tiêu chí bỏ phiếu | [D025] |
| Knowledge Pull Requests [19], SAGE [20] | Đưa mâu thuẫn cho người thay vì tự xử lý | Khác: cờ gắn vào mục đã có và bắt buộc căn cứ | Không |
| Vietnamese Legal Ontology [13] | KG pháp luật tiếng Việt, mỗi nút và cạnh có nguồn | Bài này nói nó đi theo năm giai đoạn của NVIDIA Auto Ontology; có thể nêu khi đặt Ontology Studio trong bối cảnh tiếng Việt | [D025] |

**Đánh giá.** Tính mới ở mức tích hợp: từng chặng đã có, phần khác còn lại là mã mở chạy trên một máy, bản chốt là thứ
duy nhất agent thấy, lỗ hổng lấy từ câu agent trượt, cờ mâu thuẫn bắt buộc căn cứ, và câu trích là điều kiện nhận cho cả
mục từ schema. Với demo track, mức này đủ nếu buổi trình diễn cho người xem thấy vòng chạy; điểm yếu là cơ chế được đặt
lên đầu lại là cơ chế ít thấy tác dụng nhất [D019].

## 9. Soundness And Claim Support

| Claim / location | Inspected support | Judgment | Consequence / concern ID |
| --- | --- | --- | --- |
| Số của kịch bản chín bước (mục 3) | `tn8_kich_ban.json` | Khớp từng số; chạy trên `2e26906` | [D022] |
| 1.249 đề xuất, mười lượt, 0 câu trích sai (mục 3) | `tn1_phan_a_tu_nhien.json`, `tn5_demo.json`, `tn6_*.json`, `tn8_kich_ban.json`, `tn7_*haiku*.json` | Cộng đúng 1.249; hai trong tám lượt "mặc định" là lần đề xuất thứ hai (39 và 57 mục), nên nói "mười lượt" hơi rộng | [D028] |
| Model nhỏ: 6 nhận, 25 loại, 24 vì câu trích (18/6), 1 quan hệ; lượt gọi thẳng 4 nhận, 29 + 72 loại | `tn7_model_nho_qua_ung_dung.json`, `tn7_muc_bi_loai_qwen3b_md.json`; kiểm lại câu trích với `tai-lieu-mau/` | Khớp; thiếu 1 mục bỏ qua vì trùng và `trung_ma: 2` | [D028] |
| Bản thử cài lỗi 200 mục (mục 5) | `tn1_bang.json`, `experiments/README.md` | Khớp: 40/40 F, 0/80 W+M, 40/40 P; LLM loại nhầm 0 (fable) và 1 (haiku) trên 80 | Không |
| 32 câu: 29/1/2 so với 30/0/2, chi phí hơn gấp đôi | `tn3_bang_b_c.json`, `tn3_loi_goi_b_c.json` | Khớp; 7,10 so với 3,06 USD; thiếu 10 câu không đáp án | [D020] |
| 3, 5, 3 cờ do model báo | `tn5_demo.json` (3), `tn6_buoc2.json` (5), `tn8` (3 + 2 tự gắn) | Khớp | Không |
| 456 test, ba lần chạy đều qua | Chạy lại một lần | 456 qua khi `onto-mcp` trên PATH | [D028] |
| Ngưỡng 8 ký tự, khối 60.000 ký tự và 40 dòng, câu "Chưa có trong ontology bản vN" | `studio/sources.py`, `studio/extract.py`, `studio/query.py` | Khớp | Không |
| "Người duyệt đồng ý, sửa hoặc bỏ từng mục" (tiêu đề, tóm tắt) | `tn8` bước 6–7: 80/83 duyệt hàng loạt | Nói quá so với kịch bản | [D021] |
| Ontology giúp agent tin cậy hơn (mục 1, động cơ) | Chỉ có bản thử c so với RAG | Chưa có chứng cứ | [D020] |

**Kiểm tài liệu tham khảo, chỗ cần chỉnh (xếp theo mức nặng).**

| Ref | Bài đang viết | Nguồn nói | Sửa |
|---|---|---|---|
| [18] | "So khớp chuỗi, rồi năm lời gọi LLM bỏ phiếu" | Có bước sửa ghép chuỗi và kiểm hình dạng tất định, nhưng trước đó có một bước tham chiếu bằng model; năm lời gọi bỏ phiếu theo chín tiêu chí; bản lưu là bản đệm bất biến có mã băm theo cạnh | "Sửa chuỗi và kiểm tất định, rồi năm lời gọi LLM bỏ phiếu"; "bản đệm bất biến" thay "bản lưu bất biến" |
| [15] | "Phần đã sửa được giữ khi biên dịch lại"; "có lấy mẫu giá trị" | Mỗi lần biên dịch chọn lại khoá ngoại ngữ nghĩa cho phép nối; issue #259: đặt lại hoặc dựng lại vẫn mất chứng nhận; tài liệu gọi là "value profiling" | Thêm ngoại lệ; đổi thành "lập hồ sơ giá trị" |
| [21] | Tầng: tất định, bộ giải, LLM, người | Tất định, rồi bộ giải và LLM, tranh luận chỉ khi chưa chắc, rồi người | Thêm bước tranh luận |
| [16] | "Qua MCP; chỉ phần đã duyệt" | Trang MCP không nói; trang Review & Curation và Concepts nói | Trích đúng hai trang đó |
| [14] | "Phục vụ cả fact chưa duyệt, có ghi là chưa duyệt" | Máy chủ dặn client "describe proposed facts as unverified"; không nói thẳng MCP trả chúng | Viết "dặn agent nói rõ fact chưa xác minh" |
| [1] | Nguồn cho từng phần tử: "Có" | Tóm tắt nói "provenance-annotated ontology fragments" | Kiểm phần thân hoặc viết "có, theo mảnh" |
| [3] | "Không khớp thì LLM xét" | Bộ ba không khớp được LLM kiểm, không khớp lại | Đã gần đúng; giữ "LLM kiểm lại" |
| [5] | "Có phiên bản" | "Versioned ontology state", không nêu quay lui | Viết "trạng thái có phiên bản" |
| [8] | "Trong ngành y sinh" | Đánh giá trên mười ontology: y sinh, môi trường, thực phẩm | Viết "y sinh và ngành gần" |

## 10. Evaluation And Reproducibility

Với demo paper, chứng cứ cần có là hệ thống chạy được, kịch bản làm được, và người khác dựng lại được. Hai điều đầu đã
có: 456 test, chín bước có dữ liệu thô, workspace dự phòng. Điều thứ ba còn ba chỗ: repo riêng tư [D010]; số lấy từ commit
khác commit được mô tả [D022]; test cần `uv run` mà README chưa nói [D028]. Script, prompt và kết quả thô nằm trong
`paper/experiments/`, kèm chi phí và thời gian từng lời gọi.

Phần định lượng là phần thêm, không bắt buộc. Có hai thí nghiệm rẻ mà đáng làm vì chúng trả lời đúng câu người chấm sẽ hỏi:
điều kiện a của `tn3_agent.py` [D020] (khoảng 10 phút, vài USD), và một lượt cổng câu trích trên đầu vào thật hơn [D019].
Không cần thống kê nhiều lượt cho demo track; một lượt có ghi rõ là đủ. Đánh giá với người dùng thật là việc sau khi nộp.

## 11. Reviewer Perspectives And Synthesis

Một lượt chấm, ba góc nhìn trong cùng một agent; không có người chấm độc lập riêng ở lượt này. Agent con chỉ kiểm tài
liệu tham khảo và không thấy điểm hay nhận định chấm.

- **Góc người chấm demo track (ưu tiên xem được gì).** Thích: kịch bản chín bước rõ, có cờ đỏ, có agent trả "chưa có" và
  danh sách lỗ hổng. Trừ: không có video, chữ trên ảnh tiếng Việt, cơ chế đầu bảng không chặn gì trong buổi trình diễn
  [D018], [D019], [D027].
- **Góc người chấm kỹ thuật (đọc số và mã).** Số khớp hết, test qua, mô tả mã đúng ở những chỗ đã kiểm. Trừ: commit lệch
  [D022], vài con số bỏ sót [D028].
- **Góc phản biện mạnh nhất.** "RAG rẻ hơn mà không kém, cổng câu trích không bắt gì, người duyệt bấm duyệt tất cả: vậy hệ
  thống thêm được gì?" [D019], [D020], [D021]. Câu trả lời tốt nhất bài có: truy vết được (nguồn, bản chốt, căn cứ người
  duyệt có trong câu trả lời ở bước 8), và cờ đưa đúng câu sai của bản thử cho người quyết định. Bài chưa có số cho câu
  trả lời này.
- **Góc có lợi nhất.** Một hệ thống trung thực, chạy được, có dữ liệu, giải bài toán có thật ở doanh nghiệp Việt Nam, đặt
  đúng vị trí so với Colrows. Đủ cho demo track nếu trình bày bằng tiếng Anh và có video.
- **Tổng hợp.** Các góc đồng ý ở chỗ: nội dung đáng ở mức 6; dạng hiện tại giữ điểm ở 5. Phần nâng điểm nhiều nhất không
  phải mã mới mà là bản tiếng Anh, video, và một thí nghiệm nhỏ cho thấy bước người duyệt có ích.

## 12. Critical Reviewer Ratings

### Relative Progress / 相对进步

So bản 3 (commit `542d96b`, điểm của lượt trước) với bản 4 theo cùng hợp đồng.

| Dimension | Historical | Current | Delta | Weight | Issue IDs |
|:---|:---:|:---:|:---:|:---:|:---|
| Novelty / 新颖性 | 3 | 3 | 0 | 1/7 | Không đổi |
| Soundness / 正确性 | 4 | 4 | 0 | 1/7 | [D015] vá thêm ở `65def14`, chưa chạy với model thật |
| Evidence / 证据 | 4 | 4 | 0 | 1/7 | Không đổi |
| Significance / 意义 | 3 | 3 | 0 | 1/7 | Không đổi |
| Clarity / 清晰度 | 4 | 4 | 0 | 1/7 | [D017] hết; [D021] là vấn đề có từ trước |
| Reproducibility / 可复核性 | 3 | 3 | 0 | 1/7 | [D010] còn; [D022] có ở cả hai bản |
| Ethics / Limitations / 伦理与局限 | 4 | 4 | 0 | 1/7 | Không đổi |

Tổng delta có trọng số: 0. Phân loại: **unchanged**. Bản 4 sửa các câu lệch lượt trước nêu và vá thêm cờ kế thừa, nhưng
chưa đủ để đổi một bậc điểm nguyên ở chiều nào. Các vấn đề mới thấy ([D019]–[D028]) đều có từ bản 3, nên không trừ riêng
bản 4.

### Absolute Readiness / 绝对成熟度

Chấm độc lập bản 4 theo kỳ vọng chung của demo track quốc tế. Hai chiều khác điểm lượt trước (Clarity 3 thay 4,
Evidence giữ 4) do cách nhìn của người chấm lượt này, không do bài lùi; xem phần Confidence.

**Scorecard**

| Dimension | Score (1-5) | Confidence (1-5) | Evidence basis | Deduction / score-change condition |
|:---|:---:|:---:|:---|:---|
| Novelty / 新颖性 | 3 | 4 | Mục 4, Bảng 1; kiểm 22 nguồn | Mới ở mức tích hợp; Colrows làm phần lớn vòng [D019]. Lên 4 khi phần khác được đặt đúng chỗ và có cảnh cổng chặn mục ở đầu vào thật |
| Soundness / 正确性 | 4 | 4 | Mục 2; 456 test; kết quả thô | Cơ chế mô tả đúng ở chỗ đã kiểm; trừ vì demo chạy trên commit cũ [D022] |
| Evidence / 证据 | 4 | 4 | Mục 3, mục 5; `tn8`, `tn1`, `tn3`, `tn7` | Cả vòng có dữ liệu; trừ vì lợi ích của người duyệt chưa có số [D020] và tiêu đề nói quá [D021]. Xuống 3 nếu người chấm coi động cơ ở mục 1 là claim chính |
| Significance / 意义 | 3 | 3 | Mục 1, mục 5 đoạn cuối | Bản thử không hơn RAG [D020]; cổng chỉ có tác dụng với model 3B [D019]; ontology nhẹ [D026]. Lên 4 khi điều kiện a cho thấy lợi ích, hoặc có một lần dùng thật |
| Clarity / 清晰度 | 3 | 4 | Toàn bài; mục 2 đoạn cờ | Bỏ qua ngôn ngữ: đoạn cờ quá dày, thiếu ví dụ đầu ra, tiêu đề lệch kịch bản [D021], [D024]. Ngôn ngữ và định dạng là điều kiện nộp [D018]. Lên 4 khi sửa [D021], [D024] trong bản tiếng Anh |
| Reproducibility / 可复核性 | 3 | 4 | Dòng 7–8; `experiments/`; chạy test | Script và dữ liệu thô đầy đủ; trừ vì repo riêng tư [D010] và commit lệch [D022]. Lên 4 khi repo công khai và kịch bản chạy lại trên commit được mô tả |
| Ethics / Limitations / 伦理与局限 | 4 | 4 | Mục 5 | Giới hạn đầy đủ hiếm thấy; trừ vì chưa nói bộ mẫu soạn với LLM [D023]. Lên 5 khi thêm câu đó |

**Overall:** 5  | **Scholarly Confidence:** 3

**Recommendation:** borderline
**Verdict:** Giữa 5 và 6, điều quyết định là bài chưa ở dạng nộp được cho demo track quốc tế [D018] và mã chưa xem được
[D010]. Hai việc này xong thì nội dung đứng ở 6. Từ 6 lên 7 cần một trong hai: số cho thấy bước người duyệt giúp agent
[D020], hoặc cảnh cổng câu trích chặn mục ở đầu vào thật [D019]; cộng video [D027].

**Score-Change Conditions**

| Change | Condition | Likely affected dimensions | Expected movement |
| --- | --- | --- | --- |
| Raise score | Bản tiếng Anh theo mẫu, đúng độ dài; sửa tiêu đề [D021] và đoạn cờ [D024] | Clarity | Clarity có thể lên 4; overall có thể lên 6 |
| Raise score | Chạy điều kiện a; báo 32 + 10 câu cho a, b, c [D020] | Significance, Evidence | Significance có thể lên 4; không bảo đảm |
| Raise score | Một lượt cổng chặn mục trên PDF scan hoặc model 7–14B [D019]; video [D027] | Novelty, Significance | Novelty có thể lên 4 |
| Raise score | Chạy lại kịch bản trên commit cuối [D022]; repo công khai [D010] | Reproducibility, Soundness | Reproducibility có thể lên 4 |
| Lower score | Điều kiện a vẫn kém RAG mà bài không đổi lập luận động cơ | Significance | Có thể xuống 2 |
| Lower score | Chạy lại trên commit cuối cho thấy cờ kế thừa gắn nhầm nhiều | Soundness | Có thể xuống 3 |
| No quick change | Đánh giá với người nghiệp vụ và tài liệu thật | Significance, Evidence | Cần cho bài nghiên cứu, không cần cho demo |

### Confidence And Comparability / 置信度与可比性

- **So sánh được tới đâu.** Cùng thang, cùng trọng số, cùng bảy chiều. Bản 3 không còn trên đĩa; điểm bản 3 lấy từ lượt
  trước, do một người chấm khác tổng hợp. Lượt này không đọc lại bản 3 nên không so từng câu.
- **Vì sao điểm tuyệt đối khác điểm so sánh.** Clarity 3 trong bảng tuyệt đối là cách nhìn của người chấm lượt này về đoạn
  cờ và tiêu đề, áp cho cả bản 3; không phải bài lùi, nên bảng so sánh giữ 4.
- **Tin cậy.** 4/5 cho kiểm số (mọi con số đối chiếu được với tệp thô) và kiểm tài liệu (đọc nguồn chính cho cả 22 mục).
  3/5 cho điểm chung: chưa chọn nơi nộp, và việc người chấm coi động cơ ở mục 1 là claim chính hay chỉ là bối cảnh sẽ
  đổi chiều Evidence và Significance.
- **Không mù.** Người chấm biết điểm bản 3 sau khi đã tự chấm phần lớn.

## 13. Questions And Decision Conditions

1. **(Quyết định của tác giả, [D018], [D026])** Nhắm hội nghị nào? ISWC hoặc ESWC demo sẽ hỏi về OWL và chữ "ontology";
   CIKM, ICDM hoặc ACL demo ít hỏi hơn. UniDataAgent [6], đề tài gần nhất, được nhận ở ICDM 2026 Demo.
2. **(Bổ sung chứng cứ, [D020])** Chạy điều kiện a trên bản v2 đã duyệt thì câu hạn gửi hoá đơn có đúng không, và tỉ lệ
   đúng so với RAG ra sao? Câu trả lời quyết định nên giữ lập luận "đáng tin hơn" hay chuyển sang "truy vết được".
3. **(Làm rõ, [D019])** Tác giả muốn đóng góp chính là cổng câu trích hay vòng quản trị? Cả hai đứng được, nhưng tiêu đề
   và tóm tắt cần chọn một.
4. **(Làm rõ, [D023])** Bộ tài liệu mẫu soạn tay hay soạn với LLM?

## 14. Action Priorities And Re-Review

**Việc nên làm, xếp theo mức nâng điểm.** Không gồm việc công khai repo [D010], tác giả tự làm.

| ID | Priority / severity | Required change | Why it matters | Status / version |
| --- | --- | --- | --- | --- |
| D018 | 1 / critical | Bản tiếng Anh theo mẫu nơi nộp, đúng độ dài; dựng Hình 1; dịch nhãn ảnh; bảng tên công cụ MCP | Không có thì không vào vòng chấm nội dung | unresolved / bản 4 |
| D020 | 2 / major | Chạy điều kiện a của `tn3_agent.py`; báo 32 + 10 câu cho a, b, c | Trả lời câu "RAG rẻ hơn mà không kém" | unresolved / bản 4 |
| D019 | 3 / major | Đổi trọng tâm tiêu đề và tóm tắt sang vòng quản trị; một lượt cổng chặn mục trên PDF scan hoặc model 7–14B | Đóng góp chính phải thấy được trong buổi trình diễn | unresolved / bản 4 |
| D027 | 4 / minor | Video 3–5 phút, phụ đề tiếng Anh, từ workspace đã lưu | Người chấm demo xem video đầu tiên; bù ảnh tiếng Việt | unresolved / bản 4 |
| D022 | 5 / major | Chạy lại `tn8_kich_ban.py` trên commit cuối; cập nhật số và ảnh; bỏ hai câu khai commit cũ | Demo phải là mã được mô tả | unresolved / bản 4 |
| D021 | 6 / major | Tiêu đề và tóm tắt: "mỗi mục cần một quyết định ghi lại của người" | Tiêu đề hứa điều kịch bản không làm | unresolved / bản 4 |
| D024 | 7 / minor | Ba câu ý chính về cờ, bảng quy tắc, dời trường hợp cạnh; khung ví dụ YAML và `xem_muc` | Đoạn khó đọc nhất bài | unresolved / bản 4 |
| D025 | 8 / minor | Sửa chín câu mô tả công trình khác; thêm thông tin xuất bản của [2], [6], [8] | Người biết công trình đó sẽ bắt | unresolved / bản 4 |
| D026 | 9 / minor | Xuất SKOS hoặc OWL tối thiểu, hoặc chọn nơi không thuộc web ngữ nghĩa | Chỉ quan trọng nếu nộp ISWC, ESWC | unresolved / bản 4 |
| D023 | 10 / minor | Một câu: bộ mẫu soạn với LLM, là một lý do cổng ít chặn | Repo và bài đang nói khác nhau | unresolved / bản 4 |
| D028 | 11 / minor | Nêu mục bỏ qua và `trung_ma`; README ghi `uv run pytest`; nhãn thẻ có cờ mở | Người kiểm số sẽ hỏi | unresolved / bản 4 |
| D015 | 12 / minor | Gộp vào D022 | Phần còn lại đã khai ở mục 5 | partially_resolved / bản 4 |
| D010 | – / major | Công khai repo, gắn tag commit | Tác giả tự làm | partially_resolved / bản 4 |
| D001, D002, D003, D004, D005, D006, D007, D008, D009, D011, D012, D013, D014, D016, D017 | – | Đã xong | | resolved / bản 4 |

**Nhật ký các lượt.**

- Lượt 1 và 2 (2026-12-01): bản gốc, bản 1, bản 2; điểm chung 5. Chi tiết ở bản lưu của các lượt trước.
- Lượt 3 (2026-12-01): bản 3, commit `542d96b`; tổng hợp hai người chấm; điểm chung 5, lên 6 khi repo công khai.
- Lượt 4 (2026-12-02, báo cáo này): bản 4, commit `65def14`; một agent Claude ngữ cảnh mới, kiểm số và 22 tài liệu tham
  khảo. Tiến bộ so với bản 3: unchanged. Điểm tuyệt đối: 5, tin cậy 3. Mười lăm vấn đề cũ được xác nhận đã hết; mười một vấn
  đề mới ([D018]–[D028]), đều có từ bản 3.
