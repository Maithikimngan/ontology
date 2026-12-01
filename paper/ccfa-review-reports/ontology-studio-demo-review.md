# Review: Ontology Studio (bản thảo demo paper), chấm lại lần hai

## 1. Review Information

- **Template:** ccfa-review-1. **Mode:** version-comparison. **Detail:** detailed. **Rubric:** generic-7, dùng cho cả hai
  bản (hợp đồng so sánh được giữ nguyên từ lượt chấm đầu).
- **Bản cũ:** `1-demo-paper.md` trước khi sửa, ngày 2026-12-01, mô tả commit `db0e599`. Tệp đã bị ghi đè; nội dung còn
  trong lịch sử phiên làm việc, không còn trên đĩa.
- **Bản 1:** bản sửa lần đầu, cùng ngày, mô tả `db0e599` cộng nhánh `bo-sung-demo` chưa commit. Đã bị ghi đè.
- **Bản 2 (bản đang chấm):** `1-demo-paper.md` sau lần sửa thứ hai, mô tả commit `9c2ef45` (nhánh `bo-sung-demo`, có
  LICENSE MIT, chưa đẩy lên GitHub). Các mục 2, 8, 11, 12 dưới đây nói về bản 2; mô tả từng vấn đề ở mục 6 và 7 giữ lời
  của lần chấm bản 1, kèm trạng thái mới.
- **Loại đóng góp:** demo / system description. **Nơi nộp:** chưa chọn; chấm theo kỳ vọng chung của demo track.
- **Hợp đồng so sánh:** bảy chiều của generic-7, thang 1 tới 5, trọng số bằng nhau; điểm chung 1 tới 10; ngưỡng phân loại
  tiến bộ là 0 (dưới 0 là lùi, trên 0 là tiến); một lỗi có sẵn từ bản cũ mà giờ mới thấy thì tính cho cả hai bản.
- **Ai chấm bản mới.** Bản sửa do Claude (phiên này) viết, nên phần chứng cứ lấy từ hai người chấm không tham gia sửa:
  - Một agent Claude ngữ cảnh mới: đối chiếu từng câu của bài với mã, kết quả chạy và ảnh; chạy bộ test (441 qua); tự
    tái hiện ba lỗi bằng model giả; tìm công trình đã có cho ba bổ sung.
  - `gemini-4-neon-xhigh` qua Antigravity: chấm bài và tính mới, không được xem điểm cũ; nhận bản thảo dán trong prompt,
    không xem được ảnh và mã. Câu trả lời nguyên văn: `.aris/traces/novelty-check/2026-12-01_run02/reviewer_response.md`.
  - Một lượt đọc tài liệu Colrows (tám trang) để phân xử một điểm Gemini nêu.
  - Bản 2 được chấm theo cùng cách: một agent Claude mới (đọc mã, chạy 450 test, tự viết script thử phá quy tắc ghi
    căn cứ) và `gemini-4-neon-xhigh` (nguyên văn ở `.aris/traces/novelty-check/2026-12-01_run03/reviewer_response.md`).
  Tôi tổng hợp và quyết định điểm; tôi không phải người chấm độc lập của bản này.
- **Chưa kiểm:** quy định nơi nộp; giao diện khi thao tác tay; toàn văn của phần lớn công trình trong Bảng 1.

## 2. Expected Review Outcome

**Bản 2 hết hai lỗi nặng nhất của bản 1 nhưng điểm chưa đổi: vẫn 5/10, borderline.** Hai người chấm độc lập cho cùng kết
luận (Gemini 5/10; agent Claude không chấm điểm chung, chấm từng chiều tương đương).

- **Đã hết:** mô tả sai Colrows [D007]; đường vòng Bỏ rồi Mở lại [D008, phần gốc]; số của bản thử nêu thiếu [D012]; thiếu
  mô tả tìm kiếm, chia khối, Hình 1 [D013]; giới hạn chung [D014].
- **Còn chặn điểm, theo thứ tự:**
  1. Mã chưa công khai: commit mới chỉ có trên máy tác giả [D010].
  2. Luật số 1 (cổng câu trích) chưa lần nào chặn một mục: 0 trên 796 đề xuất. Bước agent và lỗ hổng chưa có trong
     lượt chạy nào [D009].
  3. Cơ chế cờ còn bốn lỗ hở mới tìm ra [D015], và hai câu mô tả hành vi sai trong trường hợp với tới được [D016].

Ba việc này không sửa được bằng cách viết lại bài. Mức tin cậy: 4/5.

## 3. Desk Rejection Assessment

| Hạng mục | Kết quả | Căn cứ |
|---|---|---|
| Hoàn chỉnh để chấm | Concern | Dòng đầu bài còn ghi chú "nhánh chưa commit, điền mã commit sau" [D010] |
| Ngôn ngữ và định dạng | Concern | Tiếng Việt, Markdown |
| Phù hợp chủ đề | Pass | Công cụ dựng ontology có người trong vòng lặp, phục vụ agent |
| Video, bản chạy thử, số trang | Not assessed | Chưa có nơi nộp |

## 4. Summary And Contributions

Bài mô tả một ứng dụng web: LLM đề xuất mục ontology kèm câu trích; mã loại mục có câu trích không tìm thấy; người duyệt
từng mục; chốt phiên bản; agent đọc bản chốt qua MCP và nhận "chưa có" khi trượt; từ khoá trượt quay về người duyệt. Bản
sửa thêm ba cơ chế: cờ mâu thuẫn khi tài liệu đọc sau nói khác mục đã có; máy chấm LLM tuỳ chọn chỉ gắn nhãn; ghim mã băm
tài liệu theo từng mục và kiểm lại câu trích khi tài liệu đổi. Bài nêu ba điểm khác so với Plant Memory, Auto Ontology và
Colrows, và trình bày kịch bản chín bước với số từ một lượt chạy thật trên bộ tài liệu tự soạn.

## 5. Strengths

1. **Kịch bản dựa trên một lượt chạy thật.** Mục 3 ghi model, ngày, tệp kết quả thô; agent đối chiếu xác nhận 150 mục, 4
   khối, 0 mục bị loại, 3 cờ, 2 trên 150 mục bị nghi đều khớp `tn5_demo.json`.
2. **Cờ mâu thuẫn bắt được lỗi đã biết.** Chỗ "ngày 5 và ngày 10" bị mất ở bản thử trước nay hiện thành cờ kèm câu trích
   (Hình 3 khớp workspace). Cả hai người chấm xếp cơ chế này ở mức mới trung bình.
