"""넓은 바(5시간 한도가 없거나 모델 이름이 길 때)와 좁은 바: 바 캐릭터와 번갈아 칸(모델별 글자·알림)이 서로 안 겹치고 글자가 안 잘린다.

캐릭터 그림은 바에 들어가는 가장 넓은 것과 좁은 것을 섞어, 움직임마다 자리를 잰다.
"""
import os
import random

import pytest

from test_motions import CHAR, _png, tkroot  # noqa: F401
from test_slim_quiet import Bar

from skins import slim

HEIGHTS = [40, 48, 60, 72]
LONGEST = [slim.MAX_SCOPED, slim.MAX_NOTICE, slim.MAX_ERROR]


@pytest.fixture
def packdir(tmp_path, monkeypatch):
    root = str(tmp_path)
    for motion in slim.cooldown_pack.MOTIONS:
        _png(os.path.join(root, CHAR, motion, "1.png"), (90, 120, 200, 255), size=(160, 40))
        _png(os.path.join(root, CHAR, motion, "2.png"), (200, 120, 90, 255), size=(20, 44))
    chosen = {"name": CHAR}
    monkeypatch.setattr(slim.cooldown_pack, "active", lambda *a: chosen["name"])
    real = slim.Buddy
    monkeypatch.setattr(slim, "Buddy", lambda c, box, name: real(c, box, name, root=root))
    monkeypatch.setattr(slim.Buddy, "room_for", real.room_for, raising=False)
    return chosen


def make(tkroot, monkeypatch, h=48, gone=True):  # noqa: F811
    monkeypatch.setattr(slim, "taskbar_height", lambda: h)
    monkeypatch.setattr(slim.SlimSkin, "no_five", gone, raising=False)
    return Bar(tkroot, "slim")


def slot_left(skin):
    return skin.c.coords(skin._slot_win)[0] - skin.right_w


@pytest.mark.parametrize("name", [CHAR, None])
@pytest.mark.parametrize("h", HEIGHTS)
def test_longest_text_fits(tkroot, packdir, monkeypatch, h, name):  # noqa: F811
    packdir["name"] = name
    skin = make(tkroot, monkeypatch, h).skin
    for text, bold in zip(LONGEST, (False, False, True)):
        skin._slot = [(text, "#ffffff", bold)]
        skin._slot_i = 0
        skin._slot_seat()
        assert skin._slot_pan == 0 and skin.slot.itemcget(skin.model, "text") == text
    assert slot_left(skin) > skin.week.x + skin.week.w
    assert skin.c.coords(skin._slot_win)[0] <= skin.width - slim.EDGE_R
    assert skin.width < slim.SlimSkin.width                # 그래도 5시간 칸이 있을 때보다 좁다


@pytest.mark.parametrize("h, mood", [(40, "보통"), (48, "여유"), (48, "허둥"), (72, "보통")])
def test_character_never_reaches_text(tkroot, packdir, monkeypatch, h, mood):  # noqa: F811
    random.seed(h)
    skin = make(tkroot, monkeypatch, h).skin
    b, left = skin.claudi, slot_left(skin)
    t = [1000.0]
    b.now = lambda: t[0]
    b._last, b.pointer = t[0], lambda: (9999, 9999)
    b.set_mood(mood)
    xs, wide, stuck = set(), 0, 0
    for i in range(2500):
        t[0] += 0.04
        if i % 300 == 100:
            b.react(b.x, h / 2)
            b.tap_up()
        elif i % 300 == 160:
            b.wheel(b.x, h / 2, 120)
        elif i % 600 == 250:
            b._faint("헤롱")
        elif i % 600 == 550:
            b.celebrate()
        b.step()
        assert b._carry is None
        assert b.x0 <= b.x - b.w / 2 + 0.5 and b.x + b.w / 2 <= b.x1 + 0.5 <= left, (b.motion, b.x, b.w)
        xs.add(round(b.x))
        wide = max(wide, b.w)
        stuck = stuck + 1 if b.target is not None and not b.busy else 0
        assert stuck < 400                                 # 못 닿을 곳으로 제자리걸음하지 않는다
    assert wide >= b.max_w - 1                             # 가장 넓은 그림도 나왔다
    if mood in ("보통", "허둥"):
        assert len(xs) > 5                                 # 좁은 그림일 때는 여전히 거닌다


def test_dropped_on_text_runs_home_without_jump(tkroot, packdir, monkeypatch):  # noqa: F811
    b = make(tkroot, monkeypatch).skin.claudi
    t = [1000.0]
    b.now = lambda: t[0]
    b._last, b.pointer = t[0], lambda: (9999, 9999)
    b.x = b.x1 + 60
    b._go_home()
    was = b.x
    for _ in range(100):
        t[0] += 0.04
        b.step()
        assert abs(b.x - was) < 25
        was = b.x
        if b.mode == "":
            break
    assert b.mode == "" and b.x == pytest.approx(b.home_x)


