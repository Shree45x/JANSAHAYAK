"""Shared test setup. pytest loads this file by itself."""
import pytest
from langchain_groq import ChatGroq
from langchain_sarvam import ChatSarvam
import app.llm as llm
import app.tools.guidelines as guidelines

@pytest.fixture(autouse=True)
def no_real_llm(monkeypatch):
    """Block every real LLM call, so a test can never use internet or your key."""

    def blocked(*args, **kwargs):
        raise RuntimeError("A test tried to call the real LLM")

    monkeypatch.setattr(ChatGroq, "_generate", blocked)
    monkeypatch.setattr(ChatSarvam, "_generate", blocked)
    # The tests must not depend on the provider in your .env
    monkeypatch.setattr(llm, "provider", "groq")
    


@pytest.fixture(autouse=True)
def no_real_pinecone(monkeypatch):
    """Block every real Pinecone search too."""

    def blocked():
        raise RuntimeError("A test tried to call the real Pinecone")

    monkeypatch.setattr(guidelines, "get_index", blocked)    