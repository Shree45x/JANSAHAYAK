"""Checks that the knowledge agent answers only from the scheme files."""
import pytest

import app.agents.eligibility as eligibility
import app.agents.knowledge as knowledge
import app.graph as harness
from app.agents.knowledge import KnowledgeAnswer
from app.conversation import send_message
from app.tools.knowledge import search_okf


def fake_route(monkeypatch, route: str) -> None:
    """Make the supervisor always choose this agent."""
    decision = harness.RouteDecision(route=route, language="en-IN")
    monkeypatch.setattr(harness, "ask_llm_for_route", lambda messages: decision)


def fake_answer(monkeypatch, found: bool, answer: str) -> None:
    """Send every message to the knowledge agent, and return this answer."""
    fake_route(monkeypatch, "knowledge")
    result = KnowledgeAnswer(found=found, answer=answer, search_query="")
    monkeypatch.setattr(knowledge, "ask_llm_for_answer", lambda messages, scheme: result)


@pytest.mark.parametrize(
    "question, expected",
    [
        ("What is PM-Kisan?", ["pm-kisan"]),
        ("पीएम-किसान में कितना पैसा मिलता है?", ["pm-kisan"]),
        ("अटल पेन्शन योजना काय आहे?", ["atal-pension-yojana"]),
        ("उज्ज्वला योजना क्या है?", ["pmuy"]),
        ("What is a Kisan Credit Card?", []),
        ("Does it pay for therapy?", []),
    ],
)
def test_search_finds_the_right_scheme(question, expected):
    """The right scheme in three languages, and nothing when nothing matches."""
    assert search_okf(question) == expected


def test_answer_comes_with_the_official_link(monkeypatch):
    """A good answer is used as it is, with its link."""
    fake_answer(monkeypatch, True, "You get 6000 rupees a year.")
    result = send_message("How much money does PM-Kisan give?", "k-good")
    assert result["draft"] == "You get 6000 rupees a year."
    assert result["source"] == "https://pmkisan.gov.in"


def test_made_up_number_is_blocked(monkeypatch):
    """9,999 is not in the file, so the citizen must not hear it."""
    fake_answer(monkeypatch, True, "You get 9,999 rupees a year.")
    result = send_message("How much money does PM-Kisan give?", "k-number")
    assert "9,999" not in result["draft"]
    assert "do not have verified information" in result["draft"]


def test_says_when_it_does_not_know(monkeypatch):
    """No answer in the file means an honest reply."""
    fake_answer(monkeypatch, False, "")
    result = send_message("When is the next PM-Kisan instalment?", "k-unknown")
    assert "do not have verified information" in result["draft"]


def test_follow_up_keeps_the_scheme(monkeypatch):
    """'How much money?' is still about PM-Kisan. A later scam warning has no link."""
    fake_answer(monkeypatch, True, "It helps farmer families.")
    send_message("What is PM-Kisan?", "k-follow")
    result = send_message("How much money?", "k-follow")
    assert result["scheme_id"] == "pm-kisan"
    result = send_message("Someone is asking for my OTP", "k-follow")
    assert result["source"] is None


def test_asks_which_scheme(monkeypatch):
    """No scheme name at all: ask, do not guess."""
    fake_answer(monkeypatch, True, "")
    result = send_message("How much money will I get?", "k-which")
    assert "Which scheme" in result["draft"]


def test_polite_reply_when_the_llm_fails(monkeypatch):
    """conftest.py blocks the real LLM, so this is what a failure looks like."""
    fake_route(monkeypatch, "knowledge")
    result = send_message("What is PM-Kisan?", "k-broken")
    assert "Please ask again" in result["draft"]


@pytest.mark.parametrize(
    "scheme_name, expected",
    [("PM-Kisan", "farm land"), ("Atal Pension", "How old")],
)
def test_can_i_get_it_after_a_question(monkeypatch, scheme_name, expected):
    """Ask about a scheme, then 'can I get it?': both agents must share the scheme id."""
    fake_answer(monkeypatch, True, "It is a government scheme.")
    send_message(f"What is {scheme_name}?", f"k-switch-{scheme_name}")
    fake_route(monkeypatch, "eligibility")
    monkeypatch.setattr(eligibility, "extract_facts", lambda messages, scheme_id: {})
    result = send_message("Can I get it?", f"k-switch-{scheme_name}")
    assert expected in result["draft"]
    
    
    

def test_question_after_an_eligibility_check(monkeypatch):
    """Check eligibility first, then 'what documents?': still about PM-Kisan."""
    fake_route(monkeypatch, "eligibility")
    monkeypatch.setattr(eligibility, "extract_facts", lambda messages, scheme_id: {"scheme_id": "pm-kisan"})
    send_message("Can I get PM-Kisan?", "k-reverse")
    fake_answer(monkeypatch, True, "You need your Aadhaar number.")
    result = send_message("What documents do I need?", "k-reverse")
    assert result["draft"] == "You need your Aadhaar number."