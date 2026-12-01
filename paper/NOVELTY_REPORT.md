# Novelty Check Report: Ontology Studio

Ngày 2026-12-01. Bài được kiểm: `2-paper-nghien-cuu.md` (và `1-demo-paper.md`, cùng hệ thống).

**Cách chạy.** Theo skill `novelty-check`. Pha B (tìm tài liệu) do một agent Claude chạy: 29 truy vấn, khoảng 45
trang được mở, phần lớn đọc ở mức tóm tắt. Pha C (kiểm chéo bằng model khác họ): skill mặc định dùng Codex; máy
không có `codex` nên dùng `gemini-4-neon-xhigh` qua Antigravity CLI (`agy -p`), ngữ cảnh mới, không được xem điểm
hay kết luận của pha B. Hồ sơ gửi đi là `NOVELTY_DOSSIER.md`; câu trả lời nguyên văn và thông tin lượt chạy nằm ở
`.aris/traces/novelty-check/2026-12-01_run01/`. Skill yêu cầu kiểm từng bài bằng `verify_papers.py`; bản skill cài
trên máy không có tệp đó, nên mỗi dòng dưới đây ghi rõ ai đã mở trang nào, và bài chưa ai mở mang nhãn
`[UNVERIFIED]`.

## Proposed Method

LLM đề xuất mục ontology từ tài liệu nghiệp vụ và metadata của schema database, mỗi mục kèm câu trích nguyên văn;
mã loại mục có câu trích không tìm thấy bằng so khớp chuỗi; người duyệt từng mục và quyết định không bị ghi đè;
agent chỉ đọc bản đã chốt qua MCP, nhận "chưa có" khi trượt, và từ khoá trượt quay về người duyệt.

## Core Claims

| # | Luận điểm | Gần nhất | Còn khác ở đâu | Claude | Gemini |
|---|---|---|---|---|---|
| C1 | Kiểm câu trích bằng so khớp chuỗi làm cổng nhận mục | LMKG; "Every Edge Needs a Quote"; ClimateKG; AEVS | Không khớp thì loại và báo người, không có LLM xét lại; áp cho mục ontology thay vì bộ ba | LOW | LOW |
| C2 | Quyết định của người giữ qua các lần chạy lại, có bản chốt bất biến | Plant Memory | Plant Memory giữ quyết định theo giá trị và chưa có phiên bản; ở đây giữ theo mã và có bản chốt | MEDIUM | LOW |
| C3 | MCP chỉ đọc bản chốt, trả "chưa có" khi trượt | NVIDIA Auto Ontology; ContextNest; Plant Memory | Hai nửa đã có riêng lẻ; chưa thấy nơi nào ghép "chỉ bản chốt bất biến" với "trượt thì báo số phiên bản" | MEDIUM | LOW |
| C4 | Câu agent tìm trượt thành danh sách lỗ hổng cho người duyệt | Colrows; CogMG; Demand-Driven Context | Cơ chế đã có; chưa ai đo tỉ lệ lỗ hổng được lấp | LOW tới MEDIUM | LOW |
| C5 | Ontology từ metadata schema, đi qua cùng phép kiểm câu trích | RIGOR | Coi một dòng schema là "tài liệu" để dùng chung phép kiểm là cách gộp gọn, không phải kỹ thuật mới | LOW tới MEDIUM | LOW |
| C6 | Trọn vòng trong một hệ thống | Plant Memory | Không bài nào làm đủ sáu chặng | MEDIUM | MEDIUM |
| C7 | Câu hỏi thực nghiệm | Wesslund et al.; "Verifiable by Construction"; UniDataAgent; KDAF | (a) so khớp chuỗi so với LLM chấm: kết quả đoán trước được. (b) người duyệt thêm được gì so với ontology không duyệt và RAG: chưa ai đo | (a) LOW, (b) MEDIUM | MEDIUM |

## Closest Prior Work

Cột "Đã mở" ghi ai đã mở trang nguồn trong lượt này: S = agent tìm kiếm Claude, G = Gemini. Tôi (người tổng hợp)
chưa mở lại trang nào.

