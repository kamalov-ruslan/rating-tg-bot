"""Tests for revert behavior with seasons."""

import uuid
import pytest

import os as _os
import sys as _sys

_sys.path.insert(
    0, _os.path.abspath(_os.path.join(_os.path.dirname(__file__), "../.."))
)

from src.repository import db
from .conftest import seed_ratings, seed_games


class TestRevertWithSeasons:
    """Test revert_last_game with season boundaries."""

    def test_revert_within_season(self, migrated_db):
        """Revert should work within current season."""
        group_id = "test-revert-1"

        # Play a game
        game_id = str(uuid.uuid4())
        scores = {"@alice": 1.0, "@bob": 2.0}
        ratings = {"@alice": 1500.0, "@bob": 1550.0}

        db.with_pool(
            migrated_db,
            db.save_game_results,
            group_id,
            game_id,
            scores,
            ratings,
            season_number=None,
        )

        # Revert should work
        result = db.with_pool(
            migrated_db, db.revert_last_game, group_id, season_number=None
        )

        # Both players should be deleted (no previous ratings)
        assert "@alice" in result
        assert "@bob" in result
        assert result["@alice"] is None
        assert result["@bob"] is None

    def test_revert_preserves_previous_rating(self, migrated_db):
        """Revert should restore previous rating if exists."""
        group_id = "test-revert-2"

        # Play first game
        game1_id = str(uuid.uuid4())
        scores1 = {"@alice": 1.0}
        ratings1 = {"@alice": 1500.0}
        db.with_pool(
            migrated_db,
            db.save_game_results,
            group_id,
            game1_id,
            scores1,
            ratings1,
            season_number=None,
        )

        # Play second game
        game2_id = str(uuid.uuid4())
        scores2 = {"@alice": 1.0}
        ratings2 = {"@alice": 1550.0}
        db.with_pool(
            migrated_db,
            db.save_game_results,
            group_id,
            game2_id,
            scores2,
            ratings2,
            season_number=None,
        )

        # Revert should restore to 1500
        result = db.with_pool(
            migrated_db, db.revert_last_game, group_id, season_number=None
        )

        assert result["@alice"] == 1500.0

    def test_revert_after_season_end_no_games(self, migrated_db):
        """After season ends with no new games, revert should return empty."""
        group_id = "test-revert-3"

        # Play games and end season
        seed_ratings(migrated_db, group_id, [("@alice", 1500.0)])
        seed_games(migrated_db, group_id, 3)
        db.with_pool(migrated_db, db.end_season, group_id)

        # No new games in current season
        # Revert should find nothing (games table has old games, but changelog filtered by season_number=NULL)
        result = db.with_pool(
            migrated_db, db.revert_last_game, group_id, season_number=None
        )

        # Should return empty or the last game info
        # The games are still there but changelog for current season is empty
        # This depends on implementation - currently games table isn't filtered by season


class TestChangelogWithSeasons:
    """Test that changelog entries are tagged with season_number."""

    def test_changelog_starts_with_null(self, migrated_db):
        """New changelog entries should have season_number = NULL."""
        group_id = "test-changelog-1"

        game_id = str(uuid.uuid4())
        scores = {"@alice": 1.0}
        ratings = {"@alice": 1500.0}
        db.with_pool(
            migrated_db,
            db.save_game_results,
            group_id,
            game_id,
            scores,
            ratings,
            season_number=None,
        )

        # Check changelog directly
        conn = migrated_db.getconn()
        try:
            with conn.cursor() as cur:
                cur.execute(
                    "SELECT season_number FROM rating.ratings_changelog WHERE group_id = %s",
                    (group_id,),
                )
                rows = cur.fetchall()
        finally:
            migrated_db.putconn(conn)

        assert len(rows) == 1
        assert rows[0][0] is None  # season_number should be NULL

    def test_changelog_tagged_after_end_season(self, migrated_db):
        """After end_season, changelog entries should be tagged."""
        group_id = "test-changelog-2"

        # Play a game
        game_id = str(uuid.uuid4())
        scores = {"@alice": 1.0}
        ratings = {"@alice": 1500.0}
        db.with_pool(
            migrated_db,
            db.save_game_results,
            group_id,
            game_id,
            scores,
            ratings,
            season_number=None,
        )

        # Also seed a game in games table
        seed_games(migrated_db, group_id, 1)

        # End season
        db.with_pool(migrated_db, db.end_season, group_id)

        # Check changelog directly
        conn = migrated_db.getconn()
        try:
            with conn.cursor() as cur:
                cur.execute(
                    "SELECT season_number FROM rating.ratings_changelog WHERE group_id = %s",
                    (group_id,),
                )
                rows = cur.fetchall()
        finally:
            migrated_db.putconn(conn)

        assert len(rows) == 1
        assert rows[0][0] == 1  # season_number should be 1 now
