# Nghiên cứu: có ontology rồi thì dùng làm gì? Ba tầng context, semantic, ontology

Ngày 2026-11-30, nối tiếp `2026-11-28-nghien-cuu-cong-cu-ontology.md`. Hai câu hỏi:

1. Ontology layer, semantic layer, context layer khác nhau thế nào, quan hệ ra sao?
2. Doanh nghiệp đã có ontology thì dùng nó làm gì cho AI agent, ai trả tiền, người ta đang build gì?

Nguồn: last30days (Reddit, YouTube, TikTok, Instagram, HN, dev.to, GitHub; X chưa bật), WebSearch (đa số là blog của
hãng), nguồn Trung Quốc qua Agent Reach, quét repo GitHub mới. Dữ liệu thô:
`~/Documents/Last30Days/context-layer-raw-v3.md`.

---

## 1. Ba tầng khác nhau thế nào

**Trả lời ngắn: ba tầng lồng vào nhau, không phải ba lựa chọn.** Cả bài của
[Alation](https://www.alation.com/blog/semantic-layer-vs-ontology-vs-enterprise-context-layer/) lẫn
[Atlan](https://atlan.com/know/context-layer-vs-semantic-layer/) đều vẽ cùng một hình: ontology bọc ngoài semantic layer,
context layer bọc ngoài ontology. Video
"[What is a Context Layer?](https://www.youtube.com/watch?v=iZD1ZL7Eyaw)" (The Data and AI Guy, 20/11, 1.732 lượt xem)
định nghĩa context layer là mọi thứ agent đọc về dữ liệu trước khi viết truy vấn: định nghĩa chỉ số của semantic layer,
cộng thêm ontology, nhãn catalog, nguồn gốc dữ liệu, độ mới, tài liệu, lịch sử truy vấn và quyền truy cập.

| Tầng | Trả lời câu hỏi gì | Ví dụ trong bot thuế của bạn | Ai đang bán |
|---|---|---|---|
| **Semantic layer** | Con số này tính thế nào? Một định nghĩa chuẩn cho mỗi chỉ số, biên dịch ra SQL | "Doanh thu kỳ" = tổng hoá đơn đã xuất trong tháng, trừ hoá đơn huỷ | dbt, Cube, Snowflake semantic views, AtScale |
| **Ontology** | Trong nghiệp vụ có những thứ gì, nối với nhau thế nào, luật nào áp lên chúng? | Hồ sơ thuế thuộc về Hộ kinh doanh; Đại lý thuế soát Nháp tờ khai; luật "không tự nộp" | Palantir, NVIDIA Auto Ontology, Helix Foundry, Ontology Studio |
| **Context layer** | Ngay lúc này agent được biết gì, được làm gì, lấy từ đâu, còn mới không? | Bot lễ tân đang nói với khách A: thấy hồ sơ của A, các câu FAQ đã duyệt, không thấy doanh thu thật, mọi trả lời phải chờ PO duyệt | Atlan, Snowflake, Redis, ThoughtSpot, Keel |

Ba câu cần nhớ:

- **Semantic layer lo con số, ontology lo ý nghĩa, context layer lo việc giao đúng thứ cho agent đúng lúc.**
  [MotherDuck](https://motherduck.com/blog/context-layer-vs-semantic-layer-ontology) tách gọn: semantic layer giữ logic chỉ
  số biên dịch ra SQL được; context layer giữ những luật không viết thành SQL được. Video ở trên lấy ví dụ: tài liệu ghi
  "bỏ tài khoản dùng thử từ 1/3" là một luật, và luật thuộc về context layer.
- **Khi nào cần tầng nào.** Một bài trên LinkedIn tóm như sau. Muốn các chỉ số nhất quán thì semantic layer là đủ. Khi
  nhiều hệ thống mô tả cùng một thực thể theo cách khác nhau thì cần ontology. Khi agent *hành động* và quyết định cần được
  kiểm toán lại thì cần context layer đầy đủ.
- **Thuật ngữ "context layer" mới chưa tới một năm** (theo MotherDuck), và đang bị hiểu hai nghĩa.
  [Atlan](https://atlan.com/know/ai-agent/ontology/ontology-and-context-layer.md) ghi nhận dân Reddit và HN thường dùng
  "context" theo nghĩa bộ nhớ trong một phiên agent. Còn các hãng dữ liệu dùng nó theo nghĩa hạ tầng cho cả doanh nghiệp.
  Đọc tài liệu của ai phải xem họ đang dùng nghĩa nào.

**Có cần ontology không, hay semantic layer là đủ?** Hai bên đều có tiếng nói.
- [Snowflake](https://snowflake.com/en/blog/agent-context-layer-trustworthy-data-agents/) viết "ontology is not the goal".
  Nhưng chính họ đo được: thêm một ontology dạng chữ thường (khoá nối bảng, độ chi tiết của bảng, cảnh báo nhân dòng) thì
  độ đúng của câu trả lời tăng khoảng 20%.
- [Atlan](https://atlan.com/know/ontology-vs-semantic-layer/) ước tính semantic layer mất 2 đến 6 tháng và hoàn vốn nhanh,
  còn ontology mất 6 đến 18 tháng. Đây là số của hãng, chưa ai kiểm.
- [DataHub](https://datahub.com/?p=13989) nhận xét phe nào cũng coi tầng của mình là đích đến.

## 2. Có ontology rồi thì dùng làm gì

Gom từ các nguồn, có 6 cách dùng. Mình xếp theo mức tín hiệu là đang có người làm thật.

1. **Agent hỏi dữ liệu không sai (text-to-SQL, ChatBI).** Đây là cách dùng có số đo rõ nhất: NVIDIA Auto Ontology đứng đầu
   benchmark BIRD-Interact, Snowflake đo được +20% độ đúng. Trên HN, gavinray
   [giải thích](https://news.ycombinator.com/item?id=50354084) bài toán thật là dữ liệu "scattered across multiple types
   of databases", còn người ra quyết định muốn hỏi thẳng. Một thread V2EX
   ([ChatBI](https://www.v2ex.com/t/1210647)) cho rằng semantic layer gần như là con đường duy nhất để NL2SQL ra số đúng,
   nhưng câu hỏi mơ hồ và câu hỏi nhiều bước vẫn chưa giải được.
2. **Một nguồn sự thật cho nhiều agent.** Keel ([angelkurten/keel](https://github.com/angelkurten/keel)) kể lý do ra đời:
   họ "built four agents and four copies of our customer context". Mỗi agent mới lại tự trích dữ liệu, tự định nghĩa thế
   nào là "nghiêm trọng". Có một ontology chung thì agent thứ hai cắm vào trong một ngày. Một bài trên CSDN
   ([gitcode.csdn.net](https://gitcode.csdn.net/6a22920810ee7a33f2780556.html)) kể cùng chuyện từ phía Skills: Skill càng
   nhiều thì luật nghiệp vụ rải trong prompt của chúng càng lệch nhau.
3. **Quyền và giới hạn hành động của agent.** Repo kèm sách
   [huangjia2019/ontology-fde](https://github.com/huangjia2019/ontology-fde) lấy ví dụ một khoản hoàn 347 tệ. Khoản này
   dưới hạn tự duyệt 500 tệ, nhưng hệ thống không tìm thấy hoá đơn. Ontology quy định trạng thái hoá đơn là "chưa rõ"
   (`unknown`) và chuyển cho người xử lý, thay vì tự duyệt. TrustGraph (bản nghiên cứu trước) đặt luật này ở tầng dữ liệu
   bằng OWL/SHACL.
4. **Kiểm toán và truy nguồn.** Trên r/Accounting có
   [người hỏi](https://www.reddit.com/r/Accounting/comments/1xzxdbu/what_would_you_do_about_an_audit_client_who_says/)
   (18 điểm, 14 bình luận) nên xử lý thế nào khi khách hàng kiểm toán lấy báo cáo tài chính từ "an internal chatbot genie
   via a semantic layer". Nỗi lo ở đây là con số có truy ngược được về nguồn hay không. Helix Foundry, Keel và CodataAdmin
   đều quảng cáo đúng điểm này: mỗi giá trị truy về được dòng dữ liệu hoặc câu trích gốc.
5. **Agent đọc ít hơn, làm đúng hơn.** Bài Juejin
   "[如何让 Agent 读少一点，做对一点？引入 Ontology](https://juejin.cn/post/7647389207657218111)": vẽ sẵn quan hệ giữa các thực
   thể thì agent tốn ít token hơn. Trên r/AI_Agents có ý cùng hướng
   ([unpopular opinion](https://www.reddit.com/r/AI_Agents/comments/1y4nqiz/unpopular_opinion_stop_wiring_25_custom_mcp_tools/),
   11 bình luận): đừng nối 25 công cụ MCP riêng lẻ vào kho dữ liệu, chỉ riêng phần mô tả công cụ đã "eat thousands of
   prompt tokens". Hãy đưa agent một semantic layer duy nhất.
6. **Bàn giao tri thức nghiệp vụ.** Bài WoShipm
   ([woshipm.com](https://www.woshipm.com/ai/6462587.html)) gọi ontology là "bản đồ nghiệp vụ": nó không tự chạy truy vấn,
   chỉ cho agent biết miền nghiệp vụ, định nghĩa chỉ số và dữ liệu nằm ở đâu. Đây cũng là cách dùng gần với gói chuyển VB6:
   luật nghiệp vụ được rút ra, có người xác nhận, rồi bàn giao.

**Phe hoài nghi vẫn có tiếng.** grey-area trên HN viết
"[Fixing unreliable agents by adding more unreliable agents](https://news.ycombinator.com/item?id=50349384)". Với Sutra-OS
(một nền tảng ontology tự host, [Show HN](https://github.com/0nelight/sutra-os), 72 điểm), james087
[hỏi](https://news.ycombinator.com/item?id=50599435) "Has anyone actually tried it?" rồi tự trả lời: ý tưởng hay nhưng
"riddled with bugs", giao diện quá rối. TrevorFSmith thì
[phản bác](https://news.ycombinator.com/item?id=50533018) ý cho rằng dữ liệu, logic và hành động đủ để biểu diễn quyết
định, vì phần lớn quyết định của người "are driven by feelings".

## 3. Trung Quốc nói gì

Xếp theo mức tương tác. Bilibili không có ngày đăng. Zhihu, Weibo, XiaoHongShu chỉ có đoạn trích từ tìm kiếm.

1. **"Tài sản ngữ nghĩa", không phải mô hình lớn, mới là hào bảo vệ.** Bài Weibo
   "[企业AI中间态的核心护城河：语义资产而非大模型](https://weibo.com/2/detail/5369446988517742)", và bài
   "[数据中台未解决数据含义问题](https://weibo.com/2/detail/5369828680401960)": data platform đã giải xong chuyện "dữ liệu nằm
   đâu", nhưng chưa giải chuyện "dữ liệu nghĩa là gì".
2. **Ontology gắn với nghề FDE.** Có video "[FDE落地别只堆Agent！从企业本体与业务语义入手](https://www.bilibili.com/video/BV1Z71nznE6A/)",
   bài Weibo "[Agentic AI落地实践: FDE、Ontology与工程创新](https://weibo.com/ttarticle/x/m/geoshow/id/2309405366747380711532?domain=local)",
   sách *企业本体论：人人都是FDE* kèm repo, và repo tổng hợp [VanGong1999/FDE](https://github.com/VanGong1999/FDE) (468 sao).
3. **Đã có sản phẩm ghép semantic layer với ontology.** Video "[Dosi: 基于ApacheOssie的语义层+本体基础设施](https://www.bilibili.com/video/BV1BUsX62E9V)"
   (không rõ ngày; cho thấy chuẩn OSI có thể đã đổi tên thành Apache Ossie, chưa kiểm). CodataAdmin
   ([Mlilion/CodataAdmin](https://github.com/Mlilion/CodataAdmin)) đi theo luồng: thư mục vật lý → ontology ngữ nghĩa nhiều
   tầng → **người duyệt** → chốt snapshot → agent lấy số qua MCP → kiểm toán.
4. **Vẫn có người hỏi đây có phải chỉ là thổi phồng.** Thread V2EX
   "[Ontology 本体论 是非技术人员的自嗨吗](https://www.v2ex.com/t/1255140)", đã nêu ở bản nghiên cứu trước.

## 4. So sánh

**Giống nhau:** cả hai bên thống nhất rằng agent sai vì thiếu ngữ cảnh nghiệp vụ, không phải vì model yếu. Cả hai cũng
coi bước người xác nhận là bắt buộc.

**Khác nhau:**
- Bên quốc tế đang tranh luận thuật ngữ (context so với semantic so với ontology), do các hãng catalog dữ liệu dẫn dắt:
  Atlan, Alation, DataHub, Snowflake.
- Bên Trung Quốc ít tranh thuật ngữ, đi thẳng vào nghề FDE và luồng "duyệt rồi chốt rồi MCP". CodataAdmin gần như cùng
  hình với Ontology Studio, nhưng nhắm vào kho dữ liệu thay vì tài liệu.

## 5. Dân dev đang build gì

GitHub, ngưỡng thực tế đã dùng: repo tạo trong 90 ngày, từ 10 sao trở lên (30 ngày ra quá ít nên script tự nới); 2 repo
bị loại vì nghi rác. Trang Trending tuần không có repo nào thật sự khớp chủ đề.

1. **Agent tự dựng ontology từ dữ liệu, có truy nguồn.**
   - [HelixDB/helix-foundry](https://github.com/HelixDB/helix-foundry) (2.217 sao, 41 sao/ngày): nối database, công cụ
     SaaS và tài liệu; agent phác ontology; mọi giá trị truy về được dòng dữ liệu hoặc câu trích gốc. Có bản cloud.
   - [ruc-datalab/EvoOntology](https://github.com/ruc-datalab/EvoOntology) (1.361 sao, 17,9 sao/ngày): ontology tự tiến
     hoá theo lịch sử dùng, có plugin cho Claude Code và Codex qua MCP.
   - [FengZhenfei/carrel](https://github.com/FengZhenfei/carrel) (799 sao): "Ontology-Augmented Generation".
2. **Context layer cho agent trong sản phẩm.**
   - [angelkurten/keel](https://github.com/angelkurten/keel): sự kiện của sản phẩm đi vào, ra một graph ngữ cảnh theo
     từng khách; mô tả ngành bằng "cartridge" gồm ontology, luật và chính sách nhớ.
   - [heymi/aldus-palace](https://github.com/heymi/aldus-palace): ghi cam kết và quyết định, mỗi mục kèm bằng chứng.
   - [willderai/willder-core](https://github.com/willderai/willder-core): context layer có kiểm quyền ở mỗi lần gọi.
3. **Đưa semantic layer và ontology tới agent qua MCP.**
   - [gogoymh/auto-ontology-mcp](https://github.com/gogoymh/auto-ontology-mcp) (563 sao, 23,7 sao/ngày).
   - [Mlilion/CodataAdmin](https://github.com/Mlilion/CodataAdmin): người duyệt trước rồi mới chốt.
   - [timothy-coshin/sql-semantic-ledger](https://github.com/timothy-coshin/sql-semantic-ledger): semantic layer có xác
     nhận, dựng từ lịch sử SQL.

Repo khớp đúng chỗ cộng đồng đang lo. Người ta lo con số không truy được nguồn (r/Accounting), thì Helix Foundry và Keel
bán đúng điểm truy nguồn. Người ta lo mỗi agent giữ một bản ngữ cảnh riêng, thì Keel ra đời từ đúng nỗi đau đó. Người ta
lo agent bịa, thì CodataAdmin chặn bằng bước người duyệt.

## 6. Hướng kinh doanh, nối với Ontology Studio

**Ai trả tiền:**
- Tool đa phần Apache-2.0/MIT, miễn phí. Tiền nằm ở bản cloud (Helix Cloud, Keel console), ở chuyện gắn vào nền tảng dữ
  liệu (Snowflake, Atlan) và ở dịch vụ FDE.
- Người trả là đội dữ liệu và đội vận hành agent ở doanh nghiệp đã có nhiều hệ thống. Họ trả cho câu trả lời đúng và truy
  được nguồn, không trả cho "ontology".

**Ontology Studio đang ở đâu:**
- **Có:** đúng một miếng của tầng ontology mà thị trường còn trống, gồm đầu vào là tài liệu (không phải database), người
  không rành kỹ thuật duyệt từng mục, và truy được câu trích.
- **Thiếu:** cả nửa sau. Chưa có đường đưa ontology tới agent (MCP), chưa có context layer (ai được thấy gì lúc nào), chưa
  có semantic layer (công thức tính).

**Ba bước tiếp theo hợp lý,** tận dụng thứ đã có, xếp theo mức đáng làm:
1. **Cổng MCP chỉ đọc cho bản đã chốt.** Biến ontology thành context cho bot thuế, đúng "cách dùng 2 và 5" ở trên. Đây là
   bước nối Studio với tầng context.
2. **Thêm chính sách theo agent.** Bot lễ tân thấy những mục nào, bot lập tờ khai thấy những mục nào. Đây là "cách dùng
   3", và là bước đầu của context layer.
3. **Không tự làm semantic layer.** Công thức tính thuế để ở "Công cụ tính thuế" có test, như thiết kế bot thuế đang làm.
   Ontology chỉ trỏ tới nó.

**Khoảng trống Việt Nam và Nhật:** không repo nào trên đây làm tiếng Việt hay tiếng Nhật, và không repo nào lấy tài liệu
nghiệp vụ làm đầu vào chính cho người nghiệp vụ duyệt. Đây vẫn là điểm khác biệt của Studio.

**Rủi ro:**
- Helix Foundry tăng 41 sao/ngày và có bản cloud. Nếu họ thêm hàng chờ duyệt thì Studio mất lợi thế về tính năng; chỉ còn
  lợi thế ngôn ngữ và ngành.
- Thuật ngữ "context layer" đang do các hãng lớn định nghĩa, nên Studio khó bán bằng chữ đó.
- Sao GitHub chưa chứng minh có khách trả tiền. Muốn kiểm nhu cầu thì chạy lại `validate-idea` cho hướng "MCP ontology cho
  agent của khách VB6".

## 7. Độ phủ nguồn

| Nguồn | Kết quả |
|---|---|
| Reddit | 9 thread; nhiều thread lạc đề (bộ nhớ agent, tìm người) |
| YouTube | 2 video, có transcript |
| HN | 18 bài (Auto Ontology 292 điểm, Sutra-OS 72 điểm) |
| dev.to | 12 bài |
| TikTok / Instagram / Pinterest | 12 / 4 / 6 mục, phần lớn lạc đề (triết học, chuyện agent chung chung), không dùng |
| X/Twitter | Chưa bật |
| Polymarket | 0 |
| Web (WebSearch) | Khoảng 15 trang, đa số là blog của hãng (Atlan, Alation, Snowflake, MotherDuck, DataHub); số liệu của TechTarget, Forrester, VentureBeat chưa kiểm |
| V2EX | 2 thread |
| Bilibili | 6 video liên quan, không rõ ngày |
| Weibo | 3 bài, chỉ có đoạn trích |
| Zhihu / XiaoHongShu | Không có bài liên quan (XiaoHongShu chỉ ra tin tuyển dụng) |
| CSDN / Juejin / WoShipm | 5 bài (nguồn phụ, không thuộc danh sách nền tảng chính) |
| GitHub | 32 repo, ngưỡng nới về 90 ngày / ≥ 10 sao; 2 repo bị loại vì nghi rác; Trending không có repo khớp |

```text
---
✅ All agents reported back!
├─ 🟠 Reddit: 9 threads │ 38 upvotes │ 33 comments
├─ 🔴 YouTube: 2 videos │ 1,765 views │ 2/2 with transcripts
├─ 🎵 TikTok: 12 videos │ 455,147 views │ 25,550 likes
├─ 📸 Instagram: 4 reels │ 107,732 views │ 9,081 likes
├─ 📌 Pinterest: 6 pins
├─ 🟡 HN: 18 stories │ 281 points │ 153 comments
├─ 👩‍💻 dev.to: 12 articles │ 1,413 reactions │ 1,070 comments
├─ 🐙 GitHub: 11 items │ 23 reactions │ 105 comments
├─ 🗣️ Top voices: r/ContextEngineering, r/LLMDevs, r/semanticweb
├─ 🕒 Recent evidence is thin: only 20 of 68 dated items are from the last 7 days.
└─ 📎 Raw results saved to ~/Documents/Last30Days/context-layer-raw-v3.md
---
```
