"""The last node: gives the citizen the answer in their own language."""
import logging

from app.llm import get_writer_llm
from app.prompts import REPLY_PROMPT
from app.state import AgentState, Language
from app.logging_setup import log_failure
from app.questions import FIXED_REPLIES

logger = logging.getLogger(__name__)

LANGUAGE_NAMES = {"hi-IN": "Hindi", "mr-IN": "Marathi"}


def translate(text: str, language: Language) -> str:
    """Ask the LLM to translate the English draft."""
    prompt = REPLY_PROMPT.format(language=LANGUAGE_NAMES[language])
    return get_writer_llm().invoke([("system", prompt), ("user", text)]).content.strip()


def compose_reply(state: AgentState) -> dict:
    """Translate the draft if needed, and add it to the conversation."""
    draft = state["draft"]
    # English needs no translation, so we skip the LLM and answer faster
    if state["language"] == "en-IN":
        return {"messages": [("ai", draft)]}
    # Our own questions are already written in every language, so no LLM is needed
    if draft in FIXED_REPLIES:
        return {"messages": [("ai", FIXED_REPLIES[draft][state["language"]])]}
    try:
        reply = translate(draft, state["language"])
    except Exception as error:
        log_failure(logger, "Translation failed, replying in English", error)
        reply = ""
    # If the translation failed or came back empty, use the English draft
    return {"messages": [("ai", reply or draft)]}