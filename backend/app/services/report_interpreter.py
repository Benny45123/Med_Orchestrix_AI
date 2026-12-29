from __future__ import annotations

import re
import time
import uuid
from typing import Any

from app.services.groq_client import groq_chat, groq_vision_extract_report, is_groq_configured
from app.services.numeric_verifier import (
    check_false_reassurance,
    normalize_indic_digits,
    verify_cross_lingual_numbers,
)

VOICE_MAP = {
    "te": "te-IN-ShrutiNeural",
    "hi": "hi-IN-SwaraNeural",
    "en": "en-IN-NeerjaNeural",
}

LANGUAGE_LABELS = {
    "te": "Telugu (తెలుగు)",
    "hi": "Hindi (हिन्दी)",
    "en": "English",
}

BIOMARKER_RULES: list[dict[str, Any]] = [
    {
        "code": "PLT",
        "name": "Platelet Count",
        "aliases": ["platelet", "platelets", "plt"],
        "unit": "/uL",
        "ref_low": 150000.0,
        "ref_high": 450000.0,
        "crit_low": 50000.0,
        "crit_high": 1000000.0,
        "sop_ref": "SOP-DEN-011",
    },
    {
        "code": "HB",
        "name": "Hemoglobin",
        "aliases": ["hemoglobin", "haemoglobin", "hgb", "hb"],
        "unit": "g/dL",
        "ref_low": 12.0,
        "ref_high": 16.5,
        "crit_low": 7.0,
        "crit_high": 20.0,
        "sop_ref": "SOP-LAB-003",
    },
    {
        "code": "HCT",
        "name": "Hematocrit (PCV)",
        "aliases": ["hematocrit", "haematocrit", "pcv", "hct"],
        "unit": "%",
        "ref_low": 36.0,
        "ref_high": 46.0,
        "crit_low": 18.0,
        "crit_high": 60.0,
        "sop_ref": "SOP-DEN-011",
    },
    {
        "code": "WBC",
        "name": "White Blood Cell Count",
        "aliases": ["wbc", "total leukocyte", "tlc", "white blood cell"],
        "unit": "x10^3/uL",
        "ref_low": 4.0,
        "ref_high": 11.0,
        "crit_low": 2.0,
        "crit_high": 30.0,
        "sop_ref": "SOP-LAB-003",
    },
    {
        "code": "K",
        "name": "Serum Potassium (K+)",
        "aliases": ["potassium", "serum potassium", "k+"],
        "unit": "mEq/L",
        "ref_low": 3.5,
        "ref_high": 5.1,
        "crit_low": 2.8,
        "crit_high": 6.0,
        "sop_ref": "SOP-LAB-003",
    },
    {
        "code": "NA",
        "name": "Serum Sodium (Na+)",
        "aliases": ["sodium", "serum sodium", "na+"],
        "unit": "mEq/L",
        "ref_low": 136.0,
        "ref_high": 145.0,
        "crit_low": 120.0,
        "crit_high": 160.0,
        "sop_ref": "SOP-LAB-003",
    },
    {
        "code": "CREAT",
        "name": "Serum Creatinine",
        "aliases": ["creatinine", "serum creatinine"],
        "unit": "mg/dL",
        "ref_low": 0.7,
        "ref_high": 1.3,
        "crit_low": None,
        "crit_high": 3.0,
        "sop_ref": "SOP-LAB-003",
    },
    {
        "code": "EGFR",
        "name": "eGFR",
        "aliases": ["egfr", "estimated gfr"],
        "unit": "mL/min/1.73m2",
        "ref_low": 60.0,
        "ref_high": 120.0,
        "crit_low": 20.0,
        "crit_high": None,
        "sop_ref": "SOP-LAB-003",
    },
    {
        "code": "BUN",
        "name": "Blood Urea Nitrogen (BUN)",
        "aliases": ["bun", "blood urea nitrogen", "urea"],
        "unit": "mg/dL",
        "ref_low": 15.0,
        "ref_high": 40.0,
        "crit_low": None,
        "crit_high": 80.0,
        "sop_ref": "SOP-LAB-003",
    },
    {
        "code": "HCO3",
        "name": "Bicarbonate (HCO3-)",
        "aliases": ["bicarbonate", "hco3"],
        "unit": "mEq/L",
        "ref_low": 22.0,
        "ref_high": 28.0,
        "crit_low": 15.0,
        "crit_high": 40.0,
        "sop_ref": "SOP-LAB-003",
    },
    {
        "code": "HBA1C",
        "name": "HbA1c",
        "aliases": ["hba1c", "a1c", "glycated hemoglobin"],
        "unit": "%",
        "ref_low": 4.0,
        "ref_high": 5.7,
        "crit_low": None,
        "crit_high": 10.0,
        "sop_ref": "SOP-LAB-003",
    },
    {
        "code": "FBS",
        "name": "Fasting Blood Glucose",
        "aliases": ["fasting glucose", "fasting blood sugar", "fbs", "fasting blood glucose"],
        "unit": "mg/dL",
        "ref_low": 70.0,
        "ref_high": 100.0,
        "crit_low": 50.0,
        "crit_high": 400.0,
        "sop_ref": "SOP-LAB-003",
    },
    {
        "code": "CHOL",
        "name": "Total Cholesterol",
        "aliases": ["total cholesterol", "cholesterol"],
        "unit": "mg/dL",
        "ref_low": 100.0,
        "ref_high": 200.0,
        "crit_low": None,
        "crit_high": 320.0,
        "sop_ref": "SOP-DAT-015",
    },
    {
        "code": "LDL",
        "name": "LDL Cholesterol",
        "aliases": ["ldl", "ldl cholesterol"],
        "unit": "mg/dL",
        "ref_low": 0.0,
        "ref_high": 100.0,
        "crit_low": None,
        "crit_high": 220.0,
        "sop_ref": "SOP-DAT-015",
    },
    {
        "code": "HDL",
        "name": "HDL Cholesterol",
        "aliases": ["hdl", "hdl cholesterol"],
        "unit": "mg/dL",
        "ref_low": 40.0,
        "ref_high": 90.0,
        "crit_low": None,
        "crit_high": None,
        "sop_ref": "SOP-DAT-015",
    },
    {
        "code": "TG",
        "name": "Triglycerides",
        "aliases": ["triglycerides", "tg"],
        "unit": "mg/dL",
        "ref_low": 0.0,
        "ref_high": 150.0,
        "crit_low": None,
        "crit_high": 500.0,
        "sop_ref": "SOP-DAT-015",
    },
    {
        "code": "AST",
        "name": "SGOT (AST)",
        "aliases": ["sgot", "ast"],
        "unit": "U/L",
        "ref_low": 0.0,
        "ref_high": 40.0,
        "crit_low": None,
        "crit_high": 400.0,
        "sop_ref": "SOP-DEN-011",
    },
    {
        "code": "ALT",
        "name": "SGPT (ALT)",
        "aliases": ["sgpt", "alt"],
        "unit": "U/L",
        "ref_low": 0.0,
        "ref_high": 40.0,
        "crit_low": None,
        "crit_high": 400.0,
        "sop_ref": "SOP-DEN-011",
    },
]

