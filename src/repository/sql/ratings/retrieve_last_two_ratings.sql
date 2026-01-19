SELECT rating
FROM rating.ratings_changelog
WHERE group_id = %s AND user_id = %s
  AND (season_number = %s OR (season_number IS NULL AND %s IS NULL))
ORDER BY created_at DESC
LIMIT 2
