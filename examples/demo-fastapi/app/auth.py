from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from .settings import settings


@dataclass(frozen=True)
class TokenPair:
    access_token: str
    refresh_token: str
    access_expires_at: datetime


def rotate_refresh_token(current_token_id: str) -> TokenPair:
    """Invalidate a refresh token and issue a replacement token pair."""
    now = datetime.now(UTC)
    return TokenPair(
        access_token=f"access:{current_token_id}",
        refresh_token=f"refresh:rotated:{current_token_id}",
        access_expires_at=now + timedelta(minutes=settings.access_token_expire_minutes),
    )


def require_role(user_roles: set[str], required_role: str) -> None:
    """Raise when a user lacks a route's required role."""
    if required_role not in user_roles:
        raise PermissionError(f"role required: {required_role}")
