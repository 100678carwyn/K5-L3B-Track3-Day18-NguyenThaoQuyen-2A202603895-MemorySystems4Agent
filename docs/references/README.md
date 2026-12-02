# Tài liệu và ví dụ — Day18 Track3

## Phạm vi của bài bắt buộc

Core là mô phỏng offline xác định về short-term, hồ sơ Markdown và compact memory. Token được ước lượng bằng một hàm chung; quality dùng heuristic do học viên giải thích. Kết quả không đại diện chất lượng ngữ nghĩa hay hóa đơn của LLM thật. Hai dataset là dữ liệu giả lập và được giữ nguyên trong `lab/raw-data/`.

Đọc [hợp đồng và phép đo](../contracts.md) để biết định nghĩa chuẩn của bài. Các helper provider chỉ phục vụ bonus; cài core không tải SDK live hoặc khởi động dịch vụ.

## Ví dụ tùy chọn

[examples/README.md](examples/README.md) hướng dẫn Mem0/Gemini và LangGraph/Redis/Chroma. Đây là mã tham khảo, không chấm điểm, không thay code tự làm; dependency riêng, cần mạng/dịch vụ/API key và có thể phát sinh phí. Không dùng dữ liệu người dùng thật.

Ví dụ ngoài core chưa được xác nhận bằng cuộc gọi API ở bản phát hành này. Người làm bonus phải chọn model đang được tài khoản hỗ trợ qua biến môi trường và tự kiểm tra phiên bản thư viện/dịch vụ; không suy rằng smoke core xanh xác nhận các demo live hoạt động.

## Hai chuẩn tổ chức repo

- [skeleton-lab](https://github.com/khvavuong/skeleton-lab): checklist, rubric theo checkpoint và báo cáo cá nhân `report/individual/MSSV_HoTen.md`.
- [Quy ước chung repo lab và bài nộp](https://docs.google.com/document/d/1B8_fm3z2rF3puF3ehDucY5ZThoDqWEu2QV7tPaaq13g/edit): mã khóa/level/track/day, tên repo bài nộp, mỗi cá nhân tự nộp LMS, mặc định 23:59 GMT+7 ngày lab và bonus riêng tối đa 10.

Theo yêu cầu sắp xếp gọn của chủ bài, năm tài liệu vẫn giữ tên chuẩn nhưng bốn tài liệu chi tiết nằm trong `docs/`, code/data/test/config nằm trong `lab/`. Repo hiện tại dùng mã `L34`; tên bài nộp giữ nguyên mã đó. Không tự đổi remote hoặc đổi mã level thành một lớp khác.

## Kiểm tra bản đề

[Kết quả kiểm tra local](../VALIDATION.md) ghi phạm vi đã kiểm chứng và phần live chưa được chạy. Học viên vẫn phải tự tạo log từ bài làm của mình.
