"""연속 읽기 일수와 빈틈 잇기.

하루를 건너뛰어도 연속 기록이 끊기지 않도록, 하루짜리 빈틈은 한 달에 정해진
횟수만큼 이어 준다. 이어 준 날은 일수에 더하지 않는다.
"""
from collections import Counter
from dataclasses import dataclass, field
from datetime import date, timedelta
from typing import Iterable

ONE_DAY = timedelta(days=1)


@dataclass(frozen=True)
class Streak:
    days: int = 0  # 연속으로 읽은 일수(이어 준 날 제외)
    alive: bool = False  # 오늘 읽으면 기록이 이어지는가
    forgave_yesterday: bool = False  # 어제의 빈틈을 이어 주었는가
    forgiven: tuple[date, ...] = field(default_factory=tuple)  # 이어 준 날 전체(달력 표시용)


def calc_streak(read_days: Iterable[date], today: date, forgive_per_month: int = 2) -> Streak:
    """읽은 날짜들로 오늘 기준 연속 기록을 계산한다.

    날짜를 오래된 순으로 훑으면서 다음 규칙을 적용한다.
    - 다음 읽은 날이 바로 이튿날이면 일수를 더한다.
    - 하루만 비었고 그 달의 잇기 횟수가 남았으면 이어 주고 일수를 더한다.
    - 그 밖에는 새로 센다.
    잇기 횟수는 빈 날이 속한 달에서 쓴다. 기록이 끊겨도 이미 쓴 횟수는 돌아오지 않는다.
    """
    days = sorted({d for d in read_days if d <= today})
    if not days:
        return Streak()

    used: Counter[tuple[int, int]] = Counter()
    forgiven: list[date] = []

    def try_forgive(gap_day: date) -> bool:
        month = (gap_day.year, gap_day.month)
        if used[month] >= forgive_per_month:
            return False
        used[month] += 1
        forgiven.append(gap_day)
        return True

    run = 1
    for prev, cur in zip(days, days[1:]):
        gap = (cur - prev).days
        if gap == 1 or (gap == 2 and try_forgive(prev + ONE_DAY)):
            run += 1
        else:
            run = 1

    last = days[-1]
    yesterday = today - ONE_DAY
    if last >= yesterday:
        return Streak(run, True, False, tuple(forgiven))
    if last == yesterday - ONE_DAY and try_forgive(yesterday):
        return Streak(run, True, True, tuple(forgiven))
    return Streak(0, False, False, tuple(forgiven))


def week_rhythm(read_days: Iterable[date], today: date) -> list[bool]:
    """최근 7일(오래된 날 → 오늘) 가운데 읽은 날."""
    day_set = set(read_days)
    return [(today - timedelta(days=6 - i)) in day_set for i in range(7)]
