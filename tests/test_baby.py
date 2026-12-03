"""Tính tuổi — chỗ dễ sai nhất và hậu quả thì thật."""

from datetime import date, datetime, timezone

import pytest

from app.core.baby import (
    compute_age, gestational_age_weeks, is_premature_birth, MAX_AGE_DAYS,
)

NOW = datetime(2026, 12, 3, 10, 0, tzinfo=timezone.utc)


def _birth(d: date) -> datetime:
    return datetime.combine(d, datetime.min.time()).replace(tzinfo=timezone.utc)


def test_sinh_hom_nay_la_ngay_0():
    a = compute_age(_birth(date(2026, 12, 3)), at=NOW)
    assert a.days == 0
    assert a.label_vi() == "Mới sinh hôm nay"


def test_dem_theo_ngay_lich():
    a = compute_age(_birth(date(2026, 11, 21)), at=NOW)
    assert a.days == 12
    assert a.label_vi() == "12 ngày tuổi"


def test_sinh_trong_tuong_lai_khong_ra_tuoi_am():
    a = compute_age(_birth(date(2026, 12, 10)), at=NOW)
    assert a.days == 0


def test_du_thang_thi_hai_tuoi_bang_nhau():
    a = compute_age(_birth(date(2026, 11, 21)), at=NOW)
    assert a.days == a.corrected_days
    assert not a.is_corrected


def test_sinh_non_dung_ngay_du_sinh():
    """Bé sinh 32 tuần: tuổi thực 12 ngày nhưng tuổi hiệu chỉnh còn âm."""
    birth = _birth(date(2026, 11, 21))
    term = date(2027, 1, 16)
    a = compute_age(birth, planned_term_date=term, is_premature=True, at=NOW)
    assert a.days == 12
    assert a.corrected_days == -44
    assert a.is_corrected


def test_tuoi_thai_va_nhan_dien_sinh_non():
    birth = _birth(date(2026, 11, 21))
    assert gestational_age_weeks(birth, date(2027, 1, 16)) == pytest.approx(32.0)
    assert is_premature_birth(birth, date(2027, 1, 16)) is True
    # Đúng ngày dự sinh = 40 tuần, không phải sinh non
    assert is_premature_birth(birth, date(2026, 11, 21)) is False
    # Không có ngày dự sinh thì coi là đủ tháng
    assert is_premature_birth(birth, None) is False


def test_sinh_36_tuan_van_la_sinh_non():
    birth = _birth(date(2026, 11, 21))
    term = date(2026, 12, 19)  # sớm 4 tuần -> 36 tuần
    assert is_premature_birth(birth, term) is True


@pytest.mark.parametrize(
    "days, key",
    [(0, "day-01"), (5, "day-06"), (6, "day-07"),
     (7, "week-02"), (13, "week-02"), (14, "week-03"),
     (20, "week-03"), (21, "week-04"), (30, "week-04")],
)
def test_anh_xa_timeline(days, key):
    a = compute_age(_birth(date(2026, 12, 3)), at=NOW.replace(day=3) if days == 0 else NOW)
    from app.core.baby import Age
    assert Age(days=days, corrected_days=days, is_premature=False).timeline_key() == key


def test_vung_dem_tuoi():
    from app.core.baby import Age
    assert Age(MAX_AGE_DAYS, MAX_AGE_DAYS, False).in_scope
    assert Age(MAX_AGE_DAYS + 10, MAX_AGE_DAYS + 10, False).in_scope
    assert not Age(MAX_AGE_DAYS + 11, MAX_AGE_DAYS + 11, False).in_scope