SAMPLE_REPORTS: dict[str, dict[str, Any]] = {
    "dengue_ns1": {
        "id": "dengue_ns1",
        "label": "Dengue NS1 + Thrombocytopenia",
        "subtitle": "Platelets 48,000 /uL, NS1 Positive, Elevated SGOT/SGPT",
        "severity_hint": "critical",
        "raw_text": (
            "Dengue NS1 Antigen: Positive\n"
            "Platelet Count: 48,000 /uL (Ref: 150,000 - 450,000)\n"
            "WBC: 3.2 x10^3/uL (Ref: 4.0 - 11.0)\n"
            "Hematocrit (PCV): 46.8 % (Ref: 36 - 46)\n"
            "SGOT (AST): 118 U/L (Ref: < 40)\n"
            "SGPT (ALT): 94 U/L (Ref: < 40)"
        ),
    },
    "diabetes_lipid": {
        "id": "diabetes_lipid",
        "label": "Uncontrolled Diabetes + Dyslipidemia",
        "subtitle": "HbA1c 9.4%, Fasting Glucose 214 mg/dL, LDL 162 mg/dL",
        "severity_hint": "high",
        "raw_text": (
            "HbA1c: 9.4 % (Ref: 4.0 - 5.7)\n"
            "Fasting Blood Glucose: 214 mg/dL (Ref: 70 - 100)\n"
            "Total Cholesterol: 248 mg/dL (Ref: < 200)\n"
            "LDL Cholesterol: 162 mg/dL (Ref: < 100)\n"
            "HDL Cholesterol: 36 mg/dL (Ref: > 40)\n"
            "Triglycerides: 285 mg/dL (Ref: < 150)"
        ),
    },
    "hyperkalemia_aki": {
        "id": "hyperkalemia_aki",
        "label": "Critical Hyperkalemia + Acute Kidney Injury",
        "subtitle": "Potassium 6.4 mEq/L, Creatinine 3.8 mg/dL, eGFR 18",
        "severity_hint": "critical",
        "raw_text": (
            "Serum Potassium (K+): 6.4 mEq/L (Ref: 3.5 - 5.1)\n"
            "Serum Creatinine: 3.8 mg/dL (Ref: 0.7 - 1.3)\n"
            "Blood Urea Nitrogen (BUN): 82 mg/dL (Ref: 15 - 40)\n"
            "eGFR: 18 mL/min/1.73m2 (Ref: > 60)\n"
            "Serum Sodium (Na+): 131 mEq/L (Ref: 136 - 145)\n"
            "Bicarbonate (HCO3-): 16 mEq/L (Ref: 22 - 28)"
        ),
    },
}

