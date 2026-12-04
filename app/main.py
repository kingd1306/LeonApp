"""
Leon App — ứng dụng chăm sóc trẻ sơ sinh 0–1 tháng.

Tầng web: route và template. Không chứa nghiệp vụ — nghiệp vụ nằm ở app/core/,
truy vấn nằm ở app/queries.py.
"""

from __future__ import annotations

import json
import re
import secrets
from contextlib import asynccontextmanager
from datetime import date, datetime, time, timezone
from pathlib import Path

from fastapi import Depends, FastAPI, Form, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app import queries as q
from app.config import get_settings
from app.core import clock
from app.core.baby import compute_age, is_premature_birth
from app.core.growth import ATTRIBUTION, assess_weight, evaluate
from app.core.rag import ask as rag_ask
from app.core import routine as rt
from app.core.safety import normalize as safety_normalize
from app.core import knowledge, vaccination as vx
from app.core.timeline import load as load_timeline
from app.db import get_session, init_db
from app.models import (
    VaccinationRecord,
    ActivityRecord, ActivityType,
    Baby, BreastSide, Caregiver, DiaperColor, DiaperConsistency, DiaperRecord,
    DiaperType, FeedingRecord, FeedingType, GrowthRecord, QASession, Sex,
    SleepRecord,
)

settings = get_settings()
BASE_DIR = Path(__file__).resolve().parent


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db()
    yield


app = FastAPI(
    title=settings.app_name, docs_url=None, redoc_url=None, lifespan=lifespan
)
templates = Jinja2Templates(directory=str(BASE_DIR / "templates"))


# Mọi mốc thời gian hiện ra màn hình đều phải đi qua đây. Database lưu UTC;
# bố mẹ sống ở Asia/Ho_Chi_Minh. Trước đây template gọi thẳng .strftime() lên
# giá trị UTC, nên "cữ bú lúc 2 giờ sáng" hiện thành 9 giờ sáng hôm sau.
def _gio(dt, tzname):
    return clock.to_local(dt, tzname).strftime("%H:%M") if dt else ""


def _ngay(dt, tzname):
    return clock.to_local(dt, tzname).strftime("%d/%m") if dt else ""


def _gio_ngay(dt, tzname):
    return clock.to_local(dt, tzname).strftime("%H:%M %d/%m") if dt else ""


def _ngay_iso(dt, tzname):
    """yyyy-mm-dd cho <input type="date">."""
    return clock.to_local(dt, tzname).strftime("%Y-%m-%d") if dt else ""


def _o_input(dt, tzname):
    """Định dạng cho <input type="datetime-local">."""
    return clock.to_local(dt, tzname).strftime("%Y-%m-%dT%H:%M") if dt else ""


def _phut(t0, t1):
    """Số phút giữa hai mốc, hoặc None khi chưa kết thúc."""
    if not t0 or not t1:
        return None
    return round((clock.as_utc(t1) - clock.as_utc(t0)).total_seconds() / 60)


templates.env.filters.update(
    gio=_gio, ngay=_ngay, gio_ngay=_gio_ngay, o_input=_o_input, ngay_iso=_ngay_iso
)
templates.env.globals["phut"] = _phut


def _baby_or_404(token: str, session: Session) -> Baby:
    """Mọi truy vấn đều lọc theo token. Không có đường nào xem được bé khác."""
    baby = session.scalar(select(Baby).where(Baby.secret_token == token))
    if baby is None:
        raise HTTPException(status_code=404, detail="Không tìm thấy hồ sơ")
    return baby


def _age_of(baby: Baby):
    return compute_age(
        baby.birth_datetime,
        planned_term_date=baby.planned_term_date,
        is_premature=baby.is_premature,
    )


def _ctx(baby: Baby, **extra) -> dict:
    age = _age_of(baby)
    entry = None
    if age.in_scope:
        try:
            entry = load_timeline(age.timeline_key())
        except (FileNotFoundError, ValueError):
            # Thiếu hoặc hỏng file nội dung thì trang vẫn phải mở được.
            entry = None
    bay_gio = clock.now_local(baby.timezone_name)
    ctx = {
        "baby": baby,
        "age": age,
        "timeline": entry,
        "attribution": ATTRIBUTION,
        "form_uid": secrets.token_hex(8),
        # Ngày hôm nay THEO GIỜ CỦA BỐ MẸ, không theo UTC. Ở Việt Nam, từ
        # 7 giờ sáng trở đi hai cái này đã là hai ngày khác nhau.
        "today_iso": bay_gio.date().isoformat(),
        "now_local": bay_gio,
        "tzname": baby.timezone_name,
        "tab": None,
    }
    ctx.update(extra)
    return ctx


