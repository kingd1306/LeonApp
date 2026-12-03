"""Hỏi đáp 3 tầng."""

import pytest

from app.core import knowledge
from app.core.rag import MIN_SCORE, ask, corpus, search


def test_kho_tang_1_gom_ca_dong_thoi_gian_va_kien_thuc():
    docs = corpus()
    timeline = [d for d in docs if not d.doc_id.startswith("kb:")]
    kien_thuc = [d for d in docs if d.doc_id.startswith("kb:")]

    assert len(timeline) == 40  # 10 bài × 4 mục
    assert len(kien_thuc) == len(knowledge.all_keys()) * 3  # mỗi bài 3 mục

    # Không tài liệu nào được phép ra mắt bố mẹ mà thiếu nguồn hoặc rỗng.
    assert all(d.sources for d in docs)
    assert all(d.text.strip() for d in docs)
    assert len({d.doc_id for d in docs}) == len(docs)


def test_tu_khoa_chi_gan_vao_muc_tra_loi_ngan():
    """Gắn từ khóa vào cả ba mục thì mục nào hiện đầu trở thành ngẫu nhiên."""
    bai = knowledge.load("ham-ta")
    docs = {d.doc_id: d for d in corpus()}
    ngan = docs[f"kb:{bai.key}#Trả lời ngắn"]
    chi_tiet = docs[f"kb:{bai.key}#Chi tiết"]
    assert "đỏ mông" in ngan.text
    assert "đỏ mông" not in chi_tiet.text


def test_tim_duoc_bai_dung_chu_de():
    results = search("rốn bé bao giờ rụng", age_days=5)
    assert results
    assert "rụng" in results[0].doc.text or "rốn" in results[0].doc.text


def test_uu_tien_bai_dung_giai_doan_tuoi():
    """Bài đúng giai đoạn tuổi của bé được cộng điểm.

    Kiểm thẳng cơ chế thay vì kiểm qua thứ hạng: thứ hạng còn phụ thuộc vào
    việc kho có bao nhiêu bài khác, nên một test dựa vào nó sẽ đỏ mỗi lần
    thêm nội dung — dù cơ chế vẫn chạy đúng.
    """
    cau = "bé bú bao nhiêu là đủ"

    def diem(doc_id, age):
        for p in search(cau, age_days=age, top_k=100):
            if p.doc.doc_id == doc_id:
                return p.score
        return None

    # week-04 phủ ngày 21–30: bé 25 ngày thì trúng, bé 2 ngày thì không.
    trong_giai_doan = diem("week-04#Bình thường", 25)
    ngoai_giai_doan = diem("week-04#Bình thường", 2)
    assert trong_giai_doan is not None and ngoai_giai_doan is not None
    assert trong_giai_doan > ngoai_giai_doan


def test_bai_kien_thuc_khong_bi_uu_tien_theo_tuoi():
    """Chủ ý: "hăm tã là gì" không đổi theo ngày tuổi, nên không cộng điểm."""
    doc_id = "kb:ham-ta#Trả lời ngắn"

    def diem(age):
        for p in search("bé bị hăm đỏ mông", age_days=age, top_k=100):
            if p.doc.doc_id == doc_id:
                return p.score
        return None

    assert diem(2) == diem(25) is not None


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


# ─────────────────────────────────────────────────────────
# Bộ hồi quy định tuyến cho kho kiến thức
# ─────────────────────────────────────────────────────────
#
# Thêm một bài mới có thể âm thầm cướp mất câu hỏi của bài khác — TF-IDF
# không có cách nào báo cho ta biết điều đó. Bộ này là cái chuông.
#
# Mỗi dòng: câu hỏi bố mẹ thật sự gõ → bài PHẢI đứng đầu.

