"""Chuẩn tăng trưởng WHO và hai quy tắc cứng của tháng đầu."""

import pytest

from app.core.growth import assess_weight, evaluate, percentile_from_z, z_score


def test_cong_thuc_lms_tai_tao_percentile_cua_who():
    """Kiểm chứng mạnh nhất: tính ra đúng percentile mà WHO tự công bố."""
    import json
    from app.core.growth import REFERENCE_DIR

    data = json.loads((REFERENCE_DIR / "who-weight-boys.json").read_text())["data"]
    row = data[0]
    for label, expected in [("P3", 3), ("P15", 15), ("P50", 50), ("P85", 85), ("P97", 97)]:
        z = z_score(row[label], row["L"], row["M"], row["S"])
        assert percentile_from_z(z) == pytest.approx(expected, abs=0.2)


def test_tri_trung_binh_la_phan_vi_50():
    p = evaluate(3.3464, measure="weight", sex="boy", age_days=0)
    assert p is not None
    assert p.percentile == pytest.approx(50.0, abs=0.1)


def test_be_trai_va_be_gai_dung_bang_khac_nhau():
    b = evaluate(3.3, measure="weight", sex="boy", age_days=0)
    g = evaluate(3.3, measure="weight", sex="girl", age_days=0)
    assert b.percentile != g.percentile


def test_ngoai_pham_vi_tra_ve_none_khong_doan_bua():
    assert evaluate(4.0, measure="weight", sex="boy", age_days=999) is None
    assert evaluate(4.0, measure="weight", sex="boy", age_days=-5) is None


def test_du_ca_ba_chi_so():
    assert evaluate(3.3, measure="weight", sex="boy", age_days=10) is not None
    assert evaluate(50.0, measure="length", sex="boy", age_days=10) is not None
    assert evaluate(35.0, measure="hc", sex="boy", age_days=10) is not None


# ── Hai quy tắc cứng ──────────────────────────────────────

def test_sut_can_duoi_10_phan_tram_la_binh_thuong():
    r = assess_weight(current_g=3069, birth_g=3300, age_days=3,
                      corrected_age_days=3, sex="boy")
    assert r.level == "green"
    assert r.loss_pct == pytest.approx(7.0, abs=0.1)


def test_sut_can_tren_10_phan_tram_la_co_do():
    r = assess_weight(current_g=2904, birth_g=3300, age_days=3,
                      corrected_age_days=3, sex="boy")
    assert r.level == "red"


def test_dung_10_phan_tram_chua_phai_co_do():
    """Ngưỡng là 'trên 10%', không phải 'từ 10%'."""
    r = assess_weight(current_g=2970, birth_g=3300, age_days=3,
                      corrected_age_days=3, sex="boy")
    assert r.loss_pct == pytest.approx(10.0, abs=0.01)
    assert r.level == "green"


def test_ngay_14_chua_lay_lai_can_sinh_la_co_do():
    r = assess_weight(current_g=3250, birth_g=3300, age_days=14,
                      corrected_age_days=14, sex="boy")
    assert r.level == "red"
    assert "chưa lấy lại" in r.headline.lower()


def test_ngay_13_chua_toi_moc_14_ngay():
    r = assess_weight(current_g=3250, birth_g=3300, age_days=13,
                      corrected_age_days=13, sex="boy")
    assert r.level == "green"


def test_tang_can_tot_thi_co_percentile():
    r = assess_weight(current_g=3700, birth_g=3300, age_days=20,
                      corrected_age_days=20, sex="boy")
    assert r.level == "green"
    assert r.growth is not None
    assert "400g" in r.headline


def test_be_sinh_non_truoc_ngay_du_sinh_khong_vo():
    """Tuổi hiệu chỉnh âm: không tra được chuẩn WHO nhưng không được crash."""
    r = assess_weight(current_g=1800, birth_g=1700, age_days=12,
                      corrected_age_days=-44, sex="boy")
    assert r.level == "green"
    assert r.growth is None
