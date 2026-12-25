"""Step 2: plain-Python fit check. No LLM: these are simple rules, so code is
cheaper, faster and always gives the same answer.

  years gap 0 -> fine, 1-2 -> stretch, 3+ -> no-fit
  onsite/hybrid job in another city (and no relocation) -> no-fit
  work mode the candidate does not accept -> no-fit
"""
from app.graph.deps import Deps
from app.graph.state import RunState

RANK = {"fit": 0, "stretch": 1, "no-fit": 2}


def same_place(job_location: str, profile_location: str) -> bool:
    city = profile_location.split(",")[0].strip().lower()
    return bool(city) and city in job_location.lower()


def fit_reasons(job: dict, profile: dict) -> list[tuple[str, str]]:
    """Returns (level, reason) pairs. The worst level becomes the verdict."""
    reasons = []
    gap = job["min_years"] - profile["years_experience"]
    if gap <= 0:
        reasons.append(("fit", f"Asks for {job['min_years']}+ years; you have {profile['years_experience']}."))
    elif gap <= 2:
        reasons.append(("stretch", f"Asks for {job['min_years']}+ years; you have {profile['years_experience']} ({gap} short)."))
    else:
        reasons.append(("no-fit", f"Asks for {job['min_years']}+ years; you have {profile['years_experience']} ({gap} short)."))

    mode = job["work_mode"]
    if mode == "unknown":
        reasons.append(("stretch", "Work mode is not stated in the posting."))
    elif mode not in profile["work_modes"]:
        reasons.append(("no-fit", f"Job is {mode}; you accept {', '.join(profile['work_modes'])}."))
    else:
        reasons.append(("fit", f"Job is {mode}, which you accept."))

    if mode in ("onsite", "hybrid"):
        if same_place(job["location"], profile["location"]):
            reasons.append(("fit", f"Office is in {job['location']}, your city."))
        elif profile.get("willing_to_relocate"):
            reasons.append(("stretch", f"Office is in {job['location']}; you would relocate."))
        else:
            reasons.append(("no-fit", f"Office is in {job['location']}; you are in {profile['location']} and not relocating."))
    return reasons


def check_rules(state: RunState, deps: Deps) -> dict:
    reasons = fit_reasons(state["job"], deps.profile)
    verdict = max((level for level, _ in reasons), key=RANK.get)
    return {"fit": {"verdict": verdict, "reasons": [{"level": l, "text": t} for l, t in reasons]}}
