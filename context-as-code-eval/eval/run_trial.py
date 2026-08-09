"""Run one trial of one condition and write a scored record.

Conditions:
  A: pi agent, built-in read/bash tools, JSON files + skill doc context.
  B: pi agent, single `eval` tool, forged IPython-session context.
  C: one chat completion, IPython transcript context, generated code executed
     once by the harness; no retry.
"""

import argparse
import json
import os
import re
import subprocess
import sys
import time
import urllib.error
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))

from gen_state import generate, write_jsonl
from tasks import build_tasks
from render import (SYS_A, SYS_B, SYS_C, run_exploration, render_a_prompt,
                    render_c_user, write_a_workdir)
from render2 import (SYS_A2, SYS_B2, SYS_B0, SYS_C2, EXPLORE_OPT, EXPLORE_PLAIN,
                     run_exploration2, init_code, render_a2_prompt)
from forge_session import write_forged
from kernel import make_namespace, run_block
from score import extract_answer, is_correct

MODEL = "deepseek/deepseek-v4-flash"
STATE_SEED = 7
PI_TIMEOUT = 300

PI_BASE = ["pi", "-p", "-a", "--mode", "json", "--no-context-files", "--no-skills",
           "--no-prompt-templates", "--provider", "openrouter", "--model", MODEL,
           "--api-key", os.environ["OPENAI_API_KEY"]]


def parse_pi_events(path):
    """Aggregate usage over assistant messages produced by this run only."""
    agg = {"input": 0, "output": 0, "cacheRead": 0, "reasoning": 0, "cost": 0.0,
           "turns": 0, "tool_calls": 0, "tool_errors": 0}
    final_text = None
    for line in open(path):
        line = line.strip()
        if not line:
            continue
        e = json.loads(line)
        if e.get("type") != "message_end":
            continue
        m = e["message"]
        if m["role"] == "assistant":
            u = m["usage"]
            agg["input"] += u["input"]
            agg["output"] += u["output"]
            agg["cacheRead"] += u["cacheRead"]
            agg["reasoning"] += u.get("reasoning", 0)
            agg["cost"] += u["cost"]["total"]
            agg["turns"] += 1
            texts = [c["text"] for c in m["content"] if c["type"] == "text"]
            if texts:
                final_text = "\n".join(texts)
            agg["tool_calls"] += sum(1 for c in m["content"] if c["type"] == "toolCall")
        elif m["role"] == "toolResult" and m.get("isError"):
            agg["tool_errors"] += 1
    return agg, final_text


def run_pi(cmd, cwd, env, workdir, question):
    out_path = os.path.join(workdir, "run.jsonl")
    err_path = os.path.join(workdir, "run.err")
    t0 = time.time()
    timeout = False
    with open(out_path, "w") as out, open(err_path, "w") as err:
        try:
            subprocess.run(cmd + [question], cwd=cwd, env=env, stdout=out, stderr=err,
                           timeout=PI_TIMEOUT, check=False)
        except subprocess.TimeoutExpired:
            timeout = True
    agg, final_text = parse_pi_events(out_path)
    return agg, final_text, time.time() - t0, timeout


def run_a(state, scale, question, workdir):
    write_a_workdir(state, workdir)
    prompt = render_a_prompt(state, scale, question)
    with open(os.path.join(workdir, "prompt.txt"), "w") as f:
        f.write(prompt)
    cmd = PI_BASE + ["--no-extensions", "--no-session", "--tools", "read,bash",
                     "--system-prompt", SYS_A]
    env = dict(os.environ)
    return run_pi(cmd, workdir, env, workdir, prompt)


def run_b(state, scale, question, workdir):
    state_path = os.path.join(workdir, "state.json")
    with open(state_path, "w") as f:
        json.dump(state, f)
    pairs = run_exploration(state, scale)
    session_path = os.path.join(workdir, "session.jsonl")
    write_forged(pairs, workdir, os.path.basename(workdir), session_path)
    cmd = PI_BASE + ["-ne", "-e", os.path.join(ROOT, "ext", "eval-tool.ts"),
                     "--no-builtin-tools", "--session", session_path,
                     "--system-prompt", SYS_B]
    env = dict(os.environ,
               PI_EVAL_KERNEL=os.path.join(ROOT, "src", "kernel.py"),
               PI_EVAL_STATE=state_path)
    return run_pi(cmd, workdir, env, workdir, question)


