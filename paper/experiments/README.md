# Thí nghiệm thử cho paper Ontology Studio

Chạy ngày 2026-12-01 trên mã `ontology/` ở commit `db0e599`, model gọi qua `claude -p` (mặc định `claude-fable-5-2`;
giám khảo thứ hai `claude-haiku-5-5`). Đây là **bản thử trên dữ liệu tự soạn**, chưa phải đánh giá nộp được: bộ tài liệu
nhỏ, sạch, do AI soạn; lớp lỗi do cách tạo chứ không do người gán nhãn; model tạo lỗi và model chấm cùng một họ.

## Chạy lại

```bash
cd experiments
../ontology/.venv/bin/python tn1_kiem_cau_trich.py     # khoảng 30 phút, 35 lời gọi model
../ontology/.venv/bin/python tn3_agent.py b c          # khoảng 10 phút, 88 lời gọi model
../ontology/.venv/bin/python tn3_agent.py a            # sau khi người đã duyệt và chốt workspaces/da-duyet
```

Kết quả đã có nằm trong `ket-qua/`; script bỏ qua bước nào đã có kết quả (xoá tệp hoặc thư mục tương ứng để chạy lại).

## Thí nghiệm 1: phép kiểm câu trích

**Phần A, đề xuất thật.** Ba lượt `extract.propose` trên bộ mẫu (3 tài liệu, 1 cấu trúc database; 4 khối mỗi lượt):
145, 161, 150 mục được thêm; `verify` loại 0 mục trong cả ba lượt (0/456).

**Phần B, cài lỗi.** 40 mục gốc đã qua `verify`, mỗi mục sinh 4 biến thể; 200 mục, chấm theo lô 20.

| Lớp | Nên | Không kiểm | So khớp chuỗi | LLM chấm (fable-5-2) | LLM chấm (haiku-5-5) |
|---|---|---|---|---|---|
| A: mục đúng, trích nguyên văn | giữ | loại 0/40 | loại 0/40 | loại 0/40 | loại 0/40 |
| P: mục đúng, trích bị diễn đạt lại | giữ | loại 0/40 | loại 40/40 | loại 0/40 | loại 1/40 |
| W: trích nguyên văn, định nghĩa sai | loại | loại 0/40 | loại 0/40 | loại 40/40 | loại 40/40 |
| M: trích nguyên văn của mục khác | loại | loại 0/40 | loại 0/40 | loại 40/40 | loại 40/40 |
| F: mục bịa, trích bịa | loại | loại 0/40 | loại 40/40 | loại 40/40 | loại 40/40 |

Chi phí do CLI báo cho 200 mục: so khớp chuỗi 0 lời gọi; fable-5-2 10 lời gọi, 2,26 USD; haiku-5-5 10 lời gọi, 0,04 USD.

## Thí nghiệm 3: agent

42 câu hỏi (`tn3_cau_hoi.json`): 32 câu có đáp án trong tài liệu, 10 câu không có. Một lượt mỗi điều kiện.

| Nguồn ngữ cảnh | Có đáp án: đúng | từ chối nhầm | sai | Không đáp án: từ chối đúng | Chi phí CLI báo |
|---|---|---|---|---|---|
| (a) MCP, bản người đã duyệt | chưa chạy: cần người duyệt | | | | |
| (b) RAG (BM25, 4 đoạn) | 30/32 | 2 | 0 | 10/10 | 3,06 USD |
| (c) MCP, ontology không duyệt | 29/32 | 2 | 1 | 10/10 | 7,10 USD (316 lượt công cụ) |

Câu sai của (c) là câu hạn gửi hoá đơn: hai tài liệu ghi ngày 5 và ngày 10, ontology chỉ có mục "ngày 10" ở mức "chắc".

## Việc cần người làm cho điều kiện (a)

```bash
cd ../ontology
ONTO_DATA=../experiments/workspaces/da-duyet scripts/run.sh    # mở http://127.0.0.1:8030, bộ "thue"
```

Chạy `tn3_agent.py a` một lần trước để tạo thư mục `da-duyet` (bản sao 145 đề xuất của lượt 1). Duyệt, chốt, rồi chạy lại.

