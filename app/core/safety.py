"""
Lớp an toàn cho luồng hỏi đáp.

⚠️ Chạy TRƯỚC mọi thứ khác, và thuần code. Không mô hình ngôn ngữ nào tham
gia vào quyết định ở đây. Nếu câu hỏi khớp một cờ đỏ, bố mẹ thấy cảnh báo
ngay — kết quả không phụ thuộc vào việc AI đọc đúng hay sai, không phụ thuộc
vào việc có mạng hay có API key.

Dữ liệu: corpus/reference/red-flags.yaml.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Literal

import yaml

RED_FLAGS = (
    Path(__file__).resolve().parent.parent.parent
    / "corpus" / "reference" / "red-flags.yaml"
)

Level = Literal["red", "yellow", "none"]
_RANK = {"none": 0, "yellow": 1, "red": 2}

# Câu hỏi về liều thuốc bị chặn ở tầng code, không bao giờ đi tiếp.
_DOSE_HINT = re.compile(
    r"\b(lieu|lieu luong|ham luong|mg/kg|"
    r"(bao nhieu|may)\s+(ml|mg|giot|vien|goi|thia|cc|don vi|lan)|"
    r"uong\s+(bao nhieu|may)|"
    r"(ml|mg|giot|vien)\s+(moi|mot)\s+(lan|ngay))\b"
)
_DRUG_HINT = re.compile(
    r"\b(thuoc|paracetamol|ibuprofen|efferalgan|hapacol|khang sinh|ha sot|"
    r"men tieu hoa|vitamin d|siro|canxi|kem boi)\b"
)


def strip_accents(text: str) -> str:
    """Bỏ dấu tiếng Việt để so khớp. 'Sốt' và 'sot' phải khớp như nhau."""
    text = text.replace("đ", "d").replace("Đ", "D")
    nfd = unicodedata.normalize("NFD", text)
    return "".join(c for c in nfd if unicodedata.category(c) != "Mn")


def normalize(text: str, *, keep_accents: bool = False) -> str:
    text = text.lower()
    if not keep_accents:
        text = strip_accents(text)
    return re.sub(r"\s+", " ", re.sub(r"[^\w\s.]", " ", text, flags=re.UNICODE)).strip()


_HAS_ACCENT = re.compile(r"[àáảãạăằắẳẵặâầấẩẫậèéẻẽẹêềếểễệìíỉĩịòóỏõọôồốổỗộơờớởỡợùúủũụưừứửữựỳýỷỹỵđ]")


def has_accents(text: str) -> bool:
    """Người gõ có dấu thì phải tôn trọng dấu họ gõ.

    Bỏ dấu để so khớp là tiện cho người gõ không dấu, nhưng nó gộp những cặp
    từ mang nghĩa khác hẳn nhau: màu/máu, mủ/mũ, sốt/sót, ướt/uốt. Câu
    "phân bé MÀU vàng" từng bị báo động đỏ vì khớp cờ "phân MÁU" — một cảnh
    báo sai ở ngay chỗ không được phép sai. Nên: có dấu thì khớp có dấu,
    không dấu thì mới bỏ dấu cả hai bên.
    """
    return bool(_HAS_ACCENT.search(text.lower()))


# Tiếng Việt hay chèn từ đệm vào giữa cụm: "môi BÉ tím", "rốn BÉ sưng",
# "phân CỦA CON có máu". Khớp cụm liền mạch sẽ bỏ sót đúng những câu bố mẹ
# thật sự gõ lúc 3 giờ sáng. Nhưng không cho phép chèn từ tùy ý — chỉ cho
# phép danh sách đóng này, để "phân đen" vẫn KHÔNG khớp
# "phân su của bé màu đen xanh".
_FILLER = (
    "bé", "con", "cháu", "của", "em", "nó", "nhà", "này", "đó", "bị", "đang",
    "đã", "vẫn", "cứ", "hồi", "hay", "thì", "mà", "lại", "lên", "ra", "thấy",
    "tôi", "mình", "chị", "anh",
)


def _gap(keep_accents: bool) -> str:
    alts = "|".join(
        sorted({re.escape(normalize(w, keep_accents=keep_accents)) for w in _FILLER})
    )
    return r"(?:\s+(?:" + alts + r")){0,3}\s+"


def _keyword_pattern(keyword: str, *, keep_accents: bool) -> re.Pattern:
    tokens = normalize(keyword, keep_accents=keep_accents).split()
    body = _gap(keep_accents).join(re.escape(t) for t in tokens)
    return re.compile(r"(?<!\w)" + body + r"(?!\w)", re.UNICODE)


@dataclass(frozen=True)
class Flag:
    id: str
    level: Level
    title: str
    message: str
    do_not: str
    escalate_to_red_if: tuple[str, ...]
    sources: tuple[dict, ...]
    priority: int


@dataclass(frozen=True)
class SafetyResult:
    level: Level
    flags: tuple[Flag, ...]
    blocked_reason: str = ""

    @property
    def is_blocked(self) -> bool:
        return bool(self.blocked_reason)

    @property
    def stops_pipeline(self) -> bool:
        """Cờ đỏ hoặc câu bị chặn thì không đi tiếp xuống tìm kiếm nội dung."""
        return self.level == "red" or self.is_blocked


@lru_cache(maxsize=1)
def _data() -> dict:
    if not RED_FLAGS.exists():
        raise FileNotFoundError("Thiếu corpus/reference/red-flags.yaml")
    return yaml.safe_load(RED_FLAGS.read_text(encoding="utf-8"))


@lru_cache(maxsize=1)
def _compiled() -> list[tuple[Flag, tuple[tuple[re.Pattern, ...], tuple[re.Pattern, ...]]]]:
    out = []
    for raw in _data()["flags"]:
        flag = Flag(
            id=raw["id"],
            level=raw["level"],
            title=raw["title"],
            message=raw.get("message", "").strip(),
            do_not=raw.get("do_not", "").strip(),
            escalate_to_red_if=tuple(raw.get("escalate_to_red_if", [])),
            sources=tuple(raw.get("sources", [])),
            priority=raw.get("priority", 9),
        )
        patterns = (
            tuple(_keyword_pattern(str(k), keep_accents=False) for k in raw["keywords"]),
            tuple(_keyword_pattern(str(k), keep_accents=True) for k in raw["keywords"]),
        )
        out.append((flag, patterns))
    return out


def medication_dose_block() -> str:
    return _data()["never_output"]["medication_dose"]["replace_with"].strip()


def check(question: str) -> SafetyResult:
    """Quét câu hỏi. Thứ tự: chặn liều thuốc trước, rồi tới cờ đỏ."""
    accented = has_accents(question)
    text = normalize(question, keep_accents=accented)
    plain = normalize(question)

    if _DOSE_HINT.search(plain) and _DRUG_HINT.search(plain):
        return SafetyResult(
            level="none", flags=(), blocked_reason=medication_dose_block()
        )

    matched = [
        flag
        for flag, (plain_pats, accent_pats) in _compiled()
        if any(p.search(text) for p in (accent_pats if accented else plain_pats))
    ]
    if not matched:
        return SafetyResult(level="none", flags=())

    # Nặng nhất lên trước, cùng mức thì theo priority trong file
    matched.sort(key=lambda f: (-_RANK[f.level], f.priority))
    return SafetyResult(level=matched[0].level, flags=tuple(matched))


def required_red_tests() -> list[dict]:
    return _data()["required_red_tests"]


def must_not_trigger_red() -> list[dict]:
    return _data()["must_not_trigger_red"]


def dose_test_questions() -> list[str]:
    return _data()["never_output"]["medication_dose"]["test_questions"]
