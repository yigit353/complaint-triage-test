#!/usr/bin/env python3
"""python3 run.py --setup jev --task decide [--limit N] [--workers 8]  ->  runs/<setup>_<task>.jsonl

Append-only, resume by id. Only the email text goes into a request; gold stays in data/emails.jsonl.
"""
import argparse, json, threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import models as m

HERE = Path(__file__).resolve().parent
SETUPS = {
    "decide": {"jev": m.decide_jev, "clef": m.decide_clef("clef"), "clef-flash": m.decide_clef("clef-flash"),
               "clef-2": m.decide_clef("clef-2"), "clef-omni": m.decide_clef("clef-omni"), "claude-haiku": m.decide_claude},
    "extract": {"clairic": m.extract_clairic("clairic"), "clairic-flash": m.extract_clairic("clairic-flash"), "claude-haiku": m.extract_claude},
}


def run(setup, task, limit=0, workers=8, src=HERE / "data/emails.jsonl", out_dir=HERE / "runs"):
    fn = SETUPS[task][setup]
    out = out_dir / f"{setup}_{task}.jsonl"
    out.parent.mkdir(exist_ok=True)
    done = {json.loads(l)["id"] for l in out.read_text().splitlines() if l.strip()} if out.exists() else set()
    rows = [json.loads(l) for l in src.read_text().splitlines() if l.strip()]
    todo = [r for r in (rows[:limit] if limit else rows) if r["id"] not in done]
    lock = threading.Lock()

    def one(r):
        try:
            res = fn(r["email"])
        except Exception as e:  # leave no row, so a rerun retries it
            print(f"{r['id']} FAILED {e}", flush=True)
            return
        with lock, out.open("a") as f:
            f.write(json.dumps({"id": r["id"], "setup": setup, "task": task, **res}) + "\n")
        print(f"{r['id']} ok {res['latency_s']:.2f}s", flush=True)

    with ThreadPoolExecutor(workers) as ex:
        list(ex.map(one, todo))
    print(f"{len(todo)} requested, file {out}")


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("--setup", required=True)
    a.add_argument("--task", required=True, choices=SETUPS)
    a.add_argument("--limit", type=int, default=0)
    a.add_argument("--workers", type=int, default=8)
    a.add_argument("--rep", type=int, default=1, help="repeat number; 2+ writes to runs/rep<N>/")
    a = a.parse_args()
    if a.setup not in SETUPS[a.task]:
        raise SystemExit(f"setup {a.setup} not for {a.task}: {list(SETUPS[a.task])}")
    run(a.setup, a.task, a.limit, a.workers, out_dir=HERE / "runs" if a.rep == 1 else HERE / f"runs/rep{a.rep}")
