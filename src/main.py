import math
import logging
import os
import random

from psycopg2 import pool
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup, WebAppInfo
from telegram.ext import (
    ApplicationBuilder,
    ContextTypes,
    CommandHandler,
    PollAnswerHandler,
)

from .config import load_config
from . import constants
from .repository import db
from .services import games as games_service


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

    db_pool = context.application.bot_data.get("db_pool")
    result = games_service.create_game(db_pool, chat_id, scores)

    old_ratings = result["old_ratings"]
    new_ratings = result["new_ratings"]

    await context.bot.send_message(
        chat_id=update.effective_chat.id,
        text="\n".join(
            (
                f"{user_id} {math.floor(old_ratings[user_id]) if user_id in old_ratings else '?'} -> {math.floor(rating)} ({math.floor(rating) - math.floor(old_ratings[user_id]) if user_id in old_ratings else '?'})"
                for (user_id, rating) in new_ratings.items()
            )
        ),
    )


async def rating(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = str(update.effective_chat.id)
    db_pool = context.application.bot_data.get("db_pool")
    ratings = db.with_pool(db_pool, db.get_chat_ratings, chat_id)
    ratings_list = [(rating, user_id) for (user_id, rating) in ratings.items()]

    if len(ratings_list) == 0:
        await context.bot.send_message(
            chat_id=update.effective_chat.id,
            text="Нет актуальных рейтингов",
        )
        return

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
    use_mars = "mars" in (context.args or [])

    # If reply to a poll message, take users who accepted poll from DB
    if reply and getattr(reply, "poll", None):
        poll_id = reply.poll.id
        db_pool = context.application.bot_data.get("db_pool")
        selected = db.with_pool(db_pool, db.retrieve_accepted_voters, poll_id)
    else:
        # Fallback to manual args list
        selected = list(context.args or [])
        if "mars" in selected:
            selected.remove("mars")

    text = ""
    if use_mars:
        mars_map = random.choice(constants.MARS_MAPS)
        text += "Map: " + mars_map + "\n"

    random.shuffle(selected)
    text += "\n".join(selected)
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

    db_pool = context.application.bot_data.get("db_pool")
    db.with_pool(
        db_pool,
        db.save_poll,
        message.poll.id,
        str(chat_id),
        message.message_id,
        question,
    )


async def on_poll_answer(update: Update, context: ContextTypes.DEFAULT_TYPE):
    pa = update.poll_answer
    if not pa:
        return
    poll_id = pa.poll_id
    user = pa.user
    option_ids = set(pa.option_ids or [])

    nickname = f"@{user.username}" if user and user.username else None
    is_accepted = constants.ACCEPT_OPTION_INDEX in option_ids

    db_pool = context.application.bot_data.get("db_pool")
    db.with_pool(
        db_pool, db.upsert_poll_answer, poll_id, str(user.id), nickname, is_accepted
    )


async def revert(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = str(update.effective_chat.id)
    db_pool = context.application.bot_data.get("db_pool")

    # Check if revert would cross season boundary
    latest_season = db.with_pool(db_pool, db.get_latest_season, chat_id)

    if latest_season:
        last_game_ts = db.with_pool(db_pool, db.get_last_game_created_at, chat_id)
        if last_game_ts is None or last_game_ts < latest_season["created_at"]:
            await context.bot.send_message(
                chat_id=update.effective_chat.id,
                text="Нельзя откатить игру через границу сезона",
            )
            return

    # Current season changelog entries have season_number = NULL
    previous = db.with_pool(db_pool, db.revert_last_game, chat_id, season_number=None)

    if not previous:
        await context.bot.send_message(
            chat_id=update.effective_chat.id,
            text="Нет игр для отката",
        )
        return

    # Sort: numeric ratings descending first, then None (deleted) last
    ratings_items = list(previous.items())  # (user_id, rating|None)
    ratings_items.sort(
        key=lambda item: (item[1] is None, -item[1] if item[1] is not None else 0)
    )

    await context.bot.send_message(
        chat_id=update.effective_chat.id,
        text="\n".join(
            (
                (
                    f"{user_id} {math.floor(rating)}"
                    if rating is not None
                    else f"{user_id} удален"
                )
                for (user_id, rating) in ratings_items
            )
        ),
    )


async def is_user_admin(update: Update, context: ContextTypes.DEFAULT_TYPE) -> bool:
    """Check if user is admin (either in config by username or chat admin)."""
    user = update.effective_user
    user_id = user.id
    username = user.username.lower() if user.username else None
    
    # Check config admin_usernames
    config_admin_usernames = context.application.bot_data.get("admin_usernames", [])
    if username and username in config_admin_usernames:
        return True
    
    # Check if user is chat admin/owner
    chat_id = update.effective_chat.id
    try:
        chat_admins = await context.bot.get_chat_administrators(chat_id)
        admin_user_ids = [admin.user.id for admin in chat_admins]
        return user_id in admin_user_ids
    except Exception:
        # If we can't get admins (e.g., private chat), fall back to config only
        return False


async def end_season(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """End current season (admin only). Saves ratings and starts fresh."""
    if not await is_user_admin(update, context):
        await context.bot.send_message(
            chat_id=update.effective_chat.id,
            text="Только админ может завершить сезон",
        )
        return

    chat_id = str(update.effective_chat.id)
    db_pool = context.application.bot_data.get("db_pool")

    season_number, games_count, ratings = db.with_pool(db_pool, db.end_season, chat_id)

    if not ratings:
        await context.bot.send_message(
            chat_id=update.effective_chat.id,
            text="Нет рейтингов для сохранения",
        )
        return

    # Sort ratings descending
    ratings_list = [(rating, uid) for (uid, rating) in ratings.items()]
    ratings_list.sort(reverse=True)

    await context.bot.send_message(
        chat_id=update.effective_chat.id,
        text=f"🏆 Сезон #{season_number} завершён!\nИгр сыграно: {games_count}\n\nИтоговые результаты:\n"
        + "\n".join(
            f"{i+1}. {uid} — {math.floor(rating)}"
            for i, (rating, uid) in enumerate(ratings_list)
        ),
    )


async def season(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Show results for a specific season by number. Usage: /season <number>"""
    chat_id = str(update.effective_chat.id)
    db_pool = context.application.bot_data.get("db_pool")

    if not context.args:
        # Show latest season info
        latest = db.with_pool(db_pool, db.get_latest_season, chat_id)
        if not latest:
            await context.bot.send_message(
                chat_id=update.effective_chat.id,
                text="Нет завершённых сезонов",
            )
            return
        season_number = latest["season_number"]
    else:
        try:
            season_number = int(context.args[0])
        except ValueError:
            await context.bot.send_message(
                chat_id=update.effective_chat.id,
                text="Укажите номер сезона: /season <номер>",
            )
            return

    result = db.with_pool(db_pool, db.get_season_results, chat_id, season_number)

    if result is None:
        await context.bot.send_message(
            chat_id=update.effective_chat.id,
            text=f"Сезон #{season_number} не найден",
        )
        return

    games_count, ratings = result

    if not ratings:
        await context.bot.send_message(
            chat_id=update.effective_chat.id,
            text=f"Сезон #{season_number} пуст",
        )
        return

    # Sort ratings descending
    ratings_list = [(rating, uid) for (uid, rating) in ratings.items()]
    ratings_list.sort(reverse=True)

    await context.bot.send_message(
        chat_id=update.effective_chat.id,
        text=f"🏆 Сезон #{season_number}\nИгр сыграно: {games_count}\n\n"
        + "\n".join(
            f"{i+1}. {uid} — {math.floor(rating)}"
            for i, (rating, uid) in enumerate(ratings_list)
        ),
    )


async def app_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Send a Web App button that opens the rating mini-app."""
    webapp_url = context.application.bot_data.get("webapp_url", "")
    if not webapp_url:
        await context.bot.send_message(
            chat_id=update.effective_chat.id,
            text="Web App не настроен. Установите WEBAPP_URL.",
        )
        return

    chat_id = update.effective_chat.id
    url = f"{webapp_url}?chat_id={chat_id}"

    keyboard = InlineKeyboardMarkup(
        [[InlineKeyboardButton("Открыть рейтинг 🏆", web_app=WebAppInfo(url=url))]]
    )
    await context.bot.send_message(
        chat_id=chat_id,
        text="Нажмите кнопку, чтобы открыть Web App:",
        reply_markup=keyboard,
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
    application.bot_data["db_pool"] = db_pool
    application.bot_data["admin_usernames"] = config.telegram.admin_usernames
    application.bot_data["webapp_url"] = os.environ.get("WEBAPP_URL", "")

    application.add_handler(CommandHandler("rating", rating))
    application.add_handler(CommandHandler("score", score))
    application.add_handler(CommandHandler("shuffle", shuffle))
    application.add_handler(CommandHandler("revert", revert))
    application.add_handler(CommandHandler("poll", poll))
    application.add_handler(PollAnswerHandler(on_poll_answer))
    application.add_handler(CommandHandler("end_season", end_season))
    application.add_handler(CommandHandler("season", season))
    application.add_handler(CommandHandler("app", app_command))

    application.run_polling()