SOP_METADATA = {
    "SOP-DEN-011": {
        "id": "SOP-DEN-011",
        "title": "Dengue & Acute Febrile Illness Clinical Management Guideline",
        "version": "HospitalOS v1.0",
    },
    "SOP-LAB-003": {
        "id": "SOP-LAB-003",
        "title": "Critical Laboratory Value Reporting & TAT Escalation",
        "version": "HospitalOS v1.0",
    },
    "SOP-DAT-015": {
        "id": "SOP-DAT-015",
        "title": "Synthetic Data Usage & Clinical AI Safety Disclaimer",
        "version": "HospitalOS v1.0",
    },
}


def list_sample_reports() -> list[dict[str, Any]]:
    return [
        {
            "id": item["id"],
            "label": item["label"],
            "subtitle": item["subtitle"],
            "severity_hint": item["severity_hint"],
            "raw_text": item["raw_text"],
        }
        for item in SAMPLE_REPORTS.values()
    ]


def _classify_biomarker(rule: dict[str, Any], value: float) -> tuple[str, str, str]:
    ref_low = rule["ref_low"]
    ref_high = rule["ref_high"]
    crit_low = rule["crit_low"]
    crit_high = rule["crit_high"]

    if crit_low is not None and value <= crit_low:
        diff = round(ref_low - value, 2)
        return "critical", f"{diff:g} below normal lower limit (CRITICAL LOW)", "down"
    if crit_high is not None and value >= crit_high:
        diff = round(value - ref_high, 2)
        return "critical", f"{diff:g} above normal upper limit (CRITICAL HIGH)", "up"
    if ref_low is not None and value < ref_low:
        diff = round(ref_low - value, 2)
        return "low", f"{diff:g} below normal limit", "down"
    if ref_high is not None and value > ref_high:
        diff = round(value - ref_high, 2)
        return "high", f"{diff:g} above normal limit", "up"
    return "normal", "Within clinical reference range", "flat"


