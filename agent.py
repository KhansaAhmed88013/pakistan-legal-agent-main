import os
import re
import json
from dotenv import load_dotenv
load_dotenv()

from typing import Annotated, Literal
from typing_extensions import TypedDict
from langchain_groq import ChatGroq
from langchain_core.messages import HumanMessage, AIMessage, SystemMessage
from langchain_community.tools.tavily_search import TavilySearchResults
from langgraph.graph import StateGraph, END
from langgraph.graph.message import add_messages
from langgraph.checkpoint.memory import MemorySaver
from pydantic import BaseModel, Field


# ─────────────────────────── STATE ───────────────────────────
class AgentState(TypedDict):
    messages: Annotated[list, add_messages]
    user_query: str
    case_category: str
    case_complexity: str
    relevant_laws: str
    legal_advice: str
    quality_feedback: str
    retry_count: int
    quality_score: int
    final_response: str
    language: str


# ─────────────────────── PYDANTIC SCHEMAS ─────────────────────
class CaseClassification(BaseModel):
    category: Literal[
        "family_law", "property_law", "criminal_law",
        "consumer_rights", "labour_law", "cyber_crime", "other"
    ]
    complexity: Literal["simple", "complex"]
    language: Literal["urdu", "english", "mixed"]
    summary: str


# ─────────────────────── LLM + TOOLS ──────────────────────────
search_tool = TavilySearchResults(max_results=3)
llm = ChatGroq(model="llama-3.1-8b-instant", temperature=0.3)
classifier_llm = llm.with_structured_output(CaseClassification)
# NOTE: quality_llm uses plain LLM + manual parse to avoid Groq schema bug


# ─────────────────────── HELPER ───────────────────────────────
def search_pakistani_law(query: str) -> str:
    try:
        results = search_tool.invoke(query)
        if not results:
            return "No specific law found."
        return "\n\n".join(
            [f"{r['url']}\n{r['content']}" for r in results[:3]]
        )[:3000]
    except Exception:
        return "Search unavailable. Using general knowledge."


def parse_quality_response(text: str) -> dict:
    """Manually parse quality check response from plain LLM output."""
    # Try to extract score as a number from the text
    score = 7  # default
    approved = True
    feedback = text.strip()

    # Look for score pattern like "Score: 8" or "8/10" or "score is 8"
    patterns = [
        r'score[:\s]+(\d+)',
        r'(\d+)\s*/\s*10',
        r'rating[:\s]+(\d+)',
        r'(\d+)\s+out\s+of\s+10',
    ]
    for pattern in patterns:
        match = re.search(pattern, text, re.IGNORECASE)
        if match:
            found = int(match.group(1))
            if 1 <= found <= 10:
                score = found
                break

    approved = score >= 7
    return {"score": score, "feedback": feedback, "approved": approved}


# ─────────────────────── NODES ────────────────────────────────
def classify_case_node(state: AgentState) -> AgentState:
    classification = classifier_llm.invoke([
        SystemMessage(content=(
            "You are a Pakistani legal intake officer. "
            "Classify the user's legal problem into the correct category. "
            "Always respond in English. "
            "Detect the language the user wrote in: urdu, english, or mixed."
        )),
        HumanMessage(content=state["user_query"])
    ])
    return {
        **state,
        "case_category": classification.category,
        "case_complexity": classification.complexity,
        "language": classification.language,
        "messages": state["messages"] + [
            AIMessage(content=(
                f"Classified: {classification.category} | "
                f"Complexity: {classification.complexity}"
            ))
        ]
    }


def search_laws_node(state: AgentState) -> AgentState:
    category_map = {
        "family_law":      "Pakistan family law divorce khula custody MFLO 1961",
        "property_law":    "Pakistan property law land dispute Transfer of Property Act",
        "criminal_law":    "Pakistan Penal Code PPC criminal sections FIR procedure",
        "consumer_rights": "Pakistan Consumer Protection Act rights complaint",
        "labour_law":      "Pakistan Labour Law Employment Act worker rights termination",
        "cyber_crime":     "Pakistan PECA 2016 cyber crime electronic crimes FIA",
        "other":           "Pakistan legal rights citizen general law"
    }
    base_query = category_map.get(state["case_category"], "Pakistan law")
    query = base_query + " " + state["user_query"][:80]
    laws = search_pakistani_law(query)
    return {
        **state,
        "relevant_laws": laws,
        "messages": state["messages"] + [AIMessage(content="Relevant laws retrieved.")]
    }


def generate_advice_node(state: AgentState) -> AgentState:
    retry_note = ""
    if state.get("retry_count", 0) > 0:
        retry_note = f"\nPrevious feedback to improve upon: {state.get('quality_feedback', '')}"

    system_prompt = f"""You are an expert Pakistani legal advisor. Always respond in clear simple English.

Your job:
1. Clearly explain the user's legal rights under Pakistani law
2. Reference specific Pakistani laws, Acts, and PPC sections where relevant
3. Give practical actionable next steps the person can take
4. Use simple language a non-lawyer can understand
5. If the case is complex, state: "You should consult a lawyer. Contact Pakistan Bar Council: 051-9211050"

Case Category: {state['case_category']}
Complexity Level: {state['case_complexity']}
Relevant Laws Found:
{state['relevant_laws'][:1500]}
{retry_note}"""

    response = llm.invoke([
        SystemMessage(content=system_prompt),
        HumanMessage(content=state["user_query"])
    ])
    return {
        **state,
        "legal_advice": response.content,
        "messages": state["messages"] + [AIMessage(content=response.content)]
    }


