"""The backend: lets the web page talk to the graph over HTTP.

Start it from the main project folder:  uvicorn app.main:app --reload
Then open http://localhost:8000/docs to try every endpoint in the browser.
"""
import logging
from contextlib import asynccontextmanager
from threading import Thread

from fastapi import FastAPI, HTTPException

from app.conversation import send_message
from app.logging_setup import log_failure, setup_logging
from app.questions import FIELD_OF_QUESTION
from app.schemas import ChatRequest, ChatResponse, Health, Scheme
from app.tools.knowledge import list_concepts, load_scheme
from app.warmup import warm_up

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Run once when the server starts: turn on the logs and wake up the LLMs."""
    setup_logging()
    # In the background, so the server can answer /health at once
    Thread(target=warm_up, daemon=True).start()
    yield


app = FastAPI(title="JanSahayak AI", lifespan=lifespan)


def split_source(source: str | None) -> tuple[str | None, str | None]:
    """Split "https://site (Guidelines, page 4)" into the link and the note."""
    if not source:
        return None, None
    url, _, note = source.partition(" ")
    return url, note.strip("()") or None


def find_answer_type(reply: str) -> str | None:
    """Tell the web page which buttons to show under this reply."""
    field = FIELD_OF_QUESTION.get(reply)
    if field is None:
        return None  # not one of our eligibility questions
    return "number" if field == "age" else "yes_no"


# These are "def" and not "async def", because the graph waits for the LLM.
# FastAPI then runs each request in its own thread, so citizens don't block each other.
@app.post("/chat")
def chat(request: ChatRequest) -> ChatResponse:
    """Send one message to the graph and return the answer."""
    try:
        state = send_message(request.text, request.session_id)
    except Exception as error:
        # The details go to our log. The citizen never sees an internal error text.
        log_failure(logger, "Chat failed", error)
        raise HTTPException(status_code=503, detail="The assistant is not available right now.")

    question, reply = state["messages"][-2].content, state["messages"][-1].content
    source_url, source_note = split_source(state.get("source"))
    return ChatResponse(
        transcript=question,
        reply_text=reply,
        tools_used=state.get("tools_used", []),
        language=state["language"],
        route=state["route"],
        source_url=source_url,
        source_note=source_note,
        answer_type=find_answer_type(reply),
    )


@app.get("/schemes")
def schemes() -> list[Scheme]:
    """Return every scheme we have a checked file for."""
    return [Scheme(id=scheme_id, **pick_fields(scheme_id)) for scheme_id in list_concepts()]


def pick_fields(scheme_id: str) -> dict:
    """Take only the public fields from a scheme file."""
    scheme = load_scheme(scheme_id)
    return {"title": scheme["title"], "official_link": scheme["official_link"]}


@app.get("/health")
def health() -> Health:
    """Say that the server is running."""
    return Health()
