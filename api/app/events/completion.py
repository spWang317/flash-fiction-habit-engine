"""완독 판정.

완독은 두 가지로 기록된다.
- 독자가 마지막 장에서 누르는 '다 읽었어요'
- 버튼을 누르지 않아도, 화면에 머문 시간이 작품 길이에 맞는 읽기 시간을 채웠을 때

머문 시간은 클라이언트가 일정 간격으로 보내는 신호의 개수로 센다.
"""
import math
from dataclasses import dataclass
from typing import Optional, Protocol


def expected_read_seconds(length_chars: int, cpm: float) -> float:
    return length_chars / cpm * 60.0


def expected_read_minutes(length_chars: Optional[int], cpm: float) -> Optional[int]:
    if not length_chars:
        return None
    return max(1, math.ceil(length_chars / cpm))


def dwell_seconds(pings: int, interval_sec: int) -> int:
    return pings * interval_sec


def auto_finish_due(pings: int, length_chars: Optional[int], *, cpm: float, interval_sec: int) -> bool:
    """머문 시간이 예상 읽기 시간을 채웠는가."""
    if not length_chars:
        return False
    return dwell_seconds(pings, interval_sec) >= expected_read_seconds(length_chars, cpm)


@dataclass(frozen=True)
class FinishRecord:
    auto: bool
    pings_before: int
    length_chars: int


class FinishValidator(Protocol):
    """정산에 넣을 완독인지 가리는 규칙의 자리."""

    def is_valid(self, record: FinishRecord) -> bool: ...


class AcceptAll:
    """데모용 규칙 — 기록된 완독을 모두 인정한다."""

    def is_valid(self, record: FinishRecord) -> bool:
        return True
