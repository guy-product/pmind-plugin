# Jobs done as scheduled, weeks 45 to 48

- Pulled: 2026-12-01 by data-pull
- Question: did jobs done as scheduled move after Route Planner v2 shipped (2026-11-20)?
- Source: production database, read only; test accounts out per company/data.md
- Query: [query.sql](./query.sql)
- Result: [result.csv](./result.csv)

## Reading

- All accounts: 91% in week 46, 84% in week 48
- Business tier (on v2 since 2026-11-20): 92% in week 46, 79% in week 48
- Team and Starter (still on v1): 90% in week 46, 89% in week 48
- Week 48 holds Thanksgiving (Thursday 2026-11-26); the Team and Starter accounts show no dip that week

## Caveats

- One week after the change; 6 Business accounts, 31 Team and Starter accounts
