from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.database import get_db
from app.security.audit import log_audit_event
from app.security.rbac import CurrentUser, get_current_user

router = APIRouter(prefix="/api/v1/pharmacy", tags=["Pharmacy & Dispensing"])

PHARMACY_READ_ROLES = {"PHARMACIST", "DOCTOR", "ADMINISTRATOR", "SUPER_ADMIN"}
PHARMACY_DISPENSE_ROLES = {"PHARMACIST", "DOCTOR", "SUPER_ADMIN"}

DRUG_CLASS_ALIASES: dict[str, set[str]] = {
    "penicillin": {"amoxicillin", "ampicillin", "augmentin", "piperacillin", "cloxacillin"},
    "nsaid": {"ibuprofen", "diclofenac", "naproxen", "aspirin", "aceclofenac", "ketorolac"},
    "sulfa": {"sulfamethoxazole", "cotrimoxazole", "sulfasalazine"},
    "cephalosporin": {"ceftriaxone", "cefixime", "cefuroxime", "cephalexin"},
}


def _ensure_pharmacy_role(
    db: Session,
    user: CurrentUser,
    allowed_roles: set[str],
    endpoint: str,
    action_type: str,
    resource: str,
) -> None:
    if user.role_name not in allowed_roles:
        log_audit_event(
            db,
            user_id=user.user_id,
            role_name=user.role_name,
            agent_invoked="Pharmacy Agent",
            tool_or_api_name=endpoint,
            action_type=action_type,
            resource_type=resource,
            permission_result="DENIED",
            latency_ms=1,
            summary_text=f"Blocked {user.role_name} ({user.username}) from pharmacy endpoint {resource}.",
        )
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Role '{user.role_name}' is not authorized for this pharmacy action.",
        )


@router.get("/alerts")
def get_pharmacy_alerts(
    limit: int = Query(default=50, ge=1, le=200),
    user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[dict[str, object]]:
    _ensure_pharmacy_role(
        db,
        user,
        PHARMACY_READ_ROLES,
        "GET /api/v1/pharmacy/alerts",
        "READ",
        "v_pharmacy_alerts",
    )
    log_audit_event(
        db,
        user_id=user.user_id,
        role_name=user.role_name,
        agent_invoked="Pharmacy Agent",
        tool_or_api_name="GET /api/v1/pharmacy/alerts",
        action_type="READ",
        resource_type="v_pharmacy_alerts",
        permission_result="ALLOWED",
        latency_ms=3,
        summary_text=f"Fetched pharmacy stock and expiry alerts for {user.role_name}.",
    )
    rows = (
        db.execute(text("SELECT * FROM v_pharmacy_alerts LIMIT :limit"), {"limit": limit})
        .mappings()
        .all()
    )
    return [dict(r) for r in rows]


@router.get("/medications")
def search_medications(
    q: str | None = Query(default=None, description="Search by generic or brand name"),
    limit: int = Query(default=40, ge=1, le=100),
    user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[dict[str, object]]:
    _ensure_pharmacy_role(
        db,
        user,
        PHARMACY_READ_ROLES,
        "GET /api/v1/pharmacy/medications",
        "READ",
        "medications_catalog",
    )
    params: dict[str, object] = {"limit": limit}
    where_sql = ""
    if q and q.strip():
        where_sql = "WHERE generic_name ILIKE :q OR brand_name ILIKE :q"
        params["q"] = f"%{q.strip()}%"

    rows = (
        db.execute(
            text(f"SELECT * FROM medications_catalog {where_sql} ORDER BY generic_name ASC LIMIT :limit"),
            params,
        )
        .mappings()
        .all()
    )
    return [dict(r) for r in rows]
