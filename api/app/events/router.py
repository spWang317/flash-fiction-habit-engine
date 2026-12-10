"""행동 기록 수집 — 완독, 구매 링크 클릭, 읽기 신호."""
from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends, Response, status
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.deps import get_current_user
from app.clock import month_start, now_kst
from app.db import get_db
from app.events.completion import auto_finish_due
from app.models import Event, User, Work
from app.tuning import tuning

router = APIRouter(prefix="/events", tags=["events"])


class EventCreate(BaseModel):
    event_type: str = Field(pattern="^(finish|purchase_click|heartbeat)$")
    work_id: Optional[UUID] = None
    source: Optional[str] = Field(default=None, max_length=20)


async def _count(db: AsyncSession, user_id: UUID, work_id: UUID, event_type: str, since) -> int:
    return (
        await db.execute(
            select(func.count(Event.id)).where(
                Event.user_id == user_id,
                Event.work_id == work_id,
                Event.event_type == event_type,
                Event.created_at >= since,
            )
        )
    ).scalar_one()


async def _maybe_auto_finish(db: AsyncSession, user_id: UUID, work_id: UUID) -> None:
    """이번 달에 머문 시간이 읽기 시간을 채웠고 완독 기록이 아직 없으면 완독을 남긴다."""
    length = (await db.execute(select(Work.length_chars).where(Work.id == work_id))).scalar_one_or_none()
    since = month_start(now_kst().date())
    await db.flush()
    pings = await _count(db, user_id, work_id, "heartbeat", since)
    if not auto_finish_due(
        pings, length, cpm=tuning.reading_speed_cpm, interval_sec=tuning.ping_interval_sec
    ):
        return
    if await _count(db, user_id, work_id, "finish", since):
        return
    db.add(
        Event(
            user_id=user_id,
            work_id=work_id,
            event_type="finish",
            source="auto",
            meta={"auto": True, "pings": pings},
        )
    )


@router.post("", status_code=status.HTTP_204_NO_CONTENT)
async def create_event(
    payload: EventCreate,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    db.add(
        Event(
            user_id=user.id,
            work_id=payload.work_id,
            event_type=payload.event_type,
            source=payload.source,
        )
    )
    if payload.event_type == "heartbeat" and payload.work_id is not None:
        await _maybe_auto_finish(db, user.id, payload.work_id)
    await db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/config")
async def client_config():
    """읽기 화면이 신호를 보내는 간격."""
    return {"ping_interval_sec": tuning.ping_interval_sec}
