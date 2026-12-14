from datetime import date, datetime, time, timezone
import uuid
from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.database import get_db
from app.security.audit import log_audit_event
from app.security.rbac import CurrentUser, get_current_user, require_permission

router = APIRouter(prefix="/api/v1/clinical", tags=["Clinical & Appointments"])


class AppointmentCreate(BaseModel):
    patient_id: str
    doctor_id: str
    department_id: str
    appointment_date: date
    slot_time: time
    appointment_type: str = "NEW_CONSULT"
    booking_channel: str = "AI_ASSISTANT"
    reason_for_visit: str


@router.get("/patients")
def search_patients(
    q: str | None = Query(default=None, description="Search by patient name, UHID, or city"),
    limit: int = Query(default=20, ge=1, le=100),
    user: CurrentUser = Depends(require_permission("patients", "READ", agent_name="Clinical Agent")),
    db: Session = Depends(get_db),
) -> list[dict[str, object]]:
    params: dict[str, object] = {"limit": limit}
    filters = []

    if user.scope_rule == "SELF_ONLY":
        filters.append("patient_id = :self_pid")
        params["self_pid"] = user.linked_entity_id
    elif q:
        filters.append("(full_name ILIKE :q OR uhid ILIKE :q OR city ILIKE :q)")
        params["q"] = f"%{q.strip()}%"

    where_sql = f"WHERE {' AND '.join(filters)}" if filters else ""
    rows = (
        db.execute(
            text(
                f"""
                SELECT patient_id, uhid, abha_id, full_name, gender, date_of_birth,
                       blood_group, phone, city, state, insurance_provider
                FROM patients
                {where_sql}
                ORDER BY registered_at DESC
                LIMIT :limit
                """
            ),
            params,
        )
        .mappings()
        .all()
    )
    return [dict(r) for r in rows]


@router.get("/patients/{patient_id}/360")
def get_patient_360(
    patient_id: str,
    user: CurrentUser = Depends(require_permission("patients", "READ", agent_name="Clinical Agent")),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    if user.scope_rule == "SELF_ONLY" and user.linked_entity_id != patient_id:
        log_audit_event(
            db,
            user_id=user.user_id,
            role_name=user.role_name,
            agent_invoked="Clinical Agent",
            tool_or_api_name=f"GET /api/v1/clinical/patients/{patient_id}/360",
            action_type="READ",
            resource_type="patients",
            resource_id=patient_id,
            permission_result="DENIED",
            latency_ms=1,
            summary_text=f"Blocked PATIENT {user.username} from accessing another patient ({patient_id}).",
        )
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Patients can only view their own clinical records.",
        )

    patient = (
        db.execute(
            text("SELECT * FROM patients WHERE patient_id = :pid LIMIT 1"),
            {"pid": patient_id},
        )
        .mappings()
        .first()
    )
    if not patient:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Patient {patient_id} not found")

    allergies = (
        db.execute(
            text(
                """
                SELECT allergy_id, allergen_name, allergen_type, severity, reaction_notes, recorded_date
                FROM patient_allergies
                WHERE patient_id = :pid
                ORDER BY recorded_date DESC
                """
            ),
            {"pid": patient_id},
        )
        .mappings()
        .all()
    )

    encounters = (
        db.execute(
            text(
                """
                SELECT e.encounter_id, e.encounter_type, e.triage_level, e.chief_complaint,
                       e.status, e.encounter_start, e.encounter_end,
                       d.department_name, doc.full_name AS doctor_name
                FROM encounters e
                JOIN departments d ON d.department_id = e.department_id
                JOIN doctors doc ON doc.doctor_id = e.doctor_id
                WHERE e.patient_id = :pid
                ORDER BY e.encounter_start DESC
                LIMIT 5
                """
            ),
            {"pid": patient_id},
        )
        .mappings()
        .all()
    )

    vitals = (
        db.execute(
            text(
                """
                SELECT vital_id, recorded_at, bp_systolic, bp_diastolic,
                       heart_rate_bpm, resp_rate_rpm, temperature_c, spo2_pct, bmi
                FROM vitals
                WHERE patient_id = :pid
                ORDER BY recorded_at DESC
                LIMIT 3
                """
            ),
            {"pid": patient_id},
        )
        .mappings()
        .all()
    )

    diagnoses = (
        db.execute(
            text(
                """
                SELECT diagnosis_id, icd10_code, diagnosis_name, diagnosis_type, severity, diagnosed_at
                FROM diagnoses
                WHERE patient_id = :pid
                ORDER BY diagnosed_at DESC
                LIMIT 10
                """
            ),
            {"pid": patient_id},
        )
        .mappings()
        .all()
    )

    prescriptions = (
        db.execute(
            text(
                """
                SELECT pr.prescription_id, m.generic_name, m.brand_name, m.strength,
                       pr.dosage_instructions, pr.frequency, pr.duration_days,
                       pr.dispense_status, pr.prescribed_at
                FROM prescriptions pr
                JOIN medications_catalog m ON m.medication_id = pr.medication_id
                WHERE pr.patient_id = :pid
                ORDER BY pr.prescribed_at DESC
                LIMIT 10
                """
            ),
            {"pid": patient_id},
        )
        .mappings()
        .all()
    )

    lab_results = (
        db.execute(
            text(
                """
                SELECT lr.lab_result_id, lt.test_name, lt.loinc_code, lr.result_value,
                       lr.unit, lt.ref_range_min, lt.ref_range_max, lr.abnormal_flag, lr.reported_at
                FROM lab_results lr
                JOIN lab_tests_catalog lt ON lt.lab_test_id = lr.lab_test_id
                WHERE lr.patient_id = :pid
                ORDER BY lr.reported_at DESC
                LIMIT 10
                """
            ),
            {"pid": patient_id},
        )
        .mappings()
        .all()
    )

    notes: list[dict[str, object]] = []
    if user.role_name in ("DOCTOR", "NURSE", "SUPER_ADMIN"):
        note_rows = (
            db.execute(
                text(
                    """
                    SELECT note_id, author_type, note_type, note_text, created_at
                    FROM clinical_notes
                    WHERE patient_id = :pid
                    ORDER BY created_at DESC
                    LIMIT 5
                    """
                ),
                {"pid": patient_id},
            )
            .mappings()
            .all()
        )
        notes = [dict(r) for r in note_rows]

    return {
        "demographics": dict(patient),
        "allergies": [dict(r) for r in allergies],
        "recent_encounters": [dict(r) for r in encounters],
        "latest_vitals": [dict(r) for r in vitals],
        "diagnoses": [dict(r) for r in diagnoses],
        "prescriptions": [dict(r) for r in prescriptions],
        "recent_lab_results": [dict(r) for r in lab_results],
        "clinical_notes": notes,
    }


