"""캐릭터가 저절로 바 밖에 안 나가고, 물건·옷장·비 창이 화면에 안 남는다 (`skins/stage.py` · `things.py` · `buddy.py`).

준비물(`Rig`·`world`)은 `test_play_story` 것이다. 창은 전부 화면 밖 자리에 뜨고 시계는 가짜다."""
import os
import sys
import tkinter as tk

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.dirname(HERE), os.path.join(os.path.dirname(HERE), "windows"), HERE]

import cooldown_play as cp  # noqa: E402
from skins import carry  # noqa: E402
from skins import things as th  # noqa: E402
from skins.buddy import TICK_MS  # noqa: E402
from test_play_story import FLOOR, GAP, OX, OY, W, tkroot, world  # noqa: E402, F401


def windows(r):
    """지금 화면에 보이는 놀이 창들."""
    return [w for w in r.canvas.winfo_children() if isinstance(w, tk.Toplevel) and w.state() != "withdrawn"]


def quick(monkeypatch, **kw):
    """드문 일을 자주 일어나게 해 짧은 시험에서도 다 겪는다."""
    for k, v in kw.items():
        monkeypatch.setattr(cp.TUNE, k, v)


# ================================================================ 저절로는 바 밖에 안 나간다
@pytest.mark.parametrize("gap", [GAP, None, (OX - 60, OX - 8), (OX + W + 8, OX + W + 300)])
@pytest.mark.parametrize("mood", ["여유", "허둥"])
def test_never_leaves_by_itself(world, monkeypatch, gap, mood):  # noqa: F811
    """손을 안 대면 거닐기·옷장·비구름·알림·자리 바뀜이 무엇이든 캐릭터는 바 안에만 있다."""
    quick(monkeypatch, WARDROBE_GAP=30.0, THING_STAY=15.0)
    r = world(gap=gap)
    b, f = r.b, r.f
    b.set_mood(mood)
    seen, lines = set(), 0
    for i in range(900):
        r.run(1.0)
        seen |= set(f.things.names()) | ({"옷장"} if f.things.closet_up() else set())
        assert b._carry is None and not f.out, (i, b.mode, f.state)
        assert 0 <= b.x - b.w / 2 and b.x + b.w / 2 <= W
        if i % 97 == 50:
            f.put("구름" if i % 2 else "비구름", OX - 100)        # 놓아둔 구름
        if i % 131 == 60 and gap:
            r.gap = None if r.gap else gap                       # 아이콘이 늘었다 줄었다
        if i % 211 == 100:
            b.celebrate()
    assert len(seen) >= (2 if gap else 1), seen


def test_nothing_appears_by_itself(world):  # noqa: F811
    """가만히 두면 여섯 시간이 지나도 물건이 안 생긴다. 물건은 옷장 서랍에서 꺼낼 때만 나온다."""
    r = world()
    peeked = 0
    for _ in range(6 * 3600 * 2):
        r.clock.t += 0.5
        r.b.step()
        assert not r.f.things.things and not r.f.up
        peeked += r.f.closet_on
    assert peeked                       # 옷장은 그사이에도 내다본다


def test_room_moves_and_he_stays_in_it(world):  # noqa: F811
    """바 옆에서 노는 중에 아이콘이 늘어 자리가 좁아지면 그 안으로 들어온다. 체념해 있을 때도 그렇다."""
    r = world()
    r.go_out()
    for mode in ("놀이", "포기"):
        r.gap = (OX - 220, OX - 8)
        if mode == "포기":
            r.b.mode, r.b.until = "포기", r.clock.t + 30
        r.run(0.2)
        assert r.b._carry is not None, (mode, r.b.mode, r.role, r.f.up, r.f.hop, r.f.things.field, r.f.state)
        x, y, w, h = r.b._carry.geo
        assert r.gap[0] - 1 <= r.b._carry.at[0] - r.b.w / 2 and OY <= y and y + h <= FLOOR
        r.gap = (OX - 300, OX - 100)
        r.run(0.2)
        assert r.b._carry.at[0] + r.b.w / 2 <= r.gap[1] + 1
        r.gap = GAP


def test_no_room_while_sulking_brings_him_in(world):  # noqa: F811
    r = world()
    r.go_out()
    r.b.mode, r.b.until = "포기", r.clock.t + 30
    r.gap = None
    r.run(0.5)
    assert r.b._carry is None and r.b.mode == "포기"


