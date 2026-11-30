# Thả repo vào, máy tự nhận diện và đề xuất ontology

Ngày: 2026-11-30. Trạng thái: chờ PO duyệt.

## Ý định

Hiện Studio chỉ nhận từng tệp `.md`, `.txt`, `.pdf`, `.docx` tải lên tay (`studio/sources.py`) và tệp cấu trúc dữ liệu
(`studio/cau_truc.py`). Tri thức nghiệp vụ của khách thường nằm cả trong một repo: kho tài liệu, mã nguồn (hệ thống VB6
cũ cần chuyển sang Java/.NET), hoặc lẫn cả hai. PO muốn thả nguyên repo vào; máy tự nhận ra đây là bài toán gì, đề xuất
cách trích xuất phù hợp, lọc tệp đáng đọc, rồi chạy Đề xuất ontology như hiện nay. Duyệt và chốt phiên bản giữ nguyên.

## Mục tiêu

- Nhận repo theo ba đường: tải `.zip`, dán link git, chỉ đường dẫn thư mục trên server.
- Quét repo, phân mỗi tệp vào một nhóm: tài liệu, code, cấu trúc dữ liệu, bỏ qua.
- Nhận diện loại bài toán và **đề xuất** cách trích xuất A, B hoặc C (kèm lý do bằng lời thường); người dùng đổi được.
- Che bí mật (mật khẩu, chuỗi kết nối, khoá) trong mọi tệp trước khi lưu và trước khi gửi model.
- Màn xem trước: số tệp mỗi nhóm, số ký tự, ước tính số lần gọi model; gỡ/thêm tệp; bấm một nút để lưu và chạy.
- Với code modernization: mọi mục ontology lần ngược được về đoạn code gốc (tệp, dòng).

## Không làm

- Không chạy, build hay biên dịch code của khách. Không đọc lịch sử git, nhánh khác, submodule.
- Không OCR (PDF scan vẫn báo lỗi như hiện nay).
- Không tự chạy định kỳ khi repo thay đổi; muốn cập nhật thì thả lại.

## Điều cấm (làm được mà vi phạm thì vẫn là hỏng)

- Gửi bất cứ nội dung nào của khách (kể cả danh sách tệp) tới model trước khi người dùng bấm.
- Gửi hoặc lưu bí mật chưa che.
- Đọc được tệp ngoài thư mục gốc cho phép (zip-slip, symlink, `..`).
- Token git hoặc đường dẫn chương trình nhập từ giao diện web.
- Đề xuất mới ghi đè mục người đã duyệt, sửa hay bỏ (giữ quy tắc hiện có).

## Ba đường vào

Mọi đường đều cho ra một thư mục tạm trên server; phần sau dùng chung.

| Đường | Ai dùng (chế độ server) | Cách làm |
|---|---|---|
| Tải `.zip` | vai trò `duyet` | Giải nén vào thư mục tạm. Chặn đường dẫn tuyệt đối, `..`, symlink. Giới hạn: zip ≤ 200 MB, giải nén ≤ 1 GB, ≤ 20.000 mục. |
| Link git | vai trò `duyet` | `git clone --depth 1` chỉ qua `https://`, **chỉ tới máy chủ khai trong `ONTO_REPO_SOURCES`** (PO duyệt); mặc định khi tệp không có: `github.com`, `gitlab.com`, không token (repo công khai). Máy chủ khác bị từ chối trước khi kết nối; không theo chuyển hướng sang máy chủ khác. Repo riêng: token khai trên server trong tệp `ONTO_REPO_SOURCES` (mặc định `<ONTO_DATA>/nguon-repo.json`), theo máy chủ git, chỉ ghi **tên** biến môi trường chứa token (giống `bien_moi_truong` của `nguon-du-lieu.json`). Token không bao giờ vào log, câu lỗi, hay URL hiện ra giao diện. Tắt hook, tắt LFS, không theo submodule. |
| Đường dẫn server | vai trò `quan_tri` | Chỉ trong thư mục gốc `ONTO_REPO_ROOT` (không đặt thì đường này tắt). Đường dẫn được resolve rồi kiểm phải nằm trong gốc; không theo symlink ra ngoài. Ở chế độ chạy trên máy (không phải server) vẫn cần `ONTO_REPO_ROOT`. |

Thư mục tạm bị xoá khi lưu xong, khi bấm huỷ, hoặc sau 10 phút không dùng (giống kết quả đọc cấu trúc chưa lưu).

## Quét và phân nhóm (luật, không gọi model)

- **Bỏ qua thư mục:** `.git`, `node_modules`, `bin`, `obj`, `dist`, `build`, `target`, `vendor`, `packages`, `.venv`,
  `__pycache__`, `.idea`, `.vs`.
