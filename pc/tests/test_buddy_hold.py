"""바 캐릭터 5초 꾹 누르기(12-18): 떨다가 펑 → 공룡 → 판 → 닫으면 캐릭터 → 또 누르면 또 열림.

캐릭터만 보는 시험과, 앱의 누름·끌기·뗌(`_press`·`_drag`·`_release`·`open_dino`·`close_dino`)을 진짜 코드로
이어 보는 시험이 있다. 창은 띄우지 않고(withdraw) 마우스도 쓰지 않는다.
"""
import os
import sys
import tkinter as tk
from types import SimpleNamespace

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
PC = os.path.dirname(HERE)
sys.path.insert(0, PC)
sys.path.insert(0, os.path.join(PC, "windows"))

import cooldown_app as app  # noqa: E402
from skins import buddy as bmod  # noqa: E402
from skins import carry  # noqa: E402
from skins.base import Skin  # noqa: E402
from test_char_interact import make_buddy, packdir, pressed, run, spot, tkroot  # noqa: E402,F401

APP_HOLD = app.HOLD_MS / 1000


def press(b, clock):
    """앱처럼: 누르고(`catch`·`react`) HOLD_MS 뒤 꾹 누름을 알린다."""
    x, y = spot(b)
    assert b.catch(x, y)
    b.react(x, y)
    run(b, clock, APP_HOLD)
    b.hold(x, y)
    return x, y


def image_x(b):
    b._draw()
    return b.c.coords(b._items[b.c])[0]


@pytest.fixture
def ready(tkroot, packdir, pressed):  # noqa: F811
    b, clock = make_buddy(tkroot, packdir)
    b.pointer = lambda: (-9999, -9999)
    opened = []
    b.on_morph = lambda: opened.append(clock.t)
    return b, clock, opened


def test_five_seconds_morphs_without_egg(ready):
    b, clock, opened = ready
    t0 = clock.t
    press(b, clock)
    run(b, clock, 2.0)
    assert b.motion == "눌림" and image_x(b) == b.x      # 아직은 안 떤다
    run(b, clock, t0 + bmod.MORPH_HOLD - bmod.MORPH_SHAKE_SEC - clock.t + 0.2)
    weak = abs(image_x(b) - b.x)
    run(b, clock, t0 + bmod.MORPH_HOLD - clock.t - 0.05)
    strong = abs(image_x(b) - b.x)
    assert 0 < weak < strong <= bmod.MORPH_SHAKE         # 점점 세게
    assert b._dino_at is None
    run(b, clock, 0.14)
    assert b._dino_at is not None and b._egg is None and not opened
    b._draw()
    b._draw_egg()
    assert b.c.itemcget(b._items[b.c], "state") == "hidden"
    assert b.c.find_withtag(bmod.EGG_TAG)
    run(b, clock, 1.5)
    assert len(opened) == 1 and opened[0] - t0 <= bmod.MORPH_HOLD + bmod.MORPH_OPEN + 0.2


def test_early_release_only_bounces(ready):
    b, clock, opened = ready
    press(b, clock)
    run(b, clock, bmod.MORPH_HOLD - APP_HOLD - 0.2)      # 떨던 중에 뗀다
    b.let_go()
    b.tap_up()
    assert b.motion == "눌림" and b.vy < 0 and not b.morph_press
    assert image_x(b) == b.x
    run(b, clock, 6.0)
    assert b._dino_at is None and not opened


def test_drag_cancels_morph(ready):
    b, clock, opened = ready
    x, y = press(b, clock)
    run(b, clock, 3.0)
    b.drag(x - 40, y)
    for _ in range(40):
        run(b, clock, 0.1)
        b.drag(x - 40, y)
    assert b.mode == "끌림" and b._dino_at is None and not opened
    b.put_down()
    run(b, clock, 6.0)
    assert not opened


def test_missed_release_does_not_open(ready, monkeypatch):
    b, clock, opened = ready
    press(b, clock)
    run(b, clock, 3.0)
    monkeypatch.setattr(carry, "button_down", lambda: False)
    run(b, clock, 4.0)
    assert b._dino_at is None and not opened and not b.held


