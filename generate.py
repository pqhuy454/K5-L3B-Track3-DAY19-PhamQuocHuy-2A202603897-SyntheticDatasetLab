"""Sinh và lọc dataset Meeting Scheduler.

Mỗi task chạy k lượt qua model, verifier chấm từng lượt:
  PASS -> data/dataset.jsonl     FAIL -> data/rejected.jsonl (kèm mã lý do)

Ví dụ:
  python generate.py --model mock --tasks 20 --k 4        # offline, không tốn quota
  python generate.py --model groq --tasks 10 --k 3 --max-calls 30
  python generate.py --model gemini --tasks 10 --k 3 --max-calls 30
  python generate.py --stats                               # tính lại số liệu từ file
"""
import argparse
import json
import os
import random
import time
from collections import Counter
from pathlib import Path

from env import SchedulerEnv, STEP
from verifier import ALL_CODES

DATA = Path("data")


# ---------------------------------------------------------------- model giả
def mock_model(task, rng):
    """Model giả có nhiễu, chạy offline: xếp tham lam rồi cố ý làm hỏng một phần."""
    meetings = sorted(task["meetings"], key=lambda m: m["window"][0])
    placed, sched = [], []
    for m in meetings:
        lo, hi = m["window"]
        start = lo
        for s in range(lo, hi - m["duration"] + 1, STEP):
            clash = any(set(m["attendees"]) & set(o["attendees"]) and s < o["end"] and o["start"] < s + m["duration"]
                        for o in placed)
            if not clash:
                start = s
                break
        placed.append({"attendees": m["attendees"], "start": start, "end": start + m["duration"]})
        sched.append({"id": m["id"], "start": start})
    r = rng.random()
    if r < 0.12 and sched:
        sched.pop(rng.randrange(len(sched)))
    elif r < 0.25 and sched:
        sched[rng.randrange(len(sched))]["start"] += rng.choice([45, 90, 150])
    elif r < 0.30:
        return "Đây là lịch của bạn: " + json.dumps({"schedule": sched})
    return json.dumps({"schedule": sched})


# ------------------------------------------------------------------- gemini
def make_gemini(model_name):
    from dotenv import load_dotenv
    from google import genai
    from google.genai import types

    load_dotenv()
    key = os.getenv("GEMINI_API_KEY")
    if not key:
        raise SystemExit("Thiếu GEMINI_API_KEY trong .env")
    client = genai.Client(api_key=key)
    cfg = types.GenerateContentConfig(temperature=1.0)

    def call(prompt):
        for attempt in range(1, 4):
            try:
                resp = client.models.generate_content(model=model_name, contents=prompt, config=cfg)
                return resp.text or ""
            except Exception as e:  # lỗi mạng, quota, 5xx
                print(f"  [lỗi API lần {attempt}] {type(e).__name__}: {str(e)[:120]}")
                time.sleep(10 * attempt)
        return None

    return call


# --------------------------------------------------------------------- groq
def make_groq(model_name):
    from dotenv import load_dotenv
    from groq import Groq

    load_dotenv()
    key = os.getenv("GROQ_API_KEY")
    if not key:
        raise SystemExit("Thiếu GROQ_API_KEY trong .env")
    client = Groq(api_key=key)

    def call(prompt):
        for attempt in range(1, 4):
            try:
                resp = client.chat.completions.create(
                    model=model_name, temperature=1.0,
                    reasoning_effort="low", max_completion_tokens=2048,
                    messages=[{"role": "user", "content": prompt}])
                content = resp.choices[0].message.content or ""
                if not content.strip():  # model suy luận hết token: lỗi hạ tầng, không phải model sai
                    raise ValueError("output rỗng")
                return content
            except Exception as e:  # lỗi mạng, rate limit, 5xx, output rỗng
                print(f"  [lỗi API lần {attempt}] {type(e).__name__}: {str(e)[:120]}")
                time.sleep(10 * attempt)
        return None

    return call


