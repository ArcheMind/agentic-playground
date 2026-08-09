"""Deterministic project-management state generator shared by all conditions."""

import argparse
import json
import random
from datetime import datetime, timedelta

SCALES = {
    "small": dict(teams=3, users=10, projects=6, tasks=40, events=60),
    "large": dict(teams=20, users=150, projects=45, tasks=1200, events=3000),
    "xl": dict(teams=30, users=300, projects=80, tasks=5000, events=20000),
}

FIRST = ["Ava", "Ben", "Cara", "Dan", "Elle", "Finn", "Gina", "Hugo", "Iris", "Jack",
         "Kira", "Liam", "Mona", "Nico", "Olga", "Pete", "Quinn", "Rosa", "Sam", "Tara",
         "Uma", "Vik", "Wren", "Xena", "Yuri", "Zoe"]
LAST = ["Adler", "Brooks", "Chen", "Diaz", "Egan", "Fox", "Gray", "Hale", "Ito", "Jones",
        "Kane", "Lund", "Mora", "Nash", "Ochoa", "Park", "Reyes", "Shaw", "Tran", "Usman",
        "Vega", "Wolf", "Xu", "Young", "Zink"]
TEAM_WORDS = ["Aurora", "Basalt", "Cinder", "Drift", "Ember", "Flux", "Glacier", "Harbor",
              "Ion", "Juniper", "Krypton", "Lumen", "Mesa", "Nimbus", "Onyx", "Pylon",
              "Quartz", "Ridge", "Summit", "Tundra"]
PROJECT_WORDS = ["Falcon", "Gyro", "Helix", "Icarus", "Jasper", "Kestrel", "Lyra", "Mistral",
                 "Nova", "Orbit", "Pluto", "Quill", "Raven", "Sable", "Titan", "Umbra",
                 "Vertex", "Willow", "Xenon", "Yonder", "Zephyr", "Anvil", "Boreal", "Cobalt",
                 "Dune", "Ecliptic", "Fathom", "Garnet", "Hollow", "Ingot", "Jetty", "Karst",
                 "Lattice", "Moraine", "Nadir", "Oxbow", "Pumice", "Quasar", "Rill", "Shale",
                 "Talus", "Updraft", "Vale", "Wharf", "Yardarm"]
FOCUS = ["platform", "growth", "infra", "data", "mobile"]
ROLES = ["engineer", "designer", "pm", "analyst"]
TASK_STATUS = ["todo", "in_progress", "review", "blocked", "done"]
TASK_STATUS_W = [0.25, 0.25, 0.15, 0.10, 0.25]
PROJECT_STATUS = ["active", "paused", "done"]
PRIORITY = ["low", "medium", "high"]
TAGS = ["backend", "frontend", "bug", "infra", "urgent", "docs", "security", "perf", "ux", "api"]
ACTIONS = ["created", "status_changed", "commented", "reassigned"]
VERBS = ["Refactor", "Fix", "Ship", "Audit", "Migrate", "Polish", "Instrument", "Deprecate",
         "Harden", "Document", "Cache", "Batch"]
NOUNS = ["login flow", "billing job", "search index", "export API", "dashboard", "webhook retry",
         "session store", "rate limiter", "email digest", "audit log", "sync engine", "avatar upload"]

EPOCH = datetime(2025, 1, 1)


def _pool(words, n, suffix=2):
    out = list(words)
    while len(out) < n:
        out += [f"{w} {suffix}" for w in words]
        suffix += 1
    return out


def _date(rng, lo_days, hi_days):
    return (EPOCH + timedelta(days=rng.randint(lo_days, hi_days),
                              minutes=rng.randint(0, 1439))).isoformat(timespec="minutes")


def generate(scale, seed):
    cfg = SCALES[scale]
    rng = random.Random(f"{scale}:{seed}")

    names = [f"{f} {l}" for f in FIRST for l in LAST]
    rng.shuffle(names)

    teams = [{"id": f"T{i+1:02d}", "name": f"Team {w}", "focus": rng.choice(FOCUS), "lead_id": None}
             for i, w in enumerate(rng.sample(_pool(TEAM_WORDS, cfg["teams"]), cfg["teams"]))]

    users = []
    for i in range(cfg["users"]):
        name = names[i]
        users.append({
            "id": f"U{i+1:03d}",
            "name": name,
            "email": name.lower().replace(" ", ".") + "@corp.io",
            "role": rng.choice(ROLES),
            "team_id": rng.choice(teams)["id"],
            "joined": _date(rng, 0, 200)[:10],
            "last_login": _date(rng, 500, 580),
        })
    for t in teams:
        members = [u for u in users if u["team_id"] == t["id"]] or users
        t["lead_id"] = rng.choice(members)["id"]

    projects = []
    for i, w in enumerate(rng.sample(_pool(PROJECT_WORDS, cfg["projects"]), cfg["projects"])):
        projects.append({
            "id": f"P{i+1:02d}",
            "name": f"Project {w}",
            "team_id": rng.choice(teams)["id"],
            "status": rng.choice(PROJECT_STATUS),
            "priority": rng.choice(PRIORITY),
            "started": _date(rng, 0, 400)[:10],
        })

    tasks = []
    for i in range(cfg["tasks"]):
        status = rng.choices(TASK_STATUS, TASK_STATUS_W)[0]
        created = _date(rng, 100, 550)
        tasks.append({
            "id": f"K{i+1:04d}",
            "project_id": rng.choice(projects)["id"],
            "assignee_id": rng.choice(users)["id"],
            "title": f"{rng.choice(VERBS)} {rng.choice(NOUNS)}",
            "status": status,
            "estimate_hours": rng.randint(1, 40),
            "tags": rng.sample(TAGS, rng.randint(1, 3)),
            "created": created,
            "completed": _date(rng, 551, 585) if status == "done" else None,
        })

    events = []
    for i in range(cfg["events"]):
        events.append({
            "id": f"E{i+1:05d}",
            "ts": _date(rng, 100, 585),
            "actor_id": rng.choice(users)["id"],
            "entity": "task",
            "entity_id": rng.choice(tasks)["id"],
            "action": rng.choices(ACTIONS, [0.2, 0.35, 0.3, 0.15])[0],
        })
    events.sort(key=lambda e: e["ts"])

    return {"teams": teams, "users": users, "projects": projects, "tasks": tasks, "events": events}


def write_jsonl(state, outdir):
    import os
    os.makedirs(outdir, exist_ok=True)
    for coll in ["teams", "users", "projects", "tasks", "events"]:
        with open(f"{outdir}/{coll}.jsonl", "w") as f:
            for rec in state[coll]:
                f.write(json.dumps(rec) + "\n")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--scale", required=True, choices=SCALES)
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    state = generate(args.scale, args.seed)
    with open(args.out, "w") as f:
        json.dump(state, f, indent=1)
    print(json.dumps({k: len(v) for k, v in state.items()}))
