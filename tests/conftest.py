"""Shared test setup. pytest loads this file by itself."""
import pytest
from langchain_groq import ChatGroq


@pytest.fixture(autouse=True)
def no_real_llm(monkeypatch):
    """Block every real LLM call, so a test can never use internet or your key."""

    def blocked(*args, **kwargs):
        raise RuntimeError("A test tried to call the real LLM")

    monkeypatch.setattr(ChatGroq, "_generate", blocked)