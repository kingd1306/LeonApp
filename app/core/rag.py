"""
Hỏi đáp 3 tầng.

    Tầng 0  Lớp an toàn    — thuần code, chạy trước, không qua AI
    Tầng 1  Kho đã duyệt   — nội dung tiếng Việt do dự án viết và trích nguồn
    Tầng 2  Kho dự phòng   — nguồn ngoài, luôn dán nhãn CHƯA DUYỆT, không bao
                             giờ được kết luận "bình thường"
    Tầng 3  Từ chối        — không bịa, và ghi lại câu hỏi để viết bài mới

Tìm kiếm ở tầng 1 dùng TF-IDF tự cài bằng thư viện chuẩn. Với kho cỡ vài chục
bài, vector database là thừa: nó thêm một dịch vụ phải trả tiền, phải vận
hành, phải đồng bộ — để đổi lấy thứ mà vài trăm dòng số học đã làm được.

Module này không biết gì về HTTP và không biết gì về database.
"""

from __future__ import annotations

import math
import re
from pathlib import Path
from collections import Counter
from dataclasses import dataclass
from functools import lru_cache
from typing import Literal

from app.core import knowledge, safety
from app.core.timeline import ALL_KEYS, load as load_timeline

Tier = Literal[0, 1, 2, 3]

# Kho dự phòng là ảnh chụp nguồn ngoài, nằm ngoài git. Bật bằng biến môi
# trường là chưa đủ — phải thật sự có file thì mới được nói là có tầng 2.
FALLBACK_DIR = (
    Path(__file__).resolve().parent.parent.parent / "vendor" / "bebbo-reference"
)


def fallback_available() -> bool:
    return (FALLBACK_DIR / "articles-full.json").exists()

# Ngưỡng điểm MỘT MÌNH không tách được câu hợp lệ khỏi câu lạc đề: đo thực
# tế cho thấy hai phân bố chồng lên nhau (0.13–0.23 ở cả hai bên), vì
# "giá VÀNG hôm nay" khớp "VÀNG da" và "tăng CHIỀU cao" khớp "buổi CHIỀU".
# Nên dùng ba cổng chặn chồng lên nhau, mỗi cổng bắt một kiểu sai khác nhau.
# Đo lại sau khi kho tầng 1 lên 38 bài kiến thức + 10 bài dòng thời gian
# (154 tài liệu). Kho càng giàu thì câu hỏi thật càng khớp đậm, nên hai phân
# bố tách ra rõ hơn nhiều so với lúc chỉ có 40 tài liệu:
#
#     20 câu hợp lệ   : thấp nhất 0.26, trung vị ~0.5
#     10 câu lạc đề   : cao nhất 0.19 (trừ một ngoại lệ, xem dưới)
#
# 0.22 nằm gọn trong khoảng trống đó. Ngoại lệ duy nhất là "lắp đặt điều hòa
# cho phòng ngủ" (0.36) — và nó lọt vào bài "Môi trường quanh bé", bài có nói
# về điều hòa trong phòng bé thật. Đó là câu trả lời đúng chủ đề, không phải
# câu bịa, nên không đáng hạ chất lượng của 20 câu kia để chặn nó.
MIN_SCORE = 0.22
TOP_K = 3

# Cổng 2: phải trùng ít nhất chừng này từ mang thông tin với tài liệu.
# Trùng đúng một từ gần như luôn là trùng ngẫu nhiên.
MIN_MATCHED_TERMS = 2

# Cổng 3: câu hỏi về giai đoạn khác của đời đứa trẻ. App chỉ phục vụ 0–1
# tháng, nên trả lời những câu này là vượt quá phạm vi đã cam kết — kể cả
# khi tìm kiếm có trả về điểm cao.
_OUT_OF_SCOPE = re.compile(
    r"(?<!\w)("
    r"an dam|an bot|an com|cai sua|moc rang|tap di|tap noi|biet di|biet noi|"
    r"day thi|di hoc|mau giao|nha tre|lop 1|tuoi teen|thieu nien|"
    r"chieu cao|chung khoan|dau tu|gia vang|thoi tiet|bong da"
    r")(?!\w)"
)


def out_of_scope(question: str) -> bool:
    return bool(_OUT_OF_SCOPE.search(safety.normalize(question)))

# Từ quá phổ biến trong tiếng Việt, không mang thông tin phân biệt.
_STOP = {
    "be", "con", "cua", "co", "khong", "la", "va", "thi", "ma", "nhu", "the",
    "nao", "sao", "gi", "cho", "voi", "o", "den", "tu", "ra", "vao", "len",
    "xuong", "bi", "duoc", "da", "dang", "se", "nay", "do", "em", "toi",
    "minh", "a", "nhi", "ha", "ạ", "hay", "rat", "qua", "lam", "nhieu", "it",
    "mot", "hai", "ba", "khi", "luc", "sau", "truoc", "trong", "ngoai", "ve",
    "phai", "nen", "can", "muon", "biet", "hoi", "tai", "vi", "boi", "neu",
}