def parse_biomarkers_from_text(raw_text: str) -> tuple[list[dict[str, Any]], list[str]]:
    """Deterministically extract structured biomarkers and qualitative flags from raw lab text."""
    clean_text = normalize_indic_digits(raw_text or "")
    lines = [line.strip() for line in clean_text.splitlines() if line.strip()]
    found: dict[str, dict[str, Any]] = {}
    qualitative_flags: list[str] = []

    if re.search(r"dengue\s+ns1.*positive", clean_text, re.IGNORECASE):
        qualitative_flags.append("Dengue NS1 Antigen: Positive")

    for line in lines:
        lower = line.lower()
        for rule in BIOMARKER_RULES:
            if rule["code"] in found:
                continue
            if any(re.search(rf"\b{re.escape(alias)}\b", lower) for alias in rule["aliases"]):
                after_colon = line.split(":", 1)[1] if ":" in line else line
                num_match = re.search(r"(?:\d{1,3}(?:,\d{2,3})+|\d+)(?:\.\d+)?", after_colon)
                if not num_match:
                    continue
                val = float(num_match.group(0).replace(",", ""))
                status, delta_text, direction = _classify_biomarker(rule, val)
                found[rule["code"]] = {
                    "code": rule["code"],
                    "name": rule["name"],
                    "value": int(val) if val.is_integer() and val >= 100 else round(val, 2),
                    "unit": rule["unit"],
                    "ref_low": rule["ref_low"],
                    "ref_high": rule["ref_high"],
                    "crit_low": rule["crit_low"],
                    "crit_high": rule["crit_high"],
                    "status": status,
                    "delta_text": delta_text,
                    "delta_direction": direction,
                    "sop_ref": rule["sop_ref"],
                }

    severity_rank = {"critical": 0, "high": 1, "low": 2, "normal": 3}
    ordered = sorted(found.values(), key=lambda x: (severity_rank.get(x["status"], 4), x["name"]))
    return ordered, qualitative_flags


