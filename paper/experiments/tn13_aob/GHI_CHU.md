# tn13: Thăm dò AutoOntologyBench (làn L03 DMN, L12 PM4Py)

Ngày 2026-12-02. Thăm dò dưới 2 giờ: chỉ đọc web, GitHub và tệp công khai trên HuggingFace. Không cài gói nào,
không chạy benchmark hay bộ chấm nào.

**Kết luận: NO-GO**, cả trong plan này lẫn đợt sau. Chỉ nên trích AutoOntologyBench ở phần nghiên cứu liên quan.
Lý do nằm ở mục 5.

## 1. Benchmark là gì

AutoOntologyBench (Shao, Xiao, Zhao, Long; arXiv 2611.27734, nộp ngày 20/11/2026) là benchmark "task-grounded" cho
kỹ nghệ tri thức bằng agent. Nó không chấm ontology theo vẻ ngoài. Nó hỏi ontology do agent dựng có giúp agent làm
đúng việc hơn so với dùng công cụ trực tiếp hoặc chỉ truy xuất (RAG) hay không, và chấm bằng bộ kiểm gốc của từng
nguồn (không dùng model làm giám khảo).

Theo README của repo:
- 18 nguồn tri thức thật có phiên bản ghim, 7 miền, 16 làn (L01–L16), 4 nhóm việc: Application, Repair, Organization,
  Construction.
- Hai track:
  - **Answer-20K**: 19.947 task, chỉ chấm câu trả lời. Thước đo: TSR, V-TSR, số hành động không an toàn, chi phí
    (token, số lần gọi API, giây chạy), và tách theo làn hoặc theo họ task.
  - **Core-track**: 19.950 task trên 16 "world", mỗi world có `ontology_init.ttl` và `shapes_init.ttl` riêng.
    Thước đo: TSR (task chỉ tính đúng khi mọi hành động đều đúng) và `step_accuracy`. Có chia split dev,
    hidden_iid, hidden_comp và hidden_transfer.
- Code theo Apache-2.0. Dữ liệu do nhóm tác giả viết theo CC BY 4.0. Điều khoản nguồn gốc vẫn giữ nguyên, riêng L12
  (pm4py) là AGPL-3.0-or-later.

Theo bản tóm tắt arXiv, khi so chín agent model hàng đầu, ontology do agent dựng hơn cấu hình chỉ truy xuất vài
điểm nhưng còn cách xa ontology tham chiếu do chuyên gia làm. Tôi chỉ đọc trang tóm tắt, không đọc toàn văn, nên
không có số cụ thể theo làn hay theo model.

## 2. Nguồn đã đọc thật

- https://arxiv.org/abs/2611.27734 (trang tóm tắt)
- https://github.com/VinyehShaw/AutoOntologyBench (repo chính thức, tạo ngày 08/11/2026, đẩy mã lần cuối ngày
  27/11/2026, Apache-2.0). Đã đọc qua `gh api`:
  - `README.md`, `docs/CORE.md`, `ACADEMIC_USE.md`
  - `src/benchmark/eval_20k/adapters/l03.py`, `src/benchmark/eval_20k/adapters/l12.py`
  - `src/benchmark/eval_20k/tests/fixtures/tasks_smoke.jsonl` (chỉ có 3 task của L05, không có L03 hay L12)
- https://huggingface.co/datasets/Vinyeh/AutoOntologyBench (dataset công khai, `gated: false`). Đã đọc:
  - `EVAL.md`, `oracle/README.md`, `core_worlds/private/README.md`
  - `core_worlds/data/core/worlds/world_L03/{metadata.json, public/README.md, public/examples_dev.jsonl,
    public/probe_api_spec.json}`, và các tệp cùng tên của `world_L12`
  - `core_worlds/data/core/tasks/tasks.jsonl` (đếm task)
  - `tasks/qualified_tasks_test.jsonl` (khoảng 1 GB, tải một lần để đếm task và xem trường `public` của một task
    L03 và một task L12, rồi xoá)

Chưa tìm được hoặc chưa đọc: toàn văn bài báo (PDF/HTML), kết quả theo làn L03/L12, chi phí token trung bình cho mỗi
task, mã plugin bộ kiểm `benchmark/plugins/verifier/l03` và `l12`.

