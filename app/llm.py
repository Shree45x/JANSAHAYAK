"""Creates the LLM. Every agent gets its model from this one file."""
from functools import lru_cache

from dotenv import load_dotenv
from langchain_groq import ChatGroq
from groq import BadRequestError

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
    
@lru_cache
def get_writer_llm() -> ChatGroq:
    """Return the model that writes the reply in the citizen's language."""
    return ChatGroq(
        model="openai/gpt-oss-120b",
        temperature=0,
        reasoning_effort="low",
        timeout=8,
        max_retries=1,
    )


def ask_for_json(llm: ChatGroq, schema: type, prompt: str, messages: list):
    """Ask the LLM to fill in a schema. If it answers in plain text, try once more."""
    structured_llm = llm.with_structured_output(
        schema, method="json_schema", strict=True
    ).with_retry(
        retry_if_exception_type=(BadRequestError,),  # Groq's "could not parse" error
        stop_after_attempt=2,
        wait_exponential_jitter=False,
    )
    system = prompt + "\n\nReply only with JSON that matches the schema."
    # Only the last 6 messages: enough context, but still fast and cheap
    return structured_llm.invoke([("system", system), *messages[-6:]])    