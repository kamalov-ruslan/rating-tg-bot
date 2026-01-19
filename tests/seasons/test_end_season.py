"""Tests for end_season functionality."""

import pytest

import os as _os
import sys as _sys

_sys.path.insert(
    0, _os.path.abspath(_os.path.join(_os.path.dirname(__file__), "../.."))
)

from src.repository import db
from .conftest import seed_ratings, seed_games


class TestEndSeasonDB:
    """Test end_season database function."""

    def test_end_season_first_season(self, migrated_db):
        """First season should be numbered 1."""
        group_id = "test-group-1"
        seed_ratings(migrated_db, group_id, [("@alice", 1500.0), ("@bob", 1400.0)])
        seed_games(migrated_db, group_id, 5)

        season_number, games_count, ratings = db.with_pool(
            migrated_db, db.end_season, group_id
        )

        assert season_number == 1
        assert games_count == 5
        assert len(ratings) == 2
        assert ratings["@alice"] == 1500.0
        assert ratings["@bob"] == 1400.0

    def test_end_season_clears_ratings(self, migrated_db):
        """After end_season, current ratings should be empty."""
        group_id = "test-group-2"
        seed_ratings(migrated_db, group_id, [("@alice", 1500.0)])
        seed_games(migrated_db, group_id, 3)

        db.with_pool(migrated_db, db.end_season, group_id)

        # Current ratings should be empty
        current = db.with_pool(migrated_db, db.get_chat_ratings, group_id)
        assert current == {}

    def test_end_season_saves_results(self, migrated_db):
        """Season results should be retrievable."""
        group_id = "test-group-3"
        seed_ratings(migrated_db, group_id, [("@alice", 1500.0), ("@bob", 1400.0)])
        seed_games(migrated_db, group_id, 10)

        season_number, _, _ = db.with_pool(migrated_db, db.end_season, group_id)

        # Results should be saved
        result = db.with_pool(
            migrated_db, db.get_season_results, group_id, season_number
        )
        assert result is not None
        games_count, ratings = result
        assert games_count == 10
        assert ratings["@alice"] == 1500.0
        assert ratings["@bob"] == 1400.0

    def test_end_season_multiple_seasons(self, migrated_db):
        """Multiple seasons should have sequential numbers."""
        group_id = "test-group-4"

        # First season
        seed_ratings(migrated_db, group_id, [("@alice", 1500.0)])
        seed_games(migrated_db, group_id, 5)
        season1, games1, _ = db.with_pool(migrated_db, db.end_season, group_id)

        # Second season
        seed_ratings(migrated_db, group_id, [("@bob", 1600.0)])
        seed_games(migrated_db, group_id, 8)
        season2, games2, _ = db.with_pool(migrated_db, db.end_season, group_id)

        assert season1 == 1
        assert season2 == 2
        assert games1 == 5
        assert games2 == 8  # Only games after season1

    def test_end_season_no_ratings(self, migrated_db):
        """Should return 0 if no ratings to save."""
        group_id = "test-group-empty"

        season_number, games_count, ratings = db.with_pool(
            migrated_db, db.end_season, group_id
        )

        assert season_number == 0
        assert games_count == 0
        assert ratings == {}

    def test_seasons_are_group_specific(self, migrated_db):
        """Each group should have its own season numbering."""
        group_a = "group-a"
        group_b = "group-b"

        seed_ratings(migrated_db, group_a, [("@alice", 1500.0)])
        seed_games(migrated_db, group_a, 5)

        seed_ratings(migrated_db, group_b, [("@bob", 1600.0)])
        seed_games(migrated_db, group_b, 3)

        season_a, _, _ = db.with_pool(migrated_db, db.end_season, group_a)
        season_b, _, _ = db.with_pool(migrated_db, db.end_season, group_b)

        # Both groups should start with season 1
        assert season_a == 1
        assert season_b == 1

        # Results should be independent
        result_a = db.with_pool(migrated_db, db.get_season_results, group_a, 1)
        result_b = db.with_pool(migrated_db, db.get_season_results, group_b, 1)

        assert result_a is not None
        assert result_b is not None

        games_a, ratings_a = result_a
        games_b, ratings_b = result_b

        assert "@alice" in ratings_a
        assert "@bob" in ratings_b
        assert games_a == 5
        assert games_b == 3
