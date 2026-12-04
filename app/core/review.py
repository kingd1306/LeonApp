"""
Trạng thái duyệt y khoa của từng file nội dung.

Vì sao cần cả một module cho việc này, thay vì một dòng `reviewed: tên ai đó`
trong front matter:

    Nhãn "đã được bác sĩ duyệt" là thứ bố mẹ dựa vào để tin những gì app nói.
    Nếu nội dung đổi SAU khi duyệt mà nhãn vẫn giữ nguyên, nhãn đó thành lời
    nói dối — và nó nói dối một cách im lặng, không ai nhận ra.

Nên mỗi lần duyệt được ghi kèm **mã băm của chính nội dung lúc duyệt**. Sửa
một dấu phẩy trong bài là mã băm đổi, và file tự động quay về trạng thái
"đã sửa sau khi duyệt". Không ai phải nhớ, không ai phải tự giác.

Ba trạng thái:

    reviewed    — có người duyệt, và nội dung chưa đổi kể từ lúc đó
    stale       — đã từng duyệt, nhưng nội dung đổi sau đó
    unreviewed  — chưa ai duyệt

Giao diện phải phân biệt được cả ba. "stale" KHÔNG được hiển thị như
"reviewed", vì phần đổi đi chính là phần chưa ai nhìn.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from datetime import date
from functools import lru_cache
from pathlib import Path
from typing import Literal

ROOT = Path(__file__).resolve().parent.parent.parent
LEDGER = ROOT / "corpus" / "reference" / "duyet-y-khoa.json"

Status = Literal["reviewed", "stale", "unreviewed"]


@dataclass(frozen=True)
class Reviewer:
    key: str
    name: str
    credentials: str
    institution: str
    independent: bool
    """False khi người duyệt cũng là người làm ra app.

    Tự duyệt phần mình viết không phải là vô giá trị, nhưng nó là một loại
    bảo đảm khác hẳn với việc được người ngoài soát. Giao diện phải nói đúng
    loại nào, và đây là lý do trường này tồn tại.
    """
    note: str | None = None


@dataclass(frozen=True)
class ReviewStatus:
    path: str
    status: Status
    reviewer: Reviewer | None = None
    reviewed_on: date | None = None
    scope: str | None = None
    """Mức độ đã soát: 'full' đọc kỹ từng dòng, 'skim' đọc lướt."""

    @property
    def is_trustworthy(self) -> bool:
        return self.status == "reviewed"

    def label_vi(self) -> str:
        if self.status == "unreviewed":
            return "Chưa có người duyệt"
        if self.status == "stale":
            return "Đã sửa sau khi duyệt — phần sửa chưa ai soát"
        r = self.reviewer
        who = f"{r.name}, {r.credentials}, {r.institution}"
        if not r.independent:
            who += " (đồng thời là người làm ra app)"
        if self.scope == "skim":
            return f"Đã đọc lướt bởi {who}, ngày {self.reviewed_on:%d/%m/%Y}"
        return f"Đã duyệt bởi {who}, ngày {self.reviewed_on:%d/%m/%Y}"


def content_hash(path: Path) -> str:
    """Băm nội dung file. Chuẩn hóa xuống dòng để không phụ thuộc hệ điều hành."""
    raw = path.read_bytes().replace(b"\r\n", b"\n")
    return hashlib.sha256(raw).hexdigest()


@lru_cache(maxsize=1)
def _ledger() -> dict:
    if not LEDGER.exists():
        return {"reviewers": {}, "reviews": {}}
    return json.loads(LEDGER.read_text(encoding="utf-8"))


@lru_cache(maxsize=1)
def reviewers() -> dict[str, Reviewer]:
    return {
        key: Reviewer(
            key=key,
            name=r["name"],
            credentials=r["credentials"],
            institution=r["institution"],
            independent=bool(r.get("independent", False)),
            note=r.get("note"),
        )
        for key, r in _ledger().get("reviewers", {}).items()
    }


def status(relative_path: str) -> ReviewStatus:
    """Trạng thái duyệt của một file, tính theo đường dẫn so với gốc repo."""
    entry = _ledger().get("reviews", {}).get(relative_path)
    if entry is None:
        return ReviewStatus(path=relative_path, status="unreviewed")

    full = ROOT / relative_path
    if not full.exists() or content_hash(full) != entry.get("sha256"):
        # Giữ lại tên người duyệt: biết "ai đã duyệt bản cũ" vẫn có ích khi
        # cần hỏi lại người đó về phần vừa sửa.
        return ReviewStatus(
            path=relative_path, status="stale",
            reviewer=reviewers().get(entry.get("reviewer")),
            reviewed_on=date.fromisoformat(entry["date"]),
            scope=entry.get("scope"),
        )

    return ReviewStatus(
        path=relative_path, status="reviewed",
        reviewer=reviewers().get(entry.get("reviewer")),
        reviewed_on=date.fromisoformat(entry["date"]),
        scope=entry.get("scope"),
    )


def summary() -> dict[Status, int]:
    """Đếm theo trạng thái trên toàn bộ file nội dung — dùng cho trang trạng thái."""
    out: dict[Status, int] = {"reviewed": 0, "stale": 0, "unreviewed": 0}
    for path in tracked_files():
        out[status(path).status] += 1
    return out


def tracked_files() -> tuple[str, ...]:
    """Mọi file nội dung mà việc duyệt có ý nghĩa.

    Gồm cả file dữ liệu tham chiếu, không chỉ bài viết: red-flags.yaml quyết
    định một bé sốt 38°C có được bảo đi cấp cứu hay không, nên nó là file
    cần duyệt kỹ nhất trong cả repo.
    """
    out = []
    for folder, pattern in (
        ("corpus/timeline", "*.md"),
        ("corpus/knowledge", "*.md"),
    ):
        out += sorted(
            str(p.relative_to(ROOT)) for p in (ROOT / folder).glob(pattern)
        )
    for name in (
        "corpus/reference/red-flags.yaml",
        "corpus/reference/normal-ranges-by-day.json",
        "corpus/reference/vaccination-vn.json",
    ):
        if (ROOT / name).exists():
            out.append(name)
    return tuple(out)
