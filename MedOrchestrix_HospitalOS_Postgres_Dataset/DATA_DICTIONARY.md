# MedOrchestrix AI / HospitalOS — Data Dictionary

Total tables: **33** | Total records: **69,081** | Target: **PostgreSQL 15+ (Neon / Supabase)**

| # | Table Name | Rows | Module / Agent |
|---:|---|---:|---|
| 1 | `departments` | 16 | Master / Operations |
| 2 | `roles` | 8 | RBAC / Super Admin |
| 3 | `role_permissions` | 37 | RBAC / Super Admin |
| 4 | `wards` | 12 | Capacity / Operations |
| 5 | `beds` | 200 | Capacity / Operations |
| 6 | `doctors` | 60 | Clinical / Appointments |
| 7 | `staff` | 120 | Staffing / Nursing |
| 8 | `users` | 91 | Auth / RBAC |
| 9 | `doctor_schedules` | 300 | Appointments / Reception |
| 10 | `staff_shifts` | 1,195 | Staffing / Operations |
| 11 | `patients` | 3,000 | Patient Service |
| 12 | `patient_allergies` | 1,011 | Clinical Safety |
| 13 | `appointments` | 4,500 | Reception / Patient |
| 14 | `encounters` | 4,976 | Clinical / Operations |
| 15 | `admissions` | 861 | Inpatient / Operations |
| 16 | `vitals` | 4,976 | Clinical / Nursing |
| 17 | `diagnoses` | 6,170 | Clinical Agent (ICD-10) |
| 18 | `procedures` | 1,656 | Clinical / OT |
| 19 | `clinical_notes` | 3,149 | Clinical / Nurse SBAR |
| 20 | `nursing_tasks` | 438 | Nurse Agent |
| 21 | `lab_tests_catalog` | 32 | Lab Master (LOINC) |
| 22 | `lab_orders` | 11,034 | Lab Service / Backlog |
| 23 | `lab_results` | 10,861 | Lab / Clinical Agent |
| 24 | `medications_catalog` | 40 | Pharmacy Formulary |
| 25 | `pharmacy_inventory` | 120 | Pharmacy Stock & Expiry |
| 26 | `prescriptions` | 8,482 | Pharmacy / Clinical |
| 27 | `suppliers` | 15 | Procurement / Inventory |
| 28 | `hospital_inventory` | 80 | Inventory Alerts |
| 29 | `purchase_orders` | 90 | Procurement / Approvals |
| 30 | `billing_invoices` | 4,976 | Billing / Insurance (INR) |
| 31 | `approval_requests` | 60 | Human-in-the-Loop |
| 32 | `audit_logs` | 500 | RBAC Security Audit |
| 33 | `hospital_policies_sops` | 15 | Knowledge Agent (RAG) |
