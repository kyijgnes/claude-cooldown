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


@pytest.fixture(scope="module")
def base():
    r = tk.Tk()
    r.withdraw()
    yield r
    r.destroy()


@pytest.fixture(scope="module")
def pack_root(tmp_path_factory):
    return td.make(str(tmp_path_factory.mktemp("진짜 바") / "팩"))


def usage(no_five, model):
    now = datetime.now(timezone.utc)
    return Usage(five=Limit("5시간") if no_five else Limit("5시간", 100.0, now + timedelta(hours=4)),
                 week=Limit("주간", 100.0, now + timedelta(days=2)), scoped=[Limit(model, 100.0, None)], fetched_at=now)


@pytest.fixture
def bar(base, pack_root, monkeypatch, tmp_path):
    made = []

    def build(key, no_five=False, theme="dark", model="Fable", gap=(-420, -8)):
        set_palette(theme)
        monkeypatch.setattr(cp, "play_file", lambda: str(tmp_path / "차림.json"))
        monkeypatch.setattr(slim.cooldown_pack, "active", lambda: td.CHAR)
        monkeypatch.setattr(slim, "Buddy", type("시험 캐릭터", (Buddy,), {
            "__init__": lambda self, c, box, name: Buddy.__init__(self, c, box, name, root=pack_root)}))
        monkeypatch.setattr(Buddy, "start", lambda self: None)
        old = Buddy.open_play
        monkeypatch.setattr(Buddy, "open_play", lambda self, inline=True: old(self, inline=True))
        top = tk.Toplevel(base)
        top.withdraw()
        top.overrideredirect(True)
        skin = skins.make(key)
        skin.no_five = no_five
        u = usage(no_five, model)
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
        skin.clock = clock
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
                out.append((dx + x0 + 1, OY + y0, dx + x1 - 1, OY + y1, c.itemcget(i, "text")))
    for g in (skin.five, skin.week):
        if g is not None:
            out.append((OX + g.x, OY, OX + g.x + g.w, OY + skin.h, "막대"))
    return out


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
        c = f.things.closet
        for pane in [t.pane for t in f.things.things] + [c.shut_pane, c.open_pane]:
            if pane is None or pane.geo is None or pane.top.state() == "withdrawn":
                continue
            x, y, w, h = pane.geo
            assert OY <= y and y + h <= OY + skin.h
            for x0, _y0, x1, _y1, text in seen:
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
    f.things.closet.press_shut(0, 0)
    run(skin, 0.4)
    assert f.things.closet.at_open is not None


@pytest.mark.parametrize("key", ["slim", "mini"])
def test_full_taskbar_shows_nothing_outside(bar, key):
    """작업표시줄에 빈 자리가 없으면 바 안에 들어가는 것만 나오고, 옷장과 덤불은 안 나온다."""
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
    assert not f.things.closet_up()


BAR, BAND = (1100, 1032, 1560, 1080), (0, 1032, 1920, 1080)


@pytest.mark.parametrize("busy, got", [
    ([(0, 600), (1700, 1920)], (672, 1092)),                 # 바 왼쪽이 넓다: 바 쪽 끝에서 한도까지
    ([(0, 900), (1700, 1920)], (908, 1092)),                 # 아이콘이 늘면 그만큼 준다
    ([(0, 600), (900, 1100), (1800, 1920)], (1568, 1792)),   # 왼쪽에 다른 위젯이 붙었다: 오른쪽
    ([(0, 1060), (1580, 1920)], (1068, 1092)),               # 넓은 틈이 없으면 그중 넓은 것
    ([(0, 1100), (1560, 1920)], None),                       # 꽉 찼다
])
def test_free_side_of_the_taskbar(busy, got):
    side = taskroom.free_side(BAR, BAND, busy, 420)
    assert side == got
    if side:
        assert all(side[1] <= a or b <= side[0] for a, b in [*busy, (BAR[0], BAR[2])])