3. **Mô tả mã phần lớn chính xác.** Agent đối chiếu xác nhận mọi con số của mục 2 (60.000, 60, 200, 120, 8, 20, 20.000,
   30, 10, 30 ngày, 20 từ khoá, 441 test trong đó 16 test mới) và hành vi chính của ba bổ sung.
4. **Phần giới hạn vẫn thẳng.** Mục 5 tự nêu bản thử không cho thấy lợi thế so với RAG và cờ phụ thuộc model. Gemini chấm
   chiều này 4/5 và gọi là "unusually candid".
5. **Xử lý đường dẫn trong kho ghim an toàn.** Agent kiểm và không thấy lỗi: tên tệp là mã băm tự tính, đọc lại đòi đúng
   64 ký tự hex.

## 6. Major Concerns

### D001: Hai bước của kịch bản không trình diễn được

Type: confirmed_flaw
Severity: major
Location: Mục 3 của bản cũ, bước 2 và nửa sau bước 3
Evidence: Bản cũ hứa cho xem danh sách mục bị loại và mục "các nguồn nói khác nhau", cả hai không xuất hiện trên bộ mẫu. Bản mới bỏ bước mục bị loại khỏi kịch bản và thay bước mâu thuẫn bằng cờ có thật (3 cờ trong `tn5_demo.json`).
Countercheck: Agent đối chiếu xác nhận nút Đồng ý bị khoá tới khi có căn cứ và Hình 3 khớp workspace. Phần chưa xong chuyển sang [D009].
Judgment: Vấn đề gốc đã hết.
Criterion: Evidence
Resolution: Đã làm.
Status: resolved
Origin: inherited. First seen: bản cũ. Applies to: historical.

### D002: Bảng so sánh thiếu các hệ thống gần nhất

Type: unsupported_claim
Severity: major
Location: Mục 4, Bảng 1
Evidence: Bản mới thêm Plant Memory, NVIDIA Auto Ontology, Colrows, LMKG, "Every Edge Needs a Quote" và hai cột mới.
Countercheck: Các dòng Plant Memory, Auto Ontology, LMKG, "Every Edge" khớp câu trích từ nguồn. Dòng Colrows sai, tách thành [D007].
Judgment: Đã xử lý phần thiếu; phần sai là vấn đề mới.
Criterion: Novelty
Resolution: Đã làm, trừ [D007].
Status: partially_resolved
Origin: inherited. First seen: bản cũ. Applies to: both.

### D007: Bài mô tả sai Colrows và dựa một điểm khác biệt vào mô tả sai đó

Type: confirmed_flaw
Severity: major
Location: Mục 4: dòng Colrows của Bảng 1; câu "Auto Ontology và Colrows không đọc tài liệu"; câu "Hàng lỗ hổng lấy từ câu agent tìm trượt có ở Colrows"
Evidence: Tài liệu Colrows đọc ngày 2026-12-01 (tám trang): "scanners and knowledge pipelines read schemas, profiles, query history, analytics platforms, and documents, and propose ... business terms" (concepts.html); tệp tải lên là "a semantic knowledge source: Colrows extracts business terms, metrics, and other knowledge from it as signals for curators to review" (document-sources.html); "Every quote is checked in code to be a verbatim substring of the source. Claims whose quote is not found are dropped." (ask-your-documents.html); "Colrows exposes the semantic execution layer over the Model Context Protocol" (mcp.html); "Versioned - changes never overwrite prior definitions" (concepts.html); loại yêu cầu "Definition conflict: two or more definitions disagree on what a term means" (review-curation.html).
Countercheck: Lượt đọc trước chỉ mở trang review-curation, trang đó không nhắc tài liệu; đó là lý do bài viết sai. Phép kiểm câu trích của Colrows áp cho câu trả lời của tính năng hỏi tài liệu, không phải cho việc nhận mục vào lớp ngữ nghĩa; trang đã đọc không nói mục rút từ tài liệu có phải kèm câu trích không. Colrows là sản phẩm thương mại đóng, không có paper.
Judgment: Một trong ba điểm khác biệt của bài (đầu vào gồm tài liệu) sụp với Colrows. Colrows là hệ thống gần nhất về tổng thể, gần hơn Plant Memory ở các chặng phiên bản, MCP, lỗ hổng và mâu thuẫn định nghĩa.
Criterion: Novelty
Resolution: Sửa dòng Colrows (đầu vào có tài liệu; có MCP; có phiên bản; có "Definition conflict"; kiểm câu trích ở tính năng hỏi tài liệu). Viết lại điểm khác biệt còn đứng được: mã nguồn mở; câu trích là điều kiện nhận từng mục ontology; bản chốt đánh số; mã băm theo mục.
Status: resolved
Origin: revision_regression. First seen: bản mới. Applies to: current.

### D008: Mã và bài không khớp về "buộc ghi căn cứ"

Type: confirmed_flaw
Severity: major
Location: Tóm tắt ("buộc người duyệt ghi căn cứ"); mục 2 "Chỗ nói khác mục đã có" ("chỉ được đồng ý hay sửa khi người duyệt ghi căn cứ"; "Chạy lại không mở lại cờ đã xử lý"; "Từ lượt đọc thứ hai"); mục 3 bước 5
Evidence: (a) `store.decide` đóng mọi cờ mở khi thao tác khác `mo_lai`, kể cả `bo` không cần ghi chú (`studio/store.py:174-178`); agent tái hiện: Bỏ, Mở lại, Đồng ý với ghi chú rỗng cho ra mục đã duyệt và cờ đã xử lý. (b) Khoá chống trùng của cờ là cặp (mục, câu trích); agent tái hiện: chạy lại với một đoạn ngắn hơn của cùng câu thì thêm cờ mới. (c) Hướng dẫn báo mâu thuẫn được thêm từ khối thứ hai của ngay lượt đầu (`studio/extract.py:300-308`), không phải từ lượt chạy thứ hai; cả 3 cờ trong lượt chạy thật sinh ra trong một lượt. (d) Mục đã duyệt mà có cờ tới sau vẫn được chốt và phục vụ qua MCP; số đếm `mau_thuan_mo` chỉ nằm trong `index.json`, không hiện ở giao diện hay MCP.
Countercheck: Mục 5 có nêu "Cờ tới sau khi mục đã duyệt không chặn việc chốt". Bài không nêu (a), (b), (c). Gemini, không xem mã, cũng nêu (d) là mâu thuẫn giữa tóm tắt và mục 5.
Judgment: Câu trong tóm tắt mạnh hơn điều mã làm. (a) là lỗi thật của mã, do bản sửa đưa vào.
Criterion: Soundness
Resolution: Sửa mã: Bỏ không đóng cờ, hoặc Mở lại mở lại cờ; khoá cờ không dựa nguyên chuỗi câu trích. Sửa bài: "từ khối thứ hai"; nêu rõ cờ chỉ trỏ được tới mục của khối hay lượt trước; hiện số cờ mở khi chốt.
Status: partially_resolved
Origin: revision_regression. First seen: bản mới. Applies to: current.

