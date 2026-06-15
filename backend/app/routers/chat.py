"""
Chat router — entry point for talking to the AI agent.

POST /chat  ->  runs the user's message through the LangGraph agent and
returns the assistant's reply. Conversation state is keyed by `thread_id`
(send the same thread_id back to continue the same conversation).
"""

import uuid

from fastapi import APIRouter, Depends, Request
from langchain_core.messages import HumanMessage
from pydantic import BaseModel

from app.auth import User, get_current_user
from app.db import get_db
from app.pii import redact_text
from app.provisioning import ensure_patient_record

router = APIRouter(prefix="/chat", tags=["chat"])


class ChatRequest(BaseModel):
    message: str
    thread_id: str | None = None   # omit on first message; reuse to continue


class ChatResponse(BaseModel):
    reply: str
    thread_id: str


@router.post("", response_model=ChatResponse)
async def chat(
    req: ChatRequest,
    request: Request,
    user: User = Depends(get_current_user),
    db=Depends(get_db),
):
    # Compiled LangGraph agent, built once at startup (see main.py).
    agent = request.app.state.agent

    # Resolve the patient's own record id so the agent never has to ask for it.
    # (Creates the record on first login for self-registered patients.)
    patient_id = ensure_patient_record(db, user)

    # New conversation gets a fresh thread id; an existing one is reused.
    thread_id = req.thread_id or f"{user.id}:{uuid.uuid4().hex[:8]}"
    config = {"configurable": {"thread_id": thread_id}}

    # redact_text strips obvious PII before it ever reaches the LLM.
    state = {
        "messages": [HumanMessage(content=redact_text(req.message))],
        "user_id": user.id,
        "user_role": user.role,
        "patient_id": patient_id,
    }

    result = await agent.ainvoke(state, config)
    reply = result["messages"][-1].content

    return ChatResponse(reply=reply, thread_id=thread_id)
