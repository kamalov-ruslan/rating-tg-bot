import psycopg2.extensions
import psycopg2.extras


GAMES_SQL = {
    "INSERT_GAME": open("src/repository/sql/games/insert_game.sql", "r").read(),
    "INSERT_SCORES": open("src/repository/sql/games/insert_scores.sql", "r").read(),
    "RETRIEVE_LAST_GAME": open(
        "src/repository/sql/games/retrieve_last_game.sql", "r"
    ).read(),
    "RETRIEVE_GAME_PARTICIPANTS": open(
        "src/repository/sql/games/retrieve_game_participants.sql", "r"
    ).read(),
    "DELETE_GAME_SCORES": open(
        "src/repository/sql/games/delete_game_scores.sql", "r"
    ).read(),
    "DELETE_GAME": open("src/repository/sql/games/delete_game.sql", "r").read(),
    "RETRIEVE_CHAT_GAMES": open(
        "src/repository/sql/games/retrieve_chat_games.sql", "r"
    ).read(),
}

RATINGS_SQL = {
    "INSERT_RATING_CHANGELOG": open(
        "src/repository/sql/ratings/insert_rating_changelog.sql", "r"
    ).read(),
    "RETRIEVE_CHAT_RATINGS": open(
        "src/repository/sql/ratings/retrieve_chat_ratings.sql", "r"
    ).read(),
    "RETRIEVE_RATINGS": open(
        "src/repository/sql/ratings/retrieve_ratings.sql", "r"
    ).read(),
    "UPSERT_RATINGS": open("src/repository/sql/ratings/upsert_ratings.sql", "r").read(),
    "RETRIEVE_LAST_TWO_RATINGS": open(
        "src/repository/sql/ratings/retrieve_last_two_ratings.sql", "r"
    ).read(),
    "DELETE_RATINGS_BY_KEYS": open(
        "src/repository/sql/ratings/delete_ratings_by_keys.sql", "r"
    ).read(),
    "DELETE_LAST_CHANGELOG_FOR_GROUP": open(
        "src/repository/sql/ratings/delete_last_changelog_for_group.sql", "r"
    ).read(),
}

POLLS_SQL = {
    "INSERT_POLL": open("src/repository/sql/polls/insert_poll.sql", "r").read(),
    "UPSERT_POLL_ANSWER": open(
        "src/repository/sql/polls/upsert_poll_answer.sql", "r"
    ).read(),
    "RETRIEVE_ACCEPTED_VOTERS": open(
        "src/repository/sql/polls/retrieve_accepted_voters.sql", "r"
    ).read(),
}

SEASONS_SQL = {
    "INSERT_SEASON": open("src/repository/sql/seasons/insert_season.sql", "r").read(),
    "INSERT_SEASON_RESULTS": open(
        "src/repository/sql/seasons/insert_season_results.sql", "r"
    ).read(),
    "RETRIEVE_LATEST_SEASON": open(
        "src/repository/sql/seasons/retrieve_latest_season.sql", "r"
    ).read(),
    "RETRIEVE_SEASON_RESULTS": open(
        "src/repository/sql/seasons/retrieve_season_results.sql", "r"
    ).read(),
    "RETRIEVE_SEASON_BY_ID": open(
        "src/repository/sql/seasons/retrieve_season_by_id.sql", "r"
    ).read(),
}


def save_game_results(
    connection: psycopg2.extensions.connection,
    group_id: str,
    game_id: str,
    scores: dict,
    ratings: dict,
    season_number: int | None = None,
):
    with connection.cursor() as cursor:
        cursor.execute(GAMES_SQL["INSERT_GAME"], (group_id, game_id))

        score_rows = [
            (group_id, game_id, user_id, score) for (user_id, score) in scores.items()
        ]
        psycopg2.extras.execute_values(cursor, GAMES_SQL["INSERT_SCORES"], score_rows)

        rating_rows = [
            (group_id, user_id, rating, season_number)
            for (user_id, rating) in ratings.items()
        ]
        psycopg2.extras.execute_values(
            cursor, RATINGS_SQL["INSERT_RATING_CHANGELOG"], rating_rows
        )

        upsert_rows = [
            (group_id, user_id, rating) for (user_id, rating) in ratings.items()
        ]
        psycopg2.extras.execute_values(
            cursor, RATINGS_SQL["UPSERT_RATINGS"], upsert_rows
        )

        connection.commit()


