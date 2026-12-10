"""서비스의 하루는 한국 표준시(KST) 자정에 바뀐다."""
from datetime import date, datetime, timedelta, timezone

KST = timezone(timedelta(hours=9))
KST_NAME = "Asia/Seoul"


def now_kst() -> datetime:
    return datetime.now(KST)


def day_start(day: date) -> datetime:
    return datetime(day.year, day.month, day.day, tzinfo=KST)


def month_start(day: date) -> datetime:
    return datetime(day.year, day.month, 1, tzinfo=KST)