def _build_deterministic_explanation(
    biomarkers: list[dict[str, Any]],
    qualitative_flags: list[str],
    language: str,
    overall_severity: str,
) -> tuple[dict[str, Any], str]:
    critical_items = [b for b in biomarkers if b["status"] == "critical"]
    abnormal_items = [b for b in biomarkers if b["status"] in {"critical", "high", "low"}]
    all_summary = ", ".join(f"{b['name']} {b['value']} {b['unit']}" for b in biomarkers)
    crit_summary = ", ".join(f"{b['name']} {b['value']} {b['unit']}" for b in critical_items)
    abn_summary = ", ".join(f"{b['name']} {b['value']} {b['unit']}" for b in abnormal_items)

    if language == "te":
        if overall_severity == "critical":
            what_it_means = (
                f"అత్యవసర గమనిక: మీ ల్యాబ్ రిపోర్ట్ లో కీలకమైన అసాధారణ విలువలు ఉన్నాయి ({crit_summary}). "
                f"మొత్తం రిపోర్ట్ విలువలు: {all_summary}. వెంటనే డాక్టర్ లేదా ఎమర్జెన్సీ విభాగాన్ని సంప్రదించండి."
            )
            red_flags = [
                f"అత్యవసర విలువలు: {crit_summary} — వెంటనే ఆసుపత్రి ఎమర్జెన్సీ లేదా మీ డాక్టర్ ను కలవండి.",
                "తీవ్రమైన అలసట, ఛాతీ నొప్పి, శ్వాస తీసుకోవడంలో ఇబ్బంది, లేదా రక్తస్రావం ఉంటే ఆలస్యం చేయకండి.",
            ]
        elif abnormal_items:
            what_it_means = (
                f"మీ ల్యాబ్ రిపోర్ట్ లో కొన్ని విలువలు సాధారణ పరిధి కంటే భిన్నంగా ఉన్నాయి ({abn_summary}). "
                f"మొత్తం నమోదైన విలువలు: {all_summary}. వీటిని మీ డాక్టర్ తో చర్చించి తదుపరి చికిత్స ప్రణాళికను తెలుసుకోండి."
            )
            red_flags = [
                f"సాధారణ పరిధి దాటిన విలువలు: {abn_summary}.",
                "తలతిరగడం, తీవ్రమైన నీరసం లేదా కొత్త లక్షణాలు కనిపిస్తే వెంటనే డాక్టర్ ను సంప్రదించండి.",
            ]
        else:
            what_it_means = f"మీ ల్యాబ్ రిపోర్ట్ విలువలు ({all_summary}) సాధారణ పరిధిలో ఉన్నాయి. మీ డాక్టర్ సలహా ప్రకారం కొనసాగండి."
            red_flags = []

        if qualitative_flags:
            what_it_means = f"{' | '.join(qualitative_flags)}. " + what_it_means

        doctor_questions = [
            "ఈ ఫలితాల ఆధారంగా నా ప్రస్తుత మందులలో ఏమైనా మార్పులు అవసరమా?",
            "ఈ పరీక్షలను మళ్లీ ఎప్పుడు చేయించుకోవాలి?",
            "ఇంట్లో నేను ఏ లక్షణాల పట్ల అప్రమత్తంగా ఉండాలి?",
        ]
        next_steps = [
            "డాక్టర్ సలహా లేకుండా స్వయంగా నొప్పి నివారణ మాత్రలు (NSAIDs) లేదా కొత్త మందులు వేసుకోకండి.",
            "తగినంత మంచినీరు/ద్రవాలు తీసుకోండి మరియు ఈ రిపోర్ట్ తో మీ వైద్యుడిని సంప్రదించండి.",
        ]
        tts_script = f"{what_it_means} తదుపరి సూచనలు: {' '.join(next_steps)}"

    elif language == "hi":
        if overall_severity == "critical":
            what_it_means = (
                f"अत्यावश्यक सूचना: आपकी लैब रिपोर्ट में गंभीर असामान्य मान पाए गए हैं ({crit_summary})। "
                f"सभी दर्ज मान: {all_summary}। कृपया तुरंत डॉक्टर या इमरजेंसी विभाग से संपर्क करें।"
            )
            red_flags = [
                f"गंभीर मान: {crit_summary} — तुरंत अस्पताल या डॉक्टर को दिखाएं।",
                "सीने में दर्द, सांस फूलना, चक्कर आना या रक्तस्राव होने पर तुरंत इमरजेंसी में जाएं।",
            ]
        elif abnormal_items:
            what_it_means = (
                f"आपकी रिपोर्ट में कुछ मान सामान्य सीमा से बाहर हैं ({abn_summary})। "
                f"सभी मान: {all_summary}। आगे के उपचार के लिए अपने डॉक्टर से सलाह लें।"
            )
            red_flags = [f"असामान्य मान: {abn_summary}।"]
        else:
            what_it_means = f"आपकी लैब रिपोर्ट के मान ({all_summary}) सामान्य सीमा के भीतर हैं।"
            red_flags = []

        if qualitative_flags:
            what_it_means = f"{' | '.join(qualitative_flags)}. " + what_it_means

        doctor_questions = [
            "क्या इन परिणामों के आधार पर मेरी दवाओं में बदलाव की आवश्यकता है?",
            "मुझे अगली बार यह जांच कब करवानी चाहिए?",
        ]
        next_steps = [
            "डॉक्टर की सलाह के बिना कोई भी नई दवा या दर्द निवारक न लें।",
            "इस रिपोर्ट के साथ अपने चिकित्सक से फॉलो-अप करें।",
        ]
        tts_script = f"{what_it_means} अगले कदम: {' '.join(next_steps)}"

    else:
        if overall_severity == "critical":
            what_it_means = (
                f"URGENT ALERT: Your lab report contains critical values ({crit_summary}). "
                f"All recorded values: {all_summary}. Please seek immediate physician or emergency evaluation."
            )
            red_flags = [
                f"Critical thresholds breached: {crit_summary} — requires immediate clinical review.",
                "Do not delay emergency care if you experience bleeding, chest pain, severe weakness, or shortness of breath.",
            ]
        elif abnormal_items:
            what_it_means = (
                f"Your lab report shows out-of-range measurements ({abn_summary}). "
                f"Full panel values: {all_summary}. Review these with your physician to adjust your care plan."
            )
            red_flags = [f"Out-of-range values requiring follow-up: {abn_summary}."]
        else:
            what_it_means = f"All parsed lab measurements ({all_summary}) fall within standard reference intervals."
            red_flags = []

        if qualitative_flags:
            what_it_means = f"{' | '.join(qualitative_flags)}. " + what_it_means

        doctor_questions = [
            "Do my current medications or dosages need adjustment based on these results?",
            "When should I repeat these laboratory tests?",
            "What warning signs require immediate hospital evaluation?",
        ]
        next_steps = [
            "Avoid self-medicating with over-the-counter NSAIDs or supplements without clinician guidance.",
            "Bring this full lab report to your doctor for formal clinical interpretation.",
        ]
        tts_script = f"{what_it_means} Next steps: {' '.join(next_steps)}"

    return (
        {
            "what_it_means": what_it_means,
            "red_flags": red_flags,
            "doctor_questions": doctor_questions,
            "next_steps": next_steps,
        },
        tts_script,
    )


