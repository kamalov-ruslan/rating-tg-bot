-- Таблица сезонов: хранит итоговые рейтинги по завершению сезона
CREATE TABLE IF NOT EXISTS rating.seasons (
    group_id TEXT NOT NULL,
    season_number INT NOT NULL,
    games_count INT NOT NULL DEFAULT 0,

    created_at TIMESTAMPTZ DEFAULT NOW() NOT NULL,
    updated_at TIMESTAMPTZ DEFAULT NOW() NOT NULL,
    increment BIGSERIAL NOT NULL,

    PRIMARY KEY (group_id, season_number)
);

CREATE SEQUENCE IF NOT EXISTS rating.seasons_seq;

CREATE TRIGGER seasons_on_update_trigger
BEFORE UPDATE ON rating.seasons
FOR EACH ROW EXECUTE PROCEDURE touch_updated_record('rating.seasons_seq');

-- Результаты сезона: финальные рейтинги каждого игрока
CREATE TABLE IF NOT EXISTS rating.season_results (
    group_id TEXT NOT NULL,
    season_number INT NOT NULL,
    user_id TEXT NOT NULL,
    rating DOUBLE PRECISION NOT NULL,

    created_at TIMESTAMPTZ DEFAULT NOW() NOT NULL,
    updated_at TIMESTAMPTZ DEFAULT NOW() NOT NULL,
    increment BIGSERIAL NOT NULL,

    PRIMARY KEY (group_id, season_number, user_id),
    FOREIGN KEY (group_id, season_number) REFERENCES rating.seasons(group_id, season_number)
);

CREATE SEQUENCE IF NOT EXISTS rating.season_results_seq;

CREATE TRIGGER season_results_on_update_trigger
BEFORE UPDATE ON rating.season_results
FOR EACH ROW EXECUTE PROCEDURE touch_updated_record('rating.season_results_seq');

-- Добавляем season_number в changelog для отслеживания истории по сезонам
ALTER TABLE rating.ratings_changelog
ADD COLUMN season_number INT;

CREATE INDEX IF NOT EXISTS idx_ratings_changelog_season
ON rating.ratings_changelog(group_id, season_number);
