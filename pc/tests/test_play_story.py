"""바 안팎 놀이가 엔진까지 이어지는지(`skins/stage.py` · `buddy.py`): 가짜 시계로 물건을 주고 장면을 끝까지 튼다.
그림은 `test_play_data` 가 만든 시험 팩이고 창은 전부 화면 밖 자리에 뜬다.
★ 틱마다 `in_band` 가 본다: 물건 · 옷장 · 비 · 노는 캐릭터가 바의 높이를 안 넘고 숫자와 아이콘을 안 가린다."""
import glob
import os
import random
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
PC = os.path.dirname(HERE)
sys.path[:0] = [PC, os.path.join(PC, "windows"), HERE]

import tkinter as tk  # noqa: E402

import pytest  # noqa: E402

import cooldown_play as cp  # noqa: E402
import test_play_data as td  # noqa: E402
from skins import buddy as bm  # noqa: E402
from skins import carry, stage, wins  # noqa: E402
from skins import things as th  # noqa: E402
from skins.base import set_palette  # noqa: E402
from skins.buddy import TICK_MS, Buddy  # noqa: E402

DT = TICK_MS / 1000
W, H = 460, 48
OX, OY = -4400, -3000                       # 바의 왼쪽 위 (화면 밖)
SCREEN = (-5400, -4000, -3000, -2900)
FLOOR = OY + H
GAP = (OX - 420, OX - 8)                    # 바 옆 작업표시줄의 빈 자리


@pytest.fixture(scope="module")
def tkroot():
    r = tk.Tk()
    r.withdraw()
    set_palette("dark")
    yield r
    r.destroy()


class Clock:
    t = 1000.0

    def __call__(self):
        return self.t


class Rig:
    """캐릭터 하나와 가짜 손."""

    def __init__(self, tkroot, root, monkeypatch, box=(368, 0, 450, H), name=td.CHAR, gap=GAP):
        self.down, self.gap, self.fell = False, gap, set()
        self.right = None                   # 바 오른쪽 바로 옆의 빈틈
        monkeypatch.setattr(carry, "screen_of", lambda c, x, y: (OX + x, OY + y))
        monkeypatch.setattr(carry, "button_down", lambda: self.down)
        monkeypatch.setattr(wins, "screen_box", lambda *_: SCREEN)
        self.titles = None
        monkeypatch.setattr(wins, "title_bar_at", lambda *_: self.titles)
        monkeypatch.setattr(wins, "rect_of", lambda *_: self.titles and self.titles[1])
        self.canvas = tk.Canvas(tkroot, width=W, height=H)
        self.clock = Clock()
        self.b = b = Buddy(self.canvas, box, name, root=root)
        b.now = self.clock
        b._last = b._touched = self.clock.t
        b.pointer = lambda: (OX - 900, OY - 900)
        b.home(box[0] + 20 if box[0] == 368 else (box[0] + box[2]) / 2)     # 진짜 넓은 바의 제자리
        b.open_play(inline=True)
        self.f = f = b.fun
        if f is not None:
            f.rng = random.Random(3)
            f.bar = lambda: ((OX, OY, OX + W, OY + H), SCREEN)
            f.side = lambda bar: self.gap
            f.beside = lambda bar: self.right
            f.things.pressed = lambda: True
        b._play("서기", 3.0)
        self.pics, self.modes = [], []      # 화면에 나온 그림과 큰 일의 차례

    # ------------------------------------------------ 시간
    def run(self, sec, until=None):
        for _ in range(round(sec / DT)):
            self.clock.t += DT
            self.b.step()
            self.b._draw()
            self.in_band()
            key = pic(self.b)
            if not self.pics or self.pics[-1] != key:
                self.pics.append(key)
            if not self.modes or self.modes[-1] != self.b.mode:
                self.modes.append(self.b.mode)
            if until and until():
                return True
        return not until

    def in_band(self):
        """바의 높이를 넘거나 가려선 안 되는 데를 가린 것이 없다 (손에 든 물건과 원래 반응은 빼고)."""
        f, b = self.f, self.b
        if f is None or f.things.field is None:
            return
        word = b.word_left()
        free = [(OX + b.x0, OX + (b.x1 if word is None else word)), *[z for z in (self.gap, self.right) if z]]

        for c in (self.canvas, b._carry and b._carry.canvas):       # 떠오르는 글자는 어디에도 없다
            assert c is None or not [i for i in c.find_all() if c.type(i) == "text"]

        def look(what, geo, wide=True, up=0):
            x, y, w, h = geo
            assert OY - up <= y and y + h <= OY + H, (what, geo)
            assert not wide or any(lo - 1 <= x and x + w <= hi + 1 for lo, hi in free), (what, geo, free)

        for t in f.things.things:
            if t.pane.top.state() == "withdrawn" or t.pane.geo is None or t.mode in ("듦", "돌아감"):
                self.fell.discard(id(t))
            elif t.mode == "낢":            # 손에서 떨어지는 길: 한번 들어오면 다시 안 나간다
                if t.pane.geo[1] >= OY - 1:
                    self.fell.add(id(t))
                assert id(t) not in self.fell or t.pane.geo[1] >= OY - 1, t.pane.geo
            else:
                look(t.name, t.pane.geo, wide=t.mode != "쥠" or f.up, up=cp.TUNE.OUT_UP if t.lift else 0)
        shut, big = f.things.closet.shut_pane, f.things.closet.open_pane
        if shut is not None and shut.top.state() != "withdrawn":
            look("옷장", shut.geo, wide=False)
            x, w = shut.geo[0], shut.geo[2]     # 바의 오른쪽 끝까지는 써도 된다 (장이 그 뒤에서 나온다)
            ends = [*free, (OX + b.x0, OX + W), *([(OX + W, self.right[1])] if self.right else [])]
            assert any(lo - 1 <= x and x + w <= hi + 1 for lo, hi in ends), (shut.geo, ends)
        if big is not None and big.top.state() != "withdrawn":      # 큰 장은 바 바로 위, 화면 안
            x, y, w, h = big.geo
            assert SCREEN[0] <= x and x + w <= SCREEN[2] and SCREEN[1] <= y and y + h <= OY, big.geo
        if f.rain.top is not None and f.rain.geo:
            look("비", f.rain.geo)
        if f.out and f.up:
            look("바 옆", b._carry.geo, wide=False)
            assert self.gap is None or self.gap[0] - 1 <= f.x - b.w / 2 or b.w > self.gap[1] - self.gap[0]
        elif b.mode == "놀이" and b.frames:
            lean = stage.LEAN if f.closet_on else 0         # 옷장이 나와 있으면 구분선에 조금 기대 비켜 준다
            assert b.frames[0][0].height() <= H and b.x - b.w / 2 >= b.x0 - 1 - lean, (b.x, b.w, b.x0)

    # ------------------------------------------------ 손
    def put(self, name, x=OX - 100):
        assert self.f.put(name, x)
        self.run(0.8)
        return self.f.thing(name)

    def lift(self, name, x=None, y=None, sec=0.5):
        """물건을 집어 (x, y) 로 옮긴다. 안 주면 캐릭터 곁."""
        t = self.f.thing(name)
        sx, sy = t.body.x, t.body.y - 6
        self.f.things._down(t, sx, sy)
        n = max(1, round(sec / DT))
        for i in range(1, n + 1):
            self.f.things._move(sx + ((sx if x is None else x) - sx) * i / n,
                                sy + ((sy - 40 if y is None else y) - sy) * i / n)
            self.run(DT)
        return t

    def drop(self):
        self.f.things._up(0, 0)

    def at(self):
        f = self.f
        return (f.x, f.y) if f.up else f.here()

    def give(self, name, x=OX - 100):
        """생긴 물건을 끌어다 캐릭터에게 준다."""
        if self.f.thing(name) is None:
            self.put(name, x)
        self.lift(name)
        self.run(0.7)
        t = self.f.thing(name)
        for _ in range(12):                 # 캐릭터를 따라가며 놓는다
            x, y = self.at()
            self.f.things._move(self.f.things.hand["from"][0] + x - t.body.x + (t.body.x - self.start(t)[0]),
                                self.f.things.hand["from"][1] + y - 12 - self.start(t)[1])
            self.run(DT)
        self.run(0.2)
        self.drop()

    def ask(self, act):
        """사용자가 시킨 일로 장면을 튼다."""
        self.f.hand_at = self.clock.t
        return self.f.start(act)

    def go_out(self, item="책", x=OX - 380):
        """바 옆의 물건을 가지러 나가 서 있게 한다."""
        self.put(item, x)
        assert self.ask(cp.Act(cp.GIVE, item, cp.FLOOR))
        self.until(lambda: self.f.up and self.f.run is None and self.f.hop is None, 25)

    def start(self, t):
        h = self.f.things.hand
        return h["from"][0] + h["off"][0], h["from"][1] + h["off"][1]

    def grab(self):
        """캐릭터를 잡는다."""
        b = self.b
        self.down = True
        if self.f.up:
            x, y = b._carry.at
            b._pad_down(x, y - 10)
        else:
            y = b.y1 + b.y - 10             # 깡충 뛰는 중이면 그만큼 위
            assert b.catch(b.x, y), (b.mode, b.motion, b.y)
            b.react(b.x, y)

    def haul(self, x, y, sec=0.4):
        b = self.b
        sx, sy = b._carry.at if self.f.up else self.f.here()
        n = max(1, round(sec / DT))
        for i in range(1, n + 1):
            px, py = sx + (x - sx) * i / n, sy - 10 + (y - sy) * i / n
            b._pad_move(px, py) if b._pad_from else b.drag(px - OX, py - OY)
            self.run(DT)
        self.run(0.2)

    def let(self):
        self.down = False
        self.b.put_down()

    def tap(self):
        self.grab()
        self.down = False
        self.b.tap_up()

    def press(self, sec):
        """안 움직이고 누르고 있는다 (바 안에서는 앱이 0.34초 뒤 `hold` 를 부른다)."""
        inside = not self.f.up
        self.grab()
        self.run(0.36)
        if inside:
            self.b.hold(self.b.x, self.b.y1 - 10)
        self.run(sec - 0.36)

    def lift_off(self):
        """누르던 손을 그 자리에서 뗀다."""
        self.down = False
        self.b.let_go()
        self.b.tap_up()

    def dress(self, outfit):
        self.f.state = cp.replace(self.f.state, outfit=outfit)

    @property
    def role(self):
        r = self.f.run
        return r.step.role if r else ""

    def until(self, what, sec=20):
        assert self.run(sec, what), (self.b.mode, self.role, self.f.state)

    def shown(self):
        """지금까지 나온 그림 파일의 끝 이름들."""
        return [p.replace("\\", "/").split(td.CHAR + "/")[-1] for p in self.pics]


