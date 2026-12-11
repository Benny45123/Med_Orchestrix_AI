-- =============================================================================
-- MedOrchestrix AI / HospitalOS — Agent-Ready Operational Views
-- =============================================================================

-- 1. Bed Occupancy & Capacity by Ward (Operations Agent + Administrator)
CREATE OR REPLACE VIEW v_bed_occupancy_by_ward AS
SELECT
    w.ward_id,
    w.ward_code,
    w.ward_name,
    w.ward_type,
    d.department_name,
    COUNT(b.bed_id) AS total_beds,
    COUNT(b.bed_id) FILTER (WHERE b.status = 'OCCUPIED') AS occupied_beds,
    COUNT(b.bed_id) FILTER (WHERE b.status = 'AVAILABLE') AS available_beds,
    COUNT(b.bed_id) FILTER (WHERE b.status = 'MAINTENANCE') AS maintenance_beds,
    ROUND(
        100.0 * COUNT(b.bed_id) FILTER (WHERE b.status = 'OCCUPIED') / NULLIF(COUNT(b.bed_id), 0),
        1
    ) AS occupancy_pct
FROM wards w
JOIN departments d ON d.department_id = w.department_id
LEFT JOIN beds b ON b.ward_id = w.ward_id
GROUP BY w.ward_id, w.ward_code, w.ward_name, w.ward_type, d.department_name
ORDER BY occupancy_pct DESC;

-- 2. Live Lab Backlog (Operations Agent + Clinical Agent)
CREATE OR REPLACE VIEW v_lab_backlog AS
SELECT
    lo.lab_order_id,
    lo.priority,
    lo.status,
    lo.ordered_at,
    lt.test_name,
    lt.category AS lab_category,
    lt.tat_hours,
    p.uhid,
    p.full_name AS patient_name,
    d.department_name,
    doc.full_name AS ordered_by_doctor,
    ROUND(EXTRACT(EPOCH FROM (NOW() - lo.ordered_at)) / 3600.0, 1) AS pending_hours
FROM lab_orders lo
JOIN lab_tests_catalog lt ON lt.lab_test_id = lo.lab_test_id
JOIN patients p ON p.patient_id = lo.patient_id
JOIN encounters e ON e.encounter_id = lo.encounter_id
JOIN departments d ON d.department_id = e.department_id
JOIN doctors doc ON doc.doctor_id = lo.ordered_by_doctor_id
WHERE lo.status IN ('ORDERED', 'SAMPLE_COLLECTED', 'IN_PROGRESS')
ORDER BY
    CASE lo.priority WHEN 'STAT' THEN 1 WHEN 'URGENT' THEN 2 ELSE 3 END,
    lo.ordered_at ASC;

-- 3. Pharmacy Low-Stock & Expiry Alerts (Pharmacy Agent)
CREATE OR REPLACE VIEW v_pharmacy_alerts AS
SELECT
    pi.batch_id,
    m.drug_code,
    m.generic_name,
    m.brand_name,
    m.therapeutic_class,
    m.schedule_category,
    pi.batch_number,
    pi.quantity_on_hand,
    m.reorder_level,
    pi.expiry_date,
    pi.stock_status,
    pi.storage_location
FROM pharmacy_inventory pi
JOIN medications_catalog m ON m.medication_id = pi.medication_id
WHERE pi.stock_status IN ('LOW_STOCK', 'OUT_OF_STOCK', 'NEAR_EXPIRY', 'EXPIRED')
ORDER BY pi.expiry_date ASC, pi.quantity_on_hand ASC;

-- 4. Hospital Consumables & Inventory Alerts (Inventory Agent)
CREATE OR REPLACE VIEW v_inventory_alerts AS
SELECT
    hi.item_id,
    hi.item_code,
    hi.item_name,
    hi.category,
    hi.batch_number,
    hi.quantity_on_hand,
    hi.reorder_level,
    hi.unit_of_measure,
    hi.expiry_date,
    hi.stock_status,
    s.supplier_name,
    s.avg_lead_time_days
FROM hospital_inventory hi
JOIN suppliers s ON s.supplier_id = hi.supplier_id
WHERE hi.stock_status IN ('LOW_STOCK', 'OUT_OF_STOCK', 'NEAR_EXPIRY', 'EXPIRED')
ORDER BY hi.stock_status, hi.expiry_date NULLS LAST;

-- 5. Active Inpatients & Pending Nursing Tasks (Doctor + Nurse Agents)
CREATE OR REPLACE VIEW v_active_inpatients AS
SELECT
    a.admission_id,
    a.status AS admission_status,
    a.admitted_at,
    p.patient_id,
    p.uhid,
    p.full_name AS patient_name,
    p.gender,
    p.blood_group,
    w.ward_name,
    b.bed_code,
    doc.full_name AS attending_doctor,
    d.department_name,
    (SELECT COUNT(*) FROM nursing_tasks nt
     WHERE nt.admission_id = a.admission_id AND nt.status IN ('PENDING', 'OVERDUE')) AS open_nursing_tasks,
    (SELECT COUNT(*) FROM lab_orders lo
     WHERE lo.encounter_id = a.encounter_id AND lo.status <> 'COMPLETED') AS pending_labs
FROM admissions a
JOIN patients p ON p.patient_id = a.patient_id
JOIN wards w ON w.ward_id = a.ward_id
JOIN beds b ON b.bed_id = a.bed_id
JOIN doctors doc ON doc.doctor_id = a.admitting_doctor_id
JOIN departments d ON d.department_id = w.department_id
WHERE a.status IN ('ADMITTED', 'DISCHARGE_PENDING')
ORDER BY a.admitted_at DESC;

-- 6. Pending Human-in-the-Loop Approvals (Administrator + Super Admin)
CREATE OR REPLACE VIEW v_pending_approvals AS
SELECT
    ar.approval_id,
    ar.agent_name,
    ar.action_type,
    ar.target_entity_type,
    ar.target_entity_id,
    ar.rationale,
    u.full_name AS requested_by,
    r.role_name AS required_approver_role,
    ar.created_at
FROM approval_requests ar
JOIN users u ON u.user_id = ar.requested_by_user_id
JOIN roles r ON r.role_id = ar.approver_role_id
WHERE ar.status = 'PENDING'
ORDER BY ar.created_at DESC;

-- 7. Department Operational KPIs (Administrator + Operations Agent)
CREATE OR REPLACE VIEW v_department_kpis AS
SELECT
    d.department_id,
    d.department_name,
    COUNT(DISTINCT e.encounter_id) AS total_encounters,
    COUNT(DISTINCT e.encounter_id) FILTER (WHERE e.encounter_type = 'EMERGENCY') AS emergency_visits,
    COUNT(DISTINCT a.admission_id) FILTER (WHERE a.status IN ('ADMITTED', 'DISCHARGE_PENDING')) AS active_inpatients,
    COUNT(DISTINCT lo.lab_order_id) FILTER (WHERE lo.status IN ('ORDERED', 'SAMPLE_COLLECTED', 'IN_PROGRESS')) AS open_lab_orders,
    COALESCE(SUM(bi.total_amount_inr), 0) AS total_billed_inr
FROM departments d
LEFT JOIN encounters e ON e.department_id = d.department_id
LEFT JOIN admissions a ON a.encounter_id = e.encounter_id
LEFT JOIN lab_orders lo ON lo.encounter_id = e.encounter_id
LEFT JOIN billing_invoices bi ON bi.encounter_id = e.encounter_id
GROUP BY d.department_id, d.department_name
ORDER BY total_encounters DESC;
