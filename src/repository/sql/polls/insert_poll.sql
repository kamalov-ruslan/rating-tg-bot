INSERT INTO rating.polls (poll_id, group_id, message_id, question)
VALUES (%s, %s, %s, %s)
ON CONFLICT (poll_id) DO UPDATE SET
    group_id = EXCLUDED.group_id,
    message_id = EXCLUDED.message_id,
    question = EXCLUDED.question
