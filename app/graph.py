"""The harness: connects the supervisor and the specialist agents into one graph."""
import logging

from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import END, START, StateGraph
from pydantic import BaseModel
from app.agents.eligibility import eligibility_agent
from app.agents.knowledge import knowledge_agent
from app.compose import compose_reply
from app.help_reply import help_reply
from app.llm import ask_for_json, get_router_llm
from app.prompts import SUPERVISOR_PROMPT
from app.state import AgentState, Language, Route
from app.tools.knowledge import search_okf
from app.logging_setup import log_failure, log_node, setup_logging
from app.language import guess_language, guess_local_language
from app.questions import field_we_asked, read_short_answer
from app.safety import might_be_scam, safety_check, scam_warning


logger = logging.getLogger(__name__)

ELIGIBILITY_WORDS = [
    # English
    "eligible", "eligibility", "qualify", "can i get",
    # Hindi
    "पात्र", "पात्रता", "मिल सकता", "मिल सकती", "मिलेगा", "मिलेगी",
    # Marathi
    "मिळेल", "मिळू शकते", "एलिजिबल", "milel",
]


class RouteDecision(BaseModel):
    """The exact shape of the answer we want from the LLM."""

    route: Route
    language: Language


def ask_llm_for_route(messages: list) -> RouteDecision:
    """Ask the LLM for the agent and the language of the last message."""
    return ask_for_json(get_router_llm(), RouteDecision, SUPERVISOR_PROMPT, messages)


def keyword_route(messages: list) -> Route:
    """Backup plan: choose a route without the LLM."""
    text = messages[-1].content
    # A wrong warning is better than a missed scam
    if might_be_scam(text):
        return "scam"
    # The bot just asked an eligibility question, so this is the answer to it
    if field_we_asked(messages) and "?" not in text:
        return "eligibility"
    if any(word in text.lower() for word in ELIGIBILITY_WORDS):
        return "eligibility"
    return "knowledge"

def choose_language(state: AgentState, language: Language) -> Language:
    """A short answer like "28" or "yes" does not show the language, so keep the last one."""
    is_short = len(state["messages"][-1].content.split()) <= 2
    if is_short and state.get("language"):
        return state["language"]
    # The LLM often calls Marathi Hindi. When our word lists are sure, they win.
    return guess_local_language(state["messages"][-1].content) or language

def supervisor(state: AgentState) -> dict:
    """Choose the agent and the language with the LLM. If it fails, use the backups."""
    # "हो" or "28" after our own question: no LLM is needed, so the reply is much faster
    if read_short_answer(state["messages"]) is not None:
        return {"route": "eligibility", "language": state["language"]}
    try:
        decision = ask_llm_for_route(state["messages"])
        return {"route": decision.route, "language": choose_language(state, decision.language)}
    except Exception as error:
        log_failure(logger, "LLM router failed, using keywords", error)
        text = state["messages"][-1].content
        return {"route": keyword_route(state["messages"]), "language": choose_language(state, guess_language(text))}

def pick_route(state: AgentState) -> str:
    """Tell LangGraph which arrow to follow after the supervisor."""
    return state["route"]

def after_safety_check(state: AgentState) -> str:
    """Skip the supervisor and all the LLMs when a scam sign was found."""
    return "scam_warning" if state["scam_found"] else "supervisor"


def build_graph():
    """Add the nodes, connect them, and return a graph that is ready to run."""
    builder = StateGraph(AgentState)

    builder.add_node("supervisor", log_node("supervisor", supervisor))
    builder.add_node("knowledge_agent", log_node("knowledge_agent", knowledge_agent))
    builder.add_node("eligibility_agent", log_node("eligibility_agent", eligibility_agent))
    builder.add_node("compose_reply", log_node("compose_reply", compose_reply))
    builder.add_node("safety_check", log_node("safety_check", safety_check))
    builder.add_node("scam_warning", log_node("scam_warning", scam_warning))
    builder.add_node("help_reply", log_node("help_reply", help_reply))
    
    
    builder.add_edge(START, "safety_check")
    builder.add_conditional_edges(
        "safety_check", after_safety_check, ["scam_warning", "supervisor"]
    )
    builder.add_conditional_edges(
        "supervisor",
        pick_route,
        {
            "knowledge": "knowledge_agent",
            "eligibility": "eligibility_agent",
            "scam": "scam_warning",
            "help": "help_reply",
        },
    )
    builder.add_edge("knowledge_agent", "compose_reply")
    builder.add_edge("eligibility_agent", "compose_reply")
    builder.add_edge("compose_reply", END)
    builder.add_edge("scam_warning", END)
    builder.add_edge("help_reply", END)

    # The checkpointer remembers each conversation by its thread_id
    return builder.compile(checkpointer=InMemorySaver())


graph = build_graph()


if __name__ == "__main__":
    setup_logging()
    # Each question comes with the route we expect
    questions = [
        ("What is PM-Kisan?", "knowledge"),
        ("Am I eligible for PM-Kisan?", "eligibility"),
        ("पीएम किसान में कितना पैसा मिलता है?", "knowledge"),
        ("क्या मुझे पीएम किसान मिल सकता है?", "eligibility"),
        ("अटल पेन्शन योजना काय आहे?", "knowledge"),
        ("माझे वय 35 आहे, मला अटल पेन्शन मिळेल का?", "eligibility"),
    ]
    for number, (question, expected) in enumerate(questions):
        # A new thread_id each time, so the questions don't affect each other
        config = {"configurable": {"thread_id": f"demo-{number}"}}
        result = graph.invoke({"messages": [("user", question)]}, config)
        mark = "OK   " if result["route"] == expected else "WRONG"
        print(mark, result["route"], "|", question)