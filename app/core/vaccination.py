"""
Lịch tiêm chủng và theo dõi mũi đã tiêm.

Phạm vi: 0–24 tháng. Đây là chỗ DUY NHẤT trong app vượt ra ngoài mốc 0–1
tháng, và nó cố ý: dữ liệu lịch tiêm đã có sẵn, chi phí nội dung gần như
bằng không, còn bố mẹ thì cần cuốn sổ này liên tục trong hai năm chứ không
phải một tháng. Mũi 7 tuổi bị loại — quá xa, và tới lúc đó app này không
còn là thứ hợp lý để dựa vào.

Module này không biết gì về HTTP và không biết gì về database.

═══ BA ĐIỀU PHẢI NHỚ KHI SỬA FILE NÀY ═══

1. DÙNG TUỔI THỰC, KHÔNG DÙNG TUỔI HIỆU CHỈNH.
   QĐ 1575/QĐ-BYT: lịch tiêm thường quy tính theo tuổi sau sinh. Tuổi thai
   hiệu chỉnh CHỈ dùng làm điều kiện gỡ tạm hoãn cho hai mũi sơ sinh. Dùng
   tuổi hiệu chỉnh ở đây là làm chậm lịch tiêm của mọi bé sinh non.

2. APP KHÔNG CHỌN VẮC-XIN HỘ AI.
   Nó hiện lịch, ghi lại mũi đã tiêm, và nhắc mũi tới hạn. Việc chọn loại
   nào, hoãn hay không hoãn là quyết định lâm sàng của bác sĩ sau khi khám
   sàng lọc. Cùng nguyên tắc với việc app không đưa liều thuốc.

3. "QUÁ HẠN" PHẦN LỚN LÀ LỰA CHỌN CỦA TA, KHÔNG PHẢI CỦA VĂN BẢN.
   Chỉ hepb-birth (24 giờ) và bcg (1 tháng) có mốc hết hạn trong văn bản.
   Các mũi còn lại chỉ có ngày BẮT ĐẦU. GRACE_DAYS dưới đây là do ta đặt,
   và giao diện phải nói "nên tiêm sớm" chứ không nói "đã trễ theo quy định".

⚠️ VĂN BẢN PHÁP LÝ ĐANG TREO: Thông tư 13/2026 bãi bỏ Thông tư 52/2025 từ
01/7/2026 nhưng không ban hành bảng lịch thay thế. Bảng ta đang dùng là bảng
gần nhất do Bộ Y tế ban hành. Phải kiểm cổng Cục Phòng bệnh trước khi phát
hành, và giao diện phải ghi rõ nguồn cùng ngày kiểm.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import date
from functools import lru_cache
from pathlib import Path
from typing import Literal

REFERENCE_DIR = Path(__file__).resolve().parent.parent.parent / "corpus" / "reference"

# 24 tháng + đệm, để một bé 24 tháng rưỡi vẫn thấy mũi cuối của mình.
MAX_AGE_DAYS = 760

# Bao nhiêu ngày sau mốc bắt đầu thì gọi là quá hạn. Con số này do TA đặt,
# không có trong văn bản nào — xem điểm 3 ở đầu file. Chọn 30 vì nó khớp
# với cách lịch TCMR đặt các mũi cách nhau một tháng: trễ hơn một nhịp thì
# đáng nhắc, trễ trong một nhịp thì chưa.
GRACE_DAYS = 30

Status = Literal["done", "overdue", "due", "upcoming"]

# Thứ tự ưu tiên khi hiện lên màn hình. Quá hạn lên đầu, vì đó là thứ duy
# nhất trong danh sách cần hành động hôm nay.
STATUS_ORDER = {"overdue": 0, "due": 1, "upcoming": 2, "done": 3}


@dataclass(frozen=True)
class Vaccine:
    id: str
    name_vi: str
    name_tech: str
    age_label: str
    age_days_from: int
    age_days_to: int | None
    dose: str
    prevents: tuple[str, ...]
    free_tcmr: bool
    critical: bool
    in_first_month: bool
    spec_text: str
    if_missed: str
    parent_note: str | None
    national_target: str | None

    @property
    def series(self) -> str:
        """dpt-vgb-hib-2 → dpt-vgb-hib. Dùng để tra mũi trước trong cùng đợt."""
        head, _, tail = self.id.rpartition("-")
        return head if head and tail.isdigit() else self.id

    @property
    def deadline(self) -> int:
        """Ngày tuổi mà sau đó coi là quá hạn."""
        if self.age_days_to is not None:
            return self.age_days_to
        return self.age_days_from + GRACE_DAYS


@dataclass(frozen=True)
class DoseStatus:
    vaccine: Vaccine
    status: Status
    given_at: date | None = None
    place: str | None = None
    days_late: int = 0
    """Số ngày quá hạn, chỉ có nghĩa khi status == 'overdue'."""
    days_until: int = 0
    """Số ngày nữa tới hạn, chỉ có nghĩa khi status == 'upcoming'."""
    blocked_by: str | None = None
    """Chưa tới hạn vì mũi trước trong cùng đợt mới tiêm chưa đủ khoảng cách."""


@dataclass(frozen=True)
class Plan:
    doses: tuple[DoseStatus, ...]
    age_days: int

    def _of(self, status: Status) -> tuple[DoseStatus, ...]:
        return tuple(d for d in self.doses if d.status == status)

    @property
    def overdue(self) -> tuple[DoseStatus, ...]:
        return self._of("overdue")

    @property
    def due(self) -> tuple[DoseStatus, ...]:
        return self._of("due")

    @property
    def done(self) -> tuple[DoseStatus, ...]:
        return self._of("done")

    @property
    def upcoming(self) -> tuple[DoseStatus, ...]:
        return self._of("upcoming")

    @property
    def next_up(self) -> DoseStatus | None:
        """Mũi gần nhất cần để ý — quá hạn trước, rồi tới hạn, rồi sắp tới."""
        for group in (self.overdue, self.due, self.upcoming):
            if group:
                return group[0]
        return None

    @property
    def needs_attention(self) -> bool:
        return bool(self.overdue or self.due)


# ─────────────────────────────────────────────────────────
# Đọc dữ liệu
# ─────────────────────────────────────────────────────────


@lru_cache(maxsize=1)
def _raw() -> dict:
    path = REFERENCE_DIR / "vaccination-vn.json"
    return json.loads(path.read_text(encoding="utf-8"))


@lru_cache(maxsize=1)
def _impact_raw() -> dict:
    path = REFERENCE_DIR / "vaccine-impact.json"
    if not path.exists():
        return {"diseases": {}, "coverage": {}}
    return json.loads(path.read_text(encoding="utf-8"))


@lru_cache(maxsize=1)
def schedule() -> tuple[Vaccine, ...]:
    """Lịch tiêm trong phạm vi app, theo thứ tự ngày tuổi."""
    out = []
    for row in _raw()["schedule"]:
        if row["age_days_from"] > MAX_AGE_DAYS:
            continue
        out.append(
            Vaccine(
                id=row["id"],
                name_vi=row["name_vi"],
                name_tech=row.get("name_tech", ""),
                age_label=row["age_label"],
                age_days_from=row["age_days_from"],
                age_days_to=row.get("age_days_to"),
                dose=row.get("dose", ""),
                prevents=tuple(row.get("prevents", ())),
                free_tcmr=bool(row.get("free_tcmr")),
                critical=bool(row.get("critical")),
                in_first_month=bool(row.get("in_first_month")),
                spec_text=row.get("spec_text", ""),
                if_missed=row.get("if_missed", ""),
                parent_note=row.get("parent_note"),
                national_target=row.get("national_target"),
            )
        )
    out.sort(key=lambda v: (v.age_days_from, v.id))
    return tuple(out)


def get(vaccine_id: str) -> Vaccine | None:
    return next((v for v in schedule() if v.id == vaccine_id), None)


def legal_note() -> dict:
    return _raw()["_legal_note"]


def fetched_at() -> str:
    return _raw().get("_fetched_at", "")


def rules(key: str) -> dict:
    """Các khối quy tắc riêng: mẹ nhiễm viêm gan B, sinh non, hoãn tiêm,
    diễn biến sau BCG, phản ứng sau tiêm."""
    return _raw().get(key, {})


# ─────────────────────────────────────────────────────────
# "Vì sao phải tiêm" — số ca mắc và tỉ lệ tiêm
# ─────────────────────────────────────────────────────────


@dataclass(frozen=True)
class DiseaseImpact:
    name_vi: str
    peak_year: int
    peak_cases: int
    low_year: int
    low_cases: int
    latest_year: int
    latest_cases: int

    @property
    def is_resurging(self) -> bool:
        """Số ca gần nhất cao hơn hẳn mức thấp nhất từng đạt được.

        Đây là chỗ dữ liệu nói thẳng điều khó nói: bệnh quay lại khi tỉ lệ
        tiêm tụt. Sởi Việt Nam 2024–2025 là ví dụ nằm ngay trong số liệu.
        """
        return self.latest_cases > max(self.low_cases * 10, 50)


@dataclass(frozen=True)
class Coverage:
    label_vi: str
    percent: float
    year: int


def impact(vaccine_id: str) -> tuple[tuple[DiseaseImpact, ...], tuple[Coverage, ...]]:
    """Bệnh mà mũi này phòng, và tỉ lệ trẻ Việt Nam được tiêm mũi này.

    ⚠️ Giao diện BẮT BUỘC hiện đủ ba mốc của mỗi bệnh. Chỉ hiện số ca năm
    gần nhất là biến dữ liệu thành lý lẽ CHỐNG tiêm chủng, vì phần lớn
    bệnh ở đây nay hiếm CHÍNH VÌ đã tiêm.
    """
    raw = _impact_raw()
    diseases = tuple(
        DiseaseImpact(
            name_vi=d["name_vi"],
            peak_year=d["dinh"]["year"], peak_cases=d["dinh"]["cases"],
            low_year=d["thap_nhat"]["year"], low_cases=d["thap_nhat"]["cases"],
            latest_year=d["gan_nhat"]["year"], latest_cases=d["gan_nhat"]["cases"],
        )
        for d in raw.get("diseases", {}).values()
        if vaccine_id in d.get("vaccine_ids", ())
    )
    coverage = tuple(
        Coverage(label_vi=c["label_vi"], percent=c["percent"], year=c["year"])
        for c in raw.get("coverage", {}).values()
        if vaccine_id in c.get("vaccine_ids", ())
    )
    return diseases, coverage


def impact_sources() -> dict:
    return _impact_raw().get("_sources", {})


# ─────────────────────────────────────────────────────────
# Tính trạng thái
# ─────────────────────────────────────────────────────────


def _min_gap(vaccine: Vaccine, previous: Vaccine) -> int:
    """Khoảng cách tối thiểu giữa hai mũi liên tiếp, SUY RA TỪ CHÍNH LỊCH.

    Không đặt cứng 28 ngày: ghi chú (*) của TT 52/2025 nói "khoảng cách giữa
    các lần tiêm chủng mỗi 1 tháng được tính ít nhất là 28 ngày" — nhưng
    viêm não Nhật Bản mũi 2 cách mũi 1 chỉ 1–2 tuần. Lấy hiệu của hai mốc
    trong bảng thì đúng cho cả hai trường hợp mà không phải liệt kê ngoại lệ.
    """
    return max(vaccine.age_days_from - previous.age_days_from, 0)


def plan(
    age_days: int,
    given: dict[str, date] | None = None,
    places: dict[str, str] | None = None,
    today: date | None = None,
) -> Plan:
    """
    Dựng tình trạng từng mũi.

    age_days : TUỔI THỰC, không phải tuổi hiệu chỉnh (xem điểm 1 đầu file).
    given    : {vaccine_id: ngày đã tiêm}
    """
    given = given or {}
    places = places or {}
    today = today or date.today()

    by_id = {v.id: v for v in schedule()}
    doses: list[DoseStatus] = []

    for vaccine in schedule():
        if vaccine.id in given:
            doses.append(
                DoseStatus(
                    vaccine=vaccine, status="done",
                    given_at=given[vaccine.id], place=places.get(vaccine.id),
                )
            )
            continue

        # Mũi trước trong cùng đợt vừa tiêm thì mũi này chưa tới hạn, dù
        # ngày tuổi đã qua mốc — ví dụ bé tiêm bù mũi 1 muộn.
        blocked_by = None
        series = vaccine.series
        if series != vaccine.id:
            earlier = [
                v for v in schedule()
                if v.series == series and v.age_days_from < vaccine.age_days_from
            ]
            if earlier:
                previous = max(earlier, key=lambda v: v.age_days_from)
                prev_date = given.get(previous.id)
                if prev_date is not None:
                    gap = (today - prev_date).days
                    if gap < _min_gap(vaccine, previous):
                        blocked_by = previous.id
                elif previous.id in by_id:
                    # Chưa tiêm mũi trước thì mũi sau không thể "tới hạn".
                    blocked_by = previous.id

        if blocked_by is not None:
            doses.append(
                DoseStatus(vaccine=vaccine, status="upcoming", blocked_by=blocked_by)
            )
        elif age_days > vaccine.deadline:
            doses.append(
                DoseStatus(
                    vaccine=vaccine, status="overdue",
                    days_late=age_days - vaccine.deadline,
                )
            )
        elif age_days >= vaccine.age_days_from:
            doses.append(DoseStatus(vaccine=vaccine, status="due"))
        else:
            doses.append(
                DoseStatus(
                    vaccine=vaccine, status="upcoming",
                    days_until=vaccine.age_days_from - age_days,
                )
            )

    # Trong cùng một trạng thái, mũi có CỬA SỔ HẸP HƠN lên trước, không
    # phải mũi có ngày bắt đầu sớm hơn. Viêm gan B sơ sinh và BCG cùng bắt
    # đầu từ ngày 0, nhưng viêm gan B chỉ có 24 giờ còn BCG có cả tháng —
    # và viêm gan B cũng chính là mũi hay bị bỏ sót nhất ở Việt Nam.
    doses.sort(
        key=lambda d: (
            STATUS_ORDER[d.status],
            d.vaccine.deadline,
            d.vaccine.age_days_from,
            d.vaccine.id,
        )
    )
    return Plan(doses=tuple(doses), age_days=age_days)
