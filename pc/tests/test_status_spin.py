"""새로고침 링(상태 점 둘레 스피너)이 본체를 다시 지은 뒤에도 보이는지 (12-18 v0.70).

본체(`_build_body`)를 다시 지으면 새 프레임이 상태 캔버스보다 나중에 생겨 그 위에 쌓였다.
팩 다시 읽기·테마·디자인 바꾸기 뒤로 점도 링도 가려져 「눌러도 스피너가 안 돈다」가 됐다.
실제 App 메서드를 쓰되 트레이·조회 스레드 없이 가짜 스킨으로 돈다. 창은 띄우지 않는다(withdraw).
"""
import os
import sys
import types

HERE = os.path.dirname(os.path.abspath(__file__))
PC = os.path.dirname(HERE)
sys.path.insert(0, PC)
sys.path.insert(0, os.path.join(PC, "windows"))

import tkinter as tk  # noqa: E402

import pytest  # noqa: E402

from cooldown_app import App  # noqa: E402
from skins.base import set_palette  # noqa: E402


class FakeSkin:
    key = "slim"
    dockable = True

    def fit(self, usage):
        return False

    def build(self, parent):
        self.c = tk.Canvas(parent, width=200, height=30, bg="#f3f5f7")
        self.c.pack()

    def status_spot(self):
        return 190, 12, "#f3f5f7"


@pytest.fixture
def app():
    set_palette("light")
    a = App.__new__(App)
    a.state = {"dock": True, "skin": "slim", "widget_click": "refresh", "scoped_every": 0}
    a.root = tk.Tk()
    a.root.withdraw()
    a.skin = FakeSkin()
    a.body = None
    a._dino_board = None
    a.alive = True
    a.last_error = a.last_usage = None
    a.last_manual = 0.0
    a._away = types.SimpleNamespace(away=False)
    a.close_dino = lambda restore=True: None
    a.calls = []
    a.poller = types.SimpleNamespace(refresh_now=lambda: a.calls.append("refresh"))
    a._build_body()
    yield a
    a.alive = False
    a.root.destroy()


def on_top(a):
    """상태 캔버스가 형제 위젯 맨 위인가 (winfo_children 은 쌓인 순서, 마지막이 맨 위)."""
    return a.root.winfo_children()[-1] is a._status


def test_status_on_top_after_rebuild(app):
    assert on_top(app)
    app._build_body()   # 팩 다시 읽기·테마 바꾸기와 같은 길
    assert on_top(app), "다시 지은 본체가 상태 점·링을 덮는다"


def test_spin_lifts_even_if_covered(app):
    app._build_body()
    tk.Misc.lower(app._status)   # 무엇이 덮었든 누르면 다시 위로 올라와야 한다
    assert not on_top(app)
    app.refresh_now()
    assert on_top(app)
    assert app._spinning and app.calls == ["refresh"]


def test_spin_shows_again_on_quick_repeat(app):
    app.refresh_now()
    for _ in range(40):   # 한 바퀴(12칸 × 42ms) 끝날 때까지
        app.root.update()
        app.root.after(20)
    assert not app._spinning
    app.refresh_now()     # 15초 안 연타: 조회는 안 하고 링만 돈다
    assert app._spinning and app.calls == ["refresh"]
    items = app._status.find_all()
    assert len(items) == 3   # 배경 링 · 도는 조각 · 점


def test_spinning_not_stuck_on_unexpected_error(app):
    def boom(spin=None):
        raise ValueError("그리다 엉뚱한 오류")
    app._draw_status = boom
    app._spin_once()
    assert not app._spinning, "오류 뒤 `_spinning` 이 True 로 굳으면 다시는 안 돈다"
