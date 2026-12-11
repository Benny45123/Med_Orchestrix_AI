-- =============================================================================
-- MedOrchestrix AI / HospitalOS — Operational Multi-Specialty Hospital Schema
-- Target: PostgreSQL 15+ (Supabase, Neon, AWS RDS, Local PostgreSQL)
-- All records are 100% synthetic Indian healthcare data for development & demos.
-- =============================================================================

CREATE SCHEMA IF NOT EXISTS public;
SET search_path TO public;

-- Drop in reverse dependency order for clean re-runs
DROP TABLE IF EXISTS hospital_policies_sops CASCADE;
DROP TABLE IF EXISTS audit_logs CASCADE;
DROP TABLE IF EXISTS approval_requests CASCADE;
DROP TABLE IF EXISTS billing_invoices CASCADE;
DROP TABLE IF EXISTS purchase_orders CASCADE;
DROP TABLE IF EXISTS hospital_inventory CASCADE;
DROP TABLE IF EXISTS suppliers CASCADE;
DROP TABLE IF EXISTS prescriptions CASCADE;
DROP TABLE IF EXISTS pharmacy_inventory CASCADE;
DROP TABLE IF EXISTS medications_catalog CASCADE;
DROP TABLE IF EXISTS lab_results CASCADE;
DROP TABLE IF EXISTS lab_orders CASCADE;
DROP TABLE IF EXISTS lab_tests_catalog CASCADE;
DROP TABLE IF EXISTS nursing_tasks CASCADE;
DROP TABLE IF EXISTS clinical_notes CASCADE;
DROP TABLE IF EXISTS procedures CASCADE;
DROP TABLE IF EXISTS diagnoses CASCADE;
DROP TABLE IF EXISTS vitals CASCADE;
DROP TABLE IF EXISTS admissions CASCADE;
DROP TABLE IF EXISTS encounters CASCADE;
DROP TABLE IF EXISTS appointments CASCADE;
DROP TABLE IF EXISTS patient_allergies CASCADE;
DROP TABLE IF EXISTS patients CASCADE;
DROP TABLE IF EXISTS doctor_schedules CASCADE;
DROP TABLE IF EXISTS staff_shifts CASCADE;
DROP TABLE IF EXISTS staff CASCADE;
DROP TABLE IF EXISTS doctors CASCADE;
DROP TABLE IF EXISTS beds CASCADE;
DROP TABLE IF EXISTS wards CASCADE;
DROP TABLE IF EXISTS users CASCADE;
DROP TABLE IF EXISTS role_permissions CASCADE;
DROP TABLE IF EXISTS roles CASCADE;
DROP TABLE IF EXISTS departments CASCADE;

-- -----------------------------------------------------------------------------
-- 1. MASTER & RBAC TABLES
-- -----------------------------------------------------------------------------

CREATE TABLE departments (
    department_id       VARCHAR(16) PRIMARY KEY,
    department_code     VARCHAR(16) NOT NULL UNIQUE,
    department_name     VARCHAR(100) NOT NULL UNIQUE,
    floor_number        SMALLINT NOT NULL CHECK (floor_number >= 0),
    wing                VARCHAR(30) NOT NULL,
    phone_extension     VARCHAR(16) NOT NULL,
    is_emergency_capable BOOLEAN NOT NULL DEFAULT FALSE,
    is_active           BOOLEAN NOT NULL DEFAULT TRUE
);

CREATE TABLE roles (
    role_id             VARCHAR(16) PRIMARY KEY,
    role_name           VARCHAR(40) NOT NULL UNIQUE,
    description         TEXT NOT NULL,
    requires_mfa        BOOLEAN NOT NULL DEFAULT FALSE
);

CREATE TABLE role_permissions (
    permission_id       VARCHAR(16) PRIMARY KEY,
    role_id             VARCHAR(16) NOT NULL REFERENCES roles(role_id) ON DELETE CASCADE,
    resource_name       VARCHAR(60) NOT NULL,
    action_type         VARCHAR(20) NOT NULL CHECK (action_type IN ('READ', 'CREATE', 'UPDATE', 'DELETE', 'APPROVE', 'EXECUTE')),
    requires_human_approval BOOLEAN NOT NULL DEFAULT FALSE,
    scope_rule          VARCHAR(80) NOT NULL,
    UNIQUE (role_id, resource_name, action_type)
);

CREATE TABLE wards (
    ward_id             VARCHAR(16) PRIMARY KEY,
    ward_code           VARCHAR(20) NOT NULL UNIQUE,
    ward_name           VARCHAR(100) NOT NULL,
    department_id       VARCHAR(16) NOT NULL REFERENCES departments(department_id),
    ward_type           VARCHAR(30) NOT NULL CHECK (ward_type IN ('GENERAL', 'SEMI_PRIVATE', 'PRIVATE', 'ICU', 'NICU', 'PICU', 'MATERNITY', 'EMERGENCY_OBS')),
    floor_number        SMALLINT NOT NULL CHECK (floor_number >= 0),
    total_beds          INTEGER NOT NULL CHECK (total_beds > 0),
    nurse_station_phone VARCHAR(16) NOT NULL
);

