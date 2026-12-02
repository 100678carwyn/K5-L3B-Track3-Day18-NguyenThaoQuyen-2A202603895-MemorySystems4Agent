# Báo cáo cá nhân — Day18 Track3: Memory Systems for AI Agent

## Thông tin và cách tái hiện

- Họ và tên: Nguyễn Thảo Quyên
- MSSV: 2A202603895
- Link repo: https://github.com/100678carwyn/K5-L3B-Track3-Day18-NguyenThaoQuyen-2A202603895-MemorySystems4Agent
- Commit code đã chạy: [điền hash commit chứa bài làm sau khi commit]
- Môi trường: Python 3.14.7, macOS 14.5, chạy offline (`LAB_FORCE_OFFLINE=1` do `test_lab.py` đặt).

```bash
python3 -m venv .venv && source .venv/bin/activate
python -m pip install -r lab/config/requirements.txt
python lab/tools/check_frozen.py
python lab/tools/test_lab.py lab/tests/autograder -q   # 27 passed
python lab/tools/test_lab.py lab/tests/student -q      # 4 passed
python lab/src/benchmark.py
```

## Thiết kế CP1–CP3

**Ba lớp memory.** Advanced có ba lớp: (1) recent messages của thread, (2) `User.md` bền vững cho từng user, (3) summary cho lịch sử cũ. Baseline chỉ có lớp (1), lưu trong RAM theo khoá `(user_id, thread_id)`, và không bao giờ ghi file.

**Estimator** (`estimate_tokens`). Chuẩn hoá NFC và gộp khoảng trắng, sau đó tính `ceil(số ký tự / 4)`. Chuỗi rỗng cho 0. Cả hai agent, compact manager và benchmark đều gọi đúng một hàm này, nên các con số so sánh được với nhau.

**Hồ sơ `User.md`** (`UserProfileStore`). Mỗi user có một file `<root>/<slug>/User.md`. Trong file, mỗi fact là một dòng `- key: value` dưới mục `## Facts`, vừa đọc được bằng mắt vừa parse được bằng regex.

- *Đường dẫn:* `path_for` chỉ giữ các ký tự `[A-Za-z0-9_-]`. Nếu id bị đổi ký tự, thêm 8 ký tự hash SHA-256 của id gốc, nên `a/b` và `a_b` không dùng chung file. Cuối cùng kiểm tra lại `is_relative_to(root)`. Vì vậy `../../outside`, `..\outside` và `C:/outside` đều nằm trong thư mục profile.
- *Ghi fact:* `upsert_facts` thay đúng dòng của key đó, giữ nguyên các nội dung khác trong file, và chỉ ghi khi có thay đổi.

**Trích fact** (`extract_profile_updates`). Hàm theo 4 bước:

1. Tách câu, bỏ câu hỏi: kết thúc bằng `?`, chứa "là gì", "ở đâu", "phải không"…, hoặc bắt đầu bằng "nhắc lại…".
2. Tách câu thành mệnh đề theo dấu phẩy và các từ "nhưng", "chứ", "dù", "vì".
3. Bỏ mệnh đề có dấu hiệu nhiễu ("chỉ là", "đùa", "đi họp", "nếu", "đừng"…) hoặc dấu hiệu phủ định/quá khứ ("không còn", "lúc đầu", "trước đó"…) khi lấy tên, nơi ở và nghề.
4. Nơi ở phải đứng ngay sau "ở", "tại", "sang", "là" hoặc "về". Vì vậy "từ Huế sang Đà Nẵng" chỉ lấy Đà Nẵng.

**Correction.** Field đơn (tên, nơi ở, nghề, đồ uống, món ăn, thú cưng) dùng chiến lược *giá trị mới thay giá trị cũ*. Field danh sách (style trả lời, mối quan tâm) được *gộp* (tối đa 6 mục), vì preference thường được bổ sung chứ ít khi mâu thuẫn. Câu trả lời chỉ đọc giá trị hiện tại trong `User.md`, nên không liệt kê cả giá trị cũ lẫn mới.

**Compact** (`CompactMemoryManager`). Sau mỗi `append`, nếu `tokens(summary) + tokens(messages)` vượt ngưỡng *và* còn message cũ hơn `keep_messages`, phần cũ được chuyển vào summary và counter tăng 1. Nếu chỉ còn phần recent thì không compact, vì ngưỡng là điều kiện kích hoạt chứ không phải trần token.

Summary gồm hai phần:
- các fact đã gộp correction, được kế thừa qua mọi lần compact;
- tối đa 6 ghi chú, mỗi ghi chú là câu đầu của một message user, dài tối đa 80 ký tự.

Nhờ vậy độ dài summary bị chặn và không phình theo lịch sử. State và counter tách theo thread; Advanced dùng khoá `user_id + thread_id` để hai user cùng tên thread không thấy lịch sử của nhau.

