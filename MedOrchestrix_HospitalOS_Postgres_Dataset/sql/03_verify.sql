-- =============================================================================
-- Quick Verification Queries for MedOrchestrix AI / HospitalOS
-- =============================================================================
SELECT 'departments' AS table_name, COUNT(*) AS rows FROM departments
UNION ALL SELECT 'roles', COUNT(*) FROM roles
UNION ALL SELECT 'role_permissions', COUNT(*) FROM role_permissions
UNION ALL SELECT 'wards', COUNT(*) FROM wards
UNION ALL SELECT 'beds', COUNT(*) FROM beds
UNION ALL SELECT 'doctors', COUNT(*) FROM doctors
UNION ALL SELECT 'staff', COUNT(*) FROM staff
UNION ALL SELECT 'users', COUNT(*) FROM users
UNION ALL SELECT 'doctor_schedules', COUNT(*) FROM doctor_schedules
UNION ALL SELECT 'staff_shifts', COUNT(*) FROM staff_shifts
UNION ALL SELECT 'patients', COUNT(*) FROM patients
UNION ALL SELECT 'patient_allergies', COUNT(*) FROM patient_allergies
UNION ALL SELECT 'appointments', COUNT(*) FROM appointments
UNION ALL SELECT 'encounters', COUNT(*) FROM encounters
UNION ALL SELECT 'admissions', COUNT(*) FROM admissions
UNION ALL SELECT 'vitals', COUNT(*) FROM vitals
UNION ALL SELECT 'diagnoses', COUNT(*) FROM diagnoses
UNION ALL SELECT 'procedures', COUNT(*) FROM procedures
UNION ALL SELECT 'clinical_notes', COUNT(*) FROM clinical_notes
UNION ALL SELECT 'nursing_tasks', COUNT(*) FROM nursing_tasks
UNION ALL SELECT 'lab_tests_catalog', COUNT(*) FROM lab_tests_catalog
UNION ALL SELECT 'lab_orders', COUNT(*) FROM lab_orders
UNION ALL SELECT 'lab_results', COUNT(*) FROM lab_results
UNION ALL SELECT 'medications_catalog', COUNT(*) FROM medications_catalog
UNION ALL SELECT 'pharmacy_inventory', COUNT(*) FROM pharmacy_inventory
UNION ALL SELECT 'prescriptions', COUNT(*) FROM prescriptions
UNION ALL SELECT 'suppliers', COUNT(*) FROM suppliers
UNION ALL SELECT 'hospital_inventory', COUNT(*) FROM hospital_inventory
UNION ALL SELECT 'purchase_orders', COUNT(*) FROM purchase_orders
UNION ALL SELECT 'billing_invoices', COUNT(*) FROM billing_invoices
UNION ALL SELECT 'approval_requests', COUNT(*) FROM approval_requests
UNION ALL SELECT 'audit_logs', COUNT(*) FROM audit_logs
UNION ALL SELECT 'hospital_policies_sops', COUNT(*) FROM hospital_policies_sops
ORDER BY table_name;