def _growth_points(baby: Baby, session: Session) -> dict | None:
    """Lần đo gần nhất + đánh giá cân nặng, dùng cho cả tab Tổng quan và
    trang Tăng trưởng. Một chỗ tính, hai chỗ hiện."""
    age = _age_of(baby)
    records = q.growth_records(session, baby.id)
    latest = records[0] if records else None
    if latest is None:
        return None

    assessment = None
    if latest.weight_g and baby.birth_weight_g:
        assessment = assess_weight(
            current_g=latest.weight_g,
            birth_g=baby.birth_weight_g,
            age_days=age.days,
            corrected_age_days=age.corrected_days,
            sex=baby.sex.value,
        )

    points = []
    for measure, value, unit in (
        ("weight", (latest.weight_g / 1000) if latest.weight_g else None, "kg"),
        ("length", float(latest.length_cm) if latest.length_cm else None, "cm"),
        ("hc", float(latest.head_circumference_cm)
         if latest.head_circumference_cm else None, "cm"),
    ):
        if value is None:
            continue
        points.append({
            "measure": measure,
            "label": {"weight": "Cân nặng", "length": "Chiều dài",
                      "hc": "Vòng đầu"}[measure],
            "value": f"{value:g} {unit}",
            "point": evaluate(value, measure=measure, sex=baby.sex.value,
                              age_days=age.corrected_days),
        })

    return {"records": records, "latest": latest,
            "assessment": assessment, "points": points}


def _back(token: str, ve: str = "") -> RedirectResponse:
    """Quay lại đúng chỗ vừa bấm.

    `ve` là đường dẫn tương đối trong hồ sơ này, ví dụ "nhat-ky/bu". Chỉ nhận
    chữ cái, số và gạch — không nhận "//" hay "..", để không ai biến một nút
    ghi cữ bú thành chỗ chuyển hướng sang trang bất kỳ.
    """
    if ve and _VE_OK.match(ve):
        return RedirectResponse(f"/b/{token}/{ve}", status_code=303)
    return RedirectResponse(f"/b/{token}", status_code=303)


_VE_OK = re.compile(r"^[a-z0-9]+(?:[/-][a-z0-9]+)*$")


def _gio_dia_phuong(baby: Baby, chuoi: str) -> datetime | None:
    """Đọc giờ bố mẹ gõ ("2026-12-04T02:30") thành UTC để lưu.

    Trả None khi chuỗi rỗng hoặc sai định dạng — tầng trên quyết định đó là
    lỗi hay là "để trống cũng được".
    """
    if not chuoi:
        return None
    try:
        naive = datetime.fromisoformat(chuoi)
    except ValueError:
        return None
    return clock.from_local(naive, baby.timezone_name)


def _commit_ignoring_duplicate(session: Session) -> None:
    """client_uid chặn ghi trùng khi mạng chập chờn hoặc bấm hai lần.
    Trùng thì coi như đã ghi xong, không phải lỗi của người dùng."""
    try:
        session.commit()
    except IntegrityError:
        session.rollback()


# ─────────────────────────────────────────────────────────
# Tạo hồ sơ
# ─────────────────────────────────────────────────────────


@app.get("/", response_class=HTMLResponse)
def onboarding(request: Request):
    return templates.TemplateResponse(request, "onboarding.html")


@app.post("/tao-ho-so")
def create_baby(
    name: str = Form(...),
    birth_date: str = Form(...),
    birth_time: str = Form("08:00"),
    sex: str = Form(...),
    birth_weight_g: int | None = Form(None),
    planned_term_date: str | None = Form(None),
    caregiver_name: str = Form("Bố mẹ"),
    session: Session = Depends(get_session),
):
    try:
        bd = date.fromisoformat(birth_date)
        bt = time.fromisoformat(birth_time or "08:00")
    except ValueError:
        raise HTTPException(status_code=400, detail="Ngày hoặc giờ sinh không hợp lệ")

    birth_dt = datetime.combine(bd, bt).replace(tzinfo=timezone.utc)

    term: date | None = None
    if planned_term_date:
        try:
            term = date.fromisoformat(planned_term_date)
        except ValueError:
            term = None

    baby = Baby(
        name=name.strip()[:100],
        birth_datetime=birth_dt,
        sex=Sex(sex),
        birth_weight_g=birth_weight_g,
        planned_term_date=term,
        is_premature=is_premature_birth(birth_dt, term),
    )
    session.add(baby)
    session.flush()
    session.add(Caregiver(baby_id=baby.id, display_name=caregiver_name.strip()[:50]))
    session.commit()

    return RedirectResponse(f"/b/{baby.secret_token}/luu-lien-ket", status_code=303)


