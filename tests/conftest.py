"""Fixture dùng chung cho các test tầng web.

Mỗi test chạy trên một file SQLite riêng rồi xóa đi — không test nào nhìn
thấy dữ liệu của test khác, giống hệt cách mỗi bé có kho dữ liệu riêng.
"""

import importlib
import os
import tempfile

import pytest
from fastapi.testclient import TestClient


@pytest.fixture()
def client(monkeypatch):
    fd, path = tempfile.mkstemp(suffix=".db")
    os.close(fd)
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{path}")

    import app.config, app.db, app.main
    app.config.get_settings.cache_clear()
    importlib.reload(app.db)
    importlib.reload(app.main)

    with TestClient(app.main.app) as c:
        yield c
    os.unlink(path)


@pytest.fixture()
def token(client):
    """Hồ sơ bé 12 ngày tuổi, đủ tháng."""
    from datetime import date, timedelta

    birth = date.today() - timedelta(days=12)
    r = client.post("/tao-ho-so", data={
        "name": "Leon", "birth_date": birth.isoformat(), "birth_time": "03:00",
        "sex": "boy", "birth_weight_g": "3300", "caregiver_name": "Mẹ",
    }, follow_redirects=False)
    assert r.status_code == 303
    return r.headers["location"].split("/b/")[1].split("/")[0]
