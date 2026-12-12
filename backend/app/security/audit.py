from datetime import datetime, timezone
import uuid
from sqlalchemy import text
from sqlalchemy.orm import Session


def log_audit_event(
    db: Session,
    *,
    user_id: str,
    role_name: str,
    agent_invoked: str,
    tool_or_api_name: str,
    action_type: str,
    resource_type: str,
    permission_result: str,
    latency_ms: int,
    summary_text: str,
    resource_id: str | None = None,
) -> str:
    audit_id = f"AUD-{uuid.uuid4().hex[:10].upper()}"
    db.execute(
        text(
            """
            INSERT INTO audit_logs (
                audit_id, user_id, role_name, agent_invoked, tool_or_api_name,
                action_type, resource_type, resource_id, permission_result,
                latency_ms, summary_text, created_at
            ) VALUES (
                :audit_id, :user_id, :role_name, :agent_invoked, :tool_or_api_name,
                :action_type, :resource_type, :resource_id, :permission_result,
                :latency_ms, :summary_text, :created_at
            )
            """
        ),
        {
            "audit_id": audit_id,
            "user_id": user_id,
            "role_name": role_name,
            "agent_invoked": agent_invoked,
            "tool_or_api_name": tool_or_api_name,
            "action_type": action_type,
            "resource_type": resource_type,
            "resource_id": resource_id,
            "permission_result": permission_result,
            "latency_ms": max(0, int(latency_ms)),
            "summary_text": summary_text[:260],
            "created_at": datetime.now(timezone.utc),
        },
    )
    db.commit()
    return audit_id