# ─────────────────────────────────────────────────────────
# Màn hình chính
# ─────────────────────────────────────────────────────────


@app.get("/b/{token}/luu-lien-ket", response_class=HTMLResponse)
def save_link(token: str, request: Request, session: Session = Depends(get_session)):
    """Màn hình nhắc lưu link — mất link là mất dữ liệu."""
    baby = _baby_or_404(token, session)
    return templates.TemplateResponse(request, "save-link.html", _ctx(baby))


def _vaccination_alert(baby, session: Session):
    """Mũi cần hành động hôm nay, để nhắc ngay trên trang chính.

    Riêng viêm gan B sơ sinh đáng được nhắc ở đây hơn mọi mũi khác: cửa sổ
    của nó là 24 GIỜ, và nó là mũi hay bị bỏ sót nhất ở Việt Nam (86% so
    với BCG 96%). App biết chính xác giờ sinh, nên nó nhắc được lúc còn kịp
    — đó là thứ một cuốn sổ giấy không làm được.
    """
    try:
        given, places = q.vaccinations_given(session, baby.id)
        plan = vx.plan(_age_of(baby).days, given=given, places=places)
    except Exception:
        return None  # thiếu hoặc hỏng file dữ liệu thì trang vẫn phải mở được
    return plan if plan.needs_attention else None


@app.get("/b/{token}", response_class=HTMLResponse)
def home(token: str, request: Request, session: Session = Depends(get_session)):
    baby = _baby_or_404(token, session)
    age = _age_of(baby)
    return templates.TemplateResponse(
        request, "home.html",
        _ctx(
            baby,
            tab="tong-quan",
            summary=q.day_summary(session, baby.id, age.days),
            feeding_running=q.running_feeding(session, baby.id),
            sleep_running=q.running_sleep(session, baby.id),
            vaccination=_vaccination_alert(baby, session),
            growth_points=_growth_points(baby, session),
            next_cycle=_next_cycle(baby, session),
        ),
    )


@app.get("/b/{token}/tai-khoan", response_class=HTMLResponse)
def account(token: str, request: Request, session: Session = Depends(get_session)):
    baby = _baby_or_404(token, session)
    caregivers = q.caregivers(session, baby.id)
    return templates.TemplateResponse(
        request, "account.html", _ctx(baby, tab="tai-khoan", caregivers=caregivers),
    )


@app.post("/b/{token}/ho-so")
def update_profile(
    token: str,
    name: str = Form(...),
    birth_date: str = Form(...),
    birth_time: str = Form("08:00"),
    birth_weight_g: str = Form(""),
    session: Session = Depends(get_session),
):
    """Sửa hồ sơ bé. Ngày sinh gõ sai lúc đăng ký thì MỌI thứ trong app sai
    theo — nội dung theo ngày tuổi, chuẩn WHO, lịch tiêm — nên phải sửa được."""
    baby = _baby_or_404(token, session)
    try:
        bd = date.fromisoformat(birth_date)
        bt = time.fromisoformat(birth_time or "08:00")
    except ValueError:
        raise HTTPException(status_code=400, detail="Ngày hoặc giờ sinh không hợp lệ")

    baby.name = name.strip()[:100] or baby.name
    baby.birth_datetime = clock.from_local(
        datetime.combine(bd, bt), baby.timezone_name
    )
    if birth_weight_g.strip().isdigit():
        baby.birth_weight_g = int(birth_weight_g)
    baby.is_premature = is_premature_birth(baby.birth_datetime, baby.planned_term_date)
    session.commit()
    return RedirectResponse(f"/b/{token}/tai-khoan", status_code=303)


@app.get("/b/{token}/lien-ket", response_class=HTMLResponse)
def link_settings(token: str, session: Session = Depends(get_session)):
    """Đường dẫn cũ — giữ lại vì có thể đã nằm trong ghi chú của ai đó."""
    return RedirectResponse(f"/b/{token}/tai-khoan", status_code=307)


@app.post("/b/{token}/doi-ma")
def rotate_token(token: str, session: Session = Depends(get_session)):
    """Đổi mã để thu hồi link cũ."""
    baby = _baby_or_404(token, session)
    new = baby.rotate_token()
    session.commit()
    return RedirectResponse(f"/b/{new}/luu-lien-ket", status_code=303)


