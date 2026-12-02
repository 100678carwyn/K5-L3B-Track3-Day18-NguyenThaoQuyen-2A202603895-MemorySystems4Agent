# Hướng dẫn thực hành — Day18 Track3

## Chuẩn bị một lần, chạy core offline

Mục tiêu bước này là tách lỗi môi trường khỏi phần code bạn chưa viết. Repo cung cấp helper, dataset và test cố định; các hàm TODO là bài làm của bạn. Dùng Python 3.11 trở lên, tạo `.venv` và kích hoạt theo lệnh trong README. Cài `lab/config/requirements.txt`, không cài bộ live hay thư viện trong ví dụ để làm phần bắt buộc.

### Dấu hiệu môi trường đã sẵn sàng là gì?

Chạy `python lab/tools/check_frozen.py`, sau đó `python lab/tools/test_lab.py --smoke -q`. Checker phải khớp toàn bộ file khóa; smoke phải pass. Nếu gặp lỗi import pytest, kiểm tra bạn đang dùng đúng Python của môi trường vừa cài. Nếu PowerShell chặn activate, có thể gọi trực tiếp `.venv\Scripts\python.exe` thay cho `python`, không cần thay chính sách toàn máy.

Sau đó chạy thử `python lab/src/benchmark.py`. Ở starter chưa làm, lệnh dừng ở `NotImplementedError`; toàn bộ test cũng có thể fail ở TODO. Smoke xanh chỉ xác nhận đề và môi trường, còn các nhóm `cp1` đến `cp4` xác nhận hành vi bài làm. Đọc [contracts](contracts.md) trước khi viết để tránh làm sai kiểu dữ liệu hoặc phạm vi đếm token.

## CP1: biến hồ sơ và summary thành hai lớp nhớ riêng

Persistent memory là file giữ fact qua lần tạo agent mới. Compact memory là phần tóm tắt lịch sử trong một thread để giảm lượng ngữ cảnh lặp lại. Hai lớp phục vụ việc khác nhau: một file hồ sơ không thay việc giữ message gần nhất, còn summary trên RAM không tự tạo khả năng nhớ bền vững. Bắt đầu bằng CRUD để các bước tiếp theo có chỗ ghi và đọc được kiểm chứng.

### Làm sao biết compact đang nén thật?

Viết estimator ổn định và dùng chung ở hai agent. Trong `UserProfileStore`, xử lý trường hợp chưa có file, tạo thư mục cha khi ghi và bảo vệ đường dẫn user. Hàm edit chỉ thay lần xuất hiện đầu; test cả chuỗi không tìm thấy. Không dùng chung một file cho mọi user, kể cả khi dữ liệu mẫu chỉ có một user trong từng suite.

Tiếp theo, trích fact từ lời khẳng định. Bỏ câu hỏi; phân biệt nơi ở với địa điểm đi họp, nghề thật với câu đùa. Khi có correction, hồ sơ phải phản ánh fact mới. Có thể lưu ghi chú hoặc field có cấu trúc; lựa chọn nào cũng phải đáp ứng cùng hành vi recall và cập nhật. Helper `vi_text.py` hỗ trợ chuẩn hóa/tách câu/tìm địa danh, không quyết định thay bạn địa danh nào là nơi ở.

Cuối cùng triển khai manager: append message, đo lịch sử, tách phần recent và nén phần cũ khi vượt ngưỡng. Kế thừa thông tin từ summary trước đó; đừng tóm tắt lại chỉ phần message vừa loại rồi làm mất mọi fact cũ. Ngưỡng là điều kiện kích hoạt, không bảo đảm một message đơn lẻ luôn vừa ngân sách.

Chạy `python lab/tools/test_lab.py lab/tests/autograder -m cp1 -q`. Quan sát đồng thời message, summary và counter. Nếu token giảm chỉ vì xóa mọi nội dung thì bạn chưa chứng minh bảo toàn memory. Khi CRUD và compact độc lập hoạt động, CP2/CP3 mới có thể dùng chúng mà không phải đoán lỗi nằm ở đâu.

## CP2–CP3: dựng đối chứng và nhớ lại qua instance mới

Baseline giữ message theo thread và không có persistent memory. Nó phải trả lời được thông tin đã nói trong thread hiện tại, nhưng không mang fact sang thread mới dù vẫn cùng user. Nếu Baseline quên cả trong thread cũ, phép so sánh với Advanced mất ý nghĩa. Nếu Baseline đọc hồ sơ từ Advanced, bạn cũng không còn hai hệ thống với phạm vi nhớ khác nhau.

### Advanced phải đọc những gì trước khi trả lời?

Hoàn thiện Baseline trước, cập nhật token của user và assistant sau mỗi lượt, đồng thời đo prompt theo lịch sử thực sự dùng ở lượt đó. Response phải nằm trong dict theo interface; counter chưa có thread trả 0. Dùng offline xác định để cùng dữ liệu và state đầu cho kết quả lặp lại được.

