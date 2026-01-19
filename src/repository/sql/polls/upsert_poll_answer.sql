INSERT INTO rating.poll_answers (poll_id, user_id, username, accepted)
VALUES (%s, %s, %s, %s)
ON CONFLICT (poll_id, user_id) DO UPDATE SET
    username = EXCLUDED.username,
    accepted = EXCLUDED.accepted