| Paper | Year | Venue | Đã mở | Overlap | Key Difference | Trong bài? |
|-------|------|-------|-------|---------|----------------|-----------|
| Plant Memory (Raj) | 2026 | arXiv 2610.19131 | S (toàn văn), G | Chứng cứ theo fact, hàng chờ duyệt, giữ quyết định qua các lần dựng lại, MCP, câu hỏi lỗ hổng | Rule-first trên phiếu SAP; không kiểm câu trích; chưa có phiên bản; lỗ hổng không lấy từ câu agent trượt | Chưa |
| LMKG (Pappacoda, Torroni) | 2026 | AKBC 2026 | S | Câu trích do LLM đưa, mã tìm bằng so khớp tất định | Không khớp thì để trống chứ không loại; không có người | Chưa |
| Every Edge Needs a Quote (Duran et al.) | 2026 | arXiv 2610.32781 | S | Mỗi cạnh phải có câu trích nguyên văn, kiểm bằng mã | Thêm nhóm LLM bỏ phiếu; không có cổng người duyệt | Chưa |
| ClimateKG (Acharya et al.) | 2026 | arXiv 2610.32725 | S, G | Loại bộ ba khi span không có trong tài liệu | Sau đó LLM kiểm; bộ ba | Chưa |
| Wesslund et al. | 2026 | arXiv 2602.11886 | S | So regex với regex cộng LLM chấm: 65,2% so với 1,6% | Chuỗi thực thể, dùng làm thước đo | Chưa |
| Verifiable by Construction (Zhang et al.) | 2026 | ML4H 2026, arXiv 2609.15964 | S | Có câu trích không có nghĩa là được hỗ trợ: 98,0% so với 37,1% | QA lâm sàng | Chưa |
| Bąba & Chudziak, On the LLM Verification for Argument Graph Generation | 2026 | arXiv 2610.27361 | G | Cài lỗi để so kiểm tất định với LLM chấm; đề xuất tầng: tất định, rồi LLM, rồi người | Đồ thị lập luận, không phải ontology | Chưa; pha B bỏ sót |
| Colrows (tài liệu sản phẩm) | 2026 | Vendor docs | S | Hàng "Agent semantic gap" mở khi agent tìm trượt | Sản phẩm thương mại, không có paper | Chưa |
| CogMG (Zhou et al.) | 2024 | arXiv 2406.17231 | S | KG không trả lời được thì ghi lại, đưa quản trị viên | LLM tự lấp lỗ hổng trước | Chưa |
| Demand-Driven Context (Navakoti, Navakoti) | 2026 | arXiv 2603.14057 | S (toàn văn) | Agent thất bại là tín hiệu để người bổ sung | Không rút từ tài liệu, không MCP | Chưa |
| NVIDIA Auto Ontology | 2026 | GitHub README | S, G | Semantic layer từ metadata, chuyên gia chứng nhận, MCP có `check_answerable` | Không có cổng câu trích; không mô tả phiên bản | Chưa |
| ContextNest (Sulpovar et al.) | 2026 | arXiv 2607.02116 | S | Ngữ cảnh đã duyệt, có phiên bản, phục vụ qua MCP | Tài liệu, không phải mục ontology | Chưa |
| MOOSEDev (Adam) | 2026 | NeSy 2026 Industry, arXiv 2608.13662 | S | Ontology qua MCP so với vector | Bộ nhớ cho coding agent | Chưa |
| KDAF (Lunyakin) | 2026 | arXiv 2608.20661 | S | Ontology ngang BM25 về độ đúng, hơn về truy nguồn | Tài chính | Chưa |
| AgentOnto (Pan et al.) | 2026 | arXiv 2610.23317 | S | Ontology từ database và tài liệu | Tóm tắt không nêu duyệt hay MCP | Chưa |
| Warranted Extraction (Rosing) | 2026 | TDCommons 11564 | S, G | LLM là bên đề xuất không tin được, mã kiểm span nguyên văn | Bản công bố phòng vệ, không bình duyệt | Chưa |
| LangExtract (Google) | 2025 | GitHub | G | Trích có vị trí ký tự nguyên văn | Thư viện, không có vòng duyệt | Chưa |
| RIGOR | 2026 | ISWC 2026, arXiv 2506.01232 | S, G | Schema sang ontology, có nguồn, Judge-LLM | Không có cổng người | Có [1] |
| AEVS | 2026 | Computers 15(3):178 | S (một phần) | So khớp tất định | Có LLM xét lại; không có người | Có [3] |
| EvoOntology | 2026 | arXiv 2609.15779 | S, G | Ontology có phiên bản phục vụ agent qua MCP | Sửa được nhận qua kiểm tự động, không qua người | Có [5] |
| UniDataAgent | 2026 | arXiv 2609.27257 | S | Ontology có phiên bản, chuyên gia duyệt chọn lọc; 95,0% so với 72,5% của RAG | Không mô tả nguồn theo từng mục | Có [6] |
| Echo-LLM (Dalal, McGinty) | 2025 | Open Conference Proceedings | G; S `[UNVERIFIED]` | Kiểm chứng cứ cộng NLI | Chưa đọc đủ để nêu | Chưa |

