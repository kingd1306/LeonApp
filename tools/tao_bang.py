#!/usr/bin/env python3
"""
Tạo bảng trên database production, chạy MỘT LẦN trước lần deploy đầu tiên.

Vì sao không để app tự tạo lúc khởi động: trên Vercel mỗi lần gọi có thể là
một tiến trình mới, nên việc tạo bảng sẽ chạy đi chạy lại và có thể chạy
đồng thời. Chạy tay một lần thì biết chắc nó đã xong, và biết chắc nó xong
TRƯỚC khi có ai mở app.

Dùng (chạy trên máy mình, trỏ vào database production):

    DATABASE_URL='postgresql://...' .venv/bin/python -I tools/tao_bang.py
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

if not os.environ.get("DATABASE_URL"):
    sys.exit(
        "Chưa đặt DATABASE_URL.\n\n"
        "    DATABASE_URL='postgresql://...' .venv/bin/python -I tools/tao_bang.py"
    )

from app.db import DATABASE_URL, engine, init_db  # noqa: E402
from app.models import Base  # noqa: E402


def main() -> None:
    # Giấu mật khẩu khi in ra màn hình — dòng này rất hay bị chụp màn hình.
    an_toan = DATABASE_URL
    if "@" in an_toan:
        dau, cuoi = an_toan.rsplit("@", 1)
        if ":" in dau:
            an_toan = dau.rsplit(":", 1)[0] + ":****@" + cuoi

    print(f"Database: {an_toan}")
    init_db()
    with engine.connect() as conn:
        from sqlalchemy import inspect
        bang = sorted(inspect(conn).get_table_names())
    print(f"\nĐã tạo {len(bang)} bảng:")
    for b in bang:
        print(f"  - {b}")
    thieu = sorted(set(Base.metadata.tables) - set(bang))
    if thieu:
        sys.exit(f"\n⚠️ Còn thiếu: {', '.join(thieu)}")
    print("\nXong. Giờ deploy được rồi.")


if __name__ == "__main__":
    main()
