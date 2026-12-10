"""한 줄 검색.

순위는 오늘의 한 편과 같은 재료로 매긴다. 검색어와의 거리가 주축이고,
취향 거리·전문가 점수·협력 출판사·짧은 분량이 비슷한 후보 사이의 순서를 조정한다.
검색어가 비어 있으면 무작위로 고른다.
"""
from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy import func, null, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.deps import get_current_user
from app.clock import now_kst
from app.daily.service import (
    brevity_term,
    editorial_term,
    finished_before,
    get_setting,
    partner_term,
    taste_profile,
)
from app.db import get_db
from app.models import Book, User, Work
from app.search.embedding import get_embedder
from app.tuning import tuning

router = APIRouter(prefix="/search", tags=["search"])


class SearchRequest(BaseModel):
    query: str = Field(default="", max_length=200)
    k: int = Field(default=3, ge=1, le=20)
    skip: int = Field(default=0, ge=0)


class SearchItem(BaseModel):
    id: UUID
    title: str
    author: str
    book_title: str
    one_line_summary: Optional[str] = None
    length_chars: Optional[int] = None
    distance: Optional[float] = None
    already_read: bool


class SearchResponse(BaseModel):
    query: str
    is_random: bool
    results: list[SearchItem]


def rank_score(query_distance, profile: Optional[list[float]], partners: list[str]):
    score = (
        query_distance
        - tuning.search_w_editorial * editorial_term()
        - tuning.search_w_partner * partner_term(partners)
        - tuning.search_w_brevity * brevity_term()
    )
    if profile is not None:
        score = score + tuning.search_w_taste * Work.embedding.cosine_distance(profile)
    return score


@router.post("", response_model=SearchResponse)
async def search(
    payload: SearchRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    text = payload.query.strip()
    already_read = Work.id.in_(finished_before(user.id)).label("already_read")
    base = (
        select(Work, Book.title, already_read)
        .join(Book, Work.book_id == Book.id)
        .where(Work.embedding.is_not(None))
    )

    if not text:
        stmt = base.add_columns(null().label("distance")).order_by(func.random())
    else:
        query_vec = await get_embedder().embed_query(text)
        distance = Work.embedding.cosine_distance(query_vec).label("distance")
        profile = await taste_profile(db, user.id, now_kst())
        partners: list[str] = await get_setting(db, "partner_publishers", [])
        stmt = base.add_columns(distance).order_by(rank_score(distance, profile, partners), Work.id)

    rows = (await db.execute(stmt.offset(payload.skip).limit(payload.k))).all()
    return SearchResponse(
        query=text,
        is_random=not text,
        results=[
            SearchItem(
                id=work.id,
                title=work.title,
                author=work.author,
                book_title=book_title,
                one_line_summary=work.one_line_summary,
                length_chars=work.length_chars,
                distance=None if dist is None else float(dist),
                already_read=bool(read),
            )
            for work, book_title, read, dist in rows
        ],
    )
