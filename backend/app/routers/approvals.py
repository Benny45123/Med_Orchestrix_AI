from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.database import get_db
from app.security.audit import log_audit_event
from app.security.rbac import CurrentUser, get_current_user

router = APIRouter(prefix="/api/v1", tags=["Human-in-the-Loop Approvals & Billing"])

APPROVAL_VIEW_ROLES = {"ADMINISTRATOR", "DOCTOR", "INVENTORY_MANAGER", "PHARMACIST", "SUPER_ADMIN"}
APPROVAL_DECIDE_ROLES = {"ADMINISTRATOR", "DOCTOR", "SUPER_ADMIN"}
BILLING_ALL_ROLES = {"ADMINISTRATOR", "RECEPTIONIST", "SUPER_ADMIN"}


class ApprovalDecisionRequest(BaseModel):
    decision: str = Field(..., description="APPROVED or REJECTED")
    comment: str | None = Field(default=None, max_length=200)


@router.get("/approvals")
def list_approvals(
    status_filter: str | None = Query(default=None, alias="status", description="PENDING, APPROVED, REJECTED"),
    limit: int = Query(default=40, ge=1, le=200),
    user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[dict[str, object]]:
    if user.role_name not in APPROVAL_VIEW_ROLES:
        log_audit_event(
            db,
            user_id=user.user_id,
            role_name=user.role_name,
            agent_invoked="Governance Agent",
            tool_or_api_name="GET /api/v1/approvals",
            action_type="READ",
            resource_type="approval_requests",
            permission_result="DENIED",
            latency_ms=1,
            summary_text=f"Blocked {user.role_name} from viewing HITL approval queue.",
        )
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Role '{user.role_name}' cannot access the HITL approval queue.",
        )

    params: dict[str, object] = {"limit": limit}
    where_sql = ""
    if status_filter and status_filter.strip():
        where_sql = "WHERE ar.status = :st"
        params["st"] = status_filter.strip().upper()

    rows = (
        db.execute(
            text(
                f"""
                SELECT ar.approval_id, ar.agent_name, ar.action_type,
                       ar.target_entity_type, ar.target_entity_id, ar.rationale,
                       ar.proposed_payload_json, ar.status, ar.created_at, ar.decided_at,
                       u.full_name AS requested_by, r.role_name AS required_approver_role
                FROM approval_requests ar
                JOIN users u ON u.user_id = ar.requested_by_user_id
                JOIN roles r ON r.role_id = ar.approver_role_id
                {where_sql}
                ORDER BY CASE ar.status WHEN 'PENDING' THEN 1 ELSE 2 END, ar.created_at DESC
                LIMIT :limit
                """
            ),
            params,
        )
        .mappings()
        .all()
    )
    return [dict(r) for r in rows]


@router.post("/approvals/{approval_id}/decision")
def decide_approval(
    approval_id: str,
    payload: ApprovalDecisionRequest,
    user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    endpoint = f"POST /api/v1/approvals/{approval_id}/decision"
    if user.role_name not in APPROVAL_DECIDE_ROLES:
        log_audit_event(
            db,
            user_id=user.user_id,
            role_name=user.role_name,
            agent_invoked="Governance Agent",
            tool_or_api_name=endpoint,
            action_type="APPROVE",
            resource_type="approval_requests",
            resource_id=approval_id,
            permission_result="DENIED",
            latency_ms=1,
            summary_text=f"Blocked {user.role_name} from deciding approval {approval_id}.",
        )
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only Administrators, Doctors, or Super Admins can approve or reject HITL requests.",
        )

    decision = payload.decision.strip().upper()
    if decision not in {"APPROVED", "REJECTED"}:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="decision must be APPROVED or REJECTED.")

    req = (
        db.execute(
            text("SELECT * FROM approval_requests WHERE approval_id = :aid LIMIT 1"),
            {"aid": approval_id},
        )
        .mappings()
        .first()
    )
    if not req:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Approval '{approval_id}' not found.")

    now = datetime.now(timezone.utc)
    db.execute(
        text(
            """
            UPDATE approval_requests
            SET status = :st, decided_at = :now, decided_by_user_id = :uid
            WHERE approval_id = :aid
            """
        ),
        {"st": decision, "now": now, "uid": user.user_id, "aid": approval_id},
    )

    if req["target_entity_type"] == "purchase_orders" and decision == "APPROVED":
        db.execute(
            text("UPDATE purchase_orders SET status = 'APPROVED' WHERE po_id = :po_id"),
            {"po_id": req["target_entity_id"]},
        )

    db.commit()

    note = f" Note: {payload.comment}" if payload.comment else ""
    log_audit_event(
        db,
        user_id=user.user_id,
        role_name=user.role_name,
        agent_invoked="Governance Agent",
        tool_or_api_name=endpoint,
        action_type="APPROVE",
        resource_type="approval_requests",
        resource_id=approval_id,
        permission_result="ALLOWED",
        latency_ms=4,
        summary_text=f"{user.role_name} marked {approval_id} ({req['action_type']}) as {decision}.{note}",
    )
    return {
        "approval_id": approval_id,
        "status": decision,
        "decided_by": user.full_name,
        "decided_at": now.isoformat(),
        "target_entity_type": req["target_entity_type"],
        "target_entity_id": req["target_entity_id"],
    }


@router.get("/billing/invoices")
def list_billing_invoices(
    payment_status: str | None = Query(default=None),
    limit: int = Query(default=40, ge=1, le=200),
    user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[dict[str, object]]:
    params: dict[str, object] = {"limit": limit}
    filters: list[str] = []

    if user.role_name == "PATIENT":
        filters.append("bi.patient_id = :self_pid")
        params["self_pid"] = user.linked_entity_id
    elif user.role_name not in BILLING_ALL_ROLES:
        log_audit_event(
            db,
            user_id=user.user_id,
            role_name=user.role_name,
            agent_invoked="Billing Agent",
            tool_or_api_name="GET /api/v1/billing/invoices",
            action_type="READ",
            resource_type="billing_invoices",
            permission_result="DENIED",
            latency_ms=1,
            summary_text=f"Blocked {user.role_name} from hospital billing invoices.",
        )
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Role '{user.role_name}' is not authorized to view billing invoices.",
        )

    if payment_status and payment_status.strip():
        filters.append("bi.payment_status = :pst")
        params["pst"] = payment_status.strip().upper()

    where_sql = f"WHERE {' AND '.join(filters)}" if filters else ""
    rows = (
        db.execute(
            text(
                f"""
                SELECT bi.invoice_id, bi.invoice_number, bi.patient_id, p.full_name AS patient_name,
                       bi.total_amount_inr, bi.insurance_covered_inr, bi.patient_payable_inr,
                       bi.payer_name, bi.payment_status, bi.issued_at
                FROM billing_invoices bi
                JOIN patients p ON p.patient_id = bi.patient_id
                {where_sql}
                ORDER BY bi.issued_at DESC
                LIMIT :limit
                """
            ),
            params,
        )
        .mappings()
        .all()
    )
    return [dict(r) for r in rows]
