"""커서로 거는 놀이: 사냥 · 눈싸움 · 제 꼬리 쫓기, 그리고 한도 풀림. 일하는 커서에 저절로 나오지 않는다. 그림은 임시 캐릭터다."""
import math
import os
import random
import sys
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace as Bag

import pytest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import buddy_trace as bt  # noqa: E402
from test_puppet import hand, packs, pose, tkroot  # noqa: E402,F401
from test_puppet_play import cell  # noqa: E402

import cooldown_pack as pack  # noqa: E402
from cooldown_core import Limit, Usage  # noqa: E402
from skins import base, wins  # noqa: E402

FACE = {"기본": [["얼굴", [-70, -230, 90, -150]], ["머리", [-70, -330, 90, -230]], ["배", [-70, -150, 80, 20]]]}
AWAY = (-700, -500)


@pytest.fixture(autouse=True)
def desk(monkeypatch):
    """사람이 자리에 있나. 진짜 입력은 안 본다."""
    d = Bag(idle=0.0, locked=False)
    monkeypatch.setattr(base, "idle_seconds", lambda: d.idle)
    monkeypatch.setattr(wins, "locked", lambda: d.locked)
    monkeypatch.setattr(base.Skin, "_freed", None)
    return d


@pytest.fixture
def h(hand):
    b, hand.seen = hand.b, []
    b.fine.f.places = FACE
    play, chase = b.fine.play, b.fine._chase

    def noted(when, **k):
        ok = play(when, **k)
        hand.seen += [when] * ok
        return ok

    def chased():
        ok = chase()
        hand.seen += ["꼬리쫓기"] * ok
        return ok
    b.fine.play, b.fine._chase = noted, chased
    hand.run(1)
    return hand


def put(h, x, y):
    """커서를 바의 (x, y) 로."""
    c = h.b.c
    h.at = c.winfo_rootx() + round(x), c.winfo_rooty() + round(y)
    h.run(.04)


def go(h, a, z, sec):
    n = max(1, round(sec / .04))
    for i in range(1, n + 1):
        u = .5 - .5 * math.cos(math.pi * i / n)
        put(h, a[0] + (z[0] - a[0]) * u, a[1] + (z[1] - a[1]) * u)


def wiggle(h, wide=14, sec=.2, n=6, y=-14):
    x = h.b.x
    put(h, x - wide, y)
    for i in range(n):
        go(h, (x - wide if i % 2 == 0 else x + wide, y), (x + wide if i % 2 == 0 else x - wide, y), sec)


def on_face(h):
    return h.b.x, h.b.y1 - 190 * h.b.fine.scale()


def meet(h):
    """머리를 한 번 콕 누르고 삐짐이 풀릴 때까지."""
    h.tap(0, .8)
    put(h, *AWAY)
    h.run(4)
    h.b.fine.pup.sulk = 0.0


# ------------------------------------------------ 사냥
def test_wiggling_beside_it_starts_a_hunt(h):
    wiggle(h)
    assert h.seen == ["사냥"] and pose(h) == "사냥"
    h.at = AWAY
    h.run(1)
    assert pose(h) == "덮침"
    h.run(1.4)
    assert pose(h) == "서기" and h.b.mode == "" and not h.b.fine.playing


def test_hunt_faces_the_cursor_and_stays_in_the_bar(h):
    b = h.b
    for way in (1, -1):
        b._face(-way)
        x = b.x + way * 34
        for i in range(8):
            go(h, (x - 9, -10), (x + 9, -10), .16) if i % 2 else go(h, (x + 9, -10), (x - 9, -10), .16)
        assert h.seen and b.dir == way
        put(h, *AWAY)
        def shown():
            return b.x + b.fine.pup.side * b.fine.sign() * b.fine.scale()
        last = shown()
        for _ in range(80):
            h.run(.04)
            assert b.x0 <= shown() <= b.x1
            assert abs(shown() - last) < 6      # 놀이가 끝나며 제자리로 튀지 않는다
            last = shown()
        h.run(3)
        h.seen.clear()


def test_hunt_plays_out_with_the_cursor_still_near(h):
    wiggle(h)
    put(h, h.b.x + 30, -12)
    got = []
    for _ in range(50):
        h.run(.04)
        got.append(pose(h))
    assert "덮침" in got and h.seen == ["사냥"]


@pytest.mark.parametrize("how", ({"wide": 3}, {"sec": .7}, {"n": 3}, {"y": -90}), ids=("좁게", "느리게", "두 번만", "멀리서"))
def test_not_a_hunt(h, how):
    wiggle(h, **how)
    h.run(1)
    assert not h.seen


