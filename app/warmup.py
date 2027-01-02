"""Opens every slow connection when the app starts, so the first citizen does not wait."""
import logging
import time

from app.conversation import send_message
from app.logging_setup import log_failure
from app.tools.guidelines import search_guidelines

logger = logging.getLogger(__name__)


def warm_up() -> None:
    """Ask one practice question. A failure here must never stop the app."""
    start = time.perf_counter()
    try:
        send_message("What is PM-Kisan?", "warm-up")   # wakes up the LLMs
        send_message("Am I eligible for PM-Kisan?", "warm-up")
        search_guidelines("instalment", "pm-kisan")    # wakes up Pinecone
    except Exception as error:
        log_failure(logger, "Warm-up failed", error)
    logger.info("Warm-up took %.0f ms", (time.perf_counter() - start) * 1000)