CREATE TABLE beds (
    bed_id              VARCHAR(16) PRIMARY KEY,
    bed_code            VARCHAR(24) NOT NULL UNIQUE,
    ward_id             VARCHAR(16) NOT NULL REFERENCES wards(ward_id),
    bed_type            VARCHAR(30) NOT NULL CHECK (bed_type IN ('GENERAL', 'SEMI_PRIVATE', 'PRIVATE', 'ICU_VENTILATOR', 'ICU_STANDARD', 'NICU_INCUBATOR', 'EMERGENCY_BAY')),
    daily_rate_inr      NUMERIC(10,2) NOT NULL CHECK (daily_rate_inr >= 0),
    status              VARCHAR(20) NOT NULL CHECK (status IN ('AVAILABLE', 'OCCUPIED', 'MAINTENANCE', 'RESERVED')),
    has_oxygen_supply   BOOLEAN NOT NULL DEFAULT TRUE,
    has_monitor         BOOLEAN NOT NULL DEFAULT FALSE
);

-- -----------------------------------------------------------------------------
-- 2. DOCTORS, STAFF, SHIFTS & USERS
-- -----------------------------------------------------------------------------

CREATE TABLE doctors (
    doctor_id           VARCHAR(16) PRIMARY KEY,
    registration_no     VARCHAR(32) NOT NULL UNIQUE,
    full_name           VARCHAR(120) NOT NULL,
    gender              VARCHAR(12) NOT NULL CHECK (gender IN ('Male', 'Female', 'Other')),
    department_id       VARCHAR(16) NOT NULL REFERENCES departments(department_id),
    specialization      VARCHAR(100) NOT NULL,
    qualification       VARCHAR(100) NOT NULL,
    experience_years    SMALLINT NOT NULL CHECK (experience_years >= 0),
    consultation_fee_inr NUMERIC(10,2) NOT NULL CHECK (consultation_fee_inr >= 0),
    phone               VARCHAR(20) NOT NULL,
    email               VARCHAR(120) NOT NULL UNIQUE,
    is_available        BOOLEAN NOT NULL DEFAULT TRUE,
    joined_date         DATE NOT NULL
);

CREATE TABLE staff (
    staff_id            VARCHAR(16) PRIMARY KEY,
    employee_code       VARCHAR(24) NOT NULL UNIQUE,
    full_name           VARCHAR(120) NOT NULL,
    gender              VARCHAR(12) NOT NULL CHECK (gender IN ('Male', 'Female', 'Other')),
    staff_role          VARCHAR(40) NOT NULL CHECK (staff_role IN ('NURSE', 'HEAD_NURSE', 'LAB_TECHNICIAN', 'PHARMACIST', 'RECEPTIONIST', 'INVENTORY_OFFICER', 'ADMINISTRATOR', 'BILLING_CLERK')),
    department_id       VARCHAR(16) NOT NULL REFERENCES departments(department_id),
    primary_ward_id     VARCHAR(16) REFERENCES wards(ward_id),
    phone               VARCHAR(20) NOT NULL,
    email               VARCHAR(120) NOT NULL UNIQUE,
    is_active           BOOLEAN NOT NULL DEFAULT TRUE,
    joined_date         DATE NOT NULL
);

CREATE TABLE users (
    user_id             VARCHAR(16) PRIMARY KEY,
    username            VARCHAR(60) NOT NULL UNIQUE,
    email               VARCHAR(120) NOT NULL UNIQUE,
    full_name           VARCHAR(120) NOT NULL,
    role_id             VARCHAR(16) NOT NULL REFERENCES roles(role_id),
    linked_entity_type  VARCHAR(20) NOT NULL CHECK (linked_entity_type IN ('DOCTOR', 'STAFF', 'PATIENT', 'SYSTEM')),
    linked_entity_id    VARCHAR(16),
    is_active           BOOLEAN NOT NULL DEFAULT TRUE,
    created_at          TIMESTAMPTZ NOT NULL
);

CREATE TABLE doctor_schedules (
    schedule_id         VARCHAR(16) PRIMARY KEY,
    doctor_id           VARCHAR(16) NOT NULL REFERENCES doctors(doctor_id) ON DELETE CASCADE,
    day_of_week         SMALLINT NOT NULL CHECK (day_of_week BETWEEN 0 AND 6),
    start_time          TIME NOT NULL,
    end_time            TIME NOT NULL,
    slot_duration_mins  SMALLINT NOT NULL CHECK (slot_duration_mins IN (10, 15, 20, 30)),
    max_patients        SMALLINT NOT NULL CHECK (max_patients > 0),
    opd_room_no         VARCHAR(20) NOT NULL,
    CHECK (end_time > start_time)
);

