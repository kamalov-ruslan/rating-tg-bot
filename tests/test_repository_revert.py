import types

import psycopg2.extras

import src.repository.db as db


class FakeCursor:
    def __init__(self):
        self._queries = []
        self._data = {}

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        return False

    def execute(self, query, params=None):
        self._queries.append(("execute", query, params))

        # Simple routing based on query startswith; adjust to our SQL files
        q = " ".join(query.split()).lower()
        if q.startswith("select game_id from rating.games"):
            # Return last game
            self._last_game = ("g1",)
        elif q.startswith("select user_id from rating.game_scores"):
            # Return participants
            self._participants = [("@a",), ("@b",)]
        elif q.startswith("select rating from rating.ratings_changelog"):
            # Simulate two rows: latest and previous
            # Now takes 4 params: (group_id, user_id, season_number, season_number)
            group_id, user_id, season_num1, season_num2 = params
            if user_id == "@a":
                self._last_two = [(1550.0,), (1500.0,)]
            else:
                self._last_two = [(1490.0,), (1500.0,)]

    def fetchone(self):
        if hasattr(self, "_last_game"):
            return self._last_game
        return None

    def fetchall(self):
        # Prefer returning last ratings rows if present
        if hasattr(self, "_last_two"):
            rows = self._last_two
            del self._last_two
            return rows
        if hasattr(self, "_participants"):
            rows = self._participants
            del self._participants
            return rows
        return []


class FakeConnection:
    def __init__(self):
        self.cursor_calls = []

    def cursor(self):
        self.cursor_calls.append("cursor")
        return FakeCursor()

    def commit(self):
        self.committed = True


def test_revert_last_game_happy_path(monkeypatch):
    conn = FakeConnection()

    # Replace execute_values used for DELETE/UPSERT with no-op
    def fake_execute_values(cursor, query, argslist, fetch=False):
        return []

    monkeypatch.setattr(psycopg2.extras, "execute_values", fake_execute_values)

    result = db.revert_last_game(conn, "group1", season_number=None)

    # Should return previous ratings mapping for participants
    assert set(result.keys()) == {"@a", "@b"}
    assert result["@a"] == 1500.0
    assert result["@b"] == 1500.0
