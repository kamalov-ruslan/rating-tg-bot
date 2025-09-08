import psycopg2.extensions
import psycopg2.extras

# TODO: generate queries
INSERT_GAME = open("src/repository/sql/insert_game.sql", "r").read()
INSERT_SCORES = open("src/repository/sql/insert_scores.sql", "r").read()
INSERT_RATING_CHANGELOG = open("src/repository/sql/insert_rating_changelog.sql", "r").read()
RETRIEVE_CHAT_RATINGS = open("src/repository/sql/retrieve_chat_ratings.sql", "r").read()
RETRIEVE_RATINGS = open("src/repository/sql/retrieve_ratings.sql", "r").read()
UPSERT_RATINGS = open("src/repository/sql/upsert_ratings.sql", "r").read()
RETRIEVE_LAST_GAME = open("src/repository/sql/retrieve_last_game.sql", "r").read()
RETRIEVE_GAME_PARTICIPANTS = open("src/repository/sql/retrieve_game_participants.sql", "r").read()
DELETE_GAME_SCORES = open("src/repository/sql/delete_game_scores.sql", "r").read()
DELETE_GAME = open("src/repository/sql/delete_game.sql", "r").read()
DELETE_LAST_CHANGELOG_FOR_GROUP = open("src/repository/sql/delete_last_changelog_for_group.sql", "r").read()


def save_game_results(
    connection: psycopg2.extensions.connection,
    group_id: str,
    game_id: str,
    scores: dict,
    ratings: dict,
):
    with connection.cursor() as cursor:
        cursor.execute(INSERT_GAME, (group_id, game_id))

        score_rows = [
            (group_id, game_id, user_id, score) for (user_id, score) in scores.items()
        ]
        psycopg2.extras.execute_values(cursor, INSERT_SCORES, score_rows)

        rating_rows = [
            (group_id, user_id, rating) for (user_id, rating) in ratings.items()
        ]
        psycopg2.extras.execute_values(cursor, INSERT_RATING_CHANGELOG, rating_rows)
        psycopg2.extras.execute_values(cursor, UPSERT_RATINGS, rating_rows)

        connection.commit()


def get_chat_ratings(
    connection: psycopg2.extensions.connection, group_id: str
):
    with connection.cursor() as cursor:
        cursor.execute(RETRIEVE_CHAT_RATINGS, (group_id,))
        rows = cursor.fetchall()
        
    return {user_id: rating for (user_id, rating) in rows}


def get_ratings(
    connection: psycopg2.extensions.connection, group_id: str, user_ids: list[str]
):
    with connection.cursor() as cursor:
        ids = [(group_id, user_id) for user_id in user_ids]
        rows = psycopg2.extras.execute_values(cursor, RETRIEVE_RATINGS, ids, fetch=True)
        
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
        cursor.execute(RETRIEVE_LAST_GAME, (group_id,))
        last_game_row = cursor.fetchone()
        if last_game_row is None:
            return {}

        game_id = last_game_row[0]

        # Get participants of the last game
        cursor.execute(RETRIEVE_GAME_PARTICIPANTS, (group_id, game_id))
        participant_rows = cursor.fetchall()
        participant_ids = [row[0] for row in participant_rows]

        if not participant_ids:
            # No participants, just remove the game and return
            cursor.execute(DELETE_GAME_SCORES, (group_id, game_id))
            cursor.execute(DELETE_GAME, (group_id, game_id))
            connection.commit()
            return {}

        # Compute previous ratings for each participant (the 2nd latest value)
        previous_ratings = {}
        for user_id in participant_ids:
            cursor.execute(
                """
                SELECT rating
                FROM rating.ratings_changelog
                WHERE group_id = %s AND user_id = %s
                ORDER BY created_at DESC
                LIMIT 2
                """,
                (group_id, user_id),
            )
            rows = cursor.fetchall()
            if len(rows) >= 2:
                previous_ratings[user_id] = float(rows[1][0])
            else:
                previous_ratings[user_id] = None

        # Update ratings: delete where previous is None, upsert where previous exists
        ids_to_delete = [user_id for (user_id, prev) in previous_ratings.items() if prev is None]
        if ids_to_delete:
            keys = [(group_id, user_id) for user_id in ids_to_delete]
            psycopg2.extras.execute_values(
                cursor,
                "DELETE FROM rating.ratings WHERE (group_id, user_id) IN %s",
                keys,
            )

        upsert_rows = [
            (group_id, user_id, rating)
            for (user_id, rating) in previous_ratings.items()
            if rating is not None
        ]
        if upsert_rows:
            psycopg2.extras.execute_values(cursor, UPSERT_RATINGS, upsert_rows)

        # Remove last game's changelog entries for this group (they are the max created_at batch)
        cursor.execute(DELETE_LAST_CHANGELOG_FOR_GROUP, (group_id, group_id))

        # Remove game scores and the game itself
        cursor.execute(DELETE_GAME_SCORES, (group_id, game_id))
        cursor.execute(DELETE_GAME, (group_id, game_id))

        connection.commit()
        return {user_id: previous_ratings[user_id] for user_id in participant_ids}
