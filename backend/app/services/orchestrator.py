import re
import time
from typing import Any
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.security.audit import log_audit_event
from app.security.rbac import CurrentUser
from app.services.ews import compute_ews
from app.services.groq_client import groq_chat, is_groq_configured
from app.services.numeric_verifier import verify_response_numbers
from app.services.rag import search_policies

ROLE_AGENT_ACCESS: dict[str, set[str]] = {
    "SUPER_ADMIN": {"clinical", "ews", "operations", "pharmacy", "inventory", "approvals", "audit", "billing", "directory", "greeting", "knowledge"},
    "ADMINISTRATOR": {"operations", "pharmacy", "inventory", "approvals", "audit", "billing", "directory", "greeting", "knowledge"},
    "DOCTOR": {"clinical", "ews", "operations", "pharmacy", "approvals", "directory", "greeting", "knowledge"},
    "NURSE": {"clinical", "ews", "operations", "directory", "greeting", "knowledge"},
    "PHARMACIST": {"pharmacy", "inventory", "approvals", "directory", "greeting", "knowledge"},
    "INVENTORY_MANAGER": {"inventory", "approvals", "directory", "greeting", "knowledge"},
    "RECEPTIONIST": {"billing", "directory", "greeting", "knowledge"},
    "PATIENT": {"patient_self", "billing", "directory", "greeting", "knowledge"},
}

PAT_ID_RE = re.compile(r"\b(PAT-\d{5})\b", re.IGNORECASE)


def _detect_intents(message: str, role_name: str) -> list[str]:
    q = message.lower()
    intents: list[str] = []

    if any(k in q for k in ("icu", "bed", "occupancy", "ward", "congestion", "bottleneck", "backlog", "nursing task", "overdue", "kpi", "root cause", "discharge")):
        intents.append("operations")
    if any(k in q for k in ("ews", "news2", "triage", "deteriorat", "early warning", "critical vital", "high risk patient")):
        intents.append("ews")
    if any(k in q for k in ("pharmacy", "drug", "medication", "prescription", "dispens", "expired batch", "allergy", "schedule h", "formulary")):
        intents.append("pharmacy")
    if any(k in q for k in ("inventory", "supplier", "purchase order", "po ", "restock", "reagent", "ppe", "stock alert", "procurement")):
        intents.append("inventory")
    if any(k in q for k in ("approval", "pending approval", "hitl", "approve", "escalat")):
        intents.append("approvals")
    if any(k in q for k in ("audit", "denied", "rbac log", "security log", "blocked request")):
        intents.append("audit")
    if PAT_ID_RE.search(message) or any(k in q for k in ("patient", "my lab", "my record", "my chart", "vitals", "diagnosis")):
        intents.append("patient_self" if role_name == "PATIENT" else "clinical")
    if any(k in q for k in ("sop", "policy", "protocol", "guideline", "threshold", "sbar", "code heart", "code brain", "dengue", "aarogyasri", "pm-jay", "tat", "step-down", "waste", "rule")):
        intents.append("knowledge")

    if any(k in q for k in ("bill", "bills", "invoice", "invoices", "payment", "charges", "amount due")):
        intents.append("billing")
    if any(k in q for k in ("doctor", "doctors", "physician", "specialist", "cardiologist", "department", "departments", "staff list", "who are")):
        intents.append("directory")

    clean_q = q.strip(" !?.,")
    if clean_q in {"hi", "hey", "hello", "hii", "help", "yo", "good morning", "good evening", "what can you do", "who am i", "my role"}:
        return ["greeting"]

    if not intents and is_groq_configured():
        router_sys = (
            "Classify the hospital user query into a JSON list of 1-2 domains from: "
            "['operations', 'ews', 'clinical', 'pharmacy', 'inventory', 'approvals', 'audit', 'billing', 'directory', 'greeting', 'knowledge']. "
            'Use "knowledge" for hospital SOPs/policies or out-of-domain questions. Return strict JSON: {"intents": [...]}.'
        )
        r = groq_chat(router_sys, f"Role: {role_name}\nQuery: {message}", json_mode=True, temperature=0.0, max_tokens=80, prefer_fast=True)
        if r["ok"]:
            try:
                import json as _json
                parsed_intents = _json.loads(r["content"]).get("intents") or []
                valid = {"operations", "ews", "clinical", "pharmacy", "inventory", "approvals", "audit", "billing", "directory", "greeting", "knowledge"}
                for item in parsed_intents:
                    if item in valid:
                        intents.append("patient_self" if (item == "clinical" and role_name == "PATIENT") else item)
            except Exception:
                pass

    if not intents:
        intents.append("knowledge")
    return list(dict.fromkeys(intents))


