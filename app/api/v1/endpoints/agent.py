from __future__ import annotations
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

router = APIRouter()


class AgentChatRequest(BaseModel):
    message: str = Field(..., min_length=2, description="User prompt or exam question query")


class AgentChatResponse(BaseModel):
    query: str
    response: str


@router.post("/chat", response_model=AgentChatResponse)
async def chat_with_agent(req: AgentChatRequest):
    """Interacts with the LangGraph autonomous study companion."""
    try:
        from app.agent.graph import ask_agent
    except ModuleNotFoundError as exc:
        if exc.name.split(".")[0] not in {"fastembed", "langgraph", "langchain"}:
            raise
        raise HTTPException(503, "Study assistant dependencies are unavailable.") from exc
    ans = await ask_agent(req.message)
    return {
        "query": req.message,
        "response": ans
    }
