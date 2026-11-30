# Thiết kế: đề xuất ontology từ cấu trúc dữ liệu (file và database qua MCP)

PO giao ngày 30/11/2026: "connect MCP database để vẽ ontology", để FDE mang Ontology Studio sang dự án khách, nơi tri
thức nghiệp vụ nằm trong database (khách VB6 là ví dụ điển hình) chứ không chỉ trong tài liệu. PO để Claude quyết cách
làm. Đây là giai đoạn 3 của lộ trình trong `docs/superpowers/specs/2026-11-30-tang-ontology-cho-agent-design.md`, làm
trước giai đoạn 2 theo đúng điều khoản "nếu khách VB6 tới trước" của spec đó.

## Mục đích

FDE thêm "cấu trúc dữ liệu" của khách vào một bộ, bấm Đề xuất như với tài liệu, và nhận các mục thực thể, thuộc tính,
quan hệ kèm bằng chứng là một phần tử có thật của cấu trúc (bảng, cột, khoá ngoại). Người duyệt duyệt như bình thường;
mục đã duyệt hiện trên sơ đồ.

Thành công nghĩa là: với một database SQL Server, PostgreSQL, MySQL hoặc SQLite của khách, FDE có ontology nháp có
dẫn chứng tới từng cột trong một buổi, mà không dòng dữ liệu nào của khách rời database.

## Mục tiêu, không làm, chống mục tiêu

Mục tiêu:

1. Nhận cấu trúc từ file: `.sql` (câu lệnh `CREATE TABLE`), `.csv` (chỉ dòng tiêu đề), `.json` (một bản ghi mẫu: chỉ
   tên khoá và kiểu giá trị).
2. Nhận cấu trúc từ database đang chạy, qua một máy chủ MCP database mà FDE khai trước trên server.
3. Mỗi mục đề xuất từ cấu trúc trỏ được về đúng bảng, cột hoặc khoá ngoại có thật (chống bịa như câu trích).

Không làm:

- Đọc dữ liệu từng dòng, đếm dòng, lấy giá trị mẫu, thống kê cột.
- Ghi vào database của khách.
- Cho giao diện web gõ câu SQL hay khai lệnh khởi chạy máy chủ MCP.
- Tự đồng bộ khi database đổi cấu trúc (FDE bấm "Đọc lại" khi cần).
- Ghép thuộc tính với trường trong bộ đã duyệt từ tài liệu (mục tiêu 4 cũ của giai đoạn 3): để sau khi có giai đoạn 2.

Chống mục tiêu, tức là thất bại dù chạy được:

- Một giá trị dữ liệu của khách (tên, số điện thoại, doanh thu) tới model, vào `workspaces/`, hay vào log.
- Người dùng giao diện web khởi chạy được lệnh tuỳ ý trên server (lỗ hổng chạy mã từ xa).
- Câu SQL nào có thể ghi hoặc khoá bảng được gửi tới database.
- Mục đề xuất trỏ tới bảng, cột không có thật mà vẫn vào hàng chờ duyệt.

## Các cách đã cân nhắc

| Cách | Đánh đổi | Chọn |
|---|---|---|
| Cho model tự dùng các công cụ của máy chủ MCP database để khám phá | Linh hoạt; nhưng model có thể gọi công cụ lấy dòng mẫu hoặc chạy SQL tuỳ ý, dữ liệu khách tới model; khó kiểm | Không |
| Studio nối thẳng database bằng SQLAlchemy | Chắc chắn; nhưng phải giữ chuỗi kết nối, cài driver từng loại database, không dùng lại được máy chủ MCP khách đã có | Không |
| Studio làm client MCP, gọi công cụ chạy SQL của máy chủ MCP database với **câu SQL cố định chỉ đọc bảng hệ thống**, theo loại database | Studio kiểm soát hoàn toàn câu hỏi gửi đi; chuỗi kết nối nằm trong máy chủ MCP; mỗi loại database cần một câu SQL | Có |
| Chỉ nhận file cấu trúc | Đơn giản nhất, không rủi ro; nhưng FDE phải tự xuất DDL | Có, làm cùng |

