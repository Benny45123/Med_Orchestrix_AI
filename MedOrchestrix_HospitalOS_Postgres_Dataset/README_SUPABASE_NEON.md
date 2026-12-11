# MedOrchestrix AI / HospitalOS — Cloud PostgreSQL Dataset Package

A complete, 100% synthetic **Indian Multi-Specialty Hospital Operational Database** designed specifically for **MedOrchestrix AI (HospitalOS)** — ready to push straight into **Neon** or **Supabase** in one command **without installing PostgreSQL on your laptop**.

## What Is Inside

- **33 Relational Tables (`sql/01_schema.sql` + `data/*.csv`)** covering every HospitalOS module:
  - **Master & RBAC**: `departments`, `roles`, `role_permissions`, `users`, `wards`, `beds`
  - **Staffing & Scheduling**: `doctors`, `staff`, `doctor_schedules`, `staff_shifts`
  - **Patients & Appointments**: `patients`, `patient_allergies`, `appointments`
  - **Clinical & Nursing**: `encounters`, `admissions`, `vitals`, `diagnoses`, `procedures`, `clinical_notes`, `nursing_tasks`
  - **Laboratory**: `lab_tests_catalog`, `lab_orders`, `lab_results`
  - **Pharmacy**: `medications_catalog`, `pharmacy_inventory`, `prescriptions`
  - **Inventory & Procurement**: `suppliers`, `hospital_inventory`, `purchase_orders`
  - **Billing, Governance & RAG**: `billing_invoices`, `approval_requests`, `audit_logs`, `hospital_policies_sops`
- **7 Agent-Ready SQL Views (`sql/02_views.sql`)** for instant queries (`v_bed_occupancy_by_ward`, `v_lab_backlog`, `v_pharmacy_alerts`, `v_inventory_alerts`, `v_active_inpatients`, `v_pending_approvals`, `v_department_kpis`).
- **15 Hospital Policy & SOP Markdown Files (`rag_policies/`)** ready to chunk and embed into `pgvector` / Chroma / Qdrant for your **Knowledge Agent (RAG)**.
- **One-Command Cloud Pusher (`scripts/push_to_cloud_db.py`)** using PostgreSQL `COPY` over SSL.

## Push to Neon or Supabase in 3 Minutes (No Local Postgres Needed)

### Step 1: Create a Free Cloud Postgres Database
- **Neon (fastest)**: Go to [neon.tech](https://neon.tech) → Create Project (`medorchestrix-db`) → Copy the **Connection String**.
- **Supabase**: Go to [supabase.com](https://supabase.com) → New Project → **Connect** → Choose **Session Pooler (port 5432)** → Copy the **URI**.

### Step 2: Configure `.env`
```bash
cp .env.example .env
```
Open `.env` and paste your Neon or Supabase connection string as `DATABASE_URL=...`.

### Step 3: Install Python Dependencies & Push!
```bash
pip install -r requirements.txt
python scripts/push_to_cloud_db.py
```
In ~15–25 seconds, all 33 tables, foreign keys, indexes, ~70,000+ rows, and 7 operational views will be live in your cloud database.

## Built-In Live Operational Demo Scenarios

This dataset is anchored to real-time hospital operations so your **Clinical, Operations, Pharmacy, Inventory, and Knowledge Agents** immediately produce meaningful insights:
1. **ICU Capacity Bottleneck**: Cardiac ICU and MICU are running at high occupancy (~85–95%) with several `DISCHARGE_PENDING` patients waiting on lab/billing clearance.
2. **Lab Backlog & Root-Cause Analysis**: Active `STAT` and `URGENT` lab orders in Biochemistry & Hematology are pending/overdue alongside high Emergency load.
3. **Pharmacy & Inventory Alerts**: Multiple medicine batches and clinical consumables are flagged `LOW_STOCK`, `NEAR_EXPIRY`, or `EXPIRED` with linked Indian suppliers and draft/pending purchase orders.
4. **Human-in-the-Loop Approvals**: `approval_requests` contains pending AI-proposed actions waiting for Administrator / Super Admin / Doctor sign-off.
5. **RBAC & Security Audit Trail**: `audit_logs` contains both `ALLOWED` and `DENIED` role checks across all 8 HospitalOS roles.

## Connecting Your FastAPI Backend
```python
import os
from sqlalchemy import create_engine, text

DATABASE_URL = os.environ["DATABASE_URL"]
# If using SQLAlchemy 2.x with psycopg3:
if DATABASE_URL.startswith("postgresql://"):
    DATABASE_URL = DATABASE_URL.replace("postgresql://", "postgresql+psycopg://", 1)

engine = create_engine(DATABASE_URL, pool_pre_ping=True)

with engine.connect() as conn:
    rows = conn.execute(text("SELECT * FROM v_bed_occupancy_by_ward")).mappings().all()
    print(rows)
```

> **Disclaimer**: All patient names, UHIDs, ABHA IDs, doctor registrations, phone numbers, GSTINs, and clinical records in this package are 100% synthetic and intended strictly for software development, AI agent orchestration testing, and academic demonstration.
