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
    
@lru_cache
def get_extractor_llm() -> ChatGroq:
    """Return the bigger model that reads facts from what the citizen says."""
    return ChatGroq(
        model="openai/gpt-oss-120b",  # a wrong fact gives a wrong decision
        temperature=0,
        reasoning_effort="low",
        timeout=8,
        max_retries=1,
    )    