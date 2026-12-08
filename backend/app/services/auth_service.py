"""Authentication service: credential verification and token issuing."""
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.core.security import (
    create_access_token,
    create_refresh_token,
    verify_password,
)
from app.models import User


def authenticate(db: Session, identifier: str, password: str) -> User | None:
    """Return the user if the identifier (email or username) + password are valid."""
    user = (
        db.query(User)
        .filter(or_(User.email == identifier, User.username == identifier))
        .one_or_none()
    )
    if user is None or not user.is_active:
        return None
    if not verify_password(password, user.password_hash):
        return None
    return user


def issue_token_pair(user: User) -> tuple[str, str]:
    """Create (access_token, refresh_token) for an authenticated user."""
    access = create_access_token(user_id=str(user.id), role=user.role)
    refresh = create_refresh_token(user_id=str(user.id))
    return access, refresh
