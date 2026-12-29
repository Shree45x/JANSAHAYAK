"""Shared test setup. pytest loads this file by itself."""
import pytest
from langchain_groq import ChatGroq
import app.tools.guidelines as guidelines

@pytest.fixture(autouse=True)
def no_real_llm(monkeypatch):
    """Block every real LLM call, so a test can never use internet or your key."""

    def blocked(*args, **kwargs):
        raise RuntimeError("A test tried to call the real LLM")

    monkeypatch.setattr(ChatGroq, "_generate", blocked)
    


@pytest.fixture(autouse=True)
def no_real_pinecone(monkeypatch):
    """Block every real Pinecone search too."""

    def blocked():
        raise RuntimeError("A test tried to call the real Pinecone")

    monkeypatch.setattr(guidelines, "get_index", blocked)    