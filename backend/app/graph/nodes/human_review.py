"""Step 7: pause for a human. Nothing is saved until the user approves.

interrupt() pauses the run (state is in the SQLite checkpointer, so this
can wait through a server restart). The API resumes it with either
{"action": "approve"} or {"action": "revise", "comment": "..."}.
"""
from langgraph.types import interrupt

from app.graph.deps import Deps
from app.graph.state import RunState


def human_review(state: RunState, deps: Deps) -> dict:
    answer = interrupt({"kind": "review", "draft": state["draft"], "dropped": state.get("dropped", [])})
    if answer.get("action") == "revise":
        # A fresh set of 3 tries for the new comment.
        return {"decision": "revise", "review_comment": answer.get("comment", ""), "attempts": 0, "problems": [], "dropped": []}
    return {"decision": "approve"}