# Từ bị loại khi so khớp CÓ DẤU, vì dạng không dấu của chúng trùng với một
# từ mang nghĩa lâm sàng thật. "đâu" (ở đâu) bỏ dấu thành "dau", trùng với
# "đau". Không thể đưa "dau" vào _STOP: làm thế là mất luôn từ "đau".
#
# Bỏ sót nhóm này từng làm câu "cài đặt máy in ở đâu" lọt vào tầng 1, vì nó
# trùng đúng hai từ với một bài — một trong hai là từ để hỏi.
_STOP_EXACT = {"đâu", "mấy", "sao", "vậy", "nhỉ", "ơi", "nhé", "ạ"}


def tokens(text: str, *, keep_accents: bool = True) -> list[str]:
    """Mặc định GIỮ DẤU.

    Bỏ dấu để đánh chỉ mục tiếng Việt gây va chạm nghĩa nghiêm trọng:
    "chiều cao" khớp "buổi chiều", "dậy thì" khớp "bé dậy", "màu" khớp "máu".
    Một câu hỏi về tuổi dậy thì từng được trả lời bằng bài trẻ sơ sinh vì
    đúng lỗi này. Nên: giữ dấu làm chính, và chỉ bỏ dấu khi người dùng gõ
    không dấu — cùng nguyên tắc với lớp an toàn.
    """
    norm = safety.normalize(text, keep_accents=keep_accents)
    return [
        t for t in re.findall(r"\w+", norm, re.UNICODE)
        if t not in _STOP_EXACT
        and safety.strip_accents(t) not in _STOP
        and len(t) > 1
    ]


@dataclass(frozen=True)
class Doc:
    doc_id: str
    title: str
    text: str
    html: str
    sources: tuple[dict, ...]
    day_from: int
    day_to: int


@dataclass(frozen=True)
class Passage:
    doc: Doc
    score: float


@dataclass(frozen=True)
class Answer:
    tier: Tier
    level: safety.Level
    headline: str
    body: str
    flags: tuple[safety.Flag, ...] = ()
    passages: tuple[Passage, ...] = ()
    unreviewed: bool = False

    @property
    def has_content(self) -> bool:
        return bool(self.passages)


def _strip_html(html: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html)).strip()


@lru_cache(maxsize=1)
def corpus() -> tuple[Doc, ...]:
    """Kho tầng 1 = dòng thời gian + kho kiến thức.

    Cắt nhỏ tới mức MỤC chứ không để cả bài, vì câu hỏi của bố mẹ thường rơi
    gọn vào một mục ("cái này có bình thường không" / "khi nào đi khám"), và
    trả về đúng mục thì ngắn và đọc được trên điện thoại lúc nửa đêm.

    Hai kho khác vai nhau: dòng thời gian trả lời "hôm nay bé thế nào" và
    được ưu tiên theo ngày tuổi; kho kiến thức trả lời "cái X này là gì".
    """
    docs: list[Doc] = []

    for key in ALL_KEYS:
        entry = load_timeline(key)
        for section in entry.sections:
            docs.append(
                Doc(
                    doc_id=f"{key}#{section.heading}",
                    title=f"{entry.title} — {section.heading}",
                    text=_strip_html(section.html),
                    html=section.html,
                    sources=tuple(
                        {"title": s.label, "url": s.url} for s in entry.sources
                    ),
                    day_from=entry.day_from,
                    day_to=entry.day_to,
                )
            )

    for article in knowledge.load_all():
        sources = tuple({"title": s.label, "url": s.url} for s in article.sources)
        for section in article.sections:
            text = _strip_html(section.html)
            # Từ khóa chỉ gắn vào mục "Trả lời ngắn". Gắn vào mọi mục thì cả
            # ba mục của một bài cùng khớp như nhau, và thứ hiện lên đầu trở
            # thành ngẫu nhiên — trong khi mục đáng hiện đầu luôn là câu trả
            # lời ngắn.
            if section.heading == knowledge.SECTION_ORDER[0] and article.keywords:
                text = f"{text} {' '.join(article.keywords)}"
            docs.append(
                Doc(
                    doc_id=f"kb:{article.key}#{section.heading}",
                    title=f"{article.title} — {section.heading}",
                    text=text,
                    html=section.html,
                    sources=sources,
                    day_from=article.day_from,
                    day_to=article.day_to,
                )
            )

    return tuple(docs)


