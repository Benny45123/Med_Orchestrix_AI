from __future__ import annotations

import base64
import json
import os
from dotenv import load_dotenv

load_dotenv()
import time
import urllib.error
import urllib.request
from typing import Any

GROQ_CHAT_URL = "https://api.groq.com/openai/v1/chat/completions"

DEFAULT_PRIMARY_MODEL = "openai/gpt-oss-120b"
DEFAULT_FALLBACK_MODEL = "openai/gpt-oss-20b"
DEFAULT_VISION_MODEL = "qwen/qwen3.8-27b"


def get_groq_api_key() -> str:
    return (os.getenv("GROQ_API_KEY") or "").strip()


def is_groq_configured() -> bool:
    return bool(get_groq_api_key())


def get_model_config() -> dict[str, str]:
    return {
        "primary": (os.getenv("GROQ_MODEL_PRIMARY") or DEFAULT_PRIMARY_MODEL).strip(),
        "fallback": (os.getenv("GROQ_MODEL_FALLBACK") or DEFAULT_FALLBACK_MODEL).strip(),
        "vision": (os.getenv("GROQ_MODEL_VISION") or DEFAULT_VISION_MODEL).strip(),
    }


def _post_groq(payload: dict[str, Any], timeout: int = 35) -> tuple[dict[str, Any] | None, str | None, float]:
    api_key = get_groq_api_key()
    if not api_key:
        return None, "GROQ_API_KEY not configured", 0.0

    started = time.perf_counter()
    req = urllib.request.Request(
        GROQ_CHAT_URL,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
            "User-Agent": "HospitalOS-MedOrchestrix/1.0",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8")
            latency_ms = round((time.perf_counter() - started) * 1000.0, 2)
            return json.loads(raw), None, latency_ms
    except urllib.error.HTTPError as exc:
        latency_ms = round((time.perf_counter() - started) * 1000.0, 2)
        try:
            err_body = exc.read().decode("utf-8", errors="replace")[:300]
        except Exception:
            err_body = str(exc)
        return None, f"HTTP {exc.code}: {err_body}", latency_ms
    except Exception as exc:
        latency_ms = round((time.perf_counter() - started) * 1000.0, 2)
        return None, str(exc), latency_ms


def groq_chat(
    system_prompt: str,
    user_prompt: str,
    *,
    json_mode: bool = False,
    temperature: float = 0.2,
    max_tokens: int = 1200,
    prefer_fast: bool = False,
) -> dict[str, Any]:
    """Call Groq chat completions with automatic primary -> fallback failover.

    Returns dict with keys: ok, content, model, latency_ms, usage, error.
    """
    if not is_groq_configured():
        return {
            "ok": False,
            "content": "",
            "model": None,
            "latency_ms": 0.0,
            "usage": {},
            "error": "GROQ_API_KEY not set",
        }

    cfg = get_model_config()
    candidates = [cfg["fallback"], cfg["primary"]] if prefer_fast else [cfg["primary"], cfg["fallback"]]
    seen: list[str] = []
    ordered_models = [m for m in candidates if m and not (m in seen or seen.append(m))]

    last_error = "No Groq model available"
    total_latency = 0.0

    for model in ordered_models:
        payload: dict[str, Any] = {
            "model": model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "temperature": temperature,
            "max_completion_tokens": max_tokens,
        }
        if "gpt-oss" in model:
            payload["reasoning_effort"] = "low"
            payload["reasoning_format"] = "hidden"
        if json_mode:
            payload["response_format"] = {"type": "json_object"}

        body, err, latency_ms = _post_groq(payload)
        total_latency += latency_ms
        if body and body.get("choices"):
            content = (body["choices"][0].get("message", {}).get("content") or "").strip()
            if content:
                return {
                    "ok": True,
                    "content": content,
                    "model": model,
                    "latency_ms": round(total_latency, 2),
                    "usage": body.get("usage", {}),
                    "error": None,
                }
        last_error = err or "Empty response from Groq"

    return {
        "ok": False,
        "content": "",
        "model": ordered_models[0] if ordered_models else None,
        "latency_ms": round(total_latency, 2),
        "usage": {},
        "error": last_error,
    }


def groq_vision_extract_report(image_bytes: bytes, mime_type: str = "image/jpeg") -> dict[str, Any]:
    """Use Groq vision model (qwen/qwen3.8-27b) in instruct mode to OCR a lab report into English JSON."""
    if not is_groq_configured():
        return {
            "ok": False,
            "data": None,
            "model": None,
            "latency_ms": 0.0,
            "error": "GROQ_API_KEY not set",
        }

    cfg = get_model_config()
    model = cfg["vision"]
    b64 = base64.b64encode(image_bytes).decode("utf-8")

    prompt = (
        "You are a clinical lab OCR parser. Extract all laboratory test measurements from this medical report "
        "into strict JSON with shape: "
        '{"patient_summary": "short string", "raw_text": "plain text lines", '
        '"tests": [{"name": "string", "value": number_or_string, "unit": "string", "reference_range": "string"}]}. '
        "Preserve exact numeric values and decimal points. Do not invent values."
    )

    payload: dict[str, Any] = {
        "model": model,
        "messages": [
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": prompt},
                    {"type": "image_url", "image_url": {"url": f"data:{mime_type};base64,{b64}"}},
                ],
            }
        ],
        "temperature": 0.1,
        "max_completion_tokens": 1400,
        "response_format": {"type": "json_object"},
    }
    if "qwen" in model:
        payload["reasoning_effort"] = "none"

    body, err, latency_ms = _post_groq(payload, timeout=45)
    if body and body.get("choices"):
        raw_content = (body["choices"][0].get("message", {}).get("content") or "").strip()
        try:
            parsed = json.loads(raw_content)
            return {
                "ok": True,
                "data": parsed,
                "model": model,
                "latency_ms": latency_ms,
                "error": None,
            }
        except Exception as parse_err:
            return {
                "ok": False,
                "data": None,
                "model": model,
                "latency_ms": latency_ms,
                "error": f"JSON parse failed: {parse_err}",
            }

    return {
        "ok": False,
        "data": None,
        "model": model,
        "latency_ms": latency_ms,
        "error": err or "Groq vision extraction failed",
    }