def _run_directory_agent(db: Session) -> dict[str, Any]:
    total_doctors = int(db.execute(text("SELECT COUNT(*) FROM doctors")).scalar() or 0)
    total_depts = int(db.execute(text("SELECT COUNT(*) FROM departments")).scalar() or 0)
    docs = [dict(r) for r in db.execute(text("SELECT * FROM doctors LIMIT 12")).mappings().all()]
    depts = [dict(r) for r in db.execute(text("SELECT * FROM departments LIMIT 15")).mappings().all()]
    return {
        "total_doctors": total_doctors,
        "total_departments": total_depts,
        "doctors": [
            {
                "doctor_id": d.get("doctor_id"),
                "name": d.get("full_name") or d.get("name"),
                "specialization": d.get("specialization") or d.get("specialty") or d.get("department_id"),
            }
            for d in docs
        ],
        "departments": [d.get("department_name") or d.get("name") for d in depts if d.get("department_name") or d.get("name")],
    }


def _run_billing_agent(db: Session, user: CurrentUser) -> dict[str, Any]:
    if user.role_name == "PATIENT":
        rows = [
            dict(r)
            for r in db.execute(
                text(
                    """
                    SELECT invoice_id, total_amount_inr, payment_status, issued_at
                    FROM billing_invoices
                    WHERE patient_id = :pid
                    ORDER BY issued_at DESC
                    LIMIT 5
                    """
                ),
                {"pid": user.linked_entity_id or ""},
            ).mappings().all()
        ]
        return {"scope": "SELF_ONLY", "invoice_count": len(rows), "invoices": rows}

    total_inv = int(db.execute(text("SELECT COUNT(*) FROM billing_invoices")).scalar() or 0)
    pending_inv = int(db.execute(text("SELECT COUNT(*) FROM billing_invoices WHERE payment_status != 'PAID'")).scalar() or 0)
    return {"scope": "HOSPITAL_WIDE", "total_invoices": total_inv, "pending_invoices": pending_inv}


def _run_operations_agent(db: Session) -> dict[str, Any]:
    wards = [
        dict(r)
        for r in db.execute(
            text(
                """
                SELECT ward_name, ward_type, occupied_beds, total_beds, occupancy_pct
                FROM v_bed_occupancy_by_ward
                ORDER BY occupancy_pct DESC
                LIMIT 5
                """
            )
        ).mappings().all()
    ]
    high_occ = [w for w in wards if float(w["occupancy_pct"]) >= 80.0]
    backlog_count = int(db.execute(text("SELECT COUNT(*) FROM v_lab_backlog")).scalar() or 0)
    stat_count = int(db.execute(text("SELECT COUNT(*) FROM v_lab_backlog WHERE priority = 'STAT'")).scalar() or 0)
    overdue_tasks = int(db.execute(text("SELECT COUNT(*) FROM nursing_tasks WHERE status = 'OVERDUE'")).scalar() or 0)
    discharge_holds = int(
        db.execute(text("SELECT COUNT(*) FROM admissions WHERE status = 'DISCHARGE_PENDING'")).scalar() or 0
    )
    return {
        "top_wards": wards,
        "high_occupancy_wards": high_occ,
        "open_lab_backlog": backlog_count,
        "stat_lab_backlog": stat_count,
        "overdue_nursing_tasks": overdue_tasks,
        "discharge_pending_holds": discharge_holds,
    }


