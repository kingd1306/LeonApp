"""
Đối chiếu nhật ký với khoảng bình thường theo ngày tuổi.

Đây là chỗ app trả lời câu hỏi thật của bố mẹ: "con bú thế này đã đủ chưa?",
"ít tã thế có sao không?" — bằng dữ liệu của chính con mình, không phải bằng
một bài viết chung chung.

⚠️ Cửa sổ thời gian là 24 GIỜ QUA, không phải "từ 0h hôm nay".

Lý do không dùng ngày lịch: lúc 9 giờ sáng, không bé nào bú đủ 8 cữ kể từ
nửa đêm. Đối chiếu theo ngày lịch sẽ báo động đỏ mỗi sáng cho mọi bé khỏe
mạnh — và một app báo động sai mỗi sáng là app bị tắt thông báo sau ba ngày.
Cửa sổ trượt 24 giờ luôn so sánh đúng đơn vị với ngưỡng y tế (vốn là
"mỗi 24 giờ"), và không có khái niệm ngày chưa đầy.

Module này không biết gì về HTTP và không biết gì về database.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Literal

REFERENCE = (
    Path(__file__).resolve().parent.parent.parent
    / "corpus" / "reference" / "normal-ranges-by-day.json"
)

Level = Literal["green", "yellow", "red", "unknown"]
_ORDER = {"unknown": 0, "green": 1, "yellow": 2, "red": 3}

WINDOW_HOURS = 24

# Màu phân là tín hiệu y tế, không phải ghi chú. Khớp với red-flags.yaml.
CRITICAL_COLORS = {
    "white": "Phân bạc màu hoặc trắng như đất sét — đi khám sớm để loại trừ bệnh đường mật.",
    "red": "Phân có máu đỏ — đi khám ngay.",
}
BLACK_AFTER_MECONIUM_DAY = 3


@lru_cache(maxsize=1)
def _table() -> list[dict]:
    if not REFERENCE.exists():
        raise FileNotFoundError(
            "Thiếu normal-ranges-by-day.json. "
            "Chạy: python3 -I tools/build_normal_ranges.py"
        )
    return json.loads(REFERENCE.read_text(encoding="utf-8"))["days"]


def expectation(age_days: int) -> dict | None:
    """Khoảng bình thường của một ngày tuổi. None khi ngoài phạm vi app."""
    days = _table()
    if age_days < 0 or age_days >= len(days):
        return None
    return days[age_days]


@dataclass(frozen=True)
class Metric:
    key: str
    label: str
    value: str
    expected: str
    level: Level
    message: str


@dataclass(frozen=True)
class DaySummary:
    level: Level
    metrics: tuple[Metric, ...]
    alerts: tuple[str, ...]
    window_hours: int = WINDOW_HOURS

    @property
    def has_alert(self) -> bool:
        return bool(self.alerts)


def _worst(levels: list[Level]) -> Level:
    return max(levels, key=lambda l: _ORDER[l]) if levels else "unknown"


def _feeds(count: int, exp: dict) -> Metric:
    lo = exp["feeds_min_per_day"]
    if count == 0:
        level, msg = "unknown", "Chưa ghi cữ bú nào trong 24 giờ qua."
    elif count < lo:
        level = "yellow"
        msg = (
            f"Mới {count} cữ trong 24 giờ qua, ít hơn mức {lo} cữ thường thấy. "
            "Nếu bạn có ghi thiếu thì bỏ qua; nếu đúng là bé bú ít thì nên cho "
            "bú thường xuyên hơn và hỏi nhân viên y tế."
        )
    else:
        level = "green"
        msg = f"{count} cữ trong 24 giờ qua — nằm trong khoảng thường thấy ở tuổi này."
    return Metric(
        key="feeds", label="Cữ bú", value=f"{count} cữ",
        expected=f"≥ {lo} cữ / 24 giờ", level=level, message=msg,
    )


def _wet(count: int, exp: dict) -> Metric:
    lo = exp["wet_diapers_min"]
    if count == 0:
        level, msg = "unknown", "Chưa ghi tã ướt nào trong 24 giờ qua."
    elif count < lo:
        level = "yellow"
        msg = (
            f"{count} tã ướt, ít hơn mức {lo} của ngày thứ {exp['day_of_life']}. "
            "Số tã ướt là dấu hiệu đáng tin nhất cho biết bé có nhận đủ sữa không. "
            "Hãy cho bú thường xuyên hơn và gọi nhân viên y tế nếu không cải thiện."
        )
    else:
        level = "green"
        msg = f"{count} tã ướt — đạt mức {lo} của ngày thứ {exp['day_of_life']}."
    return Metric(
        key="wet", label="Tã ướt", value=f"{count} lần",
        expected=f"≥ {lo} lần / 24 giờ", level=level, message=msg,
    )


def _stool(count: int, exp: dict) -> Metric:
    rule = exp["stool"]
    lo = rule["min_per_day"]
    if count >= lo:
        level, msg = "green", f"{count} lần đi ngoài. {rule['note']}"
    elif count == 0 and rule.get("relaxed"):
        level, msg = "green", rule["note"]
    elif rule.get("relaxed"):
        level, msg = "green", f"{count} lần. {rule['note']}"
    else:
        level = "yellow"
        msg = (
            f"{count} lần đi ngoài, ít hơn mức {lo} của ngày thứ {exp['day_of_life']}. "
            f"{rule['note']} Hãy theo dõi cùng với số tã ướt và cân nặng."
        )
    return Metric(
        key="stool", label="Đi ngoài", value=f"{count} lần",
        expected=f"≥ {lo} lần / 24 giờ", level=level, message=msg,
    )


def _sleep(seconds: int, exp: dict) -> Metric:
    hours = seconds / 3600
    lo, hi = exp["sleep_hours_min"], exp["sleep_hours_max"]
    if seconds == 0:
        level, msg = "unknown", "Chưa ghi giấc ngủ nào trong 24 giờ qua."
    elif hours < lo:
        level = "unknown"
        msg = (
            f"Đã ghi {hours:.1f} giờ ngủ. Trẻ sơ sinh ngủ {lo}–{hi} giờ mỗi ngày, "
            "nhưng hầu như không ai ghi lại được hết các giấc ngắn — con số thấp "
            "ở đây thường là do ghi thiếu, không phải do bé ngủ ít."
        )
    else:
        level = "green"
        msg = f"{hours:.1f} giờ ngủ trong 24 giờ qua, nằm trong khoảng {lo}–{hi} giờ."
    return Metric(
        key="sleep", label="Giấc ngủ", value=f"{hours:.1f} giờ",
        expected=f"{lo}–{hi} giờ / 24 giờ", level=level, message=msg,
    )


def diaper_color_alerts(colors: list[str], age_days: int) -> tuple[str, ...]:
    """Cờ đỏ từ màu phân. Thuần code — không bao giờ qua AI."""
    out: list[str] = []
    seen = set()
    for c in colors:
        if c in seen:
            continue
        seen.add(c)
        if c in CRITICAL_COLORS:
            out.append(CRITICAL_COLORS[c])
        elif c == "black" and age_days >= BLACK_AFTER_MECONIUM_DAY:
            out.append(
                "Phân đen sau khi bé đã đi phân vàng — khác với phân su của "
                "những ngày đầu. Đi khám ngay."
            )
    return tuple(out)


def summarize(
    *,
    age_days: int,
    feed_count: int,
    wet_count: int,
    stool_count: int,
    sleep_seconds: int,
    stool_colors: list[str] | None = None,
) -> DaySummary | None:
    """Đối chiếu 24 giờ qua với khoảng bình thường. None khi ngoài phạm vi."""
    exp = expectation(age_days)
    if exp is None:
        return None

    metrics = (
        _feeds(feed_count, exp),
        _wet(wet_count, exp),
        _stool(stool_count, exp),
        _sleep(sleep_seconds, exp),
    )
    alerts = diaper_color_alerts(stool_colors or [], age_days)
    level: Level = "red" if alerts else _worst([m.level for m in metrics])
    return DaySummary(level=level, metrics=metrics, alerts=alerts)
