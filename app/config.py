"""Cấu hình. Mọi giá trị nhạy cảm đọc từ biến môi trường, không hard-code."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_name: str = "Leon App"
    debug: bool = False

    # Dev chạy SQLite, production chạy Postgres — cùng một code
    database_url: str = f"sqlite:///{ROOT / 'leon.db'}"

    # Tầng LLM: đổi nhà cung cấp bằng biến môi trường, không đụng code nghiệp vụ
    llm_provider: str = "gemini"
    llm_api_key: str = ""

    # Tầng 2 của hỏi đáp (kho Bebbo). Tắt được nếu thương mại hóa.
    fallback_tier_enabled: bool = True


@lru_cache
def get_settings() -> Settings:
    return Settings()
