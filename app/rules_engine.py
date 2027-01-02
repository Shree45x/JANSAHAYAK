"""Decides who qualifies for a scheme. The rules come from the OKF files, and no LLM is used."""
import operator

from app.questions import QUESTIONS
from app.tools.knowledge import load_scheme

# Turns the text in the OKF file into a real comparison
OPERATORS = {
    ">=": operator.ge,
    "<=": operator.le,
    "<": operator.lt,
    "==": operator.eq,
}


def check_rules(scheme_id: str, profile: dict, unsure: list[str] | None = None) -> dict:
    """Check a citizen's profile against every rule in the scheme's OKF file.

    unsure = fields the citizen does not know. We don't ask about them again,
    but we also never say "eligible" while one of them is open.
    """
    scheme = load_scheme(scheme_id)
    if scheme is None:
        raise ValueError(f"No scheme file for: {scheme_id}")

    reasons = []         # conditions the citizen does not meet
    missing_fields = []  # things we don't know yet

    for rule in scheme["eligibility"]["all"]:
        field = rule["field"]
        value = profile.get(field)
        if value is None:
            # One field can have two rules, such as age, but we ask only once
            if field not in missing_fields:
                missing_fields.append(field)
        elif not OPERATORS[rule["op"]](value, rule["value"]):
            reasons.append(rule["reason"])

    # The fields we can still ask about
    to_ask = [field for field in missing_fields if field not in (unsure or [])]

    # One failed rule is enough to say no, even if other answers are missing
    if reasons:
        status = "not_eligible"
    elif to_ask:
        status = "need_more_info"
    elif missing_fields:
        status = "not_sure"  # only the answers the citizen does not know are left
    else:
        status = "eligible"

    return {
        "status": status,
        "reasons": reasons,
        "missing_fields": missing_fields,
        "next_question": QUESTIONS[to_ask[0]]["en-IN"] if status == "need_more_info" else None,
    }


if __name__ == "__main__":
    print(check_rules("pm-kisan", {}))
    print(check_rules("atal-pension-yojana", {"age": 40}))
    print(check_rules("pmuy", {"gender": "female", "age": 30}))