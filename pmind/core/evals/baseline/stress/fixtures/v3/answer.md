# Answer: confirm-or-release for appointments

## The problem

At 18% no-shows, a typical clinic loses about 248 appointments a week. Clinics already send a reminder, so the reminder is not the gap. As one clinic manager put it: "I don't need more reminders, I need to know who's actually coming."

## What we build

The 24-hour SMS gets two replies: Confirm or Release. A released slot goes back on the clinic's schedule at once, so the front desk can fill it from the waitlist.

## Why this

It uses the SMS clinics already send, so two engineers can ship it in 4 weeks. The Head of Support gets an answer to the complaint that reminders do not change who comes. Finance also asked us to cut SMS costs, and two-way replies do not add messages.

## Risks

- Patients ignore the reply buttons: we show the clinic who has not answered
- GDPR fines if reply data is stored too long

## How we will know

- No-show rate drops from 18% to 14% within 8 weeks of launch
- At least half of patients answer Confirm or Release

## The prototype screen

The front desk view of tomorrow: each appointment shows Confirmed, Released or No answer. Sample numbers, marked (sample), fill the screen: 31 confirmed (sample), 4 released (sample), 9 no answer (sample). They illustrate the screen; they are not results.