CODE_BLOCK_RE = re.compile(r"```(?:python)?\s*\n(.*?)```", re.DOTALL)


def run_c(state, scale, question, workdir):
    pairs = run_exploration(state, scale)
    body = {"model": MODEL,
            "messages": [{"role": "system", "content": SYS_C},
                         {"role": "user", "content": render_c_user(pairs, question)}]}
    with open(os.path.join(workdir, "c_request.json"), "w") as f:
        json.dump(body, f, indent=1)
    req = urllib.request.Request(
        "https://openrouter.ai/api/v1/chat/completions",
        data=json.dumps(body).encode(),
        headers={"Authorization": f"Bearer {os.environ['OPENAI_API_KEY']}",
                 "Content-Type": "application/json"})
    t0 = time.time()
    raw = None
    for attempt in range(3):  # transport retries only; the completion itself is single-shot
        try:
            raw = urllib.request.urlopen(req, timeout=PI_TIMEOUT).read().decode()
            break
        except urllib.error.HTTPError as e:
            if e.code < 500 or attempt == 2:
                raise
            time.sleep(5)
    with open(os.path.join(workdir, "c_response.json"), "w") as f:
        f.write(raw)
    resp = json.loads(raw)
    text = resp["choices"][0]["message"]["content"]
    u = resp["usage"]
    cached = u.get("prompt_tokens_details", {}).get("cached_tokens", 0)
    agg = {"input": u["prompt_tokens"] - cached, "output": u["completion_tokens"],
           "cacheRead": cached, "reasoning": 0, "cost": u.get("cost", 0.0),
           "turns": 1, "tool_calls": 0, "tool_errors": 0}

    m = CODE_BLOCK_RE.search(text)
    if not m:
        agg["no_code"] = 1
        return agg, None, time.time() - t0, False
    ok, out = run_block(m.group(1), make_namespace(state))
    with open(os.path.join(workdir, "c_exec.txt"), "w") as f:
        f.write(f"ok={ok}\n{out}")
    if not ok:
        agg["tool_errors"] = 1
        return agg, None, time.time() - t0, False
    return agg, out, time.time() - t0, False


def run_a2(state, question, workdir):
    write_jsonl(state, os.path.join(workdir, "data"))
    prompt = render_a2_prompt(workdir, question)
    with open(os.path.join(workdir, "prompt.txt"), "w") as f:
        f.write(prompt)
    cmd = PI_BASE + ["--no-extensions", "--no-session", "--tools", "read,bash",
                     "--system-prompt", SYS_A2]
    return run_pi(cmd, workdir, dict(os.environ), workdir, prompt)


def run_b2(state, question, workdir, variant):
    write_jsonl(state, os.path.join(workdir, "data"))
    codes = EXPLORE_OPT if variant == "opt" else EXPLORE_PLAIN
    pairs = run_exploration2(workdir, codes)
    init_path = os.path.join(workdir, "init.py")
    with open(init_path, "w") as f:
        f.write(init_code(codes))
    session_path = os.path.join(workdir, "session.jsonl")
    write_forged(pairs, workdir, os.path.basename(workdir), session_path)
    sys_prompt = SYS_B2 if variant == "opt" else SYS_B0
    cmd = PI_BASE + ["-ne", "-e", os.path.join(ROOT, "ext", "eval-tool.ts"),
                     "--no-builtin-tools", "--session", session_path,
                     "--system-prompt", sys_prompt]
    env = dict(os.environ,
               PI_EVAL_KERNEL=os.path.join(ROOT, "src", "kernel.py"),
               PI_EVAL_INIT=init_path)
    env.pop("PI_EVAL_STATE", None)
    return run_pi(cmd, workdir, env, workdir, question)


