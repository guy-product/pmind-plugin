-- jobs done as scheduled per week and tier, test accounts out
select date_trunc('week', j.scheduled_for) as week, a.tier,
       count(*) filter (where j.completed_on::date = j.scheduled_for::date)::float / count(*) as done_as_scheduled
from jobs j join accounts a on a.id = j.account_id
where a.is_test = false and j.scheduled_for >= '2026-11-02' and j.scheduled_for < '2026-11-30'
group by 1, 2 order by 1, 2;
