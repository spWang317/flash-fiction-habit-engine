from datetime import date, timedelta

from app.streak.calc import calc_streak, week_rhythm

TODAY = date(2026, 6, 20)


def ago(*offsets: int) -> list[date]:
    return [TODAY - timedelta(days=n) for n in offsets]


def test_no_reads():
    s = calc_streak([], TODAY)
    assert (s.days, s.alive) == (0, False)


def test_consecutive_days_including_today():
    s = calc_streak(ago(0, 1, 2), TODAY)
    assert (s.days, s.alive, s.forgave_yesterday) == (3, True, False)


def test_alive_until_end_of_today():
    s = calc_streak(ago(1, 2), TODAY)
    assert (s.days, s.alive) == (2, True)


def test_single_gap_is_bridged_and_not_counted():
    s = calc_streak(ago(0, 1, 3, 4), TODAY)
    assert s.days == 4
    assert s.forgiven == (TODAY - timedelta(days=2),)


def test_two_day_gap_breaks():
    s = calc_streak(ago(0, 1, 4, 5), TODAY)
    assert s.days == 2
    assert s.forgiven == ()


def test_yesterday_gap_is_bridged_before_reading_today():
    s = calc_streak(ago(2, 3), TODAY)
    assert (s.days, s.alive, s.forgave_yesterday) == (2, True, True)


def test_stale_record_is_reset():
    s = calc_streak(ago(3, 4, 5), TODAY)
    assert (s.days, s.alive) == (0, False)


def test_monthly_budget_is_spent_oldest_first():
    # 같은 달에 하루짜리 빈틈이 세 번: 앞의 두 번만 이어 주고 세 번째에서 새로 센다.
    s = calc_streak(ago(0, 2, 4, 6), TODAY, forgive_per_month=2)
    assert s.days == 1
    assert len(s.forgiven) == 2


def test_budget_is_counted_per_calendar_month():
    today = date(2026, 7, 3)
    reads = [date(2026, 6, 26), date(2026, 6, 28), date(2026, 6, 30), date(2026, 7, 2), date(2026, 7, 3)]
    s = calc_streak(reads, today, forgive_per_month=2)
    assert s.days == 5
    assert s.forgiven == (date(2026, 6, 27), date(2026, 6, 29), date(2026, 7, 1))


def test_week_rhythm_is_oldest_first():
    assert week_rhythm(ago(0, 6), TODAY) == [True, False, False, False, False, False, True]
