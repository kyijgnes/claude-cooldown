"""물건 창과 옷장: 자리 셈 · 떨어짐과 던짐 · 옷장 오르내림 · 누름 판정(Tk 없음)과, 가짜 엔진으로 돌려 보는 끌기·던지기·옷 꺼내기,
그리고 캐릭터가 알아야 할 일이 제때 한 번씩 가는지.
창은 화면 밖(-4000)에 띄운다. 그림은 코드로 그린다."""

from __future__ import annotations

import ast
import os
import sys
import tkinter as tk

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
sys.path.insert(0, os.path.join(HERE, "..", "windows"))

from PIL import Image  # noqa: E402

from skins import things as th  # noqa: E402

BOX = (0, 0, 1920, 1080)
BAR = (1000, 1032, 1460, 1080)
FIELD = th.field_of(BAR, BOX, nook=(1368, 1406), yard=(580, 992))
DT = 0.04


def go(b, field=FIELD, n=200):
    """바닥에 설 때까지 걸린 초. 그동안 바 윗변보다 위로는 안 솟는다 (그 위에서 놓았으면 내려오기만 한다)."""
    top = min(b.box[1], field.top)
    for i in range(n):
        if th.step_body(b, DT, field.floor):
            return (i + 1) * DT
        assert b.box[1] >= top - 1
        top = min(field.top, max(top, b.box[1]))
    raise AssertionError("안 멎음")


# ---------------------------------------------------------------- 마당과 자리
def test_floor_and_ceiling_are_the_bar():
    assert (FIELD.floor, FIELD.top, FIELD.high) == (1080, 1032, 48)
    assert th.field_of((300, 0, 760, 48), BOX).floor == 48          # 화면 맨 위에 붙은 바
    f = th.field_of(BAR, BOX, nook=(1400, 1400), yard=None)          # 폭이 없는 자리는 없는 것
    assert f.nook is None and f.yard is None


def test_closet_end_is_kept_clear():
    dock = th.Dock(954, 992, None, th.SIDE)
    zone = th.beside(FIELD.yard, dock)
    assert zone == (580, 954 - th.CLOSET_GAP) and th.span(FIELD.yard, 30) == (595, 977)
    assert th.beside((1100, 1400), th.Dock(1100, 1138)) == (1138 + th.CLOSET_GAP, 1400)     # 옷장이 왼쪽 끝에
    assert th.beside(FIELD.yard, th.Dock(1464, 1502)) == th.beside(FIELD.yard, None) == FIELD.yard
    lo, hi = th.span(th.beside((0, 40), th.Dock(2, 40)), 30)
    assert lo == hi


def test_clear_x():
    assert th.clear_x(100, 20, 0, 200, []) == 100
    x = th.clear_x(100, 20, 0, 200, [(104, 20)])
    assert abs(x - 104) >= 20 and abs(x - 100) < 20
    assert th.clear_x(5, 20, 10, 12, [(10, 20)]) == 10  # 자리가 없으면 끝만 맞춘다


# ---------------------------------------------------------------- 몸
@pytest.mark.parametrize("vx,vy", [(0, 0), (-3000, -900), (4000, -2000), (900, 300), (-4000, 4000), (0, -4000)])
@pytest.mark.parametrize("y", [40, 700, 1070, 1200])  # 화면 위 · 가운데 · 바 안 · 바 아래
def test_lands_where_and_when_it_was_told(vx, vy, y):
    b = th.Body(800, y, 24, 26)
    sec = th.launch(b, FIELD, lambda x: th.clamp(x, 595, 977), vx, vy)
    land = b.land
    assert 595 <= land <= 977
    assert go(b) == pytest.approx(sec, abs=2 * DT)
    assert (b.x, b.y, b.vx, b.vy) == (land, 1080, 0, 0)


def test_plain_drop_is_straight_down():
    b = th.Body(1200, 700, 24, 26)
    th.launch(b, FIELD, lambda x: x)
    assert b.vx == 0
    go(b)
    assert b.x == 1200


def test_from_below_a_bar_at_screen_top_it_comes_up():
    top = th.field_of((300, 0, 760, 48), BOX)
    b = th.Body(500, 800, 24, 26)
    th.launch(b, top, lambda x: x)
    go(b, top)
    assert b.y == 48


def test_hand_speed():
    trail = [(0.0, 0, 0), (0.95, 0, 0), (1.0, 100, -50)]
    assert th.hand_speed(trail, 1.0) == pytest.approx((2000, -1000))
    assert th.hand_speed(trail, 2.0) == (0, 0)  # 멈췄다 놓음
    assert th.hand_speed([(1.0, 5, 5)], 1.0) == (0, 0)