# ─────────────────────────────────────────────────────────
# Nhật ký — bú, ngủ, tã, tummy time
#
# Hai cách ghi, cùng một bản ghi:
#   · Một chạm — bấm là bắt đầu, bấm lại là kết thúc. Dùng khi đang bế bé.
#   · Nhập tay — gõ giờ bắt đầu và giờ kết thúc. Dùng khi ghi bù, và đây
#     là lý do app buộc phải biết múi giờ (xem app/core/clock.py).
# ─────────────────────────────────────────────────────────


def _bat_dau_hoac_ket_thuc(session, baby, kind: str, client_uid: str):
    """Một chạm. Đang chạy thì đóng lại, chưa chạy thì mở ra."""
    dang_chay = q.running_of(session, baby.id, kind)
    if dang_chay is not None:
        dang_chay.ended_at = q.utcnow()
        session.commit()
        return

    chung = dict(
        baby_id=baby.id,
        created_by=q.default_caregiver_id(session, baby.id),
        started_at=q.utcnow(),
        client_uid=client_uid or None,
    )
    if kind == "bu":
        session.add(FeedingRecord(feeding_type=FeedingType.breast,
                                  side=BreastSide.both, **chung))
    elif kind == "ngu":
        session.add(SleepRecord(**chung))
    else:
        session.add(ActivityRecord(activity_type=ActivityType.tummy_time, **chung))
    _commit_ignoring_duplicate(session)


@app.post("/b/{token}/bu")
def toggle_feeding(
    token: str,
    client_uid: str = Form(""),
    side: str = Form("both"),
    ve: str = Form(""),
    session: Session = Depends(get_session),
):
    baby = _baby_or_404(token, session)
    dang_chay = q.running_feeding(session, baby.id)
    if dang_chay is not None:
        dang_chay.ended_at = q.utcnow()
        session.commit()
        return _back(token, ve)

    session.add(
        FeedingRecord(
            baby_id=baby.id,
            created_by=q.default_caregiver_id(session, baby.id),
            feeding_type=FeedingType.breast,
            side=BreastSide(side) if side in BreastSide.__members__ else BreastSide.both,
            started_at=q.utcnow(),
            client_uid=client_uid or None,
        )
    )
    _commit_ignoring_duplicate(session)
    return _back(token, ve)


@app.post("/b/{token}/ngu")
def toggle_sleep(
    token: str,
    client_uid: str = Form(""),
    ve: str = Form(""),
    session: Session = Depends(get_session),
):
    baby = _baby_or_404(token, session)
    _bat_dau_hoac_ket_thuc(session, baby, "ngu", client_uid)
    return _back(token, ve)


@app.post("/b/{token}/tummy")
def toggle_tummy(
    token: str,
    client_uid: str = Form(""),
    ve: str = Form(""),
    session: Session = Depends(get_session),
):
    baby = _baby_or_404(token, session)
    _bat_dau_hoac_ket_thuc(session, baby, "tummy", client_uid)
    return _back(token, ve)


@app.get("/b/{token}/ta", response_class=HTMLResponse)
def diaper_form(token: str, request: Request, session: Session = Depends(get_session)):
    """Giữ đường dẫn cũ: link đã lưu trên màn hình chính vẫn phải mở được."""
    return RedirectResponse(f"/b/{token}/nhat-ky/ta", status_code=307)


@app.post("/b/{token}/ta")
def save_diaper(
    token: str,
    diaper_type: str = Form(...),
    color: str = Form(""),
    consistency: str = Form(""),
    client_uid: str = Form(""),
    occurred_at: str = Form(""),
    ve: str = Form(""),
    session: Session = Depends(get_session),
):
    baby = _baby_or_404(token, session)
    if diaper_type not in DiaperType.__members__:
        raise HTTPException(status_code=400, detail="Loại tã không hợp lệ")

    luc = _gio_dia_phuong(baby, occurred_at) or q.utcnow()
    session.add(
        DiaperRecord(
            baby_id=baby.id,
            created_by=q.default_caregiver_id(session, baby.id),
            occurred_at=luc,
            diaper_type=DiaperType(diaper_type),
            color=DiaperColor(color) if color in DiaperColor.__members__ else None,
            consistency=(
                DiaperConsistency(consistency)
                if consistency in DiaperConsistency.__members__ else None
            ),
            client_uid=client_uid or None,
        )
    )
    _commit_ignoring_duplicate(session)
    return _back(token, ve)


