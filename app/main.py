import os
from datetime import date, timedelta
from pathlib import Path

from dotenv import load_dotenv
from fastapi import Depends, FastAPI, HTTPException, Response, status
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.auth import COOKIE_NAME, CurrentAdmin, DbSession, create_session_token, verify_password
from app.database import Base, engine
from app.models import Admin, Announcement, Member, ProgressEntry
from app.schemas import (
    AdminView, AnnouncementInput, AnnouncementView, LoginInput, MemberInput,
    MemberView, ProgressInput, ProgressView,
)

load_dotenv()
EXPIRY_WINDOW_DAYS = max(0, int(os.getenv("EXPIRY_WINDOW_DAYS", "5")))
COOKIE_SECURE = os.getenv("COOKIE_SECURE", "false").lower() == "true"
COOKIE_SAMESITE = os.getenv("COOKIE_SAMESITE", "strict").lower()
if COOKIE_SAMESITE not in {"strict", "lax", "none"}:
    COOKIE_SAMESITE = "strict"

app = FastAPI(title="FitBox API", version="0.1.0")

# Starter convenience for local learning. Use Alembic migrations before production deployment.
Base.metadata.create_all(bind=engine)


@app.get("/api/health")
def health(db: DbSession):
    db.execute(select(1))
    return {"status": "ok"}


@app.post("/api/auth/login", response_model=AdminView)
def login(data: LoginInput, response: Response, db: DbSession):
    admin = db.scalar(select(Admin).where(Admin.email == str(data.email).lower()))
    if not admin or not admin.is_active or not verify_password(data.password, admin.password_hash):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Email or password is incorrect.")
    response.set_cookie(
        COOKIE_NAME,
        create_session_token(admin.id),
        max_age=60 * 60 * 12,
        httponly=True,
        secure=COOKIE_SECURE,
        samesite=COOKIE_SAMESITE,
        path="/",
    )
    return {"email": admin.email}


@app.post("/api/auth/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(response: Response, _: CurrentAdmin):
    response.delete_cookie(COOKIE_NAME, path="/", httponly=True, secure=COOKIE_SECURE, samesite=COOKIE_SAMESITE)


@app.get("/api/auth/me", response_model=AdminView)
def me(admin: CurrentAdmin):
    return {"email": admin.email}


def member_payload(member: Member, today: date):
    if member.membership_end < today:
        state = "expired"
    elif member.membership_end <= today + timedelta(days=EXPIRY_WINDOW_DAYS):
        state = "expiring"
    else:
        state = "active"
    return {
        "id": member.id,
        "name": member.name,
        "email": member.email,
        "phone": member.phone,
        "membership_start": member.membership_start,
        "membership_end": member.membership_end,
        "notes": member.notes,
        "created_at": member.created_at,
        "status": state,
    }


@app.get("/api/dashboard")
def dashboard(_: CurrentAdmin, db: DbSession):
    today = date.today()
    members = list(db.scalars(select(Member).order_by(Member.membership_end, Member.name)))
    active = [m for m in members if m.membership_start <= today <= m.membership_end]
    expiring = [m for m in members if today <= m.membership_end <= today + timedelta(days=EXPIRY_WINDOW_DAYS)]
    return {
        "total_members": len(members),
        "active_members": len(active),
        "expiring_members": len(expiring),
        "expiry_window_days": EXPIRY_WINDOW_DAYS,
        "expiring": [member_payload(m, today) for m in expiring],
    }


@app.get("/api/members")
def list_members(_: CurrentAdmin, db: DbSession, search: str = ""):
    query = select(Member).order_by(Member.name)
    if search.strip():
        query = query.where(Member.name.ilike(f"%{search.strip()}%"))
    today = date.today()
    return [member_payload(member, today) for member in db.scalars(query)]


@app.post("/api/members", response_model=MemberView, status_code=status.HTTP_201_CREATED)
def create_member(data: MemberInput, _: CurrentAdmin, db: DbSession):
    member = Member(**data.model_dump())
    db.add(member)
    db.commit()
    db.refresh(member)
    return member


@app.get("/api/members/{member_id}")
def get_member(member_id: int, _: CurrentAdmin, db: DbSession):
    member = db.get(Member, member_id)
    if not member:
        raise HTTPException(status_code=404, detail="Member not found.")
    return member_payload(member, date.today())


@app.put("/api/members/{member_id}", response_model=MemberView)
def update_member(member_id: int, data: MemberInput, _: CurrentAdmin, db: DbSession):
    member = db.get(Member, member_id)
    if not member:
        raise HTTPException(status_code=404, detail="Member not found.")
    for key, value in data.model_dump().items():
        setattr(member, key, value)
    db.commit()
    db.refresh(member)
    return member


@app.delete("/api/members/{member_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_member(member_id: int, _: CurrentAdmin, db: DbSession):
    member = db.get(Member, member_id)
    if not member:
        raise HTTPException(status_code=404, detail="Member not found.")
    db.delete(member)
    db.commit()


@app.get("/api/members/{member_id}/progress", response_model=list[ProgressView])
def list_progress(member_id: int, _: CurrentAdmin, db: DbSession):
    if not db.get(Member, member_id):
        raise HTTPException(status_code=404, detail="Member not found.")
    return list(db.scalars(select(ProgressEntry).where(ProgressEntry.member_id == member_id).order_by(ProgressEntry.recorded_on.desc())))


@app.post("/api/members/{member_id}/progress", response_model=ProgressView, status_code=status.HTTP_201_CREATED)
def create_progress(member_id: int, data: ProgressInput, _: CurrentAdmin, db: DbSession):
    if not db.get(Member, member_id):
        raise HTTPException(status_code=404, detail="Member not found.")
    entry = ProgressEntry(member_id=member_id, **data.model_dump())
    db.add(entry)
    db.commit()
    db.refresh(entry)
    return entry


@app.get("/api/announcements", response_model=list[AnnouncementView])
def list_announcements(_: CurrentAdmin, db: DbSession):
    return list(db.scalars(select(Announcement).order_by(Announcement.created_at.desc()).limit(50)))


@app.post("/api/announcements", response_model=AnnouncementView, status_code=status.HTTP_201_CREATED)
def create_announcement(data: AnnouncementInput, _: CurrentAdmin, db: DbSession):
    announcement = Announcement(title=data.title.strip(), body=data.body.strip())
    if not announcement.title or not announcement.body:
        raise HTTPException(status_code=422, detail="Title and message cannot be blank.")
    db.add(announcement)
    db.commit()
    db.refresh(announcement)
    return announcement


STATIC_DIR = Path(__file__).parent / "static"
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


@app.get("/", include_in_schema=False)
def home():
    return FileResponse(STATIC_DIR / "index.html")
