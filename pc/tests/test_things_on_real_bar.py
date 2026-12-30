"""진짜 바(넓은 · 좁은 · 5시간 없는)에서 물건과 옷장이 숫자 · 막대 · 이름을 안 가리고 바의 높이를 안 넘는다.
바 옆 빈 자리를 고르는 셈(`taskroom.free_side`)도 여기서 본다."""
import os
import random
import sys
import tkinter as tk
from datetime import datetime, timedelta, timezone

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.dirname(HERE), os.path.join(os.path.dirname(HERE), "windows")]

import cooldown_env  # noqa: E402

cooldown_env.heal_self()

import cooldown_play as cp  # noqa: E402
import skins  # noqa: E402
import test_play_data as td  # noqa: E402
from cooldown_core import Limit, Usage  # noqa: E402
from skins import slim, taskroom  # noqa: E402
from skins.base import set_palette  # noqa: E402
from skins.buddy import Buddy  # noqa: E402

OX, OY, DT = -4400, -3000, 0.04
BAR, BAND = (1100, 1032, 1560, 1080), (0, 1032, 1920, 1080)


@pytest.fixture(scope="module")
def base():
    r = tk.Tk()
    r.withdraw()
    yield r
    r.destroy()


@pytest.fixture(scope="module")
def pack_root(tmp_path_factory):
    return td.make(str(tmp_path_factory.mktemp("진짜 바") / "팩"))


def usage(no_five, model, pct=100.0):
    now = datetime.now(timezone.utc)
    return Usage(five=Limit("5시간") if no_five else Limit("5시간", 100.0, now + timedelta(hours=4)),
                 week=Limit("주간", 100.0, now + timedelta(days=2)), scoped=[Limit(model, pct, None)], fetched_at=now)


@pytest.fixture
def bar(base, pack_root, monkeypatch, tmp_path):
    made = []

    def build(key, no_five=False, theme="dark", model="Fable", gap=(-420, -8), pct=100.0, words=True):
        set_palette(theme)
        monkeypatch.setattr(cp, "play_file", lambda: str(tmp_path / "차림.json"))
        monkeypatch.setattr(slim.cooldown_pack, "standing", lambda: (td.CHAR, pack_root))
        monkeypatch.setattr(slim, "Buddy", type("시험 캐릭터", (Buddy,), {
            "__init__": lambda self, c, box, name, root: Buddy.__init__(self, c, box, name, root=pack_root)}))
        monkeypatch.setattr(Buddy, "start", lambda self: None)
        old = Buddy.open_play
        monkeypatch.setattr(Buddy, "open_play", lambda self, inline=True: old(self, inline=True))
        top = tk.Toplevel(base)
        top.withdraw()
        top.overrideredirect(True)
        skin = skins.make(key)
        skin.no_five = no_five
        skin.scoped_every = skin.scoped_every if words else -1      # -1 = 모델 글자를 안 띄운다
        u = usage(no_five, model, pct)
        skin.fit(u)
        skin.build(top)
        skin.show(u, "03:07")
        top.geometry(f"{skin.width}x{skin.h}+{OX}+{OY}")
        top.deiconify()             # 화면 밖. 떠 있어야 글자 칸의 자리가 나온다
        top.update()
        b, f = skin.claudi, skin.claudi.fun
        clock = [1000.0]
        b.now = lambda: clock[0]
        b._last = b._touched = clock[0]
        b.pointer = lambda: (OX - 2000, OY - 2000)
        f.rng = random.Random(4)
        f.bar = lambda: ((OX, OY, OX + skin.width, OY + skin.h), (-5400, -3900, -3300, OY + skin.h))
        f.side = lambda _bar: gap and (OX + gap[0], OX + gap[1])
        f.things.pressed = lambda: True
        skin.clock, skin.home = clock, b.home_x
        made.append((f, top))
        return skin

    yield build
    for f, top in made:
        f.close()
        top.destroy()


def words(skin):
    """바에 적힌 글자와 막대의 네모 (화면). 캐릭터 그림은 뺀다."""
    out = []
    for c in (skin.c, *[w for w in skin.c.winfo_children() if isinstance(w, tk.Canvas)]):
        dx = OX + (c.winfo_x() if c is not skin.c else 0)
        for i in c.find_all():
            if c.type(i) == "text" and c.itemcget(i, "text").strip() and c.itemcget(i, "state") != "hidden":
                x0, y0, x1, y1 = c.bbox(i)
                x0, x1 = max(0, x0), min(c.winfo_width(), x1)       # 훑는 글자는 칸 밖이 안 보인다
                if x1 - x0 < 3:
                    continue
                out.append((dx + x0 + 1, OY + y0, dx + x1 - 1, OY + y1, c.itemcget(i, "text")))
    for g in (skin.five, skin.week):
        if g is not None:
            out.append((OX + g.x, OY, OX + g.x + g.w, OY + skin.h, "막대"))
    return out


