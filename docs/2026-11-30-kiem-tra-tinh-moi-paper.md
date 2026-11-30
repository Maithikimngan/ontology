# Kiểm tra tính mới: viết paper cho Ontology Studio

Kết luận: **viết paper được (PROCEED), điểm tính mới 6/10.** Không paper nào tìm được làm trọn hệ thống này. Từng phần
đều đã có người làm, nên cái mới nằm ở cách ghép các phần thành một vòng khép kín và ở kết quả đo được, không nằm ở phần
nào riêng lẻ. Hợp nhất lúc này là demo track hoặc resource track; muốn vào main research track cần thêm số liệu (xem
phần "Thí nghiệm reviewer sẽ đòi").

Kiểm ngày 2026-11-30 trên mã ở commit `fb04344`. Các paper năm 2026 thay đổi nhanh; kết quả tìm kiếm có thể đã cũ khi
đọc lại.

## Hệ thống được kiểm tra

Repo dùng LLM đề xuất ontology từ tài liệu nghiệp vụ tiếng Việt và từ cấu trúc database cũ. Mỗi mục phải kèm câu trích,
và câu trích được kiểm bằng so khớp chuỗi, không dùng LLM chấm. Người duyệt quyết định từng mục, và quyết định không bị
ghi đè khi chạy lại. Agent chỉ đọc được bản đã chốt qua MCP, còn những câu agent hỏi mà không có kết quả được đưa lại cho
người duyệt xem như lỗ hổng. Chi tiết cơ chế ở [`docs/kien-truc.md`](kien-truc.md).

## Từng ý chính và paper gần nhất

| Ý chính | Paper gần nhất | Khác ở đâu |
|---|---|---|
| 1. Kiểm câu trích bằng so khớp chuỗi để loại mục bịa | AEVS: gắn từng phần tử với vị trí ký tự trong nguồn, kiểm bằng so khớp chuỗi rồi thêm LLM kiểm | AEVS rút bộ ba cho knowledge graph, không phải mục ontology, và không có người duyệt. Ý này một mình không mới |
| 2. Người duyệt từng mục, quyết định không bị ghi đè, mục mâu thuẫn bắt ghi căn cứ | Bài HCOMP 2026: LLM đề xuất sửa, người đồng ý, sửa hoặc bỏ (119 quyết định, 58% được đồng ý) | Bài đó sửa một ontology có sẵn, không rút từ tài liệu. Không tóm tắt nào đọc được nói quyết định được giữ qua các lần chạy lại |
| 3. Chỉ bản đã chốt tới được agent qua MCP, kèm sổ câu hỏi trượt | EvoOntology: ontology phục vụ agent qua máy chủ MCP | EvoOntology tự sửa mình, không có người duyệt, không tách bản chốt. Sổ câu hỏi trượt thì công cụ chatbot thương mại đã có |
| 4. Từ cấu trúc database, chỉ đọc metadata | RIGOR (ISWC 2026): ontology từ schema quan hệ, có ghi nguồn, LLM chấm | RIGOR không có người duyệt. Phần chỉ đọc metadata là kỹ thuật tốt chứ không phải đóng góp nghiên cứu |
| 5. Áp vào nghiệp vụ và thuế tiếng Việt | ViLO, Vietnamese Legal Ontology | Các ontology đó dựng không dùng LLM và không về thuế. Đây là khoảng trống thật |

## Các paper gần nhất

Các paper trong bảng đã được kiểm bằng cách mở trang abstract (tên, tác giả, ngày). Chưa đọc toàn văn bài nào.