## Thiết kế

### Một dạng chung: văn bản cấu trúc

Mọi nguồn (file hay MCP) được dựng thành cùng một dạng `CauTruc` rồi **viết ra văn bản cấu trúc**, mỗi phần tử một
dòng, lưu như một tài liệu trong `sources/` theo đúng quy ước cặp file hiện có của `studio/sources.py` (bản "gốc" và bản
chữ `.txt`): tên tài liệu là `<tên>.cau-truc`, và **cả hai file đều chỉ chứa văn bản cấu trúc đã lọc**, không bao giờ
chứa file người dùng tải lên. Thêm file `<tên>.cau-truc.meta.json` (`loai_nguon`, `so_bang`, `so_cot`, `doc_luc`,
`cau_bo_qua`: số câu bị bỏ theo loại, ví dụ `{"CREATE INDEX": 12, "INSERT": 3}`) để màn Tài liệu hiện sau khi tải lại;
`sources.listing` trả thêm các trường này khi có file meta.

```
BẢNG hoa_don (bảng, 2 cột) — Hoá đơn bán lẻ
CỘT hoa_don.ma_hd: int, khoá chính
CỘT hoa_don.ma_kh: int, không rỗng
KHOÁ NGOẠI hoa_don.ma_kh -> khach_hang.ma_kh
```

Dòng `BẢNG` luôn kèm "(bảng, N cột)" để dòng nào cũng dài ít nhất 8 ký tự, ngưỡng tối thiểu của `sources.locate`.
Chú thích bảng, cột cắt ở 150 ký tự, bỏ xuống dòng, để câu trích không vượt 200 ký tự của prompt.

Vì dòng nào cũng là văn bản thật trong tài liệu, quy trình đề xuất, kiểm câu trích (`sources.locate`), duyệt, chốt,
sơ đồ, MCP chỉ đọc đều dùng lại nguyên vẹn: câu trích của một mục chính là dòng cấu trúc làm bằng chứng. Prompt đề xuất
thêm một đoạn hướng dẫn riêng khi khối tài liệu là văn bản cấu trúc (bảng thường là thực thể, cột là thuộc tính, khoá
ngoại là quan hệ; bảng nối nhiều-nhiều là quan hệ; tên viết tắt kiểu VB6 như `tbl_KH` cần đổi sang tên nghiệp vụ trong
`name` nhưng câu trích giữ nguyên dòng gốc; `note` của thuộc tính ghi "Thuộc <name nghiệp vụ của thực thể>.", không ghi
tên bảng gốc, để sơ đồ gắn được thuộc tính vào nút).

Chú thích bảng, cột (`COMMENT`, `MS_Description`) là metadata, được đọc; chúng thường chứa tên nghiệp vụ.

Chia khối cho văn bản cấu trúc khác tài liệu thường: một khối gồm trọn các bảng (không cắt ngang bảng), tối đa 40 dòng
cấu trúc, vì mỗi lần gọi model chỉ đề xuất tối đa 60 mục mà mỗi dòng cấu trúc có thể là một mục. Bảng có hơn 40 cột
thành khối riêng, chia theo cột, mỗi khối lặp lại dòng `BẢNG` ở đầu.

Database lớn: sau khi đọc cấu trúc, FDE chọn bảng nào đưa vào bộ (danh sách có ô tìm theo tên, tiền tố, schema). Từ 50
bảng trở xuống thì mặc định chọn hết; trên 50 bảng thì bắt buộc chọn trước khi lưu. Chỉ bảng được chọn vào văn bản cấu
trúc. (Quyết định của Claude thay PO; PO sửa được.)

### Nguồn file