def pump(skin):
    """글자 칸의 움직임은 진짜 시간으로 돈다."""
    top = skin.c.winfo_toplevel()
    for _ in range(40):
        top.after(20)
        top.update()
        run(skin, DT, check=False)


def run(skin, sec, check=True):
    b, f = skin.claudi, skin.claudi.fun
    for _ in range(round(sec / DT)):
        skin.clock[0] += DT
        b.step()
        b._draw()
        if not check:
            continue
        seen = words(skin)
        assert len(seen) >= 2
        left = b.word_left()
        assert left is None or any(abs(x0 - OX - left) < 6 for x0, *_ in seen), (left, seen)
        assert b.home_x == skin.home                        # 물건이 서도 제자리가 안 밀린다
        if b._carry is None and (b.keep or b.mode == "놀이"):
            half = b._img.width() / 2 if b._img is not None else b.w / 2
            assert b.x0 - 1 <= b.x - half
            for x0, _y0, x1, _y1, text in seen:             # 노는 캐릭터도 글자에 안 닿는다
                assert OX + b.x + half <= x0 + 1 or x1 <= OX + b.x - half + 1, (text, x0 - OX, b.x, half)
        c = f.things.closet
        if c.open_pane is not None and c.open_pane.top.state() != "withdrawn":      # 큰 장은 바 위로만 열린다
            assert c.open_pane.geo[1] + c.open_pane.geo[3] <= OY
        hid = c.dock.cover if c.dock is not None and c.dock.cover else (0, 0, 0, 0)
        for pane in [t.pane for t in f.things.things] + [c.shut_pane]:
            if pane is None or pane.geo is None or pane.top.state() == "withdrawn":
                continue
            x, y, w, h = pane.geo
            assert OY <= y and y + h <= OY + skin.h
            for x0, _y0, x1, _y1, text in seen:
                if pane is c.shut_pane and hid[0] - 1 <= x0 and x1 <= hid[2] + 1:   # 늘 떠 있는 모델 글자만 통째로 덮는다
                    assert x <= x0 + 1 and x1 <= x + w + 1 and "%" not in text[:4], text
                    continue
                assert x + w <= x0 or x1 <= x, (text, (x0, x1), (x, x + w))


@pytest.mark.parametrize("theme", ["dark", "light"])
@pytest.mark.parametrize("model", ["Fable", "Claude Opus Long"])
@pytest.mark.parametrize("no_five", [False, True])
@pytest.mark.parametrize("key", ["slim", "mini"])
def test_things_and_closet_leave_the_numbers_alone(bar, key, no_five, model, theme):
    skin = bar(key, no_five, theme, model)
    f = skin.claudi.fun
    for i, n in enumerate(("사과", "책", "덤불")):
        f.put(n, OX - 60 - i * 90, inside=True)
        run(skin, 0.8)
    assert f.things.names()
    f.things.close_all()
    f.open_closet()
    run(skin, 0.8)
    assert f.things.closet_up()
    assert OX + skin.claudi.x + skin.claudi.w / 2 <= f.things.closet.shut_pane.geo[0] + 1 or f.things.field.dock.kind != "안"
    f.things.closet.press_shut(0, 0)
    run(skin, 0.4)
    assert f.things.closet.at_open is not None


LONG = "Claude Opus Long Name"
BARS = [(k, n, m, p) for k in ("slim", "mini") for n in (False, True)
        for m, p in (("Fable", 7.0), ("Fable", 100.0), (LONG, 100.0))]


@pytest.mark.parametrize("key, no_five, model, pct", BARS)
def test_character_with_a_thing_never_touches_the_words(bar, key, no_five, model, pct):
    """바 안에서 받아 먹고 쥐고 놀 때도, 곁에 물건이 섰을 때도 글자와 안 겹치고 제자리를 지킨다."""
    skin = bar(key, no_five, model=model, pct=pct)
    b, f = skin.claudi, skin.claudi.fun
    for n in ("사과", "책"):
        assert f.put(n, OX - 100, inside=True)
        assert f.thing(n).zone == "바 옆"          # 글자가 있는 바 안에는 물건이 못 선다
        run(skin, 0.8)
        f.start(cp.Act(cp.GIVE, n, cp.IN_BAR, skin.clock[0]))       # 손에 쥐여 줬다
        run(skin, 6.0)
        f.things.close_all()
        run(skin, 6.0)
    assert not b.keep


