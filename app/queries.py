"""
Truy vấn database cho nhật ký và tăng trưởng.

Tách khỏi main.py để route chỉ còn lo việc nhận và trả HTTP, và tách khỏi
app/core/ để phần nghiệp vụ thuần vẫn không biết gì về SQLAlchemy.

Mọi truy vấn đều lọc theo baby_id và bỏ qua bản ghi đã xóa mềm.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.journal import WINDOW_HOURS, DaySummary, summarize
from app.models import (
    ActivityRecord, ActivityType, Caregiver, DiaperRecord, DiaperType,
    FeedingRecord, GrowthRecord, SleepRecord, VaccinationRecord,
)

# Một chỗ duy nhất ánh xạ "loại trong URL" ↔ "bảng". main.py, trang nhật ký
# và chức năng sửa giờ đều đọc từ đây, để không có chỗ nào biết một nửa.
KINDS = ("bu", "ngu", "ta", "tummy")
MODEL_OF = {
    "bu": FeedingRecord,
    "ngu": SleepRecord,
    "ta": DiaperRecord,
    "tummy": ActivityRecord,
}
# Tã là một thời điểm, không phải một quãng — nó không có giờ kết thúc.
TIME_FIELD = {"bu": "started_at", "ngu": "started_at", "ta": "occurred_at",
              "tummy": "started_at"}
HAS_DURATION = {"bu": True, "ngu": True, "ta": False, "tummy": True}
LABEL_OF = {"bu": "Bú", "ngu": "Ngủ", "ta": "Tã", "tummy": "Tummy time"}

WET_TYPES = (DiaperType.wet, DiaperType.both)
DIRTY_TYPES = (DiaperType.dirty, DiaperType.both)


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _alive(model):
    return model.deleted_at.is_(None)


def default_caregiver_id(session: Session, baby_id: int) -> int | None:
    return session.scalar(
        select(Caregiver.id).where(Caregiver.baby_id == baby_id).order_by(Caregiver.id)
    )


# ─────────────────────────────────────────────────────────
# Đồng hồ đang chạy — ended_at NULL nghĩa là đang diễn ra
# ─────────────────────────────────────────────────────────


def running_feeding(session: Session, baby_id: int) -> FeedingRecord | None:
    return session.scalar(
        select(FeedingRecord)
        .where(FeedingRecord.baby_id == baby_id, FeedingRecord.ended_at.is_(None))
        .where(_alive(FeedingRecord))
        .order_by(FeedingRecord.started_at.desc())
    )


def running_activity(
    session: Session, baby_id: int, kind: ActivityType = ActivityType.tummy_time
) -> ActivityRecord | None:
    return session.scalar(
        select(ActivityRecord)
        .where(ActivityRecord.baby_id == baby_id,
               ActivityRecord.activity_type == kind,
               ActivityRecord.ended_at.is_(None))
        .where(_alive(ActivityRecord))
        .order_by(ActivityRecord.started_at.desc())
    )


def running_of(session: Session, baby_id: int, kind: str):
    """Bản ghi đang chạy của một loại, hoặc None. Tã không bao giờ đang chạy."""
    if kind == "bu":
        return running_feeding(session, baby_id)
    if kind == "ngu":
        return running_sleep(session, baby_id)
    if kind == "tummy":
        return running_activity(session, baby_id)
    return None


def records_of_kind(session: Session, baby_id: int, kind: str, limit: int = 60):
    model = MODEL_OF[kind]
    stmt = select(model).where(model.baby_id == baby_id, _alive(model))
    if kind == "tummy":
        stmt = stmt.where(model.activity_type == ActivityType.tummy_time)
    field = getattr(model, TIME_FIELD[kind])
    return list(session.scalars(stmt.order_by(field.desc()).limit(limit)))


def record_of(session: Session, baby_id: int, kind: str, record_id: int):
    model = MODEL_OF.get(kind)
    if model is None:
        return None
    stmt = select(model).where(model.id == record_id, model.baby_id == baby_id)
    return session.scalar(stmt)


def running_sleep(session: Session, baby_id: int) -> SleepRecord | None:
    return session.scalar(
        select(SleepRecord)
        .where(SleepRecord.baby_id == baby_id, SleepRecord.ended_at.is_(None))
        .where(_alive(SleepRecord))
        .order_by(SleepRecord.started_at.desc())
    )


# ─────────────────────────────────────────────────────────
# Cửa sổ 24 giờ qua
# ─────────────────────────────────────────────────────────


def _window_start() -> datetime:
    return utcnow() - timedelta(hours=WINDOW_HOURS)


def recent_feedings(session: Session, baby_id: int) -> list[FeedingRecord]:
    return list(
        session.scalars(
            select(FeedingRecord)
            .where(FeedingRecord.baby_id == baby_id, _alive(FeedingRecord))
            .where(FeedingRecord.started_at >= _window_start())
            .order_by(FeedingRecord.started_at.desc())
        )
    )


def recent_sleeps(session: Session, baby_id: int) -> list[SleepRecord]:
    return list(
        session.scalars(
            select(SleepRecord)
            .where(SleepRecord.baby_id == baby_id, _alive(SleepRecord))
            .where(SleepRecord.started_at >= _window_start())
            .order_by(SleepRecord.started_at.desc())
        )
    )


def recent_diapers(session: Session, baby_id: int) -> list[DiaperRecord]:
    return list(
        session.scalars(
            select(DiaperRecord)
            .where(DiaperRecord.baby_id == baby_id, _alive(DiaperRecord))
            .where(DiaperRecord.occurred_at >= _window_start())
            .order_by(DiaperRecord.occurred_at.desc())
        )
    )


def _as_utc(dt: datetime) -> datetime:
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def sleep_seconds(sleeps: list[SleepRecord]) -> int:
    """Chỉ tính giấc đã kết thúc. Giấc đang chạy cộng tới thời điểm hiện tại."""
    now = utcnow()
    total = 0
    for s in sleeps:
        end = _as_utc(s.ended_at) if s.ended_at else now
        total += max(0, int((end - _as_utc(s.started_at)).total_seconds()))
    return total


def day_summary(session: Session, baby_id: int, age_days: int) -> DaySummary | None:
    feeds = recent_feedings(session, baby_id)
    sleeps = recent_sleeps(session, baby_id)
    diapers = recent_diapers(session, baby_id)

    return summarize(
        age_days=age_days,
        feed_count=len(feeds),
        wet_count=sum(1 for d in diapers if d.diaper_type in WET_TYPES),
        stool_count=sum(1 for d in diapers if d.diaper_type in DIRTY_TYPES),
        sleep_seconds=sleep_seconds(sleeps),
        stool_colors=[d.color.value for d in diapers if d.color is not None],
    )


# ─────────────────────────────────────────────────────────
# Nhật ký đầy đủ và tăng trưởng
# ─────────────────────────────────────────────────────────


def timeline_entries(session: Session, baby_id: int, limit: int = 60) -> list[dict]:
    """Gộp ba loại bản ghi thành một dòng thời gian xuôi ngược theo thời gian."""
    out: list[dict] = []
    for f in session.scalars(
        select(FeedingRecord).where(FeedingRecord.baby_id == baby_id, _alive(FeedingRecord))
        .order_by(FeedingRecord.started_at.desc()).limit(limit)
    ):
        out.append({"kind": "bu", "icon": "bu", "label": "Bú", "id": f.id,
                    "at": _as_utc(f.started_at), "record": f})
    for s in session.scalars(
        select(SleepRecord).where(SleepRecord.baby_id == baby_id, _alive(SleepRecord))
        .order_by(SleepRecord.started_at.desc()).limit(limit)
    ):
        out.append({"kind": "ngu", "icon": "ngu", "label": "Ngủ", "id": s.id,
                    "at": _as_utc(s.started_at), "record": s})
    for d in session.scalars(
        select(DiaperRecord).where(DiaperRecord.baby_id == baby_id, _alive(DiaperRecord))
        .order_by(DiaperRecord.occurred_at.desc()).limit(limit)
    ):
        out.append({"kind": "ta", "icon": "ta", "label": "Tã", "id": d.id,
                    "at": _as_utc(d.occurred_at), "record": d})
    for a in session.scalars(
        select(ActivityRecord).where(ActivityRecord.baby_id == baby_id, _alive(ActivityRecord))
        .order_by(ActivityRecord.started_at.desc()).limit(limit)
    ):
        out.append({"kind": "tummy", "icon": "tummy", "label": "Tummy time", "id": a.id,
                    "at": _as_utc(a.started_at), "record": a})

    out.sort(key=lambda e: e["at"], reverse=True)
    return out[:limit]


def growth_records(session: Session, baby_id: int) -> list[GrowthRecord]:
    return list(
        session.scalars(
            select(GrowthRecord)
            .where(GrowthRecord.baby_id == baby_id, _alive(GrowthRecord))
            .order_by(GrowthRecord.measured_at.desc())
        )
    )


def latest_weight_g(session: Session, baby_id: int) -> int | None:
    return session.scalar(
        select(GrowthRecord.weight_g)
        .where(GrowthRecord.baby_id == baby_id, _alive(GrowthRecord))
        .where(GrowthRecord.weight_g.is_not(None))
        .order_by(GrowthRecord.measured_at.desc())
    )


def vaccinations(session: Session, baby_id: int) -> list[VaccinationRecord]:
    return list(
        session.scalars(
            select(VaccinationRecord)
            .where(VaccinationRecord.baby_id == baby_id, _alive(VaccinationRecord))
            .order_by(VaccinationRecord.given_at)
        )
    )


def vaccinations_given(session: Session, baby_id: int) -> tuple[dict, dict]:
    """Trả về ({vaccine_id: ngày tiêm}, {vaccine_id: nơi tiêm}) cho core.vaccination.

    Tầng core không được biết gì về SQLAlchemy, nên chỗ nối hai bên nằm ở đây.
    """
    records = vaccinations(session, baby_id)
    return (
        {r.vaccine_id: r.given_at for r in records},
        {r.vaccine_id: r.place for r in records if r.place},
    )


def caregivers(session: Session, baby_id: int) -> list[Caregiver]:
    return list(
        session.scalars(
            select(Caregiver)
            .where(Caregiver.baby_id == baby_id)
            .order_by(Caregiver.created_at)
        )
    )


def observed_rhythm(session: Session, baby_id: int) -> tuple[int | None, int | None]:
    """Bé thực sự bú mấy cữ trong 24 giờ qua, và mỗi cữ trung bình bao lâu.

    Chỉ tính những cữ ĐÃ KẾT THÚC — cữ đang diễn ra chưa có độ dài, đưa vào
    trung bình sẽ kéo con số xuống thấp một cách vô nghĩa.
    """
    feeds = recent_feedings(session, baby_id)
    if not feeds:
        return None, None

    xong = [f for f in feeds if f.ended_at is not None]
    phut = None
    if xong:
        tong = sum(
            (_as_utc(f.ended_at) - _as_utc(f.started_at)).total_seconds()
            for f in xong
        )
        phut = max(1, round(tong / len(xong) / 60))
    return len(feeds), phut