### D009: Kịch bản mô tả thao tác chưa từng chạy theo đúng cách đó

Type: unsupported_claim
Severity: major
Location: Mục 3 bước 2, bước 5, bước 9; đoạn cuối mục 3
Evidence: Lượt chạy thật do script `tn5_demo.py` gọi thẳng hàm, không qua nút bấm và không qua `ONTO_CHAM_MODEL`; workspace không có `last_job.json` nên dòng tóm tắt lượt chạy không hiện; nhận xét máy chấm ghi "claude" dù model là haiku (thấy trong Hình 4). Bước 5 (đề xuất lần hai) chưa chạy với model thật. Không bước nào cho thấy một mục lấy từ tệp `.sql`. Bước 9: `kiem_lai` chỉ cảnh báo, mục vẫn giữ trạng thái đã duyệt, và không có chỗ nào trên giao diện để xem bản tài liệu đã ghim.
Countercheck: Đường qua nút bấm có test với model giả (`test_de_xuat_co_may_cham_va_co_mau_thuan`); bước 9 chạy đúng như mô tả theo agent đối chiếu. Bài có ghi buổi trình diễn dùng workspace chạy sẵn.
Judgment: Kịch bản khả thi hơn bản cũ nhiều, nhưng ba chỗ còn là mô tả chứ chưa phải việc đã làm. Cổng câu trích, luật số 1 của bài, không có lúc nào hoạt động trước mắt người xem.
Criterion: Evidence
Resolution: Chạy lại đúng qua giao diện, gồm cả lần đề xuất thứ hai; thêm một bước mở một mục lấy từ `.sql`; cho xem một mục bị loại bằng tài liệu chuyển từ PDF hoặc model yếu hơn; ghi model thật vào nhận xét máy chấm.
Status: resolved
Origin: revision_regression. First seen: bản mới. Applies to: current.

### D010: Bài mô tả mã chưa công khai

Type: confirmed_flaw
Severity: major
Location: Dòng đầu bài; mục 2 "Triển khai"
Evidence: Ba bổ sung nằm trên nhánh `bo-sung-demo`, chưa commit, chưa đẩy lên; commit công khai `db0e599` không có chúng. Repo chưa có LICENSE.
Countercheck: Bài tự ghi điều này trong ngoặc vuông. Bộ test trên nhánh qua 441 theo lượt chạy lại của agent.
Judgment: Người chấm tải mã về sẽ không thấy ba cơ chế mà bài lấy làm trung tâm.
Criterion: Reproducibility
Resolution: Sửa [D008] rồi commit, gộp, điền mã commit; thêm LICENSE.
Status: partially_resolved
Origin: revision_regression. First seen: bản mới. Applies to: current.

### D015: Cơ chế cờ còn bốn lỗ hở

Type: confirmed_flaw
Severity: major
Location: Mục 2 "Chỗ nói khác mục đã có"; mục 3 bước 3, bước 6; mục 5
Evidence: Agent Claude tái hiện bằng model giả trên commit `9c2ef45`: (a) cờ tới trong lúc mục đang ở trạng thái đã bỏ thì bị loại (`extract.py:260-261`, `store.py:108-114`); mở lại rồi đồng ý không cần căn cứ. (b) Khoá chống trùng (mục, tệp, dòng) sai theo hai hướng: cùng một câu sau khi tài liệu xê dịch một dòng thì mở cờ mới trên mục đã xử lý; một câu nói khác mới nằm cùng dòng (cùng đoạn, vì tài liệu mẫu để mỗi đoạn một dòng) với cờ đã xử lý thì bị bỏ qua và không vào danh sách bị loại. (c) Quy tắc bảo vệ mã mục chứ không bảo vệ nội dung: ở lần đề xuất thứ hai của lượt chạy, model đề xuất `luat_mot_nganh_nghe_chinh` ở mức "chắc", chính là câu đã thành cờ trên `hkd_nganh_chinh`, và mục mới này duyệt hàng loạt được mà không cần căn cứ. (d) Cảnh báo cho agent chỉ có ở bản chốt sau khi cờ tới; `diff` không xét trường `noi_khac` nên giao diện báo agent đã cập nhật và không nhắc chốt lại; sau khi cờ được xử lý, bản chốt cũ vẫn mang cảnh báo.
Countercheck: Phần gốc của [D008] đã hết: mọi chuỗi của bốn thao tác, duyệt hàng loạt và đề xuất lại cùng dòng đều bị chặn; lượt chạy qua ứng dụng cho mã 400 ở cả hai phép thử. Mục 5 nêu giới hạn trùng nghĩa khác mã và việc cờ phụ thuộc thứ tự, nhưng không nêu (a), (b), (d). Gemini, không xem mã, nêu thêm rằng bước 3 của kịch bản phụ thuộc việc tệp `.sql` tình cờ đứng giữa theo thứ tự tên.
Judgment: Cơ chế hoạt động trong trường hợp trình diễn nhưng yếu hơn bài mô tả ở các trường hợp cạnh.
Criterion: Soundness
Resolution: Giữ cờ cho mục đã bỏ và mở lại khi mục được mở lại; đổi khoá chống trùng sang câu trích đã chuẩn hoá có xét chứa nhau; cho `diff` xét `noi_khac` và nhắc chốt lại; nêu (c) trong mục 5 hoặc cho mục mới trùng câu trích với một cờ kế thừa cờ đó.
Status: partially_resolved
Origin: (a), (c) có từ bản 1; (b), (d) do lần sửa thứ hai đưa vào. First seen: bản 2. Applies to: current.

### D016: Hai câu mô tả hành vi sai trong trường hợp với tới được

