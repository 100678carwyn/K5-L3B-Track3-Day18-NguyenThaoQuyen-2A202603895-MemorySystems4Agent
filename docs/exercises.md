# Bài tập — Day18 Track3

## CP1: một hồ sơ thật và một lịch sử thật

Hoàn thiện các hàm TODO trong `lab/src/memory_store.py`. Bắt đầu bằng estimator và CRUD rồi mới nối extraction và compact. Tạo hai user khác nhau để kiểm tra việc ghi của người này không thay nội dung người kia. Khi sửa hồ sơ, cần phân biệt trường hợp chuỗi tìm có mặt và không có mặt.

Với compact, tạo nhiều message dài, dùng ngưỡng nhỏ và quan sát `context()`: phần recent phải còn đúng nội dung và thứ tự; summary không rỗng; counter tăng ở đúng thread. Giữ fact từ summary cũ khi nén lần tiếp theo. Chạy nhóm `cp1` để kiểm tra, nhưng vẫn cần tự đọc summary để xem nó có bỏ mất dữ kiện quan trọng không.

## CP2–CP3: hỏi lại sau khi đổi thread

Hoàn thiện hai agent. Dạy một tên hoặc nơi ở trong thread đầu, hỏi lại trong thread khác và tạo lại Advanced instance từ cùng `state_dir`. Baseline phải quên ở thread mới; Advanced phải đọc được hồ sơ đã ghi. Đừng chỉ kiểm tra hai instance đang dùng chung dict trên RAM.

Thử một user khác, một câu hỏi có chứa địa danh và một câu đính chính. Kiểm tra response không còn khẳng định fact đã hết hiệu lực. Dùng `python lab/tools/test_lab.py lab/tests/autograder -m "cp2 or cp3" -q`; khi fail, đối chiếu file hồ sơ với context và response.

## CP4–CP5: đo, phản biện và nộp bằng chứng

Hoàn thiện benchmark theo [giao thức](contracts.md); dùng đúng thứ tự conversation và thread recall mới riêng cho từng câu. Viết bốn test cá nhân vào các hàm đã có, sử dụng `tmp_path` để không phụ thuộc state của máy. Không dùng output có sẵn hoặc bảng ví dụ làm số liệu.

Chạy toàn bộ test, benchmark hai lần và điền báo cáo. Giải thích trường hợp Advanced tốn hơn ở hội thoại ngắn, sự khác biệt giữa token hội thoại và token prompt, cùng rủi ro summary/profile giữ sai fact. Các đề mục trong báo cáo và checklist [SUBMISSION](SUBMISSION.md) xác định sản phẩm cần nộp.
