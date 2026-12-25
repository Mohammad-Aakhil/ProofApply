"""The shared state every step reads and writes.

LangGraph passes this dict from node to node. A node returns only the keys it
changed; LangGraph merges them in and saves a checkpoint after every step.
We keep plain dicts and lists (not Pydantic objects) so checkpoints are
simple JSON-like data.
"""
from typing import TypedDict


class RunState(TypedDict, total=False):
    run_id: str                 # also the LangGraph thread id
    jd_text: str                # the pasted job description (untrusted)
    job: dict                   # JobPosting from read_jd
    fit: dict                   # {"verdict": "fit"|"stretch"|"no-fit", "reasons": [...]}
    continue_anyway: bool       # the user's answer when the fit is no-fit
    evidence: list[dict]        # [{"skill", "evidence_id" or None, "text"}] from find_evidence
    gaps: list[str]             # must-have skills with no evidence
    draft: dict                 # Draft from write_draft
    attempts: int               # how many drafts since the last human comment
    problems: list[dict]        # Problem list from the latest check_claims
    check_history: list[dict]   # one entry per check: {"attempt", "problems"} (drives the UI loop view)
    dropped: list[dict]         # bullets removed after 3 failed tries, with why
    review_comment: str         # the user's "send back" comment, if any
    decision: str               # "approve" or "revise" from human_review
    saved: dict                 # file names written by save
