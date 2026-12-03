#!/usr/bin/env python3
"""
Tải danh mục chủ đề 0-1 tháng từ API công khai của Bebbo (UNICEF)
để ĐỐI CHIẾU khi viết corpus tiếng Việt.

⚠️  QUAN TRỌNG — ĐÂY LÀ CÔNG CỤ DÀNH CHO LÚC VIẾT NỘI DUNG, KHÔNG PHẢI CODE CỦA APP.

Nội dung của Bebbo KHÔNG được đưa vào Leon App. Điều khoản của họ ghi rõ nội dung
chỉ dùng cho "personal, domestic and private use" và UNICEF không sở hữu toàn bộ
(một phần cấp phép từ Raising Children Network Australia).

Công cụ này chỉ dùng để:
  1. Kiểm tra 30 bài tiếng Việt của ta có bỏ sót chủ đề quan trọng nào không
  2. Đối chiếu thuật ngữ y khoa
  3. Xem UNICEF ưu tiên chủ đề nào cho tháng đầu

Kết quả ghi vào vendor/bebbo-reference/ (bị git bỏ qua).

Dùng:
    python3 -I tools/fetch_bebbo_reference.py
"""

import json
import urllib.request
from collections import Counter
from pathlib import Path

API = "https://bebbo.app/api"
OUT = Path(__file__).resolve().parent.parent / "vendor" / "bebbo-reference"


def get(endpoint: str):
    req = urllib.request.Request(
        f"{API}/{endpoint}",
        headers={"User-Agent": "corpus-reference-tool/1.0"},
    )
    with urllib.request.urlopen(req, timeout=120) as r:
        return json.loads(r.read().decode("utf-8"))


def as_list(payload):
    """API bọc kết quả trong {status, langcode, datetime, data: [...]}."""
    if isinstance(payload, list):
        return payload
    if isinstance(payload, dict) and isinstance(payload.get("data"), list):
        return payload["data"]
    return []


def vocabularies(payload) -> dict:
    """Taxonomy: {..., data: {child_age: [...], category: [...], ...}}."""
    data = payload.get("data") if isinstance(payload, dict) else None
    return data if isinstance(data, dict) else {}


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)

    print("Đang tải taxonomies...")
    taxonomies = get("taxonomies/en/all")
    (OUT / "taxonomies.json").write_text(
        json.dumps(taxonomies, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    vocab = vocabularies(taxonomies)
    print(f"  {len(vocab)} từ vựng: {', '.join(sorted(vocab))}")

    # Bucket tuổi "tháng đầu": days_from = 0, days_to khoảng 31
    first_month_ids = set()
    for item in vocab.get("child_age", []):
        if item.get("days_from") == 0 and 25 <= (item.get("days_to") or 0) <= 40:
            first_month_ids.add(item["id"])
            print(f"  bucket tuổi: id={item['id']} name={item.get('name')!r} "
                  f"days={item.get('days_from')}-{item.get('days_to')} "
                  f"buffer={item.get('buffers_days')}")

    if not first_month_ids:
        print("  ! Không tìm thấy bucket tuổi tháng đầu — kiểm tra taxonomies.json")

    categories = {
        c["id"]: c.get("name", f"(id {c['id']})")
        for c in vocab.get("category", [])
        if isinstance(c, dict) and "id" in c
    }

    print("Đang tải articles (khoảng 3.7MB)...")
    articles = as_list(get("articles/en"))
    print(f"  tổng: {len(articles)} bài")

    matched = [
        a for a in articles
        if isinstance(a, dict)
        and first_month_ids & set(a.get("child_age") or [])
    ]
    print(f"  gắn nhãn tháng đầu: {len(matched)} bài")

    by_category = Counter(
        categories.get(a.get("category"), f"(id {a.get('category')})")
        for a in matched
    )

    lines = [
        "# Danh mục chủ đề 0–1 tháng của Bebbo (UNICEF)",
        "",
        "⚠️ **Chỉ để ĐỐI CHIẾU khi viết corpus.** Không sao chép nội dung vào Leon App.",
        "Xem `vendor/README.md` và §9 của đặc tả.",
        "",
        f"Nguồn: `{API}/articles/en` · {len(matched)}/{len(articles)} bài gắn nhãn tháng đầu",
        "",
        "## Phân bổ theo chủ đề",
        "",
        "| Chủ đề | Số bài |",
        "|---|---|",
    ]
    lines += [f"| {name} | {n} |" for name, n in by_category.most_common()]
    lines += ["", "## Tiêu đề bài viết", ""]

    for name, _ in by_category.most_common():
        lines.append(f"### {name}")
        lines.append("")
        for a in matched:
            if categories.get(a.get("category"), f"(id {a.get('category')})") == name:
                lines.append(f"- {a.get('title', '(không tiêu đề)')}")
        lines.append("")

    (OUT / "chu-de-thang-dau.md").write_text("\n".join(lines), encoding="utf-8")

    (OUT / "titles.json").write_text(
        json.dumps(
            [
                {
                    "id": a.get("id"),
                    "title": a.get("title"),
                    "category": categories.get(a.get("category")),
                    "summary": a.get("summary"),
                }
                for a in matched
            ],
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )

    # Nội dung đầy đủ — làm nguyên liệu thô để viết lại bằng tiếng Việt.
    # KHÔNG đưa thẳng vào app: body là HTML tiếng Anh, chưa theo cấu trúc
    # 🟢🟡🔴 của Leon App và chưa có ngữ cảnh Việt Nam.
    (OUT / "articles-full.json").write_text(
        json.dumps(
            [
                {
                    "id": a.get("id"),
                    "title": a.get("title"),
                    "category": categories.get(a.get("category")),
                    "summary": a.get("summary"),
                    "body": a.get("body"),
                    "premature": a.get("premature"),
                    "related_articles": a.get("related_articles"),
                }
                for a in matched
            ],
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )

    print(f"\nXong → {OUT}")
    print("  chu-de-thang-dau.md   (danh mục đối chiếu)")
    print("  titles.json           (tiêu đề + tóm tắt)")
    print("  articles-full.json    (nội dung đầy đủ — nguyên liệu viết lại)")
    print("  taxonomies.json")


if __name__ == "__main__":
    main()
