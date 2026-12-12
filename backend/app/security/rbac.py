import base64
import hashlib
import hmac
import json
import time
from collections.abc import Callable
from fastapi import Depends, Header, HTTPException, Request, status
from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import get_db
from app.security.audit import log_audit_event


class CurrentUser(BaseModel):
    user_id: str
    username: str
    email: str
    full_name: str
    role_id: str
    role_name: str
    linked_entity_type: str
    linked_entity_id: str | None = None
    scope_rule: str | None = None
    requires_human_approval: bool = False


def _b64url_encode(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


def _b64url_decode(data: str) -> bytes:
    padding = "=" * (-len(data) % 4)
    return base64.urlsafe_b64decode(data + padding)


def create_access_token(user: CurrentUser, ttl_seconds: int = 86400) -> str:
    settings = get_settings()
    header = _b64url_encode(json.dumps({"alg": "HS256", "typ": "JWT"}).encode("utf-8"))
    payload = _b64url_encode(
        json.dumps(
            {
                "sub": user.user_id,
                "username": user.username,
                "role": user.role_name,
                "exp": int(time.time()) + ttl_seconds,
            }
        ).encode("utf-8")
    )
    signing_input = f"{header}.{payload}".encode("ascii")
    sig = hmac.new(settings.jwt_secret.encode("utf-8"), signing_input, hashlib.sha256).digest()
    return f"{header}.{payload}.{_b64url_encode(sig)}"


def decode_access_token(token: str) -> dict[str, object]:
    settings = get_settings()
    parts = token.split(".")
    if len(parts) != 3:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Malformed bearer token")
    signing_input = f"{parts[0]}.{parts[1]}".encode("ascii")
    expected_sig = _b64url_encode(
        hmac.new(settings.jwt_secret.encode("utf-8"), signing_input, hashlib.sha256).digest()
    )
    if not hmac.compare_digest(expected_sig, parts[2]):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token signature")
    payload = json.loads(_b64url_decode(parts[1]).decode("utf-8"))
    if int(payload.get("exp", 0)) < int(time.time()):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Token expired")
    return payload


def _fetch_user(db: Session, *, user_id: str | None = None, username: str | None = None) -> CurrentUser | None:
    if user_id:
        where_clause = "u.user_id = :val"
        val = user_id
    elif username:
        where_clause = "u.username = :val"
        val = username
    else:
        return None

    row = (
        db.execute(
            text(
                f"""
                SELECT u.user_id, u.username, u.email, u.full_name,
                       u.role_id, r.role_name, u.linked_entity_type, u.linked_entity_id
                FROM users u
                JOIN roles r ON r.role_id = u.role_id
                WHERE {where_clause} AND u.is_active = TRUE
                LIMIT 1
                """
            ),
            {"val": val},
        )
        .mappings()
        .first()
    )
    return CurrentUser(**dict(row)) if row else None


def get_current_user(
    authorization: str | None = Header(default=None),
    x_username: str | None = Header(default=None, alias="X-Username"),
    db: Session = Depends(get_db),
) -> CurrentUser:
    user: CurrentUser | None = None

    if authorization and authorization.lower().startswith("bearer "):
        token = authorization.split(" ", 1)[1].strip()
        payload = decode_access_token(token)
        user = _fetch_user(db, user_id=str(payload.get("sub", "")))
    elif x_username:
        user = _fetch_user(db, username=x_username.strip())

    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required. Pass Authorization: Bearer <token> or X-Username header.",
        )
    return user


def require_permission(
    resource_name: str,
    action_type: str,
    *,
    agent_name: str = "RBAC Guard",
) -> Callable[..., CurrentUser]:
    def _dependency(
        request: Request,
        user: CurrentUser = Depends(get_current_user),
        db: Session = Depends(get_db),
    ) -> CurrentUser:
        t0 = time.perf_counter()
        endpoint = f"{request.method} {request.url.path}"

        if user.role_name == "SUPER_ADMIN":
            latency = int((time.perf_counter() - t0) * 1000)
            log_audit_event(
                db,
                user_id=user.user_id,
                role_name=user.role_name,
                agent_invoked=agent_name,
                tool_or_api_name=endpoint,
                action_type=action_type,
                resource_type=resource_name,
                permission_result="ALLOWED",
                latency_ms=latency,
                summary_text=f"SUPER_ADMIN granted {action_type} on {resource_name}.",
            )
            return user.model_copy(update={"scope_rule": "ALL", "requires_human_approval": False})

        perm = (
            db.execute(
                text(
                    """
                    SELECT scope_rule, requires_human_approval
                    FROM role_permissions
                    WHERE role_id = :role_id
                      AND resource_name = :resource_name
                      AND action_type = :action_type
                    LIMIT 1
                    """
                ),
                {
                    "role_id": user.role_id,
                    "resource_name": resource_name,
                    "action_type": action_type,
                },
            )
            .mappings()
            .first()
        )
        latency = int((time.perf_counter() - t0) * 1000)

        if not perm:
            log_audit_event(
                db,
                user_id=user.user_id,
                role_name=user.role_name,
                agent_invoked=agent_name,
                tool_or_api_name=endpoint,
                action_type=action_type,
                resource_type=resource_name,
                permission_result="DENIED",
                latency_ms=latency,
                summary_text=f"Blocked {user.role_name} ({user.username}) from {action_type} on {resource_name}.",
            )
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Role '{user.role_name}' does not have {action_type} permission on '{resource_name}'.",
            )

        result_flag = "APPROVAL_REQUIRED" if perm["requires_human_approval"] else "ALLOWED"
        log_audit_event(
            db,
            user_id=user.user_id,
            role_name=user.role_name,
            agent_invoked=agent_name,
            tool_or_api_name=endpoint,
            action_type=action_type,
            resource_type=resource_name,
            permission_result=result_flag,
            latency_ms=latency,
            summary_text=f"Granted {user.role_name} {action_type} on {resource_name} (scope={perm['scope_rule']}).",
        )
        return user.model_copy(
            update={
                "scope_rule": perm["scope_rule"],
                "requires_human_approval": bool(perm["requires_human_approval"]),
            }
        )

    return _dependency
