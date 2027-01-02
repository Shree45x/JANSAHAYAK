"""Checks the graph without calling the real LLM, so tests are free and fast."""
import app.agents.eligibility as eligibility
import app.graph as harness
from app.questions import QUESTIONS
from app.tools.knowledge import list_concepts, load_scheme
import app.compose as compose


def run(text: str, thread_id: str) -> dict:
    """Send one message through the graph and return the final state."""
    config = {"configurable": {"thread_id": thread_id}}
    return harness.graph.invoke({"messages": [("user", text)]}, config)


def fake_llms(monkeypatch, facts: dict, language: str = "en-IN") -> None:
    """Replace the LLMs: always route to eligibility, and return these facts."""
    decision = harness.RouteDecision(route="eligibility", language=language)
    monkeypatch.setattr(harness, "ask_llm_for_route", lambda messages: decision)
    monkeypatch.setattr(eligibility, "extract_facts", lambda messages, scheme_id: dict(facts))


def test_keywords_are_used_when_llm_fails(monkeypatch):
    """When the router LLM is down, the citizen must still reach the right agent."""

    def broken_llm(messages):
        raise TimeoutError("LLM is down")

    fake_llms(monkeypatch, {"scheme_id": "pm-kisan"})
    monkeypatch.setattr(harness, "ask_llm_for_route", broken_llm)
    result = run("Am I eligible for PM-Kisan?", "test-fallback")
    assert result["route"] == "eligibility"


def test_agent_remembers_facts_between_turns(monkeypatch):
    """Facts from turn 1 must still be there in turn 2."""
    fake_llms(monkeypatch, {"scheme_id": "pm-kisan", "owns_farm_land": True})
    first = run("I own land. Can I get PM-Kisan?", "test-memory")
    assert "1 February 2019" in first["messages"][-1].content

    fake_llms(monkeypatch, {"paid_income_tax": True})
    second = run("We pay income tax", "test-memory")
    assert second["profile"]["owns_farm_land"] is True
    assert second["profile"]["paid_income_tax"] is True
    assert "not appear to be eligible" in second["messages"][-1].content


def test_agent_asks_which_scheme(monkeypatch):
    """Without a scheme name, the agent must ask and not assume one."""
    fake_llms(monkeypatch, {})
    result = run("Am I eligible?", "test-no-scheme")
    assert "Which scheme" in result["messages"][-1].content


def test_unsupported_scheme_gets_the_list_of_schemes(monkeypatch):
    """A scheme we have no file for must not get an eligibility answer."""
    fake_llms(monkeypatch, {"scheme_id": "other", "owns_farm_land": True})
    result = run("Can I get Ayushman Bharat?", "test-other")
    assert "can check only these schemes" in result["messages"][-1].content


def test_agent_survives_a_broken_extractor(monkeypatch):
    """When the extractor LLM is down, the citizen gets a polite reply, not a crash."""

    def broken_llm(messages, scheme_id):
        raise TimeoutError("LLM is down")

    fake_llms(monkeypatch, {})
    monkeypatch.setattr(eligibility, "extract_facts", broken_llm)
    result = run("Am I eligible?", "test-broken")
    assert "say that again" in result["messages"][-1].content


def test_llm_fields_match_the_rules():
    """Every rule in every OKF file needs a field the LLM can fill, and a question."""
    rule_fields = {
        rule["field"]
        for concept_id in list_concepts()
        for rule in load_scheme(concept_id)["eligibility"]["all"]
    }
    llm_fields = set(eligibility.CitizenFacts.model_fields) - {"scheme_id", "not_sure", "land_owner"}
    assert llm_fields == rule_fields == set(QUESTIONS)


def test_llm_knows_every_scheme():
    """A new OKF file must also be added to the list of schemes in CitizenFacts."""
    schema = eligibility.CitizenFacts.model_json_schema()["properties"]["scheme_id"]
    assert set(schema["anyOf"][0]["enum"]) == {*list_concepts(), "other"}


def test_reply_is_in_the_citizens_language(monkeypatch):
    """A Hindi speaker gets the translation, and the English draft is kept."""
    fake_llms(monkeypatch, {}, language="hi-IN")
    monkeypatch.setattr(compose, "translate", lambda text, language: "हिंदी जवाब")
    result = run("क्या मैं पात्र हूँ?", "test-hindi")
    assert result["messages"][-1].content == "हिंदी जवाब"
    assert "Which scheme" in result["draft"]


def test_english_reply_when_translation_fails(monkeypatch):
    """When the writer LLM is down, an English reply is better than no reply."""

    def broken_llm(text, language):
        raise TimeoutError("LLM is down")

    fake_llms(monkeypatch, {}, language="mr-IN")
    monkeypatch.setattr(compose, "translate", broken_llm)
    result = run("मी पात्र आहे का?", "test-no-translation")
    assert "Which scheme" in result["messages"][-1].content
