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

from sqlalchemy import create_engine, inspect  # noqa: E402

from app.config import get_settings  # noqa: E402
from app.db import normalize_url  # noqa: E402
from app.models import Base  # noqa: E402

# Dùng chuỗi KẾT NỐI TRỰC TIẾP, không qua pooler. PgBouncer ở chế độ
# transaction không giữ được trạng thái mà DDL dài cần, và lỗi kiểu đó
# hiện ra rất khó hiểu.
DDL_URL = normalize_url(get_settings().ddl_url)

if DDL_URL.startswith("sqlite"):
    sys.exit(
        "Đang trỏ vào SQLite, không phải database production.\n\n"
        "Chạy `neon deploy` để sinh .env.local, hoặc đặt tay:\n"
        "    DATABASE_URL='postgresql://...' .venv/bin/python -I tools/tao_bang.py"
    )


def main() -> None:
    # Giấu mật khẩu khi in ra màn hình — dòng này rất hay bị chụp màn hình.
    an_toan = DDL_URL
    if "@" in an_toan:
        dau, cuoi = an_toan.rsplit("@", 1)
        if ":" in dau:
            an_toan = dau.rsplit(":", 1)[0] + ":****@" + cuoi

    print(f"Database: {an_toan}")
    engine = create_engine(DDL_URL, pool_pre_ping=True)
    Base.metadata.create_all(engine)
    with engine.connect() as conn:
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
