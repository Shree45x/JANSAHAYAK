"""Checks the golden set and the eval script, without calling the real LLM."""
import pytest
from langchain_core.exceptions import OutputParserException

import app.agents.knowledge as knowledge
import app.graph as harness
import evals.run_evals as evals
from app.tools.knowledge import list_concepts

ROWS = evals.read_golden_set()


def test_golden_set_has_no_typing_mistakes():
    """A wrong route or scheme name would make a good answer look wrong."""
    assert len(ROWS) >= 50
    assert len({row["id"] for row in ROWS}) == len(ROWS)
    assert len({row["question"] for row in ROWS}) == len(ROWS)
    for row in ROWS:
        assert row["language"] in {"hi-IN", "mr-IN", "en-IN"}, row
        assert row["expected_scheme"] in {"", *list_concepts()}, row
        for route in row["expected_route"].split("|"):
            assert route.strip() in {"", "knowledge", "eligibility", "scam", "help"}, row


@pytest.mark.parametrize("language", ["hi-IN", "mr-IN", "en-IN"])
def test_every_language_has_enough_questions(language):
    """Otherwise the score for that language says nothing."""
    assert sum(row["language"] == language for row in ROWS) >= 15


def make_row(**changes) -> dict:
    """A simple golden set row for the tests below."""
    row = {"id": "1", "question": "Someone is asking for my OTP", "language": "en-IN",
           "expected_route": "scam", "expected_scheme": "", "expected_facts": "", "forbidden": ""}
    return {**row, **changes}


@pytest.mark.parametrize(
    "changes, status, problems",
    [
        ({"expected_facts": "1930; otp | password"}, "OK", ""),
        ({"expected_facts": "1930; 155261"}, "WRONG", "facts"),
        ({"forbidden": "1930"}, "WRONG", "forbidden"),
        ({"expected_route": "knowledge"}, "WRONG", "route"),
        ({"language": "mr-IN"}, "WRONG", "language"),
    ],
)
def test_answers_are_checked(changes, status, problems):
    """A scam needs no LLM, so we can use the real bot here."""
    result = evals.run_row(make_row(**changes), evals.FailureCollector())
    assert (result["status"], result["problems"]) == (status, problems)


def test_commas_in_numbers_do_not_matter():
    """6,000 and 6000 are the same fact."""
    assert evals.has_any("You get Rs 6,000 a year.", "5000 | 6000")


@pytest.fixture
def eval_files(monkeypatch, tmp_path):
    """Use a small golden set and a temporary folder. Return the list of waiting times."""
    monkeypatch.setattr(evals, "HISTORY", tmp_path / "history.csv")
    monkeypatch.setattr(evals, "results_file", lambda: tmp_path / f"{evals.llm.provider}.csv")
    monkeypatch.setattr(evals.llm, "provider", "groq")
    monkeypatch.setattr(evals.sys, "argv", ["run_evals"])
    rows = [make_row(id="1"), make_row(id="2", question="They are demanding money"),
            make_row(id="3", question="What is PM-KISAN?", expected_route="knowledge")]
    monkeypatch.setattr(evals, "read_golden_set", lambda: rows)
    monkeypatch.setattr(evals.llm, "use_backup_model", True)  # main() changes it
    waits = []
    monkeypatch.setattr(evals.time, "sleep", waits.append)
    logger = evals.logging.getLogger("app")
    before = logger.handlers[:], logger.propagate
    yield waits
    logger.handlers, logger.propagate = before


def set_router(monkeypatch, error: Exception | None) -> None:
    """Make the router LLM fail with this error, or work when error is None."""

    def router(messages):
        if error:
            raise error
        return harness.RouteDecision(route="knowledge", language="en-IN")

    monkeypatch.setattr(harness, "ask_llm_for_route", router)
    answer = knowledge.KnowledgeAnswer(found=True, answer="It helps farmers.", search_query="")
    monkeypatch.setattr(knowledge, "ask_llm_for_answer", lambda messages, scheme: answer)


def test_daily_limit_stops_the_run_and_we_can_continue(monkeypatch, eval_files, capsys):
    """This happened on 2 Jan 2027. No result may be lost, and nothing is asked twice."""
    set_router(monkeypatch, RuntimeError("Limit on tokens per day (TPD). Please try again in 7m12.5s."))
    evals.main()
    output = capsys.readouterr().out
    assert "Stopped at question 3" in output
    assert "try again in 7m12.5s" in output
    assert "1 questions are missing" in output
    assert not evals.HISTORY.exists()  # a part of the questions is not a fair score

    set_router(monkeypatch, None)
    evals.main()
    output = capsys.readouterr().out
    assert "2 questions are already done" in output
    assert "100% (3 of 3)" in output
    assert len(evals.HISTORY.read_text().splitlines()) == 2

    # The run is finished, so the next one starts from the beginning
    evals.main()
    assert "already done" not in capsys.readouterr().out


def test_minute_limit_waits_as_long_as_groq_says(monkeypatch, eval_files):
    """A limit per minute is over soon. Wait, try again, and then give up."""
    error = RuntimeError("Limit on tokens per minute (TPM). Please try again in 7.5s.")
    set_router(monkeypatch, error)
    row = evals.read_golden_set()[2]
    failures = evals.FailureCollector()
    evals.logging.getLogger("app").addHandler(failures)
    assert evals.run_row(row, failures) is None
    assert eval_files == [8.5, 8.5]


def test_scores_never_use_the_backup_model(monkeypatch, eval_files):
    """Otherwise one score would come from two different models."""
    set_router(monkeypatch, None)
    evals.main()
    assert evals.llm.use_backup_model is False


def test_two_llms_can_be_compared(monkeypatch, eval_files):
    """Each LLM has its own results, and the history says which one it was."""
    set_router(monkeypatch, None)
    evals.main()
    monkeypatch.setattr(evals.sys, "argv", ["run_evals", "--sarvam"])
    evals.main()
    lines = evals.HISTORY.read_text().splitlines()
    assert [line.split(",")[1] for line in lines] == ["provider", "groq", "sarvam"]


def test_wrong_format_gives_a_short_message():
    """The error text of LangChain is a full screen long, and waiting 30 seconds is useless."""
    error = OutputParserException("Failed to parse " + "x" * 5000)
    assert len(evals.explain(error)) < 100
    assert evals.seconds_to_wait(error) == 1
