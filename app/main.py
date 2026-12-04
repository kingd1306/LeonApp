"""
Leon App — ứng dụng chăm sóc trẻ sơ sinh 0–1 tháng.

Tầng web: route và template. Không chứa nghiệp vụ — nghiệp vụ nằm ở app/core/,
truy vấn nằm ở app/queries.py.
"""

from __future__ import annotations

import json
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
from app.core.baby import compute_age, is_premature_birth
from app.core.growth import ATTRIBUTION, assess_weight, evaluate
from app.core.rag import ask as rag_ask
from app.core.safety import normalize as safety_normalize
from app.core import knowledge, vaccination as vx
from app.core.timeline import load as load_timeline
from app.db import get_session, init_db
from app.models import (
    VaccinationRecord,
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
    ctx = {
        "baby": baby,
        "age": age,
        "timeline": entry,
        "attribution": ATTRIBUTION,
        "form_uid": secrets.token_hex(8),
        "today_iso": date.today().isoformat(),
    }
    ctx.update(extra)
    return ctx


def _back(token: str) -> RedirectResponse:
    return RedirectResponse(f"/b/{token}", status_code=303)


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
            summary=q.day_summary(session, baby.id, age.days),
            feeding_running=q.running_feeding(session, baby.id),
            sleep_running=q.running_sleep(session, baby.id),
            vaccination=_vaccination_alert(baby, session),
        ),
    )


@app.get("/b/{token}/lien-ket", response_class=HTMLResponse)
def link_settings(token: str, request: Request, session: Session = Depends(get_session)):
    baby = _baby_or_404(token, session)
    return templates.TemplateResponse(request, "link-settings.html", _ctx(baby))


@app.post("/b/{token}/doi-ma")
def rotate_token(token: str, session: Session = Depends(get_session)):
    """Đổi mã để thu hồi link cũ."""
    baby = _baby_or_404(token, session)
    new = baby.rotate_token()
    session.commit()
    return RedirectResponse(f"/b/{new}/luu-lien-ket", status_code=303)


# ─────────────────────────────────────────────────────────
# Nhật ký — bú, ngủ, tã
# ─────────────────────────────────────────────────────────


@app.post("/b/{token}/bu")
def toggle_feeding(
    token: str,
    client_uid: str = Form(""),
    side: str = Form("both"),
    session: Session = Depends(get_session),
):
    """Một nút duy nhất: đang không bú thì bắt đầu, đang bú thì kết thúc.
    Không có bảng đồng hồ riêng — ended_at NULL chính là 'đang chạy'."""
    baby = _baby_or_404(token, session)
    running = q.running_feeding(session, baby.id)
    if running is not None:
        running.ended_at = q.utcnow()
        session.commit()
        return _back(token)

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
    return _back(token)


@app.post("/b/{token}/ngu")
def toggle_sleep(
    token: str,
    client_uid: str = Form(""),
    session: Session = Depends(get_session),
):
    baby = _baby_or_404(token, session)
    running = q.running_sleep(session, baby.id)
    if running is not None:
        running.ended_at = q.utcnow()
        session.commit()
        return _back(token)

    session.add(
        SleepRecord(
            baby_id=baby.id,
            created_by=q.default_caregiver_id(session, baby.id),
            started_at=q.utcnow(),
            client_uid=client_uid or None,
        )
    )
    _commit_ignoring_duplicate(session)
    return _back(token)


@app.get("/b/{token}/ta", response_class=HTMLResponse)
def diaper_form(token: str, request: Request, session: Session = Depends(get_session)):
    baby = _baby_or_404(token, session)
    return templates.TemplateResponse(request, "diaper.html", _ctx(baby))


@app.post("/b/{token}/ta")
def save_diaper(
    token: str,
    diaper_type: str = Form(...),
    color: str = Form(""),
    consistency: str = Form(""),
    client_uid: str = Form(""),
    session: Session = Depends(get_session),
):
    baby = _baby_or_404(token, session)
    if diaper_type not in DiaperType.__members__:
        raise HTTPException(status_code=400, detail="Loại tã không hợp lệ")

    session.add(
        DiaperRecord(
            baby_id=baby.id,
            created_by=q.default_caregiver_id(session, baby.id),
            occurred_at=q.utcnow(),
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
    return _back(token)


@app.get("/b/{token}/nhat-ky", response_class=HTMLResponse)
def journal(token: str, request: Request, session: Session = Depends(get_session)):
    baby = _baby_or_404(token, session)
    return templates.TemplateResponse(
        request, "journal.html",
        _ctx(baby, entries=q.timeline_entries(session, baby.id)),
    )


_DELETABLE = {"bu": FeedingRecord, "ngu": SleepRecord, "ta": DiaperRecord}


@app.post("/b/{token}/xoa/{kind}/{record_id}")
def soft_delete(
    token: str, kind: str, record_id: int, session: Session = Depends(get_session)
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
    return RedirectResponse(f"/b/{token}/nhat-ky", status_code=303)


# ─────────────────────────────────────────────────────────
# Tăng trưởng
# ─────────────────────────────────────────────────────────


@app.get("/b/{token}/tang-truong", response_class=HTMLResponse)
def growth_page(token: str, request: Request, session: Session = Depends(get_session)):
    baby = _baby_or_404(token, session)
    age = _age_of(baby)
    records = q.growth_records(session, baby.id)

    assessment = None
    points = []
    latest = records[0] if records else None
    if latest is not None and latest.weight_g and baby.birth_weight_g:
        assessment = assess_weight(
            current_g=latest.weight_g,
            birth_g=baby.birth_weight_g,
            age_days=age.days,
            corrected_age_days=age.corrected_days,
            sex=baby.sex.value,
        )
    if latest is not None:
        for measure, value, unit in (
            ("weight", (latest.weight_g / 1000) if latest.weight_g else None, "kg"),
            ("length", float(latest.length_cm) if latest.length_cm else None, "cm"),
            ("hc", float(latest.head_circumference_cm)
             if latest.head_circumference_cm else None, "cm"),
        ):
            if value is None:
                continue
            gp = evaluate(
                value, measure=measure, sex=baby.sex.value,
                age_days=age.corrected_days,
            )
            points.append({
                "measure": measure,
                "label": {"weight": "Cân nặng", "length": "Chiều dài",
                          "hc": "Vòng đầu"}[measure],
                "value": f"{value:g} {unit}",
                "point": gp,
            })

    return templates.TemplateResponse(
        request, "growth.html",
        _ctx(baby, records=records, assessment=assessment, points=points),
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
    return templates.TemplateResponse(request, "ask.html", _ctx(baby))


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
        request, "ask.html", _ctx(baby, question=question, answer=answer)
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
        request, "vaccination.html", _vaccination_ctx(baby, session)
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
            baby, vaccine=vaccine, diseases=diseases, coverage=coverage,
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
        request, "knowledge_index.html", _ctx(baby, groups=knowledge.by_group())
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
        request, "knowledge_article.html", _ctx(baby, article=article)
    )


@app.get("/khoe", response_class=HTMLResponse)
def healthcheck():
    return HTMLResponse("ok")
