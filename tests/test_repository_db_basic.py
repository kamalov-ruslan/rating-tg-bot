import types
import psycopg2.extras
import src.repository.db as db


class CursorCapture:
    def __init__(self):
        self.calls = []
        self._ratings = [("@a", 1500.0), ("@b", 1490.0)]

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        return False

    def execute(self, query, params=None):
        self.calls.append(("execute", " ".join(query.split())[:40], params))
        q = " ".join(query.split()).lower()
        if q.startswith("select user_id, rating from rating.ratings where group_id ="):
            self._rows = list(self._ratings)

    def fetchall(self):
        return getattr(self, "_rows", [])


class ConnCapture:
    def cursor(self):
        return CursorCapture()


def fake_execute_values(cursor, query, argslist, fetch=False):
    return []


def test_get_chat_ratings(monkeypatch):
    conn = ConnCapture()
    monkeypatch.setattr(psycopg2.extras, "execute_values", fake_execute_values)

    result = db.get_chat_ratings(conn, "group1")
    assert result == {"@a": 1500.0, "@b": 1490.0}