# ---------------------------------------------------------------- 판정
def test_near_and_over_head():
    who = (1300, 986, 1340, 1032)
    assert th.touch((1335, 1000, 1360, 1030), who, th.NEAR)
    assert not th.touch((1200, 1000, 1225, 1030), who, th.NEAR)
    assert th.over_head((1310, 930, 1334, 956), who)
    assert not th.over_head((1310, 990, 1334, 1016), who)  # 몸에 겹침 = 준 것
    assert not th.over_head((1310, 800, 1334, 826), who)  # 너무 높음
    assert not th.over_head((1100, 930, 1124, 956), who)


def test_rack_and_pick():
    slots = th.rack([(0.8, 32)] * 7, 218, 150)
    assert len(slots) == 7
    for i, s in enumerate(slots):
        assert s[0] >= 0 and s[1] >= 0 and s[2] <= 218 and s[3] <= 150
        assert all(not th.touch(s, o) for o in slots[i + 1:])
        assert th.pick_slot(slots, (s[0] + s[2]) / 2, (s[1] + s[3]) / 2) == i
    assert th.pick_slot(slots, 1, 1) is None
    assert th.rack([(1.0, 32)], 218, 150, [(50, 90, 40)]) == [(30, 50, 70, 90)]
    assert th.rack([], 218, 150) == []


@pytest.mark.parametrize("right", [1500, 1910, 1920, 90])       # 바 옆 · 화면 오른쪽 끝 · 왼쪽 끝
@pytest.mark.parametrize("bar", [BAR, (300, 0, 760, 48), (1000, 100, 1460, 148), (0, 1070, 460, 1118)])
def test_big_closet_opens_above_the_bar_and_stays_on_screen(bar, right):
    f = th.field_of(bar, BOX if bar[3] <= 1080 else (0, 0, 1920, 1118))
    beside = th.open_box(th.Dock(right - 40, right), 184, 126, f)
    box = th.open_box(th.Dock(right - 40, right, None, "안", right + 2), 184, 126, f)      # 바 안에 선 장
    assert 0 <= box[0] and box[2] <= 1920 and 0 <= box[1] and box[3] <= f.box[3]
    assert box[3] <= bar[1] or box[1] >= bar[3]                 # 숫자를 안 가린다
    if bar[1] > 200:
        assert box[3] == bar[1] - th.CLOSET_UP                  # 바로 위
    assert box[0] == min(right + 2, 1920 - 184)                 # 바의 오른쪽 옆. 화면 끝이 가까우면 안 잘리는 데까지
    assert beside == (max(0, min(right - 40, 1920 - 184)), box[1], beside[0] + 184, box[3])     # 바 옆에 선 장은 그 자리


# ---------------------------------------------------------------- 옷장 오르내림
def run(st, now, sec, **kw):
    left = False
    for _ in range(round(sec / DT)):
        now += DT
        left |= st.step(now, DT, **kw)
    return now, left


def test_closet_rises_waits_and_leaves():
    st = th.ClosetState()
    st.show()
    st.press(0.0)
    assert not st.open  # 덜 올라왔다
    now, left = run(st, 0.0, 0.52)
    assert st.p == 1 and not left
    now, left = run(st, now, 7.2)
    assert st.on and not left
    now, left = run(st, now, 0.5)
    assert left and not st.on
    now, _ = run(st, now, 0.6)
    assert st.p == 0


def test_closet_peeks_and_comes_out_under_the_cursor():
    st = th.ClosetState()
    st.show(peek=True)
    seen, now = [], 0.0
    for _ in range(60):
        now, _ = run(st, now, DT)
        seen.append(th.ease(st.p, st.full))
    assert seen == sorted(seen) and seen[-1] == st.p == th.PEEK     # 반쯤에서 멎는다
    assert max(b - a for a, b in zip([0, *seen], seen)) < 0.08      # 부드럽게
    now, _ = run(st, now, 0.6, over=True)
    assert st.p == 1
    now, _ = run(st, now, 0.6)
    assert st.p == th.PEEK                                          # 커서가 떠나면 다시 반쯤
    st.press(now)
    assert st.open
    st.press(now)
    now, left = run(st, now, 2.0)
    assert left and st.p == 0


def test_open_closet_counts_from_last_press_and_waits_while_busy():
    st = th.ClosetState()
    st.show()
    now, _ = run(st, 0.0, 1.0)
    st.press(now)
    assert st.open
    now, left = run(st, now, 9.5)
    assert st.open and not left
    now, left = run(st, now, 20, busy=True)  # 옷을 들고 있는 동안
    assert st.open and not left
    now, left = run(st, now, 10.5)
    assert left and not st.open


