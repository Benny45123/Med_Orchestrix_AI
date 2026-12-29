export const QUICK_PROMPTS = {
  SUPER_ADMIN: [
    'Why is ICU congested right now and what does our bed escalation policy require?',
    'Show top NEWS2 high risk inpatients and current lab backlog',
    'Show pending HITL approvals and immutable RBAC audit logs'
  ],
  ADMINISTRATOR: [
    'Why is ICU congested right now and what does our bed escalation policy require?',
    'Show pending approval requests and inventory stock alerts',
    'What is our inpatient discharge clearance and billing settlement SOP?'
  ],
  DOCTOR: [
    'Show top NEWS2 high risk inpatients and current lab backlog',
    'What are the mandatory criteria for ICU step-down transfer?',
    'Show clinical records and allergies for PAT-00001'
  ],
  NURSE: [
    'What are safe nurse-to-patient ratios for ICU and SBAR handover?',
    'Show top NEWS2 high risk inpatients right now',
    'Show ICU occupancy and overdue nursing tasks'
  ],
  PHARMACIST: [
    'List expired pharmacy alerts and pending prescriptions',
    'How do we manage Schedule H1 narcotics and near-expiry pharmacy batches?',
    'Show hospital inventory alerts'
  ],
  INVENTORY_MANAGER: [
    'Show hospital inventory alerts and pending approval purchase orders',
    'What is the emergency procurement and cold chain inventory threshold SOP?',
    'Show pending HITL approval requests'
  ],
  RECEPTIONIST: [
    'What is our outpatient appointment scheduling and no-show policy?',
    'How are PM-JAY and Aarogyasri cashless insurance claims processed?',
    'Show NEWS2 early warning score triage ranking for inpatients'
  ],
  PATIENT: [
    'Show my lab results and clinical summary',
    'Show clinical records and vitals for PAT-00099',
    'What is the synthetic data usage and clinical AI safety disclaimer?'
  ]
};
