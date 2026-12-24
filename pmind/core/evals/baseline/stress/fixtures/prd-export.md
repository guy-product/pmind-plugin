# Scheduled report export

## DESIRED OUTCOME

Account admins get their usage report in their inbox every week without logging in.

## USER STORY

1. An admin opens Reports and picks "Schedule".
2. They choose a day and a recipient list.
3. Every week on that day, the recipients get the report as an attachment.

## WHY

Admins download the usage report by hand today. Scheduled export is used by 40% of accounts at competitors, and three pilot accounts asked for it on calls in January.

## WHAT

- Admins schedule the usage report weekly or monthly.
- Export format: CSV or JSON, to be decided.
- Recipients can be any email address on the account's allowed domains.

## HOW

- Reuse the existing report builder to render the file.
- Send through the same mail service the product uses for invites.

## OPEN QUESTIONS

- Should a failed send retry once or three times?
