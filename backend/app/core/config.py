from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy import URL


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")
    app_name: str = "Statement Analyser"
    environment: Literal["development", "test", "production"] = "development"
    database_url_override: str | None = Field(default=None, validation_alias="DATABASE_URL")
    postgres_host: str = "db"
    postgres_port: int = 5432
    postgres_db: str = "statement"
    postgres_user: str = "statement"
    postgres_password: SecretStr = SecretStr("statement")
    secret_key: SecretStr = Field(min_length=32)
    max_upload_mb: int = Field(default=10, ge=1, le=100)
    access_token_minutes: int = Field(default=15, ge=5)
    refresh_token_days: int = Field(default=7, ge=1)
    timezone: str = "Africa/Johannesburg"
    log_level: str = "INFO"
    model_dir: Path = Path("/data/models")
    report_dir: Path = Path("/data/reports")
    allowed_origins: list[str] = ["http://localhost:5173"]

    @property
    def database_url(self) -> str:
        if self.database_url_override:
            return self.database_url_override
        return URL.create(
            drivername="postgresql+asyncpg",
            username=self.postgres_user,
            password=self.postgres_password.get_secret_value(),
            host=self.postgres_host,
            port=self.postgres_port,
            database=self.postgres_db,
        ).render_as_string(hide_password=False)


@lru_cache
def get_settings() -> Settings:
    return Settings()
