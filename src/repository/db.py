import psycopg2.extensions
import psycopg2.extras

# TODO: generate queries
INSERT_GAME = open("src/repository/sql/insert_game.sql", "r").read()
INSERT_SCORES = open("src/repository/sql/insert_scores.sql", "r").read()
INSERT_RATING_CHANGELOG = open("src/repository/sql/insert_rating_changelog.sql", "r").read()
RETRIEVE_CHAT_RATINGS = open("src/repository/sql/retrieve_chat_ratings.sql", "r").read()
RETRIEVE_RATINGS = open("src/repository/sql/retrieve_ratings.sql", "r").read()
UPSERT_RATINGS = open("src/repository/sql/upsert_ratings.sql", "r").read()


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
