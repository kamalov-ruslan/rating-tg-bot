SELECT game_id
FROM rating.games
WHERE group_id = %s
ORDER BY created_at DESC
LIMIT 1

