"""적정선에 마우스를 올리면 그 % 가 뜬다(12-27). 진짜 마우스는 안 움직이고 Tk 이벤트로 흉내 낸다."""
import tkinter as tk
from datetime import datetime, timedelta, timezone

import pytest

from test_motions import tkroot  # noqa: F401
from test_plan import app  # noqa: F401

import cooldown_app as m  # noqa: E402
import cooldown_main  # noqa: E402
import cooldown_pack  # noqa: E402
import cooldown_plan as cp  # noqa: E402
import skins  # noqa: E402
from cooldown_core import Limit, Usage, marks  # noqa: E402
from cooldown_stats import DAY_PP  # noqa: E402
from skins.base import HOVER_X, MARK_W, DueHover, P, mark_x, tip_spot  # noqa: E402


def usage(five_left=1.0, week_left=3.0, five=40.0):
    now = datetime.now(timezone.utc)
    return Usage(five=Limit("5시간", five, now + timedelta(hours=five_left)),
                 week=Limit("주간", 50.0, now + timedelta(days=week_left)), scoped=[], fetched_at=now)


def move(c, x, y, state=0):
    c.event_generate("<Motion>", x=int(x), y=int(y), state=state)


def tips(w):
    """떠 있는 값 창의 글자 전부."""
    out = []
    for c in w.winfo_children():
        if isinstance(c, tk.Toplevel):
            out += [x.cget("text") for x in c.winfo_children() if c.winfo_viewable()]
        else:
            out += tips(c)
    return out


@pytest.fixture
def top(tkroot, monkeypatch):  # noqa: F811
    monkeypatch.setattr(cooldown_pack, "standing", lambda: None)
    show = tk.Toplevel.deiconify
    monkeypatch.setattr(tk.Toplevel, "deiconify",  # 시험하는 동안 값 창이 화면에 번쩍이지 않게
                        lambda w: (w.attributes("-alpha", 0.01), show(w))[1])
    t = tk.Toplevel(tkroot)
    t.overrideredirect(True)
    t.attributes("-alpha", 0.01)
    t.geometry("+60+300")
    yield t
    t.destroy()


def ring_mark(g):
    """아크 링 그림에서 적정선 눈금(가장 밝은 색)이 차지한 네모 (캔버스 좌표)."""
    from PIL import ImageColor, ImageTk
    im, want = ImageTk.getimage(g.image).convert("RGB"), ImageColor.getrgb(P.title)
    hit = [(x, y) for x in range(im.width) for y in range(im.height)
           if max(abs(a - b) for a, b in zip(im.getpixel((x, y)), want)) < 40]
    cx, cy = g.c.coords(g.ring)
    xs, ys = [x + cx - im.width / 2 for x, _ in hit], [y + cy - im.height / 2 for _, y in hit]
    return min(xs), min(ys), max(xs), max(ys)


def bars(skin):
    """(캔버스, 눈금 가운데 x, y) 를 5시간·주간 차례로."""
    if skin.key == "card":
        return [(s.bar, s.bar.coords(s.bar.find_all()[-1])) for s in (skin.five, skin.week)]
    if skin.key == "table":
        return [(s.bar, s.bar.coords(s.bar.find_all()[-1])) for s in (skin.five, skin.week)]
    if skin.key == "arc":  # 눈금이 그림에 박혀 있어, 그린 그림에서 눈금 색을 찾아 자리를 잰다
        return [(skin.c, ring_mark(g)) for g in (skin.five, skin.week)]
    return [(skin.c, skin.c.coords(cell.mark)) for cell in (skin.five, skin.week)]


@pytest.mark.parametrize("key", ["slim", "mini", "card", "arc", "table"])
def test_widget_bars(top, key):
    skin = skins.make(key)
    skin.no_five = False
    skin.build(top)
    top.update()
    u = usage()
    skin.show(u, "03:07")
    top.update()
    want = [f"적정선 {marks(u).five:.0f}%", f"적정선 {marks(u).week_due:.0f}%"]
    assert want == ["적정선 80%", "적정선 57%"]
    for (c, (x0, y0, x1, y1)), text in zip(bars(skin), want):
        y = (y0 + y1) / 2
        for x in (x0, x0 - HOVER_X + 1, x1 + HOVER_X - 1):
            move(c, x, y)
            assert tips(top) == [text]
        move(c, x0 - HOVER_X - 3, y)
        assert tips(top) == []
        move(c, x0, y)
        assert tips(top) == [text]
        c.event_generate("<Leave>")
        assert tips(top) == []


@pytest.mark.parametrize("key", ["slim", "card", "arc", "table"])
def test_redraw_under_still_mouse(top, key):
    skin = skins.make(key)
    skin.no_five = False
    skin.build(top)
    top.update()
    skin.show(usage(), "03:07")
    c, (x0, y0, _x1, _y1) = bars(skin)[0]
    move(c, x0, y0 + 1)
    skin.show(usage(five_left=0.97), "03:08")  # 눈금이 1px 안팎으로 옮겨 갔다
    assert tips(top) == ["적정선 81%"]
    skin.show_error("연결 실패", True, "03:08")
    assert tips(top) == ["적정선 81%"]
    skin.show_error("눌러서 다시 연결", False, "03:08")  # 값이 없어지면 눈금도 값도 사라진다
    assert tips(top) == []