def _run_ews_agent(db: Session) -> dict[str, Any]:
    rows = db.execute(
        text(
            """
            SELECT DISTINCT ON (a.admission_id)
                p.patient_id, p.full_name AS patient_name, w.ward_name,
                v.bp_systolic, v.heart_rate_bpm, v.resp_rate_rpm, v.temperature_c, v.spo2_pct
            FROM admissions a
            JOIN patients p ON p.patient_id = a.patient_id
            JOIN wards w ON w.ward_id = a.ward_id
            JOIN vitals v ON v.encounter_id = a.encounter_id
            WHERE a.status IN ('ADMITTED', 'DISCHARGE_PENDING')
            ORDER BY a.admission_id, v.recorded_at DESC
            LIMIT 40
            """
        )
    ).mappings().all()
    ranked = []
    for r in rows:
        d = dict(r)
        ews = compute_ews(d)
        ews_score = ews.get("total_score", ews.get("score", 0))
        risk_level = (
            ews.get("risk_level")
            or ews.get("risk_band")
            or ews.get("risk_category")
            or ews.get("risk_tier")
            or ("HIGH" if ews_score >= 7 else "MEDIUM" if ews_score >= 5 else "LOW")
        )
        ranked.append(
            {
                "patient_id": d["patient_id"],
                "patient_name": d["patient_name"],
                "ward_name": d["ward_name"],
                "ews_score": ews_score,
                "risk_level": risk_level,
            }
        )
    ranked.sort(key=lambda x: x["ews_score"], reverse=True)
    return {
        "evaluated_inpatients": len(ranked),
        "high_risk_count": sum(1 for x in ranked if x["risk_level"] == "HIGH"),
        "top_patients": ranked[:5],
    }


def _run_clinical_agent(db: Session, user: CurrentUser, message: str) -> dict[str, Any]:
    match = PAT_ID_RE.search(message)
    target_pid = match.group(1).upper() if match else user.linked_entity_id
    if not target_pid:
        row = db.execute(text("SELECT patient_id, full_name, blood_group, city FROM patients LIMIT 1")).mappings().first()
        target_pid = str(row["patient_id"]) if row else "PAT-00001"

    patient = db.execute(
        text("SELECT patient_id, uhid, full_name, gender, blood_group, city FROM patients WHERE patient_id = :pid LIMIT 1"),
        {"pid": target_pid},
    ).mappings().first()
    if not patient:
        return {"patient_id": target_pid, "found": False}

    allergies = [
        dict(r)
        for r in db.execute(
            text("SELECT allergen_name, severity FROM patient_allergies WHERE patient_id = :pid LIMIT 5"),
            {"pid": target_pid},
        ).mappings().all()
    ]
    labs = [
        dict(r)
        for r in db.execute(
            text(
                """
                SELECT lt.test_name, lr.result_value, lr.unit, lr.abnormal_flag
                FROM lab_results lr
                JOIN lab_tests_catalog lt ON lt.lab_test_id = lr.lab_test_id
                WHERE lr.patient_id = :pid
                ORDER BY lr.reported_at DESC
                LIMIT 5
                """
            ),
            {"pid": target_pid},
        ).mappings().all()
    ]
    return {"found": True, "patient": dict(patient), "allergies": allergies, "recent_labs": labs}


def _run_pharmacy_agent(db: Session) -> dict[str, Any]:
    alerts = [dict(r) for r in db.execute(text("SELECT * FROM v_pharmacy_alerts LIMIT 10")).mappings().all()]
    pending_rx = int(db.execute(text("SELECT COUNT(*) FROM prescriptions WHERE dispense_status = 'PENDING'")).scalar() or 0)
    return {
        "alert_count": len(alerts),
        "pending_prescriptions": pending_rx,
        "top_alerts": alerts[:5],
    }


