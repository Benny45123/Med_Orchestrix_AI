# HospitalOS RBAC, Human-in-the-Loop & Audit Governance

## Role-Based Access Control (RBAC)
- AI agents inherit the authenticated user's role strictly; privilege escalation is prohibited.
- **Patients** can only access their own records (`SELF_ONLY`).
- **Receptionists** cannot view clinical notes, diagnoses, or lab results.

## Mandatory Human Approval
AI agents may never directly execute high-impact mutations. The following require an approved `approval_requests` record:
1. Purchase orders exceeding INR 50,000.
2. ICU bed reallocations or mass appointment rescheduling.
3. Staff overtime shift authorizations.
4. RBAC permission changes.

## Auditability
Every agent invocation, tool call, permission decision (`ALLOWED`/`DENIED`/`APPROVAL_REQUIRED`), and latency is immutably logged in `audit_logs`.