Type: confirmed_flaw
Severity: major
Location: Mục 2 "Giữ bản tài liệu theo lượt" ("máy chủ từ chối tải lên và gỡ tài liệu"); mục 2 "Máy chấm" ("nhận xét bị xoá khi người duyệt sửa mục")
Evidence: Agent Claude tái hiện: `POST /cau-truc/luu` không bị chặn trong lúc đang đề xuất (`app.py:316-333`), và đó là đường nạp tệp `.sql`; máy chấm chạy nền vài phút trong khi mục đã sửa được, và `set_cham` (`store.py:125-139`) ghi nhận xét cho mục vừa bị sửa, nên nhận xét về chữ cũ quay lại.
Countercheck: Hai đường tải lên và gỡ tài liệu thường có chặn (mã 409, có test). Trong lượt chạy, sửa mục sau khi máy chấm xong thì nhận xét biến mất đúng như bài viết.
Judgment: Hai câu đúng trong trường hợp thường và sai trong trường hợp chạy song song.
Criterion: Soundness
Resolution: Chặn cả đường lưu cấu trúc; cho `set_cham` bỏ qua mục không còn ở trạng thái chờ hoặc đã đổi chữ từ lúc máy chấm đọc.
Status: resolved
Origin: revision_regression. First seen: bản 2. Applies to: current.

## 7. Minor And Presentation Concerns

### D003: Bài nói chưa có đánh giá trong khi đã có bản thử

Type: clarification
Severity: minor
Location: Tóm tắt; mục 5
Evidence: Bản mới nêu bản thử và phạm vi của nó.
Countercheck: not needed.
Judgment: Hết. Hai chi tiết còn thiếu chuyển sang [D012].
Criterion: Clarity
Resolution: Đã làm.
Status: resolved
Origin: inherited. First seen: bản cũ. Applies to: historical.

### D004: Không có hình giao diện

Type: clarification
Severity: minor
Location: Mục 3
Evidence: Bản mới có ba ảnh; agent xác nhận cả ba khớp trạng thái workspace.
Countercheck: not needed.
Judgment: Hết.
Criterion: Clarity
Resolution: Đã làm.
Status: resolved
Origin: inherited. First seen: bản cũ. Applies to: historical.

### D005: Chi tiết lệch và chỗ trống

Type: confirmed_flaw
Severity: minor
Location: Mục 3 bước 1; dòng đơn vị; tóm tắt
Evidence: "Hai tệp" đã sửa thành ba; đơn vị đã điền đủ. Repo vẫn chưa có LICENSE.
Countercheck: not needed.
Judgment: Còn LICENSE, gộp vào [D010].
Criterion: Clarity, Reproducibility
Resolution: Thêm LICENSE.
Status: partially_resolved
Origin: inherited. First seen: bản cũ. Applies to: both.

### D006: Câu "không dùng LLM thứ hai để chấm" được nêu như ưu điểm

Type: clarification
Severity: minor
Location: Tóm tắt; mục 2
Evidence: Bản mới viết "bảo đảm tất định về nguồn", giao phần ngữ nghĩa cho người và máy chấm.
Countercheck: not needed.
Judgment: Hết.
Criterion: Soundness
Resolution: Đã làm.
Status: resolved
Origin: inherited. First seen: bản cũ. Applies to: historical.

### D011: Phần giới hạn thiếu các giới hạn thật của ba bổ sung

Type: confirmed_flaw
Severity: minor
Location: Mục 5
Evidence: Agent đối chiếu tìm thấy trong mã, và bài không nêu: sau khi người duyệt sửa mục theo tài liệu kia, mục vẫn trích câu cũ làm nguồn; nhận xét máy chấm không được làm lại sau khi mục bị sửa (tái hiện được); một lô máy chấm trả JSON hỏng làm mất kết quả mọi lô trước; gỡ tài liệu không xoá bản ghim, đáng kể khi tải nhầm tệp có dữ liệu cá nhân; tải lại tài liệu giữa lúc đang đề xuất có thể cho mã băm chưa được ghim; mục ngoài 200 mục đầu không bao giờ được gắn cờ; mã băm không tới agent (YAML và MCP không mang nó).
Countercheck: Mục 5 có nêu giới hạn 120 ký tự và 200 mục, nhưng không nêu hệ quả.
Judgment: Bài mô tả ba cơ chế mới tốt hơn thực tế.
Criterion: Ethics / Limitations
Resolution: Thêm các giới hạn trên vào mục 5; sửa những cái sửa được trong mã.
Status: partially_resolved
Origin: revision_regression. First seen: bản mới. Applies to: current.

### D012: Các con số của bản thử nêu thiếu

Type: clarification
Severity: minor
Location: Mục 5 "Câu trích có thật..."; "Chưa có đánh giá..."
Evidence: `tn1_bang.json`: so khớp chuỗi loại nhầm 40/40 mục đúng có câu trích diễn đạt lại; bài không nêu. `tn3_bang_b_c.json`: MCP có 1 câu sai, RAG 0; bài chỉ viết "ngang". Bài viết "agent đọc ontology chưa duyệt qua MCP" mà không giải thích đó là một điều kiện thí nghiệm tự động đồng ý mọi mục; Gemini đọc thành mâu thuẫn với luật "chỉ bản đã duyệt".
Countercheck: "Tốn hơn gấp đôi" đúng (7,10 so với 3,06 USD).
Judgment: Nêu thiếu theo hướng có lợi cho bài.
Criterion: Evidence, Clarity
Resolution: Nêu kết quả lớp diễn đạt lại; nêu câu sai và rằng nó chính là lỗi mà cờ mâu thuẫn nhắm tới; giải thích điều kiện thí nghiệm.
Status: resolved
Origin: revision_regression. First seen: bản mới. Applies to: current.

### D013: Mô tả thiếu ở phần tìm kiếm, chia khối và Hình 1

Type: clarification
Severity: minor
Location: Mục 2 "Chốt và phục vụ agent", "Đề xuất"; Hình 1; mục 3 bước 2
Evidence: Bài không nói `tim` khớp thế nào (bài nghiên cứu có nói: bỏ dấu, không phân biệt hoa thường, khớp đầu từ). Bài nói khối 60.000 ký tự rồi báo 4 khối cho 9.000 ký tự mà không nói tệp cấu trúc chia mỗi khối 40 dòng. Hình 1 vẽ lỗ hổng quay về ô người duyệt, trong khi người duyệt không thêm được mục bằng tay, nên thực tế nó quay về ô tài liệu.
Countercheck: Số 4 khối đúng theo mã (1 + 2 khối cấu trúc + 1). Mục 5 có câu về tệp cấu trúc tách khối.
Judgment: Gemini đọc "4 khối" thành sai số học; đó là thiếu giải thích, không phải sai. Ba chỗ này có từ bản cũ.
Criterion: Clarity
Resolution: Thêm một câu về `tim`, một câu về 40 dòng mỗi khối cấu trúc; sửa mũi tên của Hình 1.
Status: resolved
Origin: previously_undetected. First seen: bản mới. Applies to: both.

