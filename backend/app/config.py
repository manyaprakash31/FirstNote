from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables or defaults."""

    model_config = SettingsConfigDict(
        env_prefix="FIRSTNOTE_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    database_url: str = "sqlite:///./firstnote.db"
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"
    cookie_secure: bool = False

    delivery_mode: Literal["smtp", "receipt_only"] = "smtp"
    smtp_host: str = "localhost"
    smtp_port: int = 1025
    smtp_timeout_seconds: float = 5.0
    smtp_from_address: str = "demo-sender@firstnote.local"
    test_inbox_address: str = "firstnote-test@localhost"
    mailpit_url: str = "http://localhost:8025"

    max_upload_bytes: int = 5 * 1024 * 1024  # 5 MB
    max_pdf_pages: int = 10

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


settings = Settings()