CREATE TABLE staff_shifts (
    shift_id            VARCHAR(16) PRIMARY KEY,
    staff_id            VARCHAR(16) NOT NULL REFERENCES staff(staff_id),
    ward_id             VARCHAR(16) REFERENCES wards(ward_id),
    department_id       VARCHAR(16) NOT NULL REFERENCES departments(department_id),
    shift_date          DATE NOT NULL,
    shift_type          VARCHAR(16) NOT NULL CHECK (shift_type IN ('MORNING', 'AFTERNOON', 'NIGHT')),
    assigned_patients   SMALLINT NOT NULL DEFAULT 0 CHECK (assigned_patients >= 0),
    overtime_hours      NUMERIC(4,1) NOT NULL DEFAULT 0 CHECK (overtime_hours >= 0),
    status              VARCHAR(20) NOT NULL CHECK (status IN ('SCHEDULED', 'ON_DUTY', 'COMPLETED', 'ABSENT', 'SWAPPED'))
);

-- -----------------------------------------------------------------------------
-- 3. PATIENTS, ALLERGIES & APPOINTMENTS
-- -----------------------------------------------------------------------------

CREATE TABLE patients (
    patient_id          VARCHAR(16) PRIMARY KEY,
    uhid                VARCHAR(24) NOT NULL UNIQUE,
    abha_id             VARCHAR(32) NOT NULL UNIQUE,
    full_name           VARCHAR(120) NOT NULL,
    gender              VARCHAR(12) NOT NULL CHECK (gender IN ('Male', 'Female', 'Other')),
    date_of_birth       DATE NOT NULL,
    blood_group         VARCHAR(5) NOT NULL CHECK (blood_group IN ('A+', 'A-', 'B+', 'B-', 'AB+', 'AB-', 'O+', 'O-')),
    phone               VARCHAR(20) NOT NULL,
    email               VARCHAR(120),
    city                VARCHAR(60) NOT NULL,
    state               VARCHAR(60) NOT NULL,
    pincode             VARCHAR(10) NOT NULL,
    emergency_contact_name  VARCHAR(120) NOT NULL,
    emergency_contact_phone VARCHAR(20) NOT NULL,
    insurance_provider  VARCHAR(80),
    insurance_policy_no VARCHAR(40),
    registered_at       TIMESTAMPTZ NOT NULL,
    is_synthetic        BOOLEAN NOT NULL DEFAULT TRUE
);

CREATE TABLE patient_allergies (
    allergy_id          VARCHAR(16) PRIMARY KEY,
    patient_id          VARCHAR(16) NOT NULL REFERENCES patients(patient_id) ON DELETE CASCADE,
    allergen_name       VARCHAR(100) NOT NULL,
    allergen_type       VARCHAR(20) NOT NULL CHECK (allergen_type IN ('DRUG', 'FOOD', 'ENVIRONMENTAL')),
    severity            VARCHAR(16) NOT NULL CHECK (severity IN ('MILD', 'MODERATE', 'SEVERE')),
    reaction_notes      TEXT NOT NULL,
    recorded_date       DATE NOT NULL
);

CREATE TABLE appointments (
    appointment_id      VARCHAR(16) PRIMARY KEY,
    patient_id          VARCHAR(16) NOT NULL REFERENCES patients(patient_id),
    doctor_id           VARCHAR(16) NOT NULL REFERENCES doctors(doctor_id),
    department_id       VARCHAR(16) NOT NULL REFERENCES departments(department_id),
    appointment_date    DATE NOT NULL,
    slot_time           TIME NOT NULL,
    appointment_type    VARCHAR(24) NOT NULL CHECK (appointment_type IN ('NEW_CONSULT', 'FOLLOW_UP', 'TELECONSULT', 'DIAGNOSTIC_REVIEW')),
    status              VARCHAR(20) NOT NULL CHECK (status IN ('SCHEDULED', 'CHECKED_IN', 'COMPLETED', 'CANCELLED', 'NO_SHOW')),
    booking_channel     VARCHAR(20) NOT NULL CHECK (booking_channel IN ('RECEPTION', 'PORTAL', 'PHONE', 'AI_ASSISTANT')),
    reason_for_visit    VARCHAR(200) NOT NULL,
    created_at          TIMESTAMPTZ NOT NULL
);

-- -----------------------------------------------------------------------------
-- 4. ENCOUNTERS, ADMISSIONS, CLINICAL RECORDS & NURSING
-- -----------------------------------------------------------------------------