# ---------------------------------------------------------------- 가짜 엔진
class Rig:
    """화면 밖 마당에서 틱을 손으로 넘긴다."""

    def __init__(self, root):
        self.canvas = tk.Canvas(root)
        self.at = [-4400, -3000]        # 바의 왼쪽 위. 아랫변은 -2952
        self.gap = (-420, -8)           # 바 옆 빈 자리 (바 왼쪽 끝에서)
        self.word = 40                  # 바 안 빈 자리의 폭
        self.dock = th.SIDE             # 닫힌 옷장이 서는 데: 바 옆 자리의 끝 · 옆(바 오른쪽) · 없음
        self.cover = None
        self.said, self.now = [], 0.0
        self.who = (-4640, -2998, -4600, -2952)
        self.reply = None
        self.t = th.Things(self.canvas, self.field, self.act)
        self.t.pressed = lambda: True

    def field(self):
        x, y = self.at
        w, dock = self.t.shut_width(48), None
        if self.dock == th.SIDE and self.gap and self.gap[1] - self.gap[0] >= 150:
            dock = th.Dock(x + self.gap[1] - w, x + self.gap[1], None, th.SIDE)
        elif self.dock == "옆":
            dock = th.Dock(x + 464, x + 464 + w, self.cover, "옆")
        return th.field_of((x, y, x + 460, y + 48), (-5000, -4000, -3000, -2900), (x + 368, x + 368 + self.word),
                           self.gap and (x + self.gap[0], x + self.gap[1]), dock)

    def act(self, a):
        self.said.append(a)
        if self.reply:
            self.reply(a)

    def run(self, sec):
        for _ in range(round(sec / DT)):
            self.now += DT
            self.t.tick(self.now, self.who)
            for t in self.t.things:         # 손에 들었거나 떨어지는 중이 아니면 바의 높이 안
                if t.mode in ("섬", "뜸", "쥠") and t.pane.top.state() != "withdrawn":
                    assert self.at[1] <= t.pane.geo[1] and t.pane.geo[1] + t.pane.geo[3] <= self.at[1] + 48, t.name

    def kinds(self):
        return [a.kind for a in self.said]

    def put(self, name="공", x=-4500):
        assert self.t.spawn(name, Image.new("RGBA", (30, 40), (200, 60, 60, 255)), 24, x)
        self.run(0.8)
        return self.t._get(name)

    def drag(self, thing, x, y, sec=0.4, wait=0.2):
        b = thing.body
        sx, sy = b.x, b.y - 8
        self.t._down(thing, sx, sy)
        n = max(1, round(sec / DT))
        for i in range(1, n + 1):
            self.now += DT
            self.t.tick(self.now, self.who)
            self.t._move(sx + (x - b.w * 0 - sx) * i / n, sy + (y - 8 - sy) * i / n)
        self.run(wait)

    def drop(self):
        self.t._up(0, 0)


@pytest.fixture(scope="module")
def tkroot():
    r = tk.Tk()
    r.withdraw()
    yield r
    r.destroy()


@pytest.fixture
def rig(tkroot):
    r = Rig(tkroot)
    yield r
    r.t.close_all()
    r.canvas.destroy()


def test_spawn_fades_in_and_says_once(rig):
    t = rig.put()
    assert t.pane.alpha == 1 and rig.kinds() == ["놓임"] and rig.said[0].item == "공"
    assert t.body.y == -2952


def test_inside_the_bar_first_then_beside_then_not_at_all(rig):
    pic = Image.new("RGBA", (30, 40), "red")
    assert rig.t.spawn("하나", pic, 24, -4500, inside=True) and rig.t._get("하나").zone == th.IN
    assert rig.t.spawn("둘", pic, 24, -4500, inside=True) and rig.t._get("둘").zone == th.SIDE
    assert rig.t.nook_left() == -4400 + 368 + 40 - 18         # 오른쪽 끝에 붙어 선다
    rig.t.close_all()
    rig.gap = None                          # 작업표시줄이 꽉 찼다
    assert rig.t.spawn("하나", pic, 24, -4500) and rig.t._get("하나").zone == th.IN
    assert not rig.t.spawn("둘", pic, 24, -4500) and rig.t.names() == ["하나"]
    rig.t.close_all()
    rig.t.outside = lambda name: name == "덤불"     # 캐릭터가 들어가 노는 것은 바 안에 못 선다
    assert not rig.t.spawn("덤불", pic, 24, -4500)
    assert not rig.t.spawn("큰 것", Image.new("RGBA", (90, 40), "red"), 40, -4500)      # 글자를 덮는 폭
    rig.t.outside = lambda _n: False
    assert rig.t.spawn("키 큰 것", Image.new("RGBA", (10, 80), "red"), 90, -4500)
    assert rig.t._get("키 큰 것").im.height == 48 - th.HEAD


