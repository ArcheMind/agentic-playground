"""Query task templates with programmatically computed gold answers.

Each builder returns None when the state cannot yield an unambiguous answer;
build_tasks asserts all 8 templates instantiate.
"""

from collections import Counter


def _project_by_name(state, name):
    return next(p for p in state["projects"] if p["name"] == name)


def _unique_argmax(counter):
    if not counter:
        return None
    ranked = counter.most_common(2)
    if len(ranked) > 1 and ranked[0][1] == ranked[1][1]:
        return None
    return ranked[0][0]


def t1_filter_count(state):
    for p in sorted(state["projects"], key=lambda p: p["id"]):
        n = sum(1 for t in state["tasks"] if t["project_id"] == p["id"] and t["status"] == "done")
        if n >= 1:
            return {
                "question": f"How many tasks in {p['name']} have status 'done'?",
                "gold": n, "answer_type": "number",
            }
    return None


def t2_filter_list(state):
    for status in ["blocked", "review", "in_progress", "todo", "done"]:
        for tag in ["security", "urgent", "perf", "bug", "infra", "docs", "ux", "api",
                    "backend", "frontend"]:
            ids = [t["id"] for t in state["tasks"] if tag in t["tags"] and t["status"] == status]
            if 2 <= len(ids) <= 8:
                return {
                    "question": f"List the IDs of all tasks tagged '{tag}' whose status is '{status}'.",
                    "gold": ids, "answer_type": "idset",
                }
    for p in sorted(state["projects"], key=lambda p: p["id"]):
        for tag in ["security", "urgent", "perf", "bug"]:
            ids = [t["id"] for t in state["tasks"]
                   if t["project_id"] == p["id"] and tag in t["tags"] and t["status"] != "done"]
            if 2 <= len(ids) <= 8:
                return {
                    "question": f"List the IDs of all not-'done' tasks in {p['name']} "
                                f"tagged '{tag}'.",
                    "gold": ids, "answer_type": "idset",
                }
    return None


def t3_agg_argmax_user(state):
    c = Counter(t["assignee_id"] for t in state["tasks"] if t["status"] != "done")
    uid = _unique_argmax(c)
    if uid is None:
        return None
    name = next(u["name"] for u in state["users"] if u["id"] == uid)
    return {
        "question": "Which user (give their full name) is assigned the most tasks that are not 'done'?",
        "gold": name, "answer_type": "str",
    }


def t4_agg_sum(state):
    for team in sorted(state["teams"], key=lambda t: t["id"]):
        pids = {p["id"] for p in state["projects"] if p["team_id"] == team["id"]}
        hours = sum(t["estimate_hours"] for t in state["tasks"]
                    if t["project_id"] in pids and t["status"] == "in_progress")
        if hours > 0:
            return {
                "question": f"What is the total estimate_hours of tasks with status 'in_progress' "
                            f"in projects owned by {team['name']}?",
                "gold": hours, "answer_type": "number",
            }
    return None


def t5_hop2_lead_email(state):
    p = sorted(state["projects"], key=lambda p: p["id"])[-1]
    team = next(t for t in state["teams"] if t["id"] == p["team_id"])
    lead = next(u for u in state["users"] if u["id"] == team["lead_id"])
    return {
        "question": f"What is the email address of the lead of the team that owns {p['name']}?",
        "gold": lead["email"], "answer_type": "str",
    }


def t6_hop2_commenters(state):
    task_proj = {t["id"]: t["project_id"] for t in state["tasks"]}
    for p in sorted(state["projects"], key=lambda p: p["id"]):
        actors = {e["actor_id"] for e in state["events"]
                  if e["action"] == "commented" and task_proj.get(e["entity_id"]) == p["id"]}
        if len(actors) >= 2:
            return {
                "question": f"How many distinct users have commented (events with action 'commented') "
                            f"on tasks belonging to {p['name']}?",
                "gold": len(actors), "answer_type": "number",
            }
    return None


def t7_hop3_blocked_team(state):
    user_team = {u["id"]: u["team_id"] for u in state["users"]}
    for status in ["blocked", "review", "in_progress", "todo"]:
        c = Counter(user_team[t["assignee_id"]] for t in state["tasks"] if t["status"] == status)
        tid = _unique_argmax(c)
        if tid is None:
            continue
        name = next(t["name"] for t in state["teams"] if t["id"] == tid)
        return {
            "question": f"Which team (give its name) has the most '{status}' tasks "
                        f"assigned to its members?",
            "gold": name, "answer_type": "str",
        }
    return None


def t8_hop3_hours_after(state):
    dates = sorted(t["created"] for t in state["tasks"])
    cutoff = dates[len(dates) // 2][:10]
    c = Counter()
    for t in state["tasks"]:
        if t["created"][:10] > cutoff:
            c[t["project_id"]] += t["estimate_hours"]
    pid = _unique_argmax(c)
    if pid is None:
        return None
    name = next(p["name"] for p in state["projects"] if p["id"] == pid)
    return {
        "question": f"Which project (give its name) has the highest total estimate_hours "
                    f"among tasks created strictly after {cutoff}?",
        "gold": name, "answer_type": "str",
    }


BUILDERS = [
    ("t1_filter_count", t1_filter_count),
    ("t2_filter_list", t2_filter_list),
    ("t3_argmax_user", t3_agg_argmax_user),
    ("t4_sum_team_hours", t4_agg_sum),
    ("t5_lead_email", t5_hop2_lead_email),
    ("t6_commenters", t6_hop2_commenters),
    ("t7_blocked_team", t7_hop3_blocked_team),
    ("t8_hours_after", t8_hop3_hours_after),
]


def build_tasks(state):
    out = []
    for tid, fn in BUILDERS:
        t = fn(state)
        assert t is not None, f"template {tid} unsatisfiable for this state"
        t["id"] = tid
        out.append(t)
    return out


if __name__ == "__main__":
    import argparse, json
    from gen_state import generate

    ap = argparse.ArgumentParser()
    ap.add_argument("--scale", required=True)
    ap.add_argument("--seed", type=int, default=7)
    args = ap.parse_args()
    for t in build_tasks(generate(args.scale, args.seed)):
        print(json.dumps(t))
