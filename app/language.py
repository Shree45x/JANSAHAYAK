"""Guesses the language without an LLM. Used when we cannot or should not wait for one."""
from app.state import Language

# Common words that are written this way in Marathi, but not in Hindi
MARATHI_WORDS = ["आहे", "मला", "माझ", "नाही", "मागत", "मागित", "आला", "आली"]


def guess_language(text: str) -> Language:
    """Marathi words mean Marathi, other Devanagari means Hindi, the rest is English."""
    if any(word in text for word in MARATHI_WORDS):
        return "mr-IN"
    if any("\u0900" <= letter <= "\u097f" for letter in text):
        return "hi-IN"
    return "en-IN"