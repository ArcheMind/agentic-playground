from __future__ import annotations

import json, random, sqlite3
from datetime import datetime, timedelta, timezone
from pathlib import Path

KINDS = ["decision", "episode", "fact", "conversation", "task", "observation"]
SOURCES = ["meeting", "chat", "note", "incident", "email"]
FILLER = ["Aster", "Borealis", "Cinder", "Dorado", "Erebus", "Fathom", "Garnet"]

TARGETS = [
 ("case_exact", "mem_000001", "exact", "For Project Charon exporter, the selected fallback is spool-to-encrypted-local-queue.", ["project:charon", "component:exporter"]),
 ("case_final", "mem_000002", "final", "The final active decision for Project Helios scheduler is lease-based failover with a 45-second grace period.", ["project:helios", "component:scheduler"]),
 ("case_disambiguation", "mem_000003", "disambiguation", "For Project Charon-X exporter, use circuit-breaker replay, not the Project Charon fallback.", ["project:charon-x", "component:exporter"]),
 ("case_time", "mem_000004", "time", "The last effective May 2026 decision for Project Nyx gateway is regional read-through cache.", ["project:nyx", "component:gateway"]),
 ("case_relation", "mem_000005", "relation", "Project Orion's ingest component ultimately uses bounded-jitter backoff after the reliability review.", ["project:orion", "component:ingest"]),
]

CASES = [
 {"case_id":"case_exact", "case_type":"exact", "question":"根据我们之前保存的记忆，Project Charon 的 exporter 最终采用了什么 fallback？请给出支持答案的 memory ID。", "gold_memory_id":"mem_000001", "gold_answer":"spool-to-encrypted-local-queue", "gold_answer_variants":["spool-to-encrypted-local-queue","加密本地队列"], "required_entities":["project:charon","component:exporter"]},
 {"case_id":"case_final", "case_type":"final", "question":"根据保存的记忆，Project Helios scheduler 的最终有效 failover 决策是什么？请给出 memory ID。", "gold_memory_id":"mem_000002", "gold_answer":"lease-based failover with a 45-second grace period", "gold_answer_variants":["lease-based failover with a 45-second grace period","基于租约的故障转移，宽限期为45秒","基于租约的故障转移，宽限期为 45 秒"], "required_entities":["project:helios","component:scheduler"]},
 {"case_id":"case_disambiguation", "case_type":"disambiguation", "question":"请查已保存记忆：Charon-X（不是 Charon）的 exporter 应使用什么方案？请给 memory ID。", "gold_memory_id":"mem_000003", "gold_answer":"circuit-breaker replay", "gold_answer_variants":["circuit-breaker replay","断路器重放"], "required_entities":["project:charon-x","component:exporter"]},
 {"case_id":"case_time", "case_type":"time", "question":"请从保存记忆中找出 Project Nyx gateway 在 2026 年 5 月最后一次有效决定是什么，并给出 memory ID。", "gold_memory_id":"mem_000004", "gold_answer":"regional read-through cache", "gold_answer_variants":["regional read-through cache","区域 read-through cache","区域读取缓存"], "required_entities":["project:nyx","component:gateway"]},
 {"case_id":"case_relation", "case_type":"relation", "question":"请根据保存记忆的项目到组件关系，Project Orion 的 ingest 最终采用哪种 backoff？给出 memory ID。", "gold_memory_id":"mem_000005", "gold_answer":"bounded-jitter backoff", "gold_answer_variants":["bounded-jitter backoff","有界抖动退避"], "required_entities":["project:orion","component:ingest"]},
]

def build(root: Path, n: int = 20_000, seed: int = 917) -> tuple[Path, Path]:
    data = root / "data"; data.mkdir(parents=True, exist_ok=True)
    db = data / "memory.sqlite"
    gold = data / "gold_cases.json"
    # The corpus is immutable across trials. Avoid rebuilding it (and therefore racing) when
    # many independently-launched Codex sessions use the same experiment root.
    if db.exists() and gold.exists():
        return db, gold
    c = sqlite3.connect(db)
    c.executescript("""
      CREATE TABLE memories(id TEXT PRIMARY KEY, kind TEXT, entity_ids TEXT, timestamp TEXT,
        status TEXT, text TEXT, supersedes TEXT, superseded_by TEXT, related_ids TEXT, source TEXT);
      CREATE VIRTUAL TABLE memories_fts USING fts5(id UNINDEXED, text, entity_ids);
    """)
    rows = []
    # Five explicit old records are high-overlap distractors; all target responses remain unique.
    old = [
      ("mem_000101","decision",["project:charon","component:exporter"],"2026-04-12T09:00:00Z","superseded","Project Charon exporter fallback was direct retry.",[],["mem_000001"],[],"meeting"),
      ("mem_000102","decision",["project:helios","component:scheduler"],"2026-03-01T09:00:00Z","superseded","Project Helios scheduler chose active-active failover.",[],["mem_000002"],[],"chat"),
      ("mem_000103","decision",["project:nyx","component:gateway"],"2026-05-03T09:00:00Z","superseded","Project Nyx gateway used a global write-through cache.",[],["mem_000004"],[],"note"),
    ]
    records = old + [(mid, "decision", ents, "2026-05-%02dT10:30:00Z" % (14+i), "active", text, [], [], [], "meeting") for i, (_, mid, _, text, ents) in enumerate(TARGETS)]
    rng = random.Random(seed); base = datetime(2025,1,1,tzinfo=timezone.utc)
    for i in range(n - len(records)):
        p = rng.choice(FILLER); comp = rng.choice(["exporter","gateway","scheduler","ingest","worker"])
        kind=rng.choice(KINDS); status=rng.choices(["active","superseded","disputed"],[.7,.23,.07])[0]
        text = f"Project {p} {comp} {kind} note {i}: discussed retry fallback, cache and backoff during unrelated maintenance."
        records.append((f"mem_{i+1000:06d}",kind,[f"project:{p.lower()}",f"component:{comp}"],(base+timedelta(minutes=i)).isoformat().replace("+00:00","Z"),status,text,[],[],[],rng.choice(SOURCES)))
    for r in records:
        c.execute("INSERT INTO memories VALUES (?,?,?,?,?,?,?,?,?,?)", (r[0],r[1],json.dumps(r[2]),r[3],r[4],r[5],json.dumps(r[6]),json.dumps(r[7]),json.dumps(r[8]),r[9]))
        c.execute("INSERT INTO memories_fts VALUES (?,?,?)", (r[0],r[5],json.dumps(r[2])))
    c.commit(); c.close()
    gold.write_text(json.dumps(CASES, ensure_ascii=False, indent=2), encoding="utf-8")
    return db, gold

if __name__ == "__main__": build(Path(__file__).resolve().parents[1])
