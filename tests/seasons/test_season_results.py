"""Tests for season results retrieval."""

import pytest

import os as _os
import sys as _sys

_sys.path.insert(
    0, _os.path.abspath(_os.path.join(_os.path.dirname(__file__), "../.."))
)

from src.repository import db
from .conftest import seed_ratings, seed_games


class TestGetSeasonResults:
    """Test get_season_results database function."""

    def test_get_nonexistent_season(self, migrated_db):
        """Should return None for nonexistent season."""
        group_id = "test-group-1"

        result = db.with_pool(migrated_db, db.get_season_results, group_id, 999)

        assert result is None

    def test_get_existing_season(self, migrated_db):
        """Should return results for existing season."""
        group_id = "test-group-2"
        seed_ratings(migrated_db, group_id, [("@alice", 1500.0), ("@bob", 1400.0)])
        seed_games(migrated_db, group_id, 7)

        db.with_pool(migrated_db, db.end_season, group_id)

        result = db.with_pool(migrated_db, db.get_season_results, group_id, 1)

        assert result is not None
        games_count, ratings = result
        assert games_count == 7
        assert len(ratings) == 2
        assert ratings["@alice"] == 1500.0
        assert ratings["@bob"] == 1400.0

    def test_get_season_wrong_group(self, migrated_db):
        """Should not return results for wrong group."""
        group_a = "group-a"
        group_b = "group-b"

        seed_ratings(migrated_db, group_a, [("@alice", 1500.0)])
        seed_games(migrated_db, group_a, 3)
        db.with_pool(migrated_db, db.end_season, group_a)

        # Group B never had a season
        result = db.with_pool(migrated_db, db.get_season_results, group_b, 1)

        assert result is None


class TestGetLatestSeason:
    """Test get_latest_season database function."""

    def test_no_seasons(self, migrated_db):
        """Should return None if no seasons."""
        group_id = "test-group-no-seasons"

        result = db.with_pool(migrated_db, db.get_latest_season, group_id)

        assert result is None

    def test_one_season(self, migrated_db):
        """Should return the only season."""
        group_id = "test-group-one"
        seed_ratings(migrated_db, group_id, [("@alice", 1500.0)])
        seed_games(migrated_db, group_id, 3)
        db.with_pool(migrated_db, db.end_season, group_id)

        result = db.with_pool(migrated_db, db.get_latest_season, group_id)

        assert result is not None
        assert result["season_number"] == 1
        assert "created_at" in result

    def test_multiple_seasons(self, migrated_db):
        """Should return the latest season."""
        group_id = "test-group-multi"

        # Create 3 seasons
        for i in range(3):
            seed_ratings(migrated_db, group_id, [("@alice", 1500.0 + i * 100)])
            seed_games(migrated_db, group_id, i + 1)
            db.with_pool(migrated_db, db.end_season, group_id)

        result = db.with_pool(migrated_db, db.get_latest_season, group_id)

        assert result is not None
        assert result["season_number"] == 3
