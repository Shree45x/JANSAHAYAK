"""Guesses the language without an LLM. Used when we cannot or should not wait for one."""
import re

from app.state import Language

# Common words that are written this way in Marathi, but not in Hindi
MARATHI_WORDS = ["आहे", "मला", "माझ", "नाही", "मागत", "मागित", "आला", "आली"]

# The same idea for messages typed in English letters, such as "mazya navavar jamin ahe".
# Only words that are not English words, and that the other language does not use.
ROMAN_MARATHI = {
    "ahe", "aahe", "ahet", "aahet", "mala", "maza", "mazi", "mazya", "mazhya", "majhya",
    "asel", "asen", "nasel", "kay", "navavar", "navaver", "milel", "jamin", "jameen", "pahije",
    "kuthe", "kiti", "kasa", "kashi", "tyanchya", "tumhi", "amhi", "aamhi", "mhanje", "sanga",
}
ROMAN_HINDI = {
    "hai", "hain", "mera", "meri", "mere", "mujhe", "kya", "kaise", "kitna", "kitne", "kahan",
    "milega", "milegi", "hoga", "naam", "zameen", "chahiye", "batao", "aap",
}


def guess_roman(text: str) -> Language | None:
    """Find Marathi or Hindi typed in English letters. None means: we cannot tell."""
    words = set(re.findall(r"[a-z]+", text.lower()))
    marathi, hindi = len(words & ROMAN_MARATHI), len(words & ROMAN_HINDI)
    if marathi == hindi:
        return None
    return "mr-IN" if marathi > hindi else "hi-IN"


def guess_language(text: str) -> Language:
    """Marathi words mean Marathi, other Devanagari means Hindi, the rest is English."""
    if any(word in text for word in MARATHI_WORDS):
        return "mr-IN"
    if any("\u0900" <= letter <= "\u097f" for letter in text):
        return "hi-IN"
    return guess_roman(text) or "en-IN"
