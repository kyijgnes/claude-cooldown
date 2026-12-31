"""창 위에 앉힌 인형: 걸터앉았다가 엎드리고, 졸다 자고, 기지개를 켜고 내려온다. 앉은 데가 없어지면 떨어지고, 알릴 것이 있으면 깬다."""
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import buddy_trace as bt  # noqa: E402
import doll_pack as dp  # noqa: E402
from test_puppet import hand, packs, pose, tkroot  # noqa: E402,F401
from test_puppet_uncut import Gauge, tall_hand  # noqa: E402

import skins.fine as fine  # noqa: E402
from skins import wins  # noqa: E402


def sit(h):
    h.titles = bt.TITLE
    h.drag((lambda p: (-150 * p, -200 * p), 1.0))
    assert h.b.mode == "앉음"
    return h.b


def asleep(h):
    b = sit(h)
    h.run(72)
    assert pose(h) == "창잠" and b.fine.asleep
    return b


def poke(h):
    b = h.b
    x, y = b._carry.at
    b._pad_down(x, y - 15)
    h.run(.04)
    b._pad_up(x, y - 15)


def test_lies_down_dozes_sleeps_stretches_and_leaves(hand):
    h, b, seen = hand, sit(hand), []
    start = h.t
    while b.mode == "앉음" and h.t - start < 700:
        h.run(.2)
        if b.mode == "앉음" and (not seen or seen[-1][0] != pose(h)):
            seen.append((pose(h), h.t - start))
    assert [n for n, _ in seen][1:] == ["창엎드림", "창졸음", "창잠", "창기지개"]
    at = dict(seen)
    assert 2.5 < at["창엎드림"] < 4 and 60 < at["창졸음"] < 66 and 66 < at["창잠"] < 73 and 599 < at["창기지개"] < 602
    h.run(4)
    assert b.mode == "" and b._carry is None and b.fine.nap is None and not b.fine.pup.chin


def test_poke_wakes_then_next_poke_leaves(hand):
    h, b = hand, asleep(hand)
    poke(h)
    h.run(.1)
    assert pose(h) == "창깸" and b.mode == "앉음"
    h.run(2.5)
    assert pose(h) == "창엎드림" and b.mode == "앉음"
    poke(h)
    h.run(.2)
    assert b.mode == "던짐" and b._toss["drop"]


def test_left_alone_after_waking_sleeps_again(hand):
    asleep(hand)
    poke(hand)
    hand.run(75)
    assert pose(hand) == "창잠"


def test_can_be_picked_up_while_asleep(hand):
    h, b = hand, asleep(hand)
    x, y = b._carry.at
    h.down = True
    b._pad_down(x, y - 15)
    for i in range(20):
        b._pad_move(x + 5 * i, y - 15 - 4 * i)
        h.run(.04)
    assert b.mode == "끌림" and b.fine.nap is None and b.fine.pup.held and not b.fine.pup.chin


@pytest.mark.parametrize("how", ("움직임", "닫힘"))
def test_window_gone_startles_and_drops(hand, how):
    h, b = hand, asleep(hand)
    l, t, r, low = bt.TITLE[1]
    h.titles = None if how == "닫힘" else (1, (l + 30, t, r + 30, low))
    h.run(.3)
    assert b.mode == "던짐" and b.fine.pup._mien() == "놀람" and pose(h) == "공중"
    h.titles = None
    h.run(5)
    assert b.mode == "" and b._carry is None


def test_covered_window_does_not_leave_it_floating(hand):
    h, b = hand, asleep(hand)
    h.hidden = True
    h.run(.9)
    h.hidden = False        # 잠깐 스친 창으로는 안 떨어진다
    h.run(2)
    assert b.mode == "앉음"
    h.hidden = True
    h.run(2.5)
    assert b.mode in ("던짐", "날기")


def test_full_screen_puts_it_straight_back(hand):
    h, b = hand, asleep(hand)
    b.set_behind(True)
    h.run(.1)
    assert b._carry is None and b.mode == "" and b.x == b.home_x


def test_error_wakes_and_brings_it_home(hand):
    h, b = hand, asleep(hand)
    b.set_mood("오류")
    h.run(.1)
    assert pose(h) == "창깸"
    h.run(5)
    assert b.mode == "" and b._carry is None


def test_error_that_was_there_before_lets_it_rest(hand):
    hand.b.set_mood("오류")
    asleep(hand)


def test_freed_limit_wakes_and_is_shown_at_home(hand, monkeypatch):
    here, shown = [False], []
    monkeypatch.setattr(wins, "at_desk", lambda *_: here[0])
    h, b = hand, asleep(hand)
    b.freed(12 * 3600, lambda: shown.append(h.t))
    h.run(20)
    assert pose(h) == "창잠"        # 사람이 없으면 그대로 잔다
    here[0] = True
    h.run(3)
    assert pose(h) == "창깸" or b.mode in ("던짐", "날기")
    h.titles = None
    seen = set()
    for _ in range(200):
        h.run(.04)
        seen.add(pose(h))
    assert len(shown) == 1 and "한도풀림" in seen


def test_resting_draws_no_more_than_sitting_in_the_bar(hand, monkeypatch):
    h, n = hand, [0]
    draw = fine.cp.draw
    monkeypatch.setattr(fine.cp, "draw", lambda *a, **k: (n.__setitem__(0, n[0] + 1), draw(*a, **k))[1])
    h.run(5)
    n[0] = 0
    h.run(30)
    bar = n[0]
    sit(h)
    h.run(8)
    n[0] = 0
    h.run(30)
    lying = n[0]
    h.run(40)
    n[0] = 0
    h.run(30)
    assert lying <= bar * 1.2 and n[0] <= bar * .6


@pytest.mark.parametrize("high", (32, 48, 96))
@pytest.mark.parametrize("way", (1, -1))
def test_lying_is_not_cut(tkroot, packs, monkeypatch, high, way):
    h = tall_hand(tkroot, packs, dp.CHAR, monkeypatch.setattr, high)
    g = Gauge(h, monkeypatch.setattr)
    h.b._face(way)
    asleep(h)
    poke(h)
    h.run(3)
    h.b.fine.nap["끝"] = h.t
    h.b.fine.nap["다음"] = h.t
    h.run(1.8)
    assert {"창엎드림", "창졸음", "창잠", "창깸", "창기지개"} <= g.seen
    assert min(g.low) >= 1, list(zip(g.low, g.where))
