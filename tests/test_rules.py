"""Checks the PM-Kisan rules. These must always pass: a wrong answer hurts a citizen."""
import pytest

from app.rules_engine import check_rules

# A family that meets every PM-Kisan condition
GOOD_PROFILE = {
    "owns_farm_land": True,
    "land_before_feb_2019": True,
    "is_institution": False,
    "paid_income_tax": False,
    "govt_employee": False,
    "pension_10000_or_more": False,
    "registered_professional": False,
    "public_office": False,
    "is_nri": False,
}


def test_good_profile_is_eligible():
    """Every condition is met, so the answer is yes."""
    assert check_rules("pm_kisan", GOOD_PROFILE)["status"] == "eligible"


@pytest.mark.parametrize("field", GOOD_PROFILE)
def test_each_rule_can_reject(field):
    """Flip one answer at a time: each one alone must make the family not eligible."""
    profile = {**GOOD_PROFILE, field: not GOOD_PROFILE[field]}
    result = check_rules("pm_kisan", profile)
    assert result["status"] == "not_eligible"
    assert len(result["reasons"]) == 1


@pytest.mark.parametrize("field", GOOD_PROFILE)
def test_missing_answer_is_never_guessed(field):
    """Remove one answer at a time: the engine must ask for it, not guess."""
    profile = {key: value for key, value in GOOD_PROFILE.items() if key != field}
    result = check_rules("pm_kisan", profile)
    assert result["status"] == "need_more_info"
    assert result["missing_fields"] == [field]
    assert result["next_question"]


def test_one_failed_rule_is_enough():
    """An income tax payer gets a clear no, without eight more questions."""
    result = check_rules("pm_kisan", {"paid_income_tax": True})
    assert result["status"] == "not_eligible"
    assert result["next_question"] is None


def test_unknown_scheme_gives_an_error():
    """A wrong scheme name must fail loudly."""
    with pytest.raises(ValueError):
        check_rules("wrong_name", GOOD_PROFILE)