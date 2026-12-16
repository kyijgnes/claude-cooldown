"""
날거나 쉬거나 돌아오는 캐릭터를 다시 잡기 · 바닥에서 쉴 때 크기 (12-16).
사용자: 「던지거나 놓고 돌아갈 때도 다시 잡을 수 있게, 판정은 좀 넉넉하게 / 떨어졌을 때 쉬는 게 너무 커」

시계와 입력은 가짜다. 떠 있는 창에서 온 누름은 `_pad_down`·`_pad_move`·`_pad_up`(화면 좌표)으로,
바 창에서 온 누름은 앱이 하는 대로 `catch`·`react`·`drag`·`put_down`·`tap_up` 으로 준다.
"""
import pytest

from test_interact_one import (  # noqa: F401
    BASE, CHAR, base, calm_world, make, make_pack, run, spot, throw_right, tkroot, until_home)

from skins import buddy as bm  # noqa: E402
from skins import carry, wins  # noqa: E402
from skins.buddy import CARRY_K, GRAB_OUT, TICK_MS  # noqa: E402


def shown_h(b):
    """떠 있는 창에 실제로 그린 그림의 높이."""
    b._draw()
    cv = b._carry.canvas
    return int(cv.tk.call("image", "height", cv.itemcget(cv.find_withtag("buddy")[0], "image")))


def to_mode(tkroot, root, mode, monkeypatch):
    b, clock = make(tkroot, root)
    x, y = spot(b)
    if mode in ("던짐", "헉헉"):
        throw_right(b, clock, 26, up=300)
        run(b, clock, 0.3)
    elif mode == "앉음":
        rect = (400, -500, 1200, 100)
        monkeypatch.setattr(wins, "title_bar_at", lambda sx, sy: (9, rect))
        monkeypatch.setattr(wins, "rect_of", lambda h: rect)
        b.catch(x, y)
        b.drag(x, y - 400)
        b.put_down()
        run(b, clock, 0.3)
    else:
        b.catch(x, y)
        b.drag(x + 300, y - (2500 if mode == "꽈당" else 400))
        b.put_down()
        run(b, clock, 0.2)
    for _ in range(200):
        if b.mode == mode:
            break
        run(b, clock, TICK_MS / 1000)
    run(b, clock, 0.08)
    assert b.mode == mode and b._carry is not None
    return b, clock


MODES = ["던짐", "헉헉", "날기", "꽈당", "앉음"]


def center(b):
    w, h = b._out_size()
    return b._carry.at[0], b._carry.at[1] - h / 2


@pytest.mark.parametrize("mode", MODES)
def test_regrab_and_throw_again(tkroot, base, monkeypatch, mode):  # noqa: F811
    b, clock = to_mode(tkroot, base, mode, monkeypatch)
    sx, sy = center(b)
    b._pad_down(sx, sy)
    at = b._carry.at
    run(b, clock, 0.4)                                    # 눌러 두는 동안 손 밑에 멈춰 있다
    assert b._carry.at == pytest.approx(at) and b.mode == mode
    b._pad_move(sx + 2, sy)
    assert b.mode == mode                                 # 손 떨림은 끌기가 아니다
    b._pad_move(sx + 30, sy - 10)
    assert b.mode == "끌림" and b.motion == "끌림"
    assert b._carry.at == pytest.approx((at[0] + 30, at[1] - 10))
    assert b._toss is b._flight is b._perch is b._kapow is None
    for i in range(6):                                    # 다시 던진다
        clock.t += 0.02
        b._pad_move(sx + 30 + 40 * i, sy - 300)
    b._pad_up(sx + 230, sy - 300)
    assert b.mode == "던짐" and b.motion == "날아감" and b._toss["vx"] > 0
    until_home(b, clock, 20)
    assert b.mode == "" and b._carry is None and b.x == pytest.approx(b.home_x)


@pytest.mark.parametrize("mode", MODES)
def test_short_press_keeps_old_rule(tkroot, base, monkeypatch, mode):  # noqa: F811
    b, clock = to_mode(tkroot, base, mode, monkeypatch)
    motion = b.motion
    sx, sy = center(b)
    b._pad_down(sx, sy)
    run(b, clock, 0.2)
    b._pad_up(sx, sy)
    if mode == "앉음":
        assert b.mode == "던짐" and b._toss["drop"]       # 앉은 중이면 폴짝 내려온다
    else:
        assert b.mode == mode and b.motion == motion      # 하던 일을 잇는다
    assert not b._grabbed and not b._out_press
    until_home(b, clock, 20)
    assert b.mode == "" and b.x == pytest.approx(b.home_x)


