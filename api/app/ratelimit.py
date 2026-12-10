"""Redis로 세는 조회 한도."""
import time
from typing import Optional

import redis.asyncio as redis_async

from app.config import settings

_client: Optional[redis_async.Redis] = None


def _get_client() -> redis_async.Redis:
    global _client
    if _client is None:
        _client = redis_async.from_url(settings.redis_url, decode_responses=True)
    return _client


async def check_unique_views(key: str, item_id: str, limit: int, window_sec: int) -> tuple[bool, int]:
    """정해진 시간 창 안에서 서로 다른 항목을 몇 개 열었는지 센다.

    같은 항목을 다시 여는 것은 세지 않는다. (허용 여부, 현재 개수)를 돌려준다.
    """
    r = _get_client()
    bucket = int(time.time() // window_sec)
    redis_key = f"uv:{key}:{bucket}"

    if await r.sismember(redis_key, item_id):
        return True, await r.scard(redis_key)

    current = await r.scard(redis_key)
    if current >= limit:
        return False, current

    await r.sadd(redis_key, item_id)
    if current == 0:
        await r.expire(redis_key, window_sec)
    return True, current + 1
