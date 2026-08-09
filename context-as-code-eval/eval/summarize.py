"""Aggregate trial records into summary.json and report.md."""

import glob
import json
import os
import re
from statistics import mean, median

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def load(subdir=""):
    recs = []
    for path in sorted(glob.glob(os.path.join(ROOT, "results", subdir, "*_r[0-9].json"))):
        with open(path) as f:
            recs.append(json.load(f))
    return recs


def ctx_tokens(r):
    return r["usage"]["input"] + r["usage"]["cacheRead"]


def group_stats(recs):
    out = {}
    for r in recs:
        key = f"{r['cond']}_{r['scale']}"
        out.setdefault(key, []).append(r)
    stats = {}
    for key, rs in sorted(out.items()):
        stats[key] = {
            "n": len(rs),
            "accuracy": round(mean(r["correct"] for r in rs), 3),
            "ctx_tokens_mean": round(mean(ctx_tokens(r) for r in rs)),
            "ctx_tokens_median": round(median(ctx_tokens(r) for r in rs)),
            "out_tokens_mean": round(mean(r["usage"]["output"] for r in rs)),
            "cost_mean_usd": round(mean(r["usage"]["cost"] for r in rs), 6),
            "turns_mean": round(mean(r["usage"]["turns"] for r in rs), 2),
            "tool_calls_mean": round(mean(r["usage"]["tool_calls"] for r in rs), 2),
            "tool_error_trials": sum(1 for r in rs if r["usage"]["tool_errors"] > 0),
            "no_code_trials": sum(1 for r in rs if r["usage"].get("no_code")),
            "timeouts": sum(1 for r in rs if r["timeout"]),
            "wall_secs_mean": round(mean(r["wall_secs"] for r in rs), 1),
        }
    return stats


def task_matrix(recs):
    m = {}
    for r in recs:
        m.setdefault(r["task"], {}).setdefault(f"{r['cond']}_{r['scale']}", []).append(r["correct"])
    return {t: {k: f"{sum(v)}/{len(v)}" for k, v in sorted(cols.items())}
            for t, cols in sorted(m.items())}


def main():
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--round", type=int, default=1)
    args = ap.parse_args()
    subdir = "" if args.round == 1 else f"round{args.round}"
    recs = load(subdir)
    stats = group_stats(recs)
    tasks = task_matrix(recs)
    summary = {"trials": len(recs), "groups": stats, "per_task": tasks}
    out_dir = os.path.join(ROOT, "results", subdir)
    with open(os.path.join(out_dir, "summary.json"), "w") as f:
        json.dump(summary, f, indent=1)

    cols = ["n", "accuracy", "ctx_tokens_mean", "ctx_tokens_median", "out_tokens_mean",
            "cost_mean_usd", "turns_mean", "tool_calls_mean", "tool_error_trials",
            "no_code_trials", "timeouts", "wall_secs_mean"]
    lines = ["# Context-as-Code Eval Results", "", f"Trials: {len(recs)}", "",
             "| group | " + " | ".join(cols) + " |",
             "|" + "---|" * (len(cols) + 1)]
    for key, s in stats.items():
        lines.append(f"| {key} | " + " | ".join(str(s[c]) for c in cols) + " |")
    lines += ["", "## Per-task accuracy", ""]
    group_keys = sorted({k for cols_ in tasks.values() for k in cols_})
    lines += ["| task | " + " | ".join(group_keys) + " |",
              "|" + "---|" * (len(group_keys) + 1)]
    for t, cols_ in tasks.items():
        lines.append(f"| {t} | " + " | ".join(cols_.get(k, "-") for k in group_keys) + " |")
    report = "\n".join(lines) + "\n"
    with open(os.path.join(out_dir, "report.md"), "w") as f:
        f.write(report)
    print(report)


if __name__ == "__main__":
    main()
