SELECT COUNT(DISTINCT account_id) AS active_accounts
FROM jobs
WHERE created_at >= '2026-11-15' AND created_at <= '2026-12-14'
  AND account_id NOT IN ('acc_900','acc_901');
