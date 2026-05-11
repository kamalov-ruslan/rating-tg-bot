"""Telegram WebApp initData validation.

Reference: https://core.telegram.org/bots/webapps#validating-data-received-via-the-mini-app

Set WEBAPP_AUTH_DISABLED=true to skip validation (local development only).
"""

import hashlib
import hmac
import os
import urllib.parse
from typing import Annotated

from fastapi import Depends, Header, HTTPException, status


def _check_telegram_init_data(init_data: str, bot_token: str) -> dict:
    """Validate Telegram WebApp initData and return parsed fields.

    Raises ValueError if the data is invalid or tampered.
    """
    parsed = dict(urllib.parse.parse_qsl(init_data, keep_blank_values=True))
    received_hash = parsed.pop("hash", None)
    if not received_hash:
        raise ValueError("Missing hash in initData")

    data_check_string = "\n".join(
        f"{k}={v}" for k, v in sorted(parsed.items())
    )

    secret_key = hmac.new(
        b"WebAppData", bot_token.encode(), hashlib.sha256
    ).digest()
    expected_hash = hmac.new(
        secret_key, data_check_string.encode(), hashlib.sha256
    ).hexdigest()

    if not hmac.compare_digest(expected_hash, received_hash):
        raise ValueError("initData hash mismatch — data tampered")

    return parsed


def get_bot_token() -> str:
    token = os.environ.get("TELEGRAM_BOT_TOKEN", "")
    if not token:
        raise RuntimeError("TELEGRAM_BOT_TOKEN environment variable is not set")
    return token


def verify_init_data(
    x_init_data: Annotated[str | None, Header()] = None,
) -> dict:
    """FastAPI dependency: validate Telegram WebApp initData.

    In development (WEBAPP_AUTH_DISABLED=true) returns a mock user dict.
    """
    if os.environ.get("WEBAPP_AUTH_DISABLED", "").lower() == "true":
        return {"user": {"id": 0, "username": "dev_user"}, "chat": {"id": 0}}

    if not x_init_data:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing X-Init-Data header",
        )

    try:
        bot_token = get_bot_token()
        return _check_telegram_init_data(x_init_data, bot_token)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=str(exc),
        ) from exc


InitDataDep = Annotated[dict, Depends(verify_init_data)]
