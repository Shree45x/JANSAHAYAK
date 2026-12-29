"""The eligibility agent: collects facts, asks for missing ones, and gives the result."""
import logging
from typing import Literal
from pydantic import BaseModel, Field, create_model
from app.tools.knowledge import list_concepts, load_scheme, search_okf

from app.llm import ask_for_json, get_extractor_llm
from app.prompts import EXTRACTOR_PROMPT
from app.state import AgentState
from app.tools.eligibility import check_eligibility
from app.logging_setup import log_failure

logger = logging.getLogger(__name__)


class CitizenFacts(BaseModel):
    """Facts the LLM must look for. null means the user has not told us."""

    scheme_id: Literal["pm-kisan", "atal-pension-yojana", "pmuy", "other"] | None = Field(
        description="Only if the last user message names a scheme. pmuy = Ujjwala gas connection. "
        "'other' = any scheme that is not in this list"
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
    
    # About the person who is applying
    age: int | None = Field(description="age in years of the person who is applying")
    gender: Literal["female", "male", "other"] | None = Field(
        description="gender of the person who is applying"
    )
    has_bank_account: bool | None = Field(
        description="true if this person has a savings account in a bank or post office"
    )
    income_tax_payer: bool | None = Field(
        description="true if this person pays income tax now or ever paid it"
    )
    has_lpg_connection: bool | None = Field(
        description="true if anyone in the household already has a gas (LPG) connection"
    )
    can_sign_poor_household_declaration: bool | None = Field(
        description="true only if the user says they can sign the poor household declaration"
    )
def facts_model(scheme_id: str | None) -> type[BaseModel]:
    """Keep only the fields this scheme needs, so the LLM cannot fill in any others."""
    scheme = load_scheme(scheme_id)
    if scheme is None:
        return CitizenFacts
    needed = {"scheme_id", *(rule["field"] for rule in scheme["eligibility"]["all"])}
    fields = {
        name: (field.annotation, field)
        for name, field in CitizenFacts.model_fields.items()
        if name in needed
    }
    return create_model("CitizenFacts", **fields)


def extract_facts(messages: list, scheme_id: str | None) -> dict:
    """Ask the LLM to turn the last question and answer into facts. Keep only the known ones."""
    # Older facts are already saved in the profile, so two messages are enough
    model = facts_model(scheme_id)
    facts = ask_for_json(get_extractor_llm(), model, EXTRACTOR_PROMPT, messages[-2:])
    return facts.model_dump(exclude_none=True)


def write_reply(result: dict, title: str) -> str:
    """Turn the result of the rules engine into a sentence for the citizen."""
    if result["status"] == "need_more_info":
        return result["next_question"]
    if result["status"] == "not_eligible":
        return f"You do not appear to be eligible for {title}. " + " ".join(result["reasons"])
    return (
        f"You appear to be eligible for {title}. "
        "The government makes the final decision after checking your documents."
    )

def eligibility_agent(state: AgentState) -> dict:
    """Update the profile, run the rules, and ask or answer."""
    # A scheme named in this message wins. If none was named, keep the old one.
    named = search_okf(state["messages"][-1].content)
    scheme_id = named[0] if named else state.get("scheme_id")
    try:
        facts = extract_facts(state["messages"], scheme_id)
    except Exception as error:
        log_failure(logger, "Could not read the facts", error)
        if load_scheme(scheme_id) is None:
            return {"draft": "Sorry, I could not understand. Please say that again."}
        facts = {}  # nothing new, so the rules engine asks the same question again

    llm_scheme = facts.pop("scheme_id", None)
    if not named and llm_scheme:
        scheme_id = llm_scheme
    # New facts are added to the old ones. For the same field, the new one wins.
    profile = {**state.get("profile", {}), **facts}
    update = {"scheme_id": scheme_id, "profile": profile}

    if scheme_id is None:
        return {**update, "draft": "Which scheme do you want to check?"}

    scheme = load_scheme(scheme_id)
    if scheme is None:
        titles = ", ".join(load_scheme(concept_id)["title"] for concept_id in list_concepts())
        return {**update, "draft": f"Right now I can check only these schemes: {titles}."}

    result = check_eligibility(scheme_id, profile)
    return {
        **update,
        "draft": write_reply(result, scheme["title"]),
        "source": scheme["official_link"],
    }