"""Checks that the bot still works when one Groq model has reached its limit."""
import httpx
import pytest
from groq import RateLimitError

import app.compose as compose
import app.llm as llm


def limit_error() -> RateLimitError:
    """Make the same error that Groq sends."""
    request = httpx.Request("POST", "https://api.groq.com")
    return RateLimitError("Too many requests", response=httpx.Response(429, request=request), body=None)


def fail_for(model_that_fails: str, used: list):
    """Return a call that fails for one model, and remembers every model that was asked."""

    def call(model):
        used.append(model.model_name)
        if model.model_name == model_that_fails:
            raise limit_error()
        return "answer"

    return call


@pytest.mark.parametrize("get_llm", [llm.get_router_llm, llm.get_extractor_llm, llm.get_writer_llm])
def test_the_other_model_helps(get_llm):
    """Every model in the app has a backup with its own limit."""
    used = []
    first = get_llm()
    assert llm.call_with_backup(first, fail_for(first.model_name, used)) == "answer"
    assert used == [first.model_name, llm.BACKUP_MODELS[first.model_name]]


def test_no_backup_when_everything_works():
    """The backup must not cost extra calls."""
    used = []
    llm.call_with_backup(llm.get_writer_llm(), fail_for("none", used))
    assert used == ["openai/gpt-oss-120b"]


def test_backup_can_be_turned_off(monkeypatch):
    """The eval script needs the real error."""
    monkeypatch.setattr(llm, "use_backup_model", False)
    with pytest.raises(RateLimitError):
        llm.call_with_backup(llm.get_writer_llm(), fail_for("openai/gpt-oss-120b", []))


def test_translation_uses_the_backup(monkeypatch):
    """A Marathi citizen must not get English only because of a limit."""
    calls = []

    def fake_call(model, call):
        calls.append(model.model_name)
        return "मराठी उत्तर"

    monkeypatch.setattr(compose, "call_with_backup", fake_call)
    assert compose.translate("It helps farmers.", "mr-IN") == "मराठी उत्तर"
    assert calls == ["openai/gpt-oss-120b"]
