# Nghiên cứu: công cụ dựng ontology cho AI agent

Ngày 2026-11-28. Hai câu hỏi:

1. Có tool nào trên thị trường tự chuyển nghiệp vụ, luật, dữ liệu thành lớp ontology ngữ nghĩa cho agent hiểu không?
2. Có tool nào bỏ tài liệu vào là tự dựng ontology, tự đề xuất ngữ nghĩa để người dùng xác nhận, và có công cụ quản lý ontology không?

Nguồn: last30days (Reddit, HN, YouTube, TikTok, dev.to, GitHub), WebSearch, nguồn Trung Quốc qua Agent Reach (V2EX,
Bilibili, Weibo, XiaoHongShu), quét repo GitHub mới. Dữ liệu thô:
`~/Documents/Last30Days/best-tools-that-convert-business-domain-rules-and-data-into-an-ontology-semantic-layer-for-ai-agents-raw-v3.md`.

---

## Phần 1. Tool chuyển nghiệp vụ, luật, dữ liệu thành ontology cho agent

**Trả lời ngắn: có, nhưng chưa có tool nào tự làm hết.** Các tool đều tự sinh bản nháp ontology từ schema, metadata và
tài liệu, sau đó người hiểu nghiệp vụ phải duyệt lại thì mới dùng được. Tháng này, người ta bàn nhiều nhất về
[NVIDIA/auto-ontology](https://github.com/NVIDIA/auto-ontology): 15.809 sao, Apache-2.0. Repo tạo từ tháng 4, nhưng đến
cuối tháng 11 mới thành chủ đề nóng trên HN và Bilibili. README chia việc thành 5 bước: Discover (sinh ontology từ
metadata), Ground, Validate (cho chạy thử bằng câu hỏi thật "before experts certify it"), Expose (MCP/CLI/API) và Learn
(đưa phần đã sửa ngược lại vào ontology). Trên HN, gavinray giải thích lại vì
[README "very terribly written"](https://news.ycombinator.com/item?id=50354084): bài toán thật là dữ liệu nằm rải ở nhiều
loại database, còn người ra quyết định muốn hỏi thẳng bằng câu hỏi nghiệp vụ. Phe hoài nghi cũng có tiếng: grey-area viết
"[Fixing unreliable agents by adding more unreliable agents](https://news.ycombinator.com/item?id=50349384)".

**Phải tách "semantic layer" với "ontology".** Theo
[DEV Community](https://dev.to/javieraguilarai/you-already-have-an-ontology-1fc9), semantic layer chỉ giữ một định nghĩa
chuẩn cho mỗi chỉ số. Ontology cần đến khi nhiều hệ thống định nghĩa cùng một thực thể theo cách khác nhau.
[Timbr](https://timbr.ai/blog/every-vendor-is-automating-the-semantic-layer-for-ai-agents-heres-what-theyre-missing/) cũng
ghi nhận vendor nào cũng đang chạy đua tự động hoá lớp này. Trên r/semanticweb, một data scientist hỏi
"[Am I solving the wrong problem by forcing heterogeneous enterprise data into a fixed taxonomy?](https://www.reddit.com/r/semanticweb/comments/1y6rdsx/am_i_solving_the_wrong_problem_by_forcing/)"
(31 bình luận, 27/11). Bài toán của người này là hàng chục nghìn KPI do khách tự đặt, nhiều ngôn ngữ, đầy viết tắt nội
bộ. Ép tất cả vào một bộ phân loại cố định chính là chỗ khó.

### Gợi ý, xếp theo độ tin của tín hiệu, không theo số lần được nhắc

**NVIDIA Auto Ontology** - Tín hiệu mạnh nhất: có số đo và có thảo luận thật.
- Bằng chứng: README ghi đứng đầu benchmark BIRD-Interact và BEAVER (text-to-SQL có câu hỏi mơ hồ). Một bài HN có nhiều
  thảo luận. Trên Bilibili có [video phân tích](https://www.bilibili.com/video/BV1Tmx96wE3E) (1.283 lượt xem).
- Hợp với: agent hỏi dữ liệu trong Postgres, Snowflake, Databricks, DuckDB. Kết quả trả kèm SQL và từng bước làm.
- Tiếng nói: gavinray và grey-area trên HN,
  [AlphaSignal](https://alphasignal.ai/news/nvidia-s-auto-ontology-stops-ai-agents-from-querying-the-wrong-data).

**auto-ontology-mcp** - Bản nhẹ dùng thẳng trong Claude Code, không cần tự host model.
- Bằng chứng: [gogoymh/auto-ontology-mcp](https://github.com/gogoymh/auto-ontology-mcp) có 554 sao, 25,6 sao/ngày,
  Apache-2.0. Mọi bước dùng LLM đều giao cho model của client MCP. Có `validate_sql` (chặn join sai), cảnh báo fan-out, và
  `check_answerable` để agent nói "không có dữ liệu" thay vì bịa.
- Hợp với: thử nhanh trên database của chính bạn.

**Ontology có sẵn trong nền tảng dữ liệu** (Palantir, Microsoft Fabric IQ, Snowflake) - Hợp nếu doanh nghiệp đã nằm
trong hệ sinh thái đó.
- Bằng chứng: các bài so sánh coi Palantir là chín nhất.
  [Fabric IQ](https://community.fabric.microsoft.com/t5/Fabric-Updates-Blog/Fabric-IQ-The-Semantic-Foundation-for-Enterprise-AI/ba-p/5172473)
  cho agent của hãng khác gọi vào qua MCP, nhưng phần ontology vẫn là bản preview. Snowflake vừa mở
  [Business Ontology](https://snowflake.com/en/blog/business-ontology-context) dạng private preview trong tháng 11
  ([UD](https://www.ud.hk/zh-CN/resources/ai/what-is-business-ontology-2026-11-05)).
- Hợp với: doanh nghiệp lớn, chấp nhận khoá vào một nhà cung cấp.
  [Strategy](https://software.strategy.com/blog/your-data-is-free-now-your-meaning-is-the-lock-in) tóm lại: "your data is
  free now, your meaning is the lock-in".

**Ontology từ văn bản kèm luật kiểm soát** (SelfGraph, TrustGraph) - Hợp khi nguồn chính là tài liệu và quy định, không
phải database.
- Bằng chứng: [hydra-db/selfgraph](https://github.com/hydra-db/selfgraph) (254 sao, Apache-2.0) nhận văn bản, trả ra graph
  có ontology, có lưu phiên bản theo thời gian và tự kiểm "câu này có trả lời được không".
  [Một bài Weibo](https://weibo.com/2/detail/5369268927465838) giới thiệu TrustGraph: dùng OWL chặn câu trả lời ra ngoài
  miền, PROV-O ghi nguồn, SHACL quyết định cho phép hay không cho từng truy vấn. Bài nhận xét: "权限不在提示词里，在数据层".

Có được nhắc nhưng không đủ tín hiệu để xếp hạng: Timbr, Fluree, Atlan, Stardog, Collibra. Thông tin về họ chủ yếu đến từ
blog của chính họ, không có người dùng kể trải nghiệm. Nhóm dbt và Snowflake semantic views lo phần định nghĩa chỉ số,
không phải ontology.

### Trung Quốc nói gì (xếp theo tương tác)

1. **Giải thích cho người mới đang ăn khách.** Video
   "[企业级Agent为什么需要本体模型？](https://www.bilibili.com/video/BV1M64A6oEzj)" (16.715 lượt xem, 1.447 lưu, không rõ
   ngày) nói trước đây dựng ontology tốn hàng triệu tệ, giờ có LLM thì "哪怕只有业务骨架" agent cũng hiểu được doanh nghiệp
   vận hành ra sao. Khoá "[3小时零基础入门FDE](https://www.bilibili.com/video/BV1dcaZ6zE22)" (23.679 lượt xem, không rõ
   ngày) dùng Semantica để dựng ontology cho bài toán CSKH đơn hàng. Video
   "[本体到底是啥，我从零搭了一个](https://www.bilibili.com/video/BV1g1xx6ZES6)" làm ví dụ quán cà phê: 5 đối tượng, 4 quan
   hệ, 2 luật, viết bằng TTL, truy vấn bằng SPARQL, nối vào agent bằng LangGraph.
2. **Dân dev hỏi đây có phải chỉ là thổi phồng.** Thread V2EX
   "[Ontology 本体论 是非技术人员的自嗨吗](https://www.v2ex.com/t/1255140)" (07/11, 3.153 lượt xem, 15 trả lời). Người mở
   thread thấy nó nằm giữa hướng đối tượng và DDD. Có người trả lời đó là trào lưu do Palantir và mô hình FDE đẩy lên,
   người khác đáp "反正 CMDB 借尸还魂了".
3. **Đã có nhiều sản phẩm nội địa.** Có module ONTOLOGY trong
   [Aliyun PolarDB](https://help.aliyun.com/zh/polardb/polardb-for-postgresql/ontology) (object/link/action, mô hình hoá có
   LLM hỗ trợ), Knora 4.0 của 悦点科技 (tự dựng ontology), allmeta Ontology của 中软国际, AInnoGC của 创新奇智 cho ngành sản
   xuất ([Tmtpost](https://www.tmtpost.com/8125160.html)). Bài báo UniDataAgent của China Unicom
   ([arXiv](https://arxiv.org/pdf/2609.27257)) ghi dựng ontology cho 27 bảng mất vài giờ, làm tay thì khoảng 1 tuần.
4. **Ontology được nối với FDE và với nghề nghiệp.** Có [video FDE](https://www.bilibili.com/video/BV1Z71nznE6A/) (26/11)
   và buổi CCF ngày 26/11 ([Weibo](https://weibo.com/ttarticle/x/m/geoshow/id/2309405366747380711532?domain=local)).
   [Bài trên Weibo](https://weibo.com/2/detail/5369828680401960) nhận xét: "数据中台解决了'数据在哪里'，却没解决'数据意味着什么'".
   XiaoHongShu đang [tuyển kỹ sư Knowledge Engineering](https://job.xiaohongshu.com/social/position/20779) để làm Ontology
   cho agent.

### So sánh

Cả hai bên đều coi ontology là thứ quyết định agent dùng được cho doanh nghiệp hay không, và đều nhắc NVIDIA Auto
Ontology lẫn Palantir. Khác nhau ở chỗ: quốc tế tranh luận theo kỹ thuật (benchmark, MCP, semantic layer so với
ontology). Trung Quốc thì đã thành ngành: có hàng loạt sản phẩm nội địa, có khoá học FDE, có tin tuyển dụng, và cũng có
phe chê là "CMDB sống lại".

### Dân dev đang build gì

Repo tạo trong 30 ngày, ≥50 sao, không phải nới ngưỡng; Trending tuần không có repo nào khớp chủ đề.

1. **Mang semantic layer vào MCP**: auto-ontology-mcp (554 sao, 25,6 sao/ngày) và
   [fabric-mlv-agent-healthcare-starter](https://github.com/muhammadusamakhan911-bit/fabric-mlv-agent-healthcare-starter)
   (149 sao, mẫu Fabric có ontology và data agent).
2. **Biến tài liệu chuyên ngành thành knowledge graph**:
   [PID-to-Knowledge-Graph](https://github.com/ScottDuncanAI/PID-to-Knowledge-Graph) (446 sao, 23,1 sao/ngày, MIT) là một
   Claude skill đọc bản vẽ P&ID thành graph quy trình. SelfGraph (254 sao, 10,6 sao/ngày).
3. **Công cụ quản lý ontology**: [kgdiff](https://github.com/iiwish/kgdiff) (git diff cho graph RDF/OBO) và
   [horoi](https://github.com/kvistgaard/horoi) (sinh tài liệu cho ontology).

Repo khớp đúng chỗ mạng đang than. Người ta than "SQL chạy được nhưng sai", và auto-ontology-mcp có sẵn `validate_sql`
cùng `check_answerable`. Người ta lo "trả lời cái không được phép", và TrustGraph đặt luật ở tầng dữ liệu.

### Hướng kinh doanh

- **Ai trả tiền**: doanh nghiệp có nhiều hệ thống cũ, mỗi hệ định nghĩa một kiểu. Phần tiền nằm ở dịch vụ dựng và duyệt
  ontology (đúng việc FDE làm), không nằm ở tool, vì tool đã miễn phí và Apache-2.0.
- **Khoảng trống**: ontology cho nghiệp vụ Nhật (gắn với dự án chuyển VB6, vì logic nghiệp vụ đang chôn trong code cũ) và
  cho thuế hộ kinh doanh Việt Nam (luật thuế và mẫu tờ khai).
- **Rủi ro**: Auto Ontology mới có 5 tháng tuổi và còn 198 issue mở. Palantir, Microsoft, Snowflake đang làm sẵn vào nền
  tảng của họ. Sao GitHub chưa chứng minh có khách trả tiền; muốn kiểm thì nên chạy `validate-idea`.

| Repo | Sao | Sao/ngày | Giấy phép | Làm gì |
|---|---|---|---|---|
| NVIDIA/auto-ontology | 15.809 | (tạo 04/2026) | Apache-2.0 | Sinh ontology từ metadata, phục vụ agent qua MCP |
| gogoymh/auto-ontology-mcp | 554 | 25,6 | Apache-2.0 | Auto Ontology chạy trong Claude Code, chặn SQL sai |
| ScottDuncanAI/PID-to-Knowledge-Graph | 446 | 23,1 | MIT | Đọc bản vẽ P&ID thành graph quy trình |
| hydra-db/selfgraph | 254 | 10,6 | Apache-2.0 | Văn bản thành graph có ontology và phiên bản |
| fabric-mlv-agent-healthcare-starter | 149 | 6,9 | MIT | Mẫu Fabric có ontology và data agent |
| iiwish/kgdiff | 64 | 2,4 | MIT | So sánh khác biệt giữa các phiên bản knowledge graph |

### Độ phủ nguồn

| Nguồn | Kết quả |
|---|---|
| Reddit | 14 mục, một phần (timeout 180s, nhiều subreddit trả 403) |
| HN / dev.to / TikTok | 25 / 10 / 12 mục (TikTok phần lớn lạc đề) |
| YouTube | 1 video ([Ontologies 101](https://www.youtube.com/watch?v=lbFjTa9NO3A)) |
| Instagram | Lỗi 404 |
| X/Twitter | Chưa bật |
| V2EX | 1 thread có ngày |
| Bilibili | 8 video, phần lớn không rõ ngày |
| Weibo | 4 bài có ngày, chỉ có đoạn trích |
| Zhihu | Tìm kiếm không trả về trang Zhihu nào |
| XiaoHongShu | Chỉ ra tài liệu nền tảng và tin tuyển dụng (cần đăng nhập) |
| GitHub | 11 repo; 3 bị loại vì nghi rác; Trending không có repo khớp. Bỏ thêm các repo không phải doanh nghiệp (Upanishad, Gita, ghi chú cá nhân) |

```text
---
✅ All agents reported back!
├─ 🟠 Reddit: 14 threads │ 491 upvotes │ 524 comments
├─ 🔴 YouTube: 1 video │ 199 views │ 1/1 with transcripts
├─ 🎵 TikTok: 12 videos │ 452,527 views │ 16,003 likes
├─ 📌 Pinterest: 5 pins
├─ 🟡 HN: 25 stories │ 2,672 points │ 1,533 comments
├─ 👩‍💻 dev.to: 10 articles │ 724 reactions │ 631 comments
├─ 🐙 GitHub: 1 item │ 15,809 stars │ 198 open issues/PRs
├─ 🗣️ Top voices: r/AI_Agents, r/dataengineering, r/semanticweb
├─ 🕒 Recent evidence is thin: only 24 of 63 dated items are from the last 7 days.
└─ 📎 Raw results saved to ~/Documents/Last30Days/best-tools-that-convert-business-domain-rules-and-data-into-an-ontology-semantic-layer-for-ai-agents-raw-v3.md
---
```

---

## Phần 2. Tool bỏ tài liệu vào, tự dựng ontology, người dùng xác nhận; công cụ quản lý ontology

Chưa có sản phẩm nào làm trọn cả vòng trong một chỗ: bỏ tài liệu vào, tự ra bản nháp ontology, đưa từng khái niệm vào
hàng chờ cho người dùng duyệt, rồi quản lý phiên bản. Một bài tổng hợp công cụ năm 2026 cũng kết luận tương tự:
[chưa thấy tool nào tự dựng ontology thẳng từ PDF ra OWL đến mức dùng được ngay](https://opensourceaireview.com/blog/custom-ontology-tools-rag-retrieval-2026),
và khuyên luôn để người duyệt trước khi dùng thật. Hiện chỉ có các tool làm được một phần, thường bắt cặp với nhau.

### Nhóm 1: tự dựng từ tài liệu hoặc dữ liệu, có bước người duyệt

| Tool | Đầu vào | Tự sinh gì | Người duyệt thế nào | Giấy phép |
|---|---|---|---|---|
| [NVIDIA Auto Ontology](https://github.com/NVIDIA/auto-ontology) (15.814 sao) | Chủ yếu metadata database và semantic model có sẵn; tài liệu không phải đầu vào chính | Bản nháp khái niệm, quan hệ, cách tính chỉ số | Gần nhất với điều cần. Có giao diện: chuyên gia xác nhận (certify) tên, mô tả, thuộc tính; mục đã xác nhận được đánh dấu "đã duyệt"; phần đã sửa được đưa ngược vào ontology | Apache-2.0 |
| [TrustGraph](https://github.com/trustgraph-ai/trustgraph) (3.361 sao) | PDF, DOCX, XLSX, PPTX, HTML, CSV, ảnh | Rút dữ kiện từ tài liệu theo ontology | README ghi "Your ontology", tức ontology do người dùng đưa vào; không thấy README nói có bước tự sinh ontology. Mạnh ở chỗ kiểm soát agent được trả lời gì (OWL, SHACL) và ghi nguồn từng kết luận | Apache-2.0 |
| [Neo4j LLM Graph Builder](https://github.com/neo4j-labs/llm-graph-builder) (5.330 sao) | PDF, DOC, web, YouTube | Knowledge graph từ tài liệu | Tự định nghĩa schema (loại nút, loại quan hệ) hoặc dùng schema có sẵn, rồi xem trước graph. Không có hàng chờ duyệt từng khái niệm | Apache-2.0 |
| [OntoGPT](https://github.com/monarch-initiative/ontogpt) (1.110 sao) | Văn bản | Rút thông tin theo một mẫu viết bằng LinkML, gắn vào ontology chuẩn | Có phần báo cáo mục nào gắn được, mục nào không. Thiên về y sinh, phải viết mẫu trước | BSD-3 |
| Stardog, Graphwise (bản trả phí) | Tài liệu và từ vựng | Gợi ý khái niệm từ văn bản | Có người duyệt, nhưng chỉ đọc được qua bài review, chưa kiểm trực tiếp | Thương mại |
| Trung Quốc: Knora 4.0, [module ONTOLOGY của Aliyun](https://help.aliyun.com/zh/polardb/polardb-for-postgresql/ontology) | Dữ liệu và tài liệu | Theo lời hãng là tự dựng ontology, hoặc LLM hỗ trợ dựng | Chưa rõ, tài liệu chủ yếu do hãng viết | Thương mại |

Giới nghiên cứu đã có đúng luồng này: LLM rút khái niệm, người xác nhận vị trí trong ontology, người duyệt bản cập nhật
trước khi áp ([OntoCodex](https://www.nature.com/articles/s44401-026-00117-9), DRAGON-AI, OntoKGen theo
[bản tổng hợp này](https://www.emergentmind.com/topics/ontologygenerator)). Nhưng các hệ này vẫn ở dạng bài báo hoặc công
cụ ngành y, chưa thành sản phẩm cho doanh nghiệp.

### Nhóm 2: quản lý ontology

- **Protégé / WebProtégé** ([1.661 sao](https://github.com/protegeproject/protege), miễn phí): trình soạn OWL chuẩn. Bản
  web có làm chung và lịch sử thay đổi. Quy trình duyệt cho doanh nghiệp thì mỏng.
- **TopBraid EDG / TQ Data Foundation** (TopQuadrant, trả phí): mạnh nhất về quản trị, có phân quyền theo vai trò, quy
  trình duyệt và quản lý bản phát hành ([so sánh](https://www.ovaledge.com/blog/ontology-management-tools)).
- **Graphwise** (trước là PoolParty, trả phí): mạnh về taxonomy và từ vựng, rút khái niệm từ văn bản để người duyệt. Đây
  là bản thương mại gần nhất với kiểu "bỏ tài liệu vào, duyệt khái niệm".
- **Quản lý ontology như code**: viết ontology bằng [LinkML](https://github.com/linkml/linkml) (YAML) hoặc file TTL, để
  trong git và duyệt qua pull request. Có thêm [kgdiff](https://github.com/iiwish/kgdiff) để xem khác biệt giữa hai phiên
  bản và [horoi](https://github.com/kvistgaard/horoi) để sinh trang tài liệu. Rẻ nhất, hợp với đội nhỏ.

### Ghép thế nào

1. Bỏ tài liệu vào (quy định, mẫu tờ khai, spec hệ thống). LLM đọc và đề xuất ontology dạng LinkML hoặc TTL: thực thể,
   quan hệ, luật, mỗi mục kèm trích dẫn nguồn.
2. Người dùng duyệt từng khái niệm (đồng ý, sửa, bỏ). Bước này chưa có tool tốt cho người không rành kỹ thuật, và đó là
   chỗ trống.
3. Lưu bản đã duyệt vào git, so phiên bản bằng kgdiff.
4. Đưa cho agent dùng qua TrustGraph (với tài liệu) hoặc auto-ontology-mcp (với database).

Bước 2 là chỗ thị trường còn trống: các tool lớn đều thiết kế cho kỹ sư dữ liệu. Một màn hình kiểu "hộp duyệt khái niệm"
cho người không rành kỹ thuật có thể thành sản phẩm cho doanh nghiệp Việt và Nhật. Đó là lý do có repo Ontology Studio
này.

Lưu ý: phần về Stardog, Graphwise, TopBraid và Knora chỉ đọc qua bài review hoặc tài liệu của hãng, chưa dùng thử. Phần
về các repo GitHub là đọc thẳng README.
