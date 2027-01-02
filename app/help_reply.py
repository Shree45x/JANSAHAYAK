"""The help node: answers "can you help me?", a greeting or a thank you. No LLM is needed."""
from app.state import AgentState
from app.tools.knowledge import load_scheme

# Written by us, so the bot never promises something it cannot do
HELP_TEXTS = {
    "en-IN": (
        "Yes, I can help you. I can tell you about a scheme, check if you can get it, and explain "
        "which documents you need and how to apply. I cannot see the status of your application. "
        "Tell me, what is your question or problem?"
    ),
    "hi-IN": (
        "हाँ, मैं आपकी मदद कर सकता हूँ। मैं योजना की जानकारी दे सकता हूँ, आपकी पात्रता जाँच सकता हूँ, "
        "और बता सकता हूँ कि कौन से काग़ज़ चाहिए और आवेदन कैसे करें। मैं आपके आवेदन की स्थिति नहीं देख सकता। "
        "बताइए, आपका सवाल या समस्या क्या है?"
    ),
    "mr-IN": (
        "हो, मी तुम्हाला मदत करू शकतो. मी योजनेची माहिती देऊ शकतो, तुमची पात्रता तपासू शकतो, "
        "आणि कोणती कागदपत्रे लागतात व अर्ज कसा करायचा ते सांगू शकतो. मी तुमच्या अर्जाची स्थिती पाहू शकत नाही. "
        "सांगा, तुमचा प्रश्न किंवा अडचण काय आहे?"
    ),
}
HELPLINE_TEXTS = {
    "en-IN": " You can also call the {title} helpline: {helpline}.",
    "hi-IN": " आप {title} की हेल्पलाइन पर भी कॉल कर सकते हैं: {helpline}।",
    "mr-IN": " तुम्ही {title} च्या हेल्पलाइनवरही कॉल करू शकता: {helpline}.",
}


def write_help(language: str, scheme: dict | None) -> str:
    """Say what the bot can do. If we are talking about a scheme, add its helpline."""
    text = HELP_TEXTS[language]
    if scheme:
        text += HELPLINE_TEXTS[language].format(title=scheme["title"], helpline=scheme["helpline"])
    return text


def help_reply(state: AgentState) -> dict:
    """Give the fixed help text in the citizen's language."""
    scheme = load_scheme(state.get("scheme_id"))
    return {
        "messages": [("ai", write_help(state["language"], scheme))],
        "draft": write_help("en-IN", scheme),
        "source": scheme["official_link"] if scheme else None,
    }
