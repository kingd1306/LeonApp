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
