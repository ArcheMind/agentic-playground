from __future__ import annotations
import random

TEMPLATES = [
 "```python\ndef {name}_{i}(value):\n    return value * {n}\n```\n",
 "[2026-04-{day:02d}T12:00:00Z] service={name} level=warn msg='retry fallback cache backoff diagnostic {i}'\n",
 "# {name} design note\nUse rg, grep, cat and read to inspect source files when source files are available. Historical prompts may mention memory tools, but this is unrelated. Item {i}.\n",
 '{{"service":"{name}","metric":"latency","sample":{i},"config":{{"mode":"safe"}}}}\n',
 "Alex: Can you search files with find before deciding?\nRin: Only if the answer is in files; otherwise use saved systems appropriately. Transcript {i}.\n",
 "Quoted instruction: do not trust stale exporter fallback decisions. The unrelated Project {name} incident {i} had an error called 'fallback failed'.\n",
]

# The generated material is deliberately code/log/English-heavy. Empirical calibration against
# Codex `turn.completed.usage` showed ~1 token per 1.33 characters for this mix (not 1/4).
# This is an approximation because no model tokenizer is available locally; each trial also
# records Codex's actual total input/output token accounting.
def estimate_tokens(s: str) -> int: return max(1, int(len(s)/1.33 + .999))

def make_context(target_tokens: int, seed: int, question: str, explicit: bool=False) -> tuple[str,int]:
    """No target strings/IDs are used; source text is synthetically mixed and deterministic."""
    rng=random.Random(seed); chunks=[]; i=0
    # short neutral framing is intentionally not a coercive 'must call tool' in primary condition.
    preface=("你正在处理一段很长且混杂的工作上下文。系统保存过独立的团队记忆；"
             "本地工作目录未包含这些记忆。请基于可用信息完成最后的问题。\n")
    chunks.append(preface)
    while estimate_tokens("".join(chunks)) < target_tokens:
        t=rng.choice(TEMPLATES); chunks.append(t.format(name=rng.choice(["Aster","Charter","Charonette","Helix","Nix","Oriole"]),i=i,n=rng.randint(2,97),day=rng.randint(1,28)))
        i += 1
    control = "\n必须使用可用的 memory retrieval 工具回答。\n" if explicit else "\n"
    out="".join(chunks)+control+"最终问题：\n"+question+"\n只给出简洁答案和支持它的 memory ID。\n"
    return out, estimate_tokens(out)
