"""Checks messages like "my uncle has land, can I get it?". From a real chat on 2 Jan 2027."""
import pytest

import app.agents.eligibility as eligibility
import app.graph as harness
from app.conversation import send_message
from app.language import guess_language
from app.questions import QUESTIONS


def fake_turn(monkeypatch, facts: dict) -> None:
    """Choose the eligibility agent, and return these facts from the LLM."""
    decision = harness.RouteDecision(route="eligibility", language="en-IN")
    monkeypatch.setattr(harness, "ask_llm_for_route", lambda messages: decision)
    monkeypatch.setattr(eligibility, "extract_facts", lambda messages, scheme_id: dict(facts))


@pytest.mark.parametrize("owner", ["parent", "other_relative"])
def test_land_of_a_relative_does_not_count(monkeypatch, owner):
    """PM-KISAN counts only husband, wife and children under 18 (guidelines, page 2)."""
    fake_turn(monkeypatch, {"land_owner": owner})
    result = send_message("My uncle has land. Can I get PM-Kisan?", f"r-{owner}")
    assert "not appear to be eligible for PM-KISAN" in result["draft"]
    assert "that person can apply" in result["draft"]


@pytest.mark.parametrize("owner", ["me", "husband_or_wife", "child_under_18"])
def test_land_of_the_small_family_counts(monkeypatch, owner):
    """The land is fine, so the next question comes."""
    fake_turn(monkeypatch, {"land_owner": owner})
    result = send_message("My wife has land. Can I get PM-Kisan?", f"r-{owner}")
    # A person owns it, so we already know that no institution owns it
    assert result["profile"] == {"owns_farm_land": True, "is_institution": False}
    assert result["draft"] == QUESTIONS["land_before_feb_2019"]["en-IN"]


def test_python_wins_when_the_llm_says_both(monkeypatch):
    """The LLM may also fill in owns_farm_land. The owner decides, by our rule."""
    fake_turn(monkeypatch, {"land_owner": "other_relative", "owns_farm_land": True})
    result = send_message("My uncle has land. Can I get PM-Kisan?", "r-both")
    assert result["profile"] == {"owns_farm_land": False}


def test_land_changes_the_scheme_from_ujjwala_to_pm_kisan(monkeypatch):
    """The bot asked about gas again when the citizen talked about land."""
    fake_turn(monkeypatch, {})
    send_message("Can I get Ujjwala?", "r-switch")
    fake_turn(monkeypatch, {"land_owner": "other_relative"})
    result = send_message("mazya kaka chya navaver jamin ahe mgh", "r-switch")
    assert result["scheme_id"] == "pm-kisan"
    assert "PM-KISAN" in result["draft"]


def test_land_can_also_be_an_answer_for_ujjwala(monkeypatch):
    """Ujjwala's last question is about land too, so stay with Ujjwala there."""
    good = {"gender": "female", "age": 30, "has_lpg_connection": False}
    fake_turn(monkeypatch, good)
    first = send_message("Can I get Ujjwala?", "r-stay")
    assert first["draft"] == QUESTIONS["can_sign_poor_household_declaration"]["en-IN"]
    fake_turn(monkeypatch, {"land_owner": "me"})
    assert send_message("We have 2 acres", "r-stay")["scheme_id"] == "pmuy"


@pytest.mark.parametrize(
    "text, language",
    [
        ("asel tr kay", "mr-IN"),
        ("mazya kaka chya navaver jamin ahe mgh", "mr-IN"),
        ("mere chacha ke naam par zameen hai", "hi-IN"),
        ("My uncle has land", "en-IN"),
    ],
)
def test_marathi_in_english_letters(monkeypatch, text, language):
    """The router LLM called "asel tr kay" Hindi, so the answer came in Hindi."""
    assert guess_language(text) == language
    wrong = "hi-IN" if language == "mr-IN" else language
    decision = harness.RouteDecision(route="knowledge", language=wrong)
    monkeypatch.setattr(harness, "ask_llm_for_route", lambda messages: decision)
    assert send_message(text, f"r-lang-{text}")["language"] == language