CREATE TABLE encounters (
    encounter_id        VARCHAR(16) PRIMARY KEY,
    patient_id          VARCHAR(16) NOT NULL REFERENCES patients(patient_id),
    doctor_id           VARCHAR(16) NOT NULL REFERENCES doctors(doctor_id),
    department_id       VARCHAR(16) NOT NULL REFERENCES departments(department_id),
    appointment_id      VARCHAR(16) REFERENCES appointments(appointment_id),
    encounter_type      VARCHAR(16) NOT NULL CHECK (encounter_type IN ('OPD', 'EMERGENCY', 'IPD')),
    triage_level        SMALLINT CHECK (triage_level BETWEEN 1 AND 5),
    chief_complaint     VARCHAR(250) NOT NULL,
    status              VARCHAR(20) NOT NULL CHECK (status IN ('IN_PROGRESS', 'COMPLETED', 'ADMITTED', 'DISCHARGED', 'REFERRED')),
    encounter_start     TIMESTAMPTZ NOT NULL,
    encounter_end       TIMESTAMPTZ,
    CHECK (encounter_end IS NULL OR encounter_end >= encounter_start)
);

CREATE TABLE admissions (
    admission_id        VARCHAR(16) PRIMARY KEY,
    encounter_id        VARCHAR(16) NOT NULL UNIQUE REFERENCES encounters(encounter_id),
    patient_id          VARCHAR(16) NOT NULL REFERENCES patients(patient_id),
    admitting_doctor_id VARCHAR(16) NOT NULL REFERENCES doctors(doctor_id),
    ward_id             VARCHAR(16) NOT NULL REFERENCES wards(ward_id),
    bed_id              VARCHAR(16) NOT NULL REFERENCES beds(bed_id),
    admission_type      VARCHAR(20) NOT NULL CHECK (admission_type IN ('EMERGENCY', 'ELECTIVE', 'TRANSFER')),
    admitted_at         TIMESTAMPTZ NOT NULL,
    discharged_at       TIMESTAMPTZ,
    status              VARCHAR(20) NOT NULL CHECK (status IN ('ADMITTED', 'DISCHARGE_PENDING', 'DISCHARGED', 'TRANSFERRED')),
    discharge_disposition VARCHAR(40),
    CHECK (discharged_at IS NULL OR discharged_at >= admitted_at)
);

CREATE TABLE vitals (
    vital_id            VARCHAR(16) PRIMARY KEY,
    encounter_id        VARCHAR(16) NOT NULL REFERENCES encounters(encounter_id) ON DELETE CASCADE,
    patient_id          VARCHAR(16) NOT NULL REFERENCES patients(patient_id),
    recorded_by_staff_id VARCHAR(16) REFERENCES staff(staff_id),
    recorded_at         TIMESTAMPTZ NOT NULL,
    bp_systolic         SMALLINT NOT NULL CHECK (bp_systolic BETWEEN 50 AND 260),
    bp_diastolic        SMALLINT NOT NULL CHECK (bp_diastolic BETWEEN 30 AND 160),
    heart_rate_bpm      SMALLINT NOT NULL CHECK (heart_rate_bpm BETWEEN 30 AND 220),
    resp_rate_rpm       SMALLINT NOT NULL CHECK (resp_rate_rpm BETWEEN 8 AND 60),
    temperature_c       NUMERIC(4,1) NOT NULL CHECK (temperature_c BETWEEN 34.0 AND 43.0),
    spo2_pct            SMALLINT NOT NULL CHECK (spo2_pct BETWEEN 50 AND 100),
    bmi                 NUMERIC(4,1) CHECK (bmi BETWEEN 10.0 AND 65.0)
);

CREATE TABLE diagnoses (
    diagnosis_id        VARCHAR(16) PRIMARY KEY,
    encounter_id        VARCHAR(16) NOT NULL REFERENCES encounters(encounter_id) ON DELETE CASCADE,
    patient_id          VARCHAR(16) NOT NULL REFERENCES patients(patient_id),
    icd10_code          VARCHAR(12) NOT NULL,
    diagnosis_name      VARCHAR(180) NOT NULL,
    diagnosis_type      VARCHAR(16) NOT NULL CHECK (diagnosis_type IN ('PRIMARY', 'SECONDARY', 'COMORBIDITY')),
    severity            VARCHAR(16) NOT NULL CHECK (severity IN ('MILD', 'MODERATE', 'SEVERE', 'CRITICAL')),
    diagnosed_at        TIMESTAMPTZ NOT NULL
);

