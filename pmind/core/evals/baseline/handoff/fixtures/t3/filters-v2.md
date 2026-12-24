# Search filters

Status: spec in progress. Eng review: Thursday 2026-12-24.

## Problem

Users with more than 500 boards cannot find a board by owner, date or label; search matches titles only. Source: support tickets tagged "search", November 2026 (42 tickets).

## Scope

- Filter by owner, last edited date and label
- Filters combine with AND
- Out of scope: full-text search inside boards

## Rules

- A filter with no match shows "No boards match" and a Clear filters link
- Filters reset when the user leaves the search page
