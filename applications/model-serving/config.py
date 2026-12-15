"""
Service configuration for the model serving API.
"""

from functools import lru_cache
from typing import Optional

from pydantic import BaseSettings, Field, PositiveInt, conint


class ServiceSettings(BaseSettings):
    """Runtime configuration loaded from environment variables."""

    service_name: str = Field("clinical-model-serving", description="Service identifier")
    environment: str = Field("production", description="Deployment environment name; set ENVIRONMENT=development for a keyless local run")
    log_level: str = Field("INFO", description="Root log level")

    # MLflow configuration
    mlflow_tracking_uri: str = Field(..., env="MLFLOW_TRACKING_URI")
    model_name: str = Field(..., env="MODEL_NAME")
    model_stage: str = Field("Production", env="MODEL_STAGE")
    model_refresh_interval_seconds: PositiveInt = Field(
        300, description="How frequently to poll MLflow for a new model version"
    )

    # Prediction configuration
    prediction_threshold: float = Field(
        0.5,
        ge=0.0,
        le=1.0,
        description="Decision threshold applied to predicted probabilities",
    )

    # Redis caching configuration
    redis_host: str = Field("redis", env="REDIS_HOST")
    redis_port: conint(gt=0, lt=65536) = Field(6379, env="REDIS_PORT")
    redis_db: int = Field(0, env="REDIS_DB")
    redis_tls: bool = Field(False, env="REDIS_TLS")
    redis_username: Optional[str] = Field(None, env="REDIS_USERNAME")
    redis_password: Optional[str] = Field(None, env="REDIS_PASSWORD")
    redis_ttl_seconds: PositiveInt = Field(
        600, description="How long to cache predictions in Redis"
    )

    # Security. MODEL_API_KEY guards inference; MODEL_ADMIN_API_KEY guards model reload.
    # They are separate so an inference caller cannot swap the served model.
    api_key: Optional[str] = Field(None, env="MODEL_API_KEY")
    admin_api_key: Optional[str] = Field(None, env="MODEL_ADMIN_API_KEY")
    # Comma-separated browser origins allowed by CORS; empty disables CORS headers.
    cors_allow_origins: str = Field("", env="CORS_ALLOW_ORIGINS")

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
        case_sensitive = False


LOCAL_ENVIRONMENTS = {"development", "dev", "local", "test"}


def validate_security(settings: ServiceSettings) -> None:
    """
    Fail startup when a non-local environment has no inference key.

    Local runs may leave MODEL_API_KEY unset; any other ENVIRONMENT must set it.
    The admin key is never optional for reload: without it the reload endpoint
    stays disabled (see middleware/auth.py).
    """
    if settings.environment.lower() not in LOCAL_ENVIRONMENTS and not settings.api_key:
        raise RuntimeError(
            f"MODEL_API_KEY is required when ENVIRONMENT is {settings.environment!r}"
        )
    if settings.api_key and settings.admin_api_key and settings.api_key == settings.admin_api_key:
        raise RuntimeError("MODEL_API_KEY and MODEL_ADMIN_API_KEY must be different values")


@lru_cache()
def get_settings() -> ServiceSettings:
    """Return cached settings instance."""
    return ServiceSettings()