def test_thing_leaves_when_its_place_is_taken(rig):
    t = rig.put()
    n = rig.put("나", -4030)
    assert (t.zone, n.zone) == (th.SIDE, th.IN)
    rig.word = 4                            # 글자가 길어져 바 안 자리가 없어졌다: 바 옆으로
    rig.run(1)
    assert n.zone == th.SIDE and not th.touch(n.body.box, t.body.box)
    rig.gap = None                          # 앱 아이콘이 늘었다: 거둔다
    rig.run(1.5)
    assert not rig.t.things


def test_thing_on_the_words_goes_aside_without_crossing(rig):
    """바 위 숫자에 내려놓은 물건은 그 자리에서 사라져 빈자리에 나타난다."""
    t = rig.put()
    rig.drag(t, -4300, -2960)
    rig.drop()
    seen = set()
    for _ in range(40):
        rig.run(DT)
        seen.add(round(t.body.x))
    assert len(seen) == 1 and t.mode == "섬" and rig.said[-1].kind == "놓임"


def test_cloud_hangs_from_the_top_of_the_bar(rig):
    t = rig.put("비구름")
    rig.t.float_at("비구름")
    assert t.mode == "뜸" and t.pane.geo[1] == -3000
    rig.drag(t, -4600, -3200)
    rig.drop()
    rig.run(2)
    assert t.mode == "뜸" and t.body.box[1] == -3000 and rig.said[-1].place == "공중"


def test_bad_picture_makes_no_window(rig):
    assert not rig.t.spawn("없음", "없는 파일.png", 24, -4300)
    assert not rig.t.things and not rig.canvas.winfo_children()


def test_only_two_live(rig):
    for i in range(4):
        rig.put(str(i), -4780 + i * 50)
    rig.run(1)
    assert rig.t.names() == ["2", "3"] and len(rig.canvas.winfo_children()) == 2


def test_give_by_drag_then_engine_removes(rig):
    t = rig.put()
    rig.reply = lambda a: a.kind == "줌" and rig.t.remove(a.item)
    rig.drag(t, -4620, -2962)
    rig.drop()
    assert rig.kinds()[-1] == "줌"
    rig.run(1)
    assert not rig.t.things


def test_give_with_no_answer_just_falls(rig):
    t = rig.put()
    rig.drag(t, -4620, -2972)
    rig.drop()
    rig.run(3)
    assert t.mode == "섬" and t.body.y == -2952


def test_click_is_give(rig):
    t = rig.put()
    rig.t._down(t, -4500, -2962)
    rig.t._move(-4498, -2961)  # 손 떨림
    rig.drop()
    assert (rig.said[-1].kind, rig.said[-1].place) == ("줌", "바닥")


def test_grab_is_told_at_once(rig):
    t = rig.put()
    rig.t._down(t, -4500, -2962)
    assert rig.kinds() == ["놓임"]
    rig.t._move(-4490, -2972)
    assert rig.kinds() == ["놓임", "잡음"]
    rig.t._move(-4480, -2982)
    assert rig.kinds() == ["놓임", "잡음"]


def test_throw_tells_where_to_run_then_that_it_landed(rig):
    t = rig.put()
    rig.drag(t, -4700, -3300, sec=0.12, wait=0)
    rig.drop()
    a = rig.said[-1]
    assert a.kind == "던져짐" and a.vx < -1000 and a.land_in > 0.2
    start = rig.now
    rig.run(3)
    b = rig.said[-1]
    assert (b.kind, b.thrown, b.x) == ("놓임", True, a.land_x)
    assert b.when - start == pytest.approx(a.land_in, abs=2 * DT)
    assert rig.kinds().count("놓임") == 2  # 처음 생길 때와 던져 멎을 때 한 번씩


def test_character_catches_a_throw(rig):
    """쫓아간 캐릭터가 나는 물건에 닿으면 받은 것. 한 번만 알린다."""
    t = rig.put()
    rig.drag(t, -4450, -3300, sec=0.12, wait=0)
    rig.drop()
    x = rig.said[-1].land_x
    rig.who = (x - 20, -2998, x + 20, -2952)
    rig.run(3)
    got = [a for a in rig.said if a.kind == "줌"]
    assert len(got) == 1 and got[0].thrown and got[0].x == pytest.approx(x, abs=60) and t.mode == "섬"


def test_throwing_away_from_the_character_is_not_a_catch(rig):
    t = rig.put()
    rig.drag(t, -4620, -2982, wait=0.3)
    x, y = t.body.x, t.body.y - 8
    for i in range(1, 4):  # 캐릭터 몸에서 왼쪽으로 휙
        rig.run(DT)
        rig.t._move(x - 60 * i, y - 40 * i)
    rig.drop()
    rig.run(3)
    assert "던져짐" in rig.kinds() and "줌" not in rig.kinds()


