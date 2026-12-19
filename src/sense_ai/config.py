from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "sense-ai"
    app_version: str = "0.1.0"
    environment: str = "development"

    data_root: Path = Path("data")
    artifact_root: Path = Path("artifacts")
    log_level: str = "INFO"

    model_config = SettingsConfigDict(
        env_prefix="SENSE_AI_",
        env_file=".env",
        extra="ignore",
    )


settings = Settings()
