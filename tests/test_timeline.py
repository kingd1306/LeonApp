"""Nội dung dòng thời gian là nội dung y tế — test ở đây canh cấu trúc và
canh những thứ không được phép xuất hiện, không canh câu chữ."""

import re

import pytest

from app.core.baby import Age
from app.core.timeline import ALL_KEYS, SECTION_ORDER, load, load_all


def test_du_10_file():
    assert len(load_all()) == 10


@pytest.mark.parametrize("key", ALL_KEYS)
def test_moi_file_co_du_bon_muc(key):
    entry = load(key)
    assert [s.heading for s in entry.sections] == list(SECTION_ORDER)
    assert all(s.html.strip() for s in entry.sections)
    assert entry.title and entry.subtitle


@pytest.mark.parametrize("key", ALL_KEYS)
def test_moi_file_co_nguon(key):
    entry = load(key)
    assert len(entry.sources) >= 3
    assert all(s.url.startswith("https://") for s in entry.sources)


@pytest.mark.parametrize("key", ALL_KEYS)
def test_muc_can_de_y_luon_co_co_do(key):
    """Mỗi giai đoạn phải nói ít nhất một dấu hiệu đi khám ngay. Một file
    không có cờ đỏ là file viết hụt."""
    can_de_y = next(s for s in load(key).sections if s.heading == "Cần để ý")
    assert "🔴" in can_de_y.html


@pytest.mark.parametrize("key", ALL_KEYS)
def test_sot_38_do_xuat_hien_o_moi_giai_doan(key):
    """Sốt ở trẻ dưới 1 tháng là cấp cứu. Không giai đoạn nào được bỏ qua."""
    html = "".join(s.html for s in load(key).sections)
    assert "38" in html and "ốt" in html


@pytest.mark.parametrize("key", ALL_KEYS)
def test_khong_co_lieu_thuoc(key):
    """Chặn ở tầng nội dung, trùng với chặn ở tầng code (red-flags.yaml).
    App không bao giờ đưa liều thuốc."""
    html = "".join(s.html for s in load(key).sections)
    assert not re.search(r"\d+\s*(mg|ml/kg|mg/kg|IU|UI)\b", html, re.I)
    for cam in ("paracetamol", "ibuprofen", "efferalgan", "hapacol"):
        assert cam not in html.lower()


@pytest.mark.parametrize("key", ALL_KEYS)
def test_khong_dung_noi_dung_co_nhan_hieu_hoac_khong_co_nguon(key):
    html = "".join(s.html for s in load(key).sections).lower()
    for cam in ("purple crying", "5 s's", "safe to sleep", "nằm than là", "trẻ châu á"):
        assert cam not in html


@pytest.mark.parametrize("key", ALL_KEYS)
def test_khong_chen_duoc_html_tho(key):
    """Nội dung được escape trước khi cho phép markdown — không có thẻ lạ."""
    html = "".join(s.html for s in load(key).sections)
    for the in ("<script", "<img", "<iframe", "onerror=", "javascript:"):
        assert the not in html.lower()


def test_moi_ngay_tuoi_0_30_deu_co_bai():
    for d in range(0, 31):
        age = Age(days=d, corrected_days=d, is_premature=False)
        assert load(age.timeline_key()) is not None


def test_be_sinh_non_doc_bai_theo_tuoi_thuc():
    """Bé 12 ngày tuổi sinh non đã rụng rốn — không được đọc bài 24 giờ đầu."""
    age = Age(days=12, corrected_days=-44, is_premature=True)
    assert age.timeline_key() == "week-02"


def test_vung_dem_qua_ngay_30():
    age = Age(days=35, corrected_days=35, is_premature=False)
    assert age.in_scope
    assert load(age.timeline_key()).key == "week-04"


def test_khong_co_bai_cho_key_la():
    with pytest.raises(FileNotFoundError):
        load("week-99")
