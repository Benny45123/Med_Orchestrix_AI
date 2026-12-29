from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.database import get_db
from app.security.rbac import CurrentUser, get_current_user
from app.services.groq_client import get_model_config, is_groq_configured
from app.services.orchestrator import run_orchestrated_chat

router = APIRouter(prefix="/api/v1", tags=["AI Multi-Agent Orchestrator"])


class ChatRequest(BaseModel):
    message: str = Field(..., min_length=2, max_length=1000)
    top_k: int = Field(default=3, ge=1, le=5)
    rag_mode: str = Field(default="hybrid_rrf", description="hybrid_rrf or bm25_only")
    mode: str = Field(default="groq_verified", pattern="^(groq_verified|deterministic_offline)$")


@router.get("/chat/status")
def chat_engine_status() -> dict[str, object]:
    return {
        "groq_configured": is_groq_configured(),
        "models": get_model_config(),
    }


@router.post("/chat")
def orchestrated_chat(
    payload: ChatRequest,
    user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    return run_orchestrated_chat(
        db,
        user,
        payload.message,
        top_k=payload.top_k,
        rag_mode=payload.rag_mode,
        mode=payload.mode,
    )