def pic(b):
    return b.clip.files[0] if b.clip else ""


@pytest.fixture
def world(tkroot, tmp_path, monkeypatch):
    made = []
    root = td.make(str(tmp_path / "팩"))
    monkeypatch.setattr(cp, "play_file", lambda: str(tmp_path / "play.json"))
    stage._keep.clear()

    def build(**kw):
        made.append(Rig(tkroot, build.root, monkeypatch, **kw))
        return made[-1]

    build.root = root
    yield build
    for r in made:
        if r.f:
            r.f.close()
        r.canvas.destroy()
    carry.close_all()


# ================================================================ 1단계: 주기 · 쥐기 · 앉기 …
def test_give_food_eats_inside_the_bar(world):
    r = world()
    r.put("사과")
    r.until(lambda: r.role == "쳐다봄", 2)    # 생긴 것을 바 안에서 쳐다본다
    assert not r.f.up
    r.give("사과")
    r.until(lambda: r.role == "먹음", 3)
    r.run(0.2)
    assert not r.f.up and "놀이/장면/사과 먹기.png" in r.shown()[-1]
    assert r.f.thing("사과") is None and r.f.state.full == 1
    r.until(lambda: r.b.mode == "", 20)
    assert not r.f.up and abs(r.b.x - r.b.home_x) < 1
    assert r.f.state.memory[-1].result == "먹음"


def test_one_picture_per_step(world):
    """1모션: 걸음마다 그림 하나, 사이에 평소 그림이 안 낀다."""
    r = world()
    r.give("물음표")
    r.until(lambda: r.role == "생각", 3)
    r.pics.clear()
    r.until(lambda: r.f.run is None, 12)
    assert len(r.pics) == 2, r.shown()


def test_full_refuses_and_hunger_returns(world):
    r = world()
    for _ in range(3):
        r.give("사과")
        r.until(lambda: r.role == "먹음", 5)
        r.until(lambda: r.f.run is None, 12)
    assert r.f.state.full == 3
    r.give("하드")
    r.until(lambda: r.role == "거절", 5)
    r.run(1.0)
    assert r.f.thing("하드") is not None     # 돌려놓았다


def test_same_food_third_time_tilts_first(world):
    r = world()
    for _ in range(2):
        r.give("사과")
        r.until(lambda: r.role == "먹음", 5)
        r.until(lambda: r.f.run is None, 12)
    r.give("사과")
    r.until(lambda: r.role == "갸웃", 5)
    r.until(lambda: r.role == "먹음", 5)


@pytest.mark.parametrize("item, role", [("책", "쥐고 놂"), ("꽃", "쥐고 놂"), ("새싹", "쥐고 놂"),
                                        ("물음표", "생각"), ("바구니", "버둥"), ("그루터기", "앉음"),
                                        ("덤불", "숨음"), ("구름", "탐"), ("돌", "쳐다봄")])
def test_every_kind_answers(world, item, role):
    r = world()
    r.give(item)
    r.until(lambda: r.role == role and r.f.run.on, 6)
    if item in ("책", "꽃", "새싹"):
        assert r.f.state.held == item
        at = r.clock.t
        r.until(lambda: r.f.state.held == "", 30)
        assert abs(r.clock.t - at - cp.TUNE.KEEP) < 1            # 정해 둔 동안만 쥐고 논다
    r.until(lambda: r.b.mode == "", 60)
    r.run(1)
    assert not r.f.up
    assert r.f.things.names() == (["돌"] if item == "돌" else [])    # 쓴 것은 없어지고 안 받은 것만 남는다


def test_other_thing_ends_the_held_one(world):
    r = world()
    r.give("책")
    r.until(lambda: r.f.state.held == "책", 5)
    r.give("사과", OX + 60)
    r.until(lambda: r.role == "먹음", 8)
    assert r.f.state.held == "" and r.f.thing("책") is None       # 쥐고 놀던 것은 다 쓴 것이다


def test_refusing_three_times(world):
    r = world()
    seen = []
    for _ in range(3):
        r.give("돌")
        r.run(0.3)
        seen.append(r.role)
        r.until(lambda: r.f.run is None, 12)
    assert seen == ["쳐다봄", "갸웃", "거절"]


def test_food_put_beside_the_bar_is_fetched(world):
    """먹을 것을 바 옆에 놓으면 발밑으로 내려가 바 옆에서 솟아올라 걸어가서 먹고, 같은 길로 돌아온다."""
    r = world()
    r.put("사과")
    r.lift("사과", OX - 300, OY - 60)
    r.run(1.0)
    assert not r.f.up and r.b.mode == "놀이"      # 들고 있는 동안 바 안에서 바라본다
    r.drop()
    r.until(lambda: r.f.hop is not None, 2)
    seen = []
    r.until(lambda: (seen.append((r.f.up, r.b.x)), r.role == "걷기" and r.f.run.on)[1], 3)
    assert r.f.up and len({x for up, x in seen if not up}) == 1   # 숫자 위를 지나지 않는다
    r.until(lambda: r.role == "먹음", 12)
    assert abs(r.f.x - (OX - 300)) < 30
    r.modes.clear()
    r.until(lambda: r.b.mode == "", 20)
    assert not r.f.up and set(r.modes) <= {"놀이", ""}


def test_follows_food_in_hand_but_not_when_full(world):
    r = world()
    r.go_out()
    r.put("사과", OX - 200)
    r.lift("사과", OX - 60, OY - 60)
    r.run(4.0)
    assert abs(r.f.x - (OX - 60)) <= stage.CHASE_FAR
    r.f.state = cp.replace(r.f.state, full=3)
    r.f.x = OX - 300
    r.run(2.0)
    assert r.f.x == OX - 300


def test_put_on_thing_rides(world):
    """캐릭터를 끌어다 그루터기 위에 놓으면 앉고, 누르면 내린다."""
    r = world()
    r.put("그루터기", OX - 200)
    r.until(lambda: r.b.mode == "", 8)
    r.grab()
    r.haul(OX - 200, FLOOR - 2)
    r.let()
    r.until(lambda: r.role == "앉음", 2)
    r.run(1.0)
    r.tap()
    r.run(0.1)
    assert r.role != "앉음" and r.f.up


def test_seat_goes_away_when_he_gets_up(world):
    """앉은 동안은 그루터기가 있고, 일어나면 없어진다."""
    r = world()
    r.put("그루터기", OX - 200)
    r.ask(cp.Act(cp.GIVE, "그루터기", cp.FLOOR))
    r.until(lambda: r.role == "앉음", 10)
    r.run(8)
    assert r.role == "앉음" and r.f.thing("그루터기")
    r.until(lambda: r.f.run is None, 30)
    r.run(1)
    assert r.f.things.names() == []
    r.until(lambda: r.b.mode == "", 20)


def test_seat_stays_when_he_never_got_there(world):
    """앉으러 가다 불려 가면 안 쓴 것이다."""
    r = world()
    r.put("덤불", OX - 380)
    r.ask(cp.Act(cp.GIVE, "덤불", cp.FLOOR))
    r.until(lambda: r.f.up and r.f.run and r.f.run.on, 5)
    assert r.role == "걷기"
    r.f.stop()
    r.run(1)
    assert r.f.thing("덤불")


# ================================================================ 안 쓰는 물건은 거둔다
def test_untouched_thing_is_put_away(world):
    r = world()
    r.f.racks = False
    r.put("책", OX - 200)
    r.run(cp.TUNE.THING_STAY - 10)
    assert r.f.things.names() == ["책"]
    r.run(20)
    assert not r.f.things.names()


# ================================================================ 2단계: 옷장 · 차림
def open_closet(r):
    """캐릭터를 끌어다 바 오른쪽 끝에 놓고, 나온 옷장을 누른다."""
    b = r.b
    r.grab()
    r.haul(OX + b.x1 - 4, OY + b.y1 - 2)
    r.let()
    assert b.mode == "놀이" and not r.f.up
    r.until(r.f.things.closet_up, 2)             # 글자를 비켜 선 다음에 나온다
    r.run(0.8)
    r.f.things.closet.press_shut(0, 0)
    r.run(0.2)
    assert r.f.things.closet.state.open


def wear(r, item):
    """열린 옷장에서 그 옷을 누른다."""
    names = [o.name for o in r.f.things.closet.outfits]
    l, t, right, bottom = r.f.things.closet.slots[names.index(item)]
    x, y = r.f.things.closet.at_open[:2]
    r.f.things.closet.press_open(x + (l + right) / 2, y + (t + bottom) / 2)
    r.f.things._up(0, 0)


def test_closet_dress_undress_and_remember(world):
    r = world()
    open_closet(r)
    assert len(r.f.things.closet.outfits) == len(td.OUTFITS)
    wear(r, "곰 옷")
    r.until(lambda: r.role == "입음", 2)
    r.run(0.1)
    assert not r.f.up and "차림/곰/장면/입음.png" in r.shown()[-1]
    assert r.f.state.outfit == "곰" and cp.outfit_get(td.CHAR) == "곰"
    r.until(lambda: r.f.run is None, 5)
    r.run(0.2)
    assert "차림/곰/" in r.shown()[-1]
    r.until(lambda: r.b.mode == "", 40)          # 옷장이 들어가면 제자리로
    r.pics.clear()
    r.run(60)
    r.b.set_away(True)
    r.run(4)
    r.b.set_away(False)
    r.run(4)
    r.grab()
    r.haul(OX + 100, OY - 200)
    r.let()
    r.run(8)
    assert r.pics and all("차림/곰/" in p for p in r.shown()), set(r.shown())  # 무엇을 해도 벗겨지지 않는다
    stage._keep.clear()                          # 앱을 껐다 켰다
    again = world()
    assert again.f.state.outfit == "곰"
    again.run(1)
    open_closet(again)
    wear(again, "곰 옷")                          # 입은 옷 자리를 누르면 벗는다
    again.until(lambda: again.role == "벗음", 2)
    assert again.f.state.outfit == "" and cp.outfit_get(td.CHAR) == ""


