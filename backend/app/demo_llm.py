"""DEMO_MODE=1: a scripted fake model so the app runs with no internet and no key.

It has the same `structured(schema, messages)` method as the real model and
reads the SAME prompts (the tagged blocks the nodes build). Its answers come
from simple rules, not AI. One scripted behaviour matters for the demo:
for the "Northwind Analytics" sample its FIRST draft contains two false
claims (an invented team size and a tool the candidate never used), so you
can watch check_claims catch them and the graph loop back for a rewrite.
"""
import json
import re

from app.claim_checks import mentions
from app.models import Bullet, Draft, JobPosting, JudgeResult, Verdict
from app.tech_terms import KNOWN_TECH

MISTAKE_ON_FIRST_TRY = {"Northwind Analytics"}


def _human_text(messages: list) -> str:
    return next(content for role, content in messages if role == "human")


def _tag(text: str, name: str) -> str | None:
    m = re.search(rf"<{name}>(.*?)</{name}>", text, re.DOTALL)
    return m.group(1).strip() if m else None


def _split_list(line: str) -> list[str]:
    return [s.strip(" .") for s in line.split(",") if s.strip(" .")]


def parse_jd(jd: str) -> JobPosting:
    lines = [l.strip() for l in jd.splitlines() if l.strip()]
    title, _, company = lines[0].partition(" - ") if lines else ("Unknown role", "", "")
    field = lambda label: next((l.split(":", 1)[1].strip() for l in lines if l.lower().startswith(label)), "")
    mode_text = field("work mode").lower()
    mode = next((m for m in ("remote", "hybrid", "onsite") if m in mode_text.replace("on-site", "onsite")), "unknown")
    years = re.search(r"(\d+)\+?\s*years", jd)
    must = _split_list(next((l.split(":", 1)[1] for l in lines if "must have:" in l.lower()), ""))
    nice = _split_list(next((l.split(":", 1)[1] for l in lines if "nice to have:" in l.lower()), ""))
    if not must:  # no labelled list: fall back to any known tech the text names
        must = [t for t in KNOWN_TECH if mentions(jd, t)]
    return JobPosting(
        title=title.strip() or "Unknown role", company=company.strip() or "Unknown",
        min_years=int(years.group(1)) if years else 0,
        location=field("location").split("(")[0].strip(), work_mode=mode,
        must_have=must, nice_to_have=nice,
    )


def _one_sentence(text: str) -> str:
    parts = [p.strip().rstrip(".") for p in text.split(". ") if p.strip()]
    if len(parts) == 1:
        return parts[0] + "."
    return f"{parts[0]}, and {parts[1][0].lower()}{parts[1][1:]}."


def write(prompt: str) -> Draft:
    candidate = json.loads(_tag(prompt, "candidate"))
    job = json.loads(_tag(prompt, "job"))
    evidence = json.loads(_tag(prompt, "evidence"))
    has_feedback = _tag(prompt, "feedback") is not None
    limit = 4 if _tag(prompt, "reviewer_comment") else 6  # demo: a comment makes the draft shorter

    bullets = [Bullet(text=_one_sentence(e["text"]), evidence_id=e["id"]) for e in evidence[:limit]]
    if job["company"] in MISTAKE_ON_FIRST_TRY and not has_feedback and len(bullets) >= 2:
        bullets[0].text = bullets[0].text.rstrip(".") + " while leading a team of 8 engineers."
        bullets[1].text = bullets[1].text.rstrip(".") + " using Kafka."
    strengths = [s for s in job["must_have"] if any(s.lower() == c.lower() for c in candidate["skills"])][:4]
    summary = f"{candidate['headline']}, with {candidate['years_experience']} years of experience."
    if strengths:
        summary += f" Hands-on with {', '.join(strengths)}."
    return Draft(summary=summary, bullets=bullets)


def judge(prompt: str) -> JudgeResult:
    """Supported if most of the sentence's longer words appear in the evidence."""
    verdicts = []
    for c in json.loads(_tag(prompt, "claims")):
        words = [w for w in re.findall(r"[a-z]+", c["sentence"].lower()) if len(w) > 3]
        found = sum(w in c["evidence"].lower() for w in words)
        ok = not words or found / len(words) >= 0.6
        verdicts.append(Verdict(index=c["index"], supported=ok, reason="" if ok else "many words are not in the evidence"))
    return JudgeResult(verdicts=verdicts)


class DemoLLM:
    name = "demo (scripted, offline)"

    def __init__(self):
        self.calls = 0

    def structured(self, schema, messages):
        self.calls += 1
        prompt = _human_text(messages)
        if schema is JobPosting:
            return parse_jd(_tag(prompt, "job_description") or prompt)
        if schema is Draft:
            return write(prompt)
        if schema is JudgeResult:
            return judge(prompt)
        raise ValueError(f"demo model has no script for {schema.__name__}")
