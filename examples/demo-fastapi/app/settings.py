from pydantic import BaseModel


class Settings(BaseModel):
    """Authentication configuration for the demo service."""

    access_token_expire_minutes: int = 15
    refresh_token_expire_days: int = 30


settings = Settings()
