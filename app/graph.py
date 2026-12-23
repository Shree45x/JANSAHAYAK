"""The harness: connects the supervisor and the specialist agents into one graph."""
import logging

from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import END, START, StateGraph
from pydantic import BaseModel

from app.llm import get_router_llm
from app.prompts import SUPERVISOR_PROMPT
from app.state import AgentState, Route
from app.tools.eligibility import check_eligibility
from app.tools.knowledge import search_okf


logger = logging.getLogger(__name__)

ELIGIBILITY_WORDS = [
    # English
    "eligible", "eligibility", "qualify", "can i get",
    # Hindi
    "पात्र", "पात्रता", "मिल सकता", "मिल सकती", "मिलेगा", "मिलेगी",
    # Marathi
    "मिळेल", "मिळू शकते",
]


class RouteDecision(BaseModel):
    """The exact shape of the answer we want from the LLM."""

    route: Route


def ask_llm_for_route(messages: list) -> Route:
    """Ask the LLM which agent should handle the last message."""
    router = get_router_llm().with_structured_output(
        RouteDecision, method="json_schema", strict=True
    )
    # Only the last 6 messages: enough context, but still fast and cheap
    decision = router.invoke([("system", SUPERVISOR_PROMPT), *messages[-6:]])
    return decision.route


def keyword_route(text: str) -> Route:
    """Backup plan: choose a route by keywords when the LLM is not working."""
    if any(word in text.lower() for word in ELIGIBILITY_WORDS):
        return "eligibility"
    return "knowledge"


def supervisor(state: AgentState) -> dict:
    """Choose the agent with the LLM. If the LLM fails, use keywords."""
    try:
        return {"route": ask_llm_for_route(state["messages"])}
    except Exception as error:
        logger.warning("LLM router failed, using keywords: %s", error)
        return {"route": keyword_route(state["messages"][-1].content)}


def knowledge_agent(state: AgentState) -> dict:
    """Answer questions about what a scheme is and how it works."""
    result = search_okf(state["messages"][-1].content)
    return {"messages": [("ai", result)]}


def eligibility_agent(state: AgentState) -> dict:
    """Answer questions about whether the citizen qualifies."""
    result = check_eligibility(state["messages"][-1].content)
    return {"messages": [("ai", result)]}


def pick_route(state: AgentState) -> str:
    """Tell LangGraph which arrow to follow after the supervisor."""
    return state["route"]


def build_graph():
    """Add the nodes, connect them, and return a graph that is ready to run."""
    builder = StateGraph(AgentState)

    builder.add_node("supervisor", supervisor)
    builder.add_node("knowledge_agent", knowledge_agent)
    builder.add_node("eligibility_agent", eligibility_agent)

    builder.add_edge(START, "supervisor")
    builder.add_conditional_edges(
        "supervisor",
        pick_route,
        {"knowledge": "knowledge_agent", "eligibility": "eligibility_agent"},
    )
    builder.add_edge("knowledge_agent", END)
    builder.add_edge("eligibility_agent", END)

    # The checkpointer remembers each conversation by its thread_id
    return builder.compile(checkpointer=InMemorySaver())


graph = build_graph()


if __name__ == "__main__":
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