"""Creates the LLM. Every agent gets its model from this one file.

LLM_PROVIDER in .env chooses who answers: "groq" or "sarvam". No other file needs to know.
"""
import logging
import os
from functools import lru_cache

from dotenv import load_dotenv
from groq import BadRequestError, RateLimitError
from langchain_core.exceptions import OutputParserException
from langchain_core.language_models import BaseChatModel
from langchain_groq import ChatGroq
from langchain_sarvam import ChatSarvam

from app.logging_setup import get_status_code

# override=True: the project .env wins over an old GROQ_API_KEY set in Windows
load_dotenv(override=True)

logger = logging.getLogger(__name__)

# The eval script can change this, to compare the two on the same questions
provider = os.getenv("LLM_PROVIDER", "groq").strip().lower() or "groq"

# "small" only decides the route. "big" reads facts and writes answers.
MODELS = {
    "groq": {"small": "openai/gpt-oss-20b", "big": "openai/gpt-oss-120b"},
    "sarvam": {"small": "sarvam-105b", "big": "sarvam-105b"},
}

# Who helps when a model has reached its limit. Groq counts the free limit for each model
# alone, so its other model still works.
BACKUP_MODELS = {
    "openai/gpt-oss-120b": "openai/gpt-oss-20b",
    "openai/gpt-oss-20b": "openai/gpt-oss-120b",
    "sarvam-105b": "openai/gpt-oss-120b",
}
# The eval script turns this off, because a score must come from one fixed set of models
use_backup_model = True


@lru_cache
def make_llm(model: str, timeout: int, max_retries: int = 1) -> BaseChatModel:
    """Create one model, with the same settings for both providers."""
    if model.startswith("sarvam"):
        return ChatSarvam(
            model=model,
            temperature=0,
            reasoning_effort="none",  # no long thinking, because a caller is waiting
            max_tokens=1024,          # Sarvam has no limit of its own, and we pay for every token
            model_kwargs={
                "request_options": {"timeout_in_seconds": timeout, "max_retries": max_retries}
            },
        )
    return ChatGroq(
        model=model,
        temperature=0,           # same question should give the same answer
        reasoning_effort="low",  # think less, answer faster
        timeout=timeout,
        max_retries=max_retries,
    )


def get_model(size: str) -> str:
    """Return the name of the small or the big model of our provider."""
    if provider not in MODELS:
        raise ValueError(f"LLM_PROVIDER in .env must be one of: {', '.join(MODELS)}")
    return MODELS[provider][size]


def get_router_llm() -> BaseChatModel:
    """Return the small, fast model that only decides the route."""
    return make_llm(get_model("small"), timeout=5)  # a caller can't wait longer than this


def get_extractor_llm() -> BaseChatModel:
    """Return the bigger model that reads facts. A wrong fact gives a wrong decision."""
    return make_llm(get_model("big"), timeout=8)


def get_writer_llm() -> BaseChatModel:
    """Return the model that writes the answer and translates it."""
    return make_llm(get_model("big"), timeout=8)


def has_reached_limit(error: Exception) -> bool:
    """Return True for "too many requests" (429) and "too busy" (503)."""
    return isinstance(error, RateLimitError) or get_status_code(error) in (429, 503)


def call_with_backup(llm: BaseChatModel, call):
    """Run call(llm). If this model has reached its limit, run it with the backup model."""
    try:
        return call(llm)
    except Exception as error:
        if not use_backup_model or not has_reached_limit(error):
            raise
        logger.warning("%s has reached its limit, using the backup model", llm.model_name)
        # No more retries, because we already lost time with the first model
        return call(make_llm(BACKUP_MODELS[llm.model_name], timeout=8, max_retries=0))


def ask_for_json(llm: BaseChatModel, schema: type, prompt: str, messages: list):
    """Ask the LLM to fill in a schema. If it answers in plain text, try once more."""
    system = prompt + "\n\nReply only with JSON that matches the schema."
    # Only the last 6 messages: enough context, but still fast and cheap
    conversation = [("system", system), *messages[-6:]]

    def call(model: BaseChatModel):
        """Ask one model."""
        structured_llm = model.with_structured_output(
            schema, method="json_schema", strict=True
        ).with_retry(
            # The answer was not correct JSON: the first is Groq's error, the second Sarvam's
            retry_if_exception_type=(BadRequestError, OutputParserException),
            stop_after_attempt=2,
            wait_exponential_jitter=False,
        )
        return structured_llm.invoke(conversation)

    return call_with_backup(llm, call)
