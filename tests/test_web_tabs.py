"""Thanh tab, ghi giờ hai kiểu, và sửa giờ đã ghi."""

from datetime import date, datetime, timedelta

import pytest

from app.core import clock

TABS = ["tong-quan", "nhat-ky", "tang-truong", "tiem-chung", "hoi", "tai-khoan"]


@pytest.mark.parametrize("duong_dan", ["", "/nhat-ky", "/tang-truong", "/tiem-chung", "/hoi", "/tai-khoan"])
def test_moi_tab_deu_mo_duoc_va_deu_co_thanh_tab(client, token, duong_dan):
    r = client.get(f"/b/{token}{duong_dan}")
    assert r.status_code == 200
    for t in TABS:
        assert f'class="tab' in r.text
    # Thanh tab phải dẫn tới cả năm chỗ, từ bất cứ trang nào
    for href in ["", "/nhat-ky", "/tang-truong", "/tiem-chung", "/hoi", "/tai-khoan"]:
        assert f'href="/b/{token}{href}"' in r.text


def test_tab_dang_mo_duoc_danh_dau(client, token):
    assert 'aria-current="page"' in client.get(f"/b/{token}/nhat-ky").text


def test_trang_nhat_ky_co_du_nam_o_chon(client, token):
    page = client.get(f"/b/{token}/nhat-ky").text
    for name in ("Bú", "Ngủ", "Tã", "Tummy time", "Hoạt động"):
        assert name in page
    for kind in ("bu", "ngu", "ta", "tummy"):
        assert f"/b/{token}/nhat-ky/{kind}" in page


def test_hoat_dong_noi_thang_la_chua_lam(client, token):
    r = client.get(f"/b/{token}/nhat-ky/hoat-dong")
    assert r.status_code == 200
    assert "chưa làm" in r.text.lower()


def test_loai_khong_co_that_thi_404(client, token):
    assert client.get(f"/b/{token}/nhat-ky/khong-co-loai-nay").status_code == 404


# ── Tummy time ────────────────────────────────────────────────────

def test_tummy_time_bat_roi_tat(client, token):
    client.post(f"/b/{token}/tummy", data={"client_uid": "t1"})
    page = client.get(f"/b/{token}/nhat-ky/tummy").text
    assert "Kết thúc" in page

    client.post(f"/b/{token}/tummy", data={"client_uid": "t2"})
    page = client.get(f"/b/{token}/nhat-ky/tummy").text
    assert "Bắt đầu ngay bây giờ" in page


def test_tummy_time_hien_trong_nhat_ky_chung(client, token):
    client.post(f"/b/{token}/tummy", data={"client_uid": "t1"})
    assert "Tummy time" in client.get(f"/b/{token}/nhat-ky").text


# ── Nhập giờ bằng tay ─────────────────────────────────────────────

def _hom_nay_luc(gio: str) -> str:
    return f"{date.today().isoformat()}T{gio}"


def test_nhap_tay_ghi_dung_khoang_thoi_gian(client, token):
    client.post(f"/b/{token}/ghi/bu", data={
        "bat_dau": _hom_nay_luc("02:00"), "ket_thuc": _hom_nay_luc("02:25"),
    })
    assert "25 phút" in client.get(f"/b/{token}/nhat-ky/bu").text


def test_nhap_tay_de_trong_gio_ket_thuc_thi_la_dang_dien_ra(client, token):
    client.post(f"/b/{token}/ghi/ngu", data={"bat_dau": _hom_nay_luc("01:00")})
    assert "đang diễn ra" in client.get(f"/b/{token}/nhat-ky/ngu").text.lower()


def test_gio_ket_thuc_truoc_gio_bat_dau_bi_tu_choi(client, token):
    r = client.post(f"/b/{token}/ghi/bu", data={
        "bat_dau": _hom_nay_luc("05:00"), "ket_thuc": _hom_nay_luc("04:00"),
    })
    assert r.status_code == 400