# ------------------------------------------------ 눈싸움
def test_stares_back_once_after_being_touched(h):
    meet(h)
    put(h, *on_face(h))
    h.run(2.1)
    assert h.seen == ["눈싸움"] and pose(h) == "눈싸움"
    h.run(400)      # 그대로 두고 간 커서에는 다시 안 한다
    assert h.seen == ["눈싸움"]


def test_stare_rests_three_minutes(h):
    for wait, n in ((5, 1), (170, 1), (20, 2)):
        put(h, *AWAY)
        h.run(wait)
        meet(h)
        put(h, *on_face(h))
        h.run(2.5)
        assert len(h.seen) == n


def test_rubbing_cuts_a_stare_short(h):
    meet(h)
    put(h, *on_face(h))
    h.run(2.2)
    assert pose(h) == "눈싸움"
    for i in range(24):
        put(h, h.b.x + (12 if i % 2 else -12), h.b.y1 - 24)
        h.run(.04)
    assert h.b.motion == "간지럼"


# ------------------------------------------------ 제 꼬리 쫓기
def test_chases_its_tail_when_the_circling_stops(h):
    b, home = h.b, h.b.x
    b._then_home = False
    for i in range(60):
        a = i * .28
        put(h, b.x + 34 * math.cos(a), b.y1 - 23 + 34 * math.sin(a))
    assert not h.seen
    put(h, *AWAY)
    h.run(1.4)
    assert h.seen == ["꼬리쫓기"] and b.mode == "공" and cell(h) == "공+0"
    assert abs(b.x - home) < .01        # 제자리에서 돈다
    h.run(1.6)
    assert b.mode == "" and b.fine.pup.ball is None
    h.run(3)
    assert h.seen == ["꼬리쫓기"] and pose(h) == "서기"


# ------------------------------------------------ 일하는 커서
def aim(h, rng, at, to):
    """겨냥해 간다: 조금 빗나가 닿은 뒤 고쳐 간다."""
    far = math.hypot(to[0] - at[0], to[1] - at[1])
    miss = to[0] + rng.gauss(0, far * .05), to[1] + rng.gauss(0, min(8, far * .03))
    go(h, at, miss, .1 + .11 * math.log2(1 + far / 12))
    go(h, miss, to, .16)


@pytest.mark.parametrize("seed", (1, 2, 3))
def test_working_cursor_starts_nothing(h, seed):
    """지나가기 · 바 곁 단추 잇달아 누르기 · 숫자 보기 · 위젯 위에 두고 읽기."""
    rng, at, b = random.Random(seed), AWAY, h.b
    for i in range(160):
        spots = [(rng.uniform(-600, 900), rng.uniform(8, 40)), (b.x + rng.choice((-1, 1)) * rng.uniform(25, 90), rng.uniform(-50, 40)),
                 (b.x + rng.uniform(-90, 90), rng.uniform(4, 44)), on_face(h), (rng.uniform(-800, 800), -400)]
        to = rng.choice(spots)
        aim(h, rng, at, to)
        h.run(rng.choice((.1, .4, 1.5, 5, 40 if i % 8 == 0 else 1)))
        at = to
    assert not h.seen


# ------------------------------------------------ 한도 풀림
T0 = datetime(2026, 12, 31, 1, 0, tzinfo=timezone.utc)


def use(at, five, week, five_end=300, week_end=60):
    """`at` 분에 받은 사용량. 끝나는 때도 분."""
    def when(m):
        return None if m is None else T0 + timedelta(minutes=m)
    return Usage(Limit("5시간", five, when(five_end)), Limit("주간", week, when(week_end)), fetched_at=when(at))


def feed(*rows):
    f = pack.Freed()
    return [f.feed(r) for r in rows]


def test_week_is_freed_once():
    jitter = 60 + 1 / 60
    assert feed(use(50, 20, 92), use(58, 21, 93, week_end=jitter), use(61, 22, 0, week_end=10140), use(62, 22, 0, week_end=10140),
                use(63, 22, 93), use(64, 22, 0, week_end=10140)) == [False, False, True, False, False, False]


def test_both_at_once_is_one():
    assert feed(use(59, 90, 92, five_end=60), use(61, 0, 0, five_end=None, week_end=10140)) == [False, True]


@pytest.mark.parametrize("rows", (
    [use(61, 0, 0, week_end=10140)],                                        # 켜자마자
    [use(50, 20, 92), use(60 + 721, 20, 0, week_end=10140)],                # PC 가 12시간 넘게 잠들어 있었다
    [use(10, 20, 92), use(12, 20, 0)],                                      # 값만 잠깐 튐
    [use(10, 20, 92), use(12, 20, 0, week_end=None), use(14, 20, 92)],
    [use(59, 20, 20), use(61, 20, 0, week_end=10140)],                      # 얼마 안 썼다
    [use(59, 20, None), use(61, 20, 0, week_end=10140)],
))
def test_not_freed(rows):
    assert not any(feed(*rows))


