# Metric definition lock

A number does not go to leadership until it passes every box. Until then it stays in drafts the owner reviews, with its caveat. Purpose: no walkbacks after a number is broadcast.

## The gate

- [ ] Falsifier first: before looking at the number, state the check that would prove the claim wrong
- [ ] Definition written: numerator, denominator, what each counts
- [ ] Source named: tables or fields, and the saved, re-runnable query
- [ ] Population and filters stated on the number (test accounts: `company/data.md` § Test accounts to exclude)
- [ ] Time window and as-of date
- [ ] Reproducible: re-running the saved query gives the same number. If not, stop.
- [ ] Sanity check against a second source or the prior value; any delta explained
- [ ] Caveats: correlation or cause, sample size, known confounders
- [ ] Plain meaning plus one limit: one line on what it means, one on what it does not

Any box unchecked: do not broadcast it as a KPI. In a draft for the owner to review, keep the number with its source, date and caveat, and name the unchecked boxes under the draft; never leave it out.

## Locking a KPI

- A KPI is locked when its file in `knowledge/metrics/` carries a lock date and the owner's word with a source
- Set no target before the lock
- After the lock, formula, grain, population and source change only as a new version in the file's Changes table
- A new version needs the owner's yes and gets a new baseline; old readings stay as they were
- Readings from a superseded version go to Retired readings with the date and the reason
- Never renumber KPIs; refer to each by name
- A KPI value lives in one file; other files link to it and never copy the number
- Every KPI uses the same test-account exclusion list, at every grain
- Hold the target while the tracking the KPI depends on is still being built

## Common traps (examples)

| Trap | Check |
| --- | --- |
| The event table logged only web bookings, so mobile read zero | Count the numerator by segment; a segment at zero needs a reason |
| A repeat-booker rate counted any second booking, mostly re-counting the rebooking KPI | Name the nearest KPI; check the overlap |
| A profile-complete rate hit 95% because the signup form made every field required | Ask if it can reach 100% with no user outcome; if yes, it is a field count |
| One blended conversion rate mixed free and paid accounts | Report segments apart before the blend |
| A flat signup-to-booking rate hid a tenfold jump in signups | Report numerator and denominator with every reading |
| One large account made most of the bookings | State the top account's share; above half, say so on the number |
| Signups rose during a marketing push and fell back after it | Ask what moves it with no product change |
| Three denominators for one KPI sat in three files | Settle the denominator before any pull |
| No stored history, so nothing could be trended | Save every reading with date and query |
| Total bookings to date only ever went up (a vanity count) | Report a rate or a count per period, never a running total |
