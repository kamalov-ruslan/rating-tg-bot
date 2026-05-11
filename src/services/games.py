import uuid

from ..rating_systems.multielo import MultiEloRS
from ..repository import db


def create_game(db_pool, chat_id: str, scores: dict) -> dict:
    """Create a game, compute new ratings, persist everything.

    Args:
        db_pool: psycopg2 connection pool
        chat_id: Telegram chat/group id (string)
        scores: {user_id: score_value} e.g. {"@alice": 42, "@bob": 35}

    Returns:
        {
            "game_id": str,
            "old_ratings": {user_id: float},
            "new_ratings": {user_id: float},
        }
    """
    game_id = str(uuid.uuid4())
    old_ratings = db.with_pool(db_pool, db.get_ratings, chat_id, scores.keys())
    new_ratings = MultiEloRS().calc_ratings(scores, old_ratings)

    db.with_pool(
        db_pool,
        db.save_game_results,
        chat_id,
        game_id,
        scores,
        new_ratings,
        season_number=None,
    )

    return {
        "game_id": game_id,
        "old_ratings": old_ratings,
        "new_ratings": new_ratings,
    }
