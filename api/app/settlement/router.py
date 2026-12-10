"""관리자용 월 정산 명세."""
import re
from collections import Counter

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.deps import require_admin
from app.clock import KST_NAME
from app.db import get_db
from app.events.completion import AcceptAll, FinishRecord, FinishValidator
from app.settlement.calc import WorkFinishes, settle
from app.tuning import tuning

router = APIRouter(prefix="/admin", tags=["admin"], dependencies=[Depends(require_admin)])

# 같은 독자가 같은 작품을 한 달에 여러 번 완독해도 첫 완독 한 번만 센다.
MONTHLY_FINISHES = text(
    """
    WITH first_finish AS (
      SELECT DISTINCT ON (e.user_id, e.work_id)
             e.user_id, e.work_id, e.created_at, e.meta
        FROM events e
       WHERE e.event_type = 'finish'
         AND e.work_id IS NOT NULL
         AND date_trunc('month', e.created_at AT TIME ZONE :tz) = to_date(:month, 'YYYY-MM')
       ORDER BY e.user_id, e.work_id, e.created_at
    )
    SELECT w.id AS work_id, w.title, w.author, w.length_chars,
           coalesce(b.publisher, '') AS publisher,
           coalesce((f.meta->>'auto')::boolean, false) AS auto,
           (SELECT count(*) FROM events h
             WHERE h.user_id = f.user_id AND h.work_id = f.work_id
               AND h.event_type = 'heartbeat' AND h.created_at <= f.created_at) AS pings_before
      FROM first_finish f
      JOIN works w ON w.id = f.work_id
      JOIN books b ON b.id = w.book_id
     WHERE w.length_chars IS NOT NULL
    """
)


async def monthly_finishes(db: AsyncSession, month: str, validator: FinishValidator) -> list[WorkFinishes]:
    rows = (await db.execute(MONTHLY_FINISHES, {"month": month, "tz": KST_NAME})).mappings().all()
    counts: Counter = Counter()
    info: dict = {}
    for r in rows:
        record = FinishRecord(auto=r["auto"], pings_before=r["pings_before"], length_chars=r["length_chars"])
        if validator.is_valid(record):
            counts[r["work_id"]] += 1
            info[r["work_id"]] = r
    return [
        WorkFinishes(
            title=info[w]["title"],
            author=info[w]["author"],
            publisher=info[w]["publisher"],
            length_chars=info[w]["length_chars"],
            valid_finishes=n,
        )
        for w, n in counts.items()
    ]


@router.get("/settlement")
async def settlement(
    month: str = Query(description="YYYY-MM"),
    subscribers: int = Query(default=0, ge=0),
    price: int = Query(default=0, ge=0),
    db: AsyncSession = Depends(get_db),
):
    if not re.fullmatch(r"\d{4}-(0[1-9]|1[0-2])", month):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "month 는 YYYY-MM 형식입니다")
    rows = await monthly_finishes(db, month, AcceptAll())
    statement = settle(
        rows,
        revenue=subscribers * price,
        pool_rate=tuning.pool_rate,
        reference_chars=tuning.reference_chars,
    )
    return {"month": month, "subscribers": subscribers, "price": price, **statement.as_dict()}
