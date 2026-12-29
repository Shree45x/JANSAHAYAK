"""Checks every scheme's rules. A wrong answer hurts a citizen, so these must always pass."""
import pytest

from app.rules_engine import check_rules

# For each scheme, a person who meets every condition
GOOD_PROFILES = {
    "pm-kisan": {
        "owns_farm_land": True,
        "land_before_feb_2019": True,
        "is_institution": False,
        "paid_income_tax": False,
        "govt_employee": False,
        "pension_10000_or_more": False,
        "registered_professional": False,
        "public_office": False,
        "is_nri": False,
    },
    "atal-pension-yojana": {"age": 30, "has_bank_account": True, "income_tax_payer": False},
    "pmuy": {
        "gender": "female",
        "age": 30,
        "has_lpg_connection": False,
        "can_sign_poor_household_declaration": True,
    },
}

# Every (scheme, field) pair, so each rule is tested alone
EVERY_FIELD = [(scheme, field) for scheme, good in GOOD_PROFILES.items() for field in good]


@pytest.mark.parametrize("scheme_id", GOOD_PROFILES)
def test_good_profile_is_eligible(scheme_id):
    """Every condition is met, so the answer is yes."""
    assert check_rules(scheme_id, GOOD_PROFILES[scheme_id])["status"] == "eligible"


@pytest.mark.parametrize("scheme_id, field", EVERY_FIELD)
def test_each_rule_can_reject(scheme_id, field):
    """One bad answer at a time: each one alone must make the person not eligible."""
    bad_values = {"age": 17, "gender": "male"}
    good = GOOD_PROFILES[scheme_id]
    bad = bad_values[field] if field in bad_values else not good[field]
    result = check_rules(scheme_id, {**good, field: bad})
    assert result["status"] == "not_eligible"
    assert len(result["reasons"]) == 1


@pytest.mark.parametrize("scheme_id, field", EVERY_FIELD)
def test_missing_answer_is_never_guessed(scheme_id, field):
    """Remove one answer at a time: the engine must ask for it, not guess."""
    profile = {key: value for key, value in GOOD_PROFILES[scheme_id].items() if key != field}
    result = check_rules(scheme_id, profile)
    assert result["status"] == "need_more_info"
    assert result["missing_fields"] == [field]
    assert result["next_question"]


@pytest.mark.parametrize(
    "age, status",
    [(17, "not_eligible"), (18, "eligible"), (39, "eligible"), (40, "not_eligible")],
)
def test_atal_pension_age_limits(age, status):
    """The edges are where mistakes hide: 18 and 39 can join, 17 and 40 cannot."""
    profile = {**GOOD_PROFILES["atal-pension-yojana"], "age": age}
    assert check_rules("atal-pension-yojana", profile)["status"] == status


def test_one_failed_rule_is_enough():
    """An income tax payer gets a clear no, without eight more questions."""
    result = check_rules("pm-kisan", {"paid_income_tax": True})
    assert result["status"] == "not_eligible"
    assert result["next_question"] is None


def test_unknown_scheme_gives_an_error():
    """A wrong scheme name must fail loudly."""
    with pytest.raises(ValueError):
        check_rules("wrong-name", {})