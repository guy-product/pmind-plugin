# SMS reminder 24 hours before the job

<!-- Top half: frozen at start, 2026-11-02. Never edit it after the start. -->

- Hypothesis: a text to the client 24 hours before the job cuts no-shows (crew arrives, client not home)
- Risk tested: value
- Success metric: no-show rate (jobs marked "client not home" / jobs with a crew arrival), per arm; success is a drop of at least 3 percentage points in the reminder arm against control
- Guardrails: client SMS opt-out rate in the reminder arm stays under 2% of clients texted
- Population: all customer accounts, test accounts out, jobs scheduled 2026-11-03 to 2026-11-30
- Comparison: jobs randomized 50/50 per job into control (no text) and reminder
- Length: 4 weeks, 2026-11-03 to 2026-11-30
- Stop rule: stop early if opt-outs pass 5%
- If it wins: ship the reminder to all accounts as a default-on setting
- If it loses: keep SMS Reminders opt-in as today and test a 2-hour reminder instead
- Frozen: 2026-11-02, the owner [src: said, owner, 2026-11-02]

## Readout

<!-- Filled at the end date from the data-pull output. -->

(not written yet)