CREATE TABLE procedures (
    procedure_id        VARCHAR(16) PRIMARY KEY,
    encounter_id        VARCHAR(16) NOT NULL REFERENCES encounters(encounter_id) ON DELETE CASCADE,
    patient_id          VARCHAR(16) NOT NULL REFERENCES patients(patient_id),
    doctor_id           VARCHAR(16) NOT NULL REFERENCES doctors(doctor_id),
    procedure_code      VARCHAR(16) NOT NULL,
    procedure_name      VARCHAR(180) NOT NULL,
    ot_room             VARCHAR(24),
    anesthesia_type     VARCHAR(24) CHECK (anesthesia_type IN ('NONE', 'LOCAL', 'SPINAL', 'GENERAL', 'SEDATION')),
    performed_at        TIMESTAMPTZ NOT NULL,
    duration_mins       INTEGER NOT NULL CHECK (duration_mins > 0),
    cost_inr            NUMERIC(12,2) NOT NULL CHECK (cost_inr >= 0),
    outcome             VARCHAR(30) NOT NULL CHECK (outcome IN ('SUCCESSFUL', 'COMPLICATED', 'SCHEDULED', 'CANCELLED'))
);

CREATE TABLE clinical_notes (
    note_id             VARCHAR(16) PRIMARY KEY,
    encounter_id        VARCHAR(16) NOT NULL REFERENCES encounters(encounter_id) ON DELETE CASCADE,
    patient_id          VARCHAR(16) NOT NULL REFERENCES patients(patient_id),
    author_type         VARCHAR(16) NOT NULL CHECK (author_type IN ('DOCTOR', 'NURSE')),
    author_id           VARCHAR(16) NOT NULL,
    note_type           VARCHAR(24) NOT NULL CHECK (note_type IN ('SOAP_NOTE', 'PROGRESS_NOTE', 'DISCHARGE_SUMMARY', 'SHIFT_HANDOVER')),
    note_text           TEXT NOT NULL,
    created_at          TIMESTAMPTZ NOT NULL
);

CREATE TABLE nursing_tasks (
    task_id             VARCHAR(16) PRIMARY KEY,
    admission_id        VARCHAR(16) NOT NULL REFERENCES admissions(admission_id) ON DELETE CASCADE,
    patient_id          VARCHAR(16) NOT NULL REFERENCES patients(patient_id),
    assigned_nurse_id   VARCHAR(16) NOT NULL REFERENCES staff(staff_id),
    task_category       VARCHAR(30) NOT NULL CHECK (task_category IN ('MEDICATION_ADMIN', 'VITAL_CHECK', 'WOUND_CARE', 'IV_MONITORING', 'PRE_OP_PREP', 'DISCHARGE_PREP')),
    task_description    VARCHAR(220) NOT NULL,
    priority            VARCHAR(16) NOT NULL CHECK (priority IN ('LOW', 'MEDIUM', 'HIGH', 'URGENT')),
    due_at              TIMESTAMPTZ NOT NULL,
    completed_at        TIMESTAMPTZ,
    status              VARCHAR(20) NOT NULL CHECK (status IN ('PENDING', 'IN_PROGRESS', 'COMPLETED', 'OVERDUE'))
);

-- -----------------------------------------------------------------------------
-- 5. LABORATORY SERVICE
-- -----------------------------------------------------------------------------

CREATE TABLE lab_tests_catalog (
    lab_test_id         VARCHAR(16) PRIMARY KEY,
    loinc_code          VARCHAR(20) NOT NULL UNIQUE,
    test_name           VARCHAR(120) NOT NULL UNIQUE,
    category            VARCHAR(40) NOT NULL,
    sample_type         VARCHAR(30) NOT NULL,
    unit                VARCHAR(30) NOT NULL,
    ref_range_min       NUMERIC(10,2),
    ref_range_max       NUMERIC(10,2),
    tat_hours           SMALLINT NOT NULL CHECK (tat_hours > 0),
    cost_inr            NUMERIC(10,2) NOT NULL CHECK (cost_inr >= 0)
);

CREATE TABLE lab_orders (
    lab_order_id        VARCHAR(16) PRIMARY KEY,
    encounter_id        VARCHAR(16) NOT NULL REFERENCES encounters(encounter_id) ON DELETE CASCADE,
    patient_id          VARCHAR(16) NOT NULL REFERENCES patients(patient_id),
    ordered_by_doctor_id VARCHAR(16) NOT NULL REFERENCES doctors(doctor_id),
    lab_test_id         VARCHAR(16) NOT NULL REFERENCES lab_tests_catalog(lab_test_id),
    priority            VARCHAR(16) NOT NULL CHECK (priority IN ('ROUTINE', 'URGENT', 'STAT')),
    status              VARCHAR(24) NOT NULL CHECK (status IN ('ORDERED', 'SAMPLE_COLLECTED', 'IN_PROGRESS', 'COMPLETED', 'CANCELLED')),
    ordered_at          TIMESTAMPTZ NOT NULL,
    completed_at        TIMESTAMPTZ,
    CHECK (completed_at IS NULL OR completed_at >= ordered_at)
);