def test_change_clothes_and_drag_out(world):
    r = world()
    open_closet(r)
    wear(r, "우비")
    r.until(lambda: r.f.state.outfit == "우비", 2)
    r.until(lambda: r.f.run is None, 5)
    wear(r, "갓")
    r.until(lambda: r.f.state.outfit == "갓", 2)
    r.until(lambda: r.f.run is None, 5)
    # 옷을 꺼내 캐릭터에게 끌어다 줘도 입는다
    c = r.f.things.closet
    i = [o.name for o in c.outfits].index("왕관")
    l, t, right, bottom = c.slots[i]
    sx, sy = c.at_open[0] + (l + right) / 2, c.at_open[1] + (t + bottom) / 2
    c.press_open(sx, sy)
    x, y = r.f.here()
    for k in range(1, 11):
        r.f.things._move(sx + (x - sx) * k / 10, sy + (y - 6 - sy) * k / 10)
        r.run(DT)
    r.run(0.3)
    r.drop()
    r.until(lambda: r.f.state.outfit == "왕관", 2)
    assert not r.f.up


def test_closet_by_itself(world, monkeypatch):
    """★ 옷장을 보러 간 길이 아니어도, 거닐다 오른쪽 끝에 닿으면 나온다. 그 뒤로는 쉬는 시간이 있다."""
    monkeypatch.setattr(cp.TUNE, "WARDROBE_P", 0.0)
    r = world()
    r.run(55)
    assert not r.f.closet_on
    r.until(lambda: r.f.closet_on, 900)
    at = r.clock.t
    assert r.b.mode == "놀이" and not r.f.up
    r.run(1)
    c = r.f.things.closet
    assert c.shut_pane.top.state() == "normal" and not c.state.open
    r.until(lambda: r.b.mode == "", 15)          # 안 누르면 들어가고 하던 대로
    r.run(5)
    assert not r.f.things.closet_up()
    r.until(lambda: r.f.closet_on, 3000)
    assert r.clock.t - at >= cp.TUNE.WARDROBE_GAP


def test_closet_on_purpose(world, monkeypatch):
    monkeypatch.setattr(cp.TUNE, "WARDROBE_P", 1.0)
    r = world()
    r.until(lambda: r.f.closet_on, 200)
    assert abs(r.b.x - r.f.look_x()) < 3


def test_closet_only_after_reaching_the_right_end(world, monkeypatch):
    """오른쪽 끝까지 걸어간 다음에만 나온다. 늘 떠 있는 글자 자리에 설 때는 비켜 선 다음에."""
    monkeypatch.setattr(cp.TUNE, "WARDROBE_P", 1.0)
    r = world(box=(300, 0, 450, H), gap=None)
    r.b.word_left = lambda: 400
    r.f._word_box = lambda: (400, 26, 450, 46)
    far = []
    r.until(lambda: far.append(r.b.x + r.b.w / 2) or r.f.closet_on, 300)
    assert max(far[-80:]) > 440 and r.b.x + r.b.w / 2 <= 402
    c = r.f.things.closet
    r.run(1.5)
    full = r.f.things.shut_width(H)
    seen = lambda: c.seen[2] - c.seen[0]  # noqa: E731
    assert c.state.p == th.PEEK and full * 0.45 <= seen() <= full * 0.8 and c.seen[2] == OX + W   # 바의 끝에서 반쯤
    r.b.pointer = lambda: (OX + W - 5, OY + 20)
    r.run(0.8)
    assert abs(seen() - full) <= 1 and not c.state.open
    r.run(7)
    r.b.pointer = lambda: (OX - 900, OY - 900)
    r.run(0.8)
    assert c.state.p == th.PEEK
    r.until(lambda: not r.f.things.closet_up(), 12)
    r.until(lambda: r.b.mode == "", 3)


def test_resting_cursor_does_not_keep_the_closet(world):
    r = world()
    r.b.mode = "놀이"
    r.f.open_closet(peek=True)
    r.b.pointer = lambda: (OX + 445, OY + 20)
    r.until(lambda: not r.f.things.closet_up(), cp.TUNE.WARDROBE_WAIT + 3)


def test_closet_stands_right_beside_the_bar_when_there_is_room(world):
    r = world()
    r.right = (OX + W + 4, OX + W + 60)
    open_closet(r)
    d = r.f.things.field.dock
    assert d.kind == "옆" and d.left == OX + W + 4 and d.cover is None
    assert d.edge == r.f.things.closet.at_open[0] == OX + W      # 큰 장은 바의 오른쪽 옆에서 열린다


def test_closet_covers_the_word_but_never_a_notice(world):
    """바 안에 늘 떠 있는 글자는 닫힌 옷장이 나온 동안만 덮는다. 알림이 떠 있으면 다른 자리에 선다."""
    r = world(box=(300, 0, 450, H), gap=None)
    r.b.word_left, r.b.slot_left = lambda: 405, lambda: 405
    r.b.mirror = r.f.b.mirror or tk.Canvas(r.canvas, width=45, height=20)
    r.b.mirror.place(x=405, y=26)
    r.canvas.update_idletasks()
    r.b.mirror.winfo_x, r.b.mirror.winfo_width = lambda: 405, lambda: 45
    r.b.mirror.winfo_y, r.b.mirror.winfo_height = lambda: 26, lambda: 20
    bar = ((OX, OY, OX + W, OY + H))
    d = r.f._dock(bar, None, None)
    assert d.kind == "안" and d.cover == (OX + 405, OY + 26, OX + 450, OY + 46)
    r.b.slot_left = lambda: 330
    assert r.f._dock(bar, None, None) is None


def test_closet_beside_the_word_that_stays(world):
    """오른쪽 끝에 늘 떠 있는 글자가 있으면 그 왼쪽에 서서 본다."""
    r = world()
    r.b.word_left = lambda: r.b.x1 - 30
    r.grab()
    r.haul(OX + r.b.x1 - 4, OY + r.b.y1 - 2)
    r.let()
    seen = r.b.x + r.b.w / 2
    assert seen > r.b.x1 - 29 and not r.f.things.closet_up()     # 놓인 자리에서는 글자와 겹친다
    r.until(r.f.things.closet_up, 3)
    assert r.b.x + r.b.w / 2 <= r.b.x1 - 28                      # 비켜 선 다음에 나온다
    r.run(1)
    assert r.b.x + r.b.w / 2 <= r.b.x1 - 28


def test_outfit_combos(world):
    r = world()
    r.dress("곰")
    r.put("사과")
    r.until(lambda: r.role == "가리킴", 2)
    assert not r.f.up
    r.give("사과")
    r.until(lambda: r.role == "손사래", 6)
    r.give("국수", OX + 40)
    r.until(lambda: r.role == "국수 먹기", 10)
    r.until(lambda: r.role == "파닥", 6)
    r.run(0.1)
    assert "차림/곰/장면/파닥.png" in r.shown()[-1] and r.f.state.full == 1


def test_crown_rice_cracker(world):
    r = world()
    r.dress("왕관")
    r.give("센베이")
    r.until(lambda: r.role == "센베이 먹기", 6)
    assert r.f.state.full == 1


def test_time_driven_steps(world):
    r = world()
    r.dress("갓")
    r.until(lambda: r.role == "덜덜", 60)
    r.until(lambda: r.role == "", 5)
    r.until(lambda: r.role == "덜덜", 60)
    assert not r.f.up
    r.f.stop()
    r.b.mode = ""
    r.dress("찐빵")
    r.run(90)
    assert r.f.state.stage == "" and not any("빼꼼.png" in p for p in r.shown())   # 저절로는 안 파먹는다


def test_snack_with_seat_in_the_yard(world):
    r = world()
    r.put("그루터기", OX + 60)
    r.give("봉지 과자", OX + 120)
    r.until(lambda: r.role == "먹음" and r.f.run.on, 6)
    assert r.f.thing("그루터기").hidden
    r.until(lambda: r.f.run is None, 8)
    r.run(1)
    assert r.f.things.names() == []                  # 앉은 자리도 과자도 다 쓴 것이다


# ================================================================ 3단계: 던지기 · 높은 곳 · 숨기 · 비
def throw(r, name, vx, vy):
    """들고 있던 것을 던진다."""
    t = r.f.thing(name)
    for i in range(4):
        r.f.things._move(t.body.x + vx * 0.02, t.body.y + vy * 0.02)
        r.clock.t += 0.02
    r.drop()


def test_thrown_food_is_chased_and_eaten(world):
    r = world()
    r.put("사과")
    r.lift("사과", OX + 320, OY - 60)
    r.run(2)
    r.lift("사과", OX + 330, OY - 60, sec=0.1) if not r.f.things.hand else None
    throw(r, "사과", -1500, -300)
    r.until(lambda: r.role == "뛰기", 1)
    r.until(lambda: r.role == "먹음" and r.f.run.on, 12)
    assert [m.result for m in r.f.state.memory].count("먹음") == 1


def test_teasing_sulks_and_holds_a_grudge(world):
    r = world()
    r.put("사과")
    r.lift("사과")
    r.run(0.8)
    t = r.f.thing("사과")

    def follow(sec, what):
        for _ in range(round(sec / DT)):
            h = r.f.things.hand
            r.f.things._move(r.f.x - h["off"][0], r.f.y - r.b.height - 30 - h["off"][1])
            r.run(DT)
            if what():
                return
        raise AssertionError((r.role, r.b.mode))

    follow(4, lambda: r.role == "올려다봄")
    follow(6, lambda: r.role == "조름")
    follow(14, lambda: r.role == "토라짐")
    r.run(0.2)
    assert r.f.state.memory[-1].result == "토라짐" and t.mode == "듦"
    r.until(lambda: r.f.run is None, 6)
    r.f.things._move(r.f.x - r.f.things.hand["off"][0], r.f.y - 12)
    r.run(0.2)
    r.drop()
    r.until(lambda: r.role == "거절", 3)           # 잠깐 토라졌다가 먹는다
    r.until(lambda: r.role == "먹음", 5)


def test_pulling_it_away_stops_the_begging(world):
    r = world()
    r.put("사과")
    r.lift("사과")
    r.run(0.8)
    for _ in range(40):
        h = r.f.things.hand
        r.f.things._move(r.f.x - h["off"][0], r.f.y - r.b.height - 30 - h["off"][1])
        r.run(DT)
    assert r.role in ("올려다봄", "조름")
    r.lift("사과", OX - 100, OY - 60)
    r.run(1.0)
    assert r.role not in ("올려다봄", "조름") and not r.f.state.memory


