"""Real-IPython execution backend, same JSON-line protocol as kernel.py.

One request {"id", "code"} per stdin line -> one response {"id", "ok", "output"}
per stdout line. Runs cells through InteractiveShell, so !shell commands,
magics, Out[] history and real tracebacks all work. Raw exchanges are logged
to stderr.
"""

import json
import re
import sys

from IPython.core.interactiveshell import InteractiveShell
from IPython.utils.capture import capture_output

MAXLEN = 16000
ANSI_RE = re.compile(r"\x1b\[[0-9;]*m")


def clip(s):
    s = ANSI_RE.sub("", s)
    if len(s) > MAXLEN:
        return s[:MAXLEN] + f"\n...[output truncated, {len(s)} chars total]"
    return s


def main():
    shell = InteractiveShell.instance()
    shell.run_line_magic("colors", "NoColor")
    for line in sys.stdin:
        if not line.strip():
            continue
        req = json.loads(line)
        print(f"[ikernel] req: {json.dumps(req)[:1000]}", file=sys.stderr, flush=True)
        with capture_output() as cap:
            result = shell.run_cell(req["code"], store_history=True)
        # Expression results are already rendered into stdout by the displayhook
        # (with their Out[n] label) - do not append repr again.
        out = cap.stdout
        if cap.stderr:
            out += ("" if not out or out.endswith("\n") else "\n") + cap.stderr
        resp = {"id": req["id"], "ok": bool(result.success), "output": clip(out or "(no output)")}
        print(f"[ikernel] resp: {json.dumps(resp)[:1000]}", file=sys.stderr, flush=True)
        sys.stdout.write(json.dumps(resp) + "\n")
        sys.stdout.flush()


if __name__ == "__main__":
    main()