def _synthesize_with_groq_and_repair(
    biomarkers: list[dict[str, Any]],
    qualitative_flags: list[str],
    language: str,
    overall_severity: str,
) -> tuple[dict[str, Any], str, dict[str, Any], dict[str, Any]]:
    """Generate native-language patient explanation via Groq + Closed-Loop CL-NFV Verify-and-Repair."""
    lang_label = LANGUAGE_LABELS.get(language, "English")
    has_critical = overall_severity == "critical"

    system_prompt = (
        f"You are HospitalOS Clinical Patient Educator. Explain the parsed lab report clearly in {lang_label} "
        "for a patient and their family. STRICT RULES:\n"
        "1. Include EVERY numeric lab value from the provided JSON verbatim (use standard Western digits 0-9).\n"
        "2. Do NOT invent any new lab numbers, dosages, or percentages.\n"
        "3. If overall_severity is 'critical', NEVER say values are normal or nothing to worry about; emphasize urgent medical review.\n"
        "4. Return strict JSON with keys: what_it_means (string), red_flags (array of strings), "
        "doctor_questions (array of strings), next_steps (array of strings), tts_script (concise natural spoken paragraph in target language)."
    )

    facts_block = {
        "target_language": lang_label,
        "overall_severity": overall_severity,
        "qualitative_flags": qualitative_flags,
        "biomarkers": [
            {
                "name": b["name"],
                "value": b["value"],
                "unit": b["unit"],
                "status": b["status"],
                "ref_range": f"{b['ref_low']} - {b['ref_high']}",
            }
            for b in biomarkers
        ],
    }

    user_prompt = f"Structured lab data:\n{facts_block}"
    llm_meta = {"used_groq": False, "model": None, "latency_ms": 0.0, "repair_attempts": 0, "auto_repaired": False}

    if not is_groq_configured():
        exp, tts = _build_deterministic_explanation(biomarkers, qualitative_flags, language, overall_severity)
        combined = " ".join([exp["what_it_means"], *exp["red_flags"], *exp["next_steps"]])
        faith = verify_cross_lingual_numbers(biomarkers, combined, language)
        faith["auto_repaired"] = False
        faith["false_reassurance_blocked"] = False
        return exp, tts, faith, llm_meta

    for attempt in range(3):
        resp = groq_chat(system_prompt, user_prompt, json_mode=True, temperature=0.15, max_tokens=1200)
        llm_meta["latency_ms"] = round(llm_meta["latency_ms"] + resp.get("latency_ms", 0.0), 2)
        if not resp["ok"]:
            break
        llm_meta["used_groq"] = True
        llm_meta["model"] = resp["model"]

        try:
            import json
            parsed = json.loads(resp["content"])
            exp = {
                "what_it_means": str(parsed.get("what_it_means") or "").strip(),
                "red_flags": [str(x) for x in (parsed.get("red_flags") or []) if str(x).strip()],
                "doctor_questions": [str(x) for x in (parsed.get("doctor_questions") or []) if str(x).strip()],
                "next_steps": [str(x) for x in (parsed.get("next_steps") or []) if str(x).strip()],
            }
            tts_script = str(parsed.get("tts_script") or exp["what_it_means"]).strip()
            combined = " ".join([exp["what_it_means"], *exp["red_flags"], *exp["next_steps"]])
            faith = verify_cross_lingual_numbers(biomarkers, combined, language)
            false_reassure = check_false_reassurance(combined, has_critical)

            if faith["exact_parity"] and not false_reassure:
                faith["auto_repaired"] = attempt > 0
                faith["false_reassurance_blocked"] = False
                llm_meta["auto_repaired"] = attempt > 0
                llm_meta["repair_attempts"] = attempt
                return exp, tts_script, faith, llm_meta

            llm_meta["repair_attempts"] = attempt + 1
            repair_reasons = []
            if faith["missing_numbers"]:
                repair_reasons.append(f"Missing required source numbers: {faith['missing_numbers']}")
            if faith["flagged_numbers"]:
                repair_reasons.append(f"Remove unverified numbers: {faith['flagged_numbers']}")
            if faith["script_leakage_detected"]:
                repair_reasons.append("Remove any non-target foreign script characters.")
            if false_reassure:
                repair_reasons.append("CRITICAL VALUES PRESENT: remove all reassuring phrases like normal/no worry.")
            user_prompt = (
                f"Structured lab data:\n{facts_block}\n\n"
                f"VERIFIER REPAIR REQUIRED:\n" + "\n".join(repair_reasons) +
                "\nRegenerate the JSON fixing ONLY these violations while keeping every exact source number."
            )
        except Exception:
            break

    exp, tts = _build_deterministic_explanation(biomarkers, qualitative_flags, language, overall_severity)
    combined = " ".join([exp["what_it_means"], *exp["red_flags"], *exp["next_steps"]])
    faith = verify_cross_lingual_numbers(biomarkers, combined, language)
    faith["auto_repaired"] = True
    faith["false_reassurance_blocked"] = has_critical
    llm_meta["auto_repaired"] = True
    return exp, tts, faith, llm_meta


