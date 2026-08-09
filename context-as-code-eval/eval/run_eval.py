"""Run the full trial matrix; each trial is an isolated subprocess."""

import argparse
import itertools
import json
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))

from gen_state import generate
from tasks import build_tasks


def run_one(cond, scale, task, rep):
    trial_id = f"{cond}_{scale}_{task}_r{rep}"
    sub = "results/round2" if scale == "xl" else "results"
    out = os.path.join(ROOT, sub, f"{trial_id}.json")
    if os.path.exists(out):
        return trial_id, "cached"
    cmd = [sys.executable, os.path.join(ROOT, "eval", "run_trial.py"),
           "--cond", cond, "--scale", scale, "--task", task, "--rep", str(rep)]
    p = subprocess.run(cmd, capture_output=True, text=True, timeout=400)
    if p.returncode != 0:
        return trial_id, f"ERROR rc={p.returncode}: {p.stderr[-300:]}"
    return trial_id, p.stdout.strip()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--conds", default="A,B,C")
    ap.add_argument("--scales", default="small,large")
    ap.add_argument("--reps", type=int, default=3)
    ap.add_argument("--workers", type=int, default=4)
    args = ap.parse_args()

    task_ids = {s: [t["id"] for t in build_tasks(generate(s, 7))]
                for s in args.scales.split(",")}
    jobs = [(c, s, t, r)
            for c in args.conds.split(",")
            for s in args.scales.split(",")
            for t in task_ids[s]
            for r in range(args.reps)]
    print(f"{len(jobs)} trials, {args.workers} workers")

    done = 0
    with ThreadPoolExecutor(max_workers=args.workers) as ex:
        futs = {ex.submit(run_one, *j): j for j in jobs}
        for fut in as_completed(futs):
            done += 1
            trial_id, msg = fut.result()
            print(f"[{done}/{len(jobs)}] {trial_id}: {msg}", flush=True)


if __name__ == "__main__":
    main()
