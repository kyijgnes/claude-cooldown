"""떠 있는 인형이 창 가장자리에서 안 잘린다: 잡는 자리 · 손놀림 · 보는 쪽 · 크기마다 칠해진 픽셀과 창 네 변 사이를 잰다."""
import math
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import buddy_trace as bt  # noqa: E402
import doll_pack as dp  # noqa: E402
from test_puppet import packs, tkroot  # noqa: E402,F401

import cooldown_puppet as cp  # noqa: E402

SPOTS = "머리", "몸", "엉덩이", "꼬리"
PATHS = {       # 초 → 손이 옮겨 간 px
    "들고 있음": (lambda t: (0, -300 * min(1, t / .3)), 1.6),
    "좌우로 흔듦": (lambda t: (110 * math.sin(t * 19), -300 * min(1, t / .3)), 2.4),
    "천천히 크게": (lambda t: (170 * math.sin(t * 7.2), -300 * min(1, t / .3)), 2.4),
    "위아래로 흔듦": (lambda t: (0, -300 * min(1, t / .3) - 110 * math.sin(t * 13)), 2.0),
    "돌림": (lambda t: (140 * math.sin(t * 9), -300 * min(1, t / .3) - 140 * math.cos(t * 9)), 2.0),
    "바닥까지": (lambda t: (60 * min(1, t), -200 * math.sin(min(1, t) * math.pi)), 1.4),
}
ENDS = {"놓음": (0, 0), "앞으로 던짐": (70, -30), "뒤로 던짐": (-70, -30), "위로 던짐": (5, -90), "아래로 던짐": (10, 80)}      # 놓기 앞 틱마다 옮기는 px


class Gauge:
    """떠 있는 창에 그릴 때마다 칠해진 자리에서 창 네 변까지 남은 px (왼, 위, 오른, 아래)."""

    def __init__(self, h, monkeypatch):
        self.h, self.low, self.n, self.where, self.seen = h, [999] * 4, 0, [""] * 4, set()
        self.now, self.box, self.shot = "", None, None
        draw, paint = cp.draw, h.b._draw_carried

        def drawn(*a, **k):
            got = draw(*a, **k)
            self.box = got[0].size, got[0].getchannel("A").point(lambda v: 255 if v >= 110 else 0).getbbox(), got[0]
            return got

        def painted():
            paint()
            b = h.b
            if b._carry is None or not b.fine.doll or self.box is None:
                return
            (w, tall), (l, t, r, e), im = self.box
            if (w, tall) != (b._img.width(), b._img.height()):
                return
            x, y = b._carry.canvas.coords(bt.bd.TAG)
            x, y = x - w / 2, y - tall
            left = x + l, y + t, b._carry.w - x - r, b._carry.h - y - e
            pose = os.path.basename(b.clip.key)
            self.n += 1
            self.seen.add(pose)
            for i, v in enumerate(left):
                if v < self.low[i]:
                    self.low[i], self.where[i] = v, f"{self.now} · {pose}"
                    if v == min(self.low):
                        self.shot = im.copy(), x, y, b._carry.w, b._carry.h
        monkeypatch(cp, "draw", drawn)
        h.b._draw_carried = painted


def spot(h, name):
    """잡을 자리 (캔버스 px)."""
    b, p = h.b, h.b.fine.pup
    s, m, c = b.fine.scale(), p.frame(b.fine.sign()), p.cell()
    hip, head = c["엉덩이"], c["머리"]
    if name == "꼬리":
        part, i, m = next(q for q in p.plan(b.fine.sign()) if q[0] == "꼬리")
        at = cp.at(m, -.55 * (sum(p.m.tail_seg) or 150), 0)
    else:
        at = cp.at(m, *{"머리": head[:2], "몸": (0, (head[1] + hip[1]) / 2), "엉덩이": (0, hip[1] * .6)}[name])
    return b.x + at[0] * s, b.y1 + b.y + at[1] * s


def settle(h):
    """바로 앉을 때까지."""
    b = h.b
    h.down = False
    b._shake.reset()
    if b._carry is not None:
        b._land()
    b.mode, b.y, b.vy, b.x, b.target = "", 0.0, 0.0, b.home_x, None
    b.held = b.busy = False
    b._annoy.reset()
    b.fine.pup.sulk = 0.0
    b.fine.pup.held = b.fine.pup.flying = False
    b.fine.hand = None
    b._play("서기", 3.0)
    h.run(.5)


def play(h, g, way, name, path, end):
    b = h.b
    settle(h)
    b._face(way)
    h.run(.3)
    g.now = f"{name} · {path} · {end} · {'오른' if way > 0 else '왼'}쪽 · 높이 {b.height}"
    x, y = spot(h, name)
    h.down = True
    b.catch(x, y)
    b.react(x, y)
    fn, sec = PATHS[path]
    for i in range(round(sec / .04)):
        dx, dy = fn((i + 1) * .04)
        b.drag(x + dx, y + dy)
        h.run(.04)
    vx, vy = ENDS[end]
    for i in range(4 if vx or vy else 0):
        dx, dy = dx + vx, dy + vy
        b.drag(x + dx, y + dy)
        h.run(.04)
    h.down = False
    b.put_down()
    for _ in range(100):
        if b._carry is None:
            break
        h.run(.04)


def stretch(h, g, way, dx, dy, name="머리"):
    """꾹 눌러 끝까지 늘인 뒤 놓는다."""
    b = h.b
    settle(h)
    b._face(way)
    h.run(.3)
    g.now = f"늘임 ({dx}, {dy}) · {'오른' if way > 0 else '왼'}쪽 · 높이 {b.height}"
    x, y = spot(h, name)
    h.down = True
    b.catch(x, y)
    b.react(x, y)
    h.run(.34)
    b.hold(x, y)
    h.run(.3)
    for i in range(30):
        q = min(1, (i + 1) * .08)
        b.drag(x + dx * q, y + dy * q)
        h.run(.04)
    h.down = False
    b.put_down()
    h.run(3)


def sweep(h, g, paths=PATHS, ends=ENDS):
    for way in (1, -1):
        for name in SPOTS:
            for path in paths:
                play(h, g, way, name, path, "놓음")
            for end in ends:
                play(h, g, way, name, "들고 있음", end)
        for dx, dy in ((0, -60), (45, -45), (-45, -45), (70, -10), (-70, -10), (0, 24), (0, -160)):
            stretch(h, g, way, dx, dy)


def tall_hand(root, folder, name, patch, high):
    patch(bt, "H", high)
    patch(bt, "BOX", (300, 0, 450, high))
    return bt.Hand(root, folder, name, patch)


@pytest.mark.parametrize("high", (32, 48, 72, 96))
def test_never_touches_the_window_edge(tkroot, packs, monkeypatch, high):
    h = tall_hand(tkroot, packs, dp.CHAR, monkeypatch.setattr, high)
    g = Gauge(h, monkeypatch.setattr)
    few = high != 48
    sweep(h, g, *(({k: PATHS[k] for k in ("좌우로 흔듦", "돌림")}, ("위로 던짐",)) if few else ()))
    assert {"꼬리 잡힘", "들림", "공중"} <= g.seen and g.n > 500
    assert min(g.low) >= 1, list(zip(("왼", "위", "오른", "아래"), g.low, g.where))
