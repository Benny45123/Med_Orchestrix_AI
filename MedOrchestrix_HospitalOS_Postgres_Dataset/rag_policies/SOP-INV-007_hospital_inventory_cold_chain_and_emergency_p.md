# Hospital Inventory, Cold Chain & Emergency Procurement SOP

## Stock Classification
- **Critical A-Class Items**: Medical oxygen cylinders, Troponin-I cartridges, ventilator circuits, ICU IV cannulas. Maintain minimum 7-day buffer stock.
- **Cold Chain Storage**: Vaccines, Insulin, and Erythropoietin must remain between 2°C and 8°C.

## Procurement Workflow
1. Inventory Agent detects `quantity_on_hand <= reorder_level`.
2. Selects highest-reliability supplier (`reliability_score >= 4.5`) with shortest lead time.
3. Creates `DRAFT` / `PENDING_APPROVAL` PO; orders above INR 50,000 route to Administrator approval.
