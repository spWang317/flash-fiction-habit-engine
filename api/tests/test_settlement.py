import math

from app.settlement.calc import WorkFinishes, settle

ROWS = [
    WorkFinishes("가", "작가1", "출판사A", 3000, 10),
    WorkFinishes("나", "작가1", "출판사A", 1500, 10),
    WorkFinishes("다", "작가2", "출판사B", 6000, 3),
    WorkFinishes("라", "작가2", "출판사B", 2000, 0),
]


def statement():
    return settle(ROWS, revenue=1_000_000, pool_rate=0.3, reference_chars=3000)


def test_points_are_finishes_times_length_weight():
    s = statement()
    assert s.pool == 300_000
    assert {l.title: l.points for l in s.works} == {"가": 10.0, "나": 5.0, "다": 6.0}
    assert s.total_points == 21.0


def test_statement_can_be_recomputed_from_its_own_columns():
    s = statement()
    unit = s.pool / s.total_points
    for line in s.works:
        assert line.amount == math.floor(unit * line.valid_finishes * line.length_chars / s.reference_chars)


def test_amounts_never_exceed_pool_and_remainder_is_reported():
    s = statement()
    paid = sum(l.amount for l in s.works)
    assert paid <= s.pool
    assert s.remainder == s.pool - paid
    assert 0 <= s.remainder < len(s.works)


def test_group_totals_match_work_lines():
    s = statement()
    assert sum(p["amount"] for p in s.publishers) == sum(l.amount for l in s.works)
    assert {a["author"]: a["valid_finishes"] for a in s.authors} == {"작가1": 20, "작가2": 3}


def test_empty_month():
    s = settle([], revenue=1_000_000, pool_rate=0.3, reference_chars=3000)
    assert (s.total_points, s.unit_price, s.works, s.remainder) == (0, 0.0, [], 300_000)
