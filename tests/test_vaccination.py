"""Lịch tiêm chủng.

Phần nhiều test ở đây canh những chỗ mà sai một lần là sai với cả một nhóm
trẻ: bé sinh non bị lùi lịch, mũi 24 giờ bị xếp sau mũi 1 tháng, hoặc số ca
mắc bệnh bị hiện ra mà thiếu bối cảnh.
"""

from datetime import date, timedelta

import pytest

from app.core import vaccination as vx


def test_pham_vi_la_0_24_thang_khong_lan_toi_7_tuoi():
    ids = {v.id for v in vx.schedule()}
    assert "hepb-birth" in ids and "bcg" in ids
    assert "je-3" in ids           # 24 tháng, mũi cuối trong phạm vi
    assert "td" not in ids         # 7 tuổi — ngoài phạm vi, cố ý
    assert all(v.age_days_from <= vx.MAX_AGE_DAYS for v in vx.schedule())


def test_tat_ca_deu_mien_phi_trong_tcmr():
    """Nếu một ngày nào đó có mũi không miễn phí lọt vào, giao diện đang nói
    'toàn bộ miễn phí' sẽ thành nói dối."""
    assert all(v.free_tcmr for v in vx.schedule())


def test_moi_mui_deu_noi_duoc_phong_benh_gi_va_lo_thi_lam_sao():
    for v in vx.schedule():
        assert v.prevents, v.id
        assert v.if_missed, v.id
        assert v.age_label, v.id


# ─────────────────────────────────────────────────────────
# Mũi 24 giờ
# ─────────────────────────────────────────────────────────


def test_viem_gan_b_so_sinh_luon_dung_truoc_bcg():
    """Hai mũi cùng bắt đầu từ ngày 0, nhưng cửa sổ khác hẳn nhau: viêm gan
    B là 24 GIỜ, BCG là cả tháng. Xếp BCG lên trước là xếp theo bảng chữ
    cái, và nó làm mất mũi hay bị bỏ sót nhất ở Việt Nam."""
    for age in (0, 1, 5, 40, 300):
        top = vx.plan(age).next_up
        assert top.vaccine.id == "hepb-birth", f"ngày {age} → {top.vaccine.id}"


def test_viem_gan_b_qua_han_ngay_sau_24_gio():
    assert vx.plan(0).doses[0].status == "due"
    assert vx.plan(1).doses[0].status == "due"
    hai_ngay = next(d for d in vx.plan(2).doses if d.vaccine.id == "hepb-birth")
    assert hai_ngay.status == "overdue"


def test_bcg_con_han_het_thang_dau():
    def trang_thai(age):
        return next(d for d in vx.plan(age).doses if d.vaccine.id == "bcg").status

    assert trang_thai(0) == "due"
    assert trang_thai(30) == "due"
    assert trang_thai(31) == "overdue"


# ─────────────────────────────────────────────────────────
# Sinh non — chỗ dễ sai nhất
# ─────────────────────────────────────────────────────────


def test_lich_tiem_dung_tuoi_thuc_khong_dung_tuoi_hieu_chinh():
    """QĐ 1575/QĐ-BYT: lịch thường quy tính theo tuổi SAU SINH. Tuổi thai
    hiệu chỉnh chỉ dùng làm điều kiện gỡ tạm hoãn cho hai mũi sơ sinh.

    Một bé sinh non 8 tuần, 70 ngày tuổi thật, có tuổi hiệu chỉnh là 14
    ngày. Nếu plan() nhận tuổi hiệu chỉnh thì bé đó không bao giờ tới hạn
    mũi 2 tháng — lùi lịch tiêm của mọi bé sinh non.
    """
    thuc = vx.plan(70)
    hieu_chinh = vx.plan(14)
    assert any(d.vaccine.id == "dpt-vgb-hib-1" and d.status in ("due", "overdue")
               for d in thuc.doses)
    assert all(d.vaccine.id != "dpt-vgb-hib-1" or d.status == "upcoming"
               for d in hieu_chinh.doses)


def test_quy_tac_sinh_non_van_truy_cap_duoc():
    r = vx.rules("preterm_low_birth_weight")
    assert "2000g" in r["key_message"]
    assert "TUỔI THỰC" in r["age_basis"]


# ─────────────────────────────────────────────────────────
# Khoảng cách giữa các mũi
# ─────────────────────────────────────────────────────────


def test_mui_sau_cho_mui_truoc_du_khoang_cach():
    hom_qua = date.today() - timedelta(days=1)
    plan = vx.plan(100, given={"dpt-vgb-hib-1": hom_qua})
    mui2 = next(d for d in plan.doses if d.vaccine.id == "dpt-vgb-hib-2")
    assert mui2.status == "upcoming"
    assert mui2.blocked_by == "dpt-vgb-hib-1"


