"""The knowledge agent: answers from the scheme file first, then from the official PDF."""
import logging
import re
import time
from datetime import date

from pydantic import BaseModel, Field

from app.llm import ask_for_json, get_writer_llm
from app.logging_setup import log_failure
from app.prompts import ANSWER_PROMPT, GUIDELINE_PROMPT
from app.state import AgentState
from app.tools.guidelines import search_guidelines
from app.tools.knowledge import list_concepts, load_scheme, search_okf

logger = logging.getLogger(__name__)


class KnowledgeAnswer(BaseModel):
    """The answer from the scheme file. The LLM must first say if the facts hold it."""

    found: bool = Field(description="true only if the facts answer the question")
    answer: str = Field(description="1 to 3 short English sentences, or empty")
    search_query: str = Field(
        description="if found is false: the user's full question in English. Otherwise empty"
    )


class GuidelineAnswer(BaseModel):
    """The answer from the PDF, with the page it came from."""

    found: bool = Field(description="true only if a passage answers the question")
    answer: str = Field(description="1 to 3 short English sentences, or empty")
    page: int = Field(description="page of the passage you used, or 0")


def ask_llm_for_answer(messages: list, scheme: dict) -> KnowledgeAnswer:
    """Ask the LLM to answer from this one scheme's text."""
    prompt = ANSWER_PROMPT.format(title=scheme["title"], text=scheme["text"])
    return ask_for_json(get_writer_llm(), KnowledgeAnswer, prompt, messages)


def ask_llm_about_guidelines(question: str, scheme: dict, chunks: list[dict]) -> GuidelineAnswer:
    """Ask the LLM to answer from the PDF chunks that the search found."""
    passages = "\n\n".join(f"[page {chunk['page']}]\n{chunk['text']}" for chunk in chunks)
    prompt = GUIDELINE_PROMPT.format(
        title=scheme["title"],
        date=scheme["guidelines_date"],
        today=date.today(),  # so the LLM can see which time limits are over
        passages=passages,
    )
    return ask_for_json(get_writer_llm(), GuidelineAnswer, prompt, [("user", question)])


def numbers_in(text: str) -> set[str]:
    """Return every number in the text. 6,000 and 6000 count as the same."""
    return {number.replace(",", "") for number in re.findall(r"\d[\d,]*", text)}


def is_usable(result: KnowledgeAnswer | GuidelineAnswer, facts: str) -> bool:
    """Accept an answer only if it was found and has no made-up numbers."""
    if not result.found or not result.answer.strip():
        return False
    if not numbers_in(result.answer) <= numbers_in(facts):
        logger.warning("Answer had a number that is not in the facts")
        return False
    return True


def answer_from_guidelines(question: str, scheme_id: str, scheme: dict) -> dict | None:
    """RAG: search the PDF, answer from the best chunks. None if there is no answer."""
    start = time.perf_counter()
    chunks = search_guidelines(question, scheme_id)
    search_ms = (time.perf_counter() - start) * 1000
    pages = [chunk["page"] for chunk in chunks]
    # Only numbers in the log, never the citizen's question
    logger.info("PDF search took %.0f ms, pages %s", search_ms, pages)
    if not chunks:
        return None

    result = ask_llm_about_guidelines(question, scheme, chunks)
    logger.info("PDF answer found: %s", result.found)
    if not is_usable(result, " ".join(chunk["text"] for chunk in chunks)):
        return None

    # The LLM can name a wrong page, so accept only a page that we gave it
    page = result.page if result.page in pages else pages[0]
    return {
        "draft": f"{result.answer} This is from the official guidelines of "
        f"{scheme['guidelines_date']}.",
        "source": f"{scheme['official_link']} (Operational Guidelines, page {page})",
        "tools_used": ["read_concept", "search_guidelines"],
    }


def find_answer(messages: list, scheme_id: str, scheme: dict) -> dict:
    """Try the scheme file first, then the PDF, and say so when neither has the answer."""
    try:
        result = ask_llm_for_answer(messages, scheme)
    except Exception as error:
        log_failure(logger, "Answer LLM failed", error)
        return {"draft": "Sorry, I could not answer that right now. Please ask again."}
    if is_usable(result, scheme["text"]):
        return {"draft": result.answer}

    # Only schemes with a PDF in Pinecone have a guidelines_date
    if "guidelines_date" in scheme:
        logger.info("Not in the scheme file, searching the PDF")
        question = result.search_query.strip() or messages[-1].content
        try:
            answer = answer_from_guidelines(question, scheme_id, scheme)
        except Exception as error:
            log_failure(logger, "PDF search failed", error)
            answer = None
        if answer:
            return answer

    return {
        "draft": "I do not have verified information to answer this question about "
        f"{scheme['title']}. Please check the official website, "
        f"or call the helpline: {scheme['helpline']}."
    }


def knowledge_agent(state: AgentState) -> dict:
    """Find the scheme, answer the question, and give the official link."""
    matches = search_okf(state["messages"][-1].content)
    # No scheme name in this message? Then keep talking about the last one.
    scheme_id = (matches[0] if matches else state.get("scheme_id") or "").replace("_", "-")
    scheme = load_scheme(scheme_id)

    if scheme is None:
        titles = ", ".join(load_scheme(concept_id)["title"] for concept_id in list_concepts())
        return {"draft": f"Which scheme do you want to know about? I know these: {titles}."}
    # An answer from the PDF brings its own source and tools, which replace these
    return {
        "scheme_id": scheme_id,
        "source": scheme["official_link"],
        "tools_used": ["read_concept"],
        **find_answer(state["messages"], scheme_id, scheme),
    }