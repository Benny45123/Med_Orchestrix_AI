from datetime import date, datetime, timedelta, timezone
import json
import uuid
from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.database import get_db
from app.security.audit import log_audit_event
from app.security.rbac import CurrentUser, get_current_user

router = APIRouter(prefix="/api/v1/inventory", tags=["Hospital Inventory & Procurement"])

INVENTORY_READ_ROLES = {"INVENTORY_MANAGER", "PHARMACIST", "ADMINISTRATOR", "SUPER_ADMIN"}
INVENTORY_WRITE_ROLES = {"INVENTORY_MANAGER", "ADMINISTRATOR", "SUPER_ADMIN"}
PO_APPROVAL_THRESHOLD_INR = 50000.0


class PurchaseOrderCreate(BaseModel):
    supplier_id: str = Field(..., min_length=3, max_length=16)
    order_category: str = Field(default="CONSUMABLES")
    item_summary: str = Field(..., min_length=3, max_length=220)
    total_amount_inr: float = Field(..., gt=0)
    expected_delivery_days: int = Field(default=5, ge=1, le=60)
    rationale: str = Field(default="Restocking low-inventory hospital supplies.")


def _ensure_inventory_role(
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
            agent_invoked="Inventory Agent",
            tool_or_api_name=endpoint,
            action_type=action_type,
            resource_type=resource,
            permission_result="DENIED",
            latency_ms=1,
            summary_text=f"Blocked {user.role_name} ({user.username}) from inventory endpoint {resource}.",
        )
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Role '{user.role_name}' is not authorized for this inventory action.",
        )