def test_thing_let_go_on_a_window_falls_into_the_bar(world):
    """다른 창 제목 줄에 얹히지 않고 바 안으로 떨어진다."""
    r = world()
    r.put("책")
    r.titles = (7, (OX - 300, OY - 400, OX, OY - 200))
    r.lift("책", OX - 200, OY - 400)
    r.run(0.3)
    r.drop()
    r.until(lambda: r.f.thing("책").mode == "섬", 2)
    assert r.f.thing("책").body.y == FLOOR and abs(r.f.thing("책").body.x - (OX - 200)) < 2


def test_things_never_fly_above_the_bar_after_a_throw(world):
    r = world()
    r.put("책", OX - 100)
    r.lift("책", OX - 150, OY + 40, sec=0.1)
    tops = []
    throw(r, "책", -900, -3000)
    r.until(lambda: (tops.append(r.f.thing("책").body.box[1]), r.f.thing("책").mode == "섬")[1], 2)
    assert all(a <= b + 0.01 for a, b in zip(tops, tops[1:]))        # 놓은 뒤로는 한 번도 안 솟는다


@pytest.mark.parametrize("vx, vy", [(0, 0), (-60, 0)])
def test_held_umbrella_is_gone_when_dragged(world, vx, vy):
    """쥐고 놀던 것은 없어지고 캐릭터만 끌려 가고, 놓으면 원래대로 돌아온다."""
    r = world()
    r.give("우산")
    r.until(lambda: r.f.state.held == "우산", 5)
    r.grab()
    r.haul(OX + 200, OY - 260)
    assert r.f.state.held == "" and r.f.thing("우산") is None
    r.modes.clear()
    r.let()
    r.until(lambda: r.b.mode == "", 20)
    assert "놀이" not in r.modes[:2]


def test_wings_do_not_drift_above_the_bar(world):
    r = world()
    r.dress("날개")
    r.grab()
    r.haul(OX + 100, OY - 200, sec=0.2)
    x, y = r.b._carry.at
    r.b._pad_from = None
    for i in range(1, 4):
        r.clock.t += 0.02
        r.b.drag(x - OX - 40 * i, y - OY - 10)
    r.let()
    assert r.b.mode == "던짐" and r.f.run is None        # 원래 던지기
    r.until(lambda: r.b.mode == "", 20)


def test_bush_hides_and_tap_brings_out(world):
    r = world()
    r.give("덤불")
    r.until(lambda: r.role == "숨음" and r.f.run.on, 6)
    r.run(1)
    assert r.f.gone and r.f.now_state().spot == cp.INSIDE
    r.tap()
    r.until(lambda: r.role == "나옴", 1)
    assert not r.f.gone


def test_food_into_the_bush_brings_out(world):
    r = world()
    r.put("덤불", OX - 200)
    r.put("사과", OX - 100)
    r.lift("사과", OX - 200, FLOOR - 6)
    r.run(0.6)
    r.drop()
    r.until(lambda: r.role == "숨음", 12)
    r.until(lambda: r.role == "나옴", 8)
    assert r.f.state.full == 1 and r.f.thing("사과") is None


def rain(r, x=OX - 150):
    """구름을 흔들어 비구름으로 바꾸고 캐릭터 옆에 놓는다."""
    r.put("구름", x)
    t = r.lift("구름", x, OY - 90)
    bx, by = r.f.things.hand["from"]
    for i in range(60):
        r.f.things._move(bx + (50 if i % 2 else -50), by - 60)
        r.run(DT)
        if t.name == "비구름":
            break
    assert t.name == "비구름"
    r.run(0.6)
    r.drop()


def test_rain_bare(world):
    r = world()
    rain(r)
    r.until(lambda: r.role == "허겁지겁" and r.f.run.on, 6)
    r.run(0.5)
    assert r.f.state.rain and r.f.state.wet > 30
    cloud = r.f.thing("비구름")
    r.run(3)
    assert cloud.mode == "뜸" and cloud.pane.geo[1] == OY - cp.TUNE.OUT_UP       # 바 위로 조금 올라가
    assert cloud.body.h > r.f.play.items()["비구름"].height     # 커진 채
    spots = []
    for _ in range(100):
        r.run(DT)
        spots.append(r.f.x)
        assert abs(cloud.body.x - r.f.x) < 25                   # 머리 위를 따라다닌다
    assert max(spots) - min(spots) > 40 and max(spots) - min(spots) <= stage.PACE_RAIN * 2 + 14
    r.until(lambda: not r.f.state.rain, 20)
    r.until(lambda: r.b.mode == "", 30)
    assert not r.f.things.names()


@pytest.mark.parametrize("left", [OX - 90, OX - 130, OX - 420])
def test_running_in_the_rain_turns_round_at_the_edge(world, left):
    """자리 끝에 몰려도 제자리에서 뛰지 않고 돌아선다. 좁은 자리에서도 그렇다."""
    r = world(gap=(left, OX - 8))
    rain(r, x=OX - 40)
    r.until(lambda: r.role == "허겁지겁" and r.f.run.on, 8)
    r.run(1)
    lo, hi = r.f.yard()
    still, last = 0, r.f.x
    turns, way = 0, r.f.run.way
    while r.role == "허겁지겁" and r.f.run is not None and r.f.state.rain:
        r.run(DT)
        if r.f.run is None:
            break
        still, last = still + 1 if abs(r.f.x - last) < 0.5 else 0, r.f.x
        turns, way = turns + (r.f.run.way != way), r.f.run.way
        assert still < 3 and lo - 1 <= r.f.x <= hi + 1
    assert turns >= 8


def test_rain_stops_soon_when_he_is_carried_home(world):
    r = world()
    rain(r)
    r.until(lambda: r.role == "허겁지겁" and r.f.run.on, 6)
    r.run(1)
    r.grab()
    r.haul(OX + r.b.home_x, OY + 30)
    r.let()
    r.until(lambda: not r.f.state.rain, 3.5)
    r.run(5)
    assert r.f.rain.top is None and not r.f.things.names()


def test_wet_drops_stay_off_the_face(world):
    r = world()
    rain(r)
    r.until(lambda: r.role == "허겁지겁" and r.f.run.on, 6)
    r.until(lambda: not r.f.state.rain, 20)
    seen = 0
    for _ in range(100):
        r.run(DT)
        w, h = r.f.size()
        if r.f.up and r.f.state.wet and not r.f.state.rain:
            for s in r.f.sprites:
                if s["vx"] == 0 and s["vy"] < 60:
                    seen += 1
                    assert abs(s["x"]) > w * 0.2 and s["y"] >= -h * 0.45
    assert seen


def test_rain_with_umbrella_and_shake_dry(world):
    r = world()
    r.give("우산")
    r.until(lambda: r.f.state.held == "우산", 5)
    r.until(lambda: r.f.run is None, 10)
    rain(r)
    r.until(lambda: r.role == "가림", 8)
    r.run(1)
    assert r.f.state.wet == 0


@pytest.mark.parametrize("outfit, role", [("우비", "비 반김"), ("갓", "가림")])
def test_rain_in_clothes(world, outfit, role):
    r = world()
    r.dress(outfit)
    rain(r)
    r.until(lambda: r.role == role, 8)
    r.until(lambda: r.b.mode == "", 40)
    assert not r.f.state.rain


def test_rain_with_bush(world):
    r = world()
    r.put("덤불", OX - 300)
    rain(r)
    r.until(lambda: r.role == "숨음", 15)
    r.until(lambda: r.role == "나옴", 25)
    assert not r.f.state.rain


def test_umbrella_given_in_the_rain(world):
    r = world()
    r.put("우산", OX - 300)
    rain(r)
    r.until(lambda: r.role == "허겁지겁", 8)
    r.run(0.3)
    r.f.things._down(r.f.thing("우산"), r.f.thing("우산").body.x, FLOOR - 5)
    r.drop()                                     # 물건을 눌러서 준다
    r.until(lambda: r.role == "가림" and r.f.run.on, 15)
    assert r.f.state.held == "우산"
    r.run(0.3)
    drawn = r.b.clip in r.f.play._own("가림", "", "우산")
    assert r.f.thing("우산").hidden == drawn      # 그림에 그려져 있으면 물건은 감춘다 (우산이 둘로 안 보이게)


def test_who_stands_before_things_on_the_floor(world):
    """바닥의 물건은 얼굴을 안 가린다. 사용자가 들고 있는 물건은 그보다 앞이다."""
    r = world()
    r.go_out("물음표", OX - 100)
    r.put("책", OX - 380)
    r.put("사과", OX - 200)
    r.ask(cp.Act(cp.GIVE, "사과", cp.FLOOR))
    lifted = []
    top = r.b._carry.top
    real = top.lift
    top.lift = lambda *a: (lifted.append("몸"), real(*a))[1]
    front = r.f.things.front
    r.f.things.front = lambda n: (lifted.append(n), front(n))[1]
    r.until(lambda: r.role == "먹음" and r.f.run.on, 12)
    assert "몸" in lifted
    lifted.clear()
    r.lift("책", OX - 380, OY - 60)
    r.f._to_front()
    assert lifted[-2:] == ["몸", "책"]


def test_treat_beside_the_closet_end_does_not_call_it(world):
    r = world()
    r.put("사과", OX - 60)
    r.ask(cp.Act(cp.GIVE, "사과", cp.FLOOR))
    r.until(lambda: r.role == "먹음" and r.f.run.on, 12)
    r.until(lambda: r.b.mode == "", 40)
    assert not r.f.things.closet_up()


@pytest.mark.parametrize("item, role", [("덤불", "숨음"), ("구름", "탐")])
def test_mount_the_others(world, item, role):
    r = world()
    r.put(item, OX - 200)
    r.until(lambda: r.b.mode == "", 8)
    r.grab()
    r.haul(OX - 200, FLOOR - 2)
    r.let()
    r.until(lambda: r.role == role, 2)
    r.run(1)
    r.tap()
    r.run(0.1)
    assert r.role in ("나옴", "내림")