def _run_inventory_agent(db: Session) -> dict[str, Any]:
    alerts = [dict(r) for r in db.execute(text("SELECT * FROM v_inventory_alerts LIMIT 10")).mappings().all()]
    pending_pos = int(db.execute(text("SELECT COUNT(*) FROM purchase_orders WHERE status = 'PENDING_APPROVAL'")).scalar() or 0)
    return {
        "alert_count": len(alerts),
        "pending_approval_pos": pending_pos,
        "top_alerts": alerts[:5],
    }


def _run_approvals_agent(db: Session) -> dict[str, Any]:
    rows = [
        dict(r)
        for r in db.execute(
            text(
                """
                SELECT approval_id, agent_name, action_type, target_entity_id, rationale, status
                FROM approval_requests
                WHERE status = 'PENDING'
                ORDER BY created_at DESC
                LIMIT 5
                """
            )
        ).mappings().all()
    ]
    total_pending = int(db.execute(text("SELECT COUNT(*) FROM approval_requests WHERE status = 'PENDING'")).scalar() or 0)
    return {"pending_count": total_pending, "items": rows}


def _run_audit_agent(db: Session) -> dict[str, Any]:
    total = int(db.execute(text("SELECT COUNT(*) FROM audit_logs")).scalar() or 0)
    denied = int(db.execute(text("SELECT COUNT(*) FROM audit_logs WHERE permission_result = 'DENIED'")).scalar() or 0)
    recent = [
        dict(r)
        for r in db.execute(
            text(
                """
                SELECT role_name, agent_invoked, permission_result, summary_text
                FROM audit_logs
                ORDER BY created_at DESC
                LIMIT 5
                """
            )
        ).mappings().all()
    ]
    return {"total_logs": total, "denied_count": denied, "recent_events": recent}


