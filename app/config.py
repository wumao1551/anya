"""Application configuration from environment variables."""
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """Settings loaded from environment or .env."""

    database_url: str = "sqlite+aiosqlite:///./study.db"
    glm_api_key: str = ""
    secret_key: str = "change-me-in-production"
    credentials_encryption_key: str = ""

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
        extra = "ignore"


settings = Settings()