# ------------------------------------------------ 벗기 (단추 없이)
def test_long_press_undresses(world):
    r = world()
    r.dress("곰")
    cp.outfit_set(td.CHAR, "곰")
    r.b.on_morph = lambda: None
    r.run(1)
    r.press(1.1)
    assert r.f.state.outfit == "곰" and r.b.motion == "눌림"
    r.until(lambda: r.role == "벗음", 0.4)
    r.run(0.1)
    assert r.f.state.outfit == "" and cp.outfit_get(td.CHAR) == "" and not r.f.up
    r.run(6)                                     # 계속 눌러도 변신하지 않는다
    assert r.b._dino_at is None and r.f.run is None and r.b.mode == ""
    r.lift_off()
    r.run(0.1)
    assert r.b.motion not in ("눌림", "놀람")       # 떼도 튕기거나 놀라지 않는다


def test_short_press_and_drag_keep_clothes(world):
    r = world()
    r.dress("곰")
    r.run(1)
    r.press(0.9)
    r.lift_off()
    r.run(3)
    assert r.f.state.outfit == "곰"
    r.press(0.9)
    r.haul(OX + 200, OY - 60)
    r.run(3)                                     # 끌고 있는 동안에는 오래 있어도 안 벗는다
    assert r.b.mode == "끌림" and r.f.state.outfit == "곰"
    r.let()
    r.until(lambda: r.b.mode == "", 20)
    assert r.f.state.outfit == "곰"


def test_long_press_bare_is_as_before(world):
    r = world()
    r.b.on_morph = lambda: None
    r.run(1)
    r.press(2)
    assert r.b.motion == "눌림" and r.b.held
    r.run(3.2)
    assert r.b._dino_at is not None              # 다섯 초를 누르면 변신한다


def test_long_press_on_the_yard_undresses(world):
    r = world()
    r.dress("곰")
    r.go_out()
    r.press(1.1)
    assert r.f.state.outfit == "곰"
    r.until(lambda: r.role == "벗음", 0.4)
    r.run(0.1)
    assert r.f.up and r.f.state.outfit == ""
    n = r.b._taps
    r.lift_off()
    assert r.b._taps == n and r.role == "벗음"      # 뗀 것은 누르기로 치지 않는다


def test_long_press_on_a_window_undresses_after_landing(world):
    r = world()
    r.dress("곰")
    r.titles = (7, (OX, OY - 300, OX + 300, OY - 200))
    r.grab()
    r.haul(OX + 100, OY - 300)
    r.let()
    r.until(lambda: r.b.mode == "앉음", 2)
    r.press(1.3)
    r.until(lambda: r.f.state.outfit == "", 8)
    r.lift_off()
    r.until(lambda: r.b.mode == "", 20)


def test_undresses_alone_after_a_while(world):
    r = world()
    r.dress("곰")
    r.f.strip_after = 60.0
    r.run(40)
    r.tap()                                      # 손을 대면 처음부터 다시 센다
    r.run(40)
    assert r.f.state.outfit == "곰"
    r.until(lambda: r.role == "벗음", 30)
    assert r.f.state.outfit == "" and not r.f.up


def test_alone_time_goes_on_after_restart(world):
    r = world()
    r.dress("곰")
    cp.outfit_set(td.CHAR, "곰")
    r.f.strip_after = 420.0
    cp.note_set(td.CHAR, {"벗는 때": 420})
    r.run(200)
    kept = cp.alone_get(td.CHAR)
    assert 120 <= kept <= 200
    stage._keep.clear()                          # 앱을 껐다 켰다
    again = world()
    assert again.f.alone == kept and again.f.strip_after == 420
    again.f.alone = 410.0
    again.run(5)
    assert again.f.state.outfit == "곰"
    again.until(lambda: again.f.state.outfit == "", 15)
    assert cp.outfit_get(td.CHAR) == "" and cp.alone_get(td.CHAR) == 0


# ------------------------------------------------ 끌었다 놓기는 원래대로
@pytest.mark.parametrize("outfit", ["", "곰"])
@pytest.mark.parametrize("dx, dy", [(150, -90), (200, -260), (-60, -40)])
def test_let_go_runs_home_as_before(world, outfit, dx, dy):
    r = world()
    r.dress(outfit)
    r.run(1)
    r.grab()
    r.haul(OX + dx, OY + dy)
    r.modes.clear()
    r.let()
    r.run(0.1)
    assert r.b.motion == "뛰기" and r.b._flight is not None and r.f.run is None
    x, y = r.b._carry.at
    r.until(lambda: r.b._carry is None or abs(r.b._carry.at[0] - x) > 20, 3)
    if r.b._carry is not None:                   # 똑바로 떨어지지 않고 제자리 쪽으로 곧게 온다
        assert abs(r.b._carry.at[1] - y) < abs(dy) + 60 and r.b._toss is None
    r.until(lambda: r.b.mode == "", 10)
    assert "던짐" not in r.modes and "놀이" not in r.modes


def test_only_a_window_seat_drops_straight(world):
    r = world()
    r.titles = (7, (OX, OY - 300, OX + 300, OY - 200))
    r.grab()
    r.haul(OX + 40, OY - 300)
    r.let()
    r.until(lambda: r.b.mode == "앉음", 2)
    r.titles = None                              # 앉아 있던 창이 닫혔다
    r.until(lambda: r.b.mode == "던짐", 2)
    x = r.b._carry.at[0]
    r.run(0.2)
    assert r.b._toss is not None and abs(r.b._carry.at[0] - x) < 3
    r.until(lambda: r.b.mode == "날기", 5)
    assert r.b.motion == "뛰기"
    r.until(lambda: r.b.mode == "", 10)


@pytest.mark.parametrize("own", [False, True])
def test_no_cloud_while_landing(world, own):
    r = world()
    if own:                                      # 그림에 구름까지 그려져 있는 팩
        it = r.f.play._items["구름"]
        r.f.play._items["구름"] = cp.replace(it, roles={**it.roles, "탐": next(iter(r.f.play.roles.values()))})
    r.give("구름")
    r.until(lambda: r.role == "탐" and r.f.run.on, 12)
    assert r.f.thing("구름").hidden == own
    r.run(1)
    r.tap()
    for _ in range(40):
        if r.role == "내림" and r.f.run.on:
            assert r.f.thing("구름") is None       # 옅어지며 남지도 않는다
        elif own and r.f.thing("구름"):
            assert r.f.thing("구름").hidden
        r.run(DT)
    assert r.f.thing("구름") is None


def rain_rows(r, *names):
    tile = lambda n: {"밝은 바": r.f.play.items()[n].image, "어두운 바": r.f.play.items()[n].image, "키": 100}  # noqa: E731
    return {"빗줄기": tuple(tile(n) for n in names), "물방울": tile("돌"),
            "웅덩이": tuple({"그림": r.f.play.items()[n].image, "키": 16} for n in ("책", "돌"))}


def test_rain_pictures_from_the_pack(world):
    r = world()
    rows = r.f.play.rain = rain_rows(r, "책", "사과", "꽃")
    seen, pools = [], []
    for _ in range(4):
        rain(r)
        r.until(lambda: r.f.pouring and r.f.rain.top and r.f.up, 10)
        w = r.f.rain
        seen.append(rows["빗줄기"].index(w.kind))
        pools.append(rows["웅덩이"].index(w.pool))
        left, top, wide, high = w.geo
        assert top + high == FLOOR and w.canvas is not r.b._carry.canvas
        r.run(4)
        assert w.pool_x and "웅덩이" in w.ids and w.ids["튐"] and not r.f.sprites
        at = w.canvas.coords(w.ids["비"][0])
        r.run(1)
        assert w.canvas.coords(w.ids["비"][0]) == at        # 캐릭터가 뛰어다녀도 빗줄기는 바에 붙어 있다
        r.until(lambda: not r.f.state.rain, 40)
        assert w.ids["비"]                 # 마지막 줄기는 떨어져 내린다
        r.run(0.5)
        assert not r.f.pouring and "비" not in w.ids and w.top is not None   # 웅덩이만 남아 마른다
        r.run(5)
        assert w.top is None and not w.pics
        r.until(lambda: r.b.mode == "", 30)
    assert all(a != b for a, b in zip(seen, seen[1:])) and all(a != b for a, b in zip(pools, pools[1:]))


def test_rain_pictures_move_one_frame_per_tick(world, monkeypatch):
    r = world()
    r.f.play.rain = rain_rows(r, "책")
    from PIL import ImageTk
    made, most, real, tick = [0], [0], ImageTk.PhotoImage, r.f.rain.tick

    def photo(*a, **k):
        made[0] += 1
        return real(*a, **k)

    def one(*a, **k):
        made[0] = 0
        got = tick(*a, **k)
        most[0] = max(most[0], made[0])
        return got

    monkeypatch.setattr(ImageTk, "PhotoImage", photo)
    monkeypatch.setattr(r.f.rain, "tick", one)
    rain(r)
    r.until(lambda: r.f.pouring and r.f.rain.top, 10)
    r.run(4)
    assert most[0] == 1         # 한 틱에 몰아서 옮기면 화면이 멈칫한다


def test_no_rain_under_the_umbrella(world):
    r = world()
    r.f.play.rain = rain_rows(r, "책")
    rain(r)
    r.until(lambda: r.f.pouring and r.f.rain.top and r.f.up, 10)
    assert "우산" not in r.f.rain.ids
    r.give("우산")
    r.until(lambda: r.role == "가림" and r.f.run.on, 8)
    r.run(0.1)
    assert "우산" in r.f.rain.ids


def test_rain_goes_when_play_folds(world):
    r = world()
    r.f.play.rain = rain_rows(r, "책")
    rain(r)
    r.until(lambda: r.f.pouring and r.f.rain.top, 10)
    r.b.set_away(True)
    r.run(1)
    assert r.f.rain.top is None and not r.f.state.rain


def test_broken_rain_picture_falls_back(world, tmp_path):
    r = world()
    bad = tmp_path / "비.webp"
    bad.write_bytes(b"RIFF....")
    row = {"밝은 바": str(bad), "어두운 바": str(bad), "키": 60}
    r.f.play.rain = {**rain_rows(r, "책"), "빗줄기": (row,)}
    rain(r)
    r.until(lambda: r.f.sprites, 12)     # 남은 빗줄기가 없으면 물방울
    assert not r.f.pouring and r.f.rain.top is None


def test_tap_in_clothes_stays_dressed(world):
    r = world()
    r.dress("곰")
    r.run(1)
    r.pics.clear()
    r.tap()
    r.run(1.5)
    assert all("차림/곰/" in p for p in r.shown()[1:]) and r.b.motion


