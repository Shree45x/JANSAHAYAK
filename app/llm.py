"""Creates the LLM. Every agent gets its model from this one file."""
from functools import lru_cache

from dotenv import load_dotenv
from langchain_groq import ChatGroq

# override=True: the project .env wins over an old GROQ_API_KEY set in Windows
load_dotenv(override=True)


@lru_cache
def get_router_llm() -> ChatGroq:
    """Return the small, fast model that only decides the route."""
    return ChatGroq(
        model="openai/gpt-oss-20b",
        temperature=0,           # same question should give the same route
        reasoning_effort="low",  # think less, answer faster
        timeout=5,               # a caller can't wait longer than this
        max_retries=1,
    )