@app.post("/b/{token}/ghi/{kind}")
def ghi_tay(
    token: str,
    kind: str,
    bat_dau: str = Form(""),
    ket_thuc: str = Form(""),
    session: Session = Depends(get_session),
):
    """Nhập tay giờ bắt đầu và giờ kết thúc. Dành cho bú, ngủ, tummy time."""
    baby = _baby_or_404(token, session)
    if kind not in ("bu", "ngu", "tummy"):
        raise HTTPException(status_code=404, detail="Không có loại bản ghi này")

    t0 = _gio_dia_phuong(baby, bat_dau)
    if t0 is None:
        raise HTTPException(status_code=400, detail="Thiếu giờ bắt đầu")
    t1 = _gio_dia_phuong(baby, ket_thuc)
    if t1 is not None and t1 < t0:
        raise HTTPException(status_code=400, detail="Giờ kết thúc trước giờ bắt đầu")

    chung = dict(
        baby_id=baby.id,
        created_by=q.default_caregiver_id(session, baby.id),
        started_at=t0,
        ended_at=t1,
    )
    if kind == "bu":
        session.add(FeedingRecord(feeding_type=FeedingType.breast,
                                  side=BreastSide.both, **chung))
    elif kind == "ngu":
        session.add(SleepRecord(**chung))
    else:
        session.add(ActivityRecord(activity_type=ActivityType.tummy_time, **chung))
    session.commit()
    return RedirectResponse(f"/b/{token}/nhat-ky/{kind}", status_code=303)


@app.post("/b/{token}/sua/{kind}/{record_id}")
def sua_gio(
    token: str,
    kind: str,
    record_id: int,
    bat_dau: str = Form(""),
    ket_thuc: str = Form(""),
    session: Session = Depends(get_session),
):
    """Sửa lại giờ của một bản ghi đã có.

    Ghi vội lúc 3 giờ sáng thì hay lệch, và một cữ bú ghi sai giờ sẽ kéo theo
    cả phần đối chiếu 24 giờ sai theo. Không sửa được thì chỉ còn cách xóa đi
    ghi lại, mà làm vậy là mất người ghi và mất giờ tạo bản ghi gốc.
    """
    baby = _baby_or_404(token, session)
    if kind not in q.KINDS:
        raise HTTPException(status_code=404, detail="Không có loại bản ghi này")

    record = q.record_of(session, baby.id, kind, record_id)
    if record is None:
        raise HTTPException(status_code=404, detail="Không tìm thấy bản ghi")

    t0 = _gio_dia_phuong(baby, bat_dau)
    if t0 is None:
        raise HTTPException(status_code=400, detail="Giờ không hợp lệ")

    if q.HAS_DURATION[kind]:
        t1 = _gio_dia_phuong(baby, ket_thuc)
        if t1 is not None and t1 < t0:
            raise HTTPException(status_code=400, detail="Giờ kết thúc trước giờ bắt đầu")
        record.started_at = t0
        record.ended_at = t1
    else:
        record.occurred_at = t0

    session.commit()
    return RedirectResponse(f"/b/{token}/nhat-ky/{kind}", status_code=303)


def _routine_of(baby: Baby, session: Session):
    """Nhịp sinh hoạt của bé: ưu tiên cái bố mẹ tự chỉnh, không có thì tính
    từ ngày tuổi và nhật ký 24 giờ qua."""
    age = _age_of(baby)
    so_cu, phut_bu = q.observed_rhythm(session, baby.id)
    can_nang = q.latest_weight_g(session, baby.id)
    return rt.suggest(
        age.days,
        feeds_per_day=baby.routine_feeds_per_day,
        feed_minutes=baby.routine_feed_minutes,
        anchor_minute=baby.routine_start_minute,
        observed_feeds=so_cu,
        observed_feed_minutes=phut_bu,
        regained_birth_weight=bool(
            can_nang and baby.birth_weight_g and can_nang >= baby.birth_weight_g
        ),
    )


def _next_cycle(baby: Baby, session: Session):
    nhip = _routine_of(baby, session)
    if nhip is None:
        return None
    bay_gio = clock.now_local(baby.timezone_name)
    return rt.next_up(nhip, bay_gio.hour * 60 + bay_gio.minute)


@app.get("/b/{token}/lich-sinh-hoat", response_class=HTMLResponse)
def routine_page(token: str, request: Request, session: Session = Depends(get_session)):
    baby = _baby_or_404(token, session)
    nhip = _routine_of(baby, session)
    bay_gio = clock.now_local(baby.timezone_name)
    return templates.TemplateResponse(
        request, "routine.html",
        _ctx(
            baby, tab="nhat-ky", routine=nhip,
            next_cycle=rt.next_up(nhip, bay_gio.hour * 60 + bay_gio.minute) if nhip else None,
            limits={"feeds_min": rt.FEEDS_MIN, "feeds_max": rt.FEEDS_MAX,
                    "feed_min": rt.FEED_MINUTES_MIN, "feed_max": rt.FEED_MINUTES_MAX},
        ),
    )