@lru_cache(maxsize=2)
def _index(keep_accents: bool = True) -> tuple[list[Counter], dict[str, float], list[float]]:
    docs = corpus()
    tfs = [Counter(tokens(d.text, keep_accents=keep_accents)) for d in docs]
    n = len(docs)
    df: Counter = Counter()
    for tf in tfs:
        df.update(tf.keys())
    idf = {t: math.log((n + 1) / (c + 1)) + 1 for t, c in df.items()}
    norms = [
        math.sqrt(sum((c * idf.get(t, 0.0)) ** 2 for t, c in tf.items())) or 1.0
        for tf in tfs
    ]
    return tfs, idf, norms


def search(question: str, age_days: int | None = None, top_k: int = TOP_K) -> list[Passage]:
    """TF-IDF cosine, có ưu tiên nhẹ cho bài đúng giai đoạn tuổi của bé."""
    keep = safety.has_accents(question)
    qt = Counter(tokens(question, keep_accents=keep))
    if not qt:
        return []

    docs = corpus()
    tfs, idf, norms = _index(keep)
    q_vec = {t: c * idf.get(t, 0.0) for t, c in qt.items()}
    q_norm = math.sqrt(sum(v * v for v in q_vec.values())) or 1.0

    scored: list[Passage] = []
    for i, doc in enumerate(docs):
        tf = tfs[i]
        dot = sum(w * tf[t] * idf.get(t, 0.0) for t, w in q_vec.items() if t in tf)
        if dot <= 0:
            continue
        # Cổng 2 — đếm số từ mang thông tin thật sự trùng nhau
        matched = sum(1 for t in q_vec if t in tf and idf.get(t, 0.0) > 1.0)
        if matched < min(MIN_MATCHED_TERMS, len(q_vec)):
            continue

        score = dot / (q_norm * norms[i])
        if age_days is not None and doc.day_from <= age_days <= doc.day_to:
            score *= 1.35  # cùng giai đoạn thì sát hoàn cảnh của bé hơn
        scored.append(Passage(doc=doc, score=round(score, 4)))

    scored.sort(key=lambda p: p.score, reverse=True)
    return scored[:top_k]


# ─────────────────────────────────────────────────────────
# Tầng 2 — kho dự phòng
# ─────────────────────────────────────────────────────────
#
# Kho này là ảnh chụp nguồn ngoài bằng TIẾNG ANH, còn bố mẹ hỏi bằng tiếng
# Việt. TF-IDF so khớp theo từ, nên nó không bắc được cầu giữa hai ngôn ngữ:
# "rốn bé bao giờ rụng" không có một từ nào trùng với "umbilical cord stump".
#
# Vì vậy tầng 2 chỉ bật khi có hàm dịch truy vấn. Không có hàm dịch thì app
# rơi thẳng xuống tầng 3 và nói là không biết — thay vì trả về một bài tiếng
# Anh lạc đề rồi để bố mẹ tự xoay xở lúc nửa đêm.


@lru_cache(maxsize=1)
def fallback_corpus() -> tuple[Doc, ...]:
    import json

    path = FALLBACK_DIR / "articles-full.json"
    if not path.exists():
        return ()
    raw = json.loads(path.read_text(encoding="utf-8"))
    docs = []
    for art in raw:
        text = _strip_html(f"{art.get('summary', '')} {art.get('body', '')}")
        if not text:
            continue
        docs.append(
            Doc(
                doc_id=f"fallback#{art.get('id')}",
                title=str(art.get("title", "")),
                text=text,
                # Không bao giờ dựng lại HTML của nguồn ngoài. Chỉ chữ đã bóc
                # thẻ, rồi tầng template tự escape.
                html="",
                sources=({"title": "Bebbo (UNICEF) — chưa qua rà soát",
                          "url": "https://bebbo.app/"},),
                day_from=0,
                day_to=40,
            )
        )
    return tuple(docs)


@lru_cache(maxsize=1)
def _fallback_index() -> tuple[list[Counter], dict[str, float], list[float]]:
    docs = fallback_corpus()
    tfs = [Counter(tokens(d.text, keep_accents=False)) for d in docs]
    n = max(len(docs), 1)
    df: Counter = Counter()
    for tf in tfs:
        df.update(tf.keys())
    idf = {t: math.log((n + 1) / (c + 1)) + 1 for t, c in df.items()}
    norms = [
        math.sqrt(sum((c * idf.get(t, 0.0)) ** 2 for t, c in tf.items())) or 1.0
        for tf in tfs
    ]
    return tfs, idf, norms


