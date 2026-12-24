"""Checks that the logs are useful, and never contain personal data."""
import logging

import pytest

import app.graph as harness
from app.logging_setup import ChatIdFilter, log_node

CONFIG = {"configurable": {"thread_id": "test-log"}}


def test_every_node_logs_its_time_and_chat(caplog, monkeypatch):
    """One message must log all three nodes, each with the chat id."""
    caplog.set_level(logging.INFO, logger="app")
    caplog.handler.addFilter(ChatIdFilter())
    decision = harness.RouteDecision(route="knowledge", language="en-IN")
    monkeypatch.setattr(harness, "ask_llm_for_route", lambda messages: decision)

    harness.graph.invoke({"messages": [("user", "What is PM-Kisan?")]}, CONFIG)

    for name in ["supervisor", "knowledge_agent", "compose_reply"]:
        assert f"{name} finished in" in caplog.text
    assert all(record.chat == "test-log" for record in caplog.records)


def test_failure_log_hides_personal_data(caplog, monkeypatch):
    """The error text can contain the citizen's words, so it must not be logged."""
    caplog.set_level(logging.INFO, logger="app")

    def broken_llm(messages):
        raise ValueError("bad output: my Aadhaar is 1234 5678 9012")

    monkeypatch.setattr(harness, "ask_llm_for_route", broken_llm)
    harness.graph.invoke({"messages": [("user", "What is PM-Kisan?")]}, CONFIG)

    assert "LLM router failed, using keywords: ValueError" in caplog.text
    assert "1234" not in caplog.text


def test_crash_is_logged_and_not_hidden(caplog):
    """A crash inside a node must be logged, and must still be raised."""

    def broken_node(state):
        raise KeyError("draft")

    with pytest.raises(KeyError):
        log_node("broken_node", broken_node)({}, CONFIG)
    assert "broken_node crashed: KeyError" in caplog.text