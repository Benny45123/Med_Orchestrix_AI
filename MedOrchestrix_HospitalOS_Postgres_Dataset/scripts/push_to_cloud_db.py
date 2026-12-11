#!/usr/bin/env python3
"""
One-Command Cloud Database Pusher for MedOrchestrix AI / HospitalOS
Works directly with Supabase, Neon, AWS RDS, or local PostgreSQL —
NO local PostgreSQL installation required!

Usage:
    pip install -r requirements.txt
    cp .env.example .env   # Paste your Supabase or Neon DATABASE_URL
    python scripts/push_to_cloud_db.py
"""
import os
import sys
import time
from pathlib import Path
from dotenv import load_dotenv
import psycopg

ROOT_DIR = Path(__file__).resolve().parent.parent
SQL_DIR = ROOT_DIR / "sql"
DATA_DIR = ROOT_DIR / "data"

# Strict topological load order (parents before children)
LOAD_ORDER = [
    "departments",
    "roles",
    "role_permissions",
    "wards",
    "beds",
    "doctors",
    "staff",
    "users",
    "doctor_schedules",
    "staff_shifts",
    "patients",
    "patient_allergies",
    "appointments",
    "encounters",
    "admissions",
    "vitals",
    "diagnoses",
    "procedures",
    "clinical_notes",
    "nursing_tasks",
    "lab_tests_catalog",
    "lab_orders",
    "lab_results",
    "medications_catalog",
    "pharmacy_inventory",
    "prescriptions",
    "suppliers",
    "hospital_inventory",
    "purchase_orders",
    "billing_invoices",
    "approval_requests",
    "audit_logs",
    "hospital_policies_sops",
]


def main():
    load_dotenv(ROOT_DIR / ".env")
    db_url = os.getenv("DATABASE_URL")
    if not db_url:
        print("ERROR: DATABASE_URL is not set.")
        print("Copy .env.example to .env and paste your Supabase or Neon connection string.")
        sys.exit(1)

    # Ensure SSL is enabled for cloud hosts like Neon / Supabase if not specified
    if ("neon.tech" in db_url or "supabase.co" in db_url or "supabase.com" in db_url) and "sslmode=" not in db_url:
        sep = "&" if "?" in db_url else "?"
        db_url = f"{db_url}{sep}sslmode=require"

    t0 = time.time()
    print("Connecting to PostgreSQL database...")

    with psycopg.connect(db_url, autocommit=False) as conn:
        with conn.cursor() as cur:
            print("1/3 Creating 33 tables, constraints, and indexes (sql/01_schema.sql)...")
            cur.execute((SQL_DIR / "01_schema.sql").read_text(encoding="utf-8"))
            conn.commit()

            print("2/3 Bulk-loading CSV datasets via PostgreSQL COPY...")
            total_rows = 0
            for table in LOAD_ORDER:
                csv_path = DATA_DIR / f"{table}.csv"
                if not csv_path.exists():
                    raise FileNotFoundError(f"Missing CSV file: {csv_path}")
                with csv_path.open("r", encoding="utf-8") as f:
                    copy_sql = f"COPY {table} FROM STDIN WITH (FORMAT csv, HEADER true, NULL '')"
                    with cur.copy(copy_sql) as copy:
                        while chunk := f.read(65536):
                            copy.write(chunk)
                cur.execute(f"SELECT COUNT(*) FROM {table}")
                cnt = cur.fetchone()[0]
                total_rows += cnt
                print(f"    [OK] {table:<26} -> {cnt:>6,} rows")
            conn.commit()

            print("3/3 Creating agent-ready operational SQL views (sql/02_views.sql)...")
            cur.execute((SQL_DIR / "02_views.sql").read_text(encoding="utf-8"))
            conn.commit()

            print("\n--- Live Operational Snapshot ---")
            cur.execute("SELECT ward_name, occupied_beds, total_beds, occupancy_pct FROM v_bed_occupancy_by_ward LIMIT 5")
            print("Top 5 Busiest Wards:")
            for row in cur.fetchall():
                print(f"  - {row[0]}: {row[1]}/{row[2]} beds ({row[3]}%)")

            cur.execute("SELECT COUNT(*) FROM v_lab_backlog")
            print(f"Open Lab Backlog Orders: {cur.fetchone()[0]}")

            cur.execute("SELECT COUNT(*) FROM v_pharmacy_alerts")
            print(f"Pharmacy Low-Stock / Expiry Alerts: {cur.fetchone()[0]}")

            cur.execute("SELECT COUNT(*) FROM v_pending_approvals")
            print(f"Pending Human-in-the-Loop Approvals: {cur.fetchone()[0]}")

    elapsed = time.time() - t0
    print(f"\nSUCCESS: Loaded {total_rows:,} rows across {len(LOAD_ORDER)} tables in {elapsed:.1f}s!")
    print("Your Supabase / Neon database is now live and ready for MedOrchestrix AI.")


if __name__ == "__main__":
    main()
