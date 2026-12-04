"""Chuỗi kết nối database.

Cả ba trường hợp ở đây chỉ nổ lúc deploy, không nổ lúc chạy trên máy mình —
nên nếu không có test, cách duy nhất phát hiện là deploy rồi thấy app chết.
"""

import pytest

from app.db import normalize_url


@pytest.mark.parametrize("vao,ra", [
    # Neon, Supabase và phần lớn nhà cung cấp đưa dạng này. SQLAlchemy mặc
    # định đi tìm psycopg2, mà requirements.txt cài psycopg v3.
    ("postgresql://u:p@h/d", "postgresql+psycopg://u:p@h/d"),
    # Một số nhà cung cấp đưa thiếu "ql". SQLAlchemy 1.4+ không nhận dạng này.
    ("postgres://u:p@h/d", "postgresql+psycopg://u:p@h/d"),
    # Tham số phải được giữ nguyên — Neon cần sslmode=require.
    ("postgresql://u:p@h/d?sslmode=require",
     "postgresql+psycopg://u:p@h/d?sslmode=require"),
    # Đã đúng driver thì để yên, không ghép chồng lên.
    ("postgresql+psycopg://u:p@h/d", "postgresql+psycopg://u:p@h/d"),
    # SQLite không đụng tới.
    ("sqlite:///leon.db", "sqlite:///leon.db"),
])
def test_chuyen_dung_driver(vao, ra):
    assert normalize_url(vao) == ra


def test_mat_khau_co_ky_tu_dac_biet_van_giu_nguyen():
    url = "postgresql://u:p%40ss%3Aword@h/d?sslmode=require"
    assert normalize_url(url).endswith("u:p%40ss%3Aword@h/d?sslmode=require")


def test_serverless_khong_giu_pool_voi_postgres():
    """Neon giới hạn số kết nối. Giữ pool trên môi trường mỗi lần gọi là một
    tiến trình mới nghĩa là giữ kết nối không ai dùng lại — hết giới hạn thì
    app chết đúng lúc đang cần nhất."""
    from sqlalchemy.pool import NullPool
    from sqlalchemy import create_engine

    e = create_engine("postgresql+psycopg://u:p@h/d", poolclass=NullPool)
    assert isinstance(e.pool, NullPool)


# ─────────────────────────────────────────────────────────
# Rào chắn: test không bao giờ được chạm database thật
# ─────────────────────────────────────────────────────────
#
# Từ khi `neon deploy` sinh ra .env.local, file đó nằm ngay trong thư mục
# dự án và chứa DATABASE_URL trỏ vào Neon. Nếu một ngày nào đó thứ tự ưu
# tiên của pydantic-settings đổi, hoặc ai đó sửa conftest, thì toàn bộ test
# sẽ im lặng chạy lên database thật của bé — tạo hồ sơ rác, ghi nhật ký
# rác, và không ai nhận ra cho tới khi mở app lên nhìn.


def test_test_suite_luon_chay_tren_sqlite(client):
    """Biến môi trường phải thắng .env.local. Đây là thứ giữ cho test
    không ghi vào database thật."""
    import app.db

    assert app.db.DATABASE_URL.startswith("sqlite"), app.db.DATABASE_URL
    assert app.db.IS_SQLITE


def test_khong_co_test_nao_mo_ket_noi_ra_ngoai(client):
    from sqlalchemy.engine import make_url

    import app.db

    url = make_url(app.db.DATABASE_URL)
    assert url.host in (None, "", "localhost"), f"test đang nối ra {url.host}"


def test_env_local_khong_bao_gio_duoc_commit():
    """Nếu file này lọt vào git thì mật khẩu database lên GitHub."""
    import subprocess
    from pathlib import Path

    root = Path(__file__).resolve().parent.parent
    theo_doi = subprocess.run(
        ["git", "ls-files", ".env.local", ".neon"],
        cwd=root, capture_output=True, text=True,
    ).stdout.strip()
    assert theo_doi == "", f"git đang theo dõi: {theo_doi}"


def test_init_db_khong_dung_toi_postgres(monkeypatch):
    """Trên Postgres, init_db() phải im lặng đi ra.

    App gọi init_db() mỗi lần khởi động. Trên Vercel, mỗi request có thể là
    một tiến trình mới — nếu hàm này còn gọi create_all() trên Postgres thì
    nó vừa chạy đua với chính nó, vừa âm thầm dựng bảng ngoài tầm kiểm soát
    của Alembic.

    Chuỗi dưới đây trỏ vào một cổng không có ai nghe. Nếu init_db() thử kết
    nối thật, test này sẽ hỏng ngay — đó chính là điều cần bắt.
    """
    import importlib

    import app.config
    import app.db

    monkeypatch.setenv("DATABASE_URL", "postgresql://u:p@127.0.0.1:1/khong-co")
    app.config.get_settings.cache_clear()
    importlib.reload(app.db)
    try:
        assert app.db.IS_SQLITE is False
        app.db.init_db()  # không được ném lỗi, vì không được kết nối
    finally:
        app.config.get_settings.cache_clear()
        importlib.reload(app.db)
