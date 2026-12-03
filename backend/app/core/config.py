"""Application configuration loaded from environment / backend/.env."""
from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=BACKEND_DIR / ".env", extra="ignore")

    app_env: str = "local"
    database_url: str
    test_database_url: str | None = None
    jwt_secret: str
    jwt_expire_minutes: int = 60
    jwt_algorithm: str = "HS256"
    cors_origins: str = "http://localhost:3000"
    cookie_name: str = "alj_session"
    cookie_secure: bool = False

    # Providers: local implementations now, AWS later (see docs/LOCAL_TO_AWS_MIGRATION.md)
    ai_provider: str = "local"  # local | bedrock
    bedrock_region: str | None = None
    bedrock_model_reasoning: str = "anthropic.claude-sonnet"  # placeholder id, set per region
    bedrock_model_fast: str = "anthropic.claude-haiku"
    storage_provider: str = "local"  # local | s3
    storage_dir: str = "../storage"
    max_upload_mb: int = 10

    @property
    def storage_path(self) -> Path:
        p = Path(self.storage_dir)
        return p if p.is_absolute() else (BACKEND_DIR / p).resolve()

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()  # type: ignore[call-arg]