## 3. Đầu vào và đầu ra của hai làn

Số task (tôi tự đếm từ tệp công khai):

| Làn | Answer-20K | Core dev | Core hidden_iid | Core hidden_comp | Core hidden_transfer | Core tổng |
|---|---:|---:|---:|---:|---:|---:|
| L03 DMN | 1.000 | 124 | 492 | 244 | 140 | 1.000 |
| L12 PM4Py | 1.144 | 26 | 630 | 350 | 138 | 1.144 |

### L03: bảng quyết định DMN

- **Nguồn**: Camunda DMN examples (hai commit 6c7f4c4adb4b và ee4826e5e76c) và DMN TCK (commit 1e349176e5ae).
  Phần dùng trong benchmark có 50 bảng quyết định và 2 chuỗi DRG.
- **Đầu vào trong Answer-20K**: trường `public` mang sẵn bảng DMN đã phân tích thành JSON (hit policy, inputs,
  outputs, rules với `input_entries` viết bằng FEEL), một ca đầu vào (`input_case`), các công cụ được dùng
  (`dmn_table_inspect`, `dmn_table_evaluate`), ngân sách hành động và probe, và câu `user_goal`.
- **Loại việc**: tính output chính xác; liệt kê rule khớp; COLLECT; tính theo chuỗi quyết định; sửa bảng (rule,
  hit policy, output, aggregation, xoá rule); tổng hợp đầu vào thoả output. Danh sách lấy từ `SUBMIT_KEY` trong
  `l03.py`.
- **Đầu ra**: JSON có khoá theo loại việc, ví dụ `{"output": ...}`, `{"matched_rule_ids": [...]}`,
  `{"table": {...}}`, `{"input": {...}}`.
- **Chấm**: bộ kiểm gốc của làn dựng lại AST DMN từ oracle rồi so khớp chính xác.

### L12: khai phá quy trình bằng pm4py

- **Nguồn**: pm4py tag 2.7.23.11. Bản Core dùng 3 event log (running-example, reviewing, a12f0n05) và 2 Petri net.
- **Đầu vào trong Answer-20K**: đường dẫn tới log `.xes.gz` trong bản pm4py đã ghim, kèm sha256, phép tính cần làm
  (`operation`) và phép chiếu (ví dụ 2 trace đầu theo thứ tự trong tệp).
- **Loại việc**: phân variant, dựng directly-follows graph, thống kê start/end, footprint, tìm trace không khớp
  (nonconformant set), token replay nghiêm ngặt từng trace, replay chéo log với net khác.
- **Đầu ra**: `{"answer": <artifact đúng theo phép tính>}`, tức một cấu trúc JSON phải khớp chính xác.

### Core-track của cả hai làn

- **Đầu vào**: bộ ontology đã bị cài lỗi (`ontology_init.ttl`, `shapes_init.ttl`, namespace `dmnc:` hoặc `pmc:`),
  `source_schema.json`, `observations.jsonl`, và các probe chỉ đọc theo `probe_api_spec.json` (tối đa 20 probe,
  6 lần chấm dev, 120 phút).
- **Việc phải làm**: sửa bộ ontology để instance hợp lệ theo shapes và các truy vấn trả đúng. Đồng thời trả lời
  từng task, ví dụ `validate_instances`, `evaluate_table`, `query_trace_replay`.
- **Đầu ra để chấm công khai**: JSONL, mỗi dòng `{"task_id": "world_L03:task_0001", "answer": ...}`. Câu trả lời là
  payload chính xác, hoặc `"ok"` / `"reject:<lý do>"`, hoặc danh sách `outcomes` khi task nhiều bước.
- `docs/CORE.md` ghi rõ bộ chấm công khai chỉ chấm câu trả lời. Nó không chạy vòng researcher/executor và không có
  "frozen executor" đọc bộ ontology. Vì vậy chất lượng ontology không được chấm trực tiếp.

## 4. VerbaOnto cần gì để chạy được hai làn này

VerbaOnto nhận tài liệu nghiệp vụ bằng văn xuôi. Model đề xuất mục, mỗi mục phải kèm câu trích nguyên văn, sau đó
người duyệt từng mục, rồi xuất YAML hoặc Turtle (SKOS + PROV-O, `studio/rdf.py`). Để chạy L03/L12 cần ít nhất:

1. **Bộ chuyển đầu vào.** Đầu vào của hai làn là bảng DMN dạng JSON, tệp XES và Petri net, không phải văn xuôi.
   Bước chống bịa (câu trích phải có trong tài liệu) không có gì để bám. Phải viết thêm bộ đọc DMN/XES riêng, hoặc
   dựng văn bản giả từ dữ liệu có cấu trúc. Cách sau làm mất ý nghĩa của bước trích dẫn.
2. **Bộ giải.** Đáp án là kết quả tính chính xác: đánh giá FEEL và hit policy, token replay, DFG, footprint. VerbaOnto
   không có bộ máy suy diễn hay thực thi nào. Muốn có điểm thì phải gắn một agent có công cụ tính (bộ đánh giá
   DMN, pm4py). Khi đó điểm đo agent và công cụ chứ không đo VerbaOnto.
3. **Bộ ánh xạ schema** từ vựng của VerbaOnto (`skos:Concept`, `os:Relation`, `prov:wasDerivedFrom`) sang
   `dmnc:` hoặc `pmc:` cùng shapes của world, nếu muốn đi theo hướng sửa bộ ontology của Core-track. Ngay cả khi làm
   xong, bộ chấm công khai vẫn không chấm bộ ontology (mục 3).
4. **Bỏ người duyệt.** 1.000 và 1.144 task không thể duyệt tay từng mục. Chạy tự động thì bỏ đúng phần
   human-in-the-loop mà bài VerbaOnto bảo vệ.
5. **Môi trường của benchmark.** Python 3.11 cùng `requirements.txt` của repo. L03 cần thêm cây nguồn Camunda và
   DMN TCK đặt ở `external_knowledge/pinned/`, nếu không adapter trả về `NOT_SUPPORTED`. L12 cần pm4py, giấy phép
   AGPL.
6. **Hạn mức.** Chưa ước được: tôi không tìm thấy số token trung bình mỗi task cho hai làn này, và không chạy thử.
   Cấu hình smoke mặc định của Core là 10 task mỗi world.

## 5. Khuyến nghị: NO-GO

1. **Lệch bài toán.** L03/L12 đo việc tính hoặc sửa chính xác trên dữ liệu có cấu trúc. VerbaOnto giải bài toán khác:
   rút ontology từ văn xuôi, mỗi mục có truy nguồn, rồi người duyệt. Điểm số ở hai làn này không nói gì về đóng góp
   của bài (truy nguồn, chống bịa, công duyệt, mâu thuẫn, cập nhật khi tài liệu đổi).
2. **Không đo được phần ontology.** Bộ chấm công khai chỉ chấm câu trả lời. Muốn có số phải gắn thêm bộ giải, và khi
   đó con số phản ánh bộ giải.
3. **Rủi ro về tính sạch của dữ liệu.** Nhãn của cả hai track đều tải công khai được từ dataset không khoá:
   `oracle/AutoOntologyBench-oracle.tar.gz` (khoảng 44 MB) và `core_worlds/private/oracle/core_oracle.jsonl`,
   trong khi README của chính các tệp này ghi "do not publish". `metadata.json` của world L03 và L12 vẫn ghi
   `oracle.included: false` và `human_review.status: "pending"`. Một kết quả chạy trên đó khó bảo vệ trước người
   chấm.
4. **Chi phí so với lợi ích.** Phải viết thêm ba thành phần (bộ chuyển đầu vào, bộ giải, ánh xạ schema), tốn hạn
   mức chưa ước được, và vướng AGPL ở L12. Lợi ích cho bài demo ESWC 2027 Posters & Demos (5 trang) thì thấp.

**Đề xuất thay thế:** trích AutoOntologyBench ở phần nghiên cứu liên quan. Đây là benchmark đánh giá ontology qua
việc dùng thật, và VerbaOnto bổ sung đúng mảng nó không đo: truy nguồn từ văn xuôi và người duyệt. Chỉ xem lại
quyết định này nếu sau này nhóm tác giả công bố một làn có đầu vào là văn xuôi nghiệp vụ và bộ chấm cho bản thân
ontology.
