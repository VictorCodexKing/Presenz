"""Application configuration loaded from environment variables.

All settings have sensible local-dev defaults so the stack runs out of the box, but every
value is overridable via a `.env` file or real environment variables on the VPS. Secrets
(JWT key, DB password) must be supplied via the environment in production — never committed.
"""
from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env", env_file_encoding="utf-8", extra="ignore"
    )

    # --- Application ---
    app_name: str = "Presenz Attendance API"
    api_v1_prefix: str = "/api/v1"
    environment: str = Field(default="development")

    # --- PostgreSQL ---
    postgres_user: str = Field(default="presenz")
    postgres_password: str = Field(default="presenz")
    postgres_host: str = Field(default="localhost")
    postgres_port: int = Field(default=5432)
    postgres_db: str = Field(default="presenz")

    # --- JWT / security ---
    jwt_secret_key: str = Field(default="change-me-in-production")
    jwt_algorithm: str = Field(default="HS256")
    access_token_expire_minutes: int = Field(default=30)
    refresh_token_expire_days: int = Field(default=30)

    # --- Geofence defaults (per-office values override these) ---
    default_radius_meters: int = Field(default=50)
    max_accuracy_meters: float = Field(default=30.0)

    # --- Work schedule (used to classify on-time / late / absent) ---
    # Stored UTC timestamps are converted to this offset before applying the rules.
    timezone_offset_hours: int = Field(default=8)  # Malaysia time (UTC+8)
    work_start_hour: int = Field(default=9)         # 09:00 — arrivals after this are "late"
    work_start_minute: int = Field(default=0)
    work_end_hour: int = Field(default=18)          # 18:00 — informational

    # --- Storage ---
    storage_backend: str = Field(default="local")  # "local" | "minio"
    storage_local_dir: str = Field(default="storage/uploads")

    @property
    def database_url(self) -> str:
        return (
            f"postgresql+psycopg2://{self.postgres_user}:{self.postgres_password}"
            f"@{self.postgres_host}:{self.postgres_port}/{self.postgres_db}"
        )


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
