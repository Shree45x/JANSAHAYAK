"""Checks the bugs we found in a real chat on 29 Dec 2026, so they never come back."""
import pytest

import app.agents.eligibility as eligibility
import app.compose as compose
import app.graph as harness
from app.conversation import send_message
from app.questions import QUESTIONS


def fake_turn(monkeypatch, facts: dict, language: str) -> None:
    """Choose the eligibility agent, and return these facts and this language."""
    decision = harness.RouteDecision(route="eligibility", language=language)
    monkeypatch.setattr(harness, "ask_llm_for_route", lambda messages: decision)
    monkeypatch.setattr(eligibility, "extract_facts", lambda messages, scheme_id: dict(facts))


def test_llm_sees_only_the_fields_of_this_scheme():
    """Atal Pension must not offer PM-KISAN's paid_income_tax, or the LLM may guess it."""
    fields = set(eligibility.facts_model("atal-pension-yojana").model_fields)
    assert fields == {"scheme_id", "not_sure", "land_owner", "age", "has_bank_account", "income_tax_payer"}


def test_short_answer_keeps_the_language(monkeypatch):
    """The router called the Marathi "नाही" Hindi. The reply must stay in Marathi."""
    monkeypatch.setattr(compose, "translate", lambda text, language: language)
    fake_turn(monkeypatch, {"age": 28, "has_bank_account": True}, "mr-IN")
    send_message("मला अटल पेन्शन मिळेल का?", "e-language")
    fake_turn(monkeypatch, {"income_tax_payer": False}, "hi-IN")
    result = send_message("नाही", "e-language")
    assert result["language"] == "mr-IN"
    assert "appear to be eligible" in result["draft"]


def test_same_question_again_when_the_llm_fails(monkeypatch):
    """After a rate limit, ask the question again and keep the facts."""
    fake_turn(monkeypatch, {"age": 28}, "mr-IN")
    first = send_message("मला अटल पेन्शन मिळेल का?", "e-retry")

    def broken_llm(messages, scheme_id):
        raise TimeoutError("Too many requests")

    monkeypatch.setattr(eligibility, "extract_facts", broken_llm)
    # Not a plain "हो", because Python reads that one without the LLM
    second = send_message("पोस्टात आहे", "e-retry")
    assert second["messages"][-1].content == first["messages"][-1].content
    assert second["profile"] == {"age": 28}


def test_i_do_not_know_moves_to_the_next_question(monkeypatch):
    """Before 2 Jan 2027, "I don't know" gave the same question again, forever."""
    fake_turn(monkeypatch, {"age": 28}, "en-IN")
    first = send_message("Can I get Atal Pension? I am 28", "e-unsure")
    assert first["draft"] == QUESTIONS["has_bank_account"]["en-IN"]

    fake_turn(monkeypatch, {"not_sure": True}, "en-IN")
    second = send_message("I don't know", "e-unsure")
    assert second["draft"] == QUESTIONS["income_tax_payer"]["en-IN"]

    # Everything else is fine, so we say which answer is still missing. Never "eligible".
    fake_turn(monkeypatch, {"income_tax_payer": False}, "en-IN")
    third = send_message("No", "e-unsure")
    assert "cannot say for sure" in third["draft"]
    assert QUESTIONS["has_bank_account"]["en-IN"] in third["draft"]

    # The citizen found out, so now we can decide
    fake_turn(monkeypatch, {"has_bank_account": True}, "en-IN")
    last = send_message("I checked, I have a bank account", "e-unsure")
    assert "You appear to be eligible" in last["draft"]


def test_unclear_answers_cannot_cause_a_loop(monkeypatch):
    """Even if the LLM does not notice "not sure", we ask the same question only twice."""
    fake_turn(monkeypatch, {"age": 28}, "en-IN")
    send_message("Can I get Atal Pension? I am 28", "e-loop")
    fake_turn(monkeypatch, {}, "en-IN")
    second = send_message("hmm", "e-loop")
    assert second["draft"] == QUESTIONS["has_bank_account"]["en-IN"]
    third = send_message("hmm", "e-loop")
    assert third["draft"] == QUESTIONS["income_tax_payer"]["en-IN"]


@pytest.mark.parametrize(
    "text, route",
    [
        ("हो", "eligibility"),
        ("yes", "eligibility"),
        ("What is PM-Kisan?", "knowledge"),  # a new question, not an answer
    ],
)
def test_answer_reaches_the_agent_when_the_router_fails(monkeypatch, text, route):
    """Before 2 Jan 2027, "yes" went to the knowledge agent when the router LLM was down."""
    thread_id = f"e-router-{text}"
    fake_turn(monkeypatch, {}, "mr-IN")
    send_message("मला अटल पेन्शन मिळेल का?", thread_id)

    def broken_router(messages):
        raise TimeoutError("LLM is down")

    monkeypatch.setattr(harness, "ask_llm_for_route", broken_router)
    assert send_message(text, thread_id)["route"] == route


def test_our_questions_never_need_the_llm(monkeypatch):
    """The Marathi question is our own text. conftest.py blocks the real LLM."""
    fake_turn(monkeypatch, {}, "mr-IN")
    result = send_message("मला अटल पेन्शन मिळेल का?", "e-fixed")
    assert result["messages"][-1].content == QUESTIONS["age"]["mr-IN"]


@pytest.mark.parametrize("field", QUESTIONS)
def test_every_question_has_three_languages(field):
    """A missing language would crash a real conversation."""
    assert set(QUESTIONS[field]) == {"en-IN", "hi-IN", "mr-IN"}
    assert all(QUESTIONS[field].values())


@pytest.mark.parametrize("scheme_id", [None, "pm-kisan", "atal-pension-yojana", "pmuy"])
def test_missing_fields_mean_not_told_yet(scheme_id):
    """Sarvam left out every field that the citizen did not talk about, and we crashed."""
    model = eligibility.facts_model(scheme_id)
    facts = model.model_validate({"scheme_id": "pm-kisan"}).model_dump(exclude_none=True)
    assert facts == {"scheme_id": "pm-kisan", "not_sure": False}


def test_llm_must_still_send_every_field():
    """The repair must not change the format we ask for, because Groq needs all the fields."""
    schema = eligibility.facts_model("atal-pension-yojana").model_json_schema()
    assert set(schema["required"]) == set(schema["properties"])


def test_a_wrong_value_is_still_an_error():
    """We only repair missing fields. A strange age must not become a fact."""
    with pytest.raises(ValueError):
        eligibility.facts_model("atal-pension-yojana").model_validate({"age": "young"})
