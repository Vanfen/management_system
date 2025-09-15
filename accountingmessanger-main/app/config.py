import secrets
from typing import Any, Dict, Optional
import os

from pydantic import EmailStr, field_validator, ValidationInfo
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings with environment variable loading and validation."""
    
    # Database
    DATABASE_URL: str
    
    # Security
    SECRET_KEY: str
    ALGORITHM: str
    ACCESS_TOKEN_EXPIRE_MINUTES: int
    REFRESH_TOKEN_EXPIRE_DAYS: int

    # Admin user
    ADMIN_EMAIL: EmailStr
    ADMIN_PASSWORD: str
    ADMIN_USERNAME: str

    # Telegram Bot
    TELEGRAM_BOT_TOKEN: str = os.getenv("TELEGRAM_BOT_TOKEN", "")

    # Redis
    REDIS_HOST: str = "localhost"
    REDIS_PORT: int = 6379
    REDIS_DB: int = 0
    REDIS_URL: Optional[str] = None

    @field_validator("REDIS_URL", mode="before")
    def assemble_redis_url(cls, v: Optional[str], info: ValidationInfo) -> str:
        """Assemble Redis connection URL."""
        if isinstance(v, str):
            return v
        return f"redis://{info.data.get('REDIS_HOST')}:{info.data.get('REDIS_PORT')}/{info.data.get('REDIS_DB')}"

    @field_validator("SECRET_KEY")
    def validate_secret_key(cls, v: str) -> str:
        """Validate that the secret key is properly set."""
        if not v or v.startswith("insecure"):
            return secrets.token_hex(32)
        return v

    @field_validator("ACCESS_TOKEN_EXPIRE_MINUTES")
    def validate_token_expire(cls, v: int) -> int:
        """Ensure token expiration is reasonable."""
        if v <= 0:
            return 30  # Default to 30 minutes
        return v

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=True,
    )


# Create a global settings instance
settings = Settings() 