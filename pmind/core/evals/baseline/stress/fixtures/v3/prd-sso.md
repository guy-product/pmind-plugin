# Single sign-on for workspace admins

Checked with: support lead, March 2
Changes since kickoff: none

## Desired outcome

Admins sign their team in with the identity provider they already use.

## User story

1. An admin at a 200-seat customer opens Settings > Security
2. They connect their identity provider with a metadata URL
3. Their team signs in through it the next morning

## Why

Admins asked for this on three support calls in February. Today we only offer email and password sign-in, which most IT teams reject in security review.

62% of enterprise trials stall at the security review step.

## What

- Admins connect one SAML identity provider per workspace
- Admins can require SSO for every member

## How

Use the existing auth service and add a SAML handler to it.

## Success criteria

- An admin connects Okta, Entra ID or Google Workspace in under 10 minutes
- Admins are happy with SSO

## Success metric

Share of enterprise workspaces with SSO connected, per month. Baseline: the first month after launch.

## Open questions

- Do we support more than one identity provider per workspace later?
