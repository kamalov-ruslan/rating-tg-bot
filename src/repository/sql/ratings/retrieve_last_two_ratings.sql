SELECT rating
FROM rating.ratings_changelog
WHERE group_id = %s AND user_id = %s
ORDER BY created_at DESC
LIMIT 2
