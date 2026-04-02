"""
Configuration management menggunakan pydantic-settings.
"""

from __future__ import annotations

import secrets
from functools import lru_cache
from typing import Literal

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings dengan environment variable support."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # API Configuration
    api_host: str = Field(default="0.0.0.0", description="API host")
    api_port: int = Field(default=8000, description="API port")
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"] = Field(
        default="INFO", description="Logging level"
    )
    environment: Literal["development", "staging", "production"] = Field(
        default="development", description="Environment"
    )

    # Security
    api_key: str = Field(default="", description="API key untuk authentication")
    jwt_secret: str = Field(default="change-me", description="JWT secret")
    jwt_algorithm: str = Field(default="HS256", description="JWT algorithm")
    jwt_expire_minutes: int = Field(default=60, description="JWT expiration in minutes")

    # Redis
    redis_url: str = Field(default="redis://localhost:6379/0", description="Redis URL")
    redis_cache_ttl: int = Field(default=300, description="Cache TTL in seconds")

    # PostgreSQL
    database_url: str = Field(
        default="postgresql://postgres:postgres@localhost:5432/risk_intelligence",
        description="Database URL",
    )
    database_pool_size: int = Field(default=20, description="Database pool size")
    database_max_overflow: int = Field(default=10, description="Database max overflow")

    # Celery
    celery_broker_url: str = Field(
        default="redis://localhost:6379/1", description="Celery broker URL"
    )
    celery_result_backend: str = Field(
        default="redis://localhost:6379/2", description="Celery result backend"
    )
    celery_task_timeout: int = Field(default=300, description="Celery task timeout")

    # External APIs - Federal Reserve
    fred_api_key: str = Field(default="", description="FRED API key")

    # Whale Alert
    whale_alert_api_key: str = Field(default="", description="Whale Alert API key")
    whale_alert_base_url: str = Field(
        default="https://api.whale-alert.io/v1", description="Whale Alert base URL"
    )

    # Dune Analytics
    dune_api_key: str = Field(default="", description="Dune API key")
    dune_base_url: str = Field(
        default="https://api.dune.com/api/v1", description="Dune base URL"
    )

    # Twitter/X
    twitter_bearer_token: str = Field(default="", description="Twitter Bearer Token")

    # Discord
    discord_webhook_url: str = Field(default="", description="Discord webhook URL")

    # News API
    news_api_key: str = Field(default="", description="News API key")
    news_api_base_url: str = Field(
        default="https://newsapi.org/v2", description="News API base URL"
    )

    # CryptoCompare
    cryptocompare_api_key: str = Field(default="", description="CryptoCompare API key")
    cryptocompare_base_url: str = Field(
        default="https://min-api.cryptocompare.com/data", description="CryptoCompare base URL"
    )

    # Token Unlocks
    token_unlocks_api_base: str = Field(
        default="https://api.tokenunlocks.app", description="Token Unlocks API base URL"
    )

    # MLflow
    mlflow_tracking_uri: str = Field(
        default="http://localhost:5000", description="MLflow tracking URI"
    )
    mlflow_s3_endpoint_url: str = Field(
        default="", description="MLflow S3 endpoint URL"
    )
    mlflow_bucket: str = Field(
        default="mlflow-artifacts", description="MLflow S3 bucket"
    )

    # OpenTelemetry
    otel_service_name: str = Field(
        default="autohedge-risk-intelligence", description="OpenTelemetry service name"
    )
    otel_exporter_otlp_endpoint: str = Field(
        default="http://jaeger:4317", description="OTLP endpoint"
    )

    # Rate Limiting
    rate_limit_per_minute: int = Field(default=60, description="Rate limit per minute")
    rate_limit_burst: int = Field(default=100, description="Rate limit burst")

    # CORS
    cors_origins: list[str] = Field(
        default=["http://localhost:3000"], description="CORS allowed origins"
    )
    cors_allow_credentials: bool = Field(default=True, description="CORS allow credentials")
    cors_allow_methods: list[str] = Field(
        default=["*"], description="CORS allowed methods"
    )
    cors_allow_headers: list[str] = Field(
        default=["*"], description="CORS allowed headers"
    )

    @field_validator("cors_origins", mode="before")
    @classmethod
    def parse_cors_origins(cls, v: str | list[str]) -> list[str]:
        """Parse CORS origins from string or list."""
        if isinstance(v, str):
            return [origin.strip() for origin in v.strip("[]").split(",")]
        return v

    @model_validator(mode="after")
    def validate_production_settings(self) -> Settings:
        """Validate production settings."""
        if self.environment == "production":
            errors = []

            # JWT secret must not be default
            if self.jwt_secret == "change-me":
                errors.append("JWT_SECRET must be set in production")

            # API key should be set
            if not self.api_key:
                errors.append("API_KEY must be set in production")

            # Database URL should not be default
            if "postgres:postgres@" in self.database_url:
                errors.append("DATABASE_URL must be changed in production")

            if errors:
                raise ValueError(
                    "Production configuration errors: " + "; ".join(errors)
                )

        return self


@lru_cache
def get_settings() -> Settings:
    """Get cached settings instance."""
    return Settings()


# Expose settings
settings = get_settings()
