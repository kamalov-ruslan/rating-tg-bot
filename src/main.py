import math
import logging
import random
import uuid

from psycopg2 import pool
from telegram import Update
from telegram.ext import (
    ApplicationBuilder,
    ContextTypes,
    CommandHandler,
)

from config import load_config
from rating_systems.multielo import MultiEloRS
import repository.db as db

# TODO app context
CONFIG = load_config("config.ini")

RATING_DB_POOL = pool.SimpleConnectionPool(
    minconn=2,
    maxconn=5,
    user=CONFIG.rating_db.user,
    password=CONFIG.rating_db.password,
    host=CONFIG.rating_db.host,
    port=CONFIG.rating_db.port,
    database=CONFIG.rating_db.database,
)


logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s", level=logging.INFO
)


def parse_scores(args: list[str] | None) -> dict:
    """
    expected format:
    @nickname1 score1
    @nickname2 score2

    TODO: resolve nickname change
    """
    if not args:
        return {}
    return {k: float(v) for k, v in zip(args[::2], args[1::2])}


async def score(update: Update, context: ContextTypes.DEFAULT_TYPE):
    # TODO: resolve group id change (chat migration to supergroup) and  user id change

    chat_id = str(update.effective_chat.id)
    scores = parse_scores(context.args)

    game_id = str(uuid.uuid4())
    conn = RATING_DB_POOL.getconn()
    ratings = db.get_ratings(conn, chat_id, scores.keys())
    new_ratings = MultiEloRS().calc_ratings(scores, ratings)
    db.save_game_results(conn, chat_id, game_id, scores, new_ratings)
    RATING_DB_POOL.putconn(conn)

    await context.bot.send_message(
        chat_id=update.effective_chat.id,
        text="\n".join(
            (
                f"{user_id} {math.floor(ratings[user_id]) if user_id in ratings else "?"} -> {math.floor(rating)} ({math.floor(rating) - math.floor(ratings[user_id]) if user_id in ratings else "?"})"
                for (user_id, rating) in new_ratings.items()
            )
        ),
    )


async def rating(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = str(update.effective_chat.id)
    conn = RATING_DB_POOL.getconn()
    ratings = db.get_chat_ratings(conn, chat_id)
    RATING_DB_POOL.putconn(conn)
    ratings_list = [(rating, user_id) for (user_id, rating) in ratings.items()]
    ratings_list.sort(reverse=True)

    await context.bot.send_message(
        chat_id=update.effective_chat.id,
        text="\n".join(
            (f"{user_id} {math.floor(rating)}" for (rating, user_id) in ratings_list)
        ),
    )


async def shuffle(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """
    expected format:
    [mars]
    @nickname1
    @nickname2 
    """
    nicknames = context.args
    
    text = ''
    if 'mars' in nicknames:
        mars_map = random.choice(['Red', 'Green', 'Blue'])
        text += 'Map: ' + mars_map + '\n'
        nicknames.remove('mars')

    random.shuffle(nicknames)
    text += '\n'.join(nicknames)
    await context.bot.send_message(
        chat_id=update.effective_chat.id,
        text=text,
    )


async def revert(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = str(update.effective_chat.id)
    conn = RATING_DB_POOL.getconn()
    try:
        previous = db.revert_last_game(conn, chat_id)
    finally:
        RATING_DB_POOL.putconn(conn)

    if not previous:
        await context.bot.send_message(
            chat_id=update.effective_chat.id,
            text="Нет игр для отката",
        )
        return

    ratings_list = [
        (rating if rating is not None else 0.0, user_id)
        for (user_id, rating) in previous.items()
    ]
    ratings_list.sort(reverse=True)

    await context.bot.send_message(
        chat_id=update.effective_chat.id,
        text="\n".join(
            (
                f"{user_id} {math.floor(rating)}" if rating is not None else f"{user_id} удален"
                for (rating, user_id) in ratings_list
            )
        ),
    )


if __name__ == "__main__":
    application = ApplicationBuilder().token(CONFIG.telegram.token).build()

    rating_handler = CommandHandler("rating", rating)
    score_handler = CommandHandler("score", score)
    shuffle_handler = CommandHandler("shuffle", shuffle)
    revert_handler = CommandHandler("revert", revert)

    application.add_handler(rating_handler)
    application.add_handler(score_handler)
    application.add_handler(shuffle_handler)
    application.add_handler(revert_handler)

    application.run_polling()
