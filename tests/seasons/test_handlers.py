"""Tests for season-related command handlers."""

import math
import types
import pytest

import os as _os
import sys as _sys

_sys.path.insert(
    0, _os.path.abspath(_os.path.join(_os.path.dirname(__file__), "../.."))
)

import src.main as main
from .conftest import seed_ratings, seed_games


class DummyBot:
    def __init__(self):
        self.messages = []

    async def send_message(self, chat_id, text):
        self.messages.append((chat_id, text))


class DummyUser:
    def __init__(self, user_id, username=None):
        self.id = user_id
        self.username = username


class DummyUpdate:
    def __init__(self, chat_id, user_id=None, username=None):
        self.effective_chat = types.SimpleNamespace(id=chat_id)
        self.effective_user = DummyUser(user_id, username) if user_id else None


class DummyApplication:
    def __init__(self, db_pool, admin_usernames=None):
        self.bot_data = {
            "db_pool": db_pool,
            "admin_usernames": admin_usernames or [],
        }


class DummyContext:
    def __init__(self, bot, db_pool, args=None, admin_usernames=None):
        self.bot = bot
        self.args = args or []
        self.application = DummyApplication(db_pool, admin_usernames)


class TestEndSeasonHandler:
    """Test end_season command handler."""

    @pytest.mark.asyncio
    async def test_end_season_non_admin(self, migrated_db):
        """Non-admin should not be able to end season."""
        chat_id = 123456789
        user_id = 111

        bot = DummyBot()
        update = DummyUpdate(chat_id, user_id, username="someuser")
        context = DummyContext(bot, migrated_db, admin_usernames=["otheradmin"])  # Different admin

        await main.end_season(update, context)

        assert len(bot.messages) == 1
        assert "Только админ" in bot.messages[0][1]

    @pytest.mark.asyncio
    async def test_end_season_admin(self, migrated_db):
        """Admin should be able to end season."""
        chat_id = 123456789
        user_id = 111
        group_id = str(chat_id)

        seed_ratings(migrated_db, group_id, [("@alice", 1500.0), ("@bob", 1400.0)])
        seed_games(migrated_db, group_id, 5)

        bot = DummyBot()
        update = DummyUpdate(chat_id, user_id, username="testadmin")
        context = DummyContext(bot, migrated_db, admin_usernames=["testadmin"])

        await main.end_season(update, context)

        assert len(bot.messages) == 1
        text = bot.messages[0][1]
        assert "Сезон #1 завершён" in text
        assert "Игр сыграно: 5" in text
        assert "@alice" in text
        assert "@bob" in text

    @pytest.mark.asyncio
    async def test_end_season_no_ratings(self, migrated_db):
        """Should handle case with no ratings."""
        chat_id = 999999999
        user_id = 111

        bot = DummyBot()
        update = DummyUpdate(chat_id, user_id, username="testadmin")
        context = DummyContext(bot, migrated_db, admin_usernames=["testadmin"])

        await main.end_season(update, context)

        assert len(bot.messages) == 1
        assert "Нет рейтингов" in bot.messages[0][1]


class TestSeasonHandler:
    """Test season command handler."""

    @pytest.mark.asyncio
    async def test_season_no_seasons(self, migrated_db):
        """Should handle case with no seasons."""
        chat_id = 888888888

        bot = DummyBot()
        update = DummyUpdate(chat_id)
        context = DummyContext(bot, migrated_db, args=[])

        await main.season(update, context)

        assert len(bot.messages) == 1
        assert "Нет завершённых сезонов" in bot.messages[0][1]

    @pytest.mark.asyncio
    async def test_season_latest(self, migrated_db):
        """Should show latest season when no args."""
        chat_id = 777777777
        group_id = str(chat_id)
        user_id = 111

        seed_ratings(migrated_db, group_id, [("@alice", 1500.0)])
        seed_games(migrated_db, group_id, 3)

        # End season as admin
        bot_admin = DummyBot()
        update_admin = DummyUpdate(chat_id, user_id, username="testadmin")
        context_admin = DummyContext(bot_admin, migrated_db, admin_usernames=["testadmin"])
        await main.end_season(update_admin, context_admin)

        # Query season
        bot = DummyBot()
        update = DummyUpdate(chat_id)
        context = DummyContext(bot, migrated_db, args=[])

        await main.season(update, context)

        assert len(bot.messages) == 1
        text = bot.messages[0][1]
        assert "Сезон #1" in text
        assert "Игр сыграно: 3" in text
        assert "@alice" in text

    @pytest.mark.asyncio
    async def test_season_by_number(self, migrated_db):
        """Should show specific season by number."""
        chat_id = 666666666
        group_id = str(chat_id)
        user_id = 111

        # Create season 1
        seed_ratings(migrated_db, group_id, [("@alice", 1500.0)])
        seed_games(migrated_db, group_id, 2)
        bot1 = DummyBot()
        update1 = DummyUpdate(chat_id, user_id, username="testadmin")
        context1 = DummyContext(bot1, migrated_db, admin_usernames=["testadmin"])
        await main.end_season(update1, context1)

        # Create season 2
        seed_ratings(migrated_db, group_id, [("@bob", 1600.0)])
        seed_games(migrated_db, group_id, 4)
        bot2 = DummyBot()
        update2 = DummyUpdate(chat_id, user_id, username="testadmin")
        context2 = DummyContext(bot2, migrated_db, admin_usernames=["testadmin"])
        await main.end_season(update2, context2)

        # Query season 1 specifically
        bot = DummyBot()
        update = DummyUpdate(chat_id)
        context = DummyContext(bot, migrated_db, args=["1"])

        await main.season(update, context)

        assert len(bot.messages) == 1
        text = bot.messages[0][1]
        assert "Сезон #1" in text
        assert "@alice" in text
        assert "@bob" not in text

    @pytest.mark.asyncio
    async def test_season_not_found(self, migrated_db):
        """Should handle nonexistent season number."""
        chat_id = 555555555

        bot = DummyBot()
        update = DummyUpdate(chat_id)
        context = DummyContext(bot, migrated_db, args=["999"])

        await main.season(update, context)

        assert len(bot.messages) == 1
        assert "не найден" in bot.messages[0][1]

    @pytest.mark.asyncio
    async def test_season_invalid_arg(self, migrated_db):
        """Should handle invalid season number."""
        chat_id = 444444444

        bot = DummyBot()
        update = DummyUpdate(chat_id)
        context = DummyContext(bot, migrated_db, args=["abc"])

        await main.season(update, context)

        assert len(bot.messages) == 1
        assert "Укажите номер" in bot.messages[0][1]