Gemini còn nêu các bài sau mà pha B không có; chỉ Gemini mở, chưa ai kiểm lại: Grama, arXiv 2605.11234; Zhou et
al., arXiv 2602.03439; OaK, arXiv 2608.22974; arXiv 2511.05991. Các bài nền Gemini nhắc mà không kiểm được:
`[UNVERIFIED]` W3C Direct Mapping, BootOX, R2RML, ALCE, FActScore, WebProtégé, VocBench.

## Overall Novelty Assessment

| | Claude (agent tìm kiếm) | Gemini (qua Antigravity) |
|---|---|---|
| Score | 5/10 | 5/10 |
| Recommendation | PROCEED | PROCEED WITH CAUTION |
| Bài gần nhất | Plant Memory | Plant Memory |

- **Kết luận chung: không có bài nào để ABANDON.** Cả hai model độc lập chấm 5/10 và cùng chỉ Plant Memory là bài
  gần nhất. Theo luật của skill, khi phân vân giữa hai mức thì chọn mức rộng hơn nếu không nêu được điều cụ thể làm
  điểm khác mỏng. Gemini nêu được ba điều cụ thể (dưới đây), nên mức hợp lý là **PROCEED WITH CAUTION cho main
  research track, PROCEED cho demo hoặc system track**.
- **Key differentiator.** Hệ thống duy nhất tìm được mà không mục nào tới agent nếu chưa qua cả kiểm câu trích tất
  định lẫn quyết định có ghi lại của người, với quyết định và bản chốt bất biến được phát biểu thành bất biến có
  test, và MCP chỉ đọc bản chốt.
- **Điều làm điểm khác mỏng (Gemini):**
  1. Luận điểm "so khớp chuỗi thay LLM chấm" đã bị các bài khác và bản thử của chính bài bác.
  2. Vòng có lỗ hở: không ghim hash tài liệu nên B1 không còn đúng khi tài liệu đổi; trùng mã thì bỏ qua làm mất
     mâu thuẫn giữa hai tài liệu.
  3. Phép đo quyết định (ontology đã có người duyệt so với không duyệt và RAG) chưa chạy.
- **Risk.** Người chấm nhiều khả năng trích: Plant Memory, EvoOntology, ContextNest (về vòng có MCP); LMKG, "Every
  Edge Needs a Quote", ClimateKG, Wesslund, "Verifiable by Construction", Bąba & Chudziak (về kiểm câu trích);
  RIGOR và W3C Direct Mapping (về schema); LMKG, KDAF (về ontology so với RAG); Colrows, CogMG (về lỗ hổng).
- **Phát hiện có thể mới.** Hai model cùng chỉ một điểm: lỗi mất mâu thuẫn "ngày 5 và ngày 10" và câu hỏi "người
  duyệt từng mục thêm được gì" là hai chỗ chưa ai công bố. Điểm mới của bài có khả năng nằm ở phát hiện, không ở
  phương pháp.

## Suggested Positioning

Ontology Studio là một quy trình dựng và phục vụ ontology do người kiểm soát, ghép nguồn kiểm được bằng mã, duyệt
từng mục có lưu quyết định, bản chốt bất biến và phản hồi từ câu agent tìm trượt; bài dùng nó để đo xem duyệt từng
mục có hơn RAG và ontology không duyệt đủ để bù công người và chi phí chạy hay không.

## Điều cần sửa trong bài sau lượt kiểm này

1. Thêm vào mục công trình liên quan: Plant Memory, LMKG, "Every Edge Needs a Quote", ClimateKG, Wesslund et al.,
   "Verifiable by Construction", Bąba & Chudziak, Colrows, CogMG, NVIDIA Auto Ontology, ContextNest. Đọc toàn văn
   ít nhất Plant Memory trước khi viết câu so sánh.
2. Sửa mô tả EvoOntology: bài đó có trạng thái ontology theo phiên bản và nút chứng cứ; khác biệt thật là sửa được
   nhận bằng kiểm tự động chứ không bằng người. Cả hai model nêu điểm này.
3. Sửa mô tả RIGOR: tóm tắt viết "minimal human intervention"; hệ thống bắt đầu bằng Direct Mapping tất định rồi
   mới dùng LLM và tài liệu đi kèm (ý sau chỉ Gemini nêu).
