CREATE TABLE IF NOT EXISTS rating.polls (
    poll_id TEXT PRIMARY KEY,
    group_id TEXT NOT NULL,
    message_id BIGINT NOT NULL,
    question TEXT NOT NULL,

    created_at TIMESTAMPTZ DEFAULT NOW() NOT NULL,
    updated_at TIMESTAMPTZ DEFAULT NOW() NOT NULL,
    increment BIGSERIAL NOT NULL
);

CREATE SEQUENCE IF NOT EXISTS rating.polls_seq;

CREATE TRIGGER polls_on_update_trigger
BEFORE UPDATE ON rating.polls
FOR EACH ROW EXECUTE PROCEDURE touch_updated_record('rating.polls_seq');


CREATE TABLE IF NOT EXISTS rating.poll_answers (
    poll_id TEXT NOT NULL,
    user_id TEXT NOT NULL,
    username TEXT,
    accepted BOOLEAN NOT NULL,

    created_at TIMESTAMPTZ DEFAULT NOW() NOT NULL,
    updated_at TIMESTAMPTZ DEFAULT NOW() NOT NULL,
    increment BIGSERIAL NOT NULL,

    PRIMARY KEY (poll_id, user_id)
);

CREATE SEQUENCE IF NOT EXISTS rating.poll_answers_seq;

CREATE TRIGGER poll_answers_on_update_trigger
BEFORE UPDATE ON rating.poll_answers
FOR EACH ROW EXECUTE PROCEDURE touch_updated_record('rating.poll_answers_seq');
