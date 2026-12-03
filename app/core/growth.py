"""
Tra chuẩn tăng trưởng WHO và đánh giá cân nặng.

Dữ liệu: corpus/reference/who-*.json, sinh ra từ WHO Child Growth Standards
(2006), bảng "Expanded tables" theo từng NGÀY tuổi.

Chỉ dùng thư viện chuẩn — không pandas, không scipy. Công thức LMS:

    z = ((x / M) ** L - 1) / (L * S)      khi L != 0
    z = ln(x / M) / S                      khi L == 0

Module này không biết gì về HTTP và không biết gì về database.

⚠️ Bắt buộc ghi credit "WHO Child Growth Standards (2006)" ở mọi chỗ hiển thị.
"""

from __future__ import annotations

import json
import math
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Literal

REFERENCE_DIR = Path(__file__).resolve().parent.parent.parent / "corpus" / "reference"

Measure = Literal["weight", "length", "hc"]
Sex = Literal["boy", "girl"]

ATTRIBUTION = "WHO Child Growth Standards (2006)"

# Hai quy tắc cứng cho tháng đầu
MAX_PHYSIOLOGIC_LOSS_PCT = 10.0
REGAIN_BIRTH_WEIGHT_BY_DAY = 14


@dataclass(frozen=True)
class GrowthPoint:
    z: float
    percentile: float
    measure: Measure
    day: int
    value: float


@lru_cache(maxsize=12)
def _table(measure: Measure, sex: Sex) -> dict[int, dict]:
    path = REFERENCE_DIR / f"who-{measure}-{'boys' if sex == 'boy' else 'girls'}.json"
    if not path.exists():
        raise FileNotFoundError(
            f"Thiếu {path.name}. Chạy: python3 -I tools/convert_who_tables.py"
        )
    payload = json.loads(path.read_text(encoding="utf-8"))
    return {row["day"]: row for row in payload["data"]}


def z_score(value: float, L: float, M: float, S: float) -> float:
    """Công thức LMS của WHO."""
    if L == 0:
        return math.log(value / M) / S
    return ((value / M) ** L - 1) / (L * S)


def percentile_from_z(z: float) -> float:
    """Hàm phân phối chuẩn tích lũy, đổi ra phần trăm."""
    return 0.5 * (1 + math.erf(z / math.sqrt(2))) * 100


def evaluate(
    value: float, *, measure: Measure, sex: Sex, age_days: int
) -> GrowthPoint | None:
    """
    Đánh giá một chỉ số so với chuẩn WHO.

    value    : kg cho weight, cm cho length và hc
    age_days : dùng TUỔI HIỆU CHỈNH nếu bé sinh non (xem core/baby.py)

    Trả về None khi ngoài phạm vi bảng — tầng trên phải xử lý, không được
    đoán bừa.
    """
    if age_days < 0:
        return None
    table = _table(measure, sex)
    row = table.get(age_days)
    if row is None:
        return None

    z = z_score(value, row["L"], row["M"], row["S"])
    return GrowthPoint(
        z=round(z, 3),
        percentile=round(percentile_from_z(z), 1),
        measure=measure,
        day=age_days,
        value=value,
    )


@dataclass(frozen=True)
class WeightAssessment:
    """Đánh giá cân nặng trong tháng đầu."""

    level: Literal["green", "yellow", "red"]
    headline: str
    detail: str
    loss_pct: float | None = None
    growth: GrowthPoint | None = None


def assess_weight(
    *,
    current_g: int,
    birth_g: int,
    age_days: int,
    corrected_age_days: int,
    sex: Sex,
) -> WeightAssessment:
    """
    Đánh giá cân nặng theo hai quy tắc cứng của tháng đầu, rồi mới tới
    chuẩn WHO.

    Dùng TUỔI THỰC cho mốc 14 ngày (đó là mốc lâm sàng tính từ lúc sinh),
    và TUỔI HIỆU CHỈNH để tra chuẩn WHO.
    """
    loss_pct = (birth_g - current_g) / birth_g * 100 if birth_g else 0.0
    growth = evaluate(
        current_g / 1000, measure="weight", sex=sex, age_days=corrected_age_days
    )

    if loss_pct > MAX_PHYSIOLOGIC_LOSS_PCT:
        return WeightAssessment(
            level="red",
            headline="Bé sụt cân nhiều hơn mức bình thường",
            detail=(
                f"Bé đã sụt {loss_pct:.1f}% so với cân nặng lúc sinh, vượt ngưỡng "
                f"{MAX_PHYSIOLOGIC_LOSS_PCT:.0f}%. Hãy cho bé đi khám để được đánh "
                "giá việc bú và tìm nguyên nhân."
            ),
            loss_pct=round(loss_pct, 1),
            growth=growth,
        )

    if age_days >= REGAIN_BIRTH_WEIGHT_BY_DAY and current_g < birth_g:
        return WeightAssessment(
            level="red",
            headline="Bé chưa lấy lại cân nặng lúc sinh",
            detail=(
                f"Đến ngày thứ {age_days}, bé vẫn nhẹ hơn lúc sinh. Hầu hết các bé "
                f"lấy lại cân nặng lúc sinh trong vòng {REGAIN_BIRTH_WEIGHT_BY_DAY} "
                "ngày. Hãy cho bé đi khám."
            ),
            loss_pct=round(loss_pct, 1),
            growth=growth,
        )

    if loss_pct > 0:
        return WeightAssessment(
            level="green",
            headline="Sụt cân trong mức bình thường",
            detail=(
                f"Bé sụt {loss_pct:.1f}% so với lúc sinh. Hầu hết trẻ sơ sinh sụt "
                "5–7% trong 3–4 ngày đầu rồi tăng trở lại. Bạn không làm gì sai cả."
            ),
            loss_pct=round(loss_pct, 1),
            growth=growth,
        )

    if growth is None:
        return WeightAssessment(
            level="green",
            headline="Bé đã tăng cân so với lúc sinh",
            detail="Đây là dấu hiệu tốt.",
            loss_pct=round(loss_pct, 1),
        )

    gained = current_g - birth_g
    return WeightAssessment(
        level="green",
        headline=f"Bé đã tăng {gained}g so với lúc sinh",
        detail=(
            f"Cân nặng của bé nằm ở khoảng phân vị {growth.percentile:.0f} theo "
            f"chuẩn tăng trưởng của {ATTRIBUTION}. "
            "Khoảng phân vị không phải điểm số — bé ở phân vị 10 hay 90 đều có thể "
            "hoàn toàn khỏe mạnh. Điều quan trọng là bé tăng cân đều."
        ),
        loss_pct=round(loss_pct, 1),
        growth=growth,
    )