@app.post("/b/{token}/lich-sinh-hoat")
def save_routine(
    token: str,
    feeds_per_day: str = Form(""),
    feed_minutes: str = Form(""),
    start_time: str = Form(""),
    session: Session = Depends(get_session),
):
    """Lưu phần bố mẹ tự chỉnh. Để trống ô nào thì ô đó quay về tự tính.

    Không kiểm giới hạn ở đây — app/core/routine.py mới là chỗ biết ngày tuổi
    nào thì tối thiểu mấy cữ, và nó tự kéo về trong khoảng an toàn rồi nói rõ
    là đã kéo. Kiểm hai nơi là sớm muộn hai nơi lệch nhau.
    """
    baby = _baby_or_404(token, session)
    baby.routine_feeds_per_day = int(feeds_per_day) if feeds_per_day.strip().isdigit() else None
    baby.routine_feed_minutes = int(feed_minutes) if feed_minutes.strip().isdigit() else None

    baby.routine_start_minute = None
    if start_time:
        try:
            t = time.fromisoformat(start_time)
            baby.routine_start_minute = t.hour * 60 + t.minute
        except ValueError:
            pass

    session.commit()
    return RedirectResponse(f"/b/{token}/lich-sinh-hoat", status_code=303)


@app.post("/b/{token}/lich-sinh-hoat/mac-dinh")
def reset_routine(token: str, session: Session = Depends(get_session)):
    baby = _baby_or_404(token, session)
    baby.routine_feeds_per_day = None
    baby.routine_feed_minutes = None
    baby.routine_start_minute = None
    session.commit()
    return RedirectResponse(f"/b/{token}/lich-sinh-hoat", status_code=303)


@app.get("/b/{token}/nhat-ky", response_class=HTMLResponse)
def journal(token: str, request: Request, session: Session = Depends(get_session)):
    """Trang gốc của tab: năm ô để chọn, rồi toàn bộ dòng thời gian bên dưới."""
    baby = _baby_or_404(token, session)
    return templates.TemplateResponse(
        request, "journal.html",
        _ctx(
            baby,
            tab="nhat-ky",
            entries=q.timeline_entries(session, baby.id),
            running={k: q.running_of(session, baby.id, k) for k in ("bu", "ngu", "tummy")},
        ),
    )


@app.get("/b/{token}/nhat-ky/hoat-dong", response_class=HTMLResponse)
def journal_activity(token: str, request: Request, session: Session = Depends(get_session)):
    """Phần Hoạt động — chưa làm. Nói thẳng là chưa có, không vờ như đang tải."""
    baby = _baby_or_404(token, session)
    return templates.TemplateResponse(
        request, "journal_activity.html", _ctx(baby, tab="nhat-ky"),
    )


@app.get("/b/{token}/nhat-ky/{kind}", response_class=HTMLResponse)
def journal_kind(
    token: str, kind: str, request: Request, session: Session = Depends(get_session)
):
    baby = _baby_or_404(token, session)
    if kind not in q.KINDS:
        raise HTTPException(status_code=404, detail="Không có loại bản ghi này")
    return templates.TemplateResponse(
        request, "journal_kind.html",
        _ctx(
            baby,
            tab="nhat-ky",
            kind=kind,
            kind_label=q.LABEL_OF[kind],
            has_duration=q.HAS_DURATION[kind],
            running=q.running_of(session, baby.id, kind),
            records=q.records_of_kind(session, baby.id, kind),
        ),
    )


_DELETABLE = {"bu": FeedingRecord, "ngu": SleepRecord, "ta": DiaperRecord,
              "tummy": ActivityRecord}


@app.post("/b/{token}/xoa/{kind}/{record_id}")
def soft_delete(
    token: str, kind: str, record_id: int,
    ve: str = Form(""),
    session: Session = Depends(get_session),
):
    """Xóa mềm. Ghi nhầm lúc 3 giờ sáng là chuyện thường, và dữ liệu đã xóa
    vẫn cần khôi phục được."""
    baby = _baby_or_404(token, session)
    model = _DELETABLE.get(kind)
    if model is None:
        raise HTTPException(status_code=404, detail="Không có loại bản ghi này")

    record = session.scalar(
        select(model).where(model.id == record_id, model.baby_id == baby.id)
    )
    if record is None:
        raise HTTPException(status_code=404, detail="Không tìm thấy bản ghi")

    record.deleted_at = q.utcnow()
    session.commit()
    return _back(token, ve or "nhat-ky")