4. Bỏ hoặc làm mềm câu về OntoKGen "ở mức cả ontology chứ không theo từng mục": tóm tắt không nói vậy.
5. Dùng thêm số của poster [4] (10,1% sửa, 31,9% bỏ) và của UniDataAgent (95,0% so với 72,5%) làm mốc cho RQ2 và
   RQ3.
6. Hai điều trong hồ sơ mà Gemini không xác nhận được qua tìm kiếm, cần đọc PDF trước khi dùng: Plant Memory phục
   vụ cả fact chưa duyệt kèm nhãn; Orzechowski et al. "gần như không hơn gắn cờ ngẫu nhiên".
7. Gemini cho rằng `auto-ontology-mcp` là gói MCP chính thức nằm trong repo NVIDIA và bản của `gogoymh` là bản phái
   sinh; agent tìm kiếm ghi ngược lại. Chưa phân xử; đừng trích bản phái sinh cho tới khi kiểm.

## Giới hạn của lượt kiểm

- Phần lớn bài chỉ được đọc tóm tắt. Không quét arXiv theo ngày cho tháng 6 tới tháng 11 năm 2026.
- Exa hết hạn mức sau loạt đầu; Semantic Scholar và Google Scholar không được truy vấn trực tiếp.
- Gemini nhận hồ sơ và bản thảo dán thẳng vào prompt (lượt đầu ở chế độ `plan` bị chặn đọc tệp). Gemini nói đã
  kiểm bằng tìm kiếm web và không tải PDF; tôi không xác minh được các lượt tìm kiếm đó.
- Bài gửi tới Antigravity là bản thảo chưa công bố; việc gửi theo yêu cầu của tác giả.

---

## Lượt 2 (2026-12-01): sau khi thêm ba cơ chế và sửa demo paper

**Cách chạy.** Một agent Claude mới tìm công trình đã có cho ba cơ chế; `gemini-4-neon-xhigh` qua Antigravity đánh giá lại
cả hệ thống, không xem điểm lượt 1 (nguyên văn ở `.aris/traces/novelty-check/2026-12-01_run02/reviewer_response.md`); một
lượt đọc tám trang tài liệu Colrows để phân xử một điểm Gemini nêu.

### Ba cơ chế mới

| Cơ chế | Gần nhất | Còn khác ở đâu | Claude | Gemini |
|---|---|---|---|---|
| N1. Cờ mâu thuẫn có câu trích riêng, không đổi mục, buộc ghi căn cứ | Knowledge Pull Requests (arXiv 2609.26634); SAGE (arXiv 2609.17775); MNEME (FlowX.AI); "Definition conflict" của Colrows | Cờ gắn vào mục đã duyệt; câu trích của cờ qua cùng cổng so khớp; phải ghi căn cứ mới đi tiếp | MEDIUM | MEDIUM |
| N2. Máy chấm LLM chỉ gắn nhãn, so khớp chuỗi là cổng duy nhất | Bąba & Chudziak (arXiv 2610.27361); bộ đọc thứ hai của Plant Memory | Nguyên tắc xếp tầng đã được công bố; ở đây LLM hoàn toàn không quyết định | LOW tới MEDIUM | LOW |
| N3. Ghim mã băm tài liệu theo mục, kiểm lại câu trích khi tài liệu đổi | Warranted Extraction (TDCommons 11564); "Every Edge Needs a Quote"; ContextNest | Ghim đã có; phần thêm là kiểm lại với bản hiện tại và báo ba tình trạng | LOW | MEDIUM |

Mức đọc: KPR, SAGE, MNEME, Bąba & Chudziak được agent Claude mở (một số câu trích qua công cụ tóm tắt, cần đối chiếu PDF
trước khi trích); Warranted Extraction chỉ đọc được tóm tắt.

### Colrows gần hơn lượt 1 ghi

Lượt 1 chỉ đọc một trang và ghi Colrows "không đọc tài liệu". Đọc tám trang tài liệu cho thấy Colrows: đọc schema và tài
liệu rồi đề xuất thuật ngữ cho người duyệt; có phiên bản ("changes never overwrite prior definitions"); phục vụ agent qua
MCP; có hàng "Definition conflict" và "Agent semantic gap"; và trong tính năng hỏi tài liệu, "Every quote is checked in
code to be a verbatim substring of the source. Claims whose quote is not found are dropped." Colrows là hệ thống gần nhất
về tổng thể. Phần còn khác kiểm được: Colrows là sản phẩm đóng, không có paper; phép kiểm câu trích của nó được nêu cho
câu trả lời, không được nêu là điều kiện nhận mục vào lớp ngữ nghĩa; không nêu bản chốt đánh số hay mã băm theo mục.