def test_faint_folds(world):
    r = world()
    r.put("책")
    r.put("돌", OX + 40)
    r.grab()
    r.haul(OX + 200, OY - 100, sec=0.2)
    x, y = r.b._carry.at
    for i in range(400):
        r.b.drag(x - OX + (90 if i % 2 else -90), y - OY - 10)
        r.run(DT)
        if r.b._stage == 3:
            break
    r.let()
    r.run(0.5)
    assert r.b.mode == "기절" and not r.f.things.names()
    r.until(lambda: r.b.mode == "" and not r.f.up, 20)


def test_wet_shakes_off(world):
    r = world()
    r.f.state = cp.replace(r.f.state, wet=40.0)
    r.grab()
    r.haul(OX + 200, OY - 100, sec=0.2)
    x, y = r.b._carry.at
    for i in range(30):
        r.b.drag(x - OX + (60 if i % 2 else -60), y - OY - 10)
        r.run(DT)
        if r.b._stage:
            break
    assert r.b._stage and r.f.state.wet == 0 and r.f.sprites
    r.let()
    r.until(lambda: r.b.mode == "", 20)


def test_sprout_grows_under_the_cloud(world):
    r = world()
    r.put("새싹", OX - 300)
    r.put("비구름", OX - 150)
    assert r.f.thing("비구름").mode == "뜸"
    r.lift("비구름", OX - 300, OY - 50)
    r.run(0.6)
    r.drop()
    r.until(lambda: r.f.thing("꽃") is not None, 4)
    assert r.f.thing("새싹") is None


# ================================================================ 끼어듦 (설계 3.3)
STORIES = ["사과", "책", "물음표", "그루터기", "덤불", "구름", "바구니"]


@pytest.mark.parametrize("item", STORIES)
@pytest.mark.parametrize("at", [0.02, 0.5, 1.5])
def test_drag_in_the_middle(world, item, at):
    r = world()
    r.give(item)
    r.until(lambda: r.f.run is not None and r.f.run.act.kind == cp.GIVE, 4)
    r.run(at)
    r.grab()
    r.pics.clear()
    r.haul(r.f.x, FLOOR - 90)
    assert r.b.mode == "끌림" and r.f.run is None and len(set(r.pics)) == 1
    r.let()
    r.until(lambda: r.b.mode == "", 40)
    assert not r.f.up and not r.f.gone
    assert all(t.mode != "쥠" and not t.hidden for t in r.f.things.things)


@pytest.mark.parametrize("item", STORIES)
def test_tap_in_the_middle(world, item):
    """누르면 다음 걸음이거나 원래 놀람이고, 끝나면 이어서 내려간다."""
    r = world()
    r.give(item)
    r.until(lambda: r.f.run is not None and r.f.run.act.kind == cp.GIVE and r.f.run.on, 6)
    r.run(0.4)
    step, taps = r.f.run.i, r.f.run.step.tap
    r.tap()
    assert (r.f.run is None or r.f.run.i > step) if taps else r.b.motion == "놀람"
    r.until(lambda: r.b.mode == "", 60)
    assert not r.f.up


def test_taps_up_to_giving_up(world):
    r = world()
    r.give("책")
    r.until(lambda: r.role == "쥐고 놂", 5)
    for _ in range(40):
        r.tap()
        r.run(0.12)
        if r.b.mode == "포기":
            break
    assert r.b.mode == "포기"
    r.until(lambda: r.b.mode == "", 20)
    assert not r.f.up and not r.f.things.names()


@pytest.mark.parametrize("item", STORIES)
def test_away_and_back(world, item):
    r = world()
    r.give(item)
    r.until(lambda: r.f.run is not None and r.f.run.act.kind == cp.GIVE, 4)
    r.run(0.5)
    r.b.set_away(True)
    r.run(1.0)
    assert r.b.mode == "자리비움" and not r.f.up and not r.f.things.names() and carry._open == []
    r.b.set_away(False)
    r.until(lambda: r.b.mode == "" and r.b.motion in bm.SHOWS, 15)


@pytest.mark.parametrize("mood", ["허둥", "잠", "보통"])
def test_mood_changes_do_not_mix(world, mood):
    r = world()
    r.give("사과")
    r.until(lambda: r.role == "먹음" and r.f.run.on, 4)
    r.pics.clear()
    r.b.set_mood(mood)
    r.b.celebrate()
    r.until(lambda: r.f.run is None, 10)
    assert len(set(r.pics)) == 1, r.shown()
    r.until(lambda: r.b.mode == "", 20)


def test_sleeping_wakes_to_eat(world):
    r = world()
    r.b.set_mood("잠")
    r.run(1)
    r.give("사과")
    r.until(lambda: r.role == "깸", 5)
    r.until(lambda: r.role == "먹음", 5)


def test_morph_folds_everything(world, monkeypatch):
    r = world()
    r.b.on_morph = lambda: None
    r.put("사과")
    r.until(lambda: r.b.mode == "", 8)
    r.grab()
    r.run(bm.MORPH_HOLD + 0.3)
    assert r.b._dino_at is not None and not r.f.things.names()
    r.down = False
    r.b.unmorph()
    r.run(3)
    assert r.b._dino_at is None


def test_held_mouse_pauses_scene(world):
    r = world()
    r.give("사과")
    r.until(lambda: r.role == "먹음" and r.f.run.on, 4)
    r.run(0.4)
    t = r.f.run.t
    r.grab()
    r.run(3)
    assert r.f.run.t - t < 0.1


def test_bar_hidden_folds(world):
    r = world()
    r.give("책")
    r.until(lambda: r.role == "쥐고 놂", 5)

    def gone():
        raise tk.TclError
    r.f.bar = gone
    r.run(0.2)
    assert not r.f.up and r.b.mode == ""


def test_poke_tells_the_app(world):
    r = world()
    got = []
    r.b.on_poke = lambda: got.append(1)
    r.go_out()
    r.tap()
    assert got == [1]


@pytest.mark.parametrize("seed", range(int(os.environ.get("PLAY_SEEDS", "2"))))
def test_anything_goes(world, monkeypatch, seed):
    """아무 일이나 마구 섞어도 멈추지 않고, 손을 놓으면 끝내 바 안으로 돌아와 쉰다."""
    r, dice = world(), random.Random(seed)
    b, f = r.b, r.f
    b.on_morph = lambda: None

    def hand():
        names = [n for n in f.things.names() if n != f.state.held]
        if names and f.things.hand is None:
            n = dice.choice(names)
            r.lift(n, OX + dice.uniform(-460, 460), OY - dice.uniform(-40, 220), sec=dice.uniform(0.1, 0.6))

    def haul():
        if b.mode in ("", "복귀", "놀이", "봄") and not f.gone and f.hop is None and b._dino_at is None:
            r.grab()
            if b._grabbed:
                r.haul(OX + dice.uniform(-460, 460), OY - dice.uniform(-40, 260), sec=dice.uniform(0.08, 0.5))
                if dice.random() < 0.3:
                    x, y = b._held_at
                    for k in range(12):
                        b.drag(x + (70 if k % 2 else -70), y)
                        r.run(DT)
                r.let()
            r.down = False

    def tap():
        if b.mode in ("", "놀이", "앉음") and b._dino_at is None:
            r.grab()
            r.down = False
            b.tap_up()

    def drop():
        if f.things.hand:
            r.drop()

    def title():
        r.titles = None if r.titles else (7, (OX, OY - 300, OX + 300, OY - 200))

    def away():
        b.set_away(True)
        r.run(dice.uniform(0.1, 2))
        b.set_away(False)

    def closet():
        c = f.things.closet
        if c.state.open and c.outfits and f.things.hand is None:
            wear(r, dice.choice(c.outfits).name)
        elif f.things.closet_up():
            c.press_shut(0, 0)
        elif b.mode == "":
            f.closet_at = -1e9
            f.open_closet()
            b.mode = "놀이"

    doing = [hand, hand, drop, drop, drop, haul, haul, tap, tap, title, away, closet, closet,
             lambda: f.put(dice.choice(list(td.THINGS)), OX + dice.uniform(-420, 460)),
             lambda: f.put(dice.choice(["사과", "구름", "비구름", "우산", "덤불"]), OX + dice.uniform(-420, 460)),
             lambda: b.set_mood(dice.choice(cp.MOODS)), b.celebrate,
             lambda: b.set_behind(dice.random() < 0.3)]
    for _ in range(220):
        dice.choice(doing)()
        r.run(dice.choice((DT, 0.1, 0.4, 1.0, 2.5)))
        assert len(f.things.names()) <= 5 and len(f.sprites) < 60
        assert not f.up or b.mode != ""
    drop()
    r.titles = None
    r.down = False
    b.set_behind(False)
    b.unmorph()
    f.closet_at = r.clock.t
    r.until(lambda: b.mode == "" and not f.up and not f.things.names(), 200)
    assert carry._open == [] and not f.gone and f.state.held == "" and not f.state.rain


# ================================================================ 놀이 자료가 없는 팩
def test_plain_pack_is_untouched(tkroot, tmp_path, monkeypatch):
    root = str(tmp_path)
    for m in td.BODY:
        td.png(root, f"{m}/1.png")
    r = Rig(tkroot, root, monkeypatch, box=(200, 0, 450, H))
    assert r.f is None and r.b._reels is None
    random.seed(5)
    tops = lambda: [w for w in r.canvas.winfo_children() if isinstance(w, tk.Toplevel)]  # noqa: E731
    r.run(120)
    assert not tops()
    here = random.random()
    # 그림 고르기에 쓴 난수의 차례가 놀이를 넣기 전(2d1464b)과 같다
    assert here == pytest.approx(PLAIN_DRAW)
    r.canvas.destroy()


PLAIN_DRAW = 0.9750995631442353


def highest(r):
    """지금 그려진 것 가운데 바 윗변 위로 가장 높이 나온 px. 손에 들렸거나 돌아가는 물건과 큰 장은 뺀다."""
    f, b = r.f, r.b
    up = [OY - t.body.box[1] for t in f.things.things if not t.hidden and t.mode not in ("듦", "돌아감", "낢")]
    if f.rain.top is not None and f.rain.geo:
        up.append(OY - f.rain.geo[1])
    if b._carry is not None and not f.gone:
        up.append(OY - b._carry.at[1] + b._out_size()[1])
        if b._carry.band is not None and b._carry.at[1] <= FLOOR:       # 창에 잘려서 맞는 것이 아니다
            assert b._carry.at[1] - b._out_size()[1] >= OY - 1, (b.motion, b._out_size())
    return max(up, default=0)


