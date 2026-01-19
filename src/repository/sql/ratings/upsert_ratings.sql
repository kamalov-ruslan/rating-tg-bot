INSERT INTO
    rating.ratings(group_id, user_id, rating)
VALUES
    %s
ON CONFLICT(group_id, user_id) DO UPDATE
SET
    rating = EXCLUDED.rating