CREATE TABLE lab_results (
    lab_result_id       VARCHAR(16) PRIMARY KEY,
    lab_order_id        VARCHAR(16) NOT NULL UNIQUE REFERENCES lab_orders(lab_order_id) ON DELETE CASCADE,
    patient_id          VARCHAR(16) NOT NULL REFERENCES patients(patient_id),
    lab_test_id         VARCHAR(16) NOT NULL REFERENCES lab_tests_catalog(lab_test_id),
    result_value        NUMERIC(10,2) NOT NULL,
    unit                VARCHAR(30) NOT NULL,
    abnormal_flag       VARCHAR(16) NOT NULL CHECK (abnormal_flag IN ('NORMAL', 'LOW', 'HIGH', 'CRITICAL')),
    verified_by_staff_id VARCHAR(16) REFERENCES staff(staff_id),
    reported_at         TIMESTAMPTZ NOT NULL
);

-- -----------------------------------------------------------------------------
-- 6. PHARMACY & PRESCRIPTIONS
-- -----------------------------------------------------------------------------

CREATE TABLE medications_catalog (
    medication_id       VARCHAR(16) PRIMARY KEY,
    drug_code           VARCHAR(24) NOT NULL UNIQUE,
    generic_name        VARCHAR(120) NOT NULL,
    brand_name          VARCHAR(120) NOT NULL,
    therapeutic_class   VARCHAR(60) NOT NULL,
    dosage_form         VARCHAR(30) NOT NULL,
    strength            VARCHAR(40) NOT NULL,
    schedule_category   VARCHAR(16) NOT NULL CHECK (schedule_category IN ('OTC', 'SCHEDULE_H', 'SCHEDULE_H1', 'NARCOTIC')),
    unit_price_inr      NUMERIC(10,2) NOT NULL CHECK (unit_price_inr >= 0),
    reorder_level       INTEGER NOT NULL CHECK (reorder_level >= 0)
);

CREATE TABLE pharmacy_inventory (
    batch_id            VARCHAR(16) PRIMARY KEY,
    medication_id       VARCHAR(16) NOT NULL REFERENCES medications_catalog(medication_id),
    batch_number        VARCHAR(32) NOT NULL UNIQUE,
    quantity_on_hand    INTEGER NOT NULL CHECK (quantity_on_hand >= 0),
    manufacture_date    DATE NOT NULL,
    expiry_date         DATE NOT NULL,
    storage_location    VARCHAR(40) NOT NULL,
    stock_status        VARCHAR(20) NOT NULL CHECK (stock_status IN ('IN_STOCK', 'LOW_STOCK', 'OUT_OF_STOCK', 'NEAR_EXPIRY', 'EXPIRED')),
    last_updated_at     TIMESTAMPTZ NOT NULL,
    CHECK (expiry_date > manufacture_date)
);

CREATE TABLE prescriptions (
    prescription_id     VARCHAR(16) PRIMARY KEY,
    encounter_id        VARCHAR(16) NOT NULL REFERENCES encounters(encounter_id) ON DELETE CASCADE,
    patient_id          VARCHAR(16) NOT NULL REFERENCES patients(patient_id),
    doctor_id           VARCHAR(16) NOT NULL REFERENCES doctors(doctor_id),
    medication_id       VARCHAR(16) NOT NULL REFERENCES medications_catalog(medication_id),
    dosage_instructions VARCHAR(140) NOT NULL,
    frequency           VARCHAR(40) NOT NULL,
    duration_days       SMALLINT NOT NULL CHECK (duration_days > 0),
    quantity_prescribed INTEGER NOT NULL CHECK (quantity_prescribed > 0),
    dispense_status     VARCHAR(20) NOT NULL CHECK (dispense_status IN ('PENDING', 'DISPENSED', 'PARTIAL', 'CANCELLED')),
    prescribed_at       TIMESTAMPTZ NOT NULL,
    dispensed_at        TIMESTAMPTZ
);

-- -----------------------------------------------------------------------------
-- 7. HOSPITAL INVENTORY & PROCUREMENT
-- -----------------------------------------------------------------------------

CREATE TABLE suppliers (
    supplier_id         VARCHAR(16) PRIMARY KEY,
    supplier_name       VARCHAR(140) NOT NULL UNIQUE,
    gstin               VARCHAR(20) NOT NULL UNIQUE,
    category            VARCHAR(40) NOT NULL CHECK (category IN ('PHARMA', 'SURGICAL_CONSUMABLES', 'LAB_REAGENTS', 'MEDICAL_EQUIPMENT')),
    city                VARCHAR(60) NOT NULL,
    state               VARCHAR(60) NOT NULL,
    contact_person      VARCHAR(100) NOT NULL,
    phone               VARCHAR(20) NOT NULL,
    avg_lead_time_days  SMALLINT NOT NULL CHECK (avg_lead_time_days > 0),
    reliability_score   NUMERIC(3,2) NOT NULL CHECK (reliability_score BETWEEN 1.00 AND 5.00)
);