### D014: Giới hạn chung chưa nêu

Type: clarification
Severity: minor
Location: Mục 5
Evidence: Gemini nêu: tài liệu được gửi tới nhà cung cấp model bên ngoài (bài blog có nói, demo paper không); văn bản trong tài liệu có thể chứa chỉ dẫn lừa model; chuẩn hoá Unicode tiếng Việt (NFC, NFD) không được xử lý trong phép so khớp; đầu ra là danh sách sáu loại mục và quan hệ, không có phân cấp lớp hay tiên đề, nên gọi là "ontology" ở hội nghị web ngữ nghĩa sẽ bị hỏi.
Countercheck: Tôi kiểm `sources._norm`: chỉ gộp khoảng trắng và đổi ngoặc, không chuẩn hoá Unicode. Mục 5 có nêu chưa xuất OWL.
Judgment: Có từ bản cũ; áp cho cả hai bản.
Criterion: Ethics / Limitations
Resolution: Thêm bốn ý vào mục 5; cân nhắc gọi là "ontology nhẹ" hoặc "mô hình tri thức nghiệp vụ".
Status: resolved
Origin: previously_undetected. First seen: bản mới. Applies to: both.

### D017: Chỗ bài còn lệch hoặc nêu thiếu ở bản 2

Type: clarification
Severity: minor
Location: Tiêu đề và tóm tắt; Hình 1; Bảng 1; mục 3 đoạn 2; mục 5
Evidence: (i) Tiêu đề và tóm tắt nói "duyệt từng mục" nhưng giao diện có nút "Duyệt tất cả" mà bài không nhắc. (ii) Hình 1 vẽ cờ đi thẳng từ ô đề xuất tới hàng chờ, bỏ qua ô so khớp, trái với mục 2. (iii) Bảng 1: dòng EvoOntology ghi "không rõ" ở ba cột mà phần đã đọc có nêu; AEVS và LMKG đọc toàn văn nhưng còn ô "không rõ"; ô "So khớp chuỗi là cổng duy nhất" bỏ qua các lý do loại khác mà mục 2 liệt kê. (iv) Bài viết lượt chạy "gọi qua API" nhưng bước 1 gọi thẳng hàm; "bước 7 và 8 không nằm trong lượt này" trong khi lượt chạy có chốt `v1`; tên đầy đủ của hai model không được ghi trong dữ liệu của lượt chạy. (v) Bản thử 32 câu: bài không nêu mỗi agent từ chối 2 câu. (vi) Đường mở bản tài liệu đã giữ dùng được với vai trò chỉ xem, kể cả cho tài liệu đã gỡ; mục 5 chưa nêu. (vii) Tóm tắt nguyên tắc của Bąba và Chudziak [21] bỏ tầng kiểm bằng bộ giải. (viii) Workspace để lại ở trạng thái cuối, không diễn lại được bước 3, 5, 9.
Countercheck: Mọi con số của lượt chạy khớp dữ liệu theo agent Claude; năm ảnh khớp chú thích.
Judgment: Không điểm nào làm sai kết luận, nhưng người chấm kỹ sẽ thấy.
Criterion: Clarity, Ethics / Limitations
Resolution: Sửa từng chỗ; lưu một bản workspace ngay sau bước 2.
Status: partially_resolved
Origin: previously_undetected (i), (vi); revision_regression cho phần còn lại. First seen: bản 2. Applies to: current.

## 8. Novelty And Positioning

Nguồn: hai lượt tìm ngày 2026-12-01 (`NOVELTY_REPORT.md`, có phần "Lượt 2"). Trạng thái `searched`.

| Work / source | What it already establishes | Overlap and remaining difference | Consequence / concern ID |
| --- | --- | --- | --- |
| Colrows (tài liệu sản phẩm, tám trang) | Đọc schema và tài liệu, đề xuất thuật ngữ cho người duyệt; phiên bản; MCP; "Definition conflict"; "Agent semantic gap"; kiểm câu trích nguyên văn bằng mã trong tính năng hỏi tài liệu | Gần nhất về tổng thể. Còn khác: mã đóng, không có paper; câu trích không được nêu là điều kiện nhận mục; không nêu bản chốt đánh số hay mã băm theo mục | [D007] |
| Plant Memory, arXiv 2610.19131 | Hàng chờ duyệt, giữ quyết định, MCP, câu hỏi lỗ hổng, LLM là bộ đọc thứ hai không ghi đè | Gần nhất trong các paper. Còn khác: không kiểm câu trích, chưa có phiên bản, phục vụ cả fact chưa duyệt | Không |
| Knowledge Pull Requests, arXiv 2609.26634; SAGE, arXiv 2609.17775; MNEME (FlowX.AI) | Phát hiện mâu thuẫn với nội dung đã có và chuyển cho người thay vì tự xử lý | Trùng ý của cờ mâu thuẫn. Còn khác: cờ gắn vào mục đã duyệt, câu trích của cờ qua cùng cổng tất định, bắt buộc ghi căn cứ. Bài chưa trích ba nguồn này | [D008] |
| Bąba & Chudziak, arXiv 2610.27361 | Tầng kiểm: tất định, rồi LLM, rồi người; LLM phản đối nhầm 11/112 đồ thị đúng | Trùng nguyên tắc của máy chấm. Còn khác: ở đây LLM chỉ gắn nhãn. Bài chưa trích | Không |
| Warranted Extraction, TDCommons 11564; "Every Edge Needs a Quote" [18] | Span nguyên văn gắn với bản nguồn ghim bằng mã băm; bản lưu bất biến của trang | Trùng phần ghim. Còn khác: kiểm lại câu trích với bản hiện tại và báo ba tình trạng. Bài chưa trích nguồn đầu | Không |

**Đánh giá (bản 2).** Gemini chấm lại tính mới 5/10, PROCEED WITH CAUTION, và ghi rõ chỉ đủ cho demo hoặc system track.
Hai điều Gemini nêu làm phần khác biệt còn mỏng: điểm khác chính so với Colrows và Plant Memory là cổng câu trích, mà
cổng này chưa chặn mục nào trong 796 đề xuất; và phần trình diễn cờ đang nhờ vào việc tệp `.sql` tình cờ tách hai tài
liệu ra hai khối. Ba điểm khác Gemini cho là đáng nêu cùng nhau: mã nguồn mở tự chạy được; tài liệu và schema đi chung một
cổng, có cờ nối hai loại nguồn (bước 4 của kịch bản); kiểm lại câu trích khi tài liệu đổi. Bảng 1 còn vài ô chưa đúng
[D017].

