DELETE FROM rating.ratings_changelog r
USING (
    SELECT MAX(created_at) AS ts
    FROM rating.ratings_changelog
    WHERE group_id = %s
      AND (season_number = %s OR (season_number IS NULL AND %s IS NULL))
) last
WHERE r.group_id = %s 
  AND r.created_at = last.ts
  AND (r.season_number = %s OR (r.season_number IS NULL AND %s IS NULL))
