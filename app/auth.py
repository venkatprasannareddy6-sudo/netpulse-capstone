from typing import Annotated

import jwt
from fastapi import Depends, Header, HTTPException, status
from sqlalchemy import select

from app.db.database import SessionDependency
from app.db.models import UserRow
from app.security import decode_access_token


def _unauthorized() -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Unauthorized",
        headers={"WWW-Authenticate": "Bearer"},
    )


def get_current_user(
    session: SessionDependency,
    authorization: Annotated[str | None, Header()] = None,
) -> UserRow:
    if not authorization or not authorization.startswith("Bearer "):
        raise _unauthorized()
    token = authorization.removeprefix("Bearer ").strip()
    if not token:
        raise _unauthorized()

    try:
        payload = decode_access_token(token)
        username = payload["sub"]
    except (jwt.PyJWTError, KeyError, TypeError, ValueError):
        raise _unauthorized()

    user = session.scalar(select(UserRow).where(UserRow.username == username))
    if user is None or not user.is_active:
        raise _unauthorized()
    return user


def require_admin(current_user: Annotated[UserRow, Depends(get_current_user)]) -> UserRow:
    if current_user.role != "admin":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Forbidden")
    return current_user
