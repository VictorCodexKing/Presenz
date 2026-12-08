"""Idempotent seed data for local development and testing.

Creates:
  - One office in Kuala Lumpur with a 50 m radius geofence.
  - One admin user.
  - One employee user assigned to that office.

Run after migrations (from backend/):

    python -m app.db.seed

Re-running is safe: existing rows (matched by email / office name) are left untouched.
Default passwords are for local dev only; change them in any real environment.
"""
from __future__ import annotations

from app.core.security import hash_password
from app.db.base import SessionLocal
from app.models import Office, User

# Trinity Technologies HQ, Kuala Lumpur (example coordinates).
SEED_OFFICE_NAME = "Trinity HQ — Kuala Lumpur"
SEED_OFFICE_LAT = 3.157764
SEED_OFFICE_LNG = 101.711861
SEED_OFFICE_RADIUS = 50

SEED_ADMIN_EMAIL = "admin@trinitytech.local"
SEED_ADMIN_PASSWORD = "Admin#12345"

SEED_EMPLOYEE_EMAIL = "employee@trinitytech.local"
SEED_EMPLOYEE_PASSWORD = "Employee#12345"


def run() -> None:
    db = SessionLocal()
    try:
        office = (
            db.query(Office).filter(Office.name == SEED_OFFICE_NAME).one_or_none()
        )
        if office is None:
            office = Office(
                name=SEED_OFFICE_NAME,
                latitude=SEED_OFFICE_LAT,
                longitude=SEED_OFFICE_LNG,
                radius_meters=SEED_OFFICE_RADIUS,
            )
            db.add(office)
            db.flush()  # populate office.id for the FK below
            print(f"[seed] created office '{SEED_OFFICE_NAME}' ({office.id})")
        else:
            print(f"[seed] office '{SEED_OFFICE_NAME}' already exists ({office.id})")

        _ensure_user(
            db,
            email=SEED_ADMIN_EMAIL,
            username="admin",
            password=SEED_ADMIN_PASSWORD,
            role="admin",
            office_id=office.id,
        )
        _ensure_user(
            db,
            email=SEED_EMPLOYEE_EMAIL,
            username="employee",
            password=SEED_EMPLOYEE_PASSWORD,
            role="employee",
            office_id=office.id,
        )

        db.commit()
        print("[seed] done.")
    finally:
        db.close()


def _ensure_user(db, *, email, username, password, role, office_id) -> None:
    existing = db.query(User).filter(User.email == email).one_or_none()
    if existing is not None:
        print(f"[seed] user '{email}' already exists ({existing.id})")
        return
    user = User(
        email=email,
        username=username,
        password_hash=hash_password(password),
        role=role,
        office_id=office_id,
        is_active=True,
    )
    db.add(user)
    print(f"[seed] created {role} user '{email}'")


if __name__ == "__main__":
    run()
