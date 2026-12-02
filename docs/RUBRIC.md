# Rubric — Day18 Track3: Memory Systems for AI Agent

## Điểm bắt buộc · 100 điểm

Chấm từng tiêu chí dựa trên code, test chạy thật và báo cáo. Trong mỗi tiêu chí, chỉ ghi nhận hành vi có bằng chứng; phần chưa làm hoặc kết quả không tái hiện được nhận 0 ở phần tương ứng. Test cố định không thay việc đọc code hay vấn đáp.

| Mã | Checkpoint và tiêu chí | Điểm | Bằng chứng | Điều kiện và lỗi mất điểm |
|---|---|---:|---|---|
| C1 | CP1 — estimator dùng chung, ổn định | 5 | `memory_store.py`, test `cp1` | 0 cho chuỗi rỗng; chuỗi có nội dung cho số nguyên dương; không đổi cách đếm giữa agent |
| C2 | CP1 — CRUD hồ sơ và đường dẫn user | 10 | `UserProfileStore`, test CRUD/isolation/path | Đọc lại đúng, edit một lần; không ghi ra ngoài thư mục, không lẫn hai user |
| C3 | CP1 — compact có tác dụng | 15 | manager, summary, test trigger/recent/prompt-load | Giữ recent messages; summary có nội dung, kế thừa memory cũ; counter đúng theo thread; giảm prompt ở luồng dài |
| C4 | CP2 — Baseline và counter | 10 | `agent_baseline.py`, test `cp2` | Nhớ cùng thread, quên thread mới; không tạo `User.md`; token/prompt không bỏ lượt |
| C5 | CP3 — persistent recall | 15 | `agent_advanced.py`, test `cp3` | Đọc lại sau instance mới; prompt gồm profile, summary và recent; không chỉ lưu fact trong RAM |
| C6 | CP3 — correction, nhiễu, tách user | 10 | test correction/isolation, báo cáo | Fact mới thay fact cũ; không lưu câu hỏi, nơi đi họp hoặc câu đùa thành fact thật |
| C7 | CP4 — định nghĩa chỉ số | 10 | hàm scoring, bảng và công thức quality | Recall 0/0.5/1; quality trong 0–5; đủ 6 cột, dùng cùng estimator, ghi rõ phạm vi phép đo |
| C8 | CP4 — giao thức benchmark | 10 | runner, test spy, hai lần chạy benchmark | Cùng input; recall ngay sau từng conversation, mỗi câu một thread mới; tính cả recall, state sạch, không đọc expected vào agent |
| C9 | CP5 — test cá nhân | 5 | `lab/tests/student/test_agents.py`, log | Cả 4 test có assertion kiểm tra kết quả; không xóa/skip test hoặc chỉ `assert True` |
| C10 | CP5 — báo cáo và bằng chứng | 10 | `report/individual/MSSV_HoTen.md`, `lab/results/` | Đúng tên, hai bảng, trade-off ngắn/dài, memory growth, giới hạn heuristic, AI/nguồn; thiếu mục trừ phần tương ứng |
| | **Tổng bắt buộc** | **100** | | |

Correction và entity/fact cần thiết cho recall thuộc phần bắt buộc. Không cộng bonus lần nữa cho việc vừa đáp ứng C5/C6. Không tự suy từ số test pass ra điểm đầy đủ của một tiêu chí.

## Bonus riêng · tối đa +10 điểm

| Mã | Mở rộng | Tối đa | Bằng chứng cần có |
|---|---|---:|---|
| B1 | Confidence threshold có tác dụng | +3 | Case tin cậy thấp/cao; so trước/sau, không chỉ khai một biến config |
| B2 | Memory decay có kiểm soát | +3 | Test thời gian/tần suất xác định, giải thích tác động recall và nguy cơ quên fact còn đúng |
| B3 | Live mode | +4 | Code dùng provider config, log đã bỏ secret, so offline/live và nêu chi phí/rủi ro; không yêu cầu người chấm có API key để chạy core |

Ghi riêng `điểm bắt buộc/100` và `bonus/10`. Bonus chỉ ghi nhận tính năng chạy được, có phép đối chứng và giải thích; không bù một phần bắt buộc chưa hoàn thành. Cách quy đổi cuối cùng theo hệ thống điểm của lớp.

## Tính hợp lệ của bằng chứng

Log phải đến từ code đã nộp. Sao chép, làm thay hoặc bịa bằng chứng xử lý theo quy định lớp. Sửa file khóa hoặc `FROZEN.sha256` nhằm thay đổi phép kiểm/chấm bị 0 điểm toàn bài; coach đối chiếu bản đề tin cậy. Lỗi hạ tầng phải báo kèm cách tái hiện, không tự sửa test để né lỗi.