- **Bỏ qua tệp:** nhị phân (có byte NUL trong 8 KB đầu), ảnh, tệp > 2 MB (code/văn bản), tệp sinh tự động (`*.min.js`,
  `*.Designer.cs`, `*.g.cs`, `*.lock`, `package-lock.json`, `*.frx`, `*.ctx`), tệp rỗng.
- **Tài liệu:** `.md`, `.txt`, `.pdf`, `.docx`, `.rst` → nguồn thường qua `sources.to_text`.
- **Cấu trúc dữ liệu:** `.sql`, `.csv` → `cau_truc` (đọc như tải tệp cấu trúc hiện nay; chỉ dòng tiêu đề CSV).
- **Code:** `.bas`, `.frm`, `.cls`, `.ctl`, `.vbp`, `.vb`, `.cs`, `.java`, `.py`, `.js`, `.ts`, `.go`, `.php`, `.cbl`,
  `.cob`, `.pas`, `.prg`; cấu hình nghiệp vụ `.ini`, `.config`, `.xml`, `.json`, `.yaml` dưới 256 KB.
- **Không rõ:** đuôi khác, còn là chữ → mặc định không lấy, nhưng hiện trong danh sách để người dùng tick thêm.
- Mã hoá chữ: thử UTF-8 (có/không BOM); không được thì đoán bằng thư viện dò mã (ví dụ `charset-normalizer`) trong
  các ứng viên `cp932` (Shift-JIS, VB6 Nhật), `cp1258`, `cp1252`. Màn xem trước hiện mã đã đoán và cho chọn lại một mã
  chung cho cả lần thả. Có test trên mẫu Shift-JIS thật.

## Che bí mật

Chạy trên mọi tệp được lấy, trước khi lưu. Đoạn bị che thay bằng `«ĐÃ CHE»`; bản lưu, bản gửi model và câu trích đều
dùng bản đã che. Luật (regex, phân biệt hoa thường không):

- Cặp khoá–giá trị có tên chứa `password`, `pwd`, `passwd`, `secret`, `token`, `apikey`, `api_key`, `mat_khau`:
  che giá trị.
- Chuỗi kết nối (`Provider=`, `Data Source=`, `Server=`... có `Password=`/`Pwd=`): che phần mật khẩu; URL dạng
  `scheme://user:pass@host`: che `pass`.
- Khoá dạng `-----BEGIN ... PRIVATE KEY-----`, tiền tố khoá phổ biến (`AKIA`, `ghp_`, `sk-`, `xox`).

Màn xem trước báo số chỗ đã che theo từng tệp (không hiện giá trị). Che dư chấp nhận được; che thiếu là lỗi.

## Nhận diện bài toán và đề xuất A/B/C (model đọc tài liệu trước; PO chọn)

Sau khi quét, màn xem trước có nút **Nhận diện bài toán**, ghi rõ "Một phần tài liệu (khoảng N ký tự, đã che bí mật) sẽ
được gửi tới <nhà cung cấp>". Bấm thì:

1. Máy chọn tài liệu chính: `README*` ở gốc trước, rồi tệp nhóm tài liệu theo độ sâu thư mục tăng dần (cùng độ sâu thì
   tệp lớn trước). Lấy phần đầu mỗi tệp (tối đa 4.000 ký tự/tệp) tới khi đủ khoảng 20.000 ký tự, đã che bí mật.
2. Gửi model (qua `models.chon()`) phần đó kèm số liệu đếm tệp (số tệp và % ký tự mỗi nhóm, các đuôi tệp hệ cũ có mặt).
   Model trả JSON `{"cach": "A"|"B"|"C", "bai_toan": "<tên bài toán ngắn>", "ly_do": "<1-2 câu>",
   "trich": "<câu trích nguyên văn từ tài liệu đã gửi>"}`.
3. Kiểm: `cach` phải là A/B/C; `trich` phải tìm thấy trong phần đã gửi (`sources.locate`), không thấy thì bỏ câu trích,
   vẫn giữ lý do nhưng ghi "không dẫn được câu trong tài liệu".
4. **Dự phòng:** repo không có tài liệu nào, model lỗi, hoặc JSON hỏng thì dùng luật đếm tệp dưới đây và ghi rõ "máy đoán
   theo số tệp vì <lý do>". Chưa bấm nút thì màn xem trước cũng hiện sẵn kết quả của luật này.

Luật đếm tệp (dự phòng), tính theo ký tự sau khi lấy:

| Dấu hiệu | Đề xuất |
|---|---|
| Có tệp dự án hệ cũ (`.vbp`, `.frm`, `.bas`, `.cls`, `.cbl`, `.cob`, `.prg`) **hoặc** code ≥ 50% ký tự | **C – Code modernization** |
| Tệp "không rõ" ≥ 30% số tệp chữ, **hoặc** tài liệu + code + cấu trúc nhận ra < 20 tệp trong repo > 200 tệp | **B – Để model chọn tệp** |
| Còn lại | **A – Lọc theo luật** |

