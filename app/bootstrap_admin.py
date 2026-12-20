import os

from dotenv import load_dotenv
from sqlalchemy import select

from app.auth import hash_password
from app.database import Base, SessionLocal, engine
from app.models import Admin

load_dotenv()


def main():
    email = os.getenv("ADMIN_EMAIL", "").strip().lower()
    password = os.getenv("ADMIN_PASSWORD", "")
    if not email or not password:
        raise SystemExit("Set ADMIN_EMAIL and ADMIN_PASSWORD in .env before bootstrapping.")
    if len(password) < 12:
        raise SystemExit("ADMIN_PASSWORD must be at least 12 characters.")

    Base.metadata.create_all(bind=engine)
    with SessionLocal() as db:
        existing = db.scalar(select(Admin).where(Admin.email == email))
        if existing:
            raise SystemExit(f"An admin with {email} already exists; no changes made.")
        db.add(Admin(email=email, password_hash=hash_password(password)))
        db.commit()
    print(f"Created initial admin: {email}")


if __name__ == "__main__":
    main()
