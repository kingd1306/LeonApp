"""Tiêm chủng qua tầng web."""

from datetime import date, timedelta

import pytest

from app.core import vaccination as vx


def test_trang_lich_mo_duoc_va_liet_ke_du_mui(client, token):
    r = client.get(f"/b/{token}/tiem-chung")
    assert r.status_code == 200
    for v in vx.schedule():
        assert v.name_vi in r.text
    assert "7 tuổi" not in r.text  # ngoài phạm vi


def test_be_moi_sinh_duoc_nhac_viem_gan_b_ngay_tren_trang_chinh(client, token):
    """Đây là lý do chức năng này tồn tại: cửa sổ 24 giờ, và app biết giờ sinh."""
    r = client.get(f"/b/{token}")
    assert "Viêm gan B sơ sinh" in r.text
    assert f"/b/{token}/tiem-chung" in r.text


def test_ghi_mui_da_tiem_roi_thi_het_nhac(client, token):
    hom_nay = date.today().isoformat()
    r = client.post(f"/b/{token}/tiem-chung/hepb-birth",
                    data={"given_at": hom_nay, "place": "BV Từ Dũ"},
                    follow_redirects=True)
    assert r.status_code == 200
    assert "BV Từ Dũ" in r.text
    assert "Đã tiêm" in r.text


def test_khong_ghi_duoc_ngay_tuong_lai(client, token):
    mai = (date.today() + timedelta(days=1)).isoformat()
    r = client.post(f"/b/{token}/tiem-chung/bcg", data={"given_at": mai})
    assert r.status_code == 400


def test_khong_ghi_duoc_ngay_truoc_khi_be_sinh(client, token):
    lau = (date.today() - timedelta(days=4000)).isoformat()
    r = client.post(f"/b/{token}/tiem-chung/bcg", data={"given_at": lau})
    assert r.status_code == 400


def test_mui_khong_co_that_tra_404(client, token):
    assert client.get(f"/b/{token}/tiem-chung/khong-co-mui-nay").status_code == 404
    assert client.post(f"/b/{token}/tiem-chung/khong-co-mui-nay",
                       data={"given_at": date.today().isoformat()}).status_code == 404


def test_mui_ngoai_pham_vi_cung_tra_404(client, token):
    """td là mũi 7 tuổi — có trong file dữ liệu nhưng ngoài phạm vi app."""
    assert client.get(f"/b/{token}/tiem-chung/td").status_code == 404


def test_xoa_duoc_ban_ghi_nham(client, token):
    hom_nay = date.today().isoformat()
    client.post(f"/b/{token}/tiem-chung/bcg", data={"given_at": hom_nay})
    r = client.post(f"/b/{token}/tiem-chung/bcg/xoa", follow_redirects=True)
    assert "Đã tiêm" not in r.text or "BCG" not in r.text


@pytest.mark.parametrize("vaccine_id", [v.id for v in vx.schedule()])
def test_moi_trang_chi_tiet_mo_duoc_va_noi_phong_benh_gi(client, token, vaccine_id):
    v = vx.get(vaccine_id)
    r = client.get(f"/b/{token}/tiem-chung/{vaccine_id}")
    assert r.status_code == 200
    assert v.name_vi in r.text
    assert v.spec_text[:40] in r.text
    assert "miễn phí" in r.text.lower()


def test_trang_chi_tiet_so_ca_mac_luon_kem_boi_canh_lich_su(client, token):
    """Chỉ hiện số ca năm gần nhất là biến dữ liệu thành lý lẽ CHỐNG tiêm."""
    r = client.get(f"/b/{token}/tiem-chung/measles-1")
    assert "Nhiều nhất" in r.text
    assert "Ít nhất từng đạt" in r.text
    assert "Gần nhất" in r.text
    assert "được báo cáo" in r.text  # không phải số ca thật


def test_trang_chi_tiet_co_ti_le_tiem_cua_viet_nam(client, token):
    r = client.get(f"/b/{token}/tiem-chung/hepb-birth")
    assert "Bao nhiêu trẻ Việt Nam được tiêm" in r.text


def test_khong_co_gia_tien_o_bat_ky_dau(client, token):
    """Quyết định của dự án: không lưu giá, không nêu tên thương hiệu.
    Toàn bộ lịch là TCMR miễn phí, và đó mới là thông tin đáng nói."""
    trang = [client.get(f"/b/{token}/tiem-chung").text]
    trang += [client.get(f"/b/{token}/tiem-chung/{v.id}").text for v in vx.schedule()]
    for text in trang:
        for cam in ("VNĐ", "đồng/mũi", "Giá:", "giá tiêm", "VNVC", "Long Châu"):
            assert cam not in text


def test_app_noi_ro_la_khong_chon_vac_xin_ho(client, token):
    r = client.get(f"/b/{token}/tiem-chung")
    assert "không chọn vắc-xin hộ" in r.text.lower()


def test_trang_lich_noi_ro_van_de_hieu_luc_phap_ly(client, token):
    r = client.get(f"/b/{token}/tiem-chung")
    assert "13/2026" in r.text or "52/2025" in r.text


def test_be_duoi_1_thang_van_duoc_canh_bao_sot_38_do_sau_tiem(client, token):
    """Phản ứng vắc-xin thông thường cho phép sốt tới 39°C — nhưng bé dưới
    1 tháng sốt 38°C vẫn là cấp cứu. Hai quy tắc này va nhau, và app phải
    nói rõ quy tắc nào thắng."""
    r = client.get(f"/b/{token}/tiem-chung/bcg")
    assert "38" in r.text and "cấp cứu" in r.text


def test_lich_tiem_xep_theo_thu_tu_thoi_gian(client, token):
    """Mũi 24 giờ đầu phải nằm trên cùng.

    Trang này gom các mũi theo mốc tuổi. Jinja `groupby` tự sắp xếp theo thứ
    được gom, nên gom theo NHÃN sẽ sắp theo bảng chữ cái: "12 tháng tuổi"
    đứng trước "2 tháng tuổi", và "Trong 24 giờ đầu sau sinh" rơi xuống cuối
    trang. Mũi đó là viêm gan B sơ sinh, cửa sổ chỉ 24 giờ — đẩy nó xuống
    cuối là hỏng đúng chỗ quan trọng nhất.
    """
    page = client.get(f"/b/{token}/tiem-chung").text
    vi_tri = [page.find(m) for m in (
        "Trong 24 giờ đầu sau sinh",
        "2 tháng tuổi",
        "12 tháng tuổi",
        # Phải đủ dài để không trùng với tiêu đề "Toàn bộ lịch 0–24 tháng"
        "24 tháng (1 năm sau mũi 1)",
    )]
    assert all(v > 0 for v in vi_tri), f"Thiếu mốc tuổi trên trang: {vi_tri}"
    assert vi_tri == sorted(vi_tri), (
        "Các mốc tuổi không xếp theo thứ tự thời gian: " + str(vi_tri)
    )
