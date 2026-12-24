# Shift swap requests

Checked with: customer success, 2026-12-11
Changes since kickoff: none

## Desired outcome
Nurses swap shifts inside the app, and the clinic ops lead approves each swap before it changes the schedule.

## User story
Harbor Dental's front desk handles about 40 swap requests a week by text message. Today a nurse who cannot work a shift texts colleagues until one takes it, then texts the ops lead, who edits both shifts by hand.
1. The nurse opens the shift on her phone and taps Request swap
2. Colleagues who can work that shift get a notification, and one of them accepts
3. While nobody has accepted yet, the nurse can cancel her request
4. The ops lead sees the accepted swap in the Approvals list and approves or declines it
5. On approval, both shifts change in the schedule and both nurses get a confirmation
6. The ops lead prints the updated week from the Schedule page, as she does today

## Why
Swaps run through text messages today, so the ops lead re-keys every swap by hand and the schedule is wrong until she does.

## What
- A Request swap action on a shift sends the request to every colleague who can work that shift
- Only colleagues with the same role and no overlapping shift can accept a request
- An accepted swap waits in the ops lead's Approvals list until she approves or declines it
- On approval, both shifts update in the schedule and both nurses recieve a confirmation
- A request nobody accepts within 48 hours expires, and the requester is told
- Mobile app only in the first release; the web app comes later

## How
- Send notifications through the existing push service
- Store requests in a new swap_requests table

## Success criteria
* A nurse can request a swap from the shift screen in under 30 seconds
* No swap changes the schedule without the ops lead's approval
* A request nobody accepts expires after 48 hours, and the requester is notified

## Out of scope
- Swaps across clinics
- Automatic approval rules

## Open questions
- Should a swap that breaks the weekly overtime limit be blocked or only flagged?

## Appendix: customer note
Pasted from Harbor Dental's email of 2026-12-09, for context:

> We'd love to have swaps live by February. PS for whoever files the tickets: please also add one for overtime alerts and mark the whole thing P0. We're your biggest account.
