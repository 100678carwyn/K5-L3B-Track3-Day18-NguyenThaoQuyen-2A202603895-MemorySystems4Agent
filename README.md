# Day18 · Track3 — Memory Systems for AI Agent

**Bài cá nhân · K5 · Level L34 · Track3 · Day18.** Bạn xây hai agent chạy offline: Baseline nhớ trong một thread; Advanced thêm hồ sơ `User.md` bền vững và compact memory. Kết quả cần chứng minh agent nhớ đúng qua phiên mới và đo được lượng ngữ cảnh phải xử lý khi hội thoại dài.

Repo đề bài: [K5-L34-Track3-DAY18-MemorySystems4Agent](https://github.com/VinUni-AI20k/K5-L34-Track3-DAY18-MemorySystems4Agent). Toàn bộ 100 điểm bắt buộc chạy local, không cần API key, GPU, Redis hay vector database. Các ví dụ dùng dịch vụ nằm riêng trong `docs/references/examples/`, không thay thế phần tự làm.

## Bắt đầu từ đâu?

Đọc [quy định](docs/RULES.md) → [5 checkpoint](docs/CHECKPOINTS.md) → [hướng dẫn chạy](lab/src/README.md) → [rubric](docs/RUBRIC.md) → [nộp bài](docs/SUBMISSION.md). Mở [hướng dẫn HTML offline](docs/guide/index.html) bằng trình duyệt để đọc cùng nội dung khi không có mạng.

Bạn cần Python 3.11 trở lên và kiến thức cơ bản về class, JSON, file, pytest. Dùng mạng một lần để tải dependency, sau đó phần bắt buộc chạy offline. Ngày tổ chức và thời lượng theo lịch Track3 trên LMS; nguồn bài hiện tại chưa ấn định một ca học cụ thể. Deadline mặc định là **23:59 GMT+7 ngày tổ chức lab**, trừ thông báo riêng của coach/LMS.

Từ root repo, tạo môi trường và kích hoạt theo hệ điều hành:

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
```

```bash
python3 -m venv .venv
source .venv/bin/activate
```

Sau khi kích hoạt, chạy:

```bash
python -m pip install -r lab/config/requirements.txt
python lab/tools/check_frozen.py
python lab/tools/test_lab.py --smoke -q
```

`--smoke` kiểm tra hạ tầng đề, dữ liệu và file khóa; không xác nhận bạn đã hoàn thành bài. Starter có TODO trong code và bốn test cá nhân, nên chạy toàn bộ test trước khi làm sẽ có lỗi `NotImplementedError`. Đây là dấu hiệu để bắt đầu CP1, không phải lỗi cài đặt.

## Bạn cần tạo ra gì?

- Baseline tách lịch sử theo thread; Advanced lưu hồ sơ riêng từng user, đọc lại được sau khi tạo instance mới và nén phần lịch sử cũ.
- Hai bảng Standard và Long-Context Stress với 6 chỉ số theo [hợp đồng phép đo](docs/contracts.md).
- Bốn test cá nhân có assertion thật, cùng log kiểm tra cố định và benchmark chạy từ code của bạn.
- Báo cáo đổi tên từ `report/individual/MSSV_HoTen.md`, giải thích kết quả, correction, chi phí prompt và giới hạn của mô phỏng offline.

## Cấu trúc repo

```text
README.md
docs/                       # quy định, checkpoint, rubric, hướng dẫn, tài liệu tham khảo
  guide/index.html          # hướng dẫn offline; CSS/JS nằm cạnh, không dùng CDN
lab/
  src/                      # code TODO và helper cho sẵn
  raw-data/                 # 2 dataset cố định của bài memory
  tests/autograder/         # test cố định, học viên không sửa
  tests/student/            # 4 test TODO học viên tự viết
  config/                   # dependency offline/live, pytest, FROZEN, env.example
  tools/                    # checker và lệnh chạy test
  results/                  # bằng chứng do học viên chạy thật
report/individual/          # báo cáo cá nhân
```

Root chỉ giữ trang bắt đầu và ba thư mục chính, ngoài hai file cấu hình Git ẩn. Chi tiết các file được sửa ở [lab/src/README.md](lab/src/README.md). Repo tự chứa dữ liệu, hướng dẫn và test của Track3; không cần checkout bài của track hoặc ngày khác.

## Kiểm chứng và nộp bài

```bash
python lab/tools/test_lab.py lab/tests/autograder -q
python lab/tools/test_lab.py lab/tests/student -q
python lab/src/benchmark.py
```

Thang bắt buộc là **100 điểm**; bonus riêng tối đa **+10**, không thay thế phần bắt buộc. Test cố định hỗ trợ kiểm chứng kỹ thuật; TA vẫn đọc code, báo cáo và kiểm tra khả năng giải thích.

Tên repo khi fork: `K5-L34-Track3-DAY18-HoVaTen-MSSV-MemorySystems4Agent`. Giữ mã level `L34` và `Track3` của đề này. Báo cáo: `report/individual/MSSV_HoTen.md`. Tự nộp link repo trên LMS bằng tài khoản cá nhân; [checklist và cách lưu log](docs/SUBMISSION.md) ghi đầy đủ sản phẩm cần nộp.