def test_thieu_gio_bat_dau_bi_tu_choi(client, token):
    assert client.post(f"/b/{token}/ghi/bu", data={"bat_dau": ""}).status_code == 400


# ── Múi giờ ───────────────────────────────────────────────────────

def test_gio_nhap_vao_duoc_hieu_la_gio_viet_nam(client, token):
    """Gõ "02:30" phải ra "02:30", không phải 09:30.

    Đây là lỗi mà việc cho nhập tay làm lộ ra: database lưu UTC, bố mẹ sống
    ở Asia/Ho_Chi_Minh. Nếu app đọc "02:30" thành 02:30 UTC thì cữ bú lúc
    rạng sáng nhảy sang 09:30 sáng — và nhảy luôn sang ngày hôm sau trong
    phần đối chiếu 24 giờ.
    """
    client.post(f"/b/{token}/ghi/bu", data={
        "bat_dau": _hom_nay_luc("02:30"), "ket_thuc": _hom_nay_luc("03:00"),
    })
    page = client.get(f"/b/{token}/nhat-ky/bu").text
    assert "02:30" in page
    assert "09:30" not in page


def test_gio_luu_trong_database_van_la_utc(client, token):
    """Hiển thị theo giờ Việt Nam, nhưng lưu vẫn phải là UTC — nếu không,
    đổi múi giờ một lần là toàn bộ dữ liệu cũ sai."""
    from sqlalchemy import select
    import app.db
    from app.models import FeedingRecord

    client.post(f"/b/{token}/ghi/bu", data={"bat_dau": _hom_nay_luc("02:30")})
    with app.db.SessionLocal() as s:
        rec = s.scalars(select(FeedingRecord)).first()
    utc = clock.as_utc(rec.started_at)
    vn = clock.to_local(utc, "Asia/Ho_Chi_Minh")
    assert vn.hour == 2 and vn.minute == 30
    assert utc.hour == 19 and utc.minute == 30   # 02:30 +07 = 19:30 hôm trước


# ── Sửa giờ ───────────────────────────────────────────────────────

def test_sua_lai_gio_da_ghi(client, token):
    import re
    client.post(f"/b/{token}/bu", data={"client_uid": "x"})
    page = client.get(f"/b/{token}/nhat-ky/bu").text
    rid = re.search(rf"/b/{token}/sua/bu/(\d+)", page).group(1)

    client.post(f"/b/{token}/sua/bu/{rid}", data={
        "bat_dau": _hom_nay_luc("04:05"), "ket_thuc": _hom_nay_luc("04:35"),
    })
    page = client.get(f"/b/{token}/nhat-ky/bu").text
    assert "04:05" in page
    assert "30 phút" in page


def test_khong_sua_duoc_ban_ghi_cua_be_khac(client, token):
    import re
    client.post(f"/b/{token}/bu", data={"client_uid": "x"})
    page = client.get(f"/b/{token}/nhat-ky/bu").text
    rid = re.search(rf"/b/{token}/sua/bu/(\d+)", page).group(1)

    r = client.post("/tao-ho-so", data={
        "name": "Bé Khác", "birth_date": date.today().isoformat(),
        "birth_time": "08:00", "sex": "girl", "caregiver_name": "Mẹ",
    }, follow_redirects=False)
    other = r.headers["location"].split("/b/")[1].split("/")[0]

    assert client.post(f"/b/{other}/sua/bu/{rid}", data={
        "bat_dau": _hom_nay_luc("04:05")}).status_code == 404


# ── Tab Tài khoản ────────────────────────────────────────────────

def test_tai_khoan_co_link_va_nut_doi_ma(client, token):
    page = client.get(f"/b/{token}/tai-khoan").text
    assert f"/b/{token}" in page
    assert "/doi-ma" in page
    assert "chìa khóa" in page


