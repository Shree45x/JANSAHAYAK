"""Checks that a failed warm-up never stops the app."""
from app.warmup import warm_up


def test_warm_up_survives_when_everything_is_down():
    """conftest.py blocks the LLM and Pinecone, so both parts fail here."""
    warm_up()