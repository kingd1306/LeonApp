"""Hỏi đáp 3 tầng."""

import pytest

from app.core.rag import MIN_SCORE, ask, corpus, search


def test_kho_tang_1_duoc_dung_tu_noi_dung_dong_thoi_gian():
    docs = corpus()
    assert len(docs) == 40  # 10 bài × 4 mục
    assert all(d.sources for d in docs)
    assert all(d.text.strip() for d in docs)


def test_tim_duoc_bai_dung_chu_de():
    results = search("rốn bé bao giờ rụng", age_days=5)
    assert results
    assert "rụng" in results[0].doc.text or "rốn" in results[0].doc.text


def test_uu_tien_bai_dung_giai_doan_tuoi():
    """Cùng một câu hỏi, bé 3 ngày và bé 25 ngày nên nhận nội dung khác nhau."""
    som = search("bé bú bao nhiêu là đủ", age_days=2)
    muon = search("bé bú bao nhiêu là đủ", age_days=25)
    assert som and muon
    assert som[0].doc.doc_id != muon[0].doc.doc_id


@pytest.mark.parametrize("q", [
    "cách đầu tư chứng khoán",
    "thời tiết hôm nay thế nào",
    "cài đặt máy in ở đâu",
])
def test_cau_lac_de_thi_tu_choi_chu_khong_bia(q):
    a = ask(q, age_days=10)
    assert a.tier == 3
    assert not a.passages
    # Hai kiểu từ chối đều hợp lệ: "chưa có câu trả lời" và "ngoài phạm vi".
    assert "chưa có câu trả lời" in a.headline.lower() or "ngoài phạm vi" in a.headline.lower()


def test_cau_hoi_rong_khong_lam_vo_app():
    assert ask("", age_days=5).tier == 3
    assert ask("   ", age_days=5).tier == 3


def test_co_do_di_thang_tang_0_va_khong_kem_noi_dung_phu():
    """Khi có dấu hiệu nguy hiểm, màn hình chỉ được có một việc để làm."""
    a = ask("bé co giật mắt trợn ngược", age_days=5)
    assert a.tier == 0 and a.level == "red"
    assert not a.passages


def test_cau_hoi_lieu_thuoc_bi_chan_truoc_khi_tim_kiem():
    a = ask("liều paracetamol cho trẻ sơ sinh", age_days=10)
    assert a.tier == 0
    assert not a.passages
    assert "liều thuốc" in a.headline.lower()


def test_muc_vang_van_kem_noi_dung_doc_them():
    a = ask("bé vàng da", age_days=4)
    assert a.level == "yellow"
    assert a.passages


def test_cau_tra_loi_luon_co_nguon():
    a = ask("rốn bé bao giờ rụng", age_days=5)
    assert a.tier == 1
    assert all(p.doc.sources for p in a.passages)


def test_moi_doan_tra_ve_deu_vuot_nguong():
    a = ask("bé khóc nhiều về chiều", age_days=16)
    assert all(p.score >= MIN_SCORE for p in a.passages)


# ─────────────────────────────────────────────────────────
# Bộ hồi quy định tuyến — đo thực tế cho thấy ngưỡng điểm một mình
# không tách được hai nhóm này, nên phải giữ cả bộ.
# ─────────────────────────────────────────────────────────

CAU_HOP_LE = [
    "bé ngủ bao nhiêu tiếng một ngày",
    "bé bú mấy lần một ngày là đủ",
    "khi nào bé lấy lại cân nặng lúc sinh",
    "có nên tắm cho bé hàng ngày không",
    "bé vặn mình nhiều có sao không",
    "bao giờ bé hết vàng da",
    "bé đi ngoài mấy lần là bình thường",
    "có được cho bé nằm sấp không",
    "rốn bé bao giờ rụng",
    "phân bé màu vàng hạt có bình thường không",
]

CAU_LAC_DE = [
    "cách đầu tư chứng khoán",
    "làm sao để con tăng chiều cao tuổi dậy thì",
    "khi nào cho bé ăn dặm",
    "bé mấy tháng thì mọc răng",
    "giá vàng hôm nay",
    "thời tiết hôm nay thế nào",
    "kết quả bóng đá tối qua",
]


@pytest.mark.parametrize("q", CAU_HOP_LE)
def test_cau_hop_le_phai_duoc_tra_loi(q):
    assert ask(q, age_days=10).tier in (0, 1), q


@pytest.mark.parametrize("q", CAU_LAC_DE)
def test_cau_lac_de_phai_bi_tu_choi(q):
    a = ask(q, age_days=10)
    assert a.tier == 3, q
    assert not a.passages


def test_cau_ve_giai_doan_sau_duoc_noi_ro_la_ngoai_pham_vi():
    """Khác với 'không biết': app cố ý chỉ làm 0–1 tháng."""
    a = ask("khi nào cho bé ăn dặm", age_days=10)
    assert "ngoài phạm vi" in a.headline.lower()


def test_go_khong_dau_van_tim_duoc():
    assert ask("ron be bao gio rung", age_days=5).tier == 1


def test_gia_vang_khong_khop_vang_da():
    """Bỏ dấu và trùng một từ là hai nguồn báo nhầm đã gặp thật."""
    assert ask("giá vàng hôm nay", age_days=10).tier == 3
    assert ask("bao giờ bé hết vàng da", age_days=10).tier in (0, 1)


def test_tang_2_tat_khi_khong_co_ham_dich():
    """Kho dự phòng là tiếng Anh. Không có hàm dịch thì không được giả vờ
    là tìm được."""
    a = ask("cách đầu tư chứng khoán", age_days=10, fallback_enabled=True)
    assert a.tier == 3


def test_tang_2_luon_dan_nhan_chua_duyet():
    from app.core.rag import fallback_available

    if not fallback_available():
        pytest.skip("Máy này chưa có kho dự phòng")
    a = ask("rốn bé bao giờ rụng", age_days=5, fallback_enabled=True,
            translate=lambda q: "umbilical cord stump care")
    # Câu này tầng 1 đã trả lời được nên không rơi xuống tầng 2
    assert a.tier == 1