def search_fallback(query: str, top_k: int = TOP_K) -> list[Passage]:
    docs = fallback_corpus()
    if not docs:
        return []
    qt = Counter(tokens(query, keep_accents=False))
    if not qt:
        return []

    tfs, idf, norms = _fallback_index()
    q_vec = {t: c * idf.get(t, 0.0) for t, c in qt.items()}
    q_norm = math.sqrt(sum(v * v for v in q_vec.values())) or 1.0

    scored = []
    for i, doc in enumerate(docs):
        tf = tfs[i]
        dot = sum(w * tf[t] * idf.get(t, 0.0) for t, w in q_vec.items() if t in tf)
        if dot <= 0:
            continue
        scored.append(Passage(doc=doc, score=round(dot / (q_norm * norms[i]), 4)))
    scored.sort(key=lambda p: p.score, reverse=True)
    return scored[:top_k]


# ─────────────────────────────────────────────────────────
# Bộ điều phối
# ─────────────────────────────────────────────────────────


def _red_answer(result: safety.SafetyResult) -> Answer:
    top = result.flags[0]
    return Answer(
        tier=0, level="red", headline=top.title, body=top.message,
        flags=result.flags,
    )


def _yellow_answer(result: safety.SafetyResult, passages: list[Passage]) -> Answer:
    top = result.flags[0]
    body = top.message
    if top.do_not:
        body = f"{body}\n\n{top.do_not}"
    return Answer(
        tier=1, level="yellow", headline=top.title, body=body,
        flags=result.flags, passages=tuple(passages),
    )


def ask(
    question: str,
    age_days: int | None = None,
    fallback_enabled: bool = False,
    translate=None,
) -> Answer:
    """Trả lời một câu hỏi. Đây là cửa duy nhất mà tầng web được gọi.

    translate: hàm dịch Việt → Anh, chỉ dùng cho tầng 2. None thì tầng 2 tắt.
    """
    question = (question or "").strip()
    if not question:
        return Answer(
            tier=3, level="none",
            headline="Chưa có câu hỏi",
            body="Hãy gõ câu hỏi của bạn.",
        )

    # Tầng 0 — an toàn trước tiên, luôn luôn
    result = safety.check(question)
    if result.is_blocked:
        return Answer(
            tier=0, level="none",
            headline="App không đưa liều thuốc",
            body=result.blocked_reason,
        )
    if result.level == "red":
        return _red_answer(result)

    # Cổng phạm vi — nói thẳng là ngoài phạm vi, khác với "không biết"
    if out_of_scope(question):
        return Answer(
            tier=3, level="none",
            headline="Câu này nằm ngoài phạm vi của Leon App",
            body=(
                "Leon App chỉ phục vụ giai đoạn 0–1 tháng tuổi, nên app không "
                "trả lời những câu về giai đoạn sau hoặc về chủ đề khác. Đây "
                "là giới hạn cố ý: viết sâu một giai đoạn thì đúng hơn là viết "
                "nông về mọi giai đoạn."
            ),
        )

    # Tầng 1 — kho đã duyệt
    passages = [p for p in search(question, age_days) if p.score >= MIN_SCORE]
    if result.level == "yellow":
        return _yellow_answer(result, passages)
    if passages:
        return Answer(
            tier=1, level="none",
            headline="Trong nội dung của Leon App",
            body="", passages=tuple(passages),
        )

    # Tầng 2 — cần cả ba: được bật, có kho trên đĩa, và có hàm dịch
    if fallback_enabled and translate is not None and fallback_available():
        try:
            translated = translate(question)
        except Exception:
            translated = ""
        hits = [p for p in search_fallback(translated) if p.score >= MIN_SCORE]
        if hits:
            return Answer(
                tier=2, level="none",
                headline="Nội dung từ nguồn ngoài — CHƯA ĐƯỢC DUYỆT",
                body=(
                    "Phần dưới lấy từ kho dự phòng, chưa qua rà soát của dự án "
                    "và không phải tiếng Việt gốc. App KHÔNG kết luận 'bình "
                    "thường' dựa trên nguồn này — hãy coi đây là tài liệu tham "
                    "khảo và hỏi lại nhân viên y tế."
                ),
                passages=tuple(hits),
                unreviewed=True,
            )

    # Tầng 3 — từ chối thẳng
    return Answer(
        tier=3, level="none",
        headline="Leon App chưa có câu trả lời cho câu này",
        body=(
            "Nội dung hiện tại của app chỉ phủ giai đoạn 0–1 tháng và chưa có "
            "phần nào khớp với câu hỏi của bạn. App không đoán, vì ở tuổi này "
            "một câu trả lời sai đắt hơn nhiều so với một câu 'tôi không biết'.\n\n"
            "Hãy hỏi nhân viên y tế đang theo dõi bé. Câu hỏi của bạn đã được "
            "ghi lại để ưu tiên viết bài bổ sung."
        ),
    )
