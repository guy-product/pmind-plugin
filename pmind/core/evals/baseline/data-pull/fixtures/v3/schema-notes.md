# Schema notes

Tables in data/fernlight.db. Newest data: 2026-12-15.

## accounts

- account_id (key), name, plan (Starter, Team, Business), stage (customer, internal), created_at
- Names are not unique: two franchise accounts can share a trading name. Always group by account_id

## crews

- crew_id, account_id, lead_name, lead_email, created_at. Holds personal data: never select lead_name or lead_email into a saved file

## jobs

- job_id, account_id, crew_id, created_at (date), scheduled_date, completed_at (timestamp, set when the crew taps Done), status (open, done, cancelled), rescheduled (1 if the job was moved), wrong_trip (1 if the crew went to the old slot after a move)
- A done job has completed_at; open and cancelled jobs do not

## experiment_exposures

- job_id, account_id, experiment, arm, exposed_at. One row per job in an experiment

## feature_flags

- flag, account_id, enabled, updated_at. Live flag state from the flag tool, one row per account the flag is set for; no row means off
