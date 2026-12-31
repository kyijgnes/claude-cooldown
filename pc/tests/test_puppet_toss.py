"""던져진 인형: 가는 쪽으로 기울고 돌며, 닿으면 눌렸다 튀고, 각과 자리가 안 끊기고, 끝에는 바로 선다."""
import math
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import buddy_trace as bt  # noqa: E402
import doll_pack as dp  # noqa: E402
from test_puppet import hand, packs, pose, tkroot  # noqa: E402,F401

import cooldown_puppet as cp  # noqa: E402

UP = [(0, -160 * min(1, i / 12)) for i in range(18)]
THROWS = {      # 틱마다 손이 있는 자리 (잡은 데서 px)
    "앞으로": UP + [(k * 75, -160 - k * 26) for k in range(1, 6)],
    "뒤로": UP + [(-k * 95, -160 - k * 20) for k in range(1, 6)],
    "위로": UP + [(k * 4, -160 - k * 62) for k in range(1, 6)],
    "낮게": UP + [(k * 46, -160 - k * 8) for k in range(1, 5)],
    "높은 데서": [(-120 * min(1, i / 25), -860 * min(1, i / 25)) for i in range(40)],
}


def middle(b):
    """몸 가운데의 화면 자리와 기운 각."""
    x, y, a = b.fine.pup.whole()
    s = b.fine.scale(b._k)
    return b._carry.at[0] + x * b.fine.sign() * s, b._carry.at[1] + y * s, a


def throw(h, way):
    """던지고 떠 있는 동안 틱마다 (가운데 x, y, 각, 상태, 눌린 틀의 세로, 가로)."""
    b, rows = h.b, []
    x, y = h.press()
    for dx, dy in THROWS[way]:
        b.drag(x + dx, y + dy)
        h.run(.04)
    rows.append((*middle(b), "손", 1, 1, 0.0))
    h.down = False
    b.put_down()
    for _ in range(200):
        h.run(.04)
        if b._carry is None:
            break
        p = b.fine.pup
        wide, _, tall = p._pressed() if p.fall is not None else (1, 0, 1)
        t = b._toss
        fast = math.hypot(t["vx"], t["vy"]) if t else 0.0
        rows.append((*middle(b), b.mode, tall, wide, fast))
    return rows


@pytest.fixture
def screen(monkeypatch):
    monkeypatch.setattr(bt, "SCREEN", (-9700.0, 0.0, -8080.0, 1048.0))


@pytest.mark.parametrize("way", THROWS)
def test_angle_and_place_never_jump(hand, screen, way):
    rows = throw(hand, way)
    s = hand.b.fine.scale()
    for i, (a, b) in enumerate(zip(rows, rows[1:])):
        turn = abs(cp.round_off(b[2] - a[2]))
        assert turn < 40, (i, a, b)
        far = math.hypot(b[0] - a[0], b[1] - a[1])
        if "날기" not in (a[3], b[3]):      # 제 발로 돌아가는 길은 빼고: 나는 빠르기에 몸이 눌리고 도는 만큼만 더 간다
            assert far < max(a[6], b[6]) * .045 + 70 * s, (i, far, a, b)
    hand.run(3)
    p = hand.b.fine.pup
    assert p.fall is None and not p.flying and abs(p.v["돌림"].v) < 1 and p.slip == (0.0, 0.0)


@pytest.mark.parametrize("way", ("앞으로", "뒤로", "위로", "높은 데서"))
def test_body_is_never_stiff_in_the_air(hand, screen, way):
    air = [r for r in throw(hand, way) if r[3] == "던짐"]
    assert max(abs(r[2]) for r in air) > 30
    still = most = 0
    for a, b in zip(air, air[1:]):
        still = still + 1 if abs(b[2]) < 3 and abs(b[2] - a[2]) < .3 and abs(b[4] - 1) < .02 else 0
        most = max(most, still)
    assert most <= 4


def test_squashes_on_the_floor_and_stretches_after(hand, screen):
    tall = [r[4] for r in throw(hand, "위로") if r[3] == "던짐"]
    low = min(range(len(tall)), key=tall.__getitem__)
    assert tall[low] < .92 and max(tall[low:low + 8]) > 1.03


def test_squashes_on_the_wall_and_turns_back(hand, screen):
    rows = [r for r in throw(hand, "뒤로") if r[3] == "던짐"]
    hit = next(i for i, (a, b) in enumerate(zip(rows, rows[1:])) if b[0] > a[0] + 1)
    assert min(r[5] for r in rows[hit - 1:hit + 5]) < .96
    assert (rows[hit + 3][2] - rows[hit][2]) * (rows[hit][2] - rows[hit - 2][2]) < 0


def test_hard_fall_lies_down_then_stands(hand, screen):
    h, b = hand, hand.b
    x, y = h.press()
    for dx, dy in THROWS["높은 데서"]:
        b.drag(x + dx, y + dy)
        h.run(.04)
    h.down = False
    b.put_down()
    seen = []
    for _ in range(120):
        h.run(.04)
        seen.append(pose(h))
    order = list(dict.fromkeys(seen))
    assert order.index("공중") < order.index("엎어짐") < order.index("일어남")
    assert 1.0 < seen.count("엎어짐") * .04 < 1.6


@pytest.mark.parametrize("wait", (3, 7, 12))
def test_caught_in_the_air_keeps_the_angle(hand, screen, wait):
    h, b = hand, hand.b
    x, y = h.press()
    for dx, dy in THROWS["위로"]:
        b.drag(x + dx, y + dy)
        h.run(.04)
    h.down = False
    b.put_down()
    h.run(.04 * wait)
    was = middle(b)
    h.down = True
    b._pad_down(was[0], was[1])
    b._pad_move(was[0] + 8, was[1])
    now = middle(b)
    assert abs(cp.round_off(now[2] - was[2])) < 1 and math.hypot(now[0] - was[0], now[1] - was[1]) < 12
    last = now[2]
    for i in range(60):
        b._pad_move(was[0] + 8, was[1])
        h.run(.04)
        a = middle(b)[2]
        assert abs(cp.round_off(a - last)) < 40, i
        last = a
    assert abs(cp.round_off(last)) < 12         # 손에서는 바로 매달린다


@pytest.mark.parametrize("way", (1, -1))
@pytest.mark.parametrize("speed", (300, 1600, 3200))
def test_whirl_never_sinks_below_the_feet(packs, way, speed):
    """도는 동안 어느 각에서도 몸의 맨 아래가 발 높이에 있다."""
    m = cp.load_model(os.path.join(packs, dp.CHAR, "세부"))
    p = cp.Puppet(m, 1)
    p.begin(cp.clean_pose({"몸": dp.HANG, "길이": 9, "줄": []}))
    p.due = 1.0
    p.launch(way * speed, -300)
    for i in range(40):
        p.due = max(.05, 1 - i * .04)
        p.tick(None, 1, (way * speed, -300 + i * 40))
        x, h = p._half()
        ends = [cp.at(p.frame(1), x, -h * .58), cp.at(p.frame(1), x, -h * 1.42)]
        assert max(e[1] for e in ends) < 6, (i, p.fall["각"], ends)
