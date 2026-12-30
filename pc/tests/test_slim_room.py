"""넓은 바(모델 이름이 길 때)와 좁은 바: 바 캐릭터와 번갈아 칸(모델별 글자·알림)이 서로 안 겹치고 글자가 안 잘린다.
5시간 한도가 없는 넓은 바는 주간 칸 오른쪽이 한도가 있을 때와 px 까지 같다.

캐릭터 그림은 바에 들어가는 가장 넓은 것과 좁은 것을 섞어, 움직임마다 자리를 잰다.
"""
import os
import random

import pytest

from test_motions import CHAR, _png, tkroot  # noqa: F401
from test_slim_quiet import Bar

from skins import slim

HEIGHTS = [40, 48, 60, 72]
# (글자, 굵게): 알림 칸에 뜨는 긴 문구들. 굵은 것은 오류
LONGEST = [(slim.MAX_NOTICE, False), ("윈도우 재시작 대기", False), (slim.MAX_ERROR, True),
           ("클로드 코드 로그인 필요", True), ("눌러서 클로드 코드 설치", True)]


@pytest.fixture
def packdir(tmp_path, monkeypatch):
    root = str(tmp_path)
    for motion in slim.cooldown_pack.MOTIONS:
        _png(os.path.join(root, CHAR, motion, "1.png"), (90, 120, 200, 255), size=(160, 40))
        _png(os.path.join(root, CHAR, motion, "2.png"), (200, 120, 90, 255), size=(20, 44))
    chosen = {"name": CHAR}
    monkeypatch.setattr(slim.cooldown_pack, "standing", lambda *a: chosen["name"] and (chosen["name"], root))
    real = slim.Buddy
    monkeypatch.setattr(slim, "Buddy", lambda c, box, name, root=root: real(c, box, name, root=root))
    monkeypatch.setattr(slim.Buddy, "room_for", real.room_for, raising=False)
    return chosen


def make(tkroot, monkeypatch, h=48, gone=True):  # noqa: F811
    monkeypatch.setattr(slim, "taskbar_height", lambda: h)
    monkeypatch.setattr(slim.SlimSkin, "no_five", gone, raising=False)
    return Bar(tkroot, "slim")


def slot_left(skin):
    return skin.c.coords(skin._slot_win)[0] - skin._slot_w


@pytest.mark.parametrize("name", [CHAR, None])
@pytest.mark.parametrize("h", HEIGHTS)
def test_longest_text_is_read_to_the_end(tkroot, packdir, monkeypatch, h, name):  # noqa: F811
    """칸보다 긴 알림·오류는 … 로 줄지 않고, 훑으면 첫 글자부터 끝 글자까지 칸 안을 지난다."""
    packdir["name"] = name
    skin = make(tkroot, monkeypatch, h).skin
    for text, bold in LONGEST:
        skin._slot, skin._slot_i = [(text, "#ffffff", bold)], 0
        skin._slot_seat()
        assert skin.slot.itemcget(skin.model, "text") == text
        font = skin.f_msg if bold else skin.f_small
        assert skin._slot_pan == max(0, font.measure(text) - skin.right_w)
        skin._slot_paint()
        assert skin._slot_pan == 0 or skin.slot.coords(skin.model)[0] == 0
        skin._slot_paint(dx=-skin._slot_pan)
        end = skin.slot.coords(skin.model)[0] + (font.measure(text) if skin._slot_pan else 0)
        assert end == skin.right_w
    assert slot_left(skin) > skin.week.x + skin.week.w
    assert skin.c.coords(skin._slot_win)[0] <= skin.width - slim.EDGE_R


def right_side(skin):
    """주간 칸부터 오른쪽의 모든 자리 (주간 칸 끝에서 잰 px)."""
    end = skin.week.x + skin.week.w
    ch = skin.claudi
    if skin.buddy_name:
        spot = (ch.x0 - end, ch.x1 - end, ch.y0, ch.y1, ch.home_x - end, ch.height, ch.max_w, ch._wide(), ch.fenced)
    else:
        spot = (ch.cx - end,)
    slot = skin.c.coords(skin._slot_win)
    dot = skin.status_spot()
    return {"주간 칸": skin.week.w, "폭": skin.width - end, "캐릭터": spot,
            "글자 칸": (skin.right_w, slot[0] - end, slot[1]), "점": (dot[0] - end, dot[1])}