Màn xem trước hiện: "Máy đoán đây là bài toán **X** vì ..." kèm câu trích (ví dụ "README ghi 'chuyển hệ thống bán hàng
VB6 sang .NET'"), hoặc lý do theo số tệp khi dùng dự phòng (ví dụ "có 212 tệp VB6, code chiếm 81% nội dung"). Người dùng đổi sang cách khác bằng một lựa chọn; đổi thì ước tính chi phí tính lại.

## Ba cách trích xuất

### A – Lọc theo luật

Lấy đúng nhóm tài liệu, cấu trúc, code theo phần quét. Code đi thẳng vào Đề xuất ontology như tài liệu, prompt thêm
khối `HUONG_DAN_CODE` (giống `HUONG_DAN_CAU_TRUC`): tên hàm/biến viết tắt đổi sang tên nghiệp vụ trong `name`, `quote`
giữ nguyên dòng code; điều kiện `If`/kiểm tra là luật; enum/hằng trạng thái là trạng thái.

### B – Model chọn tệp

Bấm nút thì máy gửi **chỉ cây đường dẫn và kích thước** (không nội dung) cho model, xin danh sách tệp có tri thức nghiệp
vụ. Kết quả lọc lại: chỉ giữ đường dẫn có thật trong cây và không thuộc nhóm bỏ qua. Danh sách hiện lên để người dùng xem
trước khi lưu; sau đó trích như A. Nút ghi rõ: "Danh sách tên tệp sẽ được gửi tới <nhà cung cấp>". Nếu model lỗi thì giữ
danh sách của A và báo.

### C – Code modernization (hai bước, kiểm ở cả hai)

Tài liệu và cấu trúc trong repo vẫn đi như A. Riêng code:

1. **Code → mô tả nghiệp vụ.** Mỗi tệp code (chia khối 60.000 ký tự nếu dài) gửi model với prompt riêng, trả JSON
   `{"mo_ta": [{"text": "<mô tả bằng lời thường>", "code": "<đoạn code nguyên văn, 8–400 ký tự>"}]}`. Studio dò
   `code` trong tệp (dùng `sources.locate`, đã chuẩn hoá khoảng trắng). Không thấy thì bỏ đoạn mô tả đó và ghi vào danh
   sách bị loại (như mục bị loại hiện có). Kết quả lưu thành nguồn `<tên tệp>.mo-ta` với bản chữ là các đoạn mô tả, mỗi
   đoạn một khối; `.meta.json` của nó giữ cho mỗi đoạn: tệp code, dòng đầu, dòng cuối, đoạn code.
2. **Mô tả → ontology.** Chạy Đề xuất ontology trên các nguồn `.mo-ta` như tài liệu thường; chống bịa như cũ (câu trích
   phải có trong bản mô tả). Khi lưu mục, máy tìm đoạn mô tả chứa câu trích và gắn vào mục trường `code_ref`
   `{file, line_start, line_end, snippet}`.
3. **Duyệt:** mục có `code_ref` hiện thêm đoạn code gốc, tên tệp và số dòng dưới câu trích.

Bản code gốc (đã che) cũng lưu làm nguồn để xem và để dò dòng, với `.meta.json` ghi `vai_tro: "code_goc"`.
`extract.propose`, kể cả khi bấm nút Đề xuất thường với `names=None`, không bao giờ gửi nguồn `code_goc`; thay vào đó,
với mỗi nguồn `code_goc` chưa có `.mo-ta` hoặc đã đổi nội dung (so mã băm), job chạy bước 1 trước rồi mới bước 2.
"Chỉ lưu" không gọi model (không chạy bước 1). `approved.yaml` và bản chốt mang theo `code_ref`.

## Màn xem trước và lưu

Trong tab Tài liệu, khu mới **Thả repo** cạnh **Cấu trúc dữ liệu**:

```
Thả repo  [Tải .zip]  [Link git ____ ]  [Đường dẫn server ____ ] (chỉ quản trị)
─────────────────────────────────────────────
[Nhận diện bài toán] (gửi ~18.000 ký tự tài liệu đã che tới Claude API)
Máy đoán: Code modernization (C) — README ghi "chuyển hệ thống bán hàng VB6 sang .NET"   [Đổi ▾]
Tài liệu 14 tệp · Cấu trúc 3 tệp · Code 212 tệp · Bỏ qua 1.034 · Không rõ 27
Đã che 9 chỗ bí mật ở 4 tệp
Ước tính: 2,1 triệu ký tự, khoảng 70 lần gọi model (Claude API)
[danh sách tệp theo nhóm, tick để gỡ/thêm]
[Lưu vào bộ và Đề xuất]   [Chỉ lưu]   [Huỷ]
```

- Nguồn từ repo chỉ lưu **bản chữ đã che** (`<tên>.txt`) cùng `.meta.json` ghi `tu_repo`, đường dẫn gốc trong repo và
  số chỗ đã che; không lưu bytes gốc (kể cả `.pdf`, `.docx`). `sources.listing` nhận nguồn có `.meta.json` `tu_repo`
  dù không có tệp gốc. Thư mục tạm chứa bản chưa che được phép tồn tại tối đa 10 phút, quyền `0700`, xoá cả khi lỗi.
- Nguồn lưu với tên có tiền tố repo và đường dẫn (`<repo>__thu-muc__tep.bas`, qua `safe_name`, cắt đuôi nếu dài, thêm
  mã băm ngắn khi trùng). Thả lại cùng tên repo thì thay các nguồn có tiền tố đó; mục đã duyệt không bị đụng.
- **Thả lại repo đã có (PO duyệt):** mục `de_xuat` (chờ duyệt) mà nguồn không còn thì tự xoá. Mục đã duyệt/sửa giữ
  nguyên cả câu trích và `code_ref` lúc duyệt, nhưng nếu nguồn của nó mất hoặc câu trích/đoạn code không còn tìm thấy
  thì gắn cờ `nguon_da_doi` và hiện nhãn "Nguồn đã đổi" trên giao diện duyệt; cờ mất khi người duyệt mở lại và duyệt lại.
  Mục bỏ (`bo`) không đụng tới.
- Ước tính > 100 lần gọi thì nút chạy hỏi xác nhận lần hai.
- Chạy nền qua `jobs` như hiện nay; tiến độ báo theo bước (C có hai bước).

## Ràng buộc

- Theo kiến trúc hiện có: FastAPI `studio/app.py`, mỗi route mới thêm một dòng vào `auth.QUYEN`; lưu bằng
  `config.atomic_write`; model gọi qua `models.chon()` (claude CLI, Anthropic, DeepSeek).
- README cập nhật: ba đường vào, `ONTO_REPO_ROOT`, `ONTO_REPO_SOURCES`, việc che bí mật, việc code gửi tới nhà cung cấp.

## Các cách đã cân nhắc

- **A – Lọc theo luật:** rẻ, đoán trước được, không gửi gì trước khi bấm. Có thể lọc sót với repo đặt tên lạ.
- **B – Model chọn tệp:** khéo hơn với repo lạ; tốn thêm một lần gọi và gửi danh sách tên tệp ra ngoài.
- **C – Tóm code thành mô tả rồi trích:** model hiểu code hệ cũ tốt hơn và người duyệt đọc lời thường; bản thuần thì mất
  chống bịa, nên thêm bước kiểm đoạn code ở bước 1 và `code_ref` để lần ngược.

PO chọn: tuỳ bài toán. Code modernization dùng C; bài toán khác dùng A, có B làm tuỳ chọn. PO yêu cầu thêm bước máy tự
nhận diện bài toán và đề xuất A/B/C, bằng cách cho model đọc tài liệu trong repo trước (không chỉ đếm đuôi tệp).

## Quyết định của Claude (PO kiểm khi đọc)

- Nhận diện bài toán: model đọc tài liệu trước khi bấm nút (PO chọn). Cách chọn tài liệu chính, 4.000 ký tự/tệp và
  việc kiểm câu trích là quyết định của Claude. Luật đếm tệp chỉ làm dự phòng; ngưỡng 50%/30% là điểm khởi đầu.
- Che bí mật bằng regex trước khi lưu; câu trích dùng bản đã che.
- Giới hạn zip 200 MB / 1 GB / 20.000 mục; tệp > 2 MB bỏ qua; xác nhận lần hai khi > 100 lần gọi.
- Đường dẫn server chỉ cho quản trị viên và chỉ trong `ONTO_REPO_ROOT`.
- Token git khai theo máy chủ git trong tệp cấu hình server, chỉ ghi tên biến môi trường.
- Mã hoá: dò thêm `cp932` cho repo VB6 Nhật, cho chọn lại trên màn xem trước.
- Ở cách C, code gốc là nguồn `code_goc`, không bao giờ vào bước Đề xuất trực tiếp; nút Đề xuất tự chạy bước 1 khi cần;
  "Chỉ lưu" không gọi model.
- Nguồn từ repo chỉ giữ bản chữ đã che, không giữ tệp gốc.

## Để lại cho người làm

- Danh sách đuôi và thư mục bỏ qua cụ thể, có thể chỉnh sau.
- Prompt bước 1 của C và `HUONG_DAN_CODE`.
- Cách hiện `code_ref` trên giao diện duyệt và trong YAML.
- Thứ tự chia task.
