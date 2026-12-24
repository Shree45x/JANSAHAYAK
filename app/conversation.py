"""The only door into the graph. The terminal chat and the backend both use it."""
from app.graph import graph
from app.safety import hide_personal_numbers


def send_message(text: str, thread_id: str) -> dict:
    """Hide personal numbers, run one turn of the chat, and return the state."""
    # This happens BEFORE the graph, because the checkpointer saves all it receives
    safe_text = hide_personal_numbers(text)
    config = {"configurable": {"thread_id": thread_id}}
    return graph.invoke({"messages": [("user", safe_text)]}, config)