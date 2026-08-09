"""Round-2 renderers: offloaded JSONL dataset, tail-only context.

B variants:
  opt   - variable-idiom exploration (collections bound once, later calls refer
          to names only) + batching system prompt.
  plain - round-1 style: no bindings, verbose repeated expressions, v1 prompt.
"""

import os

from kernel import run_block
from render import PROTOCOL, SYS_B, SYS_C

SYS_A2 = (
    "You are a data-analysis agent working in a directory that contains a "
    "project-management dataset stored as JSONL files. The dataset is far too "
    "large to read whole; use the read and bash tools to inspect and compute.\n\n"
    + PROTOCOL
)

SYS_B2 = (
    "You are an agent operating inside a live IPython session whose working "
    "directory contains a project-management dataset stored as JSONL files. "
    "Your only tool is `eval`, which evaluates Python code in that session. "
    "Every variable defined earlier in the session (including the loaded "
    "collections and the load() helper) is still available.\n"
    "Work efficiently:\n"
    "- Do as much as possible in a single eval: combine filtering, joins and "
    "aggregation into one call instead of many small steps.\n"
    "- Bind intermediate results to short variables and refer to them by name; "
    "never re-paste data literals that already exist in the session.\n"
    "- Avoid displaying large values; print only what you need to see.\n\n"
    + PROTOCOL
)

SYS_B0 = SYS_B  # round-1 wording, unchanged control
SYS_C2 = SYS_C

SKILL_DOC2 = """## Dataset skill

Files in ./data/ (JSONL: one JSON object per line):
- teams.jsonl: {id, name, focus, lead_id}
- users.jsonl: {id, name, email, role, team_id, joined, last_login}
- projects.jsonl: {id, name, team_id, status, priority, started}
- tasks.jsonl: {id, project_id, assignee_id, title, status, estimate_hours, tags, created, completed}
- events.jsonl: {id, ts, actor_id, entity, entity_id, action}

Conventions:
- IDs reference across files: task.project_id -> projects.id, task.assignee_id -> users.id,
  user.team_id -> teams.id, team.lead_id -> users.id, event.entity_id -> tasks.id,
  event.actor_id -> users.id.
- task.status is one of: todo, in_progress, review, blocked, done.
- event.action is one of: created, status_changed, commented, reassigned.
- Timestamps are ISO 8601 strings; they compare correctly as strings.

How to query (bash tool):
- python3 one-liners, e.g.:
  python3 -c "import json; ts=[json.loads(l) for l in open('data/tasks.jsonl')]; print(sum(1 for t in ts if t['status']=='done'))"
- jq, e.g.:
  jq -s '[.[] | select(.status=="done")] | length' data/tasks.jsonl
"""

COLLS = ["teams", "users", "projects", "tasks", "events"]

EXPLORE_OPT = [
    "import json, os\nsorted(os.listdir('data'))",
    "def load(name):\n"
    "    return [json.loads(l) for l in open(f'data/{name}.jsonl')]\n"
    "\n"
    "teams, users, projects, tasks, events = (load(n) for n in "
    "['teams', 'users', 'projects', 'tasks', 'events'])\n"
    "len(teams), len(users), len(projects), len(tasks), len(events)",
    "tasks[-2:]",
    "events[-2:]",
    "users[-1:]",
    "projects[-1:]",
    "teams[-1:]",
    "sorted({t['status'] for t in tasks}), sorted({e['action'] for e in events})",
]

EXPLORE_PLAIN = [
    "import json, os\nsorted(os.listdir('data'))",
    "sum(1 for _ in open('data/teams.jsonl')), sum(1 for _ in open('data/users.jsonl')), "
    "sum(1 for _ in open('data/projects.jsonl')), sum(1 for _ in open('data/tasks.jsonl')), "
    "sum(1 for _ in open('data/events.jsonl'))",
    "[json.loads(l) for l in open('data/tasks.jsonl')][-2:]",
    "[json.loads(l) for l in open('data/events.jsonl')][-2:]",
    "[json.loads(l) for l in open('data/users.jsonl')][-1:]",
    "[json.loads(l) for l in open('data/projects.jsonl')][-1:]",
    "[json.loads(l) for l in open('data/teams.jsonl')][-1:]",
    "sorted({json.loads(l)['status'] for l in open('data/tasks.jsonl')}), "
    "sorted({json.loads(l)['action'] for l in open('data/events.jsonl')})",
]


SYS_D = (
    "You are operating a live IPython session; the working directory contains a "
    "project-management dataset stored as JSONL files. Shell commands work with "
    "the ! prefix. The conversation is the session: your messages are input "
    "cells, the replies are their outputs, and the namespace persists.\n"
    "Reply with ONLY the raw code for the next input cell - no prose outside "
    "the code, no code fences. If you want to think, plan or explain, write it "
    "as # comments inside the cell.\n"
    "Work efficiently: do as much as possible per cell, bind intermediates to "
    "short names and reuse them, avoid displaying large values.\n"
    "When the answer value has appeared in a cell output, reply with only one "
    "final line of exactly this form (no code): ANSWER: <value>\n"
    "If the answer is multiple items, comma-separate them.\n"
    "Never guess and never mix code and the ANSWER line in one reply: the "
    "answer must come from executed output, not from your head."
)

# Same information as EXPLORE_OPT; first cell demonstrates native shell access.
EXPLORE_D = ["!ls data", "import json\n" + EXPLORE_OPT[1]] + EXPLORE_OPT[2:]

# Demonstration-over-instruction variant: one-line system prompt; the rules
# (comment-as-thinking, batched cells, answer-from-output, pure-ANSWER final
# reply) are shown by a worked warm-up exchange in the prefix instead of told.
SYS_D_MIN = ("You are in a live IPython session. "
             "Each of your messages is the next input cell. "
             "When the task is answered, reply with exactly one line: "
             "ANSWER: <value>")
DEMO_TASK = "Task: Which team (give its name) owns the project with id P01?"
DEMO_CELL = ("# find the team that owns P01\n"
             "tid = next(p['team_id'] for p in projects if p['id'] == 'P01')\n"
             "next(t['name'] for t in teams if t['id'] == tid)")


def run_exploration2(workdir, codes):
    """Execute exploration in workdir; returns (code, output) pairs."""
    prev = os.getcwd()
    os.chdir(workdir)
    try:
        ns = {"__name__": "__main__"}
        pairs = []
        for code in codes:
            ok, out = run_block(code, ns)
            assert ok, f"exploration failed: {code}\n{out}"
            pairs.append((code, out))
        return pairs
    finally:
        os.chdir(prev)


def init_code(codes):
    return "\n\n".join(codes)


def tail_lines(workdir, name, n):
    with open(os.path.join(workdir, "data", f"{name}.jsonl")) as f:
        lines = f.readlines()
    return len(lines), [l.rstrip("\n") for l in lines[-n:]]


def render_a2_prompt(workdir, question):
    parts = [SKILL_DOC2, "Dataset overview (files are much larger than shown):"]
    for name in COLLS:
        n_tail = 2 if name in ("tasks", "events") else 1
        count, tail = tail_lines(workdir, name, n_tail)
        parts.append(f"### data/{name}.jsonl — {count} lines, last {n_tail}:\n" + "\n".join(tail))
    parts.append(f"Task: {question}")
    return "\n\n".join(parts)