CREATE TABLE hospital_inventory (
    item_id             VARCHAR(16) PRIMARY KEY,
    item_code           VARCHAR(24) NOT NULL UNIQUE,
    item_name           VARCHAR(140) NOT NULL,
    category            VARCHAR(40) NOT NULL CHECK (category IN ('PPE', 'SURGICAL', 'IV_CONSUMABLES', 'LAB_REAGENTS', 'DIAGNOSTIC_SUPPLIES', 'OXYGEN_GAS')),
    supplier_id         VARCHAR(16) NOT NULL REFERENCES suppliers(supplier_id),
    batch_number        VARCHAR(32) NOT NULL,
    unit_of_measure     VARCHAR(24) NOT NULL,
    quantity_on_hand    INTEGER NOT NULL CHECK (quantity_on_hand >= 0),
    reorder_level       INTEGER NOT NULL CHECK (reorder_level >= 0),
    unit_cost_inr       NUMERIC(10,2) NOT NULL CHECK (unit_cost_inr >= 0),
    expiry_date         DATE,
    stock_status        VARCHAR(20) NOT NULL CHECK (stock_status IN ('IN_STOCK', 'LOW_STOCK', 'OUT_OF_STOCK', 'NEAR_EXPIRY', 'EXPIRED')),
    last_restocked_at   TIMESTAMPTZ NOT NULL
);

CREATE TABLE purchase_orders (
    po_id               VARCHAR(16) PRIMARY KEY,
    po_number           VARCHAR(24) NOT NULL UNIQUE,
    supplier_id         VARCHAR(16) NOT NULL REFERENCES suppliers(supplier_id),
    requested_by_staff_id VARCHAR(16) NOT NULL REFERENCES staff(staff_id),
    order_category      VARCHAR(30) NOT NULL CHECK (order_category IN ('PHARMA', 'CONSUMABLES', 'LAB_REAGENTS', 'EQUIPMENT')),
    item_summary        VARCHAR(220) NOT NULL,
    total_amount_inr    NUMERIC(12,2) NOT NULL CHECK (total_amount_inr >= 0),
    status              VARCHAR(24) NOT NULL CHECK (status IN ('DRAFT', 'PENDING_APPROVAL', 'APPROVED', 'ORDERED', 'RECEIVED', 'DELAYED')),
    ordered_at          TIMESTAMPTZ NOT NULL,
    expected_delivery   DATE NOT NULL
);

-- -----------------------------------------------------------------------------
-- 8. BILLING, GOVERNANCE, HUMAN APPROVAL, AUDIT & RAG POLICIES
-- -----------------------------------------------------------------------------

CREATE TABLE billing_invoices (
    invoice_id          VARCHAR(16) PRIMARY KEY,
    invoice_number      VARCHAR(28) NOT NULL UNIQUE,
    encounter_id        VARCHAR(16) NOT NULL UNIQUE REFERENCES encounters(encounter_id),
    patient_id          VARCHAR(16) NOT NULL REFERENCES patients(patient_id),
    consultation_inr    NUMERIC(12,2) NOT NULL DEFAULT 0 CHECK (consultation_inr >= 0),
    bed_charges_inr     NUMERIC(12,2) NOT NULL DEFAULT 0 CHECK (bed_charges_inr >= 0),
    lab_charges_inr     NUMERIC(12,2) NOT NULL DEFAULT 0 CHECK (lab_charges_inr >= 0),
    pharmacy_charges_inr NUMERIC(12,2) NOT NULL DEFAULT 0 CHECK (pharmacy_charges_inr >= 0),
    procedure_charges_inr NUMERIC(12,2) NOT NULL DEFAULT 0 CHECK (procedure_charges_inr >= 0),
    total_amount_inr    NUMERIC(12,2) NOT NULL CHECK (total_amount_inr >= 0),
    insurance_covered_inr NUMERIC(12,2) NOT NULL DEFAULT 0 CHECK (insurance_covered_inr >= 0),
    patient_payable_inr NUMERIC(12,2) NOT NULL CHECK (patient_payable_inr >= 0),
    payer_name          VARCHAR(80) NOT NULL,
    payment_status      VARCHAR(24) NOT NULL CHECK (payment_status IN ('PAID', 'PARTIAL', 'PENDING', 'INSURANCE_CLAIMED')),
    issued_at           TIMESTAMPTZ NOT NULL,
    CHECK (ROUND(consultation_inr + bed_charges_inr + lab_charges_inr + pharmacy_charges_inr + procedure_charges_inr, 2) = ROUND(total_amount_inr, 2)),
    CHECK (ROUND(insurance_covered_inr + patient_payable_inr, 2) = ROUND(total_amount_inr, 2))
);

