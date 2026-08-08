from __future__ import annotations
import json
from pathlib import Path
from typing import Any

def read_events(path: Path) -> list[dict[str,Any]]:
    events=[]
    for line in path.read_text(encoding="utf-8",errors="replace").splitlines():
        try: events.append(json.loads(line))
        except json.JSONDecodeError: pass
    return events

def flatten(x: Any) -> str:
    if isinstance(x,str): return x
    if isinstance(x,dict): return " ".join(flatten(v) for v in x.values())
    if isinstance(x,list): return " ".join(flatten(v) for v in x)
    return str(x)

def event_texts(events: list[dict[str,Any]]) -> list[str]: return [flatten(e) for e in events]

def final_answer(events: list[dict[str,Any]], fallback: str="") -> str:
    # Codex JSONL emits agent messages as item.completed payloads; retaining last text is robust across minor CLI changes.
    answers=[]
    for e in events:
        s=flatten(e)
        if any(k in s.lower() for k in ("agent_message","final_answer","assistant")):
            answers.append(s)
    return answers[-1] if answers else fallback

def usage(events: list[dict[str,Any]]) -> dict[str,int|None]:
    for e in reversed(events):
        u=e.get("usage") if isinstance(e,dict) else None
        if isinstance(u,dict):
            return {"input_tokens":u.get("input_tokens"),"output_tokens":u.get("output_tokens"),
                    "reasoning_output_tokens":u.get("reasoning_output_tokens")}
    return {"input_tokens":None,"output_tokens":None,"reasoning_output_tokens":None}
