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


def _find_allergy_conflicts(
    generic_name: str,
    brand_name: str,
    allergies: list[dict[str, object]],
) -> list[dict[str, object]]:
    drug_tokens = f"{generic_name} {brand_name}".lower()
    conflicts: list[dict[str, object]] = []
    for allergy in allergies:
        allergen = str(allergy.get("allergen_name") or "").strip().lower()
        if not allergen:
            continue
        direct_match = allergen in drug_tokens or generic_name.lower() in allergen
        class_match = any(
            cls_name in allergen and any(member in drug_tokens for member in members)
            for cls_name, members in DRUG_CLASS_ALIASES.items()
        )
        if direct_match or class_match:
            conflicts.append(
                {
                    "allergy_id": allergy.get("allergy_id"),
                    "allergen_name": allergy.get("allergen_name"),
                    "severity": allergy.get("severity"),
                    "reaction_notes": allergy.get("reaction_notes"),
                }
            )
    return conflicts


@router.get("/prescriptions")
def get_prescription_queue(
    dispense_status: str | None = Query(default=None, description="Filter e.g. PENDING or DISPENSED"),
    limit: int = Query(default=50, ge=1, le=200),
    user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[dict[str, object]]:
    _ensure_pharmacy_role(
        db,
        user,
        PHARMACY_READ_ROLES,
        "GET /api/v1/pharmacy/prescriptions",
        "READ",
        "prescriptions",
    )
    params: dict[str, object] = {"limit": limit}
    where_sql = ""
    if dispense_status and dispense_status.strip():
        where_sql = "WHERE pr.dispense_status = :st"
        params["st"] = dispense_status.strip().upper()

    rows = (
        db.execute(
            text(
                f"""
                SELECT pr.prescription_id, pr.patient_id, p.uhid, p.full_name AS patient_name,
                       pr.medication_id, m.generic_name, m.brand_name, m.strength,
                       pr.dosage_instructions, pr.frequency, pr.duration_days,
                       pr.dispense_status, pr.prescribed_at
                FROM prescriptions pr
                JOIN patients p ON p.patient_id = pr.patient_id
                JOIN medications_catalog m ON m.medication_id = pr.medication_id
                {where_sql}
                ORDER BY pr.prescribed_at DESC
                LIMIT :limit
                """
            ),
            params,
        )
        .mappings()
        .all()
    )
    return [dict(r) for r in rows]


@router.post("/prescriptions/{prescription_id}/dispense")
def dispense_prescription(
    prescription_id: str,
    user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    endpoint = f"POST /api/v1/pharmacy/prescriptions/{prescription_id}/dispense"
    _ensure_pharmacy_role(
        db,
        user,
        PHARMACY_DISPENSE_ROLES,
        endpoint,
        "WRITE",
        "prescriptions",
    )

    rx = (
        db.execute(
            text(
                """
                SELECT pr.prescription_id, pr.patient_id, pr.medication_id, pr.dispense_status,
                       p.full_name AS patient_name,
                       m.generic_name, m.brand_name, m.strength
                FROM prescriptions pr
                JOIN patients p ON p.patient_id = pr.patient_id
                JOIN medications_catalog m ON m.medication_id = pr.medication_id
                WHERE pr.prescription_id = :rx_id
                LIMIT 1
                """
            ),
            {"rx_id": prescription_id},
        )
        .mappings()
        .first()
    )
    if not rx:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Prescription {prescription_id} not found.",
        )

    if str(rx["dispense_status"]).upper() == "DISPENSED":
        return {
            "prescription_id": prescription_id,
            "dispense_status": "DISPENSED",
            "message": "Prescription was already dispensed.",
        }

    allergy_rows = (
        db.execute(
            text(
                """
                SELECT allergy_id, allergen_name, allergen_type, severity, reaction_notes
                FROM patient_allergies
                WHERE patient_id = :pid
                """
            ),
            {"pid": rx["patient_id"]},
        )
        .mappings()
        .all()
    )
    conflicts = _find_allergy_conflicts(
        str(rx["generic_name"]),
        str(rx["brand_name"]),
        [dict(a) for a in allergy_rows],
    )
    if conflicts:
        log_audit_event(
            db,
            user_id=user.user_id,
            role_name=user.role_name,
            agent_invoked="Pharmacy Agent",
            tool_or_api_name=endpoint,
            action_type="WRITE",
            resource_type="prescriptions",
            resource_id=prescription_id,
            permission_result="DENIED",
            latency_ms=4,
            summary_text=(
                f"Blocked dispensing {rx['generic_name']} for {rx['patient_name']} "
                f"due to documented allergy conflict."
            ),
        )
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={
                "error": "ALLERGY_CONFLICT",
                "message": f"Cannot dispense {rx['generic_name']} ({rx['brand_name']}): patient has a documented allergy.",
                "conflicts": conflicts,
            },
        )

    db.execute(
        text("UPDATE prescriptions SET dispense_status = 'DISPENSED' WHERE prescription_id = :rx_id"),
        {"rx_id": prescription_id},
    )
    db.commit()

    log_audit_event(
        db,
        user_id=user.user_id,
        role_name=user.role_name,
        agent_invoked="Pharmacy Agent",
        tool_or_api_name=endpoint,
        action_type="WRITE",
        resource_type="prescriptions",
        resource_id=prescription_id,
        permission_result="ALLOWED",
        latency_ms=5,
        summary_text=f"Dispensed {rx['generic_name']} ({rx['strength']}) to {rx['patient_name']}.",
    )

    return {
        "prescription_id": prescription_id,
        "patient_id": rx["patient_id"],
        "patient_name": rx["patient_name"],
        "medication": f"{rx['generic_name']} ({rx['brand_name']} {rx['strength']})",
        "dispense_status": "DISPENSED",
        "allergy_check": "PASSED",
    }
