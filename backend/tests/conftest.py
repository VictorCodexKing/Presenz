"""Test fixtures: in-memory SQLite DB + temp local storage, wired into the app.

PostgreSQL-specific column types (UUID) are mapped to a SQLite-compatible type so the same
models run under SQLite for fast, container-free tests. The UNIQUE(client_event_id) index
still applies, so idempotency is genuinely exercised.
"""
import uuid

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

import app.models  # noqa: F401  (register models)
from app.core.deps import get_current_user  # noqa: F401
from app.core.security import hash_password
from app.db.base import Base, get_db
from app.main import create_app
from app.models import Office, User
from app.storage import get_storage
from app.storage.local import LocalDiskStorage


@pytest.fixture()
def engine():
    eng = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    # Enforce FK + CHECK constraints under SQLite.
    @event.listens_for(eng, "connect")
    def _fk_on(dbapi_con, _):
        dbapi_con.execute("PRAGMA foreign_keys=ON")

    Base.metadata.create_all(eng)
    yield eng
    Base.metadata.drop_all(eng)


@pytest.fixture()
def db_session(engine):
    TestingSession = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    session = TestingSession()
    yield session
    session.close()


@pytest.fixture()
def seeded(db_session):
    office = Office(
        name="Test HQ", latitude=3.157764, longitude=101.711861, radius_meters=50
    )
    db_session.add(office)
    db_session.flush()
    admin = User(
        email="admin@test.local",
        username="admin",
        full_name="Admin",
        password_hash=hash_password("admin-pw"),
        role="admin",
        office_id=office.id,
    )
    employee = User(
        email="emp@test.local",
        username="emp",
        full_name="Emp Tester",
        password_hash=hash_password("emp-pw"),
        role="employee",
        office_id=office.id,
    )
    db_session.add_all([admin, employee])
    db_session.commit()
    return {"office": office, "admin": admin, "employee": employee}


@pytest.fixture()
def client(engine, tmp_path, seeded):
    app = create_app()
    TestingSession = sessionmaker(bind=engine, autoflush=False, autocommit=False)

    def _get_db():
        db = TestingSession()
        try:
            yield db
        finally:
            db.close()

    storage = LocalDiskStorage(base_dir=str(tmp_path / "uploads"))

    app.dependency_overrides[get_db] = _get_db
    app.dependency_overrides[get_storage] = lambda: storage

    with TestClient(app) as c:
        c.storage = storage  # expose for assertions
        yield c