def test_no_morph_without_board(ready):
    b, clock, _ = ready
    b.on_morph = None
    press(b, clock)
    run(b, clock, 6.0)
    assert b._dino_at is None and image_x(b) == b.x


# ------------------------------------------------------------------ 앱까지 이어서
class OneSkin(Skin):
    width, dockable = 460, False

    def __init__(self, b):
        self.claudi = b

    def react(self, x=None, y=None):
        self.claudi.react(x, y)

    def absorbed(self):
        return self.claudi.absorbed()

    def hold(self, x, y):
        self.claudi.hold(x, y)

    def let_go(self):
        self.claudi.let_go()


@pytest.fixture
def wired(ready, tkroot):  # noqa: F811
    b, clock, _ = ready
    b.to_local = lambda _w, x, y: (x, y)
    a = object.__new__(app.App)
    a.last_usage = None
    a.root = tk.Toplevel(tkroot)
    a.root.withdraw()
    a.body = tk.Frame(a.root)
    a.body.pack()
    a.skin = OneSkin(b)
    a.state = {"dock": False}
    a._dino_board = a._dino_frame = a._status = a._hold_job = None
    a._holding = a._dragging = a._char_drag = a._on_char = False
    a.last_error = None
    a.clicks = []
    a.main = SimpleNamespace(is_open=lambda: False, just_closed=lambda: False)
    a.refresh_now = lambda: a.clicks.append("새로고침")
    a.open_main = lambda: a.clicks.append("메인 화면")
    a._login_gone = a._notice_is_update = a._on_taskbar = lambda: False
    a._close_panels = a.show_window = a._sync_status = lambda: None
    b.on_morph = a.open_dino
    yield a, b, clock
    a.close_dino(restore=False)
    a.root.destroy()


def at(a, b, dx=0):
    x, y = spot(b)
    return SimpleNamespace(x_root=int(a.root.winfo_x() + x + dx), y_root=int(a.root.winfo_y() + y))


def hold_down(a, b, clock, seconds):
    a._press(at(a, b))
    a.root.after_cancel(a._hold_job)     # 진짜 시계 대신 가짜 시계로 HOLD_MS 를 센다
    run(b, clock, APP_HOLD)
    a._begin_hold(a._dx, a._dy)
    run(b, clock, seconds - APP_HOLD)


def test_release_after_morph_is_not_a_click_and_reopens(wired):
    a, b, clock = wired
    for _ in range(2):                   # 닫고 곧바로 다시 눌러도 또 열린다
        hold_down(a, b, clock, bmod.MORPH_HOLD + bmod.MORPH_OPEN + 0.2)
        assert a._dino_board is not None and not a._dragging
        g = a._dino_board.game
        a._release(at(a, b))
        assert a.clicks == [] and a._dino_board is not None
        assert g.state == "ready" and not g.jumping
        a.close_dino()
        assert a._dino_board is None and b._dino_at is None and b.motion == "점프"


def test_release_before_board_opens_is_not_a_click(wired):
    a, b, clock = wired
    hold_down(a, b, clock, bmod.MORPH_HOLD + 0.1)
    assert b._dino_at is not None and a._dino_board is None
    where = a.root.geometry()
    a._drag(at(a, b, 80))                # 공룡으로 선 사이 손이 밀려도 창이 안 따라간다
    a._release(at(a, b, 80))
    assert a.clicks == [] and a.root.geometry() == where
    run(b, clock, bmod.MORPH_OPEN + 0.1)
    assert a._dino_board is not None


def test_board_closed_while_still_holding(wired):
    a, b, clock = wired
    hold_down(a, b, clock, bmod.MORPH_HOLD + bmod.MORPH_OPEN + 0.2)
    a.close_dino()                       # 누른 채 Esc
    run(b, clock, 6.0)
    assert a._dino_board is None         # 그 손으로 또 열리지 않는다
    a._release(at(a, b))
    assert a.clicks == []


