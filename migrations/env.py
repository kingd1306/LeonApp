"""
Cấu hình Alembic cho Leon App.

Ba quyết định đáng ghi lại:

1. KHÔNG đọc `sqlalchemy.url` trong alembic.ini. Chuỗi kết nối chỉ nằm ở
   biến môi trường và `.env.local`. alembic.ini được commit lên GitHub —
   để chỗ điền mật khẩu trong một file được commit là sớm muộn cũng có
   người điền vào.

2. Dùng `ddl_url` (chuỗi TRỰC TIẾP), không dùng chuỗi qua pooler. PgBouncer
   ở chế độ transaction không giữ được trạng thái mà DDL dài cần.

3. `render_as_batch=True` cho SQLite. SQLite không có `ALTER TABLE ... ALTER
   COLUMN`; chế độ batch dựng bảng mới, chép dữ liệu sang rồi đổi tên. Thiếu
   dòng này thì migration chạy được trên Postgres và chết trên máy dev —
   đúng kiểu lỗi chỉ lộ ra khi đã muộn.
"""

from __future__ import annotations

import sys
from logging.config import fileConfig
from pathlib import Path

from alembic import context
from sqlalchemy import engine_from_config, pool

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app.config import get_settings  # noqa: E402
from app.db import normalize_url  # noqa: E402
from app.models import Base  # noqa: E402

config = context.config

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

target_metadata = Base.metadata


def database_url() -> str:
    """Chuỗi kết nối cho migration.

    `-x url=...` thắng tất cả — dùng khi muốn chạy thử lên một database
    tạm mà không đụng tới cấu hình thật.
    """
    tu_dong_lenh = context.get_x_argument(as_dictionary=True).get("url")
    if tu_dong_lenh:
        return normalize_url(tu_dong_lenh)
    return normalize_url(get_settings().ddl_url)


def run_migrations_offline() -> None:
    context.configure(
        url=database_url(),
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        compare_type=True,
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    url = database_url()
    section = config.get_section(config.config_ini_section, {})
    section["sqlalchemy.url"] = url

    connectable = engine_from_config(
        section, prefix="sqlalchemy.", poolclass=pool.NullPool
    )

    with connectable.connect() as connection:
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            compare_type=True,
            render_as_batch=url.startswith("sqlite"),
        )
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
