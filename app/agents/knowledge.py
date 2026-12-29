"""The knowledge agent: answers questions using only the text of the scheme file."""
import logging
import re

from pydantic import BaseModel, Field

from app.llm import ask_for_json, get_writer_llm
from app.logging_setup import log_failure
from app.prompts import ANSWER_PROMPT
from app.state import AgentState
from app.tools.knowledge import list_concepts, load_scheme, search_okf

logger = logging.getLogger(__name__)


class KnowledgeAnswer(BaseModel):
    """The LLM must first say if the facts hold the answer."""

    found: bool = Field(description="true only if the facts answer the question")
    answer: str = Field(description="1 to 3 short English sentences, or empty")


def ask_llm_for_answer(messages: list, scheme: dict) -> KnowledgeAnswer:
    """Ask the LLM to answer from this one scheme's text."""
    prompt = ANSWER_PROMPT.format(title=scheme["title"], text=scheme["text"])
    return ask_for_json(get_writer_llm(), KnowledgeAnswer, prompt, messages)


def numbers_in(text: str) -> set[str]:
    """Return every number in the text. 6,000 and 6000 count as the same."""
    return {number.replace(",", "") for number in re.findall(r"\d[\d,]*", text)}


def write_answer(messages: list, scheme: dict) -> str:
    """Return a safe English answer for this scheme."""
    no_answer = (
                f"I do not have verified information to answer this question about {scheme['title']}. "
        "Please check the official website."
    )
    try:
        result = ask_llm_for_answer(messages, scheme)
    except Exception as error:
        log_failure(logger, "Answer LLM failed", error)
        return "Sorry, I could not answer that right now. Please ask again."

    if not result.found or not result.answer.strip():
        return no_answer
    # A number that is not in our file was made up by the LLM
    if not numbers_in(result.answer) <= numbers_in(scheme["text"]):
        logger.warning("Answer had a number that is not in the scheme file")
        return no_answer
    return result.answer


def knowledge_agent(state: AgentState) -> dict:
    """Find the scheme, answer from its file, and give the official link."""
    matches = search_okf(state["messages"][-1].content)
    # No scheme name in this message? Then keep talking about the last one.
    scheme_id = matches[0] if matches else state.get("scheme_id")
    scheme = load_scheme(scheme_id)

    if scheme is None:
        titles = ", ".join(load_scheme(concept_id)["title"] for concept_id in list_concepts())
        return {"draft": f"Which scheme do you want to know about? I know these: {titles}."}
    return {
        "draft": write_answer(state["messages"], scheme),
        "scheme_id": scheme_id,
        "source": scheme["official_link"],
    }