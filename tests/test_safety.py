"""Checks that personal numbers are hidden, and scams are caught without an LLM."""
import pytest
from langchain_core.messages import HumanMessage

import app.graph as harness
from app.conversation import send_message
from app.language import guess_language
from app.safety import hide_personal_numbers, looks_like_scam, might_be_scam


@pytest.mark.parametrize(
    "text, expected",
    [
        ("My Aadhaar is 1234 5678 9012", "My Aadhaar is [AADHAAR HIDDEN]"),
        ("मेरा आधार १२३४५६७८९०१२ है", "मेरा आधार [AADHAAR HIDDEN] है"),
        ("Call me on 9876543210", "Call me on [PHONE HIDDEN]"),
        ("Call +91 98765 43210", "Call [PHONE HIDDEN]"),
        ("Account 12345678901234", "Account [NUMBER HIDDEN]"),
    ],
)
def test_personal_numbers_are_hidden(text, expected):
    """Aadhaar, phone and account numbers must never stay in the text."""
    assert hide_personal_numbers(text) == expected


@pytest.mark.parametrize(
    "text", ["I have 2 acres", "Pension is 12000", "Bought in 2018", "PIN code 411038"]
)
def test_useful_numbers_stay(text):
    """The agents need land, money, years and PIN codes, so do not hide them."""
    assert hide_personal_numbers(text) == text


@pytest.mark.parametrize(
    "text",
    [
        "Someone is asking for 500 rupees for PM-Kisan",
        "एक एजेंट मुझसे OTP मांग रहा है",
        "पीएम किसान के लिए 500 रुपये मांगे",
        "मला व्हॉट्सअॅपवर पीएम किसानची लिंक आली",
        "ते माझ्याकडे पैसे मागत आहेत",
        "agent OTP maang raha hai",
        "The agent asked me for 500 rupees",
        "Agent wants 500 rupees to add my name",
        "I received a link on SMS",
    ],
)
def test_scams_are_found(text):
    """Common scam messages in three languages."""
    assert looks_like_scam(text)


@pytest.mark.parametrize(
    "text",
    [
        "पीएम किसान में कितना पैसा मिलता है?",
        "मागील हप्त्याचे पैसे कधी मिळतील?",
        "Do I need an OTP for e-KYC?",
        "Send me the official link",
        "हाँ",
        # These were wrongly called scams before 2 Jan 2027
        "Is any fee asked for the PM-Kisan application?",
        "I asked at the bank, when will the money come?",
        "Which documents are asked for, and how much money will I get?",
        "Kya form bharne ke liye fee maangte hain?",
        "I got a gas connection, where is the official link?",
        "पीएम किसान का पैसा मांगने के लिए क्या करें?",
        "अर्जासाठी फी मागतात का?",
        "She wants to know how much money she gets",
        "Someone is asking for feedback",
    ],
)
def test_normal_questions_are_not_scams(text):
    """Money, OTP or a link alone is a normal question."""
    assert not looks_like_scam(text)


def test_possible_scam_still_gets_a_warning_when_the_llm_is_down(monkeypatch):
    """We are not sure about this one. Without the LLM, a warning is the safer choice."""

    def broken(messages):
        raise RuntimeError("The LLM is down")

    text = "He told me the fee is 500, he asked today"
    assert not looks_like_scam(text)
    assert might_be_scam(text)
    monkeypatch.setattr(harness, "ask_llm_for_route", broken)
    result = send_message(text, "test-maybe-scam")
    assert result["route"] == "scam"
    assert "1930" in result["messages"][-1].content


def test_language_is_guessed():
    """The fixed warning needs the right language without an LLM."""
    assert guess_language("ते माझ्याकडे पैसे मागत आहेत") == "mr-IN"
    assert guess_language("वो पैसे मांग रहा है") == "hi-IN"
    assert guess_language("He wants money") == "en-IN"


def test_marathi_is_kept_when_the_router_fails(monkeypatch):
    """The supervisor's backup must not treat Marathi as Hindi."""

    def broken(messages):
        raise RuntimeError("The LLM is down")

    monkeypatch.setattr(harness, "ask_llm_for_route", broken)
    message = HumanMessage("अटल पेन्शन योजना काय आहे?")
    result = harness.supervisor({"messages": [message]})
    assert result == {"route": "knowledge", "language": "mr-IN"}


def test_scam_gets_a_warning_without_any_llm(monkeypatch):
    """The LLM must not run, and the next normal message must work again."""

    def forbidden(messages):
        raise AssertionError("The LLM must not be called for a scam")

    monkeypatch.setattr(harness, "ask_llm_for_route", forbidden)
    result = send_message("एक एजेंट मुझसे OTP मांग रहा है", "test-scam")
    assert result["route"] == "scam"
    assert "1930" in result["messages"][-1].content

    decision = harness.RouteDecision(route="knowledge", language="en-IN")
    monkeypatch.setattr(harness, "ask_llm_for_route", lambda messages: decision)
    result = send_message("What is PM-Kisan?", "test-scam")
    assert result["route"] == "knowledge"


def test_llm_can_also_send_to_the_warning(monkeypatch):
    """The supervisor catches scams that the word lists miss."""
    decision = harness.RouteDecision(route="scam", language="mr-IN")
    monkeypatch.setattr(harness, "ask_llm_for_route", lambda messages: decision)
    result = send_message("कोणीतरी मला फसवलं", "test-llm-scam")
    assert "फसवणूक" in result["messages"][-1].content


def test_aadhaar_is_never_saved(monkeypatch):
    """Look through every saved step: the number must not be in any of them."""
    decision = harness.RouteDecision(route="knowledge", language="en-IN")
    monkeypatch.setattr(harness, "ask_llm_for_route", lambda messages: decision)
    send_message("My Aadhaar is 1234 5678 9012", "test-aadhaar")
    config = {"configurable": {"thread_id": "test-aadhaar"}}
    history = str(list(harness.graph.get_state_history(config)))
    assert "AADHAAR HIDDEN" in history
    assert "5678" not in history