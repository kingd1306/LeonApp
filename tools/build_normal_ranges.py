#!/usr/bin/env python3
"""
Sinh corpus/reference/normal-ranges-by-day.json.

Khoảng bình thường của tháng đầu là quy tắc, không phải bảng tra ngẫu nhiên.
Viết quy tắc ra code để người sau đọc được VÌ SAO mỗi ngày có con số đó,
thay vì phải tin một bảng số chép tay.

Quy ước: age_days = số ngày đã trôi qua kể từ lúc sinh (sinh hôm nay = 0).
"Ngày thứ N" của dân gian và y tế = age_days + 1.

Chạy: python3 -I tools/build_normal_ranges.py
"""

from __future__ import annotations

import json
from pathlib import Path

OUT = Path(__file__).resolve().parent.parent / "corpus" / "reference" / "normal-ranges-by-day.json"

MAX_AGE = 40  # 30 ngày + vùng đệm 10 ngày


def wet_min(age_days: int) -> int:
    """Quy tắc đếm tã ướt: ngày thứ N thì tối thiểu N lần, trần ở 6.

    Lý do có trần: khi sữa đã về, 6 tã ướt nặng mỗi 24 giờ là mốc đủ nước
    dùng suốt những tháng sau, không tăng tiếp theo ngày tuổi.
    """
    return min(age_days + 1, 6)


def stool_rule(age_days: int) -> dict:
    if age_days <= 1:
        return {
            "min_per_day": 1,
            "expected_colors": ["meconium"],
            "note": "Phân su đen xanh, dính. Phải ra trong 24–48 giờ đầu.",
        }
    if age_days == 2:
        return {
            "min_per_day": 1,
            "expected_colors": ["meconium", "transitional"],
            "note": "Phân chuyển tiếp xanh nâu — bằng chứng bé đang nhận sữa.",
        }
    if age_days <= 20:
        return {
            "min_per_day": 3,
            "expected_colors": ["transitional", "yellow", "green"],
            "note": "Phân vàng hạt, từ 3 lần/ngày trở lên.",
        }
    # Từ khoảng tuần 4, bé bú mẹ có thể giãn cữ đi ngoài
    return {
        "min_per_day": 1,
        "expected_colors": ["yellow", "green", "brown"],
        "note": (
            "Từ tuần thứ 4, một số bé bú mẹ vài ngày mới đi một lần. "
            "Bình thường NẾU phân mềm, bé bú tốt và tăng cân đều."
        ),
        "relaxed": True,
    }


def build() -> dict:
    return {
        "_about": (
            "Khoảng bình thường theo ngày tuổi cho trẻ 0–30 ngày (có vùng đệm). "
            "File này do code đọc trực tiếp để đối chiếu nhật ký, KHÔNG đưa qua AI. "
            "Sinh ra bởi tools/build_normal_ranges.py — sửa quy tắc ở đó, đừng sửa tay file này."
        ),
        "_review": {
            "reviewed_by": (
                "CHƯA CÓ NGƯỜI DUYỆT — bắt buộc có bác sĩ nhi hoặc nữ hộ sinh "
                "Việt Nam duyệt trước khi dùng thật"
            )
        },
        "_rules": {
            "wet_diapers": "Ngày thứ N → tối thiểu N tã ướt, trần ở 6.",
            "feeds": "8–12 cữ mỗi 24 giờ suốt tháng đầu. Dưới 8 là dấu hiệu cần xem lại.",
            "sleep": "Tổng 14–17 giờ mỗi 24 giờ, chia thành nhiều giấc ngắn.",
            "max_awake_gap_hours": (
                "Trước khi lấy lại cân nặng lúc sinh: đánh thức bú nếu quá 3 giờ. "
                "Sau đó để bé tự dậy."
            ),
        },
        "days": [
            {
                "age_days": d,
                "day_of_life": d + 1,
                "wet_diapers_min": wet_min(d),
                "stool": stool_rule(d),
                "feeds_min_per_day": 8,
                "feeds_typical_max": 12,
                "sleep_hours_min": 14,
                "sleep_hours_max": 17,
                "wake_to_feed_after_hours": 3 if d < 14 else None,
            }
            for d in range(MAX_AGE + 1)
        ],
    }


if __name__ == "__main__":
    OUT.write_text(
        json.dumps(build(), ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(f"Đã ghi {OUT.name}")
