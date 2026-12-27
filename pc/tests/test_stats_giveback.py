"""주간 한도가 창 도중에 내려간 경우의 셈(`cooldown_stats.gains`). 자료는 전부 지어낸 값이다."""
from datetime import datetime, timedelta

import pytest

import test_motions  # noqa: F401  (경로 잡기)

import cooldown_stats as st  # noqa: E402

T0 = datetime(2026, 3, 2, 9, 0)
RESET = int((T0 + timedelta(days=7)).timestamp())


def rows(*items):
    """(분, 주간%) 또는 (분, 주간%, 초기화 시각)."""
    return [st.Sample(T0 + timedelta(minutes=i[0]), None, i[1], None, i[2] if len(i) > 2 else RESET)
            for i in items]


def used(*items):
    return [w.used for w in st.limit_weeks(rows(*items))]


def test_partial_drop_is_not_usage():
    """100% 를 쓰고 51% 로 내려간 뒤 다시 100% 까지: 100 + 49."""
    items = (0, 0), (1000, 100), (1004, 51), (1009, 51), (2000, 100)
    assert used(*items) == [149]
    rep = st.analyze(rows(*items), today=T0.date())
    assert rep.total == rep.week_now.used == sum(rep.hours) == 149


def test_partial_drop_twice():
    assert used((0, 0), (100, 80), (104, 40), (200, 90), (204, 30), (300, 35)) == [80 + 50 + 5]


@pytest.mark.parametrize("low", [0, 1, st.NEAR_ZERO])
def test_full_reset_in_same_window_still_counts(low):
    assert used((0, 0), (1000, 100), (1004, low), (2000, 60)) == [160]


def test_new_window_still_counts_from_zero():
    nxt = RESET + 7 * 86400
    assert used((0, 0), (1000, 100), (1004, 20, nxt), (2000, 60, nxt)) == [100, 60]


def test_missing_reset_time_still_counts_from_zero():
    assert sum(g.pp for g in st.gains(rows((0, 0), (1000, 80), (1004, 10, None), (1009, 12)))) == 92


def test_drop_across_long_gap_counts_from_zero():
    """기록이 끊긴 사이에 내려갔으면 0% 가 된 뒤 새로 쓴 것으로 본다."""
    gap = st.GAP_SEC // 60
    assert used((0, 0), (100, 60), (100 + gap, 20)) == [60]
    assert used((0, 0), (100, 60), (101 + gap, 20)) == [80]