# ─────────────────────────────────────────────────────────
# Tăng trưởng
# ─────────────────────────────────────────────────────────


@app.get("/b/{token}/tang-truong", response_class=HTMLResponse)
def growth_page(token: str, request: Request, session: Session = Depends(get_session)):
    baby = _baby_or_404(token, session)
    g = _growth_points(baby, session) or {}

    return templates.TemplateResponse(
        request, "growth.html",
        _ctx(baby, tab="tang-truong", records=g.get("records", []),
             assessment=g.get("assessment"), points=g.get("points", [])),
    )


@app.post("/b/{token}/tang-truong")
def save_growth(
    token: str,
    weight_g: int | None = Form(None),
    length_cm: float | None = Form(None),
    head_circumference_cm: float | None = Form(None),
    measured_place: str = Form(""),
    client_uid: str = Form(""),
    session: Session = Depends(get_session),
):
    baby = _baby_or_404(token, session)
    if weight_g is None and length_cm is None and head_circumference_cm is None:
        raise HTTPException(status_code=400, detail="Chưa nhập chỉ số nào")

    from app.models import MeasuredPlace

    session.add(
        GrowthRecord(
            baby_id=baby.id,
            created_by=q.default_caregiver_id(session, baby.id),
            measured_at=q.utcnow(),
            weight_g=weight_g,
            length_cm=length_cm,
            head_circumference_cm=head_circumference_cm,
            measured_place=(
                MeasuredPlace(measured_place)
                if measured_place in MeasuredPlace.__members__ else None
            ),
            client_uid=client_uid or None,
        )
    )
    _commit_ignoring_duplicate(session)
    return RedirectResponse(f"/b/{token}/tang-truong", status_code=303)


# ─────────────────────────────────────────────────────────
# Hỏi đáp
# ─────────────────────────────────────────────────────────


@app.get("/b/{token}/hoi", response_class=HTMLResponse)
def ask_form(token: str, request: Request, session: Session = Depends(get_session)):
    baby = _baby_or_404(token, session)
    return templates.TemplateResponse(request, "ask.html", _ctx(baby, tab="hoi"))


@app.post("/b/{token}/hoi", response_class=HTMLResponse)
def ask_question(
    token: str,
    request: Request,
    question: str = Form(""),
    session: Session = Depends(get_session),
):
    baby = _baby_or_404(token, session)
    age = _age_of(baby)

    answer = rag_ask(
        question,
        age_days=age.days,
        fallback_enabled=settings.fallback_tier_enabled,
    )

    # Ghi lại để biết nên viết bài gì tiếp. Câu rơi xuống tầng 3 chính là
    # danh sách việc cần làm của kho nội dung, xếp theo nhu cầu thật.
    session.add(
        QASession(
            baby_id=baby.id,
            question=question.strip()[:2000],
            question_normalized=safety_normalize(question)[:2000],
            answer_json=json.dumps(
                {
                    "headline": answer.headline,
                    "tier": answer.tier,
                    "level": answer.level,
                    "doc_ids": [p.doc.doc_id for p in answer.passages],
                },
                ensure_ascii=False,
            ),
            level=answer.level,
            tier=answer.tier,
            cited_docs=",".join(p.doc.doc_id for p in answer.passages) or None,
        )
    )
    session.commit()

    return templates.TemplateResponse(
        request, "ask.html", _ctx(baby, tab="hoi", question=question, answer=answer)
    )


# ─────────────────────────────────────────────────────────
# Tiêm chủng
# ─────────────────────────────────────────────────────────
#
# Đây là phần DUY NHẤT của app vượt ra ngoài mốc 0–1 tháng (tới 24 tháng).
# Lý do ở đầu app/core/vaccination.py.


def _vaccination_ctx(baby, session: Session, **extra) -> dict:
    given, places = q.vaccinations_given(session, baby.id)
    age = _age_of(baby)
    # TUỔI THỰC, không phải tuổi hiệu chỉnh — QĐ 1575/QĐ-BYT.
    return _ctx(
        baby,
        plan=vx.plan(age.days, given=given, places=places),
        legal=vx.legal_note(),
        fetched_at=vx.fetched_at(),
        **extra,
    )


@app.get("/b/{token}/tiem-chung", response_class=HTMLResponse)
def vaccination_index(token: str, request: Request, session: Session = Depends(get_session)):
    baby = _baby_or_404(token, session)
    return templates.TemplateResponse(
        request, "vaccination.html", _vaccination_ctx(baby, session, tab="tiem-chung")
    )


