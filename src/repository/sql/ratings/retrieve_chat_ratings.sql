SELECT
    user_id,
    rating
FROM rating.ratings
WHERE group_id = %s
