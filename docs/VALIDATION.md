# Kiểm tra bản đề — Day18 Track3

## Môi trường và phạm vi

Kiểm tra local ngày 02/12/2026 trên Windows, Python 3.11 trong một venv mới chỉ cài bộ offline: pytest 8.4.2, python-dotenv 1.0.1, tabulate 0.9.0. `pip check` không báo dependency lỗi; không cài SDK live, không dùng API key hoặc dịch vụ ngoài.

Kiểm tra starter và kiểm tra bài hoàn thiện được tách riêng. Repo phát hành vẫn chứa TODO cho học viên; bản triển khai kiểm chứng chỉ được dùng trong thư mục tạm, không đưa lời giải vào repo. Không dùng kết quả bên dưới làm log nộp bài của học viên.

## Kết quả kiểm tra

- **Hạ tầng starter:** 20 test pass; kiểm tra helper tiếng Việt, đường dẫn config, dataset, rubric 100 điểm + bonus 10 riêng, link nội bộ, tài nguyên HTML và checker.
- **Starter chưa làm:** toàn suite có 31 test fail tại `NotImplementedError` và 20 test hạ tầng pass. Benchmark dừng tại TODO như hướng dẫn. Các lỗi này là phần việc còn dành cho học viên.
- **Bản kiểm chứng hoàn thiện:** 51 test pass, gồm 27 trường hợp autograder, 4 test cá nhân hoàn thiện trong bản tạm và 20 kiểm tra hạ tầng.
- **Benchmark:** chạy cả Standard và Stress hai lần trên state sạch; hai output giống nhau. Lượt recall dùng thread riêng và được cộng vào counter theo hợp đồng.
- **Kiểm tra test có bắt lỗi:** cả bốn biến thể cố ý sai đều bị test từ chối: dùng chung thread Baseline; không đọc hồ sơ đã lưu; làm mất summary cũ khi compact nhiều lần; hỏi recall trong training thread.
- **Độc lập thư mục:** smoke chạy được từ cwd khác; toàn bộ 51 test của bản kiểm chứng pass trong thư mục `exercise` không có repo anh em, kể cả khi mẫu báo cáo đã đổi tên.
- **Dữ liệu:** hai JSON đầu vào giữ nguyên từng byte so với repo gốc; Git dùng `-text` cho hai file này. Các TODO vẫn có mặt trong code phát hành.
- **FROZEN:** manifest khớp toàn bộ tập file khóa; các ca sửa, xóa file, bỏ dòng, thêm dòng trùng, đường dẫn không an toàn và manifest sai định dạng đều bị phát hiện.

Log ngắn: [hạ tầng starter](validation/smoke.txt), [bản kiểm chứng hoàn thiện](validation/reference-checks.txt).

## Hướng dẫn HTML offline

Kiểm tra Chromium ở chiều rộng 1440, 1024, 768, 390 và 375 px: không tràn ngang toàn trang, không lỗi JavaScript, không có request HTTP/HTTPS. Tìm kiếm không dấu, chuyển mục/back, lưu checklist, đổi sáng/tối và menu di động hoạt động. Print hiển thị đủ 10 phần; tắt JavaScript vẫn đọc được 10 phần. Dựng lại HTML từ nguồn cho nội dung byte-identical.

## Giới hạn xác nhận

Không chạy các demo live Mem0/Gemini/LangGraph hoặc thử sáu provider bằng tài khoản thật. Những phần này là tham khảo/bonus, nằm ngoài core; người làm bonus cần tự xác nhận model, phiên bản thư viện, dịch vụ và chi phí. Không có phép đo chất lượng LLM thật hoặc hóa đơn API trong bản kiểm chứng offline.
