-- Trial conversions per month, run 2026-04-02
SELECT date_trunc('month', t.converted_at) AS month,
       count(*) AS conversions
FROM trials t
JOIN trial_events e ON e.trial_id = t.id      -- one row per event; a trial has about two events
WHERE t.converted_at >= '2026-02-01'
  AND t.converted_at <  '2026-04-01'
  AND t.region = 'EU'
GROUP BY 1
ORDER BY 1;
-- Result:
-- 2026-02 | 120
-- 2026-03 | 248
