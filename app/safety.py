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

# A possible scam has BOTH parts. But "Is any fee asked?" has both parts too, and it is
# a normal question. So we use these words only when the LLM is not working.
POSSIBLE_SIGNS = [
    (MONEY, ASKED),            # someone is asking for money
    (SECRET, ASKED),           # someone is asking for an OTP or a password
    (LINK, ASKED + RECEIVED),  # someone sent a link
]

# The small parts of the patterns below
THING = "(?:" + "|".join(MONEY + SECRET) + ")(?!dback)"  # not the "fee" in "feedback"
PERSON = r"\b(?:someone|somebody|agent|caller|man|woman|person|he|she|they)\b"
ASKS = r"\b(?:asks|asked|asking|demands|demanded|demanding|wants)\b(?!\s+(?:to|about|how|when|if)\b)"
ASKING_NOW = "(?:मांग रह|माँग रह|मागत आह|मागत होत|maang rah|mang rah)"
WORDS_0_TO_3 = r"(?:\s+\S+){0,3}?\s+"  # up to 3 other words in between
WORDS_0_TO_2 = r"(?:\s+\S+){0,2}?\s+"

# A sure scam: the ORDER of the words shows that a person is asking the citizen.
SURE_SIGNS = [
    # English: "someone is asking for 500 rupees", "the agent wants my OTP"
    re.compile(PERSON + WORDS_0_TO_3 + ASKS + WORDS_0_TO_3 + THING),
    # Hindi and Marathi: "OTP मांग रहा है", "पैसे मागत आहेत"
    re.compile(THING + r"\S*" + WORDS_0_TO_2 + ASKING_NOW),
    # Hindi and Marathi with an amount: "500 रुपये मांगे", "500 रुपये मागितले"
    re.compile(r"\d\s*(?:₹|रुपय|रुपए|rupay)\S*\s+(?:मांगे|माँगे|मांगा|माँगा|मागित|maange|mange)"),
    # A link that came to the citizen: "I got a link", "लिंक आली", "लिंक भेजा"
    re.compile(r"\b(?:received|got|sent me) (?:a|an|this|some) (?:\S+ )?(?:link|apk)\b"),
    re.compile(r"(?:लिंक|\blink|\bapk)\s+(?:आया|आयी|आई|आला|आली|भेज|पाठव|aaya|aayi|bheja)"),
]


def looks_like_scam(text: str) -> bool:
    """Return True only for a sure scam. These messages skip all the LLMs."""
    text = text.lower()
    return any(sign.search(text) for sign in SURE_SIGNS)


def might_be_scam(text: str) -> bool:
    """Return True for a possible scam. Used only when the LLM cannot decide for us."""
    text = text.lower()
    return any(
        any(word in text for word in first) and any(word in text for word in second)
        for first, second in POSSIBLE_SIGNS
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
    """The first node: look for sure scam signs before any LLM runs."""
    text = state["messages"][-1].content
    if looks_like_scam(text):
        return {
            "scam_found": True,
            "route": "scam",
            "language": guess_language(text),
            "source": None,
            "tools_used": [],
        }
    # Always reset these, or the values from an older message would stay in the state
    return {"scam_found": False, "source": None, "tools_used": []}


def scam_warning(state: AgentState) -> dict:
    """Give the fixed warning in the citizen's language. No LLM is needed."""
    warning = SCAM_WARNINGS[state["language"]]
    return {"messages": [("ai", warning)], "draft": SCAM_WARNINGS["en-IN"]}