"""
Nhịp sinh hoạt gợi ý.

Phần lớn các bài ở đây kiểm RÀNG BUỘC AN TOÀN chứ không kiểm con số đẹp.
Một bảng giờ sai vài phút thì không ai chết; một bảng giờ bảo mẹ để bé ngủ
4 tiếng không bú trong tuần đầu thì có.
"""

import pytest

from app.core import routine as rt


def test_mot_vong_khong_bao_gio_dai_hon_nguong_danh_thuc():
    """Ngưỡng 3 giờ là mốc lâm sàng, không phải gợi ý.

    Bố mẹ đặt 8 cữ thì một vòng vừa đúng 3 giờ. Nhưng nếu có cách nào đó
    ra số cữ thấp hơn, vòng phải bị cắt chứ không được dài ra.
    """
    for ngay in range(0, 31):
        r = rt.suggest(ngay, feeds_per_day=8, regained_birth_weight=False)
        assert r is not None
        assert r.derived["max_gap_hours"] == 3, (
            f"ngày {ngay}: bé chưa lấy lại cân nặng mà không còn ngưỡng đánh thức"
        )
        assert r.cycle_minutes <= 180, f"ngày {ngay}: vòng {r.cycle_minutes} phút"


def test_da_lay_lai_can_nang_thi_bo_nguong_danh_thuc():
    """Bảng tham chiếu nói "sau đó để bé tự dậy" — app không được tự thêm
    một ngưỡng mà y tế không đặt ra."""
    r = rt.suggest(20, feeds_per_day=8, regained_birth_weight=True)
    assert r.derived["max_gap_hours"] is None


def test_chua_lay_lai_can_nang_thi_giu_nguong_du_da_qua_ngay_14():
    """Quy tắc gắn với CÂN NẶNG, không gắn với ngày. Bé 20 ngày tuổi chưa
    lấy lại cân nặng lúc sinh vẫn phải đánh thức bú — và đó đúng là bé đáng
    lo nhất."""
    r = rt.suggest(20, feeds_per_day=8, regained_birth_weight=False)
    assert r.derived["max_gap_hours"] == 3
    assert r.cycle_minutes <= 180


def test_khong_cho_dat_it_hon_so_cu_toi_thieu():
    r = rt.suggest(10, feeds_per_day=3)
    assert r.feeds_per_day >= rt.FEEDS_MIN
    assert r.notes, "phải nói rõ là app đã kéo số cữ lên"
    assert "cữ" in r.notes[0]


def test_khong_cho_dat_nhieu_hon_muc_tran():
    assert rt.suggest(10, feeds_per_day=40).feeds_per_day == rt.FEEDS_MAX


def test_thoi_gian_mot_cu_bi_gioi_han_hai_dau():
    assert rt.suggest(10, feed_minutes=1).feed_minutes == rt.FEED_MINUTES_MIN
    assert rt.suggest(10, feed_minutes=600).feed_minutes == rt.FEED_MINUTES_MAX


def test_tong_so_vong_bang_so_cu_bu():
    r = rt.suggest(12, feeds_per_day=10)
    assert len(r.cycles) == 10 == r.feeds_per_day


def test_moi_vong_deu_bat_dau_bang_cu_bu():
    r = rt.suggest(12)
    for c in r.cycles:
        assert c.blocks[0].kind == "bu"


def test_vong_dem_khong_co_phan_thuc():
    """Bú xong đặt ngủ lại luôn — NHS, giữ phòng tối và yên."""
    r = rt.suggest(12, anchor_minute=23 * 60)
    dem = [c for c in r.cycles if c.is_night]
    assert dem, "phải có vòng rơi vào ban đêm"
    for c in dem:
        assert [b.kind for b in c.blocks] == ["bu", "ngu"]


def test_vong_ban_ngay_co_du_ba_phan():
    r = rt.suggest(12, anchor_minute=8 * 60)
    ngay = [c for c in r.cycles if not c.is_night]
    assert ngay
    for c in ngay:
        assert [b.kind for b in c.blocks] == ["bu", "thuc", "ngu"]


def test_cac_phan_trong_mot_vong_cong_lai_dung_bang_do_dai_vong():
    r = rt.suggest(12, feeds_per_day=10)
    for c in r.cycles:
        assert sum(b.minutes for b in c.blocks) == r.cycle_minutes


def test_giac_ngu_khong_bao_gio_bi_cat_xuong_duoi_20_phut():
    """Vòng chật thì cắt phần thức, không cắt phần ngủ."""
    r = rt.suggest(12, feeds_per_day=12, feed_minutes=45)
    assert r.sleep_minutes >= 20
    assert r.awake_minutes >= 5


def test_dung_so_cu_that_cua_be_khi_co_nhat_ky():
    r = rt.suggest(12, observed_feeds=11, observed_feed_minutes=18)
    assert r.feeds_per_day == 11
    assert r.feed_minutes == 18
    assert "nhật ký" in r.derived["feeds_source"]


def test_khong_dung_so_cu_that_khi_be_dang_bu_it_hon_muc_toi_thieu():
    """Bé mới bú 4 cữ không có nghĩa là nên dựng lịch 4 cữ. Đó là lúc app
    phải gợi ý nhịp đúng, không phải chép lại cái sai."""
    r = rt.suggest(12, observed_feeds=4)
    assert r.feeds_per_day >= rt.FEEDS_MIN
    assert "mặc định" in r.derived["feeds_source"]


def test_chua_lay_lai_can_nang_thi_nhac_them():
    r = rt.suggest(5, feeds_per_day=8, regained_birth_weight=False)
    assert any("cân nặng lúc sinh" in n for n in r.notes)


def test_ngoai_pham_vi_tra_none():
    assert rt.suggest(400) is None
    assert rt.suggest(-1) is None


def test_vong_ke_tiep_quay_vong_qua_nua_dem():
    r = rt.suggest(12, anchor_minute=7 * 60, feeds_per_day=8)
    # 23:30 — đã qua vòng cuối trong ngày, phải quay về vòng đầu
    assert rt.next_up(r, 23 * 60 + 30) is not None


def test_phep_tinh_hien_ra_duoc_cho_bo_me_xem():
    """App nói nó tính thế nào. Không có dòng này thì bảng giờ là lời phán."""
    r = rt.suggest(12)
    for khoa in ("feeds_min", "feeds_max", "max_gap_hours",
                 "feeds_source", "feed_minutes_source"):
        assert khoa in r.derived


@pytest.mark.parametrize("ngay", range(0, 31))
def test_moi_ngay_tuoi_deu_dung_duoc_mot_nhip_hop_le(ngay):
    r = rt.suggest(ngay)
    assert r is not None
    assert rt.FEEDS_MIN <= r.feeds_per_day <= rt.FEEDS_MAX
    assert r.cycle_minutes > 0
    assert r.sleep_minutes > 0
    assert len(r.cycles) == r.feeds_per_day
