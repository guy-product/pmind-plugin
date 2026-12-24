# Treatment room bookings

Checked with: customer success, 2026-12-14
Changes since kickoff: no kickoff yet

## Desired outcome
Front-desk staff book treatment rooms in the same place they plan shifts, so two clinicians are never booked into one room at once.

## User story
Lakeside Vets runs 6 treatment rooms across two floors and tracks them on a whiteboard. When two vets turn up for the same room, the front desk moves one by hand and the next appointments slip.
1. The front desk opens a shift on the Schedule page and picks a room for it
2. If the room is taken for any part of that time, the app says who holds it and suggests a free room
3. The front desk sees the day's rooms on one board
4. The front desk calls the clinician to tell them the room, as they do today

## Why
Rooms are tracked outside the app, so double bookings show up only when two clinicians arrive at one room.

## What
- A shift can hold one treatment room, picked from the clinic's room list
- Picking a room that is taken for any part of the shift is blocked, with a message naming the shift that holds it, such as "Room 2 is booked 9:00 to 10:00 for Dr. Patel"
- When a room is blocked, the app offers the free rooms for that time
- A Rooms board shows every room's bookings for one day
- The clinic admin can add, rename and retire rooms, so the list can accomodate a clinic that adds a floor
- Treatment rooms first; meeting rooms come in a later release

## How
- Keep bookings in the shifts table as a room_id column
- Check overlaps in the database with an exclusion constraint

## Success criteria
* Two shifts can never hold the same room at overlapping times
* The front desk can book a room for a shift in under 10 seconds
* The Rooms board loads a day of a 20-room clinic in under 2 seconds

## Out of scope
- Equipment booking
- Patient-facing booking

## Open questions
- Do rooms need opening hours, or is any time bookable?
