"""
Dòng thời gian theo ngày tuổi.

Đọc corpus/timeline/*.md và dựng ra HTML. Không gọi AI, không gọi mạng —
nội dung là tĩnh, đã được viết và rà trước.

Mỗi file có 4 mục bắt buộc theo đúng thứ tự:

    Đang diễn ra · Bình thường · Cần để ý · Nên làm

cộng mục "Nguồn" ở cuối. Thiếu một mục là test đỏ, không phải là bài ngắn.

Trình bày markdown ở đây cố tình hẹp: chỉ đoạn văn, danh sách gạch đầu dòng,
**đậm** và [liên kết](url). Hẹp để không phải kéo thêm thư viện, và để không
có đường nào chèn HTML thô vào trang.
"""

from __future__ import annotations

import html
import re
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

TIMELINE_DIR = Path(__file__).resolve().parent.parent.parent / "corpus" / "timeline"

SECTION_ORDER = ("Đang diễn ra", "Bình thường", "Cần để ý", "Nên làm")
SOURCES_HEADING = "Nguồn"

ALL_KEYS = (
    "day-01", "day-02", "day-03", "day-04", "day-05", "day-06", "day-07",
    "week-02", "week-03", "week-04",
)

_LINK = re.compile(r"\[([^\]]+)\]\(([^)\s]+)\)")
_BOLD = re.compile(r"\*\*([^*]+)\*\*")


@dataclass(frozen=True)
class Section:
    heading: str
    html: str


@dataclass(frozen=True)
class Source:
    label: str
    url: str


@dataclass(frozen=True)
class TimelineEntry:
    key: str
    title: str
    subtitle: str
    day_from: int
    day_to: int
    sections: tuple[Section, ...]
    sources: tuple[Source, ...]


def _inline(text: str) -> str:
    """Escape trước, rồi mới cho phép đúng ba cú pháp. Thứ tự này là lớp
    chặn XSS: nội dung không bao giờ thành thẻ HTML."""
    out = html.escape(text.strip())
    out = _LINK.sub(
        lambda m: f'<a href="{html.escape(m.group(2), quote=True)}" '
        f'target="_blank" rel="noopener noreferrer" class="underline">{m.group(1)}</a>',
        out,
    )
    out = _BOLD.sub(r"<strong>\1</strong>", out)
    return out


def _render(body: str) -> str:
    blocks = [b.strip() for b in body.strip().split("\n\n") if b.strip()]
    parts: list[str] = []
    for block in blocks:
        lines = [ln.strip() for ln in block.splitlines() if ln.strip()]
        if all(ln.startswith("- ") for ln in lines):
            items = "".join(f"<li>{_inline(ln[2:])}</li>" for ln in lines)
            parts.append(f'<ul class="leon-list">{items}</ul>')
        else:
            parts.append(f"<p>{_inline(' '.join(lines))}</p>")
    return "".join(parts)


def _parse_front_matter(raw: str) -> tuple[dict[str, str], str]:
    if not raw.startswith("---\n"):
        raise ValueError("Thiếu front matter")
    _, fm, body = raw.split("---\n", 2)
    meta: dict[str, str] = {}
    for line in fm.splitlines():
        if not line.strip():
            continue
        key, _, value = line.partition(":")
        meta[key.strip()] = value.strip()
    return meta, body


def _parse_sources(body: str) -> tuple[Source, ...]:
    out: list[Source] = []
    for line in body.splitlines():
        line = line.strip()
        if not line.startswith("- "):
            continue
        m = _LINK.search(line)
        if m:
            out.append(Source(label=m.group(1), url=m.group(2)))
    return tuple(out)


@lru_cache(maxsize=32)
def load(key: str) -> TimelineEntry:
    path = TIMELINE_DIR / f"{key}.md"
    if key not in ALL_KEYS or not path.exists():
        raise FileNotFoundError(f"Không có nội dung cho {key}")

    meta, body = _parse_front_matter(path.read_text(encoding="utf-8"))

    chunks: dict[str, str] = {}
    current: str | None = None
    buf: list[str] = []
    for line in body.splitlines():
        if line.startswith("## "):
            if current:
                chunks[current] = "\n".join(buf)
            current = line[3:].strip()
            buf = []
        elif current:
            buf.append(line)
    if current:
        chunks[current] = "\n".join(buf)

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
            Section(heading=h, html=_render(chunks[h])) for h in SECTION_ORDER
        ),
        sources=_parse_sources(chunks[SOURCES_HEADING]),
    )


def load_all() -> tuple[TimelineEntry, ...]:
    return tuple(load(k) for k in ALL_KEYS)
