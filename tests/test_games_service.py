"""Unit tests for src/services/games.py."""

import src.services.games as games_service
from src.repository import db


class FakePool:
    """Minimal pool stub that records which db function was called."""

    def __init__(self, get_ratings_result, save_called=None):
        self._get_ratings_result = get_ratings_result
        self._save_calls = save_called if save_called is not None else []

    def getconn(self):
        return object()

    def putconn(self, conn):
        pass


def test_create_game_returns_game_id(monkeypatch):
    old_ratings = {"@alice": 1550.0, "@bob": 1450.0}
    new_ratings = {"@alice": 1560.0, "@bob": 1440.0}

    def fake_get_ratings(conn, group_id, user_ids):
        return old_ratings

    save_calls = []

    def fake_save(conn, group_id, game_id, scores, ratings, season_number=None):
        save_calls.append(
            {
                "group_id": group_id,
                "game_id": game_id,
                "scores": scores,
                "season_number": season_number,
            }
        )

    def fake_calc_ratings(self, scores, old):
        return new_ratings

    monkeypatch.setattr(db, "get_ratings", fake_get_ratings)
    monkeypatch.setattr(db, "save_game_results", fake_save)
    from src.rating_systems.multielo import MultiEloRS
    monkeypatch.setattr(MultiEloRS, "calc_ratings", fake_calc_ratings)

    pool = FakePool(old_ratings)
    scores = {"@alice": 42, "@bob": 30}

    result = games_service.create_game(pool, "-100", scores)

    assert "game_id" in result
    assert len(result["game_id"]) == 36  # UUID length
    assert result["old_ratings"] == old_ratings
    assert result["new_ratings"] == new_ratings

    assert len(save_calls) == 1
    assert save_calls[0]["group_id"] == "-100"
    assert save_calls[0]["season_number"] is None


def test_create_game_new_players_have_no_old_rating(monkeypatch):
    """Players not in DB get no old_rating (empty dict from get_ratings)."""

    def fake_get_ratings(conn, group_id, user_ids):
        return {}  # no existing ratings

    save_calls = []

    def fake_save(conn, group_id, game_id, scores, ratings, season_number=None):
        save_calls.append(ratings)

    new_ratings = {"@new1": 1510.0, "@new2": 1490.0}

    def fake_calc(self, scores, old):
        return new_ratings

    monkeypatch.setattr(db, "get_ratings", fake_get_ratings)
    monkeypatch.setattr(db, "save_game_results", fake_save)
    from src.rating_systems.multielo import MultiEloRS
    monkeypatch.setattr(MultiEloRS, "calc_ratings", fake_calc)

    pool = FakePool({})
    result = games_service.create_game(pool, "-200", {"@new1": 50, "@new2": 40})

    assert result["old_ratings"] == {}
    assert result["new_ratings"] == new_ratings
