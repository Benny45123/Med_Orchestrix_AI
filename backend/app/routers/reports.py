from __future__ import annotations

import io
from typing import Any

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from app.security.rbac import CurrentUser, get_current_user
from app.services.report_interpreter import (
    VOICE_MAP,
    interpret_medical_report,
    list_sample_reports,
    verbalize_for_tts,
)

router = APIRouter(prefix="/api/v1/reports", tags=["Patient Report Interpreter"])

ALLOWED_ROLES = {"SUPER_ADMIN", "ADMINISTRATOR", "DOCTOR", "NURSE", "LAB_TECH", "PATIENT"}


class ReportInterpretJSON(BaseModel):
    sample_id: str | None = None
    raw_text: str | None = None
    target_language: str = Field(default="te", pattern="^(te|hi|en)$")
    mode: str = Field(default="groq_verified", pattern="^(groq_verified|deterministic_offline)$")


class ReportTTSRequest(BaseModel):
    text: str = Field(..., min_length=2, max_length=2500)
    language: str = Field(default="te", pattern="^(te|hi|en)$")


@router.get("/samples")
def get_sample_reports(user: CurrentUser = Depends(get_current_user)) -> list[dict[str, Any]]:
    if user.role_name not in ALLOWED_ROLES:
        raise HTTPException(status_code=403, detail="Role not permitted to access report interpreter.")
    return list_sample_reports()


@router.post("/interpret")
def interpret_report_json(
    payload: ReportInterpretJSON,
    user: CurrentUser = Depends(get_current_user),
) -> dict[str, Any]:
    if user.role_name not in ALLOWED_ROLES:
        raise HTTPException(status_code=403, detail="Role not permitted to interpret clinical reports.")

    result = interpret_medical_report(
        raw_text=payload.raw_text,
        sample_id=payload.sample_id,
        target_language=payload.target_language,
        mode=payload.mode,
    )
    if "error" in result:
        raise HTTPException(status_code=422, detail=result["error"])
    return result


@router.post("/interpret-upload")
async def interpret_report_upload(
    file: UploadFile = File(...),
    target_language: str = Form("te"),
    mode: str = Form("groq_verified"),
    user: CurrentUser = Depends(get_current_user),
) -> dict[str, Any]:
    if user.role_name not in ALLOWED_ROLES:
        raise HTTPException(status_code=403, detail="Role not permitted to upload clinical reports.")

    content = await file.read()
    if len(content) > 10 * 1024 * 1024:
        raise HTTPException(status_code=413, detail="Uploaded report exceeds 10 MB limit.")

    content_type = (file.content_type or "").lower()
    if content_type.startswith("image/"):
        result = interpret_medical_report(
            image_bytes=content,
            image_mime=content_type,
            target_language=target_language,
            mode=mode,
        )
    else:
        decoded_text = content.decode("utf-8", errors="ignore")
        result = interpret_medical_report(
            raw_text=decoded_text,
            target_language=target_language,
            mode=mode,
        )

    if "error" in result:
        raise HTTPException(status_code=422, detail=result["error"])
    return result


@router.post("/tts")
async def synthesize_report_audio(
    payload: ReportTTSRequest,
    user: CurrentUser = Depends(get_current_user),
) -> StreamingResponse:
    if user.role_name not in ALLOWED_ROLES:
        raise HTTPException(status_code=403, detail="Role not permitted to synthesize clinical audio.")

    voice = VOICE_MAP.get(payload.language, "te-IN-ShrutiNeural")
    spoken_text = verbalize_for_tts(payload.text, payload.language)

    try:
        import edge_tts

        communicate = edge_tts.Communicate(spoken_text, voice=voice)
        audio_buffer = io.BytesIO()
        async for chunk in communicate.stream():
            if chunk["type"] == "audio":
                audio_buffer.write(chunk["data"])
        audio_buffer.seek(0)
        return StreamingResponse(
            audio_buffer,
            media_type="audio/mpeg",
            headers={
                "X-TTS-Voice": voice,
                "Cache-Control": "private, max-age=3600",
            },
        )
    except Exception as exc:
        raise HTTPException(status_code=503, detail=f"TTS synthesis unavailable: {exc}") from exc
