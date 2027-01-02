"""Guesses the language without an LLM. It also corrects the LLM, which mixes up Marathi and Hindi."""
import re

from app.state import Language

# Only words that the other language does not use. So "पैसे" or "का" must not be here.
MARATHI_WORDS = {
    "आहे", "आहेत", "आहात", "मला", "मी", "मग", "तुम्ही", "आम्ही", "आमच्या", "तुमच्या", "नाही", "नको",
    "किती", "कुठे", "कधी", "काय", "कसा", "कशी", "कसे", "कोण", "कोणता", "कोणती", "कोणते", "कोणाला",
    "आला", "आली", "येणार", "करायचा", "करायची", "करायचे", "करावे", "लागेल", "लागतात", "सांगा", "हवे",
}
HINDI_WORDS = {
    "है", "हैं", "हूँ", "हूं", "था", "क्या", "में", "के", "को", "से", "ने", "और", "मैं", "मुझे",
    "मेरा", "मेरी", "मेरे", "मुझसे", "आप", "हम", "हमारे", "नहीं", "कितना", "कितनी", "कितने", "कब",
    "कहाँ", "कहां", "कैसे", "कौन", "लिए", "चाहिए", "करें", "बताओ", "बताइए", "होगा", "वो",
}
# Parts of words that only Marathi has: "मिळेल", "माझ्या", "किसानसाठी", "योजनेमध्ये"
MARATHI_PARTS = ["ळ", "माझ", "साठी", "मध्ये", "च्या", "मागत", "मागित", "ॅ"]

# The same idea for messages typed in English letters, such as "mazya navavar jamin ahe"
ROMAN_MARATHI = {
    "ahe", "aahe", "ahet", "aahet", "mala", "maza", "mazi", "mazya", "mazhya", "majhya",
    "asel", "asen", "nasel", "kay", "navavar", "navaver", "milel", "jamin", "jameen", "pahije",
    "kuthe", "kiti", "kasa", "kashi", "tyanchya", "tumhi", "amhi", "aamhi", "mhanje", "sanga",
}
ROMAN_HINDI = {
    "hai", "hain", "mera", "meri", "mere", "mujhe", "kya", "kaise", "kitna", "kitne", "kahan",
    "milega", "milegi", "hoga", "naam", "zameen", "chahiye", "batao", "aap",
}


def guess_local_language(text: str) -> Language | None:
    """Return Marathi or Hindi when the words make it clear. None means: we cannot tell."""
    # \u0900-\u0963 are the Hindi and Marathi letters, without the full stop "।"
    words = set(re.findall(r"[a-z]+|[\u0900-\u0963]+", text.lower()))
    marathi = len(words & (MARATHI_WORDS | ROMAN_MARATHI))
    marathi += sum(part in text for part in MARATHI_PARTS)
    hindi = len(words & (HINDI_WORDS | ROMAN_HINDI))
    if marathi == hindi:
        return None
    return "mr-IN" if marathi > hindi else "hi-IN"


def guess_language(text: str) -> Language:
    """Always return a language. Used when there is no LLM to ask."""
    guess = guess_local_language(text)
    if guess:
        return guess
    has_devanagari = any("\u0900" <= letter <= "\u097f" for letter in text)
    return "hi-IN" if has_devanagari else "en-IN"
