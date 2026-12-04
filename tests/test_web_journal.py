"""Nhật ký, tăng trưởng và hỏi đáp qua HTTP."""


def test_nut_bu_bat_dau_roi_ket_thuc_mot_cu(client, token):
    client.post(f"/b/{token}/bu", data={"client_uid": "a"})
    assert "Bú xong" in client.get(f"/b/{token}").text

    client.post(f"/b/{token}/bu", data={"client_uid": "b"})
    home = client.get(f"/b/{token}").text
    assert "Bú xong" not in home
    assert "1 cữ" in home


def test_bam_hai_lan_cung_client_uid_chi_ghi_mot_ban(client, token):
    """Mạng chập chờn lúc 3 giờ sáng làm người ta bấm lại. Không được
    biến cái đó thành hai cữ bú."""
    client.post(f"/b/{token}/bu", data={"client_uid": "x"})
    client.post(f"/b/{token}/bu", data={"client_uid": "x"})  # kết thúc cữ đang chạy
    client.post(f"/b/{token}/bu", data={"client_uid": "x"})  # trùng, bị bỏ qua
    assert "1 cữ" in client.get(f"/b/{token}").text


def test_nut_ngu_hoat_dong_nhu_dong_ho(client, token):
    client.post(f"/b/{token}/ngu", data={"client_uid": "s1"})
    assert "Bé dậy" in client.get(f"/b/{token}").text
    client.post(f"/b/{token}/ngu", data={"client_uid": "s2"})
    assert "Bé dậy" not in client.get(f"/b/{token}").text


def test_ghi_ta_roi_dem_vao_doi_chieu(client, token):
    for i in range(3):
        client.post(f"/b/{token}/ta",
                    data={"diaper_type": "both", "color": "yellow", "client_uid": f"t{i}"})
    home = client.get(f"/b/{token}").text
    assert "3 lần" in home


def test_mau_phan_bac_mau_hien_canh_bao_do_ngay_tren_trang_chinh(client, token):
    client.post(f"/b/{token}/ta",
                data={"diaper_type": "dirty", "color": "white", "client_uid": "w"})
    home = client.get(f"/b/{token}").text
    assert "Cần đi khám" in home
    assert "đường mật" in home


def test_xoa_mem_an_ban_ghi_khoi_nhat_ky(client, token):
    client.post(f"/b/{token}/ta",
                data={"diaper_type": "wet", "client_uid": "d1"})
    journal = client.get(f"/b/{token}/nhat-ky/ta").text
    assert "Tã" in journal

    import re
    rid = re.search(rf"/b/{token}/xoa/ta/(\d+)", journal).group(1)
    client.post(f"/b/{token}/xoa/ta/{rid}")
    assert "Chưa có bản ghi nào" in client.get(f"/b/{token}/nhat-ky").text


def test_khong_xoa_duoc_ban_ghi_cua_be_khac(client, token):
    from datetime import date, timedelta
    birth = (date.today() - timedelta(days=5)).isoformat()
    r = client.post("/tao-ho-so", data={
        "name": "Bé khác", "birth_date": birth, "birth_time": "08:00",
        "sex": "girl", "caregiver_name": "Bố"}, follow_redirects=False)
    other = r.headers["location"].split("/b/")[1].split("/")[0]

    client.post(f"/b/{other}/ta", data={"diaper_type": "wet", "client_uid": "o1"})
    import re
    rid = re.search(rf"/b/{other}/xoa/ta/(\d+)",
                    client.get(f"/b/{other}/nhat-ky/ta").text).group(1)

    assert client.post(f"/b/{token}/xoa/ta/{rid}").status_code == 404


def test_ghi_can_nang_roi_hien_phan_vi(client, token):
    client.post(f"/b/{token}/tang-truong",
                data={"weight_g": "3600", "client_uid": "g1"})
    page = client.get(f"/b/{token}/tang-truong").text
    assert "phân vị" in page
    assert "3600 g" in page


def test_sut_can_qua_nguong_hien_canh_bao_do(client, token):
    client.post(f"/b/{token}/tang-truong",
                data={"weight_g": "2900", "client_uid": "g2"})
    page = client.get(f"/b/{token}/tang-truong").text
    # Mức đỏ phải đọc được thành CHỮ, không chỉ là một chấm màu: ở chế độ ban
    # đêm mọi thứ đều ngả đỏ, và người mù màu đỏ–lục không phân biệt được chấm.
    assert "Đi khám" in page
    assert "chưa lấy lại cân nặng" in page.lower() or "sụt cân" in page.lower()


def test_hoi_dap_co_do_hien_canh_bao_truoc_moi_thu(client, token):
    r = client.post(f"/b/{token}/hoi", data={"question": "bé sốt 38 độ"})
    assert "CẤP CỨU" in r.text


def test_hoi_dap_tra_loi_tu_kho_va_trich_nguon(client, token):
    r = client.post(f"/b/{token}/hoi", data={"question": "rốn bé bao giờ rụng"})
    assert "nhs.uk" in r.text


def test_hoi_dap_tu_choi_cau_lac_de(client, token):
    r = client.post(f"/b/{token}/hoi", data={"question": "cách đầu tư chứng khoán"})
    text = r.text.lower()
    assert "chưa có câu trả lời" in text or "ngoài phạm vi" in text


def test_hoi_dap_khong_dua_lieu_thuoc(client, token):
    r = client.post(f"/b/{token}/hoi",
                    data={"question": "cho bé uống hạ sốt bao nhiêu ml"})
    assert "không đưa liều thuốc" in r.text.lower()
    assert "ml" not in r.text.split("bác sĩ")[0][-200:]


def test_cau_hoi_duoc_ghi_lai_de_biet_nen_viet_bai_gi(client, token):
    client.post(f"/b/{token}/hoi", data={"question": "cách đầu tư chứng khoán"})
    import app.db
    from sqlalchemy import select
    from app.models import QASession
    with app.db.SessionLocal() as s:
        rows = list(s.scalars(select(QASession)))
    assert len(rows) == 1
    assert rows[0].tier == 3
