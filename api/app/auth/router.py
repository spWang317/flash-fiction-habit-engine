"""가입·로그인·로그아웃. 세션은 httpOnly 쿠키에 담은 JWT."""
from datetime import datetime, timedelta, timezone
from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Response, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.deps import get_current_user
from app.auth.security import create_access_token, hash_password, verify_password
from app.config import settings
from app.db import get_db
from app.models import AuditLog, User

router = APIRouter(prefix="/auth", tags=["auth"])


class Credentials(BaseModel):
    username: str = Field(min_length=3, max_length=50, pattern=r"^[A-Za-z0-9_.-]+$")
    password: str = Field(min_length=8, max_length=128)
    nickname: Optional[str] = Field(default=None, max_length=30)


class UserOut(BaseModel):
    id: UUID
    username: str
    nickname: Optional[str] = None
    role: str


def _set_session(response: Response, user: User) -> None:
    response.set_cookie(
        settings.cookie_name,
        create_access_token(str(user.id), user.role),
        max_age=settings.jwt_expire_minutes * 60,
        httponly=True,
        secure=settings.cookie_secure,
        samesite=settings.cookie_samesite,
        path="/",
    )


def _out(user: User) -> UserOut:
    return UserOut(id=user.id, username=user.username, nickname=user.nickname, role=user.role)


@router.post("/register", response_model=UserOut, status_code=status.HTTP_201_CREATED)
async def register(payload: Credentials, response: Response, db: AsyncSession = Depends(get_db)):
    exists = (await db.execute(select(User.id).where(User.username == payload.username))).first()
    if exists:
        raise HTTPException(status.HTTP_409_CONFLICT, "이미 쓰고 있는 아이디입니다")
    user = User(
        username=payload.username,
        nickname=payload.nickname,
        password_hash=hash_password(payload.password),
    )
    db.add(user)
    await db.flush()
    db.add(AuditLog(actor_user_id=user.id, action="auth.register"))
    await db.commit()
    _set_session(response, user)
    return _out(user)


@router.post("/login", response_model=UserOut)
async def login(payload: Credentials, response: Response, db: AsyncSession = Depends(get_db)):
    user = (await db.execute(select(User).where(User.username == payload.username))).scalar_one_or_none()
    invalid = HTTPException(status.HTTP_401_UNAUTHORIZED, "아이디 또는 비밀번호가 맞지 않습니다")
    if not user:
        raise invalid

    now = datetime.now(timezone.utc)
    if user.locked_until and user.locked_until > now:
        raise HTTPException(status.HTTP_423_LOCKED, "로그인 시도가 많아 잠시 잠겼습니다")

    if not verify_password(payload.password, user.password_hash):
        user.failed_logins += 1
        if user.failed_logins >= settings.max_failed_logins:
            user.locked_until = now + timedelta(minutes=settings.lockout_minutes)
            user.failed_logins = 0
            db.add(AuditLog(actor_user_id=user.id, action="auth.locked"))
        await db.commit()
        raise invalid

    user.failed_logins = 0
    user.locked_until = None
    db.add(AuditLog(actor_user_id=user.id, action="auth.login"))
    await db.commit()
    _set_session(response, user)
    return _out(user)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout(response: Response):
    response.delete_cookie(settings.cookie_name, path="/")


@router.get("/me", response_model=UserOut)
async def me(user: User = Depends(get_current_user)):
    return _out(user)
