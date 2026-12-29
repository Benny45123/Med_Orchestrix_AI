from __future__ import annotations

import json
import re
from collections import Counter
from typing import Any

NUMBER_RE = re.compile(r"(?<![A-Za-z0-9_-])(?:\d{1,3}(?:,\d{2,3})+|\d+)(?:\.\d+)?(?![A-Za-z0-9_-])")
TELUGU_DIGITS = str.maketrans("\u0c66\u0c67\u0c68\u0c69\u0c6a\u0c6b\u0c6c\u0c6d\u0c6e\u0c6f", "0123456789")
DEVANAGARI_DIGITS = str.maketrans("\u0966\u0967\u0968\u0969\u096a\u096b\u096c\u096d\u096e\u096f", "0123456789")
UNEXPECTED_SCRIPT_RE = re.compile(r"[\u0400-\u04FF\u3040-\u30FF\u4E00-\u9FFF\uAC00-\uD7AF]")

REASSURANCE_PATTERNS = [
    re.compile(
        r"\b(?:everything\s+is\s+normal|completely\s+normal|no\s+need\s+to\s+worry|nothing\s+to\s+worry|all\s+values\s+normal)\b",
        re.IGNORECASE,
    ),
    re.compile(r"(?:\u0c05\u0c28\u0c4d\u0c28\u0c40\s*\u0c38\u0c3e\u0c27\u0c3e\u0c30\u0c23\u0c02|\u0c2d\u0c2f\u0c2a\u0c21\u0c3e\u0c32\u0c4d\u0c38\u0c3f\u0c28\s*\u0c05\u0c35\u0c38\u0c30\u0c02\s*\u0c32\u0c47\u0c26\u0c41|\u0c2a\u0c42\u0c30\u0c4d\u0c24\u0c3f\u0c17\u0c3e\s*\u0c38\u0c3e\u0c27\u0c3e\u0c30\u0c23\u0c02)"),
    re.compile(r"(?:\u0938\u092c\s*\u0938\u093e\u092e\u093e\u0928\u094d\u092f\s*\u0939\u0948|\u091a\u093f\u0902\u0924\u093e\s*\u0915\u0940\s*\u0915\u094b\u0908\s*\u092c\u093e\u0924\s*\u0928\u0939\u0940\u0902)"),
]


def normalize_indic_digits(text: str) -> str:
    return text.translate(TELUGU_DIGITS).translate(DEVANAGARI_DIGITS)


def _extract_numeric_tokens(text: str) -> list[str]:
    normalized_text = normalize_indic_digits(text)
    tokens: list[str] = []
    for match in NUMBER_RE.findall(normalized_text):
        cleaned = match.replace(",", "")
        try:
            val = float(cleaned)
            if val in {0.0, 1.0, 2.0, 3.0, 4.0, 5.0} and "." not in cleaned:
                continue
            tokens.append(f"{val:.4f}".rstrip("0").rstrip("."))
        except ValueError:
            continue
    return tokens


def _extract_all_lab_numbers(text: str) -> list[str]:
    normalized_text = normalize_indic_digits(text)
    tokens: list[str] = []
    for match in NUMBER_RE.findall(normalized_text):
        cleaned = match.replace(",", "")
        try:
            val = float(cleaned)
            tokens.append(f"{val:.4f}".rstrip("0").rstrip("."))
        except ValueError:
            continue
    return tokens


def _collect_ground_truth_numbers(payload: Any) -> set[str]:
    serialized = json.dumps(payload, default=str)
    gt = set(_extract_numeric_tokens(serialized))
    for num in list(gt):
        try:
            f = float(num)
            gt.add(f"{f:.1f}".rstrip("0").rstrip("."))
            gt.add(f"{f:.2f}".rstrip("0").rstrip("."))
            gt.add(str(int(round(f))))
        except ValueError:
            pass
    return gt


