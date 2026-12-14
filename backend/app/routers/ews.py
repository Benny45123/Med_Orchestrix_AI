from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.database import get_db
from app.security.rbac import CurrentUser, require_permission
from app.services.ews import compute_ews, compute_ews_trend

router = APIRouter(prefix="/api/v1/clinical", tags=["Clinical Decision Support (EWS)"])


def _ensure_clinician(user: CurrentUser) -> None:
    if user.role_name not in ("DOCTOR", "NURSE", "SUPER_ADMIN"):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Early Warning Score triage views are restricted to Doctors, Nurses, and Super Admins.",
        )


@router.get("/inpatients/ews-ranking")
def get_inpatient_ews_ranking(
    ward_id: str | None = Query(default=None),
    min_score: int = Query(default=0, ge=0, le=15),
    limit: int = Query(default=30, ge=1, le=200),
    user: CurrentUser = Depends(require_permission("patients", "READ", agent_name="Clinical CDS")),
    db: Session = Depends(get_db),
) -> list[dict[str, object]]:
    _ensure_clinician(user)

    ward_filter = "AND a.ward_id = :ward_id" if ward_id else ""
    params: dict[str, object] = {}
    if ward_id:
        params["ward_id"] = ward_id

    rows = (
        db.execute(
            text(
                f"""
                SELECT DISTINCT ON (a.admission_id)
                    a.admission_id, a.status AS admission_status, a.admitted_at,
                    p.patient_id, p.uhid, p.full_name AS patient_name,
                    w.ward_id, w.ward_name, b.bed_code,
                    doc.full_name AS attending_doctor,
                    v.recorded_at, v.bp_systolic, v.bp_diastolic,
                    v.heart_rate_bpm, v.resp_rate_rpm, v.temperature_c, v.spo2_pct
                FROM admissions a
                JOIN patients p ON p.patient_id = a.patient_id
                JOIN wards w ON w.ward_id = a.ward_id
                JOIN beds b ON b.bed_id = a.bed_id
                JOIN doctors doc ON doc.doctor_id = a.admitting_doctor_id
                JOIN vitals v ON v.encounter_id = a.encounter_id
                WHERE a.status IN ('ADMITTED', 'DISCHARGE_PENDING')
                {ward_filter}
                ORDER BY a.admission_id, v.recorded_at DESC
                """
            ),
            params,
        )
        .mappings()
        .all()
    )

    ranked = []
    for r in rows:
        row_dict = dict(r)
        ews = compute_ews(row_dict)
        if ews["total_score"] >= min_score:
            ranked.append(
                {
                    "admission_id": row_dict["admission_id"],
                    "patient_id": row_dict["patient_id"],
                    "uhid": row_dict["uhid"],
                    "patient_name": row_dict["patient_name"],
                    "ward_id": row_dict["ward_id"],
                    "ward_name": row_dict["ward_name"],
                    "bed_code": row_dict["bed_code"],
                    "attending_doctor": row_dict["attending_doctor"],
                    "admission_status": row_dict["admission_status"],
                    "vitals_recorded_at": row_dict["recorded_at"],
                    "ews": ews,
                }
            )

    ranked.sort(key=lambda item: item["ews"]["total_score"], reverse=True)
    return ranked[:limit]


@router.get("/patients/{patient_id}/ews")
def get_patient_ews_trend(
    patient_id: str,
    limit: int = Query(default=5, ge=1, le=20),
    user: CurrentUser = Depends(require_permission("patients", "READ", agent_name="Clinical CDS")),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    _ensure_clinician(user)

    rows = (
        db.execute(
            text(
                """
                SELECT vital_id, recorded_at, bp_systolic, bp_diastolic,
                       heart_rate_bpm, resp_rate_rpm, temperature_c, spo2_pct
                FROM vitals
                WHERE patient_id = :pid
                ORDER BY recorded_at DESC
                LIMIT :limit
                """
            ),
            {"pid": patient_id, "limit": limit},
        )
        .mappings()
        .all()
    )
    if not rows:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"No vital readings found for patient {patient_id}.",
        )

    history = []
    scores = []
    for r in rows:
        d = dict(r)
        ews = compute_ews(d)
        scores.append(ews["total_score"])
        history.append({"vital_id": d["vital_id"], "recorded_at": d["recorded_at"], "ews": ews})

    return {
        "patient_id": patient_id,
        "latest_score": scores[0],
        "latest_risk_band": history[0]["ews"]["risk_band"],
        "trend": compute_ews_trend(scores),
        "history": history,
    }
