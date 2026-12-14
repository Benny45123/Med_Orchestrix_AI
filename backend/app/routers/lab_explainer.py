from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.database import get_db
from app.security.audit import log_audit_event
from app.security.rbac import CurrentUser, get_current_user
from app.services.lab_explainer import build_lab_summary, normalize_lang
from app.services.tts import synthesize_speech_mp3

router = APIRouter(prefix="/api/v1/clinical", tags=["Patient Lab Explainer & Voice"])


def _authorize_lab_explainer(db: Session, user: CurrentUser, patient_id: str, endpoint: str) -> None:
    allowed = (
        user.role_name in ("DOCTOR", "NURSE", "SUPER_ADMIN")
        or (user.role_name == "PATIENT" and user.linked_entity_id == patient_id)
    )
    log_audit_event(
        db,
        user_id=user.user_id,
        role_name=user.role_name,
        agent_invoked="Patient Explainer",
        tool_or_api_name=endpoint,
        action_type="READ",
        resource_type="lab_results",
        resource_id=patient_id,
        permission_result="ALLOWED" if allowed else "DENIED",
        latency_ms=2,
        summary_text=(
            f"Allowed {user.role_name} ({user.username}) to explain labs for {patient_id}."
            if allowed
            else f"Blocked {user.role_name} ({user.username}) from reading labs for {patient_id}."
        ),
    )
    if not allowed:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You are not authorized to access this patient's lab summary.",
        )


def _fetch_patient_and_labs(db: Session, patient_id: str, limit: int) -> tuple[str, list[dict[str, object]]]:
    patient = (
        db.execute(
            text("SELECT full_name FROM patients WHERE patient_id = :pid LIMIT 1"),
            {"pid": patient_id},
        )
        .mappings()
        .first()
    )
    if not patient:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Patient {patient_id} not found.")

    rows = (
        db.execute(
            text(
                """
                SELECT lr.lab_result_id, lt.test_name, lt.loinc_code, lr.result_value,
                       lr.unit, lt.ref_range_min, lt.ref_range_max, lr.abnormal_flag, lr.reported_at
                FROM lab_results lr
                JOIN lab_tests_catalog lt ON lt.lab_test_id = lr.lab_test_id
                WHERE lr.patient_id = :pid
                ORDER BY lr.reported_at DESC
                LIMIT :limit
                """
            ),
            {"pid": patient_id, "limit": limit},
        )
        .mappings()
        .all()
    )
    return str(patient["full_name"]), [dict(r) for r in rows]


@router.get("/patients/{patient_id}/lab-summary")
def get_patient_lab_summary(
    patient_id: str,
    lang: str = Query(default="en", description="Language: en (English), te (Telugu), or hi (Hindi)"),
    limit: int = Query(default=8, ge=1, le=25),
    user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    lang_code = normalize_lang(lang)
    _authorize_lab_explainer(db, user, patient_id, f"GET /api/v1/clinical/patients/{patient_id}/lab-summary")
    patient_name, rows = _fetch_patient_and_labs(db, patient_id, limit)
    summary = build_lab_summary(patient_name, rows, lang=lang_code)
    summary["patient_id"] = patient_id
    summary["audio_url"] = f"/api/v1/clinical/patients/{patient_id}/lab-summary/audio?lang={lang_code}"
    return summary


@router.get("/patients/{patient_id}/lab-summary/audio")
async def get_patient_lab_summary_audio(
    patient_id: str,
    lang: str = Query(default="en", description="Language: en (English), te (Telugu), or hi (Hindi)"),
    limit: int = Query(default=5, ge=1, le=10),
    user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Response:
    lang_code = normalize_lang(lang)
    _authorize_lab_explainer(db, user, patient_id, f"GET /api/v1/clinical/patients/{patient_id}/lab-summary/audio")
    patient_name, rows = _fetch_patient_and_labs(db, patient_id, limit)
    summary = build_lab_summary(patient_name, rows, lang=lang_code)
    mp3_bytes = await synthesize_speech_mp3(summary["spoken_script"], lang=lang_code)
    return Response(
        content=mp3_bytes,
        media_type="audio/mpeg",
        headers={"Content-Disposition": f'inline; filename="{patient_id}_lab_summary_{lang_code}.mp3"'},
    )
