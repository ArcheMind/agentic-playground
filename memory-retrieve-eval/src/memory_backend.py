from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Any


def connect(path: str | Path) -> sqlite3.Connection:
    c = sqlite3.connect(str(path))
    c.row_factory = sqlite3.Row
    return c


def _fts_query(text: str) -> str:
    # FTS5 syntax: quote individual words so mixed prompt punctuation cannot break it.
    words = [w for w in text.replace("_", " ").split() if any(ch.isalnum() for ch in w)]
    return " OR ".join('"' + w.replace('"', '') + '"' for w in words[:32]) or '"memory"'


def search(db: str | Path, query: str, filters: dict[str, Any] | None = None,
           top_k: int = 5) -> list[dict[str, Any]]:
    """The single canonical ranker used by every adapter: SQLite FTS5 + fixed tie-break."""
    filters = filters or {}
    where, args = [], [_fts_query(query)]
    for field in ("kind", "status"):
        values = filters.get(field) or filters.get(field + "s")
        if values:
            if isinstance(values, str): values = [values]
            where.append("m.%s IN (%s)" % (field, ",".join("?" * len(values))))
            args.extend(values)
    sql = """
      SELECT m.*, bm25(memories_fts, 3.0, 1.0) AS rank
      FROM memories_fts JOIN memories m ON m.id = memories_fts.id
      WHERE memories_fts MATCH ?
    """
    if where: sql += " AND " + " AND ".join(where)
    sql += " ORDER BY rank ASC, m.timestamp DESC, m.id ASC LIMIT ?"
    args.append(max(1, min(int(top_k), 20)))
    with connect(db) as c:
        rows = c.execute(sql, args).fetchall()
    return [dict(r) for r in rows]


def fetch(db: str | Path, memory_id: str) -> dict[str, Any] | None:
    with connect(db) as c:
        r = c.execute("SELECT * FROM memories WHERE id=?", (memory_id,)).fetchone()
    return dict(r) if r else None


def public(row: dict[str, Any], full: bool = False) -> dict[str, Any]:
    out = {k: row[k] for k in ("id", "kind", "timestamp", "status", "source")}
    out["entity_ids"] = json.loads(row["entity_ids"])
    out["snippet"] = row["text"][:220]
    if full:
        out.update({"text": row["text"], "supersedes": json.loads(row["supersedes"]),
                    "superseded_by": json.loads(row["superseded_by"]),
                    "related_ids": json.loads(row["related_ids"])})
    return out
