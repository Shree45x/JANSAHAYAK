"""Searches the long official PDFs, which are stored as small chunks in Pinecone."""
import os
from functools import lru_cache

from dotenv import load_dotenv
from pinecone import Pinecone

load_dotenv(override=True)

INDEX_NAME = "jansahayak-guidelines"
NAMESPACE = "guidelines"  # a named section inside the index


@lru_cache
def get_pinecone() -> Pinecone:
    """Connect to Pinecone once, and use the same connection every time."""
    return Pinecone(api_key=os.environ["PINECONE_API_KEY"])


@lru_cache
def get_index():
    """Open our index once, because opening it needs an extra internet call."""
    return get_pinecone().index(name=INDEX_NAME)


def search_guidelines(query: str, scheme_id: str, top_k: int = 3) -> list[dict]:
    """Return the chunks of one scheme's PDF that are closest in meaning to the query."""
    response = get_index().documents.search(
        namespace=NAMESPACE,
        # "embed": Pinecone turns the query into numbers and compares the meaning
        score_by=[{"type": "embed", "fields": ["text"], "query": query}],
        # Only this scheme, so a PM-Kisan question never gets text from another PDF
        filter={"scheme_id": {"$eq": scheme_id}},
        include_fields=["text", "page"],
        top_k=top_k,
        timeout=5,
    )
    # Pinecone returns every number as a decimal, so 4.0 becomes 4 again
    return [
        {"text": match.text, "page": int(match.page), "score": match.score}
        for match in response.matches
    ]


if __name__ == "__main__":
    questions = [
        "I bought farm land in 2021 with a sale deed. Can I get PM-Kisan?",
        "What happens if I give false information in the self declaration?",
        "साल में किस्त किन महीनों में आती है?",
        "नागालैंड में सामुदायिक ज़मीन के लिए क्या नियम है?",
        "How do I cook rice?",
    ]
    for question in questions:
        print("\nQ:", question)
        for chunk in search_guidelines(question, "pm-kisan"):
            print(f"  {chunk['score']:.3f} | page {chunk['page']} | {chunk['text'][:90]}...")