def test_freed_early_by_the_company():
    assert feed(use(10, 20, 92, week_end=3000), use(12, 20, 0, week_end=10140)) == [False, True]


def skin(ch):
    s = Bag(_char=lambda: ch, _freed=None)
    s.feel = lambda u: base.Skin.feel(s, u)
    return s


def test_dances_once_when_the_limit_is_freed(h):
    s = skin(h.b)
    s.feel(use(50, 20, 92))
    h.run(2)
    assert not h.seen
    for m in (61, 62, 70):
        s.feel(use(m, 20, 0, week_end=10140))
        h.run(5)
    assert h.seen == ["한도풀림"] and pose(h) == "서기" and h.b.motion != "축하"
    s = skin(h.b)       # 껐다 켰다
    s.feel(use(71, 20, 0, week_end=10140))
    h.run(5)
    assert h.seen == ["한도풀림"]


def leave(h, desk):
    """자리를 비운 사이 주간 한도가 풀렸다."""
    s = skin(h.b)
    s.feel(use(50, 20, 92))
    desk.idle = 400
    h.b.set_away(True)
    s.feel(use(61, 20, 0, week_end=10140))
    h.run(5)
    assert not h.seen
    return s


def back(h, desk):
    desk.idle = 0
    h.b.set_away(False)


@pytest.mark.parametrize("minutes, n", ((5, 1), (11, 1), (180, 1), (780, 0)))
def test_shows_once_when_you_come_back(h, desk, minutes, n):
    b, s = h.b, leave(h, desk)
    h.t += minutes * 60
    s.feel(use(61 + minutes, 20, 0, week_end=10140))
    h.run(3)
    assert not h.seen
    back(h, desk)
    hello = b.motion
    assert b.busy and hello in ("점프", "인사")
    until = b.until
    while h.t < until - .1:         # 반기는 동작을 끊지 않는다
        h.run(.04)
        assert not h.seen and b.motion == hello
    h.run(2)
    assert h.seen == ["한도풀림"] * n
    s.feel(use(70 + minutes, 20, 0, week_end=10140))
    h.run(60)
    s = skin(b)                     # 껐다 켰다
    s.feel(use(80 + minutes, 20, 0, week_end=10140))
    h.run(20)
    assert h.seen == ["한도풀림"] * n


def test_freed_many_times_is_shown_once(h, desk):
    s = leave(h, desk)
    s.feel(use(100, 90, 0, five_end=120, week_end=10140))
    s.feel(use(121, 0, 0, five_end=420, week_end=10140))
    back(h, desk)
    h.run(60)
    assert h.seen == ["한도풀림"]


def test_waits_for_the_lock_screen(h, desk):
    leave(h, desk)
    desk.locked = True
    back(h, desk)                   # 비밀번호를 치는 중
    h.run(60)
    assert not h.seen
    desk.locked = False
    h.run(4)
    assert h.seen == ["한도풀림"]


def test_waits_for_real_input_before_away(h, desk):
    s = skin(h.b)
    s.feel(use(50, 20, 92))
    desk.idle = 100                 # 자리비움이 되기 전에 풀렸다
    s.feel(use(61, 20, 0, week_end=10140))
    h.run(60)
    assert not h.seen
    desk.idle = 0
    h.run(6)
    assert h.seen == ["한도풀림"]


def test_pc_slept_through_the_reset(h):
    s = skin(h.b)
    s.feel(use(50, 20, 92))
    s.feel(use(240, 20, 0, week_end=10140))
    h.run(8)
    assert h.seen == ["한도풀림"]


def test_rebuilt_skin_still_owes_it(h, desk):
    s = leave(h, desk)
    h.b.fine.freed_till = 0         # 스킨을 다시 지어 캐릭터가 새것이다
    s.feel(use(90, 20, 0, week_end=10140))
    back(h, desk)
    h.run(8)
    assert h.seen == ["한도풀림"]


def test_lock_check_works_on_this_pc(monkeypatch):
    monkeypatch.undo()
    assert wins.locked() in (True, False)


def test_wakes_from_the_full_limit(h):
    s = skin(h.b)
    s.feel(use(50, 20, 100))
    h.run(3)
    assert h.b._mood == "잠"
    s.feel(use(61, 20, 0, week_end=10140))
    h.run(4)
    assert h.seen == ["한도풀림"]


def test_plain_character_still_cheers_as_before(tkroot, packs, monkeypatch):
    got = []
    s = skin(Bag(set_mood=lambda m: None, celebrate=lambda: got.append(1)))
    for five in (90, 10, 10, 90, 70, 20):
        s.feel(use(50, five, 40))
    assert got == [1, 1]
    s.feel(use(61, 20, 0, week_end=10140))      # 주간은 전처럼 안 본다
    assert got == [1, 1]
