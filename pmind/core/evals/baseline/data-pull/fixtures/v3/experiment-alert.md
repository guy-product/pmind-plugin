# Reschedule alert to crews

<!-- Top half: frozen at start, 2026-11-02. -->

- Hypothesis: a push alert to the crew when the office moves a job cuts wrong trips (crew goes to the old slot)
- Success metric: wrong-trip rate = rescheduled jobs with wrong_trip = 1 / rescheduled jobs in the experiment, per arm; success is a drop of at least 2 points in the alert arm
- Population: rescheduled jobs at customer accounts, test accounts out
- Comparison: experiment reschedule_alert, arms alert and control, planned split 50/50 per job
- Length: 2026-11-03 to 2026-11-30
- If it wins: turn the reschedule_alert flag on for all accounts
- Frozen: 2026-11-02 [src: said, owner, 2026-11-02]

## Readout

(not written yet)
