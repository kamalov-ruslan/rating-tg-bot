import os
import time
import types
import uuid
import asyncio
import subprocess

import pytest
import psycopg2
from psycopg2 import pool as pg_pool

import os as _os
import sys as _sys
_sys.path.insert(0, _os.path.abspath(_os.path.join(_os.path.dirname(__file__), "..")))
import src.main as main


def _docker_available() -> bool:
    try:
        subprocess.check_output(["docker", "--version"])  # nosec - test utility
        return True
    except Exception:
        return False


def _parse_docker_port(output: str) -> int:
    # Examples: "0.0.0.0:49153" or "[::]:49153"
    last = output.strip().split()[-1]
    return int(last.split(":")[-1])


@pytest.fixture(scope="session")
def postgres_container():
    if not _docker_available():
        pytest.skip("Docker is required for this test")

    container_name = f"rating-tg-bot-test-{uuid.uuid4().hex[:8]}"
    env = [
        "-e", "POSTGRES_PASSWORD=postgres",
        "-e", "POSTGRES_USER=postgres",
        "-e", "POSTGRES_DB=postgres",
    ]
    # -P maps container port 5432 to a random host port
    cmd = [
        "docker", "run", "-d", "-P", "--rm", "--name", container_name,
        *env,
        "postgres:16-alpine",
    ]
    container_id = subprocess.check_output(cmd, text=True).strip()  # nosec - test utility

    try:
        # Wait for Postgres to be ready and discover mapped port
        port_out = subprocess.check_output(["docker", "port", container_id, "5432/tcp"], text=True)  # nosec
        host_port = _parse_docker_port(port_out)

        deadline = time.time() + 60
        while time.time() < deadline:
            try:
                conn = psycopg2.connect(
                    user="postgres",
                    password="postgres",
                    host="127.0.0.1",
                    port=host_port,
                    database="postgres",
                )
                conn.close()
                break
            except Exception:
                time.sleep(0.5)
        else:
            raise RuntimeError("Postgres container did not become ready in time")

        yield {"host": "127.0.0.1", "port": host_port, "user": "postgres", "password": "postgres", "database": "postgres"}
    finally:
        try:
            subprocess.check_call(["docker", "rm", "-f", container_id])  # nosec - test utility
        except Exception:
            pass


@pytest.fixture()
def db_pool(postgres_container):
    params = postgres_container
    pool = pg_pool.SimpleConnectionPool(
        minconn=1,
        maxconn=3,
        user=params["user"],
        password=params["password"],
        host=params["host"],
        port=params["port"],
        database=params["database"],
    )
    try:
        yield pool
    finally:
        pool.closeall()


def _run_sql_file(conn, path: str):
    with open(path, "r") as f:
        sql = f.read()
    with conn.cursor() as cur:
        cur.execute(sql)
        conn.commit()


@pytest.fixture()
def migrated_db(db_pool):
    conn = db_pool.getconn()
    try:
        _run_sql_file(conn, "migrations/V01__init.sql")
        _run_sql_file(conn, "migrations/V02__polls.sql")
        yield db_pool
    finally:
        db_pool.putconn(conn)


class DummyBot:
    def __init__(self):
        self.messages = []

    async def send_message(self, chat_id, text):
        self.messages.append((chat_id, text))


class DummyUpdate:
    def __init__(self, chat_id):
        self.effective_chat = types.SimpleNamespace(id=chat_id)


class DummyApplication:
    def __init__(self, db_pool):
        self.bot_data = {"db_pool": db_pool}


class DummyContext:
    def __init__(self, bot, db_pool):
        self.bot = bot
        self.args = []
        self.application = DummyApplication(db_pool)


def _seed_ratings(db_pool, group_id: str, rows: list[tuple[str, float]]):
    conn = db_pool.getconn()
    try:
        with conn.cursor() as cur:
            for user_id, rating in rows:
                cur.execute(
                    "INSERT INTO rating.ratings (group_id, user_id, rating) VALUES (%s, %s, %s)",
                    (group_id, user_id, rating),
                )
        conn.commit()
    finally:
        db_pool.putconn(conn)


@pytest.mark.asyncio
async def test_rating_handler_end_to_end(migrated_db):
    chat_id = str(123456789)
    _seed_ratings(migrated_db, chat_id, [("@alice", 1400.0), ("@bob", 1500.0)])

    bot = DummyBot()
    update = DummyUpdate(chat_id)
    context = DummyContext(bot, migrated_db)

    await main.rating(update, context)

    assert bot.messages, "No message sent by handler"
    text = bot.messages[0][1]
    # Expect ratings sorted descending, both users present
    assert "@bob" in text and "1500" in text
    assert "@alice" in text and "1400" in text