### Kết luận lượt 2

| | Claude | Gemini |
|---|---|---|
| Score | 5/10 | 5/10 |
| Recommendation | PROCEED WITH CAUTION | PROCEED WITH CAUTION |
| Gần nhất | Colrows (sản phẩm), Plant Memory (paper) | Plant Memory (paper), Colrows (sản phẩm) |

- Điểm không đổi so với lượt 1. Ba cơ chế làm phần mềm tốt hơn nhưng không nâng tính mới, vì mỗi cái có hàng xóm và
  Colrows thu hẹp phần khác biệt của cả vòng.
- Vẫn không có bài nào để ABANDON: chưa paper nào chứa trọn hệ thống, và câu hỏi "người duyệt từng mục thêm được gì" vẫn
  chưa ai đo.
- Điều làm điểm khác mỏng: sáu trên chín thành phần ở mức thấp; mã cờ có đường vòng nên bảo đảm "buộc ghi căn cứ" chưa
  đúng; kịch bản không lúc nào cho thấy cổng câu trích chặn một mục.
- Định vị nên dùng: một hệ thống mã nguồn mở, nhẹ, làm mẫu tham chiếu cho việc dựng ontology có người kiểm soát từ tài
  liệu và schema cũ, trong đó câu trích kiểm bằng mã là điều kiện nhận từng mục và agent chỉ đọc bản chốt đánh số. Không
  nên nói mình có tính năng mà sản phẩm thương mại thiếu.
- Cần trích thêm: Knowledge Pull Requests, SAGE, Bąba & Chudziak, Warranted Extraction; sửa mô tả Colrows.

---

## Lượt 3 (2026-12-01): bản sửa thứ hai của demo paper

`gemini-4-neon-xhigh` qua Antigravity, không xem điểm các lượt trước (nguyên văn ở
`.aris/traces/novelty-check/2026-12-01_run03/reviewer_response.md`). Lượt này không có lượt tìm tài liệu mới của Claude.

- **Score: 5/10. Recommendation: PROCEED WITH CAUTION**, và Gemini ghi rõ: đủ cho demo hoặc system track, chưa đủ cho main
  research track nếu không có kết quả thực nghiệm mới.
- **Vì sao không ABANDON:** chưa paper nào chứa trọn vòng cộng ba cơ chế; hệ thống gần nhất làm trọn vòng là Colrows, một
  sản phẩm đóng không có paper, và tài liệu của nó không nêu câu trích là điều kiện nhận mục hay kiểm lại câu trích khi
  tài liệu đổi.
- **Điều làm phần khác biệt mỏng:** điểm khác chính (cổng câu trích) chưa chặn mục nào trong 796 đề xuất của chính tác
  giả; phần trình diễn cờ đang nhờ vào việc tệp `.sql` tình cờ tách hai tài liệu ra hai khối.
- **Ba điểm khác nên nêu cùng nhau:** mã nguồn mở, nhẹ, tự chạy được; tài liệu và schema đi chung một cổng câu trích, có
  cờ nối hai loại nguồn; kiểm lại câu trích khi tài liệu đổi.
- **Mô tả công trình liên quan còn cần sửa (theo Gemini, chưa đối chiếu lại):** EvoOntology có nút chứng cứ, kiểm tự động
  và tiến hoá theo vết của agent, không nên để "không rõ"; AEVS tìm anchor trước khi rút, không phải kiểm câu trích sau
  khi rút; nguyên tắc của Bąba & Chudziak có tầng kiểm bằng bộ giải ở giữa; Warranted Extraction còn trùng ở phần kiểm
  span và từ chối khi thiếu chứng cứ; SAGE có kho luật theo phiên bản. Mô tả Colrows được Gemini đánh giá là công bằng.

---

## Lượt 4 (2026-12-01): bản sửa thứ ba của demo paper

`gemini-4-neon-xhigh` qua Antigravity (nguyên văn ở `.aris/traces/novelty-check/2026-12-01_run04/reviewer_response.md`).
Score 5/10, PROCEED WITH CAUTION, không đổi so với ba lượt trước. Lý do giữ nguyên: mọi thành phần đều có công trình gần;
Colrows làm gần trọn vòng ở dạng sản phẩm đóng; cổng câu trích không loại mục nào của model Claude (0 trên 1.249) và chỉ
hoạt động với model nhỏ; phần trình diễn cờ phụ thuộc thứ tự tên tệp. Gemini khuyên định vị bài là demo, resource hoặc
system paper mã nguồn mở, không phải bài phương pháp cho main track.
