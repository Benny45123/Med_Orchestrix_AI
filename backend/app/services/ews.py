"""Deterministic NEWS2-style Early Warning Score (EWS) calculator."""

from typing import Any


def _score_resp_rate(rr: int) -> int:
    if rr <= 8 or rr >= 25:
        return 3
    if 21 <= rr <= 24:
        return 2
    if 9 <= rr <= 11:
        return 1
    return 0


def _score_spo2(spo2: int) -> int:
    if spo2 <= 91:
        return 3
    if 92 <= spo2 <= 93:
        return 2
    if 94 <= spo2 <= 95:
        return 1
    return 0


def _score_bp_systolic(sbp: int) -> int:
    if sbp <= 90 or sbp >= 220:
        return 3
    if 91 <= sbp <= 100:
        return 2
    if 101 <= sbp <= 110:
        return 1
    return 0


def _score_heart_rate(hr: int) -> int:
    if hr <= 40 or hr >= 131:
        return 3
    if 111 <= hr <= 130:
        return 2
    if (41 <= hr <= 50) or (91 <= hr <= 110):
        return 1
    return 0


def _score_temperature(temp_c: float) -> int:
    if temp_c <= 35.0:
        return 3
    if temp_c >= 39.1:
        return 2
    if (35.1 <= temp_c <= 36.0) or (38.1 <= temp_c <= 39.0):
        return 1
    return 0


def compute_ews(vitals: dict[str, Any]) -> dict[str, Any]:
    rr = int(vitals["resp_rate_rpm"])
    spo2 = int(vitals["spo2_pct"])
    sbp = int(vitals["bp_systolic"])
    hr = int(vitals["heart_rate_bpm"])
    temp = float(vitals["temperature_c"])

    breakdown = {
        "resp_rate_rpm": {"value": rr, "score": _score_resp_rate(rr)},
        "spo2_pct": {"value": spo2, "score": _score_spo2(spo2)},
        "bp_systolic": {"value": sbp, "score": _score_bp_systolic(sbp)},
        "heart_rate_bpm": {"value": hr, "score": _score_heart_rate(hr)},
        "temperature_c": {"value": temp, "score": _score_temperature(temp)},
    }
    scores = [v["score"] for v in breakdown.values()]
    total = sum(scores)
    max_single = max(scores)

    if total >= 7:
        risk_band = "CRITICAL"
        clinical_action = "Immediate bedside physician review and ICU escalation check."
    elif total >= 5 or max_single == 3:
        risk_band = "HIGH"
        clinical_action = "Urgent doctor assessment within 30 minutes; increase vital monitoring to Q1H."
    elif total >= 3:
        risk_band = "MEDIUM"
        clinical_action = "Notify ward nurse-in-charge; reassess vitals within 2 hours."
    else:
        risk_band = "LOW"
        clinical_action = "Continue routine ward monitoring per care plan."

    return {
        "total_score": total,
        "risk_band": risk_band,
        "clinical_action": clinical_action,
        "breakdown": breakdown,
    }


def compute_ews_trend(ordered_newest_first: list[int]) -> str:
    if len(ordered_newest_first) < 2:
        return "STABLE"
    latest = ordered_newest_first[0]
    previous = ordered_newest_first[1]
    if latest > previous:
        return "DETERIORATING"
    if latest < previous:
        return "IMPROVING"
    return "STABLE"
