"""Kho 37 bài kiến thức.

Phần lớn test ở đây không kiểm "code chạy đúng" mà kiểm "nội dung không
được phép sai kiểu này". Một bài thiếu mục "Khi nào cần đi khám" vẫn hiển
thị bình thường trên điện thoại — nhưng nó là một bài nói về điều bình
thường mà không nói ranh giới của điều bình thường đó.
"""

import re

import pytest

from app.core import knowledge
from app.core.knowledge import GROUP_ORDER, SECTION_ORDER, UNREVIEWED

ALL = knowledge.load_all()
KEYS = knowledge.all_keys()


def test_du_so_bai_va_dung_nhom():
    assert len(ALL) == 38  # bảng §8 của bản thiết kế cộng ra 38, dù tiêu đề ghi 37
    assert {a.group for a in ALL} <= set(GROUP_ORDER)
    assert len({a.key for a in ALL}) == len(ALL)
    assert len({a.title for a in ALL}) == len(ALL)


@pytest.mark.parametrize("key", KEYS)
def test_moi_bai_du_muc_va_du_nguon(key):
    a = knowledge.load(key)
    assert [s.heading for s in a.sections] == list(SECTION_ORDER)
    assert all(s.html.strip() for s in a.sections)
    assert a.sources, "bài không nguồn thì không được xuất bản"
    assert all(s.url.startswith("https://") for s in a.sources)
    assert a.title and a.keywords


@pytest.mark.parametrize("key", KEYS)
def test_moi_bai_deu_noi_khi_nao_di_kham(key):
    """Bài nói về cái bình thường mà không nói ranh giới là bài nguy hiểm."""
    a = knowledge.load(key)
    kham = next(s for s in a.sections if s.heading == "Khi nào cần đi khám")
    assert "🔴" in kham.html or "🟡" in kham.html
    assert len(kham.html) > 200


@pytest.mark.parametrize("key", KEYS)
def test_chua_co_nguoi_duyet_thi_phai_ghi_dung_nhu_the(key):
    """Giao diện nói với bố mẹ rằng nội dung chưa được duyệt. Câu đó chỉ
    trung thực chừng nào không bài nào lặng lẽ tự nhận là đã duyệt."""
    a = knowledge.load(key)
    assert a.reviewed == UNREVIEWED
    assert not a.is_reviewed


# ─────────────────────────────────────────────────────────
# Những thứ TUYỆT ĐỐI không được có trong nội dung
# ─────────────────────────────────────────────────────────

# Nhãn hiệu tư nhân — xem §8 bản thiết kế. Nội dung mô tả được bằng ngôn
# ngữ trung tính; cái tên thì không dùng được.
_NHAN_HIEU = re.compile(r"purple crying|5 s'?s|safe to sleep", re.I)

# App không bao giờ đưa liều thuốc. Chặn ở lớp an toàn là chặn CÂU HỎI;
# test này chặn phía NỘI DUNG, để hai đầu không lệch nhau.
_LIEU_THUOC = re.compile(
    r"\d+\s*(mg|mcg|µg|ug|iu|ui|đơn vị quốc tế)\b"
    r"|\d+\s*mg\s*/\s*kg"
    r"|\d+\s*(giọt|viên|gói)\s+(mỗi|một|/)\s*(ngày|lần|kg)",
    re.I,
)


@pytest.mark.parametrize("key", KEYS)
def test_khong_dung_ten_nhan_hieu(key):
    raw = (knowledge.KNOWLEDGE_DIR / f"{key}.md").read_text(encoding="utf-8")
    assert not _NHAN_HIEU.search(raw)


@pytest.mark.parametrize("key", KEYS)
def test_khong_bai_nao_dua_lieu_thuoc(key):
    raw = (knowledge.KNOWLEDGE_DIR / f"{key}.md").read_text(encoding="utf-8")
    m = _LIEU_THUOC.search(raw)
    assert m is None, f"{key}.md có vẻ đưa liều thuốc: {m.group(0)!r}"


@pytest.mark.parametrize("key", KEYS)
def test_khong_chen_duoc_html_tho(key):
    """Bộ render escape trước rồi mới cho phép ba cú pháp — nên thẻ trong
    nội dung phải hiện ra thành chữ, không thành thẻ."""
    a = knowledge.load(key)
    for s in a.sections:
        assert "<script" not in s.html.lower()
        assert "javascript:" not in s.html.lower()


# ─────────────────────────────────────────────────────────
# Ngưỡng phải khớp với lớp an toàn, không được lệch
# ─────────────────────────────────────────────────────────

def test_nguong_sot_khop_voi_red_flags():
    """red-flags.yaml lấy 38°C. Nội dung nói 37.5 hay 39 là app tự mâu thuẫn."""
    raw = (knowledge.KNOWLEDGE_DIR / "sot-duoi-1-thang.md").read_text(encoding="utf-8")
    assert "38" in raw
    assert "36,0" in raw  # hạ thân nhiệt cũng là cờ đỏ, không được bỏ sót
    for sai in ("37,5°C trở lên", "39°C trở lên"):
        assert sai not in raw


def test_nguong_khong_di_tieu_la_12_gio():
    """Lớp an toàn dùng 12 giờ. Mọi bài nhắc tới mốc này phải dùng cùng số."""
    for key in KEYS:
        raw = (knowledge.KNOWLEDGE_DIR / f"{key}.md").read_text(encoding="utf-8")
        for sai in ("không đi tiểu trong 8", "không đi tiểu trong 6",
                    "không có tã ướt nào trong 8"):
            assert sai not in raw, key


# ─────────────────────────────────────────────────────────
# Nội dung đặc thù Việt Nam — lý do app này tồn tại
# ─────────────────────────────────────────────────────────

@pytest.mark.parametrize("key,phai_co", [
    ("moi-truong-quanh-be", ["nằm than", "CO", "khói thuốc"]),
    ("ong-ba-va-loi-khuyen", ["nằm than", "mật ong", "nằm sấp"]),
    ("vang-da", ["Phơi nắng không phải cách điều trị"]),
    ("mat-ghen-tac-tuyen-le", ["không nhỏ sữa mẹ vào mắt"]),
    ("tam-be", ["không vắt, nặn hay bóp ngực bé", "không tuột bao quy đầu"]),
    ("tua-luoi", ["Mật ong"]),
    ("khi-ban-kiet-suc", ["không bao giờ rung lắc", "đặt bé"]),
    ("tao-bon-va-colic", ["không thụt hoặc bơm hậu môn"]),
    ("moc-phat-trien-thang-dau", ["vặn mình", "thiếu canxi"]),
])
def test_canh_bao_tap_quan_viet_nam_khong_bi_bo_sot(key, phai_co):
    raw = (knowledge.KNOWLEDGE_DIR / f"{key}.md").read_text(encoding="utf-8").lower()
    for cum in phai_co:
        assert cum.lower() in raw, f"{key}.md thiếu cảnh báo: {cum!r}"


def test_muc_luc_nhom_dung_thu_tu_uu_tien():
    """Ngủ và khóc lên đầu — đó là hai nhóm gắn với tử vong thật."""
    groups = [g for g, _ in knowledge.by_group()]
    assert groups[:2] == ["Giấc ngủ", "Khóc"]
    assert groups == [g for g in GROUP_ORDER if g in groups]