@router.get("/alerts")
def get_inventory_alerts(
    limit: int = Query(default=50, ge=1, le=200),
    user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[dict[str, object]]:
    _ensure_inventory_role(db, user, INVENTORY_READ_ROLES, "GET /api/v1/inventory/alerts", "READ", "v_inventory_alerts")
    log_audit_event(
        db,
        user_id=user.user_id,
        role_name=user.role_name,
        agent_invoked="Inventory Agent",
        tool_or_api_name="GET /api/v1/inventory/alerts",
        action_type="READ",
        resource_type="v_inventory_alerts",
        permission_result="ALLOWED",
        latency_ms=3,
        summary_text=f"Fetched hospital inventory alerts for {user.role_name}.",
    )
    rows = db.execute(text("SELECT * FROM v_inventory_alerts LIMIT :limit"), {"limit": limit}).mappings().all()
    return [dict(r) for r in rows]


@router.get("/items")
def list_inventory_items(
    q: str | None = Query(default=None),
    category: str | None = Query(default=None),
    limit: int = Query(default=80, ge=1, le=200),
    user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[dict[str, object]]:
    _ensure_inventory_role(db, user, INVENTORY_READ_ROLES, "GET /api/v1/inventory/items", "READ", "hospital_inventory")
    filters: list[str] = []
    params: dict[str, object] = {"limit": limit}
    if q and q.strip():
        filters.append("(hi.item_name ILIKE :q OR hi.item_code ILIKE :q)")
        params["q"] = f"%{q.strip()}%"
    if category and category.strip():
        filters.append("hi.category = :cat")
        params["cat"] = category.strip().upper()
    where_sql = f"WHERE {' AND '.join(filters)}" if filters else ""
    rows = (
        db.execute(
            text(
                f"""
                SELECT hi.item_id, hi.item_code, hi.item_name, hi.category, hi.batch_number,
                       hi.unit_of_measure, hi.quantity_on_hand, hi.reorder_level,
                       hi.unit_cost_inr, hi.expiry_date, hi.stock_status,
                       s.supplier_id, s.supplier_name, s.avg_lead_time_days
                FROM hospital_inventory hi
                JOIN suppliers s ON s.supplier_id = hi.supplier_id
                {where_sql}
                ORDER BY hi.quantity_on_hand ASC
                LIMIT :limit
                """
            ),
            params,
        )
        .mappings()
        .all()
    )
    return [dict(r) for r in rows]


@router.get("/suppliers")
def list_suppliers(
    user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[dict[str, object]]:
    _ensure_inventory_role(db, user, INVENTORY_READ_ROLES, "GET /api/v1/inventory/suppliers", "READ", "suppliers")
    rows = db.execute(text("SELECT * FROM suppliers ORDER BY reliability_score DESC")).mappings().all()
    return [dict(r) for r in rows]


@router.get("/purchase-orders")
def list_purchase_orders(
    po_status: str | None = Query(default=None, alias="status"),
    limit: int = Query(default=40, ge=1, le=200),
    user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[dict[str, object]]:
    _ensure_inventory_role(db, user, INVENTORY_READ_ROLES, "GET /api/v1/inventory/purchase-orders", "READ", "purchase_orders")
    params: dict[str, object] = {"limit": limit}
    where_sql = ""
    if po_status and po_status.strip():
        where_sql = "WHERE po.status = :st"
        params["st"] = po_status.strip().upper()
    rows = (
        db.execute(
            text(
                f"""
                SELECT po.po_id, po.po_number, po.supplier_id, s.supplier_name,
                       po.order_category, po.item_summary, po.total_amount_inr,
                       po.status, po.ordered_at, po.expected_delivery
                FROM purchase_orders po
                JOIN suppliers s ON s.supplier_id = po.supplier_id
                {where_sql}
                ORDER BY po.ordered_at DESC
                LIMIT :limit
                """
            ),
            params,
        )
        .mappings()
        .all()
    )
    return [dict(r) for r in rows]


@router.post("/purchase-orders", status_code=status.HTTP_201_CREATED)
def create_purchase_order(
    payload: PurchaseOrderCreate,
    user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    endpoint = "POST /api/v1/inventory/purchase-orders"
    _ensure_inventory_role(db, user, INVENTORY_WRITE_ROLES, endpoint, "CREATE", "purchase_orders")

    valid_categories = {"PHARMA", "CONSUMABLES", "LAB_REAGENTS", "EQUIPMENT"}
    category = payload.order_category.strip().upper()
    if category not in valid_categories:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"order_category must be one of {sorted(valid_categories)}.",
        )

    supplier = (
        db.execute(
            text("SELECT supplier_id, supplier_name FROM suppliers WHERE supplier_id = :sid LIMIT 1"),
            {"sid": payload.supplier_id.strip()},
        )
        .mappings()
        .first()
    )
    if not supplier:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Supplier '{payload.supplier_id}' not found.")

    staff_id = user.linked_entity_id if user.linked_entity_type == "STAFF" and user.linked_entity_id else None
    if not staff_id:
        fallback = db.execute(text("SELECT staff_id FROM staff LIMIT 1")).mappings().first()
        staff_id = str(fallback["staff_id"]) if fallback else "STF-001"

    po_id = f"PO-{uuid.uuid4().hex[:8].upper()}"
    po_number = f"MED-PO-{datetime.now(timezone.utc).strftime('%Y%m%d')}-{uuid.uuid4().hex[:4].upper()}"
    needs_hitl = payload.total_amount_inr > PO_APPROVAL_THRESHOLD_INR
    po_status = "PENDING_APPROVAL" if needs_hitl else "APPROVED"
    now = datetime.now(timezone.utc)
    expected_delivery = date.today() + timedelta(days=payload.expected_delivery_days)

    db.execute(
        text(
            """
            INSERT INTO purchase_orders (
                po_id, po_number, supplier_id, requested_by_staff_id, order_category,
                item_summary, total_amount_inr, status, ordered_at, expected_delivery
            ) VALUES (
                :po_id, :po_number, :supplier_id, :staff_id, :order_category,
                :item_summary, :total_amount_inr, :status, :ordered_at, :expected_delivery
            )
            """
        ),
        {
            "po_id": po_id,
            "po_number": po_number,
            "supplier_id": supplier["supplier_id"],
            "staff_id": staff_id,
            "order_category": category,
            "item_summary": payload.item_summary.strip(),
            "total_amount_inr": round(payload.total_amount_inr, 2),
            "status": po_status,
            "ordered_at": now,
            "expected_delivery": expected_delivery,
        },
    )

    approval_id: str | None = None
    if needs_hitl:
        admin_role = (
            db.execute(text("SELECT role_id FROM roles WHERE role_name = 'ADMINISTRATOR' LIMIT 1"))
            .mappings()
            .first()
        )
        approver_role_id = str(admin_role["role_id"]) if admin_role else "ROLE-03"
        approval_id = f"APR-{uuid.uuid4().hex[:8].upper()}"
        db.execute(
            text(
                """
                INSERT INTO approval_requests (
                    approval_id, agent_name, requested_by_user_id, approver_role_id,
                    action_type, target_entity_type, target_entity_id, rationale,
                    proposed_payload_json, status, created_at
                ) VALUES (
                    :approval_id, 'Inventory Agent', :user_id, :approver_role_id,
                    'PURCHASE_ORDER_APPROVAL', 'purchase_orders', :po_id, :rationale,
                    :payload_json, 'PENDING', :created_at
                )
                """
            ),
            {
                "approval_id": approval_id,
                "user_id": user.user_id,
                "approver_role_id": approver_role_id,
                "po_id": po_id,
                "rationale": f"{payload.rationale} (Amount INR {payload.total_amount_inr:,.2f} exceeds INR 50,000 SOP-INV-007 threshold)",
                "payload_json": json.dumps(
                    {
                        "po_id": po_id,
                        "po_number": po_number,
                        "supplier_name": supplier["supplier_name"],
                        "total_amount_inr": round(payload.total_amount_inr, 2),
                        "item_summary": payload.item_summary.strip(),
                    }
                ),
                "created_at": now,
            },
        )

    db.commit()

    log_audit_event(
        db,
        user_id=user.user_id,
        role_name=user.role_name,
        agent_invoked="Inventory Agent",
        tool_or_api_name=endpoint,
        action_type="CREATE",
        resource_type="purchase_orders",
        resource_id=po_id,
        permission_result="APPROVAL_REQUIRED" if needs_hitl else "ALLOWED",
        latency_ms=6,
        summary_text=(
            f"Queued PO {po_number} (INR {payload.total_amount_inr:,.2f}) for HITL admin approval."
            if needs_hitl
            else f"Created approved PO {po_number} (INR {payload.total_amount_inr:,.2f})."
        ),
    )

    return {
        "po_id": po_id,
        "po_number": po_number,
        "supplier_name": supplier["supplier_name"],
        "total_amount_inr": round(payload.total_amount_inr, 2),
        "status": po_status,
        "requires_human_approval": needs_hitl,
        "approval_id": approval_id,
        "expected_delivery": str(expected_delivery),
    }
