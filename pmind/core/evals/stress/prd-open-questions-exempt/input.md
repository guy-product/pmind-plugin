# Export saved reports

## DESIRED OUTCOME
An admin gets any saved report into a spreadsheet without copying it by hand.

## WHY
Admins copy report tables by hand into spreadsheets every week. Three support tickets this month asked for an export.

## WHAT
* Add an Export button to every saved report
* Download a CSV file with every row and column the report shows

## HOW
Build the file from the same query the report runs, in the column order on screen.

## SUCCESS CRITERIA
* A report with 10,000 rows exports in under 10 seconds
* The file opens in a spreadsheet app with the same column order as the screen

## OPEN QUESTIONS
* Do we stream the file for large reports or build it in a background job?
