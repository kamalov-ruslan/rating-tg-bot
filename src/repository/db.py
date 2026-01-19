import psycopg2.extensions
import psycopg2.extras


GAMES_SQL = {
    "INSERT_GAME": open("src/repository/sql/games/insert_game.sql", "r").read(),
    "INSERT_SCORES": open("src/repository/sql/games/insert_scores.sql", "r").read(),
    "RETRIEVE_LAST_GAME": open("src/repository/sql/games/retrieve_last_game.sql", "r").read(),
    "RETRIEVE_GAME_PARTICIPANTS": open("src/repository/sql/games/retrieve_game_participants.sql", "r").read(),
    "DELETE_GAME_SCORES": open("src/repository/sql/games/delete_game_scores.sql", "r").read(),
    "DELETE_GAME": open("src/repository/sql/games/delete_game.sql", "r").read(),
}

RATINGS_SQL = {
    "INSERT_RATING_CHANGELOG": open("src/repository/sql/ratings/insert_rating_changelog.sql", "r").read(),
    "RETRIEVE_CHAT_RATINGS": open("src/repository/sql/ratings/retrieve_chat_ratings.sql", "r").read(),
    "RETRIEVE_RATINGS": open("src/repository/sql/ratings/retrieve_ratings.sql", "r").read(),
    "UPSERT_RATINGS": open("src/repository/sql/ratings/upsert_ratings.sql", "r").read(),
    "RETRIEVE_LAST_TWO_RATINGS": open("src/repository/sql/ratings/retrieve_last_two_ratings.sql", "r").read(),
    "DELETE_RATINGS_BY_KEYS": open("src/repository/sql/ratings/delete_ratings_by_keys.sql", "r").read(),
    "DELETE_LAST_CHANGELOG_FOR_GROUP": open("src/repository/sql/ratings/delete_last_changelog_for_group.sql", "r").read(),
}

POLLS_SQL = {
    "INSERT_POLL": open("src/repository/sql/polls/insert_poll.sql", "r").read(),
    "UPSERT_POLL_ANSWER": open("src/repository/sql/polls/upsert_poll_answer.sql", "r").read(),
    "RETRIEVE_ACCEPTED_VOTERS": open("src/repository/sql/polls/retrieve_accepted_voters.sql", "r").read(),
}


def save_game_results(
    connection: psycopg2.extensions.connection,
    group_id: str,
    game_id: str,
    scores: dict,
    ratings: dict,
):
    with connection.cursor() as cursor:
        cursor.execute(GAMES_SQL["INSERT_GAME"], (group_id, game_id))

        score_rows = [
            (group_id, game_id, user_id, score) for (user_id, score) in scores.items()
        ]
        psycopg2.extras.execute_values(cursor, GAMES_SQL["INSERT_SCORES"], score_rows)

        rating_rows = [
            (group_id, user_id, rating) for (user_id, rating) in ratings.items()
        ]
        psycopg2.extras.execute_values(cursor, RATINGS_SQL["INSERT_RATING_CHANGELOG"], rating_rows)
        psycopg2.extras.execute_values(cursor, RATINGS_SQL["UPSERT_RATINGS"], rating_rows)

        connection.commit()


def get_chat_ratings(
    connection: psycopg2.extensions.connection, group_id: str
):
    with connection.cursor() as cursor:
        cursor.execute(RATINGS_SQL["RETRIEVE_CHAT_RATINGS"], (group_id,))
        rows = cursor.fetchall()
        
    return {user_id: rating for (user_id, rating) in rows}


def get_ratings(
    connection: psycopg2.extensions.connection, group_id: str, user_ids: list[str]
):
    with connection.cursor() as cursor:
        ids = [(group_id, user_id) for user_id in user_ids]
        rows = psycopg2.extras.execute_values(cursor, RATINGS_SQL["RETRIEVE_RATINGS"], ids, fetch=True)
        
    return {user_id: rating for (user_id, rating) in rows}


