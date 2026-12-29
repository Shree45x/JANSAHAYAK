"""The eligibility agent: collects facts, asks for missing ones, and gives the result."""
import logging
from typing import Literal

from pydantic import BaseModel, Field

from app.llm import ask_for_json, get_extractor_llm
from app.prompts import EXTRACTOR_PROMPT
from app.rules_engine import SCHEME_RULES
from app.state import AgentState
from app.tools.eligibility import check_eligibility
from app.logging_setup import log_failure

logger = logging.getLogger(__name__)


class CitizenFacts(BaseModel):
    """Facts the LLM must look for. null means the user has not told us."""

    scheme_id: Literal["pm_kisan", "other"] | None = Field(
        description="Scheme the user asks about. 'other' = any scheme except PM-Kisan"
    )
    owns_farm_land: bool | None = Field(
        description="true if the family owns farm land in its own name. Rented land = false"
    )
    land_before_feb_2019: bool | None = Field(
        description="true if the land was owned before 1 February 2019, or was inherited"
    )
    is_institution: bool | None = Field(
        description="true if a trust, company or other institution owns the land"
    )
    paid_income_tax: bool | None = Field(
        description="true if anyone in the family paid income tax last year"
    )
    govt_employee: bool | None = Field(
        description="true if anyone is a serving or retired government employee. "
        "MTS, Class IV or Group D staff = false"
    )
    pension_10000_or_more: bool | None = Field(
        description="true if anyone gets a pension of 10,000 rupees or more a month. "
        "Retired MTS, Class IV or Group D staff = false"
    )
    registered_professional: bool | None = Field(
        description="true if anyone is a practising doctor, engineer, lawyer, "
        "chartered accountant or architect"
    )
    public_office: bool | None = Field(
        description="true if anyone was ever a minister, MP, MLA, mayor, district "
        "panchayat chairperson or held a constitutional post"
    )
    is_nri: bool | None = Field(description="true if anyone in the family is an NRI")

def extract_facts(messages: list) -> dict:
    """Ask the LLM to turn the conversation into facts. Keep only the known ones."""
    facts = ask_for_json(get_extractor_llm(), CitizenFacts, EXTRACTOR_PROMPT, messages)
    return facts.model_dump(exclude_none=True)


def write_reply(result: dict) -> str:
    """Turn the result of the rules engine into a sentence for the citizen."""
    if result["status"] == "need_more_info":
        return result["next_question"]
    if result["status"] == "not_eligible":
        return "You do not appear to be eligible. " + " ".join(result["reasons"])
    return (
        "You appear to be eligible for PM-Kisan. "
        "The government makes the final decision after checking your documents."
    )


def eligibility_agent(state: AgentState) -> dict:
    """Update the profile, run the rules, and ask or answer."""
    try:
        facts = extract_facts(state["messages"])
    except Exception as error:
        log_failure(logger, "Could not read the facts", error)
        return {"draft": "Sorry, I could not understand. Please say that again."}

    # A new scheme name replaces the old one. If none was said, keep the old one.
    scheme_id = facts.pop("scheme_id", None) or state.get("scheme_id")
    # New facts are added to the old ones. For the same field, the new one wins.
    profile = {**state.get("profile", {}), **facts}

    # The knowledge agent saves file names (pm-kisan), but the rules use pm_kisan
    rules_id = scheme_id.replace("-", "_") if scheme_id else None

    if scheme_id is None:
        reply = "Which scheme do you want to check?"
    elif rules_id not in SCHEME_RULES:
        reply = "Right now I can check eligibility only for PM-Kisan."
    else:
        reply = write_reply(check_eligibility(rules_id, profile))

    return {"draft": reply, "scheme_id": scheme_id, "profile": profile}