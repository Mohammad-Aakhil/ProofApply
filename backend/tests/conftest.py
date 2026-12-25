"""Test setup: no internet, no API key, no model download.

Every test uses DemoLLM or a ScriptedLLM, and the KeywordEmbeddings stand-in.
"""
import os

os.environ["DEMO_MODE"] = "1"
os.environ["EMBEDDINGS"] = "keyword"
os.environ["OPENROUTER_API_KEY"] = ""

from pathlib import Path  # noqa: E402

import pytest  # noqa: E402

from app.config import ROOT  # noqa: E402
from app.demo_llm import DemoLLM  # noqa: E402
from app.embeddings import KeywordEmbeddings  # noqa: E402
from app.graph.build import build_graph  # noqa: E402
from app.graph.checkpoint import open_checkpointer  # noqa: E402
from app.graph.deps import Deps  # noqa: E402
from app.profile import load_profile  # noqa: E402


def read_sample(name: str) -> str:
    return (ROOT / "samples" / name).read_text(encoding="utf-8")


class ScriptedLLM:
    """Returns queued answers per schema; anything not scripted goes to DemoLLM."""

    def __init__(self, script: dict):
        self.script = {k: list(v) for k, v in script.items()}
        self.demo = DemoLLM()
        self.seen: list = []  # (schema, messages) of every call

    def structured(self, schema, messages):
        self.seen.append((schema, messages))
        queue = self.script.get(schema)
        if queue:
            return queue.pop(0) if len(queue) > 1 else queue[0]  # last answer repeats
        return self.demo.structured(schema, messages)


@pytest.fixture
def profile():
    return load_profile(ROOT / "sample_profile.json")


@pytest.fixture
def make_graph(tmp_path, profile):
    """Builds a graph on temp files. Returns (graph, deps)."""
    def _make(llm=None, cp_path: Path | None = None):
        deps = Deps(llm=llm or DemoLLM(), profile=profile, embeddings=KeywordEmbeddings(),
                    output_dir=tmp_path / "output", history_db=tmp_path / "history.db")
        return build_graph(deps, open_checkpointer(cp_path or tmp_path / "cp.db")), deps
    return _make
