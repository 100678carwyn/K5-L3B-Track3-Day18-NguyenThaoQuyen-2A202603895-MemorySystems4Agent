# Hợp đồng và phép đo — Day18 Track3

## Interface nào cần giữ?

Giữ tên lớp, hàm, chữ ký trong scaffold và field `LabConfig`. Có thể thêm helper trong module được phép sửa. Hai agent nhận `(config, force_offline)` và `reply(user_id, thread_id, message)` trả dict có `response` là chuỗi. Counter trả số nguyên không âm; thread chưa có lượt trả 0. Với cùng input và state ban đầu, offline phải xác định và không gọi mạng.

`UserProfileStore` ánh xạ mỗi user tới một `User.md` riêng dưới `root_dir`. Được từ chối ID không an toàn bằng `ValueError` hoặc chuẩn hóa mà vẫn tránh ghi thoát root. Không để hai user hợp lệ khác nhau dùng chung file. `edit_text` thay đúng một lần xuất hiện, trả bool; không thấy chuỗi tìm thì trả False. Đọc user chưa có file trả chuỗi rỗng hoặc hồ sơ mặc định không có fact.

`extract_profile_updates` trả dict chuỗi → chuỗi. `PROFILE_FIELDS` là gợi ý; có thể giữ ghi chú nguyên văn thay vì schema cứng, miễn recall/correction đúng. Không lưu câu hỏi thành fact. Nhiễu như nơi đi họp hoặc câu đùa không được thay nơi ở/nghề thật.

## Compact phải bảo toàn gì?

`context(thread_id)` trả dict gồm `messages` (list dict `role`, `content`), `summary` (str), `compactions` (int). `append` giữ tối đa phần recent theo `keep_messages` khi compact; phần tin nhắn cũ chuyển vào summary, giữ thông tin summary trước đó. Chỉ tăng counter khi thực sự có phần lịch sử cũ được nén; thread khác không dùng chung counter hay message.

`threshold_tokens` là ngưỡng kích hoạt, không phải trần token tuyệt đối khi một message quá dài hoặc phần recent đã vượt ngưỡng. Đo context bằng cùng estimator, tính cả summary. Sau compact cần giữ chính xác các message recent; summary phải ngắn hơn phần lịch sử thay thế trong thử nghiệm dài và vẫn giữ các fact cần truy xuất. Việc cắt bỏ toàn bộ lịch sử để giảm token sẽ không đủ điểm về tính đúng.

## Sáu chỉ số được tính ra sao?

| Chỉ số | Phạm vi bắt buộc |
|---|---|
| Agent tokens only | Tổng ước lượng user + assistant của tất cả lượt, gồm cả lượt recall; không cộng phần lịch sử lặp lại |
| Prompt tokens processed | Tổng context thực sự dùng ở mọi lượt: system nếu có, profile, summary, lịch sử/recent và user hiện tại đúng một lần |
| Cross-session recall | Trung bình điểm từng câu recall: đủ tất cả chuỗi kỳ vọng = 1, một phần = 0.5, không có = 0; expected rỗng = 0 |
| Response quality | Heuristic do học viên định nghĩa, trong 0–5; ghi công thức và giới hạn, không gọi đây là đánh giá ngữ nghĩa của model thật |
| Memory growth (bytes) | Tổng kích thước profile của các user trong suite sau trừ trước; Baseline = 0 |
| Compactions | Tổng số lần compact ở các thread của suite, gồm cả thread recall |

Recall chuẩn hóa Unicode NFC và `casefold()` trước khi so khớp. Một response có chuỗi đúng vẫn có thể chứa fact cũ sai; vì vậy test correction kiểm tra cả giá trị không được xuất hiện. Không cho agent đọc `expected_contains`; chỉ hàm chấm mới dùng danh sách đó.

## Giao thức benchmark thống nhất

1. Khởi tạo agent mới và thư mục state tạm mới cho từng suite. Baseline và Advanced nhận cùng conversations theo cùng thứ tự.
2. Nạp các `turns` của một conversation vào training thread riêng. Ngay sau conversation đó, hỏi các câu recall; mỗi câu dùng một thread mới chưa có message nào.
3. Cộng token/prompt/compact của toàn bộ training và recall threads. Lấy memory growth cho toàn bộ user trong suite.
4. Tiếp tục conversation kế tiếp, cho phép cùng user tiếp tục dùng hồ sơ đã học trong suite. Không xóa hồ sơ giữa các conversation của cùng suite.
5. In Standard và Stress, mỗi bảng gồm Baseline/Advanced và đủ sáu chỉ số. State tạm tự dọn khi xong; lần chạy sau bắt đầu sạch.

Hai dataset phải giữ nguyên byte của bản đề. Standard có 10 conversation, 101 lượt và 14 câu recall; Stress có 1 conversation, 16 lượt và 3 câu recall. User của hai suite khác nhau nhưng vẫn phải tạo state riêng để kết quả không lệ thuộc cách chạy.