def interpret_medical_report(
    *,
    raw_text: str | None = None,
    sample_id: str | None = None,
    image_bytes: bytes | None = None,
    image_mime: str | None = None,
    target_language: str = "te",
    mode: str = "groq_verified",
) -> dict[str, Any]:
    """End-to-end Multilingual Patient Lab Report Interpreter with NABH Critical Gate & CL-NFV."""
    started = time.perf_counter()
    lang = target_language if target_language in {"te", "hi", "en"} else "te"
    source_type = "paste"
    vision_meta: dict[str, Any] | None = None

    if sample_id and sample_id in SAMPLE_REPORTS:
        source_type = "sample"
        text_to_parse = SAMPLE_REPORTS[sample_id]["raw_text"]
    elif image_bytes:
        source_type = "image_upload"
        vision_res = groq_vision_extract_report(image_bytes, image_mime or "image/jpeg")
        vision_meta = {
            "model": vision_res.get("model"),
            "latency_ms": vision_res.get("latency_ms", 0.0),
            "ok": vision_res.get("ok", False),
            "error": vision_res.get("error"),
        }
        if vision_res["ok"] and isinstance(vision_res.get("data"), dict):
            data = vision_res["data"]
            lines = []
            for t in data.get("tests") or []:
                lines.append(f"{t.get('name', '')}: {t.get('value', '')} {t.get('unit', '')}".strip())
            text_to_parse = "\n".join(lines) or str(data.get("raw_text") or "")
        else:
            text_to_parse = raw_text or ""
    else:
        text_to_parse = raw_text or ""

    biomarkers, qualitative_flags = parse_biomarkers_from_text(text_to_parse)
    if not biomarkers:
        return {
            "error": "No recognizable clinical lab values found. Try pasting lab lines (e.g., 'Platelet Count: 48,000 /uL') or choose one of the Indian sample reports.",
            "vision_meta": vision_meta,
        }

    statuses = {b["status"] for b in biomarkers}
    if "critical" in statuses:
        overall_severity = "critical"
    elif "high" in statuses or "low" in statuses:
        overall_severity = "high"
    else:
        overall_severity = "normal"

    ver_start = time.perf_counter()
    if mode == "deterministic_offline":
        explanation, tts_script = _build_deterministic_explanation(biomarkers, qualitative_flags, lang, overall_severity)
        combined = " ".join([explanation["what_it_means"], *explanation["red_flags"], *explanation["next_steps"]])
        faithfulness = verify_cross_lingual_numbers(biomarkers, combined, lang)
        faithfulness["auto_repaired"] = False
        faithfulness["false_reassurance_blocked"] = False
        llm_meta = {"used_groq": False, "model": None, "latency_ms": 0.0, "repair_attempts": 0, "auto_repaired": False}
    else:
        explanation, tts_script, faithfulness, llm_meta = _synthesize_with_groq_and_repair(
            biomarkers, qualitative_flags, lang, overall_severity
        )
    verifier_ms = round((time.perf_counter() - ver_start) * 1000.0, 2)
    faithfulness["verifier_latency_ms"] = verifier_ms

    sop_ids = list(dict.fromkeys([b["sop_ref"] for b in biomarkers] + ["SOP-DAT-015"]))
    sop_citations = [SOP_METADATA[sid] for sid in sop_ids if sid in SOP_METADATA]

    total_ms = round((time.perf_counter() - started) * 1000.0, 2)
    return {
        "report_id": f"rep_{uuid.uuid4().hex[:8]}",
        "source_type": source_type,
        "target_language": lang,
        "voice_name": VOICE_MAP[lang],
        "overall_severity": overall_severity,
        "qualitative_flags": qualitative_flags,
        "biomarkers": biomarkers,
        "explanation": explanation,
        "tts_script": tts_script,
        "faithfulness": faithfulness,
        "sop_citations": sop_citations,
        "pipeline_trace": {
            "mode": mode,
            "groq_used": llm_meta["used_groq"],
            "groq_model": llm_meta["model"],
            "llm_latency_ms": llm_meta["latency_ms"],
            "repair_attempts": llm_meta["repair_attempts"],
            "auto_repaired": llm_meta["auto_repaired"],
            "vision_meta": vision_meta,
            "total_latency_ms": total_ms,
        },
    }


