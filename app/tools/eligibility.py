"""The eligibility tool: gives agents one simple way to use the rules engine."""
from app.rules_engine import check_rules


def check_eligibility(scheme_id: str, profile: dict, unsure: list[str] | None = None) -> dict:
    """Return eligible, not_eligible, need_more_info or not_sure, with the reasons."""
    return check_rules(scheme_id, profile, unsure)