"""FastAPI dependencies for authentication and authorization.

`get_current_user` validates the bearer access token and loads the user. `require_admin`
builds on it to gate admin-only endpoints.
"""
import uuid

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jose import JWTError
from sqlalchemy.orm import Session

from app.core.security import ACCESS_TOKEN_TYPE, decode_token
from app.db.base import get_db
from app.models import User

bearer_scheme = HTTPBearer(auto_error=True)

_CREDENTIALS_EXC = HTTPException(
    status_code=status.HTTP_401_UNAUTHORIZED,
    detail="Could not validate credentials",
    headers={"WWW-Authenticate": "Bearer"},
)


def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> User:
    try:
        payload = decode_token(credentials.credentials, expected_type=ACCESS_TOKEN_TYPE)
        user_id = payload.get("sub")
        if user_id is None:
            raise _CREDENTIALS_EXC
        user_uuid = uuid.UUID(str(user_id))
    except (JWTError, ValueError):
        raise _CREDENTIALS_EXC

    user = db.get(User, user_uuid)
    if user is None or not user.is_active:
        raise _CREDENTIALS_EXC
    return user


def require_admin(current_user: User = Depends(get_current_user)) -> User:
    if current_user.role != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin privileges required",
        )
    return current_user
