"""Checks the API without calling the real LLM or Pinecone."""
import pytest
from fastapi.testclient import TestClient

import app.agents.eligibility as eligibility
import app.agents.knowledge as knowledge
import app.graph as harness
import app.main as main
from app.agents.knowledge import KnowledgeAnswer
from app.questions import QUESTIONS

# Without "with", the startup code (logs and warm-up) does not run in the tests
client = TestClient(main.app)


def fake_llms(monkeypatch, route: str, language: str = "en-IN", facts: dict | None = None) -> None:
    """Replace every LLM call with a fixed answer."""
    decision = harness.RouteDecision(route=route, language=language)
    monkeypatch.setattr(harness, "ask_llm_for_route", lambda messages: decision)
    monkeypatch.setattr(eligibility, "extract_facts", lambda messages, scheme_id: dict(facts or {}))
    answer = KnowledgeAnswer(found=True, answer="It helps farmers.", search_query="")
    monkeypatch.setattr(knowledge, "ask_llm_for_answer", lambda messages, scheme: answer)


def chat(text: str, session_id: str) -> dict:
    """Send one message and return the JSON answer."""
    response = client.post("/chat", json={"text": text, "session_id": session_id})
    assert response.status_code == 200, response.text
    return response.json()


def test_health():
    """The simplest check that the server runs."""
    assert client.get("/health").json() == {"status": "ok"}


def test_schemes_lists_every_file():
    """All the scheme files, each with its official link."""
    schemes = client.get("/schemes").json()
    assert [scheme["id"] for scheme in schemes] == ["atal-pension-yojana", "pm-kisan", "pmuy"]
    assert all(scheme["official_link"].startswith("https://") for scheme in schemes)


def test_knowledge_answer_has_the_official_link(monkeypatch):
    """The link and the tool come with the answer."""
    fake_llms(monkeypatch, "knowledge")
    result = chat("What is PM-Kisan?", "api-knowledge-0001")
    assert result == {
        "transcript": "What is PM-Kisan?",
        "reply_text": "It helps farmers.",
        "tools_used": ["read_concept"],
        "language": "en-IN",
        "route": "knowledge",
        "source_url": "https://pmkisan.gov.in",
        "source_note": None,
        "answer_type": None,
    }


def test_eligibility_in_marathi_through_the_api(monkeypatch):
    """The Phase 2 goal: questions in Marathi, one by one, and then the right answer."""
    fake_llms(monkeypatch, "eligibility", "mr-IN")
    first = chat("मला अटल पेन्शन मिळेल का?", "api-marathi-00001")
    assert first["reply_text"] == QUESTIONS["age"]["mr-IN"]
    assert first["answer_type"] == "number"

    fake_llms(monkeypatch, "eligibility", "mr-IN", {"age": 28})
    second = chat("28", "api-marathi-00001")
    assert second["reply_text"] == QUESTIONS["has_bank_account"]["mr-IN"]
    assert second["answer_type"] == "yes_no"
    assert second["tools_used"] == ["check_eligibility"]


def test_two_chats_do_not_mix(monkeypatch):
    """Another session id must not see the facts of the first one."""
    fake_llms(monkeypatch, "eligibility", facts={"age": 28})
    chat("Can I get Atal Pension? I am 28", "api-first-person-1")
    fake_llms(monkeypatch, "eligibility")
    other = chat("Can I get Atal Pension?", "api-second-person-2")
    assert other["reply_text"] == QUESTIONS["age"]["en-IN"]


def test_aadhaar_does_not_come_back(monkeypatch):
    """The page shows the transcript, so the number must already be hidden."""
    fake_llms(monkeypatch, "knowledge")
    result = chat("My Aadhaar is 1234 5678 9012. What is PM-Kisan?", "api-aadhaar-00001")
    assert "5678" not in str(result)


def test_scam_uses_no_tools_from_the_last_answer(monkeypatch):
    """After a normal answer, the warning must not show its link or its tools."""
    fake_llms(monkeypatch, "knowledge")
    chat("What is PM-Kisan?", "api-scam-000000001")
    result = chat("Someone is asking for my OTP", "api-scam-000000001")
    assert result["route"] == "scam"
    assert result["source_url"] is None
    assert result["tools_used"] == []


def test_pdf_source_is_split():
    """The link must be clickable, so the page number goes into its own field."""
    source = "https://pmkisan.gov.in (Operational Guidelines, page 4)"
    assert main.split_source(source) == ("https://pmkisan.gov.in", "Operational Guidelines, page 4")


@pytest.mark.parametrize(
    "body",
    [
        {"text": "", "session_id": "api-valid-session-1"},
        {"text": "x" * 1001, "session_id": "api-valid-session-1"},
        {"text": "Hello", "session_id": "short"},
        {"text": "Hello"},
    ],
)
def test_bad_requests_are_refused(body):
    """Empty or very long text, and a weak or missing session id."""
    assert client.post("/chat", json=body).status_code == 422


def test_crash_gives_a_clean_error(monkeypatch):
    """The citizen must not see the text of an internal error."""

    def broken(text, thread_id):
        raise RuntimeError("secret detail")

    monkeypatch.setattr(main, "send_message", broken)
    response = client.post("/chat", json={"text": "Hi", "session_id": "api-crash-00000001"})
    assert response.status_code == 503
    assert "secret detail" not in response.text
