SELECT username
FROM rating.poll_answers
WHERE poll_id = %s AND accepted = TRUE
