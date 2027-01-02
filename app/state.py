"""The shared notebook of the graph. Every node reads from it and writes to it."""
from typing import Annotated, Literal, TypedDict

from langgraph.graph.message import add_messages

# The only places the supervisor is allowed to send a message.
Route = Literal["knowledge", "eligibility", "scam", "help"]
# Hindi, Marathi and English. Speech tools use the same codes.
Language = Literal["hi-IN", "mr-IN", "en-IN"]


class AgentState(TypedDict):
    # add_messages = add new messages to the list instead of replacing it
    messages: Annotated[list, add_messages]
    # Which agent should handle this message
    route: Route
    # Which scheme the citizen is asking about, for example "pm_kisan"
    scheme_id: str | None
    # What the citizen has told us so far, for example {"owns_farm_land": True}
    profile: dict
    # Fields the citizen said they don't know, for example ["paid_income_tax"]
    unsure: list[str]

    # The official link for this answer, to show on the screen
    source: str | None
    # The language of the citizen's last message
    language: Language
    # The agent's answer in English, before compose_reply translates it
    draft: str
    # The tools this answer used, for example ["check_eligibility"]
    tools_used: list[str]

    # True when the safety check found a scam sign in the last message
    scam_found: bool