"""FastAPI application factory."""

import os

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from psycopg2 import pool as pg_pool

from .routes import router


def create_app(db_pool=None) -> FastAPI:
    app = FastAPI(
        title="Terraforming Mars Rating API",
        description="REST API for the Terraforming Mars rating Telegram bot",
        version="1.0.0",
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.state.db_pool = db_pool

    app.include_router(router)

    @app.on_event("startup")
    def _startup():
        if app.state.db_pool is None:
            app.state.db_pool = pg_pool.SimpleConnectionPool(
                minconn=2,
                maxconn=10,
                user=os.environ["DB_USER"],
                password=os.environ["DB_PASSWORD"],
                host=os.environ.get("DB_HOST", "localhost"),
                port=os.environ.get("DB_PORT", "5432"),
                database=os.environ.get("DB_NAME", "postgres"),
            )

    @app.on_event("shutdown")
    def _shutdown():
        if app.state.db_pool is not None:
            app.state.db_pool.closeall()

    return app


app = create_app()
