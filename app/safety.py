"""Safety rules in plain Python: hide personal numbers and warn about scams."""
import re

from app.language import guess_language
from app.state import AgentState

# Turns Hindi and Marathi digits into normal digits: ५ becomes 5
NORMAL_DIGITS = str.maketrans("०१२३४५६७८९", "0123456789")

# (?<!\d) and (?!\d) mean: no other digit just before or just after
PERSONAL_NUMBERS = [
    # 12 digits, with or without spaces: 1234 5678 9012
    (re.compile(r"(?<!\d)\d{4}[ -]?\d{4}[ -]?\d{4}(?!\d)"), "[AADHAAR HIDDEN]"),
    # 10 digits that start with 6, 7, 8 or 9, with or without +91
    (re.compile(r"(?<!\d)(?:\+?91[ -]?)?[6-9]\d{4}[ -]?\d{5}(?!\d)"), "[PHONE HIDDEN]"),
    # Other long numbers, such as a bank account
    (re.compile(r"(?<!\d)\d{11,18}(?!\d)"), "[NUMBER HIDDEN]"),
]


def hide_personal_numbers(text: str) -> str:
    """Replace Aadhaar, phone and bank account numbers with a label."""
    text = text.translate(NORMAL_DIGITS)
    for pattern, label in PERSONAL_NUMBERS:
        text = pattern.sub(label, text)
    return text


ASKED = ["asking", "asked", "demand", "मांग", "माँग", "मागत", "मागित", "maang", "mang raha", "mange"]
MONEY = ["₹", "rupee", "rupay", "money", "paise", "paisa", "fee", "रुपय", "रुपए", "पैस", "फीस", "शुल्क"]
SECRET = ["otp", "password", "upi pin", "atm pin", "cvv", "ओटीपी", "पासवर्ड"]
LINK = ["link", "apk", "लिंक"]
RECEIVED = ["received", "got a", "sent me", "aaya", "आया", "आयी", "भेजा", "आला", "आली", "पाठव"]

# A scam needs BOTH parts. "Money" alone is a normal question about a scheme.
SCAM_SIGNS = [
    (MONEY, ASKED),            # someone is asking for money
    (SECRET, ASKED),           # someone is asking for an OTP or a password
    (LINK, ASKED + RECEIVED),  # someone sent a link
]


def looks_like_scam(text: str) -> bool:
    """Return True when both parts of any scam sign are in the text."""
    text = text.lower()
    return any(
        any(word in text for word in first) and any(word in text for word in second)
        for first, second in SCAM_SIGNS
    )


# Written by us and not by an LLM, because every word of a warning matters
SCAM_WARNINGS = {
    "en-IN": (
        "Be careful, this may be a scam. Do not pay anyone who calls or messages you, "
        "and do not open links they send. Never tell anyone your OTP or password. "
        "If you have lost money, call 1930 now, or report it at cybercrime.gov.in."
    ),
    "hi-IN": (
        "सावधान रहें, यह धोखाधड़ी हो सकती है। फ़ोन या मैसेज करने वाले किसी व्यक्ति को पैसे न दें "
        "और उनके भेजे लिंक न खोलें। अपना OTP या पासवर्ड किसी को न बताएँ। "
        "अगर आपके पैसे चले गए हैं, तो तुरंत 1930 पर कॉल करें या cybercrime.gov.in पर शिकायत करें।"
    ),
    "mr-IN": (
        "सावध राहा, ही फसवणूक असू शकते. फोन किंवा मेसेज करणाऱ्या कोणालाही पैसे देऊ नका "
        "आणि त्यांनी पाठवलेल्या लिंक उघडू नका. तुमचा OTP किंवा पासवर्ड कोणालाही सांगू नका. "
        "तुमचे पैसे गेले असतील, तर लगेच 1930 वर कॉल करा किंवा cybercrime.gov.in वर तक्रार करा."
    ),
}


def safety_check(state: AgentState) -> dict:
    """The first node: look for scam signs before any LLM runs."""
    text = state["messages"][-1].content
    if looks_like_scam(text):
        return {
            "scam_found": True,
            "route": "scam",
            "language": guess_language(text),
            "source": None,
        }
    # Always reset these, or the values from an older message would stay in the state
    return {"scam_found": False, "source": None}


def scam_warning(state: AgentState) -> dict:
    """Give the fixed warning in the citizen's language. No LLM is needed."""
    warning = SCAM_WARNINGS[state["language"]]
    return {"messages": [("ai", warning)], "draft": SCAM_WARNINGS["en-IN"]}