def test_press_drag_and_focus(top):
    hits = []
    top.bind("<Button-1>", lambda e: hits.append("누름"))
    top.bind("<B1-Motion>", lambda e: hits.append("끌기"))
    top.bind("<ButtonRelease-1>", lambda e: hits.append("뗌"))
    skin = skins.make("slim")
    skin.no_five = False
    skin.build(top)
    top.update()
    skin.show(usage(), "03:07")
    c, (x0, y0, _x1, _y1) = bars(skin)[1]
    focus = top.focus_get()
    import win32gui
    front = win32gui.GetForegroundWindow()
    move(c, x0, y0 + 1)
    top.update()
    if front:
        tip = next(w for w in c.winfo_children() if isinstance(w, tk.Toplevel))
        assert win32gui.GetForegroundWindow() != int(tip.wm_frame(), 16)
    assert top.focus_get() == focus
    c.event_generate("<ButtonPress-1>", x=int(x0), y=int(y0))
    assert tips(top) == []
    move(c, x0, y0 + 1, state=0x100)
    assert tips(top) == []
    c.event_generate("<ButtonRelease-1>", x=int(x0), y=int(y0), state=0x100)
    assert hits == ["누름", "끌기", "뗌"]
    move(c, x0, y0 + 1)
    assert len(tips(top)) == 1


def test_bar_tip_sits_outside_window(top):
    skin = skins.make("slim")
    skin.no_five = False
    skin.build(top)
    skin.show(usage(), "03:07")
    top.update()
    c, (x0, y0, _x1, _y1) = bars(skin)[0]
    move(c, x0, y0 + 1)
    top.update()
    tip = next(w for w in c.winfo_children() if isinstance(w, tk.Toplevel))
    assert tip.winfo_rooty() + tip.winfo_height() <= top.winfo_rooty()


def test_tip_spot_stays_on_screen():
    screen = (0, 0, 1920, 1080)
    assert tip_spot(900, 1040, 1080, 80, 20, screen) == (860, 1016)   # 작업표시줄 바: 위로
    assert tip_spot(900, 5, 45, 80, 20, screen) == (860, 49)          # 화면 맨 위: 아래로
    assert tip_spot(3, 500, 510, 80, 20, screen)[0] == 0
    assert tip_spot(1918, 500, 510, 80, 20, screen)[0] == 1840
    assert tip_spot(-1900, 500, 510, 80, 20, (-1920, 0, 0, 1080))[0] == -1920  # 왼쪽 모니터


def test_main_screen(app, top):  # noqa: F811
    u = app.last_usage = usage()
    cooldown_main.MainScreen(app, m)._tab_usage(top)
    top.update()

    def canvases(w):
        return [w] if isinstance(w, tk.Canvas) else [c for k in w.winfo_children() for c in canvases(k)]

    five, week = canvases(top)[:2]
    for c, due in ((five, marks(u).five), (week, marks(u).week_due)):
        move(c, mark_x(due, cooldown_main.INNER) + 1, 5)
        assert tips(top) == [f"적정선 {due:.0f}%"]
        c.event_generate("<Leave>")
        assert tips(top) == []


def lines(c):
    """가로 점선 (x0, x1, y) 를 왼쪽부터."""
    got = [c.coords(i) for i in c.find_all() if c.type(i) == "line" and c.itemcget(i, "fill") == P.title]
    return sorted((x0, x1, y) for x0, y, x1, _y in got)


def test_history_charts(top):
    today = datetime.now()
    days = [((today - timedelta(days=6 - i)).date(), 5.0) for i in range(7)]
    since = int(datetime.combine(days[4][0], datetime.min.time()).timestamp())
    plan = cp.Plan("울트라", "맥스", 2.0, since)
    cases = [(lambda: m.App._chart_days(top, days, 350), [DAY_PP]),
             (lambda: m.App._chart_days(top, days, 350, plan=plan), [DAY_PP, DAY_PP * 2]),
             (lambda: m.App._chart_weekdays(top, [5.0] * 7, 350, times=2.0), [DAY_PP * 2])]
    for draw, dues in cases:
        draw()
        top.update()
        c = top.winfo_children()[-1]
        assert len(lines(c)) == len(dues)
        for (x0, x1, y), due in zip(lines(c), dues):
            for x in (x0 + 2, x1 - 2):
                move(c, x, y + 2)
                assert tips(top) == [f"하루 적정선 {due:.0f}%"]
            move(c, x0 + 2, y + 12)
            assert tips(top) == []
        c.destroy()


def test_gone_with_canvas(top):
    c = tk.Canvas(top, width=100, height=20)
    c.pack()
    top.update()
    DueHover(c).mark("due", 50, 0, 20, 57.4)
    move(c, 50 + MARK_W, 5)
    assert tips(top) == ["적정선 57%"]
    c.destroy()
    assert tips(top) == []