CREATE TABLE approval_requests (
    approval_id         VARCHAR(16) PRIMARY KEY,
    agent_name          VARCHAR(50) NOT NULL,
    requested_by_user_id VARCHAR(16) NOT NULL REFERENCES users(user_id),
    approver_role_id    VARCHAR(16) NOT NULL REFERENCES roles(role_id),
    action_type         VARCHAR(60) NOT NULL,
    target_entity_type  VARCHAR(40) NOT NULL,
    target_entity_id    VARCHAR(24) NOT NULL,
    rationale           TEXT NOT NULL,
    proposed_payload_json TEXT NOT NULL,
    status              VARCHAR(20) NOT NULL CHECK (status IN ('PENDING', 'APPROVED', 'REJECTED', 'EXPIRED')),
    created_at          TIMESTAMPTZ NOT NULL,
    decided_at          TIMESTAMPTZ,
    decided_by_user_id  VARCHAR(16) REFERENCES users(user_id)
);

CREATE TABLE audit_logs (
    audit_id            VARCHAR(16) PRIMARY KEY,
    user_id             VARCHAR(16) NOT NULL REFERENCES users(user_id),
    role_name           VARCHAR(40) NOT NULL,
    agent_invoked       VARCHAR(50) NOT NULL,
    tool_or_api_name    VARCHAR(80) NOT NULL,
    action_type         VARCHAR(20) NOT NULL,
    resource_type       VARCHAR(40) NOT NULL,
    resource_id         VARCHAR(32),
    permission_result   VARCHAR(24) NOT NULL CHECK (permission_result IN ('ALLOWED', 'DENIED', 'APPROVAL_REQUIRED')),
    latency_ms          INTEGER NOT NULL CHECK (latency_ms >= 0),
    summary_text        VARCHAR(260) NOT NULL,
    created_at          TIMESTAMPTZ NOT NULL
);

CREATE TABLE hospital_policies_sops (
    policy_id           VARCHAR(16) PRIMARY KEY,
    policy_code         VARCHAR(24) NOT NULL UNIQUE,
    title               VARCHAR(160) NOT NULL,
    category            VARCHAR(50) NOT NULL,
    department_scope    VARCHAR(60) NOT NULL,
    version             VARCHAR(16) NOT NULL,
    effective_date      DATE NOT NULL,
    owner_role          VARCHAR(40) NOT NULL,
    content_markdown    TEXT NOT NULL
);

-- -----------------------------------------------------------------------------
-- PERFORMANCE INDEXES FOR HOSPITALOS AGENTS & API QUERIES
-- -----------------------------------------------------------------------------
CREATE INDEX idx_patients_name ON patients (full_name);
CREATE INDEX idx_patients_city ON patients (city);
CREATE INDEX idx_appointments_date_status ON appointments (appointment_date, status);
CREATE INDEX idx_appointments_doctor ON appointments (doctor_id, appointment_date);
CREATE INDEX idx_encounters_patient ON encounters (patient_id, encounter_start DESC);
CREATE INDEX idx_encounters_dept_status ON encounters (department_id, status);
CREATE INDEX idx_admissions_status_ward ON admissions (status, ward_id);
CREATE INDEX idx_admissions_patient ON admissions (patient_id);
CREATE INDEX idx_vitals_encounter ON vitals (encounter_id, recorded_at DESC);
CREATE INDEX idx_diagnoses_patient ON diagnoses (patient_id, icd10_code);
CREATE INDEX idx_lab_orders_status_prio ON lab_orders (status, priority, ordered_at);
CREATE INDEX idx_lab_orders_patient ON lab_orders (patient_id);
CREATE INDEX idx_lab_results_flag ON lab_results (abnormal_flag, reported_at DESC);
CREATE INDEX idx_prescriptions_patient ON prescriptions (patient_id, prescribed_at DESC);
CREATE INDEX idx_pharmacy_inv_status ON pharmacy_inventory (stock_status, expiry_date);
CREATE INDEX idx_hospital_inv_status ON hospital_inventory (stock_status, expiry_date);
CREATE INDEX idx_nursing_tasks_status ON nursing_tasks (status, priority, due_at);
CREATE INDEX idx_staff_shifts_date ON staff_shifts (shift_date, department_id);
CREATE INDEX idx_billing_status ON billing_invoices (payment_status, issued_at DESC);
CREATE INDEX idx_approvals_status ON approval_requests (status, created_at DESC);
CREATE INDEX idx_audit_logs_time ON audit_logs (created_at DESC, permission_result);
