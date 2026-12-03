"""
Dòng thời gian theo ngày tuổi.

Đọc corpus/timeline/*.md và dựng ra HTML. Không gọi AI, không gọi mạng —
nội dung là tĩnh, đã được viết và rà trước.

Mỗi file có 4 mục bắt buộc theo đúng thứ tự:

    Đang diễn ra · Bình thường · Cần để ý · Nên làm

cộng mục "Nguồn" ở cuối. Thiếu một mục là test đỏ, không phải là bài ngắn.

Việc dựng markdown nằm ở app/core/md.py — dùng chung với kho kiến thức.
"""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from app.core import md
from app.core.md import Source  # noqa: F401 — giữ tên cũ cho nơi đã import

TIMELINE_DIR = Path(__file__).resolve().parent.parent.parent / "corpus" / "timeline"

SECTION_ORDER = ("Đang diễn ra", "Bình thường", "Cần để ý", "Nên làm")
SOURCES_HEADING = "Nguồn"

ALL_KEYS = (
    "day-01", "day-02", "day-03", "day-04", "day-05", "day-06", "day-07",
    "week-02", "week-03", "week-04",
)


@dataclass(frozen=True)
class Section:
    heading: str
    html: str


@dataclass(frozen=True)
class TimelineEntry:
    key: str
    title: str
    subtitle: str
    day_from: int
    day_to: int
    sections: tuple[Section, ...]
    sources: tuple[Source, ...]


@lru_cache(maxsize=32)
def load(key: str) -> TimelineEntry:
    path = TIMELINE_DIR / f"{key}.md"
    if key not in ALL_KEYS or not path.exists():
        raise FileNotFoundError(f"Không có nội dung cho {key}")

    meta, body = md.parse_front_matter(path.read_text(encoding="utf-8"))
    chunks = md.split_sections(body)

    missing = [h for h in (*SECTION_ORDER, SOURCES_HEADING) if h not in chunks]
    if missing:
        raise ValueError(f"{key}.md thiếu mục: {', '.join(missing)}")

    return TimelineEntry(
        key=key,
        title=meta.get("title", ""),
        subtitle=meta.get("subtitle", ""),
        day_from=int(meta.get("day_from", 0)),
        day_to=int(meta.get("day_to", 0)),
        sections=tuple(
            Section(heading=h, html=md.render(chunks[h])) for h in SECTION_ORDER
        ),
        sources=md.parse_sources(chunks[SOURCES_HEADING]),
    )


def load_all() -> tuple[TimelineEntry, ...]:
    return tuple(load(k) for k in ALL_KEYS)
