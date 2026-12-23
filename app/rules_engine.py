"""Decides who qualifies for a scheme, using plain Python rules and no LLM."""
from collections.abc import Callable
from dataclasses import dataclass


def is_yes(value) -> bool:
    """The rule passes only when the answer is yes."""
    return value is True


def is_no(value) -> bool:
    """The rule passes only when the answer is no."""
    return value is False


@dataclass(frozen=True)
class Rule:
    """One condition of a scheme."""

    field: str                        # which profile field we check
    passes: Callable[[object], bool]  # returns True when the condition is met
    question: str                     # what to ask when we don't know the answer
    fail_reason: str                  # what to say when the condition is not met


# Source: PM-KISAN exclusions published by the Government of India (PIB, 24 Feb 2020)
PM_KISAN_RULES = [
    Rule(
        "owns_farm_land", is_yes,
        "Does your family own farm land in its own name?",
        "The family must own farm land in its own name.",
    ),
    Rule(
        "land_before_feb_2019", is_yes,
        "Did your family own this land before 1 February 2019, or inherit it?",
        "Land bought after 1 February 2019 does not count.",
    ),
    Rule(
        "is_institution", is_no,
        "Is the land owned by an institution, such as a trust or a company?",
        "Land owned by an institution is not covered.",
    ),
    Rule(
        "paid_income_tax", is_no,
        "Did anyone in your family pay income tax last year?",
        "Families with an income tax payer are not covered.",
    ),
    Rule(
        "govt_employee", is_no,
        "Is anyone in your family a serving or retired government employee, "
        "other than MTS, Class IV or Group D staff?",
        "Families of government employees are not covered.",
    ),
    Rule(
        "pension_10000_or_more", is_no,
        "Does anyone in your family get a pension of 10,000 rupees or more a month, "
        "other than retired MTS, Class IV or Group D staff?",
        "Families with a pension of 10,000 rupees or more a month are not covered.",
    ),
    Rule(
        "registered_professional", is_no,
        "Is anyone in your family a practising doctor, engineer, lawyer, "
        "chartered accountant or architect?",
        "Families of registered professionals are not covered.",
    ),
    Rule(
        "public_office", is_no,
        "Has anyone in your family been a minister, MP, MLA, mayor, "
        "district panchayat chairperson or held a constitutional post?",
        "Families of people who held these public offices are not covered.",
    ),
    Rule(
        "is_nri", is_no,
        "Is anyone in your family an NRI?",
        "NRI families are not covered.",
    ),
]

# To add a scheme later, write its rules and add one line here
SCHEME_RULES = {"pm_kisan": PM_KISAN_RULES}


def check_rules(scheme_id: str, profile: dict) -> dict:
    """Check a citizen's profile against every rule of one scheme."""
    if scheme_id not in SCHEME_RULES:
        raise ValueError(f"No rules for scheme: {scheme_id}")

    reasons = []         # conditions the citizen does not meet
    missing_fields = []  # things we don't know yet
    questions = []       # how to ask for them

    for rule in SCHEME_RULES[scheme_id]:
        value = profile.get(rule.field)
        if value is None:
            missing_fields.append(rule.field)
            questions.append(rule.question)
        elif not rule.passes(value):
            reasons.append(rule.fail_reason)

    # One failed rule is enough to say no, even if other answers are missing
    if reasons:
        status = "not_eligible"
    elif missing_fields:
        status = "need_more_info"
    else:
        status = "eligible"

    return {
        "status": status,
        "reasons": reasons,
        "missing_fields": missing_fields,
        "next_question": questions[0] if status == "need_more_info" else None,
    }


if __name__ == "__main__":
    print(check_rules("pm_kisan", {}))
    print(check_rules("pm_kisan", {"owns_farm_land": True, "paid_income_tax": True}))