@pytest.mark.parametrize("name", [CHAR, None])
@pytest.mark.parametrize("h", HEIGHTS)
@pytest.mark.parametrize("model", ["Fable", "Claude Opus"])
def test_no_five_right_side_is_the_same(tkroot, packdir, monkeypatch, h, name, model):  # noqa: F811
    """5시간 한도가 없는 바는 5시간 칸과 그 틈만 없다. 나머지는 한도가 있을 때와 똑같다 (12-21 사용자)."""
    packdir["name"] = name
    monkeypatch.setattr(slim.SlimSkin, "no_five", False, raising=False)
    full, usage = build(tkroot, monkeypatch, h=h, scoped=[(model, 21.0)])
    monkeypatch.setattr(slim.SlimSkin, "no_five", True, raising=False)
    gone, _ = build(tkroot, monkeypatch, h=h, scoped=[(model, 21.0)])
    for skin in (full, gone):                                # 값이 뜬 뒤에 잰다 (`불러오는 중` 은 칸이 잠깐 넓다)
        skin.show(usage, "03:07")
        skin._slot_cancel()
        skin._slot_commit()
    assert right_side(gone) == right_side(full)
    assert gone.week.x == full.five.x and full.width - gone.width == full.week.x - full.five.x


@pytest.mark.parametrize("name", [CHAR, None])
@pytest.mark.parametrize("model", ["Fable", "Claude Opus"])
def test_no_five_width_never_moves_with_percent(tkroot, packdir, monkeypatch, name, model):  # noqa: F811
    from cooldown_core import Limit, Usage
    packdir["name"] = name
    monkeypatch.setattr(slim.SlimSkin, "no_five", True, raising=False)
    skin, _ = build(tkroot, monkeypatch, scoped=[(model, 21.0)])
    for pct in (0.0, 9.0, 79.0, 80.0, 100.0):
        assert not skin.fit(Usage(Limit("5시간"), Limit("주간"), [Limit(model, pct, None)]))
        assert build(tkroot, monkeypatch, scoped=[(model, pct)])[0].width == skin.width
    if model == "Fable":                                     # 아직 값이 없을 때(불러오는 중)와도 같다
        assert build(tkroot, monkeypatch)[0].width == skin.width


@pytest.mark.parametrize("name", [CHAR, None])
@pytest.mark.parametrize("h", HEIGHTS)
def test_no_five_text_is_read_whole(tkroot, packdir, monkeypatch, h, name):  # noqa: F811
    """`Fable 21%` 도, 칸을 몇 px 넘치는 `Fable 100%`·`불러오는 중` 도 훑지 않고 한 번에 다 보인다. 바 폭은 그대로."""
    packdir["name"] = name
    monkeypatch.setattr(slim.SlimSkin, "no_five", True, raising=False)
    skin, usage = build(tkroot, monkeypatch, h=h, scoped=[("Fable", 21.0)])
    width = skin.width
    assert skin.slot.itemcget(skin.model, "text") == slim.LOADING
    whole(skin, slim.LOADING)
    for pct in (100.0, 21.0, 100.0):
        usage.scoped[0].pct = pct
        skin.show(usage, "03:07")
        skin._slot_cancel()
        skin._slot_commit()
        whole(skin, f"Fable {pct:.0f}%")
        assert skin._slot_w == skin.right_w or pct == 100.0   # 짧은 글자로 돌아오면 칸도 제 폭으로
        assert skin.word_left() >= slot_left(skin)
    assert skin.width == width
    skin._slot, skin._slot_i = [(slim.MAX_NOTICE, "#ffffff", False)], 0
    skin._slot_seat()                                        # 많이 넘치는 알림은 예전대로 제 폭에서 훑는다
    assert skin._slot_pan > slim.STRETCH and skin._slot_w == skin.right_w


