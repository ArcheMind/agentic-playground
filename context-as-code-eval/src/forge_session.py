"""Build a forged pi session file: after the system prompt, every assistant
message is an eval() tool call whose result was actually produced by the kernel."""

import hashlib
import json

MODEL = "deepseek/deepseek-v4-flash"
ZERO_USAGE = {"input": 0, "output": 0, "cacheRead": 0, "cacheWrite": 0, "totalTokens": 0,
              "cost": {"input": 0, "output": 0, "cacheRead": 0, "cacheWrite": 0, "total": 0}}
BASE_MS = 1754640000000  # fixed; only ordering matters


def _uuid(tag):
    h = hashlib.sha256(tag.encode()).hexdigest()
    return f"{h[:8]}-{h[8:12]}-{h[12:16]}-{h[16:20]}-{h[20:32]}"


def forge(pairs, cwd, tag):
    ms = BASE_MS
    lines = [{"type": "session", "version": 3, "id": _uuid(tag),
              "timestamp": "2026-08-08T10:00:00.000Z", "cwd": cwd}]
    parent = None
    for i, (code, out) in enumerate(pairs):
        ms += 2000
        iso = f"2026-08-08T10:00:{(i * 2) % 60:02d}.000Z"
        call_id = f"call_forged_{i:04d}"
        aid, rid = f"a{i:07x}", f"b{i:07x}"
        lines.append({
            "type": "message", "id": aid, "parentId": parent, "timestamp": iso,
            "message": {
                "role": "assistant",
                "content": [{"type": "toolCall", "id": call_id, "name": "eval",
                             "arguments": {"code": code}}],
                "api": "openai-completions", "provider": "openrouter", "model": MODEL,
                "usage": ZERO_USAGE, "stopReason": "toolUse", "timestamp": ms,
            },
        })
        lines.append({
            "type": "message", "id": rid, "parentId": aid, "timestamp": iso,
            "message": {
                "role": "toolResult", "toolCallId": call_id, "toolName": "eval",
                "content": [{"type": "text", "text": out}],
                "isError": False, "timestamp": ms + 100,
            },
        })
        parent = rid
    return lines


def write_forged(pairs, cwd, tag, path):
    with open(path, "w") as f:
        for line in forge(pairs, cwd, tag):
            f.write(json.dumps(line) + "\n")