- `.sql`: tách các câu được hiểu bằng bộ phân tích theo từ khoá; không chạy file SQL.
- Upload file cấu trúc đi route riêng, không qua `await f.read()` toàn bộ như route tài liệu hiện nay
  (`studio/app.py:91`).
- `.csv`: đọc dòng đầu thẳng từ luồng `UploadFile.file` (`readline(65536)`), không đọc phần còn lại, không lưu. Tên bảng
  là tên file.
- `.json`: từ chối file lớn hơn 256 KB với thông báo "Chỉ cần một bản ghi mẫu, không tải cả bản dữ liệu."; trong giới
  hạn đó chỉ giữ tên khoá và kiểu (`chuỗi`, `số`, `đúng/sai`, `đối tượng`, `danh sách`) của phần tử đầu, lồng tối đa 3
  tầng. Giá trị bị bỏ ngay khi đọc.
- `.sql`: giới hạn 5 MB; chỉ hiểu `CREATE TABLE`, `ALTER TABLE ... FOREIGN KEY`, `COMMENT ON`; mọi câu khác (`INSERT`,
  `CREATE INDEX`, `SET`, `GO`, ...) chỉ được **đếm theo loại** vào `cau_bo_qua`, không bao giờ lưu hay hiện nội dung,
  vì câu `INSERT` chứa dữ liệu khách.
- File gốc `.csv` và `.json` không được lưu vào `sources/` (có thể chứa dữ liệu khách), chỉ lưu văn bản cấu trúc.

### Nguồn database qua MCP

- FDE khai kết nối trong file trên server `ONTO_DB_SOURCES` (mặc định `<ONTO_DATA>/nguon-du-lieu.json`: nằm trong
  `workspaces/` vốn đã bị `.gitignore` bỏ qua, và `store.domains()` chỉ quét `*/ontology.json` nên không lẫn với các bộ),
  dạng:
  ```json
  {"kho-ban-le": {"loai": "sqlserver", "lenh": ["npx", "-y", "<máy chủ MCP>"], "bien_moi_truong": ["DB_URL"],
                  "cong_cu": "execute_sql", "tham_so_sql": "sql"}}
  ```
  `bien_moi_truong` là **tên** biến môi trường của server được chuyển cho tiến trình con; giá trị (chuỗi kết nối, mật
  khẩu) không bao giờ nằm trong file này, `workspaces/` hay giao diện.
- Môi trường của tiến trình MCP con chỉ gồm danh sách trắng `PATH`, `HOME`, `USER`, `LANG`, `TMPDIR`,
  `NODE_EXTRA_CA_CERTS` cộng các biến trong `bien_moi_truong` của chính kết nối đó. Không bao giờ truyền cả
  `os.environ`: tiến trình con (thường là gói `npx` tải từ npm) không được thấy `ANTHROPIC_API_KEY`, `DEEPSEEK_API_KEY`
  hay kết nối khác.
- Giao diện chỉ liệt kê tên kết nối đã khai và nút "Đọc cấu trúc"; không có ô nhập lệnh, SQL hay đường dẫn.
- Studio khởi chạy máy chủ MCP bằng client stdio của gói `mcp`, gọi công cụ `cong_cu` với một trong các câu SQL cố định
  theo `loai` (`sqlserver`, `postgres`, `mysql`, `sqlite`), mỗi câu chỉ `SELECT` từ bảng hệ thống:
  `INFORMATION_SCHEMA.COLUMNS`, `TABLE_CONSTRAINTS`, `KEY_COLUMN_USAGE`/`REFERENTIAL_CONSTRAINTS`; SQL Server thêm
  `sys.extended_properties` cho `MS_Description`; PostgreSQL thêm `pg_description`; SQLite dùng `sqlite_master` và
  `pragma_table_info`/`pragma_foreign_key_list`. Câu SQL nằm trong mã nguồn, có test.