def whole(skin, text):
    """글자가 줄지 않은 채 칸 안에 다 들어 있고, 칸은 바 안에 있으며 캐릭터 집 자리를 안 덮는다."""
    assert skin.slot.itemcget(skin.model, "text") == text
    assert skin._slot_pan == 0 and not skin._slot_moves()
    wide = skin.f_small.measure(text)
    assert skin.slot.coords(skin.model)[0] == skin._slot_w >= wide
    assert int(skin.slot.cget("width")) == skin._slot_w
    assert skin.c.coords(skin._slot_win)[0] <= skin.width - slim.EDGE_R
    if skin.buddy_name:
        assert slot_left(skin) > skin.claudi.home_x
    else:                                                    # 클로디 자리(MGAP)는 그대로 비어 있다
        assert slot_left(skin) >= skin.week.x + skin.week.w + slim.MGAP


@pytest.mark.parametrize("h, mood", [(40, "보통"), (48, "여유"), (48, "허둥"), (72, "보통")])
def test_character_never_reaches_text(tkroot, packdir, monkeypatch, h, mood):  # noqa: F811
    random.seed(h)
    monkeypatch.setattr(slim.SlimSkin, "no_five", True, raising=False)
    skin, _ = build(tkroot, monkeypatch, h=h, scoped=[("Claude Opus", 5.0)])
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
    b = build(tkroot, monkeypatch, scoped=[("Claude Opus", 5.0)])[0].claudi
    assert b.fenced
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


@pytest.mark.parametrize("name", [CHAR, None])
@pytest.mark.parametrize("h", HEIGHTS)
@pytest.mark.parametrize("gone", [False, True])
def test_narrow_bar_text_is_read_to_the_end(tkroot, packdir, monkeypatch, h, gone, name):  # noqa: F811
    """좁은 바의 알림·오류도 … 로 안 줄고 훑어서 끝까지 보인다. 글자 칸은 캐릭터 자리·상태 점과 안 겹친다."""
    packdir["name"] = name
    monkeypatch.setattr(slim.SlimSkin, "no_five", gone, raising=False)
    skin, _ = build(tkroot, monkeypatch, key="mini", h=h)
    x = skin.c.coords(skin._slot_win)[0]
    assert x + skin.right_w <= (skin.claudi.x0 if name else skin.width - slim.DOT_BOX)
    for text, bold in LONGEST:
        skin._slot, skin._slot_i = [(text, "#ffffff", bold)], 0
        skin._slot_seat()
        assert skin.slot.itemcget(skin.model, "text") == text
        wide = (skin.f_msg if bold else skin.f_small).measure(text)
        assert skin._slot_pan == max(0, wide - skin.right_w)
        skin._slot_paint()
        assert skin.slot.coords(skin.model)[0] == 0            # 첫 글자부터
        skin._slot_paint(dx=-skin._slot_pan)
        assert skin.slot.coords(skin.model)[0] + wide <= skin.right_w   # 끝 글자까지


@pytest.mark.parametrize("name", [CHAR, None])
@pytest.mark.parametrize("model", ["Fable", "Claude Opus", "Claude Sonnet 4.5"])
def test_narrow_bar_ignores_model_names(tkroot, packdir, monkeypatch, name, model):  # noqa: F811
    """좁은 바에는 모델별 칸이 없다: 이름이 아무리 길어도 폭이 그대로이고 숫자를 안 덮는다."""
    packdir["name"] = name
    for gone in (False, True):
        monkeypatch.setattr(slim.SlimSkin, "no_five", gone, raising=False)
        plain, _ = build(tkroot, monkeypatch, key="mini")
        skin, usage = build(tkroot, monkeypatch, key="mini", scoped=[(model, 100.0)])
        skin.show(usage, "03:07")
        skin._slot_cancel()
        skin._slot_commit()
        assert skin.width == plain.width and not skin.fit(usage)
        assert skin.slot.itemcget(skin.model, "text") == ""
        assert skin.c.itemcget(skin._slot_win, "state") == "hidden"
