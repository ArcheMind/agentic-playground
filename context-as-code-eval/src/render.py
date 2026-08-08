"""Renderers for the three conditions.

A: JSON data files + skill doc + inline overview (traditional CLI+skill).
B: forged IPython exploration (assistant eval calls + real outputs).
C: the same exploration rendered as a plain-text transcript for one-shot codegen.

All three expose the same information per scale; only the representation and
the operating interface differ.
"""

import json

from kernel import make_namespace, run_block, clip

PROTOCOL = (
    "When you have determined the answer, end your reply with a single final line "
    "of exactly this form:\nANSWER: <value>\n"
    "If the answer is multiple items, comma-separate them on that line. "
    "Do not write anything after that line."
)

SYS_A = (
    "You are a data-analysis agent working in a directory that contains a "
    "project-management dataset. Use the read and bash tools to inspect the data "
    "and compute answers.\n\n" + PROTOCOL
)

SYS_B = (
    "You are an agent operating inside a live IPython session preloaded with a "
    "project-management dataset. Your only tool is `eval`, which evaluates Python "
    "code in that session. Every variable shown earlier in the session is still "
    "defined and available to you.\n\n" + PROTOCOL
)

SYS_C = (
    "You are an expert Python programmer assisting with a live IPython session. "
    "Your entire reply must be exactly one ```python code block and nothing else. "
    "Never compute, guess, or state the answer yourself, even if the transcript "
    "seems to show enough data: the answer must be produced by running your code. "
    "The code will be executed inside the session shown in the transcript, where "
    "all variables remain defined. It must print exactly one line of the form:\n"
    "ANSWER: <value>\n"
    "If the answer is multiple items, comma-separate them."
)

EXPLORATION = {
    "small": [
        "dir()",
        "len(teams), len(users), len(projects), len(tasks), len(events)",
        "teams",
        "users",
        "projects",
        "tasks",
        "events",
    ],
    "large": [
        "dir()",
        "len(teams), len(users), len(projects), len(tasks), len(events)",
        "teams[:2]",
        "users[:2]",
        "projects[:2]",
        "tasks[:2]",
        "events[:2]",
        "sorted({t['status'] for t in tasks})",
        "sorted({p['status'] for p in projects})",
        "sorted({e['action'] for e in events})",
    ],
}

SKILL_DOC = """## Dataset skill

Files in ./data/:
- teams.json: [{id, name, focus, lead_id}]
- users.json: [{id, name, email, role, team_id, joined, last_login}]
- projects.json: [{id, name, team_id, status, priority, started}]
- tasks.json: [{id, project_id, assignee_id, title, status, estimate_hours, tags, created, completed}]
- events.json: [{id, ts, actor_id, entity, entity_id, action}]

Conventions:
- IDs reference across files: task.project_id -> projects.id, task.assignee_id -> users.id,
  user.team_id -> teams.id, team.lead_id -> users.id, event.entity_id -> tasks.id,
  event.actor_id -> users.id.
- task.status is one of: todo, in_progress, review, blocked, done.
- event.action is one of: created, status_changed, commented, reassigned.
- Timestamps are ISO 8601 strings; they compare correctly as strings.

How to query (bash tool):
- python3 one-liners, e.g.:
  python3 -c "import json; ts=json.load(open('data/tasks.json')); print(sum(1 for t in ts if t['status']=='done'))"
- jq, e.g.:
  jq '[.[] | select(.status=="done")] | length' data/tasks.json
"""


def run_exploration(state, scale):
    ns = make_namespace(state)
    pairs = []
    for code in EXPLORATION[scale]:
        ok, out = run_block(code, ns)
        assert ok, f"exploration failed: {code}\n{out}"
        pairs.append((code, clip(out)))
    return pairs


def render_transcript(pairs):
    parts = []
    for i, (code, out) in enumerate(pairs, 1):
        parts.append(f"In [{i}]: {code}\nOut[{i}]: {out}\n")
    return "\n".join(parts)


def render_a_overview(state, scale):
    if scale == "small":
        parts = ["Full dataset contents (identical to the files in ./data/):"]
        for coll in ["teams", "users", "projects", "tasks", "events"]:
            parts.append(f"### data/{coll}.json\n{json.dumps(state[coll], indent=1)}")
        return "\n\n".join(parts)
    parts = ["Dataset overview:",
             "Record counts: " + ", ".join(f"{k}={len(state[k])}" for k in
                                           ["teams", "users", "projects", "tasks", "events"])]
    for coll in ["teams", "users", "projects", "tasks", "events"]:
        parts.append(f"### First 2 records of data/{coll}.json\n{json.dumps(state[coll][:2], indent=1)}")
    parts.append("task.status values present: "
                 + json.dumps(sorted({t["status"] for t in state["tasks"]})))
    parts.append("project.status values present: "
                 + json.dumps(sorted({p["status"] for p in state["projects"]})))
    parts.append("event.action values present: "
                 + json.dumps(sorted({e["action"] for e in state["events"]})))
    return "\n\n".join(parts)


def render_a_prompt(state, scale, question):
    return SKILL_DOC + "\n\n" + render_a_overview(state, scale) + f"\n\nTask: {question}"


def render_c_user(pairs, question):
    return ("Below is the transcript of the IPython session so far.\n\n"
            + render_transcript(pairs)
            + f"\nTask: {question}")


def write_a_workdir(state, workdir):
    import os
    os.makedirs(f"{workdir}/data", exist_ok=True)
    for coll in ["teams", "users", "projects", "tasks", "events"]:
        with open(f"{workdir}/data/{coll}.json", "w") as f:
            json.dump(state[coll], f, indent=1)
