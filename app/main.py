"""
Leon App — ứng dụng chăm sóc trẻ sơ sinh 0–1 tháng.

Tầng web: route và template. Không chứa nghiệp vụ — nghiệp vụ nằm ở app/core/.
"""

from __future__ import annotations

from contextlib import asynccontextmanager
from datetime import date, datetime, time, timezone
from pathlib import Path

from fastapi import Depends, FastAPI, Form, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.core.baby import compute_age, is_premature_birth
from app.core.growth import ATTRIBUTION
from app.core.timeline import load as load_timeline
from app.db import get_session, init_db
from app.models import Baby, Caregiver, Sex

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


def _ctx(request: Request, baby: Baby) -> dict:
    age = compute_age(
        baby.birth_datetime,
        planned_term_date=baby.planned_term_date,
        is_premature=baby.is_premature,
    )
    entry = None
    if age.in_scope:
        try:
            entry = load_timeline(age.timeline_key())
        except (FileNotFoundError, ValueError):
            # Thiếu hoặc hỏng file nội dung thì trang vẫn phải mở được.
            entry = None
    return {
        "baby": baby,
        "age": age,
        "timeline": entry,
        "attribution": ATTRIBUTION,
    }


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
    return templates.TemplateResponse(request, "save-link.html", _ctx(request, baby))


@app.get("/b/{token}", response_class=HTMLResponse)
def home(token: str, request: Request, session: Session = Depends(get_session)):
    baby = _baby_or_404(token, session)
    return templates.TemplateResponse(request, "home.html", _ctx(request, baby))


@app.get("/b/{token}/lien-ket", response_class=HTMLResponse)
def link_settings(token: str, request: Request, session: Session = Depends(get_session)):
    baby = _baby_or_404(token, session)
    return templates.TemplateResponse(request, "link-settings.html", _ctx(request, baby))


@app.post("/b/{token}/doi-ma")
def rotate_token(token: str, session: Session = Depends(get_session)):
    """Đổi mã để thu hồi link cũ."""
    baby = _baby_or_404(token, session)
    new = baby.rotate_token()
    session.commit()
    return RedirectResponse(f"/b/{new}/luu-lien-ket", status_code=303)


@app.get("/khoe", response_class=HTMLResponse)
def healthcheck():
    return HTMLResponse("ok")
