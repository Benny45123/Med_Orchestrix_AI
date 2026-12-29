import time
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.database import get_db
from app.security.audit import log_audit_event
from app.security.rbac import CurrentUser, get_current_user
from app.services.rag import load_policies, search_policies

router = APIRouter(prefix="/api/v1/knowledge", tags=["Knowledge Agent (RAG)"])


class PolicySearchRequest(BaseModel):
    query: str = Field(..., min_length=2, max_length=500)
    top_k: int = Field(default=3, ge=1, le=10)
    category: str | None = Field(default=None)
    mode: str = Field(default="hybrid_rrf", description="hybrid_rrf or bm25_only")


@router.get("/policies")
def list_hospital_policies(
    user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[dict[str, object]]:
    t0 = time.perf_counter()
    policies = load_policies(db)
    latency_ms = max(1, int((time.perf_counter() - t0) * 1000))
    log_audit_event(
        db,
        user_id=user.user_id,
        role_name=user.role_name,
        agent_invoked="Knowledge Agent (RAG)",
        tool_or_api_name="GET /api/v1/knowledge/policies",
        action_type="READ",
        resource_type="hospital_policies_sops",
        permission_result="ALLOWED",
        latency_ms=latency_ms,
        summary_text=f"Listed {len(policies)} hospital SOP documents for {user.role_name}.",
    )
    return [
        {
            "policy_code": p["policy_code"],
            "title": p["title"],
            "category": p["category"],
            "char_length": len(p["body"]),
        }
        for p in policies
    ]


@router.get("/policies/{policy_code}")
def get_hospital_policy(
    policy_code: str,
    user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, str]:
    target = policy_code.strip().upper()
    policies = load_policies(db)
    match = next((p for p in policies if p["policy_code"].upper() == target), None)
    if not match:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Hospital SOP '{policy_code}' not found.",
        )
    log_audit_event(
        db,
        user_id=user.user_id,
        role_name=user.role_name,
        agent_invoked="Knowledge Agent (RAG)",
        tool_or_api_name=f"GET /api/v1/knowledge/policies/{policy_code}",
        action_type="READ",
        resource_type="hospital_policies_sops",
        resource_id=match["policy_code"],
        permission_result="ALLOWED",
        latency_ms=1,
        summary_text=f"Read SOP {match['policy_code']} for {user.role_name}.",
    )
    return match


@router.post("/search")
def query_hospital_knowledge(
    payload: PolicySearchRequest,
    user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    t0 = time.perf_counter()
    output = search_policies(
        db,
        payload.query,
        top_k=payload.top_k,
        category=payload.category,
        mode=payload.mode,
    )
    latency_ms = max(1, int((time.perf_counter() - t0) * 1000))
    citations = [r["citation"] for r in output["results"]]

    log_audit_event(
        db,
        user_id=user.user_id,
        role_name=user.role_name,
        agent_invoked="Knowledge Agent (RAG)",
        tool_or_api_name="POST /api/v1/knowledge/search",
        action_type="READ",
        resource_type="hospital_policies_sops",
        permission_result="ALLOWED",
        latency_ms=latency_ms,
        summary_text=f"Hybrid RRF RAG '{payload.query[:55]}' [{output['confidence_tier']}] -> {len(citations)} citations.",
    )
    return {
        **output,
        "citations": citations,
        "latency_ms": latency_ms,
    }