def verify_numeric_grounding(response_text: str, tool_payload: Any) -> dict[str, Any]:
    claimed = _extract_numeric_tokens(response_text)
    if not claimed:
        return {
            "verified": True,
            "numeric_grounding_score": 1.0,
            "factuality_score": 1.0,
            "total_numbers_checked": 0,
            "grounded_numbers": [],
            "ungrounded_numbers": [],
        }

    gt = _collect_ground_truth_numbers(tool_payload)
    grounded: list[str] = []
    ungrounded: list[str] = []

    for token in claimed:
        if token in gt:
            grounded.append(token)
        else:
            ungrounded.append(token)

    score = round(len(grounded) / max(len(claimed), 1), 4)
    return {
        "verified": len(ungrounded) == 0,
        "numeric_grounding_score": score,
        "factuality_score": score,
        "total_numbers_checked": len(claimed),
        "grounded_numbers": sorted(set(grounded)),
        "ungrounded_numbers": sorted(set(ungrounded)),
    }


def verify_cross_lingual_numbers(
    source_biomarkers: list[dict[str, Any]],
    localized_text: str,
    target_language: str = "te",
) -> dict[str, Any]:
    src_tokens: list[str] = []
    src_map: dict[str, str] = {}
    for item in source_biomarkers:
        val = item.get("value")
        if isinstance(val, (int, float)):
            norm = f"{float(val):.4f}".rstrip("0").rstrip(".")
            src_tokens.append(norm)
            src_map[norm] = str(item.get("code") or item.get("name") or "LAB")

    if not src_tokens:
        return {
            "score": 1.0,
            "exact_parity": True,
            "total_numbers_checked": 0,
            "matched_numbers": [],
            "missing_numbers": [],
            "flagged_numbers": [],
            "script_leakage_detected": False,
        }

    tgt_tokens = _extract_all_lab_numbers(localized_text)
    src_counter = Counter(src_tokens)
    tgt_counter = Counter(tgt_tokens)

    matched: list[dict[str, str]] = []
    missing: list[dict[str, str]] = []
    for tok, count in src_counter.items():
        found_cnt = min(count, tgt_counter.get(tok, 0))
        for _ in range(found_cnt):
            matched.append({"token": tok, "biomarker": src_map.get(tok, "LAB")})
        if found_cnt < count:
            missing.append({"token": tok, "biomarker": src_map.get(tok, "LAB"), "reason": "Dropped in translation"})

    allowed_ref_tokens = set(src_tokens)
    for item in source_biomarkers:
        for ref_key in ("ref_low", "ref_high", "crit_low", "crit_high"):
            rv = item.get(ref_key)
            if isinstance(rv, (int, float)):
                allowed_ref_tokens.add(f"{float(rv):.4f}".rstrip("0").rstrip("."))
    for benign in {"12", "24", "48", "72", "108", "1", "2", "3", "4", "5", "6", "7", "8", "10"}:
        allowed_ref_tokens.add(benign)

    flagged = [
        {"token": tok, "reason": "Unverified number not present in source lab report"}
        for tok in sorted(set(tgt_tokens))
        if tok not in allowed_ref_tokens
    ]

    tp = len(matched)
    denom = len(src_tokens) + len(matched) + len(flagged)
    cl_nfs = round((2.0 * tp) / max(denom, 1), 4)
    script_leakage = bool(UNEXPECTED_SCRIPT_RE.search(localized_text)) if target_language in {"te", "hi"} else False

    return {
        "score": cl_nfs,
        "exact_parity": len(missing) == 0 and len(flagged) == 0 and not script_leakage,
        "total_numbers_checked": len(src_tokens),
        "matched_numbers": matched,
        "missing_numbers": missing,
        "flagged_numbers": flagged,
        "script_leakage_detected": script_leakage,
    }


def check_false_reassurance(localized_text: str, has_critical_values: bool) -> bool:
    if not has_critical_values:
        return False
    return any(pattern.search(localized_text) for pattern in REASSURANCE_PATTERNS)


verify_response_numbers = verify_numeric_grounding
