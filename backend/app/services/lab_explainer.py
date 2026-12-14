"""Multilingual (English, Telugu, Hindi) deterministic lab report explainer."""

from typing import Any

SUPPORTED_LANGS = {"en", "te", "hi"}

DISCLAIMERS = {
    "en": "This summary is for informational purposes only and is not a medical diagnosis. Please review these results with your doctor.",
    "te": "ఈ వివరణ కేవలం మీ అవగాహన కోసం మాత్రమే, ఇది వైద్య నిర్ధారణ కాదు. దయచేసి ఈ రిపోర్టులను మీ డాక్టర్‌తో తప్పకుండా చర్చించండి.",
    "hi": "यह जानकारी केवल आपकी समझ के लिए है और यह चिकित्सीय निदान नहीं है। कृपया इन रिपोर्टों पर अपने डॉक्टर से सलाह अवश्य लें।",
}

STATUS_LABELS = {
    "en": {"NORMAL": "normal", "HIGH": "higher than normal", "LOW": "lower than normal", "CRITICAL": "in a critical range and needs prompt doctor review"},
    "te": {"NORMAL": "సాధారణ స్థాయిలో ఉంది", "HIGH": "సాధారణం కంటే ఎక్కువగా ఉంది", "LOW": "సాధారణం కంటే తక్కువగా ఉంది", "CRITICAL": "అత్యవసర స్థాయిలో ఉంది, వెంటనే డాక్టర్‌ను సంప్రదించాలి"},
    "hi": {"NORMAL": "सामान्य स्तर पर है", "HIGH": "सामान्य से अधिक है", "LOW": "सामान्य से कम है", "CRITICAL": "गंभीर स्तर पर है और तुरंत डॉक्टर की सलाह आवश्यक है"},
}


def normalize_lang(lang: str | None) -> str:
    code = (lang or "en").strip().lower()
    return code if code in SUPPORTED_LANGS else "en"


def _explain_single_test(row: dict[str, Any], lang: str) -> dict[str, Any]:
    test_name = str(row["test_name"])
    val = float(row["result_value"])
    unit = str(row["unit"])
    rmin = row.get("ref_range_min")
    rmax = row.get("ref_range_max")
    flag = str(row["abnormal_flag"]).upper()
    label = STATUS_LABELS[lang].get(flag, STATUS_LABELS[lang]["NORMAL"])
    ref_str = f"{rmin}–{rmax} {unit}" if rmin is not None and rmax is not None else "N/A"

    if lang == "te":
        sentence = f"మీ {test_name} విలువ {val:g} {unit}, ఇది {label} (సాధారణ పరిధి {ref_str})."
    elif lang == "hi":
        sentence = f"आपका {test_name} परिणाम {val:g} {unit} है, जो {label} (सामान्य सीमा {ref_str})।"
    else:
        sentence = f"Your {test_name} is {val:g} {unit}, which is {label} (normal range {ref_str})."

    return {
        "lab_result_id": row["lab_result_id"],
        "test_name": test_name,
        "loinc_code": row["loinc_code"],
        "result_value": val,
        "unit": unit,
        "reference_range": ref_str,
        "abnormal_flag": flag,
        "reported_at": row["reported_at"],
        "plain_explanation": sentence,
    }


def build_lab_summary(patient_name: str, rows: list[dict[str, Any]], lang: str = "en") -> dict[str, Any]:
    lang = normalize_lang(lang)
    explained = [_explain_single_test(r, lang) for r in rows]

    critical_count = sum(1 for r in explained if r["abnormal_flag"] == "CRITICAL")
    abnormal_count = sum(1 for r in explained if r["abnormal_flag"] in ("HIGH", "LOW", "CRITICAL"))

    if not explained:
        if lang == "te":
            script = f"నమస్కారం {patient_name} గారు. ప్రస్తుతం మీ ఖాతాలో పూర్తి అయిన ల్యాబ్ రిపోర్టులు లేవు."
        elif lang == "hi":
            script = f"नमस्ते {patient_name} जी। अभी आपके खाते में कोई पूर्ण लैब रिपोर्ट उपलब्ध नहीं है।"
        else:
            script = f"Hello {patient_name}. There are no completed lab results on file for you right now."
    else:
        highlights = " ".join(item["plain_explanation"] for item in explained[:5])
        if lang == "te":
            intro = f"నమస్కారం {patient_name} గారు. మీ తాజా {len(explained)} ల్యాబ్ పరీక్షల సరళమైన వివరణ ఇక్కడ ఉంది."
            if critical_count > 0:
                intro += f" గమనిక: {critical_count} పరీక్ష విలువ అత్యవసర స్థాయిలో ఉంది, దయచేసి వెంటనే మీ డాక్టర్‌ను కలవండి."
            elif abnormal_count == 0:
                intro += " శుభవార్త, మీ తాజా పరీక్షలన్నీ సాధారణ స్థాయిలోనే ఉన్నాయి."
        elif lang == "hi":
            intro = f"नमस्ते {patient_name} जी। आपकी हाल की {len(explained)} लैब जाँचों का सरल विवरण यहाँ है।"
            if critical_count > 0:
                intro += f" ध्यान दें: {critical_count} रिपोर्ट गंभीर स्तर पर है, कृपया तुरंत अपने डॉक्टर से मिलें।"
            elif abnormal_count == 0:
                intro += " अच्छी खबर है, आपकी सभी हालिया रिपोर्ट सामान्य सीमा में हैं।"
        else:
            intro = f"Hello {patient_name}. Here is a simple summary of your {len(explained)} most recent lab results."
            if critical_count > 0:
                intro += f" Important note: {critical_count} result is in a critical range and needs prompt review by your doctor."
            elif abnormal_count == 0:
                intro += " Good news: all of your recent results are within the normal range."

        script = f"{intro} {highlights} {DISCLAIMERS[lang]}"

    return {
        "language": lang,
        "patient_name": patient_name,
        "total_results": len(explained),
        "abnormal_count": abnormal_count,
        "critical_count": critical_count,
        "spoken_script": script,
        "disclaimer": DISCLAIMERS[lang],
        "results": explained,
    }
