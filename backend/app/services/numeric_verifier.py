from decimal import Decimal
import re
from typing import Any

IGNORE_PATTERNS = [
    re.compile(r"\bSOP-[A-Z]+-\d+\b", re.IGNORECASE),
    re.compile(r"\b(?:PAT|DOC|STF|USR|ADM|ENC|PRX|PO|APR|AUD|MED|DRG|PHB|LAB|INV|WRD|BED)-\w+\b", re.IGNORECASE),
    re.compile(r"\b\d{4}-\d{2}-\d{2}(?:[T ]\d{2}:\d{2}(?::\d{2})?)?\b"),
    re.compile(r"\bNEWS2\b", re.IGNORECASE),
    re.compile(r"\bSpO2\b", re.IGNORECASE),
    re.compile(r"\bB[0-3]\b"),
    re.compile(r"\bH1\b"),
    re.compile(r"\b360°?\b"),
]
NUM_RE = re.compile(r"(?<![A-Za-z0-9_])(\d{1,3}(?:,\d{3})+|\d+)(?:\.(\d+))?(?![A-Za-z0-9_])")


def _extract_allowed_numbers(obj: Any, bag: set[float]) -> None:
    if obj is None or isinstance(obj, bool):
        return
    if isinstance(obj, (int, float, Decimal)):
        bag.add(float(obj))
        return
    if isinstance(obj, str):
        cleaned = obj
        for pat in IGNORE_PATTERNS:
            cleaned = pat.sub(" ", cleaned)
        for m in NUM_RE.finditer(cleaned):
            raw = m.group(0).replace(",", "")
            try:
                bag.add(float(raw))
            except ValueError:
                pass
        return
    if isinstance(obj, dict):
        for v in obj.values():
            _extract_allowed_numbers(v, bag)
        return
    if isinstance(obj, (list, tuple, set)):
        bag.add(float(len(obj)))
        for item in obj:
            _extract_allowed_numbers(item, bag)


def verify_response_numbers(
    response_text: str,
    evidence_payload: Any,
    *,
    abs_tol: float = 0.05,
    rel_tol: float = 0.005,
) -> dict[str, object]:
    allowed: set[float] = set()
    _extract_allowed_numbers(evidence_payload, allowed)

    cleaned = response_text
    for pat in IGNORE_PATTERNS:
        cleaned = pat.sub(" ", cleaned)
    cleaned = re.sub(r"(?m)^\s*\d+\.\s+", " ", cleaned)

    extracted: list[float] = []
    for m in NUM_RE.finditer(cleaned):
        raw = m.group(0).replace(",", "")
        try:
            extracted.append(float(raw))
        except ValueError:
            pass

    if not extracted:
        return {
            "verified": True,
            "factuality_score": 1.0,
            "total_numbers": 0,
            "verified_count": 0,
            "unverified_numbers": [],
        }

    verified_count = 0
    unverified: list[float] = []
    for val in extracted:
        matched = any(abs(val - ref) <= max(abs_tol, rel_tol * abs(ref)) for ref in allowed)
        if matched:
            verified_count += 1
        else:
            unverified.append(val)

    score = round(verified_count / len(extracted), 4)
    return {
        "verified": len(unverified) == 0,
        "factuality_score": score,
        "total_numbers": len(extracted),
        "verified_count": verified_count,
        "unverified_numbers": unverified,
    }