@pytest.mark.parametrize("mode", ["앉음", "헉헉", "날기"])
def test_full_screen_brings_him_in(world, mode):  # noqa: F811
    """창 제목 줄에 앉거나 돌아오는 중이라도 전체 화면이 되면 그 위에 안 남는다."""
    r = world()
    r.titles = (7, (OX, OY - 300, OX + 300, OY - 200)) if mode == "앉음" else None
    r.grab()
    r.haul(OX + 100, OY - 300 if mode == "앉음" else OY - 120, sec=2.0)
    r.let()
    if mode == "헉헉":
        r.b._pant(r.clock.t)
    assert r.b.mode == mode and r.b._carry is not None
    r.b.set_behind(True)
    r.run(0.2)
    assert r.b._carry is None and r.b.mode == "" and not windows(r)


# ================================================================ 남는 창이 없다
def test_hidden_bar_takes_everything(world):  # noqa: F811
    """바가 안 보이게 되면(작업표시줄 숨김 등) 서 있던 물건과 옷장, 옅어지던 것까지 바로 거둔다."""
    r = world()
    r.put("사과")
    r.put("책", OX - 200)
    r.f.things.remove("책")
    r.run(0.2)
    r.f.open_closet()
    r.run(0.8)
    assert len(windows(r)) >= 2
    r.f.things._field = lambda: None        # 바가 안 보인다
    r.run(0.2)
    assert not windows(r) and not r.f.things.things


def test_broken_window_does_not_freeze_the_rest(world):  # noqa: F811
    """물건 창 하나가 깨져도 다른 물건은 제때 옅어져 사라진다."""
    r = world()
    r.put("사과")
    r.put("책", OX - 200)
    r.f.thing("사과").pane.top.destroy()
    r.f.things.remove("책")
    r.run(1.5)
    assert not r.f.things.things and not windows(r)


def test_rain_while_the_room_is_gone(world):  # noqa: F811
    """비가 오는 중에 바 옆 자리가 없어져도 틱이 안 끊긴다."""
    r = world()
    r.give("비구름")
    r.until(lambda: r.f.state.rain and r.f.up and r.f.hop is None, 20)
    r.gap = None
    r.run(30)
    assert r.b._carry is None and not windows(r)


def test_thing_made_while_resting_goes_too(world):  # noqa: F811
    r = world()
    r.b.set_behind(True)
    r.run(0.2)
    r.f.things.spawn("사과", r.f.play.items()["사과"].image, 26, OX - 100)
    r.f._show_closet()
    r.run(0.2)
    assert not windows(r)


def test_windows_without_an_owner_are_swept(world):  # noqa: F811
    """주인을 잃은 놀이 창은 곧 치우고, 남의 창(안내 말풍선 등)은 안 건드린다."""
    r = world()
    for make in (lambda: th.Pane(r.canvas, (None,) * 3), lambda: carry.Carry(r.canvas, 40, 40, (20, 40))):
        lost = make()
        if isinstance(lost, th.Pane):
            lost.put(OX, OY, 20, 20)
        else:
            lost.move(OX, OY + 40)
        other = tk.Toplevel(r.canvas)
        other.geometry(f"20x20+{OX}+{OY}")
        r.canvas.update_idletasks()
        r.run(2.0)
        assert not lost.top.winfo_exists() and other.winfo_exists()
        other.destroy()


def test_tick_goes_on_after_an_error(world, monkeypatch):  # noqa: F811
    """틱에서 예외가 나도 다음 틱이 이어지고, 놀이 창은 거둔다. 같은 예외는 한 번만 알린다."""
    r = world()
    r.put("사과")
    said, calls = [], []
    monkeypatch.setattr(r.canvas._root(), "report_callback_exception", lambda *a: said.append(a[1]), raising=False)

    def bad(*_):
        calls.append(1)
        raise RuntimeError("시험")

    monkeypatch.setattr(r.b, "step", bad)
    r.b._gen += 1
    r.canvas.after(1, lambda: r.b._tick(r.b._gen))
    end = tk.BooleanVar(r.canvas, False)
    r.canvas.after(TICK_MS * 8, lambda: end.set(True))
    r.canvas.wait_variable(end)
    r.b._gen += 1
    assert len(calls) >= 3 and len(said) == 1 and not windows(r)


def test_clothes_out_of_the_closet_do_not_stay(world):  # noqa: F811
    """꺼내다 만 옷이 임자 없이 남으면 스스로 돌아간다."""
    r = world()
    im = r.f.play.items()["사과"].image
    t = th.Thing(r.f.things, "외투", th.load(im, 26), OX - 100, FLOOR, source="옷장", grip=False)
    r.f.things.things.append(t)
    r.run(20)
    assert not r.f.things.things and not windows(r)
