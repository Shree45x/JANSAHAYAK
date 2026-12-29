"""Chat with the graph in the terminal. Type 'exit' to stop."""
from app.conversation import send_message
from app.logging_setup import setup_logging
from app.warmup import warm_up


def main() -> None:
    """Keep one conversation going, and show what the graph knows after each turn."""
    # The same thread_id for the whole chat, so the graph remembers everything
    thread_id = "terminal-chat"
    while True:
        text = input("You: ").strip()
        if text.lower() == "exit":
            break
        if not text:
            continue
        result = send_message(text, thread_id)
        print("Bot:", result["messages"][-1].content)
        print("    route:", result["route"], "| language:", result["language"])
        print("    English:", result["draft"])
        print("    source:", result["source"])
        print("    profile:", result.get("profile", {}))

if __name__ == "__main__":
    setup_logging()
    warm_up()
    main()