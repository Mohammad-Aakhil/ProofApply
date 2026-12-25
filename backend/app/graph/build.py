"""Wires the steps into a LangGraph StateGraph.

  read_jd -> check_rules -(no-fit)-> confirm_no_fit -(stop)-> END
             check_rules -(fit/stretch)-> find_evidence
             confirm_no_fit -(continue)-> find_evidence
  find_evidence -> write_draft -> check_claims
  check_claims -(problems, tries < 3)-> write_draft        <- the rewrite loop
               -(problems, tries = 3)-> drop_unproven -> human_review
               -(clean)-> human_review
  human_review -(revise)-> write_draft
               -(approve)-> save -> END

Why a graph and not a plain function: the loop back to write_draft, the two
pauses for a human, and saving state after every step so a paused run
survives a restart are exactly what LangGraph gives us.
"""
from langgraph.graph import END, START, StateGraph

from app.graph.deps import Deps
from app.graph.nodes.check_claims import check_claims
from app.graph.nodes.check_rules import check_rules
from app.graph.nodes.confirm_no_fit import confirm_no_fit
from app.graph.nodes.drop_unproven import drop_unproven
from app.graph.nodes.find_evidence import find_evidence
from app.graph.nodes.human_review import human_review
from app.graph.nodes.read_jd import read_jd
from app.graph.nodes.save import save
from app.graph.nodes.write_draft import write_draft
from app.graph.state import RunState

MAX_TRIES = 3

STEPS = {
    "read_jd": read_jd,
    "check_rules": check_rules,
    "confirm_no_fit": confirm_no_fit,
    "find_evidence": find_evidence,
    "write_draft": write_draft,
    "check_claims": check_claims,
    "drop_unproven": drop_unproven,
    "human_review": human_review,
    "save": save,
}


def after_rules(state: RunState) -> str:
    return "confirm_no_fit" if state["fit"]["verdict"] == "no-fit" else "find_evidence"


def after_confirm(state: RunState) -> str:
    return "find_evidence" if state["continue_anyway"] else END


def after_check(state: RunState) -> str:
    if not state["problems"]:
        return "human_review"
    if state["attempts"] < MAX_TRIES:
        return "write_draft"  # go back and rewrite, with the problems as feedback
    return "drop_unproven"


def after_review(state: RunState) -> str:
    return "save" if state["decision"] == "approve" else "write_draft"


def build_graph(deps: Deps, checkpointer):
    g = StateGraph(RunState)
    for name, fn in STEPS.items():
        # Each node gets the run state from LangGraph plus our deps (model, profile...).
        g.add_node(name, lambda state, fn=fn: fn(state, deps))
    g.add_edge(START, "read_jd")
    g.add_edge("read_jd", "check_rules")
    g.add_conditional_edges("check_rules", after_rules, ["confirm_no_fit", "find_evidence"])
    g.add_conditional_edges("confirm_no_fit", after_confirm, ["find_evidence", END])
    g.add_edge("find_evidence", "write_draft")
    g.add_edge("write_draft", "check_claims")
    g.add_conditional_edges("check_claims", after_check, ["human_review", "write_draft", "drop_unproven"])
    g.add_edge("drop_unproven", "human_review")
    g.add_conditional_edges("human_review", after_review, ["save", "write_draft"])
    g.add_edge("save", END)
    # The checkpointer saves state after every step, keyed by thread_id (= our run_id).
    return g.compile(checkpointer=checkpointer)
