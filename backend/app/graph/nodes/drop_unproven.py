"""Step 6b: still failing after 3 tries -> remove what cannot be proven.

Bullets with problems are dropped. A summary with problems is replaced by
the profile's own summary. Everything removed is listed in "dropped" so the
user sees what happened instead of it silently vanishing.
"""
from app.graph.deps import Deps
from app.graph.state import RunState


def drop_unproven(state: RunState, deps: Deps) -> dict:
    bad = {}
    for p in state["problems"]:
        bad.setdefault(p["bullet"], []).append(p["detail"])
    draft = state["draft"]
    dropped = [{"text": b["text"], "why": bad[i]} for i, b in enumerate(draft["bullets"]) if i in bad]
    kept = [b for i, b in enumerate(draft["bullets"]) if i not in bad]
    summary = draft["summary"]
    if -1 in bad:
        dropped.append({"text": summary, "why": bad[-1]})
        summary = deps.profile["summary"]
    return {"draft": {"summary": summary, "bullets": kept}, "dropped": dropped, "problems": []}