def test_short_press_still_clicks(wired):
    a, b, clock = wired
    hold_down(a, b, clock, 3.0)
    a._release(at(a, b))
    assert a.clicks == ["새로고침"] and a._dino_board is None   # 지금까지와 같다


# ------------------------------------------------------------------ 도트 클로디 (12-21)
@pytest.fixture
def dot(tkroot, monkeypatch):  # noqa: F811
    """앱에 이은 도트 클로디. 프레임은 `_animate` 를 손으로 돌린다."""
    from skins import claudi as cmod
    c = tk.Canvas(tkroot, width=120, height=48)
    b = cmod.Claudi(c, (0, 0, 120, 48))
    b.home(60)
    b.start()
    b._anim_gen += 1                     # 저절로 도는 루프는 은퇴
    monkeypatch.setattr(b.c, "after", lambda *_a: None)
    b.to_local = lambda _w, x, y: (x, y)
    a = object.__new__(app.App)
    a.last_usage = None
    a.root = tk.Toplevel(tkroot)
    a.root.withdraw()
    a.body = tk.Frame(a.root)
    a.body.pack()
    a.skin = OneSkin(b)
    a.state = {"dock": False}
    a._dino_board = a._dino_frame = a._status = a._hold_job = None
    a._holding = a._dragging = a._char_drag = a._on_char = False
    a.last_error = None
    a.clicks = []
    a.main = SimpleNamespace(is_open=lambda: False, just_closed=lambda: False)
    a.refresh_now = lambda: a.clicks.append("새로고침")
    a.open_main = lambda: a.clicks.append("메인 화면")
    a._login_gone = a._notice_is_update = a._on_taskbar = lambda: False
    a._close_panels = a.show_window = a._sync_status = lambda: None
    b.on_morph = a.open_dino
    yield a, b, cmod
    a.close_dino(restore=False)
    a.root.destroy()


def dot_at(a, dx=0):
    return SimpleNamespace(x_root=a.root.winfo_x() + 60 + dx, y_root=a.root.winfo_y() + 24)


def dot_press(a, b, until, limit=400):
    """누르고 `until()` 이 참이 될 때까지 프레임을 돌린다."""
    a._press(dot_at(a))
    a.root.after_cancel(a._hold_job)
    a._begin_hold(a._dx, a._dy)
    for _ in range(limit):
        if until():
            return
        b._animate(b.c, b._anim_gen)
    raise AssertionError("안 바뀌었다")


def test_dot_release_before_board_is_not_a_click(dot):
    a, b, cmod = dot
    dot_press(a, b, lambda: b._dino)
    assert a._dino_board is None
    where = a.root.geometry()
    a._drag(dot_at(a, 80))
    a._release(dot_at(a, 80))
    assert a.clicks == [] and a.root.geometry() == where and not a._dragging and not a._holding
    for _ in range(cmod.MORPH_OPEN + 1):
        b._animate(b.c, b._anim_gen)
    assert a._dino_board is not None     # 판은 그대로 열린다


def test_dot_release_after_board_is_not_a_click_and_next_one_is(dot):
    a, b, _ = dot
    for _ in range(2):
        dot_press(a, b, lambda: a._dino_board is not None)
        a._release(dot_at(a))
        assert a.clicks == [] and a._dino_board is not None
        a.close_dino()
        assert not b._dino
    a._press(dot_at(a))                  # 그다음 평소 누름
    a._release(dot_at(a))
    assert a.clicks == ["새로고침"]


def test_dot_board_closed_while_still_holding(dot):
    a, b, _ = dot
    dot_press(a, b, lambda: a._dino_board is not None)
    a.close_dino()
    a._release(dot_at(a))
    assert a.clicks == []


def test_dot_normal_presses_still_refresh(dot):
    a, b, _ = dot
    a._press(dot_at(a))
    a._release(dot_at(a))
    assert a.clicks == ["새로고침"]
    dot_press(a, b, lambda: b._press >= 0.9)      # 꾹 눌렀다가 변신 전에 뗌
    a._release(dot_at(a))
    assert a.clicks == ["새로고침"] * 2 and not b._dino
