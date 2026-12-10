"""작품 상세와 본문."""
from decimal import Decimal
from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.deps import get_current_user
from app.daily.service import get_setting
from app.db import get_db
from app.events.completion import expected_read_minutes
from app.models import AuditLog, Book, Event, Read, User, Work
from app.ratelimit import check_unique_views
from app.tuning import tuning
from app.works.gate import decide_access, preview_slice

router = APIRouter(prefix="/works", tags=["works"])


class WorkDetail(BaseModel):
    id: UUID
    title: str
    author: str
    book_title: str
    publisher: Optional[str] = None
    first_published: Optional[int] = None
    source_url: Optional[str] = None
    one_line_summary: Optional[str] = None
    length_chars: Optional[int] = None
    read_minutes: Optional[int] = None
    access: str  # "none" | "preview" | "full"
    body: Optional[str] = None
    my_rating: Optional[Decimal] = None
    my_comment: Optional[str] = None
    finished: bool = False


@router.get("/{work_id}", response_model=WorkDetail)
async def get_work(
    work_id: UUID,
    request: Request,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    row = (
        await db.execute(select(Work, Book).join(Book, Work.book_id == Book.id).where(Work.id == work_id))
    ).one_or_none()
    if not row:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "작품을 찾을 수 없습니다")
    work, book = row

    reading_mode = await get_setting(db, "reading_mode", "metadata_only")
    access = decide_access(reading_mode, work.licensed, bool(work.body))
    body: Optional[str] = None

    if access != "none":
        # 본문을 내보낼 때는 조회 한도를 확인하고 접근 기록을 남긴다.
        limit = tuning.unique_views_per_hour
        ok, count = await check_unique_views(f"body:{user.id}", str(work.id), limit, 3600)
        if not ok:
            db.add(AuditLog(actor_user_id=user.id, action="work.body.rate_limited", target=str(work.id)))
            await db.commit()
            raise HTTPException(
                status.HTTP_429_TOO_MANY_REQUESTS,
                f"한 시간에 새로 열 수 있는 작품 수({limit}편)를 넘었습니다. 잠시 후 다시 시도해 주세요.",
            )
        body = (
            work.body
            if access == "full"
            else preview_slice(work.body, tuning.preview_max_chars, tuning.preview_max_ratio)
        )
        db.add(
            AuditLog(
                actor_user_id=user.id,
                action=f"work.body.{access}",
                target=str(work.id),
                meta={
                    "ip": request.client.host if request.client else None,
                    "ua": request.headers.get("user-agent"),
                    "unique_in_window": count,
                },
            )
        )
        await db.commit()

    my_read = (
        await db.execute(select(Read).where(Read.user_id == user.id, Read.work_id == work.id))
    ).scalar_one_or_none()
    finished = (
        await db.execute(
            select(func.count(Event.id)).where(
                Event.user_id == user.id, Event.work_id == work.id, Event.event_type == "finish"
            )
        )
    ).scalar_one() > 0

    return WorkDetail(
        id=work.id,
        title=work.title,
        author=work.author,
        book_title=book.title,
        publisher=book.publisher,
        first_published=work.first_published,
        source_url=work.source_url,
        one_line_summary=work.one_line_summary,
        length_chars=work.length_chars,
        read_minutes=expected_read_minutes(work.length_chars, tuning.reading_speed_cpm),
        access=access,
        body=body,
        my_rating=my_read.rating if my_read else None,
        my_comment=my_read.comment if my_read else None,
        finished=finished,
    )
