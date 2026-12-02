# Bắt đầu code — Day18 Track3

## Năm thông tin cần biết

1. **File bắt đầu chạy:** `lab/src/benchmark.py`; trước khi hoàn thiện, dùng smoke test để kiểm tra môi trường.
2. **Lệnh chạy từ root:** `python lab/tools/test_lab.py --smoke -q`; sau khi làm bài, `python lab/src/benchmark.py` và `python lab/tools/test_lab.py -q`.
3. **Input:** `lab/raw-data/conversations.json`, `lab/raw-data/advanced_long_context.json`, cùng `LabConfig` trong `config.py`.
4. **Output:** hai bảng so sánh, hồ sơ runtime trong `state/profiles/<user>/User.md` khi sử dụng config mặc định; benchmark phải dùng state tạm riêng và không giữ dữ liệu từ lượt trước.
5. **File được sửa:** `memory_store.py` (CP1), `agent_baseline.py` (CP2), `agent_advanced.py` (CP3), `benchmark.py` (CP4), `lab/tests/student/test_agents.py` (CP5). `config.py`, `model_provider.py`, `vi_text.py` được cấp và khóa.

## Thứ tự triển khai

Đọc [hợp đồng](../../docs/contracts.md) trước, rồi làm CP1 → CP5 trong [hướng dẫn](../../docs/student_guide.md). Các hàm TODO cố ý ném `NotImplementedError`; không thay bằng số liệu giả hoặc xóa test để có kết quả xanh. Bốn test cá nhân cũng là phần bài làm, khác với test cố định trong `lab/tests/autograder/`.

`reply(user_id, thread_id, message)` phải trả dict có `response: str`. Tạo agent trong test với `force_offline=True`. Các provider import lazy và không cần SDK trong phần bắt buộc. Live là bonus riêng, cài bằng `python -m pip install -r lab/config/requirements-live.txt` trong môi trường riêng nếu làm.
