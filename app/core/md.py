"""
Bộ đọc và dựng markdown dùng chung cho corpus.

Cố tình hẹp: chỉ đoạn văn, danh sách gạch đầu dòng, **đậm** và
[liên kết](url). Hẹp vì hai lý do, và cả hai đều quan trọng hơn sự tiện:

1. Không phải kéo thêm thư viện markdown vào một app chỉ có vài nghìn dòng.
2. Không có đường nào chèn HTML thô vào trang — escape chạy TRƯỚC, rồi mới
   cho phép đúng ba cú pháp trên.

Tách ra khỏi timeline.py khi kho kiến thức ra đời, để lớp chặn XSS chỉ tồn
tại ở MỘT chỗ. Hai bản sao của cùng một hàm bảo mật là hai bản sẽ lệch nhau.
"""

from __future__ import annotations

import html
import re
from dataclasses import dataclass

LINK = re.compile(r"\[([^\]]+)\]\(([^)\s]+)\)")
BOLD = re.compile(r"\*\*([^*]+)\*\*")


@dataclass(frozen=True)
class Source:
    label: str
    url: str


def inline(text: str) -> str:
    """Escape trước, rồi mới cho phép đúng ba cú pháp. Thứ tự này là lớp chặn."""
    out = html.escape(text.strip())
    out = LINK.sub(
        lambda m: f'<a href="{html.escape(m.group(2), quote=True)}" '
        f'target="_blank" rel="noopener noreferrer" class="underline">{m.group(1)}</a>',
        out,
    )
    out = BOLD.sub(r"<strong>\1</strong>", out)
    return out


def render(body: str) -> str:
    blocks = [b.strip() for b in body.strip().split("\n\n") if b.strip()]
    parts: list[str] = []
    for block in blocks:
        lines = [ln.strip() for ln in block.splitlines() if ln.strip()]
        if all(ln.startswith("- ") for ln in lines):
            items = "".join(f"<li>{inline(ln[2:])}</li>" for ln in lines)
            parts.append(f'<ul class="leon-list">{items}</ul>')
        else:
            parts.append(f"<p>{inline(' '.join(lines))}</p>")
    return "".join(parts)


def parse_front_matter(raw: str) -> tuple[dict[str, str], str]:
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


def parse_sources(body: str) -> tuple[Source, ...]:
    out: list[Source] = []
    for line in body.splitlines():
        line = line.strip()
        if not line.startswith("- "):
            continue
        m = LINK.search(line)
        if m:
            out.append(Source(label=m.group(1), url=m.group(2)))
    return tuple(out)


def split_sections(body: str) -> dict[str, str]:
    """Cắt thân bài theo các tiêu đề `## `."""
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
    return chunks


def strip_html(raw: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", raw)).strip()
