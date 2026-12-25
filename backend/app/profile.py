"""Loads the candidate profile (work items are the only allowed evidence)."""
import json
from pathlib import Path


def load_profile(path: Path) -> dict:
    profile = json.loads(Path(path).read_text(encoding="utf-8"))
    ids = [item["id"] for item in profile["work_items"]]
    if len(ids) != len(set(ids)):
        raise ValueError("work item ids must be unique")
    return profile


def work_item(profile: dict, item_id: str) -> dict | None:
    return next((w for w in profile["work_items"] if w["id"] == item_id), None)
