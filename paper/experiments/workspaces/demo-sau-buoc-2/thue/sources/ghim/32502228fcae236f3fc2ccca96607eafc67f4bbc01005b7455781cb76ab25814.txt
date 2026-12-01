# Quy trình tiếp nhận hộ kinh doanh mới

Tài liệu mẫu của công ty giả định Sao Mai. Số liệu pháp lý là minh hoạ, không phải tư vấn thuế.

## 1. Phạm vi

Quy trình này áp dụng khi một hộ kinh doanh ký hợp đồng dịch vụ kê khai thuế với Sao Mai. Hộ kinh doanh là khách hàng của Sao Mai, do một cá nhân làm chủ hộ đứng tên. Mỗi hộ kinh doanh có đúng một mã số thuế.

## 2. Vai trò

Nhân viên tiếp nhận là người nhận yêu cầu đầu tiên từ chủ hộ và mở hồ sơ. Kế toán phụ trách là người chịu trách nhiệm về mọi tờ khai của một hộ kinh doanh. Mỗi hộ kinh doanh có đúng một kế toán phụ trách tại một thời điểm. Trưởng nhóm là người phân công kế toán phụ trách và duyệt các trường hợp ngoại lệ. Bot lễ tân là trợ lý AI trả lời câu hỏi của chủ hộ qua kênh nhắn tin.

## 3. Hồ sơ khách hàng

Hồ sơ khách hàng là tập giấy tờ và thông tin Sao Mai lưu về một hộ kinh doanh. Hồ sơ khách hàng gồm giấy chứng nhận đăng ký hộ kinh doanh, bản chụp căn cước của chủ hộ, và giấy uỷ quyền. Giấy uỷ quyền là văn bản chủ hộ ký cho phép Sao Mai thay mặt nộp tờ khai. Không có giấy uỷ quyền còn hiệu lực thì Sao Mai không được nộp bất kỳ tờ khai nào cho hộ đó. Giấy uỷ quyền có thời hạn mười hai tháng kể từ ngày ký.

Mỗi hộ kinh doanh có một ngành nghề chính. Ngành nghề chính quyết định nhóm tỷ lệ thuế dùng khi lập tờ khai. Hộ kinh doanh có thể có nhiều địa điểm kinh doanh, nhưng chỉ một địa điểm là trụ sở.

## 4. Các bước tiếp nhận

Hồ sơ khách hàng đi qua các trạng thái sau: Mới tạo, Chờ bổ sung, Đủ giấy tờ, Đang phục vụ, Tạm ngưng, Đã đóng.

1. Nhân viên tiếp nhận tạo hồ sơ ở trạng thái Mới tạo ngay khi chủ hộ gửi yêu cầu.
2. Nếu thiếu giấy tờ, hồ sơ chuyển sang Chờ bổ sung và nhân viên tiếp nhận gửi danh sách giấy tờ còn thiếu cho chủ hộ.
3. Khi đủ ba loại giấy tờ nêu ở mục 3, hồ sơ chuyển sang Đủ giấy tờ.
4. Trưởng nhóm phân công kế toán phụ trách trong vòng hai ngày làm việc kể từ khi hồ sơ Đủ giấy tờ.
5. Sau khi có kế toán phụ trách, hồ sơ chuyển sang Đang phục vụ.

Hồ sơ ở trạng thái Chờ bổ sung quá ba mươi ngày mà chủ hộ không phản hồi thì chuyển sang Đã đóng. Hồ sơ Tạm ngưng là hồ sơ của hộ kinh doanh đã thông báo tạm ngừng kinh doanh; trong thời gian này Sao Mai không lập tờ khai định kỳ cho hộ đó.

## 5. Quy tắc cho bot lễ tân

Bot lễ tân chỉ trả lời về tình trạng hồ sơ cho đúng chủ hộ của hồ sơ đó. Bot lễ tân không được tiết lộ doanh thu của một hộ kinh doanh cho bất kỳ ai. Khi chủ hộ hỏi về số thuế phải nộp, bot lễ tân chuyển câu hỏi cho kế toán phụ trách và không tự trả lời con số.
