"""Measures the claim checker on planted sentences (synthetic data, sample profile).

  python eval/run_eval.py            code checks only (no model, no internet)
  python eval/run_eval.py --judge    also ask the real LLM judge (ONE model call for all sentences)

Writes eval/RESULTS.md.
"""
import json
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from app.claim_checks import check_bullet, vocabulary  # noqa: E402
from app.config import ROOT, load_settings  # noqa: E402
from app.profile import load_profile, work_item  # noqa: E402

HERE = Path(__file__).parent


def code_blocks(claims, profile):
    # The eval uses the profile skills + a sample job's skills, like a real run would.
    vocab = vocabulary(profile, ["Kafka", "Kubernetes", "Jenkins", "PyTorch"])
    return {c["id"]: bool(check_bullet(0, c["text"], c["evidence_id"], profile, vocab)) for c in claims}


def judge_blocks(claims, profile):
    from app.graph.nodes.check_claims import judge_messages
    from app.llm import OpenRouterLLM
    from app.models import JudgeResult
    asked = [{"index": c["id"], "sentence": c["text"],
              "evidence": (work_item(profile, c["evidence_id"]) or {"text": "(no such work item)"})["text"]}
             for c in claims]
    result = OpenRouterLLM(load_settings()).structured(JudgeResult, judge_messages(asked))
    answered = {v.index: v.supported for v in result.verdicts}
    return {c["id"]: not answered.get(c["id"], False) for c in claims}  # no answer = blocked (fail closed)


def score(claims, blocked):
    false = [c for c in claims if not c["truth"]]
    true = [c for c in claims if c["truth"]]
    caught = Counter(c["type"] for c in false if blocked[c["id"]])
    total = Counter(c["type"] for c in false)
    wrongly_blocked = [c["id"] for c in true if blocked[c["id"]]]
    return {
        "false_caught": sum(caught.values()), "false_total": len(false),
        "true_blocked": len(wrongly_blocked), "true_total": len(true), "true_blocked_ids": wrongly_blocked,
        "by_type": {t: f"{caught[t]}/{n}" for t, n in total.items()},
    }


def table(name, s):
    rows = [f"### {name}", "",
            f"- False claims caught: **{s['false_caught']} of {s['false_total']}**",
            f"- True claims wrongly blocked: **{s['true_blocked']} of {s['true_total']}**"
            + (f" (ids {s['true_blocked_ids']})" if s["true_blocked_ids"] else ""), "",
            "| False claim type | Caught |", "|---|---|"]
    rows += [f"| {t} | {v} |" for t, v in s["by_type"].items()]
    return "\n".join(rows) + "\n"


def main():
    claims = json.loads((HERE / "planted_claims.json").read_text(encoding="utf-8"))
    profile = load_profile(ROOT / "sample_profile.json")
    code = code_blocks(claims, profile)
    out = ["# Claim checker eval", "",
           f"Data: {len(claims)} hand-written sentences about the made-up sample profile "
           f"({sum(c['truth'] for c in claims)} true, {sum(not c['truth'] for c in claims)} false). Synthetic, small.", "",
           table("Code checks only (claim_checks.py)", score(claims, code))]
    print(out[-1])
    if "--judge" in sys.argv:
        judge = judge_blocks(claims, profile)
        both = {i: code[i] or judge[i] for i in code}
        model = load_settings().model
        out.append(table(f"LLM judge alone ({model}, 1 call)", score(claims, judge)))
        out.append(table("Code checks then LLM judge (what the app does)", score(claims, both)))
        print(out[-2], out[-1])
    (HERE / "RESULTS.md").write_text("\n".join(out), encoding="utf-8")


if __name__ == "__main__":
    main()
