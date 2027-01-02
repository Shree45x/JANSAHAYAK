"""The eligibility agent: collects facts, asks for missing ones, and gives the result."""
import logging
from typing import Literal
from pydantic import BaseModel, Field, create_model, model_validator
from app.tools.knowledge import list_concepts, load_scheme, search_okf

from app.llm import ask_for_json, get_extractor_llm
from app.prompts import EXTRACTOR_PROMPT
from app.questions import FIELD_OF_QUESTION, QUESTIONS, field_we_asked, read_short_answer
from app.state import AgentState
from app.tools.eligibility import check_eligibility
from app.logging_setup import log_failure

logger = logging.getLogger(__name__)


LandOwner = Literal["me", "husband_or_wife", "child_under_18", "parent", "other_relative"]

# Whose land counts for PM-KISAN: "husband, wife and minor children" (guidelines, page 2).
# The LLM only tells us WHO owns the land. Python decides if that person counts.
OWNERS_THAT_COUNT = {"me", "husband_or_wife", "child_under_18"}


class Facts(BaseModel):
    """The base of CitizenFacts. It repairs an answer where the LLM left out some fields."""

    @model_validator(mode="before")
    @classmethod
    def fill_missing_fields(cls, data: dict) -> dict:
        """Sarvam leaves out a field that the user did not talk about. Groq sends null.

        Both mean the same: we don't know it yet. So we never guess a value here.
        """
        empty = {name: None for name in cls.model_fields}
        return {**empty, "not_sure": False, **data}


class CitizenFacts(Facts):
    """Facts the LLM must look for. null means the user has not told us."""

    scheme_id: Literal["pm-kisan", "atal-pension-yojana", "pmuy", "other"] | None = Field(
        description="Only if the last user message names a scheme. pmuy = Ujjwala gas connection. "
        "'other' = any scheme that is not in this list"
    )
    not_sure: bool = Field(
        description="true only if the user says they do not know the answer "
        "to the assistant's last question"
    )
    land_owner: LandOwner | None = Field(
        description="Only if the user says whose name the farm land is in. "
        "other_relative = uncle, aunt, brother, sister, grandparent, cousin or in-law. "
        "If the user is one of several owners, choose me"
    )
    owns_farm_land: bool | None = Field(
        description="true if the user, the husband or wife, or a child under 18 owns farm land. "
        "Rented land = false"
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
        description="true if anyone on the family's ration card already has a gas (LPG) "
        "connection. A relative who is not on that ration card does not count"
    )
    can_sign_poor_household_declaration: bool | None = Field(
        description="true only if the user says they can sign the poor household declaration"
    )


def facts_model(scheme_id: str | None) -> type[BaseModel]:
    """Keep only the fields this scheme needs, so the LLM cannot fill in any others."""
    scheme = load_scheme(scheme_id)
    if scheme is None:
        return CitizenFacts
    rule_fields = {rule["field"] for rule in scheme["eligibility"]["all"]}
    # land_owner is always there, so we notice when the citizen starts to talk about land
    needed = {"scheme_id", "not_sure", "land_owner"} | rule_fields
    fields = {
        name: (field.annotation, field)
        for name, field in CitizenFacts.model_fields.items()
        if name in needed
    }
    return create_model("CitizenFacts", __base__=Facts, **fields)


def extract_facts(messages: list, scheme_id: str | None) -> dict:
    """Ask the LLM to turn the last question and answer into facts. Keep only the known ones."""
    # Older facts are already saved in the profile, so two messages are enough
    model = facts_model(scheme_id)
    facts = ask_for_json(get_extractor_llm(), model, EXTRACTOR_PROMPT, messages[-2:])
    return facts.model_dump(exclude_none=True)


def scheme_about_land(scheme_id: str | None, messages: list) -> str | None:
    """The citizen talked about land. Return the scheme that this is about."""
    # Ujjwala's declaration question is about land too, so there it is only an answer
    if field_we_asked(messages) == "can_sign_poor_household_declaration":
        return scheme_id
    about_land = [
        concept_id
        for concept_id in list_concepts()
        if any(rule["field"] == "owns_farm_land"
               for rule in load_scheme(concept_id)["eligibility"]["all"])
    ]
    # Change the scheme only when there is exactly one choice. Never guess.
    if scheme_id in about_land or len(about_land) != 1:
        return scheme_id
    return about_land[0]


