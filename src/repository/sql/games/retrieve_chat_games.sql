SELECT
    g.game_id,
    g.created_at,
    json_agg(
        json_build_object('user_id', gs.user_id, 'score', gs.score)
        ORDER BY gs.score DESC
    ) AS participants
FROM rating.games g
JOIN rating.game_scores gs
    ON g.group_id = gs.group_id AND g.game_id = gs.game_id
WHERE g.group_id = %s
GROUP BY g.game_id, g.created_at
ORDER BY g.created_at DESC
LIMIT %s
