"""Cấu hình. Mọi giá trị nhạy cảm đọc từ biến môi trường, không hard-code."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    # Đọc hai file, .env.local thắng khi trùng khóa.
    #
    # .env       — bạn tự viết, commit được phần mẫu (.env.example)
    # .env.local — do `neon deploy` sinh ra, KHÔNG BAO GIỜ commit
    #
    # Biến môi trường thật vẫn thắng cả hai. Đó là lý do test
    # (monkeypatch.setenv) không bị .env.local kéo sang database thật, và
    # là lý do Vercel chỉ cần đặt biến trong Environment Variables.
    model_config = SettingsConfigDict(
        env_file=(".env", ".env.local"), extra="ignore"
    )

    app_name: str = "Leon App"
    debug: bool = False

    # Dev chạy SQLite, production chạy Postgres — cùng một code
    database_url: str = f"sqlite:///{ROOT / 'leon.db'}"

    # Neon đưa hai chuỗi. Chuỗi pooled (database_url) đi qua PgBouncer —
    # đúng cho ứng dụng chạy serverless. Chuỗi trực tiếp dùng cho việc tạo
    # và đổi cấu trúc bảng, vì PgBouncer ở chế độ transaction không giữ
    # được trạng thái mà DDL dài cần.
    database_url_unpooled: str = ""

    @property
    def ddl_url(self) -> str:
        """Chuỗi dùng cho việc tạo/đổi bảng."""
        return self.database_url_unpooled or self.database_url

    # Tầng LLM: đổi nhà cung cấp bằng biến môi trường, không đụng code nghiệp vụ
    llm_provider: str = "gemini"
    llm_api_key: str = ""

    # Tầng 2 của hỏi đáp (kho Bebbo). Tắt được nếu thương mại hóa.
    fallback_tier_enabled: bool = True


@lru_cache
def get_settings() -> Settings:
    return Settings()
