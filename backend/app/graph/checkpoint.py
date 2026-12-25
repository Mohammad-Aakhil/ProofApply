"""The SQLite checkpointer: LangGraph writes the run state here after every step.

Because it is a file (not memory), a run paused at human_review is still
there after the server restarts; resuming with the same thread_id continues
from the saved step.
"""
import sqlite3
from pathlib import Path

from langgraph.checkpoint.sqlite import SqliteSaver


def open_checkpointer(db_path: Path) -> SqliteSaver:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    # check_same_thread=False: runs execute in worker threads; SqliteSaver locks internally.
    conn = sqlite3.connect(db_path, check_same_thread=False)
    saver = SqliteSaver(conn)
    saver.setup()
    return saver