HANDS = ("끌림", "날기", "던짐", "앉음", "기절")       # 끌거나 던지는 동안과 돌아오는 길


@pytest.mark.parametrize("name", [*td.THINGS])
def test_nothing_sticks_out_with_any_thing(world, tmp_path, name):
    d = td.data()
    d["그림"] = {**d.get("그림", {}), **{k: {**v, "크기": 2.4} for k, v in d.get("그림", {}).items()}}
    td.write(str(tmp_path / "팩"), d)
    r = world()
    if name not in r.f.play.items():
        pytest.skip("이 자료에 없는 물건")
    top = []
    note = lambda: top.append(highest(r)) if r.b.mode not in HANDS else None  # noqa: E731
    r.give(name)
    r.run(20, lambda: note() or False)
    r.put("비구름")
    r.run(6, lambda: note() or False)
    assert top and max(top) <= cp.TUNE.OUT_UP


def test_nothing_sticks_out_with_any_outfit(world, tmp_path, monkeypatch):
    """큰 갓을 쓴 차림도 누르기·비·책·떨어져 눕기·던져진 뒤 숨 고르기까지 한도 안이다."""
    r = world()
    monkeypatch.setattr(bm.pack.Clip, "size", 2.4, raising=False)
    top = {}
    for outfit in r.f.play.outfits():
        r.dress(outfit)

        def note():
            if r.b.mode not in HANDS:
                key = r.b.mode or r.b.motion
                top[key] = max(top.get(key, -99), highest(r))
        for act in (r.tap, lambda: r.give("비구름"), lambda: r.give("책")):
            act()
            r.run(6, lambda: note() or False)
        for mode in ("꽈당", "헉헉"):
            r.f.fold()
            r.run(4)
            r.grab()
            r.haul(OX + 100, OY - 200)
            r.down, r.b._grabbed = False, False
            r.b._carry.move(OX + 100, FLOOR)
            (r.b._kapow_land if mode == "꽈당" else r.b._pant)(r.clock.t)
            assert r.b.mode == mode
            r.run(0.5)                           # 끌던 크기에서 돌아온 다음
            r.run(2, lambda: note() or False)
            r.until(lambda: r.b.mode == "", 30)
    assert max(top.values()) <= cp.TUNE.OUT_UP, top
    assert top["꽈당"] > 8                       # 바 높이로 줄여 버리지는 않는다


def test_picture_size_only_when_dragged_out(world, tmp_path):
    """크기가 적힌 그림도 바 안과 바 옆에서는 바의 높이를 안 넘는다. 끌려 나갔을 때만 제 크기다."""
    d = td.data()
    d["그림"]["장면/책 읽기.png"] = {"크기": 1.5}
    td.write(str(tmp_path / "팩"), d)
    r = world()
    clip = r.f.play.clip("쥐고 놂", item="책")
    assert r.b._size(clip) == 1.0
    r.put("책")
    r.ask(cp.Act(cp.GIVE, "책", cp.FLOOR))
    r.until(lambda: r.role == "쥐고 놂" and r.f.run.on, 12)
    r.run(0.2)
    assert r.f.up and r.b._size(clip) == 1.0 and r.b._out_size()[1] <= H
    r.grab()
    r.haul(OX - 200, OY - 200)
    assert r.b._size(clip) == 1.5
    r.let()
    r.until(lambda: r.b.mode == "", 20)
    assert r.b.frames[0][0].height() <= r.b.height


def test_takes_off_after_a_different_time_each_wear(world):
    r = world()
    got = set()
    for name in ("곰 옷", "왕관", "우비", "곰 옷"):
        open_closet(r) if not r.f.closet_on else None
        r.ask(cp.Act(cp.GIVE, name))
        r.until(lambda: r.f.run is None, 8)
        assert r.f.state.outfit and 300 <= r.f.strip_after <= 600
        assert cp.note_get(td.CHAR, "벗는 때", 0) == round(r.f.strip_after)
        got.add(r.f.strip_after)
    assert len(got) == 4


# ------------------------------------------------ 눌러서 파먹기
def bite(r):
    r.tap()
    r.run(0.1)


def test_bites_by_pressing_and_stays_eaten(world):
    td.bitten(world.root)
    r = world()
    r.dress("찐빵")
    r.run(3)
    for n, (stage, pic_name) in enumerate((("1", "한 입"), ("2", "두 입"), ("먹음", "세 입"))):
        bite(r)
        assert r.f.state.stage == stage and pic_name in r.shown()[-1] and not r.f.up
        r.until(lambda: r.b.mode == "", 8)
        assert cp.note_get(td.CHAR, "단계", "") == stage
    r.pics.clear()
    r.run(20)
    assert r.shown() and all("빼꼼.png" in p for p in r.shown())       # 그 뒤로는 얼굴이 나온 채로
    r.tap()                                                         # 다 파먹었으면 원래 놀람
    r.run(0.1)
    assert r.b.motion == "놀람" and r.b.mode == ""


def test_quick_presses_go_on_to_the_next_bite(world):
    td.bitten(world.root)
    r = world()
    r.dress("찐빵")
    r.run(1)
    for _ in range(3):
        bite(r)
    assert r.f.state.stage == "먹음"
    r.until(lambda: r.b.mode == "", 8)


def test_long_press_takes_off_without_a_bite(world):
    td.bitten(world.root)
    r = world()
    r.dress("찐빵")
    r.run(1)
    bite(r)
    r.until(lambda: r.b.mode == "", 8)
    r.press(1.3)
    r.lift_off()
    r.until(lambda: r.f.state.outfit == "", 5)
    assert not any("두 입" in p for p in r.shown()) and r.f.state.stage == ""
    assert cp.note_get(td.CHAR, "단계", "") == ""


def test_bitten_stage_is_there_after_restart(world):
    td.bitten(world.root)
    r = world()
    cp.outfit_set(td.CHAR, "찐빵", after=400)
    cp.note_set(td.CHAR, {"단계": "2"})
    stage._keep.clear()
    again = world()
    assert again.f.state.outfit == "찐빵" and again.f.state.stage == "2"
    again.run(0.2)
    bite(again)
    assert again.f.state.stage == "먹음"
    cp.note_set(td.CHAR, {"단계": "7"})                              # 팩의 차례가 줄었다: 처음부터
    stage._keep.clear()
    assert world().f.state.stage == ""
    assert r.f is not None


def test_bites_beside_the_bar(world):
    td.bitten(world.root)
    r = world()
    r.go_out()
    r.f.put_held()
    r.dress("찐빵")
    r.run(1)
    assert r.f.up
    bite(r)
    assert r.f.state.stage == "1" and r.f.up


def slow_bite(r):
    """진짜 손처럼 눌러서 두 틱 있다가 뗀다."""
    r.grab()
    r.run(2 * DT)
    r.lift_off()
    r.run(0.1)


def test_real_presses_in_the_middle_of_a_scene_bite(world):
    """입은 직후나 파먹는 장면이 도는 중에 눌러도 놀라지 않고 다음 단계로 간다."""
    td.bitten(world.root)
    r = world()
    open_closet(r)
    wear(r, "찐빵 옷")
    r.until(lambda: r.role == "입음", 3)
    r.run(0.2)
    for stage in ("1", "2", "먹음"):
        assert r.f.run is not None
        slow_bite(r)
        assert r.f.state.stage == stage and r.b.motion != "놀람"
    r.until(lambda: r.f.run is None, 10)


def test_drag_while_putting_on_lets_go_of_the_scene(world):
    td.bitten(world.root)
    r = world()
    open_closet(r)
    wear(r, "찐빵 옷")
    r.until(lambda: r.role == "입음", 3)
    r.run(0.2)
    r.grab()
    r.haul(OX + 100, OY - 200)
    r.let()
    r.until(lambda: r.b.mode == "" and r.f.run is None, 30)
    assert r.f.state.outfit == "찐빵" and r.f.state.stage == ""
    bite(r)
    assert r.f.state.stage == "1"


@pytest.mark.parametrize("room", [200, 40])
def test_wide_putting_on_does_not_cover_the_numbers(world, room):
    """옷장 앞에서 펄럭이는 넓은 그림: 바 안에서 틀고 왼쪽 숫자를 안 덮는다 (오른쪽 글자는 그림 위에 보인다)."""
    path = td.png(world.root, "차림/찐빵/장면/입음.png")
    td.Image.new("RGBA", (200, 100), (200, 90, 90, 255)).save(path)
    d = td.data()
    d["차림"]["찐빵"]["구실"]["입음"] = ["장면/입음.png"]
    td.write(world.root, d)
    r = world()
    open_closet(r)
    r.b.word_left = lambda: r.b.x0 + room
    wear(r, "찐빵 옷")
    r.until(lambda: r.role == "입음" and r.f.run.on, 4)
    assert not r.f.up and r.f.run.t < 0.2
    assert r.b.x - r.b.w / 2 >= r.b.x0 - 0.01
    r.until(lambda: r.f.run is None, 10)


# ------------------------------------------------ 바보다 큰 차림 그림
def big_hat(world, size=1.6):
    d = td.data()
    d["그림"]["차림/갓/장면/덜덜.png"] = {"크기": size}
    td.write(world.root, d)
    pack_dir = os.path.join(world.root, td.CHAR, "차림", "갓", "서기")
    cp.pack._write_json(os.path.join(pack_dir, "움직임.json"), {"그림": {"1.png": {"크기": size}}})


def test_big_hat_fits_in_the_bar(world):
    """머리에 쓴 것이 큰 차림도 바 안에서는 바의 높이로 줄고, 끌려 나갔을 때만 제 크기다."""
    big_hat(world)
    r = world()
    r.dress("갓")
    r.b._play("서기", 3.0)
    r.run(0.2)
    b = r.b
    assert b.frames[0][0].height() <= b.height and not [
        w for w in r.canvas.winfo_children() if isinstance(w, tk.Toplevel)]
    r.grab()
    r.haul(OX + 200, OY - 200)
    assert b._carry.h >= b._out_size()[1]                         # 떠 있는 창에서도 안 잘린다
    r.let()
    r.until(lambda: b.mode == "", 10)
    r.run(0.2)
    assert b.frames[0][0].height() <= b.height