## Chạy thử ba bổ sung (tn5_demo.py)

Cần repo ở nhánh `bo-sung-demo`. Tạo workspace `workspaces/demo` mới, đề xuất một lượt bằng model thật, cho máy chấm
(`haiku`) đọc lại, ghi kết quả vào `ket-qua/tn5_demo.json`.

    ../ontology/.venv/bin/python tn5_demo.py

Lượt chạy ngày 2026-12-01: 4 khối, 150 mục, 0 mục bị loại, 3 cờ mâu thuẫn (trong đó có chỗ "ngày 5 và ngày 10" cài sẵn),
máy chấm nghi ngờ 2 trên 150 mục, CLI báo 2,30 USD (trong đó máy chấm 0,03 USD cho 8 lời gọi). Một lượt, chưa lặp lại.

Mở Studio trên workspace này để trình diễn:

    cd ../ontology && ONTO_DATA=$PWD/../experiments/workspaces/demo scripts/run.sh   # http://127.0.0.1:8030/?bo=thue

## Chạy kịch bản qua ứng dụng đang chạy (tn6_demo_giao_dien.py)

Khác tn5: gọi API của Studio đang chạy, là đường mà các nút trên giao diện gọi. Lệnh nằm ở đầu tệp script.

Lượt chạy ngày 2026-12-01 (một lượt): đề xuất có máy chấm mất 407 giây, cho 151 mục, 0 mục bị loại, 5 cờ, máy chấm xem
151 mục và nghi ngờ 2. Đồng ý mục có cờ khi chưa ghi căn cứ bị từ chối; Bỏ rồi Mở lại rồi Đồng ý cũng bị từ chối. Lần
đề xuất thứ hai không đổi mục cũ, không mở lại cờ đã xử lý, thêm 39 mục và 1 cờ. Tải lại một tài liệu sau khi xoá một
câu làm 4 mục báo câu trích không còn. Workspace `workspaces/demo` đang ở trạng thái cuối của lượt này (đã chốt v1, tài
liệu `chinh-sach-noi-bo.md` đã bị thay bằng bản thiếu câu); muốn trình diễn từ đầu thì tạo lại bằng lệnh `nap`.

## Kịch bản chín bước qua ứng dụng (tn8_kich_ban.py) và thử cổng câu trích (tn7_muc_bi_loai.py)

`tn8_kich_ban.py` thay cho tn6: tạo bộ, tải tệp, đọc `.sql`, đề xuất có máy chấm, duyệt, đề xuất lần hai, chốt hai bản,
hỏi một agent thật qua `onto-mcp`, và tải lại một tài liệu, tất cả qua API của Studio đang chạy. Kết quả ở
`ket-qua/tn8_kich_ban.json`. Workspace ngay sau bước 2 được chép sang `workspaces/demo-sau-buoc-2`; mở nó để trình diễn:

    cd ../ontology && ONTO_DATA=$PWD/../experiments/workspaces/demo-sau-buoc-2 ONTO_CHAM_MODEL=haiku scripts/run.sh

`tn7_muc_bi_loai.py` chạy một lượt đề xuất cho mỗi điều kiện và ghi danh sách mục bị loại. Lượt ngày 2026-12-01:

| Điều kiện | Mục được nhận | Mục bị loại |
|---|---|---|
| `haiku`, tài liệu Markdown | 120 | 0 |
| `haiku`, bản PDF hai cột (`tai-lieu-mau/pdf/`) | 130 | 0 |
| `qwen2.5:3b` qua Ollama, Markdown, gọi thẳng hàm | 4 | 101 (29 vì câu trích, 72 vì trùng mã) |
| `qwen2.5:3b` qua Ollama, Markdown, qua ứng dụng (`tn7_model_nho_qua_ung_dung.json`) | 6 | 25 (24 vì câu trích, 1 quan hệ treo) |

Model nhỏ cần Ollama: `ollama pull qwen2.5:3b`, rồi tạo `qwen2.5-3b-16k` với `num_ctx 16384` và `temperature 0`. Xoá bằng
`ollama rm qwen2.5:3b qwen2.5-3b-16k`.
