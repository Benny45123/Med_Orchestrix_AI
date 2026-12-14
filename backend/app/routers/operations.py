from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.database import get_db
from app.security.audit import log_audit_event
from app.security.rbac import CurrentUser, get_current_user, require_permission

router = APIRouter(prefix="/api/v1/operations", tags=["Hospital Operations & Capacity"])

OPS_ROLES = {"ADMINISTRATOR", "DOCTOR", "NURSE", "SUPER_ADMIN"}


def _ensure_ops_role(db: Session, user: CurrentUser, endpoint: str, resource: str) -> None:
    if user.role_name not in OPS_ROLES:
        log_audit_event(
            db,
            user_id=user.user_id,
            role_name=user.role_name,
            agent_invoked="Operations Agent",
            tool_or_api_name=endpoint,
            action_type="READ",
            resource_type=resource,
            permission_result="DENIED",
            latency_ms=1,
            summary_text=f"Blocked {user.role_name} ({user.username}) from operations endpoint {resource}.",
        )
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Role '{user.role_name}' is not authorized for hospital operations data.",
        )


@router.get("/bed-occupancy")
def get_bed_occupancy(
    user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[dict[str, object]]:
    _ensure_ops_role(db, user, "GET /api/v1/operations/bed-occupancy", "v_bed_occupancy_by_ward")
    log_audit_event(
        db,
        user_id=user.user_id,
        role_name=user.role_name,
        agent_invoked="Operations Agent",
        tool_or_api_name="GET /api/v1/operations/bed-occupancy",
        action_type="READ",
        resource_type="v_bed_occupancy_by_ward",
        permission_result="ALLOWED",
        latency_ms=3,
        summary_text=f"Fetched ward bed occupancy for {user.role_name}.",
    )
    rows = db.execute(text("SELECT * FROM v_bed_occupancy_by_ward")).mappings().all()
    return [dict(r) for r in rows]


@router.get("/lab-backlog")
def get_lab_backlog(
    priority: str | None = Query(default=None, description="Filter by STAT, URGENT, or ROUTINE"),
    limit: int = Query(default=50, ge=1, le=200),
    user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[dict[str, object]]:
    _ensure_ops_role(db, user, "GET /api/v1/operations/lab-backlog", "v_lab_backlog")
    log_audit_event(
        db,
        user_id=user.user_id,
        role_name=user.role_name,
        agent_invoked="Operations Agent",
        tool_or_api_name="GET /api/v1/operations/lab-backlog",
        action_type="READ",
        resource_type="v_lab_backlog",
        permission_result="ALLOWED",
        latency_ms=3,
        summary_text=f"Fetched live lab backlog for {user.role_name}.",
    )
    sql = "SELECT * FROM v_lab_backlog"
    params: dict[str, object] = {"limit": limit}
    if priority:
        sql += " WHERE priority = :prio"
        params["prio"] = priority.upper()
    sql += " LIMIT :limit"
    rows = db.execute(text(sql), params).mappings().all()
    return [dict(r) for r in rows]


@router.get("/department-kpis")
def get_department_kpis(
    _user: CurrentUser = Depends(require_permission("v_department_kpis", "READ", agent_name="Operations Agent")),
    db: Session = Depends(get_db),
) -> list[dict[str, object]]:
    rows = db.execute(text("SELECT * FROM v_department_kpis")).mappings().all()
    return [dict(r) for r in rows]


@router.get("/active-inpatients")
def get_active_inpatients(
    ward_name: str | None = Query(default=None),
    admission_status: str | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[dict[str, object]]:
    _ensure_ops_role(db, user, "GET /api/v1/operations/active-inpatients", "v_active_inpatients")
    filters = []
    params: dict[str, object] = {"limit": limit}
    if ward_name:
        filters.append("ward_name ILIKE :wname")
        params["wname"] = f"%{ward_name.strip()}%"
    if admission_status:
        filters.append("admission_status = :astat")
        params["astat"] = admission_status.upper()

    where_sql = f"WHERE {' AND '.join(filters)}" if filters else ""
    rows = (
        db.execute(text(f"SELECT * FROM v_active_inpatients {where_sql} LIMIT :limit"), params)
        .mappings()
        .all()
    )
    return [dict(r) for r in rows]


@router.get("/nursing-tasks")
def get_nursing_tasks(
    status_filter: str | None = Query(default=None, alias="status", description="PENDING, OVERDUE, IN_PROGRESS, COMPLETED"),
    limit: int = Query(default=40, ge=1, le=200),
    user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[dict[str, object]]:
    _ensure_ops_role(db, user, "GET /api/v1/operations/nursing-tasks", "nursing_tasks")
    params: dict[str, object] = {"limit": limit}
    where_sql = ""
    if status_filter:
        where_sql = "WHERE nt.status = :st"
        params["st"] = status_filter.upper()

    rows = (
        db.execute(
            text(
                f"""
                SELECT nt.task_id, nt.task_category, nt.task_description, nt.priority,
                       nt.due_at, nt.status,
                       p.patient_id, p.full_name AS patient_name,
                       w.ward_name, b.bed_code,
                       s.full_name AS assigned_nurse
                FROM nursing_tasks nt
                JOIN admissions a ON a.admission_id = nt.admission_id
                JOIN patients p ON p.patient_id = nt.patient_id
                JOIN wards w ON w.ward_id = a.ward_id
                JOIN beds b ON b.bed_id = a.bed_id
                JOIN staff s ON s.staff_id = nt.assigned_nurse_id
                {where_sql}
                ORDER BY
                    CASE nt.status WHEN 'OVERDUE' THEN 1 WHEN 'PENDING' THEN 2 WHEN 'IN_PROGRESS' THEN 3 ELSE 4 END,
                    nt.due_at ASC
                LIMIT :limit
                """
            ),
            params,
        )
        .mappings()
        .all()
    )
    return [dict(r) for r in rows]


@router.get("/root-cause-summary")
def get_operations_root_cause_summary(
    _user: CurrentUser = Depends(require_permission("v_bed_occupancy_by_ward", "READ", agent_name="Operations Agent")),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    """Cross-system root-cause snapshot combining ICU congestion, discharge holds, lab backlog, and nursing load."""
    high_occ_wards = (
        db.execute(
            text(
                """
                SELECT ward_id, ward_name, ward_type, occupied_beds, total_beds, occupancy_pct
                FROM v_bed_occupancy_by_ward
                WHERE occupancy_pct >= 80.0
                ORDER BY occupancy_pct DESC
                """
            )
        )
        .mappings()
        .all()
    )

    discharge_pending = db.execute(
        text("SELECT COUNT(*) FROM admissions WHERE status = 'DISCHARGE_PENDING'")
    ).scalar_one()

    lab_stats = (
        db.execute(
            text(
                """
                SELECT
                    COUNT(*) AS total_open,
                    COUNT(*) FILTER (WHERE priority = 'STAT') AS stat_open,
                    COUNT(*) FILTER (WHERE priority = 'URGENT') AS urgent_open
                FROM v_lab_backlog
                """
            )
        )
        .mappings()
        .one()
    )

    overdue_nursing = db.execute(
        text("SELECT COUNT(*) FROM nursing_tasks WHERE status = 'OVERDUE'")
    ).scalar_one()

    pending_approvals = db.execute(
        text("SELECT COUNT(*) FROM approval_requests WHERE status = 'PENDING'")
    ).scalar_one()

    return {
        "congested_wards": [dict(w) for w in high_occ_wards],
        "discharge_pending_patients": int(discharge_pending),
        "lab_backlog": {
            "total_open": int(lab_stats["total_open"]),
            "stat_open": int(lab_stats["stat_open"]),
            "urgent_open": int(lab_stats["urgent_open"]),
        },
        "overdue_nursing_tasks": int(overdue_nursing),
        "pending_human_approvals": int(pending_approvals),
        "recommended_actions": [
            "Prioritize lab clearance for DISCHARGE_PENDING patients to unlock ICU step-down beds (SOP-ICU-002).",
            "Authorize afternoon lab technician overtime shift to clear STAT/URGENT backlog (SOP-LAB-003).",
        ],
    }
