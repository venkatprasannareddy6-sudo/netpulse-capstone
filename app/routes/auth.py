from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select

from app.auth import get_current_user
from app.db.database import SessionDependency
from app.db.models import UserRow
from app.models import LoginRequest, TokenResponse, UserResponse
from app.security import create_access_token, verify_password, verify_unknown_user_password

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/login", response_model=TokenResponse)
def login(payload: LoginRequest, session: SessionDependency) -> TokenResponse:
    user = session.scalar(select(UserRow).where(UserRow.username == payload.username))

    if user is None:
        verify_unknown_user_password(payload.password)
        valid = False
    elif not user.is_active:
        valid = False
    else:
        valid = verify_password(payload.password, user.hashed_password)

    if not valid:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid username or password",
            headers={"WWW-Authenticate": "Bearer"},
        )

    return TokenResponse(access_token=create_access_token(user.username, user.role))


@router.get("/me", response_model=UserResponse)
def get_profile(current_user: Annotated[UserRow, Depends(get_current_user)]) -> UserResponse:
    return UserResponse(username=current_user.username, role=current_user.role)
