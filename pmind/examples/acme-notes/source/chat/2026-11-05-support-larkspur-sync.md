# Chat thread: #support-escalations, Larkspur Tutoring lost edits

- Source: Slack, #support-escalations, thread started 2026-11-05 09:12, permalink redacted in this example
- Who: Corvan (support), Brannick (engineering lead, Sync team), Kestrin (product)
- Account: Larkspur Tutoring, 12 seats, Starter plan

<!-- Fictional example. Copied verbatim before any synthesis; never edited after. -->

**Corvan** 09:12
Larkspur Tutoring says a tutor's edits to a lesson plan vanished after she came back online. Another tutor edited the same note on the web at the same time. Customer quote from the ticket: "She worked on the bus for an hour and it's all gone. We can't trust offline anymore."

**Corvan** 09:14
Version history shows only the web edit. Ticket SYNC-412 attached.

**Brannick** 09:40
Known behaviour. When two offline edits touch the same block, last write wins and the older one is dropped before it reaches version history. We log it client side only.

**Brannick** 09:41
Cheapest fix is to keep the losing version as a conflict copy next to the note. Real merge is a much bigger project.

**Kestrin** 10:05
Same thing Fernhill told me on Monday. Brannick, can you size the conflict copy option for this cycle?

**Brannick** 10:30
About one cycle for desktop and web. Phone a cycle after.
