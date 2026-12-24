# Export saved reports

## WHY

Admins copy report tables by hand into spreadsheets every week. Three support tickets this month asked for an export.

## OUTCOME

An admin downloads any saved report as a file.

## USER STORY

An admin opens a saved report, clicks Export, and gets a file with every row and column the report shows.

## SCOPE

* In: saved reports, all columns shown on screen
* Out: scheduled exports, email delivery
* We will support CSV or JSON export, to be decided after the design review.

## SUCCESS CRITERIA

* A report with 10,000 rows exports in under 10 seconds
* The file opens in a spreadsheet app with the same column order as the screen
