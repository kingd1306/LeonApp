"""
Migration phải luôn dựng ra đúng cái schema mà model mô tả.

Đây là loại lệch không ai phát hiện bằng mắt: thêm một cột vào model, quên
sinh migration, test vẫn xanh hết vì test chạy trên SQLite do
`Base.metadata.create_all()` dựng — tức là dựng từ chính model. Mọi thứ ổn
cho tới lần deploy sau, khi production thiếu cột đó.

Bài test ở đây đi đường khác: dựng database bằng MIGRATION, rồi hỏi Alembic
xem nó còn muốn đổi gì nữa không. Còn muốn đổi nghĩa là hai bên đã lệch.
"""

from __future__ import annotations

import os
import tempfile
from pathlib import Path

import pytest
from alembic import command
from alembic.autogenerate import compare_metadata
from alembic.config import Config
from alembic.migration import MigrationContext
from alembic.script import ScriptDirectory
from sqlalchemy import create_engine, inspect

from app.models import Base

ROOT = Path(__file__).resolve().parent.parent


def _config(url: str) -> Config:
    cfg = Config(str(ROOT / "alembic.ini"))
    cfg.set_main_option("script_location", str(ROOT / "migrations"))
    # env.py đọc -x url trước mọi cấu hình khác. Nhờ vậy test không bao giờ
    # chạm vào .env.local, kể cả khi file đó đang trỏ vào database thật.
    cfg.cmd_opts = type("O", (), {"x": [f"url={url}"]})()
    return cfg


@pytest.fixture()
def sqlite_url():
    fd, path = tempfile.mkstemp(suffix=".db")
    os.close(fd)
    os.unlink(path)  # Alembic tự tạo — bắt đầu từ database chưa tồn tại
    yield f"sqlite:///{path}"
    if os.path.exists(path):
        os.unlink(path)


def test_migration_dung_ra_dung_schema_cua_model(sqlite_url):
    """Chạy hết migration rồi so với model — không được lệch chỗ nào."""
    command.upgrade(_config(sqlite_url), "head")

    engine = create_engine(sqlite_url)
    with engine.connect() as conn:
        ctx = MigrationContext.configure(conn, opts={"compare_type": True})
        lech = compare_metadata(ctx, Base.metadata)
    engine.dispose()

    assert lech == [], (
        "Model và migration đã lệch nhau. Sinh migration mới:\n"
        "    .venv/bin/alembic revision --autogenerate -m 'mô tả thay đổi'\n"
        f"Chỗ lệch: {lech}"
    )


def test_migration_tao_du_moi_bang(sqlite_url):
    command.upgrade(_config(sqlite_url), "head")
    engine = create_engine(sqlite_url)
    with engine.connect() as conn:
        bang = set(inspect(conn).get_table_names())
    engine.dispose()

    thieu = set(Base.metadata.tables) - bang
    assert not thieu, f"Migration bỏ sót bảng: {sorted(thieu)}"
    assert "alembic_version" in bang


def test_downgrade_go_sach(sqlite_url):
    """Đi xuống phải gỡ sạch. Migration chỉ đi được một chiều là migration
    không dám chạy lúc 2 giờ sáng."""
    cfg = _config(sqlite_url)
    command.upgrade(cfg, "head")
    command.downgrade(cfg, "base")

    engine = create_engine(sqlite_url)
    with engine.connect() as conn:
        con_lai = set(inspect(conn).get_table_names()) - {"alembic_version"}
    engine.dispose()
    assert con_lai == set(), f"Còn sót lại: {sorted(con_lai)}"


def test_chi_co_mot_head():
    """Hai head nghĩa là hai nhánh migration — `upgrade head` sẽ báo lỗi."""
    script = ScriptDirectory(str(ROOT / "migrations"))
    heads = script.get_heads()
    assert len(heads) == 1, f"Có {len(heads)} head: {heads}"
