"""Condition D: the agent IS an IPython session.

No tool-call protocol: plain chat completions where every assistant message is
the next input cell and every reply is that cell's output. The cells execute in
a real IPython kernel - inside Docker with the trial dir mounted (sandbox mode)
or directly on the host (bare mode).
"""

import json
import os
import queue
import subprocess
import sys
import threading
import time
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "src")
sys.path.insert(0, SRC)

from render2 import SYS_D, EXPLORE_D
from score import extract_answer

MODEL = "deepseek/deepseek-v4-flash"
MAX_TURNS = 12
CELL_TIMEOUT = 90


class Kernel:
    def __init__(self, workdir, sandbox):
        if sandbox == "docker":
            cmd = ["docker", "run", "-i", "--rm", "--network", "none",
                   "-v", f"{workdir}:/work", "-v", f"{SRC}:/src:ro", "-w", "/work",
                   "ctx-ipy:latest", "python3", "/src/ikernel.py"]
        else:
            cmd = [os.path.join(ROOT, ".venv", "bin", "python3"),
                   os.path.join(SRC, "ikernel.py")]
        self.err = open(os.path.join(workdir, "ikernel.err"), "w")
        self.proc = subprocess.Popen(cmd, cwd=workdir, text=True,
                                     stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                     stderr=self.err)
        self.q = queue.Queue()
        threading.Thread(target=self._read, daemon=True).start()
        self.seq = 0

    def _read(self):
        for line in self.proc.stdout:
            self.q.put(line)

    def run(self, code):
        self.seq += 1
        self.proc.stdin.write(json.dumps({"id": str(self.seq), "code": code}) + "\n")
        self.proc.stdin.flush()
        return json.loads(self.q.get(timeout=CELL_TIMEOUT))

    def close(self):
        self.proc.kill()
        self.err.close()


def strip_fences(text):
    t = text.strip()
    if t.startswith("```"):
        t = t.split("\n", 1)[1] if "\n" in t else ""
        if t.rstrip().endswith("```"):
            t = t.rstrip()[:-3]
    return t.strip()


def complete(messages, log_path):
    body = {"model": MODEL, "messages": messages}
    req = urllib.request.Request(
        "https://openrouter.ai/api/v1/chat/completions",
        data=json.dumps(body).encode(),
        headers={"Authorization": f"Bearer {os.environ['OPENAI_API_KEY']}",
                 "Content-Type": "application/json"})
    raw = urllib.request.urlopen(req, timeout=120).read().decode()
    with open(log_path, "a") as f:
        f.write(raw + "\n")
    return json.loads(raw)


def run_d(question, workdir, sandbox):
    agg = {"input": 0, "output": 0, "cacheRead": 0, "reasoning": 0, "cost": 0.0,
           "turns": 0, "tool_calls": 0, "tool_errors": 0}
    t0 = time.time()
    kernel = Kernel(workdir, sandbox)
    log_path = os.path.join(workdir, "d_api.jsonl")
    transcript_path = os.path.join(workdir, "d_transcript.txt")
    try:
        messages = [{"role": "system", "content": SYS_D}]
        cell_no = 0
        for code in EXPLORE_D:
            resp = kernel.run(code)
            assert resp["ok"], f"exploration failed: {code}\n{resp['output']}"
            cell_no += 1
            messages.append({"role": "assistant", "content": code})
            messages.append({"role": "user", "content": resp["output"]})
        messages.append({"role": "user", "content": f"Task: {question}"})

        final_text = None
        for _ in range(MAX_TURNS):
            api = complete(messages, log_path)
            m = api["choices"][0]["message"]
            u = api["usage"]
            cached = u.get("prompt_tokens_details", {}).get("cached_tokens", 0)
            agg["input"] += u["prompt_tokens"] - cached
            agg["cacheRead"] += cached
            agg["output"] += u["completion_tokens"]
            agg["cost"] += u.get("cost", 0.0)
            agg["turns"] += 1
            text = strip_fences(m.get("content") or "")
            if not text:
                continue  # provider returned empty content; retry the turn
            lines = [l for l in text.splitlines() if l.strip()]
            if len(lines) == 1 and lines[0].lstrip().startswith("ANSWER:"):
                final_text = text
                break
            # A reply mixing code and an ANSWER line is a premature guess:
            # run the code, drop the guess, let the output speak.
            code = "\n".join(l for l in text.splitlines()
                             if not l.lstrip().startswith("ANSWER:"))
            try:
                resp = kernel.run(code)
            except queue.Empty:
                resp = {"ok": False, "output": f"[cell timed out after {CELL_TIMEOUT}s]"}
            agg["tool_calls"] += 1
            if not resp["ok"]:
                agg["tool_errors"] += 1
            cell_no += 1
            messages.append({"role": "assistant", "content": code})
            messages.append({"role": "user", "content": resp["output"]})
            if extract_answer(resp["output"]) is not None:
                final_text = resp["output"]
                break
        with open(transcript_path, "w") as f:
            for msg in messages:
                f.write(f"--- {msg['role']} ---\n{msg['content']}\n")
            if final_text:
                f.write(f"--- final ---\n{final_text}\n")
        return agg, final_text, time.time() - t0, False
    finally:
        kernel.close()