# ------------------------------------------------------------------- thống kê
def read_jsonl(path):
    if not path.exists():
        return []
    with path.open(encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def compute_stats():
    kept = read_jsonl(DATA / "dataset.jsonl")
    rej = read_jsonl(DATA / "rejected.jsonl")
    per_task = {}
    for rec in kept + rej:
        per_task.setdefault(rec["task_seed"], []).append(rec["passed"])
    stats = {
        "generated": len(kept) + len(rej),
        "kept": len(kept),
        "rejected": len(rej),
        "reject_reasons": dict(Counter(c for r in rej for c in r["reasons"])),
        "by_model": dict(Counter(r["model"] for r in kept + rej)),
        "tasks": len(per_task),
        "tasks_all_pass": sum(1 for v in per_task.values() if all(v)),
        "tasks_all_fail": sum(1 for v in per_task.values() if not any(v)),
        "tasks_mixed": sum(1 for v in per_task.values() if any(v) and not all(v)),
    }
    DATA.mkdir(exist_ok=True)
    (DATA / "stats.json").write_text(json.dumps(stats, ensure_ascii=False, indent=2), encoding="utf-8")
    return stats


# ----------------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", choices=["mock", "groq", "gemini"], default="groq")
    ap.add_argument("--tasks", type=int, default=20)
    ap.add_argument("--k", type=int, default=4, help="số lượt mỗi task")
    ap.add_argument("--seed0", type=int, default=1000)
    ap.add_argument("--n-meetings", type=int, default=6)
    ap.add_argument("--n-people", type=int, default=4)
    ap.add_argument("--slack", type=int, default=30)
    ap.add_argument("--max-calls", type=int, default=0, help="giới hạn số lần gọi model, 0 = không giới hạn")
    ap.add_argument("--sleep", type=float, default=4.0, help="giây nghỉ giữa các lần gọi gemini")
    ap.add_argument("--append", action="store_true", help="ghi nối vào file cũ thay vì ghi đè")
    ap.add_argument("--stats", action="store_true", help="chỉ tính lại số liệu từ file hiện có")
    args = ap.parse_args()

    if args.stats:
        print(json.dumps(compute_stats(), ensure_ascii=False, indent=2))
        return

    label, remote = "mock", None
    if args.model in ("groq", "gemini"):
        from dotenv import load_dotenv
        load_dotenv()
        if args.model == "groq":
            label = os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile")
            remote = make_groq(label)
        else:
            label = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")
            remote = make_gemini(label)

    DATA.mkdir(exist_ok=True)
    mode = "a" if args.append else "w"
    env = SchedulerEnv(args.n_meetings, args.n_people, args.slack)
    rng = random.Random(args.seed0)
    calls = api_errors = 0
    stop = False

    with (DATA / "dataset.jsonl").open(mode, encoding="utf-8") as fk, \
         (DATA / "rejected.jsonl").open(mode, encoding="utf-8") as fr:
        for t in range(args.tasks):
            seed = args.seed0 + t
            obs = env.reset(seed)
            for j in range(args.k):
                if args.max_calls and calls >= args.max_calls:
                    stop = True
                    break
                if remote:
                    if calls:
                        time.sleep(args.sleep)
                    out = remote(obs["prompt"])
                    calls += 1
                    if out is None:
                        api_errors += 1
                        continue
                else:
                    out = mock_model(obs["task"], rng)
                    calls += 1
                env.done = False  # cho phép chấm nhiều lượt trên cùng một task
                _, _, res = env.step(out)
                rec = {"task_seed": seed, "sample": j, "model": label, "task": obs["task"],
                       "prompt": obs["prompt"], "output": out, "passed": res["passed"],
                       "reasons": res["reasons"], "details": res["details"]}
                f = fk if res["passed"] else fr
                f.write(json.dumps(rec, ensure_ascii=False) + "\n")
                f.flush()
            if stop:
                break

    stats = compute_stats()
    print(json.dumps(stats, ensure_ascii=False, indent=2))
    print(f"số lần gọi model: {calls}, lỗi API: {api_errors}")
    print(f"mã lý do có thể gặp: {ALL_CODES}")


if __name__ == "__main__":
    main()
