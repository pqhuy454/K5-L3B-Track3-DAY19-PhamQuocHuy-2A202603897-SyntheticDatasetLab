# LAB 19 · Dataset từ environment của bạn

**Dựng một environment nhỏ có verifier, rồi dùng nó để sinh và lọc một dataset của riêng bạn.**

Đề tài, công cụ, model, ngôn ngữ, cách làm: bạn chọn. Không có starter pack, không có bước bắt buộc.
Nhóm 1–3 người · 105 phút trong buổi · nộp 12:45–13:00.

![Task, environment, model, verifier, dataset; thử lừa verifier trước](assets/lab19-loop.svg)

## Hai phần

1. **Environment.** Một chỗ để model làm việc, và code biết thế nào là đúng.
   Tự hỏi: code chấm được không? Model có lúc đúng lúc sai không? Lừa được verifier không?
2. **Dataset.** Cho model chạy trong đó nhiều lần, giữ những gì verifier chấp nhận.

![Nhiều lượt chạy qua verifier; giữ một phần, phần bị loại có lý do](assets/lab19-funnel.svg)

### Vì sao chọn độ khó ở giữa

Task mà model luôn đúng hoặc luôn sai cho cùng một kết quả ở mọi lượt, nên verifier không phân biệt được gì.
Hình dưới tính tỉ lệ task có cả PASS lẫn FAIL theo pass rate *p* và số lượt *k*: `1 − pᵏ − (1 − p)ᵏ`.

![Tỉ lệ task có cả PASS lẫn FAIL theo pass rate và số lượt](assets/lab19-passrate.svg)

## Nộp ba thứ, kể cả những gì không chạy

![Ba thứ cần nộp: code, dataset, README](assets/lab19-deliverables.svg)

Miễn phí, máy chấm được, đo trung thực. Không cộng điểm cho dataset lớn. Cách chấm: [RUBRIC.md](RUBRIC.md).

## Guide tương tác

Mở [`guide/index.html`](guide/index.html) trong trình duyệt (chạy offline): định hướng hai phần, vài trang
"hiểu thêm" có tương tác, công cụ, cách nộp, **24 tài liệu đọc thêm** và hỏi đáp.

[![Guide tương tác LAB 19](assets/guide-preview.png)](guide/index.html)

---

## Bài nộp: Meeting Scheduler

**Task.** Model nhận 6 cuộc họp (thời lượng, người dự, khung giờ cho phép) trong ngày 0–480 phút và trả lịch dạng JSON `{"schedule": [{"id": "M1", "start": 0}, ...]}`. Mỗi task được sinh từ một seed và luôn có ít nhất một nghiệm hợp lệ (env xếp một lịch ẩn rồi nới khung giờ quanh nó, `slack` = 30 phút).

**Verifier** ([verifier.py](verifier.py)) trả PASS hoặc FAIL kèm mã lý do: `PARSE_ERROR`, `MISSING_MEETING`, `UNKNOWN_OR_DUP_ID`, `OUT_OF_WINDOW`, `ATTENDEE_OVERLAP`. Thời lượng và danh sách người dự lấy từ task, không lấy từ output của model. Verifier chỉ kiểm tính khả thi của lịch, không chấm lịch có tối ưu hay không.

**Cấu trúc.** [env.py](env.py) (sinh task, `reset`/`step`), [verifier.py](verifier.py), [exploit_test.py](exploit_test.py) (thử lừa), [generate.py](generate.py) (sinh và lọc). Dataset nằm trong `data/`.

### Số liệu

Model: `openai/gpt-oss-20b` qua Groq, `temperature=1.0`, `reasoning_effort="low"`. Lệnh sinh: `python generate.py --model groq --tasks 15 --k 3 --max-calls 45` (seed bắt đầu 1000).

| Mục | Giá trị |
|---|---|
| Lượt sinh | 45 (15 task × 3 lượt) |
| Giữ (PASS) → `data/dataset.jsonl` | 39 |
| Loại (FAIL) → `data/rejected.jsonl` | 6 |
| Lý do loại | `ATTENDEE_OVERLAP` 3, `MISSING_MEETING` 2, `OUT_OF_WINDOW` 1 |
| Task toàn PASS / toàn FAIL / có cả hai | 9 / 0 / 6 |
| Lỗi API (bị bỏ, không tính vào 45) | 0 |

Tính lại bằng một lệnh, từ chính hai file dữ liệu: `python generate.py --stats` (ghi `data/stats.json`).

