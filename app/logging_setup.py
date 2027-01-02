"""Logging for the whole app: what ran, how long it took, and what failed."""
import logging
import os
import time
from contextvars import ContextVar

from langchain_core.runnables import RunnableConfig

LOG_FORMAT = "%(asctime)s %(levelname)s %(name)s chat=%(chat)s %(message)s"

# Remembers which chat is running now, so every log line can show it
current_chat: ContextVar[str] = ContextVar("current_chat", default="-")

logger = logging.getLogger(__name__)


class ChatIdFilter(logging.Filter):
    """Adds the chat id to every log line."""

    def filter(self, record: logging.LogRecord) -> bool:
        """Put the chat id on the line. True means: keep this line."""
        record.chat = current_chat.get()
        return True


def setup_logging() -> None:
    """Turn logging on. Call this once, when the program starts."""
    handler = logging.StreamHandler()
    handler.addFilter(ChatIdFilter())
    # Other libraries: only warnings. Their detailed logs can contain user messages.
    logging.basicConfig(level=logging.WARNING, format=LOG_FORMAT, handlers=[handler])
    # Our own code: INFO, or the level written in .env
    logging.getLogger("app").setLevel(os.getenv("LOG_LEVEL", "INFO"))


def get_status_code(error: Exception) -> int | None:
    """Return the HTTP status, such as 429. Sarvam hides the real error inside its own one."""
    for candidate in (error, error.__cause__):
        code = getattr(candidate, "status_code", None)
        if code:
            return code
    return None


def log_failure(log: logging.Logger, message: str, error: Exception) -> None:
    """Log a problem that we recovered from, without any personal data."""
    # Only the error's type and status. Its text can repeat what the citizen said.
    # 403 = wrong key, 429 = limit reached or no credits left
    code = get_status_code(error)
    reason = f"{type(error).__name__} (status {code})" if code else type(error).__name__
    # "extra" is not printed. The eval script uses it to see why an LLM call failed.
    log.warning("%s: %s", message, reason, extra={"error": error})
    # The full error is shown only with LOG_LEVEL=DEBUG, on your own computer
    log.debug("Full error", exc_info=error)


def log_node(name: str, node):
    """Wrap a graph node, so its time and its crashes are always logged."""

    def run_node(state: dict, config: RunnableConfig) -> dict:
        """Run the node and measure it."""
        current_chat.set(config["configurable"].get("thread_id", "-"))
        start = time.perf_counter()
        try:
            result = node(state)
        except Exception as error:
            logger.error("%s crashed: %s", name, type(error).__name__)
            raise  # we only log it here, we do not hide it
        milliseconds = (time.perf_counter() - start) * 1000
        logger.info("%s finished in %.0f ms", name, milliseconds)
        return result

    return run_node