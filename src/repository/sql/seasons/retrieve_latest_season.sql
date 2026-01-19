SELECT season_number, created_at
FROM rating.seasons
WHERE group_id = %s
ORDER BY season_number DESC
LIMIT 1;