@pytest.mark.parametrize("mode", MODES)
def test_grab_area_is_generous_but_small(tkroot, base, monkeypatch, mode):  # noqa: F811
    b, _ = to_mode(tkroot, base, mode, monkeypatch)
    w, h = b._out_size()
    x, y = b._carry.at
    left, top, right, bottom = b._out_rect()
    pad = GRAB_OUT[mode]
    assert left <= x - w / 2 - pad and right >= x + w / 2 + pad and top <= y - h - pad
    more = bm.GRAB_TRAIL if mode in ("던짐", "날기") else 0
    assert right - left <= w + 2 * pad + more + 1 and bottom - top <= h + 2 * pad + more + 1
    assert b._carry.pad_box == tuple(round(v) for v in b._out_rect())  # 실제 잡기 창도 같은 네모
    if mode == "앉음":
        assert bottom <= y                                # 앉은 창의 제목 줄은 안 가린다
    # 바 창이 위에 있을 때: 앱이 부르는 catch 도 같은 네모로 본다
    ox, oy = carry.screen_of(b.c, 0, 0)
    assert not b.catch(right + 5 - ox, y - oy)
    assert b.catch(left + 1 - ox, top + 1 - oy)
    b.react(left + 1 - ox, top + 1 - oy)
    assert b.absorbed()                                   # 캐릭터를 누른 것이라 메인 화면을 열지 않는다
    b.drag(left - 40 - ox, top - 40 - oy)
    assert b.mode == "끌림"
    assert abs(b._carry.at[0] - (left - 40)) <= w / 2 + 0.1  # 둘레를 눌렀어도 손이 몸 위에 온다
    assert -0.1 <= b._carry.at[1] - (top - 40) <= h + 0.1


def test_fast_flight_still_catches_where_it_was_seen(tkroot, base):  # noqa: F811
    """한 틱에 멀리 가도 방금 보이던 자리 쪽을 누르면 잡힌다."""
    b, clock = make(tkroot, base)
    throw_right(b, clock, 60, up=300)                     # 3000px/초
    run(b, clock, 0.3)
    was = center(b)
    run(b, clock, TICK_MS / 1000)
    now = center(b)
    assert now[0] - was[0] > 40
    left, top, right, bottom = b._out_rect()
    assert left <= now[0] - b._out_size()[0] / 2 - GRAB_OUT["던짐"] - 40


def test_grab_pad_only_while_grabbable(tkroot, base):  # noqa: F811
    b, clock = make(tkroot, base)
    x, y = spot(b)
    b.catch(x, y)
    b.drag(x + 200, y - 300)
    run(b, clock, 0.2)
    assert b._carry.pad_box is None                       # 끄는 동안은 없다
    b.put_down()
    run(b, clock, 0.08)
    assert b._carry.pad_box is not None
    c = b._carry
    until_home(b, clock)
    assert b._carry is None and not c.alive()             # 다 오면 떠 있는 창째 없어진다
    pad = c.pad
    assert pad is None or not int(tkroot.tk.call("winfo", "exists", str(pad)))


def test_late_drag_after_release_is_ignored(tkroot, base):  # noqa: F811
    b, clock = make(tkroot, base)
    throw_right(b, clock, 26)
    toss = dict(b._toss)
    b.drag(100, 0)                                        # 뗀 뒤에 늦게 온 끌기
    assert b.mode == "던짐" and b._toss["vx"] == toss["vx"]


def test_missed_release_does_not_freeze(tkroot, base, monkeypatch):  # noqa: F811
    b, clock = to_mode(tkroot, base, "날기", monkeypatch)
    b._pad_down(*center(b))
    monkeypatch.setattr(carry, "button_down", lambda: False)
    run(b, clock, 4.0)
    assert b.mode == "" and b._carry is None


def test_running_home_inside_bar_is_easier_to_catch(tkroot, base):  # noqa: F811
    b, clock = make(tkroot, base)
    edge = b.w / 2 + 8
    y = spot(b)[1]
    assert not b.catch(b.x + edge, y)                     # 서 있을 때는 예전 판정 그대로
    assert b.catch(b.x + b.w / 2 + 1, y)
    b.drag(b.x1 - 40, y)
    b.x = b.home_x
    b.drag(b.home_x + 45, y)
    b.put_down()
    run(b, clock, 0.2)
    assert b.mode == "복귀"
    px = b.x + edge
    assert b.catch(px, y)
    b.react(px, y)
    at = b.x
    run(b, clock, 0.3)
    assert b.x == pytest.approx(at)                       # 눌러 두는 동안 멈춘다
    b.drag(px + 20, y - 200)
    assert b.mode == "끌림" and b._carry is not None


