DELETE FROM rating.ratings AS r USING (VALUES %s) AS del(group_id, user_id)
WHERE (r.group_id, r.user_id) = (del.group_id, del.user_id)
