"""Things the nodes need that are NOT run data: the model, the profile, paths.

They are passed in when the graph is built (see build.py), so tests can hand
in a fake model and a temp folder.
"""
from dataclasses import dataclass
from pathlib import Path

from langchain_core.embeddings import Embeddings


@dataclass
class Deps:
    llm: object            # anything with .structured(schema, messages)
    profile: dict
    embeddings: Embeddings
    output_dir: Path
    history_db: Path