**Luồng một lượt của Advanced** (`_reply_offline`): trích fact → `upsert_facts` → append câu user → đo prompt (`system + User.md + summary + recent`) → trả lời từ `User.md` → append câu assistant → cộng counter.

**Sinh câu trả lời** (`compose_offline_reply`). Hai agent dùng chung bộ trích fact và bộ sinh câu trả lời, chỉ khác nguồn fact: Baseline lấy từ lịch sử thread, Advanced lấy từ `User.md`. Nhờ vậy chênh lệch trong benchmark chỉ phản ánh kiến trúc memory.

## Hai bảng benchmark CP4

Nguồn: `lab/results/benchmark.txt`. Cấu hình: `compact_threshold_tokens=600`, `compact_keep_messages=4`, offline.

**Standard** (10 conversation, 101 lượt, 14 câu recall)

| Agent | Agent tokens only | Prompt tokens processed | Cross-session recall | Response quality | Memory growth (bytes) | Compactions |
|---|---:|---:|---:|---:|---:|---:|
| Baseline | 2347 | 12437 | 0.000 | 1.00 | 0 | 0 |
| Advanced | 2335 | 20090 | 1.000 | 5.00 | 336 | 0 |

**Long-Context Stress** (1 conversation, 16 lượt, 3 câu recall)

| Agent | Agent tokens only | Prompt tokens processed | Cross-session recall | Response quality | Memory growth (bytes) | Compactions |
|---|---:|---:|---:|---:|---:|---:|
| Baseline | 2565 | 21348 | 0.000 | 1.00 | 0 | 0 |
| Advanced | 2573 | 8782 | 1.000 | 5.00 | 230 | 9 |

**Cách chấm.**

- *Recall:* chuẩn hoá NFC + `casefold()`. Đủ mọi chuỗi kỳ vọng = 1, có một phần = 0.5, không có chuỗi nào hoặc `expected` rỗng = 0.
- *Quality:* `3 × recall + 1 × [0 < tokens ≤ 80] + 1 × [không có "chưa có thông tin"/"không biết"]`, giới hạn trong 0–5, câu trả lời rỗng = 0. Đây là heuristic, không phải đánh giá ngữ nghĩa. Điểm 1.00 của Baseline chỉ đến từ việc câu trả lời ngắn.
- *Phạm vi cộng:* token, prompt và compaction được cộng trên mọi thread, gồm cả thread recall. Memory growth = tổng kích thước hồ sơ sau trừ trước, trên mọi user của suite.

**Giao thức.** Mỗi agent của mỗi suite có một `TemporaryDirectory` riêng (`dataclasses.replace(config, state_dir=...)`), tự xoá khi xong. Ngay sau mỗi conversation, từng câu recall được hỏi trong một thread mới; agent chỉ nhận chuỗi `question`. Chạy benchmark hai lần cho output giống hệt (`diff` không có khác biệt).

## Phân tích và test CP5

- **Recall qua instance mới:** fact nằm trên đĩa, nên `AdvancedAgent` mới tạo vẫn đọc lại được. Baseline có recall 0 vì mỗi câu recall nằm ở một thread mới, nơi Baseline không có lịch sử nào.
- **Hội thoại ngắn (Standard):** Advanced tốn prompt nhiều hơn 62% (20090 so với 12437). Lý do: mỗi lượt phải nạp `User.md` (~85 token), còn thread chỉ có khoảng 20 message ngắn nên chưa vượt ngưỡng compact (0 lần). Đây là chi phí cố định để đổi lấy recall 1.0.
- **Hội thoại dài (Stress):** mỗi lượt dài ~150–200 token. Baseline gửi lại toàn bộ lịch sử nên prompt tăng theo bậc hai, tổng 21348. Advanced compact 9 lần, chỉ giữ summary (bị chặn) cộng 4 message gần nhất, nên tổng còn 8782 (giảm 59%). Agent tokens của hai bên gần bằng nhau, đúng như dự đoán, vì chúng chỉ đo phần user và assistant.
- **Memory growth:** 336 byte sau 10 phiên. File tăng chậm vì chỉ lưu fact có cấu trúc, nhưng danh sách mối quan tâm vẫn có mục gần trùng nhau ("benchmark", "benchmark memory"). Rủi ro này cần thêm dedupe hoặc decay.
- **Giới hạn heuristic:**
  - Regex chỉ nhận địa danh có trong `KNOWN_LOCATIONS` và nghề nghiệp dạng "X engineer/manager".
  - Câu kiểu "mình dọn ra khỏi Huế rồi" sẽ không được hiểu.
  - Summary bỏ mất chi tiết tin tức; chỉ giữ câu đầu của 6 message gần nhất.
  - Recall theo so khớp chuỗi không phát hiện được lỗi ngữ nghĩa; vì vậy test correction kiểm tra thêm rằng giá trị cũ *không* xuất hiện.