def test_over_head_once_per_hold(rig):
    t = rig.put()
    rig.drag(t, -4620, -3022, wait=2)
    assert rig.kinds().count("머리 위에 듦") == 1
    assert rig.t.held() == "공"
    rig.t._move(-4300, -3100)
    rig.run(0.2)
    rig.t._move(-4620, -3032)
    rig.run(1)
    assert rig.kinds().count("머리 위에 듦") == 2


def test_shake(rig):
    t = rig.put()
    rig.t._down(t, -4500, -2962)
    for i in range(80):
        rig.run(DT)
        rig.t._move(-4300 + (70 if i // 3 % 2 else -70), -3200)
    assert rig.kinds().count("흔듦") == 1


def test_thing_on_thing_then_stands_beside(rig):
    a, b = rig.put("공", -4550), rig.put("잎", -4450)
    rig.drag(a, b.body.x + 3, -2956)
    rig.drop()
    assert (rig.said[-1].kind, rig.said[-1].item, rig.said[-1].other) == ("물건끼리", "공", "잎")
    rig.run(3)
    assert a.mode == "섬" and not th.touch(a.body.box, b.body.box)


def test_other_windows_are_not_a_shelf(rig, monkeypatch):
    """다른 창 제목 줄에 놓아도 얹히지 않고 바 안까지 떨어진다."""
    monkeypatch.setattr(th.wins, "title_bar_at", lambda x, y: (7, (-4700, -3400, -4300, -3100)))
    t = rig.put()
    rig.drag(t, -4500, -3390)
    rig.drop()
    rig.run(2)
    assert t.mode == "섬" and t.body.y == -2952 and rig.said[-1].kind == "놓임"


def test_things_follow_the_bar(rig):
    t, side = rig.put(x=-4030), rig.put("나")
    rig.at = [-4350, -3100]
    rig.run(DT)
    assert (t.body.x, t.body.y) == (-4350 + 368 + 40 - 9, -3052)
    assert side.body.y == -3052


def test_lost_release_puts_it_down(rig):
    t = rig.put()
    rig.drag(t, -4500, -3200)
    rig.t.pressed = lambda: False
    rig.run(3)
    assert rig.t.hand is None and t.mode == "섬"


def test_swap_pin_hide_put_back(rig):
    t = rig.put()
    assert rig.t.swap("공", Image.new("RGBA", (10, 10), "red"), 30, "꽃")
    assert rig.t.names() == ["꽃"] and t.body.h == 30
    rig.t.pin("꽃", -4540, -2960)
    rig.run(0.5)
    assert (t.body.x, t.body.y) == (-4540, -2960)
    rig.t.pin("꽃", -4540, -3060)            # 손에 쥐어도 바 윗변을 안 넘는다
    assert t.body.box[1] == -3000
    rig.t._down(t, -4540, -2965)
    assert rig.t.hand is None  # 엔진이 쥔 것은 안 잡힌다
    rig.t.hide("꽃")
    assert t.pane.top.state() == "withdrawn"
    rig.t.put_back("꽃")
    rig.run(2)
    assert t.mode == "섬" and t.pane.top.state() == "normal"


def test_under(rig):
    rig.put()
    assert rig.t.under((-4520, -2998, -4480, -2952)) == "공"
    assert rig.t.under(rig.who) == ""


CLOTHES = [th.Outfit(n, Image.new("RGBA", (30, 40), c)) for n, c in (("가", "red"), ("나", "blue"), ("다", "green"))]


def open_closet(rig, worn=""):
    rig.t.wardrobe(True, CLOTHES, worn)
    rig.run(0.6)
    rig.t.closet.press_shut(0, 0)
    assert rig.t.closet.state.open


def slot(rig, i):
    c = rig.t.closet
    s = c.slots[i]
    return c.at_open[0] + (s[0] + s[2]) / 2, c.at_open[1] + (s[1] + s[3]) / 2


def test_closet_click_wears_and_takes_off(rig):
    open_closet(rig, worn="나")
    rig.t.closet.press_open(*slot(rig, 0))
    rig.t._up(0, 0)
    assert (rig.said[-1].kind, rig.said[-1].item, rig.said[-1].source) == ("줌", "가", "옷장")
    rig.t.closet.press_open(*slot(rig, 1))
    rig.t._move(0, 0)  # 입은 옷 자리는 끌 것이 없다
    rig.t._up(0, 0)
    assert (rig.said[-1].kind, rig.said[-1].item) == ("벗음", "나")


def test_closet_shuts_from_the_door_or_the_mark_and_leaves(rig):
    for spot in ("표시", "문"):
        open_closet(rig)
        c = rig.t.closet
        w, h = c.board().size
        x, y = (w - 8, 8) if spot == "표시" else (w - 4, h - 4)
        assert c.at(c.at_open[0] + x, c.at_open[1] + y) == ("닫기", 0)
        c.press_open(c.at_open[0] + x, c.at_open[1] + y)
        assert not c.state.open and c.shut_pane.top.state() == "normal"
        rig.run(0.5)
        assert c.state.on                       # 닫힌 장이 잠깐 보였다가
        rig.run(1.2)
        assert not c.state.on and c.state.p == 0 and rig.said[-1].kind == "옷장 들어감"


def test_shut_closet_stays_inside_the_bar_and_leaves_without_room(rig):
    rig.t.wardrobe(True, CLOTHES)
    for _ in range(20):
        rig.run(DT)
        g = rig.t.closet.shut_pane.geo
        assert g[1] == -3000 and g[3] == 48 and g[0] + g[2] == -4408      # 바 바로 옆에서 솟는다
    rig.gap = (-60, -8)
    rig.run(DT)
    assert not rig.t.closet_up() and rig.said[-1].kind == "옷장 들어감"
    assert rig.t.closet.shut_pane.top.state() == "withdrawn"


def test_big_closet_sits_right_above_and_shuts_when_left(rig):
    open_closet(rig)
    rig.run(DT)
    c, w = rig.t.closet, rig.t.closet.board().width
    g = c.open_pane.geo
    assert g[1] + g[3] == -3000 - th.CLOSET_UP and g[0] == -4408 - rig.t.shut_width(48) and g[2] == w
    assert c.shut_pane.top.state() == "withdrawn"
    rig.dock = ""                       # 펼친 동안 자리가 없어져도 고르던 것은 마저 고른다
    rig.run(1)
    assert c.state.open and c.open_pane.geo == g
    c.press_open(g[0] + w - 6, g[1] + 6)
    rig.run(DT)
    assert not c.state.on and c.open_pane.top.state() == "withdrawn"


def test_shut_closet_covers_the_word_only_while_it_is_out(rig):
    rig.dock, rig.cover = "옆", (-3990, -2980, -3940, -2960)
    rig.t.wardrobe(True, CLOTHES)
    rig.run(1)
    c = rig.t.closet
    g, k = c.shut_pane.geo, c.shut_pane.canvas
    assert k.itemcget(c.panel, "state") == "normal" and g[1] == -3000 and g[3] == 48
    assert [round(v + g[i % 2]) for i, v in enumerate(k.coords(c.panel))][1::2] == [-2980, -2960]
    c.press_shut(0, 0)
    rig.run(DT)
    assert c.shut_pane.top.state() == "withdrawn"


def test_shut_closet_opens_again_if_pressed_soon(rig):
    open_closet(rig)
    c = rig.t.closet
    c.press_open(c.at_open[0] + c.board().width - 6, c.at_open[1] + 6)
    rig.run(0.4)
    c.press_shut(0, 0)
    rig.run(3)
    assert c.state.open


def test_looking_around_keeps_the_closet_open(rig):
    from types import SimpleNamespace as NS
    open_closet(rig)
    c = rig.t.closet
    for _ in range(4):
        rig.run(8)
        c.on_hover(NS(x_root=c.at_open[0] + 40, y_root=c.at_open[1] + 30))
    assert c.state.open
    rig.run(10.5)
    assert not c.state.on


def drawer_closet(rig, tmp_path, stock):
    """서랍 있는 옷장: 100×80 장, 아래 14px 가 서랍, 칸 셋."""
    path = str(tmp_path / "서랍.png")
    Image.new("RGBA", (100, 80), "#aa7755").save(path)
    rig.t.closet_art(Image.new("RGBA", (30, 40), "#aa7755"), Image.new("RGBA", (100, 80), "#cc9977"), 44, 80,
                     {"그림": path, "누르는 곳": (10, 66, 80, 14), "칸": ((20, 74, 16), (50, 74, 16), (80, 74, 16))},
                     stock)
    rig.t.wardrobe(True, CLOTHES[:1])
    rig.run(0.6)
    rig.t.closet.press_shut(0, 0)
    return rig.t.closet


def drawer(c):
    return c.at_open[0] + 13, c.at_open[1] + 78


def good(c, i):
    s = c.goods[i][2]
    return c.at_open[0] + (s[0] + s[2]) / 2, c.at_open[1] + (s[1] + s[3]) / 2


def goods(*names):
    return [th.Outfit(n, Image.new("RGBA", (20, 20), "red"), 24) for n in names]


def test_drawer_pulls_out_things_and_shuts(rig, tmp_path):
    c = drawer_closet(rig, tmp_path, lambda: [o for o in goods("공", "꽃") if rig.t._get(o.name) is None])
    assert c.at(c.at_open[0] + 50, c.at_open[1] + 72) == ("서랍", 0) and not c.goods
    c.press_open(c.at_open[0] + 50, c.at_open[1] + 72)
    assert c.pulled and [o.name for o, *_ in c.goods] == ["공", "꽃"]
    a, b = (g[2] for g in c.goods)
    assert a[2] < b[0] and a[0] >= 0 and b[2] <= 100 and a[3] - a[1] > 16         # 칸이 남으면 띄엄띄엄 더 크게
    x, y = good(c, 0)
    assert c.at(x, y) == ("물건", 0)
    c.press_open(x, y)                             # 집어 끌어낸다
    rig.t._move(x - 60, y + 20)
    assert rig.t.held() == "공" and rig.t._get("공").source == "" and rig.t._get("공").im.height == 24
    assert rig.said[-1].kind == "잡음" and [o.name for o, *_ in c.goods] == ["꽃"]
    rig.run(0.3)
    rig.t._up(0, 0)
    rig.run(1.5)
    assert rig.t._get("공").mode == "섬"
    c.press_open(*good(c, 0))                      # 그냥 누르면 옷처럼 바로 준다
    rig.t._up(0, 0)
    assert (rig.said[-1].kind, rig.said[-1].item) == ("줌", "꽃") and not c.goods
    assert rig.who[0] <= rig.t._get("꽃").body.x <= rig.who[2]
    c.press_open(*drawer(c))                       # 빈 데를 누르면 서랍만 닫힌다
    assert not c.pulled and c.state.open
    c.press_open(*drawer(c))                       # 나와 있는 것은 안 들어 있다
    assert c.pulled and not c.goods


def test_many_things_make_a_second_drawer(rig, tmp_path):
    """칸보다 많으면 2단이 된다: 장이 위로 길어지고, 물건은 겹치거나 장 밖으로 안 나가고, 하나씩 다 집힌다."""
    many = [th.Outfit(str(i), Image.new("RGBA", (10 + 7 * (i % 5), 20), "red"), 24) for i in range(16)]
    c = drawer_closet(rig, tmp_path, lambda: many)
    shut = c.at_open
    assert c.tiers == 2 and c.board().size == (100, 94) and c.slots[0][3] <= 66
    c.press_open(c.at_open[0] + 50, c.at_open[1] + 85)          # 아랫단을 눌러도 열린다
    assert len(c.goods) == 16 and c.at_open[1] < shut[1] and c.at_open[3] == shut[3] and c.at_open[0] == shut[0]
    boxes = [g[2] for g in c.goods]
    for i, (x0, y0, x1, y1) in enumerate(boxes):
        assert x0 >= 5 and x1 <= 95 and y0 >= 66 and y1 <= c.board().height - 5
        assert not any(x0 < b[2] and b[0] < x1 and y0 < b[3] and b[1] < y1 for b in boxes[i + 1:])
        assert c.at(*good(c, i)) == ("물건", i)


def test_thing_from_the_drawer_waits_outside_when_he_cannot_take_it(rig, tmp_path):
    c = drawer_closet(rig, tmp_path, lambda: goods("공"))
    rig.who = None
    rig.run(DT)
    c.press_open(*drawer(c))
    c.press_open(*good(c, 0))
    rig.t._up(0, 0)
    rig.run(1.5)
    assert "줌" not in rig.kinds() and rig.t._get("공").mode == "섬"


def test_things_from_the_drawer_push_out_the_oldest(rig, tmp_path):
    c = drawer_closet(rig, tmp_path, lambda: goods("책"))
    for i, n in enumerate(("하나", "둘")):
        rig.t.spawn(n, Image.new("RGBA", (12, 12), "blue"), 12, -4760 + i * 40)
        rig.run(0.8)
    c.press_open(*drawer(c))
    c.press_open(*good(c, 0))
    rig.t._up(0, 0)
    assert sorted(rig.t.names()) == ["둘", "책"]


def pull(rig, i, x, y):
    sx, sy = slot(rig, i)
    rig.t.closet.press_open(sx, sy)
    for k in range(1, 11):
        rig.run(DT)
        rig.t._move(sx + (x - sx) * k / 10, sy + (y - sy) * k / 10)
    rig.run(0.2)


def test_outfit_dragged_to_character(rig):
    open_closet(rig)
    pull(rig, 1, -4620, -2972)
    assert rig.t.held() == "나" and rig.t.names() == []
    rig.reply = lambda a: a.kind == "줌" and (rig.t.remove(a.item, fade=False), rig.t.wardrobe(True, CLOTHES, a.item))
    rig.drop()
    assert rig.said[-1].kind == "줌" and rig.said[-1].source == "옷장"
    assert not rig.t.things and rig.t.closet.worn == "나" and rig.t.closet.out == ""


def test_outfit_dropped_elsewhere_goes_back(rig):
    open_closet(rig)
    pull(rig, 1, -4300, -3200)
    n = len(rig.said)
    rig.drop()
    rig.run(0.5)
    assert not rig.t.things and rig.t.closet.out == "" and len(rig.said) == n


def test_closet_goes_by_itself_and_says(rig):
    open_closet(rig)
    rig.run(10.6)
    assert rig.kinds()[-1] == "옷장 들어감"
    rig.run(0.6)
    assert not rig.t.closet_up() and rig.t.closet.shut_pane.top.state() == "withdrawn"


@pytest.mark.parametrize("n", [1, 3, 4, 7, 8])
def test_plain_closet_fits_its_clothes(rig, n):
    rig.t.wardrobe(True, [th.Outfit(str(i), Image.new("RGBA", (30, 40), "red")) for i in range(n)])
    c = rig.t.closet
    w, h = c.open_im.size
    assert len(c.slots) == n and h == (66 if n <= 4 else 112)
    assert all(s[0] >= 8 and s[1] >= 8 and s[2] <= w - 8 and s[3] <= h - 8 for s in c.slots)


def test_closet_asked_before_the_first_tick_still_rises(rig):
    rig.now = 50000.0  # 부팅 뒤 오래 지난 시계
    rig.t.wardrobe(True, CLOTHES)
    rig.run(1)
    assert rig.t.closet_up() and rig.t.closet.state.p == 1


def test_things_make_room_only_while_the_closet_is_out(rig):
    two = [rig.put(n, -4420 - i * 30) for i, n in enumerate("가나")]
    rig.run(0.2)
    assert max(t.body.box[2] for t in two) > -4408 - 38
    rig.t.wardrobe(True, CLOTHES)
    rig.run(0.2)
    boxes = sorted(t.body.box for t in two)
    assert boxes[0][2] <= boxes[1][0] + 2 and boxes[1][2] + th.CLOSET_GAP <= -4408 - 38


def test_toy_engine_runs_whole_round(tkroot):
    """혼자 띄워 보는 가짜 엔진: 옷을 끌어다 입히고 벗기고, 공을 준다."""
    now = [100.0]
    top = tk.Toplevel(tkroot)
    toy = th.Toy(top, at=(-5000, -3000), box=(-6000, -4000, -3000, -2900))
    toy.things.pressed = lambda: True

    def run(sec):
        for _ in range(round(sec / DT)):
            now[0] += DT
            toy.tick(now[0])

    top.update()
    toy.things.spawn("공", th._sample("공"), 26, -5200)
    toy.things.wardrobe(True, toy.clothes)
    run(1)
    c = toy.things.closet
    c.press_shut(0, 0)
    s = c.slots[1]
    x, y = c.at_open[0] + (s[0] + s[2]) / 2, c.at_open[1] + s[3] - 5
    who = toy.who()
    c.press_open(x, y)
    toy.things._move(who[0] + 20, who[1] + 20)
    assert toy.worn == "" and toy.said[-1].kind == "잡음"
    toy.things._up(0, 0)
    assert toy.worn == "노랑 옷" and not [t for t in toy.things.things if t.source]
    c.press_open(x, y)
    toy.things._up(0, 0)
    assert toy.worn == ""
    t = toy.things._get("공")
    toy.things._down(t, t.body.x, t.body.y - 5)
    toy.things._up(0, 0)
    run(1)
    assert toy.things.names() == []
    toy.things.close_all()
    top.destroy()


def test_engine_may_close_all_inside_act(rig):
    rig.put()
    open_closet(rig)
    rig.reply = lambda a: rig.t.close_all()
    t = rig.t._get("공")
    rig.t._down(t, -4500, -2962)
    rig.drop()
    rig.run(1)
    assert not rig.t.things and not rig.canvas.winfo_children() and not rig.t.closet_up()


def test_module_does_not_know_engine_pack_or_rules():
    src = open(th.__file__, encoding="utf-8").read()
    names = set()
    for n in ast.walk(ast.parse(src)):
        if isinstance(n, ast.Import):
            names |= {a.name for a in n.names}
        elif isinstance(n, ast.ImportFrom):
            names |= {n.module or ""} | {a.name for a in n.names}
    assert not names & {"buddy", "slim", "cooldown_pack", "cooldown_play", "cooldown_app"}
    assert "\u2014" not in src and "\u2013" not in src
