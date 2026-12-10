"""오늘의 한 편, 한 편 더, 읽기 기록."""
from datetime import date
from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.deps import get_current_user
from app.clock import KST_NAME, day_start, now_kst
from app.daily.service import pick_extra, pick_today
from app.db import get_db
from app.events.completion import expected_read_minutes
from app.models import Book, Event, User, Work
from app.streak.calc import calc_streak, week_rhythm
from app.tuning import tuning

router = APIRouter(tags=["daily"])


class TodayWork(BaseModel):
    id: UUID
    title: str
    author: str
    one_line_summary: Optional[str] = None
    book_title: Optional[str] = None
    publisher: Optional[str] = None
    length_chars: Optional[int] = None
    read_minutes: Optional[int] = None


class StreakOut(BaseModel):
    days: int
    alive: bool
    forgave_yesterday: bool


class TodayResponse(BaseModel):
    date: str
    phase: str  # "curated" 또는 "taste"
    work: TodayWork
    today_done: bool
    today_reads: int
    streak: StreakOut
    week: list[bool]


class RecordResponse(BaseModel):
    today: str
    streak: StreakOut
    total_finished: int
    read_days: list[date]
    forgiven_days: list[date]


async def read_days(db: AsyncSession, user_id: UUID, limit: int = 400) -> list[date]:
    """완독 기록이 있는 날짜(KST)."""
    day_expr = func.date(func.timezone(KST_NAME, Event.created_at))
    rows = await db.execute(
        select(day_expr)
        .where(Event.user_id == user_id, Event.event_type == "finish")
        .group_by(day_expr)
        .order_by(day_expr.desc())
        .limit(limit)
    )
    return list(rows.scalars().all())


def _streak_out(streak) -> StreakOut:
    return StreakOut(days=streak.days, alive=streak.alive, forgave_yesterday=streak.forgave_yesterday)


@router.get("/today", response_model=TodayResponse)
async def get_today(user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    today = now_kst().date()
    start = day_start(today)
    work_id, phase = await pick_today(db, user, today)
    work, book = (
        await db.execute(select(Work, Book).join(Book, Work.book_id == Book.id).where(Work.id == work_id))
    ).one()

    finished_today = (
        await db.execute(
            select(Event.work_id)
            .where(Event.user_id == user.id, Event.event_type == "finish", Event.created_at >= start)
            .distinct()
        )
    ).scalars().all()

    days = await read_days(db, user.id)
    streak = calc_streak(days, today, tuning.forgive_per_month)
    return TodayResponse(
        date=today.isoformat(),
        phase=phase,
        work=TodayWork(
            id=work.id,
            title=work.title,
            author=work.author,
            one_line_summary=work.one_line_summary,
            book_title=book.title,
            publisher=book.publisher,
            length_chars=work.length_chars,
            read_minutes=expected_read_minutes(work.length_chars, tuning.reading_speed_cpm),
        ),
        today_done=work_id in finished_today,
        today_reads=len(finished_today),
        streak=_streak_out(streak),
        week=week_rhythm(days, today),
    )


@router.get("/today/extra")
async def get_extra(user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    return {"id": await pick_extra(db, user)}


@router.get("/record", response_model=RecordResponse)
async def get_record(user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    """완독 달력에 쓰는 날짜와 연속 기록."""
    today = now_kst().date()
    days = await read_days(db, user.id)
    streak = calc_streak(days, today, tuning.forgive_per_month)
    total = (
        await db.execute(
            select(func.count(func.distinct(Event.work_id))).where(
                Event.user_id == user.id, Event.event_type == "finish"
            )
        )
    ).scalar_one()
    return RecordResponse(
        today=today.isoformat(),
        streak=_streak_out(streak),
        total_finished=total,
        read_days=sorted(days),
        forgiven_days=list(streak.forgiven),
    )