def test_normal_account_keeps_its_bar(tkroot, packdir, monkeypatch):  # noqa: F811
    skin = make(tkroot, monkeypatch, gone=False).skin
    b = skin.claudi
    assert (skin.width, skin.right_w, b.fenced) == (460, slim.MIN_SLOT, False)
    assert b.x1 == skin.width - slim.PAD_R and b._wide() == int(b.max_w * 1.7)


def build(tkroot, monkeypatch, key="slim", h=48, scoped=(), every=60):  # noqa: F811
    """앱처럼 값을 먼저 알려 주고(`fit`) 짓는다."""
    import tkinter as tk

    import skins
    from cooldown_core import Limit, Usage
    monkeypatch.setattr(slim, "taskbar_height", lambda: h)
    skin = skins.make(key)
    skin.scoped_every = every
    usage = Usage(Limit("5시간"), Limit("주간"), [Limit(n, p, None) for n, p in scoped])
    skin.fit(usage)
    skin.build(tk.Frame(tkroot))
    skin.claudi._gen = -1
    return skin, usage


def walk(b, h, n=2500):
    """거닐기·누르기·휠·기절·축하를 섞어 돌리며 그림이 차지한 가로 끝을 낸다."""
    random.seed(h)
    t = [1000.0]
    b.now = lambda: t[0]
    b._last, b.pointer = t[0], lambda: (9999, 9999)
    for i in range(n):
        t[0] += 0.04
        if i % 300 == 100:
            b.react(b.x, h / 2)
            b.tap_up()
        elif i % 300 == 160:
            b.wheel(b.x, h / 2, 120)
        elif i % 600 == 250:
            b._faint("헤롱")
        elif i % 600 == 550:
            b.celebrate()
        b.step()
        yield b.x - b.w / 2, b.x + b.w / 2


@pytest.mark.parametrize("name", [CHAR, None])
@pytest.mark.parametrize("h", HEIGHTS)
@pytest.mark.parametrize("model", ["Claude Opus", "Claude Sonnet 4.5"])
def test_long_model_gets_its_room(tkroot, packdir, monkeypatch, h, name, model):  # noqa: F811
    packdir["name"] = name
    skin, _ = build(tkroot, monkeypatch, h=h, scoped=[(model, 100.0)])
    skin._slot, skin._slot_i = [(f"{model} 100%", "#ffffff", False)], 0
    skin._slot_seat()
    assert skin._slot_pan == 0 and skin.slot.itemcget(skin.model, "text") == f"{model} 100%"
    week = skin.week.x + skin.week.w
    assert skin.c.coords(skin._slot_win)[0] <= skin.width - slim.EDGE_R
    if name:
        assert all(week <= a and z <= slot_left(skin) for a, z in walk(skin.claudi, h))
    else:
        assert slot_left(skin) - week == slim.MGAP           # 클로디 자리는 그대로


def test_short_model_keeps_the_bar(tkroot, packdir, monkeypatch):  # noqa: F811
    for scoped in ([], [("Fable", 7.0)], [("Fable", 99.0)]):
        skin, _ = build(tkroot, monkeypatch, scoped=scoped)
        assert (skin.width, skin.right_w, skin.claudi.fenced) == (460, slim.MIN_SLOT, False)
    skin, _ = build(tkroot, monkeypatch, scoped=[("Claude Opus", 50.0)], every=-1)
    assert skin.width == 460                                 # 글자를 안 띄우면 넓힐 까닭이 없다
    skin, _ = build(tkroot, monkeypatch, scoped=[("Claude Opus", 90.0)], every=-1)
    assert skin.width > 460                                  # 급한 한도는 늘 뜬다


def test_fit_asks_for_rebuild_only_when_width_changes(tkroot, packdir, monkeypatch):  # noqa: F811
    from cooldown_core import Limit, Usage
    skin, usage = build(tkroot, monkeypatch, scoped=[("Claude Opus", 9.0)])
    assert not skin.fit(usage) and not skin.fit(None)
    assert not skin.fit(Usage(Limit("5시간"), Limit("주간"), [Limit("Claude Opus", 100.0, None)]))   # 숫자만 바뀜
    assert skin.fit(Usage(Limit("5시간"), Limit("주간"), [Limit("Fable", 7.0, None)]))


@pytest.mark.parametrize("h", HEIGHTS)
@pytest.mark.parametrize("gone", [False, True])
def test_narrow_bar_character_never_covers_value(tkroot, packdir, monkeypatch, h, gone):  # noqa: F811
    monkeypatch.setattr(slim.SlimSkin, "no_five", gone, raising=False)
    skin, _ = build(tkroot, monkeypatch, key="mini", h=h)
    skin.week.set(100.0, "")
    right = skin.c.bbox(skin.week.value)[2]
    for a, z in walk(skin.claudi, h):
        assert right <= a and z <= skin.width - slim.DOT_BOX
