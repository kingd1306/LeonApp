"""Đối chiếu nhật ký với khoảng bình thường theo ngày tuổi."""

import pytest

from app.core.journal import diaper_color_alerts, expectation, summarize


def test_quy_tac_ta_uot_tang_theo_ngay_roi_dung_o_6():
    assert expectation(0)["wet_diapers_min"] == 1
    assert expectation(2)["wet_diapers_min"] == 3
    assert expectation(5)["wet_diapers_min"] == 6
    assert expectation(29)["wet_diapers_min"] == 6


def test_ngoai_pham_vi_tra_ve_none():
    assert expectation(-1) is None
    assert expectation(999) is None
    assert summarize(age_days=999, feed_count=8, wet_count=6,
                     stool_count=3, sleep_seconds=0) is None


def _s(**kw):
    base = dict(age_days=5, feed_count=10, wet_count=6, stool_count=3,
                sleep_seconds=15 * 3600)
    base.update(kw)
    return summarize(**base)


def test_be_du_moi_chi_so_thi_xanh():
    assert _s().level == "green"


def test_it_ta_uot_thi_vang_chu_khong_do():
    """Ít tã là dấu hiệu cần xem lại, không phải cấp cứu — để mức đỏ
    cho những thứ thật sự phải đi viện trong đêm."""
    s = _s(wet_count=2)
    assert s.level == "yellow"
    assert next(m for m in s.metrics if m.key == "wet").level == "yellow"


def test_chua_ghi_gi_thi_khong_ket_luan():
    """Không có dữ liệu khác với có dữ liệu xấu. App không được dọa người
    chỉ vì họ chưa kịp ghi."""
    s = _s(feed_count=0, wet_count=0, stool_count=0, sleep_seconds=0)
    assert next(m for m in s.metrics if m.key == "feeds").level == "unknown"
    assert s.level != "red"


def test_ngu_ghi_thieu_khong_bi_bao_dong():
    """Không ai ghi hết được các giấc ngắn của trẻ sơ sinh."""
    s = _s(sleep_seconds=4 * 3600)
    assert next(m for m in s.metrics if m.key == "sleep").level == "unknown"


def test_gian_cu_di_ngoai_tu_tuan_4_la_binh_thuong():
    assert next(m for m in _s(age_days=25, stool_count=0).metrics
                if m.key == "stool").level == "green"


def test_di_ngoai_it_truoc_tuan_4_thi_canh_bao():
    assert next(m for m in _s(age_days=10, stool_count=0).metrics
                if m.key == "stool").level == "yellow"


@pytest.mark.parametrize("color", ["white", "red"])
def test_mau_phan_nguy_hiem_luon_ra_do(color):
    s = _s(stool_colors=[color])
    assert s.level == "red"
    assert s.alerts


def test_phan_su_den_nhung_ngay_dau_khong_bao_dong():
    assert not diaper_color_alerts(["black"], age_days=1)
    assert not diaper_color_alerts(["meconium"], age_days=0)


def test_phan_den_sau_khi_da_di_phan_vang_thi_bao_dong():
    assert diaper_color_alerts(["black"], age_days=10)


def test_canh_bao_khong_lap_lai():
    assert len(diaper_color_alerts(["white", "white", "white"], age_days=5)) == 1