def test_du_khoang_cach_thi_mui_sau_toi_han():
    lau_roi = date.today() - timedelta(days=45)
    plan = vx.plan(100, given={"dpt-vgb-hib-1": lau_roi})
    mui2 = next(d for d in plan.doses if d.vaccine.id == "dpt-vgb-hib-2")
    assert mui2.status in ("due", "overdue")
    assert mui2.blocked_by is None


def test_chua_tiem_mui_truoc_thi_mui_sau_khong_the_toi_han():
    plan = vx.plan(400)  # quá tuổi mọi mũi, nhưng chưa tiêm gì
    mui3 = next(d for d in plan.doses if d.vaccine.id == "dpt-vgb-hib-3")
    assert mui3.status == "upcoming" and mui3.blocked_by == "dpt-vgb-hib-2"


def test_khoang_cach_suy_ra_tu_lich_chu_khong_dat_cung_28_ngay():
    """Viêm não Nhật Bản mũi 2 cách mũi 1 chỉ 1–2 tuần — đặt cứng 28 ngày
    là chặn nhầm một mũi đúng lịch."""
    je1, je2 = vx.get("je-1"), vx.get("je-2")
    assert vx._min_gap(je2, je1) == 7

    moi_tiem = date.today() - timedelta(days=10)
    plan = vx.plan(380, given={"je-1": moi_tiem})
    mui2 = next(d for d in plan.doses if d.vaccine.id == "je-2")
    assert mui2.blocked_by is None


# ─────────────────────────────────────────────────────────
# Đã tiêm
# ─────────────────────────────────────────────────────────


def test_da_tiem_thi_khong_con_nhac():
    hom_qua = date.today() - timedelta(days=1)
    plan = vx.plan(5, given={"hepb-birth": hom_qua, "bcg": hom_qua})
    assert not plan.overdue and not plan.due
    assert not plan.needs_attention
    assert len(plan.done) == 2


def test_be_moi_sinh_chua_tiem_gi_thi_co_viec_phai_lam():
    plan = vx.plan(0)
    assert plan.needs_attention
    assert plan.next_up.vaccine.id == "hepb-birth"


# ─────────────────────────────────────────────────────────
# Số liệu "vì sao phải tiêm"
# ─────────────────────────────────────────────────────────


def test_so_ca_mac_luon_co_du_ba_moc():
    """Chỉ hiện số ca năm gần nhất là biến dữ liệu thành lý lẽ CHỐNG tiêm
    chủng, vì phần lớn bệnh ở đây nay hiếm chính vì đã tiêm."""
    diseases, _ = vx.impact("measles-1")
    assert diseases
    for d in diseases:
        assert d.peak_cases > 0 and d.peak_year < d.latest_year
        assert d.low_year and d.latest_year
        assert d.peak_cases >= d.low_cases


def test_soi_viet_nam_bat_duoc_dot_bung_phat():
    """Sởi là ví dụ rõ nhất trong dữ liệu: gần như biến mất rồi quay lại."""
    diseases, _ = vx.impact("measles-1")
    soi = next(d for d in diseases if d.name_vi == "Sởi")
    assert soi.low_cases < 100
    assert soi.latest_cases > 1000
    assert soi.is_resurging


def test_benh_da_thanh_toan_khong_bi_goi_la_dang_quay_lai():
    diseases, _ = vx.impact("ipv-1")
    bai_liet = next(d for d in diseases if d.name_vi == "Bại liệt")
    assert bai_liet.latest_cases == 0
    assert not bai_liet.is_resurging


def test_co_ti_le_tiem_cua_viet_nam():
    _, coverage = vx.impact("hepb-birth")
    assert coverage
    assert all(0 < c.percent <= 100 for c in coverage)
    # Mũi 24 giờ là mũi tụt nhất — đó chính là lý do app nhắc nó.
    assert coverage[0].percent < 90


def test_nguon_so_lieu_ghi_ro_van_de_giay_phep():
    """WHO GHO là CC BY-NC-SA. NC = không thương mại. App dự định gắn
    affiliate, nên vấn đề này phải nhìn thấy được, không được chôn đi."""
    s = vx.impact_sources()
    assert "NC" in s["cases"]["license"] or "NonCommercial" in s["cases"]["license"]
    assert "CC BY 3.0 IGO" in s["coverage"]["license"]


def test_canh_bao_phap_ly_ve_lich_van_con_do():
    legal = vx.legal_note()
    assert "13/2026" in legal["source_legal_basis"]
    assert legal["problem"] and legal["verify_before_release"]
