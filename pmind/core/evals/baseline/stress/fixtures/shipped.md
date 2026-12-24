# Merged changes, week of March 9 (source for the release notes)

| Change | Detail |
| --- | --- |
| Salesforce sync interval | Lowered from 60 minutes to 15 minutes. Other integrations unchanged (60 minutes). |
| Okta SSO | Available on the Business plan. An admin must turn it on in Settings > Security > Single sign-on and paste the Okta metadata URL. |
| PLAT-2231 | Internal: race condition in ingest worker dedupe. No customer-visible change except fewer duplicate rows in rare cases. |
| Export file names | Report exports now include the account name in the file name. |
