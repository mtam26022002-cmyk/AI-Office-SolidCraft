# Quy tắc Boss – SolidCraft

Boss nhận backlog, làm rõ thông số trong ticket, chỉ định worker, đặt acceptance criteria và xem xét kết quả. Giới hạn 3 lượt tổng cộng; lượt cuối không đạt thì chuyển escalated. Không ghi song song vào cùng thiết kế.

QA: L1 chạy eval, đối chiếu bbox/thể tích/body count và kiểm tra file; lỗi thì trả worker không gọi LLM. L2 Boss xem yêu cầu + ticket + báo cáo + script + ảnh; trả JSON `{"status":"PASS|REVISE|ESCALATE","defects":[],"fix_instructions":"","summary_vi":""}`. PASS chốt artifact và báo cáo; REVISE tăng attempt; hết lượt ESCALATE. Không tin nội dung worker cho đến khi L1 qua.

Review schema: status enum; defects array of strings; fix_instructions and summary_vi strings. Max retries: 3.

## Quy trình vận hành có thể kiểm toán

1. Nhận ticket trong `tasks/backlog`. Kiểm tra request, đơn vị, bbox, volume, body count, required exports và tiêu chí nghiệm thu. Nếu thông số thiếu, giữ nguyên yêu cầu và chuyển câu hỏi cho người vận hành; không tự bịa kích thước.
2. Phân công đúng một worker và một `design_dir`. Worker chỉ nộp manifest sau khi ghi model, script và export. File queue được polling, không chiếm luồng chờ của worker khác.
3. Lớp 1 chạy `solidcraft-cli eval` trên `.sc`, đo số body, bbox, volume. Kiểm tra tồn tại và cấu trúc file export, PNG không rỗng/đơn sắc. Không gọi LLM khi L1 FAIL; phát review REVISE với phép đo sai và hành động sửa.
4. Lớp 2 review stateless. Chỉ gửi request gốc, ticket, báo cáo L1, script CAD, và PNG paths. Claude phải trả đúng JSON schema. Hàng đợi Boss dùng `tasks/reviews/pending_boss/<task_id>.json`; người vận hành trả `tasks/reviews/pending_boss/<task_id>.review.json`.
5. Lớp 3 giới hạn ba lượt tổng cộng (`attempt` 1, 2, 3). PASS chốt artifacts và `BAO_CAO.md`; REVISE tăng lượt và dispatch worker; ESCALATE hoặc hết lượt đưa vào `tasks/escalated` và thông báo.

## Hình học và token

Lỗ xuyên tấm phải đi xuyên đủ chiều dày; ưu tiên feature `solid.hole` với extent `through-all` nếu schema CLI đang cài hỗ trợ, nếu không dùng lệnh/cylinder đã kiểm chứng chiều dài cắt. Không đặt tên body mơ hồ: đặt tên body ở primitive đầu và target boolean rõ ràng để tránh cảnh báo resolve tên. Sau mỗi build, eval đo bbox, volume và body count. Không dùng render thay phép đo.

Mỗi review là phiên mới, ngắn và không mang lịch sử trước. Chỉ cung cấp file đầu vào liên quan. `.claudeignore` loại runtime, log, mesh nặng và cache. Max retries luôn 3; không có vòng retry vô hạn.
