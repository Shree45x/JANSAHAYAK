"""Checks the graph without calling the real LLM, so tests are free and fast."""
import app.graph as harness


def run(question: str, thread_id: str) -> dict:
    """Send one question through the graph and return the final state."""
    config = {"configurable": {"thread_id": thread_id}}
    return harness.graph.invoke({"messages": [("user", question)]}, config)


def test_llm_route_is_followed(monkeypatch):
    """When the LLM says eligibility, the eligibility agent must answer."""
    monkeypatch.setattr(harness, "ask_llm_for_route", lambda messages: "eligibility")
    result = run("क्या मुझे पीएम किसान मिल सकता है?", "test-llm")
    assert result["route"] == "eligibility"
    assert "eligibility result" in result["messages"][-1].content


def test_keywords_are_used_when_llm_fails(monkeypatch):
    """When the LLM is down, the citizen must still get a reply."""

    def broken_llm(messages):
        raise TimeoutError("LLM is down")

    monkeypatch.setattr(harness, "ask_llm_for_route", broken_llm)
    result = run("Am I eligible for PM-Kisan?", "test-fallback")
    assert result["route"] == "eligibility"