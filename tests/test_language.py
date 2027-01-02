"""Checks Marathi against Hindi. The first eval run (2 Jan 2027) showed that the LLM mixes them up."""
import pytest

import app.graph as harness
from app.conversation import send_message
from app.language import guess_language, guess_local_language
from evals.run_evals import read_golden_set


@pytest.mark.parametrize(
    "text, language",
    [
        # Wrong in the first eval run
        ("पीएम किसानचे किती पैसे मिळतात?", "mr-IN"),
        ("पीएम किसानचा अर्ज कुठे करायचा?", "mr-IN"),
        ("अटल पेन्शन योजनेत किती पेन्शन मिळते?", "mr-IN"),
        # New sentences that are not in the golden set
        ("गॅस कनेक्शनसाठी काय करावे लागेल?", "mr-IN"),
        ("पैसे कधी येणार?", "mr-IN"),
        ("आमच्या गावात कोणाला विचारायचं?", "mr-IN"),
        ("पैसे कब आएंगे?", "hi-IN"),
        ("मेरे चाचा को पैसा नहीं मिला", "hi-IN"),
        ("आवेदन कैसे करें?", "hi-IN"),
        ("गैस कनेक्शन के लिए कहाँ जाना होगा?", "hi-IN"),
    ],
)
def test_python_corrects_the_llm(monkeypatch, text, language):
    """The LLM says the wrong language here, and our word lists must win."""
    wrong = "hi-IN" if language == "mr-IN" else "mr-IN"
    decision = harness.RouteDecision(route="knowledge", language=wrong)
    monkeypatch.setattr(harness, "ask_llm_for_route", lambda messages: decision)
    assert send_message(text, f"l-{text}")["language"] == language
    assert guess_language(text) == language


@pytest.mark.parametrize("text", ["पीएम किसान", "What is PM-KISAN?", "उज्ज्वला योजना"])
def test_unclear_text_is_left_to_the_llm(text):
    """Only scheme names, or English: we must not guess."""
    assert guess_local_language(text) is None


def test_word_lists_never_disagree_with_the_golden_set():
    """For every question: the right language, or no guess at all."""
    for row in read_golden_set():
        first_message = row["question"].split(">>")[0]
        assert guess_local_language(first_message) in {row["language"], None}, row["question"]
