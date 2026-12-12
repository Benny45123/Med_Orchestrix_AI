from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.database import get_db
from app.security.rbac import (
    CurrentUser,
    _fetch_user,
    create_access_token,
    get_current_user,
    require_permission,
)

router = APIRouter(prefix="/api/v1/auth", tags=["Auth & RBAC"])


class LoginRequest(BaseModel):
    username: str


@router.get("/demo-users")
def list_demo_users(db: Session = Depends(get_db)) -> list[dict[str, object]]:
    rows = (
        db.execute(
            text(
                """
                SELECT DISTINCT ON (r.role_id)
                    u.user_id, u.username, u.full_name, r.role_name,
                    u.linked_entity_type, u.linked_entity_id
                FROM users u
                JOIN roles r ON r.role_id = u.role_id
                WHERE u.is_active = TRUE
                ORDER BY r.role_id, u.user_id
                """
            )
        )
        .mappings()
        .all()
    )
    return [dict(r) for r in rows]


@router.post("/login")
def login(payload: LoginRequest, db: Session = Depends(get_db)) -> dict[str, object]:
    user = _fetch_user(db, username=payload.username.strip())
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=f"Unknown or inactive username '{payload.username}'. Check GET /api/v1/auth/demo-users.",
        )

    perms = (
        db.execute(
            text(
                """
                SELECT resource_name, action_type, requires_human_approval, scope_rule
                FROM role_permissions
                WHERE role_id = :role_id
                ORDER BY resource_name, action_type
                """
            ),
            {"role_id": user.role_id},
        )
        .mappings()
        .all()
    )

    return {
        "access_token": create_access_token(user),
        "token_type": "bearer",
        "user": user.model_dump(exclude={"scope_rule", "requires_human_approval"}),
        "permissions": [dict(p) for p in perms],
    }


@router.get("/me")
def me(user: CurrentUser = Depends(get_current_user), db: Session = Depends(get_db)) -> dict[str, object]:
    perms = (
        db.execute(
            text(
                """
                SELECT resource_name, action_type, requires_human_approval, scope_rule
                FROM role_permissions
                WHERE role_id = :role_id
                ORDER BY resource_name, action_type
                """
            ),
            {"role_id": user.role_id},
        )
        .mappings()
        .all()
    )
    return {
        "user": user.model_dump(exclude={"scope_rule", "requires_human_approval"}),
        "permissions": [dict(p) for p in perms],
    }


@router.get("/audit-logs")
def get_audit_logs(
    limit: int = Query(default=25, ge=1, le=200),
    permission_result: str | None = Query(default=None),
    _user: CurrentUser = Depends(require_permission("audit_logs", "READ", agent_name="Security Monitor")),
    db: Session = Depends(get_db),
) -> list[dict[str, object]]:
    sql = """
        SELECT audit_id, user_id, role_name, agent_invoked, tool_or_api_name,
               action_type, resource_type, permission_result, latency_ms, summary_text, created_at
        FROM audit_logs
    """
    params: dict[str, object] = {"limit": limit}
    if permission_result:
        sql += " WHERE permission_result = :permission_result"
        params["permission_result"] = permission_result.upper()
    sql += " ORDER BY created_at DESC LIMIT :limit"

    rows = db.execute(text(sql), params).mappings().all()
    return [dict(r) for r in rows]
