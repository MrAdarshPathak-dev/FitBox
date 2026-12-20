import os
from typing import Annotated

from dotenv import load_dotenv
from fastapi import Depends, HTTPException, Request, status
from itsdangerous import BadSignature, SignatureExpired, URLSafeTimedSerializer
from sqlalchemy.orm import Session
from pwdlib import PasswordHash

from app.database import get_db
from app.models import Admin

load_dotenv()
SECRET_KEY = os.getenv("APP_SECRET_KEY")
if not SECRET_KEY or len(SECRET_KEY) < 32:
    raise RuntimeError("APP_SECRET_KEY must be set to a random value of at least 32 characters.")

COOKIE_NAME = "fitbox_session"
serializer = URLSafeTimedSerializer(SECRET_KEY, salt="fitbox-admin-session-v1")
password_hash = PasswordHash.recommended()
DbSession = Annotated[Session, Depends(get_db)]


def hash_password(password: str) -> str:
    return password_hash.hash(password)


def verify_password(password: str, stored_hash: str) -> bool:
    return password_hash.verify(password, stored_hash)


def create_session_token(admin_id: int) -> str:
    return serializer.dumps({"admin_id": admin_id})


def get_current_admin(request: Request, db: DbSession) -> Admin:
    token = request.cookies.get(COOKIE_NAME)
    if not token:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Sign in required.")
    try:
        payload = serializer.loads(token, max_age=60 * 60 * 12)
        admin_id = int(payload["admin_id"])
    except (BadSignature, SignatureExpired, KeyError, TypeError, ValueError):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Session expired. Sign in again.")
    admin = db.get(Admin, admin_id)
    if not admin or not admin.is_active:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Account is unavailable.")
    return admin


CurrentAdmin = Annotated[Admin, Depends(get_current_admin)]
