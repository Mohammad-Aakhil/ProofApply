"""A small SQLite table of runs: what was asked, where it got to, what was saved.

This is separate from the LangGraph checkpoint database on purpose: the
checkpointer stores internal step-by-step state, this table is the
human-readable list the History panel shows.
"""
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS runs (
    run_id     TEXT PRIMARY KEY,
    created_at TEXT NOT NULL,
    title      TEXT,
    company    TEXT,
    verdict    TEXT,
    status     TEXT NOT NULL,      -- running | paused | saved | stopped | error
    markdown   TEXT,
    docx       TEXT
)"""


def _connect(db: Path) -> sqlite3.Connection:
    db.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(db)
    conn.row_factory = sqlite3.Row
    conn.execute(SCHEMA)
    return conn


def create_run(db: Path, run_id: str) -> None:
    with _connect(db) as c:
        c.execute("INSERT INTO runs (run_id, created_at, status) VALUES (?, ?, 'running')",
                  (run_id, datetime.now(timezone.utc).isoformat(timespec="seconds")))


def update_run(db: Path, run_id: str, **fields) -> None:
    allowed = {"title", "company", "verdict", "status"}
    sets = {k: v for k, v in fields.items() if k in allowed}
    if sets:
        cols = ", ".join(f"{k} = ?" for k in sets)
        with _connect(db) as c:
            c.execute(f"UPDATE runs SET {cols} WHERE run_id = ?", (*sets.values(), run_id))


def mark_saved(db: Path, run_id: str, markdown: str, docx: str) -> None:
    with _connect(db) as c:
        c.execute("UPDATE runs SET status = 'saved', markdown = ?, docx = ? WHERE run_id = ?", (markdown, docx, run_id))


def list_runs(db: Path) -> list[dict]:
    with _connect(db) as c:
        return [dict(r) for r in c.execute("SELECT * FROM runs ORDER BY created_at DESC, rowid DESC")]


def get_run(db: Path, run_id: str) -> dict | None:
    with _connect(db) as c:
        row = c.execute("SELECT * FROM runs WHERE run_id = ?", (run_id,)).fetchone()
    return dict(row) if row else None