@app.get("/b/{token}/tiem-chung/{vaccine_id}", response_class=HTMLResponse)
def vaccination_detail(
    token: str, vaccine_id: str, request: Request,
    session: Session = Depends(get_session),
):
    baby = _baby_or_404(token, session)
    vaccine = vx.get(vaccine_id)
    if vaccine is None:
        raise HTTPException(status_code=404, detail="Không có mũi này")

    diseases, coverage = vx.impact(vaccine_id)
    given, _ = q.vaccinations_given(session, baby.id)
    return templates.TemplateResponse(
        request, "vaccination_detail.html",
        _ctx(
            baby, tab="tiem-chung", vaccine=vaccine, diseases=diseases, coverage=coverage,
            given_at=given.get(vaccine_id), sources=vx.impact_sources(),
            bcg_reaction=vx.rules("bcg_reaction") if vaccine_id == "bcg" else None,
            hbv_mother=vx.rules("hbv_positive_mother") if vaccine_id == "hepb-birth" else None,
            preterm=vx.rules("preterm_low_birth_weight") if baby.is_premature else None,
            post=vx.rules("post_vaccination"),
            legal=vx.legal_note(),
        ),
    )


@app.post("/b/{token}/tiem-chung/{vaccine_id}", response_class=HTMLResponse)
def vaccination_record(
    token: str, vaccine_id: str,
    given_at: str = Form(...),
    place: str = Form(""),
    session: Session = Depends(get_session),
):
    """Ghi lại một mũi đã tiêm.

    App chỉ GHI LẠI, không chọn hộ. Việc chọn loại nào, hoãn hay không là
    quyết định lâm sàng sau khám sàng lọc — cùng nguyên tắc với việc app
    không đưa liều thuốc.
    """
    baby = _baby_or_404(token, session)
    if vx.get(vaccine_id) is None:
        raise HTTPException(status_code=404, detail="Không có mũi này")
    try:
        ngay = date.fromisoformat(given_at)
    except ValueError:
        raise HTTPException(status_code=400, detail="Ngày không hợp lệ")
    if ngay > date.today():
        raise HTTPException(status_code=400, detail="Ngày tiêm không thể ở tương lai")
    if ngay < baby.birth_datetime.date():
        raise HTTPException(status_code=400, detail="Ngày tiêm trước ngày sinh")

    session.add(
        VaccinationRecord(
            baby_id=baby.id,
            created_by=q.default_caregiver_id(session, baby.id),
            vaccine_id=vaccine_id,
            given_at=ngay,
            place=place.strip()[:100] or None,
        )
    )
    _commit_ignoring_duplicate(session)
    return RedirectResponse(f"/b/{token}/tiem-chung", status_code=303)


@app.post("/b/{token}/tiem-chung/{vaccine_id}/xoa", response_class=HTMLResponse)
def vaccination_delete(
    token: str, vaccine_id: str, session: Session = Depends(get_session)
):
    baby = _baby_or_404(token, session)
    record = session.scalar(
        select(VaccinationRecord).where(
            VaccinationRecord.baby_id == baby.id,
            VaccinationRecord.vaccine_id == vaccine_id,
        )
    )
    if record is not None:
        session.delete(record)
        session.commit()
    return RedirectResponse(f"/b/{token}/tiem-chung", status_code=303)


@app.get("/b/{token}/kien-thuc", response_class=HTMLResponse)
def knowledge_index(token: str, request: Request, session: Session = Depends(get_session)):
    """Mục lục kho kiến thức.

    Ô tìm kiếm là cửa chính, nhưng không phải cửa duy nhất: bố mẹ lúc nửa đêm
    thường không biết gọi tên thứ mình đang thấy ("cái vảy vàng trên đầu nó là
    gì"). Một mục lục ngắn cho phép họ nhận ra tiêu đề thay vì phải gõ đúng từ.
    """
    baby = _baby_or_404(token, session)
    return templates.TemplateResponse(
        request, "knowledge_index.html", _ctx(baby, tab="hoi", groups=knowledge.by_group())
    )


@app.get("/b/{token}/kien-thuc/{key}", response_class=HTMLResponse)
def knowledge_article(
    token: str, key: str, request: Request, session: Session = Depends(get_session)
):
    baby = _baby_or_404(token, session)
    try:
        article = knowledge.load(key)
    except (FileNotFoundError, ValueError):
        raise HTTPException(status_code=404, detail="Không có bài này")
    return templates.TemplateResponse(
        request, "knowledge_article.html", _ctx(baby, tab="hoi", article=article)
    )


@app.get("/khoe", response_class=HTMLResponse)
def healthcheck():
    return HTMLResponse("ok")