# ------------------------------------------------------------------ 크기
def test_rest_and_return_are_bar_size_without_jumps(tkroot, tmp_path):  # noqa: F811
    root = make_pack(str(tmp_path), BASE + ("날아감", "헉헉"))
    b, clock = make(tkroot, root)
    throw_right(b, clock, 26, up=500)
    ks, rest = [], []

    def look():
        if b._carry is None:
            return
        ks.append(b._k)
        if b.mode == "헉헉":
            rest.append((b._k, shown_h(b)))
    run(b, clock, 8.0, look)
    assert max(ks) <= CARRY_K                             # 나는 동안 커지지 않는다
    step = bm.SIZE_RATE * TICK_MS / 1000 + 1e-6
    assert all(abs(p - q) <= step for p, q in zip(ks, ks[1:]))  # 툭 튀지 않는다
    assert rest[-1][0] == 1.0 and rest[-1][1] <= b.height  # 쉬는 동안은 바 안에 선 크기
    assert ks[-1] == 1.0                                  # 돌아오는 동안도
    assert all(k == 1.0 for k, _ in rest) and ks[8:] == [1.0] * len(ks[8:])  # 던진 뒤 0.3초 안에 1배


def test_flail_and_bonk_are_bar_size(tkroot, base, monkeypatch):  # noqa: F811
    b, clock = to_mode(tkroot, base, "꽈당", monkeypatch)
    assert b._k == 1.0 and shown_h(b) <= b.height


def test_held_is_bigger(tkroot, base):  # noqa: F811
    b, clock = make(tkroot, base)
    x, y = spot(b)
    b.catch(x, y)
    b.drag(x, y - 300)
    run(b, clock, 0.4)
    assert b._k == pytest.approx(CARRY_K) and shown_h(b) > b.height


# ------------------------------------------------------------------ 앉은 창에서 내려오기 (12-16: 과하게 튄다)
@pytest.mark.parametrize("how", ["누름", "오래 앉음", "창 닫힘", "창 움직임"])
@pytest.mark.parametrize("up", [200, 1500])
def test_soft_drop_from_window(tkroot, base, monkeypatch, how, up):  # noqa: F811
    rect = [400, -up, 1200, 100]
    live = {"rect": tuple(rect)}
    monkeypatch.setattr(wins, "title_bar_at", lambda sx, sy: (9, tuple(rect)))
    monkeypatch.setattr(wins, "rect_of", lambda h: live["rect"])
    b, clock = make(tkroot, base)
    x, y = spot(b)
    b.catch(x, y)
    b.drag(x, y - up)
    b.put_down()
    run(b, clock, 0.4)
    seated = shown_h(b)
    seat, floor = b._carry.at[1], carry.screen_of(b.c, 0, b.y1)[1]
    if how == "누름":
        b._pad_down(*center(b))
        b._pad_up(*center(b))
    elif how == "오래 앉음":
        b._perch["since"] -= bm.PERCH_SEC
    else:
        live["rect"] = None if how == "창 닫힘" else (450, -up, 1250, 100)
    ys, got, low, tall, home = [], [], [], [seated], []

    def look():
        if b._carry is None:
            home.append((b.mode, b.x))                      # 그 뒤로는 다시 거닐 수 있다
            return
        if not got or got[-1] != b.motion:
            got.append(b.motion)
        ys.append(b._carry.at[1])
        low.append(b._squashed())
        if b.motion in ("앉기", "날아감") and not low[-1]:
            tall.append(shown_h(b))
    run(b, clock, 8.0, look)
    lift = seat - min(ys)
    assert lift <= 12 and (lift >= 5 if how in ("누름", "오래 앉음") else lift <= 0.01)
    land = next(i for i, v in enumerate(ys) if v >= floor - 0.01)
    assert floor - min(ys[land:land + 8]) <= 6              # 되튀지 않는다
    assert max(q - p for p, q in zip(ys, ys[1:])) <= bm.DROP_MAX * TICK_MS / 1000 + 0.1
    assert max(low[:land] or [0]) == 0 and 0.05 < max(low) <= bm.SQUASH and low[-1] == 0  # 닿을 때만 살짝 눌린다
    assert got in (["앉기", "날아감", "뛰기"], ["날아감", "뛰기"])  # 앉은 채 떨어지지 않고, 닿으면 바로 걸음을 옮긴다
    assert len(set(tall)) == 1                              # 그림이 바뀌어도 발 자리(바닥 맞춤)와 키가 안 튄다
    assert home[0] == ("", pytest.approx(b.home_x))


def test_regrab_while_dropping(tkroot, base, monkeypatch):  # noqa: F811
    b, clock = to_mode(tkroot, base, "앉음", monkeypatch)
    b._hop_off()
    run(b, clock, 0.2)
    assert b.mode == "던짐" and b._carry.pad_box is not None
    sx, sy = center(b)
    b._pad_down(sx, sy)
    b._pad_move(sx + 20, sy - 20)
    assert b.mode == "끌림"


def test_hard_throw_still_bounces(tkroot, base):  # noqa: F811
    b, clock = make(tkroot, base)
    throw_right(b, clock, 26, up=500)
    n = []
    run(b, clock, 4.0, lambda: b._toss and n.append(b._toss["bounces"]))
    assert max(n) >= 1
