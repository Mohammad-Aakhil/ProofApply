"""Step 2b (only on no-fit): pause and ask "continue anyway?".

interrupt() stops the graph here and saves everything to the checkpointer.
The API later resumes it with Command(resume={"continue": True/False}),
and interrupt() returns that value. This saves model calls on jobs that
clearly do not fit.

Note: on resume LangGraph re-runs this node from the top, so nothing before
interrupt() may have side effects.
"""
from langgraph.types import interrupt

from app.graph.deps import Deps
from app.graph.state import RunState


def confirm_no_fit(state: RunState, deps: Deps) -> dict:
    answer = interrupt({"kind": "no_fit", "fit": state["fit"], "question": "This job looks like a no-fit. Continue anyway?"})
    return {"continue_anyway": bool(answer.get("continue"))}
