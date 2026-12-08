"""Password hashing utilities (bcrypt via passlib).

JWT issuing/verification lives alongside this module and is fleshed out in Module 2;
Module 1 only needs password hashing for the seed script.
"""
from passlib.context import CryptContext

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


def hash_password(plain: str) -> str:
    return pwd_context.hash(plain)


def verify_password(plain: str, hashed: str) -> bool:
    return pwd_context.verify(plain, hashed)