**Bốn test cá nhân** (`lab/tests/student/test_agents.py`; log ở `lab/results/pytest-student.txt`):

1. *Đọc/ghi/sửa `User.md`:* upsert, correction thay dòng cũ, `edit_text` chỉ thay một lần, hai id `a/b` và `a_b` không đụng file nhau, id có `..` vẫn nằm trong root.
2. *Kích hoạt compact:* ít nhất 2 lần compact, recent messages giữ nguyên văn, tên từ lượt đầu còn trong summary, summary ngắn hơn phần lịch sử đã thay.
3. *Recall chéo phiên:* dùng dữ liệu ngoài dataset (Bảo Châu, Hải Phòng → Cần Thơ, Singapore là nơi đi họp). Instance mới trả lời đúng và không lộ giá trị cũ hay nhiễu; Baseline quên ở thread mới nhưng nhớ ở thread cũ; user khác không thấy hồ sơ.
4. *Prompt load trên thread dài:* prompt của Advanced nhỏ hơn một nửa Baseline, và vẫn nhớ tên sau khi compact.

**Một lỗi đã tìm và sửa.** Ban đầu bộ tách mệnh đề tách cả theo từ "còn". Câu "Mình không còn ở Đà Nẵng" vì thế bị cắt thành "Mình không" và "ở Đà Nẵng", mất dấu phủ định, khiến Đà Nẵng bị ghi đè thành nơi ở. Sau khi bỏ "còn" khỏi danh sách tách, `test_correction_questions_and_noise` và test cá nhân số 3 đều pass.

## Bonus và tự đánh giá

Làm B1 và B2 (offline, có test); không làm B3.

- **B1 — confidence threshold.** Mỗi câu có độ tin cậy: 0.9 nếu khẳng định rõ, 0.4 nếu có từ ngập ngừng ("chắc mình", "có lẽ", "hình như", "hay là"…). `AdvancedAgent` chỉ ghi fact có độ tin cậy ≥ `config.confidence_threshold` (mặc định 0.7). Đối chiếu trước/sau trong `test_b1_hedged_claim_does_not_overwrite_confident_fact`: không có ngưỡng, "Chắc mình sống ở Đà Nẵng" ghi đè "Huế"; có ngưỡng, hồ sơ giữ "Huế". Rủi ro: câu khẳng định thật nhưng có từ ngập ngừng sẽ bị bỏ qua, vì đây là heuristic theo từ khóa.
- **B2 — memory decay theo số lượt.** Tắt mặc định (`decay_turns=0`). Bật bằng `AdvancedAgent(..., decay_turns=N)`: bộ đếm lượt tính theo user (gộp mọi thread), fact không được nhắc lại quá N lượt thì bị xóa khỏi `User.md`. Mốc thời gian lưu ở `User.meta.json` riêng, nên định dạng `User.md` không đổi. Test dùng lượt thay vì đồng hồ nên kết quả xác định: với N=3, fact nhắc ở lượt 1 còn ở lượt 4, bị xóa ở lượt 5, và được gia hạn nếu nhắc lại. Tác động lên recall: fact bị xóa thì câu recall trả lời sai. Rủi ro là quên fact vẫn đúng nhưng ít được nhắc (ví dụ tên nói một lần rồi không nhắc lại). Benchmark không bật decay nên các bảng ở trên không đổi.
- **B3 — live mode (không làm).** Môi trường không có API key và không có `.env`, nên không gọi được LLM thật và không có log live. `NotImplementedError` trong `_maybe_build_langchain_agent` là chủ ý.

Chạy bonus: `python lab/tools/test_lab.py lab/tests/bonus -q` → `lab/results/bonus/pytest-bonus.txt` (6 passed). Sau khi thêm bonus, test core (27 + 4) và benchmark vẫn cho kết quả giống hệt bảng ở trên.

Tự chấm phần bắt buộc: C1 5, C2 10, C3 15, C4 10, C5 15, C6 10, C7 10, C8 10, C9 5, C10 10. Tổng dự kiến **100/100**. Bonus dự kiến **6/10** (B1 3, B2 3). Điểm cuối do TA quyết định sau khi đọc code và vấn đáp.

## AI, tài liệu tham khảo và khó khăn

- **Công cụ AI:** Claude Code (Anthropic) hỗ trợ viết code. 
- **Nguồn tham khảo:** tài liệu trong repo đề (`docs/contracts.md`, `docs/CHECKPOINTS.md`, `docs/RUBRIC.md`) và helper `vi_text.py`.
- **Khó khăn chính:**
  - Phân biệt correction thật với nhiễu khi chúng nằm trong cùng một câu.
  - Giữ summary đủ ngắn để giảm prompt load mà vẫn không mất fact.
