# Ví dụ live tùy chọn — Memory Systems for AI Agent

## Dùng khi nào?

Các file này minh họa thư viện memory có sẵn; không thuộc 100 điểm bắt buộc và không thay code tự làm. Core không import thư mục này. Cài dependency trong môi trường riêng và xem xét phí API trước khi chạy. Bản chuẩn hóa này chỉ kiểm tra cú pháp demo, chưa gọi API hoặc khởi động Redis/Qdrant/Chroma để xác nhận tương thích live.

## Mem0 và Gemini

Từ root repo, cài `python -m pip install -r docs/references/examples/requirements.txt`. Đặt `GEMINI_API_KEY` hoặc `GOOGLE_API_KEY` trong `.env` ở root. Đặt thêm `GEMINI_MODEL` là model hiện tài khoản của bạn được cấp; không có model live mặc định được bảo đảm bởi bài.

```bash
python docs/references/examples/mem0_demo.py --convs 3
```

`--no-answer` bỏ bước Gemini trả lời; `--provider openai` hoặc `--provider ollama` đổi backend memory. Các provider khác vẫn có thể cần Gemini nếu chưa bật `--no-answer`. `GEMINI_EMBED_MODEL` điều khiển embedding; `GEMINI_EMBED_DIMS` trong code là 768 nên cấu hình vector store phải khớp đầu ra embedding.

Demo dùng dataset giả lập trong `lab/raw-data/`, lưu state trong `state/examples/mem0/`. Mỗi lần chạy nó xóa memory của user demo được chỉ định rồi nạp lại. Không trỏ `--user-id` vào user thật hoặc kho đang sử dụng. API Mem0 phụ thuộc phiên bản; đọc tài liệu của bản bạn cài khi test các hành vi update/delete/search.

## LangGraph, Redis và Chroma

Đặt `GEMINI_MODEL` và key như trên rồi chạy:

```bash
python docs/references/examples/langgraph_memory_demo.py
```

Demo thử Redis local ở `localhost:6379`; nếu không kết nối được sẽ dùng dict trong RAM, không có TTL thực hay độ bền qua process. Chroma mặc định trong RAM và có thể tải embedding model lần đầu. Hai session demo chạy trong cùng process để minh họa việc không truyền lại lịch sử message.

Token budget ở ví dụ chỉ là minh họa ưu tiên context; không phải trần cứng khi một message quá dài. Không dùng số liệu này thay benchmark chuẩn của bài. Không commit `.env`, key hoặc dữ liệu cá nhân; khi gửi dữ liệu lên provider phải dùng dữ liệu giả lập.
