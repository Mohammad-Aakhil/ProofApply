from app.graph.nodes.check_rules import check_rules


def job(**kw):
    base = {"title": "Engineer", "company": "X", "min_years": 3, "location": "Remote", "work_mode": "remote",
            "must_have": [], "nice_to_have": []}
    return {**base, **kw}


def verdict(j, deps):
    return check_rules({"job": j}, deps)["fit"]["verdict"]


class D:  # check_rules only needs deps.profile
    def __init__(self, profile): self.profile = profile


def test_fit(profile):
    assert verdict(job(), D(profile)) == "fit"


def test_years_gap_two_is_stretch(profile):
    assert verdict(job(min_years=7), D(profile)) == "stretch"


def test_years_gap_three_is_no_fit(profile):
    assert verdict(job(min_years=8), D(profile)) == "no-fit"


def test_onsite_other_city_is_no_fit(profile):
    assert verdict(job(work_mode="hybrid", location="Berlin, Germany"), D(profile)) == "no-fit"


def test_hybrid_same_city_is_fit(profile):
    assert verdict(job(work_mode="hybrid", location="Pune, India"), D(profile)) == "fit"


def test_unknown_mode_is_stretch_with_reason(profile):
    fit = check_rules({"job": job(work_mode="unknown")}, D(profile))["fit"]
    assert fit["verdict"] == "stretch"
    assert any("not stated" in r["text"] for r in fit["reasons"])
