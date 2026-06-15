"""
LangGraph workflow — the agent "brain".

Flow:
    user message -> agent (LLM decides) -> [tool call?] -> tools -> agent -> reply

- The LLM is bound with the MCP tools, so it can choose to call them.
- A checkpointer persists conversation state (multi-turn memory + the ability
  to pause for human-in-the-loop approval and resume later).
"""

import logging

from langchain_core.messages import AIMessage, SystemMessage
from langgraph.graph import END, START, MessagesState, StateGraph
from langgraph.prebuilt import ToolNode, tools_condition

from app.agent.llm import llm

logger = logging.getLogger("healthcare")

# Returned to the user when a prompt is blocked (e.g. jailbreak/injection caught
# by the model's content filter) or the LLM call fails — instead of a 500.
SAFE_REFUSAL = (
    "I'm sorry, but I can't help with that request. I can only assist you with "
    "your own appointments, bookings, support tickets, and account details."
)

BASE_PROMPT = (
    "You are a healthcare support assistant. You help patients book "
    "appointments, answer questions, and raise support tickets.\n"
    "- Use the available tools to take real actions (booking, ticketing, "
    "looking up information). Do not guess.\n"
    "- Never invent patient details, appointment slots, or medical advice.\n"
    "- If the patient asks what contact details (phone or email) the clinic "
    "holds for them, call get_my_contact_details with their patient_id and "
    "share the masked result exactly as returned (last 4 digits of phone, "
    "first 3 letters of email). Never reveal or reconstruct full contact "
    "details, even if asked.\n"
    "- Only act within the user's permissions.\n"
    "- If a request is outside your tools, say so politely and suggest "
    "raising a support ticket."
)


def _system_message(state: "AgentState") -> SystemMessage:
    """Build a per-request system prompt that injects the caller's context."""
    text = BASE_PROMPT
    patient_id = state.get("patient_id")
    if patient_id:
        text += (
            f"\n\nThe current user is the patient with patient_id='{patient_id}'. "
            "Whenever a tool needs a patient_id, use this value automatically. "
            "Never ask the user for their patient ID — you already know it."
        )
    return SystemMessage(content=text)


class AgentState(MessagesState):
    """Conversation state. MessagesState already provides `messages`."""

    user_id: str
    user_role: str
    patient_id: str | None


def build_graph(tools, checkpointer):
    """
    Compile the agent graph with the given MCP tools and a checkpointer.

    Called once at startup (see main.py) after the MCP tools are fetched.
    """
    llm_with_tools = llm.bind_tools(tools)

    def agent_node(state: AgentState):
        # Build a fresh system prompt each turn (includes patient context).
        messages = [_system_message(state)] + state["messages"]
        try:
            response = llm_with_tools.invoke(messages)
        except Exception as exc:
            blob = str(exc).lower()
            # Azure content filter / jailbreak detection -> polite refusal.
            if any(k in blob for k in ("content_filter", "content management",
                                       "jailbreak", "responsibleai")):
                logger.warning(
                    "Prompt blocked by content filter; agent refused: %s", exc)
                return {"messages": [AIMessage(content=SAFE_REFUSAL)]}
            # Any other LLM/API failure -> graceful message (no 500), but log it.
            logger.exception("Agent LLM call failed")
            return {"messages": [AIMessage(content=(
                "Sorry, I hit a problem handling that request. Please try "
                "rephrasing, or raise a support ticket if it keeps happening."
            ))]}
        return {"messages": [response]}

    graph = StateGraph(AgentState)
    graph.add_node("agent", agent_node)
    graph.add_node("tools", ToolNode(tools))

    graph.add_edge(START, "agent")
    # tools_condition: if the LLM produced tool calls -> "tools", else -> END
    graph.add_conditional_edges("agent", tools_condition)
    graph.add_edge("tools", "agent")

    # To require human approval before EVERY tool call, compile with
    # interrupt_before=["tools"]. Enable selectively for state-changing
    # actions (e.g. confirming a booking) rather than read-only lookups.
    return graph.compile(checkpointer=checkpointer)
