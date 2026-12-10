from typing import Optional
from uuid import UUID

from fastapi import Cookie, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.security import decode_access_token
from app.config import settings
from app.db import get_db
from app.models import User


async def get_current_user(
    db: AsyncSession = Depends(get_db),
    token: Optional[str] = Cookie(None, alias=settings.cookie_name),
) -> User:
    """세션 쿠키의 JWT로 사용자를 찾는다."""
    unauthorized = HTTPException(status.HTTP_401_UNAUTHORIZED, "로그인이 필요합니다")
    payload = decode_access_token(token) if token else None
    if not payload or "sub" not in payload:
        raise unauthorized
    try:
        user = await db.get(User, UUID(payload["sub"]))
    except ValueError:
        raise unauthorized
    if not user:
        raise unauthorized
    return user


async def require_admin(user: User = Depends(get_current_user)) -> User:
    if user.role != "admin":
        raise HTTPException(status.HTTP_403_FORBIDDEN, "관리자 권한이 필요합니다")
    return user
