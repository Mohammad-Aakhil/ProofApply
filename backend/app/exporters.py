"""Turns an approved run into a Markdown file and a Word (.docx) file."""
from pathlib import Path

from docx import Document


def _lines(state: dict, profile: dict) -> tuple[str, str, list[str], list[str]]:
    job, draft = state["job"], state["draft"]
    heading = f"{profile['name']} - {job['title']} at {job['company']}"
    bullets = [f"{b['text']} (evidence {b['evidence_id']})" for b in draft["bullets"]]
    notes = [f"Fit: {state['fit']['verdict']}"]
    if state.get("gaps"):
        notes.append("Gaps (no evidence): " + ", ".join(state["gaps"]))
    if state.get("dropped"):
        notes.append(f"Dropped as unproven: {len(state['dropped'])} item(s)")
    return heading, draft["summary"], bullets, notes


def to_markdown(state: dict, profile: dict) -> str:
    heading, summary, bullets, notes = _lines(state, profile)
    out = [f"# {heading}", "", "## Summary", summary, "", "## Experience highlights"]
    out += [f"- {b}" for b in bullets]
    out += ["", "## Notes"] + [f"- {n}" for n in notes]
    return "\n".join(out) + "\n"


def to_docx(state: dict, profile: dict, path: Path) -> None:
    heading, summary, bullets, notes = _lines(state, profile)
    doc = Document()
    doc.add_heading(heading, level=1)
    doc.add_heading("Summary", level=2)
    doc.add_paragraph(summary)
    doc.add_heading("Experience highlights", level=2)
    for b in bullets:
        doc.add_paragraph(b, style="List Bullet")
    doc.add_heading("Notes", level=2)
    for n in notes:
        doc.add_paragraph(n, style="List Bullet")
    doc.save(path)
