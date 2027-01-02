"""Checks the choice between Groq and Sarvam, and the backup model when a limit is reached."""
import logging

import httpx
import pytest
from groq import RateLimitError
from langchain_sarvam.chat_models import ChatSarvamError
from sarvamai.core.api_error import ApiError

import app.compose as compose
import app.llm as llm
from app.logging_setup import log_failure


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


@pytest.fixture
def sarvam(monkeypatch):
    """Choose Sarvam, with a key that is not real."""
    monkeypatch.setenv("SARVAM_API_KEY", "not-a-real-key")
    monkeypatch.setattr(llm, "provider", "sarvam")
    llm.make_llm.cache_clear()
    yield
    llm.make_llm.cache_clear()


def sarvam_error(status_code: int) -> Exception:
    """Sarvam's package hides the real error inside its own error."""
    error = ChatSarvamError("Sarvam said no")
    error.__cause__ = ApiError(status_code=status_code, body=None)
    return error


def test_one_line_in_env_changes_the_llm(sarvam):
    """All three jobs must use Sarvam, without thinking and with a time limit."""
    for get_llm in (llm.get_router_llm, llm.get_extractor_llm, llm.get_writer_llm):
        model = get_llm()
        assert model.model_name == "sarvam-105b"
        assert model.reasoning_effort == "none"
        assert model.model_kwargs["request_options"]["timeout_in_seconds"] <= 8


def test_wrong_provider_name_gives_a_clear_error(monkeypatch):
    """A typing mistake in .env must be easy to find."""
    monkeypatch.setattr(llm, "provider", "sarvan")
    with pytest.raises(ValueError, match="groq, sarvam"):
        llm.get_router_llm()


@pytest.mark.parametrize("status_code", [429, 503])
def test_groq_helps_when_sarvam_has_a_limit(sarvam, status_code):
    """The citizen still gets an answer when Sarvam is busy or the credits are used up."""
    used = []

    def call(model):
        used.append(model.model_name)
        if model.model_name == "sarvam-105b":
            raise sarvam_error(status_code)
        return "answer"

    assert llm.call_with_backup(llm.get_writer_llm(), call) == "answer"
    assert used == ["sarvam-105b", "openai/gpt-oss-120b"]


def test_a_wrong_key_is_not_hidden_by_the_backup(sarvam):
    """403 means a wrong key. We want to see that, and not use Groq silently."""

    def call(model):
        raise sarvam_error(403)

    with pytest.raises(ChatSarvamError):
        llm.call_with_backup(llm.get_writer_llm(), call)


def test_log_shows_the_status_code(caplog):
    """"ChatSarvamError" alone does not tell you that the key is wrong."""
    log_failure(logging.getLogger("app"), "LLM failed", sarvam_error(403))
    assert "LLM failed: ChatSarvamError (status 403)" in caplog.text