| Paper | Năm | Nơi đăng | Trùng ở | Khác ở |
|---|---|---|---|---|
| [RIGOR](https://arxiv.org/abs/2506.01232), Fathallah và cộng sự | 2025-26 | ISWC 2026 | Schema thành ontology, có ghi nguồn | LLM chấm, gần như không có người |
| [GrOIL](https://arxiv.org/abs/2608.22135), Mridul và cộng sự | 2026 | arXiv | Tài liệu thành ontology, mỗi term trỏ về đoạn nguồn | Người chỉ "có thể tinh chỉnh", chưa xây bước duyệt |
| [AEVS](https://www.mdpi.com/2073-431X/15/3/178), Yang và cộng sự | 2026 | Computers 15(3) | Kiểm nguồn bằng so khớp chuỗi | Rút bộ ba cho KG, không có người duyệt |
| [Human-AI Collaborative Ontology Editing](https://hcomp.acm.org/2026/pdf/CI_2026_and_HCOMP_2026_camera_ready_XXX235.pdf), Yang và cộng sự (MIT) | 2026 | HCOMP/CI 2026 | Đồng ý, sửa, bỏ từng đề xuất của LLM | Sửa ontology có sẵn, không rút từ tài liệu |
| [EvoOntology](https://arxiv.org/abs/2609.15779), Chong và cộng sự | 2026 | arXiv | Ontology qua MCP cho agent | Tự tiến hoá, không có người duyệt |
| [UniDataAgent](https://arxiv.org/abs/2609.27257), Duan và cộng sự | 2026 | arXiv | Ontology doanh nghiệp có phiên bản, có chuyên gia duyệt | Không ghi nguồn từng phần tử |
| [OntoKGen](https://arxiv.org/abs/2412.00608), Abolhasani và Pan | 2024 | arXiv | Tài liệu kỹ thuật, có giao diện cho người xác nhận | Người xác nhận cả ontology, không theo từng mục |
| [DRAGON-AI](https://arxiv.org/abs/2312.10904), Toro và cộng sự | 2023-24 | J Biomed Semantics | Người phụ trách ontology dẫn quá trình sinh | Ngành y sinh, không có kiểm nguồn trong pipeline |
| [De Jure](https://arxiv.org/abs/2604.02276), Guliani và cộng sự | 2026 | arXiv | Rút luật từ văn bản quy định | LLM chấm 19 tiêu chí, không có người |
| [LLMs4SchemaDiscovery](https://arxiv.org/abs/2504.00752), Sadruddin và cộng sự | 2025 | ESWC 2025 | Người trong vòng lặp | Khoa học vật liệu, không ghi nguồn từng phần tử |
| [Multi-agent ontology generation](https://arxiv.org/abs/2604.23090), Talukder và cộng sự | 2026 | ESWC 2026 workshop | Tài liệu bảo hiểm thành ontology | Không có người duyệt |

Các paper dưới đây được agent chấm độc lập nêu nhưng **chưa kiểm** [UNVERIFIED]; cần tra trước khi trích dẫn:

- Text2Onto (2005)
- OntoChat
- Ontogenia (ESWC 2025)
- NeOn-GPT (2024)
- OLLM (2024)
- cuộc thi LLMs4OL
- RARR, ALCE (kiểm câu trả lời của model theo trích dẫn)
- W3C Direct Mapping, BootOX, Ontop (ánh xạ schema sang ontology)

## Đánh giá tổng thể

- **Điểm:** 6/10.
- **Khuyến nghị:**
  - Với demo track, resource track hoặc industry track: PROCEED.
  - Với main research track: PROCEED WITH CAUTION, vì hiện chưa có số liệu nào chứng minh hai luận điểm quan trọng: so
    khớp chuỗi đủ thay LLM chấm mà rẻ hơn nhiều; người duyệt cộng với việc chỉ đưa bản đã chốt giúp agent sai ít hơn một
    cách đo được.
- **Điểm khác biệt:** đây là vòng khép kín duy nhất trong số các paper tìm được: đề xuất có trích nguồn, kiểm câu trích
  bằng mã, người quyết định từng mục và quyết định được giữ qua các lần chạy lại, agent chỉ đọc bản đã chốt, câu agent hỏi
  trượt quay về người duyệt.
- **Rủi ro:** reviewer sẽ nói câu trích có thật chưa chắc mục đã đúng, vì model có thể trích đúng câu mà hiểu sai. Họ sẽ
  đưa ra AEVS cho phần kiểm nguồn, bài HCOMP cho phần duyệt và EvoOntology cho phần MCP.

## Thí nghiệm reviewer sẽ đòi

1. **Đo phép kiểm câu trích:** precision và recall, so với dùng LLM chấm và với không kiểm gì. Tách riêng số mục bịa bị
   chặn và số mục có câu trích thật mà vẫn sai.
2. **Đo công người duyệt:** tỉ lệ đồng ý, sửa, bỏ theo từng loại mục; thời gian cho mỗi quyết định; mức đồng thuận khi hai
   người cùng duyệt.
3. **Đo hiệu quả với agent:** trên bộ câu hỏi về thủ tục thuế, so ba trường hợp: agent dùng MCP đọc bản đã chốt, agent
   dùng RAG thường, agent dùng ontology không qua duyệt. Đo số câu đúng, số câu bịa, và số lần agent nói đúng là "chưa có".
4. **Đo vòng lỗ hổng:** sau ít nhất hai lần chốt, bao nhiêu phần trăm câu hỏi trượt đã có câu trả lời.
5. **Phần schema:** chạy trên ít nhất một database cũ thật.
6. **Công bố bộ dữ liệu chuẩn** về thủ tục thuế tiếng Việt như một resource.

## Cách định vị paper

Câu nêu điểm mới, viết để reviewer kiểm được: *"Chúng tôi trình bày một vòng khép kín từ tài liệu và schema cũ tới agent,
trong đó mỗi mục ontology phải có câu trích được kiểm bằng so khớp chuỗi thay cho LLM chấm, người duyệt quyết định từng
mục và quyết định được giữ qua các lần chạy lại, agent chỉ đọc bản đã chốt và nhận "chưa có" thay vì câu đoán, và các câu
agent hỏi trượt được đưa lại cho người duyệt. Chúng tôi đánh giá trên thủ tục thuế hộ kinh doanh tiếng Việt."*

Nơi đăng hợp nhất lúc này là demo track (ISWC, ESWC, K-CAP), hoặc resource track nếu công bố kèm bộ dữ liệu và ontology
thuế. Main research track cần làm xong thí nghiệm 1 và 3.

## Giới hạn của lần kiểm này

- Tìm 13 lượt trên web và đọc tóm tắt của 10 paper; chưa đọc toàn văn bài nào.
- Skill kiểm tính mới yêu cầu một model khác chấm chéo qua Codex MCP. Máy chạy kiểm không có công cụ đó, nên bước này
  không chạy được (REVIEW_UNAVAILABLE). Thay vào đó, một agent Claude mới, chưa biết kết luận trước, chấm độc lập qua một
  tệp hồ sơ. Cả hai cùng ra PROCEED, nhưng vì cùng là Claude nên đây không phải kiểm chéo giữa hai họ model.
- Script kiểm trích dẫn `verify_papers.py` không có trên máy; từng paper trong bảng được kiểm bằng cách mở trang abstract.

## Nguồn

- [RIGOR, arXiv 2506.01232](https://arxiv.org/abs/2506.01232)
- [EvoOntology, arXiv 2609.15779](https://arxiv.org/abs/2609.15779)
- [GrOIL, arXiv 2608.22135](https://arxiv.org/abs/2608.22135)
- [De Jure, arXiv 2604.02276](https://arxiv.org/abs/2604.02276)
- [AEVS, Computers 2026](https://www.mdpi.com/2073-431X/15/3/178)
- [OntoKGen, arXiv 2412.00608](https://arxiv.org/abs/2412.00608)
- [DRAGON-AI, arXiv 2312.10904](https://arxiv.org/abs/2312.10904)
- [UniDataAgent, arXiv 2609.27257](https://arxiv.org/abs/2609.27257)
- [LLMs4SchemaDiscovery, arXiv 2504.00752](https://arxiv.org/abs/2504.00752)
- [Human-AI Collaborative Ontology Editing, HCOMP 2026](https://hcomp.acm.org/2026/pdf/CI_2026_and_HCOMP_2026_camera_ready_XXX235.pdf)
- [Multi-agent ontology generation, arXiv 2604.23090](https://arxiv.org/abs/2604.23090)
- [Executable Governance for AI, arXiv 2512.04408](https://arxiv.org/abs/2512.04408)
- [Vietnamese Legal Ontology, arXiv 2611.11426](https://arxiv.org/pdf/2611.11426)
- [ViLO](https://doaj.org/article/8d84d88452424430ab3720955b5fd484)
