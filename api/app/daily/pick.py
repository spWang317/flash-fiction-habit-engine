"""오늘의 한 편 — 데이터베이스 없이 계산되는 부분.

같은 사용자는 같은 날 언제 들어와도 같은 작품을 받는다. 선택 결과를 저장하지
않고, 사용자 식별자와 날짜의 해시로 후보 목록에서 한 편을 고른다.
"""
import hashlib
from datetime import date
from typing import Literal, Sequence, TypeVar

T = TypeVar("T")
Phase = Literal["curated", "taste"]


def daily_index(user_id: object, day: date, n: int) -> int:
    """(사용자, 날짜)마다 고정된 0 이상 n 미만의 정수."""
    if n <= 0:
        raise ValueError("후보가 비어 있습니다")
    seed = hashlib.sha256(f"{user_id}:{day.isoformat()}".encode()).digest()
    return int.from_bytes(seed[:8], "big") % n


def daily_choice(user_id: object, day: date, candidates: Sequence[T]) -> T:
    """정렬이 고정된 후보 목록에서 오늘의 한 편을 고른다."""
    return candidates[daily_index(user_id, day, len(candidates))]


def choose_phase(
    signup: date, today: date, rated_count: int, *, newcomer_days: int, ratings_for_taste: int
) -> Phase:
    """배급 단계.

    - curated: 가입 초기이거나 평가가 적을 때. 전문가가 고른 작품에서만 고른다.
    - taste: 평가가 쌓인 뒤. 취향 벡터와 가까운 작품에서 고른다.
    """
    if (today - signup).days < newcomer_days or rated_count < ratings_for_taste:
        return "curated"
    return "taste"


def weight_partners(
    rows: Sequence[tuple[T, str | None]], partners: Sequence[str], multiplicity: int = 2
) -> list[T]:
    """협력 출판사 작품을 후보 목록에 여러 번 넣어 선택 확률을 높인다.

    rows 는 (작품 식별자, 출판사)이며 정렬이 고정되어 있어야 한다.
    """
    partner_set = set(partners)
    out: list[T] = []
    for work_id, publisher in rows:
        out.extend([work_id] * (multiplicity if publisher in partner_set else 1))
    return out
