#!/usr/bin/env python3
"""
Ghi lại việc một người đã duyệt nội dung.

Mã băm của file được ghi lại TẠI THỜI ĐIỂM DUYỆT. Sau đó, bất kỳ thay đổi
nào trong file — dù chỉ một dấu phẩy — cũng làm file quay về trạng thái
"đã sửa sau khi duyệt". Đây là lý do công cụ này tồn tại thay vì sửa tay
một trường `reviewed:` trong front matter.

Dùng:
    python3 -I tools/ghi_duyet.py --nguoi-duyet <khóa> --ngay 2026-12-04 \
        [--muc-do full|skim] [--file <đường dẫn> ...]

Không truyền --file thì ghi cho TẤT CẢ file nội dung.
Người duyệt phải đã có trong corpus/reference/duyet-y-khoa.json.
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app.core import review  # noqa: E402


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--nguoi-duyet", required=True)
    ap.add_argument("--ngay", required=True)
    ap.add_argument("--muc-do", default="full", choices=("full", "skim"))
    ap.add_argument("--file", nargs="*", default=None)
    args = ap.parse_args()

    ngay = date.fromisoformat(args.ngay)
    if ngay > date.today():
        sys.exit("Ngày duyệt không thể ở tương lai.")

    ledger = json.loads(review.LEDGER.read_text(encoding="utf-8"))
    if args.nguoi_duyet not in ledger.get("reviewers", {}):
        sys.exit(
            f"Chưa có người duyệt {args.nguoi_duyet!r} trong {review.LEDGER.name}. "
            "Thêm vào mục 'reviewers' trước, kèm bằng cấp và nơi công tác."
        )

    targets = args.file or list(review.tracked_files())
    ledger.setdefault("reviews", {})
    for rel in targets:
        full = ROOT / rel
        if not full.exists():
            print(f"  ! bỏ qua, không có file: {rel}")
            continue
        ledger["reviews"][rel] = {
            "reviewer": args.nguoi_duyet,
            "date": args.ngay,
            "scope": args.muc_do,
            "sha256": review.content_hash(full),
        }
        print(f"  ✓ {rel}")

    review.LEDGER.write_text(
        json.dumps(ledger, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(f"\nGhi {len(targets)} file → {review.LEDGER}")


if __name__ == "__main__":
    main()
