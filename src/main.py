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
    PollAnswerHandler,
)

from .config import load_config
from . import constants
from .rating_systems.multielo import MultiEloRS
from .repository import db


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


def build_poll_question(args: list[str] | None) -> str:
    if not args:
        return constants.DEFAULT_POLL_QUESTION
    custom = " ".join(args).strip()
    return custom if custom else constants.DEFAULT_POLL_QUESTION


async def score(update: Update, context: ContextTypes.DEFAULT_TYPE):
    # TODO: resolve group id change (chat migration to supergroup) and  user id change

    chat_id = str(update.effective_chat.id)
    scores = parse_scores(context.args)

    game_id = str(uuid.uuid4())
    db_pool = context.application.bot_data.get('db_pool')
    ratings = db.with_pool(db_pool, db.get_ratings, chat_id, scores.keys())
    new_ratings = MultiEloRS().calc_ratings(scores, ratings)
    db.with_pool(db_pool, db.save_game_results, chat_id, game_id, scores, new_ratings)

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
    db_pool = context.application.bot_data.get('db_pool')
    ratings = db.with_pool(db_pool, db.get_chat_ratings, chat_id)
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
    reply = update.effective_message.reply_to_message
    use_mars = 'mars' in (context.args or [])

    # If reply to a poll message, take users who accepted poll from DB
    if reply and getattr(reply, 'poll', None):
        poll_id = reply.poll.id
        db_pool = context.application.bot_data.get('db_pool')
        selected = db.with_pool(db_pool, db.retrieve_accepted_voters, poll_id)
    else:
        # Fallback to manual args list
        selected = list(context.args or [])
        if 'mars' in selected:
            selected.remove('mars')

    text = ''
    if use_mars:
        mars_map = random.choice(constants.MARS_MAPS)
        text += 'Map: ' + mars_map + '\n'

    random.shuffle(selected)
    text += '\n'.join(selected)
    await context.bot.send_message(
        chat_id=update.effective_chat.id,
        text=text,
    )


async def poll(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = update.effective_chat.id
    question = build_poll_question(context.args)
    options = constants.POLL_OPTIONS

    message = await context.bot.send_poll(
        chat_id=chat_id,
        question=question,
        options=options,
        is_anonymous=False,
        allows_multiple_answers=False,
    )

    db_pool = context.application.bot_data.get('db_pool')
    db.with_pool(db_pool, db.save_poll, message.poll.id, str(chat_id), message.message_id, question)


async def on_poll_answer(update: Update, context: ContextTypes.DEFAULT_TYPE):
    pa = update.poll_answer
    if not pa:
        return
    poll_id = pa.poll_id
    user = pa.user
    option_ids = set(pa.option_ids or [])

    nickname = f"@{user.username}" if user and user.username else None
    is_accepted = constants.ACCEPT_OPTION_INDEX in option_ids

    db_pool = context.application.bot_data.get('db_pool')
    db.with_pool(db_pool, db.upsert_poll_answer, poll_id, str(user.id), nickname, is_accepted)


async def revert(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = str(update.effective_chat.id)
    db_pool = context.application.bot_data.get('db_pool')
    previous = db.with_pool(db_pool, db.revert_last_game, chat_id)

    if not previous:
        await context.bot.send_message(
            chat_id=update.effective_chat.id,
            text="Нет игр для отката",
        )
        return

    # Sort: numeric ratings descending first, then None (deleted) last
    ratings_items = list(previous.items())  # (user_id, rating|None)
    ratings_items.sort(key=lambda item: (item[1] is None, -item[1] if item[1] is not None else 0))

    await context.bot.send_message(
        chat_id=update.effective_chat.id,
        text="\n".join(
            (
                f"{user_id} {math.floor(rating)}" if rating is not None else f"{user_id} удален"
                for (user_id, rating) in ratings_items
            )
        ),
    )


if __name__ == "__main__":
    config = load_config("config.ini")
    db_pool = pool.SimpleConnectionPool(
        minconn=2,
        maxconn=5,
        user=config.rating_db.user,
        password=config.rating_db.password,
        host=config.rating_db.host,
        port=config.rating_db.port,
        database=config.rating_db.database,
    )

    application = ApplicationBuilder().token(config.telegram.token).build()
    application.bot_data['db_pool'] = db_pool

    rating_handler = CommandHandler("rating", rating)
    score_handler = CommandHandler("score", score)
    shuffle_handler = CommandHandler("shuffle", shuffle)
    revert_handler = CommandHandler("revert", revert)
    poll_handler = CommandHandler("poll", poll)
    poll_answer_handler = PollAnswerHandler(on_poll_answer)

    application.add_handler(rating_handler)
    application.add_handler(score_handler)
    application.add_handler(shuffle_handler)
    application.add_handler(revert_handler)
    application.add_handler(poll_handler)
    application.add_handler(poll_answer_handler)

    application.run_polling()
