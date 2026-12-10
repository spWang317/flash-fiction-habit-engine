import pytest

from app.events.completion import auto_finish_due, expected_read_minutes
from app.search.embedding import hash_embed
from app.works.gate import decide_access, preview_slice


@pytest.mark.parametrize(
    "mode, licensed, expected",
    [
        ("metadata_only", True, "none"),
        ("preview", False, "preview"),
        ("licensed", True, "full"),
        ("licensed", False, "none"),
        ("open", False, "full"),
        ("unknown", True, "none"),
    ],
)
def test_access_by_mode_and_license(mode, licensed, expected):
    assert decide_access(mode, licensed, has_body=True) == expected


def test_no_body_means_no_access():
    assert decide_access("open", True, has_body=False) == "none"


def test_preview_is_a_prefix_cut_at_a_sentence_end():
    text = "첫 문장이다. 둘째 문장이다. 셋째 문장은 조금 더 길게 이어진다. " * 20
    cut = preview_slice(text, max_chars=40, max_ratio=0.5)
    assert text.startswith(cut)
    assert len(cut) <= 40
    assert cut.endswith(".")


def test_preview_respects_ratio_for_short_texts():
    assert len(preview_slice("가" * 100, max_chars=400, max_ratio=0.1)) == 10


def test_auto_finish_needs_dwell_proportional_to_length():
    kw = dict(cpm=500, interval_sec=20)
    # 2,000자는 4분 = 신호 12번
    assert not auto_finish_due(11, 2000, **kw)
    assert auto_finish_due(12, 2000, **kw)
    assert not auto_finish_due(100, None, **kw)


def test_read_minutes_round_up():
    assert expected_read_minutes(2001, 500) == 5
    assert expected_read_minutes(None, 500) is None


def test_hash_embedding_is_stable_and_normalised():
    a = hash_embed("달밤의 메밀밭", 256)
    assert a == hash_embed("달밤의  메밀밭 ", 256)
    assert abs(sum(v * v for v in a) - 1.0) < 1e-9


def test_similar_texts_are_closer_than_unrelated_ones():
    def cos(x, y):
        return sum(p * q for p, q in zip(x, y))

    base = hash_embed("달밤의 메밀밭 길을 걷는 장돌뱅이", 256)
    near = hash_embed("메밀밭 길을 걷는 달밤", 256)
    far = hash_embed("인력거꾼의 운수 좋은 하루", 256)
    assert cos(base, near) > cos(base, far)
