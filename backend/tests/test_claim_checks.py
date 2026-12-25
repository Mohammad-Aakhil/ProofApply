from app.claim_checks import check_bullet, check_summary, code_check_draft, mentions, numbers_in, vocabulary
from app.models import Bullet, Draft


def test_numbers_are_normalised():
    assert numbers_in("cut cost by 22% for 50,000 items") == {"22", "50000"}


def test_mentions_whole_words_only():
    assert mentions("Built with C++ and Node.js", "C++")
    assert mentions("Built with C++ and Node.js", "Node.js")
    assert not mentions("JavaScript app", "Java")
    assert mentions("ran on k8s", "Kubernetes")  # alias


def test_true_bullet_passes(profile):
    vocab = vocabulary(profile, [])
    text = "Rewrote the order service in FastAPI, cutting p95 latency from 800 ms to 240 ms."
    assert check_bullet(0, text, "W01", profile, vocab) == []


def test_wrong_number_is_caught(profile):
    problems = check_bullet(0, "Cut p95 latency from 800 ms to 120 ms.", "W01", profile, vocabulary(profile, []))
    assert [p.kind for p in problems] == ["number"]
    assert "120" in problems[0].detail


def test_tool_never_used_is_caught(profile):
    problems = check_bullet(0, "Moved invoices to Celery and Kafka workers.", "W02", profile, vocabulary(profile, ["Kafka"]))
    assert [(p.kind, "Kafka" in p.detail) for p in problems] == [("tool", True)]


def test_tool_from_a_different_work_item_is_caught(profile):
    # Elasticsearch is in the profile (W05) but not in the cited item W01.
    problems = check_bullet(0, "Added Elasticsearch search to the order service.", "W01", profile, vocabulary(profile, []))
    assert [p.kind for p in problems] == ["tool"]


def test_missing_evidence_id(profile):
    problems = check_bullet(0, "Did great things.", "W99", profile, vocabulary(profile, []))
    assert problems[0].kind == "missing_evidence"


def test_summary_checked_against_whole_profile(profile):
    vocab = vocabulary(profile, ["Kubernetes"])
    assert check_summary("Engineer with 5 years of Python and Redis.", profile, vocab) == []
    kinds = sorted(p.kind for p in check_summary("Engineer with 12 years of Kubernetes.", profile, vocab))
    assert kinds == ["number", "tool"]


def test_whole_draft(profile):
    draft = Draft(summary="Engineer with 5 years of experience.", bullets=[
        Bullet(text="Mentored 2 junior engineers.", evidence_id="W10"),
        Bullet(text="Mentored 6 junior engineers.", evidence_id="W10"),
    ])
    problems = code_check_draft(draft, profile, [])
    assert [(p.bullet, p.kind) for p in problems] == [(1, "number")]
