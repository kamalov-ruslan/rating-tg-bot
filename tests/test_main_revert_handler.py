import types
import asyncio

import pytest

import src.main as main


class DummyBot:
    def __init__(self):
        self.messages = []

    async def send_message(self, chat_id, text):
        self.messages.append((chat_id, text))


class DummyUpdate:
    def __init__(self, chat_id):
        self.effective_chat = types.SimpleNamespace(id=chat_id)


class DummyApplication:
    def __init__(self, db_pool):
        self.bot_data = {"db_pool": db_pool}


class DummyContext:
    def __init__(self, bot, db_pool):
        self.bot = bot
        self.args = []
        self.application = DummyApplication(db_pool)


@pytest.mark.asyncio
async def test_revert_handler_no_games(monkeypatch):
    bot = DummyBot()
    update = DummyUpdate(123)

    def fake_revert_last_game(conn, group_id, season_number=None):
        return {}

    def fake_get_latest_season(conn, group_id):
        return None

    class DummyPool:
        def getconn(self):
            return object()

        def putconn(self, conn):
            pass

    context = DummyContext(bot, DummyPool())
    monkeypatch.setattr(main.db, "revert_last_game", fake_revert_last_game)
    monkeypatch.setattr(main.db, "get_latest_season", fake_get_latest_season)

    await main.revert(update, context)

    assert bot.messages
    assert "Нет игр для отката" in bot.messages[0][1]


@pytest.mark.asyncio
async def test_revert_handler_with_result(monkeypatch):
    bot = DummyBot()
    update = DummyUpdate(123)

    def fake_revert_last_game(conn, group_id, season_number=None):
        return {"@a": 1500.0, "@b": None}

    def fake_get_latest_season(conn, group_id):
        return None

    class DummyPool:
        def getconn(self):
            return object()

        def putconn(self, conn):
            pass

    context = DummyContext(bot, DummyPool())
    monkeypatch.setattr(main.db, "revert_last_game", fake_revert_last_game)
    monkeypatch.setattr(main.db, "get_latest_season", fake_get_latest_season)

    await main.revert(update, context)

    assert bot.messages
    text = bot.messages[0][1]
    assert "@a" in text and "1500" in text
    assert "@b" in text and "удален" in text