def test_duong_dan_lien_ket_cu_van_mo_duoc(client, token):
    r = client.get(f"/b/{token}/lien-ket", follow_redirects=True)
    assert r.status_code == 200
    assert "Tài khoản" in r.text


def test_sua_ngay_sinh_doi_luon_ngay_tuoi(client, token):
    moi = date.today() - timedelta(days=3)
    client.post(f"/b/{token}/ho-so", data={
        "name": "Leon", "birth_date": moi.isoformat(), "birth_time": "08:00",
        "birth_weight_g": "3300",
    })
    assert "3 ngày tuổi" in client.get(f"/b/{token}").text


# ── Lịch sinh hoạt ───────────────────────────────────────────────

def test_lich_sinh_hoat_mo_duoc_va_co_canh_bao_truoc_bang_gio(client, token):
    page = client.get(f"/b/{token}/lich-sinh-hoat").text
    assert "Lịch sinh hoạt" in page
    # Câu quan trọng nhất phải đứng TRƯỚC bảng giờ, không nằm dưới chân trang
    vi_tri_canh_bao = page.find("không phải đồng hồ")
    vi_tri_bang = page.find("Cả ngày, bắt đầu từ")
    assert 0 < vi_tri_canh_bao < vi_tri_bang


def test_lich_sinh_hoat_khong_bao_gio_bao_nhin_bu(client, token):
    """App không được nói câu nào kiểu "chưa tới giờ, đợi thêm"."""
    page = client.get(f"/b/{token}/lich-sinh-hoat").text.lower()
    for cam in ("chưa tới giờ", "đợi tới giờ", "chưa đến giờ bú"):
        assert cam not in page
    assert "bé đói thì cho bú" in page


def test_tu_chinh_roi_quay_ve_mac_dinh(client, token):
    client.post(f"/b/{token}/lich-sinh-hoat", data={
        "feeds_per_day": "9", "feed_minutes": "20", "start_time": "06:30",
    })
    page = client.get(f"/b/{token}/lich-sinh-hoat").text
    assert "06:30" in page
    assert "bạn tự đặt" in page

    client.post(f"/b/{token}/lich-sinh-hoat/mac-dinh")
    assert "bạn tự đặt" not in client.get(f"/b/{token}/lich-sinh-hoat").text


def test_dat_so_cu_qua_thap_thi_app_keo_len_va_noi_ro(client, token):
    client.post(f"/b/{token}/lich-sinh-hoat", data={"feeds_per_day": "4"})
    page = client.get(f"/b/{token}/lich-sinh-hoat").text
    assert "App đã tự chỉnh vài chỗ" in page


def test_tong_quan_va_nhat_ky_deu_co_duong_vao_lich(client, token):
    for p in ("", "/nhat-ky"):
        assert f"/b/{token}/lich-sinh-hoat" in client.get(f"/b/{token}{p}").text


def test_tang_truong_co_tab_rieng(client, token):
    """Trước đây Tăng trưởng nằm lẫn trong Tổng quan và không ai tìm ra.

    Phân loại cho gọn mà người dùng không tìm được thì phân loại đó hỏng —
    cân nặng là thứ bố mẹ lần đầu lo nhất, nó phải có ô riêng trên thanh tab.
    """
    for duong_dan in ("", "/nhat-ky", "/tai-khoan"):
        page = client.get(f"/b/{token}{duong_dan}").text
        assert f'href="/b/{token}/tang-truong"' in page
        assert "Tăng trưởng" in page


def test_dang_o_trang_tang_truong_thi_tab_do_sang(client, token):
    page = client.get(f"/b/{token}/tang-truong").text
    import re
    tab_dang_mo = re.search(r'class="tab on"[^>]*href="([^"]+)"', page)
    assert tab_dang_mo, "không tab nào được đánh dấu đang mở"
    assert tab_dang_mo.group(1).endswith("/tang-truong")
