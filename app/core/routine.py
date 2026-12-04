"""
Gợi ý nhịp sinh hoạt một ngày của bé.

Ý tưởng vòng lặp — cho bú, rồi để bé thức một lát, rồi cho ngủ, và khoảng
bé ngủ là khoảng mẹ nghỉ — là của phương pháp E.A.S.Y. (Eat · Activity ·
Sleep · You) trong "Secrets of the Baby Whisperer" của Tracy Hogg.

Module này KHÔNG chép bảng giờ của sách. Sách có bản quyền, và một bảng giờ
viết cho "trẻ sơ sinh nói chung" cũng không phải thứ app này muốn đưa ra.
Mọi con số dưới đây tính ra từ hai nguồn:

  1. corpus/reference/normal-ranges-by-day.json — số cữ bú, tổng giờ ngủ và
     ngưỡng đánh thức theo từng ngày tuổi, lấy từ NHS và WHO.
  2. Nhật ký của chính bé: bé thực sự bú mấy cữ, mỗi cữ dài bao lâu.

Phép tính thì hiển nhiên, và app hiện nó ra cho bố mẹ xem:

    một vòng       = 24 giờ ÷ số cữ bú
    tổng giờ thức  = 24 giờ − tổng giờ ngủ
    thức mỗi vòng  = tổng giờ thức ÷ số cữ − thời gian bú

⚠️ BA QUY TẮC AN TOÀN, không được phá kể cả khi bố mẹ tự chỉnh:

  1. Đây là NHỊP, không phải đồng hồ. App không bao giờ nói "chưa tới giờ,
     đợi thêm". Bé đói là cho bú, bất kể vòng lặp đang ở đâu. Trẻ dưới 1
     tháng bú theo nhu cầu — NHS và WHO đều nói vậy, và ép theo giờ là
     đường ngắn nhất tới sụt cân và mất sữa.
  2. Một vòng không bao giờ dài hơn ngưỡng đánh thức của ngày tuổi đó
     (3 giờ trước khi bé lấy lại cân nặng lúc sinh).
  3. Số cữ bú không bao giờ xuống dưới mức tối thiểu của ngày tuổi đó, kể
     cả khi bố mẹ tự đặt thấp hơn.

Module này không biết gì về HTTP và không biết gì về database.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from app.core.journal import expectation

Kind = Literal["bu", "thuc", "ngu"]

# Giới hạn cho phần bố mẹ tự chỉnh
FEEDS_MIN, FEEDS_MAX = 8, 12
FEED_MINUTES_MIN, FEED_MINUTES_MAX = 10, 45
FEED_MINUTES_DEFAULT = 25

# Đêm: bú xong đặt ngủ lại luôn, không chơi, giữ phòng tối và yên.
# NHS, "Helping your baby to sleep".
NIGHT_FROM, NIGHT_TO = 22 * 60, 6 * 60

NHAN = {"bu": "Bú", "thuc": "Thức", "ngu": "Ngủ"}

# Từ ngày 14 bảng tham chiếu trả None — "để bé tự dậy". Không giới hạn nghĩa
# là không cắt vòng, nhưng số cữ vẫn tối thiểu 8 nên vòng vẫn không quá 3 giờ.
KHONG_GIOI_HAN = 1440
GIO_DANH_THUC_MAC_DINH = 3


@dataclass(frozen=True)
class Block:
    kind: Kind
    label: str
    start_minute: int          # phút tính từ 00:00
    minutes: int

    @property
    def end_minute(self) -> int:
        return self.start_minute + self.minutes

    def hhmm(self, minute: int | None = None) -> str:
        m = (minute if minute is not None else self.start_minute) % 1440
        return f"{m // 60:02d}:{m % 60:02d}"

    @property
    def start_hhmm(self) -> str:
        return self.hhmm(self.start_minute)

    @property
    def end_hhmm(self) -> str:
        return self.hhmm(self.end_minute)


@dataclass(frozen=True)
class Cycle:
    index: int                 # vòng thứ mấy trong ngày, từ 1
    start_minute: int
    blocks: tuple[Block, ...]
    is_night: bool

    @property
    def start_hhmm(self) -> str:
        m = self.start_minute % 1440
        return f"{m // 60:02d}:{m % 60:02d}"


@dataclass(frozen=True)
class Routine:
    feeds_per_day: int
    cycle_minutes: int
    feed_minutes: int
    awake_minutes: int
    sleep_minutes: int
    anchor_minute: int
    sleep_hours_target: float
    cycles: tuple[Cycle, ...]
    derived: dict              # con số nào từ đâu ra, để hiện cho bố mẹ
    notes: tuple[str, ...]     # cảnh báo và ràng buộc đã áp dụng
    is_custom: bool

    @property
    def anchor_hhmm(self) -> str:
        return f"{self.anchor_minute // 60:02d}:{self.anchor_minute % 60:02d}"

    @property
    def awake_total_hours(self) -> float:
        return round((self.feed_minutes + self.awake_minutes) * self.feeds_per_day / 60, 1)


def _clamp(v: int, lo: int, hi: int) -> int:
    return max(lo, min(hi, v))


def _is_night(minute: int) -> bool:
    m = minute % 1440
    return m >= NIGHT_FROM or m < NIGHT_TO


def suggest(
    age_days: int,
    *,
    feeds_per_day: int | None = None,
    feed_minutes: int | None = None,
    anchor_minute: int | None = None,
    observed_feeds: int | None = None,
    observed_feed_minutes: int | None = None,
    regained_birth_weight: bool = False,
) -> Routine | None:
    """
    Dựng nhịp một ngày.

    feeds_per_day / feed_minutes / anchor_minute : bố mẹ tự chỉnh, None thì tự tính
    observed_*                                   : lấy từ nhật ký 24 giờ qua
    regained_birth_weight                        : đã lấy lại cân nặng lúc sinh chưa

    Trả None khi ngoài phạm vi app — tầng trên phải xử lý, không đoán bừa.
    """
    exp = expectation(age_days)
    if exp is None:
        return None

    feeds_floor = int(exp["feeds_min_per_day"])
    feeds_ceiling = max(feeds_floor, int(exp["feeds_typical_max"]))
    sleep_target = (float(exp["sleep_hours_min"]) + float(exp["sleep_hours_max"])) / 2

    # Bảng tham chiếu bỏ ngưỡng đánh thức từ ngày 14 ("sau đó để bé tự dậy"),
    # vì ngày 14 là mốc hầu hết các bé đã lấy lại cân nặng lúc sinh. Nhưng
    # quy tắc thật gắn với CÂN NẶNG, không gắn với ngày. Một bé 20 ngày tuổi
    # chưa lấy lại cân nặng vẫn phải đánh thức bú — và đó đúng là bé đáng lo
    # nhất, nên chỗ này không đi theo cái mốc ngày.
    gio_nguong = exp["wake_to_feed_after_hours"]
    if gio_nguong is None and not regained_birth_weight:
        gio_nguong = GIO_DANH_THUC_MAC_DINH
    max_gap_min = int(gio_nguong) * 60 if gio_nguong is not None else KHONG_GIOI_HAN

    notes: list[str] = []
    derived: dict = {
        "feeds_min": feeds_floor,
        "feeds_max": feeds_ceiling,
        "sleep_hours_min": exp["sleep_hours_min"],
        "sleep_hours_max": exp["sleep_hours_max"],
        "max_gap_hours": gio_nguong,
        "feeds_source": "mặc định (giữa khoảng bình thường)",
        "feed_minutes_source": f"mặc định {FEED_MINUTES_DEFAULT} phút",
    }

    # ── Số cữ bú ────────────────────────────────────────────────
    is_custom = feeds_per_day is not None or feed_minutes is not None or anchor_minute is not None

    if feeds_per_day is not None:
        so_cu = int(feeds_per_day)
        derived["feeds_source"] = "bạn tự đặt"
    elif observed_feeds and observed_feeds >= feeds_floor:
        so_cu = observed_feeds
        derived["feeds_source"] = f"nhật ký 24 giờ qua ({observed_feeds} cữ)"
    else:
        so_cu = round((feeds_floor + feeds_ceiling) / 2)

    truoc = so_cu
    so_cu = _clamp(so_cu, max(FEEDS_MIN, feeds_floor), FEEDS_MAX)
    if so_cu != truoc:
        notes.append(
            f"Đã chỉnh về {so_cu} cữ: ở {age_days} ngày tuổi, dưới "
            f"{max(FEEDS_MIN, feeds_floor)} cữ mỗi 24 giờ là dấu hiệu cần xem lại việc bú."
        )

    # ── Thời gian một cữ ────────────────────────────────────────
    if feed_minutes is not None:
        phut_bu = int(feed_minutes)
        derived["feed_minutes_source"] = "bạn tự đặt"
    elif observed_feed_minutes:
        phut_bu = int(observed_feed_minutes)
        derived["feed_minutes_source"] = f"nhật ký của bé (trung bình {phut_bu} phút)"
    else:
        phut_bu = FEED_MINUTES_DEFAULT
    phut_bu = _clamp(phut_bu, FEED_MINUTES_MIN, FEED_MINUTES_MAX)

    # ── Phép tính ───────────────────────────────────────────────
    vong = 1440 // so_cu
    if vong > max_gap_min:
        vong = max_gap_min
        notes.append(
            f"Một vòng rút xuống {max_gap_min // 60} giờ: đây là ngưỡng phải đánh "
            "thức bé dậy bú ở tuổi này."
        )

    # Lời nhắc này không phụ thuộc vào việc vòng có bị cắt hay không. Bé chưa
    # lấy lại cân nặng lúc sinh là bé cần nghe nó, kể cả khi nhịp đang vừa vặn
    # — vì đêm mới là lúc người ta để bé ngủ dài.
    if gio_nguong is not None and not regained_birth_weight:
        notes.append(
            "Bé chưa lấy lại cân nặng lúc sinh, nên đừng để bé ngủ quá "
            f"{gio_nguong} giờ mà không bú — kể cả ban đêm."
        )

    thuc_ca_ngay = round((24 - sleep_target) * 60)
    thuc_moi_vong = max(5, thuc_ca_ngay // so_cu - phut_bu)
    ngu_moi_vong = vong - phut_bu - thuc_moi_vong
    if ngu_moi_vong < 20:
        # Vòng quá chật thì cắt phần thức, không cắt phần ngủ.
        thuc_moi_vong = max(5, vong - phut_bu - 20)
        ngu_moi_vong = vong - phut_bu - thuc_moi_vong
        notes.append(
            "Phần thức bị rút ngắn để giữ đủ giấc ngủ. Bé ở tuổi này thức "
            "được rất ít, và quá mệt thì lại khó ngủ hơn."
        )

    # ── Dựng các vòng trong 24 giờ ──────────────────────────────
    moc = 7 * 60 if anchor_minute is None else _clamp(int(anchor_minute), 0, 1439)
    if anchor_minute is not None:
        derived["anchor_source"] = "bạn tự đặt"
    else:
        derived["anchor_source"] = "mặc định 07:00"

    cycles: list[Cycle] = []
    t = moc
    for i in range(so_cu):
        dem = _is_night(t)
        blocks = [Block("bu", NHAN["bu"], t, phut_bu)]
        if dem:
            # Ban đêm không có phần thức: bú xong đặt ngủ lại luôn.
            blocks.append(Block("ngu", NHAN["ngu"], t + phut_bu, vong - phut_bu))
        else:
            blocks.append(Block("thuc", NHAN["thuc"], t + phut_bu, thuc_moi_vong))
            blocks.append(
                Block("ngu", NHAN["ngu"], t + phut_bu + thuc_moi_vong, ngu_moi_vong)
            )
        cycles.append(Cycle(index=i + 1, start_minute=t, blocks=tuple(blocks), is_night=dem))
        t += vong

    return Routine(
        feeds_per_day=so_cu,
        cycle_minutes=vong,
        feed_minutes=phut_bu,
        awake_minutes=thuc_moi_vong,
        sleep_minutes=ngu_moi_vong,
        anchor_minute=moc,
        sleep_hours_target=sleep_target,
        cycles=tuple(cycles),
        derived=derived,
        notes=tuple(notes),
        is_custom=is_custom,
    )


def next_up(routine: Routine, now_minute: int) -> Cycle | None:
    """Vòng kế tiếp tính từ bây giờ, để hiện một dòng trên trang Tổng quan."""
    if not routine.cycles:
        return None
    m = now_minute % 1440
    for c in routine.cycles:
        if c.start_minute % 1440 >= m:
            return c
    return routine.cycles[0]