def test_thing_stands_inside_only_without_words(bar):
    """모델 글자를 끈 넓은 바: 물건은 캐릭터 오른쪽에 서고, 알림이 뜨면 바 옆으로 비킨다."""
    skin = bar("slim", model="Fable", pct=7.0, words=False)
    b, f = skin.claudi, skin.claudi.fun
    pump(skin)                                      # 「불러오는 중」이 물러날 때까지
    run(skin, 0.2, check=False)
    assert b.word_left() is None and f.put("사과", OX - 100, inside=True)
    run(skin, 6.0)
    t = f.thing("사과")
    assert t.zone == "바 안" and b.keep > 0
    assert t.body.box[0] >= OX + b.home_x + b.height / 2 - 1
    for _ in range(40):                             # 거닐어도 물건 앞까지만
        run(skin, 0.5)
        if b._carry is None and f.things.names():
            assert OX + b.x + b.w / 2 <= t.body.box[0] + 1
    f.things.close_all()
    f.put("사과", OX - 100, inside=True)
    run(skin, 0.4)
    skin.notice("20:03 시작 실패")
    pump(skin)
    run(skin, 1.0)
    assert f.thing("사과").zone == "바 옆" and not b.keep


@pytest.mark.parametrize("key", ["slim", "mini"])
def test_full_taskbar_shows_nothing_outside(bar, key):
    """작업표시줄에 빈 자리가 없으면 바 안에 들어가는 것만 나온다. 옷장도 바 안에 설 수 있을 때만 나온다."""
    skin = bar(key, gap=None)
    f = skin.claudi.fun
    assert not f.put("덤불", OX - 100)
    for n in ("사과", "책"):
        f.put(n, OX - 100, inside=True)
    run(skin, 1.0)
    assert len(f.things.names()) <= 1
    f.things.close_all()
    f.open_closet()
    run(skin, 0.5)
    dock = f.things.field.dock
    assert f.things.closet_up() == (dock is not None) and (dock is None or dock.kind == "안")
    assert dock is not None or key != "slim"        # 넓은 바는 늘 나올 수 있다


@pytest.mark.parametrize("busy, got", [
    ([(1700, 1920)], (1564, 1696)),                 # 시계 앞까지 비었다
    ([(0, 1100), (1568, 1920)], None),              # 바로 옆이 시계다
    ([(1550, 1700)], None),                         # 바에 다른 것이 얹혀 있다
    ([(0, 600)], (1564, 1916)),
])
def test_gap_right_beside_the_bar(busy, got):
    assert taskroom.right_gap(BAR, BAND, busy) == got


@pytest.mark.parametrize("busy, got", [
    ([(0, 600), (1700, 1920)], (672, 1092)),                 # 바 왼쪽이 넓다: 바 쪽 끝에서 한도까지
    ([(0, 900), (1700, 1920)], (908, 1092)),                 # 아이콘이 늘면 그만큼 준다
    ([(0, 600), (900, 1100), (1800, 1920)], (1568, 1792)),   # 왼쪽에 다른 위젯이 붙었다: 오른쪽
    ([(0, 1060), (1580, 1920)], (1068, 1092)),               # 넓은 틈이 없으면 그중 넓은 것
    ([(0, 1100), (1560, 1920)], None),                       # 꽉 찼다
    # 아이콘이 가운데 정렬: 왼쪽 끝 날씨 · 가운데 아이콘들 · 오른쪽 시계
    ([(0, 160), (700, 744), (744, 788), (788, 832), (832, 1010), (1700, 1920)], (272, 692)),
    ([(0, 160), (500, 700), (700, 880), (1700, 1920)], (888, 1092)),
    # 아이콘이 많아 바 앞까지 찼다: 단추가 하나하나 붙어 있어도 틈으로 안 본다
    ([(i * 44, i * 44 + 44) for i in range(25)] + [(1564, 1920)], None),
    ([(i * 46, i * 46 + 44) for i in range(24)] + [(1564, 1920)], None),
])
def test_free_side_of_the_taskbar(busy, got):
    side = taskroom.free_side(BAR, BAND, busy, 420)
    assert side == got
    if side:
        assert all(side[1] <= a or b <= side[0] for a, b in [*busy, (BAR[0], BAR[2])])
