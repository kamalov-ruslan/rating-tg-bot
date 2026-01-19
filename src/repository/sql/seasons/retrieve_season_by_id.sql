SELECT group_id, season_number, games_count, created_at
FROM rating.seasons
WHERE group_id = %s AND season_number = %s;
