"""Idempotent seed data for local development and testing.

Creates:
  - One office in Kuala Lumpur with a 50 m radius geofence.
  - One admin user.
  - Three employee users (Jauhanur, Fatih, Victor) assigned to that office.

Run after migrations (from backend/):

    python -m app.db.seed

Re-running is safe: existing rows (matched by email / office name) are left untouched,
but a missing full_name on an existing user is backfilled.
Default passwords are for local dev only; change them in any real environment.
"""
from __future__ import annotations

from datetime import date

from app.core.security import hash_password
from app.db.base import SessionLocal
from app.models import Holiday, Office, User

# A few example Malaysia national public holidays (admin can edit/add more in the app).
SEED_HOLIDAYS = [
    (date(2026, 1, 1), "New Year's Day"),
    (date(2026, 5, 1), "Labour Day"),
    (date(2026, 8, 31), "Merdeka Day"),
    (date(2026, 12, 25), "Christmas Day"),
]

# Trinity Technologies HQ, Kuala Lumpur (example coordinates).
SEED_OFFICE_NAME = "Trinity HQ — Kuala Lumpur"
SEED_OFFICE_LAT = 3.157764
SEED_OFFICE_LNG = 101.711861
SEED_OFFICE_RADIUS = 50

SEED_ADMIN = {
    "email": "admin@trinitytech.com.my",
    "username": "admin",
    "full_name": "Admin",
    "password": "Admin#12345",
    "role": "admin",
}

SEED_EMPLOYEES = [
    {"email": "jauhanur@trinitytech.com.my", "username": "jauhanur", "full_name": "Jauhanur"},
    {"email": "fatih@trinitytech.com.my", "username": "fatih", "full_name": "Fatih"},
    {"email": "victor@trinitytech.com.my", "username": "victor", "full_name": "Victor"},
]
EMPLOYEE_PASSWORD = "Employee#12345"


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
            email=SEED_ADMIN["email"],
            username=SEED_ADMIN["username"],
            full_name=SEED_ADMIN["full_name"],
            password=SEED_ADMIN["password"],
            role=SEED_ADMIN["role"],
            office_id=office.id,
        )
        for emp in SEED_EMPLOYEES:
            _ensure_user(
                db,
                email=emp["email"],
                username=emp["username"],
                full_name=emp["full_name"],
                password=EMPLOYEE_PASSWORD,
                role="employee",
                office_id=office.id,
            )

        for hdate, hname in SEED_HOLIDAYS:
            if db.query(Holiday).filter(Holiday.holiday_date == hdate).one_or_none() is None:
                db.add(Holiday(holiday_date=hdate, name=hname))
                print(f"[seed] created holiday {hdate} ({hname})")

        db.commit()
        print("[seed] done.")
    finally:
        db.close()


def _ensure_user(db, *, email, username, full_name, password, role, office_id) -> None:
    # Match by email OR username so re-running after an email/domain change updates the
    # existing account in place instead of colliding on the unique username.
    from sqlalchemy import or_

    existing = (
        db.query(User)
        .filter(or_(User.email == email, User.username == username))
        .one_or_none()
    )
    if existing is not None:
        changed = []
        if existing.email != email:
            existing.email = email
            changed.append("email")
        if not existing.full_name:
            existing.full_name = full_name
            changed.append("full_name")
        if changed:
            print(f"[seed] updated {', '.join(changed)} for '{username}' -> {email}")
        else:
            print(f"[seed] user '{email}' already up to date ({existing.id})")
        return
    user = User(
        email=email,
        username=username,
        full_name=full_name,
        password_hash=hash_password(password),
        role=role,
        office_id=office_id,
        is_active=True,
    )
    db.add(user)
    print(f"[seed] created {role} user '{email}' ({full_name})")


if __name__ == "__main__":
    run()