## 9. Soundness And Claim Support

| Claim / location | Inspected support | Judgment | Consequence / concern ID |
| --- | --- | --- | --- |
| Các con số và hành vi chính của mục 2 | Agent đối chiếu mã; 441 test qua | Được hỗ trợ | Không |
| "Mục chỉ được duyệt khi người duyệt ghi căn cứ" (tóm tắt) | Thử mọi chuỗi thao tác; lượt chạy trả mã 400 | Đúng khi cờ có trước; sai khi cờ tới lúc mục đang bị bỏ | [D008], [D015] |
| "Chạy lại không thêm cờ trùng tệp và dòng" (mục 2) | Khoá (mục, tệp, dòng); tái hiện | Đúng theo chữ; khoá theo dòng sai hai hướng | [D015] |
| Số của kịch bản (mục 3) | `tn6_buoc2.json`, `tn6_con_lai.json` | Khớp hết; bước 1, một phần bước 7 và bước 8 chưa chạy | [D009] |
| Mô tả Colrows (mục 4) | Tám trang tài liệu Colrows | Đã đúng; Gemini xác nhận "very fair overall" | [D007] |
| "Chưa nơi nào nối đủ các bước" (tóm tắt) | Hai lượt tìm | Còn đúng với paper; với Colrows chỉ còn khác ở vài chặng | [D007] |
| Kết quả bản thử (mục 5) | `tn1_bang.json`, `tn3_bang_b_c.json` | Đúng và đủ, trừ 2 câu từ chối | [D012], [D017] |
| "Máy chủ từ chối tải lên và gỡ tài liệu"; "nhận xét bị xoá khi sửa mục" (mục 2) | Tái hiện bằng script | Sai khi chạy song song | [D016] |

## 10. Evaluation And Reproducibility

Demo paper không cần thí nghiệm định lượng; chứng cứ cần có là hệ thống chạy được và kịch bản làm được. Hệ thống chạy
được và có test. Kịch bản làm được phần lớn; ba chỗ chưa chạy đúng như mô tả [D009]. Mã của ba bổ sung chưa công khai
[D010]. Kết quả thô và script của lượt chạy có trong `experiments/`; chi phí và thời gian của bước 2 có trong
`tn5_demo.json` (2,30 USD; khoảng 5 phút đề xuất và 1,5 phút máy chấm) nhưng bài chưa nêu.

## 11. Reviewer Perspectives And Synthesis

Hai lượt gọi riêng cho bản 2, không bên nào thấy kết quả của bên kia.

- **Agent Claude (đọc mã, chạy test, tự viết script thử).** Xác nhận mọi con số và phần lớn hành vi; [D007], [D012],
  [D013], [D014] hết; tìm ra [D015], [D016], [D017]. Chấm: đúng đắn 3, chứng cứ 4, rõ ràng 4, chạy lại được 3, giới hạn 4.
- **Gemini (chỉ đọc bản thảo).** Điểm chung 5/10, tin cậy 4/5. Chấm: tính mới 3, đúng đắn 3, chứng cứ 2, ý nghĩa 3, rõ
  ràng 4, chạy lại được 3, giới hạn 4. Nặng nhất: luật số 1 chưa bao giờ chặn mục nào; mã chưa công khai và bước 7, 8
  chưa có dữ liệu; phần trình diễn cờ phụ thuộc thứ tự tên tệp.
- **Chỗ hai bên khác nhau.** Chứng cứ: 4 so với 2. Agent Claude thấy được mã chạy và dữ liệu khớp; Gemini chấm theo điều
  người dự buổi trình diễn sẽ thấy. Tôi lấy 3: hệ thống chạy thật và số khớp, nhưng nửa sau của vòng chưa có dữ liệu.
- **Tổng hợp.** Hai bên trùng nhau ở bốn chiều còn lại và ở kết luận: bài viết đã trung thực và rõ; điểm bị giữ lại bởi
  những việc nằm ngoài bài viết.

## 12. Critical Reviewer Ratings

### Relative Progress / 相对进步

| Dimension | Historical | Current | Delta | Weight | Issue IDs |
|:---|:---:|:---:|:---:|:---:|:---|
| Novelty / 新颖性 | 3 | 3 | 0 | 1/7 | [D002], [D007] hết; phần khác biệt còn lại hẹp |
| Soundness / 正确性 | 4 | 3 | -1 | 1/7 | [D006] hết; [D015], [D016] do hai lần sửa đưa vào |
| Evidence / 证据 | 3 | 3 | 0 | 1/7 | [D001], [D012] hết; [D009] còn một phần |
| Significance / 意义 | 3 | 3 | 0 | 1/7 | Không đổi |
| Clarity / 清晰度 | 4 | 4 | 0 | 1/7 | [D003], [D004], [D013] hết; [D017] |
| Reproducibility / 可复核性 | 4 | 3 | -1 | 1/7 | [D010]: đã commit và có LICENSE, chưa đẩy lên |
| Ethics / Limitations / 伦理与局限 | 5 | 4 | -1 | 1/7 | [D011], [D014] phần lớn hết; [D015], [D017] chưa nêu trong mục 5 |

Cột Historical là bản gốc, cột Current là bản 2. Tổng delta có trọng số: -3/7, khoảng -0,43; phân loại theo hợp đồng:
**regressed**. Bản 1 có đúng bộ điểm này, nên từ bản 1 sang bản 2 delta là 0 (**unchanged**).

Cách đọc hai con số này: bản gốc được chấm khi chưa ai đối chiếu mã và khi bài chưa mô tả ba cơ chế mới, nên nó ít chỗ
để sai hơn; mọi điểm giảm đều gắn với vấn đề do các lần sửa đưa vào ([D010], [D015], [D016]). Từ bản 1 sang bản 2, năm
vấn đề được đóng và ba vấn đề mới được tìm ra bởi một lượt thử sâu hơn; số điểm nguyên không đổi.

### Absolute Readiness / 绝对成熟度

**Scorecard**

