"""The shapes of the data that goes in and out of the API.

FastAPI checks every request against these classes, so main.py never sees bad data.
The React app depends on these names. Tell the team before you change one.
"""
from typing import Literal

from pydantic import BaseModel, Field

from app.state import Language, Route


class ChatRequest(BaseModel):
    """What the web page sends for one message."""

    text: str = Field(min_length=1, max_length=1000)
    # The web page makes one random id per chat. The bot uses it to remember that chat.
    # It must be long, because anyone who guesses the id could continue the chat.
    session_id: str = Field(min_length=16, max_length=64, pattern=r"^[A-Za-z0-9-]+$")


class ChatResponse(BaseModel):
    """What the web page gets back."""

    transcript: str            # the citizen's message, with personal numbers hidden
    reply_text: str            # the answer, in the citizen's language
    tools_used: list[str]      # for example ["check_eligibility"]
    language: Language         # the language of reply_text
    route: Route               # which agent answered
    source_url: str | None     # the official website, or null
    source_note: str | None    # for example "Operational Guidelines, page 4", or null
    # How the citizen can answer: with yes/no buttons, with a number, or null = free text
    answer_type: Literal["yes_no", "number"] | None


class Scheme(BaseModel):
    """One scheme in the scheme list."""

    id: str
    title: str
    official_link: str


class Health(BaseModel):
    """The answer of the health check."""

    status: Literal["ok"] = "ok"
