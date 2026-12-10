"""월 정산 명세.

구독 매출의 일정 비율을 정산 풀로 두고, 작품마다 쌓인 포인트에 비례해 나눈다.

    포인트 = 유효 완독 수 × (작품 글자 수 ÷ 기준 글자 수)
    단가   = 풀 ÷ 전체 포인트
    지급액 = floor(단가 × 포인트)

명세에는 작품별 완독 수·가중치·단가가 모두 들어가서, 받는 쪽이 지급액을
그대로 다시 계산해 볼 수 있다. 원 단위 아래는 버리고 남은 금액은 따로 적는다.
"""
import math
from dataclasses import asdict, dataclass, field
from typing import Iterable


@dataclass(frozen=True)
class WorkFinishes:
    title: str
    author: str
    publisher: str
    length_chars: int
    valid_finishes: int


@dataclass(frozen=True)
class Line:
    title: str
    author: str
    publisher: str
    length_chars: int
    valid_finishes: int
    weight: float
    points: float
    amount: int


@dataclass(frozen=True)
class Statement:
    revenue: int
    pool_rate: float
    pool: int
    reference_chars: int
    total_points: float
    unit_price: float
    remainder: int
    works: list[Line] = field(default_factory=list)
    publishers: list[dict] = field(default_factory=list)
    authors: list[dict] = field(default_factory=list)

    def as_dict(self) -> dict:
        return asdict(self)


def _group(lines: list[Line], key: str) -> list[dict]:
    acc: dict[str, dict] = {}
    for line in lines:
        name = getattr(line, key)
        row = acc.setdefault(name, {key: name, "valid_finishes": 0, "points": 0.0, "amount": 0})
        row["valid_finishes"] += line.valid_finishes
        row["points"] = round(row["points"] + line.points, 4)
        row["amount"] += line.amount
    return sorted(acc.values(), key=lambda r: (-r["amount"], r[key]))


def settle(
    rows: Iterable[WorkFinishes], *, revenue: int, pool_rate: float, reference_chars: int
) -> Statement:
    pool = math.floor(revenue * pool_rate)
    weighted = [
        (row, row.length_chars / reference_chars) for row in rows if row.valid_finishes > 0
    ]
    total_points = sum(row.valid_finishes * weight for row, weight in weighted)
    unit = pool / total_points if total_points else 0.0

    lines = [
        Line(
            title=row.title,
            author=row.author,
            publisher=row.publisher,
            length_chars=row.length_chars,
            valid_finishes=row.valid_finishes,
            weight=round(weight, 4),
            points=round(row.valid_finishes * weight, 4),
            amount=math.floor(unit * row.valid_finishes * weight),
        )
        for row, weight in weighted
    ]
    lines.sort(key=lambda l: (-l.points, l.title))
    return Statement(
        revenue=revenue,
        pool_rate=pool_rate,
        pool=pool,
        reference_chars=reference_chars,
        total_points=round(total_points, 4),
        unit_price=round(unit, 2),
        remainder=pool - sum(l.amount for l in lines),
        works=lines,
        publishers=_group(lines, "publisher"),
        authors=_group(lines, "author"),
    )