# ------------------------------------------------ 왼쪽 끝에 놓으면 물건이 차례로
def left_drop(r, x):
    r.grab()
    r.haul(x, OY + 30)
    r.let()
    r.run(0.1)


def trial(world, on=True):
    td.write(world.root, {**td.data(), "왼쪽 끝 시험": on})
    return world()


@pytest.mark.parametrize("x", [OX + 10, OX - 50, OX + 375])
def test_left_end_brings_the_next_thing(world, x):
    r = trial(world)
    names = cp.in_turn(r.f.play)
    for i in range(3):
        left_drop(r, x)
        assert names[i] in r.f.things.names() and r.b.motion == "뛰기"
        r.until(lambda: r.b.mode == "", 25)
    assert cp.note_get(td.CHAR, "왼쪽 차례", "") == names[2]


def test_left_end_goes_round_everything(world):
    r = trial(world)
    names, seen = cp.in_turn(r.f.play), []
    r.run(0.1)
    for _ in range(len(names) + 1):
        before = {id(t) for t in r.f.things.things}
        r.f._turn_up(OX + 10)
        seen += [t.name for t in r.f.things.things if id(t) not in before]
        r.f.things.tick(r.clock.t, None)
        assert len(r.f.things.names()) <= 2
    assert seen == names + names[:1]


def test_left_end_is_off_without_the_value(world):
    r = trial(world, on=False)
    left_drop(r, OX + 10)
    assert r.f.things.names() == [] and r.b.mode == "냠냠"           # 전처럼 막대를 먹는다


def test_middle_of_the_bar_is_as_before(world):
    r = trial(world)
    left_drop(r, OX + 180)
    assert r.f.things.names() == [] and r.b.mode == "냠냠"


# ------------------------------------------------ 옷장 닫기 · 서랍
def test_closing_the_closet_sends_it_away(world):
    r = world()
    open_closet(r)
    c = r.f.things.closet
    c.press_open(c.at_open[0] + c.board().width - 6, c.at_open[1] + 6)
    r.until(lambda: not r.f.things.closet_up(), 2)
    r.until(lambda: r.b.mode == "", 1)
    assert not r.f.closet_on


def with_drawer(world):
    d = td.data()
    d["옷장"].update({"열림 키": 150, "서랍": {"그림": "물건/장 열림.png", "누르는 곳": [1, 19, 10, 3],
                                          "칸": [[2, 21, 3], [4, 21, 3], [6, 21, 3], [8, 21, 3], [10, 21, 3]]}})
    td.write(world.root, d)
    return world()


def pull_drawer(r):
    """서랍을 누른다 (열려 있으면 닫힌다)."""
    c = r.f.things.closet
    box = c._spot("누르는 곳")
    y = c.at_open[1] + (c.board().height if c.pulled else box[3]) - 1
    x = next(x for x in range(round(box[0]) + 1, round(box[2]))      # 물건이 없는 데
             if c.at(c.at_open[0] + x, y) == ("서랍", 0))
    c.press_open(c.at_open[0] + x, y)
    return [o.name for o, *_ in c.goods]


def test_drawer_holds_everything_that_is_not_worn(world):
    """입는 것이 아닌 물건은 하나도 안 빠지고 다 들어 있다. 저마다 다 보이고, 눌러서 집힌다."""
    r = with_drawer(world)
    open_closet(r)
    got, c = pull_drawer(r), r.f.things.closet
    names = [n for n, i in r.f.play.items().items() if cp.WEAR not in i.props]
    assert got == names and len(names) > 5 and c.tiers == 2
    boxes = [s for _o, _im, s in c.goods]
    for i, (x0, y0, x1, y1) in enumerate(boxes):
        assert 0 <= x0 and x1 <= c.board().width and 0 <= y0 and y1 <= c.board().height
        assert not any(x0 < b[2] and b[0] < x1 and y0 < b[3] and b[1] < y1 for b in boxes[i + 1:])
        x, y = c.at_open[0] + (x0 + x1) / 2, c.at_open[1] + (y0 + y1) / 2
        assert c.at(x, y) == ("물건", i)


def test_drawer_opens_and_shuts(world):
    r = with_drawer(world)
    open_closet(r)
    got = pull_drawer(r)
    assert got and r.f.things.closet.slots
    assert pull_drawer(r) == [] and not r.f.things.closet.pulled
    assert pull_drawer(r) == got


def from_drawer(world):
    r = with_drawer(world)
    open_closet(r)
    assert pull_drawer(r)[0] == "사과"
    c = r.f.things.closet
    s = c.goods[0][2]
    return r, c, c.at_open[0] + (s[0] + s[2]) / 2, c.at_open[1] + (s[1] + s[3]) / 2


def test_pressing_a_thing_in_the_drawer_gives_it(world):
    r, c, x, y = from_drawer(world)
    c.press_open(x, y)
    r.drop()
    r.until(lambda: r.role == "먹음" and r.f.run.on, 5)
    assert not r.f.up and "사과" not in r.f.things.names()
    r.until(lambda: r.f.run is None, 10)
    if not c.state.open:
        open_closet(r)
    if c.pulled:
        pull_drawer(r)
    assert "사과" in pull_drawer(r)                       # 다음에 열면 다시 채워져 있다


def test_thing_from_the_drawer_can_be_given(world):
    r, c, x, y = from_drawer(world)
    c.press_open(x, y)
    for i in range(1, 11):
        r.f.things._move(x - 12 * i, y - 4 * i)
        r.run(DT)
    r.run(0.8)
    assert r.f.things.held() == "사과" and not r.f.up
    t = r.f.thing("사과")
    for _ in range(12):
        ax, ay = r.at()
        h = r.f.things.hand
        r.f.things._move(ax - h["off"][0], ay - 12 - h["off"][1])
        r.run(DT)
    r.drop()
    r.until(lambda: r.role == "먹음", 5)
    assert t.source == ""
    r.until(lambda: r.f.state.full == 1, 8)


MINE = [os.path.dirname(os.path.dirname(p)) for p in glob.glob(os.path.expanduser("~/.claude_cooldown_pack/*/놀이/놀이.json"))]
ANSWERS = {"구름": "탐", "덤불": "갸웃", "비구름": "갸웃", "우산": "쥐고 놂"}      # 바 옆에 자리가 없을 때


def press_each(r):
    """서랍 속 물건을 하나씩 눌러 (이름, 한 일들, 서랍에 남았나). 매번 옷장을 새로 열고 처음 상태에서 한다."""
    f, c = r.f, r.f.things.closet
    for name in [n for n, i in f.play.items().items() if cp.WEAR not in i.props]:
        f.fold()
        f.state = cp.State()
        r.run(0.2)
        f.open_closet()
        r.run(0.8)
        c.press_shut(0, 0)
        r.run(0.2)
        assert c.state.open
        c.pull(True)
        i = [o.name for o, *_ in c.goods].index(name)
        f.things._grab_slot(("물건", i), 0, 0)
        r.drop()
        did = []
        for _ in range(round(3 / DT)):
            r.run(DT)
            if f.run is not None and f.run.on and f.run.step.role not in did:
                did.append(f.run.step.role)
        yield name, did, name in [o.name for o, *_ in c.goods]


@pytest.mark.parametrize("mine", [False, pytest.param(True, marks=pytest.mark.skipif(not MINE, reason="내 팩이 없다"))],
                         ids=["시험 팩", "내 팩"])
@pytest.mark.parametrize("gap", [GAP, None], ids=["자리 있음", "자리 없음"])
def test_every_thing_in_the_drawer_gets_an_answer(world, tkroot, monkeypatch, gap, mine):
    """어느 물건을 눌러도 반응한다. 놀 자리가 없으면 바 안에서 놀거나, 갸웃하고 안 쓴 물건은 서랍에 남는다."""
    if mine:
        world.root = os.path.dirname(MINE[0])
        r = world(name=os.path.basename(MINE[0]), gap=gap)
    else:
        with_drawer(world)
        r = world(gap=gap)
    seen = list(press_each(r))
    assert len(seen) > 5
    for name, did, left in seen:
        assert did, name
        assert did != ["쳐다봄"] or not r.f.play.props(name), name
        assert left == (gap is None and did[0] in ("갸웃", "쳐다봄")), (name, did)      # 안 썼다
        if gap is None and name in ANSWERS:
            assert did[0] == ANSWERS[name], (name, did)
        if gap and cp.WETS in r.f.play.props(name):
            assert did == ["허겁지겁"]               # 쳐다보기만 하지 않고 비가 내린다


def test_thing_dropped_with_no_room_goes_back_to_the_drawer(world):
    """설 데가 없는 데 놓으면 서랍 제자리로 돌아온다."""
    r, c, x, y = from_drawer(world)
    r.gap = None
    r.run(DT)
    c.press_open(x, y)
    for i in range(1, 11):
        r.f.things._move(x - 20 * i, y - 4 * i)
        r.run(DT)
    assert "사과" not in [o.name for o, *_ in c.goods]
    r.drop()
    r.run(1)
    assert "사과" in [o.name for o, *_ in c.goods] and not r.f.things.names()


def test_puddle_lies_flat(world):
    """두꺼운 웅덩이 그림도 바닥에 납작하게 깔린다."""
    r = world()
    r.f.play.rain = rain_rows(r, "책")
    rain(r)
    r.until(lambda: r.f.rain.t > stage.rn.POOL_LATE + 5, 20)
    w = r.f.rain
    im = next(v[1][0][0] for k, v in w.pics.items() if k[0] == "웅덩이" and v[1])
    assert 1 <= im.height() <= max(1, round(im.width() * stage.rn.POOL_FLAT))
    assert w.canvas.coords(w.ids["웅덩이"])[1] == w.geo[3]


def test_left_end_brings_one_even_onto_a_thing(world):
    r = trial(world)
    r.put("책", x=OX + 375)
    left_drop(r, OX + 375)
    assert "사과" in r.f.things.names() and r.b.motion == "뛰기"


def test_after_changing_clothes_both_borrowed_pictures_are_ready(world):
    td.png(world.root, "차림/갓/서기/2.png")
    r = world()
    r.dress("갓")
    r.f._warm_all()
    r.run(12)
    for _ in range(12):                                          # 서기를 빌린 걷기: 둘 중 무엇이 나와도
        c = r.f.play.motion("걷기", "갓")
        assert r.b._reel(c, 1.0)[0] in r.b._reels.reels