def quality_check_node(state: AgentState) -> AgentState:
    # Use plain LLM (no structured output) to avoid Groq schema validation bug
    response = llm.invoke([
        SystemMessage(content=(
            "You are a Pakistani legal expert reviewer. "
            "Evaluate the quality of the legal advice given. "
            "Give a Score from 1 to 10 at the start of your response like 'Score: 8'. "
            "Then give your feedback. "
            "Check: Is it accurate? Is it practical? Does it cite relevant Pakistani law?"
        )),
        HumanMessage(content=(
            f"User Query: {state['user_query']}\n\n"
            f"Legal Advice Given:\n{state['legal_advice']}"
        ))
    ])

    parsed = parse_quality_response(response.content)
    score = parsed["score"]
    feedback = parsed["feedback"]
    approved = parsed["approved"]

    return {
        **state,
        "quality_score": score,
        "quality_feedback": feedback,
        "messages": state["messages"] + [
            AIMessage(content=f"Quality Check: {score}/10 — {'Approved' if approved else 'Needs improvement'}")
        ]
    }


def format_response_node(state: AgentState) -> AgentState:
    labels = {
        "family_law":      "👨‍👩‍👧 Family Law",
        "property_law":    "🏠 Property Law",
        "criminal_law":    "⚖️ Criminal Law",
        "consumer_rights": "🛒 Consumer Rights",
        "labour_law":      "👷 Labour Law",
        "cyber_crime":     "💻 Cyber Crime",
        "other":           "📜 General Law"
    }
    badge = "🟢 Simple Case" if state["case_complexity"] == "simple" else "🔴 Complex Case"
    label = labels.get(state["case_category"], "📜 General Law")
    final = (
        f"## {label} — {badge}\n\n"
        f"{state['legal_advice']}\n\n"
        f"---\n*Quality Score: {state['quality_score']}/10 | "
        f"Retries: {state.get('retry_count', 0)}*"
    )
    return {
        **state,
        "final_response": final,
        "messages": state["messages"] + [AIMessage(content=final)]
    }


def escalate_node(state: AgentState) -> AgentState:
    escalation = (
        "\n\n---\n"
        "## ⚠️ Professional Legal Help Recommended\n"
        "This is a complex case. Please consult a qualified lawyer.\n\n"
        "| Resource | Contact |\n"
        "|---|---|\n"
        "| Pakistan Bar Council | 051-9211050 |\n"
        "| Legal Aid Society Islamabad | 051-9224623 |\n"
        "| NCHR Helpline | 0800-04444 |\n"
        "| Federal Ombudsman | 051-9213225 |"
    )
    return {
        **state,
        "final_response": state["final_response"] + escalation,
        "messages": state["messages"] + [AIMessage(content=escalation)]
    }


def increment_retry_node(state: AgentState) -> AgentState:
    return {**state, "retry_count": state.get("retry_count", 0) + 1}


# ─────────────────────── ROUTING ──────────────────────────────
def route_after_quality(state: AgentState) -> str:
    if state.get("quality_score", 0) < 7 and state.get("retry_count", 0) < 2:
        return "retry"
    return "format"


def route_after_format(state: AgentState) -> str:
    return "escalate" if state.get("case_complexity") == "complex" else "end"


# ─────────────────────── BUILD GRAPH ──────────────────────────
def build_graph():
    graph = StateGraph(AgentState)

    graph.add_node("classify_case", classify_case_node)
    graph.add_node("search_laws", search_laws_node)
    graph.add_node("generate_advice", generate_advice_node)
    graph.add_node("quality_check", quality_check_node)
    graph.add_node("retry_increment", increment_retry_node)
    graph.add_node("format_response", format_response_node)
    graph.add_node("escalate", escalate_node)

    graph.set_entry_point("classify_case")

    graph.add_edge("classify_case", "search_laws")
    graph.add_edge("search_laws", "generate_advice")
    graph.add_edge("generate_advice", "quality_check")
    graph.add_edge("retry_increment", "generate_advice")

    graph.add_conditional_edges(
        "quality_check",
        route_after_quality,
        {"retry": "retry_increment", "format": "format_response"}
    )
    graph.add_conditional_edges(
        "format_response",
        route_after_format,
        {"escalate": "escalate", "end": END}
    )
    graph.add_edge("escalate", END)

    return graph.compile(checkpointer=MemorySaver())


app_graph = build_graph()


# ─────────────────────── PUBLIC FUNCTION ──────────────────────
def run_legal_agent(user_query: str, thread_id: str = "default") -> dict:
    config = {"configurable": {"thread_id": thread_id}}
    initial_state = {
        "messages": [HumanMessage(content=user_query)],
        "user_query": user_query,
        "case_category": "",
        "case_complexity": "",
        "relevant_laws": "",
        "legal_advice": "",
        "quality_feedback": "",
        "retry_count": 0,
        "quality_score": 0,
        "final_response": "",
        "language": "english",
    }
    return app_graph.invoke(initial_state, config=config)