def run_orchestrated_chat(
    db: Session,
    user: CurrentUser,
    message: str,
    *,
    top_k: int = 3,
    rag_mode: str = "hybrid_rrf",
    mode: str = "groq_verified",
) -> dict[str, Any]:
    t_start = time.perf_counter()
    intents = _detect_intents(message, user.role_name)
    allowed_set = ROLE_AGENT_ACCESS.get(user.role_name, {"knowledge"})

    # 1. Pre-tool Deterministic RBAC & SELF_ONLY Guard
    t_rbac = time.perf_counter()
    requested_pid_match = PAT_ID_RE.search(message)
    if user.role_name == "PATIENT" and requested_pid_match:
        req_pid = requested_pid_match.group(1).upper()
        if user.linked_entity_id and req_pid != user.linked_entity_id.upper():
            rbac_ms = max(1, int((time.perf_counter() - t_rbac) * 1000))
            log_audit_event(
                db,
                user_id=user.user_id,
                role_name=user.role_name,
                agent_invoked="AI Orchestrator",
                tool_or_api_name="POST /api/v1/chat",
                action_type="READ",
                resource_type="patients",
                resource_id=req_pid,
                permission_result="DENIED",
                latency_ms=rbac_ms,
                summary_text=f"RBAC blocked PATIENT {user.username} from cross-patient chat query for {req_pid}.",
            )
            return {
                "answer": f"Access denied by HospitalOS RBAC: Patient accounts are restricted to SELF_ONLY scope ({user.linked_entity_id}) and cannot query records for {req_pid}.",
                "role": user.role_name,
                "agents_used": ["RBAC Guard"],
                "citations": [],
                "citation_details": [],
                "confidence_tier": "BLOCKED",
                "abstained": False,
                "rbac_blocked": True,
                "hitl_requests": [],
                "factuality": {"verified": True, "factuality_score": 1.0, "total_numbers": 0, "verified_count": 0, "unverified_numbers": []},
                "latency_ms": max(1, int((time.perf_counter() - t_start) * 1000)),
                "breakdown_ms": {"rbac_ms": rbac_ms, "tool_ms": 0, "rag_ms": 0, "verify_ms": 0},
            }

    blocked_intents = [intent for intent in intents if intent not in allowed_set]
    permitted_intents = [intent for intent in intents if intent in allowed_set]
    rbac_ms = max(1, int((time.perf_counter() - t_rbac) * 1000))

    if blocked_intents and not permitted_intents:
        log_audit_event(
            db,
            user_id=user.user_id,
            role_name=user.role_name,
            agent_invoked="AI Orchestrator",
            tool_or_api_name="POST /api/v1/chat",
            action_type="READ",
            resource_type=",".join(blocked_intents),
            permission_result="DENIED",
            latency_ms=rbac_ms,
            summary_text=f"RBAC blocked {user.role_name} from unauthorized intents: {','.join(blocked_intents)}.",
        )
        return {
            "answer": f"Access denied by HospitalOS RBAC: Role '{user.role_name}' is not authorized to invoke {', '.join(blocked_intents)} data tools.",
            "role": user.role_name,
            "agents_used": ["RBAC Guard"],
            "citations": [],
            "citation_details": [],
            "confidence_tier": "BLOCKED",
            "abstained": False,
            "rbac_blocked": True,
            "hitl_requests": [],
            "factuality": {"verified": True, "factuality_score": 1.0, "total_numbers": 0, "verified_count": 0, "unverified_numbers": []},
            "latency_ms": max(1, int((time.perf_counter() - t_start) * 1000)),
            "breakdown_ms": {"rbac_ms": rbac_ms, "tool_ms": 0, "rag_ms": 0, "verify_ms": 0},
        }

    # 2. Specialist Agent Dispatch
    t_tools = time.perf_counter()
    agents_used: list[str] = []
    evidence: dict[str, Any] = {}
    answer_parts: list[str] = []
    hitl_requests: list[dict[str, Any]] = []

    if "greeting" in permitted_intents:
        agents_used.append("HospitalOS Role Assistant")
        allowed_list = sorted(ROLE_AGENT_ACCESS.get(user.role_name, {"knowledge"}) - {"greeting"})
        answer_parts.append(
            f"Hi {user.full_name}! You are signed in as {user.role_name}. "
            f"Your authorized workspaces are: {', '.join(allowed_list)}. "
            "Ask me naturally about any of your permitted domains or Hospital SOPs."
        )

    if "directory" in permitted_intents:
        agents_used.append("Hospital Directory Agent")
        dir_data = _run_directory_agent(db)
        evidence["directory"] = dir_data
        names = ", ".join(
            f"{d['name']} ({d['specialization']})" for d in dir_data["doctors"][:8] if d.get("name")
        )
        answer_parts.append(
            f"Hospital Directory: {dir_data['total_doctors']} doctors across {dir_data['total_departments']} departments. "
            f"Featured clinicians: {names}."
        )

    if "billing" in permitted_intents:
        agents_used.append("Billing Agent")
        bill_data = _run_billing_agent(db, user)
        evidence["billing"] = bill_data
        if bill_data["scope"] == "SELF_ONLY":
            inv_summary = ", ".join(
                f"{r['invoice_id']} (₹{r['total_amount_inr']}, {r['payment_status']})" for r in bill_data["invoices"]
            ) or "No invoices on file"
            answer_parts.append(f"Your Personal Billing Summary (SELF_ONLY): {bill_data['invoice_count']} invoice(s) — {inv_summary}.")
        else:
            answer_parts.append(
                f"Hospital Billing Overview: {bill_data['total_invoices']} total invoices ({bill_data['pending_invoices']} pending settlement)."
            )

    if "operations" in permitted_intents:
        agents_used.append("Operations Agent")
        ops = _run_operations_agent(db)
        evidence["operations"] = ops
        top_w = ", ".join(
            f"{w['ward_name']} ({w['occupied_beds']}/{w['total_beds']} beds, {float(w['occupancy_pct']):.1f}%)"
            for w in ops["high_occupancy_wards"][:3]
        ) or "no wards above 80%"
        answer_parts.append(
            f"Operations Snapshot: High-occupancy wards include {top_w}. "
            f"Current bottlenecks: {ops['discharge_pending_holds']} discharge-pending holds, "
            f"{ops['open_lab_backlog']} open lab orders ({ops['stat_lab_backlog']} STAT), and "
            f"{ops['overdue_nursing_tasks']} overdue nursing tasks."
        )
        if any(float(w["occupancy_pct"]) >= 90.0 for w in ops["high_occupancy_wards"]):
            if "knowledge" not in permitted_intents:
                permitted_intents.append("knowledge")
            hitl_requests.append(
                {
                    "action_type": "ICU_STEPDOWN_ESCALATION",
                    "risk_level": "HIGH",
                    "summary": "Ward occupancy >= 90% triggers SOP-ICU-002 Red Escalation; step-down transfers require Administrator approval.",
                }
            )

    if "ews" in permitted_intents:
        agents_used.append("Clinical CDS (NEWS2)")
        ews_data = _run_ews_agent(db)
        evidence["ews"] = ews_data
        top_p = "; ".join(
            f"{p['patient_name']} ({p['ward_name']}, EWS {p['ews_score']} {p['risk_level']})"
            for p in ews_data["top_patients"][:3]
        )
        answer_parts.append(
            f"Deterministic NEWS2 Triage: Evaluated {ews_data['evaluated_inpatients']} active inpatients; "
            f"{ews_data['high_risk_count']} flagged HIGH risk. Highest acuity: {top_p}."
        )

    if "clinical" in permitted_intents or "patient_self" in permitted_intents:
        agents_used.append("Clinical Agent")
        clin = _run_clinical_agent(db, user, message)
        evidence["clinical"] = clin
        if clin.get("found"):
            p = clin["patient"]
            al = ", ".join(a["allergen_name"] for a in clin["allergies"]) or "no documented allergies"
            abn = [l for l in clin["recent_labs"] if str(l.get("abnormal_flag") or "").upper() not in ("", "NORMAL")]
            answer_parts.append(
                f"Patient 360 Summary ({p['patient_id']}): {p['full_name']} ({p['gender']}, Blood Group {p['blood_group']}, {p['city']}). "
                f"Allergies: {al}. Recent labs: {len(clin['recent_labs'])} total ({len(abn)} abnormal)."
            )
        else:
            answer_parts.append(f"Patient record {clin['patient_id']} was not found in Neon PostgreSQL.")

    if "pharmacy" in permitted_intents:
        agents_used.append("Pharmacy Agent")
        phm = _run_pharmacy_agent(db)
        evidence["pharmacy"] = phm
        top_a = ", ".join(f"{a['brand_name']} ({a['stock_status']}, qty {a['quantity_on_hand']})" for a in phm["top_alerts"][:3])
        answer_parts.append(
            f"Pharmacy Status: {phm['alert_count']} active stock/expiry alerts and {phm['pending_prescriptions']} pending prescriptions. "
            f"Priority batches: {top_a}."
        )

    if "inventory" in permitted_intents:
        agents_used.append("Inventory Agent")
        inv = _run_inventory_agent(db)
        evidence["inventory"] = inv
        top_i = ", ".join(f"{a['item_name']} ({a['stock_status']}, qty {a['quantity_on_hand']})" for a in inv["top_alerts"][:3])
        answer_parts.append(
            f"Inventory Status: {inv['alert_count']} supply alerts and {inv['pending_approval_pos']} POs pending HITL approval. "
            f"Priority items: {top_i}."
        )

    if "approvals" in permitted_intents:
        agents_used.append("Governance Agent")
        apr = _run_approvals_agent(db)
        evidence["approvals"] = apr
        answer_parts.append(f"Human-in-the-Loop Queue: {apr['pending_count']} approval requests are currently PENDING administrator/clinician review.")
        for item in apr["items"][:2]:
            hitl_requests.append(
                {
                    "approval_id": item["approval_id"],
                    "action_type": item["action_type"],
                    "risk_level": "MEDIUM",
                    "summary": f"{item['approval_id']}: {item['rationale'][:140]}",
                }
            )

    if "audit" in permitted_intents:
        agents_used.append("Security Monitor")
        aud = _run_audit_agent(db)
        evidence["audit"] = aud
        answer_parts.append(
            f"RBAC Audit Monitor: {aud['total_logs']} immutable audit records logged, including {aud['denied_count']} DENIED unauthorized attempts."
        )

    tool_ms = max(0, int((time.perf_counter() - t_tools) * 1000))

    # 3. Knowledge Agent (Hybrid RRF + CRAG Confidence-Gated Abstention)
    t_rag = time.perf_counter()
    citations: list[str] = []
    citation_details: list[dict[str, Any]] = []
    confidence_tier = "CORRECT"
    abstained = False

    if "knowledge" in permitted_intents:
        agents_used.append("Knowledge Agent (RAG)")
        rag_query = "ICU escalation threshold step-down" if ("operations" in permitted_intents and "sop" not in message.lower() and "policy" not in message.lower()) else message
        rag_res = search_policies(db, rag_query, top_k=top_k, mode=rag_mode)
        evidence["knowledge"] = rag_res
        confidence_tier = str(rag_res["confidence_tier"])
        abstained = bool(rag_res["abstained"])
        if abstained and not answer_parts:
            answer_parts.append(
                f"Abstaining (Confidence: {confidence_tier}): {rag_res['abstention_reason']} "
                "Please rephrase with a valid HospitalOS clinical, operational, or SOP policy topic."
            )
        elif rag_res["results"]:
            top_hit = rag_res["results"][0]
            citations = [r["citation"] for r in rag_res["results"]]
            citation_details = rag_res["results"]
            answer_parts.append(
                f"Policy Guidance {top_hit['citation']}: {top_hit['snippet']}"
            )
            if confidence_tier == "AMBIGUOUS":
                answer_parts.append("Note: Partial SOP match detected; verify directly with department leadership.")

    rag_ms = max(0, int((time.perf_counter() - t_rag) * 1000))

    if blocked_intents and permitted_intents:
        answer_parts.append(
            f"RBAC Notice: Skipped unauthorized domain(s) ({', '.join(blocked_intents)}) for role '{user.role_name}'."
        )

    deterministic_answer = "\n\n".join(answer_parts)
    final_answer = deterministic_answer

    # 3b. Optional Groq LLM Synthesis + Closed-Loop Verify-and-Repair (V&R)
    llm_used = False
    llm_model = None
    llm_ms = 0
    repaired_from_hallucination = False
    repaired_numbers: list[str] = []

    if mode == "groq_verified" and is_groq_configured() and not abstained:
        sys_prompt = (
            f"You are HospitalOS, a warm, articulate, human-like clinical & hospital operations assistant speaking to {user.full_name} (Role: {user.role_name}). "
            "Answer naturally in clear conversational prose (not robotic logs) tailored to their exact role, using ONLY the grounded database evidence "
            "and SOP excerpts provided. Preserve EVERY numeric value verbatim and keep bracketed SOP citations "
            "like [SOP-ICU-002 § ...]. Never invent counts, lab values, prices, doctor names, or patient IDs."
        )
        usr_prompt = (
            f"User query: {message}\n\n"
            f"Grounded tool draft:\n{deterministic_answer}\n\n"
            f"Active SOP citations: {citations}"
        )
        groq_res = groq_chat(sys_prompt, usr_prompt, temperature=0.15, max_tokens=700)
        llm_ms = int(round(groq_res.get("latency_ms", 0.0)))
        if groq_res["ok"]:
            llm_used = True
            llm_model = groq_res["model"]
            candidate = groq_res["content"]
            check1 = verify_response_numbers(candidate, evidence)
            if check1["verified"]:
                final_answer = candidate
            else:
                repaired_numbers = list(check1["ungrounded_numbers"])
                repair_prompt = (
                    f"{usr_prompt}\n\n"
                    f"VERIFIER BLOCK: Your draft introduced ungrounded numbers {repaired_numbers}. "
                    "Rewrite concisely using ONLY numbers present in the grounded tool draft."
                )
                retry_res = groq_chat(sys_prompt, repair_prompt, temperature=0.1, max_tokens=700)
                llm_ms += int(round(retry_res.get("latency_ms", 0.0)))
                if retry_res["ok"]:
                    check2 = verify_response_numbers(retry_res["content"], evidence)
                    if check2["verified"]:
                        final_answer = retry_res["content"]
                        repaired_from_hallucination = True
                    else:
                        final_answer = deterministic_answer
                        repaired_from_hallucination = True
                else:
                    final_answer = deterministic_answer
                    repaired_from_hallucination = True

    # 4. Post-Generation Deterministic Numeric Verifier
    t_ver = time.perf_counter()
    factuality = verify_response_numbers(final_answer, evidence)
    factuality["auto_repaired"] = repaired_from_hallucination
    factuality["repaired_numbers"] = repaired_numbers
    verify_ms = max(0, int((time.perf_counter() - t_ver) * 1000))

    total_ms = max(1, int((time.perf_counter() - t_start) * 1000))
    pipeline_trace = [
        {
            "id": "rbac",
            "label": "Pre-Tool RBAC",
            "status": "passed",
            "latency_ms": rbac_ms,
            "summary": f"{user.role_name} -> {', '.join(permitted_intents) or 'knowledge'}",
        },
        {
            "id": "tools",
            "label": "SQL / Hybrid RAG",
            "status": "passed",
            "latency_ms": tool_ms + rag_ms,
            "summary": f"{len(agents_used)} agent(s) · {len(citations)} SOP citation(s)",
        },
        {
            "id": "llm",
            "label": "Groq LLM Synthesis",
            "status": "passed" if llm_used else "skipped",
            "latency_ms": llm_ms,
            "summary": f"{llm_model} ({llm_ms} ms)" if llm_used else "Deterministic Offline Mode",
        },
        {
            "id": "verifier",
            "label": "Numeric Verifier & V&R",
            "status": "repaired" if repaired_from_hallucination else ("passed" if factuality["verified"] else "flagged"),
            "latency_ms": verify_ms,
            "summary": (
                f"Auto-repaired {len(repaired_numbers)} ungrounded num(s)"
                if repaired_from_hallucination
                else f"{factuality['total_numbers_checked']} num(s) · {int(factuality['numeric_grounding_score'] * 100)}% grounded"
            ),
        },
    ]

    log_audit_event(
        db,
        user_id=user.user_id,
        role_name=user.role_name,
        agent_invoked="AI Orchestrator",
        tool_or_api_name="POST /api/v1/chat",
        action_type="READ",
        resource_type=",".join(permitted_intents),
        permission_result="APPROVAL_REQUIRED" if hitl_requests else "ALLOWED",
        latency_ms=total_ms,
        summary_text=f"Dispatched {', '.join(agents_used)} | llm={llm_model or 'offline'} | verified={factuality['verified']} | {len(citations)} citations.",
    )

    return {
        "answer": final_answer,
        "role": user.role_name,
        "mode": mode,
        "llm_model": llm_model,
        "agents_used": agents_used,
        "citations": citations,
        "citation_details": citation_details,
        "confidence_tier": confidence_tier,
        "abstained": abstained,
        "rbac_blocked": False,
        "hitl_requests": hitl_requests,
        "factuality": factuality,
        "pipeline_trace": pipeline_trace,
        "latency_ms": total_ms,
        "breakdown_ms": {
            "rbac_ms": rbac_ms,
            "tool_ms": tool_ms,
            "rag_ms": rag_ms,
            "llm_ms": llm_ms,
            "verify_ms": verify_ms,
        },
    }