def revert_last_game(
    connection: psycopg2.extensions.connection, group_id: str
):
    """Revert the last game's rating changes for the given group.

    This will:
    - Find the latest game in the group
    - For its participants, set ratings to their previous values (or delete if none)
    - Remove last game's rows from changelog, game_scores, and games
    """
    with connection.cursor() as cursor:
        # Find the last game for this group
        cursor.execute(GAMES_SQL["RETRIEVE_LAST_GAME"], (group_id,))
        last_game_row = cursor.fetchone()
        if last_game_row is None:
            return {}

        game_id = last_game_row[0]

        # Get participants of the last game
        cursor.execute(GAMES_SQL["RETRIEVE_GAME_PARTICIPANTS"], (group_id, game_id))
        participant_rows = cursor.fetchall()
        participant_ids = [row[0] for row in participant_rows]

        if not participant_ids:
            # No participants, just remove the game and return
            cursor.execute(GAMES_SQL["DELETE_GAME_SCORES"], (group_id, game_id))
            cursor.execute(GAMES_SQL["DELETE_GAME"], (group_id, game_id))
            connection.commit()
            return {}

        # Compute previous ratings for each participant (the 2nd latest value)
        previous_ratings = {}
        for user_id in participant_ids:
            cursor.execute(RATINGS_SQL["RETRIEVE_LAST_TWO_RATINGS"], (group_id, user_id))
            rows = cursor.fetchall()
            if len(rows) >= 2:
                previous_ratings[user_id] = float(rows[1][0])
            else:
                previous_ratings[user_id] = None

        # Update ratings: delete where previous is None, upsert where previous exists
        ids_to_delete = [user_id for (user_id, prev) in previous_ratings.items() if prev is None]
        if ids_to_delete:
            keys = [(group_id, user_id) for user_id in ids_to_delete]
            psycopg2.extras.execute_values(cursor, RATINGS_SQL["DELETE_RATINGS_BY_KEYS"], keys)

        upsert_rows = [
            (group_id, user_id, rating)
            for (user_id, rating) in previous_ratings.items()
            if rating is not None
        ]
        if upsert_rows:
            psycopg2.extras.execute_values(cursor, RATINGS_SQL["UPSERT_RATINGS"], upsert_rows)

        # Remove last game's changelog entries for this group (they are the max created_at batch)
        cursor.execute(RATINGS_SQL["DELETE_LAST_CHANGELOG_FOR_GROUP"], (group_id, group_id))

        # Remove game scores and the game itself
        cursor.execute(GAMES_SQL["DELETE_GAME_SCORES"], (group_id, game_id))
        cursor.execute(GAMES_SQL["DELETE_GAME"], (group_id, game_id))

        connection.commit()
        return {user_id: previous_ratings[user_id] for user_id in participant_ids}


def save_poll(
    connection: psycopg2.extensions.connection,
    poll_id: str,
    group_id: str,
    message_id: int,
    question: str,
):
    with connection.cursor() as cursor:
        cursor.execute(POLLS_SQL["INSERT_POLL"], (poll_id, group_id, message_id, question))
        connection.commit()


def upsert_poll_answer(
    connection: psycopg2.extensions.connection,
    poll_id: str,
    user_id: str,
    username: str | None,
    accepted: bool,
):
    with connection.cursor() as cursor:
        cursor.execute(POLLS_SQL["UPSERT_POLL_ANSWER"], (poll_id, user_id, username, accepted))
        connection.commit()


def retrieve_accepted_voters(
    connection: psycopg2.extensions.connection,
    poll_id: str,
):
    with connection.cursor() as cursor:
        cursor.execute(POLLS_SQL["RETRIEVE_ACCEPTED_VOTERS"], (poll_id,))
        rows = cursor.fetchall()
        
    return [nickname for (nickname,) in rows]


def with_pool(pool, operation, *args, **kwargs):
    """Acquire a connection from pool, run operation(connection, ...), and release.

    Example:
        ratings = with_pool(db_pool, get_chat_ratings, chat_id)
    """
    conn = pool.getconn()
    try:
        return operation(conn, *args, **kwargs)
    finally:
        pool.putconn(conn)
