# Product strategy

<!-- Changing this file needs the owner's yes (AGENTS.md § Ask vs act). -->

Last reviewed: 2026-12-10

## Vision

Every clinic visit that is booked happens: clinics stop losing hours to no-shows and double-bookings.

## The number we steer by

- Metric: kept-appointment rate
- Definition: appointments attended / appointments booked, per clinic, per week
- Source: analytics, saved query "kept-rate-weekly"

## Priorities, this quarter and next

1. Cut no-shows for multi-clinic groups (reminders, waitlist fill)
2. Make the front desk faster: fewer clicks to book, move or cancel
3. Keep mid-size groups (3 to 20 clinics) through renewal

## Non-goals

- No on-premise deployment: we run cloud only, one codebase
- We do not build billing or invoicing; clinics keep their billing tool
- No patient-facing mobile app this year; patients use SMS and the web link

## Standing missions

- Calendar sync that never double-books

## Open tensions

### Slotbridge undercuts us on price for single clinics
- Side A: Slotbridge sells a $19 single-clinic plan, under our $29 Starter  [src: slotbridge](market/competitors/slotbridge.md)
- Side B: single clinics are 5% of revenue; we steer by mid-size groups  [src: accounts](gtm/accounts.md)
- Resolves when: Slotbridge changes its single-clinic price, or single clinics pass 15% of revenue
