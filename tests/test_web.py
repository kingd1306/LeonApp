"""Tầng web: tạo hồ sơ, link bí mật, phân lập dữ liệu."""

import os
import tempfile

import pytest
from fastapi.testclient import TestClient


@pytest.fixture()
def client(monkeypatch):
    fd, path = tempfile.mkstemp(suffix=".db")
    os.close(fd)
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{path}")

    import importlib
    import app.config, app.db, app.main
    app.config.get_settings.cache_clear()
    importlib.reload(app.db)
    importlib.reload(app.main)

    with TestClient(app.main.app) as c:
        yield c
    os.unlink(path)


def _create(client, name="Leon", sex="boy", **extra):
    data = {
        "name": name, "birth_date": "2026-11-21", "birth_time": "03:00",
        "sex": sex, "birth_weight_g": "3300", "caregiver_name": "Mẹ", **extra,
    }
    r = client.post("/tao-ho-so", data=data, follow_redirects=False)
    assert r.status_code == 303
    return r.headers["location"].split("/b/")[1].split("/")[0]


def test_trang_chu_hien_form_tao_ho_so(client):
    r = client.get("/")
    assert r.status_code == 200
    assert "Tạo hồ sơ" in r.text


def test_tao_ho_so_roi_chuyen_toi_man_luu_link(client):
    r = client.post("/tao-ho-so", data={
        "name": "Leon", "birth_date": "2026-11-21", "birth_time": "03:00",
        "sex": "boy", "birth_weight_g": "3300", "caregiver_name": "Mẹ",
    }, follow_redirects=False)
    assert r.status_code == 303
    assert "/luu-lien-ket" in r.headers["location"]


def test_ma_bi_mat_du_dai_de_khong_doan_duoc(client):
    token = _create(client)
    assert len(token) >= 30


def test_hai_be_co_ma_khac_nhau(client):
    assert _create(client, "A") != _create(client, "B")


def test_man_hinh_chinh_hien_dung_tuoi(client):
    token = _create(client)
    r = client.get(f"/b/{token}")
    assert r.status_code == 200
    assert "Leon" in r.text
    assert "ngày tuổi" in r.text


def test_ma_sai_tra_ve_404(client):
    _create(client)
    assert client.get("/b/ma-khong-ton-tai").status_code == 404


def test_phan_lap_du_lieu_theo_ma(client):
    """Không có đường nào xem được dữ liệu bé khác."""
    t1 = _create(client, "Bé Một")
    t2 = _create(client, "Bé Hai")
    assert "Bé Một" in client.get(f"/b/{t1}").text
    assert "Bé Hai" not in client.get(f"/b/{t1}").text
    assert "Bé Hai" in client.get(f"/b/{t2}").text
    assert "Bé Một" not in client.get(f"/b/{t2}").text


def test_doi_ma_lam_link_cu_het_hieu_luc(client):
    old = _create(client)
    r = client.post(f"/b/{old}/doi-ma", follow_redirects=False)
    assert r.status_code == 303
    new = r.headers["location"].split("/b/")[1].split("/")[0]
    assert new != old
    assert client.get(f"/b/{old}").status_code == 404
    assert client.get(f"/b/{new}").status_code == 200


def test_be_sinh_non_duoc_nhan_dien_va_hien_ca_hai_tuoi(client):
    token = _create(client, "Bé non", planned_term_date="2027-01-16")
    r = client.get(f"/b/{token}")
    assert r.status_code == 200
    assert "hiệu chỉnh" in r.text.lower()
    assert "sinh non" in r.text.lower()


def test_be_du_thang_khong_hien_tuoi_hieu_chinh(client):
    token = _create(client)
    assert "hiệu chỉnh" not in client.get(f"/b/{token}").text.lower()


def test_ngay_sinh_sai_dinh_dang_bi_tu_choi(client):
    r = client.post("/tao-ho-so", data={
        "name": "X", "birth_date": "khong-phai-ngay", "birth_time": "03:00",
        "sex": "boy", "caregiver_name": "Mẹ",
    })
    assert r.status_code == 400


def test_man_hinh_luu_link_co_canh_bao(client):
    token = _create(client)
    r = client.get(f"/b/{token}/luu-lien-ket")
    assert r.status_code == 200
    assert token in r.text
    assert "mất link" in r.text.lower() or "lưu đường link" in r.text.lower()


def test_healthcheck(client):
    assert client.get("/khoe").text == "ok"
