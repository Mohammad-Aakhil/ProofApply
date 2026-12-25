"""Plain-code claim checks. No LLM here, so these rules cannot be talked out of.

Rules for each bullet:
  1. its evidence id must exist in the profile
  2. every number in it must appear in that work item's text
  3. every tool/skill it names must appear in that work item
The summary gets the same number and tool rules, checked against the whole profile.
"""
import re

from app.models import Draft, Problem
from app.profile import work_item
from app.tech_terms import ALIASES, KNOWN_TECH

NUMBER_RE = re.compile(r"\d+(?:[.,]\d+)*")


def numbers_in(text: str) -> set[str]:
    """'2,000,000 req' -> {'2000000'}; '35%' -> {'35'}."""
    return {n.replace(",", "") for n in NUMBER_RE.findall(text)}


def normalize(term: str) -> str:
    t = term.strip().lower()
    return ALIASES.get(t, t)


def mentions(text: str, term: str) -> bool:
    """Whole-word, case-insensitive match. Works for names like 'C++' or 'Node.js'."""
    names = {term, *[a for a, real in ALIASES.items() if real == normalize(term)]}
    return any(re.search(rf"(?<![\w]){re.escape(n)}(?![\w])", text, re.IGNORECASE) for n in names)


def item_mentions(item: dict, term: str) -> bool:
    return normalize(term) in {normalize(s) for s in item.get("skills", [])} or mentions(item["text"], term)


def vocabulary(profile: dict, extra: list[str]) -> list[str]:
    """All tool names worth checking: known tech + profile skills + the job's skills."""
    seen, out = set(), []
    for term in [*KNOWN_TECH, *profile["skills"], *extra]:
        if normalize(term) not in seen:
            seen.add(normalize(term))
            out.append(term)
    return out


def check_bullet(index: int, text: str, evidence_id: str, profile: dict, vocab: list[str]) -> list[Problem]:
    item = work_item(profile, evidence_id)
    if item is None:
        return [Problem(bullet=index, kind="missing_evidence", detail=f"evidence id '{evidence_id}' does not exist")]
    problems = []
    for n in sorted(numbers_in(text) - numbers_in(item["text"])):
        problems.append(Problem(bullet=index, kind="number", detail=f"number {n} is not in {evidence_id}"))
    for term in vocab:
        if mentions(text, term) and not item_mentions(item, term):
            problems.append(Problem(bullet=index, kind="tool", detail=f"'{term}' is not in {evidence_id}"))
    return problems


def check_summary(text: str, profile: dict, vocab: list[str]) -> list[Problem]:
    allowed_numbers = {str(profile["years_experience"])}
    for item in profile["work_items"]:
        allowed_numbers |= numbers_in(item["text"])
    skills = {normalize(s) for s in profile["skills"]}
    problems = [Problem(bullet=-1, kind="number", detail=f"number {n} is not in the profile")
                for n in sorted(numbers_in(text) - allowed_numbers)]
    problems += [Problem(bullet=-1, kind="tool", detail=f"'{t}' is not in the profile skills")
                 for t in vocab if mentions(text, t) and normalize(t) not in skills]
    return problems


def code_check_draft(draft: Draft, profile: dict, job_skills: list[str]) -> list[Problem]:
    vocab = vocabulary(profile, job_skills)
    problems = check_summary(draft.summary, profile, vocab)
    for i, b in enumerate(draft.bullets):
        problems += check_bullet(i, b.text, b.evidence_id, profile, vocab)
    return problems
