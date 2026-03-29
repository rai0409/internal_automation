from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from dotenv import load_dotenv
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_env: str = Field(default="dev", alias="APP_ENV")
    log_level: str = Field(default="INFO", alias="LOG_LEVEL")
    database_url: str = Field(default="sqlite:///./internal_automation.db", alias="DATABASE_URL")

    google_client_secret_path: str = Field(
        default="credentials/client_secret.json",
        alias="GOOGLE_CLIENT_SECRET_PATH",
    )
    google_token_path: str = Field(
        default="credentials/token.json",
        alias="GOOGLE_TOKEN_PATH",
    )

    gmail_user_id: str = Field(default="me", alias="GMAIL_USER_ID")
    gmail_query: str = Field(default="is:unread -category:promotions newer_than:7d", alias="GMAIL_QUERY")
    gcal_calendar_id: str = Field(default="primary", alias="GCAL_CALENDAR_ID")

    anthropic_api_key: str | None = Field(default=None, alias="ANTHROPIC_API_KEY")
    crewai_model: str | None = Field(default=None, alias="CREWAI_MODEL")

    default_timezone: str = Field(default="Asia/Tokyo", alias="DEFAULT_TIMEZONE")
    email_max_candidate_slots: int = Field(default=3, alias="EMAIL_MAX_CANDIDATE_SLOTS")

    @property
    def database_path(self) -> Path:
        if not self.database_url.startswith("sqlite:///"):
            raise ValueError("DATABASE_URL must use sqlite:/// for this MVP")
        raw_path = self.database_url.replace("sqlite:///", "", 1)
        return Path(raw_path).expanduser().resolve()

    @property
    def client_secret_file(self) -> Path:
        return Path(self.google_client_secret_path).expanduser().resolve()

    @property
    def token_file(self) -> Path:
        return Path(self.google_token_path).expanduser().resolve()


def load_environment() -> None:
    load_dotenv(override=False)


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    load_environment()
    return Settings()
