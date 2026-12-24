"""Chat with the graph in the terminal. Type 'exit' to stop."""
from app.graph import graph
from app.logging_setup import setup_logging


def main() -> None:
    """Keep one conversation going, and show what the graph knows after each turn."""
    # The same thread_id for the whole chat, so the graph remembers everything
    config = {"configurable": {"thread_id": "terminal-chat"}}
    while True:
        text = input("You: ").strip()
        if text.lower() == "exit":
            break
        if not text:
            continue
        result = graph.invoke({"messages": [("user", text)]}, config)
        print("Bot:", result["messages"][-1].content)
        print("    route:", result["route"], "| language:", result["language"])
        print("    English:", result["draft"])
        print("    profile:", result.get("profile", {}))

if __name__ == "__main__":
    setup_logging()
    main()