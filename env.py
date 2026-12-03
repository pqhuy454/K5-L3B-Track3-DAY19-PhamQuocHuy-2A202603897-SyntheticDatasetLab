"""Environment Meeting Scheduler: sinh task theo seed, reset/step.

Task luôn có nghiệm: sinh một lịch ẩn hợp lệ trước, rồi nới khung giờ quanh nó.
Lịch ẩn chỉ nằm trong env, không đưa cho model.
"""
import random

from verifier import verify

DAY_END = 480          # phút, ngày làm việc 0..480
STEP = 15              # lưới thời gian
DURATIONS = [30, 45, 60, 90]
PEOPLE = ["An", "Binh", "Chi", "Dung", "Em", "Phuc"]


def gen_task(seed, n_meetings=6, n_people=4, slack=30):
    """slack (phút) càng nhỏ thì khung giờ càng chặt, task càng khó."""
    rng = random.Random(seed)
    people = PEOPLE[:n_people]
    meetings, busy, solution = [], {p: [] for p in people}, {}
    for i in range(n_meetings):
        for _ in range(500):
            dur = rng.choice(DURATIONS)
            att = sorted(rng.sample(people, rng.choice([2, 3]) if n_people >= 3 else 2))
            start = rng.randrange(0, DAY_END - dur + 1, STEP)
            if all(start >= e or start + dur <= s for p in att for s, e in busy[p]):
                break
        else:
            raise RuntimeError("không xếp nổi lịch ẩn; giảm n_meetings")
        for p in att:
            busy[p].append((start, start + dur))
        lo = max(0, start - rng.randrange(0, slack + 1, STEP))
        hi = min(DAY_END, start + dur + rng.randrange(0, slack + 1, STEP))
        mid = f"M{i + 1}"
        solution[mid] = start
        meetings.append({"id": mid, "duration": dur, "attendees": att, "window": [lo, hi]})
    return {"seed": seed, "day_end": DAY_END, "meetings": meetings}, solution


def build_prompt(task):
    lines = [
        f"Xếp lịch cho {len(task['meetings'])} cuộc họp trong ngày làm việc từ phút 0 đến phút {task['day_end']}.",
        "Mỗi cuộc họp phải: nằm trọn trong khung giờ của nó, đủ thời lượng, và không trùng giờ với",
        "cuộc họp khác có chung người dự. Mọi cuộc họp phải được xếp.",
        "",
    ]
    for m in task["meetings"]:
        lines.append(f"- {m['id']}: {m['duration']} phút, người dự {', '.join(m['attendees'])}, "
                     f"khung giờ [{m['window'][0]}, {m['window'][1]}]")
    lines += ["", 'Chỉ trả JSON đúng dạng: {"schedule": [{"id": "M1", "start": 0}, ...]}',
              "start là số nguyên phút. Không giải thích."]
    return "\n".join(lines)


class SchedulerEnv:
    def __init__(self, n_meetings=6, n_people=4, slack=30):
        self.cfg = dict(n_meetings=n_meetings, n_people=n_people, slack=slack)
        self.task = None
        self._solution = None
        self.done = True

    def reset(self, seed):
        self.task, self._solution = gen_task(seed, **self.cfg)
        self.done = False
        return {"task": self.task, "prompt": build_prompt(self.task)}

    def step(self, action_text):
        """action_text: output thô của model. Trả (reward, done, info)."""
        if self.done:
            raise RuntimeError("gọi reset() trước")
        result = verify(self.task, action_text)
        self.done = True
        return (1.0 if result["passed"] else 0.0), True, result

    def reference_output(self):
        """Lịch ẩn hợp lệ, chỉ dùng để test (kiểm verifier chấp nhận nghiệm đúng)."""
        import json
        return json.dumps({"schedule": [{"id": k, "start": v} for k, v in self._solution.items()]})