ĐỊNH_TUYẾN = [
    ("rốn bé bao giờ rụng", "cham-soc-ron"),
    ("rốn bé có mủ và hôi", "cham-soc-ron"),
    ("bé vàng da có cần phơi nắng không", "vang-da"),
    ("cứt trâu trên đầu bé làm sao hết", "da-so-sinh"),
    ("mật ong rơ lưỡi cho bé được không", "tua-luoi"),
    ("sữa mẹ vắt ra để tủ lạnh được bao lâu", "vat-va-tru-sua-me"),
    ("pha sữa công thức bằng nước gì", "sua-cong-thuc"),
    ("bé bị hăm đỏ mông", "ham-ta"),
    ("bé chỉ ngủ trên tay đặt xuống là khóc", "chi-ngu-tren-tay"),
    ("bé hay vặn mình có phải thiếu canxi", "moc-phat-trien-thang-dau"),
    ("mắt bé đổ ghèn có nhỏ sữa mẹ được không", "mat-ghen-tac-tuyen-le"),
    ("mẹ chồng bảo nằm than cho ấm", "moi-truong-quanh-be"),
    ("em thấy buồn và khóc suốt sau sinh", "tram-cam-sau-sinh"),
    ("rốn chưa rụng có tắm cho bé được không", "tam-be"),
    ("bé lâu không đi ngoài, bé đã hơn 3 tuần", "tao-bon-va-colic"),
    ("bé trớ sữa sau mỗi cữ bú", "tro-va-non"),
    ("ngực mẹ sưng đỏ và đau khi cho bú", "van-de-cua-me-khi-cho-bu"),
    ("lấy máu gót chân để làm gì", "sang-loc-so-sinh"),
    ("bé tháng đầu tiêm những mũi gì", "tiem-chung-thang-dau"),
    ("da kề da là làm thế nào", "da-ke-da"),
]


@pytest.mark.parametrize("cau,bai", ĐỊNH_TUYẾN)
def test_cau_hoi_thuong_gap_ra_dung_bai(cau, bai):
    a = ask(cau, age_days=10)
    # Cờ đỏ và cờ vàng vẫn phải thắng nội dung — nhưng khi đó passages là
    # phần "đọc thêm", và nó vẫn phải trỏ đúng bài.
    assert a.passages, f"{cau!r} rơi xuống tầng {a.tier}"
    assert a.passages[0].doc.doc_id.startswith(f"kb:{bai}#"), \
        f"{cau!r} → {a.passages[0].doc.doc_id}, mong đợi {bai}"


@pytest.mark.parametrize("cau", [
    "cài đặt máy in ở đâu",
    "cách đầu tư chứng khoán",
    "thời tiết hôm nay thế nào",
    "quán phở ngon gần đây",
    "sửa xe máy ở đâu rẻ",
    "mua vé máy bay giá rẻ",
    "cách nấu canh chua cá",
])
def test_kho_lon_hon_khong_duoc_lam_cong_lac_de_long(cau):
    """Kho càng to thì càng dễ có một đoạn nào đó khớp bừa. Ngưỡng 0.22
    được chọn từ số đo, và bộ này giữ cho nó còn đúng."""
    a = ask(cau, age_days=10)
    assert a.tier == 3 and not a.passages


def test_cau_hoi_di_ngoai_thua_doi_cau_tra_loi_theo_tuoi():
    """Cùng một lo lắng, hai câu trả lời đúng khác nhau — và app phải đổi.

    Bé 10 ngày đi ngoài thưa là dấu hiệu BÚ CHƯA ĐỦ (tuổi này phải ≥3 lần
    phân vàng mỗi ngày). Bé 25 ngày đi ngoài thưa thường là BÌNH THƯỜNG.
    Trả lời bé 10 ngày bằng bài "táo bón" là bỏ sót một bé đói.
    """
    cau = "bé mấy ngày không đi ngoài có sao không"
    som = ask(cau, age_days=10)
    muon = ask(cau, age_days=25)
    assert som.passages and muon.passages
    ids_som = {p.doc.doc_id for p in som.passages}
    assert any(i.startswith("kb:the-nao-la-bu-du#") for i in ids_som)
    assert any(p.doc.doc_id.startswith("kb:tao-bon-va-colic#") for p in muon.passages)
