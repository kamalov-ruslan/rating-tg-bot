SELECT
    user_id,
    rating
FROM rating.ratings
WHERE (group_id, user_id) IN (%s)
FOR NO KEY UPDATE
