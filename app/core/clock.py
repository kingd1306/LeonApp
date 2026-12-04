"""
Giờ địa phương.

App lưu mọi mốc thời gian bằng UTC — đó là cách đúng và không đổi. Nhưng
bố mẹ không sống ở UTC. Chừng nào app còn tự ghi giờ bằng nút bấm thì sai
lệch này không ai thấy: bấm lúc nào thì khoảng cách giữa hai lần bấm vẫn
đúng. Nó lộ ra ngay khi bố mẹ TỰ NHẬP giờ — gõ "02:30" cho cữ bú đêm, app
hiểu thành 02:30 UTC, tức 09:30 sáng giờ Việt Nam, và cữ bú lúc rạng sáng
nhảy sang hôm sau.

Vì vậy mọi chỗ hiện giờ ra màn hình và mọi chỗ đọc giờ từ biểu mẫu đều phải
đi qua hai hàm dưới đây. Không có ngoại lệ.

`Baby.timezone_name` đã có sẵn trong mô hình dữ liệu từ đầu, mặc định
`Asia/Ho_Chi_Minh`, chỉ là chưa ai dùng tới.
"""

from __future__ import annotations

from datetime import datetime, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

MAC_DINH = "Asia/Ho_Chi_Minh"


def tz(name: str | None) -> ZoneInfo:
    """Múi giờ của hồ sơ. Tên hỏng thì lùi về giờ Việt Nam chứ không ném lỗi:
    một trang nhật ký lệch giờ vẫn hơn một trang không mở được."""
    try:
        return ZoneInfo(name or MAC_DINH)
    except (ZoneInfoNotFoundError, ValueError):
        return ZoneInfo(MAC_DINH)


def as_utc(dt: datetime) -> datetime:
    """SQLite trả về datetime không có tzinfo. Coi đó là UTC, vì app chỉ ghi UTC."""
    return dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt


def to_local(dt: datetime, name: str | None) -> datetime:
    """UTC → giờ địa phương, để hiển thị."""
    return as_utc(dt).astimezone(tz(name))


def from_local(naive: datetime, name: str | None) -> datetime:
    """Giờ địa phương bố mẹ gõ vào → UTC, để lưu."""
    if naive.tzinfo is not None:
        return naive.astimezone(timezone.utc)
    return naive.replace(tzinfo=tz(name)).astimezone(timezone.utc)


def now_local(name: str | None) -> datetime:
    return datetime.now(tz(name))
