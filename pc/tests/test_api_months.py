"""API 요금 리포트의 달 넘기기 (12월에 13월을 만들어 탭이 죽던 것)."""

import os
import sys
from datetime import date, datetime

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import cooldown_api as api  # noqa: E402
import cooldown_stats as stats  # noqa: E402


@pytest.mark.parametrize("d, back, want", [
    (date(2026, 12, 16), -1, date(2027, 1, 1)), (date(2026, 12, 31), 0, date(2026, 12, 1)),
    (date(2026, 12, 16), 12, date(2025, 12, 1)), (date(2027, 1, 31), 1, date(2026, 12, 1)),
    (date(2027, 1, 1), -1, date(2027, 2, 1)), (date(2027, 1, 5), 13, date(2025, 12, 1)),
    (date(2026, 11, 30), -1, date(2026, 12, 1)), (date(2026, 11, 30), -14, date(2028, 1, 1)),
])
def test_month_start(d, back, want):
    assert api._month_start(d, back) == want


@pytest.mark.parametrize("now, left", [(datetime(2026, 12, 16, 12), 15), (datetime(2026, 12, 31, 12), 0),
                                       (datetime(2027, 1, 1, 12), 30), (datetime(2027, 1, 31, 12), 0)])
def test_report_around_new_year(now, left):
    rep = api.analyze([{"_at": now, "usd": 2.0, "who": "a"}], now)
    assert rep.forecast == pytest.approx(2.0 + 2.0 * left) and rep.month_usd == 2.0
    months = [m for m, _ in rep.months]
    assert months[-1] == date(now.year, now.month, 1) and len(set(months)) == api.MONTHS


def test_stats_months_cross_new_year():
    for today in (date(2026, 12, 16), date(2027, 1, 2)):
        got = [k for k, *_ in stats.by_month([], 6, today)]
        assert not got or (sorted(set(got)) == got and got[-1] == date(today.year, today.month, 1))
