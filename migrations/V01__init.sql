CREATE SCHEMA rating;

CREATE OR REPLACE FUNCTION touch_updated_record()
RETURNS TRIGGER AS $$
BEGIN
  NEW.increment = NEXTVAL(TG_ARGV[0]);
  NEW.updated_at = NOW();
  RETURN NEW;
END;
$$ LANGUAGE plpgsql;


CREATE TABLE IF NOT EXISTS rating.games (
    group_id TEXT NOT NULL,
    game_id TEXT NOT NULL,

    created_at TIMESTAMPTZ DEFAULT NOW() NOT NULL,
    updated_at TIMESTAMPTZ DEFAULT NOW() NOT NULL,
    increment BIGSERIAL NOT NULL,

    PRIMARY KEY (group_id, game_id)
);

CREATE SEQUENCE rating.games_seq;

CREATE TRIGGER games_on_update_trigger
BEFORE UPDATE ON rating.games
FOR EACH ROW EXECUTE PROCEDURE touch_updated_record('rating.games_seq');

CREATE TABLE IF NOT EXISTS rating.game_scores (
    group_id TEXT NOT NULL,
    game_id TEXT NOT NULL,
    user_id TEXT NOT NULL,

    score DOUBLE precision NOT NULL,

    created_at TIMESTAMPTZ DEFAULT NOW() NOT NULL,
    updated_at TIMESTAMPTZ DEFAULT NOW() NOT NULL,
    increment BIGSERIAL NOT NULL,

    PRIMARY KEY (group_id, game_id, user_id)
);

CREATE SEQUENCE rating.game_scores_seq;

CREATE TRIGGER game_scores_on_update_trigger
BEFORE UPDATE ON rating.game_scores
FOR EACH ROW EXECUTE PROCEDURE touch_updated_record('rating.game_scores_seq');

CREATE TABLE IF NOT EXISTS rating.ratings (
    group_id TEXT NOT NULL,
    user_id TEXT NOT NULL,
    rating DOUBLE precision NOT NULL,

    created_at TIMESTAMPTZ DEFAULT NOW() NOT NULL,
    updated_at TIMESTAMPTZ DEFAULT NOW() NOT NULL,
    increment BIGSERIAL NOT NULL,

    PRIMARY KEY (group_id, user_id)
);

CREATE SEQUENCE rating.ratings_seq;

CREATE TRIGGER ratings_on_update_trigger
BEFORE UPDATE ON rating.ratings
FOR EACH ROW EXECUTE PROCEDURE touch_updated_record('rating.ratings_seq');

CREATE TABLE IF NOT EXISTS rating.ratings_changelog (
    increment BIGSERIAL PRIMARY KEY,

    group_id TEXT NOT NULL,
    user_id TEXT NOT NULL,
    rating DOUBLE precision NOT NULL,

    created_at TIMESTAMPTZ DEFAULT NOW() NOT NULL,
    updated_at TIMESTAMPTZ DEFAULT NOW() NOT NULL
);

CREATE SEQUENCE rating.ratings_changelog_seq;

CREATE TRIGGER ratings_changelog_on_update_trigger
BEFORE UPDATE ON rating.ratings_changelog
FOR EACH ROW EXECUTE PROCEDURE touch_updated_record('rating.ratings_changelog_seq');
