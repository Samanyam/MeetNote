from pydantic import field_validator
from pydantic_settings import BaseSettings
from functools import lru_cache
from typing import List, Union


class Settings(BaseSettings):
    app_name: str = "MeetNote"
    app_env: str = "development"
    secret_key: str = "change-me-in-production"
    debug: bool = False
    allowed_origins: Union[str, List[str]] = ["http://localhost:3000"]

    @field_validator("allowed_origins", mode="before")
    @classmethod
    def _split_origins(cls, v):
        # Accept comma-separated strings from env vars as well as JSON lists.
        if isinstance(v, str):
            return [o.strip() for o in v.split(",") if o.strip()]
        return v

    # Database
    database_url: str = "mysql+aiomysql://root:password@localhost:3306/meetnote?charset=utf8mb4"

    # Redis
    redis_url: str = "redis://localhost:6379/0"

    # Kafka
    kafka_bootstrap_servers: str = "localhost:9092"
    kafka_topic_audio: str = "meetnote.audio"
    kafka_topic_transcript: str = "meetnote.transcript"

    # Anthropic (Claude) — used for MoM summarization
    anthropic_api_key: str = ""
    anthropic_model: str = "claude-opus-4-8"
    anthropic_fast_model: str = "claude-haiku-4-5"  # quick realtime topic extraction
    whisper_model: str = "base"  # local Whisper for transcription (not an API)

    # Azure Speech
    azure_speech_key: str = ""
    azure_speech_region: str = "eastus"

    # HuggingFace (pyannote)
    huggingface_token: str = ""

    # Microsoft Teams
    azure_tenant_id: str = ""
    azure_client_id: str = ""
    azure_client_secret: str = ""
    teams_bot_app_id: str = ""
    teams_bot_app_password: str = ""

    # Zoom
    zoom_account_id: str = ""
    zoom_client_id: str = ""
    zoom_client_secret: str = ""
    zoom_webhook_secret: str = ""

    # Google
    google_client_id: str = ""
    google_client_secret: str = ""
    google_redirect_uri: str = "http://localhost:8000/auth/google/callback"

    # Email
    sendgrid_api_key: str = ""
    from_email: str = "noreply@meetnote.ai"

    # Slack
    slack_bot_token: str = ""
    slack_signing_secret: str = ""

    # AWS S3
    aws_access_key_id: str = ""
    aws_secret_access_key: str = ""
    aws_region: str = "us-east-1"
    s3_bucket: str = "meetnote-recordings"

    # Frontend
    frontend_url: str = "http://localhost:3000"

    # JWT
    jwt_algorithm: str = "HS256"
    jwt_expire_minutes: int = 1440

    class Config:
        env_file = ".env"
        case_sensitive = False


@lru_cache()
def get_settings() -> Settings:
    return Settings()
