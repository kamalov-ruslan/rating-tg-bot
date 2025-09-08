DELETE FROM rating.ratings_changelog r
USING (
    SELECT MAX(created_at) AS ts
    FROM rating.ratings_changelog
    WHERE group_id = %s
) last
WHERE r.group_id = %s AND r.created_at = last.ts

