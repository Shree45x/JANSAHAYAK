"""The shared notebook of the graph. Every node reads from it and writes to it."""
from typing import Annotated, Literal, TypedDict

from langgraph.graph.message import add_messages

# The only places the supervisor is allowed to send a message.
Route = Literal["knowledge", "eligibility"]


class AgentState(TypedDict):
    # add_messages = add new messages to the list instead of replacing it
    messages: Annotated[list, add_messages]
    # Which agent should handle this message
    route: Route