"""별점과 한 줄 평. 사용자·작품마다 한 행으로 유지한다."""
from decimal import Decimal
from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends, Response, status
from pydantic import BaseModel, Field
from sqlalchemy import delete, func
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.deps import get_current_user
from app.db import get_db
from app.models import Read, User

router = APIRouter(prefix="/reads", tags=["reads"])


class ReadUpsert(BaseModel):
    work_id: UUID
    rating: Optional[Decimal] = Field(default=None, ge=Decimal("0.5"), le=Decimal("5"), multiple_of=Decimal("0.5"))
    comment: Optional[str] = Field(default=None, max_length=1000)


@router.post("", status_code=status.HTTP_204_NO_CONTENT)
async def upsert_read(
    payload: ReadUpsert,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    comment = (payload.comment or "").strip() or None
    if payload.rating is None and comment is None:
        # 별점과 평을 모두 비우면 평가를 지운다.
        await db.execute(delete(Read).where(Read.user_id == user.id, Read.work_id == payload.work_id))
    else:
        stmt = insert(Read).values(
            user_id=user.id, work_id=payload.work_id, rating=payload.rating, comment=comment
        )
        stmt = stmt.on_conflict_do_update(
            constraint="uq_reads_user_work",
            set_={"rating": stmt.excluded.rating, "comment": stmt.excluded.comment, "read_at": func.now()},
        )
        await db.execute(stmt)
    await db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