| Dimension | Score (1-5) | Confidence (1-5) | Evidence basis | Deduction / score-change condition |
|:---|:---:|:---:|:---|:---|
| Novelty / 新颖性 | 3 | 4 | Mục 4; mục 8 báo cáo này | Từng phần đã có, Colrows làm phần lớn vòng. Lên 4 khi cổng câu trích được thấy chặn mục thật và Bảng 1 sửa xong [D009, D017] |
| Soundness / 正确性 | 3 | 4 | Mục 2; các phép thử của agent Claude | Lên 4 khi vá bốn lỗ hở của cờ và hai trường hợp chạy song song [D015, D016] |
| Evidence / 证据 | 3 | 3 | Mục 3; `tn6_*.json` | Lên 4 khi có một lượt cho thấy mục bị loại và dữ liệu của bước agent, lỗ hổng [D009] |
| Significance / 意义 | 3 | 3 | Mục 1 | Lên 4 khi có một lần dùng thật của người nghiệp vụ |
| Clarity / 清晰度 | 4 | 4 | Toàn bài | Trừ điểm vì các chỗ lệch ở [D017]; bài còn bằng tiếng Việt |
| Reproducibility / 可复核性 | 3 | 4 | Dòng đầu bài; `git branch -a --contains HEAD` | Lên 4 khi commit được đẩy lên và gộp; có workspace sau bước 2 [D010, D017] |
| Ethics / Limitations / 伦理与局限 | 4 | 4 | Mục 5 | Lên 5 khi mục 5 nêu các lỗ hở ở [D015] và quyền xem bản đã giữ [D017] |

**Overall:** 5  | **Scholarly Confidence:** 4

**Recommendation:** borderline
**Verdict:** Giữa 5 và 6, điều quyết định là mã chưa công khai và luật số 1 chưa được thấy hoạt động: một demo paper mà người chấm không tải được mã và không thấy cơ chế chính chặn một mục thì chưa qua ngưỡng. Hai việc này làm xong thì bài ở mức 6; vá [D015], [D016] và có dữ liệu bước agent thì có đường lên 7.

**Score-Change Conditions**

| Change | Condition | Likely affected dimensions | Expected movement |
| --- | --- | --- | --- |
| Raise score | Đẩy commit lên GitHub và gộp vào `main` | Reproducibility | Có thể lên 4; overall có thể lên 6 |
| Raise score | Một lượt chạy trên tài liệu chuyển từ PDF hoặc model yếu hơn cho thấy mục bị loại; ghi lại bước agent và lỗ hổng | Evidence, Novelty | Evidence có thể lên 4; không bảo đảm |
| Raise score | Vá [D015], [D016]; sửa các chỗ ở [D017] | Soundness, Clarity, Ethics / Limitations | Soundness có thể lên 4; overall có thể lên 7 |
| Lower score | Lượt chạy trên PDF cho thấy cổng câu trích loại nhầm nhiều mục đúng | Soundness, Significance | Có thể xuống 4 |
| No quick change | Người dùng thật ngoài nhóm tác giả; bản tiếng Anh | Significance, Clarity | Cần trước khi nộp hội nghị quốc tế |

### Confidence And Comparability / 置信度与可比性

- **So sánh được tới đâu.** Cùng thang, cùng trọng số. Điểm bản cũ do tôi chấm một mình; điểm bản mới do tôi tổng hợp từ
  hai người chấm độc lập kỹ hơn nhiều (một bên đọc mã). Bản cũ không được đối chiếu mã kỹ như vậy, nên có thể điểm bản cũ
  đã hơi cao; các vấn đề thấy muộn mà có từ bản cũ đã được tách ra ([D013], [D014]) để không phạt riêng bản mới.
- **Không so mù.** Tôi biết cả hai bản và là người sửa.
- **Thiếu.** Bản cũ không còn trên đĩa. Gemini không xem được ảnh và mã. Chưa có người chấm là người.
- **Tin cậy:** 4/5 cho các phát hiện có tái hiện ([D007], [D008]); 3/5 cho điểm số.

## 13. Questions And Decision Conditions

1. **(Thay đổi mã, [D008])** Khi người duyệt bấm Bỏ trên mục có cờ, cờ nên đóng hay giữ mở? Câu trả lời quyết định cách
   vá.
2. **(Làm rõ, [D007])** So với Colrows, bài muốn đứng ở điểm nào: mã nguồn mở và nhẹ, hay câu trích là điều kiện nhận
   mục? Cả hai đứng được; "đọc tài liệu" thì không.
3. **(Bổ sung chứng cứ, [D009])** Chạy đề xuất lần hai bằng model thật có sinh cờ mới theo chiều ngược lại không?
4. **(Làm rõ, [D014])** Bài nhắm hội nghị web ngữ nghĩa hay NLP ứng dụng? Ở nơi đầu, cách gọi "ontology" và việc thiếu
   OWL sẽ bị hỏi.

## 14. Action Priorities And Re-Review

| ID | Priority / severity | Required change | Why it matters | Status / version |
| --- | --- | --- | --- | --- |
| D007 | 1 / major | Sửa dòng và ba câu về Colrows; viết lại điểm khác biệt | Lỗi sự kiện kiểm được trong một phút | resolved / bản 2; bản mới (revision_regression) |
| D008 | 2 / major | Vá đường vòng Bỏ rồi Mở lại; khoá cờ; sửa "lượt đọc thứ hai" và "không mở lại"; hiện số cờ mở khi chốt | Tóm tắt hứa điều mã chưa giữ | partially_resolved / bản 2; bản mới (revision_regression) |
| D010 | 3 / major | Commit, gộp nhánh, điền mã commit, thêm LICENSE | Mã của ba cơ chế chưa công khai | partially_resolved / bản 2; bản mới (revision_regression) |
| D009 | 4 / major | Chạy lại kịch bản qua giao diện; thêm mục từ `.sql`; ghi model thật của máy chấm | Kịch bản phải là việc đã làm | partially_resolved / bản 2; bản mới (revision_regression) |
| D011 | 5 / minor | Thêm bảy giới hạn của ba bổ sung | Bài đang mô tả tốt hơn thực tế | partially_resolved / bản 2; bản mới (revision_regression) |
| D012 | 6 / minor | Nêu đủ số của bản thử; giải thích điều kiện "chưa duyệt" | Tránh bị đọc thành mâu thuẫn | resolved / bản 2; bản mới (revision_regression) |
| D013 | 7 / minor | Mô tả `tim`, khối cấu trúc 40 dòng; sửa Hình 1 | Gemini đã đọc nhầm vì thiếu | resolved / bản 2; cả hai bản (previously_undetected) |
| D014 | 8 / minor | Thêm bốn giới hạn chung | Kỳ vọng của hội nghị | resolved / bản 2; cả hai bản (previously_undetected) |
| D002 | 9 / major | Phần còn lại nằm ở D007 | | partially_resolved / bản mới |
| D005 | 10 / minor | LICENSE, nằm ở D010 | | partially_resolved / bản mới |
| D001 | - / major | Đã làm | | resolved / bản mới |
| D003 | - / minor | Đã làm | | resolved / bản mới |
| D004 | - / minor | Đã làm | | resolved / bản mới |
| D006 | - / minor | Đã làm | | resolved / bản mới |