def verbalize_for_tts(text: str, language: str = "te") -> str:
    """Convert fragile lab symbols into clean spoken phrases before calling edge-tts."""
    out = text
    if language == "te":
        replacements = [
            ("/uL", " ప్రతి మైక్రోలీటర్ కు "),
            ("/µL", " ప్రతి మైక్రోలీటర్ కు "),
            ("mg/dL", " మిల్లీగ్రామ్ పర్ డెసిలీటర్ "),
            ("mEq/L", " మిల్లీ ఈక్వివలెంట్స్ పర్ లీటర్ "),
            ("g/dL", " గ్రామ్స్ పర్ డెసిలీటర్ "),
            ("U/L", " యూనిట్స్ పర్ లీటర్ "),
            ("<", " కంటే తక్కువ "),
            (">", " కంటే ఎక్కువ "),
            ("%", " శాతం "),
        ]
    elif language == "hi":
        replacements = [
            ("/uL", " प्रति माइक्रोलीटर "),
            ("mg/dL", " मिलीग्राम प्रति डेसीलीटर "),
            ("mEq/L", " मिलीइक्विवेलेंट प्रति लीटर "),
            ("g/dL", " ग्राम प्रति डेसीलीटर "),
            ("<", " से कम "),
            (">", " से अधिक "),
            ("%", " प्रतिशत "),
        ]
    else:
        replacements = [
            ("/uL", " per microliter "),
            ("mg/dL", " milligrams per deciliter "),
            ("mEq/L", " milliequivalents per liter "),
            ("g/dL", " grams per deciliter "),
            ("<", " less than "),
            (">", " greater than "),
            ("%", " percent "),
        ]
    for old, new in replacements:
        out = out.replace(old, new)
    return re.sub(r"\s+", " ", out).strip()