def write_reply(result: dict, title: str) -> str:
    """Turn the result of the rules engine into a sentence for the citizen."""
    if result["status"] == "need_more_info":
        return result["next_question"]
    if result["status"] == "not_sure":
        questions = " ".join(QUESTIONS[field]["en-IN"] for field in result["missing_fields"])
        return (
            f"I cannot say for sure if you can get {title}, because something is still missing. "
            f"Please find this out and tell me: {questions}"
        )
    if result["status"] == "not_eligible":
        return f"You do not appear to be eligible for {title}. " + " ".join(result["reasons"])
    return (
        f"You appear to be eligible for {title}. "
        "The government makes the final decision after checking your documents."
    )


def update_unsure(state: AgentState, profile: dict, said_not_sure: bool) -> list[str]:
    """Return the fields the citizen could not answer, so we don't ask about them again."""
    unsure = set(state.get("unsure", []))
    asked = field_we_asked(state["messages"])
    if asked and asked not in profile:
        # How many times did the bot ask this question in this chat?
        times = sum(FIELD_OF_QUESTION.get(msg.content) == asked for msg in state["messages"])
        # Two unclear answers are enough. This makes an endless loop impossible.
        if said_not_sure or times >= 2:
            unsure.add(asked)
    # If the citizen found out the answer later, the field is not unsure any more
    return sorted(field for field in unsure if field not in profile)


def eligibility_agent(state: AgentState) -> dict:
    """Update the profile, run the rules, and ask or answer."""
    # A scheme named in this message wins. If none was named, keep the old one.
    named = search_okf(state["messages"][-1].content)
    scheme_id = named[0] if named else state.get("scheme_id")
    try:
        # "हो", "nahi" or "28" is clear, so Python reads it. Only other answers need the LLM.
        facts = read_short_answer(state["messages"])
        if facts is None:
            facts = extract_facts(state["messages"], scheme_id)
    except Exception as error:
        log_failure(logger, "Could not read the facts", error)
        if load_scheme(scheme_id) is None:
            return {"draft": "Sorry, I could not understand. Please say that again."}
        facts = None  # nothing new, so the rules engine asks the same question again

    llm_worked = facts is not None
    facts = facts or {}
    llm_scheme = facts.pop("scheme_id", None)
    said_not_sure = facts.pop("not_sure", False)
    if not named and llm_scheme:
        scheme_id = llm_scheme
    land_owner = facts.pop("land_owner", None)
    if land_owner:
        facts["owns_farm_land"] = land_owner in OWNERS_THAT_COUNT
        if not named and not llm_scheme:
            scheme_id = scheme_about_land(scheme_id, state["messages"])
    # New facts are added to the old ones. For the same field, the new one wins.
    profile = {**state.get("profile", {}), **facts}
    if profile.get("owns_farm_land"):
        # A person owns the land, so we don't need to ask if an institution owns it
        profile.setdefault("is_institution", False)
    unsure = state.get("unsure", [])
    if llm_worked:  # a broken LLM is our problem, not an unclear answer
        unsure = update_unsure(state, profile, said_not_sure)
    update = {"scheme_id": scheme_id, "profile": profile, "unsure": unsure}

    if scheme_id is None:
        return {**update, "draft": "Which scheme do you want to check?"}

    scheme = load_scheme(scheme_id)
    if scheme is None:
        titles = ", ".join(load_scheme(concept_id)["title"] for concept_id in list_concepts())
        return {**update, "draft": f"Right now I can check only these schemes: {titles}."}

    result = check_eligibility(scheme_id, profile, unsure)
    return {
        **update,
        "draft": write_reply(result, scheme["title"]),
        "source": scheme["official_link"],
        "tools_used": ["check_eligibility"],
    }
