"""물건 창과 옷장: 자리 셈 · 몸 물리 · 옷장 오르내림 · 누름 판정(Tk 없음)과, 가짜 엔진으로 돌려 보는 끌기·던지기·옷 꺼내기.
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
FIELD = th.field_of((1000, 1032, 1460, 1080), BOX)
DT = 0.04


def fall(b, field=FIELD, lo=1015, hi=1380, windows=(), n=400):
    """멎거나 얹힐 때까지. (마지막 답, 틱 수)"""
    for i in range(n):
        got = th.step_body(b, DT, field, lo, hi, windows)
        if got and got != "튕김":
            return got, i + 1
    raise AssertionError("안 멎음")


# ---------------------------------------------------------------- 마당과 자리
def test_floor_is_bar_top_or_bottom_when_bar_is_at_screen_top():
    assert FIELD == (1032, 1000, 1460, BOX)
    assert th.field_of((300, 0, 760, 48), BOX).floor == 48
    left = (-1920, 100, 0, 1180)  # 왼쪽 모니터
    f = th.field_of((-1950, 1132, -1490, 1180), left)
    assert f.floor == 1132 and f.left == -1920 and f.right == -1490


def test_closet_end_is_kept_clear():
    lo, hi = th.yard(FIELD, 30, 38)
    assert hi + 15 + th.CLOSET_GAP <= th.closet_box(FIELD, 38, 44)[0]
    assert th.yard(FIELD, 30) == (1015, 1445)
    tiny = th.Field(0, 0, 40, BOX)
    lo, hi = th.yard(tiny, 30, 38)
    assert lo == hi


def test_clear_x():
    assert th.clear_x(100, 20, 0, 200, []) == 100
    x = th.clear_x(100, 20, 0, 200, [(104, 20)])
    assert abs(x - 104) >= 20 and abs(x - 100) < 20
    assert th.clear_x(5, 20, 10, 12, [(10, 20)]) == 10  # 자리가 없으면 끝만 맞춘다


# ---------------------------------------------------------------- 몸
def test_falls_and_stands():
    b = th.Body(1200, 700, 24, 26)
    got, _ = fall(b)
    assert got == "멎음" and (b.x, b.y, b.vx, b.vy, b.angle) == (1200, 1032, 0, 0, 0)


@pytest.mark.parametrize("vx,vy", [(-3000, -900), (4000, -2000), (900, 300), (-4000, 4000), (0, -4000)])
def test_throw_always_ends_in_yard_upright(vx, vy):
    b = th.Body(1200, 800, 24, 26)
    th.launch(b, vx, vy)
    for _ in range(400):
        got = th.step_body(b, DT, FIELD, 1015, 1380)
        assert b.x - 12 >= 0 and b.x + 12 <= 1920 and b.y <= 1032 + 0.01
        if got == "멎음":
            break
    assert got == "멎음" and 1015 <= b.x <= 1380 and b.y == 1032 and b.angle == 0


def test_settles_without_a_visible_snap_of_angle():
    b = th.Body(1200, 800, 24, 26)
    th.launch(b, 1500, -900)
    last = 0
    while True:
        last = b.angle
        if th.step_body(b, DT, FIELD, 1015, 1380) == "멎음":
            break
    assert abs(last - round(last / 360) * 360) < 60


def test_bounces_on_wall_and_ceiling():
    b = th.Body(1900, 500, 24, 26)
    th.launch(b, 3000, 0)
    th.step_body(b, DT, FIELD, 1015, 1380)
    assert b.x == 1908 and b.vx == -3000 * th.WALL_BOUNCE
    b = th.Body(1200, 40, 24, 26)
    th.launch(b, 0, -3000)
    th.step_body(b, DT, FIELD, 1015, 1380)
    assert b.y == 26 and b.vy > 0


def test_from_below_the_floor_it_jumps_up_onto_the_bar():
    top = th.field_of((300, 0, 760, 48), BOX)
    for y in (60, 500, 1079):
        b = th.Body(500, y, 24, 26)
        got, n = fall(b, top, 312, 740)
        assert got == "멎음" and b.y == 48 and n < 60
    b = th.Body(1200, 1060, 24, 26)  # 바 안에 놓았다
    assert fall(b)[0] == "멎음" and b.y == 1032


def test_lands_on_window_top_only_from_above_and_when_uncovered():
    win = (7, (1100, 500, 1500, 900))
    b = th.Body(1200, 300, 24, 26)
    got, _ = fall(b, windows=[win])
    assert got == ("얹힘", *win) and b.y == 500
    b = th.Body(1200, 600, 24, 26)  # 창 몸통 앞에서 놓으면 바까지
    assert fall(b, windows=[win])[0] == "멎음"
    front = (8, (1000, 400, 1300, 800))
    b = th.Body(1200, 450, 24, 26)  # 앞 창이 윗변을 가렸다
    assert fall(b, windows=[front, win])[0] == "멎음"
    full = (9, (0, 0, 1920, 1032))  # 최대화한 창에는 안 얹힌다
    b = th.Body(1200, 20, 24, 26)
    assert fall(b, windows=[full])[0] == "멎음"


def test_still_on():
    rect = (1100, 500, 1500, 900)
    assert th.still_on([(7, rect)], 7, rect, 1200)
    assert not th.still_on([(7, (1100, 510, 1500, 910))], 7, rect, 1200)  # 옮김
    assert not th.still_on([], 7, rect, 1200)  # 닫힘·최소화
    assert not th.still_on([(8, (0, 0, 1920, 1080)), (7, rect)], 7, rect, 1200)  # 덮임
    assert th.still_on([(8, (0, 0, 300, 300)), (7, rect)], 7, rect, 1200)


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


def test_open_box_stays_on_screen_and_off_the_character():
    shut = th.closet_box(FIELD, 38, 44)
    assert shut == (1422, 988, 1460, 1032)
    assert th.open_box(shut, 218, 150, BOX) == (1422, 882, 1640, 1032)
    edge = th.closet_box(th.field_of((1460, 1032, 1920, 1080), BOX), 38, 44)
    who = (1840, 986, 1880, 1032)
    box = th.open_box(edge, 218, 150, BOX, who)
    assert box[2] == 1920 and box[3] <= who[1] and not th.touch(box, who)
    top = th.closet_box(th.field_of((300, 0, 760, 48), BOX), 38, 44)
    assert th.open_box(top, 218, 150, BOX)[1] == 0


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
        self.at = [-4400, -3000]
        self.said, self.now = [], 0.0
        self.who = (-4060, -3046, -4020, -3000)
        self.reply = None
        self.t = th.Things(self.canvas, self.field, self.act)
        self.t.pressed = lambda: True

    def field(self):
        x, y = self.at
        return th.field_of((x, y, x + 460, y + 48), (-5000, -4000, -3000, -2900))

    def act(self, a):
        self.said.append(a)
        if self.reply:
            self.reply(a)

    def run(self, sec):
        for _ in range(round(sec / DT)):
            self.now += DT
            self.t.tick(self.now, self.who)

    def kinds(self):
        return [a.kind for a in self.said]

    def put(self, name="공", x=-4300):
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
    assert t.body.y == -3000


def test_bad_picture_makes_no_window(rig):
    assert not rig.t.spawn("없음", "없는 파일.png", 24, -4300)
    assert not rig.t.things and not rig.canvas.winfo_children()


def test_only_three_live(rig):
    for i in range(4):
        rig.put(str(i), -4380 + i * 50)
    rig.run(1)
    assert rig.t.names() == ["1", "2", "3"] and len(rig.canvas.winfo_children()) == 3


def test_give_by_drag_then_engine_removes(rig):
    t = rig.put()
    rig.reply = lambda a: a.kind == "줌" and rig.t.remove(a.item)
    rig.drag(t, -4040, -3010)
    rig.drop()
    assert rig.kinds()[-1] == "줌"
    rig.run(1)
    assert not rig.t.things


def test_give_with_no_answer_just_falls(rig):
    t = rig.put()
    rig.drag(t, -4040, -3020)
    rig.drop()
    rig.run(3)
    assert t.mode == "섬" and t.body.y == -3000


def test_click_is_give(rig):
    t = rig.put()
    rig.t._down(t, -4300, -3010)
    rig.t._move(-4298, -3009)  # 손 떨림
    rig.drop()
    assert (rig.said[-1].kind, rig.said[-1].place) == ("줌", "바닥")


def test_throw(rig):
    t = rig.put()
    rig.drag(t, -4600, -3300, sec=0.12, wait=0)
    rig.drop()
    a = rig.said[-1]
    assert a.kind == "던져짐" and a.vx < -1000
    rig.run(8)
    assert rig.said[-1].kind == "놓임" and rig.said[-1].thrown
    assert t.mode == "섬" and -4400 <= t.body.x <= -3940


def test_over_head_once_per_hold(rig):
    t = rig.put()
    rig.drag(t, -4040, -3070, wait=2)
    assert rig.kinds().count("머리 위에 듦") == 1
    assert rig.t.held() == "공"
    rig.t._move(-4300, -3100)
    rig.run(0.2)
    rig.t._move(-4040, -3080)
    rig.run(1)
    assert rig.kinds().count("머리 위에 듦") == 2


def test_shake(rig):
    t = rig.put()
    rig.t._down(t, -4300, -3010)
    for i in range(80):
        rig.run(DT)
        rig.t._move(-4300 + (70 if i // 3 % 2 else -70), -3200)
    assert rig.kinds().count("흔듦") == 1


def test_thing_on_thing_then_stands_beside(rig):
    a, b = rig.put("공", -4350), rig.put("잎", -4250)
    rig.drag(a, b.body.x + 3, -3004)
    rig.drop()
    assert (rig.said[-1].kind, rig.said[-1].item, rig.said[-1].other) == ("물건끼리", "공", "잎")
    rig.run(3)
    assert a.mode == "섬" and not th.touch(a.body.box, b.body.box)


def test_perch_and_fall_when_window_goes(rig, monkeypatch):
    rect = (-4500, -3400, -4100, -3100)
    wins = [(7, rect)]
    monkeypatch.setattr(th, "open_windows", lambda: list(wins))
    monkeypatch.setattr(th.wins, "title_bar_at", lambda x, y: th.wins.pick(wins, x, y))
    t = rig.put()
    rig.drag(t, -4300, -3390)
    rig.drop()
    assert rig.said[-1].kind == "높이 있음" and t.mode == "얹힘" and t.body.y == -3399
    rig.run(1)
    assert t.mode == "얹힘"
    wins.clear()
    rig.run(3)
    assert t.mode == "섬" and rig.said[-1].kind == "놓임"


def test_things_follow_the_bar(rig):
    t = rig.put()
    rig.at = [-4350, -3100]
    rig.run(DT)
    assert (t.body.x, t.body.y) == (-4250, -3100)


def test_lost_release_puts_it_down(rig):
    t = rig.put()
    rig.drag(t, -4200, -3200)
    rig.t.pressed = lambda: False
    rig.run(3)
    assert rig.t.hand is None and t.mode == "섬"


def test_swap_pin_hide_put_back(rig):
    t = rig.put()
    assert rig.t.swap("공", Image.new("RGBA", (10, 10), "red"), 30, "꽃")
    assert rig.t.names() == ["꽃"] and t.body.h == 30
    rig.t.pin("꽃", -4040, -3060)
    rig.run(0.5)
    assert (t.body.x, t.body.y) == (-4040, -3060)
    rig.t._down(t, -4040, -3065)
    assert rig.t.hand is None  # 엔진이 쥔 것은 안 잡힌다
    rig.t.hide("꽃")
    assert t.pane.top.state() == "withdrawn"
    rig.t.put_back("꽃")
    rig.run(2)
    assert t.mode == "섬" and t.pane.top.state() == "normal"


def test_under(rig):
    rig.put()
    assert rig.t.under((-4320, -3046, -4280, -3000)) == "공"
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


def pull(rig, i, x, y):
    sx, sy = slot(rig, i)
    rig.t.closet.press_open(sx, sy)
    for k in range(1, 11):
        rig.run(DT)
        rig.t._move(sx + (x - sx) * k / 10, sy + (y - sy) * k / 10)
    rig.run(0.2)


def test_outfit_dragged_to_character(rig):
    open_closet(rig)
    pull(rig, 1, -4040, -3020)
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


def test_thing_near_the_end_is_pushed_left_of_the_closet(rig):
    rig.t.closet_art()
    t = rig.put(x=-3950)
    assert t.body.box[2] + th.CLOSET_GAP <= th.closet_box(rig.field(), 38, 44)[0]


def test_engine_may_close_all_inside_act(rig):
    rig.put()
    open_closet(rig)
    rig.reply = lambda a: rig.t.close_all()
    t = rig.t._get("공")
    rig.t._down(t, -4300, -3010)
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
