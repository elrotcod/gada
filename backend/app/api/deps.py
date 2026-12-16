"""API dependencies."""

import secrets

from fastapi import Header, HTTPException, status

from app.config import settings


def require_integration_key(
    x_api_key: str | None = Header(default=None, alias="X-API-Key"),
) -> None:
    """Protect integration endpoints when INTEGRATION_API_KEY is configured.

    Local development leaves the key empty. Any shared/VPS deployment must set
    a long random key, and the future ADI client must send it as X-API-Key.
    """

    if not settings.integration_api_key:
        return
    if not x_api_key or not secrets.compare_digest(
        x_api_key, settings.integration_api_key
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="A valid X-API-Key header is required",
            headers={"WWW-Authenticate": "ApiKey"},
        )
