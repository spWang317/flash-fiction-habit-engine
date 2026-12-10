from collections import Counter
from datetime import date, timedelta

import pytest

from app.daily.pick import choose_phase, daily_choice, daily_index, weight_partners

DAY = date(2026, 6, 20)


def test_same_user_same_day_same_pick():
    works = [f"w{i}" for i in range(40)]
    assert daily_choice("user-a", DAY, works) == daily_choice("user-a", DAY, works)


def test_pick_changes_across_days_and_users():
    works = list(range(1000))
    by_day = {daily_choice("user-a", DAY + timedelta(days=i), works) for i in range(30)}
    by_user = {daily_choice(f"user-{i}", DAY, works) for i in range(30)}
    assert len(by_day) > 20 and len(by_user) > 20


def test_index_is_roughly_uniform():
    counts = Counter(daily_index(f"u{i}", DAY, 10) for i in range(5000))
    assert set(counts) == set(range(10))
    assert max(counts.values()) < 2 * min(counts.values())


def test_empty_candidates_is_an_error():
    with pytest.raises(ValueError):
        daily_index("u", DAY, 0)


def test_phase_depends_on_tenure_and_ratings():
    kw = dict(newcomer_days=7, ratings_for_taste=5)
    assert choose_phase(DAY - timedelta(days=3), DAY, 20, **kw) == "curated"
    assert choose_phase(DAY - timedelta(days=30), DAY, 4, **kw) == "curated"
    assert choose_phase(DAY - timedelta(days=30), DAY, 5, **kw) == "taste"


def test_partner_works_are_repeated_in_order():
    rows = [("a", "P"), ("b", "Q"), ("c", None)]
    assert weight_partners(rows, ["P"], 3) == ["a", "a", "a", "b", "c"]
    assert weight_partners(rows, []) == ["a", "b", "c"]
