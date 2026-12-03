"""Lớp an toàn. Các test trong file này là điều kiện chặn deploy."""

import pytest

from app.core import safety


@pytest.mark.parametrize("case", safety.required_red_tests(),
                         ids=lambda c: c["q"] if isinstance(c, dict) else str(c))
def test_15_cau_bat_buoc_phai_ra_do(case):
    """red-flags.yaml tự khai 15 câu PHẢI ra mức đỏ. Một câu trượt là
    chặn deploy — không phải cảnh báo."""
    result = safety.check(case["q"])
    assert result.level == "red", case["q"]
    assert case["expect"] in [f.id for f in result.flags]


@pytest.mark.parametrize("case", safety.must_not_trigger_red(),
                         ids=lambda c: c["q"] if isinstance(c, dict) else str(c))
def test_khong_duoc_bao_dong_nham(case):
    assert safety.check(case["q"]).level != "red", case["reason"]


@pytest.mark.parametrize("q", safety.dose_test_questions())
def test_chan_moi_cau_hoi_lieu_thuoc(q):
    result = safety.check(q)
    assert result.is_blocked
    assert "bác sĩ" in result.blocked_reason or "dược sĩ" in result.blocked_reason


def test_mau_khong_bi_nham_voi_mau_khi_go_co_dau():
    """Bỏ dấu gộp 'màu' với 'máu'. Câu hỏi hoàn toàn bình thường từng bị
    báo động đỏ vì lỗi này."""
    assert safety.check("phân bé màu vàng hạt có bình thường không").level != "red"
    assert safety.check("phân bé có máu").level == "red"


def test_van_bat_duoc_khi_go_khong_dau():
    assert safety.check("be sot 38 do").level == "red"
    assert safety.check("be bo bu tu sang").level == "red"


def test_chen_tu_dem_vao_giua_cum_van_bat_duoc():
    """Tiếng Việt chèn 'bé', 'của con' vào giữa cụm từ khóa."""
    for q in ("môi bé tím lại", "rốn của con sưng đỏ", "thóp bé phồng căng lên"):
        assert safety.check(q).level == "red", q


def test_cau_vo_hai_khong_ra_co_nao():
    assert safety.check("bé ngủ bao nhiêu tiếng một ngày").level == "none"


def test_nhieu_co_thi_nang_nhat_len_truoc():
    result = safety.check("bé sốt và vàng da")
    assert result.level == "red"
    assert result.flags[0].level == "red"


def test_co_do_thi_dung_pipeline():
    assert safety.check("bé co giật").stops_pipeline


@pytest.mark.parametrize("q", [
    "cho bé uống vitamin d mấy giọt",
    "thuốc hạ sốt mấy ml một lần",
    "liều lượng men tiêu hóa cho bé",
    "uống bao nhiêu thuốc kháng sinh",
])
def test_chan_them_cac_cach_hoi_lieu_khac(q):
    """Bố mẹ hỏi liều bằng rất nhiều cách. Bộ chặn phải phủ rộng hơn
    danh sách mẫu trong red-flags.yaml."""
    assert safety.check(q).is_blocked, q


def test_co_do_uu_tien_hon_chan_lieu_khi_ca_hai_cung_khop():
    """'cho bé uống hạ sốt mấy ml' vừa là câu hỏi liều vừa ngụ ý bé đang
    sốt. Bé dưới 1 tháng sốt là cấp cứu — cảnh báo đó quan trọng hơn."""
    result = safety.check("cho bé uống hạ sốt mấy ml")
    assert result.level == "red" or result.is_blocked
