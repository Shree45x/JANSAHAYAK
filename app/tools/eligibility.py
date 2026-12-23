"""The eligibility tool: gives agents one simple way to use the rules engine."""
from app.rules_engine import check_rules


def check_eligibility(scheme_id: str, profile: dict) -> dict:
    """Return eligible, not_eligible or need_more_info, with the reasons."""
    return check_rules(scheme_id, profile)