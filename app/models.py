"""
Mô hình dữ liệu.

Cấu trúc nhật ký tham chiếu từ bckenstler/finnberry (MIT), có sửa để lấp
ba lỗ hổng của nó: created_by (ai ghi), client_uid (chống ghi trùng khi
mạng chập chờn), deleted_at (soft delete).
"""

from __future__ import annotations

import enum
import secrets
from datetime import date, datetime, timezone

from sqlalchemy import (
    Boolean, Date, DateTime, Enum, ForeignKey, Integer, Numeric, String, Text,
    UniqueConstraint, Index,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

TOKEN_BYTES = 24  # -> 32 ký tự base64url


def new_token() -> str:
    return secrets.token_urlsafe(TOKEN_BYTES)


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Base(DeclarativeBase):
    pass


class Sex(str, enum.Enum):
    boy = "boy"
    girl = "girl"


class FeedingType(str, enum.Enum):
    breast = "breast"
    bottle = "bottle"


class BreastSide(str, enum.Enum):
    left = "left"
    right = "right"
    both = "both"


class BottleContent(str, enum.Enum):
    formula = "formula"
    expressed_breast_milk = "expressed_breast_milk"


class SleepType(str, enum.Enum):
    nap = "nap"
    night = "night"


class DiaperType(str, enum.Enum):
    wet = "wet"
    dirty = "dirty"
    both = "both"
    dry = "dry"


class DiaperColor(str, enum.Enum):
    """Màu phân là TÍN HIỆU Y TẾ ở tuổi này, không phải ghi chú tự do.
    Trắng và đỏ là cờ đỏ — xem corpus/reference/red-flags.yaml."""

    meconium = "meconium"      # phân su, đen xanh, 1-2 ngày đầu
    transitional = "transitional"  # chuyển tiếp, xanh nâu
    yellow = "yellow"          # vàng hạt, hoa cà hoa cải
    green = "green"
    brown = "brown"
    black = "black"            # 🔴 sau khi đã đi phân vàng
    red = "red"                # 🔴 có máu
    white = "white"            # 🔴 bạc màu
    other = "other"


class DiaperConsistency(str, enum.Enum):
    watery = "watery"
    loose = "loose"
    soft = "soft"
    formed = "formed"
    hard = "hard"


class ActivityType(str, enum.Enum):
    """Hoạt động có bấm giờ, ngoài bú và ngủ.

    Một bảng chung thay vì mỗi hoạt động một bảng: tummy time hôm nay, và
    phần "Hoạt động" còn để trống sẽ thêm vào đây mà không cần đổi cấu trúc
    bảng lần nữa — đổi cấu trúc trên database đã có dữ liệu thật là việc
    đắt, nên tránh được lần nào hay lần đó."""

    tummy_time = "tummy_time"


class MeasuredPlace(str, enum.Enum):
    home = "home"
    clinic = "clinic"


class Baby(Base):
    __tablename__ = "baby"

    id: Mapped[int] = mapped_column(primary_key=True)
    secret_token: Mapped[str] = mapped_column(
        String(64), unique=True, index=True, default=new_token
    )
    name: Mapped[str] = mapped_column(String(100))
    birth_datetime: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    sex: Mapped[Sex] = mapped_column(Enum(Sex))
    birth_weight_g: Mapped[int | None] = mapped_column(Integer)

    # Sinh non — xem app/core/baby.py §tuổi hiệu chỉnh
    planned_term_date: Mapped[date | None] = mapped_column(Date)
    is_premature: Mapped[bool] = mapped_column(Boolean, default=False)

    timezone_name: Mapped[str] = mapped_column(String(64), default="Asia/Ho_Chi_Minh")

    # Nhịp sinh hoạt bố mẹ tự chỉnh. NULL = để app tự tính từ ngày tuổi và
    # nhật ký. Lưu ba con số thay vì cả bảng giờ: bảng giờ dựng lại được từ
    # ba con số này, còn lưu bảng giờ thì nó cũ đi theo từng ngày tuổi.
    routine_feeds_per_day: Mapped[int | None] = mapped_column(Integer)
    routine_feed_minutes: Mapped[int | None] = mapped_column(Integer)
    routine_start_minute: Mapped[int | None] = mapped_column(Integer)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    caregivers: Mapped[list[Caregiver]] = relationship(back_populates="baby")

    def rotate_token(self) -> str:
        """Đổi mã để thu hồi link cũ."""
        self.secret_token = new_token()
        return self.secret_token


class Caregiver(Base):
    """Ai đang ghi. Lỗ hổng của finnberry — không có trường này thì việc
    bàn giao ca đêm mất nửa giá trị."""

    __tablename__ = "caregiver"

    id: Mapped[int] = mapped_column(primary_key=True)
    baby_id: Mapped[int] = mapped_column(ForeignKey("baby.id"), index=True)
    display_name: Mapped[str] = mapped_column(String(50))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    baby: Mapped[Baby] = relationship(back_populates="caregivers")


class _Entry:
    """Phần chung của mọi bản ghi nhật ký."""

    id: Mapped[int] = mapped_column(primary_key=True)
    note: Mapped[str | None] = mapped_column(Text)
    client_uid: Mapped[str | None] = mapped_column(String(64))
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class FeedingRecord(Base, _Entry):
    __tablename__ = "feeding_record"
    __table_args__ = (
        UniqueConstraint("baby_id", "client_uid", name="uq_feeding_client_uid"),
        Index("ix_feeding_baby_started", "baby_id", "started_at"),
    )

    baby_id: Mapped[int] = mapped_column(ForeignKey("baby.id"))
    created_by: Mapped[int | None] = mapped_column(ForeignKey("caregiver.id"))

    feeding_type: Mapped[FeedingType] = mapped_column(Enum(FeedingType))
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    # NULL = cữ bú đang diễn ra. Không cần bảng timer riêng.
    ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    side: Mapped[BreastSide | None] = mapped_column(Enum(BreastSide))
    left_duration_s: Mapped[int | None] = mapped_column(Integer)
    right_duration_s: Mapped[int | None] = mapped_column(Integer)

    amount_ml: Mapped[int | None] = mapped_column(Integer)
    bottle_content: Mapped[BottleContent | None] = mapped_column(Enum(BottleContent))


class SleepRecord(Base, _Entry):
    __tablename__ = "sleep_record"
    __table_args__ = (
        UniqueConstraint("baby_id", "client_uid", name="uq_sleep_client_uid"),
        Index("ix_sleep_baby_started", "baby_id", "started_at"),
    )

    baby_id: Mapped[int] = mapped_column(ForeignKey("baby.id"))
    created_by: Mapped[int | None] = mapped_column(ForeignKey("caregiver.id"))

    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    sleep_type: Mapped[SleepType] = mapped_column(Enum(SleepType), default=SleepType.nap)
    quality: Mapped[int | None] = mapped_column(Integer)


class DiaperRecord(Base, _Entry):
    __tablename__ = "diaper_record"
    __table_args__ = (
        UniqueConstraint("baby_id", "client_uid", name="uq_diaper_client_uid"),
        Index("ix_diaper_baby_occurred", "baby_id", "occurred_at"),
    )

    baby_id: Mapped[int] = mapped_column(ForeignKey("baby.id"))
    created_by: Mapped[int | None] = mapped_column(ForeignKey("caregiver.id"))

    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    diaper_type: Mapped[DiaperType] = mapped_column(Enum(DiaperType))
    color: Mapped[DiaperColor | None] = mapped_column(Enum(DiaperColor))
    consistency: Mapped[DiaperConsistency | None] = mapped_column(Enum(DiaperConsistency))


class GrowthRecord(Base, _Entry):
    __tablename__ = "growth_record"
    __table_args__ = (Index("ix_growth_baby_measured", "baby_id", "measured_at"),)

    baby_id: Mapped[int] = mapped_column(ForeignKey("baby.id"))
    created_by: Mapped[int | None] = mapped_column(ForeignKey("caregiver.id"))

    measured_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    weight_g: Mapped[int | None] = mapped_column(Integer)
    length_cm: Mapped[float | None] = mapped_column(Numeric(5, 1))
    head_circumference_cm: Mapped[float | None] = mapped_column(Numeric(5, 1))
    measured_place: Mapped[MeasuredPlace | None] = mapped_column(Enum(MeasuredPlace))
    doctor_note: Mapped[str | None] = mapped_column(String(200))


class VaccinationRecord(Base, _Entry):
    """Mũi tiêm đã thực hiện. vaccine_id khớp với id trong
    corpus/reference/vaccination-vn.json."""

    __tablename__ = "vaccination_record"
    __table_args__ = (
        UniqueConstraint("baby_id", "vaccine_id", name="uq_vaccination_baby_vaccine"),
    )

    baby_id: Mapped[int] = mapped_column(ForeignKey("baby.id"), index=True)
    created_by: Mapped[int | None] = mapped_column(ForeignKey("caregiver.id"))

    vaccine_id: Mapped[str] = mapped_column(String(50))
    given_at: Mapped[date] = mapped_column(Date)
    place: Mapped[str | None] = mapped_column(String(100))


class ActivityRecord(Base, _Entry):
    """Hoạt động có thời lượng. ended_at NULL = đang diễn ra, giống bú và ngủ."""

    __tablename__ = "activity_record"
    __table_args__ = (
        UniqueConstraint("baby_id", "client_uid", name="uq_activity_client_uid"),
        Index("ix_activity_baby_started", "baby_id", "started_at"),
    )

    baby_id: Mapped[int] = mapped_column(ForeignKey("baby.id"))
    created_by: Mapped[int | None] = mapped_column(ForeignKey("caregiver.id"))

    activity_type: Mapped[ActivityType] = mapped_column(Enum(ActivityType))
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class QASession(Base):
    """Lịch sử hỏi đáp. tier ghi lại câu nào rơi xuống tầng 2 — danh sách đó
    chính là thứ tự ưu tiên để viết bài mới."""

    __tablename__ = "qa_session"

    id: Mapped[int] = mapped_column(primary_key=True)
    baby_id: Mapped[int] = mapped_column(ForeignKey("baby.id"), index=True)
    question: Mapped[str] = mapped_column(Text)
    question_normalized: Mapped[str] = mapped_column(Text, index=True)
    answer_json: Mapped[str] = mapped_column(Text)
    level: Mapped[str] = mapped_column(String(10))
    tier: Mapped[int] = mapped_column(Integer, default=1)
    cited_docs: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