Việc quyết định: D007, D008, D010. Ba việc này không cần thí nghiệm mới.

**Ghi nhận sau lượt sửa thứ hai (2026-12-01).** Người sửa báo đã xử lý, chưa có người chấm độc lập đọc lại nên trạng thái
và điểm ở trên giữ nguyên:

- [D007] Dòng Colrows và phần so sánh đã viết lại theo tám trang tài liệu; điểm khác biệt "đọc tài liệu" đã bỏ.
- [D008] Mã: Bỏ không còn đóng cờ; cờ chống trùng theo tệp và dòng; cờ trùng chính câu trích của mục bị loại; màn hình
  chốt báo số mục có cờ mở; bản chốt mang chỗ nói khác và `xem_muc` trả cảnh báo cho agent. Bài: đã sửa ba câu nói quá.
  Lượt chạy qua ứng dụng xác nhận Bỏ rồi Mở lại rồi Đồng ý không căn cứ bị từ chối (mã 400).
- [D009] Kịch bản chạy lại qua API của ứng dụng đang chạy, gồm lần đề xuất thứ hai và một mục lấy từ `.sql`
  (`experiments/ket-qua/tn6_*.json`). Còn lại: bước agent và lỗ hổng không nằm trong lượt này; chưa có lúc nào cổng câu
  trích loại một mục.
- [D010] Chưa xử lý: nhánh chưa commit, repo chưa có LICENSE. Cần quyết định của tác giả.
- [D011], [D012], [D013], [D014] Mục 5 viết lại, nêu các giới hạn còn thiếu và đủ số của bản thử; thêm mô tả `tim`, khối
  cấu trúc 40 dòng, chuẩn hoá NFC (đã thêm vào mã); Hình 1 sửa mũi tên. Một số giới hạn đã được sửa trong mã thay vì chỉ
  nêu: nhận xét máy chấm bị xoá khi sửa mục; máy chấm ghi kết quả theo từng lô; máy chủ chặn đổi tài liệu khi đang đề
  xuất; thẻ có đường mở bản tài liệu đã giữ.
- Bộ test: 450, qua cả 450.

**Lượt chấm bản 2 (2026-12-01).** Trạng thái trong bảng trên đã cập nhật theo hai người chấm độc lập. Việc mới:

| ID | Priority / severity | Required change | Why it matters | Status / version |
| --- | --- | --- | --- | --- |
| D010 | 1 / major | Đẩy `9c2ef45` lên GitHub, gộp vào `main` | Bài nói mã công khai | partially_resolved / bản 2 |
| D009 | 2 / major | Lượt chạy có mục bị loại; dữ liệu bước agent và lỗ hổng | Luật số 1 và nửa sau của vòng chưa ai thấy | partially_resolved / bản 2 |
| D015 | 3 / major | Vá bốn lỗ hở của cờ | Cơ chế yếu hơn mô tả ở trường hợp cạnh | unresolved / bản 2 |
| D016 | 4 / major | Chặn lưu cấu trúc khi đang đề xuất; không ghi nhận xét cho mục đã sửa | Hai câu của bài sai khi chạy song song | unresolved / bản 2 |
| D017 | 5 / minor | Tám chỗ lệch hoặc thiếu trong bài | Người chấm kỹ sẽ thấy | unresolved / bản 2 |

**Lượt chấm bản 3 (2026-12-01).** Bản 3 mô tả commit `542d96b`, đã đẩy lên GitHub; repo đang để riêng tư. Hai người chấm
độc lập như các lượt trước (nguyên văn của Gemini ở `.aris/traces/novelty-check/2026-12-01_run04/reviewer_response.md`).
Trạng thái ở mục 6 và 7 đã cập nhật: [D009], [D016] hết; [D015], [D017] còn một phần; [D010] còn một phần vì repo riêng tư.

| Chiều | Agent Claude (đọc mã, chạy 454 test, thử 3.888 chuỗi thao tác) | Gemini (chỉ đọc bản thảo) | Tổng hợp |
|---|---|---|---|
| Tính mới | không chấm | 3 | 3 |
| Tính đúng đắn | 4 | 3 | 4 |
| Chứng cứ | 4 | 3 | 4 |
| Ý nghĩa | không chấm | 3 | 3 |
| Rõ ràng | 4 | 4 | 4 |
| Chạy lại được | 3 | 2 | 3 |
| Giới hạn | 4 | 4 | 4 |
| Điểm chung (thang 10) | không chấm | 5, ghi "sát mức 6" | 5, lên 6 khi repo công khai |

Lý do lấy 4 cho tính đúng đắn và chứng cứ: người chấm đọc được mã xác nhận quy tắc căn cứ đứng vững qua mọi chuỗi thao tác
đã thử, hai trường hợp chạy song song đã hết, cả chín bước của kịch bản có dữ liệu, và cổng câu trích đã được thấy loại
mục; các điểm Gemini trừ ở hai chiều này là giới hạn thiết kế mà mục 5 của bài đã nêu. Tính mới: Gemini giữ 5/10, PROCEED
WITH CAUTION, chỉ đủ cho demo hoặc system track.

Việc còn lại sau lượt này:

| ID | Priority / severity | Required change | Why it matters | Status / version |
| --- | --- | --- | --- | --- |
| D010 | 1 / critical với demo track | Chuyển repo sang công khai | Bài nói mã công khai; cả hai người chấm trừ điểm vì chưa xem được | partially_resolved / bản 3 |
| D015 | 2 / major | Phần còn lại của cờ: so trùng theo câu trích chứa nhau còn bỏ sót và mở nhầm trong vài trường hợp | Đã nêu trong mục 5; chiều ngược của cờ kế thừa và lỗi kéo cờ đã vá ở commit `65def14` sau lượt chấm, chưa được chấm lại | partially_resolved / bản 3 |
| D017 | 3 / minor | Các câu lệch hai người chấm nêu ở bản 3 | Đã sửa trong bài sau lượt chấm (kết luận về model nhỏ, "người xem mọi mục", câu về dòng, thứ tự hình), chưa được chấm lại | partially_resolved / bản 3 |

Ngoài phạm vi sửa nhanh, Gemini nêu cho demo track: cần video trình diễn, bản tiếng Anh, và một ví dụ YAML cùng một câu
trả lời của `xem_muc` trong bài.