def run_c2(state, question, workdir):
    write_jsonl(state, os.path.join(workdir, "data"))
    pairs = run_exploration2(workdir, EXPLORE_OPT)
    body = {"model": MODEL,
            "messages": [{"role": "system", "content": SYS_C2},
                         {"role": "user", "content": render_c_user(pairs, question)}]}
    with open(os.path.join(workdir, "c_request.json"), "w") as f:
        json.dump(body, f, indent=1)
    req = urllib.request.Request(
        "https://openrouter.ai/api/v1/chat/completions",
        data=json.dumps(body).encode(),
        headers={"Authorization": f"Bearer {os.environ['OPENAI_API_KEY']}",
                 "Content-Type": "application/json"})
    t0 = time.time()
    raw = None
    for attempt in range(3):
        try:
            raw = urllib.request.urlopen(req, timeout=PI_TIMEOUT).read().decode()
            break
        except urllib.error.HTTPError as e:
            if e.code < 500 or attempt == 2:
                raise
            time.sleep(5)
    with open(os.path.join(workdir, "c_response.json"), "w") as f:
        f.write(raw)
    resp = json.loads(raw)
    text = resp["choices"][0]["message"]["content"]
    u = resp["usage"]
    cached = u.get("prompt_tokens_details", {}).get("cached_tokens", 0)
    agg = {"input": u["prompt_tokens"] - cached, "output": u["completion_tokens"],
           "cacheRead": cached, "reasoning": 0, "cost": u.get("cost", 0.0),
           "turns": 1, "tool_calls": 0, "tool_errors": 0}
    m = CODE_BLOCK_RE.search(text)
    if not m:
        agg["no_code"] = 1
        return agg, None, time.time() - t0, False
    prev = os.getcwd()
    os.chdir(workdir)
    try:
        ns = {"__name__": "__main__"}
        exec(compile(init_code(EXPLORE_OPT), "<init>", "exec"), ns)
        ok, out = run_block(m.group(1), ns)
    finally:
        os.chdir(prev)
    with open(os.path.join(workdir, "c_exec.txt"), "w") as f:
        f.write(f"ok={ok}\n{out}")
    if not ok:
        agg["tool_errors"] = 1
        return agg, None, time.time() - t0, False
    return agg, out, time.time() - t0, False


def run_d2(state, question, workdir, sandbox):
    from d_agent import run_d
    write_jsonl(state, os.path.join(workdir, "data"))
    return run_d(question, workdir, sandbox)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cond", required=True, choices=["A", "B", "B0", "C", "D"])
    ap.add_argument("--scale", required=True, choices=["small", "large", "xl"])
    ap.add_argument("--sandbox", default="docker", choices=["docker", "bare"])
    ap.add_argument("--task", required=True)
    ap.add_argument("--rep", type=int, default=0)
    args = ap.parse_args()

    trial_id = f"{args.cond}_{args.scale}_{args.task}_r{args.rep}"
    workdir = os.path.join(ROOT, "workdirs", trial_id)
    os.makedirs(workdir, exist_ok=True)

    state = generate(args.scale, STATE_SEED)
    task = next(t for t in build_tasks(state) if t["id"] == args.task)

    if args.scale == "xl":
        runner = {"A": lambda s, q, w: run_a2(s, q, w),
                  "B": lambda s, q, w: run_b2(s, q, w, "opt"),
                  "B0": lambda s, q, w: run_b2(s, q, w, "plain"),
                  "C": lambda s, q, w: run_c2(s, q, w),
                  "D": lambda s, q, w: run_d2(s, q, w, args.sandbox)}[args.cond]
        agg, final_text, wall, timeout = runner(state, task["question"], workdir)
        results_dir = os.path.join(ROOT, "results", "round2")
    else:
        runner = {"A": run_a, "B": run_b, "C": run_c}[args.cond]
        agg, final_text, wall, timeout = runner(state, args.scale, task["question"], workdir)
        results_dir = os.path.join(ROOT, "results")

    answer = extract_answer(final_text)
    record = {
        "trial_id": trial_id, "cond": args.cond, "scale": args.scale,
        "task": args.task, "rep": args.rep,
        "question": task["question"], "gold": task["gold"],
        "answer_type": task["answer_type"],
        "final_text": final_text, "answer": answer,
        "correct": is_correct(answer, task["gold"], task["answer_type"]),
        "usage": agg, "wall_secs": round(wall, 1), "timeout": timeout,
    }
    os.makedirs(results_dir, exist_ok=True)
    out_path = os.path.join(results_dir, f"{trial_id}.json")
    with open(out_path, "w") as f:
        json.dump(record, f, indent=1)
    print(json.dumps({k: record[k] for k in
                      ["trial_id", "correct", "answer", "wall_secs", "timeout"]}))


if __name__ == "__main__":
    main()
