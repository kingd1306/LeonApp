"""
Tính tuổi của bé.

Phân biệt hai loại tuổi — đây là chỗ dễ sai nhất và hậu quả thì thật:
với bé sinh non, mọi so sánh chuẩn WHO và mốc phát triển phải tính từ
NGÀY DỰ SINH, không phải ngày sinh. Bỏ qua điều này là app đưa ra kết
luận sai cho một nhóm bé không nhỏ.

Module này không biết gì về HTTP và không biết gì về database.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone

# Giai đoạn app phục vụ
MAX_AGE_DAYS = 30

# Vùng đệm: nội dung không tắt đúng ngày thứ 31 mà tràn thêm 10 ngày
# (mượn ý tưởng buffers_days của Bebbo)
BUFFER_DAYS = 10


@dataclass(frozen=True)
class Age:
    """Tuổi của bé tại một thời điểm."""

    days: int
    """Tuổi thực — tính từ ngày sinh. Dùng để hiển thị, tính lịch tiêm chủng,
    và mốc 14 ngày lấy lại cân nặng lúc sinh."""

    corrected_days: int
    """Tuổi hiệu chỉnh — tính từ ngày dự sinh nếu bé sinh non, bằng tuổi thực
    nếu đủ tháng. Dùng để tra chuẩn WHO, mốc phát triển, khoảng bình thường."""

    is_premature: bool

    @property
    def is_corrected(self) -> bool:
        """True khi hai loại tuổi khác nhau — giao diện phải hiện cả hai."""
        return self.days != self.corrected_days

    @property
    def weeks(self) -> int:
        return self.days // 7

    @property
    def in_scope(self) -> bool:
        """Còn trong phạm vi app (có tính vùng đệm)."""
        return self.days <= MAX_AGE_DAYS + BUFFER_DAYS

    def label_vi(self) -> str:
        """Nhãn hiển thị. Trẻ sơ sinh đếm theo NGÀY, không theo tháng."""
        if self.days == 0:
            return "Mới sinh hôm nay"
        if self.days == 1:
            return "1 ngày tuổi"
        return f"{self.days} ngày tuổi"

    def timeline_key(self) -> str:
        """File nội dung tương ứng trong corpus/timeline/.

        Dùng TUỔI THỰC, không dùng tuổi hiệu chỉnh. Mọi mốc trong dòng thời
        gian đều là mốc tính từ lúc sinh: vàng da, rụng rốn, lấy lại cân nặng
        lúc sinh, lịch tiêm chủng. Một bé sinh non 12 ngày tuổi đã rụng rốn
        rồi — không thể cho bé đó đọc bài "24 giờ đầu".

        Tuổi hiệu chỉnh chỉ dùng để tra chuẩn WHO và mốc phát triển.
        """
        d = self.days
        if d < 0:
            return "day-01"
        if d <= 6:
            return f"day-{d + 1:02d}"
        if d <= 13:
            return "week-02"
        if d <= 20:
            return "week-03"
        return "week-04"


def now_utc() -> datetime:
    return datetime.now(timezone.utc)


def compute_age(
    birth_datetime: datetime,
    planned_term_date: date | None = None,
    is_premature: bool = False,
    at: datetime | None = None,
) -> Age:
    """
    Tính tuổi thực và tuổi hiệu chỉnh.

    birth_datetime     : thời điểm sinh (có timezone)
    planned_term_date  : ngày dự sinh — chỉ dùng khi is_premature
    at                 : thời điểm tính, mặc định là bây giờ

    Ngày tuổi đếm theo ngày lịch đã trôi qua: sinh hôm nay = ngày 0,
    hôm sau = ngày 1. Đó là cách bố mẹ và nhân viên y tế Việt Nam đếm.
    """
    at = at or now_utc()
    if birth_datetime.tzinfo is None:
        birth_datetime = birth_datetime.replace(tzinfo=timezone.utc)
    if at.tzinfo is None:
        at = at.replace(tzinfo=timezone.utc)

    days = (at.date() - birth_datetime.date()).days
    if days < 0:
        days = 0

    corrected = days
    if is_premature and planned_term_date is not None:
        corrected = (at.date() - planned_term_date).days
        # Trước ngày dự sinh thì tuổi hiệu chỉnh là số âm — giữ nguyên,
        # để tầng trên biết là chưa tới mốc và không tra chuẩn WHO bừa.

    return Age(days=days, corrected_days=corrected, is_premature=is_premature)


def gestational_age_weeks(
    birth_datetime: datetime, planned_term_date: date
) -> float:
    """
    Tuổi thai lúc sinh, tính theo tuần.

    Quy ước sản khoa: đủ tháng là 40 tuần tính từ kỳ kinh cuối, nên ngày dự
    sinh ứng với mốc 40 tuần.

    Dùng cho các ngưỡng hoãn tiêm chủng của QĐ 1575/QĐ-BYT: BCG hoãn khi tuổi
    thai dưới 34 tuần, viêm gan B hoãn khi dưới 34 tuần (ngoài bệnh viện) hoặc
    dưới 28 tuần (trong bệnh viện).
    """
    days_early = (planned_term_date - birth_datetime.date()).days
    return 40 - days_early / 7


def is_premature_birth(
    birth_datetime: datetime, planned_term_date: date | None
) -> bool:
    """Sinh non là sinh trước 37 tuần tuổi thai."""
    if planned_term_date is None:
        return False
    return gestational_age_weeks(birth_datetime, planned_term_date) < 37