def get_chat_ratings(connection: psycopg2.extensions.connection, group_id: str):
    with connection.cursor() as cursor:
        cursor.execute(RATINGS_SQL["RETRIEVE_CHAT_RATINGS"], (group_id,))
        rows = cursor.fetchall()

    return {user_id: rating for (user_id, rating) in rows}


def get_ratings(
    connection: psycopg2.extensions.connection, group_id: str, user_ids: list[str]
):
    with connection.cursor() as cursor:
        ids = [(group_id, user_id) for user_id in user_ids]
        rows = psycopg2.extras.execute_values(
            cursor, RATINGS_SQL["RETRIEVE_RATINGS"], ids, fetch=True
        )

    return {user_id: rating for (user_id, rating) in rows}


def revert_last_game(
    connection: psycopg2.extensions.connection,
    group_id: str,
    season_number: int | None = None,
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

        # Compute previous ratings for each participant (the 2nd latest value within current season)
        previous_ratings = {}
        for user_id in participant_ids:
            cursor.execute(
                RATINGS_SQL["RETRIEVE_LAST_TWO_RATINGS"],
                (group_id, user_id, season_number, season_number),
            )
            rows = cursor.fetchall()
            if len(rows) >= 2:
                previous_ratings[user_id] = float(rows[1][0])
            else:
                previous_ratings[user_id] = None

        # Update ratings: delete where previous is None, upsert where previous exists
        ids_to_delete = [
            user_id for (user_id, prev) in previous_ratings.items() if prev is None
        ]
        if ids_to_delete:
            keys = [(group_id, user_id) for user_id in ids_to_delete]
            psycopg2.extras.execute_values(
                cursor, RATINGS_SQL["DELETE_RATINGS_BY_KEYS"], keys
            )

        upsert_rows = [
            (group_id, user_id, rating)
            for (user_id, rating) in previous_ratings.items()
            if rating is not None
        ]
        if upsert_rows:
            psycopg2.extras.execute_values(
                cursor, RATINGS_SQL["UPSERT_RATINGS"], upsert_rows
            )

        # Remove last game's changelog entries for this group within current season
        cursor.execute(
            RATINGS_SQL["DELETE_LAST_CHANGELOG_FOR_GROUP"],
            (
                group_id,
                season_number,
                season_number,
                group_id,
                season_number,
                season_number,
            ),
        )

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
        cursor.execute(
            POLLS_SQL["INSERT_POLL"], (poll_id, group_id, message_id, question)
        )
        connection.commit()


def upsert_poll_answer(
    connection: psycopg2.extensions.connection,
    poll_id: str,
    user_id: str,
    username: str | None,
    accepted: bool,
):
    with connection.cursor() as cursor:
        cursor.execute(
            POLLS_SQL["UPSERT_POLL_ANSWER"], (poll_id, user_id, username, accepted)
        )
        connection.commit()


def retrieve_accepted_voters(
    connection: psycopg2.extensions.connection,
    poll_id: str,
):
    with connection.cursor() as cursor:
        cursor.execute(POLLS_SQL["RETRIEVE_ACCEPTED_VOTERS"], (poll_id,))
        rows = cursor.fetchall()

    return [nickname for (nickname,) in rows]


def end_season(
    connection: psycopg2.extensions.connection, group_id: str
) -> tuple[int, int, dict]:
    """End the current season for the group.

    Creates a new season record, saves all current ratings as season results,
    marks changelog entries with the new season_number, deletes current ratings,
    and returns the season info.

    Returns:
        (season_number, games_count, ratings_dict) where ratings_dict is {user_id: rating}
    """
    with connection.cursor() as cursor:
        # Get all current ratings for this group
        cursor.execute(RATINGS_SQL["RETRIEVE_CHAT_RATINGS"], (group_id,))
        rating_rows = cursor.fetchall()
        ratings = {user_id: rating for (user_id, rating) in rating_rows}

        if not ratings:
            return (0, 0, {})

        # Get latest season_number (could be None if first season)
        cursor.execute(SEASONS_SQL["RETRIEVE_LATEST_SEASON"], (group_id,))
        latest_season_row = cursor.fetchone()
        new_season_number = (latest_season_row[0] + 1) if latest_season_row else 1

        # Count games played in this season (games created after latest season or all if no seasons)
        if latest_season_row:
            latest_season_created_at = latest_season_row[1]
            cursor.execute(
                "SELECT COUNT(*) FROM rating.games WHERE group_id = %s AND created_at > %s",
                (group_id, latest_season_created_at),
            )
        else:
            cursor.execute(
                "SELECT COUNT(*) FROM rating.games WHERE group_id = %s", (group_id,)
            )
        games_count = cursor.fetchone()[0]

        # Create new season with games count
        cursor.execute(
            SEASONS_SQL["INSERT_SEASON"], (group_id, new_season_number, games_count)
        )

        # Save season results
        result_rows = [
            (group_id, new_season_number, user_id, rating)
            for (user_id, rating) in ratings.items()
        ]
        psycopg2.extras.execute_values(
            cursor, SEASONS_SQL["INSERT_SEASON_RESULTS"], result_rows
        )

        # Mark all changelog entries without season as belonging to the ended season
        # (entries with NULL season_number are from the current unfinished season)
        cursor.execute(
            "UPDATE rating.ratings_changelog SET season_number = %s WHERE group_id = %s AND season_number IS NULL",
            (new_season_number, group_id),
        )

        # Delete current ratings (start fresh)
        cursor.execute("DELETE FROM rating.ratings WHERE group_id = %s", (group_id,))

        connection.commit()
        return (new_season_number, games_count, ratings)


def get_latest_season(connection: psycopg2.extensions.connection, group_id: str):
    """Get the latest season for a group."""
    with connection.cursor() as cursor:
        cursor.execute(SEASONS_SQL["RETRIEVE_LATEST_SEASON"], (group_id,))
        row = cursor.fetchone()
        if row:
            return {"season_number": row[0], "created_at": row[1]}
        return None


def get_last_game_created_at(connection: psycopg2.extensions.connection, group_id: str):
    """Get the created_at timestamp of the last game for a group."""
    with connection.cursor() as cursor:
        cursor.execute(GAMES_SQL["RETRIEVE_LAST_GAME"], (group_id,))
        row = cursor.fetchone()
        if row:
            # Need to get created_at, so fetch it separately
            cursor.execute(
                "SELECT created_at FROM rating.games WHERE group_id = %s AND game_id = %s",
                (group_id, row[0]),
            )
            ts_row = cursor.fetchone()
            return ts_row[0] if ts_row else None
        return None


def get_season_results(
    connection: psycopg2.extensions.connection, group_id: str, season_number: int
) -> tuple[int, dict] | None:
    """Get results for a specific season by number.

    Returns:
        (games_count, {user_id: rating}) or None if season not found
    """
    with connection.cursor() as cursor:
        # Check if season exists for this group
        cursor.execute(SEASONS_SQL["RETRIEVE_SEASON_BY_ID"], (group_id, season_number))
        season_row = cursor.fetchone()
        if not season_row:
            return None

        games_count = season_row[2]  # games_count is 3rd column

        # Get season results
        cursor.execute(
            SEASONS_SQL["RETRIEVE_SEASON_RESULTS"], (group_id, season_number)
        )
        rows = cursor.fetchall()

        return (games_count, {user_id: rating for (user_id, rating) in rows})


def get_chat_games(
    connection: psycopg2.extensions.connection,
    group_id: str,
    limit: int = 50,
) -> list[dict]:
    with connection.cursor() as cursor:
        cursor.execute(GAMES_SQL["RETRIEVE_CHAT_GAMES"], (group_id, limit))
        rows = cursor.fetchall()

    result = []
    for game_id, created_at, participants in rows:
        result.append(
            {
                "game_id": game_id,
                "created_at": created_at,
                "participants": participants or [],
            }
        )
    return result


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
