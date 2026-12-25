"""Step 3: for each skill the job wants, find the best matching work item.

Two parts, on purpose:
  - the embeddings + vector store RANK work items by meaning (search),
  - plain code then ACCEPTS a hit only if that work item really names the
    skill. A "close in meaning" item that never mentions Kubernetes is not
    proof of Kubernetes, so that skill becomes an honest gap.
"""
from langchain_core.documents import Document
from langchain_core.vectorstores import InMemoryVectorStore

from app.claim_checks import item_mentions
from app.graph.deps import Deps
from app.graph.state import RunState
from app.profile import work_item

TOP_K = 4  # how many ranked candidates we look through per skill


def build_store(deps: Deps) -> InMemoryVectorStore:
    store = InMemoryVectorStore(embedding=deps.embeddings)
    docs = [
        Document(page_content=f"{w['title']}. {w['text']} Skills: {', '.join(w['skills'])}", metadata={"id": w["id"]})
        for w in deps.profile["work_items"]
    ]
    store.add_documents(docs, ids=[d.metadata["id"] for d in docs])
    return store


def best_evidence(store: InMemoryVectorStore, skill: str, deps: Deps) -> tuple[dict | None, float]:
    hits = store.similarity_search_with_score(f"experience with {skill}", k=TOP_K)
    for doc, score in hits:  # hits come back best-first
        item = work_item(deps.profile, doc.metadata["id"])
        if item_mentions(item, skill):
            return item, float(score)
    return None, 0.0


def find_evidence(state: RunState, deps: Deps) -> dict:
    store = build_store(deps)
    job = state["job"]
    evidence, gaps = [], []
    for skill, must in [(s, True) for s in job["must_have"]] + [(s, False) for s in job["nice_to_have"]]:
        item, score = best_evidence(store, skill, deps)
        if item is None and must:
            gaps.append(skill)
        evidence.append({
            "skill": skill, "must": must, "score": round(score, 3),
            "evidence_id": item["id"] if item else None,
            "title": item["title"] if item else None,
            "text": item["text"] if item else None,
        })
    return {"evidence": evidence, "gaps": gaps}
