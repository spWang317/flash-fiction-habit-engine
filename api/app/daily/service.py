"""오늘의 한 편 — 후보를 모으는 질의."""
import random
from datetime import date, datetime
from typing import Optional
from uuid import UUID

import numpy as np
from sqlalchemy import case, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.clock import day_start, now_kst
from app.daily.pick import Phase, choose_phase, daily_choice, weight_partners
from app.models import Book, Event, Read, Setting, User, Work
from app.tuning import tuning


async def get_setting(db: AsyncSession, key: str, default):
    value = (await db.execute(select(Setting.value).where(Setting.key == key))).scalar_one_or_none()
    return default if value is None else value


async def taste_profile(db: AsyncSession, user_id: UUID, before: datetime) -> Optional[list[float]]:
    """취향 벡터 — 높게 평가한 작품 임베딩의 평균.

    `before` 이전의 평가만 쓴다. 오늘의 한 편을 정할 때는 오늘 0시를 넘겨서,
    하루 동안의 활동으로 그날의 작품이 바뀌지 않게 한다.
    """
    rows = (
        await db.execute(
            select(Work.embedding)
            .join(Read, Read.work_id == Work.id)
            .where(
                Read.user_id == user_id,
                Read.rating >= tuning.taste_min_rating,
                Read.read_at < before,
                Work.embedding.is_not(None),
            )
            .order_by(Read.read_at.desc())
            .limit(tuning.taste_history)
        )
    ).scalars().all()
    if not rows:
        return None
    return np.mean(np.array([np.asarray(v, dtype=float) for v in rows]), axis=0).tolist()


def brevity_term():
    """짧을수록 1에 가깝고 기준 길이 이상이면 0. 길이를 모르면 0."""
    cap = float(tuning.brevity_cap_chars)
    return 1.0 - func.least(func.coalesce(Work.length_chars, cap), cap) / cap


def editorial_term():
    return func.coalesce(Work.editorial_score, 0) / 10.0


def partner_term(partners: list[str]):
    if not partners:
        return 0.0
    return case((Book.publisher.in_(partners), 1.0), else_=0.0)


def taste_score(profile: list[float], partners: list[str]):
    """취향 단계의 정렬 점수. 작을수록 앞선다.

    취향 거리가 주축이고, 전문가 점수·협력 출판사·짧은 분량이 거리를 조금 줄인다.
    """
    return (
        Work.embedding.cosine_distance(profile)
        - tuning.w_editorial * editorial_term()
        - tuning.w_partner * partner_term(partners)
        - tuning.w_brevity * brevity_term()
    )


def finished_before(user_id: UUID, before: Optional[datetime] = None):
    stmt = select(Event.work_id).where(
        Event.user_id == user_id, Event.event_type == "finish", Event.work_id.is_not(None)
    )
    if before is not None:
        stmt = stmt.where(Event.created_at < before)
    return stmt


async def _rated_count(db: AsyncSession, user_id: UUID, before: datetime) -> int:
    return (
        await db.execute(
            select(func.count()).select_from(Read).where(Read.user_id == user_id, Read.read_at < before)
        )
    ).scalar_one()


async def _candidates(
    db: AsyncSession, user: User, phase: Phase, exclude, profile_before: datetime, top_k: int
) -> list[UUID]:
    """단계에 맞는 후보를 고정된 순서로 돌려준다. 비면 범위를 넓힌다."""
    partners: list[str] = await get_setting(db, "partner_publishers", [])
    licensed_only = await get_setting(db, "reading_mode", "metadata_only") == "licensed"

    def catalog():
        # 이용 허락 작품만 본문을 내보내는 동안에는 그 작품들만 배급한다.
        stmt = select(Work.id).join(Book, Work.book_id == Book.id)
        return stmt.where(Work.licensed) if licensed_only else stmt

    def unread():
        return catalog().where(Work.id.not_in(exclude))

    ids: list[UUID] = []
    if phase == "taste":
        profile = await taste_profile(db, user.id, profile_before)
        if profile is not None:
            stmt = (
                unread()
                .where(Work.embedding.is_not(None))
                .order_by(taste_score(profile, partners), Work.id)
                .limit(top_k)
            )
            ids = list((await db.execute(stmt)).scalars().all())
    if not ids:
        stmt = (
            unread()
            .add_columns(Book.publisher)
            .where(Work.editorial_score >= tuning.curated_min_score)
            .order_by(Work.id)
        )
        rows = [(r[0], r[1]) for r in (await db.execute(stmt)).all()]
        ids = weight_partners(rows, partners, tuning.partner_multiplicity)
    if not ids:  # 선별 풀을 다 읽었으면 아직 안 읽은 작품 전체
        ids = list((await db.execute(unread().order_by(Work.id))).scalars().all())
    if not ids:  # 전부 읽었으면 다시 읽기를 허용
        ids = list((await db.execute(catalog().order_by(Work.id))).scalars().all())
    return ids


async def pick_today(db: AsyncSession, user: User, today: date) -> tuple[UUID, Phase]:
    """오늘의 한 편. 오늘 0시 이전의 기록만으로 정한다."""
    start = day_start(today)
    phase = choose_phase(
        user.created_at.astimezone(start.tzinfo).date(),
        today,
        await _rated_count(db, user.id, start),
        newcomer_days=tuning.newcomer_days,
        ratings_for_taste=tuning.ratings_for_taste,
    )
    ids = await _candidates(db, user, phase, finished_before(user.id, start), start, tuning.taste_top_k)
    return daily_choice(user.id, today, ids), phase


async def pick_extra(db: AsyncSession, user: User) -> UUID:
    """한 편 더 — 같은 후보 규칙을 지금 시점 기록에 적용해 무작위로 한 편."""
    now = now_kst()
    phase = choose_phase(
        user.created_at.astimezone(now.tzinfo).date(),
        now.date(),
        await _rated_count(db, user.id, now),
        newcomer_days=0,
        ratings_for_taste=tuning.ratings_for_taste,
    )
    ids = await _candidates(db, user, phase, finished_before(user.id), now, tuning.taste_top_k * 2)
    return random.choice(ids)
