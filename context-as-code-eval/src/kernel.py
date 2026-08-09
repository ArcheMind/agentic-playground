"""Persistent Python eval kernel with IPython display semantics.

Protocol: one JSON request per stdin line {"id", "code"} -> one JSON response
per stdout line {"id", "ok", "output"}. Raw requests/responses are logged to
stderr so every external exchange is auditable.
"""

import argparse
import ast
import contextlib
import io
import json
import sys
import traceback

MAXLEN = 16000


def run_block(code, ns):
    buf = io.StringIO()
    try:
        tree = ast.parse(code, mode="exec")
    except SyntaxError:
        return False, "".join(traceback.format_exception_only(*sys.exc_info()[:2]))
    last_expr = None
    if tree.body and isinstance(tree.body[-1], ast.Expr):
        last_expr = ast.Expression(tree.body.pop(-1).value)
    try:
        with contextlib.redirect_stdout(buf):
            if tree.body:
                exec(compile(tree, "<eval>", "exec"), ns)
            value = eval(compile(last_expr, "<eval>", "eval"), ns) if last_expr else None
    except Exception:
        etype, evalue, tb = sys.exc_info()
        frames = traceback.format_tb(tb)[1:]  # drop the kernel's own frame
        return False, buf.getvalue() + "Traceback (most recent call last):\n" + \
            "".join(frames) + "".join(traceback.format_exception_only(etype, evalue))
    out = buf.getvalue()
    if value is not None:
        if out and not out.endswith("\n"):
            out += "\n"
        out += repr(value)
    return True, out or "(no output)"


def clip(s):
    if len(s) > MAXLEN:
        return s[:MAXLEN] + f"\n...[output truncated, {len(s)} chars total]"
    return s


def make_namespace(state):
    ns = {"__name__": "__main__"}
    ns.update(state)
    return ns


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--state")
    ap.add_argument("--init", help="python file exec'd into the namespace at boot, "
                                   "replaying the forged exploration so runtime state "
                                   "matches the claimed history")
    args = ap.parse_args()
    ns = make_namespace({})
    if args.state:
        with open(args.state) as f:
            ns = make_namespace(json.load(f))
    if args.init:
        with open(args.init) as f:
            exec(compile(f.read(), args.init, "exec"), ns)
    for line in sys.stdin:
        if not line.strip():
            continue
        req = json.loads(line)
        print(f"[kernel] req: {json.dumps(req)[:1000]}", file=sys.stderr, flush=True)
        ok, out = run_block(req["code"], ns)
        resp = {"id": req["id"], "ok": ok, "output": clip(out)}
        print(f"[kernel] resp: {json.dumps(resp)[:1000]}", file=sys.stderr, flush=True)
        sys.stdout.write(json.dumps(resp) + "\n")
        sys.stdout.flush()


if __name__ == "__main__":
    main()
