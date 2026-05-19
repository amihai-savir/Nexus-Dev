from pydantic_settings import BaseSettings
from typing import List
import json


class Settings(BaseSettings):
    # App
    APP_NAME: str = "NexusOps"
    APP_VERSION: str = "0.1.0"
    DEBUG: bool = True

    # Database (defaults to SQLite for local dev; set env var for PostgreSQL)
    DATABASE_URL: str = "sqlite+aiosqlite:///./nexusops.db"
    DATABASE_URL_SYNC: str = "sqlite:///./nexusops.db"

    # Redis
    REDIS_URL: str = "redis://localhost:6379/0"

    # Auth
    SECRET_KEY: str = "nexusops-dev-secret-change-in-production"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 24  # 24 hours
    ALGORITHM: str = "HS256"

    # CORS
    CORS_ORIGINS: str = '["http://localhost:3000"]'

    @property
    def cors_origins_list(self) -> List[str]:
        return json.loads(self.CORS_ORIGINS)

    # GitHub Integration
    GITHUB_CLIENT_ID: str = ""
    GITHUB_CLIENT_SECRET: str = ""
    GITHUB_WEBHOOK_SECRET: str = ""
    
    # SSO Configuration
    AD_DOMAIN: str = "corp.local"
    AD_SERVER: str = ""
    SSO_AUTO_CREATE_USERS: str = "true"
    SSO_TEST_MODE: str = "true"  # Uses current Windows user for SSO in local dev
    GITHUB_API_BASE: str = "https://api.github.com"

    # Staleness Thresholds (days)
    DOC_STALE_THRESHOLD_DAYS: int = 90
    CAPABILITY_ORPHAN_THRESHOLD_DAYS: int = 60

    class Config:
        env_file = ".env"
        case_sensitive = True


settings = Settings()
