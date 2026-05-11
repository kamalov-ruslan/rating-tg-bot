from fastapi import APIRouter, HTTPException, Request, status

from ..repository import db
from ..services import games as games_service
from .auth import InitDataDep
from .schemas import (
    CreateGameParticipant,
    CreateGameRequest,
    CreateGameResponse,
    GameParticipant,
    GameResponse,
    GamesResponse,
    HealthResponse,
    RatingEntry,
    RatingsResponse,
)

router = APIRouter()


def _pool(request: Request):
    pool = request.app.state.db_pool
    if pool is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database pool not available",
        )
    return pool


@router.get("/health", response_model=HealthResponse, tags=["meta"])
def health():
    return HealthResponse(status="ok")


@router.get(
    "/api/chats/{chat_id}/ratings",
    response_model=RatingsResponse,
    tags=["ratings"],
)
def get_ratings(chat_id: str, request: Request, _init_data: InitDataDep):
    pool = _pool(request)
    raw = db.with_pool(pool, db.get_chat_ratings, chat_id)
    ratings = [RatingEntry(user_id=uid, rating=r) for uid, r in raw.items()]
    ratings.sort(key=lambda e: e.rating, reverse=True)
    return RatingsResponse(chat_id=chat_id, ratings=ratings)


@router.get(
    "/api/chats/{chat_id}/games",
    response_model=GamesResponse,
    tags=["games"],
)
def get_games(chat_id: str, request: Request, _init_data: InitDataDep, limit: int = 50):
    pool = _pool(request)
    raw = db.with_pool(pool, db.get_chat_games, chat_id, limit)
    games = [
        GameResponse(
            game_id=g["game_id"],
            created_at=g["created_at"],
            participants=[
                GameParticipant(user_id=p["user_id"], score=p["score"])
                for p in g["participants"]
            ],
        )
        for g in raw
    ]
    return GamesResponse(chat_id=chat_id, games=games)


@router.post(
    "/api/chats/{chat_id}/games",
    response_model=CreateGameResponse,
    status_code=status.HTTP_201_CREATED,
    tags=["games"],
)
def create_game(
    chat_id: str,
    body: CreateGameRequest,
    request: Request,
    _init_data: InitDataDep,
):
    if not body.scores:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="scores must not be empty",
        )

    pool = _pool(request)
    result = games_service.create_game(pool, chat_id, body.scores)

    old_ratings = result["old_ratings"]
    participants = [
        CreateGameParticipant(
            user_id=uid,
            old_rating=old_ratings.get(uid),
            new_rating=new_r,
        )
        for uid, new_r in result["new_ratings"].items()
    ]
    return CreateGameResponse(game_id=result["game_id"], participants=participants)