Advanced dùng CP1 theo thứ tự: extraction, ghi hồ sơ, append user, tính prompt, sinh response, append assistant và cộng counter. Prompt phải tính profile, summary, recent và message hiện tại đúng một lần. Không cộng cả message hiện tại riêng lần nữa nếu nó đã ở recent. Response offline dùng hồ sơ cho câu hỏi recall, không đọc đáp án benchmark.

Tạo instance mới từ cùng state rồi hỏi trong thread mới để kiểm tra tính bền vững. Thêm user khác để tìm lỗi lẫn hồ sơ. Dùng một câu đính chính và một câu hỏi chứa địa danh cũ để xem câu hỏi có vô tình ghi đè hồ sơ không. Chỉ tìm thấy chuỗi mới trong response chưa đủ: response liệt kê cả nơi cũ lẫn nơi mới vẫn có thể được điểm recall chuỗi nhưng sai ý nghĩa.

Chạy `python lab/tools/test_lab.py lab/tests/autograder -m "cp2 or cp3" -q`. Khi lỗi, lần theo file hồ sơ, context rồi response. Kiểm tra token theo từng lượt thay vì đoán từ bảng tổng cuối; các sai số bỏ lượt hoặc đếm đôi thường khó thấy nếu chỉ nhìn một con số.

## CP4: đọc bảng benchmark mà không nhầm token với chất lượng

Hai agent nhận cùng input và cùng thứ tự hội thoại. Sau từng conversation, hỏi recall ngay tại thời điểm đó, mỗi câu một thread mới riêng. Hồ sơ Advanced được giữ qua các conversation trong cùng suite, còn state của lần chạy hoặc suite khác phải độc lập. Nếu dùng lại `state/` đã học, kết quả có thể tốt lên dù code không thay đổi.

### Sáu cột phản ánh những gì?

Hoàn thiện scoring và runner trong `benchmark.py`. Recall chuẩn hóa NFC/casefold rồi chấm 0/0.5/1; quality trong 0–5 do bạn định nghĩa và phải mô tả công thức. Hai cột token đều dùng cùng estimator. Token hội thoại cộng user/assistant một lần; prompt cộng lại toàn bộ context thực sự dùng ở từng lượt, vì lịch sử có thể được xử lý nhiều lần. Cộng cả lượt recall ở mọi counter của suite.

Sử dụng `TemporaryDirectory` và config thay `state_dir` cho từng suite để chạy lại không có hồ sơ thừa. Không xóa thư mục runtime thật của người dùng để làm sạch benchmark. `expected_contains` chỉ đi vào hàm chấm, không đi vào agent. Thống kê memory growth cho tất cả user và compaction cho tất cả training/recall thread.

Chạy nhóm `cp4`, sau đó `python lab/src/benchmark.py` hai lần. Cần có Standard 10 conversation/101 lượt/14 câu recall và Stress 1 conversation/16 lượt/3 câu recall, hai agent và đủ 6 chỉ số. Đối chiếu hai lần chạy và giải thích chênh lệch ngắn/dài trong báo cáo. Không có một bảng số cố định cho mọi thiết kế vì response và heuristic là phần bạn triển khai.

Offline trong bài là mô phỏng xác định để kiểm chứng memory, không phải phép đo chất lượng một LLM thật hoặc chi phí hóa đơn. Test prompt-load cho thấy nén có giảm lượng context; nó không tự chứng minh summary giữ đủ mọi nội dung. Đọc thêm response, hồ sơ và ca correction để đánh giá phần còn lại.

## CP5: gắn code, log và báo cáo với nhau

Hoàn thiện bốn test trong `lab/tests/student/test_agents.py`. Dùng `tmp_path` để mỗi test tự tạo state, ép offline và giảm ngưỡng compact khi cần. Một assertion phải kiểm tra kết quả quan sát được: nội dung file sau edit, recent messages sau compact, response ở thread mới, hoặc tổng prompt ở luồng dài. Chỉ gọi hàm rồi coi không lỗi là pass sẽ bỏ sót nhiều hành vi sai.

Đổi tên báo cáo theo MSSV/họ tên và điền các mục bằng kết quả của bạn. Lưu log bằng lệnh trong [SUBMISSION](SUBMISSION.md), kiểm tra mã thoát rồi chạy checker lần cuối. Khi dùng pipe để lưu log, giữ mã lỗi Python; không để lệnh ghi log che test fail.

Nêu rõ công thức quality, cách cộng token, phép đối chứng compact và phần chưa làm được. Khai báo công cụ AI/nguồn đã tham khảo, cùng cách bạn kiểm chứng. Nếu làm bonus, tách log và điểm tự đánh giá khỏi phần bắt buộc, bỏ secret trước khi push. Cuối cùng tự nộp link repo cá nhân trên LMS và giữ commit nộp bài làm mốc để TA tái hiện kết quả.
