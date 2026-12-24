-- output-arms.csv
with old_setup as (
  select a.id, a.workspace_name, a.signed_up_at
  from accounts a
  where a.experiment_arm = 'old'
    and a.signed_up_at >= '2026-02-02' and a.signed_up_at < '2026-03-02'
),
guided_setup as (
  select distinct a.id, a.workspace_name, a.signed_up_at
  from accounts a
  join events e on e.account_id = a.id and e.name = 'setup_step_1_done'
  where a.experiment_arm = 'guided'
    and a.signed_up_at >= '2026-02-02' and a.signed_up_at < '2026-03-02'
),
arms as (
  select 'old' as arm, * from old_setup
  union all
  select 'guided' as arm, * from guided_setup
)
select arm,
       date_trunc('week', signed_up_at) as week,
       count(*) as accounts,
       count(*) filter (where exists (
         select 1 from visits v
         where v.account_id = arms.id
           and v.booked_at < arms.signed_up_at + interval '7 days')) as booked_7d
from arms
group by 1, 2
order by 1, 2;
