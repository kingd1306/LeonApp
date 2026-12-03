"""
Kho 37 bài kiến thức — tầng 1 của hỏi đáp.

Khác dòng thời gian ở chỗ: dòng thời gian trả lời "hôm nay bé thế nào",
còn kho này trả lời "cái X này là gì, có bình thường không". Bố mẹ không
đọc kho này từ đầu đến cuối — họ rơi vào đây qua ô tìm kiếm lúc nửa đêm.

Bốn mục bắt buộc, theo đúng thứ tự:

    Trả lời ngắn · Chi tiết · Khi nào cần đi khám · Nguồn

Mục "Trả lời ngắn" bắt buộc ở MỌI bài, kể cả bài về bố mẹ. Lý do: câu đầu
tiên là thứ duy nhất chắc chắn được đọc. Nếu câu trả lời thật nằm ở đoạn
thứ tư thì coi như bài không có câu trả lời.

Mục "Khi nào cần đi khám" cũng bắt buộc ở mọi bài. Một bài nói về điều
bình thường mà không nói rõ ranh giới của điều bình thường đó là một bài
nguy hiểm.

Trường `keywords` trong front matter là cách bố mẹ thật sự gõ câu hỏi
("cứt trâu", "đẹn", "gắt ngủ") — không phải tên y khoa. Nó được nối vào
phần chữ đem đi đánh chỉ mục, nên nó là cầu nối giữa lời nói hằng ngày và
nội dung viết theo nguồn chuẩn.

⚠️ Mọi bài đều mang `reviewed: CHƯA CÓ NGƯỜI DUYỆT` cho tới khi có bác sĩ
nhi hoặc nữ hộ sinh Việt Nam duyệt. Giao diện phải hiện điều này.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from app.core import md
from app.core.md import Source

KNOWLEDGE_DIR = Path(__file__).resolve().parent.parent.parent / "corpus" / "knowledge"

SECTION_ORDER = ("Trả lời ngắn", "Chi tiết", "Khi nào cần đi khám")
SOURCES_HEADING = "Nguồn"

UNREVIEWED = "CHƯA CÓ NGƯỜI DUYỆT"

# Thứ tự nhóm trên trang mục lục. Ngủ và khóc lên đầu vì đó là hai nhóm
# gắn với tử vong thật (đột tử khi ngủ, hội chứng rung lắc).
GROUP_ORDER = (
    "Giấc ngủ",
    "Khóc",
    "Ăn uống",
    "Tã & tiêu hóa",
    "Da, rốn, vệ sinh",
    "Tăng trưởng",
    "Sức khỏe",
    "Bố mẹ",
)


@dataclass(frozen=True)
class Section:
    heading: str
    html: str


@dataclass(frozen=True)
class Article:
    key: str
    title: str
    group: str
    summary: str
    keywords: tuple[str, ...]
    day_from: int
    day_to: int
    reviewed: str
    sections: tuple[Section, ...]
    sources: tuple[Source, ...]

    @property
    def is_reviewed(self) -> bool:
        return self.reviewed != UNREVIEWED and bool(self.reviewed)


def _split_keywords(raw: str) -> tuple[str, ...]:
    return tuple(k.strip() for k in raw.split(";") if k.strip())


_KEY_OK = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")


@lru_cache(maxsize=64)
def load(key: str) -> Article:
    # key đi thẳng từ URL vào đường dẫn file. Chặn hình dạng của key ở đây
    # thay vì tin rằng ".md" sẽ cứu mình — corpus/knowledge/../timeline/day-01
    # cũng là một file .md có thật.
    if not _KEY_OK.match(key):
        raise FileNotFoundError(f"Tên bài không hợp lệ: {key!r}")

    path = KNOWLEDGE_DIR / f"{key}.md"
    if not path.exists():
        raise FileNotFoundError(f"Không có bài {key}")

    meta, body = md.parse_front_matter(path.read_text(encoding="utf-8"))
    chunks = md.split_sections(body)

    missing = [h for h in (*SECTION_ORDER, SOURCES_HEADING) if h not in chunks]
    if missing:
        raise ValueError(f"{key}.md thiếu mục: {', '.join(missing)}")

    group = meta.get("group", "")
    if group not in GROUP_ORDER:
        raise ValueError(f"{key}.md có nhóm lạ: {group!r}")

    sources = md.parse_sources(chunks[SOURCES_HEADING])
    if not sources:
        raise ValueError(f"{key}.md không có nguồn nào — không được phép")

    return Article(
        key=key,
        title=meta.get("title", ""),
        group=group,
        summary=md.strip_html(md.render(chunks[SECTION_ORDER[0]])),
        keywords=_split_keywords(meta.get("keywords", "")),
        day_from=int(meta.get("day_from", 0)),
        day_to=int(meta.get("day_to", 40)),
        reviewed=meta.get("reviewed", UNREVIEWED),
        sections=tuple(
            Section(heading=h, html=md.render(chunks[h])) for h in SECTION_ORDER
        ),
        sources=sources,
    )


@lru_cache(maxsize=1)
def all_keys() -> tuple[str, ...]:
    if not KNOWLEDGE_DIR.exists():
        return ()
    return tuple(sorted(p.stem for p in KNOWLEDGE_DIR.glob("*.md")))


def load_all() -> tuple[Article, ...]:
    return tuple(load(k) for k in all_keys())


def by_group() -> tuple[tuple[str, tuple[Article, ...]], ...]:
    """Mục lục, nhóm theo GROUP_ORDER."""
    articles = load_all()
    out = []
    for group in GROUP_ORDER:
        in_group = tuple(a for a in articles if a.group == group)
        if in_group:
            out.append((group, in_group))
    return tuple(out)
