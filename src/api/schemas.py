from datetime import datetime
from pydantic import BaseModel


class RatingEntry(BaseModel):
    user_id: str
    rating: float


class RatingsResponse(BaseModel):
    chat_id: str
    ratings: list[RatingEntry]


class GameParticipant(BaseModel):
    user_id: str
    score: float


class GameResponse(BaseModel):
    game_id: str
    created_at: datetime
    participants: list[GameParticipant]


class GamesResponse(BaseModel):
    chat_id: str
    games: list[GameResponse]


class CreateGameRequest(BaseModel):
    scores: dict[str, float]


class CreateGameParticipant(BaseModel):
    user_id: str
    old_rating: float | None
    new_rating: float


class CreateGameResponse(BaseModel):
    game_id: str
    participants: list[CreateGameParticipant]


class HealthResponse(BaseModel):
    status: str