@router.get("/doctors")
def list_doctors(
    department_id: str | None = Query(default=None),
    _user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[dict[str, object]]:
    sql = """
        SELECT doc.doctor_id, doc.full_name, doc.specialization, doc.qualification,
               doc.experience_years, doc.consultation_fee_inr, doc.is_available,
               d.department_id, d.department_name
        FROM doctors doc
        JOIN departments d ON d.department_id = doc.department_id
    """
    params: dict[str, object] = {}
    if department_id:
        sql += " WHERE doc.department_id = :dept_id"
        params["dept_id"] = department_id
    sql += " ORDER BY d.department_name, doc.full_name"
    rows = db.execute(text(sql), params).mappings().all()
    return [dict(r) for r in rows]


@router.get("/appointments")
def list_appointments(
    appointment_date: date | None = Query(default=None),
    status_filter: str | None = Query(default=None, alias="status"),
    limit: int = Query(default=30, ge=1, le=100),
    user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[dict[str, object]]:
    filters = []
    params: dict[str, object] = {"limit": limit}

    if user.role_name == "PATIENT":
        filters.append("a.patient_id = :self_pid")
        params["self_pid"] = user.linked_entity_id
    elif user.role_name == "DOCTOR" and user.linked_entity_id:
        filters.append("a.doctor_id = :self_did")
        params["self_did"] = user.linked_entity_id

    if appointment_date:
        filters.append("a.appointment_date = :adate")
        params["adate"] = appointment_date
    if status_filter:
        filters.append("a.status = :astatus")
        params["astatus"] = status_filter.upper()

    where_sql = f"WHERE {' AND '.join(filters)}" if filters else ""
    rows = (
        db.execute(
            text(
                f"""
                SELECT a.appointment_id, a.appointment_date, a.slot_time, a.appointment_type,
                       a.status, a.booking_channel, a.reason_for_visit,
                       p.patient_id, p.full_name AS patient_name,
                       doc.doctor_id, doc.full_name AS doctor_name,
                       d.department_name
                FROM appointments a
                JOIN patients p ON p.patient_id = a.patient_id
                JOIN doctors doc ON doc.doctor_id = a.doctor_id
                JOIN departments d ON d.department_id = a.department_id
                {where_sql}
                ORDER BY a.appointment_date DESC, a.slot_time ASC
                LIMIT :limit
                """
            ),
            params,
        )
        .mappings()
        .all()
    )
    return [dict(r) for r in rows]


@router.post("/appointments", status_code=status.HTTP_201_CREATED)
def book_appointment(
    payload: AppointmentCreate,
    user: CurrentUser = Depends(require_permission("appointments", "CREATE", agent_name="Appointment Agent")),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    if user.scope_rule == "SELF_ONLY" and user.linked_entity_id != payload.patient_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Patients can only book appointments for themselves.",
        )

    appt_id = f"APT-{uuid.uuid4().hex[:8].upper()}"
    db.execute(
        text(
            """
            INSERT INTO appointments (
                appointment_id, patient_id, doctor_id, department_id,
                appointment_date, slot_time, appointment_type, status,
                booking_channel, reason_for_visit, created_at
            ) VALUES (
                :appointment_id, :patient_id, :doctor_id, :department_id,
                :appointment_date, :slot_time, :appointment_type, 'SCHEDULED',
                :booking_channel, :reason_for_visit, :created_at
            )
            """
        ),
        {
            "appointment_id": appt_id,
            "patient_id": payload.patient_id,
            "doctor_id": payload.doctor_id,
            "department_id": payload.department_id,
            "appointment_date": payload.appointment_date,
            "slot_time": payload.slot_time,
            "appointment_type": payload.appointment_type.upper(),
            "booking_channel": payload.booking_channel.upper(),
            "reason_for_visit": payload.reason_for_visit[:200],
            "created_at": datetime.now(timezone.utc),
        },
    )
    db.commit()
    return {"appointment_id": appt_id, "status": "SCHEDULED", "booked_by": user.username}
