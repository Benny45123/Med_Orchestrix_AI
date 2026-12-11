# Pharmacy Schedule H1, Narcotics & Expiry Control SOP

## Controlled Drug Dispensing
- **Schedule H1 Antibiotics** (Meropenem, Ceftriaxone, Piperacillin-Tazobactam) require valid physician diagnosis and antimicrobial stewardship logging.
- **Narcotics** (Morphine Sulfate) are stored in the locked Narcotics Vault and require dual-sign verification.

## Allergy Cross-Check
Before dispensing, the Pharmacy Agent must verify `patient_allergies`. Severe drug allergy conflicts block auto-dispensing and create a `FLAG_DRUG_ALLERGY_OVERRIDE_REVIEW` approval request for the prescribing doctor.

## Expiry & Stock Thresholds
- **NEAR_EXPIRY**: Batches expiring within **45 days** are flagged for FEFO (First-Expired, First-Out) priority.
- **EXPIRED**: Immediately quarantined; dispensing is strictly prohibited.
- **LOW_STOCK / OUT_OF_STOCK**: Auto-draft purchase order when quantity falls below `reorder_level`.
