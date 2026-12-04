"""Kết nối database. Dev dùng SQLite, production dùng Postgres."""

from __future__ import annotations

from collections.abc import Iterator

from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import NullPool

from app.config import get_settings
from app.models import Base

settings = get_settings()


def normalize_url(url: str) -> str:
    """Đưa chuỗi kết nối về đúng driver đang cài.

    Hai cái bẫy, cả hai đều chỉ nổ lúc deploy chứ không nổ lúc chạy máy mình:

    1. requirements.txt cài psycopg (v3), nhưng SQLAlchemy mặc định đi tìm
       psycopg2 khi thấy "postgresql://". Neon, Supabase và phần lớn nhà
       cung cấp đều đưa chuỗi dạng đó → ModuleNotFoundError ngay request đầu.
    2. Một số nhà cung cấp đưa "postgres://" (thiếu "ql"), và SQLAlchemy từ
       bản 1.4 không còn chấp nhận dạng này.
    """
    if url.startswith("postgres://"):
        url = "postgresql://" + url[len("postgres://"):]
    if url.startswith("postgresql://"):
        url = "postgresql+psycopg://" + url[len("postgresql://"):]
    return url


DATABASE_URL = normalize_url(settings.database_url)
IS_SQLITE = DATABASE_URL.startswith("sqlite")

_connect_args = {"check_same_thread": False} if IS_SQLITE else {}

# Trên môi trường serverless (Vercel), mỗi lần gọi có thể là một tiến trình
# mới. Giữ pool ở đó là giữ kết nối mà không ai dùng lại, và Neon có giới
# hạn số kết nối — hết giới hạn thì app chết đúng lúc đang cần nhất.
_pool_args = {} if IS_SQLITE else {"poolclass": NullPool}

engine = create_engine(
    DATABASE_URL, connect_args=_connect_args, pool_pre_ping=True, **_pool_args
)
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


def init_db() -> None:
    """Tạo bảng cho máy dev và cho test — CHỈ trên SQLite.

    Trên Postgres thì không làm gì. Cấu trúc bảng production do Alembic
    quản lý, và chỉ nên có một thứ quản lý nó.

    Vì sao không để create_all() chạy cả trên Postgres "cho chắc":
    create_all() biết thêm bảng còn thiếu nhưng KHÔNG biết sửa bảng đã có.
    Để nó chạy song song với Alembic là tự tạo ra hai nguồn sự thật — bảng
    mới thì nó tạo giúp, còn cột mới thì nó lặng lẽ bỏ qua, và `alembic
    current` vẫn báo mọi thứ ổn. Lỗi sẽ lộ ra ở một request bất kỳ, nhiều
    ngày sau, dưới dạng UndefinedColumn.

    Nâng cấp production: .venv/bin/alembic upgrade head
    """
    if not IS_SQLITE:
        return
    Base.metadata.create_all(engine)


def get_session() -> Iterator[Session]:
    session = SessionLocal()
    try:
        yield session
    finally:
        session.close()
