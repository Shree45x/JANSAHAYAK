"""Checks yes/no answers without the LLM, and the help reply. From real chats on 2 Jan 2027."""
import pytest

import app.agents.eligibility as eligibility
import app.agents.knowledge as knowledge
import app.graph as harness
from app.agents.knowledge import KnowledgeAnswer
from app.conversation import send_message
from app.questions import QUESTIONS


def start_check(monkeypatch, text: str, facts: dict, thread_id: str, language: str = "mr-IN") -> dict:
    """Send the first message with fake LLMs. After it, every LLM call is an error."""
    decision = harness.RouteDecision(route="eligibility", language=language)
    monkeypatch.setattr(harness, "ask_llm_for_route", lambda messages: decision)
    monkeypatch.setattr(eligibility, "extract_facts", lambda messages, scheme_id: dict(facts))
    result = send_message(text, thread_id)

    def forbidden(*args):
        raise AssertionError("A short answer must not need the LLM")

    monkeypatch.setattr(harness, "ask_llm_for_route", forbidden)
    monkeypatch.setattr(eligibility, "extract_facts", forbidden)
    return result


def test_income_tax_yes_is_always_a_no(monkeypatch):
    """The chat from the screenshot: "हो" to income tax must never end in "eligible"."""
    start_check(monkeypatch, "mala pm kisan milel ka", {"land_owner": "husband_or_wife"}, "s-tax")
    second = send_message("hoy", "s-tax")
    # The wife owns the land, so we don't ask if an institution owns it
    assert second["draft"] == QUESTIONS["paid_income_tax"]["en-IN"]
    third = send_message("हो", "s-tax")
    assert "not appear to be eligible" in third["draft"]
    assert third["language"] == "mr-IN"


def test_whole_pm_kisan_check_without_the_llm(monkeypatch):
    """Only the first message needs the LLM. All the answers are read by Python."""
    start_check(monkeypatch, "mala pm kisan milel ka", {"land_owner": "me"}, "s-whole")
    result = send_message("हो", "s-whole")
    for answer in ["nahi", "नाही", "No", "nahi.", "नहीं", "nahi"]:
        result = send_message(answer, "s-whole")
    assert "You appear to be eligible for PM-KISAN" in result["draft"]


@pytest.mark.parametrize(
    "answer, age_or_unsure",
    [("28", 28), ("२८", 28), ("माहीत नाही", None), ("pata nahi", None), ("I don’t know", None)],
)
def test_age_and_not_sure(monkeypatch, answer, age_or_unsure):
    """A number is the age, and "I don't know" moves on to the next question."""
    thread_id = f"s-age-{answer}"
    start_check(monkeypatch, "मला अटल पेन्शन मिळेल का?", {}, thread_id)
    result = send_message(answer, thread_id)
    assert result["profile"].get("age") == age_or_unsure
    assert result["draft"] == QUESTIONS["has_bank_account"]["en-IN"]


def test_longer_answers_still_go_to_the_llm(monkeypatch):
    """We read only answers that are clear. Everything else needs the LLM."""
    start_check(monkeypatch, "मला अटल पेन्शन मिळेल का?", {"age": 28}, "s-long")
    facts = {"has_bank_account": True}
    decision = harness.RouteDecision(route="eligibility", language="mr-IN")
    monkeypatch.setattr(harness, "ask_llm_for_route", lambda messages: decision)
    monkeypatch.setattr(eligibility, "extract_facts", lambda messages, scheme_id: dict(facts))
    result = send_message("हो, पोस्टात आहे", "s-long")
    assert result["draft"] == QUESTIONS["income_tax_payer"]["en-IN"]


def test_help_question_gets_a_useful_reply(monkeypatch):
    """Before, this got "I do not have verified information"."""
    answer = KnowledgeAnswer(found=True, answer="It helps farmers.", search_query="")
    monkeypatch.setattr(knowledge, "ask_llm_for_answer", lambda messages, scheme: answer)
    for route, text in [
        ("knowledge", "What is PM-Kisan?"),
        ("help", "mala kay problem ala tr tumhi explain karu shakta ka"),
    ]:
        decision = harness.RouteDecision(route=route, language="mr-IN")
        monkeypatch.setattr(harness, "ask_llm_for_route", lambda messages, d=decision: d)
        result = send_message(text, "s-help")
    assert "मदत करू शकतो" in result["messages"][-1].content
    assert "155261" in result["messages"][-1].content


def test_unknown_answer_gives_the_helpline(monkeypatch):
    """When we don't know, the citizen must still have somewhere to go."""
    decision = harness.RouteDecision(route="knowledge", language="en-IN")
    monkeypatch.setattr(harness, "ask_llm_for_route", lambda messages: decision)
    nothing = KnowledgeAnswer(found=False, answer="", search_query="")
    monkeypatch.setattr(knowledge, "ask_llm_for_answer", lambda messages, scheme: nothing)
    result = send_message("Who invented Ujjwala?", "s-helpline")
    assert "1800-266-6696" in result["draft"]
