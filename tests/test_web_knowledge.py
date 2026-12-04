"""Kho kiến thức qua tầng web."""

import pytest

from app.core import knowledge


def test_muc_luc_liet_ke_du_bai(client, token):
    r = client.get(f"/b/{token}/kien-thuc")
    assert r.status_code == 200
    for a in knowledge.load_all():
        assert a.title in r.text
        assert f"/b/{token}/kien-thuc/{a.key}" in r.text


def test_muc_luc_noi_ro_nguon_va_tinh_trang_ra_soat(client, token):
    """Nhãn phải nói ĐỦ CẢ HAI: nội dung đến từ đâu, và đã ai soát chưa.
    Chỉ nói vế thiếu thì bố mẹ không biết mình đang dựa vào cái gì."""
    r = client.get(f"/b/{token}/kien-thuc").text.lower()
    assert "nhs" in r and "who" in r
    assert "chưa qua rà soát" in r


@pytest.mark.parametrize("key", knowledge.all_keys())
def test_moi_bai_mo_duoc_va_co_du_ba_muc(client, token, key):
    a = knowledge.load(key)
    r = client.get(f"/b/{token}/kien-thuc/{key}")
    assert r.status_code == 200
    assert a.title in r.text
    for section in a.sections:
        assert section.heading in r.text
    for s in a.sources:
        assert s.url in r.text


def test_bai_khong_ton_tai_tra_ve_404(client, token):
    assert client.get(f"/b/{token}/kien-thuc/khong-co-bai-nay").status_code == 404


def test_khong_doc_duoc_file_ngoai_thu_muc_corpus(client, token):
    """key đi thẳng vào đường dẫn file — phải không ra khỏi corpus/knowledge."""
    for key in ("../reference/red-flags", "../../app/main", "..%2F..%2Fetc%2Fpasswd"):
        r = client.get(f"/b/{token}/kien-thuc/{key}")
        assert r.status_code in (404, 307, 308), key
        assert "red-flags" not in r.text and "FastAPI" not in r.text


def test_trang_chinh_co_loi_vao_kho_kien_thuc(client, token):
    r = client.get(f"/b/{token}")
    assert f"/b/{token}/kien-thuc" in r.text


def test_key_la_duong_dan_file_nen_hinh_dang_phai_bi_chan():
    """corpus/knowledge/../timeline/day-01 cũng là một file .md có thật —
    nên không thể dựa vào việc file không tồn tại để chặn."""
    import pytest as _pytest

    from app.core import knowledge as kb

    for xau in ("../timeline/day-01", "../reference/red-flags", "/etc/passwd",
                "..", ".", "Day-01", "day 01", "day_01"):
        with _pytest.raises((FileNotFoundError, ValueError)):
            kb.load(xau)