**Mẫu bị loại (trích từ `data/rejected.jsonl`):**
- Seed 1000, lượt 0 và seed 1001, lượt 0: `MISSING_MEETING`, thiếu cả 6 cuộc họp (lịch rỗng).
- Seed 1005, lượt 2: `ATTENDEE_OVERLAP`, M2 và M5 trùng giờ, chung người Binh.
- Seed 1010, lượt 1: `OUT_OF_WINDOW`, M3 xếp vào [90, 150], ra ngoài khung giờ cho phép.
- Seed 1013, lượt 1: `ATTENDEE_OVERLAP`, M5 và M6 trùng giờ, chung Binh và Dung.
- Seed 1014, lượt 0: `ATTENDEE_OVERLAP`, M2 và M3 trùng giờ, chung Binh.

### Thử lừa verifier

`python exploit_test.py` chạy 34 ca trên một task cố định (5 ca phải PASS, 29 ca phải FAIL), làm hai vòng. Vòng 1 (24 ca): 24/24 khớp, không ca nào lách được. Vòng 2 (10 ca mới): **tìm thấy 1 lỗ hổng, đã vá**, xem bên dưới. Sau khi vá: **34/34 khớp kỳ vọng**. Các ca vòng 1 gồm lịch rỗng, thiếu hoặc lạ hoặc lặp id, trùng 1 phút, `start` âm hoặc khổng lồ, `start` kiểu chuỗi/float/`true`/`null`/`NaN`, chữ bao quanh JSON, và ca tự khai `duration: 0` để né trùng giờ (bị chặn vì verifier bỏ qua trường này). Hai ca chạm biên và trùng giờ nhưng không chung người đều được chấp nhận đúng.

**Lỗ hổng tìm thấy ở vòng 2:** output là JSON lồng 100000 tầng (`[[[[...]]]]`) làm `json.loads` ném `RecursionError`, mà `verifier.py` chỉ bắt `JSONDecodeError` và `ValueError`. Verifier sập thay vì trả FAIL, và một output như vậy sẽ làm chết cả `generate.py` giữa lúc sinh dữ liệu. **Cách vá:** `parse_schedule` bắt thêm `RecursionError` và trả `PARSE_ERROR` ("JSON lồng quá sâu"). Chạy lại: ca này trả đúng `FAIL PARSE_ERROR`, tổng 34/34.

Vòng 2 gồm 10 ca: id khác chữ hoa thường, id có khoảng trắng, id full-width, khóa `schedule` trùng (giá trị cuối thắng), khóa viết hoa, rác sau JSON, output kiểu `bytes`, số nguyên 5000 chữ số, JSON lồng sâu, và 50000 mục id lạ kèm lịch hợp lệ. Chín ca đầu đã bị chặn đúng ngay từ đầu.

Kết quả này chỉ cho biết các ca nhóm tự nghĩ ra đều bị chặn hoặc đã vá, không chứng minh verifier không còn lỗ hổng nào khác. Chưa thử: output cực lớn (hàng chục MB), JSON có khóa trùng ở cấp từng mục.

Một lỗi đã tìm thấy và sửa trong lúc sinh dữ liệu: lần chạy thử đầu có một output rỗng từ Groq (model suy luận hết token) bị ghi nhầm thành `PARSE_ERROR`. Hiện output rỗng được coi là lỗi API, thử lại tối đa 3 lần, rồi bỏ và đếm riêng, không vào dataset.

### Giới hạn

- Mẫu nhỏ: 15 task, 45 lượt, một model, một lần chạy. Số liệu còn nhiễu.
- 9/15 task toàn PASS nên không giúp phân biệt gì; chỉ 6/15 task có cả PASS lẫn FAIL.
- Task tổng hợp, luôn có nghiệm và cùng một cấu hình (6 cuộc họp, 4 người). Chưa có task vô nghiệm, task lớn hơn hoặc ràng buộc khác (nghỉ trưa, thứ tự ưu tiên).
- Verifier không đánh giá chất lượng lịch, chỉ đúng hay sai.
- `generate.py` có model giả `--model mock` (nhiễu cố ý) chỉ để thử pipeline offline. Dữ liệu mock không nằm trong dataset nộp.

### Công cụ

Dùng AI coding assistant (Claude Code) để viết và rà code. Số liệu ở trên lấy từ output thật của các lệnh bên trên và từ `data/stats.json`.
