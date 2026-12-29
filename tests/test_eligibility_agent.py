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
    assert fields == {"scheme_id", "age", "has_bank_account", "income_tax_payer"}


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
    second = send_message("हो", "e-retry")
    assert second["messages"][-1].content == first["messages"][-1].content
    assert second["profile"] == {"age": 28}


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
