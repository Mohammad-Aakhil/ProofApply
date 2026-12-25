"""Step 8: write the approved result to output/ (Markdown + .docx) and log it in history."""
from app import exporters, history
from app.graph.deps import Deps
from app.graph.state import RunState


def save(state: RunState, deps: Deps) -> dict:
    deps.output_dir.mkdir(parents=True, exist_ok=True)
    base = f"{state['run_id']}"
    md_path = deps.output_dir / f"{base}.md"
    docx_path = deps.output_dir / f"{base}.docx"
    md_path.write_text(exporters.to_markdown(state, deps.profile), encoding="utf-8")
    exporters.to_docx(state, deps.profile, docx_path)
    history.mark_saved(deps.history_db, state["run_id"], md_path.name, docx_path.name)
    return {"saved": {"markdown": md_path.name, "docx": docx_path.name}}
