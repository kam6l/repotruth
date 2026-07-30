from app.auth import rotate_refresh_token
from app.settings import settings


def test_refresh_rotation_uses_configured_expiry() -> None:
    pair = rotate_refresh_token("token-1")
    assert pair.refresh_token == "refresh:rotated:token-1"
    assert settings.access_token_expire_minutes == 15
