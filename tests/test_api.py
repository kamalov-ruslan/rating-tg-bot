"""Tests for src/api endpoints using FastAPI TestClient."""

import os
import pytest
from fastapi.testclient import TestClient

import src.repository.db as db_mod
import src.services.games as games_mod
from src.api.app import create_app


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

class FakePool:
    def getconn(self):
        return object()

    def putconn(self, conn):
        pass


def make_client(monkeypatch, extra_env=None):
    """Create a TestClient with auth disabled and a fake DB pool."""
    env = {"WEBAPP_AUTH_DISABLED": "true", **(extra_env or {})}
    for k, v in env.items():
        monkeypatch.setenv(k, v)

    app = create_app(db_pool=FakePool())
    return TestClient(app)


# ---------------------------------------------------------------------------
# /health
# ---------------------------------------------------------------------------

def test_health(monkeypatch):
    client = make_client(monkeypatch)
    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.json() == {"status": "ok"}


# ---------------------------------------------------------------------------
# GET /api/chats/{chat_id}/ratings
# ---------------------------------------------------------------------------

def test_get_ratings_empty(monkeypatch):
    monkeypatch.setattr(db_mod, "get_chat_ratings", lambda conn, gid: {})
    client = make_client(monkeypatch)

    resp = client.get("/api/chats/-100/ratings")
    assert resp.status_code == 200
    data = resp.json()
    assert data["chat_id"] == "-100"
    assert data["ratings"] == []


def test_get_ratings_sorted(monkeypatch):
    monkeypatch.setattr(
        db_mod,
        "get_chat_ratings",
        lambda conn, gid: {"@bob": 1450.0, "@alice": 1600.0},
    )
    client = make_client(monkeypatch)

    resp = client.get("/api/chats/-100/ratings")
    assert resp.status_code == 200
    ratings = resp.json()["ratings"]
    assert ratings[0]["user_id"] == "@alice"
    assert ratings[1]["user_id"] == "@bob"


# ---------------------------------------------------------------------------
# GET /api/chats/{chat_id}/games
# ---------------------------------------------------------------------------

def test_get_games_empty(monkeypatch):
    monkeypatch.setattr(db_mod, "get_chat_games", lambda conn, gid, limit=50: [])
    client = make_client(monkeypatch)

    resp = client.get("/api/chats/-100/games")
    assert resp.status_code == 200
    data = resp.json()
    assert data["chat_id"] == "-100"
    assert data["games"] == []


def test_get_games_with_data(monkeypatch):
    from datetime import datetime, timezone

    fake_game = {
        "game_id": "abc-123",
        "created_at": datetime(2024, 1, 1, 12, 0, tzinfo=timezone.utc),
        "participants": [
            {"user_id": "@alice", "score": 42},
            {"user_id": "@bob", "score": 30},
        ],
    }
    monkeypatch.setattr(db_mod, "get_chat_games", lambda conn, gid, limit=50: [fake_game])
    client = make_client(monkeypatch)

    resp = client.get("/api/chats/-100/games")
    assert resp.status_code == 200
    games = resp.json()["games"]
    assert len(games) == 1
    assert games[0]["game_id"] == "abc-123"
    assert len(games[0]["participants"]) == 2


# ---------------------------------------------------------------------------
# POST /api/chats/{chat_id}/games
# ---------------------------------------------------------------------------

def test_create_game_success(monkeypatch):
    monkeypatch.setattr(
        games_mod,
        "create_game",
        lambda pool, chat_id, scores: {
            "game_id": "fake-uuid",
            "old_ratings": {"@alice": 1550.0},
            "new_ratings": {"@alice": 1560.0, "@bob": 1490.0},
        },
    )
    client = make_client(monkeypatch)

    resp = client.post(
        "/api/chats/-100/games",
        json={"scores": {"@alice": 42, "@bob": 30}},
    )
    assert resp.status_code == 201
    data = resp.json()
    assert data["game_id"] == "fake-uuid"
    assert len(data["participants"]) == 2


def test_create_game_empty_scores(monkeypatch):
    client = make_client(monkeypatch)
    resp = client.post("/api/chats/-100/games", json={"scores": {}})
    assert resp.status_code == 422


# ---------------------------------------------------------------------------
# Auth: header required when auth enabled
# ---------------------------------------------------------------------------

def test_auth_required_when_enabled(monkeypatch):
    monkeypatch.setattr(db_mod, "get_chat_ratings", lambda conn, gid: {})
    monkeypatch.setenv("WEBAPP_AUTH_DISABLED", "false")
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "dummy")

    app = create_app(db_pool=FakePool())
    client = TestClient(app, raise_server_exceptions=False)

    resp = client.get("/api/chats/-100/ratings")
    assert resp.status_code == 401