- Mỗi `loai` có đúng hai câu SQL cố định: một lấy cột (bảng, cột, kiểu, cho rỗng, là khoá chính, chú thích bảng, chú
  thích cột), một lấy khoá ngoại (bảng, cột, bảng đích, cột đích). Cột trả về có bí danh cố định chung cho mọi loại
  (`bang`, `cot`, `kieu`, `cho_rong`, `khoa_chinh`, `chu_thich_bang`, `chu_thich_cot`; `bang`, `cot`, `toi_bang`,
  `toi_cot`). SQLite dùng `SELECT m.name AS bang, p.* FROM sqlite_master m JOIN pragma_table_info(m.name) p WHERE
  m.type = 'table'` và tương tự với `pragma_foreign_key_list` (cần SQLite ≥ 3.16).
- Định dạng kết quả nhận được từ `call_tool`: nội dung chữ là (a) JSON mảng đối tượng, (b) JSON `{"rows": [...]}` hoặc
  `{"columns": [...], "rows": [[...]]}`, hoặc (c) CSV/bảng Markdown có dòng tiêu đề; `structured_content` nếu có thì
  dùng trước. Studio thử theo thứ tự đó; không đọc được, hoặc tiêu đề không đúng bộ bí danh đã định, thì dừng với lỗi
  "Máy chủ MCP trả kết quả dạng chưa hỗ trợ" và không dùng phần nào. README liệt kê máy chủ MCP đã thử.
- Kiểm giá trị: `bang`, `cot`, `toi_bang`, `toi_cot`, `kieu` phải là chuỗi ≤ 128 ký tự, không xuống dòng; cờ phải là
  đúng/sai hoặc 0/1/'YES'/'NO'; chú thích là chuỗi bất kỳ, cắt 150 ký tự. Vượt 20.000 cột hoặc 5 MB thì dừng và báo.
- Hướng dẫn FDE (README) khuyến nghị: tài khoản database chỉ có quyền đọc metadata (ví dụ SQL Server `VIEW DEFINITION`
  không kèm `SELECT` trên bảng dữ liệu); bật chế độ chỉ đọc của máy chủ MCP nếu có.
- Hết 60 giây không xong thì dừng tiến trình con và báo lỗi.

### Trong giao diện

Tab Tài liệu thêm khu "Cấu trúc dữ liệu": tải file `.sql`/`.csv`/`.json`, và danh sách kết nối đã khai với nút "Đọc
cấu trúc". Kết quả hiện như một tài liệu (tên, số bảng, số cột, ngày đọc). Sau đó bấm "Đề xuất ontology" như thường.

## Phần để người làm tự quyết

- Cách viết bộ tách DDL (biểu thức chính quy hay một thư viện nhỏ như `sqlglot`), miễn không chạy SQL.
- Cách chia khối khi cấu trúc rất lớn (giữ trọn một bảng trong một khối).

## Kiểm thử

- Mỗi loại file: dựng đúng `CauTruc`; `.csv` có dòng dữ liệu chứa số điện thoại thì văn bản cấu trúc và `sources/`
  không chứa số đó; `.json` tương tự với giá trị.
- MCP: một máy chủ MCP giả (viết bằng gói `mcp`, chạy stdio trong test) có công cụ `execute_sql` trả kết quả cố định;
  kiểm Studio chỉ gửi đúng câu SQL cố định của loại tương ứng, câu đó bắt đầu bằng `SELECT` và chỉ nhắc tới bảng hệ thống;
  kết quả sai dạng (có cột lạ, quá cỡ) bị từ chối.
- Không có đường nào từ HTTP tới việc khởi chạy lệnh: test gọi mọi route với tên kết nối không có trong file khai báo
  thì 400, và không có route nào nhận lệnh hay SQL.
- Đề xuất trên văn bản cấu trúc: mục có câu trích không phải một dòng có thật bị loại (dùng lại `verify`).
- Chạy thật: một database SQLite mẫu qua một máy chủ MCP SQLite có sẵn; FDE đọc cấu trúc, đề xuất, duyệt, thấy trên sơ đồ.
