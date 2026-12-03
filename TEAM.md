# Team

LAB 19 · Dataset từ environment của bạn. Nhóm 1–3 người · 105 phút trong buổi · nộp 12:45–13:00.

Hai phần: **environment** (task + verifier) và **dataset** (sinh → chấm → lọc). Nộp ba thứ: code, dataset, README một trang. Cách chấm: [RUBRIC.md](RUBRIC.md).

## Thông tin nhóm

- Tên nhóm (`TenNhom`, không dấu, không khoảng trắng): PhamQuocHuy
- Lớp: `L3B`
- Nơi nộp (repo, notebook hoặc thư mục; hình thức tự do, miễn người khác mở ra và hiểu được): https://github.com/pqhuy454/K5-L3B-Track3-DAY19-PhamQuocHuy-2A202603897-SyntheticDatasetLab
- Task nhóm chọn: Meeting Scheduler. Model xếp lịch họp thành JSON, verifier kiểm khung giờ, đủ cuộc họp và không trùng giờ giữa những người chung cuộc họp.

## Thành viên

Họ tên đầy đủ và MSSV của mọi thành viên. Nhóm một người chỉ điền dòng 1; nhóm hai người để trống dòng 3.

Vai do nhóm tự chia theo hai phần của lab:

- **Environment:** task, `reset` / action / `step`, chỗ model làm việc.
- **Verifier:** code trả PASS hoặc FAIL kèm lý do, và một ca đã thử lừa verifier (kết quả, và cách vá nếu lách được).
- **Dataset và README:** số lượt sinh, số giữ, vài mẫu bị loại kèm lý do, giới hạn còn thiếu.

| STT | Họ và tên | MSSV | Vai |
| --: | --------- | ---- | --- |
|   1 | Phạm Quốc Huy | 2A202603897 | Environment, Verifier, Dataset và README |
|   2 |           |      |     |
|   3 |           |      |     |

## Cá nhân

Mỗi thành viên tự viết một mục bên dưới (chép mẫu, đổi tiêu đề thành họ tên không dấu và MSSV, ví dụ `## NguyenVanAn-20241234`).

## PhamQuocHuy-2A202603897

### Phần việc phụ trách

Cả hai phần, làm một mình. Phần 1 (environment, verifier): `env.py`, `verifier.py`, `exploit_test.py`. Phần 2 (sinh, chấm, lọc): `generate.py` và thư mục `data/`.

### Đóng góp cụ thể

Task: model nhận 6 cuộc họp (thời lượng, người dự, khung giờ cho phép) trong ngày 0–480 phút và trả lịch dạng JSON. Verifier kiểm: JSON đúng schema (`PARSE_ERROR`), đủ cuộc họp (`MISSING_MEETING`), không id lạ hoặc lặp (`UNKNOWN_OR_DUP_ID`), nằm trong khung giờ (`OUT_OF_WINDOW`), không trùng giờ giữa các cuộc họp chung người (`ATTENDEE_OVERLAP`). Thời lượng và danh sách người dự lấy từ task, không lấy từ output của model.

Ca đã thử lừa: `exploit_test.py` chạy 34 ca, hai vòng. Vòng 1 (24 ca: lịch rỗng, thiếu hoặc lạ hoặc lặp id, trùng 1 phút, `start` âm, khổng lồ, kiểu chuỗi, float, `true`, `null`, `NaN`, chữ bao quanh JSON, tự khai `duration: 0` để né trùng giờ, và các ca phải PASS như chạm biên): 24/24 khớp, không ca nào lách được. Vòng 2 (10 ca: id sai chữ hoa thường hoặc có khoảng trắng hoặc full-width, khóa JSON trùng, `bytes`, số nguyên 5000 chữ số, JSON lồng sâu, 50000 mục id lạ): tìm thấy 1 lỗ hổng, JSON lồng 100000 tầng làm verifier ném `RecursionError` thay vì trả FAIL. Đã vá bằng cách bắt `RecursionError` trong `parse_schedule` và trả `PARSE_ERROR`; chạy lại đạt 34/34. Kết quả này không chứng minh verifier hết lỗ hổng.

Dataset: sinh 45 lượt (15 task × 3 lượt) bằng `openai/gpt-oss-20b` qua Groq, giữ 39, loại 6 (`ATTENDEE_OVERLAP` 3, `MISSING_MEETING` 2, `OUT_OF_WINDOW` 1). Trong lúc sinh dữ liệu phát hiện và sửa một lỗi: output rỗng từ model suy luận bị ghi nhầm là `PARSE_ERROR`, nay được coi là lỗi API và bỏ ra khỏi dataset. Giới hạn: mẫu nhỏ, một model, 9/15 task toàn PASS.

Dùng AI coding assistant (Claude Code) để viết và rà code.

### Bằng chứng

Tệp: `env.py`, `verifier.py`, `exploit_test.py`, `generate.py`, `data/dataset.jsonl`, `data/rejected.jsonl`, `data/stats.json`. Mã commit: a4b8577.

Lệnh người khác chạy lại được:

- `python exploit_test.py` in 34 ca và dòng `34/34 ca khớp kỳ vọng`.
- `python generate.py --stats` tính lại số liệu từ hai file dữ liệu: `generated` 45, `kept` 39, `rejected` 6.
- Sinh lại: `python generate.py --model groq --tasks 15 --k 3 --max-calls 45` (cần `GROQ_API_KEY` trong `.env`; kết quả có thể khác vì `temperature=1.0`).

Phần chưa chạy: thử lừa với output cực lớn (hàng chục MB) và khóa JSON trùng ở cấp từng mục; task cấu hình khó hơn (nhiều cuộc họp, `slack` nhỏ).
