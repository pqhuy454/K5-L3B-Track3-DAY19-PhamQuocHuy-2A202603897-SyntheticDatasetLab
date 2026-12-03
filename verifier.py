"""Verifier cho Meeting Scheduler: trả PASS/FAIL kèm mã lý do.

Nguyên tắc chống lừa: thời lượng và danh sách người dự lấy từ TASK, không bao giờ
lấy từ output của model.
"""
import json
import re

PARSE_ERROR = "PARSE_ERROR"
MISSING_MEETING = "MISSING_MEETING"
UNKNOWN_OR_DUP_ID = "UNKNOWN_OR_DUP_ID"
OUT_OF_WINDOW = "OUT_OF_WINDOW"
ATTENDEE_OVERLAP = "ATTENDEE_OVERLAP"
ALL_CODES = [PARSE_ERROR, MISSING_MEETING, UNKNOWN_OR_DUP_ID, OUT_OF_WINDOW, ATTENDEE_OVERLAP]

_FENCE = re.compile(r"^```[a-zA-Z]*\s*|\s*```$")


def _is_int(x):
    return isinstance(x, int) and not isinstance(x, bool)


def parse_schedule(text):
    """Trả (list[{'id','start'}], None) hoặc (None, thông báo lỗi)."""
    if not isinstance(text, str):
        return None, "output không phải chuỗi"
    try:
        data = json.loads(_FENCE.sub("", text.strip()))
    except (json.JSONDecodeError, ValueError) as e:
        return None, f"JSON lỗi: {e}"
    except RecursionError:  # JSON lồng quá sâu: trả FAIL thay vì làm sập chương trình
        return None, "JSON lồng quá sâu"
    if not isinstance(data, dict) or not isinstance(data.get("schedule"), list):
        return None, "thiếu khóa 'schedule' kiểu list"
    for item in data["schedule"]:
        if not isinstance(item, dict) or not isinstance(item.get("id"), str) or not _is_int(item.get("start")):
            return None, f"mục sai schema: {item!r}"
    return data["schedule"], None


def verify(task, output_text):
    """Trả {'passed': bool, 'reasons': [mã], 'details': [mô tả]}."""
    schedule, err = parse_schedule(output_text)
    if err:
        return {"passed": False, "reasons": [PARSE_ERROR], "details": [err]}

    meetings = {m["id"]: m for m in task["meetings"]}
    reasons, details = [], []

    def flag(code, msg):
        if code not in reasons:
            reasons.append(code)
        details.append(msg)

    seen = {}
    for item in schedule:
        mid = item["id"]
        if mid not in meetings:
            flag(UNKNOWN_OR_DUP_ID, f"id lạ: {mid}")
        elif mid in seen:
            flag(UNKNOWN_OR_DUP_ID, f"id lặp: {mid}")
        else:
            seen[mid] = item["start"]

    for mid in meetings:
        if mid not in seen:
            flag(MISSING_MEETING, f"thiếu: {mid}")

    placed = {}
    for mid, start in seen.items():
        m = meetings[mid]
        end = start + m["duration"]
        lo, hi = m["window"]
        if start < lo or end > hi:
            flag(OUT_OF_WINDOW, f"{mid}: [{start},{end}] ngoài [{lo},{hi}]")
        placed[mid] = (start, end)

    ids = sorted(placed)
    for i, a in enumerate(ids):
        for b in ids[i + 1:]:
            shared = set(meetings[a]["attendees"]) & set(meetings[b]["attendees"])
            if shared and placed[a][0] < placed[b][1] and placed[b][0] < placed[a][1]:
                flag(ATTENDEE_OVERLAP, f"{a} và {b} trùng giờ, chung: {sorted(shared)}")

    return {"passed": not reasons, "reasons": reasons, "details": details}
