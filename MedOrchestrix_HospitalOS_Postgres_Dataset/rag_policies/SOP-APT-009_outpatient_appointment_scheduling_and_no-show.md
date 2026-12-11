# Outpatient Appointment Scheduling & No-Show Management

## Booking Rules
- Standard OPD slots are 15 or 20 minutes per `doctor_schedules`.
- Automated SMS/WhatsApp reminders are triggered 24 hours and 2 hours prior to `slot_time`.

## No-Show Mitigation
- Patients not checked in 15 minutes past slot time are marked `NO_SHOW` and the slot may be offered to walk-in urgent patients.
- Patients with 2+ no-shows in 90 days are flagged for tele-confirmation prior to future bookings.
