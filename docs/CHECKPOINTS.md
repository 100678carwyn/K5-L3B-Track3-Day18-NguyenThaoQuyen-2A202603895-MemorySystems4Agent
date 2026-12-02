# Checkpoint — Day18 Track3: Memory Systems for AI Agent

Mỗi checkpoint kết thúc bằng một hành vi quan sát được và một lệnh kiểm tra. Làm theo thứ tự CP1 → CP5; giữ nguyên interface được cấp. [Hợp đồng](contracts.md) quy định những chi tiết mà test và benchmark cùng sử dụng.

## CP1 — Lưu hồ sơ và compact lịch sử · 30 điểm

- **Mục tiêu:** lưu được hồ sơ riêng từng user và nén lịch sử cũ mà vẫn giữ các message gần nhất.
- **Cần làm:** hoàn thiện `lab/src/memory_store.py`: estimator, CRUD hồ sơ, trích fact, summary và `CompactMemoryManager`. Chỉ giữ fact ổn định, xử lý correction và bỏ câu hỏi/nhiễu.
- **Sản phẩm:** `User.md` đọc/ghi/sửa được; context có `messages`, `summary`, `compactions`; hai thread không dùng chung lịch sử.
- **Cần hiểu:** persistent memory khác summary; giữ toàn bộ văn bản cũ trong summary không chứng minh giảm prompt load; đường dẫn user không được thoát khỏi thư mục profile.
- **Tự kiểm tra:** `python lab/tools/test_lab.py lab/tests/autograder -m cp1 -q`. Đọc từng assertion lỗi, rồi bổ sung ca kiểm tra riêng trong phần CP5.

## CP2 — Baseline nhớ trong thread · 10 điểm

- **Mục tiêu:** tạo đối chứng không có persistent memory.
- **Cần làm:** hoàn thiện `lab/src/agent_baseline.py`: `reply`, `_reply_offline`, hai bộ đếm token. Cùng thread được dùng lịch sử, thread mới không lấy fact cũ; không tạo hồ sơ.
- **Sản phẩm:** dict có `response` là chuỗi; cùng input offline và state ban đầu cho kết quả lặp lại được; counter tăng theo lượt.
- **Cần hiểu:** user ID không cho phép Baseline mang lịch sử từ thread cũ sang thread mới; token của lượt khác với tổng prompt phải xử lý.
- **Tự kiểm tra:** `python lab/tools/test_lab.py lab/tests/autograder -m cp2 -q`. Baseline phải quên ở thread mới nhưng nhớ ở thread đang dùng.

## CP3 — Advanced nhớ qua phiên và cập nhật fact · 25 điểm

- **Mục tiêu:** hồi đáp từ hồ sơ bền vững, kết hợp summary và recent messages, không lẫn người dùng.
- **Cần làm:** hoàn thiện `lab/src/agent_advanced.py`; trích fact → cập nhật hồ sơ → append user → đo prompt → sinh response → append assistant → cộng counter. Dùng các hàm CP1 thay vì tạo một kho nhớ riêng trong agent.
- **Sản phẩm:** tạo lại instance rồi hỏi ở thread mới vẫn nhớ; correction thay fact cũ; câu hỏi, chuyến công tác và câu đùa không ghi đè fact thật.
- **Cần hiểu:** một dict trên RAM chưa phải persistent memory; tên thread phải tách biệt giữa người dùng; câu trả lời liệt kê cả giá trị cũ và mới có thể làm đẹp recall nhưng sai ý nghĩa.
- **Tự kiểm tra:** `python lab/tools/test_lab.py lab/tests/autograder -m cp3 -q`. Đối chiếu response với file hồ sơ, không chỉ nhìn chuỗi mong đợi.

## CP4 — Đo hai agent trên cùng giao thức · 20 điểm

- **Mục tiêu:** tạo hai bảng benchmark có thể chạy lại và so sánh được.
- **Cần làm:** hoàn thiện `lab/src/benchmark.py`. Sau từng conversation, hỏi từng câu recall bằng một thread mới riêng; tính cả các lượt recall trong token. Dùng state tạm mới cho từng suite và từng lần chạy.
- **Sản phẩm:** Standard 10 conversation/101 lượt/14 câu recall; Stress 1 conversation/16 lượt/3 câu recall; mỗi bảng có 2 agent và 6 chỉ số. Không sửa dataset hoặc đưa đáp án kỳ vọng vào agent.
- **Cần hiểu:** token ước lượng không phải hóa đơn API; recall so khớp chuỗi không đánh giá đầy đủ tính đúng; cần so cùng input và cùng cách đếm.
- **Tự kiểm tra:** `python lab/tools/test_lab.py lab/tests/autograder -m cp4 -q`, rồi `python lab/src/benchmark.py` hai lần. Kết quả offline phải lặp lại với state sạch; giải thích chênh lệch prompt ở stress test.

## CP5 — Tự kiểm chứng và báo cáo · 15 điểm

- **Mục tiêu:** chứng minh kết quả từ chương trình và tự giải thích quyết định thiết kế.
- **Cần làm:** hoàn thiện `lab/tests/student/test_agents.py`; thêm case ngoài dataset nếu cần. Đổi tên và điền báo cáo cá nhân, lưu log theo [SUBMISSION](SUBMISSION.md).
- **Sản phẩm:** bốn test cốt lõi có assertion thật; log autograder, test cá nhân, benchmark; báo cáo có công thức quality, hai bảng, phân tích correction, compact và khai báo AI/nguồn.
- **Cần hiểu:** sửa test cố định hoặc checksum để làm xanh không tạo bằng chứng hợp lệ; test cá nhân cần bắt được hành vi sai, không chỉ gọi hàm.
- **Tự kiểm tra:** `python lab/tools/test_lab.py -q` và `python lab/tools/check_frozen.py`. Đối chiếu tổng điểm ở [RUBRIC](RUBRIC.md), sau đó push bài và tự nộp link LMS.
