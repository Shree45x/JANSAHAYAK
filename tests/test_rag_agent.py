"""Checks when the knowledge agent uses the PDF, and what it does with the result."""
import app.agents.knowledge as knowledge
import app.graph as harness
from app.agents.knowledge import GuidelineAnswer, KnowledgeAnswer
from app.conversation import send_message

CHUNKS = [
    {"text": "Rs.2000/- every 4-month, i.e. April-July", "page": 10, "score": 0.8},
    {"text": "liable for recovery", "page": 3, "score": 0.7},
]


def fake_everything(monkeypatch, okf_found: bool, pdf_answer: GuidelineAnswer) -> list:
    """Fake the router, both LLM answers and the search. Return the list of searches."""
    decision = harness.RouteDecision(route="knowledge", language="en-IN")
    monkeypatch.setattr(harness, "ask_llm_for_route", lambda messages: decision)
    okf_answer = KnowledgeAnswer(
        found=okf_found,
        answer="It helps farmers." if okf_found else "",
        search_query="" if okf_found else "When is the next PM-KISAN instalment?",
    )
    monkeypatch.setattr(knowledge, "ask_llm_for_answer", lambda messages, scheme: okf_answer)
    monkeypatch.setattr(
        knowledge, "ask_llm_about_guidelines", lambda question, scheme, chunks: pdf_answer
    )
    searches = []

    def fake_search(question, scheme_id):
        searches.append((question, scheme_id))
        return CHUNKS

    monkeypatch.setattr(knowledge, "search_guidelines", fake_search)
    return searches


def test_pdf_is_not_used_when_okf_has_the_answer(monkeypatch):
    """The scheme file comes first, and it is faster."""
    not_needed = GuidelineAnswer(found=False, answer="", page=0)
    searches = fake_everything(monkeypatch, okf_found=True, pdf_answer=not_needed)
    result = send_message("What is PM-Kisan?", "r-okf")
    assert result["draft"] == "It helps farmers."
    assert searches == []


def test_pdf_answer_has_its_date_and_page(monkeypatch):
    """The English question is searched, and the citizen hears how old the rule is."""
    answer = GuidelineAnswer(found=True, answer="Rs 2000 comes every 4 months.", page=10)
    searches = fake_everything(monkeypatch, okf_found=False, pdf_answer=answer)
    result = send_message("पीएम किसान की अगली किस्त कब आएगी?", "r-pdf")
    assert searches == [("When is the next PM-KISAN instalment?", "pm-kisan")]
    assert "Rs 2000 comes every 4 months." in result["draft"]
    assert "March 2020" in result["draft"]
    assert "page 10" in result["source"]


def test_wrong_page_is_replaced(monkeypatch):
    """Page 99 was never given to the LLM, so use the page of the best chunk."""
    answer = GuidelineAnswer(found=True, answer="It comes every 4 months.", page=99)
    fake_everything(monkeypatch, okf_found=False, pdf_answer=answer)
    assert "page 10" in send_message("PM-Kisan instalment?", "r-page")["source"]


def test_made_up_number_from_the_pdf_is_blocked(monkeypatch):
    """7,777 is not in the chunks."""
    answer = GuidelineAnswer(found=True, answer="You get Rs 7,777.", page=10)
    fake_everything(monkeypatch, okf_found=False, pdf_answer=answer)
    result = send_message("PM-Kisan instalment?", "r-number")
    assert "do not have verified information" in result["draft"]
    assert result["source"] == "https://pmkisan.gov.in"


def test_scheme_without_a_pdf_skips_the_search(monkeypatch):
    """PMUY has no PDF in Pinecone yet."""
    answer = GuidelineAnswer(found=True, answer="Something.", page=10)
    searches = fake_everything(monkeypatch, okf_found=False, pdf_answer=answer)
    result = send_message("What about PMUY refills in 2030?", "r-nopdf")
    assert searches == []
    assert "do not have verified information" in result["draft"]


def test_polite_reply_when_pinecone_is_down(monkeypatch):
    """A broken search must give an honest reply, not a crash."""
    answer = GuidelineAnswer(found=True, answer="Something.", page=10)
    fake_everything(monkeypatch, okf_found=False, pdf_answer=answer)

    def broken_search(question, scheme_id):
        raise TimeoutError("Pinecone is down")

    monkeypatch.setattr(knowledge, "search_guidelines", broken_search)
    result = send_message("PM-Kisan instalment?", "r-down")
    assert "do not have verified information" in result["draft"]