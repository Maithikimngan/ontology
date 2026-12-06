# Máy đề xuất, người quyết định: Ontology Studio dựng "bản đồ nghiệp vụ" cho AI agent như thế nào

AI agent trả lời sai về nghiệp vụ thường vì nó không biết nghiệp vụ của bạn, hiếm khi vì model kém. Nó không biết "hồ
sơ" ở công ty bạn gồm những gì, ai được duyệt, bước nào đi sau bước nào, luật nào không được phá. Những điều đó nằm rải
trong tài liệu quy trình, trong đầu người làm lâu năm, và trong tên bảng, tên cột của hệ thống cũ.

Ontology là cách ghi những điều đó thành một danh sách có cấu trúc: các đối tượng, thuộc tính, quan hệ, trạng thái, luật
nội bộ và quy định pháp luật. Viết danh sách này bằng tay rất tốn công. Để LLM viết thì nhanh, nhưng một mục bịa trong
ontology sẽ thành một câu trả lời sai mà agent nói ra rất tự tin.

Ontology Studio là một công cụ có mã nguồn công khai trên GitHub, chọn đường giữa: máy đề xuất, người quyết định, và mã đứng ở giữa để chặn
những gì kiểm được bằng mã.

## Bốn luật

**1. Mục nào cũng phải có câu trích.** Khi đề xuất một mục, model phải chép nguyên văn một câu trong tài liệu làm căn cứ.
Studio tìm câu đó trong tài liệu bằng so khớp chuỗi. Không thấy thì mục bị loại, và bạn xem được danh sách mục bị loại
kèm lý do. Việc này do mã làm, không phụ thuộc model có "nghe lời" hay không, và không tốn thêm lần gọi model nào.

**2. Máy không ghi đè quyết định của người.** Mỗi mục qua được bước trên vào hàng chờ. Người duyệt đồng ý, sửa, hoặc bỏ.
Chạy đề xuất lại bao nhiêu lần, mục bạn đã duyệt, đã sửa hay đã bỏ vẫn giữ nguyên. Với mục mà các tài liệu nói khác nhau,
khi bấm đồng ý, Studio bắt bạn ghi căn cứ trước.

**3. Agent chỉ đọc bản đã chốt.** Khi duyệt xong một đợt, bạn chốt thành bản `v1`, `v2`... Agent đọc ontology qua một máy
chủ MCP, và máy chủ này chỉ trả các bản đã chốt. Mục đang duyệt dở không lọt ra đường này. Khi ontology không có câu trả lời, agent nhận câu "Chưa có trong ontology bản vN", không nhận một câu đoán. Lưu ý: Studio còn ghi tệp `approved.yaml` gồm cả mục đã duyệt nhưng chưa chốt; đừng cho agent đọc tệp đó nếu bạn cần bước chốt.

**4. Câu agent hỏi trượt quay về người duyệt.** Studio ghi lại những từ khoá agent tìm mà không ra, và hiện chúng trên
màn hình của bộ. Đó là danh sách việc cần bổ sung, do chính agent chỉ ra.

## Đi một vòng

Giả sử bạn đang làm một bot hỗ trợ thủ tục thuế cho hộ kinh doanh.

Bạn tạo một bộ, tải lên tài liệu quy trình, bấm "Đề xuất ontology" và chờ vài phút. Studio trả về một hàng chờ: thực thể
"Hồ sơ", luật "Bot không tự nộp tờ khai", vài quan hệ. Mỗi mục hiện câu trích kèm tên tệp và số dòng, để bạn mở tài liệu đối chiếu. Một số mục bị loại vì model "trích" một câu không có trong tài liệu.

Bạn duyệt: đồng ý mục đúng, sửa định nghĩa mục gần đúng, bỏ mục thừa. Xong thì chốt `v1`.

Bạn đăng ký máy chủ MCP của Studio với agent bằng một lệnh. Từ đó agent tra ontology bằng bốn công cụ: liệt kê bộ, tìm
theo từ khoá, xem một mục kèm nguồn, xem các quan hệ của một mục. Khi khách hỏi một điều ontology chưa có, agent biết là
chưa có. Tuần sau bạn mở Studio, thấy những từ khoá bị trượt, bổ sung tài liệu, duyệt, chốt `v2`.

## Khi tri thức nằm trong database cũ

Nhiều hệ thống cũ, ví dụ viết bằng VB6, không có tài liệu. Tri thức nghiệp vụ nằm trong tên bảng và tên cột. Studio đọc
được cấu trúc đó từ tệp `.sql`, `.csv`, `.json`, hoặc từ database đang chạy.

Phần này được thiết kế để không chạm dữ liệu của khách. Studio chỉ lấy tên bảng, tên cột, kiểu, khoá và chú thích. Với
database đang chạy, nó gửi đúng hai câu truy vấn cố định tới bảng hệ thống, và giao diện không có chỗ nào để gõ SQL. README
hướng dẫn cấp cho Studio một tài khoản database chỉ đọc được metadata.

## Những gì Studio chưa làm được

- **Câu trích có thật chưa chắc mục đã đúng.** Model có thể chép đúng câu mà hiểu sai ý. Mã không bắt được lỗi này;
  người duyệt phải bắt. Vì vậy bước duyệt là bắt buộc.
- **Người duyệt mới sửa được tên và định nghĩa.** Chưa thêm mục bằng tay, chưa gộp hai mục trùng nghĩa. Sửa xong thì mục được tính là đã duyệt, kể cả mục mà các tài liệu nói khác nhau.
- **Câu trích chỉ được kiểm lúc đề xuất.** Bạn tải lại hay xoá tài liệu sau đó thì các mục cũ không được kiểm lại.
- **Đầu ra là YAML riêng**; bản chốt tải được thêm dạng SKOS và OWL tối thiểu (lớp, thuộc tính, domain/range), không có tiên đề.
- **Chạy một tiến trình**, hợp cho một nhóm nhỏ.
- **Chưa có số đo.** Chưa ai đo Studio chặn được bao nhiêu mục bịa, hay agent dùng nó thì sai ít hơn bao nhiêu so với
  RAG thông thường. Đó là việc tiếp theo.

## So với việc nhờ thẳng Claude Code viết ontology

Đưa tài liệu cho một coding agent và bảo nó viết tệp YAML thì nhanh hơn để bắt đầu, và linh hoạt hơn về định dạng. Khác
biệt nằm ở chỗ ai giữ luật. Với coding agent, "nhớ trích nguồn" và "đừng ghi đè mục tôi đã sửa" là lời dặn. Với Studio,
đó là mã có test. Và người duyệt là người nghiệp vụ dùng trình duyệt, không cần terminal hay git.

Hai cách dùng chung được: thử cấu trúc và prompt bằng coding agent, rồi dùng Studio để đề xuất, duyệt và chốt bản giao
cho agent trong sản phẩm.

## Chạy thử

```bash
git clone https://github.com/Maithikimngan/ontology
cd ontology
uv sync
scripts/run.sh   # mở http://127.0.0.1:8030
```

Mặc định Studio gọi `claude -p` bằng gói Claude đang đăng nhập trên máy. Muốn dùng Claude API, DeepSeek hay một model tự
host thì đổi bằng biến môi trường, xem README. Lưu ý: tài liệu được gửi nguyên văn tới nhà cung cấp model bạn chọn, nên
đừng đưa dữ liệu cá nhân của